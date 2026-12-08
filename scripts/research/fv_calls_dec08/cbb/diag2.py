#!/usr/bin/env python3
"""Dec 8 2026, cbb_nba_rung_two_way, second diagnostic (after diag.py: the refit ranks the 2009-16 boards worse on the
new outcome than the shipped weights do). Arm C = the shipped drivers and penalties, weights refit on the new outcome
(no reselection), to tell the reselection from the outcome. Scored as diag.py scores (mean-outcome map by class fold).
    python3 scripts/research/fv_calls_dec08/cbb/diag2.py <shipped cbb_fit.json> <rows shipped> <rows refit> <out.json>  (refit tree)"""
import gzip, json, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..')); sys.path.insert(0, os.path.join(HERE, '..', '..', 'fv_audit_dec07', 'cbb_players'))
import cbb_fit as F
import cbb_draftday as DD
import rows as R
OLD = json.load(open(sys.argv[1]))
P = R.pre_rows(R.careers())
for grp in ('newcomer', 'returner'):
    mod = OLD['models'][grp]; rs = [r for r in P if r['new'] == (grp == 'newcomer')]
    X = F.matrix(rs, mod['kept']); idx = list(range(len(mod['kept'])))
    tr = np.array([r['year'] in F.TRAIN and r['last'] <= 2020 for r in rs]); fo = np.array([r['cls'] for r in rs])
    m = F.fit([r for r, t in zip(rs, tr) if t], X[tr], idx, mod['lam'])
    for r, a in zip(rs, F.predict(m, X)[2]): r['e'] = float(a); r['oof'] = False
    for k in range(F.FOLDS):
        m = F.fit([r for r, t in zip(rs, tr & (fo != k)) if t], X[tr & (fo != k)], idx, mod['lam']); te = tr & (fo == k)
        for r, a in zip([r for r, t in zip(rs, te) if t], F.predict(m, X[te])[2]): r['e'] = float(a); r['oof'] = True
B = pickle.load(gzip.open(sys.argv[2], 'rb'))['pre']; A = pickle.load(gzip.open(sys.argv[3], 'rb'))['pre']
new = {(r['pid'], r['year']): (r['y'], r['yh']) for r in A}
for r in B: r['y'], r['yh'] = new[(r['pid'], r['year'])]
OUT = {}; SE = {}
for nm, Q in (('shipped weights', B), ('shipped drivers, new outcome', P), ('refit', A)):
    tr = [r for r in Q if r['oof']]; fw = [r for r in Q if 2017 <= r['year'] <= 2020 and r['yh'] is not None]
    e = np.array([r['e'] for r in tr]); y = np.array([r['y'] for r in tr]); fo = np.array([r['cls'] for r in tr])
    for k in range(F.FOLDS):
        M = DD.calmap(e[fo != k], y[fo != k])
        for r, v in zip([r for r, t in zip(tr, fo == k) if t], DD.apply_map(M, e[fo == k])): r['m'] = float(v)
    M = DD.calmap(e, y)
    for r, v in zip(fw, DD.apply_map(M, np.array([r['e'] for r in fw]))): r['m'] = float(v)
    S = {}
    for lab, rs, o in (('2009-16 class out', tr, 'y'), ('2017-20 forward', fw, 'yh')):
        se, s25, s100 = [], [], []
        for Y in sorted({r['year'] for r in rs}):
            b = sorted([r for r in rs if r['year'] == Y], key=lambda r: -r['e'])
            f = lambda n: float(np.mean([(r[o] - r['m']) ** 2 for r in b[:n]]))
            se.append(f(300)); s25.append(f(25)); s100.append(f(100))
        SE[(nm, lab)] = (np.array(se), np.array(s25), np.array(s100))
        S[lab] = {'top300 se': round(float(np.mean(se)), 2), 'top100 se': round(float(np.mean(s100)), 2), 'top25 se': round(float(np.mean(s25)), 2)}
    OUT[nm] = S
pt = lambda d: {'mean': round(float(d.mean()), 2), 't': round(float(d.mean() / (d.std(ddof=1) / len(d) ** .5)), 2), 'worse in': f'{int((d > 0).sum())} of {len(d)}'}
for nm in ('shipped drivers, new outcome', 'refit'):
    for lab in ('2009-16 class out', '2017-20 forward'):
        for j, band in enumerate(('top300', 'top25', 'top100')):
            OUT[f'{nm} minus shipped weights, {lab}, {band}'] = pt(SE[(nm, lab)][j] - SE[('shipped weights', lab)][j])
json.dump(OUT, open(sys.argv[4], 'w'), indent=1); print(json.dumps(OUT, indent=1))
