# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Explainer GFX cards for the Process glossary section "Team ratings" (scripts/glossary_gfx.py runs cards(h)).
Every number is read from the fit, backtest or board file named in its builder; a missing or odd file skips that card."""
import os

NAMES = {}


def cards(h):
    J, ROOT = h.J, h.ROOT
    out = {}

    def logo(p):
        return p if p and p.startswith('/') and os.path.exists(str(ROOT) + '/static' + p) else None

    def pro(sp, t):
        return logo(f'/img/{sp}/{str(t).lower()}.png')

    def card(term):
        def deco(fn):
            try:
                c = fn()
                if c:
                    out[term] = c
            except Exception as e:   # one missing or reshaped file skips its card, not the run
                print(f'  teams.py: skipped "{term}": {type(e).__name__}: {e}')
            return fn
        return deco

    pct = lambda v, d=1: round(100 * v, d)
    d2 = lambda v: f'{v:.2f}'     # a test value as text: two decimals where the renderer would round 10.05 to 10
    rng = lambda p: f"rank {p['rkLo']}-{p['rkHi']}" if p.get('rkLo') is not None else ''
    full = J('data/pro_team_names.json')
    nba, nfl, nhl, cbb, soc = (J(f'data/{k}_games.json') for k in ('nba', 'nfl', 'nhl', 'cbb', 'soccer'))
    cfbr, cfbt, cfbm = J('data/cfb_rank.json'), J('data/cfb_teams.json'), J('data/cfb_model.json')
    cfb_by = {t['tid']: t for t in cfbr['teams']}
    cbb_logo = {p['t']: logo(p.get('logo')) for p in cbb['power']}
    crest = lambda p: logo(f"/img/soccer/{p['id']}.png")

    # each ranking's rows in one shape: name, code, logo, the board row
    def boards():
        cf = sorted(cfbr['teams'], key=lambda t: t['rk'])
        return [('CFB', [(t['team'], t['abbr'], logo(t['logo']), t) for t in cf]),
                ('NFL', [(full['nfl'].get(p['t'], p['t']), p['t'], pro('nfl', p['t']), p) for p in sorted(nfl['power'], key=lambda p: p['rk'])]),
                ('CBB', [(p['t'], p['conf'], logo(p['logo']), p) for p in sorted(cbb['power'], key=lambda p: p['rk'])]),
                ('NBA', [(full['nba'].get(p['t'], p['t']), p['t'], pro('nba', p['t']), p) for p in sorted(nba['power'], key=lambda p: p['rk'])]),
                ('NHL', [(full['nhl'].get(p['t'], p['t']), p['t'], pro('nhl', p['t']), p) for p in sorted(nhl['power'], key=lambda p: p['rk'])]),
                ('Soccer', [(p['n'], p['ab'], crest(p), p) for p in sorted(soc['power'], key=lambda p: p['rk'])])]

    @card('ARK Ranking')
    def _():
        rec = J('data/rank_record.json')['cbb']
        ap, co = rec['polls']['ap'], rec['polls']['coaches']
        rows = []
        for sp, B in boards():
            for n, code, lg, p in B[:2]:
                rows.append([n, sp, code, pct(p['p1'], 0), rng(p), lg])
        return {
            'stands': 'power ranking · every sport',
            'what': "Each sport's power ranking, which is the game model's neutral-site rating put in order.",
            'use': "The ARK Ranking tab on every sport page. The picks already read the same number.",
            'f': ['rank = the order of the game model rating', 'range = 80% of the true rank, 4,000 draws', 'at the rating sd measured on past seasons'],
            'test': {'t': 'CBB games after each poll: share the higher-ranked team won',
                     'tiles': [['vs AP poll', f"{pct(ap['all']['ark'])}%", f"AP {pct(ap['all']['poll'])}% · t = {ap['all']['t']}"],
                               ['vs coaches', f"{pct(co['all']['ark'])}%", f"poll {pct(co['all']['poll'])}% · t = {co['all']['t']}"],
                               ['both ranked', f"{pct(ap['bothRanked']['ark'])}%", f"AP {pct(ap['bothRanked']['poll'])}%"]],
                     'n': f"{ap['all']['n']:,} games · {rec['seasons'][0]}-{str(rec['seasons'][-1])[2:]}"},
            'viz': {'kind': 'line', 't': 'ARK vs the AP poll, by season', 'x': 'season (20xx)', 'y': '% right', 'ylo': 70, 'yhi': 85,
                    'series': [{'n': 'ARK', 'pts': [[r['S'] - 2000, pct(r['ark'])] for r in ap['bySeason']]},
                               {'n': 'AP poll', 'pts': [[r['S'] - 2000, pct(r['poll'])] for r in ap['bySeason']]}]},
            'top': {'t': 'the top two in each ranking · chance it is the true No. 1', 'rows': rows, 'dec': 0, 'unit': '%'},
            'foot': 'polls: games between two teams where at least one was ranked, after each release',
        }

    @card('CFB rating')
    def _():
        ev = cfbr['evidence']
        I = {i['key']: i for i in ev['inputs']}
        lab = {'elo': 'Elo', 'ctl': 'game control', 'eff': 'EPA/play', 'conf': 'P4 tier', 'situ': 'situational', 'st': 'special teams'}
        top = sorted(cfbr['teams'], key=lambda t: -t['rating'])[:10]
        return {
            'stands': 'team rating · CFB',
            'what': 'Points against an average FBS team on a neutral field.',
            'use': 'The CFB ARK Ranking, the game projections and the season sims all read it.',
            'f': ['rating = Elo + opponent-adjusted EPA/play', '+ P4 tier + game control + special teams', '+ situational · games add home, rest, travel'],
            'test': {'t': f"{ev['testSeason']} games · log loss", 'lo': True, 'unit': '',
                     'rows': [['full rating', ev['full']['logLoss'], 1], ['Elo alone', I['elo']['alone']['logLoss'], 0],
                              ['control alone', I['ctl']['alone']['logLoss'], 0], ['EPA alone', I['eff']['alone']['logLoss'], 0],
                              ['context only', ev['context']['logLoss'], 0]],
                     'n': f"fit on {ev['trainSeason']}, scored on {ev['testSeason']} · {ev['nTest']} games"},
            'viz': {'kind': 'bars', 't': 'share of the rating spread', 'unit': '%',
                    'rows': [[lab.get(i['key'], i['key']), pct(i['share'])] for i in sorted(ev['inputs'], key=lambda i: -i['share'])]},
            'top': {'t': f"highest rating · week {cfbr['week']}", 'rows': [[t['team'], t['rec'], t['abbr'], t['rating'], rng(t), logo(t['logo'])] for t in top], 'dec': 1, 'sign': True},
            'foot': f"win sd in the sims {cfbm['report']['params']['sigma']} points · context = home, rest, travel and the other game terms alone",
        }

    @card('NFL rating')
    def _():
        fit = J('data/nfl_games_fit.json')
        hk = next(k for k in fit['test'] if 'held' in k)
        mk, ij = fit['mktTest'][hk], fit['injTest'][hk.split(' ')[0]]
        lab = {'elo': 'Elo', 'qb': 'starting QB', 'rest': 'rest', 'home': 'home', 'inj': 'injuries', 'mkt': 'market rating', 'mv': 'market rating, QB in', 'ret': 'return game', 'ir': 'injured reserve'}
        top = sorted(nfl['power'], key=lambda p: -p['rating'])[:10]
        return {
            'stands': 'team rating · NFL',
            'what': "Expected margin against an average team on a neutral field, with this week's QB and injuries.",
            'use': 'The NFL ARK Ranking, the game projections and the season sims.',
            'f': ['margin = Elo + starting QB + rest + home', '+ injuries + market rating + return game', 'injury cost = WAR a game × 36 × P(miss)'],
            'test': {'t': f"margin error · MAE, {hk.split(' ')[0]} held out", 'lo': True, 'unit': '',
                     'rows': [['model', d2(mk['with']['mae']), 1], ['no injuries', d2(ij['without']['mae']), 0], ['no market', d2(mk['without']['mae']), 0], ['closing line', d2(mk['line']), 0]],
                     'n': f"{mk['with']['games']:,} games"},
            'viz': {'kind': 'bars', 't': 't of each fitted term', 'unit': '',
                    'rows': [[lab.get(k, k), v] for k, v in sorted(fit['t'].items(), key=lambda kv: -kv[1])]},
            'top': {'t': f"highest rating · week {nfl['week']}", 'rows': [[full['nfl'].get(p['t'], p['t']), p['rec'], p['t'], p['rating'], rng(p), pro('nfl', p['t'])] for p in top], 'dec': 1, 'sign': True},
            'foot': f"win sd {fit['sd']} points",
        }

    @card('CBB rating')
    def _():
        fit = J('data/cbb_games_fit.json')
        hk = next(k for k in fit['test'] if 'held' in k)
        T, dis = fit['test'][hk], fit['dis']['margin']['held']
        pt = fit['priorTest']
        top = sorted(cbb['power'], key=lambda p: -p['rating'])[:10]
        return {
            'stands': 'team rating · CBB',
            'what': 'Expected margin against an average D-I team on a neutral floor.',
            'use': 'The CBB ARK Ranking, the game projections, season odds and tournament odds.',
            'f': ['margin = adjusted efficiency × possessions', '+ Elo + game control + injuries + ESPN BPI', '+ market disagreement · 50% of 3-point luck out'],
            'test': {'t': f"margin error on lined games · MAE, {hk.split(' ')[0]} held out", 'lo': True, 'unit': '',
                     'rows': [['model', dis['mae'], 1], ['no market gap', dis['maeWithout'], 0], ['closing line', T['maeLine'], 0]],
                     'n': f"{dis['games']:,} games · market gap t = {dis['t']}"},
            'viz': {'kind': 'line', 't': "preseason prior vs the season's rating · r", 'x': 'season (20xx)', 'y': 'r', 'ylo': .8, 'yhi': 1,
                    'series': [{'n': 'prior', 'pts': [[r['season'] - 2000, r['rPrior']] for r in pt]},
                               {'n': 'last season', 'pts': [[r['season'] - 2000, r['rLast']] for r in pt]}]},
            'top': {'t': f"highest rating · {cbb['asof'][:10]}", 'rows': [[p['t'], p['rec'], p['conf'], p['rating'], rng(p), logo(p['logo'])] for p in top], 'dec': 1, 'sign': True},
            'foot': f"win sd {fit['sd']} points · prior: returning minutes, transfers and top-5 FV",
        }

    @card('NBA rating')
    def _():
        fit = J('data/nba_games_fit.json')
        hk = next(k for k in fit['test'] if 'held' in k)
        T, D = fit['test'][hk], fit['drop']
        yr = hk.split(' ')[0]
        dk = 'mae' + yr.replace('-', '_')
        top = sorted(nba['power'], key=lambda p: -p['rating'])[:10]
        return {
            'stands': 'team rating · NBA',
            'what': "Expected margin against an average team on a neutral floor, with the current roster and today's injury report.",
            'use': 'The NBA ARK Ranking, the game projections and the season sims.',
            'f': ['margin = Elo + net rating + market rating + market player values', '+ home + lineup value + playoff Elo + rest', 'lineup value = ARKPM × minutes × chance to play'],
            'test': {'t': f'margin error · MAE, {yr} held out', 'lo': True, 'unit': '',
                     'rows': [['model', d2(T['maeModel']), 1], ['no rest', d2(D['rest'][dk]), 0], ['no market', d2(D.get('mkt+mv', D['mkt'])[dk]), 0], ['no lineup', d2(D['lin'][dk]), 0], ['closing line', d2(T['maeLine']), 0]],
                     'n': f"{T['games']:,} games"},
            'viz': {'kind': 'cal', 't': 'win chance given vs games won', 'lo': .5, 'hi': 1, 'pct': True,
                    'rows': [[c['model'], c['won'], c['n']] for c in fit['calib']]},
            'top': {'t': f"highest rating · {nba['asof'][:10]}", 'rows': [[full['nba'].get(p['t'], p['t']), p['rec'], p['t'], p['rating'], rng(p), pro('nba', p['t'])] for p in top], 'dec': 1, 'sign': True},
            'foot': f"win sd {fit['sd']} points · 25% of 3-point luck taken out",
        }

    @card('NHL rating')
    def _():
        fit = J('data/nhl_games_fit.json')
        hk = next(k for k in fit['test'] if 'held' in k)
        T, ev = fit['test'][hk], fit['evidence']
        lab = {'elo': 'Elo', 'xg': 'xG rating', 'b2b': 'back-to-back', 'home': 'home', 'rv': 'lineup value', 'g': 'goals rating', 'gk': 'goalie'}
        top = sorted(nhl['power'], key=lambda p: -p['rating'])[:10]
        return {
            'stands': 'team rating · NHL',
            'what': 'Win chance from a logistic on Elo, an expected-goals rating, back-to-backs, home and lineup value.',
            'use': 'The NHL ARK Ranking, the game projections and the season sims. The rating reads in goals.',
            'f': ['logit = Elo + xG rating + back-to-back', '+ home + lineup value',
                  f"xG rating: ridge, half-life {fit['params']['hl']} days, {fit['params']['car']:g} carries".replace('0.', '.')],
            'test': {'t': f"win chance on lined games · log loss, {hk.split(' ')[0]} held out", 'lo': True, 'unit': '',
                     'rows': [['model', T['logLossLinedModel'], 1], ['closing line', T['logLossMarket'], 0]],
                     'n': f"{T['lined']:,} games · t vs the line {T['tVsMarket']}"},
            'viz': {'kind': 'bars', 't': 'held-out t of each kept term', 'unit': '',
                    'rows': [[lab.get(k, k), v['tHeld']] for k, v in sorted(ev.items(), key=lambda kv: -kv[1]['tHeld']) if v.get('kept') and k in lab]},
            'top': {'t': f"highest rating · goals a game · {nhl['asof'][:10]}", 'rows': [[full['nhl'].get(p['t'], p['t']), p['rec'], p['t'], p['rating'], rng(p), pro('nhl', p['t'])] for p in top], 'dec': 2, 'sign': True},
            'foot': 'totals use xG, goals, the market total and the starting goalie',
        }

    @card('Soccer rating')
    def _():
        fit = J('data/soccer_games_fit.json')
        H = fit['vsClose']['hold']
        g0 = next(t for t in fit['tests'] if t['name'] == 'goals ratings only')
        ls = soc['leagueStrength']
        nm = {k: (v.get('name') or v.get('n') or k) if isinstance(v, dict) else k for k, v in soc['leagues'].items()}
        top = sorted(soc['power'], key=lambda p: -p['rating'])[:10]
        return {
            'stands': 'team rating · soccer',
            'what': 'Goals a match against an average big-five club on neutral ground, on one scale for every league.',
            'use': 'The soccer ARK Ranking, the league tabs, the UEFA cups and MLS.',
            'f': ['Poisson attack and defence in each league', '+ league strength from cross-league matches', f"blend: market goals, xG, squad value · rho {fit['params']['rho']}".replace('-0.', '−.')],
            'test': {'t': f"big five 1X2 · log loss, held out from {fit['holdFrom']}", 'lo': True, 'unit': '',
                     'rows': [['model', H['model'], 1], ['goals only', g0['holdBy']['dom'], 0], ['closing line', H['close'], 0]],
                     'n': f"{H['n']:,} matches · t vs the close {H['t']}"},
            'viz': {'kind': 'bars', 't': 'league strength · goals a match', 'unit': '',
                    'rows': [[nm[k], v] for k, v in sorted(ls.items(), key=lambda kv: -kv[1]) if nm.get(k, k) != k][:9]},
            'top': {'t': f"highest rating · {soc['asof'][:10]}", 'rows': [[p['n'], p['rec'], nm.get(p['lg'], p['lg']), p['rating'], rng(p), crest(p)] for p in top], 'dec': 2, 'sign': True},
        }

    @card('Managers (soccer)')
    def _():
        M = J('data/soccer_extra.json')['managers']
        ci = {c[0]: i for i, c in enumerate(M['cols'])}
        R = M['rows']
        sh, mp, gd = ci['Shrunk'], ci['MP'], ci['GD +/-']
        res = J('data/soccer_manager_research.json')
        v = res['vsModel']['1-6 mid']
        ids = {p['n']: p['id'] for p in soc['power']}
        top = sorted(R, key=lambda r: -r[sh])[:10]
        return {
            'ab': 'Managers',
            'stands': 'results above expectation · soccer',
            'what': "League goal difference a match above the game model's pre-match expectation, by manager.",
            'use': 'The soccer managers tab. It describes past results, and it is not a term in the game model.',
            'f': ['residual = actual GD − expected GD, 90 minutes', 'shrunk = residual × MP / (MP + 40)'],
            'test': {'t': "first six matches after a change in season: points a match over the model",
                     'tiles': [['tuning', f"{v['tune']['pts']:+.3f}".replace('0.', '.'), f"t = {v['tune']['t']} · {v['tune']['n']:,} matches"],
                               ['held out', f"{v['hold']['pts']:+.3f}".replace('0.', '.'), f"t = {v['hold']['t']} · {v['hold']['n']:,} matches"]],
                     'n': 'tuned 2013-22 · held out from 2023'},
            'viz': {'kind': 'dist', 't': f"shrunk GD a match · {len(R)} managers", 'bins': h.hist([r[sh] for r in R], -.3, .4, .05), 'mark': 0, 'marks': [[0, 'model']]},
            'top': {'t': 'most above expectation · shrunk GD a match', 'rows': [[f"{r[ci['Manager']]} · {r[ci['Last club']]}", f"{r[mp]} MP", '', r[sh], f"raw {r[gd]:+.2f}".replace('0.', '.'), logo(f"/img/soccer/{ids.get(r[ci['Last club']])}.png")] for r in top], 'dec': 2, 'sign': True},
            'foot': M.get('note', '') + ' · 100+ league matches',
        }

    @card('Tennis ARK')
    def _():
        tn = J('data/tennis.json')
        fit = J('data/tennis_fit.json')
        H = fit['held']['all']
        rows = []
        for tour in ('atp', 'wta'):
            for p in sorted(tn['tours'][tour]['players'], key=lambda p: -p['ark'])[:5]:
                rows.append([p['n'], tour.upper(), str(p.get('nat') or '').upper(), pct(p['ark']), f"Elo {p['elo']}", logo(f"/img/flags/{p.get('nat')}.png")])
        return {
            'stands': 'win chance vs the average top 50 · tennis',
            'what': "Win chance against the average top-50 player in a best of three, over the tour's 52-week surface mix.",
            'use': 'The ATP and WTA ARK Rankings, the match odds and the 12 to 36 month projections.',
            'f': ['surface Elo + games-won rating', '+ serve and return point ratings (Markov chain)', '+ CP × pARKPA gap / 10 (points added)'],
            'test': {'t': 'match winner · log loss, held out 2023-26', 'lo': True, 'unit': '',
                     'rows': [['ARK', H['ll'], 1], ['ratings only', H['ll_ratings'], 0], ['Elo', H['ll_elo'], 0], ['ranking points', H['ll_points'], 0]],
                     'n': f"{H['n']:,} tour main-draw matches · fit 2012-22"},
            'viz': {'kind': 'cal', 't': 'win chance given vs matches won', 'lo': .5, 'hi': 1, 'pct': True,
                    'rows': [[c['pred'], c['won'], c['n']] for c in fit['calib']]},
            'top': {'t': f"top five on each tour · {tn['asof'][:10]}", 'rows': rows, 'dec': 1, 'unit': '%'},
            'foot': 'ratings only = the blend without the context terms',
        }

    @card('CS2 ARK')
    def _():
        cs = J('data/cs2.json')
        fit = J('data/cs2_fit.json')
        S = fit['score']['all']
        m = {x['name']: x['ll'] for x in S['models']}
        g = J('data/cs2_players_fit.json')['game']
        live = g['share'] if len(g['w']['top']) > 4 else g
        top = sorted(cs['teams'], key=lambda t: -t['ark'])[:10]
        return {
            'stands': 'series win chance vs the average top 20 · CS2',
            'what': 'Series win chance against the average top-20 team.',
            'use': 'The Counter-Strike ARK Ranking and the match odds. There are no picks.',
            'f': ['player Elo that follows players between rosters', '+ team map rating with veto + region offsets', '+ Valve VRS points + mean ARKRWA and round share of the five'],
            'test': {'t': 'series winner · log loss, held out', 'lo': True, 'unit': '',
                     'rows': [['CS2 ARK', round(live['all']['ll1'], 4), 1], ['no player terms', m['ARK + VRS'], 0], ['no map term', m['ARK + VRS without the team map term'], 0], ['team-name Elo', m['team-name Elo'], 0],
                              ['ARK alone', m['ARK rating'], 0], ['VRS points', m['VRS points'], 0]],
                     'n': f"{S['n']:,} series from {str(fit['held'] if isinstance(fit['held'], str) else fit['held'][0])[:7]}"},
            'viz': {'kind': 'cal', 't': 'win chance given vs series won', 'lo': .5, 'hi': 1, 'pct': True,
                    'rows': [[c['exp'], c['obs'], c['n']] for c in fit['calibration']]},
            'top': {'t': f"highest ARK · {cs['asof'][:10]}", 'rows': [[t['n'], t.get('rg') or '', '', pct(t['ark']), f"Elo {t['elo']}", logo(f"/img/cs2/{t['k']}.png")] for t in top], 'dec': 1, 'unit': '%'},
        }

    @card('World rank')
    def _():
        w, fit = J('data/esea_world.json'), J('data/esea_rate_fit.json')
        lv = w['levels']
        rows = [[f'{rg} {dv}', round(lv[rg][dv])] for rg in ('EU', 'NA') for dv in ('Advanced', 'Main', 'Intermediate') if dv in lv.get(rg, {})]
        na = sorted((t for t in w['teams'].values() if t.get('rg') == 'NA' and t.get('n')), key=lambda t: (t['w'], -t['s']))[:10]
        return {
            'stands': 'one ladder of pro teams and ESEA fives · CS2',
            'what': "An ESEA five's place on one ladder of ARK-rated teams and ESEA fives.",
            'use': "1NT's headline rank, every ESEA opponent's rank, and CS2 Tiers 5 and 6.",
            'f': ['ESEA player Elo, division levels fit on results', '+ one offset a region onto the pro scale', 'rank = 1 + ARK teams and ESEA fives above it'],
            'test': {'t': f"ESEA match winner · log loss, seasons {fit['heldFrom']} on", 'lo': True, 'unit': '',
                     'rows': [['world rating', fit['new']['held'], 1], ['Nov 23 rating', fit['base']['held'], 0], ['coin', fit['held']['coin'], 0]],
                     'n': f"{fit['held']['n']:,} matches · t = {d2(fit['new']['tMonth'])} by month"},
            'viz': {'kind': 'bars', 't': 'median five by division · pro scale', 'unit': '', 'rows': rows},
            'top': {'t': f"highest NA ESEA fives · {w['asof']}", 'rows': [[t['n'], t['d'], '', t['w'], f"T{t['t']}", None] for t in na], 'dec': 0},
            'foot': f"of {w['now']['of']:,} teams ({w['now']['pool']} ARK-rated, {w['now']['esea']} ESEA fives) · {w['link']['NA']['n'] + w['link']['EU']['n']:,} players tie the two scales",
        }

    @card('Elo')
    def _():
        rows = []
        src = [('CFB', [(t['team'], t['abbr'], logo(t['logo']), t['elo']) for t in cfbt['teams']]),
               ('NFL', [(full['nfl'].get(p['t'], p['t']), p['t'], pro('nfl', p['t']), p['elo']) for p in nfl['power']]),
               ('CBB', [(p['t'], p['conf'], logo(p['logo']), p['elo']) for p in cbb['power']]),
               ('NBA', [(full['nba'].get(p['t'], p['t']), p['t'], pro('nba', p['t']), p['elo']) for p in nba['power']]),
               ('NHL', [(full['nhl'].get(p['t'], p['t']), p['t'], pro('nhl', p['t']), p['elo']) for p in nhl['power']])]
        for sp, B in src:
            for n, code, lg, e in sorted(B, key=lambda r: -r[3])[:2]:
                rows.append([n, sp, code, e, '', lg])
        el = [t['elo'] for t in cfbt['teams'] if t.get('elo')]
        return {
            'stands': 'rating from results · every sport',
            'what': 'A rating from results and margin, where 1500 is average.',
            'use': "One input to every ARK Ranking. Each sport's game model weighs it against its other terms.",
            'f': ['rating moves by K × (result − expected)', '1500 = average · in CS2, +400 = 10 to 1'],
            'viz': {'kind': 'dist', 't': f"CFB Elo · {len(el)} FBS teams · {cfbt['asof']}", 'bins': h.hist(el, 1000, 2000, 50), 'mark': 1500, 'marks': [[1500, 'average']]},
            'top': {'t': 'the two highest Elo in each league', 'rows': rows, 'dec': 0},
            'foot': 'CFB Elo starts from a preseason prior · tennis Elo is on wins, at every level',
        }

    @card('Game control')
    def _():
        cf = J('data/cfb_control_backtest.json')['variants']
        ship = next(v for v in cf.values() if v['params'].get('carry') == 1 and v['params'].get('kind') is None)['shipped']['mae']['held']
        cb = J('data/control_research_cbb.json')
        cbh = cb['rows'][cb['shipped']]['held']
        nb = J('data/control_research_nba.json')['best']['held']
        T = [t for t in cfbr['teams'] if t.get('parts')]
        top = sorted(T, key=lambda t: -t['parts']['ctl'])[:10]
        tt = lambda v: f'{v:.1f}'
        return {
            'ab': 'Control',
            'stands': 'game control · CFB, CBB',
            'what': 'How much of each game a team spent with the win in hand.',
            'use': 'A term in the CFB and CBB ratings, and the Control part of the ARK Ranking.',
            'f': ['time-weighted win chance from score and clock', 'opponent-adjusted · carried across seasons'],
            'test': {'t': 'held-out margin error with the term added · t',
                     'tiles': [['CFB', tt(ship['t']), f"shipped · {ship['n']:,} games"], ['CBB', tt(cbh[1]), f"shipped · {cbh[2]:,} games"],
                               ['NBA', tt(nb['t']), f"failed · {nb['n']:,} games"]],
                     'n': 'below zero = less error'},
            'viz': {'kind': 'dist', 't': f'control part of the CFB rating · points', 'bins': h.hist([t['parts']['ctl'] for t in T], -10, 12, 2), 'mark': 0, 'marks': [[0, 'average']]},
            'top': {'t': f"most control · CFB rating points · week {cfbr['week']}", 'rows': [[t['team'], t['rec'], t['abbr'], t['parts']['ctl'], f"rank {t['rk']}", logo(t['logo'])] for t in top], 'dec': 1, 'sign': True},
        }

    @card('Talent / TvE')
    def _():
        T = [t for t in cfbt['teams'] if t.get('tve') is not None and t.get('talent') is not None]
        top = sorted(T, key=lambda t: -t['tve'])[:10]
        return {
            'ab': 'TvE',
            'stands': 'talent versus Elo · CFB',
            'what': 'Talent is the value of the projected starters by FV, and TvE is Elo against the Elo talent predicts, in SD.',
            'use': 'The CFB team talent tab and the ARK Ranking. Above 0 the team is playing over its talent.',
            'f': ['Talent = Σ expected college WAR a season at FV', 'over the projected starting 22', 'TvE = (Elo − Elo expected from Talent) / SD'],
            'viz': {'kind': 'line', 'dots': 2, 't': f"Talent and Elo · {len(T)} FBS teams · {cfbt['asof']}", 'x': 'Talent', 'y': 'Elo',
                    'ylo': 1000, 'yhi': 2000,
                    'series': [{'n': 'teams', 'pts': [[t['talent'], t['elo']] for t in T]}, {'n': 'Elo expected from Talent', 'pts': [[t['talent'], t['eloExp']] for t in T]}]},
            'top': {'t': 'playing most above talent · TvE', 'rows': [[t['team'], f"{t['rec']['w']}-{t['rec']['l']}", t['abbr'], t['tve'], f"talent rank {t['talentRk']}", logo(t['logo'])] for t in top], 'dec': 2, 'sign': True},
        }

    @card('Season odds')
    def _():
        sd = J('data/rank_sd.json')
        ck = {'NFL': sd['nfl']['byCheckpoint'], 'CBB': sd['cbb']['byCheckpoint'], 'CFB': sd['cfb']['byCheckpoint'], 'NBA': sd['nba']['readBack']['byCheckpoint']}
        W = {'CBB': sd['cbb']['walk'], 'CFB': sd['cfb']['walk'], 'NBA': sd['nba']['readBack']['walk']}
        rows = []
        for sp, v in W.items():
            rows += [[f'{sp} shrinking', v['nll'], 1], [f'{sp} flat sd', v['nllFlat'], 0]]
        cf = sorted(cfbm['sim'], key=lambda s: -s['natl'])[:2]
        top = ([[s['team'], 'CFB', s['abbr'], pct(s['natl']), f"{s['rec']}", logo(s['logo'])] for s in cf]
               + [[full['nfl'].get(p['t'], p['t']), 'NFL', p['t'], pct(p['sb']), f"xW {p['wins']}", pro('nfl', p['t'])] for p in sorted(nfl['power'], key=lambda p: -p['sb'])[:2]]
               + [[p['t'], 'CBB', p['conf'], pct(p['nc']['champ']), f"xW {p['xW']}", logo(p['logo'])] for p in sorted(cbb['power'], key=lambda p: -(p.get('nc') or {}).get('champ', 0))[:2]]
               + [[full['nba'].get(p['t'], p['t']), 'NBA', p['t'], pct(p['title']), f"xW {p['wins']}", pro('nba', p['t'])] for p in sorted(nba['power'], key=lambda p: -p['title'])[:2]]
               + [[full['nhl'].get(p['t'], p['t']), 'NHL', p['t'], pct(p['cup']), f"xPts {p['xpts']}", pro('nhl', p['t'])] for p in sorted(nhl['power'], key=lambda p: -p['cup'])[:2]])
        return {
            'stands': 'season simulation · team sports',
            'what': f"{nba['sims']:,} simulated seasons from the game model, with a rating error that shrinks as the season is played.",
            'use': 'The season odds tabs and ARKRANKING: expected wins, playoff, conference and title odds.',
            'f': ['xW = wins so far + the simulated rest', 'sd² = a + b × share of the season left', 'a and b measured on past seasons'],
            'test': {'t': 'rest-of-season results · negative log likelihood, walk-forward', 'lo': True, 'unit': '', 'rows': rows,
                     'n': 'sd that shrinks with the season left vs one flat sd'},
            'viz': {'kind': 'line', 't': 'rating sd by share of the season played', 'x': 'share played', 'y': 'sd, points', 'ylo': 0, 'yhi': 12,
                    'series': [{'n': k, 'pts': [[float(x), y] for x, y in v.items()]} for k, v in ck.items()]},
            'top': {'t': 'title odds · the top two in each league', 'rows': top, 'dec': 1, 'unit': '%'},
            'foot': 'NHL preseason points over/under as a prior failed the gate (it held only in 2020-26)',
        }

    @card('CFP odds')
    def _():
        c = J('data/cfb_cfp.json')
        mem = J('data/cfb_cfp_memory.json')
        S = c['selection']
        ai = mem['keys'].index('a')
        top = sorted(cfbm['sim'], key=lambda s: (-s['natl'], -s['cfp']))[:10]
        wk = sorted(mem['byWeeksLeft'], key=lambda k: -int(k))
        return {
            'stands': 'College Football Playoff odds · CFB',
            'what': 'A committee model plus the bracket for the 12-team playoff.',
            'use': 'The Bye, Semis and Natl title columns on CFB season odds, and the projected bracket.',
            'f': ['committee: Plackett-Luce on losses, wins,', 'rating, wins above bubble and P4', 'final = c × model + a × (26 − rank) / 25 + d × ΔARK WAB'],
            'test': {'t': 'who makes the field · log loss, held out', 'lo': True, 'unit': '',
                     'rows': [['committee model', S['heldFieldLL'], 1], ['model before', S['oldHeldFieldLL'], 0]],
                     'n': f"{S['teams']} teams · t = {S['t']} · CFP releases 2017-25"},
            'viz': {'kind': 'bars', 't': 'memory of the last CFP rank (a)', 'unit': '',
                    'rows': [[f"{k} week{'s' if k != '1' else ''} left", round(mem['byWeeksLeft'][k][ai], 1)] for k in wk]},
            'top': {'t': f"national title odds · {cfbm['asof']}", 'rows': [[s['team'], s['rec'], s['abbr'], pct(s['natl']), f"CFP {pct(s['cfp'], 0):.0f}%", logo(s['logo'])] for s in top], 'dec': 1, 'unit': '%'},
            'foot': f"committee memory, final ranking log likelihood, held out: {mem['realInputs']['old']} to {mem['realInputs']['new']} (t = {mem['realInputs']['tVsOld']})",
        }

    @card('NCAA tournament odds')
    def _():
        t = J('data/cbb_tourney_fit.json')
        S, G = t['selection'], t['games']
        ts = S['tests']
        fc = t['forecast']['mar1']['calibration']
        top = sorted((p for p in cbb['power'] if p.get('nc')), key=lambda p: -p['nc'].get('champ', 0))[:10]
        return {
            'ab': 'NCAA odds',
            'stands': 'NCAA tournament odds · CBB',
            'what': 'Committee and bracket sims for bids, seeds and rounds.',
            'use': 'The CBB tournament odds tab: bid, seed and the chance of reaching each round.',
            'f': ['committee: rating + wins above bubble (45th team)', 'conference tournaments and bracket: the game model'],
            'test': {'t': 'at-large picks · log loss, one season left out', 'lo': True, 'unit': '',
                     'rows': [['rating + ARK WAB', ts['rating + WAB']['llTopk'], 1], ['ARK WAB only', ts['WAB only']['llTopk'], 0], ['rating only', ts['rating only']['llTopk'], 0]],
                     'n': f"{S['cands']:,} candidates {t['seasons'][0]}-{str(t['seasons'][-1])[2:]} · {pct(t['summary']['atLargeHit'], 0):.0f}% of at-large picks right"},
            'viz': {'kind': 'cal', 't': 'bid chance on March 1 vs bids', 'lo': 0, 'hi': 1, 'pct': True, 'rows': [[c['pred'], c['real'], c['n']] for c in fc]},
            'top': {'t': f"title odds · {cbb['asof'][:10]}", 'rows': [[p['t'], p['rec'], p['conf'], pct(p['nc']['champ']), f"seed {p['nc']['seed']}", logo(p['logo'])] for p in top], 'dec': 1, 'unit': '%'},
            'foot': f"tournament games, log loss: model {G['llModel']}, seed line {G['llSeed']} (t = {G['tModelVsSeed']}, {G['n']} games)".replace(' 0.', ' .'),
        }

    @card('Bracket Matrix stack (Selection Sunday)')
    def _():
        b = J('data/cbb_bracket_matrix_fit.json')
        s, d = b['seed'], b['bid']
        f3 = lambda v: f'{v:.3f}'.replace('0.', '.', 1)
        return {
            'ab': 'Matrix stack',
            'stands': 'Bracket Matrix + committee model · CBB',
            'what': "On Selection Sunday the committee model is stacked with the Bracket Matrix's final consensus.",
            'use': 'CBB tournament odds, only when the regular season is over and no bracket is out.',
            'f': ['seed line = a + b × model line + c × matrix seed', 'at-large = a + b × model logit + c × bracket share'],
            'test': {'t': 'held out 2021-26, stacked against the model alone',
                     'tiles': [['seed log loss', f"{s['heldLogLoss'][1]:.3f}", f"alone {s['heldLogLoss'][0]:.3f} · t = {s['t']}"],
                               ['exact seed line', f"{pct(s['heldExact'][1], 0):.0f}%", f"alone {pct(s['heldExact'][0], 0):.0f}% · {s['n']} teams"],
                               ['at-large log loss', f3(d['heldLogLoss'][1]), f"alone {f3(d['heldLogLoss'][0])} · t = {d['t']}"]],
                     'n': f"fit 2015-19 · {d['n']:,} at-large candidates"},
            'viz': {'kind': 'line', 't': 'seed line from the fitted stack', 'x': 'input seed line', 'y': 'stacked seed line', 'xlo': 1, 'xhi': 16, 'ylo': 1, 'yhi': 16,
                    'series': [{'n': 'matrix seed moves', 'pts': [[k, round(s['b'][0] + s['b'][1] * 8 + s['b'][2] * k, 2)] for k in range(1, 17)]},
                               {'n': 'model line moves', 'pts': [[k, round(s['b'][0] + s['b'][1] * k + s['b'][2] * 8, 2)] for k in range(1, 17)]}]},
            'foot': f"one input moved with the other held at an 8 seed · weights: matrix seed {s['b'][2]:.3f}, model line {s['b'][1]:.3f}".replace('0.', '.'),
        }

    @card('Futures')
    def _():
        f = J('data/futures_fit.json')
        bn, bf = J('data/futures_board_nba.json'), J('data/futures_board_nfl.json')
        rows = []
        for k, lab in (('nba', 'NBA'), ('nfl', 'NFL'), ('nhl', 'NHL')):
            a = f[k]['accuracy']['held']
            rows += [[f'{lab} sim', a['maeOurs'], 1], [f'{lab} line', a['maeLine'], 0]]
        pts = [[r['titleDk'], r['title']] for r in bn['rows'] if r.get('titleDk') is not None] + [[r['sbDk'], r['sb']] for r in bf['rows'] if r.get('sbDk') is not None]
        mx = max(max(p) for p in pts)
        top = sorted((r for r in bn['rows'] if r.get('titleDk') is not None), key=lambda r: -r['title'])[:5]
        top2 = sorted((r for r in bf['rows'] if r.get('sbDk') is not None), key=lambda r: -r['sb'])[:5]
        tr = ([[full['nba'].get(r['t'], r['t']), 'NBA', r['t'], pct(r['title']), f"market {pct(r['titleDk']):.1f}%", pro('nba', r['t'])] for r in top]
              + [[full['nfl'].get(r['t'], r['t']), 'NFL', r['t'], pct(r['sb']), f"market {pct(r['sbDk']):.1f}%", pro('nfl', r['t'])] for r in top2])
        a = f['nba']['accuracy']
        return {
            'stands': 'season sims against futures prices · NFL, NBA',
            'what': 'The title, conference and division sims against the futures market, with the vig removed.',
            'use': 'Display only, on the Predictions futures tab and the title odds on ARKRANKING.',
            'f': ['gap = sim chance − market chance, no vig'],
            'test': {'t': 'preseason win totals · MAE, held-out seasons', 'lo': True, 'unit': '', 'rows': rows,
                     'n': f"NHL in points · NBA slope on the gap {a['held']['b']:.2f} (t = {a['held']['bT']})".replace('0.', '.')},
            'viz': {'kind': 'line', 'dots': 2, 't': 'title chance: sim and market', 'x': 'market', 'y': 'sim', 'pct': True, 'xlo': 0, 'ylo': 0, 'xhi': mx, 'yhi': mx,
                    'series': [{'n': 'teams', 'pts': pts}]},
            'top': {'t': f"title chance in the sims · {bn['asof'][:10]}", 'rows': tr, 'dec': 1, 'unit': '%'},
            'foot': 'no proven edge: the win-total rules did not hold out of sample',
        }

    @card('Team badges')
    def _():
        b = J('data/team_badges_research.json')
        lab = {'nba': 'NBA', 'cbb': 'CBB', 'nfl': 'NFL', 'cfb': 'CFB', 'nhl': 'NHL', 'soccer': 'Soccer'}
        per, tot, ok, rows = [], 0, 0, []
        for sp, v in b['sports'].items():
            n, p = len(v['own']), sum(1 for x in v['own'].values() if x.get('pass'))
            tot += n; ok += p
            per.append([lab.get(sp, sp), f'{p} of {n}'])
            for k, x in v['own'].items():
                if x.get('pass') and k in v.get('names', {}) and k in v.get('shown', []):
                    nm = f"{v['names'][k][0]} · {v['names'][k][2]}"
                    rows.append([nm if len(nm) <= 36 else v['names'][k][0], lab.get(sp, sp), '', x['held'][0], f"{x['held'][2]:,} team seasons"])
        rows = sorted(rows, key=lambda r: -r[3])[:10]
        inr = [f"{lab.get(sp, sp)} {b['sports'][sp]['names'][k][0]}" for sp, v in b['sports'].items() for k in v.get('in_rating', []) if k in v.get('names', {})]
        return {
            'stands': 'team trait medals · team sports',
            'what': 'Team trait medals, each on one stat, shrunk by games to a reliability of .5.',
            'use': 'The ARK Ranking team dropdowns and the team GFX cards.',
            'f': ['season rate shrunk to a prior worth n0 games', 'prior = half last season, half the league', 'bronze 75th · silver 90th · gold 97th · platinum 99th'],
            'test': {'t': "repeat test: the stat in one season against the next, held out",
                     'tiles': [['pass', f'{ok} of {tot}', 'badge stats tested'], ['in a game model', str(len(inr)), 'badges a model reads']],
                     'n': (', '.join(inr) if len(', '.join(inr)) <= 62 else f"as of {b['asof']}")},
            'viz': {'kind': 'bars', 'txt': 1, 't': 'passing, by sport', 'rows': per},
            'top': {'t': 'most repeatable badges · held-out r, season to season', 'rows': rows, 'dec': 2},
        }

    @card('Staff score / coach pay')
    def _():
        fit = J('data/cfb_coach_fit.json')
        va = J('data/cfb_coach_va.json')
        hc, co = fit['valueHC'], fit['valueCoord']
        H = [c for c in cfbt['coaches'] if c.get('role') == 'HC' and c.get('pay') and c.get('value') and c.get('surplus') is not None]
        mv = va['results']['onField']['movers']['va']
        top = sorted(H, key=lambda c: -c['surplus'])[:10]
        M = lambda v: round(v / 1e6, 1)
        return {
            'ab': 'Staff score',
            'stands': 'coach scores and market value · CFB',
            'what': "Head coach and coordinator scores, and a coach's market value against his public pay.",
            'use': 'The CFB staff, coach pay and coaching jobs tabs.',
            'f': ['Value = the pay the market gives his program and wins', 'Surplus = Value − Pay', 'staff score includes zNIL growth (20%)'],
            'test': {'t': 'pay model, one coach left out · R² of ln pay',
                     'tiles': [['head coaches', f"{hc['looR2']:.3f}".lstrip('0'), f"{hc['n']} coaches"], ['coordinators', f"{co['looR2']:.3f}".lstrip('0'), f"{co['n']} coaches"],
                               ['value-added at a new job', 'failed', f"slope t = {mv['slopeT']} · {mv['n']} movers"]],
                     'n': fit['source'].split(',')[0].split('(')[0].strip()},
            'viz': {'kind': 'line', 'dots': 2, 't': 'head coach pay and value · $M', 'x': 'pay, $M', 'y': 'value, $M', 'xlo': 0, 'ylo': 0,
                    'series': [{'n': 'coaches', 'pts': [[M(c['pay']), M(c['value'])] for c in H]}]},
            'top': {'t': 'head coach surplus · $M', 'rows': [[c['name'], c['team'], '', M(c['surplus']), f"pay ${M(c['pay'])}M", logo(c['logo'])] for c in top], 'dec': 1, 'sign': True},
            'foot': f'{len(H)} head coaches with public pay · staff weights are set by hand',
        }

    @card('Coach pay (CBB): program spending')
    def _():
        v = J('data/cbb_market_fit.json')['value']
        lab = {'eada': 'spending', 'ten': '+ tenure', 'p6': '+ high-major', 'lvl': '+ program level'}
        f3 = lambda x: f'{x:.3f}'.lstrip('0')
        M = lambda x: round(x / 1e6, 1)
        st = sorted((c for c in J('data/cbb_market.json')['staff'] if c.get('value')), key=lambda c: -c['value'])[:10]
        return {
            'ab': 'Coach pay',
            'stands': 'program spending in the pay model · CBB',
            'what': "Men's basketball expenses from the Equity in Athletics survey go into the pay model.",
            'use': 'CBB coach pay and coaching jobs. A private school gets a value from a measured budget.',
            'f': ['ln pay = spending + tenure + high-major + level', "spending = ln(men's basketball expenses),", 'z-scored inside the academic year'],
            'test': {'t': 'ln pay, one school left out',
                     'tiles': [['R²', f3(v['looR2']), 'all four drivers'], ['RMSE', f3(v['looRmse']), f"no drivers {f3(v['baseRmse'])}"], ['pay rows', f"{v['n']:,}", f"{v['schools']} public schools"]],
                     'n': f"{v['years'][0]}-{str(v['years'][-1])[2:]}"},
            'viz': {'kind': 'bars', 't': 'RMSE of ln pay as each driver is added', 'unit': '',
                    'rows': [['no drivers', v['baseRmse'], 0]] + [[lab.get(k, k), x] for k, x in v['steps']]},
            'top': {'t': 'head coach value · $M', 'rows': [[c['name'], c['team'], '', M(c['value']), f"pay ${M(c['pay'])}M" if c.get('pay') else 'no public pay', logo(c.get('logo'))] for c in st], 'dec': 1},
            'foot': 'the survey covers private schools too, where no pay is public',
        }

    CA = J('data/coach_alltime.json')
    CSP = [('cfb', 'CFB'), ('cbb', 'CBB'), ('nfl', 'NFL'), ('nba', 'NBA'), ('nhl', 'NHL')]

    @card('All-time coaches')
    def _():
        rows, wins, top = [], [], []
        for k, lab in CSP:
            t = CA[k]['test']
            rows.append([lab, t['aucScore'], 1]); wins.append([lab, t['aucWins'], 0])
            for c in sorted(CA[k]['rows'], key=lambda c: -c['sc'])[:2]:
                top.append([c['c'], lab, '', c['sc'], f"{c['w']}-{c['l']}" + (f"-{c['t']}" if c.get('t') else '')])
        return {
            'stands': 'head coaches by Score · five sports',
            'what': 'Head coaches ranked by Score, his value over what the program does under other coaches plus titles.',
            'use': 'The all-time coaches tabs. Titles are weighted the way the Halls of Fame weigh them.',
            'f': ['WAx = G × [Φ(r / s) − Φ(e / s)]', 'cWAR = WAx + replacement wins a season', 'Score = cWAR + title weights (Hall of Fame fit)'],
            'test': {'t': 'Hall of Fame selection · AUC of Score · in the Hall / pool below', 'lo': False, 'unit': '', 'rows': rows,
                     'n': ' · '.join(f"{lab} {CA[k]['test']['hof']}/{CA[k]['test']['hofPool']}" for k, lab in CSP)},
            'viz': {'kind': 'bars', 't': 'the same AUC for raw wins', 'unit': '', 'rows': wins},
            'top': {'t': 'the top two by Score in each sport', 'rows': top, 'dec': 0},
            'foot': 'a national or league title in wins of cWAR: ' + ' · '.join(f"{lab} {CA[k]['lamN']:.0f}" for k, lab in CSP),
        }

    AT = J('data/alltime.json')
    TSP = [('cfb', 'CFB'), ('nfl', 'NFL'), ('cbb', 'CBB'), ('nba', 'NBA'), ('nhl', 'NHL'), ('soccer', 'Soccer'), ('cs2', 'CS2')]
    alogo = lambda sp, r: cbb_logo.get(r['t']) if sp == 'cbb' else logo(r.get('lo'))
    wl = lambda r: '-'.join(str(x) for x in (r['wl'] if r['wl'][2] else r['wl'][:2])) if r.get('wl') else ''

    @card('All-time teams and players')
    def _():
        chk, top, pk = [], [], []
        for k, lab in TSP:
            T = AT[k]['teams']
            c = T['teams_check']
            if k in ('cfb', 'nfl', 'nhl'):
                chk += [[f'{lab} adjusted', c[0], 1], [f'{lab} raw', c[1], 0]]
            if k in ('cfb', 'nfl', 'cbb', 'nba', 'nhl'):
                for r in sorted(T['all'], key=lambda r: -(r['pr'] or 0))[:2]:
                    top.append([r['t'], f"{lab} {r['y']}", '', r['pr'], wl(r), alogo(k, r)])
        for k, lab in [('nba', 'NBA'), ('nhl', 'NHL'), ('nfl', 'NFL'), ('cbb', 'CBB'), ('soccer', 'Soccer'), ('atp', 'ATP'), ('wta', 'WTA'), ('cs2', 'CS2')]:
            P = AT[k]['players']
            p = max((r for r in P['peak'] if r.get('v') is not None and not r.get('live')), key=lambda r: r['v'])
            pk.append([lab, f"{p['n']} {p['y']} · {P['pk']['l']} {p['v']:.1f}"])
        return {
            'ab': 'All-time',
            'stands': 'best seasons and careers · by sport',
            'what': 'The best team seasons, player seasons and careers in each sport, each measured against its own league.',
            'use': 'The all-time tabs on every sport page. They are display only, and no model reads them.',
            'f': ['Rtg+ = 100 + 25 × z of the season rating', "players: value over replacement in his own season,", "rate and volume set against that season's regulars"],
            'test': {'t': 'era check: top 100 teams by decade vs every team season · KL', 'lo': True, 'unit': '', 'rows': chk,
                     'n': ('adjusted = Rtg+' + ''.join(f" · {l} {AT[k]['teams']['teams_check'][0]:.3f} vs {AT[k]['teams']['teams_check'][1]:.3f}" for k, l in (('cbb', 'CBB'), ('nba', 'NBA')))).replace('0.', '.')},
            'viz': {'kind': 'bars', 'txt': 1, 't': 'best player season', 'rows': pk},
            'top': {'t': 'best team seasons · Rtg+ · the top two in each sport', 'rows': top, 'dec': 1},
            'foot': f"lists: the top {AT['top']} plus the top {AT['perDec']} of each decade · as of {AT['asof']}",
        }

    # ---- entries added by research/library_adds/teams.json

    @card('Rtg+ / Off+ / Def+')
    def _():
        top = []
        for k, lab in TSP[:6]:
            T = AT[k]['teams']
            r = max(T['all'], key=lambda r: r['pr'] or 0)
            top.append([r['t'], f"{lab} {r['y']}", '', r['pr'], 'overall', alogo(k, r)])
            if T.get('offense'):
                r = max(T['all'], key=lambda r: r['po'] or 0); top.append([r['t'], f"{lab} {r['y']}", '', r['po'], 'offense', alogo(k, r)])
            if T.get('defense'):
                r = max(T['all'], key=lambda r: r['pd'] or 0); top.append([r['t'], f"{lab} {r['y']}", '', r['pd'], 'defense', alogo(k, r)])
        top = sorted(top, key=lambda r: -r[3])[:12]
        return {
            'ab': 'Rtg+',
            'stands': 'rating plus · against its own season',
            'what': "A team season's rating against its own league that season, where 100 is average and 25 points is one s.",
            'use': 'The all-time teams, offenses and defenses tabs, so seasons from different eras sit on one list.',
            'f': ['Rtg+ = 100 + 25 × (rating − season mean) / s', 's = upper semi-deviation × √2', 'pooled over the season and the two on either side'],
            'viz': {'kind': 'scale', 't': 'scale', 'lo': 50, 'hi': 200, 'ticks': [[50, '2 s under'], [100, 'average'], [125, '1 s over'], [175, '3 s over'], [200, '4 s over']], 'mark': 100},
            'top': {'t': 'the best season in each sport · overall, offense and defense', 'rows': top, 'dec': 1},
            'foot': 's equals the SD in a symmetric season, and a long bottom tail does not stretch it',
        }

    @card('WAx / cWAR (coaches)')
    def _():
        rows, top = [], []
        for k, lab in CSP:
            t = CA[k]['test']
            rows.append([lab, t['movers']['r'], 1])
            for c in sorted(CA[k]['rows'], key=lambda c: -c['wax'])[:2]:
                top.append([c['c'], lab, '', c['wax'], f"cWAR {c['war']:.0f}"])
        return {
            'ab': 'WAx',
            'stands': 'wins above expectation · coach WAR',
            'what': "A coach's wins over what his program does under its other coaches, on a standard season.",
            'use': 'The all-time coaches tabs. cWAR adds replacement level, and Score adds titles to cWAR.',
            'f': ['WAx = G × [Φ(r / s) − Φ(e / s)]', "e = the program's other coaches within 15 years", 'cWAR = WAx + replacement wins a season'],
            'test': {'t': 'coaches who moved: WAx rate at the old job vs the new job · r', 'lo': False, 'unit': '', 'rows': rows,
                     'n': ' · '.join(f"{lab} t = {CA[k]['test']['movers']['t']}" for k, lab in CSP)},
            'viz': {'kind': 'bars', 't': 'replacement level · wins a season', 'unit': '', 'rows': [[lab, round(-CA[k]['R0'], 2)] for k, lab in CSP]},
            'top': {'t': 'most WAx · the top two in each sport', 'rows': top, 'dec': 1, 'sign': True},
            'foot': 'split-half r, odd against even seasons: ' + ' · '.join(f"{lab} {CA[k]['test']['splitHalf']['r']:.2f}".replace('0.', '.') for k, lab in CSP),
        }

    @card('Leave% (coaching jobs)')
    def _():
        fit = J('data/cfb_coach_fit.json')['vacancy']
        mk = J('data/cfb_coach_market.json')
        T = fit['test']
        top = sorted(mk['teams'], key=lambda t: -t['open'])[:10]
        return {
            'ab': 'Leave%',
            'stands': 'leave chance · CFB coaching jobs',
            'what': 'The chance a head coach is not in his job next season, split into poached and out.',
            'use': 'The CFB coaching jobs tab. The hire model then fills each job that opens in the sims.',
            'f': ['multinomial logit: stay / moved / out', 'on win%, win% against the program norm,', 'first and second year, G5 × win%'],
            'test': {'t': f"next season's outcome · log loss, {T['seasons']} out of time", 'lo': True, 'unit': '',
                     'rows': [['model', T['logLoss'], 1], ['base rates', T['logLossBase'], 0]],
                     'n': f"{T['n']} school seasons · AUC of a change {T['aucChange']}".replace(' 0.', ' .')},
            'viz': {'kind': 'cal', 't': 'chance of a change given vs changes', 'lo': 0, 'hi': .5, 'pct': True, 'rows': [[c[0], c[1], T['n'] / len(T['calib'])] for c in T['calib']]},
            'top': {'t': f"highest Leave% · {mk['asof']}", 'rows': [[t['hc'], t['team'], '', pct(t['open'], 0), f"out {pct(t['out'], 0):.0f}% · moved {pct(t['moved'], 0):.0f}%", logo(t['logo'])] for t in top], 'dec': 0, 'unit': '%'},
            'foot': f"fit on {fit['n']:,} public school seasons · rates: stay {pct(T['rate'][0], 0):.0f}%, moved {pct(T['rate'][1], 0):.0f}%, out {pct(T['rate'][2], 0):.0f}%",
        }

    terms = {e['term'] for s in J('data/library.json')['sections'] for e in s['entries']}
    for k in [k for k in out if k not in terms]:   # an added entry not in the library yet (library_glossary.py not rerun)
        print(f'  teams.py: "{k}" is not in data/library.json yet, card held back')
        del out[k]
    return out
