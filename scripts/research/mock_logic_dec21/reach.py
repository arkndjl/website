# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The passed pick term (`reachcap`): its size, the rounds it holds in, winter boards, and the mock replayed with it.

    python3 scripts/research/mock_logic_dec21/reach.py   -> reach.json
"""
import collections, json, math, os, sys
import numpy as np
from pick import State, pool_final, pool_winter, YEARS, R7, K, HERE
import warnings; warnings.filterwarnings('ignore')


def sets(pf, qt, maxrd=7):
    out = []
    for Y in YEARS:
        P = pf(Y)
        if not P: continue
        s = State(Y, P, qt); by = {p['pick']: i for i, p in enumerate(s.P) if p['pick']}; taken = set()
        for pk, rd, t in R7.order[Y]:
            if rd > maxrd: break
            left = [i for i in range(len(s.P)) if i not in taken][:60 if rd <= 3 else 90]; i = by.get(pk)
            if i in left: out.append(dict(y=Y, rd=rd, X=np.column_stack([s.util(t, rd, pk)[left], np.maximum(0, s.lx[left] - math.log(pk))]), c=left.index(i)))
            if i is not None: taken.add(i); s.take(t, rd, pk, s.nk[i])
    return out


def held(S):
    g, grp, w = [], [], []
    for Y in sorted({x['y'] for x in S}):
        tr = [x for x in S if x['y'] != Y]; te = [x for x in S if x['y'] == Y]
        b0 = K.clogit([(x['X'][:, :1], x['c']) for x in tr], 1); b1 = K.clogit([(x['X'], x['c']) for x in tr], 2, ridge=.5)
        g += list(K.cll([(x['X'], x['c']) for x in te], b1) - K.cll([(x['X'][:, :1], x['c']) for x in te], b0)); grp += [Y] * len(te); w.append(-b1[1] / b1[0])
    b = K.clogit([(x['X'], x['c']) for x in S], 2, ridge=.5); b0 = K.clogit([(x['X'][:, :1], x['c']) for x in S], 1)
    d = K.paired(g, grp); d.update(w=round(float(-b[1] / b[0]), 2), folds=[round(float(x), 2) for x in w], beta=round(float(1 / b[0]), 3), betaBase=round(float(1 / b0[0]), 3)); return d


def replay(pf, qt, w):
    r = {}
    for Y in YEARS:
        P = pf(Y)
        if not P: continue
        s = State(Y, P, qt); gone = np.zeros(len(P), bool); at = {}
        for pk, rd, t in R7.order[Y]:
            u = s.util(t, rd, pk) - w * np.maximum(0, s.lx - math.log(pk)); u[gone] = -1e9; i = int(np.argmax(u)); gone[i] = True; at[i] = (pk, rd, t); s.take(t, rd, pk, s.nk[i])
        held_ = {pk: t for pk, rd, t in R7.order[Y]}; E = [(p['pick'], at.get(i, (290, 9, None))) for i, p in enumerate(P) if p['pick']]
        real3 = collections.Counter((t, 'OL' if g in ('OT', 'G', 'C') else g) for pk, rd, t, g in R7.real[Y] if rd <= 3); sim3 = collections.Counter((t, P[i]['g']) for i, (pk, rd, t) in at.items() if rd <= 3)
        r[Y] = dict(r1=sum(a <= 32 and b[0] <= 32 for a, b in E), r3=sum(a <= 100 and b[0] <= 100 for a, b in E), team=sum(b[2] == held_[a] for a, b in E), team32=sum(b[2] == held_[a] for a, b in E if a <= 32), teamPos3=round(sum((real3 & sim3).values()) / sum(real3.values()), 4),
                    mae32=float(np.mean([abs(a - b[0]) for a, b in E if a <= 32])), mae100=float(np.mean([abs(a - b[0]) for a, b in E if a <= 100])), ln=float(np.mean([abs(math.log(a) - math.log(b[0])) for a, b in E])))
    return r


def main():
    out = {'_readme': 'prereg.md family P, the term that passed: a player ranked after the pick loses w x ln(xPick / pick) on top of his board value.'}
    for lab, pf, qt in (('final', pool_final, .94), ('winter', pool_winter, 1.13)):
        S = sets(pf, qt)
        for rl, f in (('r1', lambda r: r == 1), ('r2_3', lambda r: 2 <= r <= 3), ('r1_3', lambda r: r <= 3), ('r4_7', lambda r: r >= 4), ('all', lambda r: True)):
            d = held([x for x in S if f(x['rd'])]); out[f'{lab}_{rl}'] = d; print(lab, rl, {k: v for k, v in d.items() if k != 'perDraft'})
        R = {w: replay(pf, qt, w) for w in (0, .5, 1, 1.34, 2, 4)}
        for w in R: print(lab, 'w', w, {k: round(float(np.mean([R[w][y][k] for y in R[w]])), 3) for k in R[w][next(iter(R[w]))]})
        out[lab + '_replay'] = R
    json.dump(out, open(os.path.join(HERE, 'reach.json'), 'w'), indent=1)


if __name__ == '__main__': main()
