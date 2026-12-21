#!/usr/bin/env python3
"""T1 of prereg.md: the tennis context terms multiplied by 1.25 in a best-of-five match.

    python3 scripts/research/audit_dec21/soctennis/t1_bo5_context.py

One pass at the fit's rating parameters (history cut at 2026-11-30), then the walk-forward blend as wf_probs fits it,
once with the shipped inputs and once with the context terms x1.25 where the match is best of five."""
import json
import math
import os
import pickle
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
import tennis_data as T  # noqa: E402
import tennis_model as M  # noqa: E402

CUT = 20261130
PKL = '/tmp/soctennis/tennis_rec.pkl'
OUT = os.path.join(HERE, 't1_results.json')


def rec():
    if os.path.exists(PKL):
        return pickle.load(open(PKL, 'rb'))
    rows, _, _ = T.load()
    rows = [r for r in rows if r[0] <= CUT]
    P = dict(M.DEFAULT, **json.load(open(M.FIT))['params'])
    _, out = M.run(rows, P, score=lambda r: M.scored(r, 2012 - M.WIN, 2026), cm_lag=M.CM_LAG)
    pickle.dump((P, out), open(PKL, 'wb'))
    return P, out


def feats(x, k5):
    f = M.feats(x)
    if x[0][5] == 5 and k5 != 1.0:
        f = f[:3] + [v * k5 for v in f[3:]]
    return f


def fit(F):
    X = np.vstack([F, -F]); y = np.r_[np.ones(len(F)), np.zeros(len(F))]
    w = np.zeros(F.shape[1]); w[0] = 1.0
    for _ in range(30):
        p = 1 / (1 + np.exp(-(X @ w)))
        H = (X * (p * (1 - p))[:, None]).T @ X
        w = w + np.linalg.solve(H + 1e-3 * np.eye(len(w)), X.T @ (y - p) - 1e-3 * w)
    return w


def wf(recs, k5):
    """log loss a match, walk forward: each season from weights fit on the WIN seasons before it"""
    F = np.array([[feats(x, k5)[i] for i in M.ALL] for x in recs])
    yr = np.array([x[0][0] // 10000 for x in recs])
    d = np.array([x[0][0] for x in recs])
    out = np.full(len(recs), np.nan)
    for y in sorted(set(yr)):
        if y < 2012:
            continue
        w = fit(F[(d >= (y - M.WIN) * 10000) & (d < y * 10000)])
        z = F[yr == y] @ w
        out[yr == y] = np.log1p(np.exp(-z))
    return out


def paired(d, keys):
    by = defaultdict(list)
    for v, k in zip(d, keys):
        by[k].append(v)
    n = len(d)
    if not n:
        return None
    m = float(np.mean(d))
    G = len(by)
    var = sum((sum(v) - m * len(v)) ** 2 for v in by.values()) * G / (G - 1) / n ** 2
    return {'n': n, 'events': G, 'diff': round(m, 6), 't': round(m / math.sqrt(var), 2) if var > 0 else None}


if __name__ == '__main__':
    P, recs = rec()
    a, b = wf(recs, 1.0), wf(recs, 1.25)
    yr = np.array([x[0][0] // 10000 for x in recs])
    ev = np.array([x[0][6] for x in recs])
    bo5 = np.array([x[0][5] == 5 for x in recs])
    res = {'cut': CUT}
    for name, m in (('tune', (yr >= 2012) & (yr <= 2022)), ('held', (yr >= 2023) & (yr <= 2026))):
        res[name] = {'base': round(float(a[m].mean()), 5), 'new': round(float(b[m].mean()), 5),
                     'all': paired((b - a)[m], ev[m]), 'bo5': paired((b - a)[m & bo5], ev[m & bo5])}
    res['heldBySeason'] = {int(y): round(float((b - a)[yr == y].mean()), 6) for y in (2023, 2024, 2025, 2026)}
    json.dump(res, open(OUT, 'w'), indent=1)
    print(json.dumps(res, indent=1))
