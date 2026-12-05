"""Gap 5 - Whole-set (bundle) resource allocation and stranded capacity.

Question: the current system allocates a bed (bed_service.allocate_bed) and each
medical resource (resource_service.allocate_requirement) independently, one at a
time. A patient can receive an ICU bed but no ventilator; that bed is then
"stranded": occupied but unable to deliver care. Does allocating the whole set
(bed + ventilator + oxygen + nurse time + ambulance) jointly do better?

Daily scenarios for the TEST period (days 511-600, 5 hospitals) built from the
synthetic dataset: new patients = that day's ICU and general admissions plus the
waiting queue (shortfall); free capacity = beds, ventilators, nurse slots and
ambulances left over from the previous day; oxygen stock from the seed data.
Bundles (per patient):
  Critical : ICU bed, ventilator, 2 oxygen cylinders, 2 nurse slots
  Severe   : ICU bed, 1 oxygen cylinder, 2 nurse slots
  Moderate : general bed, 1 oxygen cylinder, 1 nurse slot
  Mild     : general bed, 1 nurse slot
  + 1 ambulance (from source or destination) if treated at another hospital.
Policies
  current_sequential  beds first by priority, then each resource separately by
                      priority, local hospital only (the current behaviour)
  greedy_bundle       priority order, give the whole bundle or nothing, local only
  ip_bundle_local     integer program, whole bundle, local only
  ip_bundle_network   integer program, whole bundle, may use another hospital (+ambulance)
Metrics: priority-weighted patients fully served; stranded units = units given to
patients whose bundle is incomplete; stranded share = stranded / allocated units.
Run: python research/gap5_bundle_allocation.py
"""
import numpy as np
import pandas as pd
import pulp

from _common import DATA, RESULTS, SEED, save_json
from app.ml.features import load
from gap4_stale_data_herding import DIST

RES = ["icu_bed", "general_bed", "ventilator", "oxygen", "nurse_slot", "ambulance"]
BUNDLE = {
    "Critical": {"icu_bed": 1, "ventilator": 1, "oxygen": 2, "nurse_slot": 2},
    "Severe": {"icu_bed": 1, "oxygen": 1, "nurse_slot": 2},
    "Moderate": {"general_bed": 1, "oxygen": 1, "nurse_slot": 1},
    "Mild": {"general_bed": 1, "nurse_slot": 1},
}
WEIGHT = {"Critical": 8, "Severe": 4, "Moderate": 2, "Mild": 1}
ORDER = ["Critical", "Severe", "Moderate", "Mild"]
OXYGEN_STOCK = [40, 65, 7, 22, 55]        # seed_data.py available oxygen cylinders
NURSE_SLOTS_PER_NURSE = 4                   # ICU patient uses 2 slots, ward patient 1
START, END = 511, 600


def scenarios(raw):
    rng = np.random.default_rng(SEED)
    out = []
    for t in range(START, END + 1):
        today = raw[raw.day == t].sort_values("hospital_id")
        prev = raw[raw.day == t - 1].sort_values("hospital_id")
        hospitals = []
        for (_, r), (_, p) in zip(today.iterrows(), prev.iterrows()):
            icu_new = int(r.admissions_icu + r.icu_bed_shortfall)
            gen_new = int(r.admissions_general + r.general_bed_shortfall)
            n_crit = int(rng.binomial(icu_new, 0.55))
            n_mod = int(rng.binomial(gen_new, 0.5))
            icu_used = max(0, p.icu_beds_occupied - int(r.discharges * 0.3))
            gen_used = max(0, p.general_beds_occupied - int(r.discharges * 0.7))
            cap = {
                "icu_bed": int(max(0, r.icu_beds_total - icu_used)),
                "general_bed": int(max(0, r.general_beds_total - gen_used)),
                "ventilator": int(max(0, r.ventilators_total - p.ventilators_in_use)),
                "oxygen": int(max(0, OXYGEN_STOCK[r.hospital_id - 1] - p.oxygen_cylinders_used)),
                "nurse_slot": int(max(0, r.nurses_on_duty * NURSE_SLOTS_PER_NURSE - 2 * icu_used - gen_used)),
                "ambulance": int(r.ambulances_available),
            }
            patients = (["Critical"] * n_crit + ["Severe"] * (icu_new - n_crit)
                        + ["Moderate"] * n_mod + ["Mild"] * (gen_new - n_mod))
            hospitals.append({"cap": cap, "patients": patients})
        out.append((t, hospitals))
    return out


def flatten(hospitals):
    return [(h, sev) for h, hs in enumerate(hospitals) for sev in hs["patients"]]


def evaluate(pats, given, served_at):
    """given[p] = dict of units allocated; served_at[p] = hospital or None."""
    m = {"weighted_served": 0, "patients": len(pats), "fully_served": 0, "allocated_units": 0,
         "stranded_units": 0, "transfers": 0}
    for sev in ORDER:
        m[f"served_{sev}"] = 0
        m[f"total_{sev}"] = 0
    for p, (h, sev) in enumerate(pats):
        units = sum(given[p].values())
        m["allocated_units"] += units
        m[f"total_{sev}"] += 1
        full = all(given[p].get(k, 0) >= v for k, v in BUNDLE[sev].items())
        if full:
            m["fully_served"] += 1
            m["weighted_served"] += WEIGHT[sev]
            m[f"served_{sev}"] += 1
            if served_at[p] is not None and served_at[p] != h:
                m["transfers"] += 1
        else:
            m["stranded_units"] += units
    return m


def current_sequential(hospitals):
    pats = flatten(hospitals)
    cap = [dict(h["cap"]) for h in hospitals]
    given = [dict() for _ in pats]
    order = sorted(range(len(pats)), key=lambda p: ORDER.index(pats[p][1]))
    # stage 1: beds; stage 2..: each resource separately (independent modules)
    for res in ["icu_bed", "general_bed", "ventilator", "oxygen", "nurse_slot"]:
        for p in order:
            h, sev = pats[p]
            need = BUNDLE[sev].get(res, 0)
            q = min(need, cap[h][res])
            if q:
                cap[h][res] -= q
                given[p][res] = q
    return evaluate(pats, given, [pats[p][0] for p in range(len(pats))])


def greedy_bundle(hospitals):
    pats = flatten(hospitals)
    cap = [dict(h["cap"]) for h in hospitals]
    given = [dict() for _ in pats]
    for p in sorted(range(len(pats)), key=lambda p: ORDER.index(pats[p][1])):
        h, sev = pats[p]
        if all(cap[h][k] >= v for k, v in BUNDLE[sev].items()):
            for k, v in BUNDLE[sev].items():
                cap[h][k] -= v
            given[p] = dict(BUNDLE[sev])
    return evaluate(pats, given, [pats[p][0] for p in range(len(pats))])


def ip_bundle(hospitals, network, transfer_penalty=0.0):
    pats = flatten(hospitals)
    n = len(hospitals)
    if not pats:
        return evaluate(pats, [], [])
    prob = pulp.LpProblem("bundle", pulp.LpMaximize)
    x = {}
    for p, (h, sev) in enumerate(pats):
        for j in (range(n) if network else [h]):
            x[p, j] = pulp.LpVariable(f"x_{p}_{j}", cat="Binary")
    # ambulance for transfer: amb[p, j, a] where a = source or destination fleet
    amb = {}
    if network:
        for (p, j) in x:
            h = pats[p][0]
            if j != h:
                for a in (h, j):
                    amb[p, j, a] = pulp.LpVariable(f"a_{p}_{j}_{a}", cat="Binary")
                prob += amb[p, j, h] + amb[p, j, j] == x[p, j]
    prob += (pulp.lpSum(WEIGHT[pats[p][1]] * v for (p, j), v in x.items())
             - pulp.lpSum(0.001 * DIST[pats[p][0], j] * v for (p, j), v in x.items())
             - pulp.lpSum(transfer_penalty * v for (p, j), v in x.items() if j != pats[p][0]))
    for p in range(len(pats)):
        prob += pulp.lpSum(v for (q, j), v in x.items() if q == p) <= 1
    for j in range(n):
        for res in RES[:-1]:
            prob += pulp.lpSum(BUNDLE[pats[p][1]].get(res, 0) * v for (p, jj), v in x.items() if jj == j) \
                <= hospitals[j]["cap"][res]
        if network:
            prob += pulp.lpSum(v for (p, jj, a), v in amb.items() if a == j) <= hospitals[j]["cap"]["ambulance"]
    prob.solve(pulp.PULP_CBC_CMD(msg=0, timeLimit=20))
    given = [dict() for _ in pats]
    served = [None] * len(pats)
    for (p, j), v in x.items():
        if (v.value() or 0) > 0.5:
            given[p] = dict(BUNDLE[pats[p][1]])
            if j != pats[p][0]:
                given[p]["ambulance"] = 1
            served[p] = j
    return evaluate(pats, given, served)


POLICIES = {"current_sequential": current_sequential, "greedy_bundle": greedy_bundle,
            "ip_bundle_local": lambda hs: ip_bundle(hs, False), "ip_bundle_network": lambda hs: ip_bundle(hs, True),
            # transfer-risk sensitivity: a transfer costs as much as serving a Moderate (2) / Severe (4) patient
            "ip_bundle_network_penalty2": lambda hs: ip_bundle(hs, True, 2.5),
            "ip_bundle_network_penalty4": lambda hs: ip_bundle(hs, True, 4.5)}


def main():
    raw = load(DATA)
    rows = []
    for t, hospitals in scenarios(raw):
        for name, fn in POLICIES.items():
            rows.append({"day": t, "policy": name, **fn(hospitals)})
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS / "gap5_daily.csv", index=False)
    tot = df.groupby("policy").sum(numeric_only=True).drop(columns="day")
    tot["stranded_share"] = tot.stranded_units / tot.allocated_units.clip(lower=1)
    tot["fully_served_rate"] = tot.fully_served / tot.patients
    tot["critical_served_rate"] = tot.served_Critical / tot.total_Critical.clip(lower=1)
    tot = tot.loc[list(POLICIES)]
    save_json("gap5_metrics.json", {
        "description": "Whole-set allocation vs one-at-a-time, test days 511-600 (synthetic; simulation finding).",
        "bundles": BUNDLE, "priority_weights": WEIGHT,
        "days_with_any_stranding_current": int((df[df.policy == "current_sequential"].stranded_units > 0).sum()),
        "total": tot.reset_index().to_dict(orient="records")})
    tot.reset_index().to_csv(RESULTS / "gap5_summary.csv", index=False)
    print(tot[["patients", "fully_served", "weighted_served", "served_Critical", "total_Critical", "allocated_units",
               "stranded_units", "stranded_share", "transfers"]].round(3).to_string())


if __name__ == "__main__":
    main()
