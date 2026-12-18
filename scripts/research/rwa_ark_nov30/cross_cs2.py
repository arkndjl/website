#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The ESEA ARKRWA changes of Nov 30 2026 on the pro rating (prereg.md, cross test) -> data/rwa_ark_research.json "cs2"."""
import json
import math
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cs2_players as C  # noqa: E402

OUT = os.path.join(ROOT, 'data', 'rwa_ark_research.json')


def parts(M, beta, ml, pm):
    S = (M.X - ml) * beta * 100
    tot = np.zeros((len(M.games), 2))
    np.add.at(tot, (M.g, M.side), S.sum(1))
    r = pm * (100 * (M.y - 0.5) - tot[M.g, M.side]) / 5
    return np.column_stack([S, r])


def halves(M, S, tune_T):
    """rounds at which a part is half signal: odd / even maps of each player before tune_T (200+ rounds a half)"""
    m = M.d < tune_T
    order = np.argsort(M.d, kind='stable')
    seq = np.zeros(len(M.p), int)
    cnt = {}
    for i in order:
        if m[i]:
            cnt[M.p[i]] = cnt.get(M.p[i], 0) + 1
            seq[i] = cnt[M.p[i]]
    n = len(M.pids)
    a, b = m & (seq % 2 == 1), m & (seq % 2 == 0)
    Ra, Rb = np.bincount(M.p, M.R * a, n), np.bincount(M.p, M.R * b, n)
    ok = (Ra >= 200) & (Rb >= 200)
    hr = float(np.mean((Ra[ok] + Rb[ok]) / 2))
    ks = []
    for j in range(S.shape[1]):
        xa = np.bincount(M.p, M.R * a * S[:, j], n)[ok] / Ra[ok]
        xb = np.bincount(M.p, M.R * b * S[:, j], n)[ok] / Rb[ok]
        r = float(np.corrcoef(xa, xb)[0, 1])
        ks.append(hr * (1 - r) / max(r, .02))
    return np.array(ks), int(ok.sum())


def rate(M, S, ks, T, p):
    m = M.d < T
    w = M.R * np.exp(-(T - M.d) * math.log(2) / p['h']) * m
    n = len(M.pids)
    W = np.bincount(M.p, w, n)
    Ws = np.maximum(W, 1e-9)
    lift = p.get('ssg', 0.0) * C.sa_share(M, T) if p.get('ssg') else 0.0
    theta = np.zeros(n)
    c = S.sum(1)
    if p.get('s') is not None:
        A = np.zeros(n)
        for j in range(S.shape[1]):
            A += W / (Ws + p['s'] * ks[j]) * (np.bincount(M.p, w * S[:, j], n) / Ws)
    lam = W / (W + p['k'])
    for _ in range(p.get('it', 6)):
        th_row = (theta + lift)[M.p]
        opp = th_row[M.five[M.g, 1 - M.side]].mean(1)
        pri = p.get('prior', 0.0)
        if p.get('tp'):
            mate = (theta[M.p][M.five[M.g, M.side]].sum(1) - theta[M.p]) / 4
            pri = pri + p['tp'] * np.bincount(M.p, w * mate, n) / Ws
        if p.get('s') is None:
            theta = (np.bincount(M.p, w * (c + p['opp'] * opp), n) + p['k'] * pri) / (W + p['k'])
        else:
            theta = A + lam * p['opp'] * np.bincount(M.p, w * opp, n) / Ws + (1 - lam) * pri
    return theta + lift, W


def rows(M, S, ks, p, mos):
    """per map: (x gap / 200, y - .5, lower five's mean rounds, month index)"""
    out = []
    for k, mo in enumerate(mos):
        T = C.ordd(mo + '-01')
        T2 = C.ordd((C.dt.date.fromordinal(T) + C.dt.timedelta(days=32)).replace(day=1).isoformat())
        th, W = rate(M, S, ks, T, p)
        gi = np.where((M.gd >= T) & (M.gd < T2))[0]
        if not len(gi):
            continue
        pa, pb = M.p[M.five[gi, 0]], M.p[M.five[gi, 1]]
        x = (th[pa].sum(1) - th[pb].sum(1)) / 200
        nlow = np.minimum(W[pa].mean(1), W[pb].mean(1))
        out.append(np.column_stack([x, M.y[M.five[gi, 0, 0]] - 0.5, nlow, np.full(len(gi), k)]))
    return np.vstack(out)


def scale(R, kap=None):
    x = R[:, 0] * (R[:, 2] / (R[:, 2] + kap) if kap else 1)
    return float((x * R[:, 1]).sum() / (x * x).sum())


def sq(R, a, kap=None):
    x = R[:, 0] * (R[:, 2] / (R[:, 2] + kap) if kap else 1)
    return (R[:, 1] - a * x) ** 2


def tmonth(d, mo):
    g = np.array([d[mo == k].sum() for k in np.unique(mo)])
    return float(g.sum() / (math.sqrt(len(g)) * g.std(ddof=1) + 1e-12))


def main():
    M = C.Maps()
    fj = json.load(open(C.FIT))
    p0 = fj['params']
    beta, ml = np.array([fj['beta'][k] for k in C.STATS]), np.array(fj['mline'])
    S = parts(M, beta, ml, p0.get('pm', 0.0))
    last = C.dt.date.fromordinal(int(M.gd.max()))
    tm, hm = C.months(*C.TUNE, last), C.months(*C.HELD, last)
    ks, nh = halves(M, S, C.ordd(C.TUNE[1]))
    print('half-signal rounds', dict(zip(C.STATS + ['pm'], np.round(ks).astype(int).tolist())), nh, file=sys.stderr)
    cand = {'base': (dict(p0), None)}
    for it in (12, 32):
        cand['iters %d' % it] = (dict(p0, it=it), None)
    for s in (.25, .5, 1, 2):
        cand['stab %s' % s] = (dict(p0, s=s), None)
    for kap in (100, 300, 1000):
        cand['unc %d' % kap] = (dict(p0), kap)
    T, H = {}, {}
    for nm, (p, kap) in cand.items():
        Rt = rows(M, S, ks, p, tm)
        a = scale(Rt, kap)
        T[nm] = (float(sq(Rt, a, kap).mean()), a)
        print('tune', nm, round(T[nm][0], 6), round(a, 3), file=sys.stderr)
    base_t = T['base'][0]
    picks = {}
    for fam in ('iters', 'stab', 'unc'):
        nm = min((k for k in T if k.startswith(fam)), key=lambda k: T[k][0])
        picks[fam] = nm
    Rb = rows(M, S, ks, cand['base'][0], hm)
    eb = sq(Rb, T['base'][1])
    res = {'tune': [C.TUNE[0], C.TUNE[1]], 'held': [C.HELD[0], last.isoformat()], 'n': len(eb), 'half_rounds': dict(zip(C.STATS + ['pm'], np.round(ks).astype(int).tolist())),
           'base': {'tune': round(base_t, 6), 'held': round(float(eb.mean()), 6)}, 'tests': {}}
    for fam, nm in picks.items():
        p, kap = cand[nm]
        if T[nm][0] >= base_t:
            res['tests'][fam] = {'pick': nm, 'tune': round(T[nm][0], 6), 'verdict': 'fail on tune (no held read)'}
            print(fam, res['tests'][fam], file=sys.stderr)
            continue
        Rh = rows(M, S, ks, p, hm)
        e = sq(Rh, T[nm][1], kap)
        d = e - eb
        t = tmonth(d, Rb[:, 3])
        res['tests'][fam] = {'pick': nm, 'tune': round(T[nm][0], 6), 'held': round(float(e.mean()), 6), 'd': round(float(d.mean()), 7), 't': round(t, 2),
                             'verdict': 'pass' if d.mean() < 0 and t <= -2 else 'fail'}
        print(fam, res['tests'][fam], file=sys.stderr)
    D = json.load(open(OUT))
    D['cs2'] = res
    json.dump(D, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
