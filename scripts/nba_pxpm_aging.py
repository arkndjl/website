#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""pARKPM's aging curve, fit by hand: python3 scripts/nba_pxpm_aging.py -> data/nba_pxpm_aging.json, then
python3 scripts/nba_xpm.py --shrink. For each season n, a quadratic in next season's age (20-36, clipped, centred on 27)
fit by least squares, weighted by next season's minutes, to the miss of pARKPM before aging (next season's ARKPM minus
`sxn`) over players with 250+ minutes next season, seasons m with m + 1 <= n only. The old curve was the delta method on
ARKPM from one season to the next (nba_games.aging_curve), which only sees players who play both seasons and left pARKPM
.15 high at 31-33 and .30 at 34 and over. Dec 18 2026 (scripts/research/arkpm_aging_dec18/, prereg.md): held-out player
RMSE 1.2060 to 1.2033 (t -3.06, 12 of 15), next-season team net R2 .6746 to .6767 (P(better) .93, 8 of 9 pairs)."""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); sys.path.insert(0, HERE)
import nba_xpm as X
import nba_games as N

FN = os.path.join(ROOT, 'data', 'nba_pxpm_aging.json')
LO, HI, MID, MINROWS, NEXTMP = 20, 36, 27, 300, 250


def design(a): x = min(max(a, LO), HI) - MID; return [1.0, x, x * x]


def base(n, d):
    """pid -> (pARKPM before aging, age next season): `sxn` where the file has it, else sxpm less the delta-method curve"""
    cv = None; out = {}
    for p in d['players']:
        if p.get('pr') or p.get('sxpm') is None or p.get('oxpm') is None or not p.get('age'): continue
        if p.get('sxn') is not None: b = p['sxn']
        else:
            if cv is None: cv = N.aging_curve(min(n + 1, X.current_season())) or (lambda a: 0.0)
            b = p['sxpm'] - X.PXPM_AGE * cv(p['age'] + 1)
        out[p['id']] = (b, p['age'] + 1)
    return out


def fit():
    last = X.current_season() - 1                       # the season in progress is never an outcome
    F = {}
    for f in os.listdir(X.OUT):
        if f.endswith('.json'): F[int(f[:4])] = json.load(open(os.path.join(X.OUT, f)))
    B = {n: base(n, d) for n, d in F.items()}
    rows = {}                                            # outcome season -> [(design, miss, minutes)]
    for m in sorted(B):
        if m + 1 not in F or m + 1 > last: continue
        nx = {p['id']: p for p in F[m + 1]['players'] if not p.get('pr') and p.get('xpm') is not None}
        rows[m + 1] = [(design(a), nx[pid]['xpm'] - b, nx[pid]['mp']) for pid, (b, a) in B[m].items()
                       if pid in nx and nx[pid]['mp'] >= NEXTMP]
    out = {'form': f'quadratic in next season\'s age, clipped {LO}-{HI}, centred {MID}', 'c': {}, 'n': {}}
    for n in range(min(B), last + 1):
        R = sum((rows[s] for s in rows if s <= n), [])
        if len(R) < MINROWS: continue
        Xm = np.array([r[0] for r in R]); y = np.array([r[1] for r in R]); w = np.array([r[2] for r in R], float)
        c = np.linalg.solve(Xm.T @ (Xm * w[:, None]), Xm.T @ (w * y))
        out['c'][str(n)] = [round(float(v), 5) for v in c]; out['n'][str(n)] = len(R)
    json.dump(out, open(FN, 'w'), indent=1)
    print('seasons', list(out['c'])[0], '-', list(out['c'])[-1], 'last', out['c'][str(last)],
          {a: round(float(np.dot(out['c'][str(last)], design(a))), 2) for a in (21, 24, 27, 30, 33, 36)})


if __name__ == '__main__':
    fit()
