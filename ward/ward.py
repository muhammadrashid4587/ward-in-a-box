"""The ward: N beds, each with a monitor, plus a chaos engine."""

import random
import threading
import time
from collections import deque

from .alert_hooks import (
    validate_alarm_storm_hooks,
    validate_bed_blocker_hooks,
    validate_boarding_full_hooks,
    validate_discharge_priority_hooks,
    validate_discharge_readiness_hooks,
    validate_dropout_hooks,
    validate_escalation_hooks,
    validate_medication_stockout_hooks,
    validate_missed_dose_hooks,
    validate_lab_delay_hooks,
    validate_lab_overdue_hooks,
    validate_network_outage_hooks,
    validate_oxygen_outage_hooks,
    validate_partition_hooks,
    validate_power_outage_hooks,
    validate_pump_failure_hooks,
    validate_sensor_drift_hooks,
    validate_sepsis_hooks,
    validate_anaphylaxis_hooks,
    validate_hemorrhage_hooks,
    validate_cold_exposure_hooks,
    validate_heat_exposure_hooks,
    validate_smoke_inhalation_hooks,
    validate_opioid_overdose_hooks,
    validate_pulmonary_embolism_hooks,
    validate_stroke_hooks,
    validate_hypoglycemia_hooks,
    validate_hyperkalemia_hooks,
    validate_status_epilepticus_hooks,
    validate_diabetic_ketoacidosis_hooks,
    validate_thyroid_storm_hooks,
    validate_malignant_hyperthermia_hooks,
    validate_tension_pneumothorax_hooks,
    validate_adrenal_crisis_hooks,
    validate_cardiogenic_shock_hooks,
    validate_pericardial_tamponade_hooks,
    validate_asthma_exacerbation_hooks,
    validate_serotonin_syndrome_hooks,
    validate_myocardial_infarction_hooks,
    validate_aortic_dissection_hooks,
    validate_carbon_monoxide_poisoning_hooks,
    validate_bacterial_meningitis_hooks,
    validate_acute_pancreatitis_hooks,
    validate_acute_cholecystitis_hooks,
    validate_acute_appendicitis_hooks,
    validate_acute_diverticulitis_hooks,
    validate_pyelonephritis_hooks,
    validate_acute_pneumonia_hooks,
    validate_copd_exacerbation_hooks,
    validate_acute_heart_failure_hooks,
    validate_alcohol_withdrawal_hooks,
    validate_bowel_obstruction_hooks,
    validate_acute_kidney_injury_hooks,
    validate_rhabdomyolysis_hooks,
    validate_acute_liver_failure_hooks,
    validate_necrotizing_fasciitis_hooks,
    validate_toxic_shock_syndrome_hooks,
    validate_myxedema_coma_hooks,
    validate_acute_respiratory_distress_syndrome_hooks,
    validate_hypertensive_emergency_hooks,
    validate_neuroleptic_malignant_syndrome_hooks,
    validate_acute_mesenteric_ischemia_hooks,
    validate_acute_cholangitis_hooks,
    validate_hemolytic_transfusion_reaction_hooks,
    validate_staff_shortage_hooks,
    validate_stale_hooks,
    validate_trend_alert_hooks,
    validate_ventilator_failure_hooks,
    validate_dialysis_failure_hooks,
    validate_cardiac_arrest_hooks,
    validate_wait_time_hooks,
)
from .chaos import ChaosEngine
from .discharge import DischargePlanner
from .escalation import (
    StaffingEscalation,
    validate_news2_staffing_escalation,
)
from .monitor import Monitor
from .news2 import (
    validate_consciousness,
    validate_consciousness_dynamics,
    validate_news2_trend,
)
from .readiness import DischargeReadiness
from .staffing import Staffing
from .timeline import Timeline
from .triage import TriageQueue
from .vitals import PROFILES, validate_acuity

# Default patient mix when a scenario does not name profiles.
DEFAULT_PROFILES = ["stable", "stable", "stable", "tachycardic", "hypoxic", "febrile"]


# Alarm-storm detection: how a burst of alarms is recognised as
# a storm. A storm starts the tick the ward has raised at least
# ``threshold`` alarms inside the trailing ``window_s`` seconds,
# and ends the tick the count inside that window falls back below
# the threshold. Defaults: 10 alarms within 60 seconds — a burst
# a real ward would page about, while a quiet ward stays quiet.
# ``slowest_bed_alert_threshold_s`` is the mean time to ack, in
# seconds, past which a bed counts as falling behind: when a
# bed's mean time to clear a storm's alarms across the storms it
# fully cleared crosses it, the bed is listed in
# ``slowest_bed_alerts``. Null (the default) turns the alert off.
# ``slowest_bed_alert_threshold_s_by_shift`` sets that threshold
# per shift — day, then night — for the per-shift alerts in
# ``slowest_bed_alerts_by_shift``: a shift set here is judged
# against its own threshold, so nights, with a thinner roster,
# can have a higher mean-ack threshold than days before a bed
# pages. A shift left null falls back to
# ``slowest_bed_alert_threshold_s``, so setting only one shift
# leaves the other on the ward-wide threshold; null for both
# shifts (the default) means the per-shift alerts use the
# ward-wide threshold, and with that null too they stay off.
# ``slowest_bed_alert_threshold_s_by_bed`` sets that threshold
# per bed — bed numbers as keys, a number above 0 or null —
# for the ward-wide alerts in ``slowest_bed_alerts``: a bed
# set here is judged against its own threshold, so a bed
# that always runs slow — a side room, say — gets its own
# threshold instead of paging the whole ward. A bed left
# null, or left out, falls back to
# ``slowest_bed_alert_threshold_s``, and a per-bed threshold
# alone, with the ward-wide threshold off, still pages its
# bed. A per-bed threshold also wins over a per-shift one
# for that bed's per-shift alerts, because the bed is the
# most specific thing to judge.
# ``slowest_bed_alert_threshold_s_by_bed_and_shift`` sets
# that threshold per bed per shift — bed numbers as keys,
# each a dict with ``day`` and/or ``night``, each a number
# above 0 or null — for the per-shift alerts in
# ``slowest_bed_alerts_by_shift``: a bed set here is judged
# against its own threshold on that shift, so a bed that
# runs slow only at night gets a higher threshold there
# while days still page it on the ward-wide one. A shift
# left null, or left out, falls back to the bed's own
# per-bed threshold where one is set, else that shift's
# per-shift threshold, else the ward-wide threshold, and a
# per-bed-per-shift threshold alone, with the ward-wide,
# per-shift, and per-bed thresholds all off, still pages
# that bed on that shift. The ward-wide alerts have no
# shift to judge by, so they never use a
# per-bed-per-shift threshold — a bed's ward-wide alert
# still uses its per-bed threshold, else the ward-wide
# one — and a bed can alert ward-wide while staying quiet
# on the shift its per-bed-per-shift threshold covers.
DEFAULT_ALARM_STORM = {
    "threshold": 10,
    "window_s": 60.0,
    "slowest_bed_alert_threshold_s": None,
    "slowest_bed_alert_threshold_s_by_shift": {
        "day": None,
        "night": None,
    },
    "slowest_bed_alert_threshold_s_by_bed": {},
    "slowest_bed_alert_threshold_s_by_bed_and_shift": {},
}


def validate_alarm_storm(value):
    """Normalize an alarm-storm detection config.

    None means the defaults; a dict may set ``threshold`` (alarms
    raised inside the window that start a storm, an int of at
    least 1), ``window_s`` (seconds of trailing alarm history
    the count looks at, a number above 0),
    ``slowest_bed_alert_threshold_s`` (mean seconds to ack past
    which a bed counts as falling behind, a number above 0, or
    null to turn the alert off),
    ``slowest_bed_alert_threshold_s_by_shift`` (a dict with
    ``day`` and/or ``night`` keys, each a number above 0 or
    null — the slowest-bed threshold for that shift's
    per-shift alerts, falling back to
    ``slowest_bed_alert_threshold_s`` where null), and
    ``slowest_bed_alert_threshold_s_by_bed`` (a dict with
    bed numbers as keys — ints, or strings holding an int,
    as JSON gives — each a number above 0 or null: the
    slowest-bed threshold for that bed's ward-wide alert,
    falling back to ``slowest_bed_alert_threshold_s``
    where null or left out, and winning over the
    per-shift threshold for that bed's per-shift alerts),
    and
    ``slowest_bed_alert_threshold_s_by_bed_and_shift`` (a
    dict with bed numbers as keys — ints, or strings
    holding an int, as JSON gives — each a dict with
    ``day`` and/or ``night`` keys, each a number above 0
    or null: the slowest-bed threshold for that bed on
    that shift's per-shift alert, falling back to the
    bed's own per-bed threshold where null or left out,
    then that shift's per-shift threshold, then
    ``slowest_bed_alert_threshold_s``, and winning over
    the per-bed and per-shift thresholds for that bed on
    that shift; the ward-wide alerts never use it, having
    no shift to judge by).
    Bed numbers must be 0..63. Returns the normalized dict,
    with the per-bed keys as ints, and the per-bed-per-shift
    keys as ints with ``day``/``night`` keys filled in.
    """
    if value is None:
        out = dict(DEFAULT_ALARM_STORM)
        out["slowest_bed_alert_threshold_s_by_shift"] = dict(
            DEFAULT_ALARM_STORM[
                "slowest_bed_alert_threshold_s_by_shift"
            ]
        )
        out["slowest_bed_alert_threshold_s_by_bed"] = dict(
            DEFAULT_ALARM_STORM[
                "slowest_bed_alert_threshold_s_by_bed"
            ]
        )
        out[
            "slowest_bed_alert_threshold_s_by_bed_and_shift"
        ] = dict(
            DEFAULT_ALARM_STORM[
                "slowest_bed_alert_threshold_s_by_bed_and_shift"
            ]
        )
        return out
    if not isinstance(value, dict):
        raise ValueError(
            "alarm_storm must be a dict, got %r" % (value,)
        )
    unknown = sorted(set(value) - set(DEFAULT_ALARM_STORM))
    if unknown:
        raise ValueError(
            "alarm_storm has unknown keys: %s" % ", ".join(unknown)
        )
    out = dict(DEFAULT_ALARM_STORM)
    out["slowest_bed_alert_threshold_s_by_shift"] = dict(
        DEFAULT_ALARM_STORM[
            "slowest_bed_alert_threshold_s_by_shift"
        ]
    )
    out["slowest_bed_alert_threshold_s_by_bed"] = dict(
        DEFAULT_ALARM_STORM[
            "slowest_bed_alert_threshold_s_by_bed"
        ]
    )
    out["slowest_bed_alert_threshold_s_by_bed_and_shift"] = (
        dict(
            DEFAULT_ALARM_STORM[
                "slowest_bed_alert_threshold_s_by_bed_and_shift"
            ]
        )
    )
    for key, threshold in value.items():
        if key == "threshold":
            if (
                isinstance(threshold, bool)
                or not isinstance(threshold, int)
                or threshold < 1
            ):
                raise ValueError(
                    "alarm_storm threshold must be an int >= 1, got %r"
                    % (threshold,)
                )
            out[key] = threshold
        elif key == "window_s":
            if (
                isinstance(threshold, bool)
                or not isinstance(threshold, (int, float))
                or threshold <= 0
            ):
                raise ValueError(
                    "alarm_storm window_s must be a number > 0, got %r"
                    % (threshold,)
                )
            out[key] = float(threshold)
        elif key == "slowest_bed_alert_threshold_s":
            if threshold is not None and (
                isinstance(threshold, bool)
                or not isinstance(threshold, (int, float))
                or threshold <= 0
            ):
                raise ValueError(
                    "alarm_storm slowest_bed_alert_threshold_s must"
                    " be a number > 0 or null, got %r" % (threshold,)
                )
            out[key] = (
                None if threshold is None else float(threshold)
            )
        elif key == "slowest_bed_alert_threshold_s_by_shift":
            if not isinstance(threshold, dict):
                raise ValueError(
                    "alarm_storm"
                    " slowest_bed_alert_threshold_s_by_shift"
                    " must be a dict, got %r" % (threshold,)
                )
            unknown_shifts = sorted(
                set(threshold) - {"day", "night"}
            )
            if unknown_shifts:
                raise ValueError(
                    "alarm_storm"
                    " slowest_bed_alert_threshold_s_by_shift"
                    " has unknown shifts: %s"
                    % ", ".join(unknown_shifts)
                )
            for shift, per_shift in threshold.items():
                if per_shift is not None and (
                    isinstance(per_shift, bool)
                    or not isinstance(per_shift, (int, float))
                    or per_shift <= 0
                ):
                    raise ValueError(
                        "alarm_storm"
                        " slowest_bed_alert_threshold_s_by_shift"
                        " %s must be a number > 0 or null,"
                        " got %r" % (shift, per_shift)
                    )
                out[key][shift] = (
                    None
                    if per_shift is None
                    else float(per_shift)
                )
        elif key == "slowest_bed_alert_threshold_s_by_bed":
            if not isinstance(threshold, dict):
                raise ValueError(
                    "alarm_storm"
                    " slowest_bed_alert_threshold_s_by_bed"
                    " must be a dict, got %r" % (threshold,)
                )
            for bed, per_bed in threshold.items():
                if isinstance(bed, bool) or isinstance(
                    bed, float
                ):
                    raise ValueError(
                        "alarm_storm"
                        " slowest_bed_alert_threshold_s_by_bed"
                        " keys must be bed numbers 0..63,"
                        " got %r" % (bed,)
                    )
                if isinstance(bed, str):
                    try:
                        bed = int(bed)
                    except ValueError:
                        raise ValueError(
                            "alarm_storm"
                            " slowest_bed_alert_threshold_s_by_bed"
                            " keys must be bed numbers 0..63,"
                            " got %r" % (bed,)
                        )
                if not 0 <= bed <= 63:
                    raise ValueError(
                        "alarm_storm"
                        " slowest_bed_alert_threshold_s_by_bed"
                        " keys must be bed numbers 0..63,"
                        " got %r" % (bed,)
                    )
                if per_bed is not None and (
                    isinstance(per_bed, bool)
                    or not isinstance(per_bed, (int, float))
                    or per_bed <= 0
                ):
                    raise ValueError(
                        "alarm_storm"
                        " slowest_bed_alert_threshold_s_by_bed"
                        " bed %d must be a number > 0 or null,"
                        " got %r" % (bed, per_bed)
                    )
                out[key][bed] = (
                    None
                    if per_bed is None
                    else float(per_bed)
                )
        elif key == "slowest_bed_alert_threshold_s_by_bed_and_shift":
            if not isinstance(threshold, dict):
                raise ValueError(
                    "alarm_storm"
                    " slowest_bed_alert_threshold_s_by_bed_and_shift"
                    " must be a dict, got %r" % (threshold,)
                )
            for bed, per_bed in threshold.items():
                if isinstance(bed, bool) or isinstance(
                    bed, float
                ):
                    raise ValueError(
                        "alarm_storm"
                        " slowest_bed_alert_threshold_s_by_bed_and_shift"
                        " keys must be bed numbers 0..63,"
                        " got %r" % (bed,)
                    )
                if isinstance(bed, str):
                    try:
                        bed = int(bed)
                    except ValueError:
                        raise ValueError(
                            "alarm_storm"
                            " slowest_bed_alert_threshold_s_by_bed_and_shift"
                            " keys must be bed numbers 0..63,"
                            " got %r" % (bed,)
                        )
                if not 0 <= bed <= 63:
                    raise ValueError(
                        "alarm_storm"
                        " slowest_bed_alert_threshold_s_by_bed_and_shift"
                        " keys must be bed numbers 0..63,"
                        " got %r" % (bed,)
                    )
                if not isinstance(per_bed, dict):
                    raise ValueError(
                        "alarm_storm"
                        " slowest_bed_alert_threshold_s_by_bed_and_shift"
                        " bed %d must be a dict, got %r"
                        % (bed, per_bed)
                    )
                unknown_shifts = sorted(
                    set(per_bed) - {"day", "night"}
                )
                if unknown_shifts:
                    raise ValueError(
                        "alarm_storm"
                        " slowest_bed_alert_threshold_s_by_bed_and_shift"
                        " bed %d has unknown shifts: %s"
                        % (bed, ", ".join(unknown_shifts))
                    )
                normalized = {"day": None, "night": None}
                for shift, per_shift in per_bed.items():
                    if per_shift is not None and (
                        isinstance(per_shift, bool)
                        or not isinstance(
                            per_shift, (int, float)
                        )
                        or per_shift <= 0
                    ):
                        raise ValueError(
                            "alarm_storm"
                            " slowest_bed_alert_threshold_s_by_bed_and_shift"
                            " bed %d %s must be a number > 0"
                            " or null, got %r"
                            % (bed, shift, per_shift)
                        )
                    normalized[shift] = (
                        None
                        if per_shift is None
                        else float(per_shift)
                    )
                out[key][bed] = normalized
    return out


class Ward:
    """A simulated ward.

    ``tick()`` advances every monitor one step and returns the snapshot:
    ``{"t": elapsed, "beds": [reading, ...], "staffing": {...}}``. Offline
    beds appear as ``{"bed": n, "online": false, "t": elapsed}``. ``start()`` runs the
    same loop in a background thread at ``rate_hz``. Pass a
    ``recorder`` (a ``ward.recorder.Recorder``) to persist every tick
    snapshot to a JSONL file.
    """

    def __init__(self, beds=12, rate_hz=1.0, profiles=None, chaos=None, seed=None, timeline=None, recorder=None, acuities=None, staffing=None, cleaning_s=30.0, meds=None, triage=None, discharge_planning=None, cleaning_capacity=None, discharge_readiness=None, oxygen=None, infusions=None, ventilators=None, dialysis=None, consciousness=None, consciousness_dynamics=None, news2_trend=None, trend_alert_hooks=None, escalation_hooks=None, boarding_full_hooks=None, wait_time_hooks=None, missed_dose_hooks=None, discharge_readiness_hooks=None, discharge_priority_hooks=None, oxygen_outage_hooks=None, power_outage_hooks=None, sensor_drift_hooks=None, bed_blocker_hooks=None, network_outage_hooks=None, medication_stockout_hooks=None, pump_failure_hooks=None, lab_delay_hooks=None, lab_overdue_hooks=None, ventilator_failure_hooks=None, dialysis_failure_hooks=None, cardiac_arrest_hooks=None, staff_shortage_hooks=None, partition_hooks=None, dropout_hooks=None, stale_hooks=None, sepsis_hooks=None, anaphylaxis_hooks=None, hemorrhage_hooks=None, cold_exposure_hooks=None, heat_exposure_hooks=None, smoke_inhalation_hooks=None, opioid_overdose_hooks=None, pulmonary_embolism_hooks=None, stroke_hooks=None, hypoglycemia_hooks=None, hyperkalemia_hooks=None, status_epilepticus_hooks=None, diabetic_ketoacidosis_hooks=None, thyroid_storm_hooks=None, malignant_hyperthermia_hooks=None, tension_pneumothorax_hooks=None, adrenal_crisis_hooks=None, cardiogenic_shock_hooks=None, pericardial_tamponade_hooks=None, asthma_exacerbation_hooks=None, serotonin_syndrome_hooks=None, myocardial_infarction_hooks=None, aortic_dissection_hooks=None, carbon_monoxide_poisoning_hooks=None, bacterial_meningitis_hooks=None, acute_pancreatitis_hooks=None, acute_cholecystitis_hooks=None, acute_appendicitis_hooks=None, acute_diverticulitis_hooks=None, pyelonephritis_hooks=None, acute_pneumonia_hooks=None, copd_exacerbation_hooks=None, acute_heart_failure_hooks=None, alcohol_withdrawal_hooks=None, bowel_obstruction_hooks=None, acute_kidney_injury_hooks=None, rhabdomyolysis_hooks=None, acute_liver_failure_hooks=None, necrotizing_fasciitis_hooks=None, toxic_shock_syndrome_hooks=None, myxedema_coma_hooks=None, acute_respiratory_distress_syndrome_hooks=None, hypertensive_emergency_hooks=None, neuroleptic_malignant_syndrome_hooks=None, acute_mesenteric_ischemia_hooks=None, acute_cholangitis_hooks=None, hemolytic_transfusion_reaction_hooks=None, alarm_storm=None, alarm_storm_hooks=None, news2_staffing_escalation=None, labs=None):
        if not 1 <= beds <= 64:
            raise ValueError("beds must be 1..64")
        if rate_hz <= 0:
            raise ValueError("rate_hz must be > 0")
        if cleaning_s <= 0:
            raise ValueError("cleaning_s must be > 0")
        if cleaning_capacity is not None and (
            not isinstance(cleaning_capacity, int)
            or isinstance(cleaning_capacity, bool)
            or cleaning_capacity < 1
        ):
            raise ValueError(
                "cleaning_capacity must be an int >= 1, got %r"
                % (cleaning_capacity,)
            )
        self.cleaning_capacity = cleaning_capacity
        if discharge_readiness is None:
            self.readiness = DischargeReadiness()
        elif isinstance(discharge_readiness, DischargeReadiness):
            self.readiness = discharge_readiness
        elif isinstance(discharge_readiness, dict):
            self.readiness = DischargeReadiness(**discharge_readiness)
        else:
            raise ValueError(
                "discharge_readiness must be a DischargeReadiness or a dict, got %r"
                % (discharge_readiness,)
            )
        self.news2_trend = validate_news2_trend(news2_trend)
        # NEWS2-driven staffing escalation: when enough
        # deterioration episodes are open at high risk, the ward
        # calls in extra nurses. Off by default — a ward with no
        # config never escalates and behaves exactly as before.
        _escalation_cfg = validate_news2_staffing_escalation(
            news2_staffing_escalation
        )
        if _escalation_cfg is None:
            self.staffing_escalation = StaffingEscalation(enabled=False)
        else:
            self.staffing_escalation = StaffingEscalation(**_escalation_cfg)
        # Trend-alert hooks: one shared object for the whole ward
        # (a webhook URL and/or an in-process callback), invoked
        # when a NEWS2 trend alert fires. Off by default.
        self.trend_alert_hooks = validate_trend_alert_hooks(trend_alert_hooks)
        # Escalation hooks: one shared object for the whole ward
        # (a webhook URL and/or an in-process callback), invoked
        # when a deterioration episode opens. Off by default.
        self.escalation_hooks = validate_escalation_hooks(escalation_hooks)
        # Boarding-full hooks: one shared object for the whole ward
        # (a webhook URL and/or an in-process callback), invoked
        # when a boarding-full alarm episode raises. Off by default.
        # The triage queue owns the object from here on: a queue
        # built with its own hooks keeps them unless this ward
        # configures its own, and ``self.boarding_full_hooks``
        # always points at the queue's object.
        self.boarding_full_hooks = validate_boarding_full_hooks(
            boarding_full_hooks
        )
        # Wait-time hooks: one shared object for the whole ward
        # (a webhook URL and/or an in-process callback), invoked
        # when a wait-time alarm raises. Off by default. The
        # triage queue owns the object from here on, exactly like
        # the boarding-full hooks above.
        self.wait_time_hooks = validate_wait_time_hooks(wait_time_hooks)
        # Missed-dose hooks: one shared object for the whole ward
        # (a webhook URL and/or an in-process callback), invoked
        # when a dose is missed or skipped for a stockout. Off by
        # default. Each monitor's schedule owns the object from
        # here on, exactly like the trend-alert hooks above.
        self.missed_dose_hooks = validate_missed_dose_hooks(
            missed_dose_hooks
        )
        # Discharge-readiness hooks: one shared object for the
        # whole ward (a webhook URL and/or an in-process
        # callback), invoked when a patient's readiness flag
        # flips — to ready or back to not-ready. Off by default.
        # Each monitor owns the object from here on, exactly
        # like the trend-alert hooks above.
        self.discharge_readiness_hooks = (
            validate_discharge_readiness_hooks(discharge_readiness_hooks)
        )
        # Discharge-priority hooks: one shared object for the
        # whole ward (a webhook URL and/or an in-process
        # callback), invoked when the discharge-priority order
        # changes — a bed becoming ready, a ready bed leaving,
        # or the ranking reordering. Off by default. The ward
        # owns the object: the order is a ward-level view, not
        # a per-bed one.
        self.discharge_priority_hooks = (
            validate_discharge_priority_hooks(discharge_priority_hooks)
        )
        # Oxygen-outage hooks: one shared object for the whole
        # ward (a webhook URL and/or an in-process callback),
        # invoked when an oxygen outage starts or ends, and when
        # a patient on oxygen first hits the outage's SpO2 floor.
        # Off by default. The ward owns the object: an outage is
        # a ward-level event, not a per-bed one.
        self.oxygen_outage_hooks = validate_oxygen_outage_hooks(
            oxygen_outage_hooks
        )
        # Every oxygen-outage hook event this run — the audit
        # trail for the oxygen-outage hooks — and the beds whose
        # floor hit has already been fired for the current
        # deficit episode, so a patient sitting on the floor
        # fires once, not once a tick. A bed leaves the set when
        # its deficit recovers to zero, so a later outage can
        # fire for it again.
        self.oxygen_outage_events = []
        self._oxygen_floor_fired = set()
        # Power-outage hooks: one shared object for the whole
        # ward (a webhook URL and/or an in-process callback),
        # invoked when a power outage starts or ends. Off by
        # default. The ward owns the object: an outage is a
        # ward-level event, not a per-bed one.
        self.power_outage_hooks = validate_power_outage_hooks(
            power_outage_hooks
        )
        # Every power-outage hook event this run — the audit
        # trail for the power-outage hooks.
        self.power_outage_events = []
        # Sensor-drift hooks: one shared object for the whole
        # ward (a webhook URL and/or an in-process callback),
        # invoked when a sensor-drift event starts or ends.
        # Off by default. The ward owns the object: a drift
        # event is a ward-level event, not a per-bed one.
        self.sensor_drift_hooks = validate_sensor_drift_hooks(
            sensor_drift_hooks
        )
        # Every sensor-drift hook event this run — the audit
        # trail for the sensor-drift hooks.
        self.sensor_drift_events = []
        # Bed-blocker hooks: one shared object for the whole
        # ward (a webhook URL and/or an in-process callback),
        # invoked when a bed-blocker event starts or ends.
        # Off by default. The ward owns the object: a block
        # is a ward-level event, not a per-bed one.
        self.bed_blocker_hooks = validate_bed_blocker_hooks(
            bed_blocker_hooks
        )
        # Every bed-blocker hook event this run — the audit
        # trail for the bed-blocker hooks.
        self.bed_blocker_events = []
        # Network-outage hooks: one shared object for the
        # whole ward (a webhook URL and/or an in-process
        # callback), invoked when a network outage starts or
        # ends. Off by default. The ward owns the object: an
        # outage is a ward-level event, not a per-bed one.
        self.network_outage_hooks = validate_network_outage_hooks(
            network_outage_hooks
        )
        # Every network-outage hook event this run — the audit
        # trail for the network-outage hooks.
        self.network_outage_events = []
        # Medication-stockout hooks: one shared object for the
        # whole ward (a webhook URL and/or an in-process
        # callback), invoked when a medication stockout starts
        # or ends. Off by default. The ward owns the object: a
        # stockout is a ward-level event, not a per-bed one.
        self.medication_stockout_hooks = (
            validate_medication_stockout_hooks(
                medication_stockout_hooks
            )
        )
        # Every medication-stockout hook event this run — the
        # audit trail for the medication-stockout hooks.
        self.medication_stockout_events = []
        # Pump-failure hooks: one shared object for the whole
        # ward (a webhook URL and/or an in-process callback),
        # invoked when an infusion pump fails or restarts. Off
        # by default. The ward owns the object: a pump failure
        # is a ward-level event, not a per-bed one.
        self.pump_failure_hooks = validate_pump_failure_hooks(
            pump_failure_hooks
        )
        # Every pump-failure hook event this run — the audit
        # trail for the pump-failure hooks.
        self.pump_failure_events = []
        # Lab-delay hooks: one shared object for the whole
        # ward (a webhook URL and/or an in-process callback),
        # invoked when the lab starts running slow or returns
        # to normal. Off by default. The ward owns the object:
        # a lab delay is a ward-level event, not a per-bed one.
        self.lab_delay_hooks = validate_lab_delay_hooks(
            lab_delay_hooks
        )
        # Every lab-delay hook event this run — the audit
        # trail for the lab-delay hooks.
        self.lab_delay_events = []
        # Lab-overdue hooks: one shared object for the whole
        # ward (a webhook URL and/or an in-process callback),
        # invoked when a lab result goes overdue or lands
        # after being overdue. Off by default. The ward owns
        # the object: an overdue result is a ward-level event,
        # not a per-bed one.
        self.lab_overdue_hooks = validate_lab_overdue_hooks(
            lab_overdue_hooks
        )
        # Every lab-overdue hook event this run — the audit
        # trail for the lab-overdue hooks.
        self.lab_overdue_events = []
        # Ventilator-failure hooks: one shared object for the
        # whole ward (a webhook URL and/or an in-process
        # callback), invoked when a ventilator fails or
        # restarts. Off by default. The ward owns the object:
        # a ventilator failure is a ward-level event, not a
        # per-bed one.
        self.ventilator_failure_hooks = (
            validate_ventilator_failure_hooks(
                ventilator_failure_hooks
            )
        )
        # Every ventilator-failure hook event this run — the
        # audit trail for the ventilator-failure hooks.
        self.ventilator_failure_events = []
        # Dialysis-failure hooks: one shared object for the
        # whole ward (a webhook URL and/or an in-process
        # callback), invoked when a dialysis machine fails or
        # restarts. Off by default. The ward owns the object:
        # a dialysis failure is a ward-level event, not a
        # per-bed one.
        self.dialysis_failure_hooks = (
            validate_dialysis_failure_hooks(
                dialysis_failure_hooks
            )
        )
        # Every dialysis-failure hook event this run — the
        # audit trail for the dialysis-failure hooks.
        self.dialysis_failure_events = []
        # Cardiac-arrest hooks: one shared object for the
        # whole ward (a webhook URL and/or an in-process
        # callback), invoked when a cardiac arrest starts or
        # ends. Off by default. The ward owns the object: a
        # cardiac arrest is a ward-level event, not a
        # per-bed one.
        self.cardiac_arrest_hooks = (
            validate_cardiac_arrest_hooks(
                cardiac_arrest_hooks
            )
        )
        # Every cardiac-arrest hook event this run — the
        # audit trail for the cardiac-arrest hooks.
        self.cardiac_arrest_events = []
        # Staff-shortage hooks: one shared object for the
        # whole ward (a webhook URL and/or an in-process
        # callback), invoked when a staff shortage starts or
        # ends. Off by default. The ward owns the object: a
        # shortage is a ward-level event, not a per-bed one.
        self.staff_shortage_hooks = (
            validate_staff_shortage_hooks(
                staff_shortage_hooks
            )
        )
        # Every staff-shortage hook event this run — the audit
        # trail for the staff-shortage hooks.
        self.staff_shortage_events = []
        # Partition hooks: one shared object for the whole ward
        # (a webhook URL and/or an in-process callback), invoked
        # when a partition starts or ends. Off by default. The
        # ward owns the object: a partition is a ward-level
        # event, not a per-bed one — and the hook is the only
        # channel that still works while the ward is cut off,
        # because every HTTP endpoint returns 503 for the whole
        # window.
        self.partition_hooks = (
            validate_partition_hooks(
                partition_hooks
            )
        )
        # Every partition hook event this run — the audit trail
        # for the partition hooks.
        self.partition_events = []
        # Dropout hooks: one shared object for the whole ward
        # (a webhook URL and/or an in-process callback), invoked
        # when a monitor drops out or comes back. Off by
        # default. The ward owns the object: a dropout is a
        # per-bed event, but one hook config covers every bed
        # — like the other per-bed chaos hooks — and the
        # payload names the beds the event covers.
        self.dropout_hooks = (
            validate_dropout_hooks(
                dropout_hooks
            )
        )
        # Every dropout hook event this run — the audit trail
        # for the dropout hooks.
        self.dropout_events = []
        # Stale hooks: one shared object for the whole ward
        # (a webhook URL and/or an in-process callback), invoked
        # when a monitor goes stale or fresh again. Off by
        # default. The ward owns the object: a stale window is a
        # per-bed event, but one hook config covers every bed
        # — like the other per-bed chaos hooks — and the
        # payload names the beds the event covers.
        self.stale_hooks = (
            validate_stale_hooks(
                stale_hooks
            )
        )
        # Every stale hook event this run — the audit trail
        # for the stale hooks.
        self.stale_events = []
        # Sepsis hooks: one shared object for the whole ward
        # (a webhook URL and/or an in-process callback), invoked
        # when a sepsis deterioration starts or ends. Off by
        # default. The ward owns the object: a sepsis window is a
        # per-bed event, but one hook config covers every bed
        # — like the other per-bed chaos hooks — and the
        # payload names the beds the event covers.
        self.sepsis_hooks = (
            validate_sepsis_hooks(
                sepsis_hooks
            )
        )
        # Every sepsis hook event this run — the audit trail
        # for the sepsis hooks.
        self.sepsis_events = []
        # Anaphylaxis hooks: one shared object for the whole
        # ward (a webhook URL and/or an in-process callback),
        # invoked when an anaphylaxis reaction starts or
        # ends. Off by default. The ward owns the object: an
        # anaphylaxis window is a per-bed event, but one hook
        # config covers every bed — like the other per-bed
        # chaos hooks — and the payload names the beds the
        # event covers.
        self.anaphylaxis_hooks = (
            validate_anaphylaxis_hooks(
                anaphylaxis_hooks
            )
        )
        # Every anaphylaxis hook event this run — the audit
        # trail for the anaphylaxis hooks.
        self.anaphylaxis_events = []
        # Hemorrhage hooks: one shared object for the whole
        # ward (a webhook URL and/or an in-process callback),
        # invoked when a hemorrhage starts or ends. Off by
        # default. The ward owns the object: a hemorrhage
        # window is a per-bed event, but one hook config
        # covers every bed — like the other per-bed chaos
        # hooks — and the payload names the beds the event
        # covers.
        self.hemorrhage_hooks = (
            validate_hemorrhage_hooks(
                hemorrhage_hooks
            )
        )
        # Every hemorrhage hook event this run — the audit
        # trail for the hemorrhage hooks.
        self.hemorrhage_events = []
        # Cold-exposure hooks: one shared object for the whole
        # ward (a webhook URL and/or an in-process callback),
        # invoked when a cold exposure starts or ends. Off by
        # default. The ward owns the object: a cold-exposure
        # window is a per-bed event, but one hook config
        # covers every bed — like the other per-bed chaos
        # hooks — and the payload names the beds the event
        # covers.
        self.cold_exposure_hooks = (
            validate_cold_exposure_hooks(
                cold_exposure_hooks
            )
        )
        # Every cold-exposure hook event this run — the audit
        # trail for the cold-exposure hooks.
        self.cold_exposure_events = []
        # Heat-exposure hooks: one shared object for the whole
        # ward (a webhook URL and/or an in-process callback),
        # invoked when a heat exposure starts or ends. Off by
        # default. The ward owns the object: a heat-exposure
        # window is a per-bed event, but one hook config
        # covers every bed — like the other per-bed chaos
        # hooks — and the payload names the beds the event
        # covers.
        self.heat_exposure_hooks = (
            validate_heat_exposure_hooks(
                heat_exposure_hooks
            )
        )
        # Every heat-exposure hook event this run — the audit
        # trail for the heat-exposure hooks.
        self.heat_exposure_events = []
        # Smoke-inhalation hooks: one shared object for
        # the whole ward (a webhook URL and/or an
        # in-process callback), invoked when a smoke
        # inhalation starts or ends. Off by default. The
        # ward owns the object: a smoke-inhalation window
        # is a per-bed event, but one hook config covers
        # every bed — like the other per-bed chaos hooks
        # — and the payload names the beds the event
        # covers.
        self.smoke_inhalation_hooks = (
            validate_smoke_inhalation_hooks(
                smoke_inhalation_hooks
            )
        )
        # Every smoke-inhalation hook event this run —
        # the audit trail for the smoke-inhalation hooks.
        self.smoke_inhalation_events = []
        # Opioid-overdose hooks: one shared object for
        # the whole ward (a webhook URL and/or an
        # in-process callback), invoked when an opioid
        # overdose starts or ends. Off by default. The
        # ward owns the object: an opioid-overdose window
        # is a per-bed event, but one hook config covers
        # every bed — like the other per-bed chaos hooks
        # — and the payload names the beds the event
        # covers.
        self.opioid_overdose_hooks = (
            validate_opioid_overdose_hooks(
                opioid_overdose_hooks
            )
        )
        # Every opioid-overdose hook event this run —
        # the audit trail for the opioid-overdose hooks.
        self.opioid_overdose_events = []
        # Pulmonary-embolism hooks: one shared object for
        # the whole ward (a webhook URL and/or an
        # in-process callback), invoked when a pulmonary
        # embolism starts or ends. Off by default. The
        # ward owns the object: a pulmonary-embolism
        # window is a per-bed event, but one hook config
        # covers every bed — like the other per-bed chaos
        # hooks — and the payload names the beds the event
        # covers.
        self.pulmonary_embolism_hooks = (
            validate_pulmonary_embolism_hooks(
                pulmonary_embolism_hooks
            )
        )
        # Every pulmonary-embolism hook event this run —
        # the audit trail for the pulmonary-embolism hooks.
        self.pulmonary_embolism_events = []
        # Stroke hooks: one shared object for the whole
        # ward (a webhook URL and/or an in-process
        # callback), invoked when a stroke starts or
        # ends. Off by default. The ward owns the
        # object: a stroke window is a per-bed event,
        # but one hook config covers every bed — like
        # the other per-bed chaos hooks — and the
        # payload names the beds the event covers.
        self.stroke_hooks = validate_stroke_hooks(
            stroke_hooks
        )
        # Every stroke hook event this run — the audit
        # trail for the stroke hooks.
        self.stroke_events = []
        # Hypoglycemia hooks: one shared object for
        # the whole ward (a webhook URL and/or an
        # in-process callback), invoked when a
        # hypoglycemia starts or ends. Off by
        # default. The ward owns the object: a
        # hypoglycemia window is a per-bed event,
        # but one hook config covers every bed —
        # like the other per-bed chaos hooks — and
        # the payload names the beds the event
        # covers.
        self.hypoglycemia_hooks = (
            validate_hypoglycemia_hooks(
                hypoglycemia_hooks
            )
        )
        # Every hypoglycemia hook event this run —
        # the audit trail for the hypoglycemia hooks.
        self.hypoglycemia_events = []
        # Hyperkalemia hooks: one shared object for
        # the whole ward (a webhook URL and/or an
        # in-process callback), invoked when a
        # hyperkalemia starts or ends. Off by
        # default. The ward owns the object: a
        # hyperkalemia window is a per-bed event,
        # but one hook config covers every bed —
        # like the other per-bed chaos hooks — and
        # the payload names the beds the event
        # covers.
        self.hyperkalemia_hooks = (
            validate_hyperkalemia_hooks(
                hyperkalemia_hooks
            )
        )
        # Every hyperkalemia hook event this run —
        # the audit trail for the hyperkalemia hooks.
        self.hyperkalemia_events = []
        # Status-epilepticus hooks: one shared object
        # for the whole ward (a webhook URL and/or an
        # in-process callback), invoked when a status
        # epilepticus starts or ends. Off by default.
        # The ward owns the object: a status
        # epilepticus window is a per-bed event, but
        # one hook config covers every bed — like the
        # other per-bed chaos hooks — and the payload
        # names the beds the event covers.
        self.status_epilepticus_hooks = (
            validate_status_epilepticus_hooks(
                status_epilepticus_hooks
            )
        )
        # Every status-epilepticus hook event this run
        # — the audit trail for the hooks.
        self.status_epilepticus_events = []
        # Diabetic-ketoacidosis hooks: one shared
        # object for the whole ward (a webhook URL
        # and/or an in-process callback), invoked when
        # a diabetic ketoacidosis starts or ends. Off
        # by default. The ward owns the object: a
        # diabetic-ketoacidosis window is a per-bed
        # event, but one hook config covers every bed
        # — like the other per-bed chaos hooks — and
        # the payload names the beds the event covers.
        self.diabetic_ketoacidosis_hooks = (
            validate_diabetic_ketoacidosis_hooks(
                diabetic_ketoacidosis_hooks
            )
        )
        # Every diabetic-ketoacidosis hook event this
        # run — the audit trail for the hooks.
        self.diabetic_ketoacidosis_events = []
        # Thyroid-storm hooks: one shared object for
        # the whole ward (a webhook URL and/or an
        # in-process callback), invoked when a
        # thyroid storm starts or ends. Off by
        # default. The ward owns the object: a
        # thyroid-storm window is a per-bed event,
        # but one hook config covers every bed —
        # like the other per-bed chaos hooks — and
        # the payload names the beds the event
        # covers.
        self.thyroid_storm_hooks = (
            validate_thyroid_storm_hooks(
                thyroid_storm_hooks
            )
        )
        # Every thyroid-storm hook event this run —
        # the audit trail for the hooks.
        self.thyroid_storm_events = []
        # Malignant-hyperthermia hooks: one shared object
        # for the whole ward (a webhook URL and/or an
        # in-process callback), invoked when a malignant
        # hyperthermia starts or ends. Off by default.
        # The ward owns the object: a
        # malignant-hyperthermia window is a per-bed
        # event, but one hook config covers every bed —
        # like the other per-bed chaos hooks — and the
        # payload names the beds the event covers.
        self.malignant_hyperthermia_hooks = (
            validate_malignant_hyperthermia_hooks(
                malignant_hyperthermia_hooks
            )
        )
        # Every malignant-hyperthermia hook event this
        # run — the audit trail for the hooks.
        self.malignant_hyperthermia_events = []
        # Tension-pneumothorax hooks: one shared object
        # for the whole ward (a webhook URL and/or an
        # in-process callback), invoked when a tension
        # pneumothorax starts or ends. Off by default.
        # The ward owns the object: a
        # tension-pneumothorax window is a per-bed
        # event, but one hook config covers every bed —
        # like the other per-bed chaos hooks — and the
        # payload names the beds the event covers.
        self.tension_pneumothorax_hooks = (
            validate_tension_pneumothorax_hooks(
                tension_pneumothorax_hooks
            )
        )
        # Every tension-pneumothorax hook event this
        # run — the audit trail for the hooks.
        self.tension_pneumothorax_events = []
        # Adrenal-crisis hooks: one shared object
        # for the whole ward (a webhook URL and/or an
        # in-process callback), invoked when an adrenal
        # crisis starts or ends. Off by default.
        # The ward owns the object: an
        # adrenal-crisis window is a per-bed
        # event, but one hook config covers every bed —
        # like the other per-bed chaos hooks — and the
        # payload names the beds the event covers.
        self.adrenal_crisis_hooks = (
            validate_adrenal_crisis_hooks(
                adrenal_crisis_hooks
            )
        )
        # Every adrenal-crisis hook event this
        # run — the audit trail for the hooks.
        self.adrenal_crisis_events = []
        # Cardiogenic-shock hooks: one shared object
        # for the whole ward (a webhook URL and/or an
        # in-process callback), invoked when a
        # cardiogenic shock starts or ends. Off by
        # default. The ward owns the object: a
        # cardiogenic-shock window is a per-bed
        # event, but one hook config covers every bed —
        # like the other per-bed chaos hooks — and the
        # payload names the beds the event covers.
        self.cardiogenic_shock_hooks = (
            validate_cardiogenic_shock_hooks(
                cardiogenic_shock_hooks
            )
        )
        # Every cardiogenic-shock hook event this
        # run — the audit trail for the hooks.
        self.cardiogenic_shock_events = []
        # Pericardial-tamponade hooks: one shared object
        # for the whole ward (a webhook URL and/or an
        # in-process callback), invoked when a
        # pericardial tamponade starts or ends. Off by
        # default. The ward owns the object: a
        # pericardial-tamponade window is a per-bed
        # event, but one hook config covers every bed —
        # like the other per-bed chaos hooks — and the
        # payload names the beds the event covers.
        self.pericardial_tamponade_hooks = (
            validate_pericardial_tamponade_hooks(
                pericardial_tamponade_hooks
            )
        )
        # Every pericardial-tamponade hook event this
        # run — the audit trail for the hooks.
        self.pericardial_tamponade_events = []
        # Asthma-exacerbation hooks: one shared object
        # for the whole ward (a webhook URL and/or an
        # in-process callback), invoked when a severe
        # asthma exacerbation starts or ends. Off by
        # default. The ward owns the object: an
        # asthma-exacerbation window is a per-bed
        # event, but one hook config covers every bed —
        # like the other per-bed chaos hooks — and the
        # payload names the beds the event covers.
        self.asthma_exacerbation_hooks = (
            validate_asthma_exacerbation_hooks(
                asthma_exacerbation_hooks
            )
        )
        # Every asthma-exacerbation hook event this
        # run — the audit trail for the hooks.
        self.asthma_exacerbation_events = []
        # Serotonin-syndrome hooks: one shared object
        # for the whole ward (a webhook URL and/or an
        # in-process callback), invoked when a severe
        # serotonin syndrome starts or ends. Off by
        # default. The ward owns the object: a
        # serotonin-syndrome window is a per-bed
        # event, but one hook config covers every bed —
        # like the other per-bed chaos hooks — and the
        # payload names the beds the event covers.
        self.serotonin_syndrome_hooks = (
            validate_serotonin_syndrome_hooks(
                serotonin_syndrome_hooks
            )
        )
        # Every serotonin-syndrome hook event this
        # run — the audit trail for the hooks.
        self.serotonin_syndrome_events = []
        # Myocardial-infarction hooks: one shared
        # object for the whole ward (a webhook URL
        # and/or an in-process callback), invoked
        # when a myocardial infarction starts or
        # ends. Off by default. The ward owns the
        # object: a myocardial-infarction window is
        # a per-bed event, but one hook config
        # covers every bed — like the other per-bed
        # chaos hooks — and the payload names the
        # beds the event covers.
        self.myocardial_infarction_hooks = (
            validate_myocardial_infarction_hooks(
                myocardial_infarction_hooks
            )
        )
        # Every myocardial-infarction hook event
        # this run — the audit trail for the hooks.
        self.myocardial_infarction_events = []
        # Aortic-dissection hooks: one shared
        # object for the whole ward (a webhook URL
        # and/or an in-process callback), invoked
        # when an aortic dissection starts or
        # ends. Off by default. The ward owns the
        # object: an aortic-dissection window is
        # a per-bed event, but one hook config
        # covers every bed — like the other per-bed
        # chaos hooks — and the payload names the
        # beds the event covers.
        self.aortic_dissection_hooks = (
            validate_aortic_dissection_hooks(
                aortic_dissection_hooks
            )
        )
        # Every aortic-dissection hook event
        # this run — the audit trail for the hooks.
        self.aortic_dissection_events = []
        # Carbon-monoxide-poisoning hooks: one
        # shared object for the whole ward (a
        # webhook URL and/or an in-process
        # callback), invoked when carbon monoxide
        # poisoning starts or ends. Off by
        # default. The ward owns the object: a
        # carbon-monoxide-poisoning window is a
        # per-bed event, but one hook config covers
        # every bed — like the other per-bed chaos
        # hooks — and the payload names the beds
        # the event covers.
        self.carbon_monoxide_poisoning_hooks = (
            validate_carbon_monoxide_poisoning_hooks(
                carbon_monoxide_poisoning_hooks
            )
        )
        # Every carbon-monoxide-poisoning hook
        # event this run — the audit trail.
        self.carbon_monoxide_poisoning_events = []
        # Bacterial-meningitis hooks: one shared
        # object for the whole ward (a webhook URL
        # and/or an in-process callback), invoked
        # when bacterial meningitis starts or
        # ends. Off by default. The ward owns the
        # object: a bacterial-meningitis window is
        # a per-bed event, but one hook config
        # covers every bed — like the other
        # per-bed chaos hooks — and the payload
        # names the beds the event covers.
        self.bacterial_meningitis_hooks = (
            validate_bacterial_meningitis_hooks(
                bacterial_meningitis_hooks
            )
        )
        # Every bacterial-meningitis hook event
        # this run — the audit trail.
        self.bacterial_meningitis_events = []
        # Acute-pancreatitis hooks: one shared
        # object for the whole ward (a webhook URL
        # and/or an in-process callback), invoked
        # when acute pancreatitis starts or
        # ends. Off by default. The ward owns the
        # object: an acute-pancreatitis window is
        # a per-bed event, but one hook config
        # covers every bed — like the other
        # per-bed chaos hooks — and the payload
        # names the beds the event covers.
        self.acute_pancreatitis_hooks = (
            validate_acute_pancreatitis_hooks(
                acute_pancreatitis_hooks
            )
        )
        # Every acute-pancreatitis hook event
        # this run — the audit trail.
        self.acute_pancreatitis_events = []
        # Acute-cholecystitis hooks: one shared
        # object for the whole ward (a webhook URL
        # and/or an in-process callback), invoked
        # when acute cholecystitis starts or
        # ends. Off by default. The ward owns the
        # object: an acute-cholecystitis window is
        # a per-bed event, but one hook config
        # covers every bed — like the other
        # per-bed chaos hooks — and the payload
        # names the beds the event covers.
        self.acute_cholecystitis_hooks = (
            validate_acute_cholecystitis_hooks(
                acute_cholecystitis_hooks
            )
        )
        # Every acute-cholecystitis hook event
        # this run — the audit trail.
        self.acute_cholecystitis_events = []
        # Acute-appendicitis hooks: one shared
        # object for the whole ward (a webhook URL
        # and/or an in-process callback), invoked
        # when acute appendicitis starts or
        # ends. Off by default. The ward owns the
        # object: an acute-appendicitis window is
        # a per-bed event, but one hook config
        # covers every bed — like the other
        # per-bed chaos hooks — and the payload
        # names the beds the event covers.
        self.acute_appendicitis_hooks = (
            validate_acute_appendicitis_hooks(
                acute_appendicitis_hooks
            )
        )
        # Every acute-appendicitis hook event
        # this run — the audit trail.
        self.acute_appendicitis_events = []
        # Acute-diverticulitis hooks: one shared
        # object for the whole ward (a webhook URL
        # and/or an in-process callback), invoked
        # when acute diverticulitis starts or
        # ends. Off by default. The ward owns the
        # object: an acute-diverticulitis window is
        # a per-bed event, but one hook config
        # covers every bed — like the other
        # per-bed chaos hooks — and the payload
        # names the beds the event covers.
        self.acute_diverticulitis_hooks = (
            validate_acute_diverticulitis_hooks(
                acute_diverticulitis_hooks
            )
        )
        # Every acute-diverticulitis hook event
        # this run — the audit trail.
        self.acute_diverticulitis_events = []
        # Pyelonephritis hooks: one shared object
        # for the whole ward (a webhook URL and/or
        # an in-process callback), invoked when
        # pyelonephritis starts or ends. Off by
        # default. The ward owns the object: a
        # pyelonephritis window is a per-bed
        # event, but one hook config covers every
        # bed — like the other per-bed chaos
        # hooks — and the payload names the beds
        # the event covers.
        self.pyelonephritis_hooks = (
            validate_pyelonephritis_hooks(
                pyelonephritis_hooks
            )
        )
        # Every pyelonephritis hook event this
        # run — the audit trail.
        self.pyelonephritis_events = []
        # Acute-pneumonia hooks: one shared object
        # for the whole ward (a webhook URL and/or
        # an in-process callback), invoked when
        # acute pneumonia starts or ends. Off by
        # default. The ward owns the object: an
        # acute-pneumonia window is a per-bed
        # event, but one hook config covers every
        # bed — like the other per-bed chaos
        # hooks — and the payload names the beds
        # the event covers.
        self.acute_pneumonia_hooks = (
            validate_acute_pneumonia_hooks(
                acute_pneumonia_hooks
            )
        )
        # Every acute-pneumonia hook event this
        # run — the audit trail.
        self.acute_pneumonia_events = []
        # COPD-exacerbation hooks: one shared object
        # for the whole ward (a webhook URL and/or
        # an in-process callback), invoked when a
        # COPD exacerbation starts or ends. Off by
        # default. The ward owns the object: a
        # COPD-exacerbation window is a per-bed
        # event, but one hook config covers every
        # bed — like the other per-bed chaos
        # hooks — and the payload names the beds
        # the event covers.
        self.copd_exacerbation_hooks = (
            validate_copd_exacerbation_hooks(
                copd_exacerbation_hooks
            )
        )
        # Every COPD-exacerbation hook event this
        # run — the audit trail.
        self.copd_exacerbation_events = []
        # Acute-heart-failure hooks: one shared object
        # for the whole ward (a webhook URL and/or
        # an in-process callback), invoked when acute
        # heart failure starts or ends. Off by
        # default. The ward owns the object: an
        # acute-heart-failure window is a per-bed
        # event, but one hook config covers every
        # bed — like the other per-bed chaos
        # hooks — and the payload names the beds
        # the event covers.
        self.acute_heart_failure_hooks = (
            validate_acute_heart_failure_hooks(
                acute_heart_failure_hooks
            )
        )
        # Every acute-heart-failure hook event this
        # run — the audit trail.
        self.acute_heart_failure_events = []
        # Alcohol-withdrawal hooks: one shared object
        # for the whole ward (a webhook URL and/or
        # an in-process callback), invoked when alcohol
        # withdrawal starts or ends. Off by
        # default. The ward owns the object: an
        # alcohol-withdrawal window is a per-bed
        # event, but one hook config covers every
        # bed — like the other per-bed chaos
        # hooks — and the payload names the beds
        # the event covers.
        self.alcohol_withdrawal_hooks = (
            validate_alcohol_withdrawal_hooks(
                alcohol_withdrawal_hooks
            )
        )
        # Every alcohol-withdrawal hook event this
        # run — the audit trail.
        self.alcohol_withdrawal_events = []
        # Bowel-obstruction hooks: one shared object
        # for the whole ward (a webhook URL and/or
        # an in-process callback), invoked when a
        # bowel obstruction starts or ends. Off by
        # default. The ward owns the object: a
        # bowel-obstruction window is a per-bed
        # event, but one hook config covers every
        # bed — like the other per-bed chaos
        # hooks — and the payload names the beds
        # the event covers.
        self.bowel_obstruction_hooks = (
            validate_bowel_obstruction_hooks(
                bowel_obstruction_hooks
            )
        )
        # Every bowel-obstruction hook event this
        # run — the audit trail.
        self.bowel_obstruction_events = []
        # Acute-kidney-injury hooks: one shared
        # object for the whole ward (a webhook URL
        # and/or an in-process callback), invoked
        # when acute kidney injury starts or ends.
        # Off by default. The ward owns the object:
        # an acute-kidney-injury window is a
        # per-bed event, but one hook config covers
        # every bed — like the other per-bed chaos
        # hooks — and the payload names the beds
        # the event covers.
        self.acute_kidney_injury_hooks = (
            validate_acute_kidney_injury_hooks(
                acute_kidney_injury_hooks
            )
        )
        # Every acute-kidney-injury hook event this
        # run — the audit trail.
        self.acute_kidney_injury_events = []
        # Rhabdomyolysis hooks: one shared object
        # for the whole ward (a webhook URL and/or
        # an in-process callback), invoked when
        # rhabdomyolysis starts or ends. Off by
        # default. The ward owns the object: a
        # rhabdomyolysis window is a per-bed
        # event, but one hook config covers every
        # bed — like the other per-bed chaos
        # hooks — and the payload names the beds
        # the event covers.
        self.rhabdomyolysis_hooks = (
            validate_rhabdomyolysis_hooks(
                rhabdomyolysis_hooks
            )
        )
        # Every rhabdomyolysis hook event this
        # run — the audit trail.
        self.rhabdomyolysis_events = []
        # Acute-liver-failure hooks: one shared
        # object for the whole ward (a webhook URL
        # and/or an in-process callback), invoked
        # when acute liver failure starts or ends.
        # Off by default. The ward owns the object:
        # an acute-liver-failure window is a
        # per-bed event, but one hook config covers
        # every bed — like the other per-bed chaos
        # hooks — and the payload names the beds
        # the event covers.
        self.acute_liver_failure_hooks = (
            validate_acute_liver_failure_hooks(
                acute_liver_failure_hooks
            )
        )
        # Every acute-liver-failure hook event this
        # run — the audit trail.
        self.acute_liver_failure_events = []
        # Necrotizing-fasciitis hooks: one shared
        # object for the whole ward (a webhook URL
        # and/or an in-process callback), invoked
        # when necrotizing fasciitis starts or ends.
        # Off by default. The ward owns the object:
        # a necrotizing-fasciitis window is a
        # per-bed event, but one hook config covers
        # every bed — like the other per-bed chaos
        # hooks — and the payload names the beds
        # the event covers.
        self.necrotizing_fasciitis_hooks = (
            validate_necrotizing_fasciitis_hooks(
                necrotizing_fasciitis_hooks
            )
        )
        # Every necrotizing-fasciitis hook event this
        # run — the audit trail.
        self.necrotizing_fasciitis_events = []
        # Toxic-shock-syndrome hooks: one shared
        # object for the whole ward (a webhook URL
        # and/or an in-process callback), invoked
        # when toxic shock syndrome starts or ends.
        # Off by default. The ward owns the object:
        # a toxic-shock-syndrome window is a
        # per-bed event, but one hook config covers
        # every bed — like the other per-bed chaos
        # hooks — and the payload names the beds
        # the event covers.
        self.toxic_shock_syndrome_hooks = (
            validate_toxic_shock_syndrome_hooks(
                toxic_shock_syndrome_hooks
            )
        )
        # Every toxic-shock-syndrome hook event this
        # run — the audit trail.
        self.toxic_shock_syndrome_events = []
        # Myxedema-coma hooks: one shared object
        # for the whole ward (a webhook URL
        # and/or an in-process callback), invoked
        # when myxedema coma starts or ends. Off
        # by default. The ward owns the object: a
        # myxedema-coma window is a per-bed
        # event, but one hook config covers every
        # bed — like the other per-bed chaos
        # hooks — and the payload names the beds
        # the event covers.
        self.myxedema_coma_hooks = (
            validate_myxedema_coma_hooks(
                myxedema_coma_hooks
            )
        )
        # Every myxedema-coma hook event this run
        # — the audit trail.
        self.myxedema_coma_events = []
        # Acute-respiratory-distress-syndrome
        # hooks: one shared object for the whole
        # ward (a webhook URL and/or an
        # in-process callback), invoked when
        # acute respiratory distress syndrome
        # starts or ends. Off by default. The
        # ward owns the object: an
        # acute-respiratory-distress-syndrome
        # window is a per-bed event, but one hook
        # config covers every bed — like the
        # other per-bed chaos hooks — and the
        # payload names the beds the event
        # covers.
        self.acute_respiratory_distress_syndrome_hooks = (
            validate_acute_respiratory_distress_syndrome_hooks(
                acute_respiratory_distress_syndrome_hooks
            )
        )
        # Every acute-respiratory-distress-syndrome
        # hook event this run — the audit trail.
        self.acute_respiratory_distress_syndrome_events = []
        # Hypertensive-emergency hooks: one
        # shared object for the whole ward (a
        # webhook URL and/or an in-process
        # callback), invoked when hypertensive
        # emergency starts or ends. Off by
        # default. The ward owns the object: a
        # hypertensive-emergency window is a
        # per-bed event, but one hook config
        # covers every bed — like the other
        # per-bed chaos hooks — and the payload
        # names the beds the event covers.
        self.hypertensive_emergency_hooks = (
            validate_hypertensive_emergency_hooks(
                hypertensive_emergency_hooks
            )
        )
        # Every hypertensive-emergency hook
        # event this run — the audit trail.
        self.hypertensive_emergency_events = []
        # Neuroleptic-malignant-syndrome hooks:
        # one shared object for the whole ward
        # (a webhook URL and/or an in-process
        # callback), invoked when neuroleptic
        # malignant syndrome starts or ends.
        # Off by default. The ward owns the
        # object: a
        # neuroleptic-malignant-syndrome window
        # is a per-bed event, but one hook
        # config covers every bed — like the
        # other per-bed chaos hooks — and the
        # payload names the beds the event
        # covers.
        self.neuroleptic_malignant_syndrome_hooks = (
            validate_neuroleptic_malignant_syndrome_hooks(
                neuroleptic_malignant_syndrome_hooks
            )
        )
        # Every neuroleptic-malignant-syndrome
        # hook event this run — the audit
        # trail.
        self.neuroleptic_malignant_syndrome_events = []
        # Acute-mesenteric-ischemia hooks:
        # one shared object for the whole ward
        # (a webhook URL and/or an in-process
        # callback), invoked when acute
        # mesenteric ischemia starts or ends.
        # Off by default. The ward owns the
        # object: an
        # acute-mesenteric-ischemia window is
        # a per-bed event, but one hook config
        # covers every bed — like the other
        # per-bed chaos hooks — and the
        # payload names the beds the event
        # covers.
        self.acute_mesenteric_ischemia_hooks = (
            validate_acute_mesenteric_ischemia_hooks(
                acute_mesenteric_ischemia_hooks
            )
        )
        # Every acute-mesenteric-ischemia hook
        # event this run — the audit trail.
        self.acute_mesenteric_ischemia_events = []
        # Acute-cholangitis hooks:
        # one shared object for the whole ward
        # (a webhook URL and/or an in-process
        # callback), invoked when acute
        # cholangitis starts or ends.
        # Off by default. The ward owns the
        # object: an
        # acute-cholangitis window is
        # a per-bed event, but one hook config
        # covers every bed — like the other
        # per-bed chaos hooks — and the
        # payload names the beds the event
        # covers.
        self.acute_cholangitis_hooks = (
            validate_acute_cholangitis_hooks(
                acute_cholangitis_hooks
            )
        )
        # Every acute-cholangitis hook
        # event this run — the audit trail.
        self.acute_cholangitis_events = []
        # Hemolytic-transfusion-reaction hooks:
        # one shared object for the whole ward
        # (a webhook URL and/or an in-process
        # callback), invoked when a hemolytic
        # transfusion reaction starts or ends.
        # Off by default. The ward owns the
        # object: a
        # hemolytic-transfusion-reaction window is
        # a per-bed event, but one hook config
        # covers every bed — like the other
        # per-bed chaos hooks — and the
        # payload names the beds the event
        # covers.
        self.hemolytic_transfusion_reaction_hooks = (
            validate_hemolytic_transfusion_reaction_hooks(
                hemolytic_transfusion_reaction_hooks
            )
        )
        # Every hemolytic-transfusion-reaction hook
        # event this run — the audit trail.
        self.hemolytic_transfusion_reaction_events = []
        # Alarm-storm detection: how many alarms in how long
        # counts as a storm (defaults: 10 alarms in 60 s).
        # The detector watches the alarms the monitors raise
        # each tick, so it needs no chaos event — a storm is
        # recognised from the alarm traffic itself, whatever
        # caused it.
        self.alarm_storm = validate_alarm_storm(alarm_storm)
        # A per-bed threshold for a bed the ward does not
        # have would silently never fire, so fail fast
        # instead of letting a typoed bed number pass.
        for bed in self.alarm_storm[
            "slowest_bed_alert_threshold_s_by_bed"
        ]:
            if bed >= beds:
                raise ValueError(
                    "alarm_storm"
                    " slowest_bed_alert_threshold_s_by_bed"
                    " has no bed %d in a %d-bed ward"
                    % (bed, beds)
                )
        # The same for a per-bed-per-shift threshold: a bed
        # the ward does not have would silently never fire.
        for bed in self.alarm_storm[
            "slowest_bed_alert_threshold_s_by_bed_and_shift"
        ]:
            if bed >= beds:
                raise ValueError(
                    "alarm_storm"
                    " slowest_bed_alert_threshold_s_by_bed_and_shift"
                    " has no bed %d in a %d-bed ward"
                    % (bed, beds)
                )
        # Alarm-storm hooks: one shared object for the whole
        # ward (a webhook URL and/or an in-process callback),
        # invoked when a storm starts or ends. Off by default.
        # The ward owns the object: a storm is a ward-level
        # event, and the payload names the beds that raised
        # the alarms.
        self.alarm_storm_hooks = (
            validate_alarm_storm_hooks(
                alarm_storm_hooks
            )
        )
        # Every alarm-storm hook event this run — the audit
        # trail for the alarm-storm hooks.
        self.alarm_storm_events = []
        # The beds whose slowest-bed alert has already fired
        # its hook event this run — one event per crossing of
        # the threshold, re-armed when a bed's mean drops
        # back below it, so a bed that falls behind again
        # pages again.
        self._slowest_bed_alerted = set()
        # Every slowest-bed alert episode this run, oldest
        # first — one entry per crossing of the threshold,
        # with when the bed crossed, its mean and longest
        # time to ack then, the threshold, and how many
        # storms it raised in and cleared, plus when it
        # cleared (null while the episode is still open)
        # and the same figures at the clearing tick — so a
        # dashboard can see each bed's crossings and
        # clearings this run without scanning the event
        # list.
        self._slowest_bed_alert_episodes = []
        # The same episodes split by shift — one entry per
        # crossing of the threshold on one shift, with the
        # shift that raised it, so a bed that is slow on
        # nights but fine on days leaves a night episode
        # and no day one. An episode opens when the bed's
        # mean on that shift newly crosses the threshold
        # and closes when it drops back below it on that
        # same shift.
        self._slowest_bed_alert_episodes_by_shift = []
        # The (bed, shift) pairs whose slowest-bed alert
        # has already opened an episode — one per shift,
        # re-armed when the bed's mean on that shift drops
        # back below the threshold, so a bed that falls
        # behind again on the same shift opens a fresh
        # episode there.
        self._slowest_bed_alerted_by_shift = {
            "day": set(),
            "night": set(),
        }
        # Every storm that has ended this run, in order — the
        # acknowledgement record for each: when it started and
        # ended, how many alarms it raised, how many of them
        # the nurses on duty have acknowledged, when the last
        # one was acked, and how many were still pending when
        # the storm ended. A storm that is still open lives in
        # ``_alarm_storm_open``, not here.
        self.alarm_storm_history = []
        # The alarms raised inside the detector's trailing
        # window — (t, bed, alarm) per raise, oldest first —
        # and the storm open right now, if any: when it
        # started, the most alarms ever inside the window
        # during it, how many alarms have been raised since
        # it started, and which beds raised them. The open
        # storm also carries its acknowledgement state —
        # how many of its alarms have been acked, which are
        # still outstanding, and when the last ack landed —
        # so the summary can show its progress while it is
        # still open.
        self._alarm_storm_raised = deque()
        self._alarm_storm_open = None
        # The priority order last sent to the hooks (empty
        # before the first ready bed), and every order change
        # this run — the audit trail for the priority hooks.
        # ``_last_priority_rank`` maps each bed currently in
        # the order to its 1-based rank, and
        # ``_last_priority_flip`` maps it to the NEWS2 at the
        # flip that made it ready; together they let
        # :meth:`_check_priority_order` record, per bed, how
        # its rank changed. ``priority_rank_history`` is the
        # per-bed history: one entry per rank change, with the
        # new rank (null when the bed leaves the order), the
        # NEWS2 at the flip, and when it changed.
        self._last_priority_order = []
        self._last_priority_rank = {}
        self._last_priority_flip = {}
        self.priority_events = []
        self.priority_rank_history = []
        if discharge_planning is None:
            self.discharge_planner = DischargePlanner()
        elif isinstance(discharge_planning, DischargePlanner):
            self.discharge_planner = discharge_planning
        elif isinstance(discharge_planning, dict):
            self.discharge_planner = DischargePlanner(**discharge_planning)
        else:
            raise ValueError(
                "discharge_planning must be a DischargePlanner or a dict, got %r"
                % (discharge_planning,)
            )
        for order in self.discharge_planner.scheduled_orders:
            if not 0 <= order["bed"] < beds:
                raise ValueError(
                    "discharge order targets bed %r, ward has %d beds"
                    % (order["bed"], beds)
                )
        self.rng = random.Random(seed)
        if triage is None:
            self.triage = TriageQueue(
                rng=self.rng,
                boarding_full_hooks=self.boarding_full_hooks,
                wait_time_hooks=self.wait_time_hooks,
            )
        elif isinstance(triage, TriageQueue):
            self.triage = triage
            # A triage queue built elsewhere (e.g. by load_scenario)
            # gets this ward's seeded RNG for its walk-in arrivals,
            # so a seeded run reproduces the same arrivals.
            if self.triage.poisson is not None:
                self.triage.poisson.rng = self.rng
            if self.boarding_full_hooks.configured:
                self.triage.boarding_full_hooks = self.boarding_full_hooks
            if self.wait_time_hooks.configured:
                self.triage.wait_time_hooks = self.wait_time_hooks
        elif isinstance(triage, dict):
            kwargs = dict(triage)
            kwargs.setdefault("rng", self.rng)
            kwargs.setdefault(
                "boarding_full_hooks", self.boarding_full_hooks
            )
            kwargs.setdefault("wait_time_hooks", self.wait_time_hooks)
            self.triage = TriageQueue(**kwargs)
        else:
            raise ValueError("triage must be a TriageQueue or a dict, got %r" % (triage,))
        self.boarding_full_hooks = self.triage.boarding_full_hooks
        self.wait_time_hooks = self.triage.wait_time_hooks
        self.cleaning_s = float(cleaning_s)
        profiles = profiles or []
        for p in profiles:
            if p not in PROFILES:
                raise ValueError("unknown profile: %r" % p)
        acuities = acuities or []
        for a in acuities:
            validate_acuity(a)
        consciousness = consciousness or []
        for c in consciousness:
            validate_consciousness(c)
        consciousness_dynamics = consciousness_dynamics or []
        for d in consciousness_dynamics:
            validate_consciousness_dynamics(d)
        if staffing is None:
            self.staffing = Staffing()
        elif isinstance(staffing, Staffing):
            self.staffing = staffing
        elif isinstance(staffing, dict):
            self.staffing = Staffing(**staffing)
        else:
            raise ValueError("staffing must be a Staffing or a dict, got %r" % (staffing,))
        # Every acknowledged alarm is reported back here, so the
        # ward can tell which of a storm's alarms the nurses on
        # duty have got to and which are still outstanding.
        self.staffing.on_ack = self._on_alarm_acknowledged
        self.beds = beds
        self.rate_hz = rate_hz
        self.partitioned = False
        self.elapsed = 0.0
        self.timeline = timeline
        if timeline is not None and timeline.max_beds > beds:
            raise ValueError(
                "timeline targets %d beds, ward has %d beds" % (timeline.max_beds, beds)
            )
        self.monitors = []
        for i in range(beds):
            profile = profiles[i] if i < len(profiles) else DEFAULT_PROFILES[i % len(DEFAULT_PROFILES)]
            acuity = acuities[i] if i < len(acuities) else 3
            bed_meds = meds[i] if meds is not None and i < len(meds) else None
            on_oxygen = oxygen[i] if oxygen is not None and i < len(oxygen) else False
            bed_infusion = (
                infusions[i]
                if infusions is not None and i < len(infusions)
                else None
            )
            bed_ventilator = (
                ventilators[i]
                if ventilators is not None and i < len(ventilators)
                else False
            )
            bed_dialysis = (
                dialysis[i]
                if dialysis is not None and i < len(dialysis)
                else False
            )
            bed_consciousness = (
                consciousness[i]
                if consciousness is not None and i < len(consciousness)
                else "alert"
            )
            bed_dynamics = (
                consciousness_dynamics[i]
                if consciousness_dynamics is not None
                and i < len(consciousness_dynamics)
                else None
            )
            bed_labs = (
                labs[i]
                if labs is not None and i < len(labs)
                else None
            )
            monitor = Monitor(i, profile, rng=self.rng, acuity=acuity, meds=bed_meds, on_oxygen=on_oxygen, infusion=bed_infusion, on_ventilator=bed_ventilator, on_dialysis=bed_dialysis, consciousness=bed_consciousness, consciousness_dynamics=bed_dynamics, news2_trend=self.news2_trend, trend_alert_hooks=self.trend_alert_hooks, escalation_hooks=self.escalation_hooks, missed_dose_hooks=self.missed_dose_hooks, discharge_readiness_hooks=self.discharge_readiness_hooks, labs=bed_labs)
            # With a timeline, beds start unadmitted and come online as
            # the timeline admits them; without one, all beds start open.
            if timeline is not None:
                monitor.admitted = False
            self.monitors.append(monitor)
        self.chaos = ChaosEngine(chaos or [])
        # Discharges held by a bed-blocker event this run: a
        # discharge attempted while its bed was blocked counts
        # once, when it is first held — a second attempt during
        # the same block does not count again.
        self.bed_blocker_held = 0
        for ev in self.chaos.events:
            for b in ev.targets(self):
                if not 0 <= b < beds:
                    raise ValueError("chaos event targets bed %r, ward has %d beds" % (b, beds))
        self._thread = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self.latest = None
        self.recorder = recorder

    def tick(self, dt=None):
        dt = dt if dt is not None else 1.0 / self.rate_hz
        self.elapsed = round(self.elapsed + dt, 3)
        self.chaos.apply(self, self.elapsed, dt)
        # Staff shortage: staff lost to an active shortage event
        # come off the effective roster before anything in this
        # tick reads the load factor, so alarms raised and checks
        # scheduled now already feel the sick call.
        self.staffing.shortage = self.chaos.shortage(self, self.elapsed)
        # Bed blocker: a discharge held by a block goes through
        # the tick its block ends, so the patient leaves as soon
        # as the bed is usable again instead of waiting for a new
        # order. Runs before the discharge planner, so a planned
        # order due on the same tick sees the bed unblocked.
        self._release_blocked_discharges()
        # Discharge planning: orders due now are placed, and orders
        # whose expected time has arrived are discharged — or queued
        # behind a full cleaning roster until a slot frees up.
        self.discharge_planner.tick(self.elapsed, self)
        # Cleaning slots freed by now (a bed's turnover ends when
        # ``now`` reaches its cleaning time, by the state check, not
        # by the monitor loop below) go to queued discharges, in
        # discharge-priority order — before the monitor loop runs,
        # so the snapshot is consistent within the tick.
        self._start_queued_cleanings()
        if self.timeline is not None:
            for i, m in enumerate(self.monitors):
                if not m.admitted:
                    admitted_at = self.timeline.admission_time(i)
                    # A bed still being cleaned is not re-admitted, even
                    # if its timeline admission time has passed; it comes
                    # back once turnover finishes.
                    if (
                        admitted_at is not None
                        and admitted_at <= self.elapsed
                        and m.state(self.elapsed) == "available"
                    ):
                        m.admitted = True
        # Triage: scheduled arrivals join the queue, walk-ins arrive
        # by the Poisson process at the ward clock hour's rate, then
        # waiting patients take any bed that has become available (a
        # discharge plus its cleaning leaves the bed available; the
        # timeline above already had first claim on it this tick).
        hour = (self.staffing.start_hour + self.elapsed / 3600.0) % 24
        self.triage.process_arrivals(self.elapsed, hour)
        self.triage.process_poisson_arrivals(self.elapsed, dt, hour)
        self.triage.admit_available(self.elapsed, self)
        # After admissions: a patient still waiting past their
        # acuity's threshold raises a wait-time alarm.
        self.triage.check_wait_alarms(self.elapsed)
        readings = []
        online = []
        occupied = sum(1 for m in self.monitors if m.admitted)
        load_factor = self.staffing.load_factor(occupied, self.elapsed)
        stockouts = self.chaos.stockouts(self, self.elapsed)
        for m in self.monitors:
            # Medication first, so a missed dose raises its alarm in
            # this tick's reading rather than the next one.
            m.meds_tick(self.elapsed, load_factor, stockouts.get(m.bed_id, ()))
            r = m.tick(self.elapsed, dt, load_factor=load_factor)
            if r is None:
                entry = {"bed": m.bed_id, "online": False, "t": self.elapsed}
                if m.power_dark(self.elapsed):
                    entry["power_dark"] = True
                if not m.admitted:
                    entry["admitted"] = False
                    entry["state"] = m.state(self.elapsed)
                readings.append(entry)
            else:
                r["online"] = True
                r["discharge_ready"] = m.discharge_ready(
                    self.elapsed, self.readiness.stable_window_s
                )
                readings.append(r)
                online.append(m.bed_id)
            # Discharge-readiness flips: one event (and one hook
            # delivery) per transition, in the tick it happens —
            # so a bed that goes quiet while its monitor is
            # offline still flips on schedule, and the flag in
            # the summary and the flip history never disagree.
            if m.admitted:
                m.note_readiness(
                    self.elapsed,
                    m.discharge_ready(
                        self.elapsed, self.readiness.stable_window_s
                    ),
                )
        # Oxygen-outage floor hits: a patient on oxygen whose
        # deficit reached the floor fires one hook event, in the
        # tick the floor is reached — after the monitor loop, so
        # this tick's deficit is already in.
        self._check_oxygen_floor_hits()
        # Lab-overdue transitions: a result going overdue, or
        # landing after being overdue, fires one hook event —
        # after the monitor loop, so this tick's lab state is
        # already in.
        self._check_lab_overdue_transitions()
        # NEWS2-driven staffing escalation: with this tick's
        # scores in, count the deterioration episodes open at
        # high risk — at the threshold the ward calls in extra
        # nurses, so the load factor (and the ack, check, and
        # response clocks that run on it) improves from this tick
        # on, and every open high episode is flagged as covered.
        # Runs before the staffing tick, so the checks scheduled
        # now already use the improved factor.
        open_high = self.open_high_episodes()
        self.staffing_escalation.tick(self.elapsed, open_high)
        self.staffing.escalation_nurses = (
            self.staffing_escalation.extra_nurses_now
        )
        if self.staffing_escalation.active:
            for bed_id in open_high:
                self.monitors[bed_id].mark_staffing_escalated()
        self.staffing.tick(self.elapsed, occupied, online)
        for m in self.monitors:
            for alarm in m.raised_this_tick:
                self.staffing.alarm_raised(m.bed_id, alarm, self.elapsed, occupied)
        # Alarm-storm detection: with this tick's raises in, count
        # the alarms inside the trailing window — a burst crossing
        # the threshold starts a storm, and the count falling back
        # below it ends one. Runs after the staffing loop, so the
        # same raises feed both, and before the snapshot, so the
        # event is in it.
        self._check_alarm_storm()
        # Slowest-bed alert hooks: with this tick's acks in — the
        # staffing tick above has already acknowledged what the
        # nurses got to, and the storm check above has settled
        # this tick's storms — a bed whose mean time to ack has
        # just crossed the threshold fires its hook event now,
        # in this tick, not when the storm ends.
        self._check_slowest_bed_alerts()
        # Discharge paperwork timing: a bed flagged ready starts
        # its paperwork clock, and one that stops being ready (or
        # leaves) drops it until it flags ready again — so the
        # planner can measure ready -> order and ready -> discharge.
        for m in self.monitors:
            if (
                m.admitted
                and m.discharge_ready(
                    self.elapsed, self.readiness.stable_window_s
                )
            ):
                self.discharge_planner.note_ready(m.bed_id, self.elapsed)
            else:
                self.discharge_planner.note_not_ready(m.bed_id)
        # Discharge-readiness-driven workflow: when auto-ordering is
        # on, a bed flagged discharge-ready gets a discharge-planning
        # order at once — one per stay, never a second while a live
        # order already covers the bed — and a bed that stops being
        # ready has its live auto order cancelled, so the ward does
        # not send home a patient who just deteriorated. Manual and
        # scheduled orders are never cancelled here: they are a
        # doctor's order, not the ward's. A cancelled auto order
        # leaves the bed free to get a fresh one when it flags
        # ready again. Beds that flag ready on the same tick raise
        # their orders in discharge-priority order — safest first —
        # not bed order, so the safest patient is first in line
        # when a cleaning slot is scarce. Placed after the monitor
        # loop so this tick's readiness already reflects the latest
        # vitals and doses, and before the snapshot so the order is
        # in it.
        if self.readiness.auto_order:
            # The priority ranking for this tick's newly ready beds:
            # the same NEWS2-at-flip order the discharge-priority
            # view serves. A bed flagging ready this tick already
            # has its flip in the history (the monitor loop above
            # recorded it), so it is in the ranking; the fallback
            # only guards against a bed the ranking missed, which
            # goes last in bed order.
            priority = {
                e["bed"]: i
                for i, e in enumerate(self._priority_entries())
            }
            newly_ready = []
            for m in self.monitors:
                if not m.admitted:
                    continue
                if m.discharge_ready(
                    self.elapsed, self.readiness.stable_window_s
                ):
                    if not self.discharge_planner.has_live_order(m.bed_id):
                        newly_ready.append(m.bed_id)
                else:
                    self.discharge_planner.cancel_auto_orders(
                        m.bed_id, self.elapsed
                    )
            newly_ready.sort(key=lambda bed: (priority.get(bed, 1e9), bed))
            for bed in newly_ready:
                self.discharge_planner.place_order(
                    bed,
                    self.elapsed,
                    lead_time_s=self.readiness.auto_order_lead_time_s,
                    source="auto",
                )
        # Discharge-priority order: a change since the last
        # emitted order — a bed becoming ready, a ready bed
        # leaving, or the ranking reordering — fires the
        # priority hooks once, with the new order. Checked
        # after the monitor loop and the auto-order workflow,
        # so this tick's readiness and discharges are already
        # in, and before the snapshot, so the event is in it.
        # A tick where the order is unchanged fires nothing.
        self._check_priority_order()
        snap = {"t": self.elapsed, "beds": readings, "staffing": self.staffing_summary(), "turnover": self.turnover_summary(), "meds": self.meds_summary(), "triage": self.triage_summary(), "arrivals": self.arrivals_summary(), "discharge": self.discharge_summary(), "discharge_readiness": self.readiness_summary(), "discharge_priority": self.discharge_priority_summary(), "early_warning": self.early_warning_summary(), "sensor_drift": self.sensor_drift_summary(), "bed_blocker": self.bed_blocker_summary(), "oxygen_outage": self.oxygen_outage_summary(), "power_outage": self.power_outage_summary(), "network_outage": self.network_outage_summary(), "medication_stockout": self.medication_stockout_summary(), "pump_failure": self.pump_failure_summary(), "lab_delay": self.lab_delay_summary(), "ventilator_failure": self.ventilator_failure_summary(), "dialysis_failure": self.dialysis_failure_summary(), "cardiac_arrest": self.cardiac_arrest_summary(), "sepsis": self.sepsis_summary(), "anaphylaxis": self.anaphylaxis_summary(), "hemorrhage": self.hemorrhage_summary(), "cold_exposure": self.cold_exposure_summary(), "heat_exposure": self.heat_exposure_summary(), "smoke_inhalation": self.smoke_inhalation_summary(), "opioid_overdose": self.opioid_overdose_summary(), "pulmonary_embolism": self.pulmonary_embolism_summary(), "stroke": self.stroke_summary(), "hypoglycemia": self.hypoglycemia_summary(), "hyperkalemia": self.hyperkalemia_summary(), "status_epilepticus": self.status_epilepticus_summary(), "diabetic_ketoacidosis": self.diabetic_ketoacidosis_summary(), "thyroid_storm": self.thyroid_storm_summary(), "malignant_hyperthermia": self.malignant_hyperthermia_summary(), "tension_pneumothorax": self.tension_pneumothorax_summary(), "adrenal_crisis": self.adrenal_crisis_summary(), "cardiogenic_shock": self.cardiogenic_shock_summary(), "pericardial_tamponade": self.pericardial_tamponade_summary(), "asthma_exacerbation": self.asthma_exacerbation_summary(), "serotonin_syndrome": self.serotonin_syndrome_summary(), "myocardial_infarction": self.myocardial_infarction_summary(), "aortic_dissection": self.aortic_dissection_summary(), "carbon_monoxide_poisoning": self.carbon_monoxide_poisoning_summary(), "bacterial_meningitis": self.bacterial_meningitis_summary(), "acute_pancreatitis": self.acute_pancreatitis_summary(), "acute_cholecystitis": self.acute_cholecystitis_summary(), "acute_appendicitis": self.acute_appendicitis_summary(), "acute_diverticulitis": self.acute_diverticulitis_summary(), "pyelonephritis": self.pyelonephritis_summary(), "acute_pneumonia": self.acute_pneumonia_summary(), "copd_exacerbation": self.copd_exacerbation_summary(), "acute_heart_failure": self.acute_heart_failure_summary(), "alcohol_withdrawal": self.alcohol_withdrawal_summary(), "bowel_obstruction": self.bowel_obstruction_summary(), "acute_kidney_injury": self.acute_kidney_injury_summary(), "rhabdomyolysis": self.rhabdomyolysis_summary(), "acute_liver_failure": self.acute_liver_failure_summary(), "necrotizing_fasciitis": self.necrotizing_fasciitis_summary(), "toxic_shock_syndrome": self.toxic_shock_syndrome_summary(), "myxedema_coma": self.myxedema_coma_summary(), "acute_respiratory_distress_syndrome": self.acute_respiratory_distress_syndrome_summary(), "hypertensive_emergency": self.hypertensive_emergency_summary(), "neuroleptic_malignant_syndrome": self.neuroleptic_malignant_syndrome_summary(), "acute_mesenteric_ischemia": self.acute_mesenteric_ischemia_summary(), "acute_cholangitis": self.acute_cholangitis_summary(), "hemolytic_transfusion_reaction": self.hemolytic_transfusion_reaction_summary(), "partition": self.partition_summary(), "dropout": self.dropout_summary(), "stale": self.stale_summary(), "alarm_storm": self.alarm_storm_summary()}
        with self._lock:
            self.latest = snap
        if self.recorder is not None:
            self.recorder.record(snap)
        return snap

    def snapshot(self):
        """Most recent snapshot, or None before the first tick."""
        with self._lock:
            return self.latest

    def sensor_drift_summary(self):
        """Per-bed sensor-drift state and ward totals.

        ``beds`` carries each bed's accumulated bias per vital
        (empty while its sensor is clean); ``beds_drifting``
        counts the beds with any bias, and ``max_bias`` is the
        largest absolute bias on any bed per vital, so a client
        can see at a glance how far the ward's sensors have
        wandered. The bias is a property of the sensor, not the
        patient: it stays after the drift event ends and is
        cleared only when a new patient is admitted to the bed.
        ``event_count`` counts every sensor-drift hook event this
        run — drift starts and drift ends — and ``events`` lists
        them, each with the tick, the drift window, and whether
        the ward's hooks were invoked for it (``hook_invoked``)
        and the retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``sensor_drift_hooks`` carries the hook totals: whether
        any hook is configured, how many hook deliveries were
        invoked, how many failed, how many retries were spent,
        and how many deliveries eventually landed.
        """
        beds = [m.sensor_drift_detail() for m in self.monitors]
        max_bias = {}
        for b in beds:
            for vital, bias in b["drift"].items():
                if abs(bias) > abs(max_bias.get(vital, 0.0)):
                    max_bias[vital] = bias
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_drifting": sum(1 for b in beds if b["drifting"]),
            "max_bias": max_bias,
            "event_count": len(self.sensor_drift_events),
            "events": [dict(e) for e in self.sensor_drift_events],
            "sensor_drift_hooks": (
                self.sensor_drift_hooks.summary()
            ),
        }

    def _sensor_drift_started(self, event, now):
        """Fire the start hook for one sensor-drift event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_sensor_drift_event(
            "sensor_drift_started", event, now
        )

    def _sensor_drift_ended(self, event, now):
        """Fire the end hook for one sensor-drift event.

        Called by the chaos engine on the first tick after the
        event's window closes.
        """
        self._fire_sensor_drift_event(
            "sensor_drift_ended", event, now
        )

    def _fire_sensor_drift_event(self, kind, event, now):
        """Fire one ward-level sensor-drift hook event.

        The payload carries the event kind, the tick, the
        drift window (``at``, ``ends``, ``duration``), the beds
        it targets, and the drift rates — so a hook can tell a
        ward-wide miscalibration from a single-bed one and know
        how fast the readings are creeping. The event is
        recorded on the audit trail with whether the hook was
        invoked for it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "drift": dict(event.drift),
        }
        self.sensor_drift_events.append(payload)
        result = self.sensor_drift_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _bed_blocker_started(self, event, now):
        """Fire the start hook for one bed-blocker event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_bed_blocker_event(
            "bed_blocker_started", event, now
        )

    def _bed_blocker_ended(self, event, now):
        """Fire the end hook for one bed-blocker event.

        Called by the chaos engine on the first tick after the
        event's window closes.
        """
        self._fire_bed_blocker_event(
            "bed_blocker_ended", event, now
        )

    def _fire_bed_blocker_event(self, kind, event, now):
        """Fire one ward-level bed-blocker hook event.

        The payload carries the event kind, the tick, the
        block window (``at``, ``ends``, ``duration``), the beds
        it targets, and the block reason — so a hook can tell
        a bed waiting for a porter from an isolation clean
        and know how long the bed is out of use. The event is
        recorded on the audit trail with whether the hook was
        invoked for it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "reason": event.reason,
        }
        self.bed_blocker_events.append(payload)
        result = self.bed_blocker_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _network_outage_started(self, event, now):
        """Fire the start hook for one network-outage event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_network_outage_event(
            "network_outage_started", event, now
        )

    def _network_outage_ended(self, event, now):
        """Fire the end hook for one network-outage event.

        Called by the chaos engine on the first tick after the
        event's window closes.
        """
        self._fire_network_outage_event(
            "network_outage_ended", event, now
        )

    def _fire_network_outage_event(self, kind, event, now):
        """Fire one ward-level network-outage hook event.

        The payload carries the event kind, the tick, the
        outage window (``at``, ``ends``, ``duration``), the beds
        it targets, and the outage's backlog cap — so a hook
        can tell a ward-wide link failure from a single-bed one
        and know how many readings the monitors will buffer
        before the oldest starts dropping. The event is
        recorded on the audit trail with whether the hook was
        invoked for it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "network": dict(event.network),
        }
        self.network_outage_events.append(payload)
        result = self.network_outage_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _medication_stockout_started(self, event, now):
        """Fire the start hook for one medication-stockout event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_medication_stockout_event(
            "medication_stockout_started", event, now
        )

    def _medication_stockout_ended(self, event, now):
        """Fire the end hook for one medication-stockout event.

        Called by the chaos engine on the first tick after the
        event's window closes.
        """
        self._fire_medication_stockout_event(
            "medication_stockout_ended", event, now
        )

    def _fire_medication_stockout_event(self, kind, event, now):
        """Fire one ward-level medication-stockout hook event.

        The payload carries the event kind, the tick, the
        stockout window (``at``, ``ends``, ``duration``), the
        beds it targets, and the stockout's medication config —
        the drug, its drift rates, and its recovery rate — so a
        hook can tell a ward-wide stockout from a single-bed
        one and know which drug is out and how fast the
        patients on it will drift off it. The event is recorded
        on the audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "medication": dict(event.medication),
        }
        self.medication_stockout_events.append(payload)
        result = self.medication_stockout_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _pump_failure_started(self, event, now):
        """Fire the start hook for one pump-failure event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_pump_failure_event(
            "pump_failure_started", event, now
        )

    def _pump_failure_ended(self, event, now):
        """Fire the end hook for one pump-failure event.

        Called by the chaos engine on the first tick after the
        event's window closes.
        """
        self._fire_pump_failure_event(
            "pump_failure_ended", event, now
        )

    def _fire_pump_failure_event(self, kind, event, now):
        """Fire one ward-level pump-failure hook event.

        The payload carries the event kind, the tick, the
        failure window (``at``, ``ends``, ``duration``), the
        beds it targets, and the failure's pump config — its
        drift rates and its recovery rate — so a hook can tell
        a ward-wide failure from a single-bed one and know how
        fast the patients on an infusion will drift off it.
        The event is recorded on the audit trail with whether
        the hook was invoked for it, any synchronous error,
        and the retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "pump": dict(event.pump),
        }
        self.pump_failure_events.append(payload)
        result = self.pump_failure_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _lab_delay_started(self, event, now):
        """Fire the start hook for one lab-delay event.

        Called by the chaos engine on the first tick inside
        the event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_lab_delay_event(
            "lab_delay_started", event, now
        )

    def _lab_delay_ended(self, event, now):
        """Fire the end hook for one lab-delay event.

        Called by the chaos engine on the first tick after the
        event's window closes.
        """
        self._fire_lab_delay_event(
            "lab_delay_ended", event, now
        )

    def _fire_lab_delay_event(self, kind, event, now):
        """Fire one ward-level lab-delay hook event.

        The payload carries the event kind, the tick, the
        delay window (``at``, ``ends``, ``duration``), the
        beds it targets, and the delay's lab config — the
        result name and how many seconds late it lands — so
        a hook can tell a ward-wide slow lab from a
        single-bed one and know how long the results it is
        waiting on will be held up. The event is recorded
        on the audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries and
        final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "lab": dict(event.lab),
        }
        self.lab_delay_events.append(payload)
        result = self.lab_delay_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _ventilator_failure_started(self, event, now):
        """Fire the start hook for one ventilator-failure event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_ventilator_failure_event(
            "ventilator_failure_started", event, now
        )

    def _ventilator_failure_ended(self, event, now):
        """Fire the end hook for one ventilator-failure event.

        Called by the chaos engine on the first tick after the
        event's window closes.
        """
        self._fire_ventilator_failure_event(
            "ventilator_failure_ended", event, now
        )

    def _fire_ventilator_failure_event(self, kind, event, now):
        """Fire one ward-level ventilator-failure hook event.

        The payload carries the event kind, the tick, the
        failure window (``at``, ``ends``, ``duration``), the
        beds it targets, and the failure's ventilator config —
        its drift rates and its recovery rate — so a hook can
        tell a ward-wide failure from a single-bed one and know
        how fast the patients on a ventilator will drift off
        support. The event is recorded on the audit trail with
        whether the hook was invoked for it, any synchronous
        error, and the retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "ventilator": dict(event.ventilator),
        }
        self.ventilator_failure_events.append(payload)
        result = self.ventilator_failure_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _dialysis_failure_started(self, event, now):
        """Fire the start hook for one dialysis-failure event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_dialysis_failure_event(
            "dialysis_failure_started", event, now
        )

    def _dialysis_failure_ended(self, event, now):
        """Fire the end hook for one dialysis-failure event.

        Called by the chaos engine on the first tick after the
        event's window closes.
        """
        self._fire_dialysis_failure_event(
            "dialysis_failure_ended", event, now
        )

    def _fire_dialysis_failure_event(self, kind, event, now):
        """Fire one ward-level dialysis-failure hook event.

        The payload carries the event kind, the tick, the
        failure window (``at``, ``ends``, ``duration``), the
        beds it targets, and the failure's dialysis config —
        its drift rates and its recovery rate — so a hook can
        tell a ward-wide failure from a single-bed one and know
        how fast the patients on dialysis will drift off renal
        replacement. The event is recorded on the audit trail
        with whether the hook was invoked for it, any
        synchronous error, and the retries and final delivery
        outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "dialysis": dict(event.dialysis),
        }
        self.dialysis_failure_events.append(payload)
        result = self.dialysis_failure_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _cardiac_arrest_started(self, event, now):
        """Fire the start hook for one cardiac-arrest event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_cardiac_arrest_event(
            "cardiac_arrest_started", event, now
        )

    def _cardiac_arrest_ended(self, event, now):
        """Fire the end hook for one cardiac-arrest event.

        Called by the chaos engine on the first tick after the
        event's window closes — the return of spontaneous
        circulation.
        """
        self._fire_cardiac_arrest_event(
            "cardiac_arrest_ended", event, now
        )

    def _fire_cardiac_arrest_event(self, kind, event, now):
        """Fire one ward-level cardiac-arrest hook event.

        The payload carries the event kind, the tick, the
        arrest window (``at``, ``ends``, ``duration``), the
        beds it targets, and the arrest's cardiac-arrest
        config — its drift rates and its recovery rate — so a
        hook can tell a ward-wide arrest from a single-bed
        one and know how fast the arresting patients will
        drift off a beating heart. The event is recorded on
        the audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries and
        final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "cardiac_arrest": dict(event.cardiac_arrest),
        }
        self.cardiac_arrest_events.append(payload)
        result = self.cardiac_arrest_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _staff_shortage_started(self, event, now):
        """Fire the start hook for one staff-shortage event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_staff_shortage_event(
            "staff_shortage_started", event, now
        )

    def _staff_shortage_ended(self, event, now):
        """Fire the end hook for one staff-shortage event.

        Called by the chaos engine on the first tick after the
        event's window closes.
        """
        self._fire_staff_shortage_event(
            "staff_shortage_ended", event, now
        )

    def _fire_staff_shortage_event(self, kind, event, now):
        """Fire one ward-level staff-shortage hook event.

        The payload carries the event kind, the tick, the
        shortage window (``at``, ``ends``, ``duration``), the
        beds it covers — a shortage is ward-wide, so every
        bed — and the shortage itself, the staff lost by role,
        so a hook can tell a sick nurse from a sick doctor and
        know how thin the roster is. The event is recorded on
        the audit trail with whether the hook was invoked for
        it, any synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "shortage": dict(event.shortage),
        }
        self.staff_shortage_events.append(payload)
        result = self.staff_shortage_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _partition_started(self, event, now):
        """Fire the start hook for one partition event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_partition_event(
            "partition_started", event, now
        )

    def _partition_ended(self, event, now):
        """Fire the end hook for one partition event.

        Called by the chaos engine on the first tick after the
        event's window closes.
        """
        self._fire_partition_event(
            "partition_ended", event, now
        )

    def _fire_partition_event(self, kind, event, now):
        """Fire one ward-level partition hook event.

        The payload carries the event kind, the tick, the
        partition window (``at``, ``ends``, ``duration``), and
        the beds it covers — a partition is ward-wide, so every
        bed — so a hook can tell the outside world the ward
        has gone dark and, on the end event, that it is back.
        The event is recorded on the audit trail with whether
        the hook was invoked for it, any synchronous error,
        and the retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
        }
        self.partition_events.append(payload)
        result = self.partition_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def partition_summary(self):
        """Current partition state and hook event history.

        ``partitioned`` is whether the ward is cut off from the
        server right now; ``event_count`` counts every
        partition hook event this run — partitions starting and
        ending — and ``events`` lists them, each with the tick,
        the partition window, and whether the ward's hooks were
        invoked for it (``hook_invoked``) and the retries and
        final delivery outcome (``hook_retries``,
        ``hook_final_status``); ``partition_hooks`` carries the
        hook totals: whether any hook is configured, how many
        hook deliveries were invoked, how many failed, how many
        retries were spent, and how many deliveries eventually
        landed.
        """
        return {
            "t": self.elapsed,
            "partitioned": self.partitioned,
            "event_count": len(self.partition_events),
            "events": [dict(e) for e in self.partition_events],
            "partition_hooks": (
                self.partition_hooks.summary()
            ),
        }

    def _dropout_started(self, event, now):
        """Fire the start hook for one dropout event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_dropout_event(
            "dropout_started", event, now
        )

    def _dropout_ended(self, event, now):
        """Fire the end hook for one dropout event.

        Called by the chaos engine on the first tick after the
        event's window closes.
        """
        self._fire_dropout_event(
            "dropout_ended", event, now
        )

    def _fire_dropout_event(self, kind, event, now):
        """Fire one per-bed dropout hook event.

        The payload carries the event kind, the tick, the
        dropout window (``at``, ``ends``, ``duration``), and
        the beds it covers — a dropout is per-bed, so only
        the beds the event targets — so a hook can tell the
        outside world a monitor has gone dark and, on the
        end event, that it is back. The event is recorded on
        the audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries and
        final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
        }
        self.dropout_events.append(payload)
        result = self.dropout_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def dropout_summary(self):
        """Current dropout state and hook event history.

        ``offline_beds`` lists the beds whose monitors are
        offline right now; ``event_count`` counts every
        dropout hook event this run — dropouts starting and
        ending — and ``events`` lists them, each with the
        tick, the dropout window, the beds it covers, and
        whether the ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final
        delivery outcome (``hook_retries``,
        ``hook_final_status``); ``dropout_hooks`` carries
        the hook totals: whether any hook is configured, how
        many hook deliveries were invoked, how many failed,
        how many retries were spent, and how many
        deliveries eventually landed.
        """
        return {
            "t": self.elapsed,
            "offline_beds": [
                i
                for i, m in enumerate(self.monitors)
                if m.offline_until is not None
                and self.elapsed < m.offline_until
            ],
            "event_count": len(self.dropout_events),
            "events": [dict(e) for e in self.dropout_events],
            "dropout_hooks": (
                self.dropout_hooks.summary()
            ),
        }

    def _stale_started(self, event, now):
        """Fire the start hook for one stale event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_stale_event(
            "stale_started", event, now
        )

    def _stale_ended(self, event, now):
        """Fire the end hook for one stale event.

        Called by the chaos engine on the first tick after the
        event's window closes.
        """
        self._fire_stale_event(
            "stale_ended", event, now
        )

    def _fire_stale_event(self, kind, event, now):
        """Fire one per-bed stale hook event.

        The payload carries the event kind, the tick, the
        stale window (``at``, ``ends``, ``duration``), and
        the beds it covers — a stale window is per-bed, so
        only the beds the event targets — so a hook can tell
        the outside world a monitor has frozen on its last
        reading and, on the end event, that it is live again.
        The event is recorded on the audit trail with whether
        the hook was invoked for it, any synchronous error,
        and the retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
        }
        self.stale_events.append(payload)
        result = self.stale_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _sepsis_started(self, event, now):
        """Fire the start hook for one sepsis event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_sepsis_event(
            "sepsis_started", event, now
        )

    def _sepsis_ended(self, event, now):
        """Fire the end hook for one sepsis event.

        Called by the chaos engine on the first tick after the
        event's window closes — the patient stabilising on
        treatment.
        """
        self._fire_sepsis_event(
            "sepsis_ended", event, now
        )

    def _fire_sepsis_event(self, kind, event, now):
        """Fire one per-bed sepsis hook event.

        The payload carries the event kind, the tick, the
        sepsis window (``at``, ``ends``, ``duration``), the
        beds it covers, and the sepsis config — its drift
        rates and its recovery rate — so a hook can tell the
        outside world a patient's infection has taken hold
        and, on the end event, that the patient is
        stabilising, and know how fast the septic patient
        will drift and recover. The event is recorded on the
        audit trail with whether the hook was invoked for it,
        any synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "sepsis": dict(event.sepsis),
        }
        self.sepsis_events.append(payload)
        result = self.sepsis_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _anaphylaxis_started(self, event, now):
        """Fire the start hook for one anaphylaxis event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_anaphylaxis_event(
            "anaphylaxis_started", event, now
        )

    def _anaphylaxis_ended(self, event, now):
        """Fire the end hook for one anaphylaxis event.

        Called by the chaos engine on the first tick after the
        event's window closes — the patient stabilising on
        treatment.
        """
        self._fire_anaphylaxis_event(
            "anaphylaxis_ended", event, now
        )

    def _fire_anaphylaxis_event(self, kind, event, now):
        """Fire one per-bed anaphylaxis hook event.

        The payload carries the event kind, the tick, the
        anaphylaxis window (``at``, ``ends``, ``duration``),
        the beds it covers, and the anaphylaxis config — its
        drift rates and its recovery rate — so a hook can
        tell the outside world a patient's allergic reaction
        has taken hold and, on the end event, that the
        patient is stabilising, and know how fast the
        reacting patient will drift and recover. The event
        is recorded on the audit trail with whether the hook
        was invoked for it, any synchronous error, and the
        retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "anaphylaxis": dict(event.anaphylaxis),
        }
        self.anaphylaxis_events.append(payload)
        result = self.anaphylaxis_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _hemorrhage_started(self, event, now):
        """Fire the start hook for one hemorrhage event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_hemorrhage_event(
            "hemorrhage_started", event, now
        )

    def _hemorrhage_ended(self, event, now):
        """Fire the end hook for one hemorrhage event.

        Called by the chaos engine on the first tick after the
        event's window closes — the bleeding being controlled.
        """
        self._fire_hemorrhage_event(
            "hemorrhage_ended", event, now
        )

    def _fire_hemorrhage_event(self, kind, event, now):
        """Fire one per-bed hemorrhage hook event.

        The payload carries the event kind, the tick, the
        hemorrhage window (``at``, ``ends``, ``duration``),
        the beds it covers, and the hemorrhage config — its
        drift rates and its recovery rate — so a hook can
        tell the outside world a patient has started bleeding
        and, on the end event, that the bleeding is
        controlled, and know how fast the bleeding patient
        will drift and recover. The event is recorded on the
        audit trail with whether the hook was invoked for it,
        any synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "hemorrhage": dict(event.hemorrhage),
        }
        self.hemorrhage_events.append(payload)
        result = self.hemorrhage_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _cold_exposure_started(self, event, now):
        """Fire the start hook for one cold-exposure event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_cold_exposure_event(
            "cold_exposure_started", event, now
        )

    def _cold_exposure_ended(self, event, now):
        """Fire the end hook for one cold-exposure event.

        Called by the chaos engine on the first tick after the
        event's window closes — the patient being rewarmed.
        """
        self._fire_cold_exposure_event(
            "cold_exposure_ended", event, now
        )

    def _fire_cold_exposure_event(self, kind, event, now):
        """Fire one per-bed cold-exposure hook event.

        The payload carries the event kind, the tick, the
        cold-exposure window (``at``, ``ends``, ``duration``),
        the beds it covers, and the cold-exposure config — its
        drift rates and its recovery rate — so a hook can
        tell the outside world a patient has been left exposed
        to the cold and, on the end event, that the patient is
        rewarmed, and know how fast the cold patient
        will drift and recover. The event is recorded on the
        audit trail with whether the hook was invoked for it,
        any synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "cold_exposure": dict(event.cold_exposure),
        }
        self.cold_exposure_events.append(payload)
        result = self.cold_exposure_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _heat_exposure_started(self, event, now):
        """Fire the start hook for one heat-exposure event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_heat_exposure_event(
            "heat_exposure_started", event, now
        )

    def _heat_exposure_ended(self, event, now):
        """Fire the end hook for one heat-exposure event.

        Called by the chaos engine on the first tick after the
        event's window closes — the patient being cooled.
        """
        self._fire_heat_exposure_event(
            "heat_exposure_ended", event, now
        )

    def _fire_heat_exposure_event(self, kind, event, now):
        """Fire one per-bed heat-exposure hook event.

        The payload carries the event kind, the tick, the
        heat-exposure window (``at``, ``ends``, ``duration``),
        the beds it covers, and the heat-exposure config — its
        drift rates and its recovery rate — so a hook can
        tell the outside world a patient has been left exposed
        to the heat and, on the end event, that the patient is
        cooled, and know how fast the overheating patient
        will drift and recover. The event is recorded on the
        audit trail with whether the hook was invoked for it,
        any synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "heat_exposure": dict(event.heat_exposure),
        }
        self.heat_exposure_events.append(payload)
        result = self.heat_exposure_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]
    def _smoke_inhalation_started(self, event, now):
        """Fire the start hook for one smoke-inhalation event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_smoke_inhalation_event(
            "smoke_inhalation_started", event, now
        )

    def _smoke_inhalation_ended(self, event, now):
        """Fire the end hook for one smoke-inhalation event.

        Called by the chaos engine on the first tick after the
        event's window closes — the patient reaching clean air.
        """
        self._fire_smoke_inhalation_event(
            "smoke_inhalation_ended", event, now
        )

    def _fire_smoke_inhalation_event(self, kind, event, now):
        """Fire one per-bed smoke-inhalation hook event.

        The payload carries the event kind, the tick, the
        smoke-inhalation window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        smoke-inhalation config — its drift rates and its
        recovery rate — so a hook can tell the outside
        world a patient is breathing smoke and, on the end
        event, that the patient has reached clean air, and
        know how fast the patient will drift and recover.
        The event is recorded on the audit trail with
        whether the hook was invoked for it, any
        synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "smoke_inhalation": dict(event.smoke_inhalation),
        }
        self.smoke_inhalation_events.append(payload)
        result = self.smoke_inhalation_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _opioid_overdose_started(self, event, now):
        """Fire the start hook for one opioid-overdose event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_opioid_overdose_event(
            "opioid_overdose_started", event, now
        )

    def _opioid_overdose_ended(self, event, now):
        """Fire the end hook for one opioid-overdose event.

        Called by the chaos engine on the first tick after the
        event's window closes — the overdose being reversed.
        """
        self._fire_opioid_overdose_event(
            "opioid_overdose_ended", event, now
        )

    def _fire_opioid_overdose_event(self, kind, event, now):
        """Fire one per-bed opioid-overdose hook event.

        The payload carries the event kind, the tick, the
        opioid-overdose window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        opioid-overdose config — its drift rates and its
        recovery rate — so a hook can tell the outside
        world a patient is overdosing on opioids and, on
        the end event, that the overdose has been
        reversed, and know how fast the patient will
        drift and recover. The event is recorded on the
        audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "opioid_overdose": dict(event.opioid_overdose),
        }
        self.opioid_overdose_events.append(payload)
        result = self.opioid_overdose_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _pulmonary_embolism_started(self, event, now):
        """Fire the start hook for one pulmonary-embolism event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_pulmonary_embolism_event(
            "pulmonary_embolism_started", event, now
        )

    def _pulmonary_embolism_ended(self, event, now):
        """Fire the end hook for one pulmonary-embolism event.

        Called by the chaos engine on the first tick after the
        event's window closes — the embolism being treated.
        """
        self._fire_pulmonary_embolism_event(
            "pulmonary_embolism_ended", event, now
        )

    def _fire_pulmonary_embolism_event(self, kind, event, now):
        """Fire one per-bed pulmonary-embolism hook event.

        The payload carries the event kind, the tick, the
        pulmonary-embolism window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        pulmonary-embolism config — its drift rates and
        its recovery rate — so a hook can tell the outside
        world a patient is embolising and, on the end
        event, that the embolism has been treated, and
        know how fast the patient will drift and recover.
        The event is recorded on the audit trail with
        whether the hook was invoked for it, any
        synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "pulmonary_embolism": dict(event.pulmonary_embolism),
        }
        self.pulmonary_embolism_events.append(payload)
        result = self.pulmonary_embolism_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _stroke_started(self, event, now):
        """Fire the start hook for one stroke event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_stroke_event(
            "stroke_started", event, now
        )

    def _stroke_ended(self, event, now):
        """Fire the end hook for one stroke event.

        Called by the chaos engine on the first tick after the
        event's window closes — the stroke being treated.
        """
        self._fire_stroke_event(
            "stroke_ended", event, now
        )

    def _fire_stroke_event(self, kind, event, now):
        """Fire one per-bed stroke hook event.

        The payload carries the event kind, the tick, the
        stroke window (``at``, ``ends``, ``duration``),
        the beds it covers, and the stroke config — its
        drift rates and its recovery rate — so a hook can
        tell the outside world a patient is having a
        stroke and, on the end event, that the stroke
        has been treated, and know how fast the patient
        will drift and recover. The event is recorded on
        the audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "stroke": dict(event.stroke),
        }
        self.stroke_events.append(payload)
        result = self.stroke_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _hypoglycemia_started(self, event, now):
        """Fire the start hook for one hypoglycemia event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_hypoglycemia_event(
            "hypoglycemia_started", event, now
        )

    def _hypoglycemia_ended(self, event, now):
        """Fire the end hook for one hypoglycemia event.

        Called by the chaos engine on the first tick after the
        event's window closes — glucose being given.
        """
        self._fire_hypoglycemia_event(
            "hypoglycemia_ended", event, now
        )

    def _fire_hypoglycemia_event(self, kind, event, now):
        """Fire one per-bed hypoglycemia hook event.

        The payload carries the event kind, the tick, the
        hypoglycemia window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        hypoglycemia config — its drift rates and its
        recovery rate — so a hook can tell the outside
        world a patient's blood glucose has crashed and,
        on the end event, that glucose has been given,
        and know how fast the patient will drift and
        recover. The event is recorded on the audit trail
        with whether the hook was invoked for it, any
        synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "hypoglycemia": dict(event.hypoglycemia),
        }
        self.hypoglycemia_events.append(payload)
        result = self.hypoglycemia_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _hyperkalemia_started(self, event, now):
        """Fire the start hook for one hyperkalemia event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_hyperkalemia_event(
            "hyperkalemia_started", event, now
        )

    def _hyperkalemia_ended(self, event, now):
        """Fire the end hook for one hyperkalemia event.

        Called by the chaos engine on the first tick after the
        event's window closes — potassium being treated.
        """
        self._fire_hyperkalemia_event(
            "hyperkalemia_ended", event, now
        )

    def _fire_hyperkalemia_event(self, kind, event, now):
        """Fire one per-bed hyperkalemia hook event.

        The payload carries the event kind, the tick, the
        hyperkalemia window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        hyperkalemia config — its drift rates and its
        recovery rate — so a hook can tell the outside
        world a patient's serum potassium has climbed
        and, on the end event, that potassium has been
        treated, and know how fast the patient will
        drift and recover. The event is recorded on the
        audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "hyperkalemia": dict(event.hyperkalemia),
        }
        self.hyperkalemia_events.append(payload)
        result = self.hyperkalemia_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _status_epilepticus_started(self, event, now):
        """Fire the start hook for one status-epilepticus event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_status_epilepticus_event(
            "status_epilepticus_started", event, now
        )

    def _status_epilepticus_ended(self, event, now):
        """Fire the end hook for one status-epilepticus event.

        Called by the chaos engine on the first tick after the
        event's window closes — the seizure being stopped.
        """
        self._fire_status_epilepticus_event(
            "status_epilepticus_ended", event, now
        )

    def _fire_status_epilepticus_event(self, kind, event, now):
        """Fire one per-bed status-epilepticus hook event.

        The payload carries the event kind, the tick, the
        status-epilepticus window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        status-epilepticus config — its drift rates and
        its recovery rate — so a hook can tell the
        outside world a patient's seizure will not stop
        and, on the end event, that the seizure has been
        stopped, and know how fast the patient will
        drift and recover. The event is recorded on the
        audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "status_epilepticus": dict(event.status_epilepticus),
        }
        self.status_epilepticus_events.append(payload)
        result = self.status_epilepticus_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _diabetic_ketoacidosis_started(self, event, now):
        """Fire the start hook for one diabetic-ketoacidosis event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_diabetic_ketoacidosis_event(
            "diabetic_ketoacidosis_started", event, now
        )

    def _diabetic_ketoacidosis_ended(self, event, now):
        """Fire the end hook for one diabetic-ketoacidosis event.

        Called by the chaos engine on the first tick after the
        event's window closes — the anion gap closing.
        """
        self._fire_diabetic_ketoacidosis_event(
            "diabetic_ketoacidosis_ended", event, now
        )

    def _fire_diabetic_ketoacidosis_event(self, kind, event, now):
        """Fire one per-bed diabetic-ketoacidosis hook event.

        The payload carries the event kind, the tick, the
        diabetic-ketoacidosis window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        diabetic-ketoacidosis config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient is in ketoacidosis and,
        on the end event, that fluids and insulin have
        closed the anion gap, and know how fast the
        patient will drift and recover. The event is
        recorded on the audit trail with whether the
        hook was invoked for it, any synchronous error,
        and the retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "diabetic_ketoacidosis": dict(
                event.diabetic_ketoacidosis
            ),
        }
        self.diabetic_ketoacidosis_events.append(payload)
        result = self.diabetic_ketoacidosis_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _thyroid_storm_started(self, event, now):
        """Fire the start hook for one thyroid-storm event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_thyroid_storm_event(
            "thyroid_storm_started", event, now
        )

    def _thyroid_storm_ended(self, event, now):
        """Fire the end hook for one thyroid-storm event.

        Called by the chaos engine on the first tick after the
        event's window closes — the storm being brought
        under control.
        """
        self._fire_thyroid_storm_event(
            "thyroid_storm_ended", event, now
        )

    def _fire_thyroid_storm_event(self, kind, event, now):
        """Fire one per-bed thyroid-storm hook event.

        The payload carries the event kind, the tick, the
        thyroid-storm window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        thyroid-storm config — its drift rates and its
        recovery rate — so a hook can tell the outside
        world a patient is in thyroid storm and, on the
        end event, that beta blockade and antithyroid
        treatment have brought the storm under control,
        and know how fast the patient will drift and
        recover. The event is recorded on the audit
        trail with whether the hook was invoked for it,
        any synchronous error, and the retries and
        final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "thyroid_storm": dict(
                event.thyroid_storm
            ),
        }
        self.thyroid_storm_events.append(payload)
        result = self.thyroid_storm_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _malignant_hyperthermia_started(self, event, now):
        """Fire the start hook for one malignant-hyperthermia event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_malignant_hyperthermia_event(
            "malignant_hyperthermia_started", event, now
        )

    def _malignant_hyperthermia_ended(self, event, now):
        """Fire the end hook for one malignant-hyperthermia event.

        Called by the chaos engine on the first tick after the
        event's window closes — dantrolene and cooling
        treating the crisis.
        """
        self._fire_malignant_hyperthermia_event(
            "malignant_hyperthermia_ended", event, now
        )

    def _fire_malignant_hyperthermia_event(self, kind, event, now):
        """Fire one per-bed malignant-hyperthermia hook event.

        The payload carries the event kind, the tick, the
        malignant-hyperthermia window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        malignant-hyperthermia config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient is in malignant
        hyperthermia and, on the end event, that
        dantrolene and cooling have treated the crisis,
        and know how fast the patient will drift and
        recover. The event is recorded on the audit trail
        with whether the hook was invoked for it, any
        synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "malignant_hyperthermia": dict(
                event.malignant_hyperthermia
            ),
        }
        self.malignant_hyperthermia_events.append(payload)
        result = self.malignant_hyperthermia_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _tension_pneumothorax_started(self, event, now):
        """Fire the start hook for one tension-pneumothorax event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_tension_pneumothorax_event(
            "tension_pneumothorax_started", event, now
        )

    def _tension_pneumothorax_ended(self, event, now):
        """Fire the end hook for one tension-pneumothorax event.

        Called by the chaos engine on the first tick after the
        event's window closes — needle decompression and
        chest drainage relieving the tension.
        """
        self._fire_tension_pneumothorax_event(
            "tension_pneumothorax_ended", event, now
        )

    def _fire_tension_pneumothorax_event(self, kind, event, now):
        """Fire one per-bed tension-pneumothorax hook event.

        The payload carries the event kind, the tick, the
        tension-pneumothorax window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        tension-pneumothorax config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient has a tension
        pneumothorax and, on the end event, that needle
        decompression and chest drainage have relieved
        the tension, and know how fast the patient will
        drift and recover. The event is recorded on the
        audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "tension_pneumothorax": dict(
                event.tension_pneumothorax
            ),
        }
        self.tension_pneumothorax_events.append(payload)
        result = self.tension_pneumothorax_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _adrenal_crisis_started(self, event, now):
        """Fire the start hook for one adrenal-crisis event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_adrenal_crisis_event(
            "adrenal_crisis_started", event, now
        )

    def _adrenal_crisis_ended(self, event, now):
        """Fire the end hook for one adrenal-crisis event.

        Called by the chaos engine on the first tick after the
        event's window closes — stress-dose hydrocortisone
        and fluids treating the crisis.
        """
        self._fire_adrenal_crisis_event(
            "adrenal_crisis_ended", event, now
        )

    def _fire_adrenal_crisis_event(self, kind, event, now):
        """Fire one per-bed adrenal-crisis hook event.

        The payload carries the event kind, the tick, the
        adrenal-crisis window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        adrenal-crisis config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient is in adrenal
        crisis and, on the end event, that stress-dose
        hydrocortisone and fluids have treated
        the crisis, and know how fast the patient will
        drift and recover. The event is recorded on the
        audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "adrenal_crisis": dict(
                event.adrenal_crisis
            ),
        }
        self.adrenal_crisis_events.append(payload)
        result = self.adrenal_crisis_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _cardiogenic_shock_started(self, event, now):
        """Fire the start hook for one cardiogenic-shock event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_cardiogenic_shock_event(
            "cardiogenic_shock_started", event, now
        )

    def _cardiogenic_shock_ended(self, event, now):
        """Fire the end hook for one cardiogenic-shock event.

        Called by the chaos engine on the first tick after the
        event's window closes — inotrope support and
        reperfusion stabilising the pump.
        """
        self._fire_cardiogenic_shock_event(
            "cardiogenic_shock_ended", event, now
        )

    def _fire_cardiogenic_shock_event(self, kind, event, now):
        """Fire one per-bed cardiogenic-shock hook event.

        The payload carries the event kind, the tick, the
        cardiogenic-shock window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        cardiogenic-shock config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient is in cardiogenic
        shock and, on the end event, that inotrope
        support and reperfusion have stabilised
        the pump, and know how fast the patient will
        drift and recover. The event is recorded on the
        audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "cardiogenic_shock": dict(
                event.cardiogenic_shock
            ),
        }
        self.cardiogenic_shock_events.append(payload)
        result = self.cardiogenic_shock_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _pericardial_tamponade_started(self, event, now):
        """Fire the start hook for one pericardial-tamponade event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_pericardial_tamponade_event(
            "pericardial_tamponade_started", event, now
        )

    def _pericardial_tamponade_ended(self, event, now):
        """Fire the end hook for one pericardial-tamponade event.

        Called by the chaos engine on the first tick after the
        event's window closes — pericardiocentesis draining
        the sac so the heart can fill again.
        """
        self._fire_pericardial_tamponade_event(
            "pericardial_tamponade_ended", event, now
        )

    def _fire_pericardial_tamponade_event(self, kind, event, now):
        """Fire one per-bed pericardial-tamponade hook event.

        The payload carries the event kind, the tick, the
        pericardial-tamponade window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        pericardial-tamponade config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient is in pericardial
        tamponade and, on the end event, that
        pericardiocentesis has drained the sac, and
        know how fast the patient will drift and
        recover. The event is recorded on the audit
        trail with whether the hook was invoked for it,
        any synchronous error, and the retries and
        final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "pericardial_tamponade": dict(
                event.pericardial_tamponade
            ),
        }
        self.pericardial_tamponade_events.append(payload)
        result = self.pericardial_tamponade_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _asthma_exacerbation_started(self, event, now):
        """Fire the start hook for one asthma-exacerbation event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_asthma_exacerbation_event(
            "asthma_exacerbation_started", event, now
        )

    def _asthma_exacerbation_ended(self, event, now):
        """Fire the end hook for one asthma-exacerbation event.

        Called by the chaos engine on the first tick after the
        event's window closes — bronchodilators and steroids
        opening the airways so the patient can move air again.
        """
        self._fire_asthma_exacerbation_event(
            "asthma_exacerbation_ended", event, now
        )

    def _fire_asthma_exacerbation_event(self, kind, event, now):
        """Fire one per-bed asthma-exacerbation hook event.

        The payload carries the event kind, the tick, the
        asthma-exacerbation window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        asthma-exacerbation config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient is in a severe asthma
        exacerbation and, on the end event, that
        bronchodilators and steroids have opened the
        airways, and know how fast the patient will
        drift and recover. The event is recorded on the
        audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "asthma_exacerbation": dict(
                event.asthma_exacerbation
            ),
        }
        self.asthma_exacerbation_events.append(payload)
        result = self.asthma_exacerbation_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _serotonin_syndrome_started(self, event, now):
        """Fire the start hook for one serotonin-syndrome event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_serotonin_syndrome_event(
            "serotonin_syndrome_started", event, now
        )

    def _serotonin_syndrome_ended(self, event, now):
        """Fire the end hook for one serotonin-syndrome event.

        Called by the chaos engine on the first tick after the
        event's window closes — benzodiazepines and cooling
        settling the syndrome so the patient stabilises.
        """
        self._fire_serotonin_syndrome_event(
            "serotonin_syndrome_ended", event, now
        )

    def _fire_serotonin_syndrome_event(self, kind, event, now):
        """Fire one per-bed serotonin-syndrome hook event.

        The payload carries the event kind, the tick, the
        serotonin-syndrome window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        serotonin-syndrome config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient is in a severe serotonin
        syndrome and, on the end event, that
        benzodiazepines and cooling have settled the
        syndrome, and know how fast the patient will
        drift and recover. The event is recorded on the
        audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "serotonin_syndrome": dict(
                event.serotonin_syndrome
            ),
        }
        self.serotonin_syndrome_events.append(payload)
        result = self.serotonin_syndrome_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _myocardial_infarction_started(self, event, now):
        """Fire the start hook for one myocardial-infarction event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_myocardial_infarction_event(
            "myocardial_infarction_started", event, now
        )

    def _myocardial_infarction_ended(self, event, now):
        """Fire the end hook for one myocardial-infarction event.

        Called by the chaos engine on the first tick after the
        event's window closes — reperfusion therapy
        settling the infarction so the patient stabilises.
        """
        self._fire_myocardial_infarction_event(
            "myocardial_infarction_ended", event, now
        )

    def _fire_myocardial_infarction_event(self, kind, event, now):
        """Fire one per-bed myocardial-infarction hook event.

        The payload carries the event kind, the tick, the
        myocardial-infarction window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        myocardial-infarction config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient is having a myocardial
        infarction and, on the end event, that
        reperfusion therapy has settled the
        infarction, and know how fast the patient will
        drift and recover. The event is recorded on the
        audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "myocardial_infarction": dict(
                event.myocardial_infarction
            ),
        }
        self.myocardial_infarction_events.append(payload)
        result = self.myocardial_infarction_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _aortic_dissection_started(self, event, now):
        """Fire the start hook for one aortic-dissection event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_aortic_dissection_event(
            "aortic_dissection_started", event, now
        )

    def _aortic_dissection_ended(self, event, now):
        """Fire the end hook for one aortic-dissection event.

        Called by the chaos engine on the first tick after the
        event's window closes — impulse control and
        repair settling the dissection so the patient stabilises.
        """
        self._fire_aortic_dissection_event(
            "aortic_dissection_ended", event, now
        )

    def _fire_aortic_dissection_event(self, kind, event, now):
        """Fire one per-bed aortic-dissection hook event.

        The payload carries the event kind, the tick, the
        aortic-dissection window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        aortic-dissection config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient is having a myocardial
        dissection and, on the end event, that
        impulse control and repair have settled
        the dissection, and know how fast the patient will
        drift and recover. The event is recorded on the
        audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "aortic_dissection": dict(
                event.aortic_dissection
            ),
        }
        self.aortic_dissection_events.append(payload)
        result = self.aortic_dissection_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _carbon_monoxide_poisoning_started(self, event, now):
        """Fire the start hook for one poisoning event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_carbon_monoxide_poisoning_event(
            "carbon_monoxide_poisoning_started", event, now
        )

    def _carbon_monoxide_poisoning_ended(self, event, now):
        """Fire the end hook for one poisoning event.

        Called by the chaos engine on the first tick after the
        event's window closes — removal from the source and
        high-flow oxygen settling the poisoning so the patient
        stabilises.
        """
        self._fire_carbon_monoxide_poisoning_event(
            "carbon_monoxide_poisoning_ended", event, now
        )

    def _fire_carbon_monoxide_poisoning_event(self, kind, event, now):
        """Fire one per-bed carbon-monoxide-poisoning hook event.

        The payload carries the event kind, the tick, the
        carbon-monoxide-poisoning window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        carbon-monoxide-poisoning config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient is being poisoned by carbon
        monoxide and, on the end event, that removal from
        the source and high-flow oxygen have settled the
        poisoning, and know how fast the patient will drift
        and recover. The event is recorded on the audit
        trail with whether the hook was invoked for it, any
        synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "carbon_monoxide_poisoning": dict(
                event.carbon_monoxide_poisoning
            ),
        }
        self.carbon_monoxide_poisoning_events.append(payload)
        result = self.carbon_monoxide_poisoning_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _bacterial_meningitis_started(self, event, now):
        """Fire the start hook for one meningitis event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_bacterial_meningitis_event(
            "bacterial_meningitis_started", event, now
        )

    def _bacterial_meningitis_ended(self, event, now):
        """Fire the end hook for one meningitis event.

        Called by the chaos engine on the first tick after the
        event's window closes — antibiotics and supportive
        care settling the meningitis so the patient
        stabilises.
        """
        self._fire_bacterial_meningitis_event(
            "bacterial_meningitis_ended", event, now
        )

    def _fire_bacterial_meningitis_event(self, kind, event, now):
        """Fire one per-bed bacterial-meningitis hook event.

        The payload carries the event kind, the tick, the
        bacterial-meningitis window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        bacterial-meningitis config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient is developing bacterial
        meningitis and, on the end event, that antibiotics
        and supportive care have settled the meningitis,
        and know how fast the patient will drift
        and recover. The event is recorded on the audit
        trail with whether the hook was invoked for it, any
        synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "bacterial_meningitis": dict(
                event.bacterial_meningitis
            ),
        }
        self.bacterial_meningitis_events.append(payload)
        result = self.bacterial_meningitis_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _acute_pancreatitis_started(self, event, now):
        """Fire the start hook for one pancreatitis event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_acute_pancreatitis_event(
            "acute_pancreatitis_started", event, now
        )

    def _acute_pancreatitis_ended(self, event, now):
        """Fire the end hook for one pancreatitis event.

        Called by the chaos engine on the first tick after the
        event's window closes — fluids, analgesia and supportive
        care settling the pancreatitis so the patient
        stabilises.
        """
        self._fire_acute_pancreatitis_event(
            "acute_pancreatitis_ended", event, now
        )

    def _fire_acute_pancreatitis_event(self, kind, event, now):
        """Fire one per-bed acute-pancreatitis hook event.

        The payload carries the event kind, the tick, the
        acute-pancreatitis window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        acute-pancreatitis config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient is developing acute
        pancreatitis and, on the end event, that fluids, analgesia
        and supportive care have settled the pancreatitis,
        and know how fast the patient will drift
        and recover. The event is recorded on the audit
        trail with whether the hook was invoked for it, any
        synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "acute_pancreatitis": dict(
                event.acute_pancreatitis
            ),
        }
        self.acute_pancreatitis_events.append(payload)
        result = self.acute_pancreatitis_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _acute_cholecystitis_started(self, event, now):
        """Fire the start hook for one cholecystitis event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_acute_cholecystitis_event(
            "acute_cholecystitis_started", event, now
        )

    def _acute_cholecystitis_ended(self, event, now):
        """Fire the end hook for one cholecystitis event.

        Called by the chaos engine on the first tick after the
        event's window closes — antibiotics, fluids and supportive
        care settling the cholecystitis so the patient
        stabilises.
        """
        self._fire_acute_cholecystitis_event(
            "acute_cholecystitis_ended", event, now
        )

    def _fire_acute_cholecystitis_event(self, kind, event, now):
        """Fire one per-bed acute-cholecystitis hook event.

        The payload carries the event kind, the tick, the
        acute-cholecystitis window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        acute-cholecystitis config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient is developing acute
        cholecystitis and, on the end event, that antibiotics, fluids
        and supportive care have settled the cholecystitis,
        and know how fast the patient will drift
        and recover. The event is recorded on the audit
        trail with whether the hook was invoked for it, any
        synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "acute_cholecystitis": dict(
                event.acute_cholecystitis
            ),
        }
        self.acute_cholecystitis_events.append(payload)
        result = self.acute_cholecystitis_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _acute_appendicitis_started(self, event, now):
        """Fire the start hook for one appendicitis event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_acute_appendicitis_event(
            "acute_appendicitis_started", event, now
        )

    def _acute_appendicitis_ended(self, event, now):
        """Fire the end hook for one appendicitis event.

        Called by the chaos engine on the first tick after the
        event's window closes — antibiotics, fluids and surgical
        care settling the appendicitis so the patient
        stabilises.
        """
        self._fire_acute_appendicitis_event(
            "acute_appendicitis_ended", event, now
        )

    def _fire_acute_appendicitis_event(self, kind, event, now):
        """Fire one per-bed acute-appendicitis hook event.

        The payload carries the event kind, the tick, the
        acute-appendicitis window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        acute-appendicitis config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient is developing acute
        appendicitis and, on the end event, that antibiotics, fluids
        and surgical care have settled the appendicitis,
        and know how fast the patient will drift
        and recover. The event is recorded on the audit
        trail with whether the hook was invoked for it, any
        synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "acute_appendicitis": dict(
                event.acute_appendicitis
            ),
        }
        self.acute_appendicitis_events.append(payload)
        result = self.acute_appendicitis_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _acute_diverticulitis_started(self, event, now):
        """Fire the start hook for one diverticulitis event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_acute_diverticulitis_event(
            "acute_diverticulitis_started", event, now
        )

    def _acute_diverticulitis_ended(self, event, now):
        """Fire the end hook for one diverticulitis event.

        Called by the chaos engine on the first tick after the
        event's window closes — antibiotics, fluids and bowel
        rest settling the diverticulitis so the patient
        stabilises.
        """
        self._fire_acute_diverticulitis_event(
            "acute_diverticulitis_ended", event, now
        )

    def _fire_acute_diverticulitis_event(self, kind, event, now):
        """Fire one per-bed acute-diverticulitis hook event.

        The payload carries the event kind, the tick, the
        acute-diverticulitis window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        acute-diverticulitis config — its drift rates
        and its recovery rate — so a hook can tell the
        outside world a patient is developing acute
        diverticulitis and, on the end event, that antibiotics, fluids
        and bowel rest have settled the diverticulitis,
        and know how fast the patient will drift
        and recover. The event is recorded on the audit
        trail with whether the hook was invoked for it, any
        synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "acute_diverticulitis": dict(
                event.acute_diverticulitis
            ),
        }
        self.acute_diverticulitis_events.append(payload)
        result = self.acute_diverticulitis_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _pyelonephritis_started(self, event, now):
        """Fire the start hook for one pyelonephritis event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_pyelonephritis_event(
            "pyelonephritis_started", event, now
        )

    def _pyelonephritis_ended(self, event, now):
        """Fire the end hook for one pyelonephritis event.

        Called by the chaos engine on the first tick after the
        event's window closes — antibiotics and fluids
        settling the pyelonephritis so the patient
        stabilises.
        """
        self._fire_pyelonephritis_event(
            "pyelonephritis_ended", event, now
        )

    def _fire_pyelonephritis_event(self, kind, event, now):
        """Fire one per-bed pyelonephritis hook event.

        The payload carries the event kind, the tick, the
        pyelonephritis window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        pyelonephritis config — its drift rates and
        its recovery rate — so a hook can tell the
        outside world a patient is developing
        pyelonephritis and, on the end event, that
        antibiotics and fluids have settled the
        pyelonephritis, and know how fast the patient
        will drift and recover. The event is recorded
        on the audit trail with whether the hook was
        invoked for it, any synchronous error, and the
        retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "pyelonephritis": dict(event.pyelonephritis),
        }
        self.pyelonephritis_events.append(payload)
        result = self.pyelonephritis_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _acute_pneumonia_started(self, event, now):
        """Fire the start hook for one acute-pneumonia event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_acute_pneumonia_event(
            "acute_pneumonia_started", event, now
        )

    def _acute_pneumonia_ended(self, event, now):
        """Fire the end hook for one acute-pneumonia event.

        Called by the chaos engine on the first tick after the
        event's window closes — antibiotics and oxygen
        settling the acute pneumonia so the patient
        stabilises.
        """
        self._fire_acute_pneumonia_event(
            "acute_pneumonia_ended", event, now
        )

    def _fire_acute_pneumonia_event(self, kind, event, now):
        """Fire one per-bed acute-pneumonia hook event.

        The payload carries the event kind, the tick, the
        acute-pneumonia window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        acute-pneumonia config — its drift rates and
        its recovery rate — so a hook can tell the
        outside world a patient is developing acute
        pneumonia and, on the end event, that
        antibiotics and oxygen have settled the acute
        pneumonia, and know how fast the patient
        will drift and recover. The event is recorded
        on the audit trail with whether the hook was
        invoked for it, any synchronous error, and the
        retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "acute_pneumonia": dict(event.acute_pneumonia),
        }
        self.acute_pneumonia_events.append(payload)
        result = self.acute_pneumonia_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _copd_exacerbation_started(self, event, now):
        """Fire the start hook for one COPD-exacerbation event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_copd_exacerbation_event(
            "copd_exacerbation_started", event, now
        )

    def _copd_exacerbation_ended(self, event, now):
        """Fire the end hook for one COPD-exacerbation event.

        Called by the chaos engine on the first tick after the
        event's window closes — bronchodilators, steroids, and
        controlled oxygen settling the COPD exacerbation so
        the patient stabilises.
        """
        self._fire_copd_exacerbation_event(
            "copd_exacerbation_ended", event, now
        )

    def _fire_copd_exacerbation_event(self, kind, event, now):
        """Fire one per-bed COPD-exacerbation hook event.

        The payload carries the event kind, the tick, the
        COPD-exacerbation window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        COPD-exacerbation config — its drift rates and
        its recovery rate — so a hook can tell the
        outside world a patient is having a COPD
        exacerbation and, on the end event, that
        bronchodilators, steroids, and controlled
        oxygen have settled the COPD exacerbation, and
        know how fast the patient will drift and
        recover. The event is recorded on the audit
        trail with whether the hook was invoked for
        it, any synchronous error, and the retries and
        final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "copd_exacerbation": dict(event.copd_exacerbation),
        }
        self.copd_exacerbation_events.append(payload)
        result = self.copd_exacerbation_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _acute_heart_failure_started(self, event, now):
        """Fire the start hook for one acute-heart-failure event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_acute_heart_failure_event(
            "acute_heart_failure_started", event, now
        )

    def _acute_heart_failure_ended(self, event, now):
        """Fire the end hook for one acute-heart-failure event.

        Called by the chaos engine on the first tick after the
        event's window closes — diuretics, vasodilators, and
        oxygen settling the acute heart failure so the
        patient stabilises.
        """
        self._fire_acute_heart_failure_event(
            "acute_heart_failure_ended", event, now
        )

    def _fire_acute_heart_failure_event(self, kind, event, now):
        """Fire one per-bed acute-heart-failure hook event.

        The payload carries the event kind, the tick, the
        acute-heart-failure window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        acute-heart-failure config — its drift rates and
        its recovery rate — so a hook can tell the
        outside world a patient is in acute heart
        failure and, on the end event, that diuretics,
        vasodilators, and oxygen have settled the acute
        heart failure, and know how fast the patient
        will drift and recover. The event is recorded
        on the audit trail with whether the hook was
        invoked for it, any synchronous error, and the
        retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "acute_heart_failure": dict(event.acute_heart_failure),
        }
        self.acute_heart_failure_events.append(payload)
        result = self.acute_heart_failure_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _alcohol_withdrawal_started(self, event, now):
        """Fire the start hook for one alcohol-withdrawal event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_alcohol_withdrawal_event(
            "alcohol_withdrawal_started", event, now
        )

    def _alcohol_withdrawal_ended(self, event, now):
        """Fire the end hook for one alcohol-withdrawal event.

        Called by the chaos engine on the first tick after the
        event's window closes — benzodiazepines and supportive
        care settling the alcohol withdrawal so the
        patient stabilises.
        """
        self._fire_alcohol_withdrawal_event(
            "alcohol_withdrawal_ended", event, now
        )

    def _fire_alcohol_withdrawal_event(self, kind, event, now):
        """Fire one per-bed alcohol-withdrawal hook event.

        The payload carries the event kind, the tick, the
        alcohol-withdrawal window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        alcohol-withdrawal config — its drift rates and
        its recovery rate — so a hook can tell the
        outside world a patient is in alcohol
        withdrawal and, on the end event, that
        benzodiazepines and supportive care have settled
        the alcohol withdrawal, and know how fast the
        patient will drift and recover. The event is
        recorded on the audit trail with whether the hook
        was invoked for it, any synchronous error, and the
        retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "alcohol_withdrawal": dict(event.alcohol_withdrawal),
        }
        self.alcohol_withdrawal_events.append(payload)
        result = self.alcohol_withdrawal_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _bowel_obstruction_started(self, event, now):
        """Fire the start hook for one bowel-obstruction event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_bowel_obstruction_event(
            "bowel_obstruction_started", event, now
        )

    def _bowel_obstruction_ended(self, event, now):
        """Fire the end hook for one bowel-obstruction event.

        Called by the chaos engine on the first tick after the
        event's window closes — nasogastric decompression, IV
        fluids, and surgery settling the bowel obstruction so
        the patient stabilises.
        """
        self._fire_bowel_obstruction_event(
            "bowel_obstruction_ended", event, now
        )

    def _fire_bowel_obstruction_event(self, kind, event, now):
        """Fire one per-bed bowel-obstruction hook event.

        The payload carries the event kind, the tick, the
        bowel-obstruction window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        bowel-obstruction config — its drift rates and
        its recovery rate — so a hook can tell the
        outside world a patient has a bowel
        obstruction and, on the end event, that
        nasogastric decompression, IV fluids, and
        surgery have settled the bowel obstruction,
        and know how fast the patient will drift and
        recover. The event is recorded on the audit
        trail with whether the hook was invoked for
        it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "bowel_obstruction": dict(event.bowel_obstruction),
        }
        self.bowel_obstruction_events.append(payload)
        result = self.bowel_obstruction_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _acute_kidney_injury_started(self, event, now):
        """Fire the start hook for one acute-kidney-injury event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_acute_kidney_injury_event(
            "acute_kidney_injury_started", event, now
        )

    def _acute_kidney_injury_ended(self, event, now):
        """Fire the end hook for one acute-kidney-injury event.

        Called by the chaos engine on the first tick after the
        event's window closes — fluids, stopping nephrotoxic
        drugs, and treating the cause settling the acute
        kidney injury so the patient stabilises.
        """
        self._fire_acute_kidney_injury_event(
            "acute_kidney_injury_ended", event, now
        )

    def _fire_acute_kidney_injury_event(self, kind, event, now):
        """Fire one per-bed acute-kidney-injury hook event.

        The payload carries the event kind, the tick, the
        acute-kidney-injury window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        acute-kidney-injury config — its drift rates and
        its recovery rate — so a hook can tell the
        outside world a patient has acute kidney
        injury and, on the end event, that fluids,
        stopping nephrotoxic drugs, and treating the
        cause have settled the acute kidney injury,
        and know how fast the patient will drift and
        recover. The event is recorded on the audit
        trail with whether the hook was invoked for
        it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "acute_kidney_injury": dict(
                event.acute_kidney_injury
            ),
        }
        self.acute_kidney_injury_events.append(payload)
        result = self.acute_kidney_injury_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _rhabdomyolysis_started(self, event, now):
        """Fire the start hook for one rhabdomyolysis event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_rhabdomyolysis_event(
            "rhabdomyolysis_started", event, now
        )

    def _rhabdomyolysis_ended(self, event, now):
        """Fire the end hook for one rhabdomyolysis event.

        Called by the chaos engine on the first tick after the
        event's window closes — aggressive IV fluids,
        correcting electrolytes, and treating the cause
        settling the rhabdomyolysis so the patient
        stabilises.
        """
        self._fire_rhabdomyolysis_event(
            "rhabdomyolysis_ended", event, now
        )

    def _fire_rhabdomyolysis_event(self, kind, event, now):
        """Fire one per-bed rhabdomyolysis hook event.

        The payload carries the event kind, the tick, the
        rhabdomyolysis window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        rhabdomyolysis config — its drift rates and its
        recovery rate — so a hook can tell the outside
        world a patient has rhabdomyolysis and, on the
        end event, that aggressive IV fluids, correcting
        electrolytes, and treating the cause have settled
        the rhabdomyolysis, and know how fast the patient
        will drift and recover. The event is recorded on
        the audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries and
        final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "rhabdomyolysis": dict(
                event.rhabdomyolysis
            ),
        }
        self.rhabdomyolysis_events.append(payload)
        result = self.rhabdomyolysis_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _acute_liver_failure_started(self, event, now):
        """Fire the start hook for one acute-liver-failure event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_acute_liver_failure_event(
            "acute_liver_failure_started", event, now
        )

    def _acute_liver_failure_ended(self, event, now):
        """Fire the end hook for one acute-liver-failure event.

        Called by the chaos engine on the first tick after the
        event's window closes — liver support, correcting
        electrolytes, and treating the cause settling the
        acute liver failure so the patient stabilises.
        """
        self._fire_acute_liver_failure_event(
            "acute_liver_failure_ended", event, now
        )

    def _fire_acute_liver_failure_event(self, kind, event, now):
        """Fire one per-bed acute-liver-failure hook event.

        The payload carries the event kind, the tick, the
        acute-liver-failure window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        acute-liver-failure config — its drift rates and its
        recovery rate — so a hook can tell the outside
        world a patient has acute liver failure and, on the
        end event, that liver support, correcting
        electrolytes, and treating the cause have settled
        the acute liver failure, and know how fast the
        patient will drift and recover. The event is
        recorded on the audit trail with whether the hook
        was invoked for it, any synchronous error, and the
        retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "acute_liver_failure": dict(
                event.acute_liver_failure
            ),
        }
        self.acute_liver_failure_events.append(payload)
        result = self.acute_liver_failure_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _necrotizing_fasciitis_started(self, event, now):
        """Fire the start hook for one necrotizing-fasciitis event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_necrotizing_fasciitis_event(
            "necrotizing_fasciitis_started", event, now
        )

    def _necrotizing_fasciitis_ended(self, event, now):
        """Fire the end hook for one necrotizing-fasciitis event.

        Called by the chaos engine on the first tick after the
        event's window closes — urgent surgical
        debridement, broad-spectrum antibiotics, and
        fluids settling the necrotizing fasciitis so
        the patient stabilises.
        """
        self._fire_necrotizing_fasciitis_event(
            "necrotizing_fasciitis_ended", event, now
        )

    def _fire_necrotizing_fasciitis_event(self, kind, event, now):
        """Fire one per-bed necrotizing-fasciitis hook event.

        The payload carries the event kind, the tick, the
        necrotizing-fasciitis window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        necrotizing-fasciitis config — its drift rates and its
        recovery rate — so a hook can tell the outside
        world a patient has necrotizing fasciitis and, on the
        end event, that urgent surgical debridement,
        broad-spectrum antibiotics, and fluids have settled
        the necrotizing fasciitis, and know how fast the
        patient will drift and recover. The event is
        recorded on the audit trail with whether the hook
        was invoked for it, any synchronous error, and the
        retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "necrotizing_fasciitis": dict(
                event.necrotizing_fasciitis
            ),
        }
        self.necrotizing_fasciitis_events.append(payload)
        result = self.necrotizing_fasciitis_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _toxic_shock_syndrome_started(self, event, now):
        """Fire the start hook for one toxic-shock-syndrome event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_toxic_shock_syndrome_event(
            "toxic_shock_syndrome_started", event, now
        )

    def _toxic_shock_syndrome_ended(self, event, now):
        """Fire the end hook for one toxic-shock-syndrome event.

        Called by the chaos engine on the first tick after the
        event's window closes — source control and
        clindamycin, antibiotics, fluids, and
        fluids settling the toxic shock syndrome so
        the patient stabilises.
        """
        self._fire_toxic_shock_syndrome_event(
            "toxic_shock_syndrome_ended", event, now
        )

    def _fire_toxic_shock_syndrome_event(self, kind, event, now):
        """Fire one per-bed toxic-shock-syndrome hook event.

        The payload carries the event kind, the tick, the
        toxic-shock-syndrome window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        toxic-shock-syndrome config — its drift rates and its
        recovery rate — so a hook can tell the outside
        world a patient has toxic shock syndrome and, on the
        end event, that source control and clindamycin,
        antibiotics, fluids, and vasopressors have settled
        the toxic shock syndrome, and know how fast the
        patient will drift and recover. The event is
        recorded on the audit trail with whether the hook
        was invoked for it, any synchronous error, and the
        retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "toxic_shock_syndrome": dict(
                event.toxic_shock_syndrome
            ),
        }
        self.toxic_shock_syndrome_events.append(payload)
        result = self.toxic_shock_syndrome_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _myxedema_coma_started(self, event, now):
        """Fire the start hook for one myxedema-coma event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_myxedema_coma_event(
            "myxedema_coma_started", event, now
        )

    def _myxedema_coma_ended(self, event, now):
        """Fire the end hook for one myxedema-coma event.

        Called by the chaos engine on the first tick after the
        event's window closes — levothyroxine,
        hydrocortisone, passive rewarming, and
        ventilatory support settling the
        myxedema coma so the patient stabilises.
        """
        self._fire_myxedema_coma_event(
            "myxedema_coma_ended", event, now
        )

    def _fire_myxedema_coma_event(self, kind, event, now):
        """Fire one per-bed myxedema-coma hook event.

        The payload carries the event kind, the tick, the
        myxedema-coma window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        myxedema-coma config — its drift rates and its
        recovery rate — so a hook can tell the outside
        world a patient has myxedema coma and, on the
        end event, that levothyroxine, hydrocortisone,
        passive rewarming, and ventilatory support have
        settled the myxedema coma, and know how fast the
        patient will drift and recover. The event is
        recorded on the audit trail with whether the hook
        was invoked for it, any synchronous error, and the
        retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "myxedema_coma": dict(
                event.myxedema_coma
            ),
        }
        self.myxedema_coma_events.append(payload)
        result = self.myxedema_coma_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _acute_respiratory_distress_syndrome_started(self, event, now):
        """Fire the start hook for one acute-respiratory-distress-syndrome event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_acute_respiratory_distress_syndrome_event(
            "acute_respiratory_distress_syndrome_started", event, now
        )

    def _acute_respiratory_distress_syndrome_ended(self, event, now):
        """Fire the end hook for one acute-respiratory-distress-syndrome event.

        Called by the chaos engine on the first tick after the
        event's window closes — lung-protective
        ventilation, PEEP, prone positioning, and
        treating the underlying cause settling
        the acute respiratory distress syndrome
        so the patient stabilises.
        """
        self._fire_acute_respiratory_distress_syndrome_event(
            "acute_respiratory_distress_syndrome_ended", event, now
        )

    def _fire_acute_respiratory_distress_syndrome_event(self, kind, event, now):
        """Fire one per-bed acute-respiratory-distress-syndrome hook event.

        The payload carries the event kind, the tick, the
        acute-respiratory-distress-syndrome window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        acute-respiratory-distress-syndrome config — its drift rates and its
        recovery rate — so a hook can tell the outside
        world a patient has acute respiratory
        distress syndrome and, on the end event,
        that lung-protective ventilation, PEEP,
        prone positioning, and treating the
        underlying cause have settled the acute
        respiratory distress syndrome, and know
        how fast the
        patient will drift and recover. The event is
        recorded on the audit trail with whether the hook
        was invoked for it, any synchronous error, and the
        retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "acute_respiratory_distress_syndrome": dict(
                event.acute_respiratory_distress_syndrome
            ),
        }
        self.acute_respiratory_distress_syndrome_events.append(payload)
        result = self.acute_respiratory_distress_syndrome_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _hypertensive_emergency_started(self, event, now):
        """Fire the start hook for one hypertensive-emergency event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_hypertensive_emergency_event(
            "hypertensive_emergency_started", event, now
        )

    def _hypertensive_emergency_ended(self, event, now):
        """Fire the end hook for one hypertensive-emergency event.

        Called by the chaos engine on the first tick after the
        event's window closes — a controlled IV
        antihypertensive infusion, arterial-line
        monitoring, and treating the underlying
        cause settling the hypertensive
        emergency so the patient stabilises.
        """
        self._fire_hypertensive_emergency_event(
            "hypertensive_emergency_ended", event, now
        )

    def _fire_hypertensive_emergency_event(self, kind, event, now):
        """Fire one per-bed hypertensive-emergency hook event.

        The payload carries the event kind, the tick, the
        hypertensive-emergency window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        hypertensive-emergency config — its drift rates and its
        recovery rate — so a hook can tell the outside
        world a patient has hypertensive
        emergency and, on the end event, that a
        controlled IV antihypertensive infusion,
        arterial-line monitoring, and treating
        the underlying cause have settled the
        hypertensive emergency, and know how
        fast the patient will drift and recover.
        The event is recorded on the audit trail
        with whether the hook was invoked for
        it, any synchronous error, and the
        retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "hypertensive_emergency": dict(
                event.hypertensive_emergency
            ),
        }
        self.hypertensive_emergency_events.append(payload)
        result = self.hypertensive_emergency_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _neuroleptic_malignant_syndrome_started(self, event, now):
        """Fire the start hook for one
        neuroleptic-malignant-syndrome event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_neuroleptic_malignant_syndrome_event(
            "neuroleptic_malignant_syndrome_started", event, now
        )

    def _neuroleptic_malignant_syndrome_ended(self, event, now):
        """Fire the end hook for one
        neuroleptic-malignant-syndrome event.

        Called by the chaos engine on the first tick after the
        event's window closes — stopping the
        dopamine antagonist, benzodiazepines,
        active cooling, and supportive care
        settling the neuroleptic malignant
        syndrome so the patient stabilises.
        """
        self._fire_neuroleptic_malignant_syndrome_event(
            "neuroleptic_malignant_syndrome_ended", event, now
        )

    def _fire_neuroleptic_malignant_syndrome_event(self, kind, event, now):
        """Fire one per-bed
        neuroleptic-malignant-syndrome hook event.

        The payload carries the event kind, the tick, the
        neuroleptic-malignant-syndrome window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        neuroleptic-malignant-syndrome config — its drift rates
        and its recovery rate — so a hook can tell the outside
        world a patient has neuroleptic
        malignant syndrome and, on the end event, that stopping
        the dopamine antagonist, benzodiazepines, active
        cooling, and supportive care have settled the
        neuroleptic malignant syndrome, and know how
        fast the patient will drift and recover.
        The event is recorded on the audit trail
        with whether the hook was invoked for
        it, any synchronous error, and the
        retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "neuroleptic_malignant_syndrome": dict(
                event.neuroleptic_malignant_syndrome
            ),
        }
        self.neuroleptic_malignant_syndrome_events.append(payload)
        result = self.neuroleptic_malignant_syndrome_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]


    def _acute_mesenteric_ischemia_started(self, event, now):
        """Fire the start hook for one
        acute-mesenteric-ischemia event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_acute_mesenteric_ischemia_event(
            "acute_mesenteric_ischemia_started", event, now
        )

    def _acute_mesenteric_ischemia_ended(self, event, now):
        """Fire the end hook for one
        acute-mesenteric-ischemia event.

        Called by the chaos engine on the first tick after the
        event's window closes — anticoagulation,
        IV fluids, broad-spectrum antibiotics,
        and urgent revascularisation restoring
        perfusion and settling the acute
        mesenteric ischemia so the patient
        stabilises.
        """
        self._fire_acute_mesenteric_ischemia_event(
            "acute_mesenteric_ischemia_ended", event, now
        )

    def _fire_acute_mesenteric_ischemia_event(self, kind, event, now):
        """Fire one per-bed
        acute-mesenteric-ischemia hook event.

        The payload carries the event kind, the tick, the
        acute-mesenteric-ischemia window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        acute-mesenteric-ischemia config — its drift rates
        and its recovery rate — so a hook can tell the outside
        world a patient has acute mesenteric
        ischemia and, on the end event, that
        anticoagulation, IV fluids,
        broad-spectrum antibiotics, and urgent
        revascularisation have restored
        perfusion and settled the acute
        mesenteric ischemia, and know how fast
        the patient will drift and recover.
        The event is recorded on the audit trail
        with whether the hook was invoked for
        it, any synchronous error, and the
        retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "acute_mesenteric_ischemia": dict(
                event.acute_mesenteric_ischemia
            ),
        }
        self.acute_mesenteric_ischemia_events.append(payload)
        result = self.acute_mesenteric_ischemia_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]


    def _acute_cholangitis_started(self, event, now):
        """Fire the start hook for one
        acute-cholangitis event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_acute_cholangitis_event(
            "acute_cholangitis_started", event, now
        )

    def _acute_cholangitis_ended(self, event, now):
        """Fire the end hook for one
        acute-cholangitis event.

        Called by the chaos engine on the first tick after the
        event's window closes — IV fluids,
        broad-spectrum antibiotics, and urgent
        biliary drainage relieving the
        obstruction and settling the acute
        cholangitis so the patient
        stabilises.
        """
        self._fire_acute_cholangitis_event(
            "acute_cholangitis_ended", event, now
        )

    def _fire_acute_cholangitis_event(self, kind, event, now):
        """Fire one per-bed
        acute-cholangitis hook event.

        The payload carries the event kind, the tick, the
        acute-cholangitis window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        acute-cholangitis config — its drift rates
        and its recovery rate — so a hook can tell the outside
        world a patient has acute cholangitis
        and, on the end event, that
        IV fluids, broad-spectrum antibiotics,
        and urgent biliary drainage have relieved
        the obstruction and settled the acute
        cholangitis, and know how fast
        the patient will drift and recover.
        The event is recorded on the audit trail
        with whether the hook was invoked for
        it, any synchronous error, and the
        retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "acute_cholangitis": dict(
                event.acute_cholangitis
            ),
        }
        self.acute_cholangitis_events.append(payload)
        result = self.acute_cholangitis_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _hemolytic_transfusion_reaction_started(self, event, now):
        """Fire the start hook for one
        hemolytic-transfusion-reaction event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_hemolytic_transfusion_reaction_event(
            "hemolytic_transfusion_reaction_started", event, now
        )

    def _hemolytic_transfusion_reaction_ended(self, event, now):
        """Fire the end hook for one
        hemolytic-transfusion-reaction event.

        Called by the chaos engine on the first tick after the
        event's window closes — stopping the
        transfusion, IV fluids, and supportive
        care halting the hemolysis and settling
        the hemolytic transfusion reaction so
        the patient
        stabilises.
        """
        self._fire_hemolytic_transfusion_reaction_event(
            "hemolytic_transfusion_reaction_ended", event, now
        )

    def _fire_hemolytic_transfusion_reaction_event(self, kind, event, now):
        """Fire one per-bed
        hemolytic-transfusion-reaction hook event.

        The payload carries the event kind, the tick, the
        hemolytic-transfusion-reaction window (``at``, ``ends``,
        ``duration``), the beds it covers, and the
        hemolytic-transfusion-reaction config — its drift rates
        and its recovery rate — so a hook can tell the outside
        world a patient has a hemolytic
        transfusion reaction and, on the end
        event, that stopping the transfusion,
        IV fluids, and supportive care have
        halted the hemolysis and settled the
        hemolytic transfusion reaction, and
        know how fast
        the patient will drift and recover.
        The event is recorded on the audit trail
        with whether the hook was invoked for
        it, any synchronous error, and the
        retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "hemolytic_transfusion_reaction": dict(
                event.hemolytic_transfusion_reaction
            ),
        }
        self.hemolytic_transfusion_reaction_events.append(payload)
        result = self.hemolytic_transfusion_reaction_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def stale_summary(self):
        """Current stale-reading state and hook event history.

        ``beds`` carries each bed's stale state — whether
        its monitor is frozen on its last reading right now
        and when it resumes live readings — ``stale_beds``
        lists the beds frozen right now; ``event_count``
        counts every stale hook event this run — stale
        windows starting and ending — and ``events`` lists
        them, each with the tick, the stale window, the beds
        it covers, and whether the ward's hooks were invoked
        for it (``hook_invoked``) and the retries and final
        delivery outcome (``hook_retries``,
        ``hook_final_status``); ``stale_hooks`` carries the
        hook totals: whether any hook is configured, how many
        hook deliveries were invoked, how many failed, how
        many retries were spent, and how many deliveries
        eventually landed.
        """
        beds = [m.stale_detail(self.elapsed) for m in self.monitors]
        return {
            "t": self.elapsed,
            "beds": beds,
            "stale_beds": [
                b["bed"] for b in beds if b["stale_active"]
            ],
            "event_count": len(self.stale_events),
            "events": [dict(e) for e in self.stale_events],
            "stale_hooks": (
                self.stale_hooks.summary()
            ),
        }

    def _check_alarm_storm(self):
        """Detect an alarm storm from this tick's alarm traffic.

        Every alarm the monitors raised this tick joins the
        trailing window; raises older than ``window_s`` fall
        out of it. The count crossing ``threshold`` starts a
        storm — once, not once a tick — and falling back below
        it ends the storm, so a second burst re-arms and fires
        again. While a storm is open its peak window count, its
        total raises, and its beds keep growing.

        A storm's alarms are the ones inside the window when
        it starts plus every alarm raised while it is open —
        the same alarms its ``total`` counts. Each one is
        acknowledged by the nurse on duty after the staffing
        delay, and the ward tracks which have been acked and
        which are still outstanding: a storm is acknowledged
        when its last alarm is acked, and ``time_to_ack_s``
        measures from the storm's start to that ack. An alarm
        raised before the storm started may already have been
        acked by then — it counts as acked from the start, so
        it never holds a storm open. A storm that ends with
        alarms still outstanding records how many were pending
        at the end; one whose alarms are all acked before the
        run ends is acknowledged, the rest are not — and the
        tick a storm is recognised as acknowledged fires an
        ``alarm_storm_acknowledged`` hook event, so a hook
        hears when the nurses have actually caught up.
        """
        now = self.elapsed
        window_s = self.alarm_storm["window_s"]
        threshold = self.alarm_storm["threshold"]
        raised_now = 0
        for m in self.monitors:
            for alarm in m.raised_this_tick:
                self._alarm_storm_raised.append(
                    (now, m.bed_id, alarm)
                )
                raised_now += 1
        cutoff = now - window_s
        while (
            self._alarm_storm_raised
            and self._alarm_storm_raised[0][0] < cutoff
        ):
            self._alarm_storm_raised.popleft()
        count = len(self._alarm_storm_raised)
        open_storm = self._alarm_storm_open
        if open_storm is None:
            if count >= threshold:
                beds = sorted(
                    {b for _, b, _ in self._alarm_storm_raised}
                )
                # The storm's alarms are the ones in the window
                # — but only the ones still waiting for a nurse
                # are outstanding: an alarm raised more than an
                # ack delay before the storm started has already
                # been acked, so it counts as acked from here.
                pending = self.staffing.pending_alarm_keys()
                keys = {
                    (round(t, 3), b, a)
                    for t, b, a in self._alarm_storm_raised
                }
                outstanding = keys & pending
                # Per-bed acknowledgement state: how many of
                # each bed's storm alarms have been raised and
                # acked, and when that bed's last ack landed.
                # An alarm acked before the storm started counts
                # as acked from here, with no ack time observed
                # — that bed's time to ack is zero unless it
                # raises another alarm while the storm is open.
                bed_acks = {}
                for _, b, _ in self._alarm_storm_raised:
                    entry = bed_acks.setdefault(
                        b,
                        {
                            "alarms_raised": 0,
                            "alarms_acked": 0,
                            "last_ack_t": None,
                        },
                    )
                    entry["alarms_raised"] += 1
                for t, b, a in self._alarm_storm_raised:
                    if (round(t, 3), b, a) not in outstanding:
                        bed_acks[b]["alarms_acked"] += 1
                self._alarm_storm_open = {
                    "started_t": now,
                    "ended_t": None,
                    "duration_s": None,
                    "peak": count,
                    "total": count,
                    "beds": set(beds),
                    "keys": keys,
                    "outstanding": outstanding,
                    "acked": len(keys) - len(outstanding),
                    "bed_acks": bed_acks,
                    "last_ack_t": None,
                    "acknowledged": False,
                    "ack_t": None,
                    "time_to_ack_s": None,
                    "ack_shift": None,
                    "ack_nurses": None,
                    "alarms_pending_at_end": None,
                }
                self._fire_alarm_storm_event(
                    "alarm_storm_started",
                    now,
                    {
                        "threshold": threshold,
                        "window_s": window_s,
                        "alarms_in_window": count,
                        "beds": beds,
                    },
                )
        else:
            open_storm["peak"] = max(open_storm["peak"], count)
            open_storm["total"] += raised_now
            open_storm["beds"].update(
                b for _, b, _ in self._alarm_storm_raised
            )
            for m in self.monitors:
                for alarm in m.raised_this_tick:
                    key = (round(now, 3), m.bed_id, alarm)
                    open_storm["keys"].add(key)
                    open_storm["outstanding"].add(key)
                    entry = open_storm["bed_acks"].setdefault(
                        m.bed_id,
                        {
                            "alarms_raised": 0,
                            "alarms_acked": 0,
                            "last_ack_t": None,
                        },
                    )
                    entry["alarms_raised"] += 1
            if count < threshold:
                open_storm["ended_t"] = now
                open_storm["duration_s"] = round(
                    now - open_storm["started_t"], 3
                )
                open_storm["alarms_pending_at_end"] = len(
                    open_storm["outstanding"]
                )
                self._fire_alarm_storm_event(
                    "alarm_storm_ended",
                    now,
                    {
                        "started_t": open_storm["started_t"],
                        "duration_s": open_storm["duration_s"],
                        "threshold": threshold,
                        "window_s": window_s,
                        "peak_alarms_in_window": open_storm["peak"],
                        "alarms_raised": open_storm["total"],
                        "alarms_pending_at_end": (
                            open_storm["alarms_pending_at_end"]
                        ),
                        "beds": sorted(open_storm["beds"]),
                    },
                )
                # A storm whose alarms are all acked already is
                # acknowledged now — after the ended event, so
                # the audit trail reads started, ended,
                # acknowledged, in that order.
                self._maybe_acknowledge_storm(open_storm)
                self.alarm_storm_history.append(open_storm)
                self._alarm_storm_open = None

    def _on_alarm_acknowledged(self, pending):
        """Record one acknowledged alarm against its storm.

        The staffing model calls this with every alarm it acks
        — the nurse on duty has got to it. If the alarm belongs
        to a storm that is open, or to one that has ended but
        is not yet acknowledged, it stops being outstanding
        for that storm; an ended storm whose last alarm is
        acked here is acknowledged now.
        """
        key = (pending["raised_t"], pending["bed"], pending["alarm"])
        storms = []
        if self._alarm_storm_open is not None:
            storms.append(self._alarm_storm_open)
        storms.extend(
            s for s in self.alarm_storm_history
            if not s["acknowledged"]
        )
        for storm in storms:
            if key in storm["outstanding"]:
                storm["outstanding"].discard(key)
                storm["acked"] += 1
                storm["last_ack_t"] = pending["ack_t"]
                entry = storm["bed_acks"][pending["bed"]]
                entry["alarms_acked"] += 1
                entry["last_ack_t"] = pending["ack_t"]
                self._maybe_acknowledge_storm(storm)

    def _maybe_acknowledge_storm(self, storm):
        """Mark an ended storm acknowledged once its last alarm is acked.

        Only an ended storm can be acknowledged: while it is
        open more alarms may still be raised, so its ack is
        never final. A storm whose alarms were all acked before
        it ended — or before it even started — is acknowledged
        at its start, with a time to ack of zero; otherwise the
        ack lands on the last alarm's ack time, and the record
        names the shift on duty then and how many nurses it
        had — the nurses who cleared the storm.

        Marking a storm acknowledged fires an
        ``alarm_storm_acknowledged`` hook event, once, in the
        tick the acknowledgement is recognised — the tick the
        storm ends, when its alarms were already acked, or the
        tick the last alarm is acked, when it ends with alarms
        still pending. The payload names the storm by when it
        started, carries when it ended and how long it lasted,
        its peak and total raises, how many alarms were acked,
        when the last ack landed and how long that took from
        the storm's start, and the shift on duty then with how
        many nurses it had — and the per-bed acknowledgement
        times, so a hook hears which bed's alarms the nurses
        cleared last.
        """
        if storm["ended_t"] is None or storm["acknowledged"]:
            return
        if storm["outstanding"]:
            return
        storm["acknowledged"] = True
        if storm["last_ack_t"] is None:
            storm["ack_t"] = storm["started_t"]
            storm["time_to_ack_s"] = 0.0
        else:
            storm["ack_t"] = storm["last_ack_t"]
            storm["time_to_ack_s"] = round(
                storm["ack_t"] - storm["started_t"], 3
            )
        storm["ack_shift"] = self.staffing.shift_at(storm["ack_t"])
        storm["ack_nurses"] = (
            self.staffing.on_shift(storm["ack_t"])["nurse"]
        )
        self._fire_alarm_storm_event(
            "alarm_storm_acknowledged",
            self.elapsed,
            {
                "started_t": storm["started_t"],
                "ended_t": storm["ended_t"],
                "duration_s": storm["duration_s"],
                "threshold": self.alarm_storm["threshold"],
                "window_s": self.alarm_storm["window_s"],
                "peak_alarms_in_window": storm["peak"],
                "alarms_raised": storm["total"],
                "alarms_acked": storm["acked"],
                "ack_t": storm["ack_t"],
                "time_to_ack_s": storm["time_to_ack_s"],
                "ack_shift": storm["ack_shift"],
                "ack_nurses": storm["ack_nurses"],
                "bed_acks": self._bed_acks_view(storm),
                "beds": sorted(storm["beds"]),
            },
        )

    def _bed_acks_view(self, storm):
        """Per-bed acknowledgement times for one storm.

        One entry per bed that raised a storm alarm, in bed
        order: how many of that bed's storm alarms have been
        raised, acked, and are still pending, when that bed's
        last ack landed, and how long that took from the
        storm's start — plus which shift was on duty when
        that last ack landed and how many nurses it had, so
        a storm that straddles a shift change shows which
        shift cleared which bed. A bed is timed only once
        its alarms are all acked — while any is still pending
        its time is null and its shift is null too, so a
        dashboard can see which bed the nurses cleared last.
        A bed whose alarms were all acked before the storm
        started has no observed ack time and times at zero,
        with no shift to name, like the storm itself.
        """
        view = []
        for bed in sorted(storm["bed_acks"]):
            entry = storm["bed_acks"][bed]
            pending = entry["alarms_raised"] - entry["alarms_acked"]
            if pending:
                time_to_ack_s = None
            elif entry["last_ack_t"] is None:
                time_to_ack_s = 0.0
            else:
                time_to_ack_s = round(
                    entry["last_ack_t"] - storm["started_t"], 3
                )
            if entry["last_ack_t"] is None:
                ack_shift = None
                ack_nurses = None
            else:
                ack_shift = self.staffing.shift_at(
                    entry["last_ack_t"]
                )
                ack_nurses = self.staffing.on_shift(
                    entry["last_ack_t"]
                )["nurse"]
            view.append(
                {
                    "bed": bed,
                    "alarms_raised": entry["alarms_raised"],
                    "alarms_acked": entry["alarms_acked"],
                    "alarms_pending": pending,
                    "last_ack_t": entry["last_ack_t"],
                    "time_to_ack_s": time_to_ack_s,
                    "ack_shift": ack_shift,
                    "ack_nurses": ack_nurses,
                }
            )
        return view

    def _bed_ack_totals(self, storms):
        """Per-bed acknowledgement totals across storms.

        One entry per bed that raised a storm alarm in any
        storm this run, in bed order: how many storms it
        raised in, how many of its storm alarms were raised,
        acked, and are still pending, and the mean and
        longest time it took to clear a storm's alarms —
        over the storms where that bed's alarms are all
        acked, null while none of its storms has fully
        cleared — so a dashboard can see which bed is
        slowest to clear over a whole run, not just inside
        one storm.
        """
        totals = {}
        for storm in storms:
            for entry in storm["bed_acks"]:
                total = totals.setdefault(
                    entry["bed"],
                    {
                        "bed": entry["bed"],
                        "storms": 0,
                        "alarms_raised": 0,
                        "alarms_acked": 0,
                        "alarms_pending": 0,
                        "times": [],
                    },
                )
                total["storms"] += 1
                total["alarms_raised"] += entry["alarms_raised"]
                total["alarms_acked"] += entry["alarms_acked"]
                total["alarms_pending"] += entry["alarms_pending"]
                if entry["time_to_ack_s"] is not None:
                    total["times"].append(entry["time_to_ack_s"])
        view = []
        for bed in sorted(totals):
            total = totals[bed]
            times = total.pop("times")
            view.append(
                {
                    "bed": bed,
                    "storms": total["storms"],
                    "alarms_raised": total["alarms_raised"],
                    "alarms_acked": total["alarms_acked"],
                    "alarms_pending": total["alarms_pending"],
                    "mean_time_to_ack_s": (
                        round(sum(times) / len(times), 3)
                        if times else None
                    ),
                    "max_time_to_ack_s": (
                        max(times) if times else None
                    ),
                }
            )
        return view

    def _ack_totals_by_shift(self, storms):
        """Acknowledgement totals per shift, over acknowledged storms.

        One entry per shift — day, then night — keyed by the
        shift on duty when each storm's last alarm was acked:
        how many storms that shift acknowledged, and the mean
        and longest time from those storms' starts to their
        last acks, null while the shift has acknowledged no
        storm yet — so a dashboard can see whether nights are
        slower than days without scanning the storm list.
        Storms that are not acknowledged yet name no shift
        and count for neither.
        """
        by_shift = {}
        for storm in storms:
            if not storm["acknowledged"]:
                continue
            shift = storm["ack_shift"]
            total = by_shift.setdefault(
                shift, {"storms": 0, "times": []}
            )
            total["storms"] += 1
            total["times"].append(storm["time_to_ack_s"])
        view = {}
        for shift in ("day", "night"):
            total = by_shift.get(shift, {"storms": 0, "times": []})
            times = total["times"]
            view[shift] = {
                "storms": total["storms"],
                "mean_time_to_ack_s": (
                    round(sum(times) / len(times), 3)
                    if times else None
                ),
                "max_time_to_ack_s": max(times) if times else None,
            }
        return view

    def _bed_ack_totals_by_shift(self, storms):
        """Per-bed acknowledgement totals across storms, split by shift.

        One list per shift — day, then night — of the beds
        that fully cleared a storm's alarms with their last
        ack landing on that shift, in bed order: how many
        storms the bed cleared there, how many of its storm
        alarms were raised and acked in those storms, and
        the mean and longest time it took to clear them —
        so a dashboard can see which bed is slowest on
        which shift over a whole run without querying each
        combination. A storm counts for a bed on a shift
        only once that bed's alarms are all acked, and only
        on the shift its last ack landed on, so a storm
        that straddles a shift change counts for the shift
        that cleared each bed, not the one that raised the
        storm — the same rule the slowest-bed alerts by
        shift use. A bed whose alarms were all acked before
        a storm started times at zero with no shift to
        name, so it counts for neither shift, and a bed
        with alarms still pending in a storm has no ack
        shift yet, so that storm counts for neither shift
        either — its pending alarms live only in the
        per-bed totals, not in any shift's. ``alarms_pending``
        is 0 in every entry, because only fully-cleared
        storms are counted; it is there so the shape matches
        the per-bed totals.
        """
        by_shift = {"day": {}, "night": {}}
        for storm in storms:
            for entry in storm["bed_acks"]:
                if (
                    entry["time_to_ack_s"] is None
                    or entry["ack_shift"] not in by_shift
                ):
                    continue
                total = by_shift[entry["ack_shift"]].setdefault(
                    entry["bed"],
                    {
                        "bed": entry["bed"],
                        "storms": 0,
                        "alarms_raised": 0,
                        "alarms_acked": 0,
                        "alarms_pending": 0,
                        "times": [],
                    },
                )
                total["storms"] += 1
                total["alarms_raised"] += entry["alarms_raised"]
                total["alarms_acked"] += entry["alarms_acked"]
                total["alarms_pending"] += entry["alarms_pending"]
                total["times"].append(entry["time_to_ack_s"])
        view = {}
        for shift in ("day", "night"):
            entries = []
            for bed in sorted(by_shift[shift]):
                total = by_shift[shift][bed]
                times = total.pop("times")
                entries.append(
                    {
                        "bed": bed,
                        "storms": total["storms"],
                        "alarms_raised": total["alarms_raised"],
                        "alarms_acked": total["alarms_acked"],
                        "alarms_pending": total["alarms_pending"],
                        "mean_time_to_ack_s": (
                            round(sum(times) / len(times), 3)
                            if times else None
                        ),
                        "max_time_to_ack_s": (
                            max(times) if times else None
                        ),
                    }
                )
            view[shift] = entries
        return view

    def _slowest_bed_alerts(self, totals, storms):
        """Beds whose mean time to ack across storms crosses the threshold.

        One entry per bed whose mean time to clear a storm's
        alarms — over the storms it fully cleared, null while
        none has — is above that bed's threshold: its own
        ``slowest_bed_alert_threshold_s_by_bed`` where one
        is set, else the ward-wide
        ``slowest_bed_alert_threshold_s`` — the bed, its mean
        and longest time, the threshold, and how many storms
        it raised in and how many of those it fully cleared.
        Empty while a bed has no threshold (null) or no bed's
        mean crosses its own threshold, so a dashboard can
        watch one field instead of polling the totals — and
        a bed with no fully-cleared storm never alerts,
        however slow its still-open storms look, because
        its mean is null. A per-bed threshold alone, with
        the ward-wide threshold off, still pages its bed.
        """
        thresholds = self._slowest_bed_thresholds_by_bed()
        if all(t is None for t in thresholds.values()):
            return []
        cleared = self._cleared_storm_counts(storms)
        alerts = []
        for total in totals:
            threshold = thresholds.get(total["bed"])
            if threshold is None:
                continue
            mean = total["mean_time_to_ack_s"]
            if mean is not None and mean > threshold:
                alerts.append(
                    {
                        "bed": total["bed"],
                        "mean_time_to_ack_s": mean,
                        "max_time_to_ack_s": total[
                            "max_time_to_ack_s"
                        ],
                        "threshold_s": threshold,
                        "storms": total["storms"],
                        "cleared_storms": cleared.get(
                            total["bed"], 0
                        ),
                    }
                )
        return alerts

    def _slowest_bed_times_by_shift(self, storms):
        """Per-bed ack times per shift, from fully cleared storms.

        One list per shift — day, then night — of the time
        each bed took to clear a storm's alarms, keyed by
        the shift on duty when that bed's last ack landed:
        only storms a bed fully cleared count, so a bed
        with no fully-cleared storm on a shift has no entry
        there, however slow its still-open storms look. A
        bed whose alarms were all acked before a storm
        started times at zero with no shift to name, so it
        counts for neither shift.
        """
        times = {"day": {}, "night": {}}
        for storm in storms:
            for entry in storm["bed_acks"]:
                if (
                    entry["time_to_ack_s"] is None
                    or entry["ack_shift"] not in times
                ):
                    continue
                times[entry["ack_shift"]].setdefault(
                    entry["bed"], []
                ).append(entry["time_to_ack_s"])
        return times

    def _slowest_bed_thresholds_by_shift(self):
        """The effective slowest-bed threshold for each shift.

        One threshold per shift — day, then night: the
        shift's own
        ``slowest_bed_alert_threshold_s_by_shift`` where
        one is set, falling back to the ward-wide
        ``slowest_bed_alert_threshold_s`` where it is null,
        so a shift with no per-shift threshold is judged
        exactly as the ward as a whole is. Null for a shift
        means no threshold at all there — the per-shift
        alerts for that shift stay off. The summary reports
        these resolved thresholds, so the figure a dashboard
        reads is the one the alerts and hook events actually
        use, and the surfaces cannot disagree about it.
        """
        per_shift = self.alarm_storm[
            "slowest_bed_alert_threshold_s_by_shift"
        ]
        ward_wide = self.alarm_storm[
            "slowest_bed_alert_threshold_s"
        ]
        return {
            shift: (
                per_shift[shift]
                if per_shift[shift] is not None
                else ward_wide
            )
            for shift in ("day", "night")
        }

    def _slowest_bed_thresholds_by_bed(self):
        """The effective slowest-bed threshold for each bed.

        One threshold per bed in the ward: the bed's own
        ``slowest_bed_alert_threshold_s_by_bed`` where one
        is set, falling back to the ward-wide
        ``slowest_bed_alert_threshold_s`` where it is null
        or left out, so a bed with no per-bed threshold is
        judged exactly as the ward as a whole is. Null for
        a bed means no threshold at all there — the
        ward-wide alerts for that bed stay off. The summary
        reports these resolved thresholds, so the figure a
        dashboard reads is the one the alerts and hook
        events actually use, and the surfaces cannot
        disagree about it.
        """
        per_bed = self.alarm_storm[
            "slowest_bed_alert_threshold_s_by_bed"
        ]
        ward_wide = self.alarm_storm[
            "slowest_bed_alert_threshold_s"
        ]
        return {
            bed: (
                per_bed[bed]
                if per_bed.get(bed) is not None
                else ward_wide
            )
            for bed in range(self.beds)
        }

    def _slowest_bed_thresholds_by_bed_and_shift(self):
        """The effective slowest-bed threshold for each bed on each shift.

        One threshold per bed in the ward, per shift — day,
        then night: the bed's own
        ``slowest_bed_alert_threshold_s_by_bed_and_shift``
        for that shift where one is set, falling back to the
        bed's own
        ``slowest_bed_alert_threshold_s_by_bed`` where one
        is set, else that shift's
        ``slowest_bed_alert_threshold_s_by_shift`` where
        one is set, else the ward-wide
        ``slowest_bed_alert_threshold_s`` — so a bed with no
        per-bed-per-shift threshold on a shift is judged
        exactly as it would be without the new key, and the
        new key only ever makes a bed's threshold on one
        shift more specific. Null for a bed on a shift means
        no threshold at all there — the per-shift alerts for
        that bed on that shift stay off. The summary reports
        these resolved thresholds, so the figure a dashboard
        reads is the one the per-shift alerts and hook events
        actually use, and the surfaces cannot disagree about
        it.
        """
        per_bed_and_shift = self.alarm_storm[
            "slowest_bed_alert_threshold_s_by_bed_and_shift"
        ]
        per_bed = self.alarm_storm[
            "slowest_bed_alert_threshold_s_by_bed"
        ]
        per_shift = self._slowest_bed_thresholds_by_shift()
        return {
            bed: {
                shift: (
                    per_bed_and_shift[bed][shift]
                    if (
                        bed in per_bed_and_shift
                        and per_bed_and_shift[bed][shift]
                        is not None
                    )
                    else per_bed.get(bed)
                    if per_bed.get(bed) is not None
                    else per_shift[shift]
                )
                for shift in ("day", "night")
            }
            for bed in range(self.beds)
        }

    def _slowest_bed_threshold_for_bed(self, bed, shift=None):
        """The effective slowest-bed threshold for one bed.

        The bed's own
        ``slowest_bed_alert_threshold_s_by_bed_and_shift``
        for the shift where one is set — the most specific
        thing to judge — else the bed's own
        ``slowest_bed_alert_threshold_s_by_bed`` where one
        is set, else, for a shift, that shift's
        ``slowest_bed_alert_threshold_s_by_shift`` where
        one is set, else the ward-wide
        ``slowest_bed_alert_threshold_s``. With no shift
        the per-bed-per-shift threshold has nothing to
        judge by, so the ward-wide alert for a bed uses
        its per-bed threshold, else the ward-wide one.
        Null means no threshold at all for that bed, or
        that bed on that shift.
        """
        if shift is not None:
            per_bed_and_shift = self.alarm_storm[
                "slowest_bed_alert_threshold_s_by_bed_and_shift"
            ]
            if (
                bed in per_bed_and_shift
                and per_bed_and_shift[bed][shift] is not None
            ):
                return per_bed_and_shift[bed][shift]
        per_bed = self.alarm_storm[
            "slowest_bed_alert_threshold_s_by_bed"
        ]
        if per_bed.get(bed) is not None:
            return per_bed[bed]
        if shift is not None:
            return self._slowest_bed_thresholds_by_shift()[
                shift
            ]
        return self.alarm_storm[
            "slowest_bed_alert_threshold_s"
        ]

    def _slowest_bed_alerts_by_shift(self, storms):
        """Slowest-bed alerts split by the shift that cleared each bed.

        One list per shift — day, then night — of the beds
        whose mean time to ack, over the storms they fully
        cleared with their last ack landing on that shift,
        is above that bed's threshold on that shift: its
        own
        ``slowest_bed_alert_threshold_s_by_bed_and_shift``
        for that shift where one is set, else its own
        ``slowest_bed_alert_threshold_s_by_bed`` where one
        is set, else that shift's
        ``slowest_bed_alert_threshold_s_by_shift`` where
        one is set, else the ward-wide
        ``slowest_bed_alert_threshold_s`` — so nights, with
        a higher threshold, can let a bed average 31.0 s
        without paging while days, on the ward-wide 30.0 s,
        would page it, a bed with its own threshold is
        judged against that on both shifts, and a bed with
        its own threshold for nights alone is judged
        against that on nights and against the rest of the
        chain on days. A bed that is
        slow on nights but fine on days alerts only under
        ``night`` — its day mean never crosses — so a
        dashboard can page the shift that is actually
        falling behind instead of the bed as a whole.
        Filtered to one shift, the map carries only that
        shift. Empty
        lists while a bed has no threshold on a shift (null)
        or no bed's per-shift mean crosses it, and a bed
        with no fully-cleared storm on a shift never alerts
        for that shift, however slow its still-open storms
        look, because its mean there is null. A bed whose
        alarms were all acked before a storm started times
        at zero with no shift to name, so it counts for
        neither shift.
        """
        thresholds = self._slowest_bed_thresholds_by_shift()
        by_shift = {"day": [], "night": []}
        if all(t is None for t in thresholds.values()) and not any(
            t is not None
            for t in self.alarm_storm[
                "slowest_bed_alert_threshold_s_by_bed"
            ].values()
        ) and not any(
            t is not None
            for per_bed in self.alarm_storm[
                "slowest_bed_alert_threshold_s_by_bed_and_shift"
            ].values()
            for t in per_bed.values()
        ):
            return by_shift
        times = self._slowest_bed_times_by_shift(storms)
        for shift in ("day", "night"):
            for bed in sorted(times[shift]):
                threshold = (
                    self._slowest_bed_threshold_for_bed(
                        bed, shift
                    )
                )
                if threshold is None:
                    continue
                bed_times = times[shift][bed]
                mean = round(sum(bed_times) / len(bed_times), 3)
                if mean > threshold:
                    by_shift[shift].append(
                        {
                            "bed": bed,
                            "mean_time_to_ack_s": mean,
                            "max_time_to_ack_s": max(bed_times),
                            "threshold_s": threshold,
                            "storms": len(bed_times),
                        }
                    )
        return by_shift

    def _cleared_storm_counts(self, storms):
        """How many storms each bed fully cleared, by bed.

        A storm counts for a bed once its per-bed time to ack
        is a number — its last storm alarm has been acked —
        so the count only grows as storms settle.
        """
        cleared = {}
        for storm in storms:
            for entry in storm["bed_acks"]:
                if entry["time_to_ack_s"] is not None:
                    cleared[entry["bed"]] = (
                        cleared.get(entry["bed"], 0) + 1
                    )
        return cleared

    def _slowest_bed_alert_history(self, bed_id=None, episodes=None):
        """Slowest-bed alert episodes grouped per bed.

        One list per bed that has crossed the threshold this
        run, in bed order, oldest episode first: when it
        crossed, its mean and longest time to ack then, the
        threshold, and how many storms it raised in and
        cleared — plus when it cleared (null while the
        episode is still open) and the same figures at the
        clearing tick — so a dashboard can see each bed's
        crossings and clearings this run without scanning
        the event list. A bed that never crossed has no
        entry. ``bed_id`` keeps only that bed's episodes.
        ``episodes`` is a pre-filtered list to build from
        instead of every episode this run, so a filtered
        summary keeps only its own episodes.
        """
        if episodes is None:
            episodes = self._slowest_bed_alert_episodes
        history = {}
        for episode in episodes:
            if bed_id is not None and episode["bed"] != bed_id:
                continue
            history.setdefault(
                str(episode["bed"]), []
            ).append(
                {
                    "raised_t": episode["raised_t"],
                    "threshold_s": episode["threshold_s"],
                    "mean_time_to_ack_s": episode[
                        "mean_time_to_ack_s"
                    ],
                    "max_time_to_ack_s": episode[
                        "max_time_to_ack_s"
                    ],
                    "storms": episode["storms"],
                    "cleared_storms": episode[
                        "cleared_storms"
                    ],
                    "cleared_t": episode["cleared_t"],
                    "mean_time_to_ack_at_clear_s": episode[
                        "mean_time_to_ack_at_clear_s"
                    ],
                    "max_time_to_ack_at_clear_s": episode[
                        "max_time_to_ack_at_clear_s"
                    ],
                    "storms_at_clear": episode[
                        "storms_at_clear"
                    ],
                    "cleared_storms_at_clear": episode[
                        "cleared_storms_at_clear"
                    ],
                }
            )
        return history

    def _slowest_bed_alert_history_by_shift(
        self, bed_id=None, episodes=None
    ):
        """Slowest-bed alert episodes grouped per shift.

        One list per shift — day, then night — of the
        episodes that opened on that shift, oldest first:
        the bed, when it crossed, its mean and longest
        time to ack on that shift then, the threshold,
        and how many storms it cleared on that shift —
        plus when it cleared on that shift (null while
        the episode is still open) and the same figures
        at the clearing tick — so a dashboard can see
        each shift's crossings and clearings this run
        without scanning the event list. A shift with no
        crossing has an empty list. Filtered to one shift,
        the map carries only that shift. A bed that crossed
        on nights and recovered there leaves a night
        episode and no day one. ``bed_id`` keeps only
        that bed's episodes. ``episodes`` is a
        pre-filtered list to build from instead of every
        episode this run, so a filtered summary keeps
        only its own episodes.
        """
        if episodes is None:
            episodes = self._slowest_bed_alert_episodes_by_shift
        history = {"day": [], "night": []}
        for episode in episodes:
            if bed_id is not None and episode["bed"] != bed_id:
                continue
            history[episode["shift"]].append(
                {
                    "bed": episode["bed"],
                    "raised_t": episode["raised_t"],
                    "threshold_s": episode["threshold_s"],
                    "mean_time_to_ack_s": episode[
                        "mean_time_to_ack_s"
                    ],
                    "max_time_to_ack_s": episode[
                        "max_time_to_ack_s"
                    ],
                    "storms": episode["storms"],
                    "cleared_t": episode["cleared_t"],
                    "mean_time_to_ack_at_clear_s": episode[
                        "mean_time_to_ack_at_clear_s"
                    ],
                    "max_time_to_ack_at_clear_s": episode[
                        "max_time_to_ack_at_clear_s"
                    ],
                    "storms_at_clear": episode[
                        "storms_at_clear"
                    ],
                }
            )
        return history

    def _alarm_storm_view(self, storm):
        """One storm as plain JSON data, for the summary."""
        return {
            "started_t": storm["started_t"],
            "ended_t": storm["ended_t"],
            "duration_s": storm["duration_s"],
            "peak_alarms_in_window": storm["peak"],
            "alarms_raised": storm["total"],
            "alarms_acked": storm["acked"],
            "alarms_pending": len(storm["outstanding"]),
            "alarms_pending_at_end": storm["alarms_pending_at_end"],
            "beds": sorted(storm["beds"]),
            "bed_acks": self._bed_acks_view(storm),
            "acknowledged": storm["acknowledged"],
            "ack_t": storm["ack_t"],
            "time_to_ack_s": storm["time_to_ack_s"],
            "ack_shift": storm["ack_shift"],
            "ack_nurses": storm["ack_nurses"],
        }

    def _alarm_storm_view_for_bed(self, view, bed_id):
        """One storm view narrowed to a single bed.

        The storm keeps its ward-level shape — when it
        started and ended, its peak and totals, whether it
        is acknowledged and how long that took — but
        ``beds`` names only this bed and ``bed_acks`` keeps
        only this bed's acknowledgement times, so a caller
        asking about one bed never has to pick its own
        numbers out of the other beds'.
        """
        view = dict(view)
        view["beds"] = [bed_id]
        view["bed_acks"] = [
            entry
            for entry in view["bed_acks"]
            if entry["bed"] == bed_id
        ]
        return view

    def _alarm_storm_view_for_shift(self, view, shift):
        """One storm view narrowed to a single shift.

        The storm keeps its ward-level shape — when it
        started and ended, its peak and totals, whether it
        is acknowledged and how long that took — but
        ``beds`` names only the beds whose last ack landed
        on this shift and ``bed_acks`` keeps only their
        acknowledgement times, so a caller asking about
        one shift never has to pick its own numbers out
        of the other shift's. A bed whose alarms are still
        pending has no ack shift yet and belongs to
        neither shift, so it is left out.
        """
        acked_here = [
            entry
            for entry in view["bed_acks"]
            if entry["ack_shift"] == shift
        ]
        view = dict(view)
        view["beds"] = [entry["bed"] for entry in acked_here]
        view["bed_acks"] = acked_here
        return view

    def _alarm_storm_views(self):
        """Every storm this run as plain JSON data, oldest first.

        Ended storms from the history, plus the open storm if
        any, listed last with ``ended_t`` null and its ack still
        in progress — the same list the summary serves.
        """
        storms = [
            self._alarm_storm_view(s)
            for s in self.alarm_storm_history
        ]
        if self._alarm_storm_open is not None:
            storms.append(
                self._alarm_storm_view(self._alarm_storm_open)
            )
        return storms

    def _check_slowest_bed_alerts(self):
        """Fire a hook event for each bed newly crossing — or leaving — the slowest-bed threshold.

        A bed's mean time to ack moves whenever one of its
        storms is fully cleared — its per-bed time goes from
        null to a number — so the check runs every tick, after
        the staffing tick has acknowledged what the nurses got
        to and the storm check has settled this tick's storms.
        Each bed whose mean is above
        ``slowest_bed_alert_threshold_s`` and has not already
        fired gets one ``alarm_storm_slowest_bed`` event, in
        this tick, through the same ``alarm_storm_hooks`` as
        the started / ended / acknowledged events, with the
        bed, its mean and longest time, the threshold, and how
        many storms it raised in and cleared — the same entry
        the summary lists under ``slowest_bed_alerts``. Each
        bed is judged against its own threshold — its
        ``slowest_bed_alert_threshold_s_by_bed`` where one is
        set, else the ward-wide threshold — so a bed with a
        32.0 s threshold of its own can average 30.5 s
        without paging while the bed next to it, on the
        ward-wide 30.0 s, pages, and a per-bed threshold
        alone, with the ward-wide threshold off, still pages
        its bed. A bed
        whose mean drops back below the threshold fires one
        ``alarm_storm_slowest_bed_cleared`` event instead, in
        the tick it recovers, with the same payload shape —
        the bed, its mean and longest time now below the
        threshold, the threshold, and how many storms it
        raised in and cleared — and is re-armed: it fires
        again if it crosses later, so a bed that recovers and
        falls behind again pages again. With no threshold
        configured the alert list is empty and nothing fires,
        so a ward with the alert off behaves exactly as
        before. The same crossings and recoveries, per
        shift, fire their own events: a bed newly above the
        threshold on a shift gets one
        ``alarm_storm_slowest_bed_by_shift`` event, in this
        tick, naming the shift, with the bed, its mean and
        longest time on that shift, the threshold, and how
        many storms it cleared there — the same entry the
        summary lists under
        ``slowest_bed_alerts_by_shift`` — and a bed whose
        mean on a shift drops back below it fires one
        ``alarm_storm_slowest_bed_by_shift_cleared`` event
        instead, in the tick it recovers on that shift,
        with the same payload shape, re-arming the alert
        for that shift, so a bed that recovers on days and
        falls behind again there pages again, while its
        night alert is untouched. Each shift is judged
        against its own threshold — a bed's
        ``slowest_bed_alert_threshold_s_by_bed_and_shift``
        for that shift where one is set, else its
        ``slowest_bed_alert_threshold_s_by_bed`` where one
        is set, else that shift's
        ``slowest_bed_alert_threshold_s_by_shift`` where
        one is set, else the ward-wide threshold — and a
        per-bed-per-shift threshold alone, with the
        ward-wide, per-shift, and per-bed thresholds all
        off, still pages that bed on that shift, while the
        ward-wide alert never uses it, having no shift to
        judge by, so a bed can alert ward-wide while
        staying quiet on the shift its per-bed-per-shift
        threshold covers.
        """
        thresholds_by_bed = (
            self._slowest_bed_thresholds_by_bed()
        )
        thresholds_by_shift = (
            self._slowest_bed_thresholds_by_shift()
        )
        storms = self._alarm_storm_views()
        totals = self._bed_ack_totals(storms)
        alerts = self._slowest_bed_alerts(totals, storms)
        alerted = {alert["bed"] for alert in alerts}
        for alert in alerts:
            if alert["bed"] not in self._slowest_bed_alerted:
                self._fire_alarm_storm_event(
                    "alarm_storm_slowest_bed",
                    self.elapsed,
                    {
                        "bed": alert["bed"],
                        "mean_time_to_ack_s": (
                            alert["mean_time_to_ack_s"]
                        ),
                        "max_time_to_ack_s": (
                            alert["max_time_to_ack_s"]
                        ),
                        "threshold_s": alert["threshold_s"],
                        "storms": alert["storms"],
                        "cleared_storms": (
                            alert["cleared_storms"]
                        ),
                    },
                )
                # Open one history episode per crossing, so
                # the bed's crossings and clearings survive
                # as a record even after it recovers.
                self._slowest_bed_alert_episodes.append(
                    {
                        "bed": alert["bed"],
                        "raised_t": self.elapsed,
                        "threshold_s": alert["threshold_s"],
                        "mean_time_to_ack_s": (
                            alert["mean_time_to_ack_s"]
                        ),
                        "max_time_to_ack_s": (
                            alert["max_time_to_ack_s"]
                        ),
                        "storms": alert["storms"],
                        "cleared_storms": (
                            alert["cleared_storms"]
                        ),
                        "cleared_t": None,
                        "mean_time_to_ack_at_clear_s": None,
                        "max_time_to_ack_at_clear_s": None,
                        "storms_at_clear": None,
                        "cleared_storms_at_clear": None,
                    }
                )
        if any(
            t is not None for t in thresholds_by_bed.values()
        ):
            by_bed = {total["bed"]: total for total in totals}
            cleared = self._cleared_storm_counts(storms)
            for bed in sorted(
                self._slowest_bed_alerted - alerted
            ):
                total = by_bed.get(bed)
                if (
                    total is None
                    or total["mean_time_to_ack_s"] is None
                ):
                    continue
                self._fire_alarm_storm_event(
                    "alarm_storm_slowest_bed_cleared",
                    self.elapsed,
                    {
                        "bed": bed,
                        "mean_time_to_ack_s": total[
                            "mean_time_to_ack_s"
                        ],
                        "max_time_to_ack_s": total[
                            "max_time_to_ack_s"
                        ],
                        "threshold_s": thresholds_by_bed[bed],
                        "storms": total["storms"],
                        "cleared_storms": cleared.get(bed, 0),
                    },
                )
                # Close the bed's open episode with the same
                # figures the cleared event carries, so the
                # history shows both ends of the episode.
                for episode in reversed(
                    self._slowest_bed_alert_episodes
                ):
                    if (
                        episode["bed"] == bed
                        and episode["cleared_t"] is None
                    ):
                        episode["cleared_t"] = self.elapsed
                        episode[
                            "mean_time_to_ack_at_clear_s"
                        ] = total["mean_time_to_ack_s"]
                        episode[
                            "max_time_to_ack_at_clear_s"
                        ] = total["max_time_to_ack_s"]
                        episode["storms_at_clear"] = total[
                            "storms"
                        ]
                        episode["cleared_storms_at_clear"] = (
                            cleared.get(bed, 0)
                        )
                        break
        if any(
            t is not None for t in thresholds_by_shift.values()
        ) or any(
            t is not None for t in thresholds_by_bed.values()
        ) or any(
            t is not None
            for per_bed in self.alarm_storm[
                "slowest_bed_alert_threshold_s_by_bed_and_shift"
            ].values()
            for t in per_bed.values()
        ):
            # The same crossings and recoveries, per shift,
            # each judged against that shift's own threshold:
            # a bed newly above the threshold on a shift
            # opens an episode for that shift, and one whose
            # mean on a shift drops back below it closes
            # that shift's open episode — so the per-shift
            # history records each shift's crossings and
            # clearings, not just the bed's overall ones.
            by_shift = self._slowest_bed_alerts_by_shift(
                storms
            )
            times_by_shift = (
                self._slowest_bed_times_by_shift(storms)
            )
            for shift in ("day", "night"):
                alerted_shift = {
                    alert["bed"]
                    for alert in by_shift[shift]
                }
                for alert in by_shift[shift]:
                    if (
                        alert["bed"]
                        not in self._slowest_bed_alerted_by_shift[
                            shift
                        ]
                    ):
                        # The bed just crossed on this shift:
                        # page that shift, with the same
                        # figures the per-shift alert lists.
                        self._fire_alarm_storm_event(
                            "alarm_storm_slowest_bed_by_shift",
                            self.elapsed,
                            {
                                "shift": shift,
                                "bed": alert["bed"],
                                "mean_time_to_ack_s": alert[
                                    "mean_time_to_ack_s"
                                ],
                                "max_time_to_ack_s": alert[
                                    "max_time_to_ack_s"
                                ],
                                "threshold_s": alert[
                                    "threshold_s"
                                ],
                                "storms": alert["storms"],
                            },
                        )
                        self._slowest_bed_alert_episodes_by_shift.append(
                            {
                                "shift": shift,
                                "bed": alert["bed"],
                                "raised_t": self.elapsed,
                                "threshold_s": (
                                    alert["threshold_s"]
                                ),
                                "mean_time_to_ack_s": alert[
                                    "mean_time_to_ack_s"
                                ],
                                "max_time_to_ack_s": alert[
                                    "max_time_to_ack_s"
                                ],
                                "storms": alert["storms"],
                                "cleared_t": None,
                                "mean_time_to_ack_at_clear_s": (
                                    None
                                ),
                                "max_time_to_ack_at_clear_s": (
                                    None
                                ),
                                "storms_at_clear": None,
                            }
                        )
                for bed in sorted(
                    self._slowest_bed_alerted_by_shift[shift]
                    - alerted_shift
                ):
                    bed_times = times_by_shift[shift].get(
                        bed
                    )
                    if not bed_times:
                        continue
                    mean = round(
                        sum(bed_times) / len(bed_times), 3
                    )
                    # The bed has recovered on this shift:
                    # its mean there is back below the
                    # threshold, so page the recovery with
                    # the same figures the episode closes
                    # with, and re-arm the alert for that
                    # shift.
                    self._fire_alarm_storm_event(
                        "alarm_storm_slowest_bed_by_shift_cleared",
                        self.elapsed,
                        {
                            "shift": shift,
                            "bed": bed,
                            "mean_time_to_ack_s": mean,
                            "max_time_to_ack_s": max(
                                bed_times
                            ),
                            "threshold_s": (
                                self._slowest_bed_threshold_for_bed(
                                    bed, shift
                                )
                            ),
                            "storms": len(bed_times),
                        },
                    )
                    for episode in reversed(
                        self._slowest_bed_alert_episodes_by_shift
                    ):
                        if (
                            episode["shift"] == shift
                            and episode["bed"] == bed
                            and episode["cleared_t"] is None
                        ):
                            episode["cleared_t"] = self.elapsed
                            episode[
                                "mean_time_to_ack_at_clear_s"
                            ] = mean
                            episode[
                                "max_time_to_ack_at_clear_s"
                            ] = max(bed_times)
                            episode["storms_at_clear"] = len(
                                bed_times
                            )
                            break
                self._slowest_bed_alerted_by_shift[shift] = (
                    alerted_shift
                )
        self._slowest_bed_alerted = alerted

    def _fire_alarm_storm_event(self, kind, now, extra):
        """Fire one alarm-storm hook event.

        The payload carries the event kind, the tick, and the
        storm's shape — the detection threshold and window,
        how many alarms are inside the window (on start) or
        the storm's peak and total raises (on end), and the
        beds that raised them — so a hook can tell the outside
        world the ward is paging faster than anyone can keep
        up with, and when it has settled again. An
        acknowledged event carries the same shape plus when
        the last ack landed and how long that took from the
        storm's start, and the shift on duty then with how
        many nurses it had, and the per-bed acknowledgement
        times — each with the shift on duty when that bed's
        last ack landed and how many nurses it had. A slowest-bed event carries the bed whose mean
        time to ack has just crossed the threshold, its mean
        and longest time, the threshold, and how many storms
        it raised in and cleared; a slowest-bed cleared event
        carries the same shape for a bed whose mean has just
        dropped back below the threshold. A slowest-bed
        by-shift event carries the same shape for a bed
        whose mean on one shift has just crossed the
        threshold, plus the shift, and a slowest-bed
        by-shift cleared event the same for a bed whose mean
        on that shift has just dropped back below it.
        The event is
        recorded on the audit trail with whether the hook was
        invoked for it, any synchronous error, and the retries
        and final delivery outcome.
        """
        payload = {"event": kind, "t": now}
        payload.update(extra)
        self.alarm_storm_events.append(payload)
        result = self.alarm_storm_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def alarm_storm_summary(self, bed_id=None, shift=None):
        """Current alarm-storm state and hook event history.

        ``bed_id`` picks one bed (``ValueError`` when the
        ward has no such bed); ``shift`` picks one shift
        (``ValueError`` for anything but ``"day"`` or
        ``"night"``); neither picks the whole ward, and the
        two combine — one bed on one shift.
        For one bed the storms are only the storms that bed
        raised in, each narrowed to that bed's
        acknowledgement times, the acknowledgement totals
        and per-bed totals are over those storms only, the
        slowest-bed alerts and their history and episode
        counts name only that bed, and the event list keeps
        only the events that name the bed — a storm start,
        end, or acknowledgement it raised in, or a
        slowest-bed crossing or recovery for it. A bed that
        raised in no storm gets empty storms, totals, alerts,
        history, and events, with ``storm_active`` false and
        zero alarms in the window. For one shift the storms
        are only the storms with a bed whose last ack landed
        on that shift, each narrowed to the beds that shift
        cleared, the acknowledgement totals and per-bed
        totals are over those storms only, the per-bed
        totals by shift carry only that shift, the
        acknowledgement totals by shift carry only that
        shift, the slowest-bed
        alerts are the beds whose mean on that shift is
        above the threshold, the alert history keeps the
        episodes that opened on that shift, and the
        by-shift alert lists —
        ``slowest_bed_alerts_by_shift``,
        ``slowest_bed_alert_history_by_shift``, and
        ``slowest_bed_alert_episode_count_by_shift`` —
        carry only that shift, and the event
        list keeps only the events that name the shift — a
        by-shift slowest-bed crossing or recovery for it, an
        acknowledgement that cleared a bed on it, or any
        event that fired while it was on duty. A shift with
        no ack on it yet gets empty storms, totals, alerts,
        history, and events, with ``storm_active`` false and
        zero alarms in the window — except that a storm
        still open belongs to the shift on duty now, even
        before any of its alarms has been acked, so it
        shows as active there with empty beds until a bed's
        alarms are acked. For one bed on one shift the
        storms are only the storms that bed raised in with
        its last ack landing on that shift, each narrowed
        to that bed alone, the acknowledgement totals and
        per-bed totals are over those storms only, the
        slowest-bed alerts are that bed's mean on that
        shift, the alert history keeps the episodes it
        opened on that shift, and the event list keeps only
        the events naming both the bed and the shift. A bed
        that raised in no storm on that shift gets empty
        storms, totals, alerts, history, and events — except
        that a storm still open belongs to the shift on duty
        now, even before any of its alarms has been acked,
        so it shows as active there with empty beds until
        that bed's alarms are acked. The hook totals stay
        ward-wide: hook deliveries are not per bed or per
        shift, so there is nothing honest to filter them to.

        ``storm_active`` says whether the ward is inside a
        storm right now, ``started_t`` when it started (null
        when none is open), ``alarms_in_window`` how many
        alarms have been raised inside the trailing window,
        and ``threshold`` / ``window_s`` the detection
        settings; ``acknowledgement`` carries the storm ack
        totals — how many storms there have been, how many
        are acknowledged (every alarm they raised has been
        acked by the nurse on duty) and how many are not, and
        the mean and longest time from a storm's start to its
        last ack, broken down by shift in ``by_shift`` — how
        many storms the day shift acknowledged and how many
        the night shift did, with the mean and longest time
        to ack for each. Filtered to one shift, ``by_shift``
        carries only that shift — so
        ``GET /alarm-storm?shift=night`` reports only the
        night entry. Unfiltered, both shifts are
        always there, even one that has acknowledged no
        storm yet — and ``storms`` lists every storm this run,
        each with when it started and ended, how many alarms
        it raised and how many of them have been acked, how
        many were still pending when it ended, and when it
        was acknowledged and how long that took, with the
        shift on duty then and how many nurses it had, and
        the per-bed acknowledgement times — how many of each
        bed's storm alarms have been acked and how long that
        bed took from the storm's start, null while any of
        its alarms is still pending, with the shift on duty
        when that bed's last ack landed and how many nurses
        it had, so a storm that straddles a shift change
        shows which shift cleared which bed; the open storm, if any,
        is listed last with ``ended_t``
        null and its ack still in progress. ``bed_ack_totals``
        aggregates the per-bed times across every storm this
        run — how many storms each bed raised in, how many of
        its storm alarms were raised, acked, and are still
        pending, and the mean and longest time it took to
        clear a storm's alarms, null while none of its storms
        has fully cleared — so a dashboard can see which bed
        is slowest to clear over a whole run.
        ``bed_ack_totals_by_shift`` splits those per-bed
        totals by the shift on duty when each bed's last ack
        landed — one list per shift, day then night — so a
        dashboard can see which bed is slowest on which
        shift over a whole run without querying each
        combination: each entry names the bed, how many
        storms it cleared on that shift, how many of its
        storm alarms were raised and acked in those storms,
        and the mean and longest time it took to clear them.
        A storm counts for a bed on a shift only once that
        bed's alarms are all acked, so a bed with alarms
        still pending in a storm counts for neither shift
        yet, and a storm that straddles a shift change
        counts for the shift that cleared each bed.
        Filtered to one shift, the map carries only that
        shift; filtered to one bed, its lists name only
        that bed.
        ``slowest_bed_alerts`` lists the beds whose mean time
        to ack across the storms they fully cleared is above
        that bed's threshold — its own
        ``slowest_bed_alert_threshold_s_by_bed`` where one is
        set, else the ward-wide
        ``slowest_bed_alert_threshold_s`` — each with the bed,
        its mean and longest time, the threshold, and how many
        storms it raised in and cleared — empty while a bed
        has no threshold (null) or no bed's mean crosses its
        own threshold, so a dashboard hears about the bed
        falling behind instead of having to poll the totals,
        and each bed newly crossing it also fires an
        ``alarm_storm_slowest_bed`` hook event in the tick it
        crosses, through the same ``alarm_storm_hooks``, and
        a bed whose mean drops back below the threshold fires
        an ``alarm_storm_slowest_bed_cleared`` event in the
        tick it recovers, with the same payload shape, and is
        re-armed.
        ``slowest_bed_alert_threshold_s_by_bed`` carries the
        effective slowest-bed threshold for each bed — the
        bed's own per-bed threshold where one is set, else
        the ward-wide threshold — so the figure a dashboard
        reads is the one the ward-wide alerts and hook events
        actually use. A bed's own threshold also wins over a
        per-shift one for that bed's per-shift alerts.
        Filtered to one bed, the map carries only that bed.
        ``slowest_bed_alert_threshold_s_by_bed_and_shift``
        carries the effective slowest-bed threshold for each
        bed on each shift — day, then night — the bed's own
        per-bed-per-shift threshold for that shift where
        one is set, else its per-bed threshold, else that
        shift's per-shift threshold, else the ward-wide
        threshold — so the figure a dashboard reads is the
        one the per-shift alerts and hook events actually
        use, and a bed whose threshold differs between day
        and night shows up as two different figures. The
        ward-wide alerts never use a per-bed-per-shift
        threshold, having no shift to judge by. Filtered to
        one bed, one shift, or one bed on one shift, the map
        carries only that bed, that shift, or that bed on
        that shift — so ``GET /alarm-storm?bed=N&shift=night``
        reports only the resolved threshold for that bed on
        that shift, not the whole ward's.
        ``slowest_bed_alert_threshold_s_by_shift`` carries
        the effective slowest-bed threshold for each shift —
        day, then night — the shift's own per-shift
        threshold where one is set, else the ward-wide
        threshold, so the figure a dashboard reads is the
        one the per-shift alerts and hook events actually
        use. Filtered to one shift, the map carries only
        that shift. ``slowest_bed_alert_episode_count`` counts
        every slowest-bed alert episode this run and
        ``slowest_bed_alert_history`` is those episodes
        grouped per bed — each with when the bed crossed,
        its mean and longest time then, the threshold, and
        how many storms it raised in and cleared, plus when
        it cleared (null while still open) and the same
        figures at the clearing tick — so a dashboard can
        see each bed's crossings and clearings without
        scanning the event list. ``slowest_bed_alerts_by_shift``
        splits those alerts by the shift on duty when each
        bed's last ack landed — one list per shift, day then
        night, each bed on each shift judged against its own
        threshold — its per-bed-per-shift threshold for that
        shift where one is set, else its per-bed threshold
        where one is set, else that shift's threshold from
        ``slowest_bed_alert_threshold_s_by_shift``, else the
        ward-wide threshold — so a bed that is slow on
        nights but fine on days alerts only under ``night``, with its mean and
        longest time on that shift and how many storms it
        cleared there — and each bed newly crossing the
        threshold on a shift also fires an
        ``alarm_storm_slowest_bed_by_shift`` hook event in
        the tick it crosses, naming the shift, through the
        same ``alarm_storm_hooks``, and a bed whose mean on
        a shift drops back below the threshold fires an
        ``alarm_storm_slowest_bed_by_shift_cleared`` event
        in the tick it recovers on that shift, with the
        same payload shape, re-arming the alert for that
        shift. ``slowest_bed_alert_history_by_shift``
        is the same episodes split by shift instead of by
        bed — one list per shift, day then night, oldest
        first, each with the bed, when it crossed, its mean
        and longest time on that shift then, the threshold,
        and how many storms it cleared there, plus when it
        cleared on that shift (null while still open) and
        the same figures at the clearing tick — and
        ``slowest_bed_alert_episode_count_by_shift`` counts
        them per shift, so a dashboard can see which shift
        keeps falling behind and when it recovered.
        Filtered to one shift, both maps carry only that
        shift.
        ``event_count``
        counts every alarm-storm hook event this run — storms
        starting, ending, being acknowledged, and beds
        crossing the slowest-bed threshold or recovering
        below it, on the ward as a whole and on each shift
        — and
        ``events`` lists them, each with the tick, the storm's
        shape, and whether the
        ward's hooks were invoked for it (``hook_invoked``)
        and the retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``alarm_storm_hooks`` carries the hook totals: whether
        any hook is configured, how many hook deliveries were
        invoked, how many failed, how many retries were spent,
        and how many deliveries eventually landed.
        """
        if shift is not None and shift not in ("day", "night"):
            raise ValueError("unknown shift %r" % (shift,))
        if bed_id is not None:
            self._monitor(bed_id)
        open_storm = self._alarm_storm_open
        storms = self._alarm_storm_views()
        events = [dict(e) for e in self.alarm_storm_events]
        episodes = list(self._slowest_bed_alert_episodes)
        episodes_by_shift = list(
            self._slowest_bed_alert_episodes_by_shift
        )
        if bed_id is not None:
            storms = [
                self._alarm_storm_view_for_bed(s, bed_id)
                for s in storms
                if bed_id in s["beds"]
            ]
            events = [
                e
                for e in events
                if e.get("bed") == bed_id
                or bed_id in e.get("beds", [])
            ]
            episodes = [
                e for e in episodes if e["bed"] == bed_id
            ]
            episodes_by_shift = [
                e
                for e in episodes_by_shift
                if e["bed"] == bed_id
            ]
        if shift is not None:
            current = self.staffing.shift_at(self.elapsed)
            narrowed = []
            for view in storms:
                acked_here = [
                    entry
                    for entry in view["bed_acks"]
                    if entry["ack_shift"] == shift
                ]
                # A storm still open belongs to the shift on
                # duty now, even before any of its alarms has
                # been acked — it is that shift's storm to
                # work — so it is listed with empty beds until
                # a bed's alarms are acked on it.
                is_open = view["ended_t"] is None
                if acked_here or (is_open and current == shift):
                    narrowed.append(
                        self._alarm_storm_view_for_shift(
                            view, shift
                        )
                    )
            storms = narrowed
            events = [
                e
                for e in events
                if e.get("shift") == shift
                or e.get("ack_shift") == shift
                or any(
                    entry.get("ack_shift") == shift
                    for entry in e.get("bed_acks", [])
                )
                or self.staffing.shift_at(e["t"]) == shift
            ]
            episodes = [
                e
                for e in episodes
                if self.staffing.shift_at(e["raised_t"])
                == shift
            ]
            episodes_by_shift = [
                e
                for e in episodes_by_shift
                if e["shift"] == shift
            ]
        if bed_id is None and shift is None:
            storm_active = open_storm is not None
            started_t = (
                open_storm["started_t"] if open_storm else None
            )
            alarms_in_window = len(self._alarm_storm_raised)
        elif bed_id is not None and shift is None:
            in_open = (
                open_storm is not None
                and bed_id in open_storm["beds"]
            )
            storm_active = in_open
            started_t = (
                open_storm["started_t"] if in_open else None
            )
            alarms_in_window = sum(
                1
                for _, raised_bed, _ in self._alarm_storm_raised
                if raised_bed == bed_id
            )
        elif bed_id is None:
            in_open = any(
                storm["ended_t"] is None for storm in storms
            )
            storm_active = in_open
            started_t = (
                next(
                    storm["started_t"]
                    for storm in storms
                    if storm["ended_t"] is None
                )
                if in_open
                else None
            )
            alarms_in_window = sum(
                1
                for raised_t, _, _ in self._alarm_storm_raised
                if self.staffing.shift_at(raised_t) == shift
            )
        else:
            # One bed on one shift: the open storm counts
            # only when that bed raised in it and this shift
            # is on duty now, and the window counts only
            # that bed's alarms raised on that shift.
            current = self.staffing.shift_at(self.elapsed)
            in_open = (
                open_storm is not None
                and bed_id in open_storm["beds"]
                and current == shift
            )
            storm_active = in_open
            started_t = (
                open_storm["started_t"] if in_open else None
            )
            alarms_in_window = sum(
                1
                for raised_t, raised_bed, _
                in self._alarm_storm_raised
                if raised_bed == bed_id
                and self.staffing.shift_at(raised_t) == shift
            )
        acknowledged = [s for s in storms if s["acknowledged"]]
        times = [
            s["time_to_ack_s"]
            for s in acknowledged
            if s["time_to_ack_s"] is not None
        ]
        bed_ack_totals = self._bed_ack_totals(storms)
        thresholds_by_shift = (
            self._slowest_bed_thresholds_by_shift()
        )
        thresholds_by_bed = self._slowest_bed_thresholds_by_bed()
        thresholds_by_bed_and_shift = (
            self._slowest_bed_thresholds_by_bed_and_shift()
        )
        if shift is not None:
            # A filtered summary reports only the shift it
            # names: that shift's threshold, and every
            # bed's threshold on that shift alone.
            thresholds_by_shift = {
                shift: thresholds_by_shift[shift]
            }
            thresholds_by_bed_and_shift = {
                bed: {shift: thresholds[shift]}
                for bed, thresholds in (
                    thresholds_by_bed_and_shift.items()
                )
            }
        if bed_id is not None:
            # A filtered summary reports only the bed it
            # names: that bed's threshold, and its
            # thresholds on each shift it still carries.
            thresholds_by_bed = {
                bed_id: thresholds_by_bed[bed_id]
            }
            thresholds_by_bed_and_shift = {
                bed: thresholds
                for bed, thresholds in (
                    thresholds_by_bed_and_shift.items()
                )
                if bed == bed_id
            }
        alerts_by_shift = self._slowest_bed_alerts_by_shift(
            storms
        )
        bed_ack_totals_by_shift = self._bed_ack_totals_by_shift(
            storms
        )
        ack_by_shift = self._ack_totals_by_shift(storms)
        history_by_shift = (
            self._slowest_bed_alert_history_by_shift(
                bed_id, episodes=episodes_by_shift
            )
        )
        episode_count_by_shift = {
            s: len(
                [
                    episode
                    for episode in episodes_by_shift
                    if episode["shift"] == s
                ]
            )
            for s in ("day", "night")
        }
        if shift is not None:
            # A filtered summary reports only the shift it
            # names: that shift's slowest-bed alerts, alert
            # history, and episode count alone.
            alerts_by_shift = {shift: alerts_by_shift[shift]}
            history_by_shift = {
                shift: history_by_shift[shift]
            }
            episode_count_by_shift = {
                shift: episode_count_by_shift[shift]
            }
            # And only that shift's per-bed ack totals: the
            # other shift's list is empty there by
            # construction, so carrying it would say nothing
            # a caller asking about one shift needs.
            bed_ack_totals_by_shift = {
                shift: bed_ack_totals_by_shift[shift]
            }
            # And only that shift's acknowledgement totals:
            # the other shift's entry names a shift the
            # caller did not ask about, so carrying it
            # would say nothing a caller asking about one
            # shift needs.
            ack_by_shift = {shift: ack_by_shift[shift]}
        summary = {
            "t": self.elapsed,
            "storm_active": storm_active,
            "started_t": started_t,
            "alarms_in_window": alarms_in_window,
            "threshold": self.alarm_storm["threshold"],
            "window_s": self.alarm_storm["window_s"],
            "acknowledgement": {
                "storms": len(storms),
                "acknowledged": len(acknowledged),
                "unacknowledged": len(storms) - len(acknowledged),
                "mean_time_to_ack_s": (
                    round(sum(times) / len(times), 3)
                    if times else None
                ),
                "max_time_to_ack_s": max(times) if times else None,
                "by_shift": ack_by_shift,
            },
            "storms": storms,
            "bed_ack_totals": bed_ack_totals,
            "bed_ack_totals_by_shift": bed_ack_totals_by_shift,
            "slowest_bed_alert_threshold_s": self.alarm_storm[
                "slowest_bed_alert_threshold_s"
            ],
            "slowest_bed_alert_threshold_s_by_shift": (
                thresholds_by_shift
            ),
            "slowest_bed_alert_threshold_s_by_bed": {
                str(bed): threshold
                for bed, threshold in thresholds_by_bed.items()
            },
            "slowest_bed_alert_threshold_s_by_bed_and_shift": {
                str(bed): thresholds
                for bed, thresholds in (
                    thresholds_by_bed_and_shift.items()
                )
            },
            "slowest_bed_alerts": self._slowest_bed_alerts(
                bed_ack_totals, storms
            ),
            "slowest_bed_alerts_by_shift": alerts_by_shift,
            "slowest_bed_alert_episode_count": len(episodes),
            "slowest_bed_alert_episode_count_by_shift": (
                episode_count_by_shift
            ),
            "slowest_bed_alert_history": (
                self._slowest_bed_alert_history(
                    bed_id, episodes=episodes
                )
            ),
            "slowest_bed_alert_history_by_shift": history_by_shift,
            "event_count": len(events),
            "events": events,
            "alarm_storm_hooks": (
                self.alarm_storm_hooks.summary()
            ),
        }
        if bed_id is not None:
            summary["bed"] = bed_id
        if shift is not None:
            summary["shift"] = shift
        return summary

    def _fire_lab_overdue_event(self, kind, bed_id, transition, now):
        """Fire one ward-level lab-overdue hook event.

        The payload carries the event kind, the tick, the bed,
        and the result — its name, when it was due, when it is
        now expected to land, how much it has been delayed, when
        its overdue alarm raised, and when it landed and the
        alarm cleared (null while it is still overdue) — so a
        hook can tell which result is late, how late it already
        is, and whether it has come back. The event is recorded
        on the audit trail with whether the hook was invoked
        for it, any synchronous error, and the retries and
        final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "bed": bed_id,
            "name": transition["name"],
            "due_at": transition["due_at"],
            "land_t": transition["land_t"],
            "delayed_s": transition["delayed_s"],
            "result_t": transition["result_t"],
            "overdue_raised_t": transition["overdue_raised_t"],
            "overdue_cleared_t": transition["overdue_cleared_t"],
        }
        self.lab_overdue_events.append(payload)
        result = self.lab_overdue_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _check_lab_overdue_transitions(self):
        """Fire the lab-overdue hooks for this tick's transitions.

        Called after the monitor loop, so this tick's lab
        state is already in: each monitor's overdue
        transitions — a result going overdue, or landing
        after being overdue — fire one hook event each, in
        the tick they happen. A result that stays overdue
        for twenty ticks fires once, not twenty times, and
        a second result going overdue fires again — the
        transitions are per result, not per run, so the
        hooks re-arm on their own.
        """
        for m in self.monitors:
            for transition in m.drain_lab_overdue_transitions():
                self._fire_lab_overdue_event(
                    transition["event"],
                    m.bed_id,
                    transition,
                    self.elapsed,
                )

    def _oxygen_outage_started(self, event, now):
        """Fire the start hook for one oxygen-outage event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_oxygen_outage_event(
            "oxygen_outage_started", event, now
        )

    def _oxygen_outage_ended(self, event, now):
        """Fire the end hook for one oxygen-outage event.

        Called by the chaos engine on the first tick after the
        event's window closes.
        """
        self._fire_oxygen_outage_event(
            "oxygen_outage_ended", event, now
        )

    def _power_outage_started(self, event, now):
        """Fire the start hook for one power-outage event.

        Called by the chaos engine on the first tick inside the
        event's window (see :meth:`chaos.ChaosEngine.apply`).
        """
        self._fire_power_outage_event(
            "power_outage_started", event, now
        )

    def _power_outage_ended(self, event, now):
        """Fire the end hook for one power-outage event.

        Called by the chaos engine on the first tick after the
        event's window closes.
        """
        self._fire_power_outage_event(
            "power_outage_ended", event, now
        )

    def _fire_power_outage_event(self, kind, event, now):
        """Fire one ward-level power-outage hook event.

        The payload carries the event kind, the tick, the
        outage window (``at``, ``ends``, ``duration``), the beds
        it targets, and the outage's battery and reboot times —
        so a hook can tell a ward-wide mains failure from a
        single-bed one and know how long the monitors run on
        battery before going dark. The event is recorded on the
        audit trail with whether the hook was invoked for it,
        any synchronous error, and the retries and final
        delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "power": dict(event.power),
        }
        self.power_outage_events.append(payload)
        result = self.power_outage_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _fire_oxygen_outage_event(self, kind, event, now):
        """Fire one ward-level oxygen-outage hook event.

        The payload carries the event kind, the tick, the
        outage window (``at``, ``ends``, ``duration``), the beds
        it targets, and the outage's rate, floor, and recovery
        rate — so a hook can tell a ward-wide supply failure
        from a single-bed one and know how far patients will
        fall. The event is recorded on the audit trail with
        whether the hook was invoked for it, any synchronous
        error, and the retries and final delivery outcome.
        """
        payload = {
            "event": kind,
            "t": now,
            "at": event.at,
            "ends": event.end,
            "duration": event.duration,
            "beds": event.targets(self),
            "oxygen": dict(event.oxygen),
        }
        self.oxygen_outage_events.append(payload)
        result = self.oxygen_outage_hooks.fire(
            dict(payload),
            record=payload,
        )
        payload["hook_invoked"] = result["invoked"]
        payload["hook_errors"] = result["errors"]

    def _check_oxygen_floor_hits(self):
        """Fire one floor-hit hook per patient per outage.

        A monitor flags the tick its deficit first reaches the
        outage's floor; the ward fires one
        ``oxygen_spo2_floor_hit`` event for that bed — with the
        bed, the tick, the SpO2 the patient is sitting on, the
        floor, and the deficit that got them there — and
        remembers the bed until its deficit recovers to zero, so
        a patient sitting on the floor fires once, not once a
        tick, and a later outage can fire for them again. A
        callback can use the event to escalate: the patient has
        hit the lowest saturation the outage can push them to,
        and the low_spo2 alarm and NEWS2 climb from here are
        the outage doing its worst.
        """
        for m in self.monitors:
            if m.oxygen_deficit <= 0:
                self._oxygen_floor_fired.discard(m.bed_id)
                continue
            if not m.oxygen_floor_hit:
                continue
            if m.bed_id in self._oxygen_floor_fired:
                continue
            self._oxygen_floor_fired.add(m.bed_id)
            payload = {
                "event": "oxygen_spo2_floor_hit",
                "t": self.elapsed,
                "bed": m.bed_id,
                "spo2": m.reported_signs()["spo2"],
                "floor": (
                    m.oxygen_outage_cfg["floor"]
                    if m.oxygen_outage_cfg is not None
                    else None
                ),
                "deficit": m.oxygen_deficit,
            }
            self.oxygen_outage_events.append(payload)
            result = self.oxygen_outage_hooks.fire(
                dict(payload),
                record=payload,
            )
            payload["hook_invoked"] = result["invoked"]
            payload["hook_errors"] = result["errors"]

    def oxygen_outage_summary(self):
        """Per-bed oxygen-outage state and ward totals.

        ``beds`` carries each bed's outage state — whether the
        supply is down, when it returns, and how many SpO2
        points its patient has lost to it — ``beds_on_oxygen``
        counts the patients the supply feeds, ``beds_desaturating``
        counts the ones currently below their walked saturation
        (including a patient still recovering after the supply
        returned), and ``max_deficit`` is the largest SpO2 loss
        on any bed, so a client can see at a glance how far the
        ward's oxygen-dependent patients have fallen.
        ``event_count`` counts every oxygen-outage hook event this
        run — outage starts, outage ends, and per-patient SpO2
        floor hits — and ``events`` lists them, each with the
        tick, the outage window or the bed and floor, and whether
        the ward's hooks were invoked for it (``hook_invoked``)
        and the retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``oxygen_outage_hooks`` carries the hook totals: whether
        any hook is configured, how many hook deliveries were
        invoked, how many failed, how many retries were spent,
        and how many deliveries eventually landed.
        """
        beds = [m.oxygen_outage_detail(self.elapsed) for m in self.monitors]
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_on_oxygen": sum(1 for b in beds if b["on_oxygen"]),
            "beds_desaturating": sum(
                1 for b in beds if b["desaturating"]
            ),
            "max_deficit": max((b["deficit"] for b in beds), default=0.0),
            "event_count": len(self.oxygen_outage_events),
            "events": [dict(e) for e in self.oxygen_outage_events],
            "oxygen_outage_hooks": (
                self.oxygen_outage_hooks.summary()
            ),
        }

    def power_outage_summary(self):
        """Per-bed power-outage state and ward totals.

        ``beds`` carries each bed's outage state — whether the
        mains is down, when it returns, whether the monitor is
        on battery, dark, or rebooting, and how many ticks this
        stay it has been dark — ``beds_on_battery`` counts the
        monitors still running on backup, ``beds_dark`` counts
        the ones that have gone dark (battery dead or still
        rebooting), ``beds_rebooting`` counts the ones waiting
        out a reboot after power returned, and ``dark_ticks``
        counts every dark tick across the ward, so a client can
        see at a glance how much of the ward the outage has
        blinded and for how long.
        ``event_count`` counts every power-outage hook event this
        run — outage starts and outage ends — and ``events``
        lists them, each with the tick, the outage window, and
        whether the ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final delivery
        outcome (``hook_retries``, ``hook_final_status``);
        ``power_outage_hooks`` carries the hook totals: whether
        any hook is configured, how many hook deliveries were
        invoked, how many failed, how many retries were spent,
        and how many deliveries eventually landed.
        """
        beds = [m.power_outage_detail(self.elapsed) for m in self.monitors]
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_on_battery": sum(
                1 for b in beds if b["on_battery"]
            ),
            "beds_dark": sum(1 for b in beds if b["dark"]),
            "beds_rebooting": sum(
                1 for b in beds if b["rebooting"]
            ),
            "dark_ticks": sum(b["dark_ticks"] for b in beds),
            "event_count": len(self.power_outage_events),
            "events": [dict(e) for e in self.power_outage_events],
            "power_outage_hooks": (
                self.power_outage_hooks.summary()
            ),
        }

    def network_outage_summary(self):
        """Per-bed network-outage state and ward totals.

        ``beds`` carries each bed's outage state — whether the
        link to the central station is down, when it returns,
        how many readings are buffered locally, and this stay's
        buffered / synced / dropped counts and undelivered
        alarms — ``beds_down`` counts the beds whose link is
        down, ``backlog`` is the buffered readings across the
        ward, and ``buffered`` / ``synced`` / ``dropped`` /
        ``alarms_undelivered`` / ``alarms_synced`` are the ward
        totals, so a client can see at a glance how much of the
        ward the outage has cut off, how much data is waiting to
        sync, and how much the outage has already cost.
        ``event_count`` counts every network-outage hook event this
        run — outage starts and outage ends — and ``events``
        lists them, each with the tick, the outage window, and
        whether the ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final delivery
        outcome (``hook_retries``, ``hook_final_status``);
        ``network_outage_hooks`` carries the hook totals: whether
        any hook is configured, how many hook deliveries were
        invoked, how many failed, how many retries were spent,
        and how many deliveries eventually landed.
        """
        beds = [m.network_outage_detail(self.elapsed) for m in self.monitors]
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_down": sum(1 for b in beds if b["outage_active"]),
            "backlog": sum(b["backlog"] for b in beds),
            "buffered": sum(b["buffered"] for b in beds),
            "synced": sum(b["synced"] for b in beds),
            "dropped": sum(b["dropped"] for b in beds),
            "alarms_undelivered": sum(
                b["alarms_undelivered"] for b in beds
            ),
            "alarms_synced": sum(b["alarms_synced"] for b in beds),
            "event_count": len(self.network_outage_events),
            "events": [dict(e) for e in self.network_outage_events],
            "network_outage_hooks": (
                self.network_outage_hooks.summary()
            ),
        }

    def medication_stockout_summary(self):
        """Per-bed medication-stockout state and ward totals.

        ``beds`` carries each bed's stockout state — whether the
        pharmacy is out of a medication, which one, when the stock
        returns, and how far each vital has drifted for want of
        the drug — ``beds_affected`` counts the beds whose stock
        is out, ``beds_drifting`` counts the ones whose vitals
        are currently off (including a patient still recovering
        after the stock returned), ``meds`` lists the medications
        currently stocked out across the ward, and ``max_drift``
        is the largest absolute drift on any bed per vital, so a
        client can see at a glance how far the ward's patients
        have drifted off their drugs and how far they still have
        to recover.
        ``event_count`` counts every medication-stockout hook
        event this run — stockout starts and stockout ends —
        and ``events`` lists them, each with the tick, the
        stockout window, and whether the ward's hooks were
        invoked for it (``hook_invoked``) and the retries and
        final delivery outcome (``hook_retries``,
        ``hook_final_status``); ``medication_stockout_hooks``
        carries the hook totals: whether any hook is configured,
        how many hook deliveries were invoked, how many failed,
        how many retries were spent, and how many deliveries
        eventually landed.
        """
        beds = [m.med_stockout_detail(self.elapsed) for m in self.monitors]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["outage_active"]
            ),
            "beds_drifting": sum(1 for b in beds if b["drifting"]),
            "meds": sorted(
                {b["med"] for b in beds if b["outage_active"]}
            ),
            "max_drift": max_drift,
            "event_count": len(self.medication_stockout_events),
            "events": [dict(e) for e in self.medication_stockout_events],
            "medication_stockout_hooks": (
                self.medication_stockout_hooks.summary()
            ),
        }

    def pump_failure_summary(self):
        """Per-bed infusion-pump-failure state and ward totals.

        ``beds`` carries each bed's pump state — whether the
        pump is down, which infusion it was delivering, when
        it is running again, and how far each vital has drifted
        for want of the infusion — ``beds_affected`` counts the
        beds whose pump is down, ``beds_drifting`` counts the
        ones whose vitals are currently off (including a patient
        still recovering after the pump restarted),
        ``infusions`` lists the infusions currently stopped
        across the ward, and ``max_drift`` is the largest
        absolute drift on any bed per vital, so a client can see
        at a glance how far the ward's infusion patients have
        drifted off their drugs and how far they still have
        to recover.
        ``event_count`` counts every pump-failure hook event
        this run — pump failures and pump restarts — and
        ``events`` lists them, each with the tick, the failure
        window, and whether the ward's hooks were invoked for
        it (``hook_invoked``) and the retries and final
        delivery outcome (``hook_retries``,
        ``hook_final_status``); ``pump_failure_hooks`` carries
        the hook totals: whether any hook is configured, how
        many hook deliveries were invoked, how many failed,
        how many retries were spent, and how many deliveries
        eventually landed.
        """
        beds = [m.pump_failure_detail(self.elapsed) for m in self.monitors]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["failure_active"]
            ),
            "beds_drifting": sum(1 for b in beds if b["drifting"]),
            "infusions": sorted(
                {
                    b["infusion"]
                    for b in beds
                    if b["failure_active"] and b["infusion"] is not None
                }
            ),
            "max_drift": max_drift,
            "event_count": len(self.pump_failure_events),
            "events": [dict(e) for e in self.pump_failure_events],
            "pump_failure_hooks": (
                self.pump_failure_hooks.summary()
            ),
        }

    def ventilator_failure_summary(self):
        """Per-bed ventilator-failure state and ward totals.

        ``beds`` carries each bed's ventilator state — whether
        the patient is on a ventilator, whether the ventilator
        is down, when it is running again, and how far each
        vital has drifted for want of ventilatory support —
        ``beds_on_ventilator`` counts the patients on a
        ventilator, ``beds_affected`` counts the beds whose
        ventilator is down, ``beds_drifting`` counts the ones
        whose vitals are currently off (including a patient
        still recovering after the ventilator restarted), and
        ``max_drift`` is the largest absolute drift on any bed
        per vital, so a client can see at a glance how far the
        ward's ventilated patients have drifted off support
        and how far they still have to recover.
        ``event_count`` counts every ventilator-failure hook
        event this run — ventilator failures and ventilator
        restarts — and ``events`` lists them, each with the
        tick, the failure window, and whether the ward's hooks
        were invoked for it (``hook_invoked``) and the retries
        and final delivery outcome (``hook_retries``,
        ``hook_final_status``); ``ventilator_failure_hooks``
        carries the hook totals: whether any hook is
        configured, how many hook deliveries were invoked, how
        many failed, how many retries were spent, and how many
        deliveries eventually landed.
        """
        beds = [
            m.ventilator_failure_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_on_ventilator": sum(
                1 for b in beds if b["on_ventilator"]
            ),
            "beds_affected": sum(
                1 for b in beds if b["failure_active"]
            ),
            "beds_drifting": sum(1 for b in beds if b["drifting"]),
            "max_drift": max_drift,
            "event_count": len(self.ventilator_failure_events),
            "events": [
                dict(e) for e in self.ventilator_failure_events
            ],
            "ventilator_failure_hooks": (
                self.ventilator_failure_hooks.summary()
            ),
        }

    def dialysis_failure_summary(self):
        """Per-bed dialysis-failure state and ward totals.

        ``beds`` carries each bed's dialysis state — whether
        the patient is on dialysis, whether the machine is
        down, when it is running again, and how far each
        vital has drifted for want of renal replacement —
        ``beds_on_dialysis`` counts the patients on dialysis,
        ``beds_affected`` counts the beds whose machine is
        down, ``beds_drifting`` counts the ones whose vitals
        are currently off (including a patient still
        recovering after the machine restarted), and
        ``max_drift`` is the largest absolute drift on any bed
        per vital, so a client can see at a glance how far the
        ward's dialysis patients have drifted off treatment
        and how far they still have to recover.
        ``event_count`` counts every dialysis-failure hook
        event this run — dialysis machines failing and
        restarting — and ``events`` lists them, each with the
        tick, the failure window, and whether the ward's hooks
        were invoked for it (``hook_invoked``) and the retries
        and final delivery outcome (``hook_retries``,
        ``hook_final_status``); ``dialysis_failure_hooks``
        carries the hook totals: whether any hook is
        configured, how many hook deliveries were invoked, how
        many failed, how many retries were spent, and how many
        deliveries eventually landed.
        """
        beds = [
            m.dialysis_failure_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_on_dialysis": sum(
                1 for b in beds if b["on_dialysis"]
            ),
            "beds_affected": sum(
                1 for b in beds if b["failure_active"]
            ),
            "beds_drifting": sum(1 for b in beds if b["drifting"]),
            "max_drift": max_drift,
            "event_count": len(self.dialysis_failure_events),
            "events": [
                dict(e) for e in self.dialysis_failure_events
            ],
            "dialysis_failure_hooks": (
                self.dialysis_failure_hooks.summary()
            ),
        }

    def cardiac_arrest_summary(self):
        """Per-bed cardiac-arrest state and ward totals.

        ``beds`` carries each bed's arrest state — whether
        the patient is in arrest, when the arrest ends, and
        how far each vital has drifted for want of a beating
        heart — ``beds_affected`` counts the beds whose
        patient is in arrest, ``beds_drifting`` counts the
        ones whose vitals are currently off (including a
        patient still recovering after the arrest ended),
        and ``max_drift`` is the largest absolute drift on
        any bed per vital, so a client can see at a glance
        how far the ward's arresting patients have drifted
        and how far they still have to recover.
        ``event_count`` counts every cardiac-arrest hook
        event this run — arrests starting and spontaneous
        circulation returning — and ``events`` lists them,
        each with the tick, the arrest window, and whether
        the ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final delivery
        outcome (``hook_retries``, ``hook_final_status``);
        ``cardiac_arrest_hooks`` carries the hook totals:
        whether any hook is configured, how many hook
        deliveries were invoked, how many failed, how many
        retries were spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.cardiac_arrest_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["arrest_active"]
            ),
            "beds_drifting": sum(1 for b in beds if b["drifting"]),
            "max_drift": max_drift,
            "event_count": len(self.cardiac_arrest_events),
            "events": [
                dict(e) for e in self.cardiac_arrest_events
            ],
            "cardiac_arrest_hooks": (
                self.cardiac_arrest_hooks.summary()
            ),
        }

    def sepsis_summary(self):
        """Per-bed sepsis-deterioration state and ward totals.

        ``beds`` carries each bed's sepsis state — whether
        the patient is deteriorating, when the deterioration
        ends, and how far each vital has drifted for want of
        treatment — ``beds_affected`` counts the beds whose
        patient is deteriorating, ``beds_drifting`` counts
        the ones whose vitals are currently off (including a
        patient still stabilising after the deterioration
        ended), and ``max_drift`` is the largest absolute
        drift on any bed per vital, so a client can see at a
        glance how far the ward's septic patients have
        drifted and how far they still have to recover.
        ``event_count`` counts every sepsis hook event this
        run — deteriorations starting and patients
        stabilising — and ``events`` lists them, each with
        the tick, the sepsis window, the beds it covers, and
        whether the ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final delivery
        outcome (``hook_retries``, ``hook_final_status``);
        ``sepsis_hooks`` carries the hook totals: whether
        any hook is configured, how many hook deliveries
        were invoked, how many failed, how many retries
        were spent, and how many deliveries eventually
        landed.
        """
        beds = [
            m.sepsis_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["sepsis_active"]
            ),
            "beds_drifting": sum(1 for b in beds if b["drifting"]),
            "max_drift": max_drift,
            "event_count": len(self.sepsis_events),
            "events": [
                dict(e) for e in self.sepsis_events
            ],
            "sepsis_hooks": (
                self.sepsis_hooks.summary()
            ),
        }

    def anaphylaxis_summary(self):
        """Per-bed anaphylaxis state and ward totals.

        ``beds`` carries each bed's reaction state — whether
        the patient is reacting, when the reaction ends, and
        how far each vital has drifted for want of
        treatment — ``beds_affected`` counts the beds whose
        patient is reacting, ``beds_drifting`` counts
        the ones whose vitals are currently off (including a
        patient still stabilising after the reaction
        ended), and ``max_drift`` is the largest absolute
        drift on any bed per vital, so a client can see at a
        glance how far the ward's reacting patients have
        drifted and how far they still have to recover.
        ``event_count`` counts every anaphylaxis hook event
        this run — reactions starting and patients
        stabilising — and ``events`` lists them, each with
        the tick, the anaphylaxis window, the beds it covers,
        and whether the ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final delivery
        outcome (``hook_retries``, ``hook_final_status``);
        ``anaphylaxis_hooks`` carries the hook totals:
        whether any hook is configured, how many hook
        deliveries were invoked, how many failed, how many
        retries were spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.anaphylaxis_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["anaphylaxis_active"]
            ),
            "beds_drifting": sum(1 for b in beds if b["drifting"]),
            "max_drift": max_drift,
            "event_count": len(self.anaphylaxis_events),
            "events": [
                dict(e) for e in self.anaphylaxis_events
            ],
            "anaphylaxis_hooks": (
                self.anaphylaxis_hooks.summary()
            ),
        }

    def hemorrhage_summary(self):
        """Per-bed hemorrhage state and ward totals.

        ``beds`` carries each bed's bleeding state —
        whether the patient is bleeding, when the bleeding
        is controlled, and how far each vital has drifted
        for want of volume — ``beds_affected`` counts the
        beds whose patient is bleeding, ``beds_drifting``
        counts the ones whose vitals are currently off
        (including a patient still stabilising after the
        bleeding was controlled), and ``max_drift`` is the
        largest absolute drift on any bed per vital, so a
        client can see at a glance how far the ward's
        bleeding patients have drifted and how far they
        still have to recover.
        ``event_count`` counts every hemorrhage hook event
        this run — bleeds starting and bleeds being
        controlled — and ``events`` lists them, each with
        the tick, the hemorrhage window, the beds it covers,
        and whether the ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final delivery
        outcome (``hook_retries``, ``hook_final_status``);
        ``hemorrhage_hooks`` carries the hook totals:
        whether any hook is configured, how many hook
        deliveries were invoked, how many failed, how many
        retries were spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.hemorrhage_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["hemorrhage_active"]
            ),
            "beds_drifting": sum(1 for b in beds if b["drifting"]),
            "max_drift": max_drift,
            "event_count": len(self.hemorrhage_events),
            "events": [
                dict(e) for e in self.hemorrhage_events
            ],
            "hemorrhage_hooks": (
                self.hemorrhage_hooks.summary()
            ),
        }


    def cold_exposure_summary(self):
        """Per-bed cold-exposure state and ward totals.

        ``beds`` carries each bed's cold-exposure state —
        whether the patient is exposed to the cold, when the
        patient is rewarmed, and how far each vital has
        drifted for want of warmth — ``beds_affected`` counts
        the beds whose patient is exposed, ``beds_drifting``
        counts the ones whose vitals are currently off
        (including a patient still stabilising after being
        rewarmed), and ``max_drift`` is the largest absolute
        drift on any bed per vital, so a client can see at a
        glance how far the ward's cold patients have drifted
        and how far they still have to recover.
        ``event_count`` counts every cold-exposure hook event
        this run — exposures starting and patients being
        rewarmed — and ``events`` lists them, each with
        the tick, the cold-exposure window, the beds it covers,
        and whether the ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final delivery
        outcome (``hook_retries``, ``hook_final_status``);
        ``cold_exposure_hooks`` carries the hook totals:
        whether any hook is configured, how many hook
        deliveries were invoked, how many failed, how many
        retries were spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.cold_exposure_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["cold_exposure_active"]
            ),
            "beds_drifting": sum(1 for b in beds if b["drifting"]),
            "max_drift": max_drift,
            "event_count": len(self.cold_exposure_events),
            "events": [
                dict(e) for e in self.cold_exposure_events
            ],
            "cold_exposure_hooks": (
                self.cold_exposure_hooks.summary()
            ),
        }


    def heat_exposure_summary(self):
        """Per-bed heat-exposure state and ward totals.

        ``beds`` carries each bed's heat-exposure state —
        whether the patient is exposed to the heat, when the
        patient is cooled, and how far each vital has
        drifted from the heat — ``beds_affected`` counts the
        beds whose patient is exposed, ``beds_drifting``
        counts the ones whose vitals are currently off
        (including a patient still stabilising after being
        cooled), and ``max_drift`` is the largest absolute
        drift on any bed per vital, so a client can see at a
        glance how far the ward's overheating patients have
        drifted and how far they still have to recover.
        ``event_count`` counts every heat-exposure hook event
        this run — exposures starting and patients being
        cooled — and ``events`` lists them, each with
        the tick, the heat-exposure window, the beds it covers,
        and whether the ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final delivery
        outcome (``hook_retries``, ``hook_final_status``);
        ``heat_exposure_hooks`` carries the hook totals:
        whether any hook is configured, how many hook
        deliveries were invoked, how many failed, how many
        retries were spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.heat_exposure_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["heat_exposure_active"]
            ),
            "beds_drifting": sum(1 for b in beds if b["drifting"]),
            "max_drift": max_drift,
            "event_count": len(self.heat_exposure_events),
            "events": [
                dict(e) for e in self.heat_exposure_events
            ],
            "heat_exposure_hooks": (
                self.heat_exposure_hooks.summary()
            ),
        }

    def smoke_inhalation_summary(self):
        """Per-bed smoke-inhalation state and ward totals.

        ``beds`` carries each bed's smoke-inhalation state
        — whether the patient is breathing smoke, when the
        patient reaches clean air, and how far each vital
        has drifted from the smoke — ``beds_affected``
        counts the beds whose patient is breathing smoke,
        ``beds_drifting`` counts the ones whose vitals are
        currently off (including a patient still
        stabilising after reaching clean air), and
        ``max_drift`` is the largest absolute drift on any
        bed per vital, so a client can see at a glance how
        far the ward's smoke-inhalation patients have
        drifted and how far they still have to recover.
        ``event_count`` counts every smoke-inhalation hook
        event this run — inhalations starting and patients
        reaching clean air — and ``events`` lists them,
        each with the tick, the smoke-inhalation window,
        the beds it covers, and whether the ward's hooks
        were invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``smoke_inhalation_hooks`` carries the hook totals:
        whether any hook is configured, how many hook
        deliveries were invoked, how many failed, how many
        retries were spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.smoke_inhalation_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["smoke_inhalation_active"]
            ),
            "beds_drifting": sum(1 for b in beds if b["drifting"]),
            "max_drift": max_drift,
            "event_count": len(
                self.smoke_inhalation_events
            ),
            "events": [
                dict(e)
                for e in self.smoke_inhalation_events
            ],
            "smoke_inhalation_hooks": (
                self.smoke_inhalation_hooks.summary()
            ),
        }

    def opioid_overdose_summary(self):
        """Per-bed opioid-overdose state and ward totals.

        ``beds`` carries each bed's opioid-overdose state
        — whether the patient is overdosing, when the
        overdose is reversed, and how far each vital has
        drifted from the overdose — ``beds_affected``
        counts the beds whose patient is overdosing,
        ``beds_drifting`` counts the ones whose vitals are
        currently off (including a patient still
        stabilising after the overdose is reversed), and
        ``max_drift`` is the largest absolute drift on any
        bed per vital, so a client can see at a glance how
        far the ward's overdosing patients have drifted
        and how far they still have to recover.
        ``event_count`` counts every opioid-overdose hook
        event this run — overdoses starting and overdoses
        being reversed — and ``events`` lists them, each
        with the tick, the opioid-overdose window, the
        beds it covers, and whether the ward's hooks
        were invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``opioid_overdose_hooks`` carries the hook totals:
        whether any hook is configured, how many hook
        deliveries were invoked, how many failed, how many
        retries were spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.opioid_overdose_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["opioid_overdose_active"]
            ),
            "beds_drifting": sum(1 for b in beds if b["drifting"]),
            "max_drift": max_drift,
            "event_count": len(
                self.opioid_overdose_events
            ),
            "events": [
                dict(e)
                for e in self.opioid_overdose_events
            ],
            "opioid_overdose_hooks": (
                self.opioid_overdose_hooks.summary()
            ),
        }

    def pulmonary_embolism_summary(self):
        """Per-bed pulmonary-embolism state and ward totals.

        ``beds`` carries each bed's pulmonary-embolism
        state — whether the patient is embolising, when
        the embolism is treated, and how far each vital
        has drifted from the embolism —
        ``beds_affected`` counts the beds whose patient
        is embolising, ``beds_drifting`` counts the ones
        whose vitals are currently off (including a
        patient still stabilising after the embolism is
        treated), and ``max_drift`` is the largest
        absolute drift on any bed per vital, so a client
        can see at a glance how far the ward's
        embolising patients have drifted and how far
        they still have to recover.
        ``event_count`` counts every pulmonary-embolism
        hook event this run — embolisms starting and
        embolisms being treated — and ``events`` lists
        them, each with the tick, the pulmonary-embolism
        window, the beds it covers, and whether the
        ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final
        delivery outcome (``hook_retries``,
        ``hook_final_status``);
        ``pulmonary_embolism_hooks`` carries the hook
        totals: whether any hook is configured, how many
        hook deliveries were invoked, how many failed,
        how many retries were spent, and how many
        deliveries eventually landed.
        """
        beds = [
            m.pulmonary_embolism_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1
                for b in beds
                if b["pulmonary_embolism_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.pulmonary_embolism_events
            ),
            "events": [
                dict(e)
                for e in self.pulmonary_embolism_events
            ],
            "pulmonary_embolism_hooks": (
                self.pulmonary_embolism_hooks.summary()
            ),
        }

    def stroke_summary(self):
        """Per-bed stroke state and ward totals.

        ``beds`` carries each bed's stroke state —
        whether the patient is having a stroke, when
        the stroke is treated, and how far each vital
        has drifted from the stroke — ``beds_affected``
        counts the beds whose patient is having a
        stroke, ``beds_drifting`` counts the ones whose
        vitals are currently off (including a patient
        still stabilising after the stroke is treated),
        and ``max_drift`` is the largest absolute drift
        on any bed per vital, so a client can see at a
        glance how far the ward's stroke patients have
        drifted and how far they still have to recover.
        ``event_count`` counts every stroke hook event
        this run — strokes starting and strokes being
        treated — and ``events`` lists them, each with
        the tick, the stroke window, the beds it covers,
        and whether the ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final
        delivery outcome (``hook_retries``,
        ``hook_final_status``); ``stroke_hooks`` carries
        the hook totals: whether any hook is configured,
        how many hook deliveries were invoked, how many
        failed, how many retries were spent, and how
        many deliveries eventually landed.
        """
        beds = [
            m.stroke_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["stroke_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(self.stroke_events),
            "events": [
                dict(e) for e in self.stroke_events
            ],
            "stroke_hooks": self.stroke_hooks.summary(),
        }


    def hypoglycemia_summary(self):
        """Per-bed hypoglycemia state and ward totals.

        ``beds`` carries each bed's hypoglycemia state
        — whether the patient is hypoglycemic, when
        glucose is given, and how far each vital has
        drifted from the hypoglycemia —
        ``beds_affected`` counts the beds whose patient
        is hypoglycemic, ``beds_drifting`` counts the
        ones whose vitals are currently off (including
        a patient still stabilising after glucose is
        given), and ``max_drift`` is the largest
        absolute drift on any bed per vital, so a
        client can see at a glance how far the ward's
        hypoglycemic patients have drifted and how far
        they still have to recover.
        ``event_count`` counts every hypoglycemia hook
        event this run — hypoglycemias starting and
        glucose being given — and ``events`` lists them,
        each with the tick, the hypoglycemia window, the
        beds it covers, and whether the ward's hooks
        were invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``hypoglycemia_hooks`` carries the hook totals:
        whether any hook is configured, how many hook
        deliveries were invoked, how many failed, how
        many retries were spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.hypoglycemia_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["hypoglycemia_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(self.hypoglycemia_events),
            "events": [
                dict(e) for e in self.hypoglycemia_events
            ],
            "hypoglycemia_hooks": (
                self.hypoglycemia_hooks.summary()
            ),
        }


    def hyperkalemia_summary(self):
        """Per-bed hyperkalemia state and ward totals.

        ``beds`` carries each bed's hyperkalemia state
        — whether the patient is hyperkalemic, when
        potassium treatment ends the window, and how far
        each vital has drifted from the hyperkalemia —
        ``beds_affected`` counts the beds whose patient
        is hyperkalemic, ``beds_drifting`` counts the
        ones whose vitals are currently off (including
        a patient still stabilising after treatment),
        and ``max_drift`` is the largest absolute drift
        on any bed per vital, so a client can see at a
        glance how far the ward's hyperkalemic patients
        have drifted and how far they still have to
        recover.
        ``event_count`` counts every hyperkalemia hook
        event this run — hyperkalemias starting and
        potassium being treated — and ``events`` lists
        them, each with the tick, the hyperkalemia
        window, the beds it covers, and whether the
        ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final
        delivery outcome (``hook_retries``,
        ``hook_final_status``); ``hyperkalemia_hooks``
        carries the hook totals: whether any hook is
        configured, how many hook deliveries were
        invoked, how many failed, how many retries were
        spent, and how many deliveries eventually
        landed.
        """
        beds = [
            m.hyperkalemia_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["hyperkalemia_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(self.hyperkalemia_events),
            "events": [
                dict(e) for e in self.hyperkalemia_events
            ],
            "hyperkalemia_hooks": (
                self.hyperkalemia_hooks.summary()
            ),
        }

    def status_epilepticus_summary(self):
        """Per-bed status-epilepticus state and ward totals.

        ``beds`` carries each bed's status-epilepticus
        state — whether the patient is seizing, when
        stopping the seizure ends the window, and how far
        each vital has drifted from the status
        epilepticus — ``beds_affected`` counts the beds
        whose patient is seizing, ``beds_drifting``
        counts the ones whose vitals are currently off
        (including a patient still stabilising after the
        seizure stops), and ``max_drift`` is the largest
        absolute drift on any bed per vital, so a client
        can see at a glance how far the ward's seizing
        patients have drifted and how far they still
        have to recover. ``event_count`` counts every
        status-epilepticus hook event this run —
        seizures that will not stop starting and
        seizures being stopped — and ``events`` lists
        them, each with the tick, the status-epilepticus
        window, the beds it covers, and whether the
        ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final
        delivery outcome (``hook_retries``,
        ``hook_final_status``); ``status_epilepticus_hooks``
        carries the hook totals: whether any hook is
        configured, how many hook deliveries were
        invoked, how many failed, how many retries were
        spent, and how many deliveries eventually
        landed.
        """
        beds = [
            m.status_epilepticus_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1
                for b in beds
                if b["status_epilepticus_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(self.status_epilepticus_events),
            "events": [
                dict(e) for e in self.status_epilepticus_events
            ],
            "status_epilepticus_hooks": (
                self.status_epilepticus_hooks.summary()
            ),
        }

    def diabetic_ketoacidosis_summary(self):
        """Per-bed diabetic-ketoacidosis state and ward totals.

        ``beds`` carries each bed's
        diabetic-ketoacidosis state — whether the
        patient is in ketoacidosis, when closing the
        anion gap ends the window, and how far each
        vital has drifted from the ketoacidosis —
        ``beds_affected`` counts the beds whose patient
        is in ketoacidosis, ``beds_drifting`` counts
        the ones whose vitals are currently off
        (including a patient still stabilising after
        the gap closes), and ``max_drift`` is the
        largest absolute drift on any bed per vital, so
        a client can see at a glance how far the ward's
        ketoacidotic patients have drifted and how far
        they still have to recover. ``event_count``
        counts every diabetic-ketoacidosis hook event
        this run — ketoacidoses starting and anion
        gaps closing — and ``events`` lists them, each
        with the tick, the diabetic-ketoacidosis
        window, the beds it covers, and whether the
        ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final
        delivery outcome (``hook_retries``,
        ``hook_final_status``);
        ``diabetic_ketoacidosis_hooks`` carries the
        hook totals: whether any hook is configured,
        how many hook deliveries were invoked, how
        many failed, how many retries were spent, and
        how many deliveries eventually landed.
        """
        beds = [
            m.diabetic_ketoacidosis_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1
                for b in beds
                if b["diabetic_ketoacidosis_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.diabetic_ketoacidosis_events
            ),
            "events": [
                dict(e)
                for e in self.diabetic_ketoacidosis_events
            ],
            "diabetic_ketoacidosis_hooks": (
                self.diabetic_ketoacidosis_hooks.summary()
            ),
        }

    def thyroid_storm_summary(self):
        """Per-bed thyroid-storm state and ward totals.

        ``beds`` carries each bed's thyroid-storm state
        — whether the patient is in thyroid storm, when
        bringing the storm under control ends the
        window, and how far each vital has drifted from
        the storm — ``beds_affected`` counts the beds
        whose patient is in thyroid storm,
        ``beds_drifting`` counts the ones whose vitals
        are currently off (including a patient still
        stabilising after the storm is controlled), and
        ``max_drift`` is the largest absolute drift on
        any bed per vital, so a client can see at a
        glance how far the ward's thyroid-storm patients
        have drifted and how far they still have to
        recover. ``event_count`` counts every
        thyroid-storm hook event this run — thyroid
        storms starting and storms being brought under
        control — and ``events`` lists them, each with
        the tick, the thyroid-storm window, the beds
        it covers, and whether the ward's hooks were
        invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``thyroid_storm_hooks`` carries the hook
        totals: whether any hook is configured, how
        many hook deliveries were invoked, how many
        failed, how many retries were spent, and how
        many deliveries eventually landed.
        """
        beds = [
            m.thyroid_storm_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["thyroid_storm_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.thyroid_storm_events
            ),
            "events": [
                dict(e)
                for e in self.thyroid_storm_events
            ],
            "thyroid_storm_hooks": (
                self.thyroid_storm_hooks.summary()
            ),
        }

    def malignant_hyperthermia_summary(self):
        """Per-bed malignant-hyperthermia state and ward totals.

        ``beds`` carries each bed's malignant-hyperthermia state
        — whether the patient is in malignant
        hyperthermia, when dantrolene and cooling end
        the window, and how far each vital has drifted
        from the crisis — ``beds_affected`` counts the
        beds whose patient is in malignant
        hyperthermia, ``beds_drifting`` counts the ones
        whose vitals are currently off (including a
        patient still stabilising after the crisis is
        treated), and
        ``max_drift`` is the largest absolute drift on
        any bed per vital, so a client can see at a
        glance how far the ward's malignant-hyperthermia patients
        have drifted and how far they still have to
        recover. ``event_count`` counts every
        malignant-hyperthermia hook event this run —
        malignant hyperthermias starting and dantrolene
        and cooling treating the crisis — and ``events``
        lists them, each with the tick, the
        malignant-hyperthermia window, the beds it
        covers, and whether the ward's hooks were
        invoked for it (``hook_invoked``) and the retries
        and final delivery outcome (``hook_retries``,
        ``hook_final_status``);
        ``malignant_hyperthermia_hooks`` carries the hook
        totals: whether any hook is configured, how many
        hook deliveries were invoked, how many failed,
        how many retries were spent, and how many
        deliveries eventually landed.
        """
        beds = [
            m.malignant_hyperthermia_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["malignant_hyperthermia_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.malignant_hyperthermia_events
            ),
            "events": [
                dict(e)
                for e in self.malignant_hyperthermia_events
            ],
            "malignant_hyperthermia_hooks": (
                self.malignant_hyperthermia_hooks.summary()
            ),
        }

    def tension_pneumothorax_summary(self):
        """Per-bed tension-pneumothorax state and ward totals.

        ``beds`` carries each bed's tension-pneumothorax
        state — whether the patient has a tension
        pneumothorax, when needle decompression and
        chest drainage end the window, and how far each
        vital has drifted from the tension —
        ``beds_affected`` counts the beds whose patient
        has a tension pneumothorax, ``beds_drifting``
        counts the ones whose vitals are currently off
        (including a patient still stabilising after
        the tension is relieved), and
        ``max_drift`` is the largest absolute drift on
        any bed per vital, so a client can see at a
        glance how far the ward's tension-pneumothorax
        patients have drifted and how far they still
        have to recover. ``event_count`` counts every
        tension-pneumothorax hook event this run —
        tension pneumothoraces starting and needle
        decompression and chest drainage relieving the
        tension — and ``events`` lists them, each with
        the tick, the tension-pneumothorax window, the
        beds it covers, and whether the ward's hooks
        were invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``tension_pneumothorax_hooks`` carries the hook
        totals: whether any hook is configured, how
        many hook deliveries were invoked, how many
        failed, how many retries were spent, and how
        many deliveries eventually landed.
        """
        beds = [
            m.tension_pneumothorax_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["tension_pneumothorax_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.tension_pneumothorax_events
            ),
            "events": [
                dict(e)
                for e in self.tension_pneumothorax_events
            ],
            "tension_pneumothorax_hooks": (
                self.tension_pneumothorax_hooks.summary()
            ),
        }

    def adrenal_crisis_summary(self):
        """Per-bed adrenal-crisis state and ward totals.

        ``beds`` carries each bed's adrenal-crisis
        state — whether the patient is in adrenal
        crisis, when stress-dose hydrocortisone and
        fluids end the window, and how far each
        vital has drifted from the crisis —
        ``beds_affected`` counts the beds whose patient
        is in adrenal crisis, ``beds_drifting``
        counts the ones whose vitals are currently off
        (including a patient still stabilising after
        the crisis is treated), and
        ``max_drift`` is the largest absolute drift on
        any bed per vital, so a client can see at a
        glance how far the ward's adrenal-crisis
        patients have drifted and how far they still
        have to recover. ``event_count`` counts every
        adrenal-crisis hook event this run —
        adrenal crises starting and stress-dose
        hydrocortisone and fluids treating the
        crisis — and ``events`` lists them, each with
        the tick, the adrenal-crisis window, the
        beds it covers, and whether the ward's hooks
        were invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``adrenal_crisis_hooks`` carries the hook
        totals: whether any hook is configured, how
        many hook deliveries were invoked, how many
        failed, how many retries were spent, and how
        many deliveries eventually landed.
        """
        beds = [
            m.adrenal_crisis_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["adrenal_crisis_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.adrenal_crisis_events
            ),
            "events": [
                dict(e)
                for e in self.adrenal_crisis_events
            ],
            "adrenal_crisis_hooks": (
                self.adrenal_crisis_hooks.summary()
            ),
        }

    def cardiogenic_shock_summary(self):
        """Per-bed cardiogenic-shock state and ward totals.

        ``beds`` carries each bed's cardiogenic-shock
        state — whether the patient is in cardiogenic
        shock, when inotrope support and reperfusion
        end the window, and how far each
        vital has drifted from the shock —
        ``beds_affected`` counts the beds whose patient
        is in cardiogenic shock, ``beds_drifting``
        counts the ones whose vitals are currently off
        (including a patient still stabilising after
        the shock is treated), and
        ``max_drift`` is the largest absolute drift on
        any bed per vital, so a client can see at a
        glance how far the ward's cardiogenic-shock
        patients have drifted and how far they still
        have to recover. ``event_count`` counts every
        cardiogenic-shock hook event this run —
        cardiogenic shocks starting and inotrope
        support and reperfusion stabilising the
        pump — and ``events`` lists them, each with
        the tick, the cardiogenic-shock window, the
        beds it covers, and whether the ward's hooks
        were invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``cardiogenic_shock_hooks`` carries the hook
        totals: whether any hook is configured, how
        many hook deliveries were invoked, how many
        failed, how many retries were spent, and how
        many deliveries eventually landed.
        """
        beds = [
            m.cardiogenic_shock_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds if b["cardiogenic_shock_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.cardiogenic_shock_events
            ),
            "events": [
                dict(e)
                for e in self.cardiogenic_shock_events
            ],
            "cardiogenic_shock_hooks": (
                self.cardiogenic_shock_hooks.summary()
            ),
        }

    def pericardial_tamponade_summary(self):
        """Per-bed pericardial-tamponade state and ward totals.

        ``beds`` carries each bed's
        pericardial-tamponade state — whether the
        patient is in pericardial tamponade, when
        pericardiocentesis ends the window, and how
        far each vital has drifted from the
        tamponade — ``beds_affected`` counts the beds
        whose patient is in pericardial tamponade,
        ``beds_drifting`` counts the ones whose vitals
        are currently off (including a patient still
        stabilising after the sac is drained), and
        ``max_drift`` is the largest absolute drift on
        any bed per vital, so a client can see at a
        glance how far the ward's
        pericardial-tamponade patients have drifted
        and how far they still have to recover.
        ``event_count`` counts every
        pericardial-tamponade hook event this run —
        pericardial tamponades starting and
        pericardiocentesis draining the sac — and
        ``events`` lists them, each with the tick, the
        pericardial-tamponade window, the beds it
        covers, and whether the ward's hooks were
        invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``pericardial_tamponade_hooks`` carries the
        hook totals: whether any hook is configured,
        how many hook deliveries were invoked, how
        many failed, how many retries were spent, and
        how many deliveries eventually landed.
        """
        beds = [
            m.pericardial_tamponade_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["pericardial_tamponade_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.pericardial_tamponade_events
            ),
            "events": [
                dict(e)
                for e in self.pericardial_tamponade_events
            ],
            "pericardial_tamponade_hooks": (
                self.pericardial_tamponade_hooks.summary()
            ),
        }

    def asthma_exacerbation_summary(self):
        """Per-bed asthma-exacerbation state and ward totals.

        ``beds`` carries each bed's
        asthma-exacerbation state — whether the
        patient is in a severe asthma exacerbation,
        when bronchodilators and steroids end the
        window, and how far each vital has drifted
        from the exacerbation — ``beds_affected``
        counts the beds whose patient is in an asthma
        exacerbation, ``beds_drifting`` counts the ones
        whose vitals are currently off (including a
        patient still stabilising after the airways
        open), and ``max_drift`` is the largest
        absolute drift on any bed per vital, so a
        client can see at a glance how far the ward's
        asthma-exacerbation patients have drifted and
        how far they still have to recover.
        ``event_count`` counts every
        asthma-exacerbation hook event this run —
        asthma exacerbations starting and
        bronchodilators and steroids opening the
        airways — and ``events`` lists them, each with
        the tick, the asthma-exacerbation window, the
        beds it covers, and whether the ward's hooks
        were invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``asthma_exacerbation_hooks`` carries the
        hook totals: whether any hook is configured,
        how many hook deliveries were invoked, how
        many failed, how many retries were spent, and
        how many deliveries eventually landed.
        """
        beds = [
            m.asthma_exacerbation_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["asthma_exacerbation_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.asthma_exacerbation_events
            ),
            "events": [
                dict(e)
                for e in self.asthma_exacerbation_events
            ],
            "asthma_exacerbation_hooks": (
                self.asthma_exacerbation_hooks.summary()
            ),
        }

    def serotonin_syndrome_summary(self):
        """Per-bed serotonin-syndrome state and ward totals.

        ``beds`` carries each bed's
        serotonin-syndrome state — whether the
        patient is in a severe serotonin syndrome,
        when benzodiazepines and cooling end the
        window, and how far each vital has drifted
        from the syndrome — ``beds_affected``
        counts the beds whose patient is in a serotonin
        syndrome, ``beds_drifting`` counts the ones
        whose vitals are currently off (including a
        patient still stabilising after the syndrome
        settles), and ``max_drift`` is the largest
        absolute drift on any bed per vital, so a
        client can see at a glance how far the ward's
        serotonin-syndrome patients have drifted and
        how far they still have to recover.
        ``event_count`` counts every
        serotonin-syndrome hook event this run —
        serotonin syndromes starting and
        benzodiazepines and cooling settling the
        syndrome — and ``events`` lists them, each with
        the tick, the serotonin-syndrome window, the
        beds it covers, and whether the ward's hooks
        were invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``serotonin_syndrome_hooks`` carries the
        hook totals: whether any hook is configured,
        how many hook deliveries were invoked, how
        many failed, how many retries were spent, and
        how many deliveries eventually landed.
        """
        beds = [
            m.serotonin_syndrome_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["serotonin_syndrome_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.serotonin_syndrome_events
            ),
            "events": [
                dict(e)
                for e in self.serotonin_syndrome_events
            ],
            "serotonin_syndrome_hooks": (
                self.serotonin_syndrome_hooks.summary()
            ),
        }

    def myocardial_infarction_summary(self):
        """Per-bed myocardial-infarction state and ward totals.

        ``beds`` carries each bed's
        myocardial-infarction state — whether the
        patient is having a myocardial infarction,
        when reperfusion therapy ends the
        window, and how far each vital has drifted
        from the infarction — ``beds_affected``
        counts the beds whose patient is having a myocardial
        infarction, ``beds_drifting`` counts the ones
        whose vitals are currently off (including a
        patient still stabilising after the infarction
        settles), and ``max_drift`` is the largest
        absolute drift on any bed per vital, so a
        client can see at a glance how far the ward's
        myocardial-infarction patients have drifted and
        how far they still have to recover.
        ``event_count`` counts every
        myocardial-infarction hook event this run —
        myocardial infarctions starting and
        reperfusion therapy settling the
        infarction — and ``events`` lists them, each
        with the tick, the myocardial-infarction
        window, the beds it covers, and whether the
        ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final
        delivery outcome (``hook_retries``,
        ``hook_final_status``);
        ``myocardial_infarction_hooks`` carries the
        hook totals: whether any hook is configured,
        how many hook deliveries were invoked, how
        many failed, how many retries were spent, and
        how many deliveries eventually landed.
        """
        beds = [
            m.myocardial_infarction_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["myocardial_infarction_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.myocardial_infarction_events
            ),
            "events": [
                dict(e)
                for e in self.myocardial_infarction_events
            ],
            "myocardial_infarction_hooks": (
                self.myocardial_infarction_hooks.summary()
            ),
        }

    def aortic_dissection_summary(self):
        """Per-bed aortic-dissection state and ward totals.

        ``beds`` carries each bed's aortic-dissection
        state — whether the patient is having an
        aortic dissection, when impulse control and
        repair end the window, and how far each vital
        has drifted from the dissection —
        ``beds_affected`` counts the beds whose
        patient is having an aortic dissection,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a patient
        still stabilising after the dissection
        settles), and ``max_drift`` is the largest
        absolute drift on any bed per vital, so a
        client can see at a glance how far the ward's
        aortic-dissection patients have drifted and
        how far they still have to recover.
        ``event_count`` counts every
        aortic-dissection hook event this run —
        aortic dissections starting and
        impulse control and repair settling the
        dissection — and ``events`` lists them, each
        with the tick, the aortic-dissection
        window, the beds it covers, and whether the
        ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final
        delivery outcome (``hook_retries``,
        ``hook_final_status``);
        ``aortic_dissection_hooks`` carries the
        hook totals: whether any hook is configured,
        how many hook deliveries were invoked, how
        many failed, how many retries were spent, and
        how many deliveries eventually landed.
        """
        beds = [
            m.aortic_dissection_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["aortic_dissection_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.aortic_dissection_events
            ),
            "events": [
                dict(e)
                for e in self.aortic_dissection_events
            ],
            "aortic_dissection_hooks": (
                self.aortic_dissection_hooks.summary()
            ),
        }

    def carbon_monoxide_poisoning_summary(self):
        """Per-bed carbon-monoxide-poisoning state and ward totals.

        ``beds`` carries each bed's
        carbon-monoxide-poisoning state — whether
        the patient is being poisoned, when removal
        and high-flow oxygen end the window, and how
        far each vital has drifted from the
        poisoning — ``beds_affected`` counts the
        beds whose patient is being poisoned,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a
        patient still stabilising after the
        poisoning settles), and ``max_drift`` is
        the largest absolute drift on any bed per
        vital, so a client can see at a glance how
        far the ward's poisoned patients have
        drifted and how far they still have to
        recover. ``event_count`` counts every
        carbon-monoxide-poisoning hook event this
        run — carbon monoxide poisoning starting
        and removal from the source and high-flow
        oxygen settling the poisoning — and
        ``events`` lists them, each with the tick,
        the carbon-monoxide-poisoning window, the
        beds it covers, and whether the ward's
        hooks were invoked for it
        (``hook_invoked``) and the retries and
        final delivery outcome (``hook_retries``,
        ``hook_final_status``);
        ``carbon_monoxide_poisoning_hooks`` carries
        the hook totals: whether any hook is
        configured, how many hook deliveries were
        invoked, how many failed, how many retries
        were spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.carbon_monoxide_poisoning_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["carbon_monoxide_poisoning_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.carbon_monoxide_poisoning_events
            ),
            "events": [
                dict(e)
                for e in self.carbon_monoxide_poisoning_events
            ],
            "carbon_monoxide_poisoning_hooks": (
                self.carbon_monoxide_poisoning_hooks.summary()
            ),
        }

    def bacterial_meningitis_summary(self):
        """Per-bed bacterial-meningitis state and ward totals.

        ``beds`` carries each bed's
        bacterial-meningitis state — whether the
        patient has meningitis, when antibiotics
        and supportive care end the window, and
        how far each vital has drifted from the
        meningitis — ``beds_affected`` counts the
        beds whose patient has meningitis,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a
        patient still stabilising after the
        meningitis settles), and ``max_drift`` is
        the largest absolute drift on any bed per
        vital, so a client can see at a glance
        how far the ward's meningitis patients
        have drifted and how far they still have
        to recover.
        """
        beds = [
            m.bacterial_meningitis_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["bacterial_meningitis_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.bacterial_meningitis_events
            ),
            "events": [
                dict(e)
                for e in self.bacterial_meningitis_events
            ],
            "bacterial_meningitis_hooks": (
                self.bacterial_meningitis_hooks.summary()
            ),
        }

    def acute_pancreatitis_summary(self):
        """Per-bed acute-pancreatitis state and ward totals.

        ``beds`` carries each bed's
        acute-pancreatitis state — whether the
        patient has pancreatitis, when fluids, analgesia
        and supportive care end the window, and
        how far each vital has drifted from the
        pancreatitis — ``beds_affected`` counts the
        beds whose patient has pancreatitis,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a
        patient still stabilising after the
        pancreatitis settles), and ``max_drift`` is
        the largest absolute drift on any bed per
        vital, so a client can see at a glance
        how far the ward's pancreatitis patients
        have drifted and how far they still have
        to recover. ``event_count`` counts every
        acute-pancreatitis hook event this run
        — acute pancreatitis starting and
        fluids, analgesia and supportive care
        settling the pancreatitis — and
        ``events`` lists them, each with the
        tick, the acute-pancreatitis window, the
        beds it covers, and whether the ward's
        hooks were invoked for it
        (``hook_invoked``) and the retries and
        final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``acute_pancreatitis_hooks`` carries the
        hook totals: whether any hook is
        configured, how many hook deliveries were
        invoked, how many failed, how many retries
        were spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.acute_pancreatitis_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["acute_pancreatitis_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.acute_pancreatitis_events
            ),
            "events": [
                dict(e)
                for e in self.acute_pancreatitis_events
            ],
            "acute_pancreatitis_hooks": (
                self.acute_pancreatitis_hooks.summary()
            ),
        }

    def acute_cholecystitis_summary(self):
        """Per-bed acute-cholecystitis state and ward totals.

        ``beds`` carries each bed's
        acute-cholecystitis state — whether the
        patient has cholecystitis, when antibiotics, fluids
        and supportive care end the window, and
        how far each vital has drifted from the
        cholecystitis — ``beds_affected`` counts the
        beds whose patient has cholecystitis,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a
        patient still stabilising after the
        cholecystitis settles), and ``max_drift`` is
        the largest absolute drift on any bed per
        vital, so a client can see at a glance
        how far the ward's cholecystitis patients
        have drifted and how far they still have
        to recover. ``event_count`` counts every
        acute-cholecystitis hook event this run
        — acute cholecystitis starting and
        antibiotics, fluids and supportive care
        settling the cholecystitis — and
        ``events`` lists them, each with the
        tick, the acute-cholecystitis window, the
        beds it covers, and whether the ward's
        hooks were invoked for it
        (``hook_invoked``) and the retries and
        final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``acute_cholecystitis_hooks`` carries the
        hook totals: whether any hook is
        configured, how many hook deliveries were
        invoked, how many failed, how many retries
        were spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.acute_cholecystitis_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["acute_cholecystitis_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.acute_cholecystitis_events
            ),
            "events": [
                dict(e)
                for e in self.acute_cholecystitis_events
            ],
            "acute_cholecystitis_hooks": (
                self.acute_cholecystitis_hooks.summary()
            ),
        }

    def acute_appendicitis_summary(self):
        """Per-bed acute-appendicitis state and ward totals.

        ``beds`` carries each bed's
        acute-appendicitis state — whether the
        patient has appendicitis, when antibiotics, fluids
        and surgical care end the window, and
        how far each vital has drifted from the
        appendicitis — ``beds_affected`` counts the
        beds whose patient has appendicitis,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a
        patient still stabilising after the
        appendicitis settles), and ``max_drift`` is
        the largest absolute drift on any bed per
        vital, so a client can see at a glance
        how far the ward's appendicitis patients
        have drifted and how far they still have
        to recover. ``event_count`` counts every
        acute-appendicitis hook event this run
        — acute appendicitis starting and
        antibiotics, fluids and surgical care
        settling the appendicitis — and
        ``events`` lists them, each with the
        tick, the acute-appendicitis window, the
        beds it covers, and whether the ward's
        hooks were invoked for it
        (``hook_invoked``) and the retries and
        final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``acute_appendicitis_hooks`` carries the
        hook totals: whether any hook is
        configured, how many hook deliveries were
        invoked, how many failed, how many retries
        were spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.acute_appendicitis_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["acute_appendicitis_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.acute_appendicitis_events
            ),
            "events": [
                dict(e)
                for e in self.acute_appendicitis_events
            ],
            "acute_appendicitis_hooks": (
                self.acute_appendicitis_hooks.summary()
            ),
        }

    def acute_diverticulitis_summary(self):
        """Per-bed acute-diverticulitis state and ward totals.

        ``beds`` carries each bed's
        acute-diverticulitis state — whether the
        patient has diverticulitis, when
        antibiotics, fluids and bowel rest end the
        window, and how far each vital has drifted
        from the diverticulitis — ``beds_affected``
        counts the beds whose patient has
        diverticulitis, ``beds_drifting`` counts the
        ones whose vitals are currently off
        (including a patient still stabilising after
        the diverticulitis settles), and
        ``max_drift`` is the largest absolute drift
        on any bed per vital, so a client can see at
        a glance how far the ward's diverticulitis
        patients have drifted and how far they still
        have to recover. ``event_count`` counts every
        acute-diverticulitis hook event this run
        — acute diverticulitis starting and
        antibiotics, fluids and bowel rest
        settling the diverticulitis — and
        ``events`` lists them, each with the
        tick, the acute-diverticulitis window, the
        beds it covers, and whether the ward's
        hooks were invoked for it
        (``hook_invoked``) and the retries and
        final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``acute_diverticulitis_hooks`` carries the
        hook totals: whether any hook is
        configured, how many hook deliveries were
        invoked, how many failed, how many retries
        were spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.acute_diverticulitis_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["acute_diverticulitis_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.acute_diverticulitis_events
            ),
            "events": [
                dict(e)
                for e in self.acute_diverticulitis_events
            ],
            "acute_diverticulitis_hooks": (
                self.acute_diverticulitis_hooks.summary()
            ),
        }

    def pyelonephritis_summary(self):
        """Per-bed pyelonephritis state and ward totals.

        ``beds`` carries each bed's pyelonephritis
        state — whether the patient has
        pyelonephritis, when antibiotics and fluids
        end the window, and how far each vital has
        drifted from the pyelonephritis —
        ``beds_affected`` counts the beds whose
        patient has pyelonephritis,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a
        patient still stabilising after the
        pyelonephritis settles), and ``max_drift``
        is the largest absolute drift on any bed
        per vital, so a client can see at a glance
        how far the ward's pyelonephritis patients
        have drifted and how far they still have
        to recover. ``event_count`` counts every
        pyelonephritis hook event this run —
        pyelonephritis starting and antibiotics
        and fluids settling the pyelonephritis —
        and ``events`` lists them, each with the
        tick, the pyelonephritis window, the beds
        it covers, and whether the ward's hooks
        were invoked for it (``hook_invoked``) and
        the retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``pyelonephritis_hooks`` carries the hook
        totals: whether any hook is configured,
        how many hook deliveries were invoked, how
        many failed, how many retries were spent,
        and how many deliveries eventually landed.
        """
        beds = [
            m.pyelonephritis_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["pyelonephritis_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(self.pyelonephritis_events),
            "events": [
                dict(e) for e in self.pyelonephritis_events
            ],
            "pyelonephritis_hooks": (
                self.pyelonephritis_hooks.summary()
            ),
        }

    def acute_pneumonia_summary(self):
        """Per-bed acute-pneumonia state and ward totals.

        ``beds`` carries each bed's acute-pneumonia
        state — whether the patient has acute
        pneumonia, when antibiotics and oxygen end
        the window, and how far each vital has
        drifted from the acute pneumonia —
        ``beds_affected`` counts the beds whose
        patient has acute pneumonia,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a
        patient still stabilising after the acute
        pneumonia settles), and ``max_drift`` is
        the largest absolute drift on any bed per
        vital, so a client can see at a glance how
        far the ward's acute-pneumonia patients
        have drifted and how far they still have
        to recover. ``event_count`` counts every
        acute-pneumonia hook event this run —
        acute pneumonia starting and antibiotics
        and oxygen settling the acute pneumonia —
        and ``events`` lists them, each with the
        tick, the acute-pneumonia window, the beds
        it covers, and whether the ward's hooks
        were invoked for it (``hook_invoked``) and
        the retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``acute_pneumonia_hooks`` carries the hook
        totals: whether any hook is configured,
        how many hook deliveries were invoked, how
        many failed, how many retries were spent,
        and how many deliveries eventually landed.
        """
        beds = [
            m.acute_pneumonia_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["acute_pneumonia_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(self.acute_pneumonia_events),
            "events": [
                dict(e) for e in self.acute_pneumonia_events
            ],
            "acute_pneumonia_hooks": (
                self.acute_pneumonia_hooks.summary()
            ),
        }

    def copd_exacerbation_summary(self):
        """Per-bed COPD-exacerbation state and ward totals.

        ``beds`` carries each bed's
        COPD-exacerbation state — whether the
        patient is having a COPD exacerbation,
        when bronchodilators, steroids, and
        controlled oxygen end the window, and how
        far each vital has drifted from the COPD
        exacerbation — ``beds_affected`` counts
        the beds whose patient is having a COPD
        exacerbation, ``beds_drifting`` counts
        the ones whose vitals are currently off
        (including a patient still stabilising
        after the COPD exacerbation settles), and
        ``max_drift`` is the largest absolute
        drift on any bed per vital, so a client
        can see at a glance how far the ward's
        COPD-exacerbation patients have drifted
        and how far they still have to recover.
        ``event_count`` counts every
        COPD-exacerbation hook event this run — a
        COPD exacerbation starting and
        bronchodilators, steroids, and controlled
        oxygen settling the COPD exacerbation — and
        ``events`` lists them, each with the tick,
        the COPD-exacerbation window, the beds it
        covers, and whether the ward's hooks were
        invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``copd_exacerbation_hooks`` carries the hook
        totals: whether any hook is configured, how
        many hook deliveries were invoked, how many
        failed, how many retries were spent, and how
        many deliveries eventually landed.
        """
        beds = [
            m.copd_exacerbation_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["copd_exacerbation_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(self.copd_exacerbation_events),
            "events": [
                dict(e) for e in self.copd_exacerbation_events
            ],
            "copd_exacerbation_hooks": (
                self.copd_exacerbation_hooks.summary()
            ),
        }

    def acute_heart_failure_summary(self):
        """Per-bed acute-heart-failure state and ward totals.

        ``beds`` carries each bed's
        acute-heart-failure state — whether the
        patient is in acute heart failure,
        when diuretics, vasodilators, and oxygen end the window, and how
        far each vital has drifted from the acute heart failure — ``beds_affected`` counts
        the beds whose patient is in acute heart failure, ``beds_drifting`` counts
        the ones whose vitals are currently off
        (including a patient still stabilising
        after the acute heart failure settles), and
        ``max_drift`` is the largest absolute
        drift on any bed per vital, so a client
        can see at a glance how far the ward's
        acute-heart-failure patients have drifted
        and how far they still have to recover.
        ``event_count`` counts every
        acute-heart-failure hook event this run — acute
        heart failure starting and diuretics,
        vasodilators, and oxygen settling the acute
        heart failure — and ``events`` lists them, each
        with the tick, the acute-heart-failure window,
        the beds it covers, and whether the ward's
        hooks were invoked for it (``hook_invoked``)
        and the retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``acute_heart_failure_hooks`` carries the hook
        totals: whether any hook is configured, how
        many hook deliveries were invoked, how many
        failed, how many retries were spent, and how
        many deliveries eventually landed.
        """
        beds = [
            m.acute_heart_failure_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["acute_heart_failure_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(self.acute_heart_failure_events),
            "events": [
                dict(e) for e in self.acute_heart_failure_events
            ],
            "acute_heart_failure_hooks": (
                self.acute_heart_failure_hooks.summary()
            ),
        }

    def alcohol_withdrawal_summary(self):
        """Per-bed alcohol-withdrawal state and ward totals.

        ``beds`` carries each bed's
        alcohol-withdrawal state — whether the
        patient is in alcohol withdrawal,
        when benzodiazepines and supportive care end the window, and how
        far each vital has drifted from the alcohol withdrawal — ``beds_affected`` counts
        the beds whose patient is in alcohol withdrawal, ``beds_drifting`` counts
        the ones whose vitals are currently off
        (including a patient still stabilising
        after the alcohol withdrawal settles), and
        ``max_drift`` is the largest absolute
        drift on any bed per vital, so a client
        can see at a glance how far the ward's
        alcohol-withdrawal patients have drifted
        and how far they still have to recover.
        ``event_count`` counts every
        alcohol-withdrawal hook event this run — alcohol
        withdrawal starting and benzodiazepines and
        supportive care settling the alcohol
        withdrawal — and ``events`` lists them, each
        with the tick, the alcohol-withdrawal window,
        the beds it covers, and whether the ward's
        hooks were invoked for it (``hook_invoked``)
        and the retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``alcohol_withdrawal_hooks`` carries the hook
        totals: whether any hook is configured, how
        many hook deliveries were invoked, how many
        failed, how many retries were spent, and how
        many deliveries eventually landed.
        """
        beds = [
            m.alcohol_withdrawal_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["alcohol_withdrawal_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(self.alcohol_withdrawal_events),
            "events": [
                dict(e) for e in self.alcohol_withdrawal_events
            ],
            "alcohol_withdrawal_hooks": (
                self.alcohol_withdrawal_hooks.summary()
            ),
        }

    def bowel_obstruction_summary(self):
        """Per-bed bowel-obstruction state and ward totals.

        ``beds`` carries each bed's
        bowel-obstruction state — whether the
        patient has a bowel obstruction,
        when nasogastric decompression, IV fluids, and surgery end the window, and how
        far each vital has drifted from the bowel obstruction — ``beds_affected`` counts
        the beds whose patient has a bowel obstruction, ``beds_drifting`` counts
        the ones whose vitals are currently off
        (including a patient still stabilising
        after the bowel obstruction settles), and
        ``max_drift`` is the largest absolute
        drift on any bed per vital, so a client
        can see at a glance how far the ward's
        bowel-obstruction patients have drifted
        and how far they still have to recover.
        ``event_count`` counts every
        bowel-obstruction hook event this run — a
        bowel obstruction starting and nasogastric
        decompression, IV fluids, and surgery
        settling the bowel obstruction — and
        ``events`` lists them, each with the tick,
        the bowel-obstruction window, the beds it
        covers, and whether the ward's hooks were
        invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``bowel_obstruction_hooks`` carries the hook
        totals: whether any hook is configured, how
        many hook deliveries were invoked, how many
        failed, how many retries were spent, and how
        many deliveries eventually landed.
        """
        beds = [
            m.bowel_obstruction_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["bowel_obstruction_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(self.bowel_obstruction_events),
            "events": [
                dict(e) for e in self.bowel_obstruction_events
            ],
            "bowel_obstruction_hooks": (
                self.bowel_obstruction_hooks.summary()
            ),
        }

    def acute_kidney_injury_summary(self):
        """Per-bed acute-kidney-injury state and ward totals.

        ``beds`` carries each bed's
        acute-kidney-injury state — whether the
        patient has acute kidney injury, when
        fluids, stopping nephrotoxic drugs, and
        treating the cause end the window, and how
        far each vital has drifted from the acute
        kidney injury — ``beds_affected`` counts the
        beds whose patient has acute kidney injury,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a
        patient still stabilising after the injury
        settles), and ``max_drift`` is the largest
        absolute drift on any bed per vital, so a
        client can see at a glance how far the
        ward's acute-kidney-injury patients have
        drifted and how far they still have to
        recover. ``event_count`` counts every
        acute-kidney-injury hook event this run —
        acute kidney injury starting and fluids,
        stopping nephrotoxic drugs, and treating
        the cause settling the acute kidney
        injury — and ``events`` lists them, each
        with the tick, the acute-kidney-injury
        window, the beds it covers, and whether
        the ward's hooks were invoked for it
        (``hook_invoked``) and the retries and
        final delivery outcome (``hook_retries``,
        ``hook_final_status``);
        ``acute_kidney_injury_hooks`` carries the
        hook totals: whether any hook is
        configured, how many hook deliveries were
        invoked, how many failed, how many retries
        were spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.acute_kidney_injury_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["acute_kidney_injury_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.acute_kidney_injury_events
            ),
            "events": [
                dict(e)
                for e in self.acute_kidney_injury_events
            ],
            "acute_kidney_injury_hooks": (
                self.acute_kidney_injury_hooks.summary()
            ),
        }

    def acute_liver_failure_summary(self):
        """Per-bed acute_liver_failure state and ward totals.

        ``beds`` carries each bed's
        acute_liver_failure state — whether the
        patient has acute_liver_failure, when
        liver support, correcting
        electrolytes, and treating the cause end the window, and how
        far each vital has drifted from the
        acute_liver_failure — ``beds_affected`` counts the
        beds whose patient has acute_liver_failure,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a
        patient still stabilising after the acute_liver_failure
        settles), and ``max_drift`` is the largest
        absolute drift on any bed per vital, so a
        client can see at a glance how far the
        ward's acute_liver_failure patients have
        drifted and how far they still have to
        recover. ``event_count`` counts every
        acute-liver-failure hook event this run —
        acute liver failure starting and liver
        support, correcting electrolytes, and
        treating the cause settling the acute
        liver failure — and ``events`` lists
        them, each with the tick, the
        acute-liver-failure window, the beds it
        covers, and whether the ward's hooks were
        invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``acute_liver_failure_hooks`` carries the
        hook totals: whether any hook is
        configured, how many hook deliveries were
        invoked, how many failed, how many
        retries were spent, and how many
        deliveries eventually landed.
        """
        beds = [
            m.acute_liver_failure_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["acute_liver_failure_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.acute_liver_failure_events
            ),
            "events": [
                dict(e)
                for e in self.acute_liver_failure_events
            ],
            "acute_liver_failure_hooks": (
                self.acute_liver_failure_hooks.summary()
            ),
        }

    def necrotizing_fasciitis_summary(self):
        """Per-bed necrotizing_fasciitis state and ward totals.

        ``beds`` carries each bed's
        necrotizing_fasciitis state — whether the
        patient has necrotizing_fasciitis, when
        urgent surgical debridement,
        broad-spectrum antibiotics, and fluids end the window, and how
        far each vital has drifted from the
        necrotizing_fasciitis — ``beds_affected`` counts the
        beds whose patient has necrotizing_fasciitis,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a
        patient still stabilising after the necrotizing_fasciitis
        settles), and ``max_drift`` is the largest
        absolute drift on any bed per vital, so a
        client can see at a glance how far the
        ward's necrotizing_fasciitis patients have
        drifted and how far they still have to
        recover. ``event_count`` counts every
        necrotizing-fasciitis hook event this run —
        necrotizing fasciitis starting and urgent
        surgical debridement, broad-spectrum
        antibiotics, and fluids settling the
        necrotizing fasciitis — and ``events`` lists
        them, each with the tick, the
        necrotizing-fasciitis window, the beds it
        covers, and whether the ward's hooks were
        invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``necrotizing_fasciitis_hooks`` carries the
        hook totals: whether any hook is
        configured, how many hook deliveries were
        invoked, how many failed, how many
        retries were spent, and how many
        deliveries eventually landed.
        """
        beds = [
            m.necrotizing_fasciitis_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["necrotizing_fasciitis_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.necrotizing_fasciitis_events
            ),
            "events": [
                dict(e)
                for e in self.necrotizing_fasciitis_events
            ],
            "necrotizing_fasciitis_hooks": (
                self.necrotizing_fasciitis_hooks.summary()
            ),
        }

    def toxic_shock_syndrome_summary(self):
        """Per-bed toxic_shock_syndrome state and ward totals.

        ``beds`` carries each bed's
        toxic_shock_syndrome state — whether the
        patient has toxic_shock_syndrome, when
        source control and clindamycin,
        antibiotics, fluids, and vasopressors end the window, and how
        far each vital has drifted from the
        toxic_shock_syndrome — ``beds_affected`` counts the
        beds whose patient has toxic_shock_syndrome,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a
        patient still stabilising after the toxic_shock_syndrome
        settles), and ``max_drift`` is the largest
        absolute drift on any bed per vital, so a
        client can see at a glance how far the
        ward's toxic_shock_syndrome patients have
        drifted and how far they still have to
        recover. ``event_count`` counts every
        toxic-shock-syndrome hook event this run —
        toxic shock syndrome starting and source
        control and clindamycin, antibiotics,
        fluids, and vasopressors settling the
        toxic shock syndrome — and ``events`` lists
        them, each with the tick, the
        toxic-shock-syndrome window, the beds it
        covers, and whether the ward's hooks were
        invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``toxic_shock_syndrome_hooks`` carries the
        hook totals: whether any hook is
        configured, how many hook deliveries were
        invoked, how many failed, how many
        retries were spent, and how many
        deliveries eventually landed.
        """
        beds = [
            m.toxic_shock_syndrome_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["toxic_shock_syndrome_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.toxic_shock_syndrome_events
            ),
            "events": [
                dict(e)
                for e in self.toxic_shock_syndrome_events
            ],
            "toxic_shock_syndrome_hooks": (
                self.toxic_shock_syndrome_hooks.summary()
            ),
        }

    def myxedema_coma_summary(self):
        """Per-bed myxedema_coma state and ward totals.

        ``beds`` carries each bed's
        myxedema_coma state — whether the
        patient has myxedema_coma, when
        levothyroxine, hydrocortisone, passive
        rewarming, and ventilatory support end
        the window, and how far each vital has
        drifted from the myxedema_coma —
        ``beds_affected`` counts the beds whose
        patient has myxedema_coma,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a
        patient still stabilising after the
        myxedema_coma settles), and ``max_drift``
        is the largest absolute drift on any bed
        per vital, so a client can see at a
        glance how far the ward's myxedema_coma
        patients have drifted and how far they
        still have to recover. ``event_count``
        counts every myxedema-coma hook event
        this run — myxedema coma starting and
        levothyroxine, hydrocortisone, passive
        rewarming, and ventilatory support
        settling the myxedema coma — and
        ``events`` lists them, each with the
        tick, the myxedema-coma window, the beds
        it covers, and whether the ward's hooks
        were invoked for it (``hook_invoked``)
        and the retries and final delivery
        outcome (``hook_retries``,
        ``hook_final_status``);
        ``myxedema_coma_hooks`` carries the hook
        totals: whether any hook is configured,
        how many hook deliveries were invoked,
        how many failed, how many retries were
        spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.myxedema_coma_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["myxedema_coma_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.myxedema_coma_events
            ),
            "events": [
                dict(e)
                for e in self.myxedema_coma_events
            ],
            "myxedema_coma_hooks": (
                self.myxedema_coma_hooks.summary()
            ),
        }

    def acute_respiratory_distress_syndrome_summary(self):
        """Per-bed acute_respiratory_distress_syndrome state and ward totals.

        ``beds`` carries each bed's
        acute_respiratory_distress_syndrome state —
        whether the patient has
        acute_respiratory_distress_syndrome, when
        lung-protective ventilation, PEEP, prone
        positioning, and treating the underlying
        cause end the window, and how far each
        vital has drifted from the
        acute_respiratory_distress_syndrome —
        ``beds_affected`` counts the beds whose
        patient has acute_respiratory_distress_syndrome,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a
        patient still stabilising after the
        acute_respiratory_distress_syndrome settles),
        and ``max_drift`` is the largest
        absolute drift on any bed per vital, so
        a client can see at a glance how far
        the ward's acute_respiratory_distress_syndrome
        patients have drifted and how far they
        still have to recover. ``event_count``
        counts every
        acute-respiratory-distress-syndrome hook
        event this run — acute respiratory
        distress syndrome starting and
        lung-protective ventilation, PEEP, prone
        positioning, and treating the underlying
        cause settling the acute respiratory
        distress syndrome — and ``events`` lists
        them, each with the tick, the
        acute-respiratory-distress-syndrome
        window, the beds it covers, and whether
        the ward's hooks were invoked for it
        (``hook_invoked``) and the retries and
        final delivery outcome
        (``hook_retries``,
        ``hook_final_status``);
        ``acute_respiratory_distress_syndrome_hooks``
        carries the hook totals: whether any
        hook is configured, how many hook
        deliveries were invoked, how many
        failed, how many retries were spent,
        and how many deliveries eventually
        landed.
        """
        beds = [
            m.acute_respiratory_distress_syndrome_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["acute_respiratory_distress_syndrome_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.acute_respiratory_distress_syndrome_events
            ),
            "events": [
                dict(e)
                for e in self.acute_respiratory_distress_syndrome_events
            ],
            "acute_respiratory_distress_syndrome_hooks": (
                self.acute_respiratory_distress_syndrome_hooks.summary()
            ),
        }

    def hypertensive_emergency_summary(self):
        """Per-bed hypertensive_emergency state and ward totals.

        ``beds`` carries each bed's
        hypertensive_emergency state —
        whether the patient has
        hypertensive_emergency, when
        controlled IV antihypertensive infusion,
        arterial-line monitoring, and treating the underlying
        cause end the window, and how far each
        vital has drifted from the
        hypertensive_emergency —
        ``beds_affected`` counts the beds whose
        patient has hypertensive_emergency,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a
        patient still stabilising after the
        hypertensive_emergency settles),
        and ``max_drift`` is the largest
        absolute drift on any bed per vital, so
        a client can see at a glance how far
        the ward's hypertensive_emergency
        patients have drifted and how far they
        still have to recover. ``event_count``
        counts every hypertensive-emergency
        hook event this run — hypertensive
        emergency starting and a controlled IV
        antihypertensive infusion, arterial-line
        monitoring, and treating the underlying
        cause settling the hypertensive
        emergency — and ``events`` lists them,
        each with the tick, the
        hypertensive-emergency window, the beds
        it covers, and whether the ward's hooks
        were invoked for it (``hook_invoked``)
        and the retries and final delivery
        outcome (``hook_retries``,
        ``hook_final_status``);
        ``hypertensive_emergency_hooks``
        carries the hook totals: whether any
        hook is configured, how many hook
        deliveries were invoked, how many
        failed, how many retries were spent,
        and how many deliveries eventually
        landed.
        """
        beds = [
            m.hypertensive_emergency_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["hypertensive_emergency_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.hypertensive_emergency_events
            ),
            "events": [
                dict(e)
                for e in self.hypertensive_emergency_events
            ],
            "hypertensive_emergency_hooks": (
                self.hypertensive_emergency_hooks.summary()
            ),
        }

    def neuroleptic_malignant_syndrome_summary(self):
        """Per-bed neuroleptic_malignant_syndrome state and ward totals.

        ``beds`` carries each bed's
        neuroleptic_malignant_syndrome state
        — whether the patient has
        neuroleptic_malignant_syndrome, when
        stopping the dopamine antagonist,
        benzodiazepines, active cooling, and
        supportive care end the window, and
        how far each vital has drifted from
        the neuroleptic_malignant_syndrome —
        ``beds_affected`` counts the beds
        whose patient has
        neuroleptic_malignant_syndrome,
        ``beds_drifting`` counts the ones
        whose vitals are currently off
        (including a patient still
        stabilising after the
        neuroleptic_malignant_syndrome
        settles), and ``max_drift`` is the
        largest absolute drift on any bed per
        vital, so a client can see at a
        glance how far the ward's
        neuroleptic_malignant_syndrome
        patients have drifted and how far
        they still have to recover.
        ``event_count`` counts every
        neuroleptic-malignant-syndrome hook
        event this run — neuroleptic malignant
        syndrome starting and stopping the
        dopamine antagonist, benzodiazepines,
        active cooling, and supportive care
        settling the neuroleptic malignant
        syndrome — and ``events`` lists them,
        each with the tick, the
        neuroleptic-malignant-syndrome window,
        the beds it covers, and whether the
        ward's hooks were invoked for it
        (``hook_invoked``) and the retries and
        final delivery outcome
        (``hook_retries``,
        ``hook_final_status``);
        ``neuroleptic_malignant_syndrome_hooks``
        carries the hook totals: whether any
        hook is configured, how many hook
        deliveries were invoked, how many
        failed, how many retries were spent,
        and how many deliveries eventually
        landed.
        """
        beds = [
            m.neuroleptic_malignant_syndrome_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["neuroleptic_malignant_syndrome_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.neuroleptic_malignant_syndrome_events
            ),
            "events": [
                dict(e)
                for e in self.neuroleptic_malignant_syndrome_events
            ],
            "neuroleptic_malignant_syndrome_hooks": (
                self.neuroleptic_malignant_syndrome_hooks.summary()
            ),
        }

    def acute_mesenteric_ischemia_summary(self):
        """Per-bed acute_mesenteric_ischemia state and ward totals.

        ``beds`` carries each bed's
        acute_mesenteric_ischemia state
        — whether the patient has
        acute_mesenteric_ischemia, when
        anticoagulation, IV fluids,
        broad-spectrum antibiotics, and
        urgent revascularisation end the
        window, and how far each vital has
        drifted from the
        acute_mesenteric_ischemia —
        ``beds_affected`` counts the beds
        whose patient has
        acute_mesenteric_ischemia,
        ``beds_drifting`` counts the ones
        whose vitals are currently off
        (including a patient still
        stabilising after the
        acute_mesenteric_ischemia
        settles), and ``max_drift`` is the
        largest absolute drift on any bed
        per vital, so a client can see at a
        glance how far the ward's
        acute_mesenteric_ischemia
        patients have drifted and how far
        they still have to recover.
        ``event_count`` counts every
        acute-mesenteric-ischemia hook event
        this run — acute mesenteric ischemia
        starting and anticoagulation, IV
        fluids, broad-spectrum antibiotics,
        and urgent revascularisation
        restoring perfusion and settling the
        acute mesenteric ischemia — and
        ``events`` lists them, each with the
        tick, the acute-mesenteric-ischemia
        window, the beds it covers, and
        whether the ward's hooks were invoked
        for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``,
        ``hook_final_status``);
        ``acute_mesenteric_ischemia_hooks``
        carries the hook totals: whether any
        hook is configured, how many hook
        deliveries were invoked, how many
        failed, how many retries were spent,
        and how many deliveries eventually
        landed.
        """
        beds = [
            m.acute_mesenteric_ischemia_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["acute_mesenteric_ischemia_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.acute_mesenteric_ischemia_events
            ),
            "events": [
                dict(e)
                for e in self.acute_mesenteric_ischemia_events
            ],
            "acute_mesenteric_ischemia_hooks": (
                self.acute_mesenteric_ischemia_hooks.summary()
            ),
        }

    def acute_cholangitis_summary(self):
        """Per-bed acute_cholangitis state and ward totals.

        ``beds`` carries each bed's
        acute_cholangitis state
        — whether the patient has
        acute_cholangitis, when
        IV fluids,
        broad-spectrum antibiotics, and
        urgent biliary drainage end the
        window, and how far each vital has
        drifted from the
        acute_cholangitis —
        ``beds_affected`` counts the beds
        whose patient has
        acute_cholangitis,
        ``beds_drifting`` counts the ones
        whose vitals are currently off
        (including a patient still
        stabilising after the
        acute_cholangitis
        settles), and ``max_drift`` is the
        largest absolute drift on any bed
        per vital, so a client can see at a
        glance how far the ward's
        acute_cholangitis
        patients have drifted and how far
        they still have to recover.
        ``event_count`` counts every
        acute-cholangitis hook event
        this run — acute cholangitis
        starting and IV fluids, broad-spectrum
        antibiotics, and urgent biliary
        drainage relieving the obstruction
        and settling the
        acute cholangitis — and
        ``events`` lists them, each with the
        tick, the acute-cholangitis
        window, the beds it covers, and
        whether the ward's hooks were invoked
        for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``,
        ``hook_final_status``);
        ``acute_cholangitis_hooks``
        carries the hook totals: whether any
        hook is configured, how many hook
        deliveries were invoked, how many
        failed, how many retries were spent,
        and how many deliveries eventually
        landed.
        """
        beds = [
            m.acute_cholangitis_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["acute_cholangitis_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.acute_cholangitis_events
            ),
            "events": [
                dict(e)
                for e in self.acute_cholangitis_events
            ],
            "acute_cholangitis_hooks": (
                self.acute_cholangitis_hooks.summary()
            ),
        }

    def hemolytic_transfusion_reaction_summary(self):
        """Per-bed hemolytic_transfusion_reaction state and ward totals.

        ``beds`` carries each bed's
        hemolytic_transfusion_reaction state
        — whether the patient has
        hemolytic_transfusion_reaction, when
        stopping the transfusion,
        IV fluids, and
        supportive care end the
        window, and how far each vital has
        drifted from the
        hemolytic_transfusion_reaction —
        ``beds_affected`` counts the beds
        whose patient has
        hemolytic_transfusion_reaction,
        ``beds_drifting`` counts the ones
        whose vitals are currently off
        (including a patient still
        stabilising after the
        hemolytic_transfusion_reaction
        settles), and ``max_drift`` is the
        largest absolute drift on any bed
        per vital, so a client can see at a
        glance how far the ward's
        hemolytic_transfusion_reaction
        patients have drifted and how far
        they still have to recover.
        ``event_count`` counts every
        hemolytic-transfusion-reaction hook event
        this run — a hemolytic transfusion
        reaction starting and stopping the
        transfusion, IV fluids, and supportive
        care halting the hemolysis and settling
        the hemolytic transfusion reaction — and
        ``events`` lists them, each with the
        tick, the hemolytic-transfusion-reaction
        window, the beds it covers, and
        whether the ward's hooks were invoked
        for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``,
        ``hook_final_status``);
        ``hemolytic_transfusion_reaction_hooks``
        carries the hook totals: whether any
        hook is configured, how many hook
        deliveries were invoked, how many
        failed, how many retries were spent,
        and how many deliveries eventually
        landed.
        """
        beds = [
            m.hemolytic_transfusion_reaction_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["hemolytic_transfusion_reaction_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.hemolytic_transfusion_reaction_events
            ),
            "events": [
                dict(e)
                for e in self.hemolytic_transfusion_reaction_events
            ],
            "hemolytic_transfusion_reaction_hooks": (
                self.hemolytic_transfusion_reaction_hooks.summary()
            ),
        }

    def rhabdomyolysis_summary(self):
        """Per-bed rhabdomyolysis state and ward totals.

        ``beds`` carries each bed's
        rhabdomyolysis state — whether the
        patient has rhabdomyolysis, when
        aggressive IV fluids, correcting
        electrolytes, and treating the cause end the window, and how
        far each vital has drifted from the
        rhabdomyolysis — ``beds_affected`` counts the
        beds whose patient has rhabdomyolysis,
        ``beds_drifting`` counts the ones whose
        vitals are currently off (including a
        patient still stabilising after the rhabdomyolysis
        settles), and ``max_drift`` is the largest
        absolute drift on any bed per vital, so a
        client can see at a glance how far the
        ward's rhabdomyolysis patients have
        drifted and how far they still have to
        recover. ``event_count`` counts every
        rhabdomyolysis hook event this run —
        rhabdomyolysis starting and aggressive IV
        fluids, correcting electrolytes, and
        treating the cause settling the
        rhabdomyolysis — and ``events`` lists
        them, each with the tick, the
        rhabdomyolysis window, the beds it
        covers, and whether the ward's hooks were
        invoked for it (``hook_invoked``) and the
        retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``rhabdomyolysis_hooks`` carries the hook
        totals: whether any hook is configured,
        how many hook deliveries were invoked, how
        many failed, how many retries were spent,
        and how many deliveries eventually landed.
        """
        beds = [
            m.rhabdomyolysis_detail(self.elapsed)
            for m in self.monitors
        ]
        max_drift = {}
        for b in beds:
            for vital, drift in b["drift"].items():
                if abs(drift) > abs(max_drift.get(vital, 0.0)):
                    max_drift[vital] = drift
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_affected": sum(
                1 for b in beds
                if b["rhabdomyolysis_active"]
            ),
            "beds_drifting": sum(
                1 for b in beds if b["drifting"]
            ),
            "max_drift": max_drift,
            "event_count": len(
                self.rhabdomyolysis_events
            ),
            "events": [
                dict(e)
                for e in self.rhabdomyolysis_events
            ],
            "rhabdomyolysis_hooks": (
                self.rhabdomyolysis_hooks.summary()
            ),
        }

    def lab_delay_summary(self):
        """Per-bed lab-delay state and ward totals.

        ``beds`` carries each bed's lab state — every ordered
        result, when it was due, when it is now expected to land,
        when it landed, how much it has been delayed, and when
        its overdue alarm raised and cleared — ``beds_pending``
        counts the beds still waiting on a result, ``beds_overdue``
        counts the beds with a result past due, ``labs_pending`` /
        ``labs_overdue`` / ``labs_landed`` count the results in
        each state across the ward, ``labs_delayed`` counts the
        results a delay event has pushed out, ``total_delayed_s``
        is the seconds of delay applied, and ``overdue_raised``
        counts the overdue alarms raised this run, so a client
        can see at a glance how long the ward has been waiting
        on the lab and how late the results are.
        ``event_count`` counts every lab-delay hook event this
        run — lab delays starting and ending — and ``events``
        lists them, each with the tick, the delay window, and
        whether the ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final delivery
        outcome (``hook_retries``, ``hook_final_status``);
        ``lab_delay_hooks`` carries the hook totals: whether
        any hook is configured, how many hook deliveries were
        invoked, how many failed, how many retries were spent,
        and how many deliveries eventually landed.
        ``lab_overdue_event_count`` counts every lab-overdue
        hook event this run — results going overdue and landing
        after being overdue — and ``lab_overdue_events`` lists
        them, each with the tick, the bed, and the result, and
        whether the ward's hooks were invoked for it
        (``hook_invoked``) and the retries and final delivery
        outcome (``hook_retries``, ``hook_final_status``);
        ``lab_overdue_hooks`` carries the hook totals for the
        overdue hooks, on the same terms.
        """
        beds = [m.lab_delay_detail(self.elapsed) for m in self.monitors]
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_pending": sum(
                1 for b in beds if b["pending"]
            ),
            "beds_overdue": sum(
                1 for b in beds if b["overdue"]
            ),
            "labs_pending": sum(
                len(b["pending"]) for b in beds
            ),
            "labs_overdue": sum(
                len(b["overdue"]) for b in beds
            ),
            "labs_landed": sum(b["landed"] for b in beds),
            "labs_delayed": sum(b["delayed"] for b in beds),
            "total_delayed_s": round(
                sum(b["total_delayed_s"] for b in beds), 3
            ),
            "overdue_raised": sum(
                b["overdue_raised"] for b in beds
            ),
            "event_count": len(self.lab_delay_events),
            "events": [dict(e) for e in self.lab_delay_events],
            "lab_delay_hooks": (
                self.lab_delay_hooks.summary()
            ),
            "lab_overdue_event_count": len(self.lab_overdue_events),
            "lab_overdue_events": [
                dict(e) for e in self.lab_overdue_events
            ],
            "lab_overdue_hooks": (
                self.lab_overdue_hooks.summary()
            ),
        }

    def bed_blocker_summary(self):
        """Per-bed bed-blocker state and ward totals.

        ``beds`` carries each bed's block state — whether it is
        blocked, why, and when the block ends — and whether a
        discharge attempted during the block is still waiting
        for it to clear; ``beds_blocked`` counts the beds
        currently blocked, ``discharges_pending`` counts the
        discharges still held by a block, and ``discharges_held``
        counts every discharge the run has held this way, so a
        client can see both the beds out of use now and how
        often a block has held a patient back.
        ``event_count`` counts every bed-blocker hook event this
        run — block starts and block ends — and ``events`` lists
        them, each with the tick, the block window, and whether
        the ward's hooks were invoked for it (``hook_invoked``)
        and the retries and final delivery outcome
        (``hook_retries``, ``hook_final_status``);
        ``bed_blocker_hooks`` carries the hook totals: whether
        any hook is configured, how many hook deliveries were
        invoked, how many failed, how many retries were spent,
        and how many deliveries eventually landed.
        """
        beds = [m.bed_blocker_detail(self.elapsed) for m in self.monitors]
        return {
            "t": self.elapsed,
            "beds": beds,
            "beds_blocked": sum(1 for b in beds if b["blocked"]),
            "discharges_pending": sum(
                1 for b in beds if b["discharge_pending"]
            ),
            "discharges_held": self.bed_blocker_held,
            "event_count": len(self.bed_blocker_events),
            "events": [dict(e) for e in self.bed_blocker_events],
            "bed_blocker_hooks": (
                self.bed_blocker_hooks.summary()
            ),
        }

    def alarm_summary(self, window_s=60.0):
        """Per-bed alarm history and rate metrics for the whole ward."""
        beds = [m.alarm_summary(self.elapsed, window_s) for m in self.monitors]
        return {
            "t": self.elapsed,
            "beds": beds,
            "total_raised": sum(b["total_raised"] for b in beds),
            "rate_per_min": round(sum(b["rate_per_min"] for b in beds), 3),
        }

    def cleaning_active_count(self, now):
        """Beds being cleaned at elapsed time ``now``."""
        return sum(1 for m in self.monitors if m.state(now) == "cleaning")

    def _release_blocked_discharges(self):
        """Discharge the patients whose discharge a bed blocker
        was holding, now that their block has cleared.

        A discharge attempted while its bed was blocked is held
        until the block ends (see :meth:`discharge`); this runs
        every tick after the chaos engine, so the patient leaves
        on the very tick the bed becomes usable again, through
        the normal discharge path — including a full cleaning
        roster, which queues the discharge like any other. A
        delayed discharge-planning order is completed when the
        discharge actually starts cleaning, not when it queues
        behind the roster — the queued case is completed by
        :meth:`_start_queued_cleanings` when its slot frees up.
        """
        for m in self.monitors:
            if not m.blocked_discharge_pending:
                continue
            if not m.admitted or m.is_blocked(self.elapsed):
                continue
            self.discharge(m.bed_id)
            if not m.awaiting_cleaning:
                self.discharge_planner.complete(m.bed_id, self.elapsed)

    def discharge(self, bed_id):
        """Discharge the patient in ``bed_id``.

        The bed goes into cleaning for ``cleaning_s`` seconds and
        cannot take a new admission until turnover finishes. When
        ``cleaning_capacity`` is set and every cleaning slot is busy,
        the discharge is queued instead: the patient stays in the bed,
        still monitored, until a slot frees up (see
        :meth:`_start_queued_cleanings`). When the bed is blocked by
        a bed-blocker event, the discharge is held instead: the
        patient stays in the bed, still monitored, until the block
        clears, when :meth:`_release_blocked_discharges` puts it
        through. A bed whose discharge is already queued or held is
        left alone.
        """
        m = self._monitor(bed_id)
        if m.awaiting_cleaning:
            return
        if not m.admitted:
            raise ValueError("bed %d is not occupied" % bed_id)
        if m.is_blocked(self.elapsed):
            if m.mark_blocked_discharge(self.elapsed):
                self.bed_blocker_held += 1
            return
        if (
            self.cleaning_capacity is not None
            and self.cleaning_active_count(self.elapsed)
            >= self.cleaning_capacity
        ):
            m.queue_discharge(self.elapsed)
            return
        m.discharge(self.elapsed, self.cleaning_s)

    def discharge_planned(self, bed_id, expected_t):
        """Discharge a planned discharge due at ``expected_t``.

        Returns ``"discharged"`` when the bed went into cleaning at
        once, ``"queued"`` when cleaning is backed up — or the bed
        is blocked by a bed-blocker event — and the patient stays
        in the bed, or ``"cancelled"`` when the patient already left
        (a chaos ``discharge`` event fired first, say). A discharge
        held by a block goes through the tick the block ends (see
        :meth:`_release_blocked_discharges`), which completes the
        delayed order with the wait recorded as its delay.
        """
        m = self._monitor(bed_id)
        if m.awaiting_cleaning:
            return "queued"
        if not m.admitted:
            return "cancelled"
        if m.is_blocked(self.elapsed):
            if m.mark_blocked_discharge(self.elapsed, expected_t):
                self.bed_blocker_held += 1
            return "queued"
        if (
            self.cleaning_capacity is not None
            and self.cleaning_active_count(self.elapsed)
            >= self.cleaning_capacity
        ):
            m.queue_discharge(self.elapsed, expected_t)
            return "queued"
        m.discharge(self.elapsed, self.cleaning_s)
        return "discharged"

    def _last_ready_flip(self, monitor):
        """The monitor's latest flip to discharge-ready, or None.

        The flip carries the NEWS2 score at the moment the bed was
        flagged ready — the stable, recorded value the
        discharge-priority ranking uses, not the score drifting
        tick by tick.
        """
        flips = [e for e in monitor.readiness_history if e["ready"]]
        return flips[-1] if flips else None

    def _queued_cleaning_monitors(self):
        """Beds queued for cleaning, in the order cleaning starts.

        Discharge-priority order — the same ranking the
        discharge-priority view serves: lowest NEWS2 at the flip
        that made the bed ready first, ties by earliest flip then
        bed — so when several beds queue behind a full roster the
        safest patient gets the next slot, not the one whose
        discharge was due first. A bed that never flagged ready
        has no NEWS2 at a flip and sorts after every ready bed,
        in expected-discharge then bed order, exactly as before.
        """
        queued = [m for m in self.monitors if m.awaiting_cleaning]

        def key(m):
            flip = self._last_ready_flip(m)
            news2 = flip["news2"] if flip is not None else None
            return (
                news2["score"] if news2 is not None else 1e9,
                flip["ready_t"] if flip is not None else 1e9,
                m.pending_since if m.pending_since is not None else 0,
                m.bed_id,
            )

        queued.sort(key=key)
        return queued

    def cleaning_queue(self):
        """Beds awaiting a cleaning slot, in the order cleaning
        will start them — see :meth:`_queued_cleaning_monitors`.

        Each entry carries the bed, the NEWS2 at the flip that
        made it ready (null when it never flagged ready), when it
        flagged ready, and when its discharge was expected.
        """
        queue = []
        for m in self._queued_cleaning_monitors():
            flip = self._last_ready_flip(m)
            news2 = flip["news2"] if flip is not None else None
            queue.append(
                {
                    "bed": m.bed_id,
                    "news2_at_flip": (
                        news2["score"] if news2 is not None else None
                    ),
                    "ready_t": flip["ready_t"] if flip is not None else None,
                    "expected_t": m.pending_since,
                }
            )
        return queue

    def _start_queued_cleanings(self):
        """Start cleaning for discharges queued behind a full roster.

        In discharge-priority order (see
        :meth:`_queued_cleaning_monitors`); each one frees its
        patient from the bed and tells the discharge planner the
        order is complete, with its delay.
        """
        for m in self._queued_cleaning_monitors():
            if (
                self.cleaning_capacity is not None
                and self.cleaning_active_count(self.elapsed)
                >= self.cleaning_capacity
            ):
                break
            m.begin_cleaning(self.elapsed, self.cleaning_s)
            self.discharge_planner.complete(m.bed_id, self.elapsed)

    def readiness_summary(self):
        """Per-patient discharge-readiness flags and ward totals.

        ``readiness_flips`` counts every readiness flip this
        run — to ready and back to not-ready — across all beds,
        split into ``flips_to_ready`` and
        ``flips_to_not_ready``; ``discharge_readiness_hooks``
        carries the hook totals: whether any hook is configured,
        how many hook deliveries were invoked, how many failed,
        how many retries were spent, and how many deliveries
        eventually landed.
        """
        beds = [
            m.readiness_detail(
                self.elapsed,
                self.readiness.stable_window_s,
                auto_ordered=self.discharge_planner.has_auto_order(m.bed_id),
            )
            for m in self.monitors
        ]
        flips = [e for b in beds for e in b["readiness_events"]]
        return {
            "t": self.elapsed,
            "stable_window_s": self.readiness.stable_window_s,
            "auto_order": self.readiness.auto_order,
            "auto_order_lead_time_s": self.readiness.auto_order_lead_time_s,
            "beds": beds,
            "occupied": sum(1 for b in beds if b["admitted"]),
            "ready": sum(1 for b in beds if b["ready"]),
            "not_ready": sum(
                1 for b in beds if b["admitted"] and not b["ready"]
            ),
            "readiness_flips": len(flips),
            "flips_to_ready": sum(1 for e in flips if e["ready"]),
            "flips_to_not_ready": sum(1 for e in flips if not e["ready"]),
            "discharge_readiness_hooks": (
                self.discharge_readiness_hooks.summary()
            ),
        }

    def _priority_entries(self):
        """The discharge-priority entries: ready beds ranked by
        NEWS2 at the flip that made them ready, lowest first.

        See :meth:`discharge_priority_summary` for the ranking
        rules. Returned as plain dicts, in rank order.
        """
        entries = []
        for m in self.monitors:
            if not m.discharge_ready(
                self.elapsed, self.readiness.stable_window_s
            ):
                continue
            flips = [e for e in m.readiness_history if e["ready"]]
            flip = flips[-1] if flips else None
            flip_news2 = flip["news2"] if flip is not None else None
            current = (
                m.last_reading.get("news2")
                if m.last_reading is not None and m.admitted
                else None
            )
            entries.append(
                {
                    "bed": m.bed_id,
                    "news2_at_flip": (
                        flip_news2["score"]
                        if flip_news2 is not None
                        else None
                    ),
                    "risk_at_flip": (
                        flip_news2["risk"]
                        if flip_news2 is not None
                        else None
                    ),
                    "news2": (
                        current["score"] if current is not None else None
                    ),
                    "ready_t": flip["ready_t"] if flip is not None else None,
                    "time_ready_s": (
                        round(self.elapsed - flip["ready_t"], 3)
                        if flip is not None
                        else None
                    ),
                }
            )
        entries.sort(
            key=lambda e: (
                (
                    e["news2_at_flip"]
                    if e["news2_at_flip"] is not None
                    else 1e9
                ),
                e["ready_t"] if e["ready_t"] is not None else 1e9,
                e["bed"],
            )
        )
        return entries

    def _check_priority_order(self):
        """Fire the discharge-priority hooks when the ranked
        order changed since the last emitted one.

        A bed becoming ready, a ready bed leaving, or the
        NEWS2-at-flip ranking reordering the list all change
        the order; a tick where the order is unchanged fires
        nothing, so a ward that stays ready for an hour sends
        one notification, not one a tick. The event records the
        new order — the same entries ``GET /discharge-priority``
        serves — and the order it replaces, whether the hook
        was invoked (``hook_invoked``, False with no hooks) and
        any synchronous error (``hook_errors``), with the
        retries and final delivery outcome (``hook_retries``,
        ``hook_final_status``) updated when a webhook delivery
        settles — the same convention as the other hooks. A
        hook failure is logged and counted, never fatal to the
        tick. Called from :meth:`tick` only: a summary read
        (the endpoint, a snapshot) never fires a hook.
        """
        entries = self._priority_entries()
        order = [e["bed"] for e in entries]
        if order == self._last_priority_order:
            return
        now = round(self.elapsed, 3)
        # Per-bed rank history: one entry per bed whose rank
        # changed in this tick — newly ready (rank 1..n), moved
        # up or down as the order re-sorted, or dropped out of
        # the order (rank null, keeping the NEWS2 at the flip
        # that had made it ready). A bed whose rank did not
        # change records nothing, so the history stays a
        # change log, not a per-tick dump.
        new_rank = {e["bed"]: i + 1 for i, e in enumerate(entries)}
        new_flip = {e["bed"]: e["news2_at_flip"] for e in entries}
        for bed in sorted(
            set(self._last_priority_rank) | set(new_rank)
        ):
            old = self._last_priority_rank.get(bed)
            new = new_rank.get(bed)
            if old == new:
                continue
            self.priority_rank_history.append(
                {
                    "bed": bed,
                    "t": now,
                    "rank": new,
                    "news2_at_flip": (
                        new_flip.get(bed)
                        if new is not None
                        else self._last_priority_flip.get(bed)
                    ),
                }
            )
        self._last_priority_rank = new_rank
        self._last_priority_flip = new_flip
        event = {
            "event": "discharge_priority_changed",
            "t": now,
            "beds": [dict(e) for e in entries],
            "previous_beds": list(self._last_priority_order),
        }
        self._last_priority_order = order
        self.priority_events.append(event)
        result = self.discharge_priority_hooks.fire(
            dict(event),
            record=event,
        )
        event["hook_invoked"] = result["invoked"]
        event["hook_errors"] = result["errors"]

    def discharge_priority_summary(self):
        """Discharge-ready beds ranked by NEWS2, safest first.

        Only beds currently flagged discharge-ready appear, in
        the order the ward should work through them: lowest NEWS2
        first, so the safest patient to send home is at the top.
        The ranking uses the NEWS2 score recorded at the flip
        that made the bed ready (``news2_at_flip``) — the stable,
        recorded value, not the score drifting tick by tick — so
        a bed that flagged ready at NEWS2 6 still ranks, last,
        exactly as the readiness flag says it should: readiness
        itself has no NEWS2 gate, and this view does not add one.
        Ties break by the earliest flip, then bed number. Each
        entry also carries the current NEWS2 score (``news2``),
        when the bed flagged ready (``ready_t``), and how long
        it has been ready (``time_ready_s``). A bed with no score
        at its flip — no reading yet — sorts last.

        ``priority_changes`` counts every order change this run
        and ``changes`` lists them, each with the new order, the
        order it replaced, and whether the ward's hooks were
        invoked for it (``hook_invoked``) and the retries and
        final delivery outcome (``hook_retries``,
        ``hook_final_status``); ``rank_changes`` counts every
        per-bed rank change this run and ``rank_history`` is
        that history grouped per bed — each entry the tick it
        changed, the new 1-based rank (null when the bed left
        the order), and the NEWS2 at the flip that had made it
        ready — so a bed manager can see how a bed moved
        through the queue, not just where it sits now;
        ``discharge_priority_hooks``
        carries the hook totals: whether any hook is configured,
        how many hook deliveries were invoked, how many failed,
        how many retries were spent, and how many deliveries
        eventually landed.
        """
        entries = self._priority_entries()
        rank_history = {}
        for change in self.priority_rank_history:
            rank_history.setdefault(str(change["bed"]), []).append(
                {
                    "t": change["t"],
                    "rank": change["rank"],
                    "news2_at_flip": change["news2_at_flip"],
                }
            )
        return {
            "t": self.elapsed,
            "beds": entries,
            "ready": len(entries),
            "priority_changes": len(self.priority_events),
            "changes": [dict(e) for e in self.priority_events],
            "rank_changes": len(self.priority_rank_history),
            "rank_history": rank_history,
            "discharge_priority_hooks": (
                self.discharge_priority_hooks.summary()
            ),
        }

    def early_warning_summary(self):
        """Per-patient NEWS2 scores, deterioration episodes, and
        response timing.

        ``responses`` aggregates every episode this run: how many
        got a response, how many closed before anyone responded,
        how many are still waiting for one, and the mean and
        longest time from an escalation raising to the response
        landing (null before the first response).
        ``trend_alert_hooks`` carries the trend-alert hook totals:
        whether any hook is configured, how many hook deliveries
        were invoked, how many failed, how many retries were spent,
        and how many deliveries eventually landed.
        ``escalation_hooks`` carries the same totals for the
        escalation hooks.
        """
        beds = [m.news2_detail(self.elapsed) for m in self.monitors]
        scored = [b for b in beds if b["news2"] is not None]
        episodes = [e for b in beds for e in b["episodes"]]
        responded = [e for e in episodes if e["responded_t"] is not None]
        times = [e["time_to_respond_s"] for e in responded]
        return {
            "t": self.elapsed,
            "beds": beds,
            "on_oxygen": sum(1 for b in beds if b["on_oxygen"]),
            "not_alert": sum(
                1 for b in beds if b["consciousness"] != "alert"
            ),
            "consciousness_changes": sum(
                b["consciousness_changes"] for b in beds
            ),
            "high_risk": sum(
                1 for b in scored if b["news2"]["risk"] == "high"
            ),
            "medium_risk": sum(
                1 for b in scored if b["news2"]["risk"] == "medium"
            ),
            "low_risk": sum(
                1 for b in scored if b["news2"]["risk"] == "low"
            ),
            "escalated": sum(1 for b in beds if b["escalated"]),
            "escalations_raised": sum(
                b["escalations_raised"] for b in beds
            ),
            "responses": {
                "responded": len(responded),
                "unresponded": sum(
                    1
                    for e in episodes
                    if e["responded_t"] is None
                    and e["cleared_t"] is not None
                ),
                "pending": sum(
                    1
                    for e in episodes
                    if e["responded_t"] is None
                    and e["cleared_t"] is None
                ),
                "mean_time_to_respond_s": (
                    round(sum(times) / len(times), 3) if times else None
                ),
                "max_time_to_respond_s": max(times) if times else None,
            },
            "trend_alerts": sum(
                1 for b in beds if b["trend_alert_active"]
            ),
            "trend_alerts_raised": sum(
                b["trend_alerts_raised"] for b in beds
            ),
            "trend_alert_hooks": self.trend_alert_hooks.summary(),
            "escalation_hooks": self.escalation_hooks.summary(),
        }

    def news2_history_summary(self, bed_id=None):
        """NEWS2 score history, for one bed or the whole ward.

        ``bed_id`` picks one bed (``ValueError`` when the ward has
        no such bed); None returns every bed. Each bed's entry is
        its score history with peak score and risk and the latest
        score, as returned by
        :meth:`Monitor.news2_history_detail`.
        """
        if bed_id is None:
            return {
                "t": self.elapsed,
                "beds": [
                    m.news2_history_detail(self.elapsed)
                    for m in self.monitors
                ],
            }
        return self._monitor(bed_id).news2_history_detail(self.elapsed)

    def discharge_summary(self):
        """Planned discharges, cleaning capacity, and queued beds.

        ``cleaning_queue`` lists the beds awaiting a cleaning slot
        in the order cleaning will start them — discharge-priority
        order, safest first (see :meth:`cleaning_queue`) — so a
        client can see who is next for a slot, not just how many
        are waiting.
        """
        summary = self.discharge_planner.summary(self.elapsed)
        summary["cleaning_capacity"] = self.cleaning_capacity
        summary["cleaning_active"] = self.cleaning_active_count(self.elapsed)
        summary["awaiting_cleaning"] = sum(
            1 for m in self.monitors if m.awaiting_cleaning
        )
        summary["cleaning_queue"] = self.cleaning_queue()
        return summary

    def admit(self, bed_id, profile=None, acuity=None, on_oxygen=None, infusion=None, consciousness=None, labs=None, on_ventilator=None, on_dialysis=None):
        """Admit a new patient to an available bed.

        Raises ValueError if the bed is occupied or still cleaning.
        """
        self._monitor(bed_id).admit(self.elapsed, profile=profile, acuity=acuity, on_oxygen=on_oxygen, infusion=infusion, consciousness=consciousness, labs=labs, on_ventilator=on_ventilator, on_dialysis=on_dialysis)

    def _monitor(self, bed_id):
        if not 0 <= bed_id < self.beds:
            raise ValueError("no bed %r, ward has %d beds" % (bed_id, self.beds))
        return self.monitors[bed_id]

    def turnover_summary(self):
        """Per-bed turnover state and ward totals."""
        beds = [m.turnover_summary(self.elapsed) for m in self.monitors]
        return {
            "t": self.elapsed,
            "beds": beds,
            "occupied": sum(1 for b in beds if b["state"] == "occupied"),
            "cleaning": sum(1 for b in beds if b["state"] == "cleaning"),
            "blocked": sum(1 for b in beds if b["state"] == "blocked"),
            "available": sum(1 for b in beds if b["state"] == "available"),
            "awaiting_cleaning": sum(
                1 for b in beds if b["awaiting_cleaning"]
            ),
            "total_turnovers": sum(b["turnovers"] for b in beds),
            "total_cleaning_s": round(sum(b["total_cleaning_s"] for b in beds), 3),
            "total_discharge_delays": sum(b["discharge_delays"] for b in beds),
            "total_discharge_delay_s": round(
                sum(b["total_discharge_delay_s"] for b in beds), 3
            ),
        }

    def meds_summary(self):
        """Per-bed medication state and ward dose totals.

        ``missed_dose_hooks`` carries the missed-dose hook totals:
        whether any hook is configured, how many hook deliveries
        were invoked, how many failed, how many retries were spent,
        and how many deliveries eventually landed.
        """
        beds = [m.meds.summary(self.elapsed) for m in self.monitors]
        return {
            "t": self.elapsed,
            "beds": beds,
            "total_given": sum(b["doses"]["given"] for b in beds),
            "total_late": sum(b["doses"]["late"] for b in beds),
            "total_missed": sum(b["doses"]["missed"] for b in beds),
            "total_stockout": sum(b["doses"]["stockout"] for b in beds),
            "total_warnings": sum(len(b["warnings"]) for b in beds),
            "missed_dose_hooks": self.missed_dose_hooks.summary(),
        }

    def open_high_episodes(self):
        """Beds with a deterioration episode open at high NEWS2
        risk — the count a staffing escalation is decided on."""
        return [
            m.bed_id for m in self.monitors if m.open_high_episode()
        ]

    def staffing_summary(self):
        """Current staffing state and care metrics.

        ``escalation`` carries the NEWS2 staffing-escalation
        state: whether one is configured and active, the
        threshold and extra nurses in force, how many high-risk
        episodes are open, and every escalation raised so far.
        ``event_count`` counts every staff-shortage hook event
        this run — shortages starting and ending — and
        ``events`` lists them, each with the tick, the shortage
        window, and whether the ward's hooks were invoked for
        it (``hook_invoked``) and the retries and final delivery
        outcome (``hook_retries``, ``hook_final_status``);
        ``staff_shortage_hooks`` carries the hook totals:
        whether any hook is configured, how many hook
        deliveries were invoked, how many failed, how many
        retries were spent, and how many deliveries eventually
        landed.
        """
        occupied = sum(1 for m in self.monitors if m.admitted)
        summary = self.staffing.summary(self.elapsed, occupied)
        summary["escalation"] = self.staffing_escalation.summary(
            self.elapsed, self.open_high_episodes()
        )
        summary["event_count"] = len(self.staff_shortage_events)
        summary["events"] = [
            dict(e) for e in self.staff_shortage_events
        ]
        summary["staff_shortage_hooks"] = (
            self.staff_shortage_hooks.summary()
        )
        return summary

    def triage_summary(self):
        """Current intake queue state and wait metrics."""
        return self.triage.summary(self.elapsed)

    def arrivals_summary(self):
        """Live arrivals view: rate, last-hour arrivals, per-hour
        counts, and diversion status."""
        return self.triage.arrivals_view(self.elapsed)

    def triage_arrive(self, acuity, profile="stable"):
        """Add a patient arriving now to the intake queue.

        Returns True if they joined the queue, False if they were
        diverted because it is full.
        """
        hour = (self.staffing.start_hour + self.elapsed / 3600.0) % 24
        return self.triage.arrive(self.elapsed, acuity, profile, hour=hour)

    def start(self):
        if self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        interval = 1.0 / self.rate_hz
        while not self._stop.is_set():
            t0 = time.monotonic()
            self.tick()
            time.sleep(max(0.0, interval - (time.monotonic() - t0)))

    def stop(self):
        if self._thread is not None:
            self._stop.set()
            self._thread.join(timeout=2)
            self._thread = None
