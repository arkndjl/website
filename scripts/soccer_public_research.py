#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Soccer GAR against the public numbers of its kind (Nov 30 2026), the test the basketball cards carry.

Season n's rate x the player's share of his club's minutes in season n + 1 (x 11), summed over the club, against the
club's goal difference a match in n + 1 (ESPN results), both centred within the league and season. A player with no row
or under 300 minutes in season n takes the mean of the season's under-900-minute players, the same rule for every
metric. Big five leagues, pairs 2014-15 -> 2015-16 on. R2 pooled over the pairs, and P(GAR better) over 2,000
resamples of the pairs.
  GAR/90 and ARKSV (ours), goals + assists a 90, non-penalty xG + xA a 90, on-pitch xG difference a 90, market value
  (ln EUR m, Transfermarkt, where the season file carries it)
Same season: the same sum on season n's own minutes against season n's goal difference.
-> data/soccer_public_research.json      python3 scripts/soccer_public_research.py"""
import json, math, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); sys.path.insert(0, HERE)
import soccer_data as D
LGS = ('eng.1', 'esp.1', 'ger.1', 'ita.1', 'fra.1')
W = os.path.join(ROOT, 'static', 'data', 'soccer-war')
S = {int(f[:4]): json.load(open(os.path.join(W, f)))['players'] for f in sorted(os.listdir(W)) if f.endswith('.json')}
LAST = max(S) - 1                                             # the season in progress is not scored
YEARS = [y for y in sorted(S) if y <= LAST]; PAIRS = YEARS[:-1]
per90 = lambda p, v: v / p['min'] * 90 if p.get('min') else None
M = {'GAR/90': lambda p: p.get('gar90'), 'ARKSV': lambda p: p.get('sv'),
     'G+A a 90': lambda p: per90(p, (p.get('g') or 0) + (p.get('a') or 0)),
     'npxG+xA a 90': lambda p: per90(p, (p.get('npxg') or 0) + (p.get('xa') or 0)) if p.get('npxg') is not None else None,
     'on-pitch xGD': lambda p: p.get('onxgd'), 'market value': lambda p: math.log(p['mv']) if p.get('mv') else None}


def team_gd():
    """(lg, season, club name) -> goal difference a match"""
    t = defaultdict(lambda: [0, 0])
    for lg in LGS:
        for y in range(min(S) - 1, LAST + 1):
            for r in D.espn_year(lg, y):
                if r.get('hs') is None or r.get('as') is None or r.get('st') not in ('FT', None): continue
                s = D.season_of(r['day'], lg)
                for n, d in ((r['hn'], r['hs'] - r['as']), (r['an'], r['as'] - r['hs'])): t[(lg, s, n)][0] += d; t[(lg, s, n)][1] += 1
    out = {k: v[0] / v[1] for k, v in t.items() if v[1] >= 20}
    mu = defaultdict(list)
    for (lg, s, n), v in out.items(): mu[(lg, s)].append(v)
    return {k: v - float(np.mean(mu[k[:2]])) for k, v in out.items()}


GD = team_gd()


def vals(n, f):
    v = {p['p']: f(p) for p in S[n] if p.get('min') and f(p) is not None}
    low = [x for p in S[n] if p.get('min') and p['min'] < 900 and (x := f(p)) is not None]
    fill = float(np.mean(low)) if low else 0.0
    return {k: (x if m >= 300 else fill) for k, x, m in ((p['p'], v.get(p['p']), p['min']) for p in S[n] if p['p'] in v)}, fill


def rows(n, f, at=1):
    v, fill = vals(n, f); m = n + at; tm = defaultdict(float); q = defaultdict(float)
    for p in S[m]:
        if p.get('min'): tm[(p['lg'], p['team'])] += p['min']
    for p in S[m]:
        if p.get('min'): q[(p['lg'], p['team'])] += v.get(p['p'], fill) * 11 * p['min'] / tm[(p['lg'], p['team'])]
    out = [(q[k], GD[(k[0], m, k[1])], k[0]) for k in sorted(q) if (k[0], m, k[1]) in GD]
    mu = defaultdict(list)
    for x, y, lg in out: mu[lg].append(x)
    return [(x - float(np.mean(mu[lg])), y) for x, y, lg in out]


def r2(rw): a = np.array(rw); return float(np.corrcoef(a[:, 0], a[:, 1])[0, 1] ** 2)


def main():
    rng = np.random.default_rng(0); pk = [rng.choice(PAIRS, len(PAIRS)) for _ in range(2000)]
    sc = lambda Q: np.array([r2(sum((Q[n] for n in p), [])) for p in pk])
    res = {'pairs': [PAIRS[0], PAIRS[-1]], 'n': 0, 'metrics': {}}; Q = {}
    for m, f in M.items():
        ok = [n for n in PAIRS if sum(1 for p in S[n] if f(p) is not None) > 500]
        Q[m] = {n: rows(n, f) for n in ok}
        res['metrics'][m] = {'team': round(r2(sum(Q[m].values(), [])), 4), 'describe': round(r2(sum((rows(n, f, 0) for n in ok), [])), 4),
                             'pairs': len(ok), 'n': sum(len(v) for v in Q[m].values())}
    for lead in ('GAR/90', 'ARKSV'):
        for m in M:
            if m == lead: continue
            ok = [n for n in PAIRS if n in Q[m]]; pk2 = [[n for n in p if n in ok] for p in pk]
            a = np.array([r2(sum((Q[lead][n] for n in p), [])) for p in pk2]); b = np.array([r2(sum((Q[m][n] for n in p), [])) for p in pk2])
            res['metrics'][m]['vs ' + lead] = {'p_better': round(float((a > b).mean()), 3), 'pairsBetter': int(sum(r2(Q[lead][n]) > r2(Q[m][n]) for n in ok)), 'of': len(ok),
                                               'same': round(r2(sum((Q[lead][n] for n in ok), [])), 4)}
    res['n'] = res['metrics']['GAR/90']['n']
    for m, v in res['metrics'].items(): print(m, v, flush=True)
    json.dump(res, open(os.path.join(ROOT, 'data', 'soccer_public_research.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
