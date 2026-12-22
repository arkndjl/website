# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""What the closing lines say about NBA players: one state-space filter over teams and players (numpy).

A closing spread is a low-noise reading of two teams with a known set of players expected to play, and the final margin
a noisy one of the players who did. Each team has a state and each player a deviation from his opening value; a game's
expected line is

    share x (home lineup value - away lineup value) x pace + (team h - team a)
        + sum over players of expected minutes / 48 x pace x his deviation (home +, away -) + home court + rest

and every close and result moves all of the states it touches by their share of the uncertainty (full covariance). So a
star's absence teaches the filter what the market thinks he is worth, and a traded player takes it with him. The market
rating it sits beside (nba_games.Model.mkt) keeps one number a team. The total's copy has a league level, team states
and player states that add up. A day's games are read only after the whole day has been priced.

The margin's copy ships as the game model's 'mv' (nba_games.Model(mv=...), settings in the fit's params). The total's
('mvt') failed held out and is off. Tests: scripts/research/audit_dec21/hoops/filters.py, registered in prereg.md.
python3 scripts/nba_mktval.py --test
"""
import sys

import numpy as np

MIN_EXP = 0.3                 # expected minutes under this are left out of the design
SIZE = 900
# picked on 2015-21 (prereg.md, second round)
MARGIN = {'share': 0.8, 'sv': 1.5, 'su': 2.0, 'qu': 0.05, 'qv': 0.02, 'rm': 4.0, 'rr': 120.0, 'keep': 0.5, 'rest': 0.5, 'hca': 2.4}
TOTAL = {'sv': 2.5, 'su': 3.0, 'qu': 0.3, 'qv': 0.02, 'rm': 6.0, 'rr': 250.0, 'keep': 0.6, 'qlg': 0.02, 'slg': 4.0, 'lg0': 205.0, 'po': -4.0}


class MarketValues:
    def __init__(self, kind, teams, **p):
        self.kind, self.p = kind, {**(MARGIN if kind == 'margin' else TOTAL), **p}
        self.s = -1.0 if kind == 'margin' else 1.0
        self.teams = sorted(teams)
        self.ti = {t: i for i, t in enumerate(self.teams)}
        self.n0 = len(self.teams) + 1                   # the league level's slot follows the teams (totals only)
        self.mu = np.zeros(SIZE)
        self.P = np.zeros((SIZE, SIZE))
        self.pi, self.k, self.day, self.queue, self.open = {}, self.n0, None, [], {}
        self.started = False

    def new_season(self):
        self.flush()
        keep = self.mu[:self.n0 - 1] * self.p['keep']
        lg = self.mu[self.n0 - 1] if self.started else self.p.get('lg0', 0.0)
        self.mu[:] = 0.0; self.P[:] = 0.0
        self.mu[:self.n0 - 1] = keep
        i = np.arange(self.n0 - 1)
        self.P[i, i] = self.p['su'] ** 2
        if self.kind == 'total':
            self.mu[self.n0 - 1] = lg; self.P[self.n0 - 1, self.n0 - 1] = self.p['slg'] ** 2
        self.pi, self.k, self.started = {}, self.n0, True
        self.open.clear()

    def _i(self, pid):
        i = self.pi.get(pid)
        if i is None:
            i = self.pi[pid] = self.k
            if i >= len(self.mu):                       # more players than slots: double them
                m, P = np.zeros(2 * i), np.zeros((2 * i, 2 * i))
                m[:i], P[:i, :i] = self.mu, self.P
                self.mu, self.P = m, P
            self.mu[i] = 0.0; self.P[i, i] = self.p['sv'] ** 2
            self.k += 1
        return i

    def design(self, h, a, eh, ea, pace):
        """state indexes and weights of a game: eh, ea = [(player id, minutes)] for the two sides"""
        ix, w = [self.ti[h], self.ti[a]], [1.0, self.s]
        if self.kind == 'total':
            ix.append(self.n0 - 1); w.append(1.0)
        for e, sg in ((eh, 1.0), (ea, self.s)):
            for pid, mn in e:
                if mn > MIN_EXP:
                    ix.append(self._i(pid)); w.append(sg * mn / 48 * pace)
        return np.array(ix), np.array(w)

    def price(self, gid, day, h, a, eh, ea, Vh, Va, pace, neutral, rest, po):
        """the game's margin on a neutral floor with even rest (or its total) before it is played"""
        if day != self.day:
            self.flush()
            self.day = day
        ix, w = self.design(h, a, eh, ea, pace)
        new = gid not in self.open                      # a game read twice before it is played drifts once
        if new:
            for t in (h, a):
                self.P[self.ti[t], self.ti[t]] += self.p['qu']
            j = ix[2 if self.kind == 'margin' else 3:]
            self.P[j, j] += self.p['qv']
        if self.kind == 'total':
            self.P[self.n0 - 1, self.n0 - 1] += self.p['qlg'] if new else 0.0
            base, home = self.p['po'] if po else 0.0, 0.0
        else:
            base, home = self.p['share'] * (Vh - Va) * pace, (0.0 if neutral else self.p['hca']) + self.p['rest'] * rest
        self.open[gid] = (h, a, ix, w, base, home, pace)
        return base + float(w @ self.mu[ix])

    def observe(self, gid, close, result, played=None, value=None):
        """queue a game's close and result (either may be None). played: ([(pid, minutes)] home, away), scaled to 240;
        value(pid): his opening value"""
        o = self.open.pop(gid, None)
        if o is None:
            return
        h, a, ix, w, base, home, pace = o
        if close is not None:
            self.queue.append((ix, w, close - base - home, self.p['rm']))
        if result is not None and self.p['rr']:
            if played:
                ix, w = self.design(h, a, played[0], played[1], pace)
                if self.kind == 'margin':
                    v = [sum(value(pid) * mn for pid, mn in e) / 48 for e in played]
                    base = self.p['share'] * (v[0] - v[1]) * pace
            self.queue.append((ix, w, result - base - home, self.p['rr']))

    def flush(self):
        for ix, w, y, R in self.queue:
            k = self.k
            PH = self.P[:k][:, ix] @ w
            V = float(w @ PH[ix]) + R
            e = y - float(w @ self.mu[ix])
            self.mu[:k] += PH * (e / V)
            self.P[:k, :k] -= np.outer(PH, PH / V)
        self.queue = []

    def team(self, t, exp, V, pace):
        """a team's own side of the margin: its lineup's value and its states (the ranking's part)"""
        d = sum(self.mu[self.pi[pid]] * mn for pid, mn in exp if pid in self.pi and mn > MIN_EXP) / 48
        return float(self.p['share'] * V * pace + self.mu[self.ti[t]] + d * pace)

    def dev(self, pid):
        """what the closes say of a player past his opening value, net points per 100 over 48 minutes"""
        return float(self.mu[self.pi[pid]]) if pid in self.pi else 0.0

    def __deepcopy__(self, memo):
        c = MarketValues.__new__(MarketValues)
        memo[id(self)] = c
        c.__dict__.update({k: (v.copy() if isinstance(v, (np.ndarray, dict, list)) else v) for k, v in self.__dict__.items()})
        return c


def _test():
    """a made-up league: the filter finds a player the opening values miss, in his absence and at his next team"""
    rng = np.random.default_rng(1)
    T = [f'T{i}' for i in range(6)]
    mv = MarketValues('margin', T)
    mv.new_season()
    true = {f'{t}{j}': 0.0 for t in T for j in range(5)}
    true['T00'] = 5.0                                   # opening value 0, worth 5
    for n in range(240):
        h, a = rng.choice(6, 2, replace=False)
        sit = {f'{t}{j}' for t in (T[h], T[a]) for j in range(5) if rng.random() < 0.15}
        e = {t: [(f'{t}{j}', 48.0) for j in range(5) if f'{t}{j}' not in sit] for t in (T[h], T[a])}
        m = sum(true[p] for p, _ in e[T[h]]) - sum(true[p] for p, _ in e[T[a]])
        mv.price(n, n // 3, T[h], T[a], e[T[h]], e[T[a]], 0.0, 0.0, 1.0, 1, 0.0, False)
        mv.observe(n, m + rng.normal(0, 1), m + rng.normal(0, 12))
    mv.flush()
    got = float(mv.mu[mv.pi['T00']])
    assert 3.0 < got < 6.0, got
    e = lambda t, x=(): [(f'{t}{j}', 48.0) for j in range(5) if f'{t}{j}' not in x]
    full = mv.team('T0', e('T0'), 0, 1.0); out = mv.team('T0', e('T0', {'T00'}), 0, 1.0)
    assert abs(full - out - got) < 1e-9                 # his absence costs what the closes said
    p1 = mv.price('x', 999, 'T1', 'T2', e('T1'), e('T2'), 0, 0, 1.0, 1, 0.0, False)
    p2 = mv.price('y', 999, 'T1', 'T2', e('T1', {'T10'}) + [('T00', 48.0)], e('T2'), 0, 0, 1.0, 1, 0.0, False)
    assert p2 - p1 > 2.5, (p1, p2)                      # and he takes it with him
    mv.observe('x', 9.0, None)                          # nothing from today moves today's other prices
    p3 = mv.price('z', 999, 'T1', 'T2', e('T1'), e('T2'), 0, 0, 1.0, 1, 0.0, False)
    assert abs(p3 - p1) < 1e-9
    print('nba_mktval: ok')


if __name__ == '__main__' and '--test' in sys.argv:
    _test()
