#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Q3 (prereg.md): what KAST, trade kills and traded deaths add to the pro rating, held out -> data/rwa_ark_research.json "demo"."""
import json
import math
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cs2_players as C  # noqa: E402

OUT = os.path.join(ROOT, 'data', 'rwa_ark_research.json')


def sqm(M, c, p, mos):
    e, mo = [], []
    for k, m in enumerate(mos):
        T = C.ordd(m + '-01')
        T2 = C.ordd((C.dt.date.fromordinal(T) + C.dt.timedelta(days=32)).replace(day=1).isoformat())
        th, _ = C.ratings(M, c, T, p)
        gi = np.where((M.gd >= T) & (M.gd < T2))[0]
        x = (th[M.p[M.five[gi, 0]]].sum(1) - th[M.p[M.five[gi, 1]]].sum(1)) / 200
        e.append((M.y[M.five[gi, 0, 0]] - 0.5 - p['a'] * x) ** 2)
        mo.append(np.full(len(gi), k))
    return np.concatenate(e), np.concatenate(mo)


def main():
    M = C.Maps()
    p = json.load(open(C.FIT))['params']
    last = C.dt.date.fromordinal(int(M.gd.max()))
    tm, hm = C.months(*C.TUNE, last), C.months(*C.HELD, last)
    tune_g = M.gd < C.ordd(C.TUNE[1])
    X0 = M.X
    res = {}
    E = {}
    for nm, drop in (('full', ()), ('no KAST, trade kills, traded deaths', ('kast', 'tk', 'td')), ('no KAST', ('kast',)), ('no trade kills, traded deaths', ('tk', 'td'))):
        M.X = X0[:, [i for i, s in enumerate(C.STATS) if s not in drop]]
        b, ml, r2 = C.stat_weights(M, tune_g)
        c = C.contributions(M, b, ml, p.get('pm', 0.0))
        q = dict(p)
        q['a'] = C.fit_scale(M, c, q, tm[::2])
        e, mo = sqm(M, c, q, hm)
        E[nm] = e
        d = e - E['full']
        g = np.array([d[mo == k].sum() for k in np.unique(mo)])
        res[nm] = {'map_r2': round(r2, 4), 'held_mse': round(float(e.mean()), 6), 'd': round(float(d.mean()), 7),
                   't': round(float(g.sum() / (math.sqrt(len(g)) * g.std(ddof=1) + 1e-12)), 2) if drop else 0.0, 'n': len(e)}
        print(nm, res[nm], file=sys.stderr)
    M.X = X0
    D = json.load(open(OUT))
    D['demo'] = {'held': [C.HELD[0], last.isoformat()], 'tests': res}
    json.dump(D, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
