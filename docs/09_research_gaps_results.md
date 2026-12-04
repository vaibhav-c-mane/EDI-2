# 9. Research Gaps: Implementation and Results (End-Semester)

All results below are **simulation findings on synthetic data** (5 fictional hospitals x 600 days,
`data/hospital_daily_operations_synthetic.csv`). They show how the methods behave, not how a real
hospital would perform. Every number is produced by a script in [`research/`](../research) and saved
in [`research/results/`](../research/results); rerun everything with `python research/run_all.py`
(about 1 minute).

**Time split used everywhere** (by target day): days 1-420 train, 421-510 validation, 511-600 test.

| # | Gap | Type | Script | Results |
|---|---|---|---|---|
| 1 | Censored-demand forecasting | Model training | `gap1_censored_forecast.py` | `gap1_metrics.json`, `gap1_test_summary.csv` |
| 2 | Calibrated shortage alerts | Model training (conformal) | `gap2_conformal_alerts.py` | `gap2_metrics.json`, `gap2_test_summary.csv` |
| 3 | Look-ahead transfer planning | Optimisation (MIP) | `gap3_lookahead_transfers.py` | `gap3_metrics.json`, `gap3_results.csv` |
| 4 | Stale bed data and herding | Simulation | `gap4_stale_data_herding.py` | `gap4_metrics.json`, `gap4_summary.csv` |
| 5 | Whole-set resource allocation | Optimisation (IP) | `gap5_bundle_allocation.py` | `gap5_metrics.json`, `gap5_summary.csv` |

---

## 9.1 Gap 1: Forecasting true demand from capped occupancy

**Problem.** Hospitals record occupied beds, and occupied beds cannot exceed capacity:
`occupied = min(demand, capacity)`. A model trained on occupancy learns the cap, so it
under-forecasts exactly on the days that matter (full wards). In our data the general ward of
Green Valley is full on 182 of 600 days and the CityCare ICU on 141.

**Method.** Inputs use only what a hospital observes (occupancy history, admissions, ED arrivals,
discharges, transfers out, calendar, surge flag); true demand is used **only** as the evaluation
target. Horizons 1-7 days, one pooled model for all 10 hospital-ward series.
- Naive: persistence, linear regression and LightGBM trained on occupancy.
- Censoring-aware: a **Tobit** model (right-censored Gaussian likelihood; Tobin, 1958) with
  heteroscedastic sigma, and **LightGBM with a custom Tobit loss** (gradient and Hessian of the
  censored log-likelihood).
- Metric: **MASE** (Hyndman & Koehler, 2006) against true demand; scale = mean absolute
  day-to-day change of demand on training days. MAPE is not used because it is undefined at zero.

**Test results (all horizons):**

| Model | MASE all days | MASE full-ward days | MASE shortage days | Bias on full-ward days |
|---|---|---|---|---|
| Persistence | 1.780 | 2.107 | 2.527 | -2.15 |
| Linear on occupancy | 1.706 | 2.860 | 3.386 | -2.90 |
| LightGBM on occupancy | 1.621 | 2.651 | 3.186 | -2.66 |
| Tobit (linear) | 1.667 | 2.337 | 2.810 | -2.38 |
| **LightGBM + Tobit loss** | **1.590** | **2.101** | **2.526** | **-2.03** |

**Finding.** Accounting for censoring lowered error on full-ward days by 18% for linear models
(2.86 to 2.34) and 21% for LightGBM (2.65 to 2.10), and LightGBM + Tobit was best overall
(selected on validation, now served by `/api/prediction`). **Limitation:** every model still
under-forecasts during shortages (bias about -2 beds), because today's occupancy, the strongest
input, is itself capped. A waiting-list or turned-away count would remove most of this bias.

## 9.2 Gap 2: Calibrated shortage alerts

**Problem.** The current alert fires when free beds fall to 10% (general) or 15% (ICU). It has no
horizon and no probability.

**Method.** From Gap 1 forecasts we build a conformal predictive distribution: residuals
(scaled by the Tobit sigma) from the last 60 days whose outcome is known, per ward and horizon.
`P(demand > capacity on day t+h)` = share of residual draws above capacity.
`P(shortage within k days) = 1 - prod(1 - P_h)`. Alert when P >= tau, with tau tuned on validation
for F1. Interval coverage uses **Adaptive Conformal Inference** (Gibbs & Candes, 2021), which updates
the miscoverage level online, compared with static split conformal.
*Assumption:* whether patients waited or were turned away is logged after the day ends, so the
outcome becomes known with a lag.

**Test results:**

| Window | Method | Precision | Recall | F1 | False alarms | Brier |
|---|---|---|---|---|---|---|
| 1 day | Conformal (tau 0.30) | 0.482 | 0.678 | 0.564 | 88 | 0.085 |
| 1 day | Current fixed rule | 0.453 | 0.926 | 0.609 | 135 | - |
| 3 days | Conformal (tau 0.40) | 0.583 | 0.782 | 0.668 | 110 | 0.123 |
| 3 days | Current fixed rule | 0.619 | 0.777 | 0.689 | 94 | - |
| 7 days | Conformal (tau 0.40) | 0.610 | **0.834** | **0.705** | 158 | 0.166 |
| 7 days | Current fixed rule | 0.741 | 0.618 | 0.674 | 64 | - |

90% interval coverage on test: **ACI 90.6%** (target 90%) vs static split conformal 86.8%;
on full-ward days ACI 83.0% vs static 73.3%.

**Finding (mixed, reported honestly).** For a 1-3 day window the simple fixed rule is as good or
better: tomorrow's shortage is mostly visible today. The probabilistic alert adds value for the
**7-day window** (recall 0.83 vs 0.62, F1 0.705 vs 0.674), gives a calibrated probability the
fixed rule cannot, and ACI keeps coverage on target where static conformal drifts below it.

## 9.3 Gap 3: Look-ahead transfer planning and boomerang transfers

**Problem.** Coordination today looks at today's free beds only. A patient sent to a hospital that
fills up tomorrow must be moved again ("boomerang").

**Method.** Daily simulation over test days. Each day, overflow patients are assigned in one batch
by a **PuLP/CBC mixed-integer program** over a 3-day horizon: minimise distance + waiting
penalty + penalty for forecast overflow at the destination on days t+1 and t+2, with a hard
constraint that today's inflow cannot exceed today's free beds (no double booking).
Transferred patients stay 3 days (ICU) / 4 days (general).

**Test results (ICU + general):**

| Policy | Transfers | Boomerangs | Boomerang rate | km |
|---|---|---|---|---|
| Greedy, today only (current) | 110 | 22 | 20.0% | 975 |
| MIP, naive forecast | 109 | 21 | 19.3% | 937 |
| MIP, censoring-aware forecast | 108 | 19 | 17.6% | 925 |
| **MIP, censoring-aware 80th percentile** | **100** | **11** | **11.0%** | **874** |
| MIP, perfect forecast (bound) | 97 | 7 | 7.2% | 802 |

**Finding.** Look-ahead with point forecasts helps a little; planning against the 80th percentile
of the censoring-aware forecast halves boomerangs (22 to 11) and cuts travel by 10%. Numbers are
small (one 90-day test period), so treat them as indicative. Look-ahead transfer optimisation
itself is established (e.g. Dijkstra et al., 2023; Parker et al., 2020); the contribution here is
evaluating it with censoring-aware vs naive forecasts.

## 9.4 Gap 4: Stale bed data and herding

**Problem.** Bed counts shared between hospitals are often hours old. If every overflow patient is
sent to the "best" hospital in the same stale snapshot, they pile up there (herding).

**Method.** Hourly simulation of the 5-hospital ICU network (capacities and coordinates from the
seed data, arrival rates from the dataset, length of stay about 3 days), 90 days, 30 random seeds
with common random numbers. Bed data age d = 0, 1, 2, 4, 8, 12, 24 hours. Policies: top-1 by the
current weighted score; **soft reservation** (the router subtracts its own dispatches the snapshot
cannot see yet); top-k proportional; both combined. Over-capacity arrivals must be transferred
again (max 3 hops).

**Over-capacity arrivals per 90 days (mean of 30 seeds):**

| Load | Data age | Top-1 (current) | Soft reservation | Top-k prop. | Soft + top-k |
|---|---|---|---|---|---|
| Normal | 0 h | 8.5 | 7.6 | 8.7 | 7.7 |
| Normal | 8 h | 17.3 | 13.5 | 16.8 | 14.9 |
| Normal | 24 h | 28.9 | **21.4** | 26.1 | 24.2 |
| Surge x1.3 | 0 h | 110.2 | 107.4 | 110.3 | 109.1 |
| Surge x1.3 | 8 h | 167.1 | **147.8** | 167.4 | 152.4 |
| Surge x1.3 | 24 h | 215.3 | **181.0** | 207.6 | 181.7 |

**Finding.** Staleness roughly doubles over-capacity arrivals (surge: 110 at 0 h to 215 at 24 h).
Soft reservation is the simplest effective fix: 12% fewer at 8 h and 16% fewer at 24 h under surge
(26% at 24 h under normal load). Randomising among the top-k alone helps little. Unplaced patients
are driven by total network capacity and barely change. Full CIs are in `gap4_metrics.json`.

## 9.5 Gap 5: Whole-set resource allocation and stranded capacity

**Problem.** The current system allocates a bed (`bed_service.allocate_bed`) and each resource
(`resource_service.allocate_requirement`) separately. A patient can get an ICU bed but no
ventilator; that bed is "stranded".

**Method.** Daily scenarios for test days from the dataset (new ICU/general patients incl. waiting
queue; free beds, ventilators, nurse slots, ambulances from the previous day; oxygen stock from seed
data). Bundles: Critical = ICU bed + ventilator + 2 oxygen + 2 nurse slots; Severe = ICU bed + oxygen
+ 2 nurse slots; Moderate = general bed + oxygen + nurse slot; Mild = general bed + nurse slot; +1
ambulance if treated at another hospital. Integer program maximises priority-weighted patients who
receive their **whole** bundle (weights 8/4/2/1).

**Test results (90 days, 1,557 patients):**

| Policy | Fully served | Critical served | Priority-weighted | Units allocated | Stranded units | Stranded share |
|---|---|---|---|---|---|---|
| One-at-a-time (current) | 535 | 102/257 | 1,631 | 3,493 | 1,694 | **48.5%** |
| Whole bundle, greedy, local | 586 | 102/257 | 1,708 | 1,927 | 0 | 0% |
| Whole bundle, IP, local | 586 | 102/257 | 1,708 | 1,927 | 0 | 0% |
| Whole bundle, IP, network + ambulance | 1,003 | 204/257 | 3,199 | 3,956 | 0 | 0% |

**Finding.** Allocating one resource at a time strands almost half of the allocated units. Making
allocation all-or-nothing frees those units and serves 9.5% more patients at the same hospital.
Locally, a priority-ordered greedy bundle rule already matches the IP; the IP's extra value comes
from pooling across hospitals with ambulance limits (1,003 fully served, but with 481 transfers,
which a real system would weigh against transfer risk).

---

## References for this chapter
- Tobin, J. (1958). Estimation of relationships for limited dependent variables. *Econometrica*, 26(1), 24-36.
- Hyndman, R. J., & Koehler, A. B. (2006). Another look at measures of forecast accuracy. *International Journal of Forecasting*, 22(4), 679-688.
- Ke, G. et al. (2017). LightGBM: A highly efficient gradient boosting decision tree. *NeurIPS 2017*.
- Gibbs, I., & Candes, E. (2021). Adaptive conformal inference under distribution shift. *NeurIPS 2021*.
- Dijkstra, S. et al. (2023). *Omega* (look-ahead, fair balancing of COVID-19 patients over hospitals).
- Parker, F. et al. (2020). Optimal resource and demand redistribution for healthcare systems under stress from COVID-19. arXiv:2011.03528.
- Candes, E., Lei, L., & Ren, Z. (2021). Conformalized survival analysis. arXiv:2103.09763 (conformal prediction with censored outcomes; closest work to Gap 2).
- Doldo, P., & Pender, J. (2022). arXiv:2205.00070 (routing on delayed queue information can cause oscillation) (closest theory to Gap 4).
- Dong, J., Yom-Tov, E., & Yom-Tov, G. B. (2019). *Management Science*. doi:10.1287/mnsc.2018.3048 (published ED wait times shift where patients go).
- Vohra, N. et al. (2023). *Health Affairs*. doi:10.1377/hlthaff.2022.01657 (load imbalance across US hospital regions during COVID-19).
- Interhospital transfer optimisation, *Manufacturing & Service Operations Management* (2025). doi:10.1287/msom.2025.0497.
- Blanco, V., Gazquez, R., & Leal, M. (2022). *TOP*. doi:10.1007/s11750-022-00643-3 (equipment allocation; closest work to Gap 5).

Entries given with a description instead of a title should be verified against the DOI before submission.
