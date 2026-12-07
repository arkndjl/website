#!/usr/bin/env python3
"""T2 (prereg.md): the five drivers the Nov 26 ledger marks "drop" held out. python3 .../t2.py -> t2.json"""
import gzip, json, math, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
import cbb_fit as F
import rows as RW
P = pickle.load(gzip.open('/tmp/cbb_audit_rows.pkl.gz', 'rb'))['pre']
FIT = RW.FIT; F.TOP_MEAN = FIT['models']['returner']['topMean']
tstat = lambda d: float(np.mean(d) / (np.std(d, ddof=1) / math.sqrt(len(d)))) if len(d) > 1 and np.std(d, ddof=1) > 0 else 0.0
TR = [r for r in P if r['year'] in F.TRAIN and r['last'] <= 2020]
seen = {r['pid'] for r in TR}
FW = [r for r in P if 2017 <= r['year'] <= 2020 and r['yh'] is not None and r['pid'] not in seen]
DROP = {'returner': ['on3', 'ftr', 'rim', 'power'], 'newcomer': ['top5']}
print('train', len(TR), 'forward', len(FW))


def run(grp, cols, tag):
    mod = FIT['models'][grp]; new = grp == 'newcomer'
    keep = [mod['kept'].index(c) for c in cols]
    tr = [r for r in TR if r['new'] == new]; fw = [r for r in FW if r['new'] == new]
    X = F.matrix(tr, mod['kept']); Xf = F.matrix(fw, mod['kept']); fo = np.array([r['cls'] for r in tr])
    Pt = np.zeros((len(tr), 4))
    for k in range(F.FOLDS):
        m = F.fit([r for r, t in zip(tr, fo != k) if t], X[fo != k], keep, mod['lam']); Pt[fo == k] = F.predict(m, X[fo == k])[1]
    Pf = F.predict(F.fit(tr, X, keep, mod['lam']), Xf)[1]
    for r, p in zip(tr, Pt): r['e_' + tag] = float(F.expected(p[None, :])[0]); r['d_' + tag] = None
    for r, p in zip(fw, Pf): r['e_' + tag] = float(F.expected(p[None, :])[0])
    dt = F.row_dev(Pt, np.array([r['y'] for r in tr], float)).sum(1) * 100; df = F.row_dev(Pf, np.array([r['yh'] for r in fw], float)).sum(1) * 100
    for r, v in zip(tr, dt): r['d_' + tag] = float(v)
    for r, v in zip(fw, df): r['d_' + tag] = float(v)


for grp in ('returner', 'newcomer'):
    k = FIT['models'][grp]['kept']
    run(grp, k, 'full'); run(grp, [c for c in k if c not in DROP[grp]], 'drop')
    for c in DROP[grp]: run(grp, [x for x in k if x != c], 'no_' + c)


def clus(d, cl):
    d = np.asarray(d, float); g = {}
    for v, c in zip(d - d.mean(), cl): g[c] = g.get(c, 0) + v
    G = len(g); se = math.sqrt(sum(v * v for v in g.values()) * G / (G - 1)) / len(d)
    return round(float(d.mean()), 4), round(float(d.mean() / se), 2)


RES = {}
ARMS = {'a returner less on3, ftr, rim, power': lambda r: 'drop' if not r['new'] else 'full', 'b newcomer less top5': lambda r: 'drop' if r['new'] else 'full', 'c both': lambda r: 'drop'}
for c in DROP['returner']: ARMS[f'returner less {c} alone'] = (lambda c: lambda r: 'no_' + c if not r['new'] else 'full')(c)
for arm, tag in ARMS.items():
    out = {}
    for lab, rows, o, years in (('2009-16 out of fold', TR, 'y', range(2009, 2017)), ('2017-20 forward', FW, 'yh', range(2017, 2021))):
        d300, d25, d100 = [], [], []
        for Y in years:
            b = sorted([r for r in rows if r['year'] == Y], key=lambda r: -r['e_full'])[:300]
            y = np.array([r[o] for r in b]); e0 = (y - np.array([r['e_full'] for r in b])) ** 2; e1 = (y - np.array([r['e_' + tag(r)] for r in b])) ** 2
            d300.append(float((e1 - e0).mean())); d100.append(float((e1[:100] - e0[:100]).mean())); d25.append(float((e1[:25] - e0[:25]).mean()))
        dv = clus([r['d_' + tag(r)] - r['d_full'] for r in rows], [r['cls'] if lab[0:4] == '2009' else r['last'] for r in rows])
        out[lab] = {'top300 dSE': round(float(np.mean(d300)), 3), 't': round(tstat(d300), 2), 'wins': int(sum(x < 0 for x in d300)), 'n': len(d300),
                    'top100 dSE': round(float(np.mean(d100)), 3), 't100': round(tstat(d100), 2), 'top25 dSE': round(float(np.mean(d25)), 3), 't25': round(tstat(d25), 2), 'row deviance d, t': dv}
    RES[arm] = out; print(arm); [print('   ', k, v) for k, v in out.items()]
json.dump(RES, open(os.path.join(HERE, 't2.json'), 'w'), indent=1)
