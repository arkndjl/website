#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md here: a ridge RAPM on ESPN lineup stints, three seasons under a decay by days, shrunk to pARKPM, with home
court and the score margin controlled; its deviation from the prior as a term on pARKPM. -> data/arkpm_rapm_research.json

    python3 scripts/nba_lineups.py --pull 2013 2026      # the stint cache (about 90 minutes, not in the repo)
    python3 scripts/research/arkpm_rapm_dec18/test.py [project files dir]"""
import datetime as dt, itertools, json, math, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nba_espn as E
import nba_lineups as L
import nba_pxpm_research as R
import nba_xpm as X

HS = (180, 365, 730); LAMS = (2000, 5000, 15000, 50000); GRID = list(itertools.product(HS, LAMS))
PAIRS = list(range(2014, 2026)); FIRST = 2013
NOX = (X.PXPM_MU['o'][0], X.PXPM_MU['d'][0])
TMP = os.path.join(ROOT, 'scripts', '.cache', 'nba', 'arkpm_rapm_dev.pkl')


def season_rows(S):
    """season S's rows: offense five, defense five (ESPN ids), points, possessions, home offense, offense's lead at the
    stint's start, day; and ESPN id -> name, games listed, games read"""
    off, de, num, nm = [], [], [], {}
    gs = [g for g in E.games(S) if g['type'] == 2 and g['final']]; got = 0
    for g in gs:
        fn = os.path.join(L.CACHE, f"{g['id']}.json")
        if not os.path.exists(fn): continue
        r = json.load(open(fn))
        if not r or not r.get('st'): continue
        got += 1; nm.update(r.get('nm') or {})
        day = dt.date.fromisoformat(g['tip'][:10]).toordinal(); hs = as_ = 0
        for h5, a5, sec, hp, ap, ph, pa, gt in r['st']:
            if not gt and len(h5) == 5 and len(a5) == 5:
                if ph > 0: off.append(h5); de.append(a5); num.append((hp, ph, 1, hs - as_, day))
                if pa > 0: off.append(a5); de.append(h5); num.append((ap, pa, 0, as_ - hs, day))
            hs += hp; as_ += ap
    return {'off': off, 'de': de, 'num': np.array(num, float), 'nm': nm, 'games': len(gs), 'read': got}


def name_map(S, nm):
    """ESPN id -> the ARKPM file's id for season S, by name"""
    by = {}
    for p in json.load(open(os.path.join(X.OUT, f'{S}.json')))['players']:
        by.setdefault(X.norm(p['n']), p['id'])
    return {eid: by[X.norm(n)] for eid, n in nm.items() if X.norm(n) in by}


def prior(n, pid):
    p = R.S[n]['p'].get(pid) if pid else None
    if not p or p.get('soxpm') is None or p.get('sxn') is None: return None
    ag = p['sxpm'] - p['sxn']; sw = p.get('sw') or (0, 0)        # before the lineup layer shipped Dec 21 (scripts/nba_within.py)
    return p['soxpm'] - sw[0] - .75 * ag, p['sdxpm'] - sw[1] - .25 * ag


def fit(n, SR):
    """season n: {(H, lam): {ARKPM id: (offense deviation, defense deviation, good sign)}}, the controls, coverage"""
    ss = [s for s in (n - 2, n - 1, n) if s in SR]
    ids = sorted({e for s in ss for k in ('off', 'de') for five in SR[s][k] for e in five}); ix = {e: i for i, e in enumerate(ids)}; P = len(ids)
    mp = name_map(n, {k: v for s in ss for k, v in SR[s]['nm'].items()})
    b0 = np.zeros(2 * P + 2); has = np.zeros(P, bool)
    for e, i in ix.items():
        q = prior(n, mp.get(e)); has[i] = q is not None; o, d = q or NOX
        b0[i], b0[P + i] = o, -d
    I, V, Y, W0, D = [], [], [], [], []
    for s in ss:
        r = SR[s]; a = r['num']; m = len(a)
        mu = 100 * a[:, 0].sum() / a[:, 1].sum()
        io = np.array([[ix[e] for e in f] for f in r['off']]); idf = np.array([[P + ix[e] for e in f] for f in r['de']])
        I.append(np.c_[io, idf, np.full(m, 2 * P), np.full(m, 2 * P + 1)])
        V.append(np.c_[np.ones((m, 10)), a[:, 2], np.clip(a[:, 3], -25, 25) / 10])
        Y.append(100 * a[:, 0] / a[:, 1] - mu); W0.append(a[:, 1]); D.append(a[:, 4])
    I = np.vstack(I); V = np.vstack(V); Y = np.concatenate(Y); W0 = np.concatenate(W0); D = np.concatenate(D)
    Y = Y - (b0[I] * V).sum(1); end = D.max(); Q = 2 * P + 2
    out, ctl = {}, {}
    for H in HS:
        w = W0 * .5 ** ((end - D) / H)
        A = np.zeros(Q * Q); b = np.zeros(Q)
        for c in range(0, len(w), 40000):
            sl = slice(c, c + 40000); i_, v_, w_ = I[sl], V[sl], w[sl]
            flat = (i_[:, :, None] * Q + i_[:, None, :]).ravel(); val = (v_[:, :, None] * v_[:, None, :] * w_[:, None, None]).ravel()
            A += np.bincount(flat, weights=val, minlength=Q * Q)
            b += np.bincount(i_.ravel(), weights=(v_ * (w_ * Y[sl])[:, None]).ravel(), minlength=Q)
        A = A.reshape(Q, Q)
        for lam in LAMS:
            reg = np.full(Q, float(lam)); reg[-2:] = 1e-6
            d = np.linalg.solve(A + np.diag(reg), b)
            out[(H, lam)] = {mp[e]: (float(d[i]), float(-d[P + i])) for e, i in ix.items() if e in mp and has[i]}
            ctl[(H, lam)] = (float(d[-2]), float(d[-1]))
    poss = sum(SR[s]['num'][:, 1].sum() for s in ss)
    return out, ctl, {'players': P, 'joined': int(has.sum()), 'possessions': int(poss)}


def build():
    if os.path.exists(TMP): return pickle.load(open(TMP, 'rb'))
    SR = {}; cov = {}
    for S in range(FIRST, 2027):
        SR[S] = season_rows(S); cov[S] = [SR[S]['games'], SR[S]['read'], int(SR[S]['num'][:, 1].sum() / 2)]
        print('rows', S, cov[S], flush=True)
    DEV, CTL, INFO = {}, {}, {}
    for n in PAIRS:
        DEV[n], CTL[n], INFO[n] = fit(n, SR); print('fit', n, INFO[n], flush=True)
    pickle.dump((DEV, CTL, INFO, cov), open(TMP, 'wb'))
    return DEV, CTL, INFO, cov


def live(n):
    """pARKPM's sides as tested here: before the lineup layer (`sw`) that shipped on Dec 21 2026"""
    return {pid: (p['soxpm'] - (p.get('sw') or (0, 0))[0], p['sdxpm'] - (p.get('sw') or (0, 0))[1])
            for pid, p in R.S[n]['p'].items() if p.get('soxpm') is not None}


def tot(v): return {pid: a + b for pid, (a, b) in v.items()}


def side(v, i): return {pid: x[i] for pid, x in v.items()}


LG = R.T.groupby('year')[['off_rtg', 'def_rtg']].mean()
SIDE = {(r.year, r.tm): (r.off_rtg - LG.off_rtg[r.year], LG.def_rtg[r.year] - r.def_rtg) for r in R.T.itertuples()}   # against the league that season


def team_side(vals, n, i):
    return [(x, SIDE[(n + 1, t)][i]) for (x, _), t in zip(R.team_rows(vals, n), team_order(n))]


def team_order(n):
    seen = []
    for r in R.P[R.P.year == n + 1].itertuples():
        if r.tm not in seen: seen.append(r.tm)
    return [t for t in seen if (n + 1, t) in R.NET]


def main():
    DEV, CTL, INFO, cov = build()
    TP = [n for n in R.TEAMPAIRS if n in PAIRS]

    def cand(n, g):
        if g is None: return live(n)
        d = DEV[n][g]; return {pid: (a + d[pid][0], b + d[pid][1]) if pid in d else (a, b) for pid, (a, b) in live(n).items()}
    G = [None] + GRID
    PR = {g: {n: R.pl_rows(tot(cand(n, g)), n) for n in PAIRS} for g in G}
    TR = {g: {n: R.team_rows(tot(cand(n, g)), n) for n in TP} for g in G}
    rng = np.random.default_rng(0); bk = [rng.choice(TP, len(TP)) for _ in range(2000)]
    boot = lambda q: np.array([R.r2(sum((q[n] for n in p), [])) for p in bk]); bb = boot(TR[None])
    res = {'pairs': {'player': PAIRS, 'team': TP}, 'coverage': {str(s): v for s, v in cov.items()}, 'fit': {str(n): v for n, v in INFO.items()},
           'base': {'player': round(R.rmse(sum(PR[None].values(), [])), 4), 'team': round(R.r2(sum(TR[None].values(), [])), 4)},
           'grid': {f'{g[0]}/{g[1]}': {'player': round(R.rmse(sum(PR[g].values(), [])), 4), 'team': round(R.r2(sum(TR[g].values(), [])), 4),
                                      'teamP': round(float((boot(TR[g]) > bb).mean()), 3),
                                      'home': round(float(np.mean([CTL[n][g][0] for n in PAIRS])), 2), 'lead10': round(float(np.mean([CTL[n][g][1] for n in PAIRS])), 2)}
                    for g in GRID}, 'arms': {}}
    print('live', res['base']); [print(k, v) for k, v in res['grid'].items()]
    pickA = lambda h: min(G, key=lambda g: R.rmse(sum((PR[g][n] for n in PAIRS if n != h), [])))
    pickB = lambda h: max(G, key=lambda g: R.r2(sum((TR[g][n] for n in TP if n != h), [])))
    for name, pk in (('A', pickA), ('B', pickB)):
        picks = {h: pk(h) for h in PAIRS}
        ph = {h: PR[picks[h]][h] for h in PAIRS}; th = {h: TR[picks[h]][h] for h in TP}
        a = {n: R.rmse(ph[n]) for n in PAIRS}; b = {n: R.rmse(PR[None][n]) for n in PAIRS}
        d = np.array([a[n] - b[n] for n in PAIRS]); sd = d.std(ddof=1); t = float(d.mean() / (sd / math.sqrt(len(d)))) if sd > 0 else 0.0
        o = {'player': round(R.rmse(sum(ph.values(), [])), 4), 'playerT': round(t, 2), 'playerBetter': int((d < 0).sum()), 'of': len(d),
             'team': round(R.r2(sum(th.values(), [])), 4), 'teamP': round(float((boot(th) > bb).mean()), 3),
             'teamPairsBetter': int(sum(R.r2(th[n]) > R.r2(TR[None][n]) for n in TP)),
             'picks': {str(h): (list(g) if g else 'live') for h, g in picks.items()}}
        for i, s in ((0, 'offense'), (1, 'defense')):
            o[s] = [round(R.r2(sum((team_side(side(cand(n, None), i), n, i) for n in TP), [])), 4),
                    round(R.r2(sum((team_side(side(cand(n, picks[n]), i), n, i) for n in TP), [])), 4)]
        o['pass'] = bool(t <= -2 and o['teamP'] >= .9) if name == 'A' else bool(o['teamP'] >= .9 and t < 2)
        res['arms'][name] = o; print(name, o, flush=True)
    json.dump(res, open(os.path.join(ROOT, 'data', 'arkpm_rapm_research.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
