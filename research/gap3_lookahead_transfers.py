"""Gap 3 - Look-ahead transfer planning (rolling-horizon MIP) and boomerang transfers.

Question: the current coordination module looks only at today's free beds, one
patient at a time. A patient sent to a hospital that fills up tomorrow must be
moved again (a "boomerang"). Does a 3-day look-ahead batch plan reduce
boomerangs, and does it matter whether its forecasts are censoring-aware?

Daily simulation over the TEST period (days 511-598) for each ward type:
  load_j(t) = true own demand_j(t) - patients moved out + patients moved in
  (moved patients stay LOS days at the destination: ICU 3, general 4)
  overflow_i(t) = max(0, load_i(t) - cap_i) patients must be transferred today.
Policies
  greedy_today   current behaviour: each overflow patient goes to the hospital with
                 most free beds today (decrementing as it assigns), nearest on ties
  mip_naive      PuLP/CBC MIP over days t..t+2 using occupancy-trained forecasts (lgbm_occ)
  mip_corrected  same MIP using censoring-aware forecasts (lgbm_tobit, Gap 1)
  mip_corrected_p80  same MIP planning against the 80th percentile of the
                 censoring-aware forecast (forecast + 0.84 * Tobit sigma): risk-averse
  mip_oracle     same MIP with perfect knowledge of true demand (upper bound)
MIP (per day, batch over all overflow patients, so no bed is double-booked):
  min  0.01*km*x_ij + 100*wait_i + sum_k w_k*40*s_jk
  s.t. sum_j x_ij + wait_i = overflow_i
       inflow_j <= free_j(today)                      (hard: no double booking today)
       forecast_load_j(t+k) + inflow_j <= cap_j + s_jk, k = 1, 2
Boomerang = a hospital overflows on a day while it still holds patients that
were transferred in (min(overflow, transferred-in patients present)).
Run: python research/gap3_lookahead_transfers.py  (after gap1)
"""
import numpy as np
import pandas as pd
import pulp

from _common import DATA, RESULTS, save_json
from app.ml.features import WARDS, load
from gap4_stale_data_herding import DIST

LOS = {"icu": 3, "general": 4}
START, END = 511, 598
PERIODS = {"validation_421_508": (421, 508), "test_511_598": (511, 598)}
WEIGHTS = {1: 0.7, 2: 0.5}
POLICIES = ["greedy_today", "mip_naive", "mip_corrected", "mip_corrected_p80", "mip_oracle"]


def series(raw):
    out = {}
    for ward, w in WARDS.items():
        d = raw.pivot(index="day", columns="hospital_id", values=w["demand"]).sort_index()
        c = raw.groupby("hospital_id")[w["cap"]].first().sort_index().values
        out[ward] = (d, c)
    return out


def forecast_lookup(pred, model):
    p = pred[pred.h <= 2].copy()
    if model == "lgbm_tobit_p80":
        p[model] = p["lgbm_tobit"] + 0.84 * p["tobit_sigma"]
    return {(r.ward, r.hospital_id, r.day, int(r.h)): float(getattr(r, model)) for r in p.itertuples()}


def solve_mip(over, free, proj, cap):
    n = len(cap)
    prob = pulp.LpProblem("transfers", pulp.LpMinimize)
    src = [i for i in range(n) if over[i] > 0]
    dst = [j for j in range(n) if over[j] == 0 and free[j] > 0]
    x = {(i, j): pulp.LpVariable(f"x_{i}_{j}", 0, cat="Integer") for i in src for j in dst}
    wait = {i: pulp.LpVariable(f"w_{i}", 0) for i in src}
    s = {(j, k): pulp.LpVariable(f"s_{j}_{k}", 0) for j in dst for k in WEIGHTS}
    prob += (pulp.lpSum(0.01 * DIST[i, j] * v for (i, j), v in x.items()) + pulp.lpSum(100 * v for v in wait.values())
             + pulp.lpSum(WEIGHTS[k] * 40 * v for (j, k), v in s.items()))
    for i in src:
        prob += pulp.lpSum(x[i, j] for j in dst) + wait[i] == over[i]
    for j in dst:
        inflow = pulp.lpSum(x[i, j] for i in src)
        prob += inflow <= free[j]
        for k in WEIGHTS:
            prob += proj[j][k] + inflow <= cap[j] + s[j, k]
    prob.solve(pulp.PULP_CBC_CMD(msg=0, timeLimit=10))
    return {(i, j): int(round(v.value() or 0)) for (i, j), v in x.items() if (v.value() or 0) > 0.5}


def greedy(over, free, cap):
    free = free.copy()
    plan = {}
    for i in np.argsort(-over):
        for _ in range(int(over[i])):
            cands = [j for j in range(len(cap)) if j != i and over[j] == 0 and free[j] > 0]
            if not cands:
                break
            j = max(cands, key=lambda j: (free[j], -DIST[i, j]))
            plan[(i, j)] = plan.get((i, j), 0) + 1
            free[j] -= 1
    return plan


def simulate(ward, demand, cap, policy, fc, start=START, end=END):
    n, los = len(cap), LOS[ward]
    cohorts = []          # (src, dst, count, last_day_inclusive)
    m = dict(transfers=0, boomerangs=0, waiting_patient_days=0, km=0.0, overflow_days=0)
    hosp = list(demand.columns)

    def moved(t):
        out_, in_ = np.zeros(n), np.zeros(n)
        for (i, j, c, last) in cohorts:
            if last >= t:
                out_[i] += c
                in_[j] += c
        return out_, in_

    for t in range(start, end + 1):
        out_, in_ = moved(t)
        load_t = demand.loc[t].values - out_ + in_
        over = np.maximum(0, load_t - cap).astype(int)
        m["boomerangs"] += int(np.minimum(over, in_).sum())
        free = np.maximum(0, cap - load_t).astype(int)
        if over.sum() == 0:
            continue
        if policy == "greedy_today":
            plan = greedy(over, free, cap)
        else:
            proj = {}
            for j in range(n):
                proj[j] = {}
                for k in WEIGHTS:
                    o2, i2 = moved(t + k)
                    if policy == "mip_oracle":
                        dhat = demand.loc[t + k].values[j]
                    else:
                        model = {"mip_naive": "lgbm_occ", "mip_corrected": "lgbm_tobit",
                                 "mip_corrected_p80": "lgbm_tobit_p80"}[policy]
                        dhat = fc[model][(ward, hosp[j], t, k)]
                    proj[j][k] = dhat - o2[j] + i2[j]
            plan = solve_mip(over, free, proj, cap)
        for (i, j), c in plan.items():
            cohorts.append((i, j, c, t + los - 1))
            m["transfers"] += c
            m["km"] += c * DIST[i, j]
        out_, in_ = moved(t)
        after = demand.loc[t].values - out_ + in_
        waiting = np.maximum(0, after - cap)
        m["waiting_patient_days"] += int(waiting.sum())
        m["overflow_days"] += int((waiting > 0).sum())
    m["boomerang_rate"] = m["boomerangs"] / max(1, m["transfers"])
    return m


def main():
    raw = load(DATA)
    pred = pd.read_csv(RESULTS / "gap1_predictions_val_test.csv")
    fc = {m: forecast_lookup(pred, m) for m in ("lgbm_occ", "lgbm_tobit", "lgbm_tobit_p80")}
    rows, robust = [], []
    for ward, (demand, cap) in series(raw).items():
        for pol in POLICIES:
            rows.append({"ward": ward, "policy": pol, **simulate(ward, demand, cap, pol, fc)})
            for period, (a, b) in PERIODS.items():
                robust.append({"period": period, "ward": ward, "policy": pol, **simulate(ward, demand, cap, pol, fc, a, b)})
    rb = pd.DataFrame(robust).groupby(["period", "policy"])[["transfers", "boomerangs", "km"]].sum().reset_index()
    rb["boomerang_rate"] = rb.boomerangs / rb.transfers.clip(lower=1)
    rb.to_csv(RESULTS / "gap3_robustness_periods.csv", index=False)
    print(rb.round(3).to_string())
    df = pd.DataFrame(rows)
    tot = df.groupby("policy")[["transfers", "boomerangs", "waiting_patient_days", "km"]].sum()
    tot["boomerang_rate"] = tot.boomerangs / tot.transfers.clip(lower=1)
    df.to_csv(RESULTS / "gap3_results.csv", index=False)
    save_json("gap3_metrics.json", {
        "description": "Look-ahead transfer MIP vs greedy, test days 511-598 (synthetic; simulation finding).",
        "settings": {"los_days": LOS, "horizon_days": 3, "lookahead_weights": WEIGHTS, "solver": "CBC via PuLP"},
        "by_ward": df.to_dict(orient="records"), "total": tot.reset_index().to_dict(orient="records"),
        "robustness_two_periods": rb.to_dict(orient="records")})
    print(df.round(3).to_string())
    print(tot.round(3).to_string())


if __name__ == "__main__":
    main()
