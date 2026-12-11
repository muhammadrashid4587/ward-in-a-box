"""Tests for ward-in-a-box."""

import base64
import hashlib
import http.client
import io
import json
import os
import random
import socket
import struct
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from ward.alert_hooks import (
    TrendAlertHooks,
    validate_alarm_storm_hooks,
    validate_bed_blocker_hooks,
    validate_boarding_full_hooks,
    validate_discharge_priority_hooks,
    validate_discharge_readiness_hooks,
    validate_dropout_hooks,
    validate_escalation_hooks,
    validate_lab_delay_hooks,
    validate_lab_overdue_hooks,
    validate_medication_stockout_hooks,
    validate_missed_dose_hooks,
    validate_network_outage_hooks,
    validate_oxygen_outage_hooks,
    validate_partition_hooks,
    validate_power_outage_hooks,
    validate_pump_failure_hooks,
    validate_sensor_drift_hooks,
    validate_sepsis_hooks,
    validate_anaphylaxis_hooks,
    validate_staff_shortage_hooks,
    validate_stale_hooks,
    validate_trend_alert_hooks,
    validate_ventilator_failure_hooks,
    validate_dialysis_failure_hooks,
    validate_cardiac_arrest_hooks,
    validate_wait_time_hooks,
)
from ward.chaos import ChaosEvent
from ward.cli import build_ward, load_scenario, main
from ward.discharge import DischargePlanner
from ward.labs import LabSchedule, validate_lab
from ward.escalation import (
    StaffingEscalation,
    validate_news2_staffing_escalation,
)
from ward.monitor import Monitor
from ward.readiness import DischargeReadiness
from ward.recorder import Recorder, iter_ticks, summarize
from ward.server import make_handler
from ward.staffing import Staffing
from ward.timeline import Timeline, TimelinePhase
from ward.triage import TriageQueue
from ward.news2 import (
    score_consciousness,
    score_signs,
    score_spo2,
    trend_for,
    validate_consciousness,
    validate_consciousness_dynamics,
    validate_news2_trend,
)
from ward.vitals import PROFILES, effective_ranges, validate_acuity
from ward.ward import Ward, validate_alarm_storm
from ward.websocket import accept_key, encode_frame, read_frame

HERE = os.path.dirname(__file__)


def serve_in_thread(ward):
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(ward))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, server.server_address[1]


def get(port, path, timeout=3):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        return resp.status, resp.read()
    finally:
        conn.close()


def capture_server():
    """A stub HTTP server that records POST bodies.

    Returns ``(server, port, received)``: ``received`` is a list of
    ``(path, content_type, body_bytes)`` in arrival order. The
    caller shuts the server down.
    """
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            received.append(
                (
                    self.path,
                    self.headers.get("Content-Type"),
                    self.rfile.read(length),
                )
            )
            self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, server.server_address[1], received


class TestVitals(unittest.TestCase):
    def test_vitals_stay_in_plausible_ranges(self):
        for profile, ranges in PROFILES.items():
            ward = Ward(beds=1, profiles=[profile], seed=7)
            for _ in range(200):
                snap = ward.tick()
                reading = snap["beds"][0]
                self.assertTrue(reading["online"])
                for key, (lo, hi) in ranges.items():
                    self.assertGreaterEqual(reading[key], lo, (profile, key))
                    self.assertLessEqual(reading[key], hi, (profile, key))

    def test_alarms_fire_out_of_band(self):
        from ward.vitals import alarms_for

        self.assertIn("tachycardia", alarms_for({"heart_rate": 150, "spo2": 98, "systolic": 120, "diastolic": 80, "temperature": 37.0, "resp_rate": 16}))
        self.assertIn("low_spo2", alarms_for({"heart_rate": 70, "spo2": 85, "systolic": 120, "diastolic": 80, "temperature": 37.0, "resp_rate": 16}))
        self.assertEqual(alarms_for({"heart_rate": 70, "spo2": 98, "systolic": 120, "diastolic": 80, "temperature": 37.0, "resp_rate": 16}), [])


class TestChaos(unittest.TestCase):
    def test_dropout_stops_a_monitors_stream(self):
        ward = Ward(beds=4, chaos=[ChaosEvent("dropout", at=1, duration=5, bed=1)], seed=1)
        ward.tick()  # t=1: dropout starts
        snap = ward.tick()  # t=2
        self.assertFalse(snap["beds"][1]["online"])
        self.assertTrue(snap["beds"][0]["online"])
        for _ in range(5):  # t=7: dropout over
            snap = ward.tick()
        self.assertTrue(snap["beds"][1]["online"])

    def test_alarm_storm_produces_alarms(self):
        ward = Ward(
            beds=6,
            chaos=[ChaosEvent("alarm_storm", at=1, duration=10, beds=[0, 1, 2])],
            seed=2,
        )
        ward.tick()  # t=1: storm starts
        alarmed = 0
        for _ in range(6):
            snap = ward.tick()
            alarmed = sum(1 for b in snap["beds"] if b.get("alarms"))
        self.assertGreaterEqual(alarmed, 3, "storm beds should be alarming")

    def test_stale_reading_is_frozen(self):
        ward = Ward(beds=2, chaos=[ChaosEvent("stale", at=1, duration=5, bed=0)], seed=3)
        ward.tick()  # t=1: stale starts
        first = ward.tick()["beds"][0]  # t=2, stale copy
        second = ward.tick()["beds"][0]  # t=3, stale copy
        self.assertTrue(first["stale"])
        self.assertTrue(second["stale"])
        for key in ("heart_rate", "spo2", "systolic", "diastolic", "temperature", "resp_rate"):
            self.assertEqual(first[key], second[key])
        # Bed 1 keeps moving.
        self.assertFalse(ward.tick()["beds"][1].get("stale"))

    def test_partition_blocks_snapshot(self):
        ward = Ward(beds=2, chaos=[ChaosEvent("partition", at=1, duration=5)], seed=4)
        ward.tick()  # t=1: partitioned
        self.assertTrue(ward.partitioned)
        server, port = serve_in_thread(ward)
        try:
            status, _ = get(port, "/snapshot")
            self.assertEqual(status, 503)
            for _ in range(5):  # t=6: partition over
                ward.tick()
            self.assertFalse(ward.partitioned)
            status, body = get(port, "/snapshot")
            self.assertEqual(status, 200)
            self.assertEqual(len(json.loads(body)["beds"]), 2)
        finally:
            server.shutdown()
            server.server_close()


class TestHttp(unittest.TestCase):
    def setUp(self):
        self.ward = Ward(beds=4, rate_hz=20.0, seed=5)
        self.server, self.port = serve_in_thread(self.ward)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_health_and_snapshot_serve_valid_json(self):
        status, body = get(self.port, "/health")
        self.assertEqual(status, 200)
        health = json.loads(body)
        self.assertEqual(health["status"], "ok")
        self.assertEqual(health["beds"], 4)

        status, body = get(self.port, "/snapshot")
        self.assertEqual(status, 200)
        snap = json.loads(body)
        self.assertEqual(len(snap["beds"]), 4)
        self.assertTrue(all("heart_rate" in b for b in snap["beds"] if b["online"]))

    def test_stream_serves_json_lines(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        try:
            conn.request("GET", "/stream")
            resp = conn.getresponse()
            self.assertEqual(resp.status, 200)
            for _ in range(3):
                line = resp.readline()
                self.assertTrue(line, "stream should keep producing lines")
                snap = json.loads(line)
                self.assertEqual(len(snap["beds"]), 4)
        finally:
            conn.close()

    def test_unknown_path_is_404(self):
        status, _ = get(self.port, "/nope")
        self.assertEqual(status, 404)


class TestAlarmHistory(unittest.TestCase):
    # Pin the signs to known in-band values so the storm drags are exact.
    # Each tick of an active storm moves a vital 35% toward its alarm
    # target, so a vital starting at the top of its profile range trips
    # its alarm on a known tick, and ending the storm clamps the signs
    # back into band (via step()) so the alarm clears on the next tick.
    SIGNS = {
        "heart_rate": 88.0,
        "spo2": 99.0,
        "systolic": 117.0,
        "diastolic": 75.0,
        "temperature": 36.8,
        "resp_rate": 15.0,
    }

    def test_history_records_raise_and_clear(self):
        m = Monitor(0, "stable", rng=random.Random(1))
        m.signs.update(self.SIGNS)
        m.alarm_until = 10.0
        reading = m.tick(1.0)
        self.assertEqual(reading["alarms"], [])
        self.assertEqual(len(m.alarm_history), 0)
        # t=2: heart rate 88 -> 121.2, the only vital out of band.
        reading = m.tick(2.0)
        self.assertEqual(reading["alarms"], ["tachycardia"])
        self.assertEqual(len(m.alarm_history), 1)
        event = m.alarm_history[0]
        self.assertEqual(event["alarm"], "tachycardia")
        self.assertEqual(event["raised_t"], 2.0)
        self.assertIsNone(event["cleared_t"])
        self.assertEqual(m.total_raised, 1)

        # Storm over: the next step clamps the signs back into band,
        # so the same event is closed and no new event is raised.
        m.alarm_until = None
        reading = m.tick(3.0)
        self.assertEqual(reading["alarms"], [])
        self.assertEqual(m.alarm_history[0]["cleared_t"], 3.0)
        self.assertEqual(m.total_raised, 1)

        # A second, different alarm raises its own event.
        m.alarm_until = 10.0
        m.signs["spo2"] = 90.0
        reading = m.tick(4.0)
        self.assertEqual(reading["alarms"], ["low_spo2"])
        self.assertEqual(m.total_raised, 2)
        self.assertEqual(m.alarm_history[1]["alarm"], "low_spo2")
        self.assertEqual(m.alarm_history[1]["raised_t"], 4.0)

    def test_alarm_rate_counts_trailing_window(self):
        m = Monitor(0, "stable", rng=random.Random(2))
        m.signs.update(self.SIGNS)
        m.signs["heart_rate"] = 130.0  # out of band already; storm keeps it there
        m.alarm_until = 100.0
        m.tick(1.0)  # tachycardia raised at t=1
        m.alarm_until = None
        m.tick(2.0)  # cleared
        m.signs["spo2"] = 88.0
        m.alarm_until = 100.0
        m.tick(10.0)  # low_spo2 raised at t=10
        m.alarm_until = None
        m.tick(11.0)  # cleared
        m.signs["temperature"] = 39.0
        m.alarm_until = 100.0
        m.tick(70.0)  # fever raised at t=70
        self.assertEqual(m.alarm_rate(70.0), 2.0)  # raises at t=10, t=70
        self.assertEqual(m.alarm_rate(70.0, window_s=120.0), 1.5)  # all three
        self.assertEqual(m.alarm_rate(5.0), 1.0)  # only the t=1 raise
        with self.assertRaises(ValueError):
            m.alarm_rate(70.0, window_s=0)


class TestWardAlarms(unittest.TestCase):
    def test_ward_alarm_summary_after_storm(self):
        ward = Ward(
            beds=6,
            chaos=[ChaosEvent("alarm_storm", at=1, duration=10, beds=[0, 1, 2])],
            seed=2,
        )
        for _ in range(7):
            ward.tick()
        summary = ward.alarm_summary()
        self.assertEqual(summary["t"], ward.elapsed)
        self.assertEqual(len(summary["beds"]), 6)
        self.assertGreaterEqual(summary["total_raised"], 3)
        self.assertGreater(summary["rate_per_min"], 0)
        for bed in summary["beds"]:
            self.assertIn("history", bed)
            self.assertIn("active", bed)
            self.assertIn("rate_per_min", bed)
            self.assertEqual(bed["total_raised"], len(bed["history"]))
        storm = summary["beds"][0]
        self.assertGreater(storm["total_raised"], 0)
        self.assertTrue(storm["active"])


class TestAlarmsHttp(unittest.TestCase):
    def test_alarms_endpoint_serves_json(self):
        ward = Ward(beds=4, rate_hz=20.0, seed=5)
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/alarms")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(len(data["beds"]), 4)
            self.assertIn("total_raised", data)
            self.assertIn("rate_per_min", data)
        finally:
            server.shutdown()
            server.server_close()

    def test_alarms_endpoint_is_503_while_partitioned(self):
        ward = Ward(beds=2, chaos=[ChaosEvent("partition", at=1, duration=5)], seed=4)
        ward.tick()  # t=1: partitioned
        server, port = serve_in_thread(ward)
        try:
            status, _ = get(port, "/alarms")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()


class TestTimeline(unittest.TestCase):
    def test_occupied_at_ramps_linearly(self):
        tl = Timeline([
            TimelinePhase(at=0, beds=4, ramp_s=10),
            TimelinePhase(at=30, beds=8, ramp_s=20),
        ])
        self.assertEqual(tl.occupied_at(0), 0)
        self.assertEqual(tl.occupied_at(5), 2)
        self.assertEqual(tl.occupied_at(10), 4)
        self.assertEqual(tl.occupied_at(20), 4)
        self.assertEqual(tl.occupied_at(40), 6)
        self.assertEqual(tl.occupied_at(50), 8)
        self.assertEqual(tl.occupied_at(999), 8)

    def test_instant_phase_admits_at_once(self):
        tl = Timeline([TimelinePhase(at=5, beds=3, ramp_s=0)])
        self.assertEqual(tl.occupied_at(4.9), 0)
        self.assertEqual(tl.occupied_at(5), 3)

    def test_admission_time_spreads_beds_over_ramp(self):
        tl = Timeline([TimelinePhase(at=0, beds=4, ramp_s=10)])
        self.assertEqual(tl.admission_time(0), 2.5)
        self.assertEqual(tl.admission_time(1), 5.0)
        self.assertEqual(tl.admission_time(2), 7.5)
        self.assertEqual(tl.admission_time(3), 10.0)
        self.assertIsNone(tl.admission_time(4))

    def test_admission_time_across_phases(self):
        tl = Timeline([
            TimelinePhase(at=0, beds=2, ramp_s=2),
            TimelinePhase(at=5, beds=4, ramp_s=0),
        ])
        self.assertEqual(tl.admission_time(0), 1.0)
        self.assertEqual(tl.admission_time(1), 2.0)
        self.assertEqual(tl.admission_time(2), 5.0)
        self.assertEqual(tl.admission_time(3), 5.0)

    def test_decreasing_targets_rejected(self):
        with self.assertRaises(ValueError):
            Timeline([TimelinePhase(0, 4), TimelinePhase(10, 2)])

    def test_bad_phase_values_rejected(self):
        with self.assertRaises(ValueError):
            TimelinePhase(at=-1, beds=2)
        with self.assertRaises(ValueError):
            TimelinePhase(at=0, beds=-1)
        with self.assertRaises(ValueError):
            TimelinePhase(at=0, beds=2, ramp_s=-1)

    def test_phases_sort_by_start_time(self):
        tl = Timeline([TimelinePhase(30, 8, 20), TimelinePhase(0, 4, 10)])
        self.assertEqual(tl.occupied_at(5), 2)
        self.assertEqual(tl.max_beds, 8)


class TestTimelineWard(unittest.TestCase):
    def test_beds_come_online_as_timeline_admits_them(self):
        ward = Ward(
            beds=4,
            timeline=Timeline([
                TimelinePhase(at=0, beds=2, ramp_s=2),
                TimelinePhase(at=5, beds=4, ramp_s=0),
            ]),
            seed=11,
        )
        snap = ward.tick()  # t=1: bed 0 admitted at t=1
        self.assertTrue(snap["beds"][0]["online"])
        self.assertFalse(snap["beds"][1]["online"])
        self.assertFalse(snap["beds"][1]["admitted"])
        snap = ward.tick()  # t=2: bed 1 admitted at t=2
        self.assertTrue(snap["beds"][1]["online"])
        self.assertFalse(snap["beds"][2]["online"])
        for _ in range(3):  # t=5: instant phase admits beds 2 and 3
            snap = ward.tick()
        self.assertTrue(all(b["online"] for b in snap["beds"]))

    def test_timeline_target_above_bed_count_rejected(self):
        with self.assertRaises(ValueError):
            Ward(beds=2, timeline=Timeline([TimelinePhase(0, 3)]))

    def test_ramp_up_scenario_loads_and_fills(self):
        cfg = load_scenario(os.path.join(HERE, "..", "scenarios", "ramp-up.json"))
        self.assertEqual(cfg["beds"], 12)
        self.assertEqual(len(cfg["timeline"].phases), 3)
        ward = Ward(beds=cfg["beds"], rate_hz=cfg["rate_hz"], profiles=cfg["profiles"], chaos=cfg["chaos"], timeline=cfg["timeline"], seed=12)
        snap = ward.tick()  # t=1: no bed admitted yet (first at t=2.5)
        self.assertFalse(any(b["online"] for b in snap["beds"]))
        for _ in range(69):  # t=70: last ramp ends at t=70
            snap = ward.tick()
        self.assertTrue(all(b["online"] for b in snap["beds"]))

    def test_cli_once_with_ramp_up_scenario(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main([os.path.join(HERE, "..", "scenarios", "ramp-up.json"), "--once"])
        self.assertEqual(rc, 0)
        snap = json.loads(buf.getvalue())
        self.assertEqual(len(snap["beds"]), 12)
        self.assertFalse(any(b["online"] for b in snap["beds"]))


class TestScenario(unittest.TestCase):
    def test_example_scenario_loads(self):
        cfg = load_scenario(os.path.join(HERE, "..", "scenarios", "example.json"))
        self.assertEqual(cfg["beds"], 12)
        self.assertEqual(len(cfg["chaos"]), 4)
        ward = Ward(beds=cfg["beds"], rate_hz=cfg["rate_hz"], profiles=cfg["profiles"], chaos=cfg["chaos"], seed=9)
        snap = ward.tick()
        self.assertEqual(len(snap["beds"]), 12)

    def test_bad_profile_rejected(self):
        path = os.path.join(HERE, "..", "scenarios", "example.json")
        cfg = load_scenario(path)
        with self.assertRaises(ValueError):
            Ward(beds=2, profiles=["not-a-profile"])

    def test_unknown_chaos_type_rejected(self):
        with self.assertRaises(ValueError):
            ChaosEvent("meteor", at=1, duration=1)

    def test_cli_once_prints_a_snapshot(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--beds", "2", "--once"])
        self.assertEqual(rc, 0)
        snap = json.loads(buf.getvalue())
        self.assertEqual(len(snap["beds"]), 2)


class TestWebSocketFraming(unittest.TestCase):
    def test_accept_key_matches_rfc6455_example(self):
        # The worked example from RFC 6455, section 1.3.
        self.assertEqual(
            accept_key("dGhlIHNhbXBsZSBub25jZQ=="),
            "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=",
        )

    def test_encode_read_frame_round_trip(self):
        for payload in (b"hello", b"x" * 200, b"y" * 70000):
            buf = io.BytesIO(encode_frame(payload))
            fin, opcode, out = read_frame(buf)
            self.assertTrue(fin)
            self.assertEqual(opcode, 1)
            self.assertEqual(out, payload)

    def test_read_frame_unmasks_client_payload(self):
        mask = b"\x37\xfa\x21\x3d"
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(b"Hello"))
        frame = bytes([0x81, 0x80 | 5]) + mask + masked
        fin, opcode, out = read_frame(io.BytesIO(frame))
        self.assertTrue(fin)
        self.assertEqual(opcode, 1)
        self.assertEqual(out, b"Hello")

    def test_read_frame_empty_on_clean_eof(self):
        self.assertEqual(read_frame(io.BytesIO(b"")), (False, None, b""))


class WsClient:
    """Minimal WebSocket client for tests (masked frames, like a browser)."""

    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.buf = b""
        self.key = base64.b64encode(os.urandom(16)).decode()
        req = (
            "GET /ws HTTP/1.1\r\nHost: 127.0.0.1\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % self.key
        )
        self.sock.sendall(req.encode())
        head = self._read_until(b"\r\n\r\n")
        lines = head.decode().split("\r\n")
        self.status = int(lines[0].split()[1])
        self.headers = {}
        for line in lines[1:]:
            if line:
                k, v = line.split(": ", 1)
                self.headers[k.lower()] = v

    def _read_until(self, sep):
        while sep not in self.buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("EOF waiting for %r" % sep)
            self.buf += chunk
        out, self.buf = self.buf.split(sep, 1)
        return out + sep

    def _read_exact(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("EOF while reading frame")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def read_frame(self):
        head = self._read_exact(2)
        opcode = head[0] & 0x0F
        length = head[1] & 0x7F
        if length == 126:
            length = struct.unpack(">H", self._read_exact(2))[0]
        elif length == 127:
            length = struct.unpack(">Q", self._read_exact(8))[0]
        payload = self._read_exact(length) if length else b""
        return opcode, payload

    def read_until_opcode(self, opcode, limit=20):
        for _ in range(limit):
            got, payload = self.read_frame()
            if got == opcode:
                return payload
        raise AssertionError("no frame with opcode %d in %d frames" % (opcode, limit))

    def send_frame(self, payload, opcode=0x1, fin=True):
        if isinstance(payload, str):
            payload = payload.encode()
        mask = os.urandom(4)
        first = (0x80 if fin else 0x00) | opcode
        n = len(payload)
        if n < 126:
            header = bytes([first, 0x80 | n])
        elif n < 65536:
            header = bytes([first, 0x80 | 126]) + struct.pack(">H", n)
        else:
            header = bytes([first, 0x80 | 127]) + struct.pack(">Q", n)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(header + mask + masked)

    def close(self):
        self.sock.close()


class TestWebSocketEndpoint(unittest.TestCase):
    def setUp(self):
        self.ward = Ward(beds=4, rate_hz=20.0, seed=5)
        self.server, self.port = serve_in_thread(self.ward)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_handshake_returns_101_and_correct_accept(self):
        ws = WsClient(self.port)
        try:
            self.assertEqual(ws.status, 101)
            self.assertEqual(ws.headers.get("upgrade"), "websocket")
            self.assertEqual(
                ws.headers.get("sec-websocket-accept"), accept_key(ws.key)
            )
        finally:
            ws.close()

    def test_streams_tick_frames_with_beds_and_alarms(self):
        ws = WsClient(self.port)
        try:
            first = json.loads(ws.read_until_opcode(1))
            second = json.loads(ws.read_until_opcode(1))
            for msg in (first, second):
                self.assertEqual(len(msg["beds"]), 4)
                self.assertTrue(all("heart_rate" in b for b in msg["beds"] if b["online"]))
                self.assertIn("total_raised", msg["alarms"])
                self.assertIn("rate_per_min", msg["alarms"])
                self.assertEqual(len(msg["alarms"]["beds"]), 4)
            self.assertGreater(second["t"], first["t"])
        finally:
            ws.close()

    def test_ping_gets_pong(self):
        ws = WsClient(self.port)
        try:
            ws.send_frame("hello", opcode=0x9)
            self.assertEqual(ws.read_until_opcode(0xA), b"hello")
        finally:
            ws.close()

    def test_close_handshake(self):
        ws = WsClient(self.port)
        ws.send_frame(b"", opcode=0x8)
        # A tick frame may land before the close echo; skip past it.
        ws.read_until_opcode(0x8)
        # Server closes the socket after replying to close.
        with self.assertRaises(ConnectionError):
            ws.read_frame()
        ws.close()

    def test_fragmented_client_message_is_accepted(self):
        ws = WsClient(self.port)
        try:
            ws.send_frame("hel", opcode=0x1, fin=False)
            ws.send_frame("lo", opcode=0x0, fin=True)
            # Stream keeps ticking after the fragmented message.
            msg = json.loads(ws.read_until_opcode(1))
            self.assertEqual(len(msg["beds"]), 4)
        finally:
            ws.close()

    def test_ws_without_upgrade_headers_is_400(self):
        status, body = get(self.port, "/ws")
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body)["error"], "expected a WebSocket upgrade")

    def test_ws_is_503_while_partitioned(self):
        ward = Ward(beds=2, chaos=[ChaosEvent("partition", at=1, duration=5)], seed=4)
        ward.tick()  # t=1: partitioned
        server, port = serve_in_thread(ward)
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
            try:
                conn.request(
                    "GET",
                    "/ws",
                    headers={
                        "Upgrade": "websocket",
                        "Connection": "Upgrade",
                        "Sec-WebSocket-Key": "dGhlIHNhbXBsZSBub25jZQ==",
                        "Sec-WebSocket-Version": "13",
                    },
                )
                resp = conn.getresponse()
                self.assertEqual(resp.status, 503)
            finally:
                conn.close()
        finally:
            server.shutdown()
            server.server_close()


class TestRecording(unittest.TestCase):
    def _recorded(self, ward, ticks, seed=1):
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=seed) as rec:
            ward.recorder = rec
            snaps = [ward.tick() for _ in range(ticks)]
        return path, snaps

    def test_recorder_writes_header_and_ticks(self):
        ward = Ward(beds=2, seed=1)
        path, snaps = self._recorded(ward, 3)
        with open(path) as f:
            lines = [json.loads(line) for line in f if line.strip()]
        self.assertEqual(lines[0]["type"], "header")
        self.assertEqual(lines[0]["beds"], 2)
        self.assertEqual(lines[0]["rate_hz"], 1.0)
        self.assertEqual(lines[0]["seed"], 1)
        self.assertEqual(len(lines) - 1, 3)
        for line, snap in zip(lines[1:], snaps):
            self.assertEqual(line["type"], "tick")
            self.assertEqual(line["t"], snap["t"])
            self.assertEqual(len(line["beds"]), 2)

    def test_recorder_counts_ticks(self):
        ward = Ward(beds=2, seed=1)
        path, _ = self._recorded(ward, 4)
        with open(path) as f:
            self.assertEqual(sum(1 for _ in f), 5)  # header + 4 ticks

    def test_summary_counts_ticks_duration_and_readings(self):
        ward = Ward(beds=2, seed=1)
        path, _ = self._recorded(ward, 5)
        s = summarize(path)
        self.assertEqual(s["ticks"], 5)
        self.assertEqual(s["first_t"], 1.0)
        self.assertEqual(s["last_t"], 5.0)
        self.assertEqual(s["duration_s"], 4.0)
        self.assertEqual(s["readings_per_bed"], {0: 5, 1: 5})
        self.assertEqual(s["offline_ticks_per_bed"], {})
        self.assertEqual(s["alarms_raised"], 0)

    def test_summary_counts_offline_ticks_and_alarms(self):
        ward = Ward(
            beds=2,
            seed=7,
            chaos=[
                ChaosEvent("dropout", at=1, duration=3, bed=0),
                ChaosEvent("alarm_storm", at=1, duration=5, beds=[1]),
            ],
        )
        path, _ = self._recorded(ward, 5, seed=7)
        s = summarize(path)
        self.assertEqual(s["ticks"], 5)
        self.assertEqual(s["offline_ticks_per_bed"], {0: 3})
        self.assertEqual(s["readings_per_bed"], {0: 2, 1: 5})
        self.assertGreaterEqual(s["alarms_raised"], 1)

    def test_summary_of_empty_recording(self):
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        Recorder(path, 2, 1.0, seed=1).close()
        s = summarize(path)
        self.assertEqual(s["ticks"], 0)
        self.assertIsNone(s["first_t"])
        self.assertIsNone(s["duration_s"])
        self.assertEqual(s["beds"], 2)

    def test_iter_ticks_replays_snapshots(self):
        ward = Ward(beds=2, seed=1)
        path, snaps = self._recorded(ward, 3)
        replayed = list(iter_ticks(path))
        self.assertEqual(len(replayed), 3)
        for replayed_snap, snap in zip(replayed, snaps):
            self.assertEqual(replayed_snap["t"], snap["t"])
            self.assertEqual(replayed_snap["beds"], snap["beds"])

    def test_cli_record_once_writes_file(self):
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--beds", "2", "--once", "--record", path])
        self.assertEqual(rc, 0)
        snap = json.loads(buf.getvalue())
        self.assertEqual(len(snap["beds"]), 2)
        s = summarize(path)
        self.assertEqual(s["ticks"], 1)
        self.assertEqual(s["beds"], 2)

    def test_cli_summary_prints_json(self):
        ward = Ward(beds=2, seed=1)
        path, _ = self._recorded(ward, 3)
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--summary", path])
        self.assertEqual(rc, 0)
        s = json.loads(buf.getvalue())
        self.assertEqual(s["ticks"], 3)
        self.assertEqual(s["readings_per_bed"], {"0": 3, "1": 3})

    def test_cli_replay_prints_tick_lines(self):
        ward = Ward(beds=2, seed=1)
        path, snaps = self._recorded(ward, 2)
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--replay", path])
        self.assertEqual(rc, 0)
        lines = [json.loads(line) for line in buf.getvalue().splitlines()]
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0]["t"], snaps[0]["t"])
        self.assertNotIn("type", lines[0])


class TestAcuity(unittest.TestCase):
    def test_effective_ranges_widen_with_acuity(self):
        lo1, hi1 = effective_ranges("stable", 1)["heart_rate"]
        lo3, hi3 = effective_ranges("stable", 3)["heart_rate"]
        lo4, hi4 = effective_ranges("stable", 4)["heart_rate"]
        self.assertEqual((lo3, hi3), PROFILES["stable"]["heart_rate"])
        self.assertLess(lo1, lo3)
        self.assertGreater(hi1, hi3)
        self.assertGreater(lo4, lo3)
        self.assertLess(hi4, hi3)

    def test_effective_ranges_stay_inside_plausible_envelope(self):
        for acuity in (1, 2, 3, 4):
            for profile in PROFILES:
                ranges = effective_ranges(profile, acuity)
                self.assertGreaterEqual(ranges["spo2"][1], 88.0)
                self.assertLessEqual(ranges["spo2"][1], 100.0)
                self.assertGreaterEqual(ranges["heart_rate"][0], 30.0)

    def test_validate_acuity_rejects_bad_values(self):
        for bad in (0, 5, -1, "1", 2.5, None, True):
            with self.assertRaises(ValueError):
                validate_acuity(bad)

    def test_monitor_defaults_to_acuity_3_and_reports_it(self):
        m = Monitor(0, "stable", rng=random.Random(1))
        self.assertEqual(m.acuity, 3)
        reading = m.tick(1.0)
        self.assertEqual(reading["acuity"], 3)
        self.assertEqual(m.alarm_summary(1.0)["acuity"], 3)

    def test_monitor_rejects_bad_acuity(self):
        with self.assertRaises(ValueError):
            Monitor(0, "stable", rng=random.Random(1), acuity=9)

    def test_critical_patient_swings_more_than_low_acuity(self):
        means = {}
        for acuity in (1, 4):
            m = Monitor(0, "stable", rng=random.Random(11), acuity=acuity)
            prev = None
            total = 0.0
            n = 0
            for t in range(1, 501):
                r = m.tick(float(t))
                if prev is not None:
                    total += abs(r["heart_rate"] - prev)
                    n += 1
                prev = r["heart_rate"]
            means[acuity] = total / n
        self.assertGreater(means[1], means[4] * 2)

    def test_critical_patient_raises_more_alarms(self):
        raised = {}
        for acuity in (1, 4):
            m = Monitor(0, "hypoxic", rng=random.Random(7), acuity=acuity)
            for t in range(1, 601):
                m.tick(float(t))
            raised[acuity] = m.total_raised
        self.assertGreater(raised[1], raised[4] * 2)

    def test_ward_acuities(self):
        ward = Ward(beds=2, profiles=["stable", "stable"], acuities=[1, 4], seed=1)
        self.assertEqual([m.acuity for m in ward.monitors], [1, 4])
        snap = ward.tick()
        self.assertEqual([r["acuity"] for r in snap["beds"]], [1, 4])

    def test_scenario_acuity(self):
        cfg = load_scenario(os.path.join(HERE, "..", "scenarios", "acuity.json"))
        self.assertEqual(cfg["acuities"], [1, 2, 3, 4])
        ward = build_ward(cfg, seed=42)
        snap = ward.tick()
        self.assertEqual(snap["beds"][0]["acuity"], 1)
        self.assertEqual(snap["beds"][0]["profile"], "tachycardic")
        self.assertEqual(snap["beds"][3]["acuity"], 4)

    def test_scenario_rejects_bad_acuity(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"beds": 1, "patients": [{"profile": "stable", "acuity": 0}]}, f)
            path = f.name
        try:
            with self.assertRaises(ValueError):
                load_scenario(path)
        finally:
            os.unlink(path)


class TestStaffing(unittest.TestCase):
    def test_shift_is_day_midday_and_night_after_19(self):
        s = Staffing(start_hour=8)
        self.assertEqual(s.shift_at(0), "day")        # 08:00
        self.assertEqual(s.shift_at(36000), "day")    # 18:00
        self.assertEqual(s.shift_at(39600), "night")  # 19:00
        self.assertEqual(s.shift_at(79200), "night")  # 06:00 next day
        self.assertEqual(s.shift_at(82800), "day")    # 07:00 next day
        self.assertEqual(s.shift_at(86400), "day")    # 08:00 next day

    def test_on_shift_counts_follow_the_roster(self):
        s = Staffing(
            day={"nurse": 3, "doctor": 1, "tech": 1},
            night={"nurse": 1, "doctor": 1, "tech": 0},
            start_hour=8,
        )
        self.assertEqual(s.on_shift(0)["nurse"], 3)
        self.assertEqual(s.on_shift(39600)["nurse"], 1)
        self.assertEqual(s.on_shift(39600)["tech"], 0)

    def test_handover_is_the_first_fifteen_minutes_of_a_shift(self):
        s = Staffing(start_hour=7)
        self.assertTrue(s.in_handover(0))       # shift just started
        self.assertTrue(s.in_handover(899))
        self.assertFalse(s.in_handover(900))
        self.assertTrue(s.in_handover(43200))   # 19:00, night shift starts
        self.assertFalse(s.in_handover(44100))

    def test_load_factor_is_one_when_adequate_and_grows_with_overload(self):
        s = Staffing(day={"nurse": 3}, night={"nurse": 3}, start_hour=8)
        self.assertEqual(s.load_factor(12, 0), 1.0)   # 4 per nurse
        self.assertEqual(s.load_factor(6, 0), 1.0)    # 2 per nurse
        s = Staffing(day={"nurse": 2}, night={"nurse": 2}, start_hour=8)
        self.assertEqual(s.load_factor(12, 0), 1.5)   # 6 per nurse
        s = Staffing(day={"nurse": 1}, night={"nurse": 1}, start_hour=8)
        self.assertEqual(s.load_factor(12, 0), 3.0)   # 12 per nurse

    def test_load_factor_rises_during_handover(self):
        s = Staffing(day={"nurse": 3}, night={"nurse": 3}, start_hour=7)
        self.assertEqual(s.load_factor(12, 0), 1.5)
        self.assertEqual(s.load_factor(12, 900), 1.0)

    def test_no_nurse_on_shift_is_not_adequate(self):
        s = Staffing(day={"nurse": 0}, night={"nurse": 0}, start_hour=8)
        self.assertIsNone(s.patients_per_nurse(12, 0))
        self.assertEqual(s.load_factor(12, 0), 4.0)
        self.assertFalse(s.summary(0, 12)["adequate"])

    def test_staffing_rejects_bad_roster(self):
        with self.assertRaises(ValueError):
            Staffing(day={"nurse": -1})
        with self.assertRaises(ValueError):
            Staffing(day={"surgeon": 1})
        with self.assertRaises(ValueError):
            Staffing(day={"nurse": 1.5})
        with self.assertRaises(ValueError):
            Staffing(start_hour=24)

    def _storm_ward(self, nurses, ticks=400):
        staffing = {
            "day": {"nurse": nurses, "doctor": 1, "tech": 1},
            "night": {"nurse": nurses, "doctor": 1, "tech": 0},
            "start_hour": 8,
        }
        chaos = [ChaosEvent("alarm_storm", 0, 600, beds=list(range(12)))]
        ward = Ward(beds=12, rate_hz=1.0, chaos=chaos, seed=42, staffing=staffing)
        for _ in range(ticks):
            ward.tick()
        return ward

    def test_on_ack_callback_fires_with_the_acked_alarm(self):
        # The staffing model reports every acknowledgement back
        # through on_ack, with the alarm's bed, name, and raise
        # and ack times — the ward uses it to track which of a
        # storm's alarms the nurses have got to. Off by default.
        s = Staffing(day={"nurse": 3}, night={"nurse": 3}, start_hour=8)
        self.assertIsNone(s.on_ack)
        seen = []
        s.on_ack = seen.append
        s.alarm_raised(0, "tachycardia", 0.0, 12)
        s.tick(29.0, 12, [0])
        self.assertEqual(seen, [])
        s.tick(30.0, 12, [0])
        self.assertEqual(len(seen), 1)
        self.assertEqual(
            seen[0],
            {
                "bed": 0,
                "alarm": "tachycardia",
                "raised_t": 0.0,
                "ack_t": 30.0,
            },
        )
        self.assertEqual(s.pending_alarm_keys(), set())

    def test_pending_alarm_keys_lists_unacked_alarms(self):
        s = Staffing(day={"nurse": 3}, night={"nurse": 3}, start_hour=8)
        s.alarm_raised(0, "tachycardia", 0.0, 12)
        s.alarm_raised(1, "low_spo2", 5.0, 12)
        self.assertEqual(
            s.pending_alarm_keys(),
            {(0.0, 0, "tachycardia"), (5.0, 1, "low_spo2")},
        )
        s.tick(30.0, 12, [0, 1])
        self.assertEqual(
            s.pending_alarm_keys(), {(5.0, 1, "low_spo2")}
        )

    def test_understaffing_measurably_worsens_time_to_ack(self):
        full = self._storm_ward(3).staffing_summary()
        thin = self._storm_ward(1).staffing_summary()
        # Same seeded vitals, so both wards raised the same alarms.
        self.assertEqual(full["alarms"]["raised"], thin["alarms"]["raised"])
        self.assertGreater(thin["alarms"]["raised"], 0)
        self.assertEqual(full["alarms"]["acked"], full["alarms"]["raised"])
        self.assertEqual(thin["alarms"]["acked"], thin["alarms"]["raised"])
        self.assertEqual(full["alarms"]["mean_time_to_ack_s"], 30.0)
        self.assertEqual(thin["alarms"]["mean_time_to_ack_s"], 90.0)
        self.assertFalse(full["adequate"] is False)
        self.assertFalse(thin["adequate"])

    def test_understaffing_delays_vitals_checks(self):
        full = self._storm_ward(3).staffing_summary()
        thin = self._storm_ward(1).staffing_summary()
        self.assertEqual(full["checks"]["delayed"], 0)
        self.assertGreater(thin["checks"]["delayed"], 0)
        self.assertLess(thin["checks"]["performed"], full["checks"]["performed"])

    def test_snapshot_and_ward_summary_carry_staffing(self):
        ward = self._storm_ward(3, ticks=10)
        snap = ward.tick()
        self.assertIn("staffing", snap)
        self.assertEqual(snap["staffing"]["shift"], "day")
        self.assertEqual(snap["staffing"]["occupied_beds"], 12)
        summary = ward.staffing_summary()
        self.assertEqual(summary["alarms"]["raised"], snap["staffing"]["alarms"]["raised"])

    def test_staffing_endpoint_serves_json_and_is_503_while_partitioned(self):
        ward = Ward(beds=2, seed=1)
        ward.tick()
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/staffing")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["occupied_beds"], 2)
            self.assertIn("mean_time_to_ack_s", data["alarms"])
            ward.partitioned = True
            status, _ = get(port, "/staffing")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_staffing(self):
        cfg = load_scenario(os.path.join(HERE, "..", "scenarios", "staffing.json"))
        self.assertEqual(cfg["staffing"].roster["night"]["nurse"], 1)
        ward = build_ward(cfg, seed=42)
        snap = ward.tick()
        self.assertEqual(snap["staffing"]["on_shift"]["nurse"], 3)

    def test_scenario_rejects_bad_staffing(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"beds": 1, "staffing": {"day": {"nurse": -2}}}, f)
            path = f.name
        try:
            with self.assertRaises(ValueError):
                load_scenario(path)
        finally:
            os.unlink(path)


class TestTurnover(unittest.TestCase):
    def _ward(self, beds=2, cleaning_s=10.0, **kw):
        ward = Ward(beds=beds, cleaning_s=cleaning_s, seed=42, **kw)
        ward.tick()
        return ward

    def test_discharge_moves_bed_to_cleaning_and_stops_readings(self):
        ward = self._ward()
        ward.discharge(0)
        snap = ward.tick()
        bed = snap["beds"][0]
        self.assertFalse(bed["online"])
        self.assertFalse(bed["admitted"])
        self.assertEqual(bed["state"], "cleaning")
        self.assertTrue(snap["beds"][1]["online"])
        summary = snap["turnover"]
        self.assertEqual(summary["occupied"], 1)
        self.assertEqual(summary["cleaning"], 1)
        self.assertEqual(summary["available"], 0)
        self.assertEqual(summary["beds"][0]["state"], "cleaning")
        self.assertEqual(summary["beds"][0]["cleaning_until"], 11.0)
        self.assertEqual(summary["total_turnovers"], 1)

    def test_discharged_bed_is_not_immediately_readmittable(self):
        ward = self._ward()
        ward.discharge(0)
        with self.assertRaises(ValueError):
            ward.admit(0)
        # Still cleaning after 5 of the 10 turnover seconds.
        for _ in range(5):
            ward.tick()
        with self.assertRaises(ValueError):
            ward.admit(0)

    def test_bed_becomes_available_after_turnover(self):
        ward = self._ward()
        ward.discharge(0)
        for _ in range(10):
            ward.tick()
        # Discharged at t=1, cleaning_s 10: available at t=11.
        snap = ward.tick()
        self.assertEqual(snap["beds"][0]["state"], "available")
        ward.admit(0, profile="febrile")
        snap = ward.tick()
        reading = snap["beds"][0]
        self.assertTrue(reading["online"])
        self.assertEqual(reading["profile"], "febrile")
        self.assertEqual(reading["seq"], 1)

    def test_new_admission_gets_fresh_vitals(self):
        ward = self._ward()
        first = ward.tick()["beds"][0]
        ward.discharge(0)
        for _ in range(11):
            ward.tick()
        ward.admit(0, profile="stable")
        reading = ward.tick()["beds"][0]
        self.assertEqual(reading["seq"], 1)
        self.assertNotEqual(reading["heart_rate"], first["heart_rate"])

    def test_turnover_summary_tracks_counts_and_cleaning_time(self):
        ward = self._ward()
        ward.discharge(0)
        for _ in range(11):
            ward.tick()
        ward.admit(0)
        ward.tick()
        ward.discharge(0)
        summary = ward.turnover_summary()
        self.assertEqual(summary["beds"][0]["turnovers"], 2)
        self.assertEqual(summary["beds"][0]["total_cleaning_s"], 20.0)
        self.assertEqual(summary["total_turnovers"], 2)
        self.assertEqual(summary["total_cleaning_s"], 20.0)

    def test_discharge_of_unoccupied_bed_raises(self):
        ward = self._ward()
        ward.discharge(0)
        with self.assertRaises(ValueError):
            ward.discharge(0)
        with self.assertRaises(ValueError):
            ward.discharge(99)

    def test_admit_of_occupied_bed_raises(self):
        ward = self._ward()
        with self.assertRaises(ValueError):
            ward.admit(0)

    def test_timeline_does_not_readmit_a_cleaning_bed(self):
        timeline = Timeline([TimelinePhase(0, 2, ramp_s=0)])
        ward = self._ward(timeline=timeline)
        ward.discharge(0)
        for _ in range(5):
            ward.tick()
        # Timeline admission time (t=0) has passed, but the bed is
        # still cleaning, so it stays offline.
        snap = ward.tick()
        self.assertFalse(snap["beds"][0]["online"])
        self.assertEqual(snap["beds"][0]["state"], "cleaning")
        for _ in range(5):
            ward.tick()
        # Turnover done at t=11: the timeline refills the bed.
        snap = ward.tick()
        self.assertTrue(snap["beds"][0]["online"])

    def test_discharge_chaos_event_fires_once(self):
        ward = self._ward(
            chaos=[ChaosEvent("discharge", 5, bed=0)],
        )
        for _ in range(3):
            ward.tick()
        self.assertEqual(ward.turnover_summary()["total_turnovers"], 0)
        ward.tick()  # t=5: discharge fires
        self.assertEqual(ward.turnover_summary()["total_turnovers"], 1)
        for _ in range(20):
            ward.tick()
        self.assertEqual(ward.turnover_summary()["total_turnovers"], 1)

    def test_discharge_event_without_duration_is_valid(self):
        ev = ChaosEvent("discharge", 5, bed=0)
        self.assertEqual(ev.duration, 0)
        with self.assertRaises(ValueError):
            ChaosEvent("dropout", 5, bed=0)
        with self.assertRaises(ValueError):
            ChaosEvent("dropout", 5, 0, bed=0)

    def test_scenario_turnover(self):
        cfg = load_scenario(os.path.join(HERE, "..", "scenarios", "turnover.json"))
        self.assertEqual(cfg["cleaning_s"], 10.0)
        ward = build_ward(cfg, seed=42)
        for _ in range(5):
            ward.tick()
        snap = ward.tick()  # t=6: bed 1 discharged at t=5, cleaning
        self.assertEqual(snap["beds"][1]["state"], "cleaning")
        self.assertTrue(snap["beds"][2]["online"])
        for _ in range(9):
            ward.tick()
        snap = ward.tick()  # t=16: bed 1 cleaned (t=15) and refilled
        self.assertTrue(snap["beds"][1]["online"])
        self.assertEqual(snap["beds"][2]["state"], "cleaning")
        ward.tick()
        snap = ward.tick()  # t=18: bed 2 cleaned and refilled too
        self.assertTrue(snap["beds"][1]["online"])
        self.assertTrue(snap["beds"][2]["online"])

    def test_scenario_rejects_bad_cleaning_s(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"beds": 1, "cleaning_s": 0}, f)
            path = f.name
        try:
            with self.assertRaises(ValueError):
                load_scenario(path)
        finally:
            os.unlink(path)

    def test_turnover_endpoint_serves_json_and_is_503_while_partitioned(self):
        ward = Ward(beds=2, cleaning_s=10.0, seed=1)
        ward.tick()
        ward.discharge(0)
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/turnover")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["occupied"], 1)
            self.assertEqual(data["cleaning"], 1)
            self.assertEqual(data["beds"][0]["state"], "cleaning")
            ward.partitioned = True
            status, _ = get(port, "/turnover")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()


class TestMeds(unittest.TestCase):
    def test_validate_med_rejects_bad_values(self):
        from ward.meds import validate_med

        for bad in (
            {"name": "", "every_s": 3600},
            {"name": "insulin"},
            {"name": "insulin", "every_s": 0},
            {"name": "insulin", "every_s": -60},
            {"name": "insulin", "every_s": 3600, "first_at": -1},
            {"name": "insulin", "every_s": 3600, "grace_s": 0},
            "insulin",
        ):
            with self.assertRaises(ValueError, msg=repr(bad)):
                validate_med(bad)
        self.assertEqual(
            validate_med({"name": "insulin", "every_s": 3600}),
            {"name": "insulin", "every_s": 3600.0, "first_at": 0.0, "grace_s": 600.0},
        )

    def test_interaction_warnings(self):
        from ward.meds import MedSchedule

        sched = MedSchedule(0, [
            {"name": "warfarin", "every_s": 7200},
            {"name": "Aspirin", "every_s": 7200},
        ])
        self.assertEqual(
            sched.warnings,
            [{"meds": ["aspirin", "warfarin"], "warning": "bleeding risk"}],
        )
        plain = MedSchedule(1, [{"name": "metoprolol", "every_s": 3600}])
        self.assertEqual(plain.warnings, [])

    def test_dose_given_on_time_with_adequate_staffing(self):
        ward = Ward(
            beds=1,
            meds=[[{"name": "metoprolol", "every_s": 3600, "first_at": 0}]],
            seed=42,
        )
        for _ in range(40):
            ward.tick()
        summary = ward.meds_summary()
        self.assertEqual(summary["total_given"], 1)
        self.assertEqual(summary["total_late"], 0)
        self.assertEqual(summary["total_missed"], 0)
        self.assertEqual(summary["beds"][0]["history"][0]["status"], "given")
        self.assertEqual(summary["beds"][0]["history"][0]["delay_s"], 30.0)

    def test_dose_is_late_when_understaffed(self):
        # 64 beds, one nurse: load factor 16, so a dose takes 480 s
        # to administer — past the 300 s late mark but inside the
        # 600 s grace window, so it is given, late.
        ward = Ward(
            beds=64,
            staffing=Staffing(day={"nurse": 1, "doctor": 1, "tech": 0}),
            meds=[[{"name": "metoprolol", "every_s": 3600}]] + [[] for _ in range(63)],
            seed=42,
        )
        for _ in range(500):
            ward.tick()
        summary = ward.meds_summary()
        self.assertEqual(summary["total_given"], 1)
        self.assertEqual(summary["total_late"], 1)
        self.assertEqual(summary["beds"][0]["history"][0]["delay_s"], 480.0)

    def test_dose_missed_when_delay_exceeds_grace(self):
        from ward.meds import MedSchedule

        sched = MedSchedule(0, [
            {"name": "insulin", "every_s": 3600, "first_at": 0, "grace_s": 60},
        ])
        sched.tick(0, 4.0)  # no nurse on shift: 120 s delay, grace 60 s
        self.assertEqual(sched.missed, 0)
        sched.tick(60, 4.0)
        self.assertEqual(sched.missed, 1)
        self.assertEqual(sched.missed_active, {"insulin"})
        self.assertEqual(sched.history[0]["status"], "missed")
        # Next dose, given on time, clears the missed-dose alarm.
        sched.tick(3600, 1.0)
        sched.tick(3630, 1.0)
        self.assertEqual(sched.given, 1)
        self.assertEqual(sched.missed_active, set())

    def test_missed_dose_raises_an_alarm_in_the_reading(self):
        ward = Ward(
            beds=1,
            staffing=Staffing(day={"nurse": 0, "doctor": 1, "tech": 0}),
            meds=[[{"name": "insulin", "every_s": 3600, "first_at": 0, "grace_s": 60}]],
            seed=42,
        )
        for _ in range(59):
            ward.tick()
        snap = ward.tick()  # t=60: grace expires, dose missed
        self.assertIn("missed_dose", snap["beds"][0]["alarms"])
        self.assertEqual(ward.meds_summary()["total_missed"], 1)
        history = ward.monitors[0].alarm_history
        self.assertTrue(any(e["alarm"] == "missed_dose" for e in history))

    def test_snapshot_carries_meds(self):
        ward = Ward(
            beds=1,
            meds=[[{"name": "metoprolol", "every_s": 3600}]],
            seed=42,
        )
        snap = ward.tick()
        self.assertIn("meds", snap)
        self.assertEqual(snap["meds"]["beds"][0]["meds"], ["metoprolol"])

    def test_meds_endpoint_serves_json_and_is_503_while_partitioned(self):
        ward = Ward(
            beds=2,
            meds=[[{"name": "metoprolol", "every_s": 3600}], []],
            seed=1,
        )
        ward.tick()
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/meds")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["beds"][0]["meds"], ["metoprolol"])
            self.assertEqual(data["beds"][1]["meds"], [])
            ward.partitioned = True
            status, _ = get(port, "/meds")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_discharge_resets_meds(self):
        ward = Ward(
            beds=1,
            cleaning_s=10.0,
            meds=[[{"name": "metoprolol", "every_s": 3600}]],
            seed=42,
        )
        for _ in range(40):
            ward.tick()
        self.assertEqual(ward.meds_summary()["total_given"], 1)
        ward.discharge(0)
        summary = ward.meds_summary()
        self.assertEqual(summary["total_given"], 0)
        self.assertEqual(summary["beds"][0]["history"], [])

    def test_scenario_meds(self):
        cfg = load_scenario(os.path.join(HERE, "..", "scenarios", "meds.json"))
        ward = build_ward(cfg, seed=42)
        snap = ward.tick()
        self.assertEqual(
            snap["meds"]["beds"][0]["warnings"],
            [{"meds": ["aspirin", "warfarin"], "warning": "bleeding risk"}],
        )
        self.assertEqual(
            snap["meds"]["beds"][3]["warnings"],
            [{"meds": ["lisinopril", "spironolactone"], "warning": "hyperkalaemia risk"}],
        )
        # Day shift (18:00-19:00) is adequately staffed: the 0 s doses
        # are given. After 19:00 one nurse covers 12 beds, so the
        # time-critical insulin (60 s grace) is missed at night while
        # the 600 s grace doses are still given, late or on time.
        for _ in range(3699):
            ward.tick()
        summary = ward.meds_summary()
        self.assertGreater(summary["total_given"], 0)
        self.assertEqual(summary["total_missed"], 1)
        self.assertEqual(summary["beds"][1]["doses"]["missed"], 1)

    def test_stockout_event_requires_a_medication(self):
        from ward.chaos import ChaosEvent

        for bad in (None, "", "   ", 42):
            with self.assertRaises(ValueError, msg=repr(bad)):
                ChaosEvent("stockout", 5, 60, med=bad)
        ev = ChaosEvent("stockout", 5, 60, med="Insulin")
        self.assertEqual(ev.med, "insulin")
        with self.assertRaises(ValueError):
            ChaosEvent("stockout", 5, 0, med="insulin")

    def test_dose_skipped_during_stockout(self):
        from ward.meds import MedSchedule

        sched = MedSchedule(0, [
            {"name": "insulin", "every_s": 3600, "first_at": 0},
        ])
        sched.tick(0, 1.0, {"insulin"})
        self.assertEqual(sched.stockout, 1)
        self.assertEqual(sched.given, 0)
        self.assertEqual(sched.history[0]["status"], "stockout")
        self.assertIsNone(sched.history[0]["admin_t"])
        self.assertEqual(sched.missed_active, {"insulin"})
        self.assertEqual(sched.stockout_active, {"insulin"})
        # Next dose, after the stockout ends, is given and clears the flag.
        sched.tick(3600, 1.0)
        self.assertEqual(sched.stockout_active, set())
        sched.tick(3630, 1.0)
        self.assertEqual(sched.given, 1)
        self.assertEqual(sched.missed_active, set())
        self.assertEqual(sched.history[1]["status"], "given")

    def test_stockout_raises_missed_dose_alarm_and_counts(self):
        from ward.chaos import ChaosEvent

        ward = Ward(
            beds=1,
            meds=[[{"name": "insulin", "every_s": 3600, "first_at": 0}]],
            chaos=[ChaosEvent("stockout", 0, 60, bed=0, med="insulin")],
            seed=42,
        )
        snap = ward.tick()  # t=1: insulin due at 0, pharmacy is out
        self.assertIn("missed_dose", snap["beds"][0]["alarms"])
        self.assertEqual(snap["meds"]["beds"][0]["stockouts"], ["insulin"])
        self.assertEqual(ward.meds_summary()["total_stockout"], 1)
        history = ward.monitors[0].alarm_history
        self.assertTrue(any(e["alarm"] == "missed_dose" for e in history))
        for _ in range(60):
            ward.tick()  # stockout over at t=60
        self.assertEqual(
            ward.meds_summary()["beds"][0]["stockouts"], []
        )

    def test_stockout_only_affects_that_medication(self):
        from ward.chaos import ChaosEvent

        ward = Ward(
            beds=2,
            meds=[
                [{"name": "metoprolol", "every_s": 3600, "first_at": 0}],
                [{"name": "insulin", "every_s": 3600, "first_at": 0}],
            ],
            chaos=[ChaosEvent("stockout", 0, 3600, med="insulin")],
            seed=42,
        )
        for _ in range(40):
            ward.tick()
        summary = ward.meds_summary()
        self.assertEqual(summary["beds"][0]["doses"]["given"], 1)
        self.assertEqual(summary["beds"][0]["doses"]["stockout"], 0)
        self.assertEqual(summary["beds"][1]["doses"]["given"], 0)
        self.assertEqual(summary["beds"][1]["doses"]["stockout"], 1)
        self.assertEqual(summary["total_stockout"], 1)

    def test_scenario_stockout(self):
        cfg = load_scenario(os.path.join(HERE, "..", "scenarios", "stockout.json"))
        ward = build_ward(cfg, seed=42)
        for _ in range(3700):
            ward.tick()
        summary = ward.meds_summary()
        # Insulin due at 0 is given; due at 1200 and 2400 fall inside
        # the 5-3005 s stockout and are skipped; due at 3600 is given.
        self.assertEqual(summary["beds"][1]["doses"]["stockout"], 2)
        self.assertEqual(summary["beds"][1]["doses"]["given"], 2)
        self.assertEqual(summary["total_stockout"], 2)
        self.assertEqual(summary["total_given"], 4)
        self.assertEqual(
            [h["status"] for h in summary["beds"][1]["history"]],
            ["given", "stockout", "stockout", "given"],
        )

    def test_scenario_rejects_bad_meds(self):
        for patients in (
            [{"meds": [{"name": "insulin", "every_s": 0}]}],
            [{"meds": [{"name": "insulin", "every_s": 3600},
                       {"name": "Insulin", "every_s": 1800}]}],
        ):
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
                json.dump({"beds": 1, "patients": patients}, f)
                path = f.name
            try:
                with self.assertRaises(ValueError):
                    load_scenario(path)
            finally:
                os.unlink(path)
class TestTriage(unittest.TestCase):
    def _ward(self, beds=2, cleaning_s=10.0, **kw):
        ward = Ward(beds=beds, cleaning_s=cleaning_s, seed=42, **kw)
        ward.tick()
        return ward

    def test_arrival_waits_while_ward_is_full(self):
        ward = self._ward()
        self.assertTrue(ward.triage_arrive(2, "febrile"))
        snap = ward.tick()
        self.assertEqual(snap["triage"]["waiting_total"], 1)
        self.assertEqual(snap["triage"]["waiting"][0]["acuity"], 2)
        self.assertEqual(snap["triage"]["waiting"][0]["profile"], "febrile")
        self.assertEqual(snap["triage"]["admitted"], 0)
        self.assertEqual(snap["triage"]["diverted"], 0)

    def test_patient_admitted_when_bed_frees_up(self):
        ward = self._ward()
        ward.triage_arrive(2, "febrile")  # arrives at t=1
        ward.discharge(0)
        for _ in range(9):
            ward.tick()
        # Discharged at t=1, cleaning 10 s: bed 0 free at t=11.
        snap = ward.tick()
        self.assertTrue(snap["beds"][0]["online"])
        self.assertEqual(snap["beds"][0]["profile"], "febrile")
        self.assertEqual(snap["beds"][0]["acuity"], 2)
        self.assertEqual(snap["beds"][0]["seq"], 1)
        self.assertEqual(snap["triage"]["waiting_total"], 0)
        self.assertEqual(snap["triage"]["admitted"], 1)
        self.assertEqual(snap["triage"]["mean_wait_s"], 10.0)
        self.assertEqual(snap["triage"]["max_wait_s"], 10.0)

    def test_critical_patient_jumps_the_queue(self):
        ward = self._ward()
        ward.triage_arrive(4, "stable")  # t=1
        ward.tick()  # t=2
        ward.triage_arrive(3, "febrile")  # t=2
        ward.tick()  # t=3
        ward.triage_arrive(1, "hypoxic")  # t=3, critical, arrives last
        ward.discharge(0)
        for _ in range(10):
            ward.tick()
        snap = ward.tick()  # t=14: bed 0 free (discharged t=3, +10)
        self.assertEqual(snap["beds"][0]["acuity"], 1)
        self.assertEqual(snap["beds"][0]["profile"], "hypoxic")
        # The critical patient waited 10 s; the others still wait,
        # acuity 3 ahead of acuity 4.
        waiting = snap["triage"]["waiting"]
        self.assertEqual([w["acuity"] for w in waiting], [3, 4])
        self.assertEqual(snap["triage"]["mean_wait_s"], 10.0)

    def test_fifo_within_one_acuity(self):
        ward = self._ward()
        ward.triage_arrive(2, "stable")  # t=1
        ward.tick()  # t=2
        ward.triage_arrive(2, "febrile")  # t=2
        ward.discharge(0)
        ward.discharge(1)
        for _ in range(10):
            ward.tick()
        snap = ward.tick()  # t=13: both beds free (discharged t=2, +10)
        self.assertEqual(snap["beds"][0]["profile"], "stable")
        self.assertEqual(snap["beds"][1]["profile"], "febrile")
        self.assertEqual(snap["triage"]["admitted"], 2)
        # Waits 11 s and 10 s: admitted at t=12, arrived at t=1 and t=2.
        self.assertEqual(snap["triage"]["mean_wait_s"], 10.5)
        self.assertEqual(snap["triage"]["max_wait_s"], 11.0)

    def test_queue_full_diverts_arrivals(self):
        ward = self._ward(triage={"capacity": 2})
        self.assertTrue(ward.triage_arrive(2))
        self.assertTrue(ward.triage_arrive(3))
        self.assertFalse(ward.triage_arrive(1))  # diverted
        self.assertFalse(ward.triage_arrive(4))  # diverted
        summary = ward.triage_summary()
        self.assertEqual(summary["waiting_total"], 2)
        self.assertEqual(summary["diverted"], 2)
        self.assertEqual(summary["waiting_by_acuity"], {"1": 0, "2": 1, "3": 1, "4": 0})
        # A freed bed admits one patient, making room for the next arrival.
        ward.discharge(0)
        for _ in range(11):
            ward.tick()
        self.assertTrue(ward.triage_arrive(1))
        self.assertEqual(ward.triage_summary()["waiting_total"], 2)

    def test_wait_metrics_track_longest_current_wait(self):
        ward = self._ward()
        ward.triage_arrive(3)  # t=1
        ward.tick()  # t=2
        ward.tick()  # t=3
        summary = ward.triage_summary()
        self.assertEqual(summary["longest_wait_s"], 2.0)
        self.assertEqual(summary["mean_wait_s"], 0.0)
        self.assertEqual(summary["max_wait_s"], 0.0)

    def test_wait_alarm_raised_at_threshold(self):
        ward = self._ward(triage={"wait_thresholds": {"1": 10}})
        ward.triage_arrive(1, "hypoxic")  # t=1
        for _ in range(9):
            ward.tick()
        # t=10: waited 9 s, under the 10 s threshold, no alarm yet.
        summary = ward.triage_summary()
        self.assertEqual(summary["wait_alarms_active"], 0)
        self.assertEqual(summary["wait_alarms_raised"], 0)
        self.assertFalse(summary["waiting"][0]["wait_alarm"])
        snap = ward.tick()  # t=11: waited 10 s, alarm raises at t=11
        self.assertEqual(snap["triage"]["wait_alarms_active"], 1)
        self.assertEqual(snap["triage"]["wait_alarms_raised"], 1)
        waiting = snap["triage"]["waiting"][0]
        self.assertTrue(waiting["wait_alarm"])
        self.assertEqual(waiting["wait_alarm_t"], 11.0)
        self.assertEqual(waiting["wait_threshold_s"], 10.0)
        history = snap["triage"]["wait_alarm_history"]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["acuity"], 1)
        self.assertEqual(history[0]["raised_t"], 11.0)
        self.assertIsNone(history[0]["cleared_t"])
        # The alarm raises once: a later tick does not re-raise it.
        ward.tick()  # t=12
        summary = ward.triage_summary()
        self.assertEqual(summary["wait_alarms_raised"], 1)
        self.assertEqual(len(summary["wait_alarm_history"]), 1)

    def test_wait_alarm_clears_on_admission(self):
        ward = self._ward(triage={"wait_thresholds": {"1": 5}})
        ward.triage_arrive(1, "hypoxic")  # t=1
        for _ in range(5):
            ward.tick()
        # t=6: waited 5 s, alarm raised at t=6.
        summary = ward.triage_summary()
        self.assertEqual(summary["wait_alarms_active"], 1)
        ward.discharge(0)  # t=6, cleaning 10 s: bed 0 free at t=16
        for _ in range(10):
            ward.tick()
        snap = ward.tick()  # t=17: patient admitted at t=16
        self.assertEqual(snap["triage"]["admitted"], 1)
        self.assertEqual(snap["triage"]["wait_alarms_active"], 0)
        self.assertEqual(snap["triage"]["wait_alarms_raised"], 1)
        history = snap["triage"]["wait_alarm_history"]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["raised_t"], 6.0)
        self.assertEqual(history[0]["cleared_t"], 16.0)

    def test_wait_thresholds_differ_by_acuity(self):
        # Defaults: acuity 1 gets 300 s, acuity 4 gets 3600 s.
        ward = self._ward()
        ward.triage_arrive(1, "hypoxic")  # t=1
        ward.triage_arrive(4, "stable")  # t=1
        for _ in range(300):
            ward.tick()
        # t=301: the critical patient has waited 300 s (alarm), the
        # low-acuity patient has waited 300 s of 3600 s (no alarm).
        summary = ward.triage_summary()
        self.assertEqual(
            summary["wait_thresholds_s"],
            {"1": 300.0, "2": 900.0, "3": 1800.0, "4": 3600.0},
        )
        self.assertEqual(summary["wait_alarms_active"], 1)
        waiting = {w["acuity"]: w for w in summary["waiting"]}
        self.assertTrue(waiting[1]["wait_alarm"])
        self.assertFalse(waiting[4]["wait_alarm"])

    def test_wait_threshold_validation(self):
        from ward.triage import TriageQueue

        with self.assertRaises(ValueError):
            TriageQueue(wait_thresholds={"5": 10})
        with self.assertRaises(ValueError):
            TriageQueue(wait_thresholds={"1": 0})
        with self.assertRaises(ValueError):
            TriageQueue(wait_thresholds={"1": -5})
        with self.assertRaises(ValueError):
            TriageQueue(wait_thresholds={"1": "soon"})
        with self.assertRaises(ValueError):
            TriageQueue(wait_thresholds="soon")
        # A partial override keeps the defaults for the rest.
        queue = TriageQueue(wait_thresholds={"1": 60, 4: 120})
        self.assertEqual(queue.wait_thresholds[1], 60.0)
        self.assertEqual(queue.wait_thresholds[2], 900.0)
        self.assertEqual(queue.wait_thresholds[4], 120.0)

    def test_triage_does_not_take_a_cleaning_bed(self):
        ward = self._ward()
        ward.triage_arrive(1, "hypoxic")
        ward.discharge(0)
        for _ in range(5):
            ward.tick()
        # Still cleaning at t=7: patient waits, bed stays offline.
        snap = ward.tick()
        self.assertFalse(snap["beds"][0]["online"])
        self.assertEqual(snap["beds"][0]["state"], "cleaning")
        self.assertEqual(snap["triage"]["waiting_total"], 1)
        self.assertEqual(snap["triage"]["admitted"], 0)

    def test_triage_does_not_steal_timeline_beds(self):
        timeline = Timeline([TimelinePhase(0, 1, ramp_s=0)])
        ward = self._ward(beds=2, timeline=timeline)
        # Only bed 0 is admitted by the timeline; bed 1 is unadmitted
        # and "available", but it belongs to the timeline, not triage.
        ward.triage_arrive(1, "hypoxic")
        for _ in range(5):
            ward.tick()
        snap = ward.tick()
        self.assertFalse(snap["beds"][1]["online"])
        self.assertEqual(snap["triage"]["waiting_total"], 1)
        self.assertEqual(snap["triage"]["admitted"], 0)

    def test_scheduled_arrivals_and_priority_admission(self):
        ward = self._ward(
            beds=2,
            triage={
                "capacity": 4,
                "arrivals": [
                    {"at": 0, "acuity": 3, "profile": "stable"},
                    {"at": 1, "acuity": 1, "profile": "hypoxic"},
                ],
            },
        )
        ward.discharge(0)
        for _ in range(10):
            ward.tick()
        snap = ward.tick()  # t=12: bed 0 free, critical patient admitted
        self.assertEqual(snap["beds"][0]["acuity"], 1)
        self.assertEqual(snap["triage"]["admitted"], 1)
        self.assertEqual(snap["triage"]["waiting_total"], 1)
        self.assertEqual(snap["triage"]["waiting"][0]["acuity"], 3)

    def test_triage_validation(self):
        from ward.triage import TriageQueue

        with self.assertRaises(ValueError):
            TriageQueue(capacity=0)
        with self.assertRaises(ValueError):
            TriageQueue(arrivals=[{"at": -1, "acuity": 2}])
        with self.assertRaises(ValueError):
            TriageQueue(arrivals=[{"at": 0, "acuity": 5}])
        with self.assertRaises(ValueError):
            TriageQueue(arrivals=[{"at": 0, "acuity": 2, "profile": "nope"}])
        with self.assertRaises(ValueError):
            TriageQueue(arrivals=[{"acuity": 2}])
        ward = self._ward()
        with self.assertRaises(ValueError):
            ward.triage_arrive(0)
        with self.assertRaises(ValueError):
            ward.triage_arrive(2, "nope")
        with self.assertRaises(ValueError):
            Ward(beds=2, triage="nope")

    def test_triage_endpoint_serves_json_and_is_503_while_partitioned(self):
        ward = Ward(beds=2, cleaning_s=10.0, seed=1)
        ward.tick()
        ward.triage_arrive(2, "febrile")
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/triage")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["waiting_total"], 1)
            self.assertEqual(data["capacity"], 8)
            self.assertEqual(data["waiting"][0]["acuity"], 2)
            ward.partitioned = True
            status, _ = get(port, "/triage")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_triage_in_snapshot(self):
        ward = Ward(beds=2, cleaning_s=10.0, seed=1)
        ward.tick()
        ward.triage_arrive(1, "hypoxic")
        snap = ward.tick()
        self.assertIn("triage", snap)
        self.assertEqual(snap["triage"]["waiting_total"], 1)

    def test_scenario_triage(self):
        cfg = load_scenario(os.path.join(HERE, "..", "scenarios", "triage.json"))
        self.assertEqual(cfg["triage"].capacity, 5)
        ward = build_ward(cfg, seed=42)
        for _ in range(15):
            ward.tick()
        snap = ward.tick()  # t=16: bed 1 freed at t=15, critical patient in
        self.assertTrue(snap["beds"][1]["online"])
        self.assertEqual(snap["beds"][1]["acuity"], 1)
        self.assertEqual(snap["beds"][1]["profile"], "hypoxic")
        self.assertEqual(snap["triage"]["admitted"], 1)
        self.assertEqual(snap["triage"]["mean_wait_s"], 15.0)
        self.assertEqual(snap["triage"]["waiting_total"], 4)
        for _ in range(2):
            ward.tick()
        snap = ward.tick()  # t=19: bed 2 freed at t=18, second critical in
        self.assertTrue(snap["beds"][2]["online"])
        self.assertEqual(snap["beds"][2]["acuity"], 1)
        self.assertEqual(snap["triage"]["admitted"], 2)
        self.assertEqual(snap["triage"]["mean_wait_s"], 12.0)
        self.assertEqual(snap["triage"]["max_wait_s"], 15.0)
        self.assertEqual(snap["triage"]["waiting_total"], 3)

    def test_scenario_wait_alarm(self):
        cfg = load_scenario(os.path.join(HERE, "..", "scenarios", "wait-alarm.json"))
        self.assertEqual(cfg["triage"].wait_thresholds[1], 5.0)
        self.assertEqual(cfg["triage"].wait_thresholds[4], 20.0)
        ward = build_ward(cfg, seed=42)
        for _ in range(5):
            ward.tick()
        # t=5: the critical patient (arrived t=0) has waited 5 s and
        # raised a wait-time alarm; the acuity-4 patient (arrived
        # t=2) has waited 3 s of 20 s, no alarm yet.
        summary = ward.triage_summary()
        self.assertEqual(summary["wait_alarms_active"], 1)
        self.assertEqual(summary["wait_alarms_raised"], 1)
        self.assertEqual(summary["wait_alarm_history"][0]["raised_t"], 5.0)
        self.assertEqual(summary["wait_alarm_history"][0]["acuity"], 1)
        for _ in range(17):
            ward.tick()
        # t=22: the acuity-4 patient has waited 20 s and raised one too.
        summary = ward.triage_summary()
        self.assertEqual(summary["wait_alarms_active"], 2)
        self.assertEqual(summary["wait_alarms_raised"], 2)
        self.assertEqual(summary["wait_alarm_history"][1]["raised_t"], 22.0)
        self.assertEqual(summary["wait_alarm_history"][1]["acuity"], 4)

    def test_scenario_rejects_bad_triage(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"beds": 1, "triage": {"capacity": 0}}, f)
            path = f.name
        try:
            with self.assertRaises(ValueError):
                load_scenario(path)
        finally:
            os.unlink(path)


class TestBoarding(unittest.TestCase):
    def _ward(self, beds=2, cleaning_s=10.0, **kw):
        ward = Ward(beds=beds, cleaning_s=cleaning_s, seed=42, **kw)
        ward.tick()
        return ward

    def _full_ward(self):
        # Queue of 1, boarding of 1, both occupied: one patient
        # waiting (t=1), one boarding (t=2).
        ward = self._ward(triage={"capacity": 1, "boarding_capacity": 1})
        self.assertTrue(ward.triage_arrive(3, "stable"))  # t=1, queue
        ward.tick()  # t=2
        self.assertTrue(ward.triage_arrive(3, "febrile"))  # t=2, boards
        return ward

    def test_boarding_takes_overflow_when_queue_full(self):
        ward = self._full_ward()
        summary = ward.triage_summary()
        self.assertEqual(summary["waiting_total"], 1)
        self.assertEqual(summary["boarding_total"], 1)
        self.assertEqual(summary["boarded"], 1)
        self.assertEqual(summary["boarding_capacity"], 1)
        self.assertEqual(summary["diverted"], 0)
        self.assertEqual(summary["boarding"][0]["profile"], "febrile")
        self.assertEqual(summary["boarding"][0]["arrival_t"], 2.0)
        self.assertEqual(summary["longest_boarding_wait_s"], 0.0)

    def test_boarding_full_diverts_arrivals(self):
        ward = self._full_ward()
        self.assertFalse(ward.triage_arrive(1, "hypoxic"))  # diverted
        self.assertFalse(ward.triage_arrive(4))  # diverted
        summary = ward.triage_summary()
        self.assertEqual(summary["waiting_total"], 1)
        self.assertEqual(summary["boarding_total"], 1)
        self.assertEqual(summary["diverted"], 2)

    def test_boarding_off_by_default(self):
        ward = self._ward(triage={"capacity": 1})
        self.assertEqual(ward.triage.boarding_capacity, 0)
        self.assertTrue(ward.triage_arrive(3))
        self.assertFalse(ward.triage_arrive(3))  # diverted, no boarding
        self.assertEqual(ward.triage_summary()["boarding_total"], 0)
        self.assertEqual(ward.triage_summary()["diverted"], 1)

    def test_boarded_patient_admitted_before_queued_patient(self):
        ward = self._full_ward()
        ward.discharge(0)  # t=2, bed 0 free at t=12
        for _ in range(10):
            ward.tick()
        snap = ward.tick()  # t=12: the boarded patient takes bed 0,
        # even though the queued patient arrived first.
        self.assertEqual(snap["beds"][0]["profile"], "febrile")
        self.assertEqual(snap["triage"]["boarding_total"], 0)
        self.assertEqual(snap["triage"]["waiting_total"], 1)
        self.assertEqual(snap["triage"]["admitted"], 1)
        self.assertEqual(snap["triage"]["mean_boarding_wait_s"], 10.0)
        self.assertEqual(snap["triage"]["max_boarding_wait_s"], 10.0)
        self.assertEqual(snap["triage"]["mean_wait_s"], 0.0)
        ward.discharge(1)  # t=13, bed 1 free at t=23
        for _ in range(10):
            ward.tick()
        snap = ward.tick()  # t=24: the queued patient takes bed 1.
        self.assertEqual(snap["beds"][1]["profile"], "stable")
        self.assertEqual(snap["triage"]["waiting_total"], 0)
        self.assertEqual(snap["triage"]["admitted"], 2)
        self.assertEqual(snap["triage"]["mean_wait_s"], 22.0)

    def test_boarded_patient_raises_wait_alarm(self):
        ward = self._ward(
            triage={
                "capacity": 1,
                "boarding_capacity": 1,
                "wait_thresholds": {"3": 5},
            }
        )
        ward.triage_arrive(3, "stable")  # t=1, queue
        ward.tick()  # t=2
        ward.triage_arrive(3, "febrile")  # t=2, boards
        for _ in range(4):
            ward.tick()
        # t=6: the queued patient (arrived t=1) has waited 5 s and
        # raised an alarm; the boarded one (arrived t=2) has not.
        summary = ward.triage_summary()
        self.assertEqual(summary["wait_alarms_active"], 1)
        self.assertFalse(summary["boarding"][0]["wait_alarm"])
        snap = ward.tick()  # t=7: the boarded patient waited 5 s too.
        self.assertEqual(snap["triage"]["wait_alarms_active"], 2)
        self.assertEqual(snap["triage"]["wait_alarms_raised"], 2)
        self.assertTrue(snap["triage"]["boarding"][0]["wait_alarm"])
        self.assertEqual(snap["triage"]["boarding"][0]["wait_alarm_t"], 7.0)
        history = snap["triage"]["wait_alarm_history"]
        self.assertEqual(len(history), 2)
        self.assertFalse(history[0]["boarding"])
        self.assertTrue(history[1]["boarding"])
        self.assertEqual(history[1]["raised_t"], 7.0)
        # The alarm raises once: a later tick does not re-raise it.
        ward.tick()  # t=8
        self.assertEqual(ward.triage_summary()["wait_alarms_raised"], 2)

    def test_boarded_wait_alarm_clears_on_admission(self):
        ward = self._ward(
            triage={
                "capacity": 1,
                "boarding_capacity": 1,
                "wait_thresholds": {"3": 5},
            }
        )
        ward.triage_arrive(3, "stable")  # t=1, queue
        ward.tick()  # t=2
        ward.triage_arrive(3, "febrile")  # t=2, boards
        for _ in range(5):
            ward.tick()
        # t=7: the boarded patient's alarm has raised.
        self.assertEqual(ward.triage_summary()["wait_alarms_active"], 2)
        ward.discharge(0)  # t=7, bed 0 free at t=17
        for _ in range(10):
            ward.tick()
        snap = ward.tick()  # t=17: boarded patient admitted, alarm clears.
        self.assertEqual(snap["triage"]["wait_alarms_active"], 1)
        history = snap["triage"]["wait_alarm_history"]
        boarded = [e for e in history if e["boarding"]]
        self.assertEqual(len(boarded), 1)
        self.assertEqual(boarded[0]["cleared_t"], 17.0)

    def test_boarding_wait_metrics(self):
        ward = self._full_ward()
        ward.tick()  # t=3
        ward.tick()  # t=4
        summary = ward.triage_summary()
        self.assertEqual(summary["longest_boarding_wait_s"], 2.0)
        self.assertEqual(summary["mean_boarding_wait_s"], 0.0)
        self.assertEqual(summary["max_boarding_wait_s"], 0.0)

    def test_boarding_capacity_validation(self):
        from ward.triage import TriageQueue

        self.assertEqual(TriageQueue().boarding_capacity, 0)
        for bad in (-1, 1.5, "1", True):
            with self.assertRaises(ValueError):
                TriageQueue(boarding_capacity=bad)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(
                {"beds": 1, "triage": {"boarding_capacity": -1}}, f
            )
            path = f.name
        try:
            with self.assertRaises(ValueError):
                load_scenario(path)
        finally:
            os.unlink(path)

    def test_arrivals_view_carries_boarding_and_diverting(self):
        ward = self._ward(triage={"capacity": 1, "boarding_capacity": 1})
        view = ward.arrivals_summary()
        self.assertEqual(view["boarding_total"], 0)
        self.assertEqual(view["boarding_capacity"], 1)
        self.assertEqual(view["boarded"], 0)
        self.assertFalse(view["diverting"])
        ward.triage_arrive(3)  # t=1, queue full, boarding still open
        view = ward.arrivals_summary()
        self.assertFalse(view["diverting"])
        ward.tick()  # t=2
        ward.triage_arrive(3)  # t=2, boards: queue and boarding full now
        view = ward.arrivals_summary()
        self.assertTrue(view["diverting"])
        self.assertEqual(view["boarding_total"], 1)
        self.assertEqual(view["boarded"], 1)
        self.assertEqual(view["diverted"], 0)
        ward.triage_arrive(1)  # t=2, diverted
        view = ward.arrivals_summary()
        self.assertEqual(view["diverted"], 1)
        self.assertEqual(view["diverted_last_hour"], 1)

    def test_boarding_in_snapshot_and_arrivals_endpoint(self):
        ward = self._full_ward()
        snap = ward.tick()  # t=3
        self.assertEqual(snap["triage"]["boarding_total"], 1)
        self.assertEqual(snap["triage"]["boarded"], 1)
        self.assertEqual(snap["arrivals"]["boarding_total"], 1)
        self.assertEqual(snap["arrivals"]["boarded"], 1)
        self.assertTrue(snap["arrivals"]["diverting"])
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/arrivals")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["boarding_total"], 1)
            self.assertEqual(data["boarding_capacity"], 1)
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_boarding(self):
        cfg = load_scenario(os.path.join(HERE, "..", "scenarios", "boarding.json"))
        self.assertEqual(cfg["triage"].capacity, 1)
        self.assertEqual(cfg["triage"].boarding_capacity, 1)
        ward = build_ward(cfg, seed=42)
        ward.tick()  # t=1: first arrival queues, second boards
        ward.tick()  # t=2: third arrival (critical) diverted
        summary = ward.triage_summary()
        self.assertEqual(summary["waiting_total"], 1)
        self.assertEqual(summary["boarding_total"], 1)
        self.assertEqual(summary["boarded"], 1)
        self.assertEqual(summary["diverted"], 1)
        for _ in range(13):
            ward.tick()
        snap = ward.tick()  # t=16: bed 0 freed at t=15, boarded patient in
        self.assertEqual(snap["beds"][0]["profile"], "febrile")
        self.assertEqual(snap["triage"]["admitted"], 1)
        self.assertEqual(snap["triage"]["mean_boarding_wait_s"], 14.0)
        for _ in range(2):
            ward.tick()
        snap = ward.tick()  # t=19: bed 1 freed at t=18, queued patient in
        self.assertEqual(snap["beds"][1]["profile"], "stable")
        self.assertEqual(snap["triage"]["admitted"], 2)
        self.assertEqual(snap["triage"]["mean_wait_s"], 18.0)
        self.assertEqual(snap["triage"]["waiting_total"], 0)
        self.assertEqual(snap["triage"]["boarding_total"], 0)


class TestBoardingFullAlarm(unittest.TestCase):
    def _ward(self, beds=2, cleaning_s=10.0, **kw):
        ward = Ward(beds=beds, cleaning_s=cleaning_s, seed=42, **kw)
        ward.tick()
        return ward

    def _full_ward(self):
        # Queue of 1, boarding of 1, both occupied: one patient
        # waiting (t=1), one boarding (t=2).
        ward = self._ward(triage={"capacity": 1, "boarding_capacity": 1})
        self.assertTrue(ward.triage_arrive(3, "stable"))  # t=1, queue
        ward.tick()  # t=2
        self.assertTrue(ward.triage_arrive(3, "febrile"))  # t=2, boards
        return ward

    def test_alarm_raises_when_boarding_full_and_arrival_diverts(self):
        ward = self._full_ward()
        summary = ward.triage_summary()
        self.assertEqual(summary["boarding_full_alarms_raised"], 0)
        self.assertFalse(summary["boarding_full_alarm_active"])
        self.assertEqual(summary["boarding_full_alarm_history"], [])
        self.assertFalse(ward.triage_arrive(1, "hypoxic"))  # t=2, diverted
        summary = ward.triage_summary()
        self.assertEqual(summary["boarding_full_alarms_raised"], 1)
        self.assertTrue(summary["boarding_full_alarm_active"])
        self.assertEqual(summary["boarding_full_diverted"], 1)
        self.assertEqual(
            summary["boarding_full_alarm_history"],
            [
                {
                    "raised_t": 2.0,
                    "cleared_t": None,
                    "diverted": 1,
                    "hook_retries": 0,
                    "hook_final_status": "not_invoked",
                    "hook_invoked": False,
                    "hook_errors": [],
                }
            ],
        )

    def test_further_diversions_count_against_active_episode(self):
        ward = self._full_ward()
        ward.triage_arrive(1, "hypoxic")  # t=2, diverted: raises
        ward.triage_arrive(4)  # t=2, diverted: same episode
        ward.triage_arrive(2)  # t=2, diverted: same episode
        summary = ward.triage_summary()
        self.assertEqual(summary["boarding_full_alarms_raised"], 1)
        self.assertTrue(summary["boarding_full_alarm_active"])
        self.assertEqual(summary["boarding_full_diverted"], 3)
        self.assertEqual(
            summary["boarding_full_alarm_history"],
            [
                {
                    "raised_t": 2.0,
                    "cleared_t": None,
                    "diverted": 3,
                    "hook_retries": 0,
                    "hook_final_status": "not_invoked",
                    "hook_invoked": False,
                    "hook_errors": [],
                }
            ],
        )
        self.assertEqual(summary["diverted"], 3)

    def test_alarm_clears_when_boarded_patient_admitted(self):
        ward = self._full_ward()
        ward.triage_arrive(1, "hypoxic")  # t=2, diverted: raises
        ward.discharge(0)  # t=2, bed 0 free at t=12 (cleaning is 10 s)
        for _ in range(9):
            ward.tick()
        # t=11: the bed is still cleaning, the alarm is still active.
        self.assertTrue(ward.triage_summary()["boarding_full_alarm_active"])
        snap = ward.tick()  # t=12: bed 0 free, boarded patient admitted.
        self.assertEqual(snap["beds"][0]["profile"], "febrile")
        summary = snap["triage"]
        self.assertEqual(summary["boarding_full_alarms_raised"], 1)
        self.assertFalse(summary["boarding_full_alarm_active"])
        self.assertEqual(summary["boarding_full_diverted"], 1)
        self.assertEqual(
            summary["boarding_full_alarm_history"],
            [
                {
                    "raised_t": 2.0,
                    "cleared_t": 12.0,
                    "diverted": 1,
                    "hook_retries": 0,
                    "hook_final_status": "not_invoked",
                    "hook_invoked": False,
                    "hook_errors": [],
                }
            ],
        )

    def test_second_episode_raises_after_boarding_refills(self):
        ward = self._full_ward()
        ward.triage_arrive(1, "hypoxic")  # t=2, diverted: first episode
        ward.discharge(0)  # t=2, bed 0 free at t=12 (cleaning is 10 s)
        for _ in range(10):
            ward.tick()
        # t=12: boarded patient admitted, first episode cleared.
        summary = ward.triage_summary()
        self.assertFalse(summary["boarding_full_alarm_active"])
        self.assertEqual(summary["boarding_full_alarms_raised"], 1)
        # The queue is still full (the stable patient waits), so the
        # next arrival boards, and the one after is diverted: a
        # second episode raises at t=12.
        self.assertTrue(ward.triage_arrive(3))  # boards
        self.assertFalse(ward.triage_arrive(4))  # diverted
        summary = ward.triage_summary()
        self.assertEqual(summary["boarding_full_alarms_raised"], 2)
        self.assertTrue(summary["boarding_full_alarm_active"])
        self.assertEqual(summary["boarding_full_diverted"], 2)
        self.assertEqual(
            summary["boarding_full_alarm_history"],
            [
                {
                    "raised_t": 2.0,
                    "cleared_t": 12.0,
                    "diverted": 1,
                    "hook_retries": 0,
                    "hook_final_status": "not_invoked",
                    "hook_invoked": False,
                    "hook_errors": [],
                },
                {
                    "raised_t": 12.0,
                    "cleared_t": None,
                    "diverted": 1,
                    "hook_retries": 0,
                    "hook_final_status": "not_invoked",
                    "hook_invoked": False,
                    "hook_errors": [],
                },
            ],
        )

    def test_no_alarm_when_boarding_off(self):
        ward = self._ward(triage={"capacity": 1})
        self.assertTrue(ward.triage_arrive(3))  # t=1, queue
        self.assertFalse(ward.triage_arrive(3))  # t=1, diverted, no boarding
        self.assertFalse(ward.triage_arrive(1))  # t=1, diverted again
        summary = ward.triage_summary()
        self.assertEqual(summary["diverted"], 2)
        self.assertEqual(summary["boarding_full_alarms_raised"], 0)
        self.assertFalse(summary["boarding_full_alarm_active"])
        self.assertEqual(summary["boarding_full_alarm_history"], [])
        self.assertEqual(summary["boarding_full_diverted"], 0)

    def test_arrivals_view_carries_boarding_full_alarm(self):
        ward = self._full_ward()
        view = ward.arrivals_summary()
        self.assertFalse(view["boarding_full_alarm"])
        self.assertEqual(view["boarding_full_alarms_raised"], 0)
        ward.triage_arrive(1)  # t=2, diverted: raises
        view = ward.arrivals_summary()
        self.assertTrue(view["boarding_full_alarm"])
        self.assertEqual(view["boarding_full_alarms_raised"], 1)
        ward.discharge(0)  # t=2, bed 0 free at t=12 (cleaning is 10 s)
        for _ in range(10):
            ward.tick()
        # t=12: boarded patient admitted, alarm cleared.
        view = ward.arrivals_summary()
        self.assertFalse(view["boarding_full_alarm"])
        self.assertEqual(view["boarding_full_alarms_raised"], 1)

    def test_alarm_in_snapshot_and_arrivals_endpoint(self):
        ward = self._full_ward()
        ward.triage_arrive(1)  # t=2, diverted: raises
        snap = ward.tick()  # t=3
        self.assertTrue(snap["triage"]["boarding_full_alarm_active"])
        self.assertEqual(snap["triage"]["boarding_full_alarms_raised"], 1)
        self.assertTrue(snap["arrivals"]["boarding_full_alarm"])
        self.assertEqual(snap["arrivals"]["boarding_full_alarms_raised"], 1)
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/arrivals")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertTrue(data["boarding_full_alarm"])
            self.assertEqual(data["boarding_full_alarms_raised"], 1)
            status, body = get(port, "/triage")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertTrue(data["boarding_full_alarm_active"])
            self.assertEqual(
                data["boarding_full_alarm_history"][0]["raised_t"], 2.0
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_boarding_full(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "boarding-full.json")
        )
        self.assertEqual(cfg["triage"].capacity, 1)
        self.assertEqual(cfg["triage"].boarding_capacity, 1)
        ward = build_ward(cfg, seed=42)
        ward.tick()  # t=1: first arrival queues, second boards
        ward.tick()  # t=2: third arrival (critical) diverted: raises
        summary = ward.triage_summary()
        self.assertEqual(summary["boarding_full_alarms_raised"], 1)
        self.assertTrue(summary["boarding_full_alarm_active"])
        self.assertEqual(
            summary["boarding_full_alarm_history"],
            [
                {
                    "raised_t": 2.0,
                    "cleared_t": None,
                    "diverted": 1,
                    "hook_retries": 0,
                    "hook_final_status": "not_invoked",
                    "hook_invoked": False,
                    "hook_errors": [],
                }
            ],
        )
        ward.tick()  # t=3: fourth arrival diverted: same episode
        summary = ward.triage_summary()
        self.assertEqual(summary["boarding_full_alarms_raised"], 1)
        self.assertEqual(summary["boarding_full_diverted"], 2)
        self.assertTrue(ward.arrivals_summary()["boarding_full_alarm"])
        for _ in range(12):
            ward.tick()
        snap = ward.tick()  # t=16
        # Bed 0 freed at t=15 and the boarded patient took it, so the
        # alarm cleared at t=15 with two diversions in the episode.
        self.assertEqual(snap["beds"][0]["profile"], "febrile")
        summary = snap["triage"]
        self.assertFalse(summary["boarding_full_alarm_active"])
        self.assertEqual(
            summary["boarding_full_alarm_history"],
            [
                {
                    "raised_t": 2.0,
                    "cleared_t": 15.0,
                    "diverted": 2,
                    "hook_retries": 0,
                    "hook_final_status": "not_invoked",
                    "hook_invoked": False,
                    "hook_errors": [],
                }
            ],
        )
        self.assertFalse(snap["arrivals"]["boarding_full_alarm"])
        for _ in range(2):
            ward.tick()
        snap = ward.tick()  # t=19: bed 1 freed at t=18, queued patient in
        self.assertEqual(snap["beds"][1]["profile"], "stable")
        self.assertEqual(snap["triage"]["admitted"], 2)
        self.assertEqual(snap["triage"]["mean_boarding_wait_s"], 14.0)
        self.assertEqual(snap["triage"]["mean_wait_s"], 18.0)

    def test_recorder_summary_carries_boarding_full_alarm(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "boarding-full.json")
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(20):
                    ward.tick()
            summary = summarize(path)
            self.assertEqual(
                summary["triage"]["boarding_full_alarms_raised"], 1
            )
            self.assertFalse(
                summary["triage"]["boarding_full_alarm_active"]
            )
            self.assertEqual(summary["triage"]["boarding_full_diverted"], 2)
            self.assertEqual(summary["triage"]["diverted"], 2)
        finally:
            os.unlink(path)


class TestDischargePlanning(unittest.TestCase):
    def _ward(self, beds=2, cleaning_s=10.0, **kw):
        ward = Ward(beds=beds, cleaning_s=cleaning_s, seed=42, **kw)
        ward.tick()
        return ward

    def test_planned_discharge_fires_at_expected_time(self):
        ward = self._ward(
            discharge_planning={
                "lead_time_s": 5,
                "orders": [{"bed": 0, "at": 0}],
            }
        )
        for _ in range(3):
            ward.tick()
        self.assertEqual(ward.turnover_summary()["occupied"], 2)
        snap = ward.tick()  # t=5: expected discharge
        self.assertEqual(snap["beds"][0]["state"], "cleaning")
        self.assertFalse(snap["beds"][0]["online"])
        summary = ward.discharge_summary()
        self.assertEqual(summary["planned"], 1)
        self.assertEqual(summary["discharged"], 1)
        self.assertEqual(summary["delayed"], 0)
        order = summary["orders"][0]
        self.assertEqual(order["status"], "discharged")
        self.assertEqual(order["ordered_t"], 0.0)
        self.assertEqual(order["expected_t"], 5.0)
        self.assertEqual(order["actual_t"], 5.0)
        self.assertEqual(order["delay_s"], 0.0)

    def test_discharge_delayed_when_cleaning_backed_up(self):
        ward = self._ward(
            cleaning_capacity=1,
            discharge_planning={
                "lead_time_s": 5,
                "orders": [{"bed": 0, "at": 0}, {"bed": 1, "at": 0}],
            },
        )
        for _ in range(4):
            ward.tick()
        snap = ward.tick()  # t=5: bed 0 cleans, bed 1 queues
        self.assertEqual(snap["beds"][0]["state"], "cleaning")
        self.assertTrue(snap["beds"][1]["online"])
        self.assertEqual(snap["turnover"]["beds"][1]["state"], "occupied")
        self.assertTrue(snap["turnover"]["beds"][1]["awaiting_cleaning"])
        self.assertEqual(snap["discharge"]["awaiting_cleaning"], 1)
        self.assertEqual(snap["discharge"]["pending"], 1)
        for _ in range(9):
            ward.tick()
        snap = ward.tick()  # t=15: bed 0 done, bed 1 starts cleaning
        self.assertEqual(snap["beds"][1]["state"], "cleaning")
        summary = ward.discharge_summary()
        self.assertEqual(summary["discharged"], 2)
        self.assertEqual(summary["delayed"], 1)
        self.assertEqual(summary["total_delay_s"], 10.0)
        self.assertEqual(summary["mean_delay_s"], 10.0)
        self.assertEqual(summary["orders"][1]["actual_t"], 15.0)
        self.assertEqual(summary["orders"][1]["delay_s"], 10.0)
        self.assertEqual(
            ward.turnover_summary()["total_discharge_delay_s"], 10.0
        )

    def test_queued_patient_still_monitored(self):
        ward = self._ward(
            cleaning_capacity=1,
            discharge_planning={
                "lead_time_s": 5,
                "orders": [{"bed": 0, "at": 0}, {"bed": 1, "at": 0}],
            },
        )
        for _ in range(5):
            ward.tick()
        # Bed 1 is awaiting a cleaning slot but still in the bed:
        # it keeps emitting readings while it waits.
        snap = ward.tick()
        reading = snap["beds"][1]
        self.assertTrue(reading["online"])
        self.assertIn("heart_rate", reading)
        self.assertEqual(snap["turnover"]["beds"][1]["state"], "occupied")
        self.assertTrue(snap["turnover"]["beds"][1]["awaiting_cleaning"])

    def test_order_cancelled_when_patient_discharged_early(self):
        ward = self._ward(
            chaos=[ChaosEvent("discharge", 3, bed=0)],
            discharge_planning={
                "lead_time_s": 5,
                "orders": [{"bed": 0, "at": 0}],
            },
        )
        for _ in range(5):
            ward.tick()
        summary = ward.discharge_summary()
        self.assertEqual(summary["orders"][0]["status"], "cancelled")
        self.assertEqual(summary["cancelled"], 1)
        self.assertEqual(summary["discharged"], 0)

    def test_live_order_uses_default_lead_time(self):
        ward = self._ward(discharge_planning={"lead_time_s": 5})
        order = ward.discharge_planner.place_order(1, ward.elapsed)
        self.assertEqual(order["expected_t"], 6.0)
        for _ in range(5):
            ward.tick()
        self.assertEqual(ward.turnover_summary()["beds"][1]["state"], "cleaning")

    def test_discharge_planning_validation(self):
        with self.assertRaises(ValueError):
            DischargePlanner(lead_time_s=0)
        with self.assertRaises(ValueError):
            DischargePlanner(orders=[{"bed": 0}])
        with self.assertRaises(ValueError):
            DischargePlanner(orders=[{"bed": -1, "at": 0}])
        with self.assertRaises(ValueError):
            DischargePlanner(orders=[{"bed": 0, "at": -1}])
        with self.assertRaises(ValueError):
            DischargePlanner(orders=[{"bed": 0, "at": 0, "lead_time_s": 0}])
        with self.assertRaises(ValueError):
            DischargePlanner(orders=[{"bed": 0, "at": 0, "lead_time_s": "soon"}])
        with self.assertRaises(ValueError):
            self._ward(
                discharge_planning={
                    "orders": [{"bed": 99, "at": 0}],
                }
            )
        with self.assertRaises(ValueError):
            Ward(beds=2, discharge_planning="tomorrow")

    def test_cleaning_capacity_validation(self):
        with self.assertRaises(ValueError):
            Ward(beds=2, cleaning_capacity=0)
        with self.assertRaises(ValueError):
            Ward(beds=2, cleaning_capacity=True)
        with self.assertRaises(ValueError):
            Ward(beds=2, cleaning_capacity=1.5)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"beds": 2, "cleaning_capacity": 0}, f)
            path = f.name
        try:
            with self.assertRaises(ValueError):
                load_scenario(path)
        finally:
            os.unlink(path)

    def test_chaos_discharge_queues_when_cleaning_full(self):
        ward = self._ward(
            cleaning_capacity=1,
            chaos=[
                ChaosEvent("discharge", 5, bed=0),
                ChaosEvent("discharge", 5, bed=1),
            ],
        )
        for _ in range(5):
            ward.tick()
        snap = ward.tick()  # t=6: bed 0 cleaning, bed 1 still in bed
        self.assertEqual(snap["beds"][0]["state"], "cleaning")
        self.assertTrue(snap["turnover"]["beds"][1]["awaiting_cleaning"])
        for _ in range(9):
            ward.tick()
        snap = ward.tick()  # t=15: bed 1 starts cleaning, 10 s late
        self.assertEqual(snap["beds"][1]["state"], "cleaning")
        self.assertEqual(
            ward.turnover_summary()["total_discharge_delay_s"], 10.0
        )

    def test_discharge_in_snapshot_and_endpoint(self):
        ward = self._ward(
            discharge_planning={
                "lead_time_s": 5,
                "orders": [{"bed": 0, "at": 0}],
            }
        )
        snap = ward.tick()
        self.assertIn("discharge", snap)
        self.assertEqual(snap["discharge"]["planned"], 1)
        self.assertEqual(snap["discharge"]["cleaning_capacity"], None)
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/discharge")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["planned"], 1)
            self.assertEqual(data["lead_time_s"], 5.0)
            ward.partitioned = True
            status, _ = get(port, "/discharge")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_ws_frame_carries_discharge(self):
        ward = Ward(
            beds=2,
            rate_hz=20.0,
            seed=5,
            discharge_planning={
                "lead_time_s": 5,
                "orders": [{"bed": 0, "at": 0}],
            },
        )
        server, port = serve_in_thread(ward)
        try:
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                self.assertIn("discharge", msg)
                self.assertEqual(msg["discharge"]["planned"], 1)
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_discharge(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "discharge.json")
        )
        self.assertEqual(cfg["cleaning_capacity"], 1)
        ward = build_ward(cfg, seed=42)
        for _ in range(40):
            ward.tick()
        summary = ward.discharge_summary()
        self.assertEqual(summary["planned"], 3)
        self.assertEqual(summary["discharged"], 3)
        self.assertEqual(summary["delayed"], 2)
        self.assertEqual(summary["cancelled"], 0)
        self.assertEqual(summary["total_delay_s"], 18.0)
        self.assertEqual(summary["mean_delay_s"], 9.0)
        orders = summary["orders"]
        self.assertEqual(orders[0]["actual_t"], 5.0)
        self.assertEqual(orders[0]["delay_s"], 0.0)
        self.assertEqual(orders[1]["actual_t"], 15.0)
        self.assertEqual(orders[1]["delay_s"], 10.0)
        self.assertEqual(orders[2]["actual_t"], 25.0)
        self.assertEqual(orders[2]["delay_s"], 8.0)

    def test_recorder_summary_carries_discharge(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "discharge.json")
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(40):
                    ward.tick()
            summary = summarize(path)
            self.assertEqual(summary["discharge"]["planned"], 3)
            self.assertEqual(summary["discharge"]["discharged"], 3)
            self.assertEqual(summary["discharge"]["delayed"], 2)
            self.assertEqual(summary["discharge"]["total_delay_s"], 18.0)
            self.assertEqual(summary["discharge"]["mean_delay_s"], 9.0)
        finally:
            os.unlink(path)


class TestDischargeReadiness(unittest.TestCase):
    def test_stable_patient_becomes_ready_once_window_elapses(self):
        ward = Ward(
            beds=1, profiles=["stable"],
            discharge_readiness={"stable_window_s": 5}, seed=42,
        )
        for _ in range(4):
            snap = ward.tick()
        self.assertFalse(snap["beds"][0]["discharge_ready"])
        snap = ward.tick()
        self.assertTrue(snap["beds"][0]["discharge_ready"])
        summary = ward.readiness_summary()
        self.assertEqual(summary["ready"], 1)
        self.assertEqual(summary["not_ready"], 0)
        self.assertEqual(summary["stable_window_s"], 5.0)
        self.assertEqual(summary["beds"][0]["stable_s"], 5.0)
        self.assertTrue(summary["beds"][0]["orders_complete"])

    def test_alarming_patient_is_never_ready(self):
        # Febrile patients run hot enough to trip the fever alarm
        # most ticks; with a 300 s window they never stay clear.
        ward = Ward(
            beds=1, profiles=["febrile"],
            discharge_readiness={"stable_window_s": 300}, seed=42,
        )
        for _ in range(40):
            snap = ward.tick()
        self.assertFalse(snap["beds"][0]["discharge_ready"])
        self.assertEqual(ward.readiness_summary()["ready"], 0)

    def test_pending_dose_blocks_readiness_until_given(self):
        ward = Ward(
            beds=1, profiles=["stable"],
            meds=[[{"name": "metoprolol", "every_s": 3600,
                    "first_at": 0, "grace_s": 600}]],
            discharge_readiness={"stable_window_s": 5}, seed=42,
        )
        for _ in range(29):
            snap = ward.tick()
        # The dose due at t=0 is still waiting to be given (30 s
        # with a full roster), so the orders are incomplete.
        self.assertFalse(snap["beds"][0]["discharge_ready"])
        self.assertFalse(
            ward.readiness_summary()["beds"][0]["orders_complete"]
        )
        snap = ward.tick()  # t=30: dose given, orders complete.
        self.assertTrue(snap["beds"][0]["discharge_ready"])

    def test_missed_dose_blocks_readiness_until_next_dose(self):
        # A 1 s grace window means the dose due at t=0 misses at
        # once (administration would take 30 s); the orders stay
        # incomplete until the next dose, 3600 s later.
        ward = Ward(
            beds=1, profiles=["stable"],
            meds=[[{"name": "insulin", "every_s": 3600,
                    "first_at": 0, "grace_s": 1}]],
            discharge_readiness={"stable_window_s": 5}, seed=42,
        )
        for _ in range(40):
            snap = ward.tick()
        self.assertFalse(snap["beds"][0]["discharge_ready"])
        detail = ward.readiness_summary()["beds"][0]
        self.assertFalse(detail["orders_complete"])
        self.assertEqual(detail["stable_s"], 0.0)

    def test_alarm_storm_resets_the_stability_clock(self):
        ward = Ward(
            beds=1, profiles=["stable"],
            discharge_readiness={"stable_window_s": 5},
            chaos=[ChaosEvent("alarm_storm", 10, 5, bed=0)],
            seed=42,
        )
        for _ in range(10):
            snap = ward.tick()
        self.assertTrue(snap["beds"][0]["discharge_ready"])
        for _ in range(5):
            snap = ward.tick()  # t=11..15: storm drags vitals out.
        self.assertFalse(snap["beds"][0]["discharge_ready"])
        # The storm ends at t=15 and the alarms clear at once; the
        # patient is ready again once 5 s of quiet vitals have passed.
        for _ in range(4):
            snap = ward.tick()
        self.assertFalse(snap["beds"][0]["discharge_ready"])
        snap = ward.tick()
        self.assertTrue(snap["beds"][0]["discharge_ready"])

    def test_unadmitted_bed_is_not_ready(self):
        ward = Ward(
            beds=2, profiles=["stable", "stable"],
            timeline=Timeline([TimelinePhase(0, 1, ramp_s=0)]),
            discharge_readiness={"stable_window_s": 5}, seed=42,
        )
        for _ in range(10):
            snap = ward.tick()
        detail = ward.readiness_summary()["beds"]
        self.assertTrue(detail[0]["ready"])
        self.assertFalse(detail[1]["ready"])
        self.assertFalse(detail[1]["admitted"])

    def test_readiness_validation(self):
        for bad in (0, -5, "300", None, True):
            with self.assertRaises(ValueError):
                DischargeReadiness(stable_window_s=bad)
        with self.assertRaises(TypeError):
            DischargeReadiness(stable_window_s=5, bogus=1)
        with self.assertRaises(ValueError):
            Ward(beds=1, discharge_readiness="5")

    def test_readiness_in_snapshot_endpoint_and_ws_frame(self):
        ward = Ward(
            beds=1, profiles=["stable"],
            discharge_readiness={"stable_window_s": 5}, seed=42,
        )
        for _ in range(10):
            ward.tick()
        snap = ward.snapshot()
        self.assertTrue(snap["beds"][0]["discharge_ready"])
        self.assertEqual(snap["discharge_readiness"]["ready"], 1)
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/discharge-readiness")
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body)["ready"], 1)
            ward.partitioned = True
            status, _ = get(port, "/discharge-readiness")
            self.assertEqual(status, 503)
            ward.partitioned = False
        finally:
            server.shutdown()
            server.server_close()

    def test_ws_frame_carries_readiness(self):
        ward = Ward(
            beds=1,
            profiles=["stable"],
            rate_hz=20.0,
            discharge_readiness={"stable_window_s": 5},
            seed=42,
        )
        server, port = serve_in_thread(ward)
        try:
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                self.assertIn("discharge_readiness", msg)
                self.assertEqual(msg["discharge_readiness"]["ready"], 0)
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_discharge_ready(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "discharge-ready.json")
        )
        self.assertEqual(cfg["discharge_readiness"].stable_window_s, 5.0)
        ward = build_ward(cfg, seed=42)
        for _ in range(40):
            snap = ward.tick()
        flags = [b["discharge_ready"] for b in snap["beds"]]
        # Bed 0 stable with no orders: ready from t=5. Bed 1's dose
        # lands at t=30: ready from then. Bed 2's insulin missed at
        # t=1 (1 s grace): orders incomplete, never ready. Bed 3's
        # fever comes and goes; at t=40 it has been quiet for 6 s.
        self.assertEqual(flags, [True, True, False, True])
        summary = ward.readiness_summary()
        self.assertEqual(summary["ready"], 3)
        self.assertEqual(summary["not_ready"], 1)

    def test_recorder_summary_carries_discharge_readiness(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "discharge-ready.json")
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(40):
                    ward.tick()
            summary = summarize(path)
            self.assertEqual(summary["discharge_readiness"]["ready"], 3)
            self.assertEqual(
                summary["discharge_readiness"]["not_ready"], 1
            )
            self.assertEqual(summary["discharge_readiness"]["occupied"], 4)
            self.assertEqual(
                summary["discharge_readiness"]["stable_window_s"], 5.0
            )
        finally:
            os.unlink(path)


class TestDischargePriority(unittest.TestCase):
    def _priority_ward(self):
        # Stable, tachycardic, hypoxic, febrile: the same mix as
        # scenarios/discharge-priority.json, with a 5 s window.
        ward = Ward(
            beds=4,
            profiles=["stable", "tachycardic", "hypoxic", "febrile"],
            discharge_readiness={"stable_window_s": 5},
            seed=42,
        )
        for _ in range(60):
            ward.tick()
        return ward

    def test_ready_beds_rank_lowest_news2_first(self):
        ward = self._priority_ward()
        priority = ward.discharge_priority_summary()
        # Bed 0 flipped ready at NEWS2 1, bed 1 at 3, bed 2 at 6;
        # bed 3 (febrile) is not ready. The order is by NEWS2 at
        # the flip, not by flip time: beds 0 and 1 flipped on the
        # same tick, and bed 2 flipped last but ranks last on
        # score, not on time.
        self.assertEqual(priority["ready"], 3)
        self.assertEqual(
            [b["bed"] for b in priority["beds"]], [0, 1, 2]
        )
        self.assertEqual(
            [b["news2_at_flip"] for b in priority["beds"]], [1, 3, 6]
        )
        self.assertEqual(
            [b["ready_t"] for b in priority["beds"]], [5.0, 5.0, 59.0]
        )
        self.assertEqual(
            [b["time_ready_s"] for b in priority["beds"]], [55.0, 55.0, 1.0]
        )

    def test_no_news2_gate_on_readiness(self):
        # Bed 2 flagged ready at NEWS2 6 — readiness has no NEWS2
        # gate, and neither does the priority view: the hypoxic
        # bed still appears, ranked last, not excluded.
        ward = self._priority_ward()
        entry = ward.discharge_priority_summary()["beds"][-1]
        self.assertEqual(entry["bed"], 2)
        self.assertEqual(entry["news2_at_flip"], 6)
        self.assertEqual(entry["risk_at_flip"], "medium")

    def test_not_ready_beds_are_excluded(self):
        ward = self._priority_ward()
        beds = [b["bed"] for b in ward.discharge_priority_summary()["beds"]]
        self.assertNotIn(3, beds)
        self.assertEqual(ward.discharge_priority_summary()["ready"], 3)

    def test_bed_drops_out_when_it_stops_being_ready(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            discharge_readiness={"stable_window_s": 5},
            chaos=[ChaosEvent("alarm_storm", 10, 5, bed=0)],
            seed=42,
        )
        for _ in range(10):
            ward.tick()
        self.assertEqual(
            [b["bed"] for b in ward.discharge_priority_summary()["beds"]],
            [0, 1],
        )
        for _ in range(5):
            ward.tick()  # t=11..15: storm on bed 0.
        self.assertEqual(
            [b["bed"] for b in ward.discharge_priority_summary()["beds"]],
            [1],
        )

    def test_priority_in_snapshot_endpoint_and_recorder_summary(self):
        ward = self._priority_ward()
        snap = ward.snapshot()
        self.assertEqual(
            [b["bed"] for b in snap["discharge_priority"]["beds"]],
            [0, 1, 2],
        )
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/discharge-priority")
            self.assertEqual(status, 200)
            priority = json.loads(body)
            self.assertEqual(
                [b["bed"] for b in priority["beds"]], [0, 1, 2]
            )
            self.assertEqual(priority["ready"], 3)
            ward.partitioned = True
            status, _ = get(port, "/discharge-priority")
            self.assertEqual(status, 503)
            ward.partitioned = False
        finally:
            server.shutdown()
            server.server_close()
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "discharge-priority.json")
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(60):
                    ward.tick()
            summary = summarize(path)
            self.assertEqual(
                [b["bed"] for b in summary["discharge_priority"]["beds"]],
                [0, 1, 2],
            )
            self.assertEqual(
                [b["news2_at_flip"] for b in
                 summary["discharge_priority"]["beds"]],
                [1, 3, 6],
            )
            self.assertEqual(summary["discharge_priority"]["ready"], 3)
        finally:
            os.unlink(path)

    def test_scenario_discharge_priority(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "discharge-priority.json")
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(60):
            ward.tick()
        priority = ward.discharge_priority_summary()
        self.assertEqual(
            [b["bed"] for b in priority["beds"]], [0, 1, 2]
        )
        self.assertEqual(
            [b["news2_at_flip"] for b in priority["beds"]], [1, 3, 6]
        )


class TestDischargePriorityHistory(unittest.TestCase):
    def _history_ward(self):
        # The same ward as scenarios/discharge-priority-history.json:
        # stable, tachycardic, stable, stable, with an alarm storm
        # on bed 0 at 10 s for 5 s. All four beds flag ready at 5 s;
        # the storm knocks bed 0 out at 11 s and it flags ready
        # again at 20 s, so the other beds' ranks move twice.
        ward = Ward(
            beds=4,
            profiles=["stable", "tachycardic", "stable", "stable"],
            discharge_readiness={"stable_window_s": 5},
            chaos=[ChaosEvent("alarm_storm", 10, 5, bed=0)],
            seed=42,
        )
        for _ in range(40):
            ward.tick()
        return ward

    def test_rank_history_records_entries_moves_and_exits(self):
        ward = self._history_ward()
        priority = ward.discharge_priority_summary()
        self.assertEqual(priority["rank_changes"], 8)
        history = priority["rank_history"]
        # Bed 0: rank 3 at 5 s, out at 11 s, back at rank 3 at
        # 20 s — re-flagged at NEWS2 0, quiet after the storm.
        self.assertEqual(
            history["0"],
            [
                {"t": 5.0, "rank": 3, "news2_at_flip": 1},
                {"t": 11.0, "rank": None, "news2_at_flip": 1},
                {"t": 20.0, "rank": 3, "news2_at_flip": 0},
            ],
        )
        # Bed 1 is promoted 4 -> 3 while bed 0 is out, then
        # demoted back to 4 when bed 0 returns.
        self.assertEqual(
            history["1"],
            [
                {"t": 5.0, "rank": 4, "news2_at_flip": 3},
                {"t": 11.0, "rank": 3, "news2_at_flip": 3},
                {"t": 20.0, "rank": 4, "news2_at_flip": 3},
            ],
        )
        # Beds 2 and 3 never move: one entry each, rank 1 and 2.
        self.assertEqual(
            history["2"],
            [{"t": 5.0, "rank": 1, "news2_at_flip": 0}],
        )
        self.assertEqual(
            history["3"],
            [{"t": 5.0, "rank": 2, "news2_at_flip": 0}],
        )

    def test_unchanged_rank_records_nothing(self):
        # A ward that stays ready for an hour records one rank
        # entry per bed, not one per tick.
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            discharge_readiness={"stable_window_s": 5},
            seed=42,
        )
        for _ in range(60):
            ward.tick()
        priority = ward.discharge_priority_summary()
        self.assertEqual(priority["rank_changes"], 2)
        self.assertEqual(len(priority["rank_history"]["0"]), 1)
        self.assertEqual(len(priority["rank_history"]["1"]), 1)

    def test_history_in_snapshot_endpoint_and_recorder_summary(self):
        ward = self._history_ward()
        snap = ward.snapshot()
        self.assertEqual(
            snap["discharge_priority"]["rank_history"]["0"],
            [
                {"t": 5.0, "rank": 3, "news2_at_flip": 1},
                {"t": 11.0, "rank": None, "news2_at_flip": 1},
                {"t": 20.0, "rank": 3, "news2_at_flip": 0},
            ],
        )
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/discharge-priority")
            self.assertEqual(status, 200)
            priority = json.loads(body)
            self.assertEqual(priority["rank_changes"], 8)
            self.assertEqual(
                priority["rank_history"]["1"][1],
                {"t": 11.0, "rank": 3, "news2_at_flip": 3},
            )
        finally:
            server.shutdown()
            server.server_close()
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "discharge-priority-history.json"
            )
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(40):
                    ward.tick()
            summary = summarize(path)
            self.assertEqual(
                summary["discharge_priority"]["rank_changes"], 8
            )
            self.assertEqual(
                summary["discharge_priority"]["rank_history"]["0"],
                [
                    {"t": 5.0, "rank": 3, "news2_at_flip": 1},
                    {"t": 11.0, "rank": None, "news2_at_flip": 1},
                    {"t": 20.0, "rank": 3, "news2_at_flip": 0},
                ],
            )
            self.assertEqual(
                [b["bed"] for b in summary["discharge_priority"]["beds"]],
                [2, 3, 0, 1],
            )
        finally:
            os.unlink(path)

    def test_scenario_discharge_priority_history(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "discharge-priority-history.json"
            )
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(40):
            ward.tick()
        priority = ward.discharge_priority_summary()
        self.assertEqual(priority["priority_changes"], 3)
        self.assertEqual(priority["rank_changes"], 8)
        self.assertEqual(
            [b["bed"] for b in priority["beds"]], [2, 3, 0, 1]
        )


class TestDischargeReadinessHooks(unittest.TestCase):
    def _ward(self, hooks=None, **kw):
        kwargs = {
            "beds": 1,
            "profiles": ["stable"],
            "discharge_readiness": {"stable_window_s": 5},
            "discharge_readiness_hooks": hooks,
            "seed": 42,
        }
        kwargs.update(kw)
        return Ward(**kwargs)

    def test_validate_discharge_readiness_hooks(self):
        hooks = validate_discharge_readiness_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "discharge-readiness")
        custom = validate_discharge_readiness_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "discharge-readiness")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_discharge_readiness_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_discharge_readiness_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_discharge_readiness_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_discharge_readiness_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_discharge_readiness_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_discharge_readiness_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the bed still flips to ready, and
        # the flip event records that no hook was invoked.
        ward = self._ward()
        self.assertFalse(ward.discharge_readiness_hooks.configured)
        for _ in range(5):
            ward.tick()  # t=5: 5 s of quiet vitals, ready
        summary = ward.readiness_summary()
        self.assertEqual(summary["ready"], 1)
        self.assertEqual(summary["readiness_flips"], 1)
        self.assertEqual(summary["flips_to_ready"], 1)
        self.assertEqual(summary["flips_to_not_ready"], 0)
        self.assertEqual(
            summary["discharge_readiness_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        event = summary["beds"][0]["readiness_events"][0]
        self.assertEqual(event["ready"], True)
        self.assertEqual(event["ready_t"], 5.0)
        self.assertFalse(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], [])
        self.assertEqual(event["hook_retries"], 0)
        self.assertEqual(event["hook_final_status"], "not_invoked")
        self.assertEqual(
            ward.snapshot()["discharge_readiness"]["readiness_flips"], 1
        )

    def test_callback_hook_invoked_on_flip_to_ready(self):
        seen = []
        ward = self._ward({"callback": seen.append})
        self.assertTrue(ward.discharge_readiness_hooks.configured)
        for _ in range(5):
            ward.tick()  # t=5: ready
        self.assertEqual(len(seen), 1)
        payload = seen[0]
        self.assertEqual(payload["event"], "readiness_flip")
        self.assertEqual(payload["bed"], 0)
        self.assertEqual(payload["ready"], True)
        self.assertEqual(payload["ready_t"], 5.0)
        self.assertEqual(payload["stable_s"], 5.0)
        self.assertTrue(payload["orders_complete"])
        self.assertEqual(payload["news2"]["risk"], "low")
        # The flip event records the invocation.
        event = ward.readiness_summary()["beds"][0]["readiness_events"][0]
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], [])
        self.assertEqual(event["hook_final_status"], "delivered")
        # One invocation, no failure, in the ward totals.
        summary = ward.readiness_summary()["discharge_readiness_hooks"]
        self.assertEqual(
            summary, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
        )
        # Staying ready fires nothing more: one flip, one event.
        for _ in range(5):
            ward.tick()  # t=10
        self.assertEqual(len(seen), 1)
        self.assertEqual(ward.readiness_summary()["readiness_flips"], 1)

    def test_flip_back_to_not_ready_fires_again(self):
        # An alarm storm at 10 s drags the vitals out of band, so
        # the bed stops being ready at 11 s, then goes quiet again
        # and flips back to ready at 25 s: three flips in total.
        seen = []
        ward = self._ward(
            {"callback": seen.append},
            chaos=[ChaosEvent("alarm_storm", 10, 10, bed=0)],
        )
        for _ in range(40):
            ward.tick()
        self.assertEqual(
            [(p["ready"], p["ready_t"]) for p in seen],
            [(True, 5.0), (False, 11.0), (True, 25.0)],
        )
        summary = ward.readiness_summary()
        self.assertEqual(summary["readiness_flips"], 3)
        self.assertEqual(summary["flips_to_ready"], 2)
        self.assertEqual(summary["flips_to_not_ready"], 1)
        self.assertEqual(
            summary["discharge_readiness_hooks"]["invoked"], 3
        )
        self.assertEqual(
            summary["discharge_readiness_hooks"]["delivered"], 3
        )
        # The not-ready flip carries the alarm-broken state: no
        # stable seconds since the alarm raised.
        self.assertEqual(seen[1]["stable_s"], 0.0)

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: ready, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        event = ward.readiness_summary()["beds"][0]["readiness_events"][0]
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.readiness_summary()["discharge_readiness_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_hook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(5):
                ward.tick()  # t=5: ready
            self.assertTrue(ward.discharge_readiness_hooks.wait(timeout=5))
            self.assertEqual(len(received), 1)
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            payload = json.loads(body)
            self.assertEqual(payload["event"], "readiness_flip")
            self.assertEqual(payload["bed"], 0)
            self.assertEqual(payload["ready"], True)
            self.assertEqual(payload["ready_t"], 5.0)
            self.assertEqual(payload["news2"]["risk"], "low")
            event = ward.readiness_summary()["beds"][0]["readiness_events"][0]
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
            summary = ward.readiness_summary()["discharge_readiness_hooks"]
            self.assertEqual(
                summary, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_webhook_failure_is_not_fatal(self):
        # A port with nothing listening: the POST fails, the ward
        # keeps ticking, and the failure is counted, not raised.
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        ward = self._ward(
            {
                "webhook_url": "http://127.0.0.1:%d/hooks" % port,
                "timeout_s": 2,
            }
        )
        for _ in range(5):
            ward.tick()  # t=5: ready
        snap = ward.tick()  # t=6: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        # The hook was invoked (dispatched), even though the
        # delivery failed.
        self.assertTrue(
            ward.readiness_summary()["beds"][0]["readiness_events"][0][
                "hook_invoked"
            ]
        )
        self.assertTrue(ward.discharge_readiness_hooks.wait(timeout=5))
        event = ward.readiness_summary()["beds"][0]["readiness_events"][0]
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.readiness_summary()["discharge_readiness_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_scenario_discharge_readiness_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "discharge-readiness-hooks.json"
            )
        )
        self.assertTrue(cfg["discharge_readiness_hooks"].configured)
        server, port, received = capture_server()
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["discharge_readiness_hooks"] = (
                validate_discharge_readiness_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            for _ in range(40):
                snap = ward.tick()
            self.assertTrue(ward.discharge_readiness_hooks.wait(timeout=5))
            # Five flips over the run: beds 0 and 3 flag ready at
            # 5 s, bed 3's fever stops it being ready at 8 s, bed
            # 1's dose lands at 30 s, and bed 3 flags ready again
            # at 39 s. Bed 2's insulin is missed, so it never
            # flips. The deliveries run in separate daemon
            # threads, so their arrival order at the stub is not
            # guaranteed — sort by flip time and bed before
            # asserting.
            self.assertEqual(len(received), 5)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: (p["ready_t"], p["bed"]),
            )
            self.assertEqual(
                [p["event"] for p in payloads],
                ["readiness_flip"] * 5,
            )
            self.assertEqual(
                [(p["bed"], p["ready"], p["ready_t"]) for p in payloads],
                [
                    (0, True, 5.0),
                    (3, True, 5.0),
                    (3, False, 8.0),
                    (1, True, 30.0),
                    (3, True, 39.0),
                ],
            )
            # Every flip event records that its hook was invoked.
            for bed in snap["discharge_readiness"]["beds"]:
                for event in bed["readiness_events"]:
                    self.assertTrue(event["hook_invoked"])
            # The totals are read from a fresh summary after the
            # wait: the snapshot from the last tick was taken
            # before the last delivery settled.
            summary = ward.readiness_summary()
            self.assertEqual(summary["readiness_flips"], 5)
            self.assertEqual(summary["flips_to_ready"], 4)
            self.assertEqual(summary["flips_to_not_ready"], 1)
            self.assertEqual(
                summary["discharge_readiness_hooks"],
                {"configured": True, "invoked": 5, "failed": 0, "retries": 0, "delivered": 5},
            )
            self.assertEqual(summary["ready"], 3)
            self.assertEqual(summary["not_ready"], 1)
        finally:
            server.shutdown()
            server.server_close()

    def test_recorder_summary_carries_hook_totals(self):
        seen = []
        ward = self._ward({"callback": seen.append})
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(5):
                    ward.tick()
            self.assertEqual(len(seen), 1)
            summary = summarize(path)
            self.assertEqual(summary["discharge_readiness"]["ready"], 1)
            self.assertEqual(
                summary["discharge_readiness"]["readiness_flips"], 1
            )
            self.assertEqual(
                summary["discharge_readiness"]["flips_to_ready"], 1
            )
            self.assertEqual(
                summary["discharge_readiness"]["flips_to_not_ready"], 0
            )
            hooks = summary["discharge_readiness"][
                "discharge_readiness_hooks"
            ]
            self.assertEqual(
                hooks, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
            )
        finally:
            os.unlink(path)

    def test_ws_frame_carries_readiness_hooks(self):
        ward = self._ward()
        for _ in range(5):
            ward.tick()  # t=5: ready, one flip recorded
        server, port = serve_in_thread(ward)
        try:
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                self.assertIn("discharge_readiness", msg)
                self.assertEqual(
                    msg["discharge_readiness"]["readiness_flips"], 1
                )
                self.assertEqual(
                    msg["discharge_readiness"]["discharge_readiness_hooks"],
                    {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
                )
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()


class TestDischargePriorityHooks(unittest.TestCase):
    def _ward(self, hooks=None, **kw):
        kwargs = {
            "beds": 1,
            "profiles": ["stable"],
            "discharge_readiness": {"stable_window_s": 5},
            "discharge_priority_hooks": hooks,
            "seed": 42,
        }
        kwargs.update(kw)
        return Ward(**kwargs)

    def _priority_ward(self, hooks=None):
        # Stable, tachycardic, hypoxic, febrile: the same mix as
        # scenarios/discharge-priority.json, with a 5 s window.
        return Ward(
            beds=4,
            profiles=["stable", "tachycardic", "hypoxic", "febrile"],
            discharge_readiness={"stable_window_s": 5},
            discharge_priority_hooks=hooks,
            seed=42,
        )

    def _flaky_server(self, fail_first=2, status=500):
        """A stub server that fails the first ``fail_first``
        attempts for each distinct payload with ``status``, then
        answers 200. Returns ``(server, port, received)``:
        ``received`` is a list of ``(path, content_type,
        body_bytes)`` in arrival order. The caller shuts the
        server down."""
        received = []
        attempts = {}

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(length)
                received.append(
                    (self.path, self.headers.get("Content-Type"), body)
                )
                seen = attempts.get(body, 0)
                attempts[body] = seen + 1
                code = status if seen < fail_first else 200
                self.send_response(code)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(
            target=server.serve_forever, daemon=True
        )
        thread.start()
        return server, server.server_address[1], received

    def test_validate_discharge_priority_hooks(self):
        hooks = validate_discharge_priority_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "discharge-priority")
        custom = validate_discharge_priority_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "discharge-priority")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_discharge_priority_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_discharge_priority_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_discharge_priority_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_discharge_priority_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_discharge_priority_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_discharge_priority_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the order still changes, and each
        # change is recorded with no hook invoked.
        ward = self._ward()
        self.assertFalse(ward.discharge_priority_hooks.configured)
        for _ in range(5):
            ward.tick()  # t=5: ready, order [] -> [0]
        summary = ward.discharge_priority_summary()
        self.assertEqual(summary["ready"], 1)
        self.assertEqual(summary["priority_changes"], 1)
        self.assertEqual(
            summary["discharge_priority_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        event = summary["changes"][0]
        self.assertEqual(event["event"], "discharge_priority_changed")
        self.assertEqual(event["t"], 5.0)
        self.assertEqual(event["previous_beds"], [])
        self.assertFalse(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], [])
        self.assertEqual(event["hook_retries"], 0)
        self.assertEqual(event["hook_final_status"], "not_invoked")
        self.assertEqual(
            ward.snapshot()["discharge_priority"]["priority_changes"], 1
        )

    def test_callback_hook_fires_when_order_changes(self):
        seen = []
        ward = self._priority_ward({"callback": seen.append})
        self.assertTrue(ward.discharge_priority_hooks.configured)
        for _ in range(60):
            ward.tick()
        # Seven order changes over the run: beds 0, 1 and 3 flag
        # ready at 5 s, bed 3 drops out at 8 s, bed 3 flags ready
        # again at 39 s (and slots in ahead of bed 1 on NEWS2),
        # bed 2 joins at 49 s and drops out at 50 s, bed 3 drops
        # out at 51 s, and bed 2 flags ready again at 59 s.
        self.assertEqual(
            [
                (p["t"], [b["bed"] for b in p["beds"]])
                for p in seen
            ],
            [
                (5.0, [0, 1, 3]),
                (8.0, [0, 1]),
                (39.0, [0, 3, 1]),
                (49.0, [0, 3, 1, 2]),
                (50.0, [0, 3, 1]),
                (51.0, [0, 1]),
                (59.0, [0, 1, 2]),
            ],
        )
        # The payload carries the ordered bed list in the same
        # shape as GET /discharge-priority serves it.
        first = seen[0]
        self.assertEqual(first["event"], "discharge_priority_changed")
        self.assertEqual(first["previous_beds"], [])
        self.assertEqual(
            first["beds"][0],
            {
                "bed": 0,
                "news2_at_flip": 1,
                "risk_at_flip": "low",
                "news2": 1,
                "ready_t": 5.0,
                "time_ready_s": 0.0,
            },
        )
        endpoint = ward.discharge_priority_summary()["beds"]
        self.assertEqual(
            [b["bed"] for b in endpoint], [0, 1, 2]
        )
        self.assertEqual(
            [b["news2_at_flip"] for b in endpoint], [1, 3, 6]
        )
        # Every change event records the invocation.
        summary = ward.discharge_priority_summary()
        self.assertEqual(summary["priority_changes"], 7)
        for event in summary["changes"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["discharge_priority_hooks"],
            {"configured": True, "invoked": 7, "failed": 0, "retries": 0, "delivered": 7},
        )

    def test_unchanged_tick_does_not_fire(self):
        seen = []
        ward = self._priority_ward({"callback": seen.append})
        for _ in range(10):
            ward.tick()  # t=10: two changes so far, at 5 s and 8 s
        self.assertEqual(len(seen), 2)
        for _ in range(28):
            ward.tick()  # t=38: the order sits at [0, 1], unchanged
        self.assertEqual(len(seen), 2)
        for _ in range(22):
            ward.tick()  # t=60: five more changes
        self.assertEqual(len(seen), 7)

    def test_ready_bed_leaving_fires_empty_order(self):
        # Bed 0 discharges at 10 s, so the order goes [0, 1] ->
        # [1]; bed 1 discharges at 20 s, so it goes [1] -> [].
        seen = []
        ward = self._ward(
            {"callback": seen.append},
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent("discharge", at=10, duration=0, bed=0),
                ChaosEvent("discharge", at=20, duration=0, bed=1),
            ],
        )
        for _ in range(25):
            ward.tick()
        self.assertEqual(
            [
                (p["t"], [b["bed"] for b in p["beds"]])
                for p in seen
            ],
            [(5.0, [0, 1]), (10.0, [1]), (20.0, [])],
        )
        self.assertEqual(seen[2]["previous_beds"], [1])
        self.assertEqual(
            ward.discharge_priority_summary()["priority_changes"], 3
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: ready, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        event = ward.discharge_priority_summary()["changes"][0]
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.discharge_priority_summary()[
            "discharge_priority_hooks"
        ]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_hook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(5):
                ward.tick()  # t=5: ready, order [] -> [0]
            self.assertTrue(ward.discharge_priority_hooks.wait(timeout=5))
            self.assertEqual(len(received), 1)
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            payload = json.loads(body)
            self.assertEqual(payload["event"], "discharge_priority_changed")
            self.assertEqual(payload["t"], 5.0)
            self.assertEqual(payload["previous_beds"], [])
            self.assertEqual(
                payload["beds"],
                [
                    {
                        "bed": 0,
                        "news2_at_flip": 2,
                        "risk_at_flip": "low",
                        "news2": 2,
                        "ready_t": 5.0,
                        "time_ready_s": 0.0,
                    }
                ],
            )
            event = ward.discharge_priority_summary()["changes"][0]
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
            summary = ward.discharge_priority_summary()[
                "discharge_priority_hooks"
            ]
            self.assertEqual(
                summary, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_webhook_failure_retries_then_delivers(self):
        # The endpoint 500s twice, then answers 200: the delivery
        # lands on the third attempt.
        server, port, received = self._flaky_server(fail_first=2)
        try:
            ward = self._ward(
                {
                    "webhook_url": "http://127.0.0.1:%d/hooks" % port,
                    "max_retries": 2,
                    "retry_backoff_s": 0.05,
                }
            )
            for _ in range(5):
                ward.tick()  # t=5: ready, order [] -> [0]
            self.assertTrue(ward.discharge_priority_hooks.wait(timeout=5))
            self.assertEqual(len(received), 3)
            event = ward.discharge_priority_summary()["changes"][0]
            self.assertEqual(event["hook_retries"], 2)
            self.assertEqual(event["hook_final_status"], "delivered")
            summary = ward.discharge_priority_summary()[
                "discharge_priority_hooks"
            ]
            self.assertEqual(summary["invoked"], 1)
            self.assertEqual(summary["failed"], 0)
            self.assertEqual(summary["retries"], 2)
            self.assertEqual(summary["delivered"], 1)
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_discharge_priority_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "discharge-priority-hooks.json"
            )
        )
        self.assertTrue(cfg["discharge_priority_hooks"].configured)
        server, port, received = capture_server()
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["discharge_priority_hooks"] = (
                validate_discharge_priority_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            for _ in range(60):
                snap = ward.tick()
            self.assertTrue(ward.discharge_priority_hooks.wait(timeout=5))
            # Seven order changes over the run, as in the
            # callback test: the deliveries run in separate
            # daemon threads, so their arrival order at the stub
            # is not guaranteed — sort by change time before
            # asserting.
            self.assertEqual(len(received), 7)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [p["event"] for p in payloads],
                ["discharge_priority_changed"] * 7,
            )
            self.assertEqual(
                [
                    (p["t"], [b["bed"] for b in p["beds"]])
                    for p in payloads
                ],
                [
                    (5.0, [0, 1, 3]),
                    (8.0, [0, 1]),
                    (39.0, [0, 3, 1]),
                    (49.0, [0, 3, 1, 2]),
                    (50.0, [0, 3, 1]),
                    (51.0, [0, 1]),
                    (59.0, [0, 1, 2]),
                ],
            )
            # Every change event records that its hook was invoked.
            for event in snap["discharge_priority"]["changes"]:
                self.assertTrue(event["hook_invoked"])
            # The totals are read from a fresh summary after the
            # wait: the snapshot from the last tick was taken
            # before the last delivery settled.
            summary = ward.discharge_priority_summary()
            self.assertEqual(summary["priority_changes"], 7)
            self.assertEqual(
                summary["discharge_priority_hooks"],
                {"configured": True, "invoked": 7, "failed": 0, "retries": 0, "delivered": 7},
            )
            self.assertEqual(summary["ready"], 3)
        finally:
            server.shutdown()
            server.server_close()

    def test_priority_hooks_in_endpoint_snapshot_and_ws(self):
        ward = self._ward()
        for _ in range(5):
            ward.tick()  # t=5: ready, one order change recorded
        snap = ward.snapshot()
        self.assertEqual(snap["discharge_priority"]["priority_changes"], 1)
        self.assertEqual(
            snap["discharge_priority"]["discharge_priority_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/discharge-priority")
            self.assertEqual(status, 200)
            priority = json.loads(body)
            self.assertEqual(priority["priority_changes"], 1)
            self.assertEqual(
                priority["discharge_priority_hooks"],
                {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
            )
            self.assertEqual(
                [b["bed"] for b in priority["beds"]], [0]
            )
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                self.assertIn("discharge_priority", msg)
                self.assertEqual(
                    msg["discharge_priority"]["priority_changes"], 1
                )
                self.assertEqual(
                    msg["discharge_priority"]["discharge_priority_hooks"],
                    {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
                )
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_recorder_summary_carries_hook_totals(self):
        seen = []
        ward = self._ward({"callback": seen.append})
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(5):
                    ward.tick()
            self.assertEqual(len(seen), 1)
            summary = summarize(path)
            self.assertEqual(summary["discharge_priority"]["ready"], 1)
            self.assertEqual(
                [b["bed"] for b in summary["discharge_priority"]["beds"]],
                [0],
            )
            self.assertEqual(
                summary["discharge_priority"]["priority_changes"], 1
            )
            hooks = summary["discharge_priority"][
                "discharge_priority_hooks"
            ]
            self.assertEqual(
                hooks, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
            )
        finally:
            os.unlink(path)


class TestAutoDischargeOrders(unittest.TestCase):
    def _ward(self, beds=1, cleaning_s=10.0, **kw):
        return Ward(
            beds=beds, profiles=["stable"] * beds,
            cleaning_s=cleaning_s, seed=42, **kw
        )

    def test_auto_order_raised_when_bed_becomes_ready(self):
        ward = self._ward(
            discharge_readiness={"stable_window_s": 5, "auto_order": True},
            discharge_planning={"lead_time_s": 5},
        )
        for _ in range(4):
            snap = ward.tick()
        self.assertEqual(ward.discharge_summary()["planned"], 0)
        snap = ward.tick()  # t=5: ready, so an order is raised.
        self.assertTrue(snap["beds"][0]["discharge_ready"])
        summary = ward.discharge_summary()
        self.assertEqual(summary["planned"], 1)
        self.assertEqual(summary["auto_planned"], 1)
        order = summary["orders"][0]
        self.assertEqual(order["bed"], 0)
        self.assertEqual(order["source"], "auto")
        self.assertEqual(order["ordered_t"], 5.0)
        self.assertEqual(order["expected_t"], 10.0)
        self.assertEqual(order["status"], "planned")
        self.assertEqual(snap["discharge"]["orders"][0]["source"], "auto")
        self.assertTrue(
            snap["discharge_readiness"]["beds"][0]["auto_ordered"]
        )
        for _ in range(5):
            snap = ward.tick()  # t=10: the order fires, bed cleans.
        self.assertEqual(snap["beds"][0]["state"], "cleaning")
        self.assertEqual(ward.discharge_summary()["discharged"], 1)

    def test_auto_order_off_by_default(self):
        ward = self._ward(
            discharge_readiness={"stable_window_s": 5},
            discharge_planning={"lead_time_s": 5},
        )
        for _ in range(10):
            snap = ward.tick()
        self.assertTrue(snap["beds"][0]["discharge_ready"])
        summary = ward.discharge_summary()
        self.assertEqual(summary["planned"], 0)
        self.assertEqual(summary["auto_planned"], 0)
        self.assertFalse(
            ward.readiness_summary()["beds"][0]["auto_ordered"]
        )

    def test_auto_order_cancelled_when_readiness_lost_then_raised_again(self):
        ward = self._ward(
            discharge_readiness={"stable_window_s": 5, "auto_order": True},
            chaos=[ChaosEvent("alarm_storm", 10, 5, bed=0)],
        )
        for _ in range(5):
            ward.tick()
        # Ready at t=5: one auto order, expected an hour out.
        self.assertEqual(ward.discharge_summary()["planned"], 1)
        for _ in range(15):
            snap = ward.tick()
        # The storm (t=10..15) took readiness away: the first
        # alarm at t=11 cancelled the live auto order, and when
        # readiness came back at t=20 a fresh auto order was
        # raised for the same stay — the ward does not send home
        # a patient who just deteriorated, and it does not leave
        # the bed without an order once they are ready again.
        self.assertTrue(snap["beds"][0]["discharge_ready"])
        summary = ward.discharge_summary()
        self.assertEqual(summary["planned"], 2)
        self.assertEqual(summary["auto_planned"], 2)
        self.assertEqual(summary["cancelled"], 1)
        self.assertEqual(summary["auto_cancelled"], 1)
        first, second = summary["orders"]
        self.assertEqual(first["ordered_t"], 5.0)
        self.assertEqual(first["status"], "cancelled")
        self.assertEqual(first["cancelled_t"], 11.0)
        self.assertEqual(first["cancel_reason"], "not_ready")
        self.assertEqual(second["ordered_t"], 20.0)
        self.assertEqual(second["status"], "planned")
        self.assertIsNone(second["cancelled_t"])
        self.assertIsNone(second["cancel_reason"])

    def test_manual_order_not_cancelled_when_readiness_lost(self):
        ward = self._ward(
            discharge_readiness={"stable_window_s": 5, "auto_order": True},
            discharge_planning={"lead_time_s": 3600},
            chaos=[ChaosEvent("alarm_storm", 10, 5, bed=0)],
        )
        # A doctor's order covers the bed, so no auto order is
        # raised for it — and the storm taking readiness away
        # must not withdraw it either.
        ward.discharge_planner.place_order(0, 1.0, source="manual")
        for _ in range(20):
            ward.tick()
        summary = ward.discharge_summary()
        self.assertEqual(summary["planned"], 1)
        self.assertEqual(summary["auto_planned"], 0)
        self.assertEqual(summary["cancelled"], 0)
        self.assertEqual(summary["auto_cancelled"], 0)
        order = summary["orders"][0]
        self.assertEqual(order["source"], "manual")
        self.assertEqual(order["status"], "planned")
        self.assertIsNone(order["cancelled_t"])

    def test_cancel_auto_orders_only_touches_live_auto_orders(self):
        planner = DischargePlanner(lead_time_s=3600)
        auto = planner.place_order(0, 1.0, source="auto")
        manual = planner.place_order(0, 2.0, source="manual")
        scheduled = planner.place_order(1, 3.0, source="scheduled")
        # A delayed auto order — the cleaning roster was full
        # when its time came — is still live, so it is withdrawn
        # too; a discharged one is history, not live.
        delayed = planner.place_order(2, 4.0, source="auto")
        delayed["status"] = "delayed"
        done = planner.place_order(3, 5.0, source="auto")
        done["status"] = "discharged"
        cancelled = planner.cancel_auto_orders(0, 6.0)
        self.assertEqual(cancelled, [auto])
        self.assertEqual(auto["status"], "cancelled")
        self.assertEqual(auto["cancelled_t"], 6.0)
        self.assertEqual(auto["cancel_reason"], "not_ready")
        self.assertEqual(manual["status"], "planned")
        self.assertEqual(scheduled["status"], "planned")
        self.assertIsNone(manual["cancelled_t"])
        cancelled = planner.cancel_auto_orders(2, 7.0)
        self.assertEqual(cancelled, [delayed])
        self.assertEqual(delayed["cancelled_t"], 7.0)
        self.assertEqual(done["status"], "discharged")
        # Cancelling again finds nothing live to withdraw.
        self.assertEqual(planner.cancel_auto_orders(0, 8.0), [])
        self.assertEqual(planner.cancel_auto_orders(2, 8.0), [])
        summary = planner.summary(8.0)
        self.assertEqual(summary["cancelled"], 2)
        self.assertEqual(summary["auto_cancelled"], 2)

    def test_auto_order_skipped_when_order_already_exists(self):
        ward = self._ward(
            discharge_readiness={"stable_window_s": 5, "auto_order": True},
            discharge_planning={
                "lead_time_s": 3600,
                "orders": [{"bed": 0, "at": 0}],
            },
        )
        for _ in range(10):
            snap = ward.tick()
        self.assertTrue(snap["beds"][0]["discharge_ready"])
        summary = ward.discharge_summary()
        self.assertEqual(summary["planned"], 1)
        self.assertEqual(summary["auto_planned"], 0)
        self.assertEqual(summary["orders"][0]["source"], "scheduled")

    def test_new_patient_gets_fresh_auto_order(self):
        ward = self._ward(
            discharge_readiness={"stable_window_s": 5, "auto_order": True},
            discharge_planning={"lead_time_s": 5},
        )
        for _ in range(10):
            ward.tick()  # t=10: first patient discharged, bed cleans.
        self.assertEqual(ward.discharge_summary()["discharged"], 1)
        for _ in range(10):
            ward.tick()  # t=20: cleaning done, bed available.
        self.assertEqual(
            ward.turnover_summary()["beds"][0]["state"], "available"
        )
        ward.admit(0)
        for _ in range(5):
            ward.tick()  # t=25: the new patient is ready.
        summary = ward.discharge_summary()
        self.assertEqual(summary["planned"], 2)
        self.assertEqual(summary["auto_planned"], 2)
        self.assertEqual(
            [o["ordered_t"] for o in summary["orders"]], [5.0, 25.0]
        )
        self.assertTrue(
            all(o["source"] == "auto" for o in summary["orders"])
        )

    def test_auto_order_validation(self):
        with self.assertRaises(ValueError):
            DischargeReadiness(stable_window_s=5, auto_order="yes")
        with self.assertRaises(ValueError):
            DischargeReadiness(stable_window_s=5, auto_order=1)
        with self.assertRaises(ValueError):
            DischargePlanner().place_order(0, 0.0, source="surprise")
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(
                {"beds": 1, "discharge_readiness": {"auto_order": "yes"}},
                f,
            )
            path = f.name
        try:
            with self.assertRaises(ValueError):
                load_scenario(path)
        finally:
            os.unlink(path)

    def test_auto_order_in_snapshot_and_endpoint(self):
        ward = self._ward(
            discharge_readiness={"stable_window_s": 5, "auto_order": True},
            discharge_planning={"lead_time_s": 5},
        )
        for _ in range(5):
            ward.tick()
        snap = ward.snapshot()
        self.assertEqual(snap["discharge"]["auto_planned"], 1)
        self.assertEqual(snap["discharge"]["orders"][0]["source"], "auto")
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/discharge")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["auto_planned"], 1)
            self.assertEqual(data["orders"][0]["source"], "auto")
            ward.partitioned = True
            status, _ = get(port, "/discharge")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_discharge_auto_order(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "discharge-auto-order.json")
        )
        self.assertTrue(cfg["discharge_readiness"].auto_order)
        ward = build_ward(cfg, seed=42)
        for _ in range(40):
            ward.tick()
        summary = ward.discharge_summary()
        self.assertEqual(summary["planned"], 3)
        self.assertEqual(summary["auto_planned"], 3)
        self.assertEqual(summary["discharged"], 2)
        self.assertEqual(summary["delayed"], 0)
        self.assertEqual(summary["cancelled"], 1)
        self.assertEqual(summary["auto_cancelled"], 1)
        orders = summary["orders"]
        # Bed 0 is quiet from admission: ready at 5 s, gone at
        # 10 s. Bed 3 flags ready at 5 s and gets its auto order,
        # then alarms at 8 s — readiness lost, so the order is
        # cancelled, and the bed never flags ready again in the
        # run. Bed 1's dose lands at 30 s: ready then, gone at
        # 35 s. Bed 2's insulin missed, so it never flags ready and
        # never gets an order.
        self.assertEqual(
            [
                (o["bed"], o["ordered_t"], o["expected_t"], o["status"],
                 o["source"], o["cancelled_t"], o["cancel_reason"])
                for o in orders
            ],
            [
                (0, 5.0, 10.0, "discharged", "auto", None, None),
                (3, 5.0, 10.0, "cancelled", "auto", 8.0, "not_ready"),
                (1, 30.0, 35.0, "discharged", "auto", None, None),
            ],
        )

    def test_scenario_discharge_auto_order_cancel(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "discharge-auto-order-cancel.json"
            )
        )
        self.assertTrue(cfg["discharge_readiness"].auto_order)
        ward = build_ward(cfg, seed=42)
        for _ in range(40):
            ward.tick()
        summary = ward.discharge_summary()
        self.assertEqual(summary["planned"], 4)
        self.assertEqual(summary["auto_planned"], 4)
        self.assertEqual(summary["discharged"], 3)
        self.assertEqual(summary["delayed"], 0)
        self.assertEqual(summary["cancelled"], 1)
        self.assertEqual(summary["auto_cancelled"], 1)
        orders = summary["orders"]
        # Bed 0 is quiet from admission: ready at 5 s, an auto
        # order raised — then the storm's first alarm at 7 s
        # takes readiness away and cancels it, and when the bed
        # is ready again at 16 s a fresh auto order is raised,
        # discharging at 21 s. Bed 3 is quiet from admission and
        # auto-discharges at 10 s. Bed 1's dose lands at 30 s:
        # ready then, gone at 35 s. Bed 2's insulin missed, so it
        # never flags ready and never gets an order. Beds 0 and 3
        # both flag ready at 5 s, but bed 3's order is raised
        # first: its NEWS2 at the flip is 0 against bed 0's 1,
        # so the priority order puts bed 3 ahead of bed 0.
        self.assertEqual(
            [
                (o["bed"], o["ordered_t"], o["expected_t"], o["status"],
                 o["source"], o["cancelled_t"], o["cancel_reason"])
                for o in orders
            ],
            [
                (3, 5.0, 10.0, "discharged", "auto", None, None),
                (0, 5.0, 10.0, "cancelled", "auto", 7.0, "not_ready"),
                (0, 16.0, 21.0, "discharged", "auto", None, None),
                (1, 30.0, 35.0, "discharged", "auto", None, None),
            ],
        )

    def test_recorder_summary_carries_auto_orders(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "discharge-auto-order.json")
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(40):
                    ward.tick()
            summary = summarize(path)
            self.assertEqual(summary["discharge"]["planned"], 3)
            self.assertEqual(summary["discharge"]["auto_planned"], 3)
            self.assertEqual(summary["discharge"]["discharged"], 2)
            self.assertEqual(summary["discharge"]["cancelled"], 1)
            self.assertEqual(summary["discharge"]["auto_cancelled"], 1)
            self.assertEqual(summary["discharge"]["total_delay_s"], 0.0)
        finally:
            os.unlink(path)


class TestAutoOrderLeadTime(unittest.TestCase):
    def _ward(self, beds=1, cleaning_s=10.0, **kw):
        return Ward(
            beds=beds, profiles=["stable"] * beds,
            cleaning_s=cleaning_s, seed=42, **kw
        )

    def test_override_shortens_auto_order_lead_time(self):
        # The planner default is 5 s, but the auto-order override
        # is 2 s: the order is expected 2 s after it is raised, and
        # the patient leaves then, not 5 s later.
        ward = self._ward(
            discharge_readiness={
                "stable_window_s": 5,
                "auto_order": True,
                "auto_order_lead_time_s": 2,
            },
            discharge_planning={"lead_time_s": 5},
        )
        for _ in range(5):
            snap = ward.tick()  # t=5: ready, auto order raised.
        order = ward.discharge_summary()["orders"][0]
        self.assertEqual(order["source"], "auto")
        self.assertEqual(order["ordered_t"], 5.0)
        self.assertEqual(order["expected_t"], 7.0)
        self.assertEqual(
            snap["discharge_readiness"]["auto_order_lead_time_s"], 2.0
        )
        ward.tick()  # t=6: still in bed, the order has not fired.
        self.assertEqual(ward.discharge_summary()["discharged"], 0)
        snap = ward.tick()  # t=7: the override fires, bed cleans.
        self.assertEqual(snap["beds"][0]["state"], "cleaning")
        self.assertEqual(ward.discharge_summary()["discharged"], 1)

    def test_override_does_not_touch_manual_or_scheduled_orders(self):
        # A scheduled order still uses the planner's default (or
        # its own per-order lead time); only auto orders take the
        # override.
        ward = self._ward(
            discharge_readiness={
                "stable_window_s": 5,
                "auto_order": True,
                "auto_order_lead_time_s": 2,
            },
            discharge_planning={
                "lead_time_s": 5,
                "orders": [{"bed": 0, "at": 0}],
            },
        )
        for _ in range(5):
            ward.tick()
        summary = ward.discharge_summary()
        self.assertEqual(summary["planned"], 1)
        self.assertEqual(summary["auto_planned"], 0)
        order = summary["orders"][0]
        self.assertEqual(order["source"], "scheduled")
        self.assertEqual(order["expected_t"], 5.0)

    def test_no_override_uses_planner_default(self):
        ward = self._ward(
            discharge_readiness={"stable_window_s": 5, "auto_order": True},
            discharge_planning={"lead_time_s": 5},
        )
        for _ in range(5):
            ward.tick()
        order = ward.discharge_summary()["orders"][0]
        self.assertEqual(order["expected_t"], 10.0)
        self.assertIsNone(
            ward.readiness_summary()["auto_order_lead_time_s"]
        )

    def test_override_validation(self):
        for bad in (0, -1, True, "2"):
            with self.assertRaises(ValueError):
                DischargeReadiness(
                    stable_window_s=5,
                    auto_order=True,
                    auto_order_lead_time_s=bad,
                )
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(
                {
                    "beds": 1,
                    "discharge_readiness": {
                        "auto_order": True,
                        "auto_order_lead_time_s": 0,
                    },
                },
                f,
            )
            path = f.name
        try:
            with self.assertRaises(ValueError):
                load_scenario(path)
        finally:
            os.unlink(path)

    def test_scenario_discharge_auto_order_lead_time(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios",
                "discharge-auto-order-lead-time.json",
            )
        )
        self.assertTrue(cfg["discharge_readiness"].auto_order)
        self.assertEqual(
            cfg["discharge_readiness"].auto_order_lead_time_s, 2.0
        )
        self.assertEqual(cfg["discharge_planning"].lead_time_s, 5.0)
        ward = build_ward(cfg, seed=42)
        for _ in range(40):
            ward.tick()
        summary = ward.discharge_summary()
        self.assertEqual(summary["planned"], 3)
        self.assertEqual(summary["auto_planned"], 3)
        self.assertEqual(summary["discharged"], 3)
        # Beds 0 and 3 are quiet from admission: ready at 5 s, gone
        # at 7 s on the 2 s override, not at 10 s on the planner's
        # 5 s default. Bed 1's dose lands at 30 s: ready then, gone
        # at 32 s. Bed 2's insulin missed, so it never flags ready
        # and never gets an order.
        self.assertEqual(
            [
                (o["bed"], o["ordered_t"], o["expected_t"], o["status"],
                 o["source"])
                for o in summary["orders"]
            ],
            [
                (0, 5.0, 7.0, "discharged", "auto"),
                (3, 5.0, 7.0, "discharged", "auto"),
                (1, 30.0, 32.0, "discharged", "auto"),
            ],
        )
        # The paperwork timing follows the override too: ready to
        # discharge is the 2 s lead time, not the planner default.
        self.assertEqual(
            summary["timing"]["mean_ready_to_discharge_s"], 2.0
        )
        self.assertEqual(
            summary["timing"]["max_ready_to_discharge_s"], 2.0
        )

    def test_scenario_discharge_auto_order_priority(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios",
                "discharge-auto-order-priority.json",
            )
        )
        self.assertTrue(cfg["discharge_readiness"].auto_order)
        self.assertEqual(cfg["cleaning_capacity"], 1)
        ward = build_ward(cfg, seed=42)
        for _ in range(6):
            ward.tick()
        # All three beds flag ready on the same tick (5 s) but
        # with different NEWS2 at the flip: bed 1 is the safest
        # (stable, Alert — 0), bed 0 sits at 3 (stable vitals,
        # responds only to voice), bed 2 at 4 (tachycardic).
        priority = ward.discharge_priority_summary()["beds"]
        self.assertEqual(
            [(e["bed"], e["news2_at_flip"]) for e in priority],
            [(1, 0), (0, 3), (2, 4)],
        )
        # The auto orders are raised in that priority order —
        # safest first — not in bed order.
        self.assertEqual(
            [o["bed"] for o in ward.discharge_summary()["orders"]],
            [1, 0, 2],
        )
        for _ in range(34):
            ward.tick()
        summary = ward.discharge_summary()
        self.assertEqual(summary["planned"], 3)
        self.assertEqual(summary["auto_planned"], 3)
        self.assertEqual(summary["discharged"], 3)
        self.assertEqual(summary["delayed"], 2)
        self.assertEqual(summary["total_delay_s"], 30.0)
        # One cleaning slot, all three due at 10 s: the safest
        # patient (bed 1) goes on time, the others queue behind
        # the slot — bed 0 at 20 s, bed 2 at 30 s. Before the
        # priority ordering, bed 0 (NEWS2 3) went first and the
        # safest patient waited.
        self.assertEqual(
            [
                (o["bed"], o["ordered_t"], o["expected_t"],
                 o["actual_t"], o["delay_s"], o["status"], o["source"])
                for o in summary["orders"]
            ],
            [
                (1, 5.0, 10.0, 10.0, 0.0, "discharged", "auto"),
                (0, 5.0, 10.0, 20.0, 10.0, "discharged", "auto"),
                (2, 5.0, 10.0, 30.0, 20.0, "discharged", "auto"),
            ],
        )

    def test_recorder_summary_carries_override(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios",
                "discharge-auto-order-lead-time.json",
            )
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(40):
                    ward.tick()
            summary = summarize(path)
            self.assertEqual(
                summary["discharge_readiness"]["auto_order_lead_time_s"],
                2.0,
            )
            self.assertEqual(summary["discharge"]["planned"], 3)
            self.assertEqual(summary["discharge"]["auto_planned"], 3)
            self.assertEqual(summary["discharge"]["discharged"], 3)
        finally:
            os.unlink(path)


class TestCleaningPriority(unittest.TestCase):
    def test_scenario_discharge_cleaning_priority(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios",
                "discharge-cleaning-priority.json",
            )
        )
        self.assertEqual(cfg["cleaning_capacity"], 1)
        ward = build_ward(cfg, seed=42)
        for _ in range(6):
            ward.tick()
        # Bed 0 is gone at 5 s; beds 1 and 2 flag ready at 5 s —
        # bed 2 the safest (stable, Alert — 0), bed 1 at 2
        # (tachycardic).
        priority = ward.discharge_priority_summary()["beds"]
        self.assertEqual(
            [(e["bed"], e["news2_at_flip"]) for e in priority],
            [(2, 0), (1, 2)],
        )
        for _ in range(7):
            ward.tick()
        # Both beds are queued behind bed 0's cleaning (until
        # 15 s), and the queue is in discharge-priority order —
        # bed 2 ahead of bed 1 — even though bed 1's discharge
        # was due first (10 s against 12 s).
        self.assertEqual(
            ward.discharge_summary()["cleaning_queue"],
            [
                {
                    "bed": 2,
                    "news2_at_flip": 0,
                    "ready_t": 5.0,
                    "expected_t": 12.0,
                },
                {
                    "bed": 1,
                    "news2_at_flip": 2,
                    "ready_t": 5.0,
                    "expected_t": 10.0,
                },
            ],
        )
        self.assertEqual(
            [
                b["bed"]
                for b in ward.snapshot()["discharge"]["cleaning_queue"]
            ],
            [2, 1],
        )
        for _ in range(27):
            ward.tick()
        summary = ward.discharge_summary()
        self.assertEqual(summary["planned"], 3)
        self.assertEqual(summary["discharged"], 3)
        self.assertEqual(summary["delayed"], 2)
        self.assertEqual(summary["total_delay_s"], 18.0)
        # The safest patient (bed 2) takes the slot freed at 15 s
        # and leaves 3 s late; bed 1 waits until 25 s, 15 s late.
        # In expected-time order bed 1 would have gone first, at
        # 15 s, and bed 2 at 25 s.
        self.assertEqual(
            [
                (o["bed"], o["ordered_t"], o["expected_t"],
                 o["actual_t"], o["delay_s"], o["status"], o["source"])
                for o in summary["orders"]
            ],
            [
                (0, 0.0, 5.0, 5.0, 0.0, "discharged", "scheduled"),
                (1, 0.0, 10.0, 25.0, 15.0, "discharged", "scheduled"),
                (2, 0.0, 12.0, 15.0, 3.0, "discharged", "scheduled"),
            ],
        )
        self.assertEqual(summary["cleaning_queue"], [])

    def test_cleaning_queue_in_recorder_summary(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios",
                "discharge-cleaning-priority.json",
            )
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(13):
                    ward.tick()
            summary = summarize(path)
            self.assertEqual(
                [
                    b["bed"]
                    for b in summary["discharge"]["cleaning_queue"]
                ],
                [2, 1],
            )
        finally:
            os.unlink(path)

    def test_never_ready_bed_sorts_after_ready_beds(self):
        # Bed 1 never flags ready: an alarm storm keeps its vitals
        # out of band, so it has no NEWS2 at a flip and sorts after
        # every ready bed — even though its discharge was due first.
        ward = Ward(
            beds=3,
            profiles=["stable", "stable", "stable"],
            cleaning_capacity=1,
            cleaning_s=10,
            discharge_readiness={"stable_window_s": 5},
            chaos=[ChaosEvent("alarm_storm", 0, 30, bed=1)],
            seed=42,
        )
        ward.tick()  # t=1
        ward.discharge(0)  # cleaning 1-11 s
        ward.tick()  # t=2
        ward.discharge(1)  # queued, expected 2 s, never ready
        for _ in range(4):
            ward.tick()  # t=6: bed 2 flagged ready at 5 s
        ward.discharge(2)  # queued, expected 6 s, NEWS2 0 at flip
        for _ in range(4):
            ward.tick()  # t=10
        self.assertEqual(
            ward.discharge_summary()["cleaning_queue"],
            [
                {
                    "bed": 2,
                    "news2_at_flip": 0,
                    "ready_t": 5.0,
                    "expected_t": 6.0,
                },
                {
                    "bed": 1,
                    "news2_at_flip": None,
                    "ready_t": None,
                    "expected_t": 2.0,
                },
            ],
        )
        ward.tick()  # t=11: bed 2 takes the freed slot, bed 1 waits
        self.assertEqual(ward.monitors[2].cleaning_until, 21.0)
        self.assertTrue(ward.monitors[1].awaiting_cleaning)
        for _ in range(10):
            ward.tick()  # t=21: bed 1 starts cleaning
        self.assertEqual(ward.monitors[1].cleaning_until, 31.0)


class TestDischargeTiming(unittest.TestCase):
    def _ward(self, beds=1, cleaning_s=10.0, **kw):
        return Ward(
            beds=beds, profiles=["stable"] * beds,
            cleaning_s=cleaning_s, seed=42, **kw
        )

    def test_auto_order_timing_measured(self):
        ward = self._ward(
            discharge_readiness={"stable_window_s": 5, "auto_order": True},
            discharge_planning={"lead_time_s": 5},
        )
        for _ in range(5):
            ward.tick()  # t=5: ready, so an auto order is raised.
        order = ward.discharge_summary()["orders"][0]
        self.assertEqual(order["ready_t"], 5.0)
        self.assertEqual(order["ready_to_order_s"], 0.0)
        self.assertIsNone(order["ready_to_discharge_s"])
        for _ in range(5):
            snap = ward.tick()  # t=10: the order fires, bed cleans.
        order = ward.discharge_summary()["orders"][0]
        self.assertEqual(order["status"], "discharged")
        self.assertEqual(order["ready_to_discharge_s"], 5.0)
        timing = ward.discharge_summary()["timing"]
        self.assertEqual(timing["measured"], 1)
        self.assertEqual(timing["mean_ready_to_order_s"], 0.0)
        self.assertEqual(timing["mean_ready_to_discharge_s"], 5.0)
        self.assertEqual(timing["max_ready_to_discharge_s"], 5.0)
        self.assertEqual(snap["discharge"]["timing"], timing)

    def test_order_placed_before_ready_has_no_ready_to_order(self):
        ward = self._ward(
            discharge_readiness={"stable_window_s": 5},
            discharge_planning={
                "lead_time_s": 10,
                "orders": [{"bed": 0, "at": 0}],
            },
        )
        for _ in range(10):
            ward.tick()  # t=10: order placed at 0, ready at 5.
        order = ward.discharge_summary()["orders"][0]
        self.assertEqual(order["status"], "discharged")
        self.assertEqual(order["ready_t"], 5.0)
        self.assertIsNone(order["ready_to_order_s"])
        self.assertEqual(order["ready_to_discharge_s"], 5.0)
        timing = ward.discharge_summary()["timing"]
        self.assertEqual(timing["measured"], 1)
        self.assertEqual(timing["mean_ready_to_order_s"], 0.0)
        self.assertEqual(timing["mean_ready_to_discharge_s"], 5.0)

    def test_delayed_discharge_timing_includes_cleaning_delay(self):
        ward = self._ward(
            beds=2,
            cleaning_capacity=1,
            discharge_readiness={"stable_window_s": 5, "auto_order": True},
            discharge_planning={"lead_time_s": 5},
        )
        for _ in range(20):
            ward.tick()
        # Both beds ready at 5 s with orders expected at 10 s; bed 0
        # leaves at 10 s, bed 1 waits for the one cleaning slot and
        # leaves at 20 s, so its ready-to-discharge time is 15 s.
        summary = ward.discharge_summary()
        self.assertEqual(summary["discharged"], 2)
        self.assertEqual(summary["delayed"], 1)
        orders = sorted(summary["orders"], key=lambda o: o["bed"])
        self.assertEqual(orders[0]["ready_to_discharge_s"], 5.0)
        self.assertEqual(orders[1]["ready_to_discharge_s"], 15.0)
        self.assertEqual(orders[1]["delay_s"], 10.0)
        timing = summary["timing"]
        self.assertEqual(timing["measured"], 2)
        self.assertEqual(timing["mean_ready_to_order_s"], 0.0)
        self.assertEqual(timing["mean_ready_to_discharge_s"], 10.0)
        self.assertEqual(timing["max_ready_to_discharge_s"], 15.0)

    def test_never_ready_order_has_no_timing(self):
        ward = self._ward(
            discharge_planning={
                "lead_time_s": 5,
                "orders": [{"bed": 0, "at": 0}],
            },
        )
        for _ in range(5):
            ward.tick()  # t=5: discharged, long before the 300 s window.
        order = ward.discharge_summary()["orders"][0]
        self.assertEqual(order["status"], "discharged")
        self.assertIsNone(order["ready_t"])
        self.assertIsNone(order["ready_to_order_s"])
        self.assertIsNone(order["ready_to_discharge_s"])
        timing = ward.discharge_summary()["timing"]
        self.assertEqual(timing["measured"], 0)
        self.assertEqual(timing["mean_ready_to_order_s"], 0.0)
        self.assertEqual(timing["mean_ready_to_discharge_s"], 0.0)
        self.assertEqual(timing["max_ready_to_discharge_s"], 0.0)

    def test_scenario_auto_order_timing(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "discharge-auto-order.json")
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(40):
            ward.tick()
        summary = ward.discharge_summary()
        # Beds 0 and 3 ready at 5 s; bed 0 gone at 10 s, bed 1
        # ready at 30 s and gone at 35 s. Bed 3 alarms at 8 s,
        # so its auto order is cancelled and it never discharges:
        # its ready-to-discharge time stays empty and it is not
        # counted among the measured orders.
        self.assertEqual(
            [(o["bed"], o["ready_t"], o["ready_to_order_s"],
              o["ready_to_discharge_s"]) for o in summary["orders"]],
            [
                (0, 5.0, 0.0, 5.0),
                (3, 5.0, 0.0, None),
                (1, 30.0, 0.0, 5.0),
            ],
        )
        self.assertEqual(
            summary["timing"],
            {
                "measured": 2,
                "mean_ready_to_order_s": 0.0,
                "mean_ready_to_discharge_s": 5.0,
                "max_ready_to_discharge_s": 5.0,
            },
        )

    def test_recorder_summary_carries_discharge_timing(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "discharge-auto-order.json")
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(40):
                    ward.tick()
            summary = summarize(path)
            self.assertEqual(
                summary["discharge"]["timing"],
                {
                    "measured": 2,
                    "mean_ready_to_order_s": 0.0,
                    "mean_ready_to_discharge_s": 5.0,
                    "max_ready_to_discharge_s": 5.0,
                },
            )
        finally:
            os.unlink(path)


class TestPoissonArrivals(unittest.TestCase):
    def test_flat_rate_generates_near_expected_count(self):
        # 600 one-second ticks at 3600/hr is one arrival per tick on
        # average; the count should land near 600 (sd ~24).
        queue = TriageQueue(poisson={"rate_per_hour": 3600}, seed=42)
        for i in range(600):
            queue.process_poisson_arrivals(i + 1, 1.0, 8)
        self.assertEqual(queue.poisson.generated, 595)
        self.assertGreater(queue.poisson.generated, 500)
        self.assertLess(queue.poisson.generated, 700)
        # Most arrivals were diverted: the default queue holds 8.
        self.assertEqual(queue.diverted, 587)
        self.assertEqual(queue.summary(600)["arrivals_generated"], 595)

    def test_arrivals_by_hour_buckets_by_clock_hour(self):
        queue = TriageQueue(capacity=2)
        queue.arrive(0, 3, "stable", hour=8)
        queue.arrive(10, 2, "hypoxic", hour=9)
        queue.arrive(20, 4, "stable", hour=8)
        # The second hour-8 arrival was diverted (capacity 2), but it
        # still showed up at the ED, so it still counts toward hour 8.
        self.assertEqual(queue.diverted, 1)
        self.assertEqual(
            queue.summary(20)["arrivals_by_hour"], {"8": 2, "9": 1}
        )
        # Hours wrap past midnight.
        queue.arrive(30, 3, "stable", hour=26)
        self.assertEqual(
            queue.summary(30)["arrivals_by_hour"], {"2": 1, "8": 2, "9": 1}
        )
        # Without an hour, an arrival is not bucketed at all.
        plain = TriageQueue(capacity=2)
        plain.arrive(0, 3, "stable")
        self.assertEqual(plain.summary(0)["arrivals_by_hour"], {})

    def test_arrivals_by_hour_spans_midnight(self):
        # A ward starting at 23:00 with a flat 3600/hr walk-in rate,
        # run for just over an hour, sees arrivals in both hour 23
        # and hour 0 — and the per-hour counts add up to the total.
        ward = Ward(
            beds=2,
            seed=42,
            staffing={"start_hour": 23},
            triage={"poisson": {"rate_per_hour": 3600}},
        )
        for _ in range(3700):
            ward.tick()
        summary = ward.triage_summary()
        by_hour = summary["arrivals_by_hour"]
        self.assertIn("23", by_hour)
        self.assertIn("0", by_hour)
        self.assertEqual(sum(by_hour.values()), summary["arrivals_generated"])
        self.assertGreater(sum(by_hour.values()), 3000)

    def test_hourly_rates_vary_by_hour(self):
        rates = [30] * 6 + [60, 90] + [180] * 4 + [150] * 5 + [120] * 2 + [90] * 3 + [60] * 2
        model_queue = TriageQueue(poisson={"hourly_rates": rates}, seed=42)
        model = model_queue.poisson
        self.assertEqual(model.rate_at(2), 30.0)
        self.assertEqual(model.rate_at(10), 180.0)
        self.assertEqual(model.rate_at(22), 60.0)
        # Hours wrap past midnight.
        self.assertEqual(model.rate_at(26), 30.0)
        self.assertEqual(model.rate_at(8.5), 180.0)
        # A flat rate reads the same at every hour.
        flat = TriageQueue(poisson={"rate_per_hour": 120}, seed=42).poisson
        self.assertEqual(flat.rate_at(3), 120.0)
        self.assertEqual(flat.rate_at(15), 120.0)

    def test_arrival_model_validation(self):
        with self.assertRaises(ValueError):
            TriageQueue(poisson={"rate_per_hour": 0}, seed=42)
        with self.assertRaises(ValueError):
            TriageQueue(poisson={"rate_per_hour": -5}, seed=42)
        with self.assertRaises(ValueError):
            TriageQueue(poisson={}, seed=42)
        with self.assertRaises(ValueError):
            TriageQueue(
                poisson={"rate_per_hour": 60, "hourly_rates": [60] * 24},
                seed=42,
            )
        with self.assertRaises(ValueError):
            TriageQueue(poisson={"hourly_rates": [60] * 23}, seed=42)
        with self.assertRaises(ValueError):
            TriageQueue(
                poisson={"hourly_rates": [60] * 23 + [-1]}, seed=42
            )
        with self.assertRaises(ValueError):
            TriageQueue(
                poisson={"rate_per_hour": 60, "acuity_weights": {5: 1.0}},
                seed=42,
            )
        with self.assertRaises(ValueError):
            TriageQueue(
                poisson={"rate_per_hour": 60, "profile_weights": {"sick": 1.0}},
                seed=42,
            )
        with self.assertRaises(ValueError):
            TriageQueue(
                poisson={"rate_per_hour": 60, "acuity_weights": {1: 0}},
                seed=42,
            )
        with self.assertRaises(ValueError):
            TriageQueue(poisson="fast", seed=42)

    def test_generated_arrivals_have_valid_acuity_and_profile(self):
        queue = TriageQueue(poisson={"rate_per_hour": 36000}, seed=42)
        arrivals = queue.process_poisson_arrivals(1, 3600.0, 8)
        self.assertGreater(len(arrivals), 0)
        for arrival in arrivals:
            self.assertIn(arrival["acuity"], (1, 2, 3, 4))
            self.assertIn(arrival["profile"], PROFILES)
            self.assertEqual(arrival["arrival_t"], 1.0)

    def test_seeded_runs_are_reproducible(self):
        def run():
            ward = Ward(
                beds=2,
                cleaning_s=10.0,
                seed=42,
                triage={"capacity": 8, "poisson": {"rate_per_hour": 3600}},
            )
            for _ in range(20):
                ward.tick()
            return ward.triage_summary()

        first, second = run(), run()
        self.assertEqual(first, second)
        self.assertEqual(first["arrivals_generated"], 25)

    def test_ramp_rate_interpolates_over_time(self):
        model = TriageQueue(
            poisson={
                "ramp": {
                    "at": 10,
                    "from_per_hour": 60,
                    "to_per_hour": 660,
                    "over_s": 60,
                }
            },
            seed=42,
        ).poisson
        # Before the ramp starts the rate is the starting rate.
        self.assertEqual(model.rate_at(8, 0), 60.0)
        self.assertEqual(model.rate_at(8, 10), 60.0)
        # Halfway through, halfway between the rates.
        self.assertEqual(model.rate_at(8, 40), 360.0)
        # At the end of the window, and after it, the end rate.
        self.assertEqual(model.rate_at(8, 70), 660.0)
        self.assertEqual(model.rate_at(8, 600), 660.0)
        # The ramp reads elapsed time, not the ward clock hour.
        self.assertEqual(model.rate_at(20, 40), 360.0)

    def test_ramp_step_when_over_s_is_zero(self):
        model = TriageQueue(
            poisson={
                "ramp": {
                    "at": 5,
                    "from_per_hour": 60,
                    "to_per_hour": 600,
                    "over_s": 0,
                }
            },
            seed=42,
        ).poisson
        self.assertEqual(model.rate_at(8, 4), 60.0)
        self.assertEqual(model.rate_at(8, 5), 600.0)
        self.assertEqual(model.rate_at(8, 500), 600.0)

    def test_ramp_validation(self):
        with self.assertRaises(ValueError):
            TriageQueue(
                poisson={
                    "rate_per_hour": 60,
                    "ramp": {"from_per_hour": 60, "to_per_hour": 600},
                },
                seed=42,
            )
        with self.assertRaises(ValueError):
            TriageQueue(
                poisson={
                    "hourly_rates": [60] * 24,
                    "ramp": {"from_per_hour": 60, "to_per_hour": 600},
                },
                seed=42,
            )
        with self.assertRaises(ValueError):
            TriageQueue(
                poisson={"ramp": {"to_per_hour": 600, "over_s": 60}},
                seed=42,
            )
        with self.assertRaises(ValueError):
            TriageQueue(
                poisson={
                    "ramp": {
                        "from_per_hour": -1,
                        "to_per_hour": 600,
                        "over_s": 60,
                    }
                },
                seed=42,
            )
        with self.assertRaises(ValueError):
            TriageQueue(
                poisson={
                    "ramp": {
                        "from_per_hour": 60,
                        "to_per_hour": 600,
                        "over_s": -5,
                    }
                },
                seed=42,
            )
        with self.assertRaises(ValueError):
            TriageQueue(
                poisson={
                    "ramp": {
                        "at": -1,
                        "from_per_hour": 60,
                        "to_per_hour": 600,
                        "over_s": 60,
                    }
                },
                seed=42,
            )
        with self.assertRaises(ValueError):
            TriageQueue(poisson={"ramp": "fast"}, seed=42)

    def test_ramp_generates_more_arrivals_as_rate_rises(self):
        # A 60 -> 3600/hr ramp over 60 s: the last 30 s run at a far
        # higher rate than the first 30, so most arrivals land late.
        queue = TriageQueue(
            capacity=100,
            poisson={
                "ramp": {
                    "from_per_hour": 60,
                    "to_per_hour": 3600,
                    "over_s": 60,
                }
            },
            seed=42,
        )
        early = late = 0
        for i in range(60):
            arrivals = queue.process_poisson_arrivals(i + 1, 1.0, 8)
            if i < 30:
                early += len(arrivals)
            else:
                late += len(arrivals)
        self.assertEqual((early, late), (6, 24))
        self.assertEqual(queue.poisson.generated, 30)

    def test_ramp_in_summary_and_run_summary(self):
        ward = Ward(
            beds=4,
            cleaning_s=10.0,
            seed=42,
            triage={
                "capacity": 5,
                "poisson": {
                    "ramp": {
                        "from_per_hour": 60,
                        "to_per_hour": 1800,
                        "over_s": 60,
                    }
                },
            },
            chaos=[
                ChaosEvent("discharge", at=5, bed=1),
                ChaosEvent("discharge", at=8, bed=2),
            ],
        )
        for _ in range(60):
            snap = ward.tick()
        summary = ward.triage_summary()
        self.assertEqual(
            summary["arrival_ramp"],
            {
                "at": 0.0,
                "from_per_hour": 60.0,
                "to_per_hour": 1800.0,
                "over_s": 60.0,
            },
        )
        self.assertEqual(summary["arrival_rate_per_hour"], 1800.0)
        self.assertEqual(summary["arrivals_generated"], 11)
        self.assertEqual(summary["admitted"], 2)
        self.assertEqual(summary["diverted"], 4)
        # The live arrivals view tracks the ramped rate too.
        self.assertEqual(snap["arrivals"]["arrival_rate_per_hour"], 1800.0)
        self.assertEqual(snap["arrivals"]["arrivals_total"], 11)
        # The run summary carries the ramp config from the last tick.
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            ward.tick()
        summary = summarize(path)
        self.assertEqual(
            summary["triage"]["arrival_ramp"],
            {
                "at": 0.0,
                "from_per_hour": 60.0,
                "to_per_hour": 1800.0,
                "over_s": 60.0,
            },
        )
        self.assertEqual(summary["triage"]["arrival_rate_per_hour"], 1800.0)

    def test_ramp_seeded_runs_are_reproducible(self):
        def run():
            ward = Ward(
                beds=2,
                cleaning_s=10.0,
                seed=42,
                triage={
                    "capacity": 8,
                    "poisson": {
                        "ramp": {
                            "from_per_hour": 60,
                            "to_per_hour": 1800,
                            "over_s": 60,
                        }
                    },
                },
            )
            for _ in range(20):
                ward.tick()
            return ward.triage_summary()

        first, second = run(), run()
        self.assertEqual(first, second)
        self.assertEqual(first["arrivals_generated"], 2)

    def test_poisson_arrivals_feed_queue_and_get_admitted(self):
        ward = Ward(
            beds=2,
            cleaning_s=10.0,
            seed=42,
            triage={"capacity": 8, "poisson": {"rate_per_hour": 3600}},
        )
        ward.tick()  # t=1
        ward.discharge(0)
        for _ in range(14):
            snap = ward.tick()
        # Discharged at t=1, cleaning 10 s: bed 0 free at t=11, and
        # the highest-priority walk-in takes it with fresh vitals.
        summary = ward.triage_summary()
        self.assertEqual(summary["arrivals_generated"], 14)
        self.assertEqual(summary["admitted"], 1)
        self.assertTrue(snap["beds"][0]["online"])
        self.assertEqual(snap["beds"][0]["profile"], "febrile")
        self.assertEqual(snap["beds"][0]["acuity"], 2)
        # Admitted at t=11, so five readings by t=15: fresh vitals,
        # not the discharged patient's.
        self.assertEqual(snap["beds"][0]["seq"], 5)

    def test_triage_summary_carries_arrival_rate(self):
        ward = Ward(
            beds=2,
            seed=42,
            triage={"poisson": {"rate_per_hour": 120}},
        )
        # Before the first tick there is no current rate yet.
        summary = ward.triage_summary()
        self.assertIsNone(summary["arrival_rate_per_hour"])
        self.assertEqual(summary["arrivals_generated"], 0)
        self.assertIsNone(summary["arrival_hourly_rates"])
        ward.tick()
        summary = ward.triage_summary()
        self.assertEqual(summary["arrival_rate_per_hour"], 120.0)
        # And a ward with no arrival model reports no rate at all.
        plain = Ward(beds=2, seed=42)
        plain.tick()
        plain_summary = plain.triage_summary()
        self.assertIsNone(plain_summary["arrival_rate_per_hour"])
        self.assertEqual(plain_summary["arrivals_generated"], 0)

    def test_scenario_arrivals(self):
        cfg = load_scenario(os.path.join(HERE, "..", "scenarios", "arrivals.json"))
        self.assertEqual(cfg["triage"].poisson.rate_at(8), 180.0)
        self.assertEqual(cfg["triage"].poisson.rate_at(2), 30.0)
        ward = build_ward(cfg, seed=42)
        for _ in range(60):
            ward.tick()
        # 180/hr over 60 s is 3 arrivals on average; two take the
        # beds freed by the discharges at 5 s and 8 s, one still waits.
        summary = ward.triage_summary()
        self.assertEqual(summary["arrivals_generated"], 3)
        self.assertEqual(summary["admitted"], 2)
        self.assertEqual(summary["diverted"], 0)
        self.assertEqual(summary["waiting_total"], 1)
        self.assertEqual(summary["arrival_rate_per_hour"], 180.0)
        self.assertEqual(len(summary["arrival_hourly_rates"]), 24)
        # All 3 walk-ins arrived in hour 8 (the run starts at 08:00).
        self.assertEqual(summary["arrivals_by_hour"], {"8": 3})

    def test_recorder_summary_carries_arrivals(self):
        cfg = load_scenario(os.path.join(HERE, "..", "scenarios", "arrivals.json"))
        ward = build_ward(cfg, seed=42)
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(60):
                ward.tick()
        s = summarize(path)
        self.assertEqual(s["triage"]["admitted"], 2)
        self.assertEqual(s["triage"]["diverted"], 0)
        self.assertEqual(s["triage"]["arrivals_generated"], 3)
        self.assertEqual(s["triage"]["arrival_rate_per_hour"], 180.0)
        # The run summary carries the per-hour arrivals and the
        # configured hourly rates, so the load shape is visible.
        self.assertEqual(s["triage"]["arrivals_by_hour"], {"8": 3})
        self.assertEqual(len(s["triage"]["arrival_hourly_rates"]), 24)
        self.assertEqual(s["triage"]["arrival_hourly_rates"][8], 180.0)

    def test_scenario_rejects_bad_poisson(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(
                {"beds": 1, "triage": {"poisson": {"rate_per_hour": 0}}}, f
            )
            path = f.name
        try:
            with self.assertRaises(ValueError):
                load_scenario(path)
        finally:
            os.unlink(path)

    def test_arrivals_view_counts_rate_by_hour_and_diversion(self):
        queue = TriageQueue(capacity=2)
        queue.arrive(0, 3, "stable", hour=8)
        queue.arrive(10, 2, "hypoxic", hour=9)
        queue.arrive(20, 4, "stable", hour=8)
        view = queue.arrivals_view(20)
        # No Poisson model, so there is no current rate.
        self.assertIsNone(view["arrival_rate_per_hour"])
        self.assertEqual(view["t"], 20)
        self.assertEqual(view["arrivals_last_hour"], 3)
        self.assertEqual(view["arrivals_total"], 3)
        self.assertEqual(view["arrivals_by_hour"], {"8": 2, "9": 1})
        self.assertEqual(view["waiting_total"], 2)
        self.assertEqual(view["capacity"], 2)
        self.assertEqual(view["admitted"], 0)
        # The third arrival was diverted (capacity 2) — and the
        # queue is still full, so the ward is still diverting.
        self.assertEqual(view["diverted"], 1)
        self.assertEqual(view["diverted_last_hour"], 1)
        self.assertTrue(view["diverting"])

    def test_arrivals_view_last_hour_window(self):
        queue = TriageQueue(capacity=8)
        queue.arrive(0, 3, "stable", hour=8)
        queue.arrive(3700, 3, "stable", hour=9)
        view = queue.arrivals_view(3700)
        # The window is (now - 3600, now]: the arrival at t=0 is
        # exactly an hour old, so it falls outside it.
        self.assertEqual(view["arrivals_last_hour"], 1)
        self.assertEqual(view["arrivals_total"], 2)
        self.assertEqual(view["diverted_last_hour"], 0)
        self.assertFalse(view["diverting"])

    def test_arrivals_view_carries_current_poisson_rate(self):
        queue = TriageQueue(poisson={"rate_per_hour": 120}, seed=42)
        self.assertIsNone(queue.arrivals_view(0)["arrival_rate_per_hour"])
        queue.process_poisson_arrivals(1, 1.0, 8)
        self.assertEqual(
            queue.arrivals_view(1)["arrival_rate_per_hour"], 120.0
        )

    def test_arrivals_in_snapshot_endpoint_and_updates_live(self):
        ward = Ward(
            beds=2,
            seed=42,
            triage={"poisson": {"rate_per_hour": 3600}},
        )
        for _ in range(10):
            ward.tick()
        first = ward.tick()["arrivals"]
        self.assertEqual(first["arrival_rate_per_hour"], 3600.0)
        self.assertEqual(
            first["arrivals_last_hour"], first["arrivals_total"]
        )
        for _ in range(590):
            ward.tick()
        snap = ward.tick()
        view = snap["arrivals"]
        # A seeded 600-tick run at 3600/hr is ~600 arrivals, all
        # inside the first ward hour, and the count grew as ticks
        # happened rather than staying at the first snapshot's.
        self.assertGreater(view["arrivals_last_hour"], first["arrivals_last_hour"])
        self.assertEqual(view["arrivals_last_hour"], view["arrivals_total"])
        self.assertGreater(view["arrivals_last_hour"], 500)
        self.assertLess(view["arrivals_last_hour"], 700)
        self.assertEqual(view["arrivals_by_hour"], {"8": view["arrivals_total"]})
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/arrivals")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(
                data["arrivals_last_hour"], view["arrivals_last_hour"]
            )
            self.assertEqual(data["diverted"], view["diverted"])
            self.assertEqual(data["diverting"], view["diverting"])
            ward.partitioned = True
            status, _ = get(port, "/arrivals")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_ws_frame_carries_arrivals_and_updates(self):
        # A fast walk-in rate, so the arrivals view in successive
        # frames grows visibly as the ward ticks.
        ward = Ward(
            beds=2,
            rate_hz=20.0,
            seed=42,
            triage={"poisson": {"rate_per_hour": 360000}},
        )
        server, port = serve_in_thread(ward)
        try:
            ws = WsClient(port)
            try:
                first = json.loads(ws.read_until_opcode(1))
                self.assertIn("arrivals", first)
                self.assertEqual(
                    first["arrivals"]["arrival_rate_per_hour"], 360000.0
                )
                later = first
                for _ in range(10):
                    later = json.loads(ws.read_until_opcode(1))
                self.assertGreater(
                    later["arrivals"]["arrivals_last_hour"],
                    first["arrivals"]["arrivals_last_hour"],
                )
                self.assertEqual(
                    later["arrivals"]["arrivals_last_hour"],
                    later["arrivals"]["arrivals_total"],
                )
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()


class TestNEWS2(unittest.TestCase):
    def _signs(self, **over):
        signs = {
            "heart_rate": 70,
            "spo2": 98,
            "systolic": 120,
            "diastolic": 80,
            "temperature": 37.0,
            "resp_rate": 16,
        }
        signs.update(over)
        return signs

    def test_component_boundaries(self):
        # Respiratory rate: <=8: 3, 9-11: 1, 12-20: 0, 21-24: 2, >=25: 3.
        for rr, want in ((8, 3), (9, 1), (11, 1), (12, 0), (20, 0), (21, 2), (24, 2), (25, 3)):
            self.assertEqual(score_signs(self._signs(resp_rate=rr))["components"]["resp_rate"], want, rr)
        # SpO2 Scale 1: <=91: 3, 92-93: 2, 94-95: 1, >=96: 0.
        for spo2, want in ((91, 3), (92, 2), (93, 2), (94, 1), (95, 1), (96, 0)):
            self.assertEqual(score_signs(self._signs(spo2=spo2))["components"]["spo2"], want, spo2)
        # Systolic: <=90: 3, 91-100: 2, 101-110: 1, 111-219: 0, >=220: 3.
        for sys, want in ((90, 3), (91, 2), (100, 2), (101, 1), (110, 1), (111, 0), (219, 0), (220, 3)):
            self.assertEqual(score_signs(self._signs(systolic=sys))["components"]["systolic"], want, sys)
        # Heart rate: <=40: 3, 41-50: 1, 51-90: 0, 91-110: 1, 111-130: 2, >=131: 3.
        for hr, want in ((40, 3), (41, 1), (50, 1), (51, 0), (90, 0), (91, 1), (110, 1), (111, 2), (130, 2), (131, 3)):
            self.assertEqual(score_signs(self._signs(heart_rate=hr))["components"]["heart_rate"], want, hr)
        # Temperature: <=35.0: 3, 35.1-36.0: 1, 36.1-38.0: 0, 38.1-39.0: 1, >=39.1: 2.
        for temp, want in ((35.0, 3), (35.1, 1), (36.0, 1), (36.1, 0), (38.0, 0), (38.1, 1), (39.0, 1), (39.1, 2)):
            self.assertEqual(score_signs(self._signs(temperature=temp))["components"]["temperature"], want, temp)

    def test_aggregate_risk_and_red_score(self):
        normal = score_signs(self._signs())
        self.assertEqual(normal["score"], 0)
        self.assertEqual(normal["risk"], "low")
        self.assertFalse(normal["red_score"])
        self.assertIn("routine monitoring", normal["response"])
        # One parameter scoring 3 is a red score: medium risk even
        # when the aggregate is low.
        red = score_signs(self._signs(spo2=90))
        self.assertEqual(red["score"], 3)
        self.assertTrue(red["red_score"])
        self.assertEqual(red["risk"], "medium")
        self.assertIn("ward team", red["response"])
        # 5-6 without a red score is medium.
        medium = score_signs(self._signs(spo2=93, resp_rate=22, heart_rate=95))
        self.assertEqual(medium["score"], 5)
        self.assertFalse(medium["red_score"])
        self.assertEqual(medium["risk"], "medium")
        # 7 or more is high.
        high = score_signs(self._signs(spo2=90, resp_rate=22, heart_rate=95, temperature=38.5))
        self.assertEqual(high["score"], 7)
        self.assertEqual(high["risk"], "high")
        self.assertIn("critical care", high["response"])

    def test_reading_carries_news2(self):
        ward = Ward(beds=2, profiles=["stable", "hypoxic"], seed=42)
        snap = ward.tick()
        stable = snap["beds"][0]["news2"]
        self.assertEqual(stable["risk"], "low")
        self.assertFalse(stable["red_score"])
        hypoxic = snap["beds"][1]["news2"]
        self.assertEqual(hypoxic["risk"], "medium")
        self.assertTrue(hypoxic["red_score"])
        self.assertEqual(hypoxic["components"]["spo2"], 3)

    def test_news2_does_not_touch_the_alarm_list(self):
        # The score is a parallel track: a hypoxic patient's alarms
        # are only the ones alarms_for raises, never a NEWS2 alarm.
        known = {
            "tachycardia", "bradycardia", "low_spo2", "hypertension",
            "hypotension", "fever", "hypothermia", "tachypnea",
            "missed_dose",
        }
        ward = Ward(beds=1, profiles=["hypoxic"], seed=7)
        for _ in range(600):
            snap = ward.tick()
            self.assertTrue(set(snap["beds"][0]["alarms"]) <= known)

    def test_storm_pushes_patient_high_then_episode_clears(self):
        ward = Ward(
            beds=1,
            profiles=["febrile"],
            chaos=[ChaosEvent("alarm_storm", at=1, duration=10, bed=0)],
            seed=3,
        )
        snap = ward.tick()  # t=1: storm starts
        self.assertEqual(snap["beds"][0]["news2"]["risk"], "high")
        self.assertGreaterEqual(snap["beds"][0]["news2"]["score"], 7)
        for _ in range(39):
            ward.tick()
        m = ward.monitors[0]
        self.assertEqual(m.escalations_raised, 2)
        first = m.escalation_history[0]
        self.assertEqual(first["raised_t"], 1.0)
        self.assertEqual(first["cleared_t"], 14.0)
        self.assertEqual(first["peak_score"], 11)
        self.assertEqual(first["peak_risk"], "high")
        self.assertIsNone(m._escalation)

    def test_hypoxic_patient_stays_escalated(self):
        ward = Ward(beds=1, profiles=["hypoxic"], seed=3)
        for _ in range(5):
            snap = ward.tick()
        self.assertTrue(snap["beds"][0]["news2"]["red_score"])
        m = ward.monitors[0]
        self.assertIsNotNone(m._escalation)
        self.assertEqual(m._escalation["raised_t"], 1.0)
        # The red SpO2 score alone is 3 points, so the peak is at
        # least that; the episode raised at medium risk.
        self.assertGreaterEqual(m._escalation["peak_score"], 3)
        self.assertEqual(m._escalation["peak_risk"], "medium")

    def test_discharge_closes_open_episode(self):
        ward = Ward(beds=1, profiles=["hypoxic"], seed=3)
        for _ in range(5):
            ward.tick()
        self.assertIsNotNone(ward.monitors[0]._escalation)
        ward.discharge(0)
        m = ward.monitors[0]
        self.assertIsNone(m._escalation)
        self.assertEqual(m.escalation_history[0]["cleared_t"], 5.0)

    def test_no_score_while_offline_or_unadmitted(self):
        ward = Ward(
            beds=1,
            profiles=["hypoxic"],
            chaos=[ChaosEvent("dropout", at=1, duration=5, bed=0)],
            seed=3,
        )
        ward.tick()
        ward.tick()
        self.assertIsNone(
            ward.monitors[0].news2_detail(ward.elapsed)["news2"]
        )
        for _ in range(5):
            ward.tick()
        self.assertIsNotNone(
            ward.monitors[0].news2_detail(ward.elapsed)["news2"]
        )
        ward2 = Ward(
            beds=2,
            profiles=["stable", "stable"],
            timeline=Timeline([TimelinePhase(0, 1, ramp_s=0)]),
            seed=3,
        )
        ward2.tick()
        detail = ward2.monitors[1].news2_detail(ward2.elapsed)
        self.assertFalse(detail["admitted"])
        self.assertIsNone(detail["news2"])
        self.assertFalse(detail["escalated"])

    def test_news2_in_snapshot_endpoint_and_ws_frame(self):
        ward = Ward(beds=2, profiles=["stable", "hypoxic"], seed=42)
        ward.tick()
        snap = ward.snapshot()
        self.assertIn("early_warning", snap)
        self.assertEqual(snap["early_warning"]["medium_risk"], 1)
        self.assertEqual(snap["early_warning"]["low_risk"], 1)
        self.assertEqual(snap["early_warning"]["escalated"], 1)
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/news2")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["escalations_raised"], 1)
            self.assertEqual(data["beds"][1]["news2"]["risk"], "medium")
            ward.partitioned = True
            status, _ = get(port, "/news2")
            self.assertEqual(status, 503)
            ward.partitioned = False
        finally:
            server.shutdown()
            server.server_close()
        ward2 = Ward(beds=1, profiles=["hypoxic"], rate_hz=20.0, seed=42)
        server, port = serve_in_thread(ward2)
        try:
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                self.assertIn("early_warning", msg)
                self.assertEqual(msg["early_warning"]["escalated"], 1)
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_news2(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "news2.json")
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(40):
            snap = ward.tick()
        # Bed 0 stable: low, never escalates. Bed 1 hypoxic: medium
        # on a red SpO2 score, escalated from t=1. Bed 2
        # tachycardic: low. Bed 3 febrile: a medium episode on its
        # own at t=5-9, then a high one under the storm at t=10,
        # peaking at 11 and clearing at t=40.
        self.assertEqual(snap["beds"][0]["news2"]["risk"], "low")
        self.assertEqual(snap["beds"][1]["news2"]["risk"], "medium")
        self.assertTrue(snap["beds"][1]["news2"]["red_score"])
        self.assertEqual(snap["beds"][2]["news2"]["risk"], "low")
        summary = ward.early_warning_summary()
        self.assertEqual(summary["medium_risk"], 1)
        self.assertEqual(summary["low_risk"], 3)
        self.assertEqual(summary["escalated"], 1)
        self.assertEqual(summary["escalations_raised"], 3)
        bed3 = summary["beds"][3]
        self.assertEqual(bed3["escalations_raised"], 2)
        self.assertEqual(bed3["episodes"][0]["raised_t"], 5.0)
        self.assertEqual(bed3["episodes"][0]["peak_score"], 6)
        self.assertEqual(bed3["episodes"][1]["peak_score"], 11)
        self.assertEqual(bed3["episodes"][1]["peak_risk"], "high")
        self.assertEqual(bed3["episodes"][1]["cleared_t"], 40.0)

    def test_recorder_summary_carries_early_warning(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "news2.json")
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(40):
                    ward.tick()
            summary = summarize(path)
            ew = summary["early_warning"]
            self.assertEqual(ew["medium_risk"], 1)
            self.assertEqual(ew["low_risk"], 3)
            self.assertEqual(ew["escalated"], 1)
            self.assertEqual(ew["escalations_raised"], 3)
        finally:
            os.unlink(path)


class TestOxygen(unittest.TestCase):
    def _signs(self, **over):
        signs = {
            "heart_rate": 70,
            "spo2": 98,
            "systolic": 120,
            "diastolic": 80,
            "temperature": 37.0,
            "resp_rate": 16,
        }
        signs.update(over)
        return signs

    def test_spo2_scale2_boundaries(self):
        # Scale 2 (on oxygen): <=83: 3, 84-85: 2, 86-87: 1, 88-92: 0,
        # 93-96: 2, >=97: 3. The target band is 88-92: above it is a
        # warning, not a reassurance.
        for spo2, want in (
            (83, 3), (84, 2), (85, 2), (86, 1), (87, 1),
            (88, 0), (92, 0), (93, 2), (96, 2), (97, 3),
        ):
            self.assertEqual(score_spo2(spo2, on_oxygen=True), want, spo2)
        # Scale 1 is unchanged: the same readings score differently.
        for spo2, want in ((91, 3), (94, 1), (96, 0), (97, 0)):
            self.assertEqual(score_spo2(spo2), want, spo2)
            self.assertEqual(score_spo2(spo2, on_oxygen=False), want, spo2)

    def test_score_signs_reports_spo2_scale(self):
        # SpO2 95 scores 1 on Scale 1 and 2 on Scale 2; 89 scores
        # 3 on Scale 1 and 0 on Scale 2 — the scale flips the
        # judgement, so the score says which table it used.
        on_air = score_signs(self._signs(spo2=95))
        self.assertEqual(on_air["components"]["spo2"], 1)
        self.assertEqual(on_air["spo2_scale"], 1)
        on_o2 = score_signs(self._signs(spo2=95), on_oxygen=True)
        self.assertEqual(on_o2["components"]["spo2"], 2)
        self.assertEqual(on_o2["spo2_scale"], 2)
        self.assertEqual(
            score_signs(self._signs(spo2=89))["components"]["spo2"], 3
        )
        self.assertEqual(
            score_signs(self._signs(spo2=89), on_oxygen=True)["components"]["spo2"],
            0,
        )
        # Everything else in the score is identical across scales.
        self.assertEqual(
            {k: v for k, v in on_air["components"].items() if k != "spo2"},
            {k: v for k, v in on_o2["components"].items() if k != "spo2"},
        )

    def test_reading_carries_on_oxygen_and_scale(self):
        ward = Ward(
            beds=2,
            profiles=["hypoxic", "hypoxic"],
            oxygen=[True, False],
            seed=42,
        )
        snap = ward.tick()
        on_o2, off_o2 = snap["beds"]
        self.assertTrue(on_o2["on_oxygen"])
        self.assertEqual(on_o2["news2"]["spo2_scale"], 2)
        self.assertFalse(off_o2["on_oxygen"])
        self.assertEqual(off_o2["news2"]["spo2_scale"], 1)
        detail = ward.monitors[0].news2_detail(ward.elapsed)
        self.assertTrue(detail["on_oxygen"])
        summary = ward.early_warning_summary()
        self.assertEqual(summary["on_oxygen"], 1)

    def test_oxygen_is_scoring_only(self):
        # Oxygen therapy changes the score, never the vitals or the
        # alarms: two wards with the same seed and profiles emit
        # identical signs and alarm lists, oxygen flag aside.
        plain = Ward(beds=2, profiles=["stable", "hypoxic"], seed=42)
        oxygenated = Ward(
            beds=2,
            profiles=["stable", "hypoxic"],
            oxygen=[True, True],
            seed=42,
        )
        for _ in range(40):
            a = plain.tick()
            b = oxygenated.tick()
            for ra, rb in zip(a["beds"], b["beds"]):
                for key in (
                    "heart_rate", "spo2", "systolic", "diastolic",
                    "temperature", "resp_rate",
                ):
                    self.assertEqual(ra[key], rb[key], key)
                self.assertEqual(ra["alarms"], rb["alarms"])

    def test_admit_resets_oxygen(self):
        ward = Ward(beds=1, profiles=["stable"], oxygen=[True], seed=42)
        ward.tick()
        self.assertTrue(ward.monitors[0].on_oxygen)
        ward.discharge(0)
        for _ in range(31):
            ward.tick()
        ward.admit(0)
        self.assertFalse(ward.monitors[0].on_oxygen)
        ward.discharge(0)
        for _ in range(31):
            ward.tick()
        ward.admit(0, on_oxygen=True)
        self.assertTrue(ward.monitors[0].on_oxygen)
        self.assertTrue(ward.tick()["beds"][0]["on_oxygen"])

    def test_oxygen_validation(self):
        with self.assertRaises(ValueError):
            Monitor(0, on_oxygen="yes")
        with self.assertRaises(ValueError):
            Ward(beds=1, oxygen=["yes"])
        with self.assertRaises(ValueError):
            Ward(beds=1, oxygen=[1])
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "oxygen.json")
        )
        cfg["profiles"] = ["stable"]
        cfg["oxygen"] = [1]
        with self.assertRaises(ValueError):
            build_ward(cfg, seed=42)

    def test_scenario_oxygen(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "oxygen.json")
        )
        ward = build_ward(cfg, seed=42)
        snap = ward.tick()
        # t=1: bed 0 stable on oxygen at SpO2 95.12 scores 2 on
        # Scale 2 (93-96 on oxygen) and stays low; bed 1 hypoxic
        # on oxygen at 88.08 is inside the 88-92 target band and
        # scores 0 on SpO2; bed 2 hypoxic off oxygen at 88.7
        # scores 3 on Scale 1 and is medium; bed 3 stable scores 0.
        self.assertEqual(snap["beds"][0]["news2"]["components"]["spo2"], 2)
        self.assertEqual(snap["beds"][0]["news2"]["risk"], "low")
        self.assertEqual(snap["beds"][1]["news2"]["components"]["spo2"], 0)
        self.assertEqual(snap["beds"][1]["news2"]["score"], 4)
        self.assertEqual(snap["beds"][2]["news2"]["components"]["spo2"], 3)
        self.assertEqual(snap["beds"][2]["news2"]["risk"], "medium")
        self.assertEqual(snap["beds"][3]["news2"]["score"], 0)
        for _ in range(39):
            snap = ward.tick()
        # Over 40 ticks the patient on oxygen drifts above the
        # target band and escalates twice, the hypoxic patient on
        # oxygen never escalates, and the hypoxic patient off
        # oxygen stays escalated from t=1.
        summary = ward.early_warning_summary()
        self.assertEqual(summary["on_oxygen"], 2)
        self.assertEqual(summary["medium_risk"], 2)
        self.assertEqual(summary["low_risk"], 2)
        self.assertEqual(summary["escalated"], 2)
        self.assertEqual(summary["escalations_raised"], 3)
        self.assertEqual(summary["beds"][0]["escalations_raised"], 2)
        self.assertEqual(summary["beds"][1]["escalations_raised"], 0)
        self.assertEqual(summary["beds"][2]["escalations_raised"], 1)

class TestACVPU(unittest.TestCase):
    def _signs(self, **over):
        signs = {
            "heart_rate": 70,
            "spo2": 98,
            "systolic": 120,
            "diastolic": 80,
            "temperature": 37.0,
            "resp_rate": 16,
        }
        signs.update(over)
        return signs

    def test_acvpu_scoring(self):
        # Alert scores 0; Confusion, Voice, Pain, Unresponsive
        # each score 3 — NEWS2's sixth parameter is all or nothing.
        self.assertEqual(score_consciousness("alert"), 0)
        for level in ("confusion", "voice", "pain", "unresponsive"):
            self.assertEqual(score_consciousness(level), 3, level)
        for bad in ("asleep", "ALERT", "Alert", "", None, 0, True):
            with self.assertRaises(ValueError, msg=repr(bad)):
                validate_consciousness(bad)

    def test_score_signs_includes_consciousness(self):
        # A normal set of vitals with an Alert patient scores 0
        # and stays low; the same vitals with a patient responding
        # only to voice score 3 on consciousness alone, which is a
        # red score and makes the risk medium.
        normal = score_signs(self._signs())
        self.assertEqual(normal["components"]["consciousness"], 0)
        self.assertEqual(normal["score"], 0)
        self.assertEqual(normal["risk"], "low")
        voice = score_signs(self._signs(), consciousness="voice")
        self.assertEqual(voice["components"]["consciousness"], 3)
        self.assertEqual(voice["score"], 3)
        self.assertTrue(voice["red_score"])
        self.assertEqual(voice["risk"], "medium")
        self.assertIn("ward team", voice["response"])
        # The score now has six components, one per NEWS2 parameter.
        self.assertEqual(
            set(normal["components"]),
            {"resp_rate", "spo2", "systolic", "heart_rate",
             "temperature", "consciousness"},
        )
        # Consciousness stacks with the vitals: a hypoxic patient
        # who is also confused is high, not just medium.
        high = score_signs(
            self._signs(spo2=90), consciousness="confusion"
        )
        self.assertEqual(high["score"], 6)
        self.assertEqual(high["risk"], "medium")
        higher = score_signs(
            self._signs(spo2=90, resp_rate=22), consciousness="pain"
        )
        self.assertEqual(higher["score"], 8)
        self.assertEqual(higher["risk"], "high")

    def test_reading_carries_consciousness(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            consciousness=["alert", "voice"],
            seed=42,
        )
        snap = ward.tick()
        alert, voice = snap["beds"]
        self.assertEqual(alert["consciousness"], "alert")
        self.assertEqual(alert["news2"]["components"]["consciousness"], 0)
        self.assertEqual(voice["consciousness"], "voice")
        self.assertEqual(voice["news2"]["components"]["consciousness"], 3)
        self.assertTrue(voice["news2"]["red_score"])
        # No consciousness named: Alert, the same as before.
        plain = Ward(beds=1, profiles=["stable"], seed=42)
        self.assertEqual(plain.tick()["beds"][0]["consciousness"], "alert")
        # The early-warning summary carries the level per bed and
        # counts the patients who are not Alert.
        summary = ward.early_warning_summary()
        self.assertEqual(summary["beds"][1]["consciousness"], "voice")
        self.assertEqual(summary["not_alert"], 1)

    def test_consciousness_is_scoring_only(self):
        # Consciousness changes the score, never the vitals or the
        # alarms: two wards with the same seed and profiles emit
        # identical signs and alarm lists, consciousness aside.
        plain = Ward(beds=2, profiles=["stable", "hypoxic"], seed=42)
        altered = Ward(
            beds=2,
            profiles=["stable", "hypoxic"],
            consciousness=["pain", "unresponsive"],
            seed=42,
        )
        for _ in range(40):
            a = plain.tick()
            b = altered.tick()
            for ra, rb in zip(a["beds"], b["beds"]):
                for key in (
                    "heart_rate", "spo2", "systolic", "diastolic",
                    "temperature", "resp_rate",
                ):
                    self.assertEqual(ra[key], rb[key], key)
                self.assertEqual(ra["alarms"], rb["alarms"])

    def test_admit_resets_consciousness(self):
        ward = Ward(
            beds=1, profiles=["stable"], consciousness=["pain"], seed=42
        )
        ward.tick()
        self.assertEqual(ward.monitors[0].consciousness, "pain")
        ward.discharge(0)
        for _ in range(31):
            ward.tick()
        ward.admit(0)
        self.assertEqual(ward.monitors[0].consciousness, "alert")
        self.assertEqual(ward.tick()["beds"][0]["consciousness"], "alert")
        ward.discharge(0)
        for _ in range(31):
            ward.tick()
        ward.admit(0, consciousness="voice")
        self.assertEqual(ward.monitors[0].consciousness, "voice")
        self.assertEqual(ward.tick()["beds"][0]["consciousness"], "voice")
        self.assertEqual(
            ward.tick()["beds"][0]["news2"]["components"]["consciousness"],
            3,
        )

    def test_consciousness_validation(self):
        with self.assertRaises(ValueError):
            Monitor(0, consciousness="asleep")
        with self.assertRaises(ValueError):
            Ward(beds=1, consciousness=["asleep"])
        with self.assertRaises(ValueError):
            Ward(beds=1, consciousness=[None])
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "news2-acvpu.json")
        )
        cfg["consciousness"] = ["asleep", "alert", "alert", "alert"]
        with self.assertRaises(ValueError):
            build_ward(cfg, seed=42)

    def test_scenario_news2_acvpu(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "news2-acvpu.json")
        )
        ward = build_ward(cfg, seed=42)
        snap = ward.tick()
        # t=1: bed 0 stable and Alert scores 0 and stays low.
        # Bed 1 is stable but responds only to voice: the
        # consciousness red score alone makes it medium. Bed 2 is
        # hypoxic and confused: SpO2 3 plus consciousness 3, high.
        # Bed 3 is febrile and unresponsive: high on consciousness
        # plus a febrile heart rate and temperature.
        self.assertEqual(snap["beds"][0]["news2"]["score"], 0)
        self.assertEqual(snap["beds"][0]["news2"]["risk"], "low")
        self.assertEqual(
            snap["beds"][1]["news2"]["components"]["consciousness"], 3
        )
        self.assertTrue(snap["beds"][1]["news2"]["red_score"])
        self.assertEqual(snap["beds"][1]["news2"]["risk"], "medium")
        self.assertEqual(snap["beds"][2]["news2"]["score"], 8)
        self.assertEqual(snap["beds"][2]["news2"]["risk"], "high")
        self.assertEqual(snap["beds"][3]["news2"]["score"], 7)
        self.assertEqual(snap["beds"][3]["news2"]["risk"], "high")
        for _ in range(39):
            snap = ward.tick()
        # Consciousness does not change over a run, so all three
        # non-Alert patients stay escalated from t=1; the two high
        # ones peak at 9.
        summary = ward.early_warning_summary()
        self.assertEqual(summary["not_alert"], 3)
        self.assertEqual(summary["high_risk"], 2)
        self.assertEqual(summary["medium_risk"], 1)
        self.assertEqual(summary["low_risk"], 1)
        self.assertEqual(summary["escalated"], 3)
        self.assertEqual(summary["escalations_raised"], 3)
        self.assertEqual(summary["beds"][0]["escalations_raised"], 0)
        self.assertEqual(summary["beds"][1]["escalations_raised"], 1)
        self.assertEqual(summary["beds"][1]["episodes"][0]["peak_score"], 4)
        self.assertEqual(summary["beds"][1]["episodes"][0]["peak_risk"], "medium")
        self.assertEqual(summary["beds"][2]["episodes"][0]["peak_score"], 9)
        self.assertEqual(summary["beds"][2]["episodes"][0]["peak_risk"], "high")
        self.assertEqual(summary["beds"][3]["episodes"][0]["peak_score"], 9)
        self.assertEqual(summary["beds"][3]["episodes"][0]["peak_risk"], "high")

    def test_recorder_summary_carries_not_alert(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "news2-acvpu.json")
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(40):
                    ward.tick()
            summary = summarize(path)
            ew = summary["early_warning"]
            self.assertEqual(ew["not_alert"], 3)
            self.assertEqual(ew["high_risk"], 2)
            self.assertEqual(ew["medium_risk"], 1)
            self.assertEqual(ew["low_risk"], 1)
            self.assertEqual(ew["escalated"], 3)
            self.assertEqual(ew["escalations_raised"], 3)
        finally:
            os.unlink(path)

    def test_news2_endpoint_and_ws_frame_carry_consciousness(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "news2-acvpu.json")
        )
        ward = build_ward(cfg, seed=42)
        ward.tick()
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/news2")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["not_alert"], 3)
            self.assertEqual(data["beds"][1]["consciousness"], "voice")
            self.assertEqual(
                data["beds"][1]["news2"]["components"]["consciousness"], 3
            )
            self.assertEqual(data["beds"][3]["consciousness"], "unresponsive")
            ward.partitioned = True
            status, _ = get(port, "/news2")
            self.assertEqual(status, 503)
            ward.partitioned = False
        finally:
            server.shutdown()
            server.server_close()
        ward2 = Ward(
            beds=1,
            profiles=["stable"],
            consciousness=["pain"],
            rate_hz=20.0,
            seed=42,
        )
        server, port = serve_in_thread(ward2)
        try:
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                self.assertIn("early_warning", msg)
                self.assertEqual(msg["early_warning"]["not_alert"], 1)
                self.assertEqual(
                    msg["beds"][0]["news2"]["components"]["consciousness"],
                    3,
                )
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()


class TestConsciousnessDynamics(unittest.TestCase):
    def test_dynamics_validation(self):
        # Off, defaults, and partial overrides.
        self.assertIsNone(validate_consciousness_dynamics(None))
        self.assertEqual(
            validate_consciousness_dynamics(True),
            {"deteriorate_after_s": 5.0, "recover_after_s": 10.0},
        )
        self.assertEqual(
            validate_consciousness_dynamics({"deteriorate_after_s": 3}),
            {"deteriorate_after_s": 3.0, "recover_after_s": 10.0},
        )
        self.assertEqual(
            validate_consciousness_dynamics(
                {"deteriorate_after_s": 2, "recover_after_s": 4}
            ),
            {"deteriorate_after_s": 2.0, "recover_after_s": 4.0},
        )
        for bad in (
            "fast",
            5,
            0,
            False,
            {"deteriorate_after_s": 0},
            {"deteriorate_after_s": -1},
            {"recover_after_s": "soon"},
            {"recover_after_s": True},
            {"recover_after_s": None},
            {"deteriorate_after_s": 3, "wake_up_after_s": 1},
        ):
            with self.assertRaises(ValueError, msg=repr(bad)):
                validate_consciousness_dynamics(bad)
        with self.assertRaises(ValueError):
            Monitor(0, consciousness_dynamics={"deteriorate_after_s": 0})
        with self.assertRaises(ValueError):
            Ward(
                beds=1,
                consciousness_dynamics=[{"recover_after_s": "soon"}],
            )
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "news2-acvpu-dynamics.json")
        )
        cfg["consciousness_dynamics"] = [
            {"deteriorate_after_s": -1},
            None,
            None,
            None,
        ]
        with self.assertRaises(ValueError):
            build_ward(cfg, seed=42)

    def test_recovery_steps_up_on_a_clock(self):
        # A stable patient's vitals-only risk is always low, so a
        # patient responding only to pain climbs back one level
        # every 2 s: pain at t=1, voice at t=2, confusion at t=4,
        # Alert at t=6 — and the episode closes when they get there.
        ward = Ward(
            beds=1,
            profiles=["stable"],
            consciousness=["pain"],
            consciousness_dynamics=[
                {"deteriorate_after_s": 2, "recover_after_s": 2}
            ],
            seed=42,
        )
        levels = [ward.tick()["beds"][0]["consciousness"] for _ in range(7)]
        self.assertEqual(
            levels,
            ["pain", "voice", "voice", "confusion", "confusion",
             "alert", "alert"],
        )
        detail = ward.early_warning_summary()["beds"][0]
        self.assertEqual(
            detail["consciousness_history"],
            [
                {"from": "pain", "to": "voice", "t": 2.0},
                {"from": "voice", "to": "confusion", "t": 4.0},
                {"from": "confusion", "to": "alert", "t": 6.0},
            ],
        )
        self.assertEqual(detail["consciousness_changes"], 3)
        self.assertFalse(detail["escalated"])
        self.assertEqual(detail["episodes"][0]["cleared_t"], 6.0)
        # The score follows the level: Alert again at t=6, so the
        # consciousness component is 0 and the risk is low.
        snap = ward.tick()
        self.assertEqual(
            snap["beds"][0]["news2"]["components"]["consciousness"], 0
        )
        self.assertEqual(snap["beds"][0]["news2"]["risk"], "low")

    def test_deterioration_steps_down_while_vitals_stay_bad(self):
        # A hypoxic patient's vitals-only risk sits at medium, so
        # they slide one ACVPU level worse every 2 s until there is
        # nowhere worse to go — and then stay Unresponsive.
        ward = Ward(
            beds=1,
            profiles=["hypoxic"],
            consciousness_dynamics=[
                {"deteriorate_after_s": 2, "recover_after_s": 2}
            ],
            seed=42,
        )
        for _ in range(20):
            snap = ward.tick()
        self.assertEqual(snap["beds"][0]["consciousness"], "unresponsive")
        self.assertEqual(
            snap["beds"][0]["news2"]["components"]["consciousness"], 3
        )
        self.assertEqual(snap["beds"][0]["news2"]["risk"], "high")
        detail = ward.early_warning_summary()["beds"][0]
        history = detail["consciousness_history"]
        self.assertEqual(len(history), 4)
        self.assertEqual(
            [(h["from"], h["to"]) for h in history],
            [
                ("alert", "confusion"),
                ("confusion", "voice"),
                ("voice", "pain"),
                ("pain", "unresponsive"),
            ],
        )
        self.assertEqual(
            ward.early_warning_summary()["consciousness_changes"], 4
        )
        self.assertEqual(ward.early_warning_summary()["not_alert"], 1)

    def test_dynamics_never_change_the_vitals(self):
        # Dynamics are deterministic and RNG-free: two wards with
        # the same seed emit identical vitals and alarms whether
        # dynamics are on or off — only the consciousness level and
        # the score differ.
        plain = Ward(beds=2, profiles=["stable", "hypoxic"], seed=42)
        dynamic = Ward(
            beds=2,
            profiles=["stable", "hypoxic"],
            consciousness_dynamics=[
                {"deteriorate_after_s": 2, "recover_after_s": 2},
                {"deteriorate_after_s": 2, "recover_after_s": 2},
            ],
            seed=42,
        )
        for _ in range(40):
            a = plain.tick()
            b = dynamic.tick()
            for ra, rb in zip(a["beds"], b["beds"]):
                for key in (
                    "heart_rate", "spo2", "systolic", "diastolic",
                    "temperature", "resp_rate",
                ):
                    self.assertEqual(ra[key], rb[key], key)
                self.assertEqual(ra["alarms"], rb["alarms"])
        # ...while the dynamics ward's hypoxic bed did deteriorate.
        self.assertEqual(
            b["beds"][1]["consciousness"], "unresponsive"
        )
        self.assertEqual(
            a["beds"][1]["consciousness"], "alert"
        )

    def test_dynamics_off_by_default(self):
        # No dynamics configured: a hypoxic patient stays Alert for
        # a whole run, exactly as before.
        ward = Ward(beds=1, profiles=["hypoxic"], seed=42)
        for _ in range(40):
            snap = ward.tick()
        self.assertEqual(snap["beds"][0]["consciousness"], "alert")
        self.assertEqual(
            ward.early_warning_summary()["consciousness_changes"], 0
        )
        # Dynamics configured with thresholds longer than the run
        # also never move the level.
        slow = Ward(
            beds=1,
            profiles=["hypoxic"],
            consciousness_dynamics=[
                {"deteriorate_after_s": 3600, "recover_after_s": 3600}
            ],
            seed=42,
        )
        for _ in range(40):
            snap = slow.tick()
        self.assertEqual(snap["beds"][0]["consciousness"], "alert")

    def test_admit_resets_consciousness_history(self):
        ward = Ward(
            beds=1,
            profiles=["hypoxic"],
            consciousness_dynamics=[
                {"deteriorate_after_s": 2, "recover_after_s": 2}
            ],
            seed=42,
        )
        for _ in range(20):
            ward.tick()
        self.assertEqual(
            ward.monitors[0].consciousness, "unresponsive"
        )
        self.assertEqual(len(ward.monitors[0].consciousness_history), 4)
        ward.discharge(0)
        for _ in range(31):
            ward.tick()
        ward.admit(0)
        self.assertEqual(ward.monitors[0].consciousness, "alert")
        self.assertEqual(ward.monitors[0].consciousness_history, [])
        # The dynamics config is the bed's scenario setting, so it
        # still applies to the new patient.
        for _ in range(20):
            ward.tick()
        self.assertEqual(
            ward.monitors[0].consciousness, "unresponsive"
        )

    def test_scenario_news2_acvpu_dynamics(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "news2-acvpu-dynamics.json"
            )
        )
        ward = build_ward(cfg, seed=42)
        snap = ward.tick()
        # t=1: bed 0 stable and Alert scores 0; bed 1 hypoxic and
        # Alert is already high on vitals alone; bed 2 febrile and
        # responding to voice is medium; bed 3 stable and confused
        # is medium on the consciousness red score alone.
        self.assertEqual(snap["beds"][0]["news2"]["score"], 0)
        self.assertEqual(snap["beds"][1]["news2"]["score"], 7)
        self.assertEqual(snap["beds"][1]["news2"]["risk"], "high")
        self.assertEqual(snap["beds"][2]["news2"]["score"], 6)
        self.assertEqual(snap["beds"][2]["news2"]["risk"], "medium")
        self.assertEqual(snap["beds"][3]["news2"]["score"], 3)
        self.assertEqual(snap["beds"][3]["news2"]["risk"], "medium")
        for _ in range(39):
            snap = ward.tick()
        summary = ward.early_warning_summary()
        # Bed 1 slid Alert -> confusion -> voice -> pain ->
        # unresponsive at 3 s intervals and stayed high; bed 2
        # recovered voice -> confusion -> Alert and its first
        # episode closed at 6 s; bed 3 recovered confusion -> Alert
        # at 3 s. Only bed 1 is not Alert at the end.
        self.assertEqual(summary["consciousness_changes"], 7)
        self.assertEqual(summary["not_alert"], 1)
        self.assertEqual(summary["high_risk"], 1)
        self.assertEqual(summary["medium_risk"], 1)
        self.assertEqual(summary["low_risk"], 2)
        self.assertEqual(summary["escalated"], 2)
        self.assertEqual(summary["escalations_raised"], 5)
        bed1 = summary["beds"][1]
        self.assertEqual(bed1["consciousness"], "unresponsive")
        self.assertEqual(
            [h["t"] for h in bed1["consciousness_history"]],
            [3.0, 6.0, 9.0, 12.0],
        )
        self.assertEqual(bed1["episodes"][0]["peak_score"], 9)
        self.assertIsNone(bed1["episodes"][0]["cleared_t"])
        bed2 = summary["beds"][2]
        self.assertEqual(bed2["consciousness"], "alert")
        self.assertEqual(
            [h["t"] for h in bed2["consciousness_history"]],
            [3.0, 6.0],
        )
        self.assertEqual(bed2["episodes"][0]["cleared_t"], 6.0)
        self.assertEqual(bed2["episodes"][0]["peak_score"], 6)
        bed3 = summary["beds"][3]
        self.assertEqual(bed3["consciousness"], "alert")
        self.assertEqual(
            bed3["consciousness_history"],
            [{"from": "confusion", "to": "alert", "t": 3.0}],
        )
        self.assertEqual(bed3["episodes"][0]["cleared_t"], 3.0)

    def test_recorder_summary_carries_consciousness_changes(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "news2-acvpu-dynamics.json"
            )
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(40):
                    ward.tick()
            summary = summarize(path)
            ew = summary["early_warning"]
            self.assertEqual(ew["consciousness_changes"], 7)
            self.assertEqual(ew["not_alert"], 1)
            self.assertEqual(ew["escalations_raised"], 5)
        finally:
            os.unlink(path)

    def test_news2_endpoint_and_ws_frame_carry_changing_consciousness(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "news2-acvpu-dynamics.json"
            )
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(40):
            ward.tick()
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/news2")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["consciousness_changes"], 7)
            self.assertEqual(data["not_alert"], 1)
            self.assertEqual(
                data["beds"][1]["consciousness"], "unresponsive"
            )
            self.assertEqual(
                data["beds"][1]["consciousness_changes"], 4
            )
            self.assertEqual(
                data["beds"][3]["consciousness_history"],
                [{"from": "confusion", "to": "alert", "t": 3.0}],
            )
            ward.partitioned = True
            status, _ = get(port, "/news2")
            self.assertEqual(status, 503)
            ward.partitioned = False
        finally:
            server.shutdown()
            server.server_close()
        ward2 = Ward(
            beds=1,
            profiles=["hypoxic"],
            consciousness_dynamics=[
                {"deteriorate_after_s": 0.2, "recover_after_s": 0.2}
            ],
            rate_hz=20.0,
            seed=42,
        )
        server, port = serve_in_thread(ward2)
        try:
            ws = WsClient(port)
            try:
                seen_unresponsive = False
                for _ in range(200):
                    msg = json.loads(ws.read_until_opcode(1))
                    if msg["beds"][0]["consciousness"] == "unresponsive":
                        seen_unresponsive = True
                        self.assertEqual(
                            msg["early_warning"]["consciousness_changes"],
                            4,
                        )
                        self.assertEqual(
                            msg["beds"][0]["news2"]["components"][
                                "consciousness"
                            ],
                            3,
                        )
                        break
                self.assertTrue(seen_unresponsive)
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()


class TestNEWS2History(unittest.TestCase):
    def test_monitor_records_one_entry_per_fresh_tick(self):
        ward = Ward(beds=2, profiles=["stable", "hypoxic"], seed=42)
        snaps = [ward.tick() for _ in range(5)]
        for i, m in enumerate(ward.monitors):
            self.assertEqual(len(m.news2_history), 5)
            for entry, snap in zip(m.news2_history, snaps):
                self.assertEqual(entry["t"], snap["t"])
                self.assertEqual(
                    entry["score"], snap["beds"][i]["news2"]["score"]
                )
                self.assertEqual(
                    entry["risk"], snap["beds"][i]["news2"]["risk"]
                )
                self.assertEqual(
                    entry["components"],
                    snap["beds"][i]["news2"]["components"],
                )
                self.assertEqual(entry["consciousness"], "alert")
            detail = m.news2_history_detail(ward.elapsed)
            self.assertEqual(detail["points"], 5)
            self.assertEqual(detail["current"], dict(m.news2_history[-1]))
            self.assertEqual(
                detail["peak_score"],
                max(e["score"] for e in m.news2_history),
            )

    def test_stale_tick_does_not_duplicate(self):
        m = Monitor(0, "stable", rng=random.Random(1))
        m.tick(1.0)
        self.assertEqual(len(m.news2_history), 1)
        m.stale_until = 10.0
        stale = m.tick(2.0)
        self.assertTrue(stale["stale"])
        self.assertEqual(len(m.news2_history), 1)
        self.assertEqual(m.news2_history[0]["t"], 1.0)

    def test_history_capped_at_1000(self):
        m = Monitor(0, "stable", rng=random.Random(1))
        for i in range(1, 1006):
            m.tick(float(i))
        self.assertEqual(len(m.news2_history), 1000)
        self.assertEqual(m.news2_history[0]["t"], 6.0)
        self.assertEqual(m.news2_history[-1]["t"], 1005.0)

    def test_new_admission_clears_history(self):
        ward = Ward(beds=1, profiles=["stable"], cleaning_s=1.0, seed=1)
        for _ in range(3):
            ward.tick()
        self.assertEqual(len(ward.monitors[0].news2_history), 3)
        ward.discharge(0)
        ward.tick()  # cleaning finishes at t=4
        ward.admit(0, profile="stable")
        self.assertEqual(len(ward.monitors[0].news2_history), 0)
        ward.tick()
        self.assertEqual(len(ward.monitors[0].news2_history), 1)

    def test_ward_history_summary_single_and_all_beds(self):
        ward = Ward(beds=2, profiles=["stable", "hypoxic"], seed=42)
        for _ in range(3):
            ward.tick()
        all_beds = ward.news2_history_summary()
        self.assertEqual(all_beds["t"], 3.0)
        self.assertEqual(len(all_beds["beds"]), 2)
        self.assertEqual(all_beds["beds"][0]["points"], 3)
        one = ward.news2_history_summary(1)
        self.assertEqual(one["bed"], 1)
        self.assertEqual(one["points"], 3)
        self.assertEqual(one["peak_risk"], "medium")
        self.assertEqual(
            one["current"]["score"],
            ward.monitors[1].last_reading["news2"]["score"],
        )
        with self.assertRaises(ValueError):
            ward.news2_history_summary(99)

    def test_history_endpoint(self):
        ward = Ward(beds=2, profiles=["stable", "hypoxic"], seed=42)
        for _ in range(3):
            ward.tick()
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/news2/history")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(len(data["beds"]), 2)
            self.assertEqual(data["beds"][0]["points"], 3)
            status, body = get(port, "/news2/history?bed=1")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["bed"], 1)
            self.assertEqual(data["points"], 3)
            self.assertEqual(data["peak_risk"], "medium")
            status, _ = get(port, "/news2/history?bed=99")
            self.assertEqual(status, 404)
            status, _ = get(port, "/news2/history?bed=x")
            self.assertEqual(status, 400)
            ward.partitioned = True
            status, _ = get(port, "/news2/history")
            self.assertEqual(status, 503)
            status, _ = get(port, "/news2/history?bed=0")
            self.assertEqual(status, 503)
            ward.partitioned = False
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_news2_history(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "news2-history.json")
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(40):
            ward.tick()
        history = ward.news2_history_summary()
        bed0, bed1, bed2 = history["beds"]
        # Stable bed: low throughout, never above 1.
        self.assertEqual(bed0["points"], 40)
        self.assertEqual(bed0["peak_score"], 1)
        self.assertEqual(bed0["peak_risk"], "low")
        # Hypoxic bed: medium on a red SpO2 score, drifting high.
        self.assertEqual(bed1["points"], 40)
        self.assertEqual(bed1["peak_score"], 7)
        self.assertEqual(bed1["peak_risk"], "high")
        # Febrile bed: medium before the storm, 11 under it, low
        # again by the end — the history shows the whole arc.
        self.assertEqual(bed2["points"], 40)
        self.assertEqual(bed2["history"][0]["score"], 5)
        self.assertEqual(bed2["history"][0]["risk"], "medium")
        self.assertEqual(bed2["peak_score"], 11)
        self.assertEqual(bed2["peak_risk"], "high")
        self.assertEqual(bed2["history"][-1]["risk"], "low")

    def test_recorder_summary_carries_news2_history(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "news2-history.json")
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(40):
                    ward.tick()
            summary = summarize(path)
            hist = summary["news2_history"]
            self.assertEqual(hist[0]["ticks"], 40)
            self.assertEqual(hist[0]["peak_score"], 1)
            self.assertEqual(hist[0]["ticks_low"], 40)
            self.assertEqual(hist[1]["peak_score"], 7)
            self.assertEqual(hist[1]["peak_risk"], "high")
            self.assertEqual(hist[1]["ticks_high"], 6)
            self.assertEqual(hist[2]["peak_score"], 11)
            self.assertEqual(hist[2]["peak_risk"], "high")
            self.assertEqual(hist[2]["ticks_high"], 10)
            self.assertEqual(hist[2]["ticks_low"], 17)
            self.assertEqual(hist[2]["first_t"], 1.0)
            self.assertEqual(hist[2]["last_t"], 40.0)
        finally:
            os.unlink(path)


class TestNEWS2Trend(unittest.TestCase):
    def _entries(self, scores, t0=1.0):
        return [
            {"t": t0 + i, "score": s} for i, s in enumerate(scores)
        ]

    def test_trend_for_jump_rule(self):
        # A rise of 2 inside the window is a jump, measured from
        # the earliest entry in the window.
        trend = trend_for(self._entries([3, 3, 5]), window_s=60.0, delta=2)
        self.assertTrue(trend["rising"])
        self.assertEqual(trend["rule"], "jump")
        self.assertEqual(trend["start_t"], 1.0)
        self.assertEqual(trend["start_score"], 3)
        self.assertEqual(trend["current_score"], 5)
        self.assertEqual(trend["delta"], 2)
        self.assertEqual(trend["window_s"], 60.0)
        # A rise of 1 is not a jump.
        trend = trend_for(self._entries([3, 3, 4]), window_s=60.0, delta=2)
        self.assertFalse(trend["rising"])
        self.assertIsNone(trend["rule"])
        self.assertEqual(trend["delta"], 1)

    def test_trend_for_creep_rule(self):
        # A slow climb — a point every couple of ticks, never
        # jumping — is a creep, when the window is too short for
        # the jump rule to see it.
        trend = trend_for(
            self._entries([3, 3, 4, 4, 5]),
            window_s=2.0,
            delta=5,
            trend_ticks=5,
            min_rise=2,
        )
        self.assertTrue(trend["rising"])
        self.assertEqual(trend["rule"], "creep")
        self.assertEqual(trend["start_t"], 1.0)
        self.assertEqual(trend["start_score"], 3)
        self.assertEqual(trend["delta"], 2)
        # A one-point wobble does not count as a trend.
        trend = trend_for(
            self._entries([0, 1, 0, 1, 0]),
            window_s=2.0,
            delta=5,
            trend_ticks=5,
            min_rise=2,
        )
        self.assertFalse(trend["rising"])
        # More falls than rises is not a creep either.
        trend = trend_for(
            self._entries([5, 4, 5, 4, 3]),
            window_s=2.0,
            delta=5,
            trend_ticks=5,
            min_rise=2,
        )
        self.assertFalse(trend["rising"])

    def test_trend_for_flat_falling_and_empty(self):
        flat = trend_for(self._entries([4, 4, 4, 4]))
        self.assertFalse(flat["rising"])
        self.assertEqual(flat["delta"], 0)
        falling = trend_for(self._entries([5, 4, 3]))
        self.assertFalse(falling["rising"])
        self.assertEqual(falling["delta"], -2)
        empty = trend_for([])
        self.assertFalse(empty["rising"])
        self.assertIsNone(empty["rule"])
        self.assertIsNone(empty["start_t"])
        self.assertIsNone(empty["start_score"])
        self.assertIsNone(empty["current_score"])

    def test_validate_news2_trend(self):
        defaults = validate_news2_trend(None)
        self.assertEqual(defaults["window_s"], 60.0)
        self.assertEqual(defaults["delta"], 2)
        self.assertEqual(defaults["trend_ticks"], 10)
        self.assertEqual(defaults["min_rise"], 2)
        custom = validate_news2_trend({"window_s": 10, "delta": 3})
        self.assertEqual(custom["window_s"], 10.0)
        self.assertEqual(custom["delta"], 3)
        self.assertEqual(custom["trend_ticks"], 10)
        with self.assertRaises(ValueError):
            validate_news2_trend({"window_s": 0})
        with self.assertRaises(ValueError):
            validate_news2_trend({"window_s": "fast"})
        with self.assertRaises(ValueError):
            validate_news2_trend({"delta": 0})
        with self.assertRaises(ValueError):
            validate_news2_trend({"delta": 1.5})
        with self.assertRaises(ValueError):
            validate_news2_trend({"trend_ticks": 1})
        with self.assertRaises(ValueError):
            validate_news2_trend({"min_rise": 0})
        with self.assertRaises(ValueError):
            validate_news2_trend({"window": 10})
        with self.assertRaises(ValueError):
            validate_news2_trend("fast")

    def test_monitor_opens_and_closes_trend_alert(self):
        # Febrile bed under an alarm storm: the score jumps 7 to
        # 11, so a trend alert opens on the jump rule, and it
        # closes when the storm ends and the score falls back.
        ward = Ward(
            beds=1,
            profiles=["febrile"],
            chaos=[ChaosEvent("alarm_storm", at=1, duration=10, bed=0)],
            seed=3,
        )
        ward.tick()
        m = ward.monitors[0]
        self.assertIsNone(m._trend_alert)
        ward.tick()
        self.assertIsNotNone(m._trend_alert)
        alert = m._trend_alert
        self.assertEqual(alert["raised_t"], 2.0)
        self.assertEqual(alert["start_score"], 7)
        self.assertEqual(alert["rule"], "jump")
        for _ in range(8):
            ward.tick()
        self.assertEqual(m._trend_alert["peak_score"], 11)
        self.assertEqual(m._trend_alert["peak_delta"], 4)
        self.assertEqual(m.trend_alerts_raised, 1)
        # The storm ends at t=11; the score falls and the alert
        # closes in the same tick.
        ward.tick()
        self.assertIsNone(m._trend_alert)
        self.assertEqual(len(m.trend_alert_history), 1)
        closed = m.trend_alert_history[0]
        self.assertEqual(closed["cleared_t"], 11.0)
        self.assertEqual(closed["peak_score"], 11)

    def test_discharge_closes_open_trend_alert(self):
        ward = Ward(
            beds=1,
            profiles=["hypoxic"],
            seed=3,
            news2_trend={"window_s": 10.0, "delta": 2},
        )
        for _ in range(40):
            ward.tick()
        m = ward.monitors[0]
        self.assertIsNotNone(m._trend_alert)
        raised = m.trend_alerts_raised
        ward.discharge(0)
        self.assertIsNone(m._trend_alert)
        self.assertEqual(m.trend_alerts_raised, raised)
        self.assertEqual(
            m.trend_alert_history[-1]["cleared_t"], 40.0
        )

    def test_trend_in_history_detail_and_early_warning(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "febrile"],
            chaos=[ChaosEvent("alarm_storm", at=1, duration=10, bed=1)],
            seed=3,
            news2_trend={"window_s": 10.0, "delta": 2},
        )
        for _ in range(5):
            ward.tick()
        detail = ward.monitors[1].news2_history_detail(ward.elapsed)
        self.assertTrue(detail["trend"]["rising"])
        self.assertEqual(detail["trend"]["rule"], "jump")
        self.assertTrue(detail["trend_alert_active"])
        self.assertEqual(detail["trend_alerts_raised"], 1)
        self.assertEqual(len(detail["trend_alerts"]), 1)
        # The stable bed is not rising.
        stable = ward.monitors[0].news2_history_detail(ward.elapsed)
        self.assertFalse(stable["trend"]["rising"])
        self.assertEqual(stable["trend_alerts_raised"], 0)
        # The early-warning summary carries the ward totals, and
        # the snapshot carries them too.
        ew = ward.early_warning_summary()
        self.assertEqual(ew["trend_alerts"], 1)
        self.assertEqual(ew["trend_alerts_raised"], 1)
        self.assertEqual(
            ward.snapshot()["early_warning"]["trend_alerts"], 1
        )
        news2 = ward.monitors[1].news2_detail(ward.elapsed)
        self.assertTrue(news2["trend"]["rising"])
        self.assertTrue(news2["trend_alert_active"])

    def test_trend_does_not_touch_the_alarm_list(self):
        # Like the score itself, a trend alert is not a vital-sign
        # alarm: the alarm list is only what alarms_for raises.
        known = {
            "tachycardia", "bradycardia", "low_spo2", "hypertension",
            "hypotension", "fever", "hypothermia", "tachypnea",
            "missed_dose",
        }
        ward = Ward(
            beds=1,
            profiles=["febrile"],
            chaos=[ChaosEvent("alarm_storm", at=1, duration=10, bed=0)],
            seed=3,
        )
        for _ in range(40):
            snap = ward.tick()
            self.assertTrue(set(snap["beds"][0]["alarms"]) <= known)
        self.assertEqual(ward.monitors[0].trend_alerts_raised, 1)

    def test_history_endpoint_carries_trend(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "febrile"],
            chaos=[ChaosEvent("alarm_storm", at=1, duration=10, bed=1)],
            seed=3,
            news2_trend={"window_s": 10.0, "delta": 2},
        )
        for _ in range(5):
            ward.tick()
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/news2/history?bed=1")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertTrue(data["trend"]["rising"])
            self.assertEqual(data["trend"]["rule"], "jump")
            self.assertEqual(data["trend_alerts_raised"], 1)
            self.assertEqual(data["trend_alerts"][0]["peak_score"], 11)
            # The whole-ward form carries the trend per bed too.
            status, body = get(port, "/news2/history")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertFalse(data["beds"][0]["trend"]["rising"])
            self.assertTrue(data["beds"][1]["trend"]["rising"])
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_news2_trend(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "news2-trend.json")
        )
        self.assertEqual(cfg["news2_trend"]["window_s"], 10.0)
        self.assertEqual(cfg["news2_trend"]["delta"], 2)
        ward = build_ward(cfg, seed=42)
        for _ in range(40):
            snap = ward.tick()
        history = ward.news2_history_summary()
        bed0, bed1, bed2 = history["beds"]
        # Stable bed: never rises two points, no alert.
        self.assertEqual(bed0["trend_alerts_raised"], 0)
        self.assertFalse(bed0["trend_alert_active"])
        # Hypoxic bed: drifts up twice — a creep alert at 12-18,
        # then a jump alert from 35 that is still open at the end.
        self.assertEqual(bed1["trend_alerts_raised"], 2)
        self.assertTrue(bed1["trend_alert_active"])
        self.assertEqual(bed1["trend"]["rule"], "jump")
        self.assertEqual(bed1["trend"]["delta"], 2)
        first = bed1["trend_alerts"][0]
        self.assertEqual(first["raised_t"], 12.0)
        self.assertEqual(first["cleared_t"], 18.0)
        self.assertEqual(first["rule"], "creep")
        # Febrile bed: one jump alert under the storm, 5 to 11,
        # clearing at 15 when the storm ends.
        self.assertEqual(bed2["trend_alerts_raised"], 1)
        self.assertFalse(bed2["trend_alert_active"])
        alert = bed2["trend_alerts"][0]
        self.assertEqual(alert["raised_t"], 5.0)
        self.assertEqual(alert["cleared_t"], 15.0)
        self.assertEqual(alert["start_t"], 1.0)
        self.assertEqual(alert["start_score"], 5)
        self.assertEqual(alert["peak_score"], 11)
        self.assertEqual(alert["peak_delta"], 6)
        self.assertEqual(alert["rule"], "jump")
        # Ward totals: one alert still open, three raised.
        self.assertEqual(snap["early_warning"]["trend_alerts"], 1)
        self.assertEqual(snap["early_warning"]["trend_alerts_raised"], 3)

    def test_escalation_response_recorded(self):
        ward = Ward(beds=1, profiles=["hypoxic"], seed=3)
        for _ in range(40):
            ward.tick()
        m = ward.monitors[0]
        self.assertIsNotNone(m._escalation)
        ep = m._escalation
        # Escalated at t=1 on a red SpO2 score; with an adequate
        # roster the ward team is due 30 s later and lands then.
        self.assertEqual(ep["raised_t"], 1.0)
        self.assertEqual(
            ep["response"],
            "urgent review by ward team (hourly monitoring)",
        )
        self.assertEqual(ep["response_due_t"], 31.0)
        self.assertEqual(ep["responded_t"], 31.0)
        self.assertEqual(ep["time_to_respond_s"], 30.0)

    def test_escalation_cleared_before_response_is_unresponded(self):
        # A storm pushes the febrile patient high, then the episode
        # clears at t=14 — long before the response due at t=31 —
        # so it keeps nulls: it cleared before anyone responded.
        ward = Ward(
            beds=1,
            profiles=["febrile"],
            chaos=[ChaosEvent("alarm_storm", at=1, duration=10, bed=0)],
            seed=3,
        )
        for _ in range(40):
            ward.tick()
        first = ward.monitors[0].escalation_history[0]
        self.assertEqual(first["raised_t"], 1.0)
        self.assertEqual(first["cleared_t"], 14.0)
        self.assertEqual(first["response_due_t"], 31.0)
        self.assertIsNone(first["responded_t"])
        self.assertIsNone(first["time_to_respond_s"])

    def test_thin_roster_slows_response(self):
        # No nurse on nights: the load factor is 4.0, so the
        # response is due 120 s after the escalation raises — still
        # pending at 40 ticks, landed at 121.
        ward = Ward(
            beds=1,
            profiles=["hypoxic"],
            seed=3,
            staffing={
                "start_hour": 20,
                "night": {"nurse": 0, "doctor": 1, "tech": 0},
            },
        )
        for _ in range(40):
            ward.tick()
        summary = ward.early_warning_summary()
        self.assertEqual(summary["responses"]["pending"], 1)
        self.assertEqual(summary["responses"]["responded"], 0)
        self.assertIsNone(
            summary["responses"]["mean_time_to_respond_s"]
        )
        self.assertIsNone(summary["responses"]["max_time_to_respond_s"])
        for _ in range(90):
            ward.tick()
        summary = ward.early_warning_summary()
        self.assertEqual(summary["responses"]["responded"], 1)
        self.assertEqual(summary["responses"]["pending"], 0)
        self.assertEqual(
            summary["responses"]["mean_time_to_respond_s"], 120.0
        )
        self.assertEqual(
            summary["responses"]["max_time_to_respond_s"], 120.0
        )
        ep = ward.monitors[0].news2_detail(ward.elapsed)["episodes"][0]
        self.assertEqual(ep["responded_t"], 121.0)
        self.assertEqual(ep["time_to_respond_s"], 120.0)

    def test_discharge_before_response_is_unresponded(self):
        ward = Ward(beds=1, profiles=["hypoxic"], seed=3)
        for _ in range(5):
            ward.tick()
        ward.discharge(0)
        ep = ward.monitors[0].escalation_history[0]
        self.assertEqual(ep["cleared_t"], 5.0)
        self.assertIsNone(ep["responded_t"])
        self.assertIsNone(ep["time_to_respond_s"])
        self.assertEqual(
            ward.early_warning_summary()["responses"]["unresponded"], 1
        )

    def test_scenario_news2_response(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "news2-response.json")
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(40):
            snap = ward.tick()
        summary = ward.early_warning_summary()
        bed1, bed3 = summary["beds"][1], summary["beds"][3]
        # Hypoxic bed: escalated from t=1, ward team due at 31 —
        # it went high on its own, so the response recorded is the
        # critical care team called for at the risk it raised at.
        ep1 = bed1["episodes"][0]
        self.assertEqual(ep1["raised_t"], 1.0)
        self.assertEqual(ep1["response_due_t"], 31.0)
        self.assertEqual(ep1["responded_t"], 31.0)
        self.assertEqual(ep1["time_to_respond_s"], 30.0)
        # Febrile bed: a medium episode at 5-9 s clears before its
        # response is due at 35 s, so it stays unresponded; the high
        # episode under the storm is due at 40 s, the very tick the
        # risk returns to low — and the response still lands, the
        # team was already on its way.
        first, second = bed3["episodes"]
        self.assertEqual(first["raised_t"], 5.0)
        self.assertEqual(first["cleared_t"], 9.0)
        self.assertIsNone(first["responded_t"])
        self.assertIsNone(first["time_to_respond_s"])
        self.assertEqual(second["raised_t"], 10.0)
        self.assertEqual(second["responded_t"], 40.0)
        self.assertEqual(second["cleared_t"], 40.0)
        self.assertEqual(second["time_to_respond_s"], 30.0)
        # Ward totals, in the snapshot as well as the summary.
        self.assertEqual(summary["responses"]["responded"], 2)
        self.assertEqual(summary["responses"]["unresponded"], 1)
        self.assertEqual(summary["responses"]["pending"], 0)
        self.assertEqual(
            summary["responses"]["mean_time_to_respond_s"], 30.0
        )
        self.assertEqual(
            summary["responses"]["max_time_to_respond_s"], 30.0
        )
        self.assertEqual(
            snap["early_warning"]["responses"]["responded"], 2
        )

    def test_recorder_summary_carries_trend_alerts(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "news2-trend.json")
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(40):
                    ward.tick()
            summary = summarize(path)
            ew = summary["early_warning"]
            self.assertEqual(ew["trend_alerts"], 1)
            self.assertEqual(ew["trend_alerts_raised"], 3)
            self.assertEqual(ew["escalations_raised"], 2)
        finally:
            os.unlink(path)

    def test_recorder_summary_carries_response_timing(self):
        cfg = load_scenario(
            os.path.join(HERE, "..", "scenarios", "news2-response.json")
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(40):
                    ward.tick()
            summary = summarize(path)
            responses = summary["early_warning"]["responses"]
            self.assertEqual(responses["responded"], 2)
            self.assertEqual(responses["unresponded"], 1)
            self.assertEqual(responses["pending"], 0)
            self.assertEqual(
                responses["mean_time_to_respond_s"], 30.0
            )
            self.assertEqual(
                responses["max_time_to_respond_s"], 30.0
            )
        finally:
            os.unlink(path)


class TestTrendAlertHooks(unittest.TestCase):
    def _storm_ward(self, hooks=None):
        # Febrile bed under an alarm storm: the score jumps 7 to
        # 11, so a trend alert opens on the jump rule at t=2.
        return Ward(
            beds=1,
            profiles=["febrile"],
            chaos=[ChaosEvent("alarm_storm", at=1, duration=10, bed=0)],
            seed=3,
            trend_alert_hooks=hooks,
        )

    def test_validate_trend_alert_hooks(self):
        hooks = validate_trend_alert_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertIsNone(hooks.webhook_url)
        self.assertIsNone(hooks.callback)
        self.assertEqual(hooks.timeout_s, 5.0)
        custom = validate_trend_alert_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(
            custom.webhook_url, "https://example.invalid/hooks"
        )
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_trend_alert_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        same = TrendAlertHooks(webhook_url="http://127.0.0.1:9/hooks")
        self.assertIs(validate_trend_alert_hooks(same), same)
        with self.assertRaises(ValueError):
            validate_trend_alert_hooks({"webhook_url": "ftp://x/hooks"})
        with self.assertRaises(ValueError):
            validate_trend_alert_hooks({"webhook_url": 42})
        with self.assertRaises(ValueError):
            validate_trend_alert_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_trend_alert_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_trend_alert_hooks({"timeout_s": "fast"})
        with self.assertRaises(ValueError):
            validate_trend_alert_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_trend_alert_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the alert still fires, and it
        # records that no hook was invoked.
        ward = self._storm_ward()
        self.assertFalse(ward.trend_alert_hooks.configured)
        ward.tick()
        ward.tick()
        m = ward.monitors[0]
        self.assertIsNotNone(m._trend_alert)
        alert = m._trend_alert
        self.assertFalse(alert["hook_invoked"])
        self.assertEqual(alert["hook_errors"], [])
        summary = ward.early_warning_summary()["trend_alert_hooks"]
        self.assertEqual(
            summary, {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0}
        )
        self.assertEqual(
            ward.snapshot()["early_warning"]["trend_alert_hooks"],
            summary,
        )

    def test_callback_hook_invoked_on_trend_alert(self):
        seen = []
        ward = self._storm_ward({"callback": seen.append})
        self.assertTrue(ward.trend_alert_hooks.configured)
        ward.tick()
        self.assertEqual(seen, [])
        ward.tick()
        self.assertEqual(len(seen), 1)
        payload = seen[0]
        self.assertEqual(payload["event"], "trend_alert")
        self.assertEqual(payload["bed"], 0)
        self.assertEqual(payload["rule"], "jump")
        self.assertEqual(payload["raised_t"], 2.0)
        self.assertEqual(payload["start_score"], 7)
        self.assertEqual(payload["peak_score"], 10)
        # The alert itself records the invocation.
        alert = ward.monitors[0]._trend_alert
        self.assertTrue(alert["hook_invoked"])
        self.assertEqual(alert["hook_errors"], [])
        # One invocation, no failure, in the ward totals.
        summary = ward.early_warning_summary()["trend_alert_hooks"]
        self.assertEqual(
            summary, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
        )
        # The alert fires once: later ticks while it stays open do
        # not invoke the hook again.
        for _ in range(5):
            ward.tick()
        self.assertEqual(len(seen), 1)
        self.assertEqual(
            ward.trend_alert_hooks.summary()["invoked"], 1
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._storm_ward({"callback": boom})
        ward.tick()
        snap = ward.tick()
        # The tick still completes and the alert still fires.
        self.assertIsNotNone(ward.monitors[0]._trend_alert)
        self.assertTrue(snap["beds"][0]["online"])
        alert = ward.monitors[0]._trend_alert
        self.assertTrue(alert["hook_invoked"])
        self.assertEqual(alert["hook_errors"], ["pager is down"])
        summary = ward.early_warning_summary()["trend_alert_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_hook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._storm_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            ward.tick()
            ward.tick()
            self.assertTrue(ward.trend_alert_hooks.wait(timeout=5))
            self.assertEqual(len(received), 1)
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            payload = json.loads(body)
            self.assertEqual(payload["event"], "trend_alert")
            self.assertEqual(payload["bed"], 0)
            self.assertEqual(payload["rule"], "jump")
            self.assertEqual(payload["raised_t"], 2.0)
            self.assertEqual(payload["start_score"], 7)
            self.assertEqual(payload["peak_score"], 10)
            alert = ward.monitors[0]._trend_alert
            self.assertTrue(alert["hook_invoked"])
            self.assertEqual(alert["hook_errors"], [])
            summary = ward.early_warning_summary()["trend_alert_hooks"]
            self.assertEqual(
                summary, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_webhook_failure_is_not_fatal(self):
        # A port with nothing listening: the POST fails, the ward
        # keeps ticking, and the failure is counted, not raised.
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        ward = self._storm_ward(
            {
                "webhook_url": "http://127.0.0.1:%d/hooks" % port,
                "timeout_s": 2,
            }
        )
        ward.tick()
        snap = ward.tick()
        self.assertIsNotNone(ward.monitors[0]._trend_alert)
        self.assertTrue(snap["beds"][0]["online"])
        # The hook was invoked (dispatched), even though the
        # delivery failed.
        alert = ward.monitors[0]._trend_alert
        self.assertTrue(alert["hook_invoked"])
        self.assertTrue(ward.trend_alert_hooks.wait(timeout=5))
        summary = ward.early_warning_summary()["trend_alert_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_does_not_block_the_tick(self):
        # A webhook endpoint that takes 10 s to answer: the tick
        # must still return at once, because the POST runs in a
        # daemon thread — the delivery is still in flight when
        # the tick returns.
        received = []

        class SlowHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                import time

                length = int(self.headers.get("Content-Length", 0))
                received.append(self.rfile.read(length))
                time.sleep(10)
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), SlowHandler)
        thread = threading.Thread(
            target=server.serve_forever, daemon=True
        )
        thread.start()
        try:
            hooks = TrendAlertHooks(
                webhook_url="http://127.0.0.1:%d/hooks"
                % server.server_address[1],
                timeout_s=30,
            )
            ward = self._storm_ward(hooks)
            import time

            start = time.monotonic()
            ward.tick()
            ward.tick()
            elapsed = time.monotonic() - start
            self.assertLess(elapsed, 5.0)
            # The POST was dispatched (it may take a moment to
            # reach the server under load); the server still takes
            # 10 s to answer, so the delivery is in flight.
            deadline = time.monotonic() + 5
            while len(received) < 1 and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertEqual(len(received), 1)
            self.assertFalse(hooks.wait(timeout=2))
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_news2_trend_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "news2-trend-hooks.json"
            )
        )
        self.assertTrue(cfg["trend_alert_hooks"].configured)
        server, port, received = capture_server()
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["trend_alert_hooks"] = validate_trend_alert_hooks(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            ward = build_ward(cfg, seed=42)
            for _ in range(40):
                snap = ward.tick()
            self.assertTrue(ward.trend_alert_hooks.wait(timeout=5))
            # Three trend alerts over the run, one POST each.
            self.assertEqual(len(received), 3)
            beds = sorted(json.loads(body)["bed"] for _, _, body in received)
            self.assertEqual(beds, [1, 1, 2])
            # Every alert records that its hook was invoked.
            history = ward.news2_history_summary()
            for bed in history["beds"]:
                for alert in bed["trend_alerts"]:
                    self.assertTrue(alert["hook_invoked"])
            # The totals are read from a fresh summary after the
            # wait: the snapshot from the last tick was taken
            # before the last delivery settled.
            self.assertEqual(
                ward.early_warning_summary()["trend_alert_hooks"],
                {"configured": True, "invoked": 3, "failed": 0, "retries": 0, "delivered": 3},
            )
            self.assertEqual(
                snap["early_warning"]["trend_alerts_raised"], 3
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_recorder_summary_carries_hook_totals(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "news2-trend-hooks.json"
            )
        )
        seen = []
        cfg["trend_alert_hooks"] = validate_trend_alert_hooks(
            {"callback": seen.append}
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(40):
                    ward.tick()
            self.assertEqual(len(seen), 3)
            summary = summarize(path)
            hooks = summary["early_warning"]["trend_alert_hooks"]
            self.assertEqual(
                hooks, {"configured": True, "invoked": 3, "failed": 0, "retries": 0, "delivered": 3}
            )
        finally:
            os.unlink(path)


class TestEscalationHooks(unittest.TestCase):
    def _storm_ward(self, hooks=None):
        # Febrile bed under an alarm storm: the score is 7 at the
        # first tick, so a deterioration episode opens at t=1.
        return Ward(
            beds=1,
            profiles=["febrile"],
            chaos=[ChaosEvent("alarm_storm", at=1, duration=10, bed=0)],
            seed=3,
            escalation_hooks=hooks,
        )

    def test_validate_escalation_hooks(self):
        hooks = validate_escalation_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "escalation")
        custom = validate_escalation_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "escalation")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_escalation_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_escalation_hooks({"webhook_url": "ftp://x/hooks"})
        with self.assertRaises(ValueError):
            validate_escalation_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_escalation_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_escalation_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_escalation_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the episode still opens, and it
        # records that no hook was invoked.
        ward = self._storm_ward()
        self.assertFalse(ward.escalation_hooks.configured)
        ward.tick()
        m = ward.monitors[0]
        self.assertIsNotNone(m._escalation)
        episode = m._escalation
        self.assertFalse(episode["hook_invoked"])
        self.assertEqual(episode["hook_errors"], [])
        summary = ward.early_warning_summary()["escalation_hooks"]
        self.assertEqual(
            summary, {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0}
        )
        self.assertEqual(
            ward.snapshot()["early_warning"]["escalation_hooks"],
            summary,
        )

    def test_callback_hook_invoked_on_escalation(self):
        seen = []
        ward = self._storm_ward({"callback": seen.append})
        self.assertTrue(ward.escalation_hooks.configured)
        ward.tick()
        self.assertEqual(len(seen), 1)
        payload = seen[0]
        self.assertEqual(payload["event"], "escalation")
        self.assertEqual(payload["bed"], 0)
        self.assertEqual(payload["raised_t"], 1.0)
        self.assertEqual(payload["peak_score"], 7)
        self.assertEqual(payload["peak_risk"], "high")
        self.assertEqual(
            payload["response"],
            "urgent review by critical care team (continuous monitoring)",
        )
        # The episode itself records the invocation.
        episode = ward.monitors[0]._escalation
        self.assertTrue(episode["hook_invoked"])
        self.assertEqual(episode["hook_errors"], [])
        # One invocation, no failure, in the ward totals.
        summary = ward.early_warning_summary()["escalation_hooks"]
        self.assertEqual(
            summary, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
        )
        # The hook fires once, when the episode opens: later ticks
        # while it stays open do not invoke it again.
        for _ in range(5):
            ward.tick()
        self.assertEqual(len(seen), 1)
        self.assertEqual(
            ward.escalation_hooks.summary()["invoked"], 1
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._storm_ward({"callback": boom})
        snap = ward.tick()
        # The tick still completes and the episode still opens.
        self.assertIsNotNone(ward.monitors[0]._escalation)
        self.assertTrue(snap["beds"][0]["online"])
        episode = ward.monitors[0]._escalation
        self.assertTrue(episode["hook_invoked"])
        self.assertEqual(episode["hook_errors"], ["pager is down"])
        summary = ward.early_warning_summary()["escalation_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_hook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._storm_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            ward.tick()
            self.assertTrue(ward.escalation_hooks.wait(timeout=5))
            self.assertEqual(len(received), 1)
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            payload = json.loads(body)
            self.assertEqual(payload["event"], "escalation")
            self.assertEqual(payload["bed"], 0)
            self.assertEqual(payload["raised_t"], 1.0)
            self.assertEqual(payload["peak_score"], 7)
            self.assertEqual(payload["peak_risk"], "high")
            episode = ward.monitors[0]._escalation
            self.assertTrue(episode["hook_invoked"])
            self.assertEqual(episode["hook_errors"], [])
            summary = ward.early_warning_summary()["escalation_hooks"]
            self.assertEqual(
                summary, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_webhook_failure_is_not_fatal(self):
        # A port with nothing listening: the POST fails, the ward
        # keeps ticking, and the failure is counted, not raised.
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        ward = self._storm_ward(
            {
                "webhook_url": "http://127.0.0.1:%d/hooks" % port,
                "timeout_s": 2,
            }
        )
        snap = ward.tick()
        self.assertIsNotNone(ward.monitors[0]._escalation)
        self.assertTrue(snap["beds"][0]["online"])
        # The hook was invoked (dispatched), even though the
        # delivery failed.
        episode = ward.monitors[0]._escalation
        self.assertTrue(episode["hook_invoked"])
        self.assertTrue(ward.escalation_hooks.wait(timeout=5))
        summary = ward.early_warning_summary()["escalation_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_scenario_news2_escalation_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "news2-escalation-hooks.json"
            )
        )
        self.assertTrue(cfg["escalation_hooks"].configured)
        server, port, received = capture_server()
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["escalation_hooks"] = validate_escalation_hooks(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            ward = build_ward(cfg, seed=42)
            for _ in range(40):
                snap = ward.tick()
            self.assertTrue(ward.escalation_hooks.wait(timeout=5))
            # Two escalations over the run, one POST each.
            self.assertEqual(len(received), 2)
            beds = sorted(json.loads(body)["bed"] for _, _, body in received)
            self.assertEqual(beds, [1, 2])
            # Every episode records that its hook was invoked.
            for bed in snap["early_warning"]["beds"]:
                for episode in bed["episodes"]:
                    self.assertTrue(episode["hook_invoked"])
            # The totals are read from a fresh summary after the
            # wait: the snapshot from the last tick was taken
            # before the last delivery settled.
            self.assertEqual(
                ward.early_warning_summary()["escalation_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            self.assertEqual(
                snap["early_warning"]["escalations_raised"], 2
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_recorder_summary_carries_hook_totals(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "news2-escalation-hooks.json"
            )
        )
        seen = []
        cfg["escalation_hooks"] = validate_escalation_hooks(
            {"callback": seen.append}
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(40):
                    ward.tick()
            self.assertEqual(len(seen), 2)
            summary = summarize(path)
            hooks = summary["early_warning"]["escalation_hooks"]
            self.assertEqual(
                hooks, {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2}
            )
        finally:
            os.unlink(path)


class TestHookRetries(unittest.TestCase):
    def _storm_ward(self, hooks=None):
        # Febrile bed under an alarm storm: the score jumps 7 to
        # 11, so a trend alert opens on the jump rule at t=2.
        return Ward(
            beds=1,
            profiles=["febrile"],
            chaos=[ChaosEvent("alarm_storm", at=1, duration=10, bed=0)],
            seed=3,
            trend_alert_hooks=hooks,
        )

    def _escalation_ward(self, hooks=None):
        # Febrile bed under an alarm storm: the score is 7 at the
        # first tick, so a deterioration episode opens at t=1.
        return Ward(
            beds=1,
            profiles=["febrile"],
            chaos=[ChaosEvent("alarm_storm", at=1, duration=10, bed=0)],
            seed=3,
            escalation_hooks=hooks,
        )

    def _flaky_server(self, fail_first=2, status=500):
        """A stub server that fails the first ``fail_first``
        attempts for each distinct payload with ``status``, then
        answers 200. Returns ``(server, port, received)``:
        ``received`` is a list of ``(path, content_type,
        body_bytes)`` in arrival order. The caller shuts the
        server down."""
        received = []
        attempts = {}

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(length)
                received.append(
                    (self.path, self.headers.get("Content-Type"), body)
                )
                seen = attempts.get(body, 0)
                attempts[body] = seen + 1
                code = status if seen < fail_first else 200
                self.send_response(code)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(
            target=server.serve_forever, daemon=True
        )
        thread.start()
        return server, server.server_address[1], received

    def test_validate_retry_config(self):
        hooks = validate_trend_alert_hooks(None)
        self.assertEqual(hooks.max_retries, 2)
        self.assertEqual(hooks.retry_backoff_s, 1.0)
        custom = validate_trend_alert_hooks(
            {
                "webhook_url": "https://example.invalid/hooks",
                "max_retries": 0,
                "retry_backoff_s": 0.25,
            }
        )
        self.assertEqual(custom.max_retries, 0)
        self.assertEqual(custom.retry_backoff_s, 0.25)
        # max_retries 0 means one attempt, no retries — still valid.
        same = TrendAlertHooks(max_retries=5, retry_backoff_s=2)
        self.assertIs(validate_trend_alert_hooks(same), same)
        with self.assertRaises(ValueError):
            validate_trend_alert_hooks({"max_retries": -1})
        with self.assertRaises(ValueError):
            validate_trend_alert_hooks({"max_retries": 1.5})
        with self.assertRaises(ValueError):
            validate_trend_alert_hooks({"max_retries": True})
        with self.assertRaises(ValueError):
            validate_trend_alert_hooks({"max_retries": "2"})
        with self.assertRaises(ValueError):
            validate_trend_alert_hooks({"retry_backoff_s": 0})
        with self.assertRaises(ValueError):
            validate_trend_alert_hooks({"retry_backoff_s": -1})
        with self.assertRaises(ValueError):
            validate_trend_alert_hooks({"retry_backoff_s": "fast"})
        with self.assertRaises(ValueError):
            validate_trend_alert_hooks({"retry_backoff_s": True})
        with self.assertRaises(ValueError):
            validate_escalation_hooks({"backoff": 1.0})

    def test_webhook_retries_then_delivers(self):
        # The endpoint 500s twice, then answers 200: the delivery
        # lands on the third attempt.
        server, port, received = self._flaky_server(fail_first=2)
        try:
            ward = self._storm_ward(
                {
                    "webhook_url": "http://127.0.0.1:%d/hooks" % port,
                    "max_retries": 2,
                    "retry_backoff_s": 0.05,
                }
            )
            ward.tick()
            ward.tick()
            alert = ward.monitors[0]._trend_alert
            self.assertIsNotNone(alert)
            self.assertTrue(alert["hook_invoked"])
            # The delivery is still in flight: the first attempt
            # failed and the retries have not landed yet.
            self.assertEqual(alert["hook_final_status"], "pending")
            self.assertTrue(ward.trend_alert_hooks.wait(timeout=5))
            self.assertEqual(len(received), 3)
            for _, _, body in received:
                self.assertEqual(
                    json.loads(body)["event"], "trend_alert"
                )
            # Two retries spent, and the alert now says delivered.
            self.assertEqual(alert["hook_retries"], 2)
            self.assertEqual(alert["hook_final_status"], "delivered")
            summary = ward.early_warning_summary()["trend_alert_hooks"]
            self.assertEqual(
                summary,
                {
                    "configured": True,
                    "invoked": 1,
                    "failed": 0,
                    "retries": 2,
                    "delivered": 1,
                },
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_webhook_gives_up_after_max_retries(self):
        # The endpoint 500s forever: three attempts, then it
        # gives up and the delivery counts as failed.
        server, port, received = self._flaky_server(fail_first=10)
        try:
            ward = self._storm_ward(
                {
                    "webhook_url": "http://127.0.0.1:%d/hooks" % port,
                    "max_retries": 2,
                    "retry_backoff_s": 0.05,
                }
            )
            ward.tick()
            ward.tick()
            alert = ward.monitors[0]._trend_alert
            self.assertTrue(ward.trend_alert_hooks.wait(timeout=5))
            self.assertEqual(len(received), 3)
            self.assertEqual(alert["hook_retries"], 2)
            self.assertEqual(alert["hook_final_status"], "failed")
            summary = ward.early_warning_summary()["trend_alert_hooks"]
            self.assertEqual(summary["invoked"], 1)
            self.assertEqual(summary["failed"], 1)
            self.assertEqual(summary["retries"], 2)
            self.assertEqual(summary["delivered"], 0)
        finally:
            server.shutdown()
            server.server_close()

    def test_webhook_connection_error_is_retried(self):
        # A port with nothing listening: the POST fails, is
        # retried once, and then counts as failed.
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        ward = self._storm_ward(
            {
                "webhook_url": "http://127.0.0.1:%d/hooks" % port,
                "max_retries": 1,
                "retry_backoff_s": 0.05,
                "timeout_s": 2,
            }
        )
        ward.tick()
        ward.tick()
        alert = ward.monitors[0]._trend_alert
        self.assertTrue(ward.trend_alert_hooks.wait(timeout=5))
        self.assertEqual(alert["hook_retries"], 1)
        self.assertEqual(alert["hook_final_status"], "failed")
        summary = ward.early_warning_summary()["trend_alert_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)
        self.assertEqual(summary["retries"], 1)
        self.assertEqual(summary["delivered"], 0)

    def test_retry_does_not_block_the_tick(self):
        # An endpoint that takes 0.3 s to answer 500, with a
        # 0.5 s backoff: the delivery takes seconds in its thread,
        # but the tick still returns at once.
        import time

        received = []

        class SlowHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                import time as _time

                length = int(self.headers.get("Content-Length", 0))
                received.append(
                    (
                        self.path,
                        self.headers.get("Content-Type"),
                        self.rfile.read(length),
                    )
                )
                _time.sleep(0.3)
                self.send_response(500)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), SlowHandler)
        thread = threading.Thread(
            target=server.serve_forever, daemon=True
        )
        thread.start()
        try:
            ward = self._storm_ward(
                {
                    "webhook_url": "http://127.0.0.1:%d/hooks"
                    % server.server_address[1],
                    "max_retries": 2,
                    "retry_backoff_s": 0.5,
                }
            )
            start = time.monotonic()
            ward.tick()
            ward.tick()
            elapsed = time.monotonic() - start
            self.assertLess(elapsed, 2.0)
            # The slow endpoint never answers 200, so this
            # delivery gives up — but the tick was not held up
            # by any of it.
            self.assertTrue(ward.trend_alert_hooks.wait(timeout=10))
            alert = ward.monitors[0]._trend_alert
            self.assertEqual(alert["hook_retries"], 2)
            self.assertEqual(alert["hook_final_status"], "failed")
            self.assertEqual(len(received), 3)
        finally:
            server.shutdown()
            server.server_close()

    def test_escalation_webhook_retries_then_delivers(self):
        # Retries are shared machinery: an escalation webhook
        # that 500s once lands on the second attempt.
        server, port, received = self._flaky_server(fail_first=1)
        try:
            ward = self._escalation_ward(
                {
                    "webhook_url": "http://127.0.0.1:%d/hooks" % port,
                    "max_retries": 2,
                    "retry_backoff_s": 0.05,
                }
            )
            ward.tick()
            episode = ward.monitors[0]._escalation
            self.assertIsNotNone(episode)
            self.assertTrue(ward.escalation_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            self.assertEqual(episode["hook_retries"], 1)
            self.assertEqual(episode["hook_final_status"], "delivered")
            summary = ward.early_warning_summary()["escalation_hooks"]
            self.assertEqual(summary["invoked"], 1)
            self.assertEqual(summary["failed"], 0)
            self.assertEqual(summary["retries"], 1)
            self.assertEqual(summary["delivered"], 1)
        finally:
            server.shutdown()
            server.server_close()

    def test_callback_failure_is_not_retried(self):
        # A callback that raises is a bug, not a transient
        # network fault: it fails at once, with no retries.
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._storm_ward({"callback": boom})
        ward.tick()
        ward.tick()
        alert = ward.monitors[0]._trend_alert
        self.assertEqual(alert["hook_errors"], ["pager is down"])
        self.assertEqual(alert["hook_retries"], 0)
        self.assertEqual(alert["hook_final_status"], "failed")
        summary = ward.early_warning_summary()["trend_alert_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)
        self.assertEqual(summary["retries"], 0)
        self.assertEqual(summary["delivered"], 0)

    def test_no_hooks_records_not_invoked(self):
        ward = self._storm_ward()
        ward.tick()
        ward.tick()
        alert = ward.monitors[0]._trend_alert
        self.assertEqual(alert["hook_retries"], 0)
        self.assertEqual(alert["hook_final_status"], "not_invoked")
        summary = ward.early_warning_summary()["trend_alert_hooks"]
        self.assertEqual(
            summary,
            {
                "configured": False,
                "invoked": 0,
                "failed": 0,
                "retries": 0,
                "delivered": 0,
            },
        )

    def test_scenario_news2_trend_hooks_retry(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "news2-trend-hooks-retry.json"
            )
        )
        self.assertTrue(cfg["trend_alert_hooks"].configured)
        self.assertEqual(cfg["trend_alert_hooks"].max_retries, 2)
        server, port, received = self._flaky_server(fail_first=2)
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run. The scenario's 0.5 s
            # backoff is shortened so the test stays fast; the
            # 2-retry bound from the file is what is exercised.
            cfg["trend_alert_hooks"].webhook_url = (
                "http://127.0.0.1:%d/hooks" % port
            )
            cfg["trend_alert_hooks"].retry_backoff_s = 0.05
            ward = build_ward(cfg, seed=42)
            for _ in range(40):
                snap = ward.tick()
            self.assertTrue(ward.trend_alert_hooks.wait(timeout=5))
            # Three trend alerts over the run, each delivered on
            # its third attempt: 9 POSTs, 6 retries. The totals
            # are read from a fresh summary after the wait: the
            # snapshot from the last tick was taken before the
            # last delivery settled.
            self.assertEqual(len(received), 9)
            history = ward.news2_history_summary()
            for bed in history["beds"]:
                for alert in bed["trend_alerts"]:
                    self.assertEqual(alert["hook_retries"], 2)
                    self.assertEqual(
                        alert["hook_final_status"], "delivered"
                    )
            self.assertEqual(
                ward.early_warning_summary()["trend_alert_hooks"],
                {
                    "configured": True,
                    "invoked": 3,
                    "failed": 0,
                    "retries": 6,
                    "delivered": 3,
                },
            )
            self.assertEqual(
                snap["early_warning"]["trend_alerts_raised"], 3
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_recorder_summary_carries_retry_totals(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "news2-trend-hooks-retry.json"
            )
        )
        server, port, received = self._flaky_server(fail_first=2)
        try:
            cfg["trend_alert_hooks"].webhook_url = (
                "http://127.0.0.1:%d/hooks" % port
            )
            cfg["trend_alert_hooks"].retry_backoff_s = 0.05
            with tempfile.NamedTemporaryFile(
                "w", suffix=".jsonl", delete=False
            ) as f:
                path = f.name
            try:
                with Recorder(
                    path, cfg["beds"], cfg["rate_hz"], seed=42
                ) as rec:
                    ward = build_ward(cfg, seed=42, recorder=rec)
                    for _ in range(40):
                        ward.tick()
                    # The last alert raises near the end of the
                    # run; let its retries land, then tick once
                    # more so the recording's last snapshot
                    # carries the settled totals.
                    self.assertTrue(
                        ward.trend_alert_hooks.wait(timeout=5)
                    )
                    ward.tick()
                summary = summarize(path)
                hooks = summary["early_warning"]["trend_alert_hooks"]
                self.assertEqual(
                    hooks,
                    {
                        "configured": True,
                        "invoked": 3,
                        "failed": 0,
                        "retries": 6,
                        "delivered": 3,
                    },
                )
            finally:
                os.unlink(path)
        finally:
            server.shutdown()
            server.server_close()


class TestBoardingFullHooks(unittest.TestCase):
    def _ward(self, beds=2, cleaning_s=10.0, **kw):
        ward = Ward(beds=beds, cleaning_s=cleaning_s, seed=42, **kw)
        ward.tick()
        return ward

    def _full_ward(self, hooks=None):
        # Queue of 1, boarding of 1, both occupied: one patient
        # waiting (t=1), one boarding (t=2).
        ward = self._ward(
            triage={"capacity": 1, "boarding_capacity": 1},
            boarding_full_hooks=hooks,
        )
        self.assertTrue(ward.triage_arrive(3, "stable"))  # t=1, queue
        ward.tick()  # t=2
        self.assertTrue(ward.triage_arrive(3, "febrile"))  # t=2, boards
        return ward

    def test_validate_boarding_full_hooks(self):
        hooks = validate_boarding_full_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "boarding-full")
        custom = validate_boarding_full_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "boarding-full")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_boarding_full_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_boarding_full_hooks({"webhook_url": "ftp://x/hooks"})
        with self.assertRaises(ValueError):
            validate_boarding_full_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_boarding_full_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_boarding_full_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_boarding_full_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the episode still raises, and it
        # records that no hook was invoked.
        ward = self._full_ward()
        self.assertFalse(ward.boarding_full_hooks.configured)
        self.assertFalse(ward.triage_arrive(1, "hypoxic"))  # t=2, diverted
        summary = ward.triage_summary()
        self.assertEqual(
            summary["boarding_full_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        episode = summary["boarding_full_alarm_history"][0]
        self.assertFalse(episode["hook_invoked"])
        self.assertEqual(episode["hook_errors"], [])
        self.assertEqual(episode["hook_retries"], 0)
        self.assertEqual(episode["hook_final_status"], "not_invoked")
        self.assertEqual(
            ward.snapshot()["triage"]["boarding_full_hooks"],
            summary["boarding_full_hooks"],
        )

    def test_callback_hook_invoked_on_boarding_full_alarm(self):
        seen = []
        ward = self._full_ward({"callback": seen.append})
        self.assertTrue(ward.boarding_full_hooks.configured)
        self.assertFalse(ward.triage_arrive(1, "hypoxic"))  # t=2, diverted
        self.assertEqual(len(seen), 1)
        payload = seen[0]
        self.assertEqual(payload["event"], "boarding_full_alarm")
        self.assertEqual(payload["raised_t"], 2.0)
        self.assertEqual(payload["diverted"], 1)
        self.assertIsNone(payload["cleared_t"])
        # The episode itself records the invocation.
        episode = ward.triage_summary()["boarding_full_alarm_history"][0]
        self.assertTrue(episode["hook_invoked"])
        self.assertEqual(episode["hook_errors"], [])
        self.assertEqual(episode["hook_final_status"], "delivered")
        # One invocation, no failure, in the ward totals.
        summary = ward.triage_summary()["boarding_full_hooks"]
        self.assertEqual(
            summary, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
        )
        # Further diversions during the episode do not fire again.
        ward.triage_arrive(4)  # t=2, diverted: same episode
        self.assertEqual(len(seen), 1)
        # A second episode, after boarding refills, fires again.
        ward.discharge(0)  # t=2, bed 0 free at t=12 (cleaning is 10 s)
        for _ in range(10):
            ward.tick()
        # t=12: boarded patient admitted, first episode cleared.
        self.assertFalse(ward.triage_summary()["boarding_full_alarm_active"])
        self.assertTrue(ward.triage_arrive(3))  # boards
        self.assertFalse(ward.triage_arrive(4))  # diverted: second episode
        self.assertEqual(len(seen), 2)
        self.assertEqual(seen[1]["raised_t"], 12.0)
        self.assertEqual(
            ward.triage.boarding_full_hooks.summary()["invoked"], 2
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._full_ward({"callback": boom})
        self.assertFalse(ward.triage_arrive(1, "hypoxic"))  # t=2, diverted
        snap = ward.tick()  # t=3: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        episode = ward.triage_summary()["boarding_full_alarm_history"][0]
        self.assertTrue(episode["hook_invoked"])
        self.assertEqual(episode["hook_errors"], ["pager is down"])
        self.assertEqual(episode["hook_final_status"], "failed")
        summary = ward.triage_summary()["boarding_full_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_hook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._full_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            self.assertFalse(ward.triage_arrive(1, "hypoxic"))
            self.assertTrue(ward.boarding_full_hooks.wait(timeout=5))
            self.assertEqual(len(received), 1)
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            payload = json.loads(body)
            self.assertEqual(payload["event"], "boarding_full_alarm")
            self.assertEqual(payload["raised_t"], 2.0)
            self.assertEqual(payload["diverted"], 1)
            episode = ward.triage_summary()["boarding_full_alarm_history"][0]
            self.assertTrue(episode["hook_invoked"])
            self.assertEqual(episode["hook_errors"], [])
            self.assertEqual(episode["hook_final_status"], "delivered")
            summary = ward.triage_summary()["boarding_full_hooks"]
            self.assertEqual(
                summary, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_webhook_failure_is_not_fatal(self):
        # A port with nothing listening: the POST fails, the ward
        # keeps ticking, and the failure is counted, not raised.
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        ward = self._full_ward(
            {
                "webhook_url": "http://127.0.0.1:%d/hooks" % port,
                "timeout_s": 2,
            }
        )
        self.assertFalse(ward.triage_arrive(1, "hypoxic"))
        snap = ward.tick()  # t=3: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        # The hook was invoked (dispatched), even though the
        # delivery failed.
        self.assertTrue(
            ward.triage_summary()["boarding_full_alarm_history"][0][
                "hook_invoked"
            ]
        )
        self.assertTrue(ward.boarding_full_hooks.wait(timeout=5))
        episode = ward.triage_summary()["boarding_full_alarm_history"][0]
        self.assertEqual(episode["hook_final_status"], "failed")
        summary = ward.triage_summary()["boarding_full_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_scenario_boarding_full_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "boarding-full-hooks.json"
            )
        )
        self.assertTrue(cfg["boarding_full_hooks"].configured)
        server, port, received = capture_server()
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["boarding_full_hooks"] = validate_boarding_full_hooks(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            ward = build_ward(cfg, seed=42)
            for _ in range(20):
                snap = ward.tick()
            self.assertTrue(ward.boarding_full_hooks.wait(timeout=5))
            # One boarding-full episode over the run, one POST.
            self.assertEqual(len(received), 1)
            payload = json.loads(received[0][2])
            self.assertEqual(payload["event"], "boarding_full_alarm")
            self.assertEqual(payload["raised_t"], 2.0)
            # Every episode records that its hook was invoked.
            for episode in snap["triage"]["boarding_full_alarm_history"]:
                self.assertTrue(episode["hook_invoked"])
            # The totals are read from a fresh summary after the
            # wait: the snapshot from the last tick was taken
            # before the last delivery settled.
            self.assertEqual(
                ward.triage_summary()["boarding_full_hooks"],
                {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1},
            )
            self.assertEqual(
                snap["triage"]["boarding_full_alarms_raised"], 1
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_recorder_summary_carries_hook_totals(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "boarding-full-hooks.json"
            )
        )
        seen = []
        cfg["boarding_full_hooks"] = validate_boarding_full_hooks(
            {"callback": seen.append}
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(20):
                    ward.tick()
            self.assertEqual(len(seen), 1)
            summary = summarize(path)
            hooks = summary["triage"]["boarding_full_hooks"]
            self.assertEqual(
                hooks, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
            )
        finally:
            os.unlink(path)


class TestWaitTimeHooks(unittest.TestCase):
    def _ward(self, beds=2, cleaning_s=10.0, **kw):
        ward = Ward(beds=beds, cleaning_s=cleaning_s, seed=42, **kw)
        ward.tick()
        return ward

    def _waiting_ward(self, hooks=None):
        # A full 2-bed ward, a queue of 3: patients wait here,
        # they never take a bed.
        ward = self._ward(
            triage={
                "capacity": 3,
                "wait_thresholds": {"1": 5, "4": 20},
            },
            wait_time_hooks=hooks,
        )
        return ward

    def test_validate_wait_time_hooks(self):
        hooks = validate_wait_time_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "wait-time")
        custom = validate_wait_time_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "wait-time")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_wait_time_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_wait_time_hooks({"webhook_url": "ftp://x/hooks"})
        with self.assertRaises(ValueError):
            validate_wait_time_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_wait_time_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_wait_time_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_wait_time_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the alarm still raises, and it
        # records that no hook was invoked.
        ward = self._waiting_ward()
        self.assertFalse(ward.wait_time_hooks.configured)
        self.assertTrue(ward.triage_arrive(1, "hypoxic"))  # t=1
        for _ in range(5):
            ward.tick()  # t=6: threshold 5 s from arrival
        summary = ward.triage_summary()
        self.assertEqual(
            summary["wait_time_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        event = summary["wait_alarm_history"][0]
        self.assertFalse(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], [])
        self.assertEqual(event["hook_retries"], 0)
        self.assertEqual(event["hook_final_status"], "not_invoked")
        self.assertEqual(
            ward.snapshot()["triage"]["wait_time_hooks"],
            summary["wait_time_hooks"],
        )

    def test_callback_hook_invoked_on_wait_time_alarm(self):
        seen = []
        ward = self._waiting_ward({"callback": seen.append})
        self.assertTrue(ward.wait_time_hooks.configured)
        self.assertTrue(ward.triage_arrive(1, "hypoxic"))  # t=1
        for _ in range(5):
            ward.tick()  # t=6
        self.assertEqual(len(seen), 1)
        payload = seen[0]
        self.assertEqual(payload["event"], "wait_time_alarm")
        self.assertEqual(payload["acuity"], 1)
        self.assertEqual(payload["profile"], "hypoxic")
        self.assertEqual(payload["arrival_t"], 1.0)
        self.assertEqual(payload["raised_t"], 6.0)
        self.assertIsNone(payload["cleared_t"])
        self.assertFalse(payload["boarding"])
        # The alarm event itself records the invocation.
        event = ward.triage_summary()["wait_alarm_history"][0]
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], [])
        self.assertEqual(event["hook_final_status"], "delivered")
        # One invocation, no failure, in the ward totals.
        summary = ward.triage_summary()["wait_time_hooks"]
        self.assertEqual(
            summary, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
        )
        # A second alarm, for a different patient, fires again.
        self.assertTrue(ward.triage_arrive(4, "stable"))  # t=6
        for _ in range(20):
            ward.tick()  # t=26: threshold 20 s from arrival
        self.assertEqual(len(seen), 2)
        self.assertEqual(seen[1]["raised_t"], 26.0)
        self.assertEqual(seen[1]["acuity"], 4)
        self.assertEqual(
            ward.triage.wait_time_hooks.summary()["invoked"], 2
        )

    def test_boarded_wait_time_alarm_fires_hook(self):
        # A boarded patient raises the same wait-time alarm as a
        # queued one, and the hook fires for it too.
        seen = []
        ward = self._ward(
            triage={
                "capacity": 1,
                "boarding_capacity": 1,
                "wait_thresholds": {"1": 5, "3": 5},
            },
            wait_time_hooks={"callback": seen.append},
        )
        self.assertTrue(ward.triage_arrive(3, "stable"))  # t=1, queue
        ward.tick()  # t=2
        self.assertTrue(ward.triage_arrive(1, "febrile"))  # t=2, boards
        for _ in range(6):
            ward.tick()  # t=8: both alarms raised (6 s and 7 s)
        self.assertEqual(len(seen), 2)
        self.assertFalse(seen[0]["boarding"])
        self.assertEqual(seen[0]["raised_t"], 6.0)
        self.assertTrue(seen[1]["boarding"])
        self.assertEqual(seen[1]["raised_t"], 7.0)
        for event in ward.triage_summary()["wait_alarm_history"]:
            self.assertTrue(event["hook_invoked"])

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._waiting_ward({"callback": boom})
        self.assertTrue(ward.triage_arrive(1, "hypoxic"))  # t=1
        for _ in range(5):
            ward.tick()  # t=6
        snap = ward.tick()  # t=7: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        event = ward.triage_summary()["wait_alarm_history"][0]
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.triage_summary()["wait_time_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_hook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._waiting_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            self.assertTrue(ward.triage_arrive(1, "hypoxic"))  # t=1
            for _ in range(5):
                ward.tick()  # t=6
            self.assertTrue(ward.wait_time_hooks.wait(timeout=5))
            self.assertEqual(len(received), 1)
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            payload = json.loads(body)
            self.assertEqual(payload["event"], "wait_time_alarm")
            self.assertEqual(payload["raised_t"], 6.0)
            self.assertEqual(payload["acuity"], 1)
            event = ward.triage_summary()["wait_alarm_history"][0]
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
            summary = ward.triage_summary()["wait_time_hooks"]
            self.assertEqual(
                summary, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_webhook_failure_is_not_fatal(self):
        # A port with nothing listening: the POST fails, the ward
        # keeps ticking, and the failure is counted, not raised.
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        ward = self._waiting_ward(
            {
                "webhook_url": "http://127.0.0.1:%d/hooks" % port,
                "timeout_s": 2,
            }
        )
        self.assertTrue(ward.triage_arrive(1, "hypoxic"))  # t=1
        for _ in range(5):
            ward.tick()  # t=6
        snap = ward.tick()  # t=7: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        # The hook was invoked (dispatched), even though the
        # delivery failed.
        self.assertTrue(
            ward.triage_summary()["wait_alarm_history"][0][
                "hook_invoked"
            ]
        )
        self.assertTrue(ward.wait_time_hooks.wait(timeout=5))
        event = ward.triage_summary()["wait_alarm_history"][0]
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.triage_summary()["wait_time_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_scenario_wait_time_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "wait-time-hooks.json"
            )
        )
        self.assertTrue(cfg["wait_time_hooks"].configured)
        server, port, received = capture_server()
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["wait_time_hooks"] = validate_wait_time_hooks(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            ward = build_ward(cfg, seed=42)
            for _ in range(25):
                snap = ward.tick()
            self.assertTrue(ward.wait_time_hooks.wait(timeout=5))
            # Two wait-time alarms over the run, two POSTs. The
            # deliveries run in separate daemon threads, so their
            # arrival order at the stub is not guaranteed — sort
            # by raised time before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["raised_t"],
            )
            self.assertEqual(
                [p["event"] for p in payloads],
                ["wait_time_alarm", "wait_time_alarm"],
            )
            self.assertEqual(payloads[0]["raised_t"], 5.0)
            self.assertEqual(payloads[1]["raised_t"], 22.0)
            # Every alarm records that its hook was invoked.
            for event in snap["triage"]["wait_alarm_history"]:
                self.assertTrue(event["hook_invoked"])
            # The totals are read from a fresh summary after the
            # wait: the snapshot from the last tick was taken
            # before the last delivery settled.
            self.assertEqual(
                ward.triage_summary()["wait_time_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            self.assertEqual(
                snap["triage"]["wait_alarms_raised"], 2
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_recorder_summary_carries_hook_totals(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "wait-time-hooks.json"
            )
        )
        seen = []
        cfg["wait_time_hooks"] = validate_wait_time_hooks(
            {"callback": seen.append}
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, cfg["beds"], cfg["rate_hz"], seed=42) as rec:
                ward = build_ward(cfg, seed=42, recorder=rec)
                for _ in range(25):
                    ward.tick()
            self.assertEqual(len(seen), 2)
            summary = summarize(path)
            hooks = summary["triage"]["wait_time_hooks"]
            self.assertEqual(
                hooks, {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2}
            )
        finally:
            os.unlink(path)


class TestMissedDoseHooks(unittest.TestCase):
    def _ward(self, hooks=None):
        # No nurse on shift: a dose takes 120 s to administer, so
        # time-critical insulin (60 s grace) is missed at 60 s
        # while metoprolol (600 s grace) is given at 120 s.
        return Ward(
            beds=2,
            staffing=Staffing(day={"nurse": 0, "doctor": 1, "tech": 0}),
            meds=[
                [
                    {
                        "name": "insulin",
                        "every_s": 3600,
                        "first_at": 0,
                        "grace_s": 60,
                    }
                ],
                [{"name": "metoprolol", "every_s": 3600, "first_at": 0}],
            ],
            missed_dose_hooks=hooks,
            seed=42,
        )

    def test_validate_missed_dose_hooks(self):
        hooks = validate_missed_dose_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "missed-dose")
        custom = validate_missed_dose_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "missed-dose")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_missed_dose_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_missed_dose_hooks({"webhook_url": "ftp://x/hooks"})
        with self.assertRaises(ValueError):
            validate_missed_dose_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_missed_dose_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_missed_dose_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_missed_dose_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the dose is still missed, and its
        # history entry records that no hook was invoked.
        ward = self._ward()
        self.assertFalse(ward.missed_dose_hooks.configured)
        for _ in range(60):
            ward.tick()  # t=60: grace expires, dose missed
        summary = ward.meds_summary()
        self.assertEqual(summary["total_missed"], 1)
        self.assertEqual(
            summary["missed_dose_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        entry = summary["beds"][0]["history"][0]
        self.assertEqual(entry["status"], "missed")
        self.assertFalse(entry["hook_invoked"])
        self.assertEqual(entry["hook_errors"], [])
        self.assertEqual(entry["hook_retries"], 0)
        self.assertEqual(entry["hook_final_status"], "not_invoked")
        self.assertEqual(
            ward.snapshot()["meds"]["missed_dose_hooks"],
            summary["missed_dose_hooks"],
        )

    def test_callback_hook_invoked_on_missed_dose(self):
        seen = []
        ward = self._ward({"callback": seen.append})
        self.assertTrue(ward.missed_dose_hooks.configured)
        for _ in range(60):
            ward.tick()  # t=60: insulin missed
        self.assertEqual(len(seen), 1)
        payload = seen[0]
        self.assertEqual(payload["event"], "missed_dose")
        self.assertEqual(payload["bed"], 0)
        self.assertEqual(payload["med"], "insulin")
        self.assertEqual(payload["due_t"], 0.0)
        self.assertEqual(payload["missed_t"], 60.0)
        self.assertEqual(payload["reason"], "staffing")
        # The dose's history entry records the invocation.
        entry = ward.meds_summary()["beds"][0]["history"][0]
        self.assertTrue(entry["hook_invoked"])
        self.assertEqual(entry["hook_errors"], [])
        self.assertEqual(entry["hook_final_status"], "delivered")
        # One invocation, no failure, in the ward totals.
        summary = ward.meds_summary()["missed_dose_hooks"]
        self.assertEqual(
            summary, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
        )
        # The metoprolol dose is given at 120 s: a given dose
        # fires nothing.
        for _ in range(60):
            ward.tick()  # t=120
        self.assertEqual(len(seen), 1)
        self.assertEqual(ward.meds_summary()["total_given"], 1)

    def test_stockout_skip_fires_hook_with_stockout_reason(self):
        seen = []
        ward = Ward(
            beds=1,
            meds=[[{"name": "insulin", "every_s": 3600, "first_at": 10}]],
            chaos=[ChaosEvent("stockout", 5, 3600, bed=0, med="insulin")],
            missed_dose_hooks={"callback": seen.append},
            seed=42,
        )
        for _ in range(10):
            ward.tick()  # t=10: insulin due, pharmacy is out
        self.assertEqual(len(seen), 1)
        payload = seen[0]
        self.assertEqual(payload["event"], "missed_dose")
        self.assertEqual(payload["bed"], 0)
        self.assertEqual(payload["med"], "insulin")
        self.assertEqual(payload["due_t"], 10.0)
        self.assertEqual(payload["missed_t"], 10.0)
        self.assertEqual(payload["reason"], "stockout")
        entry = ward.meds_summary()["beds"][0]["history"][0]
        self.assertEqual(entry["status"], "stockout")
        self.assertTrue(entry["hook_invoked"])
        self.assertEqual(entry["hook_final_status"], "delivered")
        self.assertEqual(
            ward.meds_summary()["missed_dose_hooks"]["delivered"], 1
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._ward({"callback": boom})
        for _ in range(60):
            ward.tick()  # t=60: insulin missed
        snap = ward.tick()  # t=61: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        entry = ward.meds_summary()["beds"][0]["history"][0]
        self.assertTrue(entry["hook_invoked"])
        self.assertEqual(entry["hook_errors"], ["pager is down"])
        self.assertEqual(entry["hook_final_status"], "failed")
        summary = ward.meds_summary()["missed_dose_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_hook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(60):
                ward.tick()  # t=60: insulin missed
            self.assertTrue(ward.missed_dose_hooks.wait(timeout=5))
            self.assertEqual(len(received), 1)
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            payload = json.loads(body)
            self.assertEqual(payload["event"], "missed_dose")
            self.assertEqual(payload["bed"], 0)
            self.assertEqual(payload["med"], "insulin")
            self.assertEqual(payload["due_t"], 0.0)
            self.assertEqual(payload["missed_t"], 60.0)
            self.assertEqual(payload["reason"], "staffing")
            entry = ward.meds_summary()["beds"][0]["history"][0]
            self.assertTrue(entry["hook_invoked"])
            self.assertEqual(entry["hook_errors"], [])
            self.assertEqual(entry["hook_final_status"], "delivered")
            summary = ward.meds_summary()["missed_dose_hooks"]
            self.assertEqual(
                summary, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_webhook_failure_is_not_fatal(self):
        # A port with nothing listening: the POST fails, the ward
        # keeps ticking, and the failure is counted, not raised.
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        ward = self._ward(
            {
                "webhook_url": "http://127.0.0.1:%d/hooks" % port,
                "timeout_s": 2,
            }
        )
        for _ in range(60):
            ward.tick()  # t=60: insulin missed
        snap = ward.tick()  # t=61: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        # The hook was invoked (dispatched), even though the
        # delivery failed.
        self.assertTrue(
            ward.meds_summary()["beds"][0]["history"][0][
                "hook_invoked"
            ]
        )
        self.assertTrue(ward.missed_dose_hooks.wait(timeout=5))
        entry = ward.meds_summary()["beds"][0]["history"][0]
        self.assertEqual(entry["hook_final_status"], "failed")
        summary = ward.meds_summary()["missed_dose_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_scenario_missed_dose_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "missed-dose-hooks.json"
            )
        )
        self.assertTrue(cfg["missed_dose_hooks"].configured)
        server, port, received = capture_server()
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["missed_dose_hooks"] = validate_missed_dose_hooks(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            ward = build_ward(cfg, seed=42)
            for _ in range(3650):
                snap = ward.tick()
            self.assertTrue(ward.missed_dose_hooks.wait(timeout=5))
            # Two missed doses over the run: the first insulin
            # dose missed at 60 s because no nurse was on shift,
            # the second skipped at 3600 s because the pharmacy
            # was out of insulin. The deliveries run in separate
            # daemon threads, so their arrival order at the stub
            # is not guaranteed — sort by missed time before
            # asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["missed_t"],
            )
            self.assertEqual(
                [p["event"] for p in payloads],
                ["missed_dose", "missed_dose"],
            )
            self.assertEqual(payloads[0]["missed_t"], 60.0)
            self.assertEqual(payloads[0]["reason"], "staffing")
            self.assertEqual(payloads[1]["missed_t"], 3600.0)
            self.assertEqual(payloads[1]["reason"], "stockout")
            # Every missed dose records that its hook was invoked.
            for entry in snap["meds"]["beds"][0]["history"]:
                if entry["status"] in ("missed", "stockout"):
                    self.assertTrue(entry["hook_invoked"])
            # The totals are read from a fresh summary after the
            # wait: the snapshot from the last tick was taken
            # before the last delivery settled.
            self.assertEqual(
                ward.meds_summary()["missed_dose_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            self.assertEqual(ward.meds_summary()["total_missed"], 1)
            self.assertEqual(ward.meds_summary()["total_stockout"], 1)
            self.assertEqual(ward.meds_summary()["total_given"], 1)
        finally:
            server.shutdown()
            server.server_close()

    def test_recorder_summary_carries_hook_totals(self):
        seen = []
        ward = self._ward({"callback": seen.append})
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(60):
                    ward.tick()
            self.assertEqual(len(seen), 1)
            summary = summarize(path)
            self.assertEqual(summary["meds"]["total_missed"], 1)
            self.assertEqual(summary["meds"]["total_stockout"], 0)
            hooks = summary["meds"]["missed_dose_hooks"]
            self.assertEqual(
                hooks, {"configured": True, "invoked": 1, "failed": 0, "retries": 0, "delivered": 1}
            )
        finally:
            os.unlink(path)


class TestNEWS2StaffingEscalation(unittest.TestCase):
    def _ward(self, config="default"):
        """An 8-bed night ward with one nurse, two febrile beds
        under an alarm storm from 5 s — both go high, so the
        default threshold of 2 is reached at 5 s."""
        kwargs = {
            "beds": 8,
            "rate_hz": 1.0,
            "seed": 42,
            "profiles": [
                "febrile",
                "febrile",
                "hypoxic",
                "stable",
                "stable",
                "stable",
                "stable",
                "stable",
            ],
            "chaos": [ChaosEvent("alarm_storm", 5, 30, beds=[0, 1])],
            "staffing": {
                "start_hour": 20,
                "day": {"nurse": 3, "doctor": 1, "tech": 1},
                "night": {"nurse": 1, "doctor": 1, "tech": 0},
            },
        }
        if config == "default":
            kwargs["news2_staffing_escalation"] = {
                "threshold_high": 2,
                "extra_nurses": 1,
                "cooldown_s": 60,
            }
        elif config is not None:
            kwargs["news2_staffing_escalation"] = config
        return Ward(**kwargs)

    def test_config_validation(self):
        self.assertIsNone(validate_news2_staffing_escalation(None))
        self.assertEqual(
            validate_news2_staffing_escalation({}),
            {"threshold_high": 2, "extra_nurses": 1, "cooldown_s": 60.0},
        )
        self.assertEqual(
            validate_news2_staffing_escalation(
                {"threshold_high": 3, "extra_nurses": 2, "cooldown_s": 0}
            ),
            {"threshold_high": 3, "extra_nurses": 2, "cooldown_s": 0.0},
        )
        for bad in (
            "2",
            {"threshold_high": 0},
            {"threshold_high": 1.5},
            {"threshold_high": True},
            {"extra_nurses": 0},
            {"extra_nurses": 1.5},
            {"cooldown_s": -1},
            {"cooldown_s": "60"},
            {"unknown": 1},
        ):
            with self.assertRaises(ValueError, msg=repr(bad)):
                validate_news2_staffing_escalation(bad)

    def test_escalation_nurses_lower_the_load_factor(self):
        s = Staffing(
            day={"nurse": 1},
            night={"nurse": 1},
            start_hour=20,
        )
        self.assertEqual(s.load_factor(8, 0), 2.0)
        self.assertEqual(s.patients_per_nurse(8, 0), 8.0)
        self.assertFalse(s.summary(0, 8)["adequate"])
        s.escalation_nurses = 1
        self.assertEqual(s.patients_per_nurse(8, 0), 4.0)
        self.assertEqual(s.load_factor(8, 0), 1.0)
        self.assertTrue(s.summary(0, 8)["adequate"])
        self.assertEqual(s.summary(0, 8)["escalation_nurses"], 1)

    def test_off_by_default(self):
        ward = self._ward(config=None)
        for _ in range(10):
            snap = ward.tick()
        self.assertEqual(snap["staffing"]["load_factor"], 2.0)
        self.assertEqual(snap["staffing"]["escalation_nurses"], 0)
        esc = snap["staffing"]["escalation"]
        self.assertEqual(esc["configured"], False)
        self.assertEqual(esc["escalations_raised"], 0)
        self.assertEqual(esc["escalations"], [])
        for bed in snap["early_warning"]["beds"]:
            for episode in bed["episodes"]:
                self.assertFalse(episode["staffing_escalated"])

    def test_escalation_activates_at_threshold(self):
        ward = self._ward()
        for _ in range(4):
            snap = ward.tick()
        self.assertFalse(snap["staffing"]["escalation"]["active"])
        snap = ward.tick()
        esc = snap["staffing"]["escalation"]
        self.assertTrue(esc["active"])
        self.assertEqual(esc["escalations_raised"], 1)
        self.assertEqual(esc["open_high_episodes"], 2)
        self.assertEqual(snap["staffing"]["escalation_nurses"], 1)
        self.assertEqual(snap["staffing"]["load_factor"], 1.0)
        self.assertEqual(
            esc["escalations"],
            [
                {
                    "raised_t": 5.0,
                    "cleared_t": None,
                    "open_high_at_raise": 2,
                    "peak_open_high": 2,
                    "extra_nurses": 1,
                    "beds": [0, 1],
                }
            ],
        )
        # Both high episodes are flagged as covered; the
        # medium-only episodes are not.
        high = [
            e
            for b in snap["early_warning"]["beds"]
            for e in b["episodes"]
            if e["peak_risk"] == "high"
        ]
        self.assertEqual(len(high), 2)
        for episode in high:
            self.assertTrue(episode["staffing_escalated"])
        medium = [
            e
            for b in snap["early_warning"]["beds"]
            for e in b["episodes"]
            if e["peak_risk"] == "medium"
        ]
        self.assertGreater(len(medium), 0)
        for episode in medium:
            self.assertFalse(episode["staffing_escalated"])

    def test_no_escalation_below_threshold(self):
        ward = self._ward(
            config={
                "threshold_high": 3,
                "extra_nurses": 1,
                "cooldown_s": 60,
            }
        )
        for _ in range(40):
            snap = ward.tick()
        esc = snap["staffing"]["escalation"]
        self.assertFalse(esc["active"])
        self.assertEqual(esc["escalations_raised"], 0)
        self.assertEqual(snap["staffing"]["load_factor"], 2.0)

    def test_cooldown_holds_then_clears(self):
        ward = self._ward()
        for _ in range(40):
            snap = ward.tick()
        # The storm ends at 35 s and both beds leave high risk,
        # but the 60 s cooldown holds the escalation.
        self.assertTrue(snap["staffing"]["escalation"]["active"])
        self.assertEqual(snap["staffing"]["load_factor"], 1.0)
        for _ in range(54):
            snap = ward.tick()
        self.assertTrue(snap["staffing"]["escalation"]["active"])
        snap = ward.tick()
        esc = snap["staffing"]["escalation"]
        self.assertFalse(esc["active"])
        self.assertEqual(snap["staffing"]["load_factor"], 2.0)
        self.assertEqual(snap["staffing"]["escalation_nurses"], 0)
        self.assertEqual(
            esc["escalations"],
            [
                {
                    "raised_t": 5.0,
                    "cleared_t": 95.0,
                    "open_high_at_raise": 2,
                    "peak_open_high": 2,
                    "extra_nurses": 1,
                    "beds": [0, 1],
                }
            ],
        )

    def test_escalation_returns_when_the_count_climbs_back(self):
        ward = self._ward()
        for _ in range(40):
            ward.tick()
        # The count is 0 and the cooldown is running; a second
        # storm pushes both beds high again before it expires.
        ward.chaos.events.append(
            ChaosEvent("alarm_storm", 50, 30, beds=[0, 1])
        )
        for _ in range(60):
            snap = ward.tick()
        esc = snap["staffing"]["escalation"]
        self.assertTrue(esc["active"])
        self.assertEqual(esc["escalations_raised"], 1)
        self.assertIsNone(esc["escalations"][0]["cleared_t"])

    def test_scenario(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "news2-staffing-escalation.json"
            )
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(40):
            snap = ward.tick()
        esc = snap["staffing"]["escalation"]
        self.assertTrue(esc["configured"])
        self.assertTrue(esc["active"])
        self.assertEqual(esc["escalations_raised"], 1)
        self.assertEqual(esc["escalations"][0]["raised_t"], 5.0)
        self.assertEqual(esc["escalations"][0]["beds"], [0, 1])
        self.assertEqual(snap["staffing"]["load_factor"], 1.0)
        self.assertEqual(snap["staffing"]["on_shift"]["nurse"], 1)
        self.assertEqual(snap["staffing"]["escalation_nurses"], 1)

    def test_snapshot_endpoint_and_websocket_carry_escalation(self):
        ward = self._ward()
        for _ in range(5):
            snap = ward.tick()
        self.assertIn("escalation", snap["staffing"])
        self.assertTrue(snap["staffing"]["escalation"]["active"])
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/staffing")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertTrue(data["escalation"]["active"])
            self.assertEqual(
                data["escalation"]["escalations_raised"], 1
            )
            ward.partitioned = True
            status, _ = get(port, "/staffing")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_recorder_summary_carries_escalation(self):
        ward = self._ward()
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False
        ) as f:
            path = f.name
        try:
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(40):
                    ward.tick()
            summary = summarize(path)
            staffing = summary["staffing"]
            self.assertEqual(staffing["load_factor"], 1.0)
            self.assertEqual(staffing["escalation_nurses"], 1)
            self.assertTrue(staffing["escalation"]["active"])
            self.assertEqual(
                staffing["escalation"]["escalations_raised"], 1
            )
            self.assertEqual(
                staffing["escalation"]["escalations"][0]["raised_t"],
                5.0,
            )
        finally:
            os.unlink(path)

    def test_scenario_rejects_bad_escalation_config(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(
                {"beds": 1, "news2_staffing_escalation": {"threshold_high": 0}},
                f,
            )
            path = f.name
        try:
            with self.assertRaises(ValueError):
                load_scenario(path)
        finally:
            os.unlink(path)


class TestSensorDrift(unittest.TestCase):
    # A slow sensor drift: one bed's SpO2 sensor reads 0.15 lower
    # every second and its heart-rate sensor 0.5 higher, for 60 s
    # from t=5 — so the bias ramps to -9.0 SpO2 / +30.0 bpm, the
    # NEWS2 score creeps from 0 to medium, a low_spo2 alarm raises
    # once the reported SpO2 crosses 90, and the bed stops being
    # discharge-ready. The other bed is the control: same profile,
    # no drift, NEWS2 0 throughout.
    DRIFT = {"heart_rate": 0.5, "spo2": -0.15}

    def _drift_ward(self):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "sensor_drift",
                    at=5,
                    duration=60,
                    bed=0,
                    drift=self.DRIFT,
                )
            ],
            seed=42,
            discharge_readiness={"stable_window_s": 5},
        )

    def test_drift_config_validation(self):
        # A drift event needs a drift map.
        with self.assertRaises(ValueError):
            ChaosEvent("sensor_drift", at=0, duration=10, bed=0)
        with self.assertRaises(ValueError):
            ChaosEvent(
                "sensor_drift", at=0, duration=10, bed=0, drift={}
            )
        # Unknown vitals, non-numeric rates, and all-zero rates
        # are all scenario bugs.
        with self.assertRaises(ValueError):
            ChaosEvent(
                "sensor_drift",
                at=0,
                duration=10,
                bed=0,
                drift={"blood_sugar": 0.1},
            )
        with self.assertRaises(ValueError):
            ChaosEvent(
                "sensor_drift",
                at=0,
                duration=10,
                bed=0,
                drift={"spo2": "fast"},
            )
        with self.assertRaises(ValueError):
            ChaosEvent(
                "sensor_drift",
                at=0,
                duration=10,
                bed=0,
                drift={"spo2": 0.0},
            )
        # Zero rates are dropped, non-zero ones kept as floats.
        ev = ChaosEvent(
            "sensor_drift",
            at=0,
            duration=10,
            bed=0,
            drift={"spo2": -0.1, "heart_rate": 0},
        )
        self.assertEqual(ev.drift, {"spo2": -0.1})

    def test_drift_accumulates_linearly_and_reports_drifted_values(self):
        monitor = Monitor(0, "stable", rng=random.Random(1))
        monitor.signs = {
            "heart_rate": 80.0,
            "spo2": 97.0,
            "systolic": 120.0,
            "diastolic": 80.0,
            "temperature": 37.0,
            "resp_rate": 16.0,
        }
        monitor.apply_drift({"spo2": -0.1, "heart_rate": 0.5}, dt=1.0)
        monitor.apply_drift({"spo2": -0.1, "heart_rate": 0.5}, dt=1.0)
        # The bias is exactly rate * ticks, and only the drifted
        # vitals are listed.
        self.assertEqual(
            monitor.sensor_drift, {"spo2": -0.2, "heart_rate": 1.0}
        )
        # The true vitals are untouched: the drift is a sensor
        # error, not a change in the patient.
        self.assertEqual(monitor.signs["spo2"], 97.0)
        self.assertEqual(monitor.signs["heart_rate"], 80.0)
        # The reported values carry the bias.
        reported = monitor.reported_signs()
        self.assertEqual(reported["spo2"], 96.8)
        self.assertEqual(reported["heart_rate"], 81.0)
        self.assertEqual(reported["systolic"], 120.0)

    def test_drift_clamps_to_plausible_envelope(self):
        monitor = Monitor(0, "stable", rng=random.Random(1))
        monitor.signs = {
            "heart_rate": 80.0,
            "spo2": 97.0,
            "systolic": 120.0,
            "diastolic": 80.0,
            "temperature": 37.0,
            "resp_rate": 16.0,
        }
        # A runaway drift saturates at the edge of what a real
        # monitor would ever show instead of reporting the
        # impossible.
        monitor.apply_drift({"spo2": 1.0}, dt=100.0)
        self.assertEqual(monitor.reported_signs()["spo2"], 100.0)
        monitor.apply_drift({"heart_rate": -1.0}, dt=100.0)
        self.assertEqual(monitor.reported_signs()["heart_rate"], 30.0)

    def test_drift_creeps_news2_and_flips_readiness(self):
        ward = self._drift_ward()
        snaps = [ward.tick() for _ in range(70)]
        first = snaps[0]["beds"][0]
        self.assertEqual(first["news2"]["score"], 0)
        self.assertEqual(first["news2"]["risk"], "low")
        self.assertEqual(first["sensor_drift"], {})
        # The bias ramps exactly: 60 ticks of drift from t=5.
        at_65 = snaps[64]["beds"][0]
        self.assertEqual(
            at_65["sensor_drift"], {"heart_rate": 30.0, "spo2": -9.0}
        )
        # The score creeps up with the bias instead of jumping.
        scores = [
            snaps[i]["beds"][0]["news2"]["score"]
            for i in (0, 9, 29, 49, 69)
        ]
        self.assertEqual(scores, [0, 1, 2, 4, 5])
        last = snaps[69]["beds"][0]
        self.assertEqual(last["news2"]["score"], 5)
        self.assertEqual(last["news2"]["risk"], "medium")
        # The bias stays once the event ends: a drifted sensor
        # does not heal itself.
        self.assertEqual(
            last["sensor_drift"], {"heart_rate": 30.0, "spo2": -9.0}
        )
        # The reported SpO2 crossed 90 at 47 s, raising a
        # low_spo2 alarm — and the bed stopped being
        # discharge-ready on the same tick, after flagging ready
        # at 5 s.
        monitor = ward.monitors[0]
        self.assertEqual(
            [(e["alarm"], e["raised_t"]) for e in monitor.alarm_history],
            [("low_spo2", 47.0)],
        )
        self.assertEqual(
            [(e["ready"], e["ready_t"]) for e in monitor.readiness_history],
            [(True, 5.0), (False, 47.0)],
        )
        # The control bed never drifted and never scored.
        control = snaps[69]["beds"][1]
        self.assertEqual(control["sensor_drift"], {})
        self.assertEqual(control["news2"]["score"], 0)

    def test_drift_is_deterministic(self):
        snaps_a = [self._drift_ward().tick() for _ in range(70)]
        snaps_b = [self._drift_ward().tick() for _ in range(70)]
        self.assertEqual(snaps_a, snaps_b)

    def test_drift_resets_on_new_admission(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "sensor_drift",
                    at=5,
                    duration=60,
                    bed=0,
                    drift=self.DRIFT,
                )
            ],
            seed=42,
            cleaning_s=1.0,
        )
        for _ in range(20):
            ward.tick()
        self.assertTrue(ward.monitors[0].sensor_drift)
        ward.discharge(0)
        ward.tick()
        # A new patient in the bed starts from a clean sensor.
        ward.admit(0, profile="stable")
        self.assertEqual(ward.monitors[0].sensor_drift, {})
        # The drift event is still active, so the new patient's
        # sensor starts drifting again from zero on the next tick
        # — the sensor is still broken, only the patient changed.
        self.assertEqual(
            ward.tick()["beds"][0]["sensor_drift"],
            {"heart_rate": 0.5, "spo2": -0.15},
        )

    def test_sensor_drift_summary_and_endpoint(self):
        ward = self._drift_ward()
        for _ in range(70):
            snap = ward.tick()
        summary = snap["sensor_drift"]
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(
            summary["max_bias"], {"heart_rate": 30.0, "spo2": -9.0}
        )
        self.assertEqual(
            summary["beds"][0]["drift"],
            {"heart_rate": 30.0, "spo2": -9.0},
        )
        self.assertFalse(summary["beds"][1]["drifting"])
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/sensor-drift")
            self.assertEqual(status, 200)
            self.assertEqual(
                json.loads(body)["beds_drifting"], 1
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_summary_reports_drift(self):
        ward = self._drift_ward()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(70):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(summary["sensor_drift"]["beds_drifting"], 1)
        self.assertEqual(
            summary["sensor_drift"]["beds"],
            {"0": {"heart_rate": 30.0, "spo2": -9.0}},
        )
        self.assertEqual(
            summary["sensor_drift"]["max_bias"],
            {"heart_rate": 30.0, "spo2": -9.0},
        )

    def test_scenario_file_loads_and_runs(self):
        cfg = load_scenario("scenarios/sensor-drift.json")
        self.assertEqual(len(cfg["chaos"]), 1)
        self.assertEqual(cfg["chaos"][0].type, "sensor_drift")
        self.assertEqual(cfg["chaos"][0].drift, self.DRIFT)
        ward = build_ward(cfg, seed=42)
        snaps = [ward.tick() for _ in range(70)]
        self.assertEqual(snaps[69]["beds"][0]["news2"]["score"], 5)
        self.assertEqual(snaps[69]["beds"][0]["news2"]["risk"], "medium")
class TestStaffShortage(unittest.TestCase):
    # A staff shortage: one nurse calls in sick from t=10 for 30 s,
    # on a 12-bed ward rostered 3 nurses on days — so the ratio
    # goes from 1:4 (adequate, alarms acked in 30 s) to 1:6
    # (load factor 1.5, alarms acked in 45 s) for the window, then
    # back to adequate when the shift is whole again. Losing all
    # three nurses leaves the ward with no nurse at all, load
    # factor 4.0, alarms acked in 120 s.

    def _shortage_ward(self, shortage, at=10, duration=30):
        return Ward(
            beds=12,
            profiles=["stable"] * 12,
            chaos=[
                ChaosEvent(
                    "staff_shortage",
                    at=at,
                    duration=duration,
                    shortage=shortage,
                )
            ],
            seed=42,
        )

    def test_shortage_config_validation(self):
        # A shortage event needs a shortage map.
        with self.assertRaises(ValueError):
            ChaosEvent("staff_shortage", at=0, duration=10)
        with self.assertRaises(ValueError):
            ChaosEvent(
                "staff_shortage", at=0, duration=10, shortage={}
            )
        # Unknown roles, non-integer counts, negative counts,
        # and all-zero counts are all scenario bugs.
        with self.assertRaises(ValueError):
            ChaosEvent(
                "staff_shortage",
                at=0,
                duration=10,
                shortage={"porter": 1},
            )
        with self.assertRaises(ValueError):
            ChaosEvent(
                "staff_shortage",
                at=0,
                duration=10,
                shortage={"nurse": "one"},
            )
        with self.assertRaises(ValueError):
            ChaosEvent(
                "staff_shortage",
                at=0,
                duration=10,
                shortage={"nurse": -1},
            )
        with self.assertRaises(ValueError):
            ChaosEvent(
                "staff_shortage",
                at=0,
                duration=10,
                shortage={"nurse": 0},
            )
        # Zero counts are dropped, non-zero ones kept.
        ev = ChaosEvent(
            "staff_shortage",
            at=0,
            duration=10,
            shortage={"nurse": 1, "doctor": 0},
        )
        self.assertEqual(ev.shortage, {"nurse": 1})

    def test_shortage_raises_load_factor_for_its_window_only(self):
        ward = self._shortage_ward({"nurse": 1})
        snaps = [ward.tick() for _ in range(50)]
        # Before the sick call the roster is adequate.
        self.assertEqual(snaps[8]["staffing"]["load_factor"], 1.0)
        self.assertEqual(snaps[8]["staffing"]["shortage"], {})
        # During the window one nurse is down: 12 beds over
        # 2 nurses is 6 per nurse, load factor 1.5.
        self.assertEqual(snaps[19]["staffing"]["load_factor"], 1.5)
        self.assertEqual(
            snaps[19]["staffing"]["shortage"], {"nurse": 1}
        )
        self.assertEqual(
            snaps[19]["staffing"]["patients_per_nurse"], 6.0
        )
        self.assertFalse(snaps[19]["staffing"]["adequate"])
        # Once the window ends the roster is whole again.
        self.assertEqual(snaps[49]["staffing"]["load_factor"], 1.0)
        self.assertEqual(snaps[49]["staffing"]["shortage"], {})
        self.assertTrue(snaps[49]["staffing"]["adequate"])

    def test_shortage_slows_alarm_acknowledgement(self):
        ward = self._shortage_ward({"nurse": 1})
        for _ in range(10):
            ward.tick()
        # An alarm raised while the nurse is out is acked after
        # 30 s times the 1.5 load factor, not the usual 30 s.
        ward.staffing.alarm_raised(0, "tachycardia", 10.0, 12)
        self.assertEqual(
            ward.staffing._pending[0]["ack_t"], 55.0
        )
        # An alarm raised before the sick call keeps the 30 s ack.
        ward2 = self._shortage_ward({"nurse": 1})
        for _ in range(5):
            ward2.tick()
        ward2.staffing.alarm_raised(0, "tachycardia", 5.0, 12)
        self.assertEqual(
            ward2.staffing._pending[0]["ack_t"], 35.0
        )

    def test_losing_every_nurse_leaves_no_nurse_factor(self):
        ward = self._shortage_ward({"nurse": 3})
        snaps = [ward.tick() for _ in range(20)]
        # No nurse at all: the no-nurse factor of 4.0, and the
        # ratio is unmeasurable.
        self.assertEqual(snaps[19]["staffing"]["load_factor"], 4.0)
        self.assertIsNone(
            snaps[19]["staffing"]["patients_per_nurse"]
        )
        self.assertFalse(snaps[19]["staffing"]["adequate"])

    def test_overlapping_shortages_add_up(self):
        ward = Ward(
            beds=12,
            profiles=["stable"] * 12,
            chaos=[
                ChaosEvent(
                    "staff_shortage",
                    at=10,
                    duration=30,
                    shortage={"nurse": 1},
                ),
                ChaosEvent(
                    "staff_shortage",
                    at=20,
                    duration=30,
                    shortage={"nurse": 1, "doctor": 1},
                ),
            ],
            seed=42,
        )
        snaps = [ward.tick() for _ in range(30)]
        # One sick call at first, two once the second starts —
        # and the lost doctor is recorded even though only the
        # lost nurses slow the care.
        self.assertEqual(
            snaps[14]["staffing"]["shortage"], {"nurse": 1}
        )
        self.assertEqual(
            snaps[24]["staffing"]["shortage"],
            {"nurse": 2, "doctor": 1},
        )
        self.assertEqual(snaps[24]["staffing"]["load_factor"], 3.0)

    def test_shortage_summary_and_endpoint(self):
        ward = self._shortage_ward({"nurse": 1})
        for _ in range(20):
            snap = ward.tick()
        self.assertEqual(snap["staffing"]["shortage"], {"nurse": 1})
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/staffing")
            self.assertEqual(status, 200)
            self.assertEqual(
                json.loads(body)["shortage"], {"nurse": 1}
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_summary_reports_shortage(self):
        ward = self._shortage_ward({"nurse": 1})
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(20):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(summary["staffing"]["shortage"], {"nurse": 1})
        self.assertEqual(summary["staffing"]["load_factor"], 1.5)

    def test_scenario_file_loads_and_runs(self):
        cfg = load_scenario("scenarios/staff-shortage.json")
        self.assertEqual(len(cfg["chaos"]), 2)
        shortage = [e for e in cfg["chaos"] if e.type == "staff_shortage"]
        self.assertEqual(len(shortage), 1)
        self.assertEqual(shortage[0].shortage, {"nurse": 1})
        ward = build_ward(cfg, seed=42)
        snaps = [ward.tick() for _ in range(70)]
        # The alarm storm raises 15 alarms while the nurse is
        # out, every one of them acked 45 s after it raised —
        # 30 s times the 1.5 load factor — against 30 s with a
        # full roster.
        staffing = snaps[69]["staffing"]
        self.assertEqual(staffing["alarms"]["raised"], 15)
        self.assertEqual(staffing["alarms"]["acked"], 15)
        self.assertEqual(
            staffing["alarms"]["mean_time_to_ack_s"], 45.0
        )
        self.assertEqual(snaps[19]["staffing"]["load_factor"], 1.5)
        self.assertEqual(snaps[69]["staffing"]["load_factor"], 1.0)


class TestBedBlocker(unittest.TestCase):
    # A bed blocker: a bed out of use for a window — awaiting a
    # porter, an isolation clean, or an equipment fault — so it
    # cannot take a new admission and its patient cannot be
    # discharged until the block clears. A discharge attempted
    # while blocked is held and goes through the tick the block
    # ends, with the wait recorded as a discharge delay.

    def _blocker_ward(self, bed=0, at=5, duration=20, reason="porter", **kwargs):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "bed_blocker",
                    at=at,
                    duration=duration,
                    bed=bed,
                    reason=reason,
                )
            ],
            seed=42,
            **kwargs,
        )

    def test_block_reason_validation(self):
        # A bed-blocker event needs a reason.
        with self.assertRaises(ValueError):
            ChaosEvent("bed_blocker", at=0, duration=10, bed=0)
        # Only the known reasons are valid.
        with self.assertRaises(ValueError):
            ChaosEvent(
                "bed_blocker",
                at=0,
                duration=10,
                bed=0,
                reason="waiting_for_bed",
            )
        for reason in ("porter", "isolation_clean", "equipment_fault"):
            ev = ChaosEvent(
                "bed_blocker",
                at=0,
                duration=10,
                bed=0,
                reason=reason,
            )
            self.assertEqual(ev.reason, reason)

    def test_blocked_discharge_held_until_block_clears(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "bed_blocker",
                    at=5,
                    duration=20,
                    bed=0,
                    reason="porter",
                ),
                ChaosEvent("discharge", at=10, bed=0),
            ],
            cleaning_s=10,
            seed=42,
        )
        snaps = [ward.tick() for _ in range(15)]
        # The discharge is attempted at 10 s, while the bed is
        # blocked awaiting a porter: the patient stays in the
        # bed, still monitored, and the hold is recorded.
        self.assertTrue(snaps[9]["beds"][0]["online"])
        self.assertEqual(snaps[9]["bed_blocker"]["beds_blocked"], 1)
        self.assertEqual(
            snaps[9]["bed_blocker"]["beds"][0]["reason"], "porter"
        )
        self.assertEqual(
            snaps[9]["bed_blocker"]["beds"][0]["blocked_until"], 25.0
        )
        self.assertEqual(
            snaps[9]["bed_blocker"]["discharges_pending"], 1
        )
        self.assertEqual(snaps[9]["bed_blocker"]["discharges_held"], 1)
        # A second discharge attempt during the same block does
        # not restart the clock or count the hold twice.
        ward.discharge(0)
        self.assertEqual(ward.bed_blocker_held, 1)
        self.assertTrue(snaps[14]["beds"][0]["online"])
        self.assertEqual(
            snaps[14]["bed_blocker"]["discharges_pending"], 1
        )
        snaps += [ward.tick() for _ in range(15)]
        # The block ends at 25 s: the discharge goes through on
        # that tick, and the 15 s wait is a discharge delay.
        self.assertEqual(
            snaps[24]["turnover"]["beds"][0]["state"], "cleaning"
        )
        self.assertEqual(
            snaps[24]["bed_blocker"]["discharges_pending"], 0
        )
        self.assertEqual(snaps[24]["bed_blocker"]["discharges_held"], 1)
        self.assertEqual(
            snaps[24]["turnover"]["total_discharge_delay_s"], 15.0
        )
        self.assertEqual(snaps[29]["bed_blocker"]["beds_blocked"], 0)

    def test_blocked_bed_refuses_admission(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent("discharge", at=0, bed=1),
                ChaosEvent(
                    "bed_blocker",
                    at=0,
                    duration=10,
                    bed=1,
                    reason="equipment_fault",
                ),
            ],
            cleaning_s=1,
            seed=42,
        )
        for _ in range(2):
            ward.tick()
        # Cleaning finished at 1 s, but the bed is blocked until
        # 10 s: it reports "blocked", not "available", and an
        # admission is refused.
        self.assertEqual(
            ward.turnover_summary()["beds"][1]["state"], "blocked"
        )
        self.assertTrue(ward.turnover_summary()["beds"][1]["blocked"])
        self.assertEqual(
            ward.turnover_summary()["beds"][1]["blocked_reason"],
            "equipment_fault",
        )
        self.assertEqual(ward.turnover_summary()["blocked"], 1)
        with self.assertRaises(ValueError):
            ward.admit(1)
        for _ in range(8):
            ward.tick()
        # The block cleared at 10 s: the bed is available again
        # and takes a patient.
        self.assertEqual(
            ward.turnover_summary()["beds"][1]["state"], "available"
        )
        ward.admit(1)
        self.assertTrue(ward.monitors[1].admitted)

    def test_timeline_admission_skips_blocked_bed(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "bed_blocker",
                    at=5,
                    duration=15,
                    bed=1,
                    reason="porter",
                )
            ],
            timeline=Timeline(
                [
                    TimelinePhase(0, 1, ramp_s=0),
                    TimelinePhase(10, 2, ramp_s=0),
                ]
            ),
            seed=42,
        )
        snaps = [ward.tick() for _ in range(25)]
        # Bed 1 is due at 10 s but blocked until 20 s, so the
        # timeline does not admit it early.
        self.assertFalse(snaps[14]["beds"][1].get("admitted", True))
        # Once the block clears the bed comes online.
        self.assertTrue(snaps[19]["beds"][1]["online"])
        self.assertTrue(snaps[24]["beds"][1]["online"])

    def test_planned_discharge_delayed_by_block(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "bed_blocker",
                    at=5,
                    duration=20,
                    bed=0,
                    reason="porter",
                )
            ],
            discharge_planning={
                "lead_time_s": 5,
                "orders": [{"bed": 0, "at": 5}],
            },
            cleaning_s=10,
            seed=42,
        )
        snaps = [ward.tick() for _ in range(30)]
        # The order is due at 10 s, while the bed is blocked:
        # it waits, marked delayed, not cancelled.
        self.assertEqual(
            snaps[14]["discharge"]["orders"][0]["status"], "delayed"
        )
        # The block ends at 25 s: the order completes then, 15 s
        # late, and the delay is recorded on the order and in
        # the ward totals.
        order = snaps[29]["discharge"]["orders"][0]
        self.assertEqual(order["status"], "discharged")
        self.assertEqual(order["actual_t"], 25.0)
        self.assertEqual(order["delay_s"], 15.0)
        self.assertEqual(snaps[29]["discharge"]["discharged"], 1)
        self.assertEqual(snaps[29]["discharge"]["delayed"], 1)
        self.assertEqual(snaps[29]["discharge"]["total_delay_s"], 15.0)

    def test_blocker_summary_and_endpoint(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "bed_blocker",
                    at=5,
                    duration=20,
                    bed=0,
                    reason="porter",
                ),
                ChaosEvent("discharge", at=10, bed=0),
            ],
            cleaning_s=10,
            seed=42,
        )
        for _ in range(15):
            snap = ward.tick()
        self.assertEqual(snap["bed_blocker"]["beds_blocked"], 1)
        self.assertEqual(
            snap["bed_blocker"]["beds"][0]["reason"], "porter"
        )
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/bed-blocker")
            self.assertEqual(status, 200)
            self.assertEqual(
                json.loads(body)["beds_blocked"], 1
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_summary_reports_blocker(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "bed_blocker",
                    at=5,
                    duration=20,
                    bed=0,
                    reason="porter",
                ),
                ChaosEvent("discharge", at=10, bed=0),
            ],
            cleaning_s=10,
            seed=42,
        )
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(15):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(summary["bed_blocker"]["beds_blocked"], 1)
        self.assertEqual(
            summary["bed_blocker"]["beds"], {"0": "porter"}
        )
        self.assertEqual(summary["bed_blocker"]["discharges_pending"], 1)
        self.assertEqual(summary["bed_blocker"]["discharges_held"], 1)
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(15):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(summary["bed_blocker"]["beds_blocked"], 0)
        self.assertEqual(summary["bed_blocker"]["beds"], {})
        self.assertEqual(summary["bed_blocker"]["discharges_held"], 1)

    def test_scenario_file_loads_and_runs(self):
        cfg = load_scenario("scenarios/bed-blocker.json")
        blockers = [e for e in cfg["chaos"] if e.type == "bed_blocker"]
        self.assertEqual(len(blockers), 2)
        self.assertEqual(
            {e.reason for e in blockers},
            {"porter", "isolation_clean"},
        )
        ward = build_ward(cfg, seed=42)
        snaps = [ward.tick() for _ in range(40)]
        # Bed 3 finishes cleaning at 15 s but is blocked for an
        # isolation clean until 30 s, so the waiting triage
        # patient skips it and takes bed 2 when it frees at 20 s
        # instead, after waiting 20 s.
        self.assertEqual(snaps[14]["turnover"]["beds"][3]["state"], "blocked")
        self.assertEqual(snaps[19]["bed_blocker"]["beds_blocked"], 2)
        self.assertEqual(snaps[19]["triage"]["admitted"], 1)
        self.assertEqual(snaps[19]["triage"]["mean_wait_s"], 20.0)
        # Bed 1's discharge was held from 10 s until its porter
        # block ended at 25 s: 15 s of delay, then cleaning.
        self.assertEqual(
            snaps[24]["turnover"]["total_discharge_delay_s"], 15.0
        )
        self.assertEqual(snaps[24]["bed_blocker"]["discharges_held"], 1)
        self.assertEqual(snaps[24]["bed_blocker"]["discharges_pending"], 0)
        # By 40 s both blocks have cleared and both beds are free.
        self.assertEqual(snaps[39]["bed_blocker"]["beds_blocked"], 0)
        self.assertEqual(snaps[39]["turnover"]["available"], 2)
        self.assertEqual(snaps[39]["turnover"]["total_turnovers"], 3)


class TestOxygenOutage(unittest.TestCase):
    # An oxygen outage: the ward's oxygen supply fails from t=5
    # for 30 s, so the patient on oxygen loses 0.5 SpO2 points a
    # second down to a floor of 82, while the patient not on
    # oxygen — same profile, same ward — is untouched. The
    # desaturation is real, not a sensor error: the low_spo2
    # alarm raises, the NEWS2 score climbs, and the bed stops
    # being discharge-ready. Once the supply returns the patient
    # recovers at 1.0 points a second.
    OXYGEN = {"rate": 0.5, "floor": 82.0, "recovery_rate": 1.0}

    def _outage_ward(self):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            oxygen=[True, False],
            chaos=[
                ChaosEvent(
                    "oxygen_outage",
                    at=5,
                    duration=30,
                    bed=0,
                    oxygen=self.OXYGEN,
                )
            ],
            seed=42,
            discharge_readiness={"stable_window_s": 5},
        )

    def test_oxygen_config_validation(self):
        # An oxygen-outage event needs an oxygen config.
        with self.assertRaises(ValueError):
            ChaosEvent("oxygen_outage", at=0, duration=10, bed=0)
        with self.assertRaises(ValueError):
            ChaosEvent(
                "oxygen_outage",
                at=0,
                duration=10,
                bed=0,
                oxygen="fast",
            )
        # The fall rate is required and must be positive.
        with self.assertRaises(ValueError):
            ChaosEvent(
                "oxygen_outage",
                at=0,
                duration=10,
                bed=0,
                oxygen={},
            )
        for bad_rate in (0, -0.5, "fast", True, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                ChaosEvent(
                    "oxygen_outage",
                    at=0,
                    duration=10,
                    bed=0,
                    oxygen={"rate": bad_rate},
                )
        # The floor must sit inside the plausible SpO2 envelope.
        for bad_floor in (69.9, 100.1, "low"):
            with self.assertRaises(ValueError):
                ChaosEvent(
                    "oxygen_outage",
                    at=0,
                    duration=10,
                    bed=0,
                    oxygen={"rate": 0.5, "floor": bad_floor},
                )
        # The recovery rate must be positive too.
        with self.assertRaises(ValueError):
            ChaosEvent(
                "oxygen_outage",
                at=0,
                duration=10,
                bed=0,
                oxygen={"rate": 0.5, "recovery_rate": 0},
            )
        # Defaults: the floor is 82.0 and recovery runs at the
        # fall rate unless told otherwise.
        ev = ChaosEvent(
            "oxygen_outage",
            at=0,
            duration=10,
            bed=0,
            oxygen={"rate": 0.5},
        )
        self.assertEqual(
            ev.oxygen,
            {"rate": 0.5, "floor": 82.0, "recovery_rate": 0.5},
        )
        ev = ChaosEvent(
            "oxygen_outage",
            at=0,
            duration=10,
            bed=0,
            oxygen=self.OXYGEN,
        )
        self.assertEqual(ev.oxygen, self.OXYGEN)

    def test_only_patients_on_oxygen_desaturate(self):
        ward = self._outage_ward()
        snaps = [ward.tick() for _ in range(35)]
        first = snaps[0]["beds"][0]
        self.assertEqual(first["oxygen_deficit"], 0.0)
        self.assertEqual(first["news2"]["score"], 2)
        # The deficit ramps exactly: 0.5 points a tick from t=5.
        deficits = [
            snaps[i]["beds"][0]["oxygen_deficit"]
            for i in (4, 9, 14, 19, 24, 29)
        ]
        self.assertEqual(
            deficits, [0.5, 3.0, 5.5, 8.0, 10.5, 13.0]
        )
        # The reported SpO2 falls with the deficit, not the walk:
        # at 30 s the patient reads 84.1 while the control bed
        # reads 98.08.
        self.assertEqual(snaps[29]["beds"][0]["spo2"], 84.1)
        self.assertEqual(snaps[29]["beds"][1]["spo2"], 98.08)
        # The control bed — same profile, no oxygen — never
        # desaturates at all.
        self.assertTrue(
            all(
                s["beds"][1]["oxygen_deficit"] == 0.0 for s in snaps
            )
        )
        self.assertEqual(snaps[29]["beds"][1]["news2"]["score"], 0)

    def test_desaturation_raises_alarm_and_news2(self):
        ward = self._outage_ward()
        snaps = [ward.tick() for _ in range(70)]
        # The reported SpO2 crossed 90 at 15 s, raising a
        # low_spo2 alarm — and the bed stopped being
        # discharge-ready on the same tick, after flagging ready
        # at 5 s.
        monitor = ward.monitors[0]
        self.assertEqual(
            monitor.alarm_history[0]["alarm"], "low_spo2"
        )
        self.assertEqual(
            monitor.alarm_history[0]["raised_t"], 15.0
        )
        self.assertEqual(
            [(e["ready"], e["ready_t"]) for e in monitor.readiness_history],
            [(True, 5.0), (False, 15.0), (True, 47.0)],
        )
        # The NEWS2 score climbs with the fall instead of
        # jumping: 3 (medium) at the end of the outage.
        self.assertEqual(snaps[33]["beds"][0]["news2"]["score"], 3)
        self.assertEqual(snaps[33]["beds"][0]["news2"]["risk"], "medium")
        self.assertEqual(
            [
                (e["raised_t"], e["peak_score"], e["peak_risk"])
                for e in monitor.escalation_history
                if e["raised_t"] < 40.0
            ],
            [(32.0, 3, "medium")],
        )

    def test_deficit_never_pushes_spo2_below_floor(self):
        ward = Ward(
            beds=1,
            profiles=["hypoxic"],
            oxygen=[True],
            chaos=[
                ChaosEvent(
                    "oxygen_outage",
                    at=0,
                    duration=60,
                    oxygen={
                        "rate": 2.0,
                        "floor": 82.0,
                        "recovery_rate": 1.0,
                    },
                )
            ],
            seed=7,
        )
        snaps = [ward.tick() for _ in range(20)]
        # A hypoxic patient starts near 89, so a 2.0/s fall
        # reaches the floor in four ticks — and stays there,
        # however long the outage runs.
        self.assertEqual(
            min(s["beds"][0]["spo2"] for s in snaps), 82.0
        )
        self.assertTrue(
            all(s["beds"][0]["spo2"] >= 82.0 for s in snaps)
        )
        # The stored deficit is capped by the floor too: it
        # never grows past the room between the walked SpO2 and
        # 82.
        self.assertEqual(
            [s["beds"][0]["oxygen_deficit"] for s in snaps[:4]],
            [2.0, 4.0, 6.0, 7.39],
        )

    def test_deficit_recovers_after_outage(self):
        ward = self._outage_ward()
        snaps = [ward.tick() for _ in range(70)]
        # The outage ends at 35 s: the deficit peaked at 14.79
        # (capped by the floor) and recovers at 1.0 a second.
        self.assertEqual(
            snaps[33]["oxygen_outage"]["max_deficit"], 14.79
        )
        self.assertEqual(
            snaps[33]["oxygen_outage"]["beds_desaturating"], 1
        )
        deficits = [
            snaps[i]["beds"][0]["oxygen_deficit"]
            for i in (34, 39, 44, 49)
        ]
        self.assertEqual(deficits, [13.79, 8.79, 3.79, 0.0])
        # Fully recovered by 50 s: no bed desaturating, no deficit.
        self.assertEqual(
            snaps[69]["oxygen_outage"]["beds_desaturating"], 0
        )
        self.assertEqual(snaps[69]["oxygen_outage"]["max_deficit"], 0.0)
        self.assertFalse(
            snaps[69]["oxygen_outage"]["beds"][0]["desaturating"]
        )

    def test_deficit_is_deterministic(self):
        snaps_a = [self._outage_ward().tick() for _ in range(70)]
        snaps_b = [self._outage_ward().tick() for _ in range(70)]
        self.assertEqual(snaps_a, snaps_b)

    def test_deficit_resets_on_new_admission(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            oxygen=[True, False],
            chaos=[
                ChaosEvent(
                    "oxygen_outage",
                    at=5,
                    duration=30,
                    bed=0,
                    oxygen=self.OXYGEN,
                )
            ],
            seed=42,
            cleaning_s=1.0,
        )
        for _ in range(20):
            ward.tick()
        self.assertTrue(ward.monitors[0].oxygen_deficit > 0)
        ward.discharge(0)
        ward.tick()
        # A new patient in the bed starts fully saturated.
        ward.admit(0, profile="stable", on_oxygen=True)
        self.assertEqual(ward.monitors[0].oxygen_deficit, 0.0)
        # The outage is still active, so the new patient starts
        # desaturating again from zero on the next tick — the
        # supply is still down, only the patient changed.
        self.assertEqual(
            ward.tick()["beds"][0]["oxygen_deficit"], 0.5
        )

    def test_oxygen_outage_summary_and_endpoint(self):
        ward = self._outage_ward()
        snaps = [ward.tick() for _ in range(35)]
        summary = snaps[34]["oxygen_outage"]
        self.assertEqual(summary["beds_on_oxygen"], 1)
        self.assertEqual(summary["beds_desaturating"], 1)
        self.assertEqual(summary["max_deficit"], 13.79)
        self.assertFalse(summary["beds"][0]["outage_active"])
        self.assertIsNone(summary["beds"][0]["outage_until"])
        # One tick earlier the outage was still active.
        self.assertTrue(snaps[33]["oxygen_outage"]["beds"][0]["outage_active"])
        self.assertEqual(
            snaps[33]["oxygen_outage"]["beds"][0]["outage_until"], 35.0
        )
        self.assertFalse(
            snaps[33]["oxygen_outage"]["beds"][1]["desaturating"]
        )
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/oxygen-outage")
            self.assertEqual(status, 200)
            self.assertEqual(
                json.loads(body)["beds_desaturating"], 1
            )
            self.assertEqual(
                json.loads(body)["max_deficit"], 13.79
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_summary_reports_oxygen_outage(self):
        ward = self._outage_ward()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(35):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(summary["oxygen_outage"]["beds_on_oxygen"], 1)
        self.assertEqual(
            summary["oxygen_outage"]["beds_desaturating"], 1
        )
        self.assertEqual(summary["oxygen_outage"]["beds"], {"0": 13.79})
        self.assertEqual(summary["oxygen_outage"]["max_deficit"], 13.79)

    def test_scenario_file_loads_and_runs(self):
        cfg = load_scenario("scenarios/oxygen-outage.json")
        self.assertEqual(len(cfg["chaos"]), 1)
        self.assertEqual(cfg["chaos"][0].type, "oxygen_outage")
        self.assertEqual(cfg["chaos"][0].oxygen, self.OXYGEN)
        ward = build_ward(cfg, seed=42)
        snaps = [ward.tick() for _ in range(70)]
        # Ward-wide, so both oxygen beds desaturate and the
        # control bed does not; the hypoxic bed hits the floor.
        self.assertEqual(snaps[34]["beds"][0]["oxygen_deficit"], 13.84)
        self.assertEqual(snaps[34]["beds"][2]["oxygen_deficit"], 7.05)
        self.assertEqual(snaps[34]["beds"][1]["oxygen_deficit"], 0.0)
        self.assertEqual(
            min(s["beds"][2]["spo2"] for s in snaps), 82.0
        )
        self.assertEqual(
            [
                (e["alarm"], e["raised_t"])
                for e in ward.monitors[0].alarm_history
            ],
            [("low_spo2", 19.0)],
        )
        # Seeded, so a second run reproduces every tick.
        ward2 = build_ward(cfg, seed=42)
        snaps2 = [ward2.tick() for _ in range(70)]
        self.assertEqual(snaps, snaps2)


class TestOxygenOutageHooks(unittest.TestCase):
    # Oxygen-outage hooks: an outage starting, ending, or pushing
    # a patient onto the SpO2 floor fires the ward's
    # oxygen_outage_hooks — the same webhook/callback machinery
    # as the NEWS2 hooks — so something outside the ward hears
    # the supply fail and the patient hit the floor. A callback
    # can use the floor hit to escalate: the patient has hit the
    # lowest saturation the outage can push them to.
    OXYGEN = {"rate": 2.0, "floor": 82.0, "recovery_rate": 1.0}

    def _outage_ward(self, hooks=None):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            oxygen=[True, False],
            chaos=[
                ChaosEvent(
                    "oxygen_outage",
                    at=5,
                    duration=30,
                    bed=0,
                    oxygen=self.OXYGEN,
                )
            ],
            seed=42,
            discharge_readiness={"stable_window_s": 5},
            oxygen_outage_hooks=hooks,
        )

    def test_validate_oxygen_outage_hooks(self):
        hooks = validate_oxygen_outage_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "oxygen-outage")
        custom = validate_oxygen_outage_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "oxygen-outage")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_oxygen_outage_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_oxygen_outage_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_oxygen_outage_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_oxygen_outage_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_oxygen_outage_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_oxygen_outage_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the outage still starts, hits the
        # floor, and ends, and each event is recorded with no
        # hook invoked.
        ward = self._outage_ward()
        self.assertFalse(ward.oxygen_outage_hooks.configured)
        for _ in range(40):
            ward.tick()
        summary = ward.oxygen_outage_summary()
        self.assertEqual(summary["event_count"], 3)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("oxygen_outage_started", 5.0),
                ("oxygen_spo2_floor_hit", 11.0),
                ("oxygen_outage_ended", 35.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["oxygen_outage_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["oxygen_outage"]["event_count"], 3
        )

    def test_callback_hook_fires_for_start_floor_and_end(self):
        seen = []
        ward = self._outage_ward({"callback": seen.append})
        self.assertTrue(ward.oxygen_outage_hooks.configured)
        for _ in range(40):
            ward.tick()
        # Three events over the run: the outage starts at 5 s,
        # the patient hits the 82.0 floor at 11 s, and the supply
        # returns at 35 s. The patient sits on the floor from
        # 11 s until the outage ends, but the floor hit fires
        # once, not once a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("oxygen_outage_started", 5.0),
                ("oxygen_spo2_floor_hit", 11.0),
                ("oxygen_outage_ended", 35.0),
            ],
        )
        start, floor, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "oxygen_outage_started",
                "t": 5.0,
                "at": 5.0,
                "ends": 35.0,
                "duration": 30,
                "beds": [0],
                "oxygen": self.OXYGEN,
            },
        )
        self.assertEqual(
            {k: v for k, v in floor.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "oxygen_spo2_floor_hit",
                "t": 11.0,
                "bed": 0,
                "spo2": 82.0,
                "floor": 82.0,
                "deficit": 13.0,
            },
        )
        self.assertEqual(end["event"], "oxygen_outage_ended")
        self.assertEqual(end["t"], 35.0)
        self.assertEqual(end["beds"], [0])
        # Every event records the invocation.
        summary = ward.oxygen_outage_summary()
        self.assertEqual(summary["event_count"], 3)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["oxygen_outage_hooks"],
            {"configured": True, "invoked": 3, "failed": 0, "retries": 0, "delivered": 3},
        )

    def test_floor_hit_fires_again_for_a_second_outage(self):
        # Two outages on the same bed: the floor hit fires once
        # per outage — the flag clears when the deficit recovers
        # to zero, so the second outage can fire again.
        seen = []
        ward = Ward(
            beds=1,
            profiles=["stable"],
            oxygen=[True],
            chaos=[
                ChaosEvent(
                    "oxygen_outage",
                    at=5,
                    duration=10,
                    bed=0,
                    oxygen=self.OXYGEN,
                ),
                ChaosEvent(
                    "oxygen_outage",
                    at=30,
                    duration=10,
                    bed=0,
                    oxygen=self.OXYGEN,
                ),
            ],
            seed=42,
            oxygen_outage_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("oxygen_outage_started", 5.0),
                ("oxygen_spo2_floor_hit", 11.0),
                ("oxygen_outage_ended", 15.0),
                ("oxygen_outage_started", 30.0),
                ("oxygen_spo2_floor_hit", 37.0),
                ("oxygen_outage_ended", 40.0),
            ],
        )
        self.assertEqual(
            ward.oxygen_outage_summary()["oxygen_outage_hooks"],
            {"configured": True, "invoked": 6, "failed": 0, "retries": 0, "delivered": 6},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._outage_ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: outage starts, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        event = ward.oxygen_outage_summary()["events"][0]
        self.assertEqual(event["event"], "oxygen_outage_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.oxygen_outage_summary()["oxygen_outage_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._outage_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(40):
                ward.tick()
            self.assertTrue(ward.oxygen_outage_hooks.wait(timeout=5))
            self.assertEqual(len(received), 3)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("oxygen_outage_started", 5.0),
                    ("oxygen_spo2_floor_hit", 11.0),
                    ("oxygen_outage_ended", 35.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            floor = [p for p in payloads if p.get("bed") == 0][0]
            self.assertEqual(floor["spo2"], 82.0)
            self.assertEqual(floor["floor"], 82.0)
            summary = ward.oxygen_outage_summary()
            self.assertEqual(
                summary["oxygen_outage_hooks"],
                {"configured": True, "invoked": 3, "failed": 0, "retries": 0, "delivered": 3},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_oxygen_outage_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "oxygen-outage-hooks.json"
            )
        )
        self.assertTrue(cfg["oxygen_outage_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["oxygen_outage_hooks"] = (
                validate_oxygen_outage_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(70):
                    snap = ward.tick()
            self.assertTrue(ward.oxygen_outage_hooks.wait(timeout=5))
            # Four events over the run: the supply fails at 5 s,
            # the hypoxic bed hits the floor at 21 s, the stable
            # bed hits it at 34 s, and the supply returns at 35 s.
            # The deliveries run in separate daemon threads, so
            # their arrival order at the stub is not guaranteed
            # — sort by event time before asserting.
            self.assertEqual(len(received), 4)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("oxygen_outage_started", 5.0, None),
                    ("oxygen_spo2_floor_hit", 21.0, 2),
                    ("oxygen_spo2_floor_hit", 34.0, 0),
                    ("oxygen_outage_ended", 35.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["oxygen_outage"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.oxygen_outage_summary()
            self.assertEqual(summary["event_count"], 4)
            self.assertEqual(
                summary["oxygen_outage_hooks"],
                {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["oxygen_outage"]["event_count"], 4)
            self.assertTrue(
                run["oxygen_outage"]["oxygen_outage_hooks"]["configured"]
            )
            self.assertEqual(
                run["oxygen_outage"]["oxygen_outage_hooks"]["invoked"], 4
            )
        finally:
            server.shutdown()
            server.server_close()


class TestPowerOutageHooks(unittest.TestCase):
    # Power-outage hooks: an outage starting or ending fires the
    # ward's power_outage_hooks — the same webhook/callback
    # machinery as the NEWS2 hooks — so something outside the
    # ward hears the mains fail and return. A callback can use
    # the start to escalate: the monitors are on borrowed
    # battery time, and the ward is about to go blind.
    POWER = {"battery_s": 10.0, "reboot_s": 5.0}

    def _outage_ward(self, hooks=None):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "power_outage",
                    at=5,
                    duration=30,
                    bed=0,
                    power=self.POWER,
                )
            ],
            seed=42,
            discharge_readiness={"stable_window_s": 5},
            power_outage_hooks=hooks,
        )

    def test_validate_power_outage_hooks(self):
        hooks = validate_power_outage_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "power-outage")
        custom = validate_power_outage_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "power-outage")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_power_outage_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_power_outage_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_power_outage_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_power_outage_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_power_outage_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_power_outage_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the outage still starts and ends,
        # and each event is recorded with no hook invoked.
        ward = self._outage_ward()
        self.assertFalse(ward.power_outage_hooks.configured)
        for _ in range(40):
            ward.tick()
        summary = ward.power_outage_summary()
        self.assertEqual(summary["event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("power_outage_started", 5.0),
                ("power_outage_ended", 35.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["power_outage_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["power_outage"]["event_count"], 2
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._outage_ward({"callback": seen.append})
        self.assertTrue(ward.power_outage_hooks.configured)
        for _ in range(40):
            ward.tick()
        # Two events over the run: the mains fails at 5 s and
        # returns at 35 s. The monitors sit dark from 15 s
        # until the reboot finishes, but the outage itself fires
        # once on start and once on end, not once a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("power_outage_started", 5.0),
                ("power_outage_ended", 35.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "power_outage_started",
                "t": 5.0,
                "at": 5.0,
                "ends": 35.0,
                "duration": 30,
                "beds": [0],
                "power": self.POWER,
            },
        )
        self.assertEqual(end["event"], "power_outage_ended")
        self.assertEqual(end["t"], 35.0)
        self.assertEqual(end["beds"], [0])
        # Every event records the invocation.
        summary = ward.power_outage_summary()
        self.assertEqual(summary["event_count"], 2)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["power_outage_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )

    def test_start_and_end_fire_again_for_a_second_outage(self):
        # Two outages on the same bed: the start and the end
        # fire once per outage — the engine tracks each event
        # separately, so the second outage fires again.
        seen = []
        ward = Ward(
            beds=1,
            profiles=["stable"],
            chaos=[
                ChaosEvent(
                    "power_outage",
                    at=5,
                    duration=10,
                    bed=0,
                    power=self.POWER,
                ),
                ChaosEvent(
                    "power_outage",
                    at=30,
                    duration=10,
                    bed=0,
                    power=self.POWER,
                ),
            ],
            seed=42,
            power_outage_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("power_outage_started", 5.0),
                ("power_outage_ended", 15.0),
                ("power_outage_started", 30.0),
                ("power_outage_ended", 40.0),
            ],
        )
        self.assertEqual(
            ward.power_outage_summary()["power_outage_hooks"],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._outage_ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: outage starts, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        event = ward.power_outage_summary()["events"][0]
        self.assertEqual(event["event"], "power_outage_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.power_outage_summary()["power_outage_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._outage_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(40):
                ward.tick()
            self.assertTrue(ward.power_outage_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("power_outage_started", 5.0),
                    ("power_outage_ended", 35.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "power_outage_started"][0]
            self.assertEqual(start["power"], self.POWER)
            self.assertEqual(start["beds"], [0])
            summary = ward.power_outage_summary()
            self.assertEqual(
                summary["power_outage_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_power_outage_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "power-outage-hooks.json"
            )
        )
        self.assertTrue(cfg["power_outage_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["power_outage_hooks"] = (
                validate_power_outage_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(70):
                    snap = ward.tick()
            self.assertTrue(ward.power_outage_hooks.wait(timeout=5))
            # Two events over the run: the mains fails at 5 s
            # and returns at 35 s. The deliveries run in
            # separate daemon threads, so their arrival order at
            # the stub is not guaranteed — sort by event time
            # before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("power_outage_started", 5.0, None),
                    ("power_outage_ended", 35.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["power_outage"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.power_outage_summary()
            self.assertEqual(summary["event_count"], 2)
            self.assertEqual(
                summary["power_outage_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["power_outage"]["event_count"], 2)
            self.assertTrue(
                run["power_outage"]["power_outage_hooks"]["configured"]
            )
            self.assertEqual(
                run["power_outage"]["power_outage_hooks"]["invoked"], 2
            )
        finally:
            server.shutdown()
            server.server_close()


class TestSensorDriftHooks(unittest.TestCase):
    # Sensor-drift hooks: a drift event starting or ending fires
    # the ward's sensor_drift_hooks — the same webhook/callback
    # machinery as the NEWS2 hooks — so something outside the
    # ward hears a sensor start miscalibrating and the drift
    # window close. A callback can use the start to escalate:
    # the readings are about to creep away from the patient's
    # true vitals, and the NEWS2 score will climb one point at
    # a time instead of jumping.
    DRIFT = {"spo2": -0.15, "heart_rate": 0.5}

    def _drift_ward(self, hooks=None):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "sensor_drift",
                    at=5,
                    duration=60,
                    bed=0,
                    drift=self.DRIFT,
                )
            ],
            seed=42,
            discharge_readiness={"stable_window_s": 5},
            sensor_drift_hooks=hooks,
        )

    def test_validate_sensor_drift_hooks(self):
        hooks = validate_sensor_drift_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "sensor-drift")
        custom = validate_sensor_drift_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "sensor-drift")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_sensor_drift_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_sensor_drift_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_sensor_drift_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_sensor_drift_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_sensor_drift_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_sensor_drift_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the drift still starts and ends,
        # and each event is recorded with no hook invoked.
        ward = self._drift_ward()
        self.assertFalse(ward.sensor_drift_hooks.configured)
        for _ in range(70):
            ward.tick()
        summary = ward.sensor_drift_summary()
        self.assertEqual(summary["event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("sensor_drift_started", 5.0),
                ("sensor_drift_ended", 65.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["sensor_drift_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["sensor_drift"]["event_count"], 2
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._drift_ward({"callback": seen.append})
        self.assertTrue(ward.sensor_drift_hooks.configured)
        for _ in range(70):
            ward.tick()
        # Two events over the run: the sensor starts drifting
        # at 5 s and the drift window closes at 65 s. The bias
        # keeps growing for the whole window, but the drift
        # itself fires once on start and once on end, not once
        # a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("sensor_drift_started", 5.0),
                ("sensor_drift_ended", 65.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "sensor_drift_started",
                "t": 5.0,
                "at": 5.0,
                "ends": 65.0,
                "duration": 60,
                "beds": [0],
                "drift": self.DRIFT,
            },
        )
        self.assertEqual(end["event"], "sensor_drift_ended")
        self.assertEqual(end["t"], 65.0)
        self.assertEqual(end["beds"], [0])
        # Every event records the invocation.
        summary = ward.sensor_drift_summary()
        self.assertEqual(summary["event_count"], 2)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["sensor_drift_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )

    def test_start_and_end_fire_again_for_a_second_drift(self):
        # Two drifts on the same bed: the start and the end
        # fire once per drift — the engine tracks each event
        # separately, so the second drift fires again.
        seen = []
        ward = Ward(
            beds=1,
            profiles=["stable"],
            chaos=[
                ChaosEvent(
                    "sensor_drift",
                    at=5,
                    duration=10,
                    bed=0,
                    drift=self.DRIFT,
                ),
                ChaosEvent(
                    "sensor_drift",
                    at=30,
                    duration=10,
                    bed=0,
                    drift=self.DRIFT,
                ),
            ],
            seed=42,
            sensor_drift_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("sensor_drift_started", 5.0),
                ("sensor_drift_ended", 15.0),
                ("sensor_drift_started", 30.0),
                ("sensor_drift_ended", 40.0),
            ],
        )
        self.assertEqual(
            ward.sensor_drift_summary()["sensor_drift_hooks"],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._drift_ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: drift starts, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        event = ward.sensor_drift_summary()["events"][0]
        self.assertEqual(event["event"], "sensor_drift_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.sensor_drift_summary()["sensor_drift_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._drift_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(70):
                ward.tick()
            self.assertTrue(ward.sensor_drift_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("sensor_drift_started", 5.0),
                    ("sensor_drift_ended", 65.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "sensor_drift_started"][0]
            self.assertEqual(start["drift"], self.DRIFT)
            self.assertEqual(start["beds"], [0])
            summary = ward.sensor_drift_summary()
            self.assertEqual(
                summary["sensor_drift_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_sensor_drift_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "sensor-drift-hooks.json"
            )
        )
        self.assertTrue(cfg["sensor_drift_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["sensor_drift_hooks"] = (
                validate_sensor_drift_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(70):
                    snap = ward.tick()
            self.assertTrue(ward.sensor_drift_hooks.wait(timeout=5))
            # Two events over the run: the sensor starts
            # drifting at 5 s and the drift window closes at
            # 65 s. The deliveries run in separate daemon
            # threads, so their arrival order at the stub is
            # not guaranteed — sort by event time before
            # asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("sensor_drift_started", 5.0, None),
                    ("sensor_drift_ended", 65.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["sensor_drift"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.sensor_drift_summary()
            self.assertEqual(summary["event_count"], 2)
            self.assertEqual(
                summary["sensor_drift_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["sensor_drift"]["event_count"], 2)
            self.assertTrue(
                run["sensor_drift"]["sensor_drift_hooks"]["configured"]
            )
            self.assertEqual(
                run["sensor_drift"]["sensor_drift_hooks"]["invoked"], 2
            )
        finally:
            server.shutdown()
            server.server_close()


class TestBedBlockerHooks(unittest.TestCase):
    # Bed-blocker hooks: a block starting or ending fires the
    # ward's bed_blocker_hooks — the same webhook/callback
    # machinery as the NEWS2 hooks — so something outside the
    # ward hears a bed go out of use and come back. A callback
    # can use the start to escalate: the bed cannot take a new
    # admission and its patient cannot be discharged until the
    # block clears, so the ward is about to hold a discharge
    # and turn a patient away from a bed that looks free.
    BLOCKS = [
        ChaosEvent(
            "bed_blocker", at=5, duration=20, bed=1, reason="porter"
        ),
        ChaosEvent("discharge", at=10, bed=1),
        ChaosEvent("discharge", at=10, bed=2),
        ChaosEvent("discharge", at=5, bed=3),
        ChaosEvent(
            "bed_blocker",
            at=12,
            duration=18,
            bed=3,
            reason="isolation_clean",
        ),
    ]

    def _blocker_ward(self, hooks=None):
        return Ward(
            beds=4,
            profiles=["stable", "stable", "stable", "stable"],
            chaos=list(self.BLOCKS),
            cleaning_s=10,
            triage={
                "capacity": 5,
                "arrivals": [
                    {"at": 0, "acuity": 1, "profile": "stable"}
                ],
            },
            seed=42,
            bed_blocker_hooks=hooks,
        )

    def test_validate_bed_blocker_hooks(self):
        hooks = validate_bed_blocker_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "bed-blocker")
        custom = validate_bed_blocker_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "bed-blocker")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_bed_blocker_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_bed_blocker_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_bed_blocker_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_bed_blocker_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_bed_blocker_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_bed_blocker_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the blocks still start and end,
        # and each event is recorded with no hook invoked.
        ward = self._blocker_ward()
        self.assertFalse(ward.bed_blocker_hooks.configured)
        for _ in range(40):
            ward.tick()
        summary = ward.bed_blocker_summary()
        self.assertEqual(summary["event_count"], 4)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("bed_blocker_started", 5.0),
                ("bed_blocker_started", 12.0),
                ("bed_blocker_ended", 25.0),
                ("bed_blocker_ended", 30.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["bed_blocker_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["bed_blocker"]["event_count"], 4
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._blocker_ward({"callback": seen.append})
        self.assertTrue(ward.bed_blocker_hooks.configured)
        for _ in range(40):
            ward.tick()
        # Four events over the run: bed 1 blocks at 5 s and
        # comes back at 25 s, bed 3 blocks at 12 s and comes
        # back at 30 s. A bed blocked for twenty ticks fires
        # once on start and once on end, not once a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("bed_blocker_started", 5.0),
                ("bed_blocker_started", 12.0),
                ("bed_blocker_ended", 25.0),
                ("bed_blocker_ended", 30.0),
            ],
        )
        start, _, end, _ = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "bed_blocker_started",
                "t": 5.0,
                "at": 5.0,
                "ends": 25.0,
                "duration": 20,
                "beds": [1],
                "reason": "porter",
            },
        )
        self.assertEqual(end["event"], "bed_blocker_ended")
        self.assertEqual(end["t"], 25.0)
        self.assertEqual(end["beds"], [1])
        self.assertEqual(end["reason"], "porter")
        # Every event records the invocation.
        summary = ward.bed_blocker_summary()
        self.assertEqual(summary["event_count"], 4)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["bed_blocker_hooks"],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_start_and_end_fire_again_for_a_second_block(self):
        # Two blocks on the same bed: the start and the end
        # fire once per block — the engine tracks each event
        # separately, so the second block fires again.
        seen = []
        ward = Ward(
            beds=1,
            profiles=["stable"],
            chaos=[
                ChaosEvent(
                    "bed_blocker",
                    at=5,
                    duration=10,
                    bed=0,
                    reason="porter",
                ),
                ChaosEvent(
                    "bed_blocker",
                    at=30,
                    duration=10,
                    bed=0,
                    reason="equipment_fault",
                ),
            ],
            seed=42,
            bed_blocker_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("bed_blocker_started", 5.0),
                ("bed_blocker_ended", 15.0),
                ("bed_blocker_started", 30.0),
                ("bed_blocker_ended", 40.0),
            ],
        )
        self.assertEqual(
            [p["reason"] for p in seen],
            ["porter", "porter", "equipment_fault", "equipment_fault"],
        )
        self.assertEqual(
            ward.bed_blocker_summary()["bed_blocker_hooks"],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._blocker_ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: block starts, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        event = ward.bed_blocker_summary()["events"][0]
        self.assertEqual(event["event"], "bed_blocker_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.bed_blocker_summary()["bed_blocker_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._blocker_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(40):
                ward.tick()
            self.assertTrue(ward.bed_blocker_hooks.wait(timeout=5))
            self.assertEqual(len(received), 4)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("bed_blocker_started", 5.0),
                    ("bed_blocker_started", 12.0),
                    ("bed_blocker_ended", 25.0),
                    ("bed_blocker_ended", 30.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "bed_blocker_started" and p["t"] == 5.0][0]
            self.assertEqual(start["reason"], "porter")
            self.assertEqual(start["beds"], [1])
            summary = ward.bed_blocker_summary()
            self.assertEqual(
                summary["bed_blocker_hooks"],
                {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_bed_blocker_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "bed-blocker-hooks.json"
            )
        )
        self.assertTrue(cfg["bed_blocker_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["bed_blocker_hooks"] = (
                validate_bed_blocker_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(40):
                    snap = ward.tick()
            self.assertTrue(ward.bed_blocker_hooks.wait(timeout=5))
            # Four events over the run: bed 1 blocks at 5 s and
            # comes back at 25 s, bed 3 blocks at 12 s and comes
            # back at 30 s. The deliveries run in separate daemon
            # threads, so their arrival order at the stub is
            # not guaranteed — sort by event time before
            # asserting.
            self.assertEqual(len(received), 4)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("bed_blocker_started", 5.0, None),
                    ("bed_blocker_started", 12.0, None),
                    ("bed_blocker_ended", 25.0, None),
                    ("bed_blocker_ended", 30.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["bed_blocker"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.bed_blocker_summary()
            self.assertEqual(summary["event_count"], 4)
            self.assertEqual(
                summary["bed_blocker_hooks"],
                {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["bed_blocker"]["event_count"], 4)
            self.assertTrue(
                run["bed_blocker"]["bed_blocker_hooks"]["configured"]
            )
            self.assertEqual(
                run["bed_blocker"]["bed_blocker_hooks"]["invoked"], 4
            )
        finally:
            server.shutdown()
            server.server_close()


class TestPowerOutage(unittest.TestCase):
    # A power outage: the mains fails from t=5 for 30 s, so the
    # monitor runs on battery for 10 s — still emitting readings,
    # flagged on_battery — and then goes dark until power returns
    # and it has rebooted for 5 s. The patient is untouched:
    # their vitals keep walking, unseen, and no alarm raises or
    # clears while the monitor is dark. A bed the outage does
    # not target stays on mains throughout.
    POWER = {"battery_s": 10.0, "reboot_s": 5.0}

    def _outage_ward(self):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "power_outage",
                    at=5,
                    duration=30,
                    bed=0,
                    power=self.POWER,
                )
            ],
            seed=42,
            discharge_readiness={"stable_window_s": 5},
        )

    def test_power_config_validation(self):
        # A power-outage event needs a power config.
        with self.assertRaises(ValueError):
            ChaosEvent("power_outage", at=0, duration=10, bed=0)
        with self.assertRaises(ValueError):
            ChaosEvent(
                "power_outage",
                at=0,
                duration=10,
                bed=0,
                power="mains",
            )
        # The battery backup is required and must be positive.
        with self.assertRaises(ValueError):
            ChaosEvent(
                "power_outage",
                at=0,
                duration=10,
                bed=0,
                power={},
            )
        for bad_battery in (0, -10.0, "long", True, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                ChaosEvent(
                    "power_outage",
                    at=0,
                    duration=10,
                    bed=0,
                    power={"battery_s": bad_battery},
                )
        # The reboot delay must be non-negative.
        for bad_reboot in (-1.0, "slow", float("nan")):
            with self.assertRaises(ValueError):
                ChaosEvent(
                    "power_outage",
                    at=0,
                    duration=10,
                    bed=0,
                    power={"battery_s": 10.0, "reboot_s": bad_reboot},
                )
        # Default: a monitor that went dark comes straight back
        # once power returns.
        ev = ChaosEvent(
            "power_outage",
            at=0,
            duration=10,
            bed=0,
            power={"battery_s": 10.0},
        )
        self.assertEqual(
            ev.power, {"battery_s": 10.0, "reboot_s": 0.0}
        )
        ev = ChaosEvent(
            "power_outage",
            at=0,
            duration=10,
            bed=0,
            power=self.POWER,
        )
        self.assertEqual(ev.power, self.POWER)

    def test_battery_then_dark_then_mains(self):
        ward = self._outage_ward()
        snaps = [ward.tick() for _ in range(40)]
        # On mains before the outage, on battery from t=5.
        self.assertFalse(snaps[3]["beds"][0]["on_battery"])
        self.assertTrue(snaps[4]["beds"][0]["on_battery"])
        self.assertTrue(snaps[13]["beds"][0]["on_battery"])
        # The battery dies at t=15: no reading, flagged dark.
        self.assertEqual(
            snaps[14]["beds"][0],
            {"bed": 0, "online": False, "t": 15.0, "power_dark": True},
        )
        # Dark through the rest of the outage and the reboot:
        # power returns at t=35 but the monitor is still
        # rebooting until t=40.
        self.assertFalse(snaps[33]["beds"][0]["online"])
        self.assertFalse(snaps[34]["beds"][0]["online"])
        self.assertFalse(snaps[38]["beds"][0]["online"])
        self.assertTrue(snaps[39]["beds"][0]["online"])
        self.assertFalse(snaps[39]["beds"][0]["on_battery"])
        # The control bed — same profile, not targeted — never
        # leaves the mains.
        self.assertTrue(
            all(s["beds"][1]["online"] for s in snaps)
        )
        self.assertTrue(
            all(not s["beds"][1]["on_battery"] for s in snaps)
        )
        self.assertEqual(
            snaps[39]["power_outage"]["beds"][1]["dark_ticks"], 0
        )
        # The summary tracks the outage: on battery at t=14,
        # dark at t=20, rebooting at t=35, back at t=40 with
        # 25 dark ticks behind it.
        self.assertEqual(
            snaps[13]["power_outage"]["beds_on_battery"], 1
        )
        self.assertEqual(snaps[13]["power_outage"]["beds_dark"], 0)
        self.assertEqual(snaps[19]["power_outage"]["beds_dark"], 1)
        self.assertEqual(snaps[19]["power_outage"]["dark_ticks"], 6)
        self.assertEqual(
            snaps[34]["power_outage"]["beds_rebooting"], 1
        )
        self.assertEqual(snaps[34]["power_outage"]["beds_dark"], 1)
        self.assertEqual(snaps[39]["power_outage"]["beds_dark"], 0)
        self.assertEqual(snaps[39]["power_outage"]["dark_ticks"], 25)
        # The per-bed detail: battery deadline and reboot time.
        detail = snaps[13]["power_outage"]["beds"][0]
        self.assertTrue(detail["outage_active"])
        self.assertEqual(detail["outage_until"], 35.0)
        self.assertEqual(detail["battery_until"], 15.0)
        self.assertTrue(detail["on_battery"])
        self.assertFalse(detail["dark"])
        detail = snaps[34]["power_outage"]["beds"][0]
        self.assertFalse(detail["outage_active"])
        self.assertIsNone(detail["outage_until"])
        self.assertTrue(detail["dark"])
        self.assertTrue(detail["rebooting"])
        self.assertEqual(detail["reboot_until"], 40.0)
        self.assertEqual(detail["dark_ticks"], 21)

    def test_no_reboot_delay_comes_straight_back(self):
        ward = Ward(
            beds=1,
            profiles=["stable"],
            chaos=[
                ChaosEvent(
                    "power_outage",
                    at=5,
                    duration=30,
                    power={"battery_s": 10.0},
                )
            ],
            seed=42,
        )
        snaps = [ward.tick() for _ in range(36)]
        # Dark at t=34, back on mains the tick power returns.
        self.assertFalse(snaps[33]["beds"][0]["online"])
        self.assertTrue(snaps[34]["beds"][0]["online"])
        self.assertFalse(snaps[34]["beds"][0]["on_battery"])
        self.assertEqual(
            snaps[34]["power_outage"]["beds"][0]["dark_ticks"], 20
        )

    def test_alarms_and_news2_freeze_while_dark(self):
        ward = self._outage_ward()
        snaps = [ward.tick() for _ in range(40)]
        # The NEWS2 history has a hole where the monitor was
        # dark: scored at t=14, then nothing until t=40.
        ts = [e["t"] for e in ward.monitors[0].news2_history]
        self.assertEqual(ts[:14], [float(t) for t in range(1, 15)])
        self.assertEqual(ts[14], 40.0)
        self.assertEqual(
            max(b - a for a, b in zip(ts, ts[1:])), 26.0
        )
        # And the vitals kept walking while nobody could see
        # them: the reading at t=40 is not the one from t=14.
        self.assertNotEqual(
            snaps[39]["beds"][0]["spo2"], snaps[13]["beds"][0]["spo2"]
        )

    def test_dark_is_deterministic(self):
        snaps_a = [self._outage_ward().tick() for _ in range(40)]
        snaps_b = [self._outage_ward().tick() for _ in range(40)]
        self.assertEqual(snaps_a, snaps_b)

    def test_dark_resets_on_new_admission(self):
        ward = Ward(
            beds=1,
            profiles=["stable"],
            chaos=[
                ChaosEvent(
                    "power_outage",
                    at=5,
                    duration=30,
                    power=self.POWER,
                )
            ],
            seed=42,
            cleaning_s=1.0,
        )
        for _ in range(20):
            ward.tick()
        self.assertEqual(ward.monitors[0].power_dark_ticks, 6)
        # Discharged while dark, cleaned, and re-admitted — the
        # new patient starts with a live monitor and a fresh
        # dark count.
        ward.discharge(0)
        ward.tick()
        ward.admit(0, profile="stable")
        self.assertEqual(ward.monitors[0].power_dark_ticks, 0)
        self.assertFalse(ward.monitors[0].power_went_dark)
        # The outage is still active and the battery deadline
        # never moved — the UPS does not recharge because the
        # patient changed — so the new patient goes dark again
        # on the next tick.
        self.assertEqual(
            ward.tick()["beds"][0],
            {"bed": 0, "online": False, "t": 22.0, "power_dark": True},
        )
        self.assertEqual(ward.monitors[0].power_dark_ticks, 1)

    def test_power_outage_summary_and_endpoint(self):
        ward = self._outage_ward()
        snaps = [ward.tick() for _ in range(40)]
        summary = snaps[39]["power_outage"]
        self.assertEqual(summary["beds_on_battery"], 0)
        self.assertEqual(summary["beds_dark"], 0)
        self.assertEqual(summary["dark_ticks"], 25)
        self.assertEqual(summary["beds"][0]["dark_ticks"], 25)
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/power-outage")
            self.assertEqual(status, 200)
            self.assertEqual(
                json.loads(body)["dark_ticks"], 25
            )
            self.assertEqual(
                json.loads(body)["beds"][0]["dark_ticks"], 25
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_summary_reports_power_outage(self):
        ward = self._outage_ward()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(40):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(
            summary["power_outage"],
            {
                "beds_on_battery": 0,
                "beds_dark": 0,
                "beds_rebooting": 0,
                "beds": {"0": 25},
                "dark_ticks": 25,
                "event_count": 2,
                "power_outage_hooks": {
                    "configured": False,
                    "invoked": 0,
                    "failed": 0,
                    "retries": 0,
                    "delivered": 0,
                },
            },
        )

    def test_scenario_file_loads_and_runs(self):
        cfg = load_scenario("scenarios/power-outage.json")
        self.assertEqual(len(cfg["chaos"]), 1)
        self.assertEqual(cfg["chaos"][0].type, "power_outage")
        self.assertEqual(cfg["chaos"][0].power, self.POWER)
        ward = build_ward(cfg, seed=42)
        snaps = [ward.tick() for _ in range(70)]
        # Ward-wide, so every bed runs on battery from t=5 and
        # goes dark at t=15, and all three are back at t=40.
        self.assertTrue(
            all(s["beds"][b]["on_battery"] for s in snaps[4:14] for b in range(3))
        )
        self.assertTrue(
            all(
                not s["beds"][b]["online"] and s["beds"][b]["power_dark"]
                for s in snaps[14:39]
                for b in range(3)
            )
        )
        self.assertTrue(
            all(s["beds"][b]["online"] for s in snaps[39:] for b in range(3))
        )
        # 45 readings, 10 on battery, 25 dark ticks per bed.
        for b in range(3):
            online = sum(
                1 for s in snaps if s["beds"][b].get("online", True)
            )
            battery = sum(
                1 for s in snaps if s["beds"][b].get("on_battery")
            )
            self.assertEqual(online, 45)
            self.assertEqual(battery, 10)
            self.assertEqual(
                snaps[69]["power_outage"]["beds"][b]["dark_ticks"], 25
            )
        self.assertEqual(snaps[69]["power_outage"]["dark_ticks"], 75)
        # No alarm raised or cleared while the ward was dark:
        # the hypoxic bed's low_spo2 episode cleared at 11 s,
        # before the outage, and the next one raises at 60 s,
        # after the monitors came back.
        self.assertEqual(
            [
                (e["alarm"], e["raised_t"], e["cleared_t"])
                for e in ward.monitors[2].alarm_history
            ],
            [
                ("low_spo2", 1.0, 11.0),
                ("low_spo2", 60.0, 62.0),
                ("low_spo2", 63.0, 66.0),
            ],
        )
        # Seeded, so a second run reproduces every tick.
        ward2 = build_ward(cfg, seed=42)
        snaps2 = [ward2.tick() for _ in range(70)]
        self.assertEqual(snaps, snaps2)


class TestNetworkOutage(unittest.TestCase):
    # A network outage: the link to the central station is down
    # from t=5 for 30 s, so the monitor keeps taking readings but
    # they are not delivered — they buffer locally in a per-bed
    # backlog, capped, and sync at once when the link returns.
    # Alarms raised while down never reach the dashboard until
    # the sync. A bed the outage does not target keeps
    # delivering throughout.
    NETWORK = {"backlog_cap": 10}

    def _outage_ward(self):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "network_outage",
                    at=5,
                    duration=30,
                    bed=0,
                    network=self.NETWORK,
                )
            ],
            seed=42,
        )

    def test_network_config_validation(self):
        # No network config: the default cap applies.
        ev = ChaosEvent("network_outage", at=0, duration=10, bed=0)
        self.assertEqual(ev.network, {"backlog_cap": 300})
        ev = ChaosEvent(
            "network_outage",
            at=0,
            duration=10,
            bed=0,
            network={"backlog_cap": 10},
        )
        self.assertEqual(ev.network, self.NETWORK)
        with self.assertRaises(ValueError):
            ChaosEvent(
                "network_outage",
                at=0,
                duration=10,
                bed=0,
                network="link",
            )
        # The backlog cap must be a positive int.
        for bad_cap in (0, -5, 1.5, "many", True):
            with self.assertRaises(ValueError):
                ChaosEvent(
                    "network_outage",
                    at=0,
                    duration=10,
                    bed=0,
                    network={"backlog_cap": bad_cap},
                )

    def test_readings_buffered_while_down(self):
        ward = self._outage_ward()
        snaps = [ward.tick() for _ in range(40)]
        # Delivered before the outage, undelivered from t=5.
        self.assertTrue(snaps[3]["beds"][0]["delivered"])
        self.assertFalse(snaps[4]["beds"][0]["delivered"])
        self.assertFalse(snaps[33]["beds"][0]["delivered"])
        # The backlog grows one reading a tick until the cap.
        self.assertEqual(snaps[13]["network_outage"]["backlog"], 10)
        self.assertEqual(snaps[13]["network_outage"]["buffered"], 10)
        self.assertEqual(snaps[13]["network_outage"]["dropped"], 0)
        self.assertEqual(snaps[13]["network_outage"]["beds_down"], 1)
        # The per-bed detail: the outage window and the cap.
        detail = snaps[13]["network_outage"]["beds"][0]
        self.assertTrue(detail["outage_active"])
        self.assertEqual(detail["outage_until"], 35.0)
        self.assertEqual(detail["backlog_cap"], 10)
        self.assertEqual(detail["backlog"], 10)

    def test_backlog_cap_drops_oldest(self):
        ward = self._outage_ward()
        for _ in range(34):
            ward.tick()
        # 30 readings buffered (t=5..34) with a cap of 10: the
        # backlog holds the last 10, the first 20 dropped.
        m = ward.monitors[0]
        self.assertEqual(m.network_buffered, 30)
        self.assertEqual(m.network_dropped, 20)
        self.assertEqual(len(m.network_backlog), 10)
        self.assertEqual(
            [r["seq"] for r in m.network_backlog],
            list(range(25, 35)),
        )
        self.assertEqual(m.network_backlog[0]["t"], 25.0)
        self.assertTrue(
            all(not r["delivered"] for r in m.network_backlog)
        )

    def test_backlog_syncs_on_recovery(self):
        ward = self._outage_ward()
        snaps = [ward.tick() for _ in range(40)]
        # Still buffered at t=34, synced on the first tick after
        # the outage ends — t=35 — and delivered live from then.
        self.assertEqual(snaps[33]["network_outage"]["backlog"], 10)
        self.assertEqual(snaps[33]["network_outage"]["synced"], 0)
        self.assertEqual(snaps[34]["network_outage"]["backlog"], 0)
        self.assertEqual(snaps[34]["network_outage"]["synced"], 10)
        self.assertEqual(snaps[34]["network_outage"]["dropped"], 20)
        self.assertEqual(snaps[34]["network_outage"]["buffered"], 30)
        self.assertTrue(snaps[34]["beds"][0]["delivered"])
        self.assertTrue(snaps[39]["beds"][0]["delivered"])
        self.assertEqual(snaps[39]["network_outage"]["beds_down"], 0)

    def test_alarms_undelivered_while_down(self):
        ward = Ward(
            beds=1,
            profiles=["stable"],
            chaos=[
                ChaosEvent(
                    "network_outage",
                    at=5,
                    duration=30,
                    network=self.NETWORK,
                ),
                ChaosEvent("alarm_storm", at=10, duration=10, bed=0),
            ],
            seed=42,
        )
        snaps = [ward.tick() for _ in range(40)]
        # The storm raises 5 alarms at t=11-13, all while the
        # link is down: none of them reach the dashboard.
        self.assertEqual(
            [e["alarm"] for e in ward.monitors[0].alarm_history],
            [
                "low_spo2",
                "tachypnea",
                "fever",
                "tachycardia",
                "hypertension",
            ],
        )
        self.assertEqual(
            snaps[19]["network_outage"]["alarms_undelivered"], 5
        )
        self.assertEqual(
            snaps[19]["network_outage"]["alarms_synced"], 0
        )
        # The sync at t=35 delivers them with the backlog.
        self.assertEqual(
            snaps[34]["network_outage"]["alarms_undelivered"], 0
        )
        self.assertEqual(
            snaps[34]["network_outage"]["alarms_synced"], 5
        )

    def test_untargeted_bed_keeps_delivering(self):
        ward = self._outage_ward()
        snaps = [ward.tick() for _ in range(40)]
        # The control bed — same profile, not targeted — delivers
        # every reading and buffers nothing.
        self.assertTrue(
            all(s["beds"][1]["delivered"] for s in snaps)
        )
        detail = snaps[39]["network_outage"]["beds"][1]
        self.assertFalse(detail["outage_active"])
        self.assertEqual(detail["buffered"], 0)
        self.assertEqual(detail["synced"], 0)
        self.assertEqual(detail["dropped"], 0)

    def test_network_outage_is_deterministic(self):
        snaps_a = [self._outage_ward().tick() for _ in range(40)]
        snaps_b = [self._outage_ward().tick() for _ in range(40)]
        self.assertEqual(snaps_a, snaps_b)

    def test_backlog_resets_on_new_admission(self):
        ward = Ward(
            beds=1,
            profiles=["stable"],
            chaos=[
                ChaosEvent(
                    "network_outage",
                    at=5,
                    duration=30,
                    network=self.NETWORK,
                )
            ],
            seed=42,
            cleaning_s=1.0,
        )
        for _ in range(20):
            ward.tick()
        m = ward.monitors[0]
        self.assertEqual(m.network_buffered, 16)
        self.assertEqual(m.network_dropped, 6)
        self.assertEqual(len(m.network_backlog), 10)
        # Discharged while down, cleaned, and re-admitted — the
        # new patient starts with an empty backlog and fresh
        # counters.
        ward.discharge(0)
        ward.tick()
        ward.admit(0, profile="stable")
        self.assertEqual(len(m.network_backlog), 0)
        self.assertEqual(m.network_buffered, 0)
        self.assertEqual(m.network_synced, 0)
        self.assertEqual(m.network_dropped, 0)
        # The outage is still active and the deadline never
        # moved, so the new patient buffers again from zero on
        # the next tick.
        self.assertFalse(ward.tick()["beds"][0]["delivered"])
        self.assertEqual(len(m.network_backlog), 1)
        self.assertEqual(m.network_buffered, 1)

    def test_network_outage_summary_and_endpoint(self):
        ward = self._outage_ward()
        snaps = [ward.tick() for _ in range(40)]
        summary = snaps[39]["network_outage"]
        self.assertEqual(summary["beds_down"], 0)
        self.assertEqual(summary["backlog"], 0)
        self.assertEqual(summary["buffered"], 30)
        self.assertEqual(summary["synced"], 10)
        self.assertEqual(summary["dropped"], 20)
        self.assertEqual(summary["alarms_undelivered"], 0)
        self.assertEqual(summary["alarms_synced"], 0)
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/network-outage")
            self.assertEqual(status, 200)
            self.assertEqual(
                json.loads(body)["synced"], 10
            )
            self.assertEqual(
                json.loads(body)["beds"][0]["dropped"], 20
            )
        finally:
            server.shutdown()
            server.server_close()
        # 503 while partitioned, like the other live endpoints.
        partitioned = Ward(
            beds=2,
            chaos=[ChaosEvent("partition", at=1, duration=5)],
            seed=4,
        )
        partitioned.tick()  # t=1: partitioned
        server, port = serve_in_thread(partitioned)
        try:
            status, body = get(port, "/network-outage")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_summary_reports_network_outage(self):
        ward = self._outage_ward()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(40):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(
            summary["network_outage"],
            {
                "beds_down": 0,
                "backlog": 0,
                "buffered": 30,
                "synced": 10,
                "dropped": 20,
                "alarms_undelivered": 0,
                "alarms_synced": 0,
                "beds": {},
                "event_count": 2,
                "network_outage_hooks": {
                    "configured": False,
                    "invoked": 0,
                    "failed": 0,
                    "retries": 0,
                    "delivered": 0,
                },
            },
        )

    def test_websocket_carries_network_outage(self):
        ward = self._outage_ward()
        for _ in range(5):
            ward.tick()  # t=5: the outage is active
        server, port = serve_in_thread(ward)
        try:
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                self.assertEqual(
                    msg["network_outage"]["beds_down"], 1
                )
                self.assertTrue(
                    msg["network_outage"]["beds"][0][
                        "outage_active"
                    ]
                )
                self.assertFalse(msg["beds"][0]["delivered"])
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_file_loads_and_runs(self):
        cfg = load_scenario("scenarios/network-outage.json")
        self.assertEqual(len(cfg["chaos"]), 2)
        self.assertEqual(cfg["chaos"][0].type, "network_outage")
        self.assertEqual(cfg["chaos"][0].network, self.NETWORK)
        self.assertEqual(cfg["chaos"][1].type, "alarm_storm")
        ward = build_ward(cfg, seed=42)
        snaps = [ward.tick() for _ in range(70)]
        # Ward-wide, so every bed's link is down from t=5 to
        # t=35 and every reading in the window is buffered.
        self.assertTrue(
            all(
                not s["beds"][b]["delivered"]
                for s in snaps[4:34]
                for b in range(3)
            )
        )
        self.assertTrue(
            all(
                s["beds"][b]["delivered"]
                for s in snaps[34:]
                for b in range(3)
            )
        )
        # 30 readings buffered a bed, the 10-reading backlog
        # holding the last 10, 20 dropped a bed — and 10 a bed
        # synced when the link returned at t=35.
        for b in range(3):
            detail = snaps[69]["network_outage"]["beds"][b]
            self.assertEqual(detail["buffered"], 30)
            self.assertEqual(detail["synced"], 10)
            self.assertEqual(detail["dropped"], 20)
            self.assertEqual(detail["backlog"], 0)
        self.assertEqual(snaps[69]["network_outage"]["buffered"], 90)
        self.assertEqual(snaps[69]["network_outage"]["synced"], 30)
        self.assertEqual(snaps[69]["network_outage"]["dropped"], 60)
        # The hypoxic bed's alarm storm raised 5 alarms while
        # down — 4 from the storm, 1 low_spo2 at 33 s — and all
        # 5 synced at t=35; the stable beds raised none.
        self.assertEqual(
            snaps[69]["network_outage"]["alarms_synced"], 5
        )
        self.assertEqual(
            snaps[69]["network_outage"]["beds"][2]["alarms_synced"],
            5,
        )
        self.assertEqual(
            snaps[69]["network_outage"]["beds"][0]["alarms_synced"],
            0,
        )
        # Seeded, so a second run reproduces every tick.
        ward2 = build_ward(cfg, seed=42)
        snaps2 = [ward2.tick() for _ in range(70)]
        self.assertEqual(snaps, snaps2)


class TestNetworkOutageHooks(unittest.TestCase):
    # Network-outage hooks: an outage starting or ending fires the
    # ward's network_outage_hooks — the same webhook/callback
    # machinery as the NEWS2 hooks — so something outside the
    # ward hears the link to the central station fail and return.
    # A callback can use the start to escalate: the monitors are
    # about to buffer readings locally, and the alarms they raise
    # will not reach the dashboard until the link returns.
    NETWORK = {"backlog_cap": 10}

    def _outage_ward(self, hooks=None):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "network_outage",
                    at=5,
                    duration=30,
                    bed=0,
                    network=self.NETWORK,
                )
            ],
            seed=42,
            network_outage_hooks=hooks,
        )

    def test_validate_network_outage_hooks(self):
        hooks = validate_network_outage_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "network-outage")
        custom = validate_network_outage_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "network-outage")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_network_outage_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_network_outage_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_network_outage_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_network_outage_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_network_outage_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_network_outage_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the outage still starts and ends,
        # and each event is recorded with no hook invoked.
        ward = self._outage_ward()
        self.assertFalse(ward.network_outage_hooks.configured)
        for _ in range(40):
            ward.tick()
        summary = ward.network_outage_summary()
        self.assertEqual(summary["event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("network_outage_started", 5.0),
                ("network_outage_ended", 35.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["network_outage_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["network_outage"]["event_count"], 2
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._outage_ward({"callback": seen.append})
        self.assertTrue(ward.network_outage_hooks.configured)
        for _ in range(40):
            ward.tick()
        # Two events over the run: the link fails at 5 s and
        # returns at 35 s. The monitors buffer 30 readings a
        # bed in between, but the outage itself fires once on
        # start and once on end, not once a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("network_outage_started", 5.0),
                ("network_outage_ended", 35.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "network_outage_started",
                "t": 5.0,
                "at": 5.0,
                "ends": 35.0,
                "duration": 30,
                "beds": [0],
                "network": self.NETWORK,
            },
        )
        self.assertEqual(end["event"], "network_outage_ended")
        self.assertEqual(end["t"], 35.0)
        self.assertEqual(end["beds"], [0])
        # Every event records the invocation.
        summary = ward.network_outage_summary()
        self.assertEqual(summary["event_count"], 2)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["network_outage_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )

    def test_start_and_end_fire_again_for_a_second_outage(self):
        # Two outages on the same bed: the start and the end
        # fire once per outage — the engine tracks each event
        # separately, so the second outage fires again.
        seen = []
        ward = Ward(
            beds=1,
            profiles=["stable"],
            chaos=[
                ChaosEvent(
                    "network_outage",
                    at=5,
                    duration=10,
                    bed=0,
                    network=self.NETWORK,
                ),
                ChaosEvent(
                    "network_outage",
                    at=30,
                    duration=10,
                    bed=0,
                    network=self.NETWORK,
                ),
            ],
            seed=42,
            network_outage_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("network_outage_started", 5.0),
                ("network_outage_ended", 15.0),
                ("network_outage_started", 30.0),
                ("network_outage_ended", 40.0),
            ],
        )
        self.assertEqual(
            ward.network_outage_summary()["network_outage_hooks"],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._outage_ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: outage starts, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        event = ward.network_outage_summary()["events"][0]
        self.assertEqual(event["event"], "network_outage_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.network_outage_summary()["network_outage_hooks"]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._outage_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(40):
                ward.tick()
            self.assertTrue(ward.network_outage_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("network_outage_started", 5.0),
                    ("network_outage_ended", 35.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "network_outage_started"][0]
            self.assertEqual(start["network"], self.NETWORK)
            self.assertEqual(start["beds"], [0])
            summary = ward.network_outage_summary()
            self.assertEqual(
                summary["network_outage_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_network_outage_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "network-outage-hooks.json"
            )
        )
        self.assertTrue(cfg["network_outage_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["network_outage_hooks"] = (
                validate_network_outage_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(70):
                    snap = ward.tick()
            self.assertTrue(ward.network_outage_hooks.wait(timeout=5))
            # Two events over the run: the link fails at 5 s
            # and returns at 35 s. The deliveries run in
            # separate daemon threads, so their arrival order at
            # the stub is not guaranteed — sort by event time
            # before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("network_outage_started", 5.0, None),
                    ("network_outage_ended", 35.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["network_outage"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.network_outage_summary()
            self.assertEqual(summary["event_count"], 2)
            self.assertEqual(
                summary["network_outage_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["network_outage"]["event_count"], 2)
            self.assertTrue(
                run["network_outage"]["network_outage_hooks"]["configured"]
            )
            self.assertEqual(
                run["network_outage"]["network_outage_hooks"]["invoked"], 2
            )
        finally:
            server.shutdown()
            server.server_close()


class TestMedicationStockout(unittest.TestCase):
    # A medication stockout: the pharmacy runs out of metoprolol
    # from t=5 for 55 s, so the two doses due inside the window
    # are skipped — a missed_dose alarm raises until the next dose
    # is given — and the patient drifts: their heart rate climbs
    # 0.5 bpm a tick from the first missed dose, then recovers
    # 1.0 bpm a tick once the stock returns. A bed with no dose
    # due inside the window misses nothing and never drifts.
    MEDICATION = {
        "med": "metoprolol",
        "drift": {"heart_rate": 0.5},
        "recovery_rate": 1.0,
    }

    def _stockout_ward(self):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            meds=[
                [{"name": "metoprolol", "every_s": 30, "first_at": 10}],
                [],
            ],
            chaos=[
                ChaosEvent(
                    "medication_stockout",
                    at=5,
                    duration=55,
                    bed=0,
                    medication=self.MEDICATION,
                )
            ],
            seed=42,
        )

    def test_medication_config_validation(self):
        # A medication-stockout event needs a medication config.
        with self.assertRaises(ValueError):
            ChaosEvent("medication_stockout", at=0, duration=10, bed=0)
        with self.assertRaises(ValueError):
            ChaosEvent(
                "medication_stockout",
                at=0,
                duration=10,
                bed=0,
                medication="metoprolol",
            )
        # The medication name is required and non-empty.
        for bad in ({}, {"drift": {"heart_rate": 0.5}}):
            with self.assertRaises(ValueError):
                ChaosEvent(
                    "medication_stockout",
                    at=0,
                    duration=10,
                    bed=0,
                    medication=bad,
                )
        for bad_med in ("", "   ", 42):
            with self.assertRaises(ValueError):
                ChaosEvent(
                    "medication_stockout",
                    at=0,
                    duration=10,
                    bed=0,
                    medication={
                        "med": bad_med,
                        "drift": {"heart_rate": 0.5},
                    },
                )
        # The drift map is required: unknown vitals and all-zero
        # rates are rejected, like a sensor drift.
        for bad_drift in (None, {}, {"heart_rate": 0}, {"wbc": 0.5}):
            with self.assertRaises(ValueError):
                ChaosEvent(
                    "medication_stockout",
                    at=0,
                    duration=10,
                    bed=0,
                    medication={"med": "metoprolol", "drift": bad_drift},
                )
        # The recovery rate must be positive too.
        with self.assertRaises(ValueError):
            ChaosEvent(
                "medication_stockout",
                at=0,
                duration=10,
                bed=0,
                medication={
                    "med": "metoprolol",
                    "drift": {"heart_rate": 0.5},
                    "recovery_rate": 0,
                },
            )
        # Defaults: the recovery rate is the largest absolute
        # drift rate unless told otherwise, and the medication
        # name is lower-cased.
        ev = ChaosEvent(
            "medication_stockout",
            at=0,
            duration=10,
            bed=0,
            medication={
                "med": "Metoprolol",
                "drift": {"heart_rate": 0.5, "systolic": -1.0},
            },
        )
        self.assertEqual(ev.med, "metoprolol")
        self.assertEqual(
            ev.medication,
            {
                "med": "metoprolol",
                "drift": {"heart_rate": 0.5, "systolic": -1.0},
                "recovery_rate": 1.0,
            },
        )
        ev = ChaosEvent(
            "medication_stockout",
            at=0,
            duration=10,
            bed=0,
            medication=self.MEDICATION,
        )
        self.assertEqual(ev.medication, self.MEDICATION)

    def test_doses_skipped_during_medication_stockout(self):
        ward = self._stockout_ward()
        snaps = [ward.tick() for _ in range(40)]
        # The dose due at 10 s is skipped at once: the alarm
        # raises in the same tick, and the dose is recorded as a
        # stockout, not a miss.
        self.assertIn("missed_dose", snaps[9]["beds"][0]["alarms"])
        self.assertEqual(
            snaps[9]["meds"]["beds"][0]["stockouts"], ["metoprolol"]
        )
        self.assertEqual(snaps[9]["meds"]["total_stockout"], 1)
        self.assertEqual(
            snaps[9]["meds"]["beds"][0]["doses"]["stockout"], 1
        )
        # The dose due at 40 s is skipped too; the control bed,
        # with no metoprolol prescribed, is untouched.
        self.assertEqual(snaps[39]["meds"]["total_stockout"], 2)
        self.assertEqual(
            [
                h["status"]
                for h in snaps[39]["meds"]["beds"][0]["history"]
            ],
            ["stockout", "stockout"],
        )
        self.assertEqual(snaps[39]["meds"]["beds"][1]["doses"], {
            "given": 0,
            "late": 0,
            "missed": 0,
            "stockout": 0,
            "pending": 0,
        })
        # The missed-dose alarm clears when the next dose is
        # given — due at 70 s, given at 100 s.
        for _ in range(60):
            ward.tick()
        self.assertEqual(
            list(ward.monitors[0].alarm_history),
            [{"alarm": "missed_dose", "raised_t": 10.0,
              "cleared_t": 100.0}],
        )

    def test_vitals_drift_while_doses_missed(self):
        ward = self._stockout_ward()
        snaps = [ward.tick() for _ in range(60)]
        # Nothing drifts before the first missed dose, even
        # though the stock ran out at t=5.
        self.assertEqual(
            snaps[8]["beds"][0]["med_stockout_drift"], {}
        )
        # The drift ramps exactly: 0.5 bpm a tick from t=10,
        # so 25.0 bpm by t=59 — and the reported heart rate
        # carries it, while the control bed never drifts.
        self.assertEqual(
            snaps[9]["beds"][0]["med_stockout_drift"],
            {"heart_rate": 0.5},
        )
        self.assertEqual(
            snaps[58]["beds"][0]["med_stockout_drift"],
            {"heart_rate": 25.0},
        )
        self.assertEqual(snaps[58]["beds"][0]["heart_rate"], 100.36)
        self.assertTrue(
            all(
                s["beds"][1]["med_stockout_drift"] == {}
                for s in snaps
            )
        )
        # The drift is a real deterioration: the heart-rate
        # component of the NEWS2 score climbs with it.
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["heart_rate"],
            1,
        )
        self.assertEqual(snaps[58]["beds"][0]["news2"]["score"], 1)
        # The per-bed detail: the outage window and the drift.
        detail = snaps[29]["medication_stockout"]["beds"][0]
        self.assertTrue(detail["outage_active"])
        self.assertEqual(detail["outage_until"], 60.0)
        self.assertEqual(detail["med"], "metoprolol")
        self.assertEqual(detail["drift"], {"heart_rate": 10.5})
        self.assertTrue(detail["drifting"])
        summary = snaps[29]["medication_stockout"]
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(summary["meds"], ["metoprolol"])
        self.assertEqual(
            summary["max_drift"], {"heart_rate": 10.5}
        )

    def test_drift_recovers_after_stock_returns(self):
        ward = self._stockout_ward()
        snaps = [ward.tick() for _ in range(90)]
        # The stock returns at t=60: the drift shrinks 1.0 bpm
        # a tick from 25.0, so 24.0 at t=60 and back to zero —
        # and out of the map — at t=84.
        self.assertEqual(
            snaps[59]["beds"][0]["med_stockout_drift"],
            {"heart_rate": 24.0},
        )
        self.assertEqual(
            snaps[82]["beds"][0]["med_stockout_drift"],
            {"heart_rate": 1.0},
        )
        self.assertEqual(
            snaps[83]["beds"][0]["med_stockout_drift"], {}
        )
        self.assertFalse(
            snaps[89]["medication_stockout"]["beds"][0]["drifting"]
        )
        self.assertEqual(
            snaps[89]["medication_stockout"]["beds_drifting"], 0
        )
        self.assertEqual(
            snaps[89]["medication_stockout"]["max_drift"], {}
        )

    def test_no_drift_without_missed_dose(self):
        # The patient's next dose is not due until t=100, long
        # after the 5-60 s stockout: nothing is missed, so
        # nothing drifts, even though the drug was out.
        ward = Ward(
            beds=1,
            profiles=["stable"],
            meds=[[{"name": "metoprolol", "every_s": 60, "first_at": 100}]],
            chaos=[
                ChaosEvent(
                    "medication_stockout",
                    at=5,
                    duration=55,
                    bed=0,
                    medication=self.MEDICATION,
                )
            ],
            seed=42,
        )
        snaps = [ward.tick() for _ in range(70)]
        self.assertTrue(
            all(
                s["beds"][0]["med_stockout_drift"] == {}
                for s in snaps
            )
        )
        self.assertEqual(snaps[69]["meds"]["total_stockout"], 0)
        self.assertNotIn("missed_dose", snaps[69]["beds"][0]["alarms"])

    def test_drift_clears_on_new_admission(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            meds=[
                [{"name": "metoprolol", "every_s": 30, "first_at": 10}],
                [],
            ],
            chaos=[
                ChaosEvent(
                    "medication_stockout",
                    at=5,
                    duration=55,
                    bed=0,
                    medication=self.MEDICATION,
                )
            ],
            seed=42,
            cleaning_s=1.0,
        )
        for _ in range(30):
            ward.tick()
        m = ward.monitors[0]
        self.assertEqual(m.med_stockout_drift, {"heart_rate": 10.5})
        # Discharged, cleaned, and re-admitted — the new patient
        # starts with no drift, even though the stockout is
        # still running.
        ward.discharge(0)
        ward.tick()
        ward.admit(0, profile="stable")
        self.assertEqual(m.med_stockout_drift, {})

    def test_medication_stockout_summary_and_endpoint(self):
        ward = self._stockout_ward()
        snaps = [ward.tick() for _ in range(40)]
        summary = snaps[39]["medication_stockout"]
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(summary["meds"], ["metoprolol"])
        self.assertEqual(summary["max_drift"], {"heart_rate": 15.5})
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/medication-stockout")
            self.assertEqual(status, 200)
            self.assertEqual(
                json.loads(body)["beds"][0]["drift"],
                {"heart_rate": 15.5},
            )
            self.assertEqual(json.loads(body)["meds"], ["metoprolol"])
        finally:
            server.shutdown()
            server.server_close()
        # 503 while partitioned, like the other live endpoints.
        partitioned = Ward(
            beds=2,
            chaos=[ChaosEvent("partition", at=1, duration=5)],
            seed=4,
        )
        partitioned.tick()  # t=1: partitioned
        server, port = serve_in_thread(partitioned)
        try:
            status, body = get(port, "/medication-stockout")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_summary_reports_medication_stockout(self):
        ward = self._stockout_ward()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(40):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(
            summary["medication_stockout"],
            {
                "beds_affected": 1,
                "beds_drifting": 1,
                "meds": ["metoprolol"],
                "max_drift": {"heart_rate": 15.5},
                "beds": {"0": {"heart_rate": 15.5}},
                "event_count": 1,
                "medication_stockout_hooks": {
                    "configured": False,
                    "invoked": 0,
                    "failed": 0,
                    "retries": 0,
                    "delivered": 0,
                },
            },
        )

    def test_websocket_carries_medication_stockout(self):
        ward = self._stockout_ward()
        for _ in range(10):
            ward.tick()  # t=10: the first dose is missed
        server, port = serve_in_thread(ward)
        try:
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                # The frame is the next tick, t=11, so the drift
                # has grown one more step past the t=10 tick.
                self.assertEqual(
                    msg["medication_stockout"]["beds_affected"], 1
                )
                self.assertTrue(
                    msg["medication_stockout"]["beds"][0][
                        "outage_active"
                    ]
                )
                self.assertEqual(
                    msg["medication_stockout"]["beds"][0]["drift"],
                    {"heart_rate": 1.0},
                )
                self.assertEqual(
                    msg["beds"][0]["med_stockout_drift"],
                    {"heart_rate": 1.0},
                )
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_file_loads_and_runs(self):
        cfg = load_scenario("scenarios/medication-stockout.json")
        self.assertEqual(len(cfg["chaos"]), 1)
        self.assertEqual(cfg["chaos"][0].type, "medication_stockout")
        self.assertEqual(cfg["chaos"][0].medication, self.MEDICATION)
        ward = build_ward(cfg, seed=42)
        snaps = [ward.tick() for _ in range(130)]
        # Ward-wide, so both beds' stock is out from t=5 to
        # t=60 — but only the bed on metoprolol drifts, 0.5 bpm
        # a tick from the first missed dose at t=10 to 25.0 at
        # t=59, then back to zero by t=84 once the stock returns.
        self.assertEqual(
            snaps[58]["medication_stockout"]["beds_affected"], 2
        )
        self.assertEqual(
            snaps[58]["medication_stockout"]["beds_drifting"], 1
        )
        self.assertEqual(
            snaps[58]["beds"][0]["med_stockout_drift"],
            {"heart_rate": 25.0},
        )
        self.assertEqual(
            snaps[83]["beds"][0]["med_stockout_drift"], {}
        )
        # Two doses skipped, two given, and the missed-dose
        # alarm raised at the first skip and cleared when the
        # next dose was given at t=100.
        self.assertEqual(snaps[129]["meds"]["total_stockout"], 2)
        self.assertEqual(snaps[129]["meds"]["total_given"], 2)
        self.assertEqual(
            list(ward.monitors[0].alarm_history),
            [{"alarm": "missed_dose", "raised_t": 10.0,
              "cleared_t": 100.0}],
        )
        # Seeded, so a second run reproduces every tick.
        ward2 = build_ward(cfg, seed=42)
        snaps2 = [ward2.tick() for _ in range(130)]
        self.assertEqual(snaps, snaps2)


class TestPumpFailure(unittest.TestCase):
    # An infusion pump failure: bed 0's insulin pump stops from
    # t=5 for 55 s, so the patient drifts off their infusion —
    # their heart rate climbs 0.5 bpm a tick while the pump is
    # down, then recovers 1.0 bpm a tick once it restarts — and
    # a pump_failure alarm raises until the pump is running
    # again. Bed 1, with no infusion running, has no pump to
    # fail and never drifts.
    PUMP = {
        "drift": {"heart_rate": 0.5},
        "recovery_rate": 1.0,
    }

    def _pump_ward(self):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            infusions=["insulin", None],
            chaos=[
                ChaosEvent(
                    "pump_failure",
                    at=5,
                    duration=55,
                    bed=0,
                    pump=self.PUMP,
                )
            ],
            seed=42,
        )

    def test_pump_config_validation(self):
        # A pump-failure event needs a pump config.
        with self.assertRaises(ValueError):
            ChaosEvent("pump_failure", at=0, duration=10, bed=0)
        with self.assertRaises(ValueError):
            ChaosEvent(
                "pump_failure",
                at=0,
                duration=10,
                bed=0,
                pump="insulin",
            )
        # The drift map is required: unknown vitals and all-zero
        # rates are rejected, like a sensor drift.
        for bad_drift in (None, {}, {"heart_rate": 0}, {"wbc": 0.5}):
            with self.assertRaises(ValueError):
                ChaosEvent(
                    "pump_failure",
                    at=0,
                    duration=10,
                    bed=0,
                    pump={"drift": bad_drift},
                )
        # The recovery rate must be positive too.
        with self.assertRaises(ValueError):
            ChaosEvent(
                "pump_failure",
                at=0,
                duration=10,
                bed=0,
                pump={"drift": {"heart_rate": 0.5}, "recovery_rate": 0},
            )
        # Defaults: the recovery rate is the largest absolute
        # drift rate unless told otherwise.
        ev = ChaosEvent(
            "pump_failure",
            at=0,
            duration=10,
            bed=0,
            pump={"drift": {"heart_rate": 0.5, "systolic": -1.0}},
        )
        self.assertEqual(
            ev.pump,
            {
                "drift": {"heart_rate": 0.5, "systolic": -1.0},
                "recovery_rate": 1.0,
            },
        )
        ev = ChaosEvent(
            "pump_failure",
            at=0,
            duration=10,
            bed=0,
            pump=self.PUMP,
        )
        self.assertEqual(ev.pump, self.PUMP)

    def test_infusion_validation(self):
        # An infusion is a medication name or nothing at all.
        with self.assertRaises(ValueError):
            Monitor(0, infusion="")
        with self.assertRaises(ValueError):
            Monitor(0, infusion=42)
        self.assertEqual(Monitor(0, infusion="Insulin").infusion, "insulin")
        self.assertIsNone(Monitor(0).infusion)

    def test_vitals_drift_while_pump_down(self):
        ward = self._pump_ward()
        snaps = [ward.tick() for _ in range(60)]
        # Nothing drifts before the pump fails at t=5.
        self.assertEqual(
            snaps[3]["beds"][0]["pump_failure_drift"], {}
        )
        # The drift ramps exactly: 0.5 bpm a tick from t=5,
        # so 27.5 bpm by t=59 — and the reported heart rate
        # carries it, while the control bed never drifts.
        self.assertEqual(
            snaps[4]["beds"][0]["pump_failure_drift"],
            {"heart_rate": 0.5},
        )
        self.assertEqual(
            snaps[58]["beds"][0]["pump_failure_drift"],
            {"heart_rate": 27.5},
        )
        self.assertEqual(snaps[58]["beds"][0]["heart_rate"], 102.86)
        self.assertTrue(
            all(
                s["beds"][1]["pump_failure_drift"] == {}
                for s in snaps
            )
        )
        # The drift is a real deterioration: the heart-rate
        # component of the NEWS2 score climbs with it.
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["heart_rate"],
            1,
        )
        self.assertEqual(snaps[58]["beds"][0]["news2"]["score"], 1)
        # The per-bed detail: the failure window and the drift.
        detail = snaps[29]["pump_failure"]["beds"][0]
        self.assertTrue(detail["failure_active"])
        self.assertEqual(detail["failure_until"], 60.0)
        self.assertEqual(detail["infusion"], "insulin")
        self.assertEqual(detail["drift"], {"heart_rate": 13.0})
        self.assertTrue(detail["drifting"])
        summary = snaps[29]["pump_failure"]
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(summary["infusions"], ["insulin"])
        self.assertEqual(
            summary["max_drift"], {"heart_rate": 13.0}
        )

    def test_pump_failure_alarm(self):
        ward = self._pump_ward()
        snaps = [ward.tick() for _ in range(70)]
        # The alarm raises the tick the pump fails and clears
        # the tick it restarts — the control bed never alarms.
        self.assertNotIn("pump_failure", snaps[3]["beds"][0]["alarms"])
        self.assertIn("pump_failure", snaps[4]["beds"][0]["alarms"])
        self.assertIn("pump_failure", snaps[58]["beds"][0]["alarms"])
        self.assertNotIn("pump_failure", snaps[59]["beds"][0]["alarms"])
        self.assertTrue(
            all(
                "pump_failure" not in s["beds"][1]["alarms"]
                for s in snaps
            )
        )
        self.assertEqual(
            list(ward.monitors[0].alarm_history),
            [{"alarm": "pump_failure", "raised_t": 5.0,
              "cleared_t": 60.0}],
        )

    def test_drift_recovers_after_pump_restarts(self):
        ward = self._pump_ward()
        snaps = [ward.tick() for _ in range(90)]
        # The pump restarts at t=60: the drift shrinks 1.0 bpm
        # a tick from 27.5, so 26.5 at t=60 and back to zero —
        # and out of the map — at t=87.
        self.assertEqual(
            snaps[59]["beds"][0]["pump_failure_drift"],
            {"heart_rate": 26.5},
        )
        self.assertEqual(
            snaps[85]["beds"][0]["pump_failure_drift"],
            {"heart_rate": 0.5},
        )
        self.assertEqual(
            snaps[86]["beds"][0]["pump_failure_drift"], {}
        )
        self.assertFalse(
            snaps[89]["pump_failure"]["beds"][0]["drifting"]
        )
        self.assertEqual(
            snaps[89]["pump_failure"]["beds_drifting"], 0
        )
        self.assertEqual(
            snaps[89]["pump_failure"]["max_drift"], {}
        )

    def test_no_drift_without_infusion(self):
        # A ward-wide pump failure with no infusion running
        # anywhere: the pumps are down, but nothing drifts and
        # no alarm raises, because there is no infusion to stop.
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "pump_failure",
                    at=5,
                    duration=55,
                    pump=self.PUMP,
                )
            ],
            seed=42,
        )
        snaps = [ward.tick() for _ in range(70)]
        self.assertTrue(
            all(
                s["beds"][0]["pump_failure_drift"] == {}
                for s in snaps
            )
        )
        # Both pumps are down inside the window, but neither
        # bed is drifting and no infusion is stopped.
        self.assertEqual(snaps[29]["pump_failure"]["beds_affected"], 2)
        self.assertEqual(snaps[29]["pump_failure"]["beds_drifting"], 0)
        self.assertEqual(snaps[29]["pump_failure"]["infusions"], [])
        self.assertNotIn("pump_failure", snaps[69]["beds"][0]["alarms"])

    def test_drift_clears_on_new_admission(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            infusions=["insulin", None],
            chaos=[
                ChaosEvent(
                    "pump_failure",
                    at=5,
                    duration=55,
                    bed=0,
                    pump=self.PUMP,
                )
            ],
            seed=42,
            cleaning_s=1.0,
        )
        for _ in range(30):
            ward.tick()
        m = ward.monitors[0]
        self.assertEqual(m.pump_failure_drift, {"heart_rate": 13.0})
        # Discharged, cleaned, and re-admitted — the new patient
        # starts with no drift and no infusion, even though the
        # pump is still down.
        ward.discharge(0)
        ward.tick()
        ward.admit(0, profile="stable")
        self.assertEqual(m.pump_failure_drift, {})
        self.assertIsNone(m.infusion)

    def test_pump_failure_summary_and_endpoint(self):
        ward = self._pump_ward()
        snaps = [ward.tick() for _ in range(40)]
        summary = snaps[39]["pump_failure"]
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(summary["infusions"], ["insulin"])
        self.assertEqual(summary["max_drift"], {"heart_rate": 18.0})
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/pump-failure")
            self.assertEqual(status, 200)
            self.assertEqual(
                json.loads(body)["beds"][0]["drift"],
                {"heart_rate": 18.0},
            )
            self.assertEqual(json.loads(body)["infusions"], ["insulin"])
        finally:
            server.shutdown()
            server.server_close()
        # 503 while partitioned, like the other live endpoints.
        partitioned = Ward(
            beds=2,
            chaos=[ChaosEvent("partition", at=1, duration=5)],
            seed=4,
        )
        partitioned.tick()  # t=1: partitioned
        server, port = serve_in_thread(partitioned)
        try:
            status, body = get(port, "/pump-failure")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_summary_reports_pump_failure(self):
        ward = self._pump_ward()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(40):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(
            summary["pump_failure"],
            {
                "beds_affected": 1,
                "beds_drifting": 1,
                "infusions": ["insulin"],
                "max_drift": {"heart_rate": 18.0},
                "beds": {"0": {"heart_rate": 18.0}},
                "event_count": 1,
                "pump_failure_hooks": {
                    "configured": False,
                    "invoked": 0,
                    "failed": 0,
                    "retries": 0,
                    "delivered": 0,
                },
            },
        )

    def test_websocket_carries_pump_failure(self):
        ward = self._pump_ward()
        for _ in range(10):
            ward.tick()  # t=10: the drift is 3.0
        server, port = serve_in_thread(ward)
        try:
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                # The frame is the next tick, t=11, so the drift
                # has grown one more step past the t=10 tick.
                self.assertEqual(
                    msg["pump_failure"]["beds_affected"], 1
                )
                self.assertTrue(
                    msg["pump_failure"]["beds"][0][
                        "failure_active"
                    ]
                )
                self.assertEqual(
                    msg["pump_failure"]["beds"][0]["drift"],
                    {"heart_rate": 3.5},
                )
                self.assertEqual(
                    msg["beds"][0]["pump_failure_drift"],
                    {"heart_rate": 3.5},
                )
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_file_loads_and_runs(self):
        cfg = load_scenario("scenarios/pump-failure.json")
        self.assertEqual(len(cfg["chaos"]), 1)
        self.assertEqual(cfg["chaos"][0].type, "pump_failure")
        self.assertEqual(cfg["chaos"][0].pump, self.PUMP)
        self.assertEqual(cfg["infusions"], ["insulin", None])
        ward = build_ward(cfg, seed=42)
        snaps = [ward.tick() for _ in range(130)]
        # Ward-wide, so both beds' pumps are down from t=5 to
        # t=60 — but only the bed on an insulin infusion drifts,
        # 0.5 bpm a tick from t=5 to 27.5 at t=59, then back to
        # zero by t=87 once the pump restarts.
        self.assertEqual(
            snaps[58]["pump_failure"]["beds_affected"], 2
        )
        self.assertEqual(
            snaps[58]["pump_failure"]["beds_drifting"], 1
        )
        self.assertEqual(
            snaps[58]["beds"][0]["pump_failure_drift"],
            {"heart_rate": 27.5},
        )
        self.assertEqual(
            snaps[86]["beds"][0]["pump_failure_drift"], {}
        )
        # The pump_failure alarm raises at 5 s and clears at
        # 60 s, when the pump restarts.
        self.assertEqual(
            list(ward.monitors[0].alarm_history),
            [{"alarm": "pump_failure", "raised_t": 5.0,
              "cleared_t": 60.0}],
        )
        # Seeded, so a second run reproduces every tick.
        ward2 = build_ward(cfg, seed=42)
        snaps2 = [ward2.tick() for _ in range(130)]
        self.assertEqual(snaps, snaps2)


class TestVentilatorFailure(unittest.TestCase):
    # A ventilator failure: bed 0's ventilator stops from t=5
    # for 55 s, so the patient loses ventilatory support — their
    # SpO2 falls 0.25 points a tick and their respiratory rate
    # climbs 0.3 a tick while the ventilator is down, then both
    # recover 0.5 a tick once it restarts — and a
    # ventilator_failure alarm raises until the ventilator is
    # running again. Bed 1, with no ventilator, has no
    # ventilator to fail and never drifts.
    VENT = {
        "drift": {"spo2": -0.25, "resp_rate": 0.3},
        "recovery_rate": 0.5,
    }

    def _vent_ward(self):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            ventilators=[True, False],
            chaos=[
                ChaosEvent(
                    "ventilator_failure",
                    at=5,
                    duration=55,
                    bed=0,
                    ventilator=self.VENT,
                )
            ],
            seed=42,
        )

    def test_ventilator_config_validation(self):
        # A ventilator-failure event needs a ventilator config.
        with self.assertRaises(ValueError):
            ChaosEvent("ventilator_failure", at=0, duration=10, bed=0)
        with self.assertRaises(ValueError):
            ChaosEvent(
                "ventilator_failure",
                at=0,
                duration=10,
                bed=0,
                ventilator="spo2",
            )
        # The drift map is required: unknown vitals and all-zero
        # rates are rejected, like a sensor drift.
        for bad_drift in (None, {}, {"spo2": 0}, {"wbc": 0.5}):
            with self.assertRaises(ValueError):
                ChaosEvent(
                    "ventilator_failure",
                    at=0,
                    duration=10,
                    bed=0,
                    ventilator={"drift": bad_drift},
                )
        # The recovery rate must be positive too.
        with self.assertRaises(ValueError):
            ChaosEvent(
                "ventilator_failure",
                at=0,
                duration=10,
                bed=0,
                ventilator={
                    "drift": {"spo2": -0.25},
                    "recovery_rate": 0,
                },
            )
        # Defaults: the recovery rate is the largest absolute
        # drift rate unless told otherwise.
        ev = ChaosEvent(
            "ventilator_failure",
            at=0,
            duration=10,
            bed=0,
            ventilator={"drift": {"spo2": -0.25, "resp_rate": 0.3}},
        )
        self.assertEqual(
            ev.ventilator,
            {
                "drift": {"spo2": -0.25, "resp_rate": 0.3},
                "recovery_rate": 0.3,
            },
        )
        ev = ChaosEvent(
            "ventilator_failure",
            at=0,
            duration=10,
            bed=0,
            ventilator=self.VENT,
        )
        self.assertEqual(ev.ventilator, self.VENT)

    def test_ventilator_validation(self):
        # A ventilator flag is a bool, off by default.
        with self.assertRaises(ValueError):
            Monitor(0, on_ventilator="yes")
        self.assertTrue(Monitor(0, on_ventilator=True).on_ventilator)
        self.assertFalse(Monitor(0).on_ventilator)

    def test_vitals_drift_while_ventilator_down(self):
        ward = self._vent_ward()
        snaps = [ward.tick() for _ in range(60)]
        # Nothing drifts before the ventilator fails at t=5.
        self.assertEqual(
            snaps[3]["beds"][0]["ventilator_failure_drift"], {}
        )
        # The drift ramps exactly: SpO2 0.25 points a tick down
        # and respiratory rate 0.3 a tick up from t=5, so -13.75
        # and +16.5 by t=59 — and the reported vitals carry it,
        # while the control bed never drifts.
        self.assertEqual(
            snaps[4]["beds"][0]["ventilator_failure_drift"],
            {"spo2": -0.25, "resp_rate": 0.3},
        )
        self.assertEqual(
            snaps[58]["beds"][0]["ventilator_failure_drift"],
            {"spo2": -13.75, "resp_rate": 16.5},
        )
        self.assertEqual(snaps[58]["beds"][0]["spo2"], 82.42)
        self.assertEqual(snaps[58]["beds"][0]["resp_rate"], 29.84)
        self.assertTrue(
            all(
                s["beds"][1]["ventilator_failure_drift"] == {}
                for s in snaps
            )
        )
        # The drift is a real deterioration: the SpO2 and
        # respiratory-rate components of the NEWS2 score climb
        # with it, to 3 each and a score of 6 (medium) at t=59.
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["spo2"], 3
        )
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["resp_rate"],
            3,
        )
        self.assertEqual(snaps[58]["beds"][0]["news2"]["score"], 6)
        # The per-bed detail: the failure window and the drift.
        detail = snaps[29]["ventilator_failure"]["beds"][0]
        self.assertTrue(detail["failure_active"])
        self.assertEqual(detail["failure_until"], 60.0)
        self.assertTrue(detail["on_ventilator"])
        self.assertEqual(
            detail["drift"], {"spo2": -6.5, "resp_rate": 7.8}
        )
        self.assertTrue(detail["drifting"])
        summary = snaps[29]["ventilator_failure"]
        self.assertEqual(summary["beds_on_ventilator"], 1)
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(
            summary["max_drift"], {"spo2": -6.5, "resp_rate": 7.8}
        )

    def test_ventilator_failure_alarm(self):
        ward = self._vent_ward()
        snaps = [ward.tick() for _ in range(100)]
        # The alarm raises the tick the ventilator fails and
        # clears the tick it restarts — the control bed never
        # alarms.
        self.assertNotIn(
            "ventilator_failure", snaps[3]["beds"][0]["alarms"]
        )
        self.assertIn(
            "ventilator_failure", snaps[4]["beds"][0]["alarms"]
        )
        self.assertIn(
            "ventilator_failure", snaps[58]["beds"][0]["alarms"]
        )
        self.assertNotIn(
            "ventilator_failure", snaps[59]["beds"][0]["alarms"]
        )
        self.assertTrue(
            all(
                "ventilator_failure" not in s["beds"][1]["alarms"]
                for s in snaps
            )
        )
        history = list(ward.monitors[0].alarm_history)
        self.assertEqual(
            [a for a in history if a["alarm"] == "ventilator_failure"],
            [{"alarm": "ventilator_failure", "raised_t": 5.0,
              "cleared_t": 60.0}],
        )
        # The drift itself trips the clinical alarms: low_spo2
        # as the saturation falls below 90, tachypnea as the
        # respiratory rate climbs past 24.
        self.assertEqual(
            [a for a in history if a["alarm"] == "low_spo2"][0],
            {"alarm": "low_spo2", "raised_t": 31.0,
             "cleared_t": 72.0},
        )
        self.assertEqual(
            [a for a in history if a["alarm"] == "tachypnea"][0]
            ["raised_t"],
            35.0,
        )

    def test_drift_recovers_after_ventilator_restarts(self):
        ward = self._vent_ward()
        snaps = [ward.tick() for _ in range(100)]
        # The ventilator restarts at t=60: both drifts shrink
        # 0.5 a tick from -13.75 and +16.5, so -13.25 and +16.0
        # at t=60, the SpO2 drift is gone at t=87, and the
        # respiratory-rate drift — the larger one — is gone at
        # t=92.
        self.assertEqual(
            snaps[59]["beds"][0]["ventilator_failure_drift"],
            {"spo2": -13.25, "resp_rate": 16.0},
        )
        self.assertEqual(
            snaps[86]["beds"][0]["ventilator_failure_drift"],
            {"resp_rate": 2.5},
        )
        self.assertEqual(
            snaps[91]["beds"][0]["ventilator_failure_drift"], {}
        )
        self.assertFalse(
            snaps[95]["ventilator_failure"]["beds"][0]["drifting"]
        )
        self.assertEqual(
            snaps[95]["ventilator_failure"]["beds_drifting"], 0
        )
        self.assertEqual(
            snaps[95]["ventilator_failure"]["max_drift"], {}
        )

    def test_no_drift_without_ventilator(self):
        # A ward-wide ventilator failure with no ventilator
        # anywhere: the ventilators are down, but nothing drifts
        # and no alarm raises, because there is no ventilator
        # to fail.
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "ventilator_failure",
                    at=5,
                    duration=55,
                    ventilator=self.VENT,
                )
            ],
            seed=42,
        )
        snaps = [ward.tick() for _ in range(70)]
        self.assertTrue(
            all(
                s["beds"][0]["ventilator_failure_drift"] == {}
                for s in snaps
            )
        )
        # Both ventilators are down inside the window, but
        # neither bed is drifting and no patient is on one.
        self.assertEqual(
            snaps[29]["ventilator_failure"]["beds_on_ventilator"], 0
        )
        self.assertEqual(snaps[29]["ventilator_failure"]["beds_affected"], 2)
        self.assertEqual(snaps[29]["ventilator_failure"]["beds_drifting"], 0)
        self.assertNotIn(
            "ventilator_failure", snaps[29]["beds"][0]["alarms"]
        )

    def test_drift_clears_on_new_admission(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            ventilators=[True, False],
            chaos=[
                ChaosEvent(
                    "ventilator_failure",
                    at=5,
                    duration=55,
                    bed=0,
                    ventilator=self.VENT,
                )
            ],
            seed=42,
            cleaning_s=1.0,
        )
        for _ in range(30):
            ward.tick()
        m = ward.monitors[0]
        self.assertEqual(
            m.ventilator_failure_drift,
            {"spo2": -6.5, "resp_rate": 7.8},
        )
        # Discharged, cleaned, and re-admitted — the new patient
        # starts with no drift and no ventilator, even though the
        # ventilator is still down.
        ward.discharge(0)
        ward.tick()
        ward.admit(0, profile="stable")
        self.assertEqual(m.ventilator_failure_drift, {})
        self.assertFalse(m.on_ventilator)

    def test_ventilator_failure_summary_and_endpoint(self):
        ward = self._vent_ward()
        snaps = [ward.tick() for _ in range(40)]
        summary = snaps[39]["ventilator_failure"]
        self.assertEqual(summary["beds_on_ventilator"], 1)
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(
            summary["max_drift"], {"spo2": -9.0, "resp_rate": 10.8}
        )
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/ventilator-failure")
            self.assertEqual(status, 200)
            self.assertEqual(
                json.loads(body)["beds"][0]["drift"],
                {"spo2": -9.0, "resp_rate": 10.8},
            )
            self.assertEqual(
                json.loads(body)["beds_on_ventilator"], 1
            )
        finally:
            server.shutdown()
            server.server_close()
        # 503 while partitioned, like the other live endpoints.
        partitioned = Ward(
            beds=2,
            chaos=[ChaosEvent("partition", at=1, duration=5)],
            seed=4,
        )
        partitioned.tick()  # t=1: partitioned
        server, port = serve_in_thread(partitioned)
        try:
            status, body = get(port, "/ventilator-failure")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_summary_reports_ventilator_failure(self):
        ward = self._vent_ward()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(40):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(
            summary["ventilator_failure"],
            {
                "beds_on_ventilator": 1,
                "beds_affected": 1,
                "beds_drifting": 1,
                "max_drift": {"spo2": -9.0, "resp_rate": 10.8},
                "beds": {"0": {"spo2": -9.0, "resp_rate": 10.8}},
                "event_count": 1,
                "ventilator_failure_hooks": {
                    "configured": False,
                    "invoked": 0,
                    "failed": 0,
                    "retries": 0,
                    "delivered": 0,
                },
            },
        )

    def test_websocket_carries_ventilator_failure(self):
        ward = self._vent_ward()
        for _ in range(10):
            ward.tick()  # t=10: the drift is -1.5 SpO2, +1.8 resp
        server, port = serve_in_thread(ward)
        try:
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                # The frame is the next tick, t=11, so the drift
                # has grown one more step past the t=10 tick.
                self.assertEqual(
                    msg["ventilator_failure"]["beds_affected"], 1
                )
                self.assertEqual(
                    msg["ventilator_failure"]["beds"][0]["drift"],
                    {"spo2": -1.75, "resp_rate": 2.1},
                )
                self.assertEqual(
                    msg["beds"][0]["ventilator_failure_drift"],
                    {"spo2": -1.75, "resp_rate": 2.1},
                )
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_file_loads_and_runs(self):
        cfg = load_scenario("scenarios/ventilator-failure.json")
        self.assertEqual(len(cfg["chaos"]), 1)
        self.assertEqual(cfg["chaos"][0].type, "ventilator_failure")
        self.assertEqual(cfg["chaos"][0].ventilator, self.VENT)
        self.assertEqual(cfg["ventilators"], [True, False])
        ward = build_ward(cfg, seed=42)
        snaps = [ward.tick() for _ in range(130)]
        # Ward-wide, so both beds' ventilators are down from t=5
        # to t=60 — but only the bed on a ventilator drifts,
        # SpO2 0.25 a tick down and respiratory rate 0.3 a tick
        # up from t=5 to -13.75 and +16.5 at t=59, then back to
        # zero by t=92 once the ventilator restarts.
        self.assertEqual(
            snaps[58]["ventilator_failure"]["beds_affected"], 2
        )
        self.assertEqual(
            snaps[58]["ventilator_failure"]["beds_drifting"], 1
        )
        self.assertEqual(
            snaps[58]["beds"][0]["ventilator_failure_drift"],
            {"spo2": -13.75, "resp_rate": 16.5},
        )
        self.assertEqual(
            snaps[91]["beds"][0]["ventilator_failure_drift"], {}
        )
        # The ventilator_failure alarm raises at 5 s and clears
        # at 60 s, when the ventilator restarts.
        self.assertEqual(
            [a for a in ward.monitors[0].alarm_history
             if a["alarm"] == "ventilator_failure"],
            [{"alarm": "ventilator_failure", "raised_t": 5.0,
              "cleared_t": 60.0}],
        )
        # Seeded, so a second run reproduces every tick.
        ward2 = build_ward(cfg, seed=42)
        snaps2 = [ward2.tick() for _ in range(130)]
        self.assertEqual(snaps, snaps2)


class TestCardiacArrest(unittest.TestCase):
    # A cardiac arrest: bed 0's heart stops beating
    # effectively from t=5 for 55 s, so the patient drifts —
    # their heart rate falls 1.0 bpm a tick, their SpO2 0.25
    # points a tick, and their respiratory rate 0.3 a tick
    # while the arrest runs, then all three recover 0.5 a
    # tick once it is over — and a cardiac_arrest alarm
    # raises until the arrest ends. Bed 1, not targeted, is
    # untouched.
    ARREST = {
        "drift": {"heart_rate": -1.0, "spo2": -0.25, "resp_rate": -0.3},
        "recovery_rate": 0.5,
    }

    def _arrest_ward(self):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "cardiac_arrest",
                    at=5,
                    duration=55,
                    bed=0,
                    cardiac_arrest=self.ARREST,
                )
            ],
            seed=42,
        )

    def test_cardiac_arrest_config_validation(self):
        # A cardiac-arrest event needs a cardiac_arrest config.
        with self.assertRaises(ValueError):
            ChaosEvent("cardiac_arrest", at=0, duration=10, bed=0)
        with self.assertRaises(ValueError):
            ChaosEvent(
                "cardiac_arrest",
                at=0,
                duration=10,
                bed=0,
                cardiac_arrest="heart_rate",
            )
        # The drift map is required: unknown vitals and all-zero
        # rates are rejected, like a sensor drift.
        for bad_drift in (None, {}, {"heart_rate": 0}, {"wbc": 0.5}):
            with self.assertRaises(ValueError):
                ChaosEvent(
                    "cardiac_arrest",
                    at=0,
                    duration=10,
                    bed=0,
                    cardiac_arrest={"drift": bad_drift},
                )
        # The recovery rate must be positive too.
        with self.assertRaises(ValueError):
            ChaosEvent(
                "cardiac_arrest",
                at=0,
                duration=10,
                bed=0,
                cardiac_arrest={
                    "drift": {"heart_rate": -1.0},
                    "recovery_rate": 0,
                },
            )
        # Defaults: the recovery rate is the largest absolute
        # drift rate unless told otherwise.
        ev = ChaosEvent(
            "cardiac_arrest",
            at=0,
            duration=10,
            bed=0,
            cardiac_arrest={"drift": {"heart_rate": -1.0, "spo2": -0.25}},
        )
        self.assertEqual(
            ev.cardiac_arrest,
            {
                "drift": {"heart_rate": -1.0, "spo2": -0.25},
                "recovery_rate": 1.0,
            },
        )
        ev = ChaosEvent(
            "cardiac_arrest",
            at=0,
            duration=10,
            bed=0,
            cardiac_arrest=self.ARREST,
        )
        self.assertEqual(ev.cardiac_arrest, self.ARREST)

    def test_vitals_drift_while_arrested(self):
        ward = self._arrest_ward()
        snaps = [ward.tick() for _ in range(60)]
        # Nothing drifts before the arrest starts at t=5.
        self.assertEqual(
            snaps[3]["beds"][0]["cardiac_arrest_drift"], {}
        )
        # The drift ramps exactly: heart rate 1.0 bpm a tick
        # down, SpO2 0.25 points a tick down, and respiratory
        # rate 0.3 a tick down from t=5, so -55.0, -13.75, and
        # -16.5 by t=59 — and the reported vitals carry it,
        # while the control bed never drifts.
        self.assertEqual(
            snaps[4]["beds"][0]["cardiac_arrest_drift"],
            {"heart_rate": -1.0, "spo2": -0.25, "resp_rate": -0.3},
        )
        self.assertEqual(
            snaps[58]["beds"][0]["cardiac_arrest_drift"],
            {"heart_rate": -55.0, "spo2": -13.75, "resp_rate": -16.5},
        )
        # The heart rate has fallen to the plausible floor.
        self.assertEqual(snaps[58]["beds"][0]["heart_rate"], 30.0)
        self.assertEqual(snaps[58]["beds"][0]["spo2"], 82.42)
        self.assertEqual(snaps[58]["beds"][0]["resp_rate"], 6.0)
        self.assertTrue(
            all(
                s["beds"][1]["cardiac_arrest_drift"] == {}
                for s in snaps
            )
        )
        # The drift is a real arrest: every NEWS2 component the
        # drift touches climbs with it, to 3 each and a score of
        # 9 (high) at t=59.
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["heart_rate"],
            3,
        )
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["spo2"], 3
        )
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["resp_rate"],
            3,
        )
        self.assertEqual(snaps[58]["beds"][0]["news2"]["score"], 9)
        # The per-bed detail: the arrest window and the drift.
        detail = snaps[29]["cardiac_arrest"]["beds"][0]
        self.assertTrue(detail["arrest_active"])
        self.assertEqual(detail["arrest_until"], 60.0)
        self.assertEqual(
            detail["drift"],
            {"heart_rate": -26.0, "spo2": -6.5, "resp_rate": -7.8},
        )
        self.assertTrue(detail["drifting"])
        summary = snaps[29]["cardiac_arrest"]
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(
            summary["max_drift"],
            {"heart_rate": -26.0, "spo2": -6.5, "resp_rate": -7.8},
        )

    def test_cardiac_arrest_alarm(self):
        ward = self._arrest_ward()
        snaps = [ward.tick() for _ in range(200)]
        # The alarm raises the tick the arrest starts and
        # clears the tick it ends — the control bed never
        # alarms.
        self.assertNotIn(
            "cardiac_arrest", snaps[3]["beds"][0]["alarms"]
        )
        self.assertIn(
            "cardiac_arrest", snaps[4]["beds"][0]["alarms"]
        )
        self.assertIn(
            "cardiac_arrest", snaps[58]["beds"][0]["alarms"]
        )
        self.assertNotIn(
            "cardiac_arrest", snaps[59]["beds"][0]["alarms"]
        )
        self.assertTrue(
            all(
                "cardiac_arrest" not in s["beds"][1]["alarms"]
                for s in snaps
            )
        )
        history = list(ward.monitors[0].alarm_history)
        self.assertEqual(
            [a for a in history if a["alarm"] == "cardiac_arrest"],
            [{"alarm": "cardiac_arrest", "raised_t": 5.0,
              "cleared_t": 60.0}],
        )
        # The drift itself trips the clinical alarms: low_spo2
        # as the saturation falls below 90, bradycardia as the
        # heart rate falls below 50.
        self.assertEqual(
            [a for a in history if a["alarm"] == "low_spo2"][0],
            {"alarm": "low_spo2", "raised_t": 31.0,
             "cleared_t": 72.0},
        )
        self.assertEqual(
            [a for a in history if a["alarm"] == "bradycardia"][0],
            {"alarm": "bradycardia", "raised_t": 32.0,
             "cleared_t": 116.0},
        )

    def test_drift_recovers_after_arrest_ends(self):
        ward = self._arrest_ward()
        snaps = [ward.tick() for _ in range(200)]
        # The arrest ends at t=60: all three drifts shrink 0.5
        # a tick from -55.0, -13.75, and -16.5, so -54.5, -13.25,
        # and -16.0 at t=60, the SpO2 drift is gone at t=87, the
        # respiratory-rate drift at t=92, and the heart-rate
        # drift — the largest one — at t=169.
        self.assertEqual(
            snaps[59]["beds"][0]["cardiac_arrest_drift"],
            {"heart_rate": -54.5, "spo2": -13.25, "resp_rate": -16.0},
        )
        self.assertEqual(
            snaps[86]["beds"][0]["cardiac_arrest_drift"],
            {"heart_rate": -41.0, "resp_rate": -2.5},
        )
        self.assertEqual(
            snaps[91]["beds"][0]["cardiac_arrest_drift"],
            {"heart_rate": -38.5},
        )
        self.assertEqual(
            snaps[167]["beds"][0]["cardiac_arrest_drift"],
            {"heart_rate": -0.5},
        )
        self.assertEqual(
            snaps[168]["beds"][0]["cardiac_arrest_drift"], {}
        )
        self.assertFalse(
            snaps[168]["cardiac_arrest"]["beds"][0]["drifting"]
        )
        self.assertEqual(
            snaps[168]["cardiac_arrest"]["beds_drifting"], 0
        )
        self.assertEqual(
            snaps[168]["cardiac_arrest"]["max_drift"], {}
        )

    def test_drift_clears_on_new_admission(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "cardiac_arrest",
                    at=5,
                    duration=55,
                    bed=0,
                    cardiac_arrest=self.ARREST,
                )
            ],
            seed=42,
            cleaning_s=1.0,
        )
        for _ in range(30):
            ward.tick()
        m = ward.monitors[0]
        self.assertEqual(
            m.cardiac_arrest_drift,
            {"heart_rate": -26.0, "spo2": -6.5, "resp_rate": -7.8},
        )
        # Discharged, cleaned, and re-admitted — the new patient
        # starts with no drift, even though the arrest is still
        # running.
        ward.discharge(0)
        ward.tick()
        ward.admit(0, profile="stable")
        self.assertEqual(m.cardiac_arrest_drift, {})

    def test_cardiac_arrest_summary_and_endpoint(self):
        ward = self._arrest_ward()
        snaps = [ward.tick() for _ in range(40)]
        summary = snaps[39]["cardiac_arrest"]
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(
            summary["max_drift"],
            {"heart_rate": -36.0, "spo2": -9.0, "resp_rate": -10.8},
        )
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/cardiac-arrest")
            self.assertEqual(status, 200)
            self.assertEqual(
                json.loads(body)["beds"][0]["drift"],
                {"heart_rate": -36.0, "spo2": -9.0, "resp_rate": -10.8},
            )
            self.assertEqual(
                json.loads(body)["beds_affected"], 1
            )
        finally:
            server.shutdown()
            server.server_close()
        # 503 while partitioned, like the other live endpoints.
        partitioned = Ward(
            beds=2,
            chaos=[ChaosEvent("partition", at=1, duration=5)],
            seed=4,
        )
        partitioned.tick()  # t=1: partitioned
        server, port = serve_in_thread(partitioned)
        try:
            status, body = get(port, "/cardiac-arrest")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_summary_reports_cardiac_arrest(self):
        ward = self._arrest_ward()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(40):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(
            summary["cardiac_arrest"],
            {
                "beds_affected": 1,
                "beds_drifting": 1,
                "max_drift": {
                    "heart_rate": -36.0,
                    "spo2": -9.0,
                    "resp_rate": -10.8,
                },
                "beds": {
                    "0": {
                        "heart_rate": -36.0,
                        "spo2": -9.0,
                        "resp_rate": -10.8,
                    }
                },
                # The arrest started at 5 s, so one hook event
                # has fired by t=40 — but no hooks are
                # configured, so nothing was invoked.
                "event_count": 1,
                "cardiac_arrest_hooks": {
                    "configured": False,
                    "invoked": 0,
                    "failed": 0,
                    "retries": 0,
                    "delivered": 0,
                },
            },
        )

    def test_websocket_carries_cardiac_arrest(self):
        ward = self._arrest_ward()
        for _ in range(10):
            ward.tick()  # t=10: the drift is -6.0 HR, -1.5 SpO2, -1.8 resp
        server, port = serve_in_thread(ward)
        try:
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                # The frame is the next tick, t=11, so the drift
                # has grown one more step past the t=10 tick.
                self.assertEqual(
                    msg["cardiac_arrest"]["beds_affected"], 1
                )
                self.assertEqual(
                    msg["cardiac_arrest"]["beds"][0]["drift"],
                    {"heart_rate": -7.0, "spo2": -1.75, "resp_rate": -2.1},
                )
                self.assertEqual(
                    msg["beds"][0]["cardiac_arrest_drift"],
                    {"heart_rate": -7.0, "spo2": -1.75, "resp_rate": -2.1},
                )
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_file_loads_and_runs(self):
        cfg = load_scenario("scenarios/cardiac-arrest.json")
        self.assertEqual(len(cfg["chaos"]), 1)
        self.assertEqual(cfg["chaos"][0].type, "cardiac_arrest")
        self.assertEqual(cfg["chaos"][0].cardiac_arrest, self.ARREST)
        ward = build_ward(cfg, seed=42)
        snaps = [ward.tick() for _ in range(200)]
        # Bed 0 arrests from t=5 to t=60 — the heart rate falls
        # 1.0 bpm a tick, the SpO2 0.25 points a tick, and the
        # respiratory rate 0.3 a tick, to -55.0, -13.75, and
        # -16.5 at t=59, then all three recover 0.5 a tick once
        # the arrest ends and are back to zero by t=169, while
        # bed 1, not targeted, never drifts.
        self.assertEqual(
            snaps[58]["cardiac_arrest"]["beds_affected"], 1
        )
        self.assertEqual(
            snaps[58]["cardiac_arrest"]["beds_drifting"], 1
        )
        self.assertEqual(
            snaps[58]["beds"][0]["cardiac_arrest_drift"],
            {"heart_rate": -55.0, "spo2": -13.75, "resp_rate": -16.5},
        )
        self.assertEqual(
            snaps[58]["beds"][1]["cardiac_arrest_drift"], {}
        )
        self.assertEqual(
            snaps[167]["beds"][0]["cardiac_arrest_drift"],
            {"heart_rate": -0.5},
        )
        self.assertEqual(
            snaps[168]["beds"][0]["cardiac_arrest_drift"], {}
        )
        # The cardiac_arrest alarm raises at 5 s and clears
        # at 60 s, when the arrest ends.
        self.assertEqual(
            [a for a in ward.monitors[0].alarm_history
             if a["alarm"] == "cardiac_arrest"],
            [{"alarm": "cardiac_arrest", "raised_t": 5.0,
              "cleared_t": 60.0}],
        )
        # Seeded, so a second run reproduces every tick.
        ward2 = build_ward(cfg, seed=42)
        snaps2 = [ward2.tick() for _ in range(200)]
        self.assertEqual(snaps, snaps2)




class TestSepsis(unittest.TestCase):
    # Sepsis deterioration: bed 0's infection takes hold from
    # t=5 for 55 s, so the patient deteriorates — their
    # temperature climbs 0.03 degrees a tick, their heart rate
    # 0.8 bpm a tick, their respiratory rate 0.25 a tick, and
    # their systolic pressure falls 0.4 mmHg a tick while the
    # deterioration runs, then all four recover 0.5 a tick once
    # it is over — and a sepsis alarm raises until the
    # deterioration ends. Bed 1, not targeted, is untouched.
    SEPSIS = {
        "drift": {"heart_rate": 0.8, "resp_rate": 0.25,
                  "systolic": -0.4, "temperature": 0.03},
        "recovery_rate": 0.5,
    }

    def _sepsis_ward(self):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "sepsis",
                    at=5,
                    duration=55,
                    bed=0,
                    sepsis=self.SEPSIS,
                )
            ],
            seed=42,
        )

    def test_sepsis_config_validation(self):
        # A sepsis event needs a sepsis config.
        with self.assertRaises(ValueError):
            ChaosEvent("sepsis", at=0, duration=10, bed=0)
        with self.assertRaises(ValueError):
            ChaosEvent(
                "sepsis",
                at=0,
                duration=10,
                bed=0,
                sepsis="temperature",
            )
        # The drift map is required: unknown vitals and all-zero
        # rates are rejected, like a sensor drift.
        for bad_drift in (None, {}, {"heart_rate": 0}, {"wbc": 0.5}):
            with self.assertRaises(ValueError):
                ChaosEvent(
                    "sepsis",
                    at=0,
                    duration=10,
                    bed=0,
                    sepsis={"drift": bad_drift},
                )
        # The recovery rate must be positive too.
        with self.assertRaises(ValueError):
            ChaosEvent(
                "sepsis",
                at=0,
                duration=10,
                bed=0,
                sepsis={
                    "drift": {"heart_rate": 0.8},
                    "recovery_rate": 0,
                },
            )
        # Defaults: the recovery rate is the largest absolute
        # drift rate unless told otherwise.
        ev = ChaosEvent(
            "sepsis",
            at=0,
            duration=10,
            bed=0,
            sepsis={"drift": {"heart_rate": 0.8, "systolic": -0.4}},
        )
        self.assertEqual(
            ev.sepsis,
            {
                "drift": {"heart_rate": 0.8, "systolic": -0.4},
                "recovery_rate": 0.8,
            },
        )
        ev = ChaosEvent(
            "sepsis",
            at=0,
            duration=10,
            bed=0,
            sepsis=self.SEPSIS,
        )
        self.assertEqual(ev.sepsis, self.SEPSIS)

    def test_vitals_drift_while_septic(self):
        ward = self._sepsis_ward()
        snaps = [ward.tick() for _ in range(60)]
        # Nothing drifts before the deterioration starts at t=5.
        self.assertEqual(
            snaps[3]["beds"][0]["sepsis_drift"], {}
        )
        # The drift ramps exactly: heart rate 0.8 bpm a tick
        # up, respiratory rate 0.25 a tick up, systolic 0.4
        # mmHg a tick down, and temperature 0.03 degrees a
        # tick up from t=5, so 44.0, 13.75, -22.0, and 1.65
        # by t=59 — and the reported vitals carry it, while
        # the control bed never drifts.
        self.assertEqual(
            snaps[4]["beds"][0]["sepsis_drift"],
            {"heart_rate": 0.8, "resp_rate": 0.25,
             "systolic": -0.4, "temperature": 0.03},
        )
        self.assertEqual(
            snaps[58]["beds"][0]["sepsis_drift"],
            {"heart_rate": 44.0, "resp_rate": 13.75,
             "systolic": -22.0, "temperature": 1.65},
        )
        # The fever, the racing heart, the fast breathing, and
        # the falling pressure all show in the reading.
        self.assertEqual(snaps[58]["beds"][0]["heart_rate"], 119.36)
        self.assertEqual(snaps[58]["beds"][0]["temperature"], 38.52)
        self.assertEqual(snaps[58]["beds"][0]["resp_rate"], 27.09)
        self.assertEqual(snaps[58]["beds"][0]["systolic"], 88.3)
        self.assertTrue(
            all(
                s["beds"][1]["sepsis_drift"] == {}
                for s in snaps
            )
        )
        # The drift is a real deterioration: every NEWS2
        # component the drift touches climbs with it, to a
        # score of 9 (high) at t=59.
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["heart_rate"],
            2,
        )
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["resp_rate"],
            3,
        )
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["systolic"],
            3,
        )
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["temperature"],
            1,
        )
        self.assertEqual(snaps[58]["beds"][0]["news2"]["score"], 9)
        # The per-bed detail: the deterioration window and the
        # drift.
        detail = snaps[29]["sepsis"]["beds"][0]
        self.assertTrue(detail["sepsis_active"])
        self.assertEqual(detail["sepsis_until"], 60.0)
        self.assertEqual(
            detail["drift"],
            {"heart_rate": 20.8, "resp_rate": 6.5,
             "systolic": -10.4, "temperature": 0.78},
        )
        self.assertTrue(detail["drifting"])
        summary = snaps[29]["sepsis"]
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(
            summary["max_drift"],
            {"heart_rate": 20.8, "resp_rate": 6.5,
             "systolic": -10.4, "temperature": 0.78},
        )

    def test_sepsis_alarm(self):
        ward = self._sepsis_ward()
        snaps = [ward.tick() for _ in range(200)]
        # The alarm raises the tick the deterioration starts
        # and clears the tick it ends — the control bed never
        # alarms.
        self.assertNotIn(
            "sepsis", snaps[3]["beds"][0]["alarms"]
        )
        self.assertIn(
            "sepsis", snaps[4]["beds"][0]["alarms"]
        )
        self.assertIn(
            "sepsis", snaps[58]["beds"][0]["alarms"]
        )
        self.assertNotIn(
            "sepsis", snaps[59]["beds"][0]["alarms"]
        )
        self.assertTrue(
            all(
                "sepsis" not in s["beds"][1]["alarms"]
                for s in snaps
            )
        )
        history = list(ward.monitors[0].alarm_history)
        self.assertEqual(
            [a for a in history if a["alarm"] == "sepsis"],
            [{"alarm": "sepsis", "raised_t": 5.0,
              "cleared_t": 60.0}],
        )
        # The drift itself trips the clinical alarms: fever
        # as the temperature passes 38.5, hypotension as the
        # systolic pressure falls below 90.
        self.assertEqual(
            [a for a in history if a["alarm"] == "fever"][0],
            {"alarm": "fever", "raised_t": 59.0,
             "cleared_t": 60.0},
        )
        self.assertEqual(
            [a for a in history if a["alarm"] == "hypotension"][0],
            {"alarm": "hypotension", "raised_t": 58.0,
             "cleared_t": 60.0},
        )

    def test_drift_recovers_after_sepsis_ends(self):
        ward = self._sepsis_ward()
        snaps = [ward.tick() for _ in range(200)]
        # The deterioration ends at t=60: all four drifts
        # shrink 0.5 a tick from 44.0, 13.75, -22.0, and 1.65,
        # so 43.5, 13.25, -21.5, and 1.15 at t=60, the
        # temperature drift is gone at t=63, the respiratory
        # rate drift at t=88, the systolic drift at t=104,
        # and the heart-rate drift — the largest one — at
        # t=148.
        self.assertEqual(
            snaps[59]["beds"][0]["sepsis_drift"],
            {"heart_rate": 43.5, "resp_rate": 13.25,
             "systolic": -21.5, "temperature": 1.15},
        )
        self.assertEqual(
            snaps[62]["beds"][0]["sepsis_drift"],
            {"heart_rate": 42.0, "resp_rate": 11.75,
             "systolic": -20.0},
        )
        self.assertEqual(
            snaps[87]["beds"][0]["sepsis_drift"],
            {"heart_rate": 29.5, "systolic": -7.5},
        )
        self.assertEqual(
            snaps[103]["beds"][0]["sepsis_drift"],
            {"heart_rate": 21.5},
        )
        self.assertEqual(
            snaps[147]["beds"][0]["sepsis_drift"], {}
        )
        self.assertFalse(
            snaps[147]["sepsis"]["beds"][0]["drifting"]
        )
        self.assertEqual(
            snaps[147]["sepsis"]["beds_drifting"], 0
        )
        self.assertEqual(
            snaps[147]["sepsis"]["max_drift"], {}
        )

    def test_drift_clears_on_new_admission(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "sepsis",
                    at=5,
                    duration=55,
                    bed=0,
                    sepsis=self.SEPSIS,
                )
            ],
            seed=42,
            cleaning_s=1.0,
        )
        for _ in range(30):
            ward.tick()
        m = ward.monitors[0]
        self.assertEqual(
            m.sepsis_drift,
            {"heart_rate": 20.8, "resp_rate": 6.5,
             "systolic": -10.4, "temperature": 0.78},
        )
        # Discharged, cleaned, and re-admitted — the new patient
        # starts with no drift, even though the deterioration
        # is still running.
        ward.discharge(0)
        ward.tick()
        ward.admit(0, profile="stable")
        self.assertEqual(m.sepsis_drift, {})

    def test_sepsis_summary_and_endpoint(self):
        ward = self._sepsis_ward()
        snaps = [ward.tick() for _ in range(40)]
        summary = snaps[39]["sepsis"]
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(
            summary["max_drift"],
            {"heart_rate": 28.8, "resp_rate": 9.0,
             "systolic": -14.4, "temperature": 1.08},
        )
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/sepsis")
            self.assertEqual(status, 200)
            self.assertEqual(
                json.loads(body)["beds"][0]["drift"],
                {"heart_rate": 28.8, "resp_rate": 9.0,
                 "systolic": -14.4, "temperature": 1.08},
            )
            self.assertEqual(
                json.loads(body)["beds_affected"], 1
            )
        finally:
            server.shutdown()
            server.server_close()
        # 503 while partitioned, like the other live endpoints.
        partitioned = Ward(
            beds=2,
            chaos=[ChaosEvent("partition", at=1, duration=5)],
            seed=4,
        )
        partitioned.tick()  # t=1: partitioned
        server, port = serve_in_thread(partitioned)
        try:
            status, body = get(port, "/sepsis")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_websocket_carries_sepsis(self):
        ward = self._sepsis_ward()
        for _ in range(10):
            ward.tick()  # t=10: the drift is 4.8 HR, 1.5 resp, -2.4 sys, 0.18 temp
        server, port = serve_in_thread(ward)
        try:
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                # The frame is the next tick, t=11, so the drift
                # has grown one more step past the t=10 tick.
                self.assertEqual(
                    msg["sepsis"]["beds_affected"], 1
                )
                self.assertEqual(
                    msg["sepsis"]["beds"][0]["drift"],
                    {"heart_rate": 5.6, "resp_rate": 1.75,
                     "systolic": -2.8, "temperature": 0.21},
                )
                self.assertEqual(
                    msg["beds"][0]["sepsis_drift"],
                    {"heart_rate": 5.6, "resp_rate": 1.75,
                     "systolic": -2.8, "temperature": 0.21},
                )
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_summary_reports_sepsis(self):
        ward = self._sepsis_ward()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(40):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(
            summary["sepsis"],
            {
                "beds_affected": 1,
                "beds_drifting": 1,
                "max_drift": {
                    "heart_rate": 28.8,
                    "resp_rate": 9.0,
                    "systolic": -14.4,
                    "temperature": 1.08,
                },
                "beds": {
                    "0": {
                        "heart_rate": 28.8,
                        "resp_rate": 9.0,
                        "systolic": -14.4,
                        "temperature": 1.08,
                    }
                },
                # One hook event so far — the deterioration
                # started at 5 s and has not ended yet — and no
                # hooks configured, so nothing was invoked.
                "event_count": 1,
                "sepsis_hooks": {
                    "configured": False,
                    "invoked": 0,
                    "failed": 0,
                    "retries": 0,
                    "delivered": 0,
                },
            },
        )

    def test_scenario_file_loads_and_runs(self):
        cfg = load_scenario("scenarios/sepsis.json")
        self.assertEqual(len(cfg["chaos"]), 1)
        self.assertEqual(cfg["chaos"][0].type, "sepsis")
        self.assertEqual(cfg["chaos"][0].sepsis, self.SEPSIS)
        ward = build_ward(cfg, seed=42)
        snaps = [ward.tick() for _ in range(200)]
        # Bed 0 deteriorates from t=5 to t=60 — the heart rate
        # climbs 0.8 bpm a tick, the respiratory rate 0.25 a
        # tick, the systolic pressure falls 0.4 mmHg a tick,
        # and the temperature climbs 0.03 degrees a tick, to
        # 44.0, 13.75, -22.0, and 1.65 at t=59, then all four
        # recover 0.5 a tick once the deterioration ends and
        # are back to zero by t=148, while bed 1, not
        # targeted, never drifts.
        self.assertEqual(
            snaps[58]["sepsis"]["beds_affected"], 1
        )
        self.assertEqual(
            snaps[58]["sepsis"]["beds_drifting"], 1
        )
        self.assertEqual(
            snaps[58]["beds"][0]["sepsis_drift"],
            {"heart_rate": 44.0, "resp_rate": 13.75,
             "systolic": -22.0, "temperature": 1.65},
        )
        self.assertEqual(
            snaps[58]["beds"][1]["sepsis_drift"], {}
        )
        self.assertEqual(
            snaps[147]["beds"][0]["sepsis_drift"], {}
        )
        # The sepsis alarm raises at 5 s and clears at 60 s,
        # when the deterioration ends.
        self.assertEqual(
            [a for a in ward.monitors[0].alarm_history
             if a["alarm"] == "sepsis"],
            [{"alarm": "sepsis", "raised_t": 5.0,
              "cleared_t": 60.0}],
        )
        # Seeded, so a second run reproduces every tick.
        ward2 = build_ward(cfg, seed=42)
        snaps2 = [ward2.tick() for _ in range(200)]
        self.assertEqual(snaps, snaps2)


class TestAnaphylaxis(unittest.TestCase):
    # Anaphylaxis: bed 0's allergic reaction takes hold from
    # t=5 for 55 s, so the patient deteriorates — their SpO2
    # falls 0.25 points a tick, their respiratory rate climbs
    # 0.3 a tick, their systolic pressure falls 0.4 mmHg a
    # tick, and their heart rate climbs 0.8 bpm a tick while
    # the reaction runs, then all four recover 0.5 a tick once
    # it is over — and an anaphylaxis alarm raises until the
    # reaction ends. Bed 1, not targeted, is untouched.
    ANAPHYLAXIS = {
        "drift": {"heart_rate": 0.8, "resp_rate": 0.3,
                  "spo2": -0.25, "systolic": -0.4},
        "recovery_rate": 0.5,
    }

    def _anaphylaxis_ward(self):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "anaphylaxis",
                    at=5,
                    duration=55,
                    bed=0,
                    anaphylaxis=self.ANAPHYLAXIS,
                )
            ],
            seed=42,
        )

    def test_anaphylaxis_config_validation(self):
        # An anaphylaxis event needs an anaphylaxis config.
        with self.assertRaises(ValueError):
            ChaosEvent("anaphylaxis", at=0, duration=10, bed=0)
        with self.assertRaises(ValueError):
            ChaosEvent(
                "anaphylaxis",
                at=0,
                duration=10,
                bed=0,
                anaphylaxis="peanut",
            )
        # The drift map is required: unknown vitals and all-zero
        # rates are rejected, like a sensor drift.
        for bad_drift in (None, {}, {"heart_rate": 0}, {"wbc": 0.5}):
            with self.assertRaises(ValueError):
                ChaosEvent(
                    "anaphylaxis",
                    at=0,
                    duration=10,
                    bed=0,
                    anaphylaxis={"drift": bad_drift},
                )
        # The recovery rate must be positive too.
        with self.assertRaises(ValueError):
            ChaosEvent(
                "anaphylaxis",
                at=0,
                duration=10,
                bed=0,
                anaphylaxis={
                    "drift": {"heart_rate": 0.8},
                    "recovery_rate": 0,
                },
            )
        # Defaults: the recovery rate is the largest absolute
        # drift rate unless told otherwise.
        ev = ChaosEvent(
            "anaphylaxis",
            at=0,
            duration=10,
            bed=0,
            anaphylaxis={"drift": {"heart_rate": 0.8, "spo2": -0.25}},
        )
        self.assertEqual(
            ev.anaphylaxis,
            {
                "drift": {"heart_rate": 0.8, "spo2": -0.25},
                "recovery_rate": 0.8,
            },
        )
        ev = ChaosEvent(
            "anaphylaxis",
            at=0,
            duration=10,
            bed=0,
            anaphylaxis=self.ANAPHYLAXIS,
        )
        self.assertEqual(ev.anaphylaxis, self.ANAPHYLAXIS)

    def test_vitals_drift_while_reacting(self):
        ward = self._anaphylaxis_ward()
        snaps = [ward.tick() for _ in range(60)]
        # Nothing drifts before the reaction starts at t=5.
        self.assertEqual(
            snaps[3]["beds"][0]["anaphylaxis_drift"], {}
        )
        # The drift ramps exactly: heart rate 0.8 bpm a tick
        # up, respiratory rate 0.3 a tick up, SpO2 0.25
        # points a tick down, and systolic 0.4 mmHg a tick
        # down from t=5, so 44.0, 16.5, -13.75, and -22.0
        # by t=59 — and the reported vitals carry it, while
        # the control bed never drifts.
        self.assertEqual(
            snaps[4]["beds"][0]["anaphylaxis_drift"],
            {"heart_rate": 0.8, "resp_rate": 0.3,
             "spo2": -0.25, "systolic": -0.4},
        )
        self.assertEqual(
            snaps[58]["beds"][0]["anaphylaxis_drift"],
            {"heart_rate": 44.0, "resp_rate": 16.5,
             "spo2": -13.75, "systolic": -22.0},
        )
        # The collapsing pressure, the racing heart, the fast
        # breathing, and the falling saturation all show in
        # the reading.
        self.assertEqual(snaps[58]["beds"][0]["heart_rate"], 119.36)
        self.assertEqual(snaps[58]["beds"][0]["spo2"], 82.42)
        self.assertEqual(snaps[58]["beds"][0]["resp_rate"], 29.84)
        self.assertEqual(snaps[58]["beds"][0]["systolic"], 88.3)
        self.assertTrue(
            all(
                s["beds"][1]["anaphylaxis_drift"] == {}
                for s in snaps
            )
        )
        # The drift is a real reaction: every NEWS2
        # component the drift touches climbs with it, to a
        # score of 11 (high) at t=59.
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["heart_rate"],
            2,
        )
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["resp_rate"],
            3,
        )
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["spo2"],
            3,
        )
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["systolic"],
            3,
        )
        self.assertEqual(snaps[58]["beds"][0]["news2"]["score"], 11)
        # The per-bed detail: the reaction window and the
        # drift.
        detail = snaps[29]["anaphylaxis"]["beds"][0]
        self.assertTrue(detail["anaphylaxis_active"])
        self.assertEqual(detail["anaphylaxis_until"], 60.0)
        self.assertEqual(
            detail["drift"],
            {"heart_rate": 20.8, "resp_rate": 7.8,
             "spo2": -6.5, "systolic": -10.4},
        )
        self.assertTrue(detail["drifting"])
        summary = snaps[29]["anaphylaxis"]
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(
            summary["max_drift"],
            {"heart_rate": 20.8, "resp_rate": 7.8,
             "spo2": -6.5, "systolic": -10.4},
        )
        # One hook event so far — the reaction started at 5 s
        # and has not ended yet — and no hooks configured, so
        # nothing was invoked.
        self.assertEqual(summary["event_count"], 1)
        self.assertEqual(
            summary["anaphylaxis_hooks"],
            {
                "configured": False,
                "invoked": 0,
                "failed": 0,
                "retries": 0,
                "delivered": 0,
            },
        )

    def test_anaphylaxis_alarm(self):
        ward = self._anaphylaxis_ward()
        snaps = [ward.tick() for _ in range(200)]
        # The alarm raises the tick the reaction starts
        # and clears the tick it ends — the control bed never
        # alarms.
        self.assertNotIn(
            "anaphylaxis", snaps[3]["beds"][0]["alarms"]
        )
        self.assertIn(
            "anaphylaxis", snaps[4]["beds"][0]["alarms"]
        )
        self.assertIn(
            "anaphylaxis", snaps[58]["beds"][0]["alarms"]
        )
        self.assertNotIn(
            "anaphylaxis", snaps[59]["beds"][0]["alarms"]
        )
        self.assertTrue(
            all(
                "anaphylaxis" not in s["beds"][1]["alarms"]
                for s in snaps
            )
        )
        history = list(ward.monitors[0].alarm_history)
        self.assertEqual(
            [a for a in history if a["alarm"] == "anaphylaxis"],
            [{"alarm": "anaphylaxis", "raised_t": 5.0,
              "cleared_t": 60.0}],
        )
        # The drift itself trips the clinical alarms: the
        # saturation falls below 90, and the breathing rate
        # climbs past 24.
        self.assertEqual(
            [a for a in history if a["alarm"] == "low_spo2"][0],
            {"alarm": "low_spo2", "raised_t": 31.0,
             "cleared_t": 72.0},
        )
        self.assertEqual(
            [a for a in history if a["alarm"] == "tachypnea"][0],
            {"alarm": "tachypnea", "raised_t": 35.0,
             "cleared_t": 71.0},
        )

    def test_drift_recovers_after_reaction_ends(self):
        ward = self._anaphylaxis_ward()
        snaps = [ward.tick() for _ in range(200)]
        # The reaction ends at t=60: all four drifts
        # shrink 0.5 a tick from 44.0, 16.5, -13.75, and
        # -22.0, so 43.5, 16.0, -13.25, and -21.5 at t=60,
        # the SpO2 drift is gone at t=87, the respiratory
        # rate drift at t=92, the systolic drift at t=103,
        # and the heart-rate drift — the largest one — at
        # t=147.
        self.assertEqual(
            snaps[59]["beds"][0]["anaphylaxis_drift"],
            {"heart_rate": 43.5, "resp_rate": 16.0,
             "spo2": -13.25, "systolic": -21.5},
        )
        self.assertEqual(
            snaps[62]["beds"][0]["anaphylaxis_drift"],
            {"heart_rate": 42.0, "resp_rate": 14.5,
             "spo2": -11.75, "systolic": -20.0},
        )
        self.assertEqual(
            snaps[86]["beds"][0]["anaphylaxis_drift"],
            {"heart_rate": 30.0, "resp_rate": 2.5,
             "systolic": -8.0},
        )
        self.assertEqual(
            snaps[91]["beds"][0]["anaphylaxis_drift"],
            {"heart_rate": 27.5, "systolic": -5.5},
        )
        self.assertEqual(
            snaps[102]["beds"][0]["anaphylaxis_drift"],
            {"heart_rate": 22.0},
        )
        self.assertEqual(
            snaps[146]["beds"][0]["anaphylaxis_drift"], {}
        )
        self.assertFalse(
            snaps[146]["anaphylaxis"]["beds"][0]["drifting"]
        )
        self.assertEqual(
            snaps[146]["anaphylaxis"]["beds_drifting"], 0
        )
        self.assertEqual(
            snaps[146]["anaphylaxis"]["max_drift"], {}
        )

    def test_drift_clears_on_new_admission(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "anaphylaxis",
                    at=5,
                    duration=55,
                    bed=0,
                    anaphylaxis=self.ANAPHYLAXIS,
                )
            ],
            seed=42,
            cleaning_s=1.0,
        )
        for _ in range(30):
            ward.tick()
        m = ward.monitors[0]
        self.assertEqual(
            m.anaphylaxis_drift,
            {"heart_rate": 20.8, "resp_rate": 7.8,
             "spo2": -6.5, "systolic": -10.4},
        )
        # Discharged, cleaned, and re-admitted — the new patient
        # starts with no drift, even though the reaction
        # is still running.
        ward.discharge(0)
        ward.tick()
        ward.admit(0, profile="stable")
        self.assertEqual(m.anaphylaxis_drift, {})

    def test_anaphylaxis_summary_and_endpoint(self):
        ward = self._anaphylaxis_ward()
        snaps = [ward.tick() for _ in range(40)]
        summary = snaps[39]["anaphylaxis"]
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(
            summary["max_drift"],
            {"heart_rate": 28.8, "resp_rate": 10.8,
             "spo2": -9.0, "systolic": -14.4},
        )
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/anaphylaxis")
            self.assertEqual(status, 200)
            self.assertEqual(
                json.loads(body)["beds"][0]["drift"],
                {"heart_rate": 28.8, "resp_rate": 10.8,
                 "spo2": -9.0, "systolic": -14.4},
            )
            self.assertEqual(
                json.loads(body)["beds_affected"], 1
            )
        finally:
            server.shutdown()
            server.server_close()
        # 503 while partitioned, like the other live endpoints.
        partitioned = Ward(
            beds=2,
            chaos=[ChaosEvent("partition", at=1, duration=5)],
            seed=4,
        )
        partitioned.tick()  # t=1: partitioned
        server, port = serve_in_thread(partitioned)
        try:
            status, body = get(port, "/anaphylaxis")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_websocket_carries_anaphylaxis(self):
        ward = self._anaphylaxis_ward()
        for _ in range(10):
            ward.tick()  # t=10: the drift is 4.8 HR, 1.8 resp, -1.5 spo2, -2.4 sys
        server, port = serve_in_thread(ward)
        try:
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                # The frame is the next tick, t=11, so the drift
                # has grown one more step past the t=10 tick.
                self.assertEqual(
                    msg["anaphylaxis"]["beds_affected"], 1
                )
                self.assertEqual(
                    msg["anaphylaxis"]["beds"][0]["drift"],
                    {"heart_rate": 5.6, "resp_rate": 2.1,
                     "spo2": -1.75, "systolic": -2.8},
                )
                self.assertEqual(
                    msg["beds"][0]["anaphylaxis_drift"],
                    {"heart_rate": 5.6, "resp_rate": 2.1,
                     "spo2": -1.75, "systolic": -2.8},
                )
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_summary_reports_anaphylaxis(self):
        ward = self._anaphylaxis_ward()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(40):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(
            summary["anaphylaxis"],
            {
                "beds_affected": 1,
                "beds_drifting": 1,
                "max_drift": {
                    "heart_rate": 28.8,
                    "resp_rate": 10.8,
                    "spo2": -9.0,
                    "systolic": -14.4,
                },
                "beds": {
                    "0": {
                        "heart_rate": 28.8,
                        "resp_rate": 10.8,
                        "spo2": -9.0,
                        "systolic": -14.4,
                    }
                },
                "event_count": 1,
                "anaphylaxis_hooks": {
                    "configured": False,
                    "invoked": 0,
                    "failed": 0,
                    "retries": 0,
                    "delivered": 0,
                },
            },
        )

    def test_scenario_file_loads_and_runs(self):
        cfg = load_scenario("scenarios/anaphylaxis.json")
        self.assertEqual(len(cfg["chaos"]), 1)
        self.assertEqual(cfg["chaos"][0].type, "anaphylaxis")
        self.assertEqual(cfg["chaos"][0].anaphylaxis, self.ANAPHYLAXIS)
        ward = build_ward(cfg, seed=42)
        snaps = [ward.tick() for _ in range(200)]
        # Bed 0 reacts from t=5 to t=60 — the heart rate
        # climbs 0.8 bpm a tick, the respiratory rate 0.3 a
        # tick, the SpO2 falls 0.25 points a tick, and the
        # systolic pressure falls 0.4 mmHg a tick, to
        # 44.0, 16.5, -13.75, and -22.0 at t=59, then all four
        # recover 0.5 a tick once the reaction ends and
        # are back to zero by t=147, while bed 1, not
        # targeted, never drifts.
        self.assertEqual(
            snaps[58]["anaphylaxis"]["beds_affected"], 1
        )
        self.assertEqual(
            snaps[58]["anaphylaxis"]["beds_drifting"], 1
        )
        self.assertEqual(
            snaps[58]["beds"][0]["anaphylaxis_drift"],
            {"heart_rate": 44.0, "resp_rate": 16.5,
             "spo2": -13.75, "systolic": -22.0},
        )
        self.assertEqual(
            snaps[58]["beds"][1]["anaphylaxis_drift"], {}
        )
        self.assertEqual(
            snaps[146]["beds"][0]["anaphylaxis_drift"], {}
        )
        # The anaphylaxis alarm raises at 5 s and clears at 60 s,
        # when the reaction ends.
        self.assertEqual(
            [a for a in ward.monitors[0].alarm_history
             if a["alarm"] == "anaphylaxis"],
            [{"alarm": "anaphylaxis", "raised_t": 5.0,
              "cleared_t": 60.0}],
        )
        # Seeded, so a second run reproduces every tick.
        ward2 = build_ward(cfg, seed=42)
        snaps2 = [ward2.tick() for _ in range(200)]
        self.assertEqual(snaps, snaps2)


class TestHemorrhage(unittest.TestCase):
    # Hemorrhage: bed 0's patient starts bleeding at t=5
    # for 55 s, so the patient deteriorates — their systolic
    # pressure falls 0.4 mmHg a tick, their diastolic
    # pressure falls 0.3 mmHg a tick, their heart rate
    # climbs 0.8 bpm a tick to compensate, and their
    # respiratory rate climbs 0.2 a tick while the bleeding
    # runs, then all four recover 0.5 a tick once the
    # bleeding is controlled — and a hemorrhage alarm raises
    # until the bleeding stops. Bed 1, not targeted, is
    # untouched.
    HEMORRHAGE = {
        "drift": {"heart_rate": 0.8, "resp_rate": 0.2,
                  "systolic": -0.4, "diastolic": -0.3},
        "recovery_rate": 0.5,
    }

    def _hemorrhage_ward(self):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "hemorrhage",
                    at=5,
                    duration=55,
                    bed=0,
                    hemorrhage=self.HEMORRHAGE,
                )
            ],
            seed=42,
        )

    def test_hemorrhage_config_validation(self):
        # A hemorrhage event needs a hemorrhage config.
        with self.assertRaises(ValueError):
            ChaosEvent("hemorrhage", at=0, duration=10, bed=0)
        with self.assertRaises(ValueError):
            ChaosEvent(
                "hemorrhage",
                at=0,
                duration=10,
                bed=0,
                hemorrhage="laceration",
            )
        # The drift map is required: unknown vitals and all-zero
        # rates are rejected, like a sensor drift.
        for bad_drift in (None, {}, {"heart_rate": 0}, {"wbc": 0.5}):
            with self.assertRaises(ValueError):
                ChaosEvent(
                    "hemorrhage",
                    at=0,
                    duration=10,
                    bed=0,
                    hemorrhage={"drift": bad_drift},
                )
        # The recovery rate must be positive too.
        with self.assertRaises(ValueError):
            ChaosEvent(
                "hemorrhage",
                at=0,
                duration=10,
                bed=0,
                hemorrhage={
                    "drift": {"heart_rate": 0.8},
                    "recovery_rate": 0,
                },
            )
        # Defaults: the recovery rate is the largest absolute
        # drift rate unless told otherwise.
        ev = ChaosEvent(
            "hemorrhage",
            at=0,
            duration=10,
            bed=0,
            hemorrhage={"drift": {"heart_rate": 0.8, "systolic": -0.4}},
        )
        self.assertEqual(
            ev.hemorrhage,
            {
                "drift": {"heart_rate": 0.8, "systolic": -0.4},
                "recovery_rate": 0.8,
            },
        )
        ev = ChaosEvent(
            "hemorrhage",
            at=0,
            duration=10,
            bed=0,
            hemorrhage=self.HEMORRHAGE,
        )
        self.assertEqual(ev.hemorrhage, self.HEMORRHAGE)

    def test_vitals_drift_while_bleeding(self):
        ward = self._hemorrhage_ward()
        snaps = [ward.tick() for _ in range(60)]
        # Nothing drifts before the bleeding starts at t=5.
        self.assertEqual(
            snaps[3]["beds"][0]["hemorrhage_drift"], {}
        )
        # The drift ramps exactly: heart rate 0.8 bpm a tick
        # up, respiratory rate 0.2 a tick up, systolic
        # 0.4 mmHg a tick down, and diastolic 0.3 mmHg a tick
        # down from t=5, so 44.0, 11.0, -22.0, and -16.5
        # by t=59 — and the reported vitals carry it, while
        # the control bed never drifts.
        self.assertEqual(
            snaps[4]["beds"][0]["hemorrhage_drift"],
            {"heart_rate": 0.8, "resp_rate": 0.2,
             "systolic": -0.4, "diastolic": -0.3},
        )
        self.assertEqual(
            snaps[58]["beds"][0]["hemorrhage_drift"],
            {"heart_rate": 44.0, "resp_rate": 11.0,
             "systolic": -22.0, "diastolic": -16.5},
        )
        # The falling pressure, the racing heart, the fast
        # breathing, and the thinning diastolic all show in
        # the reading.
        self.assertEqual(snaps[58]["beds"][0]["heart_rate"], 119.36)
        self.assertEqual(snaps[58]["beds"][0]["resp_rate"], 24.34)
        self.assertEqual(snaps[58]["beds"][0]["systolic"], 88.3)
        self.assertEqual(snaps[58]["beds"][0]["diastolic"], 58.02)
        self.assertTrue(
            all(
                s["beds"][1]["hemorrhage_drift"] == {}
                for s in snaps
            )
        )
        # The drift is a real bleed: every NEWS2
        # component the drift touches climbs with it, to a
        # score of 8 (high) at t=59.
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["heart_rate"],
            2,
        )
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["resp_rate"],
            3,
        )
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["systolic"],
            3,
        )
        self.assertEqual(snaps[58]["beds"][0]["news2"]["score"], 8)
        # The per-bed detail: the bleeding window and the
        # drift.
        detail = snaps[29]["hemorrhage"]["beds"][0]
        self.assertTrue(detail["hemorrhage_active"])
        self.assertEqual(detail["hemorrhage_until"], 60.0)
        self.assertEqual(
            detail["drift"],
            {"heart_rate": 20.8, "resp_rate": 5.2,
             "systolic": -10.4, "diastolic": -7.8},
        )
        self.assertTrue(detail["drifting"])
        summary = snaps[29]["hemorrhage"]
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(
            summary["max_drift"],
            {"heart_rate": 20.8, "resp_rate": 5.2,
             "systolic": -10.4, "diastolic": -7.8},
        )

    def test_hemorrhage_alarm(self):
        ward = self._hemorrhage_ward()
        snaps = [ward.tick() for _ in range(200)]
        # The alarm raises the tick the bleeding starts
        # and clears the tick it is controlled — the control
        # bed never alarms.
        self.assertNotIn(
            "hemorrhage", snaps[3]["beds"][0]["alarms"]
        )
        self.assertIn(
            "hemorrhage", snaps[4]["beds"][0]["alarms"]
        )
        self.assertIn(
            "hemorrhage", snaps[58]["beds"][0]["alarms"]
        )
        self.assertNotIn(
            "hemorrhage", snaps[59]["beds"][0]["alarms"]
        )
        self.assertTrue(
            all(
                "hemorrhage" not in s["beds"][1]["alarms"]
                for s in snaps
            )
        )
        history = list(ward.monitors[0].alarm_history)
        self.assertEqual(
            [a for a in history if a["alarm"] == "hemorrhage"],
            [{"alarm": "hemorrhage", "raised_t": 5.0,
              "cleared_t": 60.0}],
        )
        # The drift itself trips the clinical alarms: the
        # breathing rate climbs past 24, and the systolic
        # pressure falls below 90.
        self.assertEqual(
            [a for a in history if a["alarm"] == "tachypnea"][0],
            {"alarm": "tachypnea", "raised_t": 46.0,
             "cleared_t": 56.0},
        )
        self.assertEqual(
            [a for a in history if a["alarm"] == "hypotension"][0],
            {"alarm": "hypotension", "raised_t": 58.0,
             "cleared_t": 60.0},
        )

    def test_drift_recovers_after_bleeding_controlled(self):
        ward = self._hemorrhage_ward()
        snaps = [ward.tick() for _ in range(200)]
        # The bleeding is controlled at t=60: all four drifts
        # shrink 0.5 a tick from 44.0, 11.0, -22.0, and
        # -16.5, so 43.5, 10.5, -21.5, and -16.0 at t=60,
        # the respiratory-rate drift is gone at t=81, the
        # diastolic drift at t=92, the systolic drift at
        # t=103, and the heart-rate drift — the largest one —
        # at t=147.
        self.assertEqual(
            snaps[59]["beds"][0]["hemorrhage_drift"],
            {"heart_rate": 43.5, "resp_rate": 10.5,
             "systolic": -21.5, "diastolic": -16.0},
        )
        self.assertEqual(
            snaps[62]["beds"][0]["hemorrhage_drift"],
            {"heart_rate": 42.0, "resp_rate": 9.0,
             "systolic": -20.0, "diastolic": -14.5},
        )
        self.assertEqual(
            snaps[86]["beds"][0]["hemorrhage_drift"],
            {"heart_rate": 30.0, "systolic": -8.0,
             "diastolic": -2.5},
        )
        self.assertEqual(
            snaps[91]["beds"][0]["hemorrhage_drift"],
            {"heart_rate": 27.5, "systolic": -5.5},
        )
        self.assertEqual(
            snaps[102]["beds"][0]["hemorrhage_drift"],
            {"heart_rate": 22.0},
        )
        self.assertEqual(
            snaps[146]["beds"][0]["hemorrhage_drift"], {}
        )
        self.assertFalse(
            snaps[146]["hemorrhage"]["beds"][0]["drifting"]
        )
        self.assertEqual(
            snaps[146]["hemorrhage"]["beds_drifting"], 0
        )
        self.assertEqual(
            snaps[146]["hemorrhage"]["max_drift"], {}
        )

    def test_drift_clears_on_new_admission(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "hemorrhage",
                    at=5,
                    duration=55,
                    bed=0,
                    hemorrhage=self.HEMORRHAGE,
                )
            ],
            seed=42,
            cleaning_s=1.0,
        )
        for _ in range(30):
            ward.tick()
        m = ward.monitors[0]
        self.assertEqual(
            m.hemorrhage_drift,
            {"heart_rate": 20.8, "resp_rate": 5.2,
             "systolic": -10.4, "diastolic": -7.8},
        )
        # Discharged, cleaned, and re-admitted — the new patient
        # starts with no drift, even though the bleeding
        # is still running.
        ward.discharge(0)
        ward.tick()
        ward.admit(0, profile="stable")
        self.assertEqual(m.hemorrhage_drift, {})

    def test_hemorrhage_summary_and_endpoint(self):
        ward = self._hemorrhage_ward()
        snaps = [ward.tick() for _ in range(40)]
        summary = snaps[39]["hemorrhage"]
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(
            summary["max_drift"],
            {"heart_rate": 28.8, "resp_rate": 7.2,
             "systolic": -14.4, "diastolic": -10.8},
        )
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/hemorrhage")
            self.assertEqual(status, 200)
            self.assertEqual(
                json.loads(body)["beds"][0]["drift"],
                {"heart_rate": 28.8, "resp_rate": 7.2,
                 "systolic": -14.4, "diastolic": -10.8},
            )
            self.assertEqual(
                json.loads(body)["beds_affected"], 1
            )
        finally:
            server.shutdown()
            server.server_close()
        # 503 while partitioned, like the other live endpoints.
        partitioned = Ward(
            beds=2,
            chaos=[ChaosEvent("partition", at=1, duration=5)],
            seed=4,
        )
        partitioned.tick()  # t=1: partitioned
        server, port = serve_in_thread(partitioned)
        try:
            status, body = get(port, "/hemorrhage")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_websocket_carries_hemorrhage(self):
        ward = self._hemorrhage_ward()
        for _ in range(10):
            ward.tick()  # t=10: the drift is 4.8 HR, 1.2 resp, -2.4 sys, -1.8 dia
        server, port = serve_in_thread(ward)
        try:
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                # The frame is the next tick, t=11, so the drift
                # has grown one more step past the t=10 tick.
                self.assertEqual(
                    msg["hemorrhage"]["beds_affected"], 1
                )
                self.assertEqual(
                    msg["hemorrhage"]["beds"][0]["drift"],
                    {"heart_rate": 5.6, "resp_rate": 1.4,
                     "systolic": -2.8, "diastolic": -2.1},
                )
                self.assertEqual(
                    msg["beds"][0]["hemorrhage_drift"],
                    {"heart_rate": 5.6, "resp_rate": 1.4,
                     "systolic": -2.8, "diastolic": -2.1},
                )
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_summary_reports_hemorrhage(self):
        ward = self._hemorrhage_ward()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(40):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(
            summary["hemorrhage"],
            {
                "beds_affected": 1,
                "beds_drifting": 1,
                "max_drift": {
                    "heart_rate": 28.8,
                    "resp_rate": 7.2,
                    "systolic": -14.4,
                    "diastolic": -10.8,
                },
                "beds": {
                    "0": {
                        "heart_rate": 28.8,
                        "resp_rate": 7.2,
                        "systolic": -14.4,
                        "diastolic": -10.8,
                    }
                },
            },
        )

    def test_scenario_file_loads_and_runs(self):
        cfg = load_scenario("scenarios/hemorrhage.json")
        self.assertEqual(len(cfg["chaos"]), 1)
        self.assertEqual(cfg["chaos"][0].type, "hemorrhage")
        self.assertEqual(cfg["chaos"][0].hemorrhage, self.HEMORRHAGE)
        ward = build_ward(cfg, seed=42)
        snaps = [ward.tick() for _ in range(200)]
        # Bed 0 bleeds from t=5 to t=60 — the heart rate
        # climbs 0.8 bpm a tick, the respiratory rate 0.2 a
        # tick, the systolic pressure falls 0.4 mmHg a tick,
        # and the diastolic pressure falls 0.3 mmHg a tick,
        # to 44.0, 11.0, -22.0, and -16.5 at t=59, then all
        # four recover 0.5 a tick once the bleeding is
        # controlled and are back to zero by t=147, while
        # bed 1, not targeted, never drifts.
        self.assertEqual(
            snaps[58]["hemorrhage"]["beds_affected"], 1
        )
        self.assertEqual(
            snaps[58]["hemorrhage"]["beds_drifting"], 1
        )
        self.assertEqual(
            snaps[58]["beds"][0]["hemorrhage_drift"],
            {"heart_rate": 44.0, "resp_rate": 11.0,
             "systolic": -22.0, "diastolic": -16.5},
        )
        self.assertEqual(
            snaps[58]["beds"][1]["hemorrhage_drift"], {}
        )
        self.assertEqual(
            snaps[146]["beds"][0]["hemorrhage_drift"], {}
        )
        # The hemorrhage alarm raises at 5 s and clears at 60 s,
        # when the bleeding is controlled.
        self.assertEqual(
            [a for a in ward.monitors[0].alarm_history
             if a["alarm"] == "hemorrhage"],
            [{"alarm": "hemorrhage", "raised_t": 5.0,
              "cleared_t": 60.0}],
        )
        # Seeded, so a second run reproduces every tick.
        ward2 = build_ward(cfg, seed=42)
        snaps2 = [ward2.tick() for _ in range(200)]
        self.assertEqual(snaps, snaps2)


class TestSepsisHooks(unittest.TestCase):
    # Sepsis hooks: a patient's infection taking hold or the
    # patient stabilising again fires the ward's sepsis_hooks
    # — the same webhook/callback machinery as the NEWS2 hooks
    # — so something outside the ward hears a patient go
    # septic and stabilise on treatment. A callback can use
    # the start to page the sepsis team: the patient is
    # deteriorating now, and will keep drifting until the
    # deterioration ends.
    SEPSIS = {
        "drift": {"heart_rate": 0.8, "resp_rate": 0.25,
                  "systolic": -0.4, "temperature": 0.03},
        "recovery_rate": 0.5,
    }

    def _sepsis_hook_ward(self, hooks=None):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "sepsis",
                    at=5,
                    duration=55,
                    bed=0,
                    sepsis=self.SEPSIS,
                )
            ],
            seed=42,
            sepsis_hooks=hooks,
        )

    def test_validate_sepsis_hooks(self):
        hooks = validate_sepsis_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "sepsis")
        custom = validate_sepsis_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "sepsis")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_sepsis_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_sepsis_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_sepsis_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_sepsis_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_sepsis_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_sepsis_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the patient still deteriorates
        # and stabilises again, and each event is recorded
        # with no hook invoked.
        ward = self._sepsis_hook_ward()
        self.assertFalse(ward.sepsis_hooks.configured)
        for _ in range(65):
            ward.tick()
        summary = ward.sepsis_summary()
        self.assertEqual(summary["event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("sepsis_started", 5.0),
                ("sepsis_ended", 60.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["sepsis_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["sepsis"]["event_count"], 2
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._sepsis_hook_ward({"callback": seen.append})
        self.assertTrue(ward.sepsis_hooks.configured)
        snap = None
        for _ in range(65):
            snap = ward.tick()
        # Two events over the run: the infection takes hold at
        # 5 s and the patient stabilises at 60 s. The vitals
        # drift every tick in between, but the deterioration
        # itself fires once on start and once on end, not once
        # a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("sepsis_started", 5.0),
                ("sepsis_ended", 60.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "sepsis_started",
                "t": 5.0,
                "at": 5.0,
                "ends": 60.0,
                "duration": 55,
                "beds": [0],
                "sepsis": self.SEPSIS,
            },
        )
        self.assertEqual(end["event"], "sepsis_ended")
        self.assertEqual(end["t"], 60.0)
        self.assertEqual(end["beds"], [0])
        self.assertEqual(end["sepsis"], self.SEPSIS)
        # Every event records the invocation.
        summary = ward.sepsis_summary()
        self.assertEqual(summary["event_count"], 2)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["sepsis_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )
        # The deterioration really ran: at the end of the run
        # the patient is stabilising, the drift is shrinking
        # back toward zero, and the sepsis beds list is empty.
        self.assertEqual(summary["beds_affected"], 0)
        self.assertFalse(snap["sepsis"]["beds"][0]["sepsis_active"])

    def test_sepsis_window_drifts_the_patient(self):
        # While the window is open the bed's patient is
        # deteriorating and the sepsis alarm is raised; bed 1
        # keeps ticking untouched.
        ward = self._sepsis_hook_ward()
        live = None
        for _ in range(4):
            live = ward.tick()
        self.assertEqual(live["beds"][0]["sepsis_drift"], {})
        self.assertNotIn("sepsis", live["beds"][0]["alarms"])
        deteriorating = None
        for _ in range(6):
            deteriorating = ward.tick()
        self.assertIn(
            "sepsis", deteriorating["beds"][0]["alarms"]
        )
        self.assertNotIn(
            "sepsis", deteriorating["beds"][1]["alarms"]
        )
        self.assertEqual(
            deteriorating["beds"][0]["sepsis_drift"],
            {"heart_rate": 4.8, "resp_rate": 1.5,
             "systolic": -2.4, "temperature": 0.18},
        )
        summary = ward.sepsis_summary()
        self.assertEqual(summary["beds_affected"], 1)
        self.assertTrue(summary["beds"][0]["sepsis_active"])
        self.assertEqual(summary["beds"][0]["sepsis_until"], 60.0)

    def test_start_and_end_fire_again_for_a_second_window(self):
        # Two sepsis windows on the same bed: the start and
        # the end fire once per window — the engine tracks
        # each event separately, so the second window fires
        # again.
        seen = []
        ward = Ward(
            beds=1,
            profiles=["stable"],
            chaos=[
                ChaosEvent(
                    "sepsis",
                    at=5,
                    duration=10,
                    bed=0,
                    sepsis=self.SEPSIS,
                ),
                ChaosEvent(
                    "sepsis",
                    at=30,
                    duration=10,
                    bed=0,
                    sepsis=self.SEPSIS,
                ),
            ],
            seed=42,
            sepsis_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("sepsis_started", 5.0),
                ("sepsis_ended", 15.0),
                ("sepsis_started", 30.0),
                ("sepsis_ended", 40.0),
            ],
        )
        self.assertEqual(
            ward.sepsis_summary()[
                "sepsis_hooks"
            ],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._sepsis_hook_ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: the window opens, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertIn("sepsis", snap["beds"][0]["alarms"])
        event = ward.sepsis_summary()["events"][0]
        self.assertEqual(event["event"], "sepsis_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.sepsis_summary()[
            "sepsis_hooks"
        ]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._sepsis_hook_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(65):
                ward.tick()
            self.assertTrue(ward.sepsis_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("sepsis_started", 5.0),
                    ("sepsis_ended", 60.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "sepsis_started"][0]
            self.assertEqual(start["beds"], [0])
            self.assertEqual(start["sepsis"], self.SEPSIS)
            summary = ward.sepsis_summary()
            self.assertEqual(
                summary["sepsis_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_sepsis_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "sepsis-hooks.json"
            )
        )
        self.assertTrue(cfg["sepsis_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["sepsis_hooks"] = (
                validate_sepsis_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(65):
                    snap = ward.tick()
            self.assertTrue(ward.sepsis_hooks.wait(timeout=5))
            # Two events over the run: the infection takes hold
            # at 5 s and the patient stabilises at 60 s. The
            # deliveries run in separate daemon threads, so
            # their arrival order at the stub is not guaranteed
            # — sort by event time before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("sepsis_started", 5.0, None),
                    ("sepsis_ended", 60.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["sepsis"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.sepsis_summary()
            self.assertEqual(summary["event_count"], 2)
            self.assertEqual(
                summary["sepsis_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["sepsis"]["event_count"], 2)
            self.assertTrue(
                run["sepsis"]["sepsis_hooks"][
                    "configured"
                ]
            )
            self.assertEqual(
                run["sepsis"]["sepsis_hooks"][
                    "invoked"
                ],
                2,
            )
        finally:
            server.shutdown()
            server.server_close()


class TestAnaphylaxisHooks(unittest.TestCase):
    # Anaphylaxis hooks: a patient's allergic reaction taking
    # hold or the patient stabilising again fires the ward's
    # anaphylaxis_hooks — the same webhook/callback machinery
    # as the NEWS2 hooks — so something outside the ward hears
    # a patient react and stabilise on treatment. A callback
    # can use the start to page the crash team: the patient is
    # reacting now, and will keep drifting until the reaction
    # ends.
    ANAPHYLAXIS = {
        "drift": {"heart_rate": 0.8, "resp_rate": 0.3,
                  "spo2": -0.25, "systolic": -0.4},
        "recovery_rate": 0.5,
    }

    def _anaphylaxis_hook_ward(self, hooks=None):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "anaphylaxis",
                    at=5,
                    duration=55,
                    bed=0,
                    anaphylaxis=self.ANAPHYLAXIS,
                )
            ],
            seed=42,
            anaphylaxis_hooks=hooks,
        )

    def test_validate_anaphylaxis_hooks(self):
        hooks = validate_anaphylaxis_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "anaphylaxis")
        custom = validate_anaphylaxis_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "anaphylaxis")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_anaphylaxis_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_anaphylaxis_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_anaphylaxis_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_anaphylaxis_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_anaphylaxis_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_anaphylaxis_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the patient still reacts and
        # stabilises again, and each event is recorded with
        # no hook invoked.
        ward = self._anaphylaxis_hook_ward()
        self.assertFalse(ward.anaphylaxis_hooks.configured)
        for _ in range(65):
            ward.tick()
        summary = ward.anaphylaxis_summary()
        self.assertEqual(summary["event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("anaphylaxis_started", 5.0),
                ("anaphylaxis_ended", 60.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["anaphylaxis_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["anaphylaxis"]["event_count"], 2
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._anaphylaxis_hook_ward({"callback": seen.append})
        self.assertTrue(ward.anaphylaxis_hooks.configured)
        snap = None
        for _ in range(65):
            snap = ward.tick()
        # Two events over the run: the reaction takes hold at
        # 5 s and the patient stabilises at 60 s. The vitals
        # drift every tick in between, but the reaction itself
        # fires once on start and once on end, not once a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("anaphylaxis_started", 5.0),
                ("anaphylaxis_ended", 60.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "anaphylaxis_started",
                "t": 5.0,
                "at": 5.0,
                "ends": 60.0,
                "duration": 55,
                "beds": [0],
                "anaphylaxis": self.ANAPHYLAXIS,
            },
        )
        self.assertEqual(end["event"], "anaphylaxis_ended")
        self.assertEqual(end["t"], 60.0)
        self.assertEqual(end["beds"], [0])
        self.assertEqual(end["anaphylaxis"], self.ANAPHYLAXIS)
        # Every event records the invocation.
        summary = ward.anaphylaxis_summary()
        self.assertEqual(summary["event_count"], 2)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["anaphylaxis_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )
        # The reaction really ran: at the end of the run the
        # patient is stabilising, the drift is shrinking back
        # toward zero, and the anaphylaxis beds list is empty.
        self.assertEqual(summary["beds_affected"], 0)
        self.assertFalse(snap["anaphylaxis"]["beds"][0]["anaphylaxis_active"])

    def test_anaphylaxis_window_drifts_the_patient(self):
        # While the window is open the bed's patient is
        # reacting and the anaphylaxis alarm is raised; bed 1
        # keeps ticking untouched.
        ward = self._anaphylaxis_hook_ward()
        live = None
        for _ in range(4):
            live = ward.tick()
        self.assertEqual(live["beds"][0]["anaphylaxis_drift"], {})
        self.assertNotIn("anaphylaxis", live["beds"][0]["alarms"])
        reacting = None
        for _ in range(6):
            reacting = ward.tick()
        self.assertIn(
            "anaphylaxis", reacting["beds"][0]["alarms"]
        )
        self.assertNotIn(
            "anaphylaxis", reacting["beds"][1]["alarms"]
        )
        self.assertEqual(
            reacting["beds"][0]["anaphylaxis_drift"],
            {"heart_rate": 4.8, "resp_rate": 1.8,
             "spo2": -1.5, "systolic": -2.4},
        )
        summary = ward.anaphylaxis_summary()
        self.assertEqual(summary["beds_affected"], 1)
        self.assertTrue(summary["beds"][0]["anaphylaxis_active"])
        self.assertEqual(summary["beds"][0]["anaphylaxis_until"], 60.0)

    def test_start_and_end_fire_again_for_a_second_window(self):
        # Two anaphylaxis windows on the same bed: the start
        # and the end fire once per window — the engine tracks
        # each event separately, so the second window fires
        # again.
        seen = []
        ward = Ward(
            beds=1,
            profiles=["stable"],
            chaos=[
                ChaosEvent(
                    "anaphylaxis",
                    at=5,
                    duration=10,
                    bed=0,
                    anaphylaxis=self.ANAPHYLAXIS,
                ),
                ChaosEvent(
                    "anaphylaxis",
                    at=30,
                    duration=10,
                    bed=0,
                    anaphylaxis=self.ANAPHYLAXIS,
                ),
            ],
            seed=42,
            anaphylaxis_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("anaphylaxis_started", 5.0),
                ("anaphylaxis_ended", 15.0),
                ("anaphylaxis_started", 30.0),
                ("anaphylaxis_ended", 40.0),
            ],
        )
        self.assertEqual(
            ward.anaphylaxis_summary()[
                "anaphylaxis_hooks"
            ],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._anaphylaxis_hook_ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: the window opens, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertIn("anaphylaxis", snap["beds"][0]["alarms"])
        event = ward.anaphylaxis_summary()["events"][0]
        self.assertEqual(event["event"], "anaphylaxis_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.anaphylaxis_summary()[
            "anaphylaxis_hooks"
        ]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._anaphylaxis_hook_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(65):
                ward.tick()
            self.assertTrue(ward.anaphylaxis_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("anaphylaxis_started", 5.0),
                    ("anaphylaxis_ended", 60.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "anaphylaxis_started"][0]
            self.assertEqual(start["beds"], [0])
            self.assertEqual(start["anaphylaxis"], self.ANAPHYLAXIS)
            summary = ward.anaphylaxis_summary()
            self.assertEqual(
                summary["anaphylaxis_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_anaphylaxis_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "anaphylaxis-hooks.json"
            )
        )
        self.assertTrue(cfg["anaphylaxis_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["anaphylaxis_hooks"] = (
                validate_anaphylaxis_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(65):
                    snap = ward.tick()
            self.assertTrue(ward.anaphylaxis_hooks.wait(timeout=5))
            # Two events over the run: the reaction takes hold
            # at 5 s and the patient stabilises at 60 s. The
            # deliveries run in separate daemon threads, so
            # their arrival order at the stub is not guaranteed
            # — sort by event time before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("anaphylaxis_started", 5.0, None),
                    ("anaphylaxis_ended", 60.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["anaphylaxis"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.anaphylaxis_summary()
            self.assertEqual(summary["event_count"], 2)
            self.assertEqual(
                summary["anaphylaxis_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["anaphylaxis"]["event_count"], 2)
            self.assertTrue(
                run["anaphylaxis"]["anaphylaxis_hooks"][
                    "configured"
                ]
            )
            self.assertEqual(
                run["anaphylaxis"]["anaphylaxis_hooks"][
                    "invoked"
                ],
                2,
            )
        finally:
            server.shutdown()
            server.server_close()


class TestDialysisFailure(unittest.TestCase):
    # A dialysis failure: bed 0's dialysis machine stops from
    # t=5 for 55 s, so the patient loses renal replacement —
    # their heart rate climbs 0.5 bpm a tick and their systolic
    # pressure 0.4 mmHg a tick while the machine is down, then
    # both recover 0.5 a tick once it restarts — and a
    # dialysis_failure alarm raises until the machine is
    # running again. Bed 1, not on dialysis, has no machine
    # to fail and never drifts.
    DIAL = {
        "drift": {"heart_rate": 0.5, "systolic": 0.4},
        "recovery_rate": 0.5,
    }

    def _dial_ward(self):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            dialysis=[True, False],
            chaos=[
                ChaosEvent(
                    "dialysis_failure",
                    at=5,
                    duration=55,
                    bed=0,
                    dialysis=self.DIAL,
                )
            ],
            seed=42,
        )

    def test_dialysis_config_validation(self):
        # A dialysis-failure event needs a dialysis config.
        with self.assertRaises(ValueError):
            ChaosEvent("dialysis_failure", at=0, duration=10, bed=0)
        with self.assertRaises(ValueError):
            ChaosEvent(
                "dialysis_failure",
                at=0,
                duration=10,
                bed=0,
                dialysis="heart_rate",
            )
        # The drift map is required: unknown vitals and all-zero
        # rates are rejected, like a sensor drift.
        for bad_drift in (None, {}, {"heart_rate": 0}, {"wbc": 0.5}):
            with self.assertRaises(ValueError):
                ChaosEvent(
                    "dialysis_failure",
                    at=0,
                    duration=10,
                    bed=0,
                    dialysis={"drift": bad_drift},
                )
        # The recovery rate must be positive too.
        with self.assertRaises(ValueError):
            ChaosEvent(
                "dialysis_failure",
                at=0,
                duration=10,
                bed=0,
                dialysis={
                    "drift": {"heart_rate": 0.5},
                    "recovery_rate": 0,
                },
            )
        # Defaults: the recovery rate is the largest absolute
        # drift rate unless told otherwise.
        ev = ChaosEvent(
            "dialysis_failure",
            at=0,
            duration=10,
            bed=0,
            dialysis={"drift": {"heart_rate": 0.5, "systolic": 0.4}},
        )
        self.assertEqual(
            ev.dialysis,
            {
                "drift": {"heart_rate": 0.5, "systolic": 0.4},
                "recovery_rate": 0.5,
            },
        )
        ev = ChaosEvent(
            "dialysis_failure",
            at=0,
            duration=10,
            bed=0,
            dialysis=self.DIAL,
        )
        self.assertEqual(ev.dialysis, self.DIAL)

    def test_dialysis_validation(self):
        # A dialysis flag is a bool, off by default.
        with self.assertRaises(ValueError):
            Monitor(0, on_dialysis="yes")
        self.assertTrue(Monitor(0, on_dialysis=True).on_dialysis)
        self.assertFalse(Monitor(0).on_dialysis)

    def test_vitals_drift_while_machine_down(self):
        ward = self._dial_ward()
        snaps = [ward.tick() for _ in range(60)]
        # Nothing drifts before the machine fails at t=5.
        self.assertEqual(
            snaps[3]["beds"][0]["dialysis_failure_drift"], {}
        )
        # The drift ramps exactly: heart rate 0.5 bpm a tick up
        # and systolic 0.4 mmHg a tick up from t=5, so +27.5 and
        # +22.0 by t=59 — and the reported vitals carry it,
        # while the control bed never drifts.
        self.assertEqual(
            snaps[4]["beds"][0]["dialysis_failure_drift"],
            {"heart_rate": 0.5, "systolic": 0.4},
        )
        self.assertEqual(
            snaps[58]["beds"][0]["dialysis_failure_drift"],
            {"heart_rate": 27.5, "systolic": 22.0},
        )
        self.assertEqual(snaps[58]["beds"][0]["heart_rate"], 102.86)
        self.assertEqual(snaps[58]["beds"][0]["systolic"], 132.3)
        self.assertTrue(
            all(
                s["beds"][1]["dialysis_failure_drift"] == {}
                for s in snaps
            )
        )
        # The drift is a real deterioration: the heart-rate
        # component of the NEWS2 score climbs with it, to 1
        # at t=59.
        self.assertEqual(
            snaps[58]["beds"][0]["news2"]["components"]["heart_rate"],
            1,
        )
        # The per-bed detail: the failure window and the drift.
        detail = snaps[29]["dialysis_failure"]["beds"][0]
        self.assertTrue(detail["failure_active"])
        self.assertEqual(detail["failure_until"], 60.0)
        self.assertTrue(detail["on_dialysis"])
        self.assertEqual(
            detail["drift"], {"heart_rate": 13.0, "systolic": 10.4}
        )
        self.assertTrue(detail["drifting"])
        summary = snaps[29]["dialysis_failure"]
        self.assertEqual(summary["beds_on_dialysis"], 1)
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(
            summary["max_drift"],
            {"heart_rate": 13.0, "systolic": 10.4},
        )

    def test_dialysis_failure_alarm(self):
        ward = self._dial_ward()
        snaps = [ward.tick() for _ in range(100)]
        # The alarm raises the tick the machine fails and
        # clears the tick it restarts — the control bed never
        # alarms.
        self.assertNotIn(
            "dialysis_failure", snaps[3]["beds"][0]["alarms"]
        )
        self.assertIn(
            "dialysis_failure", snaps[4]["beds"][0]["alarms"]
        )
        self.assertIn(
            "dialysis_failure", snaps[58]["beds"][0]["alarms"]
        )
        self.assertNotIn(
            "dialysis_failure", snaps[59]["beds"][0]["alarms"]
        )
        self.assertTrue(
            all(
                "dialysis_failure" not in s["beds"][1]["alarms"]
                for s in snaps
            )
        )
        history = list(ward.monitors[0].alarm_history)
        self.assertEqual(
            [a for a in history if a["alarm"] == "dialysis_failure"],
            [{"alarm": "dialysis_failure", "raised_t": 5.0,
              "cleared_t": 60.0}],
        )

    def test_drift_recovers_after_machine_restarts(self):
        ward = self._dial_ward()
        snaps = [ward.tick() for _ in range(120)]
        # The machine restarts at t=60: both drifts shrink
        # 0.5 a tick from +27.5 and +22.0, so +27.0 and +21.5
        # at t=60, the systolic drift is gone at t=104, and
        # the heart-rate drift — the larger one — is gone at
        # t=115.
        self.assertEqual(
            snaps[59]["beds"][0]["dialysis_failure_drift"],
            {"heart_rate": 27.0, "systolic": 21.5},
        )
        self.assertEqual(
            snaps[86]["beds"][0]["dialysis_failure_drift"],
            {"heart_rate": 13.5, "systolic": 8.0},
        )
        self.assertEqual(
            snaps[103]["beds"][0]["dialysis_failure_drift"],
            {"heart_rate": 5.0},
        )
        self.assertEqual(
            snaps[114]["beds"][0]["dialysis_failure_drift"], {}
        )
        self.assertFalse(
            snaps[115]["dialysis_failure"]["beds"][0]["drifting"]
        )
        self.assertEqual(
            snaps[115]["dialysis_failure"]["beds_drifting"], 0
        )
        self.assertEqual(
            snaps[115]["dialysis_failure"]["max_drift"], {}
        )

    def test_no_drift_without_dialysis(self):
        # A ward-wide dialysis failure with no dialysis
        # anywhere: the machines are down, but nothing drifts
        # and no alarm raises, because there is no machine
        # to fail.
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "dialysis_failure",
                    at=5,
                    duration=55,
                    dialysis=self.DIAL,
                )
            ],
            seed=42,
        )
        snaps = [ward.tick() for _ in range(70)]
        self.assertTrue(
            all(
                s["beds"][0]["dialysis_failure_drift"] == {}
                for s in snaps
            )
        )
        # Both machines are down inside the window, but
        # neither bed is drifting and no patient is on one.
        self.assertEqual(
            snaps[29]["dialysis_failure"]["beds_on_dialysis"], 0
        )
        self.assertEqual(snaps[29]["dialysis_failure"]["beds_affected"], 2)
        self.assertEqual(snaps[29]["dialysis_failure"]["beds_drifting"], 0)
        self.assertNotIn(
            "dialysis_failure", snaps[29]["beds"][0]["alarms"]
        )

    def test_drift_clears_on_new_admission(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            dialysis=[True, False],
            chaos=[
                ChaosEvent(
                    "dialysis_failure",
                    at=5,
                    duration=55,
                    bed=0,
                    dialysis=self.DIAL,
                )
            ],
            seed=42,
            cleaning_s=1.0,
        )
        for _ in range(30):
            ward.tick()
        m = ward.monitors[0]
        self.assertEqual(
            m.dialysis_failure_drift,
            {"heart_rate": 13.0, "systolic": 10.4},
        )
        # Discharged, cleaned, and re-admitted — the new patient
        # starts with no drift and no dialysis, even though the
        # machine is still down.
        ward.discharge(0)
        ward.tick()
        ward.admit(0, profile="stable")
        self.assertEqual(m.dialysis_failure_drift, {})
        self.assertFalse(m.on_dialysis)

    def test_dialysis_failure_summary_and_endpoint(self):
        ward = self._dial_ward()
        snaps = [ward.tick() for _ in range(40)]
        summary = snaps[39]["dialysis_failure"]
        self.assertEqual(summary["beds_on_dialysis"], 1)
        self.assertEqual(summary["beds_affected"], 1)
        self.assertEqual(summary["beds_drifting"], 1)
        self.assertEqual(
            summary["max_drift"],
            {"heart_rate": 18.0, "systolic": 14.4},
        )
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/dialysis-failure")
            self.assertEqual(status, 200)
            self.assertEqual(
                json.loads(body)["beds"][0]["drift"],
                {"heart_rate": 18.0, "systolic": 14.4},
            )
            self.assertEqual(
                json.loads(body)["beds_on_dialysis"], 1
            )
        finally:
            server.shutdown()
            server.server_close()
        # 503 while partitioned, like the other live endpoints.
        partitioned = Ward(
            beds=2,
            chaos=[ChaosEvent("partition", at=1, duration=5)],
            seed=4,
        )
        partitioned.tick()  # t=1: partitioned
        server, port = serve_in_thread(partitioned)
        try:
            status, body = get(port, "/dialysis-failure")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_summary_reports_dialysis_failure(self):
        ward = self._dial_ward()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(40):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(
            summary["dialysis_failure"],
            {
                "beds_on_dialysis": 1,
                "beds_affected": 1,
                "beds_drifting": 1,
                "max_drift": {"heart_rate": 18.0, "systolic": 14.4},
                "beds": {"0": {"heart_rate": 18.0, "systolic": 14.4}},
                "event_count": 1,
                "dialysis_failure_hooks": {
                    "configured": False,
                    "invoked": 0,
                    "failed": 0,
                    "retries": 0,
                    "delivered": 0,
                },
            },
        )

    def test_websocket_carries_dialysis_failure(self):
        ward = self._dial_ward()
        for _ in range(10):
            ward.tick()  # t=10: the drift is +3.0 HR, +2.4 systolic
        server, port = serve_in_thread(ward)
        try:
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                # The frame is the next tick, t=11, so the drift
                # has grown one more step past the t=10 tick.
                self.assertEqual(
                    msg["dialysis_failure"]["beds_affected"], 1
                )
                self.assertEqual(
                    msg["dialysis_failure"]["beds"][0]["drift"],
                    {"heart_rate": 3.5, "systolic": 2.8},
                )
                self.assertEqual(
                    msg["beds"][0]["dialysis_failure_drift"],
                    {"heart_rate": 3.5, "systolic": 2.8},
                )
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_file_loads_and_runs(self):
        cfg = load_scenario("scenarios/dialysis-failure.json")
        self.assertEqual(len(cfg["chaos"]), 1)
        self.assertEqual(cfg["chaos"][0].type, "dialysis_failure")
        self.assertEqual(cfg["chaos"][0].dialysis, self.DIAL)
        self.assertEqual(cfg["dialysis"], [True, False])
        ward = build_ward(cfg, seed=42)
        snaps = [ward.tick() for _ in range(130)]
        # Ward-wide, so both beds' machines are down from t=5
        # to t=60 — but only the bed on dialysis drifts,
        # heart rate 0.5 a tick up and systolic 0.4 a tick up
        # from t=5 to +27.5 and +22.0 at t=59, then back to
        # zero by t=115 once the machine restarts.
        self.assertEqual(
            snaps[58]["dialysis_failure"]["beds_affected"], 2
        )
        self.assertEqual(
            snaps[58]["dialysis_failure"]["beds_drifting"], 1
        )
        self.assertEqual(
            snaps[58]["beds"][0]["dialysis_failure_drift"],
            {"heart_rate": 27.5, "systolic": 22.0},
        )
        self.assertEqual(
            snaps[114]["beds"][0]["dialysis_failure_drift"], {}
        )
        # The dialysis_failure alarm raises at 5 s and clears
        # at 60 s, when the machine restarts.
        self.assertEqual(
            [a for a in ward.monitors[0].alarm_history
             if a["alarm"] == "dialysis_failure"],
            [{"alarm": "dialysis_failure", "raised_t": 5.0,
              "cleared_t": 60.0}],
        )
        # Seeded, so a second run reproduces every tick.
        ward2 = build_ward(cfg, seed=42)
        snaps2 = [ward2.tick() for _ in range(130)]
        self.assertEqual(snaps, snaps2)


class TestDialysisFailureHooks(unittest.TestCase):
    # Dialysis-failure hooks: a dialysis machine failing or
    # restarting fires the ward's dialysis_failure_hooks —
    # the same webhook/callback machinery as the NEWS2 hooks
    # — so something outside the ward hears the machine stop
    # and start again. A callback can use the start to
    # escalate: the patient on that bed is about to drift off
    # renal replacement, and treatment will not return until
    # the machine restarts.
    DIAL = {
        "drift": {"heart_rate": 0.5, "systolic": 0.4},
        "recovery_rate": 0.5,
    }

    def _dial_ward(self, hooks=None):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            dialysis=[True, False],
            chaos=[
                ChaosEvent(
                    "dialysis_failure",
                    at=5,
                    duration=55,
                    bed=0,
                    dialysis=self.DIAL,
                )
            ],
            seed=42,
            dialysis_failure_hooks=hooks,
        )

    def test_validate_dialysis_failure_hooks(self):
        hooks = validate_dialysis_failure_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "dialysis-failure")
        custom = validate_dialysis_failure_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "dialysis-failure")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_dialysis_failure_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_dialysis_failure_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_dialysis_failure_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_dialysis_failure_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_dialysis_failure_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_dialysis_failure_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the dialysis machine still
        # fails and restarts, and each event is recorded with
        # no hook invoked.
        ward = self._dial_ward()
        self.assertFalse(ward.dialysis_failure_hooks.configured)
        for _ in range(70):
            ward.tick()
        summary = ward.dialysis_failure_summary()
        self.assertEqual(summary["event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("dialysis_failure_started", 5.0),
                ("dialysis_failure_ended", 60.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["dialysis_failure_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["dialysis_failure"]["event_count"], 2
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._dial_ward({"callback": seen.append})
        self.assertTrue(ward.dialysis_failure_hooks.configured)
        for _ in range(70):
            ward.tick()
        # Two events over the run: the machine fails at 5 s
        # and restarts at 60 s. The patient drifts in between,
        # but the failure itself fires once on start and once
        # on end, not once a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("dialysis_failure_started", 5.0),
                ("dialysis_failure_ended", 60.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "dialysis_failure_started",
                "t": 5.0,
                "at": 5.0,
                "ends": 60.0,
                "duration": 55,
                "beds": [0],
                "dialysis": self.DIAL,
            },
        )
        self.assertEqual(end["event"], "dialysis_failure_ended")
        self.assertEqual(end["t"], 60.0)
        self.assertEqual(end["beds"], [0])
        # Every event records the invocation.
        summary = ward.dialysis_failure_summary()
        self.assertEqual(summary["event_count"], 2)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["dialysis_failure_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )

    def test_start_and_end_fire_again_for_a_second_failure(self):
        # Two dialysis failures on the same bed: the start
        # and the end fire once per failure — the engine tracks
        # each event separately, so the second failure fires
        # again.
        seen = []
        ward = Ward(
            beds=1,
            profiles=["stable"],
            dialysis=[True],
            chaos=[
                ChaosEvent(
                    "dialysis_failure",
                    at=5,
                    duration=10,
                    bed=0,
                    dialysis=self.DIAL,
                ),
                ChaosEvent(
                    "dialysis_failure",
                    at=30,
                    duration=10,
                    bed=0,
                    dialysis=self.DIAL,
                ),
            ],
            seed=42,
            dialysis_failure_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("dialysis_failure_started", 5.0),
                ("dialysis_failure_ended", 15.0),
                ("dialysis_failure_started", 30.0),
                ("dialysis_failure_ended", 40.0),
            ],
        )
        self.assertEqual(
            ward.dialysis_failure_summary()[
                "dialysis_failure_hooks"
            ],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._dial_ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: machine fails, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        event = ward.dialysis_failure_summary()["events"][0]
        self.assertEqual(event["event"], "dialysis_failure_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.dialysis_failure_summary()[
            "dialysis_failure_hooks"
        ]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._dial_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(70):
                ward.tick()
            self.assertTrue(ward.dialysis_failure_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("dialysis_failure_started", 5.0),
                    ("dialysis_failure_ended", 60.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "dialysis_failure_started"][0]
            self.assertEqual(start["dialysis"], self.DIAL)
            self.assertEqual(start["beds"], [0])
            summary = ward.dialysis_failure_summary()
            self.assertEqual(
                summary["dialysis_failure_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_dialysis_failure_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "dialysis-failure-hooks.json"
            )
        )
        self.assertTrue(cfg["dialysis_failure_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["dialysis_failure_hooks"] = (
                validate_dialysis_failure_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(70):
                    snap = ward.tick()
            self.assertTrue(ward.dialysis_failure_hooks.wait(timeout=5))
            # Two events over the run: the machine fails at
            # 5 s and restarts at 60 s. The deliveries run in
            # separate daemon threads, so their arrival order
            # at the stub is not guaranteed — sort by event
            # time before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("dialysis_failure_started", 5.0, None),
                    ("dialysis_failure_ended", 60.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["dialysis_failure"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.dialysis_failure_summary()
            self.assertEqual(summary["event_count"], 2)
            self.assertEqual(
                summary["dialysis_failure_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["dialysis_failure"]["event_count"], 2)
            self.assertTrue(
                run["dialysis_failure"]["dialysis_failure_hooks"][
                    "configured"
                ]
            )
            self.assertEqual(
                run["dialysis_failure"]["dialysis_failure_hooks"][
                    "invoked"
                ],
                2,
            )
        finally:
            server.shutdown()
            server.server_close()


class TestCardiacArrestHooks(unittest.TestCase):
    # Cardiac-arrest hooks: an arrest starting or ending
    # fires the ward's cardiac_arrest_hooks — the same
    # webhook/callback machinery as the NEWS2 hooks — so
    # something outside the ward hears the heart stop
    # beating effectively and spontaneous circulation
    # return. A callback can use the start to page the
    # arrest team: the patient is about to drift off a
    # beating heart, and will stay arrested until the
    # arrest ends.

    ARREST = {
        "drift": {"heart_rate": -1.0, "spo2": -0.25, "resp_rate": -0.3},
        "recovery_rate": 0.5,
    }

    def _arrest_hook_ward(self, hooks=None):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "cardiac_arrest",
                    at=5,
                    duration=55,
                    bed=0,
                    cardiac_arrest=self.ARREST,
                )
            ],
            seed=42,
            cardiac_arrest_hooks=hooks,
        )

    def test_validate_cardiac_arrest_hooks(self):
        hooks = validate_cardiac_arrest_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "cardiac-arrest")
        custom = validate_cardiac_arrest_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "cardiac-arrest")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_cardiac_arrest_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_cardiac_arrest_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_cardiac_arrest_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_cardiac_arrest_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_cardiac_arrest_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_cardiac_arrest_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the patient still arrests
        # and recovers, and each event is recorded with no
        # hook invoked.
        ward = self._arrest_hook_ward()
        self.assertFalse(ward.cardiac_arrest_hooks.configured)
        for _ in range(70):
            ward.tick()
        summary = ward.cardiac_arrest_summary()
        self.assertEqual(summary["event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("cardiac_arrest_started", 5.0),
                ("cardiac_arrest_ended", 60.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["cardiac_arrest_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["cardiac_arrest"]["event_count"], 2
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._arrest_hook_ward({"callback": seen.append})
        self.assertTrue(ward.cardiac_arrest_hooks.configured)
        for _ in range(70):
            ward.tick()
        # Two events over the run: the arrest starts at 5 s
        # and spontaneous circulation returns at 60 s. The
        # patient drifts in between, but the arrest itself
        # fires once on start and once on end, not once a
        # tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("cardiac_arrest_started", 5.0),
                ("cardiac_arrest_ended", 60.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "cardiac_arrest_started",
                "t": 5.0,
                "at": 5.0,
                "ends": 60.0,
                "duration": 55,
                "beds": [0],
                "cardiac_arrest": self.ARREST,
            },
        )
        self.assertEqual(end["event"], "cardiac_arrest_ended")
        self.assertEqual(end["t"], 60.0)
        self.assertEqual(end["beds"], [0])
        # Every event records the invocation.
        summary = ward.cardiac_arrest_summary()
        self.assertEqual(summary["event_count"], 2)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["cardiac_arrest_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )

    def test_start_and_end_fire_again_for_a_second_arrest(self):
        # Two cardiac arrests on the same bed: the start and
        # the end fire once per arrest — the engine tracks
        # each event separately, so the second arrest fires
        # again.
        seen = []
        ward = Ward(
            beds=1,
            profiles=["stable"],
            chaos=[
                ChaosEvent(
                    "cardiac_arrest",
                    at=5,
                    duration=10,
                    bed=0,
                    cardiac_arrest=self.ARREST,
                ),
                ChaosEvent(
                    "cardiac_arrest",
                    at=30,
                    duration=10,
                    bed=0,
                    cardiac_arrest=self.ARREST,
                ),
            ],
            seed=42,
            cardiac_arrest_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("cardiac_arrest_started", 5.0),
                ("cardiac_arrest_ended", 15.0),
                ("cardiac_arrest_started", 30.0),
                ("cardiac_arrest_ended", 40.0),
            ],
        )
        self.assertEqual(
            ward.cardiac_arrest_summary()[
                "cardiac_arrest_hooks"
            ],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._arrest_hook_ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: the arrest starts, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        event = ward.cardiac_arrest_summary()["events"][0]
        self.assertEqual(event["event"], "cardiac_arrest_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.cardiac_arrest_summary()[
            "cardiac_arrest_hooks"
        ]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._arrest_hook_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(70):
                ward.tick()
            self.assertTrue(ward.cardiac_arrest_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("cardiac_arrest_started", 5.0),
                    ("cardiac_arrest_ended", 60.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "cardiac_arrest_started"][0]
            self.assertEqual(start["cardiac_arrest"], self.ARREST)
            self.assertEqual(start["beds"], [0])
            summary = ward.cardiac_arrest_summary()
            self.assertEqual(
                summary["cardiac_arrest_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_cardiac_arrest_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "cardiac-arrest-hooks.json"
            )
        )
        self.assertTrue(cfg["cardiac_arrest_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["cardiac_arrest_hooks"] = (
                validate_cardiac_arrest_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(70):
                    snap = ward.tick()
            self.assertTrue(ward.cardiac_arrest_hooks.wait(timeout=5))
            # Two events over the run: the arrest starts at
            # 5 s and spontaneous circulation returns at 60 s.
            # The deliveries run in separate daemon threads,
            # so their arrival order at the stub is not
            # guaranteed — sort by event time before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("cardiac_arrest_started", 5.0, None),
                    ("cardiac_arrest_ended", 60.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["cardiac_arrest"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.cardiac_arrest_summary()
            self.assertEqual(summary["event_count"], 2)
            self.assertEqual(
                summary["cardiac_arrest_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["cardiac_arrest"]["event_count"], 2)
            self.assertTrue(
                run["cardiac_arrest"]["cardiac_arrest_hooks"][
                    "configured"
                ]
            )
            self.assertEqual(
                run["cardiac_arrest"]["cardiac_arrest_hooks"][
                    "invoked"
                ],
                2,
            )
        finally:
            server.shutdown()
            server.server_close()


class TestStaleHooks(unittest.TestCase):
    # Stale-reading hooks: a monitor going stale or fresh
    # again fires the ward's stale_hooks — the same
    # webhook/callback machinery as the NEWS2 hooks — so
    # something outside the ward hears a monitor freeze on
    # its last reading and resume live readings. A callback
    # can use the start to flag the bed's readings as
    # untrustworthy: the patient is fine, but nothing new
    # has been seen from them since the window opened.

    def _stale_hook_ward(self, hooks=None):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            chaos=[
                ChaosEvent(
                    "stale",
                    at=5,
                    duration=30,
                    bed=0,
                )
            ],
            seed=42,
            stale_hooks=hooks,
        )

    def test_validate_stale_hooks(self):
        hooks = validate_stale_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "stale")
        custom = validate_stale_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "stale")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_stale_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_stale_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_stale_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_stale_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_stale_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_stale_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the monitor still goes stale
        # and fresh again, and each event is recorded with no
        # hook invoked.
        ward = self._stale_hook_ward()
        self.assertFalse(ward.stale_hooks.configured)
        for _ in range(40):
            ward.tick()
        summary = ward.stale_summary()
        self.assertEqual(summary["event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("stale_started", 5.0),
                ("stale_ended", 35.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["stale_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["stale"]["event_count"], 2
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._stale_hook_ward({"callback": seen.append})
        self.assertTrue(ward.stale_hooks.configured)
        snap = None
        for _ in range(40):
            snap = ward.tick()
        # Two events over the run: the monitor goes stale at
        # 5 s and fresh again at 35 s. The reading repeats
        # every tick in between, but the stale window itself
        # fires once on start and once on end, not once a
        # tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("stale_started", 5.0),
                ("stale_ended", 35.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "stale_started",
                "t": 5.0,
                "at": 5.0,
                "ends": 35.0,
                "duration": 30,
                "beds": [0],
            },
        )
        self.assertEqual(end["event"], "stale_ended")
        self.assertEqual(end["t"], 35.0)
        self.assertEqual(end["beds"], [0])
        # Every event records the invocation.
        summary = ward.stale_summary()
        self.assertEqual(summary["event_count"], 2)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["stale_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )
        # The window really froze the monitor: at the end of
        # the run the bed is fresh again, and the stale beds
        # list is empty.
        self.assertEqual(summary["stale_beds"], [])
        self.assertFalse(snap["stale"]["beds"][0]["stale_active"])

    def test_stale_window_freezes_the_reading(self):
        # While the window is open the bed's reading is
        # flagged stale and repeats the last live values;
        # bed 1 keeps ticking live.
        ward = self._stale_hook_ward()
        live = None
        for _ in range(4):
            live = ward.tick()
        self.assertFalse(live["beds"][0]["stale"])
        frozen = None
        for _ in range(6):
            frozen = ward.tick()
        self.assertTrue(frozen["beds"][0]["stale"])
        self.assertFalse(frozen["beds"][1]["stale"])
        self.assertEqual(
            frozen["beds"][0]["heart_rate"],
            live["beds"][0]["heart_rate"],
        )
        summary = ward.stale_summary()
        self.assertEqual(summary["stale_beds"], [0])
        self.assertTrue(summary["beds"][0]["stale_active"])
        self.assertEqual(summary["beds"][0]["stale_until"], 35.0)

    def test_start_and_end_fire_again_for_a_second_window(self):
        # Two stale windows on the same bed: the start and
        # the end fire once per window — the engine tracks
        # each event separately, so the second window fires
        # again.
        seen = []
        ward = Ward(
            beds=1,
            profiles=["stable"],
            chaos=[
                ChaosEvent(
                    "stale",
                    at=5,
                    duration=10,
                    bed=0,
                ),
                ChaosEvent(
                    "stale",
                    at=30,
                    duration=10,
                    bed=0,
                ),
            ],
            seed=42,
            stale_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("stale_started", 5.0),
                ("stale_ended", 15.0),
                ("stale_started", 30.0),
                ("stale_ended", 40.0),
            ],
        )
        self.assertEqual(
            ward.stale_summary()[
                "stale_hooks"
            ],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._stale_hook_ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: the window opens, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertTrue(snap["beds"][0]["stale"])
        event = ward.stale_summary()["events"][0]
        self.assertEqual(event["event"], "stale_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.stale_summary()[
            "stale_hooks"
        ]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._stale_hook_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(40):
                ward.tick()
            self.assertTrue(ward.stale_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("stale_started", 5.0),
                    ("stale_ended", 35.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "stale_started"][0]
            self.assertEqual(start["beds"], [0])
            summary = ward.stale_summary()
            self.assertEqual(
                summary["stale_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_stale_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "stale-hooks.json"
            )
        )
        self.assertTrue(cfg["stale_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["stale_hooks"] = (
                validate_stale_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(40):
                    snap = ward.tick()
            self.assertTrue(ward.stale_hooks.wait(timeout=5))
            # Two events over the run: the monitor goes stale
            # at 5 s and fresh again at 35 s. The deliveries
            # run in separate daemon threads, so their arrival
            # order at the stub is not guaranteed — sort by
            # event time before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("stale_started", 5.0, None),
                    ("stale_ended", 35.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["stale"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.stale_summary()
            self.assertEqual(summary["event_count"], 2)
            self.assertEqual(
                summary["stale_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["stale"]["event_count"], 2)
            self.assertTrue(
                run["stale"]["stale_hooks"][
                    "configured"
                ]
            )
            self.assertEqual(
                run["stale"]["stale_hooks"][
                    "invoked"
                ],
                2,
            )
        finally:
            server.shutdown()
            server.server_close()


class TestStaffShortageHooks(unittest.TestCase):
    # Staff-shortage hooks: a sick call starting or ending fires
    # the ward's staff_shortage_hooks — the same webhook/callback
    # machinery as the NEWS2 hooks — so something outside the ward
    # hears the roster go thin and come whole again. A callback
    # can use the start to page the on-call manager: the ward is
    # about to ack alarms slower and check vitals later, and it
    # will stay thin until the roster is whole again.

    def _shortage_ward(self, hooks=None):
        return Ward(
            beds=12,
            profiles=["stable"] * 12,
            chaos=[
                ChaosEvent(
                    "alarm_storm",
                    at=10,
                    duration=20,
                    beds=[0, 1, 2],
                ),
                ChaosEvent(
                    "staff_shortage",
                    at=10,
                    duration=30,
                    shortage={"nurse": 1},
                ),
            ],
            seed=42,
            staff_shortage_hooks=hooks,
        )

    def test_validate_staff_shortage_hooks(self):
        hooks = validate_staff_shortage_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "staff-shortage")
        custom = validate_staff_shortage_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "staff-shortage")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_staff_shortage_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_staff_shortage_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_staff_shortage_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_staff_shortage_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_staff_shortage_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_staff_shortage_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the nurse still calls in sick
        # and the roster still comes whole again, and each
        # event is recorded with no hook invoked.
        ward = self._shortage_ward()
        self.assertFalse(ward.staff_shortage_hooks.configured)
        for _ in range(70):
            ward.tick()
        summary = ward.staffing_summary()
        self.assertEqual(summary["event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("staff_shortage_started", 10.0),
                ("staff_shortage_ended", 40.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["staff_shortage_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["staffing"]["event_count"], 2
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._shortage_ward({"callback": seen.append})
        self.assertTrue(ward.staff_shortage_hooks.configured)
        for _ in range(70):
            ward.tick()
        # Two events over the run: the nurse calls in sick at
        # 10 s and the roster is whole again at 40 s. The ward
        # stays thin in between, but the shortage itself fires
        # once on start and once on end, not once a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("staff_shortage_started", 10.0),
                ("staff_shortage_ended", 40.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "staff_shortage_started",
                "t": 10.0,
                "at": 10.0,
                "ends": 40.0,
                "duration": 30,
                "beds": list(range(12)),
                "shortage": {"nurse": 1},
            },
        )
        self.assertEqual(end["event"], "staff_shortage_ended")
        self.assertEqual(end["t"], 40.0)
        self.assertEqual(end["beds"], list(range(12)))
        # Every event records the invocation.
        summary = ward.staffing_summary()
        self.assertEqual(summary["event_count"], 2)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["staff_shortage_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )

    def test_start_and_end_fire_again_for_a_second_shortage(self):
        # Two sick calls: the start and the end fire once per
        # shortage — the engine tracks each event separately,
        # so the second sick call fires again.
        seen = []
        ward = Ward(
            beds=12,
            profiles=["stable"] * 12,
            chaos=[
                ChaosEvent(
                    "staff_shortage",
                    at=5,
                    duration=10,
                    shortage={"nurse": 1},
                ),
                ChaosEvent(
                    "staff_shortage",
                    at=30,
                    duration=10,
                    shortage={"nurse": 1},
                ),
            ],
            seed=42,
            staff_shortage_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("staff_shortage_started", 5.0),
                ("staff_shortage_ended", 15.0),
                ("staff_shortage_started", 30.0),
                ("staff_shortage_ended", 40.0),
            ],
        )
        self.assertEqual(
            ward.staffing_summary()[
                "staff_shortage_hooks"
            ],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._shortage_ward({"callback": boom})
        for _ in range(9):
            ward.tick()  # t=9: roster still whole
        snap = ward.tick()  # t=10: sick call, hook raises
        self.assertEqual(snap["staffing"]["shortage"], {"nurse": 1})
        snap = ward.tick()  # t=11: the tick still completes
        self.assertEqual(snap["staffing"]["shortage"], {"nurse": 1})
        event = ward.staffing_summary()["events"][0]
        self.assertEqual(event["event"], "staff_shortage_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.staffing_summary()[
            "staff_shortage_hooks"
        ]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._shortage_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(70):
                ward.tick()
            self.assertTrue(ward.staff_shortage_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("staff_shortage_started", 10.0),
                    ("staff_shortage_ended", 40.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "staff_shortage_started"][0]
            self.assertEqual(start["shortage"], {"nurse": 1})
            self.assertEqual(start["beds"], list(range(12)))
            summary = ward.staffing_summary()
            self.assertEqual(
                summary["staff_shortage_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_staff_shortage_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "staff-shortage-hooks.json"
            )
        )
        self.assertTrue(cfg["staff_shortage_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["staff_shortage_hooks"] = (
                validate_staff_shortage_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(70):
                    snap = ward.tick()
            self.assertTrue(ward.staff_shortage_hooks.wait(timeout=5))
            # Two events over the run: the nurse calls in sick
            # at 10 s and the roster is whole again at 40 s.
            # The deliveries run in separate daemon threads, so
            # their arrival order at the stub is not guaranteed
            # — sort by event time before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("staff_shortage_started", 10.0, None),
                    ("staff_shortage_ended", 40.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["staffing"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.staffing_summary()
            self.assertEqual(summary["event_count"], 2)
            self.assertEqual(
                summary["staff_shortage_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["staffing"]["event_count"], 2)
            self.assertTrue(
                run["staffing"]["staff_shortage_hooks"][
                    "configured"
                ]
            )
            self.assertEqual(
                run["staffing"]["staff_shortage_hooks"][
                    "invoked"
                ],
                2,
            )
        finally:
            server.shutdown()
            server.server_close()


class TestPartitionHooks(unittest.TestCase):
    # Partition hooks: the ward going dark — cut off from the
    # server — or coming back fires the ward's partition_hooks
    # — the same webhook/callback machinery as the NEWS2 hooks
    # — so something outside the ward hears the link fail and
    # return. The hook is the one channel that still works while
    # the ward is cut off: every HTTP endpoint returns 503 for
    # the whole window, so a webhook or callback is how anything
    # outside the ward hears about it at all.

    def _partition_ward(self, hooks=None):
        return Ward(
            beds=12,
            profiles=["stable"] * 12,
            chaos=[
                ChaosEvent(
                    "partition",
                    at=10,
                    duration=30,
                ),
            ],
            seed=42,
            partition_hooks=hooks,
        )

    def test_validate_partition_hooks(self):
        hooks = validate_partition_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "partition")
        custom = validate_partition_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "partition")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_partition_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_partition_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_partition_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_partition_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_partition_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_partition_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the ward still goes dark and
        # comes back, and each event is recorded with no hook
        # invoked.
        ward = self._partition_ward()
        self.assertFalse(ward.partition_hooks.configured)
        for _ in range(70):
            ward.tick()
        summary = ward.partition_summary()
        self.assertFalse(summary["partitioned"])
        self.assertEqual(summary["event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("partition_started", 10.0),
                ("partition_ended", 40.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["partition_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["partition"]["event_count"], 2
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._partition_ward({"callback": seen.append})
        self.assertTrue(ward.partition_hooks.configured)
        for _ in range(70):
            ward.tick()
        # Two events over the run: the ward goes dark at 10 s
        # and comes back at 40 s. The ward stays cut off in
        # between, but the partition itself fires once on start
        # and once on end, not once a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("partition_started", 10.0),
                ("partition_ended", 40.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "partition_started",
                "t": 10.0,
                "at": 10.0,
                "ends": 40.0,
                "duration": 30,
                "beds": list(range(12)),
            },
        )
        self.assertEqual(end["event"], "partition_ended")
        self.assertEqual(end["t"], 40.0)
        self.assertEqual(end["beds"], list(range(12)))
        # Every event records the invocation.
        summary = ward.partition_summary()
        self.assertEqual(summary["event_count"], 2)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["partition_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )

    def test_start_and_end_fire_again_for_a_second_partition(self):
        # Two partitions: the start and the end fire once per
        # partition — the engine tracks each event separately,
        # so the second cut-off fires again.
        seen = []
        ward = Ward(
            beds=12,
            profiles=["stable"] * 12,
            chaos=[
                ChaosEvent(
                    "partition",
                    at=5,
                    duration=10,
                ),
                ChaosEvent(
                    "partition",
                    at=30,
                    duration=10,
                ),
            ],
            seed=42,
            partition_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("partition_started", 5.0),
                ("partition_ended", 15.0),
                ("partition_started", 30.0),
                ("partition_ended", 40.0),
            ],
        )
        self.assertEqual(
            ward.partition_summary()[
                "partition_hooks"
            ],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_partitioned_flag_tracks_the_window(self):
        ward = self._partition_ward()
        for _ in range(9):
            ward.tick()
        self.assertFalse(ward.partition_summary()["partitioned"])
        ward.tick()  # t=10: the ward goes dark
        self.assertTrue(ward.partition_summary()["partitioned"])
        for _ in range(29):
            ward.tick()
        self.assertTrue(ward.partition_summary()["partitioned"])
        ward.tick()  # t=40: the ward is back
        self.assertFalse(ward.partition_summary()["partitioned"])

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._partition_ward({"callback": boom})
        for _ in range(9):
            ward.tick()  # t=9: the ward is still connected
        snap = ward.tick()  # t=10: cut off, hook raises
        self.assertTrue(snap["partition"]["partitioned"])
        snap = ward.tick()  # t=11: the tick still completes
        self.assertTrue(snap["partition"]["partitioned"])
        event = ward.partition_summary()["events"][0]
        self.assertEqual(event["event"], "partition_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.partition_summary()[
            "partition_hooks"
        ]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._partition_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(70):
                ward.tick()
            self.assertTrue(ward.partition_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("partition_started", 10.0),
                    ("partition_ended", 40.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "partition_started"][0]
            self.assertEqual(start["beds"], list(range(12)))
            summary = ward.partition_summary()
            self.assertEqual(
                summary["partition_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_partition_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "partition-hooks.json"
            )
        )
        self.assertTrue(cfg["partition_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["partition_hooks"] = (
                validate_partition_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(70):
                    snap = ward.tick()
            self.assertTrue(ward.partition_hooks.wait(timeout=5))
            # Two events over the run: the ward goes dark at
            # 10 s and comes back at 40 s. The deliveries run
            # in separate daemon threads, so their arrival
            # order at the stub is not guaranteed — sort by
            # event time before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("partition_started", 10.0, None),
                    ("partition_ended", 40.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["partition"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.partition_summary()
            self.assertEqual(summary["event_count"], 2)
            self.assertEqual(
                summary["partition_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["partition"]["event_count"], 2)
            self.assertTrue(
                run["partition"]["partition_hooks"][
                    "configured"
                ]
            )
            self.assertEqual(
                run["partition"]["partition_hooks"][
                    "invoked"
                ],
                2,
            )
        finally:
            server.shutdown()
            server.server_close()


class TestDropoutHooks(unittest.TestCase):
    # Dropout hooks: a bed's monitor going dark — offline — or
    # coming back fires the ward's dropout_hooks — the same
    # webhook/callback machinery as the NEWS2 hooks — so
    # something outside the ward hears the monitor fail and
    # return. A dropout is per-bed, so the payload names the
    # beds the event covers, not the whole ward.

    def _dropout_ward(self, hooks=None):
        return Ward(
            beds=12,
            profiles=["stable"] * 12,
            chaos=[
                ChaosEvent(
                    "dropout",
                    at=10,
                    duration=30,
                    bed=0,
                ),
            ],
            seed=42,
            dropout_hooks=hooks,
        )

    def test_validate_dropout_hooks(self):
        hooks = validate_dropout_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "dropout")
        custom = validate_dropout_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "dropout")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_dropout_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_dropout_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_dropout_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_dropout_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_dropout_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_dropout_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the monitor still goes dark and
        # comes back, and each event is recorded with no hook
        # invoked.
        ward = self._dropout_ward()
        self.assertFalse(ward.dropout_hooks.configured)
        for _ in range(70):
            ward.tick()
        summary = ward.dropout_summary()
        self.assertEqual(summary["offline_beds"], [])
        self.assertEqual(summary["event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("dropout_started", 10.0),
                ("dropout_ended", 40.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["dropout_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["dropout"]["event_count"], 2
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._dropout_ward({"callback": seen.append})
        self.assertTrue(ward.dropout_hooks.configured)
        for _ in range(70):
            ward.tick()
        # Two events over the run: bed 0's monitor goes dark
        # at 10 s and comes back at 40 s. The monitor stays
        # offline in between, but the dropout itself fires
        # once on start and once on end, not once a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("dropout_started", 10.0),
                ("dropout_ended", 40.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "dropout_started",
                "t": 10.0,
                "at": 10.0,
                "ends": 40.0,
                "duration": 30,
                "beds": [0],
            },
        )
        self.assertEqual(end["event"], "dropout_ended")
        self.assertEqual(end["t"], 40.0)
        self.assertEqual(end["beds"], [0])
        # Every event records the invocation.
        summary = ward.dropout_summary()
        self.assertEqual(summary["event_count"], 2)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["dropout_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )

    def test_start_and_end_fire_again_for_a_second_dropout(self):
        # Two dropouts on the same bed: the start and the end
        # fire once per dropout — the engine tracks each event
        # separately, so the second dropout fires again.
        seen = []
        ward = Ward(
            beds=12,
            profiles=["stable"] * 12,
            chaos=[
                ChaosEvent(
                    "dropout",
                    at=5,
                    duration=10,
                    bed=0,
                ),
                ChaosEvent(
                    "dropout",
                    at=30,
                    duration=10,
                    bed=0,
                ),
            ],
            seed=42,
            dropout_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("dropout_started", 5.0),
                ("dropout_ended", 15.0),
                ("dropout_started", 30.0),
                ("dropout_ended", 40.0),
            ],
        )
        self.assertEqual(
            ward.dropout_summary()[
                "dropout_hooks"
            ],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_offline_beds_tracks_the_window(self):
        ward = self._dropout_ward()
        for _ in range(9):
            ward.tick()
        self.assertEqual(
            ward.dropout_summary()["offline_beds"], []
        )
        ward.tick()  # t=10: bed 0's monitor goes dark
        self.assertEqual(
            ward.dropout_summary()["offline_beds"], [0]
        )
        for _ in range(29):
            ward.tick()
        self.assertEqual(
            ward.dropout_summary()["offline_beds"], [0]
        )
        ward.tick()  # t=40: bed 0's monitor is back
        self.assertEqual(
            ward.dropout_summary()["offline_beds"], []
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._dropout_ward({"callback": boom})
        for _ in range(9):
            ward.tick()  # t=9: the monitor is still online
        snap = ward.tick()  # t=10: dark, hook raises
        self.assertEqual(snap["dropout"]["offline_beds"], [0])
        snap = ward.tick()  # t=11: the tick still completes
        self.assertEqual(snap["dropout"]["offline_beds"], [0])
        event = ward.dropout_summary()["events"][0]
        self.assertEqual(event["event"], "dropout_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.dropout_summary()[
            "dropout_hooks"
        ]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._dropout_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(70):
                ward.tick()
            self.assertTrue(ward.dropout_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("dropout_started", 10.0),
                    ("dropout_ended", 40.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "dropout_started"][0]
            self.assertEqual(start["beds"], [0])
            summary = ward.dropout_summary()
            self.assertEqual(
                summary["dropout_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_dropout_endpoint_serves_json_and_is_503_while_partitioned(self):
        ward = self._dropout_ward()
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/dropout")
            self.assertEqual(status, 200)
            summary = json.loads(body)
            self.assertEqual(summary["offline_beds"], [])
            self.assertEqual(summary["event_count"], 0)
            for _ in range(10):
                ward.tick()  # t=10: bed 0's monitor goes dark
            status, body = get(port, "/dropout")
            self.assertEqual(status, 200)
            summary = json.loads(body)
            self.assertEqual(summary["offline_beds"], [0])
            self.assertEqual(summary["event_count"], 1)
            # 503 while partitioned, like the other live endpoints.
            ward.partitioned = True
            status, body = get(port, "/dropout")
            self.assertEqual(status, 503)
            ward.partitioned = False
            status, body = get(port, "/dropout")
            self.assertEqual(status, 200)
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_dropout_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "dropout-hooks.json"
            )
        )
        self.assertTrue(cfg["dropout_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["dropout_hooks"] = (
                validate_dropout_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(70):
                    snap = ward.tick()
            self.assertTrue(ward.dropout_hooks.wait(timeout=5))
            # Two events over the run: bed 0's monitor goes
            # dark at 10 s and comes back at 40 s. The
            # deliveries run in separate daemon threads, so
            # their arrival order at the stub is not
            # guaranteed — sort by event time before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("beds"))
                    for p in payloads
                ],
                [
                    ("dropout_started", 10.0, [0]),
                    ("dropout_ended", 40.0, [0]),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["dropout"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.dropout_summary()
            self.assertEqual(summary["event_count"], 2)
            self.assertEqual(
                summary["dropout_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["dropout"]["event_count"], 2)
            self.assertEqual(run["dropout"]["offline_beds"], [])
            self.assertTrue(
                run["dropout"]["dropout_hooks"][
                    "configured"
                ]
            )
            self.assertEqual(
                run["dropout"]["dropout_hooks"][
                    "invoked"
                ],
                2,
            )
        finally:
            server.shutdown()
            server.server_close()


class TestAlarmStormHooks(unittest.TestCase):
    # Alarm-storm hooks: when the ward raises at least
    # ``threshold`` alarms inside ``window_s`` seconds — 10 in
    # 60 s by default — a storm starts, and when the trailing
    # count falls back below the threshold it ends. The storm
    # is recognised from the alarm traffic itself, whatever
    # caused it, so no chaos event is needed — the ward's
    # alarm_storm_hooks fire on the burst and on the calm
    # after it, with the same webhook/callback machinery as
    # the other hooks.

    def _storm_ward(self, hooks=None, alarm_storm=None):
        return Ward(
            beds=12,
            profiles=["stable"] * 12,
            chaos=[
                ChaosEvent(
                    "alarm_storm",
                    at=10,
                    duration=20,
                    beds=[0, 1, 2],
                ),
            ],
            seed=42,
            alarm_storm=alarm_storm,
            alarm_storm_hooks=hooks,
        )

    def test_validate_alarm_storm_hooks(self):
        hooks = validate_alarm_storm_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "alarm-storm")
        custom = validate_alarm_storm_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "alarm-storm")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_alarm_storm_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_alarm_storm_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_alarm_storm_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_alarm_storm_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_alarm_storm_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_alarm_storm_hooks("http://x/hooks")

    def test_validate_alarm_storm(self):
        self.assertEqual(
            validate_alarm_storm(None),
            {
                "threshold": 10,
                "window_s": 60.0,
                "slowest_bed_alert_threshold_s": None,
                "slowest_bed_alert_threshold_s_by_shift": {
                    "day": None,
                    "night": None,
                },
                "slowest_bed_alert_threshold_s_by_bed": {},
                "slowest_bed_alert_threshold_s_by_bed_and_shift": {},
            },
        )
        self.assertEqual(
            validate_alarm_storm({"threshold": 5}),
            {
                "threshold": 5,
                "window_s": 60.0,
                "slowest_bed_alert_threshold_s": None,
                "slowest_bed_alert_threshold_s_by_shift": {
                    "day": None,
                    "night": None,
                },
                "slowest_bed_alert_threshold_s_by_bed": {},
                "slowest_bed_alert_threshold_s_by_bed_and_shift": {},
            },
        )
        self.assertEqual(
            validate_alarm_storm({"window_s": 30}),
            {
                "threshold": 10,
                "window_s": 30.0,
                "slowest_bed_alert_threshold_s": None,
                "slowest_bed_alert_threshold_s_by_shift": {
                    "day": None,
                    "night": None,
                },
                "slowest_bed_alert_threshold_s_by_bed": {},
                "slowest_bed_alert_threshold_s_by_bed_and_shift": {},
            },
        )
        with self.assertRaises(ValueError):
            validate_alarm_storm({"threshold": 0})
        with self.assertRaises(ValueError):
            validate_alarm_storm({"threshold": 1.5})
        with self.assertRaises(ValueError):
            validate_alarm_storm({"window_s": 0})
        with self.assertRaises(ValueError):
            validate_alarm_storm({"rate": 5})
        with self.assertRaises(ValueError):
            validate_alarm_storm("10 in 60")

    def test_hooks_off_by_default(self):
        # No hooks configured: the storm still starts and
        # ends, and each event is recorded with no hook
        # invoked.
        ward = self._storm_ward()
        self.assertFalse(ward.alarm_storm_hooks.configured)
        for _ in range(100):
            ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertFalse(summary["storm_active"])
        self.assertIsNone(summary["started_t"])
        self.assertEqual(summary["alarms_in_window"], 0)
        self.assertEqual(summary["threshold"], 10)
        self.assertEqual(summary["window_s"], 60.0)
        self.assertEqual(summary["event_count"], 3)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("alarm_storm_started", 12.0),
                ("alarm_storm_ended", 73.0),
                ("alarm_storm_acknowledged", 73.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["alarm_storm_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["alarm_storm"]["event_count"], 3
        )

    def test_callback_hook_fires_for_start_end_and_acknowledged(self):
        seen = []
        ward = self._storm_ward({"callback": seen.append})
        self.assertTrue(ward.alarm_storm_hooks.configured)
        for _ in range(100):
            ward.tick()
        # Three events over the run: the burst on beds 0-2
        # crosses 10 alarms in 60 s at 12 s, the trailing
        # count falls back below 10 at 73 s, and the storm is
        # recognised as acknowledged in the same tick — its
        # last alarm was acked at 43 s, long before it ended,
        # so no alarm was still pending. The storm stays open
        # in between, but the hooks fire once on start, once
        # on end, and once on acknowledgement, not once a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("alarm_storm_started", 12.0),
                ("alarm_storm_ended", 73.0),
                ("alarm_storm_acknowledged", 73.0),
            ],
        )
        start, end, ack = seen
        self.assertEqual(start["threshold"], 10)
        self.assertEqual(start["window_s"], 60.0)
        self.assertEqual(start["alarms_in_window"], 13)
        self.assertEqual(start["beds"], [0, 1, 2])
        self.assertEqual(end["event"], "alarm_storm_ended")
        self.assertEqual(end["t"], 73.0)
        self.assertEqual(end["started_t"], 12.0)
        self.assertEqual(end["duration_s"], 61.0)
        self.assertEqual(end["peak_alarms_in_window"], 15)
        self.assertEqual(end["alarms_raised"], 15)
        self.assertEqual(end["beds"], [0, 1, 2])
        # The acknowledged event names the storm by when it
        # started, and carries when the last ack landed and
        # how long that took, with the shift on duty then.
        self.assertEqual(ack["event"], "alarm_storm_acknowledged")
        self.assertEqual(ack["t"], 73.0)
        self.assertEqual(ack["started_t"], 12.0)
        self.assertEqual(ack["ended_t"], 73.0)
        self.assertEqual(ack["duration_s"], 61.0)
        self.assertEqual(ack["threshold"], 10)
        self.assertEqual(ack["window_s"], 60.0)
        self.assertEqual(ack["peak_alarms_in_window"], 15)
        self.assertEqual(ack["alarms_raised"], 15)
        self.assertEqual(ack["alarms_acked"], 15)
        self.assertEqual(ack["ack_t"], 43.0)
        self.assertEqual(ack["time_to_ack_s"], 31.0)
        self.assertEqual(ack["ack_shift"], "day")
        self.assertEqual(ack["ack_nurses"], 3)
        self.assertEqual(ack["beds"], [0, 1, 2])
        # Every event records the invocation.
        summary = ward.alarm_storm_summary()
        self.assertEqual(summary["event_count"], 3)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["alarm_storm_hooks"],
            {"configured": True, "invoked": 3, "failed": 0, "retries": 0, "delivered": 3},
        )

    def test_storm_active_tracks_the_window(self):
        ward = self._storm_ward()
        for _ in range(11):
            ward.tick()
        self.assertFalse(
            ward.alarm_storm_summary()["storm_active"]
        )
        ward.tick()  # t=12: the 10th alarm in 60 s lands
        summary = ward.alarm_storm_summary()
        self.assertTrue(summary["storm_active"])
        self.assertEqual(summary["started_t"], 12.0)
        self.assertEqual(summary["alarms_in_window"], 13)
        for _ in range(60):
            ward.tick()
        self.assertTrue(
            ward.alarm_storm_summary()["storm_active"]
        )
        ward.tick()  # t=73: the burst ages out of the window
        summary = ward.alarm_storm_summary()
        self.assertFalse(summary["storm_active"])
        self.assertIsNone(summary["started_t"])

    def test_start_and_end_fire_again_for_a_second_storm(self):
        # Two alarm storms on the same beds: the start, the
        # end, and the acknowledgement fire once per storm —
        # the detector re-arms when the trailing count falls
        # back below the threshold, so the second burst fires
        # again.
        seen = []
        ward = Ward(
            beds=12,
            profiles=["stable"] * 12,
            chaos=[
                ChaosEvent(
                    "alarm_storm",
                    at=10,
                    duration=20,
                    beds=[0, 1, 2],
                ),
                ChaosEvent(
                    "alarm_storm",
                    at=100,
                    duration=20,
                    beds=[0, 1, 2],
                ),
            ],
            seed=42,
            alarm_storm_hooks={"callback": seen.append},
        )
        for _ in range(200):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("alarm_storm_started", 12.0),
                ("alarm_storm_ended", 73.0),
                ("alarm_storm_acknowledged", 73.0),
                ("alarm_storm_started", 102.0),
                ("alarm_storm_ended", 163.0),
                ("alarm_storm_acknowledged", 163.0),
            ],
        )
        self.assertEqual(
            ward.alarm_storm_summary()[
                "alarm_storm_hooks"
            ],
            {"configured": True, "invoked": 6, "failed": 0, "retries": 0, "delivered": 6},
        )

    def test_high_threshold_never_starts_a_storm(self):
        # The same burst raises 15 alarms; a threshold of 100
        # never sees a storm, and the ward behaves exactly as
        # before — no events, no hooks.
        ward = self._storm_ward(alarm_storm={"threshold": 100})
        for _ in range(100):
            ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertFalse(summary["storm_active"])
        self.assertEqual(summary["event_count"], 0)
        self.assertEqual(summary["alarms_in_window"], 0)

    def test_low_threshold_starts_on_the_first_alarm(self):
        # A threshold of 1 starts a storm on the very first
        # alarm a quiet ward raises, and ends it once that
        # alarm ages out of the window — but the storm is only
        # acknowledged when the nurse acks that alarm, 30 s
        # after it was raised, so the acknowledged event lands
        # later than the ended one.
        seen = []
        ward = Ward(
            beds=2,
            profiles=["hypoxic", "stable"],
            seed=42,
            alarm_storm={"threshold": 1, "window_s": 10.0},
            alarm_storm_hooks={"callback": seen.append},
        )
        for _ in range(40):
            ward.tick()
        self.assertEqual(
            [p["event"] for p in seen],
            [
                "alarm_storm_started",
                "alarm_storm_ended",
                "alarm_storm_acknowledged",
            ],
        )
        start, end, ack = seen
        self.assertEqual(start["alarms_in_window"], 1)
        # The alarm raised at start["t"] stays inside the
        # trailing window through start["t"] + window_s — the
        # window is inclusive at both ends, like the alarm
        # rate — and ages out on the next tick, which ends
        # the storm.
        self.assertEqual(
            end["t"], start["t"] + 10.0 + 1.0
        )
        # The one alarm is acked 30 s after it was raised —
        # after the storm has already ended — and that is
        # when the acknowledged event fires.
        self.assertEqual(ack["t"], start["t"] + 30.0)
        self.assertEqual(ack["ack_t"], start["t"] + 30.0)
        self.assertEqual(ack["time_to_ack_s"], 30.0)
        self.assertEqual(ack["alarms_raised"], 1)
        self.assertEqual(ack["alarms_acked"], 1)

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._storm_ward({"callback": boom})
        for _ in range(11):
            ward.tick()  # t=11: the burst has not crossed yet
        snap = ward.tick()  # t=12: storm starts, hook raises
        self.assertTrue(snap["alarm_storm"]["storm_active"])
        snap = ward.tick()  # t=13: the tick still completes
        self.assertTrue(snap["alarm_storm"]["storm_active"])
        event = ward.alarm_storm_summary()["events"][0]
        self.assertEqual(event["event"], "alarm_storm_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.alarm_storm_summary()[
            "alarm_storm_hooks"
        ]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._storm_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(100):
                ward.tick()
            self.assertTrue(ward.alarm_storm_hooks.wait(timeout=5))
            self.assertEqual(len(received), 3)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("alarm_storm_started", 12.0),
                    ("alarm_storm_ended", 73.0),
                    ("alarm_storm_acknowledged", 73.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "alarm_storm_started"][0]
            self.assertEqual(start["beds"], [0, 1, 2])
            ack = [p for p in payloads if p["event"] == "alarm_storm_acknowledged"][0]
            self.assertEqual(ack["started_t"], 12.0)
            self.assertEqual(ack["ack_t"], 43.0)
            self.assertEqual(ack["time_to_ack_s"], 31.0)
            self.assertEqual(ack["ack_shift"], "day")
            self.assertEqual(ack["ack_nurses"], 3)
            summary = ward.alarm_storm_summary()
            self.assertEqual(
                summary["alarm_storm_hooks"],
                {"configured": True, "invoked": 3, "failed": 0, "retries": 0, "delivered": 3},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_acknowledgement_metrics_for_one_storm(self):
        # The storm's alarms are acknowledged by the nurse on
        # duty after the staffing delay: the burst raises its
        # last alarm at 13 s, so the last ack lands at 43 s —
        # 31.0 s after the storm started at 12 s — and the
        # storm is acknowledged, with no alarm still pending
        # when it ends at 73 s. The record names the shift on
        # duty at the ack and how many nurses it had.
        ward = self._storm_ward()
        for _ in range(100):
            ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary["acknowledgement"],
            {
                "storms": 1,
                "acknowledged": 1,
                "unacknowledged": 0,
                "mean_time_to_ack_s": 31.0,
                "max_time_to_ack_s": 31.0,
                "by_shift": {
                    "day": {
                        "storms": 1,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                    },
                    "night": {
                        "storms": 0,
                        "mean_time_to_ack_s": None,
                        "max_time_to_ack_s": None,
                    },
                },
            },
        )
        self.assertEqual(
            summary["storms"],
            [
                {
                    "started_t": 12.0,
                    "ended_t": 73.0,
                    "duration_s": 61.0,
                    "peak_alarms_in_window": 15,
                    "alarms_raised": 15,
                    "alarms_acked": 15,
                    "alarms_pending": 0,
                    "alarms_pending_at_end": 0,
                    "beds": [0, 1, 2],
                    "bed_acks": [
                        {
                            "bed": 0,
                            "alarms_raised": 5,
                            "alarms_acked": 5,
                            "alarms_pending": 0,
                            "last_ack_t": 43.0,
                            "time_to_ack_s": 31.0,
                            "ack_shift": "day",
                            "ack_nurses": 3,
                        },
                        {
                            "bed": 1,
                            "alarms_raised": 5,
                            "alarms_acked": 5,
                            "alarms_pending": 0,
                            "last_ack_t": 43.0,
                            "time_to_ack_s": 31.0,
                            "ack_shift": "day",
                            "ack_nurses": 3,
                        },
                        {
                            "bed": 2,
                            "alarms_raised": 5,
                            "alarms_acked": 5,
                            "alarms_pending": 0,
                            "last_ack_t": 42.0,
                            "time_to_ack_s": 30.0,
                            "ack_shift": "day",
                            "ack_nurses": 3,
                        },
                    ],
                    "acknowledged": True,
                    "ack_t": 43.0,
                    "time_to_ack_s": 31.0,
                    "ack_shift": "day",
                    "ack_nurses": 3,
                }
            ],
        )
        # The end event carries how many storm alarms were
        # still pending when the storm ended.
        end = [
            e for e in summary["events"]
            if e["event"] == "alarm_storm_ended"
        ][0]
        self.assertEqual(end["alarms_pending_at_end"], 0)
        # The snapshot carries the same acknowledgement totals.
        self.assertEqual(
            ward.snapshot()["alarm_storm"]["acknowledgement"],
            summary["acknowledgement"],
        )

    def test_open_storm_is_unacknowledged_with_all_alarms_pending(self):
        # Mid-storm, before the first ack delay has passed, the
        # storm is unacknowledged and every one of its alarms
        # is still pending — the totals say so, and the open
        # storm is listed with no end and no ack yet.
        ward = self._storm_ward()
        for _ in range(40):
            ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertTrue(summary["storm_active"])
        self.assertEqual(
            summary["acknowledgement"],
            {
                "storms": 1,
                "acknowledged": 0,
                "unacknowledged": 1,
                "mean_time_to_ack_s": None,
                "max_time_to_ack_s": None,
                "by_shift": {
                    "day": {
                        "storms": 0,
                        "mean_time_to_ack_s": None,
                        "max_time_to_ack_s": None,
                    },
                    "night": {
                        "storms": 0,
                        "mean_time_to_ack_s": None,
                        "max_time_to_ack_s": None,
                    },
                },
            },
        )
        storm = summary["storms"][0]
        self.assertIsNone(storm["ended_t"])
        self.assertIsNone(storm["duration_s"])
        self.assertIsNone(storm["alarms_pending_at_end"])
        self.assertEqual(storm["alarms_raised"], 15)
        self.assertEqual(storm["alarms_acked"], 0)
        self.assertEqual(storm["alarms_pending"], 15)
        self.assertFalse(storm["acknowledged"])
        self.assertIsNone(storm["ack_t"])
        self.assertIsNone(storm["time_to_ack_s"])
        # No bed is timed yet: every bed still has all five
        # of its storm alarms pending, so each bed's time to
        # ack is null until its last alarm is acked.
        self.assertEqual(
            storm["bed_acks"],
            [
                {
                    "bed": b,
                    "alarms_raised": 5,
                    "alarms_acked": 0,
                    "alarms_pending": 5,
                    "last_ack_t": None,
                    "time_to_ack_s": None,
                    "ack_shift": None,
                    "ack_nurses": None,
                }
                for b in (0, 1, 2)
            ],
        )

    def test_thin_roster_storm_ends_with_every_alarm_pending(self):
        # One nurse for twelve beds takes 90 s to acknowledge,
        # so the storm is over at 73 s long before its alarms
        # are acked: all 15 are still pending when it ends, and
        # the last ack lands at 103 s — 91.0 s after the storm
        # started — with the one nurse on duty named in the
        # record.
        ward = Ward(
            beds=12,
            profiles=["stable"] * 12,
            chaos=[
                ChaosEvent(
                    "alarm_storm",
                    at=10,
                    duration=20,
                    beds=[0, 1, 2],
                ),
            ],
            seed=42,
            staffing={
                "day": {"nurse": 1, "doctor": 1, "tech": 1},
                "night": {"nurse": 1, "doctor": 1, "tech": 0},
            },
        )
        for _ in range(200):
            ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary["acknowledgement"],
            {
                "storms": 1,
                "acknowledged": 1,
                "unacknowledged": 0,
                "mean_time_to_ack_s": 91.0,
                "max_time_to_ack_s": 91.0,
                "by_shift": {
                    "day": {
                        "storms": 1,
                        "mean_time_to_ack_s": 91.0,
                        "max_time_to_ack_s": 91.0,
                    },
                    "night": {
                        "storms": 0,
                        "mean_time_to_ack_s": None,
                        "max_time_to_ack_s": None,
                    },
                },
            },
        )
        storm = summary["storms"][0]
        self.assertEqual(storm["alarms_pending_at_end"], 15)
        self.assertTrue(storm["acknowledged"])
        self.assertEqual(storm["ack_t"], 103.0)
        self.assertEqual(storm["time_to_ack_s"], 91.0)
        self.assertEqual(storm["ack_shift"], "day")
        self.assertEqual(storm["ack_nurses"], 1)

    def test_acknowledged_event_fires_when_last_alarm_acked_after_end(self):
        # One nurse for twelve beds takes 90 s to acknowledge,
        # so the storm ends at 73 s with all 15 alarms still
        # pending — and the acknowledged event fires only when
        # the last of them is acked, at 103 s, 91.0 s after the
        # storm started, naming the one nurse on duty.
        seen = []
        ward = Ward(
            beds=12,
            profiles=["stable"] * 12,
            chaos=[
                ChaosEvent(
                    "alarm_storm",
                    at=10,
                    duration=20,
                    beds=[0, 1, 2],
                ),
            ],
            seed=42,
            staffing={
                "day": {"nurse": 1, "doctor": 1, "tech": 1},
                "night": {"nurse": 1, "doctor": 1, "tech": 0},
            },
            alarm_storm_hooks={"callback": seen.append},
        )
        for _ in range(200):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("alarm_storm_started", 12.0),
                ("alarm_storm_ended", 73.0),
                ("alarm_storm_acknowledged", 103.0),
            ],
        )
        ack = seen[2]
        self.assertEqual(ack["started_t"], 12.0)
        self.assertEqual(ack["ended_t"], 73.0)
        self.assertEqual(ack["duration_s"], 61.0)
        self.assertEqual(ack["peak_alarms_in_window"], 15)
        self.assertEqual(ack["alarms_raised"], 15)
        self.assertEqual(ack["alarms_acked"], 15)
        self.assertEqual(ack["ack_t"], 103.0)
        self.assertEqual(ack["time_to_ack_s"], 91.0)
        self.assertEqual(ack["ack_shift"], "day")
        self.assertEqual(ack["ack_nurses"], 1)
        self.assertEqual(ack["beds"], [0, 1, 2])
        # The acknowledged event carries the per-bed times
        # too: bed 2's alarms were all acked a second sooner.
        self.assertEqual(
            ack["bed_acks"],
            [
                {
                    "bed": 0,
                    "alarms_raised": 5,
                    "alarms_acked": 5,
                    "alarms_pending": 0,
                    "last_ack_t": 103.0,
                    "time_to_ack_s": 91.0,
                    "ack_shift": "day",
                    "ack_nurses": 1,
                },
                {
                    "bed": 1,
                    "alarms_raised": 5,
                    "alarms_acked": 5,
                    "alarms_pending": 0,
                    "last_ack_t": 103.0,
                    "time_to_ack_s": 91.0,
                    "ack_shift": "day",
                    "ack_nurses": 1,
                },
                {
                    "bed": 2,
                    "alarms_raised": 5,
                    "alarms_acked": 5,
                    "alarms_pending": 0,
                    "last_ack_t": 102.0,
                    "time_to_ack_s": 90.0,
                    "ack_shift": "day",
                    "ack_nurses": 1,
                },
            ],
        )

    def test_two_storms_acknowledge_each_and_mean(self):
        # Two bursts, two storms, each acknowledged 31.0 s
        # after it started — the mean and the max agree, and
        # both records are listed in order.
        seen = []
        ward = Ward(
            beds=12,
            profiles=["stable"] * 12,
            chaos=[
                ChaosEvent(
                    "alarm_storm",
                    at=10,
                    duration=20,
                    beds=[0, 1, 2],
                ),
                ChaosEvent(
                    "alarm_storm",
                    at=100,
                    duration=20,
                    beds=[0, 1, 2],
                ),
            ],
            seed=42,
            alarm_storm_hooks={"callback": seen.append},
        )
        for _ in range(200):
            ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary["acknowledgement"],
            {
                "storms": 2,
                "acknowledged": 2,
                "unacknowledged": 0,
                "mean_time_to_ack_s": 31.0,
                "max_time_to_ack_s": 31.0,
                "by_shift": {
                    "day": {
                        "storms": 2,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                    },
                    "night": {
                        "storms": 0,
                        "mean_time_to_ack_s": None,
                        "max_time_to_ack_s": None,
                    },
                },
            },
        )
        self.assertEqual(
            [
                (s["started_t"], s["ended_t"], s["ack_t"],
                 s["time_to_ack_s"])
                for s in summary["storms"]
            ],
            [
                (12.0, 73.0, 43.0, 31.0),
                (102.0, 163.0, 133.0, 31.0),
            ],
        )

    def test_per_bed_ack_times_differ_when_beds_join_late(self):
        # Bed 0's burst starts at 10 s, beds 1 and 2 join at
        # 15 s, so the storm starts at 17 s once the window
        # holds 10 alarms — and bed 0's alarms, raised first,
        # are acked first: bed 0 clears in 26.0 s, beds 1 and
        # 2 in 30.0 s, while the storm as a whole takes 30.0 s.
        # That is the point of the per-bed record: a dashboard
        # can see which bed the nurses cleared last.
        ward = Ward(
            beds=12,
            profiles=["stable"] * 12,
            chaos=[
                ChaosEvent(
                    "alarm_storm",
                    at=10,
                    duration=5,
                    beds=[0],
                ),
                ChaosEvent(
                    "alarm_storm",
                    at=15,
                    duration=5,
                    beds=[1, 2],
                ),
            ],
            seed=42,
        )
        for _ in range(100):
            ward.tick()
        summary = ward.alarm_storm_summary()
        storm = summary["storms"][0]
        self.assertEqual(storm["started_t"], 17.0)
        self.assertEqual(storm["ended_t"], 77.0)
        self.assertEqual(storm["alarms_raised"], 15)
        self.assertTrue(storm["acknowledged"])
        self.assertEqual(storm["time_to_ack_s"], 30.0)
        self.assertEqual(
            [
                (b["bed"], b["time_to_ack_s"])
                for b in storm["bed_acks"]
            ],
            [(0, 26.0), (1, 30.0), (2, 30.0)],
        )
        self.assertEqual(
            [
                (b["bed"], b["alarms_raised"], b["alarms_acked"],
                 b["last_ack_t"])
                for b in storm["bed_acks"]
            ],
            [
                (0, 5, 5, 43.0),
                (1, 5, 5, 47.0),
                (2, 5, 5, 47.0),
            ],
        )

    def test_scenario_alarm_storm_ack(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "alarm-storm-ack.json"
            )
        )
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        ward = build_ward(cfg, seed=42)
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(100):
                ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary["acknowledgement"],
            {
                "storms": 1,
                "acknowledged": 1,
                "unacknowledged": 0,
                "mean_time_to_ack_s": 31.0,
                "max_time_to_ack_s": 31.0,
                "by_shift": {
                    "day": {
                        "storms": 1,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                    },
                    "night": {
                        "storms": 0,
                        "mean_time_to_ack_s": None,
                        "max_time_to_ack_s": None,
                    },
                },
            },
        )
        # The run summary carries the same acknowledgement
        # totals and the per-storm record from the last tick.
        run = summarize(path)
        self.assertEqual(
            run["alarm_storm"]["acknowledgement"],
            summary["acknowledgement"],
        )
        self.assertEqual(
            run["alarm_storm"]["storms"], summary["storms"]
        )
        self.assertFalse(run["alarm_storm"]["storm_active"])

    def test_scenario_alarm_storm_ack_per_bed(self):
        # The staggered burst — bed 0 at 10 s, beds 1 and 2
        # at 15 s — starts the storm at 17 s, and the storm
        # record times each bed separately: bed 0 clears in
        # 26.0 s, beds 1 and 2 in 30.0 s. The run summary
        # carries the same per-bed record from the last tick.
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "alarm-storm-ack-per-bed.json"
            )
        )
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        ward = build_ward(cfg, seed=42)
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(100):
                ward.tick()
        summary = ward.alarm_storm_summary()
        storm = summary["storms"][0]
        self.assertEqual(storm["started_t"], 17.0)
        self.assertTrue(storm["acknowledged"])
        self.assertEqual(
            [
                (b["bed"], b["time_to_ack_s"])
                for b in storm["bed_acks"]
            ],
            [(0, 26.0), (1, 30.0), (2, 30.0)],
        )
        run = summarize(path)
        self.assertEqual(
            run["alarm_storm"]["storms"], summary["storms"]
        )

    def test_scenario_alarm_storm_ack_totals(self):
        # Two staggered bursts, two storms: bed 0 clears
        # in 26.0 s both times, beds 1 and 2 in 30.0 s then
        # 31.0 s — the totals across storms say bed 0 is
        # the fastest to clear over the whole run, beds 1
        # and 2 the slowest. The run summary carries the
        # same totals from the last tick.
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "alarm-storm-ack-totals.json"
            )
        )
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        ward = build_ward(cfg, seed=42)
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(220):
                ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary["bed_ack_totals"],
            [
                {
                    "bed": 0,
                    "storms": 2,
                    "alarms_raised": 10,
                    "alarms_acked": 10,
                    "alarms_pending": 0,
                    "mean_time_to_ack_s": 26.0,
                    "max_time_to_ack_s": 26.0,
                },
                {
                    "bed": 1,
                    "storms": 2,
                    "alarms_raised": 10,
                    "alarms_acked": 10,
                    "alarms_pending": 0,
                    "mean_time_to_ack_s": 30.5,
                    "max_time_to_ack_s": 31.0,
                },
                {
                    "bed": 2,
                    "storms": 2,
                    "alarms_raised": 10,
                    "alarms_acked": 10,
                    "alarms_pending": 0,
                    "mean_time_to_ack_s": 30.5,
                    "max_time_to_ack_s": 31.0,
                },
            ],
        )
        run = summarize(path)
        self.assertEqual(
            run["alarm_storm"]["bed_ack_totals"],
            summary["bed_ack_totals"],
        )

    def test_alarm_storm_ack_totals_skip_pending_storms(self):
        # One nurse for twelve beds: the first storm's
        # alarms take 86-90 s to clear and the second storm
        # is still open at 160 s, so each bed's mean and
        # longest time count only the storm it fully
        # cleared — the open storm adds pending alarms but
        # no time.
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "alarm-storm-ack-totals.json"
            )
        )
        cfg["staffing"] = {
            "day": {"nurse": 1, "doctor": 1, "tech": 1},
            "night": {"nurse": 1, "doctor": 1, "tech": 0},
            "start_hour": 8,
        }
        ward = build_ward(cfg, seed=42)
        for _ in range(160):
            ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            [
                (
                    b["bed"],
                    b["mean_time_to_ack_s"],
                    b["max_time_to_ack_s"],
                )
                for b in summary["bed_ack_totals"]
            ],
            [(0, 86.0, 86.0), (1, 90.0, 90.0), (2, 90.0, 90.0)],
        )
        self.assertTrue(
            all(
                b["alarms_pending"] == 5
                for b in summary["bed_ack_totals"]
            )
        )
        # The open second storm adds pending alarms but no
        # time, and no shift: the per-bed-per-shift totals
        # count only the first storm, all cleared on days.
        self.assertEqual(
            summary["bed_ack_totals_by_shift"],
            {
                "day": [
                    {
                        "bed": 0,
                        "storms": 1,
                        "alarms_raised": 5,
                        "alarms_acked": 5,
                        "alarms_pending": 0,
                        "mean_time_to_ack_s": 86.0,
                        "max_time_to_ack_s": 86.0,
                    },
                    {
                        "bed": 1,
                        "storms": 1,
                        "alarms_raised": 5,
                        "alarms_acked": 5,
                        "alarms_pending": 0,
                        "mean_time_to_ack_s": 90.0,
                        "max_time_to_ack_s": 90.0,
                    },
                    {
                        "bed": 2,
                        "storms": 1,
                        "alarms_raised": 5,
                        "alarms_acked": 5,
                        "alarms_pending": 0,
                        "mean_time_to_ack_s": 90.0,
                        "max_time_to_ack_s": 90.0,
                    },
                ],
                "night": [],
            },
        )

    def test_alarm_storm_ack_totals_empty_without_storms(self):
        ward = Ward(beds=12, rate_hz=1.0, seed=42)
        self.assertEqual(
            ward.alarm_storm_summary()["bed_ack_totals"], []
        )
        self.assertEqual(
            ward.alarm_storm_summary()[
                "bed_ack_totals_by_shift"
            ],
            {"day": [], "night": []},
        )

    def test_scenario_alarm_storm_slowest_bed_alert(self):
        # The same burst twice, with a 30.0 s mean-ack
        # threshold: bed 0 averages 26.0 s and stays quiet,
        # beds 1 and 2 average 30.5 s and alert, each with
        # both storms cleared. The run summary carries the
        # same threshold and alerts from the last tick.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed.json",
            )
        )
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        ward = build_ward(cfg, seed=42)
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(220):
                ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary["slowest_bed_alert_threshold_s"], 30.0
        )
        self.assertEqual(
            summary["slowest_bed_alerts"],
            [
                {
                    "bed": 1,
                    "mean_time_to_ack_s": 30.5,
                    "max_time_to_ack_s": 31.0,
                    "threshold_s": 30.0,
                    "storms": 2,
                    "cleared_storms": 2,
                },
                {
                    "bed": 2,
                    "mean_time_to_ack_s": 30.5,
                    "max_time_to_ack_s": 31.0,
                    "threshold_s": 30.0,
                    "storms": 2,
                    "cleared_storms": 2,
                },
            ],
        )
        run = summarize(path)
        self.assertEqual(
            run["alarm_storm"]["slowest_bed_alert_threshold_s"],
            30.0,
        )
        self.assertEqual(
            run["alarm_storm"]["slowest_bed_alerts"],
            summary["slowest_bed_alerts"],
        )

    def test_alarm_storm_slowest_bed_alert_off_by_default(self):
        # No threshold configured: the same two storms
        # clear at the same means, but nothing alerts.
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "alarm-storm-ack-totals.json"
            )
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(220):
            ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertIsNone(
            summary["slowest_bed_alert_threshold_s"]
        )
        self.assertEqual(summary["slowest_bed_alerts"], [])

    def test_alarm_storm_slowest_bed_alerts_by_shift_empty_without_threshold(self):
        # No threshold configured: the same two storms
        # clear at the same means, but no bed alerts for
        # either shift.
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "alarm-storm-ack-totals.json"
            )
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(220):
            ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary["slowest_bed_alerts_by_shift"],
            {"day": [], "night": []},
        )

    def test_alarm_storm_slowest_bed_alert_ignores_uncleared_storms(self):
        # Twenty ticks in, the first storm is open and no
        # bed has cleared anything yet — a threshold of
        # 0.1 s still alerts on nobody, because a bed with
        # no fully-cleared storm has a null mean.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed.json",
            )
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(20):
            ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(summary["slowest_bed_alerts"], [])
        self.assertTrue(
            all(
                b["mean_time_to_ack_s"] is None
                for b in summary["bed_ack_totals"]
            )
        )

    def test_validate_alarm_storm_slowest_bed_threshold(self):
        self.assertEqual(
            validate_alarm_storm(
                {"slowest_bed_alert_threshold_s": 30}
            ),
            {
                "threshold": 10,
                "window_s": 60.0,
                "slowest_bed_alert_threshold_s": 30.0,
                "slowest_bed_alert_threshold_s_by_shift": {
                    "day": None,
                    "night": None,
                },
                "slowest_bed_alert_threshold_s_by_bed": {},
                "slowest_bed_alert_threshold_s_by_bed_and_shift": {},
            },
        )
        self.assertIsNone(
            validate_alarm_storm(
                {"slowest_bed_alert_threshold_s": None}
            )["slowest_bed_alert_threshold_s"]
        )
        for bad in (True, 0, -5, "30"):
            with self.assertRaises(ValueError):
                validate_alarm_storm(
                    {"slowest_bed_alert_threshold_s": bad}
                )

    def test_validate_alarm_storm_slowest_bed_threshold_by_shift(
        self,
    ):
        # A per-shift threshold is a dict of day and/or
        # night, each a number above 0 or null; a shift
        # left out stays null and falls back to the
        # ward-wide threshold, and the defaults are not
        # shared between calls — setting one call's night
        # threshold must not leak into the next.
        self.assertEqual(
            validate_alarm_storm(
                {
                    "slowest_bed_alert_threshold_s_by_shift": {
                        "night": 45
                    }
                }
            )["slowest_bed_alert_threshold_s_by_shift"],
            {"day": None, "night": 45.0},
        )
        self.assertEqual(
            validate_alarm_storm(
                {
                    "slowest_bed_alert_threshold_s_by_shift": {
                        "day": 25.0,
                        "night": None,
                    }
                }
            )["slowest_bed_alert_threshold_s_by_shift"],
            {"day": 25.0, "night": None},
        )
        self.assertEqual(
            validate_alarm_storm(None)[
                "slowest_bed_alert_threshold_s_by_shift"
            ],
            {"day": None, "night": None},
        )
        for bad in ("30", 30, True, 0, -5, ["night"], None):
            with self.assertRaises(ValueError):
                validate_alarm_storm(
                    {
                        "slowest_bed_alert_threshold_s_by_shift": (
                            bad
                        )
                    }
                )
        for bad_shift in (
            {"dawn": 30.0},
            {"night": True},
            {"night": 0},
            {"night": -5},
            {"night": "30"},
        ):
            with self.assertRaises(ValueError):
                validate_alarm_storm(
                    {
                        "slowest_bed_alert_threshold_s_by_shift": (
                            bad_shift
                        )
                    }
                )

    def test_validate_alarm_storm_slowest_bed_threshold_by_bed(
        self,
    ):
        # A per-bed threshold is a dict of bed numbers —
        # ints, or strings holding an int, as JSON gives —
        # each a number above 0 or null; a bed left out
        # stays out and falls back to the ward-wide
        # threshold, string keys normalize to ints, and
        # the defaults are not shared between calls — a
        # threshold for a bed the ward does not have fails
        # at Ward construction instead of silently never
        # firing.
        self.assertEqual(
            validate_alarm_storm(
                {
                    "slowest_bed_alert_threshold_s_by_bed": {
                        "1": 45
                    }
                }
            )["slowest_bed_alert_threshold_s_by_bed"],
            {1: 45.0},
        )
        self.assertEqual(
            validate_alarm_storm(
                {
                    "slowest_bed_alert_threshold_s_by_bed": {
                        2: 25.0,
                        3: None,
                    }
                }
            )["slowest_bed_alert_threshold_s_by_bed"],
            {2: 25.0, 3: None},
        )
        self.assertEqual(
            validate_alarm_storm(None)[
                "slowest_bed_alert_threshold_s_by_bed"
            ],
            {},
        )
        for bad in ("30", 30, True, 0, -5, ["1"], None):
            with self.assertRaises(ValueError):
                validate_alarm_storm(
                    {
                        "slowest_bed_alert_threshold_s_by_bed": (
                            bad
                        )
                    }
                )
        for bad_bed in (
            {"dawn": 30.0},
            {64: 30.0},
            {-1: 30.0},
            {1.0: 30.0},
            {True: 30.0},
            {"x": 30.0},
            {1: True},
            {1: 0},
            {1: -5},
            {1: "30"},
        ):
            with self.assertRaises(ValueError):
                validate_alarm_storm(
                    {
                        "slowest_bed_alert_threshold_s_by_bed": (
                            bad_bed
                        )
                    }
                )
        with self.assertRaises(ValueError):
            Ward(
                beds=4,
                alarm_storm={
                    "slowest_bed_alert_threshold_s_by_bed": {
                        5: 30.0
                    }
                },
            )

    def test_validate_alarm_storm_slowest_bed_threshold_by_bed_and_shift(
        self,
    ):
        # A per-bed-per-shift threshold is a dict of bed
        # numbers — ints, or strings holding an int, as
        # JSON gives — each a dict of day and/or night,
        # each a number above 0 or null; a shift left out
        # stays null and falls back to the bed's own
        # per-bed threshold, then the per-shift one, then
        # the ward-wide one, string keys normalize to
        # ints, and the defaults are not shared between
        # calls — a threshold for a bed the ward does not
        # have fails at Ward construction instead of
        # silently never firing.
        self.assertEqual(
            validate_alarm_storm(
                {
                    "slowest_bed_alert_threshold_s_by_bed_and_shift": {
                        "1": {"night": 45}
                    }
                }
            )["slowest_bed_alert_threshold_s_by_bed_and_shift"],
            {1: {"day": None, "night": 45.0}},
        )
        self.assertEqual(
            validate_alarm_storm(
                {
                    "slowest_bed_alert_threshold_s_by_bed_and_shift": {
                        2: {"day": 25.0, "night": None},
                    }
                }
            )["slowest_bed_alert_threshold_s_by_bed_and_shift"],
            {2: {"day": 25.0, "night": None}},
        )
        self.assertEqual(
            validate_alarm_storm(None)[
                "slowest_bed_alert_threshold_s_by_bed_and_shift"
            ],
            {},
        )
        for bad in ("30", 30, True, 0, -5, ["1"], None):
            with self.assertRaises(ValueError):
                validate_alarm_storm(
                    {
                        "slowest_bed_alert_threshold_s_by_bed_and_shift": (
                            bad
                        )
                    }
                )
        for bad_bed in (
            {"dawn": {"night": 30.0}},
            {64: {"night": 30.0}},
            {-1: {"night": 30.0}},
            {1.0: {"night": 30.0}},
            {True: {"night": 30.0}},
            {"x": {"night": 30.0}},
            {1: 30.0},
            {1: {"dawn": 30.0}},
            {1: {"night": True}},
            {1: {"night": 0}},
            {1: {"night": -5}},
            {1: {"night": "30"}},
        ):
            with self.assertRaises(ValueError):
                validate_alarm_storm(
                    {
                        "slowest_bed_alert_threshold_s_by_bed_and_shift": (
                            bad_bed
                        )
                    }
                )
        with self.assertRaises(ValueError):
            Ward(
                beds=4,
                alarm_storm={
                    "slowest_bed_alert_threshold_s_by_bed_and_shift": {
                        5: {"night": 30.0}
                    }
                },
            )

    def test_alarm_storm_endpoint_serves_json_and_is_503_while_partitioned(self):
        ward = self._storm_ward()
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/alarm-storm")
            self.assertEqual(status, 200)
            summary = json.loads(body)
            self.assertFalse(summary["storm_active"])
            self.assertEqual(summary["event_count"], 0)
            for _ in range(12):
                ward.tick()  # t=12: the storm starts
            status, body = get(port, "/alarm-storm")
            self.assertEqual(status, 200)
            summary = json.loads(body)
            self.assertTrue(summary["storm_active"])
            self.assertEqual(summary["event_count"], 1)
            # 503 while partitioned, like the other live endpoints.
            ward.partitioned = True
            status, body = get(port, "/alarm-storm")
            self.assertEqual(status, 503)
            ward.partitioned = False
            status, body = get(port, "/alarm-storm")
            self.assertEqual(status, 200)
        finally:
            server.shutdown()
            server.server_close()

    def test_alarm_storm_summary_filtered_by_bed(self):
        # The same two storms, threshold 30.0 s: beds 1 and
        # 2 alert at 30.5 s, bed 0 averages 26.0 s and stays
        # quiet. Filtered to bed 1, the summary carries only
        # bed 1's storms, ack times, totals, alerts, history,
        # and events; bed 0's view has the same storms but no
        # alerts; bed 5 raised in no storm and gets empty
        # everything; an unknown bed raises ValueError.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed.json",
            )
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(220):
            ward.tick()
        full = ward.alarm_storm_summary()
        self.assertNotIn("bed", full)
        self.assertEqual(len(full["storms"]), 2)
        one = ward.alarm_storm_summary(1)
        self.assertEqual(one["bed"], 1)
        self.assertEqual(len(one["storms"]), 2)
        for storm in one["storms"]:
            self.assertEqual(storm["beds"], [1])
            self.assertEqual(
                [e["bed"] for e in storm["bed_acks"]], [1]
            )
        self.assertEqual(
            [t["bed"] for t in one["bed_ack_totals"]], [1]
        )
        self.assertEqual(
            one["bed_ack_totals"][0]["mean_time_to_ack_s"],
            30.5,
        )
        self.assertEqual(
            one["bed_ack_totals_by_shift"],
            {
                "day": [
                    {
                        "bed": 1,
                        "storms": 2,
                        "alarms_raised": 10,
                        "alarms_acked": 10,
                        "alarms_pending": 0,
                        "mean_time_to_ack_s": 30.5,
                        "max_time_to_ack_s": 31.0,
                    }
                ],
                "night": [],
            },
        )
        self.assertEqual(
            one["slowest_bed_alerts"],
            [
                a
                for a in full["slowest_bed_alerts"]
                if a["bed"] == 1
            ],
        )
        self.assertEqual(
            one["slowest_bed_alerts_by_shift"],
            {
                shift: [
                    a
                    for a in full["slowest_bed_alerts_by_shift"][
                        shift
                    ]
                    if a["bed"] == 1
                ]
                for shift in ("day", "night")
            },
        )
        self.assertEqual(
            set(one["slowest_bed_alert_history"]), {"1"}
        )
        self.assertEqual(
            one["slowest_bed_alert_history"]["1"],
            full["slowest_bed_alert_history"]["1"],
        )
        self.assertEqual(
            one["slowest_bed_alert_history_by_shift"],
            {
                shift: [
                    e
                    for e in full[
                        "slowest_bed_alert_history_by_shift"
                    ][shift]
                    if e["bed"] == 1
                ]
                for shift in ("day", "night")
            },
        )
        self.assertEqual(
            one["slowest_bed_alert_episode_count"],
            full["slowest_bed_alert_episode_count"] // 2,
        )
        self.assertEqual(one["event_count"], len(one["events"]))
        self.assertLess(one["event_count"], full["event_count"])
        self.assertTrue(
            all(
                e.get("bed") == 1 or 1 in e.get("beds", [])
                for e in one["events"]
            )
        )
        zero = ward.alarm_storm_summary(0)
        self.assertEqual(len(zero["storms"]), 2)
        self.assertEqual(zero["slowest_bed_alerts"], [])
        self.assertEqual(zero["slowest_bed_alert_history"], {})
        self.assertEqual(
            [t["bed"] for t in zero["bed_ack_totals"]], [0]
        )
        five = ward.alarm_storm_summary(5)
        self.assertEqual(five["storms"], [])
        self.assertEqual(five["bed_ack_totals"], [])
        self.assertEqual(
            five["bed_ack_totals_by_shift"],
            {"day": [], "night": []},
        )
        self.assertEqual(five["slowest_bed_alerts"], [])
        self.assertEqual(five["slowest_bed_alert_history"], {})
        self.assertEqual(five["events"], [])
        self.assertEqual(five["event_count"], 0)
        self.assertFalse(five["storm_active"])
        self.assertEqual(five["alarms_in_window"], 0)
        self.assertEqual(
            five["acknowledgement"]["storms"], 0
        )
        with self.assertRaises(ValueError):
            ward.alarm_storm_summary(99)

    def test_alarm_storm_summary_filtered_by_shift(self):
        # Two storms across a shift change, on a ward whose
        # clock starts at 18:00: the first storm is raised
        # and acknowledged on the day shift, the second
        # straddles the 19:00 change — bed 0's alarms are
        # acked at 3595, still on days, beds 1 and 2's at
        # 3605, on nights. Filtered to days, the summary
        # carries both storms — the second narrowed to bed 0
        # — with the ack totals over them; filtered to
        # nights, only the second storm, narrowed to beds 1
        # and 2. While the second storm is still open, at
        # 3600, it is active on nights too — the shift on
        # duty now — with empty beds until a bed's alarms
        # are acked on it, and no alarm in its window was
        # raised on nights yet. An unknown shift raises
        # ValueError.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-by-shift.json",
            )
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(3600):
            ward.tick()
        full = ward.alarm_storm_summary()
        day = ward.alarm_storm_summary(shift="day")
        night = ward.alarm_storm_summary(shift="night")
        self.assertNotIn("shift", full)
        self.assertEqual(day["shift"], "day")
        self.assertEqual(night["shift"], "night")
        self.assertEqual(
            day["alarms_in_window"], full["alarms_in_window"]
        )
        self.assertEqual(night["alarms_in_window"], 0)
        self.assertTrue(day["storm_active"])
        self.assertTrue(night["storm_active"])
        self.assertEqual(len(day["storms"]), 2)
        self.assertEqual(len(night["storms"]), 1)
        self.assertEqual(night["storms"][0]["beds"], [])
        self.assertEqual(night["storms"][0]["bed_acks"], [])
        self.assertEqual(night["events"], [])
        for _ in range(200):
            ward.tick()
        full = ward.alarm_storm_summary()
        day = ward.alarm_storm_summary(shift="day")
        night = ward.alarm_storm_summary(shift="night")
        self.assertEqual(len(full["storms"]), 2)
        self.assertEqual(len(day["storms"]), 2)
        self.assertEqual(len(night["storms"]), 1)
        self.assertEqual(
            [s["beds"] for s in day["storms"]],
            [[0, 1, 2], [0]],
        )
        self.assertEqual(
            [s["beds"] for s in night["storms"]], [[1, 2]]
        )
        self.assertEqual(
            [
                (b["bed"], b["time_to_ack_s"], b["ack_shift"])
                for b in night["storms"][0]["bed_acks"]
            ],
            [(1, 31.0, "night"), (2, 31.0, "night")],
        )
        self.assertEqual(
            day["acknowledgement"],
            {
                "storms": 2,
                "acknowledged": 2,
                "unacknowledged": 0,
                "mean_time_to_ack_s": 30.5,
                "max_time_to_ack_s": 31.0,
                "by_shift": {
                    "day": {
                        "storms": 1,
                        "mean_time_to_ack_s": 30.0,
                        "max_time_to_ack_s": 30.0,
                    },
                },
            },
        )
        self.assertEqual(
            night["acknowledgement"],
            {
                "storms": 1,
                "acknowledged": 1,
                "unacknowledged": 0,
                "mean_time_to_ack_s": 31.0,
                "max_time_to_ack_s": 31.0,
                "by_shift": {
                    "night": {
                        "storms": 1,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                    },
                },
            },
        )
        self.assertEqual(
            set(day["acknowledgement"]["by_shift"]), {"day"}
        )
        self.assertEqual(
            set(night["acknowledgement"]["by_shift"]), {"night"}
        )
        self.assertEqual(
            [t["bed"] for t in night["bed_ack_totals"]],
            [1, 2],
        )
        self.assertEqual(
            [
                t["mean_time_to_ack_s"]
                for t in night["bed_ack_totals"]
            ],
            [31.0, 31.0],
        )
        self.assertEqual(
            [
                (t["bed"], t["mean_time_to_ack_s"])
                for t in day["bed_ack_totals_by_shift"]["day"]
            ],
            [(0, 23.5), (1, 30.0), (2, 30.0)],
        )
        self.assertEqual(
            set(day["bed_ack_totals_by_shift"]), {"day"}
        )
        self.assertEqual(
            set(night["bed_ack_totals_by_shift"]), {"night"}
        )
        self.assertEqual(
            [
                (t["bed"], t["mean_time_to_ack_s"])
                for t in night["bed_ack_totals_by_shift"][
                    "night"
                ]
            ],
            [(1, 31.0), (2, 31.0)],
        )
        self.assertEqual(
            [(e["event"], e["t"]) for e in day["events"]],
            [
                ("alarm_storm_started", 17.0),
                ("alarm_storm_ended", 77.0),
                ("alarm_storm_acknowledged", 77.0),
                ("alarm_storm_started", 3574.0),
                ("alarm_storm_acknowledged", 3634.0),
            ],
        )
        self.assertEqual(
            [(e["event"], e["t"]) for e in night["events"]],
            [
                ("alarm_storm_ended", 3634.0),
                ("alarm_storm_acknowledged", 3634.0),
            ],
        )
        self.assertEqual(day["event_count"], len(day["events"]))
        self.assertEqual(
            night["event_count"], len(night["events"])
        )
        self.assertFalse(day["storm_active"])
        self.assertFalse(night["storm_active"])
        self.assertEqual(day["alarms_in_window"], 0)
        self.assertEqual(night["alarms_in_window"], 0)
        with self.assertRaises(ValueError):
            ward.alarm_storm_summary(shift="week")

    def test_alarm_storm_summary_filtered_by_bed_and_shift(self):
        # Two storms across a shift change, on a ward whose
        # clock starts at 18:00: the first storm is raised
        # and acknowledged on the day shift, the second
        # straddles the 19:00 change — bed 0's alarms are
        # acked at 3595, still on days, beds 1 and 2's at
        # 3605, on nights. Filtered to bed 1 on nights, the
        # summary carries only the second storm, narrowed to
        # bed 1; filtered to bed 1 on days, only the first;
        # bed 0 on nights carries no storm at all, because
        # bed 0 was cleared on days both times. While the
        # second storm is still open, at 3600, it is active
        # for bed 1 on nights — the shift on duty now — with
        # empty beds until bed 1's alarms are acked on it,
        # and no alarm in its window was raised on nights
        # yet. An unknown bed, or an unknown shift, still
        # raises ValueError.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-by-shift.json",
            )
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(3600):
            ward.tick()
        one_night = ward.alarm_storm_summary(1, shift="night")
        self.assertEqual(one_night["bed"], 1)
        self.assertEqual(one_night["shift"], "night")
        self.assertTrue(one_night["storm_active"])
        self.assertEqual(one_night["started_t"], 3574.0)
        self.assertEqual(len(one_night["storms"]), 1)
        self.assertEqual(one_night["storms"][0]["beds"], [])
        self.assertEqual(one_night["storms"][0]["bed_acks"], [])
        self.assertEqual(one_night["alarms_in_window"], 0)
        self.assertEqual(one_night["events"], [])
        self.assertEqual(one_night["event_count"], 0)
        one_day = ward.alarm_storm_summary(1, shift="day")
        self.assertFalse(one_day["storm_active"])
        self.assertEqual(len(one_day["storms"]), 1)
        self.assertEqual(one_day["storms"][0]["beds"], [1])
        self.assertEqual(one_day["alarms_in_window"], 5)
        zero_night = ward.alarm_storm_summary(0, shift="night")
        self.assertTrue(zero_night["storm_active"])
        self.assertEqual(zero_night["started_t"], 3574.0)
        self.assertEqual(len(zero_night["storms"]), 1)
        self.assertEqual(zero_night["storms"][0]["beds"], [])
        self.assertEqual(zero_night["alarms_in_window"], 0)
        for _ in range(200):
            ward.tick()
        one_night = ward.alarm_storm_summary(1, shift="night")
        one_day = ward.alarm_storm_summary(1, shift="day")
        zero_night = ward.alarm_storm_summary(0, shift="night")
        zero_day = ward.alarm_storm_summary(0, shift="day")
        self.assertFalse(one_night["storm_active"])
        self.assertEqual(len(one_night["storms"]), 1)
        self.assertEqual(
            [
                (b["bed"], b["time_to_ack_s"], b["ack_shift"])
                for b in one_night["storms"][0]["bed_acks"]
            ],
            [(1, 31.0, "night")],
        )
        self.assertEqual(
            [t["bed"] for t in one_night["bed_ack_totals"]],
            [1],
        )
        self.assertEqual(
            one_night["bed_ack_totals"][0][
                "mean_time_to_ack_s"
            ],
            31.0,
        )
        self.assertEqual(
            one_night["bed_ack_totals_by_shift"],
            {
                "night": [
                    {
                        "bed": 1,
                        "storms": 1,
                        "alarms_raised": 5,
                        "alarms_acked": 5,
                        "alarms_pending": 0,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                    }
                ],
            },
        )
        self.assertEqual(
            one_night["acknowledgement"],
            {
                "storms": 1,
                "acknowledged": 1,
                "unacknowledged": 0,
                "mean_time_to_ack_s": 31.0,
                "max_time_to_ack_s": 31.0,
                "by_shift": {
                    "night": {
                        "storms": 1,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                    },
                },
            },
        )
        self.assertEqual(
            set(one_night["acknowledgement"]["by_shift"]),
            {"night"},
        )
        self.assertEqual(
            [(e["event"], e["t"]) for e in one_night["events"]],
            [
                ("alarm_storm_ended", 3634.0),
                ("alarm_storm_acknowledged", 3634.0),
            ],
        )
        self.assertEqual(
            one_night["event_count"], len(one_night["events"])
        )
        self.assertEqual(len(one_day["storms"]), 1)
        self.assertEqual(
            [
                (b["bed"], b["time_to_ack_s"], b["ack_shift"])
                for b in one_day["storms"][0]["bed_acks"]
            ],
            [(1, 30.0, "day")],
        )
        self.assertEqual(
            one_day["bed_ack_totals"][0][
                "mean_time_to_ack_s"
            ],
            30.0,
        )
        self.assertEqual(
            one_day["bed_ack_totals_by_shift"],
            {
                "day": [
                    {
                        "bed": 1,
                        "storms": 1,
                        "alarms_raised": 5,
                        "alarms_acked": 5,
                        "alarms_pending": 0,
                        "mean_time_to_ack_s": 30.0,
                        "max_time_to_ack_s": 30.0,
                    }
                ],
            },
        )
        self.assertEqual(
            [(e["event"], e["t"]) for e in one_day["events"]],
            [
                ("alarm_storm_started", 17.0),
                ("alarm_storm_ended", 77.0),
                ("alarm_storm_acknowledged", 77.0),
                ("alarm_storm_started", 3574.0),
                ("alarm_storm_acknowledged", 3634.0),
            ],
        )
        self.assertEqual(len(zero_night["storms"]), 0)
        self.assertEqual(zero_night["bed_ack_totals"], [])
        self.assertEqual(
            zero_night["bed_ack_totals_by_shift"],
            {"night": []},
        )
        self.assertEqual(zero_night["slowest_bed_alerts"], [])
        self.assertEqual(zero_night["slowest_bed_alert_history"], {})
        self.assertFalse(zero_night["storm_active"])
        self.assertEqual(zero_night["alarms_in_window"], 0)
        self.assertEqual(
            [(e["event"], e["t"]) for e in zero_night["events"]],
            [
                ("alarm_storm_ended", 3634.0),
                ("alarm_storm_acknowledged", 3634.0),
            ],
        )
        self.assertEqual(len(zero_day["storms"]), 2)
        self.assertEqual(
            [
                (b["bed"], b["time_to_ack_s"], b["ack_shift"])
                for s in zero_day["storms"]
                for b in s["bed_acks"]
            ],
            [(0, 26.0, "day"), (0, 21.0, "day")],
        )
        self.assertEqual(
            zero_day["bed_ack_totals"][0][
                "mean_time_to_ack_s"
            ],
            23.5,
        )
        self.assertEqual(
            zero_day["bed_ack_totals_by_shift"],
            {
                "day": [
                    {
                        "bed": 0,
                        "storms": 2,
                        "alarms_raised": 10,
                        "alarms_acked": 10,
                        "alarms_pending": 0,
                        "mean_time_to_ack_s": 23.5,
                        "max_time_to_ack_s": 26.0,
                    }
                ],
            },
        )
        with self.assertRaises(ValueError):
            ward.alarm_storm_summary(99, shift="night")
        with self.assertRaises(ValueError):
            ward.alarm_storm_summary(1, shift="week")

    def test_alarm_storm_summary_filtered_by_shift_alerts(self):
        # The same two storms across the shift change, with a
        # 30.0 s slowest-bed threshold: beds 1 and 2 cross it
        # on nights only, at 3605 s, when the second storm's
        # acks land — their day mean is exactly 30.0 s, not
        # above it. Filtered to nights, the summary carries
        # both beds' alerts, alert history, and episode
        # counts; filtered to days, none of them.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-by-shift.json",
            )
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(3800):
            ward.tick()
        full = ward.alarm_storm_summary()
        day = ward.alarm_storm_summary(shift="day")
        night = ward.alarm_storm_summary(shift="night")
        self.assertEqual(
            night["slowest_bed_alerts"],
            [
                {
                    "bed": 1,
                    "mean_time_to_ack_s": 31.0,
                    "max_time_to_ack_s": 31.0,
                    "threshold_s": 30.0,
                    "storms": 1,
                    "cleared_storms": 1,
                },
                {
                    "bed": 2,
                    "mean_time_to_ack_s": 31.0,
                    "max_time_to_ack_s": 31.0,
                    "threshold_s": 30.0,
                    "storms": 1,
                    "cleared_storms": 1,
                },
            ],
        )
        # The same beds, means, and longest times the
        # whole-ward summary lists under nights.
        self.assertEqual(
            [
                (
                    a["bed"],
                    a["mean_time_to_ack_s"],
                    a["max_time_to_ack_s"],
                )
                for a in night["slowest_bed_alerts"]
            ],
            [
                (
                    a["bed"],
                    a["mean_time_to_ack_s"],
                    a["max_time_to_ack_s"],
                )
                for a in full["slowest_bed_alerts_by_shift"][
                    "night"
                ]
            ],
        )
        self.assertEqual(day["slowest_bed_alerts"], [])
        self.assertEqual(
            night["slowest_bed_alerts_by_shift"],
            {
                "night": full["slowest_bed_alerts_by_shift"][
                    "night"
                ]
            },
        )
        self.assertEqual(
            day["slowest_bed_alerts_by_shift"],
            {"day": []},
        )
        self.assertEqual(
            night["slowest_bed_alert_episode_count"],
            full["slowest_bed_alert_episode_count"],
        )
        self.assertEqual(
            day["slowest_bed_alert_episode_count"], 0
        )
        self.assertEqual(
            night["slowest_bed_alert_history"],
            full["slowest_bed_alert_history"],
        )
        self.assertEqual(day["slowest_bed_alert_history"], {})
        self.assertEqual(
            night["slowest_bed_alert_history_by_shift"],
            {
                "night": full[
                    "slowest_bed_alert_history_by_shift"
                ]["night"]
            },
        )
        self.assertEqual(
            day["slowest_bed_alert_history_by_shift"],
            {"day": []},
        )
        self.assertEqual(
            night["slowest_bed_alert_episode_count_by_shift"],
            {"night": 2},
        )
        self.assertEqual(
            day["slowest_bed_alert_episode_count_by_shift"],
            {"day": 0},
        )
        self.assertEqual(night["event_count"], 6)
        self.assertTrue(
            all(e["t"] >= 3605.0 for e in night["events"])
        )
        self.assertNotIn(
            "alarm_storm_slowest_bed",
            [e["event"] for e in day["events"]],
        )
        self.assertLess(
            day["event_count"], full["event_count"]
        )

    def test_alarm_storm_summary_filtered_by_bed_and_shift_alerts(self):
        # The same two storms across the shift change, with a
        # 30.0 s slowest-bed threshold: beds 1 and 2 cross it
        # on nights only, at 3605 s, when the second storm's
        # acks land — their day mean is exactly 30.0 s, not
        # above it. Filtered to bed 1 on nights, the summary
        # carries bed 1's night alert, its history, and its
        # episode counts; filtered to bed 1 on days, or to
        # bed 0 on nights, none of them.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-by-shift.json",
            )
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(3800):
            ward.tick()
        full = ward.alarm_storm_summary()
        one_night = ward.alarm_storm_summary(1, shift="night")
        one_day = ward.alarm_storm_summary(1, shift="day")
        zero_night = ward.alarm_storm_summary(0, shift="night")
        self.assertEqual(
            one_night["slowest_bed_alerts"],
            [
                {
                    "bed": 1,
                    "mean_time_to_ack_s": 31.0,
                    "max_time_to_ack_s": 31.0,
                    "threshold_s": 30.0,
                    "storms": 1,
                    "cleared_storms": 1,
                },
            ],
        )
        self.assertEqual(
            one_night["slowest_bed_alerts_by_shift"],
            {
                "night": [
                    {
                        "bed": 1,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                        "threshold_s": 30.0,
                        "storms": 1,
                    },
                ],
            },
        )
        self.assertEqual(
            one_night["slowest_bed_alert_episode_count"], 1
        )
        self.assertEqual(
            one_night[
                "slowest_bed_alert_episode_count_by_shift"
            ],
            {"night": 1},
        )
        self.assertEqual(
            one_night["slowest_bed_alert_history"],
            {"1": full["slowest_bed_alert_history"]["1"]},
        )
        self.assertEqual(
            one_night["slowest_bed_alert_history_by_shift"],
            {
                "night": [
                    e
                    for e in full[
                        "slowest_bed_alert_history_by_shift"
                    ]["night"]
                    if e["bed"] == 1
                ],
            },
        )
        self.assertEqual(
            [(e["event"], e["t"]) for e in one_night["events"]],
            [
                ("alarm_storm_slowest_bed", 3605.0),
                (
                    "alarm_storm_slowest_bed_by_shift",
                    3605.0,
                ),
                ("alarm_storm_ended", 3634.0),
                ("alarm_storm_acknowledged", 3634.0),
            ],
        )
        self.assertEqual(one_day["slowest_bed_alerts"], [])
        self.assertEqual(
            one_day["slowest_bed_alerts_by_shift"],
            {"day": []},
        )
        self.assertEqual(
            one_day["slowest_bed_alert_episode_count"], 0
        )
        self.assertEqual(
            one_day[
                "slowest_bed_alert_episode_count_by_shift"
            ],
            {"day": 0},
        )
        self.assertEqual(one_day["slowest_bed_alert_history"], {})
        self.assertEqual(
            one_day["slowest_bed_alert_history_by_shift"],
            {"day": []},
        )
        self.assertEqual(zero_night["slowest_bed_alerts"], [])
        self.assertEqual(
            zero_night["slowest_bed_alert_episode_count"], 0
        )
        self.assertEqual(zero_night["slowest_bed_alert_history"], {})

    def test_alarm_storm_summary_filtered_by_shift_no_other_shift(self):
        # The history-by-shift scenario has slowest-bed
        # episodes, alerts, and acks on both shifts — four
        # episodes on days, three on nights — so a filtered
        # summary that leaked the other shift would show it
        # here. Filtered to one shift, every by-shift map
        # carries only that shift, with the same values the
        # whole-ward summary carries under it; the
        # unfiltered summary still carries both. The same
        # holds for one bed on one shift.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-history-by-shift.json",
            )
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(3800):
            ward.tick()
        full = ward.alarm_storm_summary()
        self.assertEqual(
            full["slowest_bed_alert_episode_count_by_shift"],
            {"day": 4, "night": 3},
        )
        by_shift_keys = [
            "acknowledgement",
            "bed_ack_totals_by_shift",
            "slowest_bed_alerts_by_shift",
            "slowest_bed_alert_episode_count_by_shift",
            "slowest_bed_alert_history_by_shift",
            "slowest_bed_alert_threshold_s_by_shift",
        ]
        for shift in ("day", "night"):
            summary = ward.alarm_storm_summary(shift=shift)
            self.assertEqual(summary["shift"], shift)
            self.assertEqual(
                set(summary["acknowledgement"]["by_shift"]),
                {shift},
            )
            self.assertEqual(
                summary["acknowledgement"]["by_shift"],
                {
                    shift: full["acknowledgement"][
                        "by_shift"
                    ][shift]
                },
            )
            for key in by_shift_keys[1:]:
                self.assertEqual(set(summary[key]), {shift})
                self.assertEqual(
                    summary[key],
                    {shift: full[key][shift]},
                )
            # The per-bed-per-shift thresholds narrow to
            # the named shift inside every bed's entry.
            self.assertEqual(
                {
                    bed: set(thresholds)
                    for bed, thresholds in summary[
                        "slowest_bed_alert_threshold_s_by_bed_and_shift"
                    ].items()
                },
                {
                    bed: {shift}
                    for bed in full[
                        "slowest_bed_alert_threshold_s_by_bed_and_shift"
                    ]
                },
            )
            self.assertEqual(
                summary[
                    "slowest_bed_alert_threshold_s_by_bed_and_shift"
                ],
                {
                    bed: {shift: thresholds[shift]}
                    for bed, thresholds in full[
                        "slowest_bed_alert_threshold_s_by_bed_and_shift"
                    ].items()
                },
            )
            one = ward.alarm_storm_summary(1, shift=shift)
            self.assertEqual(one["bed"], 1)
            self.assertEqual(one["shift"], shift)
            for key in by_shift_keys[1:]:
                self.assertEqual(set(one[key]), {shift})
            self.assertEqual(
                set(one["acknowledgement"]["by_shift"]),
                {shift},
            )
            self.assertEqual(
                one["slowest_bed_alert_episode_count_by_shift"],
                {
                    shift: len(
                        [
                            e
                            for e in full[
                                "slowest_bed_alert_history_by_shift"
                            ][shift]
                            if e["bed"] == 1
                        ]
                    )
                },
            )

    def test_alarm_storm_endpoint_bed_filter(self):
        ward = self._storm_ward()
        server, port = serve_in_thread(ward)
        try:
            for _ in range(12):
                ward.tick()  # t=12: the storm starts
            status, body = get(port, "/alarm-storm?bed=0")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["bed"], 0)
            self.assertTrue(data["storm_active"])
            self.assertEqual(
                [s["beds"] for s in data["storms"]], [[0]]
            )
            self.assertEqual(
                [t["bed"] for t in data["bed_ack_totals"]],
                [0],
            )
            # Bed 5 raised in no storm alarm: empty storms,
            # no active storm, no alarms in its window.
            status, body = get(port, "/alarm-storm?bed=5")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["bed"], 5)
            self.assertEqual(data["storms"], [])
            self.assertFalse(data["storm_active"])
            self.assertEqual(data["alarms_in_window"], 0)
            self.assertEqual(data["event_count"], 0)
            status, _ = get(port, "/alarm-storm?bed=99")
            self.assertEqual(status, 404)
            status, _ = get(port, "/alarm-storm?bed=x")
            self.assertEqual(status, 400)
            # 503 while partitioned, filtered or not.
            ward.partitioned = True
            status, _ = get(port, "/alarm-storm?bed=0")
            self.assertEqual(status, 503)
            ward.partitioned = False
            status, body = get(port, "/alarm-storm?bed=0")
            self.assertEqual(status, 200)
        finally:
            server.shutdown()
            server.server_close()

    def test_alarm_storm_endpoint_shift_filter(self):
        ward = self._storm_ward()
        server, port = serve_in_thread(ward)
        try:
            for _ in range(12):
                ward.tick()  # t=12: the storm starts, on days
            status, body = get(port, "/alarm-storm?shift=day")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["shift"], "day")
            self.assertTrue(data["storm_active"])
            self.assertEqual(len(data["storms"]), 1)
            # Nothing has been acked yet on days, so the open
            # storm lists no beds.
            self.assertEqual(data["storms"][0]["beds"], [])
            self.assertEqual(data["storms"][0]["bed_acks"], [])
            self.assertGreater(data["alarms_in_window"], 0)
            # The acknowledgement totals by shift carry
            # only the shift the caller asked about.
            self.assertEqual(
                data["acknowledgement"]["by_shift"],
                {
                    "day": {
                        "storms": 0,
                        "mean_time_to_ack_s": None,
                        "max_time_to_ack_s": None,
                    },
                },
            )
            # No storm alarm has been raised on nights yet:
            # empty storms, no active storm, no alarms in
            # its window, no events.
            status, body = get(port, "/alarm-storm?shift=night")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["shift"], "night")
            self.assertEqual(data["storms"], [])
            self.assertFalse(data["storm_active"])
            self.assertEqual(data["alarms_in_window"], 0)
            self.assertEqual(data["event_count"], 0)
            self.assertEqual(
                data["acknowledgement"]["by_shift"],
                {
                    "night": {
                        "storms": 0,
                        "mean_time_to_ack_s": None,
                        "max_time_to_ack_s": None,
                    },
                },
            )
            status, _ = get(port, "/alarm-storm?shift=week")
            self.assertEqual(status, 400)
            # 503 while partitioned, filtered or not.
            ward.partitioned = True
            status, _ = get(port, "/alarm-storm?shift=day")
            self.assertEqual(status, 503)
            ward.partitioned = False
            status, body = get(port, "/alarm-storm?shift=day")
            self.assertEqual(status, 200)
        finally:
            server.shutdown()
            server.server_close()

    def test_alarm_storm_endpoint_bed_and_shift_filter(self):
        ward = self._storm_ward()
        server, port = serve_in_thread(ward)
        try:
            for _ in range(12):
                ward.tick()  # t=12: the storm starts, on days
            status, body = get(port, "/alarm-storm?bed=0&shift=day")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["bed"], 0)
            self.assertEqual(data["shift"], "day")
            self.assertTrue(data["storm_active"])
            # The storm is still open and bed 0's alarms are
            # still landing, so no bed's alarms have all been
            # acked on days yet: the storm lists no beds, and
            # the per-bed totals are empty too.
            self.assertEqual(
                [s["beds"] for s in data["storms"]], [[]]
            )
            self.assertEqual(data["bed_ack_totals"], [])
            self.assertEqual(
                data["bed_ack_totals_by_shift"],
                {"day": []},
            )
            # Nothing has been raised or acked on nights yet:
            # empty storms, no active storm, no alarms in its
            # window, no events.
            status, body = get(port, "/alarm-storm?bed=0&shift=night")
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["bed"], 0)
            self.assertEqual(data["shift"], "night")
            self.assertEqual(data["storms"], [])
            self.assertFalse(data["storm_active"])
            self.assertEqual(data["alarms_in_window"], 0)
            self.assertEqual(data["event_count"], 0)
            status, _ = get(port, "/alarm-storm?bed=99&shift=night")
            self.assertEqual(status, 404)
            status, _ = get(port, "/alarm-storm?bed=x&shift=night")
            self.assertEqual(status, 400)
            status, _ = get(port, "/alarm-storm?bed=0&shift=week")
            self.assertEqual(status, 400)
            # 503 while partitioned, filtered or not.
            ward.partitioned = True
            status, _ = get(port, "/alarm-storm?bed=0&shift=day")
            self.assertEqual(status, 503)
            ward.partitioned = False
            status, body = get(port, "/alarm-storm?bed=0&shift=day")
            self.assertEqual(status, 200)
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_alarm_storm_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "alarm-storm-hooks.json"
            )
        )
        self.assertTrue(cfg["alarm_storm_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["alarm_storm_hooks"] = (
                validate_alarm_storm_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(100):
                    snap = ward.tick()
            self.assertTrue(ward.alarm_storm_hooks.wait(timeout=5))
            # Three events over the run: the burst crosses 10
            # alarms in 60 s at 12 s, the trailing count
            # falls back below 10 at 73 s, and the storm is
            # recognised as acknowledged in the same tick —
            # its last alarm was acked at 43 s. The deliveries run
            # in separate daemon threads, so their arrival
            # order at the stub is not guaranteed — sort by
            # event time before asserting.
            self.assertEqual(len(received), 3)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("beds"))
                    for p in payloads
                ],
                [
                    ("alarm_storm_started", 12.0, [0, 1, 2]),
                    ("alarm_storm_ended", 73.0, [0, 1, 2]),
                    ("alarm_storm_acknowledged", 73.0, [0, 1, 2]),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["alarm_storm"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.alarm_storm_summary()
            self.assertEqual(summary["event_count"], 3)
            self.assertEqual(
                summary["alarm_storm_hooks"],
                {"configured": True, "invoked": 3, "failed": 0, "retries": 0, "delivered": 3},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["alarm_storm"]["event_count"], 3)
            self.assertFalse(run["alarm_storm"]["storm_active"])
            self.assertTrue(
                run["alarm_storm"]["alarm_storm_hooks"][
                    "configured"
                ]
            )
            self.assertEqual(
                run["alarm_storm"]["alarm_storm_hooks"][
                    "invoked"
                ],
                3,
            )
        finally:
            server.shutdown()
            server.server_close()


    def test_scenario_alarm_storm_ack_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "alarm-storm-ack-hooks.json"
            )
        )
        self.assertTrue(cfg["alarm_storm_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["alarm_storm_hooks"] = (
                validate_alarm_storm_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(200):
                    snap = ward.tick()
            self.assertTrue(ward.alarm_storm_hooks.wait(timeout=5))
            # Three events over the run: the burst crosses 10
            # alarms in 60 s at 12 s and the trailing count
            # falls back below 10 at 73 s — but with one nurse
            # for twelve beds the storm ends with all 15 alarms
            # still pending, so the acknowledged event fires
            # only when the last of them is acked, at 103 s.
            # The deliveries run in separate daemon threads, so
            # their arrival order at the stub is not
            # guaranteed — sort by event time before asserting.
            self.assertEqual(len(received), 3)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"])
                    for p in payloads
                ],
                [
                    ("alarm_storm_started", 12.0),
                    ("alarm_storm_ended", 73.0),
                    ("alarm_storm_acknowledged", 103.0),
                ],
            )
            ack = [
                p for p in payloads
                if p["event"] == "alarm_storm_acknowledged"
            ][0]
            self.assertEqual(ack["started_t"], 12.0)
            self.assertEqual(ack["ack_t"], 103.0)
            self.assertEqual(ack["time_to_ack_s"], 91.0)
            self.assertEqual(ack["ack_shift"], "day")
            self.assertEqual(ack["ack_nurses"], 1)
            # Every event records that its hook was invoked.
            for event in snap["alarm_storm"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.alarm_storm_summary()
            self.assertEqual(summary["event_count"], 3)
            self.assertEqual(
                summary["alarm_storm_hooks"],
                {"configured": True, "invoked": 3, "failed": 0, "retries": 0, "delivered": 3},
            )
            # The run summary carries the event count, the
            # acknowledgement totals, and the per-storm record
            # from the last tick.
            run = summarize(path)
            self.assertEqual(run["alarm_storm"]["event_count"], 3)
            self.assertEqual(
                run["alarm_storm"]["acknowledgement"],
                summary["acknowledgement"],
            )
            self.assertEqual(
                run["alarm_storm"]["storms"], summary["storms"]
            )
            self.assertFalse(run["alarm_storm"]["storm_active"])
        finally:
            server.shutdown()
            server.server_close()

    def test_callback_hook_fires_for_slowest_bed(self):
        # The same burst twice, with a 30.0 s mean-ack
        # threshold: bed 0 averages 26.0 s and stays quiet,
        # beds 1 and 2 average 30.5 s — and the moment the
        # second storm's acks push their mean over the
        # threshold, in the tick the last of them is acked,
        # each fires an alarm_storm_slowest_bed event, while
        # the second storm is still open. The event fires
        # once per bed, not once a tick, even though the mean
        # stays above the threshold for the rest of the run —
        # and each also fires one
        # alarm_storm_slowest_bed_by_shift event naming the
        # day shift, in the same tick.
        seen = []
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed.json",
            )
        )
        cfg["alarm_storm_hooks"] = {"callback": seen.append}
        ward = build_ward(cfg, seed=42)
        for _ in range(220):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("alarm_storm_started", 17.0),
                ("alarm_storm_ended", 77.0),
                ("alarm_storm_acknowledged", 77.0),
                ("alarm_storm_started", 127.0),
                ("alarm_storm_slowest_bed", 158.0),
                ("alarm_storm_slowest_bed", 158.0),
                ("alarm_storm_slowest_bed_by_shift", 158.0),
                ("alarm_storm_slowest_bed_by_shift", 158.0),
                ("alarm_storm_ended", 187.0),
                ("alarm_storm_acknowledged", 187.0),
            ],
        )
        slowest = [
            p for p in seen if p["event"] == "alarm_storm_slowest_bed"
        ]
        self.assertEqual(
            [
                (
                    p["bed"],
                    p["mean_time_to_ack_s"],
                    p["max_time_to_ack_s"],
                    p["threshold_s"],
                    p["storms"],
                    p["cleared_storms"],
                )
                for p in slowest
            ],
            [
                (1, 30.5, 31.0, 30.0, 2, 2),
                (2, 30.5, 31.0, 30.0, 2, 2),
            ],
        )
        # Every event records the invocation, and the hook
        # totals count the two slowest-bed deliveries and the
        # two by-shift deliveries with the rest.
        summary = ward.alarm_storm_summary()
        self.assertEqual(summary["event_count"], 10)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["alarm_storm_hooks"],
            {"configured": True, "invoked": 10, "failed": 0, "retries": 0, "delivered": 10},
        )

    def test_slowest_bed_hook_fires_once_and_rearms(self):
        # Four storms, with a 20.0 s mean-ack threshold. Bed 0
        # clears the first storm in 26.0 s and fires at 43 s;
        # beds 1 and 2 clear it in 30.0 s and fire at 47 s.
        # The second storm is arranged so beds 1 and 2 raise
        # their alarms early and the storm is only detected
        # once beds 0 and 3 burst, long after those alarms
        # were acked — so beds 1 and 2 time it at 0.0 s, their
        # mean falls to 15.0 s, and they drop off the alert
        # list. Two more ordinary storms pull the mean back
        # over the threshold, and beds 1 and 2 fire again at
        # 377 s — one event per crossing, re-armed by
        # recovering, not one event per bed per run.
        seen = []
        ward = Ward(
            beds=12,
            profiles=["stable"] * 12,
            chaos=[
                ChaosEvent(
                    "alarm_storm",
                    at=10,
                    duration=5,
                    beds=[0],
                ),
                ChaosEvent(
                    "alarm_storm",
                    at=15,
                    duration=5,
                    beds=[1, 2],
                ),
                ChaosEvent(
                    "alarm_storm",
                    at=120,
                    duration=2,
                    beds=[1, 2],
                ),
                ChaosEvent(
                    "alarm_storm",
                    at=165,
                    duration=5,
                    beds=[0, 3],
                ),
                ChaosEvent(
                    "alarm_storm",
                    at=230,
                    duration=5,
                    beds=[0],
                ),
                ChaosEvent(
                    "alarm_storm",
                    at=235,
                    duration=5,
                    beds=[1, 2],
                ),
                ChaosEvent(
                    "alarm_storm",
                    at=340,
                    duration=5,
                    beds=[0],
                ),
                ChaosEvent(
                    "alarm_storm",
                    at=345,
                    duration=5,
                    beds=[1, 2],
                ),
            ],
            seed=42,
            alarm_storm={"slowest_bed_alert_threshold_s": 20.0},
            alarm_storm_hooks={"callback": seen.append},
        )
        for _ in range(500):
            ward.tick()
        slowest = [
            p for p in seen if p["event"] == "alarm_storm_slowest_bed"
        ]
        self.assertEqual(
            [
                (
                    p["bed"],
                    p["t"],
                    p["mean_time_to_ack_s"],
                    p["max_time_to_ack_s"],
                    p["storms"],
                    p["cleared_storms"],
                )
                for p in slowest
            ],
            [
                (0, 43.0, 26.0, 26.0, 1, 1),
                (1, 47.0, 30.0, 30.0, 1, 1),
                (2, 47.0, 30.0, 30.0, 1, 1),
                (3, 198.0, 31.0, 31.0, 1, 1),
                (1, 377.0, 22.5, 30.0, 4, 4),
                (2, 377.0, 22.5, 30.0, 4, 4),
            ],
        )
        # Beds 1 and 2 recover between the two crossings: the
        # second storm times them at 0.0 s, so their mean falls
        # to 15.0 s and each fires one cleared event, in the
        # tick the second storm is detected — 167 s — with the
        # same payload shape as the alert, the mean now below
        # the threshold. Bed 0 never recovers: its mean stays
        # above 20.0 s for the whole run, so it fires no
        # cleared event.
        cleared = [
            p
            for p in seen
            if p["event"] == "alarm_storm_slowest_bed_cleared"
        ]
        self.assertEqual(
            [
                (
                    p["bed"],
                    p["t"],
                    p["mean_time_to_ack_s"],
                    p["max_time_to_ack_s"],
                    p["threshold_s"],
                    p["storms"],
                    p["cleared_storms"],
                )
                for p in cleared
            ],
            [
                (1, 167.0, 15.0, 30.0, 20.0, 2, 2),
                (2, 167.0, 15.0, 30.0, 20.0, 2, 2),
            ],
        )
        # The same crossings, per shift: each bed also fires
        # one alarm_storm_slowest_bed_by_shift event naming
        # the day shift — but no by-shift cleared event,
        # because the second storm times beds 1 and 2 at
        # 0.0 s with no shift to name, so their day mean
        # never falls below the threshold even while their
        # overall mean does, and they never re-fire on days
        # at 377 s for the same reason.
        by_shift = [
            p
            for p in seen
            if p["event"] == "alarm_storm_slowest_bed_by_shift"
        ]
        self.assertEqual(
            [
                (
                    p["bed"],
                    p["t"],
                    p["shift"],
                    p["mean_time_to_ack_s"],
                    p["max_time_to_ack_s"],
                    p["storms"],
                )
                for p in by_shift
            ],
            [
                (0, 43.0, "day", 26.0, 26.0, 1),
                (1, 47.0, "day", 30.0, 30.0, 1),
                (2, 47.0, "day", 30.0, 30.0, 1),
                (3, 198.0, "day", 31.0, 31.0, 1),
            ],
        )
        self.assertEqual(
            [
                p
                for p in seen
                if p["event"]
                == "alarm_storm_slowest_bed_by_shift_cleared"
            ],
            [],
        )
        # Four storms, three events each, plus the six
        # slowest-bed events, the two cleared events, and
        # the four by-shift events.
        summary = ward.alarm_storm_summary()
        self.assertEqual(summary["event_count"], 24)
        self.assertEqual(
            summary["alarm_storm_hooks"],
            {"configured": True, "invoked": 24, "failed": 0, "retries": 0, "delivered": 24},
        )

    def test_scenario_alarm_storm_slowest_bed_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-hooks.json",
            )
        )
        self.assertTrue(cfg["alarm_storm_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["alarm_storm_hooks"] = (
                validate_alarm_storm_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(220):
                    snap = ward.tick()
            self.assertTrue(ward.alarm_storm_hooks.wait(timeout=5))
            # Ten events over the run: two storms, each
            # starting, ending, and being acknowledged — and
            # beds 1 and 2 each firing a slowest-bed event at
            # 158 s, when the second storm's acks push their
            # mean over the 30.0 s threshold, each also
            # firing a slowest-bed by-shift event naming the
            # day shift. The deliveries
            # run in separate daemon threads, so their arrival
            # order at the stub is not guaranteed — sort by
            # event time, then by the order the ward fires
            # them in, then by bed, before asserting.
            self.assertEqual(len(received), 10)
            order = {
                "alarm_storm_started": 0,
                "alarm_storm_slowest_bed": 1,
                "alarm_storm_slowest_bed_by_shift": 2,
                "alarm_storm_ended": 3,
                "alarm_storm_acknowledged": 4,
            }
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: (
                    p["t"],
                    order[p["event"]],
                    p.get("bed", -1),
                ),
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("alarm_storm_started", 17.0, None),
                    ("alarm_storm_ended", 77.0, None),
                    ("alarm_storm_acknowledged", 77.0, None),
                    ("alarm_storm_started", 127.0, None),
                    ("alarm_storm_slowest_bed", 158.0, 1),
                    ("alarm_storm_slowest_bed", 158.0, 2),
                    (
                        "alarm_storm_slowest_bed_by_shift",
                        158.0,
                        1,
                    ),
                    (
                        "alarm_storm_slowest_bed_by_shift",
                        158.0,
                        2,
                    ),
                    ("alarm_storm_ended", 187.0, None),
                    ("alarm_storm_acknowledged", 187.0, None),
                ],
            )
            slowest = [
                p
                for p in payloads
                if p["event"] == "alarm_storm_slowest_bed"
            ]
            for p in slowest:
                self.assertEqual(p["mean_time_to_ack_s"], 30.5)
                self.assertEqual(p["max_time_to_ack_s"], 31.0)
                self.assertEqual(p["threshold_s"], 30.0)
                self.assertEqual(p["storms"], 2)
                self.assertEqual(p["cleared_storms"], 2)
            by_shift = [
                p
                for p in payloads
                if p["event"]
                == "alarm_storm_slowest_bed_by_shift"
            ]
            for p in by_shift:
                self.assertEqual(p["shift"], "day")
                self.assertEqual(p["mean_time_to_ack_s"], 30.5)
                self.assertEqual(p["max_time_to_ack_s"], 31.0)
                self.assertEqual(p["threshold_s"], 30.0)
                self.assertEqual(p["storms"], 2)
            # Every event records that its hook was invoked.
            for event in snap["alarm_storm"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.alarm_storm_summary()
            self.assertEqual(summary["event_count"], 10)
            self.assertEqual(
                summary["alarm_storm_hooks"],
                {"configured": True, "invoked": 10, "failed": 0, "retries": 0, "delivered": 10},
            )
            # The run summary carries the event count, the
            # hook totals, and the slowest-bed alerts from
            # the last tick — but only as of that tick: the
            # snapshot in the file was recorded before the
            # last delivery settled, so delivered is read
            # from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["alarm_storm"]["event_count"], 10)
            self.assertEqual(
                run["alarm_storm"]["alarm_storm_hooks"][
                    "invoked"
                ],
                10,
            )
            self.assertEqual(
                run["alarm_storm"]["slowest_bed_alerts"],
                summary["slowest_bed_alerts"],
            )
            self.assertFalse(run["alarm_storm"]["storm_active"])
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_alarm_storm_slowest_bed_cleared_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-cleared-hooks.json",
            )
        )
        self.assertTrue(cfg["alarm_storm_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["alarm_storm_hooks"] = (
                validate_alarm_storm_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(500):
                    snap = ward.tick()
            self.assertTrue(ward.alarm_storm_hooks.wait(timeout=5))
            # Twenty-four events over the run: four storms, each
            # starting, ending, and being acknowledged — beds
            # 0, 1, and 2 each firing a slowest-bed event when
            # the first storm's acks push their mean over the
            # 20.0 s threshold, beds 1 and 2 each firing a
            # cleared event at 167 s, when the second storm's
            # 0.0 s times pull their mean back to 15.0 s, bed
            # 3 firing its slowest-bed event at 198 s, and
            # beds 1 and 2 firing again at 377 s, when the
            # third and fourth storms pull their mean back
            # over the threshold — and each crossing also
            # firing a slowest-bed by-shift event naming the
            # day shift, four in total. No by-shift cleared
            # event fires at 167 s: the second storm times
            # beds 1 and 2 at 0.0 s with no shift to name,
            # so their day mean never falls, and no by-shift
            # event fires again at 377 s for the same reason.
            # The deliveries run in
            # separate daemon threads, so their arrival order
            # at the stub is not guaranteed — sort by event
            # time, then by the order the ward fires them in,
            # then by bed, before asserting.
            self.assertEqual(len(received), 24)
            order = {
                "alarm_storm_started": 0,
                "alarm_storm_slowest_bed": 1,
                "alarm_storm_slowest_bed_by_shift": 2,
                "alarm_storm_slowest_bed_cleared": 3,
                "alarm_storm_ended": 4,
                "alarm_storm_acknowledged": 5,
            }
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: (
                    p["t"],
                    order[p["event"]],
                    p.get("bed", -1),
                ),
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("alarm_storm_started", 17.0, None),
                    ("alarm_storm_slowest_bed", 43.0, 0),
                    (
                        "alarm_storm_slowest_bed_by_shift",
                        43.0,
                        0,
                    ),
                    ("alarm_storm_slowest_bed", 47.0, 1),
                    ("alarm_storm_slowest_bed", 47.0, 2),
                    (
                        "alarm_storm_slowest_bed_by_shift",
                        47.0,
                        1,
                    ),
                    (
                        "alarm_storm_slowest_bed_by_shift",
                        47.0,
                        2,
                    ),
                    ("alarm_storm_ended", 77.0, None),
                    ("alarm_storm_acknowledged", 77.0, None),
                    ("alarm_storm_started", 167.0, None),
                    (
                        "alarm_storm_slowest_bed_cleared",
                        167.0,
                        1,
                    ),
                    (
                        "alarm_storm_slowest_bed_cleared",
                        167.0,
                        2,
                    ),
                    ("alarm_storm_slowest_bed", 198.0, 3),
                    (
                        "alarm_storm_slowest_bed_by_shift",
                        198.0,
                        3,
                    ),
                    ("alarm_storm_ended", 227.0, None),
                    ("alarm_storm_acknowledged", 227.0, None),
                    ("alarm_storm_started", 237.0, None),
                    ("alarm_storm_ended", 297.0, None),
                    ("alarm_storm_acknowledged", 297.0, None),
                    ("alarm_storm_started", 347.0, None),
                    ("alarm_storm_slowest_bed", 377.0, 1),
                    ("alarm_storm_slowest_bed", 377.0, 2),
                    ("alarm_storm_ended", 407.0, None),
                    ("alarm_storm_acknowledged", 407.0, None),
                ],
            )
            cleared = [
                p
                for p in payloads
                if p["event"] == "alarm_storm_slowest_bed_cleared"
            ]
            for p in cleared:
                self.assertEqual(p["mean_time_to_ack_s"], 15.0)
                self.assertEqual(p["max_time_to_ack_s"], 30.0)
                self.assertEqual(p["threshold_s"], 20.0)
                self.assertEqual(p["storms"], 2)
                self.assertEqual(p["cleared_storms"], 2)
            # Every event records that its hook was invoked.
            for event in snap["alarm_storm"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.alarm_storm_summary()
            self.assertEqual(summary["event_count"], 24)
            self.assertEqual(
                summary["alarm_storm_hooks"],
                {"configured": True, "invoked": 24, "failed": 0, "retries": 0, "delivered": 24},
            )
            # The run summary carries the event count, the
            # hook totals, and the slowest-bed alerts from
            # the last tick — but only as of that tick: the
            # snapshot in the file was recorded before the
            # last delivery settled, so delivered is read
            # from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["alarm_storm"]["event_count"], 24)
            self.assertEqual(
                run["alarm_storm"]["alarm_storm_hooks"][
                    "invoked"
                ],
                24,
            )
            self.assertEqual(
                run["alarm_storm"]["slowest_bed_alerts"],
                summary["slowest_bed_alerts"],
            )
            self.assertFalse(run["alarm_storm"]["storm_active"])
        finally:
            server.shutdown()
            server.server_close()

    def test_callback_hook_fires_for_slowest_bed_by_shift(self):
        # The same two-storm pattern twice — once on days,
        # once on nights, on a ward whose clock starts at
        # 18:00 with a 20.0 s mean-ack threshold: on days
        # beds 0, 1, and 2 cross at 43 s and 47 s, bed 1
        # recovers at 116 s when the second storm times it
        # at 4.0 s and pulls its day mean to 17.0 s, and
        # bed 3 crosses at 142 s; on nights beds 0, 2, and
        # 1 cross at 4632 s, 4637 s, and 4638 s, bed 1
        # recovers at 4711 s when the second night storm
        # times it at 3.0 s and pulls its night mean to
        # 17.0 s, and bed 3 crosses at 4738 s. Each
        # crossing fires an
        # alarm_storm_slowest_bed_by_shift event naming
        # the shift, each recovery an
        # alarm_storm_slowest_bed_by_shift_cleared event,
        # in the tick it happens, alongside the ward-wide
        # slowest-bed events — and a bed that is already
        # slow ward-wide, like bed 0 on nights, fires
        # only the by-shift event, because the ward-wide
        # alert is already open.
        seen = []
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-by-shift-hooks.json",
            )
        )
        cfg["alarm_storm_hooks"] = {"callback": seen.append}
        ward = build_ward(cfg, seed=42)
        for _ in range(4800):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("alarm_storm_started", 17.0),
                ("alarm_storm_slowest_bed", 43.0),
                ("alarm_storm_slowest_bed_by_shift", 43.0),
                ("alarm_storm_slowest_bed", 47.0),
                ("alarm_storm_slowest_bed", 47.0),
                ("alarm_storm_slowest_bed_by_shift", 47.0),
                ("alarm_storm_slowest_bed_by_shift", 47.0),
                ("alarm_storm_ended", 77.0),
                ("alarm_storm_acknowledged", 77.0),
                ("alarm_storm_started", 112.0),
                ("alarm_storm_slowest_bed_cleared", 116.0),
                (
                    "alarm_storm_slowest_bed_by_shift_cleared",
                    116.0,
                ),
                ("alarm_storm_slowest_bed", 142.0),
                ("alarm_storm_slowest_bed_by_shift", 142.0),
                ("alarm_storm_ended", 172.0),
                ("alarm_storm_acknowledged", 172.0),
                ("alarm_storm_started", 4607.0),
                ("alarm_storm_slowest_bed_by_shift", 4632.0),
                ("alarm_storm_slowest_bed_by_shift", 4637.0),
                ("alarm_storm_slowest_bed", 4638.0),
                ("alarm_storm_slowest_bed_by_shift", 4638.0),
                ("alarm_storm_ended", 4667.0),
                ("alarm_storm_acknowledged", 4667.0),
                ("alarm_storm_started", 4708.0),
                ("alarm_storm_slowest_bed_cleared", 4711.0),
                (
                    "alarm_storm_slowest_bed_by_shift_cleared",
                    4711.0,
                ),
                ("alarm_storm_slowest_bed_by_shift", 4738.0),
                ("alarm_storm_ended", 4767.0),
                ("alarm_storm_acknowledged", 4767.0),
            ],
        )
        by_shift = [
            (
                p["t"],
                p["shift"],
                p["bed"],
                p["mean_time_to_ack_s"],
                p["max_time_to_ack_s"],
                p["threshold_s"],
                p["storms"],
            )
            for p in seen
            if p["event"] == "alarm_storm_slowest_bed_by_shift"
        ]
        self.assertEqual(
            by_shift,
            [
                (43.0, "day", 0, 26.0, 26.0, 20.0, 1),
                (47.0, "day", 1, 30.0, 30.0, 20.0, 1),
                (47.0, "day", 2, 30.0, 30.0, 20.0, 1),
                (142.0, "day", 3, 30.0, 30.0, 20.0, 1),
                (4632.0, "night", 0, 25.0, 25.0, 20.0, 1),
                (4637.0, "night", 2, 30.0, 30.0, 20.0, 1),
                (4638.0, "night", 1, 31.0, 31.0, 20.0, 1),
                (4738.0, "night", 3, 30.0, 30.0, 20.0, 1),
            ],
        )
        cleared_by_shift = [
            (
                p["t"],
                p["shift"],
                p["bed"],
                p["mean_time_to_ack_s"],
                p["max_time_to_ack_s"],
                p["threshold_s"],
                p["storms"],
            )
            for p in seen
            if p["event"]
            == "alarm_storm_slowest_bed_by_shift_cleared"
        ]
        self.assertEqual(
            cleared_by_shift,
            [
                (116.0, "day", 1, 17.0, 30.0, 20.0, 2),
                (4711.0, "night", 1, 17.0, 31.0, 20.0, 2),
            ],
        )
        # Every event records the invocation, and the hook
        # totals count the ten by-shift deliveries with the
        # rest.
        summary = ward.alarm_storm_summary()
        self.assertEqual(summary["event_count"], 29)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["alarm_storm_hooks"],
            {"configured": True, "invoked": 29, "failed": 0, "retries": 0, "delivered": 29},
        )

    def test_scenario_alarm_storm_slowest_bed_by_shift_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-by-shift-hooks.json",
            )
        )
        self.assertTrue(cfg["alarm_storm_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["alarm_storm_hooks"] = (
                validate_alarm_storm_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(4800):
                    snap = ward.tick()
            self.assertTrue(ward.alarm_storm_hooks.wait(timeout=5))
            # Twenty-nine events over the run: four storms,
            # each starting, ending, and being acknowledged —
            # beds 0, 1, and 2 each firing a slowest-bed
            # event when the first storm's acks push their
            # mean over the 20.0 s threshold, each also
            # firing a slowest-bed by-shift event naming
            # the day shift, bed 1 firing both cleared
            # events at 116 s, when the second storm's
            # 4.0 s time pulls its day mean back to 17.0 s,
            # bed 3 firing both events at 142 s, and the
            # same pattern again on nights — beds 0, 2,
            # and 1 firing by-shift events at 4632 s,
            # 4637 s, and 4638 s (bed 0 fires only the
            # by-shift one, its ward-wide alert already
            # open since days), bed 1 firing both cleared
            # events at 4711 s, when the second night
            # storm's 3.0 s time pulls its night mean back
            # to 17.0 s, and bed 3 firing its by-shift
            # event at 4738 s. The deliveries run in
            # separate daemon threads, so their arrival order
            # at the stub is not guaranteed — sort by event
            # time, then by the order the ward fires them in,
            # then by bed, before asserting.
            self.assertEqual(len(received), 29)
            order = {
                "alarm_storm_started": 0,
                "alarm_storm_slowest_bed": 1,
                "alarm_storm_slowest_bed_by_shift": 2,
                "alarm_storm_slowest_bed_cleared": 3,
                "alarm_storm_slowest_bed_by_shift_cleared": 4,
                "alarm_storm_ended": 5,
                "alarm_storm_acknowledged": 6,
            }
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: (
                    p["t"],
                    order[p["event"]],
                    p.get("bed", -1),
                ),
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("alarm_storm_started", 17.0, None),
                    ("alarm_storm_slowest_bed", 43.0, 0),
                    (
                        "alarm_storm_slowest_bed_by_shift",
                        43.0,
                        0,
                    ),
                    ("alarm_storm_slowest_bed", 47.0, 1),
                    ("alarm_storm_slowest_bed", 47.0, 2),
                    (
                        "alarm_storm_slowest_bed_by_shift",
                        47.0,
                        1,
                    ),
                    (
                        "alarm_storm_slowest_bed_by_shift",
                        47.0,
                        2,
                    ),
                    ("alarm_storm_ended", 77.0, None),
                    ("alarm_storm_acknowledged", 77.0, None),
                    ("alarm_storm_started", 112.0, None),
                    (
                        "alarm_storm_slowest_bed_cleared",
                        116.0,
                        1,
                    ),
                    (
                        "alarm_storm_slowest_bed_by_shift_cleared",
                        116.0,
                        1,
                    ),
                    ("alarm_storm_slowest_bed", 142.0, 3),
                    (
                        "alarm_storm_slowest_bed_by_shift",
                        142.0,
                        3,
                    ),
                    ("alarm_storm_ended", 172.0, None),
                    ("alarm_storm_acknowledged", 172.0, None),
                    ("alarm_storm_started", 4607.0, None),
                    (
                        "alarm_storm_slowest_bed_by_shift",
                        4632.0,
                        0,
                    ),
                    (
                        "alarm_storm_slowest_bed_by_shift",
                        4637.0,
                        2,
                    ),
                    ("alarm_storm_slowest_bed", 4638.0, 1),
                    (
                        "alarm_storm_slowest_bed_by_shift",
                        4638.0,
                        1,
                    ),
                    ("alarm_storm_ended", 4667.0, None),
                    ("alarm_storm_acknowledged", 4667.0, None),
                    ("alarm_storm_started", 4708.0, None),
                    (
                        "alarm_storm_slowest_bed_cleared",
                        4711.0,
                        1,
                    ),
                    (
                        "alarm_storm_slowest_bed_by_shift_cleared",
                        4711.0,
                        1,
                    ),
                    (
                        "alarm_storm_slowest_bed_by_shift",
                        4738.0,
                        3,
                    ),
                    ("alarm_storm_ended", 4767.0, None),
                    ("alarm_storm_acknowledged", 4767.0, None),
                ],
            )
            # Every by-shift event names its shift, with
            # the same figures the per-shift alert lists.
            by_shift = [
                p
                for p in payloads
                if p["event"]
                == "alarm_storm_slowest_bed_by_shift"
            ]
            for p in by_shift:
                self.assertIn(p["shift"], ("day", "night"))
                self.assertEqual(p["threshold_s"], 20.0)
            cleared_by_shift = [
                p
                for p in payloads
                if p["event"]
                == "alarm_storm_slowest_bed_by_shift_cleared"
            ]
            self.assertEqual(
                [
                    (
                        p["t"],
                        p["shift"],
                        p["bed"],
                        p["mean_time_to_ack_s"],
                        p["max_time_to_ack_s"],
                        p["storms"],
                    )
                    for p in cleared_by_shift
                ],
                [
                    (116.0, "day", 1, 17.0, 30.0, 2),
                    (4711.0, "night", 1, 17.0, 31.0, 2),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["alarm_storm"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.alarm_storm_summary()
            self.assertEqual(summary["event_count"], 29)
            self.assertEqual(
                summary["alarm_storm_hooks"],
                {"configured": True, "invoked": 29, "failed": 0, "retries": 0, "delivered": 29},
            )
            # The per-shift history is in the alarm-storm
            # summary, in every tick snapshot, and in the
            # run summary — bed 1's episodes close on both
            # shifts, the rest stay open.
            expected_history = {
                "day": [
                    {
                        "bed": 0,
                        "raised_t": 43.0,
                        "threshold_s": 20.0,
                        "mean_time_to_ack_s": 26.0,
                        "max_time_to_ack_s": 26.0,
                        "storms": 1,
                        "cleared_t": None,
                        "mean_time_to_ack_at_clear_s": None,
                        "max_time_to_ack_at_clear_s": None,
                        "storms_at_clear": None,
                    },
                    {
                        "bed": 1,
                        "raised_t": 47.0,
                        "threshold_s": 20.0,
                        "mean_time_to_ack_s": 30.0,
                        "max_time_to_ack_s": 30.0,
                        "storms": 1,
                        "cleared_t": 116.0,
                        "mean_time_to_ack_at_clear_s": 17.0,
                        "max_time_to_ack_at_clear_s": 30.0,
                        "storms_at_clear": 2,
                    },
                    {
                        "bed": 2,
                        "raised_t": 47.0,
                        "threshold_s": 20.0,
                        "mean_time_to_ack_s": 30.0,
                        "max_time_to_ack_s": 30.0,
                        "storms": 1,
                        "cleared_t": None,
                        "mean_time_to_ack_at_clear_s": None,
                        "max_time_to_ack_at_clear_s": None,
                        "storms_at_clear": None,
                    },
                    {
                        "bed": 3,
                        "raised_t": 142.0,
                        "threshold_s": 20.0,
                        "mean_time_to_ack_s": 30.0,
                        "max_time_to_ack_s": 30.0,
                        "storms": 1,
                        "cleared_t": None,
                        "mean_time_to_ack_at_clear_s": None,
                        "max_time_to_ack_at_clear_s": None,
                        "storms_at_clear": None,
                    },
                ],
                "night": [
                    {
                        "bed": 0,
                        "raised_t": 4632.0,
                        "threshold_s": 20.0,
                        "mean_time_to_ack_s": 25.0,
                        "max_time_to_ack_s": 25.0,
                        "storms": 1,
                        "cleared_t": None,
                        "mean_time_to_ack_at_clear_s": None,
                        "max_time_to_ack_at_clear_s": None,
                        "storms_at_clear": None,
                    },
                    {
                        "bed": 2,
                        "raised_t": 4637.0,
                        "threshold_s": 20.0,
                        "mean_time_to_ack_s": 30.0,
                        "max_time_to_ack_s": 30.0,
                        "storms": 1,
                        "cleared_t": None,
                        "mean_time_to_ack_at_clear_s": None,
                        "max_time_to_ack_at_clear_s": None,
                        "storms_at_clear": None,
                    },
                    {
                        "bed": 1,
                        "raised_t": 4638.0,
                        "threshold_s": 20.0,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                        "storms": 1,
                        "cleared_t": 4711.0,
                        "mean_time_to_ack_at_clear_s": 17.0,
                        "max_time_to_ack_at_clear_s": 31.0,
                        "storms_at_clear": 2,
                    },
                    {
                        "bed": 3,
                        "raised_t": 4738.0,
                        "threshold_s": 20.0,
                        "mean_time_to_ack_s": 30.0,
                        "max_time_to_ack_s": 30.0,
                        "storms": 1,
                        "cleared_t": None,
                        "mean_time_to_ack_at_clear_s": None,
                        "max_time_to_ack_at_clear_s": None,
                        "storms_at_clear": None,
                    },
                ],
            }
            self.assertEqual(
                summary["slowest_bed_alert_history_by_shift"],
                expected_history,
            )
            self.assertEqual(
                snap["alarm_storm"][
                    "slowest_bed_alert_history_by_shift"
                ],
                expected_history,
            )
            # The run summary carries the event count, the
            # hook totals, and the slowest-bed alerts by
            # shift from the last tick — but only as of that
            # tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered
            # is read from the live summary above, not from
            # here.
            run = summarize(path)
            self.assertEqual(run["alarm_storm"]["event_count"], 29)
            self.assertEqual(
                run["alarm_storm"]["alarm_storm_hooks"][
                    "invoked"
                ],
                29,
            )
            self.assertEqual(
                run["alarm_storm"]["slowest_bed_alerts_by_shift"],
                summary["slowest_bed_alerts_by_shift"],
            )
            self.assertEqual(
                run["alarm_storm"][
                    "slowest_bed_alert_history_by_shift"
                ],
                expected_history,
            )
            self.assertFalse(run["alarm_storm"]["storm_active"])
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_alarm_storm_slowest_bed_history(self):
        # The same four storms as the cleared-hooks scenario,
        # with a 20.0 s mean-ack threshold and no hooks: six
        # slowest-bed episodes this run. Bed 0 crosses once
        # at 43 s, at a 26.0 s mean, and never recovers; beds
        # 1 and 2 cross at 47 s at 30.0 s, recover at 167 s
        # when the second storm times them at 0.0 s and their
        # mean falls to 15.0 s, then cross again at 377 s at
        # a 22.5 s mean; bed 3 crosses once at 198 s at
        # 31.0 s. The history is grouped per bed, in the
        # alarm-storm summary, in every tick snapshot, and
        # in the run summary — a bed that never crossed has
        # no entry.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-history.json",
            )
        )
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        ward = build_ward(cfg, seed=42)
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(500):
                snap = ward.tick()
        expected = {
            "0": [
                {
                    "raised_t": 43.0,
                    "threshold_s": 20.0,
                    "mean_time_to_ack_s": 26.0,
                    "max_time_to_ack_s": 26.0,
                    "storms": 1,
                    "cleared_storms": 1,
                    "cleared_t": None,
                    "mean_time_to_ack_at_clear_s": None,
                    "max_time_to_ack_at_clear_s": None,
                    "storms_at_clear": None,
                    "cleared_storms_at_clear": None,
                }
            ],
            "1": [
                {
                    "raised_t": 47.0,
                    "threshold_s": 20.0,
                    "mean_time_to_ack_s": 30.0,
                    "max_time_to_ack_s": 30.0,
                    "storms": 1,
                    "cleared_storms": 1,
                    "cleared_t": 167.0,
                    "mean_time_to_ack_at_clear_s": 15.0,
                    "max_time_to_ack_at_clear_s": 30.0,
                    "storms_at_clear": 2,
                    "cleared_storms_at_clear": 2,
                },
                {
                    "raised_t": 377.0,
                    "threshold_s": 20.0,
                    "mean_time_to_ack_s": 22.5,
                    "max_time_to_ack_s": 30.0,
                    "storms": 4,
                    "cleared_storms": 4,
                    "cleared_t": None,
                    "mean_time_to_ack_at_clear_s": None,
                    "max_time_to_ack_at_clear_s": None,
                    "storms_at_clear": None,
                    "cleared_storms_at_clear": None,
                },
            ],
            "2": [
                {
                    "raised_t": 47.0,
                    "threshold_s": 20.0,
                    "mean_time_to_ack_s": 30.0,
                    "max_time_to_ack_s": 30.0,
                    "storms": 1,
                    "cleared_storms": 1,
                    "cleared_t": 167.0,
                    "mean_time_to_ack_at_clear_s": 15.0,
                    "max_time_to_ack_at_clear_s": 30.0,
                    "storms_at_clear": 2,
                    "cleared_storms_at_clear": 2,
                },
                {
                    "raised_t": 377.0,
                    "threshold_s": 20.0,
                    "mean_time_to_ack_s": 22.5,
                    "max_time_to_ack_s": 30.0,
                    "storms": 4,
                    "cleared_storms": 4,
                    "cleared_t": None,
                    "mean_time_to_ack_at_clear_s": None,
                    "max_time_to_ack_at_clear_s": None,
                    "storms_at_clear": None,
                    "cleared_storms_at_clear": None,
                },
            ],
            "3": [
                {
                    "raised_t": 198.0,
                    "threshold_s": 20.0,
                    "mean_time_to_ack_s": 31.0,
                    "max_time_to_ack_s": 31.0,
                    "storms": 1,
                    "cleared_storms": 1,
                    "cleared_t": None,
                    "mean_time_to_ack_at_clear_s": None,
                    "max_time_to_ack_at_clear_s": None,
                    "storms_at_clear": None,
                    "cleared_storms_at_clear": None,
                }
            ],
        }
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary["slowest_bed_alert_episode_count"], 6
        )
        self.assertEqual(
            summary["slowest_bed_alert_history"], expected
        )
        self.assertEqual(
            snap["alarm_storm"]["slowest_bed_alert_history"],
            expected,
        )
        run = summarize(path)
        self.assertEqual(
            run["alarm_storm"]["slowest_bed_alert_episode_count"],
            6,
        )
        self.assertEqual(
            run["alarm_storm"]["slowest_bed_alert_history"],
            expected,
        )

    def test_scenario_alarm_storm_slowest_bed_history_by_shift(self):
        # The same four storms as the history scenario, on a
        # ward whose clock starts at 18:00 with a 20.0 s
        # mean-ack threshold, the last two bursts straddling
        # the 19:00 change: seven slowest-bed episodes per
        # shift this run — four on days, three on nights.
        # On days bed 0 crosses once at 43 s, at a 26.0 s
        # mean, and never recovers there; beds 1 and 2 cross
        # at 47 s at 30.0 s and stay open on days, because
        # the second storm times them at 0.0 s with no shift
        # to name, so their day mean never falls; bed 3
        # crosses once at 198 s at 31.0 s. On nights beds 1
        # and 2 cross at 3605 s at 31.0 s, when the
        # straddling storm's acks land after the change,
        # and bed 0 crosses at 3730 s at 57.5 s on the
        # fully-night storm. The per-shift history is in the
        # alarm-storm summary, in every tick snapshot, and
        # in the run summary — a shift with no crossing has
        # an empty list.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-history-by-shift.json",
            )
        )
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        ward = build_ward(cfg, seed=42)
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(3800):
                snap = ward.tick()
        expected = {
            "day": [
                {
                    "bed": 0,
                    "raised_t": 43.0,
                    "threshold_s": 20.0,
                    "mean_time_to_ack_s": 26.0,
                    "max_time_to_ack_s": 26.0,
                    "storms": 1,
                    "cleared_t": None,
                    "mean_time_to_ack_at_clear_s": None,
                    "max_time_to_ack_at_clear_s": None,
                    "storms_at_clear": None,
                },
                {
                    "bed": 1,
                    "raised_t": 47.0,
                    "threshold_s": 20.0,
                    "mean_time_to_ack_s": 30.0,
                    "max_time_to_ack_s": 30.0,
                    "storms": 1,
                    "cleared_t": None,
                    "mean_time_to_ack_at_clear_s": None,
                    "max_time_to_ack_at_clear_s": None,
                    "storms_at_clear": None,
                },
                {
                    "bed": 2,
                    "raised_t": 47.0,
                    "threshold_s": 20.0,
                    "mean_time_to_ack_s": 30.0,
                    "max_time_to_ack_s": 30.0,
                    "storms": 1,
                    "cleared_t": None,
                    "mean_time_to_ack_at_clear_s": None,
                    "max_time_to_ack_at_clear_s": None,
                    "storms_at_clear": None,
                },
                {
                    "bed": 3,
                    "raised_t": 198.0,
                    "threshold_s": 20.0,
                    "mean_time_to_ack_s": 31.0,
                    "max_time_to_ack_s": 31.0,
                    "storms": 1,
                    "cleared_t": None,
                    "mean_time_to_ack_at_clear_s": None,
                    "max_time_to_ack_at_clear_s": None,
                    "storms_at_clear": None,
                },
            ],
            "night": [
                {
                    "bed": 1,
                    "raised_t": 3605.0,
                    "threshold_s": 20.0,
                    "mean_time_to_ack_s": 31.0,
                    "max_time_to_ack_s": 31.0,
                    "storms": 1,
                    "cleared_t": None,
                    "mean_time_to_ack_at_clear_s": None,
                    "max_time_to_ack_at_clear_s": None,
                    "storms_at_clear": None,
                },
                {
                    "bed": 2,
                    "raised_t": 3605.0,
                    "threshold_s": 20.0,
                    "mean_time_to_ack_s": 31.0,
                    "max_time_to_ack_s": 31.0,
                    "storms": 1,
                    "cleared_t": None,
                    "mean_time_to_ack_at_clear_s": None,
                    "max_time_to_ack_at_clear_s": None,
                    "storms_at_clear": None,
                },
                {
                    "bed": 0,
                    "raised_t": 3730.0,
                    "threshold_s": 20.0,
                    "mean_time_to_ack_s": 57.5,
                    "max_time_to_ack_s": 57.5,
                    "storms": 1,
                    "cleared_t": None,
                    "mean_time_to_ack_at_clear_s": None,
                    "max_time_to_ack_at_clear_s": None,
                    "storms_at_clear": None,
                },
            ],
        }
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary["slowest_bed_alert_episode_count_by_shift"],
            {"day": 4, "night": 3},
        )
        self.assertEqual(
            summary["slowest_bed_alert_history_by_shift"],
            expected,
        )
        self.assertEqual(
            snap["alarm_storm"][
                "slowest_bed_alert_history_by_shift"
            ],
            expected,
        )
        run = summarize(path)
        self.assertEqual(
            run["alarm_storm"][
                "slowest_bed_alert_episode_count_by_shift"
            ],
            {"day": 4, "night": 3},
        )
        self.assertEqual(
            run["alarm_storm"][
                "slowest_bed_alert_history_by_shift"
            ],
            expected,
        )

    def test_scenario_alarm_storm_ack_by_shift(self):
        # Two storms across a shift change, on a ward whose
        # clock starts at 18:00: the first storm is raised
        # and acknowledged on the day shift (3 nurses), the
        # second straddles the 19:00 change — bed 0's alarms
        # are acked at 3595, still on days, beds 1 and 2's
        # at 3605, on nights (2 nurses) — so the per-bed
        # acknowledgement times name the shift that cleared
        # each bed, and the run totals break the storms down
        # by shift: one storm a side, 30.0 s on days against
        # 31.0 s on nights. The same fields are in every tick
        # snapshot and in the run summary.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-by-shift.json",
            )
        )
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        ward = build_ward(cfg, seed=42)
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(3800):
                snap = ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary["acknowledgement"],
            {
                "storms": 2,
                "acknowledged": 2,
                "unacknowledged": 0,
                "mean_time_to_ack_s": 30.5,
                "max_time_to_ack_s": 31.0,
                "by_shift": {
                    "day": {
                        "storms": 1,
                        "mean_time_to_ack_s": 30.0,
                        "max_time_to_ack_s": 30.0,
                    },
                    "night": {
                        "storms": 1,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                    },
                },
            },
        )
        day_storm, night_storm = summary["storms"]
        self.assertEqual(day_storm["ack_shift"], "day")
        self.assertEqual(day_storm["ack_nurses"], 3)
        self.assertEqual(
            [
                (
                    b["bed"],
                    b["time_to_ack_s"],
                    b["ack_shift"],
                    b["ack_nurses"],
                )
                for b in day_storm["bed_acks"]
            ],
            [
                (0, 26.0, "day", 3),
                (1, 30.0, "day", 3),
                (2, 30.0, "day", 3),
            ],
        )
        self.assertEqual(night_storm["ack_shift"], "night")
        self.assertEqual(night_storm["ack_nurses"], 2)
        self.assertEqual(
            [
                (
                    b["bed"],
                    b["time_to_ack_s"],
                    b["ack_shift"],
                    b["ack_nurses"],
                )
                for b in night_storm["bed_acks"]
            ],
            [
                (0, 21.0, "day", 3),
                (1, 31.0, "night", 2),
                (2, 31.0, "night", 2),
            ],
        )
        # The acknowledged hook events carry the same
        # per-bed shifts, so a hook hears which shift
        # cleared which bed.
        acked = [
            e
            for e in summary["events"]
            if e["event"] == "alarm_storm_acknowledged"
        ]
        self.assertEqual(len(acked), 2)
        self.assertEqual(
            [
                (b["bed"], b["ack_shift"])
                for b in acked[1]["bed_acks"]
            ],
            [(0, "day"), (1, "night"), (2, "night")],
        )
        self.assertEqual(
            snap["alarm_storm"]["acknowledgement"],
            summary["acknowledgement"],
        )
        self.assertEqual(
            snap["alarm_storm"]["storms"], summary["storms"]
        )
        run = summarize(path)
        self.assertEqual(
            run["alarm_storm"]["acknowledgement"],
            summary["acknowledgement"],
        )
        self.assertEqual(
            run["alarm_storm"]["storms"], summary["storms"]
        )

    def test_scenario_alarm_storm_ack_totals_by_shift(self):
        # The same two storms across the shift change: the
        # first is raised and acknowledged on days, the
        # second straddles the 19:00 change — bed 0 clears
        # on days both times, beds 1 and 2 once on days and
        # once on nights — so the per-bed-per-shift totals
        # say bed 0 cleared twice on days at a 23.5 s mean,
        # beds 1 and 2 once on days at 30.0 s and once on
        # nights at 31.0 s, and bed 0 never on nights. The
        # same totals are in every tick snapshot and in the
        # run summary.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-by-shift.json",
            )
        )
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        ward = build_ward(cfg, seed=42)
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(3800):
                snap = ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary["bed_ack_totals_by_shift"],
            {
                "day": [
                    {
                        "bed": 0,
                        "storms": 2,
                        "alarms_raised": 10,
                        "alarms_acked": 10,
                        "alarms_pending": 0,
                        "mean_time_to_ack_s": 23.5,
                        "max_time_to_ack_s": 26.0,
                    },
                    {
                        "bed": 1,
                        "storms": 1,
                        "alarms_raised": 5,
                        "alarms_acked": 5,
                        "alarms_pending": 0,
                        "mean_time_to_ack_s": 30.0,
                        "max_time_to_ack_s": 30.0,
                    },
                    {
                        "bed": 2,
                        "storms": 1,
                        "alarms_raised": 5,
                        "alarms_acked": 5,
                        "alarms_pending": 0,
                        "mean_time_to_ack_s": 30.0,
                        "max_time_to_ack_s": 30.0,
                    },
                ],
                "night": [
                    {
                        "bed": 1,
                        "storms": 1,
                        "alarms_raised": 5,
                        "alarms_acked": 5,
                        "alarms_pending": 0,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                    },
                    {
                        "bed": 2,
                        "storms": 1,
                        "alarms_raised": 5,
                        "alarms_acked": 5,
                        "alarms_pending": 0,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                    },
                ],
            },
        )
        self.assertEqual(
            snap["alarm_storm"]["bed_ack_totals_by_shift"],
            summary["bed_ack_totals_by_shift"],
        )
        run = summarize(path)
        self.assertEqual(
            run["alarm_storm"]["bed_ack_totals_by_shift"],
            summary["bed_ack_totals_by_shift"],
        )

    def test_scenario_alarm_storm_slowest_bed_alerts_by_shift(self):
        # The same two storms across the shift change, with a
        # 30.0 s slowest-bed threshold: beds 1 and 2 average
        # 30.5 s overall and alert globally, but per shift
        # their day mean is exactly 30.0 s — not above the
        # threshold — while their night mean is 31.0 s, so
        # they alert only under night, each with the one
        # storm it cleared there. Bed 0 averages 23.5 s on
        # days and clears nothing on nights, so it alerts
        # for neither shift. The same field is in every tick
        # snapshot and in the run summary.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-by-shift.json",
            )
        )
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        ward = build_ward(cfg, seed=42)
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(3800):
                snap = ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary["slowest_bed_alerts"],
            [
                {
                    "bed": 1,
                    "mean_time_to_ack_s": 30.5,
                    "max_time_to_ack_s": 31.0,
                    "threshold_s": 30.0,
                    "storms": 2,
                    "cleared_storms": 2,
                },
                {
                    "bed": 2,
                    "mean_time_to_ack_s": 30.5,
                    "max_time_to_ack_s": 31.0,
                    "threshold_s": 30.0,
                    "storms": 2,
                    "cleared_storms": 2,
                },
            ],
        )
        self.assertEqual(
            summary["slowest_bed_alerts_by_shift"],
            {
                "day": [],
                "night": [
                    {
                        "bed": 1,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                        "threshold_s": 30.0,
                        "storms": 1,
                    },
                    {
                        "bed": 2,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                        "threshold_s": 30.0,
                        "storms": 1,
                    },
                ],
            },
        )
        self.assertEqual(
            snap["alarm_storm"]["slowest_bed_alerts_by_shift"],
            summary["slowest_bed_alerts_by_shift"],
        )
        run = summarize(path)
        self.assertEqual(
            run["alarm_storm"]["slowest_bed_alerts_by_shift"],
            summary["slowest_bed_alerts_by_shift"],
        )

    def test_scenario_slowest_bed_alert_thresholds_by_shift(
        self,
    ):
        # The same two storms across the shift change, with
        # a 30.0 s ward-wide threshold and a 32.0 s night
        # threshold: beds 1 and 2 still alert ward-wide at
        # 30.5 s, but per shift their day mean is exactly
        # 30.0 s — not above the ward-wide threshold — and
        # their night mean is 31.0 s — not above the 32.0 s
        # night threshold — so neither shift pages, even
        # though the same beds alerted under night with a
        # single 30.0 s threshold. The summary reports the
        # resolved threshold for each shift — 30.0 s for
        # days, 32.0 s for nights — in every tick snapshot
        # and in the run summary, and no by-shift hook event
        # fires while the ward-wide ones still do.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-by-shift-thresholds.json",
            )
        )
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        ward = build_ward(cfg, seed=42)
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(3800):
                snap = ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary["slowest_bed_alert_threshold_s_by_shift"],
            {"day": 30.0, "night": 32.0},
        )
        self.assertEqual(
            [
                alert["bed"]
                for alert in summary["slowest_bed_alerts"]
            ],
            [1, 2],
        )
        self.assertEqual(
            summary["slowest_bed_alerts_by_shift"],
            {"day": [], "night": []},
        )
        self.assertEqual(
            snap["alarm_storm"][
                "slowest_bed_alert_threshold_s_by_shift"
            ],
            {"day": 30.0, "night": 32.0},
        )
        self.assertEqual(
            snap["alarm_storm"]["slowest_bed_alerts_by_shift"],
            {"day": [], "night": []},
        )
        run = summarize(path)
        self.assertEqual(
            run["alarm_storm"][
                "slowest_bed_alert_threshold_s_by_shift"
            ],
            {"day": 30.0, "night": 32.0},
        )
        self.assertEqual(
            run["alarm_storm"]["slowest_bed_alerts_by_shift"],
            {"day": [], "night": []},
        )
        self.assertEqual(
            run["alarm_storm"]["slowest_bed_alerts"],
            summary["slowest_bed_alerts"],
        )
        kinds = [e["event"] for e in summary["events"]]
        self.assertIn("alarm_storm_slowest_bed", kinds)
        self.assertNotIn(
            "alarm_storm_slowest_bed_by_shift", kinds
        )
        self.assertNotIn(
            "alarm_storm_slowest_bed_by_shift_cleared", kinds
        )
        self.assertEqual(
            summary["slowest_bed_alert_episode_count_by_shift"],
            {"day": 0, "night": 0},
        )
        self.assertEqual(
            summary["slowest_bed_alert_history_by_shift"],
            {"day": [], "night": []},
        )

    def test_scenario_slowest_bed_alert_thresholds_by_bed(
        self,
    ):
        # The same two storms across the shift change, with
        # a 30.0 s ward-wide threshold and a 32.0 s threshold
        # for bed 1 alone: bed 2 still alerts ward-wide at
        # 30.5 s, but bed 1, at the same 30.5 s, stays quiet
        # against its own 32.0 s threshold — and stays quiet
        # on nights too, where its 31.0 s mean is below 32.0 s
        # while bed 2 pages there at 31.0 s against 30.0 s.
        # The summary reports the resolved threshold for
        # each bed — 32.0 s for bed 1, 30.0 s for the rest —
        # in every tick snapshot and in the run summary, and
        # no slowest-bed hook event fires for bed 1.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-by-bed-thresholds.json",
            )
        )
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        ward = build_ward(cfg, seed=42)
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(3800):
                snap = ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary["slowest_bed_alert_threshold_s_by_bed"],
            {
                str(bed): 32.0 if bed == 1 else 30.0
                for bed in range(12)
            },
        )
        self.assertEqual(
            summary["slowest_bed_alerts"],
            [
                {
                    "bed": 2,
                    "mean_time_to_ack_s": 30.5,
                    "max_time_to_ack_s": 31.0,
                    "threshold_s": 30.0,
                    "storms": 2,
                    "cleared_storms": 2,
                },
            ],
        )
        self.assertEqual(
            summary["slowest_bed_alerts_by_shift"],
            {
                "day": [],
                "night": [
                    {
                        "bed": 2,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                        "threshold_s": 30.0,
                        "storms": 1,
                    },
                ],
            },
        )
        self.assertEqual(
            snap["alarm_storm"][
                "slowest_bed_alert_threshold_s_by_bed"
            ],
            summary["slowest_bed_alert_threshold_s_by_bed"],
        )
        self.assertEqual(
            snap["alarm_storm"]["slowest_bed_alerts"],
            summary["slowest_bed_alerts"],
        )
        self.assertEqual(
            snap["alarm_storm"]["slowest_bed_alerts_by_shift"],
            summary["slowest_bed_alerts_by_shift"],
        )
        run = summarize(path)
        self.assertEqual(
            run["alarm_storm"][
                "slowest_bed_alert_threshold_s_by_bed"
            ],
            summary["slowest_bed_alert_threshold_s_by_bed"],
        )
        self.assertEqual(
            run["alarm_storm"]["slowest_bed_alerts"],
            summary["slowest_bed_alerts"],
        )
        self.assertEqual(
            run["alarm_storm"]["slowest_bed_alerts_by_shift"],
            summary["slowest_bed_alerts_by_shift"],
        )
        kinds = [e["event"] for e in summary["events"]]
        self.assertIn("alarm_storm_slowest_bed", kinds)
        self.assertIn(
            "alarm_storm_slowest_bed_by_shift", kinds
        )
        self.assertEqual(
            [
                e
                for e in summary["events"]
                if "slowest" in e["event"]
                and e.get("bed") == 1
            ],
            [],
        )
        self.assertEqual(
            summary["slowest_bed_alert_episode_count"], 1
        )
        self.assertEqual(
            summary["slowest_bed_alert_episode_count_by_shift"],
            {"day": 0, "night": 1},
        )
        self.assertEqual(
            list(summary["slowest_bed_alert_history"]),
            ["2"],
        )

    def test_scenario_slowest_bed_alert_thresholds_by_bed_and_shift(
        self,
    ):
        # The same two storms across the shift change, with
        # a 30.0 s ward-wide threshold and a 32.0 s
        # threshold for bed 1 on nights alone: bed 1 still
        # alerts ward-wide at 30.5 s — the ward-wide alert
        # has no shift to judge by, so it never uses a
        # per-bed-per-shift threshold — but stays quiet on
        # nights, where its 31.0 s mean is below 32.0 s,
        # while bed 2 pages there at 31.0 s against 30.0 s.
        # The summary reports the resolved threshold for
        # each bed on each shift — 32.0 s for bed 1 on
        # nights, 30.0 s everywhere else — in every tick
        # snapshot and in the run summary, and no
        # slowest-bed hook event fires for bed 1 on nights.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-by-bed-and-shift-thresholds.json",
            )
        )
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        ward = build_ward(cfg, seed=42)
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(3800):
                snap = ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary[
                "slowest_bed_alert_threshold_s_by_bed_and_shift"
            ],
            {
                str(bed): {
                    "day": 30.0,
                    "night": 32.0 if bed == 1 else 30.0,
                }
                for bed in range(12)
            },
        )
        self.assertEqual(
            summary["slowest_bed_alerts"],
            [
                {
                    "bed": 1,
                    "mean_time_to_ack_s": 30.5,
                    "max_time_to_ack_s": 31.0,
                    "threshold_s": 30.0,
                    "storms": 2,
                    "cleared_storms": 2,
                },
                {
                    "bed": 2,
                    "mean_time_to_ack_s": 30.5,
                    "max_time_to_ack_s": 31.0,
                    "threshold_s": 30.0,
                    "storms": 2,
                    "cleared_storms": 2,
                },
            ],
        )
        self.assertEqual(
            summary["slowest_bed_alerts_by_shift"],
            {
                "day": [],
                "night": [
                    {
                        "bed": 2,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                        "threshold_s": 30.0,
                        "storms": 1,
                    },
                ],
            },
        )
        self.assertEqual(
            snap["alarm_storm"][
                "slowest_bed_alert_threshold_s_by_bed_and_shift"
            ],
            summary[
                "slowest_bed_alert_threshold_s_by_bed_and_shift"
            ],
        )
        self.assertEqual(
            snap["alarm_storm"]["slowest_bed_alerts"],
            summary["slowest_bed_alerts"],
        )
        self.assertEqual(
            snap["alarm_storm"]["slowest_bed_alerts_by_shift"],
            summary["slowest_bed_alerts_by_shift"],
        )
        run = summarize(path)
        self.assertEqual(
            run["alarm_storm"][
                "slowest_bed_alert_threshold_s_by_bed_and_shift"
            ],
            summary[
                "slowest_bed_alert_threshold_s_by_bed_and_shift"
            ],
        )
        self.assertEqual(
            run["alarm_storm"]["slowest_bed_alerts"],
            summary["slowest_bed_alerts"],
        )
        self.assertEqual(
            run["alarm_storm"]["slowest_bed_alerts_by_shift"],
            summary["slowest_bed_alerts_by_shift"],
        )
        kinds = [e["event"] for e in summary["events"]]
        self.assertIn("alarm_storm_slowest_bed", kinds)
        self.assertIn(
            "alarm_storm_slowest_bed_by_shift", kinds
        )
        self.assertEqual(
            [
                e
                for e in summary["events"]
                if "slowest" in e["event"]
                and e.get("bed") == 1
                and e.get("shift") == "night"
            ],
            [],
        )
        self.assertEqual(
            summary["slowest_bed_alert_episode_count"], 2
        )
        self.assertEqual(
            summary["slowest_bed_alert_episode_count_by_shift"],
            {"day": 0, "night": 1},
        )
        self.assertEqual(
            list(summary["slowest_bed_alert_history"]),
            ["1", "2"],
        )

    def test_alarm_storm_summary_filtered_thresholds_by_bed_and_shift(
        self,
    ):
        # The same two storms across the shift change, with
        # a 30.0 s ward-wide threshold and a 32.0 s
        # threshold for bed 1 on nights alone. The
        # unfiltered summary reports the resolved threshold
        # for every bed on both shifts; filtered to bed 1
        # on nights it reports only that bed on that shift
        # — 32.0 s, the resolved per-bed-per-shift
        # threshold — with only bed 1's per-bed threshold
        # and only the night shift's threshold beside it,
        # while the ward-wide detection threshold stays the
        # configured 30.0 s. Bed 1 still alerts ward-wide
        # at 31.0 s over its one night storm but stays quiet
        # on nights, where its 31.0 s mean is below 32.0 s.
        # A bed-only filter
        # keeps both of that bed's shifts, and a shift-only
        # filter keeps every bed on that shift alone. The
        # endpoint serves the same narrowed maps.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-by-bed-and-shift-thresholds.json",
            )
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(3800):
            ward.tick()
        full = ward.alarm_storm_summary()
        self.assertEqual(
            full["slowest_bed_alert_threshold_s_by_bed_and_shift"],
            {
                str(bed): {
                    "day": 30.0,
                    "night": 32.0 if bed == 1 else 30.0,
                }
                for bed in range(12)
            },
        )
        one = ward.alarm_storm_summary(1, shift="night")
        self.assertEqual(one["bed"], 1)
        self.assertEqual(one["shift"], "night")
        self.assertEqual(
            one["slowest_bed_alert_threshold_s_by_bed_and_shift"],
            {"1": {"night": 32.0}},
        )
        self.assertEqual(
            one["slowest_bed_alert_threshold_s_by_bed"],
            {"1": 30.0},
        )
        self.assertEqual(
            one["slowest_bed_alert_threshold_s_by_shift"],
            {"night": 30.0},
        )
        self.assertEqual(
            one["slowest_bed_alert_threshold_s"], 30.0
        )
        self.assertEqual(
            one["slowest_bed_alerts"],
            [
                {
                    "bed": 1,
                    "mean_time_to_ack_s": 31.0,
                    "max_time_to_ack_s": 31.0,
                    "threshold_s": 30.0,
                    "storms": 1,
                    "cleared_storms": 1,
                },
            ],
        )
        self.assertEqual(
            one["slowest_bed_alerts_by_shift"], {"night": []}
        )
        bed = ward.alarm_storm_summary(1)
        self.assertEqual(
            bed["slowest_bed_alert_threshold_s_by_bed"],
            {"1": 30.0},
        )
        self.assertEqual(
            bed["slowest_bed_alert_threshold_s_by_bed_and_shift"],
            {"1": {"day": 30.0, "night": 32.0}},
        )
        self.assertEqual(
            bed["slowest_bed_alert_threshold_s_by_shift"],
            {"day": 30.0, "night": 30.0},
        )
        night = ward.alarm_storm_summary(shift="night")
        self.assertEqual(
            night["slowest_bed_alert_threshold_s_by_shift"],
            {"night": 30.0},
        )
        self.assertEqual(
            night["slowest_bed_alert_threshold_s_by_bed_and_shift"],
            {
                str(bed_no): {
                    "night": 32.0 if bed_no == 1 else 30.0
                }
                for bed_no in range(12)
            },
        )
        self.assertEqual(
            night["slowest_bed_alert_threshold_s_by_bed"],
            {str(bed_no): 30.0 for bed_no in range(12)},
        )
        server, port = serve_in_thread(ward)
        try:
            status, body = get(
                port, "/alarm-storm?bed=1&shift=night"
            )
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(
                data[
                    "slowest_bed_alert_threshold_s_by_bed_and_shift"
                ],
                {"1": {"night": 32.0}},
            )
            self.assertEqual(
                data["slowest_bed_alert_threshold_s_by_bed"],
                {"1": 30.0},
            )
            self.assertEqual(
                data["slowest_bed_alert_threshold_s_by_shift"],
                {"night": 30.0},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_slowest_bed_alerts_by_bed_and_shift_without_ward_wide_threshold(
        self,
    ):
        # A per-bed-per-shift threshold alone pages its bed
        # on its shift even with the ward-wide, per-shift,
        # and per-bed thresholds all off: the same two
        # storms across the shift change, bed 1 30.0 s on
        # nights alone — bed 1 alerts under night at 31.0 s
        # and nothing alerts ward-wide, because the
        # ward-wide alert never uses a per-bed-per-shift
        # threshold, and bed 2 alerts nowhere, because its
        # threshold resolves to null on both shifts. The
        # other beds resolve to null too, so the ward stays
        # quiet for them.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-by-shift.json",
            )
        )
        cfg["alarm_storm"] = {
            "slowest_bed_alert_threshold_s_by_bed_and_shift": {
                1: {"night": 30.0}
            }
        }
        ward = build_ward(cfg, seed=42)
        for _ in range(3800):
            ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertIsNone(
            summary["slowest_bed_alert_threshold_s"]
        )
        self.assertEqual(
            summary[
                "slowest_bed_alert_threshold_s_by_bed_and_shift"
            ],
            {
                str(bed): {
                    "day": None,
                    "night": 30.0 if bed == 1 else None,
                }
                for bed in range(12)
            },
        )
        self.assertEqual(summary["slowest_bed_alerts"], [])
        self.assertEqual(
            summary["slowest_bed_alerts_by_shift"],
            {
                "day": [],
                "night": [
                    {
                        "bed": 1,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                        "threshold_s": 30.0,
                        "storms": 1,
                    },
                ],
            },
        )
        kinds = [e["event"] for e in summary["events"]]
        self.assertNotIn("alarm_storm_slowest_bed", kinds)
        self.assertIn(
            "alarm_storm_slowest_bed_by_shift", kinds
        )
        self.assertEqual(
            [
                e
                for e in summary["events"]
                if "slowest" in e["event"]
                and e.get("bed") == 2
            ],
            [],
        )

    def test_slowest_bed_alerts_by_bed_without_ward_wide_threshold(
        self,
    ):
        # A per-bed threshold alone pages its bed even with
        # the ward-wide threshold off: the same two storms
        # across the shift change, ward-wide null, bed 1
        # 30.0 s — bed 1 alerts ward-wide at 30.5 s and under
        # night at 31.0 s, and bed 2 alerts nowhere, because
        # its threshold resolves to null. The other beds
        # resolve to null too, so the ward stays quiet for
        # them.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-by-shift.json",
            )
        )
        cfg["alarm_storm"] = {
            "slowest_bed_alert_threshold_s_by_bed": {1: 30.0}
        }
        ward = build_ward(cfg, seed=42)
        for _ in range(3800):
            ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertIsNone(
            summary["slowest_bed_alert_threshold_s"]
        )
        self.assertEqual(
            summary["slowest_bed_alert_threshold_s_by_bed"],
            {
                str(bed): 30.0 if bed == 1 else None
                for bed in range(12)
            },
        )
        self.assertEqual(
            summary["slowest_bed_alerts"],
            [
                {
                    "bed": 1,
                    "mean_time_to_ack_s": 30.5,
                    "max_time_to_ack_s": 31.0,
                    "threshold_s": 30.0,
                    "storms": 2,
                    "cleared_storms": 2,
                },
            ],
        )
        self.assertEqual(
            summary["slowest_bed_alerts_by_shift"],
            {
                "day": [],
                "night": [
                    {
                        "bed": 1,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                        "threshold_s": 30.0,
                        "storms": 1,
                    },
                ],
            },
        )
        kinds = [e["event"] for e in summary["events"]]
        self.assertIn("alarm_storm_slowest_bed", kinds)
        self.assertIn(
            "alarm_storm_slowest_bed_by_shift", kinds
        )
        self.assertEqual(
            [
                e
                for e in summary["events"]
                if "slowest" in e["event"]
                and e.get("bed") == 2
            ],
            [],
        )

    def test_slowest_bed_alerts_by_shift_without_ward_wide_threshold(
        self,
    ):
        # A per-shift threshold alone pages its shift even
        # with the ward-wide threshold off: the same two
        # storms across the shift change, ward-wide null,
        # night 30.0 s — beds 1 and 2 alert under night at
        # 31.0 s and nothing alerts ward-wide, because the
        # ward-wide alert stays off. The day threshold
        # resolves to null, so days stay quiet too.
        cfg = load_scenario(
            os.path.join(
                HERE,
                "..",
                "scenarios",
                "alarm-storm-ack-slowest-bed-by-shift.json",
            )
        )
        cfg["alarm_storm"] = {
            "slowest_bed_alert_threshold_s_by_shift": {
                "night": 30.0
            }
        }
        ward = build_ward(cfg, seed=42)
        for _ in range(3800):
            ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertIsNone(
            summary["slowest_bed_alert_threshold_s"]
        )
        self.assertEqual(
            summary["slowest_bed_alert_threshold_s_by_shift"],
            {"day": None, "night": 30.0},
        )
        self.assertEqual(summary["slowest_bed_alerts"], [])
        self.assertEqual(
            summary["slowest_bed_alerts_by_shift"],
            {
                "day": [],
                "night": [
                    {
                        "bed": 1,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                        "threshold_s": 30.0,
                        "storms": 1,
                    },
                    {
                        "bed": 2,
                        "mean_time_to_ack_s": 31.0,
                        "max_time_to_ack_s": 31.0,
                        "threshold_s": 30.0,
                        "storms": 1,
                    },
                ],
            },
        )
        kinds = [e["event"] for e in summary["events"]]
        self.assertNotIn("alarm_storm_slowest_bed", kinds)
        self.assertIn(
            "alarm_storm_slowest_bed_by_shift", kinds
        )

    def test_ack_by_shift_empty_before_any_storm(self):
        # No storm yet: both shifts count zero storms with
        # null mean and longest times.
        ward = self._storm_ward()
        self.assertEqual(
            ward.alarm_storm_summary()["acknowledgement"][
                "by_shift"
            ],
            {
                "day": {
                    "storms": 0,
                    "mean_time_to_ack_s": None,
                    "max_time_to_ack_s": None,
                },
                "night": {
                    "storms": 0,
                    "mean_time_to_ack_s": None,
                    "max_time_to_ack_s": None,
                },
            },
        )

    def test_slowest_bed_alert_history_empty_without_threshold(self):
        # No threshold configured: the same storms clear at
        # the same means, but nothing alerts and no episode
        # is ever recorded.
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "alarm-storm-ack-totals.json"
            )
        )
        ward = build_ward(cfg, seed=42)
        for _ in range(220):
            ward.tick()
        summary = ward.alarm_storm_summary()
        self.assertEqual(
            summary["slowest_bed_alert_episode_count"], 0
        )
        self.assertEqual(summary["slowest_bed_alert_history"], {})
        self.assertEqual(
            summary["slowest_bed_alert_episode_count_by_shift"],
            {"day": 0, "night": 0},
        )
        self.assertEqual(
            summary["slowest_bed_alert_history_by_shift"],
            {"day": [], "night": []},
        )


class TestLabDelay(unittest.TestCase):
    # A lab-result delay: bed 0's bloods are due at t=30, but the
    # lab is slow from t=5 for 60 s, so they land 120 s late, at
    # t=150 — overdue from 30 to 150, holding the discharge — while
    # bed 1's bloods land on time at t=30 and it flags ready then.
    LAB = {"name": "bloods", "delay_s": 120}

    def _lab_ward(self):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            labs=[
                [{"name": "bloods", "due_at": 30}],
                [{"name": "bloods", "due_at": 30}],
            ],
            chaos=[
                ChaosEvent(
                    "lab_delay",
                    at=5,
                    duration=60,
                    bed=0,
                    lab=self.LAB,
                )
            ],
            discharge_readiness={"stable_window_s": 5},
            seed=42,
        )

    def test_lab_config_validation(self):
        # A lab result needs a name and a due time.
        with self.assertRaises(ValueError):
            validate_lab(None)
        with self.assertRaises(ValueError):
            validate_lab({"name": "", "due_at": 30})
        with self.assertRaises(ValueError):
            validate_lab({"name": "bloods"})
        with self.assertRaises(ValueError):
            validate_lab({"name": "bloods", "due_at": -1})
        with self.assertRaises(ValueError):
            validate_lab({"name": "bloods", "due_at": "soon"})
        self.assertEqual(
            validate_lab({"name": "Bloods", "due_at": 30}),
            {"name": "Bloods", "due_at": 30.0},
        )
        # One result per name: a patient cannot wait on the same
        # result twice.
        with self.assertRaises(ValueError):
            LabSchedule(
                0,
                [
                    {"name": "bloods", "due_at": 30},
                    {"name": "Bloods", "due_at": 60},
                ],
            )
        # A lab-delay event needs a lab config with a name and a
        # positive delay.
        with self.assertRaises(ValueError):
            ChaosEvent("lab_delay", at=0, duration=10, bed=0)
        with self.assertRaises(ValueError):
            ChaosEvent(
                "lab_delay", at=0, duration=10, bed=0, lab="bloods"
            )
        with self.assertRaises(ValueError):
            ChaosEvent(
                "lab_delay",
                at=0,
                duration=10,
                bed=0,
                lab={"name": "bloods"},
            )
        with self.assertRaises(ValueError):
            ChaosEvent(
                "lab_delay",
                at=0,
                duration=10,
                bed=0,
                lab={"name": "bloods", "delay_s": 0},
            )
        ev = ChaosEvent(
            "lab_delay",
            at=0,
            duration=10,
            bed=0,
            lab={"name": "Bloods", "delay_s": 120},
        )
        self.assertEqual(
            ev.lab, {"name": "bloods", "delay_s": 120.0}
        )

    def test_lab_lands_on_time_without_delay(self):
        ward = Ward(
            beds=1,
            profiles=["stable"],
            labs=[[{"name": "bloods", "due_at": 30}]],
            discharge_readiness={"stable_window_s": 5},
            seed=42,
        )
        snaps = [ward.tick() for _ in range(40)]
        # Pending until t=30, lands on time, never overdue.
        self.assertEqual(
            snaps[28]["beds"][0]["labs_pending"], ["bloods"]
        )
        self.assertNotIn("lab_overdue", snaps[28]["beds"][0]["alarms"])
        self.assertEqual(snaps[29]["beds"][0]["labs_pending"], [])
        self.assertNotIn("lab_overdue", snaps[29]["beds"][0]["alarms"])
        # Ready the tick the result lands: vitals stable since
        # admission, orders complete once the bloods are back.
        self.assertTrue(snaps[29]["beds"][0]["discharge_ready"])
        self.assertEqual(
            snaps[29]["lab_delay"]["beds"][0]["labs"][0]["result_t"],
            30.0,
        )
        self.assertEqual(snaps[29]["lab_delay"]["labs_landed"], 1)
        self.assertEqual(snaps[29]["lab_delay"]["overdue_raised"], 0)
        self.assertEqual(list(ward.monitors[0].alarm_history), [])

    def test_lab_delayed_result_and_overdue_alarm(self):
        ward = self._lab_ward()
        snaps = [ward.tick() for _ in range(160)]
        # Nothing is delayed before the event starts at t=5.
        self.assertEqual(
            snaps[3]["lab_delay"]["beds"][0]["labs"][0]["land_t"],
            30.0,
        )
        # The delay lands on the first tick inside the window:
        # the bloods due at 30 are now expected at 150.
        self.assertEqual(
            snaps[4]["lab_delay"]["beds"][0]["labs"][0]["land_t"],
            150.0,
        )
        self.assertEqual(
            snaps[4]["lab_delay"]["beds"][0]["labs"][0]["delayed_s"],
            120.0,
        )
        # Still waiting at t=29, overdue from t=30, back at t=150.
        self.assertEqual(
            snaps[28]["beds"][0]["labs_pending"], ["bloods"]
        )
        self.assertNotIn("lab_overdue", snaps[28]["beds"][0]["alarms"])
        self.assertEqual(
            snaps[29]["beds"][0]["labs_pending"], ["bloods"]
        )
        self.assertIn("lab_overdue", snaps[29]["beds"][0]["alarms"])
        self.assertIn("lab_overdue", snaps[148]["beds"][0]["alarms"])
        self.assertNotIn("lab_overdue", snaps[149]["beds"][0]["alarms"])
        self.assertEqual(snaps[149]["beds"][0]["labs_pending"], [])
        # The alarm history records the wait exactly.
        self.assertEqual(
            list(ward.monitors[0].alarm_history),
            [{"alarm": "lab_overdue", "raised_t": 30.0,
              "cleared_t": 150.0}],
        )
        # The control bed's bloods land on time and never alarm.
        self.assertEqual(snaps[29]["beds"][1]["labs_pending"], [])
        self.assertTrue(
            all(
                "lab_overdue" not in s["beds"][1]["alarms"]
                for s in snaps
            )
        )
        # The per-bed detail and the ward totals at t=40.
        detail = snaps[39]["lab_delay"]["beds"][0]
        self.assertEqual(detail["labs"][0]["land_t"], 150.0)
        self.assertEqual(detail["pending"], ["bloods"])
        self.assertEqual(detail["overdue"], ["bloods"])
        self.assertEqual(detail["delayed"], 1)
        self.assertEqual(detail["total_delayed_s"], 120.0)
        self.assertEqual(detail["overdue_raised"], 1)
        summary = snaps[39]["lab_delay"]
        self.assertEqual(summary["beds_pending"], 1)
        self.assertEqual(summary["beds_overdue"], 1)
        self.assertEqual(summary["labs_pending"], 1)
        self.assertEqual(summary["labs_overdue"], 1)
        self.assertEqual(summary["labs_landed"], 1)
        self.assertEqual(summary["labs_delayed"], 1)
        self.assertEqual(summary["total_delayed_s"], 120.0)
        self.assertEqual(summary["overdue_raised"], 1)

    def test_delay_only_for_results_due_in_window(self):
        ward = Ward(
            beds=3,
            profiles=["stable", "stable", "stable"],
            labs=[
                [{"name": "bloods", "due_at": 30}],
                [{"name": "troponin", "due_at": 30}],
                [{"name": "bloods", "due_at": 100}],
            ],
            chaos=[
                ChaosEvent(
                    "lab_delay",
                    at=5,
                    duration=60,
                    lab=self.LAB,
                )
            ],
            seed=42,
        )
        snaps = [ward.tick() for _ in range(110)]
        # Bed 0's bloods are due inside the window, so they are
        # delayed to 150; bed 1's troponin is a different result,
        # so it lands on time at 30; bed 2's bloods are due at
        # 100, outside the window, so they land on time too.
        self.assertEqual(
            snaps[39]["lab_delay"]["beds"][0]["labs"][0]["land_t"],
            150.0,
        )
        self.assertEqual(
            snaps[39]["lab_delay"]["beds"][1]["labs"][0]["result_t"],
            30.0,
        )
        self.assertEqual(
            snaps[39]["lab_delay"]["beds"][2]["labs"][0]["land_t"],
            100.0,
        )
        self.assertEqual(
            snaps[99]["lab_delay"]["beds"][2]["labs"][0]["result_t"],
            100.0,
        )
        self.assertEqual(snaps[109]["lab_delay"]["labs_delayed"], 1)
        # The window runs to t=65, but the delay is applied once:
        # the landing time stays 150 all the way through it.
        self.assertTrue(
            all(
                s["lab_delay"]["beds"][0]["labs"][0]["land_t"] == 150.0
                for s in snaps[4:65]
            )
        )

    def test_overlapping_delays_add_up(self):
        # Two slow windows over the same result: each delays it
        # once, so the bloods due at 30 land 180 s late, at 210.
        ward = Ward(
            beds=1,
            profiles=["stable"],
            labs=[[{"name": "bloods", "due_at": 30}]],
            chaos=[
                ChaosEvent(
                    "lab_delay",
                    at=5,
                    duration=60,
                    bed=0,
                    lab=self.LAB,
                ),
                ChaosEvent(
                    "lab_delay",
                    at=5,
                    duration=60,
                    bed=0,
                    lab={"name": "bloods", "delay_s": 60},
                ),
            ],
            seed=42,
        )
        snaps = [ward.tick() for _ in range(40)]
        self.assertEqual(
            snaps[39]["lab_delay"]["beds"][0]["labs"][0]["land_t"],
            210.0,
        )
        self.assertEqual(
            snaps[39]["lab_delay"]["beds"][0]["labs"][0]["delayed_s"],
            180.0,
        )
        self.assertEqual(
            snaps[39]["lab_delay"]["total_delayed_s"], 180.0
        )

    def test_pending_lab_blocks_readiness(self):
        ward = self._lab_ward()
        snaps = [ward.tick() for _ in range(160)]
        # Bed 1 (no delay): ready the tick its bloods land, t=30.
        self.assertFalse(snaps[28]["beds"][1]["discharge_ready"])
        self.assertTrue(snaps[29]["beds"][1]["discharge_ready"])
        # Bed 0: the bloods are late, so it waits — and the
        # overdue alarm restarting the stability clock when it
        # clears at t=150 means it flags ready 5 s later, at
        # t=155, not the tick the result lands.
        self.assertFalse(snaps[149]["beds"][0]["discharge_ready"])
        self.assertFalse(snaps[153]["beds"][0]["discharge_ready"])
        self.assertTrue(snaps[154]["beds"][0]["discharge_ready"])

    def test_labs_clear_on_new_admission(self):
        ward = Ward(
            beds=2,
            profiles=["stable", "stable"],
            labs=[[{"name": "bloods", "due_at": 30}], []],
            chaos=[
                ChaosEvent(
                    "lab_delay",
                    at=5,
                    duration=60,
                    bed=0,
                    lab=self.LAB,
                )
            ],
            seed=42,
            cleaning_s=1.0,
        )
        for _ in range(30):
            ward.tick()
        m = ward.monitors[0]
        self.assertEqual(m.labs.pending, ["bloods"])
        self.assertEqual(m.labs.overdue, ["bloods"])
        # Discharged, cleaned, and re-admitted — the new patient
        # waits on no results, even though the lab is still slow.
        ward.discharge(0)
        ward.tick()
        ward.admit(0, profile="stable")
        self.assertEqual(m.labs.pending, [])
        self.assertEqual(m.labs.overdue, [])
        self.assertEqual(m.labs.summary(31.0)["labs"], [])

    def test_lab_delay_summary_and_endpoint(self):
        ward = self._lab_ward()
        snaps = [ward.tick() for _ in range(40)]
        summary = snaps[39]["lab_delay"]
        self.assertEqual(summary["beds_pending"], 1)
        self.assertEqual(summary["beds_overdue"], 1)
        self.assertEqual(summary["labs_delayed"], 1)
        self.assertEqual(summary["total_delayed_s"], 120.0)
        server, port = serve_in_thread(ward)
        try:
            status, body = get(port, "/lab-delay")
            self.assertEqual(status, 200)
            self.assertEqual(
                json.loads(body)["beds"][0]["labs"][0]["land_t"],
                150.0,
            )
            self.assertEqual(
                json.loads(body)["beds"][0]["overdue"], ["bloods"]
            )
            self.assertEqual(json.loads(body)["labs_overdue"], 1)
        finally:
            server.shutdown()
            server.server_close()
        # 503 while partitioned, like the other live endpoints.
        partitioned = Ward(
            beds=2,
            chaos=[ChaosEvent("partition", at=1, duration=5)],
            seed=4,
        )
        partitioned.tick()  # t=1: partitioned
        server, port = serve_in_thread(partitioned)
        try:
            status, body = get(port, "/lab-delay")
            self.assertEqual(status, 503)
        finally:
            server.shutdown()
            server.server_close()

    def test_summary_reports_lab_delay(self):
        ward = self._lab_ward()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
            ward.recorder = rec
            for _ in range(40):
                ward.tick()
        summary = summarize(path)
        self.assertEqual(
            summary["lab_delay"],
            {
                "beds_pending": 1,
                "beds_overdue": 1,
                "labs_pending": 1,
                "labs_overdue": 1,
                "labs_landed": 1,
                "labs_delayed": 1,
                "total_delayed_s": 120.0,
                "overdue_raised": 1,
                "beds": {
                    "0": {
                        "pending": ["bloods"],
                        "overdue": ["bloods"],
                    }
                },
                # One hook event so far — the delay started at
                # 5 s; it does not end until 65 s, past this
                # 40-tick run — and no hooks are configured.
                "event_count": 1,
                "lab_delay_hooks": {
                    "configured": False,
                    "invoked": 0,
                    "failed": 0,
                    "retries": 0,
                    "delivered": 0,
                },
                # One overdue hook event so far too — bed 0's
                # bloods went overdue at 30 s; they do not land
                # until 150 s, past this 40-tick run — and no
                # overdue hooks are configured either.
                "lab_overdue_event_count": 1,
                "lab_overdue_hooks": {
                    "configured": False,
                    "invoked": 0,
                    "failed": 0,
                    "retries": 0,
                    "delivered": 0,
                },
            },
        )

    def test_websocket_carries_lab_delay(self):
        ward = self._lab_ward()
        for _ in range(10):
            ward.tick()  # t=10: the bloods are delayed to 150
        server, port = serve_in_thread(ward)
        try:
            ws = WsClient(port)
            try:
                msg = json.loads(ws.read_until_opcode(1))
                # The frame is the next tick, t=11, so both beds
                # are still waiting on their bloods.
                self.assertEqual(
                    msg["lab_delay"]["beds_pending"], 2
                )
                self.assertEqual(
                    msg["lab_delay"]["labs_pending"], 2
                )
                self.assertEqual(
                    msg["lab_delay"]["beds"][0]["labs"][0]["land_t"],
                    150.0,
                )
                self.assertEqual(
                    msg["beds"][0]["labs_pending"], ["bloods"]
                )
            finally:
                ws.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_file_loads_and_runs(self):
        cfg = load_scenario("scenarios/lab-delay.json")
        self.assertEqual(len(cfg["chaos"]), 1)
        self.assertEqual(cfg["chaos"][0].type, "lab_delay")
        self.assertEqual(cfg["chaos"][0].lab, self.LAB)
        self.assertEqual(
            cfg["labs"],
            [
                [{"name": "bloods", "due_at": 30.0}],
                [{"name": "bloods", "due_at": 30.0}],
            ],
        )
        ward = build_ward(cfg, seed=42)
        snaps = [ward.tick() for _ in range(160)]
        # Bed 0's bloods are due at 30 but the lab is slow from
        # 5 s: they land 120 s late, at 150, overdue from 30 to
        # 150, and the bed flags ready at 155 once its vitals have
        # been quiet for 5 s after the alarm cleared — while bed 1,
        # whose bloods land on time, is ready at 30.
        self.assertEqual(
            snaps[58]["lab_delay"]["beds"][0]["labs"][0]["land_t"],
            150.0,
        )
        self.assertEqual(
            list(ward.monitors[0].alarm_history),
            [{"alarm": "lab_overdue", "raised_t": 30.0,
              "cleared_t": 150.0}],
        )
        self.assertTrue(snaps[29]["beds"][1]["discharge_ready"])
        self.assertTrue(snaps[154]["beds"][0]["discharge_ready"])
        self.assertEqual(snaps[159]["lab_delay"]["labs_landed"], 2)
        self.assertEqual(snaps[159]["lab_delay"]["labs_delayed"], 1)
        self.assertEqual(
            snaps[159]["lab_delay"]["total_delayed_s"], 120.0
        )
        # Seeded, so a second run reproduces every tick.
        ward2 = build_ward(cfg, seed=42)
        snaps2 = [ward2.tick() for _ in range(160)]
        self.assertEqual(snaps, snaps2)


class TestMedicationStockoutHooks(unittest.TestCase):
    # Medication-stockout hooks: a stockout starting or ending
    # fires the ward's medication_stockout_hooks — the same
    # webhook/callback machinery as the NEWS2 hooks — so
    # something outside the ward hears the pharmacy run out of
    # a medication and the stock return. A callback can use the
    # start to escalate: the patients on that drug are about to
    # miss doses and drift off it, and the doses they miss will
    # not be given until the stock returns.
    MEDICATION = {
        "med": "metoprolol",
        "drift": {"heart_rate": 0.5},
        "recovery_rate": 1.0,
    }

    def _stockout_ward(self, hooks=None):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            meds=[
                [{"name": "metoprolol", "every_s": 30, "first_at": 10}],
                [],
            ],
            chaos=[
                ChaosEvent(
                    "medication_stockout",
                    at=5,
                    duration=55,
                    bed=0,
                    medication=self.MEDICATION,
                )
            ],
            seed=42,
            medication_stockout_hooks=hooks,
        )

    def test_validate_medication_stockout_hooks(self):
        hooks = validate_medication_stockout_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "medication-stockout")
        custom = validate_medication_stockout_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "medication-stockout")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_medication_stockout_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_medication_stockout_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_medication_stockout_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_medication_stockout_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_medication_stockout_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_medication_stockout_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the stockout still starts and
        # ends, and each event is recorded with no hook invoked.
        ward = self._stockout_ward()
        self.assertFalse(ward.medication_stockout_hooks.configured)
        for _ in range(70):
            ward.tick()
        summary = ward.medication_stockout_summary()
        self.assertEqual(summary["event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("medication_stockout_started", 5.0),
                ("medication_stockout_ended", 60.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["medication_stockout_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["medication_stockout"]["event_count"], 2
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._stockout_ward({"callback": seen.append})
        self.assertTrue(ward.medication_stockout_hooks.configured)
        for _ in range(70):
            ward.tick()
        # Two events over the run: the pharmacy runs out at 5 s
        # and the stock returns at 60 s. The patient drifts in
        # between, but the stockout itself fires once on start
        # and once on end, not once a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("medication_stockout_started", 5.0),
                ("medication_stockout_ended", 60.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "medication_stockout_started",
                "t": 5.0,
                "at": 5.0,
                "ends": 60.0,
                "duration": 55,
                "beds": [0],
                "medication": self.MEDICATION,
            },
        )
        self.assertEqual(end["event"], "medication_stockout_ended")
        self.assertEqual(end["t"], 60.0)
        self.assertEqual(end["beds"], [0])
        # Every event records the invocation.
        summary = ward.medication_stockout_summary()
        self.assertEqual(summary["event_count"], 2)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["medication_stockout_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )

    def test_start_and_end_fire_again_for_a_second_stockout(self):
        # Two stockouts on the same bed: the start and the end
        # fire once per stockout — the engine tracks each event
        # separately, so the second stockout fires again.
        seen = []
        ward = Ward(
            beds=1,
            profiles=["stable"],
            meds=[
                [{"name": "metoprolol", "every_s": 30, "first_at": 10}],
            ],
            chaos=[
                ChaosEvent(
                    "medication_stockout",
                    at=5,
                    duration=10,
                    bed=0,
                    medication=self.MEDICATION,
                ),
                ChaosEvent(
                    "medication_stockout",
                    at=30,
                    duration=10,
                    bed=0,
                    medication=self.MEDICATION,
                ),
            ],
            seed=42,
            medication_stockout_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("medication_stockout_started", 5.0),
                ("medication_stockout_ended", 15.0),
                ("medication_stockout_started", 30.0),
                ("medication_stockout_ended", 40.0),
            ],
        )
        self.assertEqual(
            ward.medication_stockout_summary()[
                "medication_stockout_hooks"
            ],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._stockout_ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: stockout starts, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        event = ward.medication_stockout_summary()["events"][0]
        self.assertEqual(event["event"], "medication_stockout_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.medication_stockout_summary()[
            "medication_stockout_hooks"
        ]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._stockout_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(70):
                ward.tick()
            self.assertTrue(ward.medication_stockout_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("medication_stockout_started", 5.0),
                    ("medication_stockout_ended", 60.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "medication_stockout_started"][0]
            self.assertEqual(start["medication"], self.MEDICATION)
            self.assertEqual(start["beds"], [0])
            summary = ward.medication_stockout_summary()
            self.assertEqual(
                summary["medication_stockout_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_medication_stockout_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "medication-stockout-hooks.json"
            )
        )
        self.assertTrue(cfg["medication_stockout_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["medication_stockout_hooks"] = (
                validate_medication_stockout_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(70):
                    snap = ward.tick()
            self.assertTrue(ward.medication_stockout_hooks.wait(timeout=5))
            # Two events over the run: the pharmacy runs out at
            # 5 s and the stock returns at 60 s. The deliveries
            # run in separate daemon threads, so their arrival
            # order at the stub is not guaranteed — sort by event
            # time before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("medication_stockout_started", 5.0, None),
                    ("medication_stockout_ended", 60.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["medication_stockout"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.medication_stockout_summary()
            self.assertEqual(summary["event_count"], 2)
            self.assertEqual(
                summary["medication_stockout_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["medication_stockout"]["event_count"], 2)
            self.assertTrue(
                run["medication_stockout"]["medication_stockout_hooks"][
                    "configured"
                ]
            )
            self.assertEqual(
                run["medication_stockout"]["medication_stockout_hooks"][
                    "invoked"
                ],
                2,
            )
        finally:
            server.shutdown()
            server.server_close()


class TestPumpFailureHooks(unittest.TestCase):
    # Pump-failure hooks: a pump failing or restarting fires
    # the ward's pump_failure_hooks — the same webhook/callback
    # machinery as the NEWS2 hooks — so something outside the
    # ward hears the infusion stop and start again. A callback
    # can use the start to escalate: the patient on that bed is
    # about to drift off their infusion, and the drug will not
    # flow again until the pump restarts.
    PUMP = {
        "drift": {"heart_rate": 0.5},
        "recovery_rate": 1.0,
    }

    def _pump_ward(self, hooks=None):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            infusions=["insulin", None],
            chaos=[
                ChaosEvent(
                    "pump_failure",
                    at=5,
                    duration=55,
                    bed=0,
                    pump=self.PUMP,
                )
            ],
            seed=42,
            pump_failure_hooks=hooks,
        )

    def test_validate_pump_failure_hooks(self):
        hooks = validate_pump_failure_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "pump-failure")
        custom = validate_pump_failure_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "pump-failure")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_pump_failure_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_pump_failure_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_pump_failure_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_pump_failure_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_pump_failure_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_pump_failure_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the pump still fails and
        # restarts, and each event is recorded with no hook
        # invoked.
        ward = self._pump_ward()
        self.assertFalse(ward.pump_failure_hooks.configured)
        for _ in range(70):
            ward.tick()
        summary = ward.pump_failure_summary()
        self.assertEqual(summary["event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("pump_failure_started", 5.0),
                ("pump_failure_ended", 60.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["pump_failure_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["pump_failure"]["event_count"], 2
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._pump_ward({"callback": seen.append})
        self.assertTrue(ward.pump_failure_hooks.configured)
        for _ in range(70):
            ward.tick()
        # Two events over the run: the pump fails at 5 s and
        # restarts at 60 s. The patient drifts in between, but
        # the failure itself fires once on start and once on
        # end, not once a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("pump_failure_started", 5.0),
                ("pump_failure_ended", 60.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "pump_failure_started",
                "t": 5.0,
                "at": 5.0,
                "ends": 60.0,
                "duration": 55,
                "beds": [0],
                "pump": self.PUMP,
            },
        )
        self.assertEqual(end["event"], "pump_failure_ended")
        self.assertEqual(end["t"], 60.0)
        self.assertEqual(end["beds"], [0])
        # Every event records the invocation.
        summary = ward.pump_failure_summary()
        self.assertEqual(summary["event_count"], 2)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["pump_failure_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )

    def test_start_and_end_fire_again_for_a_second_failure(self):
        # Two pump failures on the same bed: the start and the
        # end fire once per failure — the engine tracks each
        # event separately, so the second failure fires again.
        seen = []
        ward = Ward(
            beds=1,
            profiles=["stable"],
            infusions=["insulin"],
            chaos=[
                ChaosEvent(
                    "pump_failure",
                    at=5,
                    duration=10,
                    bed=0,
                    pump=self.PUMP,
                ),
                ChaosEvent(
                    "pump_failure",
                    at=30,
                    duration=10,
                    bed=0,
                    pump=self.PUMP,
                ),
            ],
            seed=42,
            pump_failure_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("pump_failure_started", 5.0),
                ("pump_failure_ended", 15.0),
                ("pump_failure_started", 30.0),
                ("pump_failure_ended", 40.0),
            ],
        )
        self.assertEqual(
            ward.pump_failure_summary()[
                "pump_failure_hooks"
            ],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._pump_ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: pump fails, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        event = ward.pump_failure_summary()["events"][0]
        self.assertEqual(event["event"], "pump_failure_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.pump_failure_summary()[
            "pump_failure_hooks"
        ]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._pump_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(70):
                ward.tick()
            self.assertTrue(ward.pump_failure_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("pump_failure_started", 5.0),
                    ("pump_failure_ended", 60.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "pump_failure_started"][0]
            self.assertEqual(start["pump"], self.PUMP)
            self.assertEqual(start["beds"], [0])
            summary = ward.pump_failure_summary()
            self.assertEqual(
                summary["pump_failure_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_pump_failure_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "pump-failure-hooks.json"
            )
        )
        self.assertTrue(cfg["pump_failure_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["pump_failure_hooks"] = (
                validate_pump_failure_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(70):
                    snap = ward.tick()
            self.assertTrue(ward.pump_failure_hooks.wait(timeout=5))
            # Two events over the run: the pump fails at 5 s
            # and restarts at 60 s. The deliveries run in
            # separate daemon threads, so their arrival order
            # at the stub is not guaranteed — sort by event
            # time before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("pump_failure_started", 5.0, None),
                    ("pump_failure_ended", 60.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["pump_failure"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.pump_failure_summary()
            self.assertEqual(summary["event_count"], 2)
            self.assertEqual(
                summary["pump_failure_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["pump_failure"]["event_count"], 2)
            self.assertTrue(
                run["pump_failure"]["pump_failure_hooks"][
                    "configured"
                ]
            )
            self.assertEqual(
                run["pump_failure"]["pump_failure_hooks"][
                    "invoked"
                ],
                2,
            )
        finally:
            server.shutdown()
            server.server_close()


class TestVentilatorFailureHooks(unittest.TestCase):
    # Ventilator-failure hooks: a ventilator failing or
    # restarting fires the ward's ventilator_failure_hooks —
    # the same webhook/callback machinery as the NEWS2 hooks
    # — so something outside the ward hears the ventilator
    # stop and start again. A callback can use the start to
    # escalate: the patient on that bed is about to drift off
    # ventilatory support, and support will not return until
    # the ventilator restarts.
    VENT = {
        "drift": {"spo2": -0.25, "resp_rate": 0.3},
        "recovery_rate": 0.5,
    }

    def _vent_ward(self, hooks=None):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            ventilators=[True, False],
            chaos=[
                ChaosEvent(
                    "ventilator_failure",
                    at=5,
                    duration=55,
                    bed=0,
                    ventilator=self.VENT,
                )
            ],
            seed=42,
            ventilator_failure_hooks=hooks,
        )

    def test_validate_ventilator_failure_hooks(self):
        hooks = validate_ventilator_failure_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "ventilator-failure")
        custom = validate_ventilator_failure_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "ventilator-failure")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_ventilator_failure_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_ventilator_failure_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_ventilator_failure_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_ventilator_failure_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_ventilator_failure_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_ventilator_failure_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the ventilator still fails and
        # restarts, and each event is recorded with no hook
        # invoked.
        ward = self._vent_ward()
        self.assertFalse(ward.ventilator_failure_hooks.configured)
        for _ in range(70):
            ward.tick()
        summary = ward.ventilator_failure_summary()
        self.assertEqual(summary["event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("ventilator_failure_started", 5.0),
                ("ventilator_failure_ended", 60.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["ventilator_failure_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["ventilator_failure"]["event_count"], 2
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._vent_ward({"callback": seen.append})
        self.assertTrue(ward.ventilator_failure_hooks.configured)
        for _ in range(70):
            ward.tick()
        # Two events over the run: the ventilator fails at 5 s
        # and restarts at 60 s. The patient drifts in between,
        # but the failure itself fires once on start and once
        # on end, not once a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("ventilator_failure_started", 5.0),
                ("ventilator_failure_ended", 60.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "ventilator_failure_started",
                "t": 5.0,
                "at": 5.0,
                "ends": 60.0,
                "duration": 55,
                "beds": [0],
                "ventilator": self.VENT,
            },
        )
        self.assertEqual(end["event"], "ventilator_failure_ended")
        self.assertEqual(end["t"], 60.0)
        self.assertEqual(end["beds"], [0])
        # Every event records the invocation.
        summary = ward.ventilator_failure_summary()
        self.assertEqual(summary["event_count"], 2)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["ventilator_failure_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )

    def test_start_and_end_fire_again_for_a_second_failure(self):
        # Two ventilator failures on the same bed: the start
        # and the end fire once per failure — the engine tracks
        # each event separately, so the second failure fires
        # again.
        seen = []
        ward = Ward(
            beds=1,
            profiles=["stable"],
            ventilators=[True],
            chaos=[
                ChaosEvent(
                    "ventilator_failure",
                    at=5,
                    duration=10,
                    bed=0,
                    ventilator=self.VENT,
                ),
                ChaosEvent(
                    "ventilator_failure",
                    at=30,
                    duration=10,
                    bed=0,
                    ventilator=self.VENT,
                ),
            ],
            seed=42,
            ventilator_failure_hooks={"callback": seen.append},
        )
        for _ in range(45):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("ventilator_failure_started", 5.0),
                ("ventilator_failure_ended", 15.0),
                ("ventilator_failure_started", 30.0),
                ("ventilator_failure_ended", 40.0),
            ],
        )
        self.assertEqual(
            ward.ventilator_failure_summary()[
                "ventilator_failure_hooks"
            ],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._vent_ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: ventilator fails, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        event = ward.ventilator_failure_summary()["events"][0]
        self.assertEqual(event["event"], "ventilator_failure_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.ventilator_failure_summary()[
            "ventilator_failure_hooks"
        ]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._vent_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(70):
                ward.tick()
            self.assertTrue(ward.ventilator_failure_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("ventilator_failure_started", 5.0),
                    ("ventilator_failure_ended", 60.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "ventilator_failure_started"][0]
            self.assertEqual(start["ventilator"], self.VENT)
            self.assertEqual(start["beds"], [0])
            summary = ward.ventilator_failure_summary()
            self.assertEqual(
                summary["ventilator_failure_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_ventilator_failure_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "ventilator-failure-hooks.json"
            )
        )
        self.assertTrue(cfg["ventilator_failure_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["ventilator_failure_hooks"] = (
                validate_ventilator_failure_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(70):
                    snap = ward.tick()
            self.assertTrue(ward.ventilator_failure_hooks.wait(timeout=5))
            # Two events over the run: the ventilator fails at
            # 5 s and restarts at 60 s. The deliveries run in
            # separate daemon threads, so their arrival order
            # at the stub is not guaranteed — sort by event
            # time before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("ventilator_failure_started", 5.0, None),
                    ("ventilator_failure_ended", 60.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["ventilator_failure"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.ventilator_failure_summary()
            self.assertEqual(summary["event_count"], 2)
            self.assertEqual(
                summary["ventilator_failure_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["ventilator_failure"]["event_count"], 2)
            self.assertTrue(
                run["ventilator_failure"]["ventilator_failure_hooks"][
                    "configured"
                ]
            )
            self.assertEqual(
                run["ventilator_failure"]["ventilator_failure_hooks"][
                    "invoked"
                ],
                2,
            )
        finally:
            server.shutdown()
            server.server_close()


class TestLabDelayHooks(unittest.TestCase):
    # Lab-delay hooks: the lab running slow or returning to
    # normal fires the ward's lab_delay_hooks — the same
    # webhook/callback machinery as the NEWS2 hooks — so
    # something outside the ward hears the results are going
    # to be late and when the lab is back to normal. A
    # callback can use the start to warn the discharge
    # planner: the patient on that bed is about to wait on a
    # result that will not be back for hours.
    LAB = {"name": "bloods", "delay_s": 120}

    def _lab_ward(self, hooks=None):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            labs=[
                [{"name": "bloods", "due_at": 30}],
                [{"name": "bloods", "due_at": 30}],
            ],
            chaos=[
                ChaosEvent(
                    "lab_delay",
                    at=5,
                    duration=60,
                    bed=0,
                    lab=self.LAB,
                )
            ],
            discharge_readiness={"stable_window_s": 5},
            seed=42,
            lab_delay_hooks=hooks,
        )

    def test_validate_lab_delay_hooks(self):
        hooks = validate_lab_delay_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "lab-delay")
        custom = validate_lab_delay_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "lab-delay")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_lab_delay_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_lab_delay_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_lab_delay_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_lab_delay_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_lab_delay_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_lab_delay_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the lab still runs slow and
        # returns to normal, and each event is recorded with
        # no hook invoked.
        ward = self._lab_ward()
        self.assertFalse(ward.lab_delay_hooks.configured)
        for _ in range(70):
            ward.tick()
        summary = ward.lab_delay_summary()
        self.assertEqual(summary["event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["events"]
            ],
            [
                ("lab_delay_started", 5.0),
                ("lab_delay_ended", 65.0),
            ],
        )
        for event in summary["events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["lab_delay_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["lab_delay"]["event_count"], 2
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._lab_ward({"callback": seen.append})
        self.assertTrue(ward.lab_delay_hooks.configured)
        for _ in range(70):
            ward.tick()
        # Two events over the run: the lab runs slow from 5 s
        # and is back to normal at 65 s. The result stays
        # delayed in between, but the delay itself fires once
        # on start and once on end, not once a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("lab_delay_started", 5.0),
                ("lab_delay_ended", 65.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "lab_delay_started",
                "t": 5.0,
                "at": 5.0,
                "ends": 65.0,
                "duration": 60,
                "beds": [0],
                "lab": {"name": "bloods", "delay_s": 120.0},
            },
        )
        self.assertEqual(end["event"], "lab_delay_ended")
        self.assertEqual(end["t"], 65.0)
        self.assertEqual(end["beds"], [0])
        # Every event records the invocation.
        summary = ward.lab_delay_summary()
        self.assertEqual(summary["event_count"], 2)
        for event in summary["events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["lab_delay_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )

    def test_start_and_end_fire_again_for_a_second_delay(self):
        # Two lab delays on the same bed: the start and the
        # end fire once per delay — the engine tracks each
        # event separately, so the second delay fires again.
        seen = []
        ward = Ward(
            beds=1,
            profiles=["stable"],
            labs=[[{"name": "bloods", "due_at": 30}]],
            chaos=[
                ChaosEvent(
                    "lab_delay",
                    at=5,
                    duration=10,
                    bed=0,
                    lab=self.LAB,
                ),
                ChaosEvent(
                    "lab_delay",
                    at=40,
                    duration=10,
                    bed=0,
                    lab=self.LAB,
                ),
            ],
            seed=42,
            lab_delay_hooks={"callback": seen.append},
        )
        for _ in range(55):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("lab_delay_started", 5.0),
                ("lab_delay_ended", 15.0),
                ("lab_delay_started", 40.0),
                ("lab_delay_ended", 50.0),
            ],
        )
        self.assertEqual(
            ward.lab_delay_summary()[
                "lab_delay_hooks"
            ],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._lab_ward({"callback": boom})
        for _ in range(5):
            ward.tick()  # t=5: lab runs slow, hook raises
        snap = ward.tick()  # t=6: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        event = ward.lab_delay_summary()["events"][0]
        self.assertEqual(event["event"], "lab_delay_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.lab_delay_summary()[
            "lab_delay_hooks"
        ]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._lab_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(70):
                ward.tick()
            self.assertTrue(ward.lab_delay_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("lab_delay_started", 5.0),
                    ("lab_delay_ended", 65.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "lab_delay_started"][0]
            self.assertEqual(
                start["lab"], {"name": "bloods", "delay_s": 120.0}
            )
            self.assertEqual(start["beds"], [0])
            summary = ward.lab_delay_summary()
            self.assertEqual(
                summary["lab_delay_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_lab_delay_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "lab-delay-hooks.json"
            )
        )
        self.assertTrue(cfg["lab_delay_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["lab_delay_hooks"] = (
                validate_lab_delay_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(70):
                    snap = ward.tick()
            self.assertTrue(ward.lab_delay_hooks.wait(timeout=5))
            # Two events over the run: the lab runs slow from
            # 5 s and is back to normal at 65 s. The deliveries
            # run in separate daemon threads, so their arrival
            # order at the stub is not guaranteed — sort by
            # event time before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("lab_delay_started", 5.0, None),
                    ("lab_delay_ended", 65.0, None),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["lab_delay"]["events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.lab_delay_summary()
            self.assertEqual(summary["event_count"], 2)
            self.assertEqual(
                summary["lab_delay_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the event count and the
            # hook totals from the last tick — but only as of
            # that tick: the snapshot in the file was recorded
            # before the last delivery settled, so delivered is
            # read from the live summary above, not from here.
            run = summarize(path)
            self.assertEqual(run["lab_delay"]["event_count"], 2)
            self.assertTrue(
                run["lab_delay"]["lab_delay_hooks"][
                    "configured"
                ]
            )
            self.assertEqual(
                run["lab_delay"]["lab_delay_hooks"][
                    "invoked"
                ],
                2,
            )
        finally:
            server.shutdown()
            server.server_close()


class TestLabOverdueHooks(unittest.TestCase):
    # Lab-overdue hooks: a result going overdue — past its due
    # time and still not back — or landing after being overdue
    # fires the ward's lab_overdue_hooks — the same
    # webhook/callback machinery as the NEWS2 hooks — so
    # something outside the ward hears a result is already
    # late and when it finally lands. A callback can use the
    # start to chase the lab: the patient on that bed is waiting
    # on a result that should have been back, and the discharge
    # planner is holding their bed until it lands.
    LAB = {"name": "bloods", "delay_s": 120}

    def _lab_ward(self, hooks=None):
        return Ward(
            beds=2,
            profiles=["stable", "stable"],
            labs=[
                [{"name": "bloods", "due_at": 30}],
                [{"name": "bloods", "due_at": 30}],
            ],
            chaos=[
                ChaosEvent(
                    "lab_delay",
                    at=5,
                    duration=60,
                    bed=0,
                    lab=self.LAB,
                )
            ],
            discharge_readiness={"stable_window_s": 5},
            seed=42,
            lab_overdue_hooks=hooks,
        )

    def test_validate_lab_overdue_hooks(self):
        hooks = validate_lab_overdue_hooks(None)
        self.assertIsInstance(hooks, TrendAlertHooks)
        self.assertFalse(hooks.configured)
        self.assertEqual(hooks.kind, "lab-overdue")
        custom = validate_lab_overdue_hooks(
            {"webhook_url": "https://example.invalid/hooks", "timeout_s": 2}
        )
        self.assertTrue(custom.configured)
        self.assertEqual(custom.kind, "lab-overdue")
        self.assertEqual(custom.timeout_s, 2.0)
        seen = []
        append = seen.append
        cb = validate_lab_overdue_hooks({"callback": append})
        self.assertTrue(cb.configured)
        self.assertIs(cb.callback, append)
        with self.assertRaises(ValueError):
            validate_lab_overdue_hooks(
                {"webhook_url": "ftp://x/hooks"}
            )
        with self.assertRaises(ValueError):
            validate_lab_overdue_hooks({"callback": "not callable"})
        with self.assertRaises(ValueError):
            validate_lab_overdue_hooks({"timeout_s": 0})
        with self.assertRaises(ValueError):
            validate_lab_overdue_hooks({"url": "http://x/hooks"})
        with self.assertRaises(ValueError):
            validate_lab_overdue_hooks("http://x/hooks")

    def test_hooks_off_by_default(self):
        # No hooks configured: the result still goes overdue
        # at 30 s and lands 120 s late at 150 s, and each
        # transition is recorded with no hook invoked.
        ward = self._lab_ward()
        self.assertFalse(ward.lab_overdue_hooks.configured)
        for _ in range(160):
            ward.tick()
        summary = ward.lab_delay_summary()
        self.assertEqual(summary["lab_overdue_event_count"], 2)
        self.assertEqual(
            [
                (e["event"], e["t"])
                for e in summary["lab_overdue_events"]
            ],
            [
                ("lab_overdue_started", 30.0),
                ("lab_overdue_ended", 150.0),
            ],
        )
        for event in summary["lab_overdue_events"]:
            self.assertFalse(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_retries"], 0)
            self.assertEqual(
                event["hook_final_status"], "not_invoked"
            )
        self.assertEqual(
            summary["lab_overdue_hooks"],
            {"configured": False, "invoked": 0, "failed": 0, "retries": 0, "delivered": 0},
        )
        self.assertEqual(
            ward.snapshot()["lab_delay"]["lab_overdue_event_count"],
            2,
        )

    def test_callback_hook_fires_for_start_and_end(self):
        seen = []
        ward = self._lab_ward({"callback": seen.append})
        self.assertTrue(ward.lab_overdue_hooks.configured)
        for _ in range(160):
            ward.tick()
        # Two events over the run: bed 0's bloods go overdue
        # at 30 s and land at 150 s. The result stays overdue
        # in between, but the episode fires once on going
        # overdue and once on landing, not once a tick.
        self.assertEqual(
            [(p["event"], p["t"]) for p in seen],
            [
                ("lab_overdue_started", 30.0),
                ("lab_overdue_ended", 150.0),
            ],
        )
        start, end = seen
        self.assertEqual(
            {k: v for k, v in start.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "lab_overdue_started",
                "t": 30.0,
                "bed": 0,
                "name": "bloods",
                "due_at": 30.0,
                "land_t": 150.0,
                "delayed_s": 120.0,
                "result_t": None,
                "overdue_raised_t": 30.0,
                "overdue_cleared_t": None,
            },
        )
        self.assertEqual(
            {k: v for k, v in end.items() if k != "hook_retries"
             and k != "hook_final_status"},
            {
                "event": "lab_overdue_ended",
                "t": 150.0,
                "bed": 0,
                "name": "bloods",
                "due_at": 30.0,
                "land_t": 150.0,
                "delayed_s": 120.0,
                "result_t": 150.0,
                "overdue_raised_t": 30.0,
                "overdue_cleared_t": 150.0,
            },
        )
        # Every event records the invocation.
        summary = ward.lab_delay_summary()
        self.assertEqual(summary["lab_overdue_event_count"], 2)
        for event in summary["lab_overdue_events"]:
            self.assertTrue(event["hook_invoked"])
            self.assertEqual(event["hook_errors"], [])
            self.assertEqual(event["hook_final_status"], "delivered")
        self.assertEqual(
            summary["lab_overdue_hooks"],
            {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
        )

    def test_start_and_end_fire_again_for_a_second_overdue(self):
        # Two results on the same bed go overdue: the start
        # and the end fire once per result — the transitions
        # are per result, so the second result fires again
        # even while the first is still overdue.
        seen = []
        ward = Ward(
            beds=1,
            profiles=["stable"],
            labs=[
                [
                    {"name": "bloods", "due_at": 30},
                    {"name": "troponin", "due_at": 60},
                ]
            ],
            chaos=[
                ChaosEvent(
                    "lab_delay",
                    at=5,
                    duration=60,
                    bed=0,
                    lab=self.LAB,
                ),
                ChaosEvent(
                    "lab_delay",
                    at=5,
                    duration=60,
                    bed=0,
                    lab={"name": "troponin", "delay_s": 30},
                ),
            ],
            seed=42,
            lab_overdue_hooks={"callback": seen.append},
        )
        for _ in range(160):
            ward.tick()
        self.assertEqual(
            [(p["event"], p["t"], p["name"]) for p in seen],
            [
                ("lab_overdue_started", 30.0, "bloods"),
                ("lab_overdue_started", 60.0, "troponin"),
                ("lab_overdue_ended", 90.0, "troponin"),
                ("lab_overdue_ended", 150.0, "bloods"),
            ],
        )
        self.assertEqual(
            ward.lab_delay_summary()[
                "lab_overdue_hooks"
            ],
            {"configured": True, "invoked": 4, "failed": 0, "retries": 0, "delivered": 4},
        )

    def test_callback_failure_is_not_fatal(self):
        def boom(payload):
            raise ValueError("pager is down")

        ward = self._lab_ward({"callback": boom})
        for _ in range(30):
            ward.tick()  # t=30: bloods go overdue, hook raises
        snap = ward.tick()  # t=31: the tick still completes
        self.assertTrue(snap["beds"][0]["online"])
        event = ward.lab_delay_summary()["lab_overdue_events"][0]
        self.assertEqual(event["event"], "lab_overdue_started")
        self.assertTrue(event["hook_invoked"])
        self.assertEqual(event["hook_errors"], ["pager is down"])
        self.assertEqual(event["hook_final_status"], "failed")
        summary = ward.lab_delay_summary()[
            "lab_overdue_hooks"
        ]
        self.assertEqual(summary["invoked"], 1)
        self.assertEqual(summary["failed"], 1)

    def test_webhook_posts_to_stub_server(self):
        server, port, received = capture_server()
        try:
            ward = self._lab_ward(
                {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
            )
            for _ in range(160):
                ward.tick()
            self.assertTrue(ward.lab_overdue_hooks.wait(timeout=5))
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [(p["event"], p["t"]) for p in payloads],
                [
                    ("lab_overdue_started", 30.0),
                    ("lab_overdue_ended", 150.0),
                ],
            )
            path, content_type, body = received[0]
            self.assertEqual(path, "/hooks")
            self.assertEqual(content_type, "application/json")
            start = [p for p in payloads if p["event"] == "lab_overdue_started"][0]
            self.assertEqual(start["bed"], 0)
            self.assertEqual(start["name"], "bloods")
            self.assertEqual(start["due_at"], 30.0)
            self.assertEqual(start["land_t"], 150.0)
            summary = ward.lab_delay_summary()
            self.assertEqual(
                summary["lab_overdue_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
        finally:
            server.shutdown()
            server.server_close()

    def test_scenario_lab_overdue_hooks(self):
        cfg = load_scenario(
            os.path.join(
                HERE, "..", "scenarios", "lab-overdue-hooks.json"
            )
        )
        self.assertTrue(cfg["lab_overdue_hooks"].configured)
        server, port, received = capture_server()
        path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
        try:
            # The scenario's URL is a placeholder; point it at
            # the stub server for this run.
            cfg["lab_overdue_hooks"] = (
                validate_lab_overdue_hooks(
                    {"webhook_url": "http://127.0.0.1:%d/hooks" % port}
                )
            )
            ward = build_ward(cfg, seed=42)
            with Recorder(path, ward.beds, ward.rate_hz, seed=42) as rec:
                ward.recorder = rec
                for _ in range(160):
                    snap = ward.tick()
            self.assertTrue(ward.lab_overdue_hooks.wait(timeout=5))
            # Two events over the run: bed 0's bloods go
            # overdue at 30 s and land at 150 s. The deliveries
            # run in separate daemon threads, so their arrival
            # order at the stub is not guaranteed — sort by
            # event time before asserting.
            self.assertEqual(len(received), 2)
            payloads = sorted(
                (json.loads(r[2]) for r in received),
                key=lambda p: p["t"],
            )
            self.assertEqual(
                [
                    (p["event"], p["t"], p.get("bed"))
                    for p in payloads
                ],
                [
                    ("lab_overdue_started", 30.0, 0),
                    ("lab_overdue_ended", 150.0, 0),
                ],
            )
            # Every event records that its hook was invoked.
            for event in snap["lab_delay"]["lab_overdue_events"]:
                self.assertTrue(event["hook_invoked"])
            summary = ward.lab_delay_summary()
            self.assertEqual(summary["lab_overdue_event_count"], 2)
            self.assertEqual(
                summary["lab_overdue_hooks"],
                {"configured": True, "invoked": 2, "failed": 0, "retries": 0, "delivered": 2},
            )
            # The run summary carries the overdue event count
            # and the hook totals from the last tick — but only
            # as of that tick: the snapshot in the file was
            # recorded before the last delivery settled, so
            # delivered is read from the live summary above,
            # not from here.
            run = summarize(path)
            self.assertEqual(
                run["lab_delay"]["lab_overdue_event_count"], 2
            )
            self.assertTrue(
                run["lab_delay"]["lab_overdue_hooks"][
                    "configured"
                ]
            )
            self.assertEqual(
                run["lab_delay"]["lab_overdue_hooks"][
                    "invoked"
                ],
                2,
            )
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
