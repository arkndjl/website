#!/usr/bin/env python3
"""The market gap with a share a conference holds in common (prereg.md): CBB, tune seasons only here."""
import sys, os
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import cbb as R
import numpy as np
C = R.C


def confs(B):
    by = defaultdict(list)
    for g, _, _ in B['D']:
        by[g['season']].append(g)
    return {s: C.conferences(v, C.d1_set(v)) for s, v in by.items()}


def cgap(B, X, k, kc, cf, spill=0.0):
    """team gap (step k) + conference gap (step kc, moved only by games across conferences)"""
    p0 = C.walk_pred(X, B['y'], B['S'], B['d1'], first=int(B['S'].min()) + 1)
    nn = np.isnan(p0); tr = nn & B['d1']
    p0[nn] = X[nn] @ np.linalg.lstsq(X[tr], B['y'][tr], rcond=None)[0]
    D, L, S, day = B['D'], B['line'], B['S'], B['day']
    out = np.zeros(len(D)); by = defaultdict(list)
    for i in range(len(D)):
        by[(int(S[i]), day[i])].append(i)
    cur = None
    for (s, dd) in sorted(by):
        if s != cur:
            d, c, cur = defaultdict(float), defaultdict(float), s
        f = lambda t: d[t] + c[cf[s].get(t)] if cf[s].get(t) is not None else d[t]
        ix = by[(s, dd)]
        for i in ix:
            out[i] = f(D[i][0]['home']) - f(D[i][0]['away'])
        for i in ix:
            if L[i] != L[i]:
                continue
            h, a = D[i][0]['home'], D[i][0]['away']; e = L[i] - p0[i] - (f(h) - f(a))
            d[h] += k * e; d[a] -= k * e
            ch, ca = cf[s].get(h), cf[s].get(a)
            if ch != ca:
                if ch is not None: c[ch] += kc * e
                if ca is not None: c[ca] -= kc * e
    return out


if __name__ == '__main__':
    B = R.setup(); S = B['S']; tune = B['both'] & (S >= C.SCORE0) & (S <= C.TUNE_END) & ~np.isnan(B['line'])
    cf = confs(B); print({s: (len(v), len(set(v.values()))) for s, v in cf.items()})
    M = B['X'][:, :-1]                                      # the game model's columns less mdis
    for nm, X in (('rank', B['X0']), ('model', M)):
        fit = lambda k, kc: C.walk_pred(np.column_stack([X, cgap(B, X, k, kc, cf)]), B['y'], S, B['d1'])
        b = fit(.2, 0)
        for k in (.15, .2):
            for kc in (.005, .01, .02, .04):
                print(nm, k, kc, R.cmp(B, fit(k, kc), b, tune), flush=True)
