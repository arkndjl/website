# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NBA: recent seasons weighted more in the margin fit (prereg.md item 2). Reads the rows nba.py --all --rows writes.

    python3 scripts/research/game_drift_dec09/home.py <rows.json.gz>
"""
import gzip
import json
import math
import sys

import numpy as np

FEATS = ['elo', 'eff', 'mkt', 'home', 'lin', 'eloPo', 'rest']


def main(fn):
    R = [r for r in json.load(gzip.open(fn, 'rt')) if r['S'] <= 2026]
    X = np.array([[r['x'][f] for f in FEATS] for r in R]); y = np.array([r['y'] for r in R], float)
    S = np.array([r['S'] for r in R])

    def wf(h):
        pred = np.full(len(y), np.nan)
        for s in range(2015, 2027):
            tr, te = S < s, S == s
            w = np.ones(tr.sum()) if h is None else 0.5 ** ((s - 1 - S[tr]) / h)
            sw = np.sqrt(w)
            b = np.linalg.lstsq(X[tr] * sw[:, None], y[tr] * sw, rcond=None)[0]
            pred[te] = X[te] @ b
        return np.abs(pred - y)

    tune, hold = (S >= 2015) & (S <= 2021), S >= 2022
    base = wf(None)
    tt = lambda a, k: float((a[k] - base[k]).mean() / ((a[k] - base[k]).std(ddof=1) / math.sqrt(k.sum())))
    out = {'base': {'tune': round(float(base[tune].mean()), 4), 'hold': round(float(base[hold].mean()), 4)}, 'cands': {}}
    for h in (1, 2, 3, 5):
        e = wf(h)
        out['cands'][h] = {'tune': round(float(e[tune].mean()), 4), 'tTune': round(tt(e, tune), 2),
                           'hold': round(float(e[hold].mean()), 4), 'tHold': round(tt(e, hold), 2)}
    best = min(out['cands'], key=lambda h: out['cands'][h]['tune'])
    out['picked'] = best
    out['pass'] = out['cands'][best]['tHold'] <= -2 and out['cands'][best]['tune'] < out['base']['tune']
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
