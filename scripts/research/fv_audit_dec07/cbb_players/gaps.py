#!/usr/bin/env python3
"""Diagnostics (no model change): (1) what a missing birth date costs the returner grade: the 2017-20 boards re-graded
with every returner's age replaced by the live fallback (18.6 + years in college, cbb_fit.features); (2) the live
board's unboarded map (cbb_live.main `emap`: np.interp over the board's own E and grade scatter): the spread of grade at
equal E among boarded rows; (3) the live board's gaps.  python3 .../gaps.py -> gaps.json"""
import gzip, json, math, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
import cbb_fit as F
import rows as RW
P = pickle.load(gzip.open('/tmp/cbb_audit_rows.pkl.gz', 'rb'))['pre']
FIT = RW.FIT; F.TOP_MEAN = FIT['models']['returner']['topMean']; OUT = {}
mod = FIT['models']['returner']; idx = list(range(len(mod['kept'])))
full = {'std': F.Std(np.zeros((1, len(idx)))), 'idx': idx, 'w': [np.array(w) for w in mod['w']]}
full['std'].m, full['std'].s = np.array(mod['mean']), np.array(mod['sd'])
cs = {c['pid']: c for c in json.load(open(os.path.join(RW.D.CACHE, 'careers.json')))}
res = {}
for lab, years, o in (('2017-20 forward', range(2017, 2021), 'yh'), ('2021-26 (no outcome, grade moves only)', range(2021, 2027), None)):
    rs = [r for r in P if r['year'] in years and not r['new'] and (o is None or r[o] is not None)]
    est = []
    for r in rs:
        prev = [s for s in cs[r['pid']]['seasons'] if s['year'] < r['year']]
        a = 18.6 + max(len(prev), F.CLS.get(prev[-1].get('yr'), 0)); est.append(a)
        r['f2'] = dict(r['f'], age=a)
    e0 = np.array([r['e_full'] for r in rs]); e1 = F.predict(full, F.matrix([{'f': r['f2']} for r in rs], mod['kept']))[2]
    age = np.array([r['f']['age'] for r in rs]); est = np.array(est)
    g0 = RW.gmap(FIT['emap']['model'], e0); g1 = RW.gmap(FIT['emap']['model'], e1)
    h0 = np.array([RW.headline(float(g), r['yr'], False, r['pos']) for g, r in zip(g0, rs)]); h1 = np.array([RW.headline(float(g), r['yr'], False, r['pos']) for g, r in zip(g1, rs)])
    top = h0 >= 30
    d = {'returners': len(rs), 'age error sd (estimate - true)': round(float((est - age).std()), 2), 'mean': round(float((est - age).mean()), 2),
         'graded 30+': int(top.sum()), 'headline move sd, graded 30+': round(float((h1 - h0)[top].std()), 2), 'mean abs move 30+': round(float(np.abs(h1 - h0)[top].mean()), 2),
         'moves of 3+ FV, graded 30+': int((np.abs(h1 - h0)[top] >= 3).sum())}
    if o:
        y = np.array([r[o] for r in rs], float)
        per = [float((((y - h1) ** 2 - (y - h0) ** 2)[top & (np.array([r['year'] for r in rs]) == Y)]).mean()) for Y in years]
        d['squared error, estimate less true age, graded 30+ by season'] = [round(x, 2) for x in per]
        d['t'] = round(float(np.mean(per) / (np.std(per, ddof=1) / 2)), 2)
        d['mse true age, estimated age'] = [round(float(((y - h0) ** 2)[top].mean()), 1), round(float(((y - h1) ** 2)[top].mean()), 1)]
    res[lab] = d; print(lab, d)
OUT['missing birth date'] = res
A = json.load(open(os.path.join(RW.D.ROOT, 'static', 'data', 'cbb-all.json'))); ci = {c: i for i, c in enumerate(A['cols'])}
g = lambda r, k: (r[ci[k]] if ci[k] < len(r) else None)
B = [r for r in A['rows'] if g(r, 'src') != 'bt' and g(r, 'e') is not None]
e = np.array([g(r, 'e') for r in B]); fg = np.array([g(r, 'fvg') for r in B]); o = np.argsort(e); e, fg = e[o], fg[o]
sp = {}
for lo, hi in ((21, 23), (23, 25), (25, 27), (27, 30), (30, 35), (35, 45)):
    m = (e >= lo) & (e < hi)
    if m.sum() > 5:
        res_ = fg[m] - np.polyval(np.polyfit(e[m], fg[m], 1), e[m]); jump = np.abs(np.diff(fg[m]))
        sp[f'E {lo}-{hi}'] = {'n': int(m.sum()), 'grade sd at equal E': round(float(res_.std()), 2), 'median jump between neighbours': round(float(np.median(jump)), 2), 'max jump': round(float(jump.max()), 2)}
OUT['unboarded map: grade spread at equal E among boarded rows'] = sp; print(sp)
S = sorted(A['rows'], key=lambda r: -(g(r, 'fvx') or 0))
gp = {}
for lab, rs in (('all', A['rows']), ('top 300', S[:300]), ('top 100', S[:100]), ('headline 30+', [r for r in A['rows'] if (g(r, 'fvx') or 0) >= 30])):
    n = len(rs)
    gp[lab] = {'n': n, 'birth date on file': round(sum(g(r, 'age') is not None for r in rs) / n, 3), 'no recruiting grade': round(sum(not g(r, 'rec') for r in rs) / n, 3), 'no weight': sum(g(r, 'wt') is None for r in rs),
               'no line this season': sum(g(r, 'now') is None for r in rs), 'provisional (src bt)': sum(g(r, 'src') == 'bt' for r in rs)}
OUT['live board gaps (static/data/cbb-all.json)'] = gp; print(gp)
json.dump(OUT, open(os.path.join(HERE, 'gaps.json'), 'w'), indent=1)
