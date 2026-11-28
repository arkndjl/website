#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NFL offensive line credit (Nov 28 2026, Noah: "I feel like OL OVR is heavily deflated for NFL, can we fix this?"). The same
team-margin test as test.py (targets 2017-25, one season left out at a time), with the line on its own slope:
  ol      margin = a + b x (sum_g X_g - X_OL) + c x X_OL        (the line's points worth c / b of everyone else's)
  trench  margin = a + b x (sum_g X_g - X_OL - X_DL) + c x (X_OL + X_DL)
Each against pooled on held-out squared error; a form ships at paired t <= -2. The full-sample OL multiplier c / b and its
bootstrap spread say how far the line is under-credited if at all.
python3 scripts/research/nfl_poscredit_nov28/ol.py -> research/nfl_poscredit.json 'ol'"""
import json, os, random, statistics as st, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
import test as T0
from engine import wls, paired_t

G = T0.G; iO = G.index('OL'); iD = G.index('DL')
F = {'pooled': lambda x: [sum(x)], 'ol': lambda x: [sum(x) - x[iO], x[iO]], 'trench': lambda x: [sum(x) - x[iO] - x[iD], x[iO] + x[iD]]}


def fit(R, f): return wls([[1.0] + f(x) for x, _ in R], [v for _, v in R], [1.0] * len(R), ridge=1e-3)


def main():
    T = list(range(2016, 2025)); err = {k: [] for k in F}
    for ho in T:
        tr = [y for y in T if y != ho]; m = T0.gmean(tr)
        TR = [r for y in tr for r in T0.rows(y, m)]; TE = T0.rows(ho, m)
        for k, f in F.items():
            b = fit(TR, f); err[k].append(st.mean((v - sum(bi * xi for bi, xi in zip(b, [1.0] + f(x)))) ** 2 for x, v in TE))
    m = T0.gmean(T); ALL = [r for y in T for r in T0.rows(y, m)]
    b = fit(ALL, F['ol']); random.seed(7); mult = []
    for _ in range(400):
        S = [random.choice(ALL) for _ in ALL]; c = fit(S, F['ol']); mult.append(c[2] / c[1])
    mult.sort()
    out = {'mse': {k: round(st.mean(v), 3) for k, v in err.items()},
           't': {k: paired_t(err[k], err['pooled']) for k in ('ol', 'trench')},
           'wins': {k: sum(1 for a, c in zip(err[k], err['pooled']) if a < c) for k in ('ol', 'trench')}, 'of': len(T),
           'olMult': round(b[2] / b[1], 2), 'olMult90': [round(mult[20], 2), round(mult[379], 2)],
           'rateSd': {g: round(st.pstdev([r['pts'] / r['sn'] * 60 for y in T for r in T0.D[y]['rows'] if r['grp'] == g and r['sn'] >= 300]), 3) for g in G}}
    return out


if __name__ == '__main__':
    o = main(); print(json.dumps(o, indent=1))
    f = os.path.join(ROOT, 'research', 'nfl_poscredit.json'); A = json.load(open(f)); A['ol'] = o
    open(f, 'w').write(json.dumps(A, indent=1) + '\n')
