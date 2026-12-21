# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The QB premium at the top (QB_TOP in cfb_teams.mjs) next to the reach term: both price a quarterback taken over his board
slot, so with the reach term in the premium reads short. Two ways to put it back, round 1, leave one draft out: the premium
refit, or the reach forgiven a team that needs a quarterback, up to c x exp(-(pick - 1) / 4).   python3 qbtop.py -> qbtop.json"""
import json, math, os
import numpy as np
from pick import State, pool_final, pool_winter, YEARS, R7, K, HERE
W = 1.45


def sets(pf):
    out = []
    for Y in YEARS:
        P = pf(Y)
        if not P: continue
        s = State(Y, P, 0); by = {p['pick']: i for i, p in enumerate(s.P) if p['pick']}; taken = set()
        for pk, rd, t in R7.order[Y]:
            if rd > 1: break
            left = [i for i in range(len(s.P)) if i not in taken][:60]; i = by.get(pk)
            qb = float(s.nd.get((t, 'QB'), .5) >= .6) * np.array([float(s.g[j] == 'QB') for j in left]); r = np.maximum(0, s.lx[left] - math.log(pk))
            if i in left: out.append(dict(y=Y, X=np.column_stack([s.util(t, rd, pk)[left], r, qb * math.exp(-(pk - 1) / 4)]), c=left.index(i)))
            if i is not None: taken.add(i); s.take(t, rd, pk, s.nk[i])
    return out


def main():
    out = {'_readme': 'QB premium at the top with the reach term in (w 1.45), round 1. refit = premium q in ln-pick units at pick 1; waive = reach forgiven up to c. gain = log lik a pick held out.'}
    G = {'refit': [0, .94, 1.13, 1.5, 2, 2.5, 3, 3.5, 4, 5, 6, 8], 'waive': [0, .5, 1, 1.5, 2, 2.5, 3, 4, 5, 6]}; ALL = {k: [] for k in ('refit', 'waive', 'plain')}
    def ll(tr, te, w, q, c=0):
        f = lambda S: [((x['X'][:, 0] - np.maximum(0, w * x['X'][:, 1] - c * x['X'][:, 2]) + q * x['X'][:, 2])[:, None], x['c']) for x in S]
        return K.cll(f(te), K.clogit(f(tr), 1))
    for lab, pf, live in (('final', pool_final, .94), ('winter', pool_winter, 1.13)):
        S = sets(pf); arg = {'refit': lambda v: (W, v, 0), 'waive': lambda v: (W, live, v), 'plain': lambda v: (W, live, 0)}; out[lab] = {}
        for k in ('plain', 'refit', 'waive'):
            g, grp, qs = [], [], []
            for Y in sorted({x['y'] for x in S}):
                tr = [x for x in S if x['y'] != Y]; te = [x for x in S if x['y'] == Y]
                v = max(G.get(k, [0]), key=lambda v: float(np.sum(ll(tr, tr, *arg[k](v))))); qs.append(v)
                g += list(ll(tr, te, *arg[k](v)) - ll(tr, te, 0, live)); grp += [Y] * len(te)
            d = K.paired(g, grp); d.update(folds=qs, curve={str(v): round(float(np.mean(ll(S, S, *arg[k](v)))), 4) for v in G.get(k, [0])}); out[lab][k] = d; ALL[k] += [(a, f'{lab} {b}') for a, b in zip(g, grp)]
            print(lab, k, {a: b for a, b in d.items() if a != 'perDraft'})
    for k in ALL: out['both ' + k] = K.paired([a for a, _ in ALL[k]], [b for _, b in ALL[k]]); print('both sets', k, 'against the live form', {a: b for a, b in out['both ' + k].items() if a != 'perDraft'})
    json.dump(out, open(os.path.join(HERE, 'qbtop.json'), 'w'), indent=1)


if __name__ == '__main__': main()
