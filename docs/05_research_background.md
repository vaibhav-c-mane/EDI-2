# 5. Research Background and Research Gap

This chapter summarises recent research in the six areas the project draws on. The project
**does not reproduce any paper's algorithm**. It uses the findings to decide *which inputs matter*,
*what the system should do*, and *what to build next*. Feature-by-feature links are in
[research_mapping.md](research_mapping.md); full citations are in [references.md](references.md).

## 5.1 Patient prioritisation and triage

Established triage and early-warning systems such as the Emergency Severity Index [2] and NEWS2
[1] turn a patient's condition and vital signs into an ordered urgency level. They are widely
used because they are simple and consistent, and NEWS2 in particular assigns points to bands of
vital signs, including oxygen saturation and heart rate.

Machine learning (ML) has been studied extensively as a way to improve triage. A systematic review
of eleven studies found that ML models consistently predicted outcomes such as mortality, need for
critical care and hospitalisation better than conventional triage scales, with gradient boosting
(XGBoost) and deep neural networks performing best and logistic regression worst [3]. A 2023
study showed ML can use ED triage data to predict discharge versus ward or ICU admission and
30-day mortality [4]. A large 2025 study of 163,452 ED visits reported an XGBoost model reaching an
AUROC of 0.917 compared with 0.882 for the Canadian Triage and Acuity Scale when predicting ICU
admission and resource use [6].

The same literature is cautious. A 2024 review found that the predictors most often retained were
demographics and vital signs, especially **oxygen saturation, chief complaint, systolic blood
pressure, age and mode of arrival**, but also that many models carried a significant risk of bias
[5]. A 2025 review of 31 admission-prediction studies found only seven methodologically rigorous
(AUROC 0.81–0.93) and called for transparent model development and temporal validation [7].

**Takeaway for this project:** age, severity, emergency arrival and vital signs (notably SpO₂) are
well-supported inputs; transparency is a known weakness of ML triage; and a model needs good
historical data before it can be trusted.

## 5.2 Hospital bed allocation

Bed allocation has been studied with simulation and optimisation. A 2025 discrete-event simulation
using 29,718 ED visits compared four strategies and found that combining optimised allocation with
**cross-departmental bed borrowing** worked best [8]. Optimisation models have been proposed that
trade off bed-sharing costs, patient waiting costs and the quality impact of placing patients in
non-primary departments [9]. Work combining ML with optimisation for patient-bed assignment notes
that the real problem is so dynamic that exact optimal solutions are impractical in hospitals, so
it re-solves a simpler model **each time an event occurs** [10].

**Takeaway:** allocation decisions must respect hard rules (bed type, availability), should be
re-evaluated whenever the state changes, and benefit from flexibility across units.

## 5.3 Healthcare resource allocation and sharing

During COVID-19, ventilators became a critical shared resource. A stochastic optimisation model for
allocating and sharing ventilators among U.S. states showed that willingness to share inventory
helps resolve overall shortage [11]. Later work developed data-driven robust optimisation for
relocating ventilators across regions, showing that sharing portable resources can mitigate
local shortages with fewer total resources [12].

**Takeaway:** tracking stock *per location*, with thresholds, is the prerequisite for any sharing;
a single central view makes surplus elsewhere visible.

## 5.4 Capacity and demand forecasting

Bed-occupancy forecasting is an active area. Studies range from interpretable time-series models
such as Prophet, applied to 2010–2023 occupancy data with holiday and pandemic indicators, where
the authors stress the maintenance cost and limited interpretability of complex ML [13], to ML
models such as SVR, XGBoost and random forests for weekly bed occupancy in India [16], and
combined ML/deep-learning approaches for bed-capacity planning [17]. Forecasts of ward and room
occupancy have been delivered to administrators through a web dashboard [15], and ML forecasting of
inpatient bed demand has been developed for strategic planning [14].

**Takeaway:** forecasting needs clean historical records of occupancy and admissions; simple
baselines are competitive and easier to explain; and forecasts are most useful inside the tool
administrators already use.

## 5.5 Inter-hospital resource sharing and transfer decision-making

Several studies model transfers between hospitals as optimisation problems. Linear and
mixed-integer programming models that redistribute patients and resources, with robust
optimisation for demand uncertainty, reduced the required surge capacity by at least 85% in
retrospective case studies [18]. Another approach re-routes ICU patients or ventilators between
neighbouring health trusts, constrained by transfer feasibility, using a nearest-neighbour
network [19]. A robust mixed-integer model of bed allocation and ED-to-ED transfers found that a
small number of well-chosen transfers, roughly one every two days around the peak, could remove
most of the need for surge capacity [20]. Other work shows that allowing transfers reduces waiting
time and unmet demand [21], and uses stochastic programming for bed allocation and patient
assignment across collaborating hospitals [22].

**Takeaway:** spare capacity elsewhere, distance/feasibility and demand at the receiving hospital
all matter; transfers are a decision-support problem, and final decisions stay with people.

## 5.6 Research gap

Across the studies reviewed for this project, four gaps stand out:

1. **Explainability at the point of use.** High-performing ML triage models are often opaque, and
   reviews report a significant risk of bias [5][7]. Staff need to see *why* a patient is ranked
   where they are. There is room for a transparent, rule-based baseline that records its reasons
   and can later be compared with an ML model.
2. **Optimisation without an operational system.** Transfer and sharing models [11][12][18]–[22]
   work at regional or state level and need forecasts and mathematical solvers. The reviewed work
   does not provide the day-to-day operational record-keeping (beds, stock, staff, alerts) that such
   models depend on, nor explanations that ward-level staff can act on.
3. **Forecasting needs data that is not collected in structured form.** Forecasting studies
   [13]–[17] rely on years of clean occupancy history. Hospitals that still use registers and
   spreadsheets cannot produce it.
4. **Integration.** In the reviewed work, triage, bed allocation, stock control, shortage alerts
   and inter-hospital coordination are studied separately. A single, locally deployable system
   combining them, with data-integrity guarantees, is a practical gap that a student project can
   address.

**How this project responds:** it combines explainable prioritisation, integrity-safe
allocation, automatic shortage alerts and explained inter-hospital recommendations in one
system (gaps 1, 2 and 4), and it records the structured history (allocations, bed logs, alerts,
patient flow) that the Phase-2 forecasting model will need (gap 3).
