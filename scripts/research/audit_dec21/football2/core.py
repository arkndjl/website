#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The CFB walk-forward chain in Python on dump.mjs's rows, for the structure tests of prereg.md.
The base reproduces cfb_model.mjs: margin weights (fitBeta: ridge 5, results clipped at 45, the closing line as a second
target at weight .25, then one scale refit to results), the FPI stack from 2023, the early-season stretch, the letdown
spot and the market gap (mdisApply). `check()` holds it to the margins the model itself wrote (dump m0 and m).
Seasons after LAST are dropped on load: 2026-27 is the lockbox."""
import collections, gzip, json, math
import numpy as np
LAST = 2025
RIDGE, LAM, CLIP = 5.0, 0.25, 45.0
MD_K = 0.2
TUNE, HELD = (2018, 2021), (2022, 2025)


def load(path, last=LAST):
    D = json.load(gzip.open(path))
    rows = [dict(r, train_only=1) for r in D['first']] + [r for r in D['rows'] if r['S'] <= last]
    for r in rows:
        r['x'] = np.array(r['x'], float); r['fcs'] = int(r['hc'] != 'fbs' or r['ac'] != 'fbs'); r['t'] = r['date']
        r.setdefault('g', None); r.setdefault('ek', 1); r.setdefault('ld', 0)
    rows.sort(key=lambda r: (r['S'], r['t'], str(r['id'])))
    return rows, D['feats'], {int(k): np.array(v) for k, v in D['betas'].items()}


def ridge(X, y, lam, w=None):
    X = np.asarray(X, float); y = np.asarray(y, float)
    if w is not None:
        sw = np.sqrt(w); X = X * sw[:, None]; y = y * sw
    return np.linalg.solve(X.T @ X + lam * np.eye(X.shape[1]), X.T @ y)


def fit_beta(tr, huber=None, iters=30):
    """cfb_model.mjs fitBeta with fit {lam .25}. huber: IRLS weights min(1, d / |residual|) on both targets (None = squares)"""
    X = np.array([r['x'] for r in tr]); y = np.clip(np.array([r['y'] for r in tr], float), -CLIP, CLIP)
    hasL = np.array([r['L'] is not None for r in tr]); L = np.clip(np.array([r['L'] if r['L'] is not None else 0 for r in tr], float), -CLIP, CLIP)
    q = math.sqrt(LAM)
    XX = np.vstack([X, X[hasL] * q]); YY = np.concatenate([y, L[hasL] * q])
    w = None
    for _ in range(iters if huber else 1):
        b = ridge(XX, YY, RIDGE, w)
        if huber:
            res = np.abs(np.concatenate([y - X @ b, L[hasL] - X[hasL] @ b]))
            w2 = np.minimum(1.0, huber / np.maximum(res, 1e-9))
            if w is not None and np.max(np.abs(w2 - w)) < 1e-6:
                break
            w = w2
    z = X @ b
    if huber:      # the scale refit to results under the same loss
        g = 1.0
        for _ in range(iters):
            wr = np.minimum(1.0, huber / np.maximum(np.abs(y - g * z), 1e-9)); g = float((wr * z * y).sum() / ((wr * z * z).sum() + 1e-9))
    else:
        g = float((z @ y) / (z @ z + 1e-9))
    return b * g


def stack_fit(tr, home=True, huber=None):
    X = np.array([[r['m0'], r['g'], 0 if r['n'] else 1] for r in tr]); y = np.clip(np.array([r['y'] for r in tr], float), -CLIP, CLIP)
    w = None
    for _ in range(30 if huber else 1):
        b = ridge(X, y, 1e-9, w)
        if not huber:
            break
        w = np.minimum(1.0, huber / np.maximum(np.abs(y - X @ b), 1e-9))
    return b


def base(rows, betas=None, huber=None, fcs2=False, stackw=None):
    """m0 (own weights when betas is None), the stack, the stretch and the letdown: sets r['m0'], r['mp'] (before the
    market gap). fcs2: a second stage for FBS-FCS games, result on [m0, FBS side] over the FBS-FCS games of earlier seasons"""
    by = collections.defaultdict(list)
    for r in rows:
        by[r['S']].append(r)
    Ss = sorted(by)
    for S in Ss[1:]:
        tr = [r for s in Ss if s < S for r in by[s]]
        b = betas[S][1:] if betas is not None else fit_beta(tr, huber)
        for r in by[S]:
            r['m0'] = float(r['x'] @ b)
        st = [r for r in tr if r['S'] >= 2023 and r['g'] is not None and 'm0' in r]
        sb = stack_fit(st, huber=huber) if len(st) >= 200 else None
        f2 = None
        if fcs2:
            ft = [r for r in tr if r['fcs'] and 'm0' in r]
            if len(ft) >= 150:
                Z = np.array([[r['m0'], (1 if r['hc'] == 'fbs' else -1)] for r in ft]); f2 = ridge(Z, np.clip([r['y'] for r in ft], -CLIP, CLIP), 1e-9)
        for r in by[S]:
            if sb is not None and r['g'] is not None:
                m = sb[0] * r['m0'] + sb[1] * r['g'] + sb[2] * (0 if r['n'] else 1)
            elif f2 is not None and r['fcs']:
                m = f2[0] * r['m0'] + f2[1] * (1 if r['hc'] == 'fbs' else -1)
            else:
                m = r['m0']
            r['mp'] = m * r['ek'] + r['ld']
    return [r for r in rows if 'mp' in r]


def mdis(rows, k=MD_K, kal=None, keep=0.0, key='m'):
    """the market gap. Shipped: d starts each season at 0 and each side moves k x e after a lined game.
    kal = (v0, q): a scalar filter a team, variance v in units of the line's noise, v0 at the season's start, + q a game;
    the gain is v / (v_home + v_away + 1) a side. keep: the share of last season's final d a team starts on.
    Sets r['md'], r['mc'] (weight from the seasons before, as mdisApply) and r[key]."""
    q = sorted(rows, key=lambda r: (r['t'], str(r['id'])))
    d, v, S, prev = {}, {}, None, {}
    for r in q:
        if r['S'] != S:
            prev = d; d = {t: keep * x for t, x in prev.items()} if keep else {}; v = {}; S = r['S']
        h, a = r['h'], r['a']
        r['md'] = d.get(h, 0.0) - d.get(a, 0.0)
        if r['L'] is not None:
            e = (r['L'] - r['mp']) - r['md']
            if kal:
                vh, va = v.get(h, kal[0]), v.get(a, kal[0]); s = vh + va + 1.0
                d[h] = d.get(h, 0.0) + vh / s * e; d[a] = d.get(a, 0.0) - va / s * e
                v[h] = vh - vh * vh / s + kal[1]; v[a] = va - va * va / s + kal[1]
            else:
                d[h] = d.get(h, 0.0) + k * e; d[a] = d.get(a, 0.0) - k * e
    for s in sorted({r['S'] for r in q}):
        tr = [r for r in q if r['S'] < s and r['L'] is not None]
        a = sum(r['md'] * (r['y'] - r['mp']) for r in tr); b = sum(r['md'] ** 2 for r in tr)
        c = a / b if len(tr) > 100 and b > 0 else 0.0
        for r in q:
            if r['S'] == s:
                r['mc'] = c; r[key] = r['mp'] + c * r['md']
    return q


def clt(d, cl):
    by = collections.defaultdict(float)
    for x, c in zip(d, cl):
        by[c] += x
    v = np.array(list(by.values())); G = len(v)
    return float(d.sum() / math.sqrt((v ** 2).sum() * G / (G - 1))) if G > 1 and (v ** 2).sum() > 0 else 0.0


def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def score(rows, a, b, span, sel=lambda r: True, lined=True):
    """paired absolute error of margin b against margin a over seasons span: (n, mae a, mae b, diff, t by game day)"""
    rr = [r for r in rows if span[0] <= r['S'] <= span[1] and sel(r) and (r['L'] is not None or not lined)]
    if not rr:
        return None
    ea = np.array([abs(r['y'] - r[a]) for r in rr]); eb = np.array([abs(r['y'] - r[b]) for r in rr]); d = eb - ea
    return {'n': len(rr), 'a': round(float(ea.mean()), 4), 'b': round(float(eb.mean()), 4), 'd': round(float(d.mean()), 4), 't': round(clt(d, [r['t'][:10] for r in rr]), 2)}


def logloss(rows, a, b, span, sd=15.0):
    rr = [r for r in rows if span[0] <= r['S'] <= span[1] and r['y'] != 0]
    def ll(k):
        return np.array([-math.log(min(1 - 1e-9, max(1e-9, phi((r[k] if r['y'] > 0 else -r[k]) / sd)))) for r in rr])
    d = ll(b) - ll(a)
    return {'n': len(rr), 'a': round(float(ll(a).mean()), 4), 'b': round(float(ll(b).mean()), 4), 'd': round(float(d.mean()), 5), 't': round(clt(d, [r['t'][:10] for r in rr]), 2)}


def check(path):
    rows, F, betas = load(path, last=2026)
    R = base(rows, betas); mdis(R)
    e0 = max(abs(r['m'] - r_['m']) for r, r_ in zip(R, R)) if False else None
    D = {r['id']: r for r in json.load(gzip.open(path))['rows']}
    em = np.array([abs(r['m'] - D[r['id']]['m']) for r in R]); print('served margin: max |python - model|', float(em.max()), 'mean', float(em.mean()), 'n', len(R))
    rows2, _, _ = load(path, last=2026); R2 = base(rows2, None)
    e0 = np.array([abs(r['m0'] - D[r['id']]['m0']) for r in R2]); print('own weights: max |python m0 - model m0|', float(e0.max()), 'mean', float(e0.mean()))


if __name__ == '__main__':
    import sys
    check(sys.argv[1])
