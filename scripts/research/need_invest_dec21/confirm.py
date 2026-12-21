# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""`set` (a room the need score calls filled) on drafts the first test did not use (prereg.md, addendum).

    python3 scripts/research/need_invest_dec21/confirm.py   (after test.py) -> confirm.json
"""
import collections, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test as T
P, K, R7 = T.P, T.K, T.R7
YS = list(range(2013, 2020)) + [2026]; POS = ['QB', 'RB', 'WR', 'TE', 'OT', 'G', 'C', 'EDGE', 'DL', 'LB', 'CB', 'S']
for y in YS:
    R7.get(f'roster_{y - 1}.csv', R7.NV + f'rosters/roster_{y - 1}.csv'); R7.ROOMS[y] = R7.rooms(y)
D = collections.defaultdict(list)
for r in R7.dp:
    y, g = int(r['season']), {'T': 'OT', 'OT': 'OT', 'G': 'G', 'OG': 'G', 'C': 'C', 'OL': 'G'}.get(r['position']) or R7.NG.get(r['position'])
    if y in YS and int(r['round']) <= 3 and g in POS: D[y].append((int(r['pick']), int(r['round']), R7.tf(r['team']), g))


def sets():
    S = []
    for y in YS:
        raw, rk, _ = R7.need_table(y); nd = {k: min(1, (raw[k] + rk[k]) / 2) for k in raw}; n0 = dict(nd); got = collections.Counter()
        for pk, rd, t in [x[:3] for x in sorted(D[y])]:
            g0 = next(x[3] for x in D[y] if x[0] == pk); X = []
            for g in POS:
                c = sum(1 for yy in YS if yy != y for x in D[yy] if x[1] == rd and x[3] == g); G = P.GRP(g); n = nd.get((t, g), .5)
                X.append([math.log((c + .5) / len(YS)), n, float(G in P.recent[(y - 1, t)]['g']), float(G in P.recent[(y - 2, t)]['g']), got[(t, G)], max(0, .4 - n0.get((t, g), .5)) / .4])
            S.append((y, np.array(X), POS.index(g0))); got[(t, P.GRP(g0))] += 1
            if (t, g0) in nd: nd[(t, g0)] *= 1 - max(.15, 1 - .13 * math.log(pk)) / R7.STARTERS[g0]
    return S


S = sets(); g, grp, b = [], [], []
for y in YS:
    tr = [(x, c) for yy, x, c in S if yy != y]; te = [(x, c) for yy, x, c in S if yy == y]; cut = lambda L: [(x[:, :5], c) for x, c in L]
    b1 = K.clogit(tr, 6, ridge=.5); g += list(K.cll(te, b1) - K.cll(cut(te), K.clogit(cut(tr), 5, ridge=.5))); grp += [y] * len(te); b.append(b1)
d = K.paired(g, grp); b = np.mean(b, 0); q = np.concatenate([x[:, 5] > 0 for _, x, _ in S]); share = [np.mean([x[c, 5] > 0 for _, x, c in S]), q.mean()]
d.update(coef=dict(zip(['mix', 'need', 'r1Lag1', 'r1Lag2', 'dup', 'set'], [round(float(v), 3) for v in b])), picksAtSet=round(float(share[0]), 3), roomsSet=round(float(share[1]), 3)); print(d)
json.dump({'_readme': 'prereg.md addendum: set past the need score on 2013-19 and 2026, rounds 1-3, positions only', 'set': d}, open(os.path.join(HERE, 'confirm.json'), 'w'), indent=1)
