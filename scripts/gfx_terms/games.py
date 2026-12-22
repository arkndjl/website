# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Explainer GFX cards for the Process glossary section "games" (game models and predictions).

cards(h) -> {term: card}; h = scripts/glossary_gfx.py (J, hist, ROOT). Every number is read from a fit, backtest or
board file at build time. A card whose file is missing or changed shape is skipped with a warning, never typed in.
Stakes are shown as % of bankroll or an index that starts at 100, never as money (CLAUDE.md: betting stakes).
"""
import gzip, json, re, statistics

SP = {'cfb': 'CFB', 'nfl': 'NFL', 'cbb': 'CBB', 'nba': 'NBA', 'nhl': 'NHL', 'tennis': 'Tennis'}
ORDER = ('cfb', 'nfl', 'cbb', 'nba')


def d3(v, n=3):
    """.675 style: a decimal with no leading zero"""
    return f'{v:.{n}f}'.replace('0.', '.', 1) if abs(v) < 1 else f'{v:.{n}f}'


def pc(v, n=1, sign=True):
    return f'{v * 100:+.{n}f}%' if sign else f'{v * 100:.{n}f}%'


def nice(ser, step=2, ref=0):
    """y bounds on round numbers, so the axis ticks read clean"""
    import math
    ys = [p[1] for s in ser for p in s['pts']] + [ref]
    lo, hi = math.floor(min(ys) / step) * step, math.ceil(max(ys) / step) * step
    if ((hi - lo) / step) % 2:
        hi += step
    return {'ylo': lo, 'yhi': hi}


def held_key(test):
    return next(k for k in test if 'held out' in k)


def wf(h, sport):
    return json.load(gzip.open(h.ROOT / f'scripts/data/games_wf/{sport}.json.gz'))


def game_projection(h):
    nba, nfl, cbb = h.J('data/nba_games_fit.json'), h.J('data/nfl_games_fit.json'), h.J('data/cbb_games_fit.json')
    rows, yrs = [], []
    for lab, d in (('NBA', nba), ('NFL', nfl), ('CBB', cbb)):
        k = held_key(d['test']); t = d['test'][k]; yrs.append(f"{lab} {k.split(' ')[0]}")
        rows += [[f'{lab} model', round(t['maeModel'], 2), 1], [f'{lab} close', round(t['maeLine'], 2), 0]]
    cal = h.J('data/nba_games.json')['calib']
    return {
        'ab': 'Projection',
        'stands': 'model line, win chance, score · every sport',
        'what': "The model's line, win chance and projected score for a game, built from the sport's team rating.",
        'use': 'It fills the games and game table tabs, and Predictions compares it to the market.',
        'f': ['margin = rating gap + home + the sport\'s terms', 'P(win) = normal(margin / sd)',
              f"sd · NBA {nba['sd']:g} · CBB {cbb['sd']:g} · NFL {nfl['sd']:g}"],
        'test': {'t': 'margin error, held out · MAE in points', 'lo': True, 'unit': '', 'rows': rows, 'n': 'walk-forward · ' + ' · '.join(yrs)},
        'viz': {'kind': 'cal', 't': 'NBA win chance given vs won', 'lo': .5, 'hi': 1, 'pct': True,
                'rows': [[c['model'], c['won'], c['n']] for c in cal]},
        'foot': 'the close is the closing spread · totals have their own model in each sport',
    }


def watch(h):
    d = h.J('data/watch.json')
    w, b, G = d['weights'], d['bonus'], d['games']
    g0 = G[0]; p = g0['parts']
    name = lambda g: f"{g['a']['ab']} {'at' if g.get('at') else 'v'} {g['h']['ab']}"
    f2 = lambda v: f'{v:.2f}'.lstrip('0')
    return {
        'ab': 'W',
        'stands': 'watch score · 0-100 · every sport',
        'what': 'A 0-100 score for how much a game in the next seven days is worth watching.',
        'use': 'It orders the games to watch list on Standings, and it is display only with no backtest.',
        'f': [f"W = 100 × ({f2(w['q'])} Q + {f2(w['c'])} C + {f2(w['s'])} S + {f2(w['l'])} L + {f2(w['t'])} T) + bonus",
              f"bonus · rivalry {b['rival']} · both ranked {b['ranked2']} · division {b['div']} · one ranked {b['ranked1']}"],
        'parts': [['quality', w['q']], ['closeness', w['c']], ['stars', w['s']], ['leverage', w['l']], ['total', w['t']]],
        'viz': {'kind': 'bars', 't': f"the parts of the top game · {name(g0)} · W {g0['w']:g}", 'unit': '',
                'rows': [['quality', p['q']], ['closeness', p['c']], ['stars', p['s']], ['leverage', p['l']], ['total', p['t']], ['bonus', p.get('b', 0), 0]]},
        'top': {'t': f"games to watch · {d['span']}", 'rows': [[name(g), g['lab'], g.get('ets') or '', g['w']] for g in G[:10]], 'dec': 1},
        'foot': 'top 15, at most 4 from a sport · rebuilt every half hour',
    }


def game_quality(h):
    """GQ as layouts/partials/gq.html computes it: mean rating percentile ^ 2/3 × closeness ^ 1/3"""
    rows = []

    def gq(a, b, p, pa=None):
        pa = 1 - p if pa is None else pa
        m, c = (a + b) / 2, 1 - (p - pa) ** 2
        return round(100 * m ** (2 / 3) * c ** (1 / 3), 1) if m > 0 and c > 0 else 0.0
    for sp, key in (('nba', 't'), ('nhl', 't'), ('nfl', 't'), ('cbb', 'id')):
        try:
            d = h.J(f'data/{sp}_games.json')
            pw = sorted(d['power'], key=lambda t: -t['rating']); n = len(pw)
            pct = {str(t[key]): 1 - (i + .5) / n for i, t in enumerate(pw)}
            for g in d['games']:
                if g.get('pHome') is None:
                    continue
                hm, aw = g['home'], g['away']
                hid, aid = (hm['id'], aw['id']) if isinstance(hm, dict) else (hm, aw)
                hn, an = (hm.get('ab') or hm['n'], aw.get('ab') or aw['n']) if isinstance(hm, dict) else (hm, aw)
                rows.append([f'{an} at {hn}', SP[sp], '', gq(pct.get(str(hid), 0), pct.get(str(aid), 0), g['pHome'])])
        except Exception as e:
            print('  warning: game quality skipped', sp, repr(e))
    rows.sort(key=lambda r: -r[3])
    return {
        'ab': 'GQ',
        'stands': 'game quality · 0-100 · every sport',
        'what': 'A 0-100 score for how good the two teams are and how close the game should be.',
        'use': 'It is the default sort of every game table, so the best games come first.',
        'f': ['GQ = 100 × Q^(2/3) × C^(1/3)', 'Q = mean rating percentile of the two sides', 'C = 1 − (P home − P away)²'],
        'parts': [['team quality', 2 / 3], ['closeness', 1 / 3]],
        'viz': {'kind': 'dist', 't': f'games on the tables today · {len(rows)}', 'bins': h.hist([r[3] for r in rows], 0, 100, 10), 'mark': 50, 'marks': [[50, '50']]},
        'top': {'t': 'highest game quality on the tables', 'rows': rows[:10], 'dec': 1},
        'foot': 'percentile = mid-rank in the sport\'s rating order, best near 1',
    }


def shots(h):
    S = json.load(gzip.open(h.ROOT / 'scripts/data/soccer_intl_sot.json.gz'))['s']
    by, vals = {}, []
    for k, v in S.items():
        _, hn, an = k.split('|')
        for n, x in ((hn, v[0]), (an, v[1])):
            if x is None:
                continue
            by.setdefault(n, []).append(x); vals.append(x)
    top = sorted(((sum(v) / len(v), n, len(v)) for n, v in by.items() if len(v) >= 40), reverse=True)[:10]
    yrs = sorted(k[:4] for k in S)
    return {
        'ab': 'Shots rating',
        'stands': 'shots on target rating · national teams',
        'what': 'A second attack and defence pair for each nation, rated on shots on target with the same update as goals.',
        'use': 'It moves the goal means of the national-team match model once both sides have 5 matches with shot stats.',
        'f': ['target = shots on target × goals a shot on target', 'log goals += .15 × (shots gap − goals gap)'],
        'viz': {'kind': 'dist', 't': f'shots on target a side a match · {len(S):,} matches', 'bins': h.hist(vals, 0, 13, 1), 'mark': statistics.mean(vals),
                'marks': [[statistics.mean(vals), f'mean {statistics.mean(vals):.1f}']]},
        'top': {'t': f'most shots on target a match · 40+ matches · {yrs[0]}-{yrs[-1]}', 'rows': [[n, f'{k} matches', '', v] for v, n, k in top], 'dec': 2},
        'foot': 'ESPN match stats · goals a shot on target is a running rate',
    }


def altitude(h):
    A = h.J('scripts/research/sweep_nov19/methods/out/altitude.json'); I = A['intl']
    return {
        'ab': 'Altitude gap',
        'stands': 'altitude gap · km · internationals',
        'what': "How far the venue sits above the visitor's home ground, past the first 1,000 m, less the same for the home side.",
        'use': 'It shifts the goal rates of the national-team match model for matches played at height.',
        'f': ['gap = max(0, venue − visitor home − 1,000 m)', '− the same for the home side, in km', f"log goal rates ± {d3(I['c'], 2)} × gap / 2"],
        'test': {'t': '1X2 log loss with the gap, held out', 'tiles': [['t', f"{I['held']['t']:.2f}", 'by match day'], ['with a gap', f"{I['gapMatches']['held']:,}", f"of {I['heldN']:,}"],
                                                                     ['years better', f"{I['heldYearsBetter']}/{I['heldYears']}", 'held-out years']],
                 'n': f"tuned on {I['tuneN']:,} matches · CFB t {A['cfb']['held']['t']:+.2f}, CBB t {A['cbb']['held']['t']:+.2f} failed"},
        'viz': {'kind': 'line', 't': 'tuning log loss by the constant', 'x': 'goal-rate shift a km', 'y': 'log loss change × 10,000', 'dots': 1,
                'series': [{'n': 'tuning', 'pts': [[float(k), round((v - I['tuneLL']['0.0']) * 1e4, 2)] for k, v in I['tuneLL'].items()]}], 'marks': [[I['c'], d3(I['c'], 2)]], 'yhi': 3},
        'top': {'t': 'highest home grounds · median home venue, metres', 'rows': [[n, '', '', v] for n, v in sorted(I['nationsHigh'].items(), key=lambda kv: -kv[1])[:10]], 'dec': 0},
        'foot': 'elevation SRTM 90 m at the venue city · home = median of home venues since 1990',
    }


def edge(h):
    B = h.J('data/big_edge.json')
    mid = lambda k: sum(float(x) for x in k.split('-')) / 2
    ser = []
    for sp in ORDER:
        pts = [[mid(k), v['held']['clvRet']['mean'] * 100] for k, v in B['sports'][sp]['markets']['spread']['buckets'].items()
               if '+' not in k and v['held']['n'] >= 30 and v['held']['clvRet']['mean'] is not None]
        ser.append({'n': SP[sp], 'pts': pts})
    return {
        'ab': 'Edge',
        'stands': 'model minus market · points or chance',
        'what': 'The model minus the market, in points on a spread or total and in chance on a moneyline.',
        'use': 'It is the gap the pick rule reads, and the game table shows it for every game.',
        'f': ['gap = model line − market line', 'edge % = model chance − no-vig market chance'],
        'viz': {'kind': 'line', 't': 'worth at close by the size of the gap · spreads, held out', 'x': 'gap, points', 'y': 'worth at close, %',
                'series': ser, 'ref': 0, 'dots': 1, 'xlo': 0, 'xhi': 14, **nice(ser)},
        'top': {'t': 'gaps of 10+ points, held out · worth at close', 'dec': 1, 'unit': '%', 'sign': True,
                'rows': sorted(([f'{SP[sp]} {mk}', f"{m['buckets']['10+']['held']['n']} picks", '', round(m['buckets']['10+']['held']['clvRet']['mean'] * 100, 1)]
                                for sp in ORDER for mk, m in B['sports'][sp]['markets'].items() if m['buckets']['10+']['held']['n'] >= 30), key=lambda r: -r[3])},
        'foot': f"buckets with 30+ picks · history priced at {B['price']}",
    }


def pick_rule(h):
    R = h.J('data/games_picks_rules.json')
    ser, on = [], []
    seg = sorted((g for g in R['segmentTests'] if g.get('on')), key=lambda g: -g['held']['n'])
    for sp in ORDER:
        m = R['sports'][sp]['markets']
        ser.append({'n': SP[sp], 'pts': [[g['x'], g['clvRet'] * 100] for g in m['total']['grid'] if g['clvRet'] is not None and g['n'] >= 30]})
        on += [f"{SP[sp]} {mk} {v['x']:g}+" for mk, v in m.items() if v.get('on') and v.get('x') is not None]
    return {
        'ab': 'X',
        'stands': 'pick rule · the gap a pick needs',
        'what': "A pick is the model's side when the model and the line differ by X or more in that sport and market.",
        'use': 'It decides which games become picks on Predictions, one a game in each market family.',
        'f': ['pick when |model − line| ≥ X', 'X = the smallest gap whose calibrated return is above 0',
              f"on when held-out worth at close > 0 at t ≥ {R['keepT']:g}"],
        'viz': {'kind': 'line', 't': 'worth at close by X · totals, tuning seasons', 'x': 'X, points', 'y': 'worth at close, %', 'series': ser, 'ref': 0, 'xlo': 0, 'xhi': 10, **nice(ser)},
        'top': {'t': f"segment rules on, by held-out picks · X in points · {len(seg)} on", 'dec': 1,
                'rows': [[f"{SP[g['sport']]} {g['mk']} · {g['fam']} {g['val']}", f"{g['held']['n']} picks", '', g['x'], f"worth {pc(g['held']['clvRet'])}"] for g in seg[:10]]},
        'foot': ('on now: ' + ' · '.join(on) if on else 'no market rule is on now') + ' · cuts with 30+ picks',
    }


def calibrated(h):
    R = h.J('data/games_picks_rules.json')
    ser, tim, leak, top = [], None, None, []
    for sp in ORDER:
        for mk, m in R['sports'][sp]['markets'].items():
            if m.get('xcal'):
                c = m['xcal']; top.append([f'{SP[sp]} {mk}', f"gap {c['gbar']:.2f}", '', round(c['b'] * 100, 2), f"a {pc(c['a'])}"])
        x = R['sports'][sp]['markets']['total'].get('xcal')
        if not x:   # a total fit only at the close (NFL) has no calibration line
            continue
        tim = x['timing']; leak = x.get('leak') or leak
        ser.append({'n': SP[sp], 'pts': [[g, (x['a'] + x['b'] * (g - x['gbar'])) * 100] for g in range(0, 11, 2)]})
    return {
        'ab': 'Cal. edge',
        'stands': 'calibrated edge · expected return at the price',
        'what': 'The return a pick is expected to make at its price, fit on held-out picks judged by the close.',
        'use': 'It sets which gaps clear the pick rule and how much Kelly stakes on each pick.',
        'f': ['edge = min(EV, a + b × (gap − mean gap))', 'a = close value and ROI blended · b = the market\'s slope, shrunk'],
        'viz': {'kind': 'line', 't': 'a + b × (gap − mean gap) · totals', 'x': 'gap, points', 'y': 'expected return, %', 'series': ser, 'ref': 0, **nice(ser)},
        'top': {'t': 'slope b, % of return a point · the mean gap · a', 'rows': sorted(top, key=lambda r: -r[3]), 'dec': 2},
        'foot': f"TIMING {d3(tim, 1)} halves every backtest edge" + (f" · NBA × {d3(leak, 1)} again for tip-time news" if leak else ''),
    }


def kelly(h):
    O = h.J('data/picks_oos.json'); F = h.J('data/games_picks_fit.json'); T = h.J('data/tennis_picks_fit.json')
    night = h.J('data/games_picks_tennis.json')['nightCap']['cap']
    mt = O['multTest']
    return {
        'ab': 'Kelly %',
        'stands': 'Kelly stake · % of bankroll',
        'what': "The stake as a share of the bankroll, Kelly on the calibrated edge times the book's live realization.",
        'use': 'It sizes every pick on Predictions and compounds in the paper book.',
        'f': ['stake = Kelly(calibrated edge) × r', f"cap {F['kelly'][1]:g}% a bet · tennis {T['cap']:g}% · {night:g}% a night",
              f"r = close value per point of staked edge, prior {d3(O['prior'][0], 1)}"],
        'test': {'t': 'log growth at the close in %, walk-forward by game day, all books',
                 'tiles': [['posted stakes', f"{mt['growthPosted']:.1f}", 'before r'], ['stakes × r', f"{mt['growthMult']:.1f}", 'with r'], ['prior for r', d3(O['prior'][0], 1), f"sd {d3(O['prior'][1], 2)}"]],
                 'n': f"{O['all']['n']:,} live picks over {O['all']['days']} game days"},
        'viz': {'kind': 'bars', 't': 'stake multiplier r by book', 'unit': '', 'rows': [[b['name'], b['mult']] for b in O['books']]},
        'foot': 'formerly Dengler Units (DU), 1 DU = 1% of bankroll · r is clipped 0 to 1',
    }


def live(h):
    O = h.J('data/picks_oos.json'); A = O['all']
    rules = sorted(O['rules'], key=lambda r: -r['n'])[:10]
    return {
        'ab': 'Live',
        'stands': 'live vs the market · every flagged pick',
        'what': 'Every pick the site flagged, live and paper, judged out of sample by the closing price.',
        'use': 'It is the record a book has to pass before it goes live, on the picks backtest tab.',
        'f': ['worth at close with a 95% range by game day', 'one-sided p, Holm across books at .05'],
        'test': {'t': 'all flagged picks, worth at close',
                 'tiles': [['picks', f"{A['n']:,}", f"{A['days']} game days"], ['worth at close', pc(A['clvRet'], 2).replace('0.', '.', 1), f"{pc(A['clvCi'][0])} to {pc(A['clvCi'][1])}"],
                           ['t', f"{A['t']:.2f}", f"beat the close {A['beat'] * 100:.0f}%"]]},
        'viz': {'kind': 'bars', 't': 'worth at close by book', 'unit': '%', 'rows': [[b['name'] + (' (paper)' if b['paper'] else ''), round(b['clvRet'] * 100, 1)] for b in O['books']]},
        'top': {'t': 'rules by picks graded', 'rows': [[f"{r['name']} {r['mk']}", f"{r['days']} game days", '', r['n'], f"{pc(r['clvRet'])} · t {r['t']:.1f}"] for r in rules], 'dec': 0},
        'foot': f"as of {O['asof'][:10]} · no book has passed Holm" if not any(b['holm']['pass'] for b in O['books']) else f"as of {O['asof'][:10]}",
    }


def night_cap(h):
    E = h.J('data/exposure_cap_research.json')
    cap = h.J('data/games_picks_tennis.json')['nightCap']['cap']
    R = [r for r in E['rows'] if r['true'] == 1.0 and r['rho'] == 0.04]
    at, un = next(r for r in R if r['cap'] == cap), next(r for r in R if r['cap'] is None)
    C = sorted((r for r in R if r['cap'] is not None), key=lambda r: r['cap'])
    return {
        'ab': 'Night cap',
        'stands': 'nightly cap · % of bankroll on one date',
        'what': f"The open picks on one Eastern date, across every sport, are scaled to at most {cap:g}% of the bankroll.",
        'use': 'It keeps one bad night from taking a large share of the bankroll.',
        'f': [f'stake × min(1, {cap:g} / total staked that night)'],
        'test': {'t': 'walk-forward, the cap against no cap',
                 'tiles': [[f'{cap:g}% cap', f"{at['dd50'] * 100:.0f}%", 'P(50% fall)'], ['no cap', f"{un['dd50'] * 100:.0f}%", 'P(50% fall)'],
                           ['worst night', f"{at['worstNight1pct']:.0f}%", f"no cap {un['worstNight1pct']:.0f}%".replace('-', '−')]],
                 'n': f"{E['picks']:,} picks · {E['slates']:,} nights · 1× edge · worst night = 1 in 100"},
        'viz': {'kind': 'line', 't': 'drawdown risk by the cap', 'x': 'cap, % of bankroll', 'y': 'chance, %', 'dots': 1, 'xlo': 0,
                'series': [{'n': '50% fall', 'pts': [[r['cap'], r['dd50'] * 100] for r in C]}, {'n': '25% fall', 'pts': [[r['cap'], r['dd25'] * 100] for r in C]}],
                'marks': [[cap, f'{cap:g}']]},
        'foot': f"a night staked over 50% of bankroll on {E['exposure']['over50'] * 100:.0f}% of nights uncapped",
    }


def clv(h):
    B = h.J('data/clv_fit.json')['backtest']
    rows, ser = [], []
    for sp in ('cbb', 'nba', 'nfl'):
        g = next(x for x in B[sp]['grid']['spread'] if x['cut'] == 4)['held']
        if g.get('clvNeed') and g.get('roiNeed'):
            rows += [[f'{SP[sp]} close', g['clvNeed'], 1], [f'{SP[sp]} results', g['roiNeed'], 0]]
    for sp in ORDER:
        ser.append({'n': SP[sp], 'pts': [[x['cut'], x['held']['clvRet'] * 100] for x in B[sp]['grid']['spread'] if x['held'].get('clvRet') is not None and x['held']['clvN'] >= 30]})
    return {
        'ab': 'CLV',
        'stands': 'closing line value · worth at close',
        'what': 'CLV is the points the line moved toward the pick by the close, and worth at close is the return the pick had at that closing price.',
        'use': 'Every pick is judged by the close first and by its results second.',
        'f': ['close = the last snapshot before the start', 'CLV = points the line moved our way', 'worth at close = return at the closing price'],
        'test': {'t': 'picks needed to reach t = 2 · spreads 4+ points off, held out', 'lo': True, 'unit': '', 'rows': rows, 'n': 'held-out seasons'},
        'viz': {'kind': 'line', 't': 'worth at close by gap · spreads, held out', 'x': 'gap at least, points', 'y': 'worth at close, %', 'series': ser, 'ref': 0, 'xlo': 0, **nice(ser)},
        'foot': 'gap = points between the model and the opening line · cuts with 30+ picks',
    }


def bad_open(h):
    k6 = int(re.search(r'^MOVE_K = (\d+)', (h.ROOT / 'scripts/clv.py').read_text(), re.M).group(1))
    mirrored = lambda o, c: abs(o + c) <= 1 and min(abs(o), abs(c)) >= 2.5
    tot = mir = far = 0; bars = []; cbb = None
    for sp in ('cfb', 'cbb', 'nba'):
        rows = wf(h, sp)
        for mk, ko, kc in (('spread', 'Lo', 'L'), ('total', 'To', 'T')):
            P = [(r[ko], r[kc]) for r in rows if r.get(ko) is not None and r.get(kc) is not None]
            m = [p for p in P if mk == 'spread' and mirrored(*p)]
            mv = sorted(c - o for o, c in P if not (mk == 'spread' and mirrored(o, c)))
            if not mv:
                continue
            med = mv[len(mv) // 2]; cut = k6 * 1.4826 * sorted(abs(v - med) for v in mv)[len(mv) // 2]
            f = [v for v in mv if abs(v) > cut]
            tot += len(P); mir += len(m); far += len(f)
            bars.append([f'{SP[sp]} {mk}', len(m) + len(f)])
            if sp == 'cbb' and mk == 'spread':
                cbb = (mv, cut)
    mv, cut = cbb
    lim = int(cut) + 4
    return {
        'ab': 'Bad opens',
        'stands': 'bad open filter · every backtest',
        'what': f'Opening lines that mirror the close, or that move more than {k6} sd to the close, are dropped from the history.',
        'use': 'It keeps opening lines nobody could have bet out of every backtest.',
        'f': ['mirrored: |open + close| ≤ 1 and both ≥ 2.5', f'too far: |close − open| > {k6} × 1.4826 × MAD'],
        'test': {'t': f'{tot:,} opening spreads and totals in the history · CFB, CBB, NBA',
                 'tiles': [['mirrored', f'{mir:,}', 'sides swapped'], [f'past {k6} sd', f'{far:,}', 'too far a move'], ['dropped', f'{(mir + far) * 100 / tot:.2f}%'.replace('0.', '.', 1), 'of all opens']]},
        'viz': {'kind': 'dist', 't': f'CBB spread, open to close · cut ±{cut:.1f} points', 'bins': h.hist(mv, -lim, lim, 1), 'mark': -1e9,
                'marks': [[-cut, f'−{cut:.1f}'], [cut, f'+{cut:.1f}']]},
        'top': {'t': 'opens dropped by market', 'rows': [[b[0], '', '', b[1]] for b in sorted(bars, key=lambda b: -b[1])], 'dec': 0},
        'foot': 'sd is median-based (MAD × 1.4826), so the bad lines do not widen their own cut',
    }


def close_pred(h):
    C = h.J('data/close_fit.json')
    bars, top = [], []
    for sp in ORDER:
        for mk, m in C['sports'][sp]['markets'].items():
            bars.append([f'{SP[sp]} {mk}', m['slope']['b']])
            if m.get('breakeven') is not None:
                top.append([f'{SP[sp]} {mk}', f"held R² {d3(m['held']['r2'])}", f"{m['gamesHeld']:,} games", m['breakeven']])
    return {
        'ab': 'b',
        'stands': 'close predictor · market softness b',
        'what': 'A model of the closing line from the opening line and the gap between my number and the open.',
        'use': 'Its slope b is the share of the gap the market comes to by the close, and it sets the break-even gap.',
        'f': ['close − open = b × (model − open) + controls', f"break-even: a {C['price']} bet at the open at the predicted close"],
        'viz': {'kind': 'bars', 't': 'market softness b by market', 'unit': '', 'rows': sorted(bars, key=lambda r: -r[1])},
        'top': {'t': 'break-even gap at the open · points', 'rows': sorted(top, key=lambda r: r[3]), 'dec': 2},
        'foot': f"fit {C['asof']} · b = 1 would mean the close lands on my number",
    }


def recentre(h):
    rows = wf(h, 'nba')
    by = {}
    for r in rows:
        if r.get('tm') is not None and r.get('T') is not None:
            by.setdefault(r['S'], []).append(r['tm'] - r['T'])
    S = sorted(by)[-10:]
    L = by[S[-1]]; lab = f'{S[-1] - 1}-{str(S[-1])[2:]}'
    n = int(re.search(r'^RC_SPORTS, RC_N = .*?, (\d+)\s*$', (h.ROOT / 'scripts/games_picks.py').read_text(), re.M).group(1))
    return {
        'ab': 'Recentring',
        'stands': 'totals recentring · CFB, NBA, CBB',
        'what': "The model total minus the mean gap between the model and the line over the slate and the season's last games.",
        'use': "It keeps totals picks from being one bet on the league's scoring level.",
        'f': ['pick total = model total − mean(model − line)', f"mean over the slate and the season's last {n} games"],
        'test': {'t': f'NBA {lab}, the model total against the closing total',
                 'tiles': [['mean gap', f'{statistics.mean(L):+.2f}'.replace('0.', '.', 1), 'points'], ['model over', f'{sum(v > 0 for v in L) * 100 / len(L):.0f}%', 'of games'], ['games', f'{len(L):,}', 'with a close']]},
        'viz': {'kind': 'bars', 't': 'NBA mean gap by season · points', 'unit': '',
                'rows': [[f'{s - 1}-{str(s)[2:]}', round(statistics.mean(by[s]), 2)] for s in S]},
        'foot': 'walk-forward model totals before recentring · display totals stay the model\'s own',
    }


def paper(h):
    P = h.J('data/paper_book.json'); r, b = P['record'], P['bankroll']
    path = b['path']
    mk = sorted(P['markets'], key=lambda m: -m['n'])[:10]
    return {
        'ab': 'Paper book',
        'stands': 'paper book · the posted picks, graded',
        'what': 'The posted picks graded at the posted line, price and Kelly %, with the bankroll compounding.',
        'use': 'It is the public record of the picks tab since its reset, with no real money in it.',
        'f': [f"bankroll starts at {b['start']:g} and compounds", 'each pick graded at its posted line and price'],
        'test': {'t': f"since {P['registered'][:10]}",
                 'tiles': [['picks', f"{r['n']:,}", f"{r['w']}-{r['l']}"], ['worth at close', pc(r['clvRet']), f"t {r['clvT']:.2f}"],
                           ['bankroll', f"{b['now']:.1f}", f"start {b['start']:g} · peak {b['peak']:.1f}"]]},
        'viz': {'kind': 'line', 't': 'bankroll path · start 100', 'x': f'latest {len(path)} steps', 'y': 'bankroll index',
                'series': [{'n': 'bankroll', 'pts': [[i + 1, v] for i, v in enumerate(path)]}], 'ref': b['start'],
                'ylo': min(path + [b['start']]) - 5, 'yhi': max(path + [b['start']]) + 5},
        'top': {'t': 'markets by picks graded', 'rows': [[m['label'], f"{m['w']}-{m['l']}", '', m['n'], f"worth {pc(m['clvRet'])}"] for m in mk], 'dec': 0},
        'foot': f"as of {P['asof'][:10]} · an index, not money",
    }


def growth(h):
    D = h.J('data/games_picks_rules.json')['du']['book']
    s = D['sample']; p0 = s['path'][0]
    return {
        'ab': 'Growth / DD',
        'stands': 'log growth a season · drawdown 25% / 50%',
        'what': 'The held-out log growth a season at the close, and the chance the bankroll falls 25% or 50% from its peak.',
        'use': 'It shows what full Kelly costs in risk beside what it earns, on the picks backtest tab.',
        'f': ['growth = Σ log(1 + stake × return at the close)', 'DD = chance of a fall from the peak, resampled'],
        'test': {'t': f"the book at {D['mult']:g}× Kelly, resampled from walk-forward picks",
                 'tiles': [['growth', f"{D['g']:.1f}%", 'log, a season'], ['DD 25', f"{D['dd25'] * 100:.0f}%", 'chance'], ['DD 50', f"{D['dd50'] * 100:.0f}%", 'chance']],
                 'n': f"{D['slates']} slates · median worst fall {D['mddMed'] * 100:.0f}%"},
        'viz': {'kind': 'line', 't': 'one resampled season · bankroll, start 100', 'x': 'through the season', 'y': 'bankroll index', 'dots': 1,
                'series': [{'n': 'bankroll', 'pts': [[i, v * 100 / p0] for i, v in enumerate(s['path'])]}], 'ref': 100,
                'ylo': min(s['path']) * 100 / p0 - 5, 'yhi': max(s['path']) * 100 / p0 + 5},
        'foot': f"final bankroll, 5th to 95th percentile: {D['fin05'] * 100:.0f} to {D['fin95'] * 100:.0f} from 100",
    }


def nfl_props(h):
    P = h.J('data/props_paper_nfl.json'); R, B = P['rule'], P['backtest']
    w = B['wed']['-110']
    lab = {'py': 'pass yards', 'ptd': 'pass TDs', 'ry': 'rush yards', 'wy': 'receiving yards', 'rc': 'receptions', 'rwy': 'rush + rec yards'}
    return {
        'ab': 'NFL props',
        'stands': 'NFL player props · one a player a game',
        'what': 'One prop a player a game, picked where the projection gives the side a 60% chance or more.',
        'use': 'It fills the props on Predictions, staked at full Kelly with the week scaled to a budget.',
        'f': ["P(over) = the projection's shape by decile", f"chance = .5 + {d3(R['c'])} × (P − .5) · pick at P ≥ {d3(R['pstar'], 2)}",
              f"week budget {R['budget']:g}% of bankroll · cap {R['cap']:g}% a prop"],
        'test': {'t': f"held out {' and '.join(B['bySeason'])} at −110",
                 'tiles': [['props', f"{w['n']:,}", f"{w['games']} games"], ['hit rate', f"{w['hit'] * 100:.1f}%", 'break-even 52.4%'], ['t', f"{w['t']:.1f}", f"ROI {pc(w['roi'])}"]]},
        'viz': {'kind': 'bars', 't': 'held-out hit rate by stat', 'unit': '%',
                'rows': [[lab.get(k, k), round(v['hit'] * 100, 1)] for k, v in sorted(B['byStat'].items(), key=lambda kv: -kv[1]['hit'])]},
        'foot': f"registered {R['registered']} · calibration shrink fit on the tuning seasons",
    }


def tennis(h):
    T = h.J('data/tennis_picks_fit.json'); H = T['heldAtX']
    return {
        'ab': 'Tennis picks',
        'stands': 'tennis moneyline picks · tour-level main draws',
        'what': f"The model's side when its win chance differs from the Novig no-vig price by {T['x'] * 100:g} points or more.",
        'use': 'It makes the tennis picks on Predictions, which are on paper stakes.',
        'f': [f"pick when model − no-vig ≥ {T['x'] * 100:g} points", f"chance = no-vig + {d3(T['leak'], 1)} × k toward the model · k {d3(T['k'])}",
              f"cap {T['cap']:g}% a bet"],
        'test': {'t': f"held out {T['held'][0]}, tuned on {T['tune'][0]}",
                 'tiles': [['picks', f"{H['n']:,}", f"{H['w']}-{H['l']}"], ['worth at close', pc(H['clvRet']), 'an upper bound'], ['t', f"{H['clvT']:.1f}", f"ROI {pc(H['roi'])}"]]},
        'viz': {'kind': 'line', 't': 'worth at close by the gap', 'x': 'gap at least, points of chance', 'y': 'worth at close, %', 'dots': 1, 'ref': 0, 'xlo': 0,
                'series': [{'n': f"held out {T['held'][0]}", 'pts': [[g['x'] * 100, g['clvRet'] * 100] for g in T['heldGrid'] if g['n'] >= 30]},
                           {'n': f"tuning {T['tune'][0]}", 'pts': [[g['x'] * 100, g['clvRet'] * 100] for g in T['grid'] if g['n'] >= 30]}]},
        'foot': 'the live price comes later than the open the backtest bets at',
    }


def set_scores(h):
    S = h.J('scripts/research/sweep_nov19/tennis-cs2/ts_results.json')
    yrs = sorted(S['seasons'])
    top = None
    try:
        m = next(x for x in h.J('data/tennis.json')['matches'] if x.get('ss') and x.get('state') == 'pre')
        last = lambda n: n.split(' ', 1)[-1]
        top = {'t': f"set-score chances · {m['ev']} {m['rd']}",
               'rows': [[f"{last(m['a']['n'] if a > b else m['b']['n'])} {max(a, b)}-{min(a, b)}", '', '', round(p * 100, 1)] for a, b, p in sorted(m['ss'], key=lambda r: -r[2])], 'dec': 1, 'unit': '%'}
    except Exception as e:
        print('  warning: set-score example match skipped', repr(e))
    return {
        **({'top': top} if top else {}),
        'ab': 'Set scores',
        'stands': 'set-score chances · tennis',
        'what': "The chance of each final set score of a tennis match, built from the model's match chance.",
        'use': 'It shows under the win bar of each match card on the tennis matches tab.',
        'f': ['set logit = x + tau × e · e drawn once a match', f"x solved to the match chance · tau = {S['best_tau']:g}"],
        'test': {'t': 'exact set-score log loss, held out', 'lo': True, 'unit': '',
                 'rows': [['with tau', S['ll']['tau_held'], 1], ['independent sets', S['ll']['iid_held'], 0]],
                 'n': f"{S['held']['n']:,} matches · t {S['held']['t']:.1f} by tournament"},
        'viz': {'kind': 'line', 't': 'tuning log loss by tau', 'x': 'tau', 'y': 'log loss', 'dots': 1,
                'series': [{'n': 'tuning', 'pts': [[float(k), v] for k, v in S['tune_ll'].items()]}], 'marks': [[S['best_tau'], f"{S['best_tau']:g}"]],
                'ylo': min(S['tune_ll'].values()) - .002, 'yhi': max(S['tune_ll'].values()) + .006},
        'foot': f"tour main draws {yrs[0]}-{yrs[-1]} · a player better on the day stays better across sets",
    }


def flips(h):
    F = h.J('data/games_flips.json'); A = F['all']
    return {
        'ab': 'ML board',
        'stands': 'moneyline board · flips',
        'what': 'Every game whose model winner is priced from −200 to +200, and a flip is one where that side is the market underdog.',
        'use': 'It is a display on the picks tab and it makes no picks.',
        'f': ['board: model winner priced −200 to +200', 'flip: model winner ≠ market favorite'],
        'test': {'t': 'flips held out, every sport', 'tiles': [['flips', f"{A['n']:,}", f"{A['w']:,} won"], ['return', pc(A['roi']), f"t {A['t']:.2f}"],
                                                               ['won', f"{A['hit'] * 100:.1f}%", f"market said {A['mkt'] * 100:.1f}%"]]},
        'viz': {'kind': 'bars', 't': 'flip return by sport, held out', 'unit': '%', 'rows': [[SP[k], round(v['roi'] * 100, 1)] for k, v in F['sports'].items()]},
        'top': {'t': 'flips by sport', 'rows': [[SP[k], f"won {v['hit'] * 100:.1f}%", '', v['n'], f"market {v['mkt'] * 100:.1f}% · t {v['t']:.2f}"] for k, v in sorted(F['sports'].items(), key=lambda kv: -kv[1]['n'])], 'dec': 0},
        'foot': 'display only, it is not a pick rule',
    }


def not_picked(h):
    rows = []

    def add(lab, fn):
        try:
            t, n = fn(); rows.append([lab, round(t, 2), n])
        except Exception as e:
            print('  warning: not picked row skipped', lab, repr(e))

    def nhl():
        r = h.J('data/nhl_picks_research.json')['ml'][0]; s = r[max(k for k in r if k != 'x')]
        return s['t'], s['n']
    intl = lambda k: (lambda p: (p['clv_t'], p['bets']))(h.J('data/soccer_intl_fit.json')['report']['picks'][k])
    book = lambda d: (d['t'], d['n'])
    add('NHL moneyline', nhl)
    add('MLS 1X2', lambda: book(h.J('data/soccer_mls_research.json')['base']['picks']['grid'][0]['hold']))
    add('internationals 1X2', lambda: intl('1x2'))
    add('internationals O/U 2.5', lambda: intl('ou'))
    add('NBA props', lambda: book(h.J('data/nba_props_research.json')['tests']['wed v close']['held']['book']))
    add('NHL props', lambda: book(h.J('data/nhl_props_research.json')['tests']['close']['held']['book']))
    rows.sort(key=lambda r: r[1])
    return {
        'ab': 'Not picked',
        'stands': 'markets tested and off',
        'what': 'The markets that were tested and are off, because their held-out picks did not beat the close.',
        'use': 'Their game projections still show on the game table, and Kelly % reads off.',
        'f': ['on only when held-out worth at close > 0', f"at t ≥ {h.J('data/games_picks_rules.json')['keepT']:g} on 30 or more picks"],
        'viz': {'kind': 'bars', 't': 'held-out t by market, every pick', 'unit': '', 'rows': [r[:2] for r in rows]},
        'top': {'t': 'held-out picks behind each test', 'rows': [[r[0], '', '', r[2], f"t {r[1]:.2f}".replace('-', '−')] for r in sorted(rows, key=lambda r: -r[2])], 'dec': 0},
        'foot': 'props are judged at the book price, the rest at the close',
    }


def pickem(h):
    P = h.J('data/cs2_pickem.json'); F = h.J('data/cs2_pickem_fit.json'); b = P['bt']
    vrs = F['score']['held/swiss']['VRS ev']
    lab = {'30': '3-0', 'adv': 'advance', '03': '0-3'}; ix = {'30': 0, 'adv': 1, '03': 3}
    rows = [[t['n'], lab[k], '', round(t['p'][ix[k]] * 100)] for k in ('30', 'adv', '03') for t in P.get('picks', {}).get(k, [])]   # none in a bracket stage
    se = F['score']['held/se']
    return {
        'ab': "Pick'Em",
        'stands': "Valve Major Pick'Em · CS2",
        'what': "The Major Pick'Em picks with the best chance of 5 or more correct in a Swiss stage, and of all three in the bracket.",
        'use': "It fills the pick'em tab on the Counter-Strike page once a stage's field and round 1 are known.",
        'f': ['stage: two 3-0, two 0-3, six to advance', 'maximize P(5+ of 10) over joint stage sims', 'bracket: maximize P(all 3)'],
        'test': {'t': f"Swiss stages passed (5+ of 10), held out since {F['split'][:7]}", 'lo': False, 'unit': '',
                 'rows': [['ARK picks', b['pass'], 1], ['VRS', vrs['pass'], 0], ['predicted', b['pPass'], 0], ['seed chalk', b['chalk'], 0]],
                 'n': f"{b['n']} stages · mean correct {b['correct']:.2f}, chalk {b['chalkCorrect']:.2f}"},
        'viz': {'kind': 'bars', 't': f"bracket challenges got, of 3 · {b['nSe']} brackets", 'unit': '',
                'rows': [['ARK picks', round(b['se'], 2)], ['VRS', round(se['VRS ev']['nGot'], 2), 0], ['seed chalk', round(b['seChalk'], 2), 0]]},
        **({'top': {'t': f"{P['event']} · {P['stage']} picks", 'rows': rows, 'dec': 0, 'unit': '%'}} if rows else {}),
        'foot': 'picks show the chance each lands · coin chance · ' + ' · '.join(f'{k} {v * 100:.0f}%' for k, v in P['coin'].items()),
    }


BUILD = {
    'Game projection': game_projection, 'Games to watch (W)': watch, 'Game quality (GQ)': game_quality,
    'Shots rating (national teams)': shots, 'Altitude gap (internationals)': altitude, 'Edge / gap': edge, 'Pick rule (X)': pick_rule,
    'Calibrated edge': calibrated, 'Kelly %': kelly, 'Live vs the market': live, 'Nightly cap': night_cap,
    'Close / CLV / Worth at close': clv, 'Bad open filter': bad_open, 'Close predictor': close_pred, 'Totals recentring': recentre,
    'Paper book': paper, 'Growth / DD 25/50': growth, 'NFL props': nfl_props, 'Tennis picks': tennis,
    'Set-score chances (tennis)': set_scores, 'Moneyline board / flip': flips, 'Not picked': not_picked, "Major Pick'Em (CS2)": pickem,
}


def cards(h):
    terms = {e['term'] for s in h.J('data/library.json')['sections'] for e in s['entries']}
    out = {}
    for term, fn in BUILD.items():
        if term not in terms:
            print('  warning: games card skipped, no glossary entry:', term)
            continue
        try:
            out[term] = fn(h)
        except Exception as e:
            print('  warning: games card skipped:', term, repr(e))
    return out
