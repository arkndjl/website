# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Soccer GAR a 90 against market value (Nov 30 2026): the ideas that passed in basketball, tried here on the test of
scripts/soccer_public_research.py (season n's rate x next season's minute shares x 11 by club, against next season's goal
difference a match, big five).
  shrink   GAR/90 carried K minutes of the under-900-minute mean (CBB rxpm_stab)
  role     + b x z(minutes an appearance) x min / (min + K) (NBA role_d); also starts share and minutes share of the club
  both     shrink, then role
K and b are picked leaving one season pair out; the pick is scored on the pair left out. Gate: P(better than GAR/90) >= .9
over 2,000 resamples of the pairs and more pairs won than lost. Then the same against market value.
python3 scripts/research/public_nov30/soccer_ideas.py -> soccer_ideas.json"""
import json, math, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import soccer_public_research as R
S, PAIRS, GD = R.S, R.PAIRS, R.GD
KS = (0, 300, 600, 900, 1500, 2500); BS = (0, .02, .04, .06, .08, .12)
ROLES = {'mpa': lambda p, tm: p['min'] / p['mp'] if p.get('mp') else None, 'st': lambda p, tm: (p.get('st') or 0) / p['mp'] if p.get('mp') else None,
         'share': lambda p, tm: p['min'] / tm}


def zrole(n, kind):
    tm = defaultdict(float)
    for p in S[n]:
        if p.get('min'): tm[(p['lg'], p['team'])] = max(tm[(p['lg'], p['team'])], p['min'])
    x = {p['p']: ROLES[kind](p, tm[(p['lg'], p['team'])]) for p in S[n] if p.get('min')}
    x = {k: v for k, v in x.items() if v is not None}; w = {p['p']: p['min'] for p in S[n] if p['p'] in x}
    mu = sum(x[k] * w[k] for k in x) / sum(w.values()); sd = math.sqrt(sum(w[k] * (x[k] - mu) ** 2 for k in x) / sum(w.values()))
    return {k: (v - mu) / sd for k, v in x.items()}


def rate(n, K, b, kind, base='gar90'):
    low = [p[base] for p in S[n] if p.get('min') and p['min'] < 900 and p.get(base) is not None]
    fill = float(np.mean(low)); z = zrole(n, kind) if b else {}
    v = {}
    for p in S[n]:
        if not p.get('min') or p.get(base) is None: continue
        m = p['min']; x = (p[base] * m + fill * K) / (m + K) if K else (p[base] if m >= 300 else fill)
        v[p['p']] = x + b * z.get(p['p'], 0.0) * m / (m + 900)
    return v, fill


def rows(n, v, fill):
    m = n + 1; tm = defaultdict(float); q = defaultdict(float)
    for p in S[m]:
        if p.get('min'): tm[(p['lg'], p['team'])] += p['min']
    for p in S[m]:
        if p.get('min'): q[(p['lg'], p['team'])] += v.get(p['p'], fill) * 11 * p['min'] / tm[(p['lg'], p['team'])]
    out = [(q[k], GD[(k[0], m, k[1])], k[0]) for k in sorted(q) if (k[0], m, k[1]) in GD]
    mu = defaultdict(list)
    for x, y, lg in out: mu[lg].append(x)
    return [(x - float(np.mean(mu[lg])), y) for x, y, lg in out]


r2 = R.r2
pool = lambda Q, ns: r2(sum((Q[n] for n in ns), []))


def loo(grid):
    """grid: {param: {pair: rows}} -> rows by pair with the param picked on the other pairs, and the picks"""
    out, picks = {}, {}
    for n in PAIRS:
        best = max(grid, key=lambda g: pool(grid[g], [m for m in PAIRS if m != n]))
        out[n] = grid[best][n]; picks[n] = best
    return out, picks


def main():
    rng = np.random.default_rng(0); pk = [rng.choice(PAIRS, len(PAIRS)) for _ in range(2000)]
    base = {n: rows(n, *rate(n, 0, 0, 'mpa')) for n in PAIRS}
    mv = {n: R.rows(n, R.M['market value']) for n in PAIRS if sum(1 for p in S[n] if p.get('mv')) > 500}
    res = {'pairs': [PAIRS[0], PAIRS[-1]], 'base': round(pool(base, PAIRS), 4), 'ideas': {}}

    def verdict(Q, name, picks=None, full=None):
        a = np.array([pool(Q, p) for p in pk]); b = np.array([pool(base, p) for p in pk])
        ok = [n for n in PAIRS if n in mv]; pk2 = [[n for n in p if n in ok] for p in pk]
        am = np.array([pool(Q, p) for p in pk2]); bm = np.array([pool(mv, p) for p in pk2])
        v = {'team': round(pool(Q, PAIRS), 4), 'p_better': round(float((a > b).mean()), 3), 'pairsBetter': int(sum(r2(Q[n]) > r2(base[n]) for n in PAIRS)), 'of': len(PAIRS),
             'vsMV': {'ours': round(pool(Q, ok), 4), 'mv': round(pool(mv, ok), 4), 'p_better': round(float((am > bm).mean()), 3),
                      'pairsBetter': int(sum(r2(Q[n]) > r2(mv[n]) for n in ok)), 'of': len(ok)}}
        v['pass'] = v['p_better'] >= .9 and v['pairsBetter'] * 2 > len(PAIRS)
        if picks: v['picks'] = sorted(set(map(str, picks.values()))); v['full'] = full
        res['ideas'][name] = v; print(name, v, flush=True)

    verdict(base, 'GAR/90')
    for base_m in ('pg90', 'sv'):
        try: verdict({n: rows(n, *rate(n, 0, 0, 'mpa', base_m)) for n in PAIRS}, base_m)
        except Exception as e: print(base_m, 'skipped', e)
    g = {K: {n: rows(n, *rate(n, K, 0, 'mpa')) for n in PAIRS} for K in KS[1:]}
    Q, pc = loo(g); verdict(Q, 'shrink', pc, str(max(g, key=lambda k: pool(g[k], PAIRS))))
    for kind in ROLES:
        g = {b: {n: rows(n, *rate(n, 0, b, kind)) for n in PAIRS} for b in BS}
        Q, pc = loo(g); verdict(Q, 'role ' + kind, pc, str(max(g, key=lambda k: pool(g[k], PAIRS))))
        g = {(K, b): {n: rows(n, *rate(n, K, b, kind)) for n in PAIRS} for K in KS for b in BS}
        Q, pc = loo(g); verdict(Q, 'both ' + kind, pc, str(max(g, key=lambda k: pool(g[k], PAIRS))))
    json.dump(res, open(os.path.join(HERE, 'soccer_ideas.json'), 'w'), indent=1)


if __name__ == '__main__': main()
