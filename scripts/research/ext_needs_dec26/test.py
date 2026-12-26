# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The registered tests (prereg.md): published needs, expert mocks, the room code, on the picks of rounds 1-3.

    python3 scripts/research/ext_needs_dec26/test.py   (after scripts/draft_backtest.py) -> results.json"""
import collections, json, math, os, sys, warnings
import numpy as np
warnings.filterwarnings('ignore')
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for p in ('scripts/research/mock_logic_dec21', HERE): sys.path.insert(0, os.path.join(ROOT, p))
import pick as P, sources as X
K, R7, State, YEARS = P.K, P.R7, P.State, P.YEARS
ROOMS0 = dict(R7.ROOMS)


def rooms2(Y, cut=False, exp_=False):
    """R7.rooms with the two fixes: cut = no draft capital once he has signed a later contract; exp_ = the expiring cut on a
    rookie deal too (picks 1-32 have an option and are left alone)"""
    import csv
    S = Y - 1; out = collections.defaultdict(lambda: collections.defaultdict(list)); T, PAY, n_ = R7.TOP_PAY, R7.CAP26, R7.norm
    for r in csv.DictReader(open(os.path.join(R7.W, f'roster_{S}.csv'))):
        if r['status'] not in ('ACT', 'RES', 'INA'): continue
        dcp = r['depth_chart_position'] or r['position']; g = R7.DC.get(dcp)
        if dcp == 'OLB' or (not g and r['position'] == 'LB'): g = 'EDGE' if float(r['weight'] or 0) >= 243 else 'LB'
        if not g: continue
        bd = r['birth_date'] or ''; age = S - int(bd[:4]) + .5 if bd[:4].isdigit() else 27
        ex = int(r['years_exp'] or 0); dn = int(r['draft_number']) if (r['draft_number'] or '').isdigit() else None; ry = int(r['rookie_year']) if (r['rookie_year'] or '').isdigit() else None
        rookie = ex <= 3 and ry is not None and S - ry <= 3; allc = [d for d in R7.cbyname.get(n_(r['full_name']), []) if d[0] <= S]
        if cut and rookie and any(d[0] > ry for d in allc): rookie = False
        dq = (max(.15, 1 - .13 * math.log(dn)) if dn else .05) if rookie else 0
        deals = [d for d in allc if S < d[0] + d[1]]; left, pay = None, 0
        if deals: d = max(deals); left = d[0] + d[1] - 1 - S; pay = d[2] * PAY
        q = max(dq, min(1, pay / T[g]))
        if g not in R7.SPEC:
            if age >= (35 if g == 'QB' else 30): q *= .7
            if age >= (38 if g == 'QB' else 32): q *= .6
        elif age >= 38: q *= .7
        if left is not None and left <= 0 and ex >= 5: q *= .6
        elif exp_ and rookie and S - ry == 3 and dn and dn > 32: q *= .6
        if g == 'QB' and pay >= .7 * T['QB'] and (left or 0) >= 2 and age < 35: q = max(q, .9)
        if g == 'QB' and rookie and dn and dn <= 32 and S - ry <= 1: q = max(q, .85)
        out[R7.tf(r['team'])][g].append(q)
    return out


GOALS = {y: {t: X.wf_score(v) for t, v in X.goals(y).items()} for y in range(2013, 2027) if y != 2014}
MOCK = {y: X.mock(y) for y in YEARS}; GR = {y: X.grades(y)[0] for y in (2022, 2024, 2025)}


def sets(variant=None):
    """per pick: live utility with the reach term, then the feature columns"""
    S = []
    for Y in YEARS:
        R7.ROOMS[Y] = ROOMS0[Y] if not variant else rooms2(Y, **variant)
        s = State(Y, P.pool_final(Y), .94); by = {p['pick']: i for i, p in enumerate(s.P) if p['pick']}; taken = set(); used = collections.Counter()
        nm = [X.norm(p['name']) for p in s.P]
        for pk, rd, t in R7.order[Y]:
            if rd > 3: break
            left = [i for i in range(len(s.P)) if i not in taken][:60]; i = by.get(pk)
            if i in left:
                gap = np.maximum(0, s.lx[left] - math.log(pk)); n = np.array([s.nd.get((t, s.nk[j]), .5) for j in left])
                w = np.array([0. if used[(t, s.nk[j])] else GOALS[Y].get(t, {}).get(s.nk[j], 0) for j in left]); d = GR.get(Y, {}).get(t)
                dt = np.array([0. if used[(t, s.nk[j])] else d.get(s.nk[j], 0) for j in left]) if d else np.full(len(left), np.nan)
                S.append(dict(y=Y, rd=rd, pk=pk, c=left.index(i), X=np.column_stack([s.util(t, rd, pk)[left] - 1.45 * gap, w, n * gap, [float(MOCK[Y].get(nm[j]) == t) for j in left], dt])))
            if i is not None: taken.add(i); used[(t, s.nk[i])] += 1; s.take(t, rd, pk, s.nk[i])
    for Y in YEARS: R7.ROOMS[Y] = ROOMS0[Y]
    return S


def held(S, cols, base=(0,), S0=None):
    """leave one draft out: `cols` on S against `base` on S0"""
    S0 = S0 or S; g, grp, cs = [], [], []; cut = lambda L, c: [(x['X'][:, list(c)], x['c']) for x in L]; ys = sorted({x['y'] for x in S})
    for Y in ys:
        tr = lambda Z: [x for x in Z if x['y'] != Y]; te = lambda Z: [x for x in Z if x['y'] == Y]
        b1 = K.clogit(cut(tr(S), cols), len(cols), ridge=.5 if len(cols) > 1 else 1e-3); b0 = K.clogit(cut(tr(S0), base), len(base), ridge=.5 if len(base) > 1 else 1e-3)
        g += list(K.cll(cut(te(S), cols), b1) - K.cll(cut(te(S0), base), b0)); grp += [Y] * len(te(S)); cs.append(b1 / b1[0])
    d = K.paired(g, grp); d['w'] = [round(float(v), 3) for v in np.mean(cs, 0)[1:]]; d['foldW'] = [[round(float(v), 2) for v in c[1:]] for c in cs]; d['p'] = K.pnorm(d['tDraft'] or 0); return d


def wide():
    """the second read: 2013-26 less 2014, twelve positions"""
    YS = sorted(GOALS); POS = ['QB', 'RB', 'WR', 'TE', 'OT', 'G', 'C', 'EDGE', 'DL', 'LB', 'CB', 'S']; D = collections.defaultdict(list); saved = dict(R7.ROOMS)
    MAP = {'T': 'OT', 'OT': 'OT', 'G': 'G', 'OG': 'G', 'C': 'C', 'OL': 'G'}
    for r in R7.dp:
        y, g = int(r['season']), MAP.get(r['position']) or R7.NG.get(r['position'])
        if y in YS and int(r['round']) <= 3 and g in POS: D[y].append((int(r['pick']), int(r['round']), R7.tf(r['team']), g))
    S = []
    for y in YS:
        R7.get(f'roster_{y - 1}.csv', R7.NV + f'rosters/roster_{y - 1}.csv'); R7.ROOMS[y] = R7.rooms(y); raw, rk, _ = R7.need_table(y); nd = {k: min(1, (raw[k] + rk[k]) / 2) for k in raw}; got = collections.Counter()
        for pk, rd, t, g0 in sorted(D[y]):
            M = []
            for g in POS:
                c = sum(1 for yy in YS if yy != y for x in D[yy] if x[1] == rd and x[3] == g); M.append([math.log((c + .5) / len(YS)), nd.get((t, g), .5), got[(t, g)], 0. if got[(t, g)] else GOALS[y].get(t, {}).get(g, 0)])
            S.append(dict(y=y, rd=rd, X=np.array(M, float), c=POS.index(g0))); got[(t, g0)] += 1
    R7.ROOMS.clear(); R7.ROOMS.update(saved)
    return {k: held([s for s in S if f(s['rd'])], (0, 1, 2, 3), (0, 1, 2)) for k, f in (('r1_3', lambda r: True), ('r1', lambda r: r == 1), ('r2_3', lambda r: r > 1))}


if __name__ == '__main__':
    S = sets(); T = []
    for n, c in (('wf', 1), ('needreach', 2), ('mock', 3)): T.append(dict(test=n, **held(S, (0, c))))
    for n, v in (('cut', dict(cut=True)), ('exp', dict(exp_=True))): T.append(dict(test=n, **held(sets(v), (0,), S0=S)))
    K.holm(T)
    show = lambda k, d: print(k, {a: d[a] for a in ('gain', 'tDraft', 'won', 'of', 'n', 'w', 'pAdj') if a in d}, list(d['perDraft'].values()))
    for d in T: d['pass'] = bool(d['holm'] and d['tDraft'] >= 2 and d['won'] >= 4); show(d['test'], d)
    more = {'wf_r1': held([x for x in S if x['rd'] == 1], (0, 1)), 'mock_r1': held([x for x in S if x['rd'] == 1], (0, 3)), 'mock_r23': held([x for x in S if x['rd'] > 1], (0, 3)), 'wf_past_mock': held(S, (0, 1, 3), (0, 3)), 'mock_past_wf': held(S, (0, 1, 3), (0, 1))}
    G = [x for x in S if not np.isnan(x['X'][:, 4]).any()]
    for n, L in (('dt_all', G), ('dt_dated', [x for x in G if x['y'] > 2022])):
        more[n] = held(L, (0, 4)); more[n + '_wf'] = held(L, (0, 1)); more[n + '_past_wf'] = held(L, (0, 1, 4), (0, 1))
    for k, d in more.items(): show(k, d)
    W = wide()
    for k, d in W.items(): show('wide ' + k, d)
    json.dump({'_readme': 'prereg.md: gain = held-out log likelihood a pick over the live utility with the reach term; w in the mock\'s log-pick units', 'n': len(S), 'tests': T, 'more': more, 'wide': W}, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
