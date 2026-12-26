# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md addendum: the weights, the stale list and the replay.   python3 scripts/research/ext_needs_dec26/ship.py -> ship.json"""
import collections, json, math, os, sys
import numpy as np
import test as T
P, K, R7, X, State, YEARS, HERE = T.P, T.K, T.R7, T.X, T.State, T.YEARS, T.HERE
for y in YEARS: T.ROOMS0[y] = R7.ROOMS[y] = T.rooms2(y, cut=True)      # the bug fix is in from here on
R3 = collections.defaultdict(set)
for r in R7.dp:
    if int(r['round']) <= 3: R3[(int(r['season']), R7.tf(r['team']))].add({'T': 'OT', 'OT': 'OT', 'G': 'G', 'OG': 'G', 'C': 'C', 'OL': 'G'}.get(r['position']) or R7.NG.get(r['position']))
OLD = {y: {t: {g: v for g, v in T.GOALS[y - 1].get(t, {}).items() if g not in R3[(y - 1, t)]} for t in T.GOALS[y - 1]} for y in YEARS}


def pub(Y, t):
    a, b = T.GOALS[Y].get(t), T.GR.get(Y, {}).get(t)
    if a is None and b is None: return {}
    return {g: float(np.mean([s.get(g, 0) for s in (a, b) if s is not None])) for g in R7.STARTERS}


PUB = {Y: {t: pub(Y, t) for t in K.TEAMS} for Y in YEARS}


def sets():
    S = []
    for Y in YEARS:
        s = State(Y, P.pool_final(Y), .94); by = {p['pick']: i for i, p in enumerate(s.P) if p['pick']}; taken = set(); used = collections.Counter(); nm = [X.norm(p['name']) for p in s.P]
        for pk, rd, t in R7.order[Y]:
            if rd > 3: break
            left = [i for i in range(len(s.P)) if i not in taken][:60]; i = by.get(pk)
            if i in left:
                gap = np.maximum(0, s.lx[left] - math.log(pk)); n = np.array([s.nd.get((t, s.nk[j]), .5) for j in left]); f = lambda D: np.array([0. if used[(t, s.nk[j])] else D[Y].get(t, {}).get(s.nk[j], 0) for j in left])
                S.append(dict(y=Y, rd=rd, c=left.index(i), X=np.column_stack([s.util(t, rd, pk)[left] - 1.45 * gap - .45 * n, n, f(PUB), f(OLD), [float(T.MOCK[Y].get(nm[j]) == t) for j in left], s.util(t, rd, pk)[left] - 1.45 * gap])))
            if i is not None: taken.add(i); used[(t, s.nk[i])] += 1; s.take(t, rd, pk, s.nk[i])
    return S


def replay(Y, wn, wp, wm, src=PUB, qt=.94):
    s = State(Y, P.pool_final(Y), qt); n = len(s.P); gone = np.zeros(n, bool); used = set(); at = {}; nm = [X.norm(p['name']) for p in s.P]; M = {t: np.array([float(T.MOCK[Y].get(q) == t) for q in nm]) for t in K.TEAMS}
    for pk, rd, t in R7.order[Y]:
        if rd > 3: break
        nd = np.array([s.nd.get((t, g), .5) for g in s.nk]); pb = np.array([0. if (t, g) in used else src[Y].get(t, {}).get(g, 0) for g in s.nk])
        u = s.util(t, rd, pk) + (wn - .45) * nd + wp * pb + wm * M[t] - 1.45 * np.maximum(0, s.lx - math.log(pk)); u[gone] = -1e9; i = int(np.argmax(u)); gone[i] = True; at[i] = (pk, rd, t); used.add((t, s.nk[i])); s.take(t, rd, pk, s.nk[i])
    held_ = {pk: t for pk, rd, t in R7.order[Y]}; A = [(p['pick'], at.get(i)) for i, p in enumerate(s.P)]
    real3 = collections.Counter((t, 'OL' if g in ('OT', 'G', 'C') else g) for pk, rd, t, g in R7.real[Y] if rd <= 3); sim3 = collections.Counter((t, s.P[i]['g']) for i, (pk, rd, t) in at.items())
    return dict(r1=sum(1 for a, b in A if b and b[1] == 1 and a and a <= 32), team1=sum(1 for a, b in A if b and b[1] == 1 and a and a <= 32 and held_[a] == b[2]), team3=sum(1 for a, b in A if b and a and a <= 105 and held_[a] == b[2]), teamPos3=sum((real3 & sim3).values()) / sum(real3.values()))


if __name__ == '__main__':
    S = sets(); out = {'_readme': 'prereg.md addendum. Columns: in-house need, published need, last April\'s list, the site\'s final mock.'}
    for k, c, b in (('joint', (0, 1, 2), (0, 1)), ('pub_on_live', (5, 2), (5,)), ('need_past_pub', (0, 1, 2), (0, 2)), ('pub_only_vs_live', (0, 2), (5,)), ('all', (0, 1, 2, 4), (0, 1, 2)), ('old_on_live', (5, 3), (5,)), ('old_past_need', (0, 1, 3), (0, 1))):
        d = T.held(S, c, b); out[k] = d; T_ = {a: d[a] for a in ('gain', 'tDraft', 'won', 'w')}; print(k, T_, d['foldW'])
    G0 = T.GOALS; G1 = {y: {t: {g: v for g, v in G0[y - 1][t].items() if g not in R3[(y - 1, t)]} for t in G0[y - 1]} for y in G0 if y - 1 in G0}
    T.GOALS = G1; w = T.wide(); T.GOALS = G0
    for k, d in w.items(): out['old_wide_' + k] = d; print('old wide', k, {a: d[a] for a in ('gain', 'tDraft', 'won', 'of', 'w')})
    R = {}
    for lab, a in (('live', (.45, 0, 0)), ('pub.4', (.45, .4, 0)), ('pub.8', (.45, .8, 0)), ('pub1.2', (.45, 1.2, 0)), ('pub1.2 need0', (0, 1.2, 0)), ('pub1.1+mock1.2', (.45, 1.1, 1.2)), ('old.3', (.45, .3, 0, OLD)), ('old.6', (.45, .6, 0, OLD))):
        R[lab] = {Y: replay(Y, *a) for Y in YEARS}; m = {}
        for k in ('r1', 'team1', 'team3', 'teamPos3'):
            v = np.array([R[lab][Y][k] for Y in YEARS], float); z = v - np.array([R['live'][Y][k] for Y in YEARS], float); m[k] = (round(float(v.mean()), 3), round(float(z.mean() / (z.std(ddof=1) / math.sqrt(len(z)))), 2) if z.std() else 0, int((z > 0).sum()))
        print(lab, m); out['replay_' + lab] = m
    json.dump(out, open(os.path.join(HERE, 'ship.json'), 'w'), indent=1)
