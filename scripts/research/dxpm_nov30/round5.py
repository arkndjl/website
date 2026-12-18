#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NBA pARKPM by side (Nov 30 2026): pO-ARKPM, pD-ARKPM and pARKPM against the public halves and the descriptive ARKPM, on next
season's team offense, defense and net rating (the test of scripts/nba_side_research.py, nine pairs), and the ideas
that came out of rounds 2 to 4 tried on the projection:
  role   pD-ARKPM (and pO-ARKPM) + b x z(minutes a game) x mp / (mp + 250), b picked on the other eight pairs
  teamd  pD-ARKPM + c x (team-adjusted D-ARKPM less its box blend), the team adjustment the projection leaves out
Pass: P(better than live) >= .9 over 2,000 resamples of the pairs and more pairs won than lost.
python3 scripts/research/dxpm_nov30/round5.py -> round5.json"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import round4 as R4
R2 = R4.R2; R = R2.R
T = R.T.copy(); T['d'] = R2.num(T.def_rtg); T['o'] = R2.num(T.off_rtg); LG = T.groupby('year')[['o', 'd']].mean()
TG = {'o': {(r.year, r.tm): r.o - LG.o[r.year] for r in T.itertuples()}, 'd': {(r.year, r.tm): LG.d[r.year] - r.d for r in T.itertuples()}}
TG['net'] = {k: TG['o'][k] + TG['d'][k] for k in TG['o']}
KEYS = {'o': {'pO-ARKPM': 'soxpm', 'O-ARKPM': 'toxpm', 'O-DPM': 'odpm', 'O-BPM': 'obpm'}, 'd': {'pD-ARKPM': 'sdxpm', 'D-ARKPM': 'tdxpm', 'D-DPM': 'ddpm', 'D-BPM': 'dbpm'},
        'net': {'pARKPM': 'sxpm', 'ARKPM': 'txpm', 'DPM': 'dpm', 'BPM': 'bpm'}}


def field(n, k): return {pid: p[k] for pid, p in R.S[n]['p'].items() if p.get(k) is not None}


def rows(vals, n, sd):
    fill = np.mean([v for pid, v in vals.items() if R.S[n]['p'][pid]['mp'] < 500]); q = {}
    for r in R.P[R.P.year == n + 1].itertuples(): q[r.tm] = q.get(r.tm, 0.0) + vals.get(r.pid, fill) * 5 * r.mp / R.TMP[(n + 1, r.tm)]
    return [(q[t], TG[sd][(n + 1, t)]) for t in sorted(q) if (n + 1, t) in TG[sd]]


def main():
    rng = np.random.default_rng(0); pk = [rng.choice(R.TEAMPAIRS, len(R.TEAMPAIRS)) for _ in range(2000)]
    sc = lambda Q: np.array([R.r2(sum((Q[n] for n in p), [])) for p in pk])
    res = {'pairs': R.TEAMPAIRS, 'sides': {}, 'ideas': {}}
    for sd, mm in KEYS.items():
        Q = {m: {n: rows(field(n, k), n, sd) for n in R.TEAMPAIRS} for m, k in mm.items()}; lead = next(iter(mm)); a = sc(Q[lead])
        res['sides'][sd] = {m: {'team': round(R.r2(sum(Q[m].values(), [])), 4), **({} if m == lead else {'p_better': round(float((a > sc(Q[m])).mean()), 3), 'pairsBetter': int(sum(R.r2(Q[lead][n]) > R.r2(Q[m][n]) for n in R.TEAMPAIRS))})} for m in mm}
        print(sd, res['sides'][sd], flush=True)
        if sd == 'net': continue
        LIVE = Q[lead]; k = mm[lead]; tk, bk = 't' + sd + 'xpm', sd + 'xpm'
        def grid(name, make, pars):
            G = {p: {n: rows(make(n, p), n, sd) for n in R.TEAMPAIRS} for p in pars}; Qh, picks = {}, {}
            for h in R.TEAMPAIRS:
                best = max(pars, key=lambda p: R.r2(sum((G[p][n] for n in R.TEAMPAIRS if n != h), []))); picks[h] = best; Qh[h] = G[best][h]
            res['ideas'][f'{sd} {name}'] = {**R2.verdict(Qh, LIVE, pk), 'picks': sorted(set(picks.values())), 'grid': {str(p): round(R.r2(sum(G[p].values(), [])), 4) for p in pars}}
            print(sd, name, res['ideas'][f'{sd} {name}'], flush=True)
            return Qh
        Z = {n: R4.role(n) for n in R.TEAMPAIRS}
        grid('role', lambda n, b: {i: v + b * Z[n].get(i, 0.0) for i, v in field(n, k).items()}, (0, .1, .2, .3, .4, .6, .8))
        def teamd(n, c):
            P = R.S[n]['p']; return {i: v + c * ((P[i].get(tk) or 0) - (P[i].get(bk) or 0) if P[i].get(tk) is not None else 0.0) for i, v in field(n, k).items()}
        grid('teamd', teamd, (0, .1, .2, .3, .5, .75, 1.0))
    json.dump(res, open(os.path.join(HERE, 'round5.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
