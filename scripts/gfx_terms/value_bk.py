# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Glossary explainer cards, player value: basketball (NBA ARKPM family, CBB ARKPM family) and the pro contract terms.

cards(h) -> {term: card}; h = scripts/glossary_gfx.py (J, seasons, hist, best, span). Every number is read from a data or
research file at build time. A card whose file is missing or changed shape is skipped with a warning.
"""
import gzip, json, re


def f3(x, d=3):
    """.647, -.25: a number without its leading zero"""
    s = f'{abs(x):.{d}f}'
    return ('-' if x < 0 else '') + (s[1:] if s.startswith('0.') else s)


def sg(x, d=1):
    return f'{x:+.{d}f}'


def nba_rows(h):
    S = h.seasons('static/data/nba-xpm/20*.json')
    rows = []
    for d in S:
        q = 1000 * d['games'] / 82
        for p in d['players']:
            if (p.get('mp') or 0) >= q:
                rows.append(dict(p, lab=d['label'], ss=d['season'], o=p.get('toxpm', p.get('oxpm')), d=p.get('tdxpm', p.get('dxpm')),
                                 x=p.get('txpm', p.get('xpm'))))
    return S, rows


def yoy(rows, key):
    """r between a qualified season and the same player's next qualified season"""
    by = {(p['id'], p['ss']): p[key] for p in rows if p.get(key) is not None}
    a = [(v, by[(i, s + 1)]) for (i, s), v in by.items() if (i, s + 1) in by]
    n = len(a); mx = sum(x for x, _ in a) / n; my = sum(y for _, y in a) / n
    sxy = sum((x - mx) * (y - my) for x, y in a); sx = sum((x - mx) ** 2 for x, _ in a); sy = sum((y - my) ** 2 for _, y in a)
    return sxy / (sx * sy) ** .5, n


def sd(v):
    m = sum(v) / len(v)
    return (sum((x - m) ** 2 for x in v) / len(v)) ** .5


def sides(h):
    """O-ARKPM and D-ARKPM (NBA): the two halves of ARKPM as the board shows them (team-adjusted)"""
    S, rows = nba_rows(h)
    yrs = h.span(S[0]['label'], S[-1]['label'])
    last = [p for p in rows if p['ss'] == S[-1]['season']]
    ro, n = yoy(rows, 'o'); rd, _ = yoy(rows, 'd')
    bo, bd = h.hist([p['o'] for p in last], -5, 8, 1), h.hist([p['d'] for p in last], -5, 8, 1)
    so = {'n': 'O-ARKPM', 'pts': [[b[0] + .5, b[1]] for b in bo]}
    sdd = {'n': 'D-ARKPM', 'pts': [[b[0] + .5, b[1]] for b in bd]}
    foot = f"same player, next qualified season: r {f3(ro, 2)} offense, {f3(rd, 2)} defense · {n:,} pairs {yrs}"
    top = lambda k: [[p['n'], p['lab'], p['tm'], p[k]] for p in h.best(rows, k)]
    viz = lambda a, b: {'kind': 'line', 't': f"qualified players by side · {S[-1]['label']} · sd {sd([p['o'] for p in last]):.1f} offense, {sd([p['d'] for p in last]):.1f} defense",
                        'x': 'points per 100', 'y': 'players', 'series': [a, b], 'marks': [[0, 'avg']]}
    R = h.J('data/nba_side_research.json')

    def versus(sd, word):
        """the side against BPM's and DPM's half: next season's team rating on that side (test), then this season's team
        rating and next season's public halves (viz), all from scripts/nba_side_research.py"""
        M = R['sides'][sd]['metrics']; X = sd.upper()
        ks = [f'{X}-ARKPM', f'{X}-DPM', f'{X}-BPM']; vs = R['sides'][sd]['vs']; ws = f'{X}WS/48'
        test = {'t': f"next season's team {word} · R²", 'lo': False, 'unit': '',
                'rows': [[k, M[k]['team'], 1 if k == ks[0] else 0] for k in ks] + [[ws, R['public'][sd][ws]['team'], 0]],
                'n': f"{M[ks[0]]['n']} team seasons, {len(R['pairs'])} season pairs · ahead of {X}-BPM in {vs[ks[2]]['pairsBetter']}, {X}-DPM in {vs[ks[1]]['pairsBetter']}"}
        bars = [[f'{k} · this season', M[k]['describe'], 1 if k == ks[0] else 0] for k in ks] + [[f'{k} · next season', M[k]['avg'], 1 if k == ks[0] else 0] for k in ks]
        return test, {'kind': 'bars', 't': f"team {word} now, R² · public halves next, r", 'unit': '', 'rows': bars}
    (to, vo), (td, vd) = versus('o', 'offense'), versus('d', 'defense')
    foot = f"sd {sd([p['o'] for p in last]):.1f} offense, {sd([p['d'] for p in last]):.1f} defense among qualified players · " + foot
    o = {
        'stands': 'offensive ARKPM · NBA',
        'what': 'The points a player adds on offense per 100 possessions over an average player, as played.',
        'use': 'The offense column on every NBA board. O-ARKPM and D-ARKPM add up to ARKPM.',
        'f': ['O-ARKPM = .5 ODPM + .5 OBPM + team adjustment + lineups', 'team O-ARKPM by minutes × 5 = ORtg − league'],
        'parts': [['databallr O-DPM', .5], ['Basketball-Reference OBPM', .5]],
        'test': to, 'viz': vo,
        'top': {'t': f'best qualified season · {yrs}', 'rows': top('o'), 'dec': 1, 'sign': True},
        'foot': foot,
    }
    d = {
        'stands': 'defensive ARKPM · NBA',
        'what': 'The points a player saves on defense per 100 possessions over an average player, as played.',
        'use': 'The defense column on every NBA board. Positive is good, and O-ARKPM and D-ARKPM add up to ARKPM.',
        'f': ['D-ARKPM = .5 DDPM + .5 DBPM + role + team adjustment + lineups', 'role = .4 × z(minutes a game) × MP / (MP + 250)', 'team D-ARKPM by minutes × 5 = league − DRtg'],
        'parts': [['databallr D-DPM', .5], ['Basketball-Reference DBPM', .5]],
        'test': td, 'viz': vd,
        'top': {'t': f'best qualified season · {yrs}', 'rows': top('d'), 'dec': 1, 'sign': True},
        'foot': foot,
    }
    return {'O-ARKPM (NBA)': o, 'D-ARKPM (NBA)': d}


def axpm(h):
    R = h.J('data/nba_rookie_age_research.json'); fit = R['fit']; lin = R['forms']['lin']; k, a0 = fit['k'], fit['A0']
    S = h.J('static/data/rookies/nba.json')['seasons']
    rows = [dict(p, lab=s['l']) for s in S for p in s['rows'] if p.get('axpm') is not None and (p.get('mp') or 0) >= (s.get('qual') or 0)]
    return {'aARKPM (NBA rookies)': {
        'stands': 'age-adjusted ARKPM · NBA rookies',
        'what': "A rookie's ARKPM with a credit for being young, because a younger rookie has more improvement ahead.",
        'use': 'A view on the NBA rookies tab. It is display only.',
        'f': [f"aARKPM = ARKPM {'−' if k < 0 else '+'} {f3(abs(k), 2)} × (age − {a0})", 'ARKPM here is shrunk by minutes toward a role mean'],
        'test': {'t': 'order of ARKPM over the next three seasons · Spearman', 'lo': False, 'unit': '',
                 'rows': [['aARKPM', lin['fx_all']['rho'], 1], ['ARKPM', lin['fx_all']['rhoRaw'], 0],
                          ['aARKPM, 500+ MP', lin['fx_500']['rho'], 1], ['ARKPM, 500+ MP', lin['fx_500']['rhoRaw'], 0]],
                 'n': f"one class left out · {R['n']:,} rookies {R['classes'][0]}-{str(R['classes'][-1])[2:]} · RMSE t = {lin['fx_all']['t']}"},
        'viz': {'kind': 'line', 't': f'the age credit · none at {a0}', 'x': 'age', 'y': 'ARKPM added', 'dots': 1, 'ref': 0, 'ylo': -1.5, 'yhi': 1,
                'series': [{'n': 'credit', 'pts': [[a, round(k * (a - a0), 2)] for a in range(19, 27)]}]},
        'top': {'t': f"best qualified rookie season · {S[-1]['l']} to {S[0]['l']}", 'rows': [[p['n'], p['lab'], p['tm'], p['axpm'], f"age {p['age']:.1f}"] for p in h.best(rows, 'axpm')],
                'dec': 1, 'sign': True},
        'foot': f"the slope held between {f3(fit['kLoco'][0], 2)} and {f3(fit['kLoco'][1], 2)} with each class left out",
    }}


def proj3y(h):
    F = h.J('data/nba_proj3y_fit.json'); P = F['play']['res']; E = F['exit']; ex = E['res']['1.0']; full = P['1.0']
    d = h.J('static/data/nba-proj.json')
    pl = sorted((p for p in d['players'] if p.get('p3') is not None), key=lambda p: -p['p3'])[:10]
    return {'1Y / 3Y ARKPM': {
        'ab': '1Y / 3Y',
        'stands': 'one-year and three-year projected ARKPM · NBA',
        'what': 'His projected ARKPM next season if he plays, and over the next three with the chance he is out of the league counted.',
        'use': 'The 3Y column on the ARKPM board and the projections tab. It is display only.',
        'f': ['if he plays: ARKPM (proj), age, minutes,', f"a hinge above +{F['HC']:g}, the two seasons before", f"3Y = stay × that + (1 − stay) × {E['wash']:g}"],
        'test': {'t': 'ARKPM at 1,000+ minutes, given he plays · RMSE', 'lo': True, 'unit': '',
                 'rows': [['3Y', full['y3y']['rmse']['play'], 1], ['3Y, shrunk target', full['y3y']['rmse']['shrunk'], 0],
                          ['1Y', full['y1']['rmse']['play'], 1], ['1Y, shrunk target', full['y1']['rmse']['shrunk'], 0]],
                 'n': f"held out {full['y1']['seasons'][0]}-{str(full['y3y']['seasons'][1])[2:]} · t = {full['y3y']['t']} and {full['y1']['t']}"},
        'viz': {'kind': 'line', 't': 'RMSE by share of season played', 'x': 'share of season played', 'y': 'RMSE', 'dots': 1,
                'ylo': 1.0, 'yhi': 1.5, 'series': [{'n': '1Y', 'pts': [[float(f), P[f]['y1']['rmse']['play']] for f in P]},
                                       {'n': '3Y', 'pts': [[float(f), P[f]['y3y']['rmse']['play']] for f in P]}]},
        'top': {'t': f"highest 3Y · {d['label']}", 'rows': [[p['n'], p['pos'], p['tm'], p['p3'], f"1Y {sg(p['p1'])}" if p.get('p1') is not None else ''] for p in pl],
                'dec': 1, 'sign': True},
        'foot': f"stay: {ex['n']:,} player seasons, {round(ex['exitShare'] * 100)}% out of the league · RMSE {ex['exit_vs_cp']['rmse'][1]:.2f} to {ex['exit_vs_cp']['rmse'][0]:.2f} (t = {ex['exit_vs_cp']['t']})",
    }}


def proj(h):
    F = h.J('data/nba_proj_fit.json'); v, n = F['vet'], F['new']
    d = h.J('static/data/nba-proj.json')
    pl = sorted((p for p in d['players'] if p.get('pxpm') is not None), key=lambda p: -p['pxpm'])[:10]
    mp = list(range(0, 3001, 250))
    return {'ARKPM (proj)': {
        'ab': 'Proj',
        'stands': 'projected ARKPM · NBA',
        'what': 'His ARKPM to date blended with his preseason prior by minutes.',
        'use': 'The Proj column on the ARKPM board, and the ARKPM that contract value prices. It is display only.',
        'f': ['Proj = prior + (ARKPM − prior) × MP / (k + MP)', f"k {v['k']} veterans · {n['k']} newcomers"],
        'test': {'t': 'the 80% range: share of season-end ARKPM inside it, held out',
                 'tiles': [['veterans', f3(v['cover80']), f"{v['n']:,} player seasons"], ['newcomers', f3(n['cover80']), f"{n['n']:,} player seasons"]],
                 'n': f"{F['seasons'][0]}-{str(F['seasons'][1])[2:]}"},
        'viz': {'kind': 'line', 't': 'weight on this season by minutes', 'x': 'minutes played', 'y': 'weight', 'ylo': 0, 'yhi': 1,
                'series': [{'n': 'veterans', 'pts': [[m, round(m / (v['k'] + m), 3)] for m in mp]}, {'n': 'newcomers', 'pts': [[m, round(m / (n['k'] + m), 3)] for m in mp]}], 'ref': .5},
        'top': {'t': f"highest Proj · {d['label']} · 80% range", 'rows': [[p['n'], p['pos'], p['tm'], p['pxpm'], f"{sg(p['lo'])} to {sg(p['hi'])}"] for p in pl], 'dec': 1, 'sign': True},
    }}


def matchups(h):
    d = h.J('data/nba_matchups.json'); P = d['players']
    b = sorted(P, key=lambda p: p['paoe'])[:10]
    return {'MD / PAOE (matchups)': {
        'ab': 'MD / PAOE',
        'stands': 'defender matchup metrics · NBA',
        'what': "MD is what a defender's assignments score per 100 against everyone, and PAOE is what they scored on him over that.",
        'use': 'The matchups view on the NBA ARKPM board. It is display only, since it failed as a team-defence input.',
        'f': ['MD = his assignments\' points per 100, by possessions', f"PAOE = (allowed − MD) × poss / (poss + {d['k']})"],
        'viz': {'kind': 'line', 'dots': 2, 't': f"defenders with {d['minPoss']:,}+ matchup possessions · {d['season']}", 'x': 'MD (league ' + f"{d['lg']:g})", 'y': 'PAOE',
                'ref': 0, 'series': [{'n': 'defender', 'pts': [[p['md'], p['paoe']] for p in P]}], 'ylo': min(p['paoe'] for p in P) - .5},
        'top': {'t': f"lowest PAOE · {d['season']}", 'rows': [[p['n'], f"{p['poss']:,} poss", p['ab'], p['paoe'], f"MD {p['md']:.1f}"] for p in b], 'dec': 1, 'sign': True},
        'foot': 'negative PAOE = his assignments scored less on him than they do on everyone',
    }}


def contract(h):
    d = h.J('static/data/nba-proj.json')
    P = [p for p in d['players'] if p.get('sur') is not None and p.get('sal')]
    b = sorted((p for p in P if p.get('csur') is not None), key=lambda p: -p['csur'])[:10]
    return {'Contract value (surplus)': {
        'stands': 'value over salary · NBA',
        'what': "What a player's projected play is worth at the market price of a win, minus what he is paid.",
        'use': 'The contract value tab on the NBA page, for this season and every year left on the deal.',
        'f': ['value = minimum + projected VORA × $ a win', 'surplus = value − salary, summed over the deal'],
        'viz': {'kind': 'dist', 't': f"surplus this season, $M · {len(P)} contracts · {d['label']}", 'unit': '',
                'bins': h.hist([p['sur'] for p in P], -40, 60, 5), 'mark': 0, 'marks': [[0, 'paid his value']]},
        'top': {'t': 'largest surplus over the deal, $M', 'rows': [[p['n'], p['pos'], p['tm'], p['csur'], f"{len(p['yrs'])} seasons"] for p in b], 'dec': 1},
        'foot': f"${d['dpw']:g}M a win · minimum ${d['min']:g}M · the price rises 7% a year (an assumption)",
    }}


def xaav(h):
    F = h.J('data/xaav_fit.json')
    T = {lg: h.J(f'static/data/xaav-{lg}.json') for lg in ('nhl', 'nfl', 'nba')}
    nm = {p['id']: p for p in h.J('static/data/nba-proj.json')['players']}
    rows = [[p['n'], 'NHL', p['tm'], 100 * p['x'] / T['nhl']['cap'], f"${p['x']:.1f}M"] for p in T['nhl']['players'] if p.get('x')]
    rows += [[p['n'], 'NFL', p['tm'], 100 * p['x'] / T['nfl']['cap'], f"${p['x']:.1f}M"] for p in T['nfl']['players'] if p.get('x')]
    rows += [[nm[i]['n'], 'NBA', nm[i]['tm'], 100 * x / T['nba']['cap'], f"${x:.1f}M"] for i, x in T['nba']['players'].items() if i in nm and x]
    rows.sort(key=lambda r: -r[3])
    rows = sorted([r for lg, k in (('NBA', 4), ('NFL', 3), ('NHL', 3)) for r in [x for x in rows if x[1] == lg][:k]], key=lambda r: -r[3])
    L = [('NHL', 'nhl'), ('NFL', 'nfl'), ('NBA', 'nba')]
    xt = F['nhl']['xterm']
    xa = {
        'stands': 'expected average annual value',
        'sp': ['NBA', 'NFL', 'NHL'],
        'what': 'The yearly pay a player would sign for as a free agent now, as a share of the cap.',
        'use': 'The contract value tabs, the free agent tables, and the price behind the pro team builder verdicts.',
        'f': ['√(cap share) on position, age and his last full season', 'fit on real signings · clipped to the league minimum and maximum'],
        'test': {'t': 'mean miss of the signing price ÷ the miss of position × age', 'lo': True, 'unit': '',
                 'rows': [[f'{lab} xAAV', round(T[lg]['test']['maeA'] / T[lg]['test']['maeB'], 3), 1] for lab, lg in L] + [['position × age', 1.0, 0]],
                 'n': '% of cap: ' + ' · '.join(f"{lab} {f3(T[lg]['test']['maeA'], 2)} vs {T[lg]['test']['maeB']:.2f}" for lab, lg in L)},
        'viz': {'kind': 'bars', 't': 'signed ÷ priced at 7%+ of the cap', 'unit': '',
                'rows': [[lab, T[lg]['test']['topCal']] for lab, lg in L]},
        'top': {'t': 'highest xAAV in each league, share of the cap', 'rows': rows[:10], 'dec': 1, 'unit': '%'},
        'foot': 'one signing year left out: ' + ' · '.join(f"{lab} {T[lg]['test']['n']:,} deals t = {T[lg]['test']['t']:.0f} ({T[lg]['test']['won']})" for lab, lg in L),
    }
    NP = [p for p in T['nhl']['players'] if p.get('xt') is not None]
    term = {
        'stands': 'expected contract term · NHL',
        'what': 'The contract length, in years, a player would sign for as a free agent now.',
        'use': 'The NHL contract value tab, where Surplus is xAAV less his cap hit over the seasons left on his deal.',
        'f': ['years on the same inputs and signings as xAAV', 'linear · clipped 1 to 8', 'Surplus = (xAAV − cap hit) × seasons left'],
        'test': {'t': 'contract length · mean miss in years', 'lo': True, 'unit': '',
                 'rows': [['xTerm', xt['loyo']['maeA'], 1], ['position × age', xt['loyo']['maeB'], 0],
                          ['xTerm, forward', xt['forward']['maeA'], 1], ['position × age, forward', xt['forward']['maeB'], 0]],
                 'n': f"{xt['loyo']['n']:,} deals · one year left out t = {xt['loyo']['t']} ({xt['loyo']['won']}) · forward t = {xt['forward']['t']}"},
        'viz': {'kind': 'dist', 't': f"xTerm, years · {len(NP)} NHL players · {T['nhl']['label']}", 'unit': '', 'bins': h.hist([p['xt'] for p in NP], 1, 9, 1), 'mark': 4,
                'marks': [[4, '4 years and up']]},
        'top': {'t': 'longest xTerm', 'rows': [[p['n'], p['pos'], p['tm'], p['xt'], f"xAAV ${p['x']:.1f}M"] for p in sorted(NP, key=lambda p: (-p['xt'], -p['x']))[:10]], 'dec': 1},
    }
    return {'xAAV': xa, 'xTerm': term}


def payroll(h):
    L = [('NBA', 'nba'), ('NHL', 'nhl'), ('NFL', 'nfl')]
    D = {lg: h.J(f'data/payrolls/{lg}.json') for _, lg in L}
    ser, rows = [], []
    for lab, lg in L:
        t = sorted(D[lg]['teams'], key=lambda t: -t['pay'])
        ser.append({'n': lab, 'pts': [[i + 1, round(100 * x['pay'] / D[lg]['cap'], 1)] for i, x in enumerate(t)]})
        rows += [[x['name'], lab, x['tm'], 100 * x['pay'] / D[lg]['cap'], f"${x['pay']:.0f}M", f"/img/{lg}/{x['tm'].lower()}.png" if lg != 'nba' else None] for x in t]
    rows = sorted([r for lg, k in (('NBA', 4), ('NHL', 3), ('NFL', 3)) for r in [x for x in rows if x[1] == lg][:k]], key=lambda r: -r[3])
    lo = min(p[1] for s in ser for p in s['pts'])
    return {'Payroll': {
        'stands': 'team payrolls and contracts',
        'sp': ['NBA', 'NFL', 'NHL', 'Soccer'],
        'what': "Every contract on a pro team, with its cap hit this season and the next four, and the team's total, space and dead money.",
        'use': 'The payrolls, cap space, contracts and free agents tables, and the wages tables on the soccer page.',
        'f': ['space = cap − cap hits − dead money', 'NHL CapWages · NBA Basketball-Reference', 'NFL OverTheCap (nflverse) · MLS MLSPA releases'],
        'viz': {'kind': 'line', 't': f"team payroll as % of the cap, largest to smallest · {D['nba']['label']}", 'x': 'team rank by payroll', 'y': '% of the cap',
                'series': ser, 'ref': 100, 'ylo': 10 * int(lo // 10), 'yhi': 150, 'dots': 1},
        'top': {'t': 'largest payrolls in each league, share of the cap', 'rows': rows[:10], 'dec': 0, 'unit': '%'},
        'foot': 'the NFL source has no dead money, so the NFL line is active contracts only',
    }}


def surplus(h):
    E = h.J('research/payroll_efficiency.json')
    D = {lg: h.J(f'data/payrolls/{lg}.json') for lg in ('nba', 'nhl')}
    tile = lambda lab, lg: [lab, f3(E[lg]['surplus']['mae'], 4), f"from {f3(E[lg]['maeBase'], 4)} · t = {E[lg]['surplus']['t']} · {E[lg]['surplus']['won']}"]
    rows = [[t['name'], lab, t['tm'], t['eff'], f"${t['surp']:.0f}M"] for lab, lg in (('NBA', 'nba'), ('NHL', 'nhl')) for t in D[lg]['teams'] if t.get('eff') is not None]
    rows.sort(key=lambda r: -r[3])
    yr = lambda lg: [[int(y) % 100, v] for y, v in sorted(E[lg]['ratePerWin'].items())]
    ys = sorted(list(E['nba']['ratePerWin']) + list(E['nhl']['ratePerWin'])); y0, y1 = ys[0], ys[-1]
    return {'Surplus / Eff+': {
        'stands': 'payroll surplus · efficiency plus',
        'what': "What a roster's play is worth at the league's price of a win, minus what it costs above a roster of minimum players.",
        'use': 'The NBA and NHL payroll and contract tables, the two leagues where it passed held out.',
        'f': ['Surplus = Σ value × $ a win − (cap hit − minimum)', 'Eff+ = 100 + 25 × (Surplus − league mean) / SD'],
        'test': {'t': "next season's win% beyond last season's record and payroll · mean miss, walk-forward",
                 'tiles': [tile('NBA', 'nba'), tile('NHL', 'nhl')],
                 'n': f"failed: NFL t = {E['nfl']['surplus']['t']} · MLS t = {E['mls']['surplus']['t']}"},
        'viz': {'kind': 'line', 't': 'the price of a win, $M', 'x': f'season, {y0} to {y1}', 'y': '$M a win', 'series': [{'n': 'NBA', 'pts': yr('nba')}, {'n': 'NHL', 'pts': yr('nhl')}], 'dots': 1},
        'top': {'t': f"highest Eff+ · {D['nba']['label']}", 'rows': rows[:10], 'dec': 0},
        'foot': 'wins over payroll failed in every league · Deal and Risk read the seasons left with an age curve',
    }}


def builder(h):
    R = h.J('research/pro_builder_replace.json')
    B = {lg: h.J(f'static/data/builder/{lg}.json') for lg in ('nba', 'nfl', 'nhl')}
    use = lambda lg: R[lg] if R[lg].get('pass') else R[lg]['alt']
    trow = []
    for lab, lg in (('NFL', 'nfl'), ('NBA', 'nba'), ('NHL', 'nhl')):
        u = use(lg)
        trow += [[f'{lab} verdict', round(100 * u['acc']['agedp'], 1), 1], [f'{lab} carried', round(100 * u['acc']['carry'], 1), 0]]
    vd = {}
    for lg in B:
        for t in B[lg]['teams']:
            for k, v in (t.get('vd') or {}).items():
                vd[k] = vd.get(k, 0) + v
    lab = [('K', 'Keep'), ('T', 'Trade'), ('E', 'Extend (long)'), ('S', 'Extend (short)'), ('W', 'Let walk')]
    word = dict(lab)
    nb = B['nba']
    pl = sorted((p for p in nb['players'] if p.get('s') is not None and p.get('vd')), key=lambda p: -p['s'])[:10]
    return {'Pro team builder': {
        'ab': 'Team builder',
        'stands': 'contracts, verdicts and windows by team',
        'sp': ['NBA', 'NFL', 'NHL'],
        'what': 'A verdict on every contract, which asks if he returns more over three seasons than the replacement his money buys.',
        'use': 'The team builder tab on the NBA, NFL and NHL pages, with the timeline, scenarios, picks and sandbox.',
        'f': ['gap = $ a win × (his three seasons − replacement)', 'replacement = a line fit on new deals at his position', 'last year of his deal: Extend or Let walk · else Keep or Trade'],
        'test': {'t': 'verdict had the sign he went on to return · % right, walk-forward', 'lo': False, 'unit': '%', 'rows': trow,
                 'n': ' · '.join(f"{l} {use(g)['n']:,} calls t = {use(g)['agedp_vs']['carry']['t']}" for l, g in (('NFL', 'nfl'), ('NBA', 'nba'), ('NHL', 'nhl')))},
        'viz': {'kind': 'bars', 't': f"verdicts now · NBA, NFL, NHL · {nb['asof'][:10]}", 'unit': '', 'rows': [[w, vd.get(k, 0)] for k, w in lab]},
        'top': {'t': f"largest gap over the replacement, $M · NBA {nb['label']}", 'rows': [[p['n'], p['pos'], p['tm'], p['s'], word.get(p['vd'], '') + (' · core' if p.get('core') else '')] for p in pl], 'dec': 0},
        'foot': 'carried = last season carried forward · core players are never Trade or Let walk',
    }}


def cbb_board(h):
    d = h.J('static/data/cbb-all.json'); c = {k: i for i, k in enumerate(d['cols'])}
    return d['rows'], c


def xxpm(h):
    X = h.J('scripts/research/xpm_swap_nov26/xxpm.json'); W = X['whole roster']
    rows, c = cbb_board(h)
    v = [r for r in rows if r[c['xbpm']] is not None]
    top = sorted(v, key=lambda r: -r[c['xbpm']])[:10]
    live = W['xARKPM (rARKPM target + pARKPM board)']
    return {'xARKPM': {
        'stands': 'expected ARKPM · CBB',
        'what': 'Projected ARKPM this season for every player on the board, freshmen and transfers included.',
        'use': 'The CBB board hover, true freshmen, standouts, team talent and the team builder. It is not an FV input.',
        'f': ['ridge: last season, recruiting, age, size, team context', 'target rARKPM · returners also take pARKPM', 'in season it blends in ARKPM to date'],
        'test': {'t': 'next-season team R², whole roster', 'lo': False, 'unit': '',
                 'rows': [['xARKPM', live['teamR2'], 1], ['BPM target + pARKPM', W['BPM target + pARKPM board']['teamR2'], 0], ['xBPM (before)', W['xBPM (both groups)']['teamR2'], 0]],
                 'n': f"walk-forward 2012-13 to 2025-26 · t = {live['vs xBPM (both groups)']['t']} · {live['vs xBPM (both groups)']['pairsBetter']} seasons"},
        'viz': {'kind': 'dist', 't': f'the live board · {len(v):,} players', 'unit': '', 'bins': h.hist([r[c['xbpm']] for r in v], -8, 10, 1), 'mark': 0, 'marks': [[0, 'avg D-I']]},
        'top': {'t': 'highest xARKPM on the board', 'rows': [[r[c['name']], r[c['cls']] or '', r[c['team']], r[c['xbpm']], f"FV {r[c['fv']]}", r[c['logo']]] for r in top], 'dec': 1, 'sign': True},
    }}


def cbb_season(h, f, i=1):
    d = h.J(f); s = d['seasons'][min(i, len(d['seasons']) - 1)]
    return d, s


def cbb_sides(h):
    """college O-ARKPM / D-ARKPM against Barttorvik's BPM and game BPM halves (scripts/cbb_side_research.py)"""
    R = h.J('data/cbb_side_research.json'); k = R['ship']['k']
    d, s = cbb_season(h, 'static/data/cbb/war.json')
    q = [p for p in s['rows'] if (p.get('mp') or 0) >= (s.get('qual') or 0) and p.get('oxpm') is not None and p.get('dxpm') is not None]
    out = {}
    for sd_k, word, what, key in (('o', 'offense', 'adds on offense', 'oxpm'), ('d', 'defense', 'saves on defense', 'dxpm')):
        X = sd_k.upper(); M = R['ship'][sd_k]; top = sorted(q, key=lambda p: -p[key])[:10]
        out[f'{X}-ARKPM (CBB)'] = {
            'ab': f'{X}-ARKPM',
            'stands': f"{'offensive' if sd_k == 'o' else 'defensive'} ARKPM · CBB",
            'what': f'The points a college player {what} per 100 possessions over an average D-I player, as played.',
            'use': f"The {word} column on the CBB stats and leaders tables. O-ARKPM and D-ARKPM add up to ARKPM.",
            'f': [f'{X}-ARKPM = {X}-BPM + team mean of ({X}-GBPM − {X}-BPM)', f'then {k} minutes of the low-minute mean on every row'],
            'test': {'t': f"next season's team adjusted {word} · R²", 'lo': False, 'unit': '',
                     'rows': [[f'{X}-ARKPM', M['ARKPM']['team'], 1], [f'{X}-BPM', M['BPM']['team'], 0], [f'{X}-GBPM', M['GBPM']['team'], 0], ['before the shrink', M['ARKPM before']['team'], 0]],
                     'n': f"18 season pairs · ahead of {X}-BPM in {M['BPM']['pairsBetter']} · {X}-BPM shrunk the same {f3(M['BPM shrunk']['team'])}"},
            'viz': {'kind': 'bars', 't': f"team {word} now, R² · public halves next, r", 'unit': '',
                    'rows': [[f'{X}-{n_} · this season', M[m]['describe'], w] for n_, m, w in (('ARKPM', 'ARKPM', 1), ('BPM', 'BPM', 0), ('GBPM', 'GBPM', 0))] +
                            [[f'{X}-{n_} · next season', M[m]['avg'], w] for n_, m, w in (('ARKPM', 'ARKPM', 1), ('BPM', 'BPM', 0), ('GBPM', 'GBPM', 0))]},
            'top': {'t': f"highest {X}-ARKPM · {s.get('qual')}+ minutes · {s['l']}", 'rows': [[p['n'], p['pos'], p['tm'], p[key], f"ARKPM {sg(p['xpm'])}", p.get('lo')] for p in top], 'dec': 1, 'sign': True},
            'foot': f"sd {sd([p[key] for p in q]):.2f} among qualified players · VORA reads the unshrunk number",
        }
    return out


def rxpm(h):
    R = h.J('data/cbb_xpm_research.json')['rxpm3']; T = R['team']; N = h.J('data/cbb_side_research.json')['ship']['net']
    d, s = cbb_season(h, 'static/data/cbb/war.json')
    q = [p for p in s['rows'] if (p.get('mp') or 0) >= (s.get('qual') or 0) and p.get('xpm') is not None]
    top = sorted(q, key=lambda p: -p['xpm'])[:10]
    return {'rARKPM (CBB)': {
        'ab': 'ARKPM',
        'stands': 'ARK Plus-Minus (formerly XPM) · CBB',
        'what': "A college season's points per 100 over an average D-I player, labelled ARKPM on the site.",
        'use': 'Every CBB board and stats table, VORA, Stat+ and award conviction. pARKPM is the projection.',
        'f': ['rARKPM = BPM + team mean of (GBPM − BPM)', 'each side · team totals from game BPM', 'gaps between teammates from season BPM', '100 minutes of the low-minute mean on every row'],
        'test': {'t': 'team totals vs wins above bubble a game · R²', 'lo': False, 'unit': '',
                 'rows': [['rARKPM', T['wab_g']['h'], 1], ['BPM', T['wab_g']['bpm'], 0], ['rARKPM · win%', T['wp']['h'], 1], ['BPM · win%', T['wp']['bpm'], 0]],
                 'n': f"2007-08 to 2025-26 · t = {T['wab_g']['vsBPM']['t']} · {T['wab_g']['vsBPM']['seasonsBetter']}/19 seasons · r with BPM {f3(R['rBPM'])}"},
        'viz': {'kind': 'dist', 't': f"{s.get('qual')}+ minutes · {s['l']} · sd {sd([p['xpm'] for p in q]):.2f}", 'unit': '', 'bins': h.hist([p['xpm'] for p in q], -8, 12, 1), 'mark': 0,
                'marks': [[0, 'avg D-I']]},
        'top': {'t': f"highest ARKPM · {s.get('qual')}+ minutes · {s['l']}", 'rows': [[p['n'], p['pos'], p['tm'], p['xpm'], f"{sg(p['oxpm'])} / {sg(p['dxpm'])}", p.get('lo')] for p in top], 'dec': 1, 'sign': True},
        'foot': f"who sat out, against GBPM: rotation t = {R['sat']['A']['t']}, starters t = {R['sat']['R1']['t']} · next season team R² {f3(N['ARKPM']['team'])}, BPM {f3(N['BPM']['team'])}, GBPM {f3(N['GBPM']['team'])}",
    }}


def pxpm(h):
    R = h.J('data/cbb_xpm_research.json')['pxpm2']; PS = h.J('data/cbb_pside_research.json')['sides']
    d = h.J('static/data/cbb/pxpm.json'); s = d['seasons'][0]
    top = sorted((p for p in s['rows'] if p.get('pxpm') is not None), key=lambda p: -p['pxpm'])[:10]
    bp = R['byPair']
    return {'pARKPM (CBB)': {
        'stands': 'predictive ARKPM · CBB',
        'what': 'Projected ARKPM next season on offense and defense, from three seasons of box lines plus team and recruit ratings.',
        'use': 'The pARKPM leaders, portal and board hover. The box form feeds FV, the roster prior and the game model.',
        'f': ['(K × low-minute mean + Σ w min × BPM) / (K + Σ w min)', 'then a fit on next-season BPM: minutes, class,', 'twelve box rates, team context, recruit rating'],
        'test': {'t': 'next-season team adjusted margin · R²', 'lo': False, 'unit': '',
                 'rows': [['pARKPM, board form', R['teamR2'], 1], ['pARKPM, box form', R['v1']['teamR2'], 0], ['BPM', R['bpm']['teamR2'], 0]],
                 'n': f"walk-forward 2012-13 to 2025-26 · t = {R['vsBPM']['t']} against BPM · {R['vsBPM']['pairsBetter']}/{len(bp['pxpm'])} seasons"},
        'viz': {'kind': 'line', 't': 'team R² by season', 'x': f"season, {min(bp['pxpm'])} to {max(bp['pxpm'])}", 'y': 'R²', 'dots': 1, 'ylo': .5, 'yhi': .85,
                'series': [{'n': 'pARKPM', 'pts': [[int(y) % 100, v] for y, v in sorted(bp['pxpm'].items())]}, {'n': 'BPM', 'pts': [[int(y) % 100, v] for y, v in sorted(bp['bpm'].items())]}]},
        'top': {'t': f"highest pARKPM · {s['l']}", 'rows': [[p['n'], p['pos'], p['tm'], p['pxpm'], f"{sg(p['opx'])} / {sg(p['dpx'])}", p.get('lo')] for p in top], 'dec': 1, 'sign': True},
        'foot': f"pO-ARKPM {f3(PS['o']['pARKPM']['team'])} on team offense, O-BPM {f3(PS['o']['BPM']['team'])} · pD-ARKPM {f3(PS['d']['pARKPM']['team'])} on team defense, D-BPM {f3(PS['d']['BPM']['team'])} · player r {f3(R['playerR'])}",
    }}


def cbb_tabs(h):
    return json.load(gzip.open(h.ROOT / 'scripts/data/cbb_tabs_2026.json.gz'))


def vorx(h):
    W = cbb_tabs(h); wf = W['wfit']
    d, s = cbb_season(h, 'static/data/cbb/war.json')
    q = [p for p in s['rows'] if p.get('war') is not None and (p.get('mp') or 0) >= (s.get('qual') or 0)]
    top = sorted(q, key=lambda p: -p['war'])[:10]
    return {'CBB VORA / WAA': {
        'ab': 'VORA / WAA',
        'stands': 'wins over replacement · wins above average · CBB',
        'what': 'The wins a college player adds over a replacement D-I player (VORA) or an average one (WAA).',
        'use': 'The CBB VORA leaders, stats, portal and returning tables. It is season only.',
        'f': [f"VORA = (sARKPM + 1.4) × min / 40 × .68 × {f3(wf['wpp'], 4)}", 'WAA: the same on sARKPM alone', 'sARKPM = (ARKPM × min + 100 × mean) / (min + 100)'],
        'test': {'t': f"team wins = {f3(wf['a'], 2)} × games + team VORA",
                 'tiles': [['fit r', f3(wf['r'], 2), 'team wins'], ['team seasons', f"{wf['teams']:,}", f"{wf['years'][0]}-{str(wf['years'][1])[2:]}"]],
                 'n': f"{f3(wf['wpp'], 4)} wins a point, fit on team wins"},
        'viz': {'kind': 'dist', 't': f"{s.get('qual')}+ minutes · {s['l']}", 'unit': '', 'bins': h.hist([p['war'] for p in q], -1.5, 6, .5), 'mark': 0, 'marks': [[0, 'repl']]},
        'top': {'t': f"highest VORA · {s['l']}", 'rows': [[p['n'], p['pos'], p['tm'], p['war'], f"WAA {p['waa']:.1f}", p.get('lo')] for p in top], 'dec': 1},
        'foot': 'replacement = 1.4 below average, the 9th man · 68 possessions a 40',
    }}


def statplus(h):
    W = cbb_tabs(h); N = W['norms']
    d, s = cbb_season(h, 'static/data/cbb/war.json')
    q = [p for p in s['rows'] if (p.get('mp') or 0) >= (s.get('qual') or 0) and p.get('splus') is not None]
    top = sorted(q, key=lambda p: -p['splus'])[:10]
    return {'Stat+ (CBB)': {
        'ab': 'Stat+',
        'stands': 'ARKPM against the position · CBB',
        'what': "A player's ARKPM against his position. 100 is average and 25 points is one standard deviation.",
        'use': 'The CBB stats, VORA leaders and portal tables. The BPM version is an FV input.',
        'f': ['Stat+ = 100 + 25 × (ARKPM − position mean) / sd', ' · '.join(f"{g} {f3(N[g][0], 2)} / {N[g][1]:.2f}" for g in ('G', 'F', 'C')) + ' (mean / sd)'],
        'viz': {'kind': 'dist', 't': f"{s.get('qual')}+ minutes · {s['l']}", 'unit': '', 'bins': h.hist([p['splus'] for p in q], 25, 175, 12.5), 'mark': 100,
                'marks': [[75, '−1 sd'], [100, 'avg'], [125, '+1 sd'], [150, '+2 sd']]},
        'top': {'t': f"highest Stat+ · {s.get('qual')}+ minutes · {s['l']}", 'rows': [[p['n'], p['pos'], p['tm'], p['splus'], f"ARKPM {sg(p['xpm'])}", p.get('lo')] for p in top], 'dec': 0},
        'foot': "the tabs use last season's norms until 40 players at a position qualify",
    }}


def gamescore(h):
    d = h.J('static/data/cbb/top.json')
    s = max(d['seasons'], key=lambda s: str(s['s']))
    top = sorted((p for p in s['rows'] if p.get('gs') is not None), key=lambda p: -p['gs'])[:10]
    W = [['PTS', 1], ['STL', 1], ['AST', .7], ['BLK', .7], ['ORB', .7], ['FGM', .4], ['DRB', .3], ['FT missed', -.4], ['PF', -.4], ['FGA', -.7], ['TOV', -1]]
    day = lambda p: (p.get('sub') or '').split('·')[-1].strip()
    return {'Game Score': {
        'ab': 'GmSc',
        'stands': "Hollinger's game score · CBB",
        'what': "One number for a player's box score in a single game.",
        'use': 'The CBB top performers tab. It is not in any model, since every FV and xARKPM test of it failed.',
        'f': ['PTS + .4 FGM − .7 FGA − .4 (FTA − FTM)', '+ .7 ORB + .3 DRB + STL + .7 AST + .7 BLK − .4 PF − TOV'],
        'viz': {'kind': 'bars', 't': 'what one of each is worth', 'unit': '', 'rows': W},
        'top': {'t': f"best games · {s['l']}" + (f" · {s['games']:,} games" if s.get('games') else ''), 'rows': [[p['n'], f"{p['pts']} pts", p['tm'], p['gs'], day(p), p.get('lo')] for p in top], 'dec': 1},
    }}


def standouts(h):
    d = h.J('static/data/cbb/breakouts.json'); s = d['seasons'][0]
    q = [p for p in s['rows'] if p.get('xup') is not None and (p.get('mp') or 0) >= 100]
    top = sorted(q, key=lambda p: -p['xup'])[:10]
    return {'Standouts (CBB)': {
        'ab': 'Standouts',
        'stands': 'first and second-year players over projection · CBB',
        'what': 'First and second-year players who are playing above their preseason projection.',
        'use': 'The CBB standouts tab, with ARKPM over x, minutes, usage and FV gains beside it.',
        'f': ['xARKPM up = live xARKPM − preseason xARKPM', 'ARKPM over x = ARKPM to date − preseason xARKPM'],
        'viz': {'kind': 'dist', 't': f"xARKPM up · 100+ minutes · {len(q)} players · {s['l']}", 'unit': '', 'bins': h.hist([p['xup'] for p in q], -4, 8, .5), 'mark': 0,
                'marks': [[0, 'as projected']]},
        'top': {'t': f"largest xARKPM up · 100+ minutes · {s['l']}", 'rows': [[p['n'], p.get('sub') or '', p['tm'], p['xup'], f"{p['mp']} min", p.get('lo')] for p in top], 'dec': 1, 'sign': True},
        'foot': 'in the FV tests the VORA, minutes and usage gains all fail',
    }}


def returning(h):
    d = h.J('data/cbb_teamtabs.json'); R, T = d['views']['returning']['rows'], d['views']['talent']['rows']
    top = sorted((t for t in T if t.get('tal') is not None), key=lambda t: -t['tal'])[:10]
    v = [t['rmin'] for t in R if t.get('rmin') is not None]
    return {'Returning / talent (CBB)': {
        'ab': 'Returning / talent',
        'stands': 'returning production and roster talent · CBB',
        'what': "Team tables for how much of last season's minutes and VORA is back, and how the roster grades.",
        'use': 'The CBB returning and team talent tabs.',
        'f': ['Ret Min% = last season\'s minutes still on the roster', 'Talent = mean FV of the top 8 · xNBA = Σ NBA%', 'TvE = talent rank − ARK rank'],
        'viz': {'kind': 'dist', 't': f"Ret Min% · {len(v)} teams · {d['label']} · median {sorted(v)[len(v) // 2]:.0f}%", 'unit': '', 'bins': h.hist(v, 0, 100, 10), 'mark': 50, 'marks': [[50, 'half back']]},
        'top': {'t': f"highest Talent · {d['label']}", 'rows': [[t['t'], t.get('cf') or '', t['ab'], t['tal'], f"xNBA {t['xnba']:.1f}", t.get('lg')] for t in top], 'dec': 1},
        'foot': "returning teammates' VORA and teammates' recruiting pass for xARKPM and fail for FV",
    }}


def peak(h):
    T = h.J('data/cbb.json')['fvTable']
    P = h.J('static/data/cbb-past.json'); c = {k: i for i, k in enumerate(P['cols'])}
    best = {}
    for r in P['rows']:
        m = re.match(r'peak ARKPM ([+-]?[\d.]+)', r[c['role']] or '')
        if m and (r[c['name']] not in best or r[c['season']] > best[r[c['name']]][0][c['season']]):
            best[r[c['name']]] = (r, float(m.group(1)))
    top = sorted(best.values(), key=lambda x: -x[1])[:10]
    pts = [[t['fv'], t['xpmLo']] for t in T if t.get('xpmLo') is not None]
    return {'Peak ARKPM (CBB scale)': {
        'ab': 'Peak ARKPM',
        'stands': 'the CBB FV target · NBA ARKPM',
        'what': "The mean of a career's best three NBA ARKPM seasons, each shrunk toward −2 by 500 minutes.",
        'use': 'The outcome the CBB FV model is fit to, and the ARKPM column of the CBB FV chart.',
        'f': ['peak ARKPM = mean of his best three NBA seasons', 'each season = (ARKPM × MP − 2 × 500) / (MP + 500)', 'a band starts where as many careers reached the ARKPM as the role'],
        'viz': {'kind': 'line', 't': 'where each FV band starts', 'x': 'FV', 'y': 'peak ARKPM', 'dots': 1, 'ref': 0, 'series': [{'n': 'band floor', 'pts': pts}],
                'marks': [[50, '50']]},
        'top': {'t': f"highest peak ARKPM · college seasons {min(r[c['season']] for r in P['rows'])} on", 'rows': [[r[c['name']], f"drafted {r[c['draft']]}" if r[c['draft']] else '', r[c['team']], x, f"FV {r[c['outcome']]}"] for r, x in top], 'dec': 1, 'sign': True},
        'foot': ' · '.join(f"FV {t['fv']}: {t['role']}" for t in T if t['fv'] in (70, 50, 40)),
    }}


def college_ovr_cbb(h):
    """College OVR (CBB, scripts/cbb_ovr.py): the rate test from res_cbb.json, OVR by board position and the top ten from the card file"""
    R = h.J('scripts/research/college_ovr_jan01/res_cbb.json'); A, P = R['arms'], R['pairs']
    d = h.J('static/data/ovr/cbb.json')
    B = h.J('static/data/cbb-all.json'); c = B['cols']
    info = {(r[c.index('name')], r[c.index('team')]): dict(zip(c, r)) for r in B['rows']}
    top = []
    for p in d['p'][:10]:
        r = info.get((p[0], p[1]), {})
        top.append([p[0], r.get('pos') or '', p[1], p[2], f"pARKPM {p[3]:+.1f}", r.get('logo')])
    v = [p[2] for p in d['p']]
    return {'College OVR (CBB)': {
        'stands': 'ARK overall · 0-99 · college basketball',
        'what': 'A grade of the college production we expect from a player next season.',
        'use': 'The OVR column on the CBB board and the OVR tile on CBB player cards.',
        'f': ["rate = pARKPM · a newcomer's xARKPM until he plays", 'one order for every position',
              'OVR on the pro scale · 80 = 4th best on an average D-I team'],
        'test': {'t': "next season's ARKPM · squared error", 'lo': True, 'unit': '',
                 'rows': [["board pARKPM", round(A['px2']['mse'], 2), 1], ['core pARKPM', round(A['px']['mse'], 2), 0], ["this season's ARKPM", round(A['xpm']['mse'], 2), 0]],
                 'n': f"seasons {R['seasons'][0] - 1}-{str(R['seasons'][-1])[2:]} held out · t = {P['px2_vs_px']['t']} · {P['px2_vs_px']['better']} of {P['px2_vs_px']['of']}"},
        'viz': {'kind': 'dist', 't': f"OVR · {len(v)} D-I players", 'unit': '', 'bins': h.hist(v, 50, 100, 5), 'mark': 80, 'marks': [[80, '4th best on an average team']]},
        'top': {'t': f"D-I · OVR for {d['label']}", 'rows': top, 'dec': 0},
        'foot': f"r with next season's ARKPM {A['xpm']['r']:.2f} to {A['px2']['r']:.2f} · FV is not an input".replace('0.', '.'),
    }}


def cards(h):
    out = {}
    for fn in (sides, axpm, proj3y, proj, matchups, contract, xaav, payroll, surplus, builder, xxpm, cbb_sides, rxpm, pxpm, vorx, statplus, gamescore, standouts, returning, peak, college_ovr_cbb):
        try:
            out.update(fn(h))
        except Exception as e:   # one odd file skips its card, not the run
            print(f'  value_bk: skipped {fn.__name__}: {type(e).__name__}: {e}')
    terms = {e['term'] for s in h.J('data/library.json')['sections'] for e in s['entries']}
    for k in [k for k in out if k not in terms]:
        print(f'  value_bk: no glossary entry yet for {k}, card held back')
        out.pop(k)
    return out
