#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Test A2 of prereg.md: a temperature on the shipped chance, by format. -> data/esea_game_research.json "temperature"
    python3 scripts/research/esea_game_nov30/test_a2.py"""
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


def sig(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def lg(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def shipped(r):
    p = sig(SHIPPED * r['rwa'])
    return p * p * (3 - 2 * p) if r['bo'] >= 3 else p


def temp(rows):
    z, y, c = np.array([lg(shipped(r)) for r in rows]), np.array([r['y'] for r in rows], float), 1.0
    for _ in range(60):
        p = sig(c * z)
        c -= np.sum((p - y) * z) / (np.sum(p * (1 - p) * z * z) + 1e-9)
    return float(c)


def judge(rows, pn, minm):
    y = np.array([r['y'] for r in rows], float)
    a, b = ll(np.array([pn[r['id']] for r in rows]), y), ll(np.array([shipped(r) for r in rows]), y)
    t = harness.paired(a, b, cluster=np.array([r['day'] for r in rows]))
    mo = defaultdict(list)
    for r, d in zip(rows, a - b):
        mo[r['month']].append(d)
    mo = {k: v for k, v in mo.items() if len(v) >= minm}
    return {'n': len(rows), 'base': round(float(b.mean()), 4), 'new': round(float(a.mean()), 4), 'd': round(t['d'], 5), 't': round(t['t'], 2),
            'months': [int(sum(sum(v) < 0 for v in mo.values())), len(mo)]}


def calib(ps, ys, cuts=(.5, .6, .7, .8, .9, 1.01)):
    out = []
    for lo, hi in zip(cuts, cuts[1:]):
        v = [(max(p, 1 - p), y if p >= .5 else 1 - y) for p, y in zip(ps, ys) if lo <= max(p, 1 - p) < hi]
        if v:
            out.append({'lo': lo, 'hi': min(hi, 1.0), 'n': len(v), 'p': round(float(np.mean([x[0] for x in v])), 3), 'won': round(float(np.mean([x[1] for x in v])), 3)})
    return out


def main():
    R = [r for r in pickle.load(open(CACHE, 'rb'))['rows'] if r['bo'] in (1, 3)]
    res = {'shipped': SHIPPED, 'held': [58, 59]}
    for bo, minm in ((3, 10), (1, 20)):
        q = [r for r in R if r['bo'] == bo]
        pn, cs = {}, {}
        for s in (58, 59):
            c = temp([r for r in q if s - 2 <= r['season'] < s])
            cs[s] = round(c, 3)
            for r in q:
                if r['season'] == s:
                    pn[r['id']] = float(sig(c * lg(shipped(r))))
        H = [r for r in q if r['season'] >= 58]
        HM = [r for r in H if r['div'] == 'Main']
        o = {'c': cs, 'c_now': round(temp([r for r in q if r['season'] >= 58]), 3), 'Main': judge(HM, pn, minm), 'all': judge(H, pn, minm),
             'calibration_main': {'shipped': calib([float(shipped(r)) for r in HM], [r['y'] for r in HM]), 'new': calib([pn[r['id']] for r in HM], [r['y'] for r in HM])},
             'calibration_all': {'shipped': calib([float(shipped(r)) for r in H], [r['y'] for r in H]), 'new': calib([pn[r['id']] for r in H], [r['y'] for r in H])}}
        m = o['Main']
        o['pass'] = bool(m['d'] < 0 and m['t'] <= -2 and m['months'][0] * 2 > m['months'][1])
        res['bo%d' % bo] = o
        print(bo, json.dumps({k: v for k, v in o.items() if not k.startswith('calib')}))
        print('  main', o['calibration_main'])
    full = json.load(open(OUT)) if os.path.exists(OUT) else {}
    full['temperature'] = res
    json.dump(full, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
