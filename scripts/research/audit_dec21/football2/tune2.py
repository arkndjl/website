#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Tune seasons only (2018-2021), second sheet: a boosted residual on the linear chain and recency-weighted margin weights.
    python3 tune2.py <dump.json.gz>"""
import sys
import numpy as np
import core as C, gbm

T = C.TUNE
p = lambda name, s: print(f"{name:<40} n {s['n']} base {s['a']:.4f} cand {s['b']:.4f} d {s['d']:+.4f} t {s['t']:+.2f}")


def feats(r):
    return list(r['x']) + [r['m0'], r['mp'], r['w'], abs(r['mp']), r['fcs'], r['n']]


def boosted(R, rounds, lr=0.05, leaf=200, key='c'):
    """walk-forward: the residual of the margin before the market gap (mp), trees fit on the seasons before"""
    Ss = sorted({r['S'] for r in R})
    for S in Ss:
        tr = [r for r in R if r['S'] < S]; te = [r for r in R if r['S'] == S]
        if len(tr) < 800:
            for r in te:
                r['gb'] = 0.0
            continue
        X = np.array([feats(r) for r in tr]); y = np.clip(np.array([r['y'] - r['mp'] for r in tr]), -C.CLIP, C.CLIP)
        mdl = gbm.fit(X, y, rounds=rounds, lr=lr, leaf=leaf); pr = gbm.predict(mdl, np.array([feats(r) for r in te]))
        for r, v in zip(te, pr):
            r['gb'] = float(v)
    for r in R:
        r['mp0'] = r['mp']; r['mp'] = r['mp'] + r['gb']
    C.mdis(R, key=key)
    for r in R:
        r['mp'] = r['mp0']


if __name__ == '__main__':
    rows, F, betas = C.load(sys.argv[1], last=T[1]); R = C.base(rows, betas); C.mdis(R)
    print('== T4 boosted residual')
    for rounds in (25, 50, 100, 200):
        for leaf in (200, 400):
            boosted(R, rounds, leaf=leaf); p(f'rounds {rounds} leaf {leaf}', C.score(R, 'm', 'c', (2019, T[1]))); p('    FBS-FCS', C.score(R, 'm', 'c', (2019, T[1]), lambda r: r['fcs']))
    print('== recency-weighted margin weights (half-life in seasons)')
    import math
    for hl in (2, 4, 8):
        r2, _, _ = C.load(sys.argv[1], last=T[1])
        orig = C.fit_beta
        def fb(tr, huber=None, hl=hl):
            S = max(r['S'] for r in tr) + 1
            X = np.array([r['x'] for r in tr]); y = np.clip(np.array([r['y'] for r in tr], float), -C.CLIP, C.CLIP)
            hasL = np.array([r['L'] is not None for r in tr]); L = np.clip(np.array([r['L'] if r['L'] is not None else 0 for r in tr], float), -C.CLIP, C.CLIP)
            w = np.array([0.5 ** ((S - 1 - r['S']) / hl) for r in tr]); q = math.sqrt(C.LAM)
            b = C.ridge(np.vstack([X, X[hasL] * q]), np.concatenate([y, L[hasL] * q]), C.RIDGE, np.concatenate([w, w[hasL]]))
            z = X @ b; return b * float((w * z * y).sum() / (w * z * z).sum())
        C.fit_beta = fb; Q = C.base(r2, None); C.fit_beta = orig; C.mdis(Q, key='c')
        bym = {r['id']: r['m'] for r in R}
        for r in Q:
            r['m'] = bym[r['id']]
        p(f'half-life {hl}', C.score(Q, 'm', 'c', T))
