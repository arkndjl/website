#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""ARKRWA and ARK Rating research, Nov 30 2026 (prereg.md): the shared pieces. Rows, the general rating (one shrink or
stat by stat), walk-forward match gaps, and the scoring rule (slope walk forward on the two seasons before, t by day).
"""
import gzip
import json
import math
import os
import pickle
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import esea_standin_research as SR  # noqa: E402
import esea_rwa_research as RW  # noqa: E402
import esea_ark_research as ARK  # noqa: E402

CACHE = os.path.join(ROOT, 'scripts', '.cache', 'esea')
EARLY = os.path.join(ROOT, 'research', 'esea_matches_early.json.gz')
FIVE = 'sharp'
DAY = 86400
TUNE_S, HELD_S = (55, 56, 57), (58, 59)
BASE = dict(opp=1.0, h=100000, k=15, g=4.0, nu=-3.0, cw=1.0, s=None)
FEATS = ARK.FEATS
KSTAT = {'kpr': 145, 'dpr': 279, 'adr': 118, 'mks': 171, 'entry': 535, 'clutch': 916, 'apr': 371, 'fpr': 57, 'udr': 196, 'fsr': 46, 'usr': 113}
KTEAM = 486
XTRA = ['hs', 'awp', 'ck', 'fl', 'ut']   # headshots, sniper kills, clutch kills, flashes thrown, utility thrown, a round


def load(early=False, fresh=False):
    """-> (ms: season 53+ matches with the priced fives, M: maps of ms (+ seasons 46-52 when early), X: extra stats a row)"""
    fn = os.path.join(CACHE, 'rwa_ark_%s.pkl' % ('early' if early else 'base'))
    src = os.path.getmtime(SR.DATA)
    if not fresh and os.path.exists(fn) and os.path.getmtime(fn) > src:
        return pickle.load(open(fn, 'rb'))
    d, ms = SR.load()
    SR.predicted_fives(ms)
    al = ms
    if early:
        keep = SR.DATA
        SR.DATA = EARLY
        try:
            _, me = SR.load()
        finally:
            SR.DATA = keep
        al = sorted(me + ms, key=lambda m: m['at'])
    M = RW.Maps(al)
    X = []
    for m in al:
        for mp in m['maps']:
            rr = mp['s1'] + mp['s2']
            if rr < 13 or any(RW.line(p) is None for ps in (mp['p1'], mp['p2']) for p in ps):
                continue
            for ps in (mp['p1'], mp['p2']):
                for p in ps:
                    f = p[5]
                    X.append([f[23] / rr, f[1] / rr, f[21] / rr, f[3] / rr, f[4] / rr])
    X = np.array(X, float)
    assert len(X) == len(M.p)
    M.match = np.array([id(al[mi]) for mi in M.games])   # not stable across pickles; rebuilt below
    M.mid = [al[mi]['id'] for mi in M.games]
    M.gat = np.array([al[mi]['at'] for mi in M.games], float)
    M.gdiv = np.array([al[mi]['div_r'] for mi in M.games], float)
    del M.match
    os.makedirs(CACHE, exist_ok=True)
    pickle.dump((ms, M, X), open(fn, 'wb'))
    return ms, M, X


def ark_beta():
    b = json.load(open(os.path.join(ROOT, 'data', 'esea_ark_research.json')))['beta_live']
    return np.array([b[f] for f in FEATS])


def values(M, beta=None, tune_to=57, extra=None):
    """row values x100: stat matrix (one column a stat, beta x (line - the tune mean)), the outcome credit, and the k a
    column. extra = (matrix, weights, ks) appended as more stat columns"""
    beta = ark_beta() if beta is None else beta
    tg = (M.gseason <= tune_to)[M.g]
    F = M.A[:, :-1]
    mu = (F[tg] * M.R[tg, None]).sum(0) / M.R[tg].sum()
    S = (F - mu) * beta * 100
    ks = [KSTAT[f] for f in FEATS]
    if extra is not None:
        E, w, ke = extra
        me = (E[tg] * M.R[tg, None]).sum(0) / M.R[tg].sum()
        S = np.column_stack([S, (E - me) * w * 100])
        ks = ks + list(ke)
    return S, M.A[:, -1] * 100, np.array(ks, float)


def rate(M, V, T, p):
    """-> (theta, decayed rounds) from rows before T. p['s'] None: one shrink k toward the division prior (the shipped
    form); else stat-by-stat shrink (s x k_stat), credit at s x 486, the opponent term at k"""
    S, cred, ks = V
    n = len(M.pid)
    m = M.d < T
    w = M.R * m if p['h'] >= 99999 else M.R * np.exp(-(T - M.d) / DAY * math.log(2) / p['h']) * m
    W = np.bincount(M.p, w, n)
    Ws = np.maximum(W, 1e-9)
    dlev = np.bincount(M.p, w * M.dv, n) / Ws
    prior = p['g'] * dlev + p['nu']
    if p.get('s') is None:
        c = S.sum(1) + p['cw'] * cred
        fixed = np.bincount(M.p, w * c, n)
        theta = prior.copy()
        for _ in range(p.get('it', 8)):
            opp = np.bincount(M.oa, theta[M.p][M.ob], len(M.p)) / np.maximum(M.opp_cnt, 1)
            theta = (fixed + p['opp'] * np.bincount(M.p, w * opp, n) + p['k'] * prior) / (W + p['k'])
        return theta, W
    A = np.zeros(n)
    for j in range(S.shape[1]):
        A += W / (Ws + p['s'] * ks[j]) * (np.bincount(M.p, w * S[:, j], n) / Ws)
    A += W / (Ws + p['s'] * KTEAM) * p['cw'] * (np.bincount(M.p, w * cred, n) / Ws)
    lam = W / (W + p['k'])
    theta = prior + A
    for _ in range(p.get('it', 8)):
        opp = np.bincount(M.oa, theta[M.p][M.ob], len(M.p)) / np.maximum(M.opp_cnt, 1)
        theta = prior + A + lam * (p['opp'] * np.bincount(M.p, w * opp, n) / Ws - prior)
    return theta, W


def gaps(ms, M, V, p, five=FIVE):
    """match id -> (gap / 100, lower of the two fives' mean rated rounds), ratings from before the match's week"""
    cuts = RW.weekly(ms)
    out, j, pid = {}, 0, M.pid
    for k, T in enumerate(cuts):
        T2 = cuts[k + 1] if k + 1 < len(cuts) else 9e12
        week = []
        while j < len(ms) and ms[j]['at'] < T2:
            if ms[j]['at'] >= T:
                week.append(ms[j])
            j += 1
        if not week:
            continue
        th, W = rate(M, V, T, p)
        for m in week:
            v, r = [], []
            for ws in m['pf'][five]:
                a = n = 0.0
                for q, wt in ws:
                    i = pid.get(q)
                    if i is None or W[i] <= 0:
                        a += wt * (p['g'] * m['div_r'] + p['nu'])
                    else:
                        a += wt * th[i]
                        n += wt * W[i]
                v.append(a * 5)
                r.append(n)
            out[m['id']] = ((v[0] - v[1]) / 100, min(r))
    return out


def sig(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def fit(X, y, lam=1e-3):
    b = np.zeros(X.shape[1])
    for _ in range(40):
        p = sig(X @ b)
        d = np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X + lam * np.eye(len(b)), X.T @ (p - y) + lam * b)
        b -= d
        if np.abs(d).max() < 1e-9:
            break
    return b


def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def table(ms, G, cols=None):
    """rows for scoring: season, day, y, bo3, div, gap (and n). cols: extra per-match columns {name: {id: v}}"""
    R = []
    for m in ms:
        if m['season'] <= 53 or m['id'] not in G:
            continue
        g, n = G[m['id']]
        r = {'id': m['id'], 'season': m['season'], 'day': m['at'] // DAY, 'at': m['at'], 'y': m['y'], 'b3': 1.0 if (m.get('bo') or 1) >= 3 else 0.0,
             'div': m['div'], 'gap': g, 'n': n}
        ok = True
        for k, f in (cols or {}).items():
            if m['id'] not in f:
                ok = False
                break
            r[k] = f[m['id']]
        if ok:
            R.append(r)
    return R


def walk(R, seasons, xf=None, back=2):
    """-> {id: log loss}, slopes by season. Each season scored on a logistic [gap, gap x Bo3] (+ xf columns) fit on the
    seasons before it (up to `back`, from 54)"""
    xf = xf or (lambda r: [r['gap'], r['gap'] * r['b3']])
    out, sl = {}, {}
    for s in seasons:
        tr = [r for r in R if max(54, s - back) <= r['season'] < s]
        te = [r for r in R if r['season'] == s]
        if len(tr) < 100 or not te:
            continue
        b = fit(np.array([xf(r) for r in tr]), np.array([r['y'] for r in tr], float))
        pr = sig(np.array([xf(r) for r in te]) @ b)
        for r, l in zip(te, ll(pr, np.array([r['y'] for r in te], float))):
            out[r['id']] = float(l)
        sl[s] = [round(float(x), 3) for x in b]
    return out, sl


def tday(a, b, R, only=None):
    """paired a - b (log loss or squared error by id), clustered by match day"""
    day = {r['id']: r['day'] for r in R if only is None or only(r)}
    ids = [i for i in a if i in b and i in day]
    by = defaultdict(float)
    for i in ids:
        by[day[i]] += a[i] - b[i]
    v = np.array(list(by.values()))
    if len(v) < 3:
        return None
    se = v.std(ddof=1) / math.sqrt(len(v)) or 1e-12
    return {'n': len(ids), 'days': len(v), 'base': round(float(np.mean([b[i] for i in ids])), 4), 'new': round(float(np.mean([a[i] for i in ids])), 4),
            'diff': round(float(v.sum() / len(ids)), 5), 't': round(float(v.mean() / se), 2)}


def verdict(a, b, R, seasons=HELD_S):
    """the Q2a gate on held rows"""
    al = tday(a, b, R, lambda r: r['season'] in seasons)
    mn = tday(a, b, R, lambda r: r['season'] in seasons and r['div'] == 'Main')
    by = {s: tday(a, b, R, lambda r, s=s: r['season'] == s) for s in seasons}
    ok = bool(al and al['t'] <= -2 and all(v and v['diff'] < 0 for v in by.values()) and (mn is None or mn['t'] < 1))
    return {'all': al, 'main': mn, 'seasons': {str(s): v for s, v in by.items()}, 'pass': ok}


def mean(d, R, seasons):
    ids = [r['id'] for r in R if r['season'] in seasons and r['id'] in d]
    return float(np.mean([d[i] for i in ids])) if ids else None
