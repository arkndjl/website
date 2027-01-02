# Copyright (c) 2025-2027 Noah Dengler. All rights reserved. See LICENSE.
"""python3 scripts/soccer_selftest.py: the soccer pieces that broke on a season turning over or on a second source, on
made-up rows, nothing fetched or written (build gate). Jan 2 2027: MLS's sprint season, the Nations League ties once
drawn, a league table before its first match, a FotMob player's earlier Understat id, the line-ups Understat never posted."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_standings as ST
import soccer_fm_gar as FG
import soccer_games as G
import soccer_intl as SI
import soccer_lineups as LU


def mls():
    """the sprint season seats 8 a conference, the full one 9, and each has one MLS Cup winner"""
    teams = [f't{i:02d}' for i in range(30)]
    groups = {t: 'East' if i < 15 else 'West' for i, t in enumerate(teams)}

    class L:
        names = {}

        class R:
            @staticmethod
            def eff(t): return (0.0, 0.0)

        @staticmethod
        def lam(r): return 1.4, 1.2
    rng = np.random.default_rng(1)
    n = 400
    for sprint, seats in ((False, 9), (True, 8)):
        pts = rng.integers(20, 60, (n, 30)).astype(float)
        z = np.zeros((n, 30))
        out = {t: {} for t in teams}
        G.mls_playoffs(L, 'usa.1', teams, groups, pts, z, z, z, rng, 0, None, [], out, sprint=sprint)
        S = lambda k: round(sum(o[k] for o in out.values()), 1)
        assert abs(S('po') - 2 * seats) < .2 and abs(S('cup') - 1) < .1 and abs(S('cf') - 2) < .1, (sprint, S('po'), S('cup'), S('cf'))


def ties():
    """level on points: head to head in La Liga, wins in MLS, goal difference in England"""
    T = ['a', 'b', 'c']
    pts, gd, gf = np.array([[40., 40, 50]]), np.array([[5., 9, 0]]), np.array([[30., 30, 30]])
    pl = [{'h': 'a', 'a': 'b', 'hs': 1, 'as': 0}, {'h': 'b', 'a': 'a', 'hs': 0, 'as': 0}, {'h': 'b', 'a': 'c', 'hs': 4, 'as': 0}, {'h': 'b', 'a': 'c', 'hs': 4, 'as': 0}]
    z = np.zeros((1, 0))
    rk = lambda lg: list(G.ranks(pts, gd, gf, np.random.default_rng(0), G.first_tie(lg, T, pts, pl, [], z, z))[0])
    assert rk('esp.1') == [1, 2, 0] and rk('eng.1') == [2, 1, 0] and rk('usa.1') == [2, 1, 0], [rk(x) for x in ('esp.1', 'eng.1', 'usa.1')]


def nations():
    nm = {'1': 'A', '2': 'B', '3': 'C', '4': 'D'}
    e = lambda day, slug, h, a, **k: dict({'day': day, 'slug': slug, 'h': h, 'a': a, 'hs': None, 'as': None}, **k)
    t = SI.nl_ties([e('2027-03-25', 'quarterfinals', '1', '2', hs=2, **{'as': 0}), e('2027-03-28', 'quarterfinals', '2', '1', hs=1, **{'as': 0}),
                    e('2027-03-26', 'quarterfinals', '3', '4'), e('2027-03-29', 'quarterfinals', '4', '3')], nm)['qf']
    assert t[0] == {'x': 'B', 'y': 'A', 'l1': (0, 2), 'w': 'A'}, t[0]      # 2-1 on aggregate
    assert t[1]['x'] == 'D' and t[1]['w'] is None and t[1]['l1'] is None


def table():
    d = lambda gp: {'season': {'year': 2027}, 'children': [{'name': 'x', 'standings': {'entries': [
        {'team': {'id': str(i)}, 'stats': [{'name': 'gamesPlayed', 'type': 'gamesplayed', 'value': gp * i, 'displayValue': str(gp * i)}]} for i in range(3)]}}]}
    assert ST.not_started(d(0)) == 2027 and ST.not_started(d(1)) is None


def ids():
    past = {2026: [{'n': 'William Saliba', 'p': '1', 'team': 'Arsenal'}, {'n': 'Dan Burn', 'p': '2', 'team': 'Newcastle United'},
                   {'n': 'João Pedro', 'p': '3', 'team': 'Chelsea'}, {'n': 'João Pedro', 'p': '4', 'team': 'Cagliari'}]}
    r = FG.known_ids(2027, {'p': {'1': 100, '3': 300}}, {'link': {'fm9': 100, 'fm8': 777}}, past)
    o = lambda p, n, team: r({'p': p, 'n': n, 'team': team})
    assert o('fm9', 'W. Saliba', 'Arsenal') == '1'                  # by the Transfermarkt page both carry
    assert o('fm7', 'Daniel Burn', 'Newcastle United') == '2'       # by the shared name rules at his club
    assert o('fm6', 'João Pedro', 'Roma') is None                   # two players of one name
    assert o('fm8', 'William Saliba', 'Arsenal') is None            # his own page says he is someone else


def lineups():
    fx = [{'day': '2026-10-25', 'hn': 'Everton', 'an': 'Leeds United'}, {'day': '2026-09-01', 'hn': 'Everton', 'an': 'Chelsea'}]
    assert LU.uncovered([('2026-10-24', 'Everton', 'Leeds')], fx) == fx[:1]
    assert LU.uncovered([], fx) == []


if __name__ == '__main__':
    for f in (mls, ties, nations, table, ids, lineups):
        f()
    G._ko_test()
    print('soccer self-test ok')
