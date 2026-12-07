"""Addendum 3, test C1: CS2 prospect line on ratings centred on the tier-1 pool; FV given against reached."""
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
p = dict(fitj['params'])
M = CP.Maps()
c = CP.contributions(M, np.array([fitj['beta'][k] for k in CP.STATS]), np.array(fitj['mline']), p.get('pm', 0.0))
pdir = CP.load_pdir()


def at(T):
    pr = CP.prospect_rows(M, c, p, T, pdir)
    thF, _ = CP.ratings(M, c, T + 365, p)
    fut, rf = CP.window_stats(M, c, thF, T, T + 365, p)
    th, r12, sm = pr['th'], pr['r12'], pr['sm']
    lastd = np.zeros(len(M.pids))
    m = M.d < T
    np.maximum.at(lastd, M.p[m], M.d[m])
    vet = (r12 >= 1000) & (lastd >= T - 120) & (sm >= CP.T1_MAPS)
    vf = vet & (rf >= 600)
    mu, sd, muF, sdF = float(th[vet].mean()), float(th[vet].std()), float(fut[vf].mean()), float(fut[vf].std())
    i = pr['i'][rf[pr['i']] >= 600]
    return dict(i=i, th=th[i], age=np.nan_to_num(pr['age'][i] - 22), ss=pr['ss'][i], y=fut[i], w=np.minimum(rf[i], 3000),
                mu=mu, sd=sd, muF=muF, sdF=sdF, nVet=int(vet.sum()), nVetF=int(vf.sum()))


CUTS = ['2024-10-01', '2025-01-01', '2025-04-01', '2025-07-01', '2025-10-01']
D = {s: at(dt.date.fromisoformat(s).toordinal()) for s in CUTS}
out = {'pool': {s: {k: (round(v, 3) if isinstance(v, float) else v) for k, v in D[s].items() if k in ('mu', 'sd', 'muF', 'sdF', 'nVet', 'nVetF')} for s in CUTS}}
print(json.dumps(out['pool'], indent=1), flush=True)


def XA(R):
    return np.column_stack([np.ones(len(R['y'])), R['th'], R['age'], R['ss']])


def XB(R):
    return np.column_stack([np.ones(len(R['y'])), (R['th'] - R['mu']) / R['sd'], R['age'], R['ss']])


def reached(R):
    return 50 + 10 * (R['y'] - R['muF']) / R['sdF']


def wm(x, w):
    return float((x * w).sum() / w.sum())


def tst(d):
    d = np.asarray(d, float)
    return round(float(d.mean() / (d.std(ddof=1) + 1e-12) * math.sqrt(len(d))), 2)


A, H = D['2024-10-01'], D['2025-10-01']
bA = CP.ols(XA(A), A['y'], A['w'])
bB = CP.ols(XB(A), (A['y'] - A['muF']) / A['sdF'], A['w'])
gA = 50 + 10 * (XA(H) @ bA - H['mu']) / H['sd']
gB = 50 + 10 * (XB(H) @ bB)
r = reached(H)
eA, eB, w = r - gA, r - gB, H['w']
top = gA >= np.quantile(gA, .9)
res = dict(nTune=int(len(A['y'])), nHeld=int(len(r)), bA=np.round(bA, 4).tolist(), bB=np.round(bB, 4).tolist(),
           mse=[round(wm(eA ** 2, w), 2), round(wm(eB ** 2, w), 2)], t=tst(w * (eB ** 2 - eA ** 2)),
           bias=[round(wm(eA, w), 2), round(wm(eB, w), 2)], tBias=[tst(w * eA), tst(w * eB)],
           slope=[round(float(np.polyfit(gA, r, 1, w=np.sqrt(w))[0]), 3), round(float(np.polyfit(gB, r, 1, w=np.sqrt(w))[0]), 3)],
           top10mse=[round(wm(eA[top] ** 2, w[top]), 2), round(wm(eB[top] ** 2, w[top]), 2)],
           meanGiven=[round(wm(gA, w), 2), round(wm(gB, w), 2)], meanReached=round(wm(r, w), 2))
res['pass'] = bool(res['t'] <= -2 and abs(res['tBias'][1]) < 2 and res['top10mse'][1] <= res['top10mse'][0])
out['C1'] = res
print(json.dumps(res, indent=1), flush=True)

# FV given against reached by band, held cutoffs 2025-07 and 2025-10, form A
ks = fitj['prospects']['models'][fitj['prospects']['keep']]['b']
tune = {k: np.concatenate([D[s][k] for s in CUTS[:3]]) for k in ('th', 'age', 'ss', 'y', 'w')}
k32 = CP.ols(XA(tune), tune['y'], tune['w'])
cal = {}
for nm, b in (('stored coefficients (6 passes)', np.array(ks)), ('refit on 32 passes, tune cutoffs', k32)):
    G, Rr, W = [], [], []
    for s in CUTS[3:]:
        R = D[s]
        G.append(50 + 10 * (XA(R) @ b - R['mu']) / R['sd'])
        Rr.append(reached(R))
        W.append(R['w'])
    G, Rr, W = map(np.concatenate, (G, Rr, W))
    rows = {}
    for lo, hi in [(0, 20), (20, 25), (25, 30), (30, 35), (35, 40), (40, 100)]:
        m = (G >= lo) & (G < hi)
        if m.sum() >= 5:
            rows[f'{lo}-{hi}'] = dict(n=int(m.sum()), given=round(wm(np.clip(G[m], 20, 80), W[m]), 1), reached=round(wm(np.clip(Rr[m], 20, 80), W[m]), 1),
                                      reachedRaw=round(wm(Rr[m], W[m]), 1), p40=round(float((Rr[m] >= 40).mean()), 3), p50=round(float((Rr[m] >= 50).mean()), 3))
    cal[nm] = dict(b=np.round(b, 4).tolist(), n=int(len(G)), bias=round(wm(Rr - G, W), 2), slope=round(float(np.polyfit(G, Rr, 1, w=np.sqrt(W))[0]), 3), bands=rows,
                   atFloorGiven=round(float((G <= 20).mean()), 3), atFloorReached=round(float((Rr <= 20).mean()), 3))
out['givenVsReached'] = cal
print(json.dumps(cal, indent=1))
json.dump(out, open(os.path.join(HERE, 'cs2_c1.json'), 'w'), indent=1)
