# 7. Mid-Semester Scope, Limitations and Future Scope

## 7.1 Mid-semester scope

| Area | Status |
|---|---|
| PostgreSQL schema with PK/FK/CHECK/UNIQUE constraints (12 tables) | Implemented |
| Fictional seed data demonstrating every shortage scenario | Implemented |
| Dashboard, hospitals, patients, beds, staff, ambulances, resources | Implemented, connected to PostgreSQL |
| Rule-based priority scoring with reasons | Implemented |
| Bed and resource allocation with history and integrity guarantees | Implemented |
| Automatic shortage detection and alert lifecycle | Implemented |
| Multi-hospital coordination (recommendation-only) | Implemented |
| Reports and CSV export | Implemented |
| **Prediction Module** | **Phase-2 prototype**: page and API return fixed, clearly labelled demonstration values. *Actual ML model will be trained and integrated during the End-Semester phase. Current values are demonstration data.* |

## 7.2 Limitations

1. **No trained ML model yet.** Forecast charts show demonstration values only.
2. **Priority score is not clinically validated.** Weights and bands are informed by published
   triage and early-warning concepts but chosen by the author; the score must not be used for
   real patients.
3. **Fictional data.** All hospitals, people and figures are invented; results say nothing about
   real hospital performance.
4. **Waiting time is a recorded value**, entered at triage, rather than computed continuously from
   arrival time.
5. **Straight-line distance.** Coordination uses haversine distance, not road travel time or
   traffic.
6. **Heuristic ranking, not optimisation.** Coordination ranks hospitals for one need at a time;
   it does not optimise transfers across all patients simultaneously as in the operations-research
   literature.
7. **Fixed thresholds.** Shortage thresholds are global constants, not tuned per hospital.
8. **No authentication or roles.** Any user of the local app has full admin rights; there is no
   audit of *who* performed an action.
9. **Single machine.** Designed for local use; not load-tested or deployed.
10. **Staff scheduling is simplified** to a status and shift; there are no rosters or skill-mix
    rules.

## 7.3 Future scope

**End-semester (Phase 2)**

1. Generate a longer synthetic history (daily admissions, occupancy, resource use) and store
   daily snapshots.
2. Train and compare forecasting models: seasonal baseline, ARIMA/SARIMA, gradient boosting on
   lag features, and LSTM if data allows. Evaluate with MAE, RMSE and MAPE on held-out periods.
3. Serve predictions from a `/api/prediction` endpoint and replace the demonstration values.
4. Use forecasts in shortage detection (*expected* shortages) and coordination (*expected*
   spare capacity).

**Beyond the course**

5. Login with roles (administrator, ward staff, viewer) and an audit trail of user actions.
6. Road-distance and travel-time estimates for transfers.
7. Optimisation-based transfer planning across many patients (linear/mixed-integer programming).
8. Per-hospital configurable thresholds and notification by e-mail/SMS.
9. Integration with hospital information systems through standards such as HL7 FHIR.
10. Comparison of the rule-based priority score with an ML triage model under clinical guidance.

> **End-Semester update:** several limitations above have since been addressed (real data, login, robustness). See [09_research_gaps_results.md, section 9.8](09_research_gaps_results.md#98-status-of-the-limitations).
