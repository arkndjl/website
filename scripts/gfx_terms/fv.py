# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Explainer GFX cards for the "FV and grades" glossary section (scripts/glossary_gfx.py runs cards(h)).

Every number is read from a fit or board file at build time. A card whose file is missing or changed shape is skipped
with a warning, so one odd file never stops the run."""
import datetime, glob, json, re

LOGO = {'cfb': 'CFB', 'cbb': 'CBB', 'hockey': 'hockey', 'soccer': 'soccer', 'atp': 'ATP', 'wta': 'WTA', 'tennis': 'tennis'}


def _f3(x):
    return f'{x:.3f}'.lstrip('0') if x >= 0 else '-' + f'{-x:.3f}'.lstrip('0')


def _table(h, start):
    """a conversion chart of data/library.json fv_tables, by the start of its board name: (cols, rows)"""
    t = next(t for t in h.J('data/library.json')['fv_tables'] if t['board'].startswith(start))
    return t['cols'], t['rows']


def _rows(d):
    """a cols / rows board file as dicts"""
    return [dict(zip(d['cols'], r)) for r in d['rows']]


# ------------------------------------------------------------------ the scale
def ladder(h):
    cols, rows = _table(h, 'All boards')
    fb, bk = cols.index('football'), cols.index('basketball')
    hk = dict((int(t), c) for t, c in h.J('data/hockey.json')['fit']['cuts'])
    per = {r[0]: r[2] for r in _table(h, 'Hockey')[1]}
    cl = h.J('data/hockey.json')['fit']['classes']
    return {
        'ab': 'ladder', 'stands': 'the outcome each FV tier stands for',
        'what': 'The realized result behind each FV tier, set by how rare that result is on each board.',
        'use': 'It is the target every FV model is fit on, and each board keeps its own ladder.',
        'f': ['tier = the outcome as rare as the tier on that board', '50 regular · 60 plus · 70 star · 80 generational'],
        'viz': {'kind': 'bars', 'txt': 1, 't': 'football (NFL career) · basketball (NBA role)',
                'rows': [[f'{r[0]} {r[1]}', f"{r[fb]} · {r[bk].split(',')[0]}"] for r in rows if int(r[0]) >= 40]},
        'top': {'t': f"hockey: peak WAR a season a tier takes · {cl[0]}-{str(cl[1])[2:]} classes",
                'rows': [[f'FV {t} · {per.get(str(t), "")}', '', '', hk[t]] for t in sorted(hk, reverse=True)], 'dec': 2},
        'foot': 'soccer is cut by birth year and position, tennis by birth year on each tour',
    }


def stretch(h):
    B = h.J('data/fv_scale.json')['boards']
    A = h.J('data/fv_alltime.json')
    kt = lambda ks: ' · '.join(f"{LOGO[k]} {B[k]['K']:.1f} / {B[k]['T']:.1f}" for k in ks)
    rows = []
    for sp in ('cfb', 'cbb', 'hockey', 'soccer', 'tennis'):
        kk = (lambda r: B['atp' if r.get('pos') == 'ATP' else 'wta']['K']) if sp == 'tennis' else (lambda r, sp=sp: B[sp]['K'])
        up = sorted((r for r in A[sp]['rows'] if r['fvx'] > kk(r)), key=lambda r: -r['fvx'])[:2]
        rows += [[r['name'], f"{A[sp]['label']} {r['season']}", str(r.get('team') or '').upper() if sp == 'tennis' else r.get('team') or '', r['fvx'], f"reads {r['fv']}"] for r in up]
    ser = [{'n': LOGO[k], 'pts': [[50, 50], [B[k]['K'], B[k]['K']], [B[k]['T'], 80], [80, 80]]} for k in ('cfb', 'cbb', 'hockey', 'atp')]
    return {
        'ab': 'K / T', 'stands': 'the stretched top of the headline FV',
        'what': "Above each board's knot K the headline runs in a straight line to 80 at T.",
        'use': 'It makes an 80 reachable about once every 5 seasons, and the order of players does not change.',
        'f': ['FV = mean, up to K', 'FV = K + (80 − K) × (mean − K) / (T − K), above K',
              'K / T: ' + kt(('cfb', 'cbb', 'hockey')), kt(('soccer', 'atp', 'wta'))],
        'viz': {'kind': 'line', 't': 'exact mean to headline', 'x': 'exact mean (fvx)', 'y': 'headline FV', 'series': ser,
                'xlo': 50, 'xhi': 80, 'ylo': 50, 'yhi': 80},
        'top': {'t': 'highest exact means all time, two a board', 'rows': rows, 'dec': 1},
        'foot': 'K = the mean about 3 players a season reach · T = the level one player reaches about every 5 seasons',
    }


def tierodds(h):
    D = h.J('data/fv_dist.json')
    c, b = D['cfb'], D['cbb']
    H = c['heldOut']
    lab = [('model', 'model', 1), ('one spread', 'one spread', 0), ('spread by position', 'spread by pos', 0),
           ('grade +/- one spread', 'grade ± spread', 0), ('no information', 'no information', 0)]
    cal = [[o['pred'], o['real'], bd['n']] for bd in c['scorecard']['bands'] for o in bd['odds']]
    T = h.J('data/tennis_prospects.json')['atp']['board']
    top = sorted(T, key=lambda r: -r['fvx'])[:10]
    return {
        'ab': 'range', 'stands': 'FV range and tier odds',
        'what': "A player's odds of reaching every outcome tier, and his 10th to 90th percentile outcome.",
        'use': 'They are shown in the player dropdown, and the mean of the odds is the headline FV.',
        'f': ['outcome* = a + b × grade + spread × e', 'P(tier or better) = 1 − Φ((cut − mean) / spread)',
              f"cuts at {c['edges'][0]}, {c['edges'][1]} ... {c['edges'][-1]} · range = 10th to 90th percentile"],
        'test': {'t': 'CFB tier odds held out · RPS', 'lo': True, 'unit': '',
                 'rows': [[n, H[k]['rps'], o] for k, n, o in lab if k in H],
                 'n': f"{H['model']['n']:,} player seasons · CBB model {_f3(b['heldOut']['model']['rps'])} ({b['heldOut']['model']['n']:,})"},
        'viz': {'kind': 'cal', 't': 'CFB: odds given vs share reached', 'lo': 0, 'hi': 1, 'pct': True, 'rows': cal},
        'top': {'t': 'ATP prospects: headline FV, 10th to 90th range, chance of 60+',
                'rows': [[r['name'], f"{r['lo']}-{r['hi']}", f"60+ {round(100 * r['p60'])}%", r['fv']] for r in top], 'dec': 0},
        'foot': 'spread terms kept in CFB: ' + ', '.join({'under': 'underclassman', 'early': 'early season', 'walkon': 'walk-on', 'cons': 'consensus'}.get(k, k) for k in c['kept']),
    }


def tierchance(h):
    hk = h.J('data/hockey.json')
    P = [r for r in hk['board'] + hk['pipe'] if r.get('p60') is not None and r.get('fvx') is not None]
    ser = []
    for n, k in (('NHL% (40+)', 'p40'), ('Reg% (50+)', 'p50'), ('Star% (60+)', 'p60')):
        pts = []
        for lo in range(20, 75, 5):
            xs = [r for r in P if lo <= r['fvx'] < lo + 5]
            if len(xs) >= 2:
                pts.append([round(sum(r['fvx'] for r in xs) / len(xs), 1), round(100 * sum(r[k] for r in xs) / len(xs), 1)])
        ser.append({'n': n, 'pts': pts})
    top = sorted(hk['board'], key=lambda r: -r['p60'])[:10]
    return {
        'ab': 'Star%', 'stands': 'tier chances · NBA%, NHL%, Top%, Reg%, Star%',
        'what': 'The chance a player reaches a set outcome tier, shown as a column beside his FV.',
        'use': 'It splits two players on the same FV, one a safe regular and one a long shot at a star.',
        'f': ['chance = P(outcome FV ≥ tier)', 'NBA% 30+ · NHL% and Top% 40+ · Reg% 50+ · Star% 60+'],
        'viz': {'kind': 'line', 't': f"hockey board and drafted prospects ({len(P)}): mean chance by FV", 'x': 'exact mean (fvx)', 'y': 'chance, %',
                'series': ser, 'ylo': 0, 'yhi': 100, 'dots': 1},
        'top': {'t': f"highest Star% · {hk['year']} draft board", 'rows': [[r['name'], r['pos'], r['league'], round(100 * r['p60']), r['club']] for r in top], 'dec': 0, 'unit': '%'},
        'foot': 'hockey tiers are ranks in a draft class: top 45, top 20, top 5',
    }


def plus(h):
    S = h.J('data/soccer_prospects.json')['board']
    T = h.J('data/tennis_prospects.json')
    ten = T['atp']['board'] + T['wta']['board']

    def by_age(rows):
        pts = []
        for a in range(15, 22):
            xs = [r for r in rows if r.get('age') is not None and a <= r['age'] < a + 1]
            if len(xs) >= 20:
                pts.append([a + .5, round(100 * sum(1 for r in xs if r.get('plus')) / len(xs), 1)])
        return pts
    sh = lambda rows: round(100 * sum(1 for r in rows if r.get('plus')) / len(rows))
    top = sorted((r for r in S if r.get('plus')), key=lambda r: (-r['fv'], -r['fvx']))[:10]
    return {
        'ab': '+', 'stands': 'young for the grade · soccer, tennis',
        'what': 'A + marks a player whose odds of becoming a star beat those of a player 2.5 FV higher.',
        'use': 'It is the upside flag beside the FV on the soccer and tennis prospect boards, and age is all it reads.',
        'f': ['+ when P(60+ | FV, age) ≥ P(60+ | FV + 2.5)'],
        'viz': {'kind': 'line', 't': 'share of the board with a +, by age', 'x': 'age', 'y': 'share with a +, %', 'dots': 1, 'ylo': 0, 'yhi': 100,
                'series': [{'n': f'soccer top {len(S):,}', 'pts': by_age(S)}, {'n': 'tennis ATP + WTA', 'pts': by_age(ten)}]},
        'top': {'t': 'highest soccer grades with a +', 'rows': [[r['name'], f"age {r['age']:.1f}", r.get('lg') or '', r['fv'], r['club']] for r in top], 'dec': 0},
        'foot': f"{sh(S)}% of the soccer top {len(S):,} and {sh(ten)}% of tennis prospects carry one",
    }


def estage(h):
    src = (h.ROOT / 'scripts/cbb_data.py').read_text()
    doy = {int(k): int(v) for k, v in re.findall(r'(\d+):\s*(\d+)', re.search(r'BIRTH_DOY\s*=\s*\{([^}]*)\}', src).group(1))}
    day = lambda n: (datetime.date(2001, 1, 1) + datetime.timedelta(days=n - 1)).strftime('%b %-d')
    B = _rows(h.J('static/data/cbb-all.json'))
    est = [r for r in B if r.get('ageEst') is not None]
    return {
        'ab': 'est. age', 'stands': 'estimated age · CBB, birth year only',
        'what': 'A player with only a birth year gets the mean birth day of players as old for their class as he is.',
        'use': 'It replaces the Oct 15 stand-in date, so his age on the board and in the model is closer.',
        'f': ['k = first D-I season − birth year − (class − 1)', 'birth day = the mean day of the year for his k'],
        'viz': {'kind': 'bars', 't': 'mean day of the year born, by k', 'unit': '',
                'rows': [[f'k {k} · {day(v)}', v] for k, v in sorted(doy.items())] + [['Oct 15 stand-in', 288, 0]]},
        'foot': f"{len(est):,} of {len(B):,} players on the board today carry an estimated age",
    }


def prov(h):
    f = h.J('data/hockey_prov_fit.json')
    hk = h.J('data/hockey.json')
    top = sorted((r for r in hk['board'] if r.get('prov')), key=lambda r: -r['fvx'])[:10]
    cl = f['classes']
    return {
        'ab': 'prov', 'stands': 'provisional grade',
        'what': "A player who isn't on the source board is graded up from the 20 floor on every driver on file for him.",
        'use': 'He is ranked in FV order with a prov tag, so a board never stops at its source list.',
        'f': ['hockey: FV = 20 floor + NHLe, age, plus-minus, height', 'CBB: ridge on size, class, age, recruit rank, team FV'],
        'test': {'t': 'hockey, leave one class out · squared error', 'lo': True, 'unit': '',
                 'rows': [['prov model', f['mse'], 1], ['late-pick line', f['mseLate'], 0], ['NHLe alone', f['mseNhle'], 0], ['flat 20s', f['mseFlat'], 0]],
                 'n': f"{f['n']:,} draft-eligibles off the board · {cl[0]}-{str(cl[1])[2:]} · t = {f['vsLate']['t']} on the late-pick line"},
        'viz': {'kind': 'cal', 't': 'given vs became', 'lo': 20, 'hi': 30, 'rows': [[c['pred'], c['real'], c['n']] for c in f['calib']]},
        'top': {'t': f"highest provisional grades · {hk['year']} hockey board ({hk['prov']['shown']} shown)",
                'rows': [[r['name'], r['pos'], r['league'], r['fvx'], r['club']] for r in top], 'dec': 1},
        'foot': f"{f['drafted']:,} of the {f['n']:,} were drafted and {f['nhl']:,} reached the NHL",
    }


# ------------------------------------------------------------------ the models
def cfbm(h):
    c = h.J('data/cfb.json')
    ck = h.J('data/fv_alltime.json')['cfb']
    B = _rows(h.J('static/data/cfb-all.json'))
    top = sorted((r for r in B if r.get('fvx') is not None), key=lambda r: -r['fvx'])[:10]
    w = c['model']['consensus']['w']
    dist = sorted((int(k), v) for k, v in c['dist']['all'].items() if int(k) >= 30)
    return {
        'ab': 'CFB FV', 'stands': 'the CFB FV model · NFL outcome',
        'what': 'The model that grades every FBS and FCS player on the NFL career his profile has led to.',
        'use': 'It sets the CFB board, the draft board, xNIL, and the team and unit ratings built on FV.',
        'f': ['composite = production + On3 talent + age, frame, combine', 'rank in class and position → FV on NFL outcome counts',
              f"blended with the scouting consensus ({c['model']['consensus']['boards']} boards) at {w:g}"],
        'parts': [['model composite', 1 - w], ['scouting consensus (full coverage)', w]],
        'test': {'t': f"held out: grade given vs NFL outcome, drafts {ck['outcome'].split('drafts ')[-1]}",
                 'tiles': [['slope', f"{ck['check']['slope']:.2f}", '1 = exact'], ['bias', f"{ck['check']['bias']:+.1f}", 'FV points'],
                           ['players', f"{ck['check']['n']:,}", f"{ck['seasons'][0]}-{ck['seasons'][1]}"]]},
        'viz': {'kind': 'dist', 't': f"live board, FV 30 and up ({sum(v for _, v in dist):,} of {c['population']:,})",
                'bins': [[k, v] for k, v in dist], 'mark': 50, 'marks': [[50, 'regular'], [60, 'plus']]},
        'top': {'t': f"highest grades on the board · {c['season']}",
                'rows': [[r['name'], r['pos'], r['team'], r['fv'], f"mean {r['fvx']:.1f}", r.get('logo')] for r in top], 'dec': 0},
        'foot': 'outcome = NFL AV a season on the FV scale · positional value scales elite RB, LB, DL, TE and S',
    }


def cbbm(h):
    c = h.J('data/cbb.json')
    lf = h.J('data/cbb_live_fit.json')
    y = c['backtest']['yardsticks']
    B = _rows(h.J('static/data/cbb-all.json'))
    top = sorted((r for r in B if r.get('fvx') is not None), key=lambda r: -r['fvx'])[:10]
    md = lambda s: (lambda m, d: datetime.date(2001 if int(m) >= 7 else 2002, int(m), int(d)).toordinal())(*s.split('/'))
    d0 = md(lf['byDate'][0]['date'])
    return {
        'ab': 'CBB FV', 'stands': 'the CBB FV model · NBA outcome',
        'what': 'The model that grades every D-I player and listed international on his NBA outcome.',
        'use': 'It sets the CBB board and draft board, and it moves in season as his minutes add up.',
        'f': ['E[FV] = 20 + 10 P(30+) + 10 P(40+) + 10 P(50+)', '+ (mean 60+ career − 50) × P(60+)',
              f"in season: w = min / (min + k) · k {lf['k']['newcomer']} newcomers, {lf['k']['returner']} returners"],
        'test': {'t': f"reached the NBA · AUC · boards {c['backtest']['train']['boards']}", 'lo': False, 'unit': '',
                 'rows': [['FV model', y['model'], 1], ['recruit rank', y['recruit_rank'], 0], ['last BPM', y['last_bpm'], 0]],
                 'n': f"{c['backtest']['train']['rows']:,} player seasons"},
        'viz': {'kind': 'line', 't': 'in season: error on the full-season rating', 'x': f"days from {lf['byDate'][0]['date']}", 'y': 'RMSE', 'ylo': 0,
                'series': [{'n': 'preseason + now', 'pts': [[md(r['date']) - d0, r['rmseBlend']] for r in lf['byDate']]},
                           {'n': 'preseason alone', 'pts': [[md(r['date']) - d0, r['rmsePre']] for r in lf['byDate']]}]},
        'top': {'t': f"highest grades on the board · {c['season']}",
                'rows': [[r['name'], r['cls'] or '', r['team'], r['fv'], f"NBA {round(100 * r['nbaP'])}%" if r.get('nbaP') is not None else '', r.get('logo')] for r in top], 'dec': 0},
        'foot': f"one ridge logistic a rung · fit on the {c['train']} boards · {lf['playerSeasons']:,} player seasons in the in-season fit",
    }


def hockeym(h):
    hk = h.J('data/hockey.json')
    f = hk['fit']
    top = sorted(hk['board'], key=lambda r: -r['fvx'])[:10]
    cl = f['classes']
    return {
        'ab': 'Hockey FV', 'stands': 'the hockey FV model · NHL outcome',
        'what': 'An OLS on outcome FV for the draft class, and for drafted players short of 100 NHL games.',
        'use': 'It sets the hockey prospects board, the drafted prospects list, and xSlot.',
        'f': ['FV = const + log slot + D + G + draft-year NHLe + class', 'after the draft: + NHLe, pro games, World Juniors, NHL WAR'],
        'test': {'t': 'outcome FV, leave one class out · squared error', 'lo': True, 'unit': '',
                 'rows': [['FV model', f['mse'], 1], ['draft slot alone', f['mseSlot'], 0]],
                 'n': f"{f['picks']:,} picks · {cl[0]}-{str(cl[1])[2:]} classes · NHLe t = {f['ev']['nhle']['t']}, {f['ev']['nhle']['wins']} of {f['ev']['nhle']['of']} classes"},
        'viz': {'kind': 'cal', 't': 'FV given vs outcome FV', 'lo': 20, 'hi': 70, 'rows': [[c['pred'], c['real'], c['n']] for c in f['calib']]},
        'top': {'t': f"highest grades · {hk['year']} draft board", 'rows': [[r['name'], r['pos'], r['league'], r['fv'], r['club']] for r in top], 'dec': 0},
        'foot': f"outcome = best 3 WAR seasons of the first {f['window']} after the draft, by rarity in a class",
    }


def soccerm(h):
    d = h.J('data/soccer_prospects.json')
    m, f = d['model'], d['fit']
    top = sorted(d['board'], key=lambda r: -r['fvx'])[:10]
    return {
        'ab': 'Soccer FV', 'stands': 'the soccer FV model · peak GAR',
        'what': 'A grade for every under-22 on his peak GAR at ages 22 to 26, from a line and boosted trees.',
        'use': 'It sets the soccer prospects board and the tier chances beside it.',
        'f': ['raw = ½ OLS grade + ½ boosted-tree grade', 'age, market value, GAR, minutes share, club strength, position'],
        'parts': [['OLS', .5], ['boosted trees', .5]],
        'test': {'t': 'outcome FV, birth cohorts held out · squared error', 'lo': True, 'unit': '',
                 'rows': [['OLS + trees', m['mse'], 1], ['OLS alone', m['mseOls'], 0], ['age + market value', m['mseBase'], 0]],
                 'n': f"{m['n']:,} prospect seasons {f['rows'][0]}-{str(f['rows'][1])[2:]} · R² {_f3(f['r2'])}"},
        'viz': {'kind': 'cal', 't': 'FV given vs outcome FV', 'lo': 20, 'hi': 70, 'rows': [[c['pred'], c['real'], c['n']] for c in f['calib']]},
        'top': {'t': f"highest grades · {d['season']} · pool of {d['pool']:,} under-22s",
                'rows': [[r['name'], r['pos'], r.get('lg') or '', r['fv'], r['club']] for r in top], 'dec': 0},
        'foot': f"outcome = best three GAR seasons at ages {f['peakAges'][0]}-{f['peakAges'][1]}, by rarity in a birth year and position group",
    }


def tennism(h):
    F = h.J('data/tennis_prospects_fit.json')
    B = h.J('data/tennis_prospects.json')
    sa, sw = F['atp']['snaps'][B['snap']], F['wta']['snaps'][B['snap']]
    top = sorted([dict(r, tour='ATP') for r in B['atp']['board']] + [dict(r, tour='WTA') for r in B['wta']['board']], key=lambda r: -r['fvx'])[:10]
    return {
        'ab': 'Tennis FV', 'stands': 'the tennis FV model · peak ranking',
        'what': 'A hurdle model for every ATP and WTA player under 22 with a ranking or a pro match in the last year.',
        'use': 'It sets the two tennis prospect boards and their top-100, top-50 and top-12 chances.',
        'f': ['p = logistic for any peak value', 'FV = (1 − p) × 20 + p × mean FV given value', 'age, rank, Elo, win rate, pro debut, match volume'],
        'test': {'t': f"ATP outcome FV, birth years held out · squared error", 'lo': True, 'unit': '',
                 'rows': [['hurdle model', sa['mse'], 1], ['age + rank', sa['mseBase'], 0], ['no information', sa['mseNull'], 0]],
                 'n': f"{sa['n']:,} player seasons · R² ATP {_f3(sa['r2'])}, WTA {_f3(sw['r2'])}"},
        'viz': {'kind': 'cal', 't': 'ATP: FV given vs outcome FV', 'lo': 20, 'hi': 75, 'rows': [[c['pred'], c['real'], c['n']] for c in sa['calib']]},
        'top': {'t': f"highest grades · {B['season']} · ATP pool {B['atp']['pool']:,}, WTA {B['wta']['pool']:,}",
                'rows': [[r['name'], r['tour'], f"No. {r['rank']}" if r.get('rank') else 'unranked', r['fv'], f"age {r['age']:.1f}"] for r in top], 'dec': 0},
        'foot': f"outcome = points above No. {F['replRank']} at ages {F['peakAges'][0]}-{F['peakAges'][1]}, births {F['cohorts'][0]}-{F['cohorts'][1]} · height is never an input",
    }


def cs2m(h):
    d = h.J('data/cs2_players.json')
    f = h.J('data/cs2_proj_fit.json')
    P = d['prospects']
    top = sorted(P, key=lambda r: (-r['fv'], -r['proj']))[:10]
    r = f['rmseRWA']
    return {
        'ab': 'CS2 FV', 'stands': 'CS2 prospect FV · projected ARKRWA',
        'what': 'Projected ARKRWA over the next year against tier-1 starters, on the 20-80 scale.',
        'use': 'It ranks the Counter-Strike prospects board, where 50 is an average tier-1 starter.',
        'f': ['FV = 50 + 10 × (projected ARKRWA − tier-1 mean) / SD', 'projection: rating, age, share of rounds at S/A-tier events'],
        'test': {'t': f"ARKRWA over the next {f['h']} days · RMSE", 'lo': True, 'unit': '',
                 'rows': [['rating + age', r['age'], 1], ['rating regressed', r['rate'], 0], ['rating as is', r['flat'], 0]],
                 'n': f"held out from {f['held'][:7]} · {f['playersHeld']:,} players · t = {abs(f['vs']['age-rate']['t'])} on the regressed rating"},
        'viz': {'kind': 'dist', 't': f"prospects board ({len(P)})", 'bins': h.hist([p['fv'] for p in P], 20, 60, 5), 'mark': 50, 'marks': [[50, 'tier-1 avg']]},
        'top': {'t': f"highest grades · {d['asof'][:10]}", 'rows': [[p['n'], f"{p['maps']} maps", p['tm'], p['fv'], f"T1 {round(100 * p['t1p'])}%" if p.get('t1p') is not None else ''] for p in top], 'dec': 0},
        'foot': 'a prospect is under 20 with maps at S-tier events · T1 = chance of 20+ S-tier maps within a year',
    }


def mlb(h):
    cols, rows = _table(h, 'MLB')
    w = cols.index('WAR / season')
    return {
        'ab': 'MLB FV', 'stands': 'MLB future value · hand-graded',
        'what': 'The baseball boards are graded by hand on the FanGraphs 20-80 tiers, with no model behind them.',
        'use': 'The grades are in the draft hitters, U19 MiLB and White Sox org articles.',
        'f': ['FV = the tier of his projected peak role', '50 average regular · 60 All-Star · 80 top 5 overall'],
        'viz': {'kind': 'bars', 'txt': 1, 't': 'tier · hitter · starting pitcher · WAR a season at peak',
                'rows': [[r[0], f"{r[1]} · SP {r[2]} · {r[w]} WAR" if r[w] not in ('-', '') else f'{r[1]}'] for r in rows]},
        'foot': 'no live rarity or held-out check, since the grades are by hand',
    }


# ------------------------------------------------------------------ recruits
def _rfv(r):
    """a CFB recruit's headline FV: the index score (`fv`), the year-1 xFV in a file from before Dec 8 2026"""
    return r['fv'] if r.get('fv') is not None else r['xfv']


def xfv(h):
    f = h.J('data/cfb_recruit_fit.json')
    R = h.J('data/cfb_recruits.json')
    H = h.J('data/cfb_recruit_headline.json')   # the index against the year-1 xFV, 2011-19 signees held out by class (Dec 8 2026)
    top = sorted(R['class'], key=lambda r: -_rfv(r))[:10]
    m = H['headline']
    return {
        'ab': 'FV', 'stands': 'recruit FV · high school recruits',
        'what': "A recruit's FV is the mean outcome of past recruits with his profile. xFV is what he is worth in year 1.",
        'use': 'FV orders the class tables and sums to the class score. xFV and Y1 FV carry next season.',
        'f': [f"CFB FV = P(drafted) × FV if drafted + (1 − P(drafted)) × {f['floor']}", f"CFB xFV = On% × Y1 FV + (1 − On%) × {f['floor']}", 'CBB = P(reach NBA) × FV given NBA, on consensus rank'],
        'test': {'t': 'CFB realized FV, classes held out · squared error', 'lo': True, 'unit': '',
                 'rows': [['FV (index)', m['mse']['index'], 1], ['xFV (year 1)', m['mse']['xfv'], 0], ['Y1 FV', m['mse']['y1'], 0]],
                 'n': f"{H['n']:,} signees {H['classes'][0]}-{str(H['classes'][1])[2:]} · t = {m['t']:.2f} · {m['won'].replace('/', ' of ')} classes"},
        'viz': {'kind': 'bars', 'txt': 1, 't': 'CFB rank in class · FV given · xFV given · reached',
                'rows': [[x['tier'], f"{x['index']:.1f} · {x['xfv']:.1f} · {x['reached']:.1f}"] for x in H['tiers']]},
        'top': {'t': f"highest FV · CFB class of {R['next']}",
                'rows': [[r['name'], r['pos'], r.get('team') or 'uncommitted', _rfv(r), f"Y1 {round(r['fvOn'])} · On {round(100 * r['pOn'])}%", r.get('logo')] for r in top], 'dec': 1},
        'foot': 'the profile is weighted on NFL outcomes of the 2011-19 classes, and the index still reads low at the very top',
    }


def y1fv(h):
    m = h.J('data/cbb_recruits.json')
    y = m['model']['y1fv']
    f = h.J('data/cfb_recruit_fit.json')
    C = m['classes'][0]
    top = sorted((r for r in C['list'] if r.get('y1fv') is not None), key=lambda r: -r['y1fv'])[:10]
    return {
        'ab': 'Y1 FV', 'stands': 'year 1 FV · recruits',
        'what': 'The grade a recruit would carry at the end of his first college season if he plays.',
        'use': 'It is the Y1 FV column on the class tables and the number under the FV on a recruit card.',
        'f': ['CFB: FV if on the board, year 1 of the hurdle fit', 'CBB: log(Y1 FV − 20) on consensus rank and its curve'],
        'test': {'t': 'CBB freshman draft-week grade, classes held out · RMSE', 'lo': True, 'unit': '',
                 'rows': [['Y1 FV', y['rmse']['model'], 1], ['consensus rank', y['rmse']['rank'], 0], ['class mean', y['rmse']['null'], 0]],
                 'n': f"{y['n']:,} recruits {y['classes'][0]}-{str(y['classes'][1])[2:]} · t = {y['t']} · {y['wins']} of {y['of']} classes · r {_f3(y['r'])}"},
        'viz': {'kind': 'bars', 't': 'CFB: Y1 FV if on the board, by ESPN tier', 'unit': '',
                'rows': [[x['tier'], x['fvOnAct']] for x in f['tiers']]},
        'top': {'t': f"highest Y1 FV · CBB class of {C['year']}",
                'rows': [[r['name'], r['pos'], r.get('team') or 'uncommitted', r['y1fv'], f"FV {r['fv']:.0f}" if r.get('fv') is not None else '', r.get('logo')] for r in top], 'dec': 1},
        'foot': f"it orders freshman BPM as the rank does (rank correlation {_f3(y['freshman']['bpm']['model'])} both), so it is a scale for the rank",
    }


def stars(h):
    S = h.J('data/cfb_recruit_retarget.json')['stars']
    A = h.J('data/arkstars_hist_research.json')
    R = h.J('data/cfb_recruits.json')
    nm = lambda s: '5-star+' if s > 5 else f'{s:g}-star'
    fw = A['thin']
    tt = fw['tests'][fw['pick']]
    top = sorted(R['class'], key=lambda r: (-(r.get('ark') or 0), -_rfv(r)))[:10]
    return {
        'ab': 'ARK stars', 'stands': 'ARK recruit stars · CFB, CBB',
        'what': 'A recruit star rating cut on what past recruits with the same profile became.',
        'use': 'The stars on the recruit tabs and cards, and the HS grade every college player carries.',
        'f': ['CFB: cuts on the recruit index (expected NFL outcome)', 'CBB: cuts on FV · 5 = 2+ seasons as an NBA starter',
              '4 = reached the NBA · 3 = D-I starter · 2 = played D-I'],
        'test': {'t': f"thin-source correction, fit {fw['fitOn'][0]}-{str(fw['fitOn'][1])[2:]}, forward {fw['forward'][0]}-{str(fw['forward'][1])[2:]}",
                 'tiles': [['t by recruit', f"{tt['t']:.2f}", f"{fw['nForward']:,} recruits"], ['t by school', f"{tt['tSchool']:.2f}", 'clustered']],
                 'n': f"a lone service's grade failed · t = {A['lone']['tSchool']:.2f}"},
        'viz': {'kind': 'bars', 't': 'CFB share drafted by ARK stars, held out', 'unit': '%',
                'rows': [[nm(x['stars']), round(100 * x['drafted'])] for x in S['tiers']]},
        'top': {'t': f"CFB class of {R['next']} · most ARK stars, then FV",
                'rows': [[r['name'], r['pos'], r.get('team') or 'uncommitted', _rfv(r), nm(r['ark']) if r.get('ark') else '', r.get('logo')] for r in top], 'dec': 1},
        'foot': 'a CFB class holds about ' + ', '.join(f"{x['perClass']:.0f} {nm(x['stars'])}" for x in S['tiers'][:4]) + ' recruits',
    }


def plus5(h):
    A = h.J('data/arkstars_research.json')
    c, b = A['cfb'], A['cbb']
    S = h.J('data/cfb_recruit_retarget.json')['stars']
    R = h.J('data/cfb_recruits.json')
    pool = [dict(r, yr=R['next']) for r in R['class']] + [dict(r, yr=f['year']) for f in R['future'] for r in f['list']]
    six = sorted((r for r in pool if (r.get('ark') or 0) > 5), key=lambda r: -_rfv(r))[:10]
    lo = lambda s: (lambda a, z: (float(a) + float(z)) / 2)(*s.split('-'))
    return {
        'ab': '5-star+', 'stands': 'the tier above five stars',
        'what': 'The tier above five stars, for recruits at even odds or better of the top pro outcome.',
        'use': f"About {S['tiers'][0]['perClass']:.0f} CFB and {b['tier']['perClass']:.0f} CBB recruits a class get it, shown as a sixth star.",
        'f': ['CFB: five-star and P(top-64 pick) ≥ 50%', 'P reads the recruit index, log industry rank, rating past 95',
              f"CBB: FV {h.J('data/cbb_recruits.json')['model']['stars']['cuts'][4]}+"],
        'test': {'t': 'CFB top-64 pick rate, top 3 of a class', 'lo': False, 'unit': '',
                 'rows': [['with industry', c['top3']['elite'], 1], ['industry rank', c['top3']['industry'], 0], ['index alone', c['top3']['index'], 0]],
                 'n': f"classes {c['classes'][0]}-{str(c['classes'][1])[2:]} held out · school-clustered t = {c['E1']['t']:.2f} · {c['E1']['won']} classes"},
        'viz': {'kind': 'cal', 't': 'CFB: top-64 chance given vs reached', 'lo': 0, 'hi': 1, 'pct': True,
                'rows': [[x['pred'], x['hit'], x['n']] for x in c['calibration']]},
        'top': {'t': f"5-star+ recruits by FV · CFB classes of {R['next']} on",
                'rows': [[r['name'], f"{r['pos']} {r['yr']}", r.get('team') or 'open', _rfv(r), f"On {round(100 * r['pOn'])}%", r.get('logo')] for r in six], 'dec': 1},
        'foot': f"held out: {round(100 * S['tiers'][0]['top64'])}% went top 64 (plain five-stars {round(100 * S['tiers'][1]['top64'])}%) · CBB {round(100 * b['tier']['hit'])}% became NBA starters ({round(100 * b['plain']['hit'])}%)",
    }


def agecls(h):
    A = h.J('data/recruit_age_research.json')
    b, c = A['cbb'], A['cfb']
    mid = lambda x: x['hi'] if not x['lo'] else x['lo'] if x['hi'] is None or x['hi'] >= 30 else (x['lo'] + x['hi']) / 2
    lab = lambda x: f"under {x['hi']:g}" if not x['lo'] else f"{x['lo']:g}+" if x['hi'] is None or x['hi'] >= 30 else f"{x['lo']:g}-{x['hi']:g}"
    return {
        'ab': 'age', 'stands': 'age for the class · recruits',
        'what': "A recruit's age on Sep 1 of the class year, minus the class median.",
        'use': 'Old for the class is an input to the CBB recruit model, and cards show the age against the class.',
        'f': ['age for the class = age on Sep 1 − class median', f"median {b['median']:.2f} CBB · {c['median']:.2f} CFB"],
        'test': {'t': 'CBB recruit model, classes held out · t', 'lo': False, 'unit': '',
                 'rows': [['old for class', b['old']['t'], 1], ['age added', b['add']['t'], 0], ['age in place', b['swap']['t'], 0], ['young flag', b['young']['t'], 0]],
                 'n': f"gate 2.0 · {b['old']['n']:,} recruits · old for the class won {b['old']['classes']} of {b['old']['of']} classes"},
        'viz': {'kind': 'line', 't': 'pro outcome by age on Sep 1', 'x': 'age on Sep 1', 'y': 'rate, %', 'dots': 1, 'ylo': 0, 'yhi': 50,
                'series': [{'n': 'CBB: NBA', 'pts': [[mid(x), round(100 * x['nba'], 1)] for x in b['bins']]},
                           {'n': 'CFB: top-64 pick', 'pts': [[mid(x), round(100 * x['top64'], 1)] for x in c['bins']]}]},
        'top': {'t': 'CBB reached the NBA, then CFB top-64 pick given an NFL entry, by age',
                'rows': [['CBB ' + lab(x), f"n {x['n']}", f"rank {x['rank']}", round(100 * x['nba'])] for x in b['bins']]
                + [['CFB ' + lab(x), f"n {x['n']}", f"rank {x['rank']}", round(100 * x['top64'])] for x in c['bins']], 'dec': 0, 'unit': '%'},
        'foot': f"rank = the bin's mean recruit rank · CFB draft slot t = {c['pick']['t']:.2f}, short of the gate, so CFB doesn't use it",
    }


def classscore(h):
    A = h.J('data/class_score_research.json')
    c, b = A['cfb'], A['cbb']
    r4 = c['roster4']
    R = h.J('data/cfb_recruits.json')
    T = sorted((t for t in R['teams'] if t.get('classRk')), key=lambda t: t['classRk'])[:10]
    return {
        'ab': 'class score', 'stands': 'recruiting class score · CFB, CBB',
        'what': "A class's commits' FV points over the floor, summed, with top end and depth as its two parts.",
        'use': 'It ranks every school in every class on the class rankings tab and the class GFX.',
        'f': ['CFB class score = Σ (FV − 20)', f"top end = best {c['k']} commits (CBB best {b['k']}) · depth = the rest"],
        'test': {'t': f"CFB: the sum against no class score, {r4['seasons'][0]}-{str(r4['seasons'][1])[2:]}",
                 'tiles': [['t', f"{r4['plain']['t']:.2f}", 'held out, by program'], ['seasons won', f"{r4['plain']['up']} of {r4['nSeasons']}", ''],
                           ['team seasons', f"{r4['n']:,}", 'four classes a roster']]},
        'viz': {'kind': 'bars', 't': 'CFB reweightings against the sum · t', 'unit': '', 'rows': [[k, v['t']] for k, v in r4['forms'].items()]},
        'top': {'t': f"class score · CFB class of {R['next']}",
                'rows': [[t['team'], f"{t['classN']} commits", '', t.get('classFv', t['classXfv']), f"top {t['topEnd']:.0f} · depth {t['depth']:.0f}", t.get('logo')] for t in T], 'dec': 1},
        'foot': f"a top-end point is worth {r4['weights']['top'][0]:.4f} rating SD and a depth point {r4['weights']['depth'][0]:.4f} (difference t = {r4['weights']['t_diff']:.2f})",
    }


def badges(h):
    def cnt(o):
        a = b = 0
        if isinstance(o, dict):
            if isinstance(o.get('pass'), bool) and ('t' in o or 'r' in o):
                a, b = 1, int(o['pass'])
            for v in o.values():
                x, y = cnt(v); a += x; b += y
        elif isinstance(o, list):
            for v in o:
                x, y = cnt(v); a += x; b += y
        return a, b
    rows = []
    for k, n in (('nhl', 'NHL'), ('soccer', 'soccer'), ('cfb', 'CFB'), ('nba', 'NBA'), ('tennis', 'tennis'), ('cbb', 'CBB'), ('nfl', 'NFL'), ('hockey', 'hockey prospects')):
        try:
            a, b = cnt(h.J(f'data/{k}_badge_backtest.json'))
        except (OSError, ValueError):
            continue
        if a:
            rows.append([n, a, b])
    rows.sort(key=lambda r: -r[2])
    return {
        'ab': 'badges', 'stands': 'player trait badges · bronze to platinum',
        'what': 'Trait medals next to the name, each on one stat that is regressed by volume.',
        'use': 'They are display only, so no badge feeds FV or a projection.',
        'f': ['bronze 75th · silver 90th · gold 97th · platinum 99th', 'percentile of the position on the regressed stat'],
        'viz': {'kind': 'bars', 't': 'badges that passed held out, of the badges tested', 'unit': '', 'rows': [[f'{r[0]} · {r[2]} of {r[1]}', r[2]] for r in rows]},
        'foot': 'a badge shows only if it predicts the outcome beyond the value metric · CFB badges build archetypes',
    }


# ------------------------------------------------------------------ history
def alltime(h):
    A = h.J('data/fv_alltime.json')
    c = A['cfb']
    rows = sorted(c['rows'], key=lambda r: -r['fvx'])[:10]
    sl = lambda k: [A[k]['label'], f"{A[k]['check']['slope']:.2f}", f"bias {A[k]['check']['bias']:+.1f} · {A[k]['check']['n']:,} players"]
    return {
        'ab': 'all-time', 'stands': 'all-time FV · best season per player',
        'what': "Each player's grade at his best season on the board, listed by position.",
        'use': 'The all-time FV tab on every prospect page, and the base of draft class strength.',
        'f': ['all-time FV = his highest season grade', 'CFB outcome = NFL AV a season over the class horizon h'],
        'test': {'t': 'held out: slope of outcome on grade given (1 = exact)', 'tiles': [sl('cfb'), sl('cbb'), sl('hockey')],
                 'n': f"soccer {A['soccer']['check']['slope']:.2f} · tennis {A['tennis']['check']['slope']:.2f}"},
        'viz': {'kind': 'cal', 't': 'CFB: FV given vs outcome FV', 'lo': 20, 'hi': 75, 'rows': [[x['given'], x['became'], x['n']] for x in c['check']['bands']]},
        'top': {'t': f"highest CFB grades · {c['seasons'][0]}-{c['seasons'][1]} · {c['players']:,} players",
                'rows': [[r['name'], f"{r['pos']} {r['season']}", r['team'], r['fv']] + ([f"became {r['out']:.0f}"] if r.get('out') else ['']) for r in rows], 'dec': 0},
        'foot': c['outcome'],
    }


def classes(h):
    F = h.J('data/fv_classes.json')
    c = F['cfb']
    ser = [{'n': n, 'pts': [[int(k), v] for k, v in sorted(F[s]['pts'].items(), key=lambda kv: int(kv[0]))]} for s, n in (('cfb', 'CFB'), ('cbb', 'CBB'), ('hockey', 'hockey'))]
    top = sorted(c['classes'], key=lambda x: x['allR'])[:10]
    g = c['gate']
    return {
        'ab': 'class strength', 'stands': 'draft class strength · CFB, CBB, hockey',
        'what': 'A draft class ranked on its draft-day grades, as the FV points over 40 that grades like them became.',
        'use': 'The draft classes view of the all-time FV tab, with what each class became beside it.',
        'f': [f"points(grade) = mean of (outcome − {F['repl']:g})+ at that grade", f"top = best {F['top']} · depth = {F['top'] + 1} to {F['depth']} · overall = both"],
        'test': {'t': 'CFB era check · spread of ranks across eras (H)', 'lo': True, 'unit': '',
                 'rows': [['fit by era', g['adj']['h'], 1], ['pooled fit', g['raw']['h'], 0], ['95% line', g['adj']['line'], 0]],
                 'n': 'Kruskal-Wallis H against era-blind shuffles · under the line passes'},
        'viz': {'kind': 'line', 't': 'points a draft-day grade is worth', 'x': 'draft-day FV', 'y': 'points over 40', 'series': ser, 'dots': 1, 'ylo': 0},
        'top': {'t': f"strongest CFB classes on draft day · {c['years'][0]}-{c['years'][1]}",
                'rows': [[f"{x['y']} · {x['best']} {x['bestFv']}", f"top {x['top']:.0f}", f"depth {x['dep']:.0f}", x['all'], f"became No. {x['oallR']}" if x.get('oallR') else 'no outcome yet'] for x in top], 'dec': 0},
        'foot': f"draft-day overall vs became: r {c['corr']['all']:.2f} CFB ({len(c['mature'])} classes), {F['cbb']['corr']['all']:.2f} CBB, {F['hockey']['corr']['all']:.2f} hockey",
    }


CARDS = [('Outcome ladder', ladder), ('Stretched top', stretch), ('FV range and tier odds', tierodds),
         ('Tier chances (NBA%, NHL%, Top%, Reg%, Star%)', tierchance), ('+ (young for the grade)', plus),
         ('Estimated age (CBB, birth year only)', estage), ('Provisional grade', prov), ('CFB FV model', cfbm), ('CBB FV model', cbbm),
         ('Hockey FV model', hockeym), ('Soccer FV model', soccerm), ('Tennis FV model', tennism), ('CS2 prospect FV', cs2m),
         ('MLB FV (hand-graded)', mlb), ('Recruit FV / xFV', xfv), ('Y1 FV (year 1 FV)', y1fv), ('ARK stars', stars), ('5-star+', plus5),
         ('Age for the class', agecls), ('Class score', classscore), ('Badges (players)', badges), ('All-time FV', alltime),
         ('Draft class strength', classes)]


def cards(h):
    terms = {e['term'] for s in h.J('data/library.json')['sections'] for e in s['entries']}
    out = {}
    for term, fn in CARDS:
        if term not in terms:
            print('  fv.py: no glossary entry yet, skipped:', term)
            continue
        try:
            out[term] = fn(h)
        except Exception as e:   # one missing or reshaped file skips its card, never the run
            print(f'  fv.py: skipped {term}: {type(e).__name__}: {e}')
    return out
