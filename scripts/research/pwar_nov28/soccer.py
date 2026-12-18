#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Soccer p/90 round 2 (Nov 28 2026, the cross-sport pass of scripts/research/pwar_nov28/nhl.py). Rows: player-seasons S
2016-25 in static/data/soccer-war with 450+ minutes in S and S+1 (one club row a season, the larger); target ARKSV a 90 in S+1
weighted by S+1 minutes; leave one season out. Base: a + b x the live pg90 (Marcel SV, age over 29). On top:
    posage   age hinges at 29 by position (F, M, D, GK) in place of the one pooled slope
    role     share of the season's minutes this season (min / (games x 90))
    comp     Marcel GAR offense and defense a 90 (off, def; S, S-1, S-2 at 1 / .5 / .25, 5 90s at 0) as their own terms
Gate as the NHL round: paired t <= -2 on squared error x minutes, time split (fit 2016-20, test 2021-25) t <= -2, most seasons won;
passing terms stacked greedily through the same gate.
python3 scripts/research/pwar_nov28/soccer.py -> research/pwar_round2.json 'soccer'"""
import glob, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
from nhl import wfit, evaluate, gate

F = {}
G = {}
T = {}   # both clubs pooled: off, def, minutes (what the live rate_attach reads)
for f in glob.glob(os.path.join(ROOT, 'static', 'data', 'soccer-war', '20*.json')):
    d = json.load(open(f)); S = d['season']; G[S] = d.get('games', 38); by = {}; tot = {}
    for p in d['players']:
        if p.get('min') and (p['p'] not in by or p['min'] > by[p['p']]['min']): by[p['p']] = p
        if p.get('min') and p.get('off') is not None:
            a = tot.setdefault(p['p'], [0.0, 0.0, 0.0]); a[0] += p['off']; a[1] += p.get('def') or 0.0; a[2] += p['min'] / 90
    F[S] = by; T[S] = tot

MK = 5   # 90s of shrink toward 0 on the off / def Marcel


def marc(pid, S, k):
    i = 0 if k == 'off' else 1
    num = den = 0.0
    for j, w in enumerate((1, .5, .25)):
        q = T.get(S - j, {}).get(pid)
        if q:
            num += w * q[i]; den += w * q[2]
    return num / (den + MK)


rows = []
last = max(F) - 1
for S in range(2016, last):
    for pid, p in F[S].items():
        q = F.get(S + 1, {}).get(pid)
        if p['min'] < 450 or not q or q['min'] < 450 or p.get('pg90') is None or q.get('sv') is None: continue
        a = p.get('age')
        r = {'S': S, 'y': q['sv'], 'w': q['min'], 'pg': p.get('pg0', p['pg90']), 'role': p['min'] / (G[S] * 90),
             'off': marc(pid, S, 'off'), 'def': marc(pid, S, 'def')}
        for pos in ('F', 'M', 'D', 'GK'):
            r['o' + pos] = max(0, a - 29) * (p.get('pos') == pos) if a else 0.0
            r['u' + pos] = max(0, 29 - a) * (p.get('pos') == pos) if a else 0.0
        rows.append(r)
S = np.array([r['S'] for r in rows]); y = np.array([r['y'] for r in rows]); w = np.array([r['w'] for r in rows], float)
col = lambda k: np.array([r[k] for r in rows], float); one = np.ones_like(y)
mk = lambda cols: np.c_[one, np.column_stack([col(c) for c in cols])]


def ev(cols):
    return evaluate(S, mk(cols), y, w, cut=2020)


base = ev(['pg'])
C = {'posage': ['pg'] + [p + x for p in ('o', 'u') for x in ('F', 'M', 'D', 'GK')], 'role': ['pg', 'role'], 'comp': ['pg', 'off', 'def']}
out = {'n': len(y), 'cands': {}, 'steps': []}
for k, c in C.items():
    out['cands'][k] = gate(S, y, w, base, ev(c), cut=2020); print(k, out['cands'][k], flush=True)
stack, cur = ['pg'], base
for k in sorted((k for k in C if out['cands'][k]['pass']), key=lambda k: out['cands'][k]['t']):
    cols = stack + [c for c in C[k] if c not in stack]; cand = ev(cols)
    g = gate(S, y, w, cur, cand, cut=2020); g['add'] = k; out['steps'].append(g); print('stack', k, g, flush=True)
    if g['pass']: stack, cur = cols, cand
out['stack'] = stack
out['final'] = gate(S, y, w, base, cur, cut=2020)
out['coef'] = [round(float(c), 6) for c in wfit(mk(stack), y, w)]
print(out['final'], list(zip(['1'] + stack, out['coef'])))
if out['final']['pass']:
    json.dump({'updated': __import__('datetime').date.today().isoformat(), 'cols': stack, 'c': out['coef'], 'mk': MK, 'age0': 29,
               'note': 'scripts/research/pwar_nov28/soccer.py; pg90 = c . [1, pg0, Marcel off / def a 90, age hinges at 29 by position]'},
              open(os.path.join(ROOT, 'data', 'soccer_pg90_cal.json'), 'w'), indent=1)
fn = os.path.join(ROOT, 'research', 'pwar_round2.json'); A = json.load(open(fn)) if os.path.exists(fn) else {}
A['soccer'] = out; json.dump(A, open(fn, 'w'), indent=1)
