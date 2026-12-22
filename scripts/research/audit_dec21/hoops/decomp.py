# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Where a game model's margin trails the close: the walk-forward margin's absolute error less the close's, on lined
games, cut by what was known before the game and by how far the two sat apart. Description only, nothing is chosen on it.

    python3 decomp.py nba tune|held [--off]     # the shipped fit; --off: the market player filter (mv) out
    python3 decomp.py cbb tune|held             # rows of filters.py cbb (no availability terms)
"""
import json
import os
import pickle
import sys
from collections import defaultdict
from datetime import datetime

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'scripts'), HERE]
from filters import TMP, tday  # noqa: E402

LAST = 2026
OUT = os.path.join(HERE, 'decomp.json')


def nba(per):
    import nba_games as N
    import nba_games_fit as NF
    f = os.path.join(TMP, 'decomp_nba.pkl')
    F = json.load(open(N.FIT))
    if os.path.exists(f):
        R = pickle.load(open(f, 'rb'))
    else:
        games, names = N.load_hist()
        games = [g for g in games if g['S'] <= LAST]
        inj = NF.load_inj()
        PT = NF.measure_P(games, names, inj, F['params'])[2]
        R = [({k: g.get(k) for k in ('S', 'L', 'hs', 'as', 'h', 'a', 't', 'tip')}, x) for g, x, _ in N.walk(games, names, PT, F['params'], inj=inj)[1]
             if g.get('fin') and g['S'] >= N.FIRST + 1]
        os.makedirs(TMP, exist_ok=True); pickle.dump(R, open(f, 'wb'))
    feats = [k for k in F['feats'] if not ('--off' in sys.argv and k == 'mv')]
    y = np.array([g['hs'] - g['as'] for g, _ in R], float); S = np.array([g['S'] for g, _ in R])
    m = NF.wf(np.array([[x[k] for k in feats] for _, x in R]), y, S)
    L = np.array([np.nan if g['L'] is None else g['L'] for g, _ in R], float)
    day = [N.gday(N.tipdt(g)).toordinal() for g, _ in R]
    cuts = {'report news, lineup points': (np.abs([x['linst'] for _, x in R]), [.3, 1, 2.5, 5]), 'playoffs': (np.array([g['t'] == 3 for g, _ in R]) * 1., [.5])}
    return m, y, L, S, day, [g['h'] for g, _ in R], [g['a'] for g, _ in R], cuts, [5, 12, 25, 40, 60], (N.SCORE_FROM, N.HOLD_FROM - 1) if per == 'tune' else (N.HOLD_FROM, LAST)


def cbb(per):
    import cbb_games as C
    F = json.load(open(C.FIT)); rows = pickle.load(open(os.path.join(TMP, 'cbb.pkl'), 'rb'))
    D, X, y, _, _, S, L, _, d1 = C.matrices(rows, [f for f in F['feats'] if f not in ('inj', 'pinj')])
    m = C.walk_pred(X, y, S, d1); m[~d1] = np.nan
    G = [g for g, _, _ in D]
    cuts = {'conference game': (np.array([bool(g.get('conf')) for g in G]) * 1., [.5]), 'neutral site': (np.array([bool(g['neutral']) for g in G]) * 1., [.5])}
    return (m, y, L, S, [datetime.strptime(C.et_date(g['date']), '%Y-%m-%d').toordinal() for g in G], [g['home'] for g in G], [g['away'] for g in G], cuts,
            [2, 5, 10, 18, 26], (C.SCORE0, C.TUNE_END) if per == 'tune' else (C.TUNE_END + 1, LAST))


def main():
    sp, per = sys.argv[1:3]
    m, y, L, S, day, H, A, cuts, ed, (lo, hi) = {'nba': nba, 'cbb': cbb}[sp](per)
    day = np.array(day); ok = (S >= lo) & (S <= hi) & ~np.isnan(m) & ~np.isnan(L)
    n, gp, first = defaultdict(int), [], {}
    for s, h, a, d in zip(S, H, A, day):
        gp.append(min(n[s, h], n[s, a])); n[s, h] += 1; n[s, a] += 1
        first[s] = min(first.get(s, d), d)
    cuts = {'games played, the side with fewer': (np.array(gp), ed), 'days since opening day': (day - np.array([first[s] for s in S]), [14, 30, 60, 90, 120]),
            '|line|': (np.abs(L), [3, 6, 10, 15]), '|model less close|': (np.abs(m - L), [1, 2, 3, 5]), 'season': (S, list(range(lo + 1, hi + 1))), **cuts}
    G = np.abs(y - m) - np.abs(y - L)
    # the pull of the close: slope of (result - model) on (close - model), 1 = all of the distance is real
    r = {'games': int(ok.sum()), 'model': round(float(np.abs(y - m)[ok].mean()), 3), 'close': round(float(np.abs(y - L)[ok].mean()), 3),
         'gap': round(float(G[ok].mean()), 3), 't': round(tday(G[ok], day[ok]), 1), 'slope': round(float(np.polyfit((L - m)[ok], (y - m)[ok], 1)[0]), 2), 'cuts': {}}
    for c, (v, e) in cuts.items():
        z = np.digitize(v, e); rows = []
        for j in range(len(e) + 1):
            k = ok & (z == j)
            if k.sum() >= 30:
                rows.append({'from': e[j - 1] if j else None, 'to': e[j] if j < len(e) else None, 'games': int(k.sum()), 'gap': round(float(G[k].mean()), 3),
                             't': round(tday(G[k], day[k]), 1), 'share': round(float(G[k].sum() / G[ok].sum()), 2)})
        r['cuts'][c] = rows
    d = json.load(open(OUT)) if os.path.exists(OUT) else {}
    d[f"{sp} {per}{' without mv' if '--off' in sys.argv else ''}"] = r
    json.dump(d, open(OUT, 'w'), indent=1)
    print(sp, per, {k: v for k, v in r.items() if k != 'cuts'})
    for c, rows in r['cuts'].items():
        print(' ', c, ' | '.join(f"{q['from']}-{q['to']}: n {q['games']} {q['gap']:+.3f} (t {q['t']}) {q['share']:.0%}" for q in rows))


if __name__ == '__main__':
    main()
