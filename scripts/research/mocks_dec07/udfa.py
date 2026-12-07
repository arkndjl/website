# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Family U (prereg.md): where undrafted rookies sign, 2017-25, against the mock's UDFA rule.

    python3 scripts/research/mocks_dec07/udfa.py      -> scripts/research/mocks_dec07/udfa.json

A row is an undrafted rookie's first deal (three years, signed in his draft year: nflverse contracts from OverTheCap);
the choice set is the 32 teams. Each term is scored leave one draft out as a conditional logit against 1 / 32, then the
passing terms together. The live rule (need less the crowd, argmax) is scored on each year's 32 largest guarantees.
"""
import collections, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K

YEARS = list(range(2017, 2026))
SPEC = ('K', 'P', 'LS')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'udfa.json')


def school_xy():
    d = json.load(open(os.path.join(K.ROOT, 'data', 'cfb_venues.json')))
    out = {}
    for t in d['teamsFbs']:
        lo = t.get('location') or {}
        if lo.get('latitude') is not None:
            out[K.norm(t['school'])] = (lo['latitude'], lo['longitude'])
    alias = {'centralflorida': 'ucf', 'southernmethodist': 'smu', 'texaschristian': 'tcu', 'brighamyoung': 'byu', 'louisianastate': 'lsu',
             'southerncalifornia': 'usc', 'mississippi': 'olemiss', 'miamifl': 'miami', 'miamioh': 'miamioh', 'pittsburgh': 'pittsburgh',
             'northcarolinastate': 'ncstate', 'hawaii': 'hawaii', 'southernmississippi': 'southernmiss', 'texassanantonio': 'utsa',
             'alabamabirmingham': 'uab', 'nevadalasvegas': 'unlv', 'texaselpaso': 'utep', 'massachusetts': 'massachusetts',
             'louisianamonroe': 'ulmonroe', 'louisianalafayette': 'louisiana', 'floridainternational': 'floridainternational',
             'middletennesseestate': 'middletennessee', 'connecticut': 'uconn', 'sanjosest': 'sanjosestate'}
    for a, b in alias.items():
        if b in out and a not in out:
            out[a] = out[b]
    return out


def load():
    d = K.contracts()
    u = d[d.draft_overall.isna() & (d.draft_year == d.year_signed) & (d.years == 3) & d.year_signed.between(2014, 2025)]
    seen, U = set(), []
    for r in u.itertuples():
        t = K.NICK.get(r.team) or K.tf(str(r.team).split('/')[0])
        nk = K.NG.get(r.position)
        k = (K.norm(r.player), int(r.year_signed))
        if t not in K.TEAMS or k in seen:
            continue
        seen.add(k)
        U.append({'y': int(r.year_signed), 'name': r.player, 'team': t, 'pos': r.position, 'nk': nk, 'grp': K.GRP(nk) if nk else None,
                  'gtd': float(r.guaranteed) if r.guaranteed == r.guaranteed else 0.0, 'college': r.college if isinstance(r.college, str) else ''})
    return U


def build():
    U = load()
    dp = K.rows('draft_picks.csv')
    xy = school_xy()
    picks = collections.defaultdict(list)       # year -> [(pick, team, room)]
    for r in dp:
        y = int(r['season'])
        if 2014 <= y <= 2025:
            picks[y].append((int(r['pick']), K.tf(r['team']), K.NG.get(r['position'])))
    byY = collections.defaultdict(list)
    for x in U:
        byY[x['y']].append(x)
    sets = []
    cover = collections.Counter()
    for Y in YEARS:
        need = K.need_scores(Y); need0 = dict(need)
        dr = collections.Counter(); npk = collections.Counter(); dr13 = collections.Counter(); dr47 = collections.Counter()
        bodies = collections.Counter()
        for r in K.rows(f'roster_{Y - 1}.csv'):
            if r['status'] in ('ACT', 'RES', 'INA', 'DEV'):
                g0 = K.DC.get(r['depth_chart_position'] or r['position'])
                if (r['depth_chart_position'] or r['position']) == 'OLB' or (not g0 and r['position'] == 'LB'):
                    g0 = 'EDGE' if float(r['weight'] or 0) >= 243 else 'LB'
                if g0: bodies[(K.tf(r['team']), g0)] += 1
        dz = {}
        for g0 in K.NK:
            v = np.array([bodies[(t, g0)] for t in K.TEAMS], float); sd = v.std() or 1
            for t, x0 in zip(K.TEAMS, v): dz[(t, g0)] = (x0 - v.mean()) / sd
        pipe = collections.Counter()
        for y0 in (Y - 1, Y - 2, Y - 3):
            for r in dp:
                if int(r['season']) == y0: pipe[(K.tf(r['team']), K.norm(r['college']))] += 1
            for x0 in byY.get(y0, []): pipe[(x0['team'], K.norm(x0['college']))] += 1
        for pk, t, nk in sorted(picks[Y]):
            npk[t] += 1
            if nk:
                dr[(t, K.GRP(nk))] += 1
                (dr13 if pk <= 100 else dr47)[(t, K.GRP(nk))] += 1
                need[(t, nk)] = K.fill(need.get((t, nk), 0.5), pk, nk)
        # habit: the three drafts before, shrunk by 30 deals at the league rate
        prev = [x for y in (Y - 1, Y - 2, Y - 3) for x in byY.get(y, [])]
        n_all = len(prev) or 1
        ct = collections.Counter(x['team'] for x in prev)
        cg = collections.Counter(x['grp'] for x in prev)
        ctg = collections.Counter((x['team'], x['grp']) for x in prev)
        hab = {t: math.log(((ct[t] + 30 / 32) / (n_all + 30)) * 32) for t in K.TEAMS}
        for x in byY[Y]:
            if x['pos'] in SPEC or not x['nk']:
                continue
            c = xy.get(K.norm(x['college']))
            cover['all'] += 1; cover['college'] += c is not None
            g = x['grp']
            f = np.zeros((32, len(FEATS)))
            ck = K.norm(x['college'])
            for i, t in enumerate(K.TEAMS):
                share_g = (cg[g] + 1) / (n_all + 10)                       # league share of the group
                exp = (ct[t] + 30 / 32) * share_g                          # this team's expected deals at the group
                f[i] = [need.get((t, x['nk']), 0.5), dr[(t, g)], math.log(max(1, npk[t])), hab[t],
                        1.0 if c and K.miles(c, K.HOME[t]) <= 150 else 0.0, math.log((ctg[(t, g)] + 2) / (exp + 2)),
                        dz[(t, x['nk'])], dr13[(t, g)], dr47[(t, g)], math.log(K.miles(c, K.HOME[t]) + 25) - 6.5 if c else 0.0,
                        math.log(1 + pipe[(t, ck)]) if ck else 0.0, need0.get((t, x['nk']), 0.5)]
            sets.append({'y': Y, 'X': f, 'c': K.TEAMS.index(x['team']), 'gtd': x['gtd'], 'name': x['name'], 'grp': g})
    return sets, cover


FEATS = ['need', 'dr', 'npk', 'hab', 'local', 'habpos', 'depth', 'dr13', 'dr47', 'lndist', 'pipe', 'need0']
R1 = FEATS[:6]


def lodo(sets, cols, base_cols=()):
    """held-out log-lik gain a row of base+cols over base (uniform when base is empty)"""
    gains, groups = [], []
    coefs = []
    for Y in YEARS:
        tr = [s for s in sets if s['y'] != Y]; te = [s for s in sets if s['y'] == Y]
        if not te:
            continue
        ci = [FEATS.index(c) for c in list(base_cols) + list(cols)]; bi = [FEATS.index(c) for c in base_cols]
        b1 = K.clogit([(s['X'][:, ci], s['c']) for s in tr], len(ci))
        b0 = K.clogit([(s['X'][:, bi], s['c']) for s in tr], len(bi))
        l1 = K.cll([(s['X'][:, ci], s['c']) for s in te], b1)
        l0 = K.cll([(s['X'][:, bi], s['c']) for s in te], b0)
        gains += list(l1 - l0); groups += [Y] * len(te); coefs.append(b1)
    r = K.paired(gains, groups)
    r['coef'] = [round(float(v), 4) for v in np.mean(coefs, axis=0)]
    return r


def live_rule(sets, top=32, crowd=0.25, w=None):
    """the mock's UDFA rule on each year's `top` largest guarantees, in guarantee order: top-1 / top-3 hit rates"""
    h1 = h3 = n = 0
    per = {}
    for Y in YEARS:
        L = sorted([s for s in sets if s['y'] == Y], key=lambda s: -s['gtd'])[:top]
        signed = collections.defaultdict(list); adj = collections.defaultdict(float)
        a1 = a3 = 0
        for s in L:
            X = s['X']
            if w is None:
                v = np.array([X[i, 0] * (1 - adj[(t, s['grp'])]) - crowd * (X[i, 1] + signed[t].count(s['grp'])) - 0.05 * len(signed[t]) for i, t in enumerate(K.TEAMS)])
            else:
                v = X[:, [FEATS.index(c) for c in w]] @ np.array(list(w.values()))
            rk = np.argsort(-v)
            a1 += rk[0] == s['c']; a3 += s['c'] in rk[:3]
            signed[K.TEAMS[s['c']]].append(s['grp'])        # the real signing joins the real team's room
        per[str(Y)] = [int(a1), int(a3), len(L)]
        h1 += a1; h3 += a3; n += len(L)
    return {'n': n, 'top1': round(h1 / n, 4), 'top3': round(h3 / n, 4), 'top1Uniform': round(1 / 32, 4), 'top3Uniform': round(3 / 32, 4),
            'z1': round((h1 - n / 32) / math.sqrt(n * (1 / 32) * (31 / 32)), 2), 'z3': round((h3 - 3 * n / 32) / math.sqrt(n * (3 / 32) * (29 / 32)), 2), 'perDraft': per}


def main():
    sets, cover = build()
    out = {'_readme': 'prereg.md family U: NFL UDFA team, conditional logit over 32 teams, leave one draft out, gain in log-lik a row over 1/32.',
           'n': len(sets), 'perYear': dict(collections.Counter(s['y'] for s in sets)), 'collegeMatched': round(cover['college'] / cover['all'], 3), 'tests': []}
    for f in R1:
        r = lodo(sets, [f]); r['driver'] = f; r['p'] = K.pnorm(r['tDraft'])
        out['tests'].append(r)
    K.holm(out['tests'])
    for r in out['tests']:
        r['pass'] = bool(r['holm'] and r['tDraft'] >= 2 and r['won'] > r['of'] / 2)
        print(r['driver'], r['gain'], 't', r['t'], 'tDraft', r['tDraft'], f"{r['won']}/{r['of']}", 'coef', r['coef'], 'PASS' if r['pass'] else 'fail')
    keep = [r['driver'] for r in out['tests'] if r['pass']]
    out['kept'] = keep
    if keep:
        j = lodo(sets, keep); out['joint'] = j
        print('joint', keep, j['gain'], 'tDraft', j['tDraft'], j['coef'])
        # each kept term beside the others
        out['beside'] = {}
        for f in keep:
            rest = [k for k in keep if k != f]
            r = lodo(sets, [f], rest); out['beside'][f] = r
            print('  beside', f, r['gain'], 'tDraft', r['tDraft'], f"{r['won']}/{r['of']}")
        ci = [FEATS.index(c) for c in keep]
        b = K.clogit([(s['X'][:, ci], s['c']) for s in sets], len(ci))
        out['fit'] = {k: round(float(v), 4) for k, v in zip(keep, b)}
        # the priority signings: each year's 32 largest guarantees, the fit from the other drafts
        gains, groups = [], []
        h1 = h3 = n = 0
        for Y in YEARS:
            tr = [s for s in sets if s['y'] != Y]
            te = sorted([s for s in sets if s['y'] == Y], key=lambda s: -s['gtd'])[:32]
            bb = K.clogit([(s['X'][:, ci], s['c']) for s in tr], len(ci))
            gains += list(K.cll([(s['X'][:, ci], s['c']) for s in te], bb) - math.log(1 / 32)); groups += [Y] * len(te)
            for s in te:
                rk = np.argsort(-(s['X'][:, ci] @ bb)); h1 += rk[0] == s['c']; h3 += s['c'] in rk[:3]; n += 1
        out['top32'] = dict(K.paired(gains, groups), top1=round(h1 / n, 4), top3=round(h3 / n, 4))
        print('top32 fitted', out['top32']['gain'], 'tDraft', out['top32']['tDraft'], 'top1', out['top32']['top1'], 'top3', out['top32']['top3'])
    out['round2'] = []
    for f, base in [('depth', ['dr', 'local']), ('dr13', ['dr', 'local']), ('dr47', ['dr', 'local']), ('lndist', ['dr', 'local']), ('pipe', ['dr', 'local']), ('need0', ['dr', 'local'])]:
        r = lodo(sets, [f], base); r['driver'] = f; r['p'] = K.pnorm(r['tDraft']); out['round2'].append(r)
    K.holm(out['round2'])
    for r in out['round2']:
        r['pass'] = bool(r['holm'] and r['tDraft'] >= 2 and r['won'] > r['of'] / 2)
        print('R2', r['driver'], r['gain'], 't', r['t'], 'tDraft', r['tDraft'], f"{r['won']}/{r['of']}", 'coef', r['coef'], 'PASS' if r['pass'] else 'fail')
    # 7. the guarantee: do need and crowd matter more for the priority signings
    out['gtd'] = {}
    for lab, sel in [('top32', lambda L: L[:32]), ('rest', lambda L: L[32:])]:
        sub = [s for Y in YEARS for s in sel(sorted([s for s in sets if s['y'] == Y], key=lambda s: -s['gtd']))]
        b = K.clogit([(s['X'][:, :2], s['c']) for s in sub], 2)
        out['gtd'][lab] = {'n': len(sub), 'need': round(float(b[0]), 3), 'dr': round(float(b[1]), 3)}
    print('gtd split', out['gtd'])
    out['liveRule'] = live_rule(sets)
    print('live rule', {k: v for k, v in out['liveRule'].items() if k != 'perDraft'})
    json.dump(out, open(OUT, 'w'), indent=1, default=float)
    # what the mock reads (UDFA_FIT in scripts/cfb_teams.mjs): the kept terms' joint fit on every draft
    if keep:
        t = {r['driver']: r for r in out['tests']}
        fit = {'_readme': 'Where an undrafted rookie signs (scripts/research/mocks_dec07/udfa.py, prereg.md family U): conditional logit over the 32 teams on '
                          'undrafted first deals 2017-25 (nflverse contracts), leave one draft out. dr = players the team drafted at his position group, local = his '
                          'college within `miles` of the team. Need failed and is not in it. Rerun after each draft.',
               'asof': __import__('datetime').date.today().isoformat(), 'drafts': [YEARS[0], YEARS[-1]], 'n': len(sets), 'miles': 150, 'fit': out['fit'],
               'held': {k: {'gain': t[k]['gain'], 't': t[k]['tDraft'], 'won': t[k]['won'], 'of': t[k]['of']} for k in keep},
               'joint': {'gain': out['joint']['gain'], 't': out['joint']['tDraft'], 'won': out['joint']['won'], 'of': out['joint']['of']},
               'need': {'gain': t['need']['gain'], 't': t['need']['tDraft'], 'won': t['need']['won'], 'of': t['need']['of'], 'coef': t['need']['coef'][0]},
               'ruleBefore': {k: float(v) for k, v in out['liveRule'].items() if k != 'perDraft'}}
        json.dump(fit, open(os.path.join(K.ROOT, 'data', 'nfl_udfa_fit.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
