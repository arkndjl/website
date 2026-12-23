#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Build data/glossary_gfx.json: what each glossary GFX card on Process draws (assets/js/gfx.js buildTerm).

research/glossary_gfx_base.json = the compact cards (formula + one picture), keyed by the term exactly as in
data/library.json. EXPLAIN below = the explainer cards (portrait): stands for, what, use, formula, a held-out test
against similar metrics, a distribution or calibration picture, and the top 10 from the site's own data files.
Every test number is read from its backtest or fit file at build time (none is typed here); the top 10s and distributions are computed here.
Rerun after a season file or a refit changes:  python3 scripts/glossary_gfx.py
Copy rules (CLAUDE.md): brief, descriptive, unemotional. No adjectives that sell.
"""
import glob, json, math, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
J = lambda p: json.load(open(ROOT / p))


def seasons(pattern, last_complete=True):
    """season files of a per-season folder, oldest first; the season in progress left out when last_complete"""
    out = [J(f) for f in sorted(glob.glob(str(ROOT / pattern)))]
    return out[:-1] if last_complete and len(out) > 1 else out


def hist(vals, lo, hi, step):
    """counts per bin [x0, n], values outside the range go to the end bins"""
    k = int(round((hi - lo) / step))
    n = [0] * k
    for v in vals:
        if v is None or (isinstance(v, float) and math.isnan(v)):
            continue
        i = min(k - 1, max(0, int((v - lo) // step)))
        n[i] += 1
    return [[round(lo + i * step, 4), c] for i, c in enumerate(n)]


def best(rows, key, name='n', k=10):
    """top k by key, one row per player (his best season)"""
    seen, out = set(), []
    for p in sorted((p for p in rows if p.get(key) is not None), key=lambda p: -p[key]):
        if p[name] in seen:
            continue
        seen.add(p[name]); out.append(p)
        if len(out) == k:
            break
    return out


def span(a, b):
    return f'{a} to {b}'


def const(path, name):
    """a module constant read from a script's source (`NAME = ...` or `A, NAME = x, y`), for the formula lines"""
    src = (ROOT / path).read_text()
    m = re.search(r'^([A-Z_, ]*\b' + name + r'\b[A-Z_, ]*?)\s*=\s*([^#\n]+)', src, re.M)
    names, vals = [n.strip() for n in m.group(1).split(',')], m.group(2).strip()
    v = eval(vals, {'__builtins__': {}})
    return v[names.index(name)] if len(names) > 1 else v


def d3(v, n=3):
    """.030 from 0.03: a rate with no leading zero"""
    return f'{v:.{n}f}'.replace('0.', '.', 1)


def yr2(a, b):
    """2011-26 from 2011, 2026"""
    return f'{int(a)}-{str(int(b))[2:]}'


def nba():
    S = seasons('static/data/nba-xpm/20*.json')
    rows = []
    for d in S:
        q = 1000 * d['games'] / 82
        rows += [dict(p, lab=d['label'], xpm=p.get('txpm', p.get('xpm')))   # as the board shows it
                 for p in d['players'] if (p.get('mp') or 0) >= q]
    yrs = span(S[0]['label'], S[-1]['label'])
    top = lambda k: [[p['n'], p['lab'], p['tm'], p[k]] for p in best(rows, k)]
    last = [p for p in S[-1]['players'] if (p.get('mp') or 0) >= 1000 * S[-1]['games'] / 82]
    A = J('data/nba_xpm_research_nov03.json')            # the blend grid (weight on DPM, leave one season out) and the VORA audit
    g, lo = A['fixed_grid'], A['candidates']['C1_one_weight']['loso']
    ts = f"{lo['n']} team seasons {yr2(min(lo['picks']), max(lo['picks']))}"
    K, REP = const('scripts/nba_xpm.py', 'VORX_K'), const('scripts/nba_xpm.py', 'VORX_REP')
    va = A['vorx_audit']
    xpm = {
        'stands': 'ARK Plus-Minus (formerly XPM) · NBA',
        'what': 'The points a player adds per 100 possessions over an average player, as played.',
        'use': 'It is the headline number on every NBA board, and it feeds VORA, the game models, and the CBB FV target.',
        'f': ['ARKPM = .5 DPM + .5 BPM + team adjustment + lineups', 'O-ARKPM, D-ARKPM: same blend each side', 'defense adds .4 × z(minutes a game)'],
        'parts': [['DARKO DPM (databallr)', .5], ['Basketball-Reference BPM', .5]],
        # against xpmhoops.com's XPM and the published metrics on the same players (scripts/research/xpmhoops_dec18/test.py:
        # their file lists 1,000+ possessions, so everyone else takes one value for every metric)
        'test': (lambda P: {'t': "next season's team net rating · R²", 'lo': False, 'unit': '',
                            'rows': [[{'our XPM': 'ARKPM', 'our pXPM': 'pARKPM', 'DPM': 'DARKO DPM'}.get(k, k), v['r2'], 1 if k == 'our XPM' else 0]
                                     for k, v in sorted(P['team']['net'].items(), key=lambda kv: -kv[1]['r2'])],
                            'n': f"same players · ahead of xpmhoops in {len(P['pairs']) - P['team']['net']['our XPM']['pairsTheirsBetter']}, "
                                 f"LEBRON in {P['xpmVsLebron']['pairsBetter']} of {len(P['pairs'])} season pairs"})(J('data/xpmhoops_research.json')),
        'viz': {'kind': 'dist', 't': f"qualified players {S[-1]['label']}", 'unit': '',
                'bins': hist([p.get('txpm', p['xpm']) for p in last], -6, 10, 1), 'mark': 0, 'marks': [[REP, 'repl'], [0, 'avg']]},
        'top': {'t': f'best qualified season per player · {yrs}', 'rows': top('xpm'), 'dec': 1, 'sign': True},
        'foot': 'qualified = 1,000 MP a 82 games · BPM only where no DPM row',
    }
    vorx = {
        'stands': 'Value Over Replacement ARKPM (formerly VORX) · NBA',
        'what': 'The wins a player adds over a replacement player across his minutes.',
        'use': 'The ARKPM and rookie boards sort by it by default, and contract value converts it to dollars.',
        'f': [f'VORA = {d3(K)} × (ARKPM + {-REP:g}) × MP / 48', f'replacement ARKPM {REP:g} · {d3(K)} wins a point'],
        'test': {'t': 'team wins from summed value · RMSE in wins', 'lo': True, 'unit': '',
                 'rows': [['on ARKPM', va['xpm']['loso_rmse_wins'], 1], ['on shrunk ARKPM', va['sxpm']['loso_rmse_wins'], 0]],
                 'n': f"leave one season out · {ts} · fitted slope {d3(va['xpm']['k_all'], 4)}"},
        'viz': {'kind': 'bars', 't': 'VORA at 2,000 MP', 'unit': '',
                'rows': [[f'ARKPM {REP:g}', 0]] + [[f'ARKPM +{x}' if x else 'ARKPM 0', round(K * (x - REP) * 2000 / 48, 2)] for x in (0, 2, 4, 6)]},
        'top': {'t': f'best season per player · {yrs}', 'rows': top('vorx'), 'dec': 1},
        'foot': f'constants fit to team wins, {ts}',
    }
    px = J('data/nba_pxpm_research.json'); k = px['ship'][0]
    p5 = J('scripts/research/dxpm_nov30/round5.json')['sides']; p6 = J('scripts/research/dxpm_nov30/round6.json')
    pxpm = {
        'stands': 'predictive ARKPM · NBA',
        'what': "Next season's ARKPM from three seasons weighted by minutes, shrunk to a role mean and aged.",
        'use': "It is the read on small samples and on next season's level, since a short hot stretch is shrunk toward the role mean.",
        'f': [f'({k} × role mean + Σ w MP × ARKPM)', f'/ ({k} + Σ w MP)  · w 1 / {px["ship"][1]:g} / {px["ship"][2]:g}', '+ aging to next season · defense reads D-ARKPM as shown'],
        'test': {'t': "next season's team net rating · R²", 'lo': False, 'unit': '',
                 'rows': [['pARKPM', p5['net']['pARKPM']['team'], 1], ['ARKPM', p5['net']['ARKPM']['team'], 0], ['BPM', p5['net']['BPM']['team'], 0],
                          ['DPM', p5['net']['DPM']['team'], 0], ['pARKPM before', p6['d']['net']['live'], 0]],
                 'n': f"9 season pairs · player RMSE on next season's ARKPM {p6['d']['rmse']['board']:.2f}, before {p6['live']['rmse']['board']:.2f}"},
        'viz': {'kind': 'bars', 't': "next season's team offense and defense · R²", 'unit': '',
                'rows': [['pO-ARKPM', p5['o']['pO-ARKPM']['team'], 1], ['O-DPM', p5['o']['O-DPM']['team'], 0], ['O-BPM', p5['o']['O-BPM']['team'], 0],
                         ['pD-ARKPM', p5['d']['pD-ARKPM']['team'], 1], ['D-DPM', p5['d']['D-DPM']['team'], 0], ['D-BPM', p5['d']['D-BPM']['team'], 0]]},
        'top': {'t': f'best qualified season per player · {yrs}', 'rows': top('sxpm'), 'dec': 1, 'sign': True},
    }
    return xpm, vorx, pxpm


def nhl():
    S = seasons('static/data/nhl-war/20*.json')
    fit = J('data/nhl_war.json'); NP = J('data/nhl_public_research.json')['metrics']
    wts = J('data/nhl_war_fit.json')['wts']                 # the Marcel weights, newest season first
    fy = yr2(min(s['season'] for s in fit['seasons']), max(s['season'] for s in fit['seasons'] if s['games'] >= 82))
    rows = [dict(p, lab=d['label']) for d in S for p in d['players']]
    yrs = span(S[0]['label'], S[-1]['label'])
    sk = [p for p in S[-1]['players'] if p.get('grp') != 'G' and (p.get('toi') or 0) >= 500]
    war = {
        'stands': 'wins above replacement · NHL',
        'what': 'The wins a player added over a replacement-level player, from what happened on the ice.',
        'use': 'It is descriptive value, who drove results this season, and it sums to team goal differential.',
        'f': ['5v5 on-ice xG vs teammates', '+ PP xG / 5 + PK / 4', '+ finishing + penalties', f"÷ {fit['goalsPerWin']} goals a win"],
        'test': {'t': "the team's goal differential, same season · R²", 'lo': False, 'unit': '',
                 'rows': [['WAR', NP['WAR']['describe'], 1], ['points a 60', NP['points a 60']['describe'], 0], ['goals a 60', NP['goals a 60']['describe'], 0]],
                 'n': f"next season: WAR {d3(NP['WAR, skaters']['team'])}, points {d3(NP['points a 60']['team'])}, pWAR {d3(NP['pWAR']['team'])} · {fy}"},
        'viz': {'kind': 'dist', 't': f"skaters 500+ min · {S[-1]['label']}", 'unit': '',
                'bins': hist([p['war'] for p in sk], -2, 6, .5), 'mark': 0, 'marks': [[0, 'repl']]},
        'top': {'t': f'best season per player · {yrs}', 'rows': [[p['n'], p['lab'], p['tm'], p['war']] for p in best(rows, 'war')], 'dec': 2},
        'foot': 'replacement = outside each team\'s top 13 F / 7 D / 2 G · goalies: GSAx',
    }
    pwar = {
        'stands': 'projected WAR · NHL',
        'what': 'Expected WAR next season, from shrunk and weighted rates and projected ice time.',
        'use': 'It is the forward-looking value behind rosters, trades, backups, and the game model.',
        'f': ['ARKHPM = Marcel rates (' + ' / '.join(d3(w, 2).rstrip('0').rstrip('.') if w < 1 else f'{w:g}' for w in wts) + '), shrunk', 'pWAR = (ARKHPM − repl) × TOI / 60 ÷ goals a win'],
        'test': {'t': 'next-season team goal diff · R²', 'lo': False, 'unit': '',
                 'rows': [['pWAR', fit['r2'], 1], ['points only', fit['r2Points'], 0], ['on-ice xG only', fit['r2OnIceXg'], 0]],
                 'n': f"leave one season out · {fit['teamSeasons']} team seasons"},
        'viz': {'kind': 'bars', 't': 'Marcel weights', 'unit': '', 'rows': [[n, w] for n, w in zip(('last season', '2 back', '3 back'), wts)]},
        'top': {'t': f'highest pWAR, best per player · {yrs}', 'rows': [[p['n'], p['lab'], p['tm'], p['pwar']] for p in best(rows, 'pwar')], 'dec': 2},
    }
    return war, pwar


def soccer():
    S = seasons('static/data/soccer-war/20*.json')
    fit = J('data/soccer_war_fit.json'); PB = J('data/soccer_public_research.json')['metrics']
    rows = [dict(p, lab=d['label']) for d in S for p in d['players']]
    yrs = span(S[0]['label'], S[-1]['label'])
    last = [p for p in S[-1]['players'] if (p.get('min') or 0) >= 900]
    return {
        'stands': 'goals above replacement · soccer',
        'what': 'The goals a season a player adds over a replacement regular, on one scale for every league.',
        'use': 'It is player value on the soccer board and the base of xMV, 1Y / 3Y, and backup watch.',
        'f': ['shrunk per-90 rates × weights', 'on-ice xGA, npxG, xA, xGBuildup, GK saves', f"PAR = GAR × {d3(fit['ptsPerGoal'])} points a goal"],
        'parts': [[n, fit['w'][k]] for n, k in (('xA', 'xas'), ('npxG', 'npxg'), ('xGBuildup', 'bup'), ('on-ice xGA', 'ona')) if k in fit['w']],
        'test': {'t': "next season's club goal difference · R²", 'lo': False, 'unit': '',
                 'rows': [['GAR a 90', PB['GAR/90']['team'], 1], ['market value', PB['market value']['team'], 0], ['on-pitch xGD', PB['on-pitch xGD']['team'], 0],
                          ['G+A a 90', PB['G+A a 90']['team'], 0], ['npxG+xA a 90', PB['npxG+xA a 90']['team'], 0]],
                 'n': f"big five, {PB['GAR/90']['pairs']} season pairs · ahead of market value in {PB['market value']['vs GAR/90']['pairsBetter']} · fit held out {d3(fit['r2Held'])}"},
        'viz': {'kind': 'dist', 't': f"900+ minutes · {S[-1]['label']}", 'unit': '',
                'bins': hist([p['gar'] for p in last], -4, 12, 1), 'mark': 0, 'marks': [[0, 'repl']]},
        'top': {'t': f'best season per player · {yrs}', 'rows': [[p['n'], p['lab'], p['team'], p['gar']] for p in best(rows, 'gar')], 'dec': 1},
        'foot': 'replacement: regulars on each league\'s bottom three sides, less collapsed sides',
    }


def nfl():
    d = J('static/data/nfl-war.json')
    P = d['players']
    W, X, C = J('data/nfl_war.json'), J('data/nfl_xv.json'), J('data/nfl_war_calib.json')
    a, m = W['xvAlpha'], X['backtest']['missed']
    return {
        'stands': 'wins above replacement · NFL',
        'what': 'The wins a player added over a replacement player at his position, on both sides of the ball.',
        'use': 'It is season value on the NFL board, and it feeds team WAR, rookies, and standouts.',
        'f': [f"WAR = {d3(1 - a, 1)} × AV WAR + {d3(a, 1)} × ARKV", f"AV WAR = (AV − repl AV × snaps) × {d3(W['warPerAv'])}"],
        'parts': [['AV WAR', round(1 - a, 2)], ['ARKV (stat lines)', a]],
        'test': {'t': 'margin lost on missed games · t', 'lo': False, 'unit': '',
                 'rows': [['ARKV', m['xv']['t'], 1], ['AV WAR', m['war']['t'], 0]], 'n': f"{m['games']:,} missed games · {yr2(*X['years'])}"},
        'viz': {'kind': 'dist', 't': f"200+ snaps · {d['season']} through week {d['week']}", 'unit': '',
                'bins': hist([p['war'] for p in P if (p.get('sn') or 0) >= 200], -0.25, 1.25, .125), 'mark': 0, 'marks': [[0, 'repl']]},
        'top': {'t': f"{d['season']} season to date", 'rows': [[p['n'], p['pos'], p['tm'], p['war']] for p in sorted(P, key=lambda p: -p['war'])[:10]], 'dec': 2},
        'foot': f"{d3(W['warPerAv'])} wins an AV · {C['teams']} team seasons {yr2(*C['years'])}, r {d3(C['r'], 2)}",
    }


def fv():
    d = J('data/fv_alltime.json')['cbb']
    c = d['check']
    rows = sorted(d['rows'], key=lambda r: -r['fvx'])[:10]
    return {
        'stands': 'future value · 20-80',
        'what': 'A grade of what a prospect becomes at peak, the mean outcome of past players with the profile.',
        'use': 'It ranks every prospect board, and each board has its own scale, graded on absolute talent.',
        'f': ['FV = Σ tier odds × tier outcome', '50 regular · 60 plus · 70 star · 80 generational'],
        'test': {'t': 'CBB held out: grade given vs outcome reached', 'tiles': [['slope', f"{c['slope']:.2f}", '1 = exact'], ['bias', f"{c['bias']:+.1f}", 'FV points'], ['players', f"{c['n']:,}", f"{d['seasons'][0]}-{d['seasons'][1]}"]]},
        'viz': {'kind': 'cal', 't': 'FV given vs outcome FV', 'lo': 20, 'hi': 65,
                'rows': [[b['given'], b['became'], b['n']] for b in c['bands']]},
        'top': {'t': f"highest CBB grades · {d['seasons'][0]}-{d['seasons'][1]}",
                'rows': [[r['name'], str(r['season']), r['team'], r['fv']] + ([f"became {r['out']}"] if r.get('out') else ['']) for r in rows], 'dec': 0},
        'foot': 'outcome = peak NBA value (ARKPM and role) on the FV scale',
    }


def cs2():
    d = J('data/cs2_players.json')
    sc = {s['name']: s['r2'] for s in d['fit']['score']}
    b = sorted(d['board'], key=lambda r: -r['rwa'])
    return {
        'stands': 'ARK round win % added (formerly RWA) · CS2',
        'what': 'The round win % a player adds per round, adjusted for opponents, where 0 is an average tier-1 starter.',
        'use': 'It drives the player board, prospect FV, and the player term in series odds.',
        'f': ['box: round share on per-round stat lines', '+ ½ plus-minus residual', '+ tier lift · opponents credited'],
        'test': {'t': 'next-map round share · R²', 'lo': False, 'unit': '',
                 'rows': [[lab, sc[k], own] for lab, k, own in (('ARKRWA', 'ARK player rating', 1), ('Nov 2 ARKRWA', 'Nov 2 rating (no headshots, damage taken, plus-minus or tier lift)', 0),
                                                              ('no opponent credit', 'no opponent credit', 0), ('K-D per round', 'kills minus deaths per round', 0)) if k in sc],
                 'n': f"held out {d['fit']['held'][0][:7]} on · {d['fit']['score'][0]['n']:,} player-maps"},
        'viz': {'kind': 'dist', 't': 'board', 'unit': '', 'bins': hist([p['rwa'] for p in b], -4, 4, .5), 'mark': 0, 'marks': [[0, 'avg tier-1']]},
        'top': {'t': f"top ARKRWA · maps since {d['first'][:4]}", 'rows': [[p['n'], f"{p['maps']} maps", p['tm'], p['rwa']] for p in b[:10]], 'dec': 2, 'sign': True},
    }


def gleague():
    g = J('data/gleague_callup_fit.json')['tests'][0]
    S = J('static/data/gleague-past.json')['seasons']
    rows = [dict(p, lab=str(s['season'] - 1) + '-' + str(s['season'])[2:]) for s in S for p in s['players'] if p.get('p1') is not None]
    return {
        'stands': 'chance of NBA minutes · G League',
        'what': 'The chance a G League player plays NBA minutes next season, with 500% and xVORA covering bigger roles.',
        'use': 'The G League tab uses it to order who is next up.',
        'f': ['ridge logistic: age, minutes, per-36 box,', 'efficiency, NBA history, draft slot'],
        'test': {'t': 'next season NBA minutes · AUC', 'lo': False, 'unit': '',
                 'rows': [['with G League stats', g['auc'], 1], ['NBA history only', g['auc_hist'], 0]],
                 'n': f"leave one season out · {g['n']:,} player seasons · {g['wins']}/{g['seasons']} seasons won"},
        'viz': {'kind': 'cal', 't': 'predicted vs observed, by decile', 'lo': 0, 'hi': 1, 'pct': True,
                'rows': [[c[0], c[1], c[2]] for c in g['calibration']]},
        'top': {'t': f"highest xVORA (next 3 seasons) · {S[-1]['season'] - 1}-{str(S[0]['season'])[2:]}", 'rows': [[p['n'], p['lab'], p['tm'], p['xv']] for p in best(rows, 'xv')], 'dec': 2},
        'foot': f"base rate {round(g['rate'] * 100)}%",
    }


def nextup():
    d = J('static/data/next-up/nba.json')
    lab = {'nba': 'NBA', 'cbb': 'CBB', 'nhl': 'NHL', 'soccer': 'soccer', 'nfl': 'NFL', 'cfb': 'CFB'}
    B = {sp: J(f'data/{sp}_breakout_fit.json')['breakout'] for sp in lab}     # each sport's fit: the bar, and the final model against the no-signal baseline
    bar = {'nba': lambda b: f"BPM {b['bar']:+.1f}", 'cbb': lambda b: f"BPM {b['L']:+.1f}", 'nhl': lambda b: f"WAR/1k min {b['L']:g}",
           'soccer': lambda b: f"GAR/90 {d3(b['level'])}", 'nfl': lambda b: f"PPR/G {b['L']['WR']:g}", 'cfb': lambda b: f"PFN z {d3(b['L'], 2)}"}
    pcts = [100 * B['cfb']['l_pct'], B['soccer']['level_pct'], J('data/nhl_breakout_fit.json')['L_pct'], float(re.search(r'the (\d+)th percentile', B['cbb']['definition']).group(1))]
    return {
        'stands': 'breakout odds',
        'what': 'The chance of a first season over the quality bar next season, for players never over it.',
        'use': 'It orders the next up tab on every sport page.',
        'f': ['logistic on shrunk value + signals', f'bar ≈ {min(pcts):.0f}-{max(pcts):.0f}th percentile of regulars'],
        'test': {'t': 'held-out t vs no-signal baseline', 'lo': False, 'unit': '',
                 'rows': [[lab[sp], math.floor(B[sp]['final']['t'] * 10 + .5) / 10, 1] for sp in sorted(lab, key=lambda sp: -B[sp]['final']['t'])],
                 'n': 'leave one season out, Holm'},
        'viz': {'kind': 'bars', 't': 'the bar', 'unit': '', 'txt': True,
                'rows': [[lab[sp], bar[sp](B[sp])] for sp in ('nba', 'cbb', 'nhl', 'soccer', 'nfl', 'cfb')]},
        'top': {'t': f"highest NBA BO% · {d['season']}", 'rows': [[p['n'], p['pos'], p['tm'], round(p['p'] * 100)] for p in sorted(d['rows'], key=lambda p: -p['p'])[:10]], 'dec': 0, 'unit': '%'},
        'foot': 'failed: vacated role, coaching change, trend, boosted trees',
    }


def statplus():
    b = J('data/cfb_statplus_backtest.json')['byPosition']
    return {
        'stands': 'production index · CFB',
        'what': 'Production against the position this season, where 100 is average and 25 points is one SD.',
        'use': 'It is on the CFB board, in WAR quality, and a production driver in FV.',
        'f': ['Stat+ = 100 + 25 × z', 'z of the PFN position score vs snap-weighted mean'],
        'test': {'t': 'validity vs NFL AV · r', 'lo': False, 'unit': '',
                 'rows': [[k, v, 1] for k, v in sorted(b.items(), key=lambda kv: -kv[1])], 'n': 'FBS players who reached the NFL'},
        'viz': {'kind': 'scale', 't': 'scale', 'lo': 50, 'hi': 150, 'ticks': [[50, '-2σ'], [75, '-1σ'], [100, 'avg'], [125, '+1σ'], [150, '+2σ']], 'mark': 100},
    }


def ovr_ranges(nba, fit):
    """the OVR ranges, read from the board: the line's two points (median starter, season best), the top-five and all-star
    (top 24) cuts on the NBA board and the replacement the line puts out"""
    o = sorted((p['ovr'] for p in nba['rows'] if p.get('ovr') is not None), reverse=True)
    st_, best, rp = int(fit['starter']), int(fit['top']), int(nba['replOVR'])
    t5, a24 = min(o[4], best - 1), min(o[23], o[4] - 1)
    return [[f"{best}-{fit['cap']}", 'best in the league'], [f"{t5}-{best - 1}", 'top five'], [f"{a24}-{t5 - 1}", 'all-star (top 24)'],
            [f"{st_}-{a24 - 1}", 'starter (top four on a team)'], [f"{rp}-{st_ - 1}", 'rotation'], [f"{fit['floor']}-{rp - 1}", 'below replacement']]


ranges = ovr_ranges


def ovr():
    SH = J('research/ovr_research.json')
    sp_, sh = SH['spread']['nba'], SH['shared']['nba']
    fit = J('data/ovr_fit.json')['scale']
    c = lambda n: const('scripts/ovr.py', n)                 # the scale's constants, as ovr.py holds them
    lab = {'nba': 'NBA', 'nfl': 'NFL', 'nhl': 'NHL', 'soccer': 'Soccer'}     # Noah, Nov 28: these four leagues, team logos, the best player in each
    rows, nba = [], J('data/ovr/nba.json')
    crest, esp = J('data/soccer_logos.json')['tm'], J('data/soccer_logos.json')['espn']
    for sp in lab:
        d = J(f'data/ovr/{sp}.json')
        q = sorted((p for p in d['rows'] if p.get('ovr') is not None and not p.get('out')), key=lambda p: (-p['ovr'], -(p.get('z') or 0)))
        p, tm = q[0], str(q[0].get('tm') or '')
        logo = (f"/img/soccer/{esp[tm]}.png" if tm in esp else f"/img/soccer/tm/{crest[tm]}.png" if tm in crest else None) if sp == 'soccer' else (f"/img/{sp}/{tm.split('/')[0].lower()}.png" if tm else None)
        rows.append([p['n'], lab[sp], tm, p['ovr'], None, logo, [q[k - 1]['ovr'] for k in (10, 50, 100)] + [d['replOVR']]])
    return {
        'stands': 'ARK overall · 0-99 · pro players',
        'sp': ['NBA', 'NFL', 'NHL', 'Soccer'],
        'what': "A grade of a pro player's skill from his sport's most predictive rate, on one scale for every pro sport.",
        'use': 'It is on the OVR boards, in team OVR, and on the OVR tile of pro player and team cards.',
        'f': [f"OVR = {c('PMID'):g} + {c('ASTEP'):g} × (x − s) / (a − s)", f"s {c('PER_TEAM')}th best on an average team · a rank {c('ASTAR'):g} × teams",
              f"soft cap above {c('KNEE'):g} · floor {fit['floor']} · NFL half within position"],
        'test': {'t': 'next-season value · r (NBA held out)', 'lo': False, 'unit': '',
                 'rows': [['shared (live)', sh['shared']['val'], 1], ['league line', sh['piece']['val'], 0],
                          ['plain line', sp_['live']['val'], 0], ['steeper', sp_['k27_knee90']['val'], 0]],
                 'n': f"one season left out at a time · {sh['shared']['of']} seasons · team R² t = {sh['shared']['tTeam']}"},
        'viz': {'kind': 'bars', 'txt': 1, 't': f"OVR ranges · NBA {nba['label']}", 'rows': ranges(nba, fit)},
        'top': {'t': f"best in each league · OVR at rank · {nba['asof'][:10]}", 'rows': rows, 'dec': 0, 'cols': ['10th', '50th', '100th', 'repl']},
        'foot': f"{c('PMID'):g} = the {c('PER_TEAM')}th-best player on an average team in every league · repl = replacement level",
    }


def main():
    out = J('research/glossary_gfx_base.json')
    xpm, vorx, pxpm = nba()
    war, pwar = nhl()
    full = {'ARKPM': xpm, 'VORA': vorx, 'pARKPM (predictive ARKPM)': pxpm, 'NHL WAR': war, 'pWAR / ARKHPM': pwar,
            'GAR (soccer, senior)': soccer(), 'NFL WAR': nfl(), 'FV (future value)': fv(), 'ARKRWA (CS2)': cs2(),
            'G League NBA% / 500% / xVORA': gleague(), 'Next up (breakout odds)': nextup(), 'Stat+': statplus(), 'ARK OVR (overall)': ovr()}
    ab = {'G League NBA% / 500% / xVORA': 'NBA%', 'Next up (breakout odds)': 'BO%', 'pWAR / ARKHPM': 'pWAR', 'ARK OVR (overall)': 'ARK OVR'}
    terms = {e['term'] for s in J('data/library.json')['sections'] for e in s['entries']}
    # every other explainer: one module a glossary section in scripts/gfx_terms/ (cards(h) -> {term: card}, h = this module's helpers)
    import importlib.util, sys
    sys.modules.setdefault('glossary_gfx', sys.modules[__name__])
    for f in sorted((ROOT / 'scripts/gfx_terms').glob('*.py')):
        spec = importlib.util.spec_from_file_location('gfx_terms_' + f.stem, f); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        for k, v in mod.cards(sys.modules[__name__]).items():
            assert k not in full, (f.name, k)
            full[k] = v
    for k, v in full.items():
        assert k in terms, k
        base = {kk: vv for kk, vv in out.get(k, {}).items() if kk in ('ab',)}
        out[k] = dict(base, **v, x=1)
        if k in ab:
            out[k]['ab'] = ab[k]
    for k in out:
        assert k in terms, k
    (ROOT / 'data/glossary_gfx.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n')
    miss = sorted(t for t in terms if not out.get(t, {}).get('x'))
    print('explainers', len(full), 'cards', len(out), 'terms with no explainer', len(miss))
    for t in miss:
        print('  no explainer:', t)


if __name__ == '__main__':
    main()
