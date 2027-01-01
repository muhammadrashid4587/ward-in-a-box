"""CLI: run a ward scenario file, or an ad-hoc ward."""

import argparse
import json
import sys

from .alert_hooks import (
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
from .chaos import ChaosEvent
from .discharge import DischargePlanner
from .escalation import validate_news2_staffing_escalation
from .labs import validate_lab
from .news2 import (
    validate_consciousness,
    validate_consciousness_dynamics,
    validate_news2_trend,
)
from .readiness import DischargeReadiness
from .recorder import Recorder, iter_ticks, summarize
from .server import serve
from .staffing import Staffing
from .timeline import Timeline, TimelinePhase
from .triage import TriageQueue
from .meds import validate_med
from .vitals import PROFILES, validate_acuity
from .ward import Ward, validate_alarm_storm


def load_scenario(path):
    """Load and validate a scenario JSON file."""
    with open(path) as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("scenario must be a JSON object")
    beds = data.get("beds", 12)
    rate = data.get("rate_hz", 1.0)
    profiles = []
    acuities = []
    oxygen = []
    infusions = []
    ventilators = []
    dialysis = []
    consciousness = []
    consciousness_dynamics = []
    meds = []
    labs = []
    for i, p in enumerate(data.get("patients", [])):
        profile = p.get("profile", "stable") if isinstance(p, dict) else p
        if profile not in PROFILES:
            raise ValueError("patient %d: unknown profile: %r" % (i, profile))
        profiles.append(profile)
        acuity = p.get("acuity", 3) if isinstance(p, dict) else 3
        try:
            validate_acuity(acuity)
        except ValueError:
            raise ValueError("patient %d: acuity must be an int in 1..4, got %r" % (i, acuity))
        acuities.append(acuity)
        on_oxygen = p.get("on_oxygen", False) if isinstance(p, dict) else False
        if not isinstance(on_oxygen, bool):
            raise ValueError(
                "patient %d: on_oxygen must be a bool, got %r" % (i, on_oxygen)
            )
        oxygen.append(on_oxygen)
        infusion = p.get("infusion") if isinstance(p, dict) else None
        if infusion is not None and (
            not isinstance(infusion, str) or not infusion.strip()
        ):
            raise ValueError(
                "patient %d: infusion must be a medication name, got %r"
                % (i, infusion)
            )
        infusions.append(
            infusion.strip().lower() if isinstance(infusion, str) else None
        )
        on_ventilator = (
            p.get("ventilator", False) if isinstance(p, dict) else False
        )
        if not isinstance(on_ventilator, bool):
            raise ValueError(
                "patient %d: ventilator must be a bool, got %r"
                % (i, on_ventilator)
            )
        ventilators.append(on_ventilator)
        on_dialysis = (
            p.get("dialysis", False) if isinstance(p, dict) else False
        )
        if not isinstance(on_dialysis, bool):
            raise ValueError(
                "patient %d: dialysis must be a bool, got %r"
                % (i, on_dialysis)
            )
        dialysis.append(on_dialysis)
        level = p.get("consciousness", "alert") if isinstance(p, dict) else "alert"
        try:
            validate_consciousness(level)
        except ValueError:
            raise ValueError(
                "patient %d: consciousness must be one of alert, confusion, voice, pain, unresponsive, got %r"
                % (i, level)
            )
        consciousness.append(level)
        dynamics = p.get("consciousness_dynamics") if isinstance(p, dict) else None
        try:
            consciousness_dynamics.append(
                validate_consciousness_dynamics(dynamics)
            )
        except ValueError as e:
            raise ValueError("patient %d: %s" % (i, e))
        bed_meds = p.get("meds", []) if isinstance(p, dict) else []
        if not isinstance(bed_meds, list):
            raise ValueError("patient %d: meds must be a list" % i)
        try:
            meds.append([validate_med(m) for m in bed_meds])
        except ValueError as e:
            raise ValueError("patient %d: %s" % (i, e))
        names = [m["name"].lower() for m in meds[-1]]
        if len(set(names)) != len(names):
            raise ValueError("patient %d: duplicate medication names" % i)
        bed_labs = p.get("labs", []) if isinstance(p, dict) else []
        if not isinstance(bed_labs, list):
            raise ValueError("patient %d: labs must be a list" % i)
        try:
            labs.append([validate_lab(l) for l in bed_labs])
        except ValueError as e:
            raise ValueError("patient %d: %s" % (i, e))
        lab_names = [l["name"].lower() for l in labs[-1]]
        if len(set(lab_names)) != len(lab_names):
            raise ValueError("patient %d: duplicate lab names" % i)
    chaos = []
    for i, ev in enumerate(data.get("chaos", [])):
        if not isinstance(ev, dict):
            raise ValueError("chaos event %d: must be an object" % i)
        try:
            chaos.append(
                ChaosEvent(
                    ev["type"],
                    ev["at"],
                    ev.get("duration"),
                    bed=ev.get("bed"),
                    beds=ev.get("beds"),
                    med=ev.get("med"),
                    drift=ev.get("drift"),
                    shortage=ev.get("shortage"),
                    reason=ev.get("reason"),
                    oxygen=ev.get("oxygen"),
                    power=ev.get("power"),
                    network=ev.get("network"),
                    medication=ev.get("medication"),
                    pump=ev.get("pump"),
                    lab=ev.get("lab"),
                    ventilator=ev.get("ventilator"),
                    dialysis=ev.get("dialysis"),
                    cardiac_arrest=ev.get("cardiac_arrest"),
                    sepsis=ev.get("sepsis"),
                    anaphylaxis=ev.get("anaphylaxis"),
                    hemorrhage=ev.get("hemorrhage"),
                    cold_exposure=ev.get("cold_exposure"),
                    heat_exposure=ev.get("heat_exposure"),
                    smoke_inhalation=ev.get("smoke_inhalation"),
                    opioid_overdose=ev.get("opioid_overdose"),
                    pulmonary_embolism=ev.get(
                        "pulmonary_embolism"
                    ),
                    stroke=ev.get("stroke"),
                    hypoglycemia=ev.get("hypoglycemia"),
                    hyperkalemia=ev.get("hyperkalemia"),
                    status_epilepticus=ev.get(
                        "status_epilepticus"
                    ),
                    diabetic_ketoacidosis=ev.get(
                        "diabetic_ketoacidosis"
                    ),
                    thyroid_storm=ev.get("thyroid_storm"),
                    malignant_hyperthermia=ev.get(
                        "malignant_hyperthermia"
                    ),
                    tension_pneumothorax=ev.get(
                        "tension_pneumothorax"
                    ),
                    adrenal_crisis=ev.get(
                        "adrenal_crisis"
                    ),
                    cardiogenic_shock=ev.get(
                        "cardiogenic_shock"
                    ),
                    pericardial_tamponade=ev.get(
                        "pericardial_tamponade"
                    ),
                    asthma_exacerbation=ev.get(
                        "asthma_exacerbation"
                    ),
                    serotonin_syndrome=ev.get(
                        "serotonin_syndrome"
                    ),
                    myocardial_infarction=ev.get(
                        "myocardial_infarction"
                    ),
                    aortic_dissection=ev.get(
                        "aortic_dissection"
                    ),
                    carbon_monoxide_poisoning=ev.get(
                        "carbon_monoxide_poisoning"
                    ),
                    bacterial_meningitis=ev.get(
                        "bacterial_meningitis"
                    ),
                    acute_pancreatitis=ev.get(
                        "acute_pancreatitis"
                    ),
                    acute_cholecystitis=ev.get(
                        "acute_cholecystitis"
                    ),
                    acute_appendicitis=ev.get(
                        "acute_appendicitis"
                    ),
                    acute_diverticulitis=ev.get(
                        "acute_diverticulitis"
                    ),
                    pyelonephritis=ev.get(
                        "pyelonephritis"
                    ),
                    acute_pneumonia=ev.get(
                        "acute_pneumonia"
                    ),
                    copd_exacerbation=ev.get(
                        "copd_exacerbation"
                    ),
                    acute_heart_failure=ev.get(
                        "acute_heart_failure"
                    ),
                    alcohol_withdrawal=ev.get(
                        "alcohol_withdrawal"
                    ),
                    bowel_obstruction=ev.get(
                        "bowel_obstruction"
                    ),
                    acute_kidney_injury=ev.get(
                        "acute_kidney_injury"
                    ),
                    acute_liver_failure=ev.get(
                        "acute_liver_failure"
                    ),
                    necrotizing_fasciitis=ev.get(
                        "necrotizing_fasciitis"
                    ),
                    toxic_shock_syndrome=ev.get(
                        "toxic_shock_syndrome"
                    ),
                    myxedema_coma=ev.get(
                        "myxedema_coma"
                    ),
                    acute_respiratory_distress_syndrome=ev.get(
                        "acute_respiratory_distress_syndrome"
                    ),
                    hypertensive_emergency=ev.get(
                        "hypertensive_emergency"
                    ),
                    neuroleptic_malignant_syndrome=ev.get(
                        "neuroleptic_malignant_syndrome"
                    ),
                    acute_mesenteric_ischemia=ev.get(
                        "acute_mesenteric_ischemia"
                    ),
                    acute_cholangitis=ev.get(
                        "acute_cholangitis"
                    ),
                    hemolytic_transfusion_reaction=ev.get(
                        "hemolytic_transfusion_reaction"
                    ),
                    rhabdomyolysis=ev.get(
                        "rhabdomyolysis"
                    ),
                )
            )
        except KeyError as e:
            raise ValueError("chaos event %d: missing %s" % (i, e))
        except ValueError as e:
            raise ValueError("chaos event %d: %s" % (i, e))
    timeline = None
    if "timeline" in data:
        phases = []
        for i, ph in enumerate(data.get("timeline") or []):
            if not isinstance(ph, dict):
                raise ValueError("timeline phase %d: must be an object" % i)
            try:
                phases.append(
                    TimelinePhase(ph["at"], ph["beds"], ramp_s=ph.get("ramp_s", 0))
                )
            except KeyError as e:
                raise ValueError("timeline phase %d: missing %s" % (i, e))
        timeline = Timeline(phases)
    staffing = None
    if "staffing" in data:
        if not isinstance(data["staffing"], dict):
            raise ValueError("staffing must be an object")
        try:
            staffing = Staffing(**data["staffing"])
        except (TypeError, ValueError) as e:
            raise ValueError("staffing: %s" % e)
    cleaning_s = data.get("cleaning_s", 30.0)
    if not isinstance(cleaning_s, (int, float)) or cleaning_s <= 0:
        raise ValueError("cleaning_s must be > 0")
    cleaning_capacity = data.get("cleaning_capacity")
    if cleaning_capacity is not None and (
        not isinstance(cleaning_capacity, int)
        or isinstance(cleaning_capacity, bool)
        or cleaning_capacity < 1
    ):
        raise ValueError(
            "cleaning_capacity must be an int >= 1, got %r"
            % (cleaning_capacity,)
        )
    triage = None
    if "triage" in data:
        if not isinstance(data["triage"], dict):
            raise ValueError("triage must be an object")
        try:
            triage = TriageQueue(**data["triage"])
        except (TypeError, ValueError) as e:
            raise ValueError("triage: %s" % e)
    discharge_planning = None
    if "discharge_planning" in data:
        if not isinstance(data["discharge_planning"], dict):
            raise ValueError("discharge_planning must be an object")
        try:
            discharge_planning = DischargePlanner(**data["discharge_planning"])
        except (TypeError, ValueError) as e:
            raise ValueError("discharge_planning: %s" % e)
    discharge_readiness = None
    if "discharge_readiness" in data:
        if not isinstance(data["discharge_readiness"], dict):
            raise ValueError("discharge_readiness must be an object")
        try:
            discharge_readiness = DischargeReadiness(
                **data["discharge_readiness"]
            )
        except (TypeError, ValueError) as e:
            raise ValueError("discharge_readiness: %s" % e)
    news2_trend = None
    if "news2_trend" in data:
        if not isinstance(data["news2_trend"], dict):
            raise ValueError("news2_trend must be an object")
        try:
            news2_trend = validate_news2_trend(data["news2_trend"])
        except ValueError as e:
            raise ValueError("news2_trend: %s" % e)
    news2_staffing_escalation = None
    if "news2_staffing_escalation" in data:
        if not isinstance(data["news2_staffing_escalation"], dict):
            raise ValueError("news2_staffing_escalation must be an object")
        try:
            news2_staffing_escalation = (
                validate_news2_staffing_escalation(
                    data["news2_staffing_escalation"]
                )
            )
        except ValueError as e:
            raise ValueError("news2_staffing_escalation: %s" % e)
    trend_alert_hooks = None
    if "trend_alert_hooks" in data:
        if not isinstance(data["trend_alert_hooks"], dict):
            raise ValueError("trend_alert_hooks must be an object")
        try:
            trend_alert_hooks = validate_trend_alert_hooks(
                data["trend_alert_hooks"]
            )
        except ValueError as e:
            raise ValueError("trend_alert_hooks: %s" % e)
    escalation_hooks = None
    if "escalation_hooks" in data:
        if not isinstance(data["escalation_hooks"], dict):
            raise ValueError("escalation_hooks must be an object")
        try:
            escalation_hooks = validate_escalation_hooks(
                data["escalation_hooks"]
            )
        except ValueError as e:
            raise ValueError("escalation_hooks: %s" % e)
    boarding_full_hooks = None
    if "boarding_full_hooks" in data:
        if not isinstance(data["boarding_full_hooks"], dict):
            raise ValueError("boarding_full_hooks must be an object")
        try:
            boarding_full_hooks = validate_boarding_full_hooks(
                data["boarding_full_hooks"]
            )
        except ValueError as e:
            raise ValueError("boarding_full_hooks: %s" % e)
    wait_time_hooks = None
    if "wait_time_hooks" in data:
        if not isinstance(data["wait_time_hooks"], dict):
            raise ValueError("wait_time_hooks must be an object")
        try:
            wait_time_hooks = validate_wait_time_hooks(
                data["wait_time_hooks"]
            )
        except ValueError as e:
            raise ValueError("wait_time_hooks: %s" % e)
    missed_dose_hooks = None
    if "missed_dose_hooks" in data:
        if not isinstance(data["missed_dose_hooks"], dict):
            raise ValueError("missed_dose_hooks must be an object")
        try:
            missed_dose_hooks = validate_missed_dose_hooks(
                data["missed_dose_hooks"]
            )
        except ValueError as e:
            raise ValueError("missed_dose_hooks: %s" % e)
    discharge_readiness_hooks = None
    if "discharge_readiness_hooks" in data:
        if not isinstance(data["discharge_readiness_hooks"], dict):
            raise ValueError("discharge_readiness_hooks must be an object")
        try:
            discharge_readiness_hooks = (
                validate_discharge_readiness_hooks(
                    data["discharge_readiness_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError("discharge_readiness_hooks: %s" % e)
    discharge_priority_hooks = None
    if "discharge_priority_hooks" in data:
        if not isinstance(data["discharge_priority_hooks"], dict):
            raise ValueError("discharge_priority_hooks must be an object")
        try:
            discharge_priority_hooks = (
                validate_discharge_priority_hooks(
                    data["discharge_priority_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError("discharge_priority_hooks: %s" % e)
    oxygen_outage_hooks = None
    if "oxygen_outage_hooks" in data:
        if not isinstance(data["oxygen_outage_hooks"], dict):
            raise ValueError("oxygen_outage_hooks must be an object")
        try:
            oxygen_outage_hooks = validate_oxygen_outage_hooks(
                data["oxygen_outage_hooks"]
            )
        except ValueError as e:
            raise ValueError("oxygen_outage_hooks: %s" % e)
    power_outage_hooks = None
    if "power_outage_hooks" in data:
        if not isinstance(data["power_outage_hooks"], dict):
            raise ValueError("power_outage_hooks must be an object")
        try:
            power_outage_hooks = validate_power_outage_hooks(
                data["power_outage_hooks"]
            )
        except ValueError as e:
            raise ValueError("power_outage_hooks: %s" % e)
    sensor_drift_hooks = None
    if "sensor_drift_hooks" in data:
        if not isinstance(data["sensor_drift_hooks"], dict):
            raise ValueError("sensor_drift_hooks must be an object")
        try:
            sensor_drift_hooks = validate_sensor_drift_hooks(
                data["sensor_drift_hooks"]
            )
        except ValueError as e:
            raise ValueError("sensor_drift_hooks: %s" % e)
    bed_blocker_hooks = None
    if "bed_blocker_hooks" in data:
        if not isinstance(data["bed_blocker_hooks"], dict):
            raise ValueError("bed_blocker_hooks must be an object")
        try:
            bed_blocker_hooks = validate_bed_blocker_hooks(
                data["bed_blocker_hooks"]
            )
        except ValueError as e:
            raise ValueError("bed_blocker_hooks: %s" % e)
    network_outage_hooks = None
    if "network_outage_hooks" in data:
        if not isinstance(data["network_outage_hooks"], dict):
            raise ValueError("network_outage_hooks must be an object")
        try:
            network_outage_hooks = validate_network_outage_hooks(
                data["network_outage_hooks"]
            )
        except ValueError as e:
            raise ValueError("network_outage_hooks: %s" % e)
    medication_stockout_hooks = None
    if "medication_stockout_hooks" in data:
        if not isinstance(data["medication_stockout_hooks"], dict):
            raise ValueError("medication_stockout_hooks must be an object")
        try:
            medication_stockout_hooks = (
                validate_medication_stockout_hooks(
                    data["medication_stockout_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError("medication_stockout_hooks: %s" % e)
    pump_failure_hooks = None
    if "pump_failure_hooks" in data:
        if not isinstance(data["pump_failure_hooks"], dict):
            raise ValueError("pump_failure_hooks must be an object")
        try:
            pump_failure_hooks = validate_pump_failure_hooks(
                data["pump_failure_hooks"]
            )
        except ValueError as e:
            raise ValueError("pump_failure_hooks: %s" % e)
    lab_delay_hooks = None
    if "lab_delay_hooks" in data:
        if not isinstance(data["lab_delay_hooks"], dict):
            raise ValueError("lab_delay_hooks must be an object")
        try:
            lab_delay_hooks = validate_lab_delay_hooks(
                data["lab_delay_hooks"]
            )
        except ValueError as e:
            raise ValueError("lab_delay_hooks: %s" % e)
    lab_overdue_hooks = None
    if "lab_overdue_hooks" in data:
        if not isinstance(data["lab_overdue_hooks"], dict):
            raise ValueError("lab_overdue_hooks must be an object")
        try:
            lab_overdue_hooks = validate_lab_overdue_hooks(
                data["lab_overdue_hooks"]
            )
        except ValueError as e:
            raise ValueError("lab_overdue_hooks: %s" % e)
    ventilator_failure_hooks = None
    if "ventilator_failure_hooks" in data:
        if not isinstance(data["ventilator_failure_hooks"], dict):
            raise ValueError(
                "ventilator_failure_hooks must be an object"
            )
        try:
            ventilator_failure_hooks = (
                validate_ventilator_failure_hooks(
                    data["ventilator_failure_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "ventilator_failure_hooks: %s" % e
            )
    dialysis_failure_hooks = None
    if "dialysis_failure_hooks" in data:
        if not isinstance(data["dialysis_failure_hooks"], dict):
            raise ValueError(
                "dialysis_failure_hooks must be an object"
            )
        try:
            dialysis_failure_hooks = (
                validate_dialysis_failure_hooks(
                    data["dialysis_failure_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "dialysis_failure_hooks: %s" % e
            )
    cardiac_arrest_hooks = None
    if "cardiac_arrest_hooks" in data:
        if not isinstance(data["cardiac_arrest_hooks"], dict):
            raise ValueError(
                "cardiac_arrest_hooks must be an object"
            )
        try:
            cardiac_arrest_hooks = (
                validate_cardiac_arrest_hooks(
                    data["cardiac_arrest_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "cardiac_arrest_hooks: %s" % e
            )
    stale_hooks = None
    if "stale_hooks" in data:
        if not isinstance(data["stale_hooks"], dict):
            raise ValueError(
                "stale_hooks must be an object"
            )
        try:
            stale_hooks = (
                validate_stale_hooks(
                    data["stale_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "stale_hooks: %s" % e
            )
    sepsis_hooks = None
    if "sepsis_hooks" in data:
        if not isinstance(data["sepsis_hooks"], dict):
            raise ValueError(
                "sepsis_hooks must be an object"
            )
        try:
            sepsis_hooks = (
                validate_sepsis_hooks(
                    data["sepsis_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "sepsis_hooks: %s" % e
            )
    anaphylaxis_hooks = None
    if "anaphylaxis_hooks" in data:
        if not isinstance(data["anaphylaxis_hooks"], dict):
            raise ValueError(
                "anaphylaxis_hooks must be an object"
            )
        try:
            anaphylaxis_hooks = (
                validate_anaphylaxis_hooks(
                    data["anaphylaxis_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "anaphylaxis_hooks: %s" % e
            )
    hemorrhage_hooks = None
    if "hemorrhage_hooks" in data:
        if not isinstance(data["hemorrhage_hooks"], dict):
            raise ValueError(
                "hemorrhage_hooks must be an object"
            )
        try:
            hemorrhage_hooks = (
                validate_hemorrhage_hooks(
                    data["hemorrhage_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "hemorrhage_hooks: %s" % e
            )
    cold_exposure_hooks = None
    if "cold_exposure_hooks" in data:
        if not isinstance(data["cold_exposure_hooks"], dict):
            raise ValueError(
                "cold_exposure_hooks must be an object"
            )
        try:
            cold_exposure_hooks = (
                validate_cold_exposure_hooks(
                    data["cold_exposure_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "cold_exposure_hooks: %s" % e
            )
    heat_exposure_hooks = None
    if "heat_exposure_hooks" in data:
        if not isinstance(data["heat_exposure_hooks"], dict):
            raise ValueError(
                "heat_exposure_hooks must be an object"
            )
        try:
            heat_exposure_hooks = (
                validate_heat_exposure_hooks(
                    data["heat_exposure_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "heat_exposure_hooks: %s" % e
            )
    smoke_inhalation_hooks = None
    if "smoke_inhalation_hooks" in data:
        if not isinstance(
            data["smoke_inhalation_hooks"], dict
        ):
            raise ValueError(
                "smoke_inhalation_hooks must be an object"
            )
        try:
            smoke_inhalation_hooks = (
                validate_smoke_inhalation_hooks(
                    data["smoke_inhalation_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "smoke_inhalation_hooks: %s" % e
            )
    opioid_overdose_hooks = None
    if "opioid_overdose_hooks" in data:
        if not isinstance(
            data["opioid_overdose_hooks"], dict
        ):
            raise ValueError(
                "opioid_overdose_hooks must be an object"
            )
        try:
            opioid_overdose_hooks = (
                validate_opioid_overdose_hooks(
                    data["opioid_overdose_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "opioid_overdose_hooks: %s" % e
            )
    pulmonary_embolism_hooks = None
    if "pulmonary_embolism_hooks" in data:
        if not isinstance(
            data["pulmonary_embolism_hooks"], dict
        ):
            raise ValueError(
                "pulmonary_embolism_hooks must be an object"
            )
        try:
            pulmonary_embolism_hooks = (
                validate_pulmonary_embolism_hooks(
                    data["pulmonary_embolism_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "pulmonary_embolism_hooks: %s" % e
            )
    stroke_hooks = None
    if "stroke_hooks" in data:
        if not isinstance(data["stroke_hooks"], dict):
            raise ValueError(
                "stroke_hooks must be an object"
            )
        try:
            stroke_hooks = validate_stroke_hooks(
                data["stroke_hooks"]
            )
        except ValueError as e:
            raise ValueError("stroke_hooks: %s" % e)
    hypoglycemia_hooks = None
    if "hypoglycemia_hooks" in data:
        if not isinstance(data["hypoglycemia_hooks"], dict):
            raise ValueError(
                "hypoglycemia_hooks must be an object"
            )
        try:
            hypoglycemia_hooks = validate_hypoglycemia_hooks(
                data["hypoglycemia_hooks"]
            )
        except ValueError as e:
            raise ValueError(
                "hypoglycemia_hooks: %s" % e
            )
    hyperkalemia_hooks = None
    if "hyperkalemia_hooks" in data:
        if not isinstance(data["hyperkalemia_hooks"], dict):
            raise ValueError(
                "hyperkalemia_hooks must be an object"
            )
        try:
            hyperkalemia_hooks = validate_hyperkalemia_hooks(
                data["hyperkalemia_hooks"]
            )
        except ValueError as e:
            raise ValueError(
                "hyperkalemia_hooks: %s" % e
            )
    status_epilepticus_hooks = None
    if "status_epilepticus_hooks" in data:
        if not isinstance(data["status_epilepticus_hooks"], dict):
            raise ValueError(
                "status_epilepticus_hooks must be an object"
            )
        try:
            status_epilepticus_hooks = validate_status_epilepticus_hooks(
                data["status_epilepticus_hooks"]
            )
        except ValueError as e:
            raise ValueError(
                "status_epilepticus_hooks: %s" % e
            )
    diabetic_ketoacidosis_hooks = None
    if "diabetic_ketoacidosis_hooks" in data:
        if not isinstance(
            data["diabetic_ketoacidosis_hooks"], dict
        ):
            raise ValueError(
                "diabetic_ketoacidosis_hooks must be an object"
            )
        try:
            diabetic_ketoacidosis_hooks = (
                validate_diabetic_ketoacidosis_hooks(
                    data["diabetic_ketoacidosis_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "diabetic_ketoacidosis_hooks: %s" % e
            )
    thyroid_storm_hooks = None
    if "thyroid_storm_hooks" in data:
        if not isinstance(
            data["thyroid_storm_hooks"], dict
        ):
            raise ValueError(
                "thyroid_storm_hooks must be an object"
            )
        try:
            thyroid_storm_hooks = (
                validate_thyroid_storm_hooks(
                    data["thyroid_storm_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "thyroid_storm_hooks: %s" % e
            )
    malignant_hyperthermia_hooks = None
    if "malignant_hyperthermia_hooks" in data:
        if not isinstance(
            data["malignant_hyperthermia_hooks"], dict
        ):
            raise ValueError(
                "malignant_hyperthermia_hooks must be an object"
            )
        try:
            malignant_hyperthermia_hooks = (
                validate_malignant_hyperthermia_hooks(
                    data["malignant_hyperthermia_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "malignant_hyperthermia_hooks: %s" % e
            )
    tension_pneumothorax_hooks = None
    if "tension_pneumothorax_hooks" in data:
        if not isinstance(
            data["tension_pneumothorax_hooks"], dict
        ):
            raise ValueError(
                "tension_pneumothorax_hooks must be an object"
            )
        try:
            tension_pneumothorax_hooks = (
                validate_tension_pneumothorax_hooks(
                    data["tension_pneumothorax_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "tension_pneumothorax_hooks: %s" % e
            )
    adrenal_crisis_hooks = None
    if "adrenal_crisis_hooks" in data:
        if not isinstance(
            data["adrenal_crisis_hooks"], dict
        ):
            raise ValueError(
                "adrenal_crisis_hooks must be an object"
            )
        try:
            adrenal_crisis_hooks = (
                validate_adrenal_crisis_hooks(
                    data["adrenal_crisis_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "adrenal_crisis_hooks: %s" % e
            )
    cardiogenic_shock_hooks = None
    if "cardiogenic_shock_hooks" in data:
        if not isinstance(
            data["cardiogenic_shock_hooks"], dict
        ):
            raise ValueError(
                "cardiogenic_shock_hooks must be an object"
            )
        try:
            cardiogenic_shock_hooks = (
                validate_cardiogenic_shock_hooks(
                    data["cardiogenic_shock_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "cardiogenic_shock_hooks: %s" % e
            )
    pericardial_tamponade_hooks = None
    if "pericardial_tamponade_hooks" in data:
        if not isinstance(
            data["pericardial_tamponade_hooks"], dict
        ):
            raise ValueError(
                "pericardial_tamponade_hooks must be an object"
            )
        try:
            pericardial_tamponade_hooks = (
                validate_pericardial_tamponade_hooks(
                    data["pericardial_tamponade_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "pericardial_tamponade_hooks: %s" % e
            )
    asthma_exacerbation_hooks = None
    if "asthma_exacerbation_hooks" in data:
        if not isinstance(
            data["asthma_exacerbation_hooks"], dict
        ):
            raise ValueError(
                "asthma_exacerbation_hooks must be an object"
            )
        try:
            asthma_exacerbation_hooks = (
                validate_asthma_exacerbation_hooks(
                    data["asthma_exacerbation_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "asthma_exacerbation_hooks: %s" % e
            )
    serotonin_syndrome_hooks = None
    if "serotonin_syndrome_hooks" in data:
        if not isinstance(
            data["serotonin_syndrome_hooks"], dict
        ):
            raise ValueError(
                "serotonin_syndrome_hooks must be an object"
            )
        try:
            serotonin_syndrome_hooks = (
                validate_serotonin_syndrome_hooks(
                    data["serotonin_syndrome_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "serotonin_syndrome_hooks: %s" % e
            )
    myocardial_infarction_hooks = None
    if "myocardial_infarction_hooks" in data:
        if not isinstance(
            data["myocardial_infarction_hooks"], dict
        ):
            raise ValueError(
                "myocardial_infarction_hooks must be an object"
            )
        try:
            myocardial_infarction_hooks = (
                validate_myocardial_infarction_hooks(
                    data["myocardial_infarction_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "myocardial_infarction_hooks: %s" % e
            )
    aortic_dissection_hooks = None
    if "aortic_dissection_hooks" in data:
        if not isinstance(
            data["aortic_dissection_hooks"], dict
        ):
            raise ValueError(
                "aortic_dissection_hooks must be an object"
            )
        try:
            aortic_dissection_hooks = (
                validate_aortic_dissection_hooks(
                    data["aortic_dissection_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "aortic_dissection_hooks: %s" % e
            )
    carbon_monoxide_poisoning_hooks = None
    if "carbon_monoxide_poisoning_hooks" in data:
        if not isinstance(
            data["carbon_monoxide_poisoning_hooks"], dict
        ):
            raise ValueError(
                "carbon_monoxide_poisoning_hooks must be an object"
            )
        try:
            carbon_monoxide_poisoning_hooks = (
                validate_carbon_monoxide_poisoning_hooks(
                    data["carbon_monoxide_poisoning_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "carbon_monoxide_poisoning_hooks: %s" % e
            )
    bacterial_meningitis_hooks = None
    if "bacterial_meningitis_hooks" in data:
        if not isinstance(
            data["bacterial_meningitis_hooks"], dict
        ):
            raise ValueError(
                "bacterial_meningitis_hooks must be an object"
            )
        try:
            bacterial_meningitis_hooks = (
                validate_bacterial_meningitis_hooks(
                    data["bacterial_meningitis_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "bacterial_meningitis_hooks: %s" % e
            )
    acute_pancreatitis_hooks = None
    if "acute_pancreatitis_hooks" in data:
        if not isinstance(
            data["acute_pancreatitis_hooks"], dict
        ):
            raise ValueError(
                "acute_pancreatitis_hooks must be an object"
            )
        try:
            acute_pancreatitis_hooks = (
                validate_acute_pancreatitis_hooks(
                    data["acute_pancreatitis_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "acute_pancreatitis_hooks: %s" % e
            )
    acute_cholecystitis_hooks = None
    if "acute_cholecystitis_hooks" in data:
        if not isinstance(
            data["acute_cholecystitis_hooks"], dict
        ):
            raise ValueError(
                "acute_cholecystitis_hooks must be an object"
            )
        try:
            acute_cholecystitis_hooks = (
                validate_acute_cholecystitis_hooks(
                    data["acute_cholecystitis_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "acute_cholecystitis_hooks: %s" % e
            )
    acute_appendicitis_hooks = None
    if "acute_appendicitis_hooks" in data:
        if not isinstance(
            data["acute_appendicitis_hooks"], dict
        ):
            raise ValueError(
                "acute_appendicitis_hooks must be an object"
            )
        try:
            acute_appendicitis_hooks = (
                validate_acute_appendicitis_hooks(
                    data["acute_appendicitis_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "acute_appendicitis_hooks: %s" % e
            )
    acute_diverticulitis_hooks = None
    if "acute_diverticulitis_hooks" in data:
        if not isinstance(
            data["acute_diverticulitis_hooks"], dict
        ):
            raise ValueError(
                "acute_diverticulitis_hooks must be an object"
            )
        try:
            acute_diverticulitis_hooks = (
                validate_acute_diverticulitis_hooks(
                    data["acute_diverticulitis_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "acute_diverticulitis_hooks: %s" % e
            )
    pyelonephritis_hooks = None
    if "pyelonephritis_hooks" in data:
        if not isinstance(
            data["pyelonephritis_hooks"], dict
        ):
            raise ValueError(
                "pyelonephritis_hooks must be an object"
            )
        try:
            pyelonephritis_hooks = (
                validate_pyelonephritis_hooks(
                    data["pyelonephritis_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "pyelonephritis_hooks: %s" % e
            )
    acute_pneumonia_hooks = None
    if "acute_pneumonia_hooks" in data:
        if not isinstance(
            data["acute_pneumonia_hooks"], dict
        ):
            raise ValueError(
                "acute_pneumonia_hooks must be an object"
            )
        try:
            acute_pneumonia_hooks = (
                validate_acute_pneumonia_hooks(
                    data["acute_pneumonia_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "acute_pneumonia_hooks: %s" % e
            )
    copd_exacerbation_hooks = None
    if "copd_exacerbation_hooks" in data:
        if not isinstance(
            data["copd_exacerbation_hooks"], dict
        ):
            raise ValueError(
                "copd_exacerbation_hooks must be an object"
            )
        try:
            copd_exacerbation_hooks = (
                validate_copd_exacerbation_hooks(
                    data["copd_exacerbation_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "copd_exacerbation_hooks: %s" % e
            )
    acute_heart_failure_hooks = None
    if "acute_heart_failure_hooks" in data:
        if not isinstance(
            data["acute_heart_failure_hooks"], dict
        ):
            raise ValueError(
                "acute_heart_failure_hooks must be an object"
            )
        try:
            acute_heart_failure_hooks = (
                validate_acute_heart_failure_hooks(
                    data["acute_heart_failure_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "acute_heart_failure_hooks: %s" % e
            )
    alcohol_withdrawal_hooks = None
    if "alcohol_withdrawal_hooks" in data:
        if not isinstance(
            data["alcohol_withdrawal_hooks"], dict
        ):
            raise ValueError(
                "alcohol_withdrawal_hooks must be an object"
            )
        try:
            alcohol_withdrawal_hooks = (
                validate_alcohol_withdrawal_hooks(
                    data["alcohol_withdrawal_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "alcohol_withdrawal_hooks: %s" % e
            )
    bowel_obstruction_hooks = None
    if "bowel_obstruction_hooks" in data:
        if not isinstance(
            data["bowel_obstruction_hooks"], dict
        ):
            raise ValueError(
                "bowel_obstruction_hooks must be an object"
            )
        try:
            bowel_obstruction_hooks = (
                validate_bowel_obstruction_hooks(
                    data["bowel_obstruction_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "bowel_obstruction_hooks: %s" % e
            )
    acute_kidney_injury_hooks = None
    if "acute_kidney_injury_hooks" in data:
        if not isinstance(
            data["acute_kidney_injury_hooks"], dict
        ):
            raise ValueError(
                "acute_kidney_injury_hooks must be an object"
            )
        try:
            acute_kidney_injury_hooks = (
                validate_acute_kidney_injury_hooks(
                    data["acute_kidney_injury_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "acute_kidney_injury_hooks: %s" % e
            )
    rhabdomyolysis_hooks = None
    if "rhabdomyolysis_hooks" in data:
        if not isinstance(
            data["rhabdomyolysis_hooks"], dict
        ):
            raise ValueError(
                "rhabdomyolysis_hooks must be an object"
            )
        try:
            rhabdomyolysis_hooks = (
                validate_rhabdomyolysis_hooks(
                    data["rhabdomyolysis_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "rhabdomyolysis_hooks: %s" % e
            )
    acute_liver_failure_hooks = None
    if "acute_liver_failure_hooks" in data:
        if not isinstance(
            data["acute_liver_failure_hooks"], dict
        ):
            raise ValueError(
                "acute_liver_failure_hooks must be an object"
            )
        try:
            acute_liver_failure_hooks = (
                validate_acute_liver_failure_hooks(
                    data["acute_liver_failure_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "acute_liver_failure_hooks: %s" % e
            )
    necrotizing_fasciitis_hooks = None
    if "necrotizing_fasciitis_hooks" in data:
        if not isinstance(
            data["necrotizing_fasciitis_hooks"], dict
        ):
            raise ValueError(
                "necrotizing_fasciitis_hooks must be an object"
            )
        try:
            necrotizing_fasciitis_hooks = (
                validate_necrotizing_fasciitis_hooks(
                    data["necrotizing_fasciitis_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "necrotizing_fasciitis_hooks: %s" % e
            )
    toxic_shock_syndrome_hooks = None
    if "toxic_shock_syndrome_hooks" in data:
        if not isinstance(
            data["toxic_shock_syndrome_hooks"], dict
        ):
            raise ValueError(
                "toxic_shock_syndrome_hooks must be an object"
            )
        try:
            toxic_shock_syndrome_hooks = (
                validate_toxic_shock_syndrome_hooks(
                    data["toxic_shock_syndrome_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "toxic_shock_syndrome_hooks: %s" % e
            )
    myxedema_coma_hooks = None
    if "myxedema_coma_hooks" in data:
        if not isinstance(
            data["myxedema_coma_hooks"], dict
        ):
            raise ValueError(
                "myxedema_coma_hooks must be an object"
            )
        try:
            myxedema_coma_hooks = (
                validate_myxedema_coma_hooks(
                    data["myxedema_coma_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "myxedema_coma_hooks: %s" % e
            )
    acute_respiratory_distress_syndrome_hooks = None
    if "acute_respiratory_distress_syndrome_hooks" in data:
        if not isinstance(
            data["acute_respiratory_distress_syndrome_hooks"], dict
        ):
            raise ValueError(
                "acute_respiratory_distress_syndrome_hooks must be an object"
            )
        try:
            acute_respiratory_distress_syndrome_hooks = (
                validate_acute_respiratory_distress_syndrome_hooks(
                    data["acute_respiratory_distress_syndrome_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "acute_respiratory_distress_syndrome_hooks: %s" % e
            )
    hypertensive_emergency_hooks = None
    if "hypertensive_emergency_hooks" in data:
        if not isinstance(
            data["hypertensive_emergency_hooks"], dict
        ):
            raise ValueError(
                "hypertensive_emergency_hooks must be an object"
            )
        try:
            hypertensive_emergency_hooks = (
                validate_hypertensive_emergency_hooks(
                    data["hypertensive_emergency_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "hypertensive_emergency_hooks: %s" % e
            )
    neuroleptic_malignant_syndrome_hooks = None
    if "neuroleptic_malignant_syndrome_hooks" in data:
        if not isinstance(
            data["neuroleptic_malignant_syndrome_hooks"], dict
        ):
            raise ValueError(
                "neuroleptic_malignant_syndrome_hooks must be an object"
            )
        try:
            neuroleptic_malignant_syndrome_hooks = (
                validate_neuroleptic_malignant_syndrome_hooks(
                    data["neuroleptic_malignant_syndrome_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "neuroleptic_malignant_syndrome_hooks: %s" % e
            )
    acute_mesenteric_ischemia_hooks = None
    if "acute_mesenteric_ischemia_hooks" in data:
        if not isinstance(
            data["acute_mesenteric_ischemia_hooks"], dict
        ):
            raise ValueError(
                "acute_mesenteric_ischemia_hooks must be an object"
            )
        try:
            acute_mesenteric_ischemia_hooks = (
                validate_acute_mesenteric_ischemia_hooks(
                    data["acute_mesenteric_ischemia_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "acute_mesenteric_ischemia_hooks: %s" % e
            )
    acute_cholangitis_hooks = None
    if "acute_cholangitis_hooks" in data:
        if not isinstance(
            data["acute_cholangitis_hooks"], dict
        ):
            raise ValueError(
                "acute_cholangitis_hooks must be an object"
            )
        try:
            acute_cholangitis_hooks = (
                validate_acute_cholangitis_hooks(
                    data["acute_cholangitis_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "acute_cholangitis_hooks: %s" % e
            )
    hemolytic_transfusion_reaction_hooks = None
    if "hemolytic_transfusion_reaction_hooks" in data:
        if not isinstance(
            data["hemolytic_transfusion_reaction_hooks"], dict
        ):
            raise ValueError(
                "hemolytic_transfusion_reaction_hooks must be an object"
            )
        try:
            hemolytic_transfusion_reaction_hooks = (
                validate_hemolytic_transfusion_reaction_hooks(
                    data["hemolytic_transfusion_reaction_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "hemolytic_transfusion_reaction_hooks: %s" % e
            )
    staff_shortage_hooks = None
    if "staff_shortage_hooks" in data:
        if not isinstance(data["staff_shortage_hooks"], dict):
            raise ValueError(
                "staff_shortage_hooks must be an object"
            )
        try:
            staff_shortage_hooks = (
                validate_staff_shortage_hooks(
                    data["staff_shortage_hooks"]
                )
            )
        except ValueError as e:
            raise ValueError(
                "staff_shortage_hooks: %s" % e
            )
    partition_hooks = None
    if "partition_hooks" in data:
        if not isinstance(data["partition_hooks"], dict):
            raise ValueError("partition_hooks must be an object")
        try:
            partition_hooks = validate_partition_hooks(
                data["partition_hooks"]
            )
        except ValueError as e:
            raise ValueError("partition_hooks: %s" % e)
    dropout_hooks = None
    if "dropout_hooks" in data:
        if not isinstance(data["dropout_hooks"], dict):
            raise ValueError("dropout_hooks must be an object")
        try:
            dropout_hooks = validate_dropout_hooks(
                data["dropout_hooks"]
            )
        except ValueError as e:
            raise ValueError("dropout_hooks: %s" % e)
    alarm_storm = None
    if "alarm_storm" in data:
        if not isinstance(data["alarm_storm"], dict):
            raise ValueError("alarm_storm must be an object")
        try:
            alarm_storm = validate_alarm_storm(data["alarm_storm"])
        except ValueError as e:
            raise ValueError("alarm_storm: %s" % e)
    alarm_storm_hooks = None
    if "alarm_storm_hooks" in data:
        if not isinstance(data["alarm_storm_hooks"], dict):
            raise ValueError("alarm_storm_hooks must be an object")
        try:
            alarm_storm_hooks = validate_alarm_storm_hooks(
                data["alarm_storm_hooks"]
            )
        except ValueError as e:
            raise ValueError("alarm_storm_hooks: %s" % e)
    return {
        "beds": beds,
        "rate_hz": rate,
        "profiles": profiles,
        "acuities": acuities,
        "oxygen": oxygen,
        "infusions": infusions,
        "ventilators": ventilators,
        "dialysis": dialysis,
        "consciousness": consciousness,
        "consciousness_dynamics": consciousness_dynamics,
        "meds": meds,
        "labs": labs,
        "chaos": chaos,
        "timeline": timeline,
        "staffing": staffing,
        "cleaning_s": float(cleaning_s),
        "cleaning_capacity": cleaning_capacity,
        "discharge_planning": discharge_planning,
        "discharge_readiness": discharge_readiness,
        "news2_trend": news2_trend,
        "news2_staffing_escalation": news2_staffing_escalation,
        "trend_alert_hooks": trend_alert_hooks,
        "escalation_hooks": escalation_hooks,
        "boarding_full_hooks": boarding_full_hooks,
        "wait_time_hooks": wait_time_hooks,
        "missed_dose_hooks": missed_dose_hooks,
        "discharge_readiness_hooks": discharge_readiness_hooks,
        "discharge_priority_hooks": discharge_priority_hooks,
        "oxygen_outage_hooks": oxygen_outage_hooks,
        "power_outage_hooks": power_outage_hooks,
        "sensor_drift_hooks": sensor_drift_hooks,
        "bed_blocker_hooks": bed_blocker_hooks,
        "network_outage_hooks": network_outage_hooks,
        "medication_stockout_hooks": medication_stockout_hooks,
        "pump_failure_hooks": pump_failure_hooks,
        "lab_delay_hooks": lab_delay_hooks,
        "lab_overdue_hooks": lab_overdue_hooks,
        "ventilator_failure_hooks": ventilator_failure_hooks,
        "dialysis_failure_hooks": dialysis_failure_hooks,
        "cardiac_arrest_hooks": cardiac_arrest_hooks,
        "stale_hooks": stale_hooks,
        "sepsis_hooks": sepsis_hooks,
        "anaphylaxis_hooks": anaphylaxis_hooks,
        "hemorrhage_hooks": hemorrhage_hooks,
        "cold_exposure_hooks": cold_exposure_hooks,
        "heat_exposure_hooks": heat_exposure_hooks,
        "smoke_inhalation_hooks": smoke_inhalation_hooks,
        "opioid_overdose_hooks": opioid_overdose_hooks,
        "pulmonary_embolism_hooks": pulmonary_embolism_hooks,
        "stroke_hooks": stroke_hooks,
        "hypoglycemia_hooks": hypoglycemia_hooks,
        "hyperkalemia_hooks": hyperkalemia_hooks,
        "status_epilepticus_hooks": status_epilepticus_hooks,
        "diabetic_ketoacidosis_hooks": diabetic_ketoacidosis_hooks,
        "thyroid_storm_hooks": thyroid_storm_hooks,
        "malignant_hyperthermia_hooks": malignant_hyperthermia_hooks,
        "tension_pneumothorax_hooks": tension_pneumothorax_hooks,
        "adrenal_crisis_hooks": adrenal_crisis_hooks,
        "cardiogenic_shock_hooks": cardiogenic_shock_hooks,
        "pericardial_tamponade_hooks": pericardial_tamponade_hooks,
        "asthma_exacerbation_hooks": asthma_exacerbation_hooks,
        "serotonin_syndrome_hooks": serotonin_syndrome_hooks,
        "myocardial_infarction_hooks": myocardial_infarction_hooks,
        "aortic_dissection_hooks": aortic_dissection_hooks,
        "carbon_monoxide_poisoning_hooks": carbon_monoxide_poisoning_hooks,
        "bacterial_meningitis_hooks": bacterial_meningitis_hooks,
        "acute_pancreatitis_hooks": acute_pancreatitis_hooks,
        "acute_cholecystitis_hooks": acute_cholecystitis_hooks,
        "acute_appendicitis_hooks": acute_appendicitis_hooks,
        "acute_diverticulitis_hooks": acute_diverticulitis_hooks,
        "pyelonephritis_hooks": pyelonephritis_hooks,
        "acute_pneumonia_hooks": acute_pneumonia_hooks,
        "copd_exacerbation_hooks": copd_exacerbation_hooks,
        "acute_heart_failure_hooks": acute_heart_failure_hooks,
        "alcohol_withdrawal_hooks": alcohol_withdrawal_hooks,
        "bowel_obstruction_hooks": bowel_obstruction_hooks,
        "acute_kidney_injury_hooks": acute_kidney_injury_hooks,
        "rhabdomyolysis_hooks": rhabdomyolysis_hooks,
        "acute_liver_failure_hooks": acute_liver_failure_hooks,
        "necrotizing_fasciitis_hooks": necrotizing_fasciitis_hooks,
        "toxic_shock_syndrome_hooks": toxic_shock_syndrome_hooks,
        "myxedema_coma_hooks": myxedema_coma_hooks,
        "acute_respiratory_distress_syndrome_hooks": acute_respiratory_distress_syndrome_hooks,
        "hypertensive_emergency_hooks": hypertensive_emergency_hooks,
        "neuroleptic_malignant_syndrome_hooks": neuroleptic_malignant_syndrome_hooks,
        "acute_mesenteric_ischemia_hooks": acute_mesenteric_ischemia_hooks,
        "acute_cholangitis_hooks": acute_cholangitis_hooks,
        "hemolytic_transfusion_reaction_hooks": hemolytic_transfusion_reaction_hooks,
        "staff_shortage_hooks": staff_shortage_hooks,
        "partition_hooks": partition_hooks,
        "dropout_hooks": dropout_hooks,
        "alarm_storm": alarm_storm,
        "alarm_storm_hooks": alarm_storm_hooks,
        "triage": triage,
        "host": data.get("host", "127.0.0.1"),
        "port": data.get("port", 8080),
    }


def build_ward(cfg, seed=None, recorder=None):
    return Ward(
        beds=cfg["beds"],
        rate_hz=cfg["rate_hz"],
        profiles=cfg["profiles"],
        acuities=cfg.get("acuities"),
        oxygen=cfg.get("oxygen"),
        infusions=cfg.get("infusions"),
        ventilators=cfg.get("ventilators"),
        dialysis=cfg.get("dialysis"),
        consciousness=cfg.get("consciousness"),
        consciousness_dynamics=cfg.get("consciousness_dynamics"),
        meds=cfg.get("meds"),
        labs=cfg.get("labs"),
        chaos=cfg["chaos"],
        seed=seed,
        timeline=cfg.get("timeline"),
        staffing=cfg.get("staffing"),
        cleaning_s=cfg.get("cleaning_s", 30.0),
        cleaning_capacity=cfg.get("cleaning_capacity"),
        discharge_planning=cfg.get("discharge_planning"),
        discharge_readiness=cfg.get("discharge_readiness"),
        news2_trend=cfg.get("news2_trend"),
        news2_staffing_escalation=cfg.get("news2_staffing_escalation"),
        trend_alert_hooks=cfg.get("trend_alert_hooks"),
        escalation_hooks=cfg.get("escalation_hooks"),
        boarding_full_hooks=cfg.get("boarding_full_hooks"),
        wait_time_hooks=cfg.get("wait_time_hooks"),
        missed_dose_hooks=cfg.get("missed_dose_hooks"),
        discharge_readiness_hooks=cfg.get("discharge_readiness_hooks"),
        discharge_priority_hooks=cfg.get("discharge_priority_hooks"),
        oxygen_outage_hooks=cfg.get("oxygen_outage_hooks"),
        power_outage_hooks=cfg.get("power_outage_hooks"),
        sensor_drift_hooks=cfg.get("sensor_drift_hooks"),
        bed_blocker_hooks=cfg.get("bed_blocker_hooks"),
        network_outage_hooks=cfg.get("network_outage_hooks"),
        medication_stockout_hooks=cfg.get("medication_stockout_hooks"),
        pump_failure_hooks=cfg.get("pump_failure_hooks"),
        lab_delay_hooks=cfg.get("lab_delay_hooks"),
        lab_overdue_hooks=cfg.get("lab_overdue_hooks"),
        ventilator_failure_hooks=cfg.get(
            "ventilator_failure_hooks"
        ),
        dialysis_failure_hooks=cfg.get(
            "dialysis_failure_hooks"
        ),
        cardiac_arrest_hooks=cfg.get(
            "cardiac_arrest_hooks"
        ),
        stale_hooks=cfg.get("stale_hooks"),
        sepsis_hooks=cfg.get("sepsis_hooks"),
        anaphylaxis_hooks=cfg.get("anaphylaxis_hooks"),
        hemorrhage_hooks=cfg.get("hemorrhage_hooks"),
        cold_exposure_hooks=cfg.get("cold_exposure_hooks"),
        heat_exposure_hooks=cfg.get("heat_exposure_hooks"),
        smoke_inhalation_hooks=cfg.get(
            "smoke_inhalation_hooks"
        ),
        opioid_overdose_hooks=cfg.get(
            "opioid_overdose_hooks"
        ),
        pulmonary_embolism_hooks=cfg.get(
            "pulmonary_embolism_hooks"
        ),
        stroke_hooks=cfg.get("stroke_hooks"),
        hypoglycemia_hooks=cfg.get(
            "hypoglycemia_hooks"
        ),
        hyperkalemia_hooks=cfg.get(
            "hyperkalemia_hooks"
        ),
        status_epilepticus_hooks=cfg.get(
            "status_epilepticus_hooks"
        ),
        diabetic_ketoacidosis_hooks=cfg.get(
            "diabetic_ketoacidosis_hooks"
        ),
        thyroid_storm_hooks=cfg.get(
            "thyroid_storm_hooks"
        ),
        malignant_hyperthermia_hooks=cfg.get(
            "malignant_hyperthermia_hooks"
        ),
        tension_pneumothorax_hooks=cfg.get(
            "tension_pneumothorax_hooks"
        ),
        adrenal_crisis_hooks=cfg.get(
            "adrenal_crisis_hooks"
        ),
        cardiogenic_shock_hooks=cfg.get(
            "cardiogenic_shock_hooks"
        ),
        pericardial_tamponade_hooks=cfg.get(
            "pericardial_tamponade_hooks"
        ),
        asthma_exacerbation_hooks=cfg.get(
            "asthma_exacerbation_hooks"
        ),
        serotonin_syndrome_hooks=cfg.get(
            "serotonin_syndrome_hooks"
        ),
        myocardial_infarction_hooks=cfg.get(
            "myocardial_infarction_hooks"
        ),
        aortic_dissection_hooks=cfg.get(
            "aortic_dissection_hooks"
        ),
        carbon_monoxide_poisoning_hooks=cfg.get(
            "carbon_monoxide_poisoning_hooks"
        ),
        bacterial_meningitis_hooks=cfg.get(
            "bacterial_meningitis_hooks"
        ),
        acute_pancreatitis_hooks=cfg.get(
            "acute_pancreatitis_hooks"
        ),
        acute_cholecystitis_hooks=cfg.get(
            "acute_cholecystitis_hooks"
        ),
        acute_appendicitis_hooks=cfg.get(
            "acute_appendicitis_hooks"
        ),
        acute_diverticulitis_hooks=cfg.get(
            "acute_diverticulitis_hooks"
        ),
        pyelonephritis_hooks=cfg.get(
            "pyelonephritis_hooks"
        ),
        acute_pneumonia_hooks=cfg.get(
            "acute_pneumonia_hooks"
        ),
        copd_exacerbation_hooks=cfg.get(
            "copd_exacerbation_hooks"
        ),
        acute_heart_failure_hooks=cfg.get(
            "acute_heart_failure_hooks"
        ),
        alcohol_withdrawal_hooks=cfg.get(
            "alcohol_withdrawal_hooks"
        ),
        bowel_obstruction_hooks=cfg.get(
            "bowel_obstruction_hooks"
        ),
        acute_kidney_injury_hooks=cfg.get(
            "acute_kidney_injury_hooks"
        ),
        rhabdomyolysis_hooks=cfg.get(
            "rhabdomyolysis_hooks"
        ),
        acute_liver_failure_hooks=cfg.get(
            "acute_liver_failure_hooks"
        ),
        necrotizing_fasciitis_hooks=cfg.get(
            "necrotizing_fasciitis_hooks"
        ),
        toxic_shock_syndrome_hooks=cfg.get(
            "toxic_shock_syndrome_hooks"
        ),
        myxedema_coma_hooks=cfg.get(
            "myxedema_coma_hooks"
        ),
        acute_respiratory_distress_syndrome_hooks=cfg.get(
            "acute_respiratory_distress_syndrome_hooks"
        ),
        hypertensive_emergency_hooks=cfg.get(
            "hypertensive_emergency_hooks"
        ),
        neuroleptic_malignant_syndrome_hooks=cfg.get(
            "neuroleptic_malignant_syndrome_hooks"
        ),
        acute_mesenteric_ischemia_hooks=cfg.get(
            "acute_mesenteric_ischemia_hooks"
        ),
        acute_cholangitis_hooks=cfg.get(
            "acute_cholangitis_hooks"
        ),
        hemolytic_transfusion_reaction_hooks=cfg.get(
            "hemolytic_transfusion_reaction_hooks"
        ),
        staff_shortage_hooks=cfg.get(
            "staff_shortage_hooks"
        ),
        partition_hooks=cfg.get("partition_hooks"),
        dropout_hooks=cfg.get("dropout_hooks"),
        alarm_storm=cfg.get("alarm_storm"),
        alarm_storm_hooks=cfg.get("alarm_storm_hooks"),
        triage=cfg.get("triage"),
        recorder=recorder,
    )


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="ward-in-a-box",
        description="Simulated hospital ward: a load/chaos generator for testing health software.",
    )
    ap.add_argument("scenario", nargs="?", help="scenario JSON file")
    ap.add_argument("--beds", type=int, default=12, help="beds (no scenario)")
    ap.add_argument("--rate", type=float, default=1.0, dest="rate_hz", help="ticks per second (no scenario)")
    ap.add_argument("--host", default=None, help="override scenario host")
    ap.add_argument("--port", type=int, default=None, help="override scenario port")
    ap.add_argument("--seed", type=int, default=None, help="RNG seed for reproducible runs")
    ap.add_argument("--once", action="store_true", help="print one snapshot as JSON and exit")
    ap.add_argument("--record", metavar="FILE", default=None,
                    help="record every tick to a JSONL file")
    ap.add_argument("--summary", metavar="FILE", default=None,
                    help="print a summary of a recorded run and exit")
    ap.add_argument("--replay", metavar="FILE", default=None,
                    help="print a recorded run's ticks as JSON lines and exit")
    args = ap.parse_args(argv)

    if args.summary is not None:
        print(json.dumps(summarize(args.summary)))
        return 0
    if args.replay is not None:
        for snap in iter_ticks(args.replay):
            print(json.dumps(snap))
        return 0

    if args.scenario:
        cfg = load_scenario(args.scenario)
        if args.host is not None:
            cfg["host"] = args.host
        if args.port is not None:
            cfg["port"] = args.port
    else:
        cfg = {
            "beds": args.beds,
            "rate_hz": args.rate_hz,
            "profiles": [],
            "meds": [],
            "chaos": [],
            "timeline": None,
            "staffing": None,
            "cleaning_capacity": None,
            "discharge_planning": None,
            "host": args.host or "127.0.0.1",
            "port": args.port if args.port is not None else 8080,
        }

    recorder = None
    if args.record is not None:
        recorder = Recorder(args.record, cfg["beds"], cfg["rate_hz"], seed=args.seed)
    ward = build_ward(cfg, seed=args.seed, recorder=recorder)
    try:
        if args.once:
            print(json.dumps(ward.tick()))
            return 0

        ward.start()
        print(
            "ward-in-a-box: %d beds at %s Hz on http://%s:%d (Ctrl-C to stop)"
            % (ward.beds, ward.rate_hz, cfg["host"], cfg["port"]),
            file=sys.stderr,
        )
        serve(ward, cfg["host"], cfg["port"])
    finally:
        if recorder is not None:
            recorder.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
