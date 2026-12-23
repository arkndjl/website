#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md M1 and W3: Transfermarkt's value and the on-pitch xG difference inside a club, as terms on soccer p/90.
python3 scripts/research/flagship_dec23/soccer.py [--ship] -> soccer.json (--ship: data/soccer_pg90_cal.json)"""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'scripts'), os.path.join(ROOT, 'scripts', 'research', 'pwar_nov28')]
from nhl import wfit, evaluate, gate                                                        # noqa: E402
import soccer_public_research as R                                                          # noqa: E402

LAST = 2025                                  # 2025-26 is the last outcome
CAL = json.load(open(os.path.join(ROOT, 'data', 'soccer_pg90_cal.json')))
W = os.path.join(ROOT, 'static', 'data', 'soccer-war')
F, T, G, MV = {}, {}, {}, {}
for S in range(2014, LAST + 1):
    fn = os.path.join(W, f'{S}.json')
    if not os.path.exists(fn): continue
    d = json.load(open(fn)); G[S] = d.get('games', 38); F[S] = {}; T[S] = {}
    for p in d['players']:
        if not p.get('min'): continue
        if p['p'] not in F[S] or p['min'] > F[S][p['p']]['min']: F[S][p['p']] = p
        if p.get('off') is not None:
            a = T[S].setdefault(p['p'], [0., 0., 0.]); a[0] += p['off']; a[1] += p.get('def') or 0.; a[2] += p['min'] / 90
    v = [math.log(p['mv']) for p in F[S].values() if p.get('mv')]; MV[S] = float(np.mean(v)) if v else None
    club = {}
    for p in d['players']:
        if p.get('min') and p.get('onxgd') is not None:
            a = club.setdefault((p['lg'], p['team']), [0., 0.]); a[0] += p['min'] * p['onxgd']; a[1] += p['min']
    for p in F[S].values():
        a = club.get((p['lg'], p['team'])); x = p.get('onxgd')
        p['_wi'] = (x - a[0] / a[1]) * p['min'] / (p['min'] + 900) if a and x is not None else 0.


def marc(pid, S, i):
    num = den = 0.
    for j, w in enumerate((1, .5, .25)):
        q = T.get(S - j, {}).get(pid)
        if q: num += w * q[i]; den += w * q[2]
    return num / (den + CAL['mk'])


def feat(p, S):
    a = p.get('age'); r = {'pg': p.get('pg0', p.get('pg90')), 'off': marc(p['p'], S, 0), 'def': marc(p['p'], S, 1), 'wi': p['_wi']}
    for pos in ('F', 'M', 'D', 'GK'):
        r['o' + pos] = max(0, a - 29) * (p.get('pos') == pos) if a else 0.
        r['u' + pos] = max(0, 29 - a) * (p.get('pos') == pos) if a else 0.
    r['mv'] = math.log(p['mv']) - MV[S] if p.get('mv') else 0.
    r['mva'] = r['mv'] * ((a or 26) - 26)
    return r


rows = []
for S in range(2016, LAST):
    for pid, p in F[S].items():
        q = F[S + 1].get(pid)
        if p['min'] < 450 or not q or q['min'] < 450 or p.get('pg90') is None or q.get('sv') is None: continue
        rows.append(dict(feat(p, S), S=S, y=q['sv'], w=q['min']))
S_ = np.array([r['S'] for r in rows]); y = np.array([r['y'] for r in rows]); w = np.array([r['w'] for r in rows], float)
mk = lambda cols, rs=rows: np.c_[np.ones(len(rs)), np.array([[r[c] for c in cols] for r in rs], float)]
B = [c for c in CAL["cols"] if c not in ("mv", "mva")]; base = evaluate(S_, mk(B), y, w, cut=2020)
PAIRS = [n for n in range(2016, LAST)]
rng = np.random.default_rng(0); BK = [rng.choice(PAIRS, len(PAIRS)) for _ in range(2000)]


def club(cols, add=None):
    """season -> club rows, each season on coefficients fit without it"""
    out = {}
    for n in PAIRS:
        m = S_ != n; c = wfit(mk(cols)[m], y[m], w[m]); v = {}
        ps = [p for p in F[n].values() if p.get('pg90') is not None]; X = mk(cols, [feat(p, n) for p in ps]) @ c
        for p, x in zip(ps, X): v[p['p']] = float(x) + (add * p['_wi'] if add else 0.)
        low = [v[p['p']] for p in ps if p['min'] < 900]; fill = float(np.mean(low))
        for p in ps:
            if p['min'] < 300: v[p['p']] = fill
        real = R.vals; R.vals = lambda *_: (v, fill)
        try: out[n] = R.rows(n, None)
        finally: R.vals = real
    return out


pool = lambda Q, ns: R.r2(sum((Q[n] for n in ns), []))
cb = club(B); bb = np.array([pool(cb, k) for k in BK])


def team(Q):
    return {'before': round(pool(cb, PAIRS), 4), 'after': round(pool(Q, PAIRS), 4), 'p': round(float((np.array([pool(Q, k) for k in BK]) > bb).mean()), 3),
            'won': int(sum(R.r2(Q[n]) > R.r2(cb[n]) for n in PAIRS)), 'of': len(PAIRS)}


res = {'n': len(rows), 'mvShare': round(float(np.mean([r['mv'] != 0 for r in rows])), 3), 'M1': {}, 'W3': {}}
for k, cols in {'value': B + ['mv'], 'value and value x age': B + ['mv', 'mva'], 'value alone, no p/90': ['mv', 'mva'] + B[3:]}.items():
    e = evaluate(S_, mk(cols), y, w, cut=2020); res['M1'][k] = dict(gate(S_, y, w, base, e, cut=2020), club=team(club(cols)),
                                                                    coef=[round(float(x), 5) for x in wfit(mk(cols), y, w)])
    print(k, res['M1'][k], flush=True)
GS = (0, .05, .1, .15, .2, .3)
cw = {g: club(B, g) for g in GS}; Q, pick = {}, {}
for n in PAIRS:
    g = max(GS, key=lambda g: pool(cw[g], [m for m in PAIRS if m != n])); pick[n] = g; Q[n] = cw[g][n]
wi = np.array([r['wi'] for r in rows]); add = np.array([pick[s] for s in S_]) * wi
d = w / 60 * ((base[0] + add - y) ** 2 - (base[0] - y) ** 2)
res['W3'] = {'team': team(Q), 'picks': pick, 'grid': {g: round(pool(cw[g], PAIRS), 4) for g in GS},
             'playerT': round(float(d.mean() / (d.std(ddof=1) / len(d) ** .5)), 2)}
e = evaluate(S_, mk(B + ['wi']), y, w, cut=2020); res['W3']['asTerm'] = dict(gate(S_, y, w, base, e, cut=2020), club=team(club(B + ['wi'])))
print(res['W3'])
json.dump(res, open(os.path.join(HERE, 'soccer.json'), 'w'), indent=1)


def ship():
    """the step from value to value x age, then the shipped form's coefficients on every row -> data/soccer_pg90_cal.json"""
    v, va = B + ['mv'], B + ['mv', 'mva']
    s = gate(S_, y, w, evaluate(S_, mk(v), y, w, cut=2020), evaluate(S_, mk(va), y, w, cut=2020), cut=2020)
    res['M1']['x age over value'] = s; res['ship'] = cols = va if s['pass'] else v; print('x age over value', s)
    miss = np.array([r['mv'] == 0 for r in rows]); e = evaluate(S_, mk(v), y, w, cut=2020)[0]; q = {}
    for nm, m in [('no value', miss)] + [(p, np.array([F[r['S']] is not None and r['o' + p] + r['u' + p] != 0 for r in rows])) for p in ('F', 'M', 'D', 'GK')]:
        if m.sum() > 50:
            d = w[m] / 60 * ((e[m] - y[m]) ** 2 - (base[0][m] - y[m]) ** 2); q[nm] = [int(m.sum()), round(float(d.mean() / (d.std(ddof=1) / len(d) ** .5)), 2)]
    res['M1']['by position, t'] = q; print(q); json.dump(res, open(os.path.join(HERE, 'soccer.json'), 'w'), indent=1)
    CAL.update(updated='2026-12-23', cols=cols, c=[round(float(x), 6) for x in wfit(mk(cols), y, w)],
               note="scripts/research/flagship_dec23/soccer.py; pg90 = c . [1, pg0, Marcel off / def a 90, age hinges at 29 by position, "
                    "mv = ln of his market value less the season's mean]", test={k: res['M1']['value'][k] for k in ('t', 'split_t', 'won', 'seasons', 'wmse', 'base_wmse', 'club')} | {'n': res['n']})
    json.dump(CAL, open(os.path.join(ROOT, 'data', 'soccer_pg90_cal.json'), 'w'), indent=1)


if '--ship' in sys.argv: ship()
