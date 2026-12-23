#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Round 4 (prereg.md): slope and intercept a tier on basketball's outcome odds.   python3 scripts/research/fv_boards_dec23/cbb_odds.py -> cbb_odds.json"""
import collections, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..'))
import fv_dist_fit as D
S = json.load(open(D.OUT))['cbb']; D.HINGES = S['hinges']; TT = [t for b in D.cbb_terms() for t in b if t[0] in S['scale']]
R = D.cbb_rows(); x = np.array([r['x'] for r in R], float); y = np.array([r['y'] for r in R]); c = np.array([r['season'] for r in R]); CL = sorted(set(c)); T = D.TIERS
KB = np.array([D.bin_of(v) for v in y]); X = D.loc_x(x); Z = D.scale_z(R, TT); ed = [20] + D.EDGES
def tail(tr, te):
    P = D.Model(X.shape[1], Z.shape[1]).fit(X[tr], Z[tr], KB[tr]).predict(X[te], Z[te]); return np.stack([P[:, [j for j, v in enumerate(ed) if v >= t]].sum(1) for t in T], 1)
lg = lambda p: np.log(np.clip(p, 1e-5, 1 - 1e-5) / (1 - np.clip(p, 1e-5, 1 - 1e-5))); sg = lambda z: 1 / (1 + np.exp(-z)); LL = lambda p, h: -(h * np.log(np.clip(p, 1e-5, 1)) + (1 - h) * np.log(np.clip(1 - p, 1e-5, 1)))
def logit(z, h):
    t = np.array([0., 1.]); A = np.stack([np.ones(len(z)), z], 1)
    for _ in range(30): p = sg(A @ t); t = t + np.linalg.solve((A * (p * (1 - p))[:, None]).T @ A + 1e-9 * np.eye(2), A.T @ (h - p))
    return t
H = np.stack([y >= t for t in T], 1).astype(float); la, lb, co = np.zeros(H.shape), np.zeros(H.shape), {}
for q in CL:
    I = np.zeros(H.shape)
    for p in CL:
        if p != q: I[c == p] = tail((c != q) & (c != p), c == p)
    m = c == q; pt = tail(~m, m); la[m] = LL(pt, H[m]); co[int(q)] = []
    for j in range(4): t = logit(lg(I[~m, j]), H[~m, j]); co[int(q)].append([round(float(v), 2) for v in t]); lb[m, j] = LL(sg(t[0] + t[1] * lg(pt[:, j])), H[m, j])
d = (la - lb).mean(1); s = collections.defaultdict(float); hi = x >= 45
for r, v in zip(R, d): s[r['name']] += v - d.mean()
cl = np.array([d[c == q].mean() for q in CL])
out = {'n': len(R), 'll': [round(float(la.mean()), 5), round(float(lb.mean()), 5)], 't': round(float(d.sum() / math.sqrt(sum(v * v for v in s.values()))), 2), 'tClass': round(float(cl.mean() / (cl.std(ddof=1) / len(cl) ** .5)), 2),
       'better': f'{int((cl > 0).sum())}/{len(cl)}', '45+': [int(hi.sum()), round(float(d[hi].mean()), 4)], 'coef': co}
json.dump(out, open(os.path.join(HERE, 'cbb_odds.json'), 'w'), indent=1); print(json.dumps(out))
