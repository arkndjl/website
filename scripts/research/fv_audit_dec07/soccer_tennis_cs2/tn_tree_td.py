"""Addendum 1: ATP tree blend against the live unfinished-careers form, as-of walk-forward, scored on births 1998."""
import json
import math
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tn_common as C  # noqa: E402

T = C.T
B, ROWS, D, NOTES = C.load()
tour = 'atp'
kept = D[tour]['kept']
sc = D[tour]['sc']
pk, _ = T.peaks(B[tour]['S'], B[tour]['P'])
R0 = ROWS[tour]
R0 = R0[(R0.snap == C.SNAP) & (R0.by >= 1979)].reset_index(drop=True)
R0['pk'] = R0.pid.map(pk).fillna(0).values
recs = []
for N in range(2012, 2020):
    T.COHORTS = (1979, N - 29)            # births whose age-28 season is N-1 or earlier
    R = R0[R0.season < N].reset_index(drop=True)
    F = T.design(R)
    prep = T.td_prep(B, tour, R.pid.values, N)
    tr = (R.by.values <= T.COHORTS[1])
    bl, bo, ntd, a, mt = T.td_hurdle(R, F, kept, tr, prep, sc, N)
    gc = T.tree_cols(F)
    tree = T.tree_fit(F[gc].values[a], mt[a])
    y_tr = T.fv_rarity(pd.Series(R.pid.values).map(prep['now']).fillna(0).values, sc)
    bl0, bo0 = T.hurdle(F, y_tr, y_tr > 20, kept, tr)
    te = R0[(R0.season == N) & (R0.by >= 1994) & (R0.by <= 1998)].reset_index(drop=True)
    Ft = T.design(te)
    Xa = np.column_stack([np.ones(len(Ft)), Ft[kept].values])
    p0, m0 = T.hpred(Ft, kept, bl0, bo0)
    a_ = (1 - p0) * 20 + p0 * m0
    pb = T.sig(Xa @ bl)
    b_ = (1 - pb) * 20 + pb * (Xa @ bo)
    tr_ = np.clip(tree.predict(Ft[gc].values), 20, 80)
    c_ = np.clip(b_ + T.TREE_W * (tr_ - b_), 20, 80)
    y = T.fv_rarity(te.pk.values, sc)
    recs.append(pd.DataFrame(dict(N=N, pid=te.pid.values, by=te.by.values, y=y, a=a_, b=b_, c=c_, tree=tr_)))
    print(N, 'finished to', N - 29, 'rows', len(R), 'unfinished rows', ntd, 'test', len(te), flush=True)
A = pd.concat(recs, ignore_index=True)


def score(m):
    s = A[m]
    e = {k: (s[k] - s.y) ** 2 for k in 'abc'}
    def tt(x, z):
        d = (e[x] - e[z]).groupby(s.pid).mean()
        t = d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))
        return round(float(t), 2), round(float(stats.t.sf(t, len(d) - 1)), 4)
    top = s.b >= 40
    o = lambda k: float(s.sort_values(k, ascending=False).groupby('N').head(50).y.mean())  # noqa: E731
    return dict(n=int(len(s)), players=int(s.pid.nunique()), mse={k: round(float(e[k].mean()), 3) for k in 'abc'},
                c_vs_b=tt('b', 'c'), b_vs_a=tt('a', 'b'), n40=int(top.sum()),
                mse40={k: round(float(e[k][top].mean()), 2) for k in 'abc'},
                mean40=dict(given_b=round(float(s.b[top].mean()), 2), given_c=round(float(s.c[top].mean()), 2), became=round(float(s.y[top].mean()), 2)),
                top50real={k: round(o(k), 2) for k in 'abc'})


out = {'births1998': score(A.by == 1998), 'births1994_97': score(A.by <= 1997)}
r = out['births1998']
out['holdBack'] = not (r['c_vs_b'][0] >= 2 and r['mse40']['c'] <= r['mse40']['b'])
print(json.dumps(out, indent=1))
json.dump(out, open(os.path.join(HERE, 'tn_tree_td.json'), 'w'), indent=1)
