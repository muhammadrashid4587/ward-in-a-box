"""Chaos events: device dropout, alarm storms, stale readings, partitions,
discharges, pharmacy stockouts, slow sensor drift, staff shortages, bed
blockers, oxygen outages, power outages, network outages, medication
stockouts, infusion pump failures, lab-result delays, ventilator failures,
dialysis failures, cardiac arrests, sepsis deterioration, anaphylaxis,
hemorrhage, cold exposure, heat exposure, smoke inhalation,
opioid overdose, pulmonary embolism, stroke,
hypoglycemia, hyperkalemia,
status epilepticus, diabetic ketoacidosis,
thyroid storm, malignant hyperthermia,
tension pneumothorax, adrenal crisis,
cardiogenic shock,
pericardial tamponade, asthma exacerbation,
serotonin syndrome,
myocardial infarction, aortic dissection,
carbon monoxide poisoning, bacterial meningitis,
acute pancreatitis, acute cholecystitis,
acute appendicitis, acute diverticulitis,
pyelonephritis, acute pneumonia,
COPD exacerbation,
acute heart failure,
alcohol withdrawal, bowel obstruction,
acute kidney injury, rhabdomyolysis,
acute liver failure, necrotizing fasciitis, toxic shock syndrome,
myxedema coma,
acute respiratory distress syndrome,
hypertensive emergency,
neuroleptic malignant syndrome,
acute mesenteric ischemia,
acute cholangitis,
hemolytic transfusion reaction."""

from .staffing import ROLES
from .vitals import NORMAL, PLAUSIBLE

VALID_TYPES = ("dropout", "alarm_storm", "stale", "partition", "discharge", "stockout", "sensor_drift", "staff_shortage", "bed_blocker", "oxygen_outage", "power_outage", "network_outage", "medication_stockout", "pump_failure", "lab_delay", "ventilator_failure", "dialysis_failure", "cardiac_arrest", "sepsis", "anaphylaxis", "hemorrhage", "cold_exposure", "heat_exposure", "smoke_inhalation", "opioid_overdose", "pulmonary_embolism", "stroke", "hypoglycemia", "hyperkalemia", "status_epilepticus", "diabetic_ketoacidosis", "thyroid_storm", "malignant_hyperthermia", "tension_pneumothorax", "adrenal_crisis", "cardiogenic_shock", "pericardial_tamponade", "asthma_exacerbation", "serotonin_syndrome", "myocardial_infarction", "aortic_dissection", "carbon_monoxide_poisoning", "bacterial_meningitis", "acute_pancreatitis", "acute_cholecystitis", "acute_appendicitis", "acute_diverticulitis", "pyelonephritis", "acute_pneumonia", "copd_exacerbation", "acute_heart_failure", "alcohol_withdrawal", "bowel_obstruction", "acute_kidney_injury", "rhabdomyolysis", "acute_liver_failure", "necrotizing_fasciitis", "toxic_shock_syndrome", "myxedema_coma", "acute_respiratory_distress_syndrome", "hypertensive_emergency", "neuroleptic_malignant_syndrome", "acute_mesenteric_ischemia", "acute_cholangitis", "hemolytic_transfusion_reaction")

# Default readings a monitor buffers locally while the network is
# down, per bed, before the oldest drops off — ten minutes at
# 1 Hz, so an ordinary outage loses nothing.
DEFAULT_NETWORK_BACKLOG_CAP = 300

# Why a bed is blocked: awaiting a porter to move the patient,
# an isolation clean after an infectious patient, or an equipment
# fault on the bed itself.
BLOCK_REASONS = ("porter", "isolation_clean", "equipment_fault")


def validate_ventilator(ventilator):
    """A ventilator-failure config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once their ventilator has
    stopped, because they have lost ventilatory support: a
    ventilator that stops lets the SpO2 fall and the
    respiratory rate climb. ``recovery_rate`` is how fast
    each vital's drift shrinks back toward zero per second
    once the ventilator is running again (default the
    largest absolute drift rate) — a positive finite number.
    A config with no drift does nothing at all, so it is
    rejected. Which patient is affected is not part of the
    config: it is the patient's own ventilator (see
    ``Monitor.on_ventilator``) — the ventilator supports
    whoever is on it, and a bed with no ventilator has no
    ventilator to fail.
    """
    if not isinstance(ventilator, dict):
        raise ValueError(
            "ventilator_failure needs a ventilator config, got %r"
            % (ventilator,)
        )
    drift = validate_drift(ventilator.get("drift"))
    recovery_rate = ventilator.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "ventilator_failure: recovery_rate must be a positive "
            "finite number, got %r" % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_dialysis(dialysis):
    """A dialysis-failure config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once their dialysis machine
    has stopped, because they have lost renal replacement:
    a dialysis machine that stops lets fluid build up, so
    the blood pressure climbs and the heart rate climbs with
    it. ``recovery_rate`` is how fast each vital's drift
    shrinks back toward zero per second once the machine is
    running again (default the largest absolute drift rate)
    — a positive finite number. A config with no drift does
    nothing at all, so it is rejected. Which patient is
    affected is not part of the config: it is the patient's
    own dialysis (see ``Monitor.on_dialysis``) — the machine
    treats whoever is on it, and a bed with no dialysis has
    no machine to fail.
    """
    if not isinstance(dialysis, dict):
        raise ValueError(
            "dialysis_failure needs a dialysis config, got %r"
            % (dialysis,)
        )
    drift = validate_drift(dialysis.get("drift"))
    recovery_rate = dialysis.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "dialysis_failure: recovery_rate must be a positive "
            "finite number, got %r" % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_cardiac_arrest(cardiac_arrest):
    """A cardiac-arrest config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once their heart has stopped
    beating effectively: a heart that stops lets the heart
    rate fall toward asystole, the saturation fall as no
    blood is moving, and the respiratory rate fall as
    breathing stops. ``recovery_rate`` is how fast each
    vital's drift shrinks back toward zero per second once
    the arrest is over — the return of spontaneous
    circulation — (default the largest absolute drift rate)
    — a positive finite number. A config with no drift does
    nothing at all, so it is rejected. Which patient is
    affected is not part of the config: any patient can
    arrest, so the event targets beds directly, with no
    device flag to gate on — unlike a ventilator or dialysis
    failure, there is no machine to be on.
    """
    if not isinstance(cardiac_arrest, dict):
        raise ValueError(
            "cardiac_arrest needs a cardiac_arrest config, got %r"
            % (cardiac_arrest,)
        )
    drift = validate_drift(cardiac_arrest.get("drift"))
    recovery_rate = cardiac_arrest.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "cardiac_arrest: recovery_rate must be a positive "
            "finite number, got %r" % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_sepsis(sepsis):
    """A sepsis-deterioration config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once sepsis has taken hold:
    an infection taking hold lets the temperature climb
    toward fever, the heart rate climb, the respiratory
    rate climb, and the blood pressure fall as the patient
    goes septic. ``recovery_rate`` is how fast each vital's
    drift shrinks back toward zero per second once the
    deterioration is over — the patient stabilising on
    treatment — (default the largest absolute drift rate)
    — a positive finite number. A config with no drift does
    nothing at all, so it is rejected. Which patient is
    affected is not part of the config: any patient can go
    septic, so the event targets beds directly, with no
    device flag to gate on — unlike a ventilator or dialysis
    failure, there is no machine to be on.
    """
    if not isinstance(sepsis, dict):
        raise ValueError(
            "sepsis needs a sepsis config, got %r" % (sepsis,)
        )
    drift = validate_drift(sepsis.get("drift"))
    recovery_rate = sepsis.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "sepsis: recovery_rate must be a positive "
            "finite number, got %r" % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_anaphylaxis(anaphylaxis):
    """An anaphylaxis config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once an allergic reaction
    has taken hold: the airways narrow, so the SpO2 falls
    and the respiratory rate climbs, the blood pressure
    collapses, and the heart rate climbs to compensate.
    ``recovery_rate`` is how fast each vital's drift shrinks
    back toward zero per second once the reaction is over —
    the patient stabilising on treatment — (default the
    largest absolute drift rate) — a positive finite number.
    A config with no drift does nothing at all, so it is
    rejected. Which patient is affected is not part of the
    config: any patient can react, so the event targets beds
    directly, with no device flag to gate on — unlike a
    ventilator or dialysis failure, there is no machine to
    be on.
    """
    if not isinstance(anaphylaxis, dict):
        raise ValueError(
            "anaphylaxis needs an anaphylaxis config, got %r"
            % (anaphylaxis,)
        )
    drift = validate_drift(anaphylaxis.get("drift"))
    recovery_rate = anaphylaxis.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "anaphylaxis: recovery_rate must be a positive "
            "finite number, got %r" % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_hemorrhage(hemorrhage):
    """A hemorrhage config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once the patient starts
    bleeding: the blood pressure falls as volume is lost,
    the heart rate climbs to compensate, and the
    respiratory rate climbs with it. ``recovery_rate`` is
    how fast each vital's drift shrinks back toward zero
    per second once the bleeding is controlled — the
    patient stabilising on treatment — (default the
    largest absolute drift rate) — a positive finite
    number. A config with no drift does nothing at all, so
    it is rejected. Which patient is affected is not part
    of the config: any patient can bleed, so the event
    targets beds directly, with no device flag to gate on
    — unlike a ventilator or dialysis failure, there is no
    machine to be on.
    """
    if not isinstance(hemorrhage, dict):
        raise ValueError(
            "hemorrhage needs a hemorrhage config, got %r"
            % (hemorrhage,)
        )
    drift = validate_drift(hemorrhage.get("drift"))
    recovery_rate = hemorrhage.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "hemorrhage: recovery_rate must be a positive "
            "finite number, got %r" % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }



def validate_cold_exposure(cold_exposure):
    """A cold-exposure config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once the patient is left
    exposed to the cold (a failed warming blanket, a cold
    transfer corridor): the temperature falls, and the
    heart rate, respiratory rate, and systolic pressure
    fall with it as the patient cools. ``recovery_rate`` is
    how fast each vital's drift shrinks back toward zero
    per second once the patient is rewarmed — the patient
    stabilising on treatment — (default the largest
    absolute drift rate) — a positive finite number. A
    config with no drift does nothing at all, so it is
    rejected. Which patient is affected is not part of the
    config: any patient can be left cold, so the event
    targets beds directly, with no device flag to gate on
    — unlike a ventilator or dialysis failure, there is no
    machine to be on.
    """
    if not isinstance(cold_exposure, dict):
        raise ValueError(
            "cold_exposure needs a cold_exposure config, got %r"
            % (cold_exposure,)
        )
    drift = validate_drift(cold_exposure.get("drift"))
    recovery_rate = cold_exposure.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "cold_exposure: recovery_rate must be a positive "
            "finite number, got %r" % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_heat_exposure(heat_exposure):
    """A heat-exposure config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once the patient is left
    exposed to the heat (a failed cooling system, a hot
    transfer corridor, a heatwave ward): the temperature
    climbs, and the heart rate and respiratory rate climb
    with it while the systolic pressure falls as the
    patient overheats toward hyperthermia. ``recovery_rate``
    is how fast each vital's drift shrinks back toward zero
    per second once the patient is cooled — the patient
    stabilising on treatment — (default the largest
    absolute drift rate) — a positive finite number. A
    config with no drift does nothing at all, so it is
    rejected. Which patient is affected is not part of the
    config: any patient can be left in the heat, so the
    event targets beds directly, with no device flag to
    gate on — unlike a ventilator or dialysis failure,
    there is no machine to be on.
    """
    if not isinstance(heat_exposure, dict):
        raise ValueError(
            "heat_exposure needs a heat_exposure config, got %r"
            % (heat_exposure,)
        )
    drift = validate_drift(heat_exposure.get("drift"))
    recovery_rate = heat_exposure.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "heat_exposure: recovery_rate must be a positive "
            "finite number, got %r" % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_smoke_inhalation(smoke_inhalation):
    """A smoke-inhalation config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once the patient is caught
    in smoke (a fire on the ward, smoke drifting from a
    neighbouring bay): the saturation falls as the airways
    are injured, and the respiratory rate and heart rate
    climb as the patient works harder to breathe.
    ``recovery_rate`` is how fast each vital's drift
    shrinks back toward zero per second once the patient
    is moved to clean air — the patient stabilising on
    treatment — (default the largest absolute drift rate)
    — a positive finite number. A config with no drift
    does nothing at all, so it is rejected. Which patient
    is affected is not part of the config: any patient can
    breathe smoke, so the event targets beds directly,
    with no device flag to gate on — unlike a ventilator
    or dialysis failure, there is no machine to be on.
    """
    if not isinstance(smoke_inhalation, dict):
        raise ValueError(
            "smoke_inhalation needs a smoke_inhalation config, got %r"
            % (smoke_inhalation,)
        )
    drift = validate_drift(smoke_inhalation.get("drift"))
    recovery_rate = smoke_inhalation.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "smoke_inhalation: recovery_rate must be a positive "
            "finite number, got %r" % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_opioid_overdose(opioid_overdose):
    """An opioid-overdose config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once an opioid overdose
    takes hold (a dose too large for the patient, a
    patient-controlled pump pressed too often): the
    respiratory rate falls as breathing is depressed, the
    saturation falls with it, and the heart rate and
    systolic pressure fall as the patient sinks.
    ``recovery_rate`` is how fast each vital's drift
    shrinks back toward zero per second once the overdose
    is reversed — naloxone given, the patient stabilising
    on treatment — (default the largest absolute drift
    rate) — a positive finite number. A config with no
    drift does nothing at all, so it is rejected. Which
    patient is affected is not part of the config: any
    patient given opioids can overdose, so the event
    targets beds directly, with no device flag to gate
    on — unlike a ventilator or dialysis failure, there
    is no machine to be on.
    """
    if not isinstance(opioid_overdose, dict):
        raise ValueError(
            "opioid_overdose needs an opioid_overdose config, got %r"
            % (opioid_overdose,)
        )
    drift = validate_drift(opioid_overdose.get("drift"))
    recovery_rate = opioid_overdose.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "opioid_overdose: recovery_rate must be a positive "
            "finite number, got %r" % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_pulmonary_embolism(pulmonary_embolism):
    """A pulmonary-embolism config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once a clot lodges in the
    pulmonary arteries (a deep-vein thrombosis embolising
    after surgery or immobility): the saturation falls as
    ventilated lung goes unperfused, the respiratory rate
    and heart rate climb to compensate, and the systolic
    pressure falls as the right heart strains against the
    obstruction. ``recovery_rate`` is how fast each
    vital's drift shrinks back toward zero per second
    once the embolism is treated — anticoagulation
    started, the patient stabilising on treatment —
    (default the largest absolute drift rate) — a
    positive finite number. A config with no drift does
    nothing at all, so it is rejected. Which patient is
    affected is not part of the config: any patient can
    throw a clot, so the event targets beds directly,
    with no device flag to gate on — unlike a ventilator
    or dialysis failure, there is no machine to be on.
    """
    if not isinstance(pulmonary_embolism, dict):
        raise ValueError(
            "pulmonary_embolism needs a pulmonary_embolism "
            "config, got %r" % (pulmonary_embolism,)
        )
    drift = validate_drift(pulmonary_embolism.get("drift"))
    recovery_rate = pulmonary_embolism.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "pulmonary_embolism: recovery_rate must be a "
            "positive finite number, got %r" % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_stroke(stroke):
    """A stroke config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once a stroke strikes (a
    blocked or burst cerebral vessel): the systolic and
    diastolic pressures climb as the body drives blood
    toward the injured brain, the heart rate falls and
    the breathing slows and shallows as pressure inside
    the skull rises, and the saturation falls as the
    airway is less well protected. ``recovery_rate`` is
    how fast each vital's drift shrinks back toward
    zero per second once the stroke is treated —
    thrombolysis or thrombectomy done, the patient
    stabilising on treatment — (default the largest
    absolute drift rate) — a positive finite number. A
    config with no drift does nothing at all, so it is
    rejected. Which patient is affected is not part of
    the config: any patient can have a stroke, so the
    event targets beds directly, with no device flag to
    gate on — unlike a ventilator or dialysis failure,
    there is no machine to be on.
    """
    if not isinstance(stroke, dict):
        raise ValueError(
            "stroke needs a stroke config, got %r" % (stroke,)
        )
    drift = validate_drift(stroke.get("drift"))
    recovery_rate = stroke.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "stroke: recovery_rate must be a positive "
            "finite number, got %r" % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }



def validate_hypoglycemia(hypoglycemia):
    """A hypoglycemia config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once their blood glucose
    crashes: the heart rate, respiratory rate, and
    systolic pressure climb with the sympathetic
    (adrenaline) response, while the temperature falls
    as they sweat and the saturation dips as
    consciousness is impaired. ``recovery_rate`` is how
    fast each vital's drift shrinks back toward zero per
    second once glucose is given — oral glucose or IV
    dextrose done, the patient stabilising — (default
    the largest absolute drift rate) — a positive finite
    number. A config with no drift does nothing at all,
    so it is rejected. Which patient is affected is not
    part of the config: any patient can become
    hypoglycemic, so the event targets beds directly,
    with no device flag to gate on — unlike a ventilator
    or dialysis failure, there is no machine to be on.
    """
    if not isinstance(hypoglycemia, dict):
        raise ValueError(
            "hypoglycemia needs a hypoglycemia config, got %r"
            % (hypoglycemia,)
        )
    drift = validate_drift(hypoglycemia.get("drift"))
    recovery_rate = hypoglycemia.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "hypoglycemia: recovery_rate must be a positive "
            "finite number, got %r" % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_hyperkalemia(hyperkalemia):
    """A hyperkalemia config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once their serum potassium
    climbs high enough to disturb cardiac conduction: the
    heart rate falls as conduction slows, the systolic
    pressure falls with the slowing heart, and the
    respiratory rate, saturation, and temperature dip as
    the patient weakens. ``recovery_rate`` is how fast
    each vital's drift shrinks back toward zero per second
    once potassium is shifted or removed — insulin and
    dextrose, calcium, or dialysis done, the patient
    stabilising — (default the largest absolute drift
    rate) — a positive finite number. A config with no
    drift does nothing at all, so it is rejected. Which
    patient is affected is not part of the config: any
    patient can become hyperkalemic, so the event targets
    beds directly, with no device flag to gate on —
    unlike a ventilator or dialysis failure, there is no
    machine to be on.
    """
    if not isinstance(hyperkalemia, dict):
        raise ValueError(
            "hyperkalemia needs a hyperkalemia config, got %r"
            % (hyperkalemia,)
        )
    drift = validate_drift(hyperkalemia.get("drift"))
    recovery_rate = hyperkalemia.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "hyperkalemia: recovery_rate must be a positive "
            "finite number, got %r" % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }



def validate_status_epilepticus(status_epilepticus):
    """A status-epilepticus config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once a seizure will not
    stop: the heart rate, respiratory rate, systolic
    pressure, and temperature climb with the sustained
    muscle activity and sympathetic surge, while the
    saturation falls as breathing is impaired.
    ``recovery_rate`` is how fast each vital's drift
    shrinks back toward zero per second once the seizure
    is stopped — benzodiazepine or levetiracetam given,
    the patient stabilising — (default the largest
    absolute drift rate) — a positive finite number. A
    config with no drift does nothing at all, so it is
    rejected. Which patient is affected is not part of
    the config: any patient can seize, so the event
    targets beds directly, with no device flag to gate
    on — unlike a ventilator or dialysis failure, there
    is no machine to be on.
    """
    if not isinstance(status_epilepticus, dict):
        raise ValueError(
            "status_epilepticus needs a status_epilepticus "
            "config, got %r" % (status_epilepticus,)
        )
    drift = validate_drift(status_epilepticus.get("drift"))
    recovery_rate = status_epilepticus.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "status_epilepticus: recovery_rate must be a "
            "positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }



def validate_diabetic_ketoacidosis(diabetic_ketoacidosis):
    """A diabetic-ketoacidosis config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once insulin deficiency
    drives ketone production and metabolic acidosis: the
    respiratory rate climbs fastest as deep, rapid
    Kussmaul breathing blows off carbon dioxide, the
    heart rate climbs and the systolic pressure falls
    with osmotic-diuresis dehydration, and the saturation
    and temperature slip slightly. ``recovery_rate`` is
    how fast each vital's drift shrinks back toward zero
    per second once fluids and insulin close the anion
    gap — (default the largest absolute drift rate) — a
    positive finite number. A config with no drift does
    nothing at all, so it is rejected. Which patient is
    affected is not part of the config: any patient can
    develop ketoacidosis, so the event targets beds
    directly, with no device flag to gate on — unlike a
    ventilator or dialysis failure, there is no machine
    to be on.
    """
    if not isinstance(diabetic_ketoacidosis, dict):
        raise ValueError(
            "diabetic_ketoacidosis needs a "
            "diabetic_ketoacidosis config, got %r"
            % (diabetic_ketoacidosis,)
        )
    drift = validate_drift(diabetic_ketoacidosis.get("drift"))
    recovery_rate = diabetic_ketoacidosis.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "diabetic_ketoacidosis: recovery_rate must be a "
            "positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_thyroid_storm(thyroid_storm):
    """A thyroid-storm config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once excess thyroid hormone
    drives a hypermetabolic crisis: the heart rate climbs
    fastest as sinus tachycardia takes hold, the
    temperature climbs with the fever, the systolic
    pressure and respiratory rate climb, and the
    saturation slips slightly. ``recovery_rate`` is how
    fast each vital's drift shrinks back toward zero per
    second once beta blockade and antithyroid treatment
    bring the storm under control — (default the largest
    absolute drift rate) — a positive finite number. A
    config with no drift does nothing at all, so it is
    rejected. Which patient is affected is not part of
    the config: any patient can go into thyroid storm,
    so the event targets beds directly, with no device
    flag to gate on — unlike a ventilator or dialysis
    failure, there is no machine to be on.
    """
    if not isinstance(thyroid_storm, dict):
        raise ValueError(
            "thyroid_storm needs a "
            "thyroid_storm config, got %r"
            % (thyroid_storm,)
        )
    drift = validate_drift(thyroid_storm.get("drift"))
    recovery_rate = thyroid_storm.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "thyroid_storm: recovery_rate must be a "
            "positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_malignant_hyperthermia(malignant_hyperthermia):
    """A malignant-hyperthermia config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once a triggering
    anaesthetic sets off a hypermetabolic crisis: the
    temperature climbs fastest of any kind, the heart
    rate, respiratory rate, and systolic pressure
    climb, and the saturation slips. ``recovery_rate``
    is how fast each vital's drift shrinks back toward
    zero per second once dantrolene and cooling treat
    the crisis — (default the largest
    absolute drift rate) — a positive finite number. A
    config with no drift does nothing at all, so it is
    rejected. Which patient is affected is not part of
    the config: any patient can go into malignant hyperthermia,
    so the event targets beds directly, with no device
    flag to gate on — unlike a ventilator or dialysis
    failure, there is no machine to be on.
    """
    if not isinstance(malignant_hyperthermia, dict):
        raise ValueError(
            "malignant_hyperthermia needs a "
            "malignant_hyperthermia config, got %r"
            % (malignant_hyperthermia,)
        )
    drift = validate_drift(malignant_hyperthermia.get("drift"))
    recovery_rate = malignant_hyperthermia.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "malignant_hyperthermia: recovery_rate must be a "
            "positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_tension_pneumothorax(tension_pneumothorax):
    """A tension-pneumothorax config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once a pleural
    air leak collapses the lung and obstructs venous
    return: the respiratory rate climbs fastest of
    any kind, the heart rate climbs, and the
    saturation, systolic pressure, and temperature
    fall. ``recovery_rate`` is how fast each vital's
    drift shrinks back toward zero per second once
    needle decompression and chest drainage relieve
    the tension — (default the largest
    absolute drift rate) — a positive finite number. A
    config with no drift does nothing at all, so it is
    rejected. Which patient is affected is not part of
    the config: any patient can develop a tension pneumothorax,
    so the event targets beds directly, with no device
    flag to gate on — unlike a ventilator or dialysis
    failure, there is no machine to be on.
    """
    if not isinstance(tension_pneumothorax, dict):
        raise ValueError(
            "tension_pneumothorax needs a "
            "tension_pneumothorax config, got %r"
            % (tension_pneumothorax,)
        )
    drift = validate_drift(tension_pneumothorax.get("drift"))
    recovery_rate = tension_pneumothorax.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "tension_pneumothorax: recovery_rate must be a "
            "positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }



def validate_adrenal_crisis(adrenal_crisis):
    """An adrenal-crisis config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once cortisol deficiency
    leaves vascular tone and volume unsupported: the
    systolic pressure falls fastest of any kind as
    refractory hypotension takes hold, the heart rate
    and respiratory rate climb to compensate, the
    temperature climbs with fever, and the saturation
    slips slightly. ``recovery_rate`` is how fast each
    vital's drift shrinks back toward zero per second
    once stress-dose hydrocortisone and fluids treat
    the crisis — (default the largest
    absolute drift rate) — a positive finite number. A
    config with no drift does nothing at all, so it is
    rejected. Which patient is affected is not part of
    the config: any patient can go into adrenal crisis,
    so the event targets beds directly, with no device
    flag to gate on — unlike a ventilator or dialysis
    failure, there is no machine to be on.
    """
    if not isinstance(adrenal_crisis, dict):
        raise ValueError(
            "adrenal_crisis needs an "
            "adrenal_crisis config, got %r"
            % (adrenal_crisis,)
        )
    drift = validate_drift(adrenal_crisis.get("drift"))
    recovery_rate = adrenal_crisis.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "adrenal_crisis: recovery_rate must be a "
            "positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }



def validate_cardiogenic_shock(cardiogenic_shock):
    """A cardiogenic-shock config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once a failing heart can
    no longer maintain cardiac output: the systolic
    pressure falls as output drops, the heart rate and
    respiratory rate climb to compensate (the lungs
    congesting as the left ventricle fails), the
    saturation falls with the pulmonary oedema, and
    the temperature falls as the peripheries shut down
    cool and clammy. ``recovery_rate`` is how fast each
    vital's drift shrinks back toward zero per second
    once inotrope support and reperfusion stabilise
    the pump — (default the largest
    absolute drift rate) — a positive finite number. A
    config with no drift does nothing at all, so it is
    rejected. Which patient is affected is not part of
    the config: any patient can go into cardiogenic
    shock, so the event targets beds directly, with no
    device flag to gate on — unlike a ventilator or
    dialysis failure, there is no machine to be on.
    """
    if not isinstance(cardiogenic_shock, dict):
        raise ValueError(
            "cardiogenic_shock needs a "
            "cardiogenic_shock config, got %r"
            % (cardiogenic_shock,)
        )
    drift = validate_drift(cardiogenic_shock.get("drift"))
    recovery_rate = cardiogenic_shock.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "cardiogenic_shock: recovery_rate must be a "
            "positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }



def validate_pericardial_tamponade(pericardial_tamponade):
    """A pericardial-tamponade config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once fluid in the
    pericardial sac compresses the heart and stops it
    filling: the systolic pressure falls as stroke
    volume drops, the heart rate and respiratory rate
    climb to compensate, the saturation falls as output
    fails, and the temperature falls as the peripheries
    shut down. ``recovery_rate`` is how fast each
    vital's drift shrinks back toward zero per second
    once pericardiocentesis drains the sac and the
    heart can fill again — (default the largest
    absolute drift rate) — a positive finite number. A
    config with no drift does nothing at all, so it is
    rejected. Which patient is affected is not part of
    the config: any patient can develop pericardial
    tamponade, so the event targets beds directly, with
    no device flag to gate on — unlike a ventilator or
    dialysis failure, there is no machine to be on.
    """
    if not isinstance(pericardial_tamponade, dict):
        raise ValueError(
            "pericardial_tamponade needs a "
            "pericardial_tamponade config, got %r"
            % (pericardial_tamponade,)
        )
    drift = validate_drift(pericardial_tamponade.get("drift"))
    recovery_rate = pericardial_tamponade.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "pericardial_tamponade: recovery_rate must be a "
            "positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_asthma_exacerbation(asthma_exacerbation):
    """An asthma-exacerbation config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once narrowed, inflamed
    airways obstruct airflow in a severe asthma
    exacerbation: the respiratory rate climbs fastest of
    any kind as the patient works to move air, the
    saturation falls as ventilation fails to match
    perfusion, the heart rate and systolic pressure climb
    with the sympathetic surge and the work of breathing,
    and the temperature edges up. ``recovery_rate`` is how
    fast each vital's drift shrinks back toward zero per
    second once bronchodilators and steroids open the
    airways again — (default the largest absolute drift
    rate) — a positive finite number. A config with no
    drift does nothing at all, so it is rejected. Which
    patient is affected is not part of the config: any
    patient can develop an asthma exacerbation, so the
    event targets beds directly, with no device flag to
    gate on — unlike a ventilator or dialysis failure,
    there is no machine to be on.
    """
    if not isinstance(asthma_exacerbation, dict):
        raise ValueError(
            "asthma_exacerbation needs a "
            "asthma_exacerbation config, got %r"
            % (asthma_exacerbation,)
        )
    drift = validate_drift(asthma_exacerbation.get("drift"))
    recovery_rate = asthma_exacerbation.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "asthma_exacerbation: recovery_rate must be a "
            "positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_serotonin_syndrome(serotonin_syndrome):
    """A serotonin-syndrome config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once excess serotonergic
    activity drives hyperthermia in severe
    serotonin syndrome: the respiratory rate
    climbs as the patient struggles to shed heat,
    the saturation falls as rigidity and
    hyperthermia raise demand, the heart rate and
    systolic pressure climb
    with the autonomic instability and muscle rigidity,
    and the temperature climbs. ``recovery_rate`` is how
    fast each vital's drift shrinks back toward zero per
    second once benzodiazepines and cooling settle
    it again — (default the largest absolute drift
    rate) — a positive finite number. A config with no
    drift does nothing at all, so it is rejected. Which
    patient is affected is not part of the config: any
    patient can develop a serotonin syndrome, so the
    event targets beds directly, with no device flag to
    gate on — unlike a ventilator or dialysis failure,
    there is no machine to be on.
    """
    if not isinstance(serotonin_syndrome, dict):
        raise ValueError(
            "serotonin_syndrome needs a "
            "serotonin_syndrome config, got %r"
            % (serotonin_syndrome,)
        )
    drift = validate_drift(serotonin_syndrome.get("drift"))
    recovery_rate = serotonin_syndrome.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "serotonin_syndrome: recovery_rate must be a "
            "positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_myocardial_infarction(myocardial_infarction):
    """A myocardial-infarction config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once a blocked coronary
    artery starves the heart muscle in a
    myocardial infarction: the respiratory rate
    climbs as pain and congestion build,
    the saturation falls as the failing
    pump congests the lungs, the heart rate climbs
    to compensate while the systolic pressure falls
    with systolic pressure falls with the lost pump function,
    and the temperature climbs. ``recovery_rate`` is how
    fast each vital's drift shrinks back toward zero per
    second once reperfusion therapy settles
    it again — (default the largest absolute drift
    rate) — a positive finite number. A config with no
    drift does nothing at all, so it is rejected. Which
    patient is affected is not part of the config: any
    patient can develop a myocardial infarction, so the
    event targets beds directly, with no device flag to
    gate on — unlike a ventilator or dialysis failure,
    there is no machine to be on.
    """
    if not isinstance(myocardial_infarction, dict):
        raise ValueError(
            "myocardial_infarction needs a "
            "myocardial_infarction config, got %r"
            % (myocardial_infarction,)
        )
    drift = validate_drift(myocardial_infarction.get("drift"))
    recovery_rate = myocardial_infarction.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "myocardial_infarction: recovery_rate must be a "
            "positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_aortic_dissection(aortic_dissection):
    """An aortic-dissection config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once an intimal tear lets
    blood split the aortic wall and the false lumen
    expands in an aortic dissection: the respiratory rate
    climbs with the tearing pain, the saturation falls
    as malperfusion and pleural fluid build, the heart
    rate climbs to compensate while the systolic pressure
    falls as the false lumen steals flow and blood is
    lost into the wall — hypotension here is the grave
    sign, not the usual hypertensive surge — and the
    temperature climbs. ``recovery_rate`` is how fast
    each vital's drift shrinks back toward zero per
    second once impulse control and surgical or
    endovascular repair settle it again — (default the
    largest absolute drift rate) — a positive finite
    number. A config with no drift does nothing at all,
    so it is rejected. Which patient is affected is not
    part of the config: any patient can develop an
    aortic dissection, so the event targets beds
    directly, with no device flag to gate on — unlike a
    ventilator or dialysis failure, there is no machine
    to be on.
    """
    if not isinstance(aortic_dissection, dict):
        raise ValueError(
            "aortic_dissection needs a "
            "aortic_dissection config, got %r"
            % (aortic_dissection,)
        )
    drift = validate_drift(aortic_dissection.get("drift"))
    recovery_rate = aortic_dissection.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "aortic_dissection: recovery_rate must be a "
            "positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_carbon_monoxide_poisoning(carbon_monoxide_poisoning):
    """A carbon-monoxide-poisoning config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once carbon monoxide binds
    haemoglobin far more avidly than oxygen and starves
    the tissues while the pulse oximeter, unable to tell
    carboxyhaemoglobin from oxyhaemoglobin, keeps reading
    a reassuring saturation: the heart and respiratory
    rates climb to compensate for the tissue hypoxia, the
    systolic and diastolic pressures fall as myocardial
    depression and vasodilation set in, and the
    temperature climbs slightly. Notably the shipped
    scenario gives ``spo2`` no drift at all — that falsely
    normal saturation, and the NEWS2 oxygen component
    scoring zero on a genuinely poisoned patient, is the
    point of the dimension. ``recovery_rate`` is how fast
    each vital's drift shrinks back toward zero per
    second once the patient is removed from the source
    and high-flow oxygen displaces the carbon monoxide
    (default the largest absolute drift rate) — a
    positive finite number. A config with no drift does
    nothing at all, so it is rejected. Which patient is
    affected is not part of the config: any patient can
    be poisoned, so the event targets beds directly, with
    no device flag to gate on.
    """
    if not isinstance(carbon_monoxide_poisoning, dict):
        raise ValueError(
            "carbon_monoxide_poisoning needs a "
            "carbon_monoxide_poisoning config, got %r"
            % (carbon_monoxide_poisoning,)
        )
    drift = validate_drift(
        carbon_monoxide_poisoning.get("drift")
    )
    recovery_rate = carbon_monoxide_poisoning.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "carbon_monoxide_poisoning: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }



def validate_bacterial_meningitis(bacterial_meningitis):
    """A bacterial-meningitis config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once bacteria inflame the
    meninges and the infection spills toward sepsis: the
    temperature climbs as the fever mounts, the heart and
    respiratory rates climb to compensate, the saturation
    falls as ventilation worsens, and the systolic and
    diastolic pressures fall as vasodilation and capillary
    leak set in. ``recovery_rate`` is how fast each
    vital's drift shrinks back toward zero per second
    once antibiotics and supportive care settle the
    infection (default the largest absolute drift rate)
    — a positive finite number. A config with no drift
    does nothing at all, so it is rejected. Which patient
    is affected is not part of the config: any patient
    can develop meningitis, so the event targets beds
    directly, with no device flag to gate on.
    """
    if not isinstance(bacterial_meningitis, dict):
        raise ValueError(
            "bacterial_meningitis needs a "
            "bacterial_meningitis config, got %r"
            % (bacterial_meningitis,)
        )
    drift = validate_drift(
        bacterial_meningitis.get("drift")
    )
    recovery_rate = bacterial_meningitis.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "bacterial_meningitis: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }

def validate_acute_pancreatitis(acute_pancreatitis):
    """A acute-pancreatitis config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once pancreatic enzymes inflame the
    pancreas and the systemic inflammation builds: the
    temperature climbs as the inflammation mounts, the heart and
    respiratory rates climb to compensate, the saturation
    falls as ventilation worsens, and the systolic and
    diastolic pressures fall as vasodilation and capillary
    leak set in. ``recovery_rate`` is how fast each
    vital's drift shrinks back toward zero per second
    once fluids, analgesia and supportive care settle the
    inflammation (default the largest absolute drift rate)
    — a positive finite number. A config with no drift
    does nothing at all, so it is rejected. Which patient
    is affected is not part of the config: any patient
    can develop pancreatitis, so the event targets beds
    directly, with no device flag to gate on.
    """
    if not isinstance(acute_pancreatitis, dict):
        raise ValueError(
            "acute_pancreatitis needs a "
            "acute_pancreatitis config, got %r"
            % (acute_pancreatitis,)
        )
    drift = validate_drift(
        acute_pancreatitis.get("drift")
    )
    recovery_rate = acute_pancreatitis.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "acute_pancreatitis: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_acute_cholecystitis(acute_cholecystitis):
    """A acute-cholecystitis config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once an obstructed cystic duct inflames
    the gallbladder and the systemic inflammation builds: the
    temperature climbs as the inflammation mounts, the heart and
    respiratory rates climb to compensate, the saturation
    falls as ventilation worsens, and the systolic and
    diastolic pressures fall as vasodilation and capillary
    leak set in. ``recovery_rate`` is how fast each
    vital's drift shrinks back toward zero per second
    once antibiotics, fluids and supportive care settle the
    inflammation (default the largest absolute drift rate)
    — a positive finite number. A config with no drift
    does nothing at all, so it is rejected. Which patient
    is affected is not part of the config: any patient
    can develop cholecystitis, so the event targets beds
    directly, with no device flag to gate on.
    """
    if not isinstance(acute_cholecystitis, dict):
        raise ValueError(
            "acute_cholecystitis needs a "
            "acute_cholecystitis config, got %r"
            % (acute_cholecystitis,)
        )
    drift = validate_drift(
        acute_cholecystitis.get("drift")
    )
    recovery_rate = acute_cholecystitis.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "acute_cholecystitis: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }

def validate_acute_appendicitis(acute_appendicitis):
    """An acute-appendicitis config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once a blocked appendiceal lumen inflames
    the appendix and the systemic inflammation builds: the
    temperature climbs as the inflammation mounts, the heart and
    respiratory rates climb to compensate, the saturation
    falls as ventilation worsens, and the systolic and
    diastolic pressures fall as vasodilation and capillary
    leak set in. ``recovery_rate`` is how fast each
    vital's drift shrinks back toward zero per second
    once antibiotics, fluids and surgical care settle the
    inflammation (default the largest absolute drift rate)
    — a positive finite number. A config with no drift
    does nothing at all, so it is rejected. Which patient
    is affected is not part of the config: any patient
    can develop appendicitis, so the event targets beds
    directly, with no device flag to gate on.
    """
    if not isinstance(acute_appendicitis, dict):
        raise ValueError(
            "acute_appendicitis needs a "
            "acute_appendicitis config, got %r"
            % (acute_appendicitis,)
        )
    drift = validate_drift(
        acute_appendicitis.get("drift")
    )
    recovery_rate = acute_appendicitis.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "acute_appendicitis: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }

def validate_acute_diverticulitis(acute_diverticulitis):
    """An acute-diverticulitis config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once infected colonic
    diverticula inflame the bowel wall and the systemic
    inflammation builds: the temperature climbs as the
    inflammation mounts, the heart and respiratory rates
    climb to compensate, the saturation falls as
    ventilation worsens, and the systolic and diastolic
    pressures fall as vasodilation and capillary leak
    set in. ``recovery_rate`` is how fast each vital's
    drift shrinks back toward zero per second once
    antibiotics, fluids and bowel rest settle the
    inflammation (default the largest absolute drift
    rate) — a positive finite number. A config with no
    drift does nothing at all, so it is rejected. Which
    patient is affected is not part of the config: any
    patient can develop diverticulitis, so the event
    targets beds directly, with no device flag to gate
    on.
    """
    if not isinstance(acute_diverticulitis, dict):
        raise ValueError(
            "acute_diverticulitis needs a "
            "acute_diverticulitis config, got %r"
            % (acute_diverticulitis,)
        )
    drift = validate_drift(
        acute_diverticulitis.get("drift")
    )
    recovery_rate = acute_diverticulitis.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "acute_diverticulitis: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }

def validate_pyelonephritis(pyelonephritis):
    """A pyelonephritis config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once bacteria ascend the
    urinary tract and infect the kidney and renal pelvis:
    the temperature climbs fastest of the abdominal
    infections as the fever mounts, the heart and
    respiratory rates climb to compensate, the saturation
    falls as ventilation worsens, and the systolic and
    diastolic pressures fall as vasodilation and capillary
    leak set in. ``recovery_rate`` is how fast each vital's
    drift shrinks back toward zero per second once
    antibiotics and fluids settle the infection (default
    the largest absolute drift rate) — a positive finite
    number. A config with no drift does nothing at all, so
    it is rejected. Which patient is affected is not part
    of the config: any patient can develop
    pyelonephritis, so the event targets beds directly,
    with no device flag to gate on.
    """
    if not isinstance(pyelonephritis, dict):
        raise ValueError(
            "pyelonephritis needs a "
            "pyelonephritis config, got %r"
            % (pyelonephritis,)
        )
    drift = validate_drift(
        pyelonephritis.get("drift")
    )
    recovery_rate = pyelonephritis.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "pyelonephritis: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }

def validate_acute_pneumonia(acute_pneumonia):
    """An acute-pneumonia config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once infection consolidates
    lung tissue and impairs gas exchange: the respiratory
    rate climbs and the saturation falls fastest of the
    infections as alveoli fill, the temperature and heart
    rate climb as the fever mounts, and the systolic and
    diastolic pressures fall as vasodilation sets in.
    ``recovery_rate`` is how fast each vital's drift
    shrinks back toward zero per second once antibiotics
    and oxygen settle the infection (default the largest
    absolute drift rate) — a positive finite number. A
    config with no drift does nothing at all, so it is
    rejected. Which patient is affected is not part of
    the config: any patient can develop acute pneumonia,
    so the event targets beds directly, with no device
    flag to gate on.
    """
    if not isinstance(acute_pneumonia, dict):
        raise ValueError(
            "acute_pneumonia needs an "
            "acute_pneumonia config, got %r"
            % (acute_pneumonia,)
        )
    drift = validate_drift(
        acute_pneumonia.get("drift")
    )
    recovery_rate = acute_pneumonia.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "acute_pneumonia: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }

def validate_copd_exacerbation(copd_exacerbation):
    """A COPD-exacerbation config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once inflamed, narrowed
    airways and air trapping worsen ventilation: the
    respiratory rate climbs and the saturation falls
    fastest as gas exchange fails, the heart rate and
    the systolic and diastolic pressures climb with the
    work of breathing and sympathetic drive, and the
    temperature climbs slightly when an infective
    trigger drives the flare. ``recovery_rate`` is how
    fast each vital's drift shrinks back toward zero
    per second once bronchodilators, steroids, and
    controlled oxygen settle the exacerbation (default
    the largest absolute drift rate) — a positive
    finite number. A config with no drift does nothing
    at all, so it is rejected. Which patient is
    affected is not part of the config: any patient can
    have a COPD exacerbation, so the event targets
    beds directly, with no device flag to gate on.
    """
    if not isinstance(copd_exacerbation, dict):
        raise ValueError(
            "copd_exacerbation needs a "
            "copd_exacerbation config, got %r"
            % (copd_exacerbation,)
        )
    drift = validate_drift(
        copd_exacerbation.get("drift")
    )
    recovery_rate = copd_exacerbation.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "copd_exacerbation: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }

def validate_acute_heart_failure(acute_heart_failure):
    """An acute-heart-failure config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once a failing left ventricle floods the lungs with pulmonary oedema: the
    respiratory rate climbs and the saturation falls
    fastest as gas exchange fails, the heart rate and
    the systolic and diastolic pressures climb with the
    work of breathing and sympathetic drive, and the
    temperature climbs slightly with sympathetic stress. ``recovery_rate`` is how
    fast each vital's drift shrinks back toward zero
    per second once diuretics, vasodilators, and oxygen settle the failure (default
    the largest absolute drift rate) — a positive
    finite number. A config with no drift does nothing
    at all, so it is rejected. Which patient is
    affected is not part of the config: any patient can
    be in acute heart failure, so the event targets
    beds directly, with no device flag to gate on.
    """
    if not isinstance(acute_heart_failure, dict):
        raise ValueError(
            "acute_heart_failure needs a "
            "acute_heart_failure config, got %r"
            % (acute_heart_failure,)
        )
    drift = validate_drift(
        acute_heart_failure.get("drift")
    )
    recovery_rate = acute_heart_failure.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "acute_heart_failure: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_alcohol_withdrawal(alcohol_withdrawal):
    """An alcohol-withdrawal config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once abrupt abstinence
    unleashes a sympathetic surge: the heart rate
    climbs fastest, the systolic and diastolic
    pressures climb with vasoconstriction, the
    respiratory rate and temperature climb with
    autonomic hyperactivity, and the saturation
    slips slightly. ``recovery_rate`` is how
    fast each vital's drift shrinks back toward zero
    per second once benzodiazepines and supportive care settle the withdrawal (default
    the largest absolute drift rate) — a positive
    finite number. A config with no drift does nothing
    at all, so it is rejected. Which patient is
    affected is not part of the config: any patient can
    be in alcohol withdrawal, so the event targets
    beds directly, with no device flag to gate on.
    """
    if not isinstance(alcohol_withdrawal, dict):
        raise ValueError(
            "alcohol_withdrawal needs a "
            "alcohol_withdrawal config, got %r"
            % (alcohol_withdrawal,)
        )
    drift = validate_drift(
        alcohol_withdrawal.get("drift")
    )
    recovery_rate = alcohol_withdrawal.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "alcohol_withdrawal: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_bowel_obstruction(bowel_obstruction):
    """A bowel-obstruction config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once a blocked bowel
    traps fluid and gas and vomiting and third-space
    losses drain the circulation: the heart rate
    climbs to compensate, the systolic and diastolic
    pressures fall with the lost volume, the
    respiratory rate climbs as distension splints
    the diaphragm, the temperature climbs, and the
    saturation slips. ``recovery_rate`` is how
    fast each vital's drift shrinks back toward zero
    per second once nasogastric decompression, IV
    fluids, and surgery settle the obstruction (default
    the largest absolute drift rate) — a positive
    finite number. A config with no drift does nothing
    at all, so it is rejected. Which patient is
    affected is not part of the config: any patient can
    have a bowel obstruction, so the event targets
    beds directly, with no device flag to gate on.
    """
    if not isinstance(bowel_obstruction, dict):
        raise ValueError(
            "bowel_obstruction needs a "
            "bowel_obstruction config, got %r"
            % (bowel_obstruction,)
        )
    drift = validate_drift(
        bowel_obstruction.get("drift")
    )
    recovery_rate = bowel_obstruction.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "bowel_obstruction: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_acute_kidney_injury(acute_kidney_injury):
    """An acute-kidney-injury config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once failing kidneys
    stop clearing fluid, acid, and potassium: the
    respiratory rate climbs as acidosis and fluid
    overload drive breathing, the systolic and
    diastolic pressures climb with the retained
    fluid, the heart rate climbs, the temperature
    climbs slightly, and the saturation slips as
    fluid backs up into the lungs. ``recovery_rate``
    is how fast each vital's drift shrinks back
    toward zero per second once fluids, stopping
    nephrotoxic drugs, and treating the cause settle
    the injury (default the largest absolute drift
    rate) — a positive finite number. A config with
    no drift does nothing at all, so it is rejected.
    Which patient is affected is not part of the
    config: any patient can develop acute kidney
    injury, so the event targets beds directly, with
    no device flag to gate on.
    """
    if not isinstance(acute_kidney_injury, dict):
        raise ValueError(
            "acute_kidney_injury needs a "
            "acute_kidney_injury config, got %r"
            % (acute_kidney_injury,)
        )
    drift = validate_drift(
        acute_kidney_injury.get("drift")
    )
    recovery_rate = acute_kidney_injury.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "acute_kidney_injury: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_acute_liver_failure(acute_liver_failure):
    """A acute_liver_failure config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once broken-down
    liver stops clearing toxins, ammonia, and lactate:
    the respiratory rate climbs as acidosis drives
    breathing, the systolic and diastolic
    pressures fall as vasodilation from liver
    failure drops vascular tone, the heart rate climbs, the
    temperature climbs, and the saturation slips. ``recovery_rate``
    is how fast each vital's drift shrinks back
    toward zero per second once liver support,
    correcting electrolytes, and treating the cause
    settle it (default the largest absolute drift
    rate) — a positive finite number. A config with
    no drift does nothing at all, so it is rejected.
    Which patient is affected is not part of the
    config: any patient can develop
    acute_liver_failure, so the event targets beds
    directly, with no device flag to gate on.
    """
    if not isinstance(acute_liver_failure, dict):
        raise ValueError(
            "acute_liver_failure needs a "
            "acute_liver_failure config, got %r"
            % (acute_liver_failure,)
        )
    drift = validate_drift(
        acute_liver_failure.get("drift")
    )
    recovery_rate = acute_liver_failure.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "acute_liver_failure: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }

def validate_necrotizing_fasciitis(necrotizing_fasciitis):
    """A necrotizing_fasciitis config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once infection destroys fascia and
    soft tissue and releases toxins:
    the respiratory rate climbs as acidosis drives
    breathing, the systolic and diastolic
    pressures fall as vasodilation from sepsis
    drops vascular tone, the heart rate climbs, the
    temperature climbs, and the saturation slips. ``recovery_rate``
    is how fast each vital's drift shrinks back
    toward zero per second once urgent surgical debridement,
    broad-spectrum antibiotics, and fluids
    settle it (default the largest absolute drift
    rate) — a positive finite number. A config with
    no drift does nothing at all, so it is rejected.
    Which patient is affected is not part of the
    config: any patient can develop
    necrotizing_fasciitis, so the event targets beds
    directly, with no device flag to gate on.
    """
    if not isinstance(necrotizing_fasciitis, dict):
        raise ValueError(
            "necrotizing_fasciitis needs a "
            "necrotizing_fasciitis config, got %r"
            % (necrotizing_fasciitis,)
        )
    drift = validate_drift(
        necrotizing_fasciitis.get("drift")
    )
    recovery_rate = necrotizing_fasciitis.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "necrotizing_fasciitis: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }

def validate_toxic_shock_syndrome(toxic_shock_syndrome):
    """A toxic_shock_syndrome config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once toxins flood the patient's
    circulation and dilate vessels:
    the respiratory rate climbs as acidosis drives
    breathing, the systolic and diastolic
    pressures fall as vasodilation from sepsis
    drops vascular tone, the heart rate climbs, the
    temperature climbs, and the saturation slips. ``recovery_rate``
    is how fast each vital's drift shrinks back
    toward zero per second once source control and clindamycin,
    antibiotics, fluids, and vasopressors
    settle it (default the largest absolute drift
    rate) — a positive finite number. A config with
    no drift does nothing at all, so it is rejected.
    Which patient is affected is not part of the
    config: any patient can develop
    toxic_shock_syndrome, so the event targets beds
    directly, with no device flag to gate on.
    """
    if not isinstance(toxic_shock_syndrome, dict):
        raise ValueError(
            "toxic_shock_syndrome needs a "
            "toxic_shock_syndrome config, got %r"
            % (toxic_shock_syndrome,)
        )
    drift = validate_drift(
        toxic_shock_syndrome.get("drift")
    )
    recovery_rate = toxic_shock_syndrome.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "toxic_shock_syndrome: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }

def validate_myxedema_coma(myxedema_coma):
    """A myxedema_coma config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once severe
    hypothyroidism slows metabolism and blunts
    ventilatory drive: the respiratory rate
    falls as hypoventilation sets in, the
    systolic and diastolic pressures fall, the
    heart rate falls toward bradycardia, the
    temperature falls toward hypothermia, and
    the saturation slips. ``recovery_rate``
    is how fast each vital's drift shrinks back
    toward zero per second once levothyroxine,
    hydrocortisone, passive rewarming, and
    ventilatory support settle it (default the
    largest absolute drift rate) — a positive
    finite number. A config with no drift does
    nothing at all, so it is rejected. Which
    patient is affected is not part of the
    config: any patient can develop
    myxedema_coma, so the event targets beds
    directly, with no device flag to gate on.
    """
    if not isinstance(myxedema_coma, dict):
        raise ValueError(
            "myxedema_coma needs a "
            "myxedema_coma config, got %r"
            % (myxedema_coma,)
        )
    drift = validate_drift(
        myxedema_coma.get("drift")
    )
    recovery_rate = myxedema_coma.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "myxedema_coma: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_acute_respiratory_distress_syndrome(acute_respiratory_distress_syndrome):
    """A acute_respiratory_distress_syndrome config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once inflamed,
    fluid-filled alveoli impair gas exchange:
    the respiratory rate climbs as the patient
    works harder to breathe, the saturation
    falls despite that effort, the heart rate
    and temperature climb, and the systolic
    and diastolic pressures fall. ``recovery_rate``
    is how fast each vital's drift shrinks back
    toward zero per second once lung-protective
    ventilation, PEEP, prone positioning, and
    treating the underlying cause settle it
    (default the largest absolute drift rate)
    — a positive finite number. A config with
    no drift does nothing at all, so it is
    rejected. Which patient is affected is not
    part of the config: any patient can develop
    acute_respiratory_distress_syndrome, so the event
    targets beds directly, with no device flag
    to gate on.
    """
    if not isinstance(acute_respiratory_distress_syndrome, dict):
        raise ValueError(
            "acute_respiratory_distress_syndrome needs a "
            "acute_respiratory_distress_syndrome config, got %r"
            % (acute_respiratory_distress_syndrome,)
        )
    drift = validate_drift(
        acute_respiratory_distress_syndrome.get("drift")
    )
    recovery_rate = acute_respiratory_distress_syndrome.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "acute_respiratory_distress_syndrome: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_hypertensive_emergency(hypertensive_emergency):
    """A hypertensive_emergency config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once blood
    pressure surges past autoregulation:
    the systolic and diastolic pressures
    climb sharply, the heart and respiratory
    rates and temperature climb with the
    strain, and the saturation falls as
    pulmonary edema threatens. ``recovery_rate``
    is how fast each vital's drift shrinks back
    toward zero per second once a controlled
    antihypertensive infusion, arterial-line
    monitoring, and treating the cause settle it
    (default the largest absolute drift rate)
    — a positive finite number. A config with
    no drift does nothing at all, so it is
    rejected. Which patient is affected is not
    part of the config: any patient can develop
    hypertensive_emergency, so the event
    targets beds directly, with no device flag
    to gate on.
    """
    if not isinstance(hypertensive_emergency, dict):
        raise ValueError(
            "hypertensive_emergency needs a "
            "hypertensive_emergency config, got %r"
            % (hypertensive_emergency,)
        )
    drift = validate_drift(
        hypertensive_emergency.get("drift")
    )
    recovery_rate = hypertensive_emergency.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "hypertensive_emergency: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_neuroleptic_malignant_syndrome(neuroleptic_malignant_syndrome):
    """A neuroleptic_malignant_syndrome config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once dopamine
    blockade sets off lead-pipe rigidity and
    autonomic instability: the temperature
    climbs sharply as rigid muscle generates
    heat, the heart and respiratory rates and
    the systolic and diastolic pressures climb
    with the autonomic storm, and the
    saturation falls as chest-wall rigidity
    splints breathing. ``recovery_rate`` is
    how fast each vital's drift shrinks back
    toward zero per second once stopping the
    dopamine antagonist, benzodiazepines,
    active cooling, and supportive care
    settle it (default the largest absolute
    drift rate) — a positive finite number.
    A config with no drift does nothing at
    all, so it is rejected. Which patient is
    affected is not part of the config: any
    patient can develop
    neuroleptic_malignant_syndrome, so the
    event targets beds directly, with no
    device flag to gate on.
    """
    if not isinstance(neuroleptic_malignant_syndrome, dict):
        raise ValueError(
            "neuroleptic_malignant_syndrome needs a "
            "neuroleptic_malignant_syndrome config, got %r"
            % (neuroleptic_malignant_syndrome,)
        )
    drift = validate_drift(
        neuroleptic_malignant_syndrome.get("drift")
    )
    recovery_rate = neuroleptic_malignant_syndrome.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "neuroleptic_malignant_syndrome: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }

def validate_acute_mesenteric_ischemia(acute_mesenteric_ischemia):
    """A acute_mesenteric_ischemia config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once a mesenteric
    arterial occlusion starves the bowel of
    blood: the heart and respiratory rates
    climb with severe ischaemic pain and
    metabolic acidosis, the temperature
    climbs as the gut wall becomes
    ischaemic, and the systolic and
    diastolic pressures and the saturation
    fall as fluid shifts into the injured
    bowel and shock develops.
    ``recovery_rate`` is how fast each
    vital's drift shrinks back toward zero
    per second once anticoagulation, IV fluids,
    broad-spectrum antibiotics, and urgent
    revascularisation
    restore perfusion (default the largest
    absolute drift rate) — a positive
    finite number. A config with no drift
    does nothing at all, so it is
    rejected. Which patient is affected is
    not part of the config: any patient
    can develop acute_mesenteric_ischemia, so the
    event targets beds directly, with no
    device flag to gate on.
    """
    if not isinstance(acute_mesenteric_ischemia, dict):
        raise ValueError(
            "acute_mesenteric_ischemia needs a "
            "acute_mesenteric_ischemia config, got %r"
            % (acute_mesenteric_ischemia,)
        )
    drift = validate_drift(
        acute_mesenteric_ischemia.get("drift")
    )
    recovery_rate = acute_mesenteric_ischemia.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "acute_mesenteric_ischemia: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }

def validate_acute_cholangitis(acute_cholangitis):
    """A acute_cholangitis config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once an infected
    bile-duct blockage traps infected bile under
    pressure: the heart and respiratory rates
    climb with severe biliary pain and
    metabolic acidosis, the temperature
    climbs as the bile duct becomes
    infected, and the systolic and
    diastolic pressures and the saturation
    fall as infection spreads from the obstructed
    biliary tree and septic shock develops.
    ``recovery_rate`` is how fast each
    vital's drift shrinks back toward zero
    per second once IV fluids,
    broad-spectrum antibiotics, and
    biliary drainage
    relieve the obstruction (default the largest
    absolute drift rate) — a positive
    finite number. A config with no drift
    does nothing at all, so it is
    rejected. Which patient is affected is
    not part of the config: any patient
    can develop acute_cholangitis, so the
    event targets beds directly, with no
    device flag to gate on.
    """
    if not isinstance(acute_cholangitis, dict):
        raise ValueError(
            "acute_cholangitis needs a "
            "acute_cholangitis config, got %r"
            % (acute_cholangitis,)
        )
    drift = validate_drift(
        acute_cholangitis.get("drift")
    )
    recovery_rate = acute_cholangitis.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "acute_cholangitis: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }

def validate_hemolytic_transfusion_reaction(hemolytic_transfusion_reaction):
    """A hemolytic_transfusion_reaction config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once an incompatible
    transfusion destroys transfused red cells:
    the heart and respiratory rates
    climb with fever, rigors, and flank pain,
    the temperature climbs as hemolysis
    releases cytokines, and the systolic and
    diastolic pressures and the saturation
    fall as hemolysis triggers
    vasodilation and shock develops.
    ``recovery_rate`` is how fast each
    vital's drift shrinks back toward zero
    per second once stopping the transfusion,
    IV fluids, and
    supportive care
    halt the hemolysis (default the largest
    absolute drift rate) — a positive
    finite number. A config with no drift
    does nothing at all, so it is
    rejected. Which patient is affected is
    not part of the config: any patient
    can develop hemolytic_transfusion_reaction, so the
    event targets beds directly, with no
    device flag to gate on.
    """
    if not isinstance(hemolytic_transfusion_reaction, dict):
        raise ValueError(
            "hemolytic_transfusion_reaction needs a "
            "hemolytic_transfusion_reaction config, got %r"
            % (hemolytic_transfusion_reaction,)
        )
    drift = validate_drift(
        hemolytic_transfusion_reaction.get("drift")
    )
    recovery_rate = hemolytic_transfusion_reaction.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "hemolytic_transfusion_reaction: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_rhabdomyolysis(rhabdomyolysis):
    """A rhabdomyolysis config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once broken-down
    muscle releases myoglobin, potassium, and acid:
    the respiratory rate climbs as acidosis drives
    breathing, the systolic and diastolic
    pressures fall as fluid third-spaces into
    injured muscle, the heart rate climbs, the
    temperature climbs, and the saturation slips. ``recovery_rate``
    is how fast each vital's drift shrinks back
    toward zero per second once aggressive IV fluids,
    correcting electrolytes, and treating the cause
    settle it (default the largest absolute drift
    rate) — a positive finite number. A config with
    no drift does nothing at all, so it is rejected.
    Which patient is affected is not part of the
    config: any patient can develop
    rhabdomyolysis, so the event targets beds
    directly, with no device flag to gate on.
    """
    if not isinstance(rhabdomyolysis, dict):
        raise ValueError(
            "rhabdomyolysis needs a "
            "rhabdomyolysis config, got %r"
            % (rhabdomyolysis,)
        )
    drift = validate_drift(
        rhabdomyolysis.get("drift")
    )
    recovery_rate = rhabdomyolysis.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "rhabdomyolysis: recovery_rate "
            "must be a positive finite number, got %r"
            % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }

def validate_lab_delay(lab):
    """A lab-delay config: ``{"name": ..., "delay_s": ...}``.

    ``name`` is required: the lab result that comes back late —
    a non-empty string, matched case-insensitively against the
    patients' ordered results. ``delay_s`` is required: how many
    seconds late the result lands — a positive finite number. A
    config with no name or no delay does nothing at all, so it
    is rejected. Which results are delayed is not part of the
    timing: a result due inside the event's window is delayed,
    one due outside it is not, and a result that has already
    landed cannot be delayed at all.
    """
    if not isinstance(lab, dict):
        raise ValueError(
            "lab_delay needs a lab config, got %r" % (lab,)
        )
    name = lab.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError(
            "lab_delay needs a lab name, got %r" % (name,)
        )
    delay_s = lab.get("delay_s")
    if (
        not isinstance(delay_s, (int, float))
        or isinstance(delay_s, bool)
        or delay_s != delay_s
        or delay_s in (float("inf"), float("-inf"))
        or delay_s <= 0
    ):
        raise ValueError(
            "lab_delay: delay_s must be a positive finite number, "
            "got %r" % (delay_s,)
        )
    return {
        "name": name.strip().lower(),
        "delay_s": float(delay_s),
    }


def validate_medication_stockout(medication):
    """A medication-stockout config: ``{"med": ..., "drift": ..., "recovery_rate": ...}``.

    ``med`` is required: the medication that runs out of stock — a
    non-empty string, matched case-insensitively against the
    patients' schedules. ``drift`` is required: a map of vital to
    drift rate per second (see :func:`validate_drift`) — how fast
    the patient's true vitals move once a dose of that medication
    has actually been missed, because the drug is no longer holding
    them where it was: a missed beta-blocker lets the heart rate
    climb, a missed antihypertensive lets the pressure rise.
    ``recovery_rate`` is how fast each vital's drift shrinks back
    toward zero per second once the stock is back (default the
    largest absolute drift rate) — a positive finite number. A
    config with no medication or no drift does nothing at all, so
    it is rejected.
    """
    if not isinstance(medication, dict):
        raise ValueError(
            "medication_stockout needs a medication config, got %r"
            % (medication,)
        )
    med = medication.get("med")
    if not isinstance(med, str) or not med.strip():
        raise ValueError(
            "medication_stockout needs a medication name, got %r"
            % (med,)
        )
    drift = validate_drift(medication.get("drift"))
    recovery_rate = medication.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "medication_stockout: recovery_rate must be a positive "
            "finite number, got %r" % (recovery_rate,)
        )
    return {
        "med": med.strip().lower(),
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_pump(pump):
    """An infusion-pump-failure config: ``{"drift": ..., "recovery_rate": ...}``.

    ``drift`` is required: a map of vital to drift rate per
    second (see :func:`validate_drift`) — how fast the
    patient's true vitals move once their infusion has
    stopped, because the drug is no longer holding them where
    it was: a stalled insulin infusion lets the heart rate
    climb, a stalled noradrenaline infusion lets the pressure
    fall. ``recovery_rate`` is how fast each vital's drift
    shrinks back toward zero per second once the pump is
    running again (default the largest absolute drift rate) —
    a positive finite number. A config with no drift does
    nothing at all, so it is rejected. Which drug stops is
    not part of the config: it is the patient's own infusion
    (see ``Monitor.infusion``) — the pump delivers whatever
    the patient is on, and a bed with no infusion running has
    no pump to fail.
    """
    if not isinstance(pump, dict):
        raise ValueError(
            "pump_failure needs a pump config, got %r" % (pump,)
        )
    drift = validate_drift(pump.get("drift"))
    recovery_rate = pump.get(
        "recovery_rate", max(abs(r) for r in drift.values())
    )
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "pump_failure: recovery_rate must be a positive "
            "finite number, got %r" % (recovery_rate,)
        )
    return {
        "drift": drift,
        "recovery_rate": float(recovery_rate),
    }


def validate_network(network):
    """A network-outage config: ``{"backlog_cap": ...}``.

    ``backlog_cap`` is how many readings a monitor buffers
    locally while the link to the central station is down, per
    bed — a positive int (default
    ``DEFAULT_NETWORK_BACKLOG_CAP``). When the buffer is full the
    oldest reading drops off, counted as dropped, so a long
    outage loses readings instead of growing without bound. The
    config is optional: an outage with no config buffers with
    the default cap, because the outage itself — readings taken
    locally but not delivered — is meaningful without one.
    """
    if network is None:
        return {"backlog_cap": DEFAULT_NETWORK_BACKLOG_CAP}
    if not isinstance(network, dict):
        raise ValueError(
            "network_outage needs a network config, got %r" % (network,)
        )
    backlog_cap = network.get(
        "backlog_cap", DEFAULT_NETWORK_BACKLOG_CAP
    )
    if (
        not isinstance(backlog_cap, int)
        or isinstance(backlog_cap, bool)
        or backlog_cap < 1
    ):
        raise ValueError(
            "network_outage: backlog_cap must be a positive int, "
            "got %r" % (backlog_cap,)
        )
    return {"backlog_cap": backlog_cap}


def validate_power(power):
    """A power-outage config: ``{"battery_s": ..., "reboot_s": ...}``.

    ``battery_s`` is required: how many seconds of battery backup
    a bedside monitor has once the mains fails — a positive finite
    number. While the battery holds the monitor keeps emitting
    readings, flagged ``on_battery``; once it dies the monitor goes
    dark until power returns. ``reboot_s`` is how many seconds a
    monitor that went dark takes to come back once power returns
    (default 0 — it comes straight back) — a non-negative finite
    number. A config with no positive battery backup does nothing
    at all, so it is rejected.
    """
    if not isinstance(power, dict):
        raise ValueError(
            "power_outage needs a power config, got %r" % (power,)
        )
    battery_s = power.get("battery_s")
    if (
        not isinstance(battery_s, (int, float))
        or isinstance(battery_s, bool)
        or battery_s != battery_s
        or battery_s in (float("inf"), float("-inf"))
        or battery_s <= 0
    ):
        raise ValueError(
            "power_outage: battery_s must be a positive finite "
            "number, got %r" % (battery_s,)
        )
    reboot_s = power.get("reboot_s", 0)
    if (
        not isinstance(reboot_s, (int, float))
        or isinstance(reboot_s, bool)
        or reboot_s != reboot_s
        or reboot_s in (float("inf"), float("-inf"))
        or reboot_s < 0
    ):
        raise ValueError(
            "power_outage: reboot_s must be a non-negative finite "
            "number, got %r" % (reboot_s,)
        )
    return {
        "battery_s": float(battery_s),
        "reboot_s": float(reboot_s),
    }


def validate_oxygen_outage(oxygen):
    """An oxygen-outage config: ``{"rate": ..., "floor": ..., "recovery_rate": ...}``.

    ``rate`` is required: how many SpO2 points a patient on oxygen
    loses per second while the supply is down — a positive finite
    number. ``floor`` is the lowest SpO2 the outage can push a
    patient to (default 82.0, inside the plausible SpO2 envelope).
    ``recovery_rate`` is how many points per second the patient
    regains once the supply returns (default ``rate``) — a
    positive finite number. A config with no positive fall rate
    does nothing at all, so it is rejected.
    """
    if not isinstance(oxygen, dict):
        raise ValueError(
            "oxygen_outage needs an oxygen config, got %r" % (oxygen,)
        )
    rate = oxygen.get("rate")
    if (
        not isinstance(rate, (int, float))
        or isinstance(rate, bool)
        or rate != rate
        or rate in (float("inf"), float("-inf"))
        or rate <= 0
    ):
        raise ValueError(
            "oxygen_outage: rate must be a positive finite number, got %r"
            % (rate,)
        )
    floor = oxygen.get("floor", 82.0)
    if (
        not isinstance(floor, (int, float))
        or isinstance(floor, bool)
        or floor != floor
        or floor in (float("inf"), float("-inf"))
        or not PLAUSIBLE["spo2"][0] <= floor <= PLAUSIBLE["spo2"][1]
    ):
        raise ValueError(
            "oxygen_outage: floor must be within the plausible SpO2 "
            "range %r, got %r" % (PLAUSIBLE["spo2"], floor)
        )
    recovery_rate = oxygen.get("recovery_rate", rate)
    if (
        not isinstance(recovery_rate, (int, float))
        or isinstance(recovery_rate, bool)
        or recovery_rate != recovery_rate
        or recovery_rate in (float("inf"), float("-inf"))
        or recovery_rate <= 0
    ):
        raise ValueError(
            "oxygen_outage: recovery_rate must be a positive finite "
            "number, got %r" % (recovery_rate,)
        )
    return {
        "rate": float(rate),
        "floor": float(floor),
        "recovery_rate": float(recovery_rate),
    }


def validate_block_reason(reason):
    """A bed-blocker reason: one of ``porter``, ``isolation_clean``,
    or ``equipment_fault`` — what is keeping the bed out of use.
    """
    if reason not in BLOCK_REASONS:
        raise ValueError(
            "bed_blocker reason must be one of 'porter', "
            "'isolation_clean', 'equipment_fault', got %r" % (reason,)
        )
    return reason


def validate_shortage(shortage):
    """A staff-shortage config: ``{role: count_lost, ...}``.

    Each role must be one the ward rosters, each count a
    non-negative int — how many of that role call in sick for
    the event's window — and at least one count must be
    non-zero, or the event does nothing at all.
    """
    if not isinstance(shortage, dict) or not shortage:
        raise ValueError(
            "staff_shortage needs a shortage map, got %r" % (shortage,)
        )
    out = {}
    for role, count in shortage.items():
        if role not in ROLES:
            raise ValueError(
                "staff_shortage: unknown staff role: %r" % (role,)
            )
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            raise ValueError(
                "staff_shortage: count for %r must be a non-negative int, got %r"
                % (role, count)
            )
        if count != 0:
            out[role] = count
    if not out:
        raise ValueError("staff_shortage needs at least one non-zero count")
    return out


def validate_drift(drift):
    """A sensor-drift config: ``{vital: rate_per_second, ...}``.

    Each vital must be one the ward measures, each rate a finite
    number — positive drifts the reading up, negative drifts it
    down — and at least one rate must be non-zero, or the event
    does nothing at all.
    """
    if not isinstance(drift, dict) or not drift:
        raise ValueError(
            "sensor_drift needs a drift map, got %r" % (drift,)
        )
    out = {}
    for vital, rate in drift.items():
        if vital not in NORMAL:
            raise ValueError(
                "sensor_drift: unknown vital: %r" % (vital,)
            )
        if (
            not isinstance(rate, (int, float))
            or isinstance(rate, bool)
            or rate != rate
            or rate in (float("inf"), float("-inf"))
        ):
            raise ValueError(
                "sensor_drift: rate for %r must be a finite number, got %r"
                % (vital, rate)
            )
        if rate != 0:
            out[vital] = float(rate)
    if not out:
        raise ValueError("sensor_drift needs at least one non-zero rate")
    return out


class ChaosEvent:
    """One chaos event.

    ``type`` is one of dropout, alarm_storm, stale, partition, discharge,
    stockout, sensor_drift. ``at`` is the start time in elapsed seconds,
    ``duration`` in seconds. ``bed`` targets one bed; ``beds`` targets
    several. ``partition`` is ward-wide and ignores bed/beds. ``discharge``
    is instant — it fires once at ``at`` and ``duration`` is ignored, so it
    may be omitted. ``stockout`` needs ``med`` (the medication name,
    matched case-insensitively): while it is active, doses of that
    medication due on the target beds are skipped — recorded as
    ``stockout`` in the dose history, counted in the medication
    metrics, and flagged with a ``missed_dose`` alarm — because the
    pharmacy has none to give. Doses already pending when the stockout
    starts still resolve normally; only doses that fall due inside the
    window are skipped. ``sensor_drift`` needs ``drift`` (a map of
    vital to drift rate per second, see :func:`validate_drift`):
    while it is active, each target bed's sensor bias for those
    vitals grows by ``rate * dt`` every tick, so the reported
    reading creeps away from the patient's true vitals — a slow
    miscalibration, not a step change. The bias stays once the
    event ends (a drifted sensor does not heal itself) and is
    cleared only when a new patient is admitted to the bed.
    ``staff_shortage`` needs ``shortage`` (a map of staff role to
    how many of that role are lost, see :func:`validate_shortage`):
    while it is active, that many staff are off the effective
    roster — a nurse calling in sick mid-shift — so the
    nurse-to-patient ratio rises and alarms take longer to
    acknowledge and vitals checks slip, exactly as a thin roster
    would. It is ward-wide like ``partition`` and ignores
    ``bed``/``beds``. Only lost nurses change the modelled care:
    a lost doctor or tech is recorded in the staffing summary
    but slows nothing, because the model keys response times
    off nurses alone. ``bed_blocker`` needs ``reason`` (see
    :func:`validate_block_reason`): while it is active, the
    target beds are blocked — a bed awaiting a porter, an
    isolation clean, or with an equipment fault — so they cannot
    take a new admission and their patient cannot be discharged
    until the block clears. A discharge attempted while blocked
    is held and goes through the moment the block ends, with the
    wait recorded as a discharge delay, exactly like a discharge
    held behind a full cleaning roster. ``oxygen_outage`` needs
    ``oxygen`` (see :func:`validate_oxygen_outage`): while it is
    active, a patient on oxygen loses supplemental oxygen, so
    their true SpO2 falls by ``rate`` points per second down to
    ``floor`` — a real desaturation, not a sensor error, so the
    low_spo2 alarm, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they would to a patient
    genuinely deteriorating. Patients not on oxygen are
    untouched: the outage is a supply failure, and only the
    patients the supply was feeding feel it. When the supply
    returns the patient recovers at ``recovery_rate`` points per
    second. Without ``bed``/``beds`` it is ward-wide, like
    ``partition``. ``power_outage`` needs ``power`` (see
    :func:`validate_power`): while it is active, the mains is
    down, so every target monitor runs on battery backup for
    ``battery_s`` seconds — still emitting readings, flagged
    ``on_battery`` — and then goes dark: no readings at all,
    alarms neither raise nor clear, exactly like a monitor that
    dropped out. When power returns, a monitor that went dark
    takes ``reboot_s`` seconds to come back; one that never went
    dark is back on mains at once. The patient is untouched —
    their vitals keep walking, unseen — because the outage is a
    monitoring failure, not a clinical one. Without
    ``bed``/``beds`` it is ward-wide, like ``partition``: the
    mains serves the whole ward. ``network_outage`` takes an
    optional ``network`` config (see :func:`validate_network`):
    while it is active, the target monitors cannot report to the
    central station / EHR — the readings keep being taken
    locally, flagged ``delivered: False``, and buffered in a
    per-bed backlog capped at ``backlog_cap`` readings (the
    oldest drops off when it fills), and alarms raised while
    down never reach the dashboard — and on recovery the backlog
    syncs at once: the buffered readings and the undelivered
    alarms are delivered, and the backlog empties. Without
    ``bed``/``beds`` it is ward-wide, like ``partition``: the
    link serves the whole ward. ``medication_stockout`` needs
    ``medication`` (see :func:`validate_medication_stockout`):
    a named medication runs out of stock for the window, so
    doses of it that fall due on the target beds are skipped —
    recorded with status ``stockout`` in the dose history,
    counted in the medication metrics, and flagged with a
    ``missed_dose`` alarm, exactly like a plain ``stockout`` —
    and the patients who actually miss a dose drift: their true
    vitals move by the configured ``drift`` rates per second
    while the stock is out, so the alarms, the NEWS2 score,
    trend alerts, and escalations all respond exactly as they
    would to a patient genuinely deteriorating off their drug.
    A patient prescribed the medication but with no dose due
    inside the window misses nothing and never drifts. Once
    the stock returns the drift shrinks back toward zero at
    ``recovery_rate`` per second — the replenishment is the
    recovery, so a patient still waiting on their next dose
    starts recovering when the stock comes back, not when the
    dose is finally given. Without ``bed``/``beds`` it applies
    to every bed that has the medication prescribed, like
    ``stockout``. ``pump_failure`` needs ``pump`` (see
    :func:`validate_pump`): a bedside infusion pump fails for
    the window — an occlusion, a dead battery, a door left
    open — so the infusion it was delivering stops and the
    patient on that bed drifts off their drug: their true
    vitals move by the configured ``drift`` rates per second
    while the pump is down, so the alarms, the NEWS2 score,
    trend alerts, and escalations all respond exactly as they
    would to a patient genuinely deteriorating off their
    infusion, and a ``pump_failure`` alarm raises while the
    pump is down. Only a bed with an infusion running is
    affected — a bed with no infusion has no pump to fail —
    and which drug stops is the patient's own infusion, not
    part of the event. Once the pump is running again the
    drift shrinks back toward zero at ``recovery_rate`` per
    second.
    ``lab_delay`` needs ``lab`` (see
    :func:`validate_lab_delay`): the lab is running slow for
    the window — a backed-up analyser, a porter queue, a lost
    sample — so a result due inside the window lands
    ``delay_s`` seconds late instead of on time. While a result
    is past its due time and still not back, the bed raises a
    ``lab_overdue`` alarm, which clears the tick the result
    lands, and a result still pending is an outstanding order,
    so the patient is not discharge-ready until every result
    is back. A result due outside the window lands on time,
    a result that has already landed cannot be delayed, and a
    bed with no result of that name ordered is untouched.
    One event delays a result once, however long its window
    runs, and overlapping events for the same result add up.
    ``ventilator_failure`` needs ``ventilator`` (see
    :func:`validate_ventilator`): a bedside ventilator fails
    for the window — a circuit disconnect, a failed flow
    sensor, a power fault in the ventilator itself — so the
    patient on that bed loses ventilatory support and drifts:
    their true vitals move by the configured ``drift`` rates
    per second while the ventilator is down, so the alarms,
    the NEWS2 score, trend alerts, and escalations all
    respond exactly as they would to a patient genuinely
    deteriorating off their ventilator, and a
    ``ventilator_failure`` alarm raises while the ventilator
    is down. Only a bed with a ventilator is affected — a bed
    with no ventilator has no ventilator to fail — and which
    patient is on one is the patient's own flag, not part of
    the event. Once the ventilator is running again the drift
    shrinks back toward zero at ``recovery_rate`` per second.
    ``dialysis_failure`` needs ``dialysis`` (see
    :func:`validate_dialysis`): a bedside dialysis machine
    fails for the window — a blood leak, a failed pump, a
    clotted dialyser — so the patient on that bed loses renal
    replacement and drifts: their true vitals move by the
    configured ``drift`` rates per second while the machine
    is down, so the alarms, the NEWS2 score, trend alerts,
    and escalations all respond exactly as they would to a
    patient genuinely deteriorating off their dialysis, and
    a ``dialysis_failure`` alarm raises while the machine
    is down. Only a bed on dialysis is affected — a bed
    with no dialysis has no machine to fail — and which
    patient is on one is the patient's own flag, not part of
    the event. Once the machine is running again the drift
    shrinks back toward zero at ``recovery_rate`` per second.
    ``cardiac_arrest`` needs ``cardiac_arrest`` (see
    :func:`validate_cardiac_arrest`): a patient's heart stops
    beating effectively for the window — so the patient
    drifts: their true vitals move by the configured
    ``drift`` rates per second while the arrest runs, so the
    alarms, the NEWS2 score, trend alerts, and escalations
    all respond exactly as they would to a patient genuinely
    arresting, and a ``cardiac_arrest`` alarm raises while
    the arrest is running. Any patient can arrest — there is
    no device to be on, so no bed is exempt — and which
    patient is affected is the event's target beds, not a
    patient flag. Once the arrest is over the drift shrinks
    back toward zero at ``recovery_rate`` per second, the
    return of spontaneous circulation.
    ``sepsis`` needs ``sepsis`` (see
    :func:`validate_sepsis`): a patient's infection takes
    hold for the window — so the patient deteriorates:
    their true vitals move by the configured ``drift`` rates
    per second while the deterioration runs, so the alarms,
    the NEWS2 score, trend alerts, and escalations all
    respond exactly as they would to a patient genuinely
    going septic, and a ``sepsis`` alarm raises while the
    deterioration is running. Any patient can go septic —
    there is no device to be on, so no bed is exempt — and
    which patient is affected is the event's target beds,
    not a patient flag. Once the deterioration is over the
    drift shrinks back toward zero at ``recovery_rate`` per
    second, the patient stabilising on treatment.
    ``anaphylaxis`` needs ``anaphylaxis`` (see
    :func:`validate_anaphylaxis`): a patient's allergic
    reaction takes hold for the window — so the patient
    deteriorates: their true vitals move by the configured
    ``drift`` rates per second while the reaction runs, so
    the alarms, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they would to a
    patient genuinely reacting, and an ``anaphylaxis``
    alarm raises while the reaction is running. Any patient
    can react — there is no device to be on, so no bed is
    exempt — and which patient is affected is the event's
    target beds, not a patient flag. Once the reaction is
    over the drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient stabilising
    on treatment.
    ``hemorrhage`` needs ``hemorrhage`` (see
    :func:`validate_hemorrhage`): a patient starts bleeding
    for the window — so the patient deteriorates: their
    true vitals move by the configured ``drift`` rates per
    second while the bleeding runs, so the alarms, the
    NEWS2 score, trend alerts, and escalations all respond
    exactly as they would to a patient genuinely bleeding,
    and a ``hemorrhage`` alarm raises while the bleeding is
    running. Any patient can bleed — there is no device to
    be on, so no bed is exempt — and which patient is
    affected is the event's target beds, not a patient flag.
    Once the bleeding is controlled the drift shrinks back
    toward zero at ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``cold_exposure`` needs ``cold_exposure`` (see
    :func:`validate_cold_exposure`): a patient is left
    exposed to the cold for the window — so the patient
    cools: their true vitals move by the configured
    ``drift`` rates per second while the exposure runs, so
    the alarms, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they would to a
    patient genuinely cooling, and a ``cold_exposure``
    alarm raises while the exposure is running. Any
    patient can be left cold — there is no device to be
    on, so no bed is exempt — and which patient is
    affected is the event's target beds, not a patient
    flag. Once the patient is rewarmed the drift shrinks
    back toward zero at ``recovery_rate`` per second, the
    patient stabilising on treatment.
    ``heat_exposure`` needs ``heat_exposure`` (see
    :func:`validate_heat_exposure`): a patient is left
    exposed to the heat for the window — so the patient
    overheats: their true vitals move by the configured
    ``drift`` rates per second while the exposure runs, so
    the alarms, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they would to a
    patient genuinely overheating toward hyperthermia,
    and a ``heat_exposure`` alarm raises while the
    exposure is running. Any patient can be left in the
    heat — there is no device to be on, so no bed is
    exempt — and which patient is affected is the event's
    target beds, not a patient flag. Once the patient is
    cooled the drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient stabilising
    on treatment.
    ``smoke_inhalation`` needs ``smoke_inhalation`` (see
    :func:`validate_smoke_inhalation`): a patient breathes
    smoke for the window — so the patient desaturates:
    their true vitals move by the configured ``drift``
    rates per second while the smoke lasts, so the alarms,
    the NEWS2 score, trend alerts, and escalations all
    respond exactly as they would to a patient genuinely
    suffering smoke inhalation, and a
    ``smoke_inhalation`` alarm raises while the smoke is
    present. Any patient can breathe smoke — there is no
    device to be on, so no bed is exempt — and which
    patient is affected is the event's target beds, not a
    patient flag. Once the patient is moved to clean air
    the drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient stabilising
    on treatment.
    ``opioid_overdose`` needs ``opioid_overdose`` (see
    :func:`validate_opioid_overdose`): an opioid overdose
    takes hold for the window — so the patient's breathing
    is depressed: their true vitals move by the configured
    ``drift`` rates per second while the overdose lasts, so
    the alarms, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they would to a
    patient genuinely overdosing, and an
    ``opioid_overdose`` alarm raises while the overdose is
    present. Any patient given opioids can overdose —
    there is no device to be on, so no bed is exempt — and
    which patient is affected is the event's target beds,
    not a patient flag. Once the overdose is reversed the
    drift shrinks back toward zero at ``recovery_rate``
    per second, the patient stabilising on treatment.
    ``pulmonary_embolism`` needs ``pulmonary_embolism``
    (see :func:`validate_pulmonary_embolism`): a clot
    lodges in the pulmonary arteries for the window — so
    the patient desaturates and compensates: their true
    vitals move by the configured ``drift`` rates per
    second while the embolism lasts, so the alarms, the
    NEWS2 score, trend alerts, and escalations all
    respond exactly as they would to a patient genuinely
    embolising, and a ``pulmonary_embolism`` alarm raises
    while the embolism is present. Any patient can throw
    a clot — there is no device to be on, so no bed is
    exempt — and which patient is affected is the
    event's target beds, not a patient flag. Once the
    embolism is treated the drift shrinks back toward
    zero at ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``stroke`` needs ``stroke`` (see
    :func:`validate_stroke`): a cerebral vessel blocks
    or bursts for the window — so the patient's blood
    pressure climbs while their heart rate, breathing,
    and saturation fall: their true vitals move by the
    configured ``drift`` rates per second while the
    stroke lasts, so the alarms, the NEWS2 score, trend
    alerts, and escalations all respond exactly as they
    would to a patient genuinely having a stroke, and a
    ``stroke`` alarm raises while the stroke is
    present. Any patient can have a stroke — there is
    no device to be on, so no bed is exempt — and which
    patient is affected is the event's target beds, not
    a patient flag. Once the stroke is treated the
    drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``hypoglycemia`` needs ``hypoglycemia`` (see
    :func:`validate_hypoglycemia`): the patient's blood
    glucose crashes for the window — so their heart
    rate, breathing, and systolic pressure climb with
    the sympathetic response while their temperature
    and saturation fall: their true vitals move by the
    configured ``drift`` rates per second while the
    hypoglycemia lasts, so the alarms, the NEWS2 score,
    trend alerts, and escalations all respond exactly as
    they would to a patient genuinely hypoglycemic, and
    a ``hypoglycemia`` alarm raises while it is present.
    Any patient can become hypoglycemic — there is no
    device to be on, so no bed is exempt — and which
    patient is affected is the event's target beds, not
    a patient flag. Once glucose is given the drift
    shrinks back toward zero at ``recovery_rate`` per
    second, the patient stabilising on treatment.
    ``hyperkalemia`` needs ``hyperkalemia`` (see
    :func:`validate_hyperkalemia`): the patient's serum
    potassium climbs for the window — so their heart
    rate, systolic pressure, breathing, saturation, and
    temperature all fall as cardiac conduction slows:
    their true vitals move by the configured ``drift``
    rates per second while the hyperkalemia lasts, so
    the alarms, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they would to a
    patient genuinely hyperkalemic, and a
    ``hyperkalemia`` alarm raises while it is present.
    Any patient can become hyperkalemic — there is no
    device to be on, so no bed is exempt — and which
    patient is affected is the event's target beds, not
    a patient flag. Once potassium is shifted or removed
    the drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``status_epilepticus`` needs ``status_epilepticus``
    (see :func:`validate_status_epilepticus`): the
    patient's seizure will not stop for the window — so
    their heart rate, systolic pressure, breathing, and
    temperature all climb while their saturation falls:
    their true vitals move by the configured ``drift``
    rates per second while the status epilepticus lasts,
    so the alarms, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they would to a
    patient genuinely seizing, and a
    ``status_epilepticus`` alarm raises while it is
    present. Any patient can seize — there is no device
    to be on, so no bed is exempt — and which patient is
    affected is the event's target beds, not a patient
    flag. Once the seizure is stopped the drift shrinks
    back toward zero at ``recovery_rate`` per second,
    the patient stabilising on treatment.
    ``diabetic_ketoacidosis`` needs
    ``diabetic_ketoacidosis`` (see
    :func:`validate_diabetic_ketoacidosis`): insulin
    deficiency drives ketones and metabolic acidosis
    for the window — so the respiratory rate climbs
    fastest (Kussmaul breathing), the heart rate
    climbs and the systolic pressure falls with
    dehydration, and the saturation and temperature
    slip: their true vitals move by the configured
    ``drift`` rates per second while the ketoacidosis
    lasts, so the alarms, the NEWS2 score, trend
    alerts, and escalations all respond exactly as
    they would to a patient genuinely in ketoacidosis,
    and a ``diabetic_ketoacidosis`` alarm raises while
    it is present. Any patient can develop it — there
    is no device to be on, so no bed is exempt — and
    which patient is affected is the event's target
    beds, not a patient flag. Once fluids and insulin
    close the anion gap the drift shrinks back toward
    zero at ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``thyroid_storm`` needs ``thyroid_storm`` (see
    :func:`validate_thyroid_storm`): excess thyroid
    hormone drives a hypermetabolic crisis for the
    window — so the heart rate climbs fastest, the
    temperature, systolic pressure, and respiratory
    rate climb, and the saturation slips: their true
    vitals move by the configured ``drift`` rates per
    second while the storm lasts, so the alarms, the
    NEWS2 score, trend alerts, and escalations all
    respond exactly as they would to a patient
    genuinely in thyroid storm, and a
    ``thyroid_storm`` alarm raises while it is
    present. Any patient can go into it — there is no
    device to be on, so no bed is exempt — and which
    patient is affected is the event's target beds,
    not a patient flag. Once beta blockade and
    antithyroid treatment bring the storm under
    control the drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``malignant_hyperthermia`` needs
    ``malignant_hyperthermia`` (see
    :func:`validate_malignant_hyperthermia`): a
    triggering anaesthetic sets off a hypermetabolic
    crisis for the window — so the temperature climbs
    fastest of any kind, the heart rate, respiratory
    rate, and systolic pressure climb, and the
    saturation slips: their true vitals move by the
    configured ``drift`` rates per second while the
    crisis lasts, so the alarms, the NEWS2 score,
    trend alerts, and escalations all respond exactly
    as they would to a patient genuinely in malignant
    hyperthermia, and a ``malignant_hyperthermia``
    alarm raises while it is present. Any patient can
    develop it — there is no device to be on, so no
    bed is exempt — and which patient is affected is
    the event's target beds, not a patient flag. Once
    dantrolene and cooling treat the crisis the drift
    shrinks back toward zero at ``recovery_rate`` per
    second, the patient stabilising on treatment.
    ``tension_pneumothorax`` needs
    ``tension_pneumothorax`` (see
    :func:`validate_tension_pneumothorax`): a
    pleural air leak collapses the lung and
    obstructs venous return for the window — so the
    respiratory rate climbs fastest of any kind, the
    heart rate climbs, and the saturation, systolic
    pressure, and temperature fall: their true
    vitals move by the configured ``drift`` rates
    per second while the tension lasts, so the
    alarms, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they would
    to a patient genuinely with a tension
    pneumothorax, and a ``tension_pneumothorax``
    alarm raises while it is present. Any patient can
    develop it — there is no device to be on, so no
    bed is exempt — and which patient is affected is
    the event's target beds, not a patient flag. Once
    needle decompression and chest drainage relieve
    the tension the drift shrinks back toward zero
    at ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``adrenal_crisis`` needs
    ``adrenal_crisis`` (see
    :func:`validate_adrenal_crisis`): cortisol
    deficiency leaves vascular tone and volume
    unsupported for the window — so the systolic
    pressure falls fastest of any kind, the heart
    rate, respiratory rate, and temperature climb,
    and the saturation slips: their true
    vitals move by the configured ``drift`` rates
    per second while the crisis lasts, so the
    alarms, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they would
    to a patient genuinely in adrenal crisis, and
    an ``adrenal_crisis`` alarm raises while it is
    present. Any patient can develop it — there is
    no device to be on, so no bed is exempt — and
    which patient is affected is the event's target
    beds, not a patient flag. Once stress-dose
    hydrocortisone and fluids treat the crisis the
    drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``cardiogenic_shock`` needs
    ``cardiogenic_shock`` (see
    :func:`validate_cardiogenic_shock`): a failing
    heart can no longer maintain cardiac output for
    the window — so the systolic pressure falls,
    the heart rate and respiratory rate climb to
    compensate, the saturation falls as the lungs
    congest, and the temperature falls as the
    peripheries shut down: their true
    vitals move by the configured ``drift`` rates
    per second while the shock lasts, so the
    alarms, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they would
    to a patient genuinely in cardiogenic shock, and
    a ``cardiogenic_shock`` alarm raises while it is
    present. Any patient can develop it — there is
    no device to be on, so no bed is exempt — and
    which patient is affected is the event's target
    beds, not a patient flag. Once inotrope support
    and reperfusion stabilise the pump the
    drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``pericardial_tamponade`` needs
    ``pericardial_tamponade`` (see
    :func:`validate_pericardial_tamponade`): fluid in
    the pericardial sac compresses the heart and stops
    it filling for the window — so the systolic
    pressure falls, the heart rate and respiratory
    rate climb to compensate, the saturation falls as
    output fails, and the temperature falls as the
    peripheries shut down: their true
    vitals move by the configured ``drift`` rates
    per second while the tamponade lasts, so the
    alarms, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they would
    to a patient genuinely in pericardial tamponade,
    and a ``pericardial_tamponade`` alarm raises while
    it is present. Any patient can develop it — there
    is no device to be on, so no bed is exempt — and
    which patient is affected is the event's target
    beds, not a patient flag. Once pericardiocentesis
    drains the sac the drift shrinks back toward zero
    at ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``asthma_exacerbation`` needs
    ``asthma_exacerbation`` (see
    :func:`validate_asthma_exacerbation`): narrowed,
    inflamed airways obstruct airflow for the window —
    so the respiratory rate climbs fastest of any kind,
    the saturation falls, the heart rate and systolic
    pressure climb, and the temperature edges up: their
    true vitals move by the configured ``drift`` rates
    per second while the exacerbation lasts, so the
    alarms, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they would
    to a patient genuinely in a severe asthma
    exacerbation, and an ``asthma_exacerbation`` alarm
    raises while it is present. Any patient can develop
    it — there is no device to be on, so no bed is
    exempt — and which patient is affected is the
    event's target beds, not a patient flag. Once
    bronchodilators and steroids open the airways the
    drift shrinks back toward zero at ``recovery_rate``
    per second, the patient stabilising on treatment.
    ``serotonin_syndrome`` needs
    ``serotonin_syndrome`` (see
    :func:`validate_serotonin_syndrome`): excess
    serotonin drives hyperthermia for the window —
    so the respiratory rate climbs of any kind,
    the saturation falls, the heart rate and systolic
    pressure climb, and the temperature climbs: their
    true vitals move by the configured ``drift`` rates
    per second while the syndrome lasts, so the
    alarms, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they would
    to a patient genuinely in a severe serotonin
    syndrome, and an ``serotonin_syndrome`` alarm
    raises while it is present. Any patient can develop
    it — there is no device to be on, so no bed is
    exempt — and which patient is affected is the
    event's target beds, not a patient flag. Once
    benzodiazepines and cooling settle it the
    drift shrinks back toward zero at ``recovery_rate``
    per second, the patient stabilising on treatment.
    ``myocardial_infarction`` needs
    ``myocardial_infarction`` (see
    :func:`validate_myocardial_infarction`): a blocked
    coronary artery starves the heart muscle for the
    window — so the respiratory rate climbs, the
    saturation falls, the heart rate climbs to
    compensate as the systolic pressure falls, and
    the temperature climbs: their true vitals move
    by the configured ``drift`` rates per second
    while the infarction lasts, so the alarms, the
    NEWS2 score, trend alerts, and escalations all
    respond exactly as they would to a patient
    genuinely having a myocardial infarction, and a
    ``myocardial_infarction`` alarm raises while it
    is present. Any patient can develop it — there
    is no device to be on, so no bed is exempt — and
    which patient is affected is the event's target
    beds, not a patient flag. Once reperfusion
    therapy settles it the drift shrinks back toward
    zero at ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``aortic_dissection`` needs
    ``aortic_dissection`` (see
    :func:`validate_aortic_dissection`): an intimal
    tear splits the aortic wall and the false lumen
    expands for the window — so the respiratory rate
    climbs with the tearing pain, the saturation
    falls, the heart rate climbs to compensate as
    the systolic pressure falls, and the temperature
    climbs: their true vitals move by the configured
    ``drift`` rates per second while the dissection
    lasts, so the alarms, the NEWS2 score, trend
    alerts, and escalations all respond exactly as
    they would to a patient genuinely having an
    aortic dissection, and an ``aortic_dissection``
    alarm raises while it is present. Any patient
    can develop it — there is no device to be on,
    so no bed is exempt — and which patient is
    affected is the event's target beds, not a
    patient flag. Once impulse control and repair
    settle it the drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``carbon_monoxide_poisoning`` needs
    ``carbon_monoxide_poisoning`` (see
    :func:`validate_carbon_monoxide_poisoning`):
    carbon monoxide binds haemoglobin and starves
    the tissues for the window — so the heart and
    respiratory rates climb, the systolic and
    diastolic pressures fall, and the temperature
    climbs, while the saturation the pulse oximeter
    reports stays falsely reassuring: their true
    vitals move by the configured ``drift`` rates
    per second while the poisoning lasts, so the
    alarms, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they would
    to a patient genuinely poisoned — NEWS2
    under-scoring the oxygen component included —
    and a ``carbon_monoxide_poisoning`` alarm
    raises while it is present. Any patient can be
    poisoned — there is no device to be on, so no
    bed is exempt — and which patient is affected
    is the event's target beds, not a patient flag.
    Once removal from the source and high-flow
    oxygen settle it the drift shrinks back toward
    zero at ``recovery_rate`` per second, the
    patient stabilising on treatment.
    ``bacterial_meningitis`` needs
    ``bacterial_meningitis`` (see
    :func:`validate_bacterial_meningitis`):
    bacteria inflame the meninges for the window
    — so the temperature, heart rate, and
    respiratory rate climb, and the saturation
    and the systolic and diastolic pressures
    fall: their true vitals move by the
    configured ``drift`` rates per second while
    the meningitis lasts, so the alarms, the
    NEWS2 score, trend alerts, and escalations
    all respond exactly as they would to a
    patient genuinely developing meningitis, and
    a ``bacterial_meningitis`` alarm raises while
    it is present. Any patient can develop it —
    there is no device to be on, so no bed is
    exempt — and which patient is affected is
    the event's target beds, not a patient flag.
    Once antibiotics and supportive care settle
    it the drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``acute_pancreatitis`` needs
    ``acute_pancreatitis`` (see
    :func:`validate_acute_pancreatitis`):
    pancreatic enzymes inflame the pancreas for the window
    — so the temperature, heart rate, and
    respiratory rate climb, and the saturation
    and the systolic and diastolic pressures
    fall: their true vitals move by the
    configured ``drift`` rates per second while
    the pancreatitis lasts, so the alarms, the
    NEWS2 score, trend alerts, and escalations
    all respond exactly as they would to a
    patient genuinely developing pancreatitis, and
    a ``acute_pancreatitis`` alarm raises while
    it is present. Any patient can develop it —
    there is no device to be on, so no bed is
    exempt — and which patient is affected is
    the event's target beds, not a patient flag.
    Once fluids, analgesia and supportive care settle
    it the drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``acute_cholecystitis`` needs
    ``acute_cholecystitis`` (see
    :func:`validate_acute_cholecystitis`):
    an obstructed cystic duct inflames the gallbladder for the window
    — so the temperature, heart rate, and
    respiratory rate climb, and the saturation
    and the systolic and diastolic pressures
    fall: their true vitals move by the
    configured ``drift`` rates per second while
    the cholecystitis lasts, so the alarms, the
    NEWS2 score, trend alerts, and escalations
    all respond exactly as they would to a
    patient genuinely developing cholecystitis, and
    a ``acute_cholecystitis`` alarm raises while
    it is present. Any patient can develop it —
    there is no device to be on, so no bed is
    exempt — and which patient is affected is
    the event's target beds, not a patient flag.
    Once antibiotics, fluids and supportive care settle
    it the drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``acute_appendicitis`` needs
    ``acute_appendicitis`` (see
    :func:`validate_acute_appendicitis`):
    a blocked appendiceal lumen inflames the appendix for the window
    — so the temperature, heart rate, and
    respiratory rate climb, and the saturation
    and the systolic and diastolic pressures
    fall: their true vitals move by the
    configured ``drift`` rates per second while
    the appendicitis lasts, so the alarms, the
    NEWS2 score, trend alerts, and escalations
    all respond exactly as they would to a
    patient genuinely developing appendicitis, and
    an ``acute_appendicitis`` alarm raises while
    it is present. Any patient can develop it —
    there is no device to be on, so no bed is
    exempt — and which patient is affected is
    the event's target beds, not a patient flag.
    Once antibiotics, fluids and surgical care settle
    it the drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``acute_diverticulitis`` needs
    ``acute_diverticulitis`` (see
    :func:`validate_acute_diverticulitis`):
    infected colonic diverticula inflame the bowel
    wall for the window — so the temperature, heart
    rate, and respiratory rate climb, and the
    saturation and the systolic and diastolic
    pressures fall: their true vitals move by the
    configured ``drift`` rates per second while the
    diverticulitis lasts, so the alarms, the NEWS2
    score, trend alerts, and escalations all respond
    exactly as they would to a patient genuinely
    developing diverticulitis, and an
    ``acute_diverticulitis`` alarm raises while it is
    present. Any patient can develop it — there is
    no device to be on, so no bed is exempt — and
    which patient is affected is the event's target
    beds, not a patient flag. Once antibiotics,
    fluids and bowel rest settle it the drift
    shrinks back toward zero at ``recovery_rate``
    per second, the patient stabilising on
    treatment.
    ``pyelonephritis`` needs ``pyelonephritis``
    (see :func:`validate_pyelonephritis`):
    bacteria ascend the urinary tract and infect
    the kidney and renal pelvis for the window —
    so the temperature, heart rate, and
    respiratory rate climb, and the saturation
    and the systolic and diastolic pressures
    fall: their true vitals move by the
    configured ``drift`` rates per second while
    the pyelonephritis lasts, so the alarms, the
    NEWS2 score, trend alerts, and escalations
    all respond exactly as they would to a
    patient genuinely developing pyelonephritis,
    and a ``pyelonephritis`` alarm raises while
    it is present. Any patient can develop it —
    there is no device to be on, so no bed is
    exempt — and which patient is affected is
    the event's target beds, not a patient flag.
    Once antibiotics and fluids settle it the
    drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``acute_pneumonia`` needs ``acute_pneumonia``
    (see :func:`validate_acute_pneumonia`):
    infection consolidates lung tissue and
    impairs gas exchange for the window — so the
    respiratory rate, temperature, and heart
    rate climb, and the saturation and the
    systolic and diastolic pressures fall: their
    true vitals move by the configured ``drift``
    rates per second while the acute pneumonia
    lasts, so the alarms, the NEWS2 score, trend
    alerts, and escalations all respond exactly
    as they would to a patient genuinely
    developing acute pneumonia, and an
    ``acute_pneumonia`` alarm raises while it is
    present. Any patient can develop it — there
    is no device to be on, so no bed is exempt —
    and which patient is affected is the event's
    target beds, not a patient flag. Once
    antibiotics and oxygen settle it the drift
    shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``copd_exacerbation`` needs
    ``copd_exacerbation`` (see
    :func:`validate_copd_exacerbation`):
    inflamed, narrowed airways and air trapping
    worsen ventilation for the window — so the
    respiratory rate, heart rate, systolic and
    diastolic pressures, and temperature climb,
    and the saturation falls: their true vitals
    move by the configured ``drift`` rates per
    second while the COPD exacerbation lasts, so
    the alarms, the NEWS2 score, trend alerts,
    and escalations all respond exactly as they
    would to a patient genuinely having a COPD
    exacerbation, and a ``copd_exacerbation``
    alarm raises while it is present. Any patient
    can have it — there is no device to be on, so
    no bed is exempt — and which patient is
    affected is the event's target beds, not a
    patient flag. Once bronchodilators, steroids,
    and controlled oxygen settle it the drift
    shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``acute_heart_failure`` needs
    ``acute_heart_failure`` (see
    :func:`validate_acute_heart_failure`):
    a failing left ventricle floods the lungs with pulmonary oedema for the window — so the
    respiratory rate, heart rate, systolic and
    diastolic pressures, and temperature climb,
    and the saturation falls: their true vitals
    move by the configured ``drift`` rates per
    second while the acute heart failure lasts, so
    the alarms, the NEWS2 score, trend alerts,
    and escalations all respond exactly as they
    would to a patient genuinely in acute heart failure, and a ``acute_heart_failure``
    alarm raises while it is present. Any patient
    can have it — there is no device to be on, so
    no bed is exempt — and which patient is
    affected is the event's target beds, not a
    patient flag. Once diuretics, vasodilators, and oxygen settle it the drift
    shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``alcohol_withdrawal`` needs
    ``alcohol_withdrawal`` (see
    :func:`validate_alcohol_withdrawal`):
    abrupt abstinence unleashes a sympathetic surge for the window — so the
    heart rate, systolic and diastolic pressures,
    respiratory rate, and temperature climb, and
    the saturation slips: their true vitals
    move by the configured ``drift`` rates per
    second while the alcohol withdrawal lasts, so
    the alarms, the NEWS2 score, trend alerts,
    and escalations all respond exactly as they
    would to a patient genuinely in alcohol withdrawal, and a ``alcohol_withdrawal``
    alarm raises while it is present. Any patient
    can have it — there is no device to be on, so
    no bed is exempt — and which patient is
    affected is the event's target beds, not a
    patient flag. Once benzodiazepines and supportive care settle it the drift
    shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``bowel_obstruction`` needs
    ``bowel_obstruction`` (see
    :func:`validate_bowel_obstruction`):
    a blocked bowel traps fluid and gas for the window — so the
    heart rate, respiratory rate, and temperature
    climb, and the systolic and diastolic pressures
    and the saturation fall: their true vitals
    move by the configured ``drift`` rates per
    second while the bowel obstruction lasts, so
    the alarms, the NEWS2 score, trend alerts,
    and escalations all respond exactly as they
    would to a patient genuinely with a bowel obstruction, and a ``bowel_obstruction``
    alarm raises while it is present. Any patient
    can have it — there is no device to be on, so
    no bed is exempt — and which patient is
    affected is the event's target beds, not a
    patient flag. Once nasogastric decompression, IV fluids, and surgery settle it the drift
    shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``acute_kidney_injury`` needs
    ``acute_kidney_injury`` (see
    :func:`validate_acute_kidney_injury`):
    failing kidneys stop clearing fluid, acid, and
    potassium for the window — so the heart rate,
    respiratory rate, systolic and diastolic
    pressures, and temperature climb, and the
    saturation falls: their true vitals move by
    the configured ``drift`` rates per second while
    the acute kidney injury lasts, so the alarms,
    the NEWS2 score, trend alerts, and escalations
    all respond exactly as they would to a patient
    genuinely with acute kidney injury, and an
    ``acute_kidney_injury`` alarm raises while it
    is present. Any patient can develop it — there
    is no device to be on, so no bed is exempt —
    and which patient is affected is the event's
    target beds, not a patient flag. Once fluids,
    stopping nephrotoxic drugs, and treating the
    cause settle it the drift shrinks back toward
    zero at ``recovery_rate`` per second, the
    patient stabilising on treatment.
    ``acute_liver_failure`` needs
    ``acute_liver_failure`` (see
    :func:`validate_acute_liver_failure`):
    the failing liver stops clearing toxins,
    ammonia, and lactate for the window — so the heart rate,
    respiratory rate, systolic and diastolic
    pressures, and temperature climb, and the
    saturation falls: their true vitals move by
    the configured ``drift`` rates per second while
    the acute_liver_failure lasts, so the alarms,
    the NEWS2 score, trend alerts, and escalations
    all respond exactly as they would to a patient
    genuinely with acute_liver_failure, and a
    ``acute_liver_failure`` alarm raises while it
    is present. Any patient can develop it — there
    is no device to be on, so no bed is exempt —
    and which patient is affected is the event's
    target beds, not a patient flag. Once liver support,
    correcting electrolytes, and treating the
    cause settle it the drift shrinks back toward
    zero at ``recovery_rate`` per second, the
    patient stabilising on treatment.
    ``necrotizing_fasciitis`` needs
    ``necrotizing_fasciitis`` (see
    :func:`validate_necrotizing_fasciitis`):
    infection destroys fascia and soft
    tissue and releases toxins for the window — so the heart rate,
    respiratory rate, and temperature climb, and the
    systolic and diastolic pressures and saturation fall: their true vitals move by
    the configured ``drift`` rates per second while
    the necrotizing_fasciitis lasts, so the alarms,
    the NEWS2 score, trend alerts, and escalations
    all respond exactly as they would to a patient
    genuinely with necrotizing_fasciitis, and a
    ``necrotizing_fasciitis`` alarm raises while it
    is present. Any patient can develop it — there
    is no device to be on, so no bed is exempt —
    and which patient is affected is the event's
    target beds, not a patient flag. Once urgent surgical
    debridement, broad-spectrum antibiotics, and fluids
    settle it the drift shrinks back toward
    zero at ``recovery_rate`` per second, the
    patient stabilising on treatment.
    ``toxic_shock_syndrome`` needs
    ``toxic_shock_syndrome`` (see
    :func:`validate_toxic_shock_syndrome`):
    toxins flood the patient's whole
    circulation and dilate vessels for the window — so the heart rate,
    respiratory rate, and temperature climb, and the
    systolic and diastolic pressures and saturation fall: their true vitals move by
    the configured ``drift`` rates per second while
    the toxic_shock_syndrome lasts, so the alarms,
    the NEWS2 score, trend alerts, and escalations
    all respond exactly as they would to a patient
    genuinely with toxic_shock_syndrome, and a
    ``toxic_shock_syndrome`` alarm raises while it
    is present. Any patient can develop it — there
    is no device to be on, so no bed is exempt —
    and which patient is affected is the event's
    target beds, not a patient flag. Once source control,
    clindamycin, antibiotics, fluids, and vasopressors
    settle it the drift shrinks back toward
    zero at ``recovery_rate`` per second, the
    patient stabilising on treatment.
    ``myxedema_coma`` needs
    ``myxedema_coma`` (see
    :func:`validate_myxedema_coma`):
    severe hypothyroidism slows the patient's
    metabolism and blunts ventilatory drive for
    the window — so the heart rate, respiratory
    rate, temperature, systolic and diastolic
    pressures, and saturation all fall: their
    true vitals move by the configured
    ``drift`` rates per second while the
    myxedema_coma lasts, so the alarms, the
    NEWS2 score, trend alerts, and escalations
    all respond exactly as they would to a
    patient genuinely with myxedema_coma, and a
    ``myxedema_coma`` alarm raises while it is
    present. Any patient can develop it — there
    is no device to be on, so no bed is exempt —
    and which patient is affected is the event's
    target beds, not a patient flag. Once
    levothyroxine, hydrocortisone, passive
    rewarming, and ventilatory support settle
    it the drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``acute_respiratory_distress_syndrome`` needs
    ``acute_respiratory_distress_syndrome`` (see
    :func:`validate_acute_respiratory_distress_syndrome`):
    inflamed, fluid-filled alveoli impair the
    patient's gas exchange for the window — so
    the respiratory rate, heart rate, and
    temperature climb while the saturation and
    systolic and diastolic pressures fall:
    their true vitals move by the configured
    ``drift`` rates per second while the
    acute_respiratory_distress_syndrome lasts, so the
    alarms, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they
    would to a patient genuinely with
    acute_respiratory_distress_syndrome, and a
    ``acute_respiratory_distress_syndrome`` alarm raises
    while it is present. Any patient can
    develop it — there is no device to be on,
    so no bed is exempt — and which patient is
    affected is the event's target beds, not a
    patient flag. Once lung-protective
    ventilation, PEEP, prone positioning, and
    treating the underlying cause settle it
    the drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``hypertensive_emergency`` needs
    ``hypertensive_emergency`` (see
    :func:`validate_hypertensive_emergency`):
    blood pressure surges past the limits of
    autoregulation for the window — so
    the systolic and diastolic pressures,
    heart rate, respiratory rate, and
    temperature climb and saturation falls:
    their true vitals move by the configured
    ``drift`` rates per second while the
    hypertensive_emergency lasts, so the
    alarms, the NEWS2 score, trend alerts, and
    escalations all respond exactly as they
    would to a patient genuinely with
    hypertensive_emergency, and a
    ``hypertensive_emergency`` alarm raises
    while it is present. Any patient can
    develop it — there is no device to be on,
    so no bed is exempt — and which patient is
    affected is the event's target beds, not a
    patient flag. Once a controlled IV
    antihypertensive infusion, arterial-line
    monitoring, and treating the cause settle it
    the drift shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``neuroleptic_malignant_syndrome`` needs
    ``neuroleptic_malignant_syndrome`` (see
    :func:`validate_neuroleptic_malignant_syndrome`):
    dopamine blockade sets off lead-pipe
    rigidity and autonomic instability for
    the window — so the temperature, heart
    rate, respiratory rate, and systolic and
    diastolic pressures climb and saturation
    falls: their true vitals move by the
    configured ``drift`` rates per second
    while the neuroleptic_malignant_syndrome
    lasts, so the alarms, the NEWS2 score,
    trend alerts, and escalations all respond
    exactly as they would to a patient
    genuinely with
    neuroleptic_malignant_syndrome, and a
    ``neuroleptic_malignant_syndrome`` alarm
    raises while it is present. Any patient
    can develop it — there is no device to be
    on, so no bed is exempt — and which
    patient is affected is the event's target
    beds, not a patient flag. Once stopping
    the dopamine antagonist,
    benzodiazepines, active cooling, and
    supportive care settle it the drift
    shrinks back toward zero at
    ``recovery_rate`` per second, the patient
    stabilising on treatment.
    ``acute_mesenteric_ischemia`` needs
    ``acute_mesenteric_ischemia`` (see
    :func:`validate_acute_mesenteric_ischemia`):
    a mesenteric arterial occlusion
    starves the bowel of blood for the
    window — so the heart rate,
    respiratory rate, and temperature
    climb and the systolic and diastolic
    pressures and saturation fall: their
    true vitals move by the configured
    ``drift`` rates per second while the
    acute_mesenteric_ischemia lasts, so the
    alarms, the NEWS2 score, trend
    alerts, and escalations all respond
    exactly as they would to a patient
    genuinely with
    acute_mesenteric_ischemia, and a
    ``acute_mesenteric_ischemia`` alarm raises
    while it is present. Any patient can
    develop it — there is no device to be
    on, so no bed is exempt — and which
    patient is affected is the event's
    target beds, not a patient flag. Once
    anticoagulation, IV fluids,
    broad-spectrum antibiotics, and urgent
    revascularisation restore perfusion
    the drift shrinks back toward zero at
    ``recovery_rate`` per second, the
    patient stabilising on treatment.
    ``acute_cholangitis`` needs
    ``acute_cholangitis`` (see
    :func:`validate_acute_cholangitis`):
    an infected bile-duct blockage
    traps infected bile under pressure for the
    window — so the heart rate,
    respiratory rate, and temperature
    climb and the systolic and diastolic
    pressures and saturation fall: their
    true vitals move by the configured
    ``drift`` rates per second while the
    acute_cholangitis lasts, so the
    alarms, the NEWS2 score, trend
    alerts, and escalations all respond
    exactly as they would to a patient
    genuinely with
    acute_cholangitis, and a
    ``acute_cholangitis`` alarm raises
    while it is present. Any patient can
    develop it — there is no device to be
    on, so no bed is exempt — and which
    patient is affected is the event's
    target beds, not a patient flag. Once
    IV fluids,
    broad-spectrum antibiotics, and
    urgent biliary drainage relieve the obstruction
    the drift shrinks back toward zero at
    ``recovery_rate`` per second, the
    patient stabilising on treatment.
    ``hemolytic_transfusion_reaction`` needs
    ``hemolytic_transfusion_reaction`` (see
    :func:`validate_hemolytic_transfusion_reaction`):
    an incompatible transfusion
    destroys transfused red cells for the
    window — so the heart rate,
    respiratory rate, and temperature
    climb and the systolic and diastolic
    pressures and saturation fall: their
    true vitals move by the configured
    ``drift`` rates per second while the
    hemolytic_transfusion_reaction lasts, so the
    alarms, the NEWS2 score, trend
    alerts, and escalations all respond
    exactly as they would to a patient
    genuinely with
    hemolytic_transfusion_reaction, and a
    ``hemolytic_transfusion_reaction`` alarm raises
    while it is present. Any patient can
    develop it — there is no device to be
    on, so no bed is exempt — and which
    patient is affected is the event's
    target beds, not a patient flag. Once
    stopping the transfusion,
    IV fluids, and
    supportive care halt the hemolysis
    the drift shrinks back toward zero at
    ``recovery_rate`` per second, the
    patient stabilising on treatment.
    ``rhabdomyolysis`` needs
    ``rhabdomyolysis`` (see
    :func:`validate_rhabdomyolysis`):
    broken-down muscle releases myoglobin,
    potassium, and acid for the window — so the heart rate,
    respiratory rate, systolic and diastolic
    pressures, and temperature climb, and the
    saturation falls: their true vitals move by
    the configured ``drift`` rates per second while
    the rhabdomyolysis lasts, so the alarms,
    the NEWS2 score, trend alerts, and escalations
    all respond exactly as they would to a patient
    genuinely with rhabdomyolysis, and a
    ``rhabdomyolysis`` alarm raises while it
    is present. Any patient can develop it — there
    is no device to be on, so no bed is exempt —
    and which patient is affected is the event's
    target beds, not a patient flag. Once aggressive IV fluids,
    correcting electrolytes, and treating the
    cause settle it the drift shrinks back toward
    zero at ``recovery_rate`` per second, the
    patient stabilising on treatment.
    """

    def __init__(self, type, at, duration=None, bed=None, beds=None, med=None, drift=None, shortage=None, reason=None, oxygen=None, power=None, network=None, medication=None, pump=None, lab=None, ventilator=None, dialysis=None, cardiac_arrest=None, sepsis=None, anaphylaxis=None, hemorrhage=None, cold_exposure=None, heat_exposure=None, smoke_inhalation=None, opioid_overdose=None, pulmonary_embolism=None, stroke=None, hypoglycemia=None, hyperkalemia=None, status_epilepticus=None, diabetic_ketoacidosis=None, thyroid_storm=None, malignant_hyperthermia=None, tension_pneumothorax=None, adrenal_crisis=None, cardiogenic_shock=None, pericardial_tamponade=None, asthma_exacerbation=None, serotonin_syndrome=None, myocardial_infarction=None, aortic_dissection=None, carbon_monoxide_poisoning=None, bacterial_meningitis=None, acute_pancreatitis=None, acute_cholecystitis=None, acute_appendicitis=None, acute_diverticulitis=None, pyelonephritis=None, acute_pneumonia=None, copd_exacerbation=None, acute_heart_failure=None, alcohol_withdrawal=None, bowel_obstruction=None, acute_kidney_injury=None, rhabdomyolysis=None, acute_liver_failure=None, necrotizing_fasciitis=None, toxic_shock_syndrome=None, myxedema_coma=None, acute_respiratory_distress_syndrome=None, hypertensive_emergency=None, neuroleptic_malignant_syndrome=None, acute_mesenteric_ischemia=None, acute_cholangitis=None, hemolytic_transfusion_reaction=None):
        if type not in VALID_TYPES:
            raise ValueError("unknown chaos type: %r" % type)
        if type == "stockout":
            if not isinstance(med, str) or not med.strip():
                raise ValueError("stockout needs a medication name, got %r" % (med,))
        if type == "medication_stockout":
            medication = validate_medication_stockout(medication)
            med = medication["med"]
        if type == "pump_failure":
            pump = validate_pump(pump)
        if type == "lab_delay":
            lab = validate_lab_delay(lab)
        if type == "ventilator_failure":
            ventilator = validate_ventilator(ventilator)
        if type == "dialysis_failure":
            dialysis = validate_dialysis(dialysis)
        if type == "cardiac_arrest":
            cardiac_arrest = validate_cardiac_arrest(cardiac_arrest)
        if type == "sepsis":
            sepsis = validate_sepsis(sepsis)
        if type == "anaphylaxis":
            anaphylaxis = validate_anaphylaxis(anaphylaxis)
        if type == "hemorrhage":
            hemorrhage = validate_hemorrhage(hemorrhage)
        if type == "cold_exposure":
            cold_exposure = validate_cold_exposure(cold_exposure)
        if type == "heat_exposure":
            heat_exposure = validate_heat_exposure(heat_exposure)
        if type == "smoke_inhalation":
            smoke_inhalation = validate_smoke_inhalation(smoke_inhalation)
        if type == "opioid_overdose":
            opioid_overdose = validate_opioid_overdose(opioid_overdose)
        if type == "pulmonary_embolism":
            pulmonary_embolism = validate_pulmonary_embolism(
                pulmonary_embolism
            )
        if type == "stroke":
            stroke = validate_stroke(stroke)
        if type == "hypoglycemia":
            hypoglycemia = validate_hypoglycemia(hypoglycemia)
        if type == "hyperkalemia":
            hyperkalemia = validate_hyperkalemia(hyperkalemia)
        if type == "status_epilepticus":
            status_epilepticus = validate_status_epilepticus(
                status_epilepticus
            )
        if type == "diabetic_ketoacidosis":
            diabetic_ketoacidosis = (
                validate_diabetic_ketoacidosis(
                    diabetic_ketoacidosis
                )
            )
        if type == "thyroid_storm":
            thyroid_storm = validate_thyroid_storm(
                thyroid_storm
            )
        if type == "malignant_hyperthermia":
            malignant_hyperthermia = (
                validate_malignant_hyperthermia(
                    malignant_hyperthermia
                )
            )
        if type == "tension_pneumothorax":
            tension_pneumothorax = (
                validate_tension_pneumothorax(
                    tension_pneumothorax
                )
            )
        if type == "adrenal_crisis":
            adrenal_crisis = (
                validate_adrenal_crisis(
                    adrenal_crisis
                )
            )
        if type == "cardiogenic_shock":
            cardiogenic_shock = (
                validate_cardiogenic_shock(
                    cardiogenic_shock
                )
            )
        if type == "pericardial_tamponade":
            pericardial_tamponade = (
                validate_pericardial_tamponade(
                    pericardial_tamponade
                )
            )
        if type == "asthma_exacerbation":
            asthma_exacerbation = (
                validate_asthma_exacerbation(
                    asthma_exacerbation
                )
            )
        if type == "serotonin_syndrome":
            serotonin_syndrome = (
                validate_serotonin_syndrome(
                    serotonin_syndrome
                )
            )
        if type == "myocardial_infarction":
            myocardial_infarction = (
                validate_myocardial_infarction(
                    myocardial_infarction
                )
            )
        if type == "aortic_dissection":
            aortic_dissection = (
                validate_aortic_dissection(
                    aortic_dissection
                )
            )
        if type == "carbon_monoxide_poisoning":
            carbon_monoxide_poisoning = (
                validate_carbon_monoxide_poisoning(
                    carbon_monoxide_poisoning
                )
            )
        if type == "bacterial_meningitis":
            bacterial_meningitis = (
                validate_bacterial_meningitis(
                    bacterial_meningitis
                )
            )
        if type == "acute_pancreatitis":
            acute_pancreatitis = (
                validate_acute_pancreatitis(
                    acute_pancreatitis
                )
            )
        if type == "acute_cholecystitis":
            acute_cholecystitis = (
                validate_acute_cholecystitis(
                    acute_cholecystitis
                )
            )
        if type == "acute_appendicitis":
            acute_appendicitis = (
                validate_acute_appendicitis(
                    acute_appendicitis
                )
            )
        if type == "acute_diverticulitis":
            acute_diverticulitis = (
                validate_acute_diverticulitis(
                    acute_diverticulitis
                )
            )
        if type == "pyelonephritis":
            pyelonephritis = (
                validate_pyelonephritis(
                    pyelonephritis
                )
            )
        if type == "acute_pneumonia":
            acute_pneumonia = (
                validate_acute_pneumonia(
                    acute_pneumonia
                )
            )
        if type == "copd_exacerbation":
            copd_exacerbation = (
                validate_copd_exacerbation(
                    copd_exacerbation
                )
            )
        if type == "acute_heart_failure":
            acute_heart_failure = (
                validate_acute_heart_failure(
                    acute_heart_failure
                )
            )
        if type == "alcohol_withdrawal":
            alcohol_withdrawal = (
                validate_alcohol_withdrawal(
                    alcohol_withdrawal
                )
            )
        if type == "bowel_obstruction":
            bowel_obstruction = (
                validate_bowel_obstruction(
                    bowel_obstruction
                )
            )
        if type == "acute_kidney_injury":
            acute_kidney_injury = (
                validate_acute_kidney_injury(
                    acute_kidney_injury
                )
            )
        if type == "acute_liver_failure":
            acute_liver_failure = (
                validate_acute_liver_failure(
                    acute_liver_failure
                )
            )
        if type == "necrotizing_fasciitis":
            necrotizing_fasciitis = (
                validate_necrotizing_fasciitis(
                    necrotizing_fasciitis
                )
            )
        if type == "toxic_shock_syndrome":
            toxic_shock_syndrome = (
                validate_toxic_shock_syndrome(
                    toxic_shock_syndrome
                )
            )
        if type == "myxedema_coma":
            myxedema_coma = (
                validate_myxedema_coma(
                    myxedema_coma
                )
            )
        if type == "acute_respiratory_distress_syndrome":
            acute_respiratory_distress_syndrome = (
                validate_acute_respiratory_distress_syndrome(
                    acute_respiratory_distress_syndrome
                )
            )
        if type == "hypertensive_emergency":
            hypertensive_emergency = (
                validate_hypertensive_emergency(
                    hypertensive_emergency
                )
            )
        if type == "neuroleptic_malignant_syndrome":
            neuroleptic_malignant_syndrome = (
                validate_neuroleptic_malignant_syndrome(
                    neuroleptic_malignant_syndrome
                )
            )
        if type == "acute_mesenteric_ischemia":
            acute_mesenteric_ischemia = (
                validate_acute_mesenteric_ischemia(
                    acute_mesenteric_ischemia
                )
            )
        if type == "acute_cholangitis":
            acute_cholangitis = (
                validate_acute_cholangitis(
                    acute_cholangitis
                )
            )
        if type == "hemolytic_transfusion_reaction":
            hemolytic_transfusion_reaction = (
                validate_hemolytic_transfusion_reaction(
                    hemolytic_transfusion_reaction
                )
            )
        if type == "rhabdomyolysis":
            rhabdomyolysis = (
                validate_rhabdomyolysis(
                    rhabdomyolysis
                )
            )
        if type == "sensor_drift":
            drift = validate_drift(drift)
        if type == "staff_shortage":
            shortage = validate_shortage(shortage)
        if type == "bed_blocker":
            reason = validate_block_reason(reason)
        if type == "oxygen_outage":
            oxygen = validate_oxygen_outage(oxygen)
        if type == "power_outage":
            power = validate_power(power)
        if type == "network_outage":
            network = validate_network(network)
        if type == "discharge":
            duration = 0 if duration is None else duration
            if duration < 0:
                raise ValueError("chaos duration must be >= 0")
        elif duration is None or duration <= 0:
            raise ValueError("chaos duration must be > 0")
        if at < 0:
            raise ValueError("chaos start time must be >= 0")
        self.type = type
        self.at = float(at)
        self.duration = float(duration)
        self.bed = bed
        self.beds = list(beds) if beds is not None else None
        self.med = med.strip().lower() if isinstance(med, str) else None
        self.drift = drift
        self.shortage = shortage
        self.reason = reason
        self.oxygen = oxygen
        self.power = power
        self.network = network
        self.medication = medication
        self.pump = pump
        self.lab = lab
        self.ventilator = ventilator
        self.dialysis = dialysis
        self.cardiac_arrest = cardiac_arrest
        self.sepsis = sepsis
        self.anaphylaxis = anaphylaxis
        self.hemorrhage = hemorrhage
        self.cold_exposure = cold_exposure
        self.heat_exposure = heat_exposure
        self.smoke_inhalation = smoke_inhalation
        self.opioid_overdose = opioid_overdose
        self.pulmonary_embolism = pulmonary_embolism
        self.stroke = stroke
        self.hypoglycemia = hypoglycemia
        self.hyperkalemia = hyperkalemia
        self.status_epilepticus = status_epilepticus
        self.diabetic_ketoacidosis = diabetic_ketoacidosis
        self.thyroid_storm = thyroid_storm
        self.malignant_hyperthermia = malignant_hyperthermia
        self.tension_pneumothorax = tension_pneumothorax
        self.adrenal_crisis = adrenal_crisis
        self.cardiogenic_shock = cardiogenic_shock
        self.pericardial_tamponade = pericardial_tamponade
        self.asthma_exacerbation = asthma_exacerbation
        self.myocardial_infarction = myocardial_infarction
        self.aortic_dissection = aortic_dissection
        self.carbon_monoxide_poisoning = carbon_monoxide_poisoning
        self.bacterial_meningitis = bacterial_meningitis
        self.acute_pancreatitis = acute_pancreatitis
        self.acute_appendicitis = acute_appendicitis
        self.acute_diverticulitis = acute_diverticulitis
        self.pyelonephritis = pyelonephritis
        self.acute_pneumonia = acute_pneumonia
        self.copd_exacerbation = copd_exacerbation
        self.acute_heart_failure = acute_heart_failure
        self.alcohol_withdrawal = alcohol_withdrawal
        self.bowel_obstruction = bowel_obstruction
        self.acute_kidney_injury = acute_kidney_injury
        self.acute_liver_failure = acute_liver_failure
        self.necrotizing_fasciitis = necrotizing_fasciitis
        self.toxic_shock_syndrome = toxic_shock_syndrome
        self.myxedema_coma = myxedema_coma
        self.acute_respiratory_distress_syndrome = acute_respiratory_distress_syndrome
        self.hypertensive_emergency = hypertensive_emergency
        self.neuroleptic_malignant_syndrome = neuroleptic_malignant_syndrome
        self.acute_mesenteric_ischemia = acute_mesenteric_ischemia
        self.acute_cholangitis = acute_cholangitis
        self.hemolytic_transfusion_reaction = hemolytic_transfusion_reaction
        self.rhabdomyolysis = rhabdomyolysis
        self.acute_cholecystitis = acute_cholecystitis
        self.serotonin_syndrome = serotonin_syndrome

    @property
    def end(self):
        return self.at + self.duration

    def active(self, now):
        return self.at <= now < self.end

    def targets(self, ward):
        """Bed indexes this event applies to (all beds if unspecified)."""
        if self.beds is not None:
            return self.beds
        if self.bed is not None:
            return [self.bed]
        return list(range(len(ward.monitors)))


class ChaosEngine:
    """Applies active chaos events to a ward each tick."""

    def __init__(self, events):
        self.events = list(events)
        # Discharge events fire once, when their time is reached.
        self._discharged = set()
        # Oxygen-outage events fire their start hook once, on the
        # first tick inside the window, and their end hook once,
        # on the first tick after it.
        self._oxygen_started = set()
        self._oxygen_ended = set()
        # Power-outage events fire their start hook once, on the
        # first tick inside the window, and their end hook once,
        # on the first tick after it — a second outage on the
        # same beds is a new event, so it fires again.
        self._power_started = set()
        self._power_ended = set()
        # Sensor-drift events fire their start hook once, on the
        # first tick inside the window, and their end hook once,
        # on the first tick after it — a second drift on the
        # same beds is a new event, so it fires again.
        self._sensor_drift_started = set()
        self._sensor_drift_ended = set()
        # Bed-blocker events fire their start hook once, on the
        # first tick inside the window, and their end hook once,
        # on the first tick after it — a second block on the
        # same bed is a new event, so it fires again.
        self._bed_blocker_started = set()
        self._bed_blocker_ended = set()
        # Network-outage events fire their start hook once, on
        # the first tick inside the window, and their end hook
        # once, on the first tick after it — a second outage on
        # the same beds is a new event, so it fires again.
        self._network_started = set()
        self._network_ended = set()
        # Medication-stockout events fire their start hook once,
        # on the first tick inside the window, and their end hook
        # once, on the first tick after it — a second stockout
        # on the same beds is a new event, so it fires again.
        self._medication_stockout_started = set()
        self._medication_stockout_ended = set()
        # Pump-failure events fire their start hook once, on the
        # first tick inside the window, and their end hook once,
        # on the first tick after it — a second failure on the
        # same beds is a new event, so it fires again.
        self._pump_failure_started = set()
        self._pump_failure_ended = set()
        # Lab-delay events fire their start hook once, on the
        # first tick inside the window, and their end hook once,
        # on the first tick after it — a second slow lab on the
        # same beds is a new event, so it fires again.
        self._lab_delay_started = set()
        self._lab_delay_ended = set()
        # Ventilator-failure events fire their start hook once,
        # on the first tick inside the window, and their end
        # hook once, on the first tick after it — a second
        # failure on the same beds is a new event, so it fires
        # again.
        self._ventilator_failure_started = set()
        self._ventilator_failure_ended = set()
        # Dialysis-failure events fire their start hook once,
        # on the first tick inside the window, and their end
        # hook once, on the first tick after it — a second
        # failure on the same beds is a new event, so it fires
        # again.
        self._dialysis_failure_started = set()
        self._dialysis_failure_ended = set()
        # Cardiac-arrest events fire their start hook once, on
        # the first tick inside the window, and their end hook
        # once, on the first tick after it — a second arrest
        # on the same beds is a new event, so it fires again.
        self._cardiac_arrest_started = set()
        self._cardiac_arrest_ended = set()
        # Staff-shortage events fire their start hook once, on
        # the first tick inside the window, and their end hook
        # once, on the first tick after it — a second sick call
        # is a new event, so it fires again.
        self._staff_shortage_started = set()
        self._staff_shortage_ended = set()
        # Partition events fire their start hook once, on the
        # first tick inside the window, and their end hook
        # once, on the first tick after it — a second partition
        # is a new event, so it fires again.
        self._partition_started = set()
        self._partition_ended = set()
        # Dropout events fire their start hook once, on the
        # first tick inside the window, and their end hook
        # once, on the first tick after it — a second dropout
        # on the same beds is a new event, so it fires again.
        self._dropout_started = set()
        self._dropout_ended = set()
        # Stale events fire their start hook once, on the
        # first tick inside the window, and their end hook
        # once, on the first tick after it — a second stale
        # window on the same beds is a new event, so it fires
        # again.
        self._stale_started = set()
        self._stale_ended = set()
        # Sepsis events fire their start hook once, on the
        # first tick inside the window, and their end hook
        # once, on the first tick after it — a second sepsis
        # window on the same beds is a new event, so it fires
        # again.
        self._sepsis_started = set()
        self._sepsis_ended = set()
        # Anaphylaxis events fire their start hook once, on
        # the first tick inside the window, and their end
        # hook once, on the first tick after it — a second
        # anaphylaxis window on the same beds is a new
        # event, so it fires again.
        self._anaphylaxis_started = set()
        self._anaphylaxis_ended = set()
        # Hemorrhage events fire their start hook once, on
        # the first tick inside the window, and their end
        # hook once, on the first tick after it — a second
        # hemorrhage window on the same beds is a new
        # event, so it fires again.
        self._hemorrhage_started = set()
        self._hemorrhage_ended = set()
        # Cold-exposure events fire their start hook once, on
        # the first tick inside the window, and their end
        # hook once, on the first tick after it — a second
        # cold-exposure window on the same beds is a new
        # event, so it fires again.
        self._cold_exposure_started = set()
        self._cold_exposure_ended = set()
        # Heat-exposure events fire their start hook once, on
        # the first tick inside the window, and their end
        # hook once, on the first tick after it — a second
        # heat-exposure window on the same beds is a new
        # event, so it fires again.
        self._heat_exposure_started = set()
        self._heat_exposure_ended = set()
        # Smoke-inhalation events fire their start hook
        # once, on the first tick inside the window, and
        # their end hook once, on the first tick after it
        # — a second smoke-inhalation window on the same
        # beds is a new event, so it fires again.
        self._smoke_inhalation_started = set()
        self._smoke_inhalation_ended = set()
        # Opioid-overdose events fire their start hook
        # once, on the first tick inside the window, and
        # their end hook once, on the first tick after it
        # — a second opioid-overdose window on the same
        # beds is a new event, so it fires again.
        self._opioid_overdose_started = set()
        self._opioid_overdose_ended = set()
        # Pulmonary-embolism events fire their start hook
        # once, on the first tick inside the window, and
        # their end hook once, on the first tick after it
        # — a second pulmonary-embolism window on the same
        # beds is a new event, so it fires again.
        self._pulmonary_embolism_started = set()
        self._pulmonary_embolism_ended = set()
        # Stroke events fire their start hook once, on
        # the first tick inside the window, and their
        # end hook once, on the first tick after it
        # — a second stroke window on the same beds is
        # a new event, so it fires again.
        self._stroke_started = set()
        self._stroke_ended = set()
        # Hypoglycemia events fire their start hook
        # once, on the first tick inside the window,
        # and their end hook once, on the first tick
        # after it — a second hypoglycemia window on
        # the same beds is a new event, so it fires
        # again.
        self._hypoglycemia_started = set()
        self._hypoglycemia_ended = set()
        # Hyperkalemia events fire their start hook
        # once, on the first tick inside the window,
        # and their end hook once, on the first tick
        # after it — a second hyperkalemia window on
        # the same beds is a new event, so it fires
        # again.
        self._hyperkalemia_started = set()
        self._hyperkalemia_ended = set()
        # Status-epilepticus events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the
        # first tick after it — a second status
        # epilepticus window on the same beds is a
        # new event, so it fires again.
        self._status_epilepticus_started = set()
        self._status_epilepticus_ended = set()
        # Diabetic-ketoacidosis events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the
        # first tick after it — a second diabetic
        # ketoacidosis window on the same beds is a
        # new event, so it fires again.
        self._diabetic_ketoacidosis_started = set()
        self._diabetic_ketoacidosis_ended = set()
        # Thyroid-storm events fire their start hook
        # once, on the first tick inside the window,
        # and their end hook once, on the first tick
        # after it — a second thyroid storm window on
        # the same beds is a new event, so it fires
        # again.
        self._thyroid_storm_started = set()
        self._thyroid_storm_ended = set()
        # Malignant-hyperthermia events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the first
        # tick after it — a second malignant
        # hyperthermia window on the same beds is a new
        # event, so it fires again.
        self._malignant_hyperthermia_started = set()
        self._malignant_hyperthermia_ended = set()
        # Tension-pneumothorax events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the first
        # tick after it — a second tension
        # pneumothorax window on the same beds is a new
        # event, so it fires again.
        self._tension_pneumothorax_started = set()
        self._tension_pneumothorax_ended = set()
        # Adrenal-crisis events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the first
        # tick after it — a second adrenal
        # crisis window on the same beds is a new
        # event, so it fires again.
        self._adrenal_crisis_started = set()
        self._adrenal_crisis_ended = set()
        # Cardiogenic-shock events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the first
        # tick after it — a second cardiogenic
        # shock window on the same beds is a new
        # event, so it fires again.
        self._cardiogenic_shock_started = set()
        self._cardiogenic_shock_ended = set()
        # Pericardial-tamponade events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the first
        # tick after it — a second pericardial
        # tamponade window on the same beds is a new
        # event, so it fires again.
        self._pericardial_tamponade_started = set()
        self._pericardial_tamponade_ended = set()
        # Asthma-exacerbation events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the first
        # tick after it — a second asthma
        # exacerbation window on the same beds is a new
        # event, so it fires again.
        self._asthma_exacerbation_started = set()
        self._asthma_exacerbation_ended = set()
        # Serotonin-syndrome events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the first
        # tick after it — a second serotonin
        # syndrome window on the same beds is a new
        # event, so it fires again.
        self._serotonin_syndrome_started = set()
        self._serotonin_syndrome_ended = set()
        # Myocardial-infarction events fire their
        # start hook once, on the first tick inside
        # the window, and their end hook once, on
        # the first tick after it — a second
        # myocardial infarction window on the same
        # beds is a new event, so it fires again.
        self._myocardial_infarction_started = set()
        self._myocardial_infarction_ended = set()
        # Aortic-dissection events fire their
        # start hook once, on the first tick inside
        # the window, and their end hook once, on
        # the first tick after it — a second
        # aortic dissection window on the same
        # beds is a new event, so it fires again.
        self._aortic_dissection_started = set()
        self._aortic_dissection_ended = set()
        # Carbon-monoxide-poisoning events fire
        # their start hook once, on the first tick
        # inside the window, and their end hook
        # once, on the first tick after it — a
        # second carbon monoxide poisoning window
        # on the same beds is a new event, so it
        # fires again.
        self._carbon_monoxide_poisoning_started = set()
        self._carbon_monoxide_poisoning_ended = set()
        # Bacterial-meningitis events fire their
        # start hook once, on the first tick
        # inside the window, and their end hook
        # once, on the first tick after it — a
        # second bacterial meningitis window on
        # the same beds is a new event, so it
        # fires again.
        self._bacterial_meningitis_started = set()
        self._bacterial_meningitis_ended = set()
        # Acute-pancreatitis events fire their
        # start hook once, on the first tick
        # inside the window, and their end hook
        # once, on the first tick after it — a
        # second acute pancreatitis window on
        # the same beds is a new event, so it
        # fires again.
        self._acute_pancreatitis_started = set()
        self._acute_pancreatitis_ended = set()
        # Acute-cholecystitis events fire their
        # start hook once, on the first tick
        # inside the window, and their end hook
        # once, on the first tick after it — a
        # second acute cholecystitis window on
        # the same beds is a new event, so it
        # fires again.
        self._acute_cholecystitis_started = set()
        self._acute_cholecystitis_ended = set()
        # Acute-appendicitis events fire their
        # start hook once, on the first tick
        # inside the window, and their end hook
        # once, on the first tick after it — a
        # second acute appendicitis window on
        # the same beds is a new event, so it
        # fires again.
        self._acute_appendicitis_started = set()
        self._acute_appendicitis_ended = set()
        # Acute-diverticulitis events fire their
        # start hook once, on the first tick
        # inside the window, and their end hook
        # once, on the first tick after it — a
        # second acute diverticulitis window on
        # the same beds is a new event, so it
        # fires again.
        self._acute_diverticulitis_started = set()
        self._acute_diverticulitis_ended = set()
        # Pyelonephritis events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the
        # first tick after it — a second
        # pyelonephritis window on the same beds
        # is a new event, so it fires again.
        self._pyelonephritis_started = set()
        self._pyelonephritis_ended = set()
        # Acute-pneumonia events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the
        # first tick after it — a second acute
        # pneumonia window on the same beds is a
        # new event, so it fires again.
        self._acute_pneumonia_started = set()
        self._acute_pneumonia_ended = set()
        # COPD-exacerbation events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the
        # first tick after it — a second COPD
        # exacerbation window on the same beds is a
        # new event, so it fires again.
        self._copd_exacerbation_started = set()
        self._copd_exacerbation_ended = set()
        # Acute-heart-failure events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the
        # first tick after it — a second acute
        # heart failure window on the same beds is a
        # new event, so it fires again.
        self._acute_heart_failure_started = set()
        self._acute_heart_failure_ended = set()
        # Alcohol-withdrawal events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the
        # first tick after it — a second alcohol
        # withdrawal window on the same beds is a
        # new event, so it fires again.
        self._alcohol_withdrawal_started = set()
        self._alcohol_withdrawal_ended = set()
        # Bowel-obstruction events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the
        # first tick after it — a second bowel
        # obstruction window on the same beds is a
        # new event, so it fires again.
        self._bowel_obstruction_started = set()
        self._bowel_obstruction_ended = set()
        # Acute-kidney-injury events fire their
        # start hook once, on the first tick
        # inside the window, and their end hook
        # once, on the first tick after it — a
        # second acute kidney injury window on
        # the same beds is a new event, so it
        # fires again.
        self._acute_kidney_injury_started = set()
        self._acute_kidney_injury_ended = set()
        # Rhabdomyolysis events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the
        # first tick after it — a second
        # rhabdomyolysis window on the same beds
        # is a new event, so it fires again.
        self._rhabdomyolysis_started = set()
        self._rhabdomyolysis_ended = set()
        # Acute-liver-failure events fire their
        # start hook once, on the first tick
        # inside the window, and their end hook
        # once, on the first tick after it — a
        # second acute liver failure window on
        # the same beds is a new event, so it
        # fires again.
        self._acute_liver_failure_started = set()
        self._acute_liver_failure_ended = set()
        # Necrotizing-fasciitis events fire their
        # start hook once, on the first tick inside
        # the window, and their end hook once, on
        # the first tick after it — a second
        # necrotizing fasciitis window on the same
        # beds is a new event, so it fires again.
        self._necrotizing_fasciitis_started = set()
        self._necrotizing_fasciitis_ended = set()
        # Toxic-shock-syndrome events fire their
        # start hook once, on the first tick inside
        # the window, and their end hook once, on
        # the first tick after it — a second
        # toxic shock syndrome window on the same
        # beds is a new event, so it fires again.
        self._toxic_shock_syndrome_started = set()
        self._toxic_shock_syndrome_ended = set()
        # Myxedema-coma events fire their start
        # hook once, on the first tick inside the
        # window, and their end hook once, on the
        # first tick after it — a second
        # myxedema coma window on the same beds
        # is a new event, so it fires again.
        self._myxedema_coma_started = set()
        self._myxedema_coma_ended = set()
        # Acute-respiratory-distress-syndrome
        # events fire their start hook once, on
        # the first tick inside the window, and
        # their end hook once, on the first tick
        # after it — a second acute respiratory
        # distress syndrome window on the same
        # beds is a new event, so it fires again.
        self._acute_respiratory_distress_syndrome_started = set()
        self._acute_respiratory_distress_syndrome_ended = set()
        # Hypertensive-emergency events fire
        # their start hook once, on the first
        # tick inside the window, and their end
        # hook once, on the first tick after it
        # — a second hypertensive emergency
        # window on the same beds is a new
        # event, so it fires again.
        self._hypertensive_emergency_started = set()
        self._hypertensive_emergency_ended = set()
        # Neuroleptic-malignant-syndrome events
        # fire their start hook once, on the
        # first tick inside the window, and
        # their end hook once, on the first
        # tick after it — a second neuroleptic
        # malignant syndrome window on the same
        # beds is a new event, so it fires
        # again.
        self._neuroleptic_malignant_syndrome_started = set()
        self._neuroleptic_malignant_syndrome_ended = set()
        # Acute-mesenteric-ischemia events
        # fire their start hook once, on the
        # first tick inside the window, and
        # their end hook once, on the first
        # tick after it — a second acute
        # mesenteric ischemia window on the
        # same beds is a new event, so it
        # fires again.
        self._acute_mesenteric_ischemia_started = set()
        self._acute_mesenteric_ischemia_ended = set()
        # Acute-cholangitis events
        # fire their start hook once, on the
        # first tick inside the window, and
        # their end hook once, on the first
        # tick after it — a second acute
        # cholangitis window on the
        # same beds is a new event, so it
        # fires again.
        self._acute_cholangitis_started = set()
        self._acute_cholangitis_ended = set()
        # Hemolytic-transfusion-reaction events
        # fire their start hook once, on the
        # first tick inside the window, and
        # their end hook once, on the first
        # tick after it — a second hemolytic
        # transfusion reaction window on the
        # same beds is a new event, so it
        # fires again.
        self._hemolytic_transfusion_reaction_started = set()
        self._hemolytic_transfusion_reaction_ended = set()

    def stockouts(self, ward, now):
        """Active pharmacy stockouts: ``{bed_id: {med, ...}}``.

        Only beds that actually have the stocked-out medication in
        their schedule are listed, so a ward-wide stockout of insulin
        does not flag beds with no insulin prescribed. A
        medication-stockout event stocks out its medication the same
        way — the dose skipping is identical, the drift is what sets
        it apart — so both types feed this map.
        """
        out = {}
        for ev in self.events:
            if ev.type not in ("stockout", "medication_stockout"):
                continue
            if not ev.active(now):
                continue
            for b in ev.targets(ward):
                meds = ward.monitors[b].meds.meds
                if any(m["name"].lower() == ev.med for m in meds):
                    out.setdefault(b, set()).add(ev.med)
        return out

    def shortage(self, ward, now):
        """Staff lost to active staff-shortage events: ``{role: count}``.

        Ward-wide, so bed/beds on the event are ignored, and
        overlapping events add up — two sick calls for one nurse
        each lose two nurses. Only roles with a non-zero loss are
        listed, so an empty dict means the roster is whole.
        """
        out = {}
        for ev in self.events:
            if ev.type != "staff_shortage" or not ev.active(now):
                continue
            for role, count in ev.shortage.items():
                out[role] = out.get(role, 0) + count
        return out

    def apply(self, ward, now, dt=1.0):
        ward.partitioned = any(
            ev.type == "partition" and ev.active(now) for ev in self.events
        )
        for ev in self.events:
            if ev.type == "discharge":
                if id(ev) not in self._discharged and now >= ev.at:
                    self._discharged.add(id(ev))
                    for b in ev.targets(ward):
                        # Through Ward.discharge, so a full cleaning
                        # roster queues the discharge like any other
                        # instead of starting cleaning at once.
                        if ward.monitors[b].admitted:
                            ward.discharge(b)
                continue
            # Oxygen outage: the start hook fires once, on the
            # first tick inside the window, and the end hook
            # once, on the first tick after it — so scenario code
            # hears the supply fail and return exactly once per
            # event, even across a run that ticks past the end.
            # The check runs before the active gate below, so an
            # end is caught on the tick the window closes.
            if ev.type == "oxygen_outage":
                if ev.active(now):
                    if id(ev) not in self._oxygen_started:
                        self._oxygen_started.add(id(ev))
                        ward._oxygen_outage_started(ev, now)
                elif (
                    id(ev) in self._oxygen_started
                    and id(ev) not in self._oxygen_ended
                ):
                    self._oxygen_ended.add(id(ev))
                    ward._oxygen_outage_ended(ev, now)
            # Power outage: the start hook fires once, on the
            # first tick inside the window, and the end hook
            # once, on the first tick after it — so scenario code
            # hears the mains fail and return exactly once per
            # event, even across a run that ticks past the end.
            # The check runs before the active gate below, so an
            # end is caught on the tick the window closes.
            if ev.type == "power_outage":
                if ev.active(now):
                    if id(ev) not in self._power_started:
                        self._power_started.add(id(ev))
                        ward._power_outage_started(ev, now)
                elif (
                    id(ev) in self._power_started
                    and id(ev) not in self._power_ended
                ):
                    self._power_ended.add(id(ev))
                    ward._power_outage_ended(ev, now)
            # Sensor drift: the start hook fires once, on the
            # first tick inside the window, and the end hook
            # once, on the first tick after it — so scenario
            # code hears the sensor start miscalibrating and
            # the drift window close exactly once per event,
            # even across a run that ticks past the end. The
            # check runs before the active gate below, so an
            # end is caught on the tick the window closes.
            if ev.type == "sensor_drift":
                if ev.active(now):
                    if id(ev) not in self._sensor_drift_started:
                        self._sensor_drift_started.add(id(ev))
                        ward._sensor_drift_started(ev, now)
                elif (
                    id(ev) in self._sensor_drift_started
                    and id(ev) not in self._sensor_drift_ended
                ):
                    self._sensor_drift_ended.add(id(ev))
                    ward._sensor_drift_ended(ev, now)
            # Bed blocker: the start hook fires once, on the
            # first tick inside the window, and the end hook
            # once, on the first tick after it — so scenario
            # code hears the bed go out of use and come back
            # exactly once per event, even across a run that
            # ticks past the end. The check runs before the
            # active gate below, so an end is caught on the
            # tick the window closes.
            if ev.type == "bed_blocker":
                if ev.active(now):
                    if id(ev) not in self._bed_blocker_started:
                        self._bed_blocker_started.add(id(ev))
                        ward._bed_blocker_started(ev, now)
                elif (
                    id(ev) in self._bed_blocker_started
                    and id(ev) not in self._bed_blocker_ended
                ):
                    self._bed_blocker_ended.add(id(ev))
                    ward._bed_blocker_ended(ev, now)
            # Network outage: the start hook fires once, on the
            # first tick inside the window, and the end hook
            # once, on the first tick after it — so scenario
            # code hears the link fail and return exactly once
            # per event, even across a run that ticks past the
            # end. The check runs before the active gate below,
            # so an end is caught on the tick the window
            # closes.
            if ev.type == "network_outage":
                if ev.active(now):
                    if id(ev) not in self._network_started:
                        self._network_started.add(id(ev))
                        ward._network_outage_started(ev, now)
                elif (
                    id(ev) in self._network_started
                    and id(ev) not in self._network_ended
                ):
                    self._network_ended.add(id(ev))
                    ward._network_outage_ended(ev, now)
            # Medication stockout: the start hook fires once,
            # on the first tick inside the window, and the end
            # hook once, on the first tick after it — so
            # scenario code hears the pharmacy run out of a
            # medication and the stock return exactly once per
            # event, even across a run that ticks past the end.
            # The check runs before the active gate below, so
            # an end is caught on the tick the window closes.
            if ev.type == "medication_stockout":
                if ev.active(now):
                    if id(ev) not in self._medication_stockout_started:
                        self._medication_stockout_started.add(id(ev))
                        ward._medication_stockout_started(ev, now)
                elif (
                    id(ev) in self._medication_stockout_started
                    and id(ev) not in self._medication_stockout_ended
                ):
                    self._medication_stockout_ended.add(id(ev))
                    ward._medication_stockout_ended(ev, now)
            # Pump failure: the start hook fires once, on the
            # first tick inside the window, and the end hook
            # once, on the first tick after it — so scenario
            # code hears the pump fail and restart exactly once
            # per event, even across a run that ticks past the
            # end. The check runs before the active gate below,
            # so an end is caught on the tick the window closes.
            if ev.type == "pump_failure":
                if ev.active(now):
                    if id(ev) not in self._pump_failure_started:
                        self._pump_failure_started.add(id(ev))
                        ward._pump_failure_started(ev, now)
                elif (
                    id(ev) in self._pump_failure_started
                    and id(ev) not in self._pump_failure_ended
                ):
                    self._pump_failure_ended.add(id(ev))
                    ward._pump_failure_ended(ev, now)
            # Lab delay: the start hook fires once, on the
            # first tick inside the window, and the end hook
            # once, on the first tick after it — so scenario
            # code hears the lab run slow and return to normal
            # exactly once per event, even across a run that
            # ticks past the end. The check runs before the
            # active gate below, so an end is caught on the
            # tick the window closes.
            if ev.type == "lab_delay":
                if ev.active(now):
                    if id(ev) not in self._lab_delay_started:
                        self._lab_delay_started.add(id(ev))
                        ward._lab_delay_started(ev, now)
                elif (
                    id(ev) in self._lab_delay_started
                    and id(ev) not in self._lab_delay_ended
                ):
                    self._lab_delay_ended.add(id(ev))
                    ward._lab_delay_ended(ev, now)
            # Ventilator failure: the start hook fires once, on
            # the first tick inside the window, and the end hook
            # once, on the first tick after it — so scenario
            # code hears the ventilator fail and restart exactly
            # once per event, even across a run that ticks past
            # the end. The check runs before the active gate
            # below, so an end is caught on the tick the window
            # closes.
            if ev.type == "ventilator_failure":
                if ev.active(now):
                    if id(ev) not in self._ventilator_failure_started:
                        self._ventilator_failure_started.add(id(ev))
                        ward._ventilator_failure_started(ev, now)
                elif (
                    id(ev) in self._ventilator_failure_started
                    and id(ev) not in self._ventilator_failure_ended
                ):
                    self._ventilator_failure_ended.add(id(ev))
                    ward._ventilator_failure_ended(ev, now)
            # Dialysis failure: the start hook fires once, on
            # the first tick inside the window, and the end hook
            # once, on the first tick after it — so scenario
            # code hears the dialysis machine fail and restart
            # exactly once per event, even across a run that
            # ticks past the end. The check runs before the
            # active gate below, so an end is caught on the
            # tick the window closes.
            if ev.type == "dialysis_failure":
                if ev.active(now):
                    if id(ev) not in self._dialysis_failure_started:
                        self._dialysis_failure_started.add(id(ev))
                        ward._dialysis_failure_started(ev, now)
                elif (
                    id(ev) in self._dialysis_failure_started
                    and id(ev) not in self._dialysis_failure_ended
                ):
                    self._dialysis_failure_ended.add(id(ev))
                    ward._dialysis_failure_ended(ev, now)
            # Cardiac arrest: the start hook fires once, on
            # the first tick inside the window, and the end
            # hook once, on the first tick after it — so
            # scenario code hears the arrest start and
            # spontaneous circulation return exactly once per
            # event, even across a run that ticks past the
            # end. The check runs before the active gate
            # below, so an end is caught on the tick the
            # window closes.
            if ev.type == "cardiac_arrest":
                if ev.active(now):
                    if id(ev) not in self._cardiac_arrest_started:
                        self._cardiac_arrest_started.add(id(ev))
                        ward._cardiac_arrest_started(ev, now)
                elif (
                    id(ev) in self._cardiac_arrest_started
                    and id(ev) not in self._cardiac_arrest_ended
                ):
                    self._cardiac_arrest_ended.add(id(ev))
                    ward._cardiac_arrest_ended(ev, now)
            # Sepsis: the start hook fires once, on the first
            # tick inside the window, and the end hook once, on
            # the first tick after it — so scenario code hears
            # the infection take hold and the patient stabilise
            # exactly once per event, even across a run that
            # ticks past the end. The check runs before the
            # active gate below, so an end is caught on the
            # tick the window closes. A sepsis window is
            # per-bed, so the payload names the beds the event
            # covers, not the whole ward.
            if ev.type == "sepsis":
                if ev.active(now):
                    if id(ev) not in self._sepsis_started:
                        self._sepsis_started.add(id(ev))
                        ward._sepsis_started(ev, now)
                elif (
                    id(ev) in self._sepsis_started
                    and id(ev) not in self._sepsis_ended
                ):
                    self._sepsis_ended.add(id(ev))
                    ward._sepsis_ended(ev, now)
            # Anaphylaxis: the start hook fires once, on the
            # first tick inside the window, and the end hook
            # once, on the first tick after it — so scenario
            # code hears the reaction take hold and the
            # patient stabilise exactly once per event, even
            # across a run that ticks past the end. The
            # check runs before the active gate below, so an
            # end is caught on the tick the window closes.
            # An anaphylaxis window is per-bed, so the
            # payload names the beds the event covers, not
            # the whole ward.
            if ev.type == "anaphylaxis":
                if ev.active(now):
                    if id(ev) not in self._anaphylaxis_started:
                        self._anaphylaxis_started.add(id(ev))
                        ward._anaphylaxis_started(ev, now)
                elif (
                    id(ev) in self._anaphylaxis_started
                    and id(ev) not in self._anaphylaxis_ended
                ):
                    self._anaphylaxis_ended.add(id(ev))
                    ward._anaphylaxis_ended(ev, now)
            # Hemorrhage: the start hook fires once, on the
            # first tick inside the window, and the end hook
            # once, on the first tick after it — so scenario
            # code hears the bleeding start and the bleeding
            # being controlled exactly once per event, even
            # across a run that ticks past the end. The
            # check runs before the active gate below, so an
            # end is caught on the tick the window closes.
            # A hemorrhage window is per-bed, so the
            # payload names the beds the event covers, not
            # the whole ward.
            if ev.type == "hemorrhage":
                if ev.active(now):
                    if id(ev) not in self._hemorrhage_started:
                        self._hemorrhage_started.add(id(ev))
                        ward._hemorrhage_started(ev, now)
                elif (
                    id(ev) in self._hemorrhage_started
                    and id(ev) not in self._hemorrhage_ended
                ):
                    self._hemorrhage_ended.add(id(ev))
                    ward._hemorrhage_ended(ev, now)
            # Cold exposure: the start hook fires once, on
            # the first tick inside the window, and the end hook
            # once, on the first tick after it — so scenario
            # code hears the exposure start and the patient
            # being rewarmed exactly once per event, even
            # across a run that ticks past the end. The
            # check runs before the active gate below, so an
            # end is caught on the tick the window closes.
            # A cold-exposure window is per-bed, so the
            # payload names the beds the event covers, not
            # the whole ward.
            if ev.type == "cold_exposure":
                if ev.active(now):
                    if id(ev) not in self._cold_exposure_started:
                        self._cold_exposure_started.add(id(ev))
                        ward._cold_exposure_started(ev, now)
                elif (
                    id(ev) in self._cold_exposure_started
                    and id(ev) not in self._cold_exposure_ended
                ):
                    self._cold_exposure_ended.add(id(ev))
                    ward._cold_exposure_ended(ev, now)
            # Heat exposure: the start hook fires once, on
            # the first tick inside the window, and the end hook
            # once, on the first tick after it — so scenario
            # code hears the exposure start and the patient
            # being cooled exactly once per event, even
            # across a run that ticks past the end. The
            # check runs before the active gate below, so an
            # end is caught on the tick the window closes.
            # A heat-exposure window is per-bed, so the
            # payload names the beds the event covers, not
            # the whole ward.
            if ev.type == "heat_exposure":
                if ev.active(now):
                    if id(ev) not in self._heat_exposure_started:
                        self._heat_exposure_started.add(id(ev))
                        ward._heat_exposure_started(ev, now)
                elif (
                    id(ev) in self._heat_exposure_started
                    and id(ev) not in self._heat_exposure_ended
                ):
                    self._heat_exposure_ended.add(id(ev))
                    ward._heat_exposure_ended(ev, now)
            # Smoke inhalation: the start hook fires once,
            # on the first tick inside the window, and the
            # end hook once, on the first tick after it —
            # so scenario code hears the smoke start and
            # the patient reaching clean air exactly once
            # per event, even across a run that ticks past
            # the end. The check runs before the active
            # gate below, so an end is caught on the tick
            # the window closes. A smoke-inhalation window
            # is per-bed, so the payload names the beds
            # the event covers, not the whole ward.
            if ev.type == "smoke_inhalation":
                if ev.active(now):
                    if id(ev) not in self._smoke_inhalation_started:
                        self._smoke_inhalation_started.add(id(ev))
                        ward._smoke_inhalation_started(ev, now)
                elif (
                    id(ev) in self._smoke_inhalation_started
                    and id(ev) not in self._smoke_inhalation_ended
                ):
                    self._smoke_inhalation_ended.add(id(ev))
                    ward._smoke_inhalation_ended(ev, now)
            # Opioid overdose: the start hook fires once,
            # on the first tick inside the window, and the
            # end hook once, on the first tick after it —
            # so scenario code hears the overdose start
            # and the overdose being reversed exactly once
            # per event, even across a run that ticks past
            # the end. The check runs before the active
            # gate below, so an end is caught on the tick
            # the window closes. An opioid-overdose window
            # is per-bed, so the payload names the beds
            # the event covers, not the whole ward.
            if ev.type == "opioid_overdose":
                if ev.active(now):
                    if id(ev) not in self._opioid_overdose_started:
                        self._opioid_overdose_started.add(id(ev))
                        ward._opioid_overdose_started(ev, now)
                elif (
                    id(ev) in self._opioid_overdose_started
                    and id(ev) not in self._opioid_overdose_ended
                ):
                    self._opioid_overdose_ended.add(id(ev))
                    ward._opioid_overdose_ended(ev, now)
            # Pulmonary embolism: the start hook fires once,
            # on the first tick inside the window, and the
            # end hook once, on the first tick after it —
            # so scenario code hears the embolism start and
            # the embolism being treated exactly once per
            # event, even across a run that ticks past the
            # end. The check runs before the active gate
            # below, so an end is caught on the tick the
            # window closes. A pulmonary-embolism window is
            # per-bed, so the payload names the beds the
            # event covers, not the whole ward.
            if ev.type == "pulmonary_embolism":
                if ev.active(now):
                    if id(ev) not in self._pulmonary_embolism_started:
                        self._pulmonary_embolism_started.add(id(ev))
                        ward._pulmonary_embolism_started(ev, now)
                elif (
                    id(ev) in self._pulmonary_embolism_started
                    and id(ev) not in self._pulmonary_embolism_ended
                ):
                    self._pulmonary_embolism_ended.add(id(ev))
                    ward._pulmonary_embolism_ended(ev, now)
            # Stroke: the start hook fires once, on the
            # first tick inside the window, and the end
            # hook once, on the first tick after it — so
            # scenario code hears the stroke start and
            # the stroke being treated exactly once per
            # event, even across a run that ticks past
            # the end. The check runs before the active
            # gate below, so an end is caught on the tick
            # the window closes. A stroke window is
            # per-bed, so the payload names the beds the
            # event covers, not the whole ward.
            if ev.type == "stroke":
                if ev.active(now):
                    if id(ev) not in self._stroke_started:
                        self._stroke_started.add(id(ev))
                        ward._stroke_started(ev, now)
                elif (
                    id(ev) in self._stroke_started
                    and id(ev) not in self._stroke_ended
                ):
                    self._stroke_ended.add(id(ev))
                    ward._stroke_ended(ev, now)
            # Hypoglycemia: the start hook fires once,
            # on the first tick inside the window, and
            # the end hook once, on the first tick
            # after it — so scenario code hears the
            # hypoglycemia start and glucose being
            # given exactly once per event, even
            # across a run that ticks past the end.
            # The check runs before the active gate
            # below, so an end is caught on the tick
            # the window closes. A hypoglycemia window
            # is per-bed, so the payload names the
            # beds the event covers, not the whole
            # ward.
            if ev.type == "hypoglycemia":
                if ev.active(now):
                    if id(ev) not in self._hypoglycemia_started:
                        self._hypoglycemia_started.add(id(ev))
                        ward._hypoglycemia_started(ev, now)
                elif (
                    id(ev) in self._hypoglycemia_started
                    and id(ev) not in self._hypoglycemia_ended
                ):
                    self._hypoglycemia_ended.add(id(ev))
                    ward._hypoglycemia_ended(ev, now)
            # Hyperkalemia: the start hook fires once,
            # on the first tick inside the window, and
            # the end hook once, on the first tick
            # after it — so scenario code hears the
            # hyperkalemia start and potassium being
            # treated exactly once per event, even
            # across a run that ticks past the end.
            # The check runs before the active gate
            # below, so an end is caught on the tick
            # the window closes. A hyperkalemia window
            # is per-bed, so the payload names the
            # beds the event covers, not the whole
            # ward.
            if ev.type == "hyperkalemia":
                if ev.active(now):
                    if id(ev) not in self._hyperkalemia_started:
                        self._hyperkalemia_started.add(id(ev))
                        ward._hyperkalemia_started(ev, now)
                elif (
                    id(ev) in self._hyperkalemia_started
                    and id(ev) not in self._hyperkalemia_ended
                ):
                    self._hyperkalemia_ended.add(id(ev))
                    ward._hyperkalemia_ended(ev, now)
            # Status epilepticus: the start hook fires
            # once, on the first tick inside the window,
            # and the end hook once, on the first tick
            # after it — so scenario code hears the
            # seizure that will not stop and the seizure
            # being stopped exactly once per event, even
            # across a run that ticks past the end. The
            # check runs before the active gate below,
            # so an end is caught on the tick the window
            # closes. A status-epilepticus window is
            # per-bed, so the payload names the beds the
            # event covers, not the whole ward.
            if ev.type == "status_epilepticus":
                if ev.active(now):
                    if id(ev) not in self._status_epilepticus_started:
                        self._status_epilepticus_started.add(id(ev))
                        ward._status_epilepticus_started(ev, now)
                elif (
                    id(ev) in self._status_epilepticus_started
                    and id(ev) not in self._status_epilepticus_ended
                ):
                    self._status_epilepticus_ended.add(id(ev))
                    ward._status_epilepticus_ended(ev, now)
            # Diabetic ketoacidosis: the start hook fires
            # once, on the first tick inside the window,
            # and the end hook once, on the first tick
            # after it — so scenario code hears the
            # ketoacidosis start and the anion gap
            # closing exactly once per event, even
            # across a run that ticks past the end. The
            # check runs before the active gate below,
            # so an end is caught on the tick the window
            # closes. A diabetic-ketoacidosis window is
            # per-bed, so the payload names the beds the
            # event covers, not the whole ward.
            if ev.type == "diabetic_ketoacidosis":
                if ev.active(now):
                    if id(ev) not in self._diabetic_ketoacidosis_started:
                        self._diabetic_ketoacidosis_started.add(id(ev))
                        ward._diabetic_ketoacidosis_started(ev, now)
                elif (
                    id(ev) in self._diabetic_ketoacidosis_started
                    and id(ev) not in self._diabetic_ketoacidosis_ended
                ):
                    self._diabetic_ketoacidosis_ended.add(id(ev))
                    ward._diabetic_ketoacidosis_ended(ev, now)
            # Thyroid storm: the start hook fires once,
            # on the first tick inside the window, and
            # the end hook once, on the first tick
            # after it — so scenario code hears the
            # thyroid storm start and the storm being
            # brought under control exactly once per
            # event, even across a run that ticks past
            # the end. The check runs before the active
            # gate below, so an end is caught on the
            # tick the window closes. A thyroid-storm
            # window is per-bed, so the payload names
            # the beds the event covers, not the whole
            # ward.
            if ev.type == "thyroid_storm":
                if ev.active(now):
                    if id(ev) not in self._thyroid_storm_started:
                        self._thyroid_storm_started.add(id(ev))
                        ward._thyroid_storm_started(ev, now)
                elif (
                    id(ev) in self._thyroid_storm_started
                    and id(ev) not in self._thyroid_storm_ended
                ):
                    self._thyroid_storm_ended.add(id(ev))
                    ward._thyroid_storm_ended(ev, now)
            # Malignant hyperthermia: the start hook fires
            # once, on the first tick inside the window,
            # and the end hook once, on the first tick
            # after it — so scenario code hears the
            # malignant hyperthermia start and dantrolene
            # and cooling treating the crisis exactly once
            # per event, even across a run that ticks past
            # the end. The check runs before the active
            # gate below, so an end is caught on the tick
            # the window closes. A malignant-hyperthermia
            # window is per-bed, so the payload names the
            # beds the event covers, not the whole ward.
            if ev.type == "malignant_hyperthermia":
                if ev.active(now):
                    if id(ev) not in self._malignant_hyperthermia_started:
                        self._malignant_hyperthermia_started.add(id(ev))
                        ward._malignant_hyperthermia_started(ev, now)
                elif (
                    id(ev) in self._malignant_hyperthermia_started
                    and id(ev) not in self._malignant_hyperthermia_ended
                ):
                    self._malignant_hyperthermia_ended.add(id(ev))
                    ward._malignant_hyperthermia_ended(ev, now)
            # Tension pneumothorax: the start hook fires
            # once, on the first tick inside the window,
            # and the end hook once, on the first tick
            # after it — so scenario code hears the
            # tension pneumothorax start and needle
            # decompression and chest drainage relieving
            # the tension exactly once per event, even
            # across a run that ticks past the end. The
            # check runs before the active gate below,
            # so an end is caught on the tick the window
            # closes. A tension-pneumothorax window is
            # per-bed, so the payload names the beds the
            # event covers, not the whole ward.
            if ev.type == "tension_pneumothorax":
                if ev.active(now):
                    if id(ev) not in self._tension_pneumothorax_started:
                        self._tension_pneumothorax_started.add(id(ev))
                        ward._tension_pneumothorax_started(ev, now)
                elif (
                    id(ev) in self._tension_pneumothorax_started
                    and id(ev) not in self._tension_pneumothorax_ended
                ):
                    self._tension_pneumothorax_ended.add(id(ev))
                    ward._tension_pneumothorax_ended(ev, now)
            # Adrenal crisis: the start hook fires
            # once, on the first tick inside the window,
            # and the end hook once, on the first tick
            # after it — so scenario code hears the
            # adrenal crisis start and stress-dose
            # hydrocortisone and fluids treating
            # the crisis exactly once per event, even
            # across a run that ticks past the end. The
            # check runs before the active gate below,
            # so an end is caught on the tick the window
            # closes. An adrenal-crisis window is
            # per-bed, so the payload names the beds the
            # event covers, not the whole ward.
            if ev.type == "adrenal_crisis":
                if ev.active(now):
                    if id(ev) not in self._adrenal_crisis_started:
                        self._adrenal_crisis_started.add(id(ev))
                        ward._adrenal_crisis_started(ev, now)
                elif (
                    id(ev) in self._adrenal_crisis_started
                    and id(ev) not in self._adrenal_crisis_ended
                ):
                    self._adrenal_crisis_ended.add(id(ev))
                    ward._adrenal_crisis_ended(ev, now)
            # Cardiogenic shock: the start hook fires
            # once, on the first tick inside the window,
            # and the end hook once, on the first tick
            # after it — so scenario code hears the
            # cardiogenic shock start and inotrope
            # support and reperfusion stabilising
            # the pump exactly once per event, even
            # across a run that ticks past the end. The
            # check runs before the active gate below,
            # so an end is caught on the tick the window
            # closes. A cardiogenic-shock window is
            # per-bed, so the payload names the beds the
            # event covers, not the whole ward.
            if ev.type == "cardiogenic_shock":
                if ev.active(now):
                    if id(ev) not in self._cardiogenic_shock_started:
                        self._cardiogenic_shock_started.add(id(ev))
                        ward._cardiogenic_shock_started(ev, now)
                elif (
                    id(ev) in self._cardiogenic_shock_started
                    and id(ev) not in self._cardiogenic_shock_ended
                ):
                    self._cardiogenic_shock_ended.add(id(ev))
                    ward._cardiogenic_shock_ended(ev, now)
            # Pericardial tamponade: the start hook fires
            # once, on the first tick inside the window,
            # and the end hook once, on the first tick
            # after it — so scenario code hears the
            # pericardial tamponade start and
            # pericardiocentesis draining the sac
            # exactly once per event, even across a run
            # that ticks past the end. The check runs
            # before the active gate below, so an end is
            # caught on the tick the window closes. A
            # pericardial-tamponade window is per-bed, so
            # the payload names the beds the event
            # covers, not the whole ward.
            if ev.type == "pericardial_tamponade":
                if ev.active(now):
                    if id(ev) not in self._pericardial_tamponade_started:
                        self._pericardial_tamponade_started.add(id(ev))
                        ward._pericardial_tamponade_started(ev, now)
                elif (
                    id(ev) in self._pericardial_tamponade_started
                    and id(ev) not in self._pericardial_tamponade_ended
                ):
                    self._pericardial_tamponade_ended.add(id(ev))
                    ward._pericardial_tamponade_ended(ev, now)
            # Asthma exacerbation: the start hook fires
            # once, on the first tick inside the window,
            # and the end hook once, on the first tick
            # after it — so scenario code hears the
            # asthma exacerbation start and
            # bronchodilators and steroids opening the
            # airways exactly once per event, even across
            # a run that ticks past the end. The check
            # runs before the active gate below, so an
            # end is caught on the tick the window
            # closes. An asthma-exacerbation window is
            # per-bed, so the payload names the beds the
            # event covers, not the whole ward.
            if ev.type == "asthma_exacerbation":
                if ev.active(now):
                    if id(ev) not in self._asthma_exacerbation_started:
                        self._asthma_exacerbation_started.add(id(ev))
                        ward._asthma_exacerbation_started(ev, now)
                elif (
                    id(ev) in self._asthma_exacerbation_started
                    and id(ev) not in self._asthma_exacerbation_ended
                ):
                    self._asthma_exacerbation_ended.add(id(ev))
                    ward._asthma_exacerbation_ended(ev, now)
            # Serotonin syndrome: the start hook fires
            # once, on the first tick inside the window,
            # and the end hook once, on the first tick
            # after it — so scenario code hears the
            # serotonin syndrome start and
            # benzodiazepines and cooling settling the
            # syndrome exactly once per event, even across
            # a run that ticks past the end. The check
            # runs before the active gate below, so an
            # end is caught on the tick the window
            # closes. A serotonin-syndrome window is
            # per-bed, so the payload names the beds the
            # event covers, not the whole ward.
            if ev.type == "serotonin_syndrome":
                if ev.active(now):
                    if id(ev) not in self._serotonin_syndrome_started:
                        self._serotonin_syndrome_started.add(id(ev))
                        ward._serotonin_syndrome_started(ev, now)
                elif (
                    id(ev) in self._serotonin_syndrome_started
                    and id(ev) not in self._serotonin_syndrome_ended
                ):
                    self._serotonin_syndrome_ended.add(id(ev))
                    ward._serotonin_syndrome_ended(ev, now)
            # Myocardial infarction: the start hook
            # fires once, on the first tick inside the
            # window, and the end hook once, on the
            # first tick after it — so scenario code
            # hears the myocardial infarction start
            # and reperfusion therapy settling the
            # infarction exactly once per event, even
            # across a run that ticks past the end.
            # The check runs before the active gate
            # below, so an end is caught on the tick
            # the window closes. A
            # myocardial-infarction window is per-bed,
            # so the payload names the beds the event
            # covers, not the whole ward.
            if ev.type == "myocardial_infarction":
                if ev.active(now):
                    if id(ev) not in self._myocardial_infarction_started:
                        self._myocardial_infarction_started.add(id(ev))
                        ward._myocardial_infarction_started(ev, now)
                elif (
                    id(ev) in self._myocardial_infarction_started
                    and id(ev) not in self._myocardial_infarction_ended
                ):
                    self._myocardial_infarction_ended.add(id(ev))
                    ward._myocardial_infarction_ended(ev, now)
            # Aortic dissection: the start hook
            # fires once, on the first tick inside the
            # window, and the end hook once, on the
            # first tick after it — so scenario code
            # hears the aortic dissection start
            # and impulse control and repair settling
            # the dissection exactly once per event, even
            # across a run that ticks past the end.
            # The check runs before the active gate
            # below, so an end is caught on the tick
            # the window closes. A
            # aortic-dissection window is per-bed,
            # so the payload names the beds the event
            # covers, not the whole ward.
            if ev.type == "aortic_dissection":
                if ev.active(now):
                    if id(ev) not in self._aortic_dissection_started:
                        self._aortic_dissection_started.add(id(ev))
                        ward._aortic_dissection_started(ev, now)
                elif (
                    id(ev) in self._aortic_dissection_started
                    and id(ev) not in self._aortic_dissection_ended
                ):
                    self._aortic_dissection_ended.add(id(ev))
                    ward._aortic_dissection_ended(ev, now)
            # Carbon monoxide poisoning: the start
            # hook fires once, on the first tick
            # inside the window, and the end hook
            # once, on the first tick after it — so
            # scenario code hears the carbon monoxide
            # poisoning start and removal from the
            # source and high-flow oxygen settling
            # the poisoning exactly once per event,
            # even across a run that ticks past the
            # end. The check runs before the active
            # gate below, so an end is caught on the
            # tick the window closes. A
            # carbon-monoxide-poisoning window is
            # per-bed, so the payload names the beds
            # the event covers, not the whole ward.
            if ev.type == "carbon_monoxide_poisoning":
                if ev.active(now):
                    if id(ev) not in self._carbon_monoxide_poisoning_started:
                        self._carbon_monoxide_poisoning_started.add(id(ev))
                        ward._carbon_monoxide_poisoning_started(ev, now)
                elif (
                    id(ev) in self._carbon_monoxide_poisoning_started
                    and id(ev) not in self._carbon_monoxide_poisoning_ended
                ):
                    self._carbon_monoxide_poisoning_ended.add(id(ev))
                    ward._carbon_monoxide_poisoning_ended(ev, now)
            # Bacterial meningitis: the start hook
            # fires once, on the first tick inside
            # the window, and the end hook once, on
            # the first tick after it — so scenario
            # code hears the bacterial meningitis
            # start and antibiotics and supportive
            # care settling the meningitis exactly
            # once per event, even across a run that
            # ticks past the end. The check runs
            # before the active gate below, so an
            # end is caught on the tick the window
            # closes. A bacterial-meningitis window
            # is per-bed, so the payload names the
            # beds the event covers, not the whole
            # ward.
            if ev.type == "bacterial_meningitis":
                if ev.active(now):
                    if id(ev) not in self._bacterial_meningitis_started:
                        self._bacterial_meningitis_started.add(id(ev))
                        ward._bacterial_meningitis_started(ev, now)
                elif (
                    id(ev) in self._bacterial_meningitis_started
                    and id(ev) not in self._bacterial_meningitis_ended
                ):
                    self._bacterial_meningitis_ended.add(id(ev))
                    ward._bacterial_meningitis_ended(ev, now)
            # Acute pancreatitis: the start hook
            # fires once, on the first tick inside
            # the window, and the end hook once, on
            # the first tick after it — so scenario
            # code hears the acute pancreatitis
            # start and fluids, analgesia and
            # supportive care settling the
            # pancreatitis exactly once per event,
            # even across a run that ticks past the
            # end. The check runs before the active
            # gate below, so an end is caught on the
            # tick the window closes. An
            # acute-pancreatitis window is per-bed,
            # so the payload names the beds the
            # event covers, not the whole ward.
            if ev.type == "acute_pancreatitis":
                if ev.active(now):
                    if id(ev) not in self._acute_pancreatitis_started:
                        self._acute_pancreatitis_started.add(id(ev))
                        ward._acute_pancreatitis_started(ev, now)
                elif (
                    id(ev) in self._acute_pancreatitis_started
                    and id(ev) not in self._acute_pancreatitis_ended
                ):
                    self._acute_pancreatitis_ended.add(id(ev))
                    ward._acute_pancreatitis_ended(ev, now)
            # Acute cholecystitis: the start hook
            # fires once, on the first tick inside
            # the window, and the end hook once, on
            # the first tick after it — so scenario
            # code hears the acute cholecystitis
            # start and antibiotics, fluids and
            # supportive care settling the
            # cholecystitis exactly once per event,
            # even across a run that ticks past the
            # end. The check runs before the active
            # gate below, so an end is caught on the
            # tick the window closes. An
            # acute-cholecystitis window is per-bed,
            # so the payload names the beds the
            # event covers, not the whole ward.
            if ev.type == "acute_cholecystitis":
                if ev.active(now):
                    if id(ev) not in self._acute_cholecystitis_started:
                        self._acute_cholecystitis_started.add(id(ev))
                        ward._acute_cholecystitis_started(ev, now)
                elif (
                    id(ev) in self._acute_cholecystitis_started
                    and id(ev) not in self._acute_cholecystitis_ended
                ):
                    self._acute_cholecystitis_ended.add(id(ev))
                    ward._acute_cholecystitis_ended(ev, now)
            # Acute appendicitis: the start hook
            # fires once, on the first tick inside
            # the window, and the end hook once, on
            # the first tick after it — so scenario
            # code hears the acute appendicitis
            # start and antibiotics, fluids and
            # surgical care settling the
            # appendicitis exactly once per event,
            # even across a run that ticks past the
            # end. The check runs before the active
            # gate below, so an end is caught on the
            # tick the window closes. An
            # acute-appendicitis window is per-bed,
            # so the payload names the beds the
            # event covers, not the whole ward.
            if ev.type == "acute_appendicitis":
                if ev.active(now):
                    if id(ev) not in self._acute_appendicitis_started:
                        self._acute_appendicitis_started.add(id(ev))
                        ward._acute_appendicitis_started(ev, now)
                elif (
                    id(ev) in self._acute_appendicitis_started
                    and id(ev) not in self._acute_appendicitis_ended
                ):
                    self._acute_appendicitis_ended.add(id(ev))
                    ward._acute_appendicitis_ended(ev, now)
            # Acute diverticulitis: the start hook
            # fires once, on the first tick inside
            # the window, and the end hook once, on
            # the first tick after it — so scenario
            # code hears the acute diverticulitis
            # start and antibiotics, fluids and
            # bowel rest settling the
            # diverticulitis exactly once per event,
            # even across a run that ticks past the
            # end. The check runs before the active
            # gate below, so an end is caught on the
            # tick the window closes. An
            # acute-diverticulitis window is per-bed,
            # so the payload names the beds the
            # event covers, not the whole ward.
            if ev.type == "acute_diverticulitis":
                if ev.active(now):
                    if id(ev) not in self._acute_diverticulitis_started:
                        self._acute_diverticulitis_started.add(id(ev))
                        ward._acute_diverticulitis_started(ev, now)
                elif (
                    id(ev) in self._acute_diverticulitis_started
                    and id(ev) not in self._acute_diverticulitis_ended
                ):
                    self._acute_diverticulitis_ended.add(id(ev))
                    ward._acute_diverticulitis_ended(ev, now)
            # Pyelonephritis: the start hook fires
            # once, on the first tick inside the
            # window, and the end hook once, on the
            # first tick after it — so scenario
            # code hears the pyelonephritis start
            # and antibiotics and fluids settling
            # the pyelonephritis exactly once per
            # event, even across a run that ticks
            # past the end. The check runs before
            # the active gate below, so an end is
            # caught on the tick the window closes.
            # A pyelonephritis window is per-bed,
            # so the payload names the beds the
            # event covers, not the whole ward.
            if ev.type == "pyelonephritis":
                if ev.active(now):
                    if id(ev) not in self._pyelonephritis_started:
                        self._pyelonephritis_started.add(id(ev))
                        ward._pyelonephritis_started(ev, now)
                elif (
                    id(ev) in self._pyelonephritis_started
                    and id(ev) not in self._pyelonephritis_ended
                ):
                    self._pyelonephritis_ended.add(id(ev))
                    ward._pyelonephritis_ended(ev, now)
            # Acute pneumonia: the start hook fires
            # once, on the first tick inside the
            # window, and the end hook once, on the
            # first tick after it — so scenario
            # code hears the acute pneumonia start
            # and antibiotics and oxygen settling
            # the acute pneumonia exactly once per
            # event, even across a run that ticks
            # past the end. The check runs before
            # the active gate below, so an end is
            # caught on the tick the window closes.
            # An acute-pneumonia window is per-bed,
            # so the payload names the beds the
            # event covers, not the whole ward.
            if ev.type == "acute_pneumonia":
                if ev.active(now):
                    if id(ev) not in self._acute_pneumonia_started:
                        self._acute_pneumonia_started.add(id(ev))
                        ward._acute_pneumonia_started(ev, now)
                elif (
                    id(ev) in self._acute_pneumonia_started
                    and id(ev) not in self._acute_pneumonia_ended
                ):
                    self._acute_pneumonia_ended.add(id(ev))
                    ward._acute_pneumonia_ended(ev, now)
            # COPD exacerbation: the start hook fires
            # once, on the first tick inside the
            # window, and the end hook once, on the
            # first tick after it — so scenario
            # code hears the COPD exacerbation start
            # and bronchodilators, steroids, and
            # controlled oxygen settling the COPD
            # exacerbation exactly once per event,
            # even across a run that ticks past the
            # end. The check runs before the active
            # gate below, so an end is caught on the
            # tick the window closes. A
            # COPD-exacerbation window is per-bed, so
            # the payload names the beds the event
            # covers, not the whole ward.
            if ev.type == "copd_exacerbation":
                if ev.active(now):
                    if id(ev) not in self._copd_exacerbation_started:
                        self._copd_exacerbation_started.add(id(ev))
                        ward._copd_exacerbation_started(ev, now)
                elif (
                    id(ev) in self._copd_exacerbation_started
                    and id(ev) not in self._copd_exacerbation_ended
                ):
                    self._copd_exacerbation_ended.add(id(ev))
                    ward._copd_exacerbation_ended(ev, now)
            # Acute heart failure: the start hook fires
            # once, on the first tick inside the
            # window, and the end hook once, on the
            # first tick after it — so scenario
            # code hears the acute heart failure start
            # and diuretics, vasodilators, and oxygen
            # settling the acute heart failure exactly
            # once per event, even across a run that
            # ticks past the end. The check runs before
            # the active gate below, so an end is
            # caught on the tick the window closes. An
            # acute-heart-failure window is per-bed,
            # so the payload names the beds the event
            # covers, not the whole ward.
            if ev.type == "acute_heart_failure":
                if ev.active(now):
                    if id(ev) not in self._acute_heart_failure_started:
                        self._acute_heart_failure_started.add(id(ev))
                        ward._acute_heart_failure_started(ev, now)
                elif (
                    id(ev) in self._acute_heart_failure_started
                    and id(ev) not in self._acute_heart_failure_ended
                ):
                    self._acute_heart_failure_ended.add(id(ev))
                    ward._acute_heart_failure_ended(ev, now)
            # Alcohol withdrawal: the start hook fires
            # once, on the first tick inside the
            # window, and the end hook once, on the
            # first tick after it — so scenario
            # code hears the alcohol withdrawal start
            # and benzodiazepines and supportive care
            # settling the alcohol withdrawal exactly
            # once per event, even across a run that
            # ticks past the end. The check runs before
            # the active gate below, so an end is
            # caught on the tick the window closes. An
            # alcohol-withdrawal window is per-bed,
            # so the payload names the beds the event
            # covers, not the whole ward.
            if ev.type == "alcohol_withdrawal":
                if ev.active(now):
                    if id(ev) not in self._alcohol_withdrawal_started:
                        self._alcohol_withdrawal_started.add(id(ev))
                        ward._alcohol_withdrawal_started(ev, now)
                elif (
                    id(ev) in self._alcohol_withdrawal_started
                    and id(ev) not in self._alcohol_withdrawal_ended
                ):
                    self._alcohol_withdrawal_ended.add(id(ev))
                    ward._alcohol_withdrawal_ended(ev, now)
            # Bowel obstruction: the start hook fires
            # once, on the first tick inside the
            # window, and the end hook once, on the
            # first tick after it — so scenario
            # code hears the bowel obstruction start
            # and nasogastric decompression, IV
            # fluids, and surgery settling the bowel
            # obstruction exactly once per event,
            # even across a run that ticks past the
            # end. The check runs before the active
            # gate below, so an end is caught on the
            # tick the window closes. A
            # bowel-obstruction window is per-bed,
            # so the payload names the beds the event
            # covers, not the whole ward.
            if ev.type == "bowel_obstruction":
                if ev.active(now):
                    if id(ev) not in self._bowel_obstruction_started:
                        self._bowel_obstruction_started.add(id(ev))
                        ward._bowel_obstruction_started(ev, now)
                elif (
                    id(ev) in self._bowel_obstruction_started
                    and id(ev) not in self._bowel_obstruction_ended
                ):
                    self._bowel_obstruction_ended.add(id(ev))
                    ward._bowel_obstruction_ended(ev, now)
            # Acute kidney injury: the start hook
            # fires once, on the first tick inside
            # the window, and the end hook once, on
            # the first tick after it — so scenario
            # code hears the acute kidney injury
            # start and fluids, stopping nephrotoxic
            # drugs, and treating the cause
            # settling the acute kidney injury
            # exactly once per event, even across a
            # run that ticks past the end. The check
            # runs before the active gate below, so
            # an end is caught on the tick the
            # window closes. An acute-kidney-injury
            # window is per-bed, so the payload
            # names the beds the event covers, not
            # the whole ward.
            if ev.type == "acute_kidney_injury":
                if ev.active(now):
                    if id(ev) not in self._acute_kidney_injury_started:
                        self._acute_kidney_injury_started.add(id(ev))
                        ward._acute_kidney_injury_started(ev, now)
                elif (
                    id(ev) in self._acute_kidney_injury_started
                    and id(ev) not in self._acute_kidney_injury_ended
                ):
                    self._acute_kidney_injury_ended.add(id(ev))
                    ward._acute_kidney_injury_ended(ev, now)
            # Rhabdomyolysis: the start hook fires
            # once, on the first tick inside the
            # window, and the end hook once, on the
            # first tick after it — so scenario
            # code hears the rhabdomyolysis start
            # and aggressive IV fluids, correcting
            # electrolytes, and treating the cause
            # settling the rhabdomyolysis exactly
            # once per event, even across a run
            # that ticks past the end. The check
            # runs before the active gate below, so
            # an end is caught on the tick the
            # window closes. A rhabdomyolysis
            # window is per-bed, so the payload
            # names the beds the event covers, not
            # the whole ward.
            if ev.type == "rhabdomyolysis":
                if ev.active(now):
                    if id(ev) not in self._rhabdomyolysis_started:
                        self._rhabdomyolysis_started.add(id(ev))
                        ward._rhabdomyolysis_started(ev, now)
                elif (
                    id(ev) in self._rhabdomyolysis_started
                    and id(ev) not in self._rhabdomyolysis_ended
                ):
                    self._rhabdomyolysis_ended.add(id(ev))
                    ward._rhabdomyolysis_ended(ev, now)
            # Acute liver failure: the start hook
            # fires once, on the first tick inside
            # the window, and the end hook once, on
            # the first tick after it — so scenario
            # code hears the acute liver failure
            # start and liver support, correcting
            # electrolytes, and treating the cause
            # settling the acute liver failure
            # exactly once per event, even across a
            # run that ticks past the end. The check
            # runs before the active gate below, so
            # an end is caught on the tick the
            # window closes. An acute-liver-failure
            # window is per-bed, so the payload
            # names the beds the event covers, not
            # the whole ward.
            if ev.type == "acute_liver_failure":
                if ev.active(now):
                    if id(ev) not in self._acute_liver_failure_started:
                        self._acute_liver_failure_started.add(id(ev))
                        ward._acute_liver_failure_started(ev, now)
                elif (
                    id(ev) in self._acute_liver_failure_started
                    and id(ev) not in self._acute_liver_failure_ended
                ):
                    self._acute_liver_failure_ended.add(id(ev))
                    ward._acute_liver_failure_ended(ev, now)
            # Necrotizing fasciitis: the start hook
            # fires once, on the first tick inside
            # the window, and the end hook once, on
            # the first tick after it — so scenario
            # code hears the necrotizing fasciitis
            # start and urgent surgical debridement,
            # broad-spectrum antibiotics, and fluids
            # settling the necrotizing fasciitis
            # exactly once per event, even across a
            # run that ticks past the end. The check
            # runs before the active gate below, so
            # an end is caught on the tick the
            # window closes. A necrotizing-fasciitis
            # window is per-bed, so the payload
            # names the beds the event covers, not
            # the whole ward.
            if ev.type == "necrotizing_fasciitis":
                if ev.active(now):
                    if id(ev) not in self._necrotizing_fasciitis_started:
                        self._necrotizing_fasciitis_started.add(id(ev))
                        ward._necrotizing_fasciitis_started(ev, now)
                elif (
                    id(ev) in self._necrotizing_fasciitis_started
                    and id(ev) not in self._necrotizing_fasciitis_ended
                ):
                    self._necrotizing_fasciitis_ended.add(id(ev))
                    ward._necrotizing_fasciitis_ended(ev, now)
            # Toxic shock syndrome: the start hook
            # fires once, on the first tick inside
            # the window, and the end hook once, on
            # the first tick after it — so scenario
            # code hears the toxic shock syndrome
            # start and source control and clindamycin,
            # antibiotics, fluids, and vasopressors
            # settling the toxic shock syndrome
            # exactly once per event, even across a
            # run that ticks past the end. The check
            # runs before the active gate below, so
            # an end is caught on the tick the
            # window closes. A toxic-shock-syndrome
            # window is per-bed, so the payload
            # names the beds the event covers, not
            # the whole ward.
            if ev.type == "toxic_shock_syndrome":
                if ev.active(now):
                    if id(ev) not in self._toxic_shock_syndrome_started:
                        self._toxic_shock_syndrome_started.add(id(ev))
                        ward._toxic_shock_syndrome_started(ev, now)
                elif (
                    id(ev) in self._toxic_shock_syndrome_started
                    and id(ev) not in self._toxic_shock_syndrome_ended
                ):
                    self._toxic_shock_syndrome_ended.add(id(ev))
                    ward._toxic_shock_syndrome_ended(ev, now)
            # Myxedema coma: the start hook fires
            # once, on the first tick inside the
            # window, and the end hook once, on
            # the first tick after it — so scenario
            # code hears the myxedema coma start
            # and levothyroxine, hydrocortisone,
            # passive rewarming, and ventilatory
            # support settling the myxedema coma
            # exactly once per event, even across a
            # run that ticks past the end. The check
            # runs before the active gate below, so
            # an end is caught on the tick the
            # window closes. A myxedema-coma window
            # is per-bed, so the payload names the
            # beds the event covers, not the whole
            # ward.
            if ev.type == "myxedema_coma":
                if ev.active(now):
                    if id(ev) not in self._myxedema_coma_started:
                        self._myxedema_coma_started.add(id(ev))
                        ward._myxedema_coma_started(ev, now)
                elif (
                    id(ev) in self._myxedema_coma_started
                    and id(ev) not in self._myxedema_coma_ended
                ):
                    self._myxedema_coma_ended.add(id(ev))
                    ward._myxedema_coma_ended(ev, now)
            # Acute respiratory distress syndrome:
            # the start hook fires once, on the
            # first tick inside the window, and the
            # end hook once, on the first tick after
            # it — so scenario code hears the acute
            # respiratory distress syndrome start
            # and lung-protective ventilation, PEEP,
            # prone positioning, and treating the
            # underlying cause settling the acute
            # respiratory distress syndrome exactly
            # once per event, even across a run that
            # ticks past the end. The check runs
            # before the active gate below, so an
            # end is caught on the tick the window
            # closes. An
            # acute-respiratory-distress-syndrome
            # window is per-bed, so the payload
            # names the beds the event covers, not
            # the whole ward.
            if ev.type == "acute_respiratory_distress_syndrome":
                if ev.active(now):
                    if id(ev) not in self._acute_respiratory_distress_syndrome_started:
                        self._acute_respiratory_distress_syndrome_started.add(id(ev))
                        ward._acute_respiratory_distress_syndrome_started(ev, now)
                elif (
                    id(ev) in self._acute_respiratory_distress_syndrome_started
                    and id(ev) not in self._acute_respiratory_distress_syndrome_ended
                ):
                    self._acute_respiratory_distress_syndrome_ended.add(id(ev))
                    ward._acute_respiratory_distress_syndrome_ended(ev, now)
            # Hypertensive emergency: the start
            # hook fires once, on the first tick
            # inside the window, and the end hook
            # once, on the first tick after it —
            # so scenario code hears the
            # hypertensive emergency start and a
            # controlled IV antihypertensive
            # infusion, arterial-line monitoring,
            # and treating the underlying cause
            # settling the hypertensive emergency
            # exactly once per event, even across
            # a run that ticks past the end. The
            # check runs before the active gate
            # below, so an end is caught on the
            # tick the window closes. A
            # hypertensive-emergency window is
            # per-bed, so the payload names the
            # beds the event covers, not the
            # whole ward.
            if ev.type == "hypertensive_emergency":
                if ev.active(now):
                    if id(ev) not in self._hypertensive_emergency_started:
                        self._hypertensive_emergency_started.add(id(ev))
                        ward._hypertensive_emergency_started(ev, now)
                elif (
                    id(ev) in self._hypertensive_emergency_started
                    and id(ev) not in self._hypertensive_emergency_ended
                ):
                    self._hypertensive_emergency_ended.add(id(ev))
                    ward._hypertensive_emergency_ended(ev, now)
            # Neuroleptic malignant syndrome:
            # the start hook fires once, on the
            # first tick inside the window, and
            # the end hook once, on the first
            # tick after it — so scenario code
            # hears the neuroleptic malignant
            # syndrome start and stopping the
            # dopamine antagonist,
            # benzodiazepines, active cooling,
            # and supportive care settling the
            # neuroleptic malignant syndrome
            # exactly once per event, even
            # across a run that ticks past the
            # end. The check runs before the
            # active gate below, so an end is
            # caught on the tick the window
            # closes. A
            # neuroleptic-malignant-syndrome
            # window is per-bed, so the payload
            # names the beds the event covers,
            # not the whole ward.
            if ev.type == "neuroleptic_malignant_syndrome":
                if ev.active(now):
                    if id(ev) not in self._neuroleptic_malignant_syndrome_started:
                        self._neuroleptic_malignant_syndrome_started.add(id(ev))
                        ward._neuroleptic_malignant_syndrome_started(ev, now)
                elif (
                    id(ev) in self._neuroleptic_malignant_syndrome_started
                    and id(ev) not in self._neuroleptic_malignant_syndrome_ended
                ):
                    self._neuroleptic_malignant_syndrome_ended.add(id(ev))
                    ward._neuroleptic_malignant_syndrome_ended(ev, now)
            # Acute mesenteric ischemia:
            # the start hook fires once, on the
            # first tick inside the window, and
            # the end hook once, on the first
            # tick after it — so scenario code
            # hears the acute mesenteric
            # ischemia start and
            # anticoagulation, IV fluids,
            # broad-spectrum antibiotics, and
            # urgent revascularisation
            # restoring perfusion and settling
            # the acute mesenteric ischemia
            # exactly once per event, even
            # across a run that ticks past the
            # end. The check runs before the
            # active gate below, so an end is
            # caught on the tick the window
            # closes. An
            # acute-mesenteric-ischemia window
            # is per-bed, so the payload names
            # the beds the event covers, not
            # the whole ward.
            if ev.type == "acute_mesenteric_ischemia":
                if ev.active(now):
                    if id(ev) not in self._acute_mesenteric_ischemia_started:
                        self._acute_mesenteric_ischemia_started.add(id(ev))
                        ward._acute_mesenteric_ischemia_started(ev, now)
                elif (
                    id(ev) in self._acute_mesenteric_ischemia_started
                    and id(ev) not in self._acute_mesenteric_ischemia_ended
                ):
                    self._acute_mesenteric_ischemia_ended.add(id(ev))
                    ward._acute_mesenteric_ischemia_ended(ev, now)
            # Acute cholangitis:
            # the start hook fires once, on the
            # first tick inside the window, and
            # the end hook once, on the first
            # tick after it — so scenario code
            # hears the acute cholangitis
            # start and
            # IV fluids,
            # broad-spectrum antibiotics, and
            # urgent biliary drainage
            # relieving the obstruction and settling
            # the acute cholangitis
            # exactly once per event, even
            # across a run that ticks past the
            # end. The check runs before the
            # active gate below, so an end is
            # caught on the tick the window
            # closes. An
            # acute-cholangitis window
            # is per-bed, so the payload names
            # the beds the event covers, not
            # the whole ward.
            if ev.type == "acute_cholangitis":
                if ev.active(now):
                    if id(ev) not in self._acute_cholangitis_started:
                        self._acute_cholangitis_started.add(id(ev))
                        ward._acute_cholangitis_started(ev, now)
                elif (
                    id(ev) in self._acute_cholangitis_started
                    and id(ev) not in self._acute_cholangitis_ended
                ):
                    self._acute_cholangitis_ended.add(id(ev))
                    ward._acute_cholangitis_ended(ev, now)
            # Hemolytic transfusion reaction:
            # the start hook fires once, on the
            # first tick inside the window, and
            # the end hook once, on the first
            # tick after it — so scenario code
            # hears the hemolytic transfusion reaction
            # start and
            # stopping the transfusion,
            # IV fluids, and supportive care
            # halting the hemolysis and settling
            # the hemolytic transfusion reaction
            # exactly once per event, even
            # across a run that ticks past the
            # end. The check runs before the
            # active gate below, so an end is
            # caught on the tick the window
            # closes. An
            # hemolytic-transfusion-reaction window
            # is per-bed, so the payload names
            # the beds the event covers, not
            # the whole ward.
            if ev.type == "hemolytic_transfusion_reaction":
                if ev.active(now):
                    if id(ev) not in self._hemolytic_transfusion_reaction_started:
                        self._hemolytic_transfusion_reaction_started.add(id(ev))
                        ward._hemolytic_transfusion_reaction_started(ev, now)
                elif (
                    id(ev) in self._hemolytic_transfusion_reaction_started
                    and id(ev) not in self._hemolytic_transfusion_reaction_ended
                ):
                    self._hemolytic_transfusion_reaction_ended.add(id(ev))
                    ward._hemolytic_transfusion_reaction_ended(ev, now)
            # Staff shortage: the start hook fires once, on the
            # first tick inside the window, and the end hook
            # once, on the first tick after it — so scenario
            # code hears the sick call and the roster coming
            # whole again exactly once per event, even across
            # a run that ticks past the end. The check runs
            # before the active gate below, so an end is
            # caught on the tick the window closes.
            if ev.type == "staff_shortage":
                if ev.active(now):
                    if id(ev) not in self._staff_shortage_started:
                        self._staff_shortage_started.add(id(ev))
                        ward._staff_shortage_started(ev, now)
                elif (
                    id(ev) in self._staff_shortage_started
                    and id(ev) not in self._staff_shortage_ended
                ):
                    self._staff_shortage_ended.add(id(ev))
                    ward._staff_shortage_ended(ev, now)
            # Partition: the start hook fires once, on the
            # first tick inside the window, and the end hook
            # once, on the first tick after it — so scenario
            # code hears the ward go dark and come back exactly
            # once per event, even across a run that ticks past
            # the end. The check runs before the active gate
            # below, so an end is caught on the tick the window
            # closes. The hook is the one channel that still
            # works while the ward is cut off: the HTTP
            # endpoints all return 503 for the whole window,
            # so a webhook or callback is how anything outside
            # the ward hears about it at all.
            if ev.type == "partition":
                if ev.active(now):
                    if id(ev) not in self._partition_started:
                        self._partition_started.add(id(ev))
                        ward._partition_started(ev, now)
                elif (
                    id(ev) in self._partition_started
                    and id(ev) not in self._partition_ended
                ):
                    self._partition_ended.add(id(ev))
                    ward._partition_ended(ev, now)
            # Dropout: the start hook fires once, on the first
            # tick inside the window, and the end hook once, on
            # the first tick after it — so scenario code hears
            # a monitor go dark and come back exactly once per
            # event, even across a run that ticks past the end.
            # The check runs before the active gate below, so an
            # end is caught on the tick the window closes. A
            # dropout is per-bed, so the payload names the beds
            # the event covers, not the whole ward.
            if ev.type == "dropout":
                if ev.active(now):
                    if id(ev) not in self._dropout_started:
                        self._dropout_started.add(id(ev))
                        ward._dropout_started(ev, now)
                elif (
                    id(ev) in self._dropout_started
                    and id(ev) not in self._dropout_ended
                ):
                    self._dropout_ended.add(id(ev))
                    ward._dropout_ended(ev, now)
            # Stale: the start hook fires once, on the first
            # tick inside the window, and the end hook once, on
            # the first tick after it — so scenario code hears
            # a monitor freeze on its last reading and resume
            # live readings exactly once per event, even across
            # a run that ticks past the end. The check runs
            # before the active gate below, so an end is caught
            # on the tick the window closes. A stale window is
            # per-bed, so the payload names the beds the event
            # covers, not the whole ward.
            if ev.type == "stale":
                if ev.active(now):
                    if id(ev) not in self._stale_started:
                        self._stale_started.add(id(ev))
                        ward._stale_started(ev, now)
                elif (
                    id(ev) in self._stale_started
                    and id(ev) not in self._stale_ended
                ):
                    self._stale_ended.add(id(ev))
                    ward._stale_ended(ev, now)
            if not ev.active(now):
                continue
            if ev.type == "sensor_drift":
                # The bias grows by rate * dt every tick the event
                # is active, so the drift is a ramp, not a step —
                # and it keeps growing for the whole window, which
                # is what makes the NEWS2 score creep instead of
                # jumping. The monitor holds the accumulated bias
                # and reports the drifted values; the bias itself
                # is pure arithmetic on dt, no RNG, so a seeded
                # run reproduces it exactly.
                for b in ev.targets(ward):
                    ward.monitors[b].apply_drift(ev.drift, dt)
            elif ev.type == "bed_blocker":
                # The bed is out of use for the window: it cannot
                # take a new admission and its patient cannot be
                # discharged until the block clears. The monitor
                # holds the block end and the reason; the ward
                # releases any discharge held by the block the
                # tick it ends (see Ward._release_blocked_discharges).
                for b in ev.targets(ward):
                    ward.monitors[b].blocked_until = ev.end
                    ward.monitors[b].blocked_reason = ev.reason
            elif ev.type == "oxygen_outage":
                # The oxygen supply is down for the window. The
                # monitor holds the outage end and the config; the
                # deficit itself grows and recovers in the monitor
                # tick (see Monitor._step_oxygen), so a bed that is
                # offline or stale this tick does not desaturate
                # on a reading nobody saw.
                for b in ev.targets(ward):
                    ward.monitors[b].oxygen_outage_until = ev.end
                    ward.monitors[b].oxygen_outage_cfg = ev.oxygen
            elif ev.type == "power_outage":
                # The mains is down for the window. The monitor
                # holds the outage end and the config, and when
                # the outage starts; the battery deadline and the
                # reboot are computed from those in the monitor
                # tick (see Monitor._power_state), so a bed that
                # is offline or stale this tick still runs its
                # battery down on wall-clock time — the UPS does
                # not wait for a reading nobody saw. A fresh
                # outage (no outage currently recorded) restarts
                # the battery clock and clears the went-dark
                # flag; an overlapping event only extends the
                # window, so the battery keeps draining from
                # when power first failed.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    if (
                        m.power_outage_until is None
                        or now >= m.power_outage_until
                    ):
                        m.power_outage_since = ev.at
                        m.power_went_dark = False
                    m.power_outage_until = ev.end
                    m.power_outage_cfg = ev.power
            elif ev.type == "network_outage":
                # The link to the central station is down for the
                # window. The monitor holds the outage end and
                # the config; the buffering and the sync happen
                # in the monitor tick (see Monitor._buffer_reading
                # and Monitor._sync_network_backlog), so a bed
                # that is offline or stale this tick buffers
                # nothing — there is no fresh reading to hold —
                # while its backlog still syncs when the link
                # returns. An overlapping event only extends the
                # window, so the backlog keeps growing from when
                # the link first failed.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.network_outage_until = ev.end
                    m.network_outage_cfg = ev.network
            elif ev.type == "medication_stockout":
                # The pharmacy is out of this medication for the
                # window. The monitor holds the outage end and
                # the config; the drift itself grows and recovers
                # in the monitor tick (see
                # Monitor._step_med_stockout), gated on the
                # patient actually having missed a dose of that
                # medication, so a bed with no dose due inside
                # the window never drifts. An overlapping event
                # only extends the window and refreshes the
                # config, like the network outage above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.med_stockout_until = ev.end
                    m.med_stockout_cfg = ev.medication
            elif ev.type == "pump_failure":
                # The bedside infusion pump has failed for the
                # window. The monitor holds the failure end and
                # the config; the drift itself grows and recovers
                # in the monitor tick (see
                # Monitor._step_pump_failure), gated on the bed
                # actually having an infusion running, so a bed
                # with no infusion never drifts. An overlapping
                # event only extends the window and refreshes
                # the config, like the medication stockout
                # above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.pump_failure_until = ev.end
                    m.pump_failure_cfg = ev.pump
            elif ev.type == "lab_delay":
                # The lab is running slow for the window. A
                # result due inside it lands late instead of on
                # time; the monitor's schedule holds the pushed
                # landing time (see LabSchedule.apply_delay),
                # gated on the bed actually having a result of
                # that name due inside the window, so a bed with
                # no such result is untouched. The delay is
                # applied once per event — the schedule
                # remembers which events already delayed each
                # result — so a long window does not keep
                # pushing the same result out tick after tick.
                for b in ev.targets(ward):
                    ward.monitors[b].apply_lab_delay(ev)
            elif ev.type == "ventilator_failure":
                # The bedside ventilator has failed for the
                # window. The monitor holds the failure end and
                # the config; the drift itself grows and recovers
                # in the monitor tick (see
                # Monitor._step_ventilator_failure), gated on
                # the bed actually having a ventilator, so a bed
                # with no ventilator never drifts. An overlapping
                # event only extends the window and refreshes
                # the config, like the pump failure above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.ventilator_failure_until = ev.end
                    m.ventilator_failure_cfg = ev.ventilator
            elif ev.type == "dialysis_failure":
                # The bedside dialysis machine has failed for
                # the window. The monitor holds the failure end
                # and the config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_dialysis_failure), gated on
                # the bed actually being on dialysis, so a bed
                # not on dialysis never drifts. An overlapping
                # event only extends the window and refreshes
                # the config, like the ventilator failure above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.dialysis_failure_until = ev.end
                    m.dialysis_failure_cfg = ev.dialysis
            elif ev.type == "cardiac_arrest":
                # The patient on the bed has arrested for the
                # window. The monitor holds the arrest end and
                # the config; the drift itself grows and recovers
                # in the monitor tick (see
                # Monitor._step_cardiac_arrest), with no device
                # to gate on — any patient can arrest, so every
                # targeted bed drifts. An overlapping event only
                # extends the window and refreshes the config,
                # like the dialysis failure above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.cardiac_arrest_until = ev.end
                    m.cardiac_arrest_cfg = ev.cardiac_arrest
            elif ev.type == "sepsis":
                # The patient on the bed is deteriorating with
                # sepsis for the window. The monitor holds the
                # deterioration end and the config; the drift
                # itself grows and recovers in the monitor tick
                # (see Monitor._step_sepsis), with no device to
                # gate on — any patient can go septic, so every
                # targeted bed drifts. An overlapping event only
                # extends the window and refreshes the config,
                # like the cardiac arrest above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.sepsis_until = ev.end
                    m.sepsis_cfg = ev.sepsis
            elif ev.type == "anaphylaxis":
                # The patient on the bed is reacting for the
                # window. The monitor holds the reaction end
                # and the config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_anaphylaxis), with no device to
                # gate on — any patient can react, so every
                # targeted bed drifts. An overlapping event only
                # extends the window and refreshes the config,
                # like the sepsis deterioration above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.anaphylaxis_until = ev.end
                    m.anaphylaxis_cfg = ev.anaphylaxis
            elif ev.type == "hemorrhage":
                # The patient on the bed is bleeding for the
                # window. The monitor holds the bleeding end
                # and the config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_hemorrhage), with no device to
                # gate on — any patient can bleed, so every
                # targeted bed drifts. An overlapping event only
                # extends the window and refreshes the config,
                # like the anaphylaxis reaction above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.hemorrhage_until = ev.end
                    m.hemorrhage_cfg = ev.hemorrhage
            elif ev.type == "cold_exposure":
                # The patient on the bed is exposed to the
                # cold for the window. The monitor holds the
                # exposure end and the config; the drift
                # itself grows and recovers in the monitor
                # tick (see Monitor._step_cold_exposure),
                # with no device to gate on — any patient can
                # be left cold, so every targeted bed drifts.
                # An overlapping event only extends the window
                # and refreshes the config, like the hemorrhage
                # above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.cold_exposure_until = ev.end
                    m.cold_exposure_cfg = ev.cold_exposure
            elif ev.type == "heat_exposure":
                # The patient on the bed is exposed to the
                # heat for the window. The monitor holds the
                # exposure end and the config; the drift
                # itself grows and recovers in the monitor
                # tick (see Monitor._step_heat_exposure),
                # with no device to gate on — any patient can
                # be left in the heat, so every targeted bed
                # drifts. An overlapping event only extends
                # the window and refreshes the config, like
                # the cold exposure above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.heat_exposure_until = ev.end
                    m.heat_exposure_cfg = ev.heat_exposure
            elif ev.type == "smoke_inhalation":
                # The patient on the bed breathes smoke for
                # the window. The monitor holds the smoke
                # end and the config; the drift itself grows
                # and recovers in the monitor tick (see
                # Monitor._step_smoke_inhalation), with no
                # device to gate on — any patient can breathe
                # smoke, so every targeted bed drifts. An
                # overlapping event only extends the window
                # and refreshes the config, like the heat
                # exposure above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.smoke_inhalation_until = ev.end
                    m.smoke_inhalation_cfg = ev.smoke_inhalation
            elif ev.type == "opioid_overdose":
                # The patient on the bed overdoses on opioids
                # for the window. The monitor holds the
                # overdose end and the config; the drift
                # itself grows and recovers in the monitor
                # tick (see Monitor._step_opioid_overdose),
                # with no device to gate on — any patient
                # given opioids can overdose, so every
                # targeted bed drifts. An overlapping event
                # only extends the window and refreshes the
                # config, like the smoke inhalation above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.opioid_overdose_until = ev.end
                    m.opioid_overdose_cfg = ev.opioid_overdose
            elif ev.type == "pulmonary_embolism":
                # A clot lodges in the pulmonary arteries
                # of the patient on the bed for the window.
                # The monitor holds the embolism end and
                # the config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_pulmonary_embolism), with
                # no device to gate on — any patient can
                # throw a clot, so every targeted bed
                # drifts. An overlapping event only extends
                # the window and refreshes the config, like
                # the opioid overdose above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.pulmonary_embolism_until = ev.end
                    m.pulmonary_embolism_cfg = (
                        ev.pulmonary_embolism
                    )
            elif ev.type == "stroke":
                # A cerebral vessel blocks or bursts in
                # the patient on the bed for the window.
                # The monitor holds the stroke end and
                # the config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_stroke), with no device
                # to gate on — any patient can have a
                # stroke, so every targeted bed drifts.
                # An overlapping event only extends the
                # window and refreshes the config, like
                # the pulmonary embolism above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.stroke_until = ev.end
                    m.stroke_cfg = ev.stroke
            elif ev.type == "hypoglycemia":
                # The patient's blood glucose crashes for
                # the window. The monitor holds the
                # hypoglycemia end and the config; the
                # drift itself grows and recovers in the
                # monitor tick (see
                # Monitor._step_hypoglycemia), with no
                # device to gate on — any patient can
                # become hypoglycemic, so every targeted
                # bed drifts. An overlapping event only
                # extends the window and refreshes the
                # config, like the stroke above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.hypoglycemia_until = ev.end
                    m.hypoglycemia_cfg = ev.hypoglycemia
            elif ev.type == "hyperkalemia":
                # The patient's serum potassium climbs for
                # the window. The monitor holds the
                # hyperkalemia end and the config; the
                # drift itself grows and recovers in the
                # monitor tick (see
                # Monitor._step_hyperkalemia), with no
                # device to gate on — any patient can
                # become hyperkalemic, so every targeted
                # bed drifts. An overlapping event only
                # extends the window and refreshes the
                # config, like the hypoglycemia above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.hyperkalemia_until = ev.end
                    m.hyperkalemia_cfg = ev.hyperkalemia
            elif ev.type == "status_epilepticus":
                # The patient's seizure will not stop for
                # the window. The monitor holds the
                # status-epilepticus end and the config;
                # the drift itself grows and recovers in
                # the monitor tick (see
                # Monitor._step_status_epilepticus), with
                # no device to gate on — any patient can
                # seize, so every targeted bed drifts. An
                # overlapping event only extends the
                # window and refreshes the config, like
                # the hyperkalemia above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.status_epilepticus_until = ev.end
                    m.status_epilepticus_cfg = (
                        ev.status_epilepticus
                    )
            elif ev.type == "diabetic_ketoacidosis":
                # Insulin deficiency drives ketoacidosis
                # for the window. The monitor holds the
                # diabetic-ketoacidosis end and the
                # config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_diabetic_ketoacidosis),
                # with no device to gate on — any patient
                # can develop it, so every targeted bed
                # drifts. An overlapping event only
                # extends the window and refreshes the
                # config, like the status epilepticus
                # above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.diabetic_ketoacidosis_until = ev.end
                    m.diabetic_ketoacidosis_cfg = (
                        ev.diabetic_ketoacidosis
                    )
            elif ev.type == "thyroid_storm":
                # Excess thyroid hormone drives a storm
                # for the window. The monitor holds the
                # thyroid-storm end and the config; the
                # drift itself grows and recovers in the
                # monitor tick (see
                # Monitor._step_thyroid_storm), with no
                # device to gate on — any patient can go
                # into thyroid storm, so every targeted
                # bed drifts. An overlapping event only
                # extends the window and refreshes the
                # config, like the diabetic ketoacidosis
                # above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.thyroid_storm_until = ev.end
                    m.thyroid_storm_cfg = ev.thyroid_storm
            elif ev.type == "malignant_hyperthermia":
                # A triggering anaesthetic sets off a
                # hypermetabolic crisis for the window.
                # The monitor holds the
                # malignant-hyperthermia end and the
                # config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_malignant_hyperthermia),
                # with no device to gate on — any patient
                # can develop it, so every targeted bed
                # drifts. An overlapping event only
                # extends the window and refreshes the
                # config, like the thyroid storm above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.malignant_hyperthermia_until = ev.end
                    m.malignant_hyperthermia_cfg = (
                        ev.malignant_hyperthermia
                    )
            elif ev.type == "tension_pneumothorax":
                # A pleural air leak collapses the
                # lung and obstructs venous return
                # for the window.
                # The monitor holds the
                # tension-pneumothorax end and the
                # config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_tension_pneumothorax),
                # with no device to gate on — any patient
                # can develop it, so every targeted bed
                # drifts. An overlapping event only
                # extends the window and refreshes the
                # config, like the malignant hyperthermia above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.tension_pneumothorax_until = ev.end
                    m.tension_pneumothorax_cfg = (
                        ev.tension_pneumothorax
                    )
            elif ev.type == "adrenal_crisis":
                # Cortisol deficiency leaves vascular
                # tone and volume unsupported for the
                # window.
                # The monitor holds the
                # adrenal-crisis end and the
                # config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_adrenal_crisis),
                # with no device to gate on — any patient
                # can develop it, so every targeted bed
                # drifts. An overlapping event only
                # extends the window and refreshes the
                # config, like the tension pneumothorax above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.adrenal_crisis_until = ev.end
                    m.adrenal_crisis_cfg = (
                        ev.adrenal_crisis
                    )
            elif ev.type == "cardiogenic_shock":
                # A failing heart can no longer maintain
                # cardiac output for the window.
                # The monitor holds the
                # cardiogenic-shock end and the
                # config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_cardiogenic_shock),
                # with no device to gate on — any patient
                # can develop it, so every targeted bed
                # drifts. An overlapping event only
                # extends the window and refreshes the
                # config, like the adrenal crisis above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.cardiogenic_shock_until = ev.end
                    m.cardiogenic_shock_cfg = (
                        ev.cardiogenic_shock
                    )
            elif ev.type == "pericardial_tamponade":
                # Fluid in the pericardial sac
                # compresses the heart and stops it
                # filling for the window.
                # The monitor holds the
                # pericardial-tamponade end and the
                # config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_pericardial_tamponade),
                # with no device to gate on — any patient
                # can develop it, so every targeted bed
                # drifts. An overlapping event only
                # extends the window and refreshes the
                # config, like the cardiogenic shock
                # above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.pericardial_tamponade_until = ev.end
                    m.pericardial_tamponade_cfg = (
                        ev.pericardial_tamponade
                    )
            elif ev.type == "asthma_exacerbation":
                # Narrowed, inflamed airways obstruct
                # airflow for the window.
                # The monitor holds the
                # asthma-exacerbation end and the
                # config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_asthma_exacerbation),
                # with no device to gate on — any patient
                # can develop it, so every targeted bed
                # drifts. An overlapping event only
                # extends the window and refreshes the
                # config, like the pericardial tamponade
                # above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.asthma_exacerbation_until = ev.end
                    m.asthma_exacerbation_cfg = (
                        ev.asthma_exacerbation
                    )
            elif ev.type == "serotonin_syndrome":
                # Excess serotonergic activity drives
                # hyperthermia for the window.
                # The monitor holds the
                # serotonin-syndrome end and the
                # config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_serotonin_syndrome),
                # with no device to gate on — any patient
                # can develop it, so every targeted bed
                # drifts. An overlapping event only
                # extends the window and refreshes the
                # config, like the asthma exacerbation
                # above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.serotonin_syndrome_until = ev.end
                    m.serotonin_syndrome_cfg = (
                        ev.serotonin_syndrome
                    )
            elif ev.type == "myocardial_infarction":
                # A blocked coronary artery starves
                # the heart muscle for the window.
                # The monitor holds the
                # myocardial-infarction end and the
                # config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_myocardial_infarction),
                # with no device to gate on — any patient
                # can develop it, so every targeted bed
                # drifts. An overlapping event only
                # extends the window and refreshes the
                # config, like the asthma exacerbation
                # above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.myocardial_infarction_until = ev.end
                    m.myocardial_infarction_cfg = (
                        ev.myocardial_infarction
                    )
            elif ev.type == "aortic_dissection":
                # An intimal tear splits the aortic
                # wall and the false lumen expands
                # for the window. The monitor holds
                # the aortic-dissection end and the
                # config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_aortic_dissection),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An overlapping
                # event only extends the window and
                # refreshes the config, like the
                # myocardial infarction above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.aortic_dissection_until = ev.end
                    m.aortic_dissection_cfg = (
                        ev.aortic_dissection
                    )
            elif ev.type == "carbon_monoxide_poisoning":
                # Carbon monoxide binds haemoglobin
                # and starves the tissues for the
                # window while the oximeter stays
                # falsely reassuring. The monitor
                # holds the poisoning end and the
                # config; the drift itself grows and
                # recovers in the monitor tick (see
                # Monitor._step_carbon_monoxide_poisoning),
                # with no device to gate on — any
                # patient can be poisoned, so every
                # targeted bed drifts. An overlapping
                # event only extends the window and
                # refreshes the config, like the
                # aortic dissection above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.carbon_monoxide_poisoning_until = ev.end
                    m.carbon_monoxide_poisoning_cfg = (
                        ev.carbon_monoxide_poisoning
                    )
            elif ev.type == "bacterial_meningitis":
                # Bacteria inflame the meninges for
                # the window: fever mounts, heart
                # and respiratory rates climb, and
                # saturation and pressures fall.
                # The monitor holds the meningitis
                # end and the config; the drift
                # itself grows and recovers in the
                # monitor tick (see
                # Monitor._step_bacterial_meningitis),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An overlapping
                # event only extends the window and
                # refreshes the config, like the
                # carbon monoxide poisoning above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.bacterial_meningitis_until = ev.end
                    m.bacterial_meningitis_cfg = (
                        ev.bacterial_meningitis
                    )
            elif ev.type == "acute_pancreatitis":
                # Pancreatic enzymes inflame the pancreas for
                # the window: inflammation mounts, heart
                # and respiratory rates climb, and
                # saturation and pressures fall.
                # The monitor holds the pancreatitis
                # end and the config; the drift
                # itself grows and recovers in the
                # monitor tick (see
                # Monitor._step_acute_pancreatitis),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An overlapping
                # event only extends the window and
                # refreshes the config, like the
                # carbon monoxide poisoning above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.acute_pancreatitis_until = ev.end
                    m.acute_pancreatitis_cfg = (
                        ev.acute_pancreatitis
                    )
            elif ev.type == "acute_cholecystitis":
                # An obstructed cystic duct inflames the
                # gallbladder for
                # the window: inflammation mounts, heart
                # and respiratory rates climb, and
                # saturation and pressures fall.
                # The monitor holds the cholecystitis
                # end and the config; the drift
                # itself grows and recovers in the
                # monitor tick (see
                # Monitor._step_acute_cholecystitis),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An overlapping
                # event only extends the window and
                # refreshes the config, like the
                # carbon monoxide poisoning above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.acute_cholecystitis_until = ev.end
                    m.acute_cholecystitis_cfg = (
                        ev.acute_cholecystitis
                    )
            elif ev.type == "acute_appendicitis":
                # A blocked appendiceal lumen inflames the
                # appendix for
                # the window: inflammation mounts, heart
                # and respiratory rates climb, and
                # saturation and pressures fall.
                # The monitor holds the appendicitis
                # end and the config; the drift
                # itself grows and recovers in the
                # monitor tick (see
                # Monitor._step_acute_appendicitis),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An overlapping
                # event only extends the window and
                # refreshes the config, like the
                # carbon monoxide poisoning above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.acute_appendicitis_until = ev.end
                    m.acute_appendicitis_cfg = (
                        ev.acute_appendicitis
                    )
            elif ev.type == "acute_diverticulitis":
                # Infected colonic diverticula inflame
                # the bowel wall for the window:
                # inflammation mounts, heart and
                # respiratory rates climb, and
                # saturation and pressures fall. The
                # monitor holds the diverticulitis end
                # and the config; the drift itself
                # grows and recovers in the monitor
                # tick (see
                # Monitor._step_acute_diverticulitis),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An overlapping
                # event only extends the window and
                # refreshes the config, like the acute
                # appendicitis above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.acute_diverticulitis_until = ev.end
                    m.acute_diverticulitis_cfg = (
                        ev.acute_diverticulitis
                    )
            elif ev.type == "pyelonephritis":
                # Bacteria ascend the urinary tract
                # and infect the kidney and renal
                # pelvis for the window: fever mounts,
                # heart and respiratory rates climb,
                # and saturation and pressures fall.
                # The monitor holds the
                # pyelonephritis end and the config;
                # the drift itself grows and recovers
                # in the monitor tick (see
                # Monitor._step_pyelonephritis), with
                # no device to gate on — any patient
                # can develop it, so every targeted
                # bed drifts. An overlapping event
                # only extends the window and
                # refreshes the config, like the acute
                # diverticulitis above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.pyelonephritis_until = ev.end
                    m.pyelonephritis_cfg = (
                        ev.pyelonephritis
                    )
            elif ev.type == "acute_pneumonia":
                # Infection consolidates lung tissue
                # and impairs gas exchange for the
                # window: breathing and fever climb,
                # saturation and pressures fall. The
                # monitor holds the acute-pneumonia
                # end and the config; the drift
                # itself grows and recovers in the
                # monitor tick (see
                # Monitor._step_acute_pneumonia),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An
                # overlapping event only extends
                # the window and refreshes the
                # config, like the pyelonephritis
                # above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.acute_pneumonia_until = ev.end
                    m.acute_pneumonia_cfg = (
                        ev.acute_pneumonia
                    )
            elif ev.type == "copd_exacerbation":
                # Inflamed, narrowed airways and
                # air trapping worsen ventilation
                # for the window: breathing, heart
                # rate, and pressures climb,
                # saturation falls. The monitor
                # holds the COPD-exacerbation end
                # and the config; the drift itself
                # grows and recovers in the
                # monitor tick (see
                # Monitor._step_copd_exacerbation),
                # with no device to gate on — any
                # patient can have it, so every
                # targeted bed drifts. An
                # overlapping event only extends
                # the window and refreshes the
                # config, like the acute pneumonia
                # above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.copd_exacerbation_until = ev.end
                    m.copd_exacerbation_cfg = (
                        ev.copd_exacerbation
                    )
            elif ev.type == "acute_heart_failure":
                # a failing left ventricle floods the lungs with pulmonary oedema
                # for the window: breathing, heart
                # rate, and pressures climb,
                # saturation falls. The monitor
                # holds the acute-heart-failure end
                # and the config; the drift itself
                # grows and recovers in the
                # monitor tick (see
                # Monitor._step_acute_heart_failure),
                # with no device to gate on — any
                # patient can have it, so every
                # targeted bed drifts. An
                # overlapping event only extends
                # the window and refreshes the
                # config, like the COPD exacerbation
                # above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.acute_heart_failure_until = ev.end
                    m.acute_heart_failure_cfg = (
                        ev.acute_heart_failure
                    )
            elif ev.type == "alcohol_withdrawal":
                # abrupt abstinence unleashes a
                # sympathetic surge for the window:
                # heart rate, pressures, breathing,
                # and temperature climb, saturation
                # slips. The monitor
                # holds the alcohol-withdrawal end
                # and the config; the drift itself
                # grows and recovers in the
                # monitor tick (see
                # Monitor._step_alcohol_withdrawal),
                # with no device to gate on — any
                # patient can have it, so every
                # targeted bed drifts. An
                # overlapping event only extends
                # the window and refreshes the
                # config, like the acute heart failure
                # above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.alcohol_withdrawal_until = ev.end
                    m.alcohol_withdrawal_cfg = (
                        ev.alcohol_withdrawal
                    )
            elif ev.type == "bowel_obstruction":
                # a blocked bowel traps fluid and
                # gas for the window: heart rate,
                # breathing, and temperature climb,
                # pressures and saturation fall.
                # The monitor
                # holds the bowel-obstruction end
                # and the config; the drift itself
                # grows and recovers in the
                # monitor tick (see
                # Monitor._step_bowel_obstruction),
                # with no device to gate on — any
                # patient can have it, so every
                # targeted bed drifts. An
                # overlapping event only extends
                # the window and refreshes the
                # config, like the alcohol withdrawal
                # above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.bowel_obstruction_until = ev.end
                    m.bowel_obstruction_cfg = (
                        ev.bowel_obstruction
                    )
            elif ev.type == "acute_kidney_injury":
                # failing kidneys stop clearing
                # fluid, acid, and potassium for
                # the window: heart rate,
                # breathing, pressures, and
                # temperature climb, saturation
                # falls. The monitor holds the
                # acute-kidney-injury end and the
                # config; the drift itself grows
                # and recovers in the monitor tick
                # (see
                # Monitor._step_acute_kidney_injury),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An
                # overlapping event only extends
                # the window and refreshes the
                # config, like the bowel
                # obstruction above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.acute_kidney_injury_until = ev.end
                    m.acute_kidney_injury_cfg = (
                        ev.acute_kidney_injury
                    )
            elif ev.type == "acute_liver_failure":
                # the failing liver stops clearing
                # toxins, ammonia, and lactate
                # for the window: heart rate,
                # breathing, and temperature climb,
                # pressures and saturation fall.
                # The monitor holds the
                # acute_liver_failure end and the
                # config; the drift itself grows
                # and recovers in the monitor tick
                # (see
                # Monitor._step_acute_liver_failure),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An
                # overlapping event only extends
                # the window and refreshes the
                # config, like the acute kidney
                # injury above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.acute_liver_failure_until = ev.end
                    m.acute_liver_failure_cfg = (
                        ev.acute_liver_failure
                    )
            elif ev.type == "necrotizing_fasciitis":
                # infection destroys fascia and soft
                # tissue and releases toxins
                # for the window: heart rate,
                # breathing, and temperature climb,
                # pressures and saturation fall.
                # The monitor holds the
                # necrotizing_fasciitis end and the
                # config; the drift itself grows
                # and recovers in the monitor tick
                # (see
                # Monitor._step_necrotizing_fasciitis),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An
                # overlapping event only extends
                # the window and refreshes the
                # config, like the acute kidney
                # injury above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.necrotizing_fasciitis_until = ev.end
                    m.necrotizing_fasciitis_cfg = (
                        ev.necrotizing_fasciitis
                    )
            elif ev.type == "toxic_shock_syndrome":
                # toxins flood the patient's whole
                # circulation and dilate vessels
                # for the window: heart rate,
                # breathing, and temperature climb,
                # pressures and saturation fall.
                # The monitor holds the
                # toxic_shock_syndrome end and the
                # config; the drift itself grows
                # and recovers in the monitor tick
                # (see
                # Monitor._step_toxic_shock_syndrome),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An
                # overlapping event only extends
                # the window and refreshes the
                # config, like the acute kidney
                # injury above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.toxic_shock_syndrome_until = ev.end
                    m.toxic_shock_syndrome_cfg = (
                        ev.toxic_shock_syndrome
                    )
            elif ev.type == "myxedema_coma":
                # severe hypothyroidism slows
                # metabolism and blunts ventilatory
                # drive for the window: heart rate,
                # breathing, temperature, pressures,
                # and saturation all fall. The
                # monitor holds the myxedema_coma
                # end and the config; the drift
                # itself grows and recovers in the
                # monitor tick (see
                # Monitor._step_myxedema_coma),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An
                # overlapping event only extends
                # the window and refreshes the
                # config, like the toxic shock
                # syndrome above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.myxedema_coma_until = ev.end
                    m.myxedema_coma_cfg = (
                        ev.myxedema_coma
                    )
            elif ev.type == "acute_respiratory_distress_syndrome":
                # inflamed, fluid-filled alveoli
                # impair gas exchange for the
                # window: breathing, heart rate,
                # and temperature climb while
                # saturation and pressures fall.
                # The monitor holds the
                # acute_respiratory_distress_syndrome
                # end and the config; the drift
                # itself grows and recovers in the
                # monitor tick (see
                # Monitor._step_acute_respiratory_distress_syndrome),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An
                # overlapping event only extends
                # the window and refreshes the
                # config, like the myxedema coma
                # above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.acute_respiratory_distress_syndrome_until = ev.end
                    m.acute_respiratory_distress_syndrome_cfg = (
                        ev.acute_respiratory_distress_syndrome
                    )
            elif ev.type == "hypertensive_emergency":
                # blood pressure surges past
                # autoregulation for the
                # window: pressures, breathing,
                # heart rate, and temperature climb
                # while the saturation falls.
                # The monitor holds the
                # hypertensive_emergency
                # end and the config; the drift
                # itself grows and recovers in the
                # monitor tick (see
                # Monitor._step_hypertensive_emergency),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An
                # overlapping event only extends
                # the window and refreshes the
                # config, like the acute respiratory
                # above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.hypertensive_emergency_until = ev.end
                    m.hypertensive_emergency_cfg = (
                        ev.hypertensive_emergency
                    )
            elif ev.type == "neuroleptic_malignant_syndrome":
                # dopamine blockade sets off
                # lead-pipe rigidity and autonomic
                # instability for the window:
                # temperature, heart and
                # respiratory rates, and pressures
                # climb while the saturation
                # falls. The monitor holds the
                # neuroleptic_malignant_syndrome
                # end and the config; the drift
                # itself grows and recovers in the
                # monitor tick (see
                # Monitor._step_neuroleptic_malignant_syndrome),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An
                # overlapping event only extends
                # the window and refreshes the
                # config, like the hypertensive
                # emergency above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.neuroleptic_malignant_syndrome_until = ev.end
                    m.neuroleptic_malignant_syndrome_cfg = (
                        ev.neuroleptic_malignant_syndrome
                    )
            elif ev.type == "acute_mesenteric_ischemia":
                # a mesenteric arterial
                # occlusion starves the bowel
                # of blood for the window:
                # heart and respiratory rates
                # and temperature climb while
                # the pressures and saturation
                # fall. The monitor holds the
                # acute_mesenteric_ischemia
                # end and the config; the drift
                # itself grows and recovers in
                # the monitor tick (see
                # Monitor._step_acute_mesenteric_ischemia),
                # with no device to gate on —
                # any patient can develop it,
                # so every targeted bed drifts.
                # An overlapping event only
                # extends the window and
                # refreshes the config, like
                # the neuroleptic malignant
                # syndrome above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.acute_mesenteric_ischemia_until = ev.end
                    m.acute_mesenteric_ischemia_cfg = (
                        ev.acute_mesenteric_ischemia
                    )
            elif ev.type == "acute_cholangitis":
                # a blocked bile duct traps
                # infected bile
                # under pressure for the window:
                # heart and respiratory rates
                # and temperature climb while
                # the pressures and saturation
                # fall. The monitor holds the
                # acute_cholangitis
                # end and the config; the drift
                # itself grows and recovers in
                # the monitor tick (see
                # Monitor._step_acute_cholangitis),
                # with no device to gate on —
                # any patient can develop it,
                # so every targeted bed drifts.
                # An overlapping event only
                # extends the window and
                # refreshes the config, like
                # the neuroleptic malignant
                # syndrome above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.acute_cholangitis_until = ev.end
                    m.acute_cholangitis_cfg = (
                        ev.acute_cholangitis
                    )
            elif ev.type == "hemolytic_transfusion_reaction":
                # an incompatible transfusion
                # destroys transfused red cells
                # for the window:
                # heart and respiratory rates
                # and temperature climb while
                # the pressures and saturation
                # fall. The monitor holds the
                # hemolytic_transfusion_reaction
                # end and the config; the drift
                # itself grows and recovers in
                # the monitor tick (see
                # Monitor._step_hemolytic_transfusion_reaction),
                # with no device to gate on —
                # any patient can develop it,
                # so every targeted bed drifts.
                # An overlapping event only
                # extends the window and
                # refreshes the config, like
                # the neuroleptic malignant
                # syndrome above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.hemolytic_transfusion_reaction_until = ev.end
                    m.hemolytic_transfusion_reaction_cfg = (
                        ev.hemolytic_transfusion_reaction
                    )
            elif ev.type == "rhabdomyolysis":
                # broken-down muscle releases
                # myoglobin, potassium, and acid
                # for the window: heart rate,
                # breathing, and temperature climb,
                # pressures and saturation fall.
                # The monitor holds the
                # rhabdomyolysis end and the
                # config; the drift itself grows
                # and recovers in the monitor tick
                # (see
                # Monitor._step_rhabdomyolysis),
                # with no device to gate on — any
                # patient can develop it, so every
                # targeted bed drifts. An
                # overlapping event only extends
                # the window and refreshes the
                # config, like the acute kidney
                # injury above.
                for b in ev.targets(ward):
                    m = ward.monitors[b]
                    m.rhabdomyolysis_until = ev.end
                    m.rhabdomyolysis_cfg = (
                        ev.rhabdomyolysis
                    )
            elif ev.type == "dropout":
                for b in ev.targets(ward):
                    ward.monitors[b].offline_until = ev.end
            elif ev.type == "stale":
                for b in ev.targets(ward):
                    ward.monitors[b].stale_until = ev.end
            elif ev.type == "alarm_storm":
                for b in ev.targets(ward):
                    ward.monitors[b].alarm_until = ev.end
