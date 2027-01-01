# ward-in-a-box

A simulated hospital ward as a load and chaos generator for health software.

## What it is

A pure Python 3 (stdlib only) simulator of a small ward — 12 beds by
default, each with a virtual monitor emitting vitals (heart rate, SpO2,
blood pressure, temperature, respiratory rate) at a configurable rate.
A chaos engine injects the failures real ward software has to survive:
device dropout, alarm storms, stale readings, network partitions
between the ward and the server, network outages that cut the
link to the central station while the monitors keep recording
locally, pharmacy stockouts, infusion pump failures that stop
a patient's drug mid-infusion, ventilator failures that leave a
ventilated patient losing saturation and breathing faster,
dialysis failures that leave a patient off renal replacement
with a climbing heart rate and blood pressure, cardiac
arrests that stop a patient's heart beating effectively,
sepsis deterioration that sends a patient's temperature,
heart rate, and respiratory rate climbing while their blood
pressure falls, anaphylaxis that sends a patient's saturation
falling and their breathing rate climbing while their blood
pressure collapses, hemorrhage that bleeds a patient until
their blood pressure falls and their heart races to
compensate, cold exposure that cools a patient until their
temperature, heart rate, and breathing all fall, heat
exposure that overheats a patient until their temperature,
heart rate, and breathing all climb while their blood
pressure falls, smoke inhalation that desaturates a
patient until their saturation falls and their breathing
and heart rate climb, an opioid overdose that depresses
a patient's breathing until their respiratory rate,
saturation, heart rate, and blood pressure all fall, a
pulmonary embolism that obstructs a patient's pulmonary
arteries until their saturation and blood pressure fall
while their breathing and heart rate climb, a stroke
that blocks or bursts a cerebral vessel until their
blood pressure climbs while their heart rate,
breathing, and saturation fall, hypoglycemia that
crashes a patient's blood glucose until their heart
rate, breathing, and blood pressure climb while their
temperature and saturation fall, hyperkalemia that
climbs a patient's serum potassium until their heart
rate, blood pressure, breathing, saturation, and
temperature all fall as cardiac conduction slows,
status epilepticus that keeps a patient's seizure
going until their heart rate, blood pressure,
breathing, and temperature all climb while their
saturation falls, diabetic ketoacidosis that drives
a patient's breathing fastest (Kussmaul breathing)
while dehydration climbs their heart rate and drops
their blood pressure, thyroid storm that drives a
patient's heart rate, temperature, blood pressure,
and breathing climbing while their saturation
slips, malignant hyperthermia that drives a
patient's temperature climbing fastest of any kind
while their heart rate, blood pressure, and
breathing climb and their saturation slips, tension
pneumothorax that collapses a patient's lung until
their breathing climbs fastest of any kind while
their saturation and blood pressure fall and their
heart rate climbs, adrenal crisis that drops a
patient's blood pressure fastest of any kind while
their heart rate, breathing, and temperature climb
and their saturation slips, cardiogenic shock that
fails a patient's heart as a pump until their blood
pressure, saturation, and temperature fall while
their heart rate and breathing climb to compensate,
pericardial tamponade that compresses a patient's
heart until their blood pressure, saturation, and
temperature fall while their heart rate and
breathing climb to compensate, an asthma
exacerbation that narrows a patient's airways
until their breathing climbs fastest of any kind
and their saturation falls while their heart rate
and blood pressure climb, serotonin syndrome
that floods a patient with serotonin until their
temperature and breathing climb and their
saturation falls while their heart rate and
blood pressure climb, myocardial infarction
that starves a patient's heart muscle until their
heart rate, breathing, and temperature climb and
their saturation and blood pressure fall, aortic
dissection that splits a patient's aortic wall
until their heart rate, breathing, and temperature
climb and their saturation and blood pressure
fall, carbon monoxide poisoning that starves a
patient's tissues while their saturation stays
falsely reassuring and their heart rate and
breathing climb and their blood pressure falls,
bacterial meningitis that inflames a patient's
meninges until their temperature, heart rate, and
breathing climb and their saturation and blood
pressure fall,
acute pancreatitis that inflames a patient's
pancreas until their temperature, heart rate, and
breathing climb and their saturation and blood
pressure fall, acute cholecystitis that inflames
a patient's gallbladder until their temperature,
heart rate, and breathing climb and their
saturation and blood pressure fall,
acute appendicitis that inflames a patient's
appendix until their temperature, heart rate,
and breathing climb and their saturation and
blood pressure fall,
acute diverticulitis that inflames a patient's
bowel wall until their temperature, heart rate,
and breathing climb and their saturation and
blood pressure fall,
pyelonephritis that infects a patient's kidney
until their temperature, heart rate, and
breathing climb and their saturation and blood
pressure fall,
acute pneumonia that consolidates a patient's
lung until their breathing, temperature, and
heart rate climb and their saturation and blood
pressure fall,
a COPD exacerbation that narrows a patient's
airways until their breathing, heart rate, and
blood pressure climb and their saturation
falls,
acute heart failure that floods a patient's
lungs with pulmonary oedema until their
breathing, heart rate, and blood pressure
climb and their saturation falls,
alcohol withdrawal that unleashes a
sympathetic surge until a patient's heart
rate, blood pressure, breathing, and
temperature climb and their saturation slips,
bowel obstruction that traps fluid and gas
until a patient's heart rate, breathing, and
temperature climb and their blood pressure
and saturation fall,
acute kidney injury that stops the kidneys
clearing fluid, acid, and potassium until a
patient's heart rate, breathing, blood
pressure, and temperature climb and their
saturation falls,
acute liver failure that overwhelms the liver until
a patient's heart rate, breathing, and
temperature climb and their blood pressure
and saturation fall,
necrotizing fasciitis that destroys fascia and soft tissue until
a patient's heart rate, breathing, and
temperature climb and their blood pressure
and saturation fall,
toxic shock syndrome that floods the circulation with toxins until
a patient's heart rate, breathing, and
temperature climb and their blood pressure
and saturation fall,
myxedema coma that slows metabolism until
a patient's heart rate, breathing,
temperature, blood pressure, and saturation
all fall, acute respiratory distress
syndrome that floods a patient's alveoli
until their breathing, heart rate, and
temperature climb and their saturation and
blood pressure fall,
hypertensive emergency that surges a
patient's blood pressure until their
systolic and diastolic pressures, heart
rate, breathing, and temperature climb
and their saturation falls,
neuroleptic malignant syndrome that locks
a patient's muscles rigid until their
temperature, heart rate, breathing, and
blood pressure climb and their saturation
falls,
acute mesenteric ischemia that starves a
patient's bowel of blood until their heart
rate, breathing, and temperature climb and
their blood pressure and saturation fall,
acute cholangitis that blocks a
patient's bile duct with infected bile until their heart
rate, breathing, and temperature climb and
their blood pressure and saturation fall,
hemolytic transfusion reaction that destroys
transfused red blood cells until their heart
rate, breathing, and temperature climb and
their blood pressure and saturation fall,
rhabdomyolysis that breaks down muscle until
a patient's heart rate, breathing, and
temperature climb and their blood pressure
and saturation fall,
and lab results that come back late and hold up a discharge. An HTTP endpoint streams the vitals as
JSON lines so real health software can be tested against it, and a small
CLI runs a scenario file.

## What it is not

This is **not medical software**. It does not monitor real patients, it
does not diagnose or treat anything, and it must never be used in a
clinical setting. Every reading is synthetic, generated by a random
walk inside plausible ranges. It is a test tool for software, nothing
more.

## Quickstart

```sh
# Run the example scenario (12 beds, chaos starts at 30s)
python3 -m ward.cli scenarios/example.json

# Admissions ramp-up: 4 beds over 10s, then 8 by 50s, then all 12 by 70s
python3 -m ward.cli scenarios/ramp-up.json

# Ad-hoc ward: 6 beds at 2 Hz on port 9000
python3 -m ward.cli --beds 6 --rate 2 --port 9000

# Print one snapshot and exit
python3 -m ward.cli --beds 4 --once

# Record a run to a file, then summarise it (or replay its ticks)
python3 -m ward.cli scenarios/example.json --seed 42 --record run.jsonl
python3 -m ward.cli --summary run.jsonl
python3 -m ward.cli --replay run.jsonl

# Staffing demo: full day roster, one nurse on nights from 19:00
python3 -m ward.cli scenarios/staffing.json --seed 42

# Bed turnover: beds 1 and 2 discharge, clean for 10s, then refill
python3 -m ward.cli scenarios/turnover.json --seed 42

# Medication: interaction warnings up front, insulin missed on thin nights
python3 -m ward.cli scenarios/meds.json --seed 42

# Pharmacy stockout: insulin unavailable 5-3005 s, two doses skipped
python3 -m ward.cli scenarios/stockout.json --seed 42

# Triage intake: five patients queue up, two critical ones take beds
# 1 and 2 as they free up after discharge and cleaning
python3 -m ward.cli scenarios/triage.json --seed 42

# Wait-time alarms: a critical patient waiting 5 s and a low-acuity
# patient waiting 20 s both raise alarms while the ward stays full
python3 -m ward.cli scenarios/wait-alarm.json --seed 42

# Walk-in arrivals: quiet overnight, busy at midday, beds freeing
# up after discharge and cleaning
python3 -m ward.cli scenarios/arrivals.json --seed 42

# Arrival-rate ramp-up: walk-ins build from 60/hr to 1800/hr
# over 60 s instead of switching on at a flat rate
python3 -m ward.cli scenarios/arrival-ramp.json --seed 42

# ED boarding: one patient queues, one boards in the ED, a third is
# diverted; the boarded patient takes the first freed bed
python3 -m ward.cli scenarios/boarding.json --seed 42

# Boarding-full alarm: boarding fills, two arrivals divert while it
# is full (one alarm episode, two diversions), the alarm clears when
# the boarded patient takes the bed freed at 15 s
python3 -m ward.cli scenarios/boarding-full.json --seed 42

# Boarding-full alarm hooks: the same ward, with the boarding-full
# alarm episode also POSTed to a webhook (here a placeholder URL —
# point it at your own endpoint; a dead endpoint is logged, never
# fatal)
python3 -m ward.cli scenarios/boarding-full-hooks.json --seed 42

# Wait-time alarm hooks: the same ward as wait-alarm, with each
# wait-time alarm also POSTed to a webhook (here a placeholder URL —
# point it at your own endpoint; a dead endpoint is logged, never
# fatal)
python3 -m ward.cli scenarios/wait-time-hooks.json --seed 42

# Missed-dose hooks: no nurse on shift, so the insulin dose due
# at 0 s is missed at 60 s, and the dose due at 3600 s is skipped
# because the pharmacy is out of insulin — both POSTed to a
# webhook (here a placeholder URL — point it at your own endpoint;
# a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/missed-dose-hooks.json --seed 42

# Discharge planning: three orders, one cleaning slot — two
# discharges wait for a slot and land 10 s and 8 s late
python3 -m ward.cli scenarios/discharge.json --seed 42

# Discharge readiness: one patient ready from 5 s, one once its
# dose lands at 30 s, one never (missed insulin), one in and out
# with a fever
python3 -m ward.cli scenarios/discharge-ready.json --seed 42

# Discharge-readiness hooks: the same ward, with every readiness
# flip also POSTed to a webhook (here a placeholder URL — point it
# at your own endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/discharge-readiness-hooks.json --seed 42

# Discharge-priority hooks: the same ward as discharge-priority,
# with every change to the ranked discharge order also POSTed to
# a webhook (here a placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/discharge-priority-hooks.json --seed 42

# Discharge-priority history: the same ward shape, with an alarm
# storm on bed 0 at 10 s — bed 0 drops out of the order at 11 s
# and returns at 20 s, bed 1 is promoted and demoted in between,
# and every rank change is recorded per bed
python3 -m ward.cli scenarios/discharge-priority-history.json --seed 42

# Auto discharge orders: beds flagged ready get a discharge order
# raised for them at once, and discharge an hour later by default
python3 -m ward.cli scenarios/discharge-auto-order.json --seed 42

# Auto discharge orders with a 2 s lead-time override: the same
# beds discharge 2 s after flagging ready, not 5 s after
python3 -m ward.cli scenarios/discharge-auto-order-lead-time.json --seed 42

# Auto discharge orders in NEWS2 priority order: three beds flag
# ready on the same tick, but the safest (NEWS2 0) is ordered
# first and discharges on time while the others wait for the one
# cleaning slot
python3 -m ward.cli scenarios/discharge-auto-order-priority.json --seed 42

# Queued cleaning in NEWS2 priority order: two discharges queue
# behind one cleaning slot, but the safest (NEWS2 0, due 12 s)
# starts cleaning at 15 s ahead of the sicker one (NEWS2 2,
# due 10 s), which waits until 25 s
python3 -m ward.cli scenarios/discharge-cleaning-priority.json --seed 42

# Early warning: a hypoxic patient sits at medium NEWS2 risk, a
# febrile patient deteriorates on its own, and an alarm storm at
# 10 s pushes the febrile patient to high risk
python3 -m ward.cli scenarios/news2.json --seed 42

# Oxygen therapy: a stable patient on oxygen scores on NEWS2
# Scale 2, a hypoxic patient on oxygen sits inside the 88-92
# target band, and the same hypoxic patient off oxygen is medium
python3 -m ward.cli scenarios/oxygen.json --seed 42

# Consciousness: a stable patient who responds only to voice is
# medium risk on the consciousness red score alone, a confused
# hypoxic patient is high, and an unresponsive febrile patient
# is high — all three stay escalated, consciousness never changes
python3 -m ward.cli scenarios/news2-acvpu.json --seed 42

# NEWS2 trend alerts: a febrile bed jumps 5 to 11 under an alarm
# storm, a hypoxic bed drifts up twice, and the stable bed stays
# quiet — 3 trend alerts raised, 1 still open at the end
python3 -m ward.cli scenarios/news2-trend.json --seed 42

# Slow sensor drift: bed 0's SpO2 sensor reads 0.15 lower every
# second and its heart-rate sensor 0.5 higher, for 60 s from 5 s —
# its NEWS2 creeps from 0 to 5 (medium), a low_spo2 alarm raises
# at 47 s, and it stops being discharge-ready on the same tick,
# while bed 1 stays at NEWS2 0
python3 -m ward.cli scenarios/sensor-drift.json --seed 42

# Sensor-drift hooks: the same ward, with the drift starting
# and the drift window closing also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint; a dead
# endpoint is logged, never fatal)
python3 -m ward.cli scenarios/sensor-drift-hooks.json --seed 42

# Staff shortage: one nurse calls in sick at 10 s for 30 s, during
# an alarm storm on beds 0-2 — the ratio goes 1:4 to 1:6, the load
# factor 1.0 to 1.5, and all 15 storm alarms are acked in 45.0 s
# instead of 30.0 s
python3 -m ward.cli scenarios/staff-shortage.json --seed 42

# Staff-shortage hooks: the same ward, with the nurse calling in
# sick at 10 s and the roster coming whole again at 40 s also
# POSTed to a webhook (here a placeholder URL — point it at your
# own endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/staff-shortage-hooks.json --seed 42

# Partition hooks: the ward is cut off from the server at 10 s
# and back at 40 s, also POSTed to a webhook (here a placeholder
# URL — point it at your own endpoint; a dead endpoint is logged,
# never fatal) — the hook is the one channel that still works
# while the ward is cut off, because every HTTP endpoint returns
# 503 for the whole window
python3 -m ward.cli scenarios/partition-hooks.json --seed 42

# Bed blocker: bed 1 waits for a porter from 5 s to 25 s, so its
# discharge at 10 s is held until 25 s (15 s late), and bed 3
# finishes cleaning at 15 s but is blocked for an isolation clean
# until 30 s, so the waiting triage patient takes bed 2 when it
# frees at 20 s instead, after waiting 20 s
python3 -m ward.cli scenarios/bed-blocker.json --seed 42

# Bed-blocker hooks: the same ward, with each block starting
# and each block ending also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint; a dead
# endpoint is logged, never fatal)
python3 -m ward.cli scenarios/bed-blocker-hooks.json --seed 42

# Oxygen outage: the ward's oxygen supply fails from 5 s to 35 s —
# bed 0 (stable, on oxygen) desaturates to 82.95 and raises a
# low_spo2 alarm at 19 s, bed 2 (hypoxic, on oxygen) sits on the
# 82.0 floor with NEWS2 6, and bed 1 (not on oxygen) is untouched
python3 -m ward.cli scenarios/oxygen-outage.json --seed 42

# Oxygen-outage hooks: the same ward, with the outage start, the
# SpO2 floor hits, and the outage end also POSTed to a webhook
# (here a placeholder URL — point it at your own endpoint; a dead
# endpoint is logged, never fatal)
python3 -m ward.cli scenarios/oxygen-outage-hooks.json --seed 42

# Power outage: the mains fails from 5 s to 35 s — every monitor
# runs on battery for 10 s, then goes dark until power returns
# and it has rebooted for 5 s, so no bed emits a reading from
# 15 s to 39 s and the ward is blind for 25 ticks a bed
python3 -m ward.cli scenarios/power-outage.json --seed 42

# NEWS2 trend alert hooks: the same ward, with each trend alert
# also POSTed to a webhook (here a placeholder URL — point it at
# your own endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/news2-trend-hooks.json --seed 42

# NEWS2 trend alert hooks with retries: the same ward, but a
# failed webhook POST is retried twice with backoff (0.5 s, then
# 1 s) before it counts as failed — against the dead placeholder
# URL each of the 3 alerts takes 3 attempts, 6 retries in total
python3 -m ward.cli scenarios/news2-trend-hooks-retry.json --seed 42

# NEWS2 escalation hooks: the same ward, with each deterioration
# episode also POSTed to a webhook when it opens
python3 -m ward.cli scenarios/news2-escalation-hooks.json --seed 42

# NEWS2 response timing: the hypoxic bed's escalation gets its
# response 30 s after it raises, the febrile bed's brief medium
# episode clears before anyone responds, and its high episode
# gets its response on the very tick it clears — 2 responded,
# 1 unresponded, mean 30.0 s
python3 -m ward.cli scenarios/news2-response.json --seed 42

# NEWS2-driven staffing escalation: two febrile beds go high
# under an alarm storm on a thin night (one nurse for eight
# beds), the ward calls in one extra nurse at 5 s, and the load
# factor falls from 2.0 to 1.0 — 9 of 14 alarms acknowledged by
# 40 s at a mean of 30.0 s, against 0 without the escalation
python3 -m ward.cli scenarios/news2-staffing-escalation.json --seed 42

# Network outage: the link to the central station is down
# from 5 s to 35 s — every bed buffers 30 readings in a
# 10-reading backlog (20 dropped a bed) and syncs 10 a bed at
# 35 s, while the hypoxic bed's alarm storm raises 5 alarms
# that never reach the dashboard until the sync
python3 -m ward.cli scenarios/network-outage.json --seed 42

# Network-outage hooks: the same ward, with the link failing
# at 5 s and returning at 35 s also POSTed to a webhook (here
# a placeholder URL — point it at your own endpoint; a dead
# endpoint is logged, never fatal)
python3 -m ward.cli scenarios/network-outage-hooks.json --seed 42

# Medication stockout: metoprolol runs out from 5 s to 60 s —
# the two doses due inside the window are skipped, a missed_dose
# alarm raises at 10 s, and the patient's heart rate climbs
# 0.5 bpm a tick to +25.0 by 59 s, then recovers 1.0 bpm a tick
# once the stock returns and is back to zero at 84 s
python3 -m ward.cli scenarios/medication-stockout.json --seed 42

# Medication-stockout hooks: the same ward, with the stockout
# starting at 5 s and the stock returning at 60 s also POSTed
# to a webhook (here a placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/medication-stockout-hooks.json --seed 42

# Infusion pump failure: bed 0's insulin pump stops from 5 s to
# 60 s — a pump_failure alarm raises at 5 s and the patient's
# heart rate climbs 0.5 bpm a tick to +27.5 by 59 s, then recovers
# 1.0 bpm a tick once the pump restarts and is back to zero at
# 87 s, while bed 1, with no infusion running, is untouched
python3 -m ward.cli scenarios/pump-failure.json --seed 42

# Pump-failure hooks: the same ward, with the pump failing at
# 5 s and restarting at 60 s also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint; a dead
# endpoint is logged, never fatal)
python3 -m ward.cli scenarios/pump-failure-hooks.json --seed 42

# Lab-result delay: the lab is slow from 5 s, so bed 0's bloods
# due at 30 land 120 s late at 150 — overdue from 30 to 150,
# holding its discharge until 155 — while bed 1's bloods land on
# time at 30 and it flags ready then
python3 -m ward.cli scenarios/lab-delay.json --seed 42

# Lab-delay hooks: the same ward, with the lab running slow at
# 5 s and back to normal at 65 s also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint; a dead
# endpoint is logged, never fatal)
python3 -m ward.cli scenarios/lab-delay-hooks.json --seed 42

# Lab-overdue hooks: the same ward, with bed 0's bloods going
# overdue at 30 s and landing 120 s late at 150 s also POSTed to
# a webhook (here a placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/lab-overdue-hooks.json --seed 42

# Ventilator failure: bed 0's ventilator stops from 5 s to 60 s —
# a ventilator_failure alarm raises at 5 s and clears at 60 s,
# the patient's SpO2 falls 0.25 points a tick to -13.75 by 59 s —
# reading 82.42 with the NEWS2 SpO2 component at 3 — and the
# respiratory rate climbs 0.3 a tick to +16.5 — reading 29.84
# with the NEWS2 respiratory-rate component at 3 — then both
# recover 0.5 a tick once the ventilator restarts and are back
# to zero at 92 s, while bed 1, with no ventilator, is untouched
python3 -m ward.cli scenarios/ventilator-failure.json --seed 42

# Ventilator-failure hooks: the same ward, with the ventilator
# failing at 5 s and restarting at 60 s also POSTed to a webhook
# (here a placeholder URL — point it at your own endpoint; a dead
# endpoint is logged, never fatal)
python3 -m ward.cli scenarios/ventilator-failure-hooks.json --seed 42

# Dialysis failure: bed 0's dialysis machine stops from 5 s to
# 60 s — a dialysis_failure alarm raises at 5 s and clears at
# 60 s, the patient's heart rate climbs 0.5 bpm a tick to +27.5
# by 59 s — reading 102.86 with the NEWS2 heart-rate component
# at 1 — and the systolic pressure climbs 0.4 a tick to +22.0 —
# reading 132.3 — then both recover 0.5 a tick once the machine
# restarts, the systolic drift gone at 104 s and the heart rate
# back to zero at 115 s, while bed 1, not on dialysis, is untouched
python3 -m ward.cli scenarios/dialysis-failure.json --seed 42

# Dialysis-failure hooks: the same ward, with the dialysis
# machine failing at 5 s and restarting at 60 s also POSTed to a
# webhook (here a placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/dialysis-failure-hooks.json --seed 42

# Cardiac arrest: bed 0's heart stops beating effectively
# from 5 s to 60 s — a cardiac_arrest alarm raises at 5 s and
# clears at 60 s, the patient's heart rate falls 1.0 bpm a tick
# to -55.0 by 59 s — reading 30.0, the plausible floor, with the
# NEWS2 heart-rate component at 3 — the SpO2 falls 0.25 points
# a tick to -13.75 — reading 82.42 with the NEWS2 SpO2
# component at 3 — and the respiratory rate falls 0.3 a tick to
# -16.5 — reading 6.0 with the NEWS2 respiratory-rate component
# at 3, score 9 (high) — then all three recover 0.5 a tick once
# the arrest ends, the SpO2 drift gone at 87 s, the
# respiratory-rate drift at 92 s, and the heart rate back to zero
# at 169 s, while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/cardiac-arrest.json --seed 42

# Cardiac-arrest hooks: the same ward, with the arrest
# starting at 5 s and spontaneous circulation returning
# at 60 s also POSTed to a webhook (here a placeholder URL —
# point it at your own endpoint; a dead endpoint is logged, never
# fatal)
python3 -m ward.cli scenarios/cardiac-arrest-hooks.json --seed 42

# Sepsis deterioration: bed 0's infection takes hold from
# 5 s to 60 s — a sepsis alarm raises at 5 s and clears at
# 60 s, the patient's temperature climbs 0.03 degrees a tick
# to +1.65 by 59 s — reading 38.52, with the NEWS2
# temperature component at 1 — the heart rate climbs 0.8 bpm
# a tick to +44.0 — reading 119.36 with the NEWS2 heart-rate
# component at 2 — the respiratory rate climbs 0.25 a tick to
# +13.75 — reading 27.09 with the NEWS2 respiratory-rate
# component at 3 — and the systolic pressure falls 0.4 mmHg a
# tick to -22.0 — reading 88.3 with the NEWS2 systolic
# component at 3, score 9 (high) — then all four recover 0.5 a
# tick once the deterioration ends, the temperature drift gone
# at 63 s, the respiratory-rate drift at 88 s, the systolic
# drift at 104 s, and the heart rate back to zero at 148 s,
# while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/sepsis.json --seed 42

# Anaphylaxis: bed 0's allergic reaction takes hold from
# 5 s to 60 s — an anaphylaxis alarm raises at 5 s and clears
# at 60 s, the patient's SpO2 falls 0.25 points a tick to
# -13.75 by 59 s — reading 82.42, with the NEWS2 SpO2
# component at 3 — the respiratory rate climbs 0.3 a tick to
# +16.5 — reading 29.84 with the NEWS2 respiratory-rate
# component at 3 — the heart rate climbs 0.8 bpm a tick to
# +44.0 — reading 119.36 with the NEWS2 heart-rate component
# at 2 — and the systolic pressure falls 0.4 mmHg a tick to
# -22.0 — reading 88.3 with the NEWS2 systolic component at
# 3, score 11 (high) — then all four recover 0.5 a tick once
# the reaction ends, the SpO2 drift gone at 87 s, the
# respiratory-rate drift at 92 s, the systolic drift at 103 s,
# and the heart rate back to zero at 147 s, while bed 1, not
# targeted, is untouched
python3 -m ward.cli scenarios/anaphylaxis.json --seed 42

# Hemorrhage: bed 0's patient starts bleeding from
# 5 s to 60 s — a hemorrhage alarm raises at 5 s and clears
# at 60 s, the patient's systolic pressure falls 0.4 mmHg a
# tick to -22.0 by 59 s — reading 88.3, with the NEWS2
# systolic component at 3 — the diastolic pressure falls
# 0.3 mmHg a tick to -16.5 — reading 58.02 — the heart rate
# climbs 0.8 bpm a tick to +44.0 — reading 119.36 with the
# NEWS2 heart-rate component at 2 — and the respiratory rate
# climbs 0.2 a tick to +11.0 — reading 24.34 with the NEWS2
# respiratory-rate component at 3, score 8 (high) — then all
# four recover 0.5 a tick once the bleeding is controlled,
# the respiratory-rate drift gone at 81 s, the diastolic
# drift at 92 s, the systolic drift at 103 s, and the heart
# rate back to zero at 147 s, while bed 1, not targeted, is
# untouched
python3 -m ward.cli scenarios/hemorrhage.json --seed 42

# Cold exposure: bed 0's patient is left exposed to the cold
# from 5 s to 60 s — a cold_exposure alarm raises at 5 s and
# clears at 60 s, the patient's temperature falls 0.03 C a
# tick to -1.65 by 59 s — reading 35.22, with the NEWS2
# temperature component at 1 and the hypothermia alarm
# raised at 51 s — the heart rate falls 0.5 bpm a tick to
# -27.5 — reading 47.86 with the NEWS2 heart-rate component
# at 1 — the respiratory rate falls 0.1 a tick to -5.5 —
# reading 7.84 with the NEWS2 respiratory-rate component at
# 3 — and the systolic pressure falls 0.3 mmHg a tick to
# -16.5 — reading 93.8 with the NEWS2 systolic component at
# 2, score 7 (high) — then all four recover 0.25 a tick
# once the patient is rewarmed, the temperature drift gone
# at 66 s, the respiratory-rate drift at 81 s, the systolic
# drift at 125 s, and the heart rate back to zero at 169 s,
# while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/cold-exposure.json --seed 42

# Cold-exposure hooks: the same ward, with the exposure
# starting at 5 s and the patient being rewarmed at 60 s also
# POSTed to a webhook (here a placeholder URL — point it at
# your own endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/cold-exposure-hooks.json --seed 42

# Heat exposure: bed 0's patient is left exposed to the heat
# from 5 s to 60 s — a heat_exposure alarm raises at 5 s and
# clears at 60 s, the patient's temperature climbs 0.03 C a
# tick to 1.65 by 59 s — reading 38.52, with the NEWS2
# temperature component at 1 and the fever alarm raised at
# 59 s — the heart rate climbs 0.5 bpm a tick to 27.5 —
# reading 102.86 with the NEWS2 heart-rate component at 1 —
# the respiratory rate climbs 0.1 a tick to 5.5 — reading
# 18.84 — and the systolic pressure falls 0.3 mmHg a tick
# to -16.5 — reading 93.8 with the NEWS2 systolic component
# at 2, score 4 — then all four recover 0.25 a tick once
# the patient is cooled, the temperature drift gone at
# 66 s, the respiratory-rate drift at 81 s, the systolic
# drift at 125 s, and the heart rate back to zero at 169 s,
# while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/heat-exposure.json --seed 42

# Heat-exposure hooks: the same ward, with the exposure
# starting at 5 s and the patient being cooled at 60 s also
# POSTed to a webhook (here a placeholder URL — point it at
# your own endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/heat-exposure-hooks.json --seed 42

# Smoke inhalation: bed 0's patient breathes smoke from
# 5 s to 60 s — a smoke_inhalation alarm raises at 5 s and
# clears at 60 s, the patient's saturation falls 0.15 a
# tick to -8.25 by 59 s — reading 87.92, with the NEWS2
# saturation component at 3 and the low_spo2 alarm raised
# at 47 s, clearing at 64 s — the respiratory rate climbs
# 0.2 a tick to 11.0 — reading 24.34 with the NEWS2
# respiratory-rate component at 3 — and the heart rate
# climbs 0.5 bpm a tick to 27.5 — reading 102.86 with the
# NEWS2 heart-rate component at 1, score 7 (high) — then
# all three recover 0.25 a tick once the patient reaches
# clean air, the saturation drift gone at 92 s, the
# respiratory-rate drift at 103 s, and the heart rate
# back to zero at 169 s, while bed 1, not targeted, is
# untouched
python3 -m ward.cli scenarios/smoke-inhalation.json --seed 42

# Smoke-inhalation hooks: the same ward, with the smoke
# starting at 5 s and the patient reaching clean air at
# 60 s also POSTed to a webhook (here a placeholder URL —
# point it at your own endpoint; a dead endpoint is
# logged, never fatal)
python3 -m ward.cli scenarios/smoke-inhalation-hooks.json --seed 42

# Opioid overdose: bed 0's patient overdoses from 5 s to
# 60 s — an opioid_overdose alarm raises at 5 s and clears
# at 60 s, the respiratory rate and saturation fall 0.15 a
# tick to -8.25 by 59 s — reading 6.0 (the plausible floor)
# and 87.92, NEWS2 components 3 and 3, low_spo2 raised at
# 47 s, clearing at 64 s — the heart rate falls 0.5 bpm a
# tick to -27.5 — reading 47.86, bradycardia around the
# peak — and the systolic falls 0.4 a tick to -22.0 —
# reading 88.3, hypotension around the peak, score 10
# (high, red) — then all four recover 0.25 a tick once the
# overdose is reversed, the respiratory-rate and
# saturation drifts gone at 92 s, the systolic at 147 s,
# and the heart rate back to zero at 169 s, while bed 1,
# not targeted, is untouched
python3 -m ward.cli scenarios/opioid-overdose.json --seed 42

# Opioid-overdose hooks: the same ward, with the overdose
# starting at 5 s and being reversed at 60 s also POSTed
# to a webhook (here a placeholder URL — point it at your
# own endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/opioid-overdose-hooks.json --seed 42

# Pulmonary embolism: bed 0's patient embolises from 5 s
# to 60 s — a pulmonary_embolism alarm raises at 5 s and
# clears at 60 s, the heart rate climbs 0.5 bpm a tick to
# 27.5 by 59 s — reading 102.86 — the respiratory rate
# climbs 0.2 a tick to 11.0 — reading 24.34, tachypnea
# around the peak — the saturation falls 0.15 a tick to
# -8.25 — reading 87.92, NEWS2 saturation component 3,
# low_spo2 raised at 47 s, clearing at 64 s — and the
# systolic falls 0.4 a tick to -22.0 — reading 88.3,
# hypotension around the peak, score 10 (high, red) —
# then all four recover 0.25 a tick once the embolism is
# treated, the saturation drift gone at 92 s, the
# respiratory-rate drift at 103 s, the systolic at 147 s,
# and the heart rate back to zero at 169 s, while bed 1,
# not targeted, is untouched
python3 -m ward.cli scenarios/pulmonary-embolism.json --seed 42

# Pulmonary-embolism hooks: the same ward, with the
# embolism starting at 5 s and being treated at 60 s
# also POSTed to a webhook (here a placeholder URL —
# point it at your own endpoint; a dead endpoint is
# logged, never fatal)
python3 -m ward.cli scenarios/pulmonary-embolism-hooks.json --seed 42

# Stroke: bed 0's patient has a stroke from 5 s to
# 60 s — a stroke alarm raises at 5 s and clears at
# 60 s, the systolic pressure climbs 1.0 mmHg a tick
# to 55.0 by 59 s — reading 165.3, hypertension from
# 46 s, though the NEWS2 systolic component stays 0 —
# the diastolic climbs 0.5 a tick to 27.5 — reading
# 102.02 — the heart rate falls 0.5 bpm a tick to
# -27.5 — reading 47.86, bradycardia around the peak —
# the respiratory rate falls 0.15 a tick to -8.25 —
# reading 6.0, the plausible floor, NEWS2 component
# 3 — and the saturation falls 0.12 a tick to -6.6 —
# reading 89.57, NEWS2 component 3, low_spo2 at 58 s,
# score 7 (high, red) — then all five recover 0.5 a
# tick once the stroke is treated, the saturation
# drift gone at 73 s, the respiratory-rate drift at
# 76 s, the diastolic and heart-rate drifts at 114 s,
# and the systolic back to zero at 169 s, while bed 1,
# not targeted, is untouched
python3 -m ward.cli scenarios/stroke.json --seed 42

# Stroke hooks: the same ward, with the stroke
# starting at 5 s and being treated at 60 s also
# POSTed to a webhook (here a placeholder URL —
# point it at your own endpoint; a dead endpoint is
# logged, never fatal)
python3 -m ward.cli scenarios/stroke-hooks.json --seed 42

# Hypoglycemia: bed 0's patient's blood glucose
# crashes from 5 s to 60 s — a hypoglycemia alarm
# raises at 5 s and clears at 60 s, the heart rate
# climbs 0.6 bpm a tick to 33.0 by 59 s — reading
# 108.36 — the respiratory rate climbs 0.2 a tick to
# 11.0 — reading 24.34, tachypnea from 46 s, NEWS2
# component 3 — the systolic climbs 0.4 a tick to
# 22.0 — reading 132.3 — the temperature falls 0.02
# a tick to -1.1 — reading 35.77, NEWS2 component 1 —
# and the saturation falls 0.05 a tick to -2.75 —
# reading 93.42, score 6 (medium, red) — then all
# five recover 0.5 a tick once glucose is given, the
# temperature drift gone at 62 s, the saturation
# drift at 65 s, the respiratory-rate drift at 81 s,
# the systolic at 103 s, and the heart rate back to
# zero at 125 s, while bed 1, not targeted, is
# untouched
python3 -m ward.cli scenarios/hypoglycemia.json --seed 42

# Hypoglycemia hooks: the same ward, with the glucose
# crash starting at 5 s and glucose being given at
# 60 s also POSTed to a webhook (here a placeholder
# URL — point it at your own endpoint; a dead
# endpoint is logged, never fatal)
python3 -m ward.cli scenarios/hypoglycemia-hooks.json --seed 42

# Hyperkalemia: bed 0's patient's serum potassium
# climbs from 5 s to 60 s — a hyperkalemia alarm
# raises at 5 s and clears at 60 s, the heart rate
# falls 0.6 bpm a tick to -33.0 by 59 s — reading
# 42.36, bradycardia from 52 s — the respiratory rate
# falls 0.1 a tick to -5.5 — reading 7.84, NEWS2
# component 3 — the systolic falls 0.4 a tick to
# -22.0 — reading 88.3, hypotension at 58 s — the
# temperature falls 0.01 a tick to -0.55 — reading
# 36.32 — and the saturation falls 0.05 a tick to
# -2.75 — reading 93.42, score 8 (high, red) — then
# all five recover 0.5 a tick once potassium is
# treated, the temperature drift gone at 61 s, the
# saturation drift at 65 s, the respiratory-rate
# drift at 70 s, the systolic at 103 s, and the heart
# rate back to zero at 125 s, while bed 1, not
# targeted, is untouched
python3 -m ward.cli scenarios/hyperkalemia.json --seed 42

# Status epilepticus: bed 0's patient's seizure will
# not stop from 5 s to 60 s — a status_epilepticus
# alarm raises at 5 s and clears at 60 s, the heart
# rate climbs 0.8 bpm a tick to 44.0 by 59 s — reading
# 119.36 — the respiratory rate climbs 0.2 a tick to
# 11.0 — reading 24.34, tachypnea from 46 s, NEWS2
# component 3 — the systolic climbs 0.6 a tick to
# 33.0 — reading 143.3 — the temperature climbs 0.02
# a tick to 1.1 — reading 37.97 — and the saturation
# falls 0.08 a tick to -4.4 — reading 91.77, score 7
# (high, red) — then all five recover 0.5 a tick once
# the seizure is stopped, the temperature drift gone
# at 62 s, the saturation drift at 68 s, the
# respiratory-rate drift at 81 s, the systolic at
# 125 s, and the heart rate back to zero at 147 s,
# while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/status-epilepticus.json --seed 42

# Diabetic ketoacidosis: bed 0's patient is in
# ketoacidosis from 5 s to 60 s — a
# diabetic_ketoacidosis alarm raises at 5 s and clears
# at 60 s, the respiratory rate climbs 0.25 a tick to
# 13.75 by 59 s — reading 27.09, tachypnea from 38 s,
# NEWS2 component 3 — the heart rate climbs 0.7 bpm a
# tick to 38.5 — reading 113.86 — the systolic falls
# 0.55 a tick to -30.25 — reading 80.05, hypotension
# from 51 s — the saturation falls 0.04 a tick to
# -2.2 — reading 93.97 — and the temperature falls
# 0.01 a tick to -0.55 — reading 36.32, score 9
# (high, red) — then all five recover 0.5 a tick once
# fluids and insulin close the anion gap, the
# temperature drift gone at 61 s, the saturation
# drift at 64 s, the respiratory-rate drift at 87 s,
# the systolic at 120 s, and the heart rate back to
# zero at 136 s, while bed 1, not targeted, is
# untouched
python3 -m ward.cli scenarios/diabetic-ketoacidosis.json --seed 42

# Thyroid storm: bed 0's patient is in thyroid storm
# from 5 s to 60 s — a thyroid_storm alarm raises at
# 5 s and clears at 60 s, the heart rate climbs
# 0.9 bpm a tick to 49.5 by 59 s — reading 124.86,
# tachycardia from 47 s — the temperature climbs
# 0.03 a tick to 1.65 — reading 38.52, fever at 59 s
# — the systolic climbs 0.45 a tick to 24.75 —
# reading 135.05 — the respiratory rate climbs 0.18
# a tick to 9.9 — reading 23.24 — and the saturation
# falls 0.03 a tick to -1.65 — reading 94.52, score
# 6 (medium) — then all five recover 0.5 a tick once
# beta blockade and antithyroid treatment bring the
# storm under control, the temperature and saturation
# drift gone at 63 s, the respiratory-rate drift at
# 79 s, the systolic at 109 s, and the heart rate
# back to zero at 158 s, while bed 1, not targeted,
# is untouched
python3 -m ward.cli scenarios/thyroid-storm.json --seed 42

# Malignant hyperthermia: bed 0's patient is in
# malignant hyperthermia from 5 s to 60 s — a
# malignant_hyperthermia alarm raises at 5 s and
# clears at 60 s, the temperature climbs 0.05 a tick
# to 2.75 by 59 s — reading 39.62, fever from 38 s —
# the heart rate climbs 0.9 bpm a tick to 49.5 —
# reading 124.86, tachycardia from 47 s — the
# respiratory rate climbs 0.22 a tick to 12.1 —
# reading 25.44, tachypnea from 45 s — the systolic
# climbs 0.35 a tick to 19.25 — reading 129.55 — and
# the saturation falls 0.05 a tick to -2.75 —
# reading 93.42, score 8 (high) — then all five
# recover 0.5 a tick once dantrolene and cooling
# treat the crisis, the temperature and saturation
# drift gone at 65 s, the respiratory-rate drift at
# 84 s, the systolic at 98 s, and the heart rate
# back to zero at 158 s, while bed 1, not targeted,
# is untouched
python3 -m ward.cli scenarios/malignant-hyperthermia.json --seed 42

# Tension pneumothorax: bed 0's patient has a
# tension pneumothorax from 5 s to 60 s — a
# tension_pneumothorax alarm raises at 5 s and
# clears at 60 s, the respiratory rate climbs 0.32
# a tick to 17.6 by 59 s — reading 30.94, tachypnea
# from 26 s — the saturation falls 0.22 a tick to
# -12.1 — reading 84.07, low_spo2 from 38 s — the
# systolic falls 0.45 a tick to -24.75 — reading
# 85.55, hypotension from 57 s — the heart rate
# climbs 0.75 bpm a tick to 41.25 — reading 116.61
# — and the temperature falls 0.01 a tick to -0.55
# — reading 36.32, score 11 (high) — then all five
# recover 0.5 a tick once needle decompression and
# chest drainage relieve the tension, the
# temperature drift gone at 61 s, the saturation
# drift at 84 s, the respiratory-rate drift at
# 95 s, the systolic at 109 s, and the heart rate
# back to zero at 142 s, while bed 1, not targeted,
# is untouched
python3 -m ward.cli scenarios/tension-pneumothorax.json --seed 42

# Hyperkalemia hooks: the same ward, with the
# potassium climb starting at 5 s and potassium
# being treated at 60 s also POSTed to a webhook
# (here a placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/hyperkalemia-hooks.json --seed 42

# Status-epilepticus hooks: the same ward, with the
# seizure that will not stop starting at 5 s and the
# seizure being stopped at 60 s also POSTed to a
# webhook (here a placeholder URL — point it at your
# own endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/status-epilepticus-hooks.json --seed 42

# Diabetic-ketoacidosis hooks: the same ward, with
# ketoacidosis starting at 5 s and the anion gap
# closing at 60 s also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint; a
# dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/diabetic-ketoacidosis-hooks.json --seed 42

# Thyroid-storm hooks: the same ward, with the
# thyroid storm starting at 5 s and being brought
# under control at 60 s also POSTed to a webhook
# (here a placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/thyroid-storm-hooks.json --seed 42

# Malignant-hyperthermia hooks: the same ward, with
# the malignant hyperthermia starting at 5 s and
# dantrolene and cooling treating the crisis at 60 s
# also POSTed to a webhook (here a placeholder URL —
# point it at your own endpoint; a dead endpoint is
# logged, never fatal)
python3 -m ward.cli scenarios/malignant-hyperthermia-hooks.json --seed 42

# Tension-pneumothorax hooks: the same ward, with
# the tension pneumothorax starting at 5 s and needle
# decompression and chest drainage relieving the
# tension at 60 s also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint;
# a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/tension-pneumothorax-hooks.json --seed 42

# Adrenal crisis: bed 0's patient is in adrenal
# crisis from 5 s to 60 s — an adrenal_crisis alarm
# raises at 5 s and clears at 60 s, the systolic
# falls 0.6 a tick to -33.0 by 59 s — reading 77.3,
# hypotension from 41 s — the heart rate climbs
# 0.65 bpm a tick to 35.75 — reading 111.11 — the
# respiratory rate climbs 0.2 a tick to 11.0 —
# reading 24.34, tachypnea from 46 s — the
# temperature climbs 0.02 a tick to 1.1 — reading
# 37.97 — and the saturation slips 0.04 a tick to
# -2.2 — reading 93.97, score 9 (high) — then all
# five recover 0.5 a tick once stress-dose
# hydrocortisone and fluids treat the crisis, the
# temperature drift gone at 62 s, the saturation
# drift at 64 s, the respiratory-rate drift at
# 81 s, the systolic at 125 s, and the heart rate
# back to zero at 131 s, while bed 1, not targeted,
# is untouched
python3 -m ward.cli scenarios/adrenal-crisis.json --seed 42

# Adrenal-crisis hooks: the same ward, with
# the adrenal crisis starting at 5 s and stress-dose
# hydrocortisone and fluids treating the crisis
# at 60 s also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint;
# a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/adrenal-crisis-hooks.json --seed 42

# Cardiogenic shock: bed 0's patient is in
# cardiogenic shock from 5 s to 60 s — a
# cardiogenic_shock alarm raises at 5 s and clears
# at 60 s, the systolic falls 0.5 a tick to -27.5
# by 59 s — reading 82.8, hypotension from 56 s —
# the heart rate climbs 0.6 bpm a tick to 33.0 —
# reading 108.36 — the respiratory rate climbs
# 0.22 a tick to 12.1 — reading 25.44, tachypnea
# from 45 s — the saturation falls 0.08 a tick to
# -4.4 — reading 91.77 — and the temperature falls
# 0.015 a tick to -0.825 — reading 36.04, score 9
# (high) — then all five recover 0.5 a tick once
# inotrope support and reperfusion stabilise the
# pump, the temperature drift gone at 61 s, the
# saturation drift at 68 s, the respiratory-rate
# drift at 84 s, the systolic at 114 s, and the
# heart rate back to zero at 125 s, while bed 1,
# not targeted, is untouched
python3 -m ward.cli scenarios/cardiogenic-shock.json --seed 42

# Cardiogenic-shock hooks: the same ward, with
# the cardiogenic shock starting at 5 s and inotrope
# support and reperfusion stabilising the pump
# at 60 s also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint;
# a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/cardiogenic-shock-hooks.json --seed 42

# Pericardial tamponade: bed 0's patient is in
# pericardial tamponade from 5 s to 60 s — a
# pericardial_tamponade alarm raises at 5 s and
# clears at 60 s, the systolic falls 0.65 a tick
# to -35.75 by 59 s — reading 74.55, hypotension
# first from 40 s — the heart rate climbs 0.7 bpm
# a tick to 38.5 — reading 113.86 — the
# respiratory rate climbs 0.25 a tick to 13.75 —
# reading 27.09, tachypnea first from 38 s — the
# saturation falls 0.09 a tick to -4.95 — reading
# 91.22 — and the temperature falls 0.01 a tick
# to -0.55 — reading 36.32, score 10 (high) —
# then all five recover 0.55 a tick once
# pericardiocentesis drains the sac, the
# temperature drift gone at 60 s, the saturation
# drift at 68 s, the respiratory-rate drift at
# 84 s, the systolic at 124 s, and the heart rate
# back to zero at 129 s, while bed 1, not
# targeted, is untouched
python3 -m ward.cli scenarios/pericardial-tamponade.json --seed 42

# Pericardial-tamponade hooks: the same ward, with
# the pericardial tamponade starting at 5 s and
# pericardiocentesis draining the sac at 60 s
# also POSTed to a webhook (here a placeholder
# URL — point it at your own endpoint; a dead
# endpoint is logged, never fatal)
python3 -m ward.cli scenarios/pericardial-tamponade-hooks.json --seed 42

# Asthma exacerbation: bed 0's patient is in a
# severe asthma exacerbation from 5 s to 60 s — an
# asthma_exacerbation alarm raises at 5 s and
# clears at 60 s, the respiratory rate climbs 0.35
# a tick (fastest of any kind) to 19.25 by 59 s —
# reading 32.59, tachypnea first from 25 s — the
# saturation falls 0.18 a tick to -9.9 — reading
# 86.27, low_spo2 from 44 s to 64 s — the heart
# rate climbs 0.65 bpm a tick to 35.75 — reading
# 111.11 — the systolic climbs 0.3 a tick to 16.5
# — reading 126.8 — and the temperature edges up
# 0.01 a tick to 0.55 — reading 37.42, score 8
# (high) — then all five recover 0.5 a tick once
# bronchodilators and steroids open the airways,
# the temperature drift gone at 61 s, the
# saturation drift at 79 s, the systolic at 92 s,
# the respiratory-rate drift at 98 s, and the
# heart rate back to zero at 131 s, while bed 1,
# not targeted, is untouched
python3 -m ward.cli scenarios/asthma-exacerbation.json --seed 42

# Asthma-exacerbation hooks: the same ward, with
# the severe asthma exacerbation starting at 5 s
# and bronchodilators and steroids opening the
# airways at 60 s also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint;
# a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/asthma-exacerbation-hooks.json --seed 42

# Serotonin syndrome: bed 0's patient is in a
# severe serotonin syndrome from 5 s to 60 s — an
# serotonin_syndrome alarm raises at 5 s and
# clears at 60 s, the respiratory rate climbs 0.35
# a tick to 19.25 by 59 s —
# reading 32.59, tachypnea first from 25 s — the
# saturation falls 0.18 a tick to -9.9 — reading
# 86.27, low_spo2 from 44 s to 64 s — the heart
# rate climbs 0.65 bpm a tick to 35.75 — reading
# 111.11 — the systolic climbs 0.3 a tick to 16.5
# — reading 126.8 — and the temperature climbs
# 0.01 a tick to 0.55 — reading 37.42, score 8
# (high) — then all five recover 0.5 a tick once
# benzodiazepines and cooling settle it,
# the temperature drift gone at 61 s, the
# saturation drift at 79 s, the systolic at 92 s,
# the respiratory-rate drift at 98 s, and the
# heart rate back to zero at 131 s, while bed 1,
# not targeted, is untouched
python3 -m ward.cli scenarios/serotonin-syndrome.json --seed 42

# Serotonin-syndrome hooks: the same ward, with
# the severe serotonin syndrome starting at 5 s
# and benzodiazepines and cooling settling the
# syndrome at 60 s also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint;
# a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/serotonin-syndrome-hooks.json --seed 42

# Myocardial infarction: bed 0's patient is having a
# severe myocardial infarction from 5 s to 60 s — a
# myocardial_infarction alarm raises at 5 s and
# clears at 60 s, the respiratory rate climbs 0.35
# a tick to 19.25 by 59 s —
# reading 32.59, tachypnea first from 25 s — the
# saturation falls 0.18 a tick to -9.9 — reading
# 86.27, low_spo2 from 44 s to 64 s — the heart
# rate climbs 0.65 bpm a tick to 35.75 — reading
# 111.11 — the systolic falls 0.3 a tick to -16.5
# — reading 93.8 — and the temperature climbs
# 0.01 a tick to 0.55 — reading 37.42, score 10
# (high) — then all five recover 0.5 a tick once
# reperfusion therapy settles it,
# the temperature drift gone at 61 s, the
# saturation drift at 79 s, the systolic at 92 s,
# the respiratory-rate drift at 98 s, and the
# heart rate back to zero at 131 s, while bed 1,
# not targeted, is untouched
python3 -m ward.cli scenarios/myocardial-infarction.json --seed 42

# Myocardial-infarction hooks: the same ward, with
# the myocardial infarction starting at 5 s
# and reperfusion therapy settling the
# infarction at 60 s also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint;
# a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/myocardial-infarction-hooks.json --seed 42

# Aortic dissection: bed 0's patient is having a
# severe aortic dissection from 5 s to 60 s — an
# aortic_dissection alarm raises at 5 s and clears
# at 60 s, the respiratory rate climbs 0.4 a tick
# to 22.0 by 59 s — reading 35.34, tachypnea from
# 20 s — the saturation falls 0.15 a tick to -8.25
# — reading 87.92, low_spo2 from 47 s to 62 s —
# the heart rate climbs 0.8 bpm a tick to 44.0 —
# reading 119.36 — the systolic falls 0.45 a tick
# to -24.75 — reading 85.55, hypotension from
# 57 s — and the temperature climbs 0.01 a tick
# to 0.55 — reading 37.42, score 11 (high) — then
# all five recover 0.5 a tick once impulse control
# and repair settle it, the temperature drift gone
# at 61 s, the saturation drift at 76 s, the
# respiratory-rate drift at 103 s, the systolic at
# 109 s, and the heart rate back to zero at
# 147 s, while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/aortic-dissection.json --seed 42

# Aortic-dissection hooks: the same ward, with
# the aortic dissection starting at 5 s
# and impulse control and repair settling the
# dissection at 60 s also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint;
# a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/aortic-dissection-hooks.json --seed 42

# Carbon monoxide poisoning: bed 0's patient is
# poisoned from 5 s to 60 s — a
# carbon_monoxide_poisoning alarm raises at 5 s
# and clears at 60 s, the respiratory rate climbs
# 0.35 a tick to 19.25 by 59 s — reading 32.59,
# tachypnea from 25 s — the heart rate climbs
# 0.6 bpm a tick to 33.0 — reading 108.36 — the
# systolic falls 0.4 a tick to -22.0 — reading
# 88.3, hypotension from 58 s — the diastolic
# falls 0.25 a tick to -13.75 — reading 60.77 —
# and the temperature climbs 0.01 a tick to 0.55
# — reading 37.42, score 7 (high) — while the
# saturation drifts not at all and reads 96.17,
# the oximeter fooled by carboxyhaemoglobin, so
# NEWS2 scores its oxygen component zero and
# low_spo2 never raises — then all five recover
# 0.5 a tick once removal from the source and
# high-flow oxygen settle it, the temperature
# drift gone at 61 s, the diastolic drift at
# 87 s, the respiratory-rate drift at 98 s, the
# systolic at 103 s, and the heart rate back to
# zero at 125 s, while bed 1, not targeted, is
# untouched
python3 -m ward.cli scenarios/carbon-monoxide-poisoning.json --seed 42

# Carbon-monoxide-poisoning hooks: the same
# ward, with the poisoning starting at 5 s and
# removal from the source and high-flow oxygen
# settling it at 60 s also POSTed to a webhook
# (here a placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never
# fatal)
python3 -m ward.cli scenarios/carbon-monoxide-poisoning-hooks.json --seed 42

# Bacterial meningitis: bed 0's patient develops
# meningitis from 5 s to 60 s — a
# bacterial_meningitis alarm raises at 5 s and
# clears at 60 s, the respiratory rate climbs 0.3
# a tick to 16.5 by 59 s — reading 29.84,
# tachypnea from 35 s — the heart rate climbs
# 0.55 bpm a tick to 30.25 — reading 105.61 — the
# saturation falls 0.04 a tick to -2.2 — reading
# 93.97 — the systolic falls 0.35 a tick to
# -19.25 — reading 91.05 — the diastolic falls
# 0.2 a tick to -11.0 — reading 63.52 — and the
# temperature climbs 0.03 a tick to 1.65 —
# reading 38.52, fever at 59 s, score 8 (high) —
# then all six recover 0.5 a tick once
# antibiotics and supportive care settle it, the
# temperature drift gone at 63 s, the saturation
# drift at 64 s, the diastolic drift at 81 s, the
# respiratory-rate drift at 92 s, the systolic at
# 98 s, and the heart rate back to zero at
# 120 s, while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/bacterial-meningitis.json --seed 42

# Acute pancreatitis: bed 0's patient develops
# pancreatitis from 5 s to 60 s — an
# acute_pancreatitis alarm raises at 5 s and
# clears at 60 s, the respiratory rate climbs 0.28
# a tick to 15.4 by 59 s — reading 28.74,
# tachypnea from 36 s — the heart rate climbs
# 0.65 bpm a tick to 35.75 — reading 111.11 — the
# saturation falls 0.06 a tick to -3.3 — reading
# 92.87 — the systolic falls 0.34 a tick to
# -20.9 — reading 89.4, hypotension at 59 s — the
# diastolic falls 0.22 a tick to -12.1 — reading
# 62.42 — and the temperature climbs 0.02 a tick
# to 1.1 — reading 37.97, score 10 (high) — then
# all six recover 0.5 a tick once antibiotics,
# fluids and supportive care settle it, the
# temperature drift gone at 62 s, the saturation
# drift at 66 s, the diastolic drift at 84 s, the
# respiratory-rate drift at 90 s, the systolic at
# 101 s, and the heart rate back to zero at
# 131 s, while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/acute-pancreatitis.json --seed 42

# Acute-pancreatitis hooks: the same ward,
# with the pancreatitis starting at 5 s and
# fluids, analgesia and supportive care settling
# it at 60 s also POSTed to a webhook (here a
# placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never
# fatal)
python3 -m ward.cli scenarios/acute-pancreatitis-hooks.json --seed 42

# Acute cholecystitis: bed 0's patient develops
# cholecystitis from 5 s to 60 s — an
# acute_cholecystitis alarm raises at 5 s and
# clears at 60 s, the respiratory rate climbs 0.24
# a tick to 13.2 by 59 s — reading 26.54,
# tachypnea from 39 s — the heart rate climbs
# 0.58 bpm a tick to 31.9 — reading 107.26 — the
# saturation falls 0.05 a tick to -2.75 — reading
# 93.42 — the systolic falls 0.34 a tick to
# -18.7 — reading 91.6, no hypotension — the
# diastolic falls 0.2 a tick to -11.0 — reading
# 63.52 — and the temperature climbs 0.025 a tick
# to 1.375 — reading 38.24, score 8 (high) — then
# all six recover 0.5 a tick once antibiotics,
# fluids and supportive care settle it, the
# temperature drift gone at 62 s, the saturation
# drift at 65 s, the diastolic drift at 81 s, the
# respiratory-rate drift at 86 s, the systolic at
# 97 s, and the heart rate back to zero at
# 123 s, while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/acute-cholecystitis.json --seed 42

# Acute-cholecystitis hooks: the same ward,
# with the cholecystitis starting at 5 s and
# antibiotics, fluids and supportive care settling
# it at 60 s also POSTed to a webhook (here a
# placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never
# fatal)
python3 -m ward.cli scenarios/acute-cholecystitis-hooks.json --seed 42

# Acute appendicitis: bed 0's patient develops
# appendicitis from 5 s to 60 s — an
# acute_appendicitis alarm raises at 5 s and
# clears at 60 s, the respiratory rate climbs 0.24
# a tick to 13.2 by 59 s — reading 26.54,
# tachypnea from 39 s — the heart rate climbs
# 0.58 bpm a tick to 31.9 — reading 107.26 — the
# saturation falls 0.05 a tick to -2.75 — reading
# 93.42 — the systolic falls 0.34 a tick to
# -18.7 — reading 91.6, no hypotension — the
# diastolic falls 0.2 a tick to -11.0 — reading
# 63.52 — and the temperature climbs 0.025 a tick
# to 1.375 — reading 38.24, score 8 (high) — then
# all six recover 0.5 a tick once antibiotics,
# fluids and surgical care settle it, the
# temperature drift gone at 62 s, the saturation
# drift at 65 s, the diastolic drift at 81 s, the
# respiratory-rate drift at 86 s, the systolic at
# 97 s, and the heart rate back to zero at
# 123 s, while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/acute-appendicitis.json --seed 42

# Acute-appendicitis hooks: the same ward, with the
# appendicitis starting at 5 s and antibiotics, fluids
# and surgical care settling it at 60 s also POSTed to a
# webhook (here a placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/acute-appendicitis-hooks.json --seed 42

# Acute diverticulitis: bed 0's patient develops
# diverticulitis from 5 s to 60 s — an
# acute_diverticulitis alarm raises at 5 s and
# clears at 60 s, the respiratory rate climbs 0.21
# a tick to 11.55 by 59 s — reading 24.89,
# tachypnea from 45 s — the heart rate climbs
# 0.52 bpm a tick to 28.6 — reading 103.96 — the
# saturation falls 0.04 a tick to -2.2 — reading
# 93.97 — the systolic falls 0.3 a tick to
# -16.5 — reading 93.8, no hypotension — the
# diastolic falls 0.18 a tick to -9.9 — reading
# 64.62 — and the temperature climbs 0.022 a tick
# to 1.21 — reading 38.08, score 8 (high) — then
# all six recover 0.5 a tick once antibiotics,
# fluids and bowel rest settle it, the
# temperature drift gone at 62 s, the saturation
# drift at 64 s, the diastolic drift at 79 s, the
# respiratory-rate drift at 83 s, the systolic at
# 92 s, and the heart rate back to zero at
# 117 s, while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/acute-diverticulitis.json --seed 42

# Acute-diverticulitis hooks: the same ward, with the
# diverticulitis starting at 5 s and antibiotics, fluids
# and bowel rest settling it at 60 s also POSTed to a
# webhook (here a placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/acute-diverticulitis-hooks.json --seed 42

# Pyelonephritis: bed 0's patient develops
# pyelonephritis from 5 s to 60 s — a
# pyelonephritis alarm raises at 5 s and clears
# at 60 s, the respiratory rate climbs 0.22 a
# tick to 12.1 by 59 s — reading 25.44,
# tachypnea from 45 s — the heart rate climbs
# 0.55 bpm a tick to 30.25 — reading 105.61 —
# the saturation falls 0.04 a tick to -2.2 —
# reading 93.97 — the systolic falls 0.32 a tick
# to -17.6 — reading 92.7, no hypotension — the
# diastolic falls 0.19 a tick to -10.45 —
# reading 64.07 — and the temperature climbs
# 0.028 a tick to 1.54 — reading 38.41, score 8
# (high) — then all six recover 0.5 a tick once
# antibiotics and fluids settle it, the
# temperature drift gone at 63 s, the saturation
# drift at 64 s, the diastolic drift at 80 s, the
# respiratory-rate drift at 84 s, the systolic at
# 95 s, and the heart rate back to zero at
# 120 s, while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/pyelonephritis.json --seed 42

# Pyelonephritis hooks: the same ward, with the
# pyelonephritis starting at 5 s and antibiotics and
# fluids settling it at 60 s also POSTed to a
# webhook (here a placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/pyelonephritis-hooks.json --seed 42

# Acute pneumonia: bed 0's patient develops
# acute pneumonia from 5 s to 60 s — an
# acute_pneumonia alarm raises at 5 s and clears
# at 60 s, the respiratory rate climbs 0.3 a
# tick to 16.5 by 59 s — reading 29.84,
# tachypnea from 35 s — the saturation falls
# 0.09 a tick to -4.95 — reading 91.22 — the
# heart rate climbs 0.5 bpm a tick to 27.5 —
# reading 102.86 — the systolic falls 0.25 a
# tick to -13.75 — reading 96.55, no
# hypotension — the diastolic falls 0.15 a tick
# to -8.25 — reading 66.27 — and the
# temperature climbs 0.024 a tick to 1.32 —
# reading 38.19, score 9 (high) — then all six
# recover 0.5 a tick once antibiotics and
# oxygen settle it, the temperature drift gone
# at 62 s, the saturation drift at 69 s, the
# diastolic drift at 76 s, the systolic at
# 87 s, the respiratory-rate drift at 92 s, and
# the heart rate back to zero at 114 s, while
# bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/acute-pneumonia.json --seed 42

# Acute-pneumonia hooks: the same ward, with the
# acute pneumonia starting at 5 s and antibiotics and
# oxygen settling it at 60 s also POSTed to a
# webhook (here a placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/acute-pneumonia-hooks.json --seed 42

# COPD exacerbation: bed 0's patient has a COPD
# exacerbation from 5 s to 60 s — a
# copd_exacerbation alarm raises at 5 s and clears
# at 60 s, the respiratory rate climbs 0.34 a
# tick to 18.7 by 59 s — reading 32.04, tachypnea
# from 25 s — the saturation falls 0.11 a tick to
# -6.05 — reading 90.12 — the heart rate climbs
# 0.45 bpm a tick to 24.75 — reading 100.11 — the
# systolic climbs 0.28 a tick to 15.4 — reading
# 125.7, no hypotension — the diastolic climbs
# 0.16 a tick to 8.8 — reading 83.32 — and the
# temperature climbs 0.008 a tick to 0.44 —
# reading 37.31, score 7 (high) — then all six
# recover 0.45 a tick once bronchodilators,
# steroids, and controlled oxygen settle it, the
# temperature drift gone at 60 s, the saturation
# drift at 73 s, the diastolic drift at 79 s, the
# systolic at 94 s, the respiratory-rate drift at
# 101 s, and the heart rate back to zero at
# 114 s, while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/copd-exacerbation.json --seed 42

# Acute heart failure: bed 0's patient is in acute heart failure from 5 s to 60 s — a
# acute_heart_failure alarm raises at 5 s and clears
# at 60 s, the respiratory rate climbs 0.36 a
# tick to 19.8 by 59 s — reading 33.14, tachypnea
# from 21 s — the saturation falls 0.13 a tick to
# -7.15 — reading 89.02 — the heart rate climbs
# 0.5 bpm a tick to 27.5 — reading 102.86 — the
# systolic climbs 0.24 a tick to 13.2 — reading
# 123.5, no hypotension — the diastolic climbs
# 0.14 a tick to 7.7 — reading 82.22 — and the
# temperature climbs 0.004 a tick to 0.22 —
# reading 37.09, score 7 (high) — then all six
# recover 0.5 a tick once diuretics, vasodilators, and oxygen settle it, the
# temperature drift gone at 60 s, the saturation
# drift at 74 s, the diastolic drift at 75 s, the
# systolic at 86 s, the respiratory-rate drift at
# 99 s, and the heart rate back to zero at
# 114 s, while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/acute-heart-failure.json --seed 42

# Alcohol withdrawal: bed 0's patient is in alcohol
# withdrawal from 5 s to 60 s — an
# alcohol_withdrawal alarm raises at 5 s and
# clears at 60 s, the heart rate climbs 0.55 bpm
# a tick to 30.25 by 59 s — reading 105.61 — the
# systolic climbs 0.34 a tick to 18.7 — reading
# 129.0 — the respiratory rate climbs 0.22 a
# tick to 12.1 — reading 25.44, tachypnea from
# 45 s — the diastolic climbs 0.20 a tick to
# 11.0 — reading 85.52 — the temperature climbs
# 0.012 a tick to 0.66 — reading 37.53 — and
# the saturation slips 0.05 a tick to -2.75 —
# reading 93.42, score 5 (medium) — then all
# six recover 0.55 a tick once benzodiazepines
# and supportive care settle it, the
# temperature drift gone at 61 s, the saturation
# drift at 64 s, the diastolic drift at 79 s,
# the respiratory-rate drift at 81 s, the
# systolic at 93 s, and the heart rate back to
# zero at 114 s, while bed 1, not targeted, is
# untouched
python3 -m ward.cli scenarios/alcohol-withdrawal.json --seed 42

# Bowel obstruction: bed 0's patient has a bowel
# obstruction from 5 s to 60 s — a
# bowel_obstruction alarm raises at 5 s and
# clears at 60 s, the heart rate climbs 0.48 bpm
# a tick to 26.4 by 59 s — reading 101.76 — the
# respiratory rate climbs 0.28 a tick to 15.4 —
# reading 28.74, tachypnea from 36 s — the
# systolic falls 0.40 a tick to -22.0 — reading
# 88.3, hypotension at 58 s — the diastolic
# falls 0.22 a tick to -12.1 — reading 62.42 —
# the temperature climbs 0.014 a tick to 0.77 —
# reading 37.64 — and the saturation slips 0.06
# a tick to -3.3 — reading 92.87, score 9
# (high) — then all six recover 0.48 a tick once
# nasogastric decompression, IV fluids, and
# surgery settle it, the temperature drift gone
# at 61 s, the saturation drift at 66 s, the
# diastolic drift at 85 s, the respiratory-rate
# drift at 92 s, the systolic at 105 s, and the
# heart rate back to zero at 114 s, while bed 1,
# not targeted, is untouched
python3 -m ward.cli scenarios/bowel-obstruction.json --seed 42

# Acute kidney injury: bed 0's patient has acute
# kidney injury from 5 s to 60 s — an
# acute_kidney_injury alarm raises at 5 s and
# clears at 60 s, the heart rate climbs 0.48 bpm
# a tick to 26.4 by 59 s — reading 101.76 — the
# respiratory rate climbs 0.28 a tick to 15.4 —
# reading 28.74, tachypnea from 36 s — the
# systolic climbs 0.40 a tick to 22.0 — reading
# 132.3 — the diastolic climbs 0.22 a tick to
# 12.1 — reading 86.62 — the temperature climbs
# 0.014 a tick to 0.77 — reading 37.64 — and the
# saturation slips 0.06 a tick to -3.3 — reading
# 92.87, score 6 (medium) — then all six recover
# 0.48 a tick once fluids, stopping nephrotoxic
# drugs, and treating the cause settle it, the
# temperature drift gone at 61 s, the saturation
# drift at 66 s, the diastolic drift at 85 s, the
# respiratory-rate drift at 92 s, the systolic at
# 105 s, and the heart rate back to zero at
# 114 s, while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/acute-kidney-injury.json --seed 42

# Acute liver failure: bed 0's patient has
# acute_liver_failure from 5 s to 60 s — a
# acute_liver_failure alarm raises at 5 s and
# clears at 60 s, the heart rate climbs 0.48 bpm
# a tick to 26.4 by 59 s — reading 101.76 — the
# respiratory rate climbs 0.28 a tick to 15.4 —
# reading 28.74, tachypnea from 36 s — the
# systolic falls 0.40 a tick to -22.0 — reading
# 88.3 — the diastolic falls 0.22 a tick to
# -12.1 — reading 62.42 — the temperature climbs
# 0.014 a tick to 0.77 — reading 37.64 — and the
# saturation slips 0.06 a tick to -3.3 — reading
# 92.87, score 9 (high) — then all six recover
# 0.48 a tick once liver support, correcting
# electrolytes, and treating the cause settle it, the
# temperature drift gone at 61 s, the saturation
# drift at 66 s, the diastolic drift at 85 s, the
# respiratory-rate drift at 92 s, the systolic at
# 105 s, and the heart rate back to zero at
# 114 s, while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/acute-liver-failure.json --seed 42

# Necrotizing fasciitis: bed 0's patient has
# necrotizing_fasciitis from 5 s to 60 s — a
# necrotizing_fasciitis alarm raises at 5 s and
# clears at 60 s, the heart rate climbs 0.62 bpm
# a tick to 34.1 by 59 s — reading 109.46 — the
# respiratory rate climbs 0.31 a tick to 17.05 —
# reading 30.39, tachypnea from 33 s — the
# systolic falls 0.47 a tick to -25.85 — reading
# 84.45 — the diastolic falls 0.27 a tick to
# -14.85 — reading 59.67 — the temperature climbs
# 0.021 a tick to 1.155 — reading 38.02 — and the
# saturation slips 0.07 a tick to -3.85 — reading
# 92.32, score 10 (high) — then all six recover
# 0.62 a tick once urgent surgical debridement,
# broad-spectrum antibiotics, and fluids settle it, the
# temperature drift gone at 61 s, the saturation
# drift at 66 s, the diastolic drift at 83 s, the
# respiratory-rate drift at 87 s, the systolic at
# 101 s, and the heart rate back to zero at
# 114 s, while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/necrotizing-fasciitis.json --seed 42

# Toxic shock syndrome: bed 0's patient has
# toxic_shock_syndrome from 5 s to 60 s — a
# toxic_shock_syndrome alarm raises at 5 s and
# clears at 60 s, the heart rate climbs 0.62 bpm
# a tick to 34.1 by 59 s — reading 109.46 — the
# respiratory rate climbs 0.31 a tick to 17.05 —
# reading 30.39, tachypnea from 33 s — the
# systolic falls 0.47 a tick to -25.85 — reading
# 84.45 — the diastolic falls 0.27 a tick to
# -14.85 — reading 59.67 — the temperature climbs
# 0.021 a tick to 1.155 — reading 38.02 — and the
# saturation slips 0.07 a tick to -3.85 — reading
# 92.32, score 10 (high) — then all six recover
# 0.62 a tick once source control and clindamycin,
# antibiotics, fluids, and vasopressors settle it, the
# temperature drift gone at 61 s, the saturation
# drift at 66 s, the diastolic drift at 83 s, the
# respiratory-rate drift at 87 s, the systolic at
# 101 s, and the heart rate back to zero at
# 114 s, while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/toxic-shock-syndrome.json --seed 42

# Myxedema coma: bed 0's patient has
# myxedema_coma from 5 s to 60 s — a
# myxedema_coma alarm raises at 5 s and
# clears at 60 s, the heart rate falls 0.5 bpm
# a tick to -27.5 by 59 s — reading 47.86,
# bradycardia from 58 s — the respiratory
# rate falls 0.14 a tick to -7.7 — reading
# 6.0, clamped at the plausible floor — the
# systolic falls 0.4 a tick to -22.0 — reading
# 88.3, hypotension from 58 s — the diastolic
# falls 0.24 a tick to -13.2 — reading 61.32
# — the temperature falls 0.025 a tick to
# -1.375 — reading 35.49, hypothermia from
# 58 s — and the saturation slips 0.07 a tick
# to -3.85 — reading 92.32, score 10 (high) —
# then all six recover 0.5 a tick once
# levothyroxine, hydrocortisone, passive
# rewarming, and ventilatory support settle
# it, the temperature drift gone at 62 s, the
# saturation drift at 67 s, the
# respiratory-rate drift at 75 s, the
# diastolic drift at 86 s, the systolic at
# 103 s, and the heart rate back to zero at
# 114 s, while bed 1, not targeted, is
# untouched
python3 -m ward.cli scenarios/myxedema-coma.json --seed 42

# Acute respiratory distress syndrome: bed
# 0's patient has
# acute_respiratory_distress_syndrome from
# 5 s to 60 s — an
# acute_respiratory_distress_syndrome alarm
# raises at 5 s and clears at 60 s, the
# heart rate climbs 0.55 bpm a tick to 30.25
# by 59 s — reading 105.61 — the respiratory
# rate climbs 0.22 a tick to 12.1 — reading
# 25.44, tachypnea from 45 s — the systolic
# falls 0.35 a tick to -19.25 — reading
# 91.05 — the diastolic falls 0.2 a tick to
# -11.0 — reading 63.52 — the temperature
# climbs 0.02 a tick to 1.1 — reading 37.97
# — and the saturation falls 0.14 a tick to
# -7.7 — reading 88.47, low_spo2 from 51 s,
# score 9 (high) — then all six recover
# 0.55 a tick once lung-protective
# ventilation, PEEP, prone positioning, and
# treating the underlying cause settle it,
# the temperature drift gone at 61 s, the
# saturation drift at 73 s, the diastolic
# drift at 79 s, the respiratory-rate drift
# at 81 s, the systolic at 94 s, and the
# heart rate back to zero at 114 s, while
# bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/acute-respiratory-distress-syndrome.json --seed 42

# Hypertensive emergency: bed
# 0's patient has
# hypertensive_emergency from
# 5 s to 60 s — an
# hypertensive_emergency alarm
# raises at 5 s and clears at 60 s, the
# heart rate climbs 0.55 bpm a tick to 30.25
# by 59 s — reading 105.61 — the respiratory
# the `hypertensive_emergency` alarm raises
# 25.44, tachypnea from 45 s — the systolic
# climbs 1.8 a tick to 99.0 — reading
# 209.3, hypertension from 29 s — the
# diastolic climbs 1.0 a tick to 55.0 —
# reading 129.52 — the temperature climbs
# 0.01 a tick to 0.55 — reading 37.42 —
# and the saturation falls 0.08 a tick to
# -4.4 — reading 91.77, score 6 (medium) —
# then all six recover 0.9 a tick once a
# controlled IV antihypertensive infusion,
# arterial-line monitoring, and treating
# the underlying cause settle it, the
# temperature drift gone at 60 s, the
# saturation drift at 64 s, the
# respiratory-rate drift at 73 s, the
# heart rate at 93 s, the diastolic at
# 121 s, and the systolic back to zero at
# 169 s, while bed 1, not targeted, is
# untouched
python3 -m ward.cli scenarios/hypertensive-emergency.json --seed 42

# Neuroleptic malignant syndrome: bed
# 0's patient has
# neuroleptic_malignant_syndrome from
# 5 s to 60 s — a
# neuroleptic_malignant_syndrome alarm
# raises at 5 s and clears at 60 s, the
# heart rate climbs 0.6 bpm a tick to 33.0
# by 59 s — reading 108.36 — the
# respiratory rate climbs 0.25 a tick to
# 13.75 — reading 27.09, tachypnea from
# 42 s — the systolic climbs 1.1 a tick
# to 60.5 — reading 170.8, hypertension
# from 44 s — the diastolic climbs 0.65 a
# tick to 35.75 — reading 110.27 — the
# temperature climbs 0.035 a tick to
# 1.925 — reading 38.79, fever from 53 s
# — and the saturation falls 0.07 a tick
# to -3.85 — reading 92.32, score 7
# (high) — then all six recover 0.85 a
# tick once stopping the dopamine
# antagonist, benzodiazepines, active
# cooling, and supportive care settle it,
# the temperature drift gone at 62 s, the
# saturation drift at 64 s, the
# respiratory-rate drift at 76 s, the
# heart rate at 98 s, the diastolic at
# 102 s, and the systolic back to zero at
# 131 s, while bed 1, not targeted, is
# untouched
python3 -m ward.cli scenarios/neuroleptic-malignant-syndrome.json --seed 42

# Acute mesenteric ischemia: bed 0's
# patient has acute_mesenteric_ischemia
# from 5 s to 60 s — an
# acute_mesenteric_ischemia alarm raises
# at 5 s and clears at 60 s, the heart
# rate climbs 0.65 bpm a tick to 35.75 by
# 59 s — reading 111.11 — the respiratory
# rate climbs 0.22 a tick to 12.1 —
# reading 25.44, tachypnea from 45 s —
# the systolic falls 0.85 a tick to
# -46.75 — reading 63.55, hypotension
# from 38 s — the diastolic falls 0.5 a
# tick to -27.5 — reading 47.02 — the
# temperature climbs 0.02 a tick to 1.1 —
# reading 37.97 — and the saturation
# falls 0.06 a tick to -3.3 — reading
# 92.87, score 10 (high) — then all six
# recover 0.7 a tick once
# anticoagulation, IV fluids,
# broad-spectrum antibiotics, and urgent
# revascularisation restore perfusion,
# the temperature drift gone at 61 s, the
# saturation drift at 64 s, the
# respiratory-rate drift at 77 s, the
# diastolic at 99 s, the heart rate at
# 111 s, and the systolic back to zero at
# 126 s, while bed 1, not targeted, is
# untouched
python3 -m ward.cli scenarios/acute-mesenteric-ischemia.json --seed 42

# Acute cholangitis: bed 0's
# patient has acute_cholangitis
# from 5 s to 60 s — an
# acute_cholangitis alarm raises
# at 5 s and clears at 60 s, the heart
# rate climbs 0.65 bpm a tick to 35.75 by
# 59 s — reading 111.11 — the respiratory
# rate climbs 0.22 a tick to 12.1 —
# reading 25.44, tachypnea from 45 s —
# the systolic falls 0.85 a tick to
# -46.75 — reading 63.55, hypotension
# from 38 s — the diastolic falls 0.5 a
# tick to -27.5 — reading 47.02 — the
# temperature climbs 0.02 a tick to 1.1 —
# reading 37.97 — and the saturation
# falls 0.06 a tick to -3.3 — reading
# 92.87, score 10 (high) — then all six
# recover 0.7 a tick once
# IV fluids,
# broad-spectrum antibiotics, and
# urgent biliary drainage relieve the obstruction,
# the temperature drift gone at 61 s, the
# saturation drift at 64 s, the
# respiratory-rate drift at 77 s, the
# diastolic at 99 s, the heart rate at
# 111 s, and the systolic back to zero at
# 126 s, while bed 1, not targeted, is
# untouched
python3 -m ward.cli scenarios/acute-cholangitis.json --seed 42

# Hemolytic transfusion reaction: bed 0's
# patient has hemolytic_transfusion_reaction
# from 5 s to 60 s — an
# hemolytic_transfusion_reaction alarm raises
# at 5 s and clears at 60 s, the heart
# rate climbs 0.6 bpm a tick to 33.0 by
# 59 s — reading 108.36 — the respiratory
# rate climbs 0.2 a tick to 11.0 —
# reading 24.34, tachypnea from 46 s —
# the systolic falls 0.8 a tick to
# -44.0 — reading 66.3, hypotension
# from 38 s — the diastolic falls 0.45 a
# tick to -24.75 — reading 49.77 — the
# temperature climbs 0.025 a tick to 1.375 —
# reading 38.24 — and the saturation
# falls 0.05 a tick to -2.75 — reading
# 93.42, score 9 (high) — then all six
# recover 0.65 a tick once
# stopping the transfusion,
# IV fluids, and
# supportive care halt the hemolysis,
# the temperature drift gone at 62 s, the
# saturation drift at 64 s, the
# respiratory-rate drift at 76 s, the
# diastolic at 98 s, the heart rate at
# 110 s, and the systolic back to zero at
# 127 s, while bed 1, not targeted, is
# untouched
python3 -m ward.cli scenarios/hemolytic-transfusion-reaction.json --seed 42

# Myxedema-coma hooks: the same ward, with the
# myxedema coma starting at 5 s and
# levothyroxine, hydrocortisone, passive
# rewarming, and ventilatory support settling
# it at 60 s also POSTed to a webhook (here a
# placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never
# fatal)
python3 -m ward.cli scenarios/myxedema-coma-hooks.json --seed 42

# Acute-respiratory-distress-syndrome hooks:
# the same ward, with the acute respiratory
# distress syndrome starting at 5 s and
# lung-protective ventilation, PEEP, prone
# positioning, and treating the underlying
# cause settling it at 60 s also POSTed to a
# webhook (here a placeholder URL — point it
# at your own endpoint; a dead endpoint is
# logged, never fatal)
python3 -m ward.cli scenarios/acute-respiratory-distress-syndrome-hooks.json --seed 42

# Hypertensive-emergency hooks: the same
# ward, with the hypertensive emergency
# starting at 5 s and a controlled IV
# antihypertensive infusion, arterial-line
# monitoring, and treating the underlying
# cause settling it at 60 s also POSTed to
# a webhook (here a placeholder URL — point
# it at your own endpoint; a dead endpoint
# is logged, never fatal)
python3 -m ward.cli scenarios/hypertensive-emergency-hooks.json --seed 42

# Neuroleptic-malignant-syndrome hooks:
# the same ward, with the neuroleptic
# malignant syndrome starting at 5 s and
# stopping the dopamine antagonist,
# benzodiazepines, active cooling, and
# supportive care settling it at 60 s also
# POSTed to a webhook (here a placeholder
# URL — point it at your own endpoint; a
# dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/neuroleptic-malignant-syndrome-hooks.json --seed 42

# Acute-mesenteric-ischemia hooks:
# the same ward, with the acute mesenteric
# ischemia starting at 5 s and
# anticoagulation, IV fluids,
# broad-spectrum antibiotics, and urgent
# revascularisation restoring perfusion
# and settling it at 60 s also POSTed to
# a webhook (here a placeholder URL —
# point it at your own endpoint; a dead
# endpoint is logged, never fatal)
python3 -m ward.cli scenarios/acute-mesenteric-ischemia-hooks.json --seed 42

# Acute-cholangitis hooks:
# the same ward, with the acute cholangitis
# starting at 5 s and IV fluids,
# broad-spectrum antibiotics, and urgent
# biliary drainage relieving the
# obstruction and settling it at 60 s also
# POSTed to a webhook (here a placeholder
# URL — point it at your own endpoint; a
# dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/acute-cholangitis-hooks.json --seed 42

# Hemolytic-transfusion-reaction hooks:
# the same ward, with the hemolytic
# transfusion reaction starting at 5 s and
# stopping the transfusion, IV fluids, and
# supportive care halting the hemolysis
# and settling it at 60 s also POSTed to a
# webhook (here a placeholder URL — point
# it at your own endpoint; a dead endpoint
# is logged, never fatal)
python3 -m ward.cli scenarios/hemolytic-transfusion-reaction-hooks.json --seed 42

# Toxic-shock-syndrome hooks: the same ward, with
# the toxic shock syndrome starting at 5 s and
# source control and clindamycin, antibiotics,
# fluids, and vasopressors settling it at 60 s also
# POSTed to a webhook (here a placeholder URL —
# point it at your own endpoint; a dead endpoint is
# logged, never fatal)
python3 -m ward.cli scenarios/toxic-shock-syndrome-hooks.json --seed 42

# Rhabdomyolysis: bed 0's patient has
# rhabdomyolysis from 5 s to 60 s — a
# rhabdomyolysis alarm raises at 5 s and
# clears at 60 s, the heart rate climbs 0.48 bpm
# a tick to 26.4 by 59 s — reading 101.76 — the
# respiratory rate climbs 0.28 a tick to 15.4 —
# reading 28.74, tachypnea from 36 s — the
# systolic falls 0.40 a tick to -22.0 — reading
# 88.3 — the diastolic falls 0.22 a tick to
# -12.1 — reading 62.42 — the temperature climbs
# 0.014 a tick to 0.77 — reading 37.64 — and the
# saturation slips 0.06 a tick to -3.3 — reading
# 92.87, score 9 (high) — then all six recover
# 0.48 a tick once aggressive IV fluids, correcting
# electrolytes, and treating the cause settle it, the
# temperature drift gone at 61 s, the saturation
# drift at 66 s, the diastolic drift at 85 s, the
# respiratory-rate drift at 92 s, the systolic at
# 105 s, and the heart rate back to zero at
# 114 s, while bed 1, not targeted, is untouched
python3 -m ward.cli scenarios/rhabdomyolysis.json --seed 42

# Rhabdomyolysis hooks: the same ward, with the
# rhabdomyolysis starting at 5 s and aggressive IV
# fluids, correcting electrolytes, and treating the
# cause settling it at 60 s also POSTed to a webhook
# (here a placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/rhabdomyolysis-hooks.json --seed 42

# Acute-liver-failure hooks: the same ward, with the
# acute liver failure starting at 5 s and liver
# support, correcting electrolytes, and treating the
# cause settling it at 60 s also POSTed to a webhook
# (here a placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/acute-liver-failure-hooks.json --seed 42

# Necrotizing-fasciitis hooks: the same ward, with
# the necrotizing fasciitis starting at 5 s and
# urgent surgical debridement, broad-spectrum
# antibiotics, and fluids settling it at 60 s also
# POSTed to a webhook (here a placeholder URL —
# point it at your own endpoint; a dead endpoint is
# logged, never fatal)
python3 -m ward.cli scenarios/necrotizing-fasciitis-hooks.json --seed 42

# Acute-kidney-injury hooks: the same ward, with the
# acute kidney injury starting at 5 s and fluids,
# stopping nephrotoxic drugs, and treating the cause
# settling it at 60 s also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint; a
# dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/acute-kidney-injury-hooks.json --seed 42

# Bowel-obstruction hooks: the same ward, with the
# bowel obstruction starting at 5 s and nasogastric
# decompression, IV fluids, and surgery settling
# it at 60 s also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint;
# a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/bowel-obstruction-hooks.json --seed 42

# Alcohol-withdrawal hooks: the same ward, with the
# alcohol withdrawal starting at 5 s and
# benzodiazepines and supportive care settling
# it at 60 s also
# POSTed to a webhook (here a placeholder URL — point
# it at your own endpoint; a dead endpoint is logged,
# never fatal)
python3 -m ward.cli scenarios/alcohol-withdrawal-hooks.json --seed 42

# Acute-heart-failure hooks: the same ward, with the
# acute heart failure starting at 5 s and diuretics,
# vasodilators, and oxygen settling it at 60 s also
# POSTed to a webhook (here a placeholder URL — point
# it at your own endpoint; a dead endpoint is logged,
# never fatal)
python3 -m ward.cli scenarios/acute-heart-failure-hooks.json --seed 42

# COPD-exacerbation hooks: the same ward, with the
# COPD exacerbation starting at 5 s and
# bronchodilators, steroids, and controlled oxygen
# settling it at 60 s also POSTed to a webhook
# (here a placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/copd-exacerbation-hooks.json --seed 42

# Bacterial-meningitis hooks: the same ward,
# with the meningitis starting at 5 s and
# antibiotics and supportive care settling it
# at 60 s also POSTed to a webhook (here a
# placeholder URL — point it at your own
# endpoint; a dead endpoint is logged, never
# fatal)
python3 -m ward.cli scenarios/bacterial-meningitis-hooks.json --seed 42

# Stale-reading hooks: bed 0's monitor freezes on its last
# reading from 5 s to 35 s — every tick in the window repeats
# the t=4 s reading, flagged stale, while bed 1 keeps ticking
# live — with the freeze starting at 5 s and live readings
# resuming at 35 s also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint; a dead
# endpoint is logged, never fatal)
python3 -m ward.cli scenarios/stale-hooks.json --seed 42

# Alarm-storm hooks: an alarm storm on beds 0-2 from 10 s,
# with the storm starting at 12 s — when the 10th alarm in
# 60 s lands — and ending at 73 s, once the burst has aged
# out of the window, also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint; a dead
# endpoint is logged, never fatal)
python3 -m ward.cli scenarios/alarm-storm-hooks.json --seed 42

# Alarm-storm acknowledgement: the same storm, with no hooks
# — the 15 alarms it raises are all acknowledged by the
# nurses on duty 31.0 s after the storm starts, at 43 s, so
# the storm is acknowledged with 0 alarms still pending when
# it ends at 73 s; on a thin roster of one nurse for twelve
# beds the same storm would end with all 15 still pending
# and take 91.0 s to acknowledge
python3 -m ward.cli scenarios/alarm-storm-ack.json --seed 42

# Per-bed acknowledgement times: bed 0's burst starts at
# 10 s, beds 1 and 2 join at 15 s — the storm starts at
# 17 s, bed 0 clears in 26.0 s, beds 1 and 2 in 30.0 s
python3 -m ward.cli scenarios/alarm-storm-ack-per-bed.json --seed 42

# Per-bed acknowledgement totals across storms: the same
# burst twice — the first storm starts at 17 s, the second
# at 127 s — bed 0 clears in 26.0 s both times, beds 1 and
# 2 in 30.0 s then 31.0 s, so over the whole run bed 0
# averages 26.0 s and beds 1 and 2 average 30.5 s
python3 -m ward.cli scenarios/alarm-storm-ack-totals.json --seed 42

# Slowest-bed alert: the same burst twice, with a 30.0 s
# mean-ack threshold — bed 0 averages 26.0 s and stays
# quiet, beds 1 and 2 average 30.5 s and alert
python3 -m ward.cli scenarios/alarm-storm-ack-slowest-bed.json --seed 42

# Slowest-bed alert hooks: the same burst twice, with the
# slowest-bed alert also POSTed to a webhook (here a
# placeholder URL — point it at your own endpoint; a dead
# endpoint is logged, never fatal) — beds 1 and 2 each fire
# their slowest-bed event at 158 s, when the second storm's
# acks push their mean to 30.5 s, past the 30.0 s threshold
python3 -m ward.cli scenarios/alarm-storm-ack-slowest-bed-hooks.json --seed 42

# Slowest-bed alert cleared hooks: the same burst four times, with a
# 20.0 s mean-ack threshold — beds 1 and 2 alert at 47 s, recover to a
# 15.0 s mean and each fire their cleared event at 167 s, when the
# second storm's acks land, then fall behind again and fire again at
# 377 s, all POSTed to a webhook (here a placeholder URL — point it
# at your own endpoint; a dead endpoint is logged, never fatal)
python3 -m ward.cli scenarios/alarm-storm-ack-slowest-bed-cleared-hooks.json --seed 42

# Slowest-bed alert history: the same burst four times, with a
# 20.0 s mean-ack threshold — bed 0 crosses once at 43 s at a
# 26.0 s mean and never recovers, beds 1 and 2 cross at 47 s at
# 30.0 s, recover at 167 s at a 15.0 s mean, then cross again at
# 377 s at a 22.5 s mean, and bed 3 crosses once at 198 s at
# 31.0 s — six episodes in total, each recorded per bed with
# when it crossed, its mean and longest time then, and when it
# cleared
python3 -m ward.cli scenarios/alarm-storm-ack-slowest-bed-history.json --seed 42

# Slowest-bed alert history by shift: the same four bursts,
# on a ward whose clock starts at 18:00 with a 20.0 s
# mean-ack threshold, the last two bursts straddling the
# 19:00 change — four episodes on days (bed 0 crosses at
# 43 s at a 26.0 s mean and never recovers there, beds 1
# and 2 cross at 47 s at 30.0 s and stay open on days,
# bed 3 crosses at 198 s at 31.0 s) and three on nights
# (beds 1 and 2 cross at 3605 s at 31.0 s, when the
# straddling storm's acks land after the change, bed 0
# crosses at 3730 s at 57.5 s) — seven episodes in total,
# each recorded per shift with when it crossed, its mean
# and longest time on that shift then, and when it cleared
python3 -m ward.cli scenarios/alarm-storm-ack-slowest-bed-history-by-shift.json --seed 42

# Slowest-bed alert hooks per shift: the same two-storm
# pattern twice — once on days, once on nights, on a ward
# whose clock starts at 18:00 with a 20.0 s mean-ack
# threshold — beds 0, 1, and 2 cross on days at 43 s and
# 47 s, bed 1 recovers on days at 116 s at a 17.0 s mean,
# bed 3 crosses on days at 142 s, then beds 0, 2, and 1
# cross on nights at 4632 s, 4637 s, and 4638 s, bed 1
# recovers on nights at 4711 s at a 17.0 s mean, and bed 3
# crosses on nights at 4738 s — every crossing and every
# recovery also POSTed to a webhook (here a placeholder URL —
# point it at your own endpoint; a dead endpoint is logged, never
# fatal), each naming the shift it happened on
python3 -m ward.cli scenarios/alarm-storm-ack-slowest-bed-by-shift-hooks.json --seed 42

# Acknowledgement by shift: the same burst twice, on a ward
# whose clock starts at 18:00 — the first storm is raised and
# acknowledged on the day shift (3 nurses, bed 0 clears in
# 26.0 s, beds 1 and 2 in 30.0 s), the second straddles the
# 19:00 change (bed 0's alarms are acked at 3595 s, still on
# days, beds 1 and 2's at 3605 s, on nights with 2 nurses),
# so the run totals break the storms down by shift: one storm
# a side, 30.0 s on days against 31.0 s on nights — and the
# per-bed-per-shift totals say bed 0 cleared twice on days
# at a 23.5 s mean, beds 1 and 2 once on days at 30.0 s and
# once on nights at 31.0 s
python3 -m ward.cli scenarios/alarm-storm-ack-by-shift.json --seed 42

# Reproducible run
python3 -m ward.cli scenarios/example.json --seed 42
```

## Endpoints

- `GET /health` — `{"status": "ok", "beds": 12}`
- `GET /snapshot` — the latest reading for every bed as JSON,
  plus a `"staffing"` object (see below)
- `GET /stream` — the ward ticking live, one JSON object per line
- `GET /ws` — WebSocket endpoint streaming one JSON message per tick
  (beds plus alarm and staffing summaries; see below)
- `GET /alarms` — per-bed alarm history and rate metrics as JSON
  (503 while partitioned)
- `GET /staffing` — the current shift, roster on duty, nurse-to-patient
  ratio, alarm acknowledgement and vitals-check metrics, and the
  staff-shortage event history and hook totals, as JSON
  (503 while partitioned)
- `GET /turnover` — per-bed turnover state (`occupied`, `cleaning`,
  `available`), turnovers and total cleaning time per bed, plus ward
  totals, as JSON (503 while partitioned)
- `GET /meds` — per-bed medication schedules, interaction warnings,
  and given/late/missed dose counts, plus ward totals and
  missed-dose hook totals, as JSON
  (503 while partitioned)
- `GET /triage` — the ED intake queue: waiting patients in priority
  order with acuity and wait so far, waiting counts per acuity,
  admitted/diverted totals, mean/max wait, and boarding-full alarm
  episodes, as JSON
  (503 while partitioned)
- `GET /arrivals` — the live arrivals view: current arrival rate,
  arrivals in the last hour of ward time, arrivals per ward clock
  hour so far, diversion status, and whether a boarding-full alarm
  is active, as JSON
  (503 while partitioned)
- `GET /discharge` — planned discharges: orders with their expected
  and actual discharge times, delays when cleaning was backed up,
  and the cleaning capacity and how many beds are cleaning or
  awaiting a slot, as JSON (503 while partitioned)
- `GET /discharge-readiness` — per-patient discharge-readiness
  flags (see below), as JSON (503 while partitioned)
- `GET /discharge-priority` — discharge-ready beds ranked by
  NEWS2, safest first, plus the order-change history and the
  discharge-priority hook totals (see below), as JSON (503 while
  partitioned)
- `GET /news2` — per-patient NEWS2 early-warning scores and
  deterioration episodes (see below), as JSON (503 while
  partitioned)
- `GET /news2/history` — per-patient NEWS2 score history: every
  score this stay, one entry per reading, with the peak score and
  risk, the latest score, and the current trend and trend alerts
  (see below); `?bed=N` returns one bed
  (404 for a bed the ward does not have, 400 for a bed that is not
  an integer), as JSON (503 while partitioned)
- `GET /sensor-drift` — per-bed sensor-drift state: the accumulated
  bias per vital on each bed, how many beds have a drifted sensor,
  and the largest absolute bias per vital, plus the drift event
  history and the sensor-drift hook totals, as JSON
  (503 while partitioned)
- `GET /bed-blocker` — per-bed bed-blocker state: whether each bed
  is blocked, why, and when the block ends, how many beds are
  blocked, and how many discharges are held by a block, plus the
  block event history and the bed-blocker hook totals, as JSON
  (503 while partitioned)
- `GET /oxygen-outage` — per-bed oxygen-outage state: whether the
  supply is down, when it returns, and how many SpO2 points each
  patient on oxygen has lost to it, as JSON
  (503 while partitioned)
- `GET /power-outage` — per-bed power-outage state: whether the
  mains is down, when it returns, whether each monitor is on
  battery, dark, or rebooting, and how many ticks each bed has
  been dark, as JSON
  (503 while partitioned)
- `GET /network-outage` — per-bed network-outage state: whether
  the link to the central station is down, when it returns, how
  many readings are buffered locally, and this stay's buffered /
  synced / dropped counts and undelivered alarms, plus the
  outage event history and the network-outage hook totals, as
  JSON (503 while partitioned)
- `GET /medication-stockout` — per-bed medication-stockout state:
  whether the pharmacy is out of a medication, which one, when
  the stock returns, and how far each vital has drifted for want
  of the drug, plus ward totals, the stockout event history, and
  the medication-stockout hook totals, as JSON
  (503 while partitioned)
- `GET /pump-failure` — per-bed infusion-pump-failure state:
  whether each pump is down, which infusion it was delivering,
  when it is running again, and how far each vital has drifted
  for want of the infusion, plus ward totals, the pump-failure
  event history, and the pump-failure hook totals, as JSON
  (503 while partitioned)
- `GET /lab-delay` — per-bed lab-result state: every ordered
  result, when it was due, when it is now expected to land,
  when it landed, how much it has been delayed, and when its
  overdue alarm raised and cleared, plus ward totals — how many
  beds are waiting, how many have a result past due, and how
  many results have landed, been delayed, and gone overdue —
  plus the lab-delay event history and the lab-delay hook
  totals, plus the lab-overdue event history and the
  lab-overdue hook totals, as JSON (503 while partitioned)
- `GET /ventilator-failure` — per-bed ventilator-failure state:
  whether the patient is on a ventilator, whether the
  ventilator is down, when it is running again, and how far
  each vital has drifted for want of ventilatory support, plus
  ward totals — how many beds have a patient on a ventilator,
  how many ventilators are down, how many beds are drifting,
  and the largest drift per vital — as JSON
  (503 while partitioned)
- `GET /dialysis-failure` — per-bed dialysis-failure state:
  whether the patient is on dialysis, whether the machine
  is down, when it is running again, and how far each vital
  has drifted for want of renal replacement, plus ward
  totals — how many beds have a patient on dialysis, how
  many machines are down, how many beds are drifting, and
  the largest drift per vital — as JSON
  (503 while partitioned)
- `GET /cardiac-arrest` — per-bed cardiac-arrest state:
  whether the patient is in arrest, when the arrest ends,
  and how far each vital has drifted for want of a beating
  heart, plus ward totals — how many beds have a patient in
  arrest, how many beds are drifting, and the largest drift
  per vital — plus the arrest event history and the
  cardiac-arrest hook totals, as JSON
  (503 while partitioned)
- `GET /anaphylaxis` — per-bed anaphylaxis state:
  whether the patient is reacting, when the reaction ends,
  and how far each vital has drifted for want of treatment,
  plus ward totals — how many beds have a patient reacting,
  how many beds are drifting, and the largest drift per
  vital — as JSON
  (503 while partitioned)
- `GET /hemorrhage` — per-bed hemorrhage state:
  whether the patient is bleeding, when the bleeding is
  controlled, and how far each vital has drifted for want
  of volume, plus ward totals — how many beds have a
  patient bleeding, how many beds are drifting, and the
  largest drift per vital — as JSON
  (503 while partitioned)
- `GET /cold-exposure` — per-bed cold-exposure state:
  whether the patient is exposed to the cold, when the
  patient is rewarmed, and how far each vital has drifted
  for want of warmth, plus ward totals — how many beds
  have a patient exposed, how many beds are drifting, and
  the largest drift per vital — plus the exposure event
  history and the cold-exposure hook totals, as JSON
  (503 while partitioned)
- `GET /heat-exposure` — per-bed heat-exposure state:
  whether the patient is exposed to the heat, when the
  patient is cooled, and how far each vital has drifted
  from the heat, plus ward totals — how many beds have a
  patient exposed, how many beds are drifting, and the
  largest drift per vital — plus the exposure event
  history and the heat-exposure hook totals, as JSON
  (503 while partitioned)
- `GET /smoke-inhalation` — per-bed smoke-inhalation
  state: whether the patient is breathing smoke, when the
  patient reaches clean air, and how far each vital has
  drifted from the smoke, plus ward totals — how many
  beds have a patient breathing smoke, how many beds are
  drifting, and the largest drift per vital — plus the
  inhalation event history and the smoke-inhalation hook
  totals, as JSON
  (503 while partitioned)
- `GET /opioid-overdose` — per-bed opioid-overdose
  state: whether the patient is overdosing, when the
  overdose is reversed, and how far each vital has
  drifted from the overdose, plus ward totals — how many
  beds have a patient overdosing, how many beds are
  drifting, and the largest drift per vital — plus the
  overdose event history and the opioid-overdose hook
  totals, as JSON
  (503 while partitioned)
- `GET /pulmonary-embolism` — per-bed
  pulmonary-embolism state: whether the patient is
  embolising, when the embolism is treated, and how far
  each vital has drifted from the embolism, plus ward
  totals — how many beds have a patient embolising, how
  many beds are drifting, and the largest drift per
  vital — plus the embolism event history and the
  pulmonary-embolism hook totals, as JSON
  (503 while partitioned)
- `GET /stroke` — per-bed stroke state: whether the
  patient is having a stroke, when the stroke is
  treated, and how far each vital has drifted from
  the stroke, plus ward totals — how many beds have a
  patient having a stroke, how many beds are
  drifting, and the largest drift per vital — plus the
  stroke event history and the stroke hook totals, as
  JSON (503 while partitioned)
- `GET /hypoglycemia` — per-bed hypoglycemia state:
  whether the patient is hypoglycemic, when glucose
  is given, and how far each vital has drifted from
  the hypoglycemia, plus ward totals — how many beds
  have a hypoglycemic patient, how many beds are
  drifting, and the largest drift per vital — plus the
  hypoglycemia event history and the hypoglycemia
  hook totals, as JSON (503 while partitioned)
- `GET /hyperkalemia` — per-bed hyperkalemia state:
  whether the patient is hyperkalemic, when potassium
  treatment ends the window, and how far each vital
  has drifted from the hyperkalemia, plus ward totals
  — how many beds have a hyperkalemic patient, how
  many beds are drifting, and the largest drift per
  vital — plus the hyperkalemia event history and
  the hyperkalemia hook totals, as JSON
  (503 while partitioned)
- `GET /status-epilepticus` — per-bed
  status-epilepticus state: whether the patient is
  seizing, when stopping the seizure ends the window,
  and how far each vital has drifted from the status
  epilepticus, plus ward totals — how many beds have
  a seizing patient, how many beds are drifting, and
  the largest drift per vital — plus the
  status-epilepticus event history and the
  status-epilepticus hook totals, as JSON
  (503 while partitioned)
- `GET /diabetic-ketoacidosis` — per-bed
  diabetic-ketoacidosis state: whether the patient is
  in ketoacidosis, when closing the anion gap ends
  the window, and how far each vital has drifted from
  the ketoacidosis, plus ward totals — how many beds
  have a patient in ketoacidosis, how many beds are
  drifting, and the largest drift per vital — plus the
  diabetic-ketoacidosis event history and the
  diabetic-ketoacidosis hook totals, as JSON
  (503 while partitioned)
- `GET /thyroid-storm` — per-bed thyroid-storm
  state: whether the patient is in thyroid storm,
  when bringing the storm under control ends the
  window, and how far each vital has drifted from
  the storm, plus ward totals — how many beds have a
  patient in thyroid storm, how many beds are
  drifting, and the largest drift per vital — plus
  the thyroid-storm event history and the
  thyroid-storm hook totals, as JSON
  (503 while partitioned)
- `GET /malignant-hyperthermia` — per-bed
  malignant-hyperthermia state: whether the patient
  is in malignant hyperthermia, when dantrolene and
  cooling end the window, and how far each vital has
  drifted from the crisis, plus ward totals — how
  many beds have a patient in malignant
  hyperthermia, how many beds are drifting, and the
  largest drift per vital — plus the
  malignant-hyperthermia event history and the
  malignant-hyperthermia hook totals, as JSON
  (503 while partitioned)
- `GET /tension-pneumothorax` — per-bed
  tension-pneumothorax state: whether the patient
  has a tension pneumothorax, when needle
  decompression and chest drainage end the window,
  and how far each vital has drifted from the
  tension, plus ward totals — how many beds have a
  patient with a tension pneumothorax, how many
  beds are drifting, and the
  largest drift per vital — plus the
  tension-pneumothorax event history and the
  tension-pneumothorax hook totals, as JSON
  (503 while partitioned)
- `GET /adrenal-crisis` — per-bed
  adrenal-crisis state: whether the patient
  is in adrenal crisis, when stress-dose
  hydrocortisone and fluids end the window,
  and how far each vital has drifted from the
  crisis, plus ward totals — how many beds have a
  patient in adrenal crisis, how many
  beds are drifting, and the
  largest drift per vital — plus the
  adrenal-crisis event history and the
  adrenal-crisis hook totals, as JSON
  (503 while partitioned)
- `GET /cardiogenic-shock` — per-bed
  cardiogenic-shock state: whether the patient
  is in cardiogenic shock, when inotrope support
  and reperfusion end the window,
  and how far each vital has drifted from the
  shock, plus ward totals — how many beds have a
  patient in cardiogenic shock, how many
  beds are drifting, and the
  largest drift per vital — plus the
  cardiogenic-shock event history and the
  cardiogenic-shock hook totals, as JSON
  (503 while partitioned)
- `GET /pericardial-tamponade` — per-bed
  pericardial-tamponade state: whether the
  patient is in pericardial tamponade, when
  pericardiocentesis ends the window,
  and how far each vital has drifted from the
  tamponade, plus ward totals — how many beds
  have a patient in pericardial tamponade, how
  many beds are drifting, and the
  largest drift per vital — as JSON
  (503 while partitioned)
- `GET /asthma-exacerbation` — per-bed
  asthma-exacerbation state: whether the
  patient is in a severe asthma exacerbation,
  when bronchodilators and steroids end the
  window, and how far each vital has drifted
  from the exacerbation, plus ward totals — how
  many beds have a patient in an asthma
  exacerbation, how many beds are drifting, and
  the largest drift per vital — as JSON
  (503 while partitioned)
- `GET /serotonin-syndrome` — per-bed
  serotonin-syndrome state: whether the
  patient is in a severe serotonin syndrome,
  when benzodiazepines and cooling end the
  window, and how far each vital has drifted
  from the syndrome, plus ward totals — how
  many beds have a patient in a serotonin
  syndrome, how many beds are drifting, and
  the largest drift per vital — as JSON
  (503 while partitioned)
- `GET /myocardial-infarction` — per-bed
  myocardial-infarction state: whether the
  patient is having a myocardial infarction,
  when reperfusion therapy ends the
  window, and how far each vital has drifted
  from the infarction, plus ward totals — how
  many beds have a patient having a myocardial
  infarction, how many beds are drifting, and
  the largest drift per vital — as JSON
  (503 while partitioned)
- `GET /aortic-dissection` — per-bed
  aortic-dissection state: whether the patient
  is having an aortic dissection, when impulse
  control and repair end the window, and how far
  each vital has drifted from the dissection,
  plus ward totals — how many beds have a
  patient having an aortic dissection, how many
  beds are drifting, and the largest drift per
  vital — as JSON (503 while partitioned)
- `GET /carbon-monoxide-poisoning` — per-bed
  carbon-monoxide-poisoning state: whether the
  patient is being poisoned, when removal from
  the source and high-flow oxygen end the
  window, and how far each vital has drifted
  from the poisoning, plus ward totals — how
  many beds have a patient being poisoned, how
  many beds are drifting, and the largest drift
  per vital — as JSON (503 while partitioned)
- `GET /bacterial-meningitis` — per-bed
  bacterial-meningitis state: whether the patient
  has meningitis, when antibiotics and supportive
  care end the window, and how far each vital has
  drifted from the meningitis, plus ward totals —
  how many beds have a patient with meningitis,
  how many beds are drifting, and the largest
  drift per vital — as JSON (503 while
  partitioned)
- `GET /acute-pancreatitis` — per-bed
  acute-pancreatitis state: whether the patient
  has pancreatitis, when fluids, analgesia and supportive
  care end the window, and how far each vital has
  drifted from the pancreatitis, plus ward totals —
  how many beds have a patient with pancreatitis,
  how many beds are drifting, and the largest
  drift per vital — as JSON (503 while
  partitioned)
- `GET /acute-cholecystitis` — per-bed
  acute-cholecystitis state: whether the patient
  has cholecystitis, when antibiotics, fluids
  and supportive care end the window, and how far each vital has
  drifted from the cholecystitis, plus ward totals —
  how many beds have a patient with cholecystitis,
  how many beds are drifting, and the largest
  drift per vital — as JSON (503 while
  partitioned)
- `GET /acute-appendicitis` — per-bed
  acute-appendicitis state: whether the patient
  has appendicitis, when antibiotics, fluids
  and surgical care end the window, and how far each vital has
  drifted from the appendicitis, plus ward totals —
  how many beds have a patient with appendicitis,
  how many beds are drifting, and the largest
  drift per vital — as JSON (503 while
  partitioned)
- `GET /acute-diverticulitis` — per-bed
  acute-diverticulitis state: whether the patient
  has diverticulitis, when antibiotics, fluids
  and bowel rest end the window, and how far each
  vital has drifted from the diverticulitis, plus
  ward totals — how many beds have a patient
  with diverticulitis, how many beds are
  drifting, and the largest drift per vital — as
  JSON (503 while partitioned)
- `GET /pyelonephritis` — per-bed
  pyelonephritis state: whether the patient has
  pyelonephritis, when antibiotics and fluids
  end the window, and how far each vital has
  drifted from the pyelonephritis, plus ward
  totals — how many beds have a patient with
  pyelonephritis, how many beds are drifting,
  and the largest drift per vital — as JSON
  (503 while partitioned)
- `GET /acute-pneumonia` — per-bed
  acute-pneumonia state: whether the patient has
  acute pneumonia, when antibiotics and oxygen
  end the window, and how far each vital has
  drifted from the acute pneumonia, plus ward
  totals — how many beds have a patient with
  acute pneumonia, how many beds are drifting,
  and the largest drift per vital — as JSON
  (503 while partitioned)
- `GET /copd-exacerbation` — per-bed
  COPD-exacerbation state: whether the patient is
  having a COPD exacerbation, when
  bronchodilators, steroids, and controlled
  oxygen end the window, and how far each vital
  has drifted from the COPD exacerbation, plus
  ward totals — how many beds have a patient
  having a COPD exacerbation, how many beds are
  drifting, and the largest drift per vital — as
  JSON (503 while partitioned)
- `GET /acute-heart-failure` — per-bed
  acute-heart-failure state: whether the patient is
  in acute heart failure, when
  diuretics, vasodilators, and oxygen end the window, and how far each vital
  has drifted from the acute heart failure, plus
  ward totals — how many beds have a patient
  in acute heart failure, how many beds are
  drifting, and the largest drift per vital — as
  JSON (503 while partitioned)
- `GET /alcohol-withdrawal` — per-bed
  alcohol-withdrawal state: whether the patient is
  in alcohol withdrawal, when
  benzodiazepines and supportive care end the window, and how far each vital
  has drifted from the alcohol withdrawal, plus
  ward totals — how many beds have a patient
  in alcohol withdrawal, how many beds are
  drifting, and the largest drift per vital — as
  JSON (503 while partitioned)
- `GET /bowel-obstruction` — per-bed
  bowel-obstruction state: whether the patient has
  a bowel obstruction, when
  nasogastric decompression, IV fluids, and surgery end the window, and how far each vital
  has drifted from the bowel obstruction, plus
  ward totals — how many beds have a patient
  with a bowel obstruction, how many beds are
  drifting, and the largest drift per vital — as
  JSON (503 while partitioned)
- `GET /acute-kidney-injury` — per-bed
  acute-kidney-injury state: whether the patient
  has acute kidney injury, when fluids, stopping
  nephrotoxic drugs, and treating the cause end
  the window, and how far each vital has drifted
  from the acute kidney injury, plus ward totals
  — how many beds have a patient with acute
  kidney injury, how many beds are drifting, and
  the largest drift per vital — as JSON (503
  while partitioned)
- `GET /acute-liver-failure` — per-bed
  acute_liver_failure state: whether the patient
  has acute_liver_failure, when liver support,
  correcting electrolytes, and treating the cause end
  the window, and how far each vital has drifted
  from the acute_liver_failure, plus ward totals
  — how many beds have a patient with
  acute_liver_failure, how many beds are drifting, and
  the largest drift per vital — as JSON (503
  while partitioned)
- `GET /necrotizing-fasciitis` — per-bed
  necrotizing_fasciitis state: whether the patient
  has necrotizing_fasciitis, when urgent surgical debridement,
  broad-spectrum antibiotics, and fluids end
  the window, and how far each vital has drifted
  from the necrotizing_fasciitis, plus ward totals
  — how many beds have a patient with
  necrotizing_fasciitis, how many beds are drifting, and
  the largest drift per vital — as JSON (503
  while partitioned)
- `GET /toxic-shock-syndrome` — per-bed
  toxic_shock_syndrome state: whether the patient
  has toxic_shock_syndrome, when source control and clindamycin,
  antibiotics, fluids, and vasopressors end
  the window, and how far each vital has drifted
  from the toxic_shock_syndrome, plus ward totals
  — how many beds have a patient with
  toxic_shock_syndrome, how many beds are drifting, and
  the largest drift per vital — as JSON (503
  while partitioned)
- `GET /myxedema-coma` — per-bed
  myxedema_coma state: whether the patient
  has myxedema_coma, when levothyroxine,
  hydrocortisone, passive rewarming, and
  ventilatory support end the window, and
  how far each vital has drifted from the
  myxedema_coma, plus ward totals — how many
  beds have a patient with myxedema_coma,
  how many beds are drifting, and the
  largest drift per vital — as JSON (503
  while partitioned)
- `GET /acute-respiratory-distress-syndrome` — per-bed
  acute_respiratory_distress_syndrome state: whether the
  patient has acute_respiratory_distress_syndrome,
  when lung-protective ventilation, PEEP,
  prone positioning, and treating the
  underlying cause end the window, and how
  far each vital has drifted from the
  acute_respiratory_distress_syndrome, plus ward
  totals — how many beds have a patient
  with acute_respiratory_distress_syndrome, how
  many beds are drifting, and the largest
  drift per vital — as JSON (503 while
  partitioned)
- `GET /hypertensive-emergency` — per-bed
  hypertensive_emergency state: whether the
  patient has hypertensive_emergency,
  when a controlled IV antihypertensive
  infusion, arterial-line monitoring, and
  treating the underlying cause end the
  window, and how far each vital has
  drifted from the hypertensive_emergency,
  plus ward totals — how many beds have a
  patient with hypertensive_emergency, how
  many beds are drifting, and the largest
  drift per vital — as JSON (503 while
  partitioned)
- `GET /neuroleptic-malignant-syndrome` —
  per-bed neuroleptic_malignant_syndrome
  state: whether the patient has
  neuroleptic_malignant_syndrome, when
  stopping the dopamine antagonist,
  benzodiazepines, active cooling, and
  supportive care end the window, and how
  far each vital has drifted from the
  neuroleptic_malignant_syndrome, plus
  ward totals — how many beds have a
  patient with
  neuroleptic_malignant_syndrome, how
  many beds are drifting, and the largest
  drift per vital — as JSON (503 while
  partitioned)
- `GET /acute-mesenteric-ischemia` —
  per-bed acute_mesenteric_ischemia
  state: whether the patient has
  acute_mesenteric_ischemia, when
  anticoagulation, IV fluids,
  broad-spectrum antibiotics, and urgent
  revascularisation end the window, and
  how far each vital has drifted from
  the acute_mesenteric_ischemia, plus
  ward totals — how many beds have a
  patient with
  acute_mesenteric_ischemia, how many
  beds are drifting, and the largest
  drift per vital — as JSON (503 while
  partitioned)
- `GET /acute-cholangitis` —
  per-bed acute_cholangitis
  state: whether the patient has
  acute_cholangitis, when
  IV fluids,
  broad-spectrum antibiotics, and
  urgent biliary drainage end the window, and
  how far each vital has drifted from
  the acute_cholangitis, plus
  ward totals — how many beds have a
  patient with
  acute_cholangitis, how many
  beds are drifting, and the largest
  drift per vital — as JSON (503 while
  partitioned)
- `GET /hemolytic-transfusion-reaction` —
  per-bed hemolytic_transfusion_reaction
  state: whether the patient has
  hemolytic_transfusion_reaction, when
  stopping the transfusion,
  IV fluids, and
  supportive care end the window, and
  how far each vital has drifted from
  the hemolytic_transfusion_reaction, plus
  ward totals — how many beds have a
  patient with
  hemolytic_transfusion_reaction, how many
  beds are drifting, and the largest
  drift per vital — as JSON (503 while
  partitioned)
- `GET /rhabdomyolysis` — per-bed
  rhabdomyolysis state: whether the patient
  has rhabdomyolysis, when aggressive IV fluids,
  correcting electrolytes, and treating the cause end
  the window, and how far each vital has drifted
  from the rhabdomyolysis, plus ward totals
  — how many beds have a patient with
  rhabdomyolysis, how many beds are drifting, and
  the largest drift per vital — as JSON (503
  while partitioned)
- `GET /partition` — whether the ward is cut off from the
  server right now, the partition event history, and the
  partition-hook totals, as JSON
  (503 while partitioned)
- `GET /dropout` — which beds' monitors are offline right
  now, the dropout event history, and the dropout-hook
  totals, as JSON
  (503 while partitioned)
- `GET /stale` — per-bed stale-reading state: whether each
  bed's monitor is frozen on its last reading right now and
  when it resumes live readings, which beds are frozen, plus
  the stale event history and the stale-hook totals, as JSON
  (503 while partitioned)
- `GET /alarm-storm` — whether the ward is inside an alarm
  storm right now, how many alarms are inside the trailing
  window, the acknowledgement totals (how many storms there
  have been, how many are acknowledged and how many are not,
  and the mean and longest time from a storm's start to its
  last ack, broken down by shift — how many storms the day
  shift acknowledged and how many the night shift did, with
  the mean and longest time to ack for each) and the per-storm records, each with the
  per-bed acknowledgement times (how many of each bed's
  storm alarms were acked and how long that bed took from
  the storm's start, with the shift on duty when that bed's
  last ack landed and how many nurses it had, so a storm
  that straddles a shift change shows which shift cleared
  which bed), the per-bed acknowledgement totals
  across storms (how many storms each bed raised in, how
  many of its storm alarms were raised, acked, and are
  still pending, and the mean and longest time it took to
  clear a storm's alarms), and the same totals split by
  bed and shift (one list per shift, so a bed slow on
  nights but fine on days shows up only under night —
  and a filtered summary carries only the shift it names,
  so `GET /alarm-storm?shift=night` reports only the
  night list),
  the slowest-bed alert threshold, the effective
  threshold for each shift (a shift's own per-shift
  threshold where one is set, else the ward-wide one),
  the effective threshold for each bed (a bed's own
  per-bed threshold where one is set, else the ward-wide
  one), and the effective threshold for each bed on each
  shift (a bed's own per-bed-per-shift threshold for that
  shift where one is set, else its per-bed threshold,
  else that shift's per-shift threshold, else the
  ward-wide one), and a filtered summary narrows those
  maps to the bed or shift it names, so
  `GET /alarm-storm?bed=N&shift=night` reports only that
  bed's resolved threshold on that shift,
  and the beds whose mean time to ack across the storms
  they fully cleared is above it — each bed newly crossing
  it also fires an `alarm_storm_slowest_bed` hook event in
  the tick it crosses, and each bed whose mean drops back
  below it fires an `alarm_storm_slowest_bed_cleared` hook
  event in the tick it recovers, with the same payload
  shape — and the per-bed history of those slowest-bed
  alert episodes, grouped per bed, each with when the bed
  crossed, its mean and longest time then, the threshold,
  and when it cleared (null while still open) — and the
  slowest-bed alerts split by shift, one list per shift,
  each bed on each shift judged against its own threshold
  — its per-bed-per-shift threshold for that shift where
  one is set, else its per-bed threshold, else that
  shift's, else the ward-wide one — so
  a bed that is slow on nights but fine on days alerts only
  under night, with its mean and longest time on that shift
  and how many storms it cleared there — each bed newly
  crossing the threshold on a shift also fires an
  `alarm_storm_slowest_bed_by_shift` hook event in the tick
  it crosses, naming the shift, and each bed whose mean on
  a shift drops back below it fires an
  `alarm_storm_slowest_bed_by_shift_cleared` hook event in
  the tick it recovers on that shift, with the same payload
  shape — and the same
  slowest-bed alert episodes split by shift, one list per
  shift, each with the bed, when it crossed, its mean and
  longest time on that shift then, and when it cleared
  there (null while still open) — the storm event history,
  and the alarm-storm-hook totals, as JSON
  (503 while partitioned)
  `GET /alarm-storm?bed=N` returns the same summary for
  one bed only — the storms that bed raised in, each with
  only that bed's acknowledgement times, the
  acknowledgement totals over those storms, that bed's
  per-bed totals, slowest-bed alerts, alert history, and
  episode counts, and only the events naming that bed
  (400 for a non-integer bed, 404 for a bed the ward does
  not have, 503 while partitioned). A bed that raised in
  no storm gets empty storms, totals, alerts, history, and
  events. The threshold maps carry only that bed: its
  per-bed threshold and its per-bed-per-shift thresholds
  for both shifts. The hook totals stay ward-wide: hook deliveries
  are not per bed. Snapshots, WebSocket frames, and the run
  summary keep the whole-ward summary — a per-bed filter
  there would hide the ward the snapshot is about.
  `GET /alarm-storm?shift=night` returns the same summary
  for one shift only — the storms with a bed whose last
  ack landed on that shift, each with only the beds that
  shift cleared, the acknowledgement totals over those
  storms, that shift's per-bed totals, the
  acknowledgement totals by shift carrying only that
  shift, slowest-bed alerts,
  alert history, and episode counts, and only the events
  naming that shift (400 for a shift that is not day or
  night, 503 while partitioned). A shift with no ack on it yet gets empty
  storms, totals, alerts, history, and events — except
  that a storm still open belongs to the shift on duty
  now, even before any of its alarms has been acked, so
  it shows as active there with empty beds until a bed's
  alarms are acked. The threshold maps carry only that
  shift: its per-shift threshold and every bed's
  per-bed-per-shift threshold on that shift. The by-shift
  slowest-bed alert lists carry only that shift too: its
  alerts, alert history, and episode count, not the other
  shift's. The hook totals stay ward-wide: hook
  deliveries are not per bed or per shift. Snapshots,
  WebSocket frames, and the run summary keep the
  whole-ward summary — a per-shift filter there would hide
  the ward the snapshot is about.
  `GET /alarm-storm?bed=N&shift=night` returns the same
  summary for one bed on one shift only — the storms that
  bed raised in with its last ack landing on that shift,
  each with only that bed's acknowledgement times, the
  acknowledgement totals over those storms, that bed's
  per-bed totals on that shift, slowest-bed alerts,
  alert history, and episode counts, and only the events
  naming both the bed and the shift (400 for a
  non-integer bed or a shift that is not day or night,
  404 for a bed the ward does not have, 503 while
  partitioned). A bed that raised in no storm on that
  shift gets empty storms, totals, alerts, history, and
  events — except that a storm still open belongs to the
  shift on duty now, even before any of its alarms has
  been acked, so it shows as active there with empty beds
  until that bed's alarms are acked. The threshold maps
  carry only that bed on that shift: its resolved
  per-bed-per-shift threshold, its per-bed threshold, and
  that shift's threshold. The by-shift slowest-bed alert
  lists carry only that shift too: that bed's alerts,
  alert history, and episode count on that shift, not the
  other shift's. The hook totals stay
  ward-wide: hook deliveries are not per bed or per shift.
  Snapshots, WebSocket frames, and the run summary keep
  the whole-ward summary — a per-bed-per-shift filter
  there would hide the ward the snapshot is about.

A reading looks like:

```json
{"bed": 2, "seq": 31, "t": 30.0, "profile": "tachycardic", "acuity": 2,
 "heart_rate": 108.4, "spo2": 96.2, "systolic": 128.0,
 "diastolic": 82.0, "temperature": 36.9, "resp_rate": 17.5,
 "alarms": [], "stale": false, "online": true}
```

Offline beds appear as `{"bed": 2, "online": false, "t": 30.0}`.
Beds not yet admitted by a scenario timeline appear the same way,
with an extra `"admitted": false`. While a partition is active,
`/snapshot` and `/stream` return 503.

## WebSocket endpoint

`GET /ws` with a standard WebSocket upgrade (`Upgrade: websocket`,
`Sec-WebSocket-Key`) returns `101 Switching Protocols` and then
streams one JSON text frame per tick at the ward rate:

```json
{"t": 30.0, "beds": [...], "alarms": {"t": 30.0, "beds": [...], "total_raised": 3, "rate_per_min": 1.2}, "staffing": {"t": 30.0, "shift": "day", "on_shift": {"nurse": 3, "doctor": 1, "tech": 1}, "patients_per_nurse": 4.0, "adequate": true, "alarms": {"raised": 3, "acked": 3, "pending": 0, "mean_time_to_ack_s": 30.0}, "checks": {"performed": 12, "delayed": 0}}}
```

Each frame carries the same snapshot as `/snapshot` plus the alarm
summary from `/alarms`, the staffing summary from `/staffing`, the
medication summary from `/meds`, the triage summary from
`/triage`, the live arrivals view from `/arrivals`, the
discharge summary from `/discharge`, the discharge-readiness
summary from `/discharge-readiness`, the discharge-priority
summary from `/discharge-priority`, the early-warning
summary from `/news2`, and the sensor-drift summary from
`/sensor-drift`, the bed-blocker summary from
`/bed-blocker`, and the oxygen-outage summary from
`/oxygen-outage`, the power-outage summary from
`/power-outage`, the network-outage summary from
`/network-outage`, and the medication-stockout summary from
`/medication-stockout`, and the pump-failure summary from
`/pump-failure`, and the lab-delay summary from `/lab-delay`,
and the ventilator-failure summary from `/ventilator-failure`,
and the dialysis-failure summary from `/dialysis-failure`,
and the cardiac-arrest summary from `/cardiac-arrest`,
and the anaphylaxis summary from `/anaphylaxis`,
and the hemorrhage summary from `/hemorrhage`,
and the cold-exposure summary from `/cold-exposure`,
and the heat-exposure summary from `/heat-exposure`,
and the smoke-inhalation summary from `/smoke-inhalation`,
and the opioid-overdose summary from `/opioid-overdose`,
and the pulmonary-embolism summary from
`/pulmonary-embolism`, and the stroke summary from
`/stroke`, and the hypoglycemia summary from
`/hypoglycemia`, and the hyperkalemia summary from
`/hyperkalemia`, and the status-epilepticus summary
from `/status-epilepticus`, and the
diabetic-ketoacidosis summary from
`/diabetic-ketoacidosis`, the thyroid-storm
summary from `/thyroid-storm`, and the
hemolytic-transfusion-reaction
summary from
`/hemolytic-transfusion-reaction`, and the
malignant-hyperthermia summary from
`/malignant-hyperthermia`, the tension-pneumothorax
summary from `/tension-pneumothorax`, the
adrenal-crisis summary from `/adrenal-crisis`, the
cardiogenic-shock summary from
`/cardiogenic-shock`, the
pericardial-tamponade summary from
`/pericardial-tamponade`, the
asthma-exacerbation summary from
`/asthma-exacerbation`, the
serotonin-syndrome summary from
`/serotonin-syndrome`, the
myocardial-infarction summary from
`/myocardial-infarction`, the
aortic-dissection summary from
`/aortic-dissection`, the
carbon-monoxide-poisoning summary from
`/carbon-monoxide-poisoning`, the
bacterial-meningitis summary from
`/bacterial-meningitis`, the
acute-pancreatitis summary from
`/acute-pancreatitis`, the
acute-cholecystitis summary from
`/acute-cholecystitis`, the
acute-appendicitis summary from
`/acute-appendicitis`, the
acute-diverticulitis summary from
`/acute-diverticulitis`, the
pyelonephritis summary from
`/pyelonephritis`, the
acute-pneumonia summary from
`/acute-pneumonia`, the
COPD-exacerbation summary from
`/copd-exacerbation`, the
acute-heart-failure summary from
`/acute-heart-failure`, the
alcohol-withdrawal summary from
`/alcohol-withdrawal`, the
bowel-obstruction summary from
`/bowel-obstruction`, the
acute-kidney-injury summary from
`/acute-kidney-injury`, the
rhabdomyolysis summary from
`/rhabdomyolysis`, the
acute-liver-failure summary from
`/acute-liver-failure`, the
necrotizing-fasciitis summary from
`/necrotizing-fasciitis`, the
toxic-shock-syndrome summary from
`/toxic-shock-syndrome`,
the
myxedema-coma summary from
`/myxedema-coma`,
the acute-respiratory-distress-syndrome
summary from
`/acute-respiratory-distress-syndrome`,
the hypertensive-emergency
summary from
`/hypertensive-emergency`,
the neuroleptic-malignant-syndrome
summary from
`/neuroleptic-malignant-syndrome`,
the acute-mesenteric-ischemia
summary from
`/acute-mesenteric-ischemia`,
the acute-cholangitis
summary from
`/acute-cholangitis`,
and the partition summary from `/partition`,
and the stale summary from `/stale`,
and the alarm-storm summary from `/alarm-storm`,
so a client gets bed occupancy, vitals, alarms, staffing,
medication, and the intake queue in one message. Ping frames are answered with pong, close frames
are echoed and the connection is then closed; text frames from the
client are accepted and ignored — the ward pushes ticks, it takes no
input. While a partition is active the upgrade is refused with 503,
like the other live endpoints. Pure stdlib: the framing is a minimal
hand-rolled RFC 6455 implementation in `ward/websocket.py`.

## Alarm history and rates

Every time a bed's vitals cross out of (or back into) a normal band, the
monitor records an alarm event:

```json
{"alarm": "tachycardia", "raised_t": 31.0, "cleared_t": 47.0}
```

`GET /alarms` returns, per bed, the alarms currently active, the full
history (capped at the last 1000 events per bed; the total count keeps
counting past the cap), the total number of alarms raised, and the alarm
rate — alarms raised per minute over a trailing 60-second window. The
ward totals are the sums across beds. A stale reading repeats the
previous alarms, so it records nothing; while a monitor is offline its
alarms are neither raised nor cleared, and transitions are recorded
against the last reading it emitted when it comes back.

## Scenario format

```json
{
  "beds": 12,
  "rate_hz": 1.0,
  "host": "127.0.0.1",
  "port": 8080,
  "patients": [{"bed": 0, "profile": "stable"}],
  "chaos": [
    {"type": "dropout", "bed": 2, "at": 30, "duration": 10},
    {"type": "stale", "bed": 5, "at": 45, "duration": 15},
    {"type": "alarm_storm", "beds": [0, 1, 2], "at": 60, "duration": 20},
    {"type": "partition", "at": 90, "duration": 15}
  ]
}
```

Patient profiles: `stable`, `tachycardic`, `hypoxic`, `febrile`.
Beds without a named profile cycle through a default mix.

## Patient acuity

Each patient also has an acuity, 1 (critical) to 4 (low/stable), on a
triage-like scale, set per patient in the scenario:

```json
{"bed": 0, "profile": "tachycardic", "acuity": 1}
```

Acuity changes how a patient's vitals behave. A critical patient
swings twice as hard per tick and wanders 35% further from the
profile midpoint, so they cross alarm bands more often; a low-acuity
patient is steadier and stays closer to the middle. Level 3 is the
neutral default and reproduces exactly the old profile behaviour, so
scenarios that do not set acuity are unchanged. Acuity 2 sits in
between (1.5x volatility, 15% wider). The widened ranges are clamped
inside a plausible envelope, so no acuity level can push a vital
somewhere a real monitor would never show. The reading and the
`/alarms` summary both carry the bed's acuity, so a client can tell a
quiet stable patient from a quiet critical one. See
`scenarios/acuity.json` for a ward with one patient at each level: over
a seeded 600-tick run the acuity-1 hypoxic patient raised 61 alarms
against 16 for the acuity-4 one.

Chaos types:

- `dropout` — a monitor goes offline for `duration` seconds; its bed
  stops appearing in the stream.
- `stale` — a monitor freezes on its last reading (flagged `"stale": true`); see Stale hooks below for the webhook hooks that fire when one freezes and thaws.
- `alarm_storm` — vitals on the target beds are dragged out of their
  normal bands, so every bed raises alarms.
- `partition` — the ward is cut off from the server; endpoints return 503.
- `discharge` — the target beds' patients are discharged at `at`
  (instant, so `duration` is ignored and may be omitted); see
  Bed turnover below.
- `stockout` — the pharmacy runs out of a medication for `duration`
  seconds; needs `"med"`. Doses of that medication that fall due on
  the target beds while the stockout is active are skipped, recorded
  with status `stockout` in the dose history, counted in the
  medication metrics, and flagged with a `missed_dose` alarm; see
  Pharmacy stockouts below. Without `bed`/`beds` it applies to every
  bed that has the medication prescribed.
- `sensor_drift` — a bed's sensor slowly miscalibrates for `duration`
  seconds; needs `"drift"`, a map of vital to drift rate per second
  (for example `{"spo2": -0.15, "heart_rate": 0.5}`). While the event
  is active the bias grows by `rate * dt` every tick, so the reported
  reading creeps away from the patient's true vitals instead of
  jumping — a ramp, not a step. The bias stays once the event ends
  (a drifted sensor does not heal itself) and is cleared only when a
  new patient is admitted to the bed; see Slow sensor drift below.
- `staff_shortage` — staff call in sick for `duration` seconds;
  needs `"shortage"`, a map of staff role to how many of that
  role are lost (for example `{"nurse": 1}`). While it is active
  the lost staff are off the effective roster, so the
  nurse-to-patient ratio rises and alarms take longer to
  acknowledge and vitals checks slip, exactly as a thin roster
  would; ward-wide, so `bed`/`beds` are ignored. Only lost
  nurses change the modelled care — a lost doctor or tech is
  recorded but slows nothing; see Staff shortage below.
- `bed_blocker` — a bed is out of use for `duration` seconds;
  needs `"reason"`, one of `"porter"`, `"isolation_clean"`, or
  `"equipment_fault"`. While it is active the bed cannot take a
  new admission and its patient cannot be discharged until the
  block clears; a discharge attempted while blocked is held and
  goes through the moment the block ends, with the wait recorded
  as a discharge delay; see Bed blocker below.
- `oxygen_outage` — the ward's oxygen supply fails for `duration`
  seconds; needs `"oxygen"`, a map with `"rate"` (SpO2 points lost
  per second, required), `"floor"` (the lowest SpO2 the outage can
  push a patient to, default 82.0), and `"recovery_rate"` (points
  regained per second once the supply returns, default the fall
  rate). While it is active a patient on oxygen really desaturates
  — the low_spo2 alarm, the NEWS2 score, trend alerts, and
  escalations all respond — while a patient not on oxygen is
  untouched, because the outage is a supply failure and only the
  patients the supply was feeding feel it; see Oxygen outage below.
- `power_outage` — the ward's mains power fails for `duration`
  seconds; needs `"power"`, a map with `"battery_s"` (seconds of
  battery backup before a monitor goes dark, required) and
  `"reboot_s"` (seconds a dark monitor takes to come back once
  power returns, default 0). While the battery holds the monitor
  keeps emitting readings, flagged `"on_battery"`; once it dies
  the monitor goes dark — no readings, alarms neither raise nor
  clear — until power returns and it has rebooted. The patient is
  untouched: their vitals keep walking, unseen; see Power outage
  below.
- `network_outage` — the ward's link to the central station /
  EHR fails for `duration` seconds; takes an optional
  `"network"` map with `"backlog_cap"` (how many readings a
  monitor buffers locally while down, per bed, default 300).
  While it is active the monitors keep taking readings —
  flagged `"delivered": false` and buffered in a per-bed
  backlog, the oldest dropping off when the cap fills — and
  alarms raised while down never reach the dashboard; on
  recovery the backlog syncs at once. See Network outage below.
- `medication_stockout` — the pharmacy runs out of a medication
  for `duration` seconds; needs `"medication"`, a map with
  `"med"` (the medication, required), `"drift"` (a map of vital
  to drift rate per second, required — for example
  `{"heart_rate": 0.5}`), and `"recovery_rate"` (how fast each
  vital's drift shrinks back per second once the stock returns,
  default the largest absolute drift rate). Doses of that
  medication that fall due while the stock is out are skipped,
  recorded with status `stockout`, and flagged with a
  `missed_dose` alarm, exactly like a plain `stockout` — and
  the patients who actually miss a dose drift: their true
  vitals move by the configured rates per second while the
  stock is out, so the alarms, the NEWS2 score, trend alerts,
  and escalations all respond. A patient with no dose due
  inside the window misses nothing and never drifts. Once the
  stock returns the drift recovers at `recovery_rate` per
  second. See Medication stockout below.
- `pump_failure` — a bedside infusion pump fails for `duration`
  seconds; needs `\"pump\"`, a map with `\"drift\"` (a map of
  vital to drift rate per second, required — for example
  `{\"heart_rate\": 0.5}`), and `\"recovery_rate\"` (how fast each
  vital's drift shrinks back per second once the pump is running
  again, default the largest absolute drift rate). While it is
  down the infusion it was delivering stops, so a patient with
  an infusion running drifts: their true vitals move by the
  configured rates per second, the alarms, the NEWS2 score,
  trend alerts, and escalations all respond, and a
  `pump_failure` alarm raises until the pump restarts. A bed
  with no infusion running has no pump to fail and is
  untouched. Once the pump restarts the drift recovers at
  `recovery_rate` per second. See Pump failure below.
- `lab_delay` — the lab is running slow for `duration`
  seconds; needs `\"lab\"`, a map with `\"name\"` (the lab
  result that comes back late, required) and `\"delay_s\"` (how
  many seconds late it lands, required). A result due inside
  the window lands `delay_s` seconds late instead of on time;
  while a result is past its due time and still not back, a
  `lab_overdue` alarm raises until it lands, and a result still
  pending is an outstanding order, so the patient is not
  discharge-ready until every result is back. A result due
  outside the window lands on time, one that has already landed
  cannot be delayed, and a bed with no result of that name
  ordered is untouched. See Lab-result delay below.
- `ventilator_failure` — a bedside ventilator fails for
  `duration` seconds; needs `"ventilator"`, a map with
  `"drift"` (a map of vital to drift rate per second,
  required — for example `{"spo2": -0.25, "resp_rate": 0.3}`),
  and `"recovery_rate"` (how fast each vital's drift shrinks
  back per second once the ventilator is running again, default
  the largest absolute drift rate). While it is down the patient
  on that bed loses ventilatory support and drifts: their true
  vitals move by the configured rates per second, the alarms,
  the NEWS2 score, trend alerts, and escalations all respond,
  and a `ventilator_failure` alarm raises until the ventilator
  restarts. A bed with no ventilator has no ventilator to fail
  and is untouched. Once the ventilator is running again the
  drift recovers at `recovery_rate` per second. See Ventilator
  failure below.
- `dialysis_failure` — a bedside dialysis machine fails for
  `duration` seconds; needs `"dialysis"`, a map with
  `"drift"` (a map of vital to drift rate per second,
  required — for example `{"heart_rate": 0.5, "systolic": 0.4}`),
  and `"recovery_rate"` (how fast each vital's drift shrinks
  back per second once the machine is running again, default
  the largest absolute drift rate). While it is down the patient
  on that bed loses renal replacement and drifts: their true
  vitals move by the configured rates per second, the alarms,
  the NEWS2 score, trend alerts, and escalations all respond,
  and a `dialysis_failure` alarm raises until the machine
  restarts. A bed not on dialysis has no machine to fail
  and is untouched. Once the machine is running again the
  drift recovers at `recovery_rate` per second. See Dialysis
  failure below.
- `cardiac_arrest` — a patient's heart stops beating
  effectively for `duration` seconds; needs
  `"cardiac_arrest"`, a map with `"drift"` (a map of vital
  to drift rate per second, required — for example
  `{"heart_rate": -1.0, "spo2": -0.25, "resp_rate": -0.3}`),
  and `"recovery_rate"` (how fast each vital's drift shrinks
  back per second once the arrest is over, default the
  largest absolute drift rate). While the arrest runs the
  patient drifts: their true vitals move by the configured
  rates per second, the alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and a
  `cardiac_arrest` alarm raises until the arrest ends. Any
  patient can arrest — there is no device to be on, so no
  bed is exempt — and which patient is affected is the
  event's target beds. Once the arrest is over the drift
  recovers at `recovery_rate` per second, the return of
  spontaneous circulation. See Cardiac arrest below.
- `anaphylaxis` — a patient's allergic reaction takes hold
  for `duration` seconds; needs `"anaphylaxis"`, a map with
  `"drift"` (a map of vital to drift rate per second,
  required — for example `{"spo2": -0.25, "resp_rate": 0.3,
  "systolic": -0.4, "heart_rate": 0.8}`), and
  `"recovery_rate"` (how fast each vital's drift shrinks
  back per second once the reaction is over, default the
  largest absolute drift rate). While the reaction runs the
  patient drifts: their true vitals move by the configured
  rates per second, the alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and an
  `anaphylaxis` alarm raises until the reaction ends. Any
  patient can react — there is no device to be on, so no
  bed is exempt — and which patient is affected is the
  event's target beds. Once the reaction is over the drift
  recovers at `recovery_rate` per second, the patient
  stabilising on treatment. See Anaphylaxis below.
- `hemorrhage` — a patient starts bleeding for `duration`
  seconds; needs `"hemorrhage"`, a map with `"drift"` (a map
  of vital to drift rate per second, required — for example
  `{"systolic": -0.4, "diastolic": -0.3, "heart_rate": 0.8,
  "resp_rate": 0.2}`), and `"recovery_rate"` (how fast each
  vital's drift shrinks back per second once the bleeding
  is controlled, default the largest absolute drift rate).
  While the bleeding runs the patient drifts: their true
  vitals move by the configured rates per second, the
  alarms, the NEWS2 score, trend alerts, and escalations
  all respond, and a `hemorrhage` alarm raises until the
  bleeding is controlled. Any patient can bleed — there is
  no device to be on, so no bed is exempt — and which
  patient is affected is the event's target beds. Once the
  bleeding is controlled the drift recovers at
  `recovery_rate` per second, the patient stabilising on
  treatment. See Hemorrhage below.
- `cold_exposure` — a patient is left exposed to the cold
  for `duration` seconds; needs `"cold_exposure"`, a map
  with `"drift"` (a map of vital to drift rate per second,
  required — for example `{"temperature": -0.03,
  "heart_rate": -0.5, "resp_rate": -0.1, "systolic": -0.3}`),
  and `"recovery_rate"` (how fast each vital's drift
  shrinks back per second once the patient is rewarmed,
  default the largest absolute drift rate). While the
  exposure runs the patient drifts: their true vitals move
  by the configured rates per second, the alarms, the
  NEWS2 score, trend alerts, and escalations all respond,
  and a `cold_exposure` alarm raises until the patient is
  rewarmed. Any patient can be left cold — there is no
  device to be on, so no bed is exempt — and which patient
  is affected is the event's target beds. Once the patient
  is rewarmed the drift recovers at `recovery_rate` per
  second, the patient stabilising on treatment. See Cold
  exposure below; see Cold-exposure hooks below for the
  webhook hooks that fire when an exposure starts and when
  the patient is rewarmed.
- `heat_exposure` — a patient is left exposed to the heat
  for `duration` seconds; needs `"heat_exposure"`, a map
  with `"drift"` (a map of vital to drift rate per second,
  required — for example `{"temperature": 0.03,
  "heart_rate": 0.5, "resp_rate": 0.1, "systolic": -0.3}`),
  and `"recovery_rate"` (how fast each vital's drift
  shrinks back per second once the patient is cooled,
  default the largest absolute drift rate). While the
  exposure runs the patient drifts: their true vitals move
  by the configured rates per second, the alarms, the
  NEWS2 score, trend alerts, and escalations all respond,
  and a `heat_exposure` alarm raises until the patient is
  cooled. Any patient can be left in the heat — there is
  no device to be on, so no bed is exempt — and which
  patient is affected is the event's target beds. Once the
  patient is cooled the drift recovers at `recovery_rate`
  per second, the patient stabilising on treatment. See
  Heat exposure below; see Heat-exposure hooks below for the
  webhook hooks that fire when an exposure starts and when
  the patient is cooled.

- `smoke_inhalation` — a patient breathes smoke for
  `duration` seconds; needs `"smoke_inhalation"`, a map
  with `"drift"` (a map of vital to drift rate per second,
  required — for example `{"spo2": -0.15,
  "resp_rate": 0.2, "heart_rate": 0.5}`), and
  `"recovery_rate"` (how fast each vital's drift shrinks
  back per second once the patient reaches clean air,
  default the largest absolute drift rate). While the
  smoke lasts the patient drifts: their true vitals move
  by the configured rates per second, the alarms, the
  NEWS2 score, trend alerts, and escalations all respond,
  and a `smoke_inhalation` alarm raises until the patient
  reaches clean air. Any patient can breathe smoke —
  there is no device to be on, so no bed is exempt — and
  which patient is affected is the event's target beds.
  Once the patient reaches clean air the drift recovers
  at `recovery_rate` per second, the patient stabilising
  on treatment. See Smoke inhalation below; see
  Smoke-inhalation hooks below for the webhook hooks that
  fire when the smoke starts and when the patient reaches
  clean air.

- `opioid_overdose` — a patient overdoses on opioids for
  `duration` seconds; needs `"opioid_overdose"`, a map
  with `"drift"` (a map of vital to drift rate per second,
  required — for example `{"resp_rate": -0.15,
  "spo2": -0.15, "heart_rate": -0.5, "systolic": -0.4}`),
  and `"recovery_rate"` (how fast each vital's drift
  shrinks back per second once the overdose is reversed,
  default the largest absolute drift rate). While the
  overdose lasts the patient drifts: their true vitals
  move by the configured rates per second, the alarms,
  the NEWS2 score, trend alerts, and escalations all
  respond, and an `opioid_overdose` alarm raises until
  the overdose is reversed. Any patient given opioids
  can overdose — there is no device to be on, so no bed
  is exempt — and which patient is affected is the
  event's target beds. Once the overdose is reversed the
  drift recovers at `recovery_rate` per second, the
  patient stabilising on treatment. See Opioid overdose
  below.

- `pulmonary_embolism` — a clot lodges in a patient's
  pulmonary arteries for `duration` seconds; needs
  `"pulmonary_embolism"`, a map with `"drift"` (a map of
  vital to drift rate per second, required — for example
  `{"heart_rate": 0.5, "resp_rate": 0.2, "spo2": -0.15,
  "systolic": -0.4}`), and `"recovery_rate"` (how fast
  each vital's drift shrinks back per second once the
  embolism is treated, default the largest absolute
  drift rate). While the embolism lasts the patient
  drifts: their true vitals move by the configured
  rates per second, the alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and a
  `pulmonary_embolism` alarm raises until the embolism
  is treated. Any patient can throw a clot — there is
  no device to be on, so no bed is exempt — and which
  patient is affected is the event's target beds. Once
  the embolism is treated the drift recovers at
  `recovery_rate` per second, the patient stabilising
  on treatment. See Pulmonary embolism below.

- `stroke` — a cerebral vessel blocks or bursts in a
  patient's brain for `duration` seconds; needs
  `"stroke"`, a map with `"drift"` (a map of vital to
  drift rate per second, required — for example
  `{"systolic": 1.0, "diastolic": 0.5,
  "heart_rate": -0.5, "resp_rate": -0.15,
  "spo2": -0.12}`), and `"recovery_rate"` (how fast
  each vital's drift shrinks back per second once the
  stroke is treated, default the largest absolute
  drift rate). While the stroke lasts the patient
  drifts: their true vitals move by the configured
  rates per second, the alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and a `stroke`
  alarm raises until the stroke is treated. Any
  patient can have a stroke — there is no device to be
  on, so no bed is exempt — and which patient is
  affected is the event's target beds. Once the stroke
  is treated the drift recovers at `recovery_rate`
  per second, the patient stabilising on treatment.
  See Stroke below.

- `hypoglycemia` — a patient's blood glucose crashes
  for `duration` seconds; needs `"hypoglycemia"`, a
  map with `"drift"` (a map of vital to drift rate
  per second, required — for example
  `{"heart_rate": 0.6, "resp_rate": 0.2,
  "systolic": 0.4, "temperature": -0.02,
  "spo2": -0.05}`), and `"recovery_rate"` (how fast
  each vital's drift shrinks back per second once
  glucose is given, default the largest absolute
  drift rate). While the hypoglycemia lasts the
  patient drifts: their true vitals move by the
  configured rates per second, the alarms, the NEWS2
  score, trend alerts, and escalations all respond,
  and a `hypoglycemia` alarm raises until glucose is
  given. Any patient can become hypoglycemic — there
  is no device to be on, so no bed is exempt — and
  which patient is affected is the event's target
  beds. Once glucose is given the drift recovers at
  `recovery_rate` per second, the patient stabilising
  on treatment. See Hypoglycemia below.

- `hyperkalemia` — a patient's serum potassium climbs
  for `duration` seconds; needs `"hyperkalemia"`, a
  map with `"drift"` (a map of vital to drift rate
  per second, required — for example
  `{"heart_rate": -0.6, "resp_rate": -0.1,
  "systolic": -0.4, "temperature": -0.01,
  "spo2": -0.05}`), and `"recovery_rate"` (how fast
  each vital's drift shrinks back per second once
  potassium is treated, default the largest absolute
  drift rate). While the hyperkalemia lasts the
  patient drifts: their true vitals move by the
  configured rates per second, the alarms, the NEWS2
  score, trend alerts, and escalations all respond,
  and a `hyperkalemia` alarm raises until potassium
  is treated. Any patient can become hyperkalemic —
  there is no device to be on, so no bed is exempt —
  and which patient is affected is the event's target
  beds. Once potassium is treated the drift recovers
  at `recovery_rate` per second, the patient
  stabilising on treatment. See Hyperkalemia below.

- `status_epilepticus` — a patient's seizure will not
  stop for `duration` seconds; needs
  `"status_epilepticus"`, a map with `"drift"` (a map
  of vital to drift rate per second, required — for
  example `{"heart_rate": 0.8, "resp_rate": 0.2,
  "systolic": 0.6, "temperature": 0.02,
  "spo2": -0.08}`), and `"recovery_rate"` (how fast
  each vital's drift shrinks back per second once the
  seizure is stopped, default the largest absolute
  drift rate). While the status epilepticus lasts the
  patient drifts: their true vitals move by the
  configured rates per second, the alarms, the NEWS2
  score, trend alerts, and escalations all respond,
  and a `status_epilepticus` alarm raises until the
  seizure is stopped. Any patient can seize — there
  is no device to be on, so no bed is exempt — and
  which patient is affected is the event's target
  beds. Once the seizure is stopped the drift
  recovers at `recovery_rate` per second, the patient
  stabilising on treatment. See Status epilepticus
  below.

- `diabetic_ketoacidosis` — a patient is in diabetic
  ketoacidosis for `duration` seconds; needs
  `"diabetic_ketoacidosis"`, a map with `"drift"` (a
  map of vital to drift rate per second, required —
  for example `{"resp_rate": 0.25, "heart_rate": 0.7,
  "systolic": -0.55, "spo2": -0.04,
  "temperature": -0.01}`), and `"recovery_rate"` (how
  fast each vital's drift shrinks back per second
  once fluids and insulin close the anion gap,
  default the largest absolute drift rate). While the
  ketoacidosis lasts the patient drifts: their true
  vitals move by the configured rates per second, the
  alarms, the NEWS2 score, trend alerts, and
  escalations all respond, and a
  `diabetic_ketoacidosis` alarm raises until the gap
  closes. Any patient can develop ketoacidosis —
  there is no device to be on, so no bed is exempt —
  and which patient is affected is the event's target
  beds. Once the gap closes the drift recovers at
  `recovery_rate` per second, the patient stabilising
  on treatment. See Diabetic ketoacidosis below.

- `thyroid_storm` — a patient is in thyroid storm
  for `duration` seconds; needs `"thyroid_storm"`, a
  map with `"drift"` (a map of vital to drift rate
  per second, required — for example
  `{"heart_rate": 0.9, "resp_rate": 0.18,
  "systolic": 0.45, "spo2": -0.03,
  "temperature": 0.03}`), and `"recovery_rate"` (how
  fast each vital's drift shrinks back per second
  once beta blockade and antithyroid treatment bring
  the storm under control, default the largest
  absolute drift rate). While the storm lasts the
  patient drifts: their true vitals move by the
  configured rates per second, the alarms, the NEWS2
  score, trend alerts, and escalations all respond,
  and a `thyroid_storm` alarm raises until the storm
  is controlled. Any patient can go into thyroid
  storm — there is no device to be on, so no bed is
  exempt — and which patient is affected is the
  event's target beds. Once the storm is controlled
  the drift recovers at `recovery_rate` per second,
  the patient stabilising on treatment. See Thyroid
  storm below.

- `malignant_hyperthermia` — a patient is in
  malignant hyperthermia for `duration` seconds;
  needs `"malignant_hyperthermia"`, a map with
  `"drift"` (a map of vital to drift rate per
  second, required — for example
  `{"heart_rate": 0.9, "resp_rate": 0.22,
  "systolic": 0.35, "spo2": -0.05,
  "temperature": 0.05}`), and `"recovery_rate"` (how
  fast each vital's drift shrinks back per second
  once dantrolene and cooling treat the crisis,
  default the largest absolute drift rate). While
  the crisis lasts the patient drifts: their true
  vitals move by the configured rates per second,
  the alarms, the NEWS2 score, trend alerts, and
  escalations all respond, and a
  `malignant_hyperthermia` alarm raises until it is
  treated. Any patient can develop malignant
  hyperthermia — there is no device to be on, so no
  bed is exempt — and which patient is affected is
  the event's target beds. Once the crisis is
  treated the drift recovers at `recovery_rate` per
  second, the patient stabilising on treatment. See
  Malignant hyperthermia below.

- `tension_pneumothorax` — a patient has a
  tension pneumothorax for `duration` seconds;
  needs `"tension_pneumothorax"`, a map with
  `"drift"` (a map of vital to drift rate per
  second, required — for example
  `{"heart_rate": 0.75, "resp_rate": 0.32,
  "systolic": -0.45, "spo2": -0.22,
  "temperature": -0.01}`), and `"recovery_rate"` (how
  fast each vital's drift shrinks back per second
  once needle decompression and chest drainage
  relieve the tension, default the largest
  absolute drift rate). While
  the tension lasts the patient drifts: their true
  vitals move by the configured rates per second,
  the alarms, the NEWS2 score, trend alerts, and
  escalations all respond, and a
  `tension_pneumothorax` alarm raises until it is
  relieved. Any patient can develop a tension
  pneumothorax — there is no device to be on, so no
  bed is exempt — and which patient is affected is
  the event's target beds. Once the tension is
  relieved the drift recovers at `recovery_rate` per
  second, the patient stabilising on treatment. See
  Tension pneumothorax below.

- `adrenal_crisis` — a patient is in adrenal
  crisis for `duration` seconds;
  needs `"adrenal_crisis"`, a map with
  `"drift"` (a map of vital to drift rate per
  second, required — for example
  `{"heart_rate": 0.65, "resp_rate": 0.2,
  "systolic": -0.6, "spo2": -0.04,
  "temperature": 0.02}`), and `"recovery_rate"` (how
  fast each vital's drift shrinks back per second
  once stress-dose hydrocortisone and fluids treat
  the crisis, default the largest
  absolute drift rate). While
  the crisis lasts the patient drifts: their true
  vitals move by the configured rates per second,
  the alarms, the NEWS2 score, trend alerts, and
  escalations all respond, and an
  `adrenal_crisis` alarm raises until it is
  treated. Any patient can go into adrenal
  crisis — there is no device to be on, so no
  bed is exempt — and which patient is affected is
  the event's target beds. Once the crisis is
  treated the drift recovers at `recovery_rate` per
  second, the patient stabilising on treatment. See
  Adrenal crisis below.

- `cardiogenic_shock` — a patient is in
  cardiogenic shock for `duration` seconds;
  needs `"cardiogenic_shock"`, a map with
  `"drift"` (a map of vital to drift rate per
  second, required — for example
  `{"heart_rate": 0.6, "resp_rate": 0.22,
  "systolic": -0.5, "spo2": -0.08,
  "temperature": -0.015}`), and `"recovery_rate"`
  (how fast each vital's drift shrinks back per
  second once inotrope support and reperfusion
  stabilise the pump, default the largest
  absolute drift rate). While
  the shock lasts the patient drifts: their true
  vitals move by the configured rates per second,
  the alarms, the NEWS2 score, trend alerts, and
  escalations all respond, and a
  `cardiogenic_shock` alarm raises until it is
  treated. Any patient can go into cardiogenic
  shock — there is no device to be on, so no
  bed is exempt — and which patient is affected is
  the event's target beds. Once the shock is
  treated the drift recovers at `recovery_rate` per
  second, the patient stabilising on treatment. See
  Cardiogenic shock below.

- `pericardial_tamponade` — a patient is in
  pericardial tamponade for `duration` seconds;
  needs `"pericardial_tamponade"`, a map with
  `"drift"` (a map of vital to drift rate per
  second, required — for example
  `{"heart_rate": 0.7, "resp_rate": 0.25,
  "systolic": -0.65, "spo2": -0.09,
  "temperature": -0.01}`), and `"recovery_rate"`
  (how fast each vital's drift shrinks back per
  second once pericardiocentesis drains the sac,
  default the largest absolute drift rate). While
  the tamponade lasts the patient drifts: their
  true vitals move by the configured rates per
  second, the alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and a
  `pericardial_tamponade` alarm raises until it
  is drained. Any patient can develop pericardial
  tamponade — there is no device to be on, so no
  bed is exempt — and which patient is affected
  is the event's target beds. Once the sac is
  drained the drift recovers at `recovery_rate`
  per second, the patient stabilising on
  treatment. See Pericardial tamponade below.

- `asthma_exacerbation` — a patient is in a
  severe asthma exacerbation for `duration`
  seconds; needs `"asthma_exacerbation"`, a map
  with `"drift"` (a map of vital to drift rate
  per second, required — for example
  `{"heart_rate": 0.65, "resp_rate": 0.35,
  "systolic": 0.3, "spo2": -0.18,
  "temperature": 0.01}`), and `"recovery_rate"`
  (how fast each vital's drift shrinks back per
  second once bronchodilators and steroids open
  the airways, default the largest absolute drift
  rate). While the exacerbation lasts the patient
  drifts: their true vitals move by the
  configured rates per second, the alarms, the
  NEWS2 score, trend alerts, and escalations all
  respond, and an `asthma_exacerbation` alarm
  raises until the airways open. Any patient can
  develop an asthma exacerbation — there is no
  device to be on, so no bed is exempt — and
  which patient is affected is the event's target
  beds. Once the airways open the drift recovers
  at `recovery_rate` per second, the patient
  stabilising on treatment. See Asthma
  exacerbation below.

- `serotonin_syndrome` — a patient is in a
  severe serotonin syndrome for `duration`
  seconds; needs `"serotonin_syndrome"`, a map
  with `"drift"` (a map of vital to drift rate
  per second, required — for example
  `{"heart_rate": 0.65, "resp_rate": 0.35,
  "systolic": 0.3, "spo2": -0.18,
  "temperature": 0.01}`), and `"recovery_rate"`
  (how fast each vital's drift shrinks back per
  second once benzodiazepines and cooling settle
  it, default the largest absolute drift
  rate). While the syndrome lasts the patient
  drifts: their true vitals move by the
  configured rates per second, the alarms, the
  NEWS2 score, trend alerts, and escalations all
  respond, and a `serotonin_syndrome` alarm
  raises until the syndrome settles. Any patient can
  develop a serotonin syndrome — there is no
  device to be on, so no bed is exempt — and
  which patient is affected is the event's target
  beds. Once the syndrome settles the drift recovers
  at `recovery_rate` per second, the patient
  stabilising on treatment. See Serotonin
  syndrome below.

- `myocardial_infarction` — a patient is having a
  severe myocardial infarction for `duration`
  seconds; needs `"myocardial_infarction"`, a map
  with `"drift"` (a map of vital to drift rate
  per second, required — for example
  `{"heart_rate": 0.65, "resp_rate": 0.35,
  "systolic": -0.3, "spo2": -0.18,
  "temperature": 0.01}`), and `"recovery_rate"`
  (how fast each vital's drift shrinks back per
  second once reperfusion therapy settles
  it, default the largest absolute drift
  rate). While the infarction lasts the patient
  drifts: their true vitals move by the
  configured rates per second, the alarms, the
  NEWS2 score, trend alerts, and escalations all
  respond, and a `myocardial_infarction` alarm
  raises until the infarction settles. Any patient can
  develop a myocardial infarction — there is no
  device to be on, so no bed is exempt — and
  which patient is affected is the event's target
  beds. Once the infarction settles the drift recovers
  at `recovery_rate` per second, the patient
  stabilising on treatment. See Myocardial
  infarction below.

- `aortic_dissection` — a patient is having a
  severe aortic dissection for `duration`
  seconds; needs `"aortic_dissection"`, a map
  with `"drift"` (a map of vital to drift rate
  per second, required — for example
  `{"heart_rate": 0.8, "resp_rate": 0.4,
  "systolic": -0.45, "spo2": -0.15,
  "temperature": 0.01}`), and `"recovery_rate"`
  (how fast each vital's drift shrinks back per
  second once impulse control and repair settle
  it, default the largest absolute drift rate).
  While the dissection lasts the patient drifts:
  their true vitals move by the configured rates
  per second, the alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and an
  `aortic_dissection` alarm raises until the
  dissection settles. Any patient can develop an
  aortic dissection — there is no device to be
  on, so no bed is exempt — and which patient is
  affected is the event's target beds. Once the
  dissection settles the drift recovers at
  `recovery_rate` per second, the patient
  stabilising on treatment. See Aortic
  dissection below.

- `carbon_monoxide_poisoning` — a patient is
  being poisoned by carbon monoxide for
  `duration` seconds; needs
  `"carbon_monoxide_poisoning"`, a map with
  `"drift"` (a map of vital to drift rate per
  second, required — for example
  `{"heart_rate": 0.6, "resp_rate": 0.35,
  "systolic": -0.4, "diastolic": -0.25,
  "temperature": 0.01}` — note no `spo2`: the
  pulse oximeter cannot tell
  carboxyhaemoglobin from oxyhaemoglobin, so
  the saturation stays falsely reassuring),
  and `"recovery_rate"` (how fast each vital's
  drift shrinks back per second once removal
  from the source and high-flow oxygen settle
  it, default the largest absolute drift rate).
  While the poisoning lasts the patient drifts:
  their true vitals move by the configured
  rates per second, the alarms, the NEWS2
  score, trend alerts, and escalations all
  respond — NEWS2 under-scoring the oxygen
  component included — and a
  `carbon_monoxide_poisoning` alarm raises
  until the poisoning settles. Any patient can
  be poisoned — there is no device to be on,
  so no bed is exempt — and which patient is
  affected is the event's target beds. Once the
  poisoning settles the drift recovers at
  `recovery_rate` per second, the patient
  stabilising on treatment. See Carbon
  monoxide poisoning below.

- `bacterial_meningitis` — a patient develops
  bacterial meningitis for `duration` seconds;
  needs `"bacterial_meningitis"`, a map with
  `"drift"` (a map of vital to drift rate per
  second, required — for example
  `{"heart_rate": 0.55, "resp_rate": 0.3,
  "spo2": -0.04, "systolic": -0.35,
  "diastolic": -0.2, "temperature": 0.03}`), and
  `"recovery_rate"` (how fast each vital's drift
  shrinks back per second once antibiotics and
  supportive care settle it, default the largest
  absolute drift rate). While the meningitis
  lasts the patient drifts: their true vitals
  move by the configured rates per second, the
  alarms, the NEWS2 score, trend alerts, and
  escalations all respond, and a
  `bacterial_meningitis` alarm raises until the
  meningitis settles. Any patient can develop
  it — there is no device to be on, so no bed is
  exempt — and which patient is affected is the
  event's target beds. Once the meningitis
  settles the drift recovers at `recovery_rate`
  per second, the patient stabilising on
  treatment. See Bacterial meningitis below.

- `acute_pancreatitis` — a patient develops
  acute pancreatitis for `duration` seconds;
  needs `"acute_pancreatitis"`, a map with
  `"drift"` (a map of vital to drift rate per
  second, required — for example
  `{"heart_rate": 0.65, "resp_rate": 0.28,
  "spo2": -0.06, "systolic": -0.38,
  "diastolic": -0.22, "temperature": 0.02}`), and
  `"recovery_rate"` (how fast each vital's drift
  shrinks back per second once fluids, analgesia and
  supportive care settle it, default the largest
  absolute drift rate). While the pancreatitis
  lasts the patient drifts: their true vitals
  move by the configured rates per second, the
  alarms, the NEWS2 score, trend alerts, and
  escalations all respond, and a
  `acute_pancreatitis` alarm raises until the
  pancreatitis settles. Any patient can develop
  it — there is no device to be on, so no bed is
  exempt — and which patient is affected is the
  event's target beds. Once the pancreatitis
  settles the drift recovers at `recovery_rate`
  per second, the patient stabilising on
  treatment. See Acute pancreatitis below.

- `acute_cholecystitis` — a patient develops
  acute cholecystitis for `duration` seconds;
  needs `"acute_cholecystitis"`, a map with
  `"drift"` (a map of vital to drift rate per
  second, required — for example
  `{"heart_rate": 0.58, "resp_rate": 0.24,
  "spo2": -0.05, "systolic": -0.34,
  "diastolic": -0.2, "temperature": 0.025}`), and
  `"recovery_rate"` (how fast each vital's drift
  shrinks back per second once antibiotics, fluids and
  supportive care settle it, default the largest
  absolute drift rate). While the cholecystitis
  lasts the patient drifts: their true vitals
  move by the configured rates per second, the
  alarms, the NEWS2 score, trend alerts, and
  escalations all respond, and a
  `acute_cholecystitis` alarm raises until the
  cholecystitis settles. Any patient can develop
  it — there is no device to be on, so no bed is
  exempt — and which patient is affected is the
  event's target beds. Once the cholecystitis
  settles the drift recovers at `recovery_rate`
  per second, the patient stabilising on
  treatment. See Acute cholecystitis below.

- `acute_appendicitis` — a patient develops
  acute appendicitis for `duration` seconds;
  needs `"acute_appendicitis"`, a map with
  `"drift"` (a map of vital to drift rate per
  second, required — for example
  `{"heart_rate": 0.58, "resp_rate": 0.24,
  "spo2": -0.05, "systolic": -0.34,
  "diastolic": -0.2, "temperature": 0.025}`), and
  `"recovery_rate"` (how fast each vital's drift
  shrinks back per second once antibiotics, fluids and
  surgical care settle it, default the largest
  absolute drift rate). While the appendicitis
  lasts the patient drifts: their true vitals
  move by the configured rates per second, the
  alarms, the NEWS2 score, trend alerts, and
  escalations all respond, and an
  `acute_appendicitis` alarm raises until the
  appendicitis settles. Any patient can develop
  it — there is no device to be on, so no bed is
  exempt — and which patient is affected is the
  event's target beds. Once the appendicitis
  settles the drift recovers at `recovery_rate`
  per second, the patient stabilising on
  treatment. See Acute appendicitis below.

- `acute_diverticulitis` — a patient develops
  acute diverticulitis for `duration` seconds;
  needs `"acute_diverticulitis"`, a map with
  `"drift"` (a map of vital to drift rate per
  second, required — for example
  `{"heart_rate": 0.52, "resp_rate": 0.21,
  "spo2": -0.04, "systolic": -0.3,
  "diastolic": -0.18, "temperature": 0.022}`),
  and `"recovery_rate"` (how fast each vital's
  drift shrinks back per second once antibiotics,
  fluids and bowel rest settle it, default the
  largest absolute drift rate). While the
  diverticulitis lasts the patient drifts: their
  true vitals move by the configured rates per
  second, the alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and an
  `acute_diverticulitis` alarm raises until the
  diverticulitis settles. Any patient can develop
  it — there is no device to be on, so no bed is
  exempt — and which patient is affected is the
  event's target beds. Once the diverticulitis
  settles the drift recovers at `recovery_rate`
  per second, the patient stabilising on
  treatment. See Acute diverticulitis below.

- `pyelonephritis` — a patient develops
  pyelonephritis for `duration` seconds; needs
  `"pyelonephritis"`, a map with `"drift"` (a
  map of vital to drift rate per second,
  required — for example `{"heart_rate": 0.55,
  "resp_rate": 0.22, "spo2": -0.04, "systolic":
  -0.32, "diastolic": -0.19, "temperature":
  0.028}`), and `"recovery_rate"` (how fast
  each vital's drift shrinks back per second
  once antibiotics and fluids settle it,
  default the largest absolute drift rate).
  While the pyelonephritis lasts the patient
  drifts: their true vitals move by the
  configured rates per second, the alarms, the
  NEWS2 score, trend alerts, and escalations
  all respond, and a `pyelonephritis` alarm
  raises until the pyelonephritis settles. Any
  patient can develop it — there is no device
  to be on, so no bed is exempt — and which
  patient is affected is the event's target
  beds. Once the pyelonephritis settles the
  drift recovers at `recovery_rate` per second,
  the patient stabilising on treatment. See
  Pyelonephritis below.

- `acute_pneumonia` — a patient develops
  acute pneumonia for `duration` seconds; needs
  `"acute_pneumonia"`, a map with `"drift"` (a
  map of vital to drift rate per second,
  required — for example `{"heart_rate": 0.5,
  "resp_rate": 0.3, "spo2": -0.09, "systolic":
  -0.25, "diastolic": -0.15, "temperature":
  0.024}`), and `"recovery_rate"` (how fast
  each vital's drift shrinks back per second
  once antibiotics and oxygen settle it,
  default the largest absolute drift rate).
  While the acute pneumonia lasts the patient
  drifts: their true vitals move by the
  configured rates per second, the alarms, the
  NEWS2 score, trend alerts, and escalations
  all respond, and an `acute_pneumonia` alarm
  raises until the acute pneumonia settles. Any
  patient can develop it — there is no device
  to be on, so no bed is exempt — and which
  patient is affected is the event's target
  beds. Once the acute pneumonia settles the
  drift recovers at `recovery_rate` per second,
  the patient stabilising on treatment. See
  Acute pneumonia below.

- `copd_exacerbation` — a patient has a COPD
  exacerbation for `duration` seconds; needs
  `"copd_exacerbation"`, a map with `"drift"` (a
  map of vital to drift rate per second,
  required — for example `{"heart_rate": 0.45,
  "resp_rate": 0.34, "spo2": -0.11, "systolic":
  0.28, "diastolic": 0.16, "temperature":
  0.008}`), and `"recovery_rate"` (how fast each
  vital's drift shrinks back per second once
  bronchodilators, steroids, and controlled
  oxygen settle it, default the largest absolute
  drift rate). While the COPD exacerbation lasts
  the patient drifts: their true vitals move by
  the configured rates per second, the alarms,
  the NEWS2 score, trend alerts, and escalations
  all respond, and a `copd_exacerbation` alarm
  raises until the COPD exacerbation settles.
  Any patient can have it — there is no device
  to be on, so no bed is exempt — and which
  patient is affected is the event's target
  beds. Once the COPD exacerbation settles the
  drift recovers at `recovery_rate` per second,
  the patient stabilising on treatment. See
  COPD exacerbation below.

- `acute_heart_failure` — a patient is in acute heart failure for `duration` seconds; needs
  `"acute_heart_failure"`, a map with `"drift"` (a
  map of vital to drift rate per second,
  required — for example `{"heart_rate": 0.5,
  "resp_rate": 0.36, "spo2": -0.13, "systolic":
  0.24, "diastolic": 0.14, "temperature":
  0.004}`), and `"recovery_rate"` (how fast each
  vital's drift shrinks back per second once
  diuretics, vasodilators, and oxygen settle it, default the largest absolute
  drift rate). While the acute heart failure lasts
  the patient drifts: their true vitals move by
  the configured rates per second, the alarms,
  the NEWS2 score, trend alerts, and escalations
  all respond, and an `acute_heart_failure` alarm
  raises until the acute heart failure settles.
  Any patient can have it — there is no device
  to be on, so no bed is exempt — and which
  patient is affected is the event's target
  beds. Once the acute heart failure settles the
  drift recovers at `recovery_rate` per second,
  the patient stabilising on treatment. See
  Acute heart failure below.

- `alcohol_withdrawal` — a patient is in alcohol withdrawal for `duration` seconds; needs
  `"alcohol_withdrawal"`, a map with `"drift"` (a
  map of vital to drift rate per second,
  required — for example `{"heart_rate": 0.55,
  "resp_rate": 0.22, "spo2": -0.05, "systolic":
  0.34, "diastolic": 0.20, "temperature":
  0.012}`), and `"recovery_rate"` (how fast each
  vital's drift shrinks back per second once
  benzodiazepines and supportive care settle it, default the largest absolute
  drift rate). While the alcohol withdrawal lasts
  the patient drifts: their true vitals move by
  the configured rates per second, the alarms,
  the NEWS2 score, trend alerts, and escalations
  all respond, and an `alcohol_withdrawal` alarm
  raises until the alcohol withdrawal settles.
  Any patient can have it — there is no device
  to be on, so no bed is exempt — and which
  patient is affected is the event's target
  beds. Once the alcohol withdrawal settles the
  drift recovers at `recovery_rate` per second,
  the patient stabilising on treatment. See
  Alcohol withdrawal below.

- `bowel_obstruction` — a patient has a bowel obstruction for `duration` seconds; needs
  `"bowel_obstruction"`, a map with `"drift"` (a
  map of vital to drift rate per second,
  required — for example `{"heart_rate": 0.48,
  "resp_rate": 0.28, "spo2": -0.06, "systolic":
  -0.40, "diastolic": -0.22, "temperature":
  0.014}`), and `"recovery_rate"` (how fast each
  vital's drift shrinks back per second once
  nasogastric decompression, IV fluids, and surgery settle it, default the largest absolute
  drift rate). While the bowel obstruction lasts
  the patient drifts: their true vitals move by
  the configured rates per second, the alarms,
  the NEWS2 score, trend alerts, and escalations
  all respond, and a `bowel_obstruction` alarm
  raises until the bowel obstruction settles.
  Any patient can have it — there is no device
  to be on, so no bed is exempt — and which
  patient is affected is the event's target
  beds. Once the bowel obstruction settles the
  drift recovers at `recovery_rate` per second,
  the patient stabilising on treatment. See
  Bowel obstruction below.

- `acute_kidney_injury` — a patient has acute kidney injury for `duration` seconds; needs
  `"acute_kidney_injury"`, a map with `"drift"`
  (a map of vital to drift rate per second,
  required — for example `{"heart_rate": 0.48,
  "resp_rate": 0.28, "spo2": -0.06, "systolic":
  0.40, "diastolic": 0.22, "temperature":
  0.014}`), and `"recovery_rate"` (how fast each
  vital's drift shrinks back per second once
  fluids, stopping nephrotoxic drugs, and
  treating the cause settle it, default the
  largest absolute drift rate). While the acute
  kidney injury lasts the patient drifts: their
  true vitals move by the configured rates per
  second, the alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and an
  `acute_kidney_injury` alarm raises until the
  injury settles. Any patient can develop it —
  there is no device to be on, so no bed is
  exempt — and which patient is affected is the
  event's target beds. Once the injury settles
  the drift recovers at `recovery_rate` per
  second, the patient stabilising on treatment.
  See Acute kidney injury below.

- `acute_liver_failure` — a patient has acute_liver_failure for `duration` seconds; needs
  `"acute_liver_failure"`, a map with `"drift"`
  (a map of vital to drift rate per second,
  required — for example `{"heart_rate": 0.48,
  "resp_rate": 0.28, "spo2": -0.06, "systolic":
  -0.40, "diastolic": -0.22, "temperature":
  0.014}`), and `"recovery_rate"` (how fast each
  vital's drift shrinks back per second once
  liver support, correcting
  electrolytes, and treating the cause settle it, default the
  largest absolute drift rate). While the
  acute_liver_failure lasts the patient drifts: their
  true vitals move by the configured rates per
  second, the alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and a
  `acute_liver_failure` alarm raises until the
  acute_liver_failure settles. Any patient can develop it —
  there is no device to be on, so no bed is
  exempt — and which patient is affected is the
  event's target beds. Once the acute_liver_failure settles
  the drift recovers at `recovery_rate` per
  second, the patient stabilising on treatment.
  See Acute liver failure below.

- `necrotizing_fasciitis` — a patient has necrotizing_fasciitis for `duration` seconds; needs
  `"necrotizing_fasciitis"`, a map with `"drift"`
  (a map of vital to drift rate per second,
  required — for example `{"heart_rate": 0.62,
  "resp_rate": 0.31, "spo2": -0.07, "systolic":
  -0.47, "diastolic": -0.27, "temperature":
  0.021}`), and `"recovery_rate"` (how fast each
  vital's drift shrinks back per second once
  urgent surgical debridement,
  broad-spectrum antibiotics, and fluids settle it, default the
  largest absolute drift rate). While the
  necrotizing_fasciitis lasts the patient drifts: their
  true vitals move by the configured rates per
  second, the alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and a
  `necrotizing_fasciitis` alarm raises until the
  necrotizing_fasciitis settles. Any patient can develop it —
  there is no device to be on, so no bed is
  exempt — and which patient is affected is the
  event's target beds. Once the necrotizing_fasciitis settles
  the drift recovers at `recovery_rate` per
  second, the patient stabilising on treatment.
  See Necrotizing fasciitis below.

- `toxic_shock_syndrome` — a patient has toxic_shock_syndrome for `duration` seconds; needs
  `"toxic_shock_syndrome"`, a map with `"drift"`
  (a map of vital to drift rate per second,
  required — for example `{"heart_rate": 0.62,
  "resp_rate": 0.31, "spo2": -0.07, "systolic":
  -0.47, "diastolic": -0.27, "temperature":
  0.021}`), and `"recovery_rate"` (how fast each
  vital's drift shrinks back per second once
  source control and clindamycin,
  antibiotics, fluids, and vasopressors settle it, default the
  largest absolute drift rate). While the
  toxic_shock_syndrome lasts the patient drifts: their
  true vitals move by the configured rates per
  second, the alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and a
  `toxic_shock_syndrome` alarm raises until the
  toxic_shock_syndrome settles. Any patient can develop it —
  there is no device to be on, so no bed is
  exempt — and which patient is affected is the
  event's target beds. Once the toxic_shock_syndrome settles
  the drift recovers at `recovery_rate` per
  second, the patient stabilising on treatment.
  See Toxic shock syndrome below.

- `myxedema_coma` — a patient has myxedema_coma for `duration` seconds; needs
  `"myxedema_coma"`, a map with `"drift"`
  (a map of vital to drift rate per second,
  required — for example `{"heart_rate": -0.5,
  "resp_rate": -0.14, "spo2": -0.07,
  "systolic": -0.4, "diastolic": -0.24,
  "temperature": -0.025}`), and
  `"recovery_rate"` (how fast each vital's
  drift shrinks back per second once
  levothyroxine, hydrocortisone, passive
  rewarming, and ventilatory support settle
  it, default the largest absolute drift
  rate). While the myxedema_coma lasts the
  patient drifts: their true vitals move by
  the configured rates per second, the
  alarms, the NEWS2 score, trend alerts, and
  escalations all respond, and a
  `myxedema_coma` alarm raises until the
  myxedema_coma settles. Any patient can
  develop it — there is no device to be on,
  so no bed is exempt — and which patient is
  affected is the event's target beds. Once
  the myxedema_coma settles the drift
  recovers at `recovery_rate` per second,
  the patient stabilising on treatment. See
  Myxedema coma below.

- `acute_respiratory_distress_syndrome` — a patient has
  acute_respiratory_distress_syndrome for `duration`
  seconds; needs `"acute_respiratory_distress_syndrome"`,
  a map with `"drift"` (a map of vital to
  drift rate per second, required — for
  example `{"heart_rate": 0.55,
  "resp_rate": 0.22, "spo2": -0.14,
  "systolic": -0.35, "diastolic": -0.2,
  "temperature": 0.02}`), and
  `"recovery_rate"` (how fast each vital's
  drift shrinks back per second once
  lung-protective ventilation, PEEP, prone
  positioning, and treating the underlying
  cause settle it, default the largest
  absolute drift rate). While the
  acute_respiratory_distress_syndrome lasts the
  patient drifts: their true vitals move by
  the configured rates per second, the
  alarms, the NEWS2 score, trend alerts, and
  escalations all respond, and a
  `acute_respiratory_distress_syndrome` alarm raises
  until the acute_respiratory_distress_syndrome
  settles. Any patient can develop it —
  there is no device to be on, so no bed is
  exempt — and which patient is affected is
  the event's target beds. Once the
  acute_respiratory_distress_syndrome settles the
  drift recovers at `recovery_rate` per
  second, the patient stabilising on
  treatment. See Acute respiratory distress
  syndrome below.

- `hypertensive_emergency` — a patient has
  hypertensive_emergency for `duration`
  seconds; needs `"hypertensive_emergency"`,
  a map with `"drift"` (a map of vital to
  drift rate per second, required — for
  example `{"heart_rate": 0.55,
  "resp_rate": 0.22, "spo2": -0.08,
  "systolic": 1.8, "diastolic": 1.0,
  "temperature": 0.01}`), and
  `"recovery_rate"` (how fast each vital's
  drift shrinks back per second once
  a controlled IV antihypertensive
  infusion, arterial-line monitoring, and
  treating the underlying cause settle it,
  default the largest absolute drift rate).
  While the hypertensive_emergency lasts
  the patient drifts: their true vitals
  move by the configured rates per second,
  the alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and
  a `hypertensive_emergency` alarm raises
  until the hypertensive_emergency
  settles. Any patient can develop it —
  there is no device to be on, so no bed is
  exempt — and which patient is affected is
  the event's target beds. Once the
  hypertensive_emergency settles the
  drift recovers at `recovery_rate` per
  second, the patient stabilising on
  treatment. See Hypertensive emergency
  below.

- `neuroleptic_malignant_syndrome` — a
  patient has
  neuroleptic_malignant_syndrome for
  `duration` seconds; needs
  `"neuroleptic_malignant_syndrome"`, a
  map with `"drift"` (a map of vital to
  drift rate per second, required — for
  example `{"heart_rate": 0.6,
  "resp_rate": 0.25, "spo2": -0.07,
  "systolic": 1.1, "diastolic": 0.65,
  "temperature": 0.035}`), and
  `"recovery_rate"` (how fast each
  vital's drift shrinks back per second
  once stopping the dopamine antagonist,
  benzodiazepines, active cooling, and
  supportive care settle it, default the
  largest absolute drift rate). While
  the neuroleptic_malignant_syndrome
  lasts the patient drifts: their true
  vitals move by the configured rates
  per second, the alarms, the NEWS2
  score, trend alerts, and escalations
  all respond, and a
  `neuroleptic_malignant_syndrome` alarm
  raises until the
  neuroleptic_malignant_syndrome
  settles. Any patient can develop it —
  there is no device to be on, so no bed
  is exempt — and which patient is
  affected is the event's target beds.
  Once the
  neuroleptic_malignant_syndrome settles
  the drift recovers at `recovery_rate`
  per second, the patient stabilising on
  treatment. See Neuroleptic malignant
  syndrome below.

- `acute_mesenteric_ischemia` — a
  patient has
  acute_mesenteric_ischemia for
  `duration` seconds; needs
  `"acute_mesenteric_ischemia"`, a
  map with `"drift"` (a map of vital to
  drift rate per second, required — for
  example `{"heart_rate": 0.65,
  "resp_rate": 0.22, "spo2": -0.06,
  "systolic": -0.85, "diastolic": -0.5,
  "temperature": 0.02}`), and
  `"recovery_rate"` (how fast each
  vital's drift shrinks back per second
  once anticoagulation, IV fluids,
  broad-spectrum antibiotics, and urgent
  revascularisation restore perfusion,
  default the largest absolute drift
  rate). While the
  acute_mesenteric_ischemia
  lasts the patient drifts: their true
  vitals move by the configured rates
  per second, the alarms, the NEWS2
  score, trend alerts, and escalations
  all respond, and an
  `acute_mesenteric_ischemia` alarm
  raises until the
  acute_mesenteric_ischemia
  settles. Any patient can develop it —
  there is no device to be on, so no bed
  is exempt — and which patient is
  affected is the event's target beds.
  Once the
  acute_mesenteric_ischemia settles
  the drift recovers at `recovery_rate`
  per second, the patient stabilising on
  treatment. See Acute mesenteric
  ischemia below.

- `acute_cholangitis` — a
  patient has
  acute_cholangitis for
  `duration` seconds; needs
  `"acute_cholangitis"`, a
  map with `"drift"` (a map of vital to
  drift rate per second, required — for
  example `{"heart_rate": 0.65,
  "resp_rate": 0.22, "spo2": -0.06,
  "systolic": -0.85, "diastolic": -0.5,
  "temperature": 0.02}`), and
  `"recovery_rate"` (how fast each
  vital's drift shrinks back per second
  once IV fluids,
  broad-spectrum antibiotics, and
  urgent biliary drainage relieve the obstruction,
  default the largest absolute drift
  rate). While the
  acute_cholangitis
  lasts the patient drifts: their true
  vitals move by the configured rates
  per second, the alarms, the NEWS2
  score, trend alerts, and escalations
  all respond, and an
  `acute_cholangitis` alarm
  raises until the
  acute_cholangitis
  settles. Any patient can develop it —
  there is no device to be on, so no bed
  is exempt — and which patient is
  affected is the event's target beds.
  Once the
  acute_cholangitis settles
  the drift recovers at `recovery_rate`
  per second, the patient stabilising on
  treatment. See Acute
  cholangitis below.

- `hemolytic_transfusion_reaction` — a
  patient has
  hemolytic_transfusion_reaction for
  `duration` seconds; needs
  `"hemolytic_transfusion_reaction"`, a
  map with `"drift"` (a map of vital to
  drift rate per second, required — for
  example `{"heart_rate": 0.6,
  "resp_rate": 0.2, "spo2": -0.05,
  "systolic": -0.8, "diastolic": -0.45,
  "temperature": 0.025}`), and
  `"recovery_rate"` (how fast each
  vital's drift shrinks back per second
  once stopping the transfusion,
  IV fluids, and
  supportive care halt the hemolysis,
  default the largest absolute drift
  rate). While the
  hemolytic_transfusion_reaction
  lasts the patient drifts: their true
  vitals move by the configured rates
  per second, the alarms, the NEWS2
  score, trend alerts, and escalations
  all respond, and an
  `hemolytic_transfusion_reaction` alarm
  raises until the
  hemolytic_transfusion_reaction
  settles. Any patient can develop it —
  there is no device to be on, so no bed
  is exempt — and which patient is
  affected is the event's target beds.
  Once the
  hemolytic_transfusion_reaction settles
  the drift recovers at `recovery_rate`
  per second, the patient stabilising on
  treatment. See Hemolytic
  transfusion reaction below.

- `rhabdomyolysis` — a patient has rhabdomyolysis for `duration` seconds; needs
  `"rhabdomyolysis"`, a map with `"drift"`
  (a map of vital to drift rate per second,
  required — for example `{"heart_rate": 0.48,
  "resp_rate": 0.28, "spo2": -0.06, "systolic":
  -0.40, "diastolic": -0.22, "temperature":
  0.014}`), and `"recovery_rate"` (how fast each
  vital's drift shrinks back per second once
  aggressive IV fluids, correcting
  electrolytes, and treating the cause settle it, default the
  largest absolute drift rate). While the
  rhabdomyolysis lasts the patient drifts: their
  true vitals move by the configured rates per
  second, the alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and a
  `rhabdomyolysis` alarm raises until the
  rhabdomyolysis settles. Any patient can develop it —
  there is no device to be on, so no bed is
  exempt — and which patient is affected is the
  event's target beds. Once the rhabdomyolysis settles
  the drift recovers at `recovery_rate` per
  second, the patient stabilising on treatment.
  See Rhabdomyolysis below.

`bed` targets one bed, `beds` targets several, neither targets all beds
(`partition` is always ward-wide). Times are elapsed seconds from start.

## Staffing and shifts

The ward runs on two shifts — day 07:00–19:00, night 19:00–07:00 —
each with its own roster of nurses, doctors, and techs, set in the
scenario:

```json
{"staffing": {
  "start_hour": 18,
  "day": {"nurse": 3, "doctor": 1, "tech": 1},
  "night": {"nurse": 1, "doctor": 1, "tech": 0}
}}
```

The ward clock starts at `start_hour` (08:00 by default, an hour into
the day shift). What matters for care is the nurse-to-patient ratio:
one nurse keeps up with up to four occupied beds. Past that, alarms
take longer to acknowledge and routine vitals checks slip later, in
proportion to the overload. The first fifteen minutes after a shift
change are a handover, when response is half as fast again even with
a full roster. The model is deterministic: with an adequate roster an
alarm is acknowledged 30 seconds after it is raised and a vitals
check is due every 60 seconds; a ward with one nurse for twelve beds
acknowledges in 90 seconds and its checks run every 180 seconds, so
they count as delayed. `GET /staffing` (and every snapshot and
WebSocket frame) reports the shift, the roster on duty, the ratio,
whether it is adequate, the current load factor, alarms raised/acked/
pending with mean time-to-ack, and checks performed/delayed. See
`scenarios/staffing.json` for a ward that is fine on days and thin on
nights: over a seeded 400-tick alarm storm the full roster
acknowledged in 30.0 s on average with 0 delayed checks, against
90.0 s and 24 delayed checks with one nurse.

## Scenario timelines (admissions with ramp-up)

A scenario can add a `timeline` of admission phases. The ward starts
empty and beds come online as the timeline admits them — useful for
testing how health software handles a ward filling up, rather than a
ward that is full from the first second.

```json
{
  "beds": 12,
  "timeline": [
    {"at": 0, "beds": 4, "ramp_s": 10},
    {"at": 30, "beds": 8, "ramp_s": 20},
    {"at": 60, "beds": 12, "ramp_s": 10}
  ]
}
```

Each phase names a target number of occupied beds and a time to reach
it: starting at `at`, beds are admitted one by one over `ramp_s`
seconds until `beds` beds are occupied (`ramp_s` 0 admits them all at
once, at `at`). Between phases the occupancy stays at the last target.
Targets only go up — this is admissions, not discharges — and a phase
may not target more beds than the ward has. Beds keep the profiles
from the scenario's `patients` list (or the default mix) when they are
admitted. See `scenarios/ramp-up.json` for a runnable example.

## Bed turnover

When a patient is discharged, the bed is not free at once: it goes
through cleaning first. A bed has three states — `occupied` while a
patient is admitted, `cleaning` after a discharge until turnover
finishes, `available` once it can take a new admission — plus a
fourth, `blocked`, while a bed-blocker event holds a bed that has
finished cleaning (see Bed blocker below). The cleaning
duration is `cleaning_s` seconds, set on the ward (30 by default) or
in the scenario:

```json
{
  "beds": 4,
  "cleaning_s": 10,
  "timeline": [{"at": 0, "beds": 4, "ramp_s": 0}],
  "chaos": [
    {"type": "discharge", "bed": 1, "at": 5},
    {"type": "discharge", "bed": 2, "at": 8}
  ]
}
```

A discharged bed stops emitting readings and cannot be re-admitted
until its cleaning time has elapsed — an admission attempt while
cleaning raises an error. A scenario timeline does not pull a bed out
of cleaning either: it refills the bed on the first tick after
turnover finishes, so a discharge followed by a refill tests exactly
the gap a real ward has. A new admission starts with fresh vitals, so
the previous patient's readings and alarms do not carry over, and a
discharge clears the patient's active alarms.

Every snapshot carries a `"turnover"` object with the per-bed state,
when a cleaning bed becomes available, how many turnovers each bed
has had, and the total cleaning time per bed, plus ward totals
(`occupied`, `cleaning`, `available`, `total_turnovers`,
`total_cleaning_s`). The same summary is served by `GET /turnover`.
Offline beds in a snapshot also carry their state (`"cleaning"` or
`"available"`). See `scenarios/turnover.json` for a runnable example:
bed 1 discharges at 5 s and is refilled at 15 s, bed 2 discharges at
8 s and is refilled at 18 s.

## Medication administration

Each patient can have scheduled medications, set per patient in the
scenario:

```json
{"bed": 0, "profile": "stable",
 "meds": [{"name": "metoprolol", "every_s": 3600,
           "first_at": 0, "grace_s": 600}]}
```

A dose due at `t` is administered 30 seconds later with a full
roster, slowed by the same staffing load factor that slows alarm
acknowledgement — so a thin night shift delays medication too. A dose
given more than 300 seconds after it was due counts as late; a dose
whose administration would land past `due + grace_s` (600 seconds by
default) is missed instead, and the miss raises a `missed_dose` alarm
on the bed until that medication's next dose is given. A discharge
clears the patient's medication state, and a new admission starts
with a fresh schedule.

Some medication pairs interact. A small table of known pairs
(warfarin + aspirin, metoprolol + verapamil, insulin + metoprolol,
lisinopril + spironolactone, digoxin + furosemide) produces warnings
in the medication summary — warnings only, the doses still happen,
because a simulator should surface the risk, not decide the
prescription.

Every snapshot carries a `"meds"` object with the per-bed schedules,
warnings, given/late/missed counts, and ward totals. The same
summary is served by `GET /meds`. See `scenarios/meds.json` for a
runnable example: bed 0 is on warfarin and aspirin, bed 1 on
time-critical insulin with a 60-second grace window, bed 3 on
lisinopril and spironolactone. Over a seeded 7200-tick run the day
shift gives every dose, the night shift (one nurse for twelve beds)
misses the insulin dose, and 2 interaction warnings are raised.

## Pharmacy stockouts

A `stockout` chaos event makes one medication unavailable for a
window:

```json
{"type": "stockout", "med": "insulin", "bed": 1, "at": 5, "duration": 3000}
```

A dose of that medication that falls due while the stockout is active
is skipped at once — it is never queued for administration. The
skipped dose is recorded in the dose history with status `stockout`
(`admin_t` null), counted separately in the per-bed dose counts and
the ward `total_stockout`, and it raises a `missed_dose` alarm on the
bed until that medication's next dose is given, exactly like a dose
missed for staffing reasons. The per-bed summary also lists the
medications currently stocked out (`"stockouts"`), so a client can
tell a skipped dose from a staffing miss. Doses already pending when
the stockout starts still resolve normally; only doses that fall due
inside the window are skipped. See `scenarios/stockout.json` for a
runnable example: over a seeded 3700-tick run the insulin doses due
at 1200 s and 2400 s are skipped while the pharmacy is out, the
doses due at 0 s and 3600 s are given, and the metoprolol on the
other bed is unaffected.

## Slow sensor drift

A `sensor_drift` chaos event makes one or more beds' sensors
slowly miscalibrate:

```json
{"type": "sensor_drift", "bed": 0, "at": 5, "duration": 60,
 "drift": {"spo2": -0.15, "heart_rate": 0.5}}
```

While the event is active, each target bed's bias for those vitals
grows by `rate * dt` every tick — SpO2 reading 0.15 lower every
second, heart rate 0.5 higher — so the reported reading creeps
away from the patient's true vitals. The bias is a property of
the sensor, not the patient: the monitor's stored vitals stay
true, and only the reading it reports — and the alarms and NEWS2
score computed from it — see the drift. A runaway drift saturates
at the edge of the plausible envelope (SpO2 never reports above
100, heart rate never below 30), so the ward never shows a reading
a real monitor could not. The bias persists after the event ends,
and a new admission recalibrates the sensor, so a fresh patient
starts clean — though a still-active drift event starts drifting
them again from zero on the next tick.

The point is the creep: a step change trips alarms at once, but a
drift makes the NEWS2 score climb one point at a time and flips
discharge-readiness off only when the reported vitals finally cross
a band — the failure mode a ward's early-warning and discharge
software has to catch gradually, not at once. Every reading
carries its bed's current bias (`"sensor_drift"`, empty while the
sensor is clean), every snapshot carries a `"sensor_drift"` object
with the per-bed biases, how many beds are drifting, and the
largest absolute bias per vital, served on its own by
`GET /sensor-drift` and carried in every WebSocket frame, and the
run summary (`--summary`) reports the same totals from the last
tick. See `scenarios/sensor-drift.json` for a runnable example:
over a seeded 70-tick run bed 0's SpO2 bias reaches -9.0 and its
heart-rate bias +30.0, its NEWS2 creeps 0, 1, 2, 4, 5 to medium
risk, a `low_spo2` alarm raises at 47 s, and it stops being
discharge-ready on the same tick after flagging ready at 5 s,
while bed 1 stays at NEWS2 0.

## Staff shortage

A `staff_shortage` chaos event takes staff off the effective
roster for a window — a nurse calling in sick mid-shift:

```json
{"type": "staff_shortage", "at": 10, "duration": 30,
 "shortage": {"nurse": 1}}
```

While the event is active, that many staff are gone: the
nurse-to-patient ratio rises and care slows exactly as a thin
roster would — alarms take longer to acknowledge, routine
vitals checks slip later, and medication doses land later,
all through the same load factor the staffing model already
uses. When the window ends the roster is whole again and the
load factor drops straight back. Overlapping shortage events
add up, so two sick calls for one nurse each lose two nurses,
and losing the whole roster leaves the ward with no nurse at
all (load factor 4.0). The staffing summary carries the
current shortage (`"shortage"`, empty when the roster is
whole) alongside the rostered staff and the escalation
nurses, in every snapshot, WebSocket frame, `GET /staffing`,
and the run summary (`--summary`). Only lost nurses change
the modelled care: a lost doctor or tech is recorded in the
summary but slows nothing, because the model keys response
times off nurses alone. See `scenarios/staff-shortage.json`
for a runnable example: over a seeded 70-tick run one nurse
is out from 10 s to 40 s during an alarm storm on beds 0-2,
the load factor sits at 1.5 for the window and 1.0 either
side of it, and all 15 storm alarms are acknowledged in
45.0 s on average instead of 30.0 s.

## Staff-shortage hooks

A nurse calling in sick is the moment a ward most needs the
outside world to hear about it — the roster is about to go
thin, alarms are about to take longer to acknowledge and
vitals checks are about to slip, and the ward will stay thin
until the roster is whole again — so the hook makes sure
something outside the ward hears about it. A ward that wants
the outside world to hear about that moment — a dashboard, a
pager, an on-call manager — configures staff-shortage hooks,
the same channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort, never-fatal
terms:

```json
{"staff_shortage_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `staff_shortage_started` fires once, in the
tick the staff call in sick, with the shortage window (`"at"`,
`"ends"`, `"duration"`), the beds it covers — a shortage is
ward-wide, so every bed — and the shortage itself, the staff
lost by role. `staff_shortage_ended` fires once, in the tick
the roster comes whole again, with the same window. A ward
that stays thin for thirty ticks fires once, not thirty times,
and a second sick call fires again — the start and end are
per event, not per run. An in-process callback gets the same
payloads in the tick the event fires (Python API only — a
scenario file cannot hold a callable), so scenario code can
log or escalate on the sick call directly. Each event records
whether the hook was invoked (`"hook_invoked"`, False with
no hooks) and any synchronous error (`"hook_errors"`), and
the staffing summary carries the event totals
(`"event_count"`, the full `"events"` history) and the ward
staff-shortage-hook totals (`"staff_shortage_hooks"`: whether
any hook is configured, how many deliveries were invoked, how
many failed, how many retries were spent, and how many
deliveries eventually landed) — in `GET /staffing`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2 hooks apply
— a failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records `"hook_retries"`
and `"hook_final_status"` alongside `"hook_invoked"`. Hooks
are off by default, so a ward with none configured behaves
exactly as before. See `scenarios/staff-shortage-hooks.json`
for a runnable example: over a seeded 70-tick run the same
ward as `staff-shortage.json` loses one nurse at 10 s and
gets them back at 40 s — POSTed to the configured webhook,
with 2 hook deliveries invoked and 0 failed against a stub
server.

## Partition hooks

A partition is the moment a ward most needs the outside world
to hear about it — and the moment the outside world can least
hear it through the usual channels, because every HTTP endpoint
returns 503 for the whole window: the snapshot, the stream, the
alarms, all of them — so the hook is the one channel that still
works while the ward is cut off. A ward that wants the outside
world to hear about that moment — a dashboard, a pager, an
on-call manager — configures partition hooks, the same channels
as the NEWS2 hooks (webhook and/or in-process callback), on the
same best-effort, never-fatal terms:

```json
{"partition_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `partition_started` fires once, in the tick
the ward is cut off, with the partition window (`"at"`,
`"ends"`, `"duration"`) and the beds it covers — a partition
is ward-wide, so every bed. `partition_ended` fires once, in
the tick the ward reconnects, with the same window. A ward
that stays dark for thirty ticks fires once, not thirty times,
and a second partition fires again — the start and end are
per event, not per run. An in-process callback gets the same
payloads in the tick the event fires (Python API only — a
scenario file cannot hold a callable), so scenario code can
log or escalate on the cut-off directly. Each event records
whether the hook was invoked (`"hook_invoked"`, False with
no hooks) and any synchronous error (`"hook_errors"`), and
the partition summary carries the current state
(`"partitioned"`), the event totals (`"event_count"`, the full
`"events"` history) and the ward partition-hook totals
(`"partition_hooks"`: whether any hook is configured, how
many deliveries were invoked, how many failed, how many
retries were spent, and how many deliveries eventually
landed) — in `GET /partition`, every snapshot and WebSocket
frame, and the run summary (`--summary`). The same retry
rules as the NEWS2 hooks apply — a failed webhook POST is
retried with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and `"hook_final_status"`
alongside `"hook_invoked"`. Hooks are off by default, so a
ward with none configured behaves exactly as before. See
`scenarios/partition-hooks.json` for a runnable example: over
a seeded 70-tick run the ward is cut off at 10 s and back at
40 s — POSTed to the configured webhook, with 2 hook
deliveries invoked and 0 failed against a stub server.

## Dropout hooks

A monitor going dark is the moment a bed stops reporting —
and the moment the outside world most needs to hear about
it, because the bed's readings simply stop arriving with no
alarm to explain why. A ward that wants the outside world
to hear about that moment — a dashboard, a pager, an
on-call manager — configures dropout hooks, the same
channels as the NEWS2 hooks (webhook and/or in-process
callback), on the same best-effort, never-fatal terms:

```json
{"dropout_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `dropout_started` fires once, in the tick
a monitor goes offline, with the dropout window (`"at"`,
`"ends"`, `"duration"`) and the beds it covers — a dropout
is per-bed, so only the beds the event targets. `dropout_ended`
fires once, in the tick the monitor comes back, with the
same window. A monitor that stays dark for thirty ticks
fires once, not thirty times, and a second dropout fires
again — the start and end are per event, not per run. An
in-process callback gets the same payloads in the tick the
event fires (Python API only — a scenario file cannot hold a
callable), so scenario code can log or escalate on the
monitor going dark directly. Each event records whether the
hook was invoked (`"hook_invoked"`, False with no hooks) and
any synchronous error (`"hook_errors"`), and the dropout
summary carries the current state (`"offline_beds"`), the
event totals (`"event_count"`, the full `"events"` history)
and the ward dropout-hook totals (`"dropout_hooks"`: whether
any hook is configured, how many deliveries were invoked,
how many failed, how many retries were spent, and how many
deliveries eventually landed) — in `GET /dropout`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2 hooks
apply — a failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward with
none configured behaves exactly as before. See
`scenarios/dropout-hooks.json` for a runnable example: over
a seeded 70-tick run bed 0's monitor goes dark at 10 s and
comes back at 40 s — POSTed to the configured webhook, with
2 hook deliveries invoked and 0 failed against a stub server.

## Stale hooks

A monitor freezing is the moment a bed stops telling the
truth — and the moment the outside world most needs to
hear about it, because the bed keeps reporting readings
that look live while nothing new has been seen from the
patient since the window opened. A ward that wants the
outside world to hear about that moment — a dashboard, a
pager, an on-call manager — configures stale hooks, the
same channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort, never-fatal
terms:

```json
{"stale_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `stale_started` fires once, in the tick
a monitor freezes on its last reading, with the stale
window (`"at"`, `"ends"`, `"duration"`) and the beds it
covers — a stale window is per-bed, so only the beds the
event targets. `stale_ended` fires once, in the tick the
monitor resumes live readings, with the same window. A
monitor that stays frozen for thirty ticks fires once,
not thirty times, and a second stale window fires again —
the start and end are per event, not per run. An
in-process callback gets the same payloads in the tick the
event fires (Python API only — a scenario file cannot hold
a callable), so scenario code can flag the bed's readings
as untrustworthy directly. Each event records whether the
hook was invoked (`"hook_invoked"`, False with no hooks)
and any synchronous error (`"hook_errors"`), and the
stale summary carries the current state (`"stale_beds"`,
per-bed `"stale_active"` and `"stale_until"`), the event
totals (`"event_count"`, the full `"events"` history) and
the ward stale-hook totals (`"stale_hooks"`: whether any
hook is configured, how many deliveries were invoked, how
many failed, how many retries were spent, and how many
deliveries eventually landed) — in `GET /stale`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2 hooks
apply — a failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward with
none configured behaves exactly as before. See
`scenarios/stale-hooks.json` for a runnable example: over
a seeded 40-tick run bed 0's monitor freezes at 5 s and
resumes live readings at 35 s — POSTed to the configured
webhook, with 2 hook deliveries invoked and 0 failed
against a stub server.

## Alarm-storm hooks

An alarm storm is the moment a ward most needs the outside
world to hear about it — and the moment the ward's own staff
are least able to keep up, because alarms are arriving faster
than anyone can acknowledge them. A storm is recognised from
the alarm traffic itself, whatever caused it: the tick the
ward has raised at least `threshold` alarms inside the
trailing `window_s` seconds — 10 alarms in 60 seconds by
default — a storm starts, and the tick the count inside that
window falls back below the threshold it ends. A ward that
wants the outside world to hear about that moment — a
dashboard, a pager, an on-call manager — configures
alarm-storm hooks, the same channels as the NEWS2 hooks
(webhook and/or in-process callback), on the same
best-effort, never-fatal terms:

```json
{"alarm_storm_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

The detection is configurable per ward, in the scenario,
with `"alarm_storm"` — `{"threshold": 5, "window_s": 30}`
starts a storm on 5 alarms in 30 seconds, while a
threshold above anything the ward ever raises means no
storm ever fires and the ward behaves exactly as before.

Three events fire. `alarm_storm_started` fires once, in the
tick the count crosses the threshold, with the threshold
and window, how many alarms are inside the window, and the
beds that raised them. `alarm_storm_ended` fires once, in
the tick the count falls back below the threshold, with
when the storm started, how long it lasted, the most alarms
ever inside the window during it, how many alarms were
raised in total since it started, and the beds.
`alarm_storm_acknowledged` fires once, in the tick the storm
is recognised as acknowledged — the tick it ends, when its
alarms were already acked, or the tick its last alarm is
acked, when it ended with alarms still pending — with when
the storm started and ended and how long it lasted, its peak
and total raises, how many alarms were acked, when the last
ack landed and how long that took from the storm's start,
and the shift on duty then with how many nurses it had, so
a hook hears not just that the ward has calmed down but
that the nurses have actually caught up. `alarm_storm_slowest_bed`
fires once per bed, in the tick that bed's mean time to ack
across the storms it fully cleared crosses the slowest-bed
alert threshold — with the bed, its mean and longest time,
the threshold, and how many storms it raised in and cleared
— so a hook hears the moment a bed falls behind instead of
having to poll the summary; a bed whose mean drops back
below the threshold fires one `alarm_storm_slowest_bed_cleared`
event in the tick it recovers — with the same payload shape,
the bed, its mean and longest time now below the threshold,
the threshold, and how many storms it raised in and cleared —
so a hook hears the recovery too, and the bed is re-armed and
fires again if it crosses later. The same two events fire
per shift as well: `alarm_storm_slowest_bed_by_shift` fires
once per bed per shift, in the tick that bed's mean time to
ack on that shift crosses the threshold — with the shift,
the bed, its mean and longest time on that shift, the
threshold, and how many storms it cleared there — so a hook
hears the moment a bed falls behind on nights even when it
is already slow ward-wide, and
`alarm_storm_slowest_bed_by_shift_cleared` fires in the
tick its mean on that shift drops back below the threshold,
with the same payload shape, re-arming the alert for that
shift. A storm
that stays open for sixty ticks fires once, not sixty
times, and a second burst fires again — the detector
re-arms when the trailing count falls back below the
threshold. An in-process callback gets the same payloads
in the tick the event fires (Python API only — a scenario
file cannot hold a callable), so scenario code can log or
escalate on the storm directly. Each event records whether
the hook was invoked (`"hook_invoked"`, False with no
hooks) and any synchronous error (`"hook_errors"`), and
the alarm-storm summary carries the current state
(`"storm_active"`, `"started_t"`, `"alarms_in_window"`),
the detection settings (`"threshold"`, `"window_s"`), the
event totals (`"event_count"`, the full `"events"` history)
and the ward alarm-storm-hook totals
(`"alarm_storm_hooks"`: whether any hook is configured,
how many deliveries were invoked, how many failed, how
many retries were spent, and how many deliveries
eventually landed) — in `GET /alarm-storm`, every snapshot
and WebSocket frame, and the run summary (`--summary`).
The same retry rules as the NEWS2 hooks apply — a failed
webhook POST is retried with backoff up to `"max_retries"`
times, and the event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`. Hooks are
off by default, so a ward with none configured behaves
exactly as before — the storm is still detected and
recorded, it just pages nobody. The detector counts only
the alarms the bed monitors raise (the same alarms
`GET /alarms` serves); wait-time alarms from the triage
queue are not counted. See
`scenarios/alarm-storm-hooks.json` for a runnable example:
over a seeded 100-tick run the burst on beds 0-2 starts
the storm at 12 s, when the 10th alarm in 60 s lands, and
ends it at 73 s, once the burst has aged out of the window
— 15 alarms raised in total, the last of them acked at 43 s,
so the storm is recognised as acknowledged at 73 s, 31.0 s
after it started, with the day shift and its 3 nurses —
POSTed to the configured webhook, with 3 hook deliveries
invoked and 0 failed against a stub server. See
`scenarios/alarm-storm-ack-hooks.json` for the same burst on
a thin roster of one nurse for twelve beds: the storm ends
at 73 s with all 15 alarms still pending, so the
acknowledged event fires only at 103 s, 91.0 s after the
storm started. See
`scenarios/alarm-storm-ack-slowest-bed-hooks.json` for the
burst twice with a 30.0 s mean-ack threshold: beds 1 and 2
average 30.5 s and each fire their slowest-bed event at
158 s, when the second storm's acks push their mean over the
threshold — 8 hook deliveries invoked and 0 failed against
a stub server over a seeded 220-tick run. See
`scenarios/alarm-storm-ack-slowest-bed-cleared-hooks.json`
for four bursts with a 20.0 s threshold: beds 1 and 2 alert
at 47 s, recover to a 15.0 s mean and each fire their
cleared event at 167 s, then fall behind again and fire
again at 377 s — 20 hook deliveries invoked and 0 failed
against a stub server over a seeded 500-tick run. Every
crossing and clearing is also recorded per bed as an alert
episode — when the bed crossed, its mean and longest time
then, the threshold, and when it cleared (null while still
open) — in `slowest_bed_alert_history`, grouped per bed, in
the alarm-storm summary, every snapshot and WebSocket
frame, a `GET /alarm-storm` endpoint, and the run summary.
See `scenarios/alarm-storm-ack-slowest-bed-history.json`
for the same four bursts with a 20.0 s threshold and no
hooks: six episodes over a seeded 500-tick run — bed 0
crosses once at 43 s at a 26.0 s mean and never recovers,
beds 1 and 2 cross at 47 s at 30.0 s, recover at 167 s at
a 15.0 s mean, then cross again at 377 s at a 22.5 s mean,
and bed 3 crosses once at 198 s at 31.0 s.

## Alarm-storm acknowledgement

A storm ending does not mean the ward has caught up — the
nurses on duty still have to acknowledge every alarm the
storm raised, one by one, after the staffing delay. The
ward tracks that: a storm is acknowledged when its last
alarm is acked, and `time_to_ack_s` measures from the
storm's start to that ack. Each storm's record carries when
it started and ended, how many alarms it raised and how
many of them have been acked, how many were still pending
when it ended, and — once acknowledged — when the last ack
landed and how long it took, with the shift on duty then
and how many nurses it had. The record also times each bed
separately (`"bed_acks"`): how many of that bed's storm
alarms have been raised, acked, and are still pending,
when that bed's last ack landed, and how long that took
from the storm's start — null while any of its alarms is
still pending, so a dashboard can see which bed's alarms
the nurses cleared last. A bed whose alarms were all acked
before the storm started times at zero, like the storm
itself. The summary also totals the per-bed times across
storms (`"bed_ack_totals"`): how many storms each bed
raised in, how many of its storm alarms were raised,
acked, and are still pending, and the mean and longest
time it took to clear a storm's alarms — counting only
the storms it fully cleared, null while none of its
storms has fully cleared — so a dashboard can see which
bed is slowest to clear over a whole run, not just
inside one storm. The same totals are also split by bed
and shift (`"bed_ack_totals_by_shift"`): one list per
shift, day then night, each entry naming the bed, how
many storms it cleared on that shift, how many of its
storm alarms were raised and acked there, and the mean
and longest time it took to clear them — so a dashboard
can see which bed is slowest on which shift over a whole
run without querying each combination. A storm counts
for a bed on a shift only once that bed's alarms are all
acked, so a bed with alarms still pending in a storm
counts for neither shift yet, and a storm that straddles
a shift change counts for the shift that cleared each
bed. And a ward that wants to hear about
the bed falling behind without polling those totals sets
a slowest-bed threshold on the storm detection config:

```json
{"alarm_storm": {"slowest_bed_alert_threshold_s": 30.0}}
```

While the threshold is set, any bed whose mean time to
ack across the storms it fully cleared is above it is
listed in `"slowest_bed_alerts"` — the bed, its mean and
longest time, the threshold, and how many storms it
raised in and cleared — in `GET /alarm-storm`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The threshold is off (null) by default,
and a bed with no fully-cleared storm never alerts,
however slow its still-open storms look, because its
mean is null. See
`scenarios/alarm-storm-ack-slowest-bed.json` for a
runnable example: over a seeded 220-tick run the same
burst twice leaves bed 0 averaging 26.0 s and quiet,
while beds 1 and 2 average 30.5 s and alert against a
30.0 s threshold. And a ward that wants nights judged
more leniently than days sets a threshold per shift:

```json
{"alarm_storm": {"slowest_bed_alert_threshold_s": 30.0, "slowest_bed_alert_threshold_s_by_shift": {"night": 32.0}}}
```

Each shift's per-shift alerts in
`"slowest_bed_alerts_by_shift"` — and the
`alarm_storm_slowest_bed_by_shift` and
`alarm_storm_slowest_bed_by_shift_cleared` hook events,
and the per-shift alert history — are judged against
that shift's own threshold, falling back to the
ward-wide threshold where a shift is left null, so
nights, with a thinner roster, can let a bed average
31.0 s without paging while days, on the ward-wide
30.0 s, would page it. A per-shift threshold alone,
with the ward-wide threshold off, still pages its
shift. The summary reports the resolved threshold for
each shift in
`"slowest_bed_alert_threshold_s_by_shift"`, so the
figure a dashboard reads is the one the alerts
actually use. A ward that wants one bed judged on its
own — a side room that always runs slow — sets a
threshold per bed instead:

```json
{"alarm_storm": {"slowest_bed_alert_threshold_s": 30.0, "slowest_bed_alert_threshold_s_by_bed": {"1": 32.0}}}
```

Each bed's ward-wide alert in `"slowest_bed_alerts"`
— and the `alarm_storm_slowest_bed` and
`alarm_storm_slowest_bed_cleared` hook events, and the
alert history — is judged against that bed's own
threshold, falling back to the ward-wide threshold
where a bed is left out or null, so bed 1 can average
30.5 s without paging while bed 2, on the ward-wide
30.0 s, pages. A per-bed threshold alone, with the
ward-wide threshold off, still pages its bed, and a
bed's own threshold also wins over a per-shift one for
that bed's per-shift alerts. The summary reports the
resolved threshold for each bed in
`"slowest_bed_alert_threshold_s_by_bed"`. See
`scenarios/alarm-storm-ack-slowest-bed-by-shift-thresholds.json`
for a runnable example: the same two storms across the
shift change leave beds 1 and 2 alerting ward-wide at
30.5 s, but neither shift pages — their day mean is
exactly 30.0 s and their night mean is 31.0 s, below
the 32.0 s night threshold. See
`scenarios/alarm-storm-ack-slowest-bed-by-bed-thresholds.json`
for a runnable example of the per-bed kind: the same
two storms across the shift change leave bed 2
alerting ward-wide at 30.5 s and under night at
31.0 s, while bed 1, at the same means, stays quiet
against its own 32.0 s threshold. See
`scenarios/alarm-storm-ack-slowest-bed-by-bed-and-shift-thresholds.json`
for a runnable example of the per-bed-per-shift kind:
the same two storms across the shift change leave
beds 1 and 2 alerting ward-wide at 30.5 s, but bed 1
stays quiet on nights — its 31.0 s night mean is below
its own 32.0 s night threshold — while bed 2 pages
there at 31.0 s against the ward-wide 30.0 s. The
ward-wide alert never uses a per-bed-per-shift
threshold, having no shift to judge by. The `alarm_storm_acknowledged` hook event carries
the same per-bed times. The summary totals it up:
how many storms there have been, how many are
acknowledged and how many are not, and the mean and
longest time to ack — in `GET /alarm-storm`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). A storm that is still open is listed with
no end and its ack still in progress, and one the run
ends before its alarms are acked stays unacknowledged.
See `scenarios/alarm-storm-ack.json` for a runnable
example: over a seeded 100-tick run the burst on beds 0-2
starts the storm at 12 s and ends it at 73 s, and the
storm is acknowledged at 43 s — 31.0 s after it started,
with 0 alarms still pending when it ended — while the
same storm on a thin roster of one nurse for twelve beds
ends with all 15 alarms still pending and takes 91.0 s
to acknowledge.

## Bed blocker

A `bed_blocker` chaos event takes a bed out of use for a window —
a bed awaiting a porter to move its patient, an isolation clean
after an infectious patient, or an equipment fault on the bed
itself:

```json
{"type": "bed_blocker", "bed": 1, "at": 5, "duration": 20,
 "reason": "porter"}
```

While the event is active, the bed cannot take a new admission —
a scenario timeline will not admit to it, the triage queue skips
it even when it has finished cleaning, and a live admission is
refused — and its patient cannot be discharged: a discharge
attempted while blocked, whether a chaos `discharge` event or a
planned discharge order due inside the window, is held, and goes
through on the very tick the block ends. The wait is recorded as
a discharge delay, exactly like a discharge held behind a full
cleaning roster, so the delay shows up in the per-bed turnover
totals, the discharge summary, and the run summary. A blocked
bed that has finished cleaning reports state `"blocked"` in the
turnover summary instead of `"available"`, so a client can tell
a bed that is free from one that is free but unusable. Every
snapshot carries a `"bed_blocker"` object with the per-bed block
state — whether it is blocked, why, and when the block ends —
and whether a discharge is still waiting on it, plus ward totals
(how many beds are blocked, how many discharges are held, and
how many the run has held), served on its own by
`GET /bed-blocker` and carried in every WebSocket frame, and the
run summary (`--summary`) reports the same totals from the last
tick. See `scenarios/bed-blocker.json` for a runnable example:
over a seeded 40-tick run bed 1 waits for a porter from 5 s to
25 s, so its discharge at 10 s is held until 25 s (15 s late),
and bed 3 finishes cleaning at 15 s but is blocked for an
isolation clean until 30 s, so the waiting triage patient takes
bed 2 when it frees at 20 s instead, after waiting 20 s.

## Bed-blocker hooks

A bed going out of use is the moment a ward most needs the
outside world to hear about it — the bed cannot take a new
admission and its patient cannot be discharged until the block
clears, so the ward is about to hold a discharge and turn a
patient away from a bed that looks free — so the hook makes
sure something outside the ward hears about it before the
block has done its worst. A ward that wants the outside world
to hear about that moment — a dashboard, a pager, an
escalation policy — configures bed-blocker hooks, the same
channels as the NEWS2 hooks (webhook and/or in-process
callback), on the same best-effort, never-fatal terms:

```json
{"bed_blocker_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `bed_blocker_started` fires once, in the
tick the bed goes out of use, with the block window (`"at"`,
`"ends"`, `"duration"`), the beds it targets, and the block
reason. `bed_blocker_ended` fires once, in the tick the bed
comes back, with the same window. A bed blocked for twenty
ticks fires once, not twenty times, and a second block fires
again — the start and end are per event, not per run. An
in-process callback gets the same payloads in the tick the
event fires (Python API only — a scenario file cannot hold a
callable), so scenario code can log or escalate on the block
starting directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the bed-blocker
summary carries the event totals (`"event_count"`, the full
`"events"` history) and the ward bed-blocker-hook totals
(`"bed_blocker_hooks"`: whether any hook is configured, how
many deliveries were invoked, how many failed, how many
retries were spent, and how many deliveries eventually landed)
— in `GET /bed-blocker`, every snapshot and WebSocket frame,
and the run summary (`--summary`). The same retry rules as the
NEWS2 hooks apply — a failed webhook POST is retried with
backoff up to `"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/bed-blocker-hooks.json` for a runnable example:
over a seeded 40-tick run the same ward as
`bed-blocker.json` blocks bed 1 at 5 s and bed 3 at 12 s,
and unblocks them at 25 s and 30 s — POSTed to the
configured webhook, with 4 hook deliveries invoked and 0
failed against a stub server.

## Oxygen outage

An `oxygen_outage` chaos event fails the ward's oxygen supply for a
window — a manifold fault, an empty bulk tank, a cut line — so the
patients on oxygen lose the gas that was keeping them saturated:

```json
{"type": "oxygen_outage", "at": 5, "duration": 30,
 "oxygen": {"rate": 0.5, "floor": 82.0, "recovery_rate": 1.0}}
```

While the event is active, a patient on oxygen loses `rate` SpO2
points every second, down to `floor`, and recovers at
`recovery_rate` points a second once the supply returns. The fall
is a real desaturation, not a sensor error: unlike `sensor_drift`,
which lies about the reading while the patient is fine, the outage
moves the patient's true SpO2, so the low_spo2 alarm raises, the
NEWS2 score climbs, trend alerts fire, and deterioration episodes
open exactly as they would for a patient genuinely deteriorating —
and a bed stops being discharge-ready while it is desaturating. A
patient not on oxygen is untouched: they have no supply to lose,
so the same event leaves them at NEWS2 0 while their neighbour
falls. Without `bed`/`beds` the outage is ward-wide, like a
partition: the supply serves the whole ward. The deficit is
deterministic — pure arithmetic on the tick, no RNG — so a seeded
run reproduces it exactly, and a new admission starts fully
saturated (an outage still running starts desaturating them again
from zero). Every reading carries its bed's current deficit as
`"oxygen_deficit"`, every snapshot carries an `"oxygen_outage"`
object with the per-bed outage state — whether the supply is down,
when it returns, and how many SpO2 points each patient has lost —
and ward totals (how many patients are on oxygen, how many are
desaturating, and the largest loss), served on its own by
`GET /oxygen-outage` and carried in every WebSocket frame, and the
run summary (`--summary`) reports the same totals from the last
tick. See `scenarios/oxygen-outage.json` for a runnable example:
over a seeded 70-tick run bed 0 (stable, on oxygen) falls from
SpO2 95 to 82.95 as its deficit ramps to 13.84, raises a low_spo2
alarm at 19 s, peaks at NEWS2 4 (medium), and is fully recovered
by 50 s; bed 2 (hypoxic, on oxygen) sits on the 82.0 floor from
21 s with NEWS2 6 (medium); bed 1 (stable, not on oxygen) is
untouched by the outage — its deficit stays 0.0 throughout.

## Oxygen-outage hooks

An oxygen outage is the moment a ward most needs the outside
world to hear about it — the supply has failed, and a patient is
falling towards the lowest saturation the outage can push them
to — so the hook makes sure something outside the ward hears
about it. A ward that wants the outside world to hear about that
moment — a dashboard, a pager, an escalation policy — configures
oxygen-outage hooks, the same channels as the NEWS2 hooks
(webhook and/or in-process callback), on the same best-effort,
never-fatal terms:

```json
{"oxygen_outage_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Three events fire. `oxygen_outage_started` fires once, in the
tick the supply fails, with the outage window (`"at"`,
`"ends"`, `"duration"`), the beds it targets, and the outage's
rate, floor, and recovery rate. `oxygen_outage_ended` fires
once, in the tick the supply returns, with the same window.
`oxygen_spo2_floor_hit` fires once per patient per outage, in
the tick their deficit first reaches the floor — with the bed,
the SpO2 they are sitting on, the floor, and the deficit that
got them there — so a hook can escalate on the floor hit: the
patient has hit the lowest saturation the outage can push them
to, and the low_spo2 alarm and NEWS2 climb from here are the
outage doing its worst. A patient who sits on the floor for
twenty ticks fires once, not twenty times, and a second outage
fires again once the deficit has recovered to zero. An
in-process callback gets the same payloads in the tick the event
fires (Python API only — a scenario file cannot hold a
callable), so scenario code can log or escalate on the floor hit
directly. Each event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any synchronous
error (`"hook_errors"`), and the oxygen-outage summary carries
the event totals (`"event_count"`, the full `"events"` history)
and the ward oxygen-outage-hook totals
(`"oxygen_outage_hooks"`: whether any hook is configured, how
many deliveries were invoked, how many failed, how many retries
were spent, and how many deliveries eventually landed) — in
`GET /oxygen-outage`, every snapshot and WebSocket frame, and the
run summary (`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried with backoff up
to `"max_retries"` times, and the event records `"hook_retries"`
and `"hook_final_status"` alongside `"hook_invoked"`. Hooks are
off by default, so a ward with none configured behaves exactly
as before. See `scenarios/oxygen-outage-hooks.json` for a
runnable example: over a seeded 70-tick run the same ward as
`oxygen-outage.json` starts its outage at 5 s, bed 2 hits the
floor at 21 s, bed 0 hits it at 34 s, and the supply returns at
35 s — POSTed to the configured webhook, with 4 hook deliveries
invoked and 0 failed against a stub server.

## Power outage

A `power_outage` chaos event fails the ward's mains power for a
window — a tripped breaker, a cut feed, a generator that did not
start — so the bedside monitors lose the power that was running
them:

```json
{"type": "power_outage", "at": 5, "duration": 30,
 "power": {"battery_s": 10, "reboot_s": 5}}
```

While the outage is active, a monitor runs on battery backup
for `battery_s` seconds: it keeps emitting readings, flagged
`"on_battery"`, so a client can see the ward is on borrowed
time. Once the battery dies the monitor goes dark — no reading
at all, alarms neither raise nor clear, exactly like a monitor
that dropped out — and it stays dark until power returns and it
has rebooted, `reboot_s` seconds later; a monitor whose battery
never died is back on mains at once. The patient is untouched:
unlike `oxygen_outage`, which really desaturates a patient, the
power failure is a monitoring failure, not a clinical one — the
vitals keep walking, unseen, and the walk resumes from where it
was when the monitor comes back, so a client that watches the
NEWS2 history sees a hole, not a jump. Without `bed`/`beds` the
outage is ward-wide, like a partition: the mains serves the whole
ward. The battery drains on wall-clock time from when power
first failed, so a bed that is offline or stale still runs its
battery down, and a new admission starts with a live monitor
but the same deadline — the UPS does not recharge because the
patient changed. Every reading carries whether its monitor is on
battery (`"on_battery"`), a dark bed appears offline with
`"power_dark": true`, every snapshot carries a `"power_outage"`
object with the per-bed outage state — whether the mains is down,
when it returns, whether the monitor is on battery, dark, or
rebooting, and how many ticks this stay it has been dark — and
ward totals (how many monitors are on battery, how many are
dark, how many are rebooting, and the ward's total dark ticks),
served on its own by `GET /power-outage` and carried in every
WebSocket frame, and the run summary (`--summary`) reports the
same totals from the last tick. See `scenarios/power-outage.json`
for a runnable example: over a seeded 70-tick run every monitor
runs on battery from 5 s to 14 s, goes dark at 15 s, reboots
while power is back from 35 s, and is back on mains at 40 s —
45 readings, 10 on battery, and 25 dark ticks a bed, 75 dark
ticks across the ward — and no alarm raises or clears while the
ward is dark: the hypoxic bed's low_spo2 episode cleared at
11 s, before the outage, and the next one raises at 60 s, after
the monitors came back.

## Network outage

A `network_outage` chaos event cuts the ward's link to the
central station / EHR for a window — a dead switch, a cut
cable, a failed VPN — so the bedside monitors cannot report
their readings:

```json
{"type": "network_outage", "at": 5, "duration": 30,
 "network": {"backlog_cap": 10}}
```

While the outage is active, a monitor keeps taking readings —
the vitals keep walking, the alarms keep raising locally, the
NEWS2 score keeps being computed — but none of it reaches the
central station: every reading is flagged `"delivered": false`
and buffered in a per-bed backlog, and every alarm raised
while the link is down counts as undelivered instead of
reaching the dashboard. The backlog is the monitor's local
store, capped at `backlog_cap` readings a bed (300 by default,
ten minutes at 1 Hz): when it fills, the oldest buffered
reading drops off and the drop is counted, so a long outage
loses readings instead of growing without bound. On recovery
the backlog syncs at once — the buffered readings and the
undelivered alarms are delivered on the first tick after the
outage ends, the backlog empties, and readings are delivered
live again. Without `bed`/`beds` the outage is ward-wide, like
a partition: the link serves the whole ward. A stale reading
never grows the backlog — it is a repeat, not a new reading —
and a new admission starts with an empty backlog and fresh
counters, though an outage still running starts buffering the
new patient again from zero on the next tick. Every reading
carries whether it was delivered (`"delivered"`), every
snapshot carries a `"network_outage"` object with the per-bed
outage state — whether the link is down, when it returns, how
many readings are buffered, and this stay's buffered / synced /
dropped counts and undelivered alarms — and ward totals (how
many beds are down, the backlog across the ward, and the
buffered, synced, dropped, and alarm totals), served on its own
by `GET /network-outage` and carried in every WebSocket frame,
and the run summary (`--summary`) reports the same totals from
the last tick. One honest limitation: the sync is instant, not
rate-limited — a real EHR backfill would trickle the backlog in
over minutes, but here the whole buffer lands on the first tick
after the link returns. See `scenarios/network-outage.json`
for a runnable example: over a seeded 70-tick run every bed's
link is down from 5 s to 35 s, each bed buffers 30 readings,
its 10-reading backlog holding the last 10 and dropping 20,
and at 35 s the backlog syncs — 10 readings a bed, 30 across
the ward — and readings are delivered live again; the hypoxic
bed's alarm storm at 10 s raises 4 storm alarms, and a
low_spo2 at 33 s makes 5 alarms undelivered until the sync,
while the stable beds raise none.

## Medication stockout

A `medication_stockout` chaos event runs the pharmacy out of
one medication for a window — a supplier delay, a fridge
failure, a miscounted shelf — so the patients on that drug
miss doses and deteriorate off it:

```json
{"type": "medication_stockout", "at": 5, "duration": 55,
 "medication": {"med": "metoprolol",
                "drift": {"heart_rate": 0.5},
                "recovery_rate": 1.0}}
```

Doses of that medication that fall due while the stock is out
are skipped, exactly like a plain `stockout`: recorded in the
dose history with status `stockout`, counted in the medication
metrics, and flagged with a `missed_dose` alarm until the
medication's next dose is given. Doses already pending when the
stock runs out still resolve normally; only doses that fall due
inside the window are skipped. What sets this dimension apart
is the drift: a patient who has actually missed a dose of the
stocked-out drug has their true vitals move by the configured
`drift` rates per second while the stock is out — a missed
beta-blocker lets the heart rate climb, a missed
antihypertensive lets the pressure rise — so the low or high
alarms, the NEWS2 score, trend alerts, and escalations all
respond exactly as they would to a patient genuinely
deteriorating off their drug. It is a real change, not a sensor
error: the drift is added to the patient's walked vitals, like
the oxygen deficit, and the reported reading is still clamped
inside the plausible envelope. A patient prescribed the
medication but with no dose due inside the window misses
nothing and never drifts, and a bed with the drug never
prescribed is untouched. Once the stock returns the drift
shrinks back toward zero at `recovery_rate` per second — the
replenishment is the recovery, so a patient still waiting on
their next dose starts recovering when the stock comes back,
not when the dose is finally given. The drift is cleared on a
new admission, like the oxygen deficit. Every reading carries
its drift (`"med_stockout_drift"`), every snapshot carries a
`"medication_stockout"` object with the per-bed stockout state
— whether the pharmacy is out, which medication, when the
stock returns, and how far each vital has drifted — and ward
totals (how many beds are affected, how many are drifting,
which medications are out, and the largest drift per vital),
served on its own by `GET /medication-stockout` and carried in
every WebSocket frame, and the run summary (`--summary`)
reports the same totals from the last tick. One honest
limitation: the drift has no cap of its own — a very long
stockout of a drug dosed very rarely keeps drifting the patient
until the stock returns, and only the plausible-envelope clamp
on the reported reading bounds it, so a scenario with a long
window should use a modest rate. See
`scenarios/medication-stockout.json` for a runnable example:
over a seeded 130-tick run metoprolol is out from 5 s to 60 s,
the doses due at 10 s and 40 s are skipped, the `missed_dose`
alarm raises at 10 s and clears at 100 s when the next dose is
given, and the patient's heart rate climbs 0.5 bpm a tick from
the first missed dose to +25.0 at 59 s — reading 100.36 with
the NEWS2 heart-rate component at 1 — then recovers 1.0 bpm a
tick once the stock returns and is back to zero at 84 s, while
the control bed, with no metoprolol prescribed, never drifts.

## Pump failure

A `pump_failure` chaos event stops a bedside infusion pump for
a window — an occlusion, a dead battery, a door left open — so
the patient on that bed stops getting their infusion and drifts
off their drug:

```json
{"type": "pump_failure", "at": 5, "duration": 55,
 "pump": {"drift": {"heart_rate": 0.5},
          "recovery_rate": 1.0}}
```

A patient runs an infusion when their scenario entry names one
(`"infusion": "insulin"`), the drug the pump is delivering —
the event itself names no drug, because the pump delivers
whatever its patient is on. While the pump is down, a patient
with an infusion running has their true vitals move by the
configured `drift` rates per second — a stalled insulin infusion
lets the heart rate climb, a stalled noradrenaline infusion lets
the pressure fall — so the low or high alarms, the NEWS2 score,
trend alerts, and escalations all respond exactly as they would
to a patient genuinely deteriorating off their infusion, and a
`pump_failure` alarm raises the tick the pump fails and clears
the tick it restarts. It is a real change, not a sensor error:
the drift is added to the patient's walked vitals, like the
medication-stockout drift, and the reported reading is still
clamped inside the plausible envelope. A bed with no infusion
running has no pump to fail: its pump is down in the summary but
its vitals never move and it never alarms. Once the pump is
running again the drift shrinks back toward zero at
`recovery_rate` per second. The drift is cleared on a new
admission, like the oxygen deficit — and the new patient starts
with no infusion unless one is named for them. Every reading
carries its drift (`"pump_failure_drift"`) and its infusion
(`"infusion"`), every snapshot carries a `"pump_failure"` object
with the per-bed pump state — whether the pump is down, which
infusion it was delivering, when it restarts, and how far each
vital has drifted — and ward totals (how many beds are affected,
how many are drifting, which infusions are stopped, and the
largest drift per vital), served on its own by `GET /pump-failure`
and carried in every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the last tick. One
honest limitation, shared with the medication stockout: the drift
has no cap of its own — a very long failure keeps drifting the
patient until the pump restarts, and only the plausible-envelope
clamp on the reported reading bounds it, so a scenario with a
long window should use a modest rate. See
`scenarios/pump-failure.json` for a runnable example: over a
seeded 130-tick run the pump is down from 5 s to 60 s, the
`pump_failure` alarm raises at 5 s and clears at 60 s, and the
patient's heart rate climbs 0.5 bpm a tick to +27.5 at 59 s —
reading 102.86 with the NEWS2 heart-rate component at 1 — then
recovers 1.0 bpm a tick once the pump restarts and is back to
zero at 87 s, while the control bed, with no infusion running,
never drifts.

## Pump-failure hooks

An infusion pump failing is the moment a ward most needs the
outside world to hear about it — the drug has stopped flowing,
the patient on that bed is about to drift off their infusion,
and the drug will not flow again until the pump restarts — so
the hook makes sure something outside the ward hears about it.
A ward that wants the outside world to hear about that moment
— a dashboard, a pager, a pharmacist — configures pump-failure
hooks, the same channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort, never-fatal
terms:

```json
{"pump_failure_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `pump_failure_started` fires once, in the
tick the pump fails, with the failure window (`"at"`,
`"ends"`, `"duration"`), the beds it targets, and the
failure's pump config — its drift rates and its recovery
rate. `pump_failure_ended` fires once, in the tick the pump
restarts, with the same window. A pump that stays down for
fifty ticks fires once, not fifty times, and a second failure
fires again — the start and end are per event, not per run.
An in-process callback gets the same payloads in the tick the
event fires (Python API only — a scenario file cannot hold a
callable), so scenario code can log or escalate on the pump
failing directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the pump-failure
summary carries the event totals (`"event_count"`, the full
`"events"` history) and the ward pump-failure-hook totals
(`"pump_failure_hooks"`: whether any hook is configured, how
many deliveries were invoked, how many failed, how many
retries were spent, and how many deliveries eventually landed)
— in `GET /pump-failure`, every snapshot and WebSocket frame,
and the run summary (`--summary`). The same retry rules as
the NEWS2 hooks apply — a failed webhook POST is retried with
backoff up to `"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward with
none configured behaves exactly as before. See
`scenarios/pump-failure-hooks.json` for a runnable example:
over a seeded 70-tick run the same ward as
`pump-failure.json` stops bed 0's insulin pump at 5 s and
restarts it at 60 s — POSTed to the configured webhook, with
2 hook deliveries invoked and 0 failed against a stub server.

## Ventilator failure

A `ventilator_failure` chaos event stops a bedside ventilator
for a window — a circuit disconnect, a failed flow sensor, a
power fault in the ventilator itself — so the patient on that
bed loses ventilatory support and drifts off it:

```json
{"type": "ventilator_failure", "at": 5, "duration": 55,
 "ventilator": {"drift": {"spo2": -0.25, "resp_rate": 0.3},
                "recovery_rate": 0.5}}
```

A patient is on a ventilator when their scenario entry says so
(`"ventilator": true`), the way a patient is on oxygen
(`"on_oxygen"`) — a ventilator is support the patient either
has or has not, not a drug with a name. While the ventilator
is down, a patient on one has their true vitals move by the
configured `drift` rates per second — the saturation falls
and the respiratory rate climbs, because the machine that was
breathing for them has stopped — so the low_spo2 and
tachypnea alarms, the NEWS2 score, trend alerts, and
escalations all respond exactly as they would to a patient
genuinely deteriorating off ventilatory support, and a
`ventilator_failure` alarm raises the tick the ventilator
fails and clears the tick it restarts. It is a real change,
not a sensor error: the drift is added to the patient's
walked vitals, like the pump-failure drift, and the reported
reading is still clamped inside the plausible envelope. A bed
with no ventilator has no ventilator to fail: its ventilator
is down in the summary but its vitals never move and it never
alarms. Once the ventilator is running again the drift shrinks
back toward zero at `recovery_rate` per second. The drift is
cleared on a new admission, like the oxygen deficit — and the
new patient starts off the ventilator unless one is named for
them. Every reading carries its drift
(`"ventilator_failure_drift"`) and whether the patient is on a
ventilator (`"ventilator"`), every snapshot carries a
`"ventilator_failure"` object with the per-bed ventilator
state — whether the patient is on a ventilator, whether the
ventilator is down, when it is running again, and how far
each vital has drifted — and ward totals (how many beds have
a patient on a ventilator, how many ventilators are down, how
many beds are drifting, and the largest drift per vital),
served on its own by `GET /ventilator-failure` and carried in
every WebSocket frame, and the run summary (`--summary`)
reports the same totals from the last tick. One honest
limitation, shared with the pump failure: the drift has no cap
of its own — a very long failure keeps drifting the patient
until the ventilator restarts, and only the plausible-envelope
clamp on the reported reading bounds it, so a scenario with a
long window should use a modest rate. See
`scenarios/ventilator-failure.json` for a runnable example:
over a seeded 130-tick run the ventilator is down from 5 s to
60 s, the `ventilator_failure` alarm raises at 5 s and clears
at 60 s, the patient's SpO2 falls 0.25 points a tick to -13.75
at 59 s — reading 82.42 with the NEWS2 SpO2 component at 3 —
and the respiratory rate climbs 0.3 a tick to +16.5 — reading
29.84 with the NEWS2 respiratory-rate component at 3, score 6
(medium) — then both recover 0.5 a tick once the ventilator
restarts and are back to zero at 92 s, while the control bed,
with no ventilator, never drifts.

## Ventilator-failure hooks

A ventilator failing is the moment a ward most needs the
outside world to hear about it — the patient on that bed is
about to drift off ventilatory support, and support will not
return until the ventilator restarts — so the hook makes sure
something outside the ward hears about it. A ward that wants
the outside world to hear about that moment — a dashboard, a
pager, a respiratory therapist — configures ventilator-failure
hooks, the same channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort, never-fatal
terms:

```json
{"ventilator_failure_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `ventilator_failure_started` fires once, in
the tick the ventilator fails, with the failure window
(`"at"`, `"ends"`, `"duration"`), the beds it targets, and
the failure's ventilator config — its drift rates and its
recovery rate. `ventilator_failure_ended` fires once, in the
tick the ventilator restarts, with the same window. A
ventilator that stays down for fifty ticks fires once, not
fifty times, and a second failure fires again — the start and
end are per event, not per run. An in-process callback gets
the same payloads in the tick the event fires (Python API
only — a scenario file cannot hold a callable), so scenario
code can log or escalate on the ventilator failing directly.
Each event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any synchronous
error (`"hook_errors"`), and the ventilator-failure summary
carries the event totals (`"event_count"`, the full
`"events"` history) and the ward ventilator-failure-hook
totals (`"ventilator_failure_hooks"`: whether any hook is
configured, how many deliveries were invoked, how many
failed, how many retries were spent, and how many deliveries
eventually landed) — in `GET /ventilator-failure`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2 hooks apply
— a failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records `"hook_retries"`
and `"hook_final_status"` alongside `"hook_invoked"`. Hooks
are off by default, so a ward with none configured behaves
exactly as before. See
`scenarios/ventilator-failure-hooks.json` for a runnable
example: over a seeded 70-tick run the same ward as
`ventilator-failure.json` stops bed 0's ventilator at 5 s and
restarts it at 60 s — POSTed to the configured webhook, with
2 hook deliveries invoked and 0 failed against a stub server.

## Dialysis failure

A `dialysis_failure` chaos event stops a bedside dialysis
machine for a window — a blood leak, a failed pump, a clotted
dialyser — so the patient on that bed loses renal replacement
and drifts off it:

```json
{"type": "dialysis_failure", "at": 5, "duration": 55,
 "dialysis": {"drift": {"heart_rate": 0.5, "systolic": 0.4},
              "recovery_rate": 0.5}}
```

A patient is on dialysis when their scenario entry says so
(`"dialysis": true`), the way a patient is on a ventilator
(`"ventilator"`) — dialysis is treatment the patient either
has or has not, not a drug with a name. While the machine is
down, a patient on dialysis has their true vitals move by the
configured `drift` rates per second — fluid builds up, so the
systolic pressure climbs and the heart rate climbs with it —
so the alarms, the NEWS2 score, trend alerts, and escalations
all respond exactly as they would to a patient genuinely
deteriorating off renal replacement, and a `dialysis_failure`
alarm raises the tick the machine fails and clears the tick it
restarts. It is a real change, not a sensor error: the drift
is added to the patient's walked vitals, like the
ventilator-failure drift, and the reported reading is still
clamped inside the plausible envelope. A bed not on dialysis
has no machine to fail: its machine is down in the summary
but its vitals never move and it never alarms. Once the
machine is running again the drift shrinks back toward zero
at `recovery_rate` per second. The drift is cleared on a new
admission, like the oxygen deficit — and the new patient
starts off dialysis unless one is named for them. Every
reading carries its drift (`"dialysis_failure_drift"`) and
whether the patient is on dialysis (`"dialysis"`), every
snapshot carries a `"dialysis_failure"` object with the
per-bed dialysis state — whether the patient is on dialysis,
whether the machine is down, when it is running again, and
how far each vital has drifted — and ward totals (how many
beds have a patient on dialysis, how many machines are down,
how many beds are drifting, and the largest drift per vital),
served on its own by `GET /dialysis-failure` and carried in
every WebSocket frame, and the run summary (`--summary`)
reports the same totals from the last tick. One honest
limitation, shared with the ventilator failure: the drift has
no cap of its own — a very long failure keeps drifting the
patient until the machine restarts, and only the
plausible-envelope clamp on the reported reading bounds it,
so a scenario with a long window should use a modest rate.
See `scenarios/dialysis-failure.json` for a runnable example:
over a seeded 130-tick run the machine is down from 5 s to
60 s, the `dialysis_failure` alarm raises at 5 s and clears
at 60 s, the patient's heart rate climbs 0.5 bpm a tick to
+27.5 at 59 s — reading 102.86 with the NEWS2 heart-rate
component at 1 — and the systolic pressure climbs 0.4 a tick
to +22.0 — reading 132.3 — then both recover 0.5 a tick once
the machine restarts, the systolic drift gone at 104 s and
the heart rate back to zero at 115 s, while the control bed,
not on dialysis, never drifts.

## Dialysis-failure hooks

A dialysis machine failing is the moment a ward most needs
the outside world to hear about it — the patient on that bed
is about to drift off renal replacement, fluid building up
while the machine is down, and treatment will not return
until the machine restarts — so the hook makes sure
something outside the ward hears about it. A ward that wants
the outside world to hear about that moment — a dashboard, a
pager, a renal nurse — configures dialysis-failure hooks,
the same channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort, never-fatal
terms:

```json
{"dialysis_failure_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `dialysis_failure_started` fires once, in
the tick the dialysis machine fails, with the failure window
(`"at"`, `"ends"`, `"duration"`), the beds it targets, and
the failure's dialysis config — its drift rates and its
recovery rate. `dialysis_failure_ended` fires once, in the
tick the machine restarts, with the same window. A machine
that stays down for fifty ticks fires once, not fifty times,
and a second failure fires again — the start and end are per
event, not per run. An in-process callback gets the same
payloads in the tick the event fires (Python API only — a
scenario file cannot hold a callable), so scenario code can
log or escalate on the machine failing directly. Each event
records whether the hook was invoked (`"hook_invoked"`,
False with no hooks) and any synchronous error
(`"hook_errors"`), and the dialysis-failure summary carries
the event totals (`"event_count"`, the full `"events"`
history) and the ward dialysis-failure-hook totals
(`"dialysis_failure_hooks"`: whether any hook is configured,
how many deliveries were invoked, how many failed, how many
retries were spent, and how many deliveries eventually
landed) — in `GET /dialysis-failure`, every snapshot and
WebSocket frame, and the run summary (`--summary`). The same
retry rules as the NEWS2 hooks apply — a failed webhook POST
is retried with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and `"hook_final_status"`
alongside `"hook_invoked"`. Hooks are off by default, so a
ward with none configured behaves exactly as before. See
`scenarios/dialysis-failure-hooks.json` for a runnable
example: over a seeded 70-tick run the same ward as
`dialysis-failure.json` stops bed 0's dialysis machine at 5 s
and restarts it at 60 s — POSTed to the configured webhook,
with 2 hook deliveries invoked and 0 failed against a stub
server.

## Cardiac arrest

A `cardiac_arrest` chaos event stops a patient's heart beating
effectively for a window — so the patient drifts off a beating
heart:

```json
{"type": "cardiac_arrest", "at": 5, "duration": 55,
 "cardiac_arrest": {"drift": {"heart_rate": -1.0, "spo2": -0.25,
                              "resp_rate": -0.3},
                    "recovery_rate": 0.5}}
```

Any patient can arrest: there is no device to be on, so no
patient flag gates the event — which patient is affected is
the event's target beds, and a bed the event does not target
is untouched. While the arrest runs, the patient's true vitals
move by the configured `drift` rates per second — the heart
rate falls toward asystole, the saturation falls as no blood
is moving, and the respiratory rate falls as breathing stops
— so the bradycardia and low_spo2 alarms, the NEWS2 score,
trend alerts, and escalations all respond exactly as they
would to a patient genuinely arresting, and a
`cardiac_arrest` alarm raises the tick the arrest starts and
clears the tick it ends. It is a real change, not a sensor
error: the drift is added to the patient's walked vitals,
like the dialysis-failure drift, and the reported reading is
still clamped inside the plausible envelope — a long arrest
at a steep rate holds the heart rate at the 30 bpm floor
rather than reporting something no monitor would ever show.
Once the arrest is over the drift shrinks back toward zero
at `recovery_rate` per second, the return of spontaneous
circulation. The drift is cleared on a new admission, like
the oxygen deficit — and an arrest still running starts
drifting the new patient again from zero. Every reading
carries its drift (`"cardiac_arrest_drift"`), every snapshot
carries a `"cardiac_arrest"` object with the per-bed arrest
state — whether the patient is in arrest, when the arrest
ends, and how far each vital has drifted — and ward totals
(how many beds have a patient in arrest, how many beds are
drifting, and the largest drift per vital), served on its own
by `GET /cardiac-arrest` and carried in every WebSocket
frame, and the run summary (`--summary`) reports the same
totals from the last tick. One honest limitation, shared with
the dialysis failure: the drift has no cap of its own — a
very long arrest keeps drifting the patient until it ends,
and only the plausible-envelope clamp on the reported reading
bounds it, so a scenario with a long window should use a
modest rate. See Cardiac-arrest hooks below for the
webhook hooks that fire when one starts or ends. See
`scenarios/cardiac-arrest.json` for a runnable
example: over a seeded 200-tick run bed 0 arrests from 5 s to
60 s, the `cardiac_arrest` alarm raises at 5 s and clears at
60 s, the patient's heart rate falls 1.0 bpm a tick to -55.0
at 59 s — reading 30.0, the plausible floor, with the NEWS2
heart-rate component at 3 — the SpO2 falls 0.25 points a tick
to -13.75 — reading 82.42 with the NEWS2 SpO2 component at
3 — and the respiratory rate falls 0.3 a tick to -16.5 —
reading 6.0 with the NEWS2 respiratory-rate component at 3,
score 9 (high) — then all three recover 0.5 a tick once the
arrest ends, the SpO2 drift gone at 87 s, the respiratory-rate
drift at 92 s, and the heart rate back to zero at 169 s, while
bed 1, not targeted, never drifts.

## Cardiac-arrest hooks

A cardiac arrest is the moment a ward most needs the
outside world to hear about it — the patient's heart has
stopped beating effectively, their vitals are falling
toward the floor, and the arrest team has minutes, not
hours, to get there — so the hook makes sure something
outside the ward hears about it. A ward that wants the
outside world to hear about that moment — a dashboard, a
pager, an arrest team — configures cardiac-arrest hooks,
the same channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort, never-fatal
terms:

```json
{"cardiac_arrest_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `cardiac_arrest_started` fires once, in
the tick the patient's heart stops beating effectively,
with the arrest window (`"at"`, `"ends"`, `"duration"`),
the beds it targets, and the arrest's cardiac-arrest
config — its drift rates and its recovery rate.
`cardiac_arrest_ended` fires once, in the tick
spontaneous circulation returns, with the same window. A
patient who stays arrested for fifty ticks fires once,
not fifty times, and a second arrest fires again — the
start and end are per event, not per run. An in-process
callback gets the same payloads in the tick the event
fires (Python API only — a scenario file cannot hold a
callable), so scenario code can log or escalate on the
arrest starting directly. Each event records whether the
hook was invoked (`"hook_invoked"`, False with no hooks)
and any synchronous error (`"hook_errors"`), and the
cardiac-arrest summary carries the event totals
(`"event_count"`, the full `"events"` history) and the
ward cardiac-arrest-hook totals (`"cardiac_arrest_hooks"`:
whether any hook is configured, how many deliveries were
invoked, how many failed, how many retries were spent,
and how many deliveries eventually landed) — in
`GET /cardiac-arrest`, every snapshot and WebSocket frame,
and the run summary (`--summary`). The same retry rules
as the NEWS2 hooks apply — a failed webhook POST is
retried with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and `"hook_final_status"`
alongside `"hook_invoked"`. Hooks are off by default, so a
ward with none configured behaves exactly as before. See
`scenarios/cardiac-arrest-hooks.json` for a runnable
example: over a seeded 70-tick run the same ward as
`cardiac-arrest.json` arrests bed 0 at 5 s and returns
spontaneous circulation at 60 s — POSTed to the
configured webhook, with 2 hook deliveries invoked and 0
failed against a stub server.

## Sepsis deterioration

A `sepsis` chaos event sends a patient's infection taking
hold for a window — so the patient deteriorates off a
stable baseline:

```json
{"type": "sepsis", "at": 5, "duration": 55,
 "sepsis": {"drift": {"heart_rate": 0.8, "resp_rate": 0.25,
                      "systolic": -0.4, "temperature": 0.03},
            "recovery_rate": 0.5}}
```

Any patient can go septic: there is no device to be on, so no
patient flag gates the event — which patient is affected is
the event's target beds, and a bed the event does not target
is untouched. While the deterioration runs, the patient's true
vitals move by the configured `drift` rates per second — the
temperature climbs toward fever, the heart rate climbs, the
respiratory rate climbs, and the systolic pressure falls as
the patient goes septic — so the fever, tachycardia,
tachypnea, and hypotension alarms, the NEWS2 score, trend
alerts, and escalations all respond exactly as they would to
a patient genuinely going septic, and a `sepsis` alarm raises
the tick the deterioration starts and clears the tick it ends.
It is a real change, not a sensor error: the drift is added to
the patient's walked vitals, like the cardiac-arrest drift,
and the reported reading is still clamped inside the plausible
envelope. Once the deterioration is over the drift shrinks
back toward zero at `recovery_rate` per second, the patient
stabilising on treatment. The drift is cleared on a new
admission, like the oxygen deficit — and a deterioration still
running starts drifting the new patient again from zero.
Every reading carries its drift (`"sepsis_drift"`), every
snapshot carries a `"sepsis"` object with the per-bed sepsis
state — whether the patient is deteriorating, when the
deterioration ends, and how far each vital has drifted — and
ward totals (how many beds have a patient deteriorating, how
many beds are drifting, and the largest drift per vital),
served on its own by `GET /sepsis` and carried in every
WebSocket frame, and the run summary (`--summary`) reports
the same totals from the last tick. One honest limitation,
shared with the cardiac arrest: the drift has no cap of its
own — a very long deterioration keeps drifting the patient
until it ends, and only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a long window
should use a modest rate. See `scenarios/sepsis.json` for a
runnable example: over a seeded 200-tick run bed 0
deteriorates from 5 s to 60 s, the `sepsis` alarm raises at
5 s and clears at 60 s, the patient's temperature climbs
0.03 degrees a tick to +1.65 at 59 s — reading 38.52, with
the NEWS2 temperature component at 1 — the heart rate climbs
0.8 bpm a tick to +44.0 — reading 119.36 with the NEWS2
heart-rate component at 2 — the respiratory rate climbs
0.25 a tick to +13.75 — reading 27.09 with the NEWS2
respiratory-rate component at 3 — and the systolic pressure
falls 0.4 mmHg a tick to -22.0 — reading 88.3 with the NEWS2
systolic component at 3, score 9 (high) — then all four
recover 0.5 a tick once the deterioration ends, the
temperature drift gone at 63 s, the respiratory-rate drift
at 88 s, the systolic drift at 104 s, and the heart rate back
to zero at 148 s, while bed 1, not targeted, never drifts.

## Anaphylaxis

An `anaphylaxis` chaos event sends a patient's allergic
reaction taking hold for a window — so the patient
deteriorates off a stable baseline:

```json
{"type": "anaphylaxis", "at": 5, "duration": 55,
 "anaphylaxis": {"drift": {"heart_rate": 0.8, "resp_rate": 0.3,
                           "spo2": -0.25, "systolic": -0.4},
                 "recovery_rate": 0.5}}
```

Any patient can react: there is no device to be on, so no
patient flag gates the event — which patient is affected is
the event's target beds, and a bed the event does not target
is untouched. While the reaction runs, the patient's true
vitals move by the configured `drift` rates per second — the
SpO2 falls as the airways narrow, the respiratory rate
climbs, the systolic pressure collapses, and the heart rate
climbs to compensate — so the low_spo2, tachypnea,
tachycardia, and hypotension alarms, the NEWS2 score, trend
alerts, and escalations all respond exactly as they would to
a patient genuinely reacting, and an `anaphylaxis` alarm raises
the tick the reaction starts and clears the tick it ends.
It is a real change, not a sensor error: the drift is added to
the patient's walked vitals, like the sepsis drift,
and the reported reading is still clamped inside the plausible
envelope. Once the reaction is over the drift shrinks
back toward zero at `recovery_rate` per second, the patient
stabilising on treatment. The drift is cleared on a new
admission, like the oxygen deficit — and a reaction still
running starts drifting the new patient again from zero.
Every reading carries its drift (`"anaphylaxis_drift"`), every
snapshot carries an `"anaphylaxis"` object with the per-bed
reaction state — whether the patient is reacting, when the
reaction ends, and how far each vital has drifted — and
ward totals (how many beds have a patient reacting, how
many beds are drifting, and the largest drift per vital),
served on its own by `GET /anaphylaxis` and carried in every
WebSocket frame, and the run summary (`--summary`) reports
the same totals from the last tick. One honest limitation,
shared with sepsis: the drift has no cap of its
own — a very long reaction keeps drifting the patient
until it ends, and only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a long window
should use a modest rate. See `scenarios/anaphylaxis.json` for a
runnable example: over a seeded 200-tick run bed 0
reacts from 5 s to 60 s, the `anaphylaxis` alarm raises at
5 s and clears at 60 s, the patient's SpO2 falls
0.25 points a tick to -13.75 at 59 s — reading 82.42, with
the NEWS2 SpO2 component at 3 — the respiratory rate climbs
0.3 a tick to +16.5 — reading 29.84 with the NEWS2
respiratory-rate component at 3 — the heart rate climbs
0.8 bpm a tick to +44.0 — reading 119.36 with the NEWS2
heart-rate component at 2 — and the systolic pressure falls
0.4 mmHg a tick to -22.0 — reading 88.3 with the NEWS2
systolic component at 3, score 11 (high) — then all four
recover 0.5 a tick once the reaction ends, the
SpO2 drift gone at 87 s, the respiratory-rate drift
at 92 s, the systolic drift at 103 s, and the heart rate back
to zero at 147 s, while bed 1, not targeted, never drifts.

## Anaphylaxis hooks

A patient reacting is the moment a ward most needs the
outside world to hear about it — and the moment the crash
team needs to be paged, because the patient is reacting
now and will keep drifting until the reaction ends. A
ward that wants the outside world to hear about that moment
— a dashboard, a pager, the crash team — configures
anaphylaxis hooks, the same channels as the NEWS2 hooks
(webhook and/or in-process callback), on the same
best-effort, never-fatal terms:

```json
{"anaphylaxis_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `anaphylaxis_started` fires once, in the
tick a patient's allergic reaction takes hold, with the
anaphylaxis window (`"at"`, `"ends"`, `"duration"`), the
beds it covers — an anaphylaxis window is per-bed, so only
the beds the event targets — and the anaphylaxis config,
its drift rates and its recovery rate, so a hook knows how
fast the reacting patient will drift and recover.
`anaphylaxis_ended` fires once, in the tick the patient
stabilises, with the same window and config. A patient
reacting for fifty-five ticks fires once, not fifty-five
times, and a second anaphylaxis window fires again — the
start and end are per event, not per run. An in-process
callback gets the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a callable),
so scenario code can page the crash team directly. Each
event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any synchronous
error (`"hook_errors"`), and the anaphylaxis summary carries
the current state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed `"anaphylaxis_active"`,
`"anaphylaxis_until"`, and `"drift"`), the event totals
(`"event_count"`, the full `"events"` history) and the ward
anaphylaxis-hook totals (`"anaphylaxis_hooks"`: whether any
hook is configured, how many deliveries were invoked, how
many failed, how many retries were spent, and how many
deliveries eventually landed) — in `GET /anaphylaxis`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2 hooks
apply — a failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward with
none configured behaves exactly as before. See
`scenarios/anaphylaxis-hooks.json` for a runnable example:
over a seeded 65-tick run bed 0's reaction takes hold at 5 s
and the patient stabilises at 60 s — POSTed to the
configured webhook, with 2 hook deliveries invoked and 0
failed against a stub server.

## Hemorrhage

A `hemorrhage` chaos event starts a patient bleeding for a
window — so the patient deteriorates off a stable baseline:

```json
{"type": "hemorrhage", "at": 5, "duration": 55,
 "hemorrhage": {"drift": {"heart_rate": 0.8, "resp_rate": 0.2,
                          "systolic": -0.4, "diastolic": -0.3},
                "recovery_rate": 0.5}}
```

Any patient can bleed: there is no device to be on, so no
patient flag gates the event — which patient is affected is
the event's target beds, and a bed the event does not target
is untouched. While the bleeding runs, the patient's true
vitals move by the configured `drift` rates per second — the
systolic and diastolic pressures fall as volume is lost, the
heart rate climbs to compensate, and the respiratory rate
climbs with it — so the hypotension, tachycardia, and
tachypnea alarms, the NEWS2 score, trend alerts, and
escalations all respond exactly as they would to a patient
genuinely bleeding, and a `hemorrhage` alarm raises the tick
the bleeding starts and clears the tick it is controlled.
It is a real change, not a sensor error: the drift is added to
the patient's walked vitals, like the anaphylaxis drift,
and the reported reading is still clamped inside the plausible
envelope. Once the bleeding is controlled the drift shrinks
back toward zero at `recovery_rate` per second, the patient
stabilising on treatment. The drift is cleared on a new
admission, like the oxygen deficit — and bleeding still
running starts drifting the new patient again from zero.
Every reading carries its drift (`"hemorrhage_drift"`), every
snapshot carries a `"hemorrhage"` object with the per-bed
bleeding state — whether the patient is bleeding, when the
bleeding is controlled, and how far each vital has drifted —
and ward totals (how many beds have a patient bleeding, how
many beds are drifting, and the largest drift per vital),
served on its own by `GET /hemorrhage` and carried in every
WebSocket frame, and the run summary (`--summary`) reports
the same totals from the last tick. One honest limitation,
shared with anaphylaxis: the drift has no cap of its
own — a very long bleed keeps drifting the patient
until it ends, and only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a long window
should use a modest rate. See `scenarios/hemorrhage.json` for a
runnable example: over a seeded 200-tick run bed 0
bleeds from 5 s to 60 s, the `hemorrhage` alarm raises at
5 s and clears at 60 s, the patient's systolic pressure falls
0.4 mmHg a tick to -22.0 at 59 s — reading 88.3, with
the NEWS2 systolic component at 3 — the diastolic pressure
falls 0.3 mmHg a tick to -16.5 — reading 58.02 — the heart
rate climbs 0.8 bpm a tick to +44.0 — reading 119.36 with
the NEWS2 heart-rate component at 2 — and the respiratory
rate climbs 0.2 a tick to +11.0 — reading 24.34 with the
NEWS2 respiratory-rate component at 3, score 8 (high) — then
all four recover 0.5 a tick once the bleeding is controlled,
the respiratory-rate drift gone at 81 s, the diastolic drift
at 92 s, the systolic drift at 103 s, and the heart rate back
to zero at 147 s, while bed 1, not targeted, never drifts.

## Hemorrhage hooks

A patient bleeding is the moment a ward most needs the
outside world to hear about it — and the moment the blood
bank needs to be paged, because the patient is bleeding
now and will keep drifting until the bleeding is
controlled. A ward that wants the outside world to hear
about that moment — a dashboard, a pager, the blood bank —
configures hemorrhage hooks, the same channels as the NEWS2
hooks (webhook and/or in-process callback), on the same
best-effort, never-fatal terms:

```json
{"hemorrhage_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `hemorrhage_started` fires once, in the
tick a patient's bleeding starts, with the hemorrhage
window (`"at"`, `"ends"`, `"duration"`), the beds it covers
— a hemorrhage window is per-bed, so only the beds the
event targets — and the hemorrhage config, its drift rates
and its recovery rate, so a hook knows how fast the bleeding
patient will drift and recover. `hemorrhage_ended` fires
once, in the tick the bleeding is controlled, with the same
window and config. A patient bleeding for fifty-five ticks
fires once, not fifty-five times, and a second hemorrhage
window fires again — the start and end are per event, not
per run. An in-process callback gets the same payloads in
the tick the event fires (Python API only — a scenario file
cannot hold a callable), so scenario code can page the blood
bank directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the hemorrhage
summary carries the current state (`"beds_affected"`,
`"beds_drifting"`, `"max_drift"`, per-bed
`"hemorrhage_active"`, `"hemorrhage_until"`, and `"drift"`),
the event totals (`"event_count"`, the full `"events"`
history) and the ward hemorrhage-hook totals
(`"hemorrhage_hooks"`: whether any hook is configured, how
many deliveries were invoked, how many failed, how many
retries were spent, and how many deliveries eventually
landed) — in `GET /hemorrhage`, every snapshot and WebSocket
frame, and the run summary (`--summary`). The same retry
rules as the NEWS2 hooks apply — a failed webhook POST is
retried with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and `"hook_final_status"`
alongside `"hook_invoked"`. Hooks are off by default, so a
ward with none configured behaves exactly as before. See
`scenarios/hemorrhage-hooks.json` for a runnable example:
over a seeded 65-tick run bed 0's bleeding starts at 5 s
and is controlled at 60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked and 0 failed
against a stub server.

## Cold exposure

A `cold_exposure` chaos event leaves a patient exposed to
the cold for a window — a failed warming blanket, a long
wait in a cold transfer corridor — so the patient cools off
a stable baseline:

```json
{"type": "cold_exposure", "at": 5, "duration": 55,
 "cold_exposure": {"drift": {"heart_rate": -0.5, "resp_rate": -0.1,
                             "systolic": -0.3, "temperature": -0.03},
                   "recovery_rate": 0.25}}
```

Any patient can be left cold: there is no device to be on,
so no patient flag gates the event — which patient is
affected is the event's target beds, and a bed the event
does not target is untouched. While the exposure runs, the
patient's true vitals move by the configured `drift` rates
per second — the temperature falls, and the heart rate,
respiratory rate, and systolic pressure fall with it as the
patient cools — so the hypothermia, bradycardia, and
hypotension alarms, the NEWS2 score, trend alerts, and
escalations all respond exactly as they would to a patient
genuinely cooling, and a `cold_exposure` alarm raises the
tick the exposure starts and clears the tick the patient is
rewarmed. It is a real change, not a sensor error: the
drift is added to the patient's walked vitals, like the
hemorrhage drift, and the reported reading is still clamped
inside the plausible envelope. Once the patient is rewarmed
the drift shrinks back toward zero at `recovery_rate` per
second, the patient stabilising on treatment. The drift is
cleared on a new admission, like the oxygen deficit — and
an exposure still running starts drifting the new patient
again from zero. Every reading carries its drift
(`"cold_exposure_drift"`), every snapshot carries a
`"cold_exposure"` object with the per-bed cold-exposure
state — whether the patient is exposed, when the patient is
rewarmed, and how far each vital has drifted — and ward
totals (how many beds have a patient exposed, how many beds
are drifting, and the largest drift per vital), served on
its own by `GET /cold-exposure` and carried in every
WebSocket frame, and the run summary (`--summary`) reports
the same totals from the last tick. One honest limitation,
shared with hemorrhage: the drift has no cap of its own — a
very long exposure keeps cooling the patient until it ends,
and only the plausible-envelope clamp on the reported
reading bounds it, so a scenario with a long window should
use a modest rate. See `scenarios/cold-exposure.json` for a
runnable example: over a seeded 200-tick run bed 0 is
exposed from 5 s to 60 s, the `cold_exposure` alarm raises
at 5 s and clears at 60 s, the patient's temperature falls
0.03 C a tick to -1.65 at 59 s — reading 35.22, with the
NEWS2 temperature component at 1 and the hypothermia alarm
raised at 51 s — the heart rate falls 0.5 bpm a tick to
-27.5 — reading 47.86 with the NEWS2 heart-rate component
at 1 — the respiratory rate falls 0.1 a tick to -5.5 —
reading 7.84 with the NEWS2 respiratory-rate component at
3 — and the systolic pressure falls 0.3 mmHg a tick to
-16.5 — reading 93.8 with the NEWS2 systolic component at
2, score 7 (high) — then all four recover 0.25 a tick once
the patient is rewarmed, the temperature drift gone at
66 s, the respiratory-rate drift at 81 s, the systolic
drift at 125 s, and the heart rate back to zero at 169 s,
while bed 1, not targeted, never drifts.

## Cold-exposure hooks

A patient left exposed to the cold is the moment a ward
most needs the outside world to hear about it — and the
moment someone needs to bring a warming blanket, because
the patient is cooling now and will keep drifting until
they are rewarmed. A ward that wants the outside world to
hear about that moment — a dashboard, a pager, the team
with the warming blanket — configures cold-exposure
hooks, the same channels as the NEWS2 hooks (webhook
and/or in-process callback), on the same best-effort,
never-fatal terms:

```json
{"cold_exposure_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `cold_exposure_started` fires once, in
the tick a patient is left exposed to the cold, with the
cold-exposure window (`"at"`, `"ends"`, `"duration"`), the
beds it covers — a cold-exposure window is per-bed, so
only the beds the event targets — and the cold-exposure
config, its drift rates and its recovery rate, so a hook
knows how fast the cold patient will drift and recover.
`cold_exposure_ended` fires once, in the tick the patient
is rewarmed, with the same window and config. A patient
exposed for fifty-five ticks fires once, not fifty-five
times, and a second cold-exposure window fires again —
the start and end are per event, not per run. An
in-process callback gets the same payloads in the tick
the event fires (Python API only — a scenario file cannot
hold a callable), so scenario code can page the team
directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the
cold-exposure summary carries the current state
(`"beds_affected"`, `"beds_drifting"`, `"max_drift"`,
per-bed `"cold_exposure_active"`,
`"cold_exposure_until"`, and `"drift"`), the event
totals (`"event_count"`, the full `"events"` history) and
the ward cold-exposure-hook totals
(`"cold_exposure_hooks"`: whether any hook is configured,
how many deliveries were invoked, how many failed, how
many retries were spent, and how many deliveries
eventually landed) — in `GET /cold-exposure`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2 hooks
apply — a failed webhook POST is retried with backoff up
to `"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward
with none configured behaves exactly as before. See
`scenarios/cold-exposure-hooks.json` for a runnable
example: over a seeded 65-tick run bed 0's exposure
starts at 5 s and the patient is rewarmed at 60 s —
POSTed to the configured webhook, with 2 hook deliveries
invoked and 0 failed against a stub server.

## Heat exposure

A `heat_exposure` chaos event leaves a patient exposed to
the heat for a window — a failed cooling system, a long
wait in a hot transfer corridor, a heatwave ward — so the
patient overheats off a stable baseline toward
hyperthermia:

```json
{"type": "heat_exposure", "at": 5, "duration": 55,
 "heat_exposure": {"drift": {"heart_rate": 0.5, "resp_rate": 0.1,
                             "systolic": -0.3, "temperature": 0.03},
                   "recovery_rate": 0.25}}
```

Any patient can be left in the heat: there is no device to
be on, so no patient flag gates the event — which patient
is affected is the event's target beds, and a bed the
event does not target is untouched. While the exposure
runs, the patient's true vitals move by the configured
`drift` rates per second — the temperature climbs, and the
heart rate and respiratory rate climb with it while the
systolic pressure falls as the patient overheats — so the
fever and hypotension alarms, the NEWS2 score, trend
alerts, and escalations all respond exactly as they would
to a patient genuinely overheating, and a `heat_exposure`
alarm raises the tick the exposure starts and clears the
tick the patient is cooled. It is a real change, not a
sensor error: the drift is added to the patient's walked
vitals, like the cold-exposure drift, and the reported
reading is still clamped inside the plausible envelope.
Once the patient is cooled the drift shrinks back toward
zero at `recovery_rate` per second, the patient
stabilising on treatment. The drift is cleared on a new
admission, like the oxygen deficit — and an exposure still
running starts drifting the new patient again from zero.
Every reading carries its drift (`"heat_exposure_drift"`),
every snapshot carries a `"heat_exposure"` object with the
per-bed heat-exposure state — whether the patient is
exposed, when the patient is cooled, and how far each
vital has drifted — and ward totals (how many beds have a
patient exposed, how many beds are drifting, and the
largest drift per vital), served on its own by
`GET /heat-exposure` and carried in every WebSocket frame,
and the run summary (`--summary`) reports the same totals
from the last tick. One honest limitation, shared with
cold exposure: the drift has no cap of its own — a very
long exposure keeps overheating the patient until it ends,
and only the plausible-envelope clamp on the reported
reading bounds it, so a scenario with a long window should
use a modest rate. See `scenarios/heat-exposure.json` for
a runnable example: over a seeded 200-tick run bed 0 is
exposed from 5 s to 60 s, the `heat_exposure` alarm raises
at 5 s and clears at 60 s, the patient's temperature
climbs 0.03 C a tick to 1.65 at 59 s — reading 38.52, with
the NEWS2 temperature component at 1 and the fever alarm
raised at 59 s — the heart rate climbs 0.5 bpm a tick to
27.5 — reading 102.86 with the NEWS2 heart-rate component
at 1 — the respiratory rate climbs 0.1 a tick to 5.5 —
reading 18.84 — and the systolic pressure falls 0.3 mmHg a
tick to -16.5 — reading 93.8 with the NEWS2 systolic
component at 2, score 4 — then all four recover 0.25 a
tick once the patient is cooled, the temperature drift
gone at 66 s, the respiratory-rate drift at 81 s, the
systolic drift at 125 s, and the heart rate back to zero
at 169 s, while bed 1, not targeted, never drifts.

## Heat-exposure hooks

A patient left exposed to the heat is the moment a ward
most needs the outside world to hear about it — and the
moment someone needs to bring cooling, because the
patient is overheating now and will keep drifting until
they are cooled. A ward that wants the outside world to
hear about that moment — a dashboard, a pager, the team
with the cooling — configures heat-exposure
hooks, the same channels as the NEWS2 hooks (webhook
and/or in-process callback), on the same best-effort,
never-fatal terms:

```json
{"heat_exposure_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `heat_exposure_started` fires once, in
the tick a patient is left exposed to the heat, with the
heat-exposure window (`"at"`, `"ends"`, `"duration"`), the
beds it covers — a heat-exposure window is per-bed, so
only the beds the event targets — and the heat-exposure
config, its drift rates and its recovery rate, so a hook
knows how fast the overheating patient will drift and
recover. `heat_exposure_ended` fires once, in the tick
the patient is cooled, with the same window and config.
A patient exposed for fifty-five ticks fires once, not
fifty-five times, and a second heat-exposure window
fires again — the start and end are per event, not per
run. An in-process callback gets the same payloads in
the tick the event fires (Python API only — a scenario
file cannot hold a callable), so scenario code can page
the team directly. Each event records whether the hook
was invoked (`"hook_invoked"`, False with no hooks) and
any synchronous error (`"hook_errors"`), and the
heat-exposure summary carries the current state
(`"beds_affected"`, `"beds_drifting"`, `"max_drift"`,
per-bed `"heat_exposure_active"`,
`"heat_exposure_until"`, and `"drift"`), the event
totals (`"event_count"`, the full `"events"` history) and
the ward heat-exposure-hook totals
(`"heat_exposure_hooks"`: whether any hook is configured,
how many deliveries were invoked, how many failed, how
many retries were spent, and how many deliveries
eventually landed) — in `GET /heat-exposure`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2 hooks
apply — a failed webhook POST is retried with backoff up
to `"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward
with none configured behaves exactly as before. See
`scenarios/heat-exposure-hooks.json` for a runnable
example: over a seeded 65-tick run bed 0's exposure
starts at 5 s and the patient is cooled at 60 s —
POSTed to the configured webhook, with 2 hook deliveries
invoked and 0 failed against a stub server.

## Smoke inhalation

A `smoke_inhalation` chaos event leaves a patient
breathing smoke for a window — a fire on the ward, smoke
drifting from a neighbouring bay — so the patient
desaturates off a stable baseline as the airways are
injured:

```json
{"type": "smoke_inhalation", "at": 5, "duration": 55,
 "smoke_inhalation": {"drift": {"heart_rate": 0.5,
                                "resp_rate": 0.2,
                                "spo2": -0.15},
                      "recovery_rate": 0.25}}
```

Any patient can breathe smoke: there is no device to be
on, so no patient flag gates the event — which patient
is affected is the event's target beds, and a bed the
event does not target is untouched. While the smoke
lasts, the patient's true vitals move by the configured
`drift` rates per second — the saturation falls, and the
respiratory rate and heart rate climb as the patient
works harder to breathe — so the low-saturation and
tachypnea alarms, the NEWS2 score, trend alerts, and
escalations all respond exactly as they would to a
patient genuinely suffering smoke inhalation, and a
`smoke_inhalation` alarm raises the tick the smoke
starts and clears the tick the patient reaches clean
air. It is a real change, not a sensor error: the drift
is added to the patient's walked vitals, like the
heat-exposure drift, and the reported reading is still
clamped inside the plausible envelope. Once the patient
reaches clean air the drift shrinks back toward zero at
`recovery_rate` per second, the patient stabilising on
treatment. The drift is cleared on a new admission, like
the oxygen deficit — and smoke still present starts
drifting the new patient again from zero. Every reading
carries its drift (`"smoke_inhalation_drift"`), every
snapshot carries a `"smoke_inhalation"` object with the
per-bed smoke-inhalation state — whether the patient is
breathing smoke, when the patient reaches clean air,
and how far each vital has drifted — and ward totals
(how many beds have a patient breathing smoke, how many
beds are drifting, and the largest drift per vital),
served on its own by `GET /smoke-inhalation` and carried
in every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the last
tick. One honest limitation, shared with heat exposure:
the drift has no cap of its own — a very long smoke
keeps desaturating the patient until it ends, and only
the plausible-envelope clamp on the reported reading
bounds it, so a scenario with a long window should use a
modest rate. See `scenarios/smoke-inhalation.json` for a
runnable example: over a seeded 200-tick run bed 0
breathes smoke from 5 s to 60 s, the `smoke_inhalation`
alarm raises at 5 s and clears at 60 s, the patient's
saturation falls 0.15 a tick to -8.25 at 59 s — reading
87.92, with the NEWS2 saturation component at 3 and the
low_spo2 alarm raised at 47 s, clearing at 64 s — the
respiratory rate climbs 0.2 a tick to 11.0 — reading
24.34 with the NEWS2 respiratory-rate component at 3 —
and the heart rate climbs 0.5 bpm a tick to 27.5 —
reading 102.86 with the NEWS2 heart-rate component at 1,
score 7 (high) — then all three recover 0.25 a tick once
the patient reaches clean air, the saturation drift
gone at 92 s, the respiratory-rate drift at 103 s, and
the heart rate back to zero at 169 s, while bed 1, not
targeted, never drifts.

## Smoke-inhalation hooks

A patient breathing smoke is the moment a ward most
needs the outside world to hear about it — and the
moment someone needs to bring oxygen and get the
patient to clean air, because the patient is
desaturating now and will keep drifting until they do.
A ward that wants the outside world to hear about that
moment — a dashboard, a pager, the team with the
oxygen — configures smoke-inhalation hooks, the same
channels as the NEWS2 hooks (webhook and/or in-process
callback), on the same best-effort, never-fatal terms:

```json
{"smoke_inhalation_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `smoke_inhalation_started` fires
once, in the tick a patient starts breathing smoke,
with the smoke-inhalation window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — a
smoke-inhalation window is per-bed, so only the beds
the event targets — and the smoke-inhalation config,
its drift rates and its recovery rate, so a hook knows
how fast the patient will drift and recover.
`smoke_inhalation_ended` fires once, in the tick the
patient reaches clean air, with the same window and
config. A patient in smoke for fifty-five ticks fires
once, not fifty-five times, and a second
smoke-inhalation window fires again — the start and
end are per event, not per run. An in-process callback
gets the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a
callable), so scenario code can page the team
directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks) and
any synchronous error (`"hook_errors"`), and the
smoke-inhalation summary carries the current state
(`"beds_affected"`, `"beds_drifting"`, `"max_drift"`,
per-bed `"smoke_inhalation_active"`,
`"smoke_inhalation_until"`, and `"drift"`), the event
totals (`"event_count"`, the full `"events"` history)
and the ward smoke-inhalation-hook totals
(`"smoke_inhalation_hooks"`: whether any hook is
configured, how many deliveries were invoked, how many
failed, how many retries were spent, and how many
deliveries eventually landed) — in
`GET /smoke-inhalation`, every snapshot and WebSocket
frame, and the run summary (`--summary`). The same
retry rules as the NEWS2 hooks apply — a failed
webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward
with none configured behaves exactly as before. See
`scenarios/smoke-inhalation-hooks.json` for a runnable
example: over a seeded 65-tick run bed 0's smoke
starts at 5 s and the patient reaches clean air at
60 s — POSTed to the configured webhook, with 2 hook
deliveries invoked and 0 failed against a stub server.

## Opioid overdose

An `opioid_overdose` chaos event sends a patient into
an opioid overdose for a window — a dose too large for
the patient, a patient-controlled pump pressed too
often — so the patient's breathing is depressed off a
stable baseline:

```json
{"type": "opioid_overdose", "at": 5, "duration": 55,
 "opioid_overdose": {"drift": {"heart_rate": -0.5,
                               "resp_rate": -0.15,
                               "spo2": -0.15,
                               "systolic": -0.4},
                     "recovery_rate": 0.25}}
```

Any patient given opioids can overdose: there is no
device to be on, so no patient flag gates the event —
which patient is affected is the event's target beds,
and a bed the event does not target is untouched. While
the overdose lasts, the patient's true vitals move by
the configured `drift` rates per second — the
respiratory rate falls as breathing is depressed, the
saturation falls with it, and the heart rate and
systolic pressure fall as the patient sinks — so the
low-saturation, bradycardia, and hypotension alarms,
the NEWS2 score, trend alerts, and escalations all
respond exactly as they would to a patient genuinely
overdosing, and an `opioid_overdose` alarm raises the
tick the overdose starts and clears the tick it is
reversed. It is a real change, not a sensor error: the
drift is added to the patient's walked vitals, like the
smoke-inhalation drift, and the reported reading is
still clamped inside the plausible envelope. Once the
overdose is reversed the drift shrinks back toward zero
at `recovery_rate` per second, the patient stabilising
on treatment. The drift is cleared on a new admission,
like the oxygen deficit — and an overdose still running
starts drifting the new patient again from zero. Every
reading carries its drift (`"opioid_overdose_drift"`),
every snapshot carries an `"opioid_overdose"` object
with the per-bed opioid-overdose state — whether the
patient is overdosing, when the overdose is reversed,
and how far each vital has drifted — and ward totals
(how many beds have a patient overdosing, how many beds
are drifting, and the largest drift per vital), served
on its own by `GET /opioid-overdose` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the last
tick. One honest limitation, shared with smoke
inhalation: the drift has no cap of its own — a very
long overdose keeps depressing the patient's breathing
until it ends, and only the plausible-envelope clamp on
the reported reading bounds it, so a scenario with a
long window should use a modest rate. See
`scenarios/opioid-overdose.json` for a runnable
example: over a seeded 200-tick run bed 0 overdoses
from 5 s to 60 s, the `opioid_overdose` alarm raises at
5 s and clears at 60 s, the patient's respiratory rate
and saturation fall 0.15 a tick to -8.25 at 59 s —
reading 6.0 (the plausible floor) and 87.92, with the
NEWS2 respiratory-rate and saturation components at 3
and the low_spo2 alarm raised at 47 s, clearing at
64 s — the heart rate falls 0.5 bpm a tick to -27.5 —
reading 47.86 with the NEWS2 heart-rate component at 1
and bradycardia around the peak — and the systolic
falls 0.4 a tick to -22.0 — reading 88.3 with the NEWS2
systolic component at 3 and hypotension around the
peak, score 10 (high, red) — then all four recover
0.25 a tick once the overdose is reversed, the
respiratory-rate and saturation drifts gone at 92 s,
the systolic drift at 147 s, and the heart rate back
to zero at 169 s, while bed 1, not targeted, never
drifts.

## Opioid-overdose hooks

A patient overdosing on opioids is the moment a ward
most needs the outside world to hear about it — and
the moment someone needs to bring naloxone and reverse
the overdose, because the patient's breathing is
depressed now and will keep drifting until they do.
A ward that wants the outside world to hear about that
moment — a dashboard, a pager, the team with the
naloxone — configures opioid-overdose hooks, the same
channels as the NEWS2 hooks (webhook and/or in-process
callback), on the same best-effort, never-fatal terms:

```json
{"opioid_overdose_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `opioid_overdose_started` fires
once, in the tick a patient starts overdosing, with
the opioid-overdose window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — an
opioid-overdose window is per-bed, so only the beds
the event targets — and the opioid-overdose config,
its drift rates and its recovery rate, so a hook knows
how fast the patient will drift and recover.
`opioid_overdose_ended` fires once, in the tick the
overdose is reversed, with the same window and
config. A patient overdosing for fifty-five ticks
fires once, not fifty-five times, and a second
opioid-overdose window fires again — the start and
end are per event, not per run. An in-process callback
gets the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a
callable), so scenario code can page the team
directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks) and
any synchronous error (`"hook_errors"`), and the
opioid-overdose summary carries the current state
(`"beds_affected"`, `"beds_drifting"`, `"max_drift"`,
per-bed `"opioid_overdose_active"`,
`"opioid_overdose_until"`, and `"drift"`), the event
totals (`"event_count"`, the full `"events"` history)
and the ward opioid-overdose-hook totals
(`"opioid_overdose_hooks"`: whether any hook is
configured, how many deliveries were invoked, how many
failed, how many retries were spent, and how many
deliveries eventually landed) — in
`GET /opioid-overdose`, every snapshot and WebSocket
frame, and the run summary (`--summary`). The same
retry rules as the NEWS2 hooks apply — a failed
webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward
with none configured behaves exactly as before. See
`scenarios/opioid-overdose-hooks.json` for a runnable
example: over a seeded 65-tick run bed 0's overdose
starts at 5 s and is reversed at 60 s — POSTed to the
configured webhook, with 2 hook deliveries invoked
and 0 failed against a stub server.

## Pulmonary embolism

A `pulmonary_embolism` chaos event sends a clot into a
patient's pulmonary arteries for a window — a deep-vein
thrombosis embolising after surgery or immobility — so
the patient obstructs off a stable baseline:

```json
{"type": "pulmonary_embolism", "at": 5, "duration": 55,
 "pulmonary_embolism": {"drift": {"heart_rate": 0.5,
                                  "resp_rate": 0.2,
                                  "spo2": -0.15,
                                  "systolic": -0.4},
                        "recovery_rate": 0.25}}
```

Any patient can throw a clot: there is no device to be
on, so no patient flag gates the event — which patient
is affected is the event's target beds, and a bed the
event does not target is untouched. While the embolism
lasts, the patient's true vitals move by the configured
`drift` rates per second — the saturation falls as
ventilated lung goes unperfused, the respiratory rate
and heart rate climb to compensate, and the systolic
pressure falls as the right heart strains against the
obstruction — so the low-saturation, tachypnea, and
hypotension alarms, the NEWS2 score, trend alerts, and
escalations all respond exactly as they would to a
patient genuinely embolising, and a
`pulmonary_embolism` alarm raises the tick the embolism
starts and clears the tick it is treated. It is a real
change, not a sensor error: the drift is added to the
patient's walked vitals, like the opioid-overdose
drift, and the reported reading is still clamped inside
the plausible envelope. Once the embolism is treated
the drift shrinks back toward zero at `recovery_rate`
per second, the patient stabilising on treatment. The
drift is cleared on a new admission, like the oxygen
deficit — and an embolism still running starts drifting
the new patient again from zero. Every reading carries
its drift (`"pulmonary_embolism_drift"`), every
snapshot carries a `"pulmonary_embolism"` object with
the per-bed pulmonary-embolism state — whether the
patient is embolising, when the embolism is treated,
and how far each vital has drifted — and ward totals
(how many beds have a patient embolising, how many beds
are drifting, and the largest drift per vital), served
on its own by `GET /pulmonary-embolism` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the last
tick. One honest limitation, shared with opioid
overdose: the drift has no cap of its own — a very long
embolism keeps obstructing the patient until it ends,
and only the plausible-envelope clamp on the reported
reading bounds it, so a scenario with a long window
should use a modest rate. See
`scenarios/pulmonary-embolism.json` for a
runnable example: over a seeded 200-tick run bed 0
embolises from 5 s to 60 s, the `pulmonary_embolism`
alarm raises at 5 s and clears at 60 s, the patient's
heart rate climbs 0.5 bpm a tick to 27.5 at 59 s —
reading 102.86 with the NEWS2 heart-rate component at
1 — the respiratory rate climbs 0.2 a tick to 11.0 —
reading 24.34 with the NEWS2 respiratory-rate component
at 3 and tachypnea around the peak — the saturation
falls 0.15 a tick to -8.25 — reading 87.92 with the
NEWS2 saturation component at 3 and the low_spo2 alarm
raised at 47 s, clearing at 64 s — and the systolic
falls 0.4 a tick to -22.0 — reading 88.3 with the NEWS2
systolic component at 3 and hypotension around the
peak, score 10 (high, red) — then all four recover
0.25 a tick once the embolism is treated, the
saturation drift gone at 92 s, the respiratory-rate
drift at 103 s, the systolic drift at 147 s, and the
heart rate back to zero at 169 s, while bed 1, not
targeted, never drifts.


## Pulmonary-embolism hooks

A patient embolising is the moment a ward most needs
the outside world to hear about it — and the moment
someone needs to treat the embolism, because the
patient's saturation is falling now and will keep
drifting until they do. A ward that wants the outside
world to hear about that moment — a dashboard, a
pager, the team treating the embolism — configures
pulmonary-embolism hooks, the same channels as the
NEWS2 hooks (webhook and/or in-process callback), on
the same best-effort, never-fatal terms:

```json
{"pulmonary_embolism_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `pulmonary_embolism_started` fires
once, in the tick a patient starts embolising, with
the pulmonary-embolism window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — a
pulmonary-embolism window is per-bed, so only the
beds the event targets — and the pulmonary-embolism
config, its drift rates and its recovery rate, so a
hook knows how fast the patient will drift and
recover. `pulmonary_embolism_ended` fires once, in
the tick the embolism is treated, with the same
window and config. A patient embolising for
fifty-five ticks fires once, not fifty-five times,
and a second pulmonary-embolism window fires again —
the start and end are per event, not per run. An
in-process callback gets the same payloads in the
tick the event fires (Python API only — a scenario
file cannot hold a callable), so scenario code can
page the team directly. Each event records whether
the hook was invoked (`"hook_invoked"`, False with no
hooks) and any synchronous error (`"hook_errors"`),
and the pulmonary-embolism summary carries the
current state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed `"pulmonary_embolism_active"`,
`"pulmonary_embolism_until"`, and `"drift"`), the
event totals (`"event_count"`, the full `"events"`
history) and the ward pulmonary-embolism-hook totals
(`"pulmonary_embolism_hooks"`: whether any hook is
configured, how many deliveries were invoked, how
many failed, how many retries were spent, and how
many deliveries eventually landed) — in
`GET /pulmonary-embolism`, every snapshot and
WebSocket frame, and the run summary (`--summary`).
The same retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward
with none configured behaves exactly as before. See
`scenarios/pulmonary-embolism-hooks.json` for a
runnable example: over a seeded 65-tick run bed 0's
embolism starts at 5 s and is treated at 60 s —
POSTed to the configured webhook, with 2 hook
deliveries invoked and 0 failed against a stub server.

## Stroke

A `stroke` chaos event blocks or bursts a cerebral
vessel in a patient's brain for a window, so the
patient deteriorates off a stable baseline:

```json
{"type": "stroke", "at": 5, "duration": 55,
 "stroke": {"drift": {"systolic": 1.0,
                      "diastolic": 0.5,
                      "heart_rate": -0.5,
                      "resp_rate": -0.15,
                      "spo2": -0.12},
            "recovery_rate": 0.5}}
```

Any patient can have a stroke: there is no device to
be on, so no patient flag gates the event — which
patient is affected is the event's target beds, and a
bed the event does not target is untouched. While the
stroke lasts, the patient's true vitals move by the
configured `drift` rates per second — the systolic
and diastolic pressures climb as the body drives blood
toward the injured brain, the heart rate falls and the
breathing slows and shallows as pressure inside the
skull rises, and the saturation falls as the airway is
less well protected — so the hypertension,
bradycardia, and low-saturation alarms, the NEWS2
score, trend alerts, and escalations all respond
exactly as they would to a patient genuinely having a
stroke, and a `stroke` alarm raises the tick the
stroke starts and clears the tick it is treated. It is
a real change, not a sensor error: the drift is added
to the patient's walked vitals, like the
pulmonary-embolism drift, and the reported reading is
still clamped inside the plausible envelope. Once the
stroke is treated the drift shrinks back toward zero
at `recovery_rate` per second, the patient stabilising
on treatment. The drift is cleared on a new admission,
like the oxygen deficit — and a stroke still running
starts drifting the new patient again from zero. Every
reading carries its drift (`"stroke_drift"`), every
snapshot carries a `"stroke"` object with the per-bed
stroke state — whether the patient is having a stroke,
when the stroke is treated, and how far each vital has
drifted — and ward totals (how many beds have a
patient having a stroke, how many beds are drifting,
and the largest drift per vital), served on its own by
`GET /stroke` and carried in every WebSocket frame,
and the run summary (`--summary`) reports the same
totals from the last tick. Two honest limitations,
shared with pulmonary embolism: the drift has no cap
of its own — a very long stroke keeps injuring the
patient until it ends, and only the plausible-envelope
clamp on the reported reading bounds it, so a scenario
with a long window should use a modest rate — and
NEWS2 is nearly blind to the climbing pressure, since
it scores any systolic from 111 to 219 as 0, so the
hypertension alarm carries that signal, not the score.
See `scenarios/stroke.json` for a runnable example:
over a seeded 200-tick run bed 0 has a stroke from 5 s
to 60 s, the `stroke` alarm raises at 5 s and clears
at 60 s, the patient's systolic pressure climbs 1.0
mmHg a tick to 55.0 at 59 s — reading 165.3, with
hypertension raised at 46 s and flickering until 93 s
but the NEWS2 systolic component at 0 — the diastolic
climbs 0.5 a tick to 27.5 — reading 102.02 — the heart
rate falls 0.5 bpm a tick to -27.5 — reading 47.86
with the NEWS2 heart-rate component at 1 and
bradycardia around the peak — the respiratory rate
falls 0.15 a tick to -8.25 — reading 6.0, the
plausible floor, with the NEWS2 respiratory-rate
component at 3 — and the saturation falls 0.12 a tick
to -6.6 — reading 89.57 with the NEWS2 saturation
component at 3 and low_spo2 at 58 s, score 7 (high,
red) — then all five recover 0.5 a tick once the
stroke is treated, the saturation drift gone at 73 s,
the respiratory-rate drift at 76 s, the diastolic and
heart-rate drifts at 114 s, and the systolic back to
zero at 169 s, while bed 1, not targeted, never
drifts.

## Stroke hooks

A patient having a stroke is the moment a ward most
needs the outside world to hear about it — and the
moment someone needs to treat the stroke, because the
patient's pressure is climbing now and will keep
drifting until they do. A ward that wants the outside
world to hear about that moment — a dashboard, a
pager, the team treating the stroke — configures
stroke hooks, the same channels as the NEWS2 hooks
(webhook and/or in-process callback), on the same
best-effort, never-fatal terms:

```json
{"stroke_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `stroke_started` fires once, in the
tick a patient starts having a stroke, with the
stroke window (`"at"`, `"ends"`, `"duration"`), the
beds it covers — a stroke window is per-bed, so only
the beds the event targets — and the stroke config,
its drift rates and its recovery rate, so a hook
knows how fast the patient will drift and recover.
`stroke_ended` fires once, in the tick the stroke is
treated, with the same window and config. A patient
having a stroke for fifty-five ticks fires once, not
fifty-five times, and a second stroke window fires
again — the start and end are per event, not per run.
An in-process callback gets the same payloads in the
tick the event fires (Python API only — a scenario
file cannot hold a callable), so scenario code can
page the team directly. Each event records whether
the hook was invoked (`"hook_invoked"`, False with no
hooks) and any synchronous error (`"hook_errors"`),
and the stroke summary carries the current state
(`"beds_affected"`, `"beds_drifting"`, `"max_drift"`,
per-bed `"stroke_active"`, `"stroke_until"`, and
`"drift"`), the event totals (`"event_count"`, the
full `"events"` history) and the ward stroke-hook
totals (`"stroke_hooks"`: whether any hook is
configured, how many deliveries were invoked, how
many failed, how many retries were spent, and how
many deliveries eventually landed) — in `GET /stroke`,
every snapshot and WebSocket frame, and the run
summary (`--summary`). The same retry rules as the
NEWS2 hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/stroke-hooks.json` for a runnable example:
over a seeded 65-tick run bed 0's stroke starts at
5 s and is treated at 60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked and 0 failed
against a stub server.

## Hypoglycemia

A `hypoglycemia` chaos event crashes a patient's
blood glucose for a window, so the patient
deteriorates off a stable baseline:

```json
{"type": "hypoglycemia", "at": 5, "duration": 55,
 "hypoglycemia": {"drift": {"heart_rate": 0.6,
                            "resp_rate": 0.2,
                            "systolic": 0.4,
                            "temperature": -0.02,
                            "spo2": -0.05},
                  "recovery_rate": 0.5}}
```

Any patient can become hypoglycemic: there is no
device to be on, so no patient flag gates the event
— which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the hypoglycemia lasts, the
patient's true vitals move by the configured
`drift` rates per second — the heart rate,
respiratory rate, and systolic pressure climb with
the sympathetic (adrenaline) response, while the
temperature falls as they sweat and the saturation
dips as consciousness is impaired — so the
tachypnea alarm, the NEWS2 score, trend alerts, and
escalations all respond exactly as they would to a
patient genuinely hypoglycemic, and a
`hypoglycemia` alarm raises the tick it starts and
clears the tick glucose is given. It is a real
change, not a sensor error: the drift is added to
the patient's walked vitals, like the stroke drift,
and the reported reading is still clamped inside
the plausible envelope. Once glucose is given the
drift shrinks back toward zero at `recovery_rate`
per second, the patient stabilising on treatment.
The drift is cleared on a new admission, like the
oxygen deficit — and hypoglycemia still running
starts drifting the new patient again from zero.
Every reading carries its drift
(`"hypoglycemia_drift"`), every snapshot carries a
`"hypoglycemia"` object with the per-bed state —
whether the patient is hypoglycemic, when glucose
is given, and how far each vital has drifted — and
ward totals (how many beds have a hypoglycemic
patient, how many beds are drifting, and the
largest drift per vital), served on its own by
`GET /hypoglycemia` and carried in every WebSocket
frame, and the run summary (`--summary`) reports
the same totals from the last tick. Two honest
limitations, shared with stroke: the drift has no
cap of its own — a very long hypoglycemia keeps
deteriorating the patient until it ends, and only
the plausible-envelope clamp on the reported
reading bounds it, so a scenario with a long window
should use a modest rate — and there is no glucose
vital of its own, so the crash is visible only
through the sympathetic drift and the
`hypoglycemia` alarm, not a falling glucose number.
See `scenarios/hypoglycemia.json` for a runnable
example: over a seeded 200-tick run bed 0's patient
is hypoglycemic from 5 s to 60 s, the
`hypoglycemia` alarm raises at 5 s and clears at
60 s, the heart rate climbs 0.6 bpm a tick to 33.0
at 59 s — reading 108.36 — the respiratory rate
climbs 0.2 a tick to 11.0 — reading 24.34, with
tachypnea raised at 46 s and the NEWS2
respiratory-rate component at 3 — the systolic
climbs 0.4 a tick to 22.0 — reading 132.3 — the
temperature falls 0.02 a tick to -1.1 — reading
35.77 with the NEWS2 temperature component at 1 —
and the saturation falls 0.05 a tick to -2.75 —
reading 93.42, score 6 (medium, red) — then all
five recover 0.5 a tick once glucose is given, the
temperature drift gone at 62 s, the saturation
drift at 65 s, the respiratory-rate drift at 81 s,
the systolic at 103 s, and the heart rate back to
zero at 125 s, while bed 1, not targeted, never
drifts.

## Hypoglycemia hooks

A patient's blood glucose crashing is the moment a
ward most needs the outside world to hear about it —
and the moment someone needs to give glucose,
because the patient's heart is racing now and will
keep drifting until they do. A ward that wants the
outside world to hear about that moment — a
dashboard, a pager, the team giving glucose —
configures hypoglycemia hooks, the same channels as
the NEWS2 hooks (webhook and/or in-process
callback), on the same best-effort, never-fatal
terms:

```json
{"hypoglycemia_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `hypoglycemia_started` fires once,
in the tick a patient's blood glucose crashes, with
the hypoglycemia window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — a hypoglycemia
window is per-bed, so only the beds the event
targets — and the hypoglycemia config, its drift
rates and its recovery rate, so a hook knows how
fast the patient will drift and recover.
`hypoglycemia_ended` fires once, in the tick
glucose is given, with the same window and config.
A patient hypoglycemic for fifty-five ticks fires
once, not fifty-five times, and a second
hypoglycemia window fires again — the start and end
are per event, not per run. An in-process callback
gets the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a
callable), so scenario code can page the team
directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks) and
any synchronous error (`"hook_errors"`), and the
hypoglycemia summary carries the current state
(`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed `"hypoglycemia_active"`,
`"hypoglycemia_until"`, and `"drift"`), the event
totals (`"event_count"`, the full `"events"`
history) and the ward hypoglycemia-hook totals
(`"hypoglycemia_hooks"`: whether any hook is
configured, how many deliveries were invoked, how
many failed, how many retries were spent, and how
many deliveries eventually landed) — in
`GET /hypoglycemia`, every snapshot and WebSocket
frame, and the run summary (`--summary`). The same
retry rules as the NEWS2 hooks apply — a failed
webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"`
alongside `"hook_invoked"`. Hooks are off by
default, so a ward with none configured behaves
exactly as before. See
`scenarios/hypoglycemia-hooks.json` for a runnable
example: over a seeded 65-tick run bed 0's glucose
crash starts at 5 s and glucose is given at 60 s —
POSTed to the configured webhook, with 2 hook
deliveries invoked and 0 failed against a stub
server.

## Hyperkalemia

A `hyperkalemia` chaos event climbs a patient's
serum potassium for a window, so the patient
deteriorates off a stable baseline:

```json
{"type": "hyperkalemia", "at": 5, "duration": 55,
 "hyperkalemia": {"drift": {"heart_rate": -0.6,
                            "resp_rate": -0.1,
                            "systolic": -0.4,
                            "temperature": -0.01,
                            "spo2": -0.05},
                  "recovery_rate": 0.5}}
```

Any patient can become hyperkalemic: there is no
device to be on, so no patient flag gates the event
— which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the hyperkalemia lasts, the
patient's true vitals move by the configured
`drift` rates per second — the heart rate falls as
cardiac conduction slows, the systolic pressure
falls with the slowing heart, and the respiratory
rate, saturation, and temperature dip as the
patient weakens — so the bradycardia and
hypotension alarms, the NEWS2 score, trend alerts,
and escalations all respond exactly as they would
to a patient genuinely hyperkalemic, and a
`hyperkalemia` alarm raises the tick it starts and
clears the tick potassium is treated. It is a real
change, not a sensor error: the drift is added to
the patient's walked vitals, like the hypoglycemia
drift, and the reported reading is still clamped
inside the plausible envelope. Once potassium is
shifted or removed the drift shrinks back toward
zero at `recovery_rate` per second, the patient
stabilising on treatment. The drift is cleared on
a new admission, like the oxygen deficit — and
hyperkalemia still running starts drifting the new
patient again from zero. Every reading carries its
drift (`"hyperkalemia_drift"`), every snapshot
carries a `"hyperkalemia"` object with the per-bed
state — whether the patient is hyperkalemic, when
potassium treatment ends the window, and how far
each vital has drifted — and ward totals (how many
beds have a hyperkalemic patient, how many beds
are drifting, and the largest drift per vital),
served on its own by `GET /hyperkalemia` and
carried in every WebSocket frame, and the run
summary (`--summary`) reports the same totals from
the last tick. Two honest limitations, shared with
hypoglycemia: the drift has no cap of its own — a
very long hyperkalemia keeps deteriorating the
patient until it ends, and only the
plausible-envelope clamp on the reported reading
bounds it, so a scenario with a long window should
use a modest rate — and there is no potassium
vital of its own (and no ECG morphology), so the
climb is visible only through the conduction drift
and the `hyperkalemia` alarm, not a rising
potassium number. See
`scenarios/hyperkalemia.json` for a runnable
example: over a seeded 200-tick run bed 0's patient
is hyperkalemic from 5 s to 60 s, the
`hyperkalemia` alarm raises at 5 s and clears at
60 s, the heart rate falls 0.6 bpm a tick to -33.0
at 59 s — reading 42.36, with bradycardia raised
at 52 s — the respiratory rate falls 0.1 a tick to
-5.5 — reading 7.84, with the NEWS2
respiratory-rate component at 3 — the systolic
falls 0.4 a tick to -22.0 — reading 88.3, with
hypotension raised at 58 s and the NEWS2 systolic
component at 3 — the temperature falls 0.01 a tick
to -0.55 — reading 36.32 — and the saturation
falls 0.05 a tick to -2.75 — reading 93.42, score
8 (high, red) — then all five recover 0.5 a tick
once potassium is treated, the temperature drift
gone at 61 s, the saturation drift at 65 s, the
respiratory-rate drift at 70 s, the systolic at
103 s, and the heart rate back to zero at 125 s,
while bed 1, not targeted, never drifts.

## Status epilepticus

A `status_epilepticus` chaos event keeps a patient's
seizure going for a window, so the patient
deteriorates off a stable baseline:

```json
{"type": "status_epilepticus", "at": 5, "duration": 55,
 "status_epilepticus": {"drift": {"heart_rate": 0.8,
                                  "resp_rate": 0.2,
                                  "systolic": 0.6,
                                  "temperature": 0.02,
                                  "spo2": -0.08},
                        "recovery_rate": 0.5}}
```

Any patient can seize: there is no device to be on,
so no patient flag gates the event — which patient
is affected is the event's target beds, and a bed
the event does not target is untouched. While the
status epilepticus lasts, the patient's true vitals
move by the configured `drift` rates per second —
the heart rate, systolic pressure, breathing, and
temperature climb with the sustained muscle activity
and sympathetic surge, while the saturation falls as
breathing is impaired — so the tachypnea alarm, the
NEWS2 score, trend alerts, and escalations all
respond exactly as they would to a patient genuinely
seizing, and a `status_epilepticus` alarm raises the
tick it starts and clears the tick the seizure is
stopped. It is a real change, not a sensor error:
the drift is added to the patient's walked vitals,
like the hyperkalemia drift, and the reported
reading is still clamped inside the plausible
envelope. Once the seizure is stopped the drift
shrinks back toward zero at `recovery_rate` per
second, the patient stabilising on treatment. The
drift is cleared on a new admission, like the oxygen
deficit — and status epilepticus still running
starts drifting the new patient again from zero.
Every reading carries its drift
(`"status_epilepticus_drift"`), every snapshot
carries a `"status_epilepticus"` object with the
per-bed state — whether the patient is seizing, when
stopping the seizure ends the window, and how far
each vital has drifted — and ward totals (how many
beds have a seizing patient, how many beds are
drifting, and the largest drift per vital), served
on its own by `GET /status-epilepticus` and carried
in every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the last
tick. Two honest limitations, shared with
hyperkalemia: the drift has no cap of its own — a
very long status epilepticus keeps deteriorating the
patient until it ends, and only the
plausible-envelope clamp on the reported reading
bounds it, so a scenario with a long window should
use a modest rate — and there is no EEG or seizure
vital of its own, so the seizure is visible only
through the drift and the `status_epilepticus`
alarm, not a seizure-activity number. See
`scenarios/status-epilepticus.json` for a runnable
example: over a seeded 220-tick run bed 0's patient
is seizing from 5 s to 60 s, the
`status_epilepticus` alarm raises at 5 s and clears
at 60 s, the heart rate climbs 0.8 bpm a tick to
44.0 at 59 s — reading 119.36 — the respiratory
rate climbs 0.2 a tick to 11.0 — reading 24.34, with
tachypnea raised at 46 s and the NEWS2
respiratory-rate component at 3 — the systolic
climbs 0.6 a tick to 33.0 — reading 143.3 — the
temperature climbs 0.02 a tick to 1.1 — reading
37.97 — and the saturation falls 0.08 a tick to
-4.4 — reading 91.77, score 7 (high, red) — then
all five recover 0.5 a tick once the seizure is
stopped, the temperature drift gone at 62 s, the
saturation drift at 68 s, the respiratory-rate
drift at 81 s, the systolic at 125 s, and the heart
rate back to zero at 147 s, while bed 1, not
targeted, never drifts.

## Status-epilepticus hooks

A patient's seizure that will not stop is the
moment a ward most needs the outside world to hear
about it — and the moment someone needs to stop the
seizure, because the patient is deteriorating now
and will keep drifting until they do. A ward that
wants the outside world to hear about that moment —
a dashboard, a pager, the team stopping the seizure
— configures status-epilepticus hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"status_epilepticus_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `status_epilepticus_started` fires
once, in the tick a patient's seizure will not
stop, with the status-epilepticus window (`"at"`,
`"ends"`, `"duration"`), the beds it covers — a
status-epilepticus window is per-bed, so only the
beds the event targets — and the status-epilepticus
config, its drift rates and its recovery rate, so a
hook knows how fast the patient will drift and
recover. `status_epilepticus_ended` fires once, in
the tick the seizure is stopped, with the same
window and config. A patient seizing for fifty-five
ticks fires once, not fifty-five times, and a
second status-epilepticus window fires again — the
start and end are per event, not per run. An
in-process callback gets the same payloads in the
tick the event fires (Python API only — a scenario
file cannot hold a callable), so scenario code can
page the team directly. Each event records whether
the hook was invoked (`"hook_invoked"`, False with
no hooks) and any synchronous error
(`"hook_errors"`), and the status-epilepticus
summary carries the current state
(`"beds_affected"`, `"beds_drifting"`, `"max_drift"`,
per-bed `"status_epilepticus_active"`,
`"status_epilepticus_until"`, and `"drift"`), the
event totals (`"event_count"`, the full `"events"`
history) and the ward status-epilepticus-hook
totals (`"status_epilepticus_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed) —
in `GET /status-epilepticus`, every snapshot and
WebSocket frame, and the run summary (`--summary`).
The same retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a
ward with none configured behaves exactly as
before. See `scenarios/status-epilepticus-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's seizure that will not stop starts at 5 s and
the seizure is stopped at 60 s — POSTed to the
configured webhook, with 2 hook deliveries invoked
and 0 failed against a stub server.

## Diabetic ketoacidosis

A `diabetic_ketoacidosis` chaos event puts a patient
in diabetic ketoacidosis for a window, so the patient
deteriorates off a stable baseline:

```json
{"type": "diabetic_ketoacidosis", "at": 5, "duration": 55,
 "diabetic_ketoacidosis": {"drift": {"resp_rate": 0.25,
                                     "heart_rate": 0.7,
                                     "systolic": -0.55,
                                     "spo2": -0.04,
                                     "temperature": -0.01},
                           "recovery_rate": 0.5}}
```

Any patient can develop ketoacidosis: there is no
device to be on, so no patient flag gates the event —
which patient is affected is the event's target beds,
and a bed the event does not target is untouched.
While the ketoacidosis lasts, the patient's true
vitals move by the configured `drift` rates per
second — the respiratory rate climbs fastest as deep,
rapid Kussmaul breathing blows off carbon dioxide
against the metabolic acidosis, the heart rate climbs
and the systolic pressure falls with osmotic-diuresis
dehydration, and the saturation and temperature slip
slightly — so the tachypnea and hypotension alarms,
the NEWS2 score, trend alerts, and escalations all
respond exactly as they would to a patient genuinely
in ketoacidosis, and a `diabetic_ketoacidosis` alarm
raises the tick it starts and clears the tick the
anion gap closes. It is a real change, not a sensor
error: the drift is added to the patient's walked
vitals, like the status-epilepticus drift, and the
reported reading is still clamped inside the plausible
envelope. Once fluids and insulin close the gap the
drift shrinks back toward zero at `recovery_rate` per
second, the patient stabilising on treatment. The
drift is cleared on a new admission, like the oxygen
deficit — and ketoacidosis still running starts
drifting the new patient again from zero. Every
reading carries its drift
(`"diabetic_ketoacidosis_drift"`), every snapshot
carries a `"diabetic_ketoacidosis"` object with the
per-bed state — whether the patient is in
ketoacidosis, when closing the gap ends the window,
and how far each vital has drifted — and ward totals
(how many beds have a patient in ketoacidosis, how
many beds are drifting, and the largest drift per
vital), served on its own by
`GET /diabetic-ketoacidosis` and carried in every
WebSocket frame, and the run summary (`--summary`)
reports the same totals from the last tick. Two honest
limitations, shared with status epilepticus: the drift
has no cap of its own — a very long ketoacidosis keeps
deteriorating the patient until it ends, and only the
plausible-envelope clamp on the reported reading
bounds it, so a scenario with a long window should use
a modest rate — and there is no glucose, ketone, pH,
or anion-gap vital of its own, so the ketoacidosis is
visible only through the drift and the
`diabetic_ketoacidosis` alarm, not a lab number. See
`scenarios/diabetic-ketoacidosis.json` for a runnable
example: over a seeded 220-tick run bed 0's patient is
in ketoacidosis from 5 s to 60 s, the
`diabetic_ketoacidosis` alarm raises at 5 s and clears
at 60 s, the respiratory rate climbs 0.25 a tick to
13.75 at 59 s — reading 27.09, with tachypnea raised
at 38 s and the NEWS2 respiratory-rate component at 3
— the heart rate climbs 0.7 bpm a tick to 38.5 —
reading 113.86 — the systolic falls 0.55 a tick to
-30.25 — reading 80.05, with hypotension raised at
51 s — the saturation falls 0.04 a tick to -2.2 —
reading 93.97 — and the temperature falls 0.01 a tick
to -0.55 — reading 36.32, score 9 (high, red) — then
all five recover 0.5 a tick once the gap closes, the
temperature drift gone at 61 s, the saturation drift
at 64 s, the respiratory-rate drift at 87 s, the
systolic at 120 s, and the heart rate back to zero at
136 s, while bed 1, not targeted, never drifts.

## Diabetic-ketoacidosis hooks

A patient going into diabetic ketoacidosis is the
moment a ward most needs the outside world to hear
about it — and the moment someone needs to start
fluids and insulin, because the patient is
deteriorating now and will keep drifting until the
anion gap closes. A ward that wants the outside
world to hear about that moment — a dashboard, a
pager, the team treating the ketoacidosis —
configures diabetic-ketoacidosis hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"diabetic_ketoacidosis_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `diabetic_ketoacidosis_started`
fires once, in the tick a patient goes into
ketoacidosis, with the diabetic-ketoacidosis
window (`"at"`, `"ends"`, `"duration"`), the beds
it covers — a diabetic-ketoacidosis window is
per-bed, so only the beds the event targets — and
the diabetic-ketoacidosis config, its drift rates
and its recovery rate, so a hook knows how fast
the patient will drift and recover.
`diabetic_ketoacidosis_ended` fires once, in the
tick the anion gap closes, with the same window
and config. A patient in ketoacidosis for
fifty-five ticks fires once, not fifty-five times,
and a second diabetic-ketoacidosis window fires
again — the start and end are per event, not per
run. An in-process callback gets the same payloads
in the tick the event fires (Python API only — a
scenario file cannot hold a callable), so scenario
code can page the team directly. Each event records
whether the hook was invoked (`"hook_invoked"`,
False with no hooks) and any synchronous error
(`"hook_errors"`), and the diabetic-ketoacidosis
summary carries the current state
(`"beds_affected"`, `"beds_drifting"`, `"max_drift"`,
per-bed `"diabetic_ketoacidosis_active"`,
`"diabetic_ketoacidosis_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
diabetic-ketoacidosis-hook totals
(`"diabetic_ketoacidosis_hooks"`: whether any hook
is configured, how many deliveries were invoked,
how many failed, how many retries were spent, and
how many deliveries eventually landed) — in
`GET /diabetic-ketoacidosis`, every snapshot and
WebSocket frame, and the run summary (`--summary`).
The same retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a
ward with none configured behaves exactly as
before. See `scenarios/diabetic-ketoacidosis-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's ketoacidosis starts at 5 s and the anion
gap closes at 60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked and 0
failed against a stub server.

## Thyroid storm

A `thyroid_storm` chaos event puts a patient in
thyroid storm for a window, so the patient
deteriorates off a stable baseline:

```json
{"type": "thyroid_storm", "at": 5, "duration": 55,
 "thyroid_storm": {"drift": {"heart_rate": 0.9,
                             "resp_rate": 0.18,
                             "systolic": 0.45,
                             "spo2": -0.03,
                             "temperature": 0.03},
                   "recovery_rate": 0.5}}
```

Any patient can go into thyroid storm: there is no
device to be on, so no patient flag gates the event
— which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the storm lasts, the patient's
true vitals move by the configured `drift` rates
per second — excess thyroid hormone drives a
hypermetabolic crisis, so the heart rate climbs
fastest as sinus tachycardia takes hold, the
temperature climbs with the fever, the systolic
pressure and respiratory rate climb, and the
saturation slips slightly — so the tachycardia and
fever alarms, the NEWS2 score, trend alerts, and
escalations all respond exactly as they would to a
patient genuinely in thyroid storm, and a
`thyroid_storm` alarm raises the tick it starts and
clears the tick the storm is brought under control.
It is a real change, not a sensor error: the drift
is added to the patient's walked vitals, like the
diabetic-ketoacidosis drift, and the reported
reading is still clamped inside the plausible
envelope. Once beta blockade and antithyroid
treatment bring the storm under control the drift
shrinks back toward zero at `recovery_rate` per
second, the patient stabilising on treatment. The
drift is cleared on a new admission, like the oxygen
deficit — and a storm still running starts drifting
the new patient again from zero. Every reading
carries its drift (`"thyroid_storm_drift"`), every
snapshot carries a `"thyroid_storm"` object with
the per-bed state — whether the patient is in
thyroid storm, when bringing the storm under
control ends the window, and how far each vital has
drifted — and ward totals (how many beds have a
patient in thyroid storm, how many beds are
drifting, and the largest drift per vital), served
on its own by `GET /thyroid-storm` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the last
tick. Two honest limitations, shared with diabetic
ketoacidosis: the drift has no cap of its own — a
very long storm keeps deteriorating the patient
until it ends, and only the plausible-envelope
clamp on the reported reading bounds it, so a
scenario with a long window should use a modest
rate — and there is no thyroid-hormone vital of its
own, so the storm is visible only through the drift
and the `thyroid_storm` alarm, not a lab number.
See `scenarios/thyroid-storm.json` for a runnable
example: over a seeded 220-tick run bed 0's patient
is in thyroid storm from 5 s to 60 s, the
`thyroid_storm` alarm raises at 5 s and clears at
60 s, the heart rate climbs 0.9 bpm a tick to 49.5
at 59 s — reading 124.86, with tachycardia raised
at 47 s — the temperature climbs 0.03 a tick to
1.65 — reading 38.52, with fever raised at 59 s and
the NEWS2 temperature component at 1 — the systolic
climbs 0.45 a tick to 24.75 — reading 135.05 — the
respiratory rate climbs 0.18 a tick to 9.9 —
reading 23.24 — and the saturation falls 0.03 a
tick to -1.65 — reading 94.52, score 6 (medium) —
then all five recover 0.5 a tick once the storm is
controlled, the temperature and saturation drift
gone at 63 s, the respiratory-rate drift at 79 s,
the systolic at 109 s, and the heart rate back to
zero at 158 s, while bed 1, not targeted, never
drifts.

## Thyroid-storm hooks

A patient going into thyroid storm is the moment a
ward most needs the outside world to hear about
it — and the moment someone needs to start beta
blockade and antithyroid treatment, because the
patient is deteriorating now and will keep
drifting until the storm is brought under
control. A ward that wants the outside world to
hear about that moment — a dashboard, a pager,
the team treating the storm — configures
thyroid-storm hooks, the same channels as the
NEWS2 hooks (webhook and/or in-process callback),
on the same best-effort, never-fatal terms:

```json
{"thyroid_storm_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `thyroid_storm_started` fires
once, in the tick a patient goes into thyroid
storm, with the thyroid-storm window (`"at"`,
`"ends"`, `"duration"`), the beds it covers — a
thyroid-storm window is per-bed, so only the beds
the event targets — and the thyroid-storm
config, its drift rates and its recovery rate,
so a hook knows how fast the patient will drift
and recover. `thyroid_storm_ended` fires once,
in the tick the storm is brought under control,
with the same window and config. A patient in
thyroid storm for fifty-five ticks fires once,
not fifty-five times, and a second thyroid-storm
window fires again — the start and end are per
event, not per run. An in-process callback gets
the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a
callable), so scenario code can page the team
directly. Each event records whether the hook
was invoked (`"hook_invoked"`, False with no
hooks) and any synchronous error
(`"hook_errors"`), and the thyroid-storm summary
carries the current state (`"beds_affected"`,
`"beds_drifting"`, `"max_drift"`, per-bed
`"thyroid_storm_active"`, `"thyroid_storm_until"`,
and `"drift"`), the event totals
(`"event_count"`, the full `"events"` history)
and the ward thyroid-storm-hook totals
(`"thyroid_storm_hooks"`: whether any hook is
configured, how many deliveries were invoked,
how many failed, how many retries were spent,
and how many deliveries eventually landed) — in
`GET /thyroid-storm`, every snapshot and
WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and
the event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/thyroid-storm-hooks.json` for a
runnable example: over a seeded 65-tick run bed
0's thyroid storm starts at 5 s and is brought
under control at 60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked and 0
failed against a stub server.

## Malignant hyperthermia

A `malignant_hyperthermia` chaos event puts a
patient in malignant hyperthermia for a window, so
the patient deteriorates off a stable baseline:

```json
{"type": "malignant_hyperthermia", "at": 5,
 "duration": 55,
 "malignant_hyperthermia": {"drift": {"heart_rate": 0.9,
                             "resp_rate": 0.22,
                             "systolic": 0.35,
                             "spo2": -0.05,
                             "temperature": 0.05},
                   "recovery_rate": 0.5}}
```

Any patient can develop malignant hyperthermia:
there is no device to be on, so no patient flag
gates the event — which patient is affected is the
event's target beds, and a bed the event does not
target is untouched. While the crisis lasts, the
patient's true vitals move by the configured
`drift` rates per second — a triggering anaesthetic
sets off a hypermetabolic crisis, so the
temperature climbs fastest of any kind, the heart
rate, respiratory rate, and systolic pressure
climb, and the saturation slips — so the fever,
tachypnea, and tachycardia alarms, the NEWS2 score,
trend alerts, and escalations all respond exactly
as they would to a patient genuinely in malignant
hyperthermia, and a `malignant_hyperthermia` alarm
raises the tick it starts and clears the tick
dantrolene and cooling treat it. It is a real
change, not a sensor error: the drift is added to
the patient's walked vitals, like the thyroid-storm
drift, and the reported reading is still clamped
inside the plausible envelope. Once dantrolene and
cooling treat the crisis the drift shrinks back
toward zero at `recovery_rate` per second, the
patient stabilising on treatment. The drift is
cleared on a new admission, like the oxygen deficit
— and a crisis still running starts drifting the
new patient again from zero. Every reading carries
its drift (`"malignant_hyperthermia_drift"`), every
snapshot carries a `"malignant_hyperthermia"` object
with the per-bed state — whether the patient is in
malignant hyperthermia, when dantrolene and cooling
end the window, and how far each vital has drifted
— and ward totals (how many beds have a patient in
malignant hyperthermia, how many beds are drifting,
and the largest drift per vital), served on its own
by `GET /malignant-hyperthermia` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the last
tick. Two honest limitations, shared with thyroid
storm: the drift has no cap of its own — a very
long crisis keeps deteriorating the patient until
it ends, and only the plausible-envelope clamp on
the reported reading bounds it, so a scenario with
a long window should use a modest rate — and there
is no core-temperature or end-tidal CO2 vital of
its own, so the crisis is visible only through the
drift and the `malignant_hyperthermia` alarm, not a
lab number. See
`scenarios/malignant-hyperthermia.json` for a
runnable example: over a seeded 220-tick run bed 0's
patient is in malignant hyperthermia from 5 s to
60 s, the `malignant_hyperthermia` alarm raises at
5 s and clears at 60 s, the temperature climbs 0.05
a tick to 2.75 at 59 s — reading 39.62, with fever
raised at 38 s and the NEWS2 temperature component
at 2 — the heart rate climbs 0.9 bpm a tick to 49.5
— reading 124.86, with tachycardia raised at 47 s —
the respiratory rate climbs 0.22 a tick to 12.1 —
reading 25.44, with tachypnea raised at 45 s — the
systolic climbs 0.35 a tick to 19.25 — reading
129.55 — and the saturation falls 0.05 a tick to
-2.75 — reading 93.42, score 8 (high) — then all
five recover 0.5 a tick once dantrolene and cooling
treat the crisis, the temperature and saturation
drift gone at 65 s, the respiratory-rate drift at
84 s, the systolic at 98 s, and the heart rate back
to zero at 158 s, while bed 1, not targeted, never
drifts.

## Malignant-hyperthermia hooks

A patient going into malignant hyperthermia is the
moment a ward most needs the outside world to hear
about it — and the moment someone needs to start
dantrolene and cooling, because the patient is
deteriorating now and will keep drifting until the
crisis is treated. A ward that wants the outside
world to hear about that moment — a dashboard, a
pager, the team treating the crisis — configures
malignant-hyperthermia hooks, the same channels as
the NEWS2 hooks (webhook and/or in-process
callback), on the same best-effort, never-fatal
terms:

```json
{"malignant_hyperthermia_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `malignant_hyperthermia_started`
fires once, in the tick a patient goes into
malignant hyperthermia, with the
malignant-hyperthermia window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — a
malignant-hyperthermia window is per-bed, so only
the beds the event targets — and the
malignant-hyperthermia config, its drift rates and
its recovery rate, so a hook knows how fast the
patient will drift and recover.
`malignant_hyperthermia_ended` fires once, in the
tick dantrolene and cooling treat the crisis, with
the same window and config. A patient in malignant
hyperthermia for fifty-five ticks fires once, not
fifty-five times, and a second
malignant-hyperthermia window fires again — the
start and end are per event, not per run. An
in-process callback gets the same payloads in the
tick the event fires (Python API only — a scenario
file cannot hold a callable), so scenario code can
page the team directly. Each event records whether
the hook was invoked (`"hook_invoked"`, False with
no hooks) and any synchronous error
(`"hook_errors"`), and the malignant-hyperthermia
summary carries the current state
(`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"malignant_hyperthermia_active"`,
`"malignant_hyperthermia_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
malignant-hyperthermia-hook totals
(`"malignant_hyperthermia_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /malignant-hyperthermia`, every snapshot
and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/malignant-hyperthermia-hooks.json` for
a runnable example: over a seeded 65-tick run bed
0's malignant hyperthermia starts at 5 s and
dantrolene and cooling treat the crisis at 60 s —
POSTed to the configured webhook, with 2 hook
deliveries invoked and 0 failed against a stub
server.

## Tension pneumothorax

A `tension_pneumothorax` chaos event gives a
patient a tension pneumothorax for a window, so
the patient deteriorates off a stable baseline:

```json
{"type": "tension_pneumothorax", "at": 5,
 "duration": 55,
 "tension_pneumothorax": {"drift": {"heart_rate": 0.75,
                             "resp_rate": 0.32,
                             "systolic": -0.45,
                             "spo2": -0.22,
                             "temperature": -0.01},
                   "recovery_rate": 0.5}}
```

Any patient can develop a tension pneumothorax:
there is no device to be on, so no patient flag
gates the event — which patient is affected is the
event's target beds, and a bed the event does not
target is untouched. While the tension lasts, the
patient's true vitals move by the configured
`drift` rates per second — a pleural air leak
collapses the lung and obstructs venous return, so
the respiratory rate climbs fastest of any kind,
the heart rate climbs, and the saturation,
systolic pressure, and temperature fall — so the
tachypnea, low_spo2, and hypotension alarms, the
NEWS2 score, trend alerts, and escalations all
respond exactly as they would to a patient
genuinely with a tension pneumothorax, and a
`tension_pneumothorax` alarm raises the tick it
starts and clears the tick needle decompression
and chest drainage relieve it. It is a real
change, not a sensor error: the drift is added to
the patient's walked vitals, like the
malignant-hyperthermia drift, and the reported
reading is still clamped inside the plausible
envelope. Once needle decompression and chest
drainage relieve the tension the drift shrinks
back toward zero at `recovery_rate` per second, the
patient stabilising on treatment. The drift is
cleared on a new admission, like the oxygen deficit
— and a tension still running starts drifting the
new patient again from zero. Every reading carries
its drift (`"tension_pneumothorax_drift"`), every
snapshot carries a `"tension_pneumothorax"` object
with the per-bed state — whether the patient has
a tension pneumothorax, when needle decompression
and chest drainage end the window, and how far
each vital has drifted — and ward totals (how
many beds have a patient with a tension
pneumothorax, how many beds are drifting,
and the largest drift per vital), served on its own
by `GET /tension-pneumothorax` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the last
tick. Two honest limitations, shared with malignant
hyperthermia: the drift has no cap of its own — a very
long tension keeps deteriorating the patient until
it ends, and only the plausible-envelope clamp on
the reported reading bounds it, so a scenario with
a long window should use a modest rate — and there
is no pleural-pressure or chest-drain vital of
its own, so the tension is visible only through the
drift and the `tension_pneumothorax` alarm, not a
pressure number. See
`scenarios/tension-pneumothorax.json` for a
runnable example: over a seeded 220-tick run bed 0's
patient has a tension pneumothorax from 5 s to
60 s, the `tension_pneumothorax` alarm raises at
5 s and clears at 60 s, the respiratory rate
climbs 0.32 a tick to 17.6 at 59 s — reading
30.94, with tachypnea first raised at 26 s and
the NEWS2 respiratory-rate component at 3 — the
saturation falls 0.22 a tick to -12.1 — reading
84.07, with low_spo2 raised at 38 s — the systolic
falls 0.45 a tick to -24.75 — reading 85.55, with
hypotension raised at 57 s — the heart rate climbs
0.75 bpm a tick to 41.25 — reading 116.61 — and
the temperature falls 0.01 a tick to -0.55 —
reading 36.32, score 11 (high) — then all five
recover 0.5 a tick once needle decompression and
chest drainage relieve the tension, the
temperature drift gone at 61 s, the saturation
drift at 84 s, the respiratory-rate drift at 95 s,
the systolic at 109 s, and the heart rate back to
zero at 142 s, while bed 1, not targeted, never
drifts.

## Tension-pneumothorax hooks

A patient developing a tension pneumothorax is the
moment a ward most needs the outside world to hear
about it — and the moment someone needs to perform
needle decompression and chest drainage, because the
patient is deteriorating now and will keep drifting
until the tension is relieved. A ward that wants the
outside world to hear about that moment — a
dashboard, a pager, the team relieving the tension —
configures tension-pneumothorax hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"tension_pneumothorax_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `tension_pneumothorax_started`
fires once, in the tick a patient develops a tension
pneumothorax, with the tension-pneumothorax window
(`"at"`, `"ends"`, `"duration"`), the beds it covers
— a tension-pneumothorax window is per-bed, so only
the beds the event targets — and the
tension-pneumothorax config, its drift rates and its
recovery rate, so a hook knows how fast the patient
will drift and recover. `tension_pneumothorax_ended`
fires once, in the tick needle decompression and
chest drainage relieve the tension, with the same
window and config. A patient with a tension
pneumothorax for fifty-five ticks fires once, not
fifty-five times, and a second tension-pneumothorax
window fires again — the start and end are per
event, not per run. An in-process callback gets the
same payloads in the tick the event fires (Python
API only — a scenario file cannot hold a callable),
so scenario code can page the team directly. Each
event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the
tension-pneumothorax summary carries the current
state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"tension_pneumothorax_active"`,
`"tension_pneumothorax_until"`, and `"drift"`), the
event totals (`"event_count"`, the full `"events"`
history) and the ward tension-pneumothorax-hook
totals (`"tension_pneumothorax_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed) —
in `GET /tension-pneumothorax`, every snapshot and
WebSocket frame, and the run summary (`--summary`).
The same retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a
ward with none configured behaves exactly as before.
See `scenarios/tension-pneumothorax-hooks.json` for
a runnable example: over a seeded 65-tick run bed
0's tension pneumothorax starts at 5 s and needle
decompression and chest drainage relieve the tension
at 60 s — POSTed to the configured webhook, with 2
hook deliveries invoked and 0 failed against a stub
server.

## Adrenal crisis

An `adrenal_crisis` chaos event puts a
patient in adrenal crisis for a window, so
the patient deteriorates off a stable baseline:

```json
{"type": "adrenal_crisis", "at": 5,
 "duration": 55,
 "adrenal_crisis": {"drift": {"heart_rate": 0.65,
                             "resp_rate": 0.2,
                             "systolic": -0.6,
                             "spo2": -0.04,
                             "temperature": 0.02},
                   "recovery_rate": 0.5}}
```

Any patient can go into adrenal crisis:
there is no device to be on, so no patient flag
gates the event — which patient is affected is the
event's target beds, and a bed the event does not
target is untouched. While the crisis lasts, the
patient's true vitals move by the configured
`drift` rates per second — cortisol deficiency
leaves vascular tone and volume unsupported, so
the systolic pressure falls fastest of any kind,
the heart rate, respiratory rate, and temperature
climb, and the saturation slips — so the
hypotension and tachypnea alarms, the
NEWS2 score, trend alerts, and escalations all
respond exactly as they would to a patient
genuinely in adrenal crisis, and an
`adrenal_crisis` alarm raises the tick it
starts and clears the tick stress-dose
hydrocortisone and fluids treat it. It is a real
change, not a sensor error: the drift is added to
the patient's walked vitals, like the
tension-pneumothorax drift, and the reported
reading is still clamped inside the plausible
envelope. Once stress-dose hydrocortisone and
fluids treat the crisis the drift shrinks
back toward zero at `recovery_rate` per second, the
patient stabilising on treatment. The drift is
cleared on a new admission, like the oxygen deficit
— and a crisis still running starts drifting the
new patient again from zero. Every reading carries
its drift (`"adrenal_crisis_drift"`), every
snapshot carries an `"adrenal_crisis"` object
with the per-bed state — whether the patient is
in adrenal crisis, when stress-dose
hydrocortisone and fluids end the window, and how
far each vital has drifted — and ward totals (how
many beds have a patient in adrenal crisis, how
many beds are drifting, and the largest drift per
vital), served on its own
by `GET /adrenal-crisis` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the last
tick. Two honest limitations, shared with tension
pneumothorax: the drift has no cap of its own — a very
long crisis keeps deteriorating the patient until
it ends, and only the plausible-envelope clamp on
the reported reading bounds it, so a scenario with
a long window should use a modest rate — and there
is no cortisol or blood-glucose vital of
its own, so the crisis is visible only through the
drift and the `adrenal_crisis` alarm, not a
hormone number. See
`scenarios/adrenal-crisis.json` for a
runnable example: over a seeded 220-tick run bed 0's
patient is in adrenal crisis from 5 s to
60 s, the `adrenal_crisis` alarm raises at
5 s and clears at 60 s, the systolic
falls 0.6 a tick to -33.0 at 59 s — reading
77.3, with hypotension first raised at 41 s and
the NEWS2 systolic component at 3 — the heart rate
climbs 0.65 bpm a tick to 35.75 — reading 111.11 —
the respiratory rate climbs 0.2 a tick to 11.0 —
reading 24.34, with tachypnea raised at 46 s —
the temperature climbs 0.02 a tick to 1.1 —
reading 37.97 — and the saturation slips 0.04 a
tick to -2.2 — reading 93.97, score 9 (high) —
then all five
recover 0.5 a tick once stress-dose hydrocortisone
and fluids treat the crisis, the
temperature drift gone at 62 s, the saturation
drift at 64 s, the respiratory-rate drift at
81 s, the systolic at 125 s, and the heart rate back to
zero at 131 s, while bed 1, not targeted, never
drifts.

## Adrenal-crisis hooks

A patient going into adrenal crisis is the
moment a ward most needs the outside world to hear
about it — and the moment someone needs to give
stress-dose hydrocortisone and fluids, because the
patient is deteriorating now and will keep drifting
until the crisis is treated. A ward that wants the
outside world to hear about that moment — a
dashboard, a pager, the team treating the crisis —
configures adrenal-crisis hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"adrenal_crisis_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `adrenal_crisis_started`
fires once, in the tick a patient goes into adrenal
crisis, with the adrenal-crisis window
(`"at"`, `"ends"`, `"duration"`), the beds it covers
— an adrenal-crisis window is per-bed, so only
the beds the event targets — and the
adrenal-crisis config, its drift rates and its
recovery rate, so a hook knows how fast the patient
will drift and recover. `adrenal_crisis_ended`
fires once, in the tick stress-dose hydrocortisone
and fluids treat the crisis, with the same
window and config. A patient in adrenal
crisis for fifty-five ticks fires once, not
fifty-five times, and a second adrenal-crisis
window fires again — the start and end are per
event, not per run. An in-process callback gets the
same payloads in the tick the event fires (Python
API only — a scenario file cannot hold a callable),
so scenario code can page the team directly. Each
event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the
adrenal-crisis summary carries the current
state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"adrenal_crisis_active"`,
`"adrenal_crisis_until"`, and `"drift"`), the
event totals (`"event_count"`, the full `"events"`
history) and the ward adrenal-crisis-hook
totals (`"adrenal_crisis_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed) —
in `GET /adrenal-crisis`, every snapshot and
WebSocket frame, and the run summary (`--summary`).
The same retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a
ward with none configured behaves exactly as before.
See `scenarios/adrenal-crisis-hooks.json` for
a runnable example: over a seeded 65-tick run bed
0's adrenal crisis starts at 5 s and stress-dose
hydrocortisone and fluids treat the crisis
at 60 s — POSTed to the configured webhook, with 2
hook deliveries invoked and 0 failed against a stub
server.

## Cardiogenic shock

A `cardiogenic_shock` chaos event puts a
patient in cardiogenic shock for a window, so
the patient deteriorates off a stable baseline:

```json
{"type": "cardiogenic_shock", "at": 5,
 "duration": 55,
 "cardiogenic_shock": {"drift": {"heart_rate": 0.6,
                             "resp_rate": 0.22,
                             "systolic": -0.5,
                             "spo2": -0.08,
                             "temperature": -0.015},
                   "recovery_rate": 0.5}}
```

Any patient can go into cardiogenic shock:
there is no device to be on, so no patient flag
gates the event — which patient is affected is the
event's target beds, and a bed the event does not
target is untouched. While the shock lasts, the
patient's true vitals move by the configured
`drift` rates per second — a failing heart can no
longer maintain cardiac output, so the systolic
pressure falls, the heart rate and respiratory
rate climb to compensate, the saturation falls as
the lungs congest, and the temperature falls as
the peripheries shut down cool and clammy — so
the hypotension and tachypnea alarms, the
NEWS2 score, trend alerts, and escalations all
respond exactly as they would to a patient
genuinely in cardiogenic shock, and a
`cardiogenic_shock` alarm raises the tick it
starts and clears the tick inotrope support and
reperfusion stabilise the pump. It is a real
change, not a sensor error: the drift is added to
the patient's walked vitals, like the
adrenal-crisis drift, and the reported
reading is still clamped inside the plausible
envelope. Once inotrope support and reperfusion
stabilise the pump the drift shrinks
back toward zero at `recovery_rate` per second, the
patient stabilising on treatment. The drift is
cleared on a new admission, like the oxygen deficit
— and a shock still running starts drifting the
new patient again from zero. Every reading carries
its drift (`"cardiogenic_shock_drift"`), every
snapshot carries a `"cardiogenic_shock"` object
with the per-bed state — whether the patient is
in cardiogenic shock, when inotrope support and
reperfusion end the window, and how
far each vital has drifted — and ward totals (how
many beds have a patient in cardiogenic shock, how
many beds are drifting, and the largest drift per
vital), served on its own
by `GET /cardiogenic-shock` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the last
tick. Two honest limitations, shared with adrenal
crisis: the drift has no cap of its own — a very
long shock keeps deteriorating the patient until
it ends, and only the plausible-envelope clamp on
the reported reading bounds it, so a scenario with
a long window should use a modest rate — and there
is no cardiac-output or lactate vital of
its own, so the shock is visible only through the
drift and the `cardiogenic_shock` alarm, not a
pump number. See
`scenarios/cardiogenic-shock.json` for a
runnable example: over a seeded 220-tick run bed 0's
patient is in cardiogenic shock from 5 s to
60 s, the `cardiogenic_shock` alarm raises at
5 s and clears at 60 s, the systolic
falls 0.5 a tick to -27.5 at 59 s — reading
82.8, with hypotension first raised at 56 s and
the NEWS2 systolic component at 3 — the heart rate
climbs 0.6 bpm a tick to 33.0 — reading 108.36 —
the respiratory rate climbs 0.22 a tick to 12.1 —
reading 25.44, with tachypnea raised at 45 s —
the saturation falls 0.08 a tick to -4.4 —
reading 91.77 — and the temperature falls 0.015 a
tick to -0.825 — reading 36.04, score 9 (high) —
then all five
recover 0.5 a tick once inotrope support and
reperfusion stabilise the pump, the
temperature drift gone at 61 s, the saturation
drift at 68 s, the respiratory-rate drift at
84 s, the systolic at 114 s, and the heart rate back to
zero at 125 s, while bed 1, not targeted, never
drifts.

## Cardiogenic-shock hooks

A patient going into cardiogenic shock is the
moment a ward most needs the outside world to hear
about it — and the moment someone needs to start
inotrope support and reperfusion, because the
patient is deteriorating now and will keep drifting
until the pump is stabilised. A ward that wants the
outside world to hear about that moment — a
dashboard, a pager, the team treating the shock —
configures cardiogenic-shock hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"cardiogenic_shock_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `cardiogenic_shock_started`
fires once, in the tick a patient goes into
cardiogenic shock, with the cardiogenic-shock
window (`"at"`, `"ends"`, `"duration"`), the beds
it covers — a cardiogenic-shock window is per-bed,
so only the beds the event targets — and the
cardiogenic-shock config, its drift rates and its
recovery rate, so a hook knows how fast the patient
will drift and recover. `cardiogenic_shock_ended`
fires once, in the tick inotrope support and
reperfusion stabilise the pump, with the same
window and config. A patient in cardiogenic
shock for fifty-five ticks fires once, not
fifty-five times, and a second cardiogenic-shock
window fires again — the start and end are per
event, not per run. An in-process callback gets the
same payloads in the tick the event fires (Python
API only — a scenario file cannot hold a callable),
so scenario code can page the team directly. Each
event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the
cardiogenic-shock summary carries the current
state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"cardiogenic_shock_active"`,
`"cardiogenic_shock_until"`, and `"drift"`), the
event totals (`"event_count"`, the full `"events"`
history) and the ward cardiogenic-shock-hook
totals (`"cardiogenic_shock_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed) —
in `GET /cardiogenic-shock`, every snapshot and
WebSocket frame, and the run summary (`--summary`).
The same retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a
ward with none configured behaves exactly as before.
See `scenarios/cardiogenic-shock-hooks.json` for
a runnable example: over a seeded 65-tick run bed
0's cardiogenic shock starts at 5 s and inotrope
support and reperfusion stabilise the pump
at 60 s — POSTed to the configured webhook, with 2
hook deliveries invoked and 0 failed against a stub
server.

## Pericardial tamponade

A `pericardial_tamponade` chaos event puts a
patient in pericardial tamponade for a window, so
the patient deteriorates off a stable baseline:

```json
{"type": "pericardial_tamponade", "at": 5,
 "duration": 55,
 "pericardial_tamponade":
   {"drift": {"heart_rate": 0.7,
              "resp_rate": 0.25,
              "systolic": -0.65,
              "spo2": -0.09,
              "temperature": -0.01},
    "recovery_rate": 0.55}}
```

Any patient can develop pericardial tamponade:
there is no device to be on, so no patient flag
gates the event — which patient is affected is
the event's target beds, and a bed the event does
not target is untouched. While the tamponade
lasts, the patient's true vitals move by the
configured `drift` rates per second — fluid in
the pericardial sac compresses the heart and
stops it filling, so the systolic pressure falls
as stroke volume drops, the heart rate and
respiratory rate climb to compensate, the
saturation falls as output fails, and the
temperature falls as the peripheries shut down —
so the hypotension and tachypnea alarms, the
NEWS2 score, trend alerts, and escalations all
respond exactly as they would to a patient
genuinely in pericardial tamponade, and a
`pericardial_tamponade` alarm raises the tick it
starts and clears the tick pericardiocentesis
drains the sac. It is a real change, not a sensor
error: the drift is added to the patient's walked
vitals, like the cardiogenic-shock drift, and the
reported reading is still clamped inside the
plausible envelope. Once pericardiocentesis
drains the sac the drift shrinks back toward zero
at `recovery_rate` per second, the patient
stabilising on treatment. The drift is cleared on
a new admission, like the oxygen deficit — and a
tamponade still running starts drifting the new
patient again from zero. Every reading carries
its drift (`"pericardial_tamponade_drift"`), every
snapshot carries a `"pericardial_tamponade"`
object with the per-bed state — whether the
patient is in pericardial tamponade, when
pericardiocentesis ends the window, and how far
each vital has drifted — and ward totals (how
many beds have a patient in pericardial
tamponade, how many beds are drifting, and the
largest drift per vital), served on its own by
`GET /pericardial-tamponade` and carried in every
WebSocket frame, and the run summary
(`--summary`) reports the same totals from the
last tick. Two honest limitations, shared with
cardiogenic shock: the drift has no cap of its
own — a very long tamponade keeps deteriorating
the patient until it ends, and only the
plausible-envelope clamp on the reported reading
bounds it, so a scenario with a long window
should use a modest rate — and there is no
stroke-volume or pericardial-pressure vital of
its own, so the tamponade is visible only through
the drift and the `pericardial_tamponade` alarm,
not a filling number. See
`scenarios/pericardial-tamponade.json` for a
runnable example: over a seeded 220-tick run bed
0's patient is in pericardial tamponade from 5 s
to 60 s, the `pericardial_tamponade` alarm raises
at 5 s and clears at 60 s, the systolic falls
0.65 a tick to -35.75 at 59 s — reading 74.55,
with hypotension first raised at 40 s and the
NEWS2 systolic component at 3 — the heart rate
climbs 0.7 bpm a tick to 38.5 — reading 113.86 —
the respiratory rate climbs 0.25 a tick to 13.75
— reading 27.09, with tachypnea first raised at
38 s — the saturation falls 0.09 a tick to -4.95
— reading 91.22 — and the temperature falls
0.01 a tick to -0.55 — reading 36.32, score 10
(high) — then all five recover 0.55 a tick once
pericardiocentesis drains the sac, the
temperature drift gone at 60 s, the saturation
drift at 68 s, the respiratory-rate drift at
84 s, the systolic at 124 s, and the heart rate
back to zero at 129 s, while bed 1, not targeted,
never drifts.

## Pericardial-tamponade hooks

A patient going into pericardial tamponade is the
moment a ward most needs the outside world to hear
about it — and the moment someone needs to perform
pericardiocentesis, because the patient is
deteriorating now and will keep drifting until the
sac is drained and the heart can fill again. A ward
that wants the outside world to hear about that
moment — a dashboard, a pager, the team draining
the sac — configures pericardial-tamponade hooks,
the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"pericardial_tamponade_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `pericardial_tamponade_started`
fires once, in the tick a patient goes into
pericardial tamponade, with the pericardial-tamponade
window (`"at"`, `"ends"`, `"duration"`), the beds
it covers — a pericardial-tamponade window is per-bed,
so only the beds the event targets — and the
pericardial-tamponade config, its drift rates and its
recovery rate, so a hook knows how fast the patient
will drift and recover. `pericardial_tamponade_ended`
fires once, in the tick pericardiocentesis
drains the sac, with the same
window and config. A patient in pericardial
tamponade for fifty-five ticks fires once, not
fifty-five times, and a second pericardial-tamponade
window fires again — the start and end are per
event, not per run. An in-process callback gets the
same payloads in the tick the event fires (Python
API only — a scenario file cannot hold a callable),
so scenario code can page the team directly. Each
event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the
pericardial-tamponade summary carries the current
state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"pericardial_tamponade_active"`,
`"pericardial_tamponade_until"`, and `"drift"`), the
event totals (`"event_count"`, the full `"events"`
history) and the ward pericardial-tamponade-hook
totals (`"pericardial_tamponade_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed) —
in `GET /pericardial-tamponade`, every snapshot and
WebSocket frame, and the run summary (`--summary`).
The same retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a
ward with none configured behaves exactly as before.
See `scenarios/pericardial-tamponade-hooks.json` for
a runnable example: over a seeded 65-tick run bed
0's pericardial tamponade starts at 5 s and
pericardiocentesis drains the sac at 60 s —
POSTed to the configured webhook, with 2
hook deliveries invoked and 0 failed against a stub
server.


## Asthma exacerbation

An `asthma_exacerbation` chaos event puts a
patient in a severe asthma exacerbation for a
window, so the patient deteriorates off a stable
baseline:

```json
{"type": "asthma_exacerbation", "at": 5,
 "duration": 55,
 "asthma_exacerbation":
   {"drift": {"heart_rate": 0.65,
              "resp_rate": 0.35,
              "systolic": 0.3,
              "spo2": -0.18,
              "temperature": 0.01},
    "recovery_rate": 0.5}}
```

Any patient can develop an asthma exacerbation:
there is no device to be on, so no patient flag
gates the event — which patient is affected is
the event's target beds, and a bed the event does
not target is untouched. While the exacerbation
lasts, the patient's true vitals move by the
configured `drift` rates per second — narrowed,
inflamed airways obstruct airflow, so the
respiratory rate climbs fastest of any kind as
the patient works to move air, the saturation
falls as ventilation fails to match perfusion,
the heart rate and systolic pressure climb with
the sympathetic surge and the work of breathing,
and the temperature edges up — so the tachypnea
and low_spo2 alarms, the NEWS2 score, trend
alerts, and escalations all respond exactly as
they would to a patient genuinely in a severe
asthma exacerbation, and an
`asthma_exacerbation` alarm raises the tick it
starts and clears the tick bronchodilators and
steroids open the airways. It is a real change,
not a sensor error: the drift is added to the
patient's walked vitals, like the
pericardial-tamponade drift, and the reported
reading is still clamped inside the plausible
envelope. Once the airways open the drift shrinks
back toward zero at `recovery_rate` per second,
the patient stabilising on treatment. The drift
is cleared on a new admission, like the oxygen
deficit — and an exacerbation still running
starts drifting the new patient again from zero.
Every reading carries its drift
(`"asthma_exacerbation_drift"`), every snapshot
carries an `"asthma_exacerbation"` object with
the per-bed state — whether the patient is in a
severe asthma exacerbation, when
bronchodilators and steroids end the window, and
how far each vital has drifted — and ward totals
(how many beds have a patient in an asthma
exacerbation, how many beds are drifting, and
the largest drift per vital), served on its own
by `GET /asthma-exacerbation` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the
last tick. Two honest limitations, shared with
pericardial tamponade: the drift has no cap of
its own — a very long exacerbation keeps
deteriorating the patient until it ends, and
only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a
long window should use a modest rate — and there
is no airflow or peak-flow vital of its own, so
the exacerbation is visible only through the
drift and the `asthma_exacerbation` alarm, not
an obstruction number. See
`scenarios/asthma-exacerbation.json` for a
runnable example: over a seeded 220-tick run bed
0's patient is in a severe asthma exacerbation
from 5 s to 60 s, the `asthma_exacerbation`
alarm raises at 5 s and clears at 60 s, the
respiratory rate climbs 0.35 a tick to 19.25 at
59 s — reading 32.59, with tachypnea first
raised at 25 s and the NEWS2 respiratory
component at 3 — the saturation falls 0.18 a
tick to -9.9 — reading 86.27, with low_spo2
raised at 44 s and cleared at 64 s — the heart
rate climbs 0.65 bpm a tick to 35.75 — reading
111.11 — the systolic climbs 0.3 a tick to 16.5
— reading 126.8 — and the temperature edges up
0.01 a tick to 0.55 — reading 37.42, score 8
(high) — then all five recover 0.5 a tick once
bronchodilators and steroids open the airways,
the temperature drift gone at 61 s, the
saturation drift at 79 s, the systolic at 92 s,
the respiratory-rate drift at 98 s, and the
heart rate back to zero at 131 s, while bed 1,
not targeted, never drifts.

## Asthma-exacerbation hooks

A patient going into a severe asthma exacerbation
is the moment a ward most needs the outside world
to hear about it — and the moment someone needs to
give bronchodilators and steroids, because the
patient is deteriorating now and will keep
drifting until the airways open and they can move
air again. A ward that wants the outside world to
hear about that moment — a dashboard, a pager, the
team treating the exacerbation — configures
asthma-exacerbation hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"asthma_exacerbation_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `asthma_exacerbation_started`
fires once, in the tick a patient goes into a
severe asthma exacerbation, with the
asthma-exacerbation window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — an
asthma-exacerbation window is per-bed, so only
the beds the event targets — and the
asthma-exacerbation config, its drift rates and
its recovery rate, so a hook knows how fast the
patient will drift and recover.
`asthma_exacerbation_ended` fires once, in the
tick bronchodilators and steroids open the
airways, with the same window and config. A
patient in a severe asthma exacerbation for
fifty-five ticks fires once, not fifty-five
times, and a second asthma-exacerbation window
fires again — the start and end are per event,
not per run. An in-process callback gets the same
payloads in the tick the event fires (Python API
only — a scenario file cannot hold a callable),
so scenario code can page the team directly. Each
event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the
asthma-exacerbation summary carries the current
state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"asthma_exacerbation_active"`,
`"asthma_exacerbation_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
asthma-exacerbation-hook totals
(`"asthma_exacerbation_hooks"`: whether any hook
is configured, how many deliveries were invoked,
how many failed, how many retries were spent, and
how many deliveries eventually landed) — in
`GET /asthma-exacerbation`, every snapshot and
WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/asthma-exacerbation-hooks.json` for a
runnable example: over a seeded 65-tick run bed
0's severe asthma exacerbation starts at 5 s and
bronchodilators and steroids open the airways at
60 s — POSTed to the configured webhook, with 2
hook deliveries invoked and 0 failed against a
stub server.


## Serotonin syndrome

A `serotonin_syndrome` chaos event puts a
patient in a severe serotonin syndrome for a
window, so the patient deteriorates off a stable
baseline:

```json
{"type": "serotonin_syndrome", "at": 5,
 "duration": 55,
 "serotonin_syndrome":
   {"drift": {"heart_rate": 0.65,
              "resp_rate": 0.35,
              "systolic": 0.3,
              "spo2": -0.18,
              "temperature": 0.01},
    "recovery_rate": 0.5}}
```

Any patient can develop a serotonin syndrome:
there is no device to be on, so no patient flag
gates the event — which patient is affected is
the event's target beds, and a bed the event does
not target is untouched. While the syndrome
lasts, the patient's true vitals move by the
configured `drift` rates per second — excess
serotonin drives hyperthermia, so the
respiratory rate climbs as
the patient struggles to shed heat, the saturation
falls as rigidity and hyperthermia raise demand,
the heart rate and systolic pressure climb with
the autonomic instability and muscle rigidity,
and the temperature climbs — so the tachypnea
and low_spo2 alarms, the NEWS2 score, trend
alerts, and escalations all respond exactly as
they would to a patient genuinely in a severe
serotonin syndrome, and a
`serotonin_syndrome` alarm raises the tick it
starts and clears the tick benzodiazepines and
cooling settle the syndrome. It is a real change,
not a sensor error: the drift is added to the
patient's walked vitals, like the
asthma-exacerbation drift, and the reported
reading is still clamped inside the plausible
envelope. Once the syndrome settles the drift shrinks
back toward zero at `recovery_rate` per second,
the patient stabilising on treatment. The drift
is cleared on a new admission, like the oxygen
deficit — and a syndrome still running
starts drifting the new patient again from zero.
Every reading carries its drift
(`"serotonin_syndrome_drift"`), every snapshot
carries an `"serotonin_syndrome"` object with
the per-bed state — whether the patient is in a
severe serotonin syndrome, when
benzodiazepines and cooling end the window, and
how far each vital has drifted — and ward totals
(how many beds have a patient in a serotonin
syndrome, how many beds are drifting, and
the largest drift per vital), served on its own
by `GET /serotonin-syndrome` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the
last tick. Two honest limitations, shared with
serotonin syndrome: the drift has no cap of
its own — a very long syndrome keeps
deteriorating the patient until it ends, and
only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a
long window should use a modest rate — and there
is no airflow or peak-flow vital of its own, so
the syndrome is visible only through the
drift and the `serotonin_syndrome` alarm, not
a serotonin number. See
`scenarios/serotonin-syndrome.json` for a
runnable example: over a seeded 220-tick run bed
0's patient is in a severe serotonin syndrome
from 5 s to 60 s, the `serotonin_syndrome`
alarm raises at 5 s and clears at 60 s, the
respiratory rate climbs 0.35 a tick to 19.25 at
59 s — reading 32.59, with tachypnea first
raised at 25 s and the NEWS2 respiratory
component at 3 — the saturation falls 0.18 a
tick to -9.9 — reading 86.27, with low_spo2
raised at 44 s and cleared at 64 s — the heart
rate climbs 0.65 bpm a tick to 35.75 — reading
111.11 — the systolic climbs 0.3 a tick to 16.5
— reading 126.8 — and the temperature climbs
0.01 a tick to 0.55 — reading 37.42, score 8
(high) — then all five recover 0.5 a tick once
benzodiazepines and cooling settle it,
the temperature drift gone at 61 s, the
saturation drift at 79 s, the systolic at 92 s,
the respiratory-rate drift at 98 s, and the
heart rate back to zero at 131 s, while bed 1,
not targeted, never drifts.

## Serotonin-syndrome hooks

A patient going into a severe serotonin syndrome
is the moment a ward most needs the outside world
to hear about it — and the moment someone needs to
give benzodiazepines and cooling, because the
patient is deteriorating now and will keep
drifting until the syndrome settles and their
temperature comes down. A ward that wants the outside world to
hear about that moment — a dashboard, a pager, the
team treating the syndrome — configures
serotonin-syndrome hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"serotonin_syndrome_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `serotonin_syndrome_started`
fires once, in the tick a patient goes into a
severe serotonin syndrome, with the
serotonin-syndrome window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — an
serotonin-syndrome window is per-bed, so only
the beds the event targets — and the
serotonin-syndrome config, its drift rates and
its recovery rate, so a hook knows how fast the
patient will drift and recover.
`serotonin_syndrome_ended` fires once, in the
tick benzodiazepines and cooling settle the
syndrome, with the same window and config. A
patient in a severe serotonin syndrome for
fifty-five ticks fires once, not fifty-five
times, and a second serotonin-syndrome window
fires again — the start and end are per event,
not per run. An in-process callback gets the same
payloads in the tick the event fires (Python API
only — a scenario file cannot hold a callable),
so scenario code can page the team directly. Each
event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the
serotonin-syndrome summary carries the current
state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"serotonin_syndrome_active"`,
`"serotonin_syndrome_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
serotonin-syndrome-hook totals
(`"serotonin_syndrome_hooks"`: whether any hook
is configured, how many deliveries were invoked,
how many failed, how many retries were spent, and
how many deliveries eventually landed) — in
`GET /serotonin-syndrome`, every snapshot and
WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/serotonin-syndrome-hooks.json` for a
runnable example: over a seeded 65-tick run bed
0's severe serotonin syndrome starts at 5 s and
benzodiazepines and cooling settle the syndrome at
60 s — POSTed to the configured webhook, with 2
hook deliveries invoked and 0 failed against a
stub server.


## Myocardial infarction

A `myocardial_infarction` chaos event puts a
patient having a myocardial infarction for a
window, so the patient deteriorates off a stable
baseline:

```json
{"type": "myocardial_infarction", "at": 5,
 "duration": 55,
 "myocardial_infarction":
   {"drift": {"heart_rate": 0.65,
              "resp_rate": 0.35,
              "systolic": -0.3,
              "spo2": -0.18,
              "temperature": 0.01},
    "recovery_rate": 0.5}}
```

Any patient can develop a myocardial infarction:
there is no device to be on, so no patient flag
gates the event — which patient is affected is
the event's target beds, and a bed the event does
not target is untouched. While the infarction
lasts, the patient's true vitals move by the
configured `drift` rates per second — a
blocked coronary artery starves the
heart muscle, so the respiratory rate climbs as
pain and pulmonary congestion build, the saturation
falls as the failing pump congests the lungs,
the heart rate climbs to compensate while the
systolic pressure falls with the lost pump function,
and the temperature climbs — so the tachypnea
and low_spo2 alarms, the NEWS2 score, trend
alerts, and escalations all respond exactly as
they would to a patient genuinely having a
myocardial infarction, and a
`myocardial_infarction` alarm raises the tick it
starts and clears the tick reperfusion therapy
settles the infarction. It is a real change,
not a sensor error: the drift is added to the
patient's walked vitals, like the
asthma-exacerbation drift, and the reported
reading is still clamped inside the plausible
envelope. Once the infarction settles the drift shrinks
back toward zero at `recovery_rate` per second,
the patient stabilising on treatment. The drift
is cleared on a new admission, like the oxygen
deficit — and a infarction still running
starts drifting the new patient again from zero.
Every reading carries its drift
(`"myocardial_infarction_drift"`), every snapshot
carries a `"myocardial_infarction"` object with
the per-bed state — whether the patient is having a
severe myocardial infarction, when
reperfusion therapy ends the window, and
how far each vital has drifted — and ward totals
(how many beds have a patient having a myocardial
infarction, how many beds are drifting, and
the largest drift per vital), served on its own
by `GET /myocardial-infarction` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the
last tick. Two honest limitations, shared with
serotonin syndrome: the drift has no cap of
its own — a very long infarction keeps
deteriorating the patient until it ends, and
only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a
long window should use a modest rate — and there
is no ECG or troponin vital of its own, so
the infarction is visible only through the
drift and the `myocardial_infarction` alarm, not
a troponin number. See
`scenarios/myocardial-infarction.json` for a
runnable example: over a seeded 220-tick run bed
0's patient is having a myocardial infarction
from 5 s to 60 s, the `myocardial_infarction`
alarm raises at 5 s and clears at 60 s, the
respiratory rate climbs 0.35 a tick to 19.25 at
59 s — reading 32.59, with tachypnea first
raised at 25 s and the NEWS2 respiratory
component at 3 — the saturation falls 0.18 a
tick to -9.9 — reading 86.27, with low_spo2
raised at 44 s and cleared at 64 s — the heart
rate climbs 0.65 bpm a tick to 35.75 — reading
111.11 — the systolic falls 0.3 a tick to -16.5
— reading 93.8 — and the temperature climbs
0.01 a tick to 0.55 — reading 37.42, score 10
(high) — then all five recover 0.5 a tick once
reperfusion therapy settles it,
the temperature drift gone at 61 s, the
saturation drift at 79 s, the systolic at 92 s,
the respiratory-rate drift at 98 s, and the
heart rate back to zero at 131 s, while bed 1,
not targeted, never drifts.

## Myocardial-infarction hooks

A patient having a myocardial infarction
is the moment a ward most needs the outside world
to hear about it — and the moment someone needs to
give reperfusion therapy, because the
patient is deteriorating now and will keep
drifting until the infarction settles and their
heart muscle is perfused again. A ward that wants the outside world to
hear about that moment — a dashboard, a pager, the
team treating the infarction — configures
myocardial-infarction hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"myocardial_infarction_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `myocardial_infarction_started`
fires once, in the tick a patient starts having a
myocardial infarction, with the
myocardial-infarction window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — a
myocardial-infarction window is per-bed, so only
the beds the event targets — and the
myocardial-infarction config, its drift rates and
its recovery rate, so a hook knows how fast the
patient will drift and recover.
`myocardial_infarction_ended` fires once, in the
tick reperfusion therapy settles the
infarction, with the same window and config. A
patient having a myocardial infarction for
fifty-five ticks fires once, not fifty-five
times, and a second myocardial-infarction window
fires again — the start and end are per event,
not per run. An in-process callback gets the same
payloads in the tick the event fires (Python API
only — a scenario file cannot hold a callable),
so scenario code can page the team directly. Each
event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the
myocardial-infarction summary carries the current
state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"myocardial_infarction_active"`,
`"myocardial_infarction_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
myocardial-infarction-hook totals
(`"myocardial_infarction_hooks"`: whether any hook
is configured, how many deliveries were invoked,
how many failed, how many retries were spent, and
how many deliveries eventually landed) — in
`GET /myocardial-infarction`, every snapshot and
WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/myocardial-infarction-hooks.json` for a
runnable example: over a seeded 65-tick run bed
0's myocardial infarction starts at 5 s and
reperfusion therapy settles the infarction at
60 s — POSTed to the configured webhook, with 2
hook deliveries invoked and 0 failed against a
stub server.

## Aortic dissection

An `aortic_dissection` chaos event puts a patient
having an aortic dissection for a window, so the
patient deteriorates off a stable baseline:

```json
{"type": "aortic_dissection", "at": 5,
 "duration": 55,
 "aortic_dissection":
   {"drift": {"heart_rate": 0.8,
              "resp_rate": 0.4,
              "systolic": -0.45,
              "spo2": -0.15,
              "temperature": 0.01},
    "recovery_rate": 0.5}}
```

Any patient can develop an aortic dissection:
there is no device to be on, so no patient flag
gates the event — which patient is affected is
the event's target beds, and a bed the event does
not target is untouched. While the dissection
lasts, the patient's true vitals move by the
configured `drift` rates per second — an intimal
tear splits the aortic wall and the false lumen
expands, so the respiratory rate climbs with the
tearing pain, the saturation falls as
malperfusion and pleural fluid build, the heart
rate climbs to compensate while the systolic
pressure falls as the false lumen steals flow
and blood is lost into the wall (hypotension
here is the grave sign, not the usual
hypertensive surge), and the temperature climbs
— so the tachypnea, low_spo2, and hypotension
alarms, the NEWS2 score, trend alerts, and
escalations all respond exactly as they would to
a patient genuinely having an aortic dissection,
and an `aortic_dissection` alarm raises the tick
it starts and clears the tick impulse control
and repair settle the dissection. It is a real
change, not a sensor error: the drift is added
to the patient's walked vitals, like the
myocardial-infarction drift, and the reported
reading is still clamped inside the plausible
envelope. Once the dissection settles the drift
shrinks back toward zero at `recovery_rate` per
second, the patient stabilising on treatment.
The drift is cleared on a new admission, like
the oxygen deficit — and a dissection still
running starts drifting the new patient again
from zero. Every reading carries its drift
(`"aortic_dissection_drift"`), every snapshot
carries an `"aortic_dissection"` object with the
per-bed state — whether the patient is having a
severe aortic dissection, when impulse control
and repair end the window, and how far each
vital has drifted — and ward totals (how many
beds have a patient having an aortic dissection,
how many beds are drifting, and the largest
drift per vital), served on its own by
`GET /aortic-dissection` and carried in every
WebSocket frame, and the run summary
(`--summary`) reports the same totals from the
last tick. Two honest limitations, shared with
myocardial infarction: the drift has no cap of
its own — a very long dissection keeps
deteriorating the patient until it ends, and
only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a
long window should use a modest rate — and there
is no pain score, imaging finding, or
inter-arm blood-pressure differential of its
own, so the dissection is visible only through
the drift and the `aortic_dissection` alarm, not
a tearing-pain number. See
`scenarios/aortic-dissection.json` for a
runnable example: over a seeded 220-tick run bed
0's patient is having an aortic dissection from
5 s to 60 s, the `aortic_dissection` alarm
raises at 5 s and clears at 60 s, the
respiratory rate climbs 0.4 a tick to 22.0 at
59 s — reading 35.34, with tachypnea raised at
20 s and the NEWS2 respiratory component at 3 —
the saturation falls 0.15 a tick to -8.25 —
reading 87.92, with low_spo2 raised at 47 s and
cleared at 62 s — the heart rate climbs 0.8 bpm
a tick to 44.0 — reading 119.36 — the systolic
falls 0.45 a tick to -24.75 — reading 85.55,
with hypotension raised at 57 s — and the
temperature climbs 0.01 a tick to 0.55 — reading
37.42, score 11 (high) — then all five recover
0.5 a tick once impulse control and repair
settle it, the temperature drift gone at 61 s,
the saturation drift at 76 s, the
respiratory-rate drift at 103 s, the systolic
at 109 s, and the heart rate back to zero at
147 s, while bed 1, not targeted, never drifts.

## Aortic-dissection hooks

A patient having an aortic dissection
is the moment a ward most needs the outside world
to hear about it — and the moment someone needs to
start impulse control and repair, because the
patient is deteriorating now and will keep
drifting until the dissection settles and their
aortic wall is repaired. A ward that wants the outside world to
hear about that moment — a dashboard, a pager, the
team treating the dissection — configures
aortic-dissection hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"aortic_dissection_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `aortic_dissection_started`
fires once, in the tick a patient starts having a
aortic dissection, with the
aortic-dissection window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — a
aortic-dissection window is per-bed, so only
the beds the event targets — and the
aortic-dissection config, its drift rates and
its recovery rate, so a hook knows how fast the
patient will drift and recover.
`aortic_dissection_ended` fires once, in the
tick impulse control and repair settle the
dissection, with the same window and config. A
patient having an aortic dissection for
fifty-five ticks fires once, not fifty-five
times, and a second aortic-dissection window
fires again — the start and end are per event,
not per run. An in-process callback gets the same
payloads in the tick the event fires (Python API
only — a scenario file cannot hold a callable),
so scenario code can page the team directly. Each
event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the
aortic-dissection summary carries the current
state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"aortic_dissection_active"`,
`"aortic_dissection_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
aortic-dissection-hook totals
(`"aortic_dissection_hooks"`: whether any hook
is configured, how many deliveries were invoked,
how many failed, how many retries were spent, and
how many deliveries eventually landed) — in
`GET /aortic-dissection`, every snapshot and
WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/aortic-dissection-hooks.json` for a
runnable example: over a seeded 65-tick run bed
0's aortic dissection starts at 5 s and
impulse control and repair settle the dissection at
60 s — POSTed to the configured webhook, with 2
hook deliveries invoked and 0 failed against a
stub server.

## Carbon monoxide poisoning

A `carbon_monoxide_poisoning` chaos event puts a
patient being poisoned by carbon monoxide for a
window, so the patient deteriorates off a stable
baseline:

```json
{"type": "carbon_monoxide_poisoning", "at": 5,
 "duration": 55,
 "carbon_monoxide_poisoning":
   {"drift": {"heart_rate": 0.6,
              "resp_rate": 0.35,
              "systolic": -0.4,
              "diastolic": -0.25,
              "temperature": 0.01},
    "recovery_rate": 0.5}}
```

Any patient can be poisoned: there is no device
to be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the poisoning lasts, the
patient's true vitals move by the configured
`drift` rates per second — carbon monoxide binds
haemoglobin far more avidly than oxygen and
starves the tissues, so the heart and respiratory
rates climb to compensate, the systolic and
diastolic pressures fall as myocardial depression
and vasodilation set in, and the temperature
climbs slightly — while the saturation the pulse
oximeter reports stays falsely reassuring,
because the oximeter cannot tell
carboxyhaemoglobin from oxyhaemoglobin: the
shipped scenario therefore drifts no `spo2` at
all, and NEWS2 scores its oxygen component zero
on a genuinely poisoned patient, exactly the
blind spot that makes carbon monoxide dangerous
on a real ward — so the tachypnea and hypotension
alarms, the NEWS2 score, trend alerts, and
escalations all respond exactly as they would to
a patient genuinely poisoned, and a
`carbon_monoxide_poisoning` alarm raises the tick
it starts and clears the tick removal from the
source and high-flow oxygen settle the poisoning.
It is a real change, not a sensor error: the
drift is added to the patient's walked vitals,
like the aortic-dissection drift, and the
reported reading is still clamped inside the
plausible envelope. Once the poisoning settles
the drift shrinks back toward zero at
`recovery_rate` per second, the patient
stabilising on treatment. The drift is cleared
on a new admission, like the oxygen deficit — and
a poisoning still running starts drifting the new
patient again from zero. Every reading carries
its drift (`"carbon_monoxide_poisoning_drift"`),
every snapshot carries a
`"carbon_monoxide_poisoning"` object with the
per-bed state — whether the patient is being
poisoned, when removal and high-flow oxygen end
the window, and how far each vital has drifted —
and ward totals (how many beds have a patient
being poisoned, how many beds are drifting, and
the largest drift per vital), served on its own
by `GET /carbon-monoxide-poisoning` and carried
in every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the
last tick. Two honest limitations, shared with
aortic dissection: the drift has no cap of its
own — a very long poisoning keeps deteriorating
the patient until it ends, and only the
plausible-envelope clamp on the reported reading
bounds it, so a scenario with a long window
should use a modest rate — and there is no
carboxyhaemoglobin level, co-oximetry reading, or
consciousness change of its own, so the poisoning
is visible only through the drift and the
`carbon_monoxide_poisoning` alarm, not a COHb
percentage; a scenario that wants the saturation
to fall late can simply add an `spo2` drift rate.
See `scenarios/carbon-monoxide-poisoning.json`
for a runnable example: over a seeded 220-tick
run bed 0's patient is poisoned from 5 s to 60 s,
the `carbon_monoxide_poisoning` alarm raises at
5 s and clears at 60 s, the respiratory rate
climbs 0.35 a tick to 19.25 at 59 s — reading
32.59, with tachypnea raised at 25 s and the
NEWS2 respiratory component at 3 — the heart
rate climbs 0.6 bpm a tick to 33.0 — reading
108.36 — the systolic falls 0.4 a tick to -22.0
— reading 88.3, with hypotension raised at
58 s — the diastolic falls 0.25 a tick to -13.75
— reading 60.77 — and the temperature climbs
0.01 a tick to 0.55 — reading 37.42, score 7
(high) — while the saturation, drifting not at
all, reads 96.17 and its NEWS2 component scores
zero — then all five recover 0.5 a tick once
removal and high-flow oxygen settle it, the
temperature drift gone at 61 s, the diastolic
drift at 87 s, the respiratory-rate drift at
98 s, the systolic at 103 s, and the heart rate
back to zero at 125 s, while bed 1, not
targeted, never drifts.

## Carbon-monoxide-poisoning hooks

A patient being poisoned by carbon monoxide
is the moment a ward most needs the outside world
to hear about it — and the moment someone needs to
remove them from the source and start high-flow
oxygen, because the patient is deteriorating now
and will keep drifting until the poisoning settles
— while the saturation the pulse oximeter reports
stays falsely reassuring, so the numbers alone
may not raise the alarm a dashboard expects. A
ward that wants the outside world to hear about
that moment — a dashboard, a pager, the team
treating the poisoning — configures
carbon-monoxide-poisoning hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"carbon_monoxide_poisoning_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `carbon_monoxide_poisoning_started`
fires once, in the tick a patient starts being
poisoned by carbon monoxide, with the
carbon-monoxide-poisoning window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — a
carbon-monoxide-poisoning window is per-bed, so
only the beds the event targets — and the
carbon-monoxide-poisoning config, its drift rates
and its recovery rate, so a hook knows how fast
the patient will drift and recover.
`carbon_monoxide_poisoning_ended` fires once, in
the tick removal from the source and high-flow
oxygen settle the poisoning, with the same window
and config. A patient being poisoned for
fifty-five ticks fires once, not fifty-five
times, and a second carbon-monoxide-poisoning
window fires again — the start and end are per
event, not per run. An in-process callback gets
the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a
callable), so scenario code can page the team
directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks)
and any synchronous error (`"hook_errors"`), and
the carbon-monoxide-poisoning summary carries the
current state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"carbon_monoxide_poisoning_active"`,
`"carbon_monoxide_poisoning_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
carbon-monoxide-poisoning-hook totals
(`"carbon_monoxide_poisoning_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /carbon-monoxide-poisoning`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/carbon-monoxide-poisoning-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's patient is poisoned from 5 s and removal
from the source and high-flow oxygen settle the
poisoning at 60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked and 0
failed against a stub server.


## Bacterial meningitis

A `bacterial_meningitis` chaos event puts a
patient developing bacterial meningitis for a
window, so the patient deteriorates off a stable
baseline:

```json
{"type": "bacterial_meningitis", "at": 5,
 "duration": 55,
 "bacterial_meningitis":
   {"drift": {"heart_rate": 0.55,
              "resp_rate": 0.3,
              "spo2": -0.04,
              "systolic": -0.35,
              "diastolic": -0.2,
              "temperature": 0.03},
    "recovery_rate": 0.5}}
```

Any patient can develop it: there is no device
to be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the meningitis lasts, the
patient's true vitals move by the configured
`drift` rates per second — bacteria inflame the
meninges and the infection spills toward sepsis,
so the temperature climbs as the fever mounts,
the heart and respiratory rates climb to
compensate, the saturation falls as ventilation
worsens, and the systolic and diastolic
pressures fall as vasodilation and capillary
leak set in — so the fever and tachypnea alarms,
the NEWS2 score, trend alerts, and escalations
all respond exactly as they would to a patient
genuinely developing meningitis, and a
`bacterial_meningitis` alarm raises the tick it
starts and clears the tick antibiotics and
supportive care settle the meningitis. It is a
real change, not a sensor error: the drift is
added to the patient's walked vitals, like the
carbon-monoxide-poisoning drift, and the
reported reading is still clamped inside the
plausible envelope. Once the meningitis settles
the drift shrinks back toward zero at
`recovery_rate` per second, the patient
stabilising on treatment. The drift is cleared
on a new admission, like the oxygen deficit —
and a meningitis still running starts drifting
the new patient again from zero. Every reading
carries its drift
(`"bacterial_meningitis_drift"`), every snapshot
carries a `"bacterial_meningitis"` object with
the per-bed state — whether the patient has
meningitis, when antibiotics and supportive
care end the window, and how far each vital has
drifted — and ward totals (how many beds have a
patient with meningitis, how many beds are
drifting, and the largest drift per vital),
served on its own by
`GET /bacterial-meningitis` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the
last tick. Two honest limitations, shared with
carbon monoxide poisoning: the drift has no cap
of its own — a very long meningitis keeps
deteriorating the patient until it ends, and
only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a
long window should use a modest rate — and
there is no pathogen, cerebrospinal-fluid
result, rash, neck stiffness, or consciousness
change of its own, so the meningitis is visible
only through the drift and the
`bacterial_meningitis` alarm. See
`scenarios/bacterial-meningitis.json` for a
runnable example: over a seeded 220-tick run bed
0's patient develops meningitis from 5 s to
60 s, the `bacterial_meningitis` alarm raises at
5 s and clears at 60 s, the respiratory rate
climbs 0.3 a tick to 16.5 at 59 s — reading
29.84, with tachypnea raised at 35 s and the
NEWS2 respiratory component at 3 — the heart
rate climbs 0.55 bpm a tick to 30.25 — reading
105.61 — the saturation falls 0.04 a tick to
-2.2 — reading 93.97 — the systolic falls 0.35 a
tick to -19.25 — reading 91.05 — the diastolic
falls 0.2 a tick to -11.0 — reading 63.52 — and
the temperature climbs 0.03 a tick to 1.65 —
reading 38.52, with fever raised at 59 s, score
8 (high) — then all six recover 0.5 a tick once
antibiotics and supportive care settle it, the
temperature drift gone at 63 s, the saturation
drift at 64 s, the diastolic drift at 81 s, the
respiratory-rate drift at 92 s, the systolic at
98 s, and the heart rate back to zero at 120 s,
while bed 1, not targeted, never drifts.

## Acute pancreatitis

A `acute_pancreatitis` chaos event puts a
patient developing acute pancreatitis for a
window, so the patient deteriorates off a stable
baseline:

```json
{"type": "acute_pancreatitis", "at": 5,
 "duration": 55,
 "acute_pancreatitis":
   {"drift": {"heart_rate": 0.65,
              "resp_rate": 0.28,
              "spo2": -0.06,
              "systolic": -0.38,
              "diastolic": -0.22,
              "temperature": 0.02},
    "recovery_rate": 0.5}}
```

Any patient can develop it: there is no device
to be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the pancreatitis lasts, the
patient's true vitals move by the configured
`drift` rates per second — pancreatic enzymes inflame the
pancreas and the systemic inflammation builds,
so the temperature climbs as the inflammation mounts,
the heart and respiratory rates climb to
compensate, the saturation falls as ventilation
worsens, and the systolic and diastolic
pressures fall as fluid sequestration and
vasodilation set in — so the tachypnea and
hypotension alarms,
the NEWS2 score, trend alerts, and escalations
all respond exactly as they would to a patient
genuinely developing pancreatitis, and a
`acute_pancreatitis` alarm raises the tick it
starts and clears the tick fluids, analgesia and
supportive care settle the pancreatitis. It is a
real change, not a sensor error: the drift is
added to the patient's walked vitals, like the
bacterial-meningitis drift, and the
reported reading is still clamped inside the
plausible envelope. Once the pancreatitis settles
the drift shrinks back toward zero at
`recovery_rate` per second, the patient
stabilising on treatment. The drift is cleared
on a new admission, like the oxygen deficit —
and a pancreatitis still running starts drifting
the new patient again from zero. Every reading
carries its drift
(`"acute_pancreatitis_drift"`), every snapshot
carries a `"acute_pancreatitis"` object with
the per-bed state — whether the patient has
pancreatitis, when fluids, analgesia and supportive
care end the window, and how far each vital has
drifted — and ward totals (how many beds have a
patient with pancreatitis, how many beds are
drifting, and the largest drift per vital),
served on its own by
`GET /acute-pancreatitis` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the
last tick. Two honest limitations, shared with
bacterial meningitis: the drift has no cap
of its own — a very long pancreatitis keeps
deteriorating the patient until it ends, and
only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a
long window should use a modest rate — and
there is no amylase or lipase result,
imaging finding, pain score, or consciousness
change of its own, so the pancreatitis is visible
only through the drift and the
`acute_pancreatitis` alarm. See
`scenarios/acute-pancreatitis.json` for a
runnable example: over a seeded 220-tick run bed
0's patient develops pancreatitis from 5 s to
60 s, the `acute_pancreatitis` alarm raises at
5 s and clears at 60 s, the respiratory rate
climbs 0.28 a tick to 15.4 at 59 s — reading
28.74, with tachypnea raised at 36 s and the
NEWS2 respiratory component at 3 — the heart
rate climbs 0.65 bpm a tick to 35.75 — reading
111.11 — the saturation falls 0.06 a tick to
-3.3 — reading 92.87 — the systolic falls 0.34 a
tick to -20.9 — reading 89.4, with hypotension
raised at 59 s — the diastolic falls 0.22 a tick
to -12.1 — reading 62.42 — and the temperature
climbs 0.02 a tick to 1.1 — reading 37.97, score
10 (high) — then all six recover 0.5 a tick once
fluids, analgesia and supportive care settle it, the
temperature drift gone at 62 s, the saturation
drift at 66 s, the diastolic drift at 84 s, the
respiratory-rate drift at 90 s, the systolic at
101 s, and the heart rate back to zero at 131 s,
while bed 1, not targeted, never drifts.

## Acute cholecystitis

A `acute_cholecystitis` chaos event puts a
patient developing acute cholecystitis for a
window, so the patient deteriorates off a stable
baseline:

```json
{"type": "acute_cholecystitis", "at": 5,
 "duration": 55,
 "acute_cholecystitis":
   {"drift": {"heart_rate": 0.58,
              "resp_rate": 0.24,
              "spo2": -0.05,
              "systolic": -0.34,
              "diastolic": -0.2,
              "temperature": 0.025},
    "recovery_rate": 0.5}}
```

Any patient can develop it: there is no device
to be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the cholecystitis lasts, the
patient's true vitals move by the configured
`drift` rates per second — an obstructed cystic duct inflames
the gallbladder and the systemic inflammation builds,
so the temperature climbs as the inflammation mounts,
the heart and respiratory rates climb to
compensate, the saturation falls as ventilation
worsens, and the systolic and diastolic
pressures fall as vasodilation and
capillary leak set in — so the tachypnea alarm,
the NEWS2 score, trend alerts, and escalations
all respond exactly as they would to a patient
genuinely developing cholecystitis, and a
`acute_cholecystitis` alarm raises the tick it
starts and clears the tick antibiotics, fluids and
supportive care settle the cholecystitis. It is a
real change, not a sensor error: the drift is
added to the patient's walked vitals, like the
acute-pancreatitis drift, and the
reported reading is still clamped inside the
plausible envelope. Once the cholecystitis settles
the drift shrinks back toward zero at
`recovery_rate` per second, the patient
stabilising on treatment. The drift is cleared
on a new admission, like the oxygen deficit —
and a cholecystitis still running starts drifting
the new patient again from zero. Every reading
carries its drift
(`"acute_cholecystitis_drift"`), every snapshot
carries a `"acute_cholecystitis"` object with
the per-bed state — whether the patient has
cholecystitis, when antibiotics, fluids and
supportive care end the window, and how far each vital has
drifted — and ward totals (how many beds have a
patient with cholecystitis, how many beds are
drifting, and the largest drift per vital),
served on its own by
`GET /acute-cholecystitis` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the
last tick. Two honest limitations, shared with
acute pancreatitis: the drift has no cap
of its own — a very long cholecystitis keeps
deteriorating the patient until it ends, and
only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a
long window should use a modest rate — and
there is no white-cell count,
ultrasound finding, pain score, or consciousness
change of its own, so the cholecystitis is visible
only through the drift and the
`acute_cholecystitis` alarm. See
`scenarios/acute-cholecystitis.json` for a
runnable example: over a seeded 220-tick run bed
0's patient develops cholecystitis from 5 s to
60 s, the `acute_cholecystitis` alarm raises at
5 s and clears at 60 s, the respiratory rate
climbs 0.24 a tick to 13.2 at 59 s — reading
26.54, with tachypnea raised at 39 s and the
NEWS2 respiratory component at 3 — the heart
rate climbs 0.58 bpm a tick to 31.9 — reading
107.26 — the saturation falls 0.05 a tick to
-2.75 — reading 93.42 — the systolic falls 0.34 a
tick to -18.7 — reading 91.6, with no
hypotension — the diastolic falls 0.2 a tick
to -11.0 — reading 63.52 — and the temperature
climbs 0.02 a tick to 1.1 — reading 38.24, score
8 (high) — then all six recover 0.5 a tick once
antibiotics, fluids and supportive care settle it, the
temperature drift gone at 62 s, the saturation
drift at 65 s, the diastolic drift at 81 s, the
respiratory-rate drift at 86 s, the systolic at
97 s, and the heart rate back to zero at 123 s,
while bed 1, not targeted, never drifts.

## Acute appendicitis

A `acute_appendicitis` chaos event puts a
patient developing acute appendicitis for a
window, so the patient deteriorates off a stable
baseline:

```json
{"type": "acute_appendicitis", "at": 5,
 "duration": 55,
 "acute_appendicitis":
   {"drift": {"heart_rate": 0.58,
              "resp_rate": 0.24,
              "spo2": -0.05,
              "systolic": -0.34,
              "diastolic": -0.2,
              "temperature": 0.025},
    "recovery_rate": 0.5}}
```

Any patient can develop it: there is no device
to be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the appendicitis lasts, the
patient's true vitals move by the configured
`drift` rates per second — a blocked appendiceal lumen inflames
the appendix and the systemic inflammation builds,
so the temperature climbs as the inflammation mounts,
the heart and respiratory rates climb to
compensate, the saturation falls as ventilation
worsens, and the systolic and diastolic
pressures fall as vasodilation and
capillary leak set in — so the tachypnea alarm,
the NEWS2 score, trend alerts, and escalations
all respond exactly as they would to a patient
genuinely developing appendicitis, and an
`acute_appendicitis` alarm raises the tick it
starts and clears the tick antibiotics, fluids and
surgical care settle the appendicitis. It is a
real change, not a sensor error: the drift is
added to the patient's walked vitals, like the
acute-pancreatitis drift, and the
reported reading is still clamped inside the
plausible envelope. Once the appendicitis settles
the drift shrinks back toward zero at
`recovery_rate` per second, the patient
stabilising on treatment. The drift is cleared
on a new admission, like the oxygen deficit —
and a appendicitis still running starts drifting
the new patient again from zero. Every reading
carries its drift
(`"acute_appendicitis_drift"`), every snapshot
carries a `"acute_appendicitis"` object with
the per-bed state — whether the patient has
appendicitis, when antibiotics, fluids and
surgical care end the window, and how far each vital has
drifted — and ward totals (how many beds have a
patient with appendicitis, how many beds are
drifting, and the largest drift per vital),
served on its own by
`GET /acute-appendicitis` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the
last tick. Two honest limitations, shared with
acute cholecystitis: the drift has no cap
of its own — a very long appendicitis keeps
deteriorating the patient until it ends, and
only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a
long window should use a modest rate — and
there is no white-cell count,
CT finding, pain score, or consciousness
change of its own, so the appendicitis is visible
only through the drift and the
`acute_appendicitis` alarm. See
`scenarios/acute-appendicitis.json` for a
runnable example: over a seeded 220-tick run bed
0's patient develops appendicitis from 5 s to
60 s, the `acute_appendicitis` alarm raises at
5 s and clears at 60 s, the respiratory rate
climbs 0.24 a tick to 13.2 at 59 s — reading
26.54, with tachypnea raised at 39 s and the
NEWS2 respiratory component at 3 — the heart
rate climbs 0.58 bpm a tick to 31.9 — reading
107.26 — the saturation falls 0.05 a tick to
-2.75 — reading 93.42 — the systolic falls 0.34 a
tick to -18.7 — reading 91.6, with no
hypotension — the diastolic falls 0.2 a tick
to -11.0 — reading 63.52 — and the temperature
climbs 0.025 a tick to 1.375 — reading 38.24, score
8 (high) — then all six recover 0.5 a tick once
antibiotics, fluids and surgical care settle it, the
temperature drift gone at 62 s, the saturation
drift at 65 s, the diastolic drift at 81 s, the
respiratory-rate drift at 86 s, the systolic at
97 s, and the heart rate back to zero at 123 s,
while bed 1, not targeted, never drifts.

## Acute diverticulitis

A `acute_diverticulitis` chaos event puts a
patient developing acute diverticulitis for a
window, so the patient deteriorates off a stable
baseline:

```json
{"type": "acute_diverticulitis", "at": 5,
 "duration": 55,
 "acute_diverticulitis":
   {"drift": {"heart_rate": 0.52,
              "resp_rate": 0.21,
              "spo2": -0.04,
              "systolic": -0.3,
              "diastolic": -0.18,
              "temperature": 0.022},
    "recovery_rate": 0.5}}
```

Any patient can develop it: there is no device
to be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the diverticulitis lasts, the
patient's true vitals move by the configured
`drift` rates per second — infected colonic
diverticula inflame the bowel wall and the
systemic inflammation builds, so the temperature
climbs as the inflammation mounts, the heart and
respiratory rates climb to compensate, the
saturation falls as ventilation worsens, and the
systolic and diastolic pressures fall as
vasodilation and capillary leak set in — so the
tachypnea alarm, the NEWS2 score, trend alerts,
and escalations all respond exactly as they
would to a patient genuinely developing
diverticulitis, and an `acute_diverticulitis`
alarm raises the tick it starts and clears the
tick antibiotics, fluids and bowel rest settle
the diverticulitis. It is a real change, not a
sensor error: the drift is added to the
patient's walked vitals, like the
acute-appendicitis drift, and the reported
reading is still clamped inside the plausible
envelope. Once the diverticulitis settles the
drift shrinks back toward zero at
`recovery_rate` per second, the patient
stabilising on treatment. The drift is cleared
on a new admission, like the oxygen deficit —
and a diverticulitis still running starts
drifting the new patient again from zero. Every
reading carries its drift
(`"acute_diverticulitis_drift"`), every snapshot
carries a `"acute_diverticulitis"` object with
the per-bed state — whether the patient has
diverticulitis, when antibiotics, fluids and
bowel rest end the window, and how far each
vital has drifted — and ward totals (how many
beds have a patient with diverticulitis, how
many beds are drifting, and the largest drift
per vital), served on its own by
`GET /acute-diverticulitis` and carried in every
WebSocket frame, and the run summary
(`--summary`) reports the same totals from the
last tick. Two honest limitations, shared with
acute appendicitis: the drift has no cap of its
own — a very long diverticulitis keeps
deteriorating the patient until it ends, and
only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a
long window should use a modest rate — and there
is no white-cell count, CT finding, pain score,
or consciousness change of its own, so the
diverticulitis is visible only through the drift
and the `acute_diverticulitis` alarm. See
`scenarios/acute-diverticulitis.json` for a
runnable example: over a seeded 220-tick run bed
0's patient develops diverticulitis from 5 s to
60 s, the `acute_diverticulitis` alarm raises at
5 s and clears at 60 s, the respiratory rate
climbs 0.21 a tick to 11.55 at 59 s — reading
24.89, with tachypnea raised at 45 s and the
NEWS2 respiratory component at 3 — the heart
rate climbs 0.52 bpm a tick to 28.6 — reading
103.96 — the saturation falls 0.04 a tick to
-2.2 — reading 93.97 — the systolic falls 0.3 a
tick to -16.5 — reading 93.8, with no
hypotension — the diastolic falls 0.18 a tick to
-9.9 — reading 64.62 — and the temperature
climbs 0.022 a tick to 1.21 — reading 38.08,
score 8 (high) — then all six recover 0.5 a
tick once antibiotics, fluids and bowel rest
settle it, the temperature drift gone at 62 s,
the saturation drift at 64 s, the diastolic
drift at 79 s, the respiratory-rate drift at
83 s, the systolic at 92 s, and the heart rate
back to zero at 117 s, while bed 1, not
targeted, never drifts.

## Pyelonephritis

A `pyelonephritis` chaos event puts a patient
developing pyelonephritis for a window, so the
patient deteriorates off a stable baseline:

```json
{"type": "pyelonephritis", "at": 5,
 "duration": 55,
 "pyelonephritis":
   {"drift": {"heart_rate": 0.55,
              "resp_rate": 0.22,
              "spo2": -0.04,
              "systolic": -0.32,
              "diastolic": -0.19,
              "temperature": 0.028},
    "recovery_rate": 0.5}}
```

Any patient can develop it: there is no device
to be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the pyelonephritis lasts, the
patient's true vitals move by the configured
`drift` rates per second — bacteria ascend the
urinary tract and infect the kidney and renal
pelvis, so the temperature climbs as the fever
mounts, the heart and respiratory rates climb
to compensate, the saturation falls as
ventilation worsens, and the systolic and
diastolic pressures fall as vasodilation and
capillary leak set in — so the tachypnea alarm,
the NEWS2 score, trend alerts, and escalations
all respond exactly as they would to a patient
genuinely developing pyelonephritis, and a
`pyelonephritis` alarm raises the tick it
starts and clears the tick antibiotics and
fluids settle the pyelonephritis. It is a real
change, not a sensor error: the drift is added
to the patient's walked vitals, like the
acute-diverticulitis drift, and the reported
reading is still clamped inside the plausible
envelope. Once the pyelonephritis settles the
drift shrinks back toward zero at
`recovery_rate` per second, the patient
stabilising on treatment. The drift is cleared
on a new admission, like the oxygen deficit —
and a pyelonephritis still running starts
drifting the new patient again from zero. Every
reading carries its drift
(`"pyelonephritis_drift"`), every snapshot
carries a `"pyelonephritis"` object with the
per-bed state — whether the patient has
pyelonephritis, when antibiotics and fluids end
the window, and how far each vital has drifted
— and ward totals (how many beds have a
patient with pyelonephritis, how many beds are
drifting, and the largest drift per vital),
served on its own by `GET /pyelonephritis` and
carried in every WebSocket frame, and the run
summary (`--summary`) reports the same totals
from the last tick. Two honest limitations,
shared with acute diverticulitis: the drift has
no cap of its own — a very long pyelonephritis
keeps deteriorating the patient until it ends,
and only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with
a long window should use a modest rate — and
there is no urine culture, flank-pain score,
white-cell count, or consciousness change of
its own, so the pyelonephritis is visible only
through the drift and the `pyelonephritis`
alarm. See `scenarios/pyelonephritis.json` for
a runnable example: over a seeded 220-tick run
bed 0's patient develops pyelonephritis from
5 s to 60 s, the `pyelonephritis` alarm raises
at 5 s and clears at 60 s, the respiratory rate
climbs 0.22 a tick to 12.1 at 59 s — reading
25.44, with tachypnea raised at 45 s and the
NEWS2 respiratory component at 3 — the heart
rate climbs 0.55 bpm a tick to 30.25 — reading
105.61 — the saturation falls 0.04 a tick to
-2.2 — reading 93.97 — the systolic falls 0.32
a tick to -17.6 — reading 92.7, with no
hypotension — the diastolic falls 0.19 a tick
to -10.45 — reading 64.07 — and the
temperature climbs 0.028 a tick to 1.54 —
reading 38.41, score 8 (high) — then all six
recover 0.5 a tick once antibiotics and fluids
settle it, the temperature drift gone at 63 s,
the saturation drift at 64 s, the diastolic
drift at 80 s, the respiratory-rate drift at
84 s, the systolic at 95 s, and the heart rate
back to zero at 120 s, while bed 1, not
targeted, never drifts.

## Pyelonephritis hooks

A patient developing pyelonephritis
is the moment a ward most needs the outside world
to hear about it — and the moment someone needs to
start antibiotics and fluids, because
the patient is deteriorating now and will keep
drifting until the pyelonephritis settles, as bacteria
ascend the urinary tract and infect the kidney and
renal pelvis. A ward that wants the outside
world to hear about that moment — a dashboard, a
pager, the team treating the pyelonephritis —
configures pyelonephritis hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"pyelonephritis_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `pyelonephritis_started`
fires once, in the tick a patient starts
developing pyelonephritis, with the
pyelonephritis window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — a
pyelonephritis window is per-bed, so
only the beds the event targets — and the
pyelonephritis config, its drift rates
and its recovery rate, so a hook knows how fast
the patient will drift and recover.
`pyelonephritis_ended` fires once, in
the tick antibiotics and fluids
settle the pyelonephritis, with the same window
and config. A patient with pyelonephritis for
fifty-five ticks fires once, not fifty-five
times, and a second pyelonephritis
window fires again — the start and end are per
event, not per run. An in-process callback gets
the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a
callable), so scenario code can page the team
directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks)
and any synchronous error (`"hook_errors"`), and
the pyelonephritis summary carries the
current state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"pyelonephritis_active"`,
`"pyelonephritis_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
pyelonephritis-hook totals
(`"pyelonephritis_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /pyelonephritis`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/pyelonephritis-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's patient develops pyelonephritis from 5 s and
antibiotics and fluids settle the
pyelonephritis at 60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked and 0
failed against a stub server.

## Acute pneumonia

An `acute_pneumonia` chaos event puts a patient
developing acute pneumonia for a window, so the
patient deteriorates off a stable baseline:

```json
{"type": "acute_pneumonia", "at": 5,
 "duration": 55,
 "acute_pneumonia":
   {"drift": {"heart_rate": 0.5,
              "resp_rate": 0.3,
              "spo2": -0.09,
              "systolic": -0.25,
              "diastolic": -0.15,
              "temperature": 0.024},
    "recovery_rate": 0.5}}
```

Any patient can develop it: there is no device
to be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the acute pneumonia lasts, the
patient's true vitals move by the configured
`drift` rates per second — infection
consolidates lung tissue and impairs gas
exchange, so the respiratory rate climbs and
the saturation falls fastest of the infections
as alveoli fill, the temperature and heart rate
climb as the fever mounts, and the systolic
and diastolic pressures fall as vasodilation
sets in — so the tachypnea alarm, the NEWS2
score, trend alerts, and escalations all
respond exactly as they would to a patient
genuinely developing acute pneumonia, and an
`acute_pneumonia` alarm raises the tick it
starts and clears the tick antibiotics and
oxygen settle the acute pneumonia. It is a
real change, not a sensor error: the drift is
added to the patient's walked vitals, like the
pyelonephritis drift, and the reported reading
is still clamped inside the plausible
envelope. Once the acute pneumonia settles the
drift shrinks back toward zero at
`recovery_rate` per second, the patient
stabilising on treatment. The drift is cleared
on a new admission, like the oxygen deficit —
and an acute pneumonia still running starts
drifting the new patient again from zero. Every
reading carries its drift
(`"acute_pneumonia_drift"`), every snapshot
carries an `"acute_pneumonia"` object with the
per-bed state — whether the patient has acute
pneumonia, when antibiotics and oxygen end the
window, and how far each vital has drifted —
and ward totals (how many beds have a patient
with acute pneumonia, how many beds are
drifting, and the largest drift per vital),
served on its own by `GET /acute-pneumonia`
and carried in every WebSocket frame, and the
run summary (`--summary`) reports the same
totals from the last tick. Two honest
limitations, shared with pyelonephritis: the
drift has no cap of its own — a very long
acute pneumonia keeps deteriorating the
patient until it ends, and only the
plausible-envelope clamp on the reported
reading bounds it, so a scenario with a long
window should use a modest rate — and there is
no sputum culture, chest-imaging finding,
white-cell count, or consciousness change of
its own, so the acute pneumonia is visible
only through the drift and the
`acute_pneumonia` alarm. See
`scenarios/acute-pneumonia.json` for a runnable
example: over a seeded 220-tick run bed 0's
patient develops acute pneumonia from 5 s to
60 s, the `acute_pneumonia` alarm raises at
5 s and clears at 60 s, the respiratory rate
climbs 0.3 a tick to 16.5 at 59 s — reading
29.84, with tachypnea raised at 35 s and the
NEWS2 respiratory component at 3 — the
saturation falls 0.09 a tick to -4.95 —
reading 91.22 — the heart rate climbs 0.5 bpm
a tick to 27.5 — reading 102.86 — the systolic
falls 0.25 a tick to -13.75 — reading 96.55,
with no hypotension — the diastolic falls 0.15
a tick to -8.25 — reading 66.27 — and the
temperature climbs 0.024 a tick to 1.32 —
reading 38.19, score 9 (high) — then all six
recover 0.5 a tick once antibiotics and oxygen
settle it, the temperature drift gone at 62 s,
the saturation drift at 69 s, the diastolic
drift at 76 s, the systolic at 87 s, the
respiratory-rate drift at 92 s, and the heart
rate back to zero at 114 s, while bed 1, not
targeted, never drifts.

## Acute-pneumonia hooks

A patient developing acute pneumonia
is the moment a ward most needs the outside world
to hear about it — and the moment someone needs to
start antibiotics and oxygen, because
the patient is deteriorating now and will keep
drifting until the acute pneumonia settles, as
infection consolidates lung tissue and impairs
gas exchange. A ward that wants the outside
world to hear about that moment — a dashboard, a
pager, the team treating the acute pneumonia —
configures acute-pneumonia hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"acute_pneumonia_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `acute_pneumonia_started`
fires once, in the tick a patient starts
developing acute pneumonia, with the
acute-pneumonia window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — an
acute-pneumonia window is per-bed, so
only the beds the event targets — and the
acute-pneumonia config, its drift rates
and its recovery rate, so a hook knows how fast
the patient will drift and recover.
`acute_pneumonia_ended` fires once, in
the tick antibiotics and oxygen
settle the acute pneumonia, with the same window
and config. A patient with acute pneumonia for
fifty-five ticks fires once, not fifty-five
times, and a second acute-pneumonia
window fires again — the start and end are per
event, not per run. An in-process callback gets
the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a
callable), so scenario code can page the team
directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks)
and any synchronous error (`"hook_errors"`), and
the acute-pneumonia summary carries the
current state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"acute_pneumonia_active"`,
`"acute_pneumonia_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
acute-pneumonia-hook totals
(`"acute_pneumonia_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /acute-pneumonia`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/acute-pneumonia-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's patient develops acute pneumonia from 5 s and
antibiotics and oxygen settle the
acute pneumonia at 60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked and 0
failed against a stub server.

## COPD exacerbation

A `copd_exacerbation` chaos event puts a patient
having a COPD exacerbation for a window, so the
patient deteriorates off a stable baseline:

```json
{"type": "copd_exacerbation", "at": 5,
 "duration": 55,
 "copd_exacerbation":
   {"drift": {"heart_rate": 0.45,
              "resp_rate": 0.34,
              "spo2": -0.11,
              "systolic": 0.28,
              "diastolic": 0.16,
              "temperature": 0.008},
    "recovery_rate": 0.45}}
```

Any patient can have it: there is no device to
be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the COPD exacerbation lasts,
the patient's true vitals move by the configured
`drift` rates per second — inflamed, narrowed
airways and air trapping worsen ventilation, so
the respiratory rate climbs and the saturation
falls fastest as gas exchange fails, the heart
rate and the systolic and diastolic pressures
climb with the work of breathing and sympathetic
drive, and the temperature climbs slightly with
an infective trigger — so the tachypnea alarm,
the NEWS2 score, trend alerts, and escalations
all respond exactly as they would to a patient
genuinely having a COPD exacerbation, and a
`copd_exacerbation` alarm raises the tick it
starts and clears the tick bronchodilators,
steroids, and controlled oxygen settle the COPD
exacerbation. It is a real change, not a sensor
error: the drift is added to the patient's
walked vitals, like the acute-pneumonia drift,
and the reported reading is still clamped inside
the plausible envelope. Once the COPD
exacerbation settles the drift shrinks back
toward zero at `recovery_rate` per second, the
patient stabilising on treatment. The drift is
cleared on a new admission, like the oxygen
deficit — and a COPD exacerbation still running
starts drifting the new patient again from zero.
Every reading carries its drift
(`"copd_exacerbation_drift"`), every snapshot
carries a `"copd_exacerbation"` object with the
per-bed state — whether the patient is having a
COPD exacerbation, when bronchodilators,
steroids, and controlled oxygen end the window,
and how far each vital has drifted — and ward
totals (how many beds have a patient having a
COPD exacerbation, how many beds are drifting,
and the largest drift per vital), served on its
own by `GET /copd-exacerbation` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the
last tick. Two honest limitations, shared with
acute pneumonia: the drift has no cap of its
own — a very long COPD exacerbation keeps
deteriorating the patient until it ends, and
only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a
long window should use a modest rate — and there
is no blood-gas result, sputum change, inhaler
use, or consciousness change of its own, so the
COPD exacerbation is visible only through the
drift and the `copd_exacerbation` alarm. See
`scenarios/copd-exacerbation.json` for a
runnable example: over a seeded 220-tick run bed
0's patient has a COPD exacerbation from 5 s to
60 s, the `copd_exacerbation` alarm raises at
5 s and clears at 60 s, the respiratory rate
climbs 0.34 a tick to 18.7 at 59 s — reading
32.04, with tachypnea raised at 25 s and the
NEWS2 respiratory component at 3 — the
saturation falls 0.11 a tick to -6.05 — reading
90.12, NEWS2 saturation component 3 — the heart
rate climbs 0.45 bpm a tick to 24.75 — reading
100.11 — the systolic climbs 0.28 a tick to
15.4 — reading 125.7, with no hypotension — the
diastolic climbs 0.16 a tick to 8.8 — reading
83.32 — and the temperature climbs 0.008 a tick
to 0.44 — reading 37.31, score 7 (high) — then
all six recover 0.45 a tick once
bronchodilators, steroids, and controlled oxygen
settle it, the temperature drift gone at 60 s,
the saturation drift at 73 s, the diastolic
drift at 79 s, the systolic at 94 s, the
respiratory-rate drift at 101 s, and the heart
rate back to zero at 114 s, while bed 1, not
targeted, never drifts.

## Acute heart failure

An `acute_heart_failure` chaos event puts a patient
in acute heart failure for a window, so the
patient deteriorates off a stable baseline:

```json
{"type": "acute_heart_failure", "at": 5,
 "duration": 55,
 "acute_heart_failure":
   {"drift": {"heart_rate": 0.5,
              "resp_rate": 0.36,
              "spo2": -0.13,
              "systolic": 0.24,
              "diastolic": 0.14,
              "temperature": 0.004},
    "recovery_rate": 0.5}}
```

Any patient can have it: there is no device to
be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the acute heart failure lasts,
the patient's true vitals move by the configured
`drift` rates per second — a failing left ventricle floods the lungs with pulmonary oedema, so
the respiratory rate climbs and the saturation
falls fastest as gas exchange fails, the heart
rate and the systolic and diastolic pressures
climb with the work of breathing and sympathetic
drive, and the temperature climbs slightly with sympathetic stress — so the tachypnea alarm,
the NEWS2 score, trend alerts, and escalations
all respond exactly as they would to a patient
genuinely in acute heart failure, and a
`acute_heart_failure` alarm raises the tick it
starts and clears the tick diuretics, vasodilators, and oxygen settle the acute heart failure. It is a real change, not a sensor
error: the drift is added to the patient's
walked vitals, like the COPD-exacerbation drift,
and the reported reading is still clamped inside
the plausible envelope. Once the acute heart failure settles the drift shrinks back
toward zero at `recovery_rate` per second, the
patient stabilising on treatment. The drift is
cleared on a new admission, like the oxygen
deficit — and acute heart failure still running
starts drifting the new patient again from zero.
Every reading carries its drift
(`"acute_heart_failure_drift"`), every snapshot
carries a `"acute_heart_failure"` object with the
per-bed state — whether the patient is in acute heart failure, when diuretics, vasodilators, and oxygen end the window,
and how far each vital has drifted — and ward
totals (how many beds have a patient in acute heart failure, how many beds are drifting,
and the largest drift per vital), served on its
own by `GET /acute-heart-failure` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the
last tick. Two honest limitations, shared with COPD exacerbation: the drift has no cap of its
own — a very long acute heart failure keeps
deteriorating the patient until it ends, and
only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a
long window should use a modest rate — and there
is no jugular-venous-pressure reading, lung
crackles, urine output, or consciousness change of its own, so the acute heart failure is visible only through the
drift and the `acute_heart_failure` alarm. See
`scenarios/acute-heart-failure.json` for a
runnable example: over a seeded 220-tick run bed
0's patient is in acute heart failure from 5 s to
60 s, the `acute_heart_failure` alarm raises at
5 s and clears at 60 s, the respiratory rate
climbs 0.36 a tick to 19.8 at 59 s — reading
33.14, with tachypnea raised at 21 s and the
NEWS2 respiratory component at 3 — the
saturation falls 0.13 a tick to -7.15 — reading
89.02, NEWS2 saturation component 3 — the heart
rate climbs 0.5 bpm a tick to 27.5 — reading
102.86 — the systolic climbs 0.24 a tick to
13.2 — reading 123.5, with no hypotension — the
diastolic climbs 0.14 a tick to 7.7 — reading
82.22 — and the temperature climbs 0.004 a tick
to 0.22 — reading 37.09, score 7 (high) — then
all six recover 0.5 a tick once
diuretics, vasodilators, and oxygen
settle it, the temperature drift gone at 60 s,
the saturation drift at 74 s, the diastolic
drift at 75 s, the systolic at 86 s, the
respiratory-rate drift at 99 s, and the heart
rate back to zero at 114 s, while bed 1, not
targeted, never drifts.

## Alcohol withdrawal

An `alcohol_withdrawal` chaos event puts a patient
in alcohol withdrawal for a window, so the
patient deteriorates off a stable baseline:

```json
{"type": "alcohol_withdrawal", "at": 5,
 "duration": 55,
 "alcohol_withdrawal":
   {"drift": {"heart_rate": 0.55,
              "resp_rate": 0.22,
              "spo2": -0.05,
              "systolic": 0.34,
              "diastolic": 0.20,
              "temperature": 0.012},
    "recovery_rate": 0.55}}
```

Any patient can have it: there is no device to
be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the alcohol withdrawal lasts,
the patient's true vitals move by the configured
`drift` rates per second — abrupt abstinence
unleashes a sympathetic surge as inhibitory
GABA tone falls and excitatory glutamate
rebounds, so the heart rate climbs fastest,
the systolic and diastolic pressures climb
with vasoconstriction, the respiratory rate
and temperature climb with autonomic
hyperactivity, and the saturation slips
slightly — so the tachypnea alarm,
the NEWS2 score, trend alerts, and escalations
all respond exactly as they would to a patient
genuinely in alcohol withdrawal, and a
`alcohol_withdrawal` alarm raises the tick it
starts and clears the tick benzodiazepines and supportive care settle the alcohol withdrawal. It is a real change, not a sensor
error: the drift is added to the patient's
walked vitals, like the acute-heart-failure drift,
and the reported reading is still clamped inside
the plausible envelope. Once the alcohol withdrawal settles the drift shrinks back
toward zero at `recovery_rate` per second, the
patient stabilising on treatment. The drift is
cleared on a new admission, like the oxygen
deficit — and alcohol withdrawal still running
starts drifting the new patient again from zero.
Every reading carries its drift
(`"alcohol_withdrawal_drift"`), every snapshot
carries a `"alcohol_withdrawal"` object with the
per-bed state — whether the patient is in alcohol withdrawal, when benzodiazepines and supportive care end the window,
and how far each vital has drifted — and ward
totals (how many beds have a patient in alcohol withdrawal, how many beds are drifting,
and the largest drift per vital), served on its
own by `GET /alcohol-withdrawal` and carried in
every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the
last tick. Two honest limitations, shared with acute heart failure: the drift has no cap of its
own — a very long alcohol withdrawal keeps
deteriorating the patient until it ends, and
only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a
long window should use a modest rate — and there
is no tremor, sweating, agitation score, or
consciousness change of its own, so the
alcohol withdrawal is visible only through the
drift and the `alcohol_withdrawal` alarm. See
`scenarios/alcohol-withdrawal.json` for a
runnable example: over a seeded 220-tick run bed
0's patient is in alcohol withdrawal from 5 s
to 60 s, the `alcohol_withdrawal` alarm raises
at 5 s and clears at 60 s, the heart rate
climbs 0.55 bpm a tick to 30.25 at 59 s —
reading 105.61 — the systolic climbs 0.34 a
tick to 18.7 — reading 129.0 — the respiratory
rate climbs 0.22 a tick to 12.1 — reading
25.44, with tachypnea raised at 45 s and the
NEWS2 respiratory component at 3 — the
diastolic climbs 0.20 a tick to 11.0 — reading
85.52 — the temperature climbs 0.012 a tick to
0.66 — reading 37.53 — and the saturation
slips 0.05 a tick to -2.75 — reading 93.42,
NEWS2 saturation component 1, score 5
(medium) — then all six recover 0.55 a tick
once benzodiazepines and supportive care
settle it, the temperature drift gone at 61 s,
the saturation drift at 64 s, the diastolic
drift at 79 s, the respiratory-rate drift at
81 s, the systolic at 93 s, and the heart rate
back to zero at 114 s, while bed 1, not
targeted, never drifts.

## Bowel obstruction

A `bowel_obstruction` chaos event puts a patient
with a bowel obstruction for a window, so the
patient deteriorates off a stable baseline:

```json
{"type": "bowel_obstruction", "at": 5,
 "duration": 55,
 "bowel_obstruction":
   {"drift": {"heart_rate": 0.48,
              "resp_rate": 0.28,
              "spo2": -0.06,
              "systolic": -0.40,
              "diastolic": -0.22,
              "temperature": 0.014},
    "recovery_rate": 0.48}}
```

Any patient can have it: there is no device to
be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the bowel obstruction lasts,
the patient's true vitals move by the configured
`drift` rates per second — a blocked bowel traps
fluid and gas, vomiting and third-space losses
drain the circulation, so the heart rate climbs
to compensate, the systolic and diastolic
pressures fall with the lost volume, the
respiratory rate climbs as distension splints
the diaphragm, the temperature climbs, and the
saturation slips — so the tachypnea and
hypotension alarms, the NEWS2 score, trend
alerts, and escalations all respond exactly as
they would to a patient genuinely with a bowel
obstruction, and a `bowel_obstruction` alarm
raises the tick it starts and clears the tick
nasogastric decompression, IV fluids, and
surgery settle the bowel obstruction. It is a
real change, not a sensor error: the drift is
added to the patient's walked vitals, like the
alcohol-withdrawal drift, and the reported
reading is still clamped inside the plausible
envelope. Once the bowel obstruction settles the
drift shrinks back toward zero at
`recovery_rate` per second, the patient
stabilising on treatment. The drift is cleared
on a new admission, like the oxygen deficit —
and a bowel obstruction still running starts
drifting the new patient again from zero. Every
reading carries its drift
(`"bowel_obstruction_drift"`), every snapshot
carries a `"bowel_obstruction"` object with the
per-bed state — whether the patient has a bowel
obstruction, when nasogastric decompression, IV
fluids, and surgery end the window, and how far
each vital has drifted — and ward totals (how
many beds have a patient with a bowel
obstruction, how many beds are drifting, and the
largest drift per vital), served on its own by
`GET /bowel-obstruction` and carried in every
WebSocket frame, and the run summary
(`--summary`) reports the same totals from the
last tick. Two honest limitations, shared with
alcohol withdrawal: the drift has no cap of its
own — a very long bowel obstruction keeps
deteriorating the patient until it ends, and
only the plausible-envelope clamp on the
reported reading bounds it, so a scenario with a
long window should use a modest rate — and there
is no vomiting, distension measure, pain score,
or consciousness change of its own, so the bowel
obstruction is visible only through the drift
and the `bowel_obstruction` alarm. See
`scenarios/bowel-obstruction.json` for a
runnable example: over a seeded 220-tick run bed
0's patient has a bowel obstruction from 5 s to
60 s, the `bowel_obstruction` alarm raises at
5 s and clears at 60 s, the heart rate climbs
0.48 bpm a tick to 26.4 at 59 s — reading
101.76 — the respiratory rate climbs 0.28 a
tick to 15.4 — reading 28.74, with tachypnea
raised at 36 s and the NEWS2 respiratory
component at 3 — the systolic falls 0.40 a tick
to -22.0 — reading 88.3, hypotension raised at
58 s and the NEWS2 systolic component at 3 —
the diastolic falls 0.22 a tick to -12.1 —
reading 62.42 — the temperature climbs 0.014 a
tick to 0.77 — reading 37.64 — and the
saturation slips 0.06 a tick to -3.3 — reading
92.87, NEWS2 saturation component 2, score 9
(high) — then all six recover 0.48 a tick once
nasogastric decompression, IV fluids, and
surgery settle it, the temperature drift gone at
61 s, the saturation drift at 66 s, the
diastolic drift at 85 s, the respiratory-rate
drift at 92 s, the systolic at 105 s, and the
heart rate back to zero at 114 s, while bed 1,
not targeted, never drifts.

## Acute kidney injury

An `acute_kidney_injury` chaos event puts a
patient with acute kidney injury for a window,
so the patient deteriorates off a stable
baseline:

```json
{"type": "acute_kidney_injury", "at": 5,
 "duration": 55,
 "acute_kidney_injury":
   {"drift": {"heart_rate": 0.48,
              "resp_rate": 0.28,
              "spo2": -0.06,
              "systolic": 0.40,
              "diastolic": 0.22,
              "temperature": 0.014},
    "recovery_rate": 0.48}}
```

Any patient can develop it: there is no device
to be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the acute kidney injury lasts,
the patient's true vitals move by the configured
`drift` rates per second — failing kidneys stop
clearing fluid, acid, and potassium, so the
respiratory rate climbs as acidosis and fluid
overload drive breathing, the systolic and
diastolic pressures climb with the retained
fluid, the heart rate climbs, the temperature
climbs slightly, and the saturation slips as
fluid backs up into the lungs — so the tachypnea
alarm, the NEWS2 score, trend alerts, and
escalations all respond exactly as they would to
a patient genuinely with acute kidney injury,
and an `acute_kidney_injury` alarm raises the
tick it starts and clears the tick fluids,
stopping nephrotoxic drugs, and treating the
cause settle the injury. It is a real change,
not a sensor error: the drift is added to the
patient's walked vitals, like the
bowel-obstruction drift, and the reported
reading is still clamped inside the plausible
envelope. Once the injury settles the drift
shrinks back toward zero at `recovery_rate` per
second, the patient stabilising on treatment.
The drift is cleared on a new admission, like
the oxygen deficit — and an acute kidney injury
still running starts drifting the new patient
again from zero. Every reading carries its drift
(`"acute_kidney_injury_drift"`), every snapshot
carries an `"acute_kidney_injury"` object with
the per-bed state — whether the patient has
acute kidney injury, when fluids, stopping
nephrotoxic drugs, and treating the cause end
the window, and how far each vital has drifted —
and ward totals (how many beds have a patient
with acute kidney injury, how many beds are
drifting, and the largest drift per vital),
served on its own by `GET /acute-kidney-injury`
and carried in every WebSocket frame, and the
run summary (`--summary`) reports the same
totals from the last tick. Two honest
limitations, shared with bowel obstruction: the
drift has no cap of its own — a very long acute
kidney injury keeps deteriorating the patient
until it ends, and only the plausible-envelope
clamp on the reported reading bounds it, so a
scenario with a long window should use a modest
rate — and there is no creatinine, urine-output,
potassium, or acid-base measure of its own, so
the injury is visible only through the drift and
the `acute_kidney_injury` alarm. See
`scenarios/acute-kidney-injury.json` for a
runnable example: over a seeded 220-tick run bed
0's patient has acute kidney injury from 5 s to
60 s, the `acute_kidney_injury` alarm raises at
5 s and clears at 60 s, the heart rate climbs
0.48 bpm a tick to 26.4 at 59 s — reading
101.76 — the respiratory rate climbs 0.28 a tick
to 15.4 — reading 28.74, with tachypnea raised
at 36 s and the NEWS2 respiratory component at
3 — the systolic climbs 0.40 a tick to 22.0 —
reading 132.3, NEWS2 systolic component 0 — the
diastolic climbs 0.22 a tick to 12.1 — reading
86.62 — the temperature climbs 0.014 a tick to
0.77 — reading 37.64 — and the saturation slips
0.06 a tick to -3.3 — reading 92.87, NEWS2
saturation component 2, score 6 (medium) — then
all six recover 0.48 a tick once fluids,
stopping nephrotoxic drugs, and treating the
cause settle it, the temperature drift gone at
61 s, the saturation drift at 66 s, the
diastolic drift at 85 s, the respiratory-rate
drift at 92 s, the systolic at 105 s, and the
heart rate back to zero at 114 s, while bed 1,
not targeted, never drifts.

## Acute liver failure

A `acute_liver_failure` chaos event puts a
patient with acute_liver_failure for a window,
so the patient deteriorates off a stable
baseline:

```json
{"type": "acute_liver_failure", "at": 5,
 "duration": 55,
 "acute_liver_failure":
   {"drift": {"heart_rate": 0.48,
              "resp_rate": 0.28,
              "spo2": -0.06,
              "systolic": -0.40,
              "diastolic": -0.22,
              "temperature": 0.014},
    "recovery_rate": 0.48}}
```

Any patient can develop it: there is no device
to be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the acute_liver_failure lasts,
the patient's true vitals move by the configured
`drift` rates per second — the failing liver stops clearing
toxins, ammonia, and lactate, so the
respiratory rate climbs as acidosis drives
breathing, the systolic and diastolic
pressures fall as vasodilation from liver
failure drops vascular tone, the heart rate climbs, the
temperature climbs, and the saturation slips — so the tachypnea
alarm, the NEWS2 score, trend alerts, and
escalations all respond exactly as they would to
a patient genuinely with acute_liver_failure,
and a `acute_liver_failure` alarm raises the
tick it starts and clears the tick liver support,
correcting electrolytes, and treating the
cause settle the acute_liver_failure. It is a real change,
not a sensor error: the drift is added to the
patient's walked vitals, like the
acute-kidney-injury drift, and the reported
reading is still clamped inside the plausible
envelope. Once the acute_liver_failure settles the drift
shrinks back toward zero at `recovery_rate` per
second, the patient stabilising on treatment.
The drift is cleared on a new admission, like
the oxygen deficit — and a acute_liver_failure
window still running starts drifting the new patient
again from zero. Every reading carries its drift
(`"acute_liver_failure_drift"`), every snapshot
carries an `"acute_liver_failure"` object with
the per-bed state — whether the patient has
acute_liver_failure, when liver support,
correcting electrolytes, and treating the cause end
the window, and how far each vital has drifted —
and ward totals (how many beds have a patient
with acute_liver_failure, how many beds are
drifting, and the largest drift per vital),
served on its own by `GET /acute-liver-failure`
and carried in every WebSocket frame, and the
run summary (`--summary`) reports the same
totals from the last tick. Two honest
limitations, shared with acute kidney injury:
the drift has no cap of its own — a very long
acute_liver_failure window keeps deteriorating the patient
until it ends, and only the plausible-envelope
clamp on the reported reading bounds it, so a
scenario with a long window should use a modest
rate — and there is no bilirubin, INR, ammonia,
or encephalopathy-grade measure of its own, so
the acute_liver_failure is visible only through the drift and
the `acute_liver_failure` alarm. See
`scenarios/acute-liver-failure.json` for a
runnable example: over a seeded 220-tick run bed
0's patient has acute_liver_failure from 5 s to
60 s, the `acute_liver_failure` alarm raises at
5 s and clears at 60 s, the heart rate climbs
0.48 bpm a tick to 26.4 at 59 s — reading
101.76 — the respiratory rate climbs 0.28 a tick
to 15.4 — reading 28.74, with tachypnea raised
at 36 s and the NEWS2 respiratory component at
3 — the systolic falls 0.40 a tick to -22.0 —
reading 88.3, NEWS2 systolic component 3 — the
diastolic falls 0.22 a tick to -12.1 — reading
62.42 — the temperature climbs 0.014 a tick to
0.77 — reading 37.64 — and the saturation slips
0.06 a tick to -3.3 — reading 92.87, NEWS2
saturation component 2, score 9 (high) — then
all six recover 0.48 a tick once liver support,
correcting electrolytes, and treating the
cause settle it, the temperature drift gone at
61 s, the saturation drift at 66 s, the
diastolic drift at 85 s, the respiratory-rate
drift at 92 s, the systolic at 105 s, and the
heart rate back to zero at 114 s, while bed 1,
not targeted, never drifts.

## Necrotizing fasciitis

A `necrotizing_fasciitis` chaos event puts a
patient with necrotizing_fasciitis for a window,
so the patient deteriorates off a stable
baseline:

```json
{"type": "necrotizing_fasciitis", "at": 5,
 "duration": 55,
 "necrotizing_fasciitis":
   {"drift": {"heart_rate": 0.62,
              "resp_rate": 0.31,
              "spo2": -0.07,
              "systolic": -0.47,
              "diastolic": -0.27,
              "temperature": 0.021},
    "recovery_rate": 0.62}}
```

Any patient can develop it: there is no device
to be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the necrotizing_fasciitis lasts,
the patient's true vitals move by the configured
`drift` rates per second — the infection destroys fascia and soft
tissue and releases toxins, so the
respiratory rate climbs as acidosis drives
breathing, the systolic and diastolic
pressures fall as vasodilation from sepsis
drops vascular tone, the heart rate climbs, the
temperature climbs, and the saturation slips — so the tachypnea
alarm, the NEWS2 score, trend alerts, and
escalations all respond exactly as they would to
a patient genuinely with necrotizing_fasciitis,
and a `necrotizing_fasciitis` alarm raises the
tick it starts and clears the tick urgent surgical debridement,
broad-spectrum antibiotics, and fluids settle the necrotizing_fasciitis. It is a real change,
not a sensor error: the drift is added to the
patient's walked vitals, like the
acute-liver-failure drift, and the reported
reading is still clamped inside the plausible
envelope. Once the necrotizing_fasciitis settles the drift
shrinks back toward zero at `recovery_rate` per
second, the patient stabilising on treatment.
The drift is cleared on a new admission, like
the oxygen deficit — and a necrotizing_fasciitis
window still running starts drifting the new patient
again from zero. Every reading carries its drift
(`"necrotizing_fasciitis_drift"`), every snapshot
carries an `"necrotizing_fasciitis"` object with
the per-bed state — whether the patient has
necrotizing_fasciitis, when urgent surgical debridement,
broad-spectrum antibiotics, and fluids end
the window, and how far each vital has drifted —
and ward totals (how many beds have a patient
with necrotizing_fasciitis, how many beds are
drifting, and the largest drift per vital),
served on its own by `GET /necrotizing-fasciitis`
and carried in every WebSocket frame, and the
run summary (`--summary`) reports the same
totals from the last tick. Two honest
limitations, shared with acute liver failure:
the drift has no cap of its own — a very long
necrotizing_fasciitis window keeps deteriorating the patient
until it ends, and only the plausible-envelope
clamp on the reported reading bounds it, so a
scenario with a long window should use a modest
rate — and there is no creatine kinase, lactate, LRINEC
score, or wound measure of its own, so
the necrotizing_fasciitis is visible only through the drift and
the `necrotizing_fasciitis` alarm. See
`scenarios/necrotizing-fasciitis.json` for a
runnable example: over a seeded 220-tick run bed
0's patient has necrotizing_fasciitis from 5 s to
60 s, the `necrotizing_fasciitis` alarm raises at
5 s and clears at 60 s, the heart rate climbs
0.62 bpm a tick to 34.1 at 59 s — reading
109.46 — the respiratory rate climbs 0.31 a tick
to 17.05 — reading 30.39, with tachypnea raised
at 33 s and the NEWS2 respiratory component at
3 — the systolic falls 0.47 a tick to -25.85 —
reading 84.45, NEWS2 systolic component 3 — the
diastolic falls 0.27 a tick to -14.85 — reading
59.67 — the temperature climbs 0.021 a tick to
1.155 — reading 38.02 — and the saturation slips
0.07 a tick to -3.85 — reading 92.32, NEWS2
saturation component 2, temperature
component 1, score 10 (high) — then
all six recover 0.62 a tick once urgent surgical debridement,
broad-spectrum antibiotics, and fluids settle it, the temperature drift gone at
61 s, the saturation drift at 66 s, the
diastolic drift at 83 s, the respiratory-rate
drift at 87 s, the systolic at 101 s, and the
heart rate back to zero at 114 s, while bed 1,
not targeted, never drifts.

## Toxic shock syndrome

A `toxic_shock_syndrome` chaos event puts a
patient with toxic_shock_syndrome for a window,
so the patient deteriorates off a stable
baseline:

```json
{"type": "toxic_shock_syndrome", "at": 5,
 "duration": 55,
 "toxic_shock_syndrome":
   {"drift": {"heart_rate": 0.62,
              "resp_rate": 0.31,
              "spo2": -0.07,
              "systolic": -0.47,
              "diastolic": -0.27,
              "temperature": 0.021},
    "recovery_rate": 0.62}}
```

Any patient can develop it: there is no device
to be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the toxic_shock_syndrome lasts,
the patient's true vitals move by the configured
`drift` rates per second — the toxins flood the patient's whole
circulation and dilate vessels, so the
respiratory rate climbs as acidosis drives
breathing, the systolic and diastolic
pressures fall as vasodilation from sepsis
drops vascular tone, the heart rate climbs, the
temperature climbs, and the saturation slips — so the tachypnea
alarm, the NEWS2 score, trend alerts, and
escalations all respond exactly as they would to
a patient genuinely with toxic_shock_syndrome,
and a `toxic_shock_syndrome` alarm raises the
tick it starts and clears the tick source control and clindamycin,
antibiotics, fluids, and vasopressors settle the toxic_shock_syndrome. It is a real change,
not a sensor error: the drift is added to the
patient's walked vitals, like the
acute-liver-failure drift, and the reported
reading is still clamped inside the plausible
envelope. Once the toxic_shock_syndrome settles the drift
shrinks back toward zero at `recovery_rate` per
second, the patient stabilising on treatment.
The drift is cleared on a new admission, like
the oxygen deficit — and a toxic_shock_syndrome
window still running starts drifting the new patient
again from zero. Every reading carries its drift
(`"toxic_shock_syndrome_drift"`), every snapshot
carries an `"toxic_shock_syndrome"` object with
the per-bed state — whether the patient has
toxic_shock_syndrome, when source control and clindamycin,
antibiotics, fluids, and vasopressors end
the window, and how far each vital has drifted —
and ward totals (how many beds have a patient
with toxic_shock_syndrome, how many beds are
drifting, and the largest drift per vital),
served on its own by `GET /toxic-shock-syndrome`
and carried in every WebSocket frame, and the
run summary (`--summary`) reports the same
totals from the last tick. Two honest
limitations, shared with necrotizing fasciitis:
the drift has no cap of its own — a very long
toxic_shock_syndrome window keeps deteriorating the patient
until it ends, and only the plausible-envelope
clamp on the reported reading bounds it, so a
scenario with a long window should use a modest
rate — and there is no creatine kinase, lactate, LRINEC
score, or rash measure of its own, so
the toxic_shock_syndrome is visible only through the drift and
the `toxic_shock_syndrome` alarm. See
`scenarios/toxic-shock-syndrome.json` for a
runnable example: over a seeded 220-tick run bed
0's patient has toxic_shock_syndrome from 5 s to
60 s, the `toxic_shock_syndrome` alarm raises at
5 s and clears at 60 s, the heart rate climbs
0.62 bpm a tick to 34.1 at 59 s — reading
109.46 — the respiratory rate climbs 0.31 a tick
to 17.05 — reading 30.39, with tachypnea raised
at 33 s and the NEWS2 respiratory component at
3 — the systolic falls 0.47 a tick to -25.85 —
reading 84.45, NEWS2 systolic component 3 — the
diastolic falls 0.27 a tick to -14.85 — reading
59.67 — the temperature climbs 0.021 a tick to
1.155 — reading 38.02 — and the saturation slips
0.07 a tick to -3.85 — reading 92.32, NEWS2
saturation component 2, temperature
component 1, score 10 (high) — then
all six recover 0.62 a tick once source control and clindamycin,
antibiotics, fluids, and vasopressors settle it, the temperature drift gone at
61 s, the saturation drift at 66 s, the
diastolic drift at 83 s, the respiratory-rate
drift at 87 s, the systolic at 101 s, and the
heart rate back to zero at 114 s, while bed 1,
not targeted, never drifts.

## Myxedema coma

A `myxedema_coma` chaos event puts a patient
with myxedema_coma for a window, so the
patient deteriorates off a stable baseline:

```json
{"type": "myxedema_coma", "at": 5,
 "duration": 55,
 "myxedema_coma":
   {"drift": {"heart_rate": -0.5,
              "resp_rate": -0.14,
              "spo2": -0.07,
              "systolic": -0.4,
              "diastolic": -0.24,
              "temperature": -0.025},
    "recovery_rate": 0.5}}
```

Any patient can develop it: there is no
device to be on, so no patient flag gates
the event — which patient is affected is
the event's target beds, and a bed the
event does not target is untouched. While
the myxedema_coma lasts, the patient's true
vitals move by the configured `drift` rates
per second — severe hypothyroidism slows
metabolism and blunts ventilatory drive, so
the respiratory rate falls as
hypoventilation sets in, the systolic and
diastolic pressures fall, the heart rate
falls toward bradycardia, the temperature
falls toward hypothermia, and the saturation
slips — so the bradycardia, hypotension,
and hypothermia alarms, the NEWS2 score,
trend alerts, and escalations all respond
exactly as they would to a patient
genuinely with myxedema_coma, and a
`myxedema_coma` alarm raises the tick it
starts and clears the tick levothyroxine,
hydrocortisone, passive rewarming, and
ventilatory support settle the
myxedema_coma. It is a real change, not a
sensor error: the drift is added to the
patient's walked vitals, like the
toxic-shock-syndrome drift, and the reported
reading is still clamped inside the
plausible envelope. Once the myxedema_coma
settles the drift shrinks back toward zero
at `recovery_rate` per second, the patient
stabilising on treatment. The drift is
cleared on a new admission, like the oxygen
deficit — and a myxedema_coma window still
running starts drifting the new patient
again from zero. Every reading carries its
drift (`"myxedema_coma_drift"`), every
snapshot carries an `"myxedema_coma"` object
with the per-bed state — whether the
patient has myxedema_coma, when
levothyroxine, hydrocortisone, passive
rewarming, and ventilatory support end the
window, and how far each vital has drifted
— and ward totals (how many beds have a
patient with myxedema_coma, how many beds
are drifting, and the largest drift per
vital), served on its own by
`GET /myxedema-coma` and carried in every
WebSocket frame, and the run summary
(`--summary`) reports the same totals from
the last tick. Two honest limitations,
shared with toxic shock syndrome: the drift
has no cap of its own — a very long
myxedema_coma window keeps deteriorating
the patient until it ends, and only the
plausible-envelope clamp on the reported
reading bounds it, so a scenario with a long
window should use a modest rate — and there
is no thyroid-stimulating hormone, free T4,
cortisol, or consciousness measure of its
own, so the myxedema_coma is visible only
through the drift and the `myxedema_coma`
alarm. See `scenarios/myxedema-coma.json`
for a runnable example: over a seeded
220-tick run bed 0's patient has
myxedema_coma from 5 s to 60 s, the
`myxedema_coma` alarm raises at 5 s and
clears at 60 s, the heart rate falls 0.5 bpm
a tick to -27.5 at 59 s — reading 47.86,
with bradycardia raised at 58 s and the
NEWS2 heart-rate component at 1 — the
respiratory rate falls 0.14 a tick to -7.7 —
reading 6.0, clamped at the plausible
floor, NEWS2 respiratory component 3 — the
systolic falls 0.4 a tick to -22.0 — reading
88.3, hypotension from 58 s, NEWS2 systolic
component 3 — the diastolic falls 0.24 a
tick to -13.2 — reading 61.32 — the
temperature falls 0.025 a tick to -1.375 —
reading 35.49, hypothermia from 58 s — and
the saturation slips 0.07 a tick to -3.85 —
reading 92.32, NEWS2 saturation component
2, temperature component 1, score 10 (high)
— then all six recover 0.5 a tick once
levothyroxine, hydrocortisone, passive
rewarming, and ventilatory support settle
it, the temperature drift gone at 62 s, the
saturation drift at 67 s, the
respiratory-rate drift at 75 s, the
diastolic drift at 86 s, the systolic at
103 s, and the heart rate back to zero at
114 s, while bed 1, not targeted, never
drifts.

## Acute respiratory distress syndrome

A `acute_respiratory_distress_syndrome` chaos event puts a
patient with acute_respiratory_distress_syndrome
for a window, so the patient deteriorates
off a stable baseline:

```json
{"type": "acute_respiratory_distress_syndrome", "at": 5,
 "duration": 55,
 "acute_respiratory_distress_syndrome":
   {"drift": {"heart_rate": 0.55,
              "resp_rate": 0.22,
              "spo2": -0.14,
              "systolic": -0.35,
              "diastolic": -0.2,
              "temperature": 0.02},
    "recovery_rate": 0.55}}
```

Any patient can develop it: there is no
device to be on, so no patient flag gates
the event — which patient is affected is
the event's target beds, and a bed the
event does not target is untouched. While
the acute_respiratory_distress_syndrome lasts, the
patient's true vitals move by the
configured `drift` rates per second —
inflamed, fluid-filled alveoli impair gas
exchange, so the respiratory rate climbs as
the patient works harder to breathe, the
saturation falls despite that effort, the
heart rate and temperature climb, and the
systolic and diastolic pressures fall — so
the tachypnea and low-saturation alarms,
the NEWS2 score, trend alerts, and
escalations all respond exactly as they
would to a patient genuinely with
acute_respiratory_distress_syndrome, and a
`acute_respiratory_distress_syndrome` alarm raises
the tick it starts and clears the tick
lung-protective ventilation, PEEP, prone
positioning, and treating the underlying
cause settle the acute_respiratory_distress_syndrome.
It is a real change, not a sensor error:
the drift is added to the patient's walked
vitals, like the myxedema-coma drift, and
the reported reading is still clamped
inside the plausible envelope. Once the
acute_respiratory_distress_syndrome settles the
drift shrinks back toward zero at
`recovery_rate` per second, the patient
stabilising on treatment. The drift is
cleared on a new admission, like the oxygen
deficit — and a acute_respiratory_distress_syndrome
window still running starts drifting the
new patient again from zero. Every reading
carries its drift
(`"acute_respiratory_distress_syndrome_drift"`), every
snapshot carries an `"acute_respiratory_distress_syndrome"`
object with the per-bed state — whether
the patient has acute_respiratory_distress_syndrome,
when lung-protective ventilation, PEEP,
prone positioning, and treating the
underlying cause end the window, and how
far each vital has drifted — and ward
totals (how many beds have a patient with
acute_respiratory_distress_syndrome, how many beds
are drifting, and the largest drift per
vital), served on its own by
`GET /acute-respiratory-distress-syndrome`
and carried in every WebSocket frame, and
the run summary (`--summary`) reports the
same totals from the last tick. Two honest
limitations, shared with myxedema coma:
the drift has no cap of its own — a very
long acute_respiratory_distress_syndrome window
keeps deteriorating the patient until it
ends, and only the plausible-envelope clamp
on the reported reading bounds it, so a
scenario with a long window should use a
modest rate — and there is no PaO2/FiO2
ratio, chest-imaging, or lung-compliance
measure of its own, so the
acute_respiratory_distress_syndrome is visible only
through the drift and the
`acute_respiratory_distress_syndrome` alarm. See
`scenarios/acute-respiratory-distress-syndrome.json`
for a runnable example: over a seeded
220-tick run bed 0's patient has
acute_respiratory_distress_syndrome from 5 s to
60 s, the `acute_respiratory_distress_syndrome`
alarm raises at 5 s and clears at 60 s,
the heart rate climbs 0.55 bpm a tick to
30.25 at 59 s — reading 105.61, NEWS2
heart-rate component 1 — the respiratory
rate climbs 0.22 a tick to 12.1 — reading
25.44, tachypnea from 45 s, NEWS2
respiratory component 3 — the systolic
falls 0.35 a tick to -19.25 — reading
91.05, NEWS2 systolic component 2 — the
diastolic falls 0.2 a tick to -11.0 —
reading 63.52 — the temperature climbs
0.02 a tick to 1.1 — reading 37.97 — and
the saturation falls 0.14 a tick to -7.7 —
reading 88.47, low_spo2 from 51 s, NEWS2
saturation component 3, score 9 (high) —
then all six recover 0.55 a tick once
lung-protective ventilation, PEEP, prone
positioning, and treating the underlying
cause settle it, the temperature drift
gone at 61 s, the saturation drift at
73 s, the diastolic drift at 79 s, the
respiratory-rate drift at 81 s, the
systolic at 94 s, and the heart rate back
to zero at 114 s, while bed 1, not
targeted, never drifts.

## Hypertensive emergency

A `hypertensive_emergency` chaos event puts a
patient with hypertensive_emergency
for a window, so the patient deteriorates
off a stable baseline:

```json
{"type": "hypertensive_emergency", "at": 5,
 "duration": 55,
 "hypertensive_emergency":
   {"drift": {"heart_rate": 0.55,
              "resp_rate": 0.22,
              "spo2": -0.08,
              "systolic": 1.8,
              "diastolic": 1.0,
              "temperature": 0.01},
    "recovery_rate": 0.9}}
```

Any patient can develop it: there is no
device to be on, so no patient flag gates
the event — which patient is affected is
the event's target beds, and a bed the
event does not target is untouched. While
the hypertensive_emergency lasts, the
patient's true vitals move by the
configured `drift` rates per second —
blood pressure surges past the limits of
autoregulation, so the systolic and
diastolic pressures climb sharply, the
heart and respiratory rates and
temperature climb with the strain, and
the saturation falls as pulmonary edema
threatens — so the hypertension and
tachypnea alarms, the NEWS2 score, trend
alerts, and escalations all respond
exactly as they would to a patient
genuinely with hypertensive_emergency,
and a `hypertensive_emergency` alarm
raises the tick it starts and clears the
tick a controlled IV antihypertensive
infusion, arterial-line monitoring, and
treating the underlying cause settle the
hypertensive_emergency.
It is a real change, not a sensor error:
the drift is added to the patient's
walked vitals, like the
acute-respiratory-distress drift, and the
reported reading is still clamped inside
the plausible envelope. Once the
hypertensive_emergency settles the drift
shrinks back toward zero at
`recovery_rate` per second, the patient
stabilising on treatment. The drift is
cleared on a new admission, like the
oxygen deficit — and a
hypertensive_emergency window still
running starts drifting the new patient
again from zero. Every reading carries
its drift (`"hypertensive_emergency_drift"`),
every snapshot carries an
`"hypertensive_emergency"` object with the
per-bed state — whether the patient has
hypertensive_emergency, when a controlled
IV antihypertensive infusion,
arterial-line monitoring, and treating
the underlying cause end the window,
and how far each vital has drifted —
and ward totals (how many beds have a
patient with hypertensive_emergency, how
many beds are drifting, and the largest
drift per vital), served on its own by
`GET /hypertensive-emergency` and carried
in every WebSocket frame, and the run
summary (`--summary`) reports the same
totals from the last tick. Two honest
limitations, shared with acute
respiratory distress syndrome: the drift
has no cap of its own — a very long
hypertensive_emergency window keeps
deteriorating the patient until it ends,
and only the plausible-envelope clamp on
the reported reading bounds it, so a
scenario with a long window should use
a modest rate — and there is no
end-organ measure of its own — no
troponin, creatinine, fundoscopy, or
neuro imaging — so the
hypertensive_emergency is visible only
through the drift and the
`hypertensive_emergency` alarm. See
`scenarios/hypertensive-emergency.json`
for a runnable example: over a seeded
220-tick run bed 0's patient has
hypertensive_emergency from 5 s to 60 s,
the `hypertensive_emergency` alarm raises
at 5 s and clears at 60 s, the heart
rate climbs 0.55 bpm a tick to 30.25 at
59 s — reading 105.61, NEWS2 heart-rate
component 1 — the respiratory rate
climbs 0.22 a tick to 12.1 — reading
25.44, tachypnea from 45 s, NEWS2
respiratory component 3 — the systolic
climbs 1.8 a tick to 99.0 — reading
209.3, hypertension from 29 s, NEWS2
systolic component 0 (NEWS2 only scores
systolic at 220 or above) — the
diastolic climbs 1.0 a tick to 55.0 —
reading 129.52 — the temperature climbs
0.01 a tick to 0.55 — reading 37.42 —
and the saturation falls 0.08 a tick to
-4.4 — reading 91.77, NEWS2 saturation
component 2, score 6 (medium) — then
all six recover 0.9 a tick once a
controlled IV antihypertensive infusion,
arterial-line monitoring, and treating
the underlying cause settle it, the
temperature drift gone at 60 s, the
saturation drift at 64 s, the
respiratory-rate drift at 73 s, the
heart rate at 93 s, the diastolic at
121 s, and the systolic back to zero at
169 s, while bed 1, not targeted, never
drifts.

## Neuroleptic malignant syndrome

A `neuroleptic_malignant_syndrome` chaos
event puts a patient with
neuroleptic_malignant_syndrome for a
window, so the patient deteriorates off
a stable baseline:

```json
{"type": "neuroleptic_malignant_syndrome",
 "at": 5, "duration": 55,
 "neuroleptic_malignant_syndrome":
   {"drift": {"heart_rate": 0.6,
              "resp_rate": 0.25,
              "spo2": -0.07,
              "systolic": 1.1,
              "diastolic": 0.65,
              "temperature": 0.035},
    "recovery_rate": 0.85}}
```

Any patient can develop it: there is no
device to be on, so no patient flag
gates the event — which patient is
affected is the event's target beds, and
a bed the event does not target is
untouched. While the
neuroleptic_malignant_syndrome lasts,
the patient's true vitals move by the
configured `drift` rates per second —
dopamine blockade, from an antipsychotic
or a dopamine-antagonist antiemetic,
sets off lead-pipe rigidity and
autonomic instability, so the
temperature climbs sharply as rigid
muscle generates heat, the heart and
respiratory rates and the systolic and
diastolic pressures climb with the
autonomic storm, and the saturation
falls as chest-wall rigidity splints
breathing — so the fever, hypertension,
and tachypnea alarms, the NEWS2 score,
trend alerts, and escalations all
respond exactly as they would to a
patient genuinely with
neuroleptic_malignant_syndrome, and a
`neuroleptic_malignant_syndrome` alarm
raises the tick it starts and clears
the tick stopping the dopamine
antagonist, benzodiazepines, active
cooling, and supportive care settle the
neuroleptic_malignant_syndrome. It is a
real change, not a sensor error: the
drift is added to the patient's walked
vitals, like the hypertensive-emergency
drift, and the reported reading is
still clamped inside the plausible
envelope. Once the
neuroleptic_malignant_syndrome settles
the drift shrinks back toward zero at
`recovery_rate` per second, the patient
stabilising on treatment. The drift is
cleared on a new admission, like the
oxygen deficit — and a
neuroleptic_malignant_syndrome window
still running starts drifting the new
patient again from zero. Every reading
carries its drift
(`"neuroleptic_malignant_syndrome_drift"`),
every snapshot carries a
`"neuroleptic_malignant_syndrome"`
object with the per-bed state — whether
the patient has
neuroleptic_malignant_syndrome, when
stopping the dopamine antagonist,
benzodiazepines, active cooling, and
supportive care end the window, and how
far each vital has drifted — and ward
totals (how many beds have a patient
with neuroleptic_malignant_syndrome,
how many beds are drifting, and the
largest drift per vital), served on its
own by
`GET /neuroleptic-malignant-syndrome`
and carried in every WebSocket frame,
and the run summary (`--summary`)
reports the same totals from the last
tick. Two honest limitations, shared
with hypertensive emergency: the drift
has no cap of its own — a very long
neuroleptic_malignant_syndrome window
keeps deteriorating the patient until
it ends, and only the
plausible-envelope clamp on the
reported reading bounds it, so a
scenario with a long window should use
a modest rate — and there is no
rigidity or muscle-injury measure of
its own — no lead-pipe rigidity score,
creatine kinase, white-cell count, or
mental-status change — so the
neuroleptic_malignant_syndrome is
visible only through the drift and the
`neuroleptic_malignant_syndrome` alarm.
See
`scenarios/neuroleptic-malignant-syndrome.json`
for a runnable example: over a seeded
220-tick run bed 0's patient has
neuroleptic_malignant_syndrome from 5 s
to 60 s, the
`neuroleptic_malignant_syndrome` alarm
raises at 5 s and clears at 60 s, the
heart rate climbs 0.6 bpm a tick to
33.0 at 59 s — reading 108.36, NEWS2
heart-rate component 1 — the
respiratory rate climbs 0.25 a tick to
13.75 — reading 27.09, tachypnea from
42 s, NEWS2 respiratory component 3 —
the systolic climbs 1.1 a tick to 60.5
— reading 170.8, hypertension from
44 s, NEWS2 systolic component 0 — the
diastolic climbs 0.65 a tick to 35.75 —
reading 110.27 — the temperature
climbs 0.035 a tick to 1.925 — reading
38.79, fever from 53 s, NEWS2
temperature component 1 — and the
saturation falls 0.07 a tick to -3.85 —
reading 92.32, NEWS2 saturation
component 2, score 7 (high) — then all
six recover 0.85 a tick once stopping
the dopamine antagonist,
benzodiazepines, active cooling, and
supportive care settle it, the
temperature drift gone at 62 s, the
saturation drift at 64 s, the
respiratory-rate drift at 76 s, the
heart rate at 98 s, the diastolic at
102 s, and the systolic back to zero at
131 s, while bed 1, not targeted, never
drifts.

## Acute mesenteric ischemia

An `acute_mesenteric_ischemia` chaos
event puts a patient with
acute_mesenteric_ischemia for a
window, so the patient deteriorates off
a stable baseline:

```json
{"type": "acute_mesenteric_ischemia",
 "at": 5, "duration": 55,
 "acute_mesenteric_ischemia":
   {"drift": {"heart_rate": 0.65,
              "resp_rate": 0.22,
              "spo2": -0.06,
              "systolic": -0.85,
              "diastolic": -0.5,
              "temperature": 0.02},
    "recovery_rate": 0.7}}
```

Any patient can develop it: there is no
device to be on, so no patient flag
gates the event — which patient is
affected is the event's target beds, and
a bed the event does not target is
untouched. While the
acute_mesenteric_ischemia lasts,
the patient's true vitals move by the
configured `drift` rates per second — a
mesenteric arterial occlusion starves
the bowel of blood, so the heart and
respiratory rates climb with severe
ischaemic pain and metabolic acidosis,
the temperature climbs as the gut wall
becomes ischaemic, and the systolic and
diastolic pressures and the saturation
fall as fluid shifts into the injured
bowel and shock develops — so the
hypotension and tachypnea alarms, the
NEWS2 score, trend alerts, and
escalations all respond exactly as they
would to a patient genuinely with
acute_mesenteric_ischemia, and an
`acute_mesenteric_ischemia` alarm
raises the tick it starts and clears
the tick anticoagulation, IV fluids,
broad-spectrum antibiotics, and urgent
revascularisation restore perfusion and
settle the
acute_mesenteric_ischemia. It is a
real change, not a sensor error: the
drift is added to the patient's walked
vitals, like the
neuroleptic-malignant-syndrome drift,
and the reported reading is still
clamped inside the plausible envelope.
Once the
acute_mesenteric_ischemia settles
the drift shrinks back toward zero at
`recovery_rate` per second, the patient
stabilising on treatment. The drift is
cleared on a new admission, like the
oxygen deficit — and an
acute_mesenteric_ischemia window
still running starts drifting the new
patient again from zero. Every reading
carries its drift
(`"acute_mesenteric_ischemia_drift"`),
every snapshot carries an
`"acute_mesenteric_ischemia"`
object with the per-bed state — whether
the patient has
acute_mesenteric_ischemia, when
anticoagulation, IV fluids,
broad-spectrum antibiotics, and urgent
revascularisation end the window, and
how far each vital has drifted — and
ward totals (how many beds have a
patient with
acute_mesenteric_ischemia, how many
beds are drifting, and the largest
drift per vital), served on its own by
`GET /acute-mesenteric-ischemia`
and carried in every WebSocket frame,
and the run summary (`--summary`)
reports the same totals from the last
tick. Two honest limitations, shared
with neuroleptic malignant syndrome:
the drift has no cap of its own — a
very long
acute_mesenteric_ischemia window
keeps deteriorating the patient until
it ends, and only the
plausible-envelope clamp on the
reported reading bounds it, so a
scenario with a long window should use
a modest rate — and there is no
bowel-ischaemia measure of its own — no
abdominal-pain score, lactate,
white-cell count, or imaging finding —
so the
acute_mesenteric_ischemia is
visible only through the drift and the
`acute_mesenteric_ischemia` alarm.
See
`scenarios/acute-mesenteric-ischemia.json`
for a runnable example: over a seeded
220-tick run bed 0's patient has
acute_mesenteric_ischemia from 5 s
to 60 s, the
`acute_mesenteric_ischemia` alarm
raises at 5 s and clears at 60 s, the
heart rate climbs 0.65 bpm a tick to
35.75 at 59 s — reading 111.11, NEWS2
heart-rate component 2 — the
respiratory rate climbs 0.22 a tick to
12.1 — reading 25.44, tachypnea from
45 s, NEWS2 respiratory component 3 —
the systolic falls 0.85 a tick to
-46.75 — reading 63.55, hypotension
from 38 s, NEWS2 systolic component 3
— the diastolic falls 0.5 a tick to
-27.5 — reading 47.02 — the
temperature climbs 0.02 a tick to 1.1
— reading 37.97, NEWS2 temperature
component 0 — and the saturation falls
0.06 a tick to -3.3 — reading 92.87,
NEWS2 saturation component 2, score 10
(high) — then all six recover 0.7 a
tick once anticoagulation, IV fluids,
broad-spectrum antibiotics, and urgent
revascularisation restore perfusion,
the temperature drift gone at 61 s, the
saturation drift at 64 s, the
respiratory-rate drift at 77 s, the
diastolic at 99 s, the heart rate at
111 s, and the systolic back to zero at
126 s, while bed 1, not targeted, never
drifts.

## Acute cholangitis

An `acute_cholangitis` chaos
event puts a patient with
acute_cholangitis for a
window, so the patient deteriorates off
a stable baseline:

```json
{"type": "acute_cholangitis",
 "at": 5, "duration": 55,
 "acute_cholangitis":
   {"drift": {"heart_rate": 0.65,
              "resp_rate": 0.22,
              "spo2": -0.06,
              "systolic": -0.85,
              "diastolic": -0.5,
              "temperature": 0.02},
    "recovery_rate": 0.7}}
```

Any patient can develop it: there is no
device to be on, so no patient flag
gates the event — which patient is
affected is the event's target beds, and
a bed the event does not target is
untouched. While the
acute_cholangitis lasts,
the patient's true vitals move by the
configured `drift` rates per second — a
blocked bile duct traps infected
bile under pressure, so the heart and
respiratory rates climb with severe
right-upper-quadrant pain and sepsis,
the temperature climbs as bacteria enter
the bloodstream, and the systolic and
diastolic pressures and the saturation
fall as infection spreads from the obstructed
biliary tree and septic shock develops — so the
hypotension and tachypnea alarms, the
NEWS2 score, trend alerts, and
escalations all respond exactly as they
would to a patient genuinely with
acute_cholangitis, and an
`acute_cholangitis` alarm
raises the tick it starts and clears
the tick IV fluids,
broad-spectrum antibiotics, and
urgent biliary drainage relieve the obstruction and
settle the
acute_cholangitis. It is a
real change, not a sensor error: the
drift is added to the patient's walked
vitals, like the
neuroleptic-malignant-syndrome drift,
and the reported reading is still
clamped inside the plausible envelope.
Once the
acute_cholangitis settles
the drift shrinks back toward zero at
`recovery_rate` per second, the patient
stabilising on treatment. The drift is
cleared on a new admission, like the
oxygen deficit — and an
acute_cholangitis window
still running starts drifting the new
patient again from zero. Every reading
carries its drift
(`"acute_cholangitis_drift"`),
every snapshot carries an
`"acute_cholangitis"`
object with the per-bed state — whether
the patient has
acute_cholangitis, when
IV fluids,
broad-spectrum antibiotics, and
urgent biliary drainage end the window, and
how far each vital has drifted — and
ward totals (how many beds have a
patient with
acute_cholangitis, how many
beds are drifting, and the largest
drift per vital), served on its own by
`GET /acute-cholangitis`
and carried in every WebSocket frame,
and the run summary (`--summary`)
reports the same totals from the last
tick. Two honest limitations, shared
with neuroleptic malignant syndrome:
the drift has no cap of its own — a
very long
acute_cholangitis window
keeps deteriorating the patient until
it ends, and only the
plausible-envelope clamp on the
reported reading bounds it, so a
scenario with a long window should use
a modest rate — and there is no
biliary measure of its own — no
bilirubin level, bile-duct diameter,
white-cell count, or imaging finding —
so the
acute_cholangitis is
visible only through the drift and the
`acute_cholangitis` alarm.
See
`scenarios/acute-cholangitis.json`
for a runnable example: over a seeded
220-tick run bed 0's patient has
acute_cholangitis from 5 s
to 60 s, the
`acute_cholangitis` alarm
raises at 5 s and clears at 60 s, the
heart rate climbs 0.65 bpm a tick to
35.75 at 59 s — reading 111.11, NEWS2
heart-rate component 2 — the
respiratory rate climbs 0.22 a tick to
12.1 — reading 25.44, tachypnea from
45 s, NEWS2 respiratory component 3 —
the systolic falls 0.85 a tick to
-46.75 — reading 63.55, hypotension
from 38 s, NEWS2 systolic component 3
— the diastolic falls 0.5 a tick to
-27.5 — reading 47.02 — the
temperature climbs 0.02 a tick to 1.1
— reading 37.97, NEWS2 temperature
component 0 — and the saturation falls
0.06 a tick to -3.3 — reading 92.87,
NEWS2 saturation component 2, score 10
(high) — then all six recover 0.7 a
tick once IV fluids,
broad-spectrum antibiotics, and
urgent biliary drainage relieve the obstruction,
the temperature drift gone at 61 s, the
saturation drift at 64 s, the
respiratory-rate drift at 77 s, the
diastolic at 99 s, the heart rate at
111 s, and the systolic back to zero at
126 s, while bed 1, not targeted, never
drifts.

## Hemolytic transfusion reaction

An `hemolytic_transfusion_reaction` chaos
event puts a patient with
hemolytic_transfusion_reaction for a
window, so the patient deteriorates off
a stable baseline:

```json
{"type": "hemolytic_transfusion_reaction",
 "at": 5, "duration": 55,
 "hemolytic_transfusion_reaction":
   {"drift": {"heart_rate": 0.6,
              "resp_rate": 0.2,
              "spo2": -0.05,
              "systolic": -0.8,
              "diastolic": -0.45,
              "temperature": 0.025},
    "recovery_rate": 0.65}}
```

Any patient can develop it: there is no
device to be on, so no patient flag
gates the event — which patient is
affected is the event's target beds, and
a bed the event does not target is
untouched. While the
hemolytic_transfusion_reaction lasts,
the patient's true vitals move by the
configured `drift` rates per second — a
incompatible transfusion destroys
red cells, so the heart and
respiratory rates climb with severe
flank pain and rigors,
the temperature climbs as cytokines are
released, and the systolic and
diastolic pressures and the saturation
fall as hemolysis triggers
vasodilation and shock develops — so the
hypotension and tachypnea alarms, the
NEWS2 score, trend alerts, and
escalations all respond exactly as they
would to a patient genuinely with
hemolytic_transfusion_reaction, and an
`hemolytic_transfusion_reaction` alarm
raises the tick it starts and clears
the tick stopping the transfusion,
IV fluids, and
supportive care halt the hemolysis and
settle the
hemolytic_transfusion_reaction. It is a
real change, not a sensor error: the
drift is added to the patient's walked
vitals, like the
neuroleptic-malignant-syndrome drift,
and the reported reading is still
clamped inside the plausible envelope.
Once the
hemolytic_transfusion_reaction settles
the drift shrinks back toward zero at
`recovery_rate` per second, the patient
stabilising on treatment. The drift is
cleared on a new admission, like the
oxygen deficit — and an
hemolytic_transfusion_reaction window
still running starts drifting the new
patient again from zero. Every reading
carries its drift
(`"hemolytic_transfusion_reaction_drift"`),
every snapshot carries an
`"hemolytic_transfusion_reaction"`
object with the per-bed state — whether
the patient has
hemolytic_transfusion_reaction, when
stopping the transfusion,
IV fluids, and
supportive care end the window, and
how far each vital has drifted — and
ward totals (how many beds have a
patient with
hemolytic_transfusion_reaction, how many
beds are drifting, and the largest
drift per vital), served on its own by
`GET /hemolytic-transfusion-reaction`
and carried in every WebSocket frame,
and the run summary (`--summary`)
reports the same totals from the last
tick. Two honest limitations, shared
with neuroleptic malignant syndrome:
the drift has no cap of its own — a
very long
hemolytic_transfusion_reaction window
keeps deteriorating the patient until
it ends, and only the
plausible-envelope clamp on the
reported reading bounds it, so a
scenario with a long window should use
a modest rate — and there is no
hemolysis measure of its own — no
free hemoglobin or haptoglobin level,
LDH level, or antiglobulin test —
so the
hemolytic_transfusion_reaction is
visible only through the drift and the
`hemolytic_transfusion_reaction` alarm.
See
`scenarios/hemolytic-transfusion-reaction.json`
for a runnable example: over a seeded
220-tick run bed 0's patient has
hemolytic_transfusion_reaction from 5 s
to 60 s, the
`hemolytic_transfusion_reaction` alarm
raises at 5 s and clears at 60 s, the
heart rate climbs 0.6 bpm a tick to
33.0 at 59 s — reading 108.36, NEWS2
heart-rate component 1 — the
respiratory rate climbs 0.2 a tick to
11.0 — reading 24.34, tachypnea from
46 s, NEWS2 respiratory component 3 —
the systolic falls 0.8 a tick to
-44.0 — reading 66.3, hypotension
from 38 s, NEWS2 systolic component 3
— the diastolic falls 0.45 a tick to
-24.75 — reading 49.77 — the
temperature climbs 0.025 a tick to 1.375
— reading 38.24, NEWS2 temperature
component 1 — and the saturation falls
0.05 a tick to -2.75 — reading 93.42,
NEWS2 saturation component 1, score 9
(high) — then all six recover 0.65 a
tick once stopping the transfusion,
IV fluids, and
supportive care halt the hemolysis,
the temperature drift gone at 62 s, the
saturation drift at 64 s, the
respiratory-rate drift at 76 s, the
diastolic at 98 s, the heart rate at
110 s, and the systolic back to zero at
127 s, while bed 1, not targeted, never
drifts.

## Rhabdomyolysis

A `rhabdomyolysis` chaos event puts a
patient with rhabdomyolysis for a window,
so the patient deteriorates off a stable
baseline:

```json
{"type": "rhabdomyolysis", "at": 5,
 "duration": 55,
 "rhabdomyolysis":
   {"drift": {"heart_rate": 0.48,
              "resp_rate": 0.28,
              "spo2": -0.06,
              "systolic": -0.40,
              "diastolic": -0.22,
              "temperature": 0.014},
    "recovery_rate": 0.48}}
```

Any patient can develop it: there is no device
to be on, so no patient flag gates the event —
which patient is affected is the event's target
beds, and a bed the event does not target is
untouched. While the rhabdomyolysis lasts,
the patient's true vitals move by the configured
`drift` rates per second — broken-down muscle releases
myoglobin, potassium, and acid, so the
respiratory rate climbs as acidosis drives
breathing, the systolic and diastolic
pressures fall as fluid third-spaces into
injured muscle, the heart rate climbs, the
temperature climbs, and the saturation slips — so the tachypnea
alarm, the NEWS2 score, trend alerts, and
escalations all respond exactly as they would to
a patient genuinely with rhabdomyolysis,
and a `rhabdomyolysis` alarm raises the
tick it starts and clears the tick aggressive IV fluids,
correcting electrolytes, and treating the
cause settle the rhabdomyolysis. It is a real change,
not a sensor error: the drift is added to the
patient's walked vitals, like the
acute-kidney-injury drift, and the reported
reading is still clamped inside the plausible
envelope. Once the rhabdomyolysis settles the drift
shrinks back toward zero at `recovery_rate` per
second, the patient stabilising on treatment.
The drift is cleared on a new admission, like
the oxygen deficit — and a rhabdomyolysis
window still running starts drifting the new patient
again from zero. Every reading carries its drift
(`"rhabdomyolysis_drift"`), every snapshot
carries an `"rhabdomyolysis"` object with
the per-bed state — whether the patient has
rhabdomyolysis, when aggressive IV fluids,
correcting electrolytes, and treating the cause end
the window, and how far each vital has drifted —
and ward totals (how many beds have a patient
with rhabdomyolysis, how many beds are
drifting, and the largest drift per vital),
served on its own by `GET /rhabdomyolysis`
and carried in every WebSocket frame, and the
run summary (`--summary`) reports the same
totals from the last tick. Two honest
limitations, shared with acute kidney injury:
the drift has no cap of its own — a very long
rhabdomyolysis window keeps deteriorating the patient
until it ends, and only the plausible-envelope
clamp on the reported reading bounds it, so a
scenario with a long window should use a modest
rate — and there is no creatine-kinase, myoglobin,
potassium, or urine-output measure of its own, so
the rhabdomyolysis is visible only through the drift and
the `rhabdomyolysis` alarm. See
`scenarios/rhabdomyolysis.json` for a
runnable example: over a seeded 220-tick run bed
0's patient has rhabdomyolysis from 5 s to
60 s, the `rhabdomyolysis` alarm raises at
5 s and clears at 60 s, the heart rate climbs
0.48 bpm a tick to 26.4 at 59 s — reading
101.76 — the respiratory rate climbs 0.28 a tick
to 15.4 — reading 28.74, with tachypnea raised
at 36 s and the NEWS2 respiratory component at
3 — the systolic falls 0.40 a tick to -22.0 —
reading 88.3, NEWS2 systolic component 3 — the
diastolic falls 0.22 a tick to -12.1 — reading
62.42 — the temperature climbs 0.014 a tick to
0.77 — reading 37.64 — and the saturation slips
0.06 a tick to -3.3 — reading 92.87, NEWS2
saturation component 2, score 9 (high) — then
all six recover 0.48 a tick once aggressive IV fluids,
correcting electrolytes, and treating the
cause settle it, the temperature drift gone at
61 s, the saturation drift at 66 s, the
diastolic drift at 85 s, the respiratory-rate
drift at 92 s, the systolic at 105 s, and the
heart rate back to zero at 114 s, while bed 1,
not targeted, never drifts.

## Rhabdomyolysis hooks

A patient with rhabdomyolysis is the moment a
ward most needs the outside world to hear about it —
and the moment someone needs to start aggressive IV
fluids, correct electrolytes, and treat the cause,
because the patient is deteriorating now and will
keep drifting until the rhabdomyolysis settles, as
broken-down muscle releases myoglobin, potassium,
and acid. A ward that wants the outside world to
hear about that moment — a dashboard, a pager, the
team treating the rhabdomyolysis — configures
rhabdomyolysis hooks, the same channels as the
NEWS2 hooks (webhook and/or in-process callback),
on the same best-effort, never-fatal terms:

```json
{"rhabdomyolysis_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `rhabdomyolysis_started` fires
once, in the tick a patient develops
rhabdomyolysis, with the rhabdomyolysis window
(`"at"`, `"ends"`, `"duration"`), the beds it
covers — a rhabdomyolysis window is per-bed, so
only the beds the event targets — and the
rhabdomyolysis config, its drift rates and its
recovery rate, so a hook knows how fast the patient
will drift and recover. `rhabdomyolysis_ended`
fires once, in the tick aggressive IV fluids,
correcting electrolytes, and treating the cause
settle the rhabdomyolysis, with the same window and
config. A patient with rhabdomyolysis for
fifty-five ticks fires once, not
fifty-five times, and a second rhabdomyolysis
window fires again — the start and end are per event,
not per run. An in-process callback gets the same
payloads in the tick the event fires (Python API
only — a scenario file cannot hold a callable), so
scenario code can page the team directly. Each event
records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the
rhabdomyolysis summary carries the current state
(`"beds_affected"`, `"beds_drifting"`, `"max_drift"`,
per-bed `"rhabdomyolysis_active"`,
`"rhabdomyolysis_until"`, and `"drift"`), the
event totals (`"event_count"`, the full `"events"`
history) and the ward rhabdomyolysis hook totals
(`"rhabdomyolysis_hooks"`: whether any hook is
configured, how many deliveries were invoked, how
many failed, how many retries were spent, and how
many deliveries eventually landed) — in
`GET /rhabdomyolysis`, every snapshot and
WebSocket frame, and the run summary (`--summary`).
The same retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward
with none configured behaves exactly as before. See
`scenarios/rhabdomyolysis-hooks.json` for a
runnable example: over a seeded 65-tick run bed 0's
patient has rhabdomyolysis from 5 s and aggressive
IV fluids, correcting electrolytes, and treating
the cause settle the rhabdomyolysis at 60 s —
POSTed to the configured webhook, with 2 hook
deliveries invoked
and 0 failed against a stub server.

## Acute-liver-failure hooks

A patient with acute liver failure is the moment a
ward most needs the outside world to hear about it —
and the moment someone needs to start liver support,
correct electrolytes, and treat the cause, because
the patient is deteriorating now and will keep
drifting until the acute liver failure settles, as
the failing liver stops clearing toxins, ammonia,
and lactate. A ward that wants the outside world to
hear about that moment — a dashboard, a pager, the
team treating the acute liver failure — configures
acute-liver-failure hooks, the same channels as the
NEWS2 hooks (webhook and/or in-process callback),
on the same best-effort, never-fatal terms:

```json
{"acute_liver_failure_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `acute_liver_failure_started`
fires once, in the tick a patient develops acute
liver failure, with the acute-liver-failure window
(`"at"`, `"ends"`, `"duration"`), the beds it
covers — an acute-liver-failure window is per-bed,
so only the beds the event targets — and the
acute-liver-failure config, its drift rates and its
recovery rate, so a hook knows how fast the patient
will drift and recover. `acute_liver_failure_ended`
fires once, in the tick liver support, correcting
electrolytes, and treating the cause settle the
acute liver failure, with the same window and
config. A patient with acute liver failure for
fifty-five ticks fires once, not fifty-five times,
and a second acute-liver-failure window fires
again — the start and end are per event, not per
run. An in-process callback gets the same payloads
in the tick the event fires (Python API only — a
scenario file cannot hold a callable), so scenario
code can page the team directly. Each event records
whether the hook was invoked (`"hook_invoked"`,
False with no hooks) and any synchronous error
(`"hook_errors"`), and the acute-liver-failure
summary carries the current state
(`"beds_affected"`, `"beds_drifting"`, `"max_drift"`,
per-bed `"acute_liver_failure_active"`,
`"acute_liver_failure_until"`, and `"drift"`), the
event totals (`"event_count"`, the full `"events"`
history) and the ward acute-liver-failure hook
totals (`"acute_liver_failure_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /acute-liver-failure`, every snapshot and
WebSocket frame, and the run summary (`--summary`).
The same retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a
ward with none configured behaves exactly as
before. See `scenarios/acute-liver-failure-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's patient has acute liver failure from 5 s
and liver support, correcting electrolytes, and
treating the cause settle the acute liver failure
at 60 s — POSTed to the configured webhook, with 2
hook deliveries invoked and 0 failed against a stub
server.

## Necrotizing-fasciitis hooks

A patient with necrotizing fasciitis is the moment a
ward most needs the outside world to hear about it —
and the moment someone needs to start urgent
surgical debridement, broad-spectrum antibiotics,
and fluids, because the patient is deteriorating
now and will keep drifting until the necrotizing
fasciitis settles, as infection destroys fascia
and soft tissue and releases toxins. A ward that wants the outside world to
hear about that moment — a dashboard, a pager, the
team treating the necrotizing fasciitis — configures
necrotizing-fasciitis hooks, the same channels as the
NEWS2 hooks (webhook and/or in-process callback),
on the same best-effort, never-fatal terms:

```json
{"necrotizing_fasciitis_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `necrotizing_fasciitis_started`
fires once, in the tick a patient develops
necrotizing fasciitis, with the
necrotizing-fasciitis window
(`"at"`, `"ends"`, `"duration"`), the beds it
covers — a necrotizing-fasciitis window is per-bed,
so only the beds the event targets — and the
necrotizing-fasciitis config, its drift rates and its
recovery rate, so a hook knows how fast the patient
will drift and recover. `necrotizing_fasciitis_ended`
fires once, in the tick urgent surgical
debridement, broad-spectrum antibiotics, and
fluids settle the necrotizing fasciitis, with the same window and
config. A patient with necrotizing fasciitis for
fifty-five ticks fires once, not fifty-five times,
and a second necrotizing-fasciitis window fires
again — the start and end are per event, not per
run. An in-process callback gets the same payloads
in the tick the event fires (Python API only — a
scenario file cannot hold a callable), so scenario
code can page the team directly. Each event records
whether the hook was invoked (`"hook_invoked"`,
False with no hooks) and any synchronous error
(`"hook_errors"`), and the necrotizing-fasciitis
summary carries the current state
(`"beds_affected"`, `"beds_drifting"`, `"max_drift"`,
per-bed `"necrotizing_fasciitis_active"`,
`"necrotizing_fasciitis_until"`, and `"drift"`), the
event totals (`"event_count"`, the full `"events"`
history) and the ward necrotizing-fasciitis hook
totals (`"necrotizing_fasciitis_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /necrotizing-fasciitis`, every snapshot and
WebSocket frame, and the run summary (`--summary`).
The same retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a
ward with none configured behaves exactly as
before. See `scenarios/necrotizing-fasciitis-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's patient has necrotizing fasciitis from 5 s
and urgent surgical debridement, broad-spectrum
antibiotics, and fluids settle the necrotizing
fasciitis
at 60 s — POSTed to the configured webhook, with 2
hook deliveries invoked and 0 failed against a stub
server.

## Toxic-shock-syndrome hooks

A patient with toxic shock syndrome is the moment a
ward most needs the outside world to hear about it —
and the moment someone needs to start source
control and clindamycin, antibiotics, fluids,
and vasopressors, because the patient is deteriorating
now and will keep drifting until the toxic shock
syndrome settles, as toxins flood the circulation
and dilate vessels. A ward that wants the outside world to
hear about that moment — a dashboard, a pager, the
team treating the toxic shock syndrome — configures
toxic-shock-syndrome hooks, the same channels as the
NEWS2 hooks (webhook and/or in-process callback),
on the same best-effort, never-fatal terms:

```json
{"toxic_shock_syndrome_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `toxic_shock_syndrome_started`
fires once, in the tick a patient develops
toxic shock syndrome, with the
toxic-shock-syndrome window
(`"at"`, `"ends"`, `"duration"`), the beds it
covers — a toxic-shock-syndrome window is per-bed,
so only the beds the event targets — and the
toxic-shock-syndrome config, its drift rates and its
recovery rate, so a hook knows how fast the patient
will drift and recover. `toxic_shock_syndrome_ended`
fires once, in the tick source control and
clindamycin, antibiotics, fluids, and
vasopressors settle the toxic shock syndrome, with the same window and
config. A patient with toxic shock syndrome for
fifty-five ticks fires once, not fifty-five times,
and a second toxic-shock-syndrome window fires
again — the start and end are per event, not per
run. An in-process callback gets the same payloads
in the tick the event fires (Python API only — a
scenario file cannot hold a callable), so scenario
code can page the team directly. Each event records
whether the hook was invoked (`"hook_invoked"`,
False with no hooks) and any synchronous error
(`"hook_errors"`), and the toxic-shock-syndrome
summary carries the current state
(`"beds_affected"`, `"beds_drifting"`, `"max_drift"`,
per-bed `"toxic_shock_syndrome_active"`,
`"toxic_shock_syndrome_until"`, and `"drift"`), the
event totals (`"event_count"`, the full `"events"`
history) and the ward toxic-shock-syndrome hook
totals (`"toxic_shock_syndrome_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /toxic-shock-syndrome`, every snapshot and
WebSocket frame, and the run summary (`--summary`).
The same retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a
ward with none configured behaves exactly as
before. See `scenarios/toxic-shock-syndrome-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's patient has toxic shock syndrome from 5 s
and source control and clindamycin, antibiotics,
fluids, and vasopressors settle the toxic shock
syndrome at 60 s — POSTed to the configured webhook, with 2
hook deliveries invoked and 0 failed against a stub
server.

## Myxedema-coma hooks

A patient with myxedema coma is the moment a
ward most needs the outside world to hear about it —
and the moment someone needs to start
levothyroxine, hydrocortisone, passive
rewarming, and ventilatory support, because
the patient is deteriorating now and will
keep drifting until the myxedema coma
settles, as severe hypothyroidism slows
metabolism and blunts ventilatory drive. A
ward that wants the outside world to
hear about that moment — a dashboard, a pager, the
team treating the myxedema coma — configures
myxedema-coma hooks, the same channels as the
NEWS2 hooks (webhook and/or in-process callback),
on the same best-effort, never-fatal terms:

```json
{"myxedema_coma_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `myxedema_coma_started`
fires once, in the tick a patient develops
myxedema coma, with the
myxedema-coma window
(`"at"`, `"ends"`, `"duration"`), the beds it
covers — a myxedema-coma window is per-bed,
so only the beds the event targets — and the
myxedema-coma config, its drift rates and its
recovery rate, so a hook knows how fast the patient
will drift and recover. `myxedema_coma_ended`
fires once, in the tick levothyroxine,
hydrocortisone, passive rewarming, and
ventilatory support settle the myxedema coma,
with the same window and
config. A patient with myxedema coma for
fifty-five ticks fires once, not fifty-five times,
and a second myxedema-coma window fires
again — the start and end are per event, not per
run. An in-process callback gets the same payloads
in the tick the event fires (Python API only — a
scenario file cannot hold a callable), so scenario
code can page the team directly. Each event records
whether the hook was invoked (`"hook_invoked"`,
False with no hooks) and any synchronous error
(`"hook_errors"`), and the myxedema-coma
summary carries the current state
(`"beds_affected"`, `"beds_drifting"`, `"max_drift"`,
per-bed `"myxedema_coma_active"`,
`"myxedema_coma_until"`, and `"drift"`), the
event totals (`"event_count"`, the full `"events"`
history) and the ward myxedema-coma hook
totals (`"myxedema_coma_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /myxedema-coma`, every snapshot and
WebSocket frame, and the run summary (`--summary`).
The same retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a
ward with none configured behaves exactly as
before. See `scenarios/myxedema-coma-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's patient has myxedema coma from 5 s
and levothyroxine, hydrocortisone, passive
rewarming, and ventilatory support settle the
myxedema coma at 60 s — POSTed to the configured webhook, with 2
hook deliveries invoked and 0 failed against a stub
server.

## Acute-respiratory-distress-syndrome hooks

A patient with acute respiratory distress
syndrome is the moment a ward most needs
the outside world to hear about it — and
the moment someone needs to start
lung-protective ventilation, PEEP, prone
positioning, and treating the underlying
cause, because the patient is deteriorating
now and will keep drifting until the acute
respiratory distress syndrome settles, as
inflamed, fluid-filled alveoli impair gas
exchange. A ward that wants the outside
world to hear about that moment — a
dashboard, a pager, the team treating the
acute respiratory distress syndrome —
configures acute-respiratory-distress-syndrome
hooks, the same channels as the NEWS2 hooks
(webhook and/or in-process callback), on
the same best-effort, never-fatal terms:

```json
{"acute_respiratory_distress_syndrome_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire.
`acute_respiratory_distress_syndrome_started`
fires once, in the tick a patient develops
acute respiratory distress syndrome, with
the acute-respiratory-distress-syndrome
window (`"at"`, `"ends"`, `"duration"`),
the beds it covers — an
acute-respiratory-distress-syndrome window
is per-bed, so only the beds the event
targets — and the
acute-respiratory-distress-syndrome config,
its drift rates and its recovery rate, so a
hook knows how fast the patient will drift
and recover.
`acute_respiratory_distress_syndrome_ended`
fires once, in the tick lung-protective
ventilation, PEEP, prone positioning, and
treating the underlying cause settle the
acute respiratory distress syndrome, with
the same window and config. A patient with
acute respiratory distress syndrome for
fifty-five ticks fires once, not fifty-five
times, and a second
acute-respiratory-distress-syndrome window
fires again — the start and end are per
event, not per run. An in-process callback
gets the same payloads in the tick the
event fires (Python API only — a scenario
file cannot hold a callable), so scenario
code can page the team directly. Each event
records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and
any synchronous error (`"hook_errors"`),
and the acute-respiratory-distress-syndrome
summary carries the current state
(`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"acute_respiratory_distress_syndrome_active"`,
`"acute_respiratory_distress_syndrome_until"`,
and `"drift"`), the event totals
(`"event_count"`, the full `"events"`
history) and the ward
acute-respiratory-distress-syndrome hook
totals
(`"acute_respiratory_distress_syndrome_hooks"`:
whether any hook is configured, how many
deliveries were invoked, how many failed,
how many retries were spent, and how many
deliveries eventually landed) — in
`GET /acute-respiratory-distress-syndrome`,
every snapshot and WebSocket frame, and
the run summary (`--summary`). The same
retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with backoff
up to `"max_retries"` times, and the event
records `"hook_retries"` and
`"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default,
so a ward with none configured behaves
exactly as before. See
`scenarios/acute-respiratory-distress-syndrome-hooks.json`
for a runnable example: over a seeded
65-tick run bed 0's patient has acute
respiratory distress syndrome from 5 s and
lung-protective ventilation, PEEP, prone
positioning, and treating the underlying
cause settle the acute respiratory distress
syndrome at 60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked and
0 failed against a stub server.

## Hypertensive-emergency hooks

A patient with hypertensive emergency is
the moment a ward most needs the outside
world to hear about it — and the moment
someone needs to start a controlled IV
antihypertensive infusion, arterial-line
monitoring, and treating the underlying
cause, because the patient is
deteriorating now and will keep drifting
until the hypertensive emergency settles,
as blood pressure surges past
autoregulation. A ward that wants the
outside world to hear about that moment —
a dashboard, a pager, the team treating
the hypertensive emergency — configures
hypertensive-emergency hooks, the same
channels as the NEWS2 hooks (webhook
and/or in-process callback), on the same
best-effort, never-fatal terms:

```json
{"hypertensive_emergency_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire.
`hypertensive_emergency_started` fires
once, in the tick a patient develops
hypertensive emergency, with the
hypertensive-emergency window (`"at"`,
`"ends"`, `"duration"`), the beds it
covers — a hypertensive-emergency window
is per-bed, so only the beds the event
targets — and the hypertensive-emergency
config, its drift rates and its recovery
rate, so a hook knows how fast the
patient will drift and recover.
`hypertensive_emergency_ended` fires
once, in the tick a controlled IV
antihypertensive infusion, arterial-line
monitoring, and treating the underlying
cause settle the hypertensive emergency,
with the same window and config. A
patient with hypertensive emergency for
fifty-five ticks fires once, not
fifty-five times, and a second
hypertensive-emergency window fires again
— the start and end are per event, not
per run. An in-process callback gets the
same payloads in the tick the event fires
(Python API only — a scenario file cannot
hold a callable), so scenario code can
page the team directly. Each event
records whether the hook was invoked
(`"hook_invoked"`, False with no hooks)
and any synchronous error
(`"hook_errors"`), and the
hypertensive-emergency summary carries
the current state (`"beds_affected"`,
`"beds_drifting"`, `"max_drift"`, per-bed
`"hypertensive_emergency_active"`,
`"hypertensive_emergency_until"`, and
`"drift"`), the event totals
(`"event_count"`, the full `"events"`
history) and the ward
hypertensive-emergency hook totals
(`"hypertensive_emergency_hooks"`:
whether any hook is configured, how many
deliveries were invoked, how many failed,
how many retries were spent, and how many
deliveries eventually landed) — in
`GET /hypertensive-emergency`, every
snapshot and WebSocket frame, and the run
summary (`--summary`). The same retry
rules as the NEWS2 hooks apply — a failed
webhook POST is retried with backoff up
to `"max_retries"` times, and the event
records `"hook_retries"` and
`"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by
default, so a ward with none configured
behaves exactly as before. See
`scenarios/hypertensive-emergency-hooks.json`
for a runnable example: over a seeded
65-tick run bed 0's patient has
hypertensive emergency from 5 s and a
controlled IV antihypertensive infusion,
arterial-line monitoring, and treating
the underlying cause settle the
hypertensive emergency at 60 s — POSTed
to the configured webhook, with 2 hook
deliveries invoked and 0 failed against a
stub server.

## Neuroleptic-malignant-syndrome hooks

A patient with neuroleptic malignant
syndrome is the moment a ward most needs
the outside world to hear about it — and
the moment someone needs to stop the
dopamine antagonist and start
benzodiazepines, active cooling, and
supportive care, because the patient is
deteriorating now and will keep drifting
until the neuroleptic malignant syndrome
settles, as dopamine blockade sets off
lead-pipe rigidity and autonomic
instability. A ward that wants the
outside world to hear about that moment —
a dashboard, a pager, the team treating
the neuroleptic malignant syndrome —
configures neuroleptic-malignant-syndrome
hooks, the same channels as the NEWS2
hooks (webhook and/or in-process
callback), on the same best-effort,
never-fatal terms:

```json
{"neuroleptic_malignant_syndrome_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire.
`neuroleptic_malignant_syndrome_started`
fires once, in the tick a patient
develops neuroleptic malignant syndrome,
with the neuroleptic-malignant-syndrome
window (`"at"`, `"ends"`, `"duration"`),
the beds it covers — a
neuroleptic-malignant-syndrome window is
per-bed, so only the beds the event
targets — and the
neuroleptic-malignant-syndrome config, its
drift rates and its recovery rate, so a
hook knows how fast the patient will
drift and recover.
`neuroleptic_malignant_syndrome_ended`
fires once, in the tick stopping the
dopamine antagonist, benzodiazepines,
active cooling, and supportive care
settle the neuroleptic malignant
syndrome, with the same window and
config. A patient with neuroleptic
malignant syndrome for fifty-five ticks
fires once, not fifty-five times, and a
second neuroleptic-malignant-syndrome
window fires again — the start and end
are per event, not per run. An
in-process callback gets the same
payloads in the tick the event fires
(Python API only — a scenario file cannot
hold a callable), so scenario code can
page the team directly. Each event
records whether the hook was invoked
(`"hook_invoked"`, False with no hooks)
and any synchronous error
(`"hook_errors"`), and the
neuroleptic-malignant-syndrome summary
carries the current state
(`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"neuroleptic_malignant_syndrome_active"`,
`"neuroleptic_malignant_syndrome_until"`,
and `"drift"`), the event totals
(`"event_count"`, the full `"events"`
history) and the ward
neuroleptic-malignant-syndrome hook
totals
(`"neuroleptic_malignant_syndrome_hooks"`:
whether any hook is configured, how many
deliveries were invoked, how many failed,
how many retries were spent, and how many
deliveries eventually landed) — in
`GET /neuroleptic-malignant-syndrome`,
every snapshot and WebSocket frame, and
the run summary (`--summary`). The same
retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with
backoff up to `"max_retries"` times, and
the event records `"hook_retries"` and
`"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by
default, so a ward with none configured
behaves exactly as before. See
`scenarios/neuroleptic-malignant-syndrome-hooks.json`
for a runnable example: over a seeded
65-tick run bed 0's patient has
neuroleptic malignant syndrome from 5 s
and stopping the dopamine antagonist,
benzodiazepines, active cooling, and
supportive care settle the neuroleptic
malignant syndrome at 60 s — POSTed to
the configured webhook, with 2 hook
deliveries invoked and 0 failed against a
stub server.

## Acute-mesenteric-ischemia hooks

A patient with acute mesenteric
ischemia is the moment a ward most
needs the outside world to hear about
it — and the moment someone needs to
start anticoagulation, IV fluids,
broad-spectrum antibiotics, and urgent
revascularisation, because the patient
is deteriorating now and will keep
drifting until the acute mesenteric
ischemia settles, as a mesenteric
arterial occlusion starves the bowel of
blood. A ward that wants the outside
world to hear about that moment — a
dashboard, a pager, the team treating
the acute mesenteric ischemia —
configures acute-mesenteric-ischemia
hooks, the same channels as the NEWS2
hooks (webhook and/or in-process
callback), on the same best-effort,
never-fatal terms:

```json
{"acute_mesenteric_ischemia_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire.
`acute_mesenteric_ischemia_started`
fires once, in the tick a patient
develops acute mesenteric ischemia,
with the acute-mesenteric-ischemia
window (`"at"`, `"ends"`, `"duration"`),
the beds it covers — an
acute-mesenteric-ischemia window is
per-bed, so only the beds the event
targets — and the
acute-mesenteric-ischemia config, its
drift rates and its recovery rate, so a
hook knows how fast the patient will
drift and recover.
`acute_mesenteric_ischemia_ended`
fires once, in the tick
anticoagulation, IV fluids,
broad-spectrum antibiotics, and urgent
revascularisation restore perfusion and
settle the acute mesenteric ischemia,
with the same window and config. A
patient with acute mesenteric ischemia
for fifty-five ticks fires once, not
fifty-five times, and a second
acute-mesenteric-ischemia window fires
again — the start and end are per
event, not per run. An in-process
callback gets the same payloads in the
tick the event fires (Python API only —
a scenario file cannot hold a callable),
so scenario code can page the team
directly. Each event records whether
the hook was invoked (`"hook_invoked"`,
False with no hooks) and any
synchronous error (`"hook_errors"`), and
the acute-mesenteric-ischemia summary
carries the current state
(`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"acute_mesenteric_ischemia_active"`,
`"acute_mesenteric_ischemia_until"`,
and `"drift"`), the event totals
(`"event_count"`, the full `"events"`
history) and the ward
acute-mesenteric-ischemia hook totals
(`"acute_mesenteric_ischemia_hooks"`:
whether any hook is configured, how
many deliveries were invoked, how many
failed, how many retries were spent,
and how many deliveries eventually
landed) — in
`GET /acute-mesenteric-ischemia`, every
snapshot and WebSocket frame, and the
run summary (`--summary`). The same
retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with
backoff up to `"max_retries"` times, and
the event records `"hook_retries"` and
`"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by
default, so a ward with none configured
behaves exactly as before. See
`scenarios/acute-mesenteric-ischemia-hooks.json`
for a runnable example: over a seeded
65-tick run bed 0's patient has acute
mesenteric ischemia from 5 s and
anticoagulation, IV fluids,
broad-spectrum antibiotics, and urgent
revascularisation restore perfusion and
settle the acute mesenteric ischemia at
60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked
and 0 failed against a stub server.

## Acute-cholangitis hooks

A patient with acute cholangitis
is the moment a ward most
needs the outside world to hear about
it — and the moment someone needs to
start IV fluids, broad-spectrum
antibiotics, and urgent biliary
drainage, because the patient
is deteriorating now and will keep
drifting until the acute cholangitis
settles, as a blocked bile duct traps
infected bile under pressure. A ward
that wants the outside
world to hear about that moment — a
dashboard, a pager, the team treating
the acute cholangitis —
configures acute-cholangitis
hooks, the same channels as the NEWS2
hooks (webhook and/or in-process
callback), on the same best-effort,
never-fatal terms:

```json
{"acute_cholangitis_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire.
`acute_cholangitis_started`
fires once, in the tick a patient
develops acute cholangitis,
with the acute-cholangitis
window (`"at"`, `"ends"`, `"duration"`),
the beds it covers — an
acute-cholangitis window is
per-bed, so only the beds the event
targets — and the
acute-cholangitis config, its
drift rates and its recovery rate, so a
hook knows how fast the patient will
drift and recover.
`acute_cholangitis_ended`
fires once, in the tick
IV fluids,
broad-spectrum antibiotics, and urgent
biliary drainage relieve the
obstruction and
settle the acute cholangitis,
with the same window and config. A
patient with acute cholangitis
for fifty-five ticks fires once, not
fifty-five times, and a second
acute-cholangitis window fires
again — the start and end are per
event, not per run. An in-process
callback gets the same payloads in the
tick the event fires (Python API only —
a scenario file cannot hold a callable),
so scenario code can page the team
directly. Each event records whether
the hook was invoked (`"hook_invoked"`,
False with no hooks) and any
synchronous error (`"hook_errors"`), and
the acute-cholangitis summary
carries the current state
(`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"acute_cholangitis_active"`,
`"acute_cholangitis_until"`,
and `"drift"`), the event totals
(`"event_count"`, the full `"events"`
history) and the ward
acute-cholangitis hook totals
(`"acute_cholangitis_hooks"`:
whether any hook is configured, how
many deliveries were invoked, how many
failed, how many retries were spent,
and how many deliveries eventually
landed) — in
`GET /acute-cholangitis`, every
snapshot and WebSocket frame, and the
run summary (`--summary`). The same
retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with
backoff up to `"max_retries"` times, and
the event records `"hook_retries"` and
`"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by
default, so a ward with none configured
behaves exactly as before. See
`scenarios/acute-cholangitis-hooks.json`
for a runnable example: over a seeded
65-tick run bed 0's patient has acute
cholangitis from 5 s and IV fluids,
broad-spectrum antibiotics, and urgent
biliary drainage relieve the
obstruction and settle the acute
cholangitis at
60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked
and 0 failed against a stub server.

## Hemolytic-transfusion-reaction hooks

A patient with a hemolytic transfusion
reaction is the moment a ward most needs
the outside world to hear about it — and
the moment someone needs to stop the
transfusion and start IV fluids and
supportive care, because the patient is
deteriorating now and will keep drifting
until the hemolytic transfusion reaction
settles, as an incompatible transfusion
destroys transfused red cells. A ward
that wants the outside
world to hear about that moment — a
dashboard, a pager, the team treating
the hemolytic transfusion reaction —
configures hemolytic-transfusion-reaction
hooks, the same channels as the NEWS2
hooks (webhook and/or in-process
callback), on the same best-effort,
never-fatal terms:

```json
{"hemolytic_transfusion_reaction_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire.
`hemolytic_transfusion_reaction_started`
fires once, in the tick a patient
develops a hemolytic transfusion
reaction,
with the hemolytic-transfusion-reaction
window (`"at"`, `"ends"`, `"duration"`),
the beds it covers — a
hemolytic-transfusion-reaction window is
per-bed, so only the beds the event
targets — and the
hemolytic-transfusion-reaction config, its
drift rates and its recovery rate, so a
hook knows how fast the patient will
drift and recover.
`hemolytic_transfusion_reaction_ended`
fires once, in the tick
stopping the transfusion, IV fluids, and
supportive care halt the hemolysis and
settle the hemolytic transfusion
reaction,
with the same window and config. A patient with a hemolytic transfusion
reaction for fifty-five ticks fires
once, not fifty-five times, and a second
hemolytic-transfusion-reaction window fires
again — the start and end are per
event, not per run. An in-process
callback gets the same payloads in the
tick the event fires (Python API only —
a scenario file cannot hold a callable),
so scenario code can page the team
directly. Each event records whether
the hook was invoked (`"hook_invoked"`,
False with no hooks) and any
synchronous error (`"hook_errors"`), and
the hemolytic-transfusion-reaction summary
carries the current state
(`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"hemolytic_transfusion_reaction_active"`,
`"hemolytic_transfusion_reaction_until"`,
and `"drift"`), the event totals
(`"event_count"`, the full `"events"`
history) and the ward
hemolytic-transfusion-reaction hook totals
(`"hemolytic_transfusion_reaction_hooks"`:
whether any hook is configured, how
many deliveries were invoked, how many
failed, how many retries were spent,
and how many deliveries eventually
landed) — in
`GET /hemolytic-transfusion-reaction`, every
snapshot and WebSocket frame, and the
run summary (`--summary`). The same
retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with
backoff up to `"max_retries"` times, and
the event records `"hook_retries"` and
`"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by
default, so a ward with none configured
behaves exactly as before. See
`scenarios/hemolytic-transfusion-reaction-hooks.json`
for a runnable example: over a seeded
65-tick run bed 0's patient has a
hemolytic transfusion reaction from 5 s
and stopping the transfusion, IV fluids,
and supportive care halt the hemolysis
and settle the hemolytic transfusion
reaction at 60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked
and 0 failed against a stub server.

## Acute-kidney-injury hooks

A patient with acute kidney injury is the moment a
ward most needs the outside world to hear about it —
and the moment someone needs to start fluids, stop
nephrotoxic drugs, and treat the cause, because the
patient is deteriorating now and will keep drifting
until the acute kidney injury settles, as failing
kidneys stop clearing fluid, acid, and potassium. A
ward that wants the outside world to hear about that
moment — a dashboard, a pager, the team treating the
acute kidney injury — configures acute-kidney-injury
hooks, the same channels as the NEWS2 hooks (webhook
and/or in-process callback), on the same best-effort,
never-fatal terms:

```json
{"acute_kidney_injury_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `acute_kidney_injury_started` fires
once, in the tick a patient develops acute kidney
injury, with the acute-kidney-injury window (`"at"`,
`"ends"`, `"duration"`), the beds it covers — an
acute-kidney-injury window is per-bed, so only the
beds the event targets — and the acute-kidney-injury
config, its drift rates and its recovery rate, so a
hook knows how fast the patient will drift and
recover. `acute_kidney_injury_ended` fires once, in
the tick fluids, stopping nephrotoxic drugs, and
treating the cause settle the acute kidney injury,
with the same window and config. A patient with acute
kidney injury for fifty-five ticks fires once, not
fifty-five times, and a second acute-kidney-injury
window fires again — the start and end are per event,
not per run. An in-process callback gets the same
payloads in the tick the event fires (Python API
only — a scenario file cannot hold a callable), so
scenario code can page the team directly. Each event
records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the
acute-kidney-injury summary carries the current state
(`"beds_affected"`, `"beds_drifting"`, `"max_drift"`,
per-bed `"acute_kidney_injury_active"`,
`"acute_kidney_injury_until"`, and `"drift"`), the
event totals (`"event_count"`, the full `"events"`
history) and the ward acute-kidney-injury hook totals
(`"acute_kidney_injury_hooks"`: whether any hook is
configured, how many deliveries were invoked, how
many failed, how many retries were spent, and how
many deliveries eventually landed) — in
`GET /acute-kidney-injury`, every snapshot and
WebSocket frame, and the run summary (`--summary`).
The same retry rules as the NEWS2 hooks apply — a
failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward
with none configured behaves exactly as before. See
`scenarios/acute-kidney-injury-hooks.json` for a
runnable example: over a seeded 65-tick run bed 0's
patient has acute kidney injury from 5 s and fluids,
stopping nephrotoxic drugs, and treating the cause
settle the acute kidney injury at 60 s — POSTed to the
configured webhook, with 2 hook deliveries invoked
and 0 failed against a stub server.

## Bowel-obstruction hooks

A patient with a bowel obstruction is the moment a
ward most needs the outside world to hear about it —
and the moment someone needs to start nasogastric
decompression and IV fluids and call surgery,
because the patient is deteriorating now and will
keep drifting until the bowel obstruction settles,
as a blocked bowel traps fluid and gas and vomiting
and third-space losses drain the circulation. A ward
that wants the outside world to hear about that
moment — a dashboard, a pager, the team treating the
bowel obstruction — configures bowel- obstruction
hooks, the same channels as the NEWS2 hooks (webhook
and/or in-process callback), on the same best-
effort, never-fatal terms:

```json
{"bowel_obstruction_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `bowel_obstruction_started` fires
once, in the tick a patient develops a bowel
obstruction, with the bowel-obstruction window
(`"at"`, `"ends"`, `"duration"`), the beds it covers
— a bowel-obstruction window is per-bed, so only the
beds the event targets — and the bowel-obstruction
config, its drift rates and its recovery rate, so a
hook knows how fast the patient will drift and
recover. `bowel_obstruction_ended` fires once, in
the tick nasogastric decompression, IV fluids, and
surgery settle the bowel obstruction, with the same
window and config. A patient with a bowel
obstruction for fifty- five ticks fires once, not
fifty-five times, and a second bowel-obstruction
window fires again — the start and end are per
event, not per run. An in-process callback gets the
same payloads in the tick the event fires (Python
API only — a scenario file cannot hold a callable),
so scenario code can page the team directly. Each
event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the bowel-
obstruction summary carries the current state
(`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed `"bowel_obstruction_active"`,
`"bowel_obstruction_until"`, and `"drift"`), the
event totals (`"event_count"`, the full `"events"`
history) and the ward bowel-obstruction- hook totals
(`"bowel_obstruction_hooks"`: whether any hook is
configured, how many deliveries were invoked, how
many failed, how many retries were spent, and how
many deliveries eventually landed) — in `GET /bowel-
obstruction`, every snapshot and WebSocket frame,
and the run summary (`--summary`). The same retry
rules as the NEWS2 hooks apply — a failed webhook
POST is retried with backoff up to `"max_retries"`
times, and the event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/bowel-obstruction-hooks.json` for a
runnable example: over a seeded 65-tick run bed 0's
patient has a bowel obstruction from 5 s and
nasogastric decompression, IV fluids, and surgery
settle the bowel obstruction at 60 s — POSTed to the
configured webhook, with 2 hook deliveries invoked
and 0 failed against a stub server.
## Alcohol-withdrawal hooks

A patient in alcohol withdrawal
is the moment a ward most needs the outside world
to hear about it — and the moment someone needs to
start benzodiazepines and supportive
care, because the patient is deteriorating now
and will keep drifting until the alcohol withdrawal
settles, as abrupt abstinence unleashes a
sympathetic surge. A ward that wants the
outside world to hear about that moment — a
dashboard, a pager, the team treating the alcohol
withdrawal — configures alcohol-withdrawal hooks,
the same channels as the NEWS2 hooks (webhook
and/or in-process callback), on the same
best-effort, never-fatal terms:

```json
{"alcohol_withdrawal_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `alcohol_withdrawal_started`
fires once, in the tick a patient goes
into alcohol withdrawal, with the
alcohol-withdrawal window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — an
alcohol-withdrawal window is per-bed, so
only the beds the event targets — and the
alcohol-withdrawal config, its drift rates
and its recovery rate, so a hook knows how fast
the patient will drift and recover.
`alcohol_withdrawal_ended` fires once, in
the tick benzodiazepines and supportive
care settle the alcohol withdrawal, with the
same window and config. A patient in alcohol
withdrawal for fifty-five ticks fires once, not
fifty-five times, and a second alcohol-withdrawal
window fires again — the start and end are per
event, not per run. An in-process callback gets
the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a
callable), so scenario code can page the team
directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks)
and any synchronous error (`"hook_errors"`), and
the alcohol-withdrawal summary carries the
current state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"alcohol_withdrawal_active"`,
`"alcohol_withdrawal_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
alcohol-withdrawal-hook totals
(`"alcohol_withdrawal_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /alcohol-withdrawal`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/alcohol-withdrawal-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's patient is in alcohol withdrawal from 5 s
and benzodiazepines and supportive care
settle the alcohol withdrawal at 60 s —
POSTed to the configured webhook, with 2 hook
deliveries invoked and 0 failed against a stub
server.

## Acute-heart-failure hooks

A patient in acute heart failure
is the moment a ward most needs the outside world
to hear about it — and the moment someone needs to
start diuretics, vasodilators, and
oxygen, because the patient is deteriorating now
and will keep drifting until the acute heart failure
settles, as a failing left ventricle floods the
lungs with pulmonary oedema. A ward that wants the
outside world to hear about that moment — a
dashboard, a pager, the team treating the acute heart
failure — configures acute-heart-failure hooks,
the same channels as the NEWS2 hooks (webhook
and/or in-process callback), on the same
best-effort, never-fatal terms:

```json
{"acute_heart_failure_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `acute_heart_failure_started`
fires once, in the tick a patient goes
into acute heart failure, with the
acute-heart-failure window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — an
acute-heart-failure window is per-bed, so
only the beds the event targets — and the
acute-heart-failure config, its drift rates
and its recovery rate, so a hook knows how fast
the patient will drift and recover.
`acute_heart_failure_ended` fires once, in
the tick diuretics, vasodilators, and
oxygen settle the acute heart failure, with the
same window and config. A patient in acute heart
failure for fifty-five ticks fires once, not
fifty-five times, and a second acute-heart-failure
window fires again — the start and end are per
event, not per run. An in-process callback gets
the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a
callable), so scenario code can page the team
directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks)
and any synchronous error (`"hook_errors"`), and
the acute-heart-failure summary carries the
current state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"acute_heart_failure_active"`,
`"acute_heart_failure_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
acute-heart-failure-hook totals
(`"acute_heart_failure_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /acute-heart-failure`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/acute-heart-failure-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's patient is in acute heart failure from 5 s
and diuretics, vasodilators, and
oxygen settle the acute heart failure at 60 s —
POSTed to the configured webhook, with 2 hook
deliveries invoked and 0 failed against a stub
server.

## COPD-exacerbation hooks

A patient having a COPD exacerbation
is the moment a ward most needs the outside world
to hear about it — and the moment someone needs to
start bronchodilators, steroids, and controlled
oxygen, because the patient is deteriorating now
and will keep drifting until the COPD exacerbation
settles, as inflamed, narrowed airways and air
trapping worsen ventilation. A ward that wants the
outside world to hear about that moment — a
dashboard, a pager, the team treating the COPD
exacerbation — configures COPD-exacerbation hooks,
the same channels as the NEWS2 hooks (webhook
and/or in-process callback), on the same
best-effort, never-fatal terms:

```json
{"copd_exacerbation_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `copd_exacerbation_started`
fires once, in the tick a patient starts
having a COPD exacerbation, with the
COPD-exacerbation window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — a
COPD-exacerbation window is per-bed, so
only the beds the event targets — and the
COPD-exacerbation config, its drift rates
and its recovery rate, so a hook knows how fast
the patient will drift and recover.
`copd_exacerbation_ended` fires once, in
the tick bronchodilators, steroids, and controlled
oxygen settle the COPD exacerbation, with the
same window and config. A patient with a COPD
exacerbation for fifty-five ticks fires once, not
fifty-five times, and a second COPD-exacerbation
window fires again — the start and end are per
event, not per run. An in-process callback gets
the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a
callable), so scenario code can page the team
directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks)
and any synchronous error (`"hook_errors"`), and
the COPD-exacerbation summary carries the
current state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"copd_exacerbation_active"`,
`"copd_exacerbation_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
COPD-exacerbation-hook totals
(`"copd_exacerbation_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /copd-exacerbation`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/copd-exacerbation-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's patient has a COPD exacerbation from 5 s
and bronchodilators, steroids, and controlled
oxygen settle the COPD exacerbation at 60 s —
POSTed to the configured webhook, with 2 hook
deliveries invoked and 0 failed against a stub
server.

## Acute-diverticulitis hooks

A patient developing acute diverticulitis
is the moment a ward most needs the outside world
to hear about it — and the moment someone needs to
start antibiotics, fluids and bowel rest, because
the patient is deteriorating now and will keep
drifting until the diverticulitis settles, as infected
colonic diverticula inflame the bowel wall
and the systemic inflammation builds. A ward that wants the outside
world to hear about that moment — a dashboard, a
pager, the team treating the diverticulitis —
configures acute-diverticulitis hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"acute_diverticulitis_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `acute_diverticulitis_started`
fires once, in the tick a patient starts
developing acute diverticulitis, with the
acute-diverticulitis window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — an
acute-diverticulitis window is per-bed, so
only the beds the event targets — and the
acute-diverticulitis config, its drift rates
and its recovery rate, so a hook knows how fast
the patient will drift and recover.
`acute_diverticulitis_ended` fires once, in
the tick antibiotics, fluids and bowel rest
settle the diverticulitis, with the same window
and config. A patient with diverticulitis for
fifty-five ticks fires once, not fifty-five
times, and a second acute-diverticulitis
window fires again — the start and end are per
event, not per run. An in-process callback gets
the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a
callable), so scenario code can page the team
directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks)
and any synchronous error (`"hook_errors"`), and
the acute-diverticulitis summary carries the
current state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"acute_diverticulitis_active"`,
`"acute_diverticulitis_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
acute-diverticulitis-hook totals
(`"acute_diverticulitis_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /acute-diverticulitis`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/acute-diverticulitis-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's patient develops diverticulitis from 5 s and
antibiotics, fluids and bowel rest settle the
diverticulitis at 60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked and 0
failed against a stub server.

## Acute-appendicitis hooks

A patient developing acute appendicitis
is the moment a ward most needs the outside world
to hear about it — and the moment someone needs to
start antibiotics, fluids and surgical care, because
the patient is deteriorating now and will keep
drifting until the appendicitis settles, as a
blocked appendiceal lumen inflames the appendix
and the systemic inflammation builds. A ward that wants the outside
world to hear about that moment — a dashboard, a
pager, the team treating the appendicitis —
configures acute-appendicitis hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"acute_appendicitis_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `acute_appendicitis_started`
fires once, in the tick a patient starts
developing acute appendicitis, with the
acute-appendicitis window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — an
acute-appendicitis window is per-bed, so
only the beds the event targets — and the
acute-appendicitis config, its drift rates
and its recovery rate, so a hook knows how fast
the patient will drift and recover.
`acute_appendicitis_ended` fires once, in
the tick antibiotics, fluids and surgical care
settle the appendicitis, with the same window
and config. A patient with appendicitis for
fifty-five ticks fires once, not fifty-five
times, and a second acute-appendicitis
window fires again — the start and end are per
event, not per run. An in-process callback gets
the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a
callable), so scenario code can page the team
directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks)
and any synchronous error (`"hook_errors"`), and
the acute-appendicitis summary carries the
current state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"acute_appendicitis_active"`,
`"acute_appendicitis_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
acute-appendicitis-hook totals
(`"acute_appendicitis_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /acute-appendicitis`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/acute-appendicitis-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's patient develops appendicitis from 5 s and
antibiotics, fluids and surgical care settle the
appendicitis at 60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked and 0
failed against a stub server.

## Acute-cholecystitis hooks

A patient developing acute cholecystitis
is the moment a ward most needs the outside world
to hear about it — and the moment someone needs to
start antibiotics, fluids and supportive care, because
the patient is deteriorating now and will keep
drifting until the cholecystitis settles, as an
obstructed cystic duct inflames the gallbladder
and the systemic inflammation builds. A ward that wants the outside
world to hear about that moment — a dashboard, a
pager, the team treating the cholecystitis —
configures acute-cholecystitis hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"acute_cholecystitis_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `acute_cholecystitis_started`
fires once, in the tick a patient starts
developing acute cholecystitis, with the
acute-cholecystitis window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — an
acute-cholecystitis window is per-bed, so
only the beds the event targets — and the
acute-cholecystitis config, its drift rates
and its recovery rate, so a hook knows how fast
the patient will drift and recover.
`acute_cholecystitis_ended` fires once, in
the tick antibiotics, fluids and supportive care
settle the cholecystitis, with the same window
and config. A patient with cholecystitis for
fifty-five ticks fires once, not fifty-five
times, and a second acute-cholecystitis
window fires again — the start and end are per
event, not per run. An in-process callback gets
the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a
callable), so scenario code can page the team
directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks)
and any synchronous error (`"hook_errors"`), and
the acute-cholecystitis summary carries the
current state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"acute_cholecystitis_active"`,
`"acute_cholecystitis_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
acute-cholecystitis-hook totals
(`"acute_cholecystitis_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /acute-cholecystitis`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/acute-cholecystitis-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's patient develops cholecystitis from 5 s and
antibiotics, fluids and supportive care settle the
cholecystitis at 60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked and 0
failed against a stub server.

## Acute-pancreatitis hooks

A patient developing acute pancreatitis
is the moment a ward most needs the outside world
to hear about it — and the moment someone needs to
start fluids, analgesia and supportive care, because
the patient is deteriorating now and will keep
drifting until the pancreatitis settles, as
pancreatic enzymes inflame the pancreas and the
systemic inflammation builds. A ward that wants the outside
world to hear about that moment — a dashboard, a
pager, the team treating the pancreatitis —
configures acute-pancreatitis hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"acute_pancreatitis_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `acute_pancreatitis_started`
fires once, in the tick a patient starts
developing acute pancreatitis, with the
acute-pancreatitis window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — an
acute-pancreatitis window is per-bed, so
only the beds the event targets — and the
acute-pancreatitis config, its drift rates
and its recovery rate, so a hook knows how fast
the patient will drift and recover.
`acute_pancreatitis_ended` fires once, in
the tick fluids, analgesia and supportive care
settle the pancreatitis, with the same window
and config. A patient with pancreatitis for
fifty-five ticks fires once, not fifty-five
times, and a second acute-pancreatitis
window fires again — the start and end are per
event, not per run. An in-process callback gets
the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a
callable), so scenario code can page the team
directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks)
and any synchronous error (`"hook_errors"`), and
the acute-pancreatitis summary carries the
current state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"acute_pancreatitis_active"`,
`"acute_pancreatitis_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
acute-pancreatitis-hook totals
(`"acute_pancreatitis_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /acute-pancreatitis`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/acute-pancreatitis-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's patient develops pancreatitis from 5 s and
fluids, analgesia and supportive care settle the
pancreatitis at 60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked and 0
failed against a stub server.

## Bacterial-meningitis hooks

A patient developing bacterial meningitis
is the moment a ward most needs the outside world
to hear about it — and the moment someone needs to
start antibiotics and supportive care, because
the patient is deteriorating now and will keep
drifting until the meningitis settles, as bacteria
inflame the meninges and the infection spills
toward sepsis. A ward that wants the outside
world to hear about that moment — a dashboard, a
pager, the team treating the meningitis —
configures bacterial-meningitis hooks, the same
channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort,
never-fatal terms:

```json
{"bacterial_meningitis_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `bacterial_meningitis_started`
fires once, in the tick a patient starts
developing bacterial meningitis, with the
bacterial-meningitis window (`"at"`, `"ends"`,
`"duration"`), the beds it covers — a
bacterial-meningitis window is per-bed, so
only the beds the event targets — and the
bacterial-meningitis config, its drift rates
and its recovery rate, so a hook knows how fast
the patient will drift and recover.
`bacterial_meningitis_ended` fires once, in
the tick antibiotics and supportive care
settle the meningitis, with the same window
and config. A patient with meningitis for
fifty-five ticks fires once, not fifty-five
times, and a second bacterial-meningitis
window fires again — the start and end are per
event, not per run. An in-process callback gets
the same payloads in the tick the event fires
(Python API only — a scenario file cannot hold a
callable), so scenario code can page the team
directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks)
and any synchronous error (`"hook_errors"`), and
the bacterial-meningitis summary carries the
current state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed
`"bacterial_meningitis_active"`,
`"bacterial_meningitis_until"`, and `"drift"`),
the event totals (`"event_count"`, the full
`"events"` history) and the ward
bacterial-meningitis-hook totals
(`"bacterial_meningitis_hooks"`: whether any
hook is configured, how many deliveries were
invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed)
— in `GET /bacterial-meningitis`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2
hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and
`"hook_final_status"` alongside `"hook_invoked"`.
Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/bacterial-meningitis-hooks.json`
for a runnable example: over a seeded 65-tick run
bed 0's patient develops meningitis from 5 s and
antibiotics and supportive care settle the
meningitis at 60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked and 0
failed against a stub server.

## Hyperkalemia hooks

A patient's serum potassium climbing is the moment
a ward most needs the outside world to hear about
it — and the moment someone needs to treat the
potassium, because the patient's cardiac
conduction is slowing now and will keep drifting
until they do. A ward that wants the outside world
to hear about that moment — a dashboard, a pager,
the team treating the potassium — configures
hyperkalemia hooks, the same channels as the NEWS2
hooks (webhook and/or in-process callback), on the
same best-effort, never-fatal terms:

```json
{"hyperkalemia_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `hyperkalemia_started` fires
once, in the tick a patient's serum potassium
climbs, with the hyperkalemia window (`"at"`,
`"ends"`, `"duration"`), the beds it covers — a
hyperkalemia window is per-bed, so only the beds
the event targets — and the hyperkalemia config,
its drift rates and its recovery rate, so a hook
knows how fast the patient will drift and recover.
`hyperkalemia_ended` fires once, in the tick
potassium is treated, with the same window and
config. A patient hyperkalemic for fifty-five
ticks fires once, not fifty-five times, and a
second hyperkalemia window fires again — the start
and end are per event, not per run. An in-process
callback gets the same payloads in the tick the
event fires (Python API only — a scenario file
cannot hold a callable), so scenario code can page
the team directly. Each event records whether the
hook was invoked (`"hook_invoked"`, False with no
hooks) and any synchronous error
(`"hook_errors"`), and the hyperkalemia summary
carries the current state (`"beds_affected"`,
`"beds_drifting"`, `"max_drift"`, per-bed
`"hyperkalemia_active"`, `"hyperkalemia_until"`,
and `"drift"`), the event totals
(`"event_count"`, the full `"events"` history) and
the ward hyperkalemia-hook totals
(`"hyperkalemia_hooks"`: whether any hook is
configured, how many deliveries were invoked, how
many failed, how many retries were spent, and how
many deliveries eventually landed) — in
`GET /hyperkalemia`, every snapshot and WebSocket
frame, and the run summary (`--summary`). The same
retry rules as the NEWS2 hooks apply — a failed
webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"`
alongside `"hook_invoked"`. Hooks are off by
default, so a ward with none configured behaves
exactly as before. See
`scenarios/hyperkalemia-hooks.json` for a runnable
example: over a seeded 65-tick run bed 0's
potassium climb starts at 5 s and potassium is
treated at 60 s — POSTed to the configured
webhook, with 2 hook deliveries invoked and 0
failed against a stub server.

## Sepsis hooks

A patient going septic is the moment a ward most needs the
outside world to hear about it — and the moment the sepsis
team needs to be paged, because the patient is deteriorating
now and will keep drifting until the deterioration ends. A
ward that wants the outside world to hear about that moment
— a dashboard, a pager, the sepsis team — configures sepsis
hooks, the same channels as the NEWS2 hooks (webhook and/or
in-process callback), on the same best-effort, never-fatal
terms:

```json
{"sepsis_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `sepsis_started` fires once, in the tick
a patient's infection takes hold, with the sepsis window
(`"at"`, `"ends"`, `"duration"`), the beds it covers — a
sepsis window is per-bed, so only the beds the event
targets — and the sepsis config, its drift rates and its
recovery rate, so a hook knows how fast the septic patient
will drift and recover. `sepsis_ended` fires once, in the
tick the patient stabilises, with the same window and
config. A patient deteriorating for fifty-five ticks fires
once, not fifty-five times, and a second sepsis window
fires again — the start and end are per event, not per run.
An in-process callback gets the same payloads in the tick
the event fires (Python API only — a scenario file cannot
hold a callable), so scenario code can page the sepsis team
directly. Each event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any synchronous
error (`"hook_errors"`), and the sepsis summary carries the
current state (`"beds_affected"`, `"beds_drifting"`,
`"max_drift"`, per-bed `"sepsis_active"`,
`"sepsis_until"`, and `"drift"`), the event totals
(`"event_count"`, the full `"events"` history) and the ward
sepsis-hook totals (`"sepsis_hooks"`: whether any hook is
configured, how many deliveries were invoked, how many
failed, how many retries were spent, and how many
deliveries eventually landed) — in `GET /sepsis`, every
snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2 hooks
apply — a failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward with
none configured behaves exactly as before. See
`scenarios/sepsis-hooks.json` for a runnable example: over
a seeded 65-tick run bed 0's infection takes hold at 5 s
and the patient stabilises at 60 s — POSTed to the
configured webhook, with 2 hook deliveries invoked and 0
failed against a stub server.

## Lab-result delay

A `lab_delay` chaos event makes the lab run slow for a window —
a backed-up analyser, a porter queue, a lost sample — so a
result due inside the window lands late instead of on time:

```json
{"type": "lab_delay", "bed": 0, "at": 5, "duration": 60,
 "lab": {"name": "bloods", "delay_s": 120}}
```

Each patient can have lab results they are waiting on, set per
patient in the scenario — `"labs": [{"name": "bloods",
"due_at": 30}]` — the test or panel the result is for, and the
elapsed seconds it is expected. A result lands at its due time
unless a delay event covers it: a result due inside the event's
window lands `delay_s` seconds late, once per event — a long
window does not keep pushing the same result out tick after
tick — and overlapping events for the same result add up. The
delay is applied on the first tick of the event, to every result
due inside its window, so a result due late in the window is
pushed out as soon as the event starts, not when its due time
arrives — the pushed landing time is visible in the summary
from the start of the window. A result due outside the window
lands on time, a result that has already landed cannot be
delayed, and a bed with no result of that name ordered is
untouched. While a result is past its due time and still not
back, the bed raises a `lab_overdue` alarm, which clears the
tick the result lands. A result still pending is an outstanding
order: the patient is not discharge-ready until every result is
back — a ward does not send a patient home while their bloods
are still in the lab — so a late result holds the discharge,
and the overdue alarm restarting the stability clock when it
clears holds it a little longer. The lab is a property of the
patient, not the monitor: the result lands whether or not the
monitor is online — the lab does not care if the bedside
monitor is dark — but the overdue alarm only shows in a reading
the monitor actually emits. A new admission starts waiting on
no results unless the scenario orders some for them. Every
reading carries its bed's pending results (`"labs_pending"`),
every snapshot carries a `"lab_delay"` object with the per-bed
lab state — every ordered result, when it was due, when it is
now expected to land, when it landed, how much it has been
delayed, and when its overdue alarm raised and cleared — and
ward totals (how many beds are waiting, how many have a result
past due, how many results have landed, been delayed, and gone
overdue), served on its own by `GET /lab-delay` and carried in
every WebSocket frame, and the run summary (`--summary`)
reports the same totals from the last tick. See
`scenarios/lab-delay.json` for a runnable example: over a
seeded 160-tick run bed 0's bloods due at 30 land 120 s late
at 150, overdue from 30 to 150, and the bed flags ready at 155
once its vitals have been quiet for 5 s after the alarm
cleared, while bed 1's bloods land on time at 30 and it flags
ready then.

## Lab-delay hooks

A lab running slow is the moment a ward most needs the
outside world to hear about it — the results the ward is
waiting on are going to be late, the patients waiting on them
cannot be discharged until they land, and the discharge
planner will hold beds it thought were freeing up — so the
hook makes sure something outside the ward hears about it. A
ward that wants the outside world to hear about that moment
— a dashboard, a pager, a discharge planner — configures
lab-delay hooks, the same channels as the NEWS2 hooks
(webhook and/or in-process callback), on the same best-effort,
never-fatal terms:

```json
{"lab_delay_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `lab_delay_started` fires once, in the
tick the lab starts running slow, with the delay window
(`"at"`, `"ends"`, `"duration"`), the beds it targets, and
the delay's lab config — the result name and how many
seconds late it lands. `lab_delay_ended` fires once, in the
tick the lab is back to normal, with the same window. A lab
that stays slow for sixty ticks fires once, not sixty times,
and a second slow lab fires again — the start and end are
per event, not per run. An in-process callback gets the same
payloads in the tick the event fires (Python API only — a
scenario file cannot hold a callable), so scenario code can
log or escalate on the lab running slow directly. Each event
records whether the hook was invoked (`"hook_invoked"`,
False with no hooks) and any synchronous error
(`"hook_errors"`), and the lab-delay summary carries the
event totals (`"event_count"`, the full `"events"` history)
and the ward lab-delay-hook totals (`"lab_delay_hooks"`:
whether any hook is configured, how many deliveries were
invoked, how many failed, how many retries were spent, and
how many deliveries eventually landed) — in `GET /lab-delay`,
every snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the NEWS2 hooks apply
— a failed webhook POST is retried with backoff up to
`"max_retries"` times, and the event records `"hook_retries"`
and `"hook_final_status"` alongside `"hook_invoked"`. Hooks
are off by default, so a ward with none configured behaves
exactly as before. See `scenarios/lab-delay-hooks.json` for
a runnable example: over a seeded 70-tick run the same ward
as `lab-delay.json` runs slow from 5 s and is back to normal
at 65 s — POSTed to the configured webhook, with 2 hook
deliveries invoked and 0 failed against a stub server.

## Lab-overdue hooks

A result going overdue is the moment a ward most needs the
outside world to hear about it — the result the ward is
waiting on is already late, the patient waiting on it cannot
be discharged until it lands, and the discharge planner is
holding a bed it thought was freeing up — so the hook makes
sure something outside the ward hears about it. A ward that
wants the outside world to hear about that moment — a
dashboard, a pager, a discharge planner — configures
lab-overdue hooks, the same channels as the NEWS2 hooks
(webhook and/or in-process callback), on the same best-effort,
never-fatal terms:

```json
{"lab_overdue_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `lab_overdue_started` fires once, in the
tick a result goes past its due time and is still not back,
with the bed, the result name, when it was due, when it is
now expected to land, and how much it has been delayed.
`lab_overdue_ended` fires once, in the tick the result lands
after being overdue, with the same result — plus when it
landed and when its overdue alarm raised and cleared. A
result that stays overdue for a hundred and twenty ticks
fires once, not a hundred and twenty times, and a second
result going overdue fires again — the start and end are
per result, not per run. An in-process callback gets the
same payloads in the tick the event fires (Python API only
— a scenario file cannot hold a callable), so scenario code
can log or escalate on a result going overdue directly.
Each event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any synchronous
error (`"hook_errors"`), and the lab-delay summary carries
the event totals (`"lab_overdue_event_count"`, the full
`"lab_overdue_events"` history) and the ward lab-overdue-hook
totals (`"lab_overdue_hooks"`: whether any hook is
configured, how many deliveries were invoked, how many
failed, how many retries were spent, and how many deliveries
eventually landed) — in `GET /lab-delay`, every snapshot and
WebSocket frame, and the run summary (`--summary`). The same
retry rules as the NEWS2 hooks apply — a failed webhook POST
is retried with backoff up to `"max_retries"` times, and the
event records `"hook_retries"` and `"hook_final_status"`
alongside `"hook_invoked"`. Hooks are off by default, so a
ward with none configured behaves exactly as before. See
`scenarios/lab-overdue-hooks.json` for a runnable example:
over a seeded 160-tick run the same ward as
`lab-delay-hooks.json` goes overdue at 30 s and lands 120 s
late at 150 s — POSTed to the configured webhook, with 2 hook
deliveries invoked and 0 failed against a stub server.

## Medication-stockout hooks

A medication stockout is the moment a ward most needs the outside
world to hear about it — the pharmacy is out of a drug, the
patients on it are about to miss doses and drift off it, and the
doses they miss will not be given until the stock returns — so
the hook makes sure something outside the ward hears about it. A
ward that wants the outside world to hear about that moment — a
dashboard, a pager, a pharmacist — configures
medication-stockout hooks, the same channels as the NEWS2 hooks
(webhook and/or in-process callback), on the same best-effort,
never-fatal terms:

```json
{"medication_stockout_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `medication_stockout_started` fires once, in the
tick the pharmacy runs out, with the stockout window (`"at"`,
`"ends"`, `"duration"`), the beds it targets, and the stockout's
medication config — the drug, its drift rates, and its recovery
rate. `medication_stockout_ended` fires once, in the tick the
stock returns, with the same window. A stockout that lasts fifty
ticks fires once, not fifty times, and a second stockout fires
again — the start and end are per event, not per run. An
in-process callback gets the same payloads in the tick the event
fires (Python API only — a scenario file cannot hold a
callable), so scenario code can log or escalate on the stock
running out directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the medication-stockout
summary carries the event totals (`"event_count"`, the full
`"events"` history) and the ward medication-stockout-hook totals
(`"medication_stockout_hooks"`: whether any hook is configured,
how many deliveries were invoked, how many failed, how many
retries were spent, and how many deliveries eventually landed)
— in `GET /medication-stockout`, every snapshot and WebSocket
frame, and the run summary (`--summary`). The same retry rules
as the NEWS2 hooks apply — a failed webhook POST is retried
with backoff up to `"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/medication-stockout-hooks.json` for a runnable
example: over a seeded 130-tick run the same ward as
`medication-stockout.json` runs out of metoprolol at 5 s and the
stock returns at 60 s — POSTed to the configured webhook, with
2 hook deliveries invoked and 0 failed against a stub server.

## Power-outage hooks

A power outage is the moment a ward most needs the outside
world to hear about it — the mains has failed, the monitors are
on borrowed battery time, and the ward is about to go blind —
so the hook makes sure something outside the ward hears about
it. A ward that wants the outside world to hear about that
moment — a dashboard, a pager, an escalation policy —
configures power-outage hooks, the same channels as the NEWS2
hooks (webhook and/or in-process callback), on the same
best-effort, never-fatal terms:

```json
{"power_outage_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `power_outage_started` fires once, in the
tick the mains fails, with the outage window (`"at"`,
`"ends"`, `"duration"`), the beds it targets, and the outage's
battery and reboot times. `power_outage_ended` fires once, in
the tick the mains returns, with the same window. A ward that
stays dark for twenty ticks fires once, not twenty times, and
a second outage fires again — the start and end are per event,
not per run. An in-process callback gets the same payloads in
the tick the event fires (Python API only — a scenario file
cannot hold a callable), so scenario code can log or escalate
on the mains failing directly. Each event records whether the
hook was invoked (`"hook_invoked"`, False with no hooks) and
any synchronous error (`"hook_errors"`), and the power-outage
summary carries the event totals (`"event_count"`, the full
`"events"` history) and the ward power-outage-hook totals
(`"power_outage_hooks"`: whether any hook is configured, how
many deliveries were invoked, how many failed, how many
retries were spent, and how many deliveries eventually landed)
— in `GET /power-outage`, every snapshot and WebSocket frame,
and the run summary (`--summary`). The same retry rules as the
NEWS2 hooks apply — a failed webhook POST is retried with
backoff up to `"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/power-outage-hooks.json` for a runnable example:
over a seeded 70-tick run the same ward as
`power-outage.json` loses its mains at 5 s and gets it back at
35 s — POSTed to the configured webhook, with 2 hook
deliveries invoked and 0 failed against a stub server.

## Sensor-drift hooks

A sensor starting to drift is the moment a ward most needs the
outside world to hear about it — the readings are about to creep
away from the patient's true vitals, and the NEWS2 score will
climb one point at a time instead of jumping — so the hook makes
sure something outside the ward hears about it before the drift
has done its worst. A ward that wants the outside world to hear
about that moment — a dashboard, a pager, an escalation policy —
configures sensor-drift hooks, the same channels as the NEWS2
hooks (webhook and/or in-process callback), on the same
best-effort, never-fatal terms:

```json
{"sensor_drift_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `sensor_drift_started` fires once, in the
tick the sensor starts miscalibrating, with the drift window
(`"at"`, `"ends"`, `"duration"`), the beds it targets, and the
drift rates per vital. `sensor_drift_ended` fires once, in the
tick the drift window closes, with the same window. A sensor
that drifts for sixty ticks fires once, not sixty times, and
a second drift fires again — the start and end are per event,
not per run. An in-process callback gets the same payloads in
the tick the event fires (Python API only — a scenario file
cannot hold a callable), so scenario code can log or escalate
on the drift starting directly. Each event records whether the
hook was invoked (`"hook_invoked"`, False with no hooks) and
any synchronous error (`"hook_errors"`), and the sensor-drift
summary carries the event totals (`"event_count"`, the full
`"events"` history) and the ward sensor-drift-hook totals
(`"sensor_drift_hooks"`: whether any hook is configured, how
many deliveries were invoked, how many failed, how many
retries were spent, and how many deliveries eventually landed)
— in `GET /sensor-drift`, every snapshot and WebSocket frame,
and the run summary (`--summary`). The same retry rules as the
NEWS2 hooks apply — a failed webhook POST is retried with
backoff up to `"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/sensor-drift-hooks.json` for a runnable example:
over a seeded 70-tick run the same ward as
`sensor-drift.json` starts drifting at 5 s and the drift window
closes at 65 s — POSTed to the configured webhook, with 2 hook
deliveries invoked and 0 failed against a stub server.

## Network-outage hooks

A network outage is the moment a ward most needs the outside
world to hear about it — the link to the central station is
down, the monitors are buffering readings locally instead of
reporting them, and the alarms they raise will not reach the
dashboard until the link returns — so the hook makes sure
something outside the ward hears about it. A ward that wants
the outside world to hear about that moment — a dashboard, a
pager, an escalation policy — configures network-outage hooks,
the same channels as the NEWS2 hooks (webhook and/or in-process
callback), on the same best-effort, never-fatal terms:

```json
{"network_outage_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two events fire. `network_outage_started` fires once, in the
tick the link fails, with the outage window (`"at"`,
`"ends"`, `"duration"`), the beds it targets, and the outage's
backlog cap. `network_outage_ended` fires once, in the tick the
link returns, with the same window. A link that stays down for
thirty ticks fires once, not thirty times, and a second outage
fires again — the start and end are per event, not per run. An
in-process callback gets the same payloads in the tick the event
fires (Python API only — a scenario file cannot hold a
callable), so scenario code can log or escalate on the link
failing directly. Each event records whether the hook was
invoked (`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the network-outage
summary carries the event totals (`"event_count"`, the full
`"events"` history) and the ward network-outage-hook totals
(`"network_outage_hooks"`: whether any hook is configured, how
many deliveries were invoked, how many failed, how many retries
were spent, and how many deliveries eventually landed) — in
`GET /network-outage`, every snapshot and WebSocket frame, and
the run summary (`--summary`). The same retry rules as the
NEWS2 hooks apply — a failed webhook POST is retried with
backoff up to `"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/network-outage-hooks.json` for a runnable example:
over a seeded 70-tick run the same ward as
`network-outage.json` loses its link at 5 s and gets it back at
35 s — POSTed to the configured webhook, with 2 hook
deliveries invoked and 0 failed against a stub server.

## Triage / ED intake queue

Patients arrive at triage with an acuity and wait in an intake queue
until a bed frees up. Arrivals are scheduled in the scenario:

```json
{
  "beds": 4,
  "triage": {
    "capacity": 5,
    "arrivals": [
      {"at": 0, "acuity": 1, "profile": "hypoxic"},
      {"at": 2, "acuity": 3, "profile": "stable"}
    ]
  }
}
```

When a bed becomes available — a discharge followed by its cleaning
— the highest-priority waiting patient is admitted: lowest acuity
number first (1 is critical), earliest arrival first within an
acuity, so a critical patient who arrives later still jumps the
queue. The new admission starts with fresh vitals at that patient's
acuity and profile. If the queue is full when a patient arrives, the
patient is diverted (counted, not queued). A bed the scenario
timeline has not admitted yet is reserved for the timeline: triage
only takes beds that have freed up through a discharge. Patients can
also be added live with `ward.triage_arrive(acuity, profile)`.

Every snapshot carries a `"triage"` object with the waiting patients
in priority order (acuity, profile, arrival time, wait so far),
waiting counts per acuity, the queue capacity, admitted and diverted
totals, mean and max wait of admitted patients, and the longest
current wait. The same summary is served by `GET /triage`. See
`scenarios/triage.json` for a runnable example: five patients queue
while the ward is full, beds 1 and 2 discharge at 5 s and 8 s, and
the two critical patients are admitted at 15 s and 18 s once
cleaning finishes, after waiting 15 s and 9 s.

## Triage wait-time alarms

A patient who waits too long raises an alarm. Each acuity has its
own wait threshold — 300 s for acuity 1, 900 s for acuity 2, 1800 s
for acuity 3, 3600 s for acuity 4, the same shape as real ED triage
targets — set per scenario with `wait_thresholds`:

```json
{"triage": {"capacity": 5, "wait_thresholds": {"1": 300, "4": 3600}}}
```

The alarm raises at exactly `arrival_t + threshold`, once, and
clears when the patient is admitted. Each waiting patient in the
triage summary carries their threshold, whether their alarm is
raised, and when it raised; the summary also lists the thresholds,
the total alarms raised, how many are currently active, and the
full alarm history with raised and cleared times. See
`scenarios/wait-alarm.json` for a runnable example: over a seeded
25-tick run the critical patient raises an alarm at 5 s and the
low-acuity patient at 22 s while the ward stays full.

## Walk-in / Poisson arrivals

Scheduled arrivals are not how an ED works: walk-ins show up at
random, at a rate that rises and falls through the day. A scenario
can add a `poisson` arrival model to its `triage` block instead of
(or alongside) scheduled arrivals:

```json
{"triage": {
  "capacity": 5,
  "poisson": {
    "hourly_rates": [30, 30, 30, 30, 30, 30, 60, 90, 180, 180, 180,
                     180, 150, 150, 150, 150, 150, 120, 120, 90, 90,
                     90, 60, 60]
  }
}}
```

Each tick draws a Poisson count with mean `rate * dt` — the rate
read at the ward clock hour, so the ward is quiet overnight and
busy at midday — and each arrival draws an acuity and a profile
from configurable weights (defaults: mostly acuity 3-4, half
stable). A flat rate works too: `"poisson": {"rate_per_hour": 120}`.
A ramp works instead of either: `"poisson": {"ramp":
{"from_per_hour": 30, "to_per_hour": 180, "over_s": 600}}` rises
linearly from 30/hr at `at` (0 by default) to 180/hr 600 s later,
so an ED load builds up over a shift instead of switching on —
`over_s` 0 steps the rate at `at` instead. The ramp reads elapsed
time, not the ward clock hour, and like the flat and hourly rates
it is mutually exclusive with them: give exactly one of
`rate_per_hour`, `hourly_rates`, or `ramp`.
The draws come from the ward's seeded RNG, so `--seed 42` reproduces
exactly the same arrivals. Walk-ins join the same triage queue as
scheduled arrivals: they wait for a bed freed by discharge and
cleaning, or are diverted when the queue is full. The triage
summary carries the current arrival rate
(`arrival_rate_per_hour`), the hourly rate table, and how many
walk-ins have been generated (`arrivals_generated`); when a ramp
is configured it carries the ramp instead (`arrival_ramp`, with
`at`, `from_per_hour`, `to_per_hour`, and `over_s`), and the run
summary (`--summary`) reports the same ramp config alongside the
rate at the last tick. The triage summary also
carries arrivals per ward clock hour (`arrivals_by_hour`), so the
ED load shape over the day is visible — every arrival counts
toward its hour, whether it joined the queue or was diverted
when the queue was full, and the per-hour counts add up to the
total arrivals. The run summary (`--summary`) reports the same
per-hour arrivals alongside the configured hourly rates. See
`scenarios/arrivals.json` for a runnable example: over a
seeded 60-tick run at 180/hr, 3 walk-ins arrive, 2 take the beds
freed by the discharges at 5 s and 8 s, and 1 is still waiting.
See `scenarios/arrival-ramp.json` for the same ward with a ramp
instead of a flat table: over a seeded 60-tick run the rate rises
from 60/hr to 1800/hr, 11 walk-ins arrive, 2 take the beds freed
by the discharges at 5 s and 8 s, 4 are diverted, and 5 are still
waiting.

## Live arrivals view

The triage summary already carries the arrival rate and the
per-hour counts, but a dashboard wants the live picture in one
place. Every snapshot carries an `"arrivals"` object, served on its
own by `GET /arrivals` and included in every WebSocket frame:

```json
{"t": 600.0, "arrival_rate_per_hour": 180.0, "arrivals_last_hour": 178,
 "arrivals_total": 178, "arrivals_by_hour": {"8": 178},
 "waiting_total": 3, "capacity": 8, "boarding_total": 0,
 "boarding_capacity": 0, "boarded": 0, "admitted": 2, "diverted": 0,
 "diverted_last_hour": 0, "diverting": false,
 "boarding_full_alarm": false, "boarding_full_alarms_raised": 0}
```

`arrival_rate_per_hour` is the walk-in rate at the current ward
clock hour (null with no Poisson model — scheduled arrivals still
count). `arrivals_last_hour` counts arrivals in the trailing hour
of ward time, `(now - 3600, now]`, so it slides forward as the ward
runs; `arrivals_total` counts every patient who showed up, whether
they joined the queue or were diverted. `diverting` is true while
the queue is full and boarding is full too, so new arrivals are
being turned away, with `diverted` and `diverted_last_hour`
counting them; `boarding_total`, `boarding_capacity`, and
`boarded` say how many patients are boarding now, how many
boarding spots the ED has, and how many have boarded in total
(see ED boarding below). Over a seeded 60-tick run of
`scenarios/arrivals.json` the view reports 3 arrivals in the last
hour, all in hour 8, matching the triage summary.

## ED boarding (overflow)

When the intake queue is full, a patient is not always diverted: if
the scenario sets a `boarding_capacity` on its `triage` block, the
patient boards instead — they wait in the ED for an inpatient bed,
up to that many boarded patients at once. Boarding is off by
default (`boarding_capacity` 0), so scenarios that do not set it
behave exactly as before.

```json
{"triage": {"capacity": 1, "boarding_capacity": 1, "arrivals": [...]}}
```

A boarded patient is already admitted to the hospital, so when a
bed frees up they take it before a patient still waiting in the
intake queue — within each group the usual triage priority applies
(lowest acuity first, earliest arrival first). Boarded patients
raise the same wait-time alarms as queued ones, marked
`"boarding": true` in the wait-alarm history, and their waits are
tracked separately (`mean_boarding_wait_s`, `max_boarding_wait_s`,
`longest_boarding_wait_s`). The triage summary lists the boarded
patients, the boarding total and capacity, and how many have
boarded in total; the live arrivals view carries the same counts,
and `diverting` is true only when the queue and boarding are both
full. See `scenarios/boarding.json` for a runnable example: over a
seeded run three patients arrive while the ward is full — one
queues, one boards, the critical third is diverted — and the
boarded patient takes the bed freed at 15 s after waiting 14 s,
while the queued patient takes the bed freed at 18 s after
waiting 18 s.

Limitation: boarding is an overflow buffer, not a second ward.
Boarded patients get no vitals, no medication schedules, and no
bedside monitor until they are admitted to a bed — the model only
tracks that they are waiting, how long, and whether they raised a
wait-time alarm.

## Boarding-full alarm

When boarding is full and a new arrival is diverted because both
the intake queue and boarding are full, a boarding-full alarm
raises: the ED is turning patients away for lack of anywhere to
put them. One alarm episode covers one continuous full period —
it raises at the first diversion while boarding is full, further
diversions during the episode count against it instead of raising
a second alarm, and it clears when a boarded patient is admitted
to a bed and a boarding spot frees up. A diversion with boarding
off (`boarding_capacity` 0) raises nothing: with no boarding to
fill, it is a plain diversion, not a boarding failure.

The triage summary carries the episodes (`boarding_full_alarms_raised`,
`boarding_full_alarm_active`, `boarding_full_alarm_history` with
`raised_t`, `cleared_t`, and how many patients were diverted during
each episode, and the `boarding_full_diverted` total), the live
arrivals view carries whether one is active
(`boarding_full_alarm`) and how many have raised, and the run
summary (`--summary`) reports the same totals from the last tick.
See `scenarios/boarding-full.json` for a runnable example: over a
seeded 20-tick run boarding fills at 1 s, two arrivals divert at
2 s and 3 s inside a single episode, the boarded patient takes the
bed freed at 15 s and the alarm clears, and the queued patient
takes the bed freed at 18 s.

## Boarding-full alarm hooks

A boarding-full alarm says the ED is turning patients away for lack
of anywhere to put them; the hook makes sure something outside the
ward hears about it. A ward that wants the outside world to hear
about that moment — a pager, a dashboard, a bed manager — configures
boarding-full hooks, the same channels as the NEWS2 hooks (webhook
and/or in-process callback), on the same best-effort, never-fatal
terms:

```json
{"boarding_full_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

The hook fires once, in the tick the boarding-full alarm episode
raises, with a `boarding_full_alarm` event payload: when it raised,
how many patients were diverted during the episode so far, and when
it cleared (null while it is active). The episode records whether
the hook was invoked (`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the triage summary carries
the ward boarding-full-hook totals (`"boarding_full_hooks"`: whether
any hook is configured, how many deliveries were invoked, how many
failed, how many retries were spent, and how many deliveries
eventually landed) — in `GET /triage`, every snapshot and WebSocket
frame, and the run summary (`--summary`). The same retry rules as
the NEWS2 hooks apply — a failed webhook POST is retried with
backoff up to `"max_retries"` times, and the episode records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Further diversions during the episode fire
nothing: one episode, one notification. Hooks are off by default,
so a ward with none configured behaves exactly as before. See
`scenarios/boarding-full-hooks.json` for a runnable example: over a
seeded 20-tick run the same 1 boarding-full episode raises as in
`boarding-full.json`, POSTed to the configured webhook, with 1 hook
delivery invoked and 0 failed against a stub server.

## Wait-time alarm hooks

A wait-time alarm says a patient has waited too long for a bed; the
hook makes sure something outside the ward hears about it. A ward
that wants the outside world to hear about that moment — a pager, a
dashboard, a bed manager — configures wait-time hooks, the same
channels as the NEWS2 hooks (webhook and/or in-process callback),
on the same best-effort, never-fatal terms:

```json
{"wait_time_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

The hook fires once per wait-time alarm, in the tick the alarm
raises, with a `wait_time_alarm` event payload: the patient's
acuity and profile, when they arrived, when the alarm raised, when
it cleared (null while they still wait), and whether they are
boarding. The alarm event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any synchronous error
(`"hook_errors"`), and the triage summary carries the ward
wait-time-hook totals (`"wait_time_hooks"`: whether any hook is
configured, how many deliveries were invoked, how many failed, how
many retries were spent, and how many deliveries eventually
landed) — in `GET /triage`, every snapshot and WebSocket frame,
and the run summary (`--summary`). The same retry rules as the
NEWS2 hooks apply — a failed webhook POST is retried with backoff
up to `"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. A queued patient and a boarded one fire alike:
one alarm, one notification. Hooks are off by default, so a ward
with none configured behaves exactly as before. See
`scenarios/wait-time-hooks.json` for a runnable example: over a
seeded 25-tick run the same 2 wait-time alarms raise as in
`wait-alarm.json`, POSTed to the configured webhook, with 2 hook
deliveries invoked and 0 failed against a stub server.

## Missed-dose hooks

A missed dose says a patient did not get a medication they were
due — because the ward was too thin to give it inside its grace
window, or because the pharmacy was out of it; the hook makes sure
something outside the ward hears about it. A ward that wants the
outside world to hear about that moment — a pager, a dashboard, a
pharmacist — configures missed-dose hooks, the same channels as
the NEWS2 hooks (webhook and/or in-process callback), on the same
best-effort, never-fatal terms:

```json
{"missed_dose_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

The hook fires once per missed dose, in the tick the miss is
recorded, with a `missed_dose` event payload: the bed, the
medication, when the dose was due, when it was missed, and why —
`"reason": "staffing"` when the grace window expired before the
ward could give it, `"stockout"` when the pharmacy was out of
that medication. The dose's history entry records whether the
hook was invoked (`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the medication summary
carries the ward missed-dose-hook totals
(`"missed_dose_hooks"`: whether any hook is configured, how many
deliveries were invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed) — in
`GET /meds`, every snapshot and WebSocket frame, and the run
summary (`--summary`). The same retry rules as the NEWS2 hooks
apply — a failed webhook POST is retried with backoff up to
`"max_retries"` times, and the entry records `"hook_retries"`
and `"hook_final_status"` alongside `"hook_invoked"`. A dose
given on time fires nothing: only a miss reaches the outside
world. Hooks are off by default, so a ward with none configured
behaves exactly as before. See
`scenarios/missed-dose-hooks.json` for a runnable example: over a
seeded 3650-tick run with no nurse on shift the insulin dose due
at 0 s is missed at 60 s and the dose due at 3600 s is skipped
while the pharmacy is out, POSTed to the configured webhook, with
2 hook deliveries invoked and 0 failed against a stub server.

## Discharge planning

A discharge is not instant in a real ward: the doctor orders it in
the morning and the patient leaves hours later, and the bed only
frees up once cleaning finishes. A scenario can plan discharges
with a lead time:

```json
{
  "beds": 4,
  "cleaning_s": 10,
  "cleaning_capacity": 1,
  "discharge_planning": {
    "lead_time_s": 5,
    "orders": [
      {"bed": 0, "at": 0},
      {"bed": 1, "at": 0},
      {"bed": 2, "at": 12}
    ]
  }
}
```

Each order names a bed and when it is placed; the patient is
discharged at `at + lead_time_s` (the planner's default lead time,
an hour by default, when an order does not set its own). The bed
then goes through cleaning as usual, so a planned discharge
followed by a triage admission tests exactly the gap between the
order and the bed being free. An order for a bed whose patient
already left — a chaos `discharge` event fired first — is
cancelled, not forced. Orders can also be placed live with
`ward.discharge_planner.place_order(bed, now)`.

`cleaning_capacity` caps how many beds can be cleaned at once
(unlimited by default, so existing scenarios behave exactly as
before). When every slot is busy, a discharge is delayed: the
patient stays in the bed, still monitored and still emitting
vitals, until a slot frees up, and the delay is recorded — on the
order, in the per-bed turnover totals, and in the ward totals.
Every snapshot carries a `"discharge"` object with the orders
(bed, ordered, expected, and actual times, status, delay, where
the order came from — `"source"`: `"manual"`, `"scheduled"`,
or `"auto"` — and, for a cancelled order, when it was withdrawn
and why, `cancelled_t` and `cancel_reason`), how many were
planned, discharged, delayed, and cancelled, and the total and
mean delay, plus the cleaning capacity,
how many beds are cleaning, and how many are awaiting a slot,
in the order cleaning will start them (`cleaning_queue`,
discharge-priority order, safest first). The same
summary is served by `GET /discharge` and carried in every
WebSocket frame, and the run summary (`--summary`) reports the
discharge totals. See `scenarios/discharge.json` for a runnable
example: over a seeded 40-tick run with one cleaning slot, all
three planned discharges land, two of them late — bed 1 by 10 s
and bed 2 by 8 s, 18 s of delay in total.

## Discharge readiness

A patient is flagged discharge-ready when their vitals have been
stable for a configurable window and all their orders are
complete. Stable means no alarm raised in the window, measured from
the last time their alarms cleared (or from admission, if they
never alarmed) — an alarm storm restarts the clock. Orders means
medication orders and lab results: no dose still waiting to be
given, no missed dose that has not been followed by a given one,
and no lab result still pending; a patient with no medications
and no labs has nothing outstanding. A planned discharge order does
not block readiness — a patient whose discharge is already ordered
is exactly the patient this flag is for. The flag is advisory only:
this is a test tool, not a clinical judgement.

```json
{
  "beds": 4,
  "discharge_readiness": {"stable_window_s": 300}
}
```

The window is 300 seconds by default. Every reading carries a
`"discharge_ready"` flag, every snapshot carries a
`"discharge_readiness"` object with the per-patient flags (ready,
admitted, seconds stable, the window in force, orders complete)
and ward totals, served on its own by `GET /discharge-readiness`
and carried in every WebSocket frame, and the run summary
(`--summary`) reports the same totals from the last tick. See
`scenarios/discharge-ready.json` for a runnable example: over a
seeded 40-tick run with a 5-second window, bed 0 (stable, no
orders) flags ready from 5 s, bed 1 (one metoprolol dose, given
at 30 s) from 30 s, bed 2 (insulin missed at 1 s on a 1-second
grace window) never flags ready, and bed 3 (febrile, alarms
coming and going) flags ready at 40 s after 6 s of quiet vitals —
3 ready, 1 not.

With `"auto_order": true` in the `discharge_readiness` block the
ward acts on the flag: the first tick a bed is flagged ready, it
raises a discharge-planning order for that bed (marked
`"source": "auto"` in the discharge summary, counted as
`auto_planned`), so the patient is discharged `lead_time_s`
later through the normal planning flow — including the cleaning
backlog, so a backed-up roster delays an auto discharge like
any other. One order per stay: a bed with a live order already
in flight (planned or delayed, manual, scheduled, or auto) gets
no second one, and a new patient admitted to the bed later gets
a fresh order of their own. An auto order is the ward's own call,
so it is withdrawn when the reason for it goes away: the first
tick its bed stops being discharge-ready — an alarm restarted
the stability clock, or a dose became outstanding — a live auto
order is cancelled (stamped with when and why, `cancelled_t`
and `cancel_reason` `"not_ready"`, counted as `auto_cancelled`),
and the bed gets a fresh auto order when it flags ready again.
Manual and scheduled orders are never cancelled this way: they
are a doctor's order, not the ward's. The per-bed readiness detail carries
`"auto_ordered"` while such an order is live, and the run
summary reports `auto_planned` alongside the discharge totals.
Off by default, so wards that do not ask for it behave exactly
as before. See `scenarios/discharge-auto-order.json` for a
runnable example: over a seeded 40-tick run with a 5-second
window and a 5-second lead time, bed 0 is quiet from admission
and auto-discharges at 10 s, bed 3 flags ready at 5 s but alarms
at 8 s, so its auto order is cancelled and it never leaves, bed
1's dose lands at 30 s and it auto-discharges at 35 s, and bed 2
(missed insulin) never flags ready and gets no order — 3 auto
orders, 2 discharges, 1 cancelled. See
`scenarios/discharge-auto-order-cancel.json` for the
cancellation-and-fresh-order case: the same ward with an alarm
storm on bed 0 at 6 s, whose first alarm at 7 s cancels bed 0's
order, and a fresh auto order at 16 s discharges it at 21 s —
4 auto orders, 3 discharges, 1 cancelled.

## Discharge paperwork timing

The discharge summary also measures how long the paperwork takes:
for each order, `ready_t` is when its bed was first flagged
discharge-ready in the current stay, `ready_to_order_s` is the
time from that flag to the order being placed, and
`ready_to_discharge_s` is the time from the flag to the patient
actually leaving — so it includes any delay waiting for a
cleaning slot. An order placed before its bed was ready has no
ready-to-order time (the order was already in flight when the
patient became ready), and an order for a bed that never flagged
ready has no timing at all. The summary aggregates the measured
orders as `"timing"` — how many were measured, the mean
ready-to-order and ready-to-discharge times, and the longest
ready-to-discharge time — so a ward can see whether the
paperwork or the cleaning roster is what holds a bed up. The
timing rides along with the discharge summary everywhere it
goes: every snapshot, WebSocket frame, `GET /discharge`, and
the run summary (`--summary`). See
`scenarios/discharge-auto-order.json` for a runnable example:
over a seeded 40-tick run every order is placed the tick its bed
flags ready and every discharged patient leaves 5 s after
flagging, so the timing reports 2 measured orders (bed 3's
cancelled order is not measured — it never discharged), a mean
ready-to-order time of 0.0 s, and a mean and max
ready-to-discharge time of 5.0 s.

## Per-auto-order lead-time override

Auto orders normally use the planner's default lead time, but a
ward that sends a ready patient home quickly can override it for
auto orders only, with `auto_order_lead_time_s` in the
`discharge_readiness` block:

```json
{
  "discharge_planning": {"lead_time_s": 3600},
  "discharge_readiness": {
    "auto_order": true,
    "auto_order_lead_time_s": 600,
    "stable_window_s": 300
  }
}
```

The override applies only to orders the ward raises itself when a
bed is flagged discharge-ready. Scheduled orders still use the
planner's default (or their own per-order `lead_time_s`), and
manual orders placed live with `place_order` take whatever lead
time they are given. The discharge summary's orders already carry
each order's `expected_t`, so the override is visible there; the
readiness summary carries the override in force
(`auto_order_lead_time_s`, null when unset) in every snapshot,
WebSocket frame, `GET /discharge-readiness`, and the run summary
(`--summary`). See `scenarios/discharge-auto-order-lead-time.json`
for a runnable example: over a seeded 40-tick run with a 5-second
window, a 5-second planner default, and a 2-second override, beds
0 and 3 are quiet from admission and auto-discharge at 7 s, bed
1's dose lands at 30 s and it auto-discharges at 32 s, and bed 2
(missed insulin) never flags ready and gets no order — 3 auto
orders, 3 discharges, a mean ready-to-discharge time of 2.0 s.

## Auto orders in NEWS2 priority order

When several beds flag discharge-ready on the same tick, the ward
raises their auto orders in the discharge-priority order — safest
first, by NEWS2 at the flip that made each bed ready, lowest
first, ties by earliest flip then bed — instead of bed order.
The order the orders are raised in is the order they are listed
in the discharge summary, and the order they come due in, so
when cleaning is scarce the safest patient is first in line for
a cleaning slot: with one slot and three beds due at the same
time, the safest discharges on time and the others queue behind
it. The ordering only applies within a tick — a bed that flags
ready later still gets its order later, however safe it is — and
it only applies to orders the ward raises itself: scheduled and
manual orders keep the order they were placed in. A queued
discharge that is waiting for a cleaning slot also starts
cleaning in discharge-priority order — lowest NEWS2 at the flip
that made the bed ready first, ties by earliest flip then bed —
not in expected-time order, so among patients delayed by the
same backlog the safest patient gets the next slot even when
their discharge was due later; a bed that never flagged ready
has no NEWS2 at a flip and waits behind every ready bed, in
expected-time then bed order. The queue is visible in the
discharge summary (`cleaning_queue`, in start order) and the run
summary (`--summary`). See
`scenarios/discharge-auto-order-priority.json` for a runnable
example: over a seeded 40-tick run with a 5-second window, a
5-second lead time, and one cleaning slot, beds 0, 1, and 2 all
flag ready at 5 s — bed 1 at NEWS2 0, bed 0 at NEWS2 3 (stable
vitals, responds only to voice), bed 2 at NEWS2 4 (tachycardic)
— so the orders are raised 1, 0, 2, bed 1 discharges at 10 s
with no delay, bed 0 at 20 s, and bed 2 at 30 s, 30 s of delay
in total. See `scenarios/discharge-cleaning-priority.json` for
the queued case: over a seeded 40-tick run with one cleaning
slot, bed 0 discharges at 5 s and cleans until 15 s, bed 1
(tachycardic, NEWS2 2 at its flip) is due at 10 s and bed 2
(stable, NEWS2 0) at 12 s, so both queue — but bed 2 takes the
slot freed at 15 s and leaves 3 s late, while bed 1 waits until
25 s, 15 s late, 18 s of delay in total.

## Discharge-readiness hooks

A readiness flip says a patient just became ready to leave — or
just stopped being ready, because an alarm restarted their
stability clock; the hook makes sure something outside the ward
hears about it. A ward that wants the outside world to hear about
that moment — a bed manager, a dashboard, a discharge coordinator
— configures discharge-readiness hooks, the same channels as the
NEWS2 hooks (webhook and/or in-process callback), on the same
best-effort, never-fatal terms:

```json
{"discharge_readiness_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

The hook fires once per flip, in the tick the flag changes, with
a `readiness_flip` event payload: the bed, the new state
(`"ready"` true or false), when it flipped, how long the vitals
have been stable, whether the medication orders are complete, and
the NEWS2 score at the flip — so the outside world can see what
the early-warning score said when the patient became ready (a
febrile patient can flag ready while still medium risk on NEWS2,
because readiness is judged on quiet vitals and complete orders,
not on the score). A bed that stays ready for an hour fires once,
not once a tick; a discharge ends the stay silently, so the next
patient in the bed starts from not-ready and their first flip is
a real one. Each flip event records whether the hook was invoked
(`"hook_invoked"`, False with no hooks) and any synchronous error
(`"hook_errors"`), and the readiness summary carries the flip
totals (`"readiness_flips"`, `"flips_to_ready"`,
`"flips_to_not_ready"`) and the ward discharge-readiness-hook
totals (`"discharge_readiness_hooks"`: whether any hook is
configured, how many deliveries were invoked, how many failed,
how many retries were spent, and how many deliveries eventually
landed) — in `GET /discharge-readiness`, every snapshot and
WebSocket frame, and the run summary (`--summary`). The same
retry rules as the NEWS2 hooks apply — a failed webhook POST is
retried with backoff up to `"max_retries"` times, and the event
records `"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/discharge-readiness-hooks.json` for a runnable example:
over a seeded 40-tick run the same ward as `discharge-ready.json`
flips 5 times — beds 0 and 3 ready at 5 s, bed 3 not ready at 8 s,
bed 1 ready at 30 s, bed 3 ready again at 39 s — POSTed to the
configured webhook, with 5 hook deliveries invoked and 0 failed
against a stub server.

## NEWS2 discharge priority

A ward with several patients flagged discharge-ready still has to
decide who goes home first. The discharge-priority view ranks the
ready beds by NEWS2, lowest first, so the safest patient to send
home is at the top: each entry carries the bed, the NEWS2 score at
the flip that made it ready (`"news2_at_flip"`, with the risk at
the flip), the current NEWS2 score (`"news2"`), when the bed
flagged ready (`"ready_t"`), and how long it has been ready
(`"time_ready_s"`). The ranking uses the score at the flip — the
stable, recorded value — not the score drifting tick by tick, and
ties break by the earliest flip, then bed number. Beds that are
not ready do not appear at all, and a bed drops out of the list
the moment it stops being ready.

This view ranks; it does not gate. Readiness is judged on quiet
vitals and complete orders, not on the score, so a patient can
flag ready at NEWS2 6 — and the priority view still lists them,
ranked last, not excluded: the score orders the queue, it never
decides who is in it. The view is served by
`GET /discharge-priority` (503 while partitioned), carried in
every snapshot and WebSocket frame, and the run summary
(`--summary`) reports the same order from the last tick. See
`scenarios/discharge-priority.json` for a runnable example: over
a seeded 60-tick run with a 5-second window, bed 0 (stable)
flags ready at 5 s at NEWS2 1, bed 1 (tachycardic) at 5 s at
NEWS2 3, and bed 2 (hypoxic) at 59 s at NEWS2 6, while bed 3
(febrile) never flags ready — the priority order is beds 0, 1,
2, ready 55 s, 55 s, and 1 s respectively.

## Discharge-priority hooks

The priority order is a queue a bed manager works through, so
when it changes — a bed becomes ready, a ready bed leaves, or
the ranking reorders — the hook makes sure something outside
the ward hears about it. A ward that wants the outside world to
hear about that moment — a bed manager, a dashboard, a discharge
coordinator — configures discharge-priority hooks, the same
channels as the NEWS2 hooks (webhook and/or in-process
callback), on the same best-effort, never-fatal terms:

```json
{"discharge_priority_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

The hook fires once per order change, in the tick the order
changes, with a `discharge_priority_changed` event payload: the
new ordered bed list — the same entries `GET /discharge-priority`
serves, each with the NEWS2 at the flip, the current score, when
the bed flagged ready, and how long it has been ready — and the
order it replaces (`"previous_beds"`). A tick where the order is
unchanged fires nothing: a bed that stays ready for an hour sends
one notification, not one a tick. Each change event records
whether the hook was invoked (`"hook_invoked"`, False with no
hooks) and any synchronous error (`"hook_errors"`), and the
priority summary carries the change totals
(`"priority_changes"`, the full `"changes"` history) and the ward
discharge-priority-hook totals
(`"discharge_priority_hooks"`: whether any hook is configured,
how many deliveries were invoked, how many failed, how many
retries were spent, and how many deliveries eventually landed)
— in `GET /discharge-priority`, every snapshot and WebSocket
frame, and the run summary (`--summary`). The same retry rules
as the NEWS2 hooks apply — a failed webhook POST is retried with
backoff up to `"max_retries"` times, and the event records
`"hook_retries"` and `"hook_final_status"` alongside
`"hook_invoked"`. Hooks are off by default, so a ward with none
configured behaves exactly as before. See
`scenarios/discharge-priority-hooks.json` for a runnable example:
over a seeded 60-tick run the same ward as
`discharge-priority.json` changes its order 7 times — beds 0, 1
and 3 flag ready at 5 s, bed 3 drops out at 8 s, flags ready
again at 39 s and slots in ahead of bed 1 on NEWS2, bed 2 joins
at 49 s and drops out at 50 s, bed 3 drops out at 51 s, and bed 2
flags ready again at 59 s — POSTed to the configured webhook,
with 7 hook deliveries invoked and 0 failed against a stub
server.

## Discharge-priority history

The priority view says where each ready bed sits now; the
history says how it got there. Every time the ranked order
changes, each bed whose rank moved records one history entry:
the tick it changed, its new 1-based rank — null when it drops
out of the order — and the NEWS2 at the flip that had made it
ready, so a bed that leaves keeps the score it left with. A bed
whose rank did not change records nothing, so a ward that stays
ready for an hour records one entry per bed, not one per tick.
The history is grouped per bed (`"rank_history"`, keyed by bed
number) alongside the total count of rank changes
(`"rank_changes"`), in `GET /discharge-priority`, every snapshot
and WebSocket frame, and the run summary (`--summary`). See
`scenarios/discharge-priority-history.json` for a runnable
example: over a seeded 40-tick run all four beds flag ready at
5 s in the order 2, 3, 0, 1, an alarm storm on bed 0 at 10 s
drops it out of the order at 11 s and promotes bed 1 from rank
4 to 3, and bed 0 flags ready again at 20 s at NEWS2 0 and
retakes rank 3 while bed 1 falls back to 4 — 3 order changes,
8 rank changes in total.

## NEWS2 early-warning scoring

Every reading carries a NEWS2 score — the Royal College of
Physicians' National Early Warning Score 2 — computed from that
tick's vitals:

```json
{"news2": {"score": 6, "risk": "medium", "red_score": true,
 "spo2_scale": 1,
 "components": {"resp_rate": 2, "spo2": 3, "systolic": 0,
 "heart_rate": 1, "temperature": 0, "consciousness": 0},
 "response": "urgent review by ward team (hourly monitoring)"}}
```

Each of the six scored parameters contributes 0 to 3 points on
the standard NEWS2 bands (respiratory rate, SpO2, systolic blood
pressure, heart rate, temperature, consciousness). SpO2 is scored on Scale 1 for
patients not on oxygen and on Scale 2 for patients on oxygen (see
Oxygen therapy below). Consciousness is scored on the ACVPU scale
(see below): Alert scores 0, anything else scores 3. The aggregate drives the risk: 0-4 low, 5-6
medium, 7 or more high — and any single parameter scoring 3 is a
red score, which makes the risk medium even when the aggregate is
low. The response is NEWS2's own: routine monitoring at low risk,
urgent review by the ward team at medium, urgent review by the
critical care team at high.

Consciousness can change over a run when a patient has
`consciousness_dynamics` set (see Consciousness below): the level
steps one ACVPU level at a time, driven by how long the patient's
vitals-only NEWS2 risk holds, and every change is recorded with
its time in the early-warning summary. The score is
advisory only — a test signal for health software, not a clinical
judgement.

A patient whose risk leaves low opens a deterioration episode:
it records when it raised, the worst score it reached, and the
worst risk, and it closes when the risk returns to low (or when
the patient is discharged). Every snapshot carries an
`"early_warning"` object with the per-bed scores, whether an
episode is open, the episode history, and ward totals (beds at
each risk level, open episodes, episodes raised), served on its
own by `GET /news2` and carried in every WebSocket frame, and
the run summary (`--summary`) reports the same totals from the
last tick. The score never touches the alarm list: a hypoxic
patient's alarms are exactly the ones their vitals raise, so
alarm counts, alarm rates, and discharge readiness are
unchanged. See `scenarios/news2.json` for a runnable example:
over a seeded 40-tick run the stable bed scores 0 and never
escalates, the hypoxic bed sits at medium risk on a red SpO2
score and stays escalated from 1 s, the tachycardic bed stays
low, and the febrile bed deteriorates on its own (a medium
episode at 5-9 s) and then goes high under the alarm storm at
10 s, peaking at 11 and clearing at 40 s — 3 episodes raised in
total.

## Oxygen therapy and NEWS2 Scale 2

A patient can be on supplemental oxygen, set per patient in the
scenario:

```json
{"bed": 1, "profile": "hypoxic", "on_oxygen": true}
```

The flag is scoring only: it does not change the vitals the
monitor generates, so two wards with the same seed emit identical
signs and alarms whether or not a patient is on oxygen — only the
score differs. What changes is which SpO2 table NEWS2 uses. Scale 1
applies off oxygen (92-93 scores 2, 94-95 scores 1, 96 or above
scores 0); Scale 2 applies on oxygen, where the target band is
88-92, so 93-96 scores 2 and 97 or above scores 3 — the same SpO2
that is fine on air is a warning on oxygen, because a patient on
oxygen is expected to sit in the target band. Below the band the
tables agree in shape but not in edge: 88-92 scores 0 on Scale 2
and 3 on Scale 1, so a hypoxic patient at 89 is medium risk off
oxygen and low risk on it.

Every reading carries the flag (`"on_oxygen"`) and every score
carries which table was used (`"spo2_scale": 1` or `2`), so a
client can tell why two patients with the same SpO2 scored
differently. The early-warning summary carries the per-bed flag
and a ward count of patients on oxygen (`"on_oxygen"`). A new
admission starts off oxygen unless the admission says otherwise —
the previous patient's flag never carries over to the next patient
in the bed, and a triage admission is off oxygen by default.

One honest limitation: oxygen therapy is a flag, not a treatment
model. A real patient on oxygen would have their SpO2 lifted by
it; here the vitals keep whatever the profile produces, so a
hypoxic patient on oxygen can sit below the target band and a
stable one above it. The score is still NEWS2's own for the SpO2
the monitor shows — it just does not model the therapy working.
See `scenarios/oxygen.json` for a runnable example: over a seeded
40-tick run the stable patient on oxygen drifts above the target
band and escalates twice, the hypoxic patient on oxygen sits
inside 88-92 and never escalates, and the same hypoxic patient
off oxygen stays escalated from 1 s — 3 episodes raised in total,
2 patients on oxygen.

## Consciousness (ACVPU) and NEWS2

A patient can have a consciousness level on the ACVPU scale, set
per patient in the scenario:

```json
{"bed": 1, "profile": "stable", "consciousness": "voice"}
```

The levels are `alert`, `confusion`, `voice`, `pain`, and
`unresponsive` — Alert, Confusion, responding to Voice,
responding to Pain, Unresponsive. NEWS2 scores Alert 0 and
anything else 3, so a non-Alert patient is medium risk on the
consciousness red score alone, whatever their vitals say: a
stable patient who responds only to voice sits at medium risk
from the first tick, and a confused hypoxic patient is high,
because the two red scores stack.

Every reading carries the level (`"consciousness"`) and every
score carries its component (`"consciousness": 0` or `3`), so a
client can tell why two patients with the same vitals scored
differently. The early-warning summary carries the per-bed level
and a ward count of patients who are not Alert
(`"not_alert"`), and the run summary (`--summary`) reports the
same count. A new admission starts Alert unless the admission
says otherwise — the previous patient's level never carries over
to the next patient in the bed, and a triage admission is Alert
by default.

See `scenarios/news2-acvpu.json` for a runnable example of fixed
levels: over a seeded 40-tick run the Alert stable bed scores 0
and never escalates, the stable bed responding only to voice sits
at medium on the consciousness red score and stays escalated from
1 s, the confused hypoxic bed is high from 1 s peaking at 9,
and the unresponsive febrile bed is high from 1 s peaking at 9
— 3 episodes raised in total, 3 patients not Alert.

## Consciousness dynamics (ACVPU changing over a run)

By default the level is fixed, as above. A patient with
`consciousness_dynamics` in the scenario changes over time,
driven by their own vitals:

```json
{"bed": 1, "profile": "hypoxic",
 "consciousness_dynamics": {"deteriorate_after_s": 3, "recover_after_s": 3}}
```

The rule is a clock on the vitals-only NEWS2 risk — the score
with consciousness held at Alert, so the level itself cannot
drive the decision (a non-Alert patient is medium risk on the
consciousness red score alone, so judging by the total risk
would make recovery impossible). While the vitals risk is medium
or high the deterioration clock runs; while it is low the
recovery clock runs; a clock reaching its threshold steps the
level one ACVPU level in that direction and restarts, so a
patient slides from Alert toward Unresponsive one level at a
time while their vitals stay bad and climbs back one level at a
time as they recover, never jumping straight from Alert to
Unresponsive. `true` in place of the object means the defaults
(`deteriorate_after_s` 5, `recover_after_s` 10). The thresholds
must be numbers above 0; anything else is a scenario error.

Every change is recorded with its time (`"consciousness_history"`
per bed, `{"from", "to", "t"}`) and counted in the early-warning
summary (`"consciousness_changes"`, ward total and per bed), so a
client can see a patient who deteriorated and came back, not just
where they are now — and because the change is scored in the same
tick it happens, a dropping level raises the score, opens or
extends a deterioration episode, and shows up in the snapshot,
`GET /news2`, and every WebSocket frame at once. The dynamics are
deterministic and use no randomness, so a seeded run reproduces
the same changes, and enabling them never changes the vitals or
alarms a monitor generates. A new admission resets the level to
Alert and clears the history; the dynamics config is the bed's
scenario setting and still applies to the next patient.

One honest limitation: the model is a clock on the vitals, not a
cause. It does not distinguish why responsiveness changed — a
hypoxic slide, a sedative, a stroke all look the same one-step
clock — and the thresholds are a test-load choice, not a clinical
one. The score is still NEWS2's own for the level the monitor
shows; it just does not model the medicine behind the change.
See `scenarios/news2-acvpu-dynamics.json` for a runnable example:
over a seeded 40-tick run the Alert stable bed never changes, the
hypoxic bed slides Alert to Unresponsive at 3 s intervals (4
changes, high from 1 s peaking at 9), the febrile bed responding
only to voice recovers to Alert by 6 s and its first episode
closes there, and the confused stable bed recovers to Alert at
3 s — 7 changes and 5 episodes raised in total, 1 patient not
Alert at the end.

## NEWS2 score history

`GET /news2` says where each patient is now; `GET /news2/history`
says how they got there. Every fresh reading appends one entry to
its bed's history — the time, the score, the risk, the red-score
flag, the SpO2 scale, the per-parameter components, and the
consciousness level at that tick — so a client can plot a
patient's score over the run, or find when they crossed from low
to medium, without replaying a recording. The history is per stay:
a new admission clears it, and after a discharge the departed
patient's history stays, marked unadmitted, until the next
admission. It is capped at 1000 entries per bed, oldest first out;
the run summary still counts every tick scored. A stale tick
repeats the previous reading, so it records nothing — one entry
per reading, never a duplicate.

Each bed's entry carries the history list, the number of points,
the peak score and the risk at that score, and the latest entry as
`"current"`. `GET /news2/history?bed=2` returns one bed; the
whole-ward form returns every bed. The run summary carries the
same shape in aggregate per bed: ticks scored, peak score and
risk, ticks at each risk level, and the first and last scored
times. See `scenarios/news2-history.json` for a runnable example:
over a seeded 40-tick run the stable bed stays low (peak 1), the
hypoxic bed sits medium and drifts to high at the end (peak 7),
and the febrile bed peaks at 11 under the alarm storm and is low
again by the end — 10 high ticks, 17 low, the arc visible in the
history rather than just the final score.

## NEWS2 trend alerts

A score says how sick a patient looks; the trend says how fast
they are getting there. Every bed's history is watched for a
rising score, and a rise raises a trend alert — an episode, like
a deterioration episode, with raised and cleared times — in the
early-warning summary (`GET /news2`), in the history endpoint
(`GET /news2/history`), in every snapshot and WebSocket frame,
and in the run summary (`--summary`), which reports how many
trend alerts are open and how many have raised. Two rules, either
of which raises one:

- **jump** — the score rose by at least `delta` (2 by default)
  from the earliest entry inside the trailing `window_s`
  seconds (60 by default): a patient who deteriorates fast.
- **creep** — over the last `trend_ticks` entries (10 by default)
  the score rose on more ticks than it fell and the net rise is
  at least `min_rise` (2 by default): a patient who drifts up
  slowly, a point a tick, without ever jumping. A one-point
  wobble does not count as a trend.

Each bed's history entry carries the current trend — whether the
score is rising, which rule fired, the score the rise started
from and when (`"start_score"`, `"start_t"`), the current score,
and the rise (`"delta"`) — and each alert records when it raised
and cleared, the score it started from, the worst score it
reached, the biggest rise, and the rule. An alert closes when the
score stops rising: the window slides forward and the rise out of
it shrinks, or the recent ticks stop climbing — or when the
patient is discharged. Like the score itself, a trend alert never
touches the vital-sign alarm list: a hypoxic patient's alarms are
exactly the ones their vitals raise. The thresholds are set per
ward in the scenario:

```json
{"news2_trend": {"window_s": 10, "delta": 2}}
```

See `scenarios/news2-trend.json` for a runnable example: over a
seeded 40-tick run with a 10-second window the stable bed never
rises two points and raises nothing, the hypoxic bed drifts up
twice — a creep alert at 12-18 s and a jump alert from 35 s that
is still open at the end — and the febrile bed raises one jump
alert under the alarm storm, from 5 at 1 s to 11, a rise of 6,
clearing at 15 s when the storm ends — 3 trend alerts raised in
total, 1 still open.

## NEWS2 trend alert hooks

A trend alert is only useful if something outside the ward hears
about it. A scenario can configure hooks that fire when a trend
alert raises:

```json
{"trend_alert_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

Two channels, either or both:

- **webhook** — the alert payload is POSTed as JSON to the URL:
  the bed, the rule that fired, when it raised, the score the rise
  started from and when, the peak score and rise so far. The POST
  runs in a daemon thread, so a slow or dead endpoint never blocks
  the ward tick — best effort, a failure is logged and counted,
  never fatal.
- **callback** — an in-process Python callable, called with the
  alert payload in the tick that raises the alert (Python API only
  — a scenario file cannot hold a callable). A callback that raises
  is caught, logged, and counted as a failure; the tick still
  completes.

Hooks are off by default: a ward with none configured behaves
exactly as before. A fired alert records whether the hook was
invoked (`"hook_invoked"` on the alert, False with no hooks) and
any synchronous error (`"hook_errors"`), so the alert carries the
delivery in the early-warning summary (`GET /news2`), the history
endpoint (`GET /news2/history`), every snapshot and WebSocket
frame, and the run summary (`--summary`). The early-warning
summary also carries the ward hook totals (`"trend_alert_hooks"`:
whether any hook is configured, how many deliveries were invoked,
how many failed, how many retries were spent, and how many
deliveries eventually landed).

A failed webhook POST is retried with exponential backoff: up to
`"max_retries"` retries (2 by default, so 3 attempts in total),
waiting `"retry_backoff_s"` seconds before the first retry (1.0
by default) and doubling after each failed attempt. A 2xx
response counts as delivered; a connection error, a timeout, or
any other status counts as a failed attempt. The retries run in
the same daemon thread as the first attempt, so a slow or dead
endpoint still never blocks the ward tick. Each alert records
how many retries its delivery took (`"hook_retries"`) and the
final outcome (`"hook_final_status"`: `"delivered"`,
`"failed"`, `"pending"` while a delivery is still in flight, or
`"not_invoked"` when no hook is configured) — the status is
updated when the delivery thread settles, so an alert read in
the very tick it raises may still say `"pending"`. A callback
that raises is not retried: a callback is in-process code, so a
failure there is a bug, not a transient network fault, and it
counts as failed at once.

```json
{"trend_alert_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks",
                       "max_retries": 2, "retry_backoff_s": 0.5}}
```

One honest limitation: a webhook delivery is best effort, not
guaranteed. The ward records the final outcome once the retries
are spent, but nothing is persisted or re-queued across runs —
a delivery that gives up is gone, and a ward restarted mid-retry
loses the attempt. See `scenarios/news2-trend-hooks.json` for a
runnable example: over a seeded 40-tick run the same 3 trend
alerts raise as in `news2-trend.json`, each one POSTed to the
configured webhook, with 3 hook deliveries invoked and 0 failed
against a stub server. See
`scenarios/news2-trend-hooks-retry.json` for the retry half:
against a stub server that 500s twice before answering 200,
each of the 3 alerts lands on its third attempt — 9 POSTs, 6
retries, 3 delivered — and against the dead placeholder URL in
the file each alert takes 3 attempts and ends `"failed"` with
2 retries.

## NEWS2 escalation hooks

A trend alert says a patient is getting worse fast; an escalation
says they have already crossed into medium or high risk and need a
response. A ward that wants the outside world to hear about that
moment — a pager, a dashboard, a handover note — configures
escalation hooks, the same channels as the trend-alert hooks
(webhook and/or in-process callback), on the same
best-effort, never-fatal terms:

```json
{"escalation_hooks": {"webhook_url": "http://127.0.0.1:18099/hooks"}}
```

The hook fires once, in the tick the deterioration episode opens,
with an `escalation` event payload: the bed, when it raised, the
score and risk it raised at, the response NEWS2 calls for, and
when that response is due. The episode records whether the hook
was invoked (`"hook_invoked"`, False with no hooks) and any
synchronous error (`"hook_errors"`), and the early-warning
summary carries the ward escalation-hook totals
(`"escalation_hooks"`: whether any hook is configured, how many
deliveries were invoked, how many failed, how many retries were
spent, and how many deliveries eventually landed) — in `GET /news2`,
every snapshot and WebSocket frame, and the run summary
(`--summary`). The same retry rules as the trend-alert hooks
apply — a failed webhook POST is retried with backoff up to
`"max_retries"` times, and the episode records `"hook_retries"`
and `"hook_final_status"` alongside `"hook_invoked"`. Later ticks while the episode stays open fire
nothing: one escalation, one notification. Hooks are off by
default, so a ward with none configured behaves exactly as
before, and like every other NEWS2 feature they never touch the
vital-sign alarm list. See `scenarios/news2-escalation-hooks.json`
for a runnable example: over a seeded 40-tick run the hypoxic
bed escalates at 1 s and the febrile bed escalates at 1 s too,
before the alarm storm at 5 s pushes it to high — 2 escalations,
2 hook deliveries invoked and 0 failed against a stub server.

## NEWS2 response timing

An escalation says a patient needs a response; the response
timing says how long the ward took to give one. Every
deterioration episode records the response NEWS2 calls for at
the risk it raised at — urgent review by the ward team for
medium, urgent review by the critical care team for high — when
that response was due, when it landed, and how long it took
from the escalation raising to the first response action.
The response is due 30 seconds after the escalation raises with
an adequate roster, times the staffing load factor at the moment
it raised — the same clock as an alarm acknowledgement — so a
ward with one nurse for twelve beds responds in 90 seconds and
a ward with no nurse on shift in 120, and a handover stretches
it further, exactly like an alarm ack. The response lands at
its scheduled time, even when that is the very tick the risk
returns to low — the team was already on its way. An episode
that closes before its response is due keeps both times null:
it cleared before anyone responded, and that is worth knowing
too — a discharge closes an episode the same way.

The early-warning summary (`GET /news2`, every snapshot and
WebSocket frame) aggregates the timing across the ward: how many
escalations got a response, how many closed before anyone
responded, how many are still waiting, and the mean and longest
time from an escalation raising to the response landing (null
before the first response). The run summary (`--summary`)
reports the same totals from the last tick.

One honest limitation: the response is a scheduled arrival, not
a modelled intervention. It does not change the patient's vitals
or score — the team arrives, the patient is still as sick as
the monitor says — and it pauses while the monitor is offline
or the reading is stale, because no fresh reading means no
escalation to respond to, just as an offline monitor's alarms
are neither raised nor cleared. Like the score itself, the
response never touches the vital-sign alarm list. See
`scenarios/news2-response.json` for a runnable example: over a
seeded 40-tick run the hypoxic bed's escalation gets its
response 30.0 s after it raises, the febrile bed's brief medium
episode at 5-9 s clears before its response is due at 35 s and
stays unresponded, and its high episode under the storm gets
its response at 40 s, the very tick the risk returns to low —
2 responded, 1 unresponded, a mean and max of 30.0 s.

## NEWS2-driven staffing escalation

An escalation says a patient needs a response; a ward full of
high-risk patients says the roster itself needs help. When the
number of deterioration episodes open at high NEWS2 risk
reaches a threshold, the ward calls in extra nurses — the
effective roster grows, so the load factor falls and alarms are
acknowledged faster, vitals checks run on time again, and
escalation responses are due sooner, because all three clocks
run on the load factor. The escalation is hysteresis, not a
switch: once active it holds while the count stays at or above
the threshold, and after the count drops below it the extra
nurses stay for a cooldown before standing down, so a ward
hovering at the threshold does not flap staff in and out every
tick.

```json
{"news2_staffing_escalation": {"threshold_high": 2, "extra_nurses": 1, "cooldown_s": 60}}
```

`threshold_high` is how many open high-risk episodes trigger
an escalation (2 by default), `extra_nurses` is how many
additional nurses join the effective roster while one is active
(1 by default), and `cooldown_s` is how long the escalation
holds after the count drops below the threshold (60 seconds by
default). The staffing summary (`GET /staffing`, every snapshot
and WebSocket frame) carries the escalation state — whether one
is configured and active, the threshold and extra nurses in
force, how many high-risk episodes are open, and every
escalation raised so far, with when it raised and cleared, how
many high episodes were open when it raised and at their worst,
and which beds they were — and the run summary (`--summary`)
reports the same totals from the last tick. Each open high
episode is flagged as covered (`"staffing_escalated"` on the
episode in `GET /news2`), so a client can see which patients
the extra staff were called in for. The rostered staff in the
summary stay the roster (`"on_shift"`), and
`"escalation_nurses"` says how many extra nurses are on the
effective roster — the ratio and the load factor count both.
Off by default, so a ward with no config behaves exactly as
before, and like every other NEWS2 feature the escalation never
touches the vital-sign alarm list or the scores themselves — it
only changes how fast the ward responds to them. See
`scenarios/news2-staffing-escalation.json` for a runnable
example: over a seeded 40-tick run on a thin night (one nurse
for eight beds, a load factor of 2.0) two febrile beds go high
under an alarm storm at 5 s, the ward calls in one extra nurse
at 5 s and the load factor falls to 1.0 — 9 of 14 alarms
acknowledged by 40 s at a mean of 30.0 s, against 0
acknowledged without the escalation — and the escalation is
still active at the end, the 60 s cooldown holding it past the
storm until 95 s.

## Recording a run

`--record FILE` writes every tick to a JSONL file: a header line with
the run's beds, rate, and seed, then one line per tick holding the
snapshot exactly as the ward emitted it. Plain JSONL, so any tool can
read a recording without this package.

```sh
python3 -m ward.cli --summary run.jsonl   # ticks, duration, readings/offline/stale per bed, alarms raised
python3 -m ward.cli --replay run.jsonl    # the recorded ticks, one JSON object per line
```

The summary counts an alarm once, when it first appears in a bed's
reading — the same raise/clear transitions the monitor records. A
recording with a partition in it still records every tick; the
endpoints returned 503 while it lasted, the ticks did not stop.

## Tests

```sh
make test
```

798 tests: vitals stay inside plausible ranges, dropout actually stops a
monitor's stream, an alarm storm produces alarms, stale readings freeze,
a partition blocks the snapshot endpoint, the HTTP endpoints serve valid
JSON, the stream serves JSON lines, scenario files validate, alarm
history records raises and clears, alarm rate counts a trailing window,
the ward summary aggregates per-bed alarms, and `/alarms` serves JSON
(503 while partitioned). Timeline tests cover linear ramp-up, instant
phases, per-bed admission times, decreasing-target and bad-value
rejection, beds coming online as the timeline admits them, a timeline
target above the bed count, and the `ramp-up.json` scenario loading and
filling the ward. WebSocket tests cover the RFC 6455 accept key and
frame round-trip, the 101 handshake, tick frames carrying beds and
alarms, ping/pong, the close handshake, fragmented client messages, a
400 without upgrade headers, and a 503 while partitioned. Recording
tests cover the header and tick lines, the summary's tick, duration,
reading, offline, and alarm counts, an empty recording, tick replay,
and the `--record`, `--summary`, and `--replay` CLI flags. Acuity tests
cover range widening and narrowing by level, the plausible envelope,
rejection of bad acuity values, the default of 3, readings and alarm
summaries carrying acuity, a critical patient swinging and alarming
more than a low-acuity one, ward-level acuities, and the `acuity.json`
scenario loading with per-bed acuities. Staffing tests cover day/night
shift boundaries, roster counts per shift, the fifteen-minute handover
window, the load factor at 1:4, 1:6, and 1:12 ratios and during
handover, zero nurses on shift, rejection of bad rosters, a seeded
alarm storm proving one nurse for twelve beds triples mean time-to-ack
(90.0 s vs 30.0 s) and delays vitals checks (24 delayed vs 0),
staffing in snapshots and ward summaries, the `/staffing` endpoint
(503 while partitioned), and the `staffing.json` scenario loading with
per-shift rosters. Staff-shortage tests cover config validation, the
load factor rising for the shortage window only, alarms acked slower
while a nurse is out, losing the whole roster, overlapping shortages
adding up, the shortage in the staffing summary, the endpoint, and
the run summary, and the `staff-shortage.json` scenario loading with
all 15 storm alarms acked in 45.0 s. Turnover tests cover discharge moving a bed to
cleaning and stopping its readings, a discharged bed refusing
re-admission until turnover finishes and then taking a new patient
with fresh vitals, per-bed turnover counts and total cleaning time,
discharge/admit rejection on the wrong state, a timeline not pulling
a bed out of cleaning and refilling it after, the `discharge` chaos
event firing exactly once, the `/turnover` endpoint (503 while
partitioned), and the `turnover.json` scenario discharging two beds
and refilling both after cleaning. Medication tests cover validation
of schedule values and duplicate names, a dose given on time with an
adequate roster, a dose going late when one nurse covers 64 beds
(480.0 s delay), a dose missed when the delay exceeds its grace
window and the missed-dose alarm clearing on the next given dose, a
missed dose raising a `missed_dose` alarm in the bed's reading, the
`/meds` endpoint (503 while partitioned), a discharge resetting the
medication state, interaction warnings for warfarin + aspirin and
lisinopril + spironolactone, and the `meds.json` scenario giving 7
doses and missing 1 over a seeded run. Stockout tests cover the event
requiring a medication name, a dose skipped at once with status
`stockout` and a `missed_dose` alarm that clears on the next given
dose, a stockout affecting only that medication, and the
`stockout.json` scenario skipping 2 insulin doses and giving 4 over
a seeded run. Medication-stockout tests cover config validation
and the recovery-rate default, doses skipped with status
`stockout` and a `missed_dose` alarm that clears on the next given
dose, the heart-rate drift ramping exactly 0.5 bpm a tick from the
first missed dose to +25.0 and recovering 1.0 bpm a tick once the
stock returns, no drift for a patient with no dose due inside the
window, the drift clearing on a new admission, the
`/medication-stockout` endpoint (503 while partitioned), the run
summary, the WebSocket frame, and the
`medication-stockout.json` scenario skipping 2 metoprolol doses
and giving 2 over a seeded run. Pump-failure tests cover config
validation and the recovery-rate default, infusion validation,
the heart-rate drift ramping exactly 0.5 bpm a tick from the
pump failing to +27.5 and recovering 1.0 bpm a tick once the
pump restarts, the `pump_failure` alarm raising at 5 s and
clearing at 60 s, no drift for a bed with no infusion running,
the drift clearing on a new admission, the `/pump-failure`
endpoint (503 while partitioned), the run summary, the WebSocket
frame, and the `pump-failure.json` scenario with a ward-wide
failure drifting only the bed on an infusion over a seeded run.
Pump-failure-hooks tests cover config validation, hooks off by
default with both events still recorded, a callback firing once
on the pump failing and once on it restarting with the failure
window and pump config, a second failure firing again, a failing
callback not killing the tick, a webhook POSTed to a stub server,
and the `pump-failure-hooks.json` scenario with 2 hook deliveries
invoked and 0 failed over a seeded run.
Triage tests cover a patient waiting while the ward is
full, admission with fresh vitals when a bed frees up, a critical
patient jumping the queue, FIFO order within one acuity, diversion
when the queue is full, wait metrics (mean, max, longest current
wait), a cleaning bed not taking a patient, triage not stealing beds
the timeline has not admitted yet, scheduled arrivals with priority
admission, validation of capacity, acuity, and profile, the
`/triage` endpoint (503 while partitioned), triage in snapshots, and
the `triage.json` scenario admitting two critical patients at 15 s
and 18 s after waits of 15 s and 9 s. Wait-alarm tests cover an alarm
raising exactly at the threshold and only once, the alarm clearing
on admission with its cleared time recorded, per-acuity default
thresholds (a critical patient alarms at 300 s while a low-acuity
one does not), validation of custom thresholds, and the
`wait-alarm.json` scenario raising alarms at 5 s and 22 s over a
seeded run. Poisson arrival tests cover a flat rate landing near its
expected count over 600 ticks, hourly rates varying by hour of day
and wrapping past midnight, validation of rates and weights,
generated arrivals having valid acuities and profiles, seeded runs
reproducing exactly, walk-ins feeding the queue and taking a freed
bed with fresh vitals, the triage summary carrying the current
arrival rate, the `arrivals.json` scenario generating 3 walk-ins and
admitting 2 over a seeded 60-tick run, the run summary carrying
arrival totals, and rejection of a bad Poisson config. Per-hour
arrival tests cover arrivals bucketed by ward clock hour in the
triage summary (including diverted arrivals still counting and
hours wrapping past midnight), a ward run spanning midnight
seeing arrivals in both hour 23 and hour 0 with the per-hour
counts adding up to the total, the `arrivals.json` scenario
putting all 3 walk-ins in hour 8, and the run summary carrying
the per-hour arrivals and the configured hourly rates. Live
arrivals view tests cover the view counting the current rate,
per-hour arrivals, and diversion status (including a full queue
still diverting), the trailing-hour window excluding an arrival
exactly an hour old, the rate appearing once the Poisson model
ticks, the view in snapshots and the `GET /arrivals` endpoint
(503 while partitioned) with the count growing as the ward ticks,
and WebSocket frames carrying the view with the count growing
frame to frame. Boarding tests cover overflow into boarding when
the queue is full and diversion only once boarding is full too,
boarding off by default, a boarded patient taking a freed bed
before a queued one, boarded patients raising wait-time alarms
(marked as boarding in the history) and the alarm clearing on
admission, boarding wait metrics, validation of the boarding
capacity, the live arrivals view carrying boarding counts and
`diverting` only when queue and boarding are both full, boarding
in snapshots and the `GET /arrivals` endpoint, and the
`boarding.json` scenario admitting the boarded patient at 15 s
and the queued patient at 18 s. Boarding-full alarm tests cover an
alarm raising on the first diversion while boarding is full, further
diversions counting against the active episode instead of raising a
second alarm, the alarm clearing when the boarded patient is
admitted, a second episode raising after boarding refills, no alarm
when boarding is off, the alarm in snapshots and the `GET /arrivals`
and `GET /triage` endpoints, the run summary carrying the alarm
totals, and the `boarding-full.json` scenario raising one episode
at 2 s with two diversions and clearing it at 15 s. Boarding-full
hook tests cover validation of the hook config, hooks off by
default with the episode recording no invocation, a callback
receiving the alarm payload exactly once when the episode raises
(and again for a second episode after boarding refills), a
callback that raises being caught with the tick completing and
the failure counted, a webhook POST reaching a local stub server
with the alarm payload as JSON, a webhook to a dead port failing
without stopping the ward and being counted, and the
`boarding-full-hooks.json` scenario POSTing the one episode to a
stub server with the run summary carrying the hook totals. Discharge planning tests cover a
planned discharge firing at its expected time, a discharge
delayed when the cleaning roster is full (the patient stays in
the bed, still monitored, until a slot frees up), an order
cancelled when the patient is discharged early by a chaos event,
a chaos discharge queuing behind a full cleaning roster, live
orders using the default lead time, validation of lead times,
order fields, and cleaning capacity, the discharge summary in
snapshots, the `GET /discharge` endpoint (503 while partitioned),
and WebSocket frames, the run summary carrying discharge totals,
and the `discharge.json` scenario landing all three discharges
with 18 s of total delay (10 s and 8 s) over a seeded run.
Discharge-readiness tests cover a stable patient flagging ready
once the window elapses, an alarming patient never flagging ready,
a pending dose blocking readiness until it is given, a missed dose
blocking readiness until the next dose, an alarm storm resetting
the stability clock and readiness returning after a quiet window,
an unadmitted bed not flagging ready, validation of the stability
window, readiness in snapshots, the `GET /discharge-readiness`
endpoint (503 while partitioned), and WebSocket frames, the run
summary carrying readiness totals, and the `discharge-ready.json`
scenario flagging 3 of 4 beds ready over a seeded run.
Auto-discharge-order tests cover an order raised the tick a bed
is first flagged ready (with its source, ordered, and expected
times, and the bed discharging when the lead time elapses), no
order when the feature is off (the default), a live auto order
cancelled the tick readiness is lost to an alarm storm — stamped
with when and why — and a fresh auto order raised when readiness
returns, a manual order left alone when readiness is lost,
cancellation touching only live auto orders (planned or delayed,
never manual, scheduled, or already discharged, and idempotent),
the auto order and its count in snapshots, the `GET /discharge`
endpoint (503 while partitioned), and the run summary, and the
`discharge-auto-order.json` scenario raising 3 auto orders,
discharging 2 beds and cancelling 1 over a seeded run, and the
`discharge-auto-order-cancel.json` scenario cancelling one auto
order in a storm and raising a fresh one when the bed is ready
again. Discharge-timing tests cover
an auto order measuring ready-to-order 0 s and ready-to-discharge
equal to the lead time, a scheduled order placed before its bed
was ready having no ready-to-order time but a measured
ready-to-discharge time, a delayed discharge's ready-to-discharge
time including the cleaning wait, an order for a bed that never
flagged ready having no timing, a cancelled order keeping no
ready-to-discharge time and not counting among the measured
orders, the timing aggregates in the
snapshot and the run summary, and the
`discharge-auto-order.json` scenario reporting 2 measured orders
with a mean ready-to-order time of 0.0 s and a mean and max
ready-to-discharge time of 5.0 s. Per-auto-order lead-time tests
cover an override shortening an auto order's lead time while the
planner default still governs scheduled orders, no override
falling back to the planner default, validation of the override
value and of a bad scenario value, the override in the readiness
summary and the run summary, and the
`discharge-auto-order-lead-time.json` scenario raising 3 auto
orders and discharging 3 beds with a mean ready-to-discharge time
of 2.0 s. NEWS2 tests cover every component's band boundaries, the
aggregate risk levels and the red-score rule, a stable bed scoring
low and a hypoxic bed scoring medium on a red SpO2 score, the score
never adding an alarm to the alarm list, an alarm storm pushing a
febrile patient to high risk with the episode recording its peak
score and clearing after the storm, a hypoxic patient staying
escalated, a discharge closing an open episode, no score while a
bed is offline or unadmitted, the early-warning summary in
snapshots, the `GET /news2` endpoint (503 while partitioned), and
WebSocket frames, the run summary carrying the early-warning
totals, and the `news2.json` scenario raising 3 episodes over a
seeded run (a medium one on the hypoxic bed, a medium and a high
one on the febrile bed, the high one peaking at 11). Oxygen
tests cover the Scale 2 band boundaries and Scale 1 staying
unchanged, the score reporting which SpO2 table it used, the
reading and early-warning summary carrying the oxygen flag and
count, oxygen changing the score and never the vitals or the
alarms (identical signs and alarm lists with and without it over
a seeded 40-tick run), a new admission resetting the flag (and
an admission explicitly on oxygen keeping it), validation of a
bad flag, and the `oxygen.json` scenario raising 3 episodes over
a seeded run with 2 patients on oxygen. ACVPU tests cover the
consciousness bands (Alert 0, anything else 3) and validation of
bad levels, the sixth component in the score and a non-Alert
patient reaching medium risk on the consciousness red score
alone, the reading and early-warning summary carrying the level
and the ward not-Alert count, consciousness changing the score
and never the vitals or the alarms (identical signs and alarm
lists with and without it over a seeded 40-tick run), a new
admission resetting to Alert (and an admission explicitly
non-Alert keeping it), and the `news2-acvpu.json` scenario raising
3 episodes over a seeded run with 3 patients not Alert.
Consciousness-dynamics tests cover validation of the dynamics
config (including the `true` shorthand and bad thresholds), a
recovering patient stepping up one level on a clock (pain to
voice to confusion to Alert at 2 s intervals, episode closing
when they reach Alert), a deteriorating patient stepping down
one level at a time to Unresponsive and staying there, dynamics
never changing the vitals or alarms (identical signs and alarm
lists with and without them over a seeded 40-tick run), dynamics
off by default and with thresholds longer than the run, a new
admission clearing the consciousness history while the bed's
dynamics config still applies, and the
`news2-acvpu-dynamics.json` scenario raising 5 episodes and
recording 7 consciousness changes over a seeded run (the hypoxic
bed sliding to Unresponsive, two patients recovering to Alert),
with the changes carried by the `GET /news2` endpoint and
WebSocket frames. NEWS2-trend tests cover the jump and creep
rules on synthetic histories (including a one-point wobble not
counting as a trend, and flat, falling, and empty histories),
validation of the trend config and of bad scenario values, a
trend alert opening on a jump under an alarm storm and closing
when the storm ends, a discharge closing an open trend alert,
the trend and its alerts carried by the history detail, the
early-warning summary, snapshots, and the `GET /news2/history`
endpoint, the trend never adding an alarm to the alarm list,
and the `news2-trend.json` scenario raising 3 trend alerts over
a seeded run (a jump alert on the febrile bed peaking at 11 with
a rise of 6, a creep and a jump alert on the hypoxic bed), with
the run summary carrying the trend totals. NEWS2-response tests
cover a response landing 30 s after an escalation raises with an
adequate roster, an episode clearing before its response is due
staying unresponded, a thin roster (no nurse on nights) slowing
the response to 120 s and leaving it pending, a discharge before
the response closing the episode unresponded, a response due on
the very tick the risk returns to low still landing, and the
`news2-response.json` scenario (2 responded, 1 unresponded, mean
30.0 s) with the run summary carrying the response totals. Trend-alert-hook
tests cover validation of the hook config (including bad URLs, a
non-callable callback, and bad timeouts), hooks off by default with the
alert recording no invocation, a callback receiving the alert payload
exactly once per alert, a callback that raises being caught with the
tick completing and the failure counted, a webhook POST reaching a
local stub server with the alert payload as JSON, a webhook to a dead
port failing without stopping the ward and being counted, a slow
webhook never blocking the tick, and the `news2-trend-hooks.json`
scenario POSTing all 3 alerts to a stub server with the run summary
carrying the hook totals. Webhook-retry tests cover validation of
the retry config, a webhook that 500s twice landing on the third
attempt with 2 retries recorded and the alert ending delivered, a
webhook that 500s forever giving up after 3 attempts with the
alert ending failed, a connection error retried once, retries
never blocking the tick, an escalation webhook retried the same
way, a failing callback not retried, no hooks recording
not-invoked, and the `news2-trend-hooks-retry.json` scenario
delivering all 3 alerts after 2 retries each with the run summary
carrying the retry totals. Escalation-hook tests cover validation
of the hook config, hooks off by default with the episode
recording no invocation, a callback receiving the escalation
payload exactly once when the episode opens, a callback that
raises being caught with the tick completing and the failure
counted, a webhook POST reaching a local stub server with the
escalation payload as JSON, a webhook to a dead port failing
without stopping the ward and being counted, and the
`news2-escalation-hooks.json` scenario POSTing both escalations
to a stub server with the run summary carrying the hook totals.
Missed-dose-hook tests cover validation of the hook config, hooks
off by default with the dose's history entry recording no
invocation, a callback receiving the missed-dose payload exactly
once per missed dose (with the staffing reason when the grace
window expired and the stockout reason when the pharmacy was
out), a callback that raises being caught with the tick
completing and the failure counted, a webhook POST reaching a
local stub server with the missed-dose payload as JSON, a webhook
to a dead port failing without stopping the ward and being
counted, a given dose firing nothing, and the
`missed-dose-hooks.json` scenario POSTing both missed doses to a
stub server with the run summary carrying the hook totals.
NEWS2-staffing-escalation tests cover validation of the
escalation config (including bad thresholds, extra-nurse counts,
and cooldowns), the escalation off by default with the load
factor unchanged and no episode flagged, extra nurses lowering
the load factor and the patients-per-nurse ratio at the
`Staffing` level, an escalation raising at the threshold with
the extra nurse applied, the load factor falling, and both high
episodes flagged (and medium ones not), no escalation below the
threshold, the cooldown holding the escalation after the count
drops and then standing it down with the load factor returning,
a second storm before the cooldown expires cancelling the
stand-down without raising a second escalation, the escalation
in snapshots, the `GET /staffing` endpoint (503 while
partitioned), and the run summary, and the
`news2-staffing-escalation.json` scenario raising 1 escalation
at 5 s with the load factor falling from 2.0 to 1.0 over a seeded
run. Oxygen-outage-hook tests cover validation of the hook
config, hooks off by default with the outage still starting,
hitting the floor, and ending and each event recording no
invocation, a callback receiving the start, floor-hit, and end
payloads exactly once each (the floor hit firing once while the
patient sits on the floor, and again for a second outage once
the deficit has recovered), a callback that raises being caught
with the tick completing and the failure counted, a webhook POST
reaching a local stub server with the event payloads as JSON, and
the `oxygen-outage-hooks.json` scenario POSTing all 4 events to
a stub server with the run summary carrying the event count and
the hook totals. Network-outage tests cover validation of the
network config (including the default 300-reading cap and bad
caps), readings flagged undelivered and buffered while the link
is down, the backlog cap dropping the oldest readings (the last
10 of 30 buffered with a cap of 10), the backlog syncing at once
on the first tick after the outage ends, alarms raised while
down counting as undelivered and syncing with the backlog, a
bed the outage does not target keeping on delivering, a seeded
run reproducing exactly, a new admission starting with an empty
backlog and fresh counters while an outage still running buffers
the new patient again, the network-outage summary in snapshots,
the `GET /network-outage` endpoint (200, and 503 while
partitioned) and WebSocket frames, the run summary carrying the
network-outage totals, and the `network-outage.json` scenario
buffering 30 readings a bed, dropping 20 a bed, syncing 10 a
bed at 35 s, and delivering 5 undelivered alarms from the
hypoxic bed over a seeded run. Network-outage-hooks tests cover
validation of the hook config, hooks off by default with the
events still recorded, a callback firing once on start and once
on end with the outage window, the targeted beds, and the
backlog cap, the start and end firing again for a second outage,
a callback that raises being caught with the tick completing and
the failure counted, a webhook POST reaching a local stub server
with the event payloads as JSON, and the
`network-outage-hooks.json` scenario POSTing both events to a
stub server with the run summary carrying the event count and
the hook totals.

## Roadmap

- Patient acuity model (acuity 1-4 driving vitals volatility and
  alarm rates) — done in v0.6.0
- Staffing/shift model (nurse-to-patient ratios affecting alarm
  response times) — done in v0.7.0
- Bed turnover (discharges and new admissions refilling beds) — done
  in v0.8.0
- Medication administration (scheduled doses, staffing-driven late
  and missed doses with missed-dose alarms, interaction warnings) —
  done in v0.9.0
- Pharmacy stockouts (a chaos event that makes a medication
  unavailable, skipping due doses, recording them as `stockout` in
  the dose history and metrics, and flagging a `missed_dose` alarm) —
  done in v0.10.0
- Triage / ED intake queue (patients arrive with acuity, wait in an
  intake queue, are admitted to beds as they free up with critical
  patients first, or diverted when the queue is full, with queue
  metrics and a `GET /triage` endpoint) — done in v0.11.0
- Triage wait-time alarms (per-acuity wait thresholds, an alarm
  raised when a waiting patient passes their threshold and cleared
  on admission, with alarm history and active/raised counts in the
  triage summary and `GET /triage`) — done in v0.12.0
- Walk-in / Poisson arrivals (arrivals driven by a Poisson process
  with a flat or hour-of-day rate, seeded so runs are reproducible,
  feeding the triage queue and bed allocation, with the arrival rate
  in the triage and run summaries) — done in v0.13.0
- Per-hour arrival metrics (every arrival bucketed by ward clock
  hour in the triage summary, diverted arrivals included, with the
  per-hour counts and the configured hourly rates carried into the
  run summary) — done in v0.14.0
- Live arrivals dashboard view (current arrival rate, arrivals in
  the last hour of ward time, arrivals per ward clock hour so far,
  and diversion status, in every snapshot, WebSocket frame, and a
  `GET /arrivals` endpoint, updating as arrivals happen) — done in
  v0.15.0
- ED boarding / overflow (when the intake queue is full, patients
  board in the ED up to a configured capacity instead of being
  diverted, take freed beds before queued patients, raise the same
  wait-time alarms, with boarding counts and wait metrics in the
  triage summary and live arrivals view) — done in v0.16.0
- Discharge planning (orders with a lead time, discharges delayed
  when the cleaning roster is full with the patient still monitored
  in the bed, delays recorded per order and in the ward totals, a
  `cleaning_capacity` cap, in every snapshot, WebSocket frame, a
  `GET /discharge` endpoint, and the run summary) — done in v0.17.0
- Boarding-full alarm (an episode raises on the first diversion
  while ED boarding is full, further diversions count against the
  active episode, it clears when a boarded patient is admitted, in
  the triage summary, the live arrivals view, and the run summary)
  — done in v0.18.0
- Discharge readiness (a patient flags discharge-ready when vitals
  have been stable for a configurable window and all medication
  orders are complete, in every reading, the snapshot, a
  `GET /discharge-readiness` endpoint, WebSocket frames, and the
  run summary) — done in v0.19.0
- Discharge-readiness-driven auto orders (when `auto_order` is on,
  the first tick a bed is flagged discharge-ready the ward raises
  a discharge-planning order for it, marked `"source": "auto"`,
  one per stay and never a duplicate while a live order covers
  the bed, in the discharge summary, the per-bed readiness
  detail, and the run summary) — done in v0.20.0
- Discharge paperwork timing (per order: when its bed was first
  flagged ready, ready-to-order and ready-to-discharge times,
  with the cleaning delay included in the latter, and summary
  aggregates over the measured orders, in the discharge summary,
  every snapshot, WebSocket frame, `GET /discharge`, and the run
  summary) — done in v0.21.0
- Per-auto-order lead-time override (`auto_order_lead_time_s`
  on the discharge-readiness config, honoured only by the
  auto-order path while scheduled and manual orders keep the
  planner default, surfaced in the readiness summary, every
  snapshot, WebSocket frame, `GET /discharge-readiness`, and the
  run summary) — done in v0.22.0
- NEWS2 early-warning scoring (a NEWS2 score on every reading
  with per-parameter components, aggregate risk, and the red-score
  rule, deterioration episodes with raised/cleared times and peak
  score and risk, in every snapshot, WebSocket frame, a
  `GET /news2` endpoint, and the run summary; consciousness not
  scored and SpO2 on Scale 1 only, documented as limitations;
  the score never touches the alarm list) — done in v0.23.0
- Oxygen therapy and NEWS2 Scale 2 (a per-patient `on_oxygen`
  flag in the scenario, SpO2 scored on Scale 2 when on oxygen
  and Scale 1 when not, the scale named in every score, the flag
  in every reading and the early-warning summary, a new admission
  starting off oxygen; oxygen is scoring only and does not
  change the vitals, documented as a limitation) — done in v0.24.0
- Consciousness (ACVPU) as NEWS2's sixth parameter (a per-patient
  `consciousness` level in the scenario — alert, confusion, voice,
  pain, unresponsive — Alert scoring 0 and anything else 3, the
  level in every reading and the early-warning summary with a ward
  not-Alert count, a new admission starting Alert; consciousness
  is a fixed state that does not change over a run, documented as
  a limitation) — done in v0.25.0
- Consciousness dynamics (a per-patient `consciousness_dynamics`
  config — `deteriorate_after_s` / `recover_after_s`, or `true`
  for the defaults — stepping the ACVPU level one level at a time
  on a clock driven by the vitals-only NEWS2 risk, down while the
  vitals risk is medium or high and up while it is low, every
  change recorded with its time in the early-warning summary and
  scored in the same tick it happens, in every snapshot, WebSocket
  frame, a `GET /news2` endpoint, and the run summary; off by
  default, deterministic and never changing the vitals or alarms)
  — done in v0.26.0
- NEWS2 score history (every score this stay recorded per bed —
  time, score, risk, red-score flag, SpO2 scale, components, and
  consciousness — one entry per fresh reading, stale ticks
  recording nothing, capped at 1000 entries per bed and cleared on
  a new admission, in a `GET /news2/history` endpoint for the ward
  or one bed with `?bed=N`, and per-bed history totals — ticks
  scored, peak score and risk, ticks at each risk level — in the
  run summary) — done in v0.27.0
- NEWS2 trend / rate-of-change alerts (a rising score raises a
  trend alert, an episode with raised/cleared times and peak score
  and rise — by the jump rule, a rise of `delta` within the
  trailing `window_s` seconds, or the creep rule, a net rise of
  `min_rise` over the last `trend_ticks` ticks with more rises than
  falls, configurable per ward with `news2_trend` in the scenario
  — with the current trend and the alerts in the early-warning
  summary, `GET /news2/history`, every snapshot, WebSocket frame,
  and the run summary; the trend never touches the vital-sign
  alarm list) — done in v0.28.0
- NEWS2 response timing (every deterioration episode records
  the response NEWS2 calls for at the risk it raised at, when
  it was due, when it landed, and how long it took — due 30 s
  after the escalation raises with an adequate roster, times
  the staffing load factor at the moment it raised, so a thin
  roster or a handover stretches it like an alarm ack; an
  episode that closes before its response is due keeps nulls,
  and a response due on the very tick the risk returns to low
  still lands — with the responded/unresponded/pending counts
  and the mean and longest time to respond in the early-warning
  summary, every snapshot, WebSocket frame, `GET /news2`, and
  the run summary; the response is a scheduled arrival, not a
  modelled intervention, and never touches the vital-sign alarm
  list) — done in v0.29.0
- NEWS2 trend alert hooks (when a trend alert fires, a configured
  webhook URL gets the alert payload POSTed to it in a daemon
  thread — non-blocking, best effort, failures logged and counted,
  never fatal — and/or an in-process Python callback is called in
  the raising tick, with a raising callback caught and counted; each
  fired alert records whether the hook was invoked, and the
  early-warning summary, every snapshot, WebSocket frame,
  `GET /news2` and `GET /news2/history`, and the run summary carry
  the hook totals; off by default, configured per ward with
  `trend_alert_hooks` in the scenario) — done in v0.30.0
- NEWS2 escalation hooks (when a deterioration episode opens — a
  patient's NEWS2 risk leaving low — the ward's configured
  webhook URL gets an `escalation` event payload POSTed to it in a
  daemon thread and/or an in-process Python callback is called in
  the opening tick, reusing the trend-alert hook machinery, best
  effort and never fatal; each episode records whether the hook
  was invoked, and the early-warning summary, every snapshot,
  WebSocket frame, `GET /news2`, and the run summary carry the
  escalation-hook totals; off by default, configured per ward
  with `escalation_hooks` in the scenario) — done in v0.31.0
- Webhook delivery retries (a failed webhook POST is retried with
  exponential backoff, up to `max_retries` retries with a
  `retry_backoff_s` base delay that doubles after each failed
  attempt, in the same daemon thread so the ward tick is never
  blocked; a 2xx response counts as delivered, anything else as
  a failed attempt; each alert and episode records `hook_retries`
  and `hook_final_status`, and the ward hook totals carry retries
  and deliveries; callbacks that raise are not retried) — done
  in v0.32.0
- Boarding-full alarm hooks (when a boarding-full alarm episode
  raises — a patient diverted while ED boarding is full — the ward's
  configured webhook URL gets a `boarding_full_alarm` event payload
  POSTed to it in a daemon thread and/or an in-process Python callback
  is called in the raising tick, reusing the NEWS2 hook machinery,
  best effort and never fatal; each episode records whether the hook
  was invoked, and the triage summary, every snapshot, WebSocket
  frame, `GET /triage`, and the run summary carry the
  boarding-full-hook totals; off by default, configured per ward
  with `boarding_full_hooks` in the scenario) — done in v0.33.0
- Wait-time alarm hooks (when a wait-time alarm raises — a waiting
  patient passing their acuity's wait threshold — the ward's
  configured webhook URL gets a `wait_time_alarm` event payload
  POSTed to it in a daemon thread and/or an in-process Python
  callback is called in the raising tick, reusing the NEWS2 hook
  machinery, best effort and never fatal; each alarm event records
  whether the hook was invoked, and the triage summary, every
  snapshot, WebSocket frame, `GET /triage`, and the run summary
  carry the wait-time-hook totals; off by default, configured per
  ward with `wait_time_hooks` in the scenario) — done in v0.34.0
- Missed-dose hooks (when a dose is missed — its grace window
  expiring before the ward could give it — or skipped because the
  pharmacy was out of that medication, the ward's configured webhook
  URL gets a `missed_dose` event payload POSTed to it in a daemon
  thread and/or an in-process Python callback is called in the
  recording tick, reusing the NEWS2 hook machinery, best effort and
  never fatal; each missed dose's history entry records whether the
  hook was invoked, and the medication summary, every snapshot,
  WebSocket frame, `GET /meds`, and the run summary carry the
  missed-dose-hook totals; off by default, configured per ward with
  `missed_dose_hooks` in the scenario) — done in v0.35.0
- NEWS2-driven staffing escalation (when the number of
  deterioration episodes open at high NEWS2 risk reaches a
  configurable threshold, the ward calls in extra nurses — the
  effective roster grows, so the load factor falls and alarms are
  acknowledged faster, vitals checks run on time, and escalation
  responses are due sooner; the escalation holds for a configurable
  cooldown after the count drops below the threshold before
  standing down, so a ward hovering at the threshold does not flap;
  every escalation is recorded with raised/cleared times, the open-high
  count at raise and at its worst, and the beds involved, each open
  high episode is flagged as covered, and the state rides in the
  staffing summary — every snapshot, WebSocket frame, `GET /staffing`,
  and the run summary; off by default, configured per ward with
  `news2_staffing_escalation` in the scenario) — done in v0.36.0
- Discharge-readiness hooks (when a patient's discharge-ready flag
  flips — to ready or back to not-ready — the ward's configured
  webhook URL gets a `readiness_flip` event payload POSTed to it in
  a daemon thread and/or an in-process Python callback is called in
  the flipping tick, reusing the NEWS2 hook machinery, best effort
  and never fatal; the payload carries the new state, when it
  flipped, how long the vitals have been stable, whether the
  medication orders are complete, and the NEWS2 score at the flip;
  a bed that stays ready fires once, not once a tick, and a
  discharge resets the flag silently; each flip event records
  whether the hook was invoked, and the readiness summary, every
  snapshot, WebSocket frame, `GET /discharge-readiness`, and the run
  summary carry the flip totals and the hook totals; off by default,
  configured per ward with `discharge_readiness_hooks` in the
  scenario) — done in v0.37.0
- Readiness-driven cancellation of auto orders (when `auto_order`
  is on, a live auto order is cancelled the first tick its bed
  stops being discharge-ready — an alarm restarted the stability
  clock, or a dose became outstanding — stamped with when it was
  withdrawn and why (`cancelled_t`, `cancel_reason` `"not_ready"`,
  counted as `auto_cancelled` in the discharge summary); manual
  and scheduled orders are never cancelled this way, and a bed
  whose auto order was cancelled gets a fresh one when it flags
  ready again; every order now also records when and why it was
  cancelled when the patient already left, `cancel_reason`
  `"patient_left"`) — done in v0.38.0
- NEWS2 discharge priority (a view ranking the discharge-ready
  beds by NEWS2, lowest first, so the safest patient to send home
  is at the top, ranked by the score at the flip that made the bed
  ready with ties by earliest flip, each entry carrying the NEWS2
  at the flip and the current score, when it flipped, and how long
  it has been ready; it ranks only — a bed ready at NEWS2 6 still
  lists, last, because readiness has no NEWS2 gate; in every
  snapshot, WebSocket frame, a `GET /discharge-priority` endpoint,
  and the run summary) — done in v0.39.0
- Discharge-priority hooks (when the discharge-priority order
  changes — a bed becoming ready, a ready bed leaving, or the
  ranking reordering — the ward's configured webhook URL gets a
  `discharge_priority_changed` event payload POSTed to it in a
  daemon thread and/or an in-process Python callback is called in
  the changing tick, reusing the NEWS2 hook machinery, best effort
  and never fatal; the payload carries the new ordered bed list in
  the same shape as `GET /discharge-priority` serves it, plus the
  order it replaces; a tick where the order is unchanged fires
  nothing; each change event records whether the hook was invoked,
  and the priority summary, every snapshot, WebSocket frame,
  `GET /discharge-priority`, and the run summary carry the change
  totals and the hook totals; off by default, configured per ward
  with `discharge_priority_hooks` in the scenario) — done in
  v0.40.0
- Per-bed discharge-priority history (every time the ranked
  order changes, each bed whose rank moved records one history
  entry — the tick, its new 1-based rank, null when it drops
  out, and the NEWS2 at the flip that had made it ready — grouped
  per bed as `"rank_history"` with a `"rank_changes"` total, in
  `GET /discharge-priority`, every snapshot, WebSocket frame,
  and the run summary; a bed whose rank did not change records
  nothing, so a steady ward logs one entry per bed) — done in
  v0.41.0
- Poisson arrival-rate ramp-up (a `ramp` in the `poisson` block —
  `from_per_hour` rising linearly to `to_per_hour` over `over_s`
  seconds from `at`, `over_s` 0 stepping the rate instead — so an
  ED load builds up over a shift instead of switching on at a flat
  rate or jumping hour to hour; mutually exclusive with
  `rate_per_hour` and `hourly_rates`, read off elapsed time rather
  than the ward clock hour, seeded so runs are reproducible, with
  the ramp config in the triage summary, the live arrivals view's
  current rate tracking it, and the run summary) — done in v0.42.0
- Auto orders in NEWS2 priority order (when several beds flag
  discharge-ready on the same tick, their auto orders are raised
  in the discharge-priority order — safest first, by NEWS2 at the
  flip — instead of bed order, so the safest patient is first in
  line when a cleaning slot is scarce; the ordering applies
  within a tick only, scheduled and manual orders are untouched,
  and queued discharges still start cleaning in expected-time
  order) — done in v0.43.0
- Queued cleaning in NEWS2 priority order (a discharge waiting
  for a cleaning slot starts cleaning in discharge-priority
  order — safest first, by NEWS2 at the flip that made the bed
  ready — not in expected-time order, so among patients delayed
  by the same backlog the safest patient gets the next slot even
  when their discharge was due later; a bed that never flagged
  ready waits behind every ready bed; the queue is visible in
  the discharge summary as `cleaning_queue` and in the run
  summary) — done in v0.44.0
- Slow sensor drift (a `sensor_drift` chaos event grows a
  per-vital bias by `rate * dt` every tick it is active, so the
  reported reading creeps away from the patient's true vitals
  and the NEWS2 score climbs gradually instead of jumping, with
  the bias persisting after the event ends and cleared only on a
  new admission; the bias rides in every reading, a
  `"sensor_drift"` object in every snapshot, WebSocket frame, a
  `GET /sensor-drift` endpoint, and the run summary) — done in
  v0.45.0
- Staff shortage (a `staff_shortage` chaos event takes staff off
  the effective roster for a window — a nurse calling in sick
  mid-shift — so the nurse-to-patient ratio rises and the load
  factor, alarm acknowledgement, vitals checks, and medication
  timing all slow exactly as a thin roster would, with
  overlapping events adding up and the whole roster lost leaving
  the no-nurse factor; the current shortage rides in the
  staffing summary — every snapshot, WebSocket frame,
  `GET /staffing`, and the run summary) — done in v0.46.0
- Bed blocker (a `bed_blocker` chaos event takes a bed out of use
  for a window — awaiting a porter, an isolation clean, or an
  equipment fault — so it cannot take a new admission and its
  patient cannot be discharged until the block clears, with a
  discharge attempted while blocked held until the block ends
  and the wait recorded as a discharge delay; a blocked bed
  reports state `"blocked"` in the turnover summary, and the
  block state rides in every snapshot, WebSocket frame, a
  `GET /bed-blocker` endpoint, and the run summary) — done in
  v0.47.0
- Oxygen outage (an `oxygen_outage` chaos event fails the ward's
  oxygen supply for a window, so a patient on oxygen really
  desaturates — losing `rate` SpO2 points a second down to
  `floor`, recovering at `recovery_rate` once the supply returns
  — with the low_spo2 alarm, the NEWS2 score, trend alerts, and
  escalations all responding exactly as they would to a patient
  genuinely deteriorating, while a patient not on oxygen is
  untouched; the deficit rides in every reading as
  `"oxygen_deficit"`, an `"oxygen_outage"` object in every
  snapshot, WebSocket frame, a `GET /oxygen-outage` endpoint,
  and the run summary) — done in v0.48.0
- Power outage (a `power_outage` chaos event fails the ward's
  mains power for a window, so every target monitor runs on
  battery backup for `battery_s` seconds — still emitting
  readings, flagged `"on_battery"` — and then goes dark until
  power returns and it has rebooted for `reboot_s` seconds, with
  alarms and NEWS2 frozen while the monitor is dark and the
  patient's vitals walking on unseen; a dark bed appears offline
  with `"power_dark": true`, and the outage state rides in every
  snapshot, WebSocket frame, a `GET /power-outage` endpoint, and
  the run summary) — done in v0.49.0
- Oxygen-outage hooks (when an oxygen outage starts or ends — a
  configured webhook URL gets an `oxygen_outage_started` /
  `oxygen_outage_ended` event payload POSTed to it, and when a
  patient on oxygen first hits the outage's SpO2 floor a
  configured webhook URL gets an `oxygen_spo2_floor_hit` payload
  POSTed to it, or an in-process callback is called with the same
  payload in the firing tick, so a hook can escalate on the floor
  hit; one floor hit per patient per outage, re-armed when the
  deficit recovers to zero; reusing the NEWS2 hook machinery,
  best effort and never fatal; each event records whether the hook
  was invoked, and the oxygen-outage summary carries the event
  history and the oxygen-outage-hook totals, in every snapshot,
  WebSocket frame, a `GET /oxygen-outage` endpoint, and the run
  summary; off by default, configured per ward with
  `oxygen_outage_hooks` in the scenario) — done in v0.50.0
- Power-outage hooks (when a power outage starts or ends — a
  configured webhook URL gets a `power_outage_started` /
  `power_outage_ended` event payload POSTed to it, or an
  in-process callback is called with the same payload in the
  firing tick, so a hook can escalate on the mains failing; one
  start and one end per outage, re-armed for a second outage;
  reusing the NEWS2 hook machinery, best effort and never
  fatal; each event records whether the hook was invoked, and
  the power-outage summary carries the event history and the
  power-outage-hook totals, in every snapshot, WebSocket frame,
  a `GET /power-outage` endpoint, and the run summary; off by
  default, configured per ward with `power_outage_hooks` in
  the scenario) — done in v0.51.0
- Sensor-drift hooks (when a sensor-drift event starts or ends —
  a configured webhook URL gets a `sensor_drift_started` /
  `sensor_drift_ended` event payload POSTed to it, or an
  in-process callback is called with the same payload in the
  firing tick, so a hook can escalate on the drift starting; one
  start and one end per drift, re-armed for a second drift;
  reusing the NEWS2 hook machinery, best effort and never
  fatal; each event records whether the hook was invoked, and
  the sensor-drift summary carries the event history and the
  sensor-drift-hook totals, in every snapshot, WebSocket frame,
  a `GET /sensor-drift` endpoint, and the run summary; off by
  default, configured per ward with `sensor_drift_hooks` in
  the scenario) — done in v0.52.0
- Bed-blocker hooks (when a bed-blocker event starts or ends —
  a configured webhook URL gets a `bed_blocker_started` /
  `bed_blocker_ended` event payload POSTed to it, or an
  in-process callback is called with the same payload in the
  firing tick, so a hook can escalate on the bed going out of
  use; one start and one end per block, re-armed for a second
  block; reusing the NEWS2 hook machinery, best effort and
  never fatal; each event records whether the hook was invoked,
  and the bed-blocker summary carries the event history and
  the bed-blocker-hook totals, in every snapshot, WebSocket
  frame, a `GET /bed-blocker` endpoint, and the run summary;
  off by default, configured per ward with
  `bed_blocker_hooks` in the scenario) — done in v0.53.0
- Network outage (a `network_outage` chaos event cuts the
  ward's link to the central station / EHR for a window, so the
  monitors keep taking readings — flagged `"delivered": false`
  and buffered in a per-bed backlog capped at `backlog_cap`
  readings, the oldest dropping off when it fills — and alarms
  raised while down count as undelivered instead of reaching
  the dashboard, and on recovery the backlog syncs at once: the
  buffered readings and the undelivered alarms are delivered on
  the first tick after the outage ends; the outage state rides
  in every reading, a `"network_outage"` object in every
  snapshot, WebSocket frame, a `GET /network-outage` endpoint,
  and the run summary) — done in v0.54.0
- Medication stockout (a `medication_stockout` chaos event runs
  the pharmacy out of a named medication for a window, so doses
  of it that fall due are skipped — recorded with status
  `stockout` and flagged with a `missed_dose` alarm, like a
  plain `stockout` — and the patients who actually miss a dose
  drift: their true vitals move by the configured `drift` rates
  per second while the stock is out, so the alarms, the NEWS2
  score, trend alerts, and escalations all respond, and once
  the stock returns the drift recovers at `recovery_rate` per
  second; a patient with no dose due inside the window never
  drifts; the drift rides in every reading, a
  `"medication_stockout"` object in every snapshot, WebSocket
  frame, a `GET /medication-stockout` endpoint, and the run
  summary) — done in v0.55.0
- Network-outage hooks (when a network outage starts or ends —
  a configured webhook URL gets a `network_outage_started` /
  `network_outage_ended` event payload POSTed to it, or an
  in-process callback is called with the same payload in the
  firing tick, so a hook can escalate on the link to the central
  station failing; one start and one end per outage, re-armed
  for a second outage; reusing the NEWS2 hook machinery, best
  effort and never fatal; each event records whether the hook
  was invoked, and the network-outage summary carries the event
  history and the network-outage-hook totals, in every snapshot,
  WebSocket frame, a `GET /network-outage` endpoint, and the run
  summary; off by default, configured per ward with
  `network_outage_hooks` in the scenario) — done in v0.56.0
- Medication-stockout hooks (when a medication stockout starts
  or ends — a configured webhook URL gets a
  `medication_stockout_started` / `medication_stockout_ended`
  event payload POSTed to it, or an in-process callback is
  called with the same payload in the firing tick, so a hook can
  escalate on the pharmacy running out of a drug; one start and
  one end per stockout, re-armed for a second stockout; reusing
  the NEWS2 hook machinery, best effort and never fatal; each
  event records whether the hook was invoked, and the
  medication-stockout summary carries the event history and the
  medication-stockout-hook totals, in every snapshot, WebSocket
  frame, a `GET /medication-stockout` endpoint, and the run
  summary; off by default, configured per ward with
  `medication_stockout_hooks` in the scenario) — done in v0.57.0
- Pump failure (a `pump_failure` chaos event stops a bedside
  infusion pump for a window — an occlusion, a dead battery, a
  door left open — so a patient with an infusion running drifts
  off their drug: their true vitals move by the configured
  `drift` rates per second while the pump is down, so the alarms,
  the NEWS2 score, trend alerts, and escalations all respond, and
  a `pump_failure` alarm raises until the pump restarts; a bed
  with no infusion running has no pump to fail and is untouched;
  once the pump restarts the drift recovers at `recovery_rate`
  per second; the drift rides in every reading, a
  `"pump_failure"` object in every snapshot, WebSocket frame, a
  `GET /pump-failure` endpoint, and the run summary) — done in
  v0.58.0
- Pump-failure hooks (when an infusion pump fails or restarts —
  a configured webhook URL gets a `pump_failure_started` /
  `pump_failure_ended` event payload POSTed to it, or an
  in-process callback is called with the same payload in the
  firing tick, so a hook can escalate on the infusion stopping;
  one start and one end per failure, re-armed for a second
  failure; reusing the NEWS2 hook machinery, best effort and
  never fatal; each event records whether the hook was invoked,
  and the pump-failure summary carries the event history and
  the pump-failure-hook totals, in every snapshot, WebSocket
  frame, a `GET /pump-failure` endpoint, and the run summary;
  off by default, configured per ward with `pump_failure_hooks`
  in the scenario) — done in v0.59.0
- Lab-result delay (a `lab_delay` chaos event makes the lab run
  slow for a window, so a result due inside it lands `delay_s`
  seconds late — a `lab_overdue` alarm raises while a result is
  past due and clears when it lands, and a result still pending
  is an outstanding order, so the patient is not discharge-ready
  until every result is back; the delay is applied once per
  event, overlapping events add up, and the lab state rides in
  every reading, a `"lab_delay"` object in every snapshot,
  WebSocket frame, a `GET /lab-delay` endpoint, and the run
  summary) — done in v0.60.0
- Lab-delay hooks (when the lab starts running slow or returns
  to normal — a configured webhook URL gets a
  `lab_delay_started` / `lab_delay_ended` event payload POSTed
  to it, or an in-process callback is called with the same
  payload in the firing tick, so a hook can warn the discharge
  planner that results are going to be late; one start and one
  end per delay, re-armed for a second delay; reusing the NEWS2
  hook machinery, best effort and never fatal; each event
  records whether the hook was invoked, and the lab-delay
  summary carries the event history and the lab-delay-hook
  totals, in every snapshot, WebSocket frame, a `GET /lab-delay`
  endpoint, and the run summary; off by default, configured
  per ward with `lab_delay_hooks` in the scenario) — done in
  v0.61.0
- Lab-overdue hooks (when a lab result goes overdue or lands
  after being overdue — a configured webhook URL gets a
  `lab_overdue_started` / `lab_overdue_ended` event payload
  POSTed to it, or an in-process callback is called with the
  same payload in the firing tick, so a hook can escalate on a
  result already late and on it finally landing; one start and
  one end per overdue result, re-armed for a second result
  going overdue; reusing the NEWS2 hook machinery, best effort
  and never fatal; each event records whether the hook was
  invoked, and the lab-delay summary carries the event history
  and the lab-overdue-hook totals, in every snapshot, WebSocket
  frame, a `GET /lab-delay` endpoint, and the run summary; off
  by default, configured per ward with `lab_overdue_hooks` in
  the scenario) — done in v0.62.0
- Ventilator failure (a `ventilator_failure` chaos event stops
  a bedside ventilator for a window — a circuit disconnect, a
  failed flow sensor, a power fault in the ventilator itself —
  so a patient on a ventilator drifts off support: their true
  vitals move by the configured `drift` rates per second while
  the ventilator is down, so the alarms, the NEWS2 score,
  trend alerts, and escalations all respond, and a
  `ventilator_failure` alarm raises until the ventilator
  restarts; a bed with no ventilator has no ventilator to fail
  and is untouched; once the ventilator is running again the
  drift recovers at `recovery_rate` per second; the drift rides
  in every reading, a `"ventilator_failure"` object in every
  snapshot, WebSocket frame, a `GET /ventilator-failure`
  endpoint, and the run summary) — done in v0.63.0
- Ventilator-failure hooks (when a ventilator fails or restarts
  — a configured webhook URL gets a `ventilator_failure_started`
  / `ventilator_failure_ended` event payload POSTed to it, or an
  in-process callback is called with the same payload in the
  firing tick, so a hook can escalate on the ventilator
  stopping; one start and one end per failure, re-armed for a
  second failure; reusing the NEWS2 hook machinery, best effort
  and never fatal; each event records whether the hook was
  invoked, and the ventilator-failure summary carries the event
  history and the ventilator-failure-hook totals, in every
  snapshot, WebSocket frame, a `GET /ventilator-failure`
  endpoint, and the run summary; off by default, configured per
  ward with `ventilator_failure_hooks` in the scenario) — done in
  v0.64.0
- Dialysis failure (a `dialysis_failure` chaos event stops
  a bedside dialysis machine for a window — a blood leak, a
  failed pump, a clotted dialyser — so a patient on dialysis
  drifts off renal replacement: their true vitals move by the
  configured `drift` rates per second while the machine is
  down, so the alarms, the NEWS2 score, trend alerts, and
  escalations all respond, and a `dialysis_failure` alarm
  raises until the machine restarts; a bed not on dialysis
  has no machine to fail and is untouched; once the machine
  is running again the drift recovers at `recovery_rate` per
  second; the drift rides in every reading, a
  `"dialysis_failure"` object in every snapshot, WebSocket
  frame, a `GET /dialysis-failure` endpoint, and the run
  summary) — done in v0.65.0
- Dialysis-failure hooks (when a dialysis machine fails or
  restarts — a configured webhook URL gets a
  `dialysis_failure_started` / `dialysis_failure_ended` event
  payload POSTed to it, or an in-process callback is called
  with the same payload in the firing tick, so a hook can
  escalate on the machine stopping; one start and one end
  per failure, re-armed for a second failure; reusing the
  NEWS2 hook machinery, best effort and never fatal; each
  event records whether the hook was invoked, and the
  dialysis-failure summary carries the event history and the
  dialysis-failure-hook totals, in every snapshot, WebSocket
  frame, a `GET /dialysis-failure` endpoint, and the run
  summary; off by default, configured per ward with
  `dialysis_failure_hooks` in the scenario) — done in v0.66.0
- Staff-shortage hooks (when staff call in sick or the roster
  comes whole again — a configured webhook URL gets a
  `staff_shortage_started` / `staff_shortage_ended` event payload
  POSTed to it, or an in-process callback is called with the same
  payload in the firing tick, so a hook can page the on-call
  manager on the ward going thin; one start and one end per
  shortage, re-armed for a second sick call; reusing the NEWS2
  hook machinery, best effort and never fatal; each event records
  whether the hook was invoked, and the staffing summary carries
  the event history and the staff-shortage-hook totals, in every
  snapshot, WebSocket frame, a `GET /staffing` endpoint, and the
  run summary; off by default, configured per ward with
  `staff_shortage_hooks` in the scenario) — done in v0.67.0
- Partition hooks (when the ward is cut off from the server
  or reconnects — a configured webhook URL gets a
  `partition_started` / `partition_ended` event payload POSTed
  to it, or an in-process callback is called with the same
  payload in the firing tick, so a hook can page the on-call
  manager on the ward going dark; the hook is the one channel
  that still works while the ward is cut off, because every
  HTTP endpoint returns 503 for the whole window; one start
  and one end per partition, re-armed for a second partition;
  reusing the NEWS2 hook machinery, best effort and never
  fatal; each event records whether the hook was invoked, and
  the partition summary carries the current state, the event
  history and the partition-hook totals, in every snapshot,
  WebSocket frame, a `GET /partition` endpoint, and the run
  summary; off by default, configured per ward with
  `partition_hooks` in the scenario) — done in v0.68.0
- Dropout hooks (when a monitor drops out or comes back —
  a configured webhook URL gets a `dropout_started` /
  `dropout_ended` event payload POSTed to it, or an
  in-process callback is called with the same payload in the
  firing tick, so a hook can page the on-call manager on a
  bed going dark; a dropout is per-bed, so the payload names
  the beds the event covers; one start and one end per
  dropout, re-armed for a second dropout; reusing the NEWS2
  hook machinery, best effort and never fatal; each event
  records whether the hook was invoked, and the dropout
  summary carries the current state, the event history and
  the dropout-hook totals, in every snapshot, WebSocket
  frame, a `GET /dropout` endpoint, and the run summary; off
  by default, configured per ward with `dropout_hooks` in
  the scenario) — done in v0.69.0
- Alarm-storm hooks (when the ward raises at least
  `threshold` alarms inside the trailing `window_s`
  seconds — 10 in 60 s by default, configurable per ward
  with `alarm_storm` in the scenario — a configured
  webhook URL gets an `alarm_storm_started` /
  `alarm_storm_ended` event payload POSTed to it, or an
  in-process callback is called with the same payload in
  the firing tick, so a hook can page the on-call manager
  on the ward paging faster than anyone can keep up with;
  the storm is recognised from the alarm traffic itself,
  whatever caused it, so no chaos event is needed; one
  start and one end per storm, re-armed for a second
  storm; reusing the NEWS2 hook machinery, best effort and
  never fatal; each event records whether the hook was
  invoked, and the alarm-storm summary carries the current
  state, the detection settings, the event history and the
  alarm-storm-hook totals, in every snapshot, WebSocket
  frame, a `GET /alarm-storm` endpoint, and the run
  summary; off by default, configured per ward with
  `alarm_storm_hooks` in the scenario) — done in v0.70.0
- Alarm-storm acknowledgement metrics (a storm is
  acknowledged when its last alarm is acked by the nurse on
  duty, with time-to-ack per storm, acknowledged vs
  unacknowledged storm counts, and how many storm alarms
  were still pending when it ended, in the alarm-storm
  summary, every snapshot, WebSocket frame, a
  `GET /alarm-storm` endpoint, and the run summary) — done
  in v0.71.0
- Alarm-storm acknowledged hook event (an
  `alarm_storm_acknowledged` event fires when a storm's last
  alarm is acked — in the tick the storm ends, when its
  alarms were already acked, or in the tick the last alarm
  is acked, when it ended with alarms still pending — with
  the storm's start and end, its peak and total raises, how
  many alarms were acked, when the last ack landed and how
  long that took, and the shift on duty then with how many
  nurses it had, through the same `alarm_storm_hooks`, in
  the alarm-storm summary, every snapshot, WebSocket frame,
  a `GET /alarm-storm` endpoint, and the run summary) — done
  in v0.72.0
- Per-bed acknowledgement times in the storm record (one
  entry per bed that raised a storm alarm — how many of
  that bed's storm alarms were raised, acked, and are still
  pending, when that bed's last ack landed, and how long
  that took from the storm's start, null while any of its
  alarms is still pending — in the alarm-storm summary,
  every snapshot, WebSocket frame, a `GET /alarm-storm`
  endpoint, the run summary, and the
  `alarm_storm_acknowledged` hook payload, so a dashboard
  can see which bed's alarms the nurses cleared last) —
  done in v0.73.0
- Per-bed acknowledgement totals across storms (one entry
  per bed that raised a storm alarm in any storm this run —
  how many storms it raised in, how many of its storm
  alarms were raised, acked, and are still pending, and
  the mean and longest time it took to clear a storm's
  alarms, counting only the storms it fully cleared, null
  while none of its storms has fully cleared — in the
  alarm-storm summary, every snapshot, WebSocket frame, a
  `GET /alarm-storm` endpoint, and the run summary, so a
  dashboard can see which bed is slowest to clear over a
  whole run, not just inside one storm) — done in v0.74.0
- Slowest-bed alert (a configurable mean-ack threshold on
  the alarm-storm detection config — when a bed's mean
  time to ack across the storms it fully cleared crosses
  it, the bed is listed with its mean and longest time,
  the threshold, and how many storms it raised in and
  cleared, in the alarm-storm summary, every snapshot,
  WebSocket frame, a `GET /alarm-storm` endpoint, and the
  run summary, so a dashboard hears about the bed falling
  behind instead of having to poll the totals; off by
  default, and a bed with no fully-cleared storm never
  alerts) — done in v0.75.0
- Slowest-bed alert hook event (an
  `alarm_storm_slowest_bed` event fires in the tick a bed's
  mean time to ack across the storms it fully cleared
  crosses the threshold — with the bed, its mean and
  longest time, the threshold, and how many storms it
  raised in and cleared — through the same
  `alarm_storm_hooks`, once per crossing and re-armed when
  the bed's mean drops back below the threshold, in the
  alarm-storm summary, every snapshot, WebSocket frame, a
  `GET /alarm-storm` endpoint, and the run summary) — done
  in v0.76.0
- Slowest-bed alert cleared hook event (an
  `alarm_storm_slowest_bed_cleared` event fires in the tick a
  bed's mean time to ack across the storms it fully cleared
  drops back below the threshold — with the same payload
  shape as the alert, the bed, its mean and longest time now
  below the threshold, the threshold, and how many storms it
  raised in and cleared — through the same
  `alarm_storm_hooks`, once per recovery and re-arming the
  alert, in the alarm-storm summary, every snapshot,
  WebSocket frame, a `GET /alarm-storm` endpoint, and the run
  summary) — done in v0.77.0
- Slowest-bed alert history per bed (one episode per
  crossing of the threshold, grouped per bed — when the bed
  crossed, its mean and longest time to ack then, the
  threshold, and how many storms it raised in and cleared,
  plus when it cleared and the same figures at the clearing
  tick, null while the episode is still open — in the
  alarm-storm summary, every snapshot, WebSocket frame, a
  `GET /alarm-storm` endpoint, and the run summary, so a
  dashboard can see each bed's crossings and clearings this
  run without scanning the event list) — done in v0.78.0
- Alarm-storm acknowledgement by shift (the per-storm and
  per-bed acknowledgement times broken down by the shift on
  duty when each storm was acknowledged — each bed's entry
  names the shift on duty when its last ack landed and how
  many nurses it had, so a storm that straddles a shift
  change shows which shift cleared which bed, and the run
  totals break the acknowledged storms down by shift, with
  the mean and longest time to ack for days and for nights
  — in the alarm-storm summary, every snapshot, WebSocket
  frame, a `GET /alarm-storm` endpoint, and the run summary,
  and in the `alarm_storm_acknowledged` hook payload, so a
  dashboard can see whether nights are slower than days) —
  done in v0.79.0
- Slowest-bed alerts per shift (the beds whose mean time
  to ack, over the storms they fully cleared with their
  last ack landing on a shift, is above the threshold —
  one list per shift, day then night — so a bed that is
  slow on nights but fine on days alerts only under night,
  with its mean and longest time on that shift and how
  many storms it cleared there — in the alarm-storm
  summary, every snapshot, WebSocket frame, a
  `GET /alarm-storm` endpoint, and the run summary) —
  done in v0.80.0
- Slowest-bed alert history per shift (the same slowest-bed
  alert episodes split by shift instead of by bed — one list
  per shift, day then night, oldest first, each with the bed,
  when it crossed, its mean and longest time on that shift
  then, the threshold, and how many storms it cleared there,
  plus when it cleared on that shift and the same figures at
  the clearing tick — in the alarm-storm summary, every
  snapshot, WebSocket frame, a `GET /alarm-storm` endpoint,
  and the run summary) — done in v0.81.0
- Slowest-bed alert hooks per shift (a bed crossing the
  threshold on a shift — or recovering on it — also fires a
  hook event naming that shift: an
  `alarm_storm_slowest_bed_by_shift` event in the tick it
  crosses, with the shift, the bed, its mean and longest
  time on that shift, the threshold, and how many storms it
  cleared there, and an
  `alarm_storm_slowest_bed_by_shift_cleared` event in the
  tick it recovers on that shift, with the same payload
  shape, re-arming the alert for that shift — through the
  same `alarm_storm_hooks`, once per crossing and once per
  recovery, in the alarm-storm summary, every snapshot,
  WebSocket frame, a `GET /alarm-storm` endpoint, and the
  run summary) — done in v0.82.0
- Alarm-storm summary filtered by bed, so
  `GET /alarm-storm?bed=N` returns the storms, per-bed
  acknowledgement times, and slowest-bed alerts for one bed
  only, mirroring `GET /news2/history?bed=N` (400 for a
  non-integer bed, 404 for a bed the ward does not have;
  the hook totals stay ward-wide, and snapshots, WebSocket
  frames, and the run summary keep the whole-ward summary)
  — done in v0.83.0
- Alarm-storm summary filtered by shift, so
  `GET /alarm-storm?shift=night` returns the storms, ack
  totals, and slowest-bed alerts for the shift on duty
  when each bed's last ack landed (400 for a shift that is
  not day or night, or for a bed combined with a shift;
  the hook totals stay ward-wide, and snapshots, WebSocket
  frames, and the run summary keep the whole-ward summary)
  — done in v0.84.0
- Alarm-storm summary filtered by bed and shift together,
  so `GET /alarm-storm?bed=N&shift=night` returns one
  bed's storms, ack totals, and slowest-bed alerts for one
  shift only (400 for a non-integer bed or a shift that is
  not day or night, 404 for a bed the ward does not have;
  the hook totals stay ward-wide, and snapshots, WebSocket
  frames, and the run summary keep the whole-ward summary)
  — done in v0.85.0
- Per-bed-per-shift acknowledgement totals in the run
  summary (one list per shift — day, then night — of the
  beds that fully cleared a storm's alarms with their last
  ack landing on that shift, each with how many storms it
  cleared there, how many of its storm alarms were raised
  and acked, and the mean and longest time it took to clear
  them, in the alarm-storm summary, every snapshot,
  WebSocket frame, a `GET /alarm-storm` endpoint, and the
  run summary, so a dashboard can see which bed is slowest
  on which shift over a whole run without querying each
  combination) — done in v0.86.0
- Per-shift slowest-bed alert thresholds (a
  `slowest_bed_alert_threshold_s_by_shift` on the storm
  detection config — day and/or night, each a number
  above 0 or null — so nights, with a thinner roster,
  can have a higher mean-ack threshold than days before
  a bed pages; a shift left null falls back to the
  ward-wide threshold, and a per-shift threshold alone,
  with the ward-wide threshold off, still pages its
  shift; the summary reports the resolved threshold for
  each shift, and the per-shift alerts, hook events, and
  alert history all use it, so the surfaces cannot
  disagree) — done in v0.87.0
- Per-bed slowest-bed alert thresholds (a
  `slowest_bed_alert_threshold_s_by_bed` on the storm
  detection config — bed numbers as keys, each a number
  above 0 or null — so a bed that always runs slow gets
  its own threshold instead of paging the whole ward; a
  bed left out or null falls back to the ward-wide
  threshold, and a per-bed threshold alone, with the
  ward-wide threshold off, still pages its bed, and a
  bed's own threshold also wins over a per-shift one for
  that bed's per-shift alerts; the summary reports the
  resolved threshold for each bed, and the ward-wide
  alerts, per-shift alerts, hook events, and alert
  history all use it, so the surfaces cannot disagree)
  — done in v0.88.0
- Per-bed-per-shift slowest-bed alert thresholds (a
  `slowest_bed_alert_threshold_s_by_bed_and_shift` on the
  storm detection config — bed numbers as keys, each a
  dict with `day` and/or `night`, each a number above 0
  or null — so a bed's own threshold can differ between
  day and night; a shift left null or out falls back to
  the bed's own per-bed threshold, then that shift's
  per-shift threshold, then the ward-wide one, and a
  per-bed-per-shift threshold alone, with the ward-wide,
  per-shift, and per-bed thresholds all off, still pages
  that bed on that shift, while the ward-wide alert never
  uses it, having no shift to judge by, so a bed can
  alert ward-wide while staying quiet on the shift its
  per-bed-per-shift threshold covers; the summary reports
  the resolved threshold for each bed on each shift, and
  the per-shift alerts, hook events, and alert history
  all use it, so the surfaces cannot disagree)
  — done in v0.89.0
- Per-bed-per-shift slowest-bed alert thresholds in the
  filtered alarm-storm summaries (a summary filtered to
  one bed, one shift, or one bed on one shift reports
  only the thresholds for what it names — so
  `GET /alarm-storm?bed=N&shift=night` carries only that
  bed's resolved per-bed-per-shift threshold on that
  shift, with only that bed's per-bed threshold and only
  that shift's threshold beside it — while the ward-wide
  detection threshold stays the configured one and the
  unfiltered summary, snapshots, WebSocket frames, and
  run summary keep the whole ward's)
  — done in v0.90.0
- Slowest-bed alerts by shift in the filtered
  alarm-storm summaries (a summary filtered to one
  shift, or to one bed on one shift, reports only that
  shift's slowest-bed alerts — its
  `slowest_bed_alerts_by_shift`, alert history, and
  episode count — instead of both shifts', so
  `GET /alarm-storm?shift=night` carries only the night
  alerts, consistent with the thresholds the filtered
  summary already narrowed, while the unfiltered
  summary, snapshots, WebSocket frames, and run summary
  keep both shifts')
  — done in v0.91.0
- Per-bed acknowledgement totals by shift in the
  filtered alarm-storm summaries (a summary filtered to
  one shift, or to one bed on one shift, reports only
  that shift's per-bed acknowledgement totals instead
  of both shifts', so `GET /alarm-storm?shift=night`
  carries only the night list, consistent with the
  slowest-bed alerts the filtered summary already
  narrowed, while the unfiltered summary, snapshots,
  WebSocket frames, and the run summary keep both
  shifts')
  — done in v0.92.0
- Acknowledgement totals by shift in the filtered
  alarm-storm summaries (a summary filtered to one
  shift, or to one bed on one shift, reports only that
  shift's acknowledgement totals — its
  `acknowledgement.by_shift` — instead of both shifts',
  so `GET /alarm-storm?shift=night` carries only the
  night entry, consistent with the per-bed totals the
  filtered summary already narrowed, while the
  unfiltered summary, snapshots, WebSocket frames, and
  the run summary keep both shifts')
  — done in v0.93.0
- Filtered alarm-storm summary audit (every by-shift
  map — the acknowledgement totals, per-bed
  acknowledgement totals, slowest-bed alerts, alert
  history, episode counts, and thresholds — audited
  against a run with slowest-bed episodes on both
  shifts: a filtered summary carries only the shift it
  names, with no leak of the other shift anywhere, and
  a regression test pins that for both shifts and for
  one bed on one shift, while the unfiltered summary,
  snapshots, WebSocket frames, and the run summary
  keep both shifts')
  — done in v0.94.0
- Cardiac arrest (a chaos event that stops a patient's
  heart beating effectively for a window — the heart rate,
  SpO2, and respiratory rate drift down by configured rates
  per second, so the bradycardia and low_spo2 alarms, the
  NEWS2 score, trend alerts, and escalations all respond,
  and a `cardiac_arrest` alarm raises until the arrest ends,
  with the drift recovering at a configured rate once it is
  over; any patient can arrest, so the event targets beds
  directly with no device flag to gate on; in every snapshot,
  WebSocket frame, a `GET /cardiac-arrest` endpoint, and the
  run summary)
  — done in v0.95.0
- Cardiac-arrest hooks (when an arrest starts or spontaneous
  circulation returns, the ward POSTs a
  `cardiac_arrest_started` / `cardiac_arrest_ended` event to
  a configured webhook and/or in-process callback, on the
  same best-effort, never-fatal terms as the other chaos
  hooks — with the arrest window, the beds it targets, and
  the arrest's drift and recovery config; the event history
  and hook totals in `GET /cardiac-arrest`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.96.0
- Stale-reading hooks (when a monitor freezes on its last
  reading or resumes live readings, the ward POSTs a
  `stale_started` / `stale_ended` event to a configured
  webhook and/or in-process callback, on the same
  best-effort, never-fatal terms as the other chaos hooks —
  with the stale window and the beds it covers; the event
  history and hook totals in `GET /stale`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.97.0
- Sepsis deterioration (a chaos event that sends a
  patient's infection taking hold for a window — the
  temperature, heart rate, and respiratory rate climb by
  configured rates per second while the systolic pressure
  falls, so the fever, tachycardia, tachypnea, and
  hypotension alarms, the NEWS2 score, trend alerts, and
  escalations all respond, and a `sepsis` alarm raises until
  the deterioration ends, with the drift recovering at a
  configured rate once it is over; any patient can go
  septic, so the event targets beds directly with no device
  flag to gate on; in every snapshot, WebSocket frame, a
  `GET /sepsis` endpoint, and the run summary)
  — done in v0.98.0
- Sepsis hooks (when a patient's infection takes hold or
  the patient stabilises again, the ward POSTs a
  `sepsis_started` / `sepsis_ended` event to a configured
  webhook and/or in-process callback, on the same
  best-effort, never-fatal terms as the other chaos hooks —
  with the sepsis window, the beds it covers, and the
  sepsis drift and recovery config; the event history and
  hook totals in `GET /sepsis`, every snapshot, WebSocket
  frame, and the run summary)
  — done in v0.99.0
- Anaphylaxis (a chaos event that sends a patient's
  allergic reaction taking hold for a window — the SpO2
  falls, the respiratory rate climbs, the systolic pressure
  collapses, and the heart rate climbs to compensate by
  configured rates per second, so the low_spo2, tachypnea,
  tachycardia, and hypotension alarms, the NEWS2 score,
  trend alerts, and escalations all respond, and an
  `anaphylaxis` alarm raises until the reaction ends, with
  the drift recovering at a configured rate once it is
  over; any patient can react, so the event targets beds
  directly with no device flag to gate on; in every snapshot,
  WebSocket frame, a `GET /anaphylaxis` endpoint, and the
  run summary)
  — done in v0.100.0
- Anaphylaxis hooks (when a patient's allergic reaction
  takes hold or the patient stabilises again, the ward POSTs
  an `anaphylaxis_started` / `anaphylaxis_ended` event to a
  configured webhook and/or in-process callback, on the same
  best-effort, never-fatal terms as the other chaos hooks —
  with the anaphylaxis window, the beds it covers, and the
  anaphylaxis drift and recovery config; the event history
  and hook totals in `GET /anaphylaxis`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.101.0
- Hemorrhage (a chaos event that starts a patient bleeding
  for a window — the systolic and diastolic pressures fall,
  the heart rate climbs to compensate, and the respiratory
  rate climbs by configured rates per second, so the
  hypotension, tachycardia, and tachypnea alarms, the NEWS2
  score, trend alerts, and escalations all respond, and a
  `hemorrhage` alarm raises until the bleeding is
  controlled, with the drift recovering at a configured
  rate once it is over; any patient can bleed, so the event
  targets beds directly with no device flag to gate on; in
  every snapshot, WebSocket frame, a `GET /hemorrhage`
  endpoint, and the run summary)
  — done in v0.102.0
- Hemorrhage hooks (when a patient's bleeding starts or
  the bleeding is controlled, the ward POSTs a
  `hemorrhage_started` / `hemorrhage_ended` event to a
  configured webhook and/or in-process callback, on the same
  best-effort, never-fatal terms as the other chaos hooks —
  with the hemorrhage window, the beds it covers, and the
  hemorrhage drift and recovery config; the event history
  and hook totals in `GET /hemorrhage`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.103.0
- Cold exposure (a chaos event that leaves a patient
  exposed to the cold for a window — the temperature, heart
  rate, respiratory rate, and systolic pressure fall by
  configured rates per second, so the hypothermia,
  bradycardia, and hypotension alarms, the NEWS2 score,
  trend alerts, and escalations all respond, and a
  `cold_exposure` alarm raises until the patient is
  rewarmed, with the drift recovering at a configured rate
  once it is over; any patient can be left cold, so the
  event targets beds directly with no device flag to gate
  on; in every snapshot, WebSocket frame, a
  `GET /cold-exposure` endpoint, and the run summary)
  — done in v0.104.0
- Cold-exposure hooks (when a patient is left exposed to
  the cold or the patient is rewarmed, the ward POSTs a
  `cold_exposure_started` / `cold_exposure_ended` event to
  a configured webhook and/or in-process callback, on the
  same best-effort, never-fatal terms as the other chaos
  hooks — with the cold-exposure window, the beds it
  covers, and the cold-exposure drift and recovery config;
  the event history and hook totals in
  `GET /cold-exposure`, every snapshot, WebSocket frame,
  and the run summary)
  — done in v0.105.0
- Heat exposure (a chaos event that leaves a patient
  exposed to the heat for a window — the temperature, heart
  rate, and respiratory rate climb and the systolic
  pressure falls by configured rates per second, so the
  fever and hypotension alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and a
  `heat_exposure` alarm raises until the patient is cooled,
  with the drift recovering at a configured rate once it
  is over; any patient can be left in the heat, so the
  event targets beds directly with no device flag to gate
  on; in every snapshot, WebSocket frame, a
  `GET /heat-exposure` endpoint, and the run summary)
  — done in v0.106.0
- Heat-exposure hooks (when a patient is left exposed to
  the heat or the patient is cooled, the ward POSTs a
  `heat_exposure_started` / `heat_exposure_ended` event to
  a configured webhook and/or in-process callback, on the
  same best-effort, never-fatal terms as the other chaos
  hooks — with the heat-exposure window, the beds it
  covers, and the heat-exposure drift and recovery config;
  the event history and hook totals in
  `GET /heat-exposure`, every snapshot, WebSocket frame,
  and the run summary)
  — done in v0.107.0
- Smoke inhalation (a chaos event that leaves a patient
  breathing smoke for a window — the saturation falls
  and the respiratory rate and heart rate climb by
  configured rates per second, so the low-saturation and
  tachypnea alarms, the NEWS2 score, trend alerts, and
  escalations all respond, and a `smoke_inhalation`
  alarm raises until the patient reaches clean air, with
  the drift recovering at a configured rate once it is
  over; any patient can breathe smoke, so the event
  targets beds directly with no device flag to gate on;
  in every snapshot, WebSocket frame, a
  `GET /smoke-inhalation` endpoint, and the run summary)
  — done in v0.108.0
- Smoke-inhalation hooks (when a patient starts
  breathing smoke or reaches clean air, the ward POSTs
  a `smoke_inhalation_started` /
  `smoke_inhalation_ended` event to a configured
  webhook and/or in-process callback, on the same
  best-effort, never-fatal terms as the other chaos
  hooks — with the smoke-inhalation window, the beds
  it covers, and the smoke-inhalation drift and
  recovery config; the event history and hook totals
  in `GET /smoke-inhalation`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.109.0
- Opioid overdose (a chaos event that sends a patient
  into an opioid overdose for a window — the respiratory
  rate, saturation, heart rate, and systolic pressure
  fall by configured rates per second, so the
  low-saturation, bradycardia, and hypotension alarms,
  the NEWS2 score, trend alerts, and escalations all
  respond, and an `opioid_overdose` alarm raises until
  the overdose is reversed, with the drift recovering at
  a configured rate once it is over; any patient given
  opioids can overdose, so the event targets beds
  directly with no device flag to gate on; in every
  snapshot, WebSocket frame, a `GET /opioid-overdose`
  endpoint, and the run summary)
  — done in v0.110.0
- Opioid-overdose hooks (when a patient starts
  overdosing on opioids or the overdose is reversed,
  the ward POSTs an `opioid_overdose_started` /
  `opioid_overdose_ended` event to a configured
  webhook and/or in-process callback, on the same
  best-effort, never-fatal terms as the other chaos
  hooks — with the opioid-overdose window, the beds
  it covers, and the opioid-overdose drift and
  recovery config; the event history and hook totals
  in `GET /opioid-overdose`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.111.0
- Duplicate-definition cleanup (``ward/chaos.py`` defined
  ``validate_opioid_overdose`` twice, byte-identical, the
  second copy silently shadowing the first — so an edit to
  only the first copy would have done nothing; the duplicate
  is removed, behaviour is unchanged, and a regression test
  now fails if any module in the package defines the same
  top-level function or class name twice)
  — done in v0.111.1
- Pulmonary embolism (a chaos event that lodges a clot
  in a patient's pulmonary arteries for a window — the
  heart rate and respiratory rate climb and the
  saturation and systolic pressure fall by configured
  rates per second, so the low-saturation, tachypnea,
  and hypotension alarms, the NEWS2 score, trend alerts,
  and escalations all respond, and a
  `pulmonary_embolism` alarm raises until the embolism
  is treated, with the drift recovering at a configured
  rate once it is over; any patient can throw a clot,
  so the event targets beds directly with no device
  flag to gate on; in every snapshot, WebSocket frame,
  a `GET /pulmonary-embolism` endpoint, and the run
  summary)
  — done in v0.112.0
- Pulmonary-embolism hooks (when a patient starts
  embolising or the embolism is treated, the ward
  POSTs a `pulmonary_embolism_started` /
  `pulmonary_embolism_ended` event to a configured
  webhook and/or in-process callback, on the same
  best-effort, never-fatal terms as the other chaos
  hooks — with the pulmonary-embolism window, the
  beds it covers, and the pulmonary-embolism drift
  and recovery config; the event history and hook
  totals in `GET /pulmonary-embolism`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.113.0
- Stroke (a chaos event that blocks or bursts a
  cerebral vessel in a patient's brain for a window —
  the systolic and diastolic pressures climb and the
  heart rate, respiratory rate, and saturation fall by
  configured rates per second, so the hypertension,
  bradycardia, and low-saturation alarms, the NEWS2
  score, trend alerts, and escalations all respond, and
  a `stroke` alarm raises until the stroke is treated,
  with the drift recovering at a configured rate once
  it is over; any patient can have a stroke, so the
  event targets beds directly with no device flag to
  gate on; in every snapshot, WebSocket frame, a
  `GET /stroke` endpoint, and the run summary)
  — done in v0.114.0
- Stroke hooks (when a patient starts having a
  stroke or the stroke is treated, the ward POSTs a
  `stroke_started` / `stroke_ended` event to a
  configured webhook and/or in-process callback, on
  the same best-effort, never-fatal terms as the
  other chaos hooks — with the stroke window, the
  beds it covers, and the stroke drift and recovery
  config; the event history and hook totals in
  `GET /stroke`, every snapshot, WebSocket frame,
  and the run summary)
  — done in v0.115.0
- Hypoglycemia (a chaos event that crashes a
  patient's blood glucose for a window — the heart
  rate, respiratory rate, and systolic pressure climb
  and the temperature and saturation fall by
  configured rates per second, so the tachypnea
  alarm, the NEWS2 score, trend alerts, and
  escalations all respond, and a `hypoglycemia`
  alarm raises until glucose is given, with the
  drift recovering at a configured rate once it is
  over; any patient can become hypoglycemic, so the
  event targets beds directly with no device flag to
  gate on; in every snapshot, WebSocket frame, a
  `GET /hypoglycemia` endpoint, and the run summary)
  — done in v0.116.0
- Hypoglycemia hooks (when a patient's blood
  glucose crashes or glucose is given, the ward
  POSTs a `hypoglycemia_started` /
  `hypoglycemia_ended` event to a configured
  webhook and/or in-process callback, on the same
  best-effort, never-fatal terms as the other chaos
  hooks — with the hypoglycemia window, the beds it
  covers, and the hypoglycemia drift and recovery
  config; the event history and hook totals in
  `GET /hypoglycemia`, every snapshot, WebSocket
  frame, and the run summary)
  — done in v0.117.0
- Hyperkalemia (a chaos event that climbs a
  patient's serum potassium for a window — the heart
  rate, respiratory rate, systolic pressure,
  temperature, and saturation all fall by configured
  rates per second as cardiac conduction slows, so
  the bradycardia and hypotension alarms, the NEWS2
  score, trend alerts, and escalations all respond,
  and a `hyperkalemia` alarm raises until potassium
  is treated, with the drift recovering at a
  configured rate once it is over; any patient can
  become hyperkalemic, so the event targets beds
  directly with no device flag to gate on; in every
  snapshot, WebSocket frame, a `GET /hyperkalemia`
  endpoint, and the run summary)
  — done in v0.118.0
- Hyperkalemia hooks (when a patient's serum
  potassium climbs or potassium is treated, the
  ward POSTs a `hyperkalemia_started` /
  `hyperkalemia_ended` event to a configured
  webhook and/or in-process callback, on the same
  best-effort, never-fatal terms as the other chaos
  hooks — with the hyperkalemia window, the beds
  it covers, and the hyperkalemia drift and
  recovery config; the event history and hook
  totals in `GET /hyperkalemia`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.119.0
- Status epilepticus (a chaos event that keeps a
  patient's seizure going for a window — the heart
  rate, respiratory rate, systolic pressure, and
  temperature climb while the saturation falls by
  configured rates per second, so the tachypnea
  alarm, the NEWS2 score, trend alerts, and
  escalations all respond, and a
  `status_epilepticus` alarm raises until the seizure
  is stopped, with the drift recovering at a
  configured rate once it is over; any patient can
  seize, so the event targets beds directly with no
  device flag to gate on; in every snapshot,
  WebSocket frame, a `GET /status-epilepticus`
  endpoint, and the run summary)
  — done in v0.120.0
- Status-epilepticus hooks (when a patient's seizure
  will not stop or the seizure is stopped, the ward
  POSTs a `status_epilepticus_started` /
  `status_epilepticus_ended` event to a configured
  webhook and/or in-process callback, on the same
  best-effort, never-fatal terms as the other chaos
  hooks — with the status-epilepticus window, the
  beds it covers, and the status-epilepticus drift
  and recovery config; the event history and hook
  totals in `GET /status-epilepticus`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.121.0
- Diabetic ketoacidosis (a chaos event that puts a
  patient in diabetic ketoacidosis for a window — the
  respiratory rate climbs fastest with Kussmaul
  breathing, the heart rate climbs and the systolic
  pressure falls with dehydration, and the saturation
  and temperature slip by configured rates per second,
  so the tachypnea and hypotension alarms, the NEWS2
  score, trend alerts, and escalations all respond,
  and a `diabetic_ketoacidosis` alarm raises until
  fluids and insulin close the anion gap, with the
  drift recovering at a configured rate once it is
  over; any patient can develop it, so the event
  targets beds directly with no device flag to gate
  on; in every snapshot, WebSocket frame, a
  `GET /diabetic-ketoacidosis` endpoint, and the run
  summary)
  — done in v0.122.0
- Diabetic-ketoacidosis hooks (when a patient goes
  into ketoacidosis or fluids and insulin close the
  anion gap, the ward POSTs a
  `diabetic_ketoacidosis_started` /
  `diabetic_ketoacidosis_ended` event to a configured
  webhook and/or in-process callback, on the same
  best-effort, never-fatal terms as the other chaos
  hooks — with the diabetic-ketoacidosis window, the
  beds it covers, and the diabetic-ketoacidosis drift
  and recovery config; the event history and hook
  totals in `GET /diabetic-ketoacidosis`, every
  snapshot, WebSocket frame, and the run summary)
  — done in v0.123.0
- Thyroid storm (a chaos event that puts a patient
  in thyroid storm for a window — the heart rate
  climbs fastest, the temperature, systolic
  pressure, and respiratory rate climb, and the
  saturation slips by configured rates per second,
  so the tachycardia and fever alarms, the NEWS2
  score, trend alerts, and escalations all respond,
  and a `thyroid_storm` alarm raises until beta
  blockade and antithyroid treatment bring the storm
  under control, with the drift recovering at a
  configured rate once it is over; any patient can
  go into it, so the event targets beds directly
  with no device flag to gate on; in every snapshot,
  WebSocket frame, a `GET /thyroid-storm` endpoint,
  and the run summary)
  — done in v0.124.0
- Thyroid-storm hooks (when a patient goes into
  thyroid storm or beta blockade and antithyroid
  treatment bring the storm under control, the
  ward POSTs a `thyroid_storm_started` /
  `thyroid_storm_ended` event to a configured
  webhook and/or in-process callback, on the same
  best-effort, never-fatal terms as the other
  chaos hooks — with the thyroid-storm window,
  the beds it covers, and the thyroid-storm drift
  and recovery config; the event history and hook
  totals in `GET /thyroid-storm`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.125.0
- Malignant hyperthermia (a chaos event that puts a
  patient in malignant hyperthermia for a window —
  the temperature climbs fastest of any kind, the
  heart rate, respiratory rate, and systolic
  pressure climb, and the saturation slips by
  configured rates per second, so the fever,
  tachypnea, and tachycardia alarms, the NEWS2
  score, trend alerts, and escalations all respond,
  and a `malignant_hyperthermia` alarm raises until
  dantrolene and cooling treat the crisis, with the
  drift recovering at a configured rate once it is
  over; any patient can develop it, so the event
  targets beds directly with no device flag to gate
  on; in every snapshot, WebSocket frame, a
  `GET /malignant-hyperthermia` endpoint, and the
  run summary)
  — done in v0.126.0
- Malignant-hyperthermia hooks (when a patient goes
  into malignant hyperthermia or dantrolene and
  cooling treat the crisis, the ward POSTs a
  `malignant_hyperthermia_started` /
  `malignant_hyperthermia_ended` event to a
  configured webhook and/or in-process callback, on
  the same best-effort, never-fatal terms as the
  other chaos hooks — with the
  malignant-hyperthermia window, the beds it
  covers, and the malignant-hyperthermia drift and
  recovery config; the event history and hook
  totals in `GET /malignant-hyperthermia`, every
  snapshot, WebSocket frame, and the run summary)
  — done in v0.127.0
- Tension pneumothorax (a chaos event that gives a
  patient a tension pneumothorax for a window —
  the respiratory rate climbs fastest of any kind,
  the heart rate climbs, and the saturation,
  systolic pressure, and temperature fall by
  configured rates per second, so the tachypnea,
  low_spo2, and hypotension alarms, the NEWS2
  score, trend alerts, and escalations all respond,
  and a `tension_pneumothorax` alarm raises until
  needle decompression and chest drainage relieve
  the tension, with the drift recovering at a
  configured rate once it is
  over; any patient can develop it, so the event
  targets beds directly with no device flag to gate
  on; in every snapshot, WebSocket frame, a
  `GET /tension-pneumothorax` endpoint, and the
  run summary)
  — done in v0.128.0
- Tension-pneumothorax hooks (when a patient
  develops a tension pneumothorax or needle
  decompression and chest drainage relieve the
  tension, the ward POSTs a
  `tension_pneumothorax_started` /
  `tension_pneumothorax_ended` event to a configured
  webhook and/or in-process callback, on the same
  best-effort, never-fatal terms as the other chaos
  hooks — with the tension-pneumothorax window, the
  beds it covers, and the tension-pneumothorax drift
  and recovery config; the event history and hook
  totals in `GET /tension-pneumothorax`, every
  snapshot, WebSocket frame, and the run summary)
  — done in v0.129.0
- Adrenal crisis (a chaos event that puts a
  patient in adrenal crisis for a window —
  the systolic pressure falls fastest of any kind,
  the heart rate, respiratory rate, and temperature
  climb, and the saturation slips by
  configured rates per second, so the hypotension
  and tachypnea alarms, the NEWS2
  score, trend alerts, and escalations all respond,
  and an `adrenal_crisis` alarm raises until
  stress-dose hydrocortisone and fluids treat
  the crisis, with the drift recovering at a
  configured rate once it is
  over; any patient can develop it, so the event
  targets beds directly with no device flag to gate
  on; in every snapshot, WebSocket frame, a
  `GET /adrenal-crisis` endpoint, and the
  run summary)
  — done in v0.130.0
- Adrenal-crisis hooks (when a patient
  goes into adrenal crisis or stress-dose
  hydrocortisone and fluids treat the
  crisis, the ward POSTs an
  `adrenal_crisis_started` /
  `adrenal_crisis_ended` event to a configured
  webhook and/or in-process callback, on the same
  best-effort, never-fatal terms as the other chaos
  hooks — with the adrenal-crisis window, the
  beds it covers, and the adrenal-crisis drift
  and recovery config; the event history and hook
  totals in `GET /adrenal-crisis`, every
  snapshot, WebSocket frame, and the run summary)
  — done in v0.131.0
- Cardiogenic shock (a chaos event that puts a
  patient in cardiogenic shock for a window —
  the systolic pressure, saturation, and
  temperature fall, and the heart rate and
  respiratory rate climb to compensate by
  configured rates per second, so the hypotension
  and tachypnea alarms, the NEWS2
  score, trend alerts, and escalations all respond,
  and a `cardiogenic_shock` alarm raises until
  inotrope support and reperfusion stabilise
  the pump, with the drift recovering at a
  configured rate once it is
  over; any patient can develop it, so the event
  targets beds directly with no device flag to gate
  on; in every snapshot, WebSocket frame, a
  `GET /cardiogenic-shock` endpoint, and the
  run summary)
  — done in v0.132.0
- Cardiogenic-shock hooks (when a patient
  goes into cardiogenic shock or inotrope
  support and reperfusion stabilise the
  pump, the ward POSTs a
  `cardiogenic_shock_started` /
  `cardiogenic_shock_ended` event to a configured
  webhook and/or in-process callback, on the same
  best-effort, never-fatal terms as the other chaos
  hooks — with the cardiogenic-shock window, the
  beds it covers, and the cardiogenic-shock drift
  and recovery config; the event history and hook
  totals in `GET /cardiogenic-shock`, every
  snapshot, WebSocket frame, and the run summary)
  — done in v0.133.0
- Pericardial tamponade (a chaos event that puts
  a patient in pericardial tamponade for a
  window — the systolic pressure, saturation, and
  temperature fall, and the heart rate and
  respiratory rate climb to compensate by
  configured rates per second, so the hypotension
  and tachypnea alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and a
  `pericardial_tamponade` alarm raises until
  pericardiocentesis drains the sac, with the
  drift recovering at a configured rate once it
  is over; any patient can develop it, so the
  event targets beds directly with no device flag
  to gate on; in every snapshot, WebSocket frame,
  a `GET /pericardial-tamponade` endpoint, and the
  run summary)
  — done in v0.134.0
- Pericardial-tamponade hooks (when a patient
  goes into pericardial tamponade or
  pericardiocentesis drains the sac, the ward
  POSTs a `pericardial_tamponade_started` /
  `pericardial_tamponade_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  pericardial-tamponade window, the beds it
  covers, and the pericardial-tamponade drift
  and recovery config; the event history and hook
  totals in `GET /pericardial-tamponade`, every
  snapshot, WebSocket frame, and the run summary)
  — done in v0.135.0
- Asthma exacerbation (a chaos event that puts
  a patient in a severe asthma exacerbation for
  a window — the respiratory rate climbs fastest
  of any kind, the saturation falls, and the
  heart rate, systolic pressure, and temperature
  climb by configured rates per second, so the
  tachypnea and low_spo2 alarms, the NEWS2
  score, trend alerts, and escalations all
  respond, and an `asthma_exacerbation` alarm
  raises until bronchodilators and steroids open
  the airways, with the drift recovering at a
  configured rate once it is over; any patient
  can develop it, so the event targets beds
  directly with no device flag to gate on; in
  every snapshot, WebSocket frame, a
  `GET /asthma-exacerbation` endpoint, and the
  run summary)
  — done in v0.136.0
- Asthma-exacerbation hooks (when a patient
  goes into a severe asthma exacerbation or
  bronchodilators and steroids open the airways,
  the ward POSTs an
  `asthma_exacerbation_started` /
  `asthma_exacerbation_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  asthma-exacerbation window, the beds it covers,
  and the asthma-exacerbation drift and recovery
  config; the event history and hook totals in
  `GET /asthma-exacerbation`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.137.0
- Serotonin syndrome (a chaos event that puts
  a patient in a severe serotonin syndrome for
  a window — the respiratory rate climbs,
  the saturation falls, and the
  heart rate, systolic pressure, and temperature
  climb by configured rates per second, so the
  tachypnea and low_spo2 alarms, the NEWS2
  score, trend alerts, and escalations all
  respond, and a `serotonin_syndrome` alarm
  raises until benzodiazepines and cooling settle
  it, with the drift recovering at a
  configured rate once it is over; any patient
  can develop it, so the event targets beds
  directly with no device flag to gate on; in
  every snapshot, WebSocket frame, a
  `GET /serotonin-syndrome` endpoint, and the
  run summary)
  — done in v0.138.0
- Serotonin-syndrome hooks (when a patient
  goes into a severe serotonin syndrome or
  benzodiazepines and cooling settle the syndrome,
  the ward POSTs a
  `serotonin_syndrome_started` /
  `serotonin_syndrome_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  serotonin-syndrome window, the beds it covers,
  and the serotonin-syndrome drift and recovery
  config; the event history and hook totals in
  `GET /serotonin-syndrome`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.139.0
- Myocardial infarction (a chaos event that puts
  a patient having a myocardial infarction for
  a window — the respiratory rate climbs,
  the saturation falls, and the
  heart rate and temperature climb and the
  systolic pressure falls, by configured rates per second, so the
  tachypnea and low_spo2 alarms, the NEWS2
  score, trend alerts, and escalations all
  respond, and a `myocardial_infarction` alarm
  raises until reperfusion therapy settles
  it, with the drift recovering at a
  configured rate once it is over; any patient
  can develop it, so the event targets beds
  directly with no device flag to gate on; in
  every snapshot, WebSocket frame, a
  `GET /myocardial-infarction` endpoint, and the
  run summary)
  — done in v0.140.0
- Myocardial-infarction hooks (when a patient
  starts having a myocardial infarction or
  reperfusion therapy settles the infarction,
  the ward POSTs a
  `myocardial_infarction_started` /
  `myocardial_infarction_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  myocardial-infarction window, the beds it covers,
  and the myocardial-infarction drift and recovery
  config; the event history and hook totals in
  `GET /myocardial-infarction`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.141.0
- Aortic dissection (a chaos event that puts a
  patient having an aortic dissection for a
  window — the respiratory rate climbs, the
  saturation falls, and the heart rate and
  temperature climb and the systolic pressure
  falls, by configured rates per second, so the
  tachypnea, low_spo2, and hypotension alarms,
  the NEWS2 score, trend alerts, and escalations
  all respond, and an `aortic_dissection` alarm
  raises until impulse control and repair settle
  it, with the drift recovering at a configured
  rate once it is over; any patient can develop
  it, so the event targets beds directly with no
  device flag to gate on; in every snapshot,
  WebSocket frame, a `GET /aortic-dissection`
  endpoint, and the run summary)
  — done in v0.142.0
- Aortic-dissection hooks (when a patient
  starts having an aortic dissection or
  impulse control and repair settle the dissection,
  the ward POSTs a
  `aortic_dissection_started` /
  `aortic_dissection_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  aortic-dissection window, the beds it covers,
  and the aortic-dissection drift and recovery
  config; the event history and hook totals in
  `GET /aortic-dissection`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.143.0
- Carbon monoxide poisoning (a chaos event that
  puts a patient being poisoned by carbon
  monoxide for a window — the heart and
  respiratory rates and temperature climb and
  the systolic and diastolic pressures fall, by
  configured rates per second, while the
  saturation drifts not at all and stays falsely
  reassuring, the oximeter fooled by
  carboxyhaemoglobin, so the tachypnea and
  hypotension alarms, the NEWS2 score — its
  oxygen component scoring zero — trend alerts,
  and escalations all respond, and a
  `carbon_monoxide_poisoning` alarm raises until
  removal from the source and high-flow oxygen
  settle it, with the drift recovering at a
  configured rate once it is over; any patient
  can be poisoned, so the event targets beds
  directly with no device flag to gate on; in
  every snapshot, WebSocket frame, a
  `GET /carbon-monoxide-poisoning` endpoint, and
  the run summary)
  — done in v0.144.0
- Carbon-monoxide-poisoning hooks (when a
  patient starts being poisoned by carbon
  monoxide or removal from the source and
  high-flow oxygen settle the poisoning, the
  ward POSTs a
  `carbon_monoxide_poisoning_started` /
  `carbon_monoxide_poisoning_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  carbon-monoxide-poisoning window, the beds it
  covers, and the carbon-monoxide-poisoning
  drift and recovery config; the event history
  and hook totals in
  `GET /carbon-monoxide-poisoning`, every
  snapshot, WebSocket frame, and the run summary)
  — done in v0.145.0
- Bacterial meningitis (a chaos event that
  puts a patient developing bacterial
  meningitis for a window — the temperature,
  heart rate, and respiratory rate climb and
  the saturation and the systolic and diastolic
  pressures fall, by configured rates per
  second, as bacteria inflame the meninges and
  the infection spills toward sepsis, so the
  fever and tachypnea alarms, the NEWS2 score,
  trend alerts, and escalations all respond, and
  a `bacterial_meningitis` alarm raises until
  antibiotics and supportive care settle it,
  with the drift recovering at a configured
  rate once it is over; any patient can develop
  it, so the event targets beds directly with
  no device flag to gate on; in every snapshot,
  WebSocket frame, a
  `GET /bacterial-meningitis` endpoint, and the
  run summary)
  — done in v0.146.0
- Bacterial-meningitis hooks (when a patient
  starts developing bacterial meningitis or
  antibiotics and supportive care settle the
  meningitis, the ward POSTs a
  `bacterial_meningitis_started` /
  `bacterial_meningitis_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  bacterial-meningitis window, the beds it
  covers, and the bacterial-meningitis drift
  and recovery config; the event history and
  hook totals in `GET /bacterial-meningitis`,
  every snapshot, WebSocket frame, and the run
  summary)
  — done in v0.147.0
- Acute pancreatitis (a chaos event that
  puts a patient developing acute
  pancreatitis for a window — the temperature,
  heart rate, and respiratory rate climb and
  the saturation and the systolic and diastolic
  pressures fall, by configured rates per
  second, as pancreatic enzymes inflame the
  pancreas and systemic inflammation builds, so
  the tachypnea and hypotension alarms, the NEWS2 score,
  trend alerts, and escalations all respond, and
  a `acute_pancreatitis` alarm raises until
  fluids, analgesia and supportive care settle it,
  with the drift recovering at a configured
  rate once it is over; any patient can develop
  it, so the event targets beds directly with
  no device flag to gate on; in every snapshot,
  WebSocket frame, a
  `GET /acute-pancreatitis` endpoint, and the
  run summary)
  — done in v0.148.0
- Acute-pancreatitis hooks (when a patient
  starts developing acute pancreatitis or
  fluids, analgesia and supportive care settle
  the pancreatitis, the ward POSTs a
  `acute_pancreatitis_started` /
  `acute_pancreatitis_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  acute-pancreatitis window, the beds it
  covers, and the acute-pancreatitis drift
  and recovery config; the event history and
  hook totals in `GET /acute-pancreatitis`,
  every snapshot, WebSocket frame, and the run
  summary)
  — done in v0.149.0
- Acute cholecystitis (a chaos event that
  puts a patient developing acute
  cholecystitis for a window — the temperature,
  heart rate, and respiratory rate climb and
  the saturation and the systolic and diastolic
  pressures fall, by configured rates per
  second, as an obstructed cystic duct inflames
  the gallbladder and systemic inflammation builds, so
  the tachypnea alarm, the NEWS2 score,
  trend alerts, and escalations all respond, and
  a `acute_cholecystitis` alarm raises until
  antibiotics, fluids and supportive care settle it,
  with the drift recovering at a configured
  rate once it is over; any patient can develop
  it, so the event targets beds directly with
  no device flag to gate on; in every snapshot,
  WebSocket frame, a
  `GET /acute-cholecystitis` endpoint, and the
  run summary)
  — done in v0.150.0
- Acute-cholecystitis hooks (when a patient
  starts developing acute cholecystitis or
  antibiotics, fluids and supportive care settle
  the cholecystitis, the ward POSTs a
  `acute_cholecystitis_started` /
  `acute_cholecystitis_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  acute-cholecystitis window, the beds it
  covers, and the acute-cholecystitis drift
  and recovery config; the event history and
  hook totals in `GET /acute-cholecystitis`,
  every snapshot, WebSocket frame, and the run
  summary)
  — done in v0.151.0
- Acute appendicitis (a chaos event that
  puts a patient developing acute
  appendicitis for a window — the temperature,
  heart rate, and respiratory rate climb and
  the saturation and the systolic and diastolic
  pressures fall, by configured rates per
  second, as a blocked appendiceal lumen inflames
  the appendix and systemic inflammation builds, so
  the tachypnea alarm, the NEWS2 score,
  trend alerts, and escalations all respond, and
  an `acute_appendicitis` alarm raises until
  antibiotics, fluids and surgical care settle it,
  with the drift recovering at a configured
  rate once it is over; any patient can develop
  it, so the event targets beds directly with
  no device flag to gate on; in every snapshot,
  WebSocket frame, a
  `GET /acute-appendicitis` endpoint, and the
  run summary)
  — done in v0.152.0
- Acute-appendicitis hooks (when a patient
  starts developing acute appendicitis or
  antibiotics, fluids and surgical care settle
  the appendicitis, the ward POSTs a
  `acute_appendicitis_started` /
  `acute_appendicitis_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  acute-appendicitis window, the beds it
  covers, and the acute-appendicitis drift
  and recovery config; the event history and
  hook totals in `GET /acute-appendicitis`,
  every snapshot, WebSocket frame, and the run
  summary)
  — done in v0.153.0
- Acute diverticulitis (a chaos event that
  puts a patient developing acute
  diverticulitis for a window — the
  temperature, heart rate, and respiratory
  rate climb and the saturation and the
  systolic and diastolic pressures fall, by
  configured rates per second, as infected
  colonic diverticula inflame the bowel wall
  and systemic inflammation builds, so the
  tachypnea alarm, the NEWS2 score, trend
  alerts, and escalations all respond, and an
  `acute_diverticulitis` alarm raises until
  antibiotics, fluids and bowel rest settle
  it, with the drift recovering at a
  configured rate once it is over; any patient
  can develop it, so the event targets beds
  directly with no device flag to gate on; in
  every snapshot, WebSocket frame, a
  `GET /acute-diverticulitis` endpoint, and
  the run summary)
  — done in v0.154.0
- Acute-diverticulitis hooks (when a patient
  starts developing acute diverticulitis or
  antibiotics, fluids and bowel rest settle
  the diverticulitis, the ward POSTs a
  `acute_diverticulitis_started` /
  `acute_diverticulitis_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  acute-diverticulitis window, the beds it
  covers, and the acute-diverticulitis drift
  and recovery config; the event history and
  hook totals in `GET /acute-diverticulitis`,
  every snapshot, WebSocket frame, and the run
  summary)
  — done in v0.155.0
- Pyelonephritis (a chaos event that puts a
  patient developing pyelonephritis for a
  window — the temperature, heart rate, and
  respiratory rate climb and the saturation and
  the systolic and diastolic pressures fall, by
  configured rates per second, as bacteria
  ascend the urinary tract and infect the kidney
  and renal pelvis, so the tachypnea alarm, the
  NEWS2 score, trend alerts, and escalations all
  respond, and a `pyelonephritis` alarm raises
  until antibiotics and fluids settle it, with
  the drift recovering at a configured rate once
  it is over; any patient can develop it, so the
  event targets beds directly with no device
  flag to gate on; in every snapshot, WebSocket
  frame, a `GET /pyelonephritis` endpoint, and
  the run summary)
  — done in v0.156.0
- Pyelonephritis hooks (when a patient
  starts developing pyelonephritis or
  antibiotics and fluids settle
  the pyelonephritis, the ward POSTs a
  `pyelonephritis_started` /
  `pyelonephritis_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  pyelonephritis window, the beds it
  covers, and the pyelonephritis drift
  and recovery config; the event history and
  hook totals in `GET /pyelonephritis`,
  every snapshot, WebSocket frame, and the run
  summary)
  — done in v0.157.0
- Acute pneumonia (a chaos event that puts a
  patient developing acute pneumonia for a
  window — the respiratory rate, temperature,
  and heart rate climb and the saturation and
  the systolic and diastolic pressures fall, by
  configured rates per second, as infection
  consolidates lung tissue and impairs gas
  exchange, so the tachypnea alarm, the NEWS2
  score, trend alerts, and escalations all
  respond, and an `acute_pneumonia` alarm raises
  until antibiotics and oxygen settle it, with
  the drift recovering at a configured rate once
  it is over; any patient can develop it, so the
  event targets beds directly with no device
  flag to gate on; in every snapshot, WebSocket
  frame, a `GET /acute-pneumonia` endpoint, and
  the run summary)
  — done in v0.158.0
- Acute-pneumonia hooks (when a patient
  starts developing acute pneumonia or
  antibiotics and oxygen settle
  the acute pneumonia, the ward POSTs an
  `acute_pneumonia_started` /
  `acute_pneumonia_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  acute-pneumonia window, the beds it
  covers, and the acute-pneumonia drift
  and recovery config; the event history and
  hook totals in `GET /acute-pneumonia`,
  every snapshot, WebSocket frame, and the run
  summary)
  — done in v0.159.0
- COPD exacerbation (a chaos event that puts a
  patient having a COPD exacerbation for a
  window — the respiratory rate, heart rate,
  systolic and diastolic pressures, and
  temperature climb and the saturation falls, by
  configured rates per second, as inflamed,
  narrowed airways and air trapping worsen
  ventilation, so the tachypnea alarm, the NEWS2
  score, trend alerts, and escalations all
  respond, and a `copd_exacerbation` alarm raises
  until bronchodilators, steroids, and controlled
  oxygen settle it, with the drift recovering at
  a configured rate once it is over; any patient
  can have it, so the event targets beds
  directly with no device flag to gate on; in
  every snapshot, WebSocket frame, a
  `GET /copd-exacerbation` endpoint, and the run
  summary)
  — done in v0.160.0
- COPD-exacerbation hooks (when a patient
  starts having a COPD exacerbation or
  bronchodilators, steroids, and controlled
  oxygen settle the COPD exacerbation, the ward
  POSTs a `copd_exacerbation_started` /
  `copd_exacerbation_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  COPD-exacerbation window, the beds it
  covers, and the COPD-exacerbation drift
  and recovery config; the event history and
  hook totals in `GET /copd-exacerbation`,
  every snapshot, WebSocket frame, and the run
  summary)
  — done in v0.161.0
- Acute heart failure (a chaos event that puts a
  patient in acute heart failure for a window —
  the respiratory rate, heart rate, systolic and
  diastolic pressures, and temperature climb and
  the saturation falls, by configured rates per
  second, as a failing left ventricle floods the
  lungs with pulmonary oedema, so the tachypnea
  alarm, the NEWS2 score, trend alerts, and
  escalations all respond, and an
  `acute_heart_failure` alarm raises until
  diuretics, vasodilators, and oxygen settle it,
  with the drift recovering at a configured rate
  once it is over; any patient can be in it, so
  the event targets beds directly with no device
  flag to gate on; in every snapshot, WebSocket
  frame, a `GET /acute-heart-failure` endpoint,
  and the run summary)
  — done in v0.162.0
- Acute-heart-failure hooks (when a patient
  goes into acute heart failure or diuretics,
  vasodilators, and oxygen settle the acute
  heart failure, the ward POSTs an
  `acute_heart_failure_started` /
  `acute_heart_failure_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  acute-heart-failure window, the beds it
  covers, and the acute-heart-failure drift
  and recovery config; the event history and
  hook totals in `GET /acute-heart-failure`,
  every snapshot, WebSocket frame, and the run
  summary)
  — done in v0.163.0
- Alcohol withdrawal (a chaos event that puts a
  patient in alcohol withdrawal for a window —
  the heart rate, systolic and diastolic
  pressures, respiratory rate, and temperature
  climb and the saturation slips, by configured
  rates per second, as abrupt abstinence
  unleashes a sympathetic surge, so the
  tachypnea alarm, the NEWS2 score, trend
  alerts, and escalations all respond, and an
  `alcohol_withdrawal` alarm raises until
  benzodiazepines and supportive care settle it,
  with the drift recovering at a configured rate
  once it is over; any patient can be in it, so
  the event targets beds directly with no device
  flag to gate on; in every snapshot, WebSocket
  frame, a `GET /alcohol-withdrawal` endpoint,
  and the run summary)
  — done in v0.164.0
- Alcohol-withdrawal hooks (when a patient
  goes into alcohol withdrawal or
  benzodiazepines and supportive care settle
  the alcohol withdrawal, the ward POSTs an
  `alcohol_withdrawal_started` /
  `alcohol_withdrawal_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  alcohol-withdrawal window, the beds it
  covers, and the alcohol-withdrawal drift
  and recovery config; the event history and
  hook totals in `GET /alcohol-withdrawal`,
  every snapshot, WebSocket frame, and the run
  summary)
  — done in v0.165.0
- Bowel obstruction (a chaos event that puts a
  patient with a bowel obstruction for a window —
  the heart rate, respiratory rate, and
  temperature climb and the systolic and diastolic
  pressures and saturation fall, by configured
  rates per second, as a blocked bowel traps
  fluid and gas and vomiting and third-space
  losses drain the circulation, so the tachypnea
  and hypotension alarms, the NEWS2 score, trend
  alerts, and escalations all respond, and a
  `bowel_obstruction` alarm raises until
  nasogastric decompression, IV fluids, and
  surgery settle it, with the drift recovering at
  a configured rate once it is over; any patient
  can have it, so the event targets beds directly
  with no device flag to gate on; in every
  snapshot, WebSocket frame, a
  `GET /bowel-obstruction` endpoint, and the run
  summary)
  — done in v0.166.0
- Bowel-obstruction hooks (when a patient
  develops a bowel obstruction or nasogastric
  decompression, IV fluids, and surgery settle
  the bowel obstruction, the ward POSTs a
  `bowel_obstruction_started` /
  `bowel_obstruction_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  bowel-obstruction window, the beds it
  covers, and the bowel-obstruction drift
  and recovery config; the event history and
  hook totals in `GET /bowel-obstruction`,
  every snapshot, WebSocket frame, and the run
  summary)
  — done in v0.167.0
- Acute kidney injury (a chaos event that puts a
  patient with acute kidney injury for a window —
  the heart rate, respiratory rate, systolic and
  diastolic pressures, and temperature climb and
  the saturation falls, by configured rates per
  second, as failing kidneys stop clearing fluid,
  acid, and potassium, so the tachypnea alarm,
  the NEWS2 score, trend alerts, and escalations
  all respond, and an `acute_kidney_injury` alarm
  raises until fluids, stopping nephrotoxic
  drugs, and treating the cause settle it, with
  the drift recovering at a configured rate once
  it is over; any patient can develop it, so the
  event targets beds directly with no device flag
  to gate on; in every snapshot, WebSocket frame,
  a `GET /acute-kidney-injury` endpoint, and the
  run summary)
  — done in v0.168.0
- Acute-kidney-injury hooks (when a patient
  develops acute kidney injury or fluids,
  stopping nephrotoxic drugs, and treating the
  cause settle the acute kidney injury, the ward
  POSTs an `acute_kidney_injury_started` /
  `acute_kidney_injury_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  acute-kidney-injury window, the beds it
  covers, and the acute-kidney-injury drift
  and recovery config; the event history and
  hook totals in `GET /acute-kidney-injury`,
  every snapshot, WebSocket frame, and the run
  summary)
  — done in v0.169.0
- Acute liver failure (a chaos event that puts a
  patient with acute_liver_failure for a window —
  the heart rate, respiratory rate, and temperature
  climb and the systolic and diastolic pressures
  and saturation fall, by configured rates per
  second, as the failing liver stops clearing toxins,
  ammonia, and lactate, so the tachypnea alarm,
  the NEWS2 score, trend alerts, and escalations
  all respond, and a `acute_liver_failure` alarm
  raises until liver support, correcting
  electrolytes, and treating the cause settle it, with
  the drift recovering at a configured rate once
  it is over; any patient can develop it, so the
  event targets beds directly with no device flag
  to gate on; in every snapshot, WebSocket frame,
  a `GET /acute-liver-failure` endpoint, and the
  run summary)
  — done in v0.172.0
- Necrotizing fasciitis (a chaos event that puts a
  patient with necrotizing_fasciitis for a window —
  the heart rate, respiratory rate, and temperature
  climb and the systolic and diastolic pressures
  and saturation fall, by configured rates per
  second, as infection destroys fascia and soft
  tissue and releases toxins, so the tachypnea alarm,
  the NEWS2 score, trend alerts, and escalations
  all respond, and a `necrotizing_fasciitis` alarm
  raises until urgent surgical debridement,
  broad-spectrum antibiotics, and fluids settle it, with
  the drift recovering at a configured rate once
  it is over; any patient can develop it, so the
  event targets beds directly with no device flag
  to gate on; in every snapshot, WebSocket frame,
  a `GET /necrotizing-fasciitis` endpoint, and the
  run summary)
  — done in v0.174.0
- Toxic shock syndrome (a chaos event that puts a
  patient with toxic_shock_syndrome for a window —
  the heart rate, respiratory rate, and temperature
  climb and the systolic and diastolic pressures
  and saturation fall, by configured rates per
  second, as toxins flood the patient's whole
  circulation and dilate vessels, so the tachypnea alarm,
  the NEWS2 score, trend alerts, and escalations
  all respond, and a `toxic_shock_syndrome` alarm
  raises until source control and clindamycin,
  antibiotics, fluids, and vasopressors settle it, with
  the drift recovering at a configured rate once
  it is over; any patient can develop it, so the
  event targets beds directly with no device flag
  to gate on; in every snapshot, WebSocket frame,
  a `GET /toxic-shock-syndrome` endpoint, and the
  run summary)
  — done in v0.176.0
- Myxedema coma (a chaos event that puts a
  patient with myxedema_coma for a window —
  the heart rate, respiratory rate,
  temperature, systolic and diastolic
  pressures, and saturation all fall, by
  configured rates per second, as severe
  hypothyroidism slows metabolism and blunts
  ventilatory drive, so the bradycardia,
  hypotension, and hypothermia alarms, the
  NEWS2 score, trend alerts, and escalations
  all respond, and a `myxedema_coma` alarm
  raises until levothyroxine,
  hydrocortisone, passive rewarming, and
  ventilatory support settle it, with the
  drift recovering at a configured rate once
  it is over; any patient can develop it, so
  the event targets beds directly with no
  device flag to gate on; in every snapshot,
  WebSocket frame, a `GET /myxedema-coma`
  endpoint, and the run summary)
  — done in v0.178.0
- Rhabdomyolysis (a chaos event that puts a
  patient with rhabdomyolysis for a window —
  the heart rate, respiratory rate, and temperature
  climb and the systolic and diastolic pressures
  and saturation fall, by configured rates per
  second, as broken-down muscle releases myoglobin,
  potassium, and acid, so the tachypnea alarm,
  the NEWS2 score, trend alerts, and escalations
  all respond, and a `rhabdomyolysis` alarm
  raises until aggressive IV fluids, correcting
  electrolytes, and treating the cause settle it, with
  the drift recovering at a configured rate once
  it is over; any patient can develop it, so the
  event targets beds directly with no device flag
  to gate on; in every snapshot, WebSocket frame,
  a `GET /rhabdomyolysis` endpoint, and the
  run summary)
  — done in v0.170.0
- Rhabdomyolysis hooks (when a patient
  develops rhabdomyolysis or aggressive IV
  fluids, correcting electrolytes, and treating
  the cause settle the rhabdomyolysis, the ward
  POSTs a `rhabdomyolysis_started` /
  `rhabdomyolysis_ended` event to a configured
  webhook and/or in-process callback, on the
  same best-effort, never-fatal terms as the
  other chaos hooks — with the rhabdomyolysis
  window, the beds it covers, and the
  rhabdomyolysis drift and recovery config; the
  event history and hook totals in
  `GET /rhabdomyolysis`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.171.0
- Acute-liver-failure hooks (when a patient
  develops acute liver failure or liver
  support, correcting electrolytes, and treating
  the cause settle the acute liver failure, the
  ward POSTs a `acute_liver_failure_started` /
  `acute_liver_failure_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  acute-liver-failure window, the beds it covers,
  and the acute-liver-failure drift and recovery
  config; the event history and hook totals in
  `GET /acute-liver-failure`, every snapshot,
  WebSocket frame, and the run summary)
  — done in v0.173.0
- Necrotizing-fasciitis hooks (when a patient
  develops necrotizing fasciitis or urgent
  surgical debridement, broad-spectrum
  antibiotics, and fluids settle the
  necrotizing fasciitis, the ward POSTs a
  `necrotizing_fasciitis_started` /
  `necrotizing_fasciitis_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  necrotizing-fasciitis window, the beds it
  covers, and the necrotizing-fasciitis drift
  and recovery config; the event history and
  hook totals in `GET /necrotizing-fasciitis`,
  every snapshot, WebSocket frame, and the run
  summary)
  — done in v0.175.0
- Toxic-shock-syndrome hooks (when a patient
  develops toxic shock syndrome or source
  control and clindamycin, antibiotics,
  fluids, and vasopressors settle the
  toxic shock syndrome, the ward POSTs a
  `toxic_shock_syndrome_started` /
  `toxic_shock_syndrome_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  toxic-shock-syndrome window, the beds it
  covers, and the toxic-shock-syndrome drift
  and recovery config; the event history and
  hook totals in `GET /toxic-shock-syndrome`,
  every snapshot, WebSocket frame, and the run
  summary)
  — done in v0.177.0
- Myxedema-coma hooks (when a patient
  develops myxedema coma or
  levothyroxine, hydrocortisone, passive
  rewarming, and ventilatory support settle
  the myxedema coma, the ward POSTs a
  `myxedema_coma_started` /
  `myxedema_coma_ended` event to a
  configured webhook and/or in-process callback,
  on the same best-effort, never-fatal terms as
  the other chaos hooks — with the
  myxedema-coma window, the beds it
  covers, and the myxedema-coma drift
  and recovery config; the event history and
  hook totals in `GET /myxedema-coma`,
  every snapshot, WebSocket frame, and the run
  summary)
  — done in v0.179.0
- Acute respiratory distress syndrome (a
  chaos event that puts a patient with
  acute_respiratory_distress_syndrome for a
  window — the respiratory rate, heart
  rate, and temperature climb and the
  saturation and systolic and diastolic
  pressures fall, by configured rates per
  second, as inflamed, fluid-filled alveoli
  impair gas exchange, so the tachypnea and
  low-saturation alarms, the NEWS2 score,
  trend alerts, and escalations all
  respond, and a `acute_respiratory_distress_syndrome`
  alarm raises until lung-protective
  ventilation, PEEP, prone positioning, and
  treating the underlying cause settle it,
  with the drift recovering at a configured
  rate once it is over; any patient can
  develop it, so the event targets beds
  directly with no device flag to gate on;
  in every snapshot, WebSocket frame, a
  `GET /acute-respiratory-distress-syndrome`
  endpoint, and the run summary)
  — done in v0.180.0
- Acute-respiratory-distress-syndrome hooks
  (when a patient develops acute respiratory
  distress syndrome or lung-protective
  ventilation, PEEP, prone positioning, and
  treating the underlying cause settle the
  acute respiratory distress syndrome, the
  ward POSTs a
  `acute_respiratory_distress_syndrome_started` /
  `acute_respiratory_distress_syndrome_ended`
  event to a configured webhook and/or
  in-process callback, on the same
  best-effort, never-fatal terms as the
  other chaos hooks — with the
  acute-respiratory-distress-syndrome window,
  the beds it covers, and the
  acute-respiratory-distress-syndrome drift
  and recovery config; the event history and
  hook totals in
  `GET /acute-respiratory-distress-syndrome`,
  every snapshot, WebSocket frame, and the
  run summary)
  — done in v0.181.0
- Hypertensive emergency (a
  chaos event that puts a patient with
  hypertensive_emergency for a
  window — the systolic and diastolic
  pressures, heart rate, respiratory rate,
  and temperature climb and the saturation
  falls, by configured rates per second,
  as blood pressure surges past
  autoregulation, so the hypertension and
  tachypnea alarms, the NEWS2 score, trend
  alerts, and escalations all respond,
  and a `hypertensive_emergency` alarm
  raises until a controlled IV
  antihypertensive infusion, arterial-line
  monitoring, and treating the underlying
  cause settle it, with the drift
  recovering at a configured rate once it
  is over; any patient can develop it, so
  the event targets beds directly with no
  device flag to gate on; in every
  snapshot, WebSocket frame, a
  `GET /hypertensive-emergency` endpoint,
  and the run summary)
  — done in v0.182.0
- Hypertensive-emergency hooks (when a
  patient develops hypertensive emergency
  or a controlled IV antihypertensive
  infusion, arterial-line monitoring, and
  treating the underlying cause settle the
  hypertensive emergency, the ward POSTs a
  `hypertensive_emergency_started` /
  `hypertensive_emergency_ended` event to
  a configured webhook and/or in-process
  callback, on the same best-effort,
  never-fatal terms as the other chaos
  hooks — with the hypertensive-emergency
  window, the beds it covers, and the
  hypertensive-emergency drift and
  recovery config; the event history and
  hook totals in
  `GET /hypertensive-emergency`, every
  snapshot, WebSocket frame, and the run
  summary)
  — done in v0.183.0
- Neuroleptic malignant syndrome (a
  chaos event that puts a patient with
  neuroleptic_malignant_syndrome for a
  window — the temperature, heart rate,
  respiratory rate, and systolic and
  diastolic pressures climb and the
  saturation falls, by configured rates
  per second, as dopamine blockade sets
  off lead-pipe rigidity and autonomic
  instability, so the fever,
  hypertension, and tachypnea alarms,
  the NEWS2 score, trend alerts, and
  escalations all respond, and a
  `neuroleptic_malignant_syndrome` alarm
  raises until stopping the dopamine
  antagonist, benzodiazepines, active
  cooling, and supportive care settle
  it, with the drift recovering at a
  configured rate once it is over; any
  patient can develop it, so the event
  targets beds directly with no device
  flag to gate on; in every snapshot,
  WebSocket frame, a
  `GET /neuroleptic-malignant-syndrome`
  endpoint, and the run summary)
  — done in v0.184.0
- Neuroleptic-malignant-syndrome hooks
  (when a patient develops neuroleptic
  malignant syndrome or stopping the
  dopamine antagonist, benzodiazepines,
  active cooling, and supportive care
  settle the neuroleptic malignant
  syndrome, the ward POSTs a
  `neuroleptic_malignant_syndrome_started` /
  `neuroleptic_malignant_syndrome_ended`
  event to a configured webhook and/or
  in-process callback, on the same
  best-effort, never-fatal terms as the
  other chaos hooks — with the
  neuroleptic-malignant-syndrome window,
  the beds it covers, and the
  neuroleptic-malignant-syndrome drift and
  recovery config; the event history and
  hook totals in
  `GET /neuroleptic-malignant-syndrome`,
  every snapshot, WebSocket frame, and the
  run summary)
  — done in v0.185.0
- Acute mesenteric ischemia (a chaos
  event that puts a patient with
  acute_mesenteric_ischemia for a
  window — the heart rate, respiratory
  rate, and temperature climb and the
  systolic and diastolic pressures and
  the saturation fall, by configured
  rates per second, as a mesenteric
  arterial occlusion starves the bowel
  of blood, so the hypotension and
  tachypnea alarms, the NEWS2 score,
  trend alerts, and escalations all
  respond, and an
  `acute_mesenteric_ischemia` alarm
  raises until anticoagulation, IV
  fluids, broad-spectrum antibiotics,
  and urgent revascularisation restore
  perfusion and settle it, with the
  drift recovering at a configured rate
  once it is over; any patient can
  develop it, so the event targets beds
  directly with no device flag to gate
  on; in every snapshot, WebSocket
  frame, a
  `GET /acute-mesenteric-ischemia`
  endpoint, and the run summary)
  — done in v0.186.0
- Acute-mesenteric-ischemia hooks
  (when a patient develops acute
  mesenteric ischemia or
  anticoagulation, IV fluids,
  broad-spectrum antibiotics, and urgent
  revascularisation restore perfusion
  and settle the acute mesenteric
  ischemia, the ward POSTs an
  `acute_mesenteric_ischemia_started` /
  `acute_mesenteric_ischemia_ended`
  event to a configured webhook and/or
  in-process callback, on the same
  best-effort, never-fatal terms as the
  other chaos hooks — with the
  acute-mesenteric-ischemia window, the
  beds it covers, and the
  acute-mesenteric-ischemia drift and
  recovery config; the event history and
  hook totals in
  `GET /acute-mesenteric-ischemia`, every
  snapshot, WebSocket frame, and the run
  summary)
  — done in v0.187.0
- Acute cholangitis (a chaos
  event that puts a patient with
  acute_cholangitis for a
  window — the heart rate, respiratory
  rate, and temperature climb and the
  systolic and diastolic pressures and
  the saturation fall, by configured
  rates per second, as a blocked
  bile duct traps infected bile
  under pressure, so the hypotension and
  tachypnea alarms, the NEWS2 score,
  trend alerts, and escalations all
  respond, and an
  `acute_cholangitis` alarm
  raises until IV fluids,
  broad-spectrum antibiotics,
  and urgent biliary drainage relieve
  the obstruction and settle it, with the
  drift recovering at a configured rate
  once it is over; any patient can
  develop it, so the event targets beds
  directly with no device flag to gate
  on; in every snapshot, WebSocket
  frame, a
  `GET /acute-cholangitis`
  endpoint, and the run summary)
  — done in v0.188.0
- Acute-cholangitis hooks
  (when a patient develops acute
  cholangitis or IV fluids,
  broad-spectrum antibiotics, and urgent
  biliary drainage relieve the
  obstruction and settle the acute
  cholangitis, the ward POSTs an
  `acute_cholangitis_started` /
  `acute_cholangitis_ended`
  event to a configured webhook and/or
  in-process callback, on the same
  best-effort, never-fatal terms as the
  other chaos hooks — with the
  acute-cholangitis window, the
  beds it covers, and the
  acute-cholangitis drift and
  recovery config; the event history and
  hook totals in
  `GET /acute-cholangitis`, every
  snapshot, WebSocket frame, and the run
  summary)
  — done in v0.189.0
- Hemolytic transfusion reaction (a chaos
  event that puts a patient with
  hemolytic_transfusion_reaction for a
  window — the heart rate, respiratory
  rate, and temperature climb and the
  systolic and diastolic pressures and
  the saturation fall, by configured
  rates per second, as an incompatible
  transfusion destroys transfused
  red cells, so the hypotension and
  tachypnea alarms, the NEWS2 score,
  trend alerts, and escalations all
  respond, and an
  `hemolytic_transfusion_reaction` alarm
  raises until stopping the transfusion,
  IV fluids,
  and supportive care halt
  the hemolysis and settle it, with the
  drift recovering at a configured rate
  once it is over; any patient can
  develop it, so the event targets beds
  directly with no device flag to gate
  on; in every snapshot, WebSocket
  frame, a
  `GET /hemolytic-transfusion-reaction`
  endpoint, and the run summary)
  — done in v0.190.0
- Hemolytic-transfusion-reaction hooks
  (when a patient develops a hemolytic
  transfusion reaction or stopping the
  transfusion, IV fluids, and supportive
  care halt the hemolysis and settle the
  hemolytic transfusion reaction, the ward
  POSTs an
  `hemolytic_transfusion_reaction_started` /
  `hemolytic_transfusion_reaction_ended`
  event to a configured webhook and/or
  in-process callback, on the same
  best-effort, never-fatal terms as the
  other chaos hooks — with the
  hemolytic-transfusion-reaction window, the
  beds it covers, and the
  hemolytic-transfusion-reaction drift and
  recovery config; the event history and
  hook totals in
  `GET /hemolytic-transfusion-reaction`, every
  snapshot, WebSocket frame, and the run
  summary)
  — done in v0.191.0
