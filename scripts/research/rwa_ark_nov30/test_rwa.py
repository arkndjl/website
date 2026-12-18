#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Q2a of prereg.md: nine changes to ARKRWA, each picked on TUNE and read once on HELD -> data/rwa_ark_research.json "rwa"
    python3 scripts/research/rwa_ark_nov30/test_rwa.py            # ~4 min
    python3 scripts/research/rwa_ark_nov30/test_rwa.py --stack    # then stack the passing ones"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib as L  # noqa: E402

OUT = os.path.join(L.ROOT, 'data', 'rwa_ark_research.json')


def xw(M, V, X, j):
    """weight of extra stat j: slope of the team's round-share residual on the five's sum, TUNE maps"""
    S, cred, _ = V
    key = M.g * 2 + M.side
    tg = (M.gseason <= 57)[M.g]
    mu = (X[tg, j] * M.R[tg]).sum() / M.R[tg].sum()
    n = len(M.games) * 2
    fit = np.bincount(key, S.sum(1), n) / 100
    xs = np.bincount(key, X[:, j] - mu, n)
    cnt = np.bincount(key, None, n)
    y = np.zeros(n)
    y[key] = M.y - .5
    ok = (cnt == 5) & np.repeat(M.gseason <= 57, 2)
    r = y[ok] - fit[ok]
    return float((xs[ok] * r).sum() / (xs[ok] ** 2).sum())


def run(ms, M, X, base_p=None, base_V=None, label='rwa'):
    V0 = base_V or L.values(M)
    P0 = dict(base_p or L.BASE)
    tabs = {}

    def score(name, V, p, xf=None, M_=None, ms_=None):
        G = L.gaps(ms_ or ms, M_ or M, V, p)
        R = L.table(ms_ or ms, G)
        a, sl = L.walk(R, L.TUNE_S, xf)
        tabs[name] = (R, xf)
        return L.mean(a, R, L.TUNE_S), sl
    t0, sl0 = score('base', V0, P0)
    print('base tune', round(t0, 4), sl0, file=sys.stderr)
    cands = {}
    grid = {
        'stab': [('s%g' % s, V0, dict(P0, s=s), None) for s in (.25, .5, 1, 2)],
        'k': [('k%d' % k, V0, dict(P0, k=k), None) for k in (30, 60, 120, 240)],
        'decay': [('h%d' % h, V0, dict(P0, h=h), None) for h in (365, 730)],
        'cred': [('cw%g' % c, V0, dict(P0, cw=P0['cw'] * c), None) for c in (0, .5, 2)],
        'opp': [('opp%g' % o, V0, dict(P0, opp=o), None) for o in (.8, 1.2)],
        'unc': [('kap%d' % kp, V0, P0, (lambda r, kp=kp: [r['gap'] * r['n'] / (r['n'] + kp), r['gap'] * r['b3'] * r['n'] / (r['n'] + kp)])) for kp in (100, 300, 1000)],
    }
    for j, nm in ((0, 'hs'), (1, 'awp')):
        w = xw(M, V0, X, j)
        grid[nm] = [('%s w%.4f' % (nm, w), L.values(M, extra=(X[:, [j]], np.array([w]), [200])), P0, None)]
    for nm, opts in grid.items():
        best = None
        for tag, V, p, xf in opts:
            v, sl = score(nm + ':' + tag, V, p, xf)
            print(nm, tag, round(v, 4), file=sys.stderr)
            if best is None or v < best[0]:
                best = (v, tag, V, p, xf, sl)
        cands[nm] = best
    return V0, P0, t0, cands, tabs


def held(tabs, name, base='base'):
    R, xf = tabs[name]
    Rb, xb = tabs[base]
    a, sl = L.walk(R, L.HELD_S, xf)
    b, _ = L.walk(Rb, L.HELD_S, xb)
    return L.verdict(a, b, R), sl


def main():
    ms, M, X = L.load()
    V0, P0, t0, cands, tabs = run(ms, M, X)
    res = {'base': {'params': P0, 'tune': round(t0, 4)}, 'cands': {}}
    # early seasons: its own maps
    ms2, M2, X2 = L.load(early=True)
    V2 = L.values(M2)
    G = L.gaps(ms2, M2, V2, P0)
    R = L.table(ms2, G)
    a, _ = L.walk(R, L.TUNE_S)
    tabs['early:on'] = (R, None)
    cands['early'] = (L.mean(a, R, L.TUNE_S), 'on', V2, P0, None, None)
    for nm, (v, tag, V, p, xf, sl) in cands.items():
        vd, sl = held(tabs, nm + ':' + tag)
        res['cands'][nm] = {'pick': tag, 'tune': round(v, 4), 'tune_gain': round(v - t0, 4), 'held': vd, 'slopes': sl}
        print(nm, tag, 'tune', round(v - t0, 4), 'held', vd['all'], 'main', vd['main'] and vd['main']['t'], 'PASS' if vd['pass'] else 'fail', file=sys.stderr)
    # Holm over the nine
    ts = sorted((c['held']['all']['t'], nm) for nm, c in res['cands'].items())
    from math import erf, sqrt
    for i, (t, nm) in enumerate(ts):
        pv = .5 * (1 + erf(t / sqrt(2)))
        res['cands'][nm]['holm'] = bool(pv <= .025 / (len(ts) - i))
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    old['rwa'] = res
    json.dump(old, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
