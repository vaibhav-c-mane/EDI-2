"""Run every research gap in order and refresh results + model artifacts.

    python research/run_all.py          (from the repository root, ~6 minutes)
"""
import runpy
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for script in ("gap1_censored_forecast", "gap2_conformal_alerts", "gap3_lookahead_transfers",
               "gap4_stale_data_herding", "gap5_bundle_allocation",
               "real_data_censored_forecast", "real_gap3_transfers"):
    t0 = time.time()
    print(f"\n=== {script} ===")
    runpy.run_path(str(HERE / f"{script}.py"), run_name="__main__")
    print(f"--- {script} done in {time.time() - t0:.1f}s")
