#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md M3: last salary as a share of the cap, as a term on pARKPM. python3 scripts/research/flagship_dec23/nba_market.py -> nba_market.json"""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..')); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nba_pxpm_research as R                                                               # noqa: E402
import xaav as XA                                                                           # noqa: E402
SAL = json.load(open(os.path.join(ROOT, 'scripts', 'data', 'nba_salary_hist.json')))
FIRST = {}
for y in sorted(R.S):
    for p in R.S[y]['p']: FIRST.setdefault(p, y)
PP = list(range(2013, 2026)); TP = [n for n in R.TEAMPAIRS if n in PP]


def sig(n):
    s = SAL[str(n)]; cap = XA.NBA_CAP[n] * 1e6; out = {}
    for k in (0, 1):
        v = {p: math.log(max(s[p] / cap, .005)) for p in R.S[n]['p'] if s.get(p) and (n - FIRST[p] < 4 and FIRST[p] > 2010) == bool(k)}; m = np.mean(list(v.values()))
        for p, x in v.items(): out[p] = (k, x - m)
    return out


def main():
    SG = {n: sig(n) for n in PP}; live = {n: R.field(n, 'sxpm') for n in PP}; res = {}
    def fit(ns, raw=False):
        b = []
        for k in (0, 1):
            x, e, w = [], [], []
            for n in ns:
                nx = R.S[n + 1]['p']
                for p, (kk, s) in SG[n].items():
                    if kk == k and p in nx and nx[p]['mp'] >= 250 and p in live[n]: x.append((1, s, live[n][p])); e.append(nx[p]['xpm'] - live[n][p]); w.append(nx[p]['mp'])
            x = np.array(x, float); sw = np.sqrt(np.array(w, float)); b.append(np.linalg.lstsq(x[:, :2] * sw[:, None], np.array(e) * sw, rcond=None)[0][1])
        return b
    V = {}
    for n in PP:
        b = fit([m for m in PP if m != n]); V[n] = {p: v + (b[SG[n][p][0]] * SG[n][p][1] if p in SG[n] else 0) for p, v in live[n].items()}
    a = {n: R.rmse(R.pl_rows(live[n], n)) for n in PP}; c = {n: R.rmse(R.pl_rows(V[n], n)) for n in PP}; d = np.array([c[n] - a[n] for n in PP])
    A, C = ({n: R.team_rows(q[n], n) for n in TP} for q in (live, V)); pool = lambda Q, k: R.r2(sum((Q[n] for n in k), []))
    rng = np.random.default_rng(0); bk = [rng.choice(TP, len(TP)) for _ in range(2000)]
    res = {'b veteran, seasons 1-4': [round(float(x), 4) for x in fit(PP)], 'player': [round(R.rmse(sum((R.pl_rows(q[n], n) for n in PP), [])), 4) for q in (live, V)],
           't': round(float(d.mean() / (d.std(ddof=1) / len(d) ** .5)), 2), 'won': int((d < 0).sum()), 'of': len(d), 'team': [round(pool(A, TP), 4), round(pool(C, TP), 4)],
           'p': round(float(np.mean([pool(C, k) > pool(A, k) for k in bk])), 3), 'pairsWon': int(sum(R.r2(C[n]) > R.r2(A[n]) for n in TP)), 'pairs': len(TP)}
    print(res); json.dump(res, open(os.path.join(HERE, 'nba_market.json'), 'w'), indent=1)


if __name__ == '__main__': sys.argv = sys.argv[:1]; main()
