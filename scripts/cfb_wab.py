#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""WAB (wins above bubble) for every FBS team, this season's results only -> data/cfb_wab.json.

    python3 scripts/cfb_wab.py           # from static/data/teams/cfb.json (the team files' schedules), nothing fetched
    python3 scripts/cfb_wab.py --test

The descriptive team number beside the ARK Ranking (which is predictive): what a team's record is worth against its
schedule. For every finished game, 1 for a win or 0 for a loss, minus the chance a bubble team wins that game
(the 12th-best FBS team by this season's rating; normal, sd 15, 2.5 points of home field), added up over the season.
The rating is season only: a ridge SRS on this season's margins (capped at 35, FCS opponents rated by their games on
file), no preseason prior, no carry from last season.

Held out (scripts/research/arkmetrics_dec17/cfb/resume.py, CFP releases 2017-25, one-input Plackett-Luce models fit
2017-21, the final release of 2022-25): this form reads the committee's ranking better than losses, wins and losses,
win %, the game model's rating and the SRS alone (log likelihood a release -55.2 against -70.9 for the SRS, 4 of 4
seasons), and better than WAB on the game model's rating (-60.5). scripts/cfb_cfp.py keeps its own WAB input.
Stdlib only; cfb-board.yml reruns it after the team files."""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'static', 'data', 'teams', 'cfb.json')
OUT = os.path.join(ROOT, 'data', 'cfb_wab.json')
CAP, RIDGE, GSD, HFA, BUBBLE = 35.0, 2.0, 15.0, 2.5, 12


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def solve(A, b):
    n = len(b)
    M = [r[:] + [b[i]] for i, r in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        for r in range(c + 1, n):
            f = M[r][c] / M[c][c]
            if f:
                for k in range(c, n + 1):
                    M[r][k] -= f * M[c][k]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (M[r][n] - sum(M[r][k] * x[k] for k in range(r + 1, n))) / M[r][r]
    return x


def games_of(teams):
    """finished games once each: (home, away, home points, away points, neutral) from the FBS teams' schedules"""
    seen, out = set(), []
    for t, d in teams.items():
        for g in d.get('sch') or []:
            day, opp, site, pf, pa = g[0], str(g[1]), g[2], g[3], g[4]
            if pf is None or pa is None:
                continue
            h, a, hp, ap = (t, opp, pf, pa) if site != '@' else (opp, t, pa, pf)
            if site == 'n' and opp in teams and opp < t:      # a neutral game is listed by both: one orientation
                h, a, hp, ap = opp, t, pa, pf
            k = (day, h, a)
            if k in seen:
                continue
            seen.add(k)
            out.append((h, a, hp, ap, site == 'n'))
    return out


def srs(games, fbs):
    ids = sorted({g[0] for g in games} | {g[1] for g in games})
    ix = {t: i for i, t in enumerate(ids)}
    n = len(ids)
    A = [[0.0] * (n + 1) for _ in range(n + 1)]
    b = [0.0] * (n + 1)
    for h, a, hp, ap, neu in games:
        m = max(-CAP, min(CAP, hp - ap))
        z = ((ix[h], 1.0), (ix[a], -1.0)) + (() if neu else ((n, 1.0),))
        for i, zi in z:
            b[i] += zi * m
            for j, zj in z:
                A[i][j] += zi * zj
    for i in range(n):
        A[i][i] += RIDGE
    A[n][n] += 1e-6
    x = solve(A, b)
    mu = sum(x[ix[t]] for t in ids if t in fbs) / max(1, sum(1 for t in ids if t in fbs))
    return {t: x[ix[t]] - mu for t in ids}


def fbs_ids(teams):
    """the FBS teams: the ARK Ranking's rows (the team files also hold FCS schools); every team when that file is missing"""
    try:
        ids = {str(t['tid']) for t in json.load(open(os.path.join(ROOT, 'data', 'cfb_rank.json')))['teams']} & set(teams)
    except (OSError, ValueError, KeyError):
        ids = set()
    return ids if len(ids) >= 100 else set(teams)


def wab(teams, fbs=None):
    fbs = set(fbs or teams)
    G = games_of(teams)
    if len(G) < 60:                      # the first two weeks: too few games link the teams for a rating
        return {}, None
    R = srs(G, fbs)
    top = sorted((R.get(t, 0.0) for t in fbs), reverse=True)
    bub = top[BUBBLE - 1]
    out = {t: [0.0, 0, 0] for t in fbs}
    for h, a, hp, ap, neu in G:
        hw = 1.0 if hp > ap else 0.0
        site = 0.0 if neu else HFA
        for t, o, won, s in ((h, a, hw, site), (a, h, 1 - hw, -site)):
            if t in out:
                out[t][0] += won - phi((bub - R.get(o, 0.0) + s) / GSD)
                out[t][1 if won else 2] += 1
    return out, bub


def main():
    T = json.load(open(SRC))
    W, bub = wab(T['teams'], fbs_ids(T['teams']))
    rows = {t: {'wab': round(v[0], 2), 'w': v[1], 'l': v[2]} for t, v in W.items()}
    for i, t in enumerate(sorted(rows, key=lambda t: -rows[t]['wab'])):
        rows[t]['rk'] = i + 1
    out = {'asof': T.get('asof'), 'form': 'season-only SRS, bubble = 12th-best FBS team, sd 15, home 2.5',
           'bubble': None if bub is None else round(bub, 1), 'teams': rows}
    with open(OUT, 'w') as fh:
        json.dump(out, fh, separators=(',', ':'), allow_nan=False)
    print(f'cfb_wab: {len(rows)} teams, bubble rating {out["bubble"]}')


def _test():
    # four teams, a round robin at neutral sites: the unbeaten team leads, the winless team trails, a win over a better
    # team is worth more than a win over a worse one, and the sum of won - expected is the same game by game
    T = {t: {'sch': []} for t in 'abcd'}
    res = [('a', 'b', 30, 10), ('a', 'c', 28, 14), ('a', 'd', 40, 0), ('b', 'c', 21, 20), ('b', 'd', 35, 7), ('c', 'd', 24, 10)]
    for i, (h, a, hp, ap) in enumerate(res * 12):        # repeated so the 60-game floor is met
        T[h]['sch'].append(['d%d' % i, a, 'n', hp, ap])
        T[a]['sch'].append(['d%d' % i, h, 'n', ap, hp])
    global BUBBLE
    old, BUBBLE = BUBBLE, 2
    try:
        W, bub = wab(T)
    finally:
        BUBBLE = old
    assert W['a'][0] > W['b'][0] > W['c'][0] > W['d'][0], W
    assert W['a'][1] == 36 and W['d'][2] == 36, W
    g = games_of({'x': {'sch': [['2026-09-05', 'y', 'v', 10, 7], ['2026-09-12', 'z', '@', 3, 9], ['2026-09-19', 'q', 'v', None, None]]},
                  'y': {'sch': [['2026-09-05', 'x', '@', 7, 10]]}})
    assert sorted(g) == [('x', 'y', 10, 7, False), ('z', 'x', 9, 3, False)], g
    assert wab({'x': {'sch': []}}) == ({}, None)
    print('cfb_wab: tests pass')


if __name__ == '__main__':
    _test() if '--test' in sys.argv else main()
