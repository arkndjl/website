#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md here: this season's games in the games share behind the minutes left. Needs the stint cache.
python3 scripts/research/audit_jan02/nba/share.py -> share.json"""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..')); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nba_espn as E, nba_lineups as L
CUTS, G0 = (20, 34, 50, 65), 15


def logs(S):
    """{club: number of games}, {player: [(club, club game number, minutes)]}"""
    n, pl = {}, {}
    for g in sorted((g for g in E.games(S) if g['type'] == 2 and g['final']), key=lambda g: g['tip']):
        fn = os.path.join(L.CACHE, f"{g['id']}.json")
        r = json.load(open(fn)) if os.path.exists(fn) else None
        if not r or not r.get('st'): continue
        m = {}
        for h5, a5, sec, *_ in r['st']:
            for five, t in ((h5, r['h']), (a5, r['a'])):
                for p in five: m[p, t] = m.get((p, t), 0) + sec / 60
        for t in (r['h'], r['a']): n[t] = n.get(t, 0) + 1
        for (p, t), x in m.items(): pl.setdefault(p, []).append((t, n[t], x))
    return n, pl


def rows(S, D):
    n, pl = D[S]; pn, pp = D[S - 1]; out = []
    for p, L_ in pl.items():
        last = pp.get(p, [])
        for c in CUTS:
            a = [x for x in L_ if x[1] <= c]; b = [x for x in L_ if x[1] > c]
            if not a or n[a[-1][0]] <= c: continue
            G = n[a[-1][0]]; g, m = len(a), sum(x[2] for x in a); lg = len(last); lG = max((pn[t] for t, _, _ in last), default=0)
            lm = sum(x[2] for x in last) / lg if lg else None
            mpg = (m + G0 * lm) / (g + G0) if lm is not None else m / g
            out.append((c, mpg, lg, lG, g, c, sum(x[2] for x in b) / (G - c)))
    return np.array(out, float)


def main():
    with ProcessPoolExecutor(3) as ex: D = dict(zip(range(2013, 2027), ex.map(logs, range(2013, 2027))))
    SE = list(range(2014, 2027)); Z = {S: rows(S, D) for S in SE}
    sh0 = lambda z: np.minimum(1, (z[:, 2] + 16) / (z[:, 3] + 20))
    sh = lambda z, w, k: np.minimum(1, (w * z[:, 2] + z[:, 4] + .8 * k) / (w * z[:, 3] + z[:, 5] + k))
    er = lambda z, s, c=None: float(np.abs(z[:, 1] * s - z[:, 6])[(z[:, 0] == c) if c else slice(None)].mean())
    K = [(w, k) for w in (0, .25, .5, 1) for k in (5, 10, 20, 40)]
    pick = {S: min(K, key=lambda q: sum(er(Z[x], sh(Z[x], *q)) for x in SE if x != S)) for S in SE}
    tt = lambda d: round(float(np.mean(d) / (np.std(d, ddof=1) / len(d) ** .5)), 2); res = {'n': sum(len(z) for z in Z.values()), 'pick': {S: pick[S] for S in SE}}
    for c in (None, *CUTS):
        a = [er(Z[S], sh0(Z[S]), c) for S in SE]; b = [er(Z[S], sh(Z[S], *pick[S]), c) for S in SE]; d = np.subtract(b, a)
        res[str(c or 'all')] = {'mae': [round(float(np.mean(a)), 3), round(float(np.mean(b)), 3)], 't': tt(d), 'won': int((d < 0).sum()), 'of': len(d)}
    res['bias34'] = [round(float(np.mean(np.concatenate([(Z[S][:, 1] * f(S) - Z[S][:, 6])[Z[S][:, 0] == 34] for S in SE]))), 3) for f in (lambda S: sh0(Z[S]), lambda S: sh(Z[S], *pick[S]))]
    print(json.dumps(res, indent=1)); json.dump(res, open(os.path.join(HERE, 'share.json'), 'w'), indent=1)


if __name__ == '__main__': main()
