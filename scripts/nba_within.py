#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""pARKPM's lineup layer (Noah's call, Dec 21 2026): a ridge RAPM on ESPN lineup stints over the season and the two
before it, possessions decayed by a 180-day half-life to the season's last game, penalty 15,000, home court and the
offense's lead at the stint's start controlled, shrunk toward pARKPM before the layer and before aging. Each player's
deviation from that prior has his season team's minutes-weighted mean taken out (credit moves between teammates only)
and is doubled, then added to pARKPM's sides by scripts/nba_xpm.py (`within()`, `sw` on a row).

Held out (scripts/research/arkpm_within_dec21/): next-season team net R2 .6765 to .6932, 8 of 9 pairs, P(better) 1.00,
and within-team next-season stints -5.08 t; the player error against next season's box ARKPM rose 1.1943 to 1.339, the
cost Noah took. Retest arkpm_within_layer.

    python3 scripts/nba_within.py --all          # every season with stints on file (needs nba_lineups.py --pull)
    python3 scripts/nba_within.py --current      # the season in progress, then rewrites its board file
    python3 scripts/nba_within.py --test

-> data/nba_within.json {season: {ARKPM id: [offense, defense]}}"""
import datetime as dt, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nba_espn as E
import nba_lineups as L
import nba_xpm as X

FN = os.path.join(X.ROOT, 'data', 'nba_within.json')
H, LAM, G = 180, 15000, 2.0
FIRST = 2014                   # stints from 2012-13 on
MIN_READ = .9                  # a season needs 90% of its regular-season games read, else the old layer stays
NOX = (X.PXPM_MU['o'][0], X.PXPM_MU['d'][0])


def season_rows(S):
    """season S's stints: offense five, defense five (ESPN ids), [points, possessions, home offense, lead, day]"""
    off, de, num, nm = [], [], [], {}
    gs = [g for g in E.games(S) if g['type'] == 2 and g['final']]; got = 0
    for g in gs:
        r = L.stints(g['id'])
        if not r or not r.get('st'): continue
        got += 1; nm.update(r.get('nm') or {})
        day = dt.date.fromisoformat(g['tip'][:10]).toordinal(); hs = as_ = 0
        for h5, a5, sec, hp, ap, ph, pa, gt in r['st']:
            if not gt and len(h5) == 5 and len(a5) == 5:
                if ph > 0: off.append(h5); de.append(a5); num.append((hp, ph, 1, hs - as_, day))
                if pa > 0: off.append(a5); de.append(h5); num.append((ap, pa, 0, as_ - hs, day))
            hs += hp; as_ += ap
    return {'off': off, 'de': de, 'num': np.array(num, float).reshape(-1, 5), 'nm': nm, 'games': len(gs), 'read': got}


def board(n):
    return {p['id']: p for p in json.load(open(os.path.join(X.OUT, f'{n}.json')))['players']
            if not p.get('pr') and p.get('soxpm') is not None}


def prior(p):
    """pARKPM's sides before the layer and before aging: what the ridge shrinks toward"""
    if p is None or p.get('sxn') is None: return None
    sw = p.get('sw') or (0, 0); ag = p['sxpm'] - p['sxn']
    return p['soxpm'] - sw[0] - .75 * ag, p['sdxpm'] - sw[1] - .25 * ag


def fit(n, SR, B):
    """season n's centred, scaled layer: {ARKPM id: [o, d]}"""
    ss = [s for s in (n - 2, n - 1, n) if s in SR]
    ids = sorted({e for s in ss for k in ('off', 'de') for five in SR[s][k] for e in five}); ix = {e: i for i, e in enumerate(ids)}; P = len(ids)
    by = {}
    for pid, p in B.items(): by.setdefault(X.norm(p['n']), pid)
    nm = {k: v for s in ss for k, v in SR[s]['nm'].items()}
    mp = {e: by[X.norm(v)] for e, v in nm.items() if X.norm(v) in by}
    b0 = np.zeros(2 * P + 2); has = np.zeros(P, bool)
    for e, i in ix.items():
        q = prior(B.get(mp.get(e))); has[i] = q is not None; o, d = q or NOX
        b0[i], b0[P + i] = o, -d
    I, V, Y, W0, D = [], [], [], [], []
    for s in ss:
        a = SR[s]['num']; m = len(a)
        if not m: continue
        mu = 100 * a[:, 0].sum() / a[:, 1].sum()
        I.append(np.c_[np.array([[ix[e] for e in f] for f in SR[s]['off']]), np.array([[P + ix[e] for e in f] for f in SR[s]['de']]),
                       np.full(m, 2 * P), np.full(m, 2 * P + 1)])
        V.append(np.c_[np.ones((m, 10)), a[:, 2], np.clip(a[:, 3], -25, 25) / 10])
        Y.append(100 * a[:, 0] / a[:, 1] - mu); W0.append(a[:, 1]); D.append(a[:, 4])
    I = np.vstack(I); V = np.vstack(V); Y = np.concatenate(Y); W0 = np.concatenate(W0); D = np.concatenate(D)
    Y = Y - (b0[I] * V).sum(1); Q = 2 * P + 2
    w = W0 * .5 ** ((D.max() - D) / H)
    A = np.zeros(Q * Q); b = np.zeros(Q)
    for c in range(0, len(w), 40000):
        sl = slice(c, c + 40000); i_, v_, w_ = I[sl], V[sl], w[sl]
        A += np.bincount((i_[:, :, None] * Q + i_[:, None, :]).ravel(), weights=(v_[:, :, None] * v_[:, None, :] * w_[:, None, None]).ravel(), minlength=Q * Q)
        b += np.bincount(i_.ravel(), weights=(v_ * (w_ * Y[sl])[:, None]).ravel(), minlength=Q)
    reg = np.full(Q, float(LAM)); reg[-2:] = 1e-6
    d = np.linalg.solve(A.reshape(Q, Q) + np.diag(reg), b)
    dev = {mp[e]: (float(d[i]), float(-d[P + i])) for e, i in ix.items() if e in mp and has[i]}
    teams = {}
    for pid in dev: teams.setdefault(B[pid].get('tm'), []).append(pid)
    out = {}
    for t, ps in teams.items():                    # inside each season-n team, weighted by minutes
        wt = np.array([max(B[p]['mp'], 1) for p in ps], float); M = np.array([dev[p] for p in ps])
        mu = (M * wt[:, None]).sum(0) / wt.sum()
        for p, x in zip(ps, M): out[p] = [round(G * (x[0] - mu[0]), 2), round(G * (x[1] - mu[1]), 2)]
    return out


def load():
    return json.load(open(FN)) if os.path.exists(FN) else {'H': H, 'lam': LAM, 'g': G, 'seasons': {}, 'read': {}}


def run(seasons):
    J = load(); SR = {}
    for n in seasons:
        for s in (n - 2, n - 1, n):
            if s >= FIRST - 1 and s not in SR:
                if n == X.current_season():
                    L.season(s)                    # pulls (8 at a time) any final game the stint cache lacks: a cold cache, today's games
                SR[s] = season_rows(s); print('stints', s, SR[s]['games'], 'games', SR[s]['read'], 'read', flush=True)
        live = n == X.current_season()
        short = [s for s in (n - 2, n - 1, n) if s in SR and SR[s]['games'] and SR[s]['read'] < MIN_READ * SR[s]['games']]
        if short or not os.path.exists(os.path.join(X.OUT, f'{n}.json')):
            print(n, 'kept: stints short for', short); continue
        B = board(n)
        J['seasons'][str(n)] = fit(n, SR, B)
        J['read'][str(n)] = [[SR[s]['games'], SR[s]['read']] for s in (n - 2, n - 1, n) if s in SR]
        print(n, len(J['seasons'][str(n)]), 'players', flush=True)
        if live: J['asof'] = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
    J['H'], J['lam'], J['g'] = H, LAM, G
    rf = os.path.join(X.ROOT, 'data', 'arkpm_within_research.json')     # the held-out test, for Process
    if os.path.exists(rf):
        R = json.load(open(rf)); c = R['cand']['rapm within']
        J['test'] = {'team0': R['base']['team'], 'team1': c['team'], 'teamP': c['teamP'], 'player0': R['base']['player'],
                     'player1': c['player'], 'wtT': c['wtT']}
    json.dump(J, open(FN, 'w'), separators=(',', ':'))
    X._WI.clear()


def apply(n):
    """reapply pARKPM to season n's board file with the layer as it now stands"""
    fn = os.path.join(X.OUT, f'{n}.json'); d = json.load(open(fn)); hist = (X.pxpm_hist(n), X.shrink_prior(n))
    for p in d['players']: X.pxpm(p, d['games'], hist, n)
    json.dump(d, open(fn, 'w'), separators=(',', ':'))


def test():
    J = load(); bad = []
    for s, v in J['seasons'].items():
        B = board(int(s)) if os.path.exists(os.path.join(X.OUT, f'{s}.json')) else {}
        tm = {}
        for pid, (o, d) in v.items():
            if pid in B: tm.setdefault(B[pid].get('tm'), []).append((B[pid]['mp'], o, d))
        for t, rows in tm.items():
            w = sum(max(m, 1) for m, _, _ in rows)
            if abs(sum(max(m, 1) * o for m, o, _ in rows) / w) > .05: bad.append((s, t, 'offense mean'))
        if v and max(abs(x) for o_d in v.values() for x in o_d) > 12: bad.append((s, 'size'))
    print('nba_within --test', 'ok' if not bad else bad[:5], len(J['seasons']), 'seasons')
    return not bad


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == '--test':
        sys.exit(0 if test() else 1)
    elif a and a[0] == '--current':
        n = X.current_season(); run([n]); apply(n); X.write_index()
    elif a and a[0] == '--all':
        run(list(range(FIRST, X.current_season() + 1)))
    else:
        run([int(x) for x in a])
