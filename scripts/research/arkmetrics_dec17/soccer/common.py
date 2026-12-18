# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Shared by the Dec 17 soccer tests: the results file and the paired t over folds."""
import json, math, os
import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'results.json')


def put(key, val):
    try:
        d = json.load(open(OUT))
    except (OSError, ValueError):
        d = {}
    d[key] = val
    json.dump(d, open(OUT, 'w'), indent=1, allow_nan=False)


def tstat(d):
    """paired t of fold differences and its one-sided p (toward the sign of the mean)"""
    d = np.asarray(d, float); n = len(d)
    sd = d.std(ddof=1)
    if n < 2 or sd == 0:
        return 0.0, 1.0
    t = float(d.mean() / (sd / math.sqrt(n)))
    return round(t, 2), round(float(stats.t.sf(abs(t), n - 1)), 5)
