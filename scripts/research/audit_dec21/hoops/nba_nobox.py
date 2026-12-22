# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NBA game model: weights fit with and without the games whose lineups have no box score behind them (prereg.md,
test 2). Every Bulls and Pelicans game from 2012-13 to 2017-18 has no player lines in the committed history.

    python3 scripts/research/audit_dec21/hoops/nba_nobox.py     # -> nba_nobox.json
"""
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nba_games as N  # noqa: E402
import nba_games_fit as NF  # noqa: E402

LAST = 2026                       # 2025-26: the last season read


def nobox_seasons(games):
    """(season, team) with player lines in under half of its regular-season games"""
    n, ok = defaultdict(int), defaultdict(int)
    for g in games:
        if g['t'] != 2:
            continue
        for t in (g['h'], g['a']):
            n[(g['S'], t)] += 1
            ok[(g['S'], t)] += bool((g.get('pl') or {}).get(t))
    return {k for k in n if ok[k] < 0.5 * n[k]}


def wf(Xm, y, S, keep):
    pred = np.full(len(y), np.nan)
    for s in range(N.SCORE_FROM, int(S.max()) + 1):
        tr, te = (S < s) & keep, S == s
        if te.any():
            pred[te] = Xm[te] @ np.linalg.lstsq(Xm[tr], y[tr], rcond=None)[0]
    return pred


def tday(e0, e1, days, k):
    by = defaultdict(list)
    for d, a, b in zip(days[k], e0[k], e1[k]):
        by[d].append(b - a)
    v = np.array([np.mean(x) for x in by.values()])
    return round(float(v.mean() / (v.std(ddof=1) / math.sqrt(len(v)))), 2)


def main():
    F = json.load(open(N.FIT))
    games, names = N.load_hist()
    games = [g for g in games if g['S'] <= LAST]
    inj = NF.load_inj()
    P, _, PT = NF.measure_P(games, names, inj, {k: v for k, v in F['params'].items() if k != 'b2b'})
    D, X, TX, y, ty, S, line, tline = NF.design(games, names, PT, F['params'], inj, F['feats'])
    bad_ts = nobox_seasons(games)
    bad = np.array([(g['S'], g['h']) in bad_ts or (g['S'], g['a']) in bad_ts for g, _, _ in D])
    days = np.array([g['tip'][:10] for g, _, _ in D])
    Xm = NF.mat(X, F['feats'])
    keep = np.ones(len(y), bool)
    p0, p1 = wf(Xm, y, S, keep), wf(Xm, y, S, ~bad)
    TXa = NF.absm(TX, Xm, y, S)
    t0, t1 = wf(TXa, ty, S, keep), wf(TXa, ty, S, ~bad)
    sd = F['sd']
    win = (y > 0).astype(float)

    def ll(p):
        q = np.clip(np.array([N.phi(m / sd) if not np.isnan(m) else .5 for m in p]), 1e-6, 1 - 1e-6)
        return -(win * np.log(q) + (1 - win) * np.log(1 - q))
    out = {'noBoxTeamSeasons': sorted(f'{s} {t}' for s, t in bad_ts), 'rows': int(len(y)), 'noBoxRows': int(bad.sum()),
           'linSd': {'noBox': round(float(X['lin'][bad].std()), 2), 'sameSeasons': round(float(X['lin'][~bad & (S <= 2018)].std()), 2),
                     'later': round(float(X['lin'][S >= 2019].std()), 2)}}
    b_all = np.linalg.lstsq(Xm[S >= N.FIRST + 1], y[S >= N.FIRST + 1], rcond=None)[0]
    b_cln = np.linalg.lstsq(Xm[~bad], y[~bad], rcond=None)[0]
    out['coef'] = {'all': dict(zip(F['feats'], np.round(b_all, 4).tolist())), 'withBox': dict(zip(F['feats'], np.round(b_cln, 4).tolist()))}
    for name, k in (('tune', ~bad & (S >= N.SCORE_FROM) & (S < N.HOLD_FROM)), ('held', ~bad & (S >= N.HOLD_FROM)),
                    ('tune2019_21', (S >= 2019) & (S < N.HOLD_FROM))):
        e0, e1 = np.abs(p0 - y), np.abs(p1 - y)
        f0, f1 = np.abs(t0 - ty), np.abs(t1 - ty)
        l0, l1 = ll(p0), ll(p1)
        kl = k & ~np.isnan(line)
        out[name] = {'games': int(k.sum()),
                     'margin': {'mae': round(float(e0[k].mean()), 4), 'maeNew': round(float(e1[k].mean()), 4), 't': tday(e0, e1, days, k),
                                'll': round(float(l0[k].mean()), 5), 'llNew': round(float(l1[k].mean()), 5), 'tLl': tday(l0, l1, days, k),
                                'maeLine': round(float(np.abs(line - y)[kl].mean()), 4),
                                'lined': {'mae': round(float(e0[kl].mean()), 4), 'maeNew': round(float(e1[kl].mean()), 4)}},
                     'total': {'mae': round(float(f0[k].mean()), 4), 'maeNew': round(float(f1[k].mean()), 4), 't': tday(f0, f1, days, k)}}
    out['bySeason'] = {int(s): {'mae': round(float(np.abs(p0 - y)[~bad & (S == s)].mean()), 4), 'maeNew': round(float(np.abs(p1 - y)[~bad & (S == s)].mean()), 4)}
                       for s in range(N.SCORE_FROM, LAST + 1)}
    json.dump(out, open(os.path.join(HERE, 'nba_nobox.json'), 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
