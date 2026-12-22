#!/usr/bin/env python3
"""Gate 2: p/90's shipped form (pwar_nov28/soccer.py) refit in each arm, both scored on arm A's next-season ARKSV a 90.
    python3 scripts/research/soccer_gar_chain_dec22/p90.py <arm A repo> <arm B repo>     (leave one season out, t by season)"""
import json, os, sys
import numpy as np
A, B = sys.argv[1:3]
COLS = ['pg', 'off', 'def'] + [p + x for p in 'ou' for x in ('F', 'M', 'D', 'GK')]


def rows(root):
    F, T = {}, {}
    for S in range(2015, 2027):
        d = json.load(open(os.path.join(root, 'static', 'data', 'soccer-war', f'{S}.json'))); by, tot = {}, {}
        for p in d['players']:
            if p.get('min') and (p['p'] not in by or p['min'] > by[p['p']]['min']): by[p['p']] = p
            if p.get('min'):
                a = tot.setdefault(p['p'], [0., 0., 0.]); a[0] += p['off']; a[1] += p['def']; a[2] += p['min'] / 90
        F[S], T[S] = by, tot
    out = {}
    for S in range(2016, 2026):
        for i, p in F[S].items():
            q = F[S + 1].get(i)
            if p['min'] < 450 or not q or q['min'] < 450 or p.get('pg90') is None or q.get('sv') is None: continue
            h = [(w, T[S - j][i]) for j, w in enumerate((1, .5, .25)) if S - j in T and i in T[S - j]]
            n = sum(w * x[2] for w, x in h) + 5; a = p.get('age')
            out[(S, i)] = [q['sv'], q['min'], p.get('pg0', p['pg90'])] + [sum(w * x[k] for w, x in h) / n for k in (0, 1)] \
                + [max(0, a - 29) * (p['pos'] == x) if a else 0. for x in ('F', 'M', 'D', 'GK')] + [max(0, 29 - a) * (p['pos'] == x) if a else 0. for x in ('F', 'M', 'D', 'GK')]
    return out


a, b = rows(A), rows(B); ks = sorted(set(a) & set(b)); S = np.array([k[0] for k in ks])
y = np.array([a[k][0] for k in ks]); w = np.array([a[k][1] for k in ks], float); e = {}
for nm, d in (('A', a), ('B', b)):
    X = np.array([[1.] + d[k][2:] for k in ks]); p = np.zeros(len(ks))
    for s in sorted(set(S)):
        tr = S != s; W = np.sqrt(w[tr]); p[~tr] = X[~tr] @ np.linalg.lstsq(X[tr] * W[:, None], y[tr] * W, rcond=None)[0]
    e[nm] = (y - p) ** 2
by = {s: [float((w * e[n])[S == s].sum() / w[S == s].sum()) for n in 'AB'] for s in sorted(set(S))}
d = np.array([v[1] - v[0] for v in by.values()])
out = {'n': len(ks), 'A': round(float((w * e['A']).sum() / w.sum()), 6), 'B': round(float((w * e['B']).sum() / w.sum()), 6),
       't': round(float(d.mean() / (d.std(ddof=1) / len(d) ** .5)), 2), 'seasonsBetter': int((d < 0).sum()), 'seasons': len(d)}
print(json.dumps(out)); json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'p90.json'), 'w'), indent=1)
