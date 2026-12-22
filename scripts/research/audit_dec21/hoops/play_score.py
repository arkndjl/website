# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The play-chance fit on the old rosters against the refit on the fixed ones (prereg.md, second round, defect): each
season 2021-22 to 2025-26 by the fold fit on the seasons before it, both scored on the fixed rosters' rows.

    python3 play_score.py       # play_score.json
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
import nba_play as P
from filters import tday

R = [r for r in P.rows() if 2022 <= r[0] <= 2026]
old, new = (json.load(open(os.path.join(HERE, f'nba_play_{k}.json')))['walk'] for k in ('old', 'new'))
w = np.array([r[2]['R'] for r in R]); y = np.array([r[3] for r in R]); S = np.array([r[0] for r in R])
_, day = np.unique([r[1] for r in R], return_inverse=True)
st = np.array([r[2]['st'] for r in R])
p = [np.array([P.prob(r[2], F[str(r[0])]) for r in R]) for F in (old, new)]
ll = [-(y * np.log(q) + (1 - y) * np.log(1 - q)) for q in p]


def block(k):
    a, b = (np.average(l[k], weights=w[k]) for l in ll)
    return {'rows': int(k.sum()), 'old': round(float(a), 5), 'new': round(float(b), 5), 't': round(tday(((ll[1] - ll[0]) * w)[k] / w[k].mean(), day[k]), 2),
            'played': round(float(np.average(y[k], weights=w[k])), 4), 'pOld': round(float(np.average(p[0][k], weights=w[k])), 4), 'pNew': round(float(np.average(p[1][k], weights=w[k])), 4)}


out = {'all': block(S > 0), 'bySeason': {int(s): block(S == s) for s in range(2022, 2027)}, 'byStatus': {str(s): block(st == s) for s in np.unique(st)}}
json.dump(out, open(os.path.join(HERE, 'play_score.json'), 'w'), indent=1)
print(json.dumps(out['all']), json.dumps(out['bySeason']), json.dumps(out['byStatus']), sep='\n')
