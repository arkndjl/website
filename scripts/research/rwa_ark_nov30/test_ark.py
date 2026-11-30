#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Q2b of prereg.md: ARK Rating's stat weights as a description of the map -> data/rwa_ark_research.json "ark"
    python3 scripts/research/rwa_ark_nov30/test_ark.py"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib as L  # noqa: E402

OUT = os.path.join(L.ROOT, 'data', 'rwa_ark_research.json')
SIGN = np.array([1, -1, 1, 1, 1, 1, 1, 1, 1, 1, 1], float)


def teams(M, F):
    """one row a team-map with five lines: (sum of the five's stats, round share - .5, season, day, game)"""
    key = M.g * 2 + M.side
    n = len(M.games) * 2
    X = np.zeros((n, F.shape[1]))
    np.add.at(X, key, F)
    cnt = np.bincount(key, None, n)
    y = np.zeros(n)
    y[key] = M.y - .5
    ok = cnt == 5
    return X[ok], y[ok], np.repeat(M.gseason, 2)[ok], np.repeat(M.gat // L.DAY, 2)[ok], np.repeat(np.arange(len(M.games)), 2)[ok]


def ols(X, y, sign=None, l2=1e-6):
    """weights on the five-sum (centred); sign: wrong-signed columns pinned to 0 and the rest refit"""
    mu, sd = X.mean(0), X.std(0) + 1e-12
    Z = (X - mu) / sd
    on = list(range(X.shape[1]))
    while True:
        A = Z[:, on]
        w = np.linalg.solve(A.T @ A + l2 * len(y) * np.eye(len(on)), A.T @ (y - y.mean()))
        b = np.zeros(X.shape[1])
        b[on] = w / sd[on]
        bad = [i for i in on if sign is not None and i < len(sign) and b[i] * sign[i] < 0]
        if not bad:
            return b
        on = [i for i in on if i not in bad]


def tt(e1, e0, day):
    d = e1 - e0
    u = np.unique(day, return_inverse=True)[1]
    v = np.bincount(u, d)
    return {'n': int(len(d)), 'days': int(len(v)), 'base': round(float(e0.mean()), 6), 'new': round(float(e1.mean()), 6),
            't': round(float(v.mean() / (v.std(ddof=1) / math.sqrt(len(v)))), 2)}


def main():
    ms, M, X5 = L.load()
    F11 = M.A[:, :-1]
    F16 = np.column_stack([F11, X5])
    out = {}
    X, y, sn, day, g = teams(M, F16)
    tr, te = sn <= 57, sn >= 58
    mu = X[tr].mean(0)
    Xc = X - mu
    var = float(((y[te] - y[te].mean()) ** 2).mean())
    W = {'live': np.concatenate([L.ark_beta(), np.zeros(5)]),
         'ols': np.concatenate([ols(X[tr][:, :11], y[tr]), np.zeros(5)]),
         'sign': np.concatenate([ols(X[tr][:, :11], y[tr], SIGN), np.zeros(5)]),
         'plus': ols(X[tr], y[tr], SIGN)}
    err = {k: (y - Xc @ b) ** 2 for k, b in W.items()}
    for k, b in W.items():
        out[k] = {'beta': dict(zip(L.FEATS + L.XTRA, [round(float(v), 4) for v in b])), 'r2_held': round(1 - float(err[k][te].mean()) / var, 4),
                  'r2_fit': round(1 - float(err[k][tr].mean()) / float(((y[tr] - y[tr].mean()) ** 2).mean()), 4)}
        print(k, out[k], file=sys.stderr)

    def gate(a, b):
        al = tt(err[a][te], err[b][te], day[te])
        by = {str(s): tt(err[a][sn == s], err[b][sn == s], day[sn == s]) for s in (58, 59)}
        return {'all': al, 'seasons': by, 'pass': bool(al['t'] <= -2 and all(v['new'] < v['base'] for v in by.values()))}
    out['tests'] = {'ols_vs_live': gate('ols', 'live'), 'sign_vs_live': gate('sign', 'live'), 'ols_vs_sign': gate('ols', 'sign'),
                    'plus_vs_sign': gate('plus', 'sign'), 'plus_vs_ols': gate('plus', 'ols')}
    for k, v in out['tests'].items():
        print(k, v['all'], 'PASS' if v['pass'] else 'fail', file=sys.stderr)
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    old['ark'] = out
    json.dump(old, open(OUT, 'w'), indent=1)


if __name__ == '__main__' and '--ridge' not in sys.argv:
    main()


# ---- the amendment: the page's own ridge fit (toward the prior weights), on league maps -------------------------
PRIOR = np.array([0.12, -0.12, 0.05, 0.04, 0.06, 0.12, 0.02, 0.005, 0.03, 0.02, 0.01])


def ridge(X, y, lam, cap):
    """fetch_esea.mjs ARK_MODEL: X = (own five's sum - the other five's) / 2, y = round margin / 2R; ridge toward PRIOR
    on standardised columns, wrong-signed weights pinned to 0, clutch capped"""
    sd = np.sqrt((X ** 2).mean(0)) + 1e-12
    pinned = set()
    beta = None
    for _ in range(X.shape[1]):
        on = [i for i in range(X.shape[1]) if i not in pinned]
        yp = y - X[:, on] @ PRIOR[on]
        Z = X[:, on] / sd[on]
        w = np.linalg.solve(Z.T @ Z + lam * len(y) * np.eye(len(on)), Z.T @ yp)
        beta = np.zeros(X.shape[1])
        beta[on] = PRIOR[on] + w / sd[on]
        bad = [i for i in on if beta[i] * SIGN[i] < 0]
        if not bad:
            break
        pinned.update(bad)
    if cap:
        beta[5] = min(beta[5], cap)
    return beta


def main_ridge():
    ms, M, X5 = L.load()
    X, y, sn, day, g = teams(M, M.A[:, :-1])
    # the other five's sum on the same map: rows come in pairs (side 0, side 1) when both sides have five
    pair = np.zeros(len(g), int)
    idx = {}
    for i, gi in enumerate(g):
        if gi in idx:
            pair[i], pair[idx[gi]] = idx[gi], i
        else:
            idx[gi] = i
            pair[i] = -1
    ok = pair >= 0
    D = (X - X[np.maximum(pair, 0)]) / 2
    tr, te = (sn <= 57) & ok, (sn >= 58) & ok
    mu = X[sn <= 57].mean(0)
    own = lambda b: (y - (X - mu) @ b) ** 2          # the registered target: the five's own sum against its round share
    grid = []
    a, b_ = (sn <= 55) & ok, (sn >= 56) & (sn <= 57) & ok
    for lam in (.15, .05, .015, .005):
        for cap in (.20, None):
            bt = ridge(D[a], y[a], lam, cap)
            grid.append((float(own(bt)[b_].mean()), lam, cap))
    grid.sort(key=lambda t: t[0])
    _, lam, cap = grid[0]
    bt = ridge(D[tr], y[tr], lam, cap)
    live = L.ark_beta()
    e1, e0 = own(bt), own(live)
    var = float(((y[te] - y[te].mean()) ** 2).mean())
    al = tt(e1[te], e0[te], day[te])
    by = {str(s): tt(e1[(sn == s) & ok], e0[(sn == s) & ok], day[(sn == s) & ok]) for s in (58, 59)}
    res = {'grid': [[round(v, 6), l, c] for v, l, c in grid], 'lam': lam, 'cap': cap, 'beta': dict(zip(L.FEATS, [round(float(v), 4) for v in bt])),
           'mu': dict(zip(L.FEATS, [round(float(v), 5) for v in mu / 5])),
           'r2_held': round(1 - float(e1[te].mean()) / var, 4), 'r2_held_live': round(1 - float(e0[te].mean()) / var, 4),
           'vs_live': {'all': al, 'seasons': by, 'pass': bool(al['t'] <= -2 and all(v['new'] < v['base'] for v in by.values()))}}
    print(res, file=sys.stderr)
    old = json.load(open(OUT))
    old['ark']['ridge'] = res
    json.dump(old, open(OUT, 'w'), indent=1)


if __name__ == '__main__' and '--ridge' in sys.argv:
    main_ridge()
