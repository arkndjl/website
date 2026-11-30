#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""O-XPM and D-XPM against the public metrics, one side at a time (Nov 29 2026)

For each side the board's XPM half (team-adjusted, toxpm / tdxpm), the box blend before the team adjustment, BPM's half
(Basketball-Reference) and DPM's half (databallr) are put through the same checks as scripts/nba_rxpm_research.py:
  team  next-season team rating on that side (ORtg - league, league - DRtg) from this season's values on next season's
        minutes, R2 over the nine season pairs (the pairs of nba_pxpm_research), with a 2,000-draw bootstrap by pair
  bpm / dpm  weighted r (250+ MP next season) between this season's value and next season's BPM half and DPM half,
        so no metric is scored only on itself; `avg` is their mean
  self  the metric's own next-season r
  describe  same-season team rating on that side from this season's values and minutes (1 by construction for the
        team-adjusted metrics, as it is for BPM)
`nodpm` is the test behind nba_xpm.nodpm(): a row with no DPM line and under `cap` minutes takes BPM shrunk toward the
low-minute mean blend by K minutes (K 0 = BPM alone, what the board did before), on next-season team net, each side and
next-season player XPM r; any K from 100 up reads the same, and the 500-minute cap leaves regulars alone.
Reported as they come out. -> data/nba_side_research.json"""
import json, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); sys.path.insert(0, HERE)
import nba_pxpm_research as R
from nba_rxpm_research import field, wcorr

T = pd.read_csv(f'{R.PF}/cbb/xpm/teams.csv')
num = lambda s: pd.to_numeric(s.astype(str).str.replace('+', '', regex=False), errors='coerce')
T['o'], T['d'] = num(T.off_rtg), num(T.def_rtg)
LG = T.groupby('year')[['o', 'd']].mean()
SIDE = {'o': {(r.year, r.tm): r.o - LG.o[r.year] for r in T.itertuples()}, 'd': {(r.year, r.tm): LG.d[r.year] - r.d for r in T.itertuples()}}
M = {'o': {'O-XPM': 'toxpm', 'O-XPM box blend': 'oxpm', 'O-BPM': 'obpm', 'O-DPM': 'odpm'},
     'd': {'D-XPM': 'tdxpm', 'D-XPM box blend': 'dxpm', 'D-BPM': 'dbpm', 'D-DPM': 'ddpm'}}


def team_rows(vals, n, tgt):
    fill = np.mean([v for pid, v in vals.items() if R.S[n]['p'][pid]['mp'] < 500]); rows = {}
    for r in R.P[R.P.year == n + 1].itertuples():
        rows[r.tm] = rows.get(r.tm, 0.0) + vals.get(r.pid, fill) * 5 * r.mp / R.TMP[(n + 1, r.tm)]
    return [(rows[t], tgt[(n + 1, t)]) for t in rows if (n + 1, t) in tgt]


def describe(vals, n, tgt):
    fill = np.mean([v for pid, v in vals.items() if R.S[n]['p'][pid]['mp'] < 500]); rows = {}
    for r in R.P[R.P.year == n].itertuples():
        rows[r.tm] = rows.get(r.tm, 0.0) + vals.get(r.pid, fill) * 5 * r.mp / R.TMP[(n, r.tm)]
    return [(rows[t], tgt[(n, t)]) for t in rows if (n, t) in tgt]


def blend0(n, sd, k, cap=500):
    """the box blend rebuilt from the BPM and DPM halves, a no-DPM row under `cap` minutes shrunk by k minutes"""
    bk, dk = sd + 'bpm', sd + 'dpm'; P = R.S[n]['p']
    out = {pid: .5 * p[bk] + .5 * p[dk] for pid, p in P.items() if p.get(bk) is not None and p.get(dk) is not None}
    fill = np.mean([v for pid, v in out.items() if P[pid]['mp'] < 500])
    for pid, p in P.items():
        if p.get(bk) is not None and p.get(dk) is None:
            out[pid] = (p['mp'] * p[bk] + k * fill) / (p['mp'] + k) if p['mp'] < cap else p[bk]
    return out


def nodpm(pk):
    f = lambda q: np.array([R.r2(sum((q[n] for n in p), [])) for p in pk]); res, base = {}, None
    for k in (0, 100, 250, 500, 1000):
        O = {n: blend0(n, 'o', k) for n in range(2011, 2026)}; D = {n: blend0(n, 'd', k) for n in range(2011, 2026)}
        V = {n: {pid: O[n][pid] + D[n][pid] for pid in O[n]} for n in O}
        Q = {n: R.team_rows(V[n], n) for n in R.TEAMPAIRS}; base = base or Q
        pl = sum(([(V[n][pid], q['bpm'] * .5 + q['dpm'] * .5, q['mp']) for pid, q in R.S[n + 1]['p'].items()
                   if q['mp'] >= 250 and pid in V[n] and q.get('dpm') is not None] for n in R.PLPAIRS), [])
        res[k] = {'net': round(R.r2(sum(Q.values(), [])), 4), 'o': round(R.r2(sum((team_rows(O[n], n, SIDE['o']) for n in R.TEAMPAIRS), [])), 4),
                  'd': round(R.r2(sum((team_rows(D[n], n, SIDE['d']) for n in R.TEAMPAIRS), [])), 4), 'playerR': round(wcorr(pl), 4),
                  'p_better': round(float((f(Q) > f(base)).mean()), 3), 'pairsBetter': int(sum(R.r2(Q[n]) > R.r2(base[n]) for n in R.TEAMPAIRS))}
        print('nodpm', k, res[k], flush=True)
    return res


def main():
    res = {'pairs': R.TEAMPAIRS, 'playerPairs': [R.PLPAIRS[0], R.PLPAIRS[-1]], 'sides': {}}
    rng = np.random.default_rng(0); pk = [rng.choice(R.TEAMPAIRS, len(R.TEAMPAIRS)) for _ in range(2000)]
    for sd, mm in M.items():
        Q, out = {}, {}
        bk, dk = mm[sd.upper() + '-BPM'], mm[sd.upper() + '-DPM']
        for m, k in mm.items():
            V = {n: field(n, k) for n in range(2011, 2026)}
            Q[m] = {n: team_rows(V[n], n, SIDE[sd]) for n in R.TEAMPAIRS}
            pr = lambda tk: wcorr(sum(([(V[n][pid], q[tk], q['mp']) for pid, q in R.S[n + 1]['p'].items()
                                        if q['mp'] >= 250 and pid in V[n] and q.get(tk) is not None] for n in R.PLPAIRS), []))
            b, d = pr(bk), pr(dk)
            out[m] = {'team': round(R.r2(sum(Q[m].values(), [])), 4), 'describe': round(R.r2(sum((describe(V[n], n, SIDE[sd]) for n in R.TEAMPAIRS), [])), 4), 'bpm': round(b, 4), 'dpm': round(d, 4), 'avg': round((b + d) / 2, 4), 'self': round(pr(k), 4),
                      'teamPair': {n: round(R.r2(Q[m][n]), 3) for n in R.TEAMPAIRS}, 'n': sum(len(Q[m][n]) for n in R.TEAMPAIRS)}
            print(sd, m, {k_: v for k_, v in out[m].items() if k_ != 'teamPair'}, flush=True)
        f = lambda q: np.array([R.r2(sum((q[n] for n in p), [])) for p in pk])
        lead = next(iter(mm)); a = f(Q[lead])
        res['sides'][sd] = {'metrics': out, 'vs': {m: {'p_better': round(float((a > f(Q[m])).mean()), 3),
                                                       'pairsBetter': int(sum(R.r2(Q[lead][n]) > R.r2(Q[m][n]) for n in R.TEAMPAIRS))} for m in mm if m != lead}}
        print(sd, res['sides'][sd]['vs'])
    res['nodpm'] = nodpm(pk)
    json.dump(res, open(os.path.join(ROOT, 'data', 'nba_side_research.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
