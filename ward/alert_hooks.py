"""Alert hooks: notify something outside the ward when a NEWS2
event fires.

A hook is configured per ward, off by default, in one of two ways:

* ``webhook_url`` — POST the alert payload as JSON to the URL. The
  POST runs in a daemon thread, so a slow or dead endpoint never
  blocks the ward tick; a failure is logged and counted, never
  fatal. Best effort: the ward records that the hook was invoked,
  not that the far end received it.
* ``callback`` — an in-process Python callable, called with the
  alert payload in the tick that raises the alert. A callback that
  raises is caught, logged, and counted as a failure — the tick
  still completes.

Seven events use hooks. A trend alert (a NEWS2 score rising fast
enough to trip the jump or creep rule) fires the ward's
``trend_alert_hooks``; a deterioration episode opening (a
patient's NEWS2 risk leaving low) fires the ward's
``escalation_hooks``; a boarding-full alarm episode raising (a
patient diverted while ED boarding is full) fires the ward's
``boarding_full_hooks``; a wait-time alarm raising (a waiting
patient passing their acuity's wait threshold) fires the ward's
``wait_time_hooks``; a dose missed — given up on because the ward
was too thin to give it inside its grace window, or skipped
because the pharmacy was out of that medication — fires the
ward's ``missed_dose_hooks``; a discharge-readiness flip (a
patient becoming discharge-ready, or stopping being ready)
fires the ward's ``discharge_readiness_hooks``; a change in the
discharge-priority order (a bed becoming ready, a ready bed
leaving, or the ranking reordering) fires the ward's
``discharge_priority_hooks``; an oxygen outage starting, ending,
or pushing a patient onto the SpO2 floor fires the ward's
``oxygen_outage_hooks``; a power outage starting or ending fires
the ward's ``power_outage_hooks``; a sensor-drift event starting
or ending fires the ward's ``sensor_drift_hooks``; a bed-blocker
event starting or ending fires the ward's
``bed_blocker_hooks``; a network outage starting or ending fires
the ward's ``network_outage_hooks``; a medication stockout
starting or ending fires the ward's
``medication_stockout_hooks``; an infusion pump failing or
restarting fires the ward's ``pump_failure_hooks``; a lab
running slow starting or returning to normal fires the ward's
``lab_delay_hooks``; a lab result going overdue — past its
due time and still not back — or landing after being
overdue fires the ward's ``lab_overdue_hooks``; a ventilator
failing or restarting fires the ward's
``ventilator_failure_hooks``; a dialysis machine failing or
restarting fires the ward's ``dialysis_failure_hooks``; a
cardiac arrest starting or ending — a patient's heart
stopping beating effectively and spontaneous circulation
returning — fires the ward's ``cardiac_arrest_hooks``; a
staff shortage starting or ending — a nurse calling in sick
and the roster coming whole again — fires the ward's
``staff_shortage_hooks``; a
staff shortage starting or ending — a nurse calling in sick
and the roster coming whole again — fires the ward's
``staff_shortage_hooks``; a partition starting or ending —
the ward cut off from the server and reconnected — fires
the ward's ``partition_hooks``; a monitor dropping out or
coming back — a bed's monitor going offline and returning —
fires the ward's ``dropout_hooks``; a monitor going stale
or fresh again — a bed's monitor freezing on its last
reading and resuming live readings — fires the ward's
``stale_hooks``; a patient's infection taking hold or the
patient stabilising again — a sepsis deterioration starting
or ending — fires the ward's ``sepsis_hooks``; a patient's
allergic reaction taking hold or the patient stabilising
again — an anaphylaxis reaction starting or ending — fires
the ward's ``anaphylaxis_hooks``; a patient's bleeding
starting or being controlled — a hemorrhage starting or
ending — fires the ward's ``hemorrhage_hooks``; a patient
being left exposed to the cold or being rewarmed — a cold
exposure starting or ending — fires the ward's
``cold_exposure_hooks``; a patient
being left exposed to the heat or being cooled — a heat
exposure starting or ending — fires the ward's
``heat_exposure_hooks``; a patient
breathing smoke or reaching clean air — a smoke
inhalation starting or ending — fires the ward's
``smoke_inhalation_hooks``; a patient
overdosing on opioids or the overdose being reversed —
an opioid overdose starting or ending — fires the ward's
``opioid_overdose_hooks``; a patient embolising or the
embolism being treated — a pulmonary embolism starting
or ending — fires the ward's
``pulmonary_embolism_hooks``; a patient having a
stroke or the stroke being treated — a stroke starting
or ending — fires the ward's ``stroke_hooks``; a patient's
blood glucose crashing or glucose being given — a
hypoglycemia starting or ending — fires the ward's
``hypoglycemia_hooks``; a patient's
serum potassium climbing or potassium being treated
— a hyperkalemia starting or ending — fires the
ward's ``hyperkalemia_hooks``; a patient's seizure
that will not stop or the seizure being stopped — a
status epilepticus starting or ending — fires the
ward's ``status_epilepticus_hooks``; a patient's
ketoacidosis taking hold or the anion gap closing —
a diabetic ketoacidosis starting or ending — fires
the ward's ``diabetic_ketoacidosis_hooks``; a patient's
thyroid storm taking hold or the storm being brought
under control — a thyroid storm starting or ending —
fires the ward's ``thyroid_storm_hooks``; a patient's
malignant hyperthermia taking hold or dantrolene and
cooling treating the crisis — a malignant
hyperthermia starting or ending — fires the ward's
``malignant_hyperthermia_hooks``; a patient's lung
collapsing under tension or needle decompression and
chest drainage relieving it — a tension pneumothorax
starting or ending — fires the ward's
``tension_pneumothorax_hooks``; a patient's
cortisol deficiency tipping into crisis or stress-dose
hydrocortisone and fluids treating it — an adrenal
crisis starting or ending — fires the ward's
``adrenal_crisis_hooks``; a patient's heart
failing as a pump or inotrope support and
reperfusion stabilising it — a cardiogenic
shock starting or ending — fires the ward's
``cardiogenic_shock_hooks``; fluid in a patient's
pericardial sac compressing the heart or
pericardiocentesis draining the sac — a pericardial
tamponade starting or ending — fires the ward's
``pericardial_tamponade_hooks``; a patient's airways
narrowing in a severe asthma exacerbation or
bronchodilators and steroids opening them again —
an asthma exacerbation starting or ending — fires
the ward's ``asthma_exacerbation_hooks``; excess
serotonin flooding a patient in a severe serotonin
syndrome or benzodiazepines and cooling settling
it again — a serotonin syndrome starting or
ending — fires the ward's
``serotonin_syndrome_hooks``; a blocked coronary
artery starving a patient's heart muscle in a
myocardial infarction or reperfusion therapy
settling it again — a myocardial infarction
starting or ending — fires the ward's
``myocardial_infarction_hooks``; an intimal tear
splitting a patient's aortic wall in an
aortic dissection or impulse control and
repair settling it again — an aortic dissection
starting or ending — fires the ward's
``aortic_dissection_hooks``; carbon monoxide
binding a patient's haemoglobin and starving the
tissues in carbon monoxide poisoning or removal
from the source and high-flow oxygen settling it
again — carbon monoxide poisoning starting or
ending — fires the ward's
``carbon_monoxide_poisoning_hooks``; bacteria
inflaming a patient's meninges in bacterial
meningitis or antibiotics and supportive care
settling it again — bacterial meningitis
starting or ending — fires the ward's
``bacterial_meningitis_hooks``; pancreatic
enzymes inflaming a patient's pancreas in acute
pancreatitis or fluids, analgesia and supportive
care settling it again — acute pancreatitis
starting or ending — fires the ward's
``acute_pancreatitis_hooks``; an obstructed
cystic duct inflaming a patient's gallbladder in acute
cholecystitis or antibiotics, fluids and supportive
care settling it again — acute cholecystitis
starting or ending — fires the ward's
``acute_cholecystitis_hooks``; a blocked
appendiceal lumen inflaming a patient's appendix in acute
appendicitis or antibiotics, fluids and surgical
care settling it again — acute appendicitis
starting or ending — fires the ward's
``acute_appendicitis_hooks``; infected
colonic diverticula inflaming a patient's bowel wall in acute
diverticulitis or antibiotics, fluids and bowel
rest settling it again — acute diverticulitis
starting or ending — fires the ward's
``acute_diverticulitis_hooks``; bacteria
ascending the urinary tract and infecting a patient's
kidney and renal pelvis in pyelonephritis or
antibiotics and fluids settling it again —
pyelonephritis starting or ending — fires the ward's
``pyelonephritis_hooks``; infection
consolidating a patient's lung tissue and
impairing gas exchange in acute pneumonia or
antibiotics and oxygen settling it again —
acute pneumonia starting or ending — fires
the ward's ``acute_pneumonia_hooks``; inflamed,
narrowed airways and air trapping worsening a
patient's ventilation in a COPD exacerbation or
bronchodilators, steroids, and controlled oxygen
settling it again — a COPD exacerbation starting
or ending — fires the ward's
``copd_exacerbation_hooks``; a failing left ventricle
flooding the lungs with pulmonary oedema in acute
heart failure or diuretics, vasodilators, and
oxygen settling it again — acute heart failure
starting or ending — fires the ward's
``acute_heart_failure_hooks``; abrupt abstinence
unleashing a sympathetic surge in alcohol
withdrawal or benzodiazepines and supportive
care settling it again — alcohol withdrawal
starting or ending — fires the ward's
``alcohol_withdrawal_hooks``; a blocked bowel
trapping fluid and gas in a bowel obstruction
or nasogastric decompression, IV fluids, and
surgery settling it again — a bowel obstruction
starting or ending — fires the ward's
``bowel_obstruction_hooks``; failing kidneys
stop clearing fluid, acid, and potassium in
acute kidney injury or fluids, stopping
nephrotoxic drugs, and treating the cause
settling it again — acute kidney injury
starting or ending — fires the ward's
``acute_kidney_injury_hooks``; broken-down
muscle releases myoglobin, potassium, and acid
in rhabdomyolysis or aggressive IV fluids,
correcting electrolytes, and treating the cause
settling it again — rhabdomyolysis starting or
ending — fires the ward's
``rhabdomyolysis_hooks``; the failing liver
stops clearing toxins, ammonia, and lactate
in acute liver failure or liver support,
correcting electrolytes, and treating the cause
settling it again — acute liver failure starting
or ending — fires the ward's
``acute_liver_failure_hooks``; infection destroys
fascia and soft tissue and releases toxins in
necrotizing fasciitis or urgent surgical
debridement, broad-spectrum antibiotics, and
fluids settling it again — necrotizing fasciitis
starting or ending — fires the ward's
``necrotizing_fasciitis_hooks``; toxins flood the
circulation and dilate vessels in toxic shock
syndrome or source control and clindamycin,
antibiotics, fluids, and vasopressors settling
it again — toxic shock syndrome starting or
ending — fires the ward's
``toxic_shock_syndrome_hooks``; severe
hypothyroidism slows metabolism and blunts
ventilatory drive in myxedema coma or
levothyroxine, hydrocortisone, passive
rewarming, and ventilatory support settling
it again — myxedema coma starting or ending
— fires the ward's
``myxedema_coma_hooks``; inflamed,
fluid-filled alveoli impair gas exchange in
acute respiratory distress syndrome or
lung-protective ventilation, PEEP, prone
positioning, and treating the underlying
cause settling it again — acute respiratory
distress syndrome starting or ending —
fires the ward's
``acute_respiratory_distress_syndrome_hooks``; blood pressure
surges past autoregulation in hypertensive
emergency or a controlled IV
antihypertensive infusion, arterial-line
monitoring, and treating the underlying
cause settling it again — hypertensive
emergency starting or ending — fires the
ward's ``hypertensive_emergency_hooks``; dopamine
blockade sets off lead-pipe rigidity and
autonomic instability in neuroleptic
malignant syndrome or stopping the
dopamine antagonist, benzodiazepines,
active cooling, and supportive care
settling it again — neuroleptic malignant
syndrome starting or ending — fires the
ward's ``neuroleptic_malignant_syndrome_hooks``; a mesenteric
arterial occlusion starves the bowel of
blood in acute mesenteric ischemia or
anticoagulation, IV fluids,
broad-spectrum antibiotics, and urgent
revascularisation restoring perfusion
and settling it again — acute mesenteric
ischemia starting or ending — fires the
ward's ``acute_mesenteric_ischemia_hooks``; a blocked
bile duct traps infected bile under
pressure in acute cholangitis or IV
fluids, broad-spectrum antibiotics, and
urgent biliary drainage relieving the
obstruction and settling it again — acute
cholangitis starting or ending — fires the
ward's ``acute_cholangitis_hooks``; an incompatible
transfusion destroys transfused red cells in a
hemolytic transfusion reaction or stopping the
transfusion, IV fluids, and supportive care
halting the hemolysis and settling it again —
hemolytic transfusion reaction starting or
ending — fires the ward's
``hemolytic_transfusion_reaction_hooks``; an alarm storm starting, ending, becoming fully acknowledged,
or a bed's mean time to ack crossing the slowest-bed alert
threshold — or dropping back below it — the ward raising at least
``threshold`` alarms within ``window_s`` seconds, the rate
falling back below it, the storm's last alarm being
acked, and a bed falling behind the threshold or recovering
below it — fires the ward's ``alarm_storm_hooks``.
All seventy-one share
the same ``AlertHooks`` machinery — the same webhook and
callback channels, the same best-effort delivery — just a
different event payload.

A fired event records whether the hook was invoked (``"hook_invoked"``
on the alert or episode, False when no hook is configured) and any
synchronous error (``"hook_errors"``). The early-warning summary
carries the ward totals — configured, invoked, failed — so a run
summary can say how many alerts reached the outside world. Hooks
never touch the vital-sign alarm list, and a ward with no hooks
configured behaves exactly as before.

A failed webhook POST is retried with exponential backoff, up to
``max_retries`` retries (2 by default, so 3 attempts in total),
in the same daemon thread — a slow or dead endpoint still never
blocks the ward tick. A 2xx response counts as delivered; a
connection error, a timeout, or any other status counts as a
failed attempt. Each fired event records how many retries its
delivery took (``"hook_retries"``) and the final outcome
(``"hook_final_status"``: ``"delivered"``, ``"failed"``,
``"pending"`` while a delivery is still in flight, or
``"not_invoked"`` when no hook is configured), and the ward
totals carry the retry count and how many deliveries eventually
landed. A callback that raises is not retried — a callback is
in-process code, so a failure there is a bug, not a transient
network fault — and it is counted as failed at once.
"""

import json
import logging
import threading
import time
import urllib.error
import urllib.request

log = logging.getLogger("ward.alert_hooks")

# Seconds a webhook POST may take before it is abandoned. The POST
# runs in a daemon thread, so this never stalls the ward — it only
# bounds how long the delivery thread lingers.
DEFAULT_WEBHOOK_TIMEOUT_S = 5.0

# How many times a failed webhook POST is retried, and the base
# delay before the first retry. The delay doubles after each
# failed attempt (base, 2x base, 4x base, ...), so the defaults
# retry at 1 s and 2 s after the first failure.
DEFAULT_MAX_RETRIES = 2
DEFAULT_RETRY_BACKOFF_S = 1.0


def _validate_hooks(value, kind, label):
    """Normalize a hook config for one event kind.

    None means no hooks (off); an ``AlertHooks`` passes through;
    a dict may set ``webhook_url`` (an http(s) URL to POST the
    alert payload to), ``callback`` (an in-process callable,
    Python API only — a scenario file cannot hold one),
    ``timeout_s`` (a number above 0, how long a webhook POST may
    take), ``max_retries`` (an integer 0 or above, how many times
    a failed webhook POST is retried), and ``retry_backoff_s``
    (a number above 0, the delay before the first retry, doubling
    after each failed attempt). Returns an ``AlertHooks``.
    """
    if value is None:
        return AlertHooks(kind=kind)
    if isinstance(value, AlertHooks):
        return value
    if not isinstance(value, dict):
        raise ValueError("%s must be a dict, got %r" % (label, value))
    unknown = sorted(
        set(value)
        - {
            "webhook_url",
            "callback",
            "timeout_s",
            "max_retries",
            "retry_backoff_s",
        }
    )
    if unknown:
        raise ValueError(
            "%s has unknown keys: %s" % (label, ", ".join(unknown))
        )
    return AlertHooks(
        webhook_url=value.get("webhook_url"),
        callback=value.get("callback"),
        timeout_s=value.get("timeout_s", DEFAULT_WEBHOOK_TIMEOUT_S),
        max_retries=value.get("max_retries", DEFAULT_MAX_RETRIES),
        retry_backoff_s=value.get(
            "retry_backoff_s", DEFAULT_RETRY_BACKOFF_S
        ),
        kind=kind,
    )


def validate_trend_alert_hooks(value):
    """Normalize a trend-alert hook config (see :func:`_validate_hooks`)."""
    return _validate_hooks(value, "trend-alert", "trend_alert_hooks")


def validate_escalation_hooks(value):
    """Normalize an escalation hook config (see :func:`_validate_hooks`).

    Fires when a deterioration episode opens — a patient's NEWS2
    risk leaving low — rather than when a trend alert fires.
    """
    return _validate_hooks(value, "escalation", "escalation_hooks")


def validate_boarding_full_hooks(value):
    """Normalize a boarding-full hook config (see :func:`_validate_hooks`).

    Fires when a boarding-full alarm episode raises — a patient
    diverted while ED boarding is full — rather than when a NEWS2
    event fires.
    """
    return _validate_hooks(value, "boarding-full", "boarding_full_hooks")


def validate_wait_time_hooks(value):
    """Normalize a wait-time hook config (see :func:`_validate_hooks`).

    Fires when a wait-time alarm raises — a waiting patient
    passing their acuity's wait threshold — rather than when a
    NEWS2 event fires.
    """
    return _validate_hooks(value, "wait-time", "wait_time_hooks")


def validate_missed_dose_hooks(value):
    """Normalize a missed-dose hook config (see :func:`_validate_hooks`).

    Fires when a dose is missed — its grace window expired before
    the ward could give it, or it was skipped because the pharmacy
    was out of that medication — rather than when a NEWS2 event
    fires.
    """
    return _validate_hooks(value, "missed-dose", "missed_dose_hooks")


def validate_discharge_readiness_hooks(value):
    """Normalize a discharge-readiness hook config (see
    :func:`_validate_hooks`).

    Fires when a patient's discharge-readiness flag flips — to
    ready or back to not-ready — rather than when a NEWS2 event
    fires.
    """
    return _validate_hooks(
        value, "discharge-readiness", "discharge_readiness_hooks"
    )


def validate_discharge_priority_hooks(value):
    """Normalize a discharge-priority hook config (see
    :func:`_validate_hooks`).

    Fires when the discharge-priority order changes — a bed
    becoming ready, a ready bed leaving, or the ranking
    reordering — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "discharge-priority", "discharge_priority_hooks"
    )


def validate_oxygen_outage_hooks(value):
    """Normalize an oxygen-outage hook config (see
    :func:`_validate_hooks`).

    Fires when an oxygen outage starts or ends, and when a
    patient on oxygen first hits the outage's SpO2 floor —
    rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "oxygen-outage", "oxygen_outage_hooks"
    )


def validate_power_outage_hooks(value):
    """Normalize a power-outage hook config (see
    :func:`_validate_hooks`).

    Fires when a power outage starts or ends — when the mains
    fails and when it returns — rather than when a NEWS2 event
    fires.
    """
    return _validate_hooks(
        value, "power-outage", "power_outage_hooks"
    )


def validate_sensor_drift_hooks(value):
    """Normalize a sensor-drift hook config (see
    :func:`_validate_hooks`).

    Fires when a sensor-drift event starts or ends — when a
    bed's sensor starts miscalibrating and when the drift
    window closes — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "sensor-drift", "sensor_drift_hooks"
    )


def validate_bed_blocker_hooks(value):
    """Normalize a bed-blocker hook config (see
    :func:`_validate_hooks`).

    Fires when a bed-blocker event starts or ends — when a
    bed goes out of use and when it comes back — rather than
    when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "bed-blocker", "bed_blocker_hooks"
    )


def validate_network_outage_hooks(value):
    """Normalize a network-outage hook config (see
    :func:`_validate_hooks`).

    Fires when a network outage starts or ends — when the
    link to the central station fails and when it returns —
    rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "network-outage", "network_outage_hooks"
    )


def validate_medication_stockout_hooks(value):
    """Normalize a medication-stockout hook config (see
    :func:`_validate_hooks`).

    Fires when a medication stockout starts or ends — when
    the pharmacy runs out of a medication and when the stock
    returns — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "medication-stockout", "medication_stockout_hooks"
    )


def validate_pump_failure_hooks(value):
    """Normalize a pump-failure hook config (see
    :func:`_validate_hooks`).

    Fires when an infusion pump fails or restarts — when
    a bedside pump stops delivering its infusion and when
    it is running again — rather than when a NEWS2 event
    fires.
    """
    return _validate_hooks(
        value, "pump-failure", "pump_failure_hooks"
    )


def validate_lab_delay_hooks(value):
    """Normalize a lab-delay hook config (see
    :func:`_validate_hooks`).

    Fires when a lab delay starts or ends — when the lab
    starts running slow and when it is back to normal —
    rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "lab-delay", "lab_delay_hooks"
    )


def validate_lab_overdue_hooks(value):
    """Normalize a lab-overdue hook config (see
    :func:`_validate_hooks`).

    Fires when a lab result goes overdue — past its due
    time and still not back — and when it lands after
    being overdue — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "lab-overdue", "lab_overdue_hooks"
    )


def validate_ventilator_failure_hooks(value):
    """Normalize a ventilator-failure hook config (see
    :func:`_validate_hooks`).

    Fires when a ventilator fails or restarts — when a
    bedside ventilator stops supporting its patient and
    when it is running again — rather than when a NEWS2
    event fires.
    """
    return _validate_hooks(
        value, "ventilator-failure", "ventilator_failure_hooks"
    )


def validate_dialysis_failure_hooks(value):
    """Normalize a dialysis-failure hook config (see
    :func:`_validate_hooks`).

    Fires when a dialysis machine fails or restarts — when
    a bedside dialysis machine stops giving its patient
    renal replacement and when it is running again — rather
    than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "dialysis-failure", "dialysis_failure_hooks"
    )


def validate_cardiac_arrest_hooks(value):
    """Normalize a cardiac-arrest hook config (see
    :func:`_validate_hooks`).

    Fires when a cardiac arrest starts or ends — when a
    patient's heart stops beating effectively and when
    spontaneous circulation returns — rather than when a
    NEWS2 event fires.
    """
    return _validate_hooks(
        value, "cardiac-arrest", "cardiac_arrest_hooks"
    )


def validate_staff_shortage_hooks(value):
    """Normalize a staff-shortage hook config (see
    :func:`_validate_hooks`).

    Fires when a staff shortage starts or ends — when staff
    call in sick and the roster comes whole again — rather
    than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "staff-shortage", "staff_shortage_hooks"
    )


def validate_partition_hooks(value):
    """Normalize a partition hook config (see
    :func:`_validate_hooks`).

    Fires when a partition starts or ends — when the ward is
    cut off from the server and when it reconnects — rather
    than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "partition", "partition_hooks"
    )


def validate_dropout_hooks(value):
    """Normalize a dropout hook config (see
    :func:`_validate_hooks`).

    Fires when a monitor drops out or comes back — when a
    bed's monitor goes offline and when it returns — rather
    than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "dropout", "dropout_hooks"
    )


def validate_stale_hooks(value):
    """Normalize a stale-reading hook config (see
    :func:`_validate_hooks`).

    Fires when a monitor goes stale or fresh again — when a
    bed's monitor freezes on its last reading and when it
    resumes live readings — rather than when a NEWS2 event
    fires.
    """
    return _validate_hooks(
        value, "stale", "stale_hooks"
    )


def validate_sepsis_hooks(value):
    """Normalize a sepsis hook config (see
    :func:`_validate_hooks`).

    Fires when a sepsis deterioration starts or ends — when
    a patient's infection takes hold and when the patient
    stabilises again — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "sepsis", "sepsis_hooks"
    )


def validate_anaphylaxis_hooks(value):
    """Normalize an anaphylaxis hook config (see
    :func:`_validate_hooks`).

    Fires when an anaphylaxis reaction starts or ends — when
    a patient's allergic reaction takes hold and when the
    patient stabilises again — rather than when a NEWS2 event
    fires.
    """
    return _validate_hooks(
        value, "anaphylaxis", "anaphylaxis_hooks"
    )


def validate_hemorrhage_hooks(value):
    """Normalize a hemorrhage hook config (see
    :func:`_validate_hooks`).

    Fires when a hemorrhage starts or ends — when a
    patient's bleeding starts and when the bleeding is
    controlled — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "hemorrhage", "hemorrhage_hooks"
    )


def validate_cold_exposure_hooks(value):
    """Normalize a cold-exposure hook config (see
    :func:`_validate_hooks`).

    Fires when a cold exposure starts or ends — when a
    patient is left exposed to the cold and when the
    patient is rewarmed — rather than when a NEWS2 event
    fires.
    """
    return _validate_hooks(
        value, "cold-exposure", "cold_exposure_hooks"
    )


def validate_heat_exposure_hooks(value):
    """Normalize a heat-exposure hook config (see
    :func:`_validate_hooks`).

    Fires when a heat exposure starts or ends — when a
    patient is left exposed to the heat and when the
    patient is cooled — rather than when a NEWS2 event
    fires.
    """
    return _validate_hooks(
        value, "heat-exposure", "heat_exposure_hooks"
    )


def validate_smoke_inhalation_hooks(value):
    """Normalize a smoke-inhalation hook config (see
    :func:`_validate_hooks`).

    Fires when a smoke inhalation starts or ends — when
    a patient breathes smoke and when the patient reaches
    clean air — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "smoke-inhalation", "smoke_inhalation_hooks"
    )


def validate_opioid_overdose_hooks(value):
    """Normalize an opioid-overdose hook config (see
    :func:`_validate_hooks`).

    Fires when an opioid overdose starts or ends — when
    a patient overdoses on opioids and when the overdose
    is reversed — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "opioid-overdose", "opioid_overdose_hooks"
    )


def validate_pulmonary_embolism_hooks(value):
    """Normalize a pulmonary-embolism hook config (see
    :func:`_validate_hooks`).

    Fires when a pulmonary embolism starts or ends —
    when a patient embolises and when the embolism is
    treated — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "pulmonary-embolism", "pulmonary_embolism_hooks"
    )


def validate_stroke_hooks(value):
    """Normalize a stroke hook config (see
    :func:`_validate_hooks`).

    Fires when a stroke starts or ends — when a patient
    has a stroke and when the stroke is treated —
    rather than when a NEWS2 event fires.
    """
    return _validate_hooks(value, "stroke", "stroke_hooks")


def validate_hypoglycemia_hooks(value):
    """Normalize a hypoglycemia hook config (see
    :func:`_validate_hooks`).

    Fires when a hypoglycemia starts or ends — when a
    patient's blood glucose crashes and when glucose
    is given — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "hypoglycemia", "hypoglycemia_hooks"
    )


def validate_hyperkalemia_hooks(value):
    """Normalize a hyperkalemia hook config (see
    :func:`_validate_hooks`).

    Fires when a hyperkalemia starts or ends — when a
    patient's serum potassium climbs and when potassium
    is treated — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "hyperkalemia", "hyperkalemia_hooks"
    )


def validate_status_epilepticus_hooks(value):
    """Normalize a status-epilepticus hook config (see
    :func:`_validate_hooks`).

    Fires when a status epilepticus starts or ends —
    when a patient's seizure will not stop and when
    the seizure is stopped — rather than when a NEWS2
    event fires.
    """
    return _validate_hooks(
        value, "status_epilepticus", "status_epilepticus_hooks"
    )


def validate_diabetic_ketoacidosis_hooks(value):
    """Normalize a diabetic-ketoacidosis hook config (see
    :func:`_validate_hooks`).

    Fires when a diabetic ketoacidosis starts or ends —
    when a patient goes into ketoacidosis and when
    fluids and insulin close the anion gap — rather
    than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "diabetic_ketoacidosis",
        "diabetic_ketoacidosis_hooks",
    )


def validate_thyroid_storm_hooks(value):
    """Normalize a thyroid-storm hook config (see
    :func:`_validate_hooks`).

    Fires when a thyroid storm starts or ends —
    when a patient goes into thyroid storm and when
    beta blockade and antithyroid treatment bring
    the storm under control — rather than when a
    NEWS2 event fires.
    """
    return _validate_hooks(
        value, "thyroid_storm",
        "thyroid_storm_hooks",
    )


def validate_malignant_hyperthermia_hooks(value):
    """Normalize a malignant-hyperthermia hook config (see
    :func:`_validate_hooks`).

    Fires when a malignant hyperthermia starts or ends —
    when a patient goes into malignant hyperthermia and
    when dantrolene and cooling treat the crisis —
    rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "malignant_hyperthermia",
        "malignant_hyperthermia_hooks",
    )


def validate_tension_pneumothorax_hooks(value):
    """Normalize a tension-pneumothorax hook config (see
    :func:`_validate_hooks`).

    Fires when a tension pneumothorax starts or ends —
    when a patient develops a tension pneumothorax and
    when needle decompression and chest drainage relieve
    the tension — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "tension_pneumothorax",
        "tension_pneumothorax_hooks",
    )


def validate_adrenal_crisis_hooks(value):
    """Normalize an adrenal-crisis hook config (see
    :func:`_validate_hooks`).

    Fires when an adrenal crisis starts or ends —
    when a patient goes into adrenal crisis and
    when stress-dose hydrocortisone and fluids treat
    the crisis — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "adrenal_crisis",
        "adrenal_crisis_hooks",
    )


def validate_cardiogenic_shock_hooks(value):
    """Normalize a cardiogenic-shock hook config (see
    :func:`_validate_hooks`).

    Fires when a cardiogenic shock starts or ends —
    when a patient goes into cardiogenic shock and
    when inotrope support and reperfusion stabilise
    the pump — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "cardiogenic_shock",
        "cardiogenic_shock_hooks",
    )


def validate_pericardial_tamponade_hooks(value):
    """Normalize a pericardial-tamponade hook config (see
    :func:`_validate_hooks`).

    Fires when a pericardial tamponade starts or ends —
    when fluid in a patient's pericardial sac compresses
    the heart and stops it filling and when
    pericardiocentesis drains the sac — rather than when
    a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "pericardial_tamponade",
        "pericardial_tamponade_hooks",
    )


def validate_asthma_exacerbation_hooks(value):
    """Normalize an asthma-exacerbation hook config (see
    :func:`_validate_hooks`).

    Fires when a severe asthma exacerbation starts or
    ends — when a patient's narrowed, inflamed airways
    obstruct airflow and when bronchodilators and
    steroids open the airways again — rather than when
    a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "asthma_exacerbation",
        "asthma_exacerbation_hooks",
    )


def validate_serotonin_syndrome_hooks(value):
    """Normalize a serotonin-syndrome hook config (see
    :func:`_validate_hooks`).

    Fires when a severe serotonin syndrome starts or
    ends — when excess serotonin floods a patient and
    when benzodiazepines and cooling settle the
    syndrome again — rather than when
    a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "serotonin_syndrome",
        "serotonin_syndrome_hooks",
    )


def validate_myocardial_infarction_hooks(value):
    """Normalize a myocardial-infarction hook config (see
    :func:`_validate_hooks`).

    Fires when a myocardial infarction starts or
    ends — when a blocked coronary artery starves
    a patient's heart muscle and when reperfusion
    therapy settles the infarction again — rather
    than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "myocardial_infarction",
        "myocardial_infarction_hooks",
    )


def validate_aortic_dissection_hooks(value):
    """Normalize an aortic-dissection hook config (see
    :func:`_validate_hooks`).

    Fires when an aortic dissection starts or
    ends — when an intimal tear splits
    a patient's aortic wall and when impulse
    control and repair settle the dissection again — rather
    than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "aortic_dissection",
        "aortic_dissection_hooks",
    )


def validate_carbon_monoxide_poisoning_hooks(value):
    """Normalize a carbon-monoxide-poisoning hook config (see
    :func:`_validate_hooks`).

    Fires when carbon monoxide poisoning starts or
    ends — when carbon monoxide binds a patient's
    haemoglobin and starves the tissues and when
    removal from the source and high-flow oxygen
    settle the poisoning again — rather than when a
    NEWS2 event fires.
    """
    return _validate_hooks(
        value, "carbon_monoxide_poisoning",
        "carbon_monoxide_poisoning_hooks",
    )


def validate_bacterial_meningitis_hooks(value):
    """Normalize a bacterial-meningitis hook config (see
    :func:`_validate_hooks`).

    Fires when bacterial meningitis starts or
    ends — when bacteria inflame a patient's
    meninges and when antibiotics and supportive
    care settle the meningitis again — rather
    than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "bacterial_meningitis",
        "bacterial_meningitis_hooks",
    )


def validate_acute_pancreatitis_hooks(value):
    """Normalize an acute-pancreatitis hook config (see
    :func:`_validate_hooks`).

    Fires when acute pancreatitis starts or
    ends — when pancreatic enzymes inflame a
    patient's pancreas and when fluids, analgesia
    and supportive care settle the pancreatitis
    again — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "acute_pancreatitis",
        "acute_pancreatitis_hooks",
    )


def validate_acute_cholecystitis_hooks(value):
    """Normalize an acute-cholecystitis hook config (see
    :func:`_validate_hooks`).

    Fires when acute cholecystitis starts or
    ends — when an obstructed cystic duct inflames a
    patient's gallbladder and when antibiotics, fluids
    and supportive care settle the cholecystitis
    again — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "acute_cholecystitis",
        "acute_cholecystitis_hooks",
    )


def validate_acute_appendicitis_hooks(value):
    """Normalize an acute-appendicitis hook config (see
    :func:`_validate_hooks`).

    Fires when acute appendicitis starts or
    ends — when a blocked appendiceal lumen inflames a
    patient's appendix and when antibiotics, fluids
    and surgical care settle the appendicitis
    again — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "acute_appendicitis",
        "acute_appendicitis_hooks",
    )


def validate_acute_diverticulitis_hooks(value):
    """Normalize an acute-diverticulitis hook config (see
    :func:`_validate_hooks`).

    Fires when acute diverticulitis starts or
    ends — when infected colonic diverticula inflame a
    patient's bowel wall and when antibiotics, fluids
    and bowel rest settle the diverticulitis
    again — rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "acute_diverticulitis",
        "acute_diverticulitis_hooks",
    )


def validate_pyelonephritis_hooks(value):
    """Normalize a pyelonephritis hook config (see
    :func:`_validate_hooks`).

    Fires when pyelonephritis starts or ends —
    when bacteria ascend the urinary tract and
    infect a patient's kidney and renal pelvis
    and when antibiotics and fluids settle the
    pyelonephritis again — rather than when a
    NEWS2 event fires.
    """
    return _validate_hooks(
        value, "pyelonephritis",
        "pyelonephritis_hooks",
    )


def validate_acute_pneumonia_hooks(value):
    """Normalize an acute-pneumonia hook config (see
    :func:`_validate_hooks`).

    Fires when acute pneumonia starts or ends —
    when infection consolidates a patient's lung
    tissue and impairs gas exchange and when
    antibiotics and oxygen settle the acute
    pneumonia again — rather than when a NEWS2
    event fires.
    """
    return _validate_hooks(
        value, "acute_pneumonia",
        "acute_pneumonia_hooks",
    )


def validate_copd_exacerbation_hooks(value):
    """Normalize a COPD-exacerbation hook config (see
    :func:`_validate_hooks`).

    Fires when a COPD exacerbation starts or ends —
    when inflamed, narrowed airways and air trapping
    worsen a patient's ventilation and when
    bronchodilators, steroids, and controlled oxygen
    settle the COPD exacerbation again — rather than
    when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "copd_exacerbation",
        "copd_exacerbation_hooks",
    )


def validate_acute_heart_failure_hooks(value):
    """Normalize an acute-heart-failure hook config (see
    :func:`_validate_hooks`).

    Fires when acute heart failure starts or ends —
    when a failing left ventricle floods the lungs
    with pulmonary oedema and when diuretics,
    vasodilators, and oxygen settle the acute heart
    failure again — rather than when a NEWS2 event
    fires.
    """
    return _validate_hooks(
        value, "acute_heart_failure",
        "acute_heart_failure_hooks",
    )


def validate_alcohol_withdrawal_hooks(value):
    """Normalize an alcohol-withdrawal hook config (see
    :func:`_validate_hooks`).

    Fires when alcohol withdrawal starts or ends —
    when abrupt abstinence unleashes a sympathetic
    surge and when benzodiazepines and supportive
    care settle the alcohol withdrawal again —
    rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "alcohol_withdrawal",
        "alcohol_withdrawal_hooks",
    )


def validate_bowel_obstruction_hooks(value):
    """Normalize a bowel-obstruction hook config (see
    :func:`_validate_hooks`).

    Fires when a bowel obstruction starts or ends —
    when a blocked bowel traps fluid and gas and
    when nasogastric decompression, IV fluids, and
    surgery settle the bowel obstruction again —
    rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "bowel_obstruction",
        "bowel_obstruction_hooks",
    )


def validate_acute_kidney_injury_hooks(value):
    """Normalize an acute-kidney-injury hook config (see
    :func:`_validate_hooks`).

    Fires when acute kidney injury starts or ends —
    when failing kidneys stop clearing fluid, acid,
    and potassium and when fluids, stopping
    nephrotoxic drugs, and treating the cause
    settle the acute kidney injury again — rather
    than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "acute_kidney_injury",
        "acute_kidney_injury_hooks",
    )


def validate_rhabdomyolysis_hooks(value):
    """Normalize a rhabdomyolysis hook config (see
    :func:`_validate_hooks`).

    Fires when rhabdomyolysis starts or ends —
    when broken-down muscle releases myoglobin,
    potassium, and acid and when aggressive IV
    fluids, correcting electrolytes, and treating
    the cause settle the rhabdomyolysis again —
    rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "rhabdomyolysis",
        "rhabdomyolysis_hooks",
    )


def validate_acute_liver_failure_hooks(value):
    """Normalize an acute-liver-failure hook config (see
    :func:`_validate_hooks`).

    Fires when acute liver failure starts or ends —
    when the failing liver stops clearing toxins,
    ammonia, and lactate and when liver support,
    correcting electrolytes, and treating the cause
    settle the acute liver failure again — rather
    than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "acute_liver_failure",
        "acute_liver_failure_hooks",
    )


def validate_necrotizing_fasciitis_hooks(value):
    """Normalize a necrotizing-fasciitis hook config (see
    :func:`_validate_hooks`).

    Fires when necrotizing fasciitis starts or ends —
    when infection destroys fascia and soft
    tissue and releases toxins and when urgent
    surgical debridement, broad-spectrum
    antibiotics, and fluids settle the
    necrotizing fasciitis again — rather
    than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "necrotizing_fasciitis",
        "necrotizing_fasciitis_hooks",
    )


def validate_toxic_shock_syndrome_hooks(value):
    """Normalize a toxic-shock-syndrome hook config (see
    :func:`_validate_hooks`).

    Fires when toxic shock syndrome starts or ends —
    when toxins flood the circulation and
    dilate vessels and when source
    control and clindamycin, antibiotics,
    fluids, and vasopressors settle the
    toxic shock syndrome again — rather
    than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "toxic_shock_syndrome",
        "toxic_shock_syndrome_hooks",
    )


def validate_myxedema_coma_hooks(value):
    """Normalize a myxedema-coma hook config (see
    :func:`_validate_hooks`).

    Fires when myxedema coma starts or ends —
    when severe hypothyroidism slows
    metabolism and blunts ventilatory drive
    and when levothyroxine, hydrocortisone,
    passive rewarming, and ventilatory
    support settle the myxedema coma again —
    rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "myxedema_coma",
        "myxedema_coma_hooks",
    )


def validate_acute_respiratory_distress_syndrome_hooks(value):
    """Normalize an acute-respiratory-distress-syndrome
    hook config (see :func:`_validate_hooks`).

    Fires when acute respiratory distress
    syndrome starts or ends — when inflamed,
    fluid-filled alveoli impair gas exchange
    and when lung-protective ventilation,
    PEEP, prone positioning, and treating
    the underlying cause settle the acute
    respiratory distress syndrome again —
    rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "acute_respiratory_distress_syndrome",
        "acute_respiratory_distress_syndrome_hooks",
    )


def validate_hypertensive_emergency_hooks(value):
    """Normalize a hypertensive-emergency hook
    config (see :func:`_validate_hooks`).

    Fires when hypertensive emergency starts
    or ends — when blood pressure surges past
    autoregulation and when a controlled IV
    antihypertensive infusion, arterial-line
    monitoring, and treating the underlying
    cause settle the hypertensive emergency
    again — rather than when a NEWS2 event
    fires.
    """
    return _validate_hooks(
        value, "hypertensive_emergency",
        "hypertensive_emergency_hooks",
    )


def validate_neuroleptic_malignant_syndrome_hooks(value):
    """Normalize a neuroleptic-malignant-syndrome
    hook config (see :func:`_validate_hooks`).

    Fires when neuroleptic malignant syndrome
    starts or ends — when dopamine blockade
    sets off lead-pipe rigidity and autonomic
    instability and when stopping the dopamine
    antagonist, benzodiazepines, active
    cooling, and supportive care settle the
    neuroleptic malignant syndrome again —
    rather than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "neuroleptic_malignant_syndrome",
        "neuroleptic_malignant_syndrome_hooks",
    )


def validate_acute_mesenteric_ischemia_hooks(value):
    """Normalize an acute-mesenteric-ischemia
    hook config (see :func:`_validate_hooks`).

    Fires when acute mesenteric ischemia
    starts or ends — when a mesenteric
    arterial occlusion starves the bowel of
    blood and when anticoagulation, IV
    fluids, broad-spectrum antibiotics, and
    urgent revascularisation restore
    perfusion and settle the acute
    mesenteric ischemia again — rather than
    when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "acute_mesenteric_ischemia",
        "acute_mesenteric_ischemia_hooks",
    )


def validate_acute_cholangitis_hooks(value):
    """Normalize an acute-cholangitis
    hook config (see :func:`_validate_hooks`).

    Fires when acute cholangitis
    starts or ends — when a blocked bile
    duct traps infected bile under
    pressure and when IV fluids,
    broad-spectrum antibiotics, and
    urgent biliary drainage relieve
    the obstruction and settle the acute
    cholangitis again — rather than
    when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "acute_cholangitis",
        "acute_cholangitis_hooks",
    )


def validate_hemolytic_transfusion_reaction_hooks(value):
    """Normalize a hemolytic-transfusion-reaction
    hook config (see :func:`_validate_hooks`).

    Fires when a hemolytic transfusion reaction
    starts or ends — when an incompatible
    transfusion destroys transfused red cells
    and when stopping the transfusion, IV
    fluids, and supportive care halt the
    hemolysis and settle the hemolytic
    transfusion reaction again — rather than
    when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "hemolytic_transfusion_reaction",
        "hemolytic_transfusion_reaction_hooks",
    )


def validate_alarm_storm_hooks(value):
    """Normalize an alarm-storm hook config (see
    :func:`_validate_hooks`).

    Fires when an alarm storm starts or ends — when the ward
    raises at least ``threshold`` alarms within ``window_s``
    seconds, and when the rate falls back below it — rather
    than when a NEWS2 event fires.
    """
    return _validate_hooks(
        value, "alarm-storm", "alarm_storm_hooks"
    )


class AlertHooks:
    """The configured hooks for one ward event, shared by its monitors.

    ``kind`` labels the event in log messages (``"trend-alert"``,
    ``"escalation"``, ``"boarding-full"``, ``"wait-time"``,
    ``"missed-dose"``, ``"discharge-readiness"``,
    ``"discharge-priority"``, ``"oxygen-outage"``,
    ``"power-outage"``, ``"sensor-drift"``, ``"bed-blocker"``, or
    ``"network-outage"``, ``"medication-stockout"``,
    ``"pump-failure"``, ``"lab-delay"``, ``"lab-overdue"``,
    ``"ventilator-failure"``, ``"dialysis-failure"``,
    ``"cardiac-arrest"``, ``"staff-shortage"``, ``"partition"``,
    ``"dropout"``, ``"stale"``, ``"sepsis"``,
    ``"anaphylaxis"``, ``"hemorrhage"``, ``"cold-exposure"``,
    ``"heat-exposure"``, ``"smoke-inhalation"``,
    ``"opioid-overdose"``, ``"pulmonary-embolism"``, or
    ``"alarm-storm"``); it changes
    nothing about delivery.
    """

    def __init__(self, webhook_url=None, callback=None,
                 timeout_s=DEFAULT_WEBHOOK_TIMEOUT_S,
                 max_retries=DEFAULT_MAX_RETRIES,
                 retry_backoff_s=DEFAULT_RETRY_BACKOFF_S,
                 kind="trend-alert"):
        if webhook_url is not None:
            if not isinstance(webhook_url, str) or not webhook_url.startswith(
                ("http://", "https://")
            ):
                raise ValueError(
                    "alert hooks webhook_url must be an http(s) URL, "
                    "got %r" % (webhook_url,)
                )
        if callback is not None and not callable(callback):
            raise ValueError(
                "alert hooks callback must be callable, got %r"
                % (callback,)
            )
        if (
            isinstance(timeout_s, bool)
            or not isinstance(timeout_s, (int, float))
            or timeout_s <= 0
        ):
            raise ValueError(
                "alert hooks timeout_s must be a number > 0, got %r"
                % (timeout_s,)
            )
        if (
            isinstance(max_retries, bool)
            or not isinstance(max_retries, int)
            or max_retries < 0
        ):
            raise ValueError(
                "alert hooks max_retries must be an integer >= 0, "
                "got %r" % (max_retries,)
            )
        if (
            isinstance(retry_backoff_s, bool)
            or not isinstance(retry_backoff_s, (int, float))
            or retry_backoff_s <= 0
        ):
            raise ValueError(
                "alert hooks retry_backoff_s must be a number > 0, "
                "got %r" % (retry_backoff_s,)
            )
        self.webhook_url = webhook_url
        self.callback = callback
        self.timeout_s = float(timeout_s)
        self.max_retries = max_retries
        self.retry_backoff_s = float(retry_backoff_s)
        self.kind = kind
        self._lock = threading.Lock()
        # Deliveries attempted and deliveries that failed, counted
        # per channel: one alert with both a webhook and a callback
        # counts as two invocations. ``failed`` counts channels
        # that never delivered after all their retries; ``retries``
        # counts every re-attempt; ``delivered`` counts channels
        # that eventually landed, including after a retry.
        self.invoked = 0
        self.failed = 0
        self.retries = 0
        self.delivered = 0
        self._threads = []

    @property
    def configured(self):
        """True when at least one hook channel is set."""
        return self.webhook_url is not None or self.callback is not None

    def fire(self, payload, record=None):
        """Invoke the configured hooks for one fired alert.

        ``payload`` is the alert as a plain dict (bed, raised time,
        rule, scores). ``record`` is the alert or episode dict the
        delivery outcome is recorded on, when given: it gets
        ``"hook_retries"`` (retry attempts so far for this event)
        and ``"hook_final_status"`` (``"delivered"`` when every
        invoked channel landed, ``"failed"`` when any channel
        gave up, ``"pending"`` while a webhook delivery is still
        in flight, ``"not_invoked"`` when no hook is configured).
        The record is updated in place as the delivery settles,
        so a snapshot taken later shows the final outcome.
        Returns ``{"invoked": bool, "errors": [...], "retries": int,
        "final_status": str}``: ``invoked`` is True when at least
        one channel was attempted, ``errors`` lists synchronous
        failures — a callback that raised. A webhook is dispatched
        in a daemon thread, so its failure is not known yet at
        return time: it is logged and counted in :meth:`summary`
        when the thread finishes, and the record is updated then.
        Never raises.
        """
        if not self.configured:
            if record is not None:
                record["hook_retries"] = 0
                record["hook_final_status"] = "not_invoked"
            return {
                "invoked": False,
                "errors": [],
                "retries": 0,
                "final_status": "not_invoked",
            }
        # Per-delivery state, shared with the webhook thread:
        # each channel's outcome so far, and the retries spent.
        # ``webhook``/``callback`` are None (not configured),
        # "pending" (in flight), "delivered", or "failed".
        state = {
            "record": record,
            "webhook": None,
            "callback": None,
            "retries": 0,
        }
        invoked = False
        errors = []
        if self.callback is not None:
            invoked = True
            with self._lock:
                self.invoked += 1
            try:
                self.callback(dict(payload))
                state["callback"] = "delivered"
                with self._lock:
                    self.delivered += 1
            except Exception as e:  # noqa: BLE001 - a hook must not kill a tick
                errors.append(str(e))
                state["callback"] = "failed"
                with self._lock:
                    self.failed += 1
                log.warning("%s callback failed: %s", self.kind, e)
        if self.webhook_url is not None:
            invoked = True
            with self._lock:
                self.invoked += 1
            state["webhook"] = "pending"
            thread = threading.Thread(
                target=self._post_webhook,
                args=(dict(payload), state),
                daemon=True,
            )
            with self._lock:
                self._threads.append(thread)
            thread.start()
        final = self._settle(state)
        return {
            "invoked": invoked,
            "errors": errors,
            "retries": state["retries"],
            "final_status": final,
        }

    def _settle(self, state):
        """Recompute one delivery's final status and record it.

        ``"pending"`` while any channel is still in flight,
        ``"failed"`` when any channel gave up, ``"delivered"``
        when every invoked channel landed. Writes
        ``hook_retries`` and ``hook_final_status`` onto the
        delivery's record, when there is one. Returns the status.
        """
        with self._lock:
            statuses = [
                s
                for s in (state["webhook"], state["callback"])
                if s is not None
            ]
            if "pending" in statuses:
                final = "pending"
            elif "failed" in statuses:
                final = "failed"
            elif statuses:
                final = "delivered"
            else:
                final = "not_invoked"
            record = state["record"]
            if record is not None:
                record["hook_retries"] = state["retries"]
                record["hook_final_status"] = final
            return final

    def _post_webhook(self, payload, state):
        """POST one alert payload, retrying failures with backoff.

        A 2xx response counts as delivered; a connection error, a
        timeout, or any other status counts as a failed attempt,
        retried after ``retry_backoff_s`` seconds, doubling after
        each failed attempt, up to ``max_retries`` retries. Runs
        in a daemon thread, so the backoff sleeps never stall a
        ward tick. Each retry and the final outcome are counted
        in :meth:`summary` and recorded on the delivery's record
        via :meth:`_settle`.
        """
        try:
            self._post_webhook_with_retries(payload, state)
        finally:
            with self._lock:
                self._threads = [
                    t for t in self._threads if t.is_alive()
                ]

    def _post_webhook_with_retries(self, payload, state):
        """The retry loop for one webhook delivery (see
        :meth:`_post_webhook`). Returns when the payload is
        delivered or the retries are exhausted."""
        attempts = 0
        while True:
            attempts += 1
            error = None
            try:
                request = urllib.request.Request(
                    self.webhook_url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(
                    request, timeout=self.timeout_s
                ) as resp:
                    resp.read()
                    if 200 <= resp.status < 300:
                        with self._lock:
                            self.delivered += 1
                        state["webhook"] = "delivered"
                        self._settle(state)
                        return
                    error = "webhook returned HTTP %d" % resp.status
            except Exception as e:  # noqa: BLE001 - best effort, never fatal
                error = str(e)
            if attempts > self.max_retries:
                with self._lock:
                    self.failed += 1
                log.warning(
                    "%s webhook to %s failed after %d attempts: %s",
                    self.kind,
                    self.webhook_url,
                    attempts,
                    error,
                )
                state["webhook"] = "failed"
                self._settle(state)
                return
            with self._lock:
                self.retries += 1
                state["retries"] += 1
            delay = self.retry_backoff_s * (2 ** (attempts - 1))
            log.warning(
                "%s webhook to %s failed (%s); retry %d/%d in %.1fs",
                self.kind,
                self.webhook_url,
                error,
                attempts,
                self.max_retries,
                delay,
            )
            time.sleep(delay)
        # Unreachable: the loop returns on delivery or on giving up.


    def wait(self, timeout=None):
        """Wait for pending webhook deliveries to finish.

        Joins the threads started so far; returns True when none are
        still running. Tests use this to assert on a stub server
        without sleeping; the ward itself never waits.
        """
        with self._lock:
            threads = list(self._threads)
        deadline = None
        if timeout is not None:
            deadline = time.monotonic() + timeout
        for thread in threads:
            remaining = None
            if deadline is not None:
                remaining = max(0.0, deadline - time.monotonic())
            thread.join(timeout=remaining)
        with self._lock:
            return not any(t.is_alive() for t in self._threads)

    def summary(self):
        """Hook totals as plain JSON data."""
        with self._lock:
            return {
                "configured": self.configured,
                "invoked": self.invoked,
                "failed": self.failed,
                "retries": self.retries,
                "delivered": self.delivered,
            }


# Backwards-compatible name: trend-alert hooks were the first
# event to use this machinery.
TrendAlertHooks = AlertHooks
