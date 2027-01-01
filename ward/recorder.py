"""Record a ward run to a JSONL file, for replay and summary.

Format: the first line is a header object describing the run::

    {"type": "header", "beds": 12, "rate_hz": 1.0, "seed": 42}

followed by one line per tick, the snapshot as returned by
``Ward.tick`` with ``"type": "tick"`` added. Plain JSONL, so any
tool that reads JSON lines can consume a recording without this
package. ``summarize`` and ``iter_ticks`` read a recording back.
"""

import json


class Recorder:
    """Appends tick snapshots to a JSONL recording file.

    Use as a context manager, or call ``close()`` explicitly — the
    header is written on open, so an empty run still records how it
    was configured.
    """

    def __init__(self, path, beds, rate_hz, seed=None):
        self.path = path
        self.ticks = 0
        self._f = open(path, "w")
        self._write(
            {"type": "header", "beds": beds, "rate_hz": rate_hz, "seed": seed}
        )

    def _write(self, obj):
        self._f.write(json.dumps(obj) + "\n")

    def record(self, snapshot):
        """Append one tick snapshot (as returned by ``Ward.tick``)."""
        self._write({"type": "tick", **snapshot})
        self.ticks += 1

    def close(self):
        if not self._f.closed:
            self._f.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def iter_ticks(path):
    """Yield the tick snapshots of a recording, in order.

    The header line is skipped; each yielded dict is the snapshot
    exactly as the ward emitted it (with ``"type": "tick"`` removed).
    """
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            if obj.get("type") != "tick":
                continue
            obj.pop("type", None)
            yield obj


def summarize(path):
    """Summarise a recording as plain JSON data.

    Counts ticks and the run's time span, per-bed readings, offline
    and stale ticks, and alarms raised (an alarm counts once when it
    first appears in a bed's reading, matching the monitor's
    raise/clear transitions), plus intake totals from the last tick —
    patients admitted and diverted, walk-ins generated, and the
    arrival rate at that hour, with arrivals per ward clock hour so
    the run's load shape over the day is visible, and boarding-full
    alarm episodes — and discharge
    totals from the last tick: planned discharges, how many landed,
    how many were delayed by a backed-up cleaning roster, how many
    auto orders were cancelled when a bed stopped being ready,
    and the total delay — and discharge-readiness totals from the last tick:
    how many occupied beds are flagged ready and how many are not,
    how many times the readiness flag flipped this run, and whether
    the discharge-readiness hooks are configured and how many hook
    deliveries were invoked and failed — and the discharge-priority
    order from the last tick: the ready beds ranked by their NEWS2
    at the flip that made them ready, with when each flipped and
    how long it has been ready — and early-warning totals from the last tick: how many beds are
    at high, medium, and low NEWS2 risk, how many deterioration
    episodes are open, and how many have raised, and how many
    NEWS2 trend alerts are open and have raised — and whether the
    trend-alert hooks are configured and how many hook deliveries
    were invoked and failed — and how the ward
    responded to its escalations: how many got a response, how many
    closed before anyone responded, how many are still waiting, and
    the mean and longest time from an escalation raising to the
    response landing — and NEWS2 history
    totals per bed: ticks scored, peak score and risk, and ticks at
    each risk level — and sensor-drift totals from the last tick:
    how many beds have a drifted sensor, each drifting bed's
    accumulated bias per vital, and the largest absolute bias per
    vital — plus how many sensor-drift hook events fired this run,
    and whether the sensor-drift hooks are configured and how many
    hook deliveries were invoked — and bed-blocker totals from the last tick: how many
    beds are blocked and why, how many discharges are still held
    by a block, and how many discharges the run has held this
    way — plus how many bed-blocker hook events fired this run,
    and whether the bed-blocker hooks are configured and how many
    hook deliveries were invoked — and oxygen-outage totals from the last tick: how many
    patients are on oxygen, how many are desaturating from a
    failed supply, each desaturating bed's SpO2 loss, and the
    largest loss on any bed — and power-outage totals from the
    last tick: how many monitors are on battery, how many have
    gone dark, how many are rebooting, each dark bed's dark
    ticks, and the ward's total dark ticks — and network-outage
    totals from the last tick: how many beds have their link
    down, how many readings are buffered locally waiting to
    sync, how many were buffered, synced, and dropped, and how
    many alarms raised while down are still undelivered and how
    many have since synced — and medication-stockout totals from
    the last tick: how many beds have a medication stocked out,
    how many are drifting off their drug, which medications are
    out, the largest drift per vital, and each drifting bed's
    drift — and medication totals from the last tick:
    doses given, late, missed, and skipped for a stockout, and
    whether the missed-dose hooks are configured and how many hook
    deliveries were invoked and failed — and staffing totals from
    the last tick: the load factor, how many extra nurses a NEWS2
    staffing escalation has called in, and the escalation state —
    and how many staff-shortage hook events fired this run, and
    whether the staff-shortage hooks are configured and how many
    hook deliveries were invoked and failed.
    Returns ``None`` fields for a recording with no ticks.
    """
    header = None
    ticks = 0
    first_t = last_t = None
    readings = {}
    offline = {}
    stale = {}
    alarms_raised = 0
    active = {}
    news2_hist = {}
    last_triage = None
    last_discharge = None
    last_readiness = None
    last_priority = None
    last_early_warning = None
    last_meds = None
    last_staffing = None
    last_sensor_drift = None
    last_bed_blocker = None
    last_oxygen_outage = None
    last_power_outage = None
    last_network_outage = None
    last_medication_stockout = None
    last_pump_failure = None
    last_lab_delay = None
    last_ventilator_failure = None
    last_dialysis_failure = None
    last_cardiac_arrest = None
    last_sepsis = None
    last_anaphylaxis = None
    last_hemorrhage = None
    last_cold_exposure = None
    last_heat_exposure = None
    last_smoke_inhalation = None
    last_opioid_overdose = None
    last_pulmonary_embolism = None
    last_stroke = None
    last_hypoglycemia = None
    last_hyperkalemia = None
    last_status_epilepticus = None
    last_diabetic_ketoacidosis = None
    last_thyroid_storm = None
    last_malignant_hyperthermia = None
    last_tension_pneumothorax = None
    last_adrenal_crisis = None
    last_cardiogenic_shock = None
    last_pericardial_tamponade = None
    last_asthma_exacerbation = None
    last_myocardial_infarction = None
    last_aortic_dissection = None
    last_carbon_monoxide_poisoning = None
    last_bacterial_meningitis = None
    last_acute_pancreatitis = None
    last_acute_appendicitis = None
    last_acute_diverticulitis = None
    last_pyelonephritis = None
    last_acute_pneumonia = None
    last_copd_exacerbation = None
    last_acute_heart_failure = None
    last_alcohol_withdrawal = None
    last_bowel_obstruction = None
    last_acute_kidney_injury = None
    last_acute_liver_failure = None
    last_necrotizing_fasciitis = None
    last_hemolytic_transfusion_reaction = None
    last_toxic_shock_syndrome = None
    last_myxedema_coma = None
    last_acute_respiratory_distress_syndrome = None
    last_hypertensive_emergency = None
    last_neuroleptic_malignant_syndrome = None
    last_acute_mesenteric_ischemia = None
    last_acute_cholangitis = None
    last_rhabdomyolysis = None
    last_acute_cholecystitis = None
    last_serotonin_syndrome = None
    last_partition = None
    last_dropout = None
    last_stale = None
    last_alarm_storm = None
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            if obj.get("type") == "header":
                header = obj
                continue
            if obj.get("type") != "tick":
                continue
            ticks += 1
            t = obj["t"]
            if first_t is None:
                first_t = t
            last_t = t
            if isinstance(obj.get("triage"), dict):
                last_triage = obj["triage"]
            if isinstance(obj.get("meds"), dict):
                last_meds = obj["meds"]
            if isinstance(obj.get("discharge"), dict):
                last_discharge = obj["discharge"]
            if isinstance(obj.get("discharge_readiness"), dict):
                last_readiness = obj["discharge_readiness"]
            if isinstance(obj.get("discharge_priority"), dict):
                last_priority = obj["discharge_priority"]
            if isinstance(obj.get("early_warning"), dict):
                last_early_warning = obj["early_warning"]
            if isinstance(obj.get("staffing"), dict):
                last_staffing = obj["staffing"]
            if isinstance(obj.get("sensor_drift"), dict):
                last_sensor_drift = obj["sensor_drift"]
            if isinstance(obj.get("bed_blocker"), dict):
                last_bed_blocker = obj["bed_blocker"]
                # NEWS2 history totals per bed, from the score on
                # each tick's reading: ticks scored, peak score and
                # the risk at that score, and ticks at each risk
                # level, with the first and last scored times — so
                # a run's escalation shape is visible without
                # replaying every tick.
                for b in obj["early_warning"].get("beds", []):
                    n2 = b.get("news2")
                    if n2 is None:
                        continue
                    entry = news2_hist.setdefault(
                        b["bed"],
                        {
                            "ticks": 0,
                            "peak_score": 0,
                            "peak_risk": "low",
                            "ticks_low": 0,
                            "ticks_medium": 0,
                            "ticks_high": 0,
                            "first_t": t,
                            "last_t": t,
                        },
                    )
                    entry["ticks"] += 1
                    entry["last_t"] = t
                    if n2["score"] > entry["peak_score"]:
                        entry["peak_score"] = n2["score"]
                        entry["peak_risk"] = n2["risk"]
                    entry["ticks_" + n2["risk"]] += 1
            if isinstance(obj.get("oxygen_outage"), dict):
                last_oxygen_outage = obj["oxygen_outage"]
            if isinstance(obj.get("power_outage"), dict):
                last_power_outage = obj["power_outage"]
            if isinstance(obj.get("network_outage"), dict):
                last_network_outage = obj["network_outage"]
            if isinstance(obj.get("medication_stockout"), dict):
                last_medication_stockout = obj["medication_stockout"]
            if isinstance(obj.get("pump_failure"), dict):
                last_pump_failure = obj["pump_failure"]
            if isinstance(obj.get("lab_delay"), dict):
                last_lab_delay = obj["lab_delay"]
            if isinstance(obj.get("ventilator_failure"), dict):
                last_ventilator_failure = obj["ventilator_failure"]
            if isinstance(obj.get("dialysis_failure"), dict):
                last_dialysis_failure = obj["dialysis_failure"]
            if isinstance(obj.get("cardiac_arrest"), dict):
                last_cardiac_arrest = obj["cardiac_arrest"]
            if isinstance(obj.get("sepsis"), dict):
                last_sepsis = obj["sepsis"]
            if isinstance(obj.get("anaphylaxis"), dict):
                last_anaphylaxis = obj["anaphylaxis"]
            if isinstance(obj.get("hemorrhage"), dict):
                last_hemorrhage = obj["hemorrhage"]
            if isinstance(obj.get("cold_exposure"), dict):
                last_cold_exposure = obj["cold_exposure"]
            if isinstance(obj.get("heat_exposure"), dict):
                last_heat_exposure = obj["heat_exposure"]
            if isinstance(obj.get("smoke_inhalation"), dict):
                last_smoke_inhalation = obj["smoke_inhalation"]
            if isinstance(obj.get("opioid_overdose"), dict):
                last_opioid_overdose = obj["opioid_overdose"]
            if isinstance(obj.get("pulmonary_embolism"), dict):
                last_pulmonary_embolism = obj[
                    "pulmonary_embolism"
                ]
            if isinstance(obj.get("stroke"), dict):
                last_stroke = obj["stroke"]
            if isinstance(obj.get("hypoglycemia"), dict):
                last_hypoglycemia = obj["hypoglycemia"]
            if isinstance(obj.get("hyperkalemia"), dict):
                last_hyperkalemia = obj["hyperkalemia"]
            if isinstance(
                obj.get("status_epilepticus"), dict
            ):
                last_status_epilepticus = obj[
                    "status_epilepticus"
                ]
            if isinstance(
                obj.get("diabetic_ketoacidosis"), dict
            ):
                last_diabetic_ketoacidosis = obj[
                    "diabetic_ketoacidosis"
                ]
            if isinstance(
                obj.get("thyroid_storm"), dict
            ):
                last_thyroid_storm = obj["thyroid_storm"]
            if isinstance(
                obj.get("malignant_hyperthermia"), dict
            ):
                last_malignant_hyperthermia = obj[
                    "malignant_hyperthermia"
                ]
            if isinstance(
                obj.get("tension_pneumothorax"), dict
            ):
                last_tension_pneumothorax = obj[
                    "tension_pneumothorax"
                ]
            if isinstance(
                obj.get("adrenal_crisis"), dict
            ):
                last_adrenal_crisis = obj[
                    "adrenal_crisis"
                ]
            if isinstance(
                obj.get("cardiogenic_shock"), dict
            ):
                last_cardiogenic_shock = obj[
                    "cardiogenic_shock"
                ]
            if isinstance(
                obj.get("pericardial_tamponade"), dict
            ):
                last_pericardial_tamponade = obj[
                    "pericardial_tamponade"
                ]
            if isinstance(
                obj.get("asthma_exacerbation"), dict
            ):
                last_asthma_exacerbation = obj[
                    "asthma_exacerbation"
                ]
            if isinstance(
                obj.get("serotonin_syndrome"), dict
            ):
                last_serotonin_syndrome = obj[
                    "serotonin_syndrome"
                ]
            if isinstance(
                obj.get("myocardial_infarction"), dict
            ):
                last_myocardial_infarction = obj[
                    "myocardial_infarction"
                ]
            if isinstance(
                obj.get("aortic_dissection"), dict
            ):
                last_aortic_dissection = obj[
                    "aortic_dissection"
                ]
            if isinstance(
                obj.get("carbon_monoxide_poisoning"), dict
            ):
                last_carbon_monoxide_poisoning = obj[
                    "carbon_monoxide_poisoning"
                ]
            if isinstance(
                obj.get("bacterial_meningitis"), dict
            ):
                last_bacterial_meningitis = obj[
                    "bacterial_meningitis"
                ]
            if isinstance(
                obj.get("acute_pancreatitis"), dict
            ):
                last_acute_pancreatitis = obj[
                    "acute_pancreatitis"
                ]
            if isinstance(
                obj.get("acute_cholecystitis"), dict
            ):
                last_acute_cholecystitis = obj[
                    "acute_cholecystitis"
                ]
            if isinstance(
                obj.get("acute_appendicitis"), dict
            ):
                last_acute_appendicitis = obj[
                    "acute_appendicitis"
                ]
            if isinstance(
                obj.get("acute_diverticulitis"), dict
            ):
                last_acute_diverticulitis = obj[
                    "acute_diverticulitis"
                ]
            if isinstance(
                obj.get("pyelonephritis"), dict
            ):
                last_pyelonephritis = obj[
                    "pyelonephritis"
                ]
            if isinstance(
                obj.get("acute_pneumonia"), dict
            ):
                last_acute_pneumonia = obj[
                    "acute_pneumonia"
                ]
            if isinstance(
                obj.get("copd_exacerbation"), dict
            ):
                last_copd_exacerbation = obj[
                    "copd_exacerbation"
                ]
            if isinstance(
                obj.get("acute_heart_failure"), dict
            ):
                last_acute_heart_failure = obj[
                    "acute_heart_failure"
                ]
            if isinstance(
                obj.get("alcohol_withdrawal"), dict
            ):
                last_alcohol_withdrawal = obj[
                    "alcohol_withdrawal"
                ]
            if isinstance(
                obj.get("bowel_obstruction"), dict
            ):
                last_bowel_obstruction = obj[
                    "bowel_obstruction"
                ]
            if isinstance(
                obj.get("acute_kidney_injury"), dict
            ):
                last_acute_kidney_injury = obj[
                    "acute_kidney_injury"
                ]
            if isinstance(
                obj.get("acute_liver_failure"), dict
            ):
                last_acute_liver_failure = obj[
                    "acute_liver_failure"
                ]
            if isinstance(
                obj.get("necrotizing_fasciitis"), dict
            ):
                last_necrotizing_fasciitis = obj[
                    "necrotizing_fasciitis"
                ]
            if isinstance(
                obj.get("toxic_shock_syndrome"), dict
            ):
                last_toxic_shock_syndrome = obj[
                    "toxic_shock_syndrome"
                ]
            if isinstance(
                obj.get("myxedema_coma"), dict
            ):
                last_myxedema_coma = obj[
                    "myxedema_coma"
                ]
            if isinstance(
                obj.get("acute_respiratory_distress_syndrome"), dict
            ):
                last_acute_respiratory_distress_syndrome = obj[
                    "acute_respiratory_distress_syndrome"
                ]
            if isinstance(
                obj.get("hypertensive_emergency"), dict
            ):
                last_hypertensive_emergency = obj[
                    "hypertensive_emergency"
                ]
            if isinstance(
                obj.get("neuroleptic_malignant_syndrome"), dict
            ):
                last_neuroleptic_malignant_syndrome = obj[
                    "neuroleptic_malignant_syndrome"
                ]
            if isinstance(
                obj.get("hemolytic_transfusion_reaction"), dict
            ):
                last_hemolytic_transfusion_reaction = obj[
                    "hemolytic_transfusion_reaction"
                ]
            if isinstance(
                obj.get("acute_mesenteric_ischemia"), dict
            ):
                last_acute_mesenteric_ischemia = obj[
                    "acute_mesenteric_ischemia"
                ]
            if isinstance(
                obj.get("acute_cholangitis"), dict
            ):
                last_acute_cholangitis = obj[
                    "acute_cholangitis"
                ]
            if isinstance(
                obj.get("rhabdomyolysis"), dict
            ):
                last_rhabdomyolysis = obj[
                    "rhabdomyolysis"
                ]
            if isinstance(obj.get("partition"), dict):
                last_partition = obj["partition"]
            if isinstance(obj.get("dropout"), dict):
                last_dropout = obj["dropout"]
            if isinstance(obj.get("stale"), dict):
                last_stale = obj["stale"]
            if isinstance(obj.get("alarm_storm"), dict):
                last_alarm_storm = obj["alarm_storm"]
            for bed in obj["beds"]:
                b = bed["bed"]
                if not bed.get("online", True):
                    offline[b] = offline.get(b, 0) + 1
                    continue
                readings[b] = readings.get(b, 0) + 1
                if bed.get("stale"):
                    stale[b] = stale.get(b, 0) + 1
                current = set(bed.get("alarms") or [])
                alarms_raised += len(current - active.get(b, set()))
                active[b] = current
    return {
        "beds": header["beds"] if header else None,
        "rate_hz": header["rate_hz"] if header else None,
        "seed": header["seed"] if header else None,
        "ticks": ticks,
        "first_t": first_t,
        "last_t": last_t,
        "duration_s": round(last_t - first_t, 3)
        if first_t is not None
        else None,
        "readings_per_bed": readings,
        "offline_ticks_per_bed": offline,
        "stale_ticks_per_bed": stale,
        "alarms_raised": alarms_raised,
        # Intake totals from the last tick: how many patients the
        # queue admitted and diverted, how many walk-ins the Poisson
        # process generated, and the arrival rate at that hour —
        # plus arrivals per ward clock hour and the configured
        # hourly rates, so the run's load shape is visible — and
        # boarding-full alarm episodes: how many raised, how many
        # diversions happened during them, and whether one is still
        # active at the end of the run.
        "triage": (
            {
                "admitted": last_triage["admitted"],
                "diverted": last_triage["diverted"],
                "arrivals_generated": last_triage.get("arrivals_generated", 0),
                "arrival_rate_per_hour": last_triage.get(
                    "arrival_rate_per_hour"
                ),
                "arrivals_by_hour": last_triage.get("arrivals_by_hour", {}),
                "arrival_hourly_rates": last_triage.get(
                    "arrival_hourly_rates"
                ),
                "arrival_ramp": last_triage.get("arrival_ramp"),
                "boarding_full_alarms_raised": last_triage.get(
                    "boarding_full_alarms_raised", 0
                ),
                "boarding_full_alarm_active": last_triage.get(
                    "boarding_full_alarm_active", False
                ),
                "boarding_full_diverted": last_triage.get(
                    "boarding_full_diverted", 0
                ),
                "boarding_full_hooks": last_triage.get(
                    "boarding_full_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
                "wait_time_hooks": last_triage.get(
                    "wait_time_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
            }
            if last_triage is not None
            else None
        ),
        # Discharge totals from the last tick: planned discharges,
        # how many landed, how many were delayed waiting for a
        # cleaning slot, and the total delay — and how many of the
        # planned orders the ward raised automatically when a bed
        # was flagged discharge-ready, and how many of those auto
        # orders were cancelled when a bed stopped being ready —
        # and the paperwork timing: how long, on average, from a
        # bed being flagged ready to the order and to the patient
        # leaving.
        "discharge": (
            {
                "planned": last_discharge["planned"],
                "auto_planned": last_discharge.get("auto_planned", 0),
                "discharged": last_discharge["discharged"],
                "delayed": last_discharge["delayed"],
                "cancelled": last_discharge["cancelled"],
                "auto_cancelled": last_discharge.get("auto_cancelled", 0),
                "total_delay_s": last_discharge["total_delay_s"],
                "mean_delay_s": last_discharge["mean_delay_s"],
                "cleaning_queue": last_discharge.get(
                    "cleaning_queue", []
                ),
                "timing": last_discharge.get(
                    "timing",
                    {
                        "measured": 0,
                        "mean_ready_to_order_s": 0.0,
                        "mean_ready_to_discharge_s": 0.0,
                        "max_ready_to_discharge_s": 0.0,
                    },
                ),
            }
            if last_discharge is not None
            else None
        ),
        # Medication totals from the last tick: doses given, late,
        # missed, and skipped for a stockout — and whether the
        # missed-dose hooks are configured and how many hook
        # deliveries were invoked, failed, retried, and delivered.
        "meds": (
            {
                "total_given": last_meds["total_given"],
                "total_late": last_meds["total_late"],
                "total_missed": last_meds["total_missed"],
                "total_stockout": last_meds["total_stockout"],
                "missed_dose_hooks": last_meds.get(
                    "missed_dose_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
            }
            if last_meds is not None
            else None
        ),
        # Discharge-readiness totals from the last tick: how many
        # occupied beds are flagged ready, how many are not, and the
        # stability window in force — plus the auto-order lead-time
        # override, when one is set — and how many times the
        # readiness flag flipped this run, to ready and back, and
        # whether the discharge-readiness hooks are configured and
        # how many hook deliveries were invoked, failed, retried,
        # and delivered.
        "discharge_readiness": (
            {
                "ready": last_readiness["ready"],
                "not_ready": last_readiness["not_ready"],
                "occupied": last_readiness["occupied"],
                "stable_window_s": last_readiness["stable_window_s"],
                "auto_order_lead_time_s": last_readiness.get(
                    "auto_order_lead_time_s"
                ),
                "readiness_flips": last_readiness.get(
                    "readiness_flips", 0
                ),
                "flips_to_ready": last_readiness.get(
                    "flips_to_ready", 0
                ),
                "flips_to_not_ready": last_readiness.get(
                    "flips_to_not_ready", 0
                ),
                "discharge_readiness_hooks": last_readiness.get(
                    "discharge_readiness_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
            }
            if last_readiness is not None
            else None
        ),
        # Discharge-priority totals from the last tick: how many
        # beds are flagged ready, in NEWS2 order — bed, NEWS2 at
        # the flip that made it ready, when it flipped, and how
        # long it has been ready — so the run's discharge order is
        # visible without replaying every tick — plus how many
        # times the order changed this run, and the per-bed rank
        # history — how each bed's rank moved through the queue,
        # with the NEWS2 at the flip and the tick of each change
        # — and whether the discharge-priority hooks are
        # configured and how many hook deliveries were invoked,
        # failed, retried, and delivered.
        "discharge_priority": (
            {
                "ready": last_priority["ready"],
                "beds": last_priority["beds"],
                "priority_changes": last_priority.get(
                    "priority_changes", 0
                ),
                "rank_changes": last_priority.get("rank_changes", 0),
                "rank_history": last_priority.get("rank_history", {}),
                "discharge_priority_hooks": last_priority.get(
                    "discharge_priority_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
            }
            if last_priority is not None
            else None
        ),
        # Early-warning totals from the last tick: beds at each
        # NEWS2 risk level, open deterioration episodes, and how
        # many episodes have raised over the run — and how many
        # patients are not Alert on the ACVPU scale — and the
        # response timing: how many escalations got a response,
        # how many closed before anyone responded, how many are
        # still waiting, and the mean and longest time from an
        # escalation raising to the response landing.
        "early_warning": (
            {
                "high_risk": last_early_warning["high_risk"],
                "medium_risk": last_early_warning["medium_risk"],
                "low_risk": last_early_warning["low_risk"],
                "escalated": last_early_warning["escalated"],
                "escalations_raised": last_early_warning[
                    "escalations_raised"
                ],
                "responses": last_early_warning.get(
                    "responses",
                    {
                        "responded": 0,
                        "unresponded": 0,
                        "pending": 0,
                        "mean_time_to_respond_s": None,
                        "max_time_to_respond_s": None,
                    },
                ),
                "trend_alerts": last_early_warning.get(
                    "trend_alerts", 0
                ),
                "trend_alerts_raised": last_early_warning.get(
                    "trend_alerts_raised", 0
                ),
                "trend_alert_hooks": last_early_warning.get(
                    "trend_alert_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
                "escalation_hooks": last_early_warning.get(
                    "escalation_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
                "not_alert": last_early_warning.get("not_alert", 0),
                "consciousness_changes": last_early_warning.get(
                    "consciousness_changes", 0
                ),
            }
            if last_early_warning is not None
            else None
        ),
        # NEWS2 history totals per bed: ticks scored, peak score
        # and the risk at that score, ticks at each risk level, and
        # the first and last scored times.
        "news2_history": news2_hist,
        # Sensor-drift totals from the last tick: how many beds
        # have a drifted sensor, each bed's accumulated bias per
        # vital, and the largest absolute bias per vital — so a
        # run's slow miscalibration is visible without replaying
        # every tick.
        # Sensor-drift totals from the last tick: how many beds
        # have a drifted sensor, each drifting bed's accumulated
        # bias per vital, and the largest absolute bias per
        # vital — so a run's sensor miscalibration is visible
        # without replaying every tick — plus how many
        # sensor-drift hook events fired this run, and whether
        # the sensor-drift hooks are configured and how many
        # hook deliveries were invoked, failed, retried, and
        # delivered.
        "sensor_drift": (
            {
                "beds_drifting": last_sensor_drift["beds_drifting"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_sensor_drift["beds"]
                    if b["drifting"]
                },
                "max_bias": last_sensor_drift.get("max_bias", {}),
                "event_count": last_sensor_drift.get(
                    "event_count", 0
                ),
                "sensor_drift_hooks": last_sensor_drift.get(
                    "sensor_drift_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
            }
            if last_sensor_drift is not None
            else None
        ),
        # Bed-blocker totals from the last tick: how many beds
        # are blocked and why, how many discharges are still
        # held by a block, and how many discharges the run has
        # held this way — so a run's beds out of use are visible
        # without replaying every tick — plus how many
        # bed-blocker hook events fired this run, and whether
        # the bed-blocker hooks are configured and how many
        # hook deliveries were invoked, failed, retried, and
        # delivered.
        "bed_blocker": (
            {
                "beds_blocked": last_bed_blocker["beds_blocked"],
                "beds": {
                    str(b["bed"]): b["reason"]
                    for b in last_bed_blocker["beds"]
                    if b["blocked"]
                },
                "discharges_pending": last_bed_blocker.get(
                    "discharges_pending", 0
                ),
                "discharges_held": last_bed_blocker.get(
                    "discharges_held", 0
                ),
                "event_count": last_bed_blocker.get(
                    "event_count", 0
                ),
                "bed_blocker_hooks": last_bed_blocker.get(
                    "bed_blocker_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
            }
            if last_bed_blocker is not None
            else None
        ),
        # Oxygen-outage totals from the last tick: how many
        # patients are on oxygen, how many are desaturating from
        # a failed supply, each desaturating bed's SpO2 loss, and
        # the largest loss on any bed — so a run's oxygen failure
        # is visible without replaying every tick — plus how many
        # oxygen-outage hook events fired this run, and whether
        # the oxygen-outage hooks are configured and how many
        # hook deliveries were invoked, failed, retried, and
        # delivered.
        "oxygen_outage": (
            {
                "beds_on_oxygen": last_oxygen_outage[
                    "beds_on_oxygen"
                ],
                "beds_desaturating": last_oxygen_outage[
                    "beds_desaturating"
                ],
                "beds": {
                    str(b["bed"]): b["deficit"]
                    for b in last_oxygen_outage["beds"]
                    if b["desaturating"]
                },
                "max_deficit": last_oxygen_outage.get(
                    "max_deficit", 0.0
                ),
                "event_count": last_oxygen_outage.get(
                    "event_count", 0
                ),
                "oxygen_outage_hooks": last_oxygen_outage.get(
                    "oxygen_outage_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
            }
            if last_oxygen_outage is not None
            else None
        ),
        # Power-outage totals from the last tick: how many
        # monitors are on battery, how many have gone dark, how
        # many are rebooting, each dark bed's dark ticks, and
        # the ward's total dark ticks — so a run's mains failure
        # is visible without replaying every tick — plus how many
        # power-outage hook events fired this run, and whether
        # the power-outage hooks are configured and how many
        # hook deliveries were invoked, failed, retried, and
        # delivered.
        "power_outage": (
            {
                "beds_on_battery": last_power_outage[
                    "beds_on_battery"
                ],
                "beds_dark": last_power_outage["beds_dark"],
                "beds_rebooting": last_power_outage[
                    "beds_rebooting"
                ],
                "beds": {
                    str(b["bed"]): b["dark_ticks"]
                    for b in last_power_outage["beds"]
                    if b["dark_ticks"] > 0
                },
                "dark_ticks": last_power_outage.get(
                    "dark_ticks", 0
                ),
                "event_count": last_power_outage.get(
                    "event_count", 0
                ),
                "power_outage_hooks": last_power_outage.get(
                    "power_outage_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
            }
            if last_power_outage is not None
            else None
        ),
        # Partition totals from the last tick: whether the ward
        # is cut off from the server right now — plus how many
        # partition hook events fired this run, and whether the
        # partition hooks are configured and how many hook
        # deliveries were invoked, failed, retried, and
        # delivered.
        "partition": (
            {
                "partitioned": last_partition["partitioned"],
                "event_count": last_partition.get(
                    "event_count", 0
                ),
                "partition_hooks": last_partition.get(
                    "partition_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
            }
            if last_partition is not None
            else None
        ),
        # Dropout totals from the last tick: which beds'
        # monitors are offline right now — plus how many
        # dropout hook events fired this run, and whether the
        # dropout hooks are configured and how many hook
        # deliveries were invoked, failed, retried, and
        # delivered.
        "dropout": (
            {
                "offline_beds": last_dropout.get(
                    "offline_beds", []
                ),
                "event_count": last_dropout.get(
                    "event_count", 0
                ),
                "dropout_hooks": last_dropout.get(
                    "dropout_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
            }
            if last_dropout is not None
            else None
        ),
        # Stale totals from the last tick: which beds'
        # monitors are frozen on their last reading right
        # now — plus how many stale hook events fired this
        # run, and whether the stale hooks are configured
        # and how many hook deliveries were invoked, failed,
        # retried, and delivered.
        "stale": (
            {
                "stale_beds": last_stale.get(
                    "stale_beds", []
                ),
                "event_count": last_stale.get(
                    "event_count", 0
                ),
                "stale_hooks": last_stale.get(
                    "stale_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
            }
            if last_stale is not None
            else None
        ),
        # Alarm-storm totals from the last tick: whether a storm
        # is open right now, how many alarms are inside the
        # trailing window, how many storm hook events fired this
        # run, and whether the alarm-storm hooks are configured
        # and how many hook deliveries were invoked, failed,
        # retried, and delivered — plus the acknowledgement
        # totals (how many storms there have been, how many are
        # acknowledged and how many are not, and the mean and
        # longest time from a storm's start to its last ack,
        # broken down by the shift that acknowledged each
        # storm),
        # the per-bed acknowledgement totals across storms,
        # the same totals split by bed and shift — which bed
        # is slowest on which shift — the slowest-bed alert
        # threshold, the effective threshold for each shift,
        # and the beds whose
        # mean time to ack across the storms they fully cleared
        # is above it, split by the shift that cleared each
        # bed, the per-bed history of those slowest-bed
        # alert episodes — when each bed crossed, its mean and
        # longest time then, the threshold, and when it
        # cleared — and the same episodes split by shift,
        # and the per-storm records.
        "alarm_storm": (
            {
                "storm_active": last_alarm_storm.get(
                    "storm_active", False
                ),
                "alarms_in_window": last_alarm_storm.get(
                    "alarms_in_window", 0
                ),
                "acknowledgement": last_alarm_storm.get(
                    "acknowledgement",
                    {
                        "storms": 0,
                        "acknowledged": 0,
                        "unacknowledged": 0,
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
                ),
                "storms": last_alarm_storm.get("storms", []),
                "bed_ack_totals": last_alarm_storm.get(
                    "bed_ack_totals", []
                ),
                "bed_ack_totals_by_shift": (
                    last_alarm_storm.get(
                        "bed_ack_totals_by_shift",
                        {"day": [], "night": []},
                    )
                ),
                "slowest_bed_alert_threshold_s": (
                    last_alarm_storm.get(
                        "slowest_bed_alert_threshold_s"
                    )
                ),
                "slowest_bed_alert_threshold_s_by_shift": (
                    last_alarm_storm.get(
                        "slowest_bed_alert_threshold_s_by_shift"
                    )
                ),
                "slowest_bed_alert_threshold_s_by_bed": (
                    last_alarm_storm.get(
                        "slowest_bed_alert_threshold_s_by_bed"
                    )
                ),
                "slowest_bed_alert_threshold_s_by_bed_and_shift": (
                    last_alarm_storm.get(
                        "slowest_bed_alert_threshold_s_by_bed_and_shift"
                    )
                ),
                "slowest_bed_alerts": last_alarm_storm.get(
                    "slowest_bed_alerts", []
                ),
                "slowest_bed_alerts_by_shift": (
                    last_alarm_storm.get(
                        "slowest_bed_alerts_by_shift",
                        {"day": [], "night": []},
                    )
                ),
                "slowest_bed_alert_episode_count": (
                    last_alarm_storm.get(
                        "slowest_bed_alert_episode_count", 0
                    )
                ),
                "slowest_bed_alert_episode_count_by_shift": (
                    last_alarm_storm.get(
                        "slowest_bed_alert_episode_count_by_shift",
                        {"day": 0, "night": 0},
                    )
                ),
                "slowest_bed_alert_history": (
                    last_alarm_storm.get(
                        "slowest_bed_alert_history", {}
                    )
                ),
                "slowest_bed_alert_history_by_shift": (
                    last_alarm_storm.get(
                        "slowest_bed_alert_history_by_shift",
                        {"day": [], "night": []},
                    )
                ),
                "event_count": last_alarm_storm.get(
                    "event_count", 0
                ),
                "alarm_storm_hooks": last_alarm_storm.get(
                    "alarm_storm_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
            }
            if last_alarm_storm is not None
            else None
        ),
        # Staffing totals from the last tick: the load factor, how
        # many extra nurses a NEWS2 staffing escalation has called
        # in, the staff an active staff-shortage event has taken
        # off the roster, and the escalation state — whether one
        # is configured and active, how many high-risk episodes
        # are open, and every escalation raised so far — plus
        # how many staff-shortage hook events fired this run,
        # and whether the staff-shortage hooks are configured
        # and how many hook deliveries were invoked, failed,
        # retried, and delivered.
        "staffing": (
            {
                "load_factor": last_staffing["load_factor"],
                "escalation_nurses": last_staffing.get(
                    "escalation_nurses", 0
                ),
                "shortage": last_staffing.get("shortage", {}),
                "escalation": last_staffing.get(
                    "escalation",
                    {
                        "configured": False,
                        "active": False,
                        "threshold_high": None,
                        "extra_nurses": 0,
                        "open_high_episodes": 0,
                        "escalations_raised": 0,
                        "escalations": [],
                    },
                ),
                "event_count": last_staffing.get("event_count", 0),
                "staff_shortage_hooks": last_staffing.get(
                    "staff_shortage_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
            }
            if last_staffing is not None
            else None
        ),
        # Network-outage totals from the last tick: how many
        # beds have their link down, how many readings are
        # buffered locally waiting to sync, how many were
        # buffered, synced, and dropped over the run, and how
        # many alarms raised while down are still undelivered
        # and how many have since synced — so a run's cut-off
        # link is visible without replaying every tick — plus
        # how many network-outage hook events fired this run,
        # and whether the network-outage hooks are configured
        # and how many hook deliveries were invoked, failed,
        # retried, and delivered.
        "network_outage": (
            {
                "beds_down": last_network_outage["beds_down"],
                "backlog": last_network_outage["backlog"],
                "buffered": last_network_outage["buffered"],
                "synced": last_network_outage["synced"],
                "dropped": last_network_outage["dropped"],
                "alarms_undelivered": last_network_outage[
                    "alarms_undelivered"
                ],
                "alarms_synced": last_network_outage["alarms_synced"],
                "beds": {
                    str(b["bed"]): b["backlog"]
                    for b in last_network_outage["beds"]
                    if b["backlog"] > 0
                },
                "event_count": last_network_outage.get(
                    "event_count", 0
                ),
                "network_outage_hooks": last_network_outage.get(
                    "network_outage_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
            }
            if last_network_outage is not None
            else None
        ),
        # Medication-stockout totals from the last tick: how many
        # beds have a medication stocked out, how many are
        # drifting off their drug, which medications are out, the
        # largest drift per vital, and each drifting bed's drift
        # — so a run's missed doses and their clinical cost are
        # visible without replaying every tick — plus how many
        # medication-stockout hook events fired this run, and
        # whether the medication-stockout hooks are configured
        # and how many hook deliveries were invoked, failed,
        # retried, and delivered.
        "medication_stockout": (
            {
                "beds_affected": last_medication_stockout[
                    "beds_affected"
                ],
                "beds_drifting": last_medication_stockout[
                    "beds_drifting"
                ],
                "meds": last_medication_stockout["meds"],
                "max_drift": last_medication_stockout["max_drift"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_medication_stockout["beds"]
                    if b["drifting"]
                },
                "event_count": last_medication_stockout.get(
                    "event_count", 0
                ),
                "medication_stockout_hooks": (
                    last_medication_stockout.get(
                        "medication_stockout_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_medication_stockout is not None
            else None
        ),
        # Pump-failure totals from the last tick: how many beds
        # have their pump down, how many are drifting off their
        # infusion, which infusions are stopped, the largest
        # drift per vital, and each drifting bed's drift — so a
        # run's failed pumps and their clinical cost are visible
        # without replaying every tick — plus how many
        # pump-failure hook events fired this run, and whether
        # the pump-failure hooks are configured and how many
        # hook deliveries were invoked, failed, retried, and
        # delivered.
        "pump_failure": (
            {
                "beds_affected": last_pump_failure["beds_affected"],
                "beds_drifting": last_pump_failure["beds_drifting"],
                "infusions": last_pump_failure["infusions"],
                "max_drift": last_pump_failure["max_drift"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_pump_failure["beds"]
                    if b["drifting"]
                },
                "event_count": last_pump_failure.get(
                    "event_count", 0
                ),
                "pump_failure_hooks": (
                    last_pump_failure.get(
                        "pump_failure_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_pump_failure is not None
            else None
        ),
        # Lab-delay totals from the last tick: how many beds are
        # still waiting on a result, how many have one past due,
        # how many results are pending, overdue, and landed, how
        # many a delay event pushed out and by how much, and how
        # many overdue alarms raised — plus each bed still
        # waiting, with the results it is waiting on — so a run's
        # late results and the discharges they held up are visible
        # without replaying every tick — plus how many lab-delay
        # hook events fired this run, and whether the lab-delay
        # hooks are configured and how many hook deliveries were
        # invoked, failed, retried, and delivered — and the same
        # for the lab-overdue hook events, which fire when a
        # result goes overdue and when it lands after being
        # overdue.
        "lab_delay": (
            {
                "beds_pending": last_lab_delay["beds_pending"],
                "beds_overdue": last_lab_delay["beds_overdue"],
                "labs_pending": last_lab_delay["labs_pending"],
                "labs_overdue": last_lab_delay["labs_overdue"],
                "labs_landed": last_lab_delay["labs_landed"],
                "labs_delayed": last_lab_delay["labs_delayed"],
                "total_delayed_s": last_lab_delay["total_delayed_s"],
                "overdue_raised": last_lab_delay["overdue_raised"],
                "beds": {
                    str(b["bed"]): {
                        "pending": b["pending"],
                        "overdue": b["overdue"],
                    }
                    for b in last_lab_delay["beds"]
                    if b["pending"] or b["overdue"]
                },
                "event_count": last_lab_delay.get(
                    "event_count", 0
                ),
                "lab_delay_hooks": (
                    last_lab_delay.get(
                        "lab_delay_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
                "lab_overdue_event_count": last_lab_delay.get(
                    "lab_overdue_event_count", 0
                ),
                "lab_overdue_hooks": (
                    last_lab_delay.get(
                        "lab_overdue_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_lab_delay is not None
            else None
        ),
        # Ventilator-failure totals from the last tick: how many
        # beds have a patient on a ventilator, how many have
        # their ventilator down, how many are drifting off
        # support, the largest drift per vital, and each
        # drifting bed's drift — so a run's failed ventilators
        # and their clinical cost are visible without replaying
        # every tick — plus how many ventilator-failure hook
        # events fired this run, and whether the
        # ventilator-failure hooks are configured and how many
        # hook deliveries were invoked, failed, retried, and
        # delivered.
        "ventilator_failure": (
            {
                "beds_on_ventilator": (
                    last_ventilator_failure["beds_on_ventilator"]
                ),
                "beds_affected": (
                    last_ventilator_failure["beds_affected"]
                ),
                "beds_drifting": (
                    last_ventilator_failure["beds_drifting"]
                ),
                "max_drift": last_ventilator_failure["max_drift"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_ventilator_failure["beds"]
                    if b["drifting"]
                },
                "event_count": last_ventilator_failure.get(
                    "event_count", 0
                ),
                "ventilator_failure_hooks": (
                    last_ventilator_failure.get(
                        "ventilator_failure_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_ventilator_failure is not None
            else None
        ),
        # Dialysis-failure totals from the last tick: how many
        # beds have a patient on dialysis, how many have
        # their machine down, how many are drifting off
        # treatment, the largest drift per vital, and each
        # drifting bed's drift — so a run's failed machines
        # and their clinical cost are visible without replaying
        # every tick — plus how many dialysis-failure hook
        # events fired this run, and whether the
        # dialysis-failure hooks are configured and how many
        # hook deliveries were invoked, failed, retried, and
        # delivered.
        "dialysis_failure": (
            {
                "beds_on_dialysis": (
                    last_dialysis_failure["beds_on_dialysis"]
                ),
                "beds_affected": (
                    last_dialysis_failure["beds_affected"]
                ),
                "beds_drifting": (
                    last_dialysis_failure["beds_drifting"]
                ),
                "max_drift": last_dialysis_failure["max_drift"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_dialysis_failure["beds"]
                    if b["drifting"]
                },
                "event_count": last_dialysis_failure.get(
                    "event_count", 0
                ),
                "dialysis_failure_hooks": (
                    last_dialysis_failure.get(
                        "dialysis_failure_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_dialysis_failure is not None
            else None
        ),
        # Cardiac-arrest totals from the last tick: how many
        # beds have a patient in arrest, how many are drifting
        # off a beating heart, the largest drift per vital,
        # and each drifting bed's drift — plus how many
        # cardiac-arrest hook events fired this run, and
        # whether the cardiac-arrest hooks are configured and
        # how many hook deliveries were invoked, failed,
        # retried, and delivered — so a run's arrests and
        # their clinical cost are visible without replaying
        # every tick.
        "cardiac_arrest": (
            {
                "beds_affected": (
                    last_cardiac_arrest["beds_affected"]
                ),
                "beds_drifting": (
                    last_cardiac_arrest["beds_drifting"]
                ),
                "max_drift": last_cardiac_arrest["max_drift"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_cardiac_arrest["beds"]
                    if b["drifting"]
                },
                "event_count": last_cardiac_arrest.get(
                    "event_count", 0
                ),
                "cardiac_arrest_hooks": (
                    last_cardiac_arrest.get(
                        "cardiac_arrest_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_cardiac_arrest is not None
            else None
        ),
        # Sepsis-deterioration totals from the last tick: how
        # many beds have a patient deteriorating, how many are
        # drifting septic, the largest drift per vital, and
        # each drifting bed's drift — plus how many sepsis
        # hook events fired this run, and whether the sepsis
        # hooks are configured and how many hook deliveries
        # were invoked, failed, retried, and delivered — so a
        # run's sepsis cases and their clinical cost are
        # visible without replaying every tick.
        "sepsis": (
            {
                "beds_affected": (
                    last_sepsis["beds_affected"]
                ),
                "beds_drifting": (
                    last_sepsis["beds_drifting"]
                ),
                "max_drift": last_sepsis["max_drift"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_sepsis["beds"]
                    if b["drifting"]
                },
                "event_count": last_sepsis.get(
                    "event_count", 0
                ),
                "sepsis_hooks": (
                    last_sepsis.get(
                        "sepsis_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_sepsis is not None
            else None
        ),
        # Anaphylaxis totals from the last tick: how many
        # beds have a patient reacting, how many are drifting,
        # the largest drift per vital, and each drifting bed's
        # drift — plus how many anaphylaxis hook events fired
        # this run, and whether the anaphylaxis hooks are
        # configured and how many hook deliveries were
        # invoked, failed, retried, and delivered — so a
        # run's reactions and their clinical cost are visible
        # without replaying every tick.
        "anaphylaxis": (
            {
                "beds_affected": (
                    last_anaphylaxis["beds_affected"]
                ),
                "beds_drifting": (
                    last_anaphylaxis["beds_drifting"]
                ),
                "max_drift": last_anaphylaxis["max_drift"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_anaphylaxis["beds"]
                    if b["drifting"]
                },
                "event_count": last_anaphylaxis.get(
                    "event_count", 0
                ),
                "anaphylaxis_hooks": (
                    last_anaphylaxis.get(
                        "anaphylaxis_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_anaphylaxis is not None
            else None
        ),
        # Hemorrhage totals from the last tick: how many
        # beds have a patient bleeding, how many are drifting,
        # the largest drift per vital, and each drifting bed's
        # drift — plus how many hemorrhage hook events fired
        # this run, and whether the hemorrhage hooks are
        # configured and how many hook deliveries were
        # invoked, failed, retried, and delivered — so a
        # run's bleeds and their clinical cost are visible
        # without replaying every tick.
        "hemorrhage": (
            {
                "beds_affected": (
                    last_hemorrhage["beds_affected"]
                ),
                "beds_drifting": (
                    last_hemorrhage["beds_drifting"]
                ),
                "max_drift": last_hemorrhage["max_drift"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_hemorrhage["beds"]
                    if b["drifting"]
                },
                "event_count": last_hemorrhage.get(
                    "event_count", 0
                ),
                "hemorrhage_hooks": (
                    last_hemorrhage.get(
                        "hemorrhage_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_hemorrhage is not None
            else None
        ),
        # Cold-exposure totals from the last tick: how many
        # beds have a patient exposed to the cold, how many
        # are drifting, the largest drift per vital, and each
        # drifting bed's drift — plus how many cold-exposure
        # hook events fired this run, and whether the
        # cold-exposure hooks are configured and how many hook
        # deliveries were invoked, failed, retried, and
        # delivered — so a run's cold exposures
        # and their clinical cost are visible without
        # replaying every tick.
        "cold_exposure": (
            {
                "beds_affected": (
                    last_cold_exposure["beds_affected"]
                ),
                "beds_drifting": (
                    last_cold_exposure["beds_drifting"]
                ),
                "max_drift": last_cold_exposure["max_drift"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_cold_exposure["beds"]
                    if b["drifting"]
                },
                "event_count": last_cold_exposure.get(
                    "event_count", 0
                ),
                "cold_exposure_hooks": (
                    last_cold_exposure.get(
                        "cold_exposure_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_cold_exposure is not None
            else None
        ),
        # Heat-exposure totals from the last tick: how many
        # beds have a patient exposed to the heat, how many
        # are drifting, the largest drift per vital, and each
        # drifting bed's drift — plus how many heat-exposure
        # hook events fired this run, and whether the
        # heat-exposure hooks are configured and how many hook
        # deliveries were invoked, failed, retried, and
        # delivered — so a run's heat exposures
        # and their clinical cost are visible without
        # replaying every tick.
        "heat_exposure": (
            {
                "beds_affected": (
                    last_heat_exposure["beds_affected"]
                ),
                "beds_drifting": (
                    last_heat_exposure["beds_drifting"]
                ),
                "max_drift": last_heat_exposure["max_drift"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_heat_exposure["beds"]
                    if b["drifting"]
                },
                "event_count": last_heat_exposure.get(
                    "event_count", 0
                ),
                "heat_exposure_hooks": (
                    last_heat_exposure.get(
                        "heat_exposure_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_heat_exposure is not None
            else None
        ),
        # Smoke-inhalation totals from the last tick: how
        # many beds have a patient breathing smoke, how
        # many are drifting, the largest drift per vital,
        # and each drifting bed's drift — plus how many
        # smoke-inhalation hook events fired this run, and
        # whether the smoke-inhalation hooks are
        # configured and how many hook deliveries were
        # invoked, failed, retried, and delivered — so a
        # run's smoke inhalations and their clinical cost
        # are visible without replaying every tick.
        "smoke_inhalation": (
            {
                "beds_affected": (
                    last_smoke_inhalation["beds_affected"]
                ),
                "beds_drifting": (
                    last_smoke_inhalation["beds_drifting"]
                ),
                "max_drift": last_smoke_inhalation["max_drift"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_smoke_inhalation["beds"]
                    if b["drifting"]
                },
                "event_count": last_smoke_inhalation.get(
                    "event_count", 0
                ),
                "smoke_inhalation_hooks": (
                    last_smoke_inhalation.get(
                        "smoke_inhalation_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_smoke_inhalation is not None
            else None
        ),
        # Opioid-overdose totals from the last tick: how
        # many beds have a patient overdosing, how many
        # are drifting, the largest drift per vital, and
        # each drifting bed's drift — plus how many
        # opioid-overdose hook events fired this run, and
        # whether the opioid-overdose hooks are
        # configured and how many hook deliveries were
        # invoked, failed, retried, and delivered — so a
        # run's opioid overdoses and their clinical cost
        # are visible without replaying every tick.
        "opioid_overdose": (
            {
                "beds_affected": (
                    last_opioid_overdose["beds_affected"]
                ),
                "beds_drifting": (
                    last_opioid_overdose["beds_drifting"]
                ),
                "max_drift": last_opioid_overdose["max_drift"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_opioid_overdose["beds"]
                    if b["drifting"]
                },
                "event_count": last_opioid_overdose.get(
                    "event_count", 0
                ),
                "opioid_overdose_hooks": (
                    last_opioid_overdose.get(
                        "opioid_overdose_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_opioid_overdose is not None
            else None
        ),
        # Pulmonary-embolism totals from the last tick:
        # how many beds have a patient embolising, how
        # many are drifting, the largest drift per vital,
        # and each drifting bed's drift — plus how many
        # pulmonary-embolism hook events fired this run,
        # and whether the pulmonary-embolism hooks are
        # configured and how many hook deliveries were
        # invoked, failed, retried, and delivered — so a
        # run's pulmonary embolisms and their clinical
        # cost are visible without replaying every tick.
        "pulmonary_embolism": (
            {
                "beds_affected": (
                    last_pulmonary_embolism["beds_affected"]
                ),
                "beds_drifting": (
                    last_pulmonary_embolism["beds_drifting"]
                ),
                "max_drift": last_pulmonary_embolism[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_pulmonary_embolism["beds"]
                    if b["drifting"]
                },
                "event_count": last_pulmonary_embolism.get(
                    "event_count", 0
                ),
                "pulmonary_embolism_hooks": (
                    last_pulmonary_embolism.get(
                        "pulmonary_embolism_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_pulmonary_embolism is not None
            else None
        ),
        # Stroke totals from the last tick: how many
        # beds have a patient having a stroke, how many
        # are drifting, the largest drift per vital, and
        # each drifting bed's drift — plus how many
        # stroke hook events fired this run, and whether
        # the stroke hooks are configured and how many
        # hook deliveries were invoked, failed, retried,
        # and delivered — so a run's strokes and their
        # clinical cost are visible without replaying
        # every tick.
        "stroke": (
            {
                "beds_affected": last_stroke["beds_affected"],
                "beds_drifting": last_stroke["beds_drifting"],
                "max_drift": last_stroke["max_drift"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_stroke["beds"]
                    if b["drifting"]
                },
                "event_count": last_stroke.get(
                    "event_count", 0
                ),
                "stroke_hooks": last_stroke.get(
                    "stroke_hooks",
                    {
                        "configured": False,
                        "invoked": 0,
                        "failed": 0,
                        "retries": 0,
                        "delivered": 0,
                    },
                ),
            }
            if last_stroke is not None
            else None
        ),
        # Hypoglycemia totals from the last tick: how
        # many beds have a hypoglycemic patient, how
        # many are drifting, the largest drift per
        # vital, and each drifting bed's drift — plus
        # how many hypoglycemia hook events fired this
        # run, and whether the hypoglycemia hooks are
        # configured and how many hook deliveries were
        # invoked, failed, retried, and delivered — so
        # a run's hypoglycemia and its clinical cost
        # are visible without replaying every tick.
        "hypoglycemia": (
            {
                "beds_affected": last_hypoglycemia[
                    "beds_affected"
                ],
                "beds_drifting": last_hypoglycemia[
                    "beds_drifting"
                ],
                "max_drift": last_hypoglycemia["max_drift"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_hypoglycemia["beds"]
                    if b["drifting"]
                },
                "event_count": last_hypoglycemia.get(
                    "event_count", 0
                ),
                "hypoglycemia_hooks": (
                    last_hypoglycemia.get(
                        "hypoglycemia_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_hypoglycemia is not None
            else None
        ),
        # Hyperkalemia totals from the last tick: how
        # many beds have a hyperkalemic patient, how
        # many are drifting, the largest drift per
        # vital, and each drifting bed's drift — plus
        # how many hyperkalemia hook events fired this
        # run, and whether the hyperkalemia hooks are
        # configured and how many hook deliveries were
        # invoked, failed, retried, and delivered — so
        # a run's hyperkalemia and its clinical cost
        # are visible without replaying every tick.
        "hyperkalemia": (
            {
                "beds_affected": last_hyperkalemia[
                    "beds_affected"
                ],
                "beds_drifting": last_hyperkalemia[
                    "beds_drifting"
                ],
                "max_drift": last_hyperkalemia["max_drift"],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_hyperkalemia["beds"]
                    if b["drifting"]
                },
                "event_count": last_hyperkalemia.get(
                    "event_count", 0
                ),
                "hyperkalemia_hooks": (
                    last_hyperkalemia.get(
                        "hyperkalemia_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_hyperkalemia is not None
            else None
        ),
        # Status-epilepticus totals from the last tick:
        # how many beds have a seizing patient, how many
        # are drifting, the largest drift per vital, and
        # each drifting bed's drift — plus how many
        # status-epilepticus hook events fired this
        # run, and whether the status-epilepticus
        # hooks are configured and how many hook
        # deliveries were invoked, failed, retried,
        # and delivered — so a run's status epilepticus
        # and its clinical cost are visible without
        # replaying every tick.
        "status_epilepticus": (
            {
                "beds_affected": last_status_epilepticus[
                    "beds_affected"
                ],
                "beds_drifting": last_status_epilepticus[
                    "beds_drifting"
                ],
                "max_drift": last_status_epilepticus[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_status_epilepticus["beds"]
                    if b["drifting"]
                },
                "event_count": last_status_epilepticus.get(
                    "event_count", 0
                ),
                "status_epilepticus_hooks": (
                    last_status_epilepticus.get(
                        "status_epilepticus_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_status_epilepticus is not None
            else None
        ),
        # Diabetic-ketoacidosis totals from the last
        # tick: how many beds have a patient in
        # ketoacidosis, how many are drifting, the
        # largest drift per vital, and each drifting
        # bed's drift — plus how many
        # diabetic-ketoacidosis hook events fired this
        # run, and whether the
        # diabetic-ketoacidosis hooks are configured
        # and how many hook deliveries were invoked,
        # failed, retried, and delivered — so a run's
        # ketoacidosis and its clinical cost are
        # visible without replaying every tick.
        "diabetic_ketoacidosis": (
            {
                "beds_affected": (
                    last_diabetic_ketoacidosis[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_diabetic_ketoacidosis[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_diabetic_ketoacidosis[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_diabetic_ketoacidosis[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_diabetic_ketoacidosis.get(
                        "event_count", 0
                    )
                ),
                "diabetic_ketoacidosis_hooks": (
                    last_diabetic_ketoacidosis.get(
                        "diabetic_ketoacidosis_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_diabetic_ketoacidosis is not None
            else None
        ),
        # Thyroid-storm totals from the last tick: how
        # many beds have a patient in thyroid storm, how
        # many are drifting, the largest drift per
        # vital, and each drifting bed's drift — plus
        # how many thyroid-storm hook events fired
        # this run, and whether the thyroid-storm
        # hooks are configured and how many hook
        # deliveries were invoked, failed, retried,
        # and delivered — so a run's thyroid storm
        # and its clinical cost are visible without
        # replaying every tick.
        "thyroid_storm": (
            {
                "beds_affected": (
                    last_thyroid_storm["beds_affected"]
                ),
                "beds_drifting": (
                    last_thyroid_storm["beds_drifting"]
                ),
                "max_drift": last_thyroid_storm[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_thyroid_storm["beds"]
                    if b["drifting"]
                },
                "event_count": (
                    last_thyroid_storm.get(
                        "event_count", 0
                    )
                ),
                "thyroid_storm_hooks": (
                    last_thyroid_storm.get(
                        "thyroid_storm_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_thyroid_storm is not None
            else None
        ),
        # Malignant-hyperthermia totals from the last tick: how
        # many beds have a patient in malignant hyperthermia, how
        # many are drifting, the largest drift per
        # vital, and each drifting bed's drift — plus how
        # many malignant-hyperthermia hook events fired
        # this run, and whether the
        # malignant-hyperthermia hooks are configured and
        # how many hook deliveries were invoked, failed,
        # retried, and delivered — so a run's malignant
        # hyperthermia and its clinical cost are visible
        # without replaying every tick.
        "malignant_hyperthermia": (
            {
                "beds_affected": (
                    last_malignant_hyperthermia["beds_affected"]
                ),
                "beds_drifting": (
                    last_malignant_hyperthermia["beds_drifting"]
                ),
                "max_drift": last_malignant_hyperthermia[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_malignant_hyperthermia["beds"]
                    if b["drifting"]
                },
                "event_count": (
                    last_malignant_hyperthermia.get(
                        "event_count", 0
                    )
                ),
                "malignant_hyperthermia_hooks": (
                    last_malignant_hyperthermia.get(
                        "malignant_hyperthermia_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_malignant_hyperthermia is not None
            else None
        ),
        # Tension-pneumothorax totals from the last tick: how
        # many beds have a patient with a tension
        # pneumothorax, how
        # many are drifting, the largest drift per
        # vital, and each drifting bed's drift — plus how
        # many tension-pneumothorax hook events fired
        # this run, and whether the
        # tension-pneumothorax hooks are configured and
        # how many hook deliveries were invoked, failed,
        # retried, and delivered — so a run's tension
        # pneumothorax and its clinical cost are visible
        # without replaying every tick.
        "tension_pneumothorax": (
            {
                "beds_affected": (
                    last_tension_pneumothorax["beds_affected"]
                ),
                "beds_drifting": (
                    last_tension_pneumothorax["beds_drifting"]
                ),
                "max_drift": last_tension_pneumothorax[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_tension_pneumothorax["beds"]
                    if b["drifting"]
                },
                "event_count": (
                    last_tension_pneumothorax.get(
                        "event_count", 0
                    )
                ),
                "tension_pneumothorax_hooks": (
                    last_tension_pneumothorax.get(
                        "tension_pneumothorax_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_tension_pneumothorax is not None
            else None
        ),
        # Adrenal-crisis totals from the last tick: how
        # many beds have a patient in adrenal crisis, how
        # many are drifting, the largest drift per
        # vital, and each drifting bed's drift — plus how
        # many adrenal-crisis hook events fired
        # this run, and whether the
        # adrenal-crisis hooks are configured and
        # how many hook deliveries were invoked, failed,
        # retried, and delivered — so a run's adrenal
        # crisis and its clinical cost are visible
        # without replaying every tick.
        "adrenal_crisis": (
            {
                "beds_affected": (
                    last_adrenal_crisis["beds_affected"]
                ),
                "beds_drifting": (
                    last_adrenal_crisis["beds_drifting"]
                ),
                "max_drift": last_adrenal_crisis[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_adrenal_crisis["beds"]
                    if b["drifting"]
                },
                "event_count": (
                    last_adrenal_crisis.get(
                        "event_count", 0
                    )
                ),
                "adrenal_crisis_hooks": (
                    last_adrenal_crisis.get(
                        "adrenal_crisis_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_adrenal_crisis is not None
            else None
        ),
        # Cardiogenic-shock totals from the last tick:
        # how many beds have a patient in cardiogenic
        # shock, how many are drifting, the largest
        # drift per vital, and each drifting bed's
        # drift — plus how many cardiogenic-shock
        # hook events fired this run, and whether the
        # cardiogenic-shock hooks are configured and
        # how many hook deliveries were invoked, failed,
        # retried, and delivered — so a run's
        # cardiogenic shock and its clinical cost are
        # visible without replaying every tick.
        "cardiogenic_shock": (
            {
                "beds_affected": (
                    last_cardiogenic_shock["beds_affected"]
                ),
                "beds_drifting": (
                    last_cardiogenic_shock["beds_drifting"]
                ),
                "max_drift": last_cardiogenic_shock[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_cardiogenic_shock["beds"]
                    if b["drifting"]
                },
                "event_count": (
                    last_cardiogenic_shock.get(
                        "event_count", 0
                    )
                ),
                "cardiogenic_shock_hooks": (
                    last_cardiogenic_shock.get(
                        "cardiogenic_shock_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_cardiogenic_shock is not None
            else None
        ),
        # Pericardial-tamponade totals from the last
        # tick: how many beds have a patient in
        # pericardial tamponade, how many are drifting,
        # the largest drift per vital, and each
        # drifting bed's drift — plus how many
        # pericardial-tamponade hook events fired this
        # run, and whether the pericardial-tamponade
        # hooks are configured and how many hook
        # deliveries were invoked, failed, retried,
        # and delivered — so a run's pericardial
        # tamponade and its clinical cost are visible
        # without replaying every tick.
        "pericardial_tamponade": (
            {
                "beds_affected": (
                    last_pericardial_tamponade[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_pericardial_tamponade[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_pericardial_tamponade[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_pericardial_tamponade[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_pericardial_tamponade.get(
                        "event_count", 0
                    )
                ),
                "pericardial_tamponade_hooks": (
                    last_pericardial_tamponade.get(
                        "pericardial_tamponade_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_pericardial_tamponade is not None
            else None
        ),
        # Asthma-exacerbation totals from the last
        # tick: how many beds have a patient in a
        # severe asthma exacerbation, how many are
        # drifting, the largest drift per vital, and
        # each drifting bed's drift — plus how many
        # asthma-exacerbation hook events fired this
        # run, and whether the asthma-exacerbation
        # hooks are configured and how many hook
        # deliveries were invoked, failed, retried,
        # and delivered — so a run's asthma
        # exacerbation and its clinical cost are
        # visible without replaying every tick.
        "asthma_exacerbation": (
            {
                "beds_affected": (
                    last_asthma_exacerbation[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_asthma_exacerbation[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_asthma_exacerbation[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_asthma_exacerbation[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_asthma_exacerbation.get(
                        "event_count", 0
                    )
                ),
                "asthma_exacerbation_hooks": (
                    last_asthma_exacerbation.get(
                        "asthma_exacerbation_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_asthma_exacerbation is not None
            else None
        ),
        # Serotonin-syndrome totals from the last
        # tick: how many beds have a patient in a
        # severe serotonin syndrome, how many are
        # drifting, the largest drift per vital, and
        # each drifting bed's drift — plus how many
        # serotonin-syndrome hook events fired this
        # run, and whether the serotonin-syndrome
        # hooks are configured and how many hook
        # deliveries were invoked, failed, retried,
        # and delivered — so a run's serotonin
        # syndrome and its clinical cost are
        # visible without replaying every tick.
        "serotonin_syndrome": (
            {
                "beds_affected": (
                    last_serotonin_syndrome[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_serotonin_syndrome[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_serotonin_syndrome[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_serotonin_syndrome[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_serotonin_syndrome.get(
                        "event_count", 0
                    )
                ),
                "serotonin_syndrome_hooks": (
                    last_serotonin_syndrome.get(
                        "serotonin_syndrome_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_serotonin_syndrome is not None
            else None
        ),
        # Myocardial-infarction totals from the last
        # tick: how many beds have a patient in a
        # severe myocardial infarction, how many are
        # drifting, the largest drift per vital, and
        # each drifting bed's drift — plus how many
        # myocardial-infarction hook events fired
        # this run, and whether the
        # myocardial-infarction hooks are configured
        # and how many hook deliveries were invoked,
        # failed, retried, and delivered — so a run's
        # myocardial infarction and its clinical cost
        # are visible without replaying every tick.
        "myocardial_infarction": (
            {
                "beds_affected": (
                    last_myocardial_infarction[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_myocardial_infarction[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_myocardial_infarction[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_myocardial_infarction[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_myocardial_infarction.get(
                        "event_count", 0
                    )
                ),
                "myocardial_infarction_hooks": (
                    last_myocardial_infarction.get(
                        "myocardial_infarction_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_myocardial_infarction is not None
            else None
        ),
        # Aortic-dissection totals from the last
        # tick: how many beds have a patient in a
        # severe aortic dissection, how many are
        # drifting, the largest drift per vital, and
        # each drifting bed's drift — plus how many
        # aortic-dissection hook events fired
        # this run, and whether the
        # aortic-dissection hooks are configured
        # and how many hook deliveries were invoked,
        # failed, retried, and delivered — so a run's
        # aortic dissection and its clinical cost
        # are visible without replaying every tick.
        "aortic_dissection": (
            {
                "beds_affected": (
                    last_aortic_dissection[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_aortic_dissection[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_aortic_dissection[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_aortic_dissection[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_aortic_dissection.get(
                        "event_count", 0
                    )
                ),
                "aortic_dissection_hooks": (
                    last_aortic_dissection.get(
                        "aortic_dissection_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_aortic_dissection is not None
            else None
        ),
        # Carbon-monoxide-poisoning totals from
        # the last tick: how many beds have a
        # patient being poisoned, how many are
        # drifting, the largest drift per vital,
        # and each drifting bed's drift — plus how
        # many carbon-monoxide-poisoning hook
        # events fired this run, and whether the
        # carbon-monoxide-poisoning hooks are
        # configured and how many hook deliveries
        # were invoked, failed, retried, and
        # delivered — so a run's poisoning and its
        # clinical cost are visible without
        # replaying every tick.
        "carbon_monoxide_poisoning": (
            {
                "beds_affected": (
                    last_carbon_monoxide_poisoning[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_carbon_monoxide_poisoning[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_carbon_monoxide_poisoning[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_carbon_monoxide_poisoning[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_carbon_monoxide_poisoning.get(
                        "event_count", 0
                    )
                ),
                "carbon_monoxide_poisoning_hooks": (
                    last_carbon_monoxide_poisoning.get(
                        "carbon_monoxide_poisoning_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_carbon_monoxide_poisoning is not None
            else None
        ),
        # Bacterial-meningitis totals from the
        # last tick: how many beds have a patient
        # with meningitis, how many are drifting,
        # the largest drift per vital, and each
        # drifting bed's drift — plus how many
        # bacterial-meningitis hook events fired
        # this run, and whether the
        # bacterial-meningitis hooks are
        # configured and how many hook deliveries
        # were invoked, failed, retried, and
        # delivered — so a run's meningitis and
        # its clinical cost are visible without
        # replaying every tick.
        "bacterial_meningitis": (
            {
                "beds_affected": (
                    last_bacterial_meningitis[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_bacterial_meningitis[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_bacterial_meningitis[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_bacterial_meningitis[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_bacterial_meningitis.get(
                        "event_count", 0
                    )
                ),
                "bacterial_meningitis_hooks": (
                    last_bacterial_meningitis.get(
                        "bacterial_meningitis_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_bacterial_meningitis is not None
            else None
        ),
        # Acute-pancreatitis totals from the
        # last tick: how many beds have a patient
        # with pancreatitis, how many are drifting,
        # the largest drift per vital, and each
        # drifting bed's drift — plus how many
        # acute-pancreatitis hook events fired
        # this run, and whether the
        # acute-pancreatitis hooks are
        # configured and how many hook deliveries
        # were invoked, failed, retried, and
        # delivered — so a run's pancreatitis and
        # its clinical cost are visible without
        # replaying every tick.
        "acute_pancreatitis": (
            {
                "beds_affected": (
                    last_acute_pancreatitis[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_acute_pancreatitis[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_acute_pancreatitis[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_acute_pancreatitis[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_acute_pancreatitis.get(
                        "event_count", 0
                    )
                ),
                "acute_pancreatitis_hooks": (
                    last_acute_pancreatitis.get(
                        "acute_pancreatitis_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_acute_pancreatitis is not None
            else None
        ),
        # Acute-cholecystitis totals from the
        # last tick: how many beds have a patient
        # with cholecystitis, how many are drifting,
        # the largest drift per vital, and each
        # drifting bed's drift — plus how many
        # acute-cholecystitis hook events fired
        # this run, and whether the
        # acute-cholecystitis hooks are
        # configured and how many hook deliveries
        # were invoked, failed, retried, and
        # delivered — so a run's cholecystitis and
        # its clinical cost are visible without
        # replaying every tick.
        "acute_cholecystitis": (
            {
                "beds_affected": (
                    last_acute_cholecystitis[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_acute_cholecystitis[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_acute_cholecystitis[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_acute_cholecystitis[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_acute_cholecystitis.get(
                        "event_count", 0
                    )
                ),
                "acute_cholecystitis_hooks": (
                    last_acute_cholecystitis.get(
                        "acute_cholecystitis_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_acute_cholecystitis is not None
            else None
        ),
        # Acute-appendicitis totals from the
        # last tick: how many beds have a patient
        # with appendicitis, how many are drifting,
        # the largest drift per vital, and each
        # drifting bed's drift — plus how many
        # acute-appendicitis hook events fired
        # this run, and whether the
        # acute-appendicitis hooks are
        # configured and how many hook deliveries
        # were invoked, failed, retried, and
        # delivered — so a run's appendicitis and
        # its clinical cost are visible without
        # replaying every tick.
        "acute_appendicitis": (
            {
                "beds_affected": (
                    last_acute_appendicitis[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_acute_appendicitis[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_acute_appendicitis[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_acute_appendicitis[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_acute_appendicitis.get(
                        "event_count", 0
                    )
                ),
                "acute_appendicitis_hooks": (
                    last_acute_appendicitis.get(
                        "acute_appendicitis_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_acute_appendicitis is not None
            else None
        ),
        # Acute-diverticulitis totals from the last
        # tick: how many beds have a patient with
        # diverticulitis, how many are drifting, the
        # largest drift per vital, and each drifting
        # bed's drift — plus how many
        # acute-diverticulitis hook events fired
        # this run, and whether the
        # acute-diverticulitis hooks are
        # configured and how many hook deliveries
        # were invoked, failed, retried, and
        # delivered — so a run's diverticulitis and
        # its clinical cost are visible without
        # replaying every tick.
        "acute_diverticulitis": (
            {
                "beds_affected": (
                    last_acute_diverticulitis[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_acute_diverticulitis[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_acute_diverticulitis[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_acute_diverticulitis[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_acute_diverticulitis.get(
                        "event_count", 0
                    )
                ),
                "acute_diverticulitis_hooks": (
                    last_acute_diverticulitis.get(
                        "acute_diverticulitis_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_acute_diverticulitis is not None
            else None
        ),
        # Pyelonephritis totals from the last tick:
        # how many beds have a patient with
        # pyelonephritis, how many are drifting, the
        # largest drift per vital, and each drifting
        # bed's drift — plus how many pyelonephritis
        # hook events fired this run, and whether
        # the pyelonephritis hooks are configured
        # and how many hook deliveries were invoked,
        # failed, retried, and delivered — so a
        # run's pyelonephritis and its clinical cost
        # are visible without replaying every tick.
        "pyelonephritis": (
            {
                "beds_affected": (
                    last_pyelonephritis[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_pyelonephritis[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_pyelonephritis[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_pyelonephritis[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_pyelonephritis.get(
                        "event_count", 0
                    )
                ),
                "pyelonephritis_hooks": (
                    last_pyelonephritis.get(
                        "pyelonephritis_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_pyelonephritis is not None
            else None
        ),
        # Acute-pneumonia totals from the last
        # tick: how many beds have a patient with
        # acute pneumonia, how many are drifting,
        # the largest drift per vital, and each
        # drifting bed's drift — plus how many
        # acute-pneumonia hook events fired this
        # run, and whether the acute-pneumonia
        # hooks are configured and how many hook
        # deliveries were invoked, failed,
        # retried, and delivered — so a run's acute
        # pneumonia and its clinical cost are
        # visible without replaying every tick.
        "acute_pneumonia": (
            {
                "beds_affected": (
                    last_acute_pneumonia[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_acute_pneumonia[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_acute_pneumonia[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_acute_pneumonia[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_acute_pneumonia.get(
                        "event_count", 0
                    )
                ),
                "acute_pneumonia_hooks": (
                    last_acute_pneumonia.get(
                        "acute_pneumonia_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_acute_pneumonia is not None
            else None
        ),
        # COPD-exacerbation totals from the last
        # tick: how many beds have a patient
        # having a COPD exacerbation, how many
        # are drifting, the largest drift per
        # vital, and each drifting bed's drift — plus how
        # many COPD-exacerbation hook events fired this
        # run, and whether the COPD-exacerbation
        # hooks are configured and how many hook
        # deliveries were invoked, failed,
        # retried, and delivered — so a run's COPD
        # exacerbation and its clinical cost are
        # visible without replaying every tick.
        "copd_exacerbation": (
            {
                "beds_affected": (
                    last_copd_exacerbation[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_copd_exacerbation[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_copd_exacerbation[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_copd_exacerbation[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_copd_exacerbation.get(
                        "event_count", 0
                    )
                ),
                "copd_exacerbation_hooks": (
                    last_copd_exacerbation.get(
                        "copd_exacerbation_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_copd_exacerbation is not None
            else None
        ),
        # acute-heart-failure totals from the last
        # tick: how many beds have a patient
        # in acute heart failure, how many
        # are drifting, the largest drift per
        # vital, and each drifting bed's drift — plus how
        # many acute-heart-failure hook events fired this
        # run, and whether the acute-heart-failure
        # hooks are configured and how many hook
        # deliveries were invoked, failed,
        # retried, and delivered — so a run's acute
        # heart failure and its clinical cost are
        # visible without replaying every tick.
        "acute_heart_failure": (
            {
                "beds_affected": (
                    last_acute_heart_failure[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_acute_heart_failure[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_acute_heart_failure[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_acute_heart_failure[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_acute_heart_failure.get(
                        "event_count", 0
                    )
                ),
                "acute_heart_failure_hooks": (
                    last_acute_heart_failure.get(
                        "acute_heart_failure_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_acute_heart_failure is not None
            else None
        ),
        # alcohol-withdrawal totals from the last
        # tick: how many beds have a patient
        # in alcohol withdrawal, how many
        # are drifting, the largest drift per
        # vital, and each drifting bed's drift — plus how
        # many alcohol-withdrawal hook events fired this
        # run, and whether the alcohol-withdrawal
        # hooks are configured and how many hook
        # deliveries were invoked, failed,
        # retried, and delivered — so a run's alcohol
        # withdrawal and its clinical cost are
        # visible without replaying every tick.
        "alcohol_withdrawal": (
            {
                "beds_affected": (
                    last_alcohol_withdrawal[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_alcohol_withdrawal[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_alcohol_withdrawal[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_alcohol_withdrawal[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_alcohol_withdrawal.get(
                        "event_count", 0
                    )
                ),
                "alcohol_withdrawal_hooks": (
                    last_alcohol_withdrawal.get(
                        "alcohol_withdrawal_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_alcohol_withdrawal is not None
            else None
        ),
        # bowel-obstruction totals from the last
        # tick: how many beds have a patient
        # with a bowel obstruction, how many
        # are drifting, the largest drift per
        # vital, and each drifting bed's drift — plus how
        # many bowel-obstruction hook events fired this
        # run, and whether the bowel-obstruction
        # hooks are configured and how many hook
        # deliveries were invoked, failed,
        # retried, and delivered — so a run's bowel
        # obstruction and its clinical cost are
        # visible without replaying every tick.
        "bowel_obstruction": (
            {
                "beds_affected": (
                    last_bowel_obstruction[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_bowel_obstruction[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_bowel_obstruction[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_bowel_obstruction[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_bowel_obstruction.get(
                        "event_count", 0
                    )
                ),
                "bowel_obstruction_hooks": (
                    last_bowel_obstruction.get(
                        "bowel_obstruction_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_bowel_obstruction is not None
            else None
        ),
        # acute-kidney-injury totals from the last
        # tick: how many beds have a patient with
        # acute kidney injury, how many are drifting,
        # the largest drift per vital, and each
        # drifting bed's drift — plus how many
        # acute-kidney-injury hook events fired this
        # run, and whether the acute-kidney-injury
        # hooks are configured and how many hook
        # deliveries were invoked, failed, retried,
        # and delivered — so a run's acute kidney
        # injury and its clinical cost are visible
        # without replaying every tick.
        "acute_kidney_injury": (
            {
                "beds_affected": (
                    last_acute_kidney_injury[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_acute_kidney_injury[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_acute_kidney_injury[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_acute_kidney_injury[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_acute_kidney_injury.get(
                        "event_count", 0
                    )
                ),
                "acute_kidney_injury_hooks": (
                    last_acute_kidney_injury.get(
                        "acute_kidney_injury_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_acute_kidney_injury is not None
            else None
        ),
        # acute_liver_failure totals from the last
        # tick: how many beds have a patient with
        # acute_liver_failure, how many are drifting,
        # the largest drift per vital, and each
        # drifting bed's drift — plus how many
        # acute-liver-failure hook events fired
        # this run, and whether the
        # acute-liver-failure hooks are configured
        # and how many hook deliveries were
        # invoked, failed, retried, and delivered
        # — so a run's acute_liver_failure and its
        # clinical cost are visible without
        # replaying every tick.
        "acute_liver_failure": (
            {
                "beds_affected": (
                    last_acute_liver_failure[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_acute_liver_failure[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_acute_liver_failure[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_acute_liver_failure[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_acute_liver_failure.get(
                        "event_count", 0
                    )
                ),
                "acute_liver_failure_hooks": (
                    last_acute_liver_failure.get(
                        "acute_liver_failure_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_acute_liver_failure is not None
            else None
        ),
        # necrotizing_fasciitis totals from the last
        # tick: how many beds have a patient with
        # necrotizing_fasciitis, how many are drifting,
        # the largest drift per vital, and each
        # drifting bed's drift — plus how many
        # necrotizing-fasciitis hook events fired
        # this run, and whether the
        # necrotizing-fasciitis hooks are configured
        # and how many hook deliveries were
        # invoked, failed, retried, and delivered
        # — so a run's necrotizing_fasciitis and its
        # clinical cost are visible without
        # replaying every tick.
        "necrotizing_fasciitis": (
            {
                "beds_affected": (
                    last_necrotizing_fasciitis[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_necrotizing_fasciitis[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_necrotizing_fasciitis[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_necrotizing_fasciitis[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_necrotizing_fasciitis.get(
                        "event_count", 0
                    )
                ),
                "necrotizing_fasciitis_hooks": (
                    last_necrotizing_fasciitis.get(
                        "necrotizing_fasciitis_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_necrotizing_fasciitis is not None
            else None
        ),
        # toxic_shock_syndrome totals from the last
        # tick: how many beds have a patient with
        # toxic_shock_syndrome, how many are drifting,
        # the largest drift per vital, and each
        # drifting bed's drift — plus how many
        # toxic-shock-syndrome hook events fired
        # this run, and whether the
        # toxic-shock-syndrome hooks are configured
        # and how many hook deliveries were
        # invoked, failed, retried, and delivered
        # — so a run's toxic_shock_syndrome and its
        # clinical cost are visible without
        # replaying every tick.
        "toxic_shock_syndrome": (
            {
                "beds_affected": (
                    last_toxic_shock_syndrome[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_toxic_shock_syndrome[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_toxic_shock_syndrome[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_toxic_shock_syndrome[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_toxic_shock_syndrome.get(
                        "event_count", 0
                    )
                ),
                "toxic_shock_syndrome_hooks": (
                    last_toxic_shock_syndrome.get(
                        "toxic_shock_syndrome_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_toxic_shock_syndrome is not None
            else None
        ),
        # myxedema_coma totals from the last
        # tick: how many beds have a patient with
        # myxedema_coma, how many are drifting,
        # the largest drift per vital, and each
        # drifting bed's drift — plus how many
        # myxedema-coma hook events fired this
        # run, and whether the myxedema-coma
        # hooks are configured and how many hook
        # deliveries were invoked, failed,
        # retried, and delivered — so a run's
        # myxedema_coma and its clinical cost are
        # visible without replaying every tick.
        "myxedema_coma": (
            {
                "beds_affected": (
                    last_myxedema_coma[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_myxedema_coma[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_myxedema_coma[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_myxedema_coma[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_myxedema_coma.get(
                        "event_count", 0
                    )
                ),
                "myxedema_coma_hooks": (
                    last_myxedema_coma.get(
                        "myxedema_coma_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_myxedema_coma is not None
            else None
        ),
        # acute_respiratory_distress_syndrome totals
        # from the last tick: how many beds have
        # a patient with
        # acute_respiratory_distress_syndrome, how
        # many are drifting, the largest drift
        # per vital, and each drifting bed's
        # drift — plus how many
        # acute-respiratory-distress-syndrome hook
        # events fired this run, and whether the
        # acute-respiratory-distress-syndrome hooks
        # are configured and how many hook
        # deliveries were invoked, failed,
        # retried, and delivered — so a run's
        # acute_respiratory_distress_syndrome and its
        # clinical cost are visible without
        # replaying every tick.
        "acute_respiratory_distress_syndrome": (
            {
                "beds_affected": (
                    last_acute_respiratory_distress_syndrome[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_acute_respiratory_distress_syndrome[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_acute_respiratory_distress_syndrome[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_acute_respiratory_distress_syndrome[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_acute_respiratory_distress_syndrome.get(
                        "event_count", 0
                    )
                ),
                "acute_respiratory_distress_syndrome_hooks": (
                    last_acute_respiratory_distress_syndrome.get(
                        "acute_respiratory_distress_syndrome_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_acute_respiratory_distress_syndrome is not None
            else None
        ),
        # hypertensive_emergency totals
        # from the last tick: how many beds have
        # a patient with
        # hypertensive_emergency, how
        # many are drifting, the largest drift
        # per vital, and each drifting bed's
        # drift — plus how many
        # hypertensive-emergency hook events
        # fired this run, and whether the
        # hypertensive-emergency hooks are
        # configured and how many hook
        # deliveries were invoked, failed,
        # retried, and delivered — so a run's
        # hypertensive_emergency and its
        # clinical cost are visible without
        # replaying every tick.
        "hypertensive_emergency": (
            {
                "beds_affected": (
                    last_hypertensive_emergency[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_hypertensive_emergency[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_hypertensive_emergency[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_hypertensive_emergency[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_hypertensive_emergency.get(
                        "event_count", 0
                    )
                ),
                "hypertensive_emergency_hooks": (
                    last_hypertensive_emergency.get(
                        "hypertensive_emergency_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_hypertensive_emergency is not None
            else None
        ),
        # neuroleptic_malignant_syndrome
        # totals from the last tick: how many
        # beds have a patient with
        # neuroleptic_malignant_syndrome, how
        # many are drifting, the largest drift
        # per vital, and each drifting bed's
        # drift — plus how many
        # neuroleptic-malignant-syndrome hook
        # events fired this run, and whether
        # the neuroleptic-malignant-syndrome
        # hooks are configured and how many
        # hook deliveries were invoked,
        # failed, retried, and delivered — so
        # a run's
        # neuroleptic_malignant_syndrome and
        # its clinical cost are visible
        # without replaying every tick.
        "neuroleptic_malignant_syndrome": (
            {
                "beds_affected": (
                    last_neuroleptic_malignant_syndrome[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_neuroleptic_malignant_syndrome[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_neuroleptic_malignant_syndrome[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_neuroleptic_malignant_syndrome[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_neuroleptic_malignant_syndrome.get(
                        "event_count", 0
                    )
                ),
                "neuroleptic_malignant_syndrome_hooks": (
                    last_neuroleptic_malignant_syndrome.get(
                        "neuroleptic_malignant_syndrome_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_neuroleptic_malignant_syndrome is not None
            else None
        ),
        # acute_mesenteric_ischemia
        # totals from the last tick: how
        # many beds have a patient with
        # acute_mesenteric_ischemia, how
        # many are drifting, the largest
        # drift per vital, and each
        # drifting bed's drift — plus how many
        # acute-mesenteric-ischemia hook
        # events fired this run, and whether
        # the acute-mesenteric-ischemia hooks
        # are configured and how many hook
        # deliveries were invoked, failed,
        # retried, and delivered — so a run's
        # acute_mesenteric_ischemia and
        # its clinical cost are visible
        # without replaying every tick.
        "acute_mesenteric_ischemia": (
            {
                "beds_affected": (
                    last_acute_mesenteric_ischemia[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_acute_mesenteric_ischemia[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_acute_mesenteric_ischemia[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_acute_mesenteric_ischemia[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_acute_mesenteric_ischemia.get(
                        "event_count", 0
                    )
                ),
                "acute_mesenteric_ischemia_hooks": (
                    last_acute_mesenteric_ischemia.get(
                        "acute_mesenteric_ischemia_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_acute_mesenteric_ischemia is not None
            else None
        ),
        # acute_cholangitis
        # totals from the last tick: how
        # many beds have a patient with
        # acute_cholangitis, how
        # many are drifting, the largest
        # drift per vital, and each
        # drifting bed's drift — plus how many
        # acute-cholangitis hook
        # events fired this run, and whether
        # the acute-cholangitis hooks
        # are configured and how many hook
        # deliveries were invoked, failed,
        # retried, and delivered — so a run's
        # acute_cholangitis and
        # its clinical cost are visible
        # without replaying every tick.
        "acute_cholangitis": (
            {
                "beds_affected": (
                    last_acute_cholangitis[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_acute_cholangitis[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_acute_cholangitis[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_acute_cholangitis[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_acute_cholangitis.get(
                        "event_count", 0
                    )
                ),
                "acute_cholangitis_hooks": (
                    last_acute_cholangitis.get(
                        "acute_cholangitis_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_acute_cholangitis is not None
            else None
        ),
        # hemolytic_transfusion_reaction
        # totals from the last tick: how
        # many beds have a patient with
        # hemolytic_transfusion_reaction, how
        # many are drifting, the largest
        # drift per vital, and each
        # drifting bed's drift — plus how many
        # hemolytic-transfusion-reaction hook
        # events fired this run, and whether
        # the hemolytic-transfusion-reaction
        # hooks are configured and how many
        # hook deliveries were invoked, failed,
        # retried, and delivered — so a run's
        # hemolytic_transfusion_reaction and
        # its clinical cost are visible
        # without replaying every tick.
        "hemolytic_transfusion_reaction": (
            {
                "beds_affected": (
                    last_hemolytic_transfusion_reaction[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_hemolytic_transfusion_reaction[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_hemolytic_transfusion_reaction[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_hemolytic_transfusion_reaction[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_hemolytic_transfusion_reaction.get(
                        "event_count", 0
                    )
                ),
                "hemolytic_transfusion_reaction_hooks": (
                    last_hemolytic_transfusion_reaction.get(
                        "hemolytic_transfusion_reaction_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_hemolytic_transfusion_reaction is not None
            else None
        ),
        # rhabdomyolysis totals from the last
        # tick: how many beds have a patient with
        # rhabdomyolysis, how many are drifting,
        # the largest drift per vital, and each
        # drifting bed's drift — plus how many
        # rhabdomyolysis hook events fired this
        # run, and whether the rhabdomyolysis
        # hooks are configured and how many hook
        # deliveries were invoked, failed, retried,
        # and delivered — so a run's
        # rhabdomyolysis and its clinical cost are
        # visible without replaying every tick.
        "rhabdomyolysis": (
            {
                "beds_affected": (
                    last_rhabdomyolysis[
                        "beds_affected"
                    ]
                ),
                "beds_drifting": (
                    last_rhabdomyolysis[
                        "beds_drifting"
                    ]
                ),
                "max_drift": last_rhabdomyolysis[
                    "max_drift"
                ],
                "beds": {
                    str(b["bed"]): b["drift"]
                    for b in last_rhabdomyolysis[
                        "beds"
                    ]
                    if b["drifting"]
                },
                "event_count": (
                    last_rhabdomyolysis.get(
                        "event_count", 0
                    )
                ),
                "rhabdomyolysis_hooks": (
                    last_rhabdomyolysis.get(
                        "rhabdomyolysis_hooks",
                        {
                            "configured": False,
                            "invoked": 0,
                            "failed": 0,
                            "retries": 0,
                            "delivered": 0,
                        },
                    )
                ),
            }
            if last_rhabdomyolysis is not None
            else None
        ),
    }
