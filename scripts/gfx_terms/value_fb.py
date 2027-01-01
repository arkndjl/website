# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Explainer GFX cards for the football player value terms (glossary section "value"): cards(h) -> {term: card}.

Run by scripts/glossary_gfx.py (h = that module: h.J, h.hist, h.best). Every number is read from the site's own fit and
board files when the card is built. A card whose file is missing or has changed shape is skipped with a warning.
"""
import gzip
import json

POS = ('QB', 'RB', 'WR', 'TE', 'OL', 'EDGE', 'DL', 'LB', 'CB', 'S')


def _r3(v):
    return round(float(v), 3)


def _pct(vals, q):
    v = sorted(vals)
    return v[min(len(v) - 1, int(q * len(v)))] if v else None


def _cfb_rows(h):
    """the CFB board's rows as dicts (static/data/cfb-all.json holds them as arrays under `cols`), FBS only"""
    d = h.J('static/data/cfb-all.json')
    rows = [dict(zip(d['cols'], r)) for r in d['rows']]
    return [r for r in rows if r.get('div') == 'FBS'], d['asof']


def _cfb_top(rows, key, k=10):
    q = sorted((r for r in rows if r.get(key) is not None), key=lambda r: -r[key])[:k]
    return [[r['name'], r['pos'], r['team'], r[key], None, r.get('logo')] for r in q]


def _nfl_logo(t):
    return f"/img/nfl/{str(t).split('/')[-1].lower()}.png" if t else None


def college_war(h):
    b, pb = h.J('data/cfb_war_backtest.json'), h.J('data/cfb_war_pos_backtest.json')
    c, t = b['college'], b['team']
    pu = h.J('data/cfb_public_research.json'); pm = pu['metrics']
    rows, asof = _cfb_rows(h)
    line = sorted(pb['used'].items(), key=lambda kv: -kv[1])
    return {
        'stands': 'wins above replacement · CFB',
        'what': 'The wins a college player adds over a replacement starter in a 12-game season.',
        'use': 'The value column on the CFB board, the WAR leaders tab, and team talent.',
        'f': ['WAR = snap share × (line + weight × quality)', f"× {c['winsPerPtSeason']} wins a point of margin a game"],
        'test': {'t': "this season's team win share · R²", 'lo': False, 'unit': '',
                 'rows': [['WAR', pm['WAR']['describe'], 1], ['PFSN grade', pm['PFSN grade over the position median']['describe'], 0],
                          ['recruiting consensus', pm['recruiting consensus']['describe'], 0]],
                 'n': f"{pu['teams']} FBS teams, {pu['season']} · rosters summed by snap share"},
        'viz': {'kind': 'bars', 't': 'the line · points a game', 'unit': '',
                'rows': [[k, v] for k, v in line]},
        'top': {'t': f'FBS leaders · {asof[:4]} season', 'rows': _cfb_top(rows, 'war'), 'dec': 2},
        'foot': f"{c['teamSeasons']} team seasons in the fit · {c['ptsPerWinGame']:.1f} points a win · the QB keeps {b['constants']['qbOwnPerSd']} points per SD",
    }


def waa(h):
    rows, asof = _cfb_rows(h)
    reg = [r['waa'] for r in rows if r.get('waa') is not None and (r.get('snapShare') or 0) >= .4]
    return {
        'stands': 'wins above average · CFB, NFL',
        'what': 'The wins a player adds over an average starter at his position.',
        'use': 'It compares players across positions, and a below-average starter is below 0.',
        'f': ['WAA = WAR − snap share × line', 'line = what an average starter is worth over replacement'],
        'viz': {'kind': 'dist', 't': f'FBS players at 40%+ of snaps · {asof[:4]}', 'unit': '',
                'bins': h.hist(reg, -.3, .5, .05), 'mark': 0, 'marks': [[0, 'avg starter']]},
        'top': {'t': f'FBS leaders · {asof[:4]} season', 'rows': _cfb_top(rows, 'waa'), 'dec': 2, 'sign': True},
        'foot': f'{len(reg):,} players in the picture',
    }


def xv(h):
    c, n = h.J('data/cfb_xv_backtest.json'), h.J('data/nfl_xv.json')
    s, w, m = c['summary'], h.J('static/data/nfl-war.json'), n['backtest']['missed']
    P = sorted((p for p in w['players'] if p.get('xv') is not None), key=lambda p: -p['xv'])[:10]
    return {
        'stands': 'ARK value (formerly XV) · CFB, NFL',
        'what': 'WAR with quality read from the parts of the stat line that track winning.',
        'use': 'The ARKV column on the WAR leaders tabs, and 40% of NFL WAR.',
        'f': ['ARKV = snap share × (line + fitted quality)', 'quality: stat-line parts fit to team margin'],
        'test': {'t': 'CFB team sum vs SRS · r, held out', 'lo': False, 'unit': '',
                 'rows': [['ARKV', s['xv']['srs'], 1], ['WAR quality', s['seasonAvShipped']['srs'], 0], ['refit weights', s['seasonAvRefit']['srs'], 0]],
                 'n': f"{len(c['tests'])} seasons, each fit on the others"},
        'viz': {'kind': 'line', 't': 'CFB team r by season', 'x': 'season (20xx)', 'y': 'r', 'dots': 1,
                'series': [{'n': 'ARKV', 'pts': [[int(y) % 100, v['xv']] for y, v in sorted(c['seven'].items())]},
                           {'n': 'WAR quality', 'pts': [[int(y) % 100, v['seasonAv']] for y, v in sorted(c['seven'].items())]}],
                'ylo': .8, 'yhi': .9},
        'top': {'t': f"NFL leaders · {w['season']} through week {w['week']}",
                'rows': [[p['n'], p['pos'], p['tm'], p['xv'], None, _nfl_logo(p['tm'])] for p in P], 'dec': 2},
        'foot': f"NFL margin lost on {m['games']:,} missed games: ARKV t = {m['xv']['t']}, WAR t = {m['war']['t']}",
    }


def nil(h):
    c = h.J('data/cfb.json')
    f, cur = c['nilFit'], c['nilCurve']
    fv = sorted(int(k) for k in cur)
    P = sorted((p for p in c['players'] if p.get('xnil')), key=lambda p: -p['xnil'])[:10]
    m = lambda v: round(v / 1e6, 2)
    return {
        'stands': 'NIL worth, pay, and gap · CFB, CBB',
        'ab': 'xNIL',
        'what': 'xNIL is what a player is worth on the NIL market now, yNIL is his estimated pay, and zNIL is the gap.',
        'use': 'The NIL columns on the CFB board, team talent, the team builder, and DECT.',
        'f': ['xNIL = position price × on-field value', "yNIL = his share of the school's budget", 'zNIL = xNIL − yNIL'],
        'test': {'t': 'the fitted market',
                 'tiles': [['$M a WAR · P4', f"{f['perWar']['p4'] / 1e6:.1f}", 'a season'],
                           ['$M a WAR · G5', f"{f['perWar']['g5'] / 1e6:.1f}", 'a season'],
                           ['yNIL vs On3', f"{f['ySd']:.2f}".lstrip('0'), 'log SD']],
                 'n': f"{f['yN']} players with an On3 valuation"},
        'viz': {'kind': 'line', 't': 'xNIL by FV · $M', 'x': 'FV', 'y': '$M', 'dots': 1,
                'series': [{'n': 'median', 'pts': [[k, m(cur[str(k)]['p50'])] for k in fv if cur[str(k)].get('p50')]},
                           {'n': 'QB', 'pts': [[k, m(cur[str(k)]['qb'])] for k in fv if cur[str(k)].get('qb')]}]},
        'top': {'t': f"highest xNIL · $M · {c['season']}",
                'rows': [[p['name'], p['pos'], p['team'], m(p['xnil']), f"paid {m(p['ynil']):.1f}" if p.get('ynil') else '', p.get('logo')] for p in P], 'dec': 2},
        'foot': f"football pool ${f['pool'] / 1e9:.2f}B across FBS rosters",
    }


def agencies(h):
    b, t, comp = h.J('data/agencies_board.json')['sports'], h.J('research/agency_tendency.json'), h.J('research/agency_composite.json')
    A = sorted((a for a in b['cfb']['agencies'] if a.get('agencyP') is not None), key=lambda a: -a['agencyP'])[:10]
    tr = sorted(((k, v) for k, v in t['cfb'].items() if v), key=lambda kv: kv[1]['p'])
    return {
        'stands': 'agency tendency scores · CFB, CBB',
        'ab': 'Agency+',
        'what': 'Plus scores for NIL agencies built from their clients, where 100 is the average agency.',
        'use': 'The agencies tabs, and the agency line on player and recruit cards.',
        'f': ['score = 100 + 25 × (s − mean agency) / SD', 's = (sum + k × mean) / (n + k)', 'Agency+ = mean z of Deal and sent'],
        'test': {'t': 'football split-half test · p, passes under .05', 'lo': True, 'unit': '',
                 'rows': [[k + ('+' if v['ship'] else ''), v['p'], 1 if v['ship'] else 0] for k, v in tr],
                 'n': ' · '.join(f"{k} r {v['r']:.2f}".replace(' 0.', ' .').replace('-0.', '-.') for k, v in tr[:3])},
        'viz': {'kind': 'bars', 't': 'rank r · 2025-26 first-round sends', 'unit': '',
                'rows': [['Agency+', comp['score']['rho']], ['sends', comp['sent']['rho'], 0], ['Deal', comp['deal']['rho'], 0],
                         ['Breakout', comp['breakout']['rho'], 0], ['clients', comp['vol']['rho'], 0]]},
        'top': {'t': f"football Agency+ · {h.J('data/agencies_board.json')['asof']}",
                'rows': [[a['agency'], f"{a['n']} client{'' if a['n'] == 1 else 's'}", f"Deal+ {a['dealP']}" if a.get('dealP') is not None else '', a['agencyP']] for a in A], 'dec': 0},
        'foot': f"{len(b['cfb']['clients'])} football and {len(b['cbb']['clients'])} basketball clients on file · rank check on {comp['n']} agencies",
    }


def season_av(h):
    b = h.J('data/cfb_av_backtest.json')
    r2, w = b['test2026']['r2'], b['constants']['w']
    rows, asof = _cfb_rows(h)
    return {
        'stands': 'season approximate value · CFB',
        'ab': 'Season AV',
        'what': "A college player's on-field value for one season, from his snaps, his position, and his quality.",
        'use': 'Team talent, the cost of a college injury, and the fv to war chart.',
        'f': ['Season AV = snap share × position weight × quality', f"quality = Stat+ z + {b['constants']['q']['badge']} badge z + {b['constants']['q']['fv']} FV z"],
        'test': {'t': f"team sum vs 2026 SRS · R², {b['test2026']['teams']} teams", 'lo': False, 'unit': '',
                 'rows': [['Season AV', r2['seasonAv'], 1], ['Stat+ alone', r2['statPlus'], 0], ['summed FV', r2['talentFv'], 0], ['preseason prior', r2['prior'], 0]],
                 'n': f"weights fit on {b['fit']['seasons'][0]}-{str(b['fit']['seasons'][-1])[2:]} · {b['fit']['teams']} team seasons"},
        'viz': {'kind': 'bars', 't': 'position weight', 'unit': '', 'rows': [[k, v] for k, v in sorted(w.items(), key=lambda kv: -kv[1])]},
        'top': {'t': f'FBS leaders · {asof[:4]} season', 'rows': _cfb_top(rows, 'sav'), 'dec': 1},
    }


def _sv_hist(h):
    with gzip.open(h.ROOT / 'scripts/data/sv_hist.json.gz', 'rt') as f:
        return json.load(f)


def sv_nfl_qb(h):
    d, H = h.J('data/nfl_qb.json'), _sv_hist(h)['nfl']
    q = [r for r in H if r['g'] == 'QB' and (r.get('pl') or 0) >= 250]
    ys = sorted({r['y'] for r in q})
    R = sorted((r for r in d['rows'] if r.get('spts') is not None), key=lambda r: -r['spts'])[:10]
    return {
        'stands': 'ARK season value (formerly SV) · NFL quarterbacks',
        'ab': 'ARKSV',
        'what': "A quarterback's points a game over a replacement quarterback, from this season alone.",
        'use': 'The NFL QBs tab, next to WAR, with Proj as the game model\'s quarterback term.',
        'f': ['ARKSV = Σ (aEPA + 0.12) / games', 'aEPA = EPA a play less what the defense allows', 'replacement = −0.12 EPA a play'],
        'viz': {'kind': 'dist', 't': f'QB seasons with 250+ plays · {ys[0]}-{ys[-1]}', 'unit': '',
                'bins': h.hist([r['sv'] for r in q], -6, 16, 1), 'mark': 0, 'marks': [[0, 'repl'], [round(_pct([r['sv'] for r in q], .5), 1), 'median']]},
        'top': {'t': f"ARKSV · {d['season']} through week {d['week']}",
                'rows': [[r['n'], f"{r['plays']} plays", r['t'], r['spts'], f"aEPA {r['aepa']:+.2f}" if r.get('aepa') is not None else '', _nfl_logo(r['t'])] for r in R], 'dec': 1, 'sign': True},
        'foot': f'{len(q):,} quarterback seasons in the picture · plays are dropbacks and QB runs',
    }


def sv_nfl_skill(h):
    d = h.J('data/nfl_season_value.json')
    allr = [dict(r, grp=r['pos']) for r in d['skill']] + [dict(r, grp=r['pos']) for r in d['defense']]
    by = {}
    for r in allr:
        if r.get('pts') is not None:
            by.setdefault(r['pos'], []).append(r['pts'])
    order = [p for p in ('RB', 'WR', 'TE', 'DL', 'LB', 'DB') if p in by]
    R = sorted((r for r in allr if r.get('pts') is not None), key=lambda r: -r['pts'])[:10]
    return {
        'stands': 'ARK season value (formerly SV) · NFL skill, defense',
        'ab': 'ARKSV',
        'what': "A skill player's or defender's points a game over replacement, from this season alone.",
        'use': 'The NFL skill players and defenders tabs, next to WAR.',
        'f': ['skill: EPA a run or target over replacement', 'defenders: credited EPA on plays he made', 'replacement = the level past the starters'],
        'viz': {'kind': 'bars', 't': f"ARKSV of the 10th best at each position · {d['season']}", 'unit': '',
                'rows': [[p, sorted(by[p], reverse=True)[min(9, len(by[p]) - 1)]] for p in order]},
        'top': {'t': f"ARKSV · {d['season']} through week {d['week']}",
                'rows': [[r['n'], r['pos'], r['t'], r['pts'], f"ARKSVAR {r['svar']:.2f}" if r.get('svar') is not None else '', _nfl_logo(r['t'])] for r in R], 'dec': 1, 'sign': True},
        'foot': f"{len(d['skill'])} skill players and {len(d['defense'])} defenders on the tabs",
    }


def sv_cfb(h):
    d = h.J('data/cfb_season_value.json')
    q = [r for r in d['qbs'] if r.get('pts') is not None]
    two = [[r['pts'], r['psv']] for r in q if r.get('psv') is not None and (r.get('plays') or 0) >= 150]
    R = sorted(q, key=lambda r: -r['pts'])[:10]
    return {
        'stands': 'ARK season value (formerly SV) · college football',
        'ab': 'ARKSV',
        'what': "A college player's points a game over replacement from EPA a play, from this season alone.",
        'use': 'The CFB QB ARKSV and skill players tabs, with pARKSV/60 as the read on next season.',
        'f': ['ARKSV = Σ (aEPA − replacement) / games', 'QB and RB adjusted for the defense faced', 'pARKSV/60: three seasons at 1 / .7 / .5, shrunk'],
        'viz': {'kind': 'line', 't': f"QBs with 150+ plays · {d['season']}", 'x': 'ARKSV', 'y': 'pARKSV/60', 'dots': 2, 'ref': 0,
                'series': [{'n': 'QB', 'pts': two}]},
        'top': {'t': f"QB ARKSV · {d['season']} FBS games",
                'rows': [[r['n'], f"{r['plays']} plays", r['t'], r['pts'], f"pARKSV/60 {r['psv']:.1f}" if r.get('psv') is not None else '', r.get('lo')] for r in R], 'dec': 1, 'sign': True},
        'foot': f"{len(q)} quarterbacks and {len(d['skill'])} skill players on the tabs · defenders left out",
    }


def svar(h):
    b, a = h.J('data/cfb_war_backtest.json'), h.J('data/alltime.json')
    q, sk, w = h.J('data/nfl_qb.json'), h.J('data/nfl_season_value.json'), h.J('static/data/nfl-war.json')
    pts = [[r['war'], r['svar']] for r in q['rows'] if r.get('svar') is not None and r.get('war') is not None and (r.get('plays') or 0) >= 100]
    pts2 = [[r['war'], r['svar']] for r in sk['skill'] if r.get('svar') is not None and r.get('war') is not None]
    P = sorted((r for r in a['nfl']['qbs']['peak'] + a['nfl']['players']['peak'] if r.get('svar') is not None), key=lambda r: -r['svar'])
    seen, top = set(), []
    for r in P:
        if (r['n'], r['y']) in seen:
            continue
        seen.add((r['n'], r['y'])); top.append(r)
        if len(top) == 10:
            break
    nflp, cfbp = b['nfl']['ptsPerWin'], 1 / b['college']['slope']
    return {
        'stands': 'ARK season value above replacement (formerly SVAR)',
        'what': "ARKSV's points over replacement for the whole season, turned into wins.",
        'use': 'It sits next to WAR on the ARKSV tabs, the rookie boards, and the all-time peak seasons.',
        'f': ['ARKSVAR = ARKSV points over replacement / points a win', f'NFL {nflp:.1f} points a win · CFB {cfbp:.0f}'],
        'viz': {'kind': 'line', 't': f"NFL {w['season']} · ARKSVAR against WAR", 'x': 'WAR', 'y': 'ARKSVAR', 'dots': 2, 'ref': 0,
                'series': [{'n': 'skill players', 'pts': pts2}, {'n': 'QB', 'pts': pts}]},
        'top': {'t': f"best NFL seasons by ARKSVAR · {a['nfl']['qbs'].get('from', 1999)} on",
                'rows': [[r['n'], str(r['y']), r['tm'], r['svar'], r['pos'], r.get('lo')] for r in top], 'dec': 2},
        'foot': 'every ARKSV test in the game models failed against WAR, so the models keep WAR',
    }


def returners(h):
    n, c = h.J('data/st_returners_nfl.json'), h.J('data/st_returners_cfb.json')
    rows = [dict(r, kind=k.upper()) for k in ('kr', 'pr') for r in n[k]['rows'] if r.get('val') is not None]
    R = sorted(rows, key=lambda r: -r['val'])[:10]
    return {
        'stands': 'return yards over expected',
        'ab': 'Yds+',
        'what': 'Kick and punt return yards over the average return from the same spot, shrunk for sample.',
        'use': 'The returners on the special teams tab. Adj, the shrunk rate, is the rank.',
        'f': ['YOE = return yards − mean from the same spot', 'Adj = Σ YOE / (returns + k)', 'Yds+ = Adj × returns'],
        'test': {'t': 'year-to-year r a return · NFL', 'lo': False, 'unit': '',
                 'rows': [['PR yards', n['pr']['h']['r'], 1], ['PR points', n['pr']['hp']['r'], 0], ['KR yards', n['kr']['h']['r'], 1], ['KR points', n['kr']['hp']['r'], 0]],
                 'n': f"{n['pr']['h']['pairs']} PR and {n['kr']['h']['pairs']} KR pairs of seasons"},
        'viz': {'kind': 'bars', 't': 'k · returns that keep half the rate', 'unit': '',
                'rows': [['NFL KR', n['kr']['h']['k']], ['NFL PR', n['pr']['h']['k']], ['CFB KR', c['kr']['h']['k']], ['CFB PR', c['pr']['h']['k']]]},
        'top': {'t': f"NFL Yds+ · {n['season']} through week {n['note']['week']}",
                'rows': [[r['n'], f"{r['kind']} · {r['ret']} ret", r['t'], r['val'], f"YOE {r['ryoe']:+.1f}", _nfl_logo(r['t'])] for r in R], 'dec': 1, 'sign': True},
        'foot': 'spots are 5-yard bins by season and kick type · fair catches and touchbacks left out',
    }


def development(h):
    d = h.J('data/school_dev.json')
    f, b = d['cfb'], d['cbb']
    R = sorted(f['rows'], key=lambda r: -r['dev'])[:10]
    return {
        'stands': 'development · school and coach',
        'ab': 'DEV',
        'what': 'What a program\'s recruits became over what their recruiting ratings predicted, shrunk by sample.',
        'use': 'The development tabs on the CFB and CBB pages.',
        'f': ['DEV = Σ (outcome − expected) / (n + k)', f"k = {f['k']} signees in football, {b['k']} in basketball"],
        'test': {'t': 'earlier classes predict later ones · t', 'lo': False, 'unit': '',
                 'rows': [['CBB school', b['test']['rolling']['t'], 1], ['CFB school', f['test']['rolling']['t'], 1],
                          ['CBB coach', b['test']['coachSplit']['t'], 1], ['CFB split', f['test']['split']['t'], 0], ['CBB split', b['test']['split']['t'], 0]],
                 'n': f"CFB {f['test']['rolling']['classesWon']} classes · CBB {b['test']['rolling']['classesWon']}"},
        'viz': {'kind': 'dist', 't': f"CFB schools · NFL FV a signee over expected", 'unit': '',
                'bins': h.hist([r['dev'] for r in f['rows']], -1, 2, .25), 'mark': 0, 'marks': [[0, 'as rated']]},
        'top': {'t': f"CFB schools · classes {f['classes'][0]}-{str(f['classes'][-1])[2:]}",
                'rows': [[r['t'], f"{r['n']} signees", r['conf'], r['dev'], f"± {r['se']:.2f}", r.get('logo')] for r in R], 'dec': 2, 'sign': True},
        'foot': f"{f['n']:,} football and {b['n']:,} basketball recruits · school SD {f['tau']} FV".replace(' 0.', ' .'),
    }


def rate(h):
    f, w = h.J('data/nfl_rate_fit.json'), h.J('static/data/nfl-war.json')
    F, st = f['forms'], f['stability']
    FM = F[f.get('form') or 'marcelM']      # the form the fit kept
    P = sorted((p for p in w['players'] if p.get('pxp') is not None and p.get('q')), key=lambda p: -p['pxp'])[:10]
    return {
        'stands': 'points over average per 60 · NFL',
        'ab': 'pXP/60',
        'what': 'The points of margin an NFL player adds over an average regular at his spot per 60 snaps.',
        'use': 'rXP/60 is this season as played, and pXP/60 is the rate NFL OVR and backup watch read.',
        'f': ['rXP/60 = (WAA − ST WAR) × 35.5 / snaps × 60', 'pXP/60: three seasons at 1 / .7 / .5 by snaps,', 'shrunk to a prior the market moves'],
        'test': {'t': 'next-season rate · weighted MSE', 'lo': True, 'unit': '',
                 'rows': [['pXP/60', FM['wmse'], 1], ['plain prior', F['marcel']['wmse'], 0], ['one season', F['shrink1']['wmse'], 0], ['position mean', F['mean']['wmse'], 0]],
                 'n': f"held out {f['years'][0]}-{str(f['years'][1])[2:]} · t = {(FM.get('vs_marcel') or FM.get('vs_marcelM'))['t']} vs {'the plain prior' if FM.get('vs_marcel') else 'one K a player'}"},
        'viz': {'kind': 'bars', 't': 'year-to-year r of the raw rate', 'unit': '',
                'rows': [[g, st[g]['r']] for g in sorted(st, key=lambda g: -st[g]['r'])]},
        'top': {'t': f"pXP/60 · qualified · {w['season']} through week {w['week']}",
                'rows': [[p['n'], p['pos'], p['tm'], p['pxp'], f"rXP/60 {p['xp']:+.2f}" if p.get('xp') is not None else '', _nfl_logo(p['tm'])] for p in P], 'dec': 2, 'sign': True},
        'foot': f"raw rate MSE {F['raw']['wmse']:.3f} · qualified = 40% of his team's snaps on his side".replace(' 0.', ' .'),
    }


def kickers(h):
    n, c = h.J('data/st_kickers_nfl.json'), h.J('data/st_kickers_cfb.json')
    lab = (('pu', 'punt points'), ('far', 'Dist'), ('xp', 'XP'), ('ko', 'KO+'), ('fg', 'FG+'), ('pin', 'Pin'))
    R = sorted((r for r in n['k']['rows'] if r.get('adj') is not None), key=lambda r: -r['adj'])[:10]
    return {
        'stands': 'kicking points over expected',
        'ab': 'FG+',
        'what': 'The points a kicker or punter adds over the average kick from the same spot.',
        'use': 'The kickers and punters on the special teams tab. Adj, the shrunk total, is the rank.',
        'f': ['FG+ = 3 × Σ (made − chance of a make)', 'KO+ = EP of the start vs the mean kickoff', 'Adj = Σ shrunk rate × attempts'],
        'test': {'t': 'year-to-year r a kick · NFL', 'lo': False, 'unit': '',
                 'rows': [[l, n['h'][k]['r'], 1] for k, l in lab],
                 'n': 'one season of FG+ does not repeat, so it is shrunk over his whole window'},
        'viz': {'kind': 'bars', 't': 'k · kicks that keep half the rate', 'unit': '',
                'rows': [[f'NFL {l}', n['h'][k]['k']] for k, l in (('fg', 'FG'), ('ko', 'KO'), ('xp', 'XP'))] + [[f'CFB {l}', c['h'][k]['k']] for k, l in (('fg', 'FG'), ('ko', 'KO'), ('xp', 'XP'))]},
        'top': {'t': f"NFL kickers · Adj · {n['season']} through week {n['note']['week']}",
                'rows': [[r['n'], f"FG {r['fgm']}/{r['fga']}", r['t'], r['adj'], f"FG+ {r['fgp']:+.1f}", _nfl_logo(r['t'])] for r in R], 'dec': 2, 'sign': True},
        'foot': f"punter grade = {n['h']['cv']} × points + {n['h']['cg']} × gross yards a punt (NFL)",
    }


def plus_index(h):
    a = h.J('data/alltime.json')
    Q = sorted((r for r in a['nfl']['qbs']['peak'] if (r.get('q') or {}).get('anyx') is not None), key=lambda r: -r['q']['anyx'])
    ix = [r['q']['anyx'] for r in Q]
    return {
        'stands': 'season plus index · NFL, CFB',
        'ab': 'ANY/A+',
        'what': "A passer's or skill player's season rate against that season's players at his position.",
        'use': 'The all-time QB and player lists, where it puts seasons from different eras on one scale.',
        'f': ['plus = 100 + 25 × (rate − season mean) / season SD', 'ANY/A+ NFL QB · TAY/P+ CFB QB · AY+ CFB RB, WR, TE'],
        'viz': {'kind': 'dist', 't': f"ANY/A+ of the {len(ix)} NFL QB seasons on the all-time list", 'unit': '',
                'bins': h.hist(ix, 50, 170, 10), 'mark': 100, 'marks': [[100, 'avg'], [125, '+1 SD'], [150, '+2 SD']]},
        'top': {'t': f"highest ANY/A+ · NFL · {a['nfl']['qbs'].get('from', 1999)} on",
                'rows': [[r['n'], str(r['y']), r['tm'], r['q']['anyx'], f"ANY/A {r['q']['anya']:.2f}", r.get('lo')] for r in Q[:10]], 'dec': 0},
        'foot': 'no opponent adjustment · display only, no model reads it',
    }


def college_ovr(h):
    """College OVR (scripts/cfb_ovr.py): the test from data/cfb_ovr_fit.json, OVR counts by position and the top ten from the card file"""
    F = h.J('data/cfb_ovr_fit.json'); T = F['test']; sv, a4 = T['served'], T['A4']
    d = h.J('static/data/ovr/cfb.json')
    rows, asof = _cfb_rows(h)
    info = {(r['name'], r['team']): r for r in rows}
    top, seen = [], set()
    for p in d['p']:
        r = info.get((p[0], p[1]))
        if not r or (p[0], p[1]) in seen: continue
        seen.add((p[0], p[1])); top.append([p[0], {'DL': 'DT'}.get(r['pos'], r['pos']), p[1], p[2], None, r.get('logo')])
        if len(top) == 10: break
    by = {}
    for p in d['p']:
        r = info.get((p[0], p[1]))
        if r and p[2] >= 80: by[r['pos']] = by.get(r['pos'], 0) + 1
    return {
        'stands': 'ARK overall · 0-99 · college football',
        'what': 'A grade of the college production we expect from a player next season.',
        'use': 'The OVR column on the CFB board and the OVR tile on CFB player cards.',
        'f': ['rate = next season college WAR at a full share', 'from his last three seasons, years in college, high school grade',
              'OVR on the pro scale · 80 = 4th best on an average FBS team'],
        'test': {'t': "next season's rate · squared error", 'lo': True, 'unit': '',
                 'rows': [['OVR rate', sv['vsBase']['cand'], 1], ["this season's rate", sv['vsBase']['base'], 0],
                          ['backups: OVR', a4['cand'], 0], ['backups: position mean', a4['base'], 0]],
                 'n': f"pairs 2019-24 held out · t = {sv['vsBase']['t']} · backups t = {a4['t']}"},
        'viz': {'kind': 'bars', 't': 'players at OVR 80+ by position', 'unit': '',
                'rows': [[{'DL': 'DT'}.get(k, k), by.get(k, 0)] for k in POS]},
        'top': {'t': f"FBS · OVR for {d['label']}", 'rows': top, 'dec': 0},
        'foot': f"r with next season's rate {sv['base']['r']:.2f} to {sv['model']['r']:.2f} · backups = no graded season · FV is not an input".replace('0.', '.'),
    }


TERMS = (('College WAR', college_war), ('WAA', waa), ('ARKV', xv), ('xNIL / yNIL / zNIL', nil), ('NIL agencies', agencies),
         ('Season AV (college)', season_av), ('ARKSV (NFL QBs)', sv_nfl_qb), ('ARKSV (NFL skill players, defenders)', sv_nfl_skill),
         ('ARKSV (CFB QBs, skill players)', sv_cfb), ('ARKSVAR', svar), ('Yds+ / YOE (returners)', returners),
         ('Development (school / coach)', development), ('rXP/60 / pXP/60 (NFL)', rate), ('FG+ / KO+ (kickers and punters)', kickers),
         ('ANY/A+ / TAY/P+ / AY+', plus_index), ('College OVR (CFB)', college_ovr))


def cards(h):
    have = {e['term'] for s in h.J('data/library.json')['sections'] for e in s['entries']}
    out = {}
    for term, fn in TERMS:
        if term not in have:      # a new entry that has not been built into data/library.json yet
            print(f'  value_fb: no glossary entry yet, card skipped: {term}')
            continue
        try:
            out[term] = fn(h)
        except Exception as e:    # a missing or reshaped file skips the one card
            print(f'  value_fb: card skipped: {term} ({e!r})')
    return out
