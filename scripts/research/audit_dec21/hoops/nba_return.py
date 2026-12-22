# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NBA season sims: games past the slate priced with each player's chance to be playing by then (prereg.md, test 1).

The sims price every game past the slate at the no-report lineup: each player at the chance he plays the team's NEXT
game given the games he has missed in a row. A player 15 or more games into an absence sits at half a percent for every
game left. This script measures, on seasons before the scored one, the share of rostered players who played their
team's game j games ahead by missed-games bucket, rebuilds each team's lineup value at those chances, and scores the
margin of every regular-season game three or more days past a weekly snapshot both ways.

    python3 scripts/research/audit_dec21/hoops/nba_return.py walk          # one walk -> /tmp/hoops/nba_return_snaps.pkl
    python3 scripts/research/audit_dec21/hoops/nba_return.py score tune    # 2015-21 only
    python3 scripts/research/audit_dec21/hoops/nba_return.py score all     # -> nba_return.json
    python3 scripts/research/audit_dec21/hoops/nba_return.py fit           # -> data/nba_return_fit.json (the table the sims read)
"""
import datetime as dt
import json
import math
import os
import pickle
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nba_games as N  # noqa: E402

LAST = 2026                       # 2025-26: the last season read; 2026-27 is never loaded
TUNE, HELD = range(2015, 2022), range(2022, LAST + 1)
SNAPS = '/tmp/hoops/nba_return_snaps.pkl'
BINS = [2, 5, 10, 20, 40, 10 ** 6]          # team games ahead: 1-2, 3-5, 6-10, 11-20, 21-40, 41+
STEP = 7                          # days between snapshots
# Found after the registered run: 13% of the 2012-13 to 2017-18 games have no player lines (every Bulls and Pelicans
# game), and the registered count read them as games every player sat. `posthoc` on the command line leaves them out of
# the counts and writes nba_return_posthoc.json. It is a look after the fact and decides nothing.
POSTHOC = 'posthoc' in sys.argv


def jbin(j):
    for i, hi in enumerate(BINS):
        if j <= hi:
            return i


def day(g):
    return (N.tipdt(g) - dt.timedelta(hours=10)).date()


ROLES = [8.0, 20.0, 28.0]         # role minutes a game played: under 8, 8-20, 20-28, 28 and over


def rclass(R):
    return sum(R >= x for x in ROLES)


def lineup(players, prob, repl=N.REPL):
    """Model.lineup's arithmetic for [(R, v, bucket)] at prob(bucket, R)"""
    tot = sum(R * prob(b, R) for R, _, b in players)
    sc = 240.0 / tot if tot > 240 else 1.0
    V = sum(v * R * prob(b, R) * sc for R, v, b in players) / 48
    if tot * sc < 240:
        V += repl * (240 - tot * sc) / 48
    return V


def walk():
    F = json.load(open(N.FIT))
    hist, names = N.load_hist()
    hist = [g for g in hist if g['S'] <= LAST]
    m = N.Model(names, F['P'], inj=N.load_inj([]), **F['params'])
    b = F['coef']
    teams_of = defaultdict(set)
    for g in hist:
        teams_of[g['S']].update((g['h'], g['a']))
    snaps = []                    # {S, day, teams: {t: {comp, V, pl: [(pid, R, v, bucket)]}}}
    nxt = {}
    worst = 0.0
    for i, g in enumerate(hist):
        m.feats(g)
        m.update(g)
        S, d = g['S'], day(g)
        if g['t'] != 2 or S < N.FIRST + 1:
            continue
        last_of_day = i + 1 == len(hist) or day(hist[i + 1]) != d
        if not last_of_day or d < nxt.get(S, d):
            continue
        nxt[S] = d + dt.timedelta(days=STEP)
        Lg = m.lgp[0] / m.lgp[1]
        net = lambda t: m.rate(m.off, t) - m.rate(m.dfn, t)
        row = {'S': S, 'day': d, 'teams': {}}
        for t in teams_of[S]:
            V = m.lineup(t)
            pl = []
            for p in m.roster(t):
                mm, w = m.role[p]
                if w > 0:
                    pl.append((p, mm / w, m.v(p), N.bucket(m.streak[p])))
            Pn = {k: N.play_prob(m.P, None, s, False) for k, s in ((0, 0), (1, 1), (2, 2), (3, 5), (4, 15))}
            worst = max(worst, abs(V - lineup([(R, v, k) for _, R, v, k in pl], lambda k, R: Pn[k])))
            c = {'elo': (m.elo[t] - 1505) / 28, 'eff': net(t) * (Lg + m.rate(m.pace, t)) / 100, 'mkt': m.mkt[t],
                 'lin': V - m.rate(m.base, t, 1.0)}
            row['teams'][t] = {'r': sum(b.get(f, 0.0) * v for f, v in c.items()), 'V': V, 'pl': pl}
        snaps.append(row)
    print('snapshots', len(snaps), 'largest gap to Model.lineup', round(worst, 6))
    sched = defaultdict(list)     # (S, t) -> [(day, id, played set)] regular season, in order
    games = {}
    for g in hist:
        if g['t'] != 2:
            continue
        games[g['id']] = (g['S'], day(g), g['h'], g['a'], g['hs'] - g['as'], bool(g['n']))
        for t in (g['h'], g['a']):
            sched[(g['S'], t)].append((day(g), g['id'], {p for p, mn in (g.get('pl') or {}).get(t, []) if mn > 0}))
    os.makedirs(os.path.dirname(SNAPS), exist_ok=True)
    pickle.dump({'snaps': snaps, 'sched': dict(sched), 'games': games, 'coef': b, 'P': F['P']}, open(SNAPS, 'wb'))


def counts(D, seasons):
    """[bucket][role class][bin] -> [played, n]: every player on a snapshot's roster, the team's game j ahead"""
    C = zero()
    for sn in D['snaps']:
        if sn['S'] not in seasons:
            continue
        for t, o in sn['teams'].items():
            fut = [x for x in D['sched'][(sn['S'], t)] if x[0] > sn['day']]
            for p, R, _, k in o['pl']:
                rc = rclass(R)
                for j, (_, _, on) in enumerate(fut, 1):
                    if POSTHOC and not on:
                        continue                          # no box score for the game: not a game he sat
                    c = C[k][rc][jbin(j)]
                    c[0] += p in on
                    c[1] += 1
    return C


def zero():
    return [[[[0, 0] for _ in BINS] for _ in range(len(ROLES) + 1)] for _ in range(5)]


def table(C):
    return [[[round((c[0] + 1) / (c[1] + 2), 4) for c in row] for row in blk] for blk in C]


def score(which):
    D = pickle.load(open(SNAPS, 'rb'))
    b = D['coef']
    by_s = {S: counts(D, {S}) for S in sorted({sn['S'] for sn in D['snaps']})}
    out = {'bins': BINS, 'seasons': {}, 'table': {}}
    per_game = defaultdict(lambda: defaultdict(list))        # S -> game id -> [(e0, e1, ll0, ll1, bin)]
    sd = json.load(open(N.FIT))['sd']
    phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
    for S in (TUNE if which == 'tune' else list(TUNE) + list(HELD)):
        C = zero()
        for s2, c2 in by_s.items():
            if s2 < S:                                       # seasons before the scored one only
                for k in range(5):
                    for rc in range(len(ROLES) + 1):
                        for i in range(len(BINS)):
                            C[k][rc][i][0] += c2[k][rc][i][0]; C[k][rc][i][1] += c2[k][rc][i][1]
        Q = table(C)
        out['table'][S] = Q
        for sn in D['snaps']:
            if sn['S'] != S:
                continue
            dV, idx = {}, {}
            for t, o in sn['teams'].items():
                pl = [(R, v, k) for _, R, v, k in o['pl']]
                dV[t] = [lineup(pl, lambda k, R, i=i: Q[k][rclass(R)][i]) - o['V'] for i in range(len(BINS))]
                idx[t] = {gid: j for j, (_, gid, _) in enumerate((x for x in D['sched'][(S, t)] if x[0] > sn['day']), 1)}
            seen = set()
            for t in sn['teams']:
                for gid, j in idx[t].items():
                    if gid in seen:
                        continue
                    seen.add(gid)
                    _, d, h, a, res, neu = D['games'][gid]
                    if (d - sn['day']).days < 3 or h not in idx or a not in idx:
                        continue
                    jh, ja = idx[h][gid], idx[a][gid]
                    mu0 = sn['teams'][h]['r'] - sn['teams'][a]['r'] + (0 if neu else b['home'])
                    mu1 = mu0 + b['lin'] * (dV[h][jbin(jh)] - dV[a][jbin(ja)])
                    y = 1.0 if res > 0 else 0.0
                    ll = lambda mu: -math.log(max(1e-9, phi(mu / sd) if y else 1 - phi(mu / sd)))
                    per_game[S][gid].append((abs(res - mu0), abs(res - mu1), ll(mu0), ll(mu1), jbin(max(jh, ja)), abs(mu1 - mu0)))
    def tstat(rows_by_day):
        v = [sum(x) / len(x) for x in rows_by_day.values()]
        n = len(v); mu = sum(v) / n
        s = math.sqrt(sum((x - mu) ** 2 for x in v) / (n - 1) / n)
        return round(mu / s, 2) if s else 0.0
    def block(seasons):
        dm, dl, e0, e1, l0, l1, mv = defaultdict(list), defaultdict(list), [], [], [], [], []
        bins = defaultdict(lambda: [defaultdict(list), [], []])
        for S in seasons:
            for gid, rr in per_game[S].items():
                d = D['games'][gid][1]
                a0 = sum(r[0] for r in rr) / len(rr); a1 = sum(r[1] for r in rr) / len(rr)
                b0 = sum(r[2] for r in rr) / len(rr); b1 = sum(r[3] for r in rr) / len(rr)
                dm[d].append(a1 - a0); dl[d].append(b1 - b0); e0.append(a0); e1.append(a1); l0.append(b0); l1.append(b1)
                mv.append(sum(r[5] for r in rr) / len(rr))
                for r in rr:
                    bins[r[4]][0][d].append(r[1] - r[0]); bins[r[4]][1].append(r[0]); bins[r[4]][2].append(r[1])
        if not e0:
            return None
        n = len(e0)
        return {'games': n, 'mae': round(sum(e0) / n, 4), 'maeNew': round(sum(e1) / n, 4), 't': tstat(dm),
                'll': round(sum(l0) / n, 5), 'llNew': round(sum(l1) / n, 5), 'tLl': tstat(dl), 'meanMove': round(sum(mv) / n, 3),
                'byBin': {str(k): {'pairs': len(v[1]), 'mae': round(sum(v[1]) / len(v[1]), 4), 'maeNew': round(sum(v[2]) / len(v[2]), 4),
                                   't': tstat(v[0])} for k, v in sorted(bins.items())}}
    out['tune'] = block(TUNE)
    if which != 'tune':
        out['held'] = block(HELD)
    for S in sorted(per_game):
        bl = block([S])
        out['seasons'][S] = {k: bl[k] for k in ('games', 'mae', 'maeNew', 't', 'll', 'llNew')}
    print(json.dumps({k: v for k, v in out.items() if k != 'table'}, indent=1))
    print('table for', max(out['table']), json.dumps(out['table'][max(out['table'])]))
    if which != 'tune':
        json.dump(out, open(os.path.join(HERE, 'nba_return_posthoc.json' if POSTHOC else 'nba_return.json'), 'w'), indent=1)


def fit():
    """the table the sims read: every season through LAST"""
    D = pickle.load(open(SNAPS, 'rb'))
    C = counts(D, set(range(N.FIRST + 1, LAST + 1)))
    o = {'made': dt.date.today().isoformat(), 'seasons': [N.FIRST + 1, LAST], 'bins': BINS[:-1], 'minRole': N.MIN_ROLE,
         'roles': ROLES, 'q': table(C), 'n': [[[c[1] for c in row] for row in blk] for blk in C],
         'test': {k: json.load(open(os.path.join(HERE, 'nba_return.json')))[k] for k in ('tune', 'held')},
         'from': 'scripts/research/audit_dec21/hoops/nba_return.py fit'}
    json.dump(o, open(os.path.join(ROOT, 'data', 'nba_return_fit.json'), 'w'), indent=1)
    print(json.dumps(o['q']))


if __name__ == '__main__':
    {'walk': walk, 'fit': fit}.get(sys.argv[1], lambda: score(sys.argv[2]))()
