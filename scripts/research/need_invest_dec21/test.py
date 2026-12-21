# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Positions a team has already paid for, and the low end of the need score (prereg.md).

    python3 scripts/draft_backtest.py; python3 scripts/research/need_invest_dec21/test.py   -> results.json
"""
import collections, csv, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE)
for p in ('mock_logic_dec21', 'mocks_dec07'): sys.path.insert(0, os.path.join(RES, p))
import importlib.util as IU
import pick as P
K, R7 = P.K, P.R7
_s = IU.spec_from_file_location('fa', os.path.join(RES, 'fa_invest_dec17', 'test.py')); FA = IU.module_from_spec(_s); _s.loader.exec_module(FA)
TERMS = ['inv', 'inv2', 'set', 'settop', 'locked']; REACH = 1.45

INV = collections.defaultdict(float)
for y, t, g, s in FA.fa_deals(): INV[(y, t, g)] += s / K.STARTERS[g]
for r in csv.DictReader(open(K.get('draft_picks.csv'))):
    g = K.NG.get(r['position'])
    if g in K.STARTERS and int(r['round']) <= 3: INV[(int(r['season']), K.tf(r['team']), g)] += max(.15, 1 - .13 * math.log(int(r['pick']))) / K.STARTERS[g]


def locked():
    """(draft Y, team, room) -> share of starting spots held by veterans on deals of half the top pay through season Y or later"""
    last = collections.defaultdict(list); out = collections.defaultdict(float)
    for r in K.contracts().itertuples(index=False):
        g = FA.ROOM.get(r.position)
        if g and r.year_signed == r.year_signed and r.year_signed and r.years == r.years and r.team in K.NICK: last[r.gsis_id if isinstance(r.gsis_id, str) else 'n:' + K.norm(r.player)].append((int(r.year_signed), int(r.years), K.NICK[r.team], g, (r.apy_cap_pct or 0) * K.CAP26 / K.TOP_PAY[g], r.draft_year))
    for L in last.values():
        for Y in range(2012, 2028):
            q = [x for x in L if x[0] < Y]
            if not q: continue
            y, n, t, g, s, dy = max(q)
            if s >= .5 and y + n - 1 >= Y and not (dy == dy and dy and int(dy) == y): out[(Y, t, g)] += 1 / K.STARTERS[g]
    return collections.defaultdict(float, {k: min(1, v) for k, v in out.items()})


LOCK = locked()


def feats(Y, t, g, nd, pk):
    st = max(0, .4 - nd) / .4
    return [min(1.5, INV[(Y - 1, t, g)]), min(1.5, INV[(Y - 1, t, g)] + .5 * INV[(Y - 2, t, g)]), st, st * (pk <= 10), LOCK[(Y, t, g)]]


def sets(pf, q, rounds):
    S = []
    for Y in P.YEARS:
        pool = pf(Y)
        if not pool: continue
        s = P.State(Y, pool, q); by = {p['pick']: i for i, p in enumerate(pool) if p['pick']}; taken = set(); need0 = dict(s.need)
        for pk, rd, t in R7.order[Y]:
            if rd > rounds: break
            left = [i for i in range(len(pool)) if i not in taken][:60]; i = by.get(pk)
            if i in left:
                u = s.util(t, rd, pk)[left]; w = 1.5 * math.exp(-(pk - 1) / 4) * np.array([float(s.g[j] == 'QB' and s.nd.get((t, 'QB'), .5) >= .6) for j in left])
                u -= np.maximum(0, REACH * np.maximum(0, s.lx[left] - math.log(pk)) - w)
                S.append((Y, rd, np.column_stack([u, [feats(Y, t, s.nk[j], need0.get((t, s.nk[j]), .5), pk) for j in left]]), left.index(i)))
            if i is not None: taken.add(i); s.take(t, rd, pk, s.nk[i])
    return S


def lodo(S, j):
    g, grp, bs = [], [], []
    for Y in sorted({s[0] for s in S}):
        tr = [s for s in S if s[0] != Y]; te = [s for s in S if s[0] == Y]; c = lambda L, k: [(x[:, k], i) for _, _, x, i in L]
        b1 = K.clogit(c(tr, [0, 1 + j]), 2, ridge=.5); g += list(K.cll(c(te, [0, 1 + j]), b1) - K.cll(c(te, [0]), K.clogit(c(tr, [0]), 1))); grp += [Y] * len(te); bs.append(b1[1] / b1[0])
    d = K.paired(g, grp); d.pop('perDraft'); d.update(term=TERMS[j], ln=round(float(np.mean(bs)), 3), folds=[round(float(b), 2) for b in bs], chosen=round(sum(float(x[i, 1 + j]) for _, _, x, i in S), 1), p=K.pnorm(d['tDraft'] or 0))
    return d


def descriptive(cut=.3):
    dp = collections.defaultdict(list); out = {}
    for r in csv.DictReader(open(K.get('draft_picks.csv'))):
        if 2012 <= int(r['season']) <= 2026 and r['round'] == '1' and K.NG.get(r['position']) in K.STARTERS: dp[int(r['season'])].append((int(r['pick']), K.tf(r['team']), K.NG[r['position']], r['pfr_player_name']))
    for lab, top in (('1-5', 5), ('1-10', 10), ('round 1', 32)):
        mix = collections.Counter(g for y in dp for pk, _, g, _ in dp[y] if pk <= top); N = sum(mix.values()); o = e = v = 0; ca = []
        for y in dp:
            for pk, t, g, nm in dp[y]:
                if pk > top: continue
                hot = {h for h in K.STARTERS if INV[(y - 1, t, h)] >= cut}; p = sum(mix[h] for h in hot) / N; e += p; v += p * (1 - p)
                if g in hot: o += 1; ca.append(f'{y} {t} #{pk} {nm} {g}')
        out[lab] = dict(picks=N, obs=o, exp=round(e, 1), ratio=round(o / e, 2), z=round((o - e) / math.sqrt(v), 2), cases=ca)
    return out


if __name__ == '__main__':
    out = {'_readme': 'prereg.md: what a team already spent at a position, and rooms the need score calls filled, past the live mock utility', 'ten2027': {g: [round(x, 2) for x in feats(2027, 'TEN', g, 1, 3)] for g in ('CB', 'S', 'EDGE', 'WR')}}
    print(out['ten2027'])
    F = sets(P.pool_final, .94, 3); Wn = sets(P.pool_winter, 1.13, 3)
    for lab, S in (('final r1-3', F), ('final r1', [s for s in F if s[1] == 1]), ('winter r1-3', Wn), ('winter r1', [s for s in Wn if s[1] == 1])):
        T = [lodo(S, j) for j in range(len(TERMS))]; K.holm(T); out[lab] = dict(n=len(S), tests=T)
        for d in T: print(lab, len(S), d['term'], 'gain', d['gain'], 't', d['tDraft'], f"{d['won']}/{d['of']}", 'ln', d['ln'], d['folds'], 'chosen', d['chosen'], 'holm', d['holm'])
    out['descriptive'] = descriptive()
    for k, d in out['descriptive'].items(): print(k, d if k != 'round 1' else {a: b for a, b in d.items() if a != 'cases'})
    json.dump(out, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
