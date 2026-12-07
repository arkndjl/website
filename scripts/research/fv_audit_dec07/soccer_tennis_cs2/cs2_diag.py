"""Addendum 2: CS2 prospect grade, non-overlapping tune / held check and calibration cuts. Reads only."""
import datetime as dt
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cs2_players as CP  # noqa: E402

fitj = json.load(open(os.path.join(ROOT, 'data', 'cs2_players_fit.json')))
live = json.load(open(os.path.join(ROOT, 'data', 'cs2_players.json')))
p = fitj['params']
M = CP.Maps()
c = CP.contributions(M, np.array([fitj['beta'][k] for k in CP.STATS]) if isinstance(fitj['beta'], dict) else fitj['beta'], np.array(fitj['mline']), p.get('pm', 0.0))
pdir = CP.load_pdir()
SD1 = live['t1sd'] / (p['a'] / 2)           # the T1 pool's SD in rating units (today's)
FVU = 10 / SD1
print('maps', len(M.games), 'last', dt.date.fromordinal(int(M.gd.max())), 'sd1', round(SD1, 3), 'FV per rating unit', round(FVU, 2), flush=True)


def rows_at(T):
    pr = CP.prospect_rows(M, c, p, T, pdir)
    thF, _ = CP.ratings(M, c, T + 365, p)
    fut, rf = CP.window_stats(M, c, thF, T, T + 365, p)
    i = pr['i'][rf[pr['i']] >= 600]
    return dict(T=T, i=i, th=pr['th'][i], age=pr['age'][i], ss=pr['ss'][i], y=fut[i], w=np.minimum(rf[i], 3000), r12=pr['r12'][i],
                nPool=len(pr['i']))


CUTS = ['2024-10-01', '2025-01-01', '2025-04-01', '2025-07-01', '2025-10-01']
D = {s: rows_at(dt.date.fromisoformat(s).toordinal()) for s in CUTS}
for s in CUTS:
    print(s, 'pool', D[s]['nPool'], 'with 600+ later rounds', len(D[s]['y']), 'age missing', round(float(np.isnan(D[s]['age']).mean()), 3), flush=True)


def X(R, cols):
    return np.column_stack([np.ones(len(R['y']))] + [np.nan_to_num(R[k] - (22 if k == 'age' else 0)) for k in cols])


def wm(x, w):
    return float((x * w).sum() / w.sum())


def tst(d):
    d = np.asarray(d, float)
    return round(float(d.mean() / (d.std(ddof=1) + 1e-12) * math.sqrt(len(d))), 2)


FORMS = {'rating now': ['th'], 'rating + age': ['th', 'age'], 'rating + age + S/A share': ['th', 'age', 'ss']}
out = {'sd1': SD1, 'fvPerUnit': FVU, 'rows': {s: dict(pool=D[s]['nPool'], n=int(len(D[s]['y']))) for s in CUTS}}
# ---- non-overlapping: fit 2024-10-01, score 2025-10-01
A, H = D['2024-10-01'], D['2025-10-01']
res = {}
for nm, cols in FORMS.items():
    b = CP.ols(X(A, cols), A['y'], A['w'])
    e = H['y'] - X(H, cols) @ b
    res[nm] = dict(b=[round(float(v), 4) for v in b], mse=round(wm(e * e, H['w']), 4), bias=round(wm(e, H['w']), 3), biasFV=round(wm(e, H['w']) * FVU, 2),
                   tBias=tst(H['w'] * e), slope=round(float(np.polyfit(X(H, cols) @ b, H['y'], 1, w=np.sqrt(H['w']))[0]), 3), e=e)
for nm, vs in (('rating + age', 'rating now'), ('rating + age + S/A share', 'rating now'), ('rating + age + S/A share', 'rating + age')):
    res[nm]['t vs ' + vs] = tst(H['w'] * (res[nm]['e'] ** 2 - res[vs]['e'] ** 2))
for r in res.values():
    del r['e']
out['nonOverlap'] = dict(nTune=int(len(A['y'])), nHeld=int(len(H['y'])), forms=res)
print(json.dumps(out['nonOverlap'], indent=1), flush=True)

# ---- calibration of the live coefficients on the held cutoffs
keep = fitj['prospects']['models'][fitj['prospects']['keep']]
cols, b = keep['cols'], np.array(keep['b'])
cal = {}
for label, cuts in (('held 2025-07, 2025-10', CUTS[3:]), ('tune 2024-10 to 2025-04', CUTS[:3])):
    R = {k: np.concatenate([D[s][k] for s in cuts]) for k in ('th', 'age', 'ss', 'y', 'w', 'r12', 'i')}
    pred = X(R, cols) @ b
    e = R['y'] - pred

    def cut(m):
        if m.sum() < 5:
            return None
        return dict(n=int(m.sum()), players=int(len(set(R['i'][m]))), pred=round(wm(pred[m], R['w'][m]), 3), real=round(wm(R['y'][m], R['w'][m]), 3),
                    bias=round(wm(e[m], R['w'][m]), 3), biasFV=round(wm(e[m], R['w'][m]) * FVU, 2), t=tst(R['w'][m] * e[m]))
    q = np.quantile(pred, [.5, .8, .95])
    miss = np.isnan(R['age'])
    cal[label] = dict(all=cut(np.ones(len(e), bool)), slope=round(float(np.polyfit(pred, R['y'], 1, w=np.sqrt(R['w']))[0]), 3),
                      byProjection={'bottom half': cut(pred < q[0]), '50-80%': cut((pred >= q[0]) & (pred < q[1])),
                                    '80-95%': cut((pred >= q[1]) & (pred < q[2])), 'top 5%': cut(pred >= q[2])},
                      age={'missing': cut(miss), 'under 20': cut(~miss & (R['age'] < 20)), '20-22': cut(~miss & (R['age'] >= 20) & (R['age'] < 22)),
                           '22-25': cut(~miss & (R['age'] >= 22) & (R['age'] < 25)), '25+': cut(~miss & (R['age'] >= 25))},
                      saShare={'0': cut(R['ss'] == 0), '0-.2': cut((R['ss'] > 0) & (R['ss'] < .2)), '.2+': cut(R['ss'] >= .2)},
                      rounds={'1000-1999': cut(R['r12'] < 2000), '2000+': cut(R['r12'] >= 2000)},
                      ageMissingShare=round(float(miss.mean()), 3))
    # players by residual clustered: mean residual per player
    pe = {}
    for i_, e_, w_ in zip(R['i'], e, R['w']):
        pe.setdefault(int(i_), []).append(e_)
    pm = np.array([np.mean(v) for v in pe.values()])
    cal[label]['biasByPlayer'] = dict(players=len(pm), mean=round(float(pm.mean()), 3), t=tst(pm))
out['calibration'] = cal
print(json.dumps(cal, indent=1))
json.dump(out, open(os.path.join(HERE, 'cs2_diag.json'), 'w'), indent=1)
