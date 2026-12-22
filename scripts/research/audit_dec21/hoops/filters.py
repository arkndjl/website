# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The three filters of the second round (prereg.md): NBA margin and total (nba_mktval.py), CBB market gap (MarketGap).

    python3 filters.py nba tune|held        # adds its block to filters.json
    python3 filters.py cbb tune|held        # needs scripts/.cache/cbb/bpi
"""
import json
import math
import os
import pickle
import sys
from datetime import datetime

for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
OUT = os.path.join(HERE, 'filters.json')
TMP = os.path.join(ROOT, 'scripts', '.cache', 'filters')
LAST = 2026                     # 2025-26: the last season read


def tday(d, day):
    """t of the mean of d by game, clustered by day"""
    _, inv = np.unique(day, return_inverse=True)
    s, c = np.bincount(inv, d), np.bincount(inv)
    m = d.mean(); r = s - m * c; G = len(c)
    return float(m / (math.sqrt((r ** 2).sum() * G / (G - 1)) / len(d)))


def score(p0, p1, y, line, day, sd=None):
    e0, e1 = np.abs(p0 - y), np.abs(p1 - y)
    out = {'games': int(len(y)), 'mae': round(float(e0.mean()), 4), 'maeNew': round(float(e1.mean()), 4), 't': round(tday(e1 - e0, day), 2),
           'mse': round(float((e0 ** 2).mean()), 3), 'mseNew': round(float((e1 ** 2).mean()), 3), 'tMse': round(tday(e1 ** 2 - e0 ** 2, day), 2)}
    k = ~np.isnan(line)
    out['lined'] = {'games': int(k.sum()), 'mae': round(float(e0[k].mean()), 4), 'maeNew': round(float(e1[k].mean()), 4),
                    't': round(tday((e1 - e0)[k], day[k]), 2), 'close': round(float(np.abs(line - y)[k].mean()), 4),
                    'rmseToClose': round(float(np.sqrt(np.mean((p0 - line)[k] ** 2))), 3), 'rmseToCloseNew': round(float(np.sqrt(np.mean((p1 - line)[k] ** 2))), 3)}
    if sd:
        q = lambda p: np.clip(np.array([0.5 * (1 + math.erf(v / sd / math.sqrt(2))) for v in p]), 1e-6, 1 - 1e-6)
        w = y > 0; k = y != 0
        l = [np.where(w, -np.log(q(p)), -np.log(1 - q(p)))[k] for p in (p0, p1)]
        out.update(ll=round(float(l[0].mean()), 5), llNew=round(float(l[1].mean()), 5), tLl=round(tday(l[1] - l[0], day[k]), 2))
    return out


def save(key, v):
    d = json.load(open(OUT)) if os.path.exists(OUT) else {}
    d.setdefault(key[0], {})[key[1]] = v
    json.dump(d, open(OUT, 'w'), indent=1)
    print(json.dumps(v, indent=1))


def nba_design(fixed):
    """the fit's design with the old rosters and play chances, or with the fixed ones and the filters"""
    import nba_games as N
    import nba_games_fit as NF
    import nba_mktval as V
    import nba_play
    f = os.path.join(TMP, f'nba_{int(fixed)}.pkl')
    if os.path.exists(f):
        return pickle.load(open(f, 'rb'))
    F = json.load(open(N.FIT))
    base = {k: v for k, v in F['params'].items() if k not in ('mv', 'mvt')}
    N.OPEN_MIN = 8 if fixed else 99
    games, names = N.load_hist()
    games = [g for g in games if g['S'] <= LAST]
    inj = NF.load_inj()
    P, _, PT = NF.measure_P(games, names, inj, {k: v for k, v in base.items() if k != 'b2b'})
    nba_play._FIT = json.load(open(os.path.join(HERE, 'nba_play_old.json' if not fixed else 'nba_play_new.json')))
    prm = {**base, 'mv': {}, 'mvt': {}} if fixed else base
    feats = [x for x in F['feats'] if x != 'mv']
    _, data = N.walk(games, names, PT, prm, inj=inj)
    D = [(g, x, tx) for g, x, tx in data if g.get('fin') and g['S'] >= N.FIRST + 1]
    r = {'X': np.array([[x[c] for c in feats] for _, x, _ in D]), 'TX': np.array([[tx[c] for c in N.TFEATS if c != 'mvt'] for _, _, tx in D]),
         'mv': np.array([x['mv'] for _, x, _ in D]), 'mvt': np.array([tx['mvt'] for _, _, tx in D]),
         'y': np.array([g['hs'] - g['as'] for g, _, _ in D], float), 'ty': np.array([g['hs'] + g['as'] for g, _, _ in D], float),
         'S': np.array([g['S'] for g, _, _ in D]), 'L': np.array([np.nan if g.get('L') is None else g['L'] for g, _, _ in D], float),
         'T': np.array([g.get('T') or np.nan for g, _, _ in D], float), 'day': np.array([N.gday(N.tipdt(g)).toordinal() for g, _, _ in D]),
         'id': [g['id'] for g, _, _ in D], 'P': P, 'sd': F['sd']}
    seen = {}
    n = []
    for g, _, _ in D:
        n.append(min(seen.get((g['S'], g['h']), 0), seen.get((g['S'], g['a']), 0)))
        for t in (g['h'], g['a']):
            seen[(g['S'], t)] = seen.get((g['S'], t), 0) + 1
    r['n'] = np.array(n)
    os.makedirs(TMP, exist_ok=True)
    pickle.dump(r, open(f, 'wb'))
    return r


def nba(per):
    import nba_games as N
    import nba_games_fit as NF
    a, b = nba_design(False), nba_design(True)
    assert a['id'] == b['id']
    S, y, ty = b['S'], b['y'], b['ty']
    old, fix = NF.wf(a['X'], y, S), NF.wf(b['X'], y, S)
    Xm = np.column_stack([b['X'], b['mv']])
    new = NF.wf(Xm, y, S)
    told = NF.wf(NF.absm(a['TX'], a['X'], y, S), ty, S)
    TXf = NF.absm(b['TX'], b['X'], y, S)
    tfix = NF.wf(TXf, ty, S)
    tnew = NF.wf(np.column_stack([TXf, b['mvt']]), ty, S)
    lo, hi = (N.SCORE_FROM, N.HOLD_FROM - 1) if per == 'tune' else (N.HOLD_FROM, LAST)
    k = (S >= lo) & (S <= hi)
    f = lambda q, p0, p1, yy, l, sd=None: score(p0[q], p1[q], yy[q], l[q], b['day'][q], sd)
    r = {'rosters': {**f(k, old, fix, y, b['L'], b['sd']), 'first3': f(k & (b['n'] < 3), old, fix, y, b['L']), 'first15': f(k & (b['n'] < 15), old, fix, y, b['L']),
                     'total': f(k, told, tfix, ty, b['T'])},
         'mv': {**f(k, fix, new, y, b['L'], b['sd']), 'last': f(k & (S >= 2025), fix, new, y, b['L']) if hi > 2025 else None,
                'from60': f(k & (b['n'] >= 60), fix, new, y, b['L']), 'bySeason': {int(s): f(k & (S == s), fix, new, y, b['L'])['lined'] for s in range(lo, hi + 1)}},
         'mvt': {**f(k, tfix, tnew, ty, b['T']), 'last': f(k & (S >= 2025), tfix, tnew, ty, b['T']) if hi > 2025 else None,
                 'bySeason': {int(s): f(k & (S == s), tfix, tnew, ty, b['T'])['lined'] for s in range(lo, hi + 1)}}}
    save(('nba', per), r)


def cbb(per):
    import cbb_games as C
    f = os.path.join(TMP, 'cbb.pkl')
    F = json.load(open(C.FIT))
    feats = [c for c in F['feats'] if c not in ('inj', 'pinj')]
    if os.path.exists(f):
        rows = pickle.load(open(f, 'rb'))
    else:
        C.bt_logs = lambda s: {}
        games, btname, d1s, tprior, avs = C.load_all()
        games = [g for g in games if g['season'] <= LAST]
        assert C.bpi_cover(games) > C.BPI_MIN_COVER
        rows = C.run_walk(F['params'], games, tprior, btname, d1s, avs)[1]
        os.makedirs(TMP, exist_ok=True); pickle.dump(rows, open(f, 'wb'))
    p = []
    for gapf in (False, {}):
        D, X, y, TX, ty, S, line, tline, d1 = C.matrices(rows, feats, gapf=(gapf if gapf is False else dict(C.GAP)))
        p.append(C.walk_pred(X, y, S, d1))
    day = np.array([datetime.strptime(C.et_date(g['date']), '%Y-%m-%d').toordinal() for g, _, _ in D])
    lo, hi = (C.SCORE0, C.TUNE_END) if per == 'tune' else (C.TUNE_END + 1, LAST)
    k = (S >= lo) & (S <= hi) & d1 & ~np.isnan(p[0])
    kl = k & ~np.isnan(line)
    f = lambda q: score(p[0][q], p[1][q], y[q], line[q], day[q], F['sd'])
    save(('cbb', per), {'lined': f(kl), 'all': f(k), 'last': f(kl & (S >= 2025)) if hi > 2025 else None,
                        'bySeason': {int(s): f(kl & (S == s))['lined'] for s in range(lo, hi + 1)}})


if __name__ == '__main__':
    {'nba': nba, 'cbb': cbb}[sys.argv[1]](sys.argv[2])
