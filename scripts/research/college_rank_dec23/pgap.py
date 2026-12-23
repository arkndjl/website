#!/usr/bin/env python3
"""Dec 23 2026, second round (prereg.md): the CBB market gap read by team and by who played. A close with a starter out
moves a team's running gap as if the whole team were worse; here each game's line is first corrected for the players
who were missing against the share of the season they have played, and the gap takes only the rest.
Box scores: scripts/cbb_box_hist.py (sportsdataverse). Needs walks.py base.
    python3 scripts/research/college_rank_dec23/pgap.py tune | held"""
import sys
from collections import defaultdict
import cbb as K
import numpy as np
C, T = K.C, K.T
import cbb_box_hist as H

RATE = {}


def values(season):
    """{game id: {team: {pid: (minutes, game score)}}}"""
    d = H.frame(season)
    gs = (d.points + .4 * d.field_goals_made - .7 * d.field_goals_attempted - .4 * (d.free_throws_attempted - d.free_throws_made)
          + .7 * d.offensive_rebounds + .3 * d.defensive_rebounds + d.steals + .7 * d.assists + .7 * d.blocks - .4 * d.fouls - d.turnovers).fillna(0)
    out = defaultdict(lambda: defaultdict(dict))
    for g, t, p, m, s in zip(d.game_id, d.team_id, d.athlete_id, d.minutes, gs):
        out[str(int(g))][str(int(t))][int(p)] = (float(m), float(s))
    return out


def walk(B, k=.2, c=.6, repl=.25, prior=60., minmin=10., pstay=(.45, .75, .9), back=.0):
    """out: (clean gap h-a, absence effect expected from the last game h-a, absence effect as played h-a), points"""
    D, S, day, line = B['D'], B['S'], B['day'], B['line']
    p0 = B['p0']; n = len(D); G, A, P = np.zeros(n), np.zeros(n), np.zeros(n)
    by = defaultdict(lambda: defaultdict(list))
    for i in range(n): by[S[i]][day[i]].append(i)
    for s in sorted(by):
        if s not in RATE: RATE[s] = values(s)
        box = RATE[s]; gap = defaultdict(float)
        tm = defaultdict(lambda: [0, {}])           # team: games with a box, {pid: [games, min, gs, missed in a row]}
        def eff(t, played):                         # points a game the lineup is off the team's average so far
            N, pl = tm[t]; v = 0.
            if N < 2: return 0.
            for pid, (g, m, q, ms) in pl.items():
                if m / g < minmin or g < 2: continue
                w = max(0., (q + .32 * prior) / (m + prior) - repl) * m / g
                x = played(pid, ms)
                v += (x - g / N) * w
            return c * v
        exp = lambda pid, ms: 1. if ms == 0 else 1 - pstay[min(ms, len(pstay)) - 1]
        for dd in sorted(by[s]):
            for i in by[s][dd]:
                h, a = D[i][0]['home'], D[i][0]['away']
                G[i] = gap[h] - gap[a]; A[i] = eff(h, exp) - eff(a, exp)
            for i in by[s][dd]:
                g = D[i][0]; h, a = g['home'], g['away']; b = box.get(g['id'], {})
                e = [eff(t, (lambda pid, ms, r=b.get(t): 1. if pid in r else 0.)) if len(b.get(t, ())) >= 5 else 0. for t in (h, a)]
                P[i] = e[0] - e[1]
                if line[i] == line[i]:
                    u = k * (line[i] - p0[i] - P[i] - gap[h] + gap[a]); gap[h] += u; gap[a] -= u
            for i in by[s][dd]:
                g = D[i][0]
                for t in (g['home'], g['away']):
                    r = box.get(g['id'], {}).get(t, {})
                    if len(r) < 5: continue
                    st = tm[t]; st[0] += 1
                    for pid, q in st[1].items():
                        if pid not in r: q[3] += 1
                    for pid, (m, v) in r.items():
                        q = st[1].setdefault(pid, [0, 0., 0., 0]); q[0] += 1; q[1] += m; q[2] += v; q[3] = 0
    return G, A, P


def base():
    B = K.setup(); j = T.BASE.index('mdis'); B['X1'] = np.delete(B['X'], j, 1); B['m0'] = B['X'][:, j]
    y, S, d1 = B['y'], B['S'], B['d1']
    p0 = C.walk_pred(B['X1'], y, S, d1, first=int(S.min()) + 1); nn = np.isnan(p0); tr = nn & d1
    p0[nn] = B['X1'][nn] @ np.linalg.lstsq(B['X1'][tr], y[tr], rcond=None)[0]; B['p0'] = p0
    return B


def pred(B, cols):
    return C.walk_pred(np.column_stack([B['X1']] + cols), B['y'], B['S'], B['d1'])


if __name__ == '__main__' and sys.argv[1] == 'tune':
    B = base(); S, ln = B['S'], ~np.isnan(B['line']); tune = B['both'] & (S >= C.SCORE0) & (S <= C.TUNE_END) & ln
    if True:                                            # nothing after the tune seasons is walked
        m = S <= C.TUNE_END
        for f in ('X1', 'X', 'y', 'S', 'd1', 'line', 'p0', 'p', 'pr', 'm0', 'both', 'day', 'sd'): B[f] = B[f][m]
        B['D'] = [r for r, q in zip(B['D'], m) if q]; tune = tune[m]
    C.LAST = C.TUNE_END
    show = lambda t, p, q: print(t, K.cmp(B, p, q, tune), flush=True)
    b0 = pred(B, [B['m0']]); show('shipped', b0, b0)
    for kw in ({}, {'c': 1.}, {'c': 1.4}, {'c': 1., 'k': .15}, {'c': 1., 'k': .25}, {'c': 1., 'repl': .15}, {'c': 1., 'minmin': 15.}):
        G, A, P = walk(B, **kw); bA = pred(B, [B['m0'], A])
        print(kw, 'corr of A, P with close - base', *(round(float(np.corrcoef(v[tune], (B['line'] - b0)[tune])[0, 1]), 3) for v in (A, P)))
        if not kw: show(' absences from the last game', bA, b0)
        show(' + clean gap', pred(B, [G, A]), bA); show(' clean gap alone', pred(B, [G]), b0)
        show(' (knows who played)', pred(B, [G, P]), bA)
