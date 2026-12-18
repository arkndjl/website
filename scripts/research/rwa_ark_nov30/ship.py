#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""What the page reads after the ARKRWA change (Nov 30 2026): the settings, the preview's ARKRWA slope carried to the new
gaps, and the Bo3 series shrink refit on them. Rerun after the league archive is pulled again.
    python3 scripts/research/rwa_ark_nov30/ship.py   -> data/esea_rwa_fit.json (params, unc, slope), data/esea_game_research.json
                                                       (temperature.bo3.c_now), data/rwa_ark_research.json "ship"
The slope: the page's 14.2 was fit on its own season 59 lines beside the FACEIT term, which the archive does not hold,
so it is carried: 14.2 x (Bo1 slope on the new gaps / Bo1 slope on the old gaps), both fit on the last two seasons in
the archive (the rule scripts/esea_blend_research.py used for the priced five)."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib as L  # noqa: E402

OUT = os.path.join(L.ROOT, 'data', 'rwa_ark_research.json')
FIT = os.path.join(L.ROOT, 'data', 'esea_rwa_fit.json')
GAME = os.path.join(L.ROOT, 'data', 'esea_game_research.json')
B0 = 14.2


def lg(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def temp(z, y):
    c = 1.0
    for _ in range(60):
        p = L.sig(c * z)
        c -= np.sum((p - y) * z) / (np.sum(p * (1 - p) * z * z) + 1e-9)
    return float(c)


def main():
    D = json.load(open(OUT))
    pick = D['rwa3']['pick']
    p, kap = pick['p'], pick['kap']
    ms, M, X = L.load(fresh='--fresh' in sys.argv)
    V = L.values(M)
    last = sorted({m['season'] for m in ms})[-2:]
    Rb = [r for r in L.table(ms, L.gaps(ms, M, V, L.BASE)) if r['season'] in last]
    Rn = [r for r in L.table(ms, L.gaps(ms, M, V, p)) if r['season'] in last]
    for r in Rn:
        r['gapu'] = r['gap'] * r['n'] / (r['n'] + kap)
    y = lambda R: np.array([r['y'] for r in R], float)
    bb = L.fit(np.array([[r['gap'], r['gap'] * r['b3']] for r in Rb]), y(Rb))
    bn = L.fit(np.array([[r['gapu'], r['gapu'] * r['b3']] for r in Rn]), y(Rn))
    slope = round(B0 * float(bn[0] / bb[0]), 1)
    b3 = [r for r in Rn if r['b3']]
    pm = L.sig(slope * np.array([r['gapu'] for r in b3]))
    c = temp(lg(pm * pm * (3 - 2 * pm)), y(b3))
    b3o = [r for r in Rb if r['b3']]
    po = L.sig(B0 * np.array([r['gap'] for r in b3o]))
    c_old = temp(lg(po * po * (3 - 2 * po)), y(b3o))
    ship = {'seasons': last, 'bo1_slope_old': round(float(bb[0]), 3), 'bo1_slope_new': round(float(bn[0]), 3), 'slope': slope,
            'series_c': round(c, 3), 'series_c_on_old_gaps': round(c_old, 3), 'n_bo3': len(b3), 'params': p, 'unc': kap}
    print(ship, file=sys.stderr)
    D['ship'] = ship
    json.dump(D, open(OUT, 'w'), indent=1)
    F = json.load(open(FIT))
    F['params'] = {**F['params'], 's': p['s'], 'it': p['it']}
    F['unc'], F['slope'] = kap, slope
    F['nov30'] = {'held': D['rwa2']['final_vs_shipped']['all'], 'main': D['rwa2']['final_vs_shipped']['main'], 'src': 'scripts/research/rwa_ark_nov30'}
    json.dump(F, open(FIT, 'w'), indent=1)
    G = json.load(open(GAME))
    if 0.2 < c <= 1:
        G['temperature']['bo3']['c_now'] = round(c, 3)
        G['temperature']['bo3']['c_now_from'] = 'scripts/research/rwa_ark_nov30/ship.py: refit on the Nov 30 ARKRWA gaps (slope %s, low-sample shrink %s)' % (slope, kap)
        json.dump(G, open(GAME, 'w'), indent=1)


if __name__ == '__main__':
    main()
