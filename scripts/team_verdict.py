"""Team verdict for the team builders (college and pro): where a team stands over its next three seasons.

Each season's projected strength is ranked across the league that season (college: the roster chain's rating,
seasons 1-3, scripts/team_builder_next.py; pro: value under contract, this season and the next two,
scripts/pro_builder.py). The contender line is the league's top seed group: the CFP field in football (12), the top
four seed lines in basketball (16), the top four seeds in each conference in the NBA, NFL and NHL (8). The floor is
the bottom third.

    CONTENDER   inside the contender line the first two seasons
    LAST CALL   inside it the first season only
    ASCENDING   outside it the first season and inside it in season 2 or 3, or up a sixth of the league or more
                into the top half by season 3
    HOLDING     none of those, and out of the bottom third in at least one season
    REBUILD     in the bottom third all three seasons

It is a reading of projections that passed their own held-out tests (the roster chain, value under contract), not a
model of its own, so it has no gate.
    python3 scripts/team_verdict.py --test
"""
LINES = {'cfb': 12, 'cbb': 16, 'nba': 8, 'nfl': 8, 'nhl': 8}
FLOOR, RISE = 2 / 3, 1 / 6
ORDER = ['CONTENDER', 'LAST CALL', 'ASCENDING', 'HOLDING', 'REBUILD']


def verdict(rk, n, line):
    """rk = [rank season 1, 2, 3] of n teams (1 = best) -> verdict name"""
    rk = [n if r is None else r for r in rk]
    top, low = (lambda r: r <= line), (lambda r: r > n * FLOOR)
    if top(rk[0]) and top(rk[1]): return 'CONTENDER'
    if top(rk[0]): return 'LAST CALL'
    if top(rk[1]) or top(rk[2]) or (rk[0] - rk[2] >= n * RISE and rk[2] <= n / 2): return 'ASCENDING'
    if not all(low(r) for r in rk): return 'HOLDING'
    return 'REBUILD'


def apply(teams, seasons, sport):
    """seasons: three functions team -> strength. Writes t['tv'] = [verdict, [rank 1, 2, 3]]; returns the meta with counts"""
    n, line = len(teams), LINES[sport]
    R = []
    for f in seasons:
        order = sorted(range(n), key=lambda i: -(f(teams[i]) if f(teams[i]) is not None else -1e9))
        r = [0] * n
        for k, i in enumerate(order, 1): r[i] = k
        R.append(r)
    out = {k: 0 for k in ORDER}
    for i, t in enumerate(teams):
        rk = [R[k][i] for k in range(3)]
        v = verdict(rk, n, line); out[v] += 1
        t['tv'] = [v, rk]
    return {'line': line, 'floor': round(n * FLOOR), 'rise': round(n * RISE), 'teams': n, 'order': ORDER, 'n': out}


if __name__ == '__main__':
    import sys
    if '--test' in sys.argv:
        assert verdict([3, 10, 20], 30, 8) == 'LAST CALL'
        assert verdict([3, 5, 20], 30, 8) == 'CONTENDER'
        assert verdict([12, 7, 5], 30, 8) == 'ASCENDING'
        assert verdict([20, 15, 14], 30, 8) == 'ASCENDING'
        assert verdict([15, 16, 18], 30, 8) == 'HOLDING'
        assert verdict([21, 25, 28], 30, 8) == 'REBUILD'
        m = apply([{'a': x} for x in range(30)], [lambda t: t['a']] * 3, 'nba')
        assert m['n']['CONTENDER'] == 8 and m['n']['REBUILD'] == 10, m
        print('team verdict tests pass')
