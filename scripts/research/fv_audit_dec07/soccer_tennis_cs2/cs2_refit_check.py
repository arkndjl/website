"""CS2: the blocks of data/cs2_players_fit.json that hang off the player rating, refit at the saved settings (32 opponent
passes, live since Dec 1) and set beside the stored ones (fit on 6 passes). Writes cs2_refit_check.json here only."""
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
p = dict(fitj['params'])
M = CP.Maps()
c = CP.contributions(M, np.array([fitj['beta'][k] for k in CP.STATS]), np.array(fitj['mline']), p.get('pm', 0.0))
pdir = CP.load_pdir()
out = {'params': p}
# cap the data at the stored fit's last day so the refit differs from the stored one only by the opponent passes
last_fit = dt.date.fromisoformat(fitj['held'][1])
tm = CP.months(*CP.TUNE, last_fit)
a6 = CP.fit_scale(M, c, dict(p, it=6), tm[::2])
a32 = CP.fit_scale(M, c, p, tm[::2])
out['a'] = dict(stored=p['a'], refit6=a6, refit32=a32)
print('scale a: stored', p['a'], 'refit at 6 passes', a6, 'at 32 passes', a32, flush=True)
p32 = dict(p, a=a32)
pf = CP.prospect_fit(M, c, p32, pdir)
out['prospects'] = dict(stored={k: fitj['prospects'][k] for k in ('models', 'keep', 'reach', 'nTune')}, refit=pf)
print('prospects keep', pf['keep'], json.dumps(pf['models'][pf['keep']]), 'reach', pf['reach'], flush=True)
ag = CP.aging_fit(M, c, p32, pdir)
out['aging'] = dict(stored=fitj['aging'], refit=ag)
print('aging stored', fitj['aging'], 'refit', ag, flush=True)

# today's prospects under the stored and the refit coefficients
T = int(M.gd.max()) + 1
th, _ = CP.ratings(M, c, T, p)
th6, _ = CP.ratings(M, c, T - 182, p)
ss = CP.sa_share(M, T)
age = CP.ages(M, pdir, T)
idx = {int(pid): i for i, pid in enumerate(M.pids)}
SD1 = live['t1sd'] / (p['a'] / 2)
ko, kn = fitj['prospects']['models'][fitj['prospects']['keep']], pf['models'][pf['keep']]
ro, rn = fitj['prospects']['reach']['w'], pf['reach']['w']


def proj(k, i):
    x = {'th': th[i], 'rise': th[i] - th6[i], 'age': (age[i] - 22) if age[i] == age[i] else 0.0, 'ss': ss[i]}
    return k['b'][0] + sum(b * x[c_] for b, c_ in zip(k['b'][1:], k['cols']))


def reach(w, i):
    z = w[0] + w[1] * th[i] + w[2] * (th[i] - th6[i]) + (w[3] * ss[i] if len(w) > 3 else 0.0)
    return 1 / (1 + math.exp(-z))


rows = []
for r in live['prospects']:
    i = idx.get(int(r['id']))
    if i is None:
        continue
    d = (proj(kn, i) - proj(ko, i)) * 10 / SD1
    rows.append(dict(n=r['n'], fv=r['fv'], dFV=round(float(d), 1), fvNew=int(min(80, max(20, round(r['fv'] + d)))), t1p=r.get('t1p'),
                     t1pOldCalc=round(reach(ro, i), 3), t1pNew=round(reach(rn, i), 3)))
dv = np.array([x['dFV'] for x in rows])
out['live'] = dict(n=len(rows), dFVmean=round(float(dv.mean()), 2), dFVtop25=round(float(dv[:25].mean()), 2), dFVmax=round(float(dv.max()), 1),
                   fvOld={k: int(sum(x['fv'] >= k for x in rows)) for k in (50, 45, 40, 35, 30)},
                   fvNew={k: int(sum(x['fvNew'] >= k for x in rows)) for k in (50, 45, 40, 35, 30)},
                   t1pMeanLive=round(float(np.mean([x['t1p'] for x in rows if x['t1p'] is not None])), 3),
                   t1pMeanNew=round(float(np.mean([x['t1pNew'] for x in rows])), 3), top=rows[:15])
print(json.dumps(out['live'], indent=1))
json.dump(out, open(os.path.join(HERE, 'cs2_refit_check.json'), 'w'), indent=1, default=str)
