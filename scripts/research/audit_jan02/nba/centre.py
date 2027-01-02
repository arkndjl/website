#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md here: which club's mean the two NBA lineup layers take out for a traded player.
python3 scripts/nba_lineups.py --pull 2013 2026, then python3 scripts/research/audit_jan02/nba/centre.py -> centre.json"""
import importlib.util, json, os, pickle, sys
from concurrent.futures import ProcessPoolExecutor
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
_s = importlib.util.spec_from_file_location('credit', os.path.join(HERE, '..', '..', 'flagship_dec23', 'nba_credit.py')); C = importlib.util.module_from_spec(_s); _s.loader.exec_module(C)
W, R, Q = C.W, C.R, C.W.Q
C.LAMS = (5000,); SEAS = list(range(2014, 2027)); PAIRS = Q.PAIRS
TMP = os.path.join(ROOT, 'scripts', '.cache', 'nba', 'centre_jan02.pkl')


def clubs(s):
    """{player: {club: possessions}} and his last club, from a season's rows"""
    po, last = {}, {}
    for o5, d5, (pts, pos, g, lead), (to, td) in zip(s['off'], s['de'], s['num'], s['tm']):
        for five, t in ((o5, to), (d5, td)):
            for p in five:
                if p: q = po.setdefault(p, {}); q[t] = q.get(t, 0) + pos; last[p] = t
    return po, last


def centre(n, adj, po, last, arm):
    if arm == 'A': return W.centre(n, adj)
    if arm == 'C': po = {p: {last[p]: sum(q.values())} for p, q in po.items()}
    sm, w = {}, {}
    for p, x in adj.items():
        for t, k in po.get(p, {}).items(): sm[t] = sm.get(t, 0) + k * np.asarray(x); w[t] = w.get(t, 0) + k
    out = {}
    for p, x in adj.items():
        q = po.get(p)
        out[p] = np.asarray(x) - sum(k * sm[t] / w[t] for t, k in q.items()) / sum(q.values()) if q else np.zeros(2)
    return out


def raw(n, s):
    """the ridge's deviations before any centring"""
    f = W.centre; W.centre = lambda n, a: a
    try: return C.layers(n, s)[5000]
    finally: W.centre = f


def one(n):
    s = W.load(n); gi = s['num'][:, 2].astype(int) // 2; V = C.shown(n); po, last = clubs(s)
    so, se = C.part(s, gi % 2 == 1), C.part(s, gi % 2 == 0); ev = W.WT(se); oc = clubs(so); dv = raw(n, so)
    mv = {p for p, q in po.items() if len(q) > 1}
    i = np.zeros(ev.n, bool); i[[ev.ix[p] for p in mv if p in ev.ix]] = True; has = i[ev.O].any(1) | i[ev.D].any(1)
    r = {'movers': len(mv)}
    for a in 'ABC':
        v = C.add(V, centre(n, dv, *oc, a), .5); e = (ev.ydm - ev.dm(ev.pred(v))) ** 2
        r[a] = (float(np.average(e, weights=ev.w)), float(np.average(e[has], weights=ev.w[has])))
    full = raw(n, s); r['full'] = {a: centre(n, full, po, last, a) for a in 'ABC'}; r['clubs'] = (po, last)
    print(n, {k: r[k] for k in ('movers', 'A', 'B', 'C')}, flush=True); return n, r


def tt(d): d = np.array(d); return round(float(d.mean() / (d.std(ddof=1) / len(d) ** .5)), 2)


def main():
    if os.path.exists(TMP): Z = pickle.load(open(TMP, 'rb'))
    else:
        with ProcessPoolExecutor(3) as ex: Z = dict(ex.map(one, SEAS))
        pickle.dump(Z, open(TMP, 'wb'))
    tot = lambda V: {p: o + x for p, (o, x) in V.items()}; pool = lambda q, k: R.r2(sum((q[n] for n in k), [])); rng = np.random.default_rng(0)
    res = {'arkpm': {}, 'parkpm': {}}

    def team(vals, TP, o):
        T = {a: {n: R.team_rows(tot(vals(n, a)), n) for n in TP} for a in 'ABC'}; bk = [rng.choice(TP, len(TP)) for _ in range(2000)]
        for a in 'ABC': o[a]['team'] = round(pool(T[a], TP), 4); o[a]['pBetter'] = round(float(np.mean([pool(T[a], k) > pool(T['A'], k) for k in bk])), 3)

    o = res['arkpm']
    for a in 'ABC':
        o[a] = {'within': round(float(np.mean([Z[n][a][0] for n in SEAS])), 3)}
        if a != 'A':
            for j, k in ((0, 't'), (1, 'tMovers')): d = [Z[n][a][j] - Z[n]['A'][j] for n in SEAS]; o[a][k] = tt(d); o[a][k + 'Won'] = int(sum(x < 0 for x in d)); o[a][k + 'Mean'] = round(float(np.mean(d)), 4)
    team(lambda n, a: C.add(C.shown(n), Z[n]['full'][a], .5), [n for n in R.TEAMPAIRS if n in SEAS], o)
    DEV = Q.build()[0]; o = res['parkpm']; E = {a: {} for a in 'ABC'}; VV = {}
    for n in PAIRS:
        w = W.WT(W.load(n + 1)); b = Q.live(n); dv = {p: np.array(v) for p, v in DEV[n][(180, 15000)].items() if p in b}
        mv = {p for p, q in Z[n]['clubs'][0].items() if len(q) > 1}; i = np.zeros(w.n, bool); i[[w.ix[p] for p in mv if p in w.ix]] = True; has = i[w.O].any(1) | i[w.D].any(1)
        for a in 'ABC':
            L = centre(n, dv, *Z[n]['clubs'], a); v = VV[n, a] = {p: (x + 2 * L[p][0], y + 2 * L[p][1]) if p in L else (x, y) for p, (x, y) in b.items()}
            e = (w.ydm - w.dm(w.pred(v))) ** 2; E[a][n] = (float(np.average(e, weights=w.w)), float(np.average(e[has], weights=w.w[has])))
        print('p', n, {a: [round(x, 3) for x in E[a][n]] for a in 'ABC'}, flush=True)
    for a in 'ABC':
        o[a] = {'within': round(float(np.mean([E[a][n][0] for n in PAIRS])), 3)}
        if a != 'A':
            for j, k in ((0, 't'), (1, 'tMovers')): d = [E[a][n][j] - E['A'][n][j] for n in PAIRS]; o[a][k] = tt(d); o[a][k + 'Won'] = int(sum(x < 0 for x in d)); o[a][k + 'Mean'] = round(float(np.mean(d)), 4)
    team(lambda n, a: VV[n, a], [n for n in R.TEAMPAIRS if n in PAIRS], o)
    res['movers'] = {n: Z[n]['movers'] for n in SEAS}
    print(json.dumps(res, indent=1)); json.dump(res, open(os.path.join(HERE, 'centre.json'), 'w'), indent=1)


if __name__ == '__main__': main()
