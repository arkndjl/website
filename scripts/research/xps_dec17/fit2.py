#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""XPS research, round 2 (prereg.md amendment): the weights a position are fit on next season's plays. Each play's
EPA in season T is regressed on the sum, over the 22 players on the field, of their season T-1 shrunk parts (offense
parts with a + sign, defense parts with a - sign, so every weight is EPA a play added or saved and kept >= 0), with a
count a group of players who have no T-1 read (free sign) and an intercept. XPS = 60 x sum of weight x part.

Same gates as round 1 (fit.py), walk forward on 2022-25; pooling and ridge picked on the tune seasons only.

    python3 scripts/research/xps_dec17/plays.py ; python3 scripts/research/xps_dec17/fit2.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import lsq_linear
from scipy.sparse import csr_matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit as F1   # noqa: E402

C = F1.C
COLS = [(g, n) for g in F1.GROUPS for n in [p[0] for p in F1.PARTS[g]] + ['pm']]
NUIS = [('new', g) for g in F1.GROUPS]
CI = {c: i for i, c in enumerate(COLS)}
NC = len(COLS) + len(NUIS)
_PL = {}


def plays(y):
    if y not in _PL:
        _PL[y] = pd.read_parquet(os.path.join(C, f'plays_{y}.parquet'))
    return _PL[y]


def player_matrix(d, F, S):
    """players of season S -> row of NC values (their parts in their S group's columns)"""
    A = d[(d.half == 'all') & (d.season == S)]
    rows = {}
    for g in F1.GROUPS:
        a = A[A.grp == g]
        names = [p[0] for p in F1.PARTS[g]] + ['pm']
        M = np.column_stack([F[(g, n)].reindex(a.index).fillna(0.0).to_numpy() for n in names])
        for pid, v in zip(a.pid, M):
            r = np.zeros(NC)
            for n, x in zip(names, v):
                r[CI[(g, n)]] = x
            rows[pid] = r
    grp = dict(zip(A.pid, A.grp))
    return rows, grp


def play_design(d, F, T, grp_T):
    """X (plays of T x NC) and y; grp_T: each player's group in T for the no-history counts"""
    rows, _ = player_matrix(d, F, T - 1)
    P = plays(T)
    ids = {}
    vals = []
    rr, cc, vv = [], [], []
    for i, (o, de) in enumerate(zip(P.offense_players.str.split(';'), P.defense_players.str.split(';'))):
        for sgn, ps in ((1.0, o), (-1.0, de)):
            for p in ps:
                if not p:
                    continue
                if p in rows:
                    j = ids.get(p)
                    if j is None:
                        j = ids[p] = len(ids); vals.append(rows[p])
                    rr.append(i); cc.append(j); vv.append(sgn)
                else:
                    g = grp_T.get(p)
                    if g:
                        rr.append(i); cc.append(-1 - F1.GROUPS.index(g)); vv.append(1.0)
    rr, cc, vv = np.array(rr), np.array(cc), np.array(vv)
    known = cc >= 0
    Inc = csr_matrix((vv[known], (rr[known], cc[known])), shape=(len(P), len(ids)))
    X = np.asarray(Inc @ np.vstack(vals)) if vals else np.zeros((len(P), NC))
    nr, ng = rr[~known], -1 - cc[~known]
    np.add.at(X, (nr, len(COLS) + ng), 1.0)
    return X, P.epa.to_numpy()


_DES = {}


def design_T(d, F, T, key):
    k = (key, T)
    if k not in _DES:
        A = d[(d.half == 'all') & (d.season == T)]
        _DES[k] = play_design(d, F, T, dict(zip(A.pid, A.grp)))
    return _DES[k]


def train_play(d, F, targets, lam, key):
    Xs, ys = zip(*[design_T(d, F, T, key) for T in targets])
    X = np.vstack(Xs); y = np.concatenate(ys)
    ym = y.mean(); xm = X.mean(axis=0)
    Xc = X - xm
    pen = np.sqrt(lam) * np.eye(NC)
    pen[len(COLS):, len(COLS):] = 0.0         # no-history counts are not shrunk
    A = np.vstack([Xc, pen]); b = np.concatenate([y - ym, np.zeros(NC)])
    lo = np.r_[np.zeros(len(COLS)), np.full(len(NUIS), -np.inf)]
    r = lsq_linear(A, b, bounds=(lo, np.inf), lsmr_tol='auto', max_iter=5000)
    coef = r.x
    W = {}
    for g in F1.GROUPS:
        names = [p[0] for p in F1.PARTS[g]] + ['pm']
        W[g] = (np.array([coef[CI[(g, n)]] for n in names]), 0.0, names)
    return W, coef, ym - xm @ coef


def play_mse(d, F, T, coef, b0, key):
    X, y = design_T(d, F, T, key)
    return float(np.mean((X @ coef + b0 - y) ** 2)), len(y)


def main():
    d = F1.load()
    Z = F1.zparts(d)
    K = F1.split_k(d, Z)
    P = F1.pairs(d)
    best = None
    for wi, wts in enumerate(((1.0,), (1.0, .5), (1.0, .7, .5))):
        F = F1.pooled(d, Z, K, wts)
        for lam in (1e3, 1e4, 1e5, 1e6):
            s = n = 0.0
            for ty in F1.TUNE:
                _, coef, b0 = train_play(d, F, [t for t in F1.TUNE if t != ty], lam, wi)
                m, k = play_mse(d, F, ty, coef, b0, wi)
                s += m * k; n += k
            print('tune', wts, lam, round(s / n, 6), flush=True)
            if best is None or s / n < best[0]:
                best = (s / n, wts, lam, wi)
    _, WTS, LAM, WI = best
    F = F1.pooled(d, Z, K, WTS)
    PX = F1.pxp_rows()

    # route round 1's gates through the play-level weights
    def train(P_, F_, targets, lam):
        return train_play(d, F_, [t for t in targets if t >= 2017], LAM, WI)[0]
    F1.train = train
    rows = []
    for ty in F1.HELD:
        W = train(P, F, list(range(2017, ty)), LAM)
        tr = P[P.season1 < ty]; te = P[P.season1 == ty]
        for g in F1.GROUPS:
            a = te[te.grp == g]; b = tr[tr.grp == g]
            if not len(a):
                continue
            xs_tr, xs_te = F1.predict(F, W, g, b.index), F1.predict(F, W, g, a.index)
            px = lambda s_, p_, i: np.array([PX.get((s, p), (np.nan, np.nan))[i] for s, p in zip(s_, p_)])

            def cal(xtr, xte):
                ok = ~np.isnan(xtr); w = b.sn1.to_numpy()[ok]
                Am = np.column_stack([np.ones(ok.sum()), xtr[ok]])
                c, *_ = np.linalg.lstsq(Am * np.sqrt(w)[:, None], b.pm1.to_numpy()[ok] * np.sqrt(w), rcond=None)
                return c[0] + c[1] * np.where(np.isnan(xte), np.nanmean(xtr), xte)
            rows.append({'g': g, 'ty': ty, 'y': a.pm1.to_numpy(), 'w': a.sn1.to_numpy().astype(float),
                         'xps': cal(xs_tr, xs_te), 'pxp': cal(px(b.season, b.pid, 0), px(a.season, a.pid, 0)),
                         'has': ~np.isnan(px(a.season, a.pid, 0))})

    def g2(rs):
        y = np.concatenate([r['y'][r['has']] for r in rs]); w = np.concatenate([r['w'][r['has']] for r in rs])
        e = {k: (np.concatenate([r[k][r['has']] for r in rs]) - y) ** 2 for k in ('xps', 'pxp')}
        return {'xps': round(float(np.sum(w * e['xps']) / w.sum()) * 1e4, 3), 'pxp': round(float(np.sum(w * e['pxp']) / w.sum()) * 1e4, 3),
                't': round(F1.tpaired(e['xps'], e['pxp'], w), 2), 'n': int(len(y))}
    res = {'round': 2, 'wts': WTS, 'lam': LAM, 'tune_play_mse': best[0]}
    res['G2'] = {'all': g2(rows), 'byPos': {g: g2([r for r in rows if r['g'] == g]) for g in F1.GROUPS}}
    res['G1'] = F1.team_gate(d, P, F, PX, LAM)
    final = train(P, F, list(range(2017, 2026)), LAM)
    res['weights'] = {g: {n: round(float(c) * 60, 3) for n, c in zip(W_[2], W_[0])} for g, W_ in final.items()}
    # spread of XPS among regulars (40%+ of side snaps), 2025
    A = d[(d.half == 'all') & (d.season == 2025)]
    sp = {}
    for g in F1.GROUPS:
        a = A[(A.grp == g)]
        v = F1.predict(F, final, g, a.index) * 60
        reg = a.sn.to_numpy() >= 400
        sp[g] = {'sd': round(float(v[reg].std()), 2), 'p90': round(float(np.quantile(v[reg], .9)), 2), 'p10': round(float(np.quantile(v[reg], .1)), 2)}
    res['spread2025'] = sp
    json.dump(res, open(os.path.join(F1.HERE, 'results_r2.json'), 'w'), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
