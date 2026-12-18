#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md here: xpmhoops XPM and LEBRON blended into pARKPM, plus draft, aging and position terms from their methods.
-> data/arkpm_ideas_research.json"""
import itertools, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, os.path.join(ROOT, 'scripts', 'research', 'xpmhoops_dec18'))
import nba_pxpm_research as R
import test as XH

K = 200
DR = json.load(open(os.path.join(ROOT, 'scripts', 'nba_draft_picks.json')))


def live(n): return {pid: (p['soxpm'], p['sdxpm']) for pid, p in R.S[n]['p'].items() if p.get('soxpm') is not None}


def tot(v): return {pid: a + b for pid, (a, b) in v.items()}


def blend(src, wo, wd):
    def f(n):
        L, E = live(n), src.get(n, {})
        return {pid: (a + wo * (E[pid]['o'] - a), b + wd * (E[pid]['d'] - b)) if pid in E else (a, b) for pid, (a, b) in L.items()}
    return f


def feats(n):
    """pid -> term columns: draft (-ln pick, ln 1 + seasons since), age past 34, guard / forward / center, each per K factor"""
    out = {}
    for pid, p in R.S[n]['p'].items():
        w = p['mp'] + sum(c * R.S.get(n - j, {'p': {}})['p'].get(pid, {}).get('mp', 0) for j, c in ((1, .35), (2, .1)))
        s = K / (K + w); d = DR.get(pid); pick = d[1] if d and d[1] else 61; yr = d[0] if d else None
        exp = max(0, n - yr) if yr else max(0, (p.get('age') or 24) - 22)
        pos = str(p.get('pos') or '')
        g = 1.0 if 'G' in pos else 0.0; c = 1.0 if pos.startswith('C') or pos.endswith('C') else 0.0; fw = 1.0 if 'F' in pos else 0.0
        z = g + c + fw or 1.0
        out[pid] = {'draft': [s * -math.log(pick), s * math.log(1 + exp)], 'age': [max(0.0, (p.get('age') or 0) - 33)],
                    'pos': [s * g / z, s * c / z]}
    return out


F = {n: feats(n) for n in R.PLPAIRS}


def miss_rows(n, key):
    L = tot(live(n)); nx = R.S[n + 1]['p']
    return [(F[n][pid][key], q['xpm'] - L[pid], q['mp']) for pid, q in nx.items() if q['mp'] >= 250 and pid in L]


def fit(key, hold):
    X, y, w = [], [], []
    for n in R.PLPAIRS:
        if n == hold: continue
        for x, m, ww in miss_rows(n, key): X.append(x); y.append(m); w.append(ww)
    X = np.c_[np.ones(len(X)), np.array(X)]; w = np.array(w); y = np.array(y)
    b = np.linalg.solve(X.T @ (X * w[:, None]), X.T @ (w * y)); return b


def termed(key, b):
    def f(n):
        out = {}
        for pid, (a, d) in live(n).items():
            t = b[0] + float(np.dot(b[1:], F[n][pid][key])) if pid in F.get(n, {}) else 0.0
            out[pid] = (a + .75 * t, d + .25 * t)
        return out
    return f


def score(name, maker):
    """maker(hold) -> f(n): values for season n with everything picked without season hold"""
    ph, th = {}, {}
    for h in R.PLPAIRS:
        f = maker(h); v = tot(f(h)); ph[h] = R.pl_rows(v, h)
        if h in R.TEAMPAIRS: th[h] = R.team_rows(v, h)
    return ph, th


def main():
    Hx, _ = XH.theirs(); LB = XH.lebron()
    base_p = {n: R.pl_rows(tot(live(n)), n) for n in R.PLPAIRS}; base_t = {n: R.team_rows(tot(live(n)), n) for n in R.TEAMPAIRS}
    rng = np.random.default_rng(0); pk = [rng.choice(R.TEAMPAIRS, len(R.TEAMPAIRS)) for _ in range(2000)]
    boot = lambda q: np.array([R.r2(sum((q[n] for n in p), [])) for p in pk]); bb = boot(base_t)
    res = {'base': {'player': round(R.rmse(sum(base_p.values(), [])), 4), 'team': round(R.r2(sum(base_t.values(), [])), 4)}, 'tests': {}}
    print('live pARKPM', res['base'], flush=True)
    W = (0, .1, .2, .3, .5); G = list(itertools.product(W, W))
    for name, src in (('xpmhoops', Hx), ('lebron', LB)):
        Lp = {g: {n: R.pl_rows(tot(blend(src, *g)(n)), n) for n in R.PLPAIRS} for g in G}
        picks = {}

        def mk(h, Lp=Lp, src=src, picks=picks):
            g = min(G, key=lambda g: R.rmse(sum((Lp[g][n] for n in R.PLPAIRS if n != h), []))); picks[h] = g
            return blend(src, *g)
        res['tests'][name] = (mk, picks, {str(g): round(R.rmse(sum(Lp[g].values(), [])), 4) for g in G})
    for key in ('draft', 'age', 'pos'):
        picks = {}

        def mk(h, key=key, picks=picks):
            b = fit(key, h); picks[h] = [round(float(x), 3) for x in b]; return termed(key, b)
        res['tests'][key] = (mk, picks, {'full': [round(float(x), 3) for x in fit(key, None)]})
    out = {}
    for name, (mk, picks, extra) in res['tests'].items():
        ph, th = score(name, mk)
        a = {n: R.rmse(ph[n]) for n in R.PLPAIRS}; b = {n: R.rmse(base_p[n]) for n in R.PLPAIRS}
        d = np.array([a[n] - b[n] for n in R.PLPAIRS]); t = float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d))))
        nb = boot(th)
        out[name] = {'player': round(R.rmse(sum(ph.values(), [])), 4), 'playerT': round(t, 2), 'playerBetter': int((d < 0).sum()),
                     'team': round(R.r2(sum(th.values(), [])), 4), 'teamP': round(float((nb > bb).mean()), 3),
                     'teamPairsBetter': int(sum(R.r2(th[n]) > R.r2(base_t[n]) for n in R.TEAMPAIRS)),
                     'picks': {str(k): (list(v) if isinstance(v, tuple) else v) for k, v in picks.items()}, 'grid': extra}
        out[name]['pass'] = bool(t <= -2 and out[name]['teamP'] >= .9)
        print(name, {k: v for k, v in out[name].items() if k not in ('picks', 'grid')}, flush=True)
    # miss by age band on live pARKPM (the aging check, descriptive)
    band = {}
    for n in R.PLPAIRS:
        L = tot(live(n))
        for pid, q in R.S[n + 1]['p'].items():
            if q['mp'] < 250 or pid not in L: continue
            a = R.S[n]['p'][pid].get('age') or 0; k = '34+' if a >= 34 else '31-33' if a >= 31 else '27-30' if a >= 27 else '<27'
            band.setdefault(k, []).append((q['xpm'] - L[pid], q['mp']))
    res2 = {'base': res['base'], 'tests': out,
            'ageMiss': {k: {'mean': round(float(np.average([x for x, _ in v], weights=[w for _, w in v])), 3), 'n': len(v)} for k, v in band.items()}}
    print('age miss', res2['ageMiss'])
    json.dump(res2, open(os.path.join(ROOT, 'data', 'arkpm_ideas_research.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
