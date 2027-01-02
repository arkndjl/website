"""Scores .rows.json from rows.py against the closing line: the close, + the shipped sat-last-game term (proxy), + the
likely starters read from the game (start) or every rotation player read from the game (oracle). Slopes fit on
2016-20, MAE on 2021-26, paired t by game and by season. Writes results.json."""
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, '.rows.json')))
S = np.array([r['s'] for r in R]); y = np.array([r['y'] for r in R])
F = {k: np.array([r[k] for r in R]) for k in ('proxy', 'oracle', 'start')}
tr, te = S <= 2020, S >= 2021


def fit(cols):
    X = np.column_stack(cols)
    b = np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]
    return X @ b, b


def tg(a, b):
    d = (a - b)[te]
    return float(d.mean() / (d.std(ddof=1) / np.sqrt(len(d))))


def ts(a, b):
    ds = np.array([(a - b)[S == s].mean() for s in range(2021, 2027)])
    return float(ds.mean() / (ds.std(ddof=1) / np.sqrt(len(ds)))), int((ds < 0).sum())


base = np.abs(y)
pB, bB = fit([F['proxy']]); eB = np.abs(y - pB)
out = {'games': {'tune': int(tr.sum()), 'held': int(te.sum())},
       'close': round(float(base[te].mean()), 4),
       'proxy': {'mae': round(float(eB[te].mean()), 4), 'b': round(float(bB[0]), 3), 't_vs_close': round(tg(eB, base), 2)}}
for m in ('start', 'oracle'):
    p, b = fit([F['proxy'], F[m] - F['proxy']]); e = np.abs(y - p)
    t2, n = ts(e, eB)
    k = te & (F[m] != F['proxy'])
    out[m] = {'mae': round(float(e[te].mean()), 4), 'b': [round(float(x), 3) for x in b], 't_game': round(tg(e, eB), 2),
              't_season': round(t2, 2), 'seasons_better': f'{n} of 6', 'changed_held': int(k.sum()),
              'mae_changed': [round(float(eB[k].mean()), 3), round(float(e[k].mean()), 3)]}
print(json.dumps(out, indent=1))
json.dump(out, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
