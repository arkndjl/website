# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""A running back for a team that already has its back (prereg.md).

    python3 scripts/draft_backtest.py; python3 scripts/research/rb_room_dec21/test.py   -> results.json
"""
import collections, csv, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE)
for p in ('mock_logic_dec21', 'mocks_dec07'): sys.path.insert(0, os.path.join(RES, p))
import pick as P
K, R7 = P.K, P.R7
YS = list(range(2013, 2027)); POS = ['QB', 'RB', 'WR', 'TE', 'OT', 'G', 'C', 'EDGE', 'DL', 'LB', 'CB', 'S']; ONE = ('RB', 'TE', 'C')
TERMS = ['rbset', 'rblead', 'rb2', 'oneset']; LEAD = .7
for y in YS:
    if y not in R7.ROOMS: R7.get(f'roster_{y - 1}.csv', R7.NV + f'rosters/roster_{y - 1}.csv'); R7.ROOMS[y] = R7.rooms(y)
D = collections.defaultdict(list); NAME = {}
for r in R7.dp:
    y, g = int(r['season']), {'T': 'OT', 'OT': 'OT', 'G': 'G', 'OG': 'G', 'C': 'C', 'OL': 'G'}.get(r['position']) or R7.NG.get(r['position'])
    if y in YS and int(r['round']) <= 3 and g in POS: D[y].append((int(r['pick']), int(r['round']), R7.tf(r['team']), g)); NAME[(y, int(r['pick']))] = r['pfr_player_name']


def backs(y, t):
    q = sorted(R7.ROOMS[y][t].get('RB', []), reverse=True) + [0, 0]
    return q[0], q[1]


def terms(y, t, g, n):
    st = max(0, .4 - n) / .4; a, b = backs(y, t); rb = g == 'RB'
    return [st * rb, float(rb and a >= LEAD), b * rb, st * (g in ONE)]


def sets():
    S = []
    for y in YS:
        raw, rk, _ = R7.need_table(y); nd = {k: min(1, (raw[k] + rk[k]) / 2) for k in raw}; n0 = dict(nd); got = collections.Counter()
        for pk, rd, t, g0 in sorted(D[y]):
            X = []
            for g in POS:
                c = sum(1 for yy in YS if yy != y for x in D[yy] if x[1] == rd and x[3] == g); G = P.GRP(g)
                X.append([math.log((c + .5) / len(YS)), nd.get((t, g), .5), float(G in P.recent[(y - 1, t)]['g']), float(G in P.recent[(y - 2, t)]['g']), got[(t, G)]] + terms(y, t, g, n0.get((t, g), .5)))
            S.append((y, rd, np.array(X), POS.index(g0))); got[(t, P.GRP(g0))] += 1
            if (t, g0) in nd: nd[(t, g0)] *= 1 - max(.15, 1 - .13 * math.log(pk)) / R7.STARTERS[g0]
    return S


def lodo(S, base, j, lab):
    g, grp, bs = [], [], []; cols = base + [j]; c = lambda L, k: [(x[:, k], i) for _, _, x, i in L]
    for y in sorted({s[0] for s in S}):
        tr = [s for s in S if s[0] != y]; te = [s for s in S if s[0] == y]; b1 = K.clogit(c(tr, cols), len(cols), ridge=.5)
        g += list(K.cll(c(te, cols), b1) - K.cll(c(te, base), K.clogit(c(tr, base), len(base), ridge=.5))); grp += [y] * len(te); bs.append(b1)
    d = K.paired(g, grp); b = np.mean(bs, 0); d.update(term=lab, coef=round(float(b[-1]), 3), folds=[round(float(x[-1]), 2) for x in bs], p=K.pnorm(d['tDraft'] or 0))
    return d, b


def count():
    out = {}
    for lab, top in (('round 1', 1), ('rounds 1-2', 2), ('rounds 1-3', 3)):
        n = o = 0; e = v = 0; ca = []
        for y in YS:
            L = [x for x in D[y] if x[1] <= top]; hot = [x for x in L if backs(y, x[2])[0] >= LEAD]; rb = [x for x in L if x[3] == 'RB']; s = len(hot) / len(L)
            n += len(rb); e += len(rb) * s; v += len(rb) * s * (1 - s)
            for x in rb:
                if backs(y, x[2])[0] >= LEAD: o += 1; ca.append(f'{y} {x[2]} #{x[0]} {NAME[(y, x[0])]}')
        out[lab] = dict(backs=n, atLead=o, exp=round(e, 1), z=round((o - e) / math.sqrt(v), 2), cases=ca)
    return out


def live():
    """each term beside the live utility on the 2020-25 final boards, rounds 1-3: its size in log-pick units"""
    S = []
    for Y in P.YEARS:
        pool = P.pool_final(Y)
        if not pool: continue
        s = P.State(Y, pool, .94); by = {p['pick']: i for i, p in enumerate(pool) if p['pick']}; taken = set(); n0 = dict(s.need)
        for pk, rd, t in R7.order[Y]:
            if rd > 3: break
            left = [i for i in range(len(pool)) if i not in taken][:60]; i = by.get(pk)
            if i in left:
                u = s.util(t, rd, pk)[left]; w = 1.5 * math.exp(-(pk - 1) / 4) * np.array([float(s.g[j] == 'QB' and s.nd.get((t, 'QB'), .5) >= .6) for j in left])
                u -= np.maximum(0, 1.45 * np.maximum(0, s.lx[left] - math.log(pk)) - w)
                S.append((Y, rd, np.column_stack([u, [terms(Y, t, s.nk[j], n0.get((t, s.nk[j]), .5)) for j in left]]), left.index(i)))
            if i is not None: taken.add(i); s.take(t, rd, pk, s.nk[i])
    out = []
    for j, lab in enumerate(TERMS):
        d, b = lodo(S, [0], 1 + j, lab); d['ln'] = round(float(b[1] / b[0]), 3); out.append(d)
    return dict(n=len(S), tests=out)


if __name__ == '__main__':
    out = {'_readme': 'prereg.md: a running back drafted by a team that already has its back', 'count': count()}
    for k, d in out['count'].items(): print(k, d)
    S = sets(); T = [lodo(S, [0, 1, 2, 3, 4], 5 + j, lab)[0] for j, lab in enumerate(TERMS)]; K.holm(T); out['positions'] = dict(n=len(S), tests=T); out['live'] = live()
    for k in ('positions', 'live'):
        for d in out[k]['tests']: print(k, out[k]['n'], {a: d.get(a) for a in ('term', 'gain', 'tDraft', 'won', 'of', 'coef', 'ln', 'pAdj', 'holm', 'folds')})
    json.dump(out, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
