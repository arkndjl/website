#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NBA D-ARKPM round 4 (Nov 30 2026): minutes a game on the defensive side.

Round 3 found that a player's own defensive on-off did nothing for D-ARKPM while his offensive on-off and the overall
on-off did, which reads as role and not as measurement: the box blend and the even team adjustment give the regulars
too little of the team's defense. The plain version is minutes a game: D-ARKPM = box blend + b x z(minutes a game) x
mp / (mp + 250), then the team adjustment. b is picked on the other eight pairs. Same test and gate as round2.py, and
the net test is ARKPM (O-ARKPM + the new D-ARKPM) against next season's team net rating.
python3 scripts/research/dxpm_nov30/round4.py -> round4.json"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ['SIDE'] = 'd'
import round2 as R2
R = R2.R
BET = (0, .2, .4, .5, .6, .7, .8, 1.0, 1.3)


def role(n, k=250):
    ids = list(R2.base(n)); P = R.S[n]['p']; mp = np.array([P[i]['mp'] for i in ids], float)
    x = np.array([P[i]['mp'] / max(P[i].get('g') or 1, 1) for i in ids]); mu = np.average(x, weights=mp); sd = np.sqrt(np.average((x - mu) ** 2, weights=mp))
    return dict(zip(ids, ((x - mu) / sd * mp / (mp + k)).tolist()))


def wcorr(rw):
    a = np.array(rw); w = a[:, 2]; x = a[:, 0] - np.average(a[:, 0], weights=w); y = a[:, 1] - np.average(a[:, 1], weights=w)
    return float((w * x * y).sum() / np.sqrt((w * x * x).sum() * (w * y * y).sum()))


def main():
    rng = np.random.default_rng(0); pk = [rng.choice(R.TEAMPAIRS, len(R.TEAMPAIRS)) for _ in range(2000)]
    YS = [n for n in range(2011, 2026)]
    B0 = {n: R2.base(n) for n in YS}; Z = {n: role(n) for n in YS}
    V = {b: {n: R2.adjust({i: v + b * Z[n][i] for i, v in B0[n].items()}, n) for n in YS} for b in BET}
    G = {b: {n: R2.rows(V[b][n], n) for n in R.TEAMPAIRS} for b in BET}; LIVE = G[0]
    Q, picks = {}, {}
    for h in R.TEAMPAIRS:
        best = max(BET, key=lambda b: R.r2(sum((G[b][n] for n in R.TEAMPAIRS if n != h), []))); picks[h] = best; Q[h] = G[best][h]
    full = max(BET, key=lambda b: R.r2(sum(G[b].values(), [])))
    res = {'pairs': R.TEAMPAIRS, 'd': {**R2.verdict(Q, LIVE, pk), 'picks': picks, 'ship': full, 'grid': {str(b): round(R.r2(sum(G[b].values(), [])), 4) for b in BET}}}
    res['fixed'] = {str(b): R2.verdict(G[b], LIVE, pk) for b in (.4, .8)}
    print('d', res['d'], res['fixed'], flush=True)
    # ARKPM: O-ARKPM as on the site + the new D-ARKPM, against next season's team net rating (R.team_rows)
    def net(b, n): return {i: v + R.S[n]['p'][i]['toxpm'] for i, v in V[b][n].items() if R.S[n]['p'][i].get('toxpm') is not None}
    N0 = {n: R.team_rows(net(0, n), n) for n in R.TEAMPAIRS}; N1 = {n: R.team_rows(net(picks[n], n), n) for n in R.TEAMPAIRS}
    res['net'] = R2.verdict(N1, N0, pk); res['netFixed'] = {str(b): R2.verdict({n: R.team_rows(net(b, n), n) for n in R.TEAMPAIRS}, N0, pk) for b in (.4, .8)}; print(res['netFixed']); print('net', res['net'], flush=True)
    # player: this season's D-ARKPM against next season's public halves (250+ minutes)
    def pl(b, tk): return wcorr(sum(([(V[b][n][pid], q[tk], q['mp']) for pid, q in R.S[n + 1]['p'].items() if q['mp'] >= 250 and pid in V[b][n] and q.get(tk) is not None] for n in R.PLPAIRS), []))
    res['player'] = {str(b): {'bpm': round(pl(b, 'dbpm'), 4), 'dpm': round(pl(b, 'ddpm'), 4)} for b in (0, .4, full)}; print(res['player'])
    res['shipped'] = {'b': 0.4, 'd': res['fixed']['0.4'], 'net': res['netFixed']['0.4'],
                      'picked': {'lo': min(picks.values()), 'hi': max(picks.values()), 'team': res['fixed']['0.8']['team']}}     # what nba_xpm.py ROLE_B ships
    json.dump(res, open(os.path.join(HERE, 'round4.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
