#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""ARKPM's lineup layer (Noah's call, Dec 23 2026): a ridge on the season's own ESPN lineup stints, shrunk toward ARKPM's
two sides by 5,000 possessions, home court and the offense's lead at the stint's start controlled. Each player's
deviation has his team's minutes-weighted mean taken out, so credit moves between teammates and the team's sum stays
where it was, and half of it is added to O-ARKPM and D-ARKPM by scripts/nba_xpm.py (`credit()`, `tw` on a row; `t0` =
O / D / net ARKPM before it, which is what this ridge and every model that failed on the layered number read).

Held out (scripts/research/flagship_dec23/nba_credit.py): fit on the odd games, the even games' stints read better inside
the team (t -2.60, 8 of 13 seasons), and next-season team net R2 .6765 to .6881, 9 of 9 pairs. It missed Holm over the
seven tests run that day; retest arkpm_within_season_layer reads it again on 2026-27.
pARKPM's own layer is scripts/nba_within.py (three seasons, a heavier penalty, doubled).

    python3 scripts/nba_credit.py --all          # every season with stints on file (needs nba_lineups.py --pull)
    python3 scripts/nba_credit.py --current      # the season in progress, then rewrites its board file
    python3 scripts/nba_credit.py --test

-> data/nba_credit.json {season: {ARKPM id: [offense, defense]}}"""
import datetime as dt, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nba_lineups as L
import nba_within as N
import nba_xpm as X

FN = os.path.join(X.ROOT, 'data', 'nba_credit.json')
LAM, G = 5000, .5
FIRST = 2014
RES = os.path.join(X.ROOT, 'scripts', 'research', 'flagship_dec23', 'nba_credit.json')


def board(n):
    return {p['id']: p for p in json.load(open(os.path.join(X.OUT, f'{n}.json')))['players']
            if not p.get('pr') and X.nolayer(p)[2] is not None}


def fit(sr, B):
    """one season's centred, scaled layer: {ARKPM id: [o, d]}"""
    ids = sorted({e for k in ('off', 'de') for five in sr[k] for e in five}); ix = {e: i for i, e in enumerate(ids)}; P = len(ids)
    by = {}
    for pid, p in B.items(): by.setdefault(X.norm(p['n']), pid)
    mp = {e: by[X.norm(v)] for e, v in sr['nm'].items() if X.norm(v) in by}
    b0 = np.zeros(2 * P + 3)
    for e, i in ix.items():
        o, d = X.nolayer(B[mp[e]])[:2] if e in mp else N.NOX
        b0[i], b0[P + i] = o, -d
    a = sr['num']; m = len(a); Q = 2 * P + 3; mu = 100 * a[:, 0].sum() / a[:, 1].sum()
    I = np.c_[np.array([[ix[e] for e in f] for f in sr['off']]), np.array([[P + ix[e] for e in f] for f in sr['de']]),
              np.full(m, 2 * P), np.full(m, 2 * P + 1), np.full(m, 2 * P + 2)]
    V = np.c_[np.ones((m, 10)), a[:, 2], np.clip(a[:, 3], -25, 25) / 10, np.ones(m)]
    y = 100 * a[:, 0] / a[:, 1] - mu - (b0[I] * V).sum(1); w = a[:, 1]
    A = np.zeros(Q * Q); b = np.zeros(Q)
    for c in range(0, m, 40000):
        sl = slice(c, c + 40000); i_, v_, w_ = I[sl], V[sl], w[sl]
        A += np.bincount((i_[:, :, None] * Q + i_[:, None, :]).ravel(), weights=(v_[:, :, None] * v_[:, None, :] * w_[:, None, None]).ravel(), minlength=Q * Q)
        b += np.bincount(i_.ravel(), weights=(v_ * (w_ * y[sl])[:, None]).ravel(), minlength=Q)
    reg = np.full(Q, float(LAM)); reg[-3:] = 1e-6
    d = np.linalg.solve(A.reshape(Q, Q) + np.diag(reg), b)
    dev = {mp[e]: (float(d[i]), float(-d[P + i])) for e, i in ix.items() if e in mp}
    teams = {}
    for pid in dev: teams.setdefault(B[pid].get('tm'), []).append(pid)
    out = {}
    for ps in teams.values():
        wt = np.array([max(B[p]['mp'], 1) for p in ps], float); M = np.array([dev[p] for p in ps]); mid = (M * wt[:, None]).sum(0) / wt.sum()
        for p, x in zip(ps, M): out[p] = [round(G * float(x[0] - mid[0]), 2), round(G * float(x[1] - mid[1]), 2)]
    return out


def load():
    return json.load(open(FN)) if os.path.exists(FN) else {'lam': LAM, 'g': G, 'seasons': {}, 'read': {}}


def run(seasons):
    J = load(); cur = X.current_season()
    for n in seasons:
        if not os.path.exists(os.path.join(X.OUT, f'{n}.json')): continue
        if n == cur: L.season(n)                   # pulls any final game the stint cache lacks
        sr = N.season_rows(n)
        if not sr['games'] or sr['read'] < N.MIN_READ * sr['games']:
            print(n, 'kept: stints short,', sr['read'], 'of', sr['games']); continue
        J['seasons'][str(n)] = fit(sr, board(n)); J['read'][str(n)] = [sr['games'], sr['read']]
        print(n, len(J['seasons'][str(n)]), 'players', sr['read'], 'of', sr['games'], 'games', flush=True)
        if n == cur: J['asof'] = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
    J['lam'], J['g'] = LAM, G
    r = json.load(open(RES)); J['test'] = {k: r[k] for k in ('within', 't', 'won', 'of', 'team', 'p', 'pairsWon', 'pairs')}   # for Process
    json.dump(J, open(FN, 'w'), separators=(',', ':')); X._CR.clear()


def apply(n):
    """season n's board file with the layer as it now stands (ARKPM's sides, ARKPM, VORA)"""
    fn = os.path.join(X.OUT, f'{n}.json'); d = json.load(open(fn))
    for p in d['players']: X.layer(p, n)
    json.dump(d, open(fn, 'w'), separators=(',', ':'))


def test():
    J = load(); bad = []
    for s, v in J['seasons'].items():
        fn = os.path.join(X.OUT, f'{s}.json')
        if not os.path.exists(fn): continue
        B = board(int(s)); tm = {}
        for pid, (o, d) in v.items():
            if pid in B: tm.setdefault(B[pid].get('tm'), []).append((max(B[pid]['mp'], 1), o, d))
        if int(s) != X.current_season():           # in season a club can change between the fit and the next board
            for t, rows in tm.items():
                w = sum(m for m, _, _ in rows)
                if any(abs(sum(r[0] * r[i] for r in rows) / w) > .05 for i in (1, 2)): bad.append((s, t, 'team mean'))
        if v and max(abs(x) for od in v.values() for x in od) > 6: bad.append((s, 'size'))
        for p in B.values():
            if p.get('tw') and abs(p['toxpm'] - p['t0'][0] - p['tw'][0]) > .06: bad.append((s, p['n'], 'row')); break
    print('nba_credit --test', 'ok' if not bad else bad[:5], len(J['seasons']), 'seasons')
    return not bad


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == '--test': sys.exit(0 if test() else 1)
    elif a and a[0] == '--current': n = X.current_season(); run([n]); apply(n)
    elif a and a[0] == '--all':
        S = list(range(FIRST, X.current_season() + 1)); run(S)
        for n in S:
            if os.path.exists(os.path.join(X.OUT, f'{n}.json')): apply(n)
    else: run([int(x) for x in a])
