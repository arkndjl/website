# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Explainer cards for the hockey, soccer, tennis and Counter-Strike value terms (Process > Metrics > player value).

Run by scripts/glossary_gfx.py: cards(h) -> {term: card}. Every number is read from a fit, research or board file at
build time. A card whose file is missing or has changed shape is skipped with a warning, the rest still build.
"""
import math

AUDIT = 'scripts/research/metric_audit_nov24/tennis/results.json'


def _f3(v):
    return f'{v:.3f}'.replace('0.', '.', 1)


def _r(xs, ys):
    n = len(xs); mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    return sxy / math.sqrt(sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys))


# ---------------------------------------------------------------- hockey
def gsax(h):
    S = h.seasons('static/data/nhl-war/20*.json')
    G = [[p for p in d['players'] if p.get('grp') == 'G' and p.get('gsax') is not None] for d in S]
    rows = [dict(p, lab=d['label']) for d, g in zip(S, G) for p in g]
    xs, ys = [], []
    for a, b in zip(G, G[1:]):
        nxt = {p['id']: p for p in b}
        for p in a:
            q = nxt.get(p['id'])
            if q and p['toi'] >= 1000 and q['toi'] >= 1000:
                xs.append(p['gsax'] / p['toi']); ys.append(q['gsax'] / q['toi'])
    last = [p['gsax'] for p in G[-1] if p['toi'] >= 1000]
    return {
        'stands': 'goals saved above expected · NHL',
        'what': 'The goals a goalie stopped beyond what the shots he faced should have scored, on MoneyPuck xG.',
        'use': 'Goalie value in NHL WAR and the Vezina race, and the goalie input of the NHL game model.',
        'f': ['GSAx = xG faced − goals allowed', 'goalies tab: GSAx a game, shrunk'],
        'test': {'t': 'GSAx a 60, one season against the next',
                 'tiles': [['r', _f3(_r(xs, ys)), 'year to year'], ['goalie pairs', f'{len(xs):,}', '1,000+ min both seasons']],
                 'n': f"computed from the season files · {S[0]['label']} to {S[-1]['label']}"},
        'viz': {'kind': 'dist', 't': f"goalies 1,000+ min · {S[-1]['label']}", 'unit': '',
                'bins': h.hist(last, -25, 35, 5), 'mark': 0, 'marks': [[0, 'expected']]},
        'top': {'t': f"best season per goalie · {h.span(S[0]['label'], S[-1]['label'])}",
                'rows': [[p['n'], p['lab'], p['tm'], p['gsax']] for p in h.best(rows, 'gsax')], 'dec': 1, 'sign': True},
        'foot': 'xG from MoneyPuck · a small year to year r is why the shown rate is shrunk',
    }


def nhle(h):
    d = h.J('data/hockey_nhle.json'); f, t = d['factors'], d['test']
    b = h.J('data/hockey.json')
    lg = [k for k in ('KHL', 'SHL', 'AHL', 'Liiga', 'NCAA', 'OHL', 'WHL', 'USHL', 'QMJHL', 'MHL') if k in f]
    top = sorted((p for p in b['board'] if p.get('nhle') is not None), key=lambda p: -p['nhle'])[:10]
    dr = t['pairs']['draft']
    return {
        'stands': 'NHL equivalent · hockey prospects',
        'what': "A prospect's points translated to an 82-game NHL season at his league's fitted factor.",
        'use': 'The production input of the hockey FV model, and the NHLe column on the prospects board.',
        'f': ['NHLe = points a game × league factor × 82', 'factor = what a point there is worth in the NHL at the same age'],
        'test': {'t': 'draft FV model error with each set of factors · MSE', 'lo': True, 'unit': '',
                 'rows': [['fitted, league pairs', dr['mse'], 1], ['fixed effects', t['fe']['draft']['mse'], 0], ['published', dr['mseHand'], 0]],
                 'n': f"class left out · {dr['wins']} of {dr['of']} classes · t = {dr['t']}"},
        'viz': {'kind': 'bars', 't': 'league factor', 'unit': '', 'rows': [[k, f[k]] for k in lg]},
        'top': {'t': f"highest NHLe on the {b['year']} draft board", 'rows': [[p['name'], p['club'], p['league'], p['nhle']] for p in top], 'dec': 1},
        'foot': f"{d['players']:,} picks' careers since 2008 · {d['lines']:,} club seasons · thin leagues stay near the published factor",
    }


def nhle_plus(h):
    d = h.J('data/alltime.json')['hkp']['players']
    era = d['era']
    ser = [{'n': {'F': 'forwards', 'D': 'defencemen'}[pos],
            'pts': [[a, round(math.exp(era[f'{pos}{a}']['mu']) - 5, 1)] for a in range(16, 22) if f'{pos}{a}' in era]} for pos in ('F', 'D')]
    return {
        'stands': 'NHLe plus · hockey prospects', 'ab': 'NHLe+',
        'what': 'NHLe against drafted prospects of his age and position that season. 100 is average and 25 points is one SD.',
        'use': 'The all-time prospect seasons, where a 16-year-old defenceman and a 20-year-old forward share one scale.',
        'f': ['NHLe+ = 100 + 25 × (x − mean) / SD', 'x = ln(NHLe + 5) · mean and SD of his age, position and season'],
        'viz': {'kind': 'line', 't': 'average NHLe of a drafted prospect, by age', 'x': 'age on Dec 31', 'y': 'NHLe', 'series': ser, 'dots': 1, 'ylo': 0},
        'top': {'t': f"best seasons · drafted skaters {d['from'] + 1}-{d['to']}",
                'rows': [[p['n'], f"age {p['age']}", p['tm'], p['v'], f"NHLe {p['raw']:.1f}"] for p in d['peak'][:10]], 'dec': 0},
        'foot': f"{d['n']:,} seasons outside the NHL at 20+ games, ages 16-21",
    }


def mwar(h):
    d = h.J('static/data/next-up/nhl.json')
    R = [p for p in d['rows'] if p.get('x') is not None]
    top = sorted(R, key=lambda p: -p['x'])[:10]
    return {
        'stands': 'Marcel WAR a 1,000 minutes · NHL', 'ab': 'mWAR/1k',
        'what': 'His WAR a 1,000 minutes over this season and the two before, weighted 5 / 4 / 3 and shrunk to replacement.',
        'use': 'The current-level column on NHL next up, beside the breakout odds and the ceiling.',
        'f': ['mWAR/1k = 1,000 × Σ w WAR / (Σ w MIN + 1,000)', 'w = 5 / 4 / 3, newest season first'],
        'viz': {'kind': 'dist', 't': f"skaters on next up · {d['season']}", 'unit': '', 'bins': h.hist([p['x'] for p in R], -2.5, 2, .25), 'mark': 0, 'marks': [[0, 'repl']]},
        'top': {'t': f"highest on next up · {d['season']}", 'rows': [[p['n'], p['pos'], p['tm'], p['x'], f"BO {round(p['p'] * 100)}%"] for p in top], 'dec': 2},
        'foot': 'next up lists skaters who have never had a season over the bar',
    }


# ---------------------------------------------------------------- soccer
def tgar(h):
    f = h.J('data/soccer_prospects_fit.json'); d = h.J('data/soccer_prospects.json')
    cuts = sorted(f['cuts'])
    ser = [{'n': n, 'pts': [[c[0], c[i]] for c in cuts]} for i, n in ((4, 'F'), (3, 'M'), (2, 'D'), (1, 'GK'))]
    top = sorted(d['past'], key=lambda r: -r['peak'])[:10]
    return {
        'stands': 'team-share GAR · soccer prospects',
        'what': "A prospect's share of his club's strength by minutes, in goals over a replacement side.",
        'use': 'The outcome the soccer FV model is fit to, and the production column on the prospects board.',
        'f': ['tGAR = MIN / 90 × (club rating − repl) / 11', f"repl = {f['repl']} goals a match · peak = best three seasons at {f['peakAges'][0]}-{f['peakAges'][1]}"],
        'viz': {'kind': 'line', 't': 'peak tGAR at each FV line, by position', 'x': 'outcome FV', 'y': 'peak tGAR', 'series': ser, 'dots': 1, 'ylo': 0},
        'top': {'t': f"highest peak tGAR · club and season when graded · {f['cohorts'][0]}-{f['cohorts'][1]}",
                'rows': [[p['name'], p['club'] or '', f"{p['pos']} · {p['season']}", p['peak'], f"FV {p['out']}"] for p in top], 'dec': 1},
        'foot': 'club rating = goals a match against an average big-five club',
    }


def xmv(h):
    f = h.J('data/soccer_mv_fit.json'); M, G = f['models'], f['gapTest']
    lab = {'09-15': 'Sep 15', '10-24': 'Oct 24', '01-15': 'Jan 15', '04-01': 'Apr 1', '07-01': 'Jul 1'}
    keys = [k for k in lab if k in M]
    S = h.seasons('static/data/soccer-war/20*.json', last_complete=False)[-1]
    P = sorted((p for p in S['players'] if p.get('xmv') is not None), key=lambda p: -p['xmv'])[:10]
    g = G['10-24']
    return {
        'stands': 'expected market value · soccer',
        'what': 'What a player should be worth from his play, age, minutes, league and club, with no market price used.',
        'use': 'The xMV and gap columns on soccer player value and rookies. The gap to Transfermarkt leads its next move.',
        'f': ['ln value = ridge(GAR × 3 seasons, minutes, age,', 'position, league, club, internationals, Europe)'],
        'test': {'t': "gap to TM on TM's move by season end · October snapshot",
                 'tiles': [['slope', _f3(g['slope']), 'by season'], ['t', f"{g['tSeasons']}", f"{g['positive']} seasons"],
                           ['top fifth', f"{g['moveTopFifth']:+.2f}".replace('0.', '.'), 'ln value move']],
                 'n': f"{g['n']:,} player snapshots · {f['seasons'][0]}-{f['seasons'][1]}"},
        'viz': {'kind': 'bars', 't': 'held-out R² on ln TM value, by snapshot', 'unit': '',
                'rows': [[lab[k], M[k]['heldR2']] for k in keys] + [['age, league, pos', M[keys[-1]]['baseR2'], 0]]},
        'top': {'t': f"highest xMV · {S['label']}", 'rows': [[p['n'], p['team'].replace('Manchester ', 'Man '), p['pos'], p['xmv'], f"TM {p['mv']:g}" if p.get('mv') else ''] for p in P], 'dec': 1},
        'foot': 'season left out · values in EUR millions',
    }


def sv_soccer(h):
    f = h.J('data/soccer_sv_fit.json')
    S = h.seasons('static/data/soccer-war/20*.json')
    rows = [dict(p, lab=d['label']) for d in S for p in d['players'] if p.get('svar') is not None]
    last = [p['svar'] for p in S[-1]['players'] if (p.get('min') or 0) >= 900 and p.get('svar') is not None]
    return {
        'stands': 'ARK season value above replacement (formerly SVAR) · soccer', 'ab': 'ARKSVAR',
        'what': "This season's goals over replacement from this season alone. ARKSV is the rate a 90, ARKSVAR the total.",
        'use': 'The descriptive value on the soccer leaders, rookies, all-time and conviction awards. The models keep GAR.',
        'f': ['ARKSV = xG part + finishing + saves − repl, a 90', 'ARKSVAR = ARKSV × MIN / 90',
              f"finishing × min / (min + {f['kFin']:,}) · saves × min / (min + {f['kGk']:,})"],
        'test': {'t': "players summed to the side's goal difference, same season · R²", 'lo': False, 'unit': '',
                 'rows': [['ARKSVAR', f['r2Gd'], 1], ['GAR', f['r2GarGd'], 0]],
                 'n': f"{f['teamSeasons']:,} team seasons · {f['seasons'][0] - 1}-{f['seasons'][1]}"},
        'viz': {'kind': 'dist', 't': f"900+ minutes · {S[-1]['label']}", 'unit': '', 'bins': h.hist(last, -4, 14, 1), 'mark': 0, 'marks': [[0, 'repl']]},
        'top': {'t': f"best ARKSVAR season per player · {h.span(rows[0]['lab'], S[-1]['label'])}",
                'rows': [[p['n'], p['team'].replace('Manchester ', 'Man '), p['lab'], p['svar'], f"ARKSV {p['sv']:.2f}"] for p in h.best(rows, 'svar')], 'dec': 1},
        'foot': f"xG part scaled × {f['scale']:.3f} so a side's players add up to its xG difference",
    }


def fotmob(h):
    f = h.J('data/soccer_fm_gar_fit.json'); T = f['test']; fr = T['freeze']
    xs = ('0.25', '0.5', '0.75')
    ser = [{'n': n, 'pts': [[float(x), fr[f'sv_{x}']['rmse'][c]] for x in xs]}
           for c, n in (('C0', 'total'), ('C1', 'rate'), ('C2', 'FotMob'), ('C3', 'blend'))]
    q = fr['sv_0.75']
    return {
        'stands': 'the FotMob stand-in · soccer', 'ab': 'GAR · ARKSVAR',
        'what': "A player's GAR and ARKSVAR estimated from FotMob's season lists while Understat trails a league's results.",
        'use': 'The soccer value columns, awards, xMV and projections in a league where Understat is a round behind.',
        'f': ['rate = w × frozen Understat + (1 − w) × FotMob', 'w = a × min / (min + k) · total = rate × FotMob minutes'],
        'test': {'t': 'FotMob estimate against the Understat value a 90, season left out',
                 'tiles': [['GAR', _f3(T['r']['gar']), 'r'], ['ARKSV', _f3(T['r']['sv']), 'r'], ['blend t', f"{q['t_C3_vs_C1']:.1f}", 'vs frozen rate']],
                 'n': f"{q['n']:,} player seasons · {T['seasons'][0] - 1}-{T['seasons'][-1]}"},
        'viz': {'kind': 'line', 't': 'ARKSVAR RMSE, Understat frozen', 'x': 'share of season seen', 'y': 'RMSE',
                'series': ser, 'dots': 1, 'ylo': 0, 'yhi': 2, 'xlo': .2, 'xhi': .8},
        'foot': f"blended in while Understat is up it adds nothing: team R² {_f3(T['blendUp']['r2Blend'])} against {_f3(T['blendUp']['r2Understat'])}",
    }


def agar(h):
    a = h.J('scripts/research/port_nov23/soccer/agar.json'); d = h.J('static/data/rookies/soccer.json')
    R = [dict(p, lab=s['l']) for s in d['seasons'] for p in s['rows'] if p.get('agar90') is not None and (p.get('min') or 0) >= 900]
    return {
        'stands': 'age-adjusted GAR a 90 · soccer', 'ab': 'aGAR/90',
        'what': "A first-season player's GAR a 90 with a credit for each year he is under 21 and a charge for each year over.",
        'use': 'The rate column on soccer rookies, where a 19-year-old and a 25-year-old debut in the same class.',
        'f': [f"aGAR/90 = GAR/90 − {str(a['b_all']).lstrip('0')} × (age − 21)"],
        'test': {'t': 'order of GAR a 90 over the next two seasons · Spearman', 'lo': False, 'unit': '',
                 'rows': [['aGAR/90', round(a['spearman_agar'], 3), 1], ['GAR/90', round(a['spearman_raw'], 3), 0]],
                 'n': f"season left out · {a['n']:,} rookies · {a['won']} seasons · t = {a['t']}"},
        'viz': {'kind': 'bars', 't': 'credit a year × 100, each season left out', 'unit': '',
                'rows': [[f"{int(y) - 1}-{y[2:]}", round(b * 100, 2)] for y, b in sorted(a['b_loso'].items())]},
        'top': {'t': f"best rookie seasons, 900+ minutes · {d['seasons'][-1]['l']} to {d['seasons'][0]['l']}",
                'rows': [[p['n'], p['tm'], p['lab'], p['agar90'], f"age {p['age']:.0f}"] for p in h.best(R, 'agar90')], 'dec': 3},
        'foot': 'rookie = first season in a big-five league, 2015-16 on',
    }


# ---------------------------------------------------------------- tennis
def _tour(h):
    t = h.J('data/tennis.json')['tours']
    return [dict(p, tour=k.upper()) for k in ('atp', 'wta') for p in t[k]['players']]


def elo(h):
    A = h.J(AUDIT)['metrics']; d = h.J('data/tennis_prospects.json')
    B = [dict(p, tour=k.upper()) for k in ('atp', 'wta') for p in d[k]['board'] if p.get('ep') is not None]
    top = sorted(B, key=lambda p: -p['ep'])[:10]
    pr = lambda k: A[k]['predict']['r2']
    return {
        'stands': 'Elo against his age · tennis', 'ab': 'Elo+',
        'what': 'A rating from every pro match since 1991 at every level. Elo+ sets it against players his own age.',
        'use': 'The tennis prospects board and the lead driver of tennis FV. The ARK Ranking shows the game model\'s Elo.',
        'f': ['K = 250 / (matches + 5)^0.4 · Slams × 1.1', 'Elo+ = 100 + 25 × (Elo − age mean) / age SD'],
        'test': {'t': "next season's tour matches · McFadden R²", 'lo': False, 'unit': '',
                 'rows': [['game model Elo', pr('elo'), 1], ['Elo, this K', pr('elo538'), 1], ['serve + return', pr('pts'), 0], ['official rank', pr('rank'), 0], ['win %', pr('winpct'), 0]],
                 'n': f"Dec 31 rating · {A['elo']['predict']['n']:,} matches 2012-26"},
        'viz': {'kind': 'dist', 't': f"Elo+ on the prospect boards · {d['season']}", 'unit': '', 'bins': h.hist([p['ep'] for p in B], 60, 220, 10), 'mark': 100, 'marks': [[100, 'age avg']]},
        'top': {'t': f"highest Elo+ · born {d['born'][:4]} on", 'rows': [[p['name'], f"age {p['age']:.1f}", p['tour'], p['ep'], f"Elo {p['elo']}"] for p in top], 'dec': 0},
        'foot': 'same-age pool = players with 20+ pro matches',
    }


def spw(h):
    A = h.J(AUDIT)['metrics']; P = _tour(h)
    R = [p for p in P if p.get('spwp') is not None and p.get('rpwp') is not None and (p.get('rk') or 999) <= 100]
    ser = [{'n': t, 'pts': [[p['spwp'], p['rpwp']] for p in R if p['tour'] == t]} for t in ('ATP', 'WTA')]
    top = sorted((p for p in R if p['tour'] == 'ATP'), key=lambda p: -p['spwp'])[:5] + sorted((p for p in R if p['tour'] == 'WTA'), key=lambda p: -p['spwp'])[:5]
    TR = h.J('scripts/research/arkmetrics_dec17/tennis/results.json'); S1 = TR['S']['S1_table']
    return {
        'stands': 'serve points won plus · tennis', 'ab': 'SPW+',
        'what': 'Serve and return points won over an average top-100 player, in points a 100, adjusted for the opponent.',
        'use': 'The tennis serve and return tabs. xHold and xBreak turn the same ratings into games held and broken.',
        'f': ['SPW+ = serve side of ARKPA − top-100 mean', 'xHold = P(hold) at base + SPW+, game chain'],
        'test': {'t': "next season's serve points won · r", 'lo': False, 'unit': '',
                 'rows': [['SPW+ / RPW+', S1['pa_decay']['r'], 1], ['Kalman ratings', S1['kalman']['r'], 0], ['SPW and RPW raw', S1['raw']['r'], 0]],
                 'n': f"Dec 31 of each season · {TR['seasons'][0]}-{str(TR['seasons'][-1])[2:]} · log loss a point {S1['kalman']['ll']:.4f} to {S1['pa_decay']['ll']:.4f}"},
        'viz': {'kind': 'line', 't': 'ARK top 100, each tour', 'x': 'SPW+', 'y': 'RPW+', 'series': ser, 'dots': 2, 'ref': 0},
        'top': {'t': 'highest SPW+ in the ARK top 100, five a tour', 'rows': [[p['n'], f"xHold {p['xhold']:.1f}%", p['tour'], p['spwp'], f"RPW+ {p['rpwp']:+.1f}"] for p in top], 'dec': 1, 'sign': True},
        'foot': 'hard court · against an average top-100 opponent',
    }


def pa_tennis(h):
    A = h.J(AUDIT)['metrics']; P = [p for p in _tour(h) if p.get('rpa') is not None and (p.get('rk') or 999) <= 100]
    top = sorted((p for p in P if p['tour'] == 'ATP'), key=lambda p: -p['rpa'])[:5] + sorted((p for p in P if p['tour'] == 'WTA'), key=lambda p: -p['rpa'])[:5]
    dh = lambda k: A[k]['describe_held']['r2']
    return {
        'stands': 'ARK points added (formerly PA) · tennis', 'ab': 'ARKPA / rARKPA',
        'what': 'The points a 100 a player wins over an average top-100 player against the same opponents.',
        'use': 'The points columns on the tennis ARK Ranking and stats tabs, and pARKPA is the points term inside ARK.',
        'f': ['ARKPA = serve points won − expected', '+ return points won − expected', 'rARKPA = 100 × ARKPA / (points + 300), last 52 weeks'],
        'test': {'t': "held-out half of the same season's matches · McFadden R²", 'lo': False, 'unit': '',
                 'rows': [['pARKPA', dh('ppa'), 1], ['ARK', dh('ark'), 0], ['rARKPA', dh('rpa'), 0], ['Elo', dh('elo'), 0], ['WAR', dh('war'), 0]],
                 'n': f"{A['ppa']['describe_held']['n']:,} matches 2012-26"},
        'viz': {'kind': 'dist', 't': 'rARKPA · ARK top 100, both tours', 'unit': '', 'bins': h.hist([p['rpa'] for p in P], -4, 10, 1), 'mark': 0, 'marks': [[0, 'top-100 avg']]},
        'top': {'t': 'highest rARKPA in the ARK top 100, five a tour', 'rows': [[p['n'], f"pARKPA {p['ppa']:+.1f}", p['tour'], p['rpa']] for p in top], 'dec': 1, 'sign': True},
        'foot': 'expected = what an average server or returner wins against that opponent\'s rating',
    }


def svplus(h):
    at = h.J('data/alltime.json')
    pk = sorted([dict(p, tour=k.upper()) for k in ('atp', 'wta') for p in at[k]['players']['peak']], key=lambda p: -p['v'])
    a = at['atp']['players']
    return {
        'stands': 'ARK season value plus (formerly SV+) · tennis', 'ab': 'ARKSV+',
        'what': "A season's ARKSV against its own year. 100 is that year's #20 and 25 points is one SD of the year's top 100.",
        'use': 'The tennis all-time seasons and careers, so a 1977 season and a 2025 season read on one scale.',
        'f': ["ARKSV+ = 100 + 25 × (ARKSV − the year's #20) / SD", "SD of the year's top 100 · years with 20+ matches"],
        'viz': {'kind': 'dist', 't': f"the {len(pk)} best seasons on the all-time lists", 'unit': '', 'bins': h.hist([p['v'] for p in pk], 110, 230, 10), 'mark': 100},
        'top': {'t': f"best ARKSV+ seasons, both tours · {a['from']}-{a['to']}", 'rows': [[p['n'], str(p['y']), p['tour'], p['v'], f"ARKSV {p['raw']:.1f}"] for p in pk[:10]], 'dec': 0},
        'foot': "replacement = the year's 101st to 150th by year-end Elo",
    }


# ---------------------------------------------------------------- Counter-Strike
def cs_value(h):
    v = h.J('data/cs2_value.json'); f = v['fit']; c = f['curve']; fe = f['fees']
    nm = {"five's rating (live)": "five's ARKRWA", 'VRS points': 'VRS points', 'rating + VRS points': 'both'}
    B = sorted((p for p in h.J('data/cs2_players.json')['board'] if p.get('xtv')), key=lambda p: -p['xtv'])[:10]
    py = sorted((float(k), u / 1e6) for k, u in f['prizeYr'].items())
    return {
        'stands': 'expected market and transfer value · CS2', 'ab': 'xMV · xTV',
        'what': 'xMV is the prize money a player adds over a replacement for two seasons. xTV prices it on reported buyouts.',
        'use': 'The Counter-Strike transfer values, team values and signings tabs. Team value sums the five.',
        'f': ["prize a year = Poisson(five's mean ARKRWA, squared)", f"xTV = {fe['A']:.2f} × xMV · repl = tier-1 mean − {fe['q']:g} SD"],
        'test': {'t': "a roster's prize money over the next 182 days · deviance explained", 'lo': False, 'unit': '',
                 'rows': [[nm.get(t['name'], t['name']), t['d2'], 1 if 'live' in t['name'] else 0] for t in c['tests']],
                 'n': f"held out {c['held'][0][:7]} on · {c['nTest']:,} roster snapshots"},
        'viz': {'kind': 'line', 't': 'prize money a year · $ millions', 'x': "five's ARKRWA over tier-1 mean", 'y': '$M',
                'series': [{'n': 'prize curve', 'pts': [[a, round(b, 3)] for a, b in py]}], 'dots': 1, 'ylo': 0},
        'top': {'t': f"highest xTV · $ millions · {v['asof'][:10]}", 'rows': [[p['n'], f"ARKRWA {p['rwa']:+.2f}", p['tm'], p['xtv'] / 1e6, f"xMV {p['xmv'] / 1e6:.2f}"] for p in B], 'dec': 2},
        'foot': f"priced on {fe['n']} reported buyouts · leaving one out the typical miss is × {fe['loo'][0]['fx']:.2f}",
    }


def rar(h):
    d = h.J('data/cs2_players.json'); B = [p for p in d['board'] if p.get('rar') is not None]
    top = sorted(B, key=lambda p: -p['rar'])[:10]
    return {
        'stands': 'rounds above replacement · CS2', 'ab': 'RAR',
        'what': 'The rounds a player won over a replacement pro across the last year, from that year\'s maps alone.',
        'use': 'The season total on the CS2 player board and all-time list. RAA is the same count against average on 1NT.',
        'f': ['RAR = (season ARKRWA − repl) × rounds / 100', 'RAA = season ARKRWA × rounds / 100'],
        'viz': {'kind': 'dist', 't': f"player board · last year to {d['asof'][:10]}", 'unit': '', 'bins': h.hist([p['rar'] for p in B], 0, 300, 25), 'mark': 0, 'marks': [[0, 'repl']]},
        'top': {'t': 'most rounds above replacement · last year', 'rows': [[p['n'], f"{p['maps']} maps", p['tm'], p['rar'], f"ARKRWA {p['rwa']:+.2f}"] for p in top], 'dec': 1},
        'foot': 'replacement = the median active pro with 1,000+ rounds · no recency weight, no shrink',
    }


def plus_cs(h):
    d = h.J('data/esea.json'); b = d['plusBase']
    P = [p for p in d['players'] if p.get('duelPlus') is not None]
    key = {'entry': ('entryPlus', 'Entry+'), 'AWPer': ('awpPlus', 'AWP+'), 'support': ('utilPlus', 'Util+'), 'lurker': ('clutchPlus', 'Clutch+')}
    rows = []
    for p in sorted(P, key=lambda p: -p['maps']):
        k, lab = key.get(p.get('role'), ('duelPlus', 'Duel+'))
        rows.append([p['name'], p.get('role') or '', f"{p['maps']} maps", p['duelPlus'], f"{lab} {p[k]}" if p.get(k) is not None and k != 'duelPlus' else ''])
    R = h.J('research/plus_nov30.json'); S, Cf = R['pick']['stats'], R['confirm']['stats']
    # the held-out test: each stat's shipped form against the form it replaced (first half of a player's league maps -> second half)
    trs = []
    for k in ['Entry+', 'Duel+', 'Multi+', 'Clutch+', 'Util+', 'AWP+', 'Surv+']:
        v = R['ship'].get(k); new = S[k]['variants'][v] if v else None
        trs.append([k, f"{S[k]['board']['r']:.3f}".lstrip('0'), f"{new['r']:.3f}".lstrip('0') if new else 'kept', f"t {new['t']:.2f}" if new else ''])
    return {
        'stands': 'role indices · CS2', 'ab': 'Plus stats',
        'what': 'Seven indices of what a player does in a round on official maps, each against the Main players of the last three seasons.',
        'use': 'The 1NT player tables, the role matchups in the match preview, and the caster hub.',
        'f': ['index = 100 + 10 × z of its parts against Main', 'most are shrunk toward average by 150 rounds'],
        'test': {'t': 'first half of a player\'s league maps predicting his second half · Main',
                 'tiles': [['players', f"{R['pick']['players']['test']:,}", 'Main, 200+ rounds a half'], ['confirmed on', f"{R['confirm']['players']['test']:,}", 'Advanced + Intermediate'], ['changed', f"{sum(1 for v in R['ship'].values() if v)} of 7", 'AWP+ kept']],
                 'n': f"{b['players']:,} Main players behind the averages · ESEA archive, no pugs"},
        'viz': {'kind': 'bars', 'txt': 1, 't': 'held-out r, the old form to the new one',
                'rows': [[r[0], f"{r[1]} to {r[2]} · {r[3]}" if r[3] else f"{r[1]} kept"] for r in trs]},
        'top': {'t': f"1NT · season {d['season']} · Duel+", 'rows': rows[:10], 'dec': 0},
        'foot': 'official maps only · a new form ships at t >= 2 on Main and on Advanced + Intermediate',
    }


def mvp_cs(h):
    d = h.J('data/esea.json')
    P = sorted((p for p in d['players'] if p.get('mapMvps') or p.get('seriesMvps')), key=lambda p: (-(p.get('mapMvps') or 0) - (p.get('seriesMvps') or 0), -p['maps']))
    maps = sum(len([x for x in m.get('maps') or [] if x.get('mvp')]) for m in d['matches'])
    ser = [m for m in d['matches'] if m.get('smvp')]
    rows = []
    for m in reversed(ser):
        s = m['smvp']
        rows.append([s['name'], m['opp']['name'], '', s.get('rating') if s.get('rating') is not None else s.get('rwa'), f"{s['k']}-{s['d']}"])
    return {
        'stands': 'map and series awards · 1NT', 'ab': 'MVP',
        'what': 'The 1NT player with the best ARK Rating on a map, and the one with the best ARK Rating over a whole series.',
        'use': 'The 1NT match log, the box score cards, and the MVP and S MVP columns of the season table.',
        'f': ['map MVP = best map ARK Rating on 1NT', 'series rating = map rating weighted by rounds', 'series MVP = best series rating, half the rounds played'],
        'test': {'t': f"awards given, season {d['season']}",
                 'tiles': [['map MVPs', f"{maps}", 'one a map'], ['series MVPs', f"{len(ser)}", 'two or more maps'], ['players', f"{len(P)}", 'with an award']],
                 'n': 'descriptive awards, with no held-out test of their own'},
        'viz': {'kind': 'bars', 't': f"map MVPs · season {d['season']}", 'unit': '', 'rows': [[p['name'], p.get('mapMvps') or 0] for p in P[:8]]},
        'top': {'t': 'series MVPs · latest first · series ARK Rating', 'rows': rows[:10], 'dec': 2},
        'foot': 'ties go to more kills · ARKRWA stands in when a map has no rating',
    }


def _rwa_ark(h):
    return h.J('data/rwa_ark_research.json')


def rwa_esea(h):
    R = _rwa_ark(h); t = R['rwa2']['final_vs_shipped']['all']; q = R['q1']['p1_next_match']['rwa_vs_ark']['all']
    d = h.J('data/esea_rwa.json')
    P = sorted(d['p'].items(), key=lambda kv: -kv[1][0])
    pl = [[d['names'].get(k, k[:8]), f'{v[1]:,} rounds', '', v[0]] for k, v in P if v[1] >= 600][:10]
    return {
        'stands': 'ARK round win % added (formerly RWA) · ESEA', 'ab': 'ARKRWA',
        'what': 'The round win % a league player adds per round, credited with the fives he played, where 0 is an average Main player.',
        'use': 'The forecast number: the 1NT preview, scouting, team ARKRWA and the league pricer.',
        'f': ['box line on ARK weights + outcome credit', '+ the opposing five', 'shrunk 15 rounds toward the division'],
        'test': {'t': 'next match · log loss', 'lo': True, 'unit': '',
                 'rows': [['ARKRWA', t['new'], 1], ['ARKRWA before Nov 30', t['base'], 0], ['ARK Rating', q['base'], 0]],
                 'n': f"held out seasons 58-59 · {t['n']:,} matches · t {t['t']:.2f} by match day"},
        'viz': {'kind': 'dist', 't': 'active league players', 'unit': '', 'bins': h.hist([v[0] for v in d['p'].values()], -10, 8, 1), 'mark': 0, 'marks': [[0, 'avg Main']]},
        'top': {'t': 'top ARKRWA · 600+ rounds', 'rows': pl, 'dec': 2, 'sign': True},
    }


def ark_esea(h):
    R = _rwa_ark(h); q = R['q1']; s = q['d2_season']['held']
    d = h.J('data/esea.json')
    pl = [[p['name'], f"{p['maps']} maps", p.get('team') or '', p['ark']] for p in sorted(d['rankings']['players'], key=lambda p: -p['ark'])[:10]]
    return {
        'stands': 'box-score rating · ESEA', 'ab': 'ARK Rating',
        'what': 'What a player did on a map, a day or a season from his box line, where 1.00 is the league-average player.',
        'use': 'The descriptive number: box scores, the daily recap, MVPs, form charts and season tables.',
        'f': ['kills, deaths, damage, multi-kills, opening duels,', 'clutches, assists on fitted weights + outcome credit', 'no opponent credit'],
        'test': {'t': "team round share over a season · r", 'lo': False, 'unit': '',
                 'rows': [['ARK Rating', s['round_share']['ark'], 1], ['ARKRWA', s['round_share']['rwa'], 0]],
                 'n': f"seasons 58-59 · {s['round_share']['n']:,} team seasons · one map R² {q['d1_map']['ark_stats']['r2_as_is']:.2f} against {q['d1_map']['rwa_map']['r2_as_is']:.2f}"},
        'viz': {'kind': 'dist', 't': f"season {d['season']} division", 'unit': '', 'bins': h.hist([p['ark'] for p in d['rankings']['players']], .5, 1.6, .05), 'mark': 1, 'marks': [[1, 'average']]},
        'top': {'t': f"top ARK Rating · season {d['season']}", 'rows': pl, 'dec': 2},
    }


CARDS = [('GSAx', gsax), ('NHLe', nhle), ('NHLe+ (prospects)', nhle_plus), ('mWAR/1k', mwar),
         ('tGAR (soccer prospects)', tgar), ('xMV', xmv), ('ARKSV / ARKSVAR (soccer)', sv_soccer), ('GAR / ARKSVAR on FotMob (soccer)', fotmob), ('aGAR/90 (soccer rookies)', agar),
         ('Elo / Elo+ (tennis)', elo), ('SPW+ / RPW+ / xHold / xBreak', spw), ('ARKPA / rARKPA (tennis)', pa_tennis), ('ARKSV+ (tennis)', svplus),
         ('xMV / xTV / team value (CS2)', cs_value), ('RAA / RAR (CS2)', rar), ('Plus stats (CS2)', plus_cs), ('Map MVP / series MVP (1NT)', mvp_cs),
         ('ARKRWA (ESEA)', rwa_esea), ('ARK Rating (ESEA)', ark_esea)]


def cards(h):
    try:
        terms = {e['term'] for s in h.J('data/library.json')['sections'] for e in s['entries']}
    except Exception:
        terms = None
    out = {}
    for term, fn in CARDS:
        if terms is not None and term not in terms:
            print(f'  value_other: no glossary entry yet for {term!r}, card skipped'); continue
        try:
            out[term] = fn(h)
        except Exception as e:   # a missing or reshaped file skips that one card
            print(f'  value_other: skipped {term!r}: {type(e).__name__} {e}')
    return out
