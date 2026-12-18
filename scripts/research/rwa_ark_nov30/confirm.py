#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The two reads prereg.md holds back for matches played after every fit (run after the archive is pulled past Oct 26):
  confirm   season 59 league matches after the old archive's last day, shipped ARKRWA against the Nov 30 form, slopes
            fit walk forward on the two seasons before (as the held test)
  forward   the page's own forward log (scripts/data/esea_league_log.jsonl): the logged chance against the Nov 30
            preview (slope and low-sample shrink from data/esea_rwa_fit.json, series shrink from
            data/esea_game_research.json), ratings read at the Monday before each match
-> data/rwa_ark_research.json "confirm". A result worse at t >= 2 on either takes the change down.
    python3 scripts/research/rwa_ark_nov30/confirm.py <old asof, unix seconds>"""
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib as L  # noqa: E402

OUT = os.path.join(L.ROOT, 'data', 'rwa_ark_research.json')
LOG = os.path.join(L.ROOT, 'scripts', 'data', 'esea_league_log.jsonl')


def tday(d, day):
    by = defaultdict(float)
    for x, k in zip(d, day):
        by[k] += x
    g = np.array(list(by.values()))
    return {'n': len(d), 'days': len(g), 'diff': round(float(np.mean(d)), 5), 't': round(float(g.sum() / (math.sqrt(len(g)) * g.std(ddof=1) + 1e-12)), 2) if len(g) > 2 else None}


def main():
    cut = float(sys.argv[1])
    D = json.load(open(OUT))
    p, kap = D['rwa3']['pick']['p'], D['rwa3']['pick']['kap']
    ms, M, X = L.load(fresh=True)
    V = L.values(M)
    Gb, Gn = L.gaps(ms, M, V, L.BASE), L.gaps(ms, M, V, p)
    Rb, Rn = L.table(ms, Gb), L.table(ms, Gn)
    for r in Rn:
        r['gap'] = r['gap'] * r['n'] / (r['n'] + kap)
    s = max(r['season'] for r in Rn)
    a, _ = L.walk(Rb, (s,))
    b, _ = L.walk(Rn, (s,))
    new = [r for r in Rn if r['season'] == s and r['at'] > cut and r['id'] in a and r['id'] in b]
    res = {'cut': cut, 'season': s}
    if new:
        d = [b[r['id']] - a[r['id']] for r in new]
        res['confirm'] = dict(tday(d, [r['day'] for r in new]), base=round(float(np.mean([a[r['id']] for r in new])), 4), new=round(float(np.mean([b[r['id']] for r in new])), 4))
        mn = [r for r in new if r['div'] == 'Main']
        if mn:
            res['confirm']['main'] = tday([b[r['id']] - a[r['id']] for r in mn], [r['day'] for r in mn])
    # the forward log
    F = json.load(open(os.path.join(L.ROOT, 'data', 'esea_rwa_fit.json')))
    c = json.load(open(os.path.join(L.ROOT, 'data', 'esea_game_research.json')))['temperature']['bo3']['c_now']
    lines = {}
    for l in open(LOG):
        if l.strip():
            x = json.loads(l)
            lines[x['id']] = x
    lines = [x for x in lines.values() if x.get('res') and not x.get('void') and x['res'].get('w') in (0, 1) and x.get('in', {}).get('lf') is not None]
    import esea_rwa_research as RW
    cuts = RW.weekly(ms) + [max(m['at'] for m in ms) + 1]
    cache = {}

    def at(T):
        k = max((q for q in cuts if q <= T), default=cuts[0])
        if k not in cache:
            cache[k] = L.rate(M, V, k, p)
        return cache[k]
    sg = lambda z: 1 / (1 + math.exp(-z))
    rows = []
    for x in lines:
        th, W = at(x['at'])
        dv = 1 if x.get('div') == 'advanced' else 0
        side = []
        for ws in (x['f1'], x['f2']):
            tw = sum(w for _, w in ws) or 1
            v = n = 0.0
            for q, w in ws:
                i = M.pid.get(q)
                if i is None or W[i] <= 0:
                    v += w / tw * (p['g'] * dv + p['nu'])
                else:
                    v += w / tw * th[i]
                    n += w / tw * W[i]
            side.append((v * 5, n))
        n = min(side[0][1], side[1][1])
        gap = (side[0][0] - side[1][0]) / 100 * n / (n + F['unc'])
        pm = sg(0.316 * x['in']['lf'] + F['slope'] * gap)
        if (x.get('bo') or 1) >= 3:
            ps = pm * pm * (3 - 2 * pm)
            pm = sg(c * math.log(ps / (1 - ps)))
        y = x['res']['w']
        ll = lambda q: -(y * math.log(min(max(q, 1e-6), 1 - 1e-6)) + (1 - y) * math.log(min(max(1 - q, 1e-6), 1 - 1e-6)))
        rows.append((ll(pm) - ll(x['p']), x['at'] // 86400, ll(x['p']), ll(pm)))
    if rows:
        res['forward'] = dict(tday([r[0] for r in rows], [r[1] for r in rows]), logged=round(float(np.mean([r[2] for r in rows])), 4), new=round(float(np.mean([r[3] for r in rows])), 4))
    print(res, file=sys.stderr)
    D['confirm'] = res
    json.dump(D, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
