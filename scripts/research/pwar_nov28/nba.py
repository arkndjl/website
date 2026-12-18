#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NBA pARKPM round 2 (Nov 28 2026, the cross-sport pass of scripts/research/pwar_nov28/nhl.py). Rows, target and folds as
scripts/nba_pxpm_research.py: next-season ARKPM, players with 250+ MP next season weighted by those minutes, 2011-25 pairs,
each held-out season scored with parameters picked on the others; paired per-season t on RMSE against the shipped pARKPM
(k 200, w 1 / .35 / .1, aging 1.0, role mean -1 / 2). Candidates:
    side    a shrink k for each side (offense ko, defense kd) instead of one (regression by component)
    posage  + an age hinge at 27 by position (G / F / C) on next season's age, fit on the training seasons' residuals
python3 scripts/research/pwar_nov28/nba.py -> research/pwar_round2.json 'nba'"""
import itertools, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.argv = sys.argv[:1]
import nba_pxpm_research as B
import nba_xpm as X

SHIP = (200, .35, .1, 1.0, -1, 2)


def proj2(n, ko, kd, w1=.35, w2=.1, age=1.0, a0=-1, b0=2):
    if n not in B.AR: B.AR[n] = B.arrays(n)
    A = B.AR[n]; v = age * A['cv']
    for side, key, sh, k in (('o', 'oxpm', .75, ko), ('d', 'dxpm', .25, kd)):
        a, b = X.SHRINK_MU[side]; mu = a + a0 * sh + b0 * b * A['lm']
        num, den = k * mu, k + 0 * mu
        for j, w in ((0, 1.0), (1, w1), (2, w2)):
            if w: num = num + w * A[f'm{j}'] * A[f'{key}{j}']; den = den + w * A[f'm{j}']
        v = v + num / den
    return dict(zip(A['ids'], v.tolist()))


def pos(p):
    q = (p.get('pos') or '').split('-')[0]
    return 'C' if q == 'C' else 'G' if q in ('PG', 'SG', 'G') else 'F'


def posage_fit(train, base):
    X_, Y, W, G = [], [], [], []
    for n in train:
        vals = base[n]; nx = B.S[n + 1]['p']
        for pid, q in nx.items():
            if q['mp'] < 250 or pid not in vals: continue
            p = B.S[n]['p'][pid]
            if not p.get('age'): continue
            a = p['age'] + 1; g = pos(p)
            X_.append([max(0, a - 27) * (g == 'G'), max(0, 27 - a) * (g == 'G'), max(0, a - 27) * (g == 'F'), max(0, 27 - a) * (g == 'F'),
                       max(0, a - 27) * (g == 'C'), max(0, 27 - a) * (g == 'C')]); Y.append(q['xpm'] - vals[pid]); W.append(q['mp'])
    x, y, w = np.array(X_, float), np.array(Y), np.sqrt(np.array(W, float))
    return np.linalg.lstsq(x * w[:, None], y * w, rcond=None)[0]


def with_posage(n, vals, c):
    out = {}
    for pid, v in vals.items():
        p = B.S[n]['p'][pid]
        if not p.get('age'): out[pid] = v; continue
        a = p['age'] + 1; g = pos(p)
        f = [max(0, a - 27) * (g == 'G'), max(0, 27 - a) * (g == 'G'), max(0, a - 27) * (g == 'F'), max(0, 27 - a) * (g == 'F'),
             max(0, a - 27) * (g == 'C'), max(0, 27 - a) * (g == 'C')]
        out[pid] = v + float(np.dot(c, f))
    return out


def main():
    P = B.PLPAIRS
    ship = {n: B.proj(n, *SHIP) for n in P}
    base = {n: B.pl_rows(ship[n], n) for n in P}
    grid = list(itertools.product((100, 150, 200, 300, 450), (100, 200, 300, 450, 600, 900)))
    L = {g: {n: B.pl_rows(proj2(n, *g), n) for n in P} for g in grid}
    side, posa, picks = {}, {}, {}
    for h in P:
        best = min(grid, key=lambda g: B.rmse(sum((L[g][n] for n in P if n != h), [])))
        picks[h] = list(best); side[h] = L[best][h]
        c = posage_fit([n for n in P if n != h], ship)
        posa[h] = B.pl_rows(with_posage(h, ship[h], c), h)
    out = {}
    for name, R in (('side', side), ('posage', posa)):
        a, b = B.season_rmse(R), B.season_rmse(base)
        d = np.array([a[n] - b[n] for n in P])
        out[name] = {'rmse': round(B.rmse(sum(R.values(), [])), 4), 'base': round(B.rmse(sum(base.values(), [])), 4),
                     't': round(float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))), 2) if d.std() > 0 else 0.0, 'won': int((d < 0).sum()), 'of': len(d)}
        out[name]['pass'] = bool(out[name]['t'] <= -2 and out[name]['won'] * 2 > len(d))
    out['side']['picks'] = picks
    out['side']['full'] = list(min(grid, key=lambda g: B.rmse(sum(L[g].values(), []))))
    out['posage']['c'] = [round(float(x), 4) for x in posage_fit(P, ship)]
    print(json.dumps(out))
    fn = os.path.join(ROOT, 'research', 'pwar_round2.json'); A = json.load(open(fn)) if os.path.exists(fn) else {}
    A['nba'] = out; json.dump(A, open(fn, 'w'), indent=1)


if __name__ == '__main__':
    main()
