# Research Mapping

This file maps each research area to the project features it informed.

**Honesty statement.** No algorithm in this project was copied from a paper. The priority score,
shortage rules and coordination score are the author's own transparent, rule-based designs. The
research listed here informed *which inputs are used*, *which behaviours the system has*, and
*what is planned for Phase 2*. Where the project deliberately differs from the research (for
example using a weighted ranking instead of mathematical optimisation), this is stated.
Reference numbers refer to [references.md](references.md).

## Summary

| Research area | Key references | Project features |
|---|---|---|
| Patient prioritisation / triage | [1]–[7] | Priority score and levels, reasons, red-flag overrides, live preview |
| Hospital bed allocation | [8]–[10] | Bed allocation rules, eligible-patient ordering, event-driven re-evaluation |
| Healthcare resource allocation | [11], [12] | Per-hospital stock with thresholds, requirements, allocation limits, reusable vs consumable |
| Capacity forecasting | [13]–[17] | Prediction Module prototype, data collected for Phase 2 |
| Inter-hospital resource sharing | [11], [12], [18], [19] | Cross-hospital capacity search, spare-capacity calculation |
| Transfer decision-making | [18]–[22] | Ranked, explained, recommendation-only transfers with recorded decisions |

## Detailed mapping

### 1. Patient prioritisation and triage

| What the research shows | How it is used in the project | Difference / limitation |
|---|---|---|
| Triage scales (ESI [2]) turn clinical state into ordered urgency levels | Four priority levels (Critical/High/Medium/Low) from a 0–100 score | Levels are the project's own, not ESI levels |
| NEWS2 [1] awards points to vital-sign bands | SpO₂ and heart rate contribute points by band (`services/priority.py`) | Bands and points are simplified and **not clinically validated** |
| Oxygen saturation and age are among the most-retained ML predictors [5] | SpO₂ (up to 15 points) and age risk (up to 10) are explicit inputs | Chosen by the literature, weighted by the author |
| ML triage can outperform scales but has bias and transparency concerns [3][5][6][7] | Every point is stored with a written reason and shown in the UI | Rule-based by design; an ML model is Phase 2 |
| Triage systems use single "discriminators" that override totals | Red-flag overrides: SpO₂ < 85% → Critical; Critical severity → at least High | Inspired by the idea; the specific thresholds are the author's |

### 2. Hospital bed allocation

| What the research shows | How it is used | Difference |
|---|---|---|
| Bed decisions must respect unit/type constraints [9] | Bed type must match the patient's required type; same-hospital rule | No cost optimisation |
| Dynamic bed problems are handled by re-solving at each event [10] | Shortages and alerts are recomputed after **every** change inside the same transaction | Rule re-evaluation, not re-optimisation |
| Flexible use of beds across units helps flow [8] | Coordination shows spare beds in other hospitals; maintenance status models temporarily unusable beds | Borrowing across departments within a hospital is future scope |
| Waiting cost matters [9] | Eligible patients for a bed are listed by priority score, then waiting time | Ordering only; the admin makes the choice |

### 3. Healthcare resource allocation

| What the research shows | How it is used | Difference |
|---|---|---|
| Sharing a critical resource requires knowing inventory per location [11][12] | `resources` table: total/available/threshold per hospital, with live stock status | Single-network view, no stockpile optimisation |
| Shortage is defined against demand, not just stock [11] | A resource alert is raised when pending patient demand exceeds available stock | Deterministic comparison, no demand uncertainty |
| Reusable equipment (ventilators) can be redeployed [11][12] | Reusable items are returned to stock on release/discharge; consumables (blood, oxygen) are not | — |
| — | Allocation can never exceed availability or go negative (row locks + CHECK constraints) | Engineering requirement of the project |

### 4. Capacity forecasting

| What the research shows | How it is used | Difference |
|---|---|---|
| Forecasting needs structured occupancy/admission history [13]–[17] | Every bed allocation/release and resource allocation is logged with timestamps | History of the demo dataset is short |
| Interpretable baselines (e.g. Prophet) are competitive and cheaper to maintain [13] | Phase-2 plan starts with a seasonal baseline, then ARIMA, gradient boosting and LSTM | Not trained yet |
| Forecasts are most useful inside an administrator dashboard [15] | Prediction page placed inside the same app, with the same charts | Currently demonstration values, clearly labelled |
| Common metrics: MAE, RMSE, MAPE [13][16] | Planned evaluation metrics | — |

### 5. Inter-hospital resource sharing

| What the research shows | How it is used | Difference |
|---|---|---|
| Redistributing demand and resources between facilities reduces required surge capacity [18] | Capacity search across all hospitals for ICU beds, general beds or any resource | Search and rank, no network optimisation |
| Transfers must be feasible; nearest neighbours are preferred [19] | Distance (haversine) is part of the score; hospitals are shown with km | Straight-line distance, not road travel time |
| The receiving hospital's own demand must be protected | **Spare capacity** = available − that hospital's own waiting demand; hospitals without enough spare are excluded | Author's rule |

### 6. Transfer decision-making

| What the research shows | How it is used | Difference |
|---|---|---|
| Transfer choice balances capacity, distance and load [18][20][22] | Score = 40% capacity + 30% proximity + 20% load + 10% transport, shown as a breakdown | Transparent weighted ranking, **not** an optimisation model |
| A few good transfers have a large effect [20] | Only needs with a local shortage get recommendations, ranked best first | — |
| Transfers reduce waiting and unmet demand [21] | Patients with unmet needs are listed, local shortage first, then by priority | — |
| Decisions remain with clinicians and administrators | Recommendation-only: saving/accepting records a decision and reasons, and **never** moves a patient | Deliberate safety choice |

## What is planned for Phase 2 (end-semester)

| Area | Planned extension informed by research |
|---|---|
| Forecasting | Train and compare baseline, ARIMA/SARIMA, gradient boosting and (if data allows) LSTM for daily general-bed, ICU and admission demand; evaluate with MAE/RMSE/MAPE on held-out time periods [13][16][17] |
| Triage | Use the rule-based score as a transparent baseline and compare any ML model against it, reporting risk-of-bias considerations [5][7] |
| Coordination | Feed forecasts into coordination so that recommendations consider *expected* capacity, a step towards the forecast-driven models in [18][20] |
