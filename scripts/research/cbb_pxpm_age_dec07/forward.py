"""Gate 2 of prereg.md: fit the returner ladder on the training boards (2009-16, careers done by 2020) with the shipped
driver set and with pxpm_age added (the set cbb_fit's selection kept), grade the 2017-20 preseason boards (careers done
by 2022), and compare.  CBB_PXPM_AGE=1 python3 scripts/research/cbb_pxpm_age_dec07/forward.py"""
import json, os, sys, math
from collections import defaultdict
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import cbb_data as D
import cbb_fit as F
assert os.environ.get('CBB_PXPM_AGE') == '1'
BASE = ['age', 'power', 'pxpm', 'stl', 'blk', 'ftr', 'bpm3', 'rim', 'ht_g', 'dporpag', 'on3', 'dbpm', 'splus', 'trend', 'min_per', 'transfer']
CAND = ['power', 'stl', 'pxpm_age', 'age', 'blk', 'ht_g', 'ftr', 'rim', 'on3', 'pxpm', 'porpag', 'bpm3', 'trend', 'splus', 'bpm', 'transfer']
LAM = {'base': [1, 100, 100, 10], 'cand': [3, 100, 100, 10]}
careers = json.load(open(os.path.join(D.CACHE, 'careers.json')))
thr = F.xpm_scale(careers)
for c in careers: c['nba']['fvx'] = F.xpm_fv(c, thr)
F.set_context(careers)
tops = [c['nba']['fvx'] for c in careers if c['last'] in F.SCALE_CLASSES and c['nba']['fvx'] >= 60]
F.TOP_MEAN = round(float(np.mean(tops)), 2)
tr, te = [], []
for c in careers:
    for i, s in enumerate(c['seasons']):
        if i == 0: continue
        if s['year'] in F.TRAIN and c['last'] <= 2020: tr.append({'pid': c['pid'], 'name': c['name'], 'year': s['year'], 'y': c['nba']['fvx'], 'f': F.features(c, i)})
        elif 2017 <= s['year'] <= 2020 and c['last'] <= 2022: te.append({'pid': c['pid'], 'name': c['name'], 'year': s['year'], 'y': c['nba']['fvx'], 'f': F.features(c, i)})
tr = [r for r in tr if not r['f']['newcomer']]; te = [r for r in te if not r['f']['newcomer']]
y = np.array([r['y'] for r in te], float); yr = np.array([r['year'] for r in te]); age = np.array([r['f']['age'] for r in te])
pid = [r['pid'] for r in te]
E = {}
for k, cols in (('base', BASE), ('cand', CAND)):
    m = F.fit(tr, F.matrix(tr, cols), list(range(len(cols))), LAM[k])
    P = F.predict(m, F.matrix(te, cols))[1]
    E[k] = F.expected(P)
    e = E[k]
    top = {N: round(float(np.mean([y[i] for b in range(2017, 2021) for i in np.where(yr == b)[0][np.argsort(-e[yr == b])[:N]]])), 2) for N in (50, 150)}
    old = age >= 23
    print(k, {'n': len(te), 'dev': round(F.deviance(P, y), 4), 'rmse': round(float(np.sqrt(((e - y) ** 2).mean())), 4), 'corr': round(float(np.corrcoef(e, y)[0, 1]), 4),
              'top': top, 'old23_n': int(old.sum()), 'old23_resid': round(float((y - e)[old].mean()), 3),
              'old23_bigpx': round(float((y - e)[old & (np.array([r['f']['pxpm'] or 0 for r in te]) >= 6)].mean()), 3)})
d = (E['cand'] - y) ** 2 - (E['base'] - y) ** 2
cl = defaultdict(float)
for p, v in zip(pid, d): cl[p] += v
v = np.array(list(cl.values())); print('sq err change, player-clustered t', round(float(v.mean() / (v.std(ddof=1) / math.sqrt(len(v)))), 2))
print('training rows age >= 24:', sum(1 for r in tr if r['f']['age'] >= 24), 'of', len(tr), '; forward:', int((age >= 24).sum()))
