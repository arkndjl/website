# Copyright (c) 2025-2027 Noah Dengler. All rights reserved. See LICENSE.
"""Q1 and Q2 of prereg.md: python3 mq.py tune | held -> results.json. Needs the injury cache nfl_games.injury_history writes."""
import itertools
import json
import math
import os
import sys

for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import nfl_games as N   # noqa: E402

FEATS = [f for f in N.FEATS if f != 'mv']      # the model as it stood before mv
OUT = os.path.join(HERE, 'results.json')
LAST = 2025


def filt(G, share, sq, qu, su, keep, rm=1.0, hca=1.8, qq=.02):
    """G: [(season, h, a, qh, qa, line, neutral, base)] in kickoff order -> the filter's margin before each line"""
    T = {t: i for i, t in enumerate(sorted({x for g in G for x in g[1:3]}))}
    Q, n = {}, len(T)
    size = n + len({x for g in G for x in g[3:5]})
    mu, P = np.zeros(size), np.zeros((size, size))
    P[range(size), range(size)] = sq ** 2
    season, out = None, []
    for s, h, a, qh, qa, line, neu, base in G:
        if s != season:
            season = s
            i = np.arange(n)
            mu[i] *= keep; P[i, :] *= keep; P[:, i] *= keep
            P[i, i] += (1 - keep ** 2) * su ** 2 if len(out) else su ** 2 - P[i, i]
        for q in (qh, qa):
            Q.setdefault(q, n + len(Q))
        ix = np.array([T[h], T[a], Q[qh], Q[qa]]); w = np.array([1., -1., 1., -1.])
        P[ix[:2], ix[:2]] += qu; P[ix[2:], ix[2:]] += qq
        m = share * base + float(w @ mu[ix])
        out.append(m)
        if line is not None:
            PH = P[:, ix] @ w
            V = float(w @ PH[ix]) + rm
            mu += PH * ((line - m - (0 if neu else hca)) / V)
            P -= np.outer(PH, PH / V)
    return np.array(out)


def load():
    F = json.load(open(N.FIT))
    games, box, qbs = N.load(LAST)
    N.index_qbs(qbs, games); N.load_qb_teams(LAST)
    inj = N.injury_history(games, range(N.INJ_FIRST, LAST + 1))
    _, data = N.walk(games, box, qbs, {k: v for k, v in F['params'].items() if k != 'mv'})
    D = []
    for g, x, _ in data:
        r = inj.get(g['game_id'])
        if r:
            x['inj'] = (r[2] + r[3]) - (r[0] + r[1]); x['ir'] = r[5] - r[4]
        if g['home_score'] not in ('', 'NA'):
            D.append((g, x))
    G = [(int(g['season']), N.team(g['home_team']), N.team(g['away_team']), g['home_qb_id'], g['away_qb_id'], N.num(g['spread_line'], None),
          g['location'] == 'Neutral', x['qb']) for g, x in D]
    return F, D, G


def pred(D, S, y, feats, last, extra=None):
    X = np.array([[x[f] for f in feats] for _, x in D])
    if extra is not None:
        X = np.column_stack([X, extra])
    p = np.full(len(y), np.nan)
    for s in range(2015, last + 1):
        tr = (S >= 2012) & (S < s)
        p[S == s] = X[S == s] @ np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]
    return p


def tc(d, day):
    _, inv = np.unique(day, return_inverse=True)
    s, c = np.bincount(inv, d), np.bincount(inv)
    m = d.mean(); r = s - m * c; k = len(c)
    return float(m / (math.sqrt((r ** 2).sum() * k / (k - 1)) / len(d)))


def main(mode):
    F, D, G = load()
    S = np.array([g[0] for g in G]); y = np.array([N.num(g['result']) for g, _ in D])
    line = np.array([np.nan if g[5] is None else g[5] for g in G])
    wk = np.array([int(g['season']) * 100 + int(g['week']) for g, _ in D])
    res = json.load(open(OUT)) if os.path.exists(OUT) else {}
    last = 2020 if mode == 'tune' else LAST
    k = (S >= 2015) & (S <= 2020) if mode == 'tune' else S >= 2021
    p0 = pred(D, S, y, FEATS, last)
    e = lambda p: np.abs(p - y)[k]

    def block(p):
        d = e(p) - e(p0); q = (p - y)[k] ** 2 - (p0 - y)[k] ** 2
        c = k & ~np.isnan(line)
        return {'games': int(k.sum()), 'mae': round(e(p0).mean(), 4), 'maeNew': round(e(p).mean(), 4), 't': round(tc(d, wk[k]), 2),
                'dMse': round(q.mean(), 3), 'tMse': round(tc(q, wk[k]), 2), 'close': round(np.abs(line - y)[c].mean(), 4),
                'toClose': [round(float(np.sqrt(np.mean((z - line)[c] ** 2))), 3) for z in (p0, p)]}
    no = [f for f in FEATS if f != 'mkt']
    if mode == 'tune':
        rows = []
        for share, sq, qu, su, keep in itertools.product((0, .4), (2, 3.5), (0, .1, .3), (2, 3), (.5, .7)):
            m = filt(G, share, sq, qu, su, keep)
            for arm, fs in (('beside', FEATS), ('instead', no)):
                rows.append((e(pred(D, S, y, fs, last, m)).mean(), arm, [share, sq, qu, su, keep]))
        rows.sort(key=lambda r: r[0])
        for r in rows[:6]:
            print(r)
        _, arm, p = rows[0]
        res['form'] = {'arm': arm, 'p': p}
        res['tune'] = block(pred(D, S, y, FEATS if arm == 'beside' else no, last, filt(G, *p)))
        res['tune']['forms'] = len(rows)
    else:
        f = res['form']
        res['held'] = block(pred(D, S, y, FEATS if f['arm'] == 'beside' else no, last, filt(G, *f['p'])))
    # Q2
    po = np.array([g['game_type'] != 'REG' for g, _ in D]) & ~np.isnan(p0)
    if mode == 'tune':
        z = po & k
        res['po'] = {'c': round(float(p0[z] @ y[z] / (p0[z] @ p0[z])), 3), 'cClose': round(float(p0[z] @ line[z] / (p0[z] @ p0[z])), 3), 'tuneGames': int(z.sum())}
    else:
        z = po & k & (y != 0); c = res['po']['c']
        ll = lambda p: np.array([-math.log(min(1 - 1e-6, max(1e-6, N.phi((v if r > 0 else -v) / F['sd'])))) for v, r in zip(p[z], y[z])])
        a, b = ll(p0), ll(c * p0)
        res['po'].update(heldGames=int(z.sum()), ll=round(a.mean(), 4), llNew=round(b.mean(), 4), llClose=round(ll(line).mean(), 4),
                         t=round(float((b - a).mean() / ((b - a).std(ddof=1) / math.sqrt(len(a)))), 2),
                         cHeld=round(float(p0[z] @ y[z] / (p0[z] @ p0[z])), 3), cCloseHeld=round(float(p0[z] @ line[z] / (p0[z] @ p0[z])), 3))
    json.dump(res, open(OUT, 'w'), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
