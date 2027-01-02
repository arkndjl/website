#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""P1 (prereg.md): the January grade against its mean with the October grade of the season before.
Rows: the prospect model's own rows a tour (tennis_prospects.build_rows), passed as a pickle (rows, {'S', 'P'})."""
import json
import os
import pickle
import sys
import numpy as np
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
import tennis_prospects as TP  # noqa: E402


def grades(X, tour, kept, sc, snap):
    X = X[(X.snap == snap) & (X.by >= TP.COHORTS[0]) & (X.by <= TP.COHORTS[1])].reset_index(drop=True)
    F = TP.design(X); y = TP.fv_rarity(X.pk.values, sc); pos = y > 20; by = X.by.values
    E = TP.loso(F, y, pos, by, kept)[2]
    tr = by <= TP.FWD
    bl, bo = TP.hurdle(F, y, pos, kept, tr)
    A = np.column_stack([np.ones(len(F)), F[kept].values]); p = TP.sig(A @ bl)
    g = lambda e: np.clip(e, 20, 80)
    return pd.DataFrame({'pid': X.pid, 'season': X.season, 'by': by, 'y': y, 'g': g(E), 'f': g((1 - p) * 20 + p * (A @ bo))})


def tt(d, pid):
    s = pd.Series(d).groupby(np.asarray(pid)).sum().values
    return round(float(d.mean()), 3), round(float(s.sum() / (s.std(ddof=1) * len(s) ** .5)), 2)


out = {}
fit = json.load(open(TP.FIT))
for tour in TP.TOURS:
    X, B = pickle.load(open(f'{sys.argv[1]}/rows_{tour}.pkl', 'rb'))
    sc = TP.scale({tour: B}, tour)
    J, O = (grades(X, tour, fit[tour]['kept'], sc, s) for s in ('01-15', '10-26'))
    O['season'] += 1
    D = J.merge(O[['pid', 'season', 'g', 'f']], on=['pid', 'season'], suffixes=('', 'o'))
    r = {'n': len(D), 'players': int(D.pid.nunique())}
    for k, m in (('all', D.y > 0), ('40+', np.maximum(D.g, D.go) >= 40), ('45+', np.maximum(D.g, D.go) >= 45)):
        e = D[m]
        r[k] = dict(n=len(e), jan=round(float(((e.g - e.y) ** 2).mean()), 2), oct=round(float(((e.go - e.y) ** 2).mean()), 2),
                    mean=round(float((((e.g + e.go) / 2 - e.y) ** 2).mean()), 2),
                    t=tt((((e.g + e.go) / 2 - e.y) ** 2 - (e.g - e.y) ** 2).values, e.pid))
        w = e[e.by > TP.FWD]
        r[k]['fwd'] = tt((((w.f + w.fo) / 2 - w.y) ** 2 - (w.f - w.y) ** 2).values, w.pid)
    r['bands'] = {}
    for lo, hi in ((20, 25), (25, 30), (30, 35), (35, 40), (40, 45), (45, 50), (50, 60), (60, 81)):
        e = D[(D.go >= lo) & (D.go < hi)]
        if len(e) > 20: r['bands'][lo] = dict(n=len(e), oct=round(e.go.mean(), 1), jan=round(e.g.mean(), 1), became=round(e.y.mean(), 1))
    out[tour] = r
    print(tour, json.dumps(r, indent=None))
json.dump(out, open(os.path.join(HERE, 'jan_grades.json'), 'w'), indent=1)
