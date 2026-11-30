# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NHL skater WAR a 60 against points a 60 on next season's teams (Nov 30 2026): the ideas that passed in basketball, on the
test of scripts/nhl_public_research.py (season n's rate x next season's ice time by team, against next season's goal
differential a game; goalies at zero).
  shrink   WAR a 60 carrying K minutes of his group's under-500-minute mean
  role     + b x z(ice time a game, within F or D) x toi / (toi + 500)
  both
K and b picked leaving one pair out. Gate: P(better than WAR a 60) >= .9 over 2,000 resamples of pairs, more pairs won than
lost, and the same-season R2 (the number WAR is for) not lower by more than .005. Then against points a 60.
python3 scripts/research/public_nov30/nhl_ideas.py -> nhl_ideas.json"""
import json, math, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nhl_public_research as R
P, PAIRS, TR, r2 = R.P, R.PAIRS, R.TR, R.r2
KS = (0, 200, 400, 800, 1600); BS = (0, .01, .02, .03, .05, .08)


def rate(n, K, b):
    w60 = lambda p: p['war'] / p['toi'] * 60
    fill = {}; z = {}
    for g in 'FD':
        G = [p for p in P[n] if p.get('grp') == g and p.get('war') is not None]
        low = [w60(p) for p in G if p['toi'] < 500]; fill[g] = float(np.mean(low)) if low else 0.0
        x = {p['id']: p['toi'] / (p.get('gp') or p.get('g') or 1) for p in G}; w = {p['id']: p['toi'] for p in G}
        mu = sum(x[k] * w[k] for k in x) / sum(w.values()); sd = math.sqrt(sum(w[k] * (x[k] - mu) ** 2 for k in x) / sum(w.values()))
        z.update({k: (v - mu) / sd for k, v in x.items()})
    fill['G'] = 0.0; v = {}
    for p in P[n]:
        if p.get('grp') not in ('F', 'D') or p.get('war') is None: continue
        t = p['toi']; x = (w60(p) * t + fill[p['grp']] * K) / (t + K) if K else w60(p)
        v[p['id']] = (x + b * z[p['id']] * t / (t + 500), t)
    return v, fill


def rows(n, v, fill, at=1, K=0):
    q = defaultdict(float); m = n + at
    for p in P[m]:
        a = v.get(p['id'])
        q[p['tm']] += (a[0] if a and (a[1] >= 200 or K or not at) else fill.get(p.get('grp'), 0.0)) * p['toi'] / 60
    return [(q[t] / TR[m][t][2], TR[m][t][0]) for t in sorted(q) if t in TR[m]]


pool = lambda Q, ns: r2(sum((Q[n] for n in ns), []))


def main():
    rng = np.random.default_rng(0); pk = [rng.choice(PAIRS, len(PAIRS)) for _ in range(2000)]
    mk = lambda K, b, at=1: {n: rows(n, *rate(n, K, b), at=at, K=K) for n in PAIRS}
    base = mk(0, 0); pts = {n: R.rows(n, R.M['points a 60']) for n in PAIRS}; d0 = pool(mk(0, 0, 0), PAIRS)
    res = {'pairs': [PAIRS[0], PAIRS[-1]], 'base': round(pool(base, PAIRS), 4), 'describe': round(d0, 4), 'points': round(pool(pts, PAIRS), 4), 'ideas': {}}
    print(res)

    def verdict(grid, name):
        Q, picks = {}, {}
        for n in PAIRS:
            best = max(grid, key=lambda g: pool(grid[g], [m for m in PAIRS if m != n])); Q[n] = grid[best][n]; picks[n] = best
        full = max(grid, key=lambda g: pool(grid[g], PAIRS))
        a = np.array([pool(Q, p) for p in pk]); b = np.array([pool(base, p) for p in pk]); c = np.array([pool(pts, p) for p in pk])
        v = {'team': round(pool(Q, PAIRS), 4), 'p_better': round(float((a > b).mean()), 3), 'pairsBetter': int(sum(r2(Q[n]) > r2(base[n]) for n in PAIRS)), 'of': len(PAIRS),
             'vsPoints': {'p_better': round(float((a > c).mean()), 3), 'pairsBetter': int(sum(r2(Q[n]) > r2(pts[n]) for n in PAIRS))},
             'picks': sorted(set(map(str, picks.values()))), 'full': str(full), 'describe': round(pool(mk(*full, 0), PAIRS), 4)}
        v['pass'] = v['p_better'] >= .9 and v['pairsBetter'] * 2 > len(PAIRS) and v['describe'] >= d0 - .005
        res['ideas'][name] = v; print(name, v, flush=True)

    verdict({(K, 0): mk(K, 0) for K in KS[1:]}, 'shrink')
    verdict({(0, b): mk(0, b) for b in BS}, 'role')
    verdict({(K, b): mk(K, b) for K in KS for b in BS}, 'both')
    json.dump(res, open(os.path.join(HERE, 'nhl_ideas.json'), 'w'), indent=1)


if __name__ == '__main__': main()
