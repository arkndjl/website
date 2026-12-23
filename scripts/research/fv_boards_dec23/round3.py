#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Round 3 (prereg.md): the tree blend through the board's own chain (grade, consensus, odds), class held out. Needs scikit-learn.

    node scripts/cfb_fv_refit.mjs --dist=scripts/.cache/fvdist/cfb_rows.json; python3 scripts/research/fv_boards_dec23/round3.py   # -> round3.json
"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import round2 as Q
from round2 import R as POOL, X as PX, y as py, c as pc, D, GB, paired
from test import cons_fv, TT, fit, mean, odds
ROWS = D.cfb_rows(); CLS = [2019, 2020, 2021, 2022, 2023]   # 2023 = earlier seasons only
at = {}
for i, r in enumerate(POOL): at.setdefault((r['name'], r['g'], r['s'], r['cls']), i)
ix = np.array([at.get((r['name'], r['g'], r['s'], r['last']), -1) for r in ROWS]); c = np.array([r['last'] for r in ROWS]); y = np.array([r['y'] for r in ROWS]); fm = np.array([r['fm'] for r in ROWS])
NB = [{**r, 'dt': None} for r in ROWS]; GRID = np.arange(20, 80.01, .25)
ALL = list(range(PX.shape[1])); SETS = {'all': ALL, 'noSize': [j for j in ALL if j not in (5, 6)], 'noPedigree': [j for j in ALL if j not in (2, 3)], 'gradeOnly': [0]}
CACHE = {}


def tree(drop, cols, hi=None):
    """tree headline for every pool row, trained without the classes in drop"""
    k = (tuple(sorted(drop)), tuple(cols), hi)
    if k not in CACHE:
        tr = ~np.isin(pc, list(drop)) if hi is None else pc <= hi
        CACHE[k] = np.clip(GB(max_depth=3, max_iter=300, learning_rate=.05, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=7).fit(PX[tr][:, cols], py[tr]).predict(PX[:, cols]), 20, 80)
    return CACHE[k]


def back(M, rows, g, t):
    """the grade whose headline is halfway from this grade's headline to the tree's"""
    P = np.stack([mean(M, rows, np.full(len(rows), v)) for v in GRID], 1); h = .5 * mean(M, rows, g) + .5 * t
    P = np.maximum.accumulate(P, 1); return np.array([np.interp(v, p, GRID) for v, p in zip(h, P)])


def chain(tr, te, cols, inner):
    """headline and odds of the held-out rows: base and arm"""
    Mt = fit([r for r, k in zip(ROWS, tr) if k], np.array([r['x'] for r in ROWS])[tr])
    x0 = np.array([r['x'] for r in ROWS]); g1 = fm.copy()
    for q in sorted(set(c)):
        m = (c == q) & (ix >= 0) & (tr | te)
        if m.any(): g1[m] = back(Mt, [NB[i] for i in np.where(m)[0]], fm[m], inner(q, cols)[ix[m]])
    x1 = np.array([g + (float(cons_fv(r['dt'])) - g) * .5 if r['dt'] else g for g, r in zip(g1, ROWS)])
    M1 = fit([r for r, k in zip(ROWS, tr) if k], x1[tr]); T = [r for r, k in zip(ROWS, te) if k]
    return mean(Mt, T, x0[te]), mean(M1, T, x1[te]), odds(Mt, T, x0[te]), odds(M1, T, x1[te]), g1


def main():
    out = {'n': len(ROWS), 'joined': round(float((ix >= 0).mean()), 3)}; x0 = np.array([r['x'] for r in ROWS]); fl = D.floor_share(y)
    for nm, cols in SETS.items():
        a, b = np.zeros(len(ROWS)), np.zeros(len(ROWS)); Pa, Pb = np.zeros((len(ROWS), len(D.EDGES) + 1)), np.zeros((len(ROWS), len(D.EDGES) + 1))
        for q in CLS:
            te = c == q; a[te], b[te], Pa[te], Pb[te], _ = chain(~te, te, cols, lambda p, k: tree({q, p}, k))
        o = paired(ROWS, a, b, x0); L = np.array([bool(r['dt']) for r in ROWS]); s = lambda m: paired([r for r, k in zip(ROWS, m) if k], a[m], b[m], x0[m])
        o['rps'] = [D.scores(Pa, y, fl, fast=True), D.scores(Pb, y, fl, fast=True)]
        if nm == 'all':
            o['listed'], o['unlisted'] = s(L), s(~L); o['early'] = s(np.array([not r['final'] for r in ROWS])); o['years1-2'] = s(np.array([r['years'] <= 2.5 for r in ROWS])); o['4-5 star yr1-2'] = s(np.array([r['years'] <= 2.5 and (r['stars'] or 0) >= 4 for r in ROWS]))
            o['pos'] = {g: [z['n'], z['t'], z['all']['gain'], z['45+']['given'], z['45+']['arm'], z['45+']['became']] for g in D.CFB_POS for z in [s(np.array([r['g'] == g for r in ROWS]))]}
        te = c >= 2021; a, b, *_ = chain(c <= 2020, te, cols, lambda p, k: tree(set(), k, 2020) if p > 2020 else tree({p, 2021, 2022}, k)); o['forward'] = paired([r for r, k in zip(ROWS, te) if k], a, b, x0[te])
        out[nm] = o
    json.dump(out, open(os.path.join(HERE, 'round3.json'), 'w'), indent=1)
    for k in out: print(k, json.dumps(out[k]) if k != 'all' else json.dumps(out[k], indent=0).replace('\n', ' '))


if __name__ == '__main__': main()
