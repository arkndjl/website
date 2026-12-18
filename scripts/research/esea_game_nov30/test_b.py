#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Test B of prereg.md (as amended): inputs beside the ARKRWA gap. -> data/esea_game_research.json "inputs"
    python3 scripts/research/esea_game_nov30/test_b.py"""
import json
import os
import pickle
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import harness  # noqa: E402

OUT = os.path.join(ROOT, 'data', 'esea_game_research.json')
CACHE = os.path.join(ROOT, 'scripts', '.cache', 'esea', 'game_nov30.pkl')
SHIPPED = 14.2
HELD = (58, 59)
BASE = ['rwa', 'rwa_bo3', 'lv']
CANDS = {'wr': ['wr'], 'form60': ['form60'], 'form180': ['form180'], 'form5': ['form5'], 'tres': ['tres'], 'rec': ['rec'],
         'telo': ['telo'], 'h2h': ['h2h'], 'ten': ['ten'], 'exp': ['exp'], 'rest': ['rest'], 'one': ['one'], 'rwa2': ['rwa2', 'rwa2_bo3'], 'po': ['po']}


def sig(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def fit(X, y, lam=1e-3):
    b = np.zeros(X.shape[1])
    for _ in range(40):
        p = sig(X @ b)
        g = X.T @ (p - y) + lam * b
        H = (X * (p * (1 - p))[:, None]).T @ X + lam * np.eye(len(b))
        d = np.linalg.solve(H, g)
        b -= d
        if np.abs(d).max() < 1e-8:
            break
    return b


def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def prep(rows, telo_k):
    for r in rows:
        b3 = 1.0 if r['bo'] >= 3 else 0.0
        r['rwa_bo3'] = r['rwa'] * b3
        r['rwa2'] = r['rwa'] * abs(r['rwa'])
        r['rwa2_bo3'] = r['rwa2'] * b3
        r['po'] = r['rwa'] * (0.0 if r['stage'] == 'Regular Season' else 1.0)
        r['telo'] = r[f'telo{telo_k}']
        r['lv'] = r['lv'] or 0.0


def walk(rows, cols, held=HELD, need=None):
    """{id: chance} for the held seasons, each fit on the two seasons before it. need: a column that must not be None"""
    out, coefs = {}, {}
    for s in range(held[0], held[1] + 1):
        ok = lambda r: need is None or r[need] is not None
        tr = [r for r in rows if s - 2 <= r['season'] < s and ok(r)]
        te = [r for r in rows if r['season'] == s and ok(r)]
        if not te or len(tr) < 200:
            continue
        b = fit(np.array([[r[c] for c in cols] for r in tr], float), np.array([r['y'] for r in tr], float))
        p = sig(np.array([[r[c] for c in cols] for r in te], float) @ b)
        coefs[s] = [round(float(x), 3) for x in b]
        out.update({r['id']: float(q) for r, q in zip(te, p)})
    return out, coefs


def judge(pn, pb, rows):
    rows = [r for r in rows if r['id'] in pn and r['id'] in pb]
    if len(rows) < 50:
        return None
    y = np.array([r['y'] for r in rows], float)
    a, b = ll(np.array([pn[r['id']] for r in rows]), y), ll(np.array([pb[r['id']] for r in rows]), y)
    t = harness.paired(a, b, cluster=np.array([r['day'] for r in rows]))
    mo = defaultdict(list)
    for r, d in zip(rows, a - b):
        mo[r['month']].append(d)
    mo = {k: v for k, v in mo.items() if len(v) >= 20}
    return {'n': len(rows), 'base': round(float(b.mean()), 4), 'new': round(float(a.mean()), 4), 'd': round(t['d'], 5), 't': round(t['t'], 2),
            'p': t['p'], 'months': [int(sum(sum(v) < 0 for v in mo.values())), len(mo)]}


def bo3(p):
    return p * p * (3 - 2 * p)


def main():
    D = pickle.load(open(CACHE, 'rb'))
    R = [r for r in D['rows'] if r['bo'] in (1, 3)]
    # team Elo K on the tune seasons only (walk forward 56-57 from the two seasons before)
    best = None
    for K in (16, 32, 64):
        prep(R, K)
        pk, _ = walk(R, BASE + ['telo'], held=(56, 57))
        q = [r for r in R if r['id'] in pk]
        v = float(ll(np.array([pk[r['id']] for r in q]), np.array([r['y'] for r in q], float)).mean())
        if best is None or v < best[0]:
            best = (v, K)
    prep(R, best[1])
    H = [r for r in R if HELD[0] <= r['season'] <= HELD[1]]
    HM = [r for r in H if r['div'] == 'Main']
    pb, cb = walk(R, BASE)
    ship = {r['id']: (bo3(float(sig(SHIPPED * r['rwa']))) if r['bo'] >= 3 else float(sig(SHIPPED * r['rwa']))) for r in H}
    res = {'held': list(HELD), 'fit': 'walk forward, the two seasons before each held season', 'base_cols': BASE, 'base_coef': cb, 'telo_K': best[1],
           'base_vs_shipped': {'all': judge(pb, ship, H), 'Main': judge(pb, ship, HM)}, 'cands': {}}
    for name, cols in CANDS.items():
        need = cols[0] if name == 'wr' else None
        pn, cn = walk(R, BASE + cols, need=need)
        pbb = walk(R, BASE, need=need)[0] if need else pb
        c = {'coef': cn, 'all': judge(pn, pbb, H), 'Main': judge(pn, pbb, HM), 'Main_vs_shipped': judge(pn, ship, HM)}
        a, m, s = c['all'], c['Main'], c['Main_vs_shipped']
        c['pass_base'] = bool(a and m and a['d'] < 0 and a['t'] <= -2 and a['months'][0] * 2 > a['months'][1] and m['t'] < 1)
        c['pass'] = bool(c['pass_base'] and s['d'] < 0 and s['t'] <= -2 and s['months'][0] * 2 > s['months'][1])
        res['cands'][name] = c
    ps = [res['cands'][k]['all']['p'] for k in CANDS]
    for k, h in zip(CANDS, harness.holm(ps)):
        res['cands'][k]['holm'] = round(float(h), 4)
    full = json.load(open(OUT)) if os.path.exists(OUT) else {}
    full['inputs'] = res
    json.dump(full, open(OUT, 'w'), indent=1)
    print('base', cb, res['base_vs_shipped'], 'K', best)
    for k, c in res['cands'].items():
        print(f"{k:8s} all d {c['all']['d']:+.5f} t {c['all']['t']:+.2f} mo {c['all']['months']} | Main t {c['Main']['t']:+.2f} | vs shipped Main d {c['Main_vs_shipped']['d']:+.5f} t {c['Main_vs_shipped']['t']:+.2f} mo {c['Main_vs_shipped']['months']} | holm {c['holm']} {'PASS' if c['pass'] else ('pass base' if c['pass_base'] else '')} coef {c['coef'].get(59)}")


if __name__ == '__main__':
    main()
