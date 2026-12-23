# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Glossary GFX explainer cards for Process > Metrics > player odds (scripts/glossary_gfx.py runs cards(h)).

One builder a term. Every number is read from the fit, backtest or board file named in the builder; a builder that cannot
read its file prints a warning and its term keeps the plain card.
"""
import gzip, json, math


def _pc(x, d=0):
    return round(100 * x, d) if d else int(round(100 * x))


def _f3(x):
    return f'{x:.3f}'.replace('0.', '.', 1) if abs(x) < 1 else f'{x:.3f}'


def _cfb(h):
    d = h.J('static/data/cfb-all.json')
    return [dict(zip(d['cols'], r)) for r in d['rows']]


def _calib(rows):
    """[{pred, n, mean, actual}] -> cal rows"""
    return [[r['mean'], r['actual'], r['n']] for r in rows]


# ---------------------------------------------------------------- draft and return odds
def draft_pct(h):
    b = h.J('data/cfb_draft_pct_backtest.json')
    c = b['chain']
    R = [p for p in _cfb(h) if p.get('draftP') and p.get('draft27') and p.get('consRk')]
    und = sorted((p for p in R if p['consRk'] > 100), key=lambda p: (-p['draftP'], p['consRk']))[:10]
    return {
        'ab': 'Draft%', 'stands': 'draft chance · CFB',
        'what': 'The chance a college football player declares for the next draft and is picked in it.',
        'use': 'The CFB board and draft board. FBS% is capped at one minus it, and the team builder counts returners with it.',
        'f': ['Draft% = P(declares) × P(picked)', 'declares: logit on ln xPick and age on draft day', 'picked: log-normal around the mock xPick'],
        'test': {'t': 'drafted or not, fall boards · log loss', 'lo': True, 'unit': '',
                 'rows': [['Draft%', c['new']['logLoss'], 1], ['model before', c['old']['logLoss'], 0]],
                 'n': f"{c['n']} prospects · {_pc(c['drafted'])}% drafted · PFF boards {b['selection']['fall']['drafts'][0]}-{str(b['selection']['fall']['drafts'][-1])[2:]}"},
        'viz': {'kind': 'cal', 't': 'Draft% given vs drafted', 'lo': 0, 'hi': 1, 'pct': True, 'rows': _calib(c['new']['calib'])},
        'top': {'t': 'highest Draft% outside the consensus top 100', 'rows': [[p['name'], f"{p['pos']} · #{p['consRk']}", p['team'], _pc(p['draftP'], 1), None, p.get('logo')] for p in und],
                'dec': 1, 'unit': '%'},
        'foot': 'the SD of the pick narrows toward the draft · PFF dated boards 2020-26',
    }


def ret_pct(h):
    r = h.J('data/return_drivers.json')
    c, n = r['cfb'], r['news']
    R = [p for p in _cfb(h) if p.get('retP') is not None and p.get('draft27') and p.get('consRk') and p['consRk'] <= 100]
    top = sorted(R, key=lambda p: (-p['retP'], p['consRk']))[:10]
    lk = n['cfb']['kinds']['return']
    return {
        'ab': 'Ret%', 'stands': 'return chance · CFB, CBB',
        'what': 'The chance a draft prospect is back in college next season, which is one minus his chance to declare.',
        'use': 'The draft boards, Draft%, and the returners in the team builder. It is what he will do, and DECT is what pays.',
        'f': ['Ret% = 1 − P(declares)', 'CFB: logit on ln xPick, age, class group', 'CBB: class, era, recruit rank, shrunk BPM, board rank',
              f"a reported return sets it to {_pc(1 - max(lk['lockRate'], n['cbb']['kinds']['return']['lockRate']))}%"],
        'test': {'t': f"CFB, one draft left out · log loss", 'lo': True, 'unit': '',
                 'rows': [['Ret%', c['baselines']['live'], 1], ['class only', c['baselines']['class'], 0], ['class + position', c['baselines']['classPos'], 0],
                          ['base rate', c['baselines']['rate'], 0]],
                 'n': f"{c['n']} prospects · {c['drafts'][0]}-{str(c['drafts'][-1])[2:]} fall boards · t = {c['baselines']['liveVsClass']['t']:.1f}"},
        'viz': {'kind': 'cal', 't': 'Ret% given vs returned · CFB + CBB', 'lo': 0, 'hi': 1, 'pct': True,
                'rows': _calib(c['calib']) + _calib(r['cbb']['stageB']['calibRanked'])},
        'top': {'t': 'highest Ret% in the CFB consensus top 100', 'rows': [[p['name'], f"{p['pos']} · #{p['consRk']}", p['team'], _pc(p['retP'], 1), None, p.get('logo')] for p in top],
                'dec': 1, 'unit': '%'},
        'foot': f"reported returns: {lk['n']} CFB players, {_pc(lk['declared'])}% declared (the model said {_pc(lk['model'])}%)",
    }


def dec_pct(h):
    d = h.J('data/cbb_declare_fit.json')
    r = h.J('data/return_drivers.json')['cbb']['stageB']
    ro = d['stageB']['rankedOnly']
    yrs = sorted(int(k) for k in d['leftRate'])
    return {
        'ab': 'Dec%', 'stands': 'declare chance · CBB',
        'what': 'The chance a college basketball player leaves school for this NBA draft.',
        'use': 'The CBB mocks, where it sets who is in the pool. Ret% on the draft board is one minus it.',
        'f': ['logit: class, era, recruit rank, shrunk BPM', '+ midseason board rank on top', 'seniors and internationals = 100%'],
        'test': {'t': 'board-listed players, one draft left out · log loss', 'lo': True, 'unit': '',
                 'rows': [['Dec%', ro['B'], 1], ['base rate', r['rateRanked'], 0], ['no board rank', ro['A'], 0]],
                 'n': f"{ro['n']} players · {d['stageB']['drafts'][0]}-{str(d['stageB']['drafts'][-1])[2:]} drafts · {_pc(ro['stay'])}% stayed"},
        'viz': {'kind': 'cal', 't': 'Dec% given vs left', 'lo': 0, 'hi': 1, 'pct': True, 'rows': _calib(ro['calibB'])},
        'top': {'t': f"share of underclassmen who left, by draft", 'rows': [[str(y), '', '', _pc(d['leftRate'][str(y)], 1)] for y in yrs[-10:]], 'dec': 1, 'unit': '%'},
        'foot': f"all players, walking forward 2023-26: log loss {_f3(d['held']['logLoss'])} against {_f3(d['base']['logLoss'])} for class and era (t = {d['held']['t']:.1f})",
    }


def dect(h):
    f = h.J('data/dect_fit.json')
    q, nb = f['check']['readings'], f['nba']['check']['readings']
    T = [x for x in f['table'] if x['xPick'] <= 200]
    R = sorted((p for p in _cfb(h) if p.get('dect') is not None and p.get('dectL') in ('C', 'T')), key=lambda p: -p['dect'])[:10]
    lab = {'C': 'College', 'T': 'Transfer'}
    return {
        'stands': 'Declare, Even, College, Transfer · $',
        'what': 'Which choice is worth the most to a draft prospect with eligibility left, counted in dollars.',
        'use': 'The DECT column on the CFB and CBB draft boards. It is what pays him the most, and Ret% is what he will do.',
        'f': ['Declare = rookie deal + later earnings', 'College = xNIL × school pay a market $ + draft a year older', 'Transfer = the same at xNIL · Even = inside one SE'],
        'test': {'t': f"went back to school, by verdict · CFB {f['check']['drafts'][0]}-{str(f['check']['drafts'][-1])[2:]} boards",
                 'tiles': [['College', f"{_pc(q['even']['returnedCollege'])}%", 'went back'], ['Even', f"{_pc(q['even']['returned'])}%", 'went back'],
                           ['Declare', f"{_pc(q['even']['returnedDeclare'])}%", 'went back']],
                 'n': f"{q['n']} prospects · CBB: {_pc(nb['even']['returnedCollege'])}% / {_pc(nb['even']['returned'])}% / {_pc(nb['even']['returnedDeclare'])}%"},
        'viz': {'kind': 'line', 't': 'break-even yNIL by xPick · CFB', 'x': 'xPick', 'y': '$M a season',
                'series': [{'n': 'WR', 'pts': [[x['xPick'], x['ce']] for x in T]}, {'n': 'QB', 'pts': [[x['xPick'], x['ceQB']] for x in T]}]},
        'top': {'t': 'largest edge to staying in college · CFB board · $M', 'rows': [[p['name'], p['pos'], p['team'], p['dect'], lab[p['dectL']], p.get('logo')] for p in R],
                'dec': 2, 'sign': True},
        'foot': f"each side is a certainty equivalent, log utility over ${f['w0']:.0f}M · later years count {f['d']:.2f} a year",
    }


# ---------------------------------------------------------------- transfers
def transfer_pct(h):
    f = h.J('data/cfb_transfer_fit.json')
    t = f['transfer']['test']
    m = h.J('data/cbb_market_fit.json')['move']['test']
    k = t['n'] // len(t['calib'])
    R = sorted((p for p in _cfb(h) if p.get('div') == 'FBS' and p.get('transferP') and (p.get('fv') or 0) >= 50), key=lambda p: -p['transferP'])[:10]
    return {
        'ab': 'Transfer%', 'stands': 'transfer chance · CFB, CBB',
        'what': 'The chance a player is on another roster next season. Transfer%, stay and exit add up to 100%.',
        'use': 'The CFB board, the portal tabs and the team builder, where returners and targets count at their odds.',
        'f': ['ridge logit: stay / transfer / exit', 'class, production, role, recruit rank,', 'record, P(HC change), distance from home'],
        'test': {'t': 'out of time, the latest cycle scored on the ones before',
                 'tiles': [['CFB AUC', _f3(t['auc']), f"log loss {_f3(t['logLoss'])}, base rate {_f3(t['logLossBase'])}"],
                           ['CBB AUC', _f3(m['auc'][1]), f"log loss {_f3(m['loglossRecal'])}, base rate {m['base']:.3f}"]],
                 'n': f"CFB {t['n']:,} players · CBB {m['n']:,} · NIL era only"},
        'viz': {'kind': 'cal', 't': 'Transfer% given vs moved · CFB + CBB', 'lo': 0, 'hi': .75, 'pct': True,
                'rows': [[a, b, k] for a, b in t['calib']] + [list(r) for r in m['calib1']]},
        'top': {'t': 'highest Transfer% · FBS players at FV 50 or better', 'rows': [[p['name'], f"{p['pos']} · {p['cls']}", p['team'], _pc(p['transferP'], 1), None, p.get('logo')] for p in R],
                'dec': 1, 'unit': '%'},
        'foot': f"the top tenth by Transfer% held {_pc(t['top10Share'])}% of the CFB moves",
    }


def land_cbb(h):
    m = h.J('data/cbb_market_fit.json')['land']
    b = dict(zip(m['feats'], m['b']))
    t = m['test']
    f = lambda mi: math.exp(b['hlogmi'] * (math.log1p(mi) - 6.5) + (b['hnear'] if mi < 150 else 0))
    base = f(1000)
    pts = [[mi, round(f(mi) / base, 2)] for mi in (25, 50, 100, 149, 150, 250, 500, 750, 1000, 1500, 2000)]
    return {
        'ab': 'Distance', 'stands': 'miles from home · CBB transfer landing',
        'what': 'Two terms for the miles from a hometown to each school, which are log distance and inside 150 miles.',
        'use': 'The landing odds on the CBB transfer watch and team builder. With no hometown on file both terms are 0.',
        'f': [f"pull = {b['hlogmi']:+.2f} × ln miles {b['hnear']:+.2f} if inside 150", 'added to the landing model for every school'],
        'test': {'t': f"the school he picked in the top 10 of {t['teams']} · {t['test'].replace('->', ' to ')}",
                 'tiles': [['hometown known', f"{_pc(t['top10HomeKnown'], 1)}%", f"{_pc(t['homeKnown'])}% of moves"], ['all moves', f"{_pc(t['top10'], 1)}%", f"n {t['n']:,}"],
                           ['all moves, top 25', f"{_pc(t['top25'], 1)}%", f"median rank {t['medianRank']:.0f}"], ['ten schools at random', f"{1000 / t['teams']:.1f}%", f"10 of {t['teams']}"]],
                 'n': f"fit on {t['train']} · the step in the curve is the 150-mile term"},
        'viz': {'kind': 'line', 't': 'pull of a school by miles from home', 'x': 'miles from his hometown', 'y': '× a school 1,000 miles off',
                'series': [{'n': 'pull', 'pts': pts}], 'ref': 1, 'ylo': 0, 'xlo': 0},
        'foot': 'the hometown comes from the recruiting history, so only ranked recruits have one',
    }


def land(h):
    f = h.J('data/cfb_transfer_fit.json')
    L, t = f['landing'], f['landing']['test']
    c = h.J('data/cbb_market_fit.json')['land']['test']
    pull = f['home']['moves']['pull']
    out = {
        'ab': 'Land%', 'stands': 'landing chance · CFB, CBB',
        'what': 'The chance a player who transfers picks a given school, set against every other school that season.',
        'use': 'The transfer targets on the team builders and the CBB transfer watch. Signings count at Transfer% × Land%.',
        'f': ['conditional logit over every school', 'level step, program talent, record, open minutes,', 'miles from home, his coach moving, a new coach'],
        'test': {'t': 'the school he picked in the top 10, out of time', 'lo': False, 'unit': '%',
                 'rows': [['CFB', _pc(t['top10'], 1), 1], ['CFB at random', round(1000 / t['schools'], 1), 0], ['CBB', _pc(c['top10'], 1), 1], ['CBB at random', round(1000 / c['teams'], 1), 0]],
                 'n': f"CFB {t['n']:,} moves, {t['schools']} schools · CBB {c['n']:,} moves, {c['teams']} schools"},
        'viz': {'kind': 'bars', 't': 'CFB moves by miles from home, × random', 'unit': '', 'rows': [[p['miles'] + ' mi', p['ratio']] + ([0] if p['ratio'] < 1 else []) for p in pull]},
        'foot': f"median rank of the school he picked: CFB {t['medianRank']} of {t['schools']}, CBB {c['medianRank']:.0f} of {c['teams']} · {_pc(L['follow'])}% follow a head coach who moves (CFB)",
    }
    try:
        best = {}
        for T in h.J('static/data/cfb-builder.json')['teams']:
            for q in T.get('plan') or []:
                if q.get('land') and q['land'] > best.get(q['name'], [0, 0, 0, 0])[3]:
                    best[q['name']] = [q['name'], q.get('pos') or '', T['team'], _pc(q['land'], 1), f"from {q.get('team') or ''}", T.get('logo')]
        rows = sorted(best.values(), key=lambda r: -r[3])[:10]
        if rows:
            out['top'] = {'t': 'highest Land% among the CFB team builder targets', 'rows': rows, 'dec': 1, 'unit': '%'}
    except Exception as e:
        print('  players: Land% top left out -', e)
    return out


def fbs_pct(h):
    f = h.J('data/cfb_fcs_up_fit.json')
    t = f['test2025']
    R = sorted((p for p in _cfb(h) if p.get('div') == 'FCS' and p.get('up')), key=lambda p: (-p['up'], -(p.get('fvx') or 0)))[:10]
    return {
        'ab': 'FBS%', 'stands': 'FBS chance · CFB (FCS players)',
        'what': 'The chance an FCS player is on an FBS roster next season.',
        'use': 'The FCS board, and the FCS targets in the team builder. It is capped at one minus Draft%.',
        'f': ['logit on FCS to FBS moves', 'production, team strength, year in school, position'],
        'test': {'t': f"{f['cycles'][-1][0]} to {f['cycles'][-1][1]} moves, out of time · log loss", 'lo': True, 'unit': '',
                 'rows': [['FBS%', t['new']['logLoss'], 1], ['model before', t['old']['logLoss'], 0], ['base rate', t['base']['logLoss'], 0]],
                 'n': f"{t['new']['n']:,} players · {_pc(t['new']['rate'], 1)}% moved up · AUC {_f3(t['new']['auc'])}"},
        'viz': {'kind': 'cal', 't': 'FBS% given vs moved up', 'lo': 0, 'hi': .6, 'pct': True, 'rows': _calib(t['new']['calib'])},
        'top': {'t': 'highest FBS% on the FCS board', 'rows': [[p['name'], f"{p['pos']} · {p['cls']}", p['team'], _pc(p['up']), None, p.get('logo')] for p in R], 'dec': 0, 'unit': '%'},
        'foot': f"fit on {f['n']:,} FCS player seasons, {f['moved']:,} moves · {f['cycles'][0][0]}-{str(f['cycles'][-1][1])[2:]}",
    }


def d1_pct(h):
    f = h.J('data/cbb_lowdiv.json')
    t = f['test']
    d = h.J('static/data/cbb-lowdiv.json')
    R = sorted((dict(zip(d['cols'], r)) for r in d['rows']), key=lambda p: -(p.get('d1P') or 0))[:10]
    return {
        'ab': 'D-1%', 'stands': 'D-I chance · CBB (D-II and D-III players)',
        'what': 'The chance a D-II or D-III player is on a D-I roster next season.',
        'use': 'The D-II / D-III filter on the CBB board, where it scales his FV.',
        'f': ['ridge logit on D-II / D-III box scores', 'production, starts, minutes, team SRS, division', 'FV = 20 + D-1% × V (his line as a D-I season)'],
        'test': {'t': f"{t['cycle']}, out of time · log loss", 'lo': True, 'unit': '',
                 'rows': [['D-1%', t['ll'], 1], ['base rate', t['llBase'], 0]],
                 'n': f"{t['n']:,} players · {t['moved']} moved up · AUC {_f3(t['auc'])}"},
        'viz': {'kind': 'bars', 't': 'moved up, by D-1% rank', 'unit': '%',
                'rows': [['top 25', _pc(t['top']['25'])], ['top 100', _pc(t['top']['100'])], ['top 250', _pc(t['top']['250'])], ['D-II, all', _pc(t['byDiv']['D-II']['rate'], 1), 0],
                         ['D-III, all', _pc(t['byDiv']['D-III']['rate'], 1), 0]]},
        'top': {'t': 'highest D-1% on the board', 'rows': [[p['name'], f"{p['pos']} · {p['div']}", p['team'], _pc(p['d1P'], 1)] for p in R], 'dec': 1, 'unit': '%'},
        'foot': f"fit on {f['n']:,} player seasons, {f['moved']} move-ups · {f['train']}",
    }


# ---------------------------------------------------------------- team builder
def team_builder(h):
    Y = h.J('data/team_years_fit.json')
    f, b = Y['cfb']['h'], Y['cbb']['h']
    B = h.J('static/data/cfb-builder.json')
    R = sorted((t for t in B['teams'] if (t.get('nx') or {}).get('plan')), key=lambda t: -t['nx']['plan']['e'])[:10]
    return {
        'ab': 'team builder', 'stands': 'next season by program · CFB, CBB',
        'what': "Each program's next season, from who comes back, who leaves, the class and the signings the budget buys.",
        'use': 'The team builder tabs and plan cards. The next three seasons come from the roster chain.',
        'f': ['returners × chance to be back', '+ class × chance to be on the field', '+ signings × Transfer% × landing odds',
              f"xW over {B['nxFit'].get('games', 12)} games · wins over a 10th-percentile team"],
        'test': {'t': 'football strength, seasons out · R²', 'lo': False, 'unit': '',
                 'rows': [r for k in ('1', '2', '3') for r in ([f'chain +{k}', f[k]['r2_1'], 1], [f'now +{k}', f[k]['r2_0'], 0])],
                 'n': f"one season held out at a time · NIL era · t = {f['3']['t']} three out"},
        'viz': {'kind': 'line', 't': 'basketball strength · R² by seasons out', 'x': 'seasons out', 'y': 'R²', 'dots': 1, 'ylo': .5, 'yhi': .7,
                'series': [{'n': 'roster chain', 'pts': [[int(k), b[k]['r2_1']] for k in ('1', '2', '3')]},
                           {'n': 'strength now', 'pts': [[int(k), b[k]['r2_0']] for k in ('1', '2', '3')]}]},
        'top': {'t': f"strongest plans · football {B.get('next') or ''} · Elo".replace('  ', ' '),
                'rows': [[t['team'], t.get('conf') or '', t.get('abbr') or '', round(t['nx']['plan']['e']), f"xW {t['nx']['plan']['xw']:.1f}", t.get('logo')] for t in R], 'dec': 0},
        'foot': f"football Elo from the plan's college WAR: R² {_f3(B['nxFit']['r2'])}, n {B['nxFit']['n']} · basketball: the ARK rating of the rotation",
    }


def team_verdict(h):
    src = (('CFB', 'static/data/cfb-builder.json'), ('CBB', 'static/data/cbb-builder.json'), ('NFL', 'static/data/builder/nfl.json'),
           ('NBA', 'static/data/builder/nba.json'), ('NHL', 'static/data/builder/nhl.json'))
    rows = []
    for k, p in src:
        try:
            tv = h.J(p).get('tv') or {}
        except Exception:
            continue
        if tv.get('n'):
            n = tv['n']
            rows.append([f"{k} · top {tv['line']} of {tv['teams']}", f"{n['REBUILD']} rebuild", f"{n['HOLDING']} holding", n['CONTENDER'],
                         f"{n['LAST CALL']} last call · {n['ASCENDING']} ascending"])
    if not rows:
        raise ValueError('no verdict counts')
    return {
        'ab': 'team verdict', 'stands': 'three-season outlook · five leagues',
        'what': 'A label for where a team stands over its next three seasons, from its projected rank in the league.',
        'use': 'The plaque on every team builder card. It reads projections that passed their own tests and has no test of its own.',
        'f': ['rank of projected strength, seasons 1-3', 'against the top seed group and the bottom third'],
        'viz': {'kind': 'bars', 'txt': 1, 't': 'the five verdicts',
                'rows': [['CONTENDER', 'inside the line in seasons 1 and 2'], ['LAST CALL', 'inside the line in season 1 only'],
                         ['ASCENDING', 'outside now, inside by season 3 or up a sixth'], ['HOLDING', 'everything else'],
                         ['REBUILD', 'bottom third in all three seasons']]},
        'top': {'t': 'teams by verdict, now · the bar is contenders', 'rows': rows, 'dec': 0},
        'foot': 'college: the roster chain, seasons 1-3 · pros: value under contract this season and the next two',
    }


# ---------------------------------------------------------------- projections
def pctl(h):
    lab = {'nba': ('NBA', 'vorx', 'VORA'), 'nfl': ('NFL', 'war', 'WAR'), 'nhl': ('NHL', 'war', 'WAR')}
    tiles, cal, n = [], [], 0
    for sp, (L, k, m) in lab.items():
        r = h.J(f'data/pctl_fit_{sp}.json')['report']
        t = r['targets'][k]
        tiles.append([f'{L} {m}', ' / '.join(str(_pc(x)) for x in t['hits']), f"{r['seasons'][0]}-{str(r['seasons'][1])[2:]} · {t['n']:,} player dates"])
        for tg in r['targets'].values():
            cal += [[q, x, tg['n'] / 40] for q, x in zip((.2, .5, .8), tg['hits'])]; n += 1
    d = h.J('static/data/pctl-nba.json')
    R = sorted((p for p in d['players'] if (p.get('ros') or {}).get('vorx')), key=lambda p: -p['ros']['vorx'][1])[:10]
    return {
        'ab': 'P20 / P50 / P80', 'stands': '20th, 50th, 80th percentile · NFL, NBA, NHL',
        'what': 'The low, middle and high end of a projection, for the full season and the rest of the season.',
        'use': 'The projections tabs. One outcome in five should land under P20, and one in five over P80.',
        'f': ['rest of season = rate × exposure', 'rate: Marcel 1 / .7 / .5 with a fitted shrink (NHL skaters\' WAR: pWAR)', 'recalibrated for each season-left bin'],
        'test': {'t': 'share of held-out outcomes under P20 / P50 / P80, in %', 'tiles': tiles, 'n': 'the aim is 20 / 50 / 80'},
        'viz': {'kind': 'cal', 't': f'percentile given vs share under it · {n} stats', 'lo': 0, 'hi': 1, 'pct': True, 'rows': cal},
        'top': {'t': f"NBA rest of season VORA · P50 · {d['games']} team games in", 'rows': [[p['n'], p['pos'], p['tm'], p['ros']['vorx'][1], f"P20 {p['ros']['vorx'][0]:.1f} · P80 {p['ros']['vorx'][2]:.1f}",
                                                                              f"/img/nba/{p['tm'].lower()}.png"] for p in R], 'dec': 1},
        'foot': 'exposure = minutes, ice time or snaps left, with the misses seen in past seasons',
    }


def awards(h):
    F, A = h.J('data/awards_fit.json'), h.J('data/awards.json')
    head = (('nba', 'mvp', 'NBA MVP'), ('nfl', 'mvp', 'NFL MVP'), ('nhl', 'hart', 'Hart'), ('cfb', 'heisman', 'Heisman'), ('cbb', 'wooden', 'Wooden'), ('soccer', 'ballon', "Ballon d'Or"))
    T = [(lab, F[sp][k]['test']) for sp, k, lab in head if F.get(sp, {}).get(k, {}).get('test', {}).get('pass')]
    rows = []
    for sp in ('nba', 'nfl', 'nhl', 'cfb', 'cbb', 'soccer'):
        for r in ((A.get(sp) or {}).get('races') or [])[:2]:
            if not r.get('rows'):
                continue
            p = r['rows'][0]
            tm = str(p.get('tm') or '')
            logo = p.get('logo') or (f"/img/{sp}/{tm.lower()}.png" if sp in ('nba', 'nfl', 'nhl') and tm else None)
            lab = r['label'] if sp in ('cfb', 'cbb', 'soccer') or r['label'] not in ('MVP', 'DPOY', 'ROY', 'OPOY') else f"{sp.upper()} {r['label']}"
            rows.append([p['n'], lab, tm, _pc(p['p'], 1), 'with market' if r.get('mkt') else 'model only', logo])
    rows = sorted(rows, key=lambda r: -r[3])[:10]
    sims = next(iter(A.values()))['sims']
    return {
        'ab': 'Award odds', 'stands': 'chance to win each award',
        'what': 'The chance of each award, from a voter model run on simulated rests of the season.',
        'use': 'The awards tabs. Where a liquid Polymarket market is open the shown number is blended with it.',
        'f': [f'{sims:,} simulated rests of the season', 'each finish scored by a voter model fit on past ballots', 'blend = model^.05 × market^.95, renormalised'],
        'test': {'t': 'log P(winner), voter model against value alone · t', 'lo': False, 'unit': '',
                 'rows': [[lab, t['t'], 1] for lab, t in T], 'n': 'one season left out at a time · Holm across each sport'},
        'viz': {'kind': 'bars', 't': 'chance given to the winner, held out', 'unit': '%',
                'rows': [r for lab, t in T[:4] for r in ([lab, _pc(t['model']['pw'])], ['value alone', _pc(t['null']['pw']), 0])]},
        'top': {'t': "today's favourites", 'rows': rows, 'dec': 1, 'unit': '%'},
        'foot': 'conviction view: P(lead) on this season\'s value alone, no voters and no market',
    }


def exit_hurdle(h):
    E = h.J('data/nhl_exit_fit.json')
    sk, go = E['skaters']['grid'][-1], E['goalies']['grid'][-1]
    nb = h.J('data/nba_proj3y_fit.json')['exit']['res']['1.0']['exit_vs_cp']
    S = h.seasons('static/data/nhl-war/20*.json', last_complete=False)[-1]

    def curve(m):
        out = []
        for a in range(20, 41):
            x = [1, None, a - E['A0'], (a - E['A0']) ** 2, None, None]
            z = sum(b * ((v - mu) / sd if v is not None else 0) for v, mu, sd, b in zip(x, m['mu'], m['sd'], m['b']))
            out.append([a, round(100 / (1 + math.exp(-z)), 1)])
        return out
    R = sorted((p for p in S['players'] if p.get('p3') is not None and p.get('grp') != 'G'), key=lambda p: -p['p3'])[:10]
    return {
        'ab': '3Y', 'stands': 'exit hurdle · NHL, NBA three-year value',
        'what': 'The three-year projection is the chance he plays in the next three seasons times his value if he does.',
        'use': 'The 3Y and IN 3Y columns on the NHL value board, and 3Y on the NBA leaders.',
        'f': ['3Y WAR = stay × WAR if he plays', 'stay: logistic on pWAR pace, age, age², ln TOI, games share', 'NBA: stay × ARKPM if he plays + (1 − stay) × −2'],
        'test': {'t': 'three-year value, one season left out · RMSE',
                 'tiles': [['NHL skaters', f"{sk['rmse'][1]:.3f}", f"from {sk['rmse'][0]:.3f} · t {sk['t']:.1f}"],
                           ['NHL goalies', f"{go['rmse'][1]:.3f}", f"from {go['rmse'][0]:.3f} · t {go['t']:.1f}"],
                           ['NBA', f"{nb['rmse'][0]:.3f}", f"from {nb['rmse'][1]:.3f} · t {nb['t']:.1f}"]],
                 'n': f"IN 3Y error under {math.ceil(round(100 * sk['ilMaxBinErr'], 6))} points in every tenth (skaters), "
                      f"{math.ceil(round(100 * go['ilMaxBinErr'], 6))} (goalies, where chance alone runs to {math.ceil(round(100 * go.get('ilNull95', 0), 6))})"},
        'viz': {'kind': 'line', 't': 'chance an average skater plays, by age · %', 'x': 'age', 'ylo': 0, 'yhi': 100,
                'series': [{'n': 'next 3 seasons', 'pts': curve(sk['stay'])}, {'n': 'in season 3', 'pts': curve(sk['il'])}]},
        'top': {'t': f"highest 3Y WAR · skaters · {S['label']}", 'rows': [[p['n'], f"{p['pos']} · {p['age']}", p['tm'], p['p3'], f"IN 3Y {p['il']}%" if p.get('il') is not None else '',
                                                                 f"/img/nhl/{p['tm'].lower()}.png"] for p in R], 'dec': 1},
        'foot': (f"goalies take IN 3Y on the same check, sized for {E['goalies']['n']:,} goalie-seasons" if E['goalies'].get('il') else
                 'goalies get no IN 3Y column, since their check failed (up to ' + str(math.ceil(100 * go['ilMaxBinErr'])) + ' points off)'),
    }


def game_proj(h):
    n, c = h.J('data/nba_players_fit.json'), h.J('data/cbb_players_fit.json')
    a, b = n['stats']['pra']['acc']['hold'], c['stats']['pra']['acc']['hold']
    mn = n['stats']['min']['acc']['hold']
    d = h.J('data/nba_players.json')
    P = h.best([p for g in d['games'] for p in g['players'] if p.get('pra')], 'pra')
    return {
        'ab': 'game projections', 'stands': 'player lines by game · NBA, CBB, NFL, CFB',
        'what': 'Points, rebounds and assists a game in basketball, and fantasy lines a game in football.',
        'use': 'The players group on Predictions. The NBA version walks the game model\'s minutes and chance to play.',
        'f': ['minutes × rate a minute', '× pace, opponent, minutes freed by teammates out', '× P(play)'],
        'test': {'t': 'points + rebounds + assists, held out · MAE', 'lo': True, 'unit': '',
                 'rows': [['NBA', a['mae'], 1], ['NBA season avg', a['naive'], 0], ['CBB', b['mae'], 1], ['CBB season avg', b['naive'], 0]],
                 'n': f"NBA {n['n']['hold']:,} player games · CBB {c['n']['hold']:,}"},
        'viz': {'kind': 'cal', 't': 'chance over a number vs how often · NBA PRA', 'lo': .2, 'hi': .8, 'pct': True,
                'rows': [[x['p'], x['hit'], x['n'] / 8] for x in n['calib']['pra']['bins']]},
        'top': {'t': f"highest projected PRA · NBA · {d['asof'][:10]}", 'rows': [[p['n'], p['pos'], p['t'], p['pra'], f"{p['min']:.0f} min", f"/img/nba/{p['t'].lower()}.png"] for p in P], 'dec': 1},
        'foot': f"{_pc(n['calib']['pra']['in80'], 1)}% of held-out NBA lines landed inside the 80% range · NBA minutes MAE {mn['mae']:.2f} against {mn['naive']:.2f} for the season average",
    }


def nfl_vor(h):
    d = h.J('static/data/nfl-fantasy.json')
    S, F = d['scoring'], h.J('data/nfl_fantasy_fit.json')
    REPL = {'QB': 13, 'RB': 30, 'WR': 31, 'TE': 13, 'K': 13, 'DST': 13}   # layouts/shortcodes/nflrank.html

    def score(p):
        v = p.get('r') or {}
        w = S['k'] if p['pos'] == 'K' else S['dst'] if p['pos'] == 'DST' else dict(S['std'], rc=S['ppr']['rc'])
        return sum((v.get(k) or 0) * x for k, x in w.items()) + ((v.get('pap') or 0) if p['pos'] == 'DST' else 0)
    by = {}
    for p in d['players']:
        if p['pos'] in REPL:
            by.setdefault(p['pos'], []).append(dict(p, pts=score(p)))
    line, allp = {}, []
    for ps, L in by.items():
        L.sort(key=lambda p: -p['pts'])
        line[ps] = L[min(REPL[ps], len(L)) - 1]['pts']
        allp += [dict(p, vor=p['pts'] - line[ps]) for p in L]
    R = sorted(allp, key=lambda p: -p['vor'])[:10]
    ros = F['ros']
    return {
        'ab': 'VOR', 'stands': 'value over replacement · NFL fantasy',
        'what': "A player's fantasy projection minus the replacement projection at his position, in a 12-team league.",
        'use': 'The overall rank on the Predictions NFL rankings, since a QB and a TE do not fill the same lineup slot.',
        'f': ['VOR = projection − replacement at his position', 'replacement = the first non-starter', 'QB13 · RB30 · WR31 · TE13 · K13 · DST13'],
        'test': {'t': 'rest-of-season points, projection vs actual · r', 'lo': False, 'unit': '',
                 'rows': [r for ps in ('QB', 'RB', 'WR', 'TE') for r in ([ps, ros[ps]['rModel'], 1], [f'{ps} to date', ros[ps]['rBase'], 0])],
                 'n': 'held out seasons · to date = his points a game so far'},
        'viz': {'kind': 'bars', 't': f"replacement line · PPR, rest of season", 'unit': '', 'rows': [[f'{ps}{REPL[ps]}', round(line[ps], 1)] for ps in ('QB', 'RB', 'WR', 'TE', 'K', 'DST') if ps in line]},
        'top': {'t': f"highest VOR · PPR, rest of season · week {d['week']}", 'rows': [[p['n'], p['pos'], p['t'], round(p['vor'], 1), f"{p['pts']:.0f} pts", f"/img/nfl/{str(p['t']).lower()}.png"] for p in R],
                'dec': 1, 'sign': True},
    }


# ---------------------------------------------------------------- standouts, next up, backups
def standouts_nfl(h):
    d = h.J('data/nfl_breakouts.json')
    wk = str(max(int(k) for k in d['weeks']))
    R = sorted(d['weeks'][wk], key=lambda p: -p['ov'])[:10]
    allr = [dict(p, wk=k) for k, v in d['weeks'].items() for p in v]
    best = sorted(allr, key=lambda p: -p['ov'])[:6]
    return {
        'ab': '+WAR', 'stands': 'WAR over expected · NFL young players',
        'what': "A young player's WAR in a week minus the WAR his rate coming into the week said he would post.",
        'use': 'The NFL standouts tab, a list by week. The z beside it shows how far the game sat from his own spread.',
        'f': ['+WAR = WAR − xWAR', 'xWAR = WAR rate a snap before the week × snaps', 'rate: three seasons shrunk to his group, updated in season'],
        'viz': {'kind': 'bars', 't': f"largest +WAR games · {d['season']} through week {wk}", 'unit': '',
                'rows': [[f"{p['n']} · wk {p['wk']}", p['ov']] for p in best]},
        'top': {'t': f"week {wk} · WAR over expected", 'rows': [[p['n'], f"{p['pos']} · yr {p['yr']}", p['t'], p['ov'], f"z {p['z']:.1f}", f"/img/nfl/{str(p['t']).lower()}.png"] for p in R],
                'dec': 3, 'sign': True},
        'foot': f"young = first three seasons, or {d['age']} and under · {d['min']}+ snaps in the week · top {d['top']} a week",
    }


def standouts_cfb(h):
    d = h.J('data/cfb_breakout.json')
    P = [p for p in d['players'] if p.get('jump') is not None]
    R = sorted(P, key=lambda p: -p['jump'])[:10]
    n = {}
    for p in P:
        n[p['pos']] = n.get(p['pos'], 0) + 1
    return {
        'ab': 'Standouts', 'stands': 'rising usage · CFB first and second-year players',
        'what': 'First and second-year QB, RB, WR and TE whose touches and targets are rising.',
        'use': 'The CFB standouts tab. It is a watch list of usage growth, and no model grade is behind it.',
        'f': ['jump = latest games − his games before', 'touches and targets a game'],
        'viz': {'kind': 'bars', 't': f"on the list by position · {d['asof']}", 'unit': '', 'rows': [[k, v] for k, v in sorted(n.items(), key=lambda kv: -kv[1])]},
        'top': {'t': 'largest jumps in touches and targets a game', 'rows': [[p['name'], f"{p['pos']} · {p['cls']}", p['team'], p['jump'], f"{p['before']:g} to {p['last']:g}", p.get('logo')] for p in R],
                'dec': 1, 'sign': True},
    }


def tiers(h):
    lab = (('nba', 'NBA'), ('cbb', 'CBB'), ('nhl', 'NHL'), ('soccer', 'soccer'))
    F = {k: h.J(f'data/{k}_ceiling_fit.json') for k, _ in lab}
    d = h.J('static/data/next-up/nba.json')
    R = sorted((p for p in d['rows'] if p.get('xc') is not None), key=lambda p: -p['xc'])[:10]
    return {
        'ab': 'tiers / CEIL', 'stands': 'usage scaling · next up tiers',
        'what': "A player's projected output at a bigger workload, read from players whose workload changed.",
        'use': 'The tier and CEIL columns on the next up tabs. CEIL is an 80th percentile season one tier up.',
        'f': ['next-season efficiency on this season\'s, shrunk', '+ workload change × context, ridge held out by season', 'CEIL = mean + q × spread, one tier up'],
        'test': {'t': 'CEIL, 80th-percentile loss held out · t', 'lo': False, 'unit': '',
                 'rows': [[L, F[k]['final']['t'], 1] for k, L in lab],
                 'n': ' · '.join(f"{L} {F[k]['final']['won']}/{F[k]['final']['seasons']}" for k, L in lab) + ' seasons won'},
        'viz': {'kind': 'bars', 't': 'workload-up seasons under CEIL · aim 80%', 'unit': '%', 'rows': [[L, _pc(F[k]['coverage']['up'], 1)] for k, L in lab]},
        'top': {'t': f"highest CEIL · NBA next up · {d['season']}", 'rows': [[p['n'], f"{p['pos']} · {p['age']:.0f}", p['tm'], p['xc'], f"pARKPM {p['x']:+.1f}", f"/img/nba/{p['tm'].lower()}.png"] for p in R],
                'dec': 1, 'sign': True},
        'foot': f"NBA and CBB tier = usage +{F['nba']['scen']:g} · soccer SI% +{F['soccer']['scen']:g} · CFB has no tiers, since every test failed",
    }


def backup(h):
    A = h.J('data/backup_age.json')
    S = A['sports']
    d = h.J('data/backup_nba.json')
    R = sorted((p for p in d['rows'] if p.get('xgap') is not None), key=lambda p: -p['xgap'])[:10]
    lab = (('nba', 'NBA'), ('nhl', 'NHL'), ('cbb', 'CBB'), ('nfl', 'NFL'), ('soccer', 'soccer'))
    return {
        'ab': 'xGap', 'stands': 'expected gap · backup watch',
        'what': "A backup's value minus his starter's, projected over the next two seasons with the age gap added.",
        'use': 'The backup watch tabs, which list second and third-string players who grade above a starter.',
        'f': ['Gap = backup value − starter value', 'xGap = a + b × Gap + c × age gap', f"over the next {A['horizon']} seasons · college: class gap"],
        'test': {'t': 'two-season gap, walking forward · t against the gap alone', 'lo': True, 'unit': '',
                 'rows': [[L, S[k].get('tSwap', S[k]['t']), 1] for k, L in lab if S[k].get('t') is not None and S[k].get('tSwap', S[k]['t']) < 0],
                 'n': ' · '.join(f"{L} {S[k]['held']:,}" for k, L in lab if S[k].get('held')) + ' held pairs'},
        'viz': {'kind': 'bars', 't': "share of today's gap that holds (b)", 'unit': '', 'rows': [[L, S[k]['b']] for k, L in lab]},
        'top': {'t': f"highest xGap · NBA · {d['label']}", 'rows': [[p['name'], p['pos'], p['team'], p['xgap'], f"over {p['starter']['name']}", p.get('logo')] for p in R], 'dec': 1, 'sign': True},
        'foot': 'NFL projects from the pXP/60 gap · NHL adds the Marcel GAR a 60 gap, soccer the p/90 gap · CFB borrows the CBB fit',
    }


def comps(h):
    c = h.J('data/cfb_comps.json')
    hk = h.J('data/hockey_comps.json')
    w = {'z': 'production z', 'years': 'years in school', 'ht': 'height', 'hs': 'recruit grade', 'wt': 'weight', 'lvl': 'level', 'ath': 'testing'}
    sh = c['shape']['heldOut']
    out = {
        'ab': 'Comps', 'stands': 'nearest past profiles · CFB, hockey',
        'what': 'The past players whose profile sits closest to his, shown in the player dropdown.',
        'use': 'A read beside the grade. Hockey stage 3-4 comps also feed FV, and everywhere else they are display only.',
        'f': ['distance = Σ weight × (z gap)²', f"CFB pool: {c['pool']['rows']:,} profiles, classes {c['pool']['classes'][0]}-{str(c['pool']['classes'][-1])[2:]}",
              f"hockey: nearest {hk['k']}, stages 3 and 4"],
        'test': {'t': 'CFB outcome tiers held out · ranked probability score', 'lo': True, 'unit': '',
                 'rows': [['FV model', sh['shipped']['rps'], 1], ['+ comp mix', sh['+ comp mix']['rps'], 0], ['comps alone', sh['comps alone']['rps'], 0], ['base rates', c['baseRatesRps'], 0]],
                 'n': f"{c['shape']['rows']:,} players · comp mix t = {sh['+ comp mix']['t']}, so CFB comps stay display only"},
        'viz': {'kind': 'bars', 't': 'CFB distance weights', 'unit': '', 'rows': [[w.get(k, k), v] for k, v in sorted(c['weights'].items(), key=lambda kv: -kv[1]) if v]},
        'foot': f"hockey pools: {len(hk['stages']['3']['rows']):,} stage 3 and {len(hk['stages']['4']['rows']):,} stage 4 player seasons",
    }
    try:
        cc = h.J('static/data/cfb-comps.json')
        lg = {(p['name'], p['team']): p for p in _cfb(h)}
        rows = []
        for key, v in cc['players'].items():
            n, t = key.split('|')
            q = cc['pool'][v[0][0]]
            pl = lg.get((n, t), {})
            rows.append([n, pl.get('pos') or '', t, v[0][1], f"{q[0]} {str(q[2])[2:]}", pl.get('logo')])
            if len(rows) == 10:
                break
        out['top'] = {'t': 'nearest comp and its distance · top of the CFB board', 'rows': rows, 'dec': 2}
    except Exception as e:
        print('  players: Comps top left out -', e)
    return out


def p90(h):
    S = h.seasons('static/data/soccer-war/20*.json', last_complete=False)[-1]
    P = [p for p in S['players'] if p.get('pg90') is not None and (p.get('min') or 0) >= 900]
    crest, esp = h.J('data/soccer_logos.json')['tm'], h.J('data/soccer_logos.json')['espn']
    logo = lambda t: f"/img/soccer/{esp[t]}.png" if t in esp else f"/img/soccer/tm/{crest[t]}.png" if t in crest else None
    R = sorted(P, key=lambda p: -p['pg90'])[:10]
    out = {
        'ab': 'p/90', 'stands': 'predictive ARKSV a 90 · soccer',
        'what': 'The predictive ARKSV rate, from this season and the two before, shrunk toward his position, aged, and moved by his market value.',
        'use': 'The soccer leaders, depth chart, next up and backup watch. It is the most predictive soccer metric on players.',
        'f': ['ARKSV a 90 at weights 1 / .5 / .25', 'shrunk toward the position mean of regulars', 'an age term past 29 by position', 'plus ln of his market value against the league'],
        'viz': {'kind': 'dist', 't': f"900+ minutes · {S['label']}", 'unit': '', 'bins': h.hist([p['pg90'] for p in P], -.2, .5, .05), 'mark': 0, 'marks': [[0, 'repl']]},
        'top': {'t': f"highest p/90 · 900+ minutes · {S['label']}", 'rows': [[p['n'], f"{p['pos']} · {p['age']:.0f}" if p.get('age') else p['pos'], p['team'], p['pg90'], f"ARKSV {p['sv']:.2f}" if p.get('sv') is not None else '', logo(p['team'])] for p in R], 'dec': 3, 'sign': True},
    }
    try:
        r, t = h.J('research/pwar_round2.json')['soccer'], h.J('data/soccer_pg90_cal.json')['test']
        out['test'] = {'t': 'next-season ARKSV a 90 · weighted squared error', 'lo': True, 'unit': '',
                       'rows': [['p/90', t['wmse'] * 1000, 1], ['without market value', t['base_wmse'] * 1000, 0]],
                       'n': f"× 1,000 · {r['n']:,} player seasons · t = {t['t']}, {t['won']} of {t['seasons']} seasons"}
    except Exception as e:
        print('  players: p/90 test left out -', e)
    return out


def lean(h):
    F = h.J('data/recruit_commit_fit.json')
    L = F['cfb']['list']
    j = L['more']['joint']['with']
    T = h.J('data/recruit_commit_leans.json')['cfb']
    R = sorted(((n, v, y) for y in T for n, v in T[y].items()), key=lambda r: -r[1][1])[:10]
    D = F['cfb']['distance']
    return {
        'ab': 'ARK lean', 'stands': 'recruit commitment odds · CFB, CBB',
        'what': 'The chance an uncommitted recruit signs with each school on his recruitment list.',
        'use': 'The Team cell on the recruit class tabs shows his top school, and the team builder reads it for targets.',
        'f': ['conditional logit over his list (3+ schools)', 'program pull and tier, grade × tier, distance, home state,', 'conversion rate, Elo · CFB: visits and expert picks'],
        'test': {'t': f"CFB, the school he signed with · log loss, walk-forward by class", 'lo': True, 'unit': '',
                 'rows': [['+ conversion, Elo', -j['ll'], 1], ['+ grade, distance', -L['final']['ll'], 0], ['+ tier', -L['base']['ll'], 0], ['program pull', -L['pullOnly']['ll'], 0]],
                 'n': f"{j['n']:,} recruits · top-1 {_pc(L['pullOnly']['top1'], 1)}% to {_pc(j['top1'], 1)}% · before visits and picks"},
        'viz': {'kind': 'bars', 't': 'CFB signings by miles from home', 'unit': '%', 'rows': [[k.replace('-+', '+') + ' mi', _pc(v, 1)] for k, v in D.items()]},
        'top': {'t': f"strongest leans · CFB classes {min(T)}-{max(T)[2:]}", 'rows': [[n, f"class of {y}", v[0], v[1], None, f"/img/cfb/logos/{v[2]}.png" if len(v) > 2 and v[2] else None] for n, v, y in R], 'dec': 0, 'unit': '%'},
        'foot': f"top-3 hit {_pc(L['pullOnly']['top3'], 1)}% to {_pc(j['top3'], 1)}% · recency weight {L['more']['joint']['decay']} a class",
    }


BUILD = [('Draft%', draft_pct), ('Ret%', ret_pct), ('Dec%', dec_pct), ('DECT', dect), ('Transfer% (Xfer%)', transfer_pct),
         ('Transfer landing (CBB): distance from home', land_cbb), ('Land% (transfer landing)', land), ('FBS%', fbs_pct), ('D-1%', d1_pct),
         ('team builder', team_builder), ('team verdict', team_verdict), ('P20 / P50 / P80 projections', pctl), ('Award odds', awards),
         ('Exit hurdle (NHL / NBA 3Y)', exit_hurdle), ('Player game projections', game_proj), ('NFL fantasy VOR', nfl_vor),
         ('Standouts (NFL)', standouts_nfl), ('Standouts (CFB)', standouts_cfb), ('Next up tiers (usage scaling)', tiers), ('Backup watch / xGap', backup),
         ('Comps', comps), ('p/90 (soccer)', p90), ('ARK lean (recruit commitment)', lean)]


def cards(h):
    terms = {e['term'] for s in h.J('data/library.json')['sections'] for e in s['entries']}
    out = {}
    for term, fn in BUILD:
        if term not in terms:
            print('  players: no glossary entry yet for', term); continue
        try:
            out[term] = fn(h)
        except Exception as e:   # a missing or reshaped file skips that card, the term keeps its plain one
            print('  players: skipped', term, '-', type(e).__name__, e)
    return out
