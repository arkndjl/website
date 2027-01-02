# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""S2 of prereg.md: the stay chance for a skater who missed time.
    python3 scripts/research/hockey_jan02/hurdle.py"""
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import harness as H                                     # noqa: E402
import nhl_games as G                                   # noqa: E402
import nhl_players as P                                 # noqa: E402

FS = (.25, .5, .75)
OUT = os.path.join(HERE, 'results.json')
GAMES = {2013: 48, 2020: 70, 2021: 56}
F = {S: json.load(open(os.path.join(G.WARD, f'{S}.json'))) for S in range(2009, 2027)}
IX = {S: {p['id']: p for p in d['players']} for S, d in F.items()}
EF, PF = json.load(open(P.EXITF)), json.load(open(P.PROJ))
CUTS = (2012, 2017, 2023)


def partial(S):
    """{share: ({skater id: games dressed by then}, {skater id: his club's games by then})}"""
    day = {str(g['id']): g['day'] for g in HIST if g['S'] == S and not g['po']}
    seq = defaultdict(list)
    for gid, by in G._lineups(S).items():
        if gid in day:
            for t, ids in by.items():
                seq[t].append((day[gid], ids))
    out = {}
    for f in FS:
        gp, tg = defaultdict(int), {}
        for t, v in seq.items():
            v.sort(key=lambda x: x[0])
            k = round(f * len(v))
            for _, ids in v[:k]:
                for x in ids:
                    gp[x[:-1]] += 1; tg[x[:-1]] = max(tg.get(x[:-1], 0), k)
        out[f] = (gp, tg)
    return out


def rows():
    R = []
    for S in range(CUTS[0], CUTS[2] + 1):
        pt = partial(S)
        for f in FS:
            gp, tg = pt[f]
            for i, n in gp.items():
                p = IX[S].get(i)
                if not p or p['grp'] == 'G' or p['age'] is None or not p['gp'] or p.get('pw0') is None:
                    continue
                toi = p['toi'] / p['gp'] * n
                if toi < 100 * f:
                    continue
                sh = min(1.0, n / tg[i]); k82 = 82 / tg[i]
                toi82, scale = toi * k82, n / p['gp'] * k82
                pw, A = p['pw0'] * scale, p['age'] - 27
                num, den = p['war'] * n / p['gp'], toi
                hist = []
                for w, j in ((.7, 1), (.5, 2)):
                    q = IX.get(S - j, {}).get(i)
                    if q:
                        num += w * q['war']; den += w * q['toi']
                    hist.append((q['toi'] * 82 / GAMES.get(S - j, 82)) if q else 0.0)
                pm = (num + 1600 * PF['mu'][p['grp']]) / (den + 1600) * toi82
                part = PF['skaters']
                x = [1.0, pw, pm]
                for g in part['grps']:
                    m = float(p['grp'] == g)
                    x += [m * A, m * A * A] + ([m] if g != part['grps'][0] else [])
                x += [pw * A, p['hpm'] - F[S]['repl'][p['grp']], math.log1p(toi82 / 100)]
                hz = [1.0, pw, A, A * A, math.log1p(toi82 / 100), sh]
                ex = P.exit_at(EF, 'skaters', f)
                fut = [IX[S + j].get(i) for j in (1, 2, 3)]
                R.append({'S': S, 'id': i, 'f': f, 'hz': hz, 'h2': hz + [math.log1p(sum(hist) / 200), float(not any(hist))],
                          'cond': sum(a * b for a, b in zip(ex['cc'], x)), 'ls': P._lg(ex['stay'], hz), 'li': P._lg(ex['il'], hz),
                          'stay': float(any(fut)), 'il': float(bool(fut[2])), 'sh': sh,
                          'y': sum(q['war'] * 82 / GAMES.get(S + j, 82) if q else 0.0 for j, q in zip((1, 2, 3), fut))})
    return R


def fit(X, y):
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1; mu[0], sd[0] = 0, 1
    return mu, sd, G.logit_fit((X - mu) / sd, y)


if __name__ == '__main__':
    HIST = G.load_hist()
    R = rows()
    S, f = np.array([r['S'] for r in R]), np.array([r['f'] for r in R])
    y3, cond, sh = (np.array([r[k] for r in R]) for k in ('y', 'cond', 'sh'))
    who = np.array([r['id'] for r in R])
    res = {'n': len(R)}
    pr = {}
    for tgt, lk in (('stay', 'ls'), ('il', 'li')):
        y = np.array([r[tgt] for r in R])
        pr[tgt] = {'live': np.array([r[lk] for r in R])}
        for arm, k in (('refit', 'hz'), ('hist', 'h2')):
            X, p = np.array([r[k] for r in R]), np.zeros(len(R))
            for s in sorted(set(S)):
                for ff in FS:
                    tr, te = (S != s) & (f == ff), (S == s) & (f == ff)
                    mu, sd, b = fit(X[tr], y[tr]); p[te] = G.sig((X[te] - mu) / sd @ b)
            pr[tgt][arm] = p
        L = {a: H.logloss(p, y) for a, p in pr[tgt].items()}
        for lab, mk in (('tune', S <= CUTS[1]), ('held', S > CUTS[1])):
            o = res.setdefault(tgt, {})[lab] = {a: round(float(v[mk].mean()), 5) for a, v in L.items()}
            for a, b in (('refit', 'live'), ('hist', 'live'), ('hist', 'refit')):
                o[f't {a} v {b}'] = round(float(H.paired(L[a][mk], L[b][mk], who[mk])['t']), 2)
        # skaters under half their club's games who had 1,000+ minutes the season before
        hurt = (sh < .5) & np.array([(IX[r['S'] - 1].get(r['id']) or {'toi': 0})['toi'] >= 1000 for r in R])
        res[tgt]['hurt'] = {'n': int(hurt.sum()), 'real': round(float(y[hurt].mean()), 3), **{a: round(float(p[hurt].mean()), 3) for a, p in pr[tgt].items()}}
    for lab, mk in (('tune', S <= CUTS[1]), ('held', S > CUTS[1])):
        E = {a: (p * cond - y3) ** 2 for a, p in pr['stay'].items()}
        res.setdefault('3Y', {})[lab] = {**{a: round(float(v[mk].mean()), 4) for a, v in E.items()},
                                         **{f't {a} v live': round(float(H.paired(E[a][mk], E['live'][mk], who[mk])['t']), 2) for a in ('refit', 'hist')}}
    allr = json.load(open(OUT)) if os.path.exists(OUT) else {}
    allr['S2'] = res
    json.dump(allr, open(OUT, 'w'), indent=1)
    print(json.dumps(res, indent=1))
