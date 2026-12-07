"""Backtest (prereg.md): portal entrants graded by the shipped backup hurdle (B) against the flat 20 floor (A).
    python3 scripts/research/provisional_dec06/test.py ROWS    # ROWS = rows.json.gz of scripts/research/backups_nov18/build.py
"""
import gzip, json, math, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..', '..', '..')
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import names
import cfb_backup_fit as BF

rows = [r for r in json.load(gzip.open(sys.argv[1], 'rt'))['rows'] if r['g'] in BF.POSS]
portal = json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'cfb_portal_hist.json.gz'), 'rt'))
P = defaultdict(list)
for n, pos, frm, to, d, s in portal: P[names.key(n)].append((frm, int(s)))
TEST = [2016, 2017, 2018, 2019]
cnt = defaultdict(int)
for r in rows:
    if r['year'] in TEST: cnt[(names.key(r['name']), r['year'])] += 1
ent = []
for i, r in enumerate(rows):
    if r['year'] not in TEST: continue
    k = names.key(r['name']); hits = [h for h in P.get(k, []) if h[1] >= r['year'] + 1]
    if not hits: continue
    if any(names.same_team(h[0], r['team']) for h in hits) or cnt[(k, r['year'])] == 1: ent.append(i)
print('entrants matched', len(ent), {y: sum(rows[i]['year'] == y for i in ent) for y in TEST})

nm = BF.norms(rows)
X = np.array([BF.feats(nm, r['g'], None, None, r.get('comp'), r.get('cRank'), r['level']) for r in rows])   # no size, as a portal row
y = np.array([r['rfv'] for r in rows]); cls = np.array([r['year'] for r in rows]); E = np.array(ent)
pB = np.zeros(len(E)); res_out = {}
for y0 in TEST:
    tr = [r for r, c in zip(rows, cls) if c != y0]
    m = BF.fit(tr, nm)
    j = cls[E] == y0
    pB[j] = BF.predict(m, X[E[j]])
    # residual of entrants in the other classes, for B2
    oth = E[cls[E] != y0]
    res_out[y0] = float(np.mean(y[oth] - BF.predict(m, X[oth])))
pB2 = pB + np.array([res_out[c] for c in cls[E]])
yt = y[E]; pA = np.full(len(E), 20.0)


def paired(a, b):
    d = (a - yt) ** 2 - (b - yt) ** 2
    return float(d.mean()), float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d))))


gBA, tBA = paired(pA, pB); gB2, tB2 = paired(pB, pB2)
wins = {y0: float(np.mean((pA[cls[E] == y0] - yt[cls[E] == y0]) ** 2) - np.mean((pB[cls[E] == y0] - yt[cls[E] == y0]) ** 2)) for y0 in TEST}
wins2 = {y0: float(np.mean((pB[cls[E] == y0] - yt[cls[E] == y0]) ** 2) - np.mean((pB2[cls[E] == y0] - yt[cls[E] == y0]) ** 2)) for y0 in TEST}
bands = {}
for lab, f in [('1-41', lambda r: r.get('cRank') and r['cRank'] <= 41), ('42-143', lambda r: r.get('cRank') and 41 < r['cRank'] <= 143),
               ('144-400', lambda r: r.get('cRank') and 143 < r['cRank'] <= 400), ('401+', lambda r: r.get('cRank') and r['cRank'] > 400),
               ('unrated', lambda r: not r.get('cRank'))]:
    j = np.array([bool(f(rows[i])) for i in E])
    if j.any(): bands[lab] = {'n': int(j.sum()), 'real': round(float(yt[j].mean()), 2), 'B': round(float(pB[j].mean()), 2), 'B2': round(float(pB2[j].mean()), 2)}
out = {'n': len(E), 'mseA': round(float(np.mean((pA - yt) ** 2)), 2), 'mseB': round(float(np.mean((pB - yt) ** 2)), 2),
       'mseB2': round(float(np.mean((pB2 - yt) ** 2)), 2), 'gainB': round(gBA, 2), 'tB': round(tBA, 2),
       'classWinsB': sum(v > 0 for v in wins.values()), 'byClassB': {k: round(v, 2) for k, v in wins.items()},
       'gainB2': round(gB2, 2), 'tB2': round(tB2, 2), 'classWinsB2': sum(v > 0 for v in wins2.values()),
       'shift': {k: round(v, 2) for k, v in res_out.items()}, 'mean': {'real': round(float(yt.mean()), 2), 'B': round(float(pB.mean()), 2)},
       'bands': bands}
out['ship'] = 'B2' if (tBA >= 2 and out['classWinsB'] >= 3 and tB2 >= 2 and out['classWinsB2'] >= 3) else 'B' if (tBA >= 2 and out['classWinsB'] >= 3) else None
json.dump(out, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))

# ---- B3 (post hoc): B shrunk toward the floor, slope from the other classes' entrants
pB3 = np.zeros(len(E)); sl = {}
for y0 in TEST:
    o = cls[E] != y0; u = pB[o] - 20; sl[y0] = float((u * (yt[o] - 20)).sum() / (u * u).sum())
    j = cls[E] == y0; pB3[j] = 20 + sl[y0] * (pB[j] - 20)
g3, t3 = paired(pA, pB3)
w3 = {y0: float(np.mean((pA[cls[E] == y0] - yt[cls[E] == y0]) ** 2) - np.mean((pB3[cls[E] == y0] - yt[cls[E] == y0]) ** 2)) for y0 in TEST}
out['B3'] = {'mse': round(float(np.mean((pB3 - yt) ** 2)), 3), 'gain': round(g3, 3), 't': round(t3, 2), 'classWins': sum(v > 0 for v in w3.values()),
             'byClass': {k: round(v, 3) for k, v in w3.items()}, 'slope': {k: round(v, 3) for k, v in sl.items()}}
out['B3']['ship'] = t3 >= 2 and out['B3']['classWins'] >= 3
json.dump(out, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
print(json.dumps(out['B3'], indent=1))

# ---- the shipped slope (all four classes' entrants), read by scripts/cfb_portal_track.py
u = pB - 20; S = float((u * (yt - 20)).sum() / (u * u).sum())
json.dump({'slope': round(S, 4), 'n': len(E), 'classes': TEST, 'model': 'data/cfb_backup_fit.json, no size',
           'test': {'mse': [out['mseA'], out['B3']['mse']], 't': out['B3']['t'], 'classWins': out['B3']['classWins'], 'post_hoc': True}},
          open(os.path.join(ROOT, 'data', 'cfb_portal_prov.json'), 'w'), indent=1)
print('slope', round(S, 4))
