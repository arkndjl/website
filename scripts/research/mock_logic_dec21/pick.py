# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Families P and D (prereg.md): how a team picks from the board left to it, and the mock as one run against the mock as the
assignment that matches the simulations best.

    python3 scripts/research/mock_logic_dec21/pick.py [P|D]     (after scripts/draft_backtest.py, cfb_draft_pct_backtest.py) -> pick.json, assign.json
"""
import collections, csv, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for p in ('scripts', 'scripts/research/mocks_dec07'): sys.path.insert(0, os.path.join(ROOT, p))
import common as K, names as N, draft_replay7 as R7, cfb_draft_pct_backtest as B
CUR = (0.375, 0.880, 0.0132)
lnx = lambda r: CUR[0] + CUR[1] * math.log(max(1, r)) + CUR[2] * math.log(max(1, r)) ** 2
SPEC = R7.SPEC; YEARS = R7.YEARS; GRP = lambda nk: 'OL' if nk in ('OT', 'G', 'C') else nk
V = {t['school']: (t['location']['latitude'], t['location']['longitude']) for t in json.load(open(os.path.join(ROOT, 'data/cfb_venues.json')))['teamsFbs'] if (t.get('location') or {}).get('latitude')}
_camp = {}


def campus(s):
    if s not in _camp: _camp[s] = V.get(s) or next((v for k, v in V.items() if N.same_team(k, s or '')), None)
    return _camp[s]


recent, fromcol = collections.defaultdict(lambda: collections.defaultdict(set)), collections.defaultdict(set)
for r in R7.dp:
    y, t = int(r['season']), R7.tf(r['team'])
    g = R7.NG.get(r['position'])
    if r['round'] == '1' and g: recent[(y, t)]['g'].add(g)
    fromcol[(y, t)].add(r['college'])


def pool_final(Y):
    return [dict(name=r['name'], rank=r['rank'], lx=lnx(r['rank']), nk=r['nk'], g=GRP(r['nk']), school=(r['school'] or '').strip(), pick=r['pick'] or None)
            for r in sorted([r for r in R7.rows if r['year'] == Y and r['g'] != 'X' and r['grp'] not in SPEC], key=lambda r: r['rank'])]


_pff = None
def pool_winter(Y):
    """PFF's latest board Dec 10 - Feb 28, declared players, on DraftTek's position (the board's own when he is not there)"""
    global _pff
    if _pff is None: _pff = B.pff_boards()
    b = [x for x in _pff if x[0] == Y and f'{Y - 1}-12-10' <= x[2] <= f'{Y}-02-28']
    if not b: return None
    P = sorted([p for p in max(b, key=lambda x: x[2])[3] if p.get('pff_rank')], key=lambda p: p['pff_rank'])
    f = pool_final(Y); m = N.Matcher(f, name='name', team='school', pos=None); out, seen = [], set()
    for p in P:
        r = m.find(p['name'], p.get('college'))[0]
        if r is None or r['name'] in seen: continue
        seen.add(r['name']); out.append(dict(r, rank=p['pff_rank'], lx=lnx(p['pff_rank'])))
    return out + [dict(r, lx=max(r['lx'], lnx(350))) for r in f if r['name'] not in seen][:150]


PREM = {'QB', 'OT', 'EDGE', 'CB', 'WR'}
FE = ['fall', 'reachcap', 'local', 'school', 'needprem', 'needround', 'second']


class State:
    def __init__(s, Y, pool, qtop):
        s.Y, s.P, s.qtop = Y, pool, qtop
        raw, rk, _ = R7.need_table(Y); s.need = {k: min(1.0, (raw[k] + rk[k]) / 2) for k in raw}
        s.pr = R7.per_round(Y); s.lx = np.array([p['lx'] for p in pool]); s.nk = [p['nk'] for p in pool]; s.g = np.array([p['g'] for p in pool])
        s.gs = sorted(set(s.g)); s.gi = {g: s.g == g for g in s.gs}; s.nks = sorted(set(s.nk)); s.ni = {k: np.array([x == k for x in s.nk]) for k in s.nks}
        s.home = [campus(p['school']) for p in pool]; s.reset()

    def reset(s):
        s.nd = dict(s.need); s.tp = collections.Counter(); s.rc = collections.Counter()

    def util(s, t, rd, pk, k=None):
        u = -s.lx.copy()
        q = s.nd.get((t, 'QB'), .5)
        for x in s.nks: u[s.ni[x]] += .45 * s.nd.get((t, x), .5)
        for g in s.gs:
            m = s.gi[g]; d = s.tp[(t, g)] * (1.0 if g == 'QB' else .15)
            cap = max(1, round(s.pr.get((g, rd), 3) * 1.25))
            if s.rc[(g, rd)] >= cap: d += .15 * (s.rc[(g, rd)] - cap + 1)
            if rd <= 3: d += (.25 if g in recent[(s.Y - 1, t)]['g'] else 0) + (.18 if g in recent[(s.Y - 2, t)]['g'] else 0)
            if g == 'QB':
                if q < .6 and rd <= 3: d += .8
                if q >= .6 and not s.tp[(t, 'QB')]: d -= s.qtop * math.exp(-(pk - 1) / 4)
            u[m] -= d
        return u

    def take(s, t, rd, pk, nk):
        g = GRP(nk); s.tp[(t, g)] += 1; s.rc[(g, rd)] += 1
        if (t, nk) in s.nd: s.nd[(t, nk)] *= 1 - max(.15, 1 - .13 * math.log(pk)) / R7.STARTERS[nk]

    def feats(s, t, rd, pk, left):
        lp = math.log(pk); lx = s.lx[left]; n = np.array([s.nd.get((t, s.nk[i]), .5) for i in left]); F = {}
        F['fall'] = np.maximum(0, lp - lx); F['reachcap'] = np.maximum(0, lx - lp)
        h = K.HOME[t]; F['local'] = np.array([float(bool(s.home[i]) and K.miles(h, s.home[i]) <= 150) for i in left])
        cs = {c for y in (1, 2, 3) for c in fromcol[(s.Y - y, t)]}; F['school'] = np.array([float(sch(s.P[i]['school'], cs)) for i in left])
        F['needprem'] = n * np.array([float(s.nk[i] in PREM) for i in left]) * (rd == 1); F['needround'] = (n - .5) * (lp - 3)
        sec = np.zeros(len(left)); last = {}
        for j in range(len(left) - 1, -1, -1):
            g = s.g[left[j]]
            if g in last: sec[j] = min(1.5, lx[last[g]] - lx[j])
            last[g] = j
        F['second'] = np.array([sec[j] if last[s.g[left[j]]] == j else 0 for j in range(len(left))])
        return np.stack([F[f] for f in FE], 1)


_same = {}
def sch(a, cs):
    for c in cs:
        k = (a, c)
        if k not in _same: _same[k] = R7.norm(a) == R7.norm(c) or N.same_team(a, c)
        if _same[k]: return True
    return False


def famP():
    S = []
    for Y in YEARS:
        s = State(Y, pool_final(Y), .94); by = {p['pick']: i for i, p in enumerate(s.P) if p['pick']}; taken = set()
        for pk, rd, t in R7.order[Y]:
            if rd > 3: break
            left = [i for i in range(len(s.P)) if i not in taken][:60]; i = by.get(pk)
            if i in left: S.append(dict(y=Y, rd=rd, X=np.column_stack([s.util(t, rd, pk)[left], s.feats(t, rd, pk, left)]), c=left.index(i)))
            if i is not None: taken.add(i); s.take(t, rd, pk, s.nk[i])
    T = []
    for j, f in enumerate(FE):
        g, grp, cs = [], [], []
        for Y in YEARS:
            tr = [x for x in S if x['y'] != Y]; te = [x for x in S if x['y'] == Y]
            b0 = K.clogit([(x['X'][:, :1], x['c']) for x in tr], 1); b1 = K.clogit([(x['X'][:, [0, 1 + j]], x['c']) for x in tr], 2, ridge=.5)
            g += list(K.cll([(x['X'][:, [0, 1 + j]], x['c']) for x in te], b1) - K.cll([(x['X'][:, :1], x['c']) for x in te], b0)); grp += [Y] * len(te); cs.append(b1[1] / b1[0])
        d = K.paired(g, grp); d.update(test=f, w=round(float(np.mean(cs)), 3), p=K.pnorm(d['tDraft'] or 0)); T.append(d)
    K.holm(T)
    for d in T: d['pass'] = bool(d['holm'] and d['tDraft'] >= 2 and d['won'] > 3); print({k: v for k, v in d.items() if k != 'perDraft'}, list(d['perDraft'].values()))
    json.dump({'_readme': 'prereg.md family P; w in the mock\'s log-pick units', 'n': len(S), 'tests': T}, open(os.path.join(HERE, 'pick.json'), 'w'), indent=1)


def run(s, rng=None, sp=0, beta=.2, rounds=1):
    s.reset(); lx0 = s.lx
    if rng is not None: s.lx = lx0 + sp * rng.standard_normal(len(lx0))
    gone = np.zeros(len(lx0), bool); out = []
    for pk, rd, t in R7.order[s.Y]:
        if rd > rounds: break
        u = s.util(t, rd, pk)
        if rng is not None: u += beta * rng.gumbel(size=len(u))
        u[gone] = -1e9; i = int(np.argmax(u)); gone[i] = True; out.append((pk, t, i)); s.take(t, rd, pk, s.nk[i])
    s.lx = lx0
    return out


def famD(sims=600):
    from scipy.optimize import linear_sum_assignment
    res = []
    for lab, pf, sp, qt in (('final', pool_final, .5, .94), ('winter', pool_winter, math.sqrt(.25 + .72 ** 2 - .56 ** 2), 1.13)):
        for Y in YEARS:
            P = pf(Y)
            if not P: continue
            s = State(Y, P[:250], qt); R1 = [(pk, t) for pk, rd, t in R7.order[Y] if rd == 1]; n = len(s.P)
            one = run(s); rng = np.random.default_rng(Y); W = np.zeros((len(R1), n)); In = np.zeros(n)
            tix = collections.defaultdict(list)
            for j, (pk, t) in enumerate(R1): tix[t].append(j)
            Slot = np.zeros((len(R1), n))
            for _ in range(sims):
                for j, (pk, t, i) in enumerate(run(s, rng, sp)):
                    In[i] += 1; Slot[j, i] += 1
                    for q in tix[t]: W[q, i] += 1
            obj = (W + In[None] + .01 * Slot) / sims; a, b = linear_sum_assignment(-obj); asg = [(R1[j][0], R1[j][1], i) for j, i in zip(a, b)]
            cons = [(pk, t, i) for (pk, t), i in zip(R1, range(n))]
            held = {pk: t for pk, t in R1}
            def score(M):
                r1 = sum(1 for pk, t, i in M if s.P[i]['pick'] and s.P[i]['pick'] <= len(R1)); tm = sum(1 for pk, t, i in M if held.get(s.P[i]['pick'] or 0) == t)
                return dict(r1=r1, team=tm, slot=sum(1 for pk, t, i in M if s.P[i]['pick'] == pk), tot=r1 + tm,
                            ln=float(np.mean([abs(math.log(pk) - math.log(s.P[i]['pick'] or 290)) for pk, t, i in M])))
            r = dict(set=lab, y=Y, one=score(one), assign=score(asg), board=score(cons)); res.append(r); print(lab, Y, {k: list(np.round(list(r[k].values()), 2)) for k in ('one', 'assign', 'board')})
    out = {'_readme': 'prereg.md family D: first-round mock against the real one. r1 = named players who went in round 1, team = players at their team, tot = both (the Huddle Report scoring).', 'rows': res}
    for k in ('tot', 'r1', 'team', 'slot', 'ln'):
        for lab in ('final', 'winter', None):
            d = np.array([r['assign'][k] - r['one'][k] for r in res if lab in (None, r['set'])], float)
            out[f'{k}_{lab or "both"}'] = dict(one=round(float(np.mean([r['one'][k] for r in res if lab in (None, r['set'])])), 3), assign=round(float(np.mean([r['assign'][k] for r in res if lab in (None, r['set'])])), 3),
                                              board=round(float(np.mean([r['board'][k] for r in res if lab in (None, r['set'])])), 3), t=round(float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))), 2) if d.std() else 0, better=int((d > 0).sum()), of=len(d))
            print(k, lab, out[f'{k}_{lab or "both"}'])
    json.dump(out, open(os.path.join(HERE, 'assign.json'), 'w'), indent=1)


if __name__ == '__main__':
    w = sys.argv[1] if len(sys.argv) > 1 else 'PD'
    if 'P' in w: famP()
    if 'D' in w: famD()
