#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NHL WAR against the public numbers of its kind (Nov 30 2026), the test the basketball and soccer cards carry.

Season n's rate a 60 x the player's ice time in season n + 1, summed over the team, against the team's goal
differential a game in n + 1. A player with no row or under 200 minutes in season n takes the mean rate of that season's
under-500-minute players at his group (F, D, G), the same rule for every metric. Skater metrics leave the goalies at
zero, and WAR is also scored with its goalies in. Same season: every row's own rate on its own ice time. R2 pooled over the pairs, P(WAR better) over 2,000 resamples of them.
  WAR a 60 and pWAR (ours), points a 60, goals a 60
-> data/nhl_public_research.json      python3 scripts/nhl_public_research.py"""
import json, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); sys.path.insert(0, HERE)
import nhl_players as N
W = os.path.join(ROOT, 'static', 'data', 'nhl-war')
S = {int(f[:4]): json.load(open(os.path.join(W, f))) for f in sorted(os.listdir(W)) if f.endswith('.json')}
LAST = max(y for y, d in S.items() if d['games'] >= 82 or y < max(S))
YEARS = [y for y in sorted(S) if y <= LAST and y != max(S)]; PAIRS = [y for y in YEARS[:-1] if y + 1 in S]
P = {y: [p for p in S[y]['players'] if p.get('toi')] for y in YEARS}
TR = {y: N.team_results(y) for y in YEARS}
r60 = lambda k: (lambda p: p[k] / p['toi'] * 60 if p.get(k) is not None else None)
sk = lambda f: (lambda p: 0.0 if p.get('grp') == 'G' else f(p))
M = {'WAR': r60('war'), 'WAR, skaters': sk(r60('war')), 'pWAR': lambda p: (p['pwar'] / max(p['toi'], 600) * 60 if p.get('pwar') is not None else None),
     'points a 60': sk(r60('pts')), 'goals a 60': sk(r60('g'))}


def rows(n, f, at=1):
    v = {p['id']: f(p) for p in P[n] if (p['toi'] >= 200 or not at) and f(p) is not None}; fill = {}
    for g in 'FDG':
        low = [x for p in P[n] if p.get('grp') == g and p['toi'] < 500 and (x := f(p)) is not None]; fill[g] = float(np.mean(low)) if low else 0.0
    q = defaultdict(float); m = n + at
    for p in P[m]: q[p['tm']] += v.get(p['id'], fill.get(p.get('grp'), 0.0)) * p['toi'] / 60
    return [(q[t] / TR[m][t][2], TR[m][t][0]) for t in sorted(q) if t in TR[m]]


def r2(rw): a = np.array(rw); return float(np.corrcoef(a[:, 0], a[:, 1])[0, 1] ** 2)


def main():
    rng = np.random.default_rng(0); pk = [rng.choice(PAIRS, len(PAIRS)) for _ in range(2000)]
    sc = lambda Q: np.array([r2(sum((Q[n] for n in p), [])) for p in pk]); Q = {}
    res = {'pairs': [PAIRS[0], PAIRS[-1]], 'nPairs': len(PAIRS), 'metrics': {}}
    for m, f in M.items():
        Q[m] = {n: rows(n, f) for n in PAIRS}
        res['metrics'][m] = {'team': round(r2(sum(Q[m].values(), [])), 4), 'describe': round(r2(sum((rows(n, f, 0) for n in PAIRS), [])), 4), 'n': sum(len(v) for v in Q[m].values())}
    for lead in ('WAR, skaters', 'pWAR'):
        a = sc(Q[lead])
        for m in M:
            if m != lead: res['metrics'][m]['vs ' + lead] = {'p_better': round(float((a > sc(Q[m])).mean()), 3), 'pairsBetter': int(sum(r2(Q[lead][n]) > r2(Q[m][n]) for n in PAIRS))}
    for m, v in res['metrics'].items(): print(m, v, flush=True)
    json.dump(res, open(os.path.join(ROOT, 'data', 'nhl_public_research.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
