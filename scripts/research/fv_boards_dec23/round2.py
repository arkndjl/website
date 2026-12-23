#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Round 2 (prereg.md): a tree blend and the grade's move since last season, CFB 2014-22. Needs scikit-learn.

    python3 scripts/research/fv_boards_dec23/round2.py   # -> round2.json
"""
import gzip, json, math, os, sys
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor as GB
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from test import paired
import fv_dist_fit as D
G7 = D.CFB_POS

A = json.load(gzip.open(os.path.join(ROOT, 'scripts/data/cfb_alltime_rows.json.gz'))); C = json.load(open(os.path.join(ROOT, 'scripts/data/cfb_comps_pool.json')))
prof = {(r[0], r[1], r[2], r[3]): dict(zip(C['cols'], r)) for r in C['rows']}
prev = {(r['id'], r['s']): r['fm'] for r in A if r.get('id')}
R = []
for r in A:
    p = prof.get((r['name'], r['team'], r['s'], r['g']))
    if not p or r['last'] > 2022: continue
    q = prev.get((r['id'], r['s'] - 1)); R.append({**p, **r, 'cls': r['last'], 'prev': q, 'y': p['y']})
y = np.array([r['y'] for r in R]); c = np.array([r['cls'] for r in R]); fm = np.array([r['fm'] for r in R]); box = np.array([float(r['s'] < 2019) for r in R])
H = D.loc_x(fm); yr = np.array([min(6, r['years']) for r in R], float); one = np.ones(len(R))
B = np.column_stack([one, H, box, H * box[:, None], yr >= 3, yr >= 4, yr >= 5]).astype(float)
nz = lambda v: np.nan if v is None else float(v)
X = np.array([[r['fm'], nz(r['z']), nz(r['hs']), nz(r['stars']), r['years'], nz(r['ht']), nz(r['wt']), nz(r['lvl']), r['s'] < 2019] + [r['g'] == g for g in G7] for r in R], float)
has = np.array([float(r['prev'] is not None) for r in R]); mv = np.array([r['fm'] - r['prev'] if r['prev'] is not None else 0.0 for r in R])
BT = np.column_stack([B, mv, has])
ols = lambda A, tr, te: np.clip(A[te] @ np.linalg.lstsq(A[tr], y[tr], rcond=None)[0], 20, 80)
def tree(tr, te): return np.clip(GB(max_depth=3, max_iter=300, learning_rate=.05, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=7).fit(X[tr], y[tr]).predict(X[te]), 20, 80)


def run(folds):
    o = {k: np.full(len(R), np.nan) for k in 'bGT'}
    for tr, te in folds: o['b'][te] = ols(B, tr, te); o['G'][te] = .5 * o['b'][te] + .5 * tree(tr, te); o['T'][te] = ols(BT, tr, te)
    return o


out = {'n': len(R), 'withPrev': int(has.sum())}
o = run([(c != q, c == q) for q in sorted(set(c))]); f = run([(c <= 2018, c >= 2019)]); m = c >= 2019; FR = [r for r, k in zip(R, m) if k]
pf = c >= 2019; pfn = (box == 0)
for k in 'GT':
    out[k] = {**paired(R, o['b'], o[k], fm), 'pfnRows': paired([r for r, z in zip(R, pfn) if z], o['b'][pfn], o[k][pfn], fm[pfn]), 'forward': paired(FR, f['b'][m], f[k][m], fm[m])}
out['T']['coef'] = [round(float(v), 3) for v in np.linalg.lstsq(BT, y, rcond=None)[0][-2:]]
r1 = json.load(open(os.path.join(HERE, 'results.json'))); p = {k: .5 * math.erfc(v / math.sqrt(2)) for k, v in {**{k: r1[k]['t'] for k in 'RWSUOP'}, 'G': out['G']['t'], 'T': out['T']['t']}.items()}
run_ = 0
for i, k in enumerate(sorted(p, key=p.get)):
    run_ = max(run_, min(1, p[k] * (8 - i)))
    if k in out: out[k]['holm8'] = round(run_, 5)
json.dump(out, open(os.path.join(HERE, 'round2.json'), 'w'), indent=1)
for k in out: print(k, json.dumps(out[k]))
