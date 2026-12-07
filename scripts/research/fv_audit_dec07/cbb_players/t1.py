#!/usr/bin/env python3
"""T1 (prereg.md): the registered retest cbb_pre_group_drift. python3 .../t1.py -> t1.json"""
import gzip, json, math, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
import cbb_fit as F
import cbb_draftday as DD
import rows as RW
P = pickle.load(gzip.open('/tmp/cbb_audit_rows.pkl.gz', 'rb'))['pre']
F.TOP_MEAN = RW.FIT['models']['returner']['topMean']
FIT = RW.FIT
tstat = lambda d: float(np.mean(d) / (np.std(d, ddof=1) / math.sqrt(len(d)))) if len(d) > 1 and np.std(d, ddof=1) > 0 else 0.0
for r in P: r['fam'] = F.ROLES.get(r['brole'] if False else None, None)
# family of his last season (returners): rows.py kept ppos (G/F/C); the role family needs the role itself
cs = {c['pid']: c for c in json.load(open(os.path.join(RW.D.CACHE, 'careers.json')))}
for r in P:
    if r['new']: r['fam'] = 'N'
    else:
        prev = [s for s in cs[r['pid']]['seasons'] if s['year'] < r['year']]
        r['fam'] = F.ROLES.get(prev[-1]['role'], 'W')
TR = [r for r in P if 2009 <= r['year'] <= 2020 and r['yh'] is not None]
trid = {id(r) for r in TR}
print('training rows', len(TR), 'of them 2017-20', sum(r['year'] >= 2017 for r in TR))


def fit_arm(arm):
    """sets r[arm] = candidate E for every row of P: class-fold out of fold for players in training, full fit otherwise"""
    groups = [('newcomer', lambda r: r['new'], FIT['models']['newcomer']['kept'] + (['ht'] if arm == 'b' else []), FIT['models']['newcomer']['lam'])]
    if arm == 'a': groups.append(('returner', lambda r: not r['new'], FIT['models']['returner']['kept'], FIT['models']['returner']['lam']))
    else:
        for fam in 'GWB': groups.append(('returner ' + fam, (lambda f: lambda r: (not r['new']) and r['fam'] == f)(fam), FIT['models']['returner']['kept'], FIT['models']['returner']['lam']))
    trp = {r['pid'] for r in TR}
    for nm, sel, cols, lam in groups:
        tr = [dict(r, y=r['yh']) for r in TR if sel(r)]; al = [r for r in P if sel(r)]
        X = F.matrix(tr, cols); Xa = F.matrix(al, cols); idx = list(range(len(cols))); fo = np.array([r['cls'] for r in tr]); fa = np.array([r['cls'] for r in al])
        intr = np.array([r['pid'] in trp for r in al])
        full = F.fit(tr, X, idx, lam)
        e = F.predict(full, Xa)[2]
        for k in range(F.FOLDS):
            m = F.fit([r for r, t in zip(tr, fo != k) if t], X[fo != k], idx, lam)
            te = intr & (fa == k)
            if te.any(): e[te] = F.predict(m, Xa[te])[2]
        for r, v in zip(al, e): r[arm] = float(v)
        print(arm, nm, 'rows', len(tr), 'all', len(al))


def calib(key, out):
    """cross-fitted PAV headline of the outcome on a score: fit on training rows of the other folds"""
    e = np.array([r[key] for r in TR]); y = np.array([r['yh'] for r in TR]); fo = np.array([r['cls'] for r in TR])
    ea = np.array([r[key] for r in P]); fa = np.array([r['cls'] for r in P]); h = np.zeros(len(P))
    trp = {r['pid'] for r in TR}; intr = np.array([r['pid'] in trp for r in P])
    h[:] = DD.apply_map(DD.calmap(e, y), ea)
    for k in range(F.FOLDS):
        te = intr & (fa == k)
        h[te] = DD.apply_map(DD.calmap(e[fo != k], y[fo != k]), ea[te])
    for r, v in zip(P, h): r[out] = float(v)


def auc(s, yb):
    o = np.argsort(s, kind='stable'); r = np.empty(len(s)); r[o] = np.arange(1, len(s) + 1); n1 = yb.sum(); n0 = len(yb) - n1
    return float((r[yb].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else np.nan


def rk(a):
    a = np.asarray(a, float); o = np.argsort(a, kind='stable'); r = np.empty(len(a)); r[o] = np.arange(1, len(a) + 1)
    for v in np.unique(a):
        m = a == v
        if m.sum() > 1: r[m] = r[m].mean()
    return r


for arm in ('a', 'b'): fit_arm(arm)
for r in P: r['s'] = r['e']          # the shipped score as graded (class-fold out of fold on 2009-16, shipped weights after)
calib('s', 'hs'); calib('a', 'ha'); calib('b', 'hb')
RES = {}
for arm in ('a', 'b'):
    out = {}
    for lab, years in (('2017-20', range(2017, 2021)), ('2010-16', range(2010, 2017))):
        for base in ('h', 'hs'):
            d100, d30, lv = [], [], []
            for Y in years:
                b = sorted([r for r in P if r['year'] == Y and r['yh'] is not None], key=lambda r: -r['h'])[:100]
                y = np.array([r['yh'] for r in b]); h0 = np.array([r[base] for r in b]); h1 = np.array([r['h' + arm] for r in b])
                e0, e1 = (y - h0) ** 2, (y - h1) ** 2
                d100.append(float((e1 - e0).mean())); d30.append(float((e1[:30] - e0[:30]).mean())); lv.append((float(e0.mean()), float(e1.mean())))
            out[f'{lab} vs {"shipped headline" if base == "h" else "shipped E, same map"}'] = {
                'mse': [round(float(np.mean([a for a, _ in lv])), 2), round(float(np.mean([b for _, b in lv])), 2)], 'top100': [round(x, 2) for x in d100], 't100': round(tstat(d100), 2), 'wins': int(sum(x < 0 for x in d100)),
                'top30': [round(x, 2) for x in d30], 't30': round(tstat(d30), 2)}
    # 2021-26 on the draft
    rows = []
    for Y in range(2021, 2027):
        b = sorted([r for r in P if r['year'] == Y], key=lambda r: -r['h'])[:300]
        dr = np.array([r['draft'] == Y for r in b]); pk = np.array([r['pick'] if (r['draft'] == Y and r['pick']) else np.nan for r in b], float)
        val = np.where(dr & ~np.isnan(pk), -np.log(np.nan_to_num(pk, nan=61)), -np.log(90.)); fr = dr & (pk <= 30); lot = dr & (pk <= 14)
        row = []
        for key in ('h', 'hs', 'h' + arm):
            s = np.array([r[key] for r in b]); row += [auc(s, fr), float(np.corrcoef(rk(s), rk(val))[0, 1]), auc(s, lot)]
        rows.append(row)
    A = np.array(rows)
    for j, nm in enumerate(('first-round AUC', 'rank corr with pick', 'lottery AUC')):
        for bi, bn in ((0, 'shipped headline'), (1, 'shipped E, same map')):
            d = A[:, 6 + j] - A[:, 3 * bi + j]
            out[f'2021-26 {nm} vs {bn}'] = {'base': round(float(A[:, 3 * bi + j].mean()), 3), 'cand': round(float(A[:, 6 + j].mean()), 3), 't': round(tstat(d), 2), 'wins': int((d > 0).sum())}
    # group residuals on the 2017-20 top 100
    g = {}
    for key in ('h', 'hs', 'h' + arm):
        b = [r for Y in range(2017, 2021) for r in sorted([r for r in P if r['year'] == Y and r['yh'] is not None], key=lambda r: -r['h'])[:100]]
        mu = np.mean([r['yh'] - r[key] for r in b])
        for lab, f in (('returning C', lambda r: not r['new'] and r['ppos'] == 'C'), ('returning G', lambda r: not r['new'] and r['ppos'] == 'G'), ('newcomer G', lambda r: r['new'] and r['pos'] == 'G'), ('newcomer', lambda r: r['new']), ('all', lambda r: True)):
            v = [r['yh'] - r[key] for r in b if f(r)]; g[f'{key} {lab}'] = [len(v), round(float(np.mean(v)), 2)]
    out['group residual (became - given), 2017-20 top 100'] = g
    RES[arm] = out
    print('\nARM', arm); print(json.dumps(out, indent=1))
json.dump(RES, open(os.path.join(HERE, 't1.json'), 'w'), indent=1)
