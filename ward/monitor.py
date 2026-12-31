"""One bed's virtual monitor: emits vitals, obeys chaos state."""

import random
from collections import deque

from .alert_hooks import (
    validate_discharge_readiness_hooks,
    validate_escalation_hooks,
    validate_missed_dose_hooks,
    validate_trend_alert_hooks,
)
from .chaos import DEFAULT_NETWORK_BACKLOG_CAP
from .labs import LabSchedule
from .meds import MedSchedule
from .news2 import (
    ACVPU_LEVELS,
    BASE_RESPONSE_S,
    RESPONSE,
    score_signs,
    trend_for,
    validate_consciousness,
    validate_consciousness_dynamics,
    validate_news2_trend,
)
from .vitals import PLAUSIBLE, alarms_for, initial_signs, step, validate_acuity

# Where an alarm storm drags each vital. All of them trip an alarm.
ALARM_TARGETS = {
    "heart_rate": 145.0,
    "spo2": 84.0,
    "systolic": 175.0,
    "diastolic": 110.0,
    "temperature": 39.5,
    "resp_rate": 30.0,
}

# Maximum alarm events kept per bed. Older events drop off the
# history list, but total_raised still counts every alarm ever raised.
MAX_ALARM_HISTORY = 1000

# Maximum NEWS2 score entries kept per bed. Older scores drop off
# the history list; the run summary still counts every tick scored.
MAX_NEWS2_HISTORY = 1000


class Monitor:
    """A bedside monitor for one bed.

    ``tick(now)`` advances the monitor one step and returns the new
    reading, or ``None`` while the monitor is dropped out. Chaos state
    is set by the chaos engine as ``*_until`` timestamps (elapsed
    seconds); the monitor clears each one when its time passes.
    """

    def __init__(self, bed_id, profile="stable", rng=None, acuity=3, meds=None, on_oxygen=False, infusion=None, consciousness="alert", consciousness_dynamics=None, news2_trend=None, trend_alert_hooks=None, escalation_hooks=None, missed_dose_hooks=None, discharge_readiness_hooks=None, labs=None, on_ventilator=False, on_dialysis=False):
        self.bed_id = bed_id
        self.profile = profile
        self.acuity = validate_acuity(acuity)
        self.on_oxygen = self._validate_on_oxygen(on_oxygen)
        self.on_ventilator = self._validate_on_ventilator(on_ventilator)
        self.on_dialysis = self._validate_on_dialysis(on_dialysis)
        self.infusion = self._validate_infusion(infusion)
        self.consciousness = validate_consciousness(consciousness)
        self.consciousness_dynamics = validate_consciousness_dynamics(
            consciousness_dynamics
        )
        self.news2_trend = validate_news2_trend(news2_trend)
        # Trend-alert hooks: the ward's configured webhook and/or
        # in-process callback, invoked when a trend alert fires.
        # Off by default — no hooks, no invocation, no behaviour
        # change. Shared across the ward's monitors, so the ward
        # totals count every delivery.
        self.trend_alert_hooks = validate_trend_alert_hooks(trend_alert_hooks)
        # Escalation hooks: the ward's configured webhook and/or
        # in-process callback, invoked when a deterioration
        # episode opens — the patient's NEWS2 risk leaving low.
        # Same machinery as the trend-alert hooks, off by default.
        # Shared across the ward's monitors, so the ward totals
        # count every delivery.
        self.escalation_hooks = validate_escalation_hooks(escalation_hooks)
        # Missed-dose hooks: the ward's configured webhook and/or
        # in-process callback, invoked when one of this bed's doses
        # is missed or skipped for a stockout. Same machinery as
        # the trend-alert hooks, off by default. Shared across the
        # ward's monitors, so the ward totals count every delivery.
        # The schedule owns the object from here on.
        self.missed_dose_hooks = validate_missed_dose_hooks(
            missed_dose_hooks
        )
        # Discharge-readiness hooks: the ward's configured webhook
        # and/or in-process callback, invoked when this bed's
        # readiness flag flips — to ready or back to not-ready.
        # Same machinery as the trend-alert hooks, off by default.
        # Shared across the ward's monitors, so the ward totals
        # count every delivery.
        self.discharge_readiness_hooks = (
            validate_discharge_readiness_hooks(discharge_readiness_hooks)
        )
        # Every consciousness change this stay, as
        # {"from": level, "to": level, "t": seconds}; empty while
        # dynamics are off or the level has never moved.
        self.consciousness_history = []
        # Consecutive seconds the vitals-only risk has held in one
        # direction; each resets when the risk flips.
        self._deteriorating_s = 0.0
        self._recovering_s = 0.0
        self.meds = MedSchedule(
            bed_id, meds, missed_dose_hooks=self.missed_dose_hooks
        )
        # Lab results: the results this patient is waiting on, each
        # expected at its due time and landing then unless a
        # lab_delay event pushes it out (see ward.labs). A result
        # still pending is an outstanding order, so the patient is
        # not discharge-ready until every result is back — and a
        # result past its due time raises a lab_overdue alarm
        # until it lands.
        self.labs = LabSchedule(bed_id, labs)
        # Overdue transitions the lab schedule reported on the
        # last tick (see :meth:`tick`): the ward drains them
        # after the monitor loop and fires the lab-overdue
        # hooks on them.
        self.lab_overdue_transitions = []
        self.rng = rng if rng is not None else random.Random()
        self.signs = initial_signs(profile, self.rng, self.acuity)
        # Slow sensor drift: the accumulated bias per vital, in the
        # vital's own units, grown by the chaos engine while a
        # sensor_drift event is active (see :meth:`apply_drift`).
        # Only vitals with a non-zero bias are listed. The bias is
        # a property of the sensor, not the patient: it is added to
        # the reading the monitor reports, so the NEWS2 score and
        # the alarms see the drifted values, while ``self.signs``
        # keeps the patient's true vitals and the random walk is
        # never fed the drift — a miscalibrated sensor does not
        # change the patient, only what the ward sees.
        self.sensor_drift = {}
        # Bed blocker: a bed out of use while ``blocked_until``
        # (elapsed seconds) has not passed, for ``blocked_reason``
        # (``porter``, ``isolation_clean``, or ``equipment_fault``).
        # While blocked the bed cannot take a new admission and
        # its patient cannot be discharged; a discharge attempted
        # while blocked is held in ``blocked_discharge_pending``
        # from ``blocked_discharge_since`` (when it was first
        # attempted, or the expected time for a planned one) until
        # the block clears — see :meth:`mark_blocked_discharge`.
        self.blocked_until = None
        self.blocked_reason = None
        self.blocked_discharge_pending = False
        self.blocked_discharge_since = None
        # Oxygen outage: how many SpO2 points this patient has
        # lost to a failed oxygen supply, while
        # ``oxygen_outage_until`` (elapsed seconds) has not passed
        # and ``oxygen_outage_cfg`` carries the event's rate,
        # floor, and recovery rate. Unlike sensor drift this is a
        # real desaturation — the patient is genuinely losing
        # saturation, not mis-measured — so it feeds the alarms
        # and the NEWS2 score exactly like a falling SpO2 would,
        # and it only ever touches a patient on oxygen: a patient
        # not on oxygen has no supply to lose. The deficit
        # recovers once the supply returns and is cleared on a
        # new admission, like the drift bias.
        self.oxygen_deficit = 0.0
        self.oxygen_outage_until = None
        self.oxygen_outage_cfg = None
        # Whether the deficit has reached the outage's floor this
        # stay: set the tick the deficit first hits the cap (the
        # walked SpO2 minus the floor), so the ward can fire one
        # floor-hit hook per patient per outage, and cleared when
        # the deficit recovers to zero, so a later outage can fire
        # again. The ward consumes the flag and remembers which
        # beds it already fired for; the monitor only reports
        # that the floor was reached.
        self.oxygen_floor_hit = False
        # Power outage: the mains failed at ``power_outage_since``
        # (elapsed seconds) and returns at
        # ``power_outage_until``, with ``power_outage_cfg``
        # carrying the event's battery backup and reboot delay.
        # While the battery holds the monitor keeps emitting
        # readings, flagged ``on_battery``; once the battery
        # dies the monitor goes dark — no readings, alarms
        # neither raise nor clear — until power returns and it
        # has rebooted. ``power_went_dark`` remembers that the
        # battery died during this outage, so a monitor that
        # went dark waits out its reboot even after the mains
        # returns; ``power_dark_ticks`` counts every tick this
        # stay the monitor was dark. The battery is a property
        # of the monitor, not the patient: it drains on
        # wall-clock time from when power first failed, and a
        # new admission clears the dark flag but not the
        # deadline — the UPS does not recharge because the
        # patient changed.
        self.power_outage_until = None
        self.power_outage_cfg = None
        self.power_outage_since = None
        self.power_went_dark = False
        self.power_dark_ticks = 0
        # Network outage: the link to the central station / EHR
        # is down until ``network_outage_until`` (elapsed
        # seconds), with ``network_outage_cfg`` carrying the
        # event's backlog cap. While it is down the monitor keeps
        # taking readings, but they are not delivered: each fresh
        # reading is buffered in ``network_backlog`` — the reading
        # dicts themselves, oldest first, bounded by the cap, so
        # a long outage drops the oldest instead of growing
        # without bound (counted in ``network_dropped``) — and
        # flagged ``delivered: False`` in the reading, and alarms
        # raised while down count in
        # ``network_alarms_undelivered`` instead of reaching the
        # dashboard. When the link returns the backlog syncs at
        # once: the buffered readings and the undelivered alarms
        # move to ``network_synced`` and
        # ``network_alarms_synced`` and the backlog empties. The
        # counters are per stay: a new admission starts with an
        # empty backlog — the previous stay's undelivered readings
        # are discarded with it — but the outage deadline is
        # unchanged, so an outage still running starts buffering
        # the new patient again from zero on the next tick.
        self.network_outage_until = None
        self.network_outage_cfg = None
        self.network_backlog = deque()
        self.network_buffered = 0
        self.network_synced = 0
        self.network_dropped = 0
        self.network_alarms_undelivered = 0
        self.network_alarms_synced = 0
        # Medication stockout: the pharmacy is out of one
        # medication until ``med_stockout_until`` (elapsed
        # seconds), with ``med_stockout_cfg`` carrying the
        # medication, the drift rates, and the recovery rate.
        # While the stock is out and the patient has actually
        # missed a dose of that medication, their true vitals
        # drift by the configured rates — a real deterioration
        # off their drug, not a sensor error — held in
        # ``med_stockout_drift`` per vital, in that vital's own
        # units. Once the stock returns the drift shrinks back
        # toward zero at the recovery rate. Only vitals with a
        # non-zero drift are listed. The drift is a property of
        # the patient, not the sensor: it feeds the alarms and
        # the NEWS2 score exactly like the oxygen deficit does,
        # and it is cleared on a new admission, like the deficit.
        self.med_stockout_until = None
        self.med_stockout_cfg = None
        self.med_stockout_drift = {}
        # Infusion pump failure: the bedside pump has failed
        # until ``pump_failure_until`` (elapsed seconds), with
        # ``pump_failure_cfg`` carrying the drift rates and the
        # recovery rate. While the pump is down and this bed has
        # an infusion running (``self.infusion`` — the medication
        # name, lower-cased, or None), the patient's true vitals
        # drift by the configured rates — a real deterioration
        # off their drug, not a sensor error — held in
        # ``pump_failure_drift`` per vital, in that vital's own
        # units. Once the pump is running again the drift shrinks
        # back toward zero at the recovery rate. Only vitals with
        # a non-zero drift are listed. The drift is a property of
        # the patient, not the sensor: it feeds the alarms and
        # the NEWS2 score exactly like the medication-stockout
        # drift does, and it is cleared on a new admission, like
        # the deficit. A bed with no infusion running never
        # drifts — it has no pump to fail.
        self.pump_failure_until = None
        self.pump_failure_cfg = None
        self.pump_failure_drift = {}
        # Ventilator failure: the bedside ventilator has failed
        # until ``ventilator_failure_until`` (elapsed seconds),
        # with ``ventilator_failure_cfg`` carrying the drift
        # rates and the recovery rate. While the ventilator is
        # down and this bed's patient is on a ventilator
        # (``self.on_ventilator``), the patient's true vitals
        # drift by the configured rates — a real deterioration
        # off ventilatory support, not a sensor error — held in
        # ``ventilator_failure_drift`` per vital, in that vital's
        # own units. Once the ventilator is running again the
        # drift shrinks back toward zero at the recovery rate.
        # Only vitals with a non-zero drift are listed. The drift
        # is a property of the patient, not the sensor: it feeds
        # the alarms and the NEWS2 score exactly like the
        # pump-failure drift does, and it is cleared on a new
        # admission, like the deficit. A bed with no ventilator
        # never drifts — it has no ventilator to fail.
        self.ventilator_failure_until = None
        self.ventilator_failure_cfg = None
        self.ventilator_failure_drift = {}
        # Dialysis failure: the bedside dialysis machine has
        # failed until ``dialysis_failure_until`` (elapsed
        # seconds), with ``dialysis_failure_cfg`` carrying the
        # drift rates and the recovery rate. While the machine
        # is down and this bed's patient is on dialysis
        # (``self.on_dialysis``), the patient's true vitals
        # drift by the configured rates — a real deterioration
        # off renal replacement, not a sensor error — held in
        # ``dialysis_failure_drift`` per vital, in that vital's
        # own units. Once the machine is running again the
        # drift shrinks back toward zero at the recovery rate.
        # Only vitals with a non-zero drift are listed. The drift
        # is a property of the patient, not the sensor: it feeds
        # the alarms and the NEWS2 score exactly like the
        # ventilator-failure drift does, and it is cleared on a
        # new admission, like the deficit. A bed not on dialysis
        # never drifts — it has no machine to fail.
        self.dialysis_failure_until = None
        self.dialysis_failure_cfg = None
        self.dialysis_failure_drift = {}
        # Cardiac arrest: the patient's heart has stopped
        # beating effectively until ``cardiac_arrest_until``
        # (elapsed seconds), with ``cardiac_arrest_cfg``
        # carrying the drift rates and the recovery rate.
        # While the arrest runs the patient's true vitals drift
        # by the configured rates — a real arrest, not a sensor
        # error — held in ``cardiac_arrest_drift`` per vital, in
        # that vital's own units. Once the arrest is over the
        # drift shrinks back toward zero at the recovery rate,
        # the return of spontaneous circulation. Only vitals
        # with a non-zero drift are listed. The drift is a
        # property of the patient, not the sensor: it feeds the
        # alarms and the NEWS2 score exactly like the
        # dialysis-failure drift does, and it is cleared on a
        # new admission, like the deficit. There is no device
        # to gate on — any patient can arrest — so the arrest
        # drifts whoever the event targets.
        self.cardiac_arrest_until = None
        self.cardiac_arrest_cfg = None
        self.cardiac_arrest_drift = {}
        # Sepsis deterioration: the patient's infection has
        # taken hold until ``sepsis_until`` (elapsed seconds),
        # with ``sepsis_cfg`` carrying the drift rates and the
        # recovery rate. While the deterioration runs the
        # patient's true vitals drift by the configured rates
        # — a real deterioration, not a sensor error — held in
        # ``sepsis_drift`` per vital, in that vital's own
        # units. Once the deterioration is over the drift
        # shrinks back toward zero at the recovery rate, the
        # patient stabilising on treatment. Only vitals with a
        # non-zero drift are listed. The drift is a property of
        # the patient, not the sensor: it feeds the alarms and
        # the NEWS2 score exactly like the cardiac-arrest drift
        # does, and it is cleared on a new admission, like the
        # deficit. There is no device to gate on — any patient
        # can go septic — so the deterioration drifts whoever
        # the event targets.
        self.sepsis_until = None
        self.sepsis_cfg = None
        self.sepsis_drift = {}
        # Anaphylaxis: the patient's allergic reaction has
        # taken hold until ``anaphylaxis_until`` (elapsed
        # seconds), with ``anaphylaxis_cfg`` carrying the
        # drift rates and the recovery rate. While the
        # reaction runs the patient's true vitals drift by
        # the configured rates — a real reaction, not a
        # sensor error — held in ``anaphylaxis_drift`` per
        # vital, in that vital's own units. Once the reaction
        # is over the drift shrinks back toward zero at the
        # recovery rate, the patient stabilising on
        # treatment. Only vitals with a non-zero drift are
        # listed. The drift is a property of the patient, not
        # the sensor: it feeds the alarms and the NEWS2 score
        # exactly like the sepsis drift does, and it is
        # cleared on a new admission, like the deficit.
        # There is no device to gate on — any patient can
        # react — so the reaction drifts whoever the event
        # targets.
        self.anaphylaxis_until = None
        self.anaphylaxis_cfg = None
        self.anaphylaxis_drift = {}
        # Hemorrhage: the patient is bleeding until
        # ``hemorrhage_until`` (elapsed seconds), with
        # ``hemorrhage_cfg`` carrying the drift rates and the
        # recovery rate. While the bleeding runs the
        # patient's true vitals drift by the configured rates
        # — a real bleed, not a sensor error — held in
        # ``hemorrhage_drift`` per vital, in that vital's own
        # units. Once the bleeding is controlled the drift
        # shrinks back toward zero at the recovery rate, the
        # patient stabilising on treatment. Only vitals with
        # a non-zero drift are listed. The drift is a property
        # of the patient, not the sensor: it feeds the alarms
        # and the NEWS2 score exactly like the anaphylaxis
        # drift does, and it is cleared on a new admission,
        # like the deficit. There is no device to gate on —
        # any patient can bleed — so the bleeding drifts
        # whoever the event targets.
        self.hemorrhage_until = None
        self.hemorrhage_cfg = None
        self.hemorrhage_drift = {}
        # Cold exposure: the patient is left exposed to the
        # cold until ``cold_exposure_until`` (elapsed
        # seconds), with ``cold_exposure_cfg`` carrying the
        # drift rates and the recovery rate. While the
        # exposure runs the patient's true vitals drift by
        # the configured rates — a real cooling, not a
        # sensor error — held in ``cold_exposure_drift`` per
        # vital, in that vital's own units. Once the patient
        # is rewarmed the drift shrinks back toward zero at
        # the recovery rate, the patient stabilising on
        # treatment. Only vitals with a non-zero drift are
        # listed. The drift is a property of the patient, not
        # the sensor: it feeds the alarms and the NEWS2 score
        # exactly like the hemorrhage drift does, and it is
        # cleared on a new admission, like the deficit. There
        # is no device to gate on — any patient can be left
        # cold — so the exposure drifts whoever the event
        # targets.
        self.cold_exposure_until = None
        self.cold_exposure_cfg = None
        self.cold_exposure_drift = {}
        # Heat exposure: the patient is left exposed to the
        # heat until ``heat_exposure_until`` (elapsed
        # seconds), with ``heat_exposure_cfg`` carrying the
        # drift rates and the recovery rate. While the
        # exposure runs the patient's true vitals drift by
        # the configured rates — a real overheating toward
        # hyperthermia, not a sensor error — held in
        # ``heat_exposure_drift`` per vital, in that vital's
        # own units. Once the patient is cooled the drift
        # shrinks back toward zero at the recovery rate, the
        # patient stabilising on treatment. Only vitals with
        # a non-zero drift are listed. The drift is a
        # property of the patient, not the sensor: it feeds
        # the alarms and the NEWS2 score exactly like the
        # cold-exposure drift does, and it is cleared on a
        # new admission, like the deficit. There is no device
        # to gate on — any patient can be left in the heat —
        # so the exposure drifts whoever the event targets.
        self.heat_exposure_until = None
        self.heat_exposure_cfg = None
        self.heat_exposure_drift = {}
        # Smoke inhalation: the patient breathes smoke until
        # ``smoke_inhalation_until`` (elapsed seconds), with
        # ``smoke_inhalation_cfg`` carrying the drift rates
        # and the recovery rate. While the smoke lasts the
        # patient's true vitals drift by the configured
        # rates — a real desaturation as the airways are
        # injured, not a sensor error — held in
        # ``smoke_inhalation_drift`` per vital, in that
        # vital's own units. Once the patient is moved to
        # clean air the drift shrinks back toward zero at
        # the recovery rate, the patient stabilising on
        # treatment. Only vitals with a non-zero drift are
        # listed. The drift is a property of the patient,
        # not the sensor: it feeds the alarms and the NEWS2
        # score exactly like the heat-exposure drift does,
        # and it is cleared on a new admission, like the
        # deficit. There is no device to gate on — any
        # patient can breathe smoke — so the smoke drifts
        # whoever the event targets.
        self.smoke_inhalation_until = None
        self.smoke_inhalation_cfg = None
        self.smoke_inhalation_drift = {}
        # Opioid overdose: the patient's breathing is
        # depressed until ``opioid_overdose_until`` (elapsed
        # seconds), with ``opioid_overdose_cfg`` carrying
        # the drift rates and the recovery rate. While the
        # overdose lasts the patient's true vitals drift by
        # the configured rates — a real respiratory
        # depression, not a sensor error — held in
        # ``opioid_overdose_drift`` per vital, in that
        # vital's own units. Once the overdose is reversed
        # the drift shrinks back toward zero at the
        # recovery rate, the patient stabilising on
        # treatment. Only vitals with a non-zero drift are
        # listed. The drift is a property of the patient,
        # not the sensor: it feeds the alarms and the NEWS2
        # score exactly like the smoke-inhalation drift
        # does, and it is cleared on a new admission, like
        # the deficit. There is no device to gate on — any
        # patient given opioids can overdose — so the
        # overdose drifts whoever the event targets.
        self.opioid_overdose_until = None
        self.opioid_overdose_cfg = None
        self.opioid_overdose_drift = {}
        # Pulmonary embolism: a clot obstructs the
        # pulmonary arteries until
        # ``pulmonary_embolism_until`` (elapsed seconds),
        # with ``pulmonary_embolism_cfg`` carrying the
        # drift rates and the recovery rate. While the
        # embolism lasts the patient's true vitals drift
        # by the configured rates — a real obstruction,
        # not a sensor error — held in
        # ``pulmonary_embolism_drift`` per vital, in that
        # vital's own units. Once the embolism is treated
        # the drift shrinks back toward zero at the
        # recovery rate, the patient stabilising on
        # treatment. Only vitals with a non-zero drift are
        # listed. The drift is a property of the patient,
        # not the sensor: it feeds the alarms and the
        # NEWS2 score exactly like the opioid-overdose
        # drift does, and it is cleared on a new
        # admission, like the deficit. There is no device
        # to gate on — any patient can throw a clot — so
        # the embolism drifts whoever the event targets.
        self.pulmonary_embolism_until = None
        self.pulmonary_embolism_cfg = None
        self.pulmonary_embolism_drift = {}
        # Stroke: a cerebral vessel blocks or bursts
        # until ``stroke_until`` (elapsed seconds), with
        # ``stroke_cfg`` carrying the drift rates and
        # the recovery rate. While the stroke lasts the
        # patient's true vitals drift by the configured
        # rates — a real brain injury, not a sensor
        # error — held in ``stroke_drift`` per vital, in
        # that vital's own units. Once the stroke is
        # treated the drift shrinks back toward zero at
        # the recovery rate, the patient stabilising on
        # treatment. Only vitals with a non-zero drift
        # are listed. The drift is a property of the
        # patient, not the sensor: it feeds the alarms
        # and the NEWS2 score exactly like the
        # pulmonary-embolism drift does, and it is
        # cleared on a new admission, like the deficit.
        # There is no device to gate on — any patient
        # can have a stroke — so the stroke drifts
        # whoever the event targets.
        self.stroke_until = None
        self.stroke_cfg = None
        self.stroke_drift = {}
        # Hypoglycemia: the patient's blood glucose
        # crashes until ``hypoglycemia_until`` (elapsed
        # seconds), with ``hypoglycemia_cfg`` carrying
        # the drift rates and the recovery rate. While
        # it lasts the patient's true vitals drift by
        # the configured rates — a real metabolic crash,
        # not a sensor error — held in
        # ``hypoglycemia_drift`` per vital, in that
        # vital's own units. Once glucose is given the
        # drift shrinks back toward zero at the recovery
        # rate, the patient stabilising on treatment.
        # Only vitals with a non-zero drift are listed.
        # The drift feeds the alarms and the NEWS2 score
        # exactly like the stroke drift does, and it is
        # cleared on a new admission. There is no device
        # to gate on — any patient can become
        # hypoglycemic — so it drifts whoever the event
        # targets.
        self.hypoglycemia_until = None
        self.hypoglycemia_cfg = None
        self.hypoglycemia_drift = {}
        # Hyperkalemia: the patient's serum potassium
        # climbs until ``hyperkalemia_until`` (elapsed
        # seconds), with ``hyperkalemia_cfg`` carrying
        # the drift rates and the recovery rate. While
        # it lasts the patient's true vitals drift by
        # the configured rates — a real electrolyte
        # emergency slowing cardiac conduction, not a
        # sensor error — held in ``hyperkalemia_drift``
        # per vital, in that vital's own units. Once
        # potassium is shifted or removed the drift
        # shrinks back toward zero at the recovery rate,
        # the patient stabilising on treatment. Only
        # vitals with a non-zero drift are listed. The
        # drift feeds the alarms and the NEWS2 score
        # exactly like the hypoglycemia drift does, and
        # it is cleared on a new admission. There is no
        # device to gate on — any patient can become
        # hyperkalemic — so it drifts whoever the event
        # targets.
        self.hyperkalemia_until = None
        self.hyperkalemia_cfg = None
        self.hyperkalemia_drift = {}
        # Status epilepticus: the patient's seizure will
        # not stop until ``status_epilepticus_until``
        # (elapsed seconds), with
        # ``status_epilepticus_cfg`` carrying the drift
        # rates and the recovery rate. While it lasts the
        # patient's true vitals drift by the configured
        # rates — a real neurological emergency, not a
        # sensor error — held in
        # ``status_epilepticus_drift`` per vital, in that
        # vital's own units. Once the seizure is stopped
        # the drift shrinks back toward zero at the
        # recovery rate, the patient stabilising on
        # treatment. Only vitals with a non-zero drift
        # are listed. The drift feeds the alarms and the
        # NEWS2 score exactly like the hyperkalemia drift
        # does, and it is cleared on a new admission.
        # There is no device to gate on — any patient can
        # seize — so it drifts whoever the event targets.
        self.status_epilepticus_until = None
        self.status_epilepticus_cfg = None
        self.status_epilepticus_drift = {}
        # Diabetic ketoacidosis: insulin deficiency drives
        # ketones and metabolic acidosis until
        # ``diabetic_ketoacidosis_until`` (elapsed
        # seconds), with ``diabetic_ketoacidosis_cfg``
        # carrying the drift rates and the recovery rate.
        # While it lasts the patient's true vitals drift
        # by the configured rates — Kussmaul breathing
        # pushing the respiratory rate up fastest,
        # dehydration pushing the heart rate up and the
        # systolic pressure down — a real metabolic
        # emergency, not a sensor error — held in
        # ``diabetic_ketoacidosis_drift`` per vital, in
        # that vital's own units. Once fluids and insulin
        # close the anion gap the drift shrinks back
        # toward zero at the recovery rate, the patient
        # stabilising on treatment. Only vitals with a
        # non-zero drift are listed. The drift feeds the
        # alarms and the NEWS2 score exactly like the
        # status-epilepticus drift does, and it is cleared
        # on a new admission. There is no device to gate
        # on — any patient can develop ketoacidosis — so
        # it drifts whoever the event targets.
        self.diabetic_ketoacidosis_until = None
        self.diabetic_ketoacidosis_cfg = None
        self.diabetic_ketoacidosis_drift = {}
        # Thyroid storm: excess thyroid hormone drives a
        # hypermetabolic crisis until
        # ``thyroid_storm_until`` (elapsed seconds), with
        # ``thyroid_storm_cfg`` carrying the drift rates
        # and the recovery rate. While it lasts the
        # patient's true vitals drift by the configured
        # rates — the heart rate climbing fastest, the
        # temperature, systolic pressure, and respiratory
        # rate climbing, the saturation slipping — a real
        # endocrine emergency, not a sensor error — held
        # in ``thyroid_storm_drift`` per vital, in that
        # vital's own units. Once beta blockade and
        # antithyroid treatment bring the storm under
        # control the drift shrinks back toward zero at
        # the recovery rate, the patient stabilising on
        # treatment. Only vitals with a non-zero drift
        # are listed. The drift feeds the alarms and the
        # NEWS2 score exactly like the
        # diabetic-ketoacidosis drift does, and it is
        # cleared on a new admission. There is no device
        # to gate on — any patient can go into thyroid
        # storm — so it drifts whoever the event targets.
        self.thyroid_storm_until = None
        self.thyroid_storm_cfg = None
        self.thyroid_storm_drift = {}
        # Malignant hyperthermia: a triggering
        # anaesthetic drives a hypermetabolic crisis until
        # ``malignant_hyperthermia_until`` (elapsed seconds), with
        # ``malignant_hyperthermia_cfg`` carrying the drift rates
        # and the recovery rate. While it lasts the
        # patient's true vitals drift by the configured
        # rates — the temperature climbing fastest of
        # any kind, the heart rate, systolic pressure,
        # and respiratory rate climbing, the saturation
        # slipping — a real crisis, not a sensor error — held
        # in ``malignant_hyperthermia_drift`` per vital, in that
        # vital's own units. Once dantrolene and
        # cooling treat the crisis the drift shrinks
        # back toward zero at
        # the recovery rate, the patient stabilising on
        # treatment. Only vitals with a non-zero drift
        # are listed. The drift feeds the alarms and the
        # NEWS2 score exactly like the
        # diabetic-ketoacidosis drift does, and it is
        # cleared on a new admission. There is no device
        # to gate on — any patient can develop it — so
        # it drifts whoever the event targets.
        self.malignant_hyperthermia_until = None
        self.malignant_hyperthermia_cfg = None
        self.malignant_hyperthermia_drift = {}
        # Tension pneumothorax: a pleural
        # air leak collapses the lung until
        # ``tension_pneumothorax_until`` (elapsed seconds), with
        # ``tension_pneumothorax_cfg`` carrying the drift rates
        # and the recovery rate. While it lasts the
        # patient's true vitals drift by the configured
        # rates — the respiratory rate climbing fastest
        # of any kind, the heart rate climbing, the
        # saturation, systolic pressure, and temperature
        # falling — a real collapse, not a sensor error — held
        # in ``tension_pneumothorax_drift`` per vital, in that
        # vital's own units. Once needle decompression
        # and chest drainage relieve the tension the
        # drift shrinks back toward zero at the
        # recovery rate, the patient stabilising on
        # treatment. Only vitals with a non-zero drift
        # are listed. The drift feeds the alarms and the
        # NEWS2 score exactly like the
        # malignant-hyperthermia drift does, and it is
        # cleared on a new admission. There is no device
        # to gate on — any patient can develop it — so
        # it drifts whoever the event targets.
        self.tension_pneumothorax_until = None
        self.tension_pneumothorax_cfg = None
        self.tension_pneumothorax_drift = {}
        # Adrenal crisis: cortisol deficiency leaves
        # vascular tone and volume unsupported until
        # ``adrenal_crisis_until`` (elapsed seconds), with
        # ``adrenal_crisis_cfg`` carrying the drift rates
        # and the recovery rate. While it lasts the
        # patient's true vitals drift by the configured
        # rates — the systolic pressure falling fastest
        # of any kind, the heart rate, respiratory rate,
        # and temperature climbing, the saturation
        # slipping — a real collapse, not a sensor error — held
        # in ``adrenal_crisis_drift`` per vital, in that
        # vital's own units. Once stress-dose
        # hydrocortisone and fluids treat the crisis the
        # drift shrinks back toward zero at the
        # recovery rate, the patient stabilising on
        # treatment. Only vitals with a non-zero drift
        # are listed. The drift feeds the alarms and the
        # NEWS2 score exactly like the
        # tension-pneumothorax drift does, and it is
        # cleared on a new admission. There is no device
        # to gate on — any patient can develop it — so
        # it drifts whoever the event targets.
        self.adrenal_crisis_until = None
        self.adrenal_crisis_cfg = None
        self.adrenal_crisis_drift = {}
        # Cardiogenic shock: a failing heart can no
        # longer maintain cardiac output until
        # ``cardiogenic_shock_until`` (elapsed seconds),
        # with ``cardiogenic_shock_cfg`` carrying the
        # drift rates and the recovery rate. While it
        # lasts the patient's true vitals drift by the
        # configured rates — the systolic pressure
        # falling, the heart rate and respiratory rate
        # climbing to compensate, the saturation
        # falling as the lungs congest, the temperature
        # falling as the peripheries shut down cool and
        # clammy — a real pump failure, not a sensor
        # error — held in ``cardiogenic_shock_drift``
        # per vital, in that vital's own units. Once
        # inotrope support and reperfusion stabilise
        # the pump the drift shrinks back toward zero
        # at the recovery rate, the patient stabilising
        # on treatment. Only vitals with a non-zero
        # drift are listed. The drift feeds the alarms
        # and the NEWS2 score exactly like the
        # adrenal-crisis drift does, and it is
        # cleared on a new admission. There is no device
        # to gate on — any patient can develop it — so
        # it drifts whoever the event targets.
        self.cardiogenic_shock_until = None
        self.cardiogenic_shock_cfg = None
        self.cardiogenic_shock_drift = {}
        # Pericardial tamponade: fluid in the
        # pericardial sac compresses the heart and
        # stops it filling until
        # ``pericardial_tamponade_until`` (elapsed
        # seconds), with ``pericardial_tamponade_cfg``
        # carrying the drift rates and the recovery
        # rate. While it lasts the patient's true
        # vitals drift by the configured rates — the
        # systolic pressure falling as stroke volume
        # drops, the heart rate and respiratory rate
        # climbing to compensate, the saturation
        # falling as output fails, the temperature
        # falling as the peripheries shut down — a real
        # filling failure, not a sensor error — held in
        # ``pericardial_tamponade_drift`` per vital, in
        # that vital's own units. Once
        # pericardiocentesis drains the sac the drift
        # shrinks back toward zero at the recovery
        # rate, the patient stabilising on treatment.
        # Only vitals with a non-zero drift are listed.
        # The drift feeds the alarms and the NEWS2 score
        # exactly like the cardiogenic-shock drift
        # does, and it is cleared on a new admission.
        # There is no device to gate on — any patient
        # can develop it — so it drifts whoever the
        # event targets.
        self.pericardial_tamponade_until = None
        self.pericardial_tamponade_cfg = None
        self.pericardial_tamponade_drift = {}
        # Asthma exacerbation: narrowed, inflamed
        # airways obstruct airflow until
        # ``asthma_exacerbation_until`` (elapsed
        # seconds), with ``asthma_exacerbation_cfg``
        # carrying the drift rates and the recovery
        # rate. While it lasts the patient's true
        # vitals drift by the configured rates — the
        # respiratory rate climbing fastest of any
        # kind as the patient works to move air, the
        # saturation falling, the heart rate and
        # systolic pressure climbing, the temperature
        # edging up — a real airflow obstruction, not
        # a sensor error — held in
        # ``asthma_exacerbation_drift`` per vital, in
        # that vital's own units. Once
        # bronchodilators and steroids open the
        # airways the drift shrinks back toward zero
        # at the recovery rate, the patient
        # stabilising on treatment. Only vitals with
        # a non-zero drift are listed. The drift
        # feeds the alarms and the NEWS2 score exactly
        # like the pericardial-tamponade drift does,
        # and it is cleared on a new admission. There
        # is no device to gate on — any patient can
        # develop it — so it drifts whoever the event
        # targets.
        self.asthma_exacerbation_until = None
        self.asthma_exacerbation_cfg = None
        self.asthma_exacerbation_drift = {}
        # Myocardial infarction: a blocked coronary
        # artery starves the heart muscle until
        # ``myocardial_infarction_until`` (elapsed
        # seconds), with ``myocardial_infarction_cfg``
        # carrying the drift rates and the recovery
        # rate. While it lasts the patient's true
        # vitals drift by the configured rates — the
        # respiratory rate climbing as pain and
        # congestion build, the saturation falling,
        # the heart rate climbing to compensate, the
        # systolic pressure falling, the temperature
        # climbing — a real infarction, not
        # a sensor error — held in
        # ``myocardial_infarction_drift`` per vital, in
        # that vital's own units. Once
        # reperfusion therapy settles it
        # the drift shrinks back toward zero
        # at the recovery rate, the patient
        # stabilising on treatment. Only vitals with
        # a non-zero drift are listed. The drift
        # feeds the alarms and the NEWS2 score exactly
        # like the asthma-exacerbation drift does,
        # and it is cleared on a new admission. There
        # is no device to gate on — any patient can
        # develop it — so it drifts whoever the event
        # targets.
        self.myocardial_infarction_until = None
        self.myocardial_infarction_cfg = None
        self.myocardial_infarction_drift = {}
        # Aortic dissection: an intimal tear splits
        # the aortic wall and the false lumen expands
        # until ``aortic_dissection_until`` (elapsed
        # seconds), with ``aortic_dissection_cfg``
        # carrying the drift rates and the recovery
        # rate. While it lasts the patient's true
        # vitals drift by the configured rates — the
        # respiratory rate climbing with the tearing
        # pain, the saturation falling, the heart
        # rate climbing to compensate, the systolic
        # pressure falling as the false lumen steals
        # flow, the temperature climbing — a real
        # dissection, not a sensor error — held in
        # ``aortic_dissection_drift`` per vital, in
        # that vital's own units. Once impulse control
        # and repair settle it the drift shrinks back
        # toward zero at the recovery rate, the
        # patient stabilising on treatment. Only
        # vitals with a non-zero drift are listed. The
        # drift feeds the alarms and the NEWS2 score
        # exactly like the myocardial-infarction drift
        # does, and it is cleared on a new admission.
        # There is no device to gate on — any patient
        # can develop it — so it drifts whoever the
        # event targets.
        self.aortic_dissection_until = None
        self.aortic_dissection_cfg = None
        self.aortic_dissection_drift = {}
        # Carbon monoxide poisoning: carbon monoxide
        # binds haemoglobin and starves the tissues
        # until ``carbon_monoxide_poisoning_until``
        # (elapsed seconds), with
        # ``carbon_monoxide_poisoning_cfg`` carrying
        # the drift rates and the recovery rate.
        # While it lasts the patient's true vitals
        # drift by the configured rates — heart and
        # respiratory rates climbing, systolic and
        # diastolic pressures falling, temperature
        # climbing — while the reported saturation
        # stays falsely reassuring, because a pulse
        # oximeter cannot tell carboxyhaemoglobin
        # from oxyhaemoglobin; the shipped scenario
        # therefore drifts no ``spo2`` at all. Held
        # in ``carbon_monoxide_poisoning_drift`` per
        # vital. Once removal from the source and
        # high-flow oxygen settle it the drift
        # shrinks back toward zero at the recovery
        # rate. Only vitals with a non-zero drift
        # are listed. The drift feeds the alarms and
        # the NEWS2 score like the aortic-dissection
        # drift, and it is cleared on a new
        # admission. No device gates it.
        self.carbon_monoxide_poisoning_until = None
        self.carbon_monoxide_poisoning_cfg = None
        self.carbon_monoxide_poisoning_drift = {}
        # Bacterial meningitis: bacteria inflame
        # the meninges until
        # ``bacterial_meningitis_until`` (elapsed
        # seconds), with
        # ``bacterial_meningitis_cfg`` carrying
        # the drift rates and the recovery rate.
        # While it lasts the patient's true vitals
        # drift by the configured rates —
        # temperature, heart rate, and respiratory
        # rate climbing as the fever mounts and
        # the infection spills toward sepsis,
        # saturation and systolic and diastolic
        # pressures falling — a real infection,
        # not a sensor error. Held in
        # ``bacterial_meningitis_drift`` per
        # vital. Once antibiotics and supportive
        # care settle it the drift shrinks back
        # toward zero at the recovery rate. Only
        # vitals with a non-zero drift are listed.
        # The drift feeds the alarms and the NEWS2
        # score like the carbon-monoxide-poisoning
        # drift, and it is cleared on a new
        # admission. No device gates it.
        self.bacterial_meningitis_until = None
        self.bacterial_meningitis_cfg = None
        self.bacterial_meningitis_drift = {}
        # Acute pancreatitis: pancreatic enzymes inflame
        # the pancreas until
        # ``acute_pancreatitis_until`` (elapsed
        # seconds), with
        # ``acute_pancreatitis_cfg`` carrying
        # the drift rates and the recovery rate.
        # While it lasts the patient's true vitals
        # drift by the configured rates —
        # temperature, heart rate, and respiratory
        # rate climbing as the inflammation mounts and
        # the systemic inflammation builds,
        # saturation and systolic and diastolic
        # pressures falling — a real inflammation,
        # not a sensor error. Held in
        # ``acute_pancreatitis_drift`` per
        # vital. Once antibiotics, fluids and
        # supportive care settle it the drift shrinks back
        # toward zero at the recovery rate. Only
        # vitals with a non-zero drift are listed.
        # The drift feeds the alarms and the NEWS2
        # score like the carbon-monoxide-poisoning
        # drift, and it is cleared on a new
        # admission. No device gates it.
        self.acute_pancreatitis_until = None
        self.acute_pancreatitis_cfg = None
        self.acute_pancreatitis_drift = {}
        # Acute appendicitis: a blocked appendiceal lumen inflames
        # the appendix until
        # ``acute_appendicitis_until`` (elapsed
        # seconds), with
        # ``acute_appendicitis_cfg`` carrying
        # the drift rates and the recovery rate.
        # While it lasts the patient's true vitals
        # drift by the configured rates —
        # temperature, heart rate, and respiratory
        # rate climbing as the inflammation mounts and
        # the systemic inflammation builds,
        # saturation and systolic and diastolic
        # pressures falling — a real inflammation,
        # not a sensor error. Held in
        # ``acute_appendicitis_drift`` per
        # vital. Once antibiotics, fluids and
        # surgical care settle it the drift shrinks back
        # toward zero at the recovery rate. Only
        # vitals with a non-zero drift are listed.
        # The drift feeds the alarms and the NEWS2
        # score like the carbon-monoxide-poisoning
        # drift, and it is cleared on a new
        # admission. No device gates it.
        self.acute_appendicitis_until = None
        self.acute_appendicitis_cfg = None
        self.acute_appendicitis_drift = {}
        # Acute diverticulitis: infected colonic
        # diverticula inflame the bowel wall until
        # ``acute_diverticulitis_until`` (elapsed
        # seconds), with
        # ``acute_diverticulitis_cfg`` carrying the
        # drift rates and the recovery rate. While it
        # lasts the patient's true vitals drift by
        # the configured rates — temperature, heart
        # rate, and respiratory rate climbing as the
        # inflammation mounts and the systemic
        # inflammation builds, saturation and
        # systolic and diastolic pressures falling —
        # a real inflammation, not a sensor error.
        # Held in ``acute_diverticulitis_drift`` per
        # vital. Once antibiotics, fluids and bowel
        # rest settle it the drift shrinks back
        # toward zero at the recovery rate. Only
        # vitals with a non-zero drift are listed.
        # The drift feeds the alarms and the NEWS2
        # score like the acute-appendicitis drift,
        # and it is cleared on a new admission. No
        # device gates it.
        self.acute_diverticulitis_until = None
        self.acute_diverticulitis_cfg = None
        self.acute_diverticulitis_drift = {}
        # Pyelonephritis: bacteria ascend the
        # urinary tract and infect the kidney and
        # renal pelvis until ``pyelonephritis_until``
        # (elapsed seconds), with
        # ``pyelonephritis_cfg`` carrying the drift
        # rates and the recovery rate. While it
        # lasts the patient's true vitals drift by
        # the configured rates — temperature, heart
        # rate, and respiratory rate climbing as
        # the fever mounts, saturation and systolic
        # and diastolic pressures falling — a real
        # infection, not a sensor error. Held in
        # ``pyelonephritis_drift`` per vital. Once
        # antibiotics and fluids settle it the drift
        # shrinks back toward zero at the recovery
        # rate. Only vitals with a non-zero drift
        # are listed. The drift feeds the alarms
        # and the NEWS2 score like the
        # acute-diverticulitis drift, and it is
        # cleared on a new admission. No device
        # gates it.
        self.pyelonephritis_until = None
        self.pyelonephritis_cfg = None
        self.pyelonephritis_drift = {}
        # Acute pneumonia: infection consolidates
        # lung tissue and impairs gas exchange
        # until ``acute_pneumonia_until`` (elapsed
        # seconds), with ``acute_pneumonia_cfg``
        # carrying the drift rates and the
        # recovery rate. While it lasts the
        # patient's true vitals drift by the
        # configured rates — respiratory rate,
        # temperature, and heart rate climbing as
        # alveoli fill and the fever mounts,
        # saturation and systolic and diastolic
        # pressures falling — a real infection,
        # not a sensor error. Held in
        # ``acute_pneumonia_drift`` per vital.
        # Once antibiotics and oxygen settle it
        # the drift shrinks back toward zero at
        # the recovery rate. Only vitals with a
        # non-zero drift are listed. The drift
        # feeds the alarms and the NEWS2 score
        # like the pyelonephritis drift, and it
        # is cleared on a new admission. No
        # device gates it.
        self.acute_pneumonia_until = None
        self.acute_pneumonia_cfg = None
        self.acute_pneumonia_drift = {}
        # COPD exacerbation: inflamed, narrowed
        # airways and air trapping worsen
        # ventilation until
        # ``copd_exacerbation_until`` (elapsed
        # seconds), with ``copd_exacerbation_cfg``
        # carrying the drift rates and the
        # recovery rate. While it lasts the
        # patient's true vitals drift by the
        # configured rates — respiratory rate,
        # heart rate, systolic and diastolic
        # pressures, and temperature climbing,
        # saturation falling as gas exchange
        # fails — a real flare, not a sensor
        # error. Held in
        # ``copd_exacerbation_drift`` per vital.
        # Once bronchodilators, steroids, and
        # controlled oxygen settle it the drift
        # shrinks back toward zero at the
        # recovery rate. Only vitals with a
        # non-zero drift are listed. The drift
        # feeds the alarms and the NEWS2 score
        # like the acute-pneumonia drift, and it
        # is cleared on a new admission. No
        # device gates it.
        self.copd_exacerbation_until = None
        self.copd_exacerbation_cfg = None
        self.copd_exacerbation_drift = {}
        # acute heart failure: a failing left ventricle floods the lungs with pulmonary oedema until
        # ``acute_heart_failure_until`` (elapsed
        # seconds), with ``acute_heart_failure_cfg``
        # carrying the drift rates and the
        # recovery rate. While it lasts the
        # patient's true vitals drift by the
        # configured rates — respiratory rate,
        # heart rate, systolic and diastolic
        # pressures, and temperature climbing,
        # saturation falling as gas exchange
        # fails — a real decompensation, not a sensor
        # error. Held in
        # ``acute_heart_failure_drift`` per vital.
        # Once diuretics, vasodilators, and oxygen settle it the drift
        # shrinks back toward zero at the
        # recovery rate. Only vitals with a
        # non-zero drift are listed. The drift
        # feeds the alarms and the NEWS2 score
        # like the COPD-exacerbation drift, and it
        # is cleared on a new admission. No
        # device gates it.
        self.acute_heart_failure_until = None
        self.acute_heart_failure_cfg = None
        self.acute_heart_failure_drift = {}
        # alcohol withdrawal: abrupt abstinence
        # unleashes a sympathetic surge until
        # ``alcohol_withdrawal_until`` (elapsed
        # seconds), with ``alcohol_withdrawal_cfg``
        # carrying the drift rates and the
        # recovery rate. While it lasts the
        # patient's true vitals drift by the
        # configured rates — heart rate,
        # systolic and diastolic pressures,
        # respiratory rate, and temperature
        # climbing, saturation slipping — a
        # real decompensation, not a sensor
        # error. Held in
        # ``alcohol_withdrawal_drift`` per vital.
        # Once benzodiazepines and supportive care settle it the drift
        # shrinks back toward zero at the
        # recovery rate. Only vitals with a
        # non-zero drift are listed. The drift
        # feeds the alarms and the NEWS2 score
        # like the acute-heart-failure drift, and it
        # is cleared on a new admission. No
        # device gates it.
        self.alcohol_withdrawal_until = None
        self.alcohol_withdrawal_cfg = None
        self.alcohol_withdrawal_drift = {}
        # bowel obstruction: a blocked bowel traps
        # fluid and gas and vomiting and third-space
        # losses drain the circulation until
        # ``bowel_obstruction_until`` (elapsed
        # seconds), with ``bowel_obstruction_cfg``
        # carrying the drift rates and the
        # recovery rate. While it lasts the
        # patient's true vitals drift by the
        # configured rates — heart rate,
        # respiratory rate, and temperature
        # climbing, systolic and diastolic
        # pressures and saturation falling — a
        # real decompensation, not a sensor
        # error. Held in
        # ``bowel_obstruction_drift`` per vital.
        # Once nasogastric decompression, IV
        # fluids, and surgery settle it the drift
        # shrinks back toward zero at the
        # recovery rate. Only vitals with a
        # non-zero drift are listed. The drift
        # feeds the alarms and the NEWS2 score
        # like the alcohol-withdrawal drift, and it
        # is cleared on a new admission. No
        # device gates it.
        self.bowel_obstruction_until = None
        self.bowel_obstruction_cfg = None
        self.bowel_obstruction_drift = {}
        # acute kidney injury: failing kidneys stop
        # clearing fluid, acid, and potassium until
        # ``acute_kidney_injury_until`` (elapsed
        # seconds), with ``acute_kidney_injury_cfg``
        # carrying the drift rates and the recovery
        # rate. While it lasts the patient's true
        # vitals drift by the configured rates —
        # heart rate, respiratory rate, systolic and
        # diastolic pressures, and temperature
        # climbing, saturation falling — a real
        # decompensation, not a sensor error. Held in
        # ``acute_kidney_injury_drift`` per vital.
        # Once fluids, stopping nephrotoxic drugs,
        # and treating the cause settle it the drift
        # shrinks back toward zero at the recovery
        # rate. Only vitals with a non-zero drift are
        # listed. The drift feeds the alarms and the
        # NEWS2 score like the bowel-obstruction
        # drift, and it is cleared on a new admission.
        # No device gates it.
        self.acute_kidney_injury_until = None
        self.acute_kidney_injury_cfg = None
        self.acute_kidney_injury_drift = {}
        # acute_liver_failure: the failing liver stops clearing
        # toxins, ammonia, and lactate until
        # ``acute_liver_failure_until`` (elapsed
        # seconds), with ``acute_liver_failure_cfg``
        # carrying the drift rates and the recovery
        # rate. While it lasts the patient's true
        # vitals drift by the configured rates —
        # heart rate, respiratory rate, and temperature
        # climbing, systolic and diastolic pressures
        # and saturation falling — a real
        # decompensation, not a sensor error. Held in
        # ``acute_liver_failure_drift`` per vital.
        # Once liver support, correcting
        # electrolytes, and treating the cause settle
        # it the drift shrinks back toward zero at
        # the recovery rate. Only vitals with a
        # non-zero drift are listed. The drift feeds
        # the alarms and the NEWS2 score like the
        # acute-kidney-injury drift, and it is
        # cleared on a new admission. No device
        # gates it.
        self.acute_liver_failure_until = None
        self.acute_liver_failure_cfg = None
        self.acute_liver_failure_drift = {}
        # necrotizing_fasciitis: infection destroys fascia
        # and soft tissue and releases toxins until
        # ``necrotizing_fasciitis_until`` (elapsed
        # seconds), with ``necrotizing_fasciitis_cfg``
        # carrying the drift rates and the recovery
        # rate. While it lasts the patient's true
        # vitals drift by the configured rates —
        # heart rate, respiratory rate, and temperature
        # climbing, systolic and diastolic pressures
        # and saturation falling — a real
        # decompensation, not a sensor error. Held in
        # ``necrotizing_fasciitis_drift`` per vital.
        # Once urgent surgical debridement,
        # broad-spectrum antibiotics, and fluids settle
        # it the drift shrinks back toward zero at
        # the recovery rate. Only vitals with a
        # non-zero drift are listed. The drift feeds
        # the alarms and the NEWS2 score like the
        # acute-kidney-injury drift, and it is
        # cleared on a new admission. No device
        # gates it.
        self.necrotizing_fasciitis_until = None
        self.necrotizing_fasciitis_cfg = None
        self.necrotizing_fasciitis_drift = {}
        # toxic_shock_syndrome: toxins flood the circulation
        # and dilate vessels until
        # ``toxic_shock_syndrome_until`` (elapsed
        # seconds), with ``toxic_shock_syndrome_cfg``
        # carrying the drift rates and the recovery
        # rate. While it lasts the patient's true
        # vitals drift by the configured rates —
        # heart rate, respiratory rate, and temperature
        # climbing, systolic and diastolic pressures
        # and saturation falling — a real
        # decompensation, not a sensor error. Held in
        # ``toxic_shock_syndrome_drift`` per vital.
        # Once source control and clindamycin,
        # antibiotics, fluids, and vasopressors settle
        # it the drift shrinks back toward zero at
        # the recovery rate. Only vitals with a
        # non-zero drift are listed. The drift feeds
        # the alarms and the NEWS2 score like the
        # acute-kidney-injury drift, and it is
        # cleared on a new admission. No device
        # gates it.
        self.toxic_shock_syndrome_until = None
        self.toxic_shock_syndrome_cfg = None
        self.toxic_shock_syndrome_drift = {}
        # myxedema_coma: severe hypothyroidism
        # slows metabolism and blunts ventilatory
        # drive until ``myxedema_coma_until``
        # (elapsed seconds), with
        # ``myxedema_coma_cfg`` carrying the drift
        # rates and the recovery rate. While it
        # lasts the patient's true vitals drift
        # by the configured rates — heart rate,
        # respiratory rate, temperature, systolic
        # and diastolic pressures, and saturation
        # all falling — a real decompensation,
        # not a sensor error. Held in
        # ``myxedema_coma_drift`` per vital. Once
        # levothyroxine, hydrocortisone, passive
        # rewarming, and ventilatory support
        # settle it the drift shrinks back toward
        # zero at the recovery rate. Only vitals
        # with a non-zero drift are listed. The
        # drift feeds the alarms and the NEWS2
        # score like the toxic-shock-syndrome
        # drift, and it is cleared on a new
        # admission. No device gates it.
        self.myxedema_coma_until = None
        self.myxedema_coma_cfg = None
        self.myxedema_coma_drift = {}
        # acute_respiratory_distress_syndrome:
        # inflamed, fluid-filled alveoli impair
        # gas exchange until
        # ``acute_respiratory_distress_syndrome_until``
        # (elapsed seconds), with
        # ``acute_respiratory_distress_syndrome_cfg``
        # carrying the drift rates and the
        # recovery rate. While it lasts the
        # patient's true vitals drift by the
        # configured rates — respiratory rate,
        # heart rate, and temperature climbing,
        # saturation and systolic and diastolic
        # pressures falling — a real
        # decompensation, not a sensor error.
        # Held in ``acute_respiratory_distress_syndrome_drift``
        # per vital. Once lung-protective
        # ventilation, PEEP, prone positioning,
        # and treating the underlying cause
        # settle it the drift shrinks back toward
        # zero at the recovery rate. Only vitals
        # with a non-zero drift are listed. The
        # drift feeds the alarms and the NEWS2
        # score like the myxedema-coma drift,
        # and it is cleared on a new admission.
        # No device gates it.
        self.acute_respiratory_distress_syndrome_until = None
        self.acute_respiratory_distress_syndrome_cfg = None
        self.acute_respiratory_distress_syndrome_drift = {}
        # hypertensive_emergency:
        # blood pressure surges past the limits
        # of autoregulation until
        # ``hypertensive_emergency_until``
        # (elapsed seconds), with
        # ``hypertensive_emergency_cfg``
        # carrying the drift rates and the
        # recovery rate. While it lasts the
        # patient's true vitals drift by the
        # configured rates — systolic and
        # diastolic pressures, heart and
        # respiratory rates, and temperature
        # climbing, saturation falling — a real
        # decompensation, not a sensor error.
        # Held in ``hypertensive_emergency_drift``
        # per vital. Once a controlled IV
        # antihypertensive infusion, arterial-line
        # monitoring, and treating the cause
        # settle it the drift shrinks back toward
        # zero at the recovery rate. Only vitals
        # with a non-zero drift are listed. The
        # drift feeds the alarms and the NEWS2
        # score like the acute-respiratory-distress drift,
        # and it is cleared on a new admission.
        # No device gates it.
        self.hypertensive_emergency_until = None
        self.hypertensive_emergency_cfg = None
        self.hypertensive_emergency_drift = {}
        # neuroleptic_malignant_syndrome:
        # dopamine blockade sets off lead-pipe
        # rigidity and autonomic instability
        # until
        # ``neuroleptic_malignant_syndrome_until``
        # (elapsed seconds), with
        # ``neuroleptic_malignant_syndrome_cfg``
        # carrying the drift rates and the
        # recovery rate. While it lasts the
        # patient's true vitals drift by the
        # configured rates — temperature, heart
        # and respiratory rates, and systolic
        # and diastolic pressures climbing,
        # saturation falling — a real
        # decompensation, not a sensor error.
        # Held in
        # ``neuroleptic_malignant_syndrome_drift``
        # per vital. Once stopping the dopamine
        # antagonist, benzodiazepines, active
        # cooling, and supportive care settle
        # it the drift shrinks back toward zero
        # at the recovery rate. Only vitals with
        # a non-zero drift are listed. The drift
        # feeds the alarms and the NEWS2 score
        # like the hypertensive-emergency drift,
        # and it is cleared on a new admission.
        # No device gates it.
        self.neuroleptic_malignant_syndrome_until = None
        self.neuroleptic_malignant_syndrome_cfg = None
        self.neuroleptic_malignant_syndrome_drift = {}
        # acute_mesenteric_ischemia:
        # a mesenteric arterial occlusion
        # starves the bowel of blood until
        # ``acute_mesenteric_ischemia_until``
        # (elapsed seconds), with
        # ``acute_mesenteric_ischemia_cfg``
        # carrying the drift rates and the
        # recovery rate. While it lasts the
        # patient's true vitals drift by the
        # configured rates — heart and
        # respiratory rates and temperature
        # climbing, systolic and diastolic
        # pressures and saturation falling —
        # a real decompensation, not a
        # sensor error. Held in
        # ``acute_mesenteric_ischemia_drift``
        # per vital. Once anticoagulation,
        # IV fluids, broad-spectrum
        # antibiotics, and urgent
        # revascularisation restore perfusion
        # the drift shrinks back toward zero
        # at the recovery rate. Only vitals
        # with a non-zero drift are listed.
        # The drift feeds the alarms and the
        # NEWS2 score like the
        # neuroleptic-malignant-syndrome
        # drift, and it is cleared on a new
        # admission. No device gates it.
        # hemolytic_transfusion_reaction:
        # an incompatible transfusion
        # destroys transfused red cells until
        # ``hemolytic_transfusion_reaction_until``
        # (elapsed seconds), with
        # ``hemolytic_transfusion_reaction_cfg``
        # carrying the drift rates and the
        # recovery rate. While it lasts the
        # patient's true vitals drift by the
        # configured rates — heart and
        # respiratory rates and temperature
        # climbing, systolic and diastolic
        # pressures and saturation falling —
        # a real decompensation, not a
        # sensor error. Held in
        # ``hemolytic_transfusion_reaction_drift``
        # per vital. Once stopping the transfusion,
        # IV fluids, and
        # supportive care halt the hemolysis
        # the drift shrinks back toward zero
        # at the recovery rate. Only vitals
        # with a non-zero drift are listed.
        # The drift feeds the alarms and the
        # NEWS2 score like the
        # neuroleptic-malignant-syndrome
        # drift, and it is cleared on a new
        # admission. No device gates it.
        self.hemolytic_transfusion_reaction_until = None
        self.hemolytic_transfusion_reaction_cfg = None
        self.hemolytic_transfusion_reaction_drift = {}
        self.acute_mesenteric_ischemia_until = None
        self.acute_mesenteric_ischemia_cfg = None
        self.acute_mesenteric_ischemia_drift = {}
        # acute_cholangitis:
        # an infected bile-duct blockage
        # traps infected bile under pressure until
        # ``acute_cholangitis_until``
        # (elapsed seconds), with
        # ``acute_cholangitis_cfg``
        # carrying the drift rates and the
        # recovery rate. While it lasts the
        # patient's true vitals drift by the
        # configured rates — heart and
        # respiratory rates and temperature
        # climbing, systolic and diastolic
        # pressures and saturation falling —
        # a real decompensation, not a
        # sensor error. Held in
        # ``acute_cholangitis_drift``
        # per vital. Once IV fluids,
        # IV fluids, broad-spectrum
        # antibiotics, and urgent
        # urgent biliary drainage relieve the obstruction
        # the drift shrinks back toward zero
        # at the recovery rate. Only vitals
        # with a non-zero drift are listed.
        # The drift feeds the alarms and the
        # NEWS2 score like the
        # neuroleptic-malignant-syndrome
        # drift, and it is cleared on a new
        # admission. No device gates it.
        self.acute_cholangitis_until = None
        self.acute_cholangitis_cfg = None
        self.acute_cholangitis_drift = {}
        # rhabdomyolysis: broken-down muscle releases
        # myoglobin, potassium, and acid until
        # ``rhabdomyolysis_until`` (elapsed
        # seconds), with ``rhabdomyolysis_cfg``
        # carrying the drift rates and the recovery
        # rate. While it lasts the patient's true
        # vitals drift by the configured rates —
        # heart rate, respiratory rate, and temperature
        # climbing, systolic and diastolic pressures
        # and saturation falling — a real
        # decompensation, not a sensor error. Held in
        # ``rhabdomyolysis_drift`` per vital.
        # Once aggressive IV fluids, correcting
        # electrolytes, and treating the cause settle
        # it the drift shrinks back toward zero at
        # the recovery rate. Only vitals with a
        # non-zero drift are listed. The drift feeds
        # the alarms and the NEWS2 score like the
        # acute-kidney-injury drift, and it is
        # cleared on a new admission. No device
        # gates it.
        self.rhabdomyolysis_until = None
        self.rhabdomyolysis_cfg = None
        self.rhabdomyolysis_drift = {}
        # Acute cholecystitis: an obstructed cystic duct inflames
        # the gallbladder until
        # ``acute_cholecystitis_until`` (elapsed
        # seconds), with
        # ``acute_cholecystitis_cfg`` carrying
        # the drift rates and the recovery rate.
        # While it lasts the patient's true vitals
        # drift by the configured rates —
        # temperature, heart rate, and respiratory
        # rate climbing as the inflammation mounts and
        # the systemic inflammation builds,
        # saturation and systolic and diastolic
        # pressures falling — a real inflammation,
        # not a sensor error. Held in
        # ``acute_cholecystitis_drift`` per
        # vital. Once antibiotics, fluids and
        # supportive care settle it the drift shrinks back
        # toward zero at the recovery rate. Only
        # vitals with a non-zero drift are listed.
        # The drift feeds the alarms and the NEWS2
        # score like the carbon-monoxide-poisoning
        # drift, and it is cleared on a new
        # admission. No device gates it.
        self.acute_cholecystitis_until = None
        self.acute_cholecystitis_cfg = None
        self.acute_cholecystitis_drift = {}
        # Serotonin syndrome: excess serotonergic
        # activity drives hyperthermia until
        # ``serotonin_syndrome_until`` (elapsed
        # seconds), with ``serotonin_syndrome_cfg``
        # carrying the drift rates and the recovery
        # rate. While it lasts the patient's true
        # vitals drift by the configured rates — the
        # respiratory rate climbing as the
        # patient struggles to shed heat, the
        # saturation falling, the heart rate and
        # systolic pressure climbing, the temperature
        # climbing — a real hyperthermia, not
        # a sensor error — held in
        # ``serotonin_syndrome_drift`` per vital, in
        # that vital's own units. Once
        # benzodiazepines and cooling settle it
        # the drift shrinks back toward zero
        # at the recovery rate, the patient
        # stabilising on treatment. Only vitals with
        # a non-zero drift are listed. The drift
        # feeds the alarms and the NEWS2 score exactly
        # like the asthma-exacerbation drift does,
        # and it is cleared on a new admission. There
        # is no device to gate on — any patient can
        # develop it — so it drifts whoever the event
        # targets.
        self.serotonin_syndrome_until = None
        self.serotonin_syndrome_cfg = None
        self.serotonin_syndrome_drift = {}
        self.seq = 0
        # False until the ward admits this bed (scenario timeline); an
        # unadmitted bed emits no readings at all.
        self.admitted = True
        self.offline_until = None
        self.stale_until = None
        self.alarm_until = None
        self.last_reading = None
        self.alarm_history = deque(maxlen=MAX_ALARM_HISTORY)
        # Every NEWS2 score this stay, in tick order, as
        # {"t": seconds, "score": int, "risk": str, "red_score": bool,
        # "spo2_scale": 1|2, "components": {parameter: points, ...},
        # "consciousness": level}. One entry per fresh reading — a
        # stale tick repeats the previous score, so it records
        # nothing — capped at MAX_NEWS2_HISTORY, oldest first out.
        self.news2_history = deque(maxlen=MAX_NEWS2_HISTORY)
        self.total_raised = 0
        self._active_alarms = set()
        # Bed turnover: after a discharge the bed is cleaning until
        # ``cleaning_until`` (elapsed seconds), then available again.
        # ``turnovers`` counts discharges; ``total_cleaning_s`` is the
        # total time this bed has spent being cleaned.
        self.cleaning_until = None
        self.turnovers = 0
        self.total_cleaning_s = 0.0
        # A discharge ordered while every cleaning slot is busy does
        # not start cleaning at once: the patient stays in the bed
        # (still monitored) until a slot frees up. ``pending_since``
        # is when the discharge was first attempted — the expected
        # discharge time — so the delay is measurable; the totals
        # below accumulate it across discharges.
        self.awaiting_cleaning = False
        self.pending_since = None
        self.discharge_delays = 0
        self.total_discharge_delay_s = 0.0
        # Alarms raised by the most recent tick; the ward reads this to
        # hand them to the staffing model for acknowledgement.
        self.raised_this_tick = []
        # Discharge readiness: vitals count as stable from
        # ``_stable_since`` — the last time the patient's alarms
        # cleared, or admission when they never alarmed. None while
        # an alarm is active.
        self._stable_since = 0.0
        # Readiness flips this stay, in tick order: one event per
        # transition of the discharge-ready flag, to ready or back
        # to not-ready (see :meth:`note_readiness`). ``_ready`` is
        # the flag as of the last tick the ward noted; it resets
        # silently on discharge, so a new patient in the bed
        # starts from not-ready.
        self._ready = False
        self.readiness_history = []
        # Early warning: a deterioration episode is open while the
        # patient's NEWS2 risk is medium or high — raised at the
        # first tick the risk leaves low, closed when it returns.
        # ``escalation_history`` keeps every closed episode; the
        # open one lives in ``_escalation`` until it closes. Each
        # episode also measures the response: the team NEWS2 calls
        # for at the risk it raised at is due ``BASE_RESPONSE_S``
        # times the staffing load factor later, and the episode
        # records when the response landed (``responded_t``) and
        # how long it took (``time_to_respond_s``) — or neither,
        # when the episode closed before anyone responded.
        self._escalation = None
        self.escalation_history = []
        self.escalations_raised = 0
        # NEWS2 trend alerts: a trend alert is open while the
        # patient's score is rising by the configured rules — a
        # jump of ``delta`` within ``window_s`` seconds, or a
        # sustained upward creep over the last ``trend_ticks``
        # ticks. ``trend_alert_history`` keeps every closed alert;
        # the open one lives in ``_trend_alert`` until it closes.
        self._trend_alert = None
        self.trend_alert_history = []
        self.trend_alerts_raised = 0

    @staticmethod
    def _validate_on_oxygen(on_oxygen):
        if not isinstance(on_oxygen, bool):
            raise ValueError(
                "on_oxygen must be a bool, got %r" % (on_oxygen,)
            )
        return on_oxygen

    @staticmethod
    def _validate_on_ventilator(on_ventilator):
        """Whether the patient is on a ventilator: a bool, False
        for a patient breathing on their own. A non-bool is a
        scenario error, not a patient off a ventilator."""
        if not isinstance(on_ventilator, bool):
            raise ValueError(
                "on_ventilator must be a bool, got %r"
                % (on_ventilator,)
            )
        return on_ventilator

    @staticmethod
    def _validate_on_dialysis(on_dialysis):
        """Whether the patient is on dialysis: a bool, False
        for a patient with working kidneys. A non-bool is a
        scenario error, not a patient off dialysis."""
        if not isinstance(on_dialysis, bool):
            raise ValueError(
                "on_dialysis must be a bool, got %r"
                % (on_dialysis,)
            )
        return on_dialysis

    @staticmethod
    def _validate_infusion(infusion):
        """A running infusion: the medication name, lower-cased,
        or None for a bed with no infusion running. A non-string
        or blank name is rejected — an infusion that names no
        drug is a scenario error, not a bed with no infusion."""
        if infusion is None:
            return None
        if not isinstance(infusion, str) or not infusion.strip():
            raise ValueError(
                "infusion must be a medication name or None, got %r"
                % (infusion,)
            )
        return infusion.strip().lower()

    def is_blocked(self, now):
        """True while a bed-blocker event holds this bed: it cannot
        take a new admission and its patient cannot be discharged
        until the block clears."""
        return self.blocked_until is not None and now < self.blocked_until

    def mark_blocked_discharge(self, now, expected_t=None):
        """Hold a discharge that was attempted while the bed is
        blocked: the patient stays in the bed until the block
        clears, and the wait is measured from ``expected_t`` (a
        planned discharge's expected time) or ``now``.

        Returns True when this is a fresh hold — False when a
        discharge is already held for this bed, so a second
        attempt during the same block does not restart the
        clock or double-count the hold.
        """
        if self.blocked_discharge_pending:
            return False
        self.blocked_discharge_pending = True
        self.blocked_discharge_since = round(
            expected_t if expected_t is not None else now, 3
        )
        return True

    def oxygen_outage_detail(self, now):
        """Per-bed oxygen-outage state as plain JSON data.

        ``outage_active`` is True while an oxygen-outage event
        holds the ward's supply, with when it ends; ``deficit``
        is how many SpO2 points this patient has lost to it
        (zero for a patient not on oxygen, who has no supply to
        lose), and ``desaturating`` is True while any deficit
        remains — including after the outage ends, while the
        patient is still recovering.
        """
        active = (
            self.oxygen_outage_until is not None
            and now < self.oxygen_outage_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "on_oxygen": self.on_oxygen,
            "outage_active": active,
            "outage_until": (
                self.oxygen_outage_until if active else None
            ),
            "deficit": self.oxygen_deficit,
            "desaturating": self.oxygen_deficit > 0,
        }

    def _power_state(self, now):
        """The monitor's power state at elapsed time ``now``.

        Pure computation, no side effects: ``"mains"`` while the
        mains is up, ``"battery"`` while an outage is running and
        the battery still holds, ``"dark"`` once the battery has
        died (or while the mains is back but the monitor has not
        rebooted yet — that is ``"rebooting"``). ``battery_until``
        is when the battery dies, ``reboot_until`` when a dark
        monitor comes back. A bed with no patient has no monitor
        running, so it is never on battery or dark even while the
        mains is down — though the outage itself is still active
        for the ward.
        """
        if (
            self.power_outage_until is None
            or self.power_outage_cfg is None
            or self.power_outage_since is None
        ):
            return {
                "state": "mains",
                "outage_active": False,
                "outage_until": None,
                "battery_until": None,
                "reboot_until": None,
            }
        cfg = self.power_outage_cfg
        battery_until = round(
            self.power_outage_since + cfg["battery_s"], 3
        )
        reboot_until = round(
            self.power_outage_until + cfg["reboot_s"], 3
        )
        if now < self.power_outage_until:
            if not self.admitted:
                return {
                    "state": "mains",
                    "outage_active": True,
                    "outage_until": self.power_outage_until,
                    "battery_until": battery_until,
                    "reboot_until": None,
                }
            if self.power_went_dark or now >= battery_until:
                return {
                    "state": "dark",
                    "outage_active": True,
                    "outage_until": self.power_outage_until,
                    "battery_until": battery_until,
                    "reboot_until": None,
                }
            return {
                "state": "battery",
                "outage_active": True,
                "outage_until": self.power_outage_until,
                "battery_until": battery_until,
                "reboot_until": None,
            }
        if self.admitted and self.power_went_dark:
            if now < reboot_until:
                return {
                    "state": "rebooting",
                    "outage_active": False,
                    "outage_until": None,
                    "battery_until": None,
                    "reboot_until": reboot_until,
                }
        return {
            "state": "mains",
            "outage_active": False,
            "outage_until": None,
            "battery_until": None,
            "reboot_until": None,
        }

    def power_dark(self, now):
        """True while this monitor is dark from a power outage:
        its battery died, or it is still rebooting after power
        returned. False on mains, on battery, or with no patient
        in the bed."""
        return self._power_state(now)["state"] in ("dark", "rebooting")

    def power_outage_detail(self, now):
        """Per-bed power-outage state as plain JSON data.

        ``outage_active`` is True while a power-outage event
        holds the ward's mains, with when it returns;
        ``on_battery`` is True while the monitor is running on
        its battery backup, ``dark`` while the battery has died
        or the monitor is still rebooting, ``rebooting`` while
        power is back but the monitor has not come up yet, and
        ``dark_ticks`` counts every tick this stay the monitor
        was dark — so a client can tell a bed that lost its
        monitor from one that is merely on battery, and how long
        the ward has been blind on that bed.
        """
        state = self._power_state(now)
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "outage_active": state["outage_active"],
            "outage_until": state["outage_until"],
            "on_battery": state["state"] == "battery",
            "dark": state["state"] in ("dark", "rebooting"),
            "rebooting": state["state"] == "rebooting",
            "battery_until": state["battery_until"],
            "reboot_until": state["reboot_until"],
            "dark_ticks": self.power_dark_ticks,
        }

    def _network_down(self, now):
        """True while a network-outage event holds this bed's link
        to the central station down: its readings are taken
        locally but not delivered."""
        return (
            self.network_outage_until is not None
            and now < self.network_outage_until
        )

    def _sync_network_backlog(self, now):
        """Sync the buffered readings when the link returns.

        On the first tick after a network outage ends, the
        buffered readings are delivered at once — the backlog
        empties into ``network_synced`` — and the alarms raised
        while down are delivered with them. A no-op with no
        outage recorded or an outage still running, so an
        overlapping event that extends the window never syncs
        early. Runs at the top of the tick, so a monitor that is
        dark, offline, or unadmitted still flushes its buffer
        when the network returns: the buffer is local storage,
        not a reading, and the link returning is what frees it.
        """
        if (
            self.network_outage_until is None
            or now < self.network_outage_until
        ):
            return
        self.network_synced += len(self.network_backlog)
        self.network_backlog.clear()
        self.network_alarms_synced += self.network_alarms_undelivered
        self.network_alarms_undelivered = 0
        self.network_outage_until = None
        self.network_outage_cfg = None

    def _buffer_reading(self, reading):
        """Buffer one fresh reading while the network is down.

        The reading is already flagged ``delivered: False`` by
        the caller. When the backlog is full the oldest buffered
        reading drops off — the monitor's local store is finite —
        and the drop is counted, so a long outage loses readings
        instead of growing without bound. A shallow copy is
        stored, so later ticks never rewrite a buffered reading.
        """
        cap = (
            self.network_outage_cfg["backlog_cap"]
            if self.network_outage_cfg is not None
            else DEFAULT_NETWORK_BACKLOG_CAP
        )
        if len(self.network_backlog) >= cap:
            self.network_backlog.popleft()
            self.network_dropped += 1
        self.network_backlog.append(dict(reading))
        self.network_buffered += 1

    def network_outage_detail(self, now):
        """Per-bed network-outage state as plain JSON data.

        ``outage_active`` is True while a network-outage event
        holds this bed's link to the central station down, with
        when it returns; ``backlog`` is how many readings are
        buffered locally waiting to sync, ``backlog_cap`` the
        most the monitor will hold; ``buffered`` / ``synced`` /
        ``dropped`` are this stay's totals — readings buffered
        while down, delivered on recovery, and lost when the
        backlog filled — and ``alarms_undelivered`` /
        ``alarms_synced`` are the alarms raised while down and
        still waiting, and since delivered, so a client can tell
        a bed whose readings are flowing from one whose data is
        piling up locally, and how much of it the outage has
        already cost.
        """
        active = self._network_down(now)
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "outage_active": active,
            "outage_until": (
                self.network_outage_until if active else None
            ),
            "backlog": len(self.network_backlog),
            "backlog_cap": (
                self.network_outage_cfg["backlog_cap"]
                if self.network_outage_cfg is not None
                else DEFAULT_NETWORK_BACKLOG_CAP
            ),
            "buffered": self.network_buffered,
            "synced": self.network_synced,
            "dropped": self.network_dropped,
            "alarms_undelivered": self.network_alarms_undelivered,
            "alarms_synced": self.network_alarms_synced,
        }

    def med_stockout_detail(self, now):
        """Per-bed medication-stockout state as plain JSON data.

        ``outage_active`` is True while a medication-stockout
        event holds the pharmacy out of this medication, with
        when the stock returns; ``med`` is the medication that
        is out (None with no event recorded); ``drift`` is how
        far each vital has moved from the patient's walked
        vitals for want of the drug, and ``drifting`` is True
        while any vital is off — including after the stock
        returns, while the patient is still recovering.
        """
        active = (
            self.med_stockout_until is not None
            and now < self.med_stockout_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "med": (
                self.med_stockout_cfg["med"]
                if self.med_stockout_cfg is not None
                else None
            ),
            "outage_active": active,
            "outage_until": (
                self.med_stockout_until if active else None
            ),
            "drift": dict(self.med_stockout_drift),
            "drifting": bool(self.med_stockout_drift),
        }

    def pump_failure_detail(self, now):
        """Per-bed infusion-pump-failure state as plain JSON data.

        ``failure_active`` is True while a pump-failure event
        holds this bed's pump down, with when it is running
        again; ``infusion`` is the medication the pump was
        delivering (None for a bed with no infusion running,
        which has no pump to fail); ``drift`` is how far each
        vital has moved from the patient's walked vitals for
        want of the infusion, and ``drifting`` is True while
        any vital is off — including after the pump restarts,
        while the patient is still recovering.
        """
        active = (
            self.pump_failure_until is not None
            and now < self.pump_failure_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "infusion": self.infusion,
            "failure_active": active,
            "failure_until": (
                self.pump_failure_until if active else None
            ),
            "drift": dict(self.pump_failure_drift),
            "drifting": bool(self.pump_failure_drift),
        }

    def ventilator_failure_detail(self, now):
        """Per-bed ventilator-failure state as plain JSON data.

        ``failure_active`` is True while a ventilator-failure
        event holds this bed's ventilator down, with when it is
        running again; ``on_ventilator`` says whether the patient
        is on a ventilator at all (False for a bed with no
        ventilator, which has no ventilator to fail); ``drift``
        is how far each vital has moved from the patient's
        walked vitals for want of ventilatory support, and
        ``drifting`` is True while any vital is off — including
        after the ventilator restarts, while the patient is
        still recovering.
        """
        active = (
            self.ventilator_failure_until is not None
            and now < self.ventilator_failure_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "on_ventilator": self.on_ventilator,
            "failure_active": active,
            "failure_until": (
                self.ventilator_failure_until if active else None
            ),
            "drift": dict(self.ventilator_failure_drift),
            "drifting": bool(self.ventilator_failure_drift),
        }

    def dialysis_failure_detail(self, now):
        """Per-bed dialysis-failure state as plain JSON data.

        ``failure_active`` is True while a dialysis-failure
        event holds this bed's dialysis machine down, with when
        it is running again; ``on_dialysis`` says whether the
        patient is on dialysis at all (False for a bed not on
        dialysis, which has no machine to fail); ``drift``
        is how far each vital has moved from the patient's
        walked vitals for want of renal replacement, and
        ``drifting`` is True while any vital is off — including
        after the machine restarts, while the patient is
        still recovering.
        """
        active = (
            self.dialysis_failure_until is not None
            and now < self.dialysis_failure_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "on_dialysis": self.on_dialysis,
            "failure_active": active,
            "failure_until": (
                self.dialysis_failure_until if active else None
            ),
            "drift": dict(self.dialysis_failure_drift),
            "drifting": bool(self.dialysis_failure_drift),
        }

    def cardiac_arrest_detail(self, now):
        """Per-bed cardiac-arrest state as plain JSON data.

        ``arrest_active`` is True while a cardiac-arrest event
        holds this bed's patient in arrest, with when it ends;
        ``drift`` is how far each vital has moved from the
        patient's walked vitals for want of a beating heart,
        and ``drifting`` is True while any vital is off —
        including after the arrest ends, while the patient is
        still recovering.
        """
        active = (
            self.cardiac_arrest_until is not None
            and now < self.cardiac_arrest_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "arrest_active": active,
            "arrest_until": (
                self.cardiac_arrest_until if active else None
            ),
            "drift": dict(self.cardiac_arrest_drift),
            "drifting": bool(self.cardiac_arrest_drift),
        }

    def sepsis_detail(self, now):
        """Per-bed sepsis-deterioration state as plain JSON data.

        ``sepsis_active`` is True while a sepsis event holds
        this bed's patient deteriorating, with when it ends;
        ``drift`` is how far each vital has moved from the
        patient's walked vitals for want of treatment, and
        ``drifting`` is True while any vital is off —
        including after the deterioration ends, while the
        patient is still stabilising.
        """
        active = (
            self.sepsis_until is not None
            and now < self.sepsis_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "sepsis_active": active,
            "sepsis_until": (
                self.sepsis_until if active else None
            ),
            "drift": dict(self.sepsis_drift),
            "drifting": bool(self.sepsis_drift),
        }

    def anaphylaxis_detail(self, now):
        """Per-bed anaphylaxis state as plain JSON data.

        ``anaphylaxis_active`` is True while an allergic
        reaction holds this bed's patient, with when it ends;
        ``drift`` is how far each vital has moved from the
        patient's walked vitals for want of treatment, and
        ``drifting`` is True while any vital is off —
        including after the reaction ends, while the
        patient is still stabilising.
        """
        active = (
            self.anaphylaxis_until is not None
            and now < self.anaphylaxis_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "anaphylaxis_active": active,
            "anaphylaxis_until": (
                self.anaphylaxis_until if active else None
            ),
            "drift": dict(self.anaphylaxis_drift),
            "drifting": bool(self.anaphylaxis_drift),
        }

    def hemorrhage_detail(self, now):
        """Per-bed hemorrhage state as plain JSON data.

        ``hemorrhage_active`` is True while a patient is
        bleeding, with when the bleeding is controlled;
        ``drift`` is how far each vital has moved from the
        patient's walked vitals for want of volume, and
        ``drifting`` is True while any vital is off —
        including after the bleeding stops, while the
        patient is still stabilising.
        """
        active = (
            self.hemorrhage_until is not None
            and now < self.hemorrhage_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "hemorrhage_active": active,
            "hemorrhage_until": (
                self.hemorrhage_until if active else None
            ),
            "drift": dict(self.hemorrhage_drift),
            "drifting": bool(self.hemorrhage_drift),
        }


    def cold_exposure_detail(self, now):
        """Per-bed cold-exposure state as plain JSON data.

        ``cold_exposure_active`` is True while a patient is
        exposed to the cold, with when the patient is
        rewarmed; ``drift`` is how far each vital has moved
        from the patient's walked vitals for want of warmth,
        and ``drifting`` is True while any vital is off —
        including after the exposure ends, while the patient
        is still stabilising.
        """
        active = (
            self.cold_exposure_until is not None
            and now < self.cold_exposure_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "cold_exposure_active": active,
            "cold_exposure_until": (
                self.cold_exposure_until if active else None
            ),
            "drift": dict(self.cold_exposure_drift),
            "drifting": bool(self.cold_exposure_drift),
        }


    def heat_exposure_detail(self, now):
        """Per-bed heat-exposure state as plain JSON data.

        ``heat_exposure_active`` is True while a patient is
        exposed to the heat, with when the patient is
        cooled; ``drift`` is how far each vital has moved
        from the patient's walked vitals from the heat, and
        ``drifting`` is True while any vital is off —
        including after the exposure ends, while the patient
        is still stabilising.
        """
        active = (
            self.heat_exposure_until is not None
            and now < self.heat_exposure_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "heat_exposure_active": active,
            "heat_exposure_until": (
                self.heat_exposure_until if active else None
            ),
            "drift": dict(self.heat_exposure_drift),
            "drifting": bool(self.heat_exposure_drift),
        }

    def smoke_inhalation_detail(self, now):
        """Per-bed smoke-inhalation state as plain JSON data.

        ``smoke_inhalation_active`` is True while a patient
        is breathing smoke, with when the patient reaches
        clean air; ``drift`` is how far each vital has
        moved from the patient's walked vitals from the
        smoke, and ``drifting`` is True while any vital is
        off — including after the smoke clears, while the
        patient is still stabilising.
        """
        active = (
            self.smoke_inhalation_until is not None
            and now < self.smoke_inhalation_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "smoke_inhalation_active": active,
            "smoke_inhalation_until": (
                self.smoke_inhalation_until if active else None
            ),
            "drift": dict(self.smoke_inhalation_drift),
            "drifting": bool(self.smoke_inhalation_drift),
        }

    def opioid_overdose_detail(self, now):
        """Per-bed opioid-overdose state as plain JSON data.

        ``opioid_overdose_active`` is True while a patient
        is overdosing, with when the overdose is reversed;
        ``drift`` is how far each vital has moved from the
        patient's walked vitals from the overdose, and
        ``drifting`` is True while any vital is off —
        including after the overdose is reversed, while
        the patient is still stabilising.
        """
        active = (
            self.opioid_overdose_until is not None
            and now < self.opioid_overdose_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "opioid_overdose_active": active,
            "opioid_overdose_until": (
                self.opioid_overdose_until if active else None
            ),
            "drift": dict(self.opioid_overdose_drift),
            "drifting": bool(self.opioid_overdose_drift),
        }

    def pulmonary_embolism_detail(self, now):
        """Per-bed pulmonary-embolism state as plain JSON data.

        ``pulmonary_embolism_active`` is True while a
        patient is embolising, with when the embolism is
        treated; ``drift`` is how far each vital has
        moved from the patient's walked vitals from the
        embolism, and ``drifting`` is True while any
        vital is off — including after the embolism is
        treated, while the patient is still stabilising.
        """
        active = (
            self.pulmonary_embolism_until is not None
            and now < self.pulmonary_embolism_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "pulmonary_embolism_active": active,
            "pulmonary_embolism_until": (
                self.pulmonary_embolism_until if active else None
            ),
            "drift": dict(self.pulmonary_embolism_drift),
            "drifting": bool(self.pulmonary_embolism_drift),
        }

    def stroke_detail(self, now):
        """Per-bed stroke state as plain JSON data.

        ``stroke_active`` is True while a patient is
        having a stroke, with when the stroke is
        treated; ``drift`` is how far each vital has
        moved from the patient's walked vitals from the
        stroke, and ``drifting`` is True while any
        vital is off — including after the stroke is
        treated, while the patient is still stabilising.
        """
        active = (
            self.stroke_until is not None
            and now < self.stroke_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "stroke_active": active,
            "stroke_until": (
                self.stroke_until if active else None
            ),
            "drift": dict(self.stroke_drift),
            "drifting": bool(self.stroke_drift),
        }


    def hypoglycemia_detail(self, now):
        """Per-bed hypoglycemia state as plain JSON data.

        ``hypoglycemia_active`` is True while a patient
        is hypoglycemic, with when glucose is given;
        ``drift`` is how far each vital has moved from
        the patient's walked vitals from the
        hypoglycemia, and ``drifting`` is True while any
        vital is off — including after glucose is given,
        while the patient is still stabilising.
        """
        active = (
            self.hypoglycemia_until is not None
            and now < self.hypoglycemia_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "hypoglycemia_active": active,
            "hypoglycemia_until": (
                self.hypoglycemia_until if active else None
            ),
            "drift": dict(self.hypoglycemia_drift),
            "drifting": bool(self.hypoglycemia_drift),
        }


    def hyperkalemia_detail(self, now):
        """Per-bed hyperkalemia state as plain JSON data.

        ``hyperkalemia_active`` is True while a patient
        is hyperkalemic, with when potassium treatment
        ends the window; ``drift`` is how far each vital
        has moved from the patient's walked vitals from
        the hyperkalemia, and ``drifting`` is True while
        any vital is off — including after treatment,
        while the patient is still stabilising.
        """
        active = (
            self.hyperkalemia_until is not None
            and now < self.hyperkalemia_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "hyperkalemia_active": active,
            "hyperkalemia_until": (
                self.hyperkalemia_until if active else None
            ),
            "drift": dict(self.hyperkalemia_drift),
            "drifting": bool(self.hyperkalemia_drift),
        }

    def status_epilepticus_detail(self, now):
        """Per-bed status-epilepticus state as plain JSON data.

        ``status_epilepticus_active`` is True while a
        patient is seizing, with when stopping the
        seizure ends the window; ``drift`` is how far
        each vital has moved from the patient's walked
        vitals from the status epilepticus, and
        ``drifting`` is True while any vital is off —
        including after the seizure stops, while the
        patient is still stabilising.
        """
        active = (
            self.status_epilepticus_until is not None
            and now < self.status_epilepticus_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "status_epilepticus_active": active,
            "status_epilepticus_until": (
                self.status_epilepticus_until
                if active else None
            ),
            "drift": dict(self.status_epilepticus_drift),
            "drifting": bool(self.status_epilepticus_drift),
        }

    def diabetic_ketoacidosis_detail(self, now):
        """Per-bed diabetic-ketoacidosis state as plain JSON data.

        ``diabetic_ketoacidosis_active`` is True while a
        patient is in ketoacidosis, with when closing
        the anion gap ends the window; ``drift`` is how
        far each vital has moved from the patient's
        walked vitals from the ketoacidosis, and
        ``drifting`` is True while any vital is off —
        including after the gap closes, while the
        patient is still stabilising.
        """
        active = (
            self.diabetic_ketoacidosis_until is not None
            and now < self.diabetic_ketoacidosis_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "diabetic_ketoacidosis_active": active,
            "diabetic_ketoacidosis_until": (
                self.diabetic_ketoacidosis_until
                if active else None
            ),
            "drift": dict(self.diabetic_ketoacidosis_drift),
            "drifting": bool(
                self.diabetic_ketoacidosis_drift
            ),
        }

    def thyroid_storm_detail(self, now):
        """Per-bed thyroid-storm state as plain JSON data.

        ``thyroid_storm_active`` is True while a patient
        is in thyroid storm, with when bringing the storm
        under control ends the window; ``drift`` is how
        far each vital has moved from the patient's
        walked vitals from the storm, and ``drifting``
        is True while any vital is off — including after
        the storm is controlled, while the patient is
        still stabilising.
        """
        active = (
            self.thyroid_storm_until is not None
            and now < self.thyroid_storm_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "thyroid_storm_active": active,
            "thyroid_storm_until": (
                self.thyroid_storm_until if active else None
            ),
            "drift": dict(self.thyroid_storm_drift),
            "drifting": bool(self.thyroid_storm_drift),
        }

    def malignant_hyperthermia_detail(self, now):
        """Per-bed malignant-hyperthermia state as plain JSON data.

        ``malignant_hyperthermia_active`` is True while a
        patient is in malignant hyperthermia, with when
        dantrolene and cooling end the window; ``drift``
        is how far each vital has moved from the
        patient's walked vitals from the crisis, and
        ``drifting`` is True while any vital is off —
        including after the crisis is treated, while the
        patient is still stabilising.
        """
        active = (
            self.malignant_hyperthermia_until is not None
            and now < self.malignant_hyperthermia_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "malignant_hyperthermia_active": active,
            "malignant_hyperthermia_until": (
                self.malignant_hyperthermia_until
                if active else None
            ),
            "drift": dict(self.malignant_hyperthermia_drift),
            "drifting": bool(
                self.malignant_hyperthermia_drift
            ),
        }

    def tension_pneumothorax_detail(self, now):
        """Per-bed tension-pneumothorax state as plain JSON data.

        ``tension_pneumothorax_active`` is True while a
        patient has a tension pneumothorax, with when
        needle decompression and chest drainage end
        the window; ``drift`` is how far each vital has
        moved from the patient's walked vitals from
        the tension, and ``drifting`` is True while any
        vital is off — including after the tension is
        relieved, while the
        patient is still stabilising.
        """
        active = (
            self.tension_pneumothorax_until is not None
            and now < self.tension_pneumothorax_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "tension_pneumothorax_active": active,
            "tension_pneumothorax_until": (
                self.tension_pneumothorax_until
                if active else None
            ),
            "drift": dict(self.tension_pneumothorax_drift),
            "drifting": bool(
                self.tension_pneumothorax_drift
            ),
        }

    def adrenal_crisis_detail(self, now):
        """Per-bed adrenal-crisis state as plain JSON data.

        ``adrenal_crisis_active`` is True while a
        patient is in adrenal crisis, with when
        stress-dose hydrocortisone and fluids end
        the window; ``drift`` is how far each vital has
        moved from the patient's walked vitals from
        the crisis, and ``drifting`` is True while any
        vital is off — including after the crisis is
        treated, while the
        patient is still stabilising.
        """
        active = (
            self.adrenal_crisis_until is not None
            and now < self.adrenal_crisis_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "adrenal_crisis_active": active,
            "adrenal_crisis_until": (
                self.adrenal_crisis_until
                if active else None
            ),
            "drift": dict(self.adrenal_crisis_drift),
            "drifting": bool(
                self.adrenal_crisis_drift
            ),
        }

    def cardiogenic_shock_detail(self, now):
        """Per-bed cardiogenic-shock state as plain JSON data.

        ``cardiogenic_shock_active`` is True while a
        patient is in cardiogenic shock, with when
        inotrope support and reperfusion end
        the window; ``drift`` is how far each vital has
        moved from the patient's walked vitals from
        the shock, and ``drifting`` is True while any
        vital is off — including after the shock is
        treated, while the
        patient is still stabilising.
        """
        active = (
            self.cardiogenic_shock_until is not None
            and now < self.cardiogenic_shock_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "cardiogenic_shock_active": active,
            "cardiogenic_shock_until": (
                self.cardiogenic_shock_until
                if active else None
            ),
            "drift": dict(self.cardiogenic_shock_drift),
            "drifting": bool(
                self.cardiogenic_shock_drift
            ),
        }

    def pericardial_tamponade_detail(self, now):
        """Per-bed pericardial-tamponade state as plain JSON data.

        ``pericardial_tamponade_active`` is True while a
        patient is in pericardial tamponade, with when
        pericardiocentesis ends the window; ``drift`` is
        how far each vital has moved from the patient's
        walked vitals from the tamponade, and
        ``drifting`` is True while any vital is off —
        including after the sac is drained, while the
        patient is still stabilising.
        """
        active = (
            self.pericardial_tamponade_until is not None
            and now < self.pericardial_tamponade_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "pericardial_tamponade_active": active,
            "pericardial_tamponade_until": (
                self.pericardial_tamponade_until
                if active else None
            ),
            "drift": dict(self.pericardial_tamponade_drift),
            "drifting": bool(
                self.pericardial_tamponade_drift
            ),
        }

    def asthma_exacerbation_detail(self, now):
        """Per-bed asthma-exacerbation state as plain JSON data.

        ``asthma_exacerbation_active`` is True while a
        patient is in a severe asthma exacerbation, with
        when bronchodilators and steroids end the window;
        ``drift`` is how far each vital has moved from
        the patient's walked vitals from the
        exacerbation, and ``drifting`` is True while any
        vital is off — including after the airways open,
        while the patient is still stabilising.
        """
        active = (
            self.asthma_exacerbation_until is not None
            and now < self.asthma_exacerbation_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "asthma_exacerbation_active": active,
            "asthma_exacerbation_until": (
                self.asthma_exacerbation_until
                if active else None
            ),
            "drift": dict(self.asthma_exacerbation_drift),
            "drifting": bool(
                self.asthma_exacerbation_drift
            ),
        }

    def serotonin_syndrome_detail(self, now):
        """Per-bed serotonin-syndrome state as plain JSON data.

        ``serotonin_syndrome_active`` is True while a
        patient is in a severe serotonin syndrome, with
        when benzodiazepines and cooling end the window;
        ``drift`` is how far each vital has moved from
        the patient's walked vitals from the
        syndrome, and ``drifting`` is True while any
        vital is off — including after the syndrome settles,
        while the patient is still stabilising.
        """
        active = (
            self.serotonin_syndrome_until is not None
            and now < self.serotonin_syndrome_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "serotonin_syndrome_active": active,
            "serotonin_syndrome_until": (
                self.serotonin_syndrome_until
                if active else None
            ),
            "drift": dict(self.serotonin_syndrome_drift),
            "drifting": bool(
                self.serotonin_syndrome_drift
            ),
        }

    def myocardial_infarction_detail(self, now):
        """Per-bed myocardial-infarction state as plain JSON data.

        ``myocardial_infarction_active`` is True while a
        patient is having a myocardial infarction, with
        when reperfusion therapy ends the window;
        ``drift`` is how far each vital has moved from
        the patient's walked vitals from the
        infarction, and ``drifting`` is True while any
        vital is off — including after the infarction settles,
        while the patient is still stabilising.
        """
        active = (
            self.myocardial_infarction_until is not None
            and now < self.myocardial_infarction_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "myocardial_infarction_active": active,
            "myocardial_infarction_until": (
                self.myocardial_infarction_until
                if active else None
            ),
            "drift": dict(self.myocardial_infarction_drift),
            "drifting": bool(
                self.myocardial_infarction_drift
            ),
        }

    def aortic_dissection_detail(self, now):
        """Per-bed aortic-dissection state as plain JSON data.

        ``aortic_dissection_active`` is True while a
        patient is having an aortic dissection, with
        when impulse control and repair end the
        window; ``drift`` is how far each vital has
        moved from the patient's walked vitals from
        the dissection, and ``drifting`` is True while
        any vital is off — including after the
        dissection settles, while the patient is
        still stabilising.
        """
        active = (
            self.aortic_dissection_until is not None
            and now < self.aortic_dissection_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "aortic_dissection_active": active,
            "aortic_dissection_until": (
                self.aortic_dissection_until
                if active else None
            ),
            "drift": dict(self.aortic_dissection_drift),
            "drifting": bool(
                self.aortic_dissection_drift
            ),
        }

    def carbon_monoxide_poisoning_detail(self, now):
        """Per-bed carbon-monoxide-poisoning state as plain JSON data.

        ``carbon_monoxide_poisoning_active`` is True
        while a patient is being poisoned, with when
        removal and high-flow oxygen end the window;
        ``drift`` is how far each vital has moved
        from the patient's walked vitals from the
        poisoning, and ``drifting`` is True while
        any vital is off — including after the
        poisoning settles, while the patient is
        still stabilising.
        """
        active = (
            self.carbon_monoxide_poisoning_until is not None
            and now < self.carbon_monoxide_poisoning_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "carbon_monoxide_poisoning_active": active,
            "carbon_monoxide_poisoning_until": (
                self.carbon_monoxide_poisoning_until
                if active else None
            ),
            "drift": dict(
                self.carbon_monoxide_poisoning_drift
            ),
            "drifting": bool(
                self.carbon_monoxide_poisoning_drift
            ),
        }

    def bacterial_meningitis_detail(self, now):
        """Per-bed bacterial-meningitis state as plain JSON data.

        ``bacterial_meningitis_active`` is True
        while a patient has meningitis, with when
        antibiotics and supportive care end the
        window; ``drift`` is how far each vital
        has moved from the patient's walked
        vitals from the meningitis, and
        ``drifting`` is True while any vital is
        off — including after the meningitis
        settles, while the patient is still
        stabilising.
        """
        active = (
            self.bacterial_meningitis_until is not None
            and now < self.bacterial_meningitis_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "bacterial_meningitis_active": active,
            "bacterial_meningitis_until": (
                self.bacterial_meningitis_until
                if active else None
            ),
            "drift": dict(
                self.bacterial_meningitis_drift
            ),
            "drifting": bool(
                self.bacterial_meningitis_drift
            ),
        }

    def acute_pancreatitis_detail(self, now):
        """Per-bed acute-pancreatitis state as plain JSON data.

        ``acute_pancreatitis_active`` is True
        while a patient has pancreatitis, with when
        fluids, analgesia and supportive care end the
        window; ``drift`` is how far each vital
        has moved from the patient's walked
        vitals from the pancreatitis, and
        ``drifting`` is True while any vital is
        off — including after the pancreatitis
        settles, while the patient is still
        stabilising.
        """
        active = (
            self.acute_pancreatitis_until is not None
            and now < self.acute_pancreatitis_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "acute_pancreatitis_active": active,
            "acute_pancreatitis_until": (
                self.acute_pancreatitis_until
                if active else None
            ),
            "drift": dict(
                self.acute_pancreatitis_drift
            ),
            "drifting": bool(
                self.acute_pancreatitis_drift
            ),
        }

    def acute_cholecystitis_detail(self, now):
        """Per-bed acute-cholecystitis state as plain JSON data.

        ``acute_cholecystitis_active`` is True
        while a patient has cholecystitis, with when
        antibiotics, fluids and supportive care end the
        window; ``drift`` is how far each vital
        has moved from the patient's walked
        vitals from the cholecystitis, and
        ``drifting`` is True while any vital is
        off — including after the cholecystitis
        settles, while the patient is still
        stabilising.
        """
        active = (
            self.acute_cholecystitis_until is not None
            and now < self.acute_cholecystitis_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "acute_cholecystitis_active": active,
            "acute_cholecystitis_until": (
                self.acute_cholecystitis_until
                if active else None
            ),
            "drift": dict(
                self.acute_cholecystitis_drift
            ),
            "drifting": bool(
                self.acute_cholecystitis_drift
            ),
        }

    def acute_appendicitis_detail(self, now):
        """Per-bed acute-appendicitis state as plain JSON data.

        ``acute_appendicitis_active`` is True
        while a patient has appendicitis, with when
        antibiotics, fluids and surgical care end the
        window; ``drift`` is how far each vital
        has moved from the patient's walked
        vitals from the appendicitis, and
        ``drifting`` is True while any vital is
        off — including after the appendicitis
        settles, while the patient is still
        stabilising.
        """
        active = (
            self.acute_appendicitis_until is not None
            and now < self.acute_appendicitis_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "acute_appendicitis_active": active,
            "acute_appendicitis_until": (
                self.acute_appendicitis_until
                if active else None
            ),
            "drift": dict(
                self.acute_appendicitis_drift
            ),
            "drifting": bool(
                self.acute_appendicitis_drift
            ),
        }

    def acute_diverticulitis_detail(self, now):
        """Per-bed acute-diverticulitis state as plain JSON data.

        ``acute_diverticulitis_active`` is True while
        a patient has diverticulitis, with when
        antibiotics, fluids and bowel rest end the
        window; ``drift`` is how far each vital has
        moved from the patient's walked vitals from
        the diverticulitis, and ``drifting`` is True
        while any vital is off — including after the
        diverticulitis settles, while the patient is
        still stabilising.
        """
        active = (
            self.acute_diverticulitis_until is not None
            and now < self.acute_diverticulitis_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "acute_diverticulitis_active": active,
            "acute_diverticulitis_until": (
                self.acute_diverticulitis_until
                if active else None
            ),
            "drift": dict(
                self.acute_diverticulitis_drift
            ),
            "drifting": bool(
                self.acute_diverticulitis_drift
            ),
        }

    def pyelonephritis_detail(self, now):
        """Per-bed pyelonephritis state as plain JSON data.

        ``pyelonephritis_active`` is True while a
        patient has pyelonephritis, with when
        antibiotics and fluids end the window;
        ``drift`` is how far each vital has moved
        from the patient's walked vitals from the
        pyelonephritis, and ``drifting`` is True
        while any vital is off — including after
        the pyelonephritis settles, while the
        patient is still stabilising.
        """
        active = (
            self.pyelonephritis_until is not None
            and now < self.pyelonephritis_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "pyelonephritis_active": active,
            "pyelonephritis_until": (
                self.pyelonephritis_until
                if active else None
            ),
            "drift": dict(
                self.pyelonephritis_drift
            ),
            "drifting": bool(
                self.pyelonephritis_drift
            ),
        }

    def acute_pneumonia_detail(self, now):
        """Per-bed acute-pneumonia state as plain JSON data.

        ``acute_pneumonia_active`` is True while a
        patient has acute pneumonia, with when
        antibiotics and oxygen end the window;
        ``drift`` is how far each vital has moved
        from the patient's walked vitals from the
        acute pneumonia, and ``drifting`` is True
        while any vital is off — including after
        the acute pneumonia settles, while the
        patient is still stabilising.
        """
        active = (
            self.acute_pneumonia_until is not None
            and now < self.acute_pneumonia_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "acute_pneumonia_active": active,
            "acute_pneumonia_until": (
                self.acute_pneumonia_until
                if active else None
            ),
            "drift": dict(
                self.acute_pneumonia_drift
            ),
            "drifting": bool(
                self.acute_pneumonia_drift
            ),
        }

    def copd_exacerbation_detail(self, now):
        """Per-bed COPD-exacerbation state as plain JSON data.

        ``copd_exacerbation_active`` is True while a
        patient is having a COPD exacerbation, with
        when bronchodilators, steroids, and
        controlled oxygen end the window; ``drift``
        is how far each vital has moved from the
        patient's walked vitals from the COPD
        exacerbation, and ``drifting`` is True while
        any vital is off — including after the COPD
        exacerbation settles, while the patient is
        still stabilising.
        """
        active = (
            self.copd_exacerbation_until is not None
            and now < self.copd_exacerbation_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "copd_exacerbation_active": active,
            "copd_exacerbation_until": (
                self.copd_exacerbation_until
                if active else None
            ),
            "drift": dict(
                self.copd_exacerbation_drift
            ),
            "drifting": bool(
                self.copd_exacerbation_drift
            ),
        }

    def acute_heart_failure_detail(self, now):
        """Per-bed acute-heart-failure state as plain JSON data.

        ``acute_heart_failure_active`` is True while a
        patient is in acute heart failure, with
        when diuretics, vasodilators, and oxygen end the window; ``drift``
        is how far each vital has moved from the
        patient's walked vitals from the acute heart failure, and ``drifting`` is True while
        any vital is off — including after the acute heart failure settles, while the patient is
        still stabilising.
        """
        active = (
            self.acute_heart_failure_until is not None
            and now < self.acute_heart_failure_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "acute_heart_failure_active": active,
            "acute_heart_failure_until": (
                self.acute_heart_failure_until
                if active else None
            ),
            "drift": dict(
                self.acute_heart_failure_drift
            ),
            "drifting": bool(
                self.acute_heart_failure_drift
            ),
        }

    def alcohol_withdrawal_detail(self, now):
        """Per-bed alcohol-withdrawal state as plain JSON data.

        ``alcohol_withdrawal_active`` is True while a
        patient is in alcohol withdrawal, with
        when benzodiazepines and supportive care end the window; ``drift``
        is how far each vital has moved from the
        patient's walked vitals from the alcohol withdrawal, and ``drifting`` is True while
        any vital is off — including after the alcohol withdrawal settles, while the patient is
        still stabilising.
        """
        active = (
            self.alcohol_withdrawal_until is not None
            and now < self.alcohol_withdrawal_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "alcohol_withdrawal_active": active,
            "alcohol_withdrawal_until": (
                self.alcohol_withdrawal_until
                if active else None
            ),
            "drift": dict(
                self.alcohol_withdrawal_drift
            ),
            "drifting": bool(
                self.alcohol_withdrawal_drift
            ),
        }

    def bowel_obstruction_detail(self, now):
        """Per-bed bowel-obstruction state as plain JSON data.

        ``bowel_obstruction_active`` is True while a
        patient has a bowel obstruction, with
        when nasogastric decompression, IV fluids, and surgery end the window; ``drift``
        is how far each vital has moved from the
        patient's walked vitals from the bowel obstruction, and ``drifting`` is True while
        any vital is off — including after the bowel obstruction settles, while the patient is
        still stabilising.
        """
        active = (
            self.bowel_obstruction_until is not None
            and now < self.bowel_obstruction_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "bowel_obstruction_active": active,
            "bowel_obstruction_until": (
                self.bowel_obstruction_until
                if active else None
            ),
            "drift": dict(
                self.bowel_obstruction_drift
            ),
            "drifting": bool(
                self.bowel_obstruction_drift
            ),
        }

    def acute_kidney_injury_detail(self, now):
        """Per-bed acute-kidney-injury state as plain JSON data.

        ``acute_kidney_injury_active`` is True while a
        patient has acute kidney injury, with when
        fluids, stopping nephrotoxic drugs, and
        treating the cause end the window; ``drift``
        is how far each vital has moved from the
        patient's walked vitals from the acute kidney
        injury, and ``drifting`` is True while any
        vital is off — including after the injury
        settles, while the patient is still
        stabilising.
        """
        active = (
            self.acute_kidney_injury_until is not None
            and now < self.acute_kidney_injury_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "acute_kidney_injury_active": active,
            "acute_kidney_injury_until": (
                self.acute_kidney_injury_until
                if active else None
            ),
            "drift": dict(
                self.acute_kidney_injury_drift
            ),
            "drifting": bool(
                self.acute_kidney_injury_drift
            ),
        }

    def acute_liver_failure_detail(self, now):
        """Per-bed acute_liver_failure state as plain JSON data.

        ``acute_liver_failure_active`` is True while a
        patient has acute_liver_failure, with when
        liver support, correcting
        electrolytes, and treating the cause end
        the window; ``drift`` is how far each
        vital has moved from the patient's walked
        vitals from the acute_liver_failure, and
        ``drifting`` is True while any vital is
        off — including after the acute_liver_failure
        settles, while the patient is still
        stabilising.
        """
        active = (
            self.acute_liver_failure_until is not None
            and now < self.acute_liver_failure_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "acute_liver_failure_active": active,
            "acute_liver_failure_until": (
                self.acute_liver_failure_until
                if active else None
            ),
            "drift": dict(
                self.acute_liver_failure_drift
            ),
            "drifting": bool(
                self.acute_liver_failure_drift
            ),
        }

    def necrotizing_fasciitis_detail(self, now):
        """Per-bed necrotizing_fasciitis state as plain JSON data.

        ``necrotizing_fasciitis_active`` is True while a
        patient has necrotizing_fasciitis, with when
        urgent surgical debridement,
        broad-spectrum antibiotics, and fluids end
        the window; ``drift`` is how far each
        vital has moved from the patient's walked
        vitals from the necrotizing_fasciitis, and
        ``drifting`` is True while any vital is
        off — including after the necrotizing_fasciitis
        settles, while the patient is still
        stabilising.
        """
        active = (
            self.necrotizing_fasciitis_until is not None
            and now < self.necrotizing_fasciitis_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "necrotizing_fasciitis_active": active,
            "necrotizing_fasciitis_until": (
                self.necrotizing_fasciitis_until
                if active else None
            ),
            "drift": dict(
                self.necrotizing_fasciitis_drift
            ),
            "drifting": bool(
                self.necrotizing_fasciitis_drift
            ),
        }

    def toxic_shock_syndrome_detail(self, now):
        """Per-bed toxic_shock_syndrome state as plain JSON data.

        ``toxic_shock_syndrome_active`` is True while a
        patient has toxic_shock_syndrome, with when
        source control and clindamycin,
        antibiotics, fluids, and vasopressors end
        the window; ``drift`` is how far each
        vital has moved from the patient's walked
        vitals from the toxic_shock_syndrome, and
        ``drifting`` is True while any vital is
        off — including after the toxic_shock_syndrome
        settles, while the patient is still
        stabilising.
        """
        active = (
            self.toxic_shock_syndrome_until is not None
            and now < self.toxic_shock_syndrome_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "toxic_shock_syndrome_active": active,
            "toxic_shock_syndrome_until": (
                self.toxic_shock_syndrome_until
                if active else None
            ),
            "drift": dict(
                self.toxic_shock_syndrome_drift
            ),
            "drifting": bool(
                self.toxic_shock_syndrome_drift
            ),
        }

    def myxedema_coma_detail(self, now):
        """Per-bed myxedema_coma state as plain JSON data.

        ``myxedema_coma_active`` is True while a
        patient has myxedema_coma, with when
        levothyroxine, hydrocortisone, passive
        rewarming, and ventilatory support end
        the window; ``drift`` is how far each
        vital has moved from the patient's walked
        vitals from the myxedema_coma, and
        ``drifting`` is True while any vital is
        off — including after the myxedema_coma
        settles, while the patient is still
        stabilising.
        """
        active = (
            self.myxedema_coma_until is not None
            and now < self.myxedema_coma_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "myxedema_coma_active": active,
            "myxedema_coma_until": (
                self.myxedema_coma_until
                if active else None
            ),
            "drift": dict(
                self.myxedema_coma_drift
            ),
            "drifting": bool(
                self.myxedema_coma_drift
            ),
        }

    def acute_respiratory_distress_syndrome_detail(self, now):
        """Per-bed acute_respiratory_distress_syndrome state as plain JSON data.

        ``acute_respiratory_distress_syndrome_active`` is True
        while a patient has
        acute_respiratory_distress_syndrome, with when
        lung-protective ventilation, PEEP, prone
        positioning, and treating the underlying
        cause end the window; ``drift`` is how
        far each vital has moved from the
        patient's walked vitals from the
        acute_respiratory_distress_syndrome, and
        ``drifting`` is True while any vital is
        off — including after the
        acute_respiratory_distress_syndrome settles,
        while the patient is still stabilising.
        """
        active = (
            self.acute_respiratory_distress_syndrome_until is not None
            and now < self.acute_respiratory_distress_syndrome_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "acute_respiratory_distress_syndrome_active": active,
            "acute_respiratory_distress_syndrome_until": (
                self.acute_respiratory_distress_syndrome_until
                if active else None
            ),
            "drift": dict(
                self.acute_respiratory_distress_syndrome_drift
            ),
            "drifting": bool(
                self.acute_respiratory_distress_syndrome_drift
            ),
        }

    def hypertensive_emergency_detail(self, now):
        """Per-bed hypertensive_emergency state as plain JSON data.

        ``hypertensive_emergency_active`` is True
        while a patient has
        hypertensive_emergency, with when
        controlled IV antihypertensive infusion,
        arterial-line monitoring, and treating the underlying
        cause end the window; ``drift`` is how
        far each vital has moved from the
        patient's walked vitals from the
        hypertensive_emergency, and
        ``drifting`` is True while any vital is
        off — including after the
        hypertensive_emergency settles,
        while the patient is still stabilising.
        """
        active = (
            self.hypertensive_emergency_until is not None
            and now < self.hypertensive_emergency_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "hypertensive_emergency_active": active,
            "hypertensive_emergency_until": (
                self.hypertensive_emergency_until
                if active else None
            ),
            "drift": dict(
                self.hypertensive_emergency_drift
            ),
            "drifting": bool(
                self.hypertensive_emergency_drift
            ),
        }

    def neuroleptic_malignant_syndrome_detail(self, now):
        """Per-bed neuroleptic_malignant_syndrome state as plain JSON data.

        ``neuroleptic_malignant_syndrome_active``
        is True while a patient has
        neuroleptic_malignant_syndrome, with
        when stopping the dopamine antagonist,
        benzodiazepines, active cooling, and
        supportive care end the window;
        ``drift`` is how far each vital has
        moved from the patient's walked vitals
        from the
        neuroleptic_malignant_syndrome, and
        ``drifting`` is True while any vital
        is off — including after the
        neuroleptic_malignant_syndrome
        settles, while the patient is still
        stabilising.
        """
        active = (
            self.neuroleptic_malignant_syndrome_until is not None
            and now < self.neuroleptic_malignant_syndrome_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "neuroleptic_malignant_syndrome_active": active,
            "neuroleptic_malignant_syndrome_until": (
                self.neuroleptic_malignant_syndrome_until
                if active else None
            ),
            "drift": dict(
                self.neuroleptic_malignant_syndrome_drift
            ),
            "drifting": bool(
                self.neuroleptic_malignant_syndrome_drift
            ),
        }

    def acute_mesenteric_ischemia_detail(self, now):
        """Per-bed acute_mesenteric_ischemia state as plain JSON data.

        ``acute_mesenteric_ischemia_active``
        is True while a patient has
        acute_mesenteric_ischemia, with when
        anticoagulation, IV fluids,
        broad-spectrum antibiotics, and
        urgent revascularisation end the
        window; ``drift`` is how far each
        vital has moved from the patient's
        walked vitals from the
        acute_mesenteric_ischemia, and
        ``drifting`` is True while any
        vital is off — including after the
        acute_mesenteric_ischemia settles,
        while the patient is still
        stabilising.
        """
        active = (
            self.acute_mesenteric_ischemia_until is not None
            and now < self.acute_mesenteric_ischemia_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "acute_mesenteric_ischemia_active": active,
            "acute_mesenteric_ischemia_until": (
                self.acute_mesenteric_ischemia_until
                if active else None
            ),
            "drift": dict(
                self.acute_mesenteric_ischemia_drift
            ),
            "drifting": bool(
                self.acute_mesenteric_ischemia_drift
            ),
        }

    def acute_cholangitis_detail(self, now):
        """Per-bed acute_cholangitis state as plain JSON data.

        ``acute_cholangitis_active``
        is True while a patient has
        acute_cholangitis, with when
        IV fluids,
        broad-spectrum antibiotics, and
        urgent biliary drainage end the
        window; ``drift`` is how far each
        vital has moved from the patient's
        walked vitals from the
        acute_cholangitis, and
        ``drifting`` is True while any
        vital is off — including after the
        acute_cholangitis settles,
        while the patient is still
        stabilising.
        """
        active = (
            self.acute_cholangitis_until is not None
            and now < self.acute_cholangitis_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "acute_cholangitis_active": active,
            "acute_cholangitis_until": (
                self.acute_cholangitis_until
                if active else None
            ),
            "drift": dict(
                self.acute_cholangitis_drift
            ),
            "drifting": bool(
                self.acute_cholangitis_drift
            ),
        }

    def hemolytic_transfusion_reaction_detail(self, now):
        """Per-bed hemolytic_transfusion_reaction state as plain JSON data.

        ``hemolytic_transfusion_reaction_active``
        is True while a patient has
        hemolytic_transfusion_reaction, with when
        stopping the transfusion,
        IV fluids, and
        supportive care end the
        window; ``drift`` is how far each
        vital has moved from the patient's
        walked vitals from the
        hemolytic_transfusion_reaction, and
        ``drifting`` is True while any
        vital is off — including after the
        hemolytic_transfusion_reaction settles,
        while the patient is still
        stabilising.
        """
        active = (
            self.hemolytic_transfusion_reaction_until is not None
            and now < self.hemolytic_transfusion_reaction_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "hemolytic_transfusion_reaction_active": active,
            "hemolytic_transfusion_reaction_until": (
                self.hemolytic_transfusion_reaction_until
                if active else None
            ),
            "drift": dict(
                self.hemolytic_transfusion_reaction_drift
            ),
            "drifting": bool(
                self.hemolytic_transfusion_reaction_drift
            ),
        }

    def rhabdomyolysis_detail(self, now):
        """Per-bed rhabdomyolysis state as plain JSON data.

        ``rhabdomyolysis_active`` is True while a
        patient has rhabdomyolysis, with when
        aggressive IV fluids, correcting
        electrolytes, and treating the cause end
        the window; ``drift`` is how far each
        vital has moved from the patient's walked
        vitals from the rhabdomyolysis, and
        ``drifting`` is True while any vital is
        off — including after the rhabdomyolysis
        settles, while the patient is still
        stabilising.
        """
        active = (
            self.rhabdomyolysis_until is not None
            and now < self.rhabdomyolysis_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "rhabdomyolysis_active": active,
            "rhabdomyolysis_until": (
                self.rhabdomyolysis_until
                if active else None
            ),
            "drift": dict(
                self.rhabdomyolysis_drift
            ),
            "drifting": bool(
                self.rhabdomyolysis_drift
            ),
        }

    def stale_detail(self, now):
        """Per-bed stale-reading state as plain JSON data.

        ``stale_active`` is True while a stale event holds
        this bed's monitor frozen on its last reading, with
        when it resumes live readings; a stale reading
        repeats the previous alarms, so nothing about the
        patient's vitals changes — only the freshness of
        what the monitor reports.
        """
        active = (
            self.stale_until is not None
            and now < self.stale_until
        )
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "stale_active": active,
            "stale_until": (
                self.stale_until if active else None
            ),
        }

    def apply_lab_delay(self, event):
        """Push out the lab results a lab-delay event covers.

        Called by the chaos engine once per tick while the event
        is active; the schedule delays each result due inside
        the event's window once (see :meth:`ward.labs.LabSchedule.apply_delay`),
        so a long window does not keep pushing the same result
        out tick after tick.
        """
        self.labs.apply_delay(event)

    def drain_lab_overdue_transitions(self):
        """Take this tick's lab-overdue transitions, clearing them.

        The ward calls this after the monitor loop and fires
        the lab-overdue hooks on what it gets, so each
        transition fires once even though the tick that
        produced it is long past by then.
        """
        transitions, self.lab_overdue_transitions = (
            self.lab_overdue_transitions,
            [],
        )
        return transitions

    def lab_delay_detail(self, now):
        """Per-bed lab-delay state as plain JSON data.

        ``labs`` lists every ordered result — when it was due,
        when it is now expected to land, when it landed, how
        much it has been delayed, and when its overdue alarm
        raised and cleared — ``pending`` / ``overdue`` name the
        results still waiting and the ones past due, and the
        counts say how many have landed, been delayed, and gone
        overdue this stay.
        """
        detail = self.labs.summary(now)
        detail["admitted"] = self.admitted
        return detail

    def bed_blocker_detail(self, now):
        """Per-bed bed-blocker state as plain JSON data.

        ``blocked`` is True while a bed-blocker event holds the
        bed, with the reason and when the block ends; ``blocked``
        is False once the window has passed, even before the next
        tick clears the stored fields. ``discharge_pending`` is
        True while a discharge attempted during the block is
        still waiting for the block to clear.
        """
        blocked = self.is_blocked(now)
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "blocked": blocked,
            "reason": self.blocked_reason if blocked else None,
            "blocked_until": self.blocked_until if blocked else None,
            "discharge_pending": self.blocked_discharge_pending,
        }

    def state(self, now):
        """Bed state at elapsed time ``now``.

        ``"occupied"`` while a patient is admitted, ``"cleaning"`` after
        a discharge until the turnover period ends, ``"blocked"`` while
        a bed-blocker event holds an otherwise free bed, ``"available"``
        once the bed can take a new admission.
        """
        if self.admitted:
            return "occupied"
        if self.cleaning_until is not None and now < self.cleaning_until:
            return "cleaning"
        if self.is_blocked(now):
            return "blocked"
        return "available"

    def discharge(self, now, cleaning_s):
        """Discharge the patient: the bed goes into cleaning.

        ``cleaning_s`` is how long turnover takes; the bed is not
        re-admittable until it has elapsed. Raises ValueError if the
        bed is not occupied. The discharged patient's alarms clear.
        """
        if cleaning_s <= 0:
            raise ValueError("cleaning_s must be > 0")
        if not self.admitted:
            raise ValueError("bed %d is not occupied" % self.bed_id)
        if self.awaiting_cleaning:
            raise ValueError(
                "bed %d discharge is already pending" % self.bed_id
            )
        self.begin_cleaning(now, cleaning_s)

    def queue_discharge(self, now, expected_t=None):
        """Hold a discharge until a cleaning slot frees up.

        The patient stays in the bed — admitted, still monitored —
        and the bed starts cleaning when the ward calls
        :meth:`begin_cleaning`. ``expected_t`` is when the discharge
        was due (a planned discharge's expected time, or ``now`` for
        an immediate one); the delay is measured from it.
        """
        if not self.admitted:
            raise ValueError("bed %d is not occupied" % self.bed_id)
        if self.awaiting_cleaning:
            return
        self.awaiting_cleaning = True
        # A discharge that was held by a bed blocker and is now
        # queued behind a full cleaning roster keeps its original
        # clock: the delay is measured from when the discharge
        # was first attempted (or its expected time), not from
        # when the block cleared, so the blocked wait is not lost.
        if self.blocked_discharge_since is not None:
            self.pending_since = round(self.blocked_discharge_since, 3)
            self.blocked_discharge_since = None
            self.blocked_discharge_pending = False
        else:
            self.pending_since = round(
                expected_t if expected_t is not None else now, 3
            )

    def begin_cleaning(self, now, cleaning_s):
        """Start turnover for a discharged (or queued) patient.

        Records the discharge delay when one was queued: how long
        past the expected discharge time cleaning actually started.
        A discharge held by a bed blocker counts the same way: the
        wait from when it was first attempted (or its expected
        time, for a planned one) to cleaning starting is a
        discharge delay, so a blocked bed shows up in the same
        delay totals as a bed held behind a full cleaning roster.
        """
        if self.pending_since is not None:
            delay = round(now - self.pending_since, 3)
            if delay > 0:
                self.discharge_delays += 1
                self.total_discharge_delay_s = round(
                    self.total_discharge_delay_s + delay, 3
                )
            self.pending_since = None
        if self.blocked_discharge_since is not None:
            delay = round(now - self.blocked_discharge_since, 3)
            if delay > 0:
                self.discharge_delays += 1
                self.total_discharge_delay_s = round(
                    self.total_discharge_delay_s + delay, 3
                )
            self.blocked_discharge_since = None
        self.blocked_discharge_pending = False
        self.awaiting_cleaning = False
        self._record_alarm_transitions([], now)
        self._close_escalation(now)
        self._close_trend_alert(now)
        # A discharge ends the stay: the readiness flag resets
        # silently — the patient left, they did not stop being
        # ready — so the next patient in the bed starts from
        # not-ready and their first flip is a real one. The flip
        # history stays, like the alarm and escalation histories,
        # so the run totals still count this stay's flips.
        self._ready = False
        self.meds.reset()
        self.labs.reset()
        self.admitted = False
        self.cleaning_until = round(now + cleaning_s, 3)
        self.turnovers += 1
        self.total_cleaning_s = round(self.total_cleaning_s + cleaning_s, 3)

    def admit(self, now, profile=None, acuity=None, on_oxygen=None, infusion=None, consciousness=None, labs=None, on_ventilator=None, on_dialysis=None):
        """Admit a new patient to an available bed.

        Raises ValueError if the bed is occupied, still cleaning,
        or blocked by a bed-blocker event.
        A new admission starts with fresh vitals, so the previous
        patient's readings and alarms do not carry over. The new
        patient is not on oxygen unless ``on_oxygen`` says so —
        the previous patient's oxygen flag never carries over — and
        has no infusion running unless ``infusion`` names one:
        the previous patient's infusion never carries over — and
        is Alert unless ``consciousness`` says otherwise: the
        previous patient's consciousness never carries over either.
        The new patient is not on a ventilator unless
        ``on_ventilator`` says so — the previous patient's
        ventilator never carries over. The new patient is not
        on dialysis unless ``on_dialysis`` says so — the
        previous patient's dialysis never carries over.
        The new patient waits on no lab results unless ``labs``
        orders some: the previous patient's results — landed or
        still pending — never carry over.
        """
        state = self.state(now)
        if state == "occupied":
            raise ValueError("bed %d is already occupied" % self.bed_id)
        if state == "cleaning":
            raise ValueError(
                "bed %d is cleaning until t=%s" % (self.bed_id, self.cleaning_until)
            )
        if state == "blocked":
            raise ValueError(
                "bed %d is blocked (%s) until t=%s"
                % (self.bed_id, self.blocked_reason, self.blocked_until)
            )
        if profile is not None:
            self.profile = profile
        if acuity is not None:
            self.acuity = validate_acuity(acuity)
        self.on_oxygen = self._validate_on_oxygen(
            False if on_oxygen is None else on_oxygen
        )
        self.on_ventilator = self._validate_on_ventilator(
            False if on_ventilator is None else on_ventilator
        )
        self.on_dialysis = self._validate_on_dialysis(
            False if on_dialysis is None else on_dialysis
        )
        self.infusion = self._validate_infusion(infusion)
        self.consciousness = validate_consciousness(
            "alert" if consciousness is None else consciousness
        )
        # A new patient starts with no consciousness history and
        # both clocks at zero; the dynamics config itself is the
        # bed's scenario setting and stays across admissions.
        self.consciousness_history = []
        self._deteriorating_s = 0.0
        self._recovering_s = 0.0
        # A new patient starts with no NEWS2 history either: the
        # previous patient's scores do not carry over.
        self.news2_history.clear()
        # A new admission recalibrates the sensor: the drifted
        # bias belonged to the previous patient's stay, and the
        # new patient starts from a clean sensor. The oxygen
        # deficit goes the same way: the new patient starts
        # fully saturated, and an outage still running starts
        # desaturating them again from zero on the next tick.
        self.hemolytic_transfusion_reaction_drift = {}
        # The medication-stockout drift goes the same way: the
        # new patient starts on their own drug levels, and a
        # stockout still running starts drifting them again
        # from zero on their first missed dose. The
        # pump-failure drift goes the same way: the new patient
        # starts on their own infusion, and a pump failure still
        # running starts drifting them again from zero — if they
        # have an infusion at all. The ventilator-failure drift
        # goes the same way: the new patient starts on their own
        # ventilator, and a ventilator failure still running
        # starts drifting them again from zero — if they are on
        # a ventilator at all. The dialysis-failure drift goes
        # the same way: the new patient starts on their own
        # dialysis, and a dialysis failure still running starts
        # drifting them again from zero — if they are on
        # dialysis at all. The cardiac-arrest drift goes the
        # same way: the new patient starts with a beating
        # heart, and an arrest still running starts drifting
        # them again from zero.
        # A power outage goes the same way for the dark flag:
        # the new patient starts with a live monitor, and an
        # outage still running starts draining the battery
        # again from when power first failed — the UPS does not
        # recharge because the patient changed, so the deadline
        # is unchanged, only the dark count restarts.
        self.sensor_drift = {}
        self.oxygen_deficit = 0.0
        self.oxygen_floor_hit = False
        self.med_stockout_drift = {}
        self.pump_failure_drift = {}
        self.ventilator_failure_drift = {}
        self.dialysis_failure_drift = {}
        self.cardiac_arrest_drift = {}
        self.sepsis_drift = {}
        self.anaphylaxis_drift = {}
        self.hemorrhage_drift = {}
        self.cold_exposure_drift = {}
        self.heat_exposure_drift = {}
        self.smoke_inhalation_drift = {}
        self.opioid_overdose_drift = {}
        self.pulmonary_embolism_drift = {}
        self.stroke_drift = {}
        self.hypoglycemia_drift = {}
        self.hyperkalemia_drift = {}
        self.status_epilepticus_drift = {}
        self.diabetic_ketoacidosis_drift = {}
        self.thyroid_storm_drift = {}
        self.malignant_hyperthermia_drift = {}
        self.tension_pneumothorax_drift = {}
        self.adrenal_crisis_drift = {}
        self.cardiogenic_shock_drift = {}
        self.pericardial_tamponade_drift = {}
        self.asthma_exacerbation_drift = {}
        self.myocardial_infarction_drift = {}
        self.aortic_dissection_drift = {}
        self.carbon_monoxide_poisoning_drift = {}
        self.bacterial_meningitis_drift = {}
        self.serotonin_syndrome_drift = {}
        self.acute_pancreatitis_drift = {}
        self.acute_appendicitis_drift = {}
        self.acute_diverticulitis_drift = {}
        self.pyelonephritis_drift = {}
        self.acute_pneumonia_drift = {}
        self.copd_exacerbation_drift = {}
        self.acute_heart_failure_drift = {}
        self.alcohol_withdrawal_drift = {}
        self.bowel_obstruction_drift = {}
        self.acute_kidney_injury_drift = {}
        self.acute_liver_failure_drift = {}
        self.necrotizing_fasciitis_drift = {}
        self.toxic_shock_syndrome_drift = {}
        self.myxedema_coma_drift = {}
        self.acute_respiratory_distress_syndrome_drift = {}
        self.hypertensive_emergency_drift = {}
        self.neuroleptic_malignant_syndrome_drift = {}
        self.acute_mesenteric_ischemia_drift = {}
        self.acute_cholangitis_drift = {}
        self.rhabdomyolysis_drift = {}
        self.acute_cholecystitis_drift = {}
        self.power_went_dark = False
        self.power_dark_ticks = 0
        # A new admission starts with an empty network backlog:
        # the previous stay's undelivered readings are discarded
        # with it, like the drift bias and the oxygen deficit.
        # The outage deadline is unchanged — an outage still
        # running starts buffering the new patient again from
        # zero on the next tick.
        self.network_backlog.clear()
        self.network_buffered = 0
        self.network_synced = 0
        self.network_dropped = 0
        self.network_alarms_undelivered = 0
        self.network_alarms_synced = 0
        self.signs = initial_signs(self.profile, self.rng, self.acuity)
        self.seq = 0
        self.last_reading = None
        self.cleaning_until = None
        self.admitted = True
        self._stable_since = round(now, 3)
        self.meds.reset()
        self.labs.reset(labs)

    def meds_tick(self, now, load_factor, stockout_meds=()):
        """Advance the medication schedule (no-op while unadmitted)."""
        if self.admitted:
            self.meds.tick(now, load_factor, stockout_meds)

    def apply_drift(self, rates, dt=1.0):
        """Grow the sensor bias by ``rate * dt`` per vital.

        Called by the chaos engine once per tick while a
        sensor_drift event is active. The bias is pure
        arithmetic — no RNG — so a seeded run reproduces it
        exactly, and it is stored per vital in that vital's own
        units (beats per minute, percent SpO2, and so on). A
        vital whose accumulated bias returns to exactly zero
        drops out of the map, so ``sensor_drift`` only ever
        lists vitals that are actually off. The bias persists
        after the event ends: a drifted sensor stays drifted
        until the bed is re-admitted.
        """
        for vital, rate in rates.items():
            bias = round(self.sensor_drift.get(vital, 0.0) + rate * dt, 3)
            if bias == 0:
                self.sensor_drift.pop(vital, None)
            else:
                self.sensor_drift[vital] = bias

    def _step_oxygen(self, now, dt=1.0):
        """Grow or recover the oxygen deficit for this tick.

        Only a patient on oxygen is affected: while an
        oxygen-outage event is active their SpO2 falls by the
        event's ``rate`` per second, down to its ``floor`` — the
        deficit is capped so the walked SpO2 minus the deficit
        never drops below the floor, and the floor is enforced
        again on the reported value (see
        :meth:`reported_signs`), so a downward wander of the
        walk cannot push the reading under it either. Once the
        supply returns the deficit shrinks by the event's
        ``recovery_rate`` per second until the patient is back
        to their walked saturation. The deficit is pure
        arithmetic on dt — no RNG — so a seeded run reproduces
        it exactly. A patient not on oxygen never grows a
        deficit, and a deficit of zero stays zero.
        """
        if not self.on_oxygen:
            return
        if (
            self.oxygen_outage_until is not None
            and now < self.oxygen_outage_until
            and self.oxygen_outage_cfg is not None
        ):
            cfg = self.oxygen_outage_cfg
            room = max(0.0, self.signs["spo2"] - cfg["floor"])
            grown = self.oxygen_deficit + cfg["rate"] * dt
            self.oxygen_deficit = round(min(grown, room), 3)
            # The floor is reached when the fall would have grown
            # past the whole room above it: the patient's reported
            # SpO2 is now sitting on the floor, and it stays there
            # while the supply is down. The check uses the
            # pre-round growth, so rounding the deficit to three
            # decimals can never hide the hit. A patient whose
            # walked SpO2 is already at or below the floor has no
            # room to fall, so there is no outage-driven hit to
            # report for them.
            if room > 0 and grown >= room:
                self.oxygen_floor_hit = True
        elif self.oxygen_deficit > 0:
            rate = (
                self.oxygen_outage_cfg["recovery_rate"]
                if self.oxygen_outage_cfg is not None
                else 1.0
            )
            self.oxygen_deficit = round(
                max(0.0, self.oxygen_deficit - rate * dt), 3
            )
            if self.oxygen_deficit == 0:
                self.oxygen_floor_hit = False

    def _step_med_stockout(self, now, dt=1.0):
        """Grow or recover the medication-stockout drift for this tick.

        Only a patient who has actually missed a dose of the
        stocked-out medication is affected: while the stockout is
        active and the medication sits in the schedule's missed
        set, each configured vital drifts by its rate per second
        — a real deterioration, not a sensor error, so the alarms
        and the NEWS2 score see it exactly like a patient coming
        off their drug would. Once the stock returns the drift
        shrinks by the event's ``recovery_rate`` per second until
        the patient is back to their walked vitals. The drift is
        pure arithmetic on dt — no RNG — so a seeded run
        reproduces it exactly. A patient with no dose due inside
        the window never misses one, so they never drift; a dose
        given during the window (one that fell due before the
        stock ran out) clears the miss and starts the recovery
        even while the stock is still out.
        """
        if self.med_stockout_cfg is None:
            return
        cfg = self.med_stockout_cfg
        missed = any(
            m.lower() == cfg["med"] for m in self.meds.missed_active
        )
        active = (
            self.med_stockout_until is not None
            and now < self.med_stockout_until
        )
        if active and missed:
            for vital, rate in cfg["drift"].items():
                self.med_stockout_drift[vital] = round(
                    self.med_stockout_drift.get(vital, 0.0) + rate * dt,
                    3,
                )
        elif self.med_stockout_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.med_stockout_drift):
                drift = self.med_stockout_drift[vital]
                if abs(drift) <= step:
                    self.med_stockout_drift.pop(vital, None)
                elif drift > 0:
                    self.med_stockout_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.med_stockout_drift[vital] = round(
                        drift + step, 3
                    )

    def _step_pump_failure(self, now, dt=1.0):
        """Grow or recover the infusion-pump-failure drift for
        this tick.

        Only a bed with an infusion running is affected: while
        the pump is down, each configured vital drifts by its
        rate per second — a real deterioration, not a sensor
        error, so the alarms and the NEWS2 score see it exactly
        like a patient coming off their infusion would. Once
        the pump is running again the drift shrinks by the
        event's ``recovery_rate`` per second until the patient
        is back to their walked vitals. The drift is pure
        arithmetic on dt — no RNG — so a seeded run reproduces
        it exactly. A bed with no infusion running never drifts;
        a pump failure on it is recorded in the summary but
        changes no vitals.
        """
        if self.pump_failure_cfg is None or self.infusion is None:
            return
        cfg = self.pump_failure_cfg
        active = (
            self.pump_failure_until is not None
            and now < self.pump_failure_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.pump_failure_drift[vital] = round(
                    self.pump_failure_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.pump_failure_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.pump_failure_drift):
                drift = self.pump_failure_drift[vital]
                if abs(drift) <= step:
                    self.pump_failure_drift.pop(vital, None)
                elif drift > 0:
                    self.pump_failure_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.pump_failure_drift[vital] = round(
                        drift + step, 3
                    )

    def _step_ventilator_failure(self, now, dt=1.0):
        """Grow or recover the ventilator-failure drift for
        this tick.

        Only a bed with a ventilator is affected: while the
        ventilator is down, each configured vital drifts by its
        rate per second — a real deterioration, not a sensor
        error, so the alarms and the NEWS2 score see it exactly
        like a patient losing ventilatory support would. Once
        the ventilator is running again the drift shrinks by the
        event's ``recovery_rate`` per second until the patient
        is back to their walked vitals. The drift is pure
        arithmetic on dt — no RNG — so a seeded run reproduces
        it exactly. A bed with no ventilator never drifts; a
        ventilator failure on it is recorded in the summary but
        changes no vitals.
        """
        if self.ventilator_failure_cfg is None or not self.on_ventilator:
            return
        cfg = self.ventilator_failure_cfg
        active = (
            self.ventilator_failure_until is not None
            and now < self.ventilator_failure_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.ventilator_failure_drift[vital] = round(
                    self.ventilator_failure_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.ventilator_failure_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.ventilator_failure_drift):
                drift = self.ventilator_failure_drift[vital]
                if abs(drift) <= step:
                    self.ventilator_failure_drift.pop(vital, None)
                elif drift > 0:
                    self.ventilator_failure_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.ventilator_failure_drift[vital] = round(
                        drift + step, 3
                    )

    def _step_dialysis_failure(self, now, dt=1.0):
        """Grow or recover the dialysis-failure drift for
        this tick.

        Only a bed on dialysis is affected: while the machine
        is down, each configured vital drifts by its rate per
        second — a real deterioration, not a sensor error, so
        the alarms and the NEWS2 score see it exactly like a
        patient losing renal replacement would. Once the
        machine is running again the drift shrinks by the
        event's ``recovery_rate`` per second until the patient
        is back to their walked vitals. The drift is pure
        arithmetic on dt — no RNG — so a seeded run reproduces
        it exactly. A bed not on dialysis never drifts; a
        dialysis failure on it is recorded in the summary but
        changes no vitals.
        """
        if self.dialysis_failure_cfg is None or not self.on_dialysis:
            return
        cfg = self.dialysis_failure_cfg
        active = (
            self.dialysis_failure_until is not None
            and now < self.dialysis_failure_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.dialysis_failure_drift[vital] = round(
                    self.dialysis_failure_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.dialysis_failure_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.dialysis_failure_drift):
                drift = self.dialysis_failure_drift[vital]
                if abs(drift) <= step:
                    self.dialysis_failure_drift.pop(vital, None)
                elif drift > 0:
                    self.dialysis_failure_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.dialysis_failure_drift[vital] = round(
                        drift + step, 3
                    )

    def _step_cardiac_arrest(self, now, dt=1.0):
        """Grow or recover the cardiac-arrest drift for this
        tick.

        Any patient can arrest, so there is no device to gate
        on: while the arrest runs, each configured vital drifts
        by its rate per second — a real arrest, not a sensor
        error, so the alarms and the NEWS2 score see it exactly
        like a patient whose heart has stopped would. Once the
        arrest is over the drift shrinks by the event's
        ``recovery_rate`` per second until the patient is back
        to their walked vitals. The drift is pure arithmetic
        on dt — no RNG — so a seeded run reproduces it
        exactly.
        """
        if self.cardiac_arrest_cfg is None:
            return
        cfg = self.cardiac_arrest_cfg
        active = (
            self.cardiac_arrest_until is not None
            and now < self.cardiac_arrest_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.cardiac_arrest_drift[vital] = round(
                    self.cardiac_arrest_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.cardiac_arrest_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.cardiac_arrest_drift):
                drift = self.cardiac_arrest_drift[vital]
                if abs(drift) <= step:
                    self.cardiac_arrest_drift.pop(vital, None)
                elif drift > 0:
                    self.cardiac_arrest_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.cardiac_arrest_drift[vital] = round(
                        drift + step, 3
                    )

    def _step_sepsis(self, now, dt=1.0):
        """Grow or recover the sepsis-deterioration drift for
        this tick.

        Any patient can go septic, so there is no device to
        gate on: while the deterioration runs, each configured
        vital drifts by its rate per second — a real
        deterioration, not a sensor error, so the alarms and
        the NEWS2 score see it exactly like a patient going
        septic would. Once the deterioration is over the drift
        shrinks by the event's ``recovery_rate`` per second
        until the patient is back to their walked vitals. The
        drift is pure arithmetic on dt — no RNG — so a seeded
        run reproduces it exactly.
        """
        if self.sepsis_cfg is None:
            return
        cfg = self.sepsis_cfg
        active = (
            self.sepsis_until is not None
            and now < self.sepsis_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.sepsis_drift[vital] = round(
                    self.sepsis_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.sepsis_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.sepsis_drift):
                drift = self.sepsis_drift[vital]
                if abs(drift) <= step:
                    self.sepsis_drift.pop(vital, None)
                elif drift > 0:
                    self.sepsis_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.sepsis_drift[vital] = round(
                        drift + step, 3
                    )

    def _step_anaphylaxis(self, now, dt=1.0):
        """Grow or recover the anaphylaxis drift for this
        tick.

        Any patient can react, so there is no device to
        gate on: while the reaction runs, each configured
        vital drifts by its rate per second — a real
        reaction, not a sensor error, so the alarms and
        the NEWS2 score see it exactly like a patient
        reacting would. Once the reaction is over the drift
        shrinks by the event's ``recovery_rate`` per second
        until the patient is back to their walked vitals. The
        drift is pure arithmetic on dt — no RNG — so a seeded
        run reproduces it exactly.
        """
        if self.anaphylaxis_cfg is None:
            return
        cfg = self.anaphylaxis_cfg
        active = (
            self.anaphylaxis_until is not None
            and now < self.anaphylaxis_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.anaphylaxis_drift[vital] = round(
                    self.anaphylaxis_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.anaphylaxis_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.anaphylaxis_drift):
                drift = self.anaphylaxis_drift[vital]
                if abs(drift) <= step:
                    self.anaphylaxis_drift.pop(vital, None)
                elif drift > 0:
                    self.anaphylaxis_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.anaphylaxis_drift[vital] = round(
                        drift + step, 3
                    )

    def _step_hemorrhage(self, now, dt=1.0):
        """Grow or recover the hemorrhage drift for this
        tick.

        Any patient can bleed, so there is no device to
        gate on: while the bleeding runs, each configured
        vital drifts by its rate per second — a real bleed,
        not a sensor error, so the alarms and the NEWS2
        score see it exactly like a patient bleeding would.
        Once the bleeding is controlled the drift shrinks by
        the event's ``recovery_rate`` per second until the
        patient is back to their walked vitals. The drift is
        pure arithmetic on dt — no RNG — so a seeded run
        reproduces it exactly.
        """
        if self.hemorrhage_cfg is None:
            return
        cfg = self.hemorrhage_cfg
        active = (
            self.hemorrhage_until is not None
            and now < self.hemorrhage_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.hemorrhage_drift[vital] = round(
                    self.hemorrhage_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.hemorrhage_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.hemorrhage_drift):
                drift = self.hemorrhage_drift[vital]
                if abs(drift) <= step:
                    self.hemorrhage_drift.pop(vital, None)
                elif drift > 0:
                    self.hemorrhage_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.hemorrhage_drift[vital] = round(
                        drift + step, 3
                    )


    def _step_cold_exposure(self, now, dt=1.0):
        """Grow or recover the cold-exposure drift for this
        tick.

        Any patient can be left cold, so there is no device
        to gate on: while the exposure runs, each configured
        vital drifts by its rate per second — a real
        cooling, not a sensor error, so the alarms and the
        NEWS2 score see it exactly like a patient genuinely
        cooling would. Once the patient is rewarmed the
        drift shrinks by the event's ``recovery_rate`` per
        second until the patient is back to their walked
        vitals. The drift is pure arithmetic on dt — no RNG
        — so a seeded run reproduces it exactly.
        """
        if self.cold_exposure_cfg is None:
            return
        cfg = self.cold_exposure_cfg
        active = (
            self.cold_exposure_until is not None
            and now < self.cold_exposure_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.cold_exposure_drift[vital] = round(
                    self.cold_exposure_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.cold_exposure_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.cold_exposure_drift):
                drift = self.cold_exposure_drift[vital]
                if abs(drift) <= step:
                    self.cold_exposure_drift.pop(vital, None)
                elif drift > 0:
                    self.cold_exposure_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.cold_exposure_drift[vital] = round(
                        drift + step, 3
                    )


    def _step_heat_exposure(self, now, dt=1.0):
        """Grow or recover the heat-exposure drift for this
        tick.

        Any patient can be left in the heat, so there is no
        device to gate on: while the exposure runs, each
        configured vital drifts by its rate per second — a
        real overheating, not a sensor error, so the alarms
        and the NEWS2 score see it exactly like a patient
        genuinely overheating would. Once the patient is
        cooled the drift shrinks by the event's
        ``recovery_rate`` per second until the patient is
        back to their walked vitals. The drift is pure
        arithmetic on dt — no RNG — so a seeded run
        reproduces it exactly.
        """
        if self.heat_exposure_cfg is None:
            return
        cfg = self.heat_exposure_cfg
        active = (
            self.heat_exposure_until is not None
            and now < self.heat_exposure_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.heat_exposure_drift[vital] = round(
                    self.heat_exposure_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.heat_exposure_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.heat_exposure_drift):
                drift = self.heat_exposure_drift[vital]
                if abs(drift) <= step:
                    self.heat_exposure_drift.pop(vital, None)
                elif drift > 0:
                    self.heat_exposure_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.heat_exposure_drift[vital] = round(
                        drift + step, 3
                    )

    def _step_smoke_inhalation(self, now, dt=1.0):
        """Grow or recover the smoke-inhalation drift for
        this tick.

        Any patient can breathe smoke, so there is no
        device to gate on: while the smoke lasts, each
        configured vital drifts by its rate per second — a
        real desaturation, not a sensor error, so the
        alarms and the NEWS2 score see it exactly like a
        patient genuinely suffering smoke inhalation
        would. Once the patient is moved to clean air the
        drift shrinks by the event's ``recovery_rate`` per
        second until the patient is back to their walked
        vitals. The drift is pure arithmetic on dt — no
        RNG — so a seeded run reproduces it exactly.
        """
        if self.smoke_inhalation_cfg is None:
            return
        cfg = self.smoke_inhalation_cfg
        active = (
            self.smoke_inhalation_until is not None
            and now < self.smoke_inhalation_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.smoke_inhalation_drift[vital] = round(
                    self.smoke_inhalation_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.smoke_inhalation_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.smoke_inhalation_drift):
                drift = self.smoke_inhalation_drift[vital]
                if abs(drift) <= step:
                    self.smoke_inhalation_drift.pop(vital, None)
                elif drift > 0:
                    self.smoke_inhalation_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.smoke_inhalation_drift[vital] = round(
                        drift + step, 3
                    )

    def _step_opioid_overdose(self, now, dt=1.0):
        """Grow or recover the opioid-overdose drift for
        this tick.

        Any patient given opioids can overdose, so there
        is no device to gate on: while the overdose lasts,
        each configured vital drifts by its rate per second
        — a real respiratory depression, not a sensor
        error, so the alarms and the NEWS2 score see it
        exactly like a patient genuinely overdosing would.
        Once the overdose is reversed the drift shrinks by
        the event's ``recovery_rate`` per second until the
        patient is back to their walked vitals. The drift
        is pure arithmetic on dt — no RNG — so a seeded run
        reproduces it exactly.
        """
        if self.opioid_overdose_cfg is None:
            return
        cfg = self.opioid_overdose_cfg
        active = (
            self.opioid_overdose_until is not None
            and now < self.opioid_overdose_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.opioid_overdose_drift[vital] = round(
                    self.opioid_overdose_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.opioid_overdose_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.opioid_overdose_drift):
                drift = self.opioid_overdose_drift[vital]
                if abs(drift) <= step:
                    self.opioid_overdose_drift.pop(vital, None)
                elif drift > 0:
                    self.opioid_overdose_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.opioid_overdose_drift[vital] = round(
                        drift + step, 3
                    )

    def _step_pulmonary_embolism(self, now, dt=1.0):
        """Grow or recover the pulmonary-embolism drift
        for this tick.

        Any patient can throw a clot, so there is no
        device to gate on: while the embolism lasts, each
        configured vital drifts by its rate per second —
        a real obstruction, not a sensor error, so the
        alarms and the NEWS2 score see it exactly like a
        patient genuinely embolising would. Once the
        embolism is treated the drift shrinks by the
        event's ``recovery_rate`` per second until the
        patient is back to their walked vitals. The drift
        is pure arithmetic on dt — no RNG — so a seeded
        run reproduces it exactly.
        """
        if self.pulmonary_embolism_cfg is None:
            return
        cfg = self.pulmonary_embolism_cfg
        active = (
            self.pulmonary_embolism_until is not None
            and now < self.pulmonary_embolism_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.pulmonary_embolism_drift[vital] = round(
                    self.pulmonary_embolism_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.pulmonary_embolism_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.pulmonary_embolism_drift):
                drift = self.pulmonary_embolism_drift[vital]
                if abs(drift) <= step:
                    self.pulmonary_embolism_drift.pop(vital, None)
                elif drift > 0:
                    self.pulmonary_embolism_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.pulmonary_embolism_drift[vital] = round(
                        drift + step, 3
                    )

    def _step_stroke(self, now, dt=1.0):
        """Grow or recover the stroke drift for this tick.

        Any patient can have a stroke, so there is no
        device to gate on: while the stroke lasts, each
        configured vital drifts by its rate per second —
        a real brain injury, not a sensor error, so the
        alarms and the NEWS2 score see it exactly like a
        patient genuinely having a stroke would. Once
        the stroke is treated the drift shrinks by the
        event's ``recovery_rate`` per second until the
        patient is back to their walked vitals. The
        drift is pure arithmetic on dt — no RNG — so a
        seeded run reproduces it exactly.
        """
        if self.stroke_cfg is None:
            return
        cfg = self.stroke_cfg
        active = (
            self.stroke_until is not None
            and now < self.stroke_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.stroke_drift[vital] = round(
                    self.stroke_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.stroke_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.stroke_drift):
                drift = self.stroke_drift[vital]
                if abs(drift) <= step:
                    self.stroke_drift.pop(vital, None)
                elif drift > 0:
                    self.stroke_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.stroke_drift[vital] = round(
                        drift + step, 3
                    )


    def _step_hypoglycemia(self, now, dt=1.0):
        """Grow or recover the hypoglycemia drift.

        Any patient can become hypoglycemic, so there
        is no device to gate on: while it lasts, each
        configured vital drifts by its rate per second
        — a real metabolic crash, not a sensor error,
        so the alarms and the NEWS2 score see it
        exactly like a patient genuinely hypoglycemic
        would. Once glucose is given the drift shrinks
        by the event's ``recovery_rate`` per second
        until the patient is back to their walked
        vitals. The drift is pure arithmetic on dt —
        no RNG — so a seeded run reproduces it exactly.
        """
        if self.hypoglycemia_cfg is None:
            return
        cfg = self.hypoglycemia_cfg
        active = (
            self.hypoglycemia_until is not None
            and now < self.hypoglycemia_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.hypoglycemia_drift[vital] = round(
                    self.hypoglycemia_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.hypoglycemia_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.hypoglycemia_drift):
                drift = self.hypoglycemia_drift[vital]
                if abs(drift) <= step:
                    self.hypoglycemia_drift.pop(vital, None)
                elif drift > 0:
                    self.hypoglycemia_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.hypoglycemia_drift[vital] = round(
                        drift + step, 3
                    )


    def _step_hyperkalemia(self, now, dt=1.0):
        """Grow or recover the hyperkalemia drift.

        Any patient can become hyperkalemic, so there
        is no device to gate on: while it lasts, each
        configured vital drifts by its rate per second
        — a real electrolyte emergency, not a sensor
        error, so the alarms and the NEWS2 score see it
        exactly like a patient genuinely hyperkalemic
        would. Once potassium is shifted or removed the
        drift shrinks by the event's ``recovery_rate``
        per second until the patient is back to their
        walked vitals. The drift is pure arithmetic on
        dt — no RNG — so a seeded run reproduces it
        exactly.
        """
        if self.hyperkalemia_cfg is None:
            return
        cfg = self.hyperkalemia_cfg
        active = (
            self.hyperkalemia_until is not None
            and now < self.hyperkalemia_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.hyperkalemia_drift[vital] = round(
                    self.hyperkalemia_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.hyperkalemia_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.hyperkalemia_drift):
                drift = self.hyperkalemia_drift[vital]
                if abs(drift) <= step:
                    self.hyperkalemia_drift.pop(vital, None)
                elif drift > 0:
                    self.hyperkalemia_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.hyperkalemia_drift[vital] = round(
                        drift + step, 3
                    )

    def _step_status_epilepticus(self, now, dt=1.0):
        """Grow or recover the status-epilepticus drift.

        Any patient can seize, so there is no device to
        gate on: while it lasts, each configured vital
        drifts by its rate per second — a real
        neurological emergency, not a sensor error, so
        the alarms and the NEWS2 score see it exactly
        like a patient genuinely seizing would. Once the
        seizure is stopped the drift shrinks by the
        event's ``recovery_rate`` per second until the
        patient is back to their walked vitals. The
        drift is pure arithmetic on dt — no RNG — so a
        seeded run reproduces it exactly.
        """
        if self.status_epilepticus_cfg is None:
            return
        cfg = self.status_epilepticus_cfg
        active = (
            self.status_epilepticus_until is not None
            and now < self.status_epilepticus_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.status_epilepticus_drift[vital] = round(
                    self.status_epilepticus_drift.get(
                        vital, 0.0
                    )
                    + rate * dt,
                    3,
                )
        elif self.status_epilepticus_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.status_epilepticus_drift):
                drift = self.status_epilepticus_drift[vital]
                if abs(drift) <= step:
                    self.status_epilepticus_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.status_epilepticus_drift[vital] = (
                        round(drift - step, 3)
                    )
                else:
                    self.status_epilepticus_drift[vital] = (
                        round(drift + step, 3)
                    )

    def _step_diabetic_ketoacidosis(self, now, dt=1.0):
        """Grow or recover the diabetic-ketoacidosis drift.

        Any patient can develop ketoacidosis, so there
        is no device to gate on: while it lasts, each
        configured vital drifts by its rate per second —
        a real metabolic emergency, not a sensor error,
        so the alarms and the NEWS2 score see it exactly
        like a patient genuinely in ketoacidosis would.
        Once fluids and insulin close the anion gap the
        drift shrinks by the event's ``recovery_rate``
        per second until the patient is back to their
        walked vitals. The drift is pure arithmetic on
        dt — no RNG — so a seeded run reproduces it
        exactly.
        """
        if self.diabetic_ketoacidosis_cfg is None:
            return
        cfg = self.diabetic_ketoacidosis_cfg
        active = (
            self.diabetic_ketoacidosis_until is not None
            and now < self.diabetic_ketoacidosis_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.diabetic_ketoacidosis_drift[vital] = (
                    round(
                        self.diabetic_ketoacidosis_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.diabetic_ketoacidosis_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.diabetic_ketoacidosis_drift
            ):
                drift = self.diabetic_ketoacidosis_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.diabetic_ketoacidosis_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.diabetic_ketoacidosis_drift[vital] = (
                        round(drift - step, 3)
                    )
                else:
                    self.diabetic_ketoacidosis_drift[vital] = (
                        round(drift + step, 3)
                    )

    def _step_thyroid_storm(self, now, dt=1.0):
        """Grow or recover the thyroid-storm drift.

        Any patient can go into thyroid storm, so there
        is no device to gate on: while it lasts, each
        configured vital drifts by its rate per second —
        a real endocrine emergency, not a sensor error,
        so the alarms and the NEWS2 score see it exactly
        like a patient genuinely in thyroid storm would.
        Once beta blockade and antithyroid treatment
        bring the storm under control the drift shrinks
        by the event's ``recovery_rate`` per second until
        the patient is back to their walked vitals. The
        drift is pure arithmetic on dt — no RNG — so a
        seeded run reproduces it exactly.
        """
        if self.thyroid_storm_cfg is None:
            return
        cfg = self.thyroid_storm_cfg
        active = (
            self.thyroid_storm_until is not None
            and now < self.thyroid_storm_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.thyroid_storm_drift[vital] = round(
                    self.thyroid_storm_drift.get(vital, 0.0)
                    + rate * dt,
                    3,
                )
        elif self.thyroid_storm_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(self.thyroid_storm_drift):
                drift = self.thyroid_storm_drift[vital]
                if abs(drift) <= step:
                    self.thyroid_storm_drift.pop(vital, None)
                elif drift > 0:
                    self.thyroid_storm_drift[vital] = round(
                        drift - step, 3
                    )
                else:
                    self.thyroid_storm_drift[vital] = round(
                        drift + step, 3
                    )

    def _step_malignant_hyperthermia(self, now, dt=1.0):
        """Grow or recover the malignant-hyperthermia drift.

        Any patient can develop malignant hyperthermia
        after a triggering anaesthetic, so there is no
        device to gate on: while it lasts, each
        configured vital drifts by its rate per second —
        a real hypermetabolic crisis, not a sensor
        error, so the alarms and the NEWS2 score see it
        exactly like a patient genuinely in malignant
        hyperthermia. Once dantrolene and cooling treat
        the crisis the drift shrinks by the event's
        ``recovery_rate`` per second until the patient
        is back to their walked vitals. The drift is
        pure arithmetic on dt — no RNG — so a seeded
        run reproduces it exactly.
        """
        if self.malignant_hyperthermia_cfg is None:
            return
        cfg = self.malignant_hyperthermia_cfg
        active = (
            self.malignant_hyperthermia_until is not None
            and now < self.malignant_hyperthermia_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.malignant_hyperthermia_drift[vital] = (
                    round(
                        self.malignant_hyperthermia_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.malignant_hyperthermia_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.malignant_hyperthermia_drift
            ):
                drift = self.malignant_hyperthermia_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.malignant_hyperthermia_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.malignant_hyperthermia_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.malignant_hyperthermia_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_tension_pneumothorax(self, now, dt=1.0):
        """Grow or recover the tension-pneumothorax drift.

        Any patient can develop a tension
        pneumothorax after a pleural air leak, so there
        is no device to gate on: while it lasts, each
        configured vital drifts by its rate per second —
        a real lung collapse, not a sensor error, so
        the alarms and the NEWS2 score see it exactly
        like a patient genuinely with a tension
        pneumothorax. Once needle decompression and
        chest drainage relieve the tension the drift
        shrinks by the event's
        ``recovery_rate`` per second until the patient
        is back to their walked vitals. The drift is
        pure arithmetic on dt — no RNG — so a seeded
        run reproduces it exactly.
        """
        if self.tension_pneumothorax_cfg is None:
            return
        cfg = self.tension_pneumothorax_cfg
        active = (
            self.tension_pneumothorax_until is not None
            and now < self.tension_pneumothorax_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.tension_pneumothorax_drift[vital] = (
                    round(
                        self.tension_pneumothorax_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.tension_pneumothorax_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.tension_pneumothorax_drift
            ):
                drift = self.tension_pneumothorax_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.tension_pneumothorax_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.tension_pneumothorax_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.tension_pneumothorax_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_adrenal_crisis(self, now, dt=1.0):
        """Grow or recover the adrenal-crisis drift.

        Any patient can go into adrenal crisis when
        cortisol deficiency leaves vascular tone and
        volume unsupported, so there
        is no device to gate on: while it lasts, each
        configured vital drifts by its rate per second —
        a real circulatory collapse, not a sensor error, so
        the alarms and the NEWS2 score see it exactly
        like a patient genuinely in adrenal crisis.
        Once stress-dose hydrocortisone and fluids
        treat the crisis the drift
        shrinks by the event's
        ``recovery_rate`` per second until the patient
        is back to their walked vitals. The drift is
        pure arithmetic on dt — no RNG — so a seeded
        run reproduces it exactly.
        """
        if self.adrenal_crisis_cfg is None:
            return
        cfg = self.adrenal_crisis_cfg
        active = (
            self.adrenal_crisis_until is not None
            and now < self.adrenal_crisis_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.adrenal_crisis_drift[vital] = (
                    round(
                        self.adrenal_crisis_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.adrenal_crisis_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.adrenal_crisis_drift
            ):
                drift = self.adrenal_crisis_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.adrenal_crisis_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.adrenal_crisis_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.adrenal_crisis_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_cardiogenic_shock(self, now, dt=1.0):
        """Grow or recover the cardiogenic-shock drift.

        Any patient can go into cardiogenic shock when
        a failing heart can no longer maintain cardiac
        output, so there
        is no device to gate on: while it lasts, each
        configured vital drifts by its rate per second —
        a real pump failure, not a sensor error, so
        the alarms and the NEWS2 score see it exactly
        like a patient genuinely in cardiogenic shock.
        Once inotrope support and reperfusion
        stabilise the pump the drift
        shrinks by the event's
        ``recovery_rate`` per second until the patient
        is back to their walked vitals. The drift is
        pure arithmetic on dt — no RNG — so a seeded
        run reproduces it exactly.
        """
        if self.cardiogenic_shock_cfg is None:
            return
        cfg = self.cardiogenic_shock_cfg
        active = (
            self.cardiogenic_shock_until is not None
            and now < self.cardiogenic_shock_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.cardiogenic_shock_drift[vital] = (
                    round(
                        self.cardiogenic_shock_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.cardiogenic_shock_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.cardiogenic_shock_drift
            ):
                drift = self.cardiogenic_shock_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.cardiogenic_shock_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.cardiogenic_shock_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.cardiogenic_shock_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_pericardial_tamponade(self, now, dt=1.0):
        """Grow or recover the pericardial-tamponade drift.

        Any patient can develop pericardial tamponade
        when fluid in the pericardial sac compresses
        the heart and stops it filling, so there is no
        device to gate on: while it lasts, each
        configured vital drifts by its rate per second —
        a real filling failure, not a sensor error, so
        the alarms and the NEWS2 score see it exactly
        like a patient genuinely in pericardial
        tamponade. Once pericardiocentesis drains the
        sac the drift shrinks by the event's
        ``recovery_rate`` per second until the patient
        is back to their walked vitals. The drift is
        pure arithmetic on dt — no RNG — so a seeded
        run reproduces it exactly.
        """
        if self.pericardial_tamponade_cfg is None:
            return
        cfg = self.pericardial_tamponade_cfg
        active = (
            self.pericardial_tamponade_until is not None
            and now < self.pericardial_tamponade_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.pericardial_tamponade_drift[vital] = (
                    round(
                        self.pericardial_tamponade_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.pericardial_tamponade_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.pericardial_tamponade_drift
            ):
                drift = self.pericardial_tamponade_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.pericardial_tamponade_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.pericardial_tamponade_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.pericardial_tamponade_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_asthma_exacerbation(self, now, dt=1.0):
        """Grow or recover the asthma-exacerbation drift.

        Any patient can develop a severe asthma
        exacerbation when narrowed, inflamed airways
        obstruct airflow, so there is no device to gate
        on: while it lasts, each configured vital drifts
        by its rate per second — a real airflow
        obstruction, not a sensor error, so the alarms
        and the NEWS2 score see it exactly like a patient
        genuinely in a severe asthma exacerbation. Once
        bronchodilators and steroids open the airways the
        drift shrinks by the event's ``recovery_rate``
        per second until the patient is back to their
        walked vitals. The drift is pure arithmetic on
        dt — no RNG — so a seeded run reproduces it
        exactly.
        """
        if self.asthma_exacerbation_cfg is None:
            return
        cfg = self.asthma_exacerbation_cfg
        active = (
            self.asthma_exacerbation_until is not None
            and now < self.asthma_exacerbation_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.asthma_exacerbation_drift[vital] = (
                    round(
                        self.asthma_exacerbation_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.asthma_exacerbation_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.asthma_exacerbation_drift
            ):
                drift = self.asthma_exacerbation_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.asthma_exacerbation_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.asthma_exacerbation_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.asthma_exacerbation_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_serotonin_syndrome(self, now, dt=1.0):
        """Grow or recover the serotonin-syndrome drift.

        Any patient can develop a severe serotonin
        syndrome when excess serotonergic activity
        drives hyperthermia, so there is no device to gate
        on: while it lasts, each configured vital drifts
        by its rate per second — a real hyperthermia,
        not a sensor error, so the alarms
        and the NEWS2 score see it exactly like a patient
        genuinely in a severe serotonin syndrome. Once
        benzodiazepines and cooling settle it the
        drift shrinks by the event's ``recovery_rate``
        per second until the patient is back to their
        walked vitals. The drift is pure arithmetic on
        dt — no RNG — so a seeded run reproduces it
        exactly.
        """
        if self.serotonin_syndrome_cfg is None:
            return
        cfg = self.serotonin_syndrome_cfg
        active = (
            self.serotonin_syndrome_until is not None
            and now < self.serotonin_syndrome_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.serotonin_syndrome_drift[vital] = (
                    round(
                        self.serotonin_syndrome_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.serotonin_syndrome_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.serotonin_syndrome_drift
            ):
                drift = self.serotonin_syndrome_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.serotonin_syndrome_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.serotonin_syndrome_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.serotonin_syndrome_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_myocardial_infarction(self, now, dt=1.0):
        """Grow or recover the myocardial-infarction drift.

        Any patient can develop a myocardial
        infarction when a blocked coronary artery
        starves the heart muscle, so no device gates
        on: while it lasts, each configured vital drifts
        by its rate per second — a real infarction,
        not a sensor error, so the alarms
        and the NEWS2 score see it exactly like a patient
        genuinely having a myocardial infarction. Once
        reperfusion therapy settles it the
        drift shrinks by the event's ``recovery_rate``
        per second until the patient is back to their
        walked vitals. The drift is pure arithmetic on
        dt — no RNG — so a seeded run reproduces it
        exactly.
        """
        if self.myocardial_infarction_cfg is None:
            return
        cfg = self.myocardial_infarction_cfg
        active = (
            self.myocardial_infarction_until is not None
            and now < self.myocardial_infarction_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.myocardial_infarction_drift[vital] = (
                    round(
                        self.myocardial_infarction_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.myocardial_infarction_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.myocardial_infarction_drift
            ):
                drift = self.myocardial_infarction_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.myocardial_infarction_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.myocardial_infarction_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.myocardial_infarction_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_aortic_dissection(self, now, dt=1.0):
        """Grow or recover the aortic-dissection drift.

        Any patient can develop an aortic dissection
        when an intimal tear splits the aortic wall,
        so no device gates on: while it lasts, each
        configured vital drifts by its rate per
        second — a real dissection, not a sensor
        error, so the alarms and the NEWS2 score see
        it exactly like a patient genuinely having an
        aortic dissection. Once impulse control and
        repair settle it the drift shrinks by the
        event's ``recovery_rate`` per second until the
        patient is back to their walked vitals. The
        drift is pure arithmetic on dt — no RNG — so
        a seeded run reproduces it exactly.
        """
        if self.aortic_dissection_cfg is None:
            return
        cfg = self.aortic_dissection_cfg
        active = (
            self.aortic_dissection_until is not None
            and now < self.aortic_dissection_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.aortic_dissection_drift[vital] = (
                    round(
                        self.aortic_dissection_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.aortic_dissection_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.aortic_dissection_drift
            ):
                drift = self.aortic_dissection_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.aortic_dissection_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.aortic_dissection_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.aortic_dissection_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_carbon_monoxide_poisoning(self, now, dt=1.0):
        """Grow or recover the carbon-monoxide-poisoning drift.

        Any patient can be poisoned when carbon
        monoxide binds their haemoglobin, so no
        device gates on: while it lasts, each
        configured vital drifts by its rate per
        second — a real poisoning, not a sensor
        error, so the alarms and the NEWS2 score see
        it exactly like a patient genuinely poisoned
        (the falsely reassuring saturation included,
        when the config drifts no ``spo2``). Once
        removal from the source and high-flow oxygen
        settle it the drift shrinks by the event's
        ``recovery_rate`` per second until the
        patient is back to their walked vitals. The
        drift is pure arithmetic on dt — no RNG — so
        a seeded run reproduces it exactly.
        """
        if self.carbon_monoxide_poisoning_cfg is None:
            return
        cfg = self.carbon_monoxide_poisoning_cfg
        active = (
            self.carbon_monoxide_poisoning_until is not None
            and now < self.carbon_monoxide_poisoning_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.carbon_monoxide_poisoning_drift[vital] = (
                    round(
                        self.carbon_monoxide_poisoning_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.carbon_monoxide_poisoning_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.carbon_monoxide_poisoning_drift
            ):
                drift = self.carbon_monoxide_poisoning_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.carbon_monoxide_poisoning_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.carbon_monoxide_poisoning_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.carbon_monoxide_poisoning_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_bacterial_meningitis(self, now, dt=1.0):
        """Grow or recover the bacterial-meningitis drift.

        Any patient can develop meningitis when
        bacteria inflame their meninges, so no
        device gates on: while it lasts, each
        configured vital drifts by its rate per
        second — a real infection, not a sensor
        error, so the alarms and the NEWS2 score
        see it exactly like a patient genuinely
        developing meningitis. Once antibiotics
        and supportive care settle it the drift
        shrinks by the event's ``recovery_rate``
        per second until the patient is back to
        their walked vitals. The drift is pure
        arithmetic on dt — no RNG — so a seeded
        run reproduces it exactly.
        """
        if self.bacterial_meningitis_cfg is None:
            return
        cfg = self.bacterial_meningitis_cfg
        active = (
            self.bacterial_meningitis_until is not None
            and now < self.bacterial_meningitis_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.bacterial_meningitis_drift[vital] = (
                    round(
                        self.bacterial_meningitis_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.bacterial_meningitis_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.bacterial_meningitis_drift
            ):
                drift = self.bacterial_meningitis_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.bacterial_meningitis_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.bacterial_meningitis_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.bacterial_meningitis_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_acute_pancreatitis(self, now, dt=1.0):
        """Grow or recover the acute-pancreatitis drift.

        Any patient can develop pancreatitis when
        pancreatic enzymes inflame their pancreas, so no
        device gates on: while it lasts, each
        configured vital drifts by its rate per
        second — a real inflammation, not a sensor
        error, so the alarms and the NEWS2 score
        see it exactly like a patient genuinely
        developing pancreatitis. Once fluids, analgesia
        and supportive care settle it the drift
        shrinks by the event's ``recovery_rate``
        per second until the patient is back to
        their walked vitals. The drift is pure
        arithmetic on dt — no RNG — so a seeded
        run reproduces it exactly.
        """
        if self.acute_pancreatitis_cfg is None:
            return
        cfg = self.acute_pancreatitis_cfg
        active = (
            self.acute_pancreatitis_until is not None
            and now < self.acute_pancreatitis_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.acute_pancreatitis_drift[vital] = (
                    round(
                        self.acute_pancreatitis_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.acute_pancreatitis_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.acute_pancreatitis_drift
            ):
                drift = self.acute_pancreatitis_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.acute_pancreatitis_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.acute_pancreatitis_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.acute_pancreatitis_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_acute_cholecystitis(self, now, dt=1.0):
        """Grow or recover the acute-cholecystitis drift.

        Any patient can develop cholecystitis when
        an obstructed cystic duct inflames their gallbladder, so no
        device gates on: while it lasts, each
        configured vital drifts by its rate per
        second — a real inflammation, not a sensor
        error, so the alarms and the NEWS2 score
        see it exactly like a patient genuinely
        developing cholecystitis. Once antibiotics, fluids
        and supportive care settle it the drift
        shrinks by the event's ``recovery_rate``
        per second until the patient is back to
        their walked vitals. The drift is pure
        arithmetic on dt — no RNG — so a seeded
        run reproduces it exactly.
        """
        if self.acute_cholecystitis_cfg is None:
            return
        cfg = self.acute_cholecystitis_cfg
        active = (
            self.acute_cholecystitis_until is not None
            and now < self.acute_cholecystitis_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.acute_cholecystitis_drift[vital] = (
                    round(
                        self.acute_cholecystitis_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.acute_cholecystitis_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.acute_cholecystitis_drift
            ):
                drift = self.acute_cholecystitis_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.acute_cholecystitis_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.acute_cholecystitis_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.acute_cholecystitis_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_acute_appendicitis(self, now, dt=1.0):
        """Grow or recover the acute-appendicitis drift.

        Any patient can develop appendicitis when
        a blocked appendiceal lumen inflames their appendix, so no
        device gates on: while it lasts, each
        configured vital drifts by its rate per
        second — a real inflammation, not a sensor
        error, so the alarms and the NEWS2 score
        see it exactly like a patient genuinely
        developing appendicitis. Once antibiotics, fluids
        and surgical care settle it the drift
        shrinks by the event's ``recovery_rate``
        per second until the patient is back to
        their walked vitals. The drift is pure
        arithmetic on dt — no RNG — so a seeded
        run reproduces it exactly.
        """
        if self.acute_appendicitis_cfg is None:
            return
        cfg = self.acute_appendicitis_cfg
        active = (
            self.acute_appendicitis_until is not None
            and now < self.acute_appendicitis_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.acute_appendicitis_drift[vital] = (
                    round(
                        self.acute_appendicitis_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.acute_appendicitis_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.acute_appendicitis_drift
            ):
                drift = self.acute_appendicitis_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.acute_appendicitis_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.acute_appendicitis_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.acute_appendicitis_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_acute_diverticulitis(self, now, dt=1.0):
        """Grow or recover the acute-diverticulitis drift.

        Any patient can develop diverticulitis when
        infected colonic diverticula inflame their
        bowel wall, so no device gates on: while it
        lasts, each configured vital drifts by its
        rate per second — a real inflammation, not a
        sensor error, so the alarms and the NEWS2
        score see it exactly like a patient genuinely
        developing diverticulitis. Once antibiotics,
        fluids and bowel rest settle it the drift
        shrinks by the event's ``recovery_rate`` per
        second until the patient is back to their
        walked vitals. The drift is pure arithmetic
        on dt — no RNG — so a seeded run reproduces
        it exactly.
        """
        if self.acute_diverticulitis_cfg is None:
            return
        cfg = self.acute_diverticulitis_cfg
        active = (
            self.acute_diverticulitis_until is not None
            and now < self.acute_diverticulitis_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.acute_diverticulitis_drift[vital] = (
                    round(
                        self.acute_diverticulitis_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.acute_diverticulitis_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.acute_diverticulitis_drift
            ):
                drift = self.acute_diverticulitis_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.acute_diverticulitis_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.acute_diverticulitis_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.acute_diverticulitis_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_pyelonephritis(self, now, dt=1.0):
        """Grow or recover the pyelonephritis drift.

        Any patient can develop pyelonephritis when
        bacteria ascend the urinary tract and infect
        the kidney and renal pelvis, so no device
        gates on: while it lasts, each configured
        vital drifts by its rate per second — a
        real infection, not a sensor error, so the
        alarms and the NEWS2 score see it exactly
        like a patient genuinely developing
        pyelonephritis. Once antibiotics and fluids
        settle it the drift shrinks by the event's
        ``recovery_rate`` per second until the
        patient is back to their walked vitals. The
        drift is pure arithmetic on dt — no RNG —
        so a seeded run reproduces it exactly.
        """
        if self.pyelonephritis_cfg is None:
            return
        cfg = self.pyelonephritis_cfg
        active = (
            self.pyelonephritis_until is not None
            and now < self.pyelonephritis_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.pyelonephritis_drift[vital] = (
                    round(
                        self.pyelonephritis_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.pyelonephritis_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.pyelonephritis_drift
            ):
                drift = self.pyelonephritis_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.pyelonephritis_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.pyelonephritis_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.pyelonephritis_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_acute_pneumonia(self, now, dt=1.0):
        """Grow or recover the acute-pneumonia drift.

        Any patient can develop acute pneumonia
        when infection consolidates lung tissue
        and impairs gas exchange, so no device
        gates on: while it lasts, each configured
        vital drifts by its rate per second — a
        real infection, not a sensor error, so
        the alarms and the NEWS2 score see it
        exactly like a patient genuinely
        developing acute pneumonia. Once
        antibiotics and oxygen settle it the
        drift shrinks by the event's
        ``recovery_rate`` per second until the
        patient is back to their walked vitals.
        The drift is pure arithmetic on dt — no
        RNG — so a seeded run reproduces it
        exactly.
        """
        if self.acute_pneumonia_cfg is None:
            return
        cfg = self.acute_pneumonia_cfg
        active = (
            self.acute_pneumonia_until is not None
            and now < self.acute_pneumonia_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.acute_pneumonia_drift[vital] = (
                    round(
                        self.acute_pneumonia_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.acute_pneumonia_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.acute_pneumonia_drift
            ):
                drift = self.acute_pneumonia_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.acute_pneumonia_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.acute_pneumonia_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.acute_pneumonia_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_copd_exacerbation(self, now, dt=1.0):
        """Grow or recover the COPD-exacerbation drift.

        Any patient can have a COPD exacerbation
        when inflamed, narrowed airways and air
        trapping worsen ventilation, so no device
        gates on: while it lasts, each configured
        vital drifts by its rate per second — a
        real decompensation, not a sensor error, so the
        alarms and the NEWS2 score see it exactly
        like a patient genuinely having a COPD
        exacerbation. Once bronchodilators,
        steroids, and controlled oxygen settle it
        the drift shrinks by the event's
        ``recovery_rate`` per second until the
        patient is back to their walked vitals.
        The drift is pure arithmetic on dt — no
        RNG — so a seeded run reproduces it
        exactly.
        """
        if self.copd_exacerbation_cfg is None:
            return
        cfg = self.copd_exacerbation_cfg
        active = (
            self.copd_exacerbation_until is not None
            and now < self.copd_exacerbation_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.copd_exacerbation_drift[vital] = (
                    round(
                        self.copd_exacerbation_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.copd_exacerbation_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.copd_exacerbation_drift
            ):
                drift = self.copd_exacerbation_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.copd_exacerbation_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.copd_exacerbation_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.copd_exacerbation_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_acute_heart_failure(self, now, dt=1.0):
        """Grow or recover the acute-heart-failure drift.

        Any patient can be in acute heart failure
        when a failing left ventricle floods the lungs with pulmonary oedema, so no device
        gates on: while it lasts, each configured
        vital drifts by its rate per second — a
        real flare, not a sensor error, so the
        alarms and the NEWS2 score see it exactly
        like a patient genuinely in acute heart failure. Once diuretics, vasodilators, and oxygen settle it
        the drift shrinks by the event's
        ``recovery_rate`` per second until the
        patient is back to their walked vitals.
        The drift is pure arithmetic on dt — no
        RNG — so a seeded run reproduces it
        exactly.
        """
        if self.acute_heart_failure_cfg is None:
            return
        cfg = self.acute_heart_failure_cfg
        active = (
            self.acute_heart_failure_until is not None
            and now < self.acute_heart_failure_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.acute_heart_failure_drift[vital] = (
                    round(
                        self.acute_heart_failure_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.acute_heart_failure_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.acute_heart_failure_drift
            ):
                drift = self.acute_heart_failure_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.acute_heart_failure_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.acute_heart_failure_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.acute_heart_failure_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_alcohol_withdrawal(self, now, dt=1.0):
        """Grow or recover the alcohol-withdrawal drift.

        Any patient can be in alcohol withdrawal
        when abrupt abstinence
        unleashes a sympathetic surge, so no device
        gates on: while it lasts, each configured
        vital drifts by its rate per second — a
        real decompensation, not a sensor error, so the
        alarms and the NEWS2 score see it exactly
        like a patient genuinely in alcohol withdrawal. Once benzodiazepines and supportive care settle it
        the drift shrinks by the event's
        ``recovery_rate`` per second until the
        patient is back to their walked vitals.
        The drift is pure arithmetic on dt — no
        RNG — so a seeded run reproduces it
        exactly.
        """
        if self.alcohol_withdrawal_cfg is None:
            return
        cfg = self.alcohol_withdrawal_cfg
        active = (
            self.alcohol_withdrawal_until is not None
            and now < self.alcohol_withdrawal_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.alcohol_withdrawal_drift[vital] = (
                    round(
                        self.alcohol_withdrawal_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.alcohol_withdrawal_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.alcohol_withdrawal_drift
            ):
                drift = self.alcohol_withdrawal_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.alcohol_withdrawal_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.alcohol_withdrawal_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.alcohol_withdrawal_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_bowel_obstruction(self, now, dt=1.0):
        """Grow or recover the bowel-obstruction drift.

        Any patient can have a bowel obstruction
        when a blocked bowel
        traps fluid and gas, so no device
        gates on: while it lasts, each configured
        vital drifts by its rate per second — a
        real decompensation, not a sensor error, so the
        alarms and the NEWS2 score see it exactly
        like a patient genuinely with a bowel obstruction. Once nasogastric decompression, IV fluids, and surgery settle it
        the drift shrinks by the event's
        ``recovery_rate`` per second until the
        patient is back to their walked vitals.
        The drift is pure arithmetic on dt — no
        RNG — so a seeded run reproduces it
        exactly.
        """
        if self.bowel_obstruction_cfg is None:
            return
        cfg = self.bowel_obstruction_cfg
        active = (
            self.bowel_obstruction_until is not None
            and now < self.bowel_obstruction_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.bowel_obstruction_drift[vital] = (
                    round(
                        self.bowel_obstruction_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.bowel_obstruction_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.bowel_obstruction_drift
            ):
                drift = self.bowel_obstruction_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.bowel_obstruction_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.bowel_obstruction_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.bowel_obstruction_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_acute_kidney_injury(self, now, dt=1.0):
        """Grow or recover the acute-kidney-injury drift.

        Any patient can develop acute kidney injury
        when failing kidneys stop clearing fluid,
        acid, and potassium, so no device gates on:
        while it lasts, each configured vital drifts
        by its rate per second — a real
        decompensation, not a sensor error, so the
        alarms and the NEWS2 score see it exactly
        like a patient genuinely with acute kidney
        injury. Once fluids, stopping nephrotoxic
        drugs, and treating the cause settle it the
        drift shrinks by the event's
        ``recovery_rate`` per second until the
        patient is back to their walked vitals. The
        drift is pure arithmetic on dt — no RNG — so
        a seeded run reproduces it exactly.
        """
        if self.acute_kidney_injury_cfg is None:
            return
        cfg = self.acute_kidney_injury_cfg
        active = (
            self.acute_kidney_injury_until is not None
            and now < self.acute_kidney_injury_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.acute_kidney_injury_drift[vital] = (
                    round(
                        self.acute_kidney_injury_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.acute_kidney_injury_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.acute_kidney_injury_drift
            ):
                drift = self.acute_kidney_injury_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.acute_kidney_injury_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.acute_kidney_injury_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.acute_kidney_injury_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_acute_liver_failure(self, now, dt=1.0):
        """Grow or recover the acute_liver_failure drift.

        Any patient can develop acute_liver_failure
        when the failing liver stops clearing toxins,
        ammonia, and lactate, so no device gates on:
        while it lasts, each configured vital drifts
        by its rate per second — a real
        decompensation, not a sensor error, so the
        alarms and the NEWS2 score see it exactly
        like a patient genuinely with
        acute_liver_failure. Once liver support,
        correcting electrolytes, and treating the
        cause settle it the drift shrinks by the
        event's
        ``recovery_rate`` per second until the
        patient is back to their walked vitals. The
        drift is pure arithmetic on dt — no RNG — so
        a seeded run reproduces it exactly.
        """
        if self.acute_liver_failure_cfg is None:
            return
        cfg = self.acute_liver_failure_cfg
        active = (
            self.acute_liver_failure_until is not None
            and now < self.acute_liver_failure_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.acute_liver_failure_drift[vital] = (
                    round(
                        self.acute_liver_failure_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.acute_liver_failure_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.acute_liver_failure_drift
            ):
                drift = self.acute_liver_failure_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.acute_liver_failure_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.acute_liver_failure_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.acute_liver_failure_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_necrotizing_fasciitis(self, now, dt=1.0):
        """Grow or recover the necrotizing_fasciitis drift.

        Any patient can develop necrotizing_fasciitis
        when the infection destroys fascia and soft
        tissue and releases toxins, so no device gates on:
        while it lasts, each configured vital drifts
        by its rate per second — a real
        decompensation, not a sensor error, so the
        alarms and the NEWS2 score see it exactly
        like a patient genuinely with
        necrotizing_fasciitis. Once urgent surgical debridement,
        broad-spectrum antibiotics, and fluids
        settle it the drift shrinks by the
        event's
        ``recovery_rate`` per second until the
        patient is back to their walked vitals. The
        drift is pure arithmetic on dt — no RNG — so
        a seeded run reproduces it exactly.
        """
        if self.necrotizing_fasciitis_cfg is None:
            return
        cfg = self.necrotizing_fasciitis_cfg
        active = (
            self.necrotizing_fasciitis_until is not None
            and now < self.necrotizing_fasciitis_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.necrotizing_fasciitis_drift[vital] = (
                    round(
                        self.necrotizing_fasciitis_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.necrotizing_fasciitis_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.necrotizing_fasciitis_drift
            ):
                drift = self.necrotizing_fasciitis_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.necrotizing_fasciitis_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.necrotizing_fasciitis_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.necrotizing_fasciitis_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_toxic_shock_syndrome(self, now, dt=1.0):
        """Grow or recover the toxic_shock_syndrome drift.

        Any patient can develop toxic_shock_syndrome
        when the toxins flood the patient's whole
        circulation and dilate vessels, so no device gates on:
        while it lasts, each configured vital drifts
        by its rate per second — a real
        decompensation, not a sensor error, so the
        alarms and the NEWS2 score see it exactly
        like a patient genuinely with
        toxic_shock_syndrome. Once source control and clindamycin,
        antibiotics, fluids, and vasopressors
        settle it the drift shrinks by the
        event's
        ``recovery_rate`` per second until the
        patient is back to their walked vitals. The
        drift is pure arithmetic on dt — no RNG — so
        a seeded run reproduces it exactly.
        """
        if self.toxic_shock_syndrome_cfg is None:
            return
        cfg = self.toxic_shock_syndrome_cfg
        active = (
            self.toxic_shock_syndrome_until is not None
            and now < self.toxic_shock_syndrome_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.toxic_shock_syndrome_drift[vital] = (
                    round(
                        self.toxic_shock_syndrome_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.toxic_shock_syndrome_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.toxic_shock_syndrome_drift
            ):
                drift = self.toxic_shock_syndrome_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.toxic_shock_syndrome_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.toxic_shock_syndrome_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.toxic_shock_syndrome_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_myxedema_coma(self, now, dt=1.0):
        """Grow or recover the myxedema_coma drift.

        Any patient can develop myxedema_coma
        when severe hypothyroidism slows
        metabolism and blunts ventilatory drive,
        so no device gates on: while it lasts,
        each configured vital drifts by its rate
        per second — a real decompensation, not
        a sensor error, so the alarms and the
        NEWS2 score see it exactly like a patient
        genuinely with myxedema_coma. Once
        levothyroxine, hydrocortisone, passive
        rewarming, and ventilatory support
        settle it the drift shrinks by the
        event's ``recovery_rate`` per second
        until the patient is back to their
        walked vitals. The drift is pure
        arithmetic on dt — no RNG — so a seeded
        run reproduces it exactly.
        """
        if self.myxedema_coma_cfg is None:
            return
        cfg = self.myxedema_coma_cfg
        active = (
            self.myxedema_coma_until is not None
            and now < self.myxedema_coma_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.myxedema_coma_drift[vital] = (
                    round(
                        self.myxedema_coma_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.myxedema_coma_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.myxedema_coma_drift
            ):
                drift = self.myxedema_coma_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.myxedema_coma_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.myxedema_coma_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.myxedema_coma_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_acute_respiratory_distress_syndrome(self, now, dt=1.0):
        """Grow or recover the acute_respiratory_distress_syndrome drift.

        Any patient can develop
        acute_respiratory_distress_syndrome when
        inflamed, fluid-filled alveoli impair
        gas exchange, so no device gates on:
        while it lasts, each configured vital
        drifts by its rate per second — a real
        decompensation, not a sensor error, so
        the alarms and the NEWS2 score see it
        exactly like a patient genuinely with
        acute_respiratory_distress_syndrome. Once
        lung-protective ventilation, PEEP, prone
        positioning, and treating the underlying
        cause settle it the drift shrinks by the
        event's ``recovery_rate`` per second
        until the patient is back to their
        walked vitals. The drift is pure
        arithmetic on dt — no RNG — so a seeded
        run reproduces it exactly.
        """
        if self.acute_respiratory_distress_syndrome_cfg is None:
            return
        cfg = self.acute_respiratory_distress_syndrome_cfg
        active = (
            self.acute_respiratory_distress_syndrome_until is not None
            and now < self.acute_respiratory_distress_syndrome_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.acute_respiratory_distress_syndrome_drift[vital] = (
                    round(
                        self.acute_respiratory_distress_syndrome_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.acute_respiratory_distress_syndrome_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.acute_respiratory_distress_syndrome_drift
            ):
                drift = self.acute_respiratory_distress_syndrome_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.acute_respiratory_distress_syndrome_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.acute_respiratory_distress_syndrome_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.acute_respiratory_distress_syndrome_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_hypertensive_emergency(self, now, dt=1.0):
        """Grow or recover the hypertensive_emergency drift.

        Any patient can develop
        hypertensive_emergency when
        blood pressure surges past the limits of
        autoregulation, so no device gates on:
        while it lasts, each configured vital
        drifts by its rate per second — a real
        decompensation, not a sensor error, so
        the alarms and the NEWS2 score see it
        exactly like a patient genuinely with
        hypertensive_emergency. Once
        controlled IV antihypertensive infusion,
        arterial-line monitoring, and treating the underlying
        cause settle it the drift shrinks by the
        event's ``recovery_rate`` per second
        until the patient is back to their
        walked vitals. The drift is pure
        arithmetic on dt — no RNG — so a seeded
        run reproduces it exactly.
        """
        if self.hypertensive_emergency_cfg is None:
            return
        cfg = self.hypertensive_emergency_cfg
        active = (
            self.hypertensive_emergency_until is not None
            and now < self.hypertensive_emergency_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.hypertensive_emergency_drift[vital] = (
                    round(
                        self.hypertensive_emergency_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.hypertensive_emergency_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.hypertensive_emergency_drift
            ):
                drift = self.hypertensive_emergency_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.hypertensive_emergency_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.hypertensive_emergency_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.hypertensive_emergency_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_neuroleptic_malignant_syndrome(self, now, dt=1.0):
        """Grow or recover the neuroleptic_malignant_syndrome drift.

        Any patient can develop
        neuroleptic_malignant_syndrome when
        dopamine blockade sets off lead-pipe
        rigidity and autonomic instability, so
        no device gates on: while it lasts,
        each configured vital drifts by its
        rate per second — a real
        decompensation, not a sensor error, so
        the alarms and the NEWS2 score see it
        exactly like a patient genuinely with
        neuroleptic_malignant_syndrome. Once
        stopping the dopamine antagonist,
        benzodiazepines, active cooling, and
        supportive care settle it the drift
        shrinks by the event's
        ``recovery_rate`` per second until the
        patient is back to their walked
        vitals. The drift is pure arithmetic
        on dt — no RNG — so a seeded run
        reproduces it exactly.
        """
        if self.neuroleptic_malignant_syndrome_cfg is None:
            return
        cfg = self.neuroleptic_malignant_syndrome_cfg
        active = (
            self.neuroleptic_malignant_syndrome_until is not None
            and now < self.neuroleptic_malignant_syndrome_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.neuroleptic_malignant_syndrome_drift[vital] = (
                    round(
                        self.neuroleptic_malignant_syndrome_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.neuroleptic_malignant_syndrome_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.neuroleptic_malignant_syndrome_drift
            ):
                drift = self.neuroleptic_malignant_syndrome_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.neuroleptic_malignant_syndrome_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.neuroleptic_malignant_syndrome_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.neuroleptic_malignant_syndrome_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_acute_mesenteric_ischemia(self, now, dt=1.0):
        """Grow or recover the acute_mesenteric_ischemia drift.

        Any patient can develop
        acute_mesenteric_ischemia when a
        mesenteric arterial occlusion
        starves the bowel of blood, so no
        device gates on: while it lasts,
        each configured vital drifts by its
        rate per second — a real
        decompensation, not a sensor error,
        so the alarms and the NEWS2 score
        see it exactly like a patient
        genuinely with
        acute_mesenteric_ischemia. Once
        anticoagulation, IV fluids,
        broad-spectrum antibiotics, and
        urgent revascularisation restore
        perfusion the drift shrinks by the
        event's ``recovery_rate`` per second
        until the patient is back to their
        walked vitals. The drift is pure
        arithmetic on dt — no RNG — so a
        seeded run reproduces it exactly.
        """
        if self.acute_mesenteric_ischemia_cfg is None:
            return
        cfg = self.acute_mesenteric_ischemia_cfg
        active = (
            self.acute_mesenteric_ischemia_until is not None
            and now < self.acute_mesenteric_ischemia_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.acute_mesenteric_ischemia_drift[vital] = (
                    round(
                        self.acute_mesenteric_ischemia_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.acute_mesenteric_ischemia_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.acute_mesenteric_ischemia_drift
            ):
                drift = self.acute_mesenteric_ischemia_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.acute_mesenteric_ischemia_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.acute_mesenteric_ischemia_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.acute_mesenteric_ischemia_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_acute_cholangitis(self, now, dt=1.0):
        """Grow or recover the acute_cholangitis drift.

        Any patient can develop
        acute_cholangitis when a
        infected bile-duct blockage
        traps infected bile under pressure, so no
        device gates on: while it lasts,
        each configured vital drifts by its
        rate per second — a real
        decompensation, not a sensor error,
        so the alarms and the NEWS2 score
        see it exactly like a patient
        genuinely with
        acute_cholangitis. Once
        IV fluids,
        broad-spectrum antibiotics, and
        urgent biliary drainage relieve
        obstruction the drift shrinks by the
        event's ``recovery_rate`` per second
        until the patient is back to their
        walked vitals. The drift is pure
        arithmetic on dt — no RNG — so a
        seeded run reproduces it exactly.
        """
        if self.acute_cholangitis_cfg is None:
            return
        cfg = self.acute_cholangitis_cfg
        active = (
            self.acute_cholangitis_until is not None
            and now < self.acute_cholangitis_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.acute_cholangitis_drift[vital] = (
                    round(
                        self.acute_cholangitis_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.acute_cholangitis_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.acute_cholangitis_drift
            ):
                drift = self.acute_cholangitis_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.acute_cholangitis_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.acute_cholangitis_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.acute_cholangitis_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_hemolytic_transfusion_reaction(self, now, dt=1.0):
        """Grow or recover the hemolytic_transfusion_reaction drift.

        Any patient can develop
        hemolytic_transfusion_reaction when a
        incompatible transfusion
        destroys transfused red cells, so no
        device gates on: while it lasts,
        each configured vital drifts by its
        rate per second — a real
        decompensation, not a sensor error,
        so the alarms and the NEWS2 score
        see it exactly like a patient
        genuinely with
        hemolytic_transfusion_reaction. Once
        stopping the transfusion,
        IV fluids, and
        supportive care halt
        hemolysis, the drift shrinks by the
        event's ``recovery_rate`` per second
        until the patient is back to their
        walked vitals. The drift is pure
        arithmetic on dt — no RNG — so a
        seeded run reproduces it exactly.
        """
        if self.hemolytic_transfusion_reaction_cfg is None:
            return
        cfg = self.hemolytic_transfusion_reaction_cfg
        active = (
            self.hemolytic_transfusion_reaction_until is not None
            and now < self.hemolytic_transfusion_reaction_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.hemolytic_transfusion_reaction_drift[vital] = (
                    round(
                        self.hemolytic_transfusion_reaction_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.hemolytic_transfusion_reaction_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.hemolytic_transfusion_reaction_drift
            ):
                drift = self.hemolytic_transfusion_reaction_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.hemolytic_transfusion_reaction_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.hemolytic_transfusion_reaction_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.hemolytic_transfusion_reaction_drift[
                        vital
                    ] = round(drift + step, 3)

    def _step_rhabdomyolysis(self, now, dt=1.0):
        """Grow or recover the rhabdomyolysis drift.

        Any patient can develop rhabdomyolysis
        when broken-down muscle releases myoglobin,
        potassium, and acid, so no device gates on:
        while it lasts, each configured vital drifts
        by its rate per second — a real
        decompensation, not a sensor error, so the
        alarms and the NEWS2 score see it exactly
        like a patient genuinely with
        rhabdomyolysis. Once aggressive IV fluids,
        correcting electrolytes, and treating the
        cause settle it the drift shrinks by the
        event's
        ``recovery_rate`` per second until the
        patient is back to their walked vitals. The
        drift is pure arithmetic on dt — no RNG — so
        a seeded run reproduces it exactly.
        """
        if self.rhabdomyolysis_cfg is None:
            return
        cfg = self.rhabdomyolysis_cfg
        active = (
            self.rhabdomyolysis_until is not None
            and now < self.rhabdomyolysis_until
        )
        if active:
            for vital, rate in cfg["drift"].items():
                self.rhabdomyolysis_drift[vital] = (
                    round(
                        self.rhabdomyolysis_drift.get(
                            vital, 0.0
                        )
                        + rate * dt,
                        3,
                    )
                )
        elif self.rhabdomyolysis_drift:
            step = cfg["recovery_rate"] * dt
            for vital in list(
                self.rhabdomyolysis_drift
            ):
                drift = self.rhabdomyolysis_drift[
                    vital
                ]
                if abs(drift) <= step:
                    self.rhabdomyolysis_drift.pop(
                        vital, None
                    )
                elif drift > 0:
                    self.rhabdomyolysis_drift[
                        vital
                    ] = round(drift - step, 3)
                else:
                    self.rhabdomyolysis_drift[
                        vital
                    ] = round(drift + step, 3)

    def reported_signs(self):
        """The vitals as the sensor reports them: true vitals
        plus the accumulated drift bias, clamped inside the
        plausible envelope so a runaway drift saturates at the
        edge of what a real monitor would ever show. A patient
        desaturating from a failed oxygen supply reports the
        walked SpO2 minus the deficit — a real fall, not a
        sensor error — and the deficit never pushes the reported
        SpO2 below the outage's floor, however far the walk
        wanders; the sensor-drift bias still shows in full
        whenever the deficit leaves room above the floor. A
        patient drifting off a stocked-out medication reports
        the walked vitals plus the medication drift — also a
        real change, so the alarms and the NEWS2 score see it
        exactly like the oxygen deficit. A patient drifting off
        a failed infusion pump reports the walked vitals plus
        the pump drift the same way. A patient drifting off a
        failed ventilator reports the walked vitals plus the
        ventilator drift the same way. A patient drifting off
        a failed dialysis machine reports the walked vitals
        plus the dialysis drift the same way. A patient in
        cardiac arrest reports the walked vitals plus the
        arrest drift the same way. A patient deteriorating
        with sepsis reports the walked vitals plus the
        sepsis drift the same way. A patient reacting
        reports the walked vitals plus the anaphylaxis
        drift the same way. A patient bleeding reports the
        walked vitals plus the hemorrhage drift the same
        way. A patient left cold reports the walked vitals
        plus the cold-exposure drift the same way. A patient
        left in the heat reports the walked vitals plus the
        heat-exposure drift the same way. A patient
        breathing smoke reports the walked vitals plus the
        smoke-inhalation drift the same way. A patient
        overdosing on opioids reports the walked vitals
        plus the opioid-overdose drift the same way. A
        patient with a pulmonary embolism reports the
        walked vitals plus the pulmonary-embolism drift
        the same way. A patient having a stroke reports
        the walked vitals plus the stroke drift the same
        way. A hypoglycemic patient reports the walked
        vitals plus the hypoglycemia drift the same
        way. A hyperkalemic patient reports the walked
        vitals plus the hyperkalemia drift the same
        way. A seizing patient reports the walked vitals
        plus the status-epilepticus drift the same
        way. A patient in ketoacidosis reports the
        walked vitals plus the diabetic-ketoacidosis
        drift the same way. A patient in thyroid storm
        reports the walked vitals plus the thyroid-storm
        drift the same way. A patient in malignant
        hyperthermia reports the walked vitals plus the
        malignant-hyperthermia drift the same way. A
        patient with a tension pneumothorax reports the
        walked vitals plus the tension-pneumothorax
        drift the same way. A patient in adrenal
        crisis reports the walked vitals plus the
        adrenal-crisis drift the same way. A patient in
        cardiogenic shock reports the walked vitals
        plus the cardiogenic-shock drift the same
        way. A patient in pericardial tamponade
        reports the walked vitals plus the
        pericardial-tamponade drift the same way. A
        patient in an asthma exacerbation reports the
        walked vitals plus the asthma-exacerbation
        drift the same way. A patient in serotonin
        syndrome reports the walked vitals plus the
        serotonin-syndrome drift the same way. A
        patient having a myocardial infarction
        reports the walked vitals plus the
        myocardial-infarction drift the same way. A
        patient having an aortic dissection reports
        the walked vitals plus the
        aortic-dissection drift the same way. A
        patient with carbon monoxide poisoning
        reports the walked vitals plus the
        carbon-monoxide-poisoning drift the same
        way. A patient with bacterial meningitis
        reports the walked vitals plus the
        bacterial-meningitis drift the same
        way."""
        out = {}
        for key, value in self.signs.items():
            lo, hi = PLAUSIBLE[key]
            v = value + self.sensor_drift.get(key, 0.0)
            v += self.med_stockout_drift.get(key, 0.0)
            v += self.pump_failure_drift.get(key, 0.0)
            v += self.ventilator_failure_drift.get(key, 0.0)
            v += self.dialysis_failure_drift.get(key, 0.0)
            v += self.cardiac_arrest_drift.get(key, 0.0)
            v += self.sepsis_drift.get(key, 0.0)
            v += self.anaphylaxis_drift.get(key, 0.0)
            v += self.hemorrhage_drift.get(key, 0.0)
            v += self.cold_exposure_drift.get(key, 0.0)
            v += self.heat_exposure_drift.get(key, 0.0)
            v += self.smoke_inhalation_drift.get(key, 0.0)
            v += self.opioid_overdose_drift.get(key, 0.0)
            v += self.pulmonary_embolism_drift.get(key, 0.0)
            v += self.stroke_drift.get(key, 0.0)
            v += self.hypoglycemia_drift.get(key, 0.0)
            v += self.hyperkalemia_drift.get(key, 0.0)
            v += self.status_epilepticus_drift.get(key, 0.0)
            v += self.diabetic_ketoacidosis_drift.get(
                key, 0.0
            )
            v += self.thyroid_storm_drift.get(key, 0.0)
            v += self.malignant_hyperthermia_drift.get(
                key, 0.0
            )
            v += self.tension_pneumothorax_drift.get(
                key, 0.0
            )
            v += self.adrenal_crisis_drift.get(
                key, 0.0
            )
            v += self.cardiogenic_shock_drift.get(
                key, 0.0
            )
            v += self.pericardial_tamponade_drift.get(
                key, 0.0
            )
            v += self.asthma_exacerbation_drift.get(
                key, 0.0
            )
            v += self.serotonin_syndrome_drift.get(
                key, 0.0
            )
            v += self.myocardial_infarction_drift.get(
                key, 0.0
            )
            v += self.aortic_dissection_drift.get(
                key, 0.0
            )
            v += self.carbon_monoxide_poisoning_drift.get(
                key, 0.0
            )
            v += self.bacterial_meningitis_drift.get(
                key, 0.0
            )
            v += self.acute_pancreatitis_drift.get(
                key, 0.0
            )
            v += self.acute_cholecystitis_drift.get(
                key, 0.0
            )
            v += self.acute_appendicitis_drift.get(
                key, 0.0
            )
            v += self.acute_diverticulitis_drift.get(
                key, 0.0
            )
            v += self.pyelonephritis_drift.get(
                key, 0.0
            )
            v += self.acute_pneumonia_drift.get(
                key, 0.0
            )
            v += self.copd_exacerbation_drift.get(
                key, 0.0
            )
            v += self.acute_heart_failure_drift.get(
                key, 0.0
            )
            v += self.alcohol_withdrawal_drift.get(
                key, 0.0
            )
            v += self.bowel_obstruction_drift.get(
                key, 0.0
            )
            v += self.acute_kidney_injury_drift.get(
                key, 0.0
            )
            v += self.acute_liver_failure_drift.get(
                key, 0.0
            )
            v += self.necrotizing_fasciitis_drift.get(
                key, 0.0
            )
            v += self.toxic_shock_syndrome_drift.get(
                key, 0.0
            )
            v += self.myxedema_coma_drift.get(
                key, 0.0
            )
            v += self.acute_respiratory_distress_syndrome_drift.get(
                key, 0.0
            )
            v += self.hypertensive_emergency_drift.get(
                key, 0.0
            )
            v += self.neuroleptic_malignant_syndrome_drift.get(
                key, 0.0
            )
            v += self.acute_mesenteric_ischemia_drift.get(
                key, 0.0
            )
            v += self.acute_cholangitis_drift.get(
                key, 0.0
            )
            v += self.hemolytic_transfusion_reaction_drift.get(
                key, 0.0
            )
            v += self.rhabdomyolysis_drift.get(
                key, 0.0
            )
            if key == "spo2" and self.oxygen_deficit > 0:
                floor = (
                    self.oxygen_outage_cfg["floor"]
                    if self.oxygen_outage_cfg is not None
                    else lo
                )
                deficit = min(
                    self.oxygen_deficit, max(0.0, v - floor)
                )
                v -= deficit
            out[key] = round(max(lo, min(hi, v)), 2)
        return out

    def sensor_drift_detail(self):
        """Per-bed sensor-drift state as plain JSON data.

        ``drift`` is the accumulated bias per vital (empty while
        the sensor is clean), ``drifting`` is True while any
        vital is off — so a client can tell a clean sensor from
        a drifted one at a glance.
        """
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "drift": dict(self.sensor_drift),
            "drifting": bool(self.sensor_drift),
        }

    def turnover_summary(self, now):
        """Per-bed turnover state and totals as plain JSON data."""
        return {
            "bed": self.bed_id,
            "state": self.state(now),
            "blocked": self.is_blocked(now),
            "blocked_reason": (
                self.blocked_reason if self.is_blocked(now) else None
            ),
            "cleaning_until": self.cleaning_until
            if self.state(now) == "cleaning"
            else None,
            "turnovers": self.turnovers,
            "total_cleaning_s": self.total_cleaning_s,
            "awaiting_cleaning": self.awaiting_cleaning,
            "discharge_expected_t": self.pending_since,
            "discharge_delays": self.discharge_delays,
            "total_discharge_delay_s": self.total_discharge_delay_s,
        }

    def tick(self, now, dt=1.0, load_factor=1.0):
        # A network outage ending this tick flushes the buffer
        # first, whatever else the monitor is doing: the link
        # returning delivers the buffered readings even for a
        # monitor that is dark, offline, or between patients.
        self._sync_network_backlog(now)
        self.raised_this_tick = []
        if self.cleaning_until is not None and now >= self.cleaning_until:
            self.cleaning_until = None
        if self.blocked_until is not None and now >= self.blocked_until:
            self.blocked_until = None
            self.blocked_reason = None
        if not self.admitted:
            return None
        # Lab results land whether or not the monitor is online:
        # the lab does not care if the bedside monitor is dark,
        # offline, or stale — so a result lands on time and goes
        # overdue on schedule, and only the overdue alarm itself
        # waits for a reading the monitor actually emits. The
        # transitions this tick (a result going overdue, or
        # landing after being overdue) are kept for the ward to
        # fire the lab-overdue hooks on.
        self.lab_overdue_transitions = self.labs.tick(now)
        # A power outage runs the monitor on battery until the
        # battery dies, then the monitor goes dark: no readings,
        # alarms neither raise nor clear, exactly like a dropout
        # — and it stays dark through its reboot once power
        # returns. The battery drains on wall-clock time from
        # when power first failed, so a bed that is offline or
        # stale this tick still runs its battery down. The
        # patient is untouched: their vitals keep walking,
        # unseen, and the walk resumes from where it was when
        # the monitor comes back.
        power = self._power_state(now)
        if power["state"] in ("dark", "rebooting"):
            if power["state"] == "dark" and power["outage_active"]:
                # The battery just died (or died earlier in this
                # outage): remember it, so the monitor waits out
                # its reboot once power returns instead of coming
                # straight back.
                self.power_went_dark = True
            self.power_dark_ticks += 1
            return None
        if power["state"] == "mains" and self.power_outage_until is not None:
            # The outage is over and the reboot is done (or the
            # battery never died): back on mains, clear the
            # outage state.
            self.power_outage_until = None
            self.power_outage_cfg = None
            self.power_outage_since = None
            self.power_went_dark = False
        on_battery = power["state"] == "battery"
        if self.offline_until is not None:
            if now < self.offline_until:
                return None
            self.offline_until = None

        if self.stale_until is not None and now < self.stale_until:
            if self.last_reading is not None:
                stale = dict(self.last_reading)
                stale["stale"] = True
                stale["t"] = round(now, 3)
                stale["on_battery"] = on_battery
                # A stale repeat is a re-transmission of the last
                # reading, not a new one: it is delivered only if
                # the link is up this tick, and it never grows the
                # backlog — the original reading already did.
                stale["delivered"] = not self._network_down(now)
                self.last_reading = stale
                return stale
            # No reading yet: fall through and generate one.
        self.stale_until = None

        if self.alarm_until is not None and now < self.alarm_until:
            for key, target in ALARM_TARGETS.items():
                self.signs[key] = round(
                    self.signs[key] + (target - self.signs[key]) * 0.35, 2
                )
        else:
            self.alarm_until = None
            self.signs = step(self.signs, self.profile, self.rng, dt, self.acuity)

        # An oxygen outage desaturates a patient on oxygen before
        # the reading is built, so this tick's reading, alarms,
        # and NEWS2 score already carry the fall — and a patient
        # recovering after the supply returns climbs back just
        # as fast. A patient not on oxygen is untouched.
        self._step_oxygen(now, dt)

        # A medication stockout drifts a patient who has missed a
        # dose of the stocked-out drug before the reading is
        # built, so this tick's reading, alarms, and NEWS2 score
        # already carry the drift — and a patient recovering
        # after the stock returns climbs back just as fast. A
        # patient with no dose due inside the window never drifts.
        self._step_med_stockout(now, dt)

        # An infusion pump failure drifts a patient whose
        # infusion has stopped before the reading is built, so
        # this tick's reading, alarms, and NEWS2 score already
        # carry the drift — and a patient recovering after the
        # pump restarts climbs back just as fast. A bed with no
        # infusion running never drifts.
        self._step_pump_failure(now, dt)

        # A ventilator failure drifts a patient whose ventilator
        # has stopped before the reading is built, so this
        # tick's reading, alarms, and NEWS2 score already carry
        # the drift — and a patient recovering after the
        # ventilator restarts climbs back just as fast. A bed
        # with no ventilator never drifts.
        self._step_ventilator_failure(now, dt)

        # A dialysis failure drifts a patient whose dialysis
        # machine has stopped before the reading is built, so
        # this tick's reading, alarms, and NEWS2 score already
        # carry the drift — and a patient recovering after the
        # machine restarts climbs back just as fast. A bed
        # not on dialysis never drifts.
        self._step_dialysis_failure(now, dt)

        # A cardiac arrest drifts a patient whose heart has
        # stopped before the reading is built, so this tick's
        # reading, alarms, and NEWS2 score already carry the
        # drift — and a patient recovering after the arrest
        # climbs back just as fast. Any patient can arrest.
        self._step_cardiac_arrest(now, dt)

        # Sepsis deterioration drifts a patient whose infection
        # has taken hold before the reading is built, so this
        # tick's reading, alarms, and NEWS2 score already carry
        # the drift — and a patient stabilising after the
        # deterioration ends climbs back just as fast. Any
        # patient can go septic.
        self._step_sepsis(now, dt)

        # Anaphylaxis drifts a patient whose allergic reaction
        # has taken hold before the reading is built, so this
        # tick's reading, alarms, and NEWS2 score already carry
        # the drift — and a patient stabilising after the
        # reaction ends climbs back just as fast. Any
        # patient can react.
        self._step_anaphylaxis(now, dt)

        # Hemorrhage drifts a patient who is bleeding before
        # the reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the drift —
        # and a patient stabilising after the bleeding is
        # controlled climbs back just as fast. Any patient
        # can bleed.
        self._step_hemorrhage(now, dt)

        # Cold exposure drifts a patient left exposed to the
        # cold before the reading is built, so this tick's
        # reading, alarms, and NEWS2 score already carry the
        # drift — and a patient rewarmed after the exposure
        # climbs back just as fast. Any patient can be left
        # cold.
        self._step_cold_exposure(now, dt)

        # Heat exposure drifts a patient left exposed to the
        # heat before the reading is built, so this tick's
        # reading, alarms, and NEWS2 score already carry the
        # drift — and a patient cooled after the exposure
        # climbs back just as fast. Any patient can be left
        # in the heat.
        self._step_heat_exposure(now, dt)

        # Smoke inhalation drifts a patient breathing smoke
        # before the reading is built, so this tick's
        # reading, alarms, and NEWS2 score already carry
        # the drift — and a patient moved to clean air
        # climbs back just as fast. Any patient can breathe
        # smoke.
        self._step_smoke_inhalation(now, dt)

        # An opioid overdose depresses a patient's breathing
        # before the reading is built, so this tick's
        # reading, alarms, and NEWS2 score already carry the
        # drift — and a patient whose overdose is reversed
        # climbs back just as fast. Any patient given
        # opioids can overdose.
        self._step_opioid_overdose(now, dt)

        # A pulmonary embolism obstructs the patient's
        # pulmonary arteries before the reading is built,
        # so this tick's reading, alarms, and NEWS2 score
        # already carry the drift — and a patient whose
        # embolism is treated climbs back just as fast.
        # Any patient can throw a clot.
        self._step_pulmonary_embolism(now, dt)

        # A stroke strikes the patient's brain before
        # the reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient whose stroke is treated
        # climbs back just as fast. Any patient can have
        # a stroke.
        self._step_stroke(now, dt)

        # Hypoglycemia crashes the patient's glucose
        # before the reading is built, so this tick's
        # reading, alarms, and NEWS2 score already carry
        # the drift — and a patient given glucose climbs
        # back just as fast. Any patient can become
        # hypoglycemic.
        self._step_hypoglycemia(now, dt)

        # Hyperkalemia climbs the patient's potassium
        # before the reading is built, so this tick's
        # reading, alarms, and NEWS2 score already carry
        # the drift — and a patient whose potassium is
        # treated climbs back just as fast. Any patient
        # can become hyperkalemic.
        self._step_hyperkalemia(now, dt)

        # Status epilepticus seizes the patient before
        # the reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient whose seizure is stopped
        # climbs back just as fast. Any patient can
        # seize.
        self._step_status_epilepticus(now, dt)

        # Diabetic ketoacidosis takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient whose anion gap closes
        # climbs back just as fast. Any patient can
        # develop it.
        self._step_diabetic_ketoacidosis(now, dt)

        # Thyroid storm takes hold before the reading is
        # built, so this tick's reading, alarms, and
        # NEWS2 score already carry the drift — and a
        # patient whose storm is brought under control
        # climbs back just as fast. Any patient can go
        # into it.
        self._step_thyroid_storm(now, dt)

        # Malignant hyperthermia takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient treated with dantrolene
        # and cooling climbs back just as fast. Any
        # patient can develop it.
        self._step_malignant_hyperthermia(now, dt)

        # Tension pneumothorax takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient relieved by needle
        # decompression and chest drainage climbs back
        # just as fast. Any
        # patient can develop it.
        self._step_tension_pneumothorax(now, dt)

        # Adrenal crisis takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient treated with
        # stress-dose hydrocortisone and fluids climbs
        # back just as fast. Any
        # patient can develop it.
        self._step_adrenal_crisis(now, dt)

        # Cardiogenic shock takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient stabilised by inotrope
        # support and reperfusion climbs back just as
        # fast. Any patient can develop it.
        self._step_cardiogenic_shock(now, dt)

        # Pericardial tamponade takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient drained by
        # pericardiocentesis climbs back just as fast.
        # Any patient can develop it.
        self._step_pericardial_tamponade(now, dt)

        # Asthma exacerbation takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient whose airways open on
        # bronchodilators and steroids climbs back just
        # as fast. Any patient can develop it.
        self._step_asthma_exacerbation(now, dt)

        # Serotonin syndrome takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient whose syndrome settles on
        # benzodiazepines and cooling climbs back just
        # as fast. Any patient can develop it.
        self._step_serotonin_syndrome(now, dt)

        # Myocardial infarction takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient whose infarction settles on
        # reperfusion therapy climbs back just
        # as fast. Any patient can develop it.
        self._step_myocardial_infarction(now, dt)

        # Aortic dissection takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient whose dissection
        # settles on impulse control and repair climbs
        # back just as fast. Any patient can develop
        # it.
        self._step_aortic_dissection(now, dt)

        # Carbon monoxide poisoning takes hold
        # before the reading is built, so this
        # tick's reading, alarms, and NEWS2 score
        # already carry the drift — and a patient
        # whose poisoning settles on removal and
        # high-flow oxygen climbs back just as fast.
        # Any patient can be poisoned.
        self._step_carbon_monoxide_poisoning(now, dt)

        # Bacterial meningitis takes hold before
        # the reading is built, so this tick's
        # reading, alarms, and NEWS2 score already
        # carry the drift — and a patient whose
        # meningitis settles on antibiotics and
        # supportive care climbs back just as
        # fast. Any patient can develop it.
        self._step_bacterial_meningitis(now, dt)

        # Acute pancreatitis takes hold before
        # the reading is built, so this tick's
        # reading, alarms, and NEWS2 score already
        # carry the drift — and a patient whose
        # pancreatitis settles on fluids, analgesia and
        # supportive care climbs back just as
        # fast. Any patient can develop it.
        self._step_acute_pancreatitis(now, dt)

        # Acute cholecystitis takes hold before
        # the reading is built, so this tick's
        # reading, alarms, and NEWS2 score already
        # carry the drift — and a patient whose
        # cholecystitis settles on antibiotics,
        # fluids and supportive care climbs back just as
        # fast. Any patient can develop it.
        self._step_acute_cholecystitis(now, dt)

        # Acute appendicitis takes hold before
        # the reading is built, so this tick's
        # reading, alarms, and NEWS2 score already
        # carry the drift — and a patient whose
        # appendicitis settles on antibiotics,
        # fluids and surgical care climbs back just as
        # fast. Any patient can develop it.
        self._step_acute_appendicitis(now, dt)

        # Acute diverticulitis takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient whose diverticulitis
        # settles on antibiotics, fluids and bowel
        # rest climbs back just as fast. Any patient
        # can develop it.
        self._step_acute_diverticulitis(now, dt)

        # Pyelonephritis takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient whose pyelonephritis
        # settles on antibiotics and fluids climbs
        # back just as fast. Any patient can
        # develop it.
        self._step_pyelonephritis(now, dt)

        # Acute pneumonia takes hold before the
        # reading is built, so this tick's
        # reading, alarms, and NEWS2 score
        # already carry the drift — and a patient
        # whose acute pneumonia settles on
        # antibiotics and oxygen climbs back just
        # as fast. Any patient can develop it.
        self._step_acute_pneumonia(now, dt)

        # A COPD exacerbation takes hold before
        # the reading is built, so this tick's
        # reading, alarms, and NEWS2 score
        # already carry the drift — and a patient
        # whose exacerbation settles on
        # bronchodilators, steroids, and
        # controlled oxygen climbs back just as
        # fast. Any patient can have it.
        self._step_copd_exacerbation(now, dt)

        # Acute heart failure takes hold before
        # the reading is built, so this tick's
        # reading, alarms, and NEWS2 score
        # already carry the drift — and a patient
        # whose heart failure settles on
        # diuretics, vasodilators, and oxygen climbs back just as
        # fast. Any patient can have it.
        self._step_acute_heart_failure(now, dt)

        # Alcohol withdrawal takes hold before
        # the reading is built, so this tick's
        # reading, alarms, and NEWS2 score
        # already carry the drift — and a patient
        # whose withdrawal settles on
        # benzodiazepines and supportive care
        # climbs back just as
        # fast. Any patient can have it.
        self._step_alcohol_withdrawal(now, dt)

        # Bowel obstruction takes hold before
        # the reading is built, so this tick's
        # reading, alarms, and NEWS2 score
        # already carry the drift — and a patient
        # whose obstruction settles on
        # nasogastric decompression, IV fluids,
        # and surgery climbs back just as
        # fast. Any patient can have it.
        self._step_bowel_obstruction(now, dt)

        # Acute kidney injury takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient whose kidneys recover
        # on fluids, stopping nephrotoxic drugs, and
        # treating the cause climbs back just as
        # fast. Any patient can develop it.
        self._step_acute_kidney_injury(now, dt)

        # Acute liver failure takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient whose liver failure settles
        # on liver support, correcting
        # electrolytes, and treating the cause climbs back just as
        # fast. Any patient can develop it.
        self._step_acute_liver_failure(now, dt)

        # Necrotizing fasciitis takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient whose necrotizing fasciitis settles
        # on urgent surgical debridement,
        # broad-spectrum antibiotics, and fluids climbs back just as
        # fast. Any patient can develop it.
        self._step_necrotizing_fasciitis(now, dt)

        # Toxic shock syndrome takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient whose toxic shock syndrome settles
        # on source control and clindamycin,
        # antibiotics, fluids, and vasopressors climbs back just as
        # fast. Any patient can develop it.
        self._step_toxic_shock_syndrome(now, dt)

        # Myxedema coma takes hold before the
        # reading is built, so this tick's
        # reading, alarms, and NEWS2 score
        # already carry the drift — and a patient
        # whose myxedema coma settles on
        # levothyroxine, hydrocortisone, passive
        # rewarming, and ventilatory support
        # climbs back just as fast. Any patient
        # can develop it.
        self._step_myxedema_coma(now, dt)

        # Acute respiratory distress syndrome
        # takes hold before the reading is
        # built, so this tick's reading, alarms,
        # and NEWS2 score already carry the
        # drift — and a patient whose acute
        # respiratory distress syndrome settles
        # on lung-protective ventilation, PEEP,
        # prone positioning, and treating the
        # underlying cause climbs back just as
        # fast. Any patient can develop it.
        self._step_acute_respiratory_distress_syndrome(now, dt)

        # Hypertensive emergency
        # takes hold before the reading is
        # built, so this tick's reading, alarms,
        # and NEWS2 score already carry the
        # drift — and a patient whose
        # hypertensive emergency settles on a
        # controlled IV antihypertensive infusion,
        # arterial-line monitoring, and treating
        # the underlying cause climbs back just as
        # fast. Any patient can develop it.
        self._step_hypertensive_emergency(now, dt)

        # Neuroleptic malignant syndrome
        # takes hold before the reading is
        # built, so this tick's reading,
        # alarms, and NEWS2 score already
        # carry the drift — and a patient
        # whose neuroleptic malignant
        # syndrome settles once the dopamine
        # antagonist is stopped, with
        # benzodiazepines, active cooling,
        # and supportive care, climbs back
        # just as fast. Any patient can
        # develop it.
        self._step_neuroleptic_malignant_syndrome(now, dt)

        # Acute mesenteric ischemia takes
        # hold before the reading is built,
        # so this tick's reading, alarms,
        # and NEWS2 score already carry the
        # drift — and a patient whose acute
        # mesenteric ischemia settles once
        # anticoagulation, IV fluids,
        # broad-spectrum antibiotics, and
        # urgent revascularisation restore
        # perfusion climbs back just as
        # fast. Any patient can develop it.
        self._step_acute_mesenteric_ischemia(now, dt)

        # Acute cholangitis takes
        # hold before the reading is built,
        # so this tick's reading, alarms,
        # and NEWS2 score already carry the
        # drift — and a patient whose acute
        # acute cholangitis settles once
        # IV fluids,
        # broad-spectrum antibiotics, and
        # urgent biliary drainage relieve
        # obstruction clears and pressure climbs back just as
        # fast. Any patient can develop it.
        self._step_acute_cholangitis(now, dt)

        # Hemolytic transfusion reaction takes
        # hold before the reading is built,
        # so this tick's reading, alarms,
        # and NEWS2 score already carry the
        # drift — and a patient whose acute
        # hemolytic transfusion reaction settles once
        # stopping the transfusion,
        # IV fluids, and
        # supportive care halt
        # hemolysis stops and pressure climbs back just as
        # fast. Any patient can develop it.
        self._step_hemolytic_transfusion_reaction(now, dt)

        # Rhabdomyolysis takes hold before the
        # reading is built, so this tick's reading,
        # alarms, and NEWS2 score already carry the
        # drift — and a patient whose muscle breakdown settles
        # on aggressive IV fluids, correcting
        # electrolytes, and treating the cause climbs back just as
        # fast. Any patient can develop it.
        self._step_rhabdomyolysis(now, dt)

        # Consciousness moves before the reading is built, so this
        # tick's reading, score, and snapshot already carry the new
        # level — a change is visible in the same tick it happens.
        self._step_consciousness(now, dt)

        self.seq += 1
        # The reading reports the drifted values: the sensor bias
        # is added to the true vitals and clamped inside the
        # plausible envelope, so a runaway drift saturates at the
        # edge of what a real monitor would ever show instead of
        # reporting something impossible. The alarms and the NEWS2
        # score are computed from these reported values — that is
        # the point of the drift: the ward reacts to what the
        # sensor says, and a slowly drifting sensor makes the
        # score creep and the readiness flag flip gradually,
        # exactly as a real miscalibration would.
        reported = self.reported_signs()
        reading = {
            "bed": self.bed_id,
            "seq": self.seq,
            "t": round(now, 3),
            "profile": self.profile,
            "acuity": self.acuity,
            "on_oxygen": self.on_oxygen,
            "infusion": self.infusion,
            "ventilator": self.on_ventilator,
            "dialysis": self.on_dialysis,
            "consciousness": self.consciousness,
            "stale": False,
            "on_battery": on_battery,
            "sensor_drift": dict(self.sensor_drift),
            "oxygen_deficit": self.oxygen_deficit,
            "med_stockout_drift": dict(self.med_stockout_drift),
            "pump_failure_drift": dict(self.pump_failure_drift),
            "ventilator_failure_drift": dict(
                self.ventilator_failure_drift
            ),
            "dialysis_failure_drift": dict(
                self.dialysis_failure_drift
            ),
            "cardiac_arrest_drift": dict(
                self.cardiac_arrest_drift
            ),
            "sepsis_drift": dict(self.sepsis_drift),
            "anaphylaxis_drift": dict(self.anaphylaxis_drift),
            "hemorrhage_drift": dict(self.hemorrhage_drift),
            "cold_exposure_drift": dict(
                self.cold_exposure_drift
            ),
            "heat_exposure_drift": dict(
                self.heat_exposure_drift
            ),
            "smoke_inhalation_drift": dict(
                self.smoke_inhalation_drift
            ),
            "opioid_overdose_drift": dict(
                self.opioid_overdose_drift
            ),
            "pulmonary_embolism_drift": dict(
                self.pulmonary_embolism_drift
            ),
            "stroke_drift": dict(self.stroke_drift),
            "hypoglycemia_drift": dict(
                self.hypoglycemia_drift
            ),
            "hyperkalemia_drift": dict(
                self.hyperkalemia_drift
            ),
            "status_epilepticus_drift": dict(
                self.status_epilepticus_drift
            ),
            "diabetic_ketoacidosis_drift": dict(
                self.diabetic_ketoacidosis_drift
            ),
            "thyroid_storm_drift": dict(
                self.thyroid_storm_drift
            ),
            "malignant_hyperthermia_drift": dict(
                self.malignant_hyperthermia_drift
            ),
            "tension_pneumothorax_drift": dict(
                self.tension_pneumothorax_drift
            ),
            "adrenal_crisis_drift": dict(
                self.adrenal_crisis_drift
            ),
            "cardiogenic_shock_drift": dict(
                self.cardiogenic_shock_drift
            ),
            "pericardial_tamponade_drift": dict(
                self.pericardial_tamponade_drift
            ),
            "asthma_exacerbation_drift": dict(
                self.asthma_exacerbation_drift
            ),
            "serotonin_syndrome_drift": dict(
                self.serotonin_syndrome_drift
            ),
            "myocardial_infarction_drift": dict(
                self.myocardial_infarction_drift
            ),
            "aortic_dissection_drift": dict(
                self.aortic_dissection_drift
            ),
            "carbon_monoxide_poisoning_drift": dict(
                self.carbon_monoxide_poisoning_drift
            ),
            "bacterial_meningitis_drift": dict(
                self.bacterial_meningitis_drift
            ),
            "acute_pancreatitis_drift": dict(
                self.acute_pancreatitis_drift
            ),
            "acute_cholecystitis_drift": dict(
                self.acute_cholecystitis_drift
            ),
            "acute_appendicitis_drift": dict(
                self.acute_appendicitis_drift
            ),
            "acute_diverticulitis_drift": dict(
                self.acute_diverticulitis_drift
            ),
            "pyelonephritis_drift": dict(
                self.pyelonephritis_drift
            ),
            "acute_pneumonia_drift": dict(
                self.acute_pneumonia_drift
            ),
            "copd_exacerbation_drift": dict(
                self.copd_exacerbation_drift
            ),
            "acute_heart_failure_drift": dict(
                self.acute_heart_failure_drift
            ),
            "alcohol_withdrawal_drift": dict(
                self.alcohol_withdrawal_drift
            ),
            "bowel_obstruction_drift": dict(
                self.bowel_obstruction_drift
            ),
            "acute_kidney_injury_drift": dict(
                self.acute_kidney_injury_drift
            ),
            "acute_liver_failure_drift": dict(
                self.acute_liver_failure_drift
            ),
            "necrotizing_fasciitis_drift": dict(
                self.necrotizing_fasciitis_drift
            ),
            "toxic_shock_syndrome_drift": dict(
                self.toxic_shock_syndrome_drift
            ),
            "myxedema_coma_drift": dict(
                self.myxedema_coma_drift
            ),
            "acute_respiratory_distress_syndrome_drift": dict(
                self.acute_respiratory_distress_syndrome_drift
            ),
            "hypertensive_emergency_drift": dict(
                self.hypertensive_emergency_drift
            ),
            "neuroleptic_malignant_syndrome_drift": dict(
                self.neuroleptic_malignant_syndrome_drift
            ),
            "acute_mesenteric_ischemia_drift": dict(
                self.acute_mesenteric_ischemia_drift
            ),
            "acute_cholangitis_drift": dict(
                self.acute_cholangitis_drift
            ),
            "hemolytic_transfusion_reaction_drift": dict(
                self.hemolytic_transfusion_reaction_drift
            ),
            "rhabdomyolysis_drift": dict(
                self.rhabdomyolysis_drift
            ),
            "labs_pending": self.labs.pending,
            **reported,
        }
        reading["alarms"] = alarms_for(reported)
        if self.labs.overdue:
            # A result past its due time and still not back raises
            # an alarm until it lands — the lab is keeping the
            # ward waiting, and the discharge decision with it.
            reading["alarms"] = reading["alarms"] + ["lab_overdue"]
        if self.meds.missed_active:
            # A missed dose raises an alarm until that medication's
            # next dose is given.
            reading["alarms"] = reading["alarms"] + ["missed_dose"]
        if (
            self.infusion is not None
            and self.pump_failure_until is not None
            and now < self.pump_failure_until
        ):
            # A failed infusion pump raises an alarm until the
            # pump is running again — the device fault itself,
            # not the drift it causes.
            reading["alarms"] = reading["alarms"] + ["pump_failure"]
        if (
            self.on_ventilator
            and self.ventilator_failure_until is not None
            and now < self.ventilator_failure_until
        ):
            # A failed ventilator raises an alarm until the
            # ventilator is running again — the device fault
            # itself, not the drift it causes.
            reading["alarms"] = reading["alarms"] + [
                "ventilator_failure"
            ]
        if (
            self.on_dialysis
            and self.dialysis_failure_until is not None
            and now < self.dialysis_failure_until
        ):
            # A failed dialysis machine raises an alarm until
            # the machine is running again — the device fault
            # itself, not the drift it causes.
            reading["alarms"] = reading["alarms"] + [
                "dialysis_failure"
            ]
        if (
            self.cardiac_arrest_until is not None
            and now < self.cardiac_arrest_until
        ):
            # A cardiac arrest raises an alarm until the arrest
            # is over — the arrest itself, not the drift it
            # causes.
            reading["alarms"] = reading["alarms"] + [
                "cardiac_arrest"
            ]
        if (
            self.sepsis_until is not None
            and now < self.sepsis_until
        ):
            # Sepsis deterioration raises an alarm until the
            # deterioration is over — the deterioration itself,
            # not the drift it causes.
            reading["alarms"] = reading["alarms"] + [
                "sepsis"
            ]
        if (
            self.anaphylaxis_until is not None
            and now < self.anaphylaxis_until
        ):
            # Anaphylaxis raises an alarm until the reaction
            # is over — the reaction itself, not the drift it
            # causes.
            reading["alarms"] = reading["alarms"] + [
                "anaphylaxis"
            ]
        if (
            self.hemorrhage_until is not None
            and now < self.hemorrhage_until
        ):
            # Hemorrhage raises an alarm until the bleeding
            # is controlled — the bleed itself, not the drift
            # it causes.
            reading["alarms"] = reading["alarms"] + [
                "hemorrhage"
            ]
        if (
            self.cold_exposure_until is not None
            and now < self.cold_exposure_until
        ):
            # Cold exposure raises an alarm until the patient
            # is rewarmed — the exposure itself, not the
            # drift it causes (the falling temperature trips
            # the separate hypothermia alarm on its own).
            reading["alarms"] = reading["alarms"] + [
                "cold_exposure"
            ]
        if (
            self.heat_exposure_until is not None
            and now < self.heat_exposure_until
        ):
            # Heat exposure raises an alarm until the patient
            # is cooled — the exposure itself, not the drift
            # it causes (the climbing temperature trips the
            # separate fever alarm on its own).
            reading["alarms"] = reading["alarms"] + [
                "heat_exposure"
            ]
        if (
            self.smoke_inhalation_until is not None
            and now < self.smoke_inhalation_until
        ):
            # Smoke inhalation raises an alarm until the
            # patient reaches clean air — the smoke itself,
            # not the drift it causes (the falling
            # saturation trips the separate low_spo2 alarm
            # on its own).
            reading["alarms"] = reading["alarms"] + [
                "smoke_inhalation"
            ]
        if (
            self.opioid_overdose_until is not None
            and now < self.opioid_overdose_until
        ):
            # An opioid overdose raises an alarm until the
            # overdose is reversed — the overdose itself,
            # not the drift it causes (the falling
            # saturation trips the separate low_spo2 alarm
            # on its own).
            reading["alarms"] = reading["alarms"] + [
                "opioid_overdose"
            ]
        if (
            self.pulmonary_embolism_until is not None
            and now < self.pulmonary_embolism_until
        ):
            # A pulmonary embolism raises an alarm until
            # the embolism is treated — the embolism
            # itself, not the drift it causes (the falling
            # saturation trips the separate low_spo2 alarm
            # on its own).
            reading["alarms"] = reading["alarms"] + [
                "pulmonary_embolism"
            ]
        if (
            self.stroke_until is not None
            and now < self.stroke_until
        ):
            # A stroke raises an alarm until the stroke
            # is treated — the stroke itself, not the
            # drift it causes (the climbing pressure
            # trips the separate hypertension alarm, and
            # the falling heart rate and saturation trip
            # bradycardia and low_spo2, on their own).
            reading["alarms"] = reading["alarms"] + ["stroke"]
        if (
            self.hypoglycemia_until is not None
            and now < self.hypoglycemia_until
        ):
            # Hypoglycemia raises an alarm until glucose
            # is given — the crash itself, not the drift
            # it causes (the climbing heart rate and
            # breathing trip the separate tachycardia and
            # tachypnea alarms on their own).
            reading["alarms"] = reading["alarms"] + [
                "hypoglycemia"
            ]
        if (
            self.hyperkalemia_until is not None
            and now < self.hyperkalemia_until
        ):
            # Hyperkalemia raises an alarm until potassium
            # is treated — the electrolyte emergency
            # itself, not the drift it causes (the
            # falling heart rate and pressure trip the
            # separate bradycardia and hypotension alarms
            # on their own).
            reading["alarms"] = reading["alarms"] + [
                "hyperkalemia"
            ]
        if (
            self.status_epilepticus_until is not None
            and now < self.status_epilepticus_until
        ):
            # Status epilepticus raises an alarm until
            # the seizure is stopped — the seizure
            # itself, not the drift it causes (the
            # climbing heart rate and pressure trip the
            # separate tachycardia and hypertension
            # alarms on their own).
            reading["alarms"] = reading["alarms"] + [
                "status_epilepticus"
            ]
        if (
            self.diabetic_ketoacidosis_until is not None
            and now < self.diabetic_ketoacidosis_until
        ):
            # Diabetic ketoacidosis raises an alarm until
            # the anion gap closes — the ketoacidosis
            # itself, not the drift it causes (the
            # climbing respiratory rate and falling
            # systolic pressure trip the separate
            # tachypnea and hypotension alarms on their
            # own).
            reading["alarms"] = reading["alarms"] + [
                "diabetic_ketoacidosis"
            ]
        if (
            self.thyroid_storm_until is not None
            and now < self.thyroid_storm_until
        ):
            # Thyroid storm raises an alarm until the
            # storm is brought under control — the storm
            # itself, not the drift it causes (the
            # climbing heart rate, temperature, and
            # respiratory rate trip the separate
            # tachycardia, fever, and tachypnea alarms on
            # their own).
            reading["alarms"] = reading["alarms"] + [
                "thyroid_storm"
            ]
        if (
            self.malignant_hyperthermia_until is not None
            and now < self.malignant_hyperthermia_until
        ):
            # Malignant hyperthermia raises an alarm until
            # dantrolene and cooling treat it — the crisis
            # itself, not the drift it causes (the
            # climbing heart rate, temperature, and
            # respiratory rate trip the separate
            # tachycardia, fever, and tachypnea alarms on
            # their own).
            reading["alarms"] = reading["alarms"] + [
                "malignant_hyperthermia"
            ]
        if (
            self.tension_pneumothorax_until is not None
            and now < self.tension_pneumothorax_until
        ):
            # Tension pneumothorax raises an alarm until
            # needle decompression and chest drainage
            # relieve it — the tension itself, not the
            # drift it causes (the climbing respiratory
            # rate and falling saturation and systolic
            # pressure trip the separate tachypnea,
            # low_spo2, and hypotension alarms on their
            # own).
            reading["alarms"] = reading["alarms"] + [
                "tension_pneumothorax"
            ]
        if (
            self.adrenal_crisis_until is not None
            and now < self.adrenal_crisis_until
        ):
            # Adrenal crisis raises an alarm until
            # stress-dose hydrocortisone and fluids
            # treat it — the crisis itself, not the
            # drift it causes (the falling systolic
            # pressure and climbing heart and
            # respiratory rates trip the separate
            # hypotension, tachycardia, and tachypnea
            # alarms on their own).
            reading["alarms"] = reading["alarms"] + [
                "adrenal_crisis"
            ]
        if (
            self.cardiogenic_shock_until is not None
            and now < self.cardiogenic_shock_until
        ):
            # Cardiogenic shock raises an alarm until
            # inotrope support and reperfusion
            # stabilise the pump — the shock itself, not
            # the drift it causes (the falling systolic
            # pressure and saturation and climbing heart
            # and respiratory rates trip the separate
            # hypotension, low_spo2, tachycardia, and
            # tachypnea alarms on their own).
            reading["alarms"] = reading["alarms"] + [
                "cardiogenic_shock"
            ]
        if (
            self.pericardial_tamponade_until is not None
            and now < self.pericardial_tamponade_until
        ):
            # Pericardial tamponade raises an alarm
            # until pericardiocentesis drains the sac —
            # the tamponade itself, not the drift it
            # causes (the falling systolic pressure and
            # saturation and climbing heart and
            # respiratory rates trip the separate
            # hypotension, low_spo2, tachycardia, and
            # tachypnea alarms on their own).
            reading["alarms"] = reading["alarms"] + [
                "pericardial_tamponade"
            ]
        if (
            self.asthma_exacerbation_until is not None
            and now < self.asthma_exacerbation_until
        ):
            # Asthma exacerbation raises an alarm
            # until bronchodilators and steroids open
            # the airways — the exacerbation itself,
            # not the drift it causes (the climbing
            # respiratory and heart rates and falling
            # saturation trip the separate tachypnea,
            # tachycardia, and low_spo2 alarms on
            # their own).
            reading["alarms"] = reading["alarms"] + [
                "asthma_exacerbation"
            ]
        if (
            self.serotonin_syndrome_until is not None
            and now < self.serotonin_syndrome_until
        ):
            # Serotonin syndrome raises an alarm
            # until benzodiazepines and cooling settle
            # it — the syndrome itself,
            # not the drift it causes (the climbing
            # respiratory and heart rates and falling
            # saturation trip the separate tachypnea,
            # tachycardia, and low_spo2 alarms on
            # their own).
            reading["alarms"] = reading["alarms"] + [
                "serotonin_syndrome"
            ]
        if (
            self.myocardial_infarction_until is not None
            and now < self.myocardial_infarction_until
        ):
            # Myocardial infarction raises an alarm
            # until reperfusion therapy settles
            # it — the infarction itself,
            # not the drift it causes (the climbing
            # respiratory and heart rates and falling
            # saturation trip the separate tachypnea,
            # tachycardia, and low_spo2 alarms on
            # their own).
            reading["alarms"] = reading["alarms"] + [
                "myocardial_infarction"
            ]
        if (
            self.aortic_dissection_until is not None
            and now < self.aortic_dissection_until
        ):
            # Aortic dissection raises an alarm until
            # impulse control and repair settle it —
            # the dissection itself, not the drift it
            # causes (the climbing respiratory and
            # heart rates and falling saturation trip
            # the separate tachypnea, tachycardia, and
            # low_spo2 alarms on their own).
            reading["alarms"] = reading["alarms"] + [
                "aortic_dissection"
            ]
        if (
            self.carbon_monoxide_poisoning_until is not None
            and now < self.carbon_monoxide_poisoning_until
        ):
            # Carbon monoxide poisoning raises an
            # alarm until removal and high-flow
            # oxygen settle it — the poisoning
            # itself, not the drift it causes (the
            # climbing respiratory rate and falling
            # systolic trip the separate tachypnea
            # and hypotension alarms on their own,
            # while the saturation stays falsely
            # reassuring and trips nothing).
            reading["alarms"] = reading["alarms"] + [
                "carbon_monoxide_poisoning"
            ]
        if (
            self.bacterial_meningitis_until is not None
            and now < self.bacterial_meningitis_until
        ):
            # Bacterial meningitis raises an alarm
            # until antibiotics and supportive care
            # settle it — the meningitis itself, not
            # the drift it causes (the climbing
            # temperature, heart rate, and
            # respiratory rate and falling
            # saturation and systolic trip the
            # separate fever, tachycardia,
            # tachypnea, low_spo2, and hypotension
            # alarms on their own).
            reading["alarms"] = reading["alarms"] + [
                "bacterial_meningitis"
            ]
        if (
            self.acute_pancreatitis_until is not None
            and now < self.acute_pancreatitis_until
        ):
            # Acute pancreatitis raises an alarm
            # until fluids, analgesia and supportive care
            # settle it — the pancreatitis itself, not
            # the drift it causes (the climbing
            # temperature, heart rate, and
            # respiratory rate and falling
            # saturation and systolic trip the
            # separate tachycardia,
            # tachypnea, low_spo2, and hypotension
            # alarms on their own).
            reading["alarms"] = reading["alarms"] + [
                "acute_pancreatitis"
            ]
        if (
            self.acute_cholecystitis_until is not None
            and now < self.acute_cholecystitis_until
        ):
            # Acute cholecystitis raises an alarm
            # until antibiotics, fluids and supportive care
            # settle it — the cholecystitis itself, not
            # the drift it causes (the climbing
            # temperature, heart rate, and
            # respiratory rate and falling
            # saturation and systolic trip the
            # separate tachycardia,
            # tachypnea, low_spo2, and hypotension
            # alarms on their own).
            reading["alarms"] = reading["alarms"] + [
                "acute_cholecystitis"
            ]
        if (
            self.acute_appendicitis_until is not None
            and now < self.acute_appendicitis_until
        ):
            # Acute appendicitis raises an alarm
            # until antibiotics, fluids and surgical care
            # settle it — the appendicitis itself, not
            # the drift it causes (the climbing
            # temperature, heart rate, and
            # respiratory rate and falling
            # saturation and systolic trip the
            # separate tachycardia,
            # tachypnea, low_spo2, and hypotension
            # alarms on their own).
            reading["alarms"] = reading["alarms"] + [
                "acute_appendicitis"
            ]
        if (
            self.acute_diverticulitis_until is not None
            and now < self.acute_diverticulitis_until
        ):
            # Acute diverticulitis raises an alarm
            # until antibiotics, fluids and bowel rest
            # settle it — the diverticulitis itself,
            # not the drift it causes (the climbing
            # temperature, heart rate, and respiratory
            # rate and falling saturation and systolic
            # trip the separate tachycardia, tachypnea,
            # low_spo2, and hypotension alarms on
            # their own).
            reading["alarms"] = reading["alarms"] + [
                "acute_diverticulitis"
            ]
        if (
            self.pyelonephritis_until is not None
            and now < self.pyelonephritis_until
        ):
            # Pyelonephritis raises an alarm until
            # antibiotics and fluids settle it — the
            # pyelonephritis itself, not the drift it
            # causes (the climbing temperature, heart
            # rate, and respiratory rate and falling
            # saturation and systolic trip the
            # separate tachycardia, tachypnea,
            # low_spo2, and hypotension alarms on
            # their own).
            reading["alarms"] = reading["alarms"] + [
                "pyelonephritis"
            ]
        if (
            self.acute_pneumonia_until is not None
            and now < self.acute_pneumonia_until
        ):
            # Acute pneumonia raises an alarm
            # until antibiotics and oxygen settle
            # it — the acute pneumonia itself, not
            # the drift it causes (the climbing
            # respiratory rate, temperature, and
            # heart rate and falling saturation
            # and systolic trip the separate
            # tachypnea, tachycardia, low_spo2,
            # and hypotension alarms on their
            # own).
            reading["alarms"] = reading["alarms"] + [
                "acute_pneumonia"
            ]
        if (
            self.copd_exacerbation_until is not None
            and now < self.copd_exacerbation_until
        ):
            # A COPD exacerbation raises an alarm
            # until bronchodilators, steroids, and
            # controlled oxygen settle it — the
            # exacerbation itself, not the drift
            # it causes (the climbing respiratory
            # rate and heart rate and falling
            # saturation trip the separate
            # tachypnea, tachycardia, and
            # low_spo2 alarms on their own).
            reading["alarms"] = reading["alarms"] + [
                "copd_exacerbation"
            ]
        if (
            self.acute_heart_failure_until is not None
            and now < self.acute_heart_failure_until
        ):
            # Acute heart failure raises an alarm
            # until diuretics, vasodilators, and oxygen settle it — the
            # failure itself, not the drift
            # it causes (the climbing respiratory
            # rate and heart rate and falling
            # saturation trip the separate
            # tachypnea, tachycardia, and
            # low_spo2 alarms on their own).
            reading["alarms"] = reading["alarms"] + [
                "acute_heart_failure"
            ]
        if (
            self.alcohol_withdrawal_until is not None
            and now < self.alcohol_withdrawal_until
        ):
            # Alcohol withdrawal raises an alarm
            # until benzodiazepines and
            # supportive care settle it — the
            # withdrawal itself, not the drift
            # it causes (the climbing heart
            # rate and respiratory rate trip
            # the separate tachycardia and
            # tachypnea alarms on their own).
            reading["alarms"] = reading["alarms"] + [
                "alcohol_withdrawal"
            ]
        if (
            self.hemolytic_transfusion_reaction_until is not None
            and now < self.hemolytic_transfusion_reaction_until
        ):
            # Hemolytic transfusion reaction
            # raises an alarm until
            # stopping the transfusion,
            # IV fluids, and
            # supportive care
            # halt the hemolysis — the
            # hemolytic_transfusion_reaction
            # itself, not the drift it causes
            # (the falling systolic trips the
            # separate hypotension alarm on
            # its own).
            reading["alarms"] = reading["alarms"] + [
                "hemolytic_transfusion_reaction"
            ]
        if (
            self.bowel_obstruction_until is not None
            and now < self.bowel_obstruction_until
        ):
            # Bowel obstruction raises an alarm
            # until nasogastric decompression, IV
            # fluids, and surgery settle it — the
            # obstruction itself, not the drift
            # it causes (the climbing heart
            # rate and respiratory rate trip
            # the separate tachycardia and
            # tachypnea alarms on their own).
            reading["alarms"] = reading["alarms"] + [
                "bowel_obstruction"
            ]
        if (
            self.acute_kidney_injury_until is not None
            and now < self.acute_kidney_injury_until
        ):
            # Acute kidney injury raises an alarm
            # until fluids, stopping nephrotoxic
            # drugs, and treating the cause settle
            # it — the injury itself, not the drift
            # it causes (the climbing respiratory
            # rate trips the separate tachypnea
            # alarm on its own).
            reading["alarms"] = reading["alarms"] + [
                "acute_kidney_injury"
            ]
        if (
            self.acute_liver_failure_until is not None
            and now < self.acute_liver_failure_until
        ):
            # Acute liver failure raises an alarm
            # until liver support, correcting
            # electrolytes, and treating the cause settle
            # it — the acute_liver_failure itself, not the drift
            # it causes (the climbing respiratory
            # rate trips the separate tachypnea
            # alarm on its own).
            reading["alarms"] = reading["alarms"] + [
                "acute_liver_failure"
            ]
        if (
            self.necrotizing_fasciitis_until is not None
            and now < self.necrotizing_fasciitis_until
        ):
            # Necrotizing fasciitis raises an alarm
            # until urgent surgical debridement,
            # broad-spectrum antibiotics, and fluids settle
            # it — the necrotizing_fasciitis itself, not the drift
            # it causes (the climbing respiratory
            # rate trips the separate tachypnea
            # alarm on its own).
            reading["alarms"] = reading["alarms"] + [
                "necrotizing_fasciitis"
            ]
        if (
            self.toxic_shock_syndrome_until is not None
            and now < self.toxic_shock_syndrome_until
        ):
            # Toxic shock syndrome raises an alarm
            # until source control and clindamycin,
            # antibiotics, fluids, and vasopressors settle
            # it — the toxic_shock_syndrome itself, not the drift
            # it causes (the climbing respiratory
            # rate trips the separate tachypnea
            # alarm on its own).
            reading["alarms"] = reading["alarms"] + [
                "toxic_shock_syndrome"
            ]
        if (
            self.myxedema_coma_until is not None
            and now < self.myxedema_coma_until
        ):
            # Myxedema coma raises an alarm until
            # levothyroxine, hydrocortisone,
            # passive rewarming, and ventilatory
            # support settle it — the
            # myxedema_coma itself, not the drift
            # it causes (the falling heart rate
            # trips the separate bradycardia alarm
            # on its own).
            reading["alarms"] = reading["alarms"] + [
                "myxedema_coma"
            ]
        if (
            self.acute_respiratory_distress_syndrome_until is not None
            and now < self.acute_respiratory_distress_syndrome_until
        ):
            # Acute respiratory distress syndrome
            # raises an alarm until
            # lung-protective ventilation, PEEP,
            # prone positioning, and treating the
            # underlying cause settle it — the
            # acute_respiratory_distress_syndrome itself,
            # not the drift it causes (the
            # climbing respiratory rate trips the
            # separate tachypnea alarm on its
            # own).
            reading["alarms"] = reading["alarms"] + [
                "acute_respiratory_distress_syndrome"
            ]
        if (
            self.hypertensive_emergency_until is not None
            and now < self.hypertensive_emergency_until
        ):
            # Hypertensive emergency
            # raises an alarm until
            # a controlled IV antihypertensive
            # infusion, arterial-line monitoring, and treating the
            # underlying cause settle it — the
            # hypertensive_emergency itself,
            # not the drift it causes (the
            # climbing systolic pressure trips the
            # separate hypertension alarm on its
            # own).
            reading["alarms"] = reading["alarms"] + [
                "hypertensive_emergency"
            ]
        if (
            self.neuroleptic_malignant_syndrome_until is not None
            and now < self.neuroleptic_malignant_syndrome_until
        ):
            # Neuroleptic malignant syndrome
            # raises an alarm until stopping the
            # dopamine antagonist,
            # benzodiazepines, active cooling,
            # and supportive care settle it —
            # the
            # neuroleptic_malignant_syndrome
            # itself, not the drift it causes
            # (the climbing temperature trips
            # the separate fever alarm on its
            # own).
            reading["alarms"] = reading["alarms"] + [
                "neuroleptic_malignant_syndrome"
            ]
        if (
            self.acute_mesenteric_ischemia_until is not None
            and now < self.acute_mesenteric_ischemia_until
        ):
            # Acute mesenteric ischemia
            # raises an alarm until
            # anticoagulation, IV fluids,
            # broad-spectrum antibiotics, and
            # urgent revascularisation
            # restore perfusion — the
            # acute_mesenteric_ischemia
            # itself, not the drift it causes
            # (the falling systolic trips the
            # separate hypotension alarm on
            # its own).
            reading["alarms"] = reading["alarms"] + [
                "acute_mesenteric_ischemia"
            ]
        if (
            self.acute_cholangitis_until is not None
            and now < self.acute_cholangitis_until
        ):
            # Acute cholangitis
            # raises an alarm until
            # IV fluids,
            # broad-spectrum antibiotics, and
            # urgent biliary drainage
            # relieve the obstruction — the
            # acute_cholangitis
            # itself, not the drift it causes
            # (the falling systolic trips the
            # separate hypotension alarm on
            # its own).
            reading["alarms"] = reading["alarms"] + [
                "acute_cholangitis"
            ]
        if (
            self.rhabdomyolysis_until is not None
            and now < self.rhabdomyolysis_until
        ):
            # Rhabdomyolysis raises an alarm
            # until aggressive IV fluids, correcting
            # electrolytes, and treating the cause settle
            # it — the rhabdomyolysis itself, not the drift
            # it causes (the climbing respiratory
            # rate trips the separate tachypnea
            # alarm on its own).
            reading["alarms"] = reading["alarms"] + [
                "rhabdomyolysis"
            ]
        # NEWS2 early-warning score for this tick's vitals. The
        # score is a parallel track to the alarm list: it never
        # adds or removes an alarm, so alarm counts and readiness
        # are exactly as before — it only records how sick the
        # patient looks on the NEWS2 scale.
        reading["news2"] = score_signs(
            reported, self.on_oxygen, self.consciousness
        )
        # A network outage buffers the reading instead of
        # delivering it: the monitor keeps taking readings, but
        # the central station does not see them until the link
        # returns and the backlog syncs. The flag rides in the
        # reading so a client watching the stream can tell a
        # delivered reading from one that is only local.
        reading["delivered"] = not self._network_down(now)
        if not reading["delivered"]:
            self._buffer_reading(reading)
        self._track_escalation(reading["news2"], now, load_factor)
        # This tick's score joins the bed's history, so a client can
        # see how the patient got here, not just where they are now.
        # Stale ticks never reach this point: they return the
        # previous reading above, so a repeated score is not
        # recorded twice.
        self.news2_history.append(
            {
                "t": round(now, 3),
                "score": reading["news2"]["score"],
                "risk": reading["news2"]["risk"],
                "red_score": reading["news2"]["red_score"],
                "spo2_scale": reading["news2"]["spo2_scale"],
                "components": dict(reading["news2"]["components"]),
                "consciousness": self.consciousness,
            }
        )
        # A rising score raises a trend alert — the score's own
        # rate of change, not a new vital-sign alarm.
        self._track_trend(now)
        self._record_alarm_transitions(reading["alarms"], now)
        self.last_reading = reading
        return reading

    def _step_consciousness(self, now, dt):
        """Move the ACVPU level one step, if it is due.

        The driver is the vitals-only NEWS2 risk — the score with
        consciousness held at Alert — because the level itself
        scores 3 whenever it is not Alert: judging by the total
        risk would make recovery impossible, since a non-Alert
        patient is medium risk on the consciousness red score
        alone. While the vitals risk is medium or high the
        deterioration clock runs and the recovery clock resets;
        while it is low the recovery clock runs and the
        deterioration clock resets. A clock reaching its threshold
        steps the level one ACVPU level in that direction and
        restarts at zero, so a patient slides down one level at a
        time while their vitals stay bad and climbs back one level
        at a time as they recover — never jumping straight from
        Alert to Unresponsive. Deterministic and RNG-free, so
        enabling dynamics never changes the vitals a monitor
        generates: a seeded run with dynamics on emits the same
        signs and alarms as the same run with them off.
        """
        dyn = self.consciousness_dynamics
        if dyn is None:
            return
        vitals_risk = score_signs(self.signs, self.on_oxygen, "alert")["risk"]
        idx = ACVPU_LEVELS.index(self.consciousness)
        if vitals_risk in ("medium", "high"):
            self._recovering_s = 0.0
            if idx >= len(ACVPU_LEVELS) - 1:
                self._deteriorating_s = 0.0
                return
            self._deteriorating_s = round(self._deteriorating_s + dt, 3)
            if self._deteriorating_s >= dyn["deteriorate_after_s"]:
                self._record_consciousness_change(idx + 1, now)
                self._deteriorating_s = 0.0
        else:
            self._deteriorating_s = 0.0
            if idx <= 0:
                self._recovering_s = 0.0
                return
            self._recovering_s = round(self._recovering_s + dt, 3)
            if self._recovering_s >= dyn["recover_after_s"]:
                self._record_consciousness_change(idx - 1, now)
                self._recovering_s = 0.0

    def _record_consciousness_change(self, new_idx, now):
        """Record one ACVPU step, with its time."""
        old = self.consciousness
        self.consciousness = ACVPU_LEVELS[new_idx]
        self.consciousness_history.append(
            {"from": old, "to": self.consciousness, "t": round(now, 3)}
        )

    def _record_alarm_transitions(self, alarms, now):
        """Record raised/cleared events when alarms cross a band edge.

        An event is ``{"alarm": name, "raised_t": t, "cleared_t": t|None}``.
        A stale reading repeats the previous alarms, so it records nothing;
        while the monitor is offline no reading is emitted, so its alarms
        are neither raised nor cleared, and transitions are computed
        against the last reading it emitted when it comes back.
        """
        now = round(now, 3)
        current = set(alarms)
        raised = sorted(current - self._active_alarms)
        self.raised_this_tick = raised
        if raised:
            # Vitals stopped being stable: the clock restarts when
            # the alarms clear.
            self._stable_since = None
        for name in raised:
            self.alarm_history.append(
                {"alarm": name, "raised_t": now, "cleared_t": None}
            )
            self.total_raised += 1
            if self._network_down(now):
                # Raised while the link was down: the central
                # dashboard never heard about it — the alarm
                # waits with the buffered readings for the sync.
                self.network_alarms_undelivered += 1
        for name in sorted(self._active_alarms - current):
            for event in reversed(self.alarm_history):
                if event["alarm"] == name and event["cleared_t"] is None:
                    event["cleared_t"] = now
                    break
        if self._active_alarms and not current:
            # The last active alarm just cleared: vitals are stable
            # again from now. (No-op when nothing was active — the
            # clock keeps running from admission or the last clear.)
            self._stable_since = now
        self._active_alarms = current

    def _track_escalation(self, news2, now, load_factor=1.0):
        """Open, update, or close the deterioration episode.

        An episode is open while the NEWS2 risk is medium or high.
        It records when it raised, the worst score it reached, and
        the worst risk — so a client can see a patient who was
        briefly high and came back, not just where they are now.
        It also measures the response: the team NEWS2 calls for at
        the risk the episode raised at (ward team for medium,
        critical care team for high) is due ``BASE_RESPONSE_S``
        times the staffing load factor at the moment it raised
        later, and the episode records when that response landed
        (``responded_t``, the scheduled time, not the tick it was
        noticed on — the same convention as an alarm ack) and how
        long it took (``time_to_respond_s``). An episode that
        closes — the risk returns to low, or the patient is
        discharged — before the response is due keeps both fields
        null: it cleared before anyone responded, and that is
        worth knowing too. When the response falls due on the
        very tick the risk returns to low, it still lands — the
        team was already on its way — so the due check runs before
        the close. Like the score itself, the response
        never touches the vital-sign alarm list.
        """
        now = round(now, 3)
        risk = news2["risk"]
        if self._escalation is not None:
            self._maybe_respond(now)
        if risk == "low":
            self._close_escalation(now)
            return
        if self._escalation is None:
            due = round(now + BASE_RESPONSE_S * load_factor, 3)
            self._escalation = {
                "raised_t": now,
                "cleared_t": None,
                "peak_score": news2["score"],
                "peak_risk": risk,
                "response": RESPONSE[risk],
                "response_due_t": due,
                "responded_t": None,
                "time_to_respond_s": None,
                # True once a NEWS2 staffing escalation has
                # covered this episode — the ward called in extra
                # nurses while this patient was at high risk.
                "staffing_escalated": False,
            }
            self.escalations_raised += 1
            # An opening escalation invokes the ward's hooks, if
            # any are configured — a webhook POST (dispatched in a
            # daemon thread, so it never blocks the tick) and/or an
            # in-process callback — and the episode records whether
            # the hook was invoked, so a snapshot, a recording, or
            # the run summary can say whether the escalation
            # reached the outside world. A hook failure is logged
            # and counted, never fatal to the tick. A failed
            # webhook POST is retried with backoff in the delivery
            # thread, and the episode records the retries and the
            # final delivery outcome (``hook_retries``,
            # ``hook_final_status``), updated when the delivery
            # settles — so an episode read right after it opens
            # may still say "pending".
            result = self.escalation_hooks.fire(
                {
                    "event": "escalation",
                    "bed": self.bed_id,
                    **self._escalation,
                },
                record=self._escalation,
            )
            self._escalation["hook_invoked"] = result["invoked"]
            self._escalation["hook_errors"] = result["errors"]
        else:
            if news2["score"] > self._escalation["peak_score"]:
                self._escalation["peak_score"] = news2["score"]
            if risk == "high":
                self._escalation["peak_risk"] = "high"

    def open_high_episode(self):
        """True while a deterioration episode is open at high risk.

        The episode is open and the latest reading scored high —
        the ward counts these to decide whether to call in extra
        staff. An unadmitted bed has no open episode.
        """
        if (
            self._escalation is None
            or not self.admitted
            or self.last_reading is None
        ):
            return False
        news2 = self.last_reading.get("news2")
        return news2 is not None and news2["risk"] == "high"

    def mark_staffing_escalated(self):
        """Flag the open deterioration episode as covered by a
        staffing escalation — the ward called in extra nurses
        while this patient was at high risk. No-op with no open
        episode."""
        if self._escalation is not None:
            self._escalation["staffing_escalated"] = True

    def _maybe_respond(self, now):
        """Record the response when it falls due.

        The response lands at its scheduled time
        (``response_due_t``), whether or not the risk has already
        returned to low on this tick — the team was dispatched
        when the escalation raised, so it arrives on schedule.
        """
        ep = self._escalation
        if ep is None or ep["responded_t"] is not None:
            return
        if now >= ep["response_due_t"]:
            ep["responded_t"] = ep["response_due_t"]
            ep["time_to_respond_s"] = round(
                ep["response_due_t"] - ep["raised_t"], 3
            )

    def _close_escalation(self, now):
        """Close the open deterioration episode, if any."""
        if self._escalation is not None:
            self._escalation["cleared_t"] = round(now, 3)
            self.escalation_history.append(self._escalation)
            self._escalation = None

    def _track_trend(self, now):
        """Open, update, or close the NEWS2 trend alert.

        A trend alert is open while the score is rising by the
        configured rules (see :func:`ward.news2.trend_for`). It
        records when it raised, the score the rise started from
        and when, the worst score it reached, and the biggest rise
        — so a client can see a patient who climbed fast and came
        back, not just where they are now — and whether the ward's
        trend-alert hooks were invoked for it (``hook_invoked``,
        False when no hook is configured). It closes when the
        score stops rising: the window slides forward and the
        rise out of it shrinks, or the recent ticks stop climbing.
        Like the score itself, it never touches the vital-sign
        alarm list.
        """
        now = round(now, 3)
        trend = trend_for(self.news2_history, **self.news2_trend)
        if trend["rising"]:
            if self._trend_alert is None:
                self._trend_alert = {
                    "raised_t": now,
                    "cleared_t": None,
                    "start_t": trend["start_t"],
                    "start_score": trend["start_score"],
                    "peak_score": trend["current_score"],
                    "peak_delta": trend["delta"],
                    "rule": trend["rule"],
                }
                self.trend_alerts_raised += 1
                # A fired trend alert invokes the ward's hooks, if
                # any are configured — a webhook POST (dispatched in
                # a daemon thread, so it never blocks the tick) and/or
                # an in-process callback — and the alert records
                # whether the hook was invoked, so a snapshot, a
                # recording, or the run summary can say whether the
                # alert reached the outside world. A hook failure is
                # logged and counted, never fatal to the tick. A
                # failed webhook POST is retried with backoff in
                # the delivery thread, and the alert records the
                # retries and the final delivery outcome
                # (``hook_retries``, ``hook_final_status``),
                # updated when the delivery settles — so an alert
                # read right after it raises may still say
                # "pending".
                result = self.trend_alert_hooks.fire(
                    {
                        "event": "trend_alert",
                        "bed": self.bed_id,
                        **self._trend_alert,
                    },
                    record=self._trend_alert,
                )
                self._trend_alert["hook_invoked"] = result["invoked"]
                self._trend_alert["hook_errors"] = result["errors"]
            else:
                if trend["current_score"] > self._trend_alert["peak_score"]:
                    self._trend_alert["peak_score"] = trend["current_score"]
                if trend["delta"] > self._trend_alert["peak_delta"]:
                    self._trend_alert["peak_delta"] = trend["delta"]
            return
        self._close_trend_alert(now)

    def _close_trend_alert(self, now):
        """Close the open trend alert, if any."""
        if self._trend_alert is not None:
            self._trend_alert["cleared_t"] = round(now, 3)
            self.trend_alert_history.append(self._trend_alert)
            self._trend_alert = None

    def trend_alerts(self):
        """Every trend alert this stay: closed ones, then the open
        one if there is one."""
        alerts = [dict(e) for e in self.trend_alert_history]
        if self._trend_alert is not None:
            alerts.append(dict(self._trend_alert))
        return alerts

    def news2_detail(self, now):
        """Per-patient early-warning state as plain JSON data.

        ``news2`` is the score from the latest reading (None while
        the bed has no patient or no reading yet); ``escalated`` is
        True while a deterioration episode is open; ``episodes``
        lists the closed ones with raised/cleared times and peak
        score and risk, and each episode carries its response
        timing — which team NEWS2 calls for, when the response
        was due and when it landed, and how long it took, or nulls
        when the episode closed before anyone responded — and
        whether the ward's escalation hooks were invoked for it
        (``hook_invoked``) and the retries and final delivery
        outcome (``hook_retries``, ``hook_final_status``) — and
        whether a NEWS2 staffing escalation covered it
        (``staffing_escalated``, True once the ward called in
        extra nurses while the episode was open at high risk).
        ``trend``
        is the current rate of change of the score (see
        :func:`ward.news2.trend_for`), and ``trend_alerts`` lists
        every trend alert this stay with raised/cleared times and
        peak score and rise, and whether the ward's hooks were
        invoked for it (``hook_invoked``) and the retries and
        final delivery outcome (``hook_retries``,
        ``hook_final_status``).
        """
        reading = self.last_reading
        offline = (
            self.offline_until is not None and now < self.offline_until
        )
        news2 = (
            reading.get("news2")
            if reading is not None and self.admitted and not offline
            else None
        )
        episodes = [dict(e) for e in self.escalation_history]
        if self._escalation is not None:
            episodes.append(dict(self._escalation))
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "on_oxygen": self.on_oxygen,
            "consciousness": self.consciousness,
            "consciousness_history": [
                dict(e) for e in self.consciousness_history
            ],
            "consciousness_changes": len(self.consciousness_history),
            "news2": news2,
            "escalated": self._escalation is not None,
            "escalations_raised": self.escalations_raised,
            "episodes": episodes,
            "trend": trend_for(self.news2_history, **self.news2_trend),
            "trend_alert_active": self._trend_alert is not None,
            "trend_alerts_raised": self.trend_alerts_raised,
            "trend_alerts": self.trend_alerts(),
        }

    def news2_history_detail(self, now):
        """Per-patient NEWS2 score history as plain JSON data.

        ``history`` is every score this stay, one entry per fresh
        reading in tick order (stale repeats are not recorded);
        ``current`` is the latest entry, or None before the first
        reading; ``peak_score`` / ``peak_risk`` are the worst score
        reached and the risk at that score. After a discharge the
        departed patient's history stays until the next admission
        clears it, with ``admitted`` false. ``trend`` is the
        current rate of change of the score and ``trend_alerts``
        lists every trend alert this stay.
        """
        history = [dict(e) for e in self.news2_history]
        peak = max(history, key=lambda e: e["score"], default=None)
        return {
            "bed": self.bed_id,
            "admitted": self.admitted,
            "profile": self.profile,
            "on_oxygen": self.on_oxygen,
            "consciousness": self.consciousness,
            "history": history,
            "points": len(history),
            "peak_score": peak["score"] if peak is not None else None,
            "peak_risk": peak["risk"] if peak is not None else None,
            "current": dict(history[-1]) if history else None,
            "trend": trend_for(self.news2_history, **self.news2_trend),
            "trend_alert_active": self._trend_alert is not None,
            "trend_alerts_raised": self.trend_alerts_raised,
            "trend_alerts": self.trend_alerts(),
        }

    def stable_s(self, now):
        """Seconds the patient's vitals have been alarm-free: since
        the last alarm cleared, or since admission when they never
        alarmed; 0 while an alarm is active."""
        if self._stable_since is None:
            return 0.0
        return round(now - self._stable_since, 3)

    def note_readiness(self, now, ready):
        """Record a discharge-readiness flip, if the flag changed.

        Called once per tick by the ward with the bed's current
        readiness (see :meth:`discharge_ready`). A flip — to
        ready or back to not-ready — records one event in
        ``readiness_history`` and invokes the ward's
        discharge-readiness hooks once, with a
        ``readiness_flip`` payload carrying the new state, when
        it flipped, how long the vitals have been stable,
        whether the medication orders are complete, and the
        NEWS2 score at the flip — so the outside world hears
        the moment a patient becomes ready (or stops being
        ready), and can see what the early-warning score said
        when it happened. No event when the flag is unchanged,
        so a bed that stays ready for an hour fires once, not
        once a tick. The event records whether the hook was
        invoked (``hook_invoked``, False when no hook is
        configured) and any synchronous error
        (``hook_errors``), with the retries and final delivery
        outcome (``hook_retries``, ``hook_final_status``)
        updated when a webhook delivery settles — the same
        convention as the trend-alert and escalation hooks. A
        hook failure is logged and counted, never fatal to the
        tick.
        """
        ready = bool(ready)
        if ready == self._ready:
            return
        now = round(now, 3)
        self._ready = ready
        news2 = (
            self.last_reading.get("news2")
            if self.last_reading is not None
            else None
        )
        event = {
            "bed": self.bed_id,
            "event": "readiness_flip",
            "ready": ready,
            "ready_t": now,
            "stable_s": self.stable_s(now) if self.admitted else 0.0,
            "orders_complete": self.orders_complete(),
            "news2": dict(news2) if news2 is not None else None,
        }
        self.readiness_history.append(event)
        result = self.discharge_readiness_hooks.fire(
            dict(event),
            record=event,
        )
        event["hook_invoked"] = result["invoked"]
        event["hook_errors"] = result["errors"]

    def orders_complete(self):
        """True when no order is outstanding: no medication dose
        still waiting to be given and no missed dose that has not
        been followed by a given one — and no lab result still
        pending. A patient with no medications and no labs has
        nothing outstanding, so they are complete by default."""
        return (
            self.meds.orders_complete()
            and self.labs.orders_complete()
        )

    def discharge_ready(self, now, stable_window_s):
        """True when the patient is discharge-ready: admitted, vitals
        stable for at least ``stable_window_s`` seconds, and all
        orders complete — medication orders and lab results both."""
        if not self.admitted:
            return False
        return (
            self.stable_s(now) >= stable_window_s
            and self.orders_complete()
        )

    def readiness_detail(self, now, stable_window_s, auto_ordered=False):
        """Per-patient discharge-readiness state as plain JSON data.

        ``auto_ordered`` is True when the ward has raised an
        automatic discharge-planning order for this bed's current
        stay (one that is still planned or delayed). ``news2`` is
        the score from the latest reading (None while the bed has
        no patient or no reading yet), and ``readiness_events``
        lists every readiness flip — to ready or back to
        not-ready — with when it flipped and the NEWS2 score at
        the flip, and whether the ward's hooks were invoked for
        it (``hook_invoked``) and the retries and final delivery
        outcome (``hook_retries``, ``hook_final_status``)."""
        news2 = (
            self.last_reading.get("news2")
            if self.last_reading is not None and self.admitted
            else None
        )
        return {
            "bed": self.bed_id,
            "ready": self.discharge_ready(now, stable_window_s),
            "admitted": self.admitted,
            "stable_s": self.stable_s(now) if self.admitted else 0.0,
            "stable_window_s": float(stable_window_s),
            "orders_complete": self.orders_complete(),
            "auto_ordered": bool(auto_ordered),
            "news2": dict(news2) if news2 is not None else None,
            "readiness_events": [dict(e) for e in self.readiness_history],
        }

    def alarm_rate(self, now, window_s=60.0):
        """Alarms raised per minute over the trailing ``window_s`` seconds."""
        if window_s <= 0:
            raise ValueError("window_s must be > 0")
        start = now - window_s
        raised = sum(
            1 for e in self.alarm_history if start <= e["raised_t"] <= now
        )
        return round(raised / (window_s / 60.0), 3)

    def alarm_summary(self, now, window_s=60.0):
        """Per-bed alarm history and rate metrics as plain JSON data."""
        return {
            "bed": self.bed_id,
            "profile": self.profile,
            "acuity": self.acuity,
            "active": sorted(self._active_alarms),
            "total_raised": self.total_raised,
            "rate_per_min": self.alarm_rate(now, window_s),
            "history": [dict(e) for e in self.alarm_history],
        }

    def read(self):
        """Most recent reading, or None if the monitor never emitted one."""
        return self.last_reading
