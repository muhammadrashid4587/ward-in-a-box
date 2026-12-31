"""HTTP endpoint streaming ward vitals as JSON lines (stdlib only)."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .websocket import (
    OP_BINARY,
    OP_CLOSE,
    OP_CONTINUATION,
    OP_PING,
    OP_PONG,
    OP_TEXT,
    accept_key,
    encode_frame,
    read_frame,
)


def make_handler(ward):
    class WardHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):  # keep stdout clean
            pass

        def _send_json(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            # The path is matched without its query string, so
            # /news2/history?bed=3 routes like /news2/history.
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)
            if path == "/health":
                self._send_json(
                    200,
                    {
                        "status": "partitioned" if ward.partitioned else "ok",
                        "beds": ward.beds,
                    },
                )
            elif path == "/snapshot":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                snap = ward.snapshot()
                if snap is None:
                    snap = ward.tick()
                self._send_json(200, snap)
            elif path == "/alarms":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.alarm_summary())
            elif path == "/turnover":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.turnover_summary())
            elif path == "/staffing":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.staffing_summary())
            elif path == "/meds":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.meds_summary())
            elif path == "/triage":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.triage_summary())
            elif path == "/arrivals":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.arrivals_summary())
            elif path == "/discharge":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.discharge_summary())
            elif path == "/discharge-readiness":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.readiness_summary())
            elif path == "/discharge-priority":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.discharge_priority_summary())
            elif path == "/news2":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.early_warning_summary())
            elif path == "/news2/history":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                raw = query.get("bed", [None])[0]
                if raw is None:
                    self._send_json(200, ward.news2_history_summary())
                    return
                try:
                    bed_id = int(raw)
                except ValueError:
                    self._send_json(400, {"error": "bed must be an integer"})
                    return
                try:
                    self._send_json(
                        200, ward.news2_history_summary(bed_id)
                    )
                except ValueError:
                    self._send_json(404, {"error": "no bed %s" % raw})
            elif path == "/sensor-drift":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.sensor_drift_summary())
            elif path == "/bed-blocker":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.bed_blocker_summary())
            elif path == "/oxygen-outage":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.oxygen_outage_summary())
            elif path == "/power-outage":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.power_outage_summary())
            elif path == "/network-outage":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.network_outage_summary())
            elif path == "/medication-stockout":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.medication_stockout_summary())
            elif path == "/pump-failure":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.pump_failure_summary())
            elif path == "/lab-delay":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.lab_delay_summary())
            elif path == "/ventilator-failure":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.ventilator_failure_summary())
            elif path == "/dialysis-failure":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.dialysis_failure_summary())
            elif path == "/cardiac-arrest":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.cardiac_arrest_summary())
            elif path == "/sepsis":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.sepsis_summary())
            elif path == "/anaphylaxis":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.anaphylaxis_summary())
            elif path == "/hemorrhage":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.hemorrhage_summary())
            elif path == "/cold-exposure":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200, ward.cold_exposure_summary()
                )
            elif path == "/heat-exposure":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200, ward.heat_exposure_summary()
                )
            elif path == "/smoke-inhalation":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200, ward.smoke_inhalation_summary()
                )
            elif path == "/opioid-overdose":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200, ward.opioid_overdose_summary()
                )
            elif path == "/pulmonary-embolism":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200, ward.pulmonary_embolism_summary()
                )
            elif path == "/stroke":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.stroke_summary())
            elif path == "/hypoglycemia":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200, ward.hypoglycemia_summary()
                )
            elif path == "/hyperkalemia":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200, ward.hyperkalemia_summary()
                )
            elif path == "/status-epilepticus":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200, ward.status_epilepticus_summary()
                )
            elif path == "/diabetic-ketoacidosis":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.diabetic_ketoacidosis_summary(),
                )
            elif path == "/thyroid-storm":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200, ward.thyroid_storm_summary()
                )
            elif path == "/malignant-hyperthermia":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.malignant_hyperthermia_summary(),
                )
            elif path == "/tension-pneumothorax":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.tension_pneumothorax_summary(),
                )
            elif path == "/adrenal-crisis":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.adrenal_crisis_summary(),
                )
            elif path == "/cardiogenic-shock":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.cardiogenic_shock_summary(),
                )
            elif path == "/pericardial-tamponade":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.pericardial_tamponade_summary(),
                )
            elif path == "/asthma-exacerbation":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.asthma_exacerbation_summary(),
                )
            elif path == "/serotonin-syndrome":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.serotonin_syndrome_summary(),
                )
            elif path == "/myocardial-infarction":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.myocardial_infarction_summary(),
                )
            elif path == "/aortic-dissection":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.aortic_dissection_summary(),
                )
            elif path == "/carbon-monoxide-poisoning":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.carbon_monoxide_poisoning_summary(),
                )
            elif path == "/bacterial-meningitis":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.bacterial_meningitis_summary(),
                )
            elif path == "/acute-pancreatitis":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.acute_pancreatitis_summary(),
                )
            elif path == "/acute-cholecystitis":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.acute_cholecystitis_summary(),
                )
            elif path == "/acute-appendicitis":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.acute_appendicitis_summary(),
                )
            elif path == "/acute-diverticulitis":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.acute_diverticulitis_summary(),
                )
            elif path == "/pyelonephritis":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.pyelonephritis_summary(),
                )
            elif path == "/acute-pneumonia":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.acute_pneumonia_summary(),
                )
            elif path == "/copd-exacerbation":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.copd_exacerbation_summary(),
                )
            elif path == "/acute-heart-failure":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.acute_heart_failure_summary(),
                )
            elif path == "/alcohol-withdrawal":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.alcohol_withdrawal_summary(),
                )
            elif path == "/bowel-obstruction":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.bowel_obstruction_summary(),
                )
            elif path == "/acute-kidney-injury":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.acute_kidney_injury_summary(),
                )
            elif path == "/acute-liver-failure":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.acute_liver_failure_summary(),
                )
            elif path == "/necrotizing-fasciitis":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.necrotizing_fasciitis_summary(),
                )
            elif path == "/toxic-shock-syndrome":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.toxic_shock_syndrome_summary(),
                )
            elif path == "/myxedema-coma":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.myxedema_coma_summary(),
                )
            elif path == "/acute-respiratory-distress-syndrome":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.acute_respiratory_distress_syndrome_summary(),
                )
            elif path == "/hypertensive-emergency":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.hypertensive_emergency_summary(),
                )
            elif path == "/neuroleptic-malignant-syndrome":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.neuroleptic_malignant_syndrome_summary(),
                )
            elif path == "/acute-mesenteric-ischemia":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.acute_mesenteric_ischemia_summary(),
                )
            elif path == "/acute-cholangitis":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.acute_cholangitis_summary(),
                )
            elif path == "/hemolytic-transfusion-reaction":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.hemolytic_transfusion_reaction_summary(),
                )
            elif path == "/rhabdomyolysis":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(
                    200,
                    ward.rhabdomyolysis_summary(),
                )
            elif path == "/partition":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.partition_summary())
            elif path == "/dropout":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.dropout_summary())
            elif path == "/stale":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self._send_json(200, ward.stale_summary())
            elif path == "/alarm-storm":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                raw_bed = query.get("bed", [None])[0]
                raw_shift = query.get("shift", [None])[0]
                if raw_bed is None and raw_shift is None:
                    self._send_json(200, ward.alarm_storm_summary())
                    return
                if raw_shift is not None and raw_shift not in (
                    "day",
                    "night",
                ):
                    self._send_json(
                        400,
                        {"error": "shift must be day or night"},
                    )
                    return
                if raw_bed is not None:
                    try:
                        bed_id = int(raw_bed)
                    except ValueError:
                        self._send_json(
                            400, {"error": "bed must be an integer"}
                        )
                        return
                    try:
                        self._send_json(
                            200,
                            ward.alarm_storm_summary(
                                bed_id, shift=raw_shift
                            ),
                        )
                    except ValueError:
                        self._send_json(
                            404, {"error": "no bed %s" % raw_bed}
                        )
                    return
                self._send_json(
                    200,
                    ward.alarm_storm_summary(shift=raw_shift),
                )
            elif path == "/stream":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson")
                self.end_headers()
                try:
                    while True:
                        snap = ward.tick()
                        self.wfile.write((json.dumps(snap) + "\n").encode())
                        self.wfile.flush()
                        time.sleep(1.0 / ward.rate_hz)
                except (BrokenPipeError, ConnectionResetError):
                    pass
            elif path == "/ws":
                if ward.partitioned:
                    self._send_json(503, {"error": "partitioned"})
                    return
                key = self.headers.get("Sec-WebSocket-Key")
                upgrade = (self.headers.get("Upgrade") or "").lower()
                connection = (self.headers.get("Connection") or "").lower()
                if not key or upgrade != "websocket" or "upgrade" not in connection:
                    self._send_json(400, {"error": "expected a WebSocket upgrade"})
                    return
                self.send_response(101, "Switching Protocols")
                self.send_header("Upgrade", "websocket")
                self.send_header("Connection", "Upgrade")
                self.send_header("Sec-WebSocket-Accept", accept_key(key))
                self.end_headers()
                self._ws_loop(ward)
                self.close_connection = True
            else:
                self._send_json(404, {"error": "not found"})

        def _ws_loop(self, ward):
            """Stream one ward tick per text frame until the client closes.

            A reader thread handles client frames (ping/pong, close,
            fragmented messages); this thread sends the ticks. Writes share
            one lock so a pong and a tick frame can never interleave.
            """
            stop = threading.Event()
            write_lock = threading.Lock()

            def send(opcode, payload):
                with write_lock:
                    self.wfile.write(encode_frame(payload, opcode))
                    self.wfile.flush()

            def reader():
                try:
                    message = bytearray()
                    while not stop.is_set():
                        fin, opcode, payload = read_frame(self.rfile)
                        if opcode is None:  # clean EOF
                            break
                        if opcode == OP_CLOSE:
                            try:
                                send(OP_CLOSE, payload)
                            except OSError:
                                pass
                            break
                        if opcode == OP_PING:
                            send(OP_PONG, payload)
                            continue
                        if opcode == OP_PONG:
                            continue
                        if opcode in (OP_TEXT, OP_BINARY):
                            message = bytearray(payload)
                        elif opcode == OP_CONTINUATION:
                            message += payload
                        else:
                            continue
                        if fin:
                            # Client messages are accepted and ignored for
                            # now; the ward pushes ticks, it takes no input.
                            message = bytearray()
                except (OSError, ConnectionError):
                    pass
                finally:
                    stop.set()

            threading.Thread(target=reader, daemon=True).start()
            try:
                while not stop.is_set():
                    snap = ward.tick()
                    msg = {
                        "t": snap["t"],
                        "beds": snap["beds"],
                        "alarms": ward.alarm_summary(),
                        "staffing": ward.staffing_summary(),
                        "meds": ward.meds_summary(),
                        "triage": ward.triage_summary(),
                        "arrivals": ward.arrivals_summary(),
                        "discharge": ward.discharge_summary(),
                        "discharge_readiness": ward.readiness_summary(),
                        "discharge_priority": (
                            ward.discharge_priority_summary()
                        ),
                        "early_warning": ward.early_warning_summary(),
                        "sensor_drift": ward.sensor_drift_summary(),
                        "bed_blocker": ward.bed_blocker_summary(),
                        "oxygen_outage": ward.oxygen_outage_summary(),
                        "power_outage": ward.power_outage_summary(),
                        "network_outage": ward.network_outage_summary(),
                        "medication_stockout": (
                            ward.medication_stockout_summary()
                        ),
                        "pump_failure": ward.pump_failure_summary(),
                        "lab_delay": ward.lab_delay_summary(),
                        "ventilator_failure": (
                            ward.ventilator_failure_summary()
                        ),
                        "dialysis_failure": (
                            ward.dialysis_failure_summary()
                        ),
                        "cardiac_arrest": (
                            ward.cardiac_arrest_summary()
                        ),
                        "sepsis": ward.sepsis_summary(),
                        "anaphylaxis": ward.anaphylaxis_summary(),
                        "hemorrhage": ward.hemorrhage_summary(),
                        "cold_exposure": (
                            ward.cold_exposure_summary()
                        ),
                        "heat_exposure": (
                            ward.heat_exposure_summary()
                        ),
                        "smoke_inhalation": (
                            ward.smoke_inhalation_summary()
                        ),
                        "opioid_overdose": (
                            ward.opioid_overdose_summary()
                        ),
                        "pulmonary_embolism": (
                            ward.pulmonary_embolism_summary()
                        ),
                        "stroke": ward.stroke_summary(),
                        "hypoglycemia": (
                            ward.hypoglycemia_summary()
                        ),
                        "hyperkalemia": (
                            ward.hyperkalemia_summary()
                        ),
                        "status_epilepticus": (
                            ward.status_epilepticus_summary()
                        ),
                        "diabetic_ketoacidosis": (
                            ward.diabetic_ketoacidosis_summary()
                        ),
                        "thyroid_storm": (
                            ward.thyroid_storm_summary()
                        ),
                        "malignant_hyperthermia": (
                            ward.malignant_hyperthermia_summary()
                        ),
                        "tension_pneumothorax": (
                            ward.tension_pneumothorax_summary()
                        ),
                        "adrenal_crisis": (
                            ward.adrenal_crisis_summary()
                        ),
                        "cardiogenic_shock": (
                            ward.cardiogenic_shock_summary()
                        ),
                        "pericardial_tamponade": (
                            ward.pericardial_tamponade_summary()
                        ),
                        "asthma_exacerbation": (
                            ward.asthma_exacerbation_summary()
                        ),
                        "serotonin_syndrome": (
                            ward.serotonin_syndrome_summary()
                        ),
                        "myocardial_infarction": (
                            ward.myocardial_infarction_summary()
                        ),
                        "aortic_dissection": (
                            ward.aortic_dissection_summary()
                        ),
                        "carbon_monoxide_poisoning": (
                            ward.carbon_monoxide_poisoning_summary()
                        ),
                        "bacterial_meningitis": (
                            ward.bacterial_meningitis_summary()
                        ),
                        "acute_pancreatitis": (
                            ward.acute_pancreatitis_summary()
                        ),
                        "acute_cholecystitis": (
                            ward.acute_cholecystitis_summary()
                        ),
                        "acute_appendicitis": (
                            ward.acute_appendicitis_summary()
                        ),
                        "acute_diverticulitis": (
                            ward.acute_diverticulitis_summary()
                        ),
                        "pyelonephritis": (
                            ward.pyelonephritis_summary()
                        ),
                        "acute_pneumonia": (
                            ward.acute_pneumonia_summary()
                        ),
                        "copd_exacerbation": (
                            ward.copd_exacerbation_summary()
                        ),
                        "acute_heart_failure": (
                            ward.acute_heart_failure_summary()
                        ),
                        "alcohol_withdrawal": (
                            ward.alcohol_withdrawal_summary()
                        ),
                        "bowel_obstruction": (
                            ward.bowel_obstruction_summary()
                        ),
                        "acute_kidney_injury": (
                            ward.acute_kidney_injury_summary()
                        ),
                        "acute_liver_failure": (
                            ward.acute_liver_failure_summary()
                        ),
                        "necrotizing_fasciitis": (
                            ward.necrotizing_fasciitis_summary()
                        ),
                        "toxic_shock_syndrome": (
                            ward.toxic_shock_syndrome_summary()
                        ),
                        "myxedema_coma": (
                            ward.myxedema_coma_summary()
                        ),
                        "acute_respiratory_distress_syndrome": (
                            ward.acute_respiratory_distress_syndrome_summary()
                        ),
                        "hypertensive_emergency": (
                            ward.hypertensive_emergency_summary()
                        ),
                        "neuroleptic_malignant_syndrome": (
                            ward.neuroleptic_malignant_syndrome_summary()
                        ),
                        "acute_mesenteric_ischemia": (
                            ward.acute_mesenteric_ischemia_summary()
                        ),
                        "acute_cholangitis": (
                            ward.acute_cholangitis_summary()
                        ),
                        "hemolytic_transfusion_reaction": (
                            ward.hemolytic_transfusion_reaction_summary()
                        ),
                        "rhabdomyolysis": (
                            ward.rhabdomyolysis_summary()
                        ),
                        "partition": ward.partition_summary(),
                        "dropout": ward.dropout_summary(),
                        "stale": ward.stale_summary(),
                        "alarm_storm": ward.alarm_storm_summary(),
                    }
                    send(OP_TEXT, json.dumps(msg))
                    stop.wait(1.0 / ward.rate_hz)
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                stop.set()

    return WardHandler


def serve(ward, host="127.0.0.1", port=8080):
    """Serve the ward until Ctrl-C. The ward ticks inside /stream."""
    server = ThreadingHTTPServer((host, port), make_handler(ward))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
