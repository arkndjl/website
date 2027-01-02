# Copyright (c) 2025-2027 Noah Dengler. All rights reserved. See LICENSE.
"""What the closing lines say about NFL clubs and their quarterbacks: one filter over 32 club states and a state for every
quarterback who has started (numpy). The copy of scripts/nba_mktval.py for a sport where one man carries the line.

A closing spread reads (club + quarterback) against (club + quarterback) plus home field; a quarterback's opening value is
`share` of the game model's own EPA term, his state is what the lines have said past it, and it goes with him to his next
club and his next season. So a line set with the backup in moves the backup, where the market rating beside it
(nfl_games.Model.mkt) moves the club. The game model's 'mv' input; settings in the fit's params. Test and its preregistration:
scripts/research/nfl_jan02/.
    python3 scripts/nfl_mktval.py --test
"""
import sys

import numpy as np

SET = {'share': .4, 'sq': 2.0, 'qu': .1, 'su': 2.0, 'keep': .7, 'qq': .02, 'rm': 1.0, 'hca': 1.8}


class MarketValues:
    def __init__(self, **p):
        self.p = {**SET, **p}
        self.ix, self.mu, self.P, self.clubs, self.started = {}, np.zeros(0), np.zeros((0, 0)), set(), False

    def _i(self, k, sd):
        i = self.ix.get(k)
        if i is None:
            i = self.ix[k] = len(self.ix)
            if i >= len(self.mu):
                n = max(64, 2 * len(self.mu)); m, P = np.zeros(n), np.zeros((n, n))
                m[:i], P[:i, :i] = self.mu, self.P
                self.mu, self.P = m, P
            self.P[i, i] = sd ** 2
            if k[0] == 't':
                self.clubs.add(i)
        return i

    def new_season(self):
        i = np.array(sorted(self.clubs), dtype=int)
        k = self.p['keep']
        if len(i):
            self.mu[i] *= k; self.P[i, :] *= k; self.P[:, i] *= k
            self.P[i, i] += (1 - k * k) * self.p['su'] ** 2

    def side(self, t, q, base):
        """one club's points against an average one with this quarterback. base: the game model's QB term for him, in points"""
        g = lambda k: float(self.mu[self.ix[k]]) if k in self.ix else 0.0
        return self.p['share'] * base + g(('t', t)) + (g(('q', q)) if q else 0.0)

    def close(self, h, a, qh, qa, bh, ba, line, neutral):
        """read one closing line (home side), after the game has been priced"""
        s = self.p
        ix = [self._i(('t', h), s['su']), self._i(('t', a), s['su'])]; w = [1.0, -1.0]
        for q, sg in ((qh, 1.0), (qa, -1.0)):
            if q:
                ix.append(self._i(('q', q), s['sq'])); w.append(sg)
        ix, w = np.array(ix), np.array(w)
        self.P[ix, ix] += np.where(np.arange(len(ix)) < 2, s['qu'], s['qq'])
        if line is None:
            return
        n = len(self.ix)
        PH = self.P[:n][:, ix] @ w
        e = line - s['share'] * (bh - ba) - float(w @ self.mu[ix]) - (0.0 if neutral else s['hca'])
        V = float(w @ PH[ix]) + s['rm']
        self.mu[:n] += PH * (e / V)
        self.P[:n, :n] -= np.outer(PH, PH / V)


def _test():
    """a made-up league: a star quarterback's worth is read from the weeks he sat and follows him to his next club"""
    rng = np.random.default_rng(2)
    T = [f'T{i}' for i in range(8)]
    club = {t: float(rng.normal(0, 3)) for t in T}
    val = {**{t + 's': 0.0 for t in T}, **{t + 'b': -5.0 for t in T}, 'T0s': 6.0}
    home_of = {t: t + 's' for t in T}
    mv = MarketValues()
    for season in range(4):
        if season:
            mv.new_season()
        if season == 3:
            home_of['T0'], home_of['T1'] = 'T1s', 'T0s'          # the star moves
            break
        for _ in range(17):
            o = rng.permutation(8)
            for h, a in zip(o[::2], o[1::2]):
                h, a = T[h], T[a]
                q = [home_of[t] if rng.random() > .2 else t + 'b' for t in (h, a)]
                line = club[h] + val[q[0]] - club[a] - val[q[1]] + 1.8
                mv.close(h, a, q[0], q[1], 0.0, 0.0, line, False)
    gap = mv.side('T0', 'T0s', 0.0) - mv.side('T0', 'T0b', 0.0)
    assert 7 < gap < 12, gap
    assert mv.side('T1', 'T0s', 0.0) - mv.side('T1', 'T1s', 0.0) > 3.5
    assert mv.side('T3', None, 0.0) == mv.side('T3', 'nobody', 0.0)
    print('nfl_mktval: tests pass')


if __name__ == '__main__':
    if '--test' in sys.argv:
        _test()
