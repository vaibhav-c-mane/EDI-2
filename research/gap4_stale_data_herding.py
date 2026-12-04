"""Gap 4 - Stale bed data and herding in transfer recommendations (simulation).

Question: the coordination module ranks hospitals by *reported* free beds. If the
bed count is d hours old, every overflow patient in that window is sent to the
same "best" hospital (herding). How much does this cost, and do simple routing
fixes help?

Hourly simulation of the 5-hospital ICU network (capacities and hospital
coordinates from the project seed data; arrival rates from the synthetic dataset):
  * each hospital gets local ICU arrivals (Poisson); length of stay ~ lognormal, mean ~3 days
  * if the local ICU is full the patient needs a transfer; the router sees a bed
    snapshot that is d hours old; travel time = distance / 40 km/h + 0.5 h
  * if the patient arrives at a full ICU it is an over-capacity arrival and must
    be transferred again (repeat transfer); after 3 hops the patient is unplaced.
Routing policies (same random arrivals for every policy = common random numbers):
  top1            current rule: highest weighted score (coordination_service.py)
  soft_reserve    as top1, but the router subtracts its own dispatches that the
                  stale snapshot cannot see yet (soft reservation)
  topk_prop       sample among the top-3 by score, proportional to visible free beds
  soft_topk       soft reservation + top-k proportional
Run: python research/gap4_stale_data_herding.py
"""
import math

import numpy as np
import pandas as pd

from _common import DATA, RESULTS, mean_ci, save_json

CAP = np.array([6, 10, 4, 4, 8])
COORDS = [(20.0000, 78.0000), (20.0450, 78.0300), (19.9500, 78.0900), (20.1200, 77.9300), (20.0200, 78.0600)]
LOS_MEAN_H, LOS_SIGMA = 72.0, 0.5
HOURS, WARMUP = 90 * 24, 7 * 24
DELAYS = [0, 1, 2, 4, 8, 12, 24]
POLICIES = ["top1", "soft_reserve", "topk_prop", "soft_topk"]
LOADS = {"normal": 1.0, "surge": 1.3}
N_SEEDS = 30
MAX_HOPS = 3


def haversine(a, b):
    r = 6371.0
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


DIST = np.array([[haversine(a, b) for b in COORDS] for a in COORDS])
TRAVEL_H = np.ceil(DIST / 40 + 0.5).astype(int)


def base_rates():
    df = pd.read_csv(DATA)
    mean_demand = df.groupby("hospital_id")["icu_bed_demand"].mean().values
    return mean_demand / LOS_MEAN_H        # arrivals per hour (Little's law)


def gen_stream(rng, rates):
    mu = math.log(LOS_MEAN_H) - LOS_SIGMA ** 2 / 2
    arrivals = rng.poisson(rates[None, :], size=(HOURS, len(rates)))
    los = [[np.maximum(1, rng.lognormal(mu, LOS_SIGMA, n).round().astype(int)) for n in row] for row in arrivals]
    u = rng.random((HOURS * len(rates) * 4 + 100))
    return arrivals, los, u


def score(src, free, util):
    prox = np.maximum(0, 1 - DIST[src] / 50)
    cap = np.minimum(1, np.maximum(free, 0))
    return 100 * (0.40 * cap + 0.30 * prox + 0.20 * (1 - util) + 0.10)


def simulate(stream, policy, delay):
    arrivals, los, u = stream
    n = len(CAP)
    occ = np.zeros(n, int)
    discharge = np.zeros((HOURS + 400, n), int)
    hist = np.zeros((HOURS, n), int)
    transit = []                       # (arrive_hour, dest, los, hops, km, origin)
    dispatched = []                    # (hour, dest) for soft reservation
    ui = 0
    m = dict(transfers=0, over_capacity_arrivals=0, repeat_transfers=0, unplaced=0, km=0.0,
             placed_transfers=0, local_admits=0)

    def route(t, src, exclude):
        nonlocal ui
        # snapshot = bed counts recorded at the end of hour t-delay (live counts if delay == 0)
        snap_t = t - delay
        free = CAP - (occ if delay == 0 else hist[max(0, snap_t)])
        if policy in ("soft_reserve", "soft_topk"):
            # router's own dispatches not yet visible as occupied beds in that snapshot
            for (ht, d, at) in dispatched:
                if at > snap_t:
                    free[d] -= 1
        util = 1 - np.clip(free, 0, None) / CAP
        s = score(src, free, util)
        s[src] = -1e9
        for e in exclude:
            s[e] = -1e9
        if policy in ("topk_prop", "soft_topk"):
            order = [j for j in np.argsort(-s) if s[j] > -1e8][:3]
            w = np.array([max(free[j], 0) for j in order], float)
            if w.sum() == 0:
                return order[0]
            w = w / w.sum()
            r = u[ui % len(u)]
            ui += 1
            return order[int(np.searchsorted(np.cumsum(w), r))]
        return int(np.argmax(s))

    def send(t, src, stay, hops, km, origin, tried):
        dest = route(t, src, tried)
        dispatched.append((t, dest, t + TRAVEL_H[src, dest]))
        transit.append((t + TRAVEL_H[src, dest], dest, stay, hops + 1, km + DIST[src, dest], origin, tried + [dest]))
        if t >= WARMUP:
            m["transfers"] += 1
            if hops >= 1:
                m["repeat_transfers"] += 1

    for t in range(HOURS):
        occ -= discharge[t]
        # arrivals in transit
        still = []
        for item in transit:
            at, dest, stay, hops, km, origin, tried = item
            if at > t:
                still.append(item)
                continue
            if occ[dest] < CAP[dest]:
                occ[dest] += 1
                discharge[min(t + stay, len(discharge) - 1), dest] += 1
                if t >= WARMUP:
                    m["placed_transfers"] += 1
                    m["km"] += km
            else:
                if t >= WARMUP:
                    m["over_capacity_arrivals"] += 1
                if hops >= MAX_HOPS:
                    if t >= WARMUP:
                        m["unplaced"] += 1
                else:
                    send(t, dest, stay, hops, km, origin, tried)
                    still.append(transit.pop())
        transit = still
        # local arrivals
        for i in range(n):
            for stay in los[t][i]:
                if occ[i] < CAP[i]:
                    occ[i] += 1
                    discharge[min(t + stay, len(discharge) - 1), i] += 1
                    if t >= WARMUP:
                        m["local_admits"] += 1
                else:
                    send(t, i, stay, 0, 0.0, i, [i])
                    transit.append(transit.pop())
        dispatched = [x for x in dispatched if x[2] > t - delay - 1]
        hist[t] = occ
    m["mean_km_per_placed_transfer"] = m["km"] / max(1, m["placed_transfers"])
    m["over_capacity_rate"] = m["over_capacity_arrivals"] / max(1, m["transfers"])
    return m


def main():
    rates = base_rates()
    rows = []
    for load, mult in LOADS.items():
        for seed in range(N_SEEDS):
            stream = gen_stream(np.random.default_rng(1000 + seed), rates * mult)
            for d in DELAYS:
                for pol in POLICIES:
                    rows.append({"load": load, "seed": seed, "delay_h": d, "policy": pol, **simulate(stream, pol, d)})
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS / "gap4_runs.csv", index=False)
    metrics = ["over_capacity_arrivals", "repeat_transfers", "unplaced", "transfers",
               "over_capacity_rate", "mean_km_per_placed_transfer"]
    summary = {}
    for (load, d, pol), g in df.groupby(["load", "delay_h", "policy"]):
        summary.setdefault(load, {}).setdefault(f"delay_{d}h", {})[pol] = {k: mean_ci(g[k]) for k in metrics}
    # paired comparison vs top1 (same seeds)
    paired = {}
    for (load, d), g in df.groupby(["load", "delay_h"]):
        base = g[g.policy == "top1"].set_index("seed")
        for pol in POLICIES[1:]:
            alt = g[g.policy == pol].set_index("seed")
            diff = alt["over_capacity_arrivals"] - base["over_capacity_arrivals"]
            rel = 1 - alt["over_capacity_arrivals"].sum() / max(1, base["over_capacity_arrivals"].sum())
            paired.setdefault(load, {}).setdefault(f"delay_{d}h", {})[pol] = {
                "over_capacity_arrivals_diff_vs_top1": mean_ci(diff), "relative_reduction": rel}
    save_json("gap4_metrics.json", {
        "description": "Stale bed data + herding, hourly ICU network simulation (synthetic; simulation finding).",
        "settings": {"capacities": CAP.tolist(), "hours": HOURS, "warmup_hours": WARMUP, "seeds": N_SEEDS,
                     "los_mean_h": LOS_MEAN_H, "loads": LOADS, "delays_h": DELAYS, "max_hops": MAX_HOPS},
        "per_90_days_mean_ci": summary, "paired_vs_top1": paired})
    tab = df.groupby(["load", "delay_h", "policy"])[["over_capacity_arrivals", "repeat_transfers", "unplaced", "transfers"]].mean().round(1)
    tab.to_csv(RESULTS / "gap4_summary.csv")
    print(tab.unstack("policy")["over_capacity_arrivals"].to_string())
    print(tab.unstack("policy")["unplaced"].to_string())


if __name__ == "__main__":
    main()
