# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Explainer GFX cards for the glossary sections "Drafts and mocks" and "Data and names" (scripts/glossary_gfx.py runs
cards(h)). Every number is read from a file in the repo when the cards are built: the mock files, their backtests, the
odds logs, the workflow schedules, the freshness rules and the name alias files. A card whose file is missing or has
changed shape is skipped with a warning, the rest still build."""
import collections, datetime, glob, json, math, re

NFL_LOGO = lambda t: f"/img/nfl/{str(t).lower()}.png" if t else None
pct = lambda v, d=0: round(100 * v, d) if d else int(round(100 * v))


# ---------------------------------------------------------------- drafts and mocks
def three_mocks(h):
    w = h.J('data/cfb_mock_weight_backtest.json')
    cb = h.J('data/cbb_mock.json')['method']['pred']
    mk = h.J('data/cfb_mock.json')
    pts = sorted([float(k), v['lnErr']] for k, v in w['byW'].items())
    best = min(pts, key=lambda p: p[1])
    dr = [f['draft'] for f in w['folds']]
    rows = [[k['name'], f"{k['pos']} · {k['school']}", k['team'], k['fv'],
             f"pred {(k.get('slots') or {}).get('pred', '-')} · conv {(k.get('slots') or {}).get('conv', '-')}", NFL_LOGO(k['team'])]
            for k in mk['picks'][:10]]
    return {
        'stands': 'predictive · blended · conviction',
        'what': 'Three mock drafts of the same class, one projecting the real draft, one on my board alone, and one between them.',
        'use': 'The mock draft tabs on the CFB, CBB and hockey prospects pages, where predictive and conviction grade each other.',
        'f': ['predictive: consensus boards + the model', 'conviction: the model board + team fit', 'blended: ln xPick = ½ ln pred + ½ ln conv'],
        'test': {'t': f"NBA mock in the fall · ln pick error · {cb['years']} drafts held out", 'lo': True, 'unit': '',
                 'rows': [['blend', cb['lodoErr'], 1], ['consensus', cb['consErr'], 0], ['model', cb['modelErr'], 0]],
                 'n': f"the blend beat the consensus in {cb['yearsBetter']} of {cb['years']} drafts, so its board weight is {cb['w']:g}"},
        'viz': {'kind': 'line', 't': 'NFL mock · ln error by board weight', 'x': 'weight on the consensus boards', 'y': 'ln error',
                'series': [{'n': 'predictive mock', 'pts': pts}], 'marks': [[best[0], f"{best[0]:g}"]],
                'ylo': round(min(p[1] for p in pts) - .02, 2), 'yhi': round(max(p[1] for p in pts), 2), 'dots': 1},
        'top': {'t': f"blended NFL mock · picks 1-10 · FV · {mk['asof']}", 'rows': rows, 'dec': 0},
        'foot': f"NFL weight backtest: {w['n']:,} picks on final boards, drafts {dr[0]}-{dr[-1]}, one draft held out at a time",
    }


def xpick(h):
    w = h.J('data/cfb_mock_weight_backtest.json')
    fb = h.J('data/cfb_mock_fall_backtest.json')
    mk = h.J('data/cfb_mock_pred.json')
    ser = [{'n': f"{k} boards", 'pts': [[float(r), v] for r, v in fb[k]['xp'].items()]} for k in ('final', 'fall')]
    dr = [f['draft'] for f in w['folds']]
    q = sorted((k for k in mk['picks'] if k.get('xPick') is not None), key=lambda k: (k['xPick'], k['pick']))[:10]
    return {
        'stands': 'expected pick · NFL draft',
        'what': 'The pick I expect a prospect to go at, a geometric blend of his consensus rank and his rank by my draft value.',
        'use': 'It orders the predictive mock, sets the undrafted line for the UDFA tab, and feeds Draft% and DECT.',
        'f': ['ln xPick = w lnP(r cons) + (1 − w) lnP(r model)', 'w = .55 + .3 × sqrt(boards / 9)', 'lnP(r) = the pick a board rank became'],
        'test': {'t': f"ln pick error · drafts {dr[0]}-{dr[-1]} held out", 'lo': True, 'unit': '',
                 'rows': [['xPick', w['oos']['lnErr'], 1], ['boards alone', w['oos']['lnErrBoard'], 0], ['model alone', w['byW']['0']['lnErr'], 0]],
                 'n': f"{w['n']:,} picks on final boards · weight picked on the other drafts"},
        'viz': {'kind': 'line', 't': 'the pick a board rank became, by board date', 'x': 'board rank', 'y': 'pick',
                'series': ser, 'dots': 1},
        'top': {'t': f"lowest xPick · predictive mock · {mk['asof']}", 'dec': 0,
                'rows': [[k['name'], f"{k['pos']} · {k['school']}", k['team'], k['xPick'], f"cons {k['cons'] if k.get('cons') else '-'}", NFL_LOGO(k['team'])] for k in q]},
        'foot': f"fall boards miss by {fb['fall']['cur_ln']:.3f} in ln pick, winter boards by {fb['winter']['cur_ln']:.3f}, final boards by {fb['final']['cur_ln']:.3f}",
    }


def team_needs(h):
    m = h.J('data/cfb_mock_meet_backtest.json')
    mk = h.J('data/cfb_mock_pred.json')
    rows = []
    for y, f in sorted(m['folds'].items()):
        rows += [[f"{y} meetings", pct(f['top1Meet']), 1], [f"{y} rule alone", pct(f['top1Base']), 0]]
    by = collections.defaultdict(lambda: [0, 0])
    for k in mk['picks']:
        by[k['round']][0] += 1; by[k['round']][1] += 1 if k.get('need') else 0
    needs, seen = [], set()
    for k in mk['picks']:                     # each team's need list as its first pick's report printed it
        if k['team'] in seen:
            continue
        seen.add(k['team'])
        line = next((l[1] for l in ((k.get('rep') or {}).get('lines') or []) if l[0] == 'Needs'), '')
        for pos, v in re.findall(r'([A-Z]+) (1\.00|\.\d+)', line):
            if pos not in ('K', 'P'):
                needs.append([k['teamName'], pos, k['team'], float(v), None, NFL_LOGO(k['team'])])
    needs.sort(key=lambda r: -r[3])
    return {
        'stands': 'pick rule · NFL mock',
        'ab': 'Needs',
        'what': 'Each team takes the prospect with the highest score, his expected pick plus the need at his position.',
        'use': 'The pick step of the CFB mocks, and the need list on every pick report.',
        'f': ['u = −ln xPick + .45 need − dup − run − qb − rep', 'need = ½ (1 − room quality) + ½ room rank / 31', 'pick = the highest u left in the pool'],
        'test': {'t': 'pre-draft meetings: top-1 hit on real picks 1-100', 'lo': False, 'unit': '%', 'rows': rows,
                 'n': f"scored on the draft left out · log likelihood gain {m['pooled']['gain']:.3f} a pick, t = {m['pooled']['t']}"},
        'viz': {'kind': 'bars', 't': f"mock picks at a listed need · {mk['asof']}", 'unit': '%',
                'rows': [[f"round {r}", pct(by[r][1] / by[r][0])] for r in sorted(by)]},
        'top': {'t': 'largest position needs in the mock now (0 to 1)', 'rows': needs[:10], 'dec': 2},
        'foot': f"a top-30 visit is worth {m['all']['perLogPick']['t30']:.2f} log-pick units, another meeting {m['all']['perLogPick']['other']:.2f} · off until the 2027 meetings page exists",
    }


def trades(h):
    sh = h.J('data/nfl_trade_shapes.json')
    mk = h.J('data/cfb_mock_pred.json')
    ups = [k for k in mk['picks'] if (k.get('trade') or {}).get('up')]
    via = sum(1 for k in mk['picks'] if k.get('via'))
    rds = sorted(k for k in sh if re.fullmatch(r'R\d', k))
    top = [[f"#{k['pick']} {k['teamName']}", k['trade'].get('target') or k['name'], k['team'], k['trade']['chart'][1] / k['trade']['chart'][0],
            'sends ' + ' + '.join(f'#{p}' for p in k['trade']['gave']) + (' + future' if k['trade'].get('future') else ''), NFL_LOGO(k['team'])] for k in ups[:10]]
    return {
        'stands': 'traded and projected picks · NFL · NBA',
        'what': 'The mocks carry the real traded picks and project the draft-day trades on top of them.',
        'use': 'The solid and dashed tags on the CFB and CBB mock tables.',
        'f': ['v(p) = exp(−.148 (p − 1)^.698)', 'next-year pick = .48 v(mid of its round)', 'trade when the gain beats the price, pay ≥ 1.05 × the gap'],
        'test': {'t': f"the predictive NFL mock · {mk['asof']}", 'tiles': [['trade-ups', str(len(ups)), 'dashed tag'], ['traded picks', str(via), 'solid tag'],
                                                                      ['round 1 jump', str(sh['R1']['gapMedian']), 'real median, slots']],
                 'n': f"a future pick went with {pct(sh['R1']['futAny'])}% of real round 1 trade-ups"},
        'viz': {'kind': 'bars', 't': 'real NFL trade-ups a year, by round', 'unit': '', 'rows': [[f"round {r[1:]}", sh[r]['perYear']] for r in rds]},
        'top': {'t': 'projected trade-ups · value sent for 1.00', 'rows': top, 'dec': 2},
        'foot': 'trade shapes: nflverse trades 2015-25 · pick values: Massey-Thaler · NBA: see Trade%',
    }


def trade_pct(h):
    f = h.J('data/nba_trade_fit.json')
    mk = h.J('data/cbb_mock.json')

    def p(pick, held):
        lp = math.log(pick)
        x = {'lnpick': lp, 'ln2': lp * lp, 'r2': float(pick > 30), 'npk': math.log(max(held, 1))}
        return 1 / (1 + math.exp(-(f['b'][0] + sum(b * x[k] for b, k in zip(f['b'][1:], f['keys'])))))
    q = sorted(mk['mocks']['pred'], key=lambda k: -(k.get('trade') or {}).get('p', 0))[:10]
    hd = f['held']
    return {
        'stands': 'trade chance · NBA draft',
        'ab': 'Trade%',
        'what': 'The chance an NBA draft pick changes hands on draft night.',
        'use': 'The Trade% column of the predictive CBB mock, and the dashed tag on the likeliest picks in each round.',
        'f': ['logit = a + b ln pick + c (ln pick)²', '+ d round 2 + e ln picks the holder has', 'dashed tag: the top picks in a round, as many as expected'],
        'test': {'t': f"log loss · drafts {f['drafts'][0]}-{f['drafts'][1]}, one held out at a time", 'lo': True, 'unit': '',
                 'rows': [['Trade%', hd['ll'], 1], ['slot only', hd['llSlot'], 0], ['flat rate', hd['llFlat'], 0]],
                 'n': f"{f['picks']:,} picks, {pct(f['rate'])}% traded · t = {hd['tSlot']} vs slot ({hd['wonSlot']}/{hd['of']} drafts)"},
        'viz': {'kind': 'line', 't': 'Trade% by pick and picks held', 'x': 'pick', 'y': 'chance, %', 'ylo': 0,
                'series': [{'n': 'holder has 1 pick', 'pts': [[i, round(100 * p(i, 1), 1)] for i in range(1, 61)]},
                           {'n': 'holder has 4', 'pts': [[i, round(100 * p(i, 4), 1)] for i in range(1, 61)]}], 'marks': [[30.5, 'round 2']]},
        'top': {'t': f"likeliest picks to move · predictive mock · {mk['asof'][:10]}", 'unit': '%', 'dec': 0,
                'rows': [[k['teamName'], f"pick {k['pick']}", k['team'], pct(k['trade']['p']), 'projected' if k['trade'].get('proj') else None, k.get('teamLogo')] for k in q]},
        'foot': f"expected trades a draft: {f['perRound']['R1']['expected']:.1f} in round 1, {f['perRound']['R2']['expected']:.1f} in round 2 · a trade partner failed held out (t = {f['partner']['t']})",
    }


def trade_pct_nhl(h):
    f = h.J('data/nhl_trade_fit.json')
    mk = h.J('data/hockey_mock.json')
    n1 = sum(1 for k in mk['pred'] if k['round'] == 1)

    def p(pick, held):
        lp = math.log(pick)
        x = {'lnpick': lp, 'ln2': lp * lp, 'r2': float(pick > n1), 'npk': math.log(max(held, 1))}
        return 1 / (1 + math.exp(-(f['b'][0] + sum(b * x[k] for b, k in zip(f['b'][1:], f['keys'])))))
    q = sorted(mk['pred'], key=lambda k: -(k.get('trade') or {}).get('p', 0))[:10]
    hd, ex = f['held'], (mk.get('trades') or {}).get('expected') or {}
    return {
        'stands': 'trade chance · NHL draft',
        'ab': 'Trade%',
        'what': 'The chance an NHL draft pick in the first two rounds changes hands on draft day.',
        'use': 'The Trade% column of the predictive hockey mock, and the dashed tag on the likeliest picks in each round.',
        'f': ['logit = a + b ln pick + c (ln pick)²', '+ d round 2 + e ln picks the holder has', 'dashed tag: the top picks in a round, as many as expected'],
        'test': {'t': f"log loss · drafts {f['drafts'][0]}-{f['drafts'][1]}, one held out at a time", 'lo': True, 'unit': '',
                 'rows': [['Trade%', hd['ll'], 1], ['slot only', hd['llSlot'], 0], ['flat rate', hd['llFlat'], 0]],
                 'n': f"{f['picks']:,} picks · t = {hd['tFlat']} vs flat ({hd['wonFlat']}/{hd['of']} drafts), {hd['tSlot']} vs slot"},
        'viz': {'kind': 'line', 't': 'Trade% by pick and picks held', 'x': 'pick', 'y': 'chance, %', 'ylo': 0,
                'series': [{'n': 'holder has 1 pick', 'pts': [[i, round(100 * p(i, 1), 1)] for i in range(1, 2 * n1 + 1)]},
                           {'n': 'holder has 4', 'pts': [[i, round(100 * p(i, 4), 1)] for i in range(1, 2 * n1 + 1)]}], 'marks': [[n1 + .5, 'round 2']]},
        'top': {'t': f"likeliest picks to move · predictive mock · {mk['asof'][:10]}", 'unit': '%', 'dec': 0,
                'rows': [[k['name'], f"pick {k['pick']}", k['team'], pct(k['trade']['p']), 'projected' if k['trade'].get('proj') else None, None] for k in q]},
        'foot': f"real trades a draft: {f['perRound']['R1']['actual']:.1f} in round 1, {f['perRound']['R2']['actual']:.1f} in round 2"
                + (f" · expected on this order: {ex['R1']:.1f} and {ex['R2']:.1f}" if ex else '') + ' · Wikipedia draft pages',
    }


def sign_pct(h):
    f = h.J('data/nfl_udfa_fit.json')
    mk = h.J('data/cfb_mock_pred.json')
    b, hd, nd = f['fit'], f['held'], f['need']
    share = lambda v: 100 * math.exp(v) / (31 + math.exp(v))        # one team at v against 31 at 0
    rows = [[k['name'], f"{k['pos']} · {k['school']}", k['team'], pct(k['sign'], 1), k.get('why'), NFL_LOGO(k['team'])]
            for k in mk.get('udfa', []) if k.get('sign') is not None][:10]
    out = {
        'stands': 'signing chance · undrafted NFL rookies',
        'ab': 'Sign%',
        'what': 'The chance an undrafted rookie signs with the team shown, which is the likeliest of the 32.',
        'use': 'The Team and Sign% columns of the UDFA signings tab on the CFB mocks.',
        'f': ['share of team t = exp(v) / Σ exp(v) over the 32', f"v = {b['dr']:.2f} × drafted at his position", f"+ {b['local']:.2f} if his college is within {f['miles']} miles"],
        'test': {'t': f"log-lik gained a signing over 1 in 32, × 100 · {f['drafts'][0]}-{f['drafts'][1]} held out", 'unit': '', 'dec': 2,
                 'rows': [['both terms', round(100 * f['joint']['gain'], 2), 1], ['drafted at pos', round(100 * hd['dr']['gain'], 2), 0], ['college nearby', round(100 * hd['local']['gain'], 2), 0], ['team need', round(100 * nd['gain'], 2), 0]],
                 'n': f"{f['n']:,} undrafted first deals · t = {f['joint']['t']} for both ({f['joint']['won']}/{f['joint']['of']} drafts), {nd['t']} for need"},
        'viz': {'kind': 'bars', 't': 'Sign% of one team against 31 plain ones', 'unit': '%',
                'rows': [['none drafted, nearby', round(share(b['local']), 1), 1], ['none drafted', round(share(0), 1), 0], ['1 drafted', round(share(b['dr']), 1), 0],
                         ['2 drafted', round(share(2 * b['dr']), 1), 0], ['3 drafted', round(share(3 * b['dr']), 1), 0]]},
        'foot': f"nflverse contracts (OverTheCap) · the need rule before it named the right team {pct(f['ruleBefore']['top1'], 1)}% of the time, against {pct(f['ruleBefore']['top1Uniform'], 1)}% by chance",
    }
    if rows:
        out['top'] = {'t': f"best left after the last pick · predictive mock · {mk['asof'][:10]}", 'unit': '%', 'dec': 1, 'rows': rows}
    return out


def reach_value(h):
    cb = h.J('data/cbb_mock.json')
    mk = h.J('data/cfb_mock_pred.json')
    by, top = collections.Counter(), []
    for k in mk['picks']:
        for g in k.get('grades') or []:
            by[(k['round'], g['g'])] += 1
            gap = abs(g['o'] - k['pick']) if g.get('o') is not None else None
            if gap is not None:
                top.append([k['name'], f"{k['pos']} · {k['school']}", k['team'], gap, f"{g['g']} · #{k['pick']}, other mock #{g['o']}", NFL_LOGO(k['team'])])
    top.sort(key=lambda r: -r[3])
    rows = []
    for r in sorted({r for r, _ in by}):
        rows += [[f"R{r} reach", by[(r, 'reach')]], [f"R{r} value", -by[(r, 'value')]]]
    rows = [r for r in rows if r[1]]
    n = sum(by.values())
    return {
        'stands': 'cross-grade chips · mocks',
        'ab': 'Reach / value',
        'what': 'A reach is a pick the other mock takes much later, and a value is a pick it takes much earlier.',
        'use': 'The chips beside a name on the mock tables, where the predictive and conviction mocks grade each other.',
        'f': [f"reach: other ≥ {cb['gradeRatio']:g} × pick and {cb['gradeSpots']}+ picks later", f"value: pick ≥ {cb['gradeRatio']:g} × other and {cb['gradeSpots']}+ picks earlier", 'undrafted in the other mock counts as pick 290'],
        'test': {'t': f"the predictive NFL mock · {mk['asof']}", 'tiles': [['reach chips', str(sum(v for (r, g), v in by.items() if g == 'reach')), 'taken later'],
                                                                      ['value chips', str(sum(v for (r, g), v in by.items() if g == 'value')), 'taken earlier'],
                                                                      ['picks graded', str(len(mk['picks'])), f"{pct(n / len(mk['picks']))}% with a chip"]]},
        'viz': {'kind': 'bars', 't': 'chips by round · reach right, value left', 'unit': '', 'rows': rows},
        'top': {'t': 'widest gaps between the two mocks · picks apart', 'rows': top[:10], 'dec': 0},
        'foot': 'the chips show on the site tables only',
    }


def mock_sims(h):
    n = h.J('data/cfb_mock_noise.json')
    mk = h.J('data/cfb_mock_pred.json')
    cb = h.J('data/cbb_mock.json')['sims']
    r1 = n['round1']
    q = sorted((k for k in mk['picks'] if (k.get('sim') or {}).get('p1')), key=lambda k: -k['sim']['p1'])[:10]
    yrs = sorted(r1['byDraft'])
    return {
        'stands': 'simulated drafts · pick ranges',
        'what': "The mock is drafted many times with noise on every pick, which gives each prospect's range and his odds.",
        'use': 'The Range and Sims columns of the mocks, Drafted%, and P(#1) on the lottery tabs.',
        'f': [f"NFL: Gumbel noise {' / '.join(f'{t:g}'.lstrip('0') for t in n['live']['beta'])} by round × {n['live']['k']:g}, reach × {n['live']['reach']:g} · {mk['first']['sims']} drafts",
              f"NBA: a board shock, sd {' / '.join(f'{b_['sd']:g}'.lstrip('0') for b_ in cb['noise']['bands'])} by days left · {cb['n']:,} drafts", 'lottery: simulated standings × lottery odds'],
        'test': {'t': f"NFL round 1 odds · log loss · drafts {yrs[0]}-{yrs[-1]} held out", 'lo': True, 'unit': '',
                 'rows': [['mock sims', r1['logLoss']['sims'], 1]] + [[k, v, 0] for k, v in r1['logLoss'].items() if k != 'sims'],
                 'n': f"{r1['n']:,} prospects · t = {r1['t']}, sims better in {r1['draftsWon']} drafts · 80% range covers {pct(r1['range80Coverage'])}%"},
        'viz': {'kind': 'cal', 't': 'round 1 odds: given vs became', 'lo': 0, 'hi': 1, 'pct': True, 'rows': [[c['sims'], c['real'], c['n']] for c in r1['calibration']]},
        'top': {'t': f"P(#1 overall) · {mk['first']['sims']} simulated NFL drafts · {mk['asof']}", 'unit': '%', 'dec': 0,
                'rows': [[k['name'], f"{k['pos']} · {k['school']}", '', pct(k['sim']['p1']), f"range {k['sim']['lo']}-{k['sim']['hi']}"] for k in q]},
        'foot': f"a reach marked down past the board: log loss of round and team {n['live']['test']['before']:.2f} to {n['live']['test']['after']:.2f} held out (t = {n['live']['test']['t']}, {n['live']['test']['won']}/{n['live']['test']['of']} drafts)",
    }


def draft_order(h):
    l = h.J('data/nba_lottery_backtest.json')
    hk = h.J('data/hockey_mock.json')
    nfl = h.J('data/cfb_mock.json')['first']
    ck = sorted((int(k), v) for k, v in l['byCheckpoint'].items())
    seas = sorted(l['kByHeldOutSeason'])
    lot = sorted(hk['lottery'], key=lambda t: -t['p1'])[:10]
    c4 = next(v for k, v in ck if v.get('today') is not None)
    k4 = next(k for k, v in ck if v.get('today') is not None)
    return {
        'stands': 'projected draft order · NFL · NBA · NHL',
        'what': 'The order every mock drafts in, from projected standings and the picks each team owns now.',
        'use': 'The pick column of the mock drafts, and P(#1) on the lottery tabs.',
        'f': ['NFL: expected slot in the season sims, tiebreakers in full', 'NBA: lottery drawn on the simulated standings', 'NHL: projected points, then Tankathon pick owners'],
        'test': {'t': f"NBA P(top-4 pick) · log loss, {k4} league games in", 'lo': True, 'unit': '',
                 'rows': [['season sims', c4['sims'], 1], ['standings today', c4['today'], 0]],
                 'n': f"seasons {seas[0]}-{seas[-1]} held out · t = {c4['t']}, {c4['seasonsWon']} seasons"},
        'viz': {'kind': 'line', 't': 'NBA top-4 log loss by games played', 'x': 'league games played', 'y': 'log loss',
                'series': [{'n': 'season sims', 'pts': [[k, v['sims']] for k, v in ck]}, {'n': 'standings today', 'pts': [[k, v['today']] for k, v in ck if v.get('today') is not None]}],
                'dots': 1, 'ylo': round(min(v['sims'] for _, v in ck) - .03, 2)},
        'top': {'t': f"NHL P(#1 pick) · projected points · {hk['year']} draft · {hk['asof'][:10]}", 'unit': '%', 'dec': 1,
                'rows': [[t['t'], f"{t['xpts']:.0f} points", t['t'], pct(t['p1'], 1), f"lottery {pct(t['lot'])}%", f"/img/nhl/{t['t'].lower()}.png"] for t in lot]},
        'foot': 'NFL P(#1 pick) now: ' + ', '.join(f"{t['t']} {pct(t['p'])}%" for t in nfl['teams'][:3]),
    }


def cbb_inputs(h):
    cb = h.J('data/cbb_mock.json')
    cv, pr = cb['method']['conv'], cb['method']['pred']
    src = sorted(cb['sources'], key=lambda s: -s['w'])
    q = cb['mocks']['pred'][:10]
    return {
        'stands': 'consensus + conviction · NBA mock',
        'ab': 'CBB mock',
        'what': 'The NBA mock reads a consensus of public boards, and its conviction side reads slot plus the college line.',
        'use': 'The Cons and xARKPM columns of the CBB mocks, and the pool of entrants drawn from Dec%.',
        'f': ['cons = .5 median rank + .5 mean rank', 'xARKPM = E[NBA peak ARKPM | slot, college line] − average pick', 'pool: Dec% draws, FV 40+'],
        'test': {'t': f"xARKPM · NBA peak ARKPM · RMSE · drafts {cv['drafts']}", 'lo': True, 'unit': '',
                 'rows': [['slot + college line', cv['rmse'], 1], ['slot alone', cv['rmseSlot'], 0]],
                 'n': f"{cv['n']} picks · held out by draft · t = {cv['t']}, {cv['years']}/{cv['of']} drafts"},
        'viz': {'kind': 'bars', 't': f"{cb['boards']} boards in the consensus · weight by age", 'unit': '', 'rows': [[s['outlet'], s['w']] for s in src]},
        'top': {'t': f"predictive mock · picks 1-10 · xARKPM · {cb['asof'][:10]}", 'dec': 2, 'sign': True,
                'rows': [[k['name'], f"{k['pos']} · {k['school']}", k['team'], k['xxpm'], f"cons {k['cons'] if k.get('cons') else '-'}", k.get('teamLogo')] for k in q]},
        'foot': f"pool {cb['pool']} prospects · in the fall the consensus alone misses by {pr['consErr']:.3f} in ln pick, the model alone by {pr['modelErr']:.3f}",
    }


def xslot(h):
    hk = h.J('data/hockey.json')
    r2 = hk['fit']['rank2slot']
    bd = sorted((r for r in hk['board'] if r.get('rk') and r.get('xslot')), key=lambda r: r['rk'])
    seen, pts = set(), []
    for r in bd:
        if r['rk'] not in seen:
            seen.add(r['rk']); pts.append([r['rk'], r['xslot']])
    hi = pts[-1][0]
    return {
        'stands': 'expected slot · NHL draft',
        'ab': 'xSlot',
        'what': 'The draft slot a prospect\'s board rank points to by June.',
        'use': 'The slot the hockey FV reads in place of the raw board rank, on the hockey prospects board.',
        'f': ['ln xSlot = m + b × (ln rank − m)', f"b = {r2['b']:g} · m = the board's mean ln rank".replace('0.', '.')],
        'test': {'t': 'Central Scouting January rank against June slot', 'tiles': [['slope b', f"{r2['b']:.3f}".lstrip('0'), 'ln slot on ln rank'], ['prospects', f"{r2['n']:,}", 'ranked and drafted'],
                                                                              ['spread', f"{r2['sd']:.3f}".lstrip('0'), 'sd of ln slot']]},
        'viz': {'kind': 'line', 't': f"{hk['year']} board · rank to xSlot", 'x': 'board rank', 'y': 'slot',
                'series': [{'n': 'xSlot', 'pts': pts}, {'n': 'board rank', 'pts': [[1, 1], [hi, hi]]}]},
        'top': {'t': f"top of the {hk['year']} board · xSlot · {hk['asof'][:10]}", 'dec': 0,
                'rows': [[r['name'], f"{r['pos']} · {r['club']}", r['league'], r['xslot'], f"board No. {r['rk']}"] for r in bd[:10]]},
        'foot': 'an October board regresses toward its middle by June, so the top ranks move back and the bottom ranks move up',
    }


# ---------------------------------------------------------------- data and names
SRC = {'poly': 'Polymarket US', 'novig': 'Novig', 'dk': 'DraftKings'}
LG = {'cfb': 'CFB', 'nfl': 'NFL', 'cbb': 'CBB', 'nba': 'NBA', 'nhl': 'NHL', 'tennis': 'Tennis', 'soccer': 'Soccer', 'cs2': 'CS2'}


def odds(h):
    by, mons = collections.Counter(), set()
    for f in sorted(glob.glob(str(h.ROOT / 'scripts/data/odds_dense/*.jsonl'))):
        lg, mon = re.match(r'([a-z0-9]+)-(\d{4}-\d\d)', f.rsplit('/', 1)[-1]).groups()
        mons.add(mon)
        for line in open(f):
            m = re.search(r'"src":"(\w+)"', line)
            if m:
                by[(lg, m.group(1))] += 1
    tot = sum(by.values())
    src = collections.Counter()
    for (lg, s), n in by.items():
        src[s] += n
    lgs = sorted({lg for lg, _ in by}, key=lambda g: -sum(n for (l2, _), n in by.items() if l2 == g))
    lgn = {g: sum(v for (l2, _), v in by.items() if l2 == g) for g in lgs}
    top = [[LG.get(g, g.upper()), SRC.get(s_, s_), '', n, f"{pct(n / lgn[g])}% of its rows"] for (g, s_), n in by.most_common(10)]
    fee = lambda p: .095 * p * (1 - p)
    mons = sorted(mons)
    return {
        'stands': 'price sources · paper only',
        'what': 'The price on every game comes from Polymarket US after its taker fee, then Novig, then DraftKings through ESPN.',
        'use': 'The lines and prices on the predictions pages and game cards, and the close every pick is graded on.',
        'f': ['cost = p + .095 × p (1 − p)', f"the fee peaks at {fee(.5):.3f} a contract, at 50/50".replace('0.', '.')],
        'test': {'t': f"logged game prices · {mons[0]} to {mons[-1]}", 'tiles': [['price rows', f"{tot:,}", 'a game a snapshot'], ['leagues', str(len(lgs)), 'in the dense log'],
                                                                              ['Polymarket US', f"{pct(src['poly'] / tot)}%", 'of the rows']]},
        'viz': {'kind': 'bars', 't': 'share of logged prices by source', 'unit': '%', 'rows': [[SRC.get(s, s), pct(n / tot, 1)] for s, n in src.most_common()]},
        'top': {'t': 'price rows logged by league and source', 'rows': top, 'dec': 0},
        'foot': 'the dense odds log: scripts/data/odds_dense, written by the odds snapshot workflow',
    }


def _cron_field(spec, lo, hi):
    out = set()
    for part in spec.split(','):
        step = 1
        if '/' in part:
            part, s = part.split('/'); step = int(s)
        if part == '*':
            a, b = lo, hi
        elif '-' in part:
            a, b = map(int, part.split('-'))
        else:
            a = b = int(part)
        out |= set(range(a, b + 1, step))
    return out


def cron_runs(expr, start, days=7):
    """how many times a cron line fires in the `days` days from `start` (UTC, GitHub's five fields)"""
    m, hh, dom, mon, dow = expr.split()
    M, H, D, MO, W = _cron_field(m, 0, 59), _cron_field(hh, 0, 23), _cron_field(dom, 1, 31), _cron_field(mon, 1, 12), {x % 7 for x in _cron_field(dow, 0, 7)}
    n = 0
    for i in range(days):
        d = start + datetime.timedelta(days=i)
        if d.month not in MO:
            continue
        okd, okw = d.day in D, (d.weekday() + 1) % 7 in W
        if (okd and okw) if (dom == '*' or dow == '*') else (okd or okw):
            n += len(M) * len(H)
    return n


def workflows(h):
    out = {}
    for f in sorted(glob.glob(str(h.ROOT / '.github/workflows/*.yml'))):
        c = re.findall(r'^\s*-\s*cron:\s*"([^"]+)"', open(f).read(), re.M)
        if c:
            out[f.rsplit('/', 1)[-1]] = c
    return out


def _stamp(s):
    s = str(s)
    if re.fullmatch(r'\d{4}-\d\d-\d\d', s):           # a date-only stamp counts from the end of that day (data/freshness.json)
        return datetime.datetime.fromisoformat(s) + datetime.timedelta(days=1)
    s = re.sub(r'(T\d\d:\d\d)Z$', r'\1:00Z', s)
    return datetime.datetime.fromisoformat(s.replace('Z', '').split('.')[0].split('+')[0])


def feeds(h):
    """every feed in data/freshness.json with its stamp: [sport key, feed name, stamp, in-season limit h, off-season limit h]"""
    fr = h.J('data/freshness.json')
    out = []
    for k, s in fr['sports'].items():
        for name, file in s['feeds'].items():
            try:
                d = h.J('data/' + file.replace('.', '/') + '.json')
                a = d.get('checked') or d.get('asof') or d.get('updated')
                if not a:
                    continue
                fh = (s.get('feedHours') or {}).get(name)
                out.append([k, name, _stamp(a), fh or fr['inHours'], max(s['offHours'], fh or 0), 'T' in str(a)])
            except Exception:
                continue
    return fr, out


def _in_season(season, d):
    a, b = season; md = d.strftime('%m-%d')
    return a <= md <= b if a <= b else (md >= a or md <= b)


CAD = [('cfb', 'CFB board'), ('nfl', 'NFL'), ('cbb', 'CBB board'), ('nba', 'NBA'), ('nhl', 'NHL'), ('soccer', 'soccer'), ('tennis', 'tennis'),
       ('cs2', 'CS2'), ('soccerp', 'soccer prospects'), ('tennisp', 'tennis prospects')]


def cadence(h):
    fr, F = feeds(h)
    now = max(f[2] for f in F)
    W = workflows(h)
    rows = []
    for k, lab in CAD:
        s = fr['sports'][k]
        st = datetime.datetime.strptime(f"{now.year}-{s['season'][0]}", '%Y-%m-%d') + datetime.timedelta(days=21)   # a week three weeks into its season
        rows.append([lab, round(sum(cron_runs(c, st) for c in W[s['workflow']]) / 7, 1)])
    wk = now.replace(hour=0, minute=0, second=0, microsecond=0) - datetime.timedelta(days=6)
    per = sorted(((sum(cron_runs(c, wk) for c in cs), f, len(cs)) for f, cs in W.items()), reverse=True)
    name = lambda f: f[:-4].replace('-', ' ')
    pk = round(sum(cron_runs(c, wk) for c in W['picks-refresh.yml']) / 7, 1)
    od = round(sum(cron_runs(c, wk) for c in W['odds-snap.yml']) / 7, 1)
    return {
        'stands': 'scheduled builds · GitHub Actions',
        'ab': 'Refresh',
        'what': 'How often each sport\'s scheduled build runs while its season is on.',
        'use': 'The updated date in every window status bar comes from the last of these runs.',
        'f': ['runs a day = cron firings in a week of its season / 7', 'counted from the schedules in .github/workflows'],
        'test': {'t': f"the week to {now:%b %-d %Y}", 'tiles': [['workflows', str(len(W)), f"{sum(len(c) for c in W.values())} cron lines"],
                                                             ['runs this week', f"{sum(p[0] for p in per):,}", 'every schedule'],
                                                             ['odds snaps a day', f"{od:g}", f"picks {pk:g} a day"]]},
        'viz': {'kind': 'bars', 't': 'scheduled builds a day, in season', 'unit': '', 'rows': rows},
        'top': {'t': 'most scheduled runs this week, by workflow', 'dec': 0,
                'rows': [[name(f), f"{n} cron line{'s' if n > 1 else ''}", '', v] for v, f, n in per[:10]]},
        'foot': 'a build also runs when the workflow before it finishes, which the schedules do not count',
    }


def freshness(h):
    fr, F = feeds(h)
    now = max(f[2] for f in F if f[5])          # the newest stamp that carries a time
    rows = []
    for k, name, st, hin, hoff, _ in F:
        s = fr['sports'][k]
        lim = hin if _in_season(s['season'], now) else hoff
        rows.append([name, s['label'], max(0, (now - st).total_seconds() / 3600), lim])
    stale = [r for r in rows if r[2] > r[3]]
    old = sorted(rows, key=lambda r: -r[2])[:10]
    offs = sorted({fr['sports'][k]['offHours'] // 24 for k, _ in CAD})
    return {
        'stands': 'data stamps · stale rule',
        'ab': 'Freshness',
        'what': 'Each window shows the date of its data, and a feed older than its limit is tagged stale.',
        'use': 'Every window status bar, the ARKBOARD hub, and the data health check that opens an issue for a stale sport.',
        'f': [f"in season: stale past {fr['inHours']} h", f"off season: stale past {offs[0]} to {offs[-1]} days", 'a weekly product keeps its own limit'],
        'test': {'t': f"every feed at the last build · {now:%b %-d %Y %H:%M} UTC", 'tiles': [['feeds watched', str(len(rows)), f"in {len(fr['sports'])} groups"],
                                                                                       ['past its limit', str(len(stale)), 'tagged stale'],
                                                                                       ['median age', f"{sorted(r[2] for r in rows)[len(rows) // 2]:.1f} h", 'since its stamp']]},
        'viz': {'kind': 'dist', 't': 'feeds by hours since their stamp', 'bins': h.hist([r[2] for r in rows], 0, 72, 6), 'marks': [[0, 'now'], [fr['inHours'], f"{fr['inHours']} h"]]},
        'top': {'t': 'oldest feeds · hours since the stamp', 'dec': 0, 'rows': [[r[0], r[1], '', round(r[2]), f"limit {r[3]:g} h"] for r in old]},
        'foot': 'the last bin holds every feed at 66 hours or more · rules in data/freshness.json',
    }


SPN = {'college-football': 'CFB', 'college-basketball': 'CBB', 'nfl': 'NFL', 'nba': 'NBA', 'nhl': 'NHL', 'soccer': 'Soccer', 'hockey-prospects': 'Hockey',
       'soccer-prospects': 'Soccer prospects', 'tennis': 'Tennis', 'cs2': 'CS2'}


def names(h):
    al = h.J('data/name_aliases.json')
    tm = {k: v for k, v in h.J('data/team_alias.json').items() if not k.startswith('_')}
    by = collections.Counter(p.get('sport') or 'every sport' for p in al['players'])
    sp = sum(len(p['names']) for p in al['players'])
    big = sorted(al['players'], key=lambda p: -len(p['names']))[:10]
    return {
        'stands': 'the shared player-name matcher',
        'ab': 'Names',
        'what': 'One set of rules joins every source by player name, the same in Python, Node and the browser.',
        'use': 'Every board that joins two sources, with a stable id (ESPN, Barttorvik pid, gsis) used first when both sides have one.',
        'f': ['key = name folded: accents, case, periods, suffixes', 'then the alias file, then nicknames', 'a match still checks team and position'],
        'test': {'t': 'what the rules miss, kept by hand', 'tiles': [['player aliases', str(len(al['players'])), f"{sp} spellings"], ['nickname groups', str(len(al['nicknames'])), 'sam / sammy / samuel'],
                                                                   ['team short forms', str(len(tm)), 'UConn, FAU']]},
        'viz': {'kind': 'bars', 't': 'player aliases by sport', 'unit': '', 'rows': [[SPN.get(k, k), v] for k, v in by.most_common()]},
        'top': {'t': 'most spellings of one player', 'dec': 0, 'rows': [[p['names'][0], p['names'][1], SPN.get(p.get('sport'), ''), len(p['names'])] for p in big]},
        'foot': 'data/name_aliases.json and data/team_alias.json · scripts/names.py, names.mjs and namekey.html hold the same rules',
    }


def portal_era(h):
    ty = h.J('data/team_years_fit.json')
    tr = h.J('data/cfb_transfer_fit.json')
    rows = []
    for sp, lab in (('cfb', 'CFB'), ('cbb', 'CBB')):
        f = ty[sp]['h']['1']
        rows += [[f"{lab} roster chain", f['r2_1'], 1], [f"{lab} without it", f['r2_0'], 0]]
    yrs = sorted({y for p in tr['pairs'] for y in p})
    span = lambda sp: f"{ty[sp]['live']['origins'][0]} to {ty[sp]['live']['origins'][1]}"
    return {
        'stands': 'NIL-era training rule · CFB · CBB',
        'ab': 'Portal era',
        'what': 'Transfer and roster models train only on seasons from July 2021 on, when players could be paid and move freely.',
        'use': 'CFB Transfer%, the team builders\' roster chain, and the CBB roster terms.',
        'f': ['training rows: July 2021 on', 'earlier seasons stay out of every transfer and roster fit'],
        'test': {'t': 'next-season team strength · R² · fit on NIL-era seasons', 'lo': False, 'unit': '', 'rows': rows,
                 'n': f"one season held out at a time · CFB t = {ty['cfb']['h']['1']['t']}, CBB t = {ty['cbb']['h']['1']['t']}"},
        'viz': {'kind': 'line', 't': 'NIL-era stay rate by class year', 'x': 'class year', 'y': 'back next season', 'pct': False, 'dots': 1, 'ylo': 0, 'yhi': 100,
                'series': [{'n': lab, 'pts': [[int(c), round(100 * v, 1)] for c, v in ty[sp]['live']['stay'].items()]} for sp, lab in (('cfb', 'CFB'), ('cbb', 'CBB'))]},
        'top': {'t': 'rows behind each fit · the seasons it trains on', 'dec': 0, 'rows':
                [['CFB Transfer%', f"{yrs[0]} to {yrs[-1]}", 'rosters', tr['n']]]
                + [[f"{lab} roster chain, {hh} out", span(sp), 'origins', ty[sp]['h'][hh]['n']]
                   for sp, lab in (('cbb', 'CBB'), ('cfb', 'CFB')) for hh in sorted(ty[sp]['h'])]},
        'foot': f"Transfer% out-of-time AUC {tr['transfer']['test']['auc']:.3f} · data/cfb_transfer_fit.json and data/team_years_fit.json".replace('AUC 0.', 'AUC .'),
    }


def arklist(h):
    a = {k: v for k, v in h.J('data/arklist.json').items() if not k.startswith('_')}
    rows = [[SPN.get(k, k), len(v)] for k, v in a.items()]
    pf = {(p['s'], p['n']): p for p in h.J('static/data/arklist-perf.json')['players']}
    top = []
    for k, v in a.items():
        for e in v:
            n_ = e.split('|')[0]; p = pf.get((k, n_)) or {}
            top.append([n_, f"{SPN.get(k, k)}{' · ' + p['pos'] if p.get('pos') else ''}", p.get('t') or (e.split('|')[1] if '|' in e else ''), len(p.get('g') or [])])
    top.sort(key=lambda r: -r[3])
    n = sum(r[1] for r in rows)
    return {
        'stands': 'my hand-picked players',
        'what': 'The players I picked by hand to follow, one list for each sport.',
        'use': 'The ARKLIST tab on each sport page and the ARKLIST page, which tracks their games.',
        'f': ['a list, picked by hand', 'no model output decides who is on it'],
        'test': {'t': 'the lists now', 'tiles': [['players', str(n), 'on every list'], ['lists with a player', str(sum(1 for r in rows if r[1])), f"of {len(rows)} sports"]]},
        'viz': {'kind': 'bars', 't': 'players on each list', 'unit': '', 'rows': [[r[0], r[1], 1 if r[1] else 0] for r in rows]},
        'top': {'t': 'the ARKLIST · games in the performance log', 'rows': top[:10], 'dec': 0},
        'foot': 'data/arklist.json · games from static/data/arklist-perf.json',
    }


CARDS = [('Three mocks', three_mocks), ('xPick', xpick), ('Team needs and pick rule', team_needs), ('Trades', trades), ('Trade% (NBA)', trade_pct), ('Trade% (NHL)', trade_pct_nhl), ('Sign% (UDFA)', sign_pct),
         ('Reach / value', reach_value), ('Mock sims', mock_sims), ('Draft order', draft_order), ('CBB mock inputs', cbb_inputs), ('xSlot (hockey)', xslot),
         ('Odds', odds), ('Refresh cadence', cadence), ('Freshness / stale tag', freshness), ('Name matching', names), ('Portal era rule', portal_era),
         ('ARKLIST', arklist)]


def cards(h):
    terms = {e['term'] for s in h.J('data/library.json')['sections'] for e in s['entries']}
    out = {}
    for term, fn in CARDS:
        if term not in terms:
            print('  drafts_data: no glossary entry yet, card skipped:', term)
            continue
        try:
            out[term] = fn(h)
        except Exception as e:                  # a missing or reshaped file skips its card, the rest still build
            print(f'  drafts_data: skipped {term}: {type(e).__name__} {e}')
    return out
