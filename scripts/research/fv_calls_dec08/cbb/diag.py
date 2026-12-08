#!/usr/bin/env python3
"""Dec 8 2026, cbb_nba_rung_two_way, diagnostic (written after check.py showed the refit's ranks 26-100 further under):
is it the ranking, the rank-ladder map, or the era? Both sets of scores (shipped fit, refit) against the NEW outcome,
each through a mean-outcome map of its own (cbb_draftday.calmap: PAV of the outcome on E, fit on the 2009-16
class-out rows, cross-fitted by class fold for those rows), so the map is the same kind for both and the ladder is out.
    python3 scripts/research/fv_calls_dec08/cbb/diag.py <rows shipped> <rows refit> <out.json>   (from the refit tree)"""
import gzip, json, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
import cbb_fit as F
import cbb_draftday as DD
B = pickle.load(gzip.open(sys.argv[1], 'rb'))['pre']; A = pickle.load(gzip.open(sys.argv[2], 'rb'))['pre']
new = {(r['pid'], r['year']): (r['y'], r['yh']) for r in A}
for r in B: r['y'], r['yh'] = new[(r['pid'], r['year'])]
OUT = {}
for nm, P in (('shipped fit', B), ('refit', A)):
    tr = [r for r in P if r['oof']]; fw = [r for r in P if 2017 <= r['year'] <= 2020 and r['yh'] is not None]
    e = np.array([r['e'] for r in tr]); y = np.array([r['y'] for r in tr]); fo = np.array([r['cls'] for r in tr])
    for k in range(F.FOLDS):
        M = DD.calmap(e[fo != k], y[fo != k])
        for r, v in zip([r for r, t in zip(tr, fo == k) if t], DD.apply_map(M, e[fo == k])): r['m'] = float(v)
    M = DD.calmap(e, y)
    for r, v in zip(fw, DD.apply_map(M, np.array([r['e'] for r in fw]))): r['m'] = float(v)
    S = {}
    for lab, rs, o in (('2009-16 class out', tr, 'y'), ('2017-20 forward', fw, 'yh')):
        T = {}
        yy = np.array([r[o] for r in rs]); ee = np.array([r['e'] for r in rs])
        T['auc30'] = round(F.auc(ee, yy >= 30), 4); T['auc40'] = round(F.auc(ee, yy >= 40), 4)
        se = []
        for Y in sorted({r['year'] for r in rs}):
            b = sorted([r for r in rs if r['year'] == Y], key=lambda r: -r['e'])
            for k, r in enumerate(b): r['rk'] = k + 1
            se.append(float(np.mean([(r[o] - r['m']) ** 2 for r in b[:300]])))
        T['top300 se by board'] = [round(v, 2) for v in se]; T['top300 se'] = round(float(np.mean(se)), 2)
        for l2, lo, hi in (('001-025', 1, 25), ('026-050', 26, 50), ('051-100', 51, 100), ('101-300', 101, 300)):
            v = [r for r in rs if lo <= r['rk'] <= hi]
            per = [np.mean([r[o] - r['m'] for r in v if r['year'] == Y]) for Y in sorted({r['year'] for r in v})]
            T['rank ' + l2] = {'given': round(float(np.mean([r['m'] for r in v])), 2), 'became': round(float(np.mean([r[o] for r in v])), 2),
                               'diff': round(float(np.mean(per)), 2), 't': round(float(np.mean(per) / (np.std(per, ddof=1) / len(per) ** .5)), 2),
                               'se': round(float(np.mean([(r[o] - r['m']) ** 2 for r in v])), 2)}
        S[lab] = T
    OUT[nm] = S
a, b = OUT['shipped fit']['2017-20 forward']['top300 se by board'], OUT['refit']['2017-20 forward']['top300 se by board']
d = np.array(b) - np.array(a); OUT['forward top300 se, refit minus shipped'] = {'mean': round(float(d.mean()), 2), 't': round(float(d.mean() / (d.std(ddof=1) / len(d) ** .5)), 2), 'worse in': int((d > 0).sum())}
a, b = OUT['shipped fit']['2009-16 class out']['top300 se by board'], OUT['refit']['2009-16 class out']['top300 se by board']
d = np.array(b) - np.array(a); OUT['class-out top300 se, refit minus shipped'] = {'mean': round(float(d.mean()), 2), 't': round(float(d.mean() / (d.std(ddof=1) / len(d) ** .5)), 2), 'worse in': int((d > 0).sum())}
json.dump(OUT, open(sys.argv[3], 'w'), indent=1); print(json.dumps(OUT, indent=1))
