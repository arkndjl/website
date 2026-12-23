#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md M4: what the closing lines say about each player (scripts/nba_mktval.py) as a term on pARKPM.
Needs the box history nba_games.py reads (scripts/.cache). python3 scripts/research/flagship_dec23/nba_close.py -> nba_close.json"""
import json, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..')); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nba_games as N                                                                       # noqa: E402
import nba_games_fit as NF                                                                  # noqa: E402
import nba_pxpm_research as R                                                               # noqa: E402
import nba_xpm as X                                                                         # noqa: E402
TMP = os.path.join(ROOT, 'scripts', '.cache', 'nba', 'flagship_mv.pkl')


def states():
    """season -> {player name key: his deviation from the opening value after the last regular-season game}"""
    if os.path.exists(TMP): return pickle.load(open(TMP, 'rb'))
    games, names = N.load_hist(); games = [g for g in games if g['S'] <= 2026]; inj = NF.load_inj()
    prm = dict(json.load(open(N.FIT))['params'], mv={}); prm.pop('mvt', None)
    P, _, PT = NF.measure_P(games, names, inj, {k: v for k, v in prm.items() if k not in ('b2b', 'mv')})
    m = N.Model(names, PT, inj=inj, **prm); out = {}; last = {}
    for g in games:
        if g['t'] == 2: last[g['S']] = g['id']
    for g in games:
        m.feats(g); m.update(g)
        if g['id'] == last.get(g['S']):
            m.mv.flush(); out[g['S']] = {X.norm(names[p]): float(m.mv.mu[i]) for p, i in m.mv.pi.items() if p in names}; print(g['S'], len(out[g['S']]), flush=True)
    pickle.dump(out, open(TMP, 'wb')); return out


def main():
    MV = states(); PP = [n for n in range(2013, 2026) if n in MV]; TP = [n for n in R.TEAMPAIRS if n in PP]
    dev = {n: {p: MV[n].get(X.norm(r['n']), 0.) for p, r in R.S[n]['p'].items()} for n in PP}; live = {n: R.field(n, 'sxpm') for n in PP}
    GS = (.25, .5, 1, 1.5, 2); val = lambda n, k: {p: v + k * dev[n][p] for p, v in live[n].items()}
    T = {k: {n: R.team_rows(val(n, k), n) for n in TP} for k in (0,) + GS}; pool = lambda Q, k: R.r2(sum((Q[n] for n in k), []))
    pick = {n: max(GS, key=lambda k: pool(T[k], [m for m in TP if m != n])) for n in TP}; C = {n: T[pick[n]][n] for n in TP}
    rng = np.random.default_rng(0); bk = [rng.choice(TP, len(TP)) for _ in range(2000)]
    k0 = max(GS, key=lambda k: pool(T[k], TP)); a, c = ({n: R.rmse(R.pl_rows(val(n, k), n)) for n in PP} for k in (0, k0)); d = np.array([c[n] - a[n] for n in PP])
    res = {'sd of the states': {n: round(float(np.std([x for x in dev[n].values() if x])), 2) for n in PP}, 'team': [round(pool(T[0], TP), 4), round(pool(C, TP), 4)],
           'p': round(float(np.mean([pool(C, k) > pool(T[0], k) for k in bk])), 3), 'pairsWon': int(sum(R.r2(C[n]) > R.r2(T[0][n]) for n in TP)), 'pairs': len(TP),
           'picks': pick, 'grid': {k: round(pool(T[k], TP), 4) for k in T}, 'playerT': round(float(d.mean() / (d.std(ddof=1) / len(d) ** .5)), 2)}
    n = 2026; res['top 2025-26'] = sorted(((round(v, 2), k) for k, v in MV[n].items()), reverse=True)[:8] if n in MV else None
    print(res); json.dump(res, open(os.path.join(HERE, 'nba_close.json'), 'w'), indent=1)


if __name__ == '__main__': sys.argv = sys.argv[:1]; main()
