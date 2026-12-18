# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Explainer cards for the Process glossary sections "method" (the testing terms) and "abbr" (the abbreviation groups).
Run by scripts/glossary_gfx.py: cards(h) -> {term: card}. Every number is read from a file at build time; a card whose
file is missing or has changed shape is skipped with a warning, the rest still build."""
import glob, json, math

AUDIT = 'scripts/research/metric_audit_nov24/'
SWEEP = 'scripts/research/sweep_nov19/methods/out/'
OPP = 'scripts/research/oppwx_nov20/'


def pct(v, n=1):
    return f'{100 * v:.{n}f}%'


def wls_slope(pts):
    """slope of y on x weighted by n, pts = [[x, y, n]]"""
    W = sum(p[2] for p in pts)
    mx, my = sum(p[0] * p[2] for p in pts) / W, sum(p[1] * p[2] for p in pts) / W
    return sum(p[2] * (p[0] - mx) * (p[1] - my) for p in pts) / sum(p[2] * (p[0] - mx) ** 2 for p in pts)


# ------------------------------------------------------------------------------------------------ method
def held_out(h):
    a = h.J('data/arklog.json')
    rows = [[sp, v['shipped'] + v['mixed'] + v['failed']] for sp, v in a['by_sport']]
    return {
        'ab': 'Held out', 'stands': 'out-of-sample checks · LOSO · LOCO',
        'what': 'Held out means seasons that were never used to choose terms, with whole players, classes, or birth years kept together.',
        'use': 'Every model and metric test in ARKLOG is scored this way, and only a pass ships.',
        'f': ['held out = seasons never used to choose terms', 'LOSO = leave one season out', 'LOCO = leave one class out'],
        'test': {'t': 'model and metric tests in ARKLOG', 'tiles': [['shipped', f"{a['shipped']}", f"of {a['tests']} tests"],
                                                                    ['part shipped', f"{a['mixed']}", ''], ['failed', f"{a['failed']}", '']],
                 'n': f"since {a['first']}"},
        'viz': {'kind': 'bars', 't': 'tests by sport', 'unit': '', 'rows': sorted(rows, key=lambda r: -r[1])},
    }


def walk_forward(h):
    lab = {'nba': 'NBA', 'nfl': 'NFL', 'cbb': 'CBB', 'cfb': 'CFB', 'nhl': 'NHL', 'soccer': 'Soccer'}
    rows, n, ng = [], 0, []
    for sp in lab:
        d = h.J(f'data/model_monitor/{sp}.json')
        if not str(d.get('expectFrom') or '').startswith('walk-forward') or not d.get('expected') or d.get('model') is None:
            continue
        rows.append([lab[sp], round(d['model'] / d['expected'], 3), 1]); n += d['n']; ng.append([lab[sp], d['n']])
    assert rows
    L = h.J('data/model_ledger.json')['models']
    return {
        'ab': 'Walk-forward', 'stands': 'walk-forward test · game models',
        'what': 'Each game is predicted with a model fit only on the games before it.',
        'use': 'The game models tab compares live loss to the walk-forward expectation for the same month.',
        'f': ['fit on every game before this one, then predict it', 'tuning seasons let terms enter', 'held-out seasons report and can veto'],
        'test': {'t': 'live loss ÷ walk-forward expectation, this season', 'lo': True, 'unit': '', 'rows': sorted(rows, key=lambda r: r[1]),
                 'n': 'under 1 is a lower loss than the same month walked forward'},
        'viz': {'kind': 'bars', 't': 'games scored this season', 'unit': '', 'rows': sorted(ng, key=lambda r: -r[1])},
        'foot': f'{n:,} games this season · held out: ' + ', '.join(f"{k.upper()} {L[k]['split'].split(', held ')[1]}" for k in ('nba', 'nfl', 'cbb')),
    }


def ship_gate(h):
    d = h.J(SWEEP + 'placebo.json'); p = d['pooled']
    ts = [r[3] for k, v in d.items() if k != 'pooled' for r in v['detail']]
    assert len(ts) == p['G_brief']['n']
    nba = h.J(SWEEP + 'placebo_nba_design.json'); rf = h.J(SWEEP + 'replication_forecast.json')
    return {
        'ab': 'Ship gate', 'stands': 'ship gate · placebo-calibrated',
        'what': 'I ran null inputs through the tune and held gate to see how often noise would pass.',
        'use': 'It is the rule a model term has to clear to ship, and the placebo run is the check that the rule is strict enough.',
        'f': [f"{len(d) - 1} sports × {d['nba']['n']} placebo columns", 'rest and form permuted within a day or a season', 'pass = enters on tuning and holds on held out'],
        'test': {'t': 'null columns that passed', 'tiles': [['both gates', f"{p['G_brief']['k']}", f"of {p['G_brief']['n']:,} nulls"],
                                                             ['held t alone', f"{p['heldT2']['k']}", f"of {p['heldT2']['n']:,} nulls"],
                                                             ['NBA design', f"{nba['G_brief']}", f"of {nba['n']} nulls"]],
                 'n': f"95% upper bound {h.d3(100 * p['G_brief']['ci'][1], 2)}% on both gates · held t alone is t ≤ −2"},
        'viz': {'kind': 'dist', 't': f"held-out t of {len(ts):,} placebos", 'bins': h.hist(ts, -3, 3.5, .5), 'mark': -2,
                'marks': [[-2, 'gate'], [round(p['heldT']['mean'], 2), 'mean']]},
        'foot': f"registered {rf['registered']}: {pct(rf['expectedShareSameSign'])} of {len(rf['rows'])} kept terms forecast to keep their sign on 2026-27",
    }


def ledger(h):
    d = h.J('data/model_ledger.json'); c = d['counts']
    ts = [-r['held']['t'] for m in d['models'].values() for r in m['rows'] if (r.get('held') or {}).get('t') is not None]
    return {
        'ab': 'Model ledger', 'stands': 'one rule for every model term',
        'what': 'One shared rule for every model term, where the evidence is the held-out t alone with the term dropped.',
        'use': 'The ledger view on the game models tab shows which terms are kept, on watch, or dropped.',
        'f': ['one Benjamini-Hochberg family over held-out terms', f"keep at q ≤ {h.d3(d['qKeep'], 2)}", f"drop at q > {h.d3(d['qKeep'], 2)} when held-out loss is no worse without it"],
        'test': {'t': f"{len(d['models'])} models", 'tiles': [['keep', f"{c['keep']}", ''], ['watch', f"{c['watch']}", f"{d['noHeld']} no held split"],
                                                              ['drop', f"{c['drop']}", '']], 'n': f"as of {d['asof']} · {d['family']} terms in the family"},
        'viz': {'kind': 'dist', 't': f'held-out t of {len(ts)} terms', 'bins': h.hist(ts, -4, 8, 1), 'mark': 2, 'marks': [[2, 't 2'], [0, '0']]},
        'foot': 'sign flipped, so a positive t means the loss rises when the term is dropped · the end bins hold the rest',
    }


def driver_gate(h):
    hk = h.J('data/hockey_fv_drivers.json')['single']
    snaps = h.J('data/soccer_fv_drivers.json')['snap']; sc = snaps[sorted(snaps)[0]]['cands']
    tn = h.J('data/tennis_prospects_fit.json'); te = {f'{t} {k}': v for t in ('atp', 'wta') for k, v in tn[t]['ev'].items()}
    cb = [r for r in h.J('data/model_ledger.json')['models']['cbb_board']['rows']]
    ts = [v['t'] for v in list(hk.values()) + list(sc.values()) + list(te.values()) if v.get('t') is not None]
    ok = lambda v: v['t'] >= 2 and v['wins'] >= 2 / 3 * v['of']
    return {
        'ab': 'Driver gate', 'stands': 'driver gate · FV models',
        'what': 'An input goes into an FV model only if it cuts held-out error.',
        'use': 'The fv model tabs list the drivers that passed with their out-of-sample evidence.',
        'f': ['hockey, soccer, tennis: t ≥ 2 and two thirds of folds won', 'CBB: deviance rises in 4 of 5 folds without it', 'CFB: within-position r with NFL AV improves'],
        'test': {'t': 'candidate drivers on file', 'tiles': [['hockey', f"{sum(1 for v in hk.values() if v['t'] >= 2)}", f"of {len(hk)} · t ≥ 2"],
                                                             ['soccer', f"{sum(1 for v in sc.values() if v.get('pass'))}", f"of {len(sc)} passed"],
                                                             ['tennis', f"{sum(1 for v in te.values() if ok(v))}", f"of {len(te)} passed"]],
                 'n': f"the CBB ledger keeps {sum(1 for r in cb if r['verdict'] == 'keep')} of {len(cb)} drivers"},
        'viz': {'kind': 'dist', 't': f'held-out t of {len(ts)} candidates', 'bins': h.hist(ts, -3, 5, .5), 'mark': 2, 'marks': [[2, 't 2'], [0, '0']]},
        'foot': 'hockey, soccer, and tennis candidates, each added alone to the kept model',
    }


def scorecard(h):
    fd = h.J('data/fv_dist.json')
    S = [('CFB', fd['cfb']['scorecard']), ('CBB', fd['cbb']['scorecard']), ('Soccer', h.J('data/soccer_prospects_fit.json')['scorecard'])]
    ser = [{'n': n, 'pts': [[b['pred'], b['real']] for b in s['bands'] if b['n'] >= 20]} for n, s in S]
    hi = 5 * math.ceil(max(v for s in ser for p in s['pts'] for v in p) / 5)
    return {
        'ab': 'FV scorecard', 'stands': 'FV given against FV reached',
        'what': 'The scorecard checks each board held out, the FV band a player was given against what he became.',
        'use': 'It sits on each fv model tab, with the predicted 40+, 50+, and 60+ odds against the realized share.',
        'f': ['bands of 5 FV points, held-out rows only', 'mean FV given vs mean FV reached (90% CI)', 'slope 1 = the grades mean what they say'],
        'test': {'t': 'slope of FV reached on FV given', 'tiles': [[n, h.d3(s['summary']['slope'], 2), f"{s['summary']['n']:,} rows"] for n, s in S],
                 'n': 'bias in FV points: ' + ', '.join(f"{n} {s['summary']['bias']:+.2f}" for n, s in S)},
        'viz': {'kind': 'line', 't': 'by FV band', 'x': 'FV given', 'y': 'FV reached', 'series': ser, 'dots': 1, 'xlo': 20, 'xhi': hi, 'ylo': 20, 'yhi': hi},
        'foot': 'bands with 20+ held-out rows',
    }


def coverage(h):
    d = h.J('data/coverage_scorecard.json'); B = d['boards']
    short = {'cbb_fv': 'CBB FV', 'nba_3y': 'NBA 3Y', 'nhl_3y': 'NHL 3Y'}
    use = lambda b: b.get('current') or b['conformal']
    rows = []
    for k, b in B.items():
        gs = use(b)['groups']
        order = sorted(gs, key=lambda g: (0 if g.startswith('<') else 1, float(g.lstrip('<').rstrip('+').split('-')[0])))
        rows += [[f'{short.get(k, k)} {g}', round(100 * gs[g]['cover'], 1), 1 if abs(gs[g]['cover'] - d['level']) <= d['tolerance'] else 0] for g in order]
    return {
        'ab': 'Coverage', 'stands': f"held-out coverage · {pct(d['level'], 0)} ranges",
        'what': 'How often the outcome landed inside the printed 80% range, on seasons scored after the range was set.',
        'use': f"A range would change only if every group of 100+ came within {100 * d['tolerance']:.0f} points, and none did, so no range on the site changed.",
        'f': ['coverage = share of outcomes inside the range', f"target {pct(d['level'], 0)} ± {100 * d['tolerance']:.0f} points in every group"],
        'test': {'t': 'coverage %, all rows', 'tiles': [[short.get(k, k), f"{100 * use(b)['cover']:.1f}", 'printed range' if b.get('current') else 'conformal band'] for k, b in B.items()],
                 'n': f"target {pct(d['level'], 0)} · n " + ', '.join(f"{use(b)['n']:,}" for b in B.values())},
        'viz': {'kind': 'bars', 't': 'coverage by projection group', 'unit': '%', 'rows': rows},
        'foot': f"teal = within {100 * d['tolerance']:.0f} points of {pct(d['level'], 0)}",
    }


def best_metric(h):
    R = lambda sp: h.J(AUDIT + sp + '/results.json')
    nba = h.J('data/nba_xpm_predictive_research.json')['all']
    nfl, cfb, nhl, soc, tn, cs = R('nfl')['metrics'], R('cfb')['player'], R('nhl'), R('soccer'), R('tennis'), R('cs2')['player']
    first = lambda d, pre: next(v for k, v in d.items() if k.startswith(pre))
    desc = [['NBA rARKPM', nba['rARKPM']['describe']], ['NHL WAR', nhl['metrics']['WAR (descriptive)']['describeHeld']],
            ['Soccer ARKSVAR', soc['metrics']['ARKSV/ARKSVAR']['describeHeld']], ['CFB ARKV', cfb['xv']['describe7']['oos']],
            ['NFL ARKV', nfl['xv']['describe']['heldR2']], ['CS2 ARKRWA', cs['ARKRWA rating']['describeHeld']], ['Tennis ARKPA', tn['metrics']['ppa']['describe_held']['r2']]]
    pred = [['NBA pARKPM', nba['pARKPM']['predict']], ['Soccer p/90', first(soc['candidates'], 'P4')['after']['predictTeam']],
            ['NHL pWAR', first(nhl['candidates'], 'P3')['test']['predictTeam'][1]], ['NFL AV', nfl['av']['predict']['teamR2']],
            ['CFB cWAR', cfb['cwar']['predict7']['team']], ['CS2 ARKRWA', cs['ARKRWA rating']['predictTeamMonth']],
            ['Tennis ARK', first(tn['candidates'], 'P1')['cand_r2']]]
    return {
        'ab': 'Predict | describe', 'stands': 'the lead metric of each sport, by test',
        'what': "Each sport's metrics scored on one test, held out, with no 2026-27 outcomes.",
        'use': 'Descriptive tabs on every ARKBOARD lead with the describe pick, and predictive tabs lead with the predict pick.',
        'f': ['describe = season value × season minutes, on that season', 'predict = season n value × season n+1 minutes, on n+1', 'tennis and CS2 use held-out matches and maps'],
        'test': {'t': 'describe pick · same-season R², held out', 'lo': False, 'unit': '', 'rows': [[a, round(b, 3), 1] for a, b in desc],
                 'n': 'CS2 is the held-out rating, the pick in sample is season ARKRWA'},
        'viz': {'kind': 'bars', 't': 'predict pick · next-season R²', 'unit': '', 'rows': [[a, round(b, 3)] for a, b in pred]},
        'foot': 'teams for the team sports, matches for tennis, next month for CS2 · none of the public metrics scored leads',
    }


def opp_adj(h):
    nb = h.J(OPP + 'nba_lineups_results.json'); K = h.const('scripts/nba_lineups.py', 'OPP_K')
    key = f'opp K{K}'
    rows = []
    for k, lab in (('5', 'fives'), ('3', 'trios'), ('2', 'pairs')):
        s = nb[k]['held']['split']
        rows += [[lab, round(s[key]['r'], 2)], [lab + ', raw', round(s['raw']['r'], 2), 0]]
    oo = nb['onoff']['held']; ok = sorted(k for k in oo if k.startswith('opp'))[0]
    rows += [['on-off', round(oo[ok]['r'], 2)], ['on-off, raw', round(oo['raw']['r'], 2), 0]]
    so = h.J(OPP + 'soccer_results.json'); SK = h.const('scripts/soccer_players.py', 'OPP_K')
    sk = f'opp+home K{SK}'
    srow = []
    for k, lab in (('onf', 'xG for'), ('ona', 'xG against'), ('bup', 'buildup')):
        s = so[k]['held']['split900']
        srow += [[lab, round(s[sk]['r'], 3), 1], [lab + ', raw', round(s['raw']['r'], 3), 0]]
    return {
        'ab': 'Opp adj', 'stands': 'opponent adjustment · rates',
        'what': "A game's rate minus what that opponent allowed in its other games, shrunk.",
        'use': 'It is kept only where the odd and even game split-half r of a season rises and the first part of a season predicts the rest no worse.',
        'f': ['adjusted = value − exposure × D[opponent]', "D = opponent's allowed rate in its other games − league's", 'D shrunk toward 0 by n / (n + K)'],
        'test': {'t': 'soccer GAR inputs · split-half r, held seasons', 'lo': False, 'unit': '', 'rows': srow, 'n': f'K {SK:,} player-minutes · 900+ minutes'},
        'viz': {'kind': 'bars', 't': f'NBA lineups · odd / even r, held · K {K}', 'unit': '', 'rows': rows},
        'foot': 'failed: NHL goalie GSAx, NHL lines, pairs and on-ice xG, NBA box value, and weather',
    }


def rule_monitor(h):
    d = h.J('data/rule_monitor.json'); c = d['pre']['cusum']
    R = sorted((r for r in d['rules'] if r['n'] > 0), key=lambda r: -r['n'])[:8]
    assert R
    short = lambda r: r['label'].replace(' (', ' · ').rstrip(')')
    return {
        'ab': 'CUSUM', 'stands': 'cumulative sum · rule monitor',
        'what': 'A live switch that stops a losing pick rule until it is refit.',
        'use': f"A rule is judged after {d['pre']['minN']}+ picks, by game day, on the picks backtest and the game models tab.",
        'f': [f"S = max(0, S − clvRet / sd − {h.d3(c['k'], 2)})", f"stop at S = {c['h']:g}", f"or the log likelihood ratio CUSUM at ln {round(math.exp(c['hL'])):g}"],
        'test': {'t': 'pick rules today', 'tiles': [['on', f"{sum(1 for r in d['rules'] if r['status'] == 'on')}", f"of {len(d['rules'])} rules"],
                                                    ['stopped', f"{len(d['stopped'])}", ''], ['flagged', f"{len(d['flags'])}", f"z past {d['pre']['zFlag']:g}"]],
                 'n': f"as of {d['asof'][:10]}"},
        'viz': {'kind': 'bars', 't': f"CUSUM peak · stops at {c['h']:g}", 'unit': '', 'rows': [[short(r), round(r['check'].get('cusumMax') or 0, 2)] for r in R]},
        'foot': f"the {len(R)} rules with the most picks · the last-{d['pre']['window']} clustered t is shown but does not stop a rule",
    }


def sprt(h):
    d = h.J('data/rule_monitor.json'); p = d['pre']['drift']; dr = d['drift']
    R = sorted((r for r in d['rules'] if r['n'] > 0 and (r.get('drift') or {}).get('llr') is not None), key=lambda r: -r['n'])[:8]
    assert R
    short = lambda r: r['label'].replace(' (', ' · ').rstrip(')')
    b = math.log(p['A'])
    return {
        'ab': 'SPRT', 'stands': 'sequential probability ratio test',
        'what': "A sequential test of each rule's live close value against its backtest.",
        'use': f"A rule pauses at {p['B']}:1 for no edge and is confirmed at {p['A']}:1 for the edge.",
        'f': [f"H1 = backtest edge × {h.d3(d['pre']['timing'], 1)} timing · H0 = 0", 'game days deflated by within-slate correlation', f"pause at LLR ≤ −{b:.2f} · confirm at ≥ +{b:.2f}"],
        'test': {'t': 'rules under the test today', 'tiles': [['watching', f"{len(dr['watching'])}", ''], ['confirmed', f"{len(dr['confirmed'])}", f"{p['A']}:1 for the edge"],
                                                              ['paused', f"{len(dr['paused'])}", f"{p['B']}:1 for no edge"]], 'n': f"registered {p['registered']}"},
        'viz': {'kind': 'bars', 't': f'log likelihood ratio · bounds ±{b:.2f}', 'unit': '', 'rows': [[short(r), round(r['drift']['llr'], 2)] for r in R]},
        'foot': f'the {len(R)} rules with the most picks · below zero leans to no edge',
    }


# ------------------------------------------------------------------------------------------------ abbreviations
def group_counts(h):
    T = h.J('data/terms.json')
    n = {g: sum(1 for v in T['terms'].values() if v.get('a') == g) for g in T['groups']}
    return T, n


def abbr_card(h, g, ab, stat, viz, top, foot=None):
    T, n = group_counts(h); G = T['groups'][g]
    sp = ' and '.join(G['sports']) if G.get('sports') else 'every sport'
    c = {
        'ab': ab, 'stands': f'table abbreviations · {sp}',
        'what': G['short'],
        'use': 'Hover or tap a label on any table and it shows what it stands for with one line on what it is.',
        'f': ['label: what it stands for, then what it is', f'the chart is {stat}'],
        'test': {'t': 'labels in the hover dictionary', 'tiles': [['this group', f'{n[g]}', ''], ['all groups', f'{sum(n.values())}', f'{len(n)} groups'],
                                                                 ['own entry', f"{sum(1 for v in T['terms'].values() if v.get('g'))}", 'metrics']],
                 'n': 'own entry = a metric with its own glossary entry, in no group'},
        'viz': viz, 'top': top,
    }
    if foot:
        c['foot'] = foot
    return c


def abbr_gen(h):
    T, n = group_counts(h)
    lab = {'gen': 'every sport', 'fb': 'football', 'bk': 'basketball', 'hk': 'hockey', 'sc': 'soccer', 'tn': 'tennis', 'cs': 'Counter-Strike'}
    terms = T['terms']
    return {
        'ab': 'ABBR', 'stands': 'table abbreviations · every sport',
        'what': T['groups']['gen']['short'],
        'use': 'Hover or tap a label on any table and it shows what it stands for with one line on what it is.',
        'f': ['label: what it stands for, then what it is', 'a metric with its own glossary entry links there instead'],
        'test': {'t': 'labels in the hover dictionary', 'tiles': [['labels', f'{len(terms)}', ''], ['in a group', f'{sum(n.values())}', f'{len(n)} groups'],
                                                                 ['own entry', f"{sum(1 for v in terms.values() if v.get('g'))}", 'metrics']],
                 'n': f"own entry = a metric with its own glossary entry · {len(T.get('alias') or {})} other spellings"},
        'viz': {'kind': 'bars', 't': 'labels by group', 'unit': '', 'rows': [[lab.get(g, g), n[g], 1 if g == 'gen' else 0] for g in sorted(n, key=lambda g: -n[g])]},
    }


def abbr_fb(h):
    d = h.J('data/nfl_qb.json'); R = [r for r in d['rows'] if r.get('cpoe') is not None and (r.get('db') or 0) >= 100]
    return abbr_card(h, 'fb', 'Football', 'CPOE, completion % over expected', {'kind': 'dist', 't': f"CPOE · NFL QBs 100+ dropbacks · {d['season']}", 'bins': h.hist([r['cpoe'] for r in R], -10, 10, 2), 'mark': 0, 'marks': [[0, 'expected']]},
                     {'t': f"highest CPOE · {d['season']} through week {d['week']}", 'rows': [[r['n'], f"{r['db']} DB", r['t'], r['cpoe']] for r in sorted(R, key=lambda r: -r['cpoe'])[:10]], 'dec': 1, 'sign': True})


def abbr_bk(h):
    s = h.J('static/data/gleague-past.json')['seasons'][0]
    R = [p for p in s['players'] if p.get('ts') is not None and (p.get('min') or 0) >= 500]
    lab = f"{s['season'] - 1}-{str(s['season'])[2:]}"
    return abbr_card(h, 'bk', 'Basketball', 'TS%, true shooting', {'kind': 'dist', 't': f'TS% · G League 500+ min · {lab}', 'bins': h.hist([p['ts'] for p in R], 40, 72, 4), 'mark': round(sorted(p['ts'] for p in R)[len(R) // 2]), 'marks': [[round(sorted(p['ts'] for p in R)[len(R) // 2]), 'median']]},
                     {'t': f'highest TS% · G League {lab}', 'rows': [[p['n'], f"{p['min']} min", p['tm'], p['ts']] for p in sorted(R, key=lambda p: -p['ts'])[:10]], 'dec': 1})


def abbr_hk(h):
    d = h.seasons('static/data/nhl-war/20*.json')[-1]
    R = [dict(p, p60=60 * p['pts'] / p['toi']) for p in d['players'] if p.get('grp') == 'F' and (p.get('toi') or 0) >= 500 and p.get('pts') is not None]
    med = sorted(p['p60'] for p in R)[len(R) // 2]
    return abbr_card(h, 'hk', 'Hockey', 'P/60, points per 60 minutes', {'kind': 'dist', 't': f"P/60 · forwards 500+ min · {d['label']}", 'bins': h.hist([p['p60'] for p in R], 0, 5, .5), 'mark': round(med * 2) / 2, 'marks': [[round(med, 2), 'median']]},
                     {'t': f"highest P/60 · {d['label']}", 'rows': [[p['n'], f"{p['pts']} PTS", p['tm'], p['p60'], None, f"/img/nhl/{p['tm'].lower()}.png"] for p in sorted(R, key=lambda p: -p['p60'])[:10]], 'dec': 2})


def abbr_sc(h):
    d = h.seasons('static/data/soccer-war/20*.json')[-1]
    R = [dict(p, x90=90 * ((p.get('npxg') or 0) + (p.get('xa') or 0)) / p['min']) for p in d['players'] if (p.get('min') or 0) >= 900 and p.get('pos') != 'GK' and p.get('npxg') is not None]
    med = sorted(p['x90'] for p in R)[len(R) // 2]
    L = h.J('data/soccer_logos.json'); crest, esp = L['tm'], L['espn']
    logo = lambda tm: f"/img/soccer/{esp[tm]}.png" if tm in esp else f"/img/soccer/tm/{crest[tm]}.png" if tm in crest else None
    return abbr_card(h, 'sc', 'Soccer', 'npxG + xA per 90', {'kind': 'dist', 't': f"npxG + xA /90 · 900+ min · {d['label']}", 'bins': h.hist([p['x90'] for p in R], 0, 1.2, .1), 'mark': round(med, 1), 'marks': [[round(med, 2), 'median']]},
                     {'t': f"highest npxG + xA /90 · {d['label']}", 'rows': [[p['n'], f"{p['min']:,} min", p['team'], p['x90'], None, logo(p['team'])] for p in sorted(R, key=lambda p: -p['x90'])[:10]], 'dec': 2})


def abbr_tn(h):
    d = h.J('data/tennis.json')
    R = [dict(p, tour=t.upper()) for t in ('atp', 'wta') for p in d['tours'][t]['players'] if p.get('spw') is not None and (p.get('sm') or 0) >= 20]
    A = sorted((p for p in R if p['tour'] == 'ATP'), key=lambda p: -p['spw'])
    med = sorted(p['spw'] for p in R)[len(R) // 2]
    return abbr_card(h, 'tn', 'Tennis', 'SPW, serve points won', {'kind': 'dist', 't': 'SPW · ATP and WTA · 20+ matches with stats', 'bins': h.hist([p['spw'] for p in R], 48, 76, 2), 'mark': round(med / 2) * 2, 'marks': [[round(med, 1), 'median']]},
                     {'t': f"highest SPW · ATP · {d['asof'][:10]}", 'rows': [[p['n'], f"rank {p['rank']}" if p.get('rank') else '', p.get('nat', '').upper(), p['spw']] for p in A[:10]], 'dec': 1, 'unit': '%'})


def abbr_cs(h):
    d = h.J('data/cs2_players.json'); R = [p for p in d['board'] if p.get('adr') is not None]
    med = sorted(p['adr'] for p in R)[len(R) // 2]
    return abbr_card(h, 'cs', 'Counter-Strike', 'ADR, average damage per round', {'kind': 'dist', 't': f'ADR · {len(R)} players on the board', 'bins': h.hist([p['adr'] for p in R], 55, 100, 5), 'mark': round(med / 5) * 5, 'marks': [[round(med, 1), 'median']]},
                     {'t': f"highest ADR · tier-1 teams · maps since {d['first'][:4]}", 'rows': [[p['n'], f"{p['maps']} maps", p['tm'], p['adr'], None, f"/img/cs2/{p['tk']}.png" if p.get('logo') else None]
                                                                                     for p in sorted((p for p in R if p.get('tier') == 1), key=lambda p: -p['adr'])[:10]], 'dec': 1})


CARDS = {
    'Held out / LOSO / LOCO': held_out, 'Walk-forward test': walk_forward, 'Ship gate, placebo-calibrated': ship_gate, 'Model ledger': ledger,
    'Driver gate (FV)': driver_gate, 'FV scorecard': scorecard, 'Held-out coverage (80% ranges)': coverage,
    'Most predictive and most descriptive metric (by sport)': best_metric, 'Opponent adjustment (player and lineup rates)': opp_adj,
    'Rule monitor (CUSUM)': rule_monitor, 'Rule drift test (SPRT)': sprt,
    'Table abbreviations': abbr_gen, 'Football abbreviations': abbr_fb, 'Basketball abbreviations': abbr_bk, 'Hockey abbreviations': abbr_hk,
    'Soccer abbreviations': abbr_sc, 'Tennis abbreviations': abbr_tn, 'Counter-Strike abbreviations': abbr_cs,
}


def cards(h):
    out = {}
    for term, fn in CARDS.items():
        try:
            out[term] = fn(h)
        except Exception as e:   # a missing or reshaped file skips that card, the rest still build
            print(f'  method_abbr: skipped "{term}": {type(e).__name__}: {e}')
    return out
