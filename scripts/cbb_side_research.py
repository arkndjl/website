#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""College basketball O-ARKPM and D-ARKPM against the public halves (Nov 30 2026), the NBA test (scripts/nba_side_research.py)
on Barttorvik's season files.

Each side of rARKPM (O-BPM / D-BPM plus the team's game-BPM shift, scripts/cbb_xpm.py rxpm_lines), O-BPM / D-BPM and the game
BPM halves, three ways: (1) this season's team adjusted offense / defense from the
minutes-weighted sum x 5, (2) next season's from this season's value x next season's share of team minutes (a player
with no line last season takes the under-200-minute mean), (3) player r with next season's public halves (200+ minutes).
Ideas carried over from the NBA rounds, each picked on the other pairs and scored on the held-out pair (pass: P(better)
>= .9 over 2,000 resamples of the pairs, more pairs won than lost):
  shrink  a low-minute row shrunk toward the low-minute mean by k minutes
  team    the NBA team adjustment (the team's sum is its adjusted efficiency) in place of the game-BPM shift
  box     box terms centred on the team (ridge on next season's team side)
-> data/cbb_side_research.json     python3 scripts/cbb_side_research.py"""
import json, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); sys.path.insert(0, HERE)
import cbb_data as D
import cbb_xpm as X
TA = os.path.join(HERE, '.cache', 'team_adj')
YEARS = list(range(2008, 2027)); PAIRS = YEARS[:-1]
BOX = {'o': ['ast', 'usg', 'ts', 'orb', 'to', 'ftr', 'tpa100'], 'd': ['stl', 'blk', 'drb', 'pfr', 'hti']}


def team_results(y):
    p = os.path.join(TA, f'tr{y}.json')
    if not os.path.exists(p): os.makedirs(TA, exist_ok=True); D.fetch(f'https://barttorvik.com/{y}_team_results.json', p, 1)
    out = {r[1]: [float(r[4]), float(r[6])] for r in json.load(open(p))}
    mo = np.mean([v[0] for v in out.values()]); md = np.mean([v[1] for v in out.values()])
    return {t: {'o': v[0] - mo, 'd': md - v[1]} for t, v in out.items()}


S, TR = {}, {}
for y in YEARS:
    L = {}
    for r in D.load_bt(y):
        r['e'] = X.mins(r)
        if not r['e'] or r.get('obpm') is None or r.get('dbpm') is None or not r.get('pid'): continue
        if r['pid'] not in L or r['e'] > L[r['pid']]['e']: L[r['pid']] = r
    X.rxpm_lines(list(L.values()))
    S[y] = L; TR[y] = team_results(y)
TM = {y: defaultdict(float) for y in YEARS}
for y in YEARS:
    for r in S[y].values(): TM[y][r['team']] += r['e']
M = {'o': {'O-ARKPM': 'oxpm', 'O-BPM': 'obpm', 'O-GBPM': 'ogbpm'}, 'd': {'D-ARKPM': 'dxpm', 'D-BPM': 'dbpm', 'D-GBPM': 'dgbpm'}}


def field(n, k): return {pid: r[k] for pid, r in S[n].items() if r.get(k) is not None and np.isfinite(r[k])}


def fill(vals, n):
    v = [x for pid, x in vals.items() if S[n][pid]['e'] < 200]; return float(np.mean(v)) if v else 0.0


def rows(vals, n, sd, at=1):
    """(team sum, team side) for season n + at from season-n values"""
    f = fill(vals, n); q = defaultdict(float); m = n + at
    for pid, r in S[m].items(): q[r['team']] += vals.get(pid, f) * 5 * r['e'] / TM[m][r['team']]
    return [(q[t], TR[m][t][sd]) for t in sorted(q) if t in TR[m]]


def r2(rw): a = np.array(rw); return float(np.corrcoef(a[:, 0], a[:, 1])[0, 1] ** 2)


def wcorr(rw):
    a = np.array(rw); w = a[:, 2]; x = a[:, 0] - np.average(a[:, 0], weights=w); y = a[:, 1] - np.average(a[:, 1], weights=w)
    return float((w * x * y).sum() / np.sqrt((w * x * x).sum() * (w * y * y).sum()))


def player(V, tk):
    return wcorr(sum(([(V[n][pid], q[tk], q['e']) for pid, q in S[n + 1].items() if q['e'] >= 200 and pid in V[n] and q.get(tk) is not None] for n in PAIRS), []))


def shrunk(n, k_, k, cap=400):
    v = field(n, k_); mu = fill(v, n)
    return {pid: (S[n][pid]['e'] * x + k * mu) / (S[n][pid]['e'] + k) if cap is None or S[n][pid]['e'] < cap else x for pid, x in v.items()}


def teamadj(vals, n, sd):
    sm = defaultdict(float)
    for pid, v in vals.items(): sm[S[n][pid]['team']] += v * S[n][pid]['e']
    return {pid: v + (TR[n][S[n][pid]['team']][sd] / 5 - sm[S[n][pid]['team']] / TM[n][S[n][pid]['team']] if S[n][pid]['team'] in TR[n] else 0.0)
            for pid, v in vals.items()}


def main():
    rng = np.random.default_rng(0); pk = [rng.choice(PAIRS, len(PAIRS)) for _ in range(2000)]
    sc = lambda Q: np.array([r2(sum((Q[n] for n in p), [])) for p in pk])
    def verdict(Q, B):
        return {'team': round(r2(sum(Q.values(), [])), 4), 'live': round(r2(sum(B.values(), [])), 4), 'p_better': round(float((sc(Q) > sc(B)).mean()), 3),
                'pairsBetter': int(sum(r2(Q[n]) > r2(B[n]) for n in PAIRS)), 'of': len(PAIRS)}
    res = {'pairs': [PAIRS[0], PAIRS[-1]], 'sides': {}, 'ideas': {}}
    for sd, mm in M.items():
        Q, out = {}, {}; pub = [k for m, k in mm.items() if 'BPM' in m]
        for m, k in mm.items():
            V = {n: field(n, k) for n in YEARS}; Q[m] = {n: rows(V[n], n, sd) for n in PAIRS}
            b, g = player(V, pub[0]), player(V, pub[1])
            out[m] = {'team': round(r2(sum(Q[m].values(), [])), 4), 'describe': round(r2(sum((rows(V[n], n, sd, 0) for n in YEARS), [])), 4),
                      'bpm': round(b, 4), 'gbpm': round(g, 4), 'avg': round((b + g) / 2, 4), 'n': sum(len(v) for v in Q[m].values())}
            print(sd, m, out[m], flush=True)
        lead = next(iter(mm)); a = sc(Q[lead])
        res['sides'][sd] = {'metrics': out, 'vs': {m: {'p_better': round(float((a > sc(Q[m])).mean()), 3),
                                                       'pairsBetter': int(sum(r2(Q[lead][n]) > r2(Q[m][n]) for n in PAIRS))} for m in mm if m != lead}}
        print(sd, res['sides'][sd]['vs'], flush=True)
        LIVE = Q[lead]; k_ = mm[lead]; idea = {}
        def grid(name, make, pars):
            G = {p: {n: rows(make(n, p), n, sd) for n in PAIRS} for p in pars}; Qh, picks = {}, {}
            for h in PAIRS:
                best = max(pars, key=lambda p: r2(sum((G[p][n] for n in PAIRS if n != h), []))); picks[h] = best; Qh[h] = G[best][h]
            idea[name] = {**verdict(Qh, LIVE), 'picks': sorted(set(map(str, picks.values()))), 'grid': {str(p): round(r2(sum(G[p].values(), [])), 4) for p in pars}}
            print(sd, name, idea[name], flush=True)
        grid('shrink', lambda n, p: shrunk(n, k_, p[0], p[1]), [(0, 400)] + [(k, c) for k in (50, 100, 200, 400) for c in (200, 400, None)])
        grid('team', lambda n, p: teamadj(field(n, {'xpm': k_, 'bpm': pub[0], 'gbpm': pub[1]}[p]), n, sd) if p != 'live' else field(n, k_), ['live', 'xpm', 'bpm', 'gbpm'])
        # box terms centred on the team
        cols = BOX[sd]; Xn = {}
        for n in PAIRS:
            ids = list(field(n, k_)); e = np.array([S[n][i]['e'] for i in ids]); cc = [LIVE[n]]
            for c in cols:
                x = np.array([S[n][i].get(c) if S[n][i].get(c) is not None else np.nan for i in ids], float); ok = np.isfinite(x)
                mu = np.average(x[ok], weights=e[ok]); sdv = np.sqrt(np.average((x[ok] - mu) ** 2, weights=e[ok]))
                z = np.where(ok, (x - mu) / sdv, 0.0) * e / (e + 200); zd = dict(zip(ids, z.tolist()))
                sm = defaultdict(float)
                for i in ids: sm[S[n][i]['team']] += zd[i] * S[n][i]['e']
                zc = {i: zd[i] - sm[S[n][i]['team']] / TM[n][S[n][i]['team']] for i in ids}
                f0 = fill(zc, n); q = defaultdict(float)
                for pid, r in S[n + 1].items(): q[r['team']] += zc.get(pid, 0.0) * 5 * r['e'] / TM[n + 1][r['team']]
                cc.append([(q[t],) for t in sorted(q) if t in TR[n + 1]])
            Xn[n] = (np.array([[c[i][0] for c in cc] for i in range(len(LIVE[n]))]), np.array([r[1] for r in LIVE[n]]))
        def fit(tr, lam, use):
            x = np.vstack([Xn[n][0][:, use] for n in tr]); y = np.concatenate([Xn[n][1] for n in tr]); P_ = np.eye(len(use)) * lam; P_[0, 0] = 0
            return np.linalg.solve(x.T @ x + P_, x.T @ y)
        def loo(use, lam=30):
            Qh, bs = {}, []
            for h in PAIRS:
                b = fit([n for n in PAIRS if n != h], lam, use); bs.append(b[1:] / b[0]); Qh[h] = list(zip((Xn[h][0][:, use] @ b).tolist(), Xn[h][1].tolist()))
            return Qh, np.mean(bs, axis=0)
        Qh, b = loo(list(range(len(cols) + 1))); idea['box'] = {**verdict(Qh, LIVE), 'terms': cols, 'beta': [round(float(v), 3) for v in b]}
        print(sd, 'box', idea['box'], flush=True)
        for j, c in enumerate(cols):
            Qh, b = loo([0, j + 1]); idea['box ' + c] = {**verdict(Qh, LIVE), 'beta': round(float(b[0]), 3)}; print(sd, c, idea['box ' + c], flush=True)
        res['ideas'][sd] = idea
    # what ships: every row shrunk SHIP_K minutes toward the under-200-minute mean, per side (cbb_xpm.rxpm_stab), and the same shrink on the public halves
    res['ship'] = {'k': X.STAB_K}
    for sd, keys in (('o', ('oxpm', 'obpm', 'ogbpm')), ('d', ('dxpm', 'dbpm', 'dgbpm')), ('net', ('xpm', 'bpm', 'gbpm'))):
        tg = lambda vals, n, at=1: rows(vals, n, sd, at) if sd != 'net' else [(a[0], a[1] + b[1]) for a, b in zip(rows(vals, n, 'o', at), rows(vals, n, 'd', at))]
        Q = {}; o = {}
        for nm, k_, k in (('ARKPM', keys[0], X.STAB_K), ('ARKPM before', keys[0], 0), ('BPM', keys[1], 0), ('GBPM', keys[2], 0), ('BPM shrunk', keys[1], X.STAB_K), ('GBPM shrunk', keys[2], X.STAB_K)):
            V = {n: shrunk(n, k_, k, None) if k else field(n, k_) for n in YEARS}; Q[nm] = {n: tg(V[n], n) for n in PAIRS}
            b, g = player(V, keys[1]), player(V, keys[2])
            o[nm] = {'team': round(r2(sum(Q[nm].values(), [])), 4), 'describe': round(r2(sum((tg(V[n], n, 0) for n in YEARS), [])), 4), 'avg': round((b + g) / 2, 4)}
        a = sc(Q['ARKPM'])
        for nm in o:
            if nm != 'ARKPM': o[nm].update(p_better=round(float((a > sc(Q[nm])).mean()), 3), pairsBetter=int(sum(r2(Q['ARKPM'][n]) > r2(Q[nm][n]) for n in PAIRS)))
        res['ship'][sd] = o; print('ship', sd, o, flush=True)
    json.dump(res, open(os.path.join(ROOT, 'data', 'cbb_side_research.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
