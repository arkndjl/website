#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NFL pXP/60 round 2 (Nov 28 2026, the cross-sport pass of the NHL pWAR round 2, scripts/research/pwar_nov28/nhl.py).
Rows, target and folds as scripts/nfl_rate_research.py (2016-24 -> next season's rXP/60, 100+ snaps next season, weighted by
next season's snaps, one target season out, K picked inside the training seasons). Base = the shipped form marcelM
(Marcel 1 / .7 / .5, K per group, prior = sub-position mean moved by draft slot or cap share). Candidates on top:
    MA    + an age hinge at 27 per group, fit on the training seasons' marcelM residuals (aging by position)
    MP    + the snap-share prior slope per group (role: the snaps a team gives him)
    MAs   + an age hinge per sub-position (OT, IOL, EDGE, DT, CB, NCB, S ... ) instead of per group
Gate: paired t <= -2 against marcelM (player-seasons, snap weighted), 7+ of 9 seasons won.
python3 scripts/research/pwar_nov28/nfl_rate.py -> research/pwar_round2.json 'nfl_rate' (needs rate_rows_<y>.json in the cache)"""
import json, math, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nfl_rate_research as NR
import nfl_rate as R


def age_fit(D, ys, base, key):
    out = {}
    X, Y, W, G = defaultdict(list), defaultdict(list), defaultdict(list), set()
    for y, pid, t, sn in NR.pairs(D, ys):
        r = D[y][pid]
        if r.get('age') is None: continue
        k = r[key]
        X[k].append([max(0.0, r['age'] - 27), max(0.0, 27 - r['age'])]); Y[k].append(t - base(y, pid)); W[k].append(sn)
    for k in X:
        if len(Y[k]) < 50: out[k] = (0.0, 0.0); continue
        x, yv, w = np.array(X[k]), np.array(Y[k]), np.sqrt(np.array(W[k], float))
        c, *_ = np.linalg.lstsq(x * w[:, None], yv * w, rcond=None); out[k] = (float(c[0]), float(c[1]))
    return out


def main():
    assert NR.MK.load(), 'market files'
    D = NR.load(); targets = NR.YEARS[:-1]
    E = {f: [] for f in ('M', 'MA', 'MP', 'MAs')}; by = {f: {} for f in E}
    for ty in targets:
        tr = [y for y in targets if y != ty]
        m, b, xb = NR.means(D, tr); mq = NR.mslopes(D, tr, m)
        K = NR.fit_k(D, tr, 'marcelM', m, b, xb, mq=mq)
        base = lambda y, pid: NR.pred(D, y, pid, 'marcelM', K, m, b, xb, mq=mq)
        def mp(y, pid, K=K):
            r = D[y][pid]; g = r['grp']
            return base(y, pid) + b.get(g, 0.0) * (r['shr'] - xb.get(g, 0.0)) * K[g] / (K[g] + sum(w * (D.get(y - i, {}).get(pid) or {}).get('sn', 0) for i, w in enumerate(R.MARCEL)))
        ag = age_fit(D, tr, base, 'grp'); ags = age_fit(D, tr, base, 'sub')
        hinge = lambda c, a: c[0] * max(0.0, a - 27) + c[1] * max(0.0, 27 - a)
        F = {'M': base,
             'MA': lambda y, pid: base(y, pid) + (hinge(ag.get(D[y][pid]['grp'], (0, 0)), D[y][pid]['age']) if D[y][pid].get('age') is not None else 0.0),
             'MAs': lambda y, pid: base(y, pid) + (hinge(ags.get(D[y][pid]['sub'], (0, 0)), D[y][pid]['age']) if D[y][pid].get('age') is not None else 0.0),
             'MP': mp}
        for f, fn in F.items():
            s = w = 0.0
            for y, pid, t, sn in NR.pairs(D, [ty]):
                e = fn(y, pid) - t; E[f].append((sn, e * e)); s += sn * e * e; w += sn
            by[f][ty] = s / w
        print(ty, {f: round(by[f][ty], 4) for f in E}, flush=True)
    out = {}
    for f in E:
        d = [(a[0], a[1] - c[1]) for a, c in zip(E[f], E['M'])]
        W = sum(x for x, _ in d); mu = sum(x * v for x, v in d) / W
        var = sum(x * (v - mu) ** 2 for x, v in d) / W; neff = W ** 2 / sum(x * x for x, _ in d)
        out[f] = {'wmse': round(sum(a * c for a, c in E[f]) / sum(a for a, _ in E[f]), 4),
                  't': round(mu / math.sqrt(var / neff), 2) if var > 0 else 0.0, 'won': sum(by[f][y] < by['M'][y] for y in targets)}
        out[f]['pass'] = bool(f != 'M' and out[f]['t'] <= -2 and out[f]['won'] >= 7)
    print(out)
    fn = os.path.join(ROOT, 'research', 'pwar_round2.json'); A = json.load(open(fn)) if os.path.exists(fn) else {}
    A['nfl_rate'] = out; json.dump(A, open(fn, 'w'), indent=1)


if __name__ == '__main__':
    main()
