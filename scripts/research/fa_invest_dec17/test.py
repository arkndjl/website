# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md: free agent money a team put into a room the offseason before, as a term past the NFL mock's need score.

    python3 scripts/draft_backtest.py && python3 scripts/research/fa_invest_dec17/test.py   -> result.json
"""
import collections, csv, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'mocks_dec07')); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
import common as K
import draft_replay7 as R7

TOPN, LIVE_W = 60, 0.45
OUT = os.path.join(HERE, 'result.json')
ROOM = {'QB': 'QB', 'RB': 'RB', 'FB': 'RB', 'WR': 'WR', 'TE': 'TE', 'LT': 'OT', 'RT': 'OT', 'LG': 'G', 'RG': 'G', 'C': 'C',
        'ED': 'EDGE', 'IDL': 'DL', 'LB': 'LB', 'CB': 'CB', 'S': 'S'}
TERMS = ['fa1', 'fa1big', 'fa2']


def fa_deals():
    """[(year signed, team code, room, APY share of the room's top pay)] for deals with a new club"""
    d = K.contracts()
    by = collections.defaultdict(list)
    for r in d.itertuples(index=False):
        if r.year_signed != r.year_signed or not r.year_signed:
            continue
        key = r.gsis_id if isinstance(r.gsis_id, str) else 'n:' + K.norm(r.player)
        by[key].append(r)
    out = []
    for key, L in by.items():
        L.sort(key=lambda r: (int(r.year_signed), -(r.apy or 0)))
        seen = set()
        for i, r in enumerate(L):
            y = int(r.year_signed)
            if (y, r.team) in seen:
                continue
            seen.add((y, r.team))
            prev = [p for p in L[:i] if int(p.year_signed) < y]
            if not prev or '/' in str(r.team) or r.team not in K.NICK:
                continue
            last = max(prev, key=lambda p: int(p.year_signed))
            if last.team == r.team:
                continue
            g = ROOM.get(r.position)
            pct = r.apy_cap_pct if r.apy_cap_pct == r.apy_cap_pct else 0.0
            if g:
                out.append((y, K.NICK[r.team], g, min(1.0, pct * K.CAP26 / K.TOP_PAY[g])))
    return out


def terms(deals):
    T = collections.defaultdict(float)
    for y, t, g, s in deals:
        T[(y, t, g, 'sum')] += s / K.STARTERS[g]
        if s >= 0.5:
            T[(y, t, g, 'big')] = 1.0
    def f(Y, t, g):
        return [T[(Y - 1, t, g, 'sum')], T[(Y - 1, t, g, 'big')], T[(Y - 2, t, g, 'sum')]]
    return f


def build(f):
    sets = []
    for Y in R7.YEARS:
        raw, rk, qs = R7.need_table(Y)
        need = {(t, g): min(1.0, (raw[(t, g)] + rk[(t, g)]) / 2) for (t, g) in raw}
        pool = sorted([r for r in R7.rows if r['year'] == Y and r['g'] != 'X' and r['grp'] not in R7.SPEC], key=lambda r: r['rank'])
        lx = {id(r): R7.lnx(r['rank']) for r in pool}
        bypick = {r['pick']: r for r in pool if r['pick']}
        taken = set()
        for pk, rd, t in R7.order[Y]:
            r = bypick.get(pk)
            left = [p for p in pool if id(p) not in taken][:TOPN]
            if r is not None and any(p is r for p in left):
                X = np.array([[-lx[id(p)] + LIVE_W * need.get((t, p['nk']), 0.5)] + f(Y, t, p['nk']) for p in left])
                sets.append({'y': Y, 'rd': rd, 'pk': pk, 't': t, 'X': X, 'c': next(i for i, p in enumerate(left) if p is r)})
            if r is not None:
                taken.add(id(r))
                k = (t, r['nk'])
                if k in need:
                    need[k] *= 1 - max(0.15, 1 - 0.13 * math.log(pk)) / R7.STARTERS[r['nk']]
    return sets


def lodo(sets, j):
    """base: a on the live utility; candidate: a and b on term j"""
    cols = [0, 1 + j]
    g, grp, bs = [], [], []
    for Y in sorted({s['y'] for s in sets}):
        tr = [s for s in sets if s['y'] != Y]; te = [s for s in sets if s['y'] == Y]
        b0 = K.clogit([(s['X'][:, :1], s['c']) for s in tr], 1)
        b1 = K.clogit([(s['X'][:, cols], s['c']) for s in tr], 2)
        g += list(K.cll([(s['X'][:, cols], s['c']) for s in te], b1) - K.cll([(s['X'][:, :1], s['c']) for s in te], b0))
        grp += [Y] * len(te); bs.append(b1[1] / b1[0])
    r = K.paired(g, grp)
    r['b'] = round(float(np.mean(bs)), 3); r['bByFold'] = [round(float(x), 3) for x in bs]
    r['p'] = K.pnorm(r['tDraft']) if r['tDraft'] is not None else 1.0
    return r


def descriptive(deals, cut=0.3):
    """R1 picks at a room that took new-club FA money (fa1 >= cut) the offseason before, against the draft's mix"""
    dp = list(csv.DictReader(open(K.get('draft_picks.csv'))))
    T = collections.defaultdict(float)
    for y, t, g, s in deals:
        T[(y, t, K.GRP(g))] += s / K.STARTERS[g]
    room = lambda pos: K.GRP(K.NG.get(pos, 'X'))
    st = {'QB': 1, 'RB': 1, 'WR': 3, 'TE': 1, 'OL': 5, 'EDGE': 2, 'DL': 2, 'LB': 2, 'CB': 3, 'S': 2}
    obs = exp = var = 0.0; n = 0; cases = []
    for Y in range(2012, 2027):
        r1 = [r for r in dp if int(r['season']) == Y and r['round'] == '1']
        mix = collections.Counter(room(r['position']) for r in r1); N = sum(mix.values())
        for r in r1:
            t = K.tf(r['team'])
            hot = {g for g in st if T[(Y - 1, t, g)] >= cut}
            if not hot:
                continue
            p = sum(mix[g] for g in hot) / N
            n += 1; exp += p; var += p * (1 - p)
            if room(r['position']) in hot:
                obs += 1; cases.append(f"{Y} {t} #{r['pick']} {r['pfr_player_name']} ({r['position']})")
    return {'cut': cut, 'picks': n, 'obs': int(obs), 'exp': round(exp, 1), 'ratio': round(obs / exp, 2) if exp else None,
            'z': round((obs - exp) / math.sqrt(var), 2) if var else None, 'cases': cases}


def main():
    deals = fa_deals()
    f = terms(deals)
    ten = {g: [round(x, 3) for x in f(2027, 'TEN', g)] for g in ('CB', 'S', 'EDGE', 'DL', 'C')}
    print('TEN 2027', ten)
    sets = build(f)
    out = {'_readme': 'prereg.md: new-club FA money at a room the offseason(s) before, past the live need (.45), conditional logit on real picks 2020-25, leave one draft out.',
           'ten2027': ten}
    for lab, sel in [('r1_3', lambda s: s['rd'] <= 3), ('r1', lambda s: s['rd'] == 1), ('all', lambda s: True)]:
        S = [s for s in sets if sel(s)]
        res = [dict(term=k, **lodo(S, j)) for j, k in enumerate(TERMS)]
        if lab == 'r1_3':
            K.holm(res)
        nz = {k: int(sum((s['X'][s['c'], 1 + j] > 0) for s in S)) for j, k in enumerate(TERMS)}
        out[lab] = {'n': len(S), 'chosenWithTerm': nz, 'terms': res}
        for r in res:
            print(lab, len(S), r['term'], 'gain', r['gain'], 'tDraft', r['tDraft'], f"{r['won']}/{r['of']}", 'b', r['b'], r['bByFold'], 'holm', r.get('holm'))
    out['descriptive'] = [descriptive(deals, c) for c in (0.2, 0.3, 0.45)]
    for d in out['descriptive']:
        print('R1 at a room with FA money', {k: v for k, v in d.items() if k != 'cases'})
    json.dump(out, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
