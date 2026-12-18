#!/usr/bin/env python3
"""ARKMETRICS NFL (Dec 17 2026), P3 of prereg.md: a predictive rate for kickers and punters.
Plays and points over expected as scripts/nfl_st_war.py (kick = FG + XP, punt; kick and punt returns reported beside them).
Forms, each a prediction of next season's points over expected a play (30+ plays next season, weighted by them):
    zero      the average specialist
    shrink1   this season's sum / (plays + K), the shipped K (data/nfl_st_war.json) and a K picked on the training seasons
    marcel3   seasons S, S-1, S-2 at 1 / .7 / .5: weighted sum / (weighted plays + K), K picked on the training seasons
One target season left out at a time, 2016-24 -> 2017-25.
    python3 scripts/research/arkmetrics_dec17/nfl/test_st.py   -> results_st.json"""
import json, math, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nfl_st_war as STW  # noqa: E402

YEARS = list(range(2016, 2026)); T = YEARS[:-1]
KS = (50, 100, 170, 250, 360, 500, 700, 1000, 1500, 2500)
WT = (1.0, .7, .5)
MIN_NEXT = 30
SHIP = json.load(open(STW.OUT))['k']


def tstat(d, w):
    d, w = np.array(d, float), np.array(w, float); m = (w * d).sum() / w.sum()
    return float(m / (math.sqrt((w * w * (d - m) ** 2).sum()) / w.sum()))


def main():
    plays = []
    for s in YEARS:
        plays += STW.plays_of(s)
    by = defaultdict(lambda: [0.0, 0])
    for r in STW.parts(plays):
        a = by[(r['k'], r['p'], r['s'])]; a[0] += r['poe']; a[1] += 1
    res = {'years': [YEARS[0], YEARS[-1]], 'minNext': MIN_NEXT, 'shippedK': SHIP, 'kinds': {}}
    pooled = []
    for kind in ('kick', 'punt', 'kr', 'pr'):
        pairs = []          # (season, pid, target rate, n next)
        for (k, p, s), (sm, n) in by.items():
            nx = by.get((k, p, s + 1))
            if k == kind and s in T and nx and nx[1] >= MIN_NEXT:
                pairs.append((s, p, nx[0] / nx[1], nx[1]))

        def one(s, p, K):
            sm, n = by[(kind, p, s)]
            return sm / (n + K)

        def mar(s, p, K):
            P = N = 0.0
            for i, w in enumerate(WT):
                h = by.get((kind, p, s - i))
                if h: P += w * h[0]; N += w * h[1]
            return P / (N + K)

        def best(f, tr):
            return min(KS, key=lambda K: sum(n * (f(s, p, K) - t) ** 2 for s, p, t, n in tr))
        rows, picks = [], {}
        for ty in T:
            tr = [q for q in pairs if q[0] != ty]
            k1, k3 = best(one, tr), best(mar, tr); picks[ty] = [k1, k3]
            for s, p, t, n in pairs:
                if s == ty:
                    rows.append((s, n, t * t, (one(s, p, SHIP[kind]) - t) ** 2, (one(s, p, k1) - t) ** 2, (mar(s, p, k3) - t) ** 2))
        w = np.array([r[1] for r in rows], float); ss = np.array([r[0] for r in rows])
        E = {nm: np.array([r[i] for r in rows]) for i, nm in ((2, 'zero'), (3, 'shrink1'), (4, 'shrink1fit'), (5, 'marcel3'))}
        wm = lambda e, m=None: float((w * e).sum() / w.sum()) if m is None else float((w * e)[m].sum() / w[m].sum())  # noqa: E731
        out = {'pairs': len(rows), 'wmse': {k: round(wm(e), 5) for k, e in E.items()}, 'K': {str(y): v for y, v in picks.items()}}
        for a, b in (('marcel3', 'shrink1'), ('marcel3', 'shrink1fit'), ('marcel3', 'zero'), ('shrink1', 'zero')):
            out[f'{a} vs {b}'] = {'t': round(tstat(E[a] - E[b], w), 2), 'wins': sum(1 for y in T if wm(E[a], ss == y) < wm(E[b], ss == y)), 'of': len(T)}
        # year-to-year reliability of the raw rate and of the three-season rate against next season's raw rate
        x1 = [one(s, p, 0) for s, p, t, n in pairs]; x3 = [mar(s, p, 0) for s, p, t, n in pairs]; tt = [t for *_, t, n in pairs]; nn = [n for *_, n in pairs]
        cw = lambda a, b, c: float(np.cov(a, b, aweights=c)[0, 1] / math.sqrt(np.cov(a, a, aweights=c)[0, 1] * np.cov(b, b, aweights=c)[0, 1]))  # noqa: E731
        out['r'] = {'oneSeason': round(cw(x1, tt, nn), 3), 'threeSeasons': round(cw(x3, tt, nn), 3)}
        res['kinds'][kind] = out
        if kind in ('kick', 'punt'):
            pooled += [(r[0], r[1], r[2], r[3], r[4], r[5]) for r in rows]
        print(kind, json.dumps(out), flush=True)
    w = np.array([r[1] for r in pooled], float); ss = np.array([r[0] for r in pooled])
    E = {nm: np.array([r[i] for r in pooled]) for i, nm in ((2, 'zero'), (3, 'shrink1'), (4, 'shrink1fit'), (5, 'marcel3'))}
    wm = lambda e, m=None: float((w * e).sum() / w.sum()) if m is None else float((w * e)[m].sum() / w[m].sum())  # noqa: E731
    res['pooled'] = {'pairs': len(pooled), 'wmse': {k: round(wm(e), 5) for k, e in E.items()}}
    for a, b in (('marcel3', 'shrink1'), ('marcel3', 'shrink1fit'), ('marcel3', 'zero'), ('shrink1', 'zero')):
        res['pooled'][f'{a} vs {b}'] = {'t': round(tstat(E[a] - E[b], w), 2), 'wins': sum(1 for y in T if wm(E[a], ss == y) < wm(E[b], ss == y)), 'of': len(T)}
    print('pooled', json.dumps(res['pooled']))
    json.dump(res, open(os.path.join(HERE, 'results_st.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
