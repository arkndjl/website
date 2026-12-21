#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NFL structure tests on nfl_dump.py's design (prereg.md). The base is the walk-forward least squares of
scripts/games_wf/nfl_wf.py (each season on every season from 2012 before it); `check` holds it to the committed file.
    python3 nfl_core.py <dump.json.gz> check | tune | held
Seasons after 2025 are dropped on load: 2026-27 is the lockbox."""
import collections, gzip, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
LAST = 2025
TUNE, HELD = (2015, 2020), (2021, 2025)


def load(path, last=LAST):
    D = json.load(gzip.open(path)); rows = [r for r in D['rows'] if r['S'] <= last]
    return rows, D['feats'], D['sd']


def huber_ls(X, y, d, iters=50):
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    for _ in range(iters):
        w = np.sqrt(np.minimum(1.0, d / np.maximum(np.abs(y - X @ b), 1e-9)))
        b2 = np.linalg.lstsq(X * w[:, None], y * w, rcond=None)[0]
        if np.max(np.abs(b2 - b)) < 1e-8:
            break
        b = b2
    return b


def walk(rows, key='m', huber=None, first=2015):
    X = np.array([r['x'] for r in rows]); y = np.array([r['y'] for r in rows]); S = np.array([r['S'] for r in rows])
    for s in range(first, int(S.max()) + 1):
        tr, te = S < s, S == s
        b = huber_ls(X[tr], y[tr], huber) if huber else np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]
        for i in np.where(te)[0]:
            rows[i][key] = float(X[i] @ b)


def clt(d, cl):
    by = collections.defaultdict(float)
    for x, c in zip(d, cl):
        by[c] += x
    v = np.array(list(by.values())); G = len(v)
    return float(d.sum() / math.sqrt((v ** 2).sum() * G / (G - 1))) if G > 1 and (v ** 2).sum() > 0 else 0.0


def score(rows, a, b, span, lined=True):
    rr = [r for r in rows if span[0] <= r['S'] <= span[1] and a in r and (r['L'] is not None or not lined)]
    ea = np.array([abs(r['y'] - r[a]) for r in rr]); eb = np.array([abs(r['y'] - r[b]) for r in rr]); d = eb - ea
    return {'n': len(rr), 'a': round(float(ea.mean()), 4), 'b': round(float(eb.mean()), 4), 'd': round(float(d.mean()), 4), 't': round(clt(d, [(r['S'], r['wk']) for r in rr]), 2)}


def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def key_mult(tr, sd, top=45):
    """how much more often each absolute margin comes up than the normal around the model's margin says, from training
    games: observed count of |margin| = j over the count the normal expects, shrunk toward 1 by 30 games"""
    obs = np.zeros(top + 1); ex = np.zeros(top + 1)
    for r in tr:
        j = int(abs(r['y']))
        if j <= top:
            obs[j] += 1
        for k in range(-top, top + 1):
            ex[abs(k)] += phi((k + .5 - r['m']) / sd) - phi((k - .5 - r['m']) / sd)
    return (obs + 30) / (ex + 30)


def win_key(m, sd, mult, top=45):
    """P(home wins | no tie) from the normal's mass at each whole margin times its key-number multiplier"""
    up = dn = 0.0
    for k in range(1, top + 1):
        up += mult[k] * (phi((k + .5 - m) / sd) - phi((k - .5 - m) / sd)); dn += mult[k] * (phi((-k + .5 - m) / sd) - phi((-k - .5 - m) / sd))
    return up / (up + dn)


def winloss(rows, span, sd, first=2015):
    """paired win log loss: the normal (shipped) against the key-number form, multipliers from the seasons before"""
    out = []
    for s in range(max(span[0], first + 1), span[1] + 1):
        tr = [r for r in rows if first <= r['S'] < s and 'm' in r]; mult = key_mult(tr, sd)
        for r in rows:
            if r['S'] == s and r['y'] != 0:
                pa = min(1 - 1e-9, max(1e-9, phi(r['m'] / sd))); pb = min(1 - 1e-9, max(1e-9, win_key(r['m'], sd, mult)))
                ya = r['y'] > 0
                out.append((-math.log(pa if ya else 1 - pa), -math.log(pb if ya else 1 - pb), (r['S'], r['wk'])))
    a = np.array([o[0] for o in out]); b = np.array([o[1] for o in out])
    return {'n': len(out), 'a': round(float(a.mean()), 5), 'b': round(float(b.mean()), 5), 'd': round(float((b - a).mean()), 6), 't': round(clt(b - a, [o[2] for o in out]), 2)}


if __name__ == '__main__':
    rows, F, sd = load(sys.argv[1]); mode = sys.argv[2]
    walk(rows)
    if mode == 'check':
        W = {r['id']: r for r in json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'games_wf', 'nfl.json.gz')))}
        e = [abs(r['m'] - W[r['id']]['m']) for r in rows if r['id'] in W and 'm' in r]
        print('walk-forward margins: n', len(e), 'max |research - committed file|', round(max(e), 4), 'mean', round(float(np.mean(e)), 5))
    span = TUNE if mode == 'tune' else HELD if mode == 'held' else None
    if span:
        print('==', mode, span)
        for d in (7, 10, 14, 20):
            if mode == 'held' and d != 14:
                continue
            walk(rows, 'c', huber=d); print('N2 Huber', d, score(rows, 'm', 'c', span))
        print('N1 key-number win chance', winloss(rows, span, sd))
