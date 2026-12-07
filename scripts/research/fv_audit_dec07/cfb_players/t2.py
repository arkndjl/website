"""T2 (prereg.md): position terms in the grade to outcome map, one draft class held out."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from calib import load, ct
R = load()
POS = ['QB', 'RB', 'TE', 'EDGE', 'DL', 'LB']
x = np.array([r['fvx'] for r in R]); y = np.array([r['out'] for r in R]); cls = np.array([r['cls'] for r in R])
box = np.array([r['box'] for r in R]); fin = np.array([r['final'] for r in R]); g = np.array([r['g'] for r in R])
f1, f2 = x - 20, np.maximum(0, x - 40)
cell = box.astype(int) * 2 + fin.astype(int)
X0 = np.zeros((len(R), 8))
for c in range(4): X0[cell == c, 2 * c] = f1[cell == c]; X0[cell == c, 2 * c + 1] = f2[cell == c]
XP = np.column_stack([np.where(g == p, f, 0.0) for p in POS for f in (f1, f2)])
X1 = np.hstack([X0, XP])
def oof(X, tr_of):
    P = np.full(len(y), np.nan)
    for c in sorted(set(cls)):
        tr, te = tr_of(c), cls == c
        if tr is None or not te.any(): continue
        b = np.linalg.lstsq(X[tr], y[tr] - 20, rcond=None)[0]; P[te] = np.clip(20 + X[te] @ b, 20, 80)
    return P
loco = lambda c: cls != c
P0, P1 = oof(X0, loco), oof(X1, loco)
d = (P0 - y) ** 2 - (P1 - y) ** 2
res = {}
def rep(name, m):
    gn, t = ct(d[m], cls[m])
    res[name] = {'n': int(m.sum()), 'mse0': round(float(((P0 - y)[m] ** 2).mean()), 3), 'mse1': round(float(((P1 - y)[m] ** 2).mean()), 3), 'gain': round(gn, 3), 't': None if t is None else round(t, 2),
                 'classesBetter': f"{sum(d[m & (cls == c)].mean() > 0 for c in sorted(set(cls[m])))}/{len(set(cls[m]))}"}
    print(name, res[name])
rep('class out, all rows', np.ones(len(y), bool)); rep('class out, x >= 50', x >= 50); rep('class out, x >= 40', x >= 40); rep('class out, x >= 30', x >= 30)
rep('class out, PFN era', ~box); rep('class out, PFN era x >= 30', ~box & (x >= 30)); rep('class out, box era', box)
# forward: fit classes <= 2019, score 2020-23
tr = cls <= 2019; te = cls >= 2020
b0 = np.linalg.lstsq(X0[tr], y[tr] - 20, rcond=None)[0]; b1 = np.linalg.lstsq(X1[tr], y[tr] - 20, rcond=None)[0]
F0, F1 = np.clip(20 + X0 @ b0, 20, 80), np.clip(20 + X1 @ b1, 20, 80); df = (F0 - y) ** 2 - (F1 - y) ** 2
# the forward fit has no PFN-era cells with classes <= 2019 beyond 2019-season rows drafted 2020+, so PFN cells take the box lines there
for name, m in (('forward 2020-23, all', te), ('forward 2020-23, x >= 30', te & (x >= 30)), ('forward 2020-23, box-era rows', te & box)):
    gn, t = ct(df[m], cls[m]); res[name] = {'n': int(m.sum()), 'mse0': round(float(((F0 - y)[m] ** 2).mean()), 3), 'mse1': round(float(((F1 - y)[m] ** 2).mean()), 3), 'gain': round(gn, 3), 't': None if t is None else round(t, 2)}
    print(name, res[name])
# held-out gap by position and band under B0 and after B1
res['gaps'] = {}
for p in ['QB', 'RB', 'WR', 'TE', 'EDGE', 'DL', 'LB']:
    for lo, hi in ((20, 30), (30, 40), (40, 50), (50, 99)):
        m = (g == p) & (x >= lo) & (x < hi)
        if m.sum() < 5: continue
        g0, t0 = ct((y - P0)[m], cls[m]); g1, t1 = ct((y - P1)[m], cls[m])
        res['gaps'][f'{p} {lo}-{hi if hi < 99 else ""}'] = {'n': int(m.sum()), 'given': round(float(x[m].mean()), 1), 'gapB0': round(g0, 1), 'tB0': None if t0 is None else round(t0, 2), 'gapB1': round(g1, 1),
                                                        'gapPfn': round(float((y - P0)[m & ~box].mean()), 1) if (m & ~box).sum() else None, 'nPfn': int((m & ~box).sum())}
        print(' ', f'{p} {lo}-{hi}', res['gaps'][f'{p} {lo}-{hi if hi < 99 else ""}'])
bfull = np.linalg.lstsq(X1, y - 20, rcond=None)[0]
res['coef'] = {p: [round(float(bfull[8 + 2 * i]), 3), round(float(bfull[9 + 2 * i]), 3)] for i, p in enumerate(POS)}
res['base'] = [round(float(v), 3) for v in bfull[:8]]
print(res['coef'], res['base'])
json.dump(res, open(os.path.join(os.path.dirname(__file__), 't2.json'), 'w'), indent=1)
