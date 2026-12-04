"""Shared paths and helpers for research scripts (run from repo root)."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
DATA = ROOT / "data" / "hospital_daily_operations_synthetic.csv"
RESULTS = ROOT / "research" / "results"
ARTIFACTS = ROOT / "backend" / "app" / "ml" / "artifacts"
RESULTS.mkdir(parents=True, exist_ok=True)
ARTIFACTS.mkdir(parents=True, exist_ok=True)
SEED = 42


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else round(float(o), 4)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def save_json(name: str, obj) -> Path:
    p = RESULTS / name
    p.write_text(json.dumps(_clean(obj), indent=2))
    return p


def mean_ci(x, z=1.96):
    x = np.asarray(x, float)
    m = x.mean()
    h = z * x.std(ddof=1) / np.sqrt(len(x)) if len(x) > 1 else 0.0
    return {"mean": m, "ci95": [m - h, m + h]}
