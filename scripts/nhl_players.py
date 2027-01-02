#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NHL player value for the NHL ARKBOARD: ARKHPM (goals per 60 over an average player) and WAR (wins over replacement),
every skater and goalie since 2008-09, from MoneyPuck's season summaries.

    python3 scripts/nhl_players.py --fit     # fit pWAR's weights to team results out of sample, WAR's levels (numpy)
    python3 scripts/nhl_players.py --nested  # past seasons' ARKHPM on weights known at the time (--fit runs it too)
    python3 scripts/nhl_players.py --calibrate   # pWAR on WAR's scale again from each file's raw pw0 (data/nhl_pwar_cal.json)
    python3 scripts/nhl_players.py --names   # only the league's spelling of every name in the season files (nothing else moves)
    python3 scripts/nhl_players.py           # write static/data/nhl-war/<season>.json and data/nhl_war.json

Skater components, each in goals per 60 of the player's ice time, centred on the league:
    evf, eva   5-on-5 on-ice expected goals for and against a 60, relative to his team with him off the ice, scaled by
               his 5-on-5 share of his ice time (eva signed so positive = fewer allowed)
    g, ixg     goals and individual expected goals a 60 (finishing is the gap between the two)
    a1, a2     primary and secondary assists a 60
    pp, pk     power-play on-ice xG for and penalty-kill on-ice xG against, each against the league's rate, scaled by
               his share of ice time in that state
    pen        penalties drawn minus taken a 60
Two values a season:
WAR (descriptive, what happened): goals over replacement at goal value, / goals a win. Skaters: evf and eva at 1 (a
    player's own on-ice xG effect against his teammates'), power-play / penalty-kill on-ice xG split among the 5 or 4
    skaters, finishing (goals - xG) at 1, penalties drawn - taken at the league's net power-play goals a penalty, and an
    even share a minute of the team's xG for and against not credited to anyone. Goalies: GSAx at 1. It adds up to each
    team's goal differential the same season (R2 .991, slope .99 over 554 team-seasons; .975 before Nov 3 2026, when a
    traded player's whole season sat on his last team: MoneyPuck's summary is one row a player under his last team, so
    every season is now split over his teams by stats-API game-log ice time). Replacement: the descriptive
    rate of the players outside each team's top 13 forwards / 7 defencemen / 2 goalies by ice time, pooled over seasons.
pWAR (projected, what it is worth going forward): ARKHPM = the weighted components over this season and the two before
    (Marcel weights, tuned), shrunk by ice time toward a learned target (newcomers and short histories sit below
    average, not at it), centred on the average skater / goalie. The weights are fit so that the seasons before predict
    each team's goal differential a game (players weighted by their share of the team's ice time), every season held
    out in turn (ridge, the penalty, shrink and Marcel weights chosen by the same held-out error). Oct 25 2026: R2 .23 ->
    .38 over 524 team-seasons, paired t 4.95, 15 of 17 seasons (nested tuning: t 4.6, 14/17). Age curve, a usage-tier
    target and a rookie prior from draft slot + NHLe all failed (t -.2, .1, 1.8). Nov 2 2026, goalies' small HPMs
    (one penalty on raw columns; the Marcel-shrunk goalie columns have little spread): standardized ridge re-tuned
    (R2 .384 -> .376, t -1.1, 8/17), goalie columns unpenalized or at .01-.1 of the penalty, KG 100-800 h (R2
    .378-.385, best t .4) all fail; freed goalie weights over-predict held out (goalie-part slope .4-.8 vs 1.1-1.4
    shipped), so past GSAx moves next season's team GD little and the shrink is earned.
    Nov 3 2026 (scripts/nhl_war_research_nov03.py): the tuning saw the held-out season (fully nested R2 .365 vs .384
    reported, t -3.9, 0/17); and crediting a mover's season to his last team leaked within-season results into the
    fit (the gap to the split predicts the split's residual, slope 1.13). With the split the fit picks 1/.5/.25,
    K 5 h, KG 200 h, lam 1, a1 + ixg: R2 .371, fully nested .347. Separate K for on-ice vs individual components
    (nested t -.83, 5/17) and goalie GSAx per expected goal faced (next-season GSAx t -.77; team GD t -1.15) fail.
    Nov 24 2026 (scripts/research/metric_audit_nov24/nhl): pWAR's evf, eva and ixg come from MoneyPuck's flurry +
    score + venue adjusted xG (WAR keeps raw xG, which adds up to goals): next-season team R2 .384 -> .387 on fixed
    weights (t 2.88, Holm p .006, 13/17 pairs); refit LOSO .373 -> .376 (t -2.82, 15/17), walk forward t -3.59, 14/15.
    pWAR = (ARKHPM - replacement) x TOI / 60 / goals a win, replacement as above on ARKHPM; goals a win from team points
    against goal differential.
    Nov 28 2026 (scripts/research/nhl_pwar_nov28/test.py): that raw pWAR (pw0) was fit to team goal differential, not to
    WAR, and sat off WAR's scale: goalies at about a quarter of their next-season WAR a 60 (.012 vs .048), defencemen
    high (.035 vs .023). calibrate() puts it on next season's WAR a 60, leaving each season out: F and D on pw0 + the
    last three seasons' WAR a 60 (1/.7/.5, 1,600 min at the group mean) + age, age^2 (t -13.9 and -10.0 against the raw
    pWAR, 16/16 seasons, time split t -10.1 and -8.2), G on pw0 alone (t -9.9; adding WAR a 60 t -1.9, a retest). It
    stays a count over his TOI this season, the same minutes as WAR.
    Dec 17 2026 (scripts/research/arkmetrics_dec17/nhl/): forwards add their relative on-ice shot attempt rates and
    defencemen MoneyPuck's game score to that calibration (calibrate()). Against next season's WAR a 60 the board's
    pWAR reads r .592 for skaters, Marcel WAR .542 and game score .530, and on next season's teams R2 .407 against
    .402 for the raw ARKHPM and .364 for Marcel WAR, so one number leads at both levels. Goalies stay on the raw form:
    four goalie terms (a long window, danger, the team in net, strength state) all missed the gate (t -1.9 to -1.1).
3Y (p3, display only): projected WAR over the next three seasons, proj3() with data/nhl_proj_fit.json
    (scripts/nhl_proj_research.py: pWAR + the percentile tab's Marcel WAR + age by F / D / G + TOI82, coefficients per
    share of the season; held out by season RMSE 2.455 vs 2.617 for pWAR + Marcel, t -14.2, 14/14 seasons, skaters).
"""
import csv
import datetime as dt
import json
import math
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nhl_data as D
import nhl_badges

ROOT = os.path.dirname(HERE)
MPD = os.path.join(D.CACHE, 'mp')
FIT = os.path.join(ROOT, 'data', 'nhl_war_fit.json')
IDX = os.path.join(ROOT, 'data', 'nhl_war.json')
OUTD = os.path.join(ROOT, 'static', 'data', 'nhl-war')
FIRST, COMPS = 2009, ['evf', 'eva', 'g', 'ixg', 'a1', 'a2', 'pp', 'pk', 'pen']
XCOMPS = ['cf', 'ca', 'gs']      # read by the pWAR calibration only (c_cf, c_ca, c_gs), never by ARKHPM's team fit


def mp_file(kind, S, fresh=False):
    """MoneyPuck's regular-season summary for season S (file year S - 1)"""
    fn = os.path.join(MPD, f'{kind}_{S - 1}.csv')
    if fresh or not os.path.exists(fn) or (S >= D.current_season() and (dt.datetime.now().timestamp() - os.path.getmtime(fn)) > 6 * 3600):
        b = D.get(f'{D.MP}/seasonSummary/{S - 1}/regular/{kind}.csv', raw=True)
        if b:
            os.makedirs(MPD, exist_ok=True)
            open(fn, 'wb').write(b)
    if not os.path.exists(fn):
        return []
    return list(csv.DictReader(open(fn)))


def bios():
    fn = os.path.join(MPD, 'allPlayersLookup.csv')
    if not os.path.exists(fn) or dt.datetime.now().timestamp() - os.path.getmtime(fn) > 7 * 86400:
        b = D.get(f'{D.MP}/playerBios/allPlayersLookup.csv', raw=True)
        if b:
            os.makedirs(MPD, exist_ok=True)
            open(fn, 'wb').write(b)
    out = {}
    for r in csv.DictReader(open(fn)):
        out[r['playerId']] = r
    fill_births(out)
    return out


BIRTHS = os.path.join(D.CACHE, 'births.json')


def fill_births(bio, cap=150):
    """MoneyPuck's lookup leaves birthDate blank for some players (Alex Vlasic, Matt Roy, Mason Marchment, rookies
    such as Ilya Nabokov; 110 of 3,456 on Dec 15 2026), so their age went missing on the board and in the age terms.
    The league's player page fills the blank; dates found are cached (a birth date never changes), at most cap new
    calls a run, and a failed call leaves the row as it was."""
    try:
        got = D.load(BIRTHS)
    except (OSError, ValueError):
        got = {}
    new = 0
    for pid, r in bio.items():
        if r.get('birthDate'):
            continue
        if pid not in got and new < cap:
            new += 1
            j = D.get(f'https://api-web.nhle.com/v1/player/{pid}/landing', tries=2) or {}
            if j.get('birthDate'):
                got[pid] = j['birthDate']
        if got.get(pid):
            r['birthDate'] = got[pid]
    if new:
        D.save(BIRTHS, got)


def f(r, k):
    try:
        return float(r.get(k) or 0)
    except ValueError:
        return 0.0


ADJ = 'flurryScoreVenueAdjustedxGoals'                # pWAR's xG inputs (HPM_IN); WAR keeps raw xG
HPM_IN = {'evf': 'evf_a', 'eva': 'eva_a', 'ixg': 'ixg_a'}


def skaters(S):
    """one row a skater-season: ice time, team, position, raw component rates (per 60, uncentred); evf_a, eva_a, ixg_a
    = the same from MoneyPuck's flurry + score + venue adjusted xG (off-ice scaled by the team's 5-on-5 adjusted / raw
    ratio), which pWAR reads (HPM_IN)"""
    by = defaultdict(dict)
    for r in mp_file('skaters', S):
        by[r['playerId']][r['situation']] = r
    t5 = {D.team(r['team']): r for r in mp_file('teams', S) if r['situation'] == '5on5'}
    full = D.player_names(S)     # the league's spelling for the names MoneyPuck strips of non-ASCII letters
    out = []
    for pid, s in by.items():
        al, e5, pp, pk = s.get('all'), s.get('5on5'), s.get('5on4'), s.get('4on5')
        if not al:
            continue
        toi = f(al, 'icetime')
        if toi < 60:
            continue
        h = toi / 3600
        row = {'id': pid, 'n': D.repair_name(al['name'], full.get(str(pid))), 'tm': D.team(al['team']), 'pos': 'D' if al['position'] == 'D' else 'F',
               'p': al['position'], 'gp': int(f(al, 'games_played')), 'toi': toi,
               'g': f(al, 'I_F_goals') / h, 'ixg': f(al, 'I_F_xGoals') / h, 'a1': f(al, 'I_F_primaryAssists') / h,
               'a2': f(al, 'I_F_secondaryAssists') / h, 'pen': (f(al, 'penaltiesDrawn') - f(al, 'penalties')) / h,
               'pts': f(al, 'I_F_points'), 'goals': f(al, 'I_F_goals'),
               'fin': (f(al, 'I_F_goals') - f(al, 'I_F_xGoals')) / h, 'ixg_a': f(al, 'I_F_' + ADJ) / h,
               'gs': f(al, 'gameScore') / h}
        if e5 and f(e5, 'icetime') > 0 and f(e5, 'timeOnBench') > 0:
            i5, b5 = f(e5, 'icetime') / 3600, f(e5, 'timeOnBench') / 3600
            sh = f(e5, 'icetime') / toi
            row['evf'] = (f(e5, 'OnIce_F_xGoals') / i5 - f(e5, 'OffIce_F_xGoals') / b5) * sh
            row['eva'] = -(f(e5, 'OnIce_A_xGoals') / i5 - f(e5, 'OffIce_A_xGoals') / b5) * sh
            T = t5.get(D.team(e5['team']), {})
            rf = f(T, ADJ + 'For') / f(T, 'xGoalsFor') if f(T, 'xGoalsFor') else 1.0
            ra = f(T, ADJ + 'Against') / f(T, 'xGoalsAgainst') if f(T, 'xGoalsAgainst') else 1.0
            row['evf_a'] = (f(e5, 'OnIce_F_' + ADJ) / i5 - f(e5, 'OffIce_F_xGoals') * rf / b5) * sh
            row['eva_a'] = -(f(e5, 'OnIce_A_' + ADJ) / i5 - f(e5, 'OffIce_A_xGoals') * ra / b5) * sh
            # the same construction on shot attempts (cf, ca): pWAR's calibration reads them (XCOMPS, Dec 17 2026)
            row['cf'] = (f(e5, 'OnIce_F_shotAttempts') / i5 - f(e5, 'OffIce_F_shotAttempts') / b5) * sh
            row['ca'] = -(f(e5, 'OnIce_A_shotAttempts') / i5 - f(e5, 'OffIce_A_shotAttempts') / b5) * sh
        else:
            row['evf'] = row['eva'] = row['evf_a'] = row['eva_a'] = row['cf'] = row['ca'] = 0.0
        row['_pp'] = (f(pp, 'OnIce_F_xGoals'), f(pp, 'icetime')) if pp else (0, 0)
        row['_pk'] = (f(pk, 'OnIce_A_xGoals'), f(pk, 'icetime')) if pk else (0, 0)
        out.append(row)
    if not out:
        return out
    # power play and penalty kill against the league's rate in that state
    ppx = sum(r['_pp'][0] for r in out); ppt = sum(r['_pp'][1] for r in out)
    pkx = sum(r['_pk'][0] for r in out); pkt = sum(r['_pk'][1] for r in out)
    lpp, lpk = ppx / ppt * 3600 if ppt else 0, pkx / pkt * 3600 if pkt else 0
    for r in out:
        x, t = r.pop('_pp'); r['pp'] = (x / t * 3600 - lpp) * t / r['toi'] if t > 0 else 0.0
        x, t = r.pop('_pk'); r['pk'] = -(x / t * 3600 - lpk) * t / r['toi'] if t > 0 else 0.0
    # centre the individual rates on the league (ice-time weighted)
    tt = sum(r['toi'] for r in out)
    for k in ('g', 'ixg', 'ixg_a', 'a1', 'a2', 'pen'):
        m = sum(r[k] * r['toi'] for r in out) / tt
        for r in out:
            r[k] -= m
    # MoneyPuck's game score a 60, centred on forwards and on defencemen apart (ice-time weighted)
    for g in 'FD':
        grp = [r for r in out if r['pos'] == g]
        tt = sum(r['toi'] for r in grp)
        m = sum(r['gs'] * r['toi'] for r in grp) / tt if tt else 0.0
        for r in grp:
            r['gs'] -= m
    return out


def goalies(S):
    out, full = [], D.player_names(S)
    for r in mp_file('goalies', S):
        if r['situation'] != 'all':
            continue
        toi = f(r, 'icetime')
        if toi < 60:
            continue
        out.append({'id': r['playerId'], 'n': D.repair_name(r['name'], full.get(str(r['playerId']))), 'tm': D.team(r['team']), 'pos': 'G', 'p': 'G',
                    'gp': int(f(r, 'games_played')), 'toi': toi, 'xga': f(r, 'xGoals'), 'ga': f(r, 'goals'),
                    'gsax60': (f(r, 'xGoals') - f(r, 'goals')) / (toi / 3600)})
    return out


def teams(S):
    """MoneyPuck team totals, all situations: expected goals for and against, games"""
    out = {}
    for r in mp_file('teams', S):
        if r['situation'] == 'all':
            out[D.team(r['team'])] = {'xgf': f(r, 'xGoalsFor'), 'xga': f(r, 'xGoalsAgainst'), 'gp': f(r, 'games_played')}
    return out


def pen_value(S):
    """net power-play goals (5-on-4 for minus against) a penalty taken, league-wide"""
    net = sum(f(r, 'goalsFor') - f(r, 'goalsAgainst') for r in mp_file('teams', S) if r['situation'] == '5on4')
    pens = sum(f(r, 'penalties') for r in mp_file('skaters', S) if r['situation'] == 'all')
    return net / pens if pens else None


def describe(S, sk, gk, pv):
    """descriptive goals a 60 over an average player, at goal value (adds to each team's goal differential):
    skaters: 5-on-5 on-ice xG for and against relative to teammates (evf, eva, at 1), power-play and penalty-kill
    on-ice xG split among the 5 or 4 skaters, finishing (goals - xG, at 1), penalties drawn - taken at the league's net
    power-play goals a penalty, and an even share a minute of the team's xG for and against not credited to anyone;
    goalies: GSAx a 60, at 1. Sets r['dr'] (the rate), r['do'], r['dd'] (offense, defense parts)"""
    tm = teams(S)
    H = sum(r['toi'] for r in sk) / 3600
    lf = sum(r['fin'] * r['toi'] for r in sk) / 3600 / H if H else 0.0
    L = sum(t['xgf'] for t in tm.values()) / max(1, sum(t['gp'] for t in tm.values()))
    for r in sk:
        r['do'] = r['evf'] + r['pp'] / 5 + r['pen'] * pv + r['fin'] - lf
        r['dd'] = r['eva'] + r['pk'] / 4
    by = defaultdict(list)
    for r in sk:
        by[r['tm']].append(r)
    for t, rs in by.items():
        T = tm.get(t)
        h = sum(r['toi'] for r in rs) / 3600
        if not T or not h:
            continue
        ot = (T['xgf'] - L * T['gp'] - sum(r['toi'] / 3600 * (r['do'] - r['fin'] + lf) for r in rs)) / h
        dt_ = (L * T['gp'] - T['xga'] - sum(r['toi'] / 3600 * r['dd'] for r in rs)) / h
        for r in rs:
            r['do'] += ot
            r['dd'] += dt_
    G = sum(r['toi'] for r in gk) / 3600
    lg = sum(r['gsax60'] * r['toi'] for r in gk) / 3600 / G if G else 0.0
    for r in sk:
        r['dr'] = r['do'] + r['dd']
    for r in gk:
        r['do'], r['dd'] = 0.0, r['gsax60'] - lg
        r['dr'] = r['dd']


def team_split(S):
    """{player id: {team: ice time s}} for skaters and for goalies from the stats-API regular-season game logs.
    MoneyPuck's season summary is one row a player under his last team; this spreads a mover's season over his teams"""
    out = []
    for kind in ('skater', 'goalie'):
        sp = defaultdict(lambda: defaultdict(float))
        try:
            for row in D._logs(kind, S, 2, False):
                sp[str(row[1])][row[3]] += float(row[5] or 0)
        except Exception as e:
            print('team split skipped:', kind, S, e)
        out.append(sp)
    return out


def pieces(r, sp):
    """(team, ice time) parts of a season row, by game-log ice time when he played for 2+ teams"""
    s = sp.get(r['id'])
    tot = sum(s.values()) if s else 0
    if not s or len(s) < 2 or tot <= 0:
        return [(r['tm'], r['toi'])]
    return [(t, r['toi'] * v / tot) for t, v in s.items() if v > 0]


def describe_split(S, sk, gk, pv, split=None):
    """describe() with each mover's season on the teams he played for (each part takes that team's leftover xG
    share), then his rates back as the ice-time weighted mean of the parts"""
    ss, gs = split if split is not None else team_split(S)
    a = [dict(r, tm=t, toi=s, _r=r) for r in sk for t, s in pieces(r, ss)]
    g = [dict(r, tm=t, toi=s, _r=r) for r in gk for t, s in pieces(r, gs)]
    describe(S, a, g, pv)
    acc = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    for x in a + g:
        v = acc[id(x['_r'])]
        v[0] += x['toi']; v[1] += x['do'] * x['toi']; v[2] += x['dd'] * x['toi']; v[3] += x['dr'] * x['toi']
    for r in sk + gk:
        t, o, d_, dr = acc[id(r)]
        r['do'], r['dd'], r['dr'] = o / t, d_ / t, dr / t
    return a + g


def depth_rest(rows, pos, top):
    """the players outside each team's top `top` at a position by ice time"""
    by = defaultdict(list)
    for r in rows:
        if r['pos'] == pos:
            by[(r.get('S'), r['tm'])].append(r)
    return [r for k in by for r in sorted(by[k], key=lambda r: -r['toi'])[top:]]


def fit_desc():
    """descriptive WAR: the league's net power-play goals a penalty by season, replacement levels (pooled over every
    season) and how well the descriptive values add up to each team's goal differential the same season"""
    import numpy as np
    seasons = list(range(FIRST, D.current_season()))
    pv, rows, ys, ps = {}, [], [], []
    for S in seasons:
        sk, gk, res = skaters(S), goalies(S), team_results(S)
        pv[S] = round(pen_value(S), 4)
        parts = describe_split(S, sk, gk, pv[S])
        tot = defaultdict(float)
        for r in sk + gk:
            r['S'] = S
        for x in parts:
            tot[x['tm']] += x['dr'] * x['toi'] / 3600
        for t, (gd, ppg, gp) in res.items():
            if t in tot:
                ys.append(gd); ps.append(tot[t] / gp)
        rows += sk + gk
    ys, ps = np.array(ys), np.array(ps)
    r2 = 1 - float(((ys - ps) ** 2).sum() / ((ys - ys.mean()) ** 2).sum())
    slope = float(np.polyfit(ps, ys, 1)[0])
    repl = {}
    for pos, top in (('F', 13), ('D', 7), ('G', 2)):
        rest = depth_rest(rows, pos, top)
        repl[pos] = round(sum(r['dr'] * r['toi'] for r in rest) / sum(r['toi'] for r in rest), 4)
    out = {'penValue': pv, 'repl': repl, 'r2Same': round(r2, 3), 'slope': round(slope, 3), 'teamSeasons': len(ys)}
    print('desc', out, flush=True)
    return out


def team_results(S):
    """team goal differential a game and points a game, regular season (NHL stats API game list)"""
    gd, gp, pts = defaultdict(float), defaultdict(int), defaultdict(float)
    for g in D.games(S):
        if g['type'] != 2 or not g['final']:
            continue
        h, a, hs, as_ = g['h'], g['a'], g['hs'], g['as']
        ot = (g['per'] or 3) > 3
        so = (g['per'] or 3) >= 5
        # a shootout winner is credited a goal in the final score; take it out of the differential
        if so:
            if hs > as_:
                hs -= 1
            else:
                as_ -= 1
        gd[h] += hs - as_; gd[a] += as_ - hs; gp[h] += 1; gp[a] += 1
        w, l = (g['h'], g['a']) if g['hs'] > g['as'] else (g['a'], g['h'])
        pts[w] += 2
        if ot:
            pts[l] += 1
    return {t: (gd[t] / gp[t], pts[t] / gp[t], gp[t]) for t in gp}


def shrink(rate, toi, k, prior=0.0):
    """per-60 rate shrunk toward prior with k seconds of pseudo ice time"""
    return (rate * toi + prior * k) / (toi + k)


WTS = [(1,), (1, .5, .25), (1, .7, .5), (1, .8, .6)]          # Marcel weights: last season, the one before, ...
PRIORS = ['pl', 'pD', 'gpl']                                     # the shrink target: level, defence, goalies


def marcel(hist, k, keys):
    """weighted per-60 rates over the seasons in hist [(weight, row or None)], shrunk toward 0 with k seconds of
    pseudo ice time; and the shrink share k / (weighted ice time + k), which carries the learned shrink target.
    evf, eva and ixg read the adjusted-xG columns (HPM_IN, Nov 24 2026)"""
    hist = [(w, p) for w, p in hist if p]
    wt = sum(w * p['toi'] for w, p in hist)
    col = lambda p, c: p[HPM_IN[c]] if c in HPM_IN and HPM_IN[c] in p else p[c]
    return {c: sum(w * p['toi'] * col(p, c) for w, p in hist) / (wt + k) for c in keys}, k / (wt + k)


def history(pid, idx, S, wts):
    """a player's rows in the seasons before S, most recent first, with their Marcel weights"""
    return [(w, idx.get(S - 1 - j, {}).get(pid)) for j, w in enumerate(wts)]


def fit_data():
    """every season's skater and goalie rows (and by id), team results, and each mover's ice time by team"""
    seasons = list(range(FIRST - 1, D.current_season()))
    sk = {S: skaters(S) for S in seasons}
    gk = {S: goalies(S) for S in seasons}
    six = {S: {r['id']: r for r in sk[S]} for S in seasons}
    gix = {S: {r['id']: r for r in gk[S]} for S in seasons}
    res = {S: team_results(S) for S in seasons}
    spl = {S: team_split(S) for S in range(FIRST + 1, D.current_season())}   # movers' ice time by team
    return {'seasons': seasons, 'sk': sk, 'gk': gk, 'six': six, 'gix': gix, 'res': res, 'spl': spl}


FIT_NAMES = COMPS + ['gsax', 'pl', 'pD', 'gpl']      # the design's columns: components, goalies, the shrink target


def team_design(fd, K, KG, wts, norm=True, prior=True):
    """team-season rows: sum over this season's players of (ice time this season) x (projected rates from the
    seasons before: Marcel-weighted, shrunk toward a learned target by the shrink share), per game. norm: ice time
    as a share of the team's (5 skaters, 1 goalie a game), so time short-handed, in overtime or with the goalie
    pulled (trailing teams) doesn't leak this season's result into the inputs"""
    import numpy as np
    sk, gk, six, gix, res, spl = (fd[k] for k in ('sk', 'gk', 'six', 'gix', 'res', 'spl'))
    names = FIT_NAMES
    X, y, keys = [], [], []
    for S in range(FIRST + 1, D.current_season()):
        ss, gs = spl[S]
        sp = [(r, pieces(r, ss)) for r in sk[S]]
        gp_ = [(r, pieces(r, gs)) for r in gk[S]]
        tt, tg = defaultdict(float), defaultdict(float)
        for r, pc in sp:
            for t, s in pc:
                tt[t] += s
        for r, pc in gp_:
            for t, s in pc:
                tg[t] += s
        agg = defaultdict(lambda: np.zeros(len(names)))
        for r, pc in sp:
            m, sh = marcel(history(r['id'], six, S, wts), K, COMPS)
            v = np.array([m[c] for c in COMPS] + [0.0] + ([sh, sh * (r['pos'] == 'D'), 0.0] if prior else [0.0] * 3))
            for t, s in pc:
                if t in res[S]:
                    agg[t] += v * (s / tt[t] * 5 * res[S][t][2] if norm else s / 3600)
        for r, pc in gp_:
            m, sh = marcel(history(r['id'], gix, S, wts), KG, ['gsax60'])
            for t, s in pc:
                if t not in res[S]:
                    continue
                h = s / tg[t] * res[S][t][2] if norm else s / 3600
                agg[t][len(COMPS)] += m['gsax60'] * h
                if prior:
                    agg[t][-1] += sh * h
        for t, v in sorted(agg.items()):
            gdpg, ppg, gp = res[S][t]
            X.append(v / gp); y.append(gdpg); keys.append((S, t))
    return np.array(X), np.array(y), keys


def ridge_w(X, y, cols, lam):
    """ridge weights on the kept columns (the intercept unpenalized)"""
    import numpy as np
    A = np.column_stack([X[:, cols], np.ones(len(y))])
    R = lam * np.eye(A.shape[1]); R[-1, -1] = 0
    return np.linalg.solve(A.T @ A + R, A.T @ y)[:-1]


NESTED = os.path.join(HERE, 'data', 'nhl_hpm_nested.json.gz')
NEST_FROM = 2015


def nested(fd=None):
    """each past season's ARKHPM as it stood when the season ended: the kept inputs' weights refit on the team-seasons
    up to it (never later ones; the first seasons share the weights known after NEST_FROM), the Marcel settings and
    the kept inputs as stored. The game model's history prices lineups from these (scripts/nhl_games.py _war_file),
    so a past game's lineup value never reads weights fit on later seasons; the season files stay on the stored fit"""
    import numpy as np
    fitd = json.load(open(FIT))
    fd = fd or fit_data()
    X, y, keys = team_design(fd, fitd['K'], fitd['KG'], tuple(fitd['wts']))
    S_ = np.array([k[0] for k in keys])
    kept = list(fitd['w'])
    cols = [FIT_NAMES.index(c) for c in kept]
    bio = bios()
    out = {}
    for Y in range(FIRST, D.current_season()):
        m = S_ <= max(Y, NEST_FROM)
        w = {c: float(v) for c, v in zip(kept, ridge_w(X[m], y[m], cols, fitd['lam']))}
        rows, repl = season_table(Y, dict(fitd, w=w), bio)
        out[str(Y)] = {'w': {c: round(v, 4) for c, v in w.items()}, 'repl': {k: round(v, 3) for k, v in repl.items()},
                       'p': {r['id']: [r['grp'], r['age'], r['gp'], r['toi'], r['hpm'], r['go'], r['gd']]
                             for r in rows if r['grp'] != 'G'}}
        print(Y, out[str(Y)]['w'], flush=True)
    D.save(NESTED, out)
    print('wrote', NESTED)


def fit():
    import numpy as np
    fd = fit_data()
    seasons, res = fd['seasons'], fd['res']
    names = FIT_NAMES
    print('seasons', len(seasons), flush=True)

    def design(K, KG, wts, norm=True, prior=True):
        return team_design(fd, K, KG, wts, norm, prior)

    def loso_of(X, y, S_, cols, lam):
        pred = np.zeros(len(y))
        for s in sorted(set(S_)):
            tr, te = S_ != s, S_ == s
            A = np.column_stack([X[tr][:, cols], np.ones(tr.sum())])
            R = lam * np.eye(A.shape[1]); R[-1, -1] = 0
            b = np.linalg.solve(A.T @ A + R, A.T @ y[tr])
            pred[te] = np.column_stack([X[te][:, cols], np.ones(te.sum())]) @ b
        return pred

    allc = list(range(len(names)))
    best = None
    for wts in WTS:
        for K in (3600 * 5, 3600 * 10, 3600 * 20, 3600 * 40):
            for KG in (3600 * 50, 3600 * 100, 3600 * 200, 3600 * 400, 3600 * 800):
                X, y, keys = design(K, KG, wts)
                S_ = np.array([k[0] for k in keys])
                for lam in (0.3, 1.0, 3.0, 10.0):
                    mse = float(((loso_of(X, y, S_, allc, lam) - y) ** 2).mean())
                    if best is None or mse < best[0]:
                        best = (mse, K, KG, wts, lam)
    mse, K, KG, wts, lam = best
    X, y, keys = design(K, KG, wts)
    S_ = np.array([k[0] for k in keys])
    base = float(((y - y.mean()) ** 2).mean())
    loso = lambda cols: loso_of(X, y, S_, cols, lam)
    full = loso(allc)
    e_full = (full - y) ** 2
    ev = {}
    for j, nm in enumerate(names):
        p = loso([c for c in allc if c != j])
        d = (p - y) ** 2 - e_full
        t = float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d))))
        ev[nm] = {'dMse': round(float(d.mean()), 5), 't': round(t, 2)}
        print(nm, ev[nm], flush=True)
    # forward selection from the core (on-ice xG both ways, goalies, the shrink target): add the component that lowers
    # held-out error most while its paired t is 1.5 or more; drop-one alone would throw out both of a correlated pair
    keep = [names.index(c) for c in ('evf', 'eva', 'gsax', 'pl', 'pD', 'gpl')]
    steps = []
    while True:
        cur = (loso(keep) - y) ** 2
        cand = []
        for j in allc:
            if j in keep:
                continue
            d = (loso(keep + [j]) - y) ** 2 - cur
            t = float(-d.mean() / (d.std(ddof=1) / math.sqrt(len(d))))
            cand.append((t, j, float(d.mean())))
        if not cand:
            break
        t, j, dm = max(cand)
        if t < 1.5:
            break
        keep.append(j); steps.append({'add': names[j], 't': round(t, 2), 'dMse': round(dm, 5)})
        print('add', names[j], round(t, 2), flush=True)
    A = np.column_stack([X[:, keep], np.ones(len(y))])
    R = lam * np.eye(A.shape[1]); R[-1, -1] = 0
    b = np.linalg.solve(A.T @ A + R, A.T @ y)
    w = {names[j]: round(float(bj), 4) for j, bj in zip(keep, b[:-1])}
    pk = loso(keep)
    r2 = 1 - float(((pk - y) ** 2).mean()) / base
    # the gate: against the Oct 24 projection (last season only, shrunk to league average, raw ice time), paired by
    # team-season and by season
    Xo, _, _ = design(18000, 36000, (1,), norm=False, prior=False)
    po = loso_of(Xo, y, S_, [names.index(c) for c in ('evf', 'eva', 'gsax', 'a1', 'pk', 'ixg')], 10.0)
    d = (po - y) ** 2 - (pk - y) ** 2
    won = sum(1 for s in set(S_) if d[S_ == s].sum() > 0)
    gate = {'r2Old': round(1 - float(((po - y) ** 2).mean()) / base, 3), 't': round(float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))), 2),
            'seasonsWon': won, 'seasons': len(set(S_))}
    print('gate', gate, flush=True)
    # baselines for the page: last season's points alone, on-ice xG alone
    pts_only = loso([names.index('g'), names.index('a1'), names.index('a2')])
    xg_only = loso([names.index('evf'), names.index('eva')])
    # goals a win: team points a game against goal differential a game
    gd = np.array([res[k[0]][k[1]][0] for k in keys]); ppg = np.array([res[k[0]][k[1]][1] for k in keys])
    slope = float(np.polyfit(gd, ppg, 1)[0])            # points a game per goal a game
    gpw = 2 / slope                                     # a win = 2 points
    out = {'updated': dt.date.today().isoformat(), 'K': K, 'KG': KG, 'wts': list(wts), 'lam': lam, 'w': w, 'evidence': ev,
           'steps': steps, 'teamSeasons': len(y), 'r2': round(r2, 3), 'gate': gate,
           'r2Points': round(1 - float(((pts_only - y) ** 2).mean()) / base, 3),
           'r2OnIceXg': round(1 - float(((xg_only - y) ** 2).mean()) / base, 3), 'goalsPerWin': round(gpw, 2),
           'desc': fit_desc()}
    print(out, flush=True)
    json.dump(out, open(FIT, 'w'), indent=1)
    nested(fd)


def rate(r, hist, fitd):
    """ARKHPM, projected goals a 60 over an average player (before centring): the Marcel rates of this season and the
    ones before, weighted, plus the shrink target's share; offense and defense parts of the components"""
    w = fitd['w']
    if r['pos'] == 'G':
        m, sh = marcel(hist, fitd['KG'], ['gsax60'])
        return m['gsax60'] * w.get('gsax', 1.0) + w.get('gpl', 0) * sh, 0.0, 0.0
    m, sh = marcel(hist, fitd['K'], COMPS)
    o = sum(w.get(c, 0) * m[c] for c in ('evf', 'g', 'ixg', 'a1', 'a2', 'pp', 'pen'))
    d = sum(w.get(c, 0) * m[c] for c in ('eva', 'pk'))
    return o + d + (w.get('pl', 0) + w.get('pD', 0) * (r['pos'] == 'D')) * sh, o, d


def season_table(S, fitd, bio):
    sk, gk = skaters(S), goalies(S)
    rows = sk + gk
    wts = fitd.get('wts', [1])
    six = {S - j: {r['id']: r for r in (sk if j == 0 else skaters(S - j))} for j in range(len(wts))}
    gix = {S - j: {r['id']: r for r in (gk if j == 0 else goalies(S - j))} for j in range(len(wts))}
    for r in rows:
        r['hpm'], r['o'], r['d'] = rate(r, history(r['id'], gix if r['pos'] == 'G' else six, S + 1, wts), fitd)
    # centre ARKHPM on the average skater / goalie, ice-time weighted
    for grp in (sk, gk):
        tt = sum(r['toi'] for r in grp)
        m = sum(r['hpm'] * r['toi'] for r in grp) / tt if tt else 0.0
        for r in grp:
            r['hpm'] -= m
    de = fitd['desc']
    pv = de['penValue'].get(str(S)) or de['penValue'][max(de['penValue'], key=int)]
    describe_split(S, sk, gk, pv)
    # pWAR's replacement (repl, ARKHPM): skaters outside each team's top 13 forwards / 7 defencemen by ice time; goalies
    # outside the top 2. WAR's replacement: the same players' descriptive rate, pooled over every season
    repl = {}
    for pos, top in (('F', 13), ('D', 7), ('G', 2)):
        rest = depth_rest(rows, pos, top)
        tt = sum(r['toi'] for r in rest)
        repl[pos] = sum(r['hpm'] * r['toi'] for r in rest) / tt if tt else 0.0
    gpw = fitd['goalsPerWin']
    out = []
    for r in rows:
        b = bio.get(r['id'], {})
        age = ax = None
        if b.get('birthDate'):
            try:
                bd = dt.date.fromisoformat(b['birthDate'][:10])
                ref = dt.date(S - 1, 9, 15)
                age = ref.year - bd.year - ((ref.month, ref.day) < (bd.month, bd.day))
                ax = round((ref - bd).days / 365.25, 2)      # exact, display only ('age' stays whole for the models)
            except ValueError:
                pass
        h = r['toi'] / 3600
        war = (r['dr'] - de['repl'][r['pos']]) * h / gpw
        pwar = (r['hpm'] - repl[r['pos']]) * h / gpw
        out.append({'id': r['id'], 'n': r['n'], 'tm': r['tm'], 'pos': r['p'], 'grp': r['pos'], 'age': age, 'ax': ax, 'gp': r['gp'],
                    'toi': round(r['toi'] / 60), 'war': round(war, 2), 'gar': round((r['dr'] - de['repl'][r['pos']]) * h, 1),
                    'go': round(r['do'] * h, 1), 'gd': round(r['dd'] * h, 1),
                    'pwar': round(pwar, 2), 'hpm': round(r['hpm'], 3), 'o': round(r['o'], 3), 'd': round(r['d'], 3),
                    'pts': int(r.get('pts', 0)) if r['pos'] != 'G' else None,
                    'g': int(r.get('goals', 0)) if r['pos'] != 'G' else None,
                    'gsax': round(r['xga'] - r['ga'], 1) if r['pos'] == 'G' else None})
    out.sort(key=lambda r: -r['war'])
    return out, repl


PROJ = os.path.join(ROOT, 'data', 'nhl_proj_fit.json')
PCAL = os.path.join(ROOT, 'data', 'nhl_pwar_cal.json')


_MC = {}


def mc_index(S):
    """{skater id: (Marcel components, shrink share)} over S, S-1, S-2 at the ARKHPM's shrink and weights, the same numbers
    rate() reads (MoneyPuck files, cached)"""
    if S not in _MC:
        fitd = json.load(open(FIT))
        wts = fitd.get('wts', [1])
        six = {S - j: {r['id']: r for r in skaters(S - j)} for j in range(len(wts))}
        _MC[S] = {i: marcel(history(i, six, S + 1, wts), fitd['K'], COMPS + XCOMPS) for i in six[S]}
    return _MC[S]


def calibrate(S, rows):
    """pWAR on WAR's scale (Nov 28 2026, scripts/research/nhl_pwar_nov28/test.py -> data/nhl_pwar_cal.json): the raw
    (ARKHPM - replacement) rate was fit to team goal differential, so it sat off WAR's scale (goalies at a quarter of their
    next-season WAR, defencemen high). pWAR a 60 = c . [1, pw, pm, A, A^2] (F, D) or c . [1, pw] (G), pw = the raw rate,
    pm = WAR a 60 over S, S-1, S-2 (1/.7/.5) with 1,600 minutes at the group mean, A = age - 27; x TOI / 60, so it sits on
    the same minutes as WAR. The raw value stays as pw0 for the models fit on it (3Y, xAAV, badges, prospects, awards).
    Round 2 (Nov 28 2026, scripts/research/pwar_nov28/nhl.py): a group with 'cols' reads those terms instead: forwards
    every ARKHPM component's Marcel rate as its own term (c_evf ... c_pen, sh = the shrink share) in place of pw (t -5.30,
    time split -3.13, 14/16 seasons), defencemen the Marcel WAR at 3,200 minutes ('K', t -2.14, split -2.13).
    Dec 17 2026 (scripts/research/arkmetrics_dec17/nhl/score.py, prereg.md first): forwards add the Marcel 5-on-5 on-ice
    shot attempt rates for and against, relative to the team with him off the ice (c_cf, c_ca; t -5.96, time split
    -5.12, 14/16 seasons), defencemen MoneyPuck's game score a 60 (c_gs; t -3.15, split -2.69, 13/16); XCOMPS, the
    same Marcel weights and shrink as the ARKHPM parts. Next-season team R2 on held-out coefficients .388 to .407 (t 3.11)."""
    try:
        cf = json.load(open(PCAL))
    except (OSError, ValueError):
        return
    past = []
    for j in (1, 2):
        try:
            past.append({p['id']: p for p in json.load(open(os.path.join(OUTD, f'{S - j}.json')))['players']})
        except (OSError, ValueError):
            past.append({})
    mw = cf['mw']
    mc = None
    for r in rows:
        r['pw0'] = r['pwar']
        g = cf['groups'].get(r['grp'])
        if not g or not r['toi']:
            continue
        K = g.get('K', cf['K'])
        pw = r['pwar'] / r['toi'] * 60
        num, den = mw[0] * r['war'], mw[0] * r['toi']
        for w, ix in zip(mw[1:], past):
            q = ix.get(r['id'])
            if q:
                num += w * q['war']; den += w * q['toi']
        pm = (num + K * cf['mu'][r['grp']]) / (den + K) * 60
        A = (r['age'] if r['age'] is not None else cf['A0']) - cf['A0']
        if g.get('cols'):
            v = {'pw': pw, 'pm': pm, 'A': A, 'A2': A * A}
            if any(c.startswith('c_') or c == 'sh' for c in g['cols']):
                if mc is None:
                    mc = mc_index(S)
                m, sh = mc.get(r['id'], ({}, 1.0))
                v.update({'c_' + c: m.get(c, 0.0) for c in COMPS + XCOMPS}); v['sh'] = sh
            x = [1.0] + [v[c] for c in g['cols']]
        else:
            x = [1.0, pw] if g['form'] == 'cal' else [1.0, pw, pm] if g['form'] == 'both' else [1.0, pw, pm, A, A * A]
        r['pwar'] = round(sum(a * b for a, b in zip(g['c'], x)) * r['toi'] / 60, 2)
PM_K, PM_W = 1600.0, (1.0, 0.7, 0.5)             # the percentile tab's Marcel WAR a minute (scripts/player_pctl.py)


EXITF = os.path.join(ROOT, 'data', 'nhl_exit_fit.json')


def _lg(m, x):
    return 1 / (1 + math.exp(-sum(b * (v - u) / d for b, v, u, d in zip(m['b'], x, m['mu'], m['sd']))))


def exit_at(ef, part, f):
    """the exit hurdle's coefficients at season share f (scripts/research/sweep_nov19/methods/hurdle_nhl_grid.py), None when
    the part's hurdle was not kept; 'il' (the chance he plays in season S+3) is None when its calibration check failed"""
    P = (ef or {}).get(part)
    if not P or not P.get('kept'):
        return None
    g = P['grid']
    a, b, w = g[-1], g[-1], 0.0
    for u, v in zip(g, g[1:]):
        if f <= v['f']:
            a, b, w = u, v, (f - u['f']) / (v['f'] - u['f'])
            break
    mix = lambda p, q: [x + (y - x) * w for x, y in zip(p, q)]  # noqa: E731
    lm = lambda k: {j: mix(a[k][j], b[k][j]) for j in ('mu', 'sd', 'b')}  # noqa: E731
    return {'cc': mix(a['cc'], b['cc']), 'stay': lm('stay'), 'il': lm('il') if P.get('il') else None}


def proj3(S, rows, repl, gs, L):
    """p3: projected WAR over the next three seasons (82-game pace), data/nhl_proj_fit.json (scripts/nhl_proj_research.py):
    c . [1, pw, pm, age terms by group, pw x (age - 27), ARKHPM - replacement, ln(1 + TOI82 / 100)], pw = pWAR at an 82-game
    pace, pm = Marcel WAR a minute (S, S-1, S-2 at 1/.7/.5, 1,600 minutes toward the group mean) x TOI82, TOI82 = TOI x
    82 / his club's games (gs); coefficients at the club's share of the season, linear between the grid's shares.
    Jan 2 2027 (scripts/research/hockey_jan02/, prereg.md first): skaters' stay chances and line are fit on the games each
    had really played by that point, with his minutes a season over the two seasons before, a flag for none, and his Marcel
    WAR a minute x those minutes ('hist' in the fit file): a regular hurt in October was read as a fringe player. Held
    2018-23 squared error 8.14 to 7.61 (t -4.07), in-league log loss .441 to .422 (t -5.08); goalies kept the form before"""
    try:
        pf = json.load(open(PROJ))
    except (OSError, ValueError):
        return
    try:
        ef = json.load(open(EXITF))
    except (OSError, ValueError):
        ef = None
    past = []
    for j in (1, 2):
        try:
            past.append({p['id']: p for p in json.load(open(os.path.join(OUTD, f'{S - j}.json')))['players']})
        except (OSError, ValueError):
            past.append({})
    for r in rows:
        part = pf['goalies' if r['grp'] == 'G' else 'skaters']
        g = part['grid']
        gS = gs.get(r['tm']) or max(gs.values())
        f = min(1.0, gS / L)
        ff = min(max(f, g[0]['f']), 1.0)
        c = g[-1]['c']
        for a, b in zip(g, g[1:]):
            if ff <= b['f']:
                w = (ff - a['f']) / (b['f'] - a['f'])
                c = [u + (v - u) * w for u, v in zip(a['c'], b['c'])]
                break
        if r['age'] is None or r['toi'] < 100 * f:
            r['p3'] = None
            continue
        toi82 = r['toi'] * 82 / gS
        num, den, back = PM_W[0] * r['war'], PM_W[0] * r['toi'], 0.0
        for j, (w, ix) in enumerate(zip(PM_W[1:], past), 1):
            q = ix.get(r['id'])
            if q:
                num += w * q['war']; den += w * q['toi']; back += q['toi'] * 82 / D.season_len(S - j)
        pm = (num + PM_K * pf['mu'][r['grp']]) / (den + PM_K) * toi82
        pw = r.get('pw0', r['pwar']) * 82 / gS          # fit on the raw pWAR (before the Nov 28 calibration)
        A = r['age'] - pf['A0']
        x = [1.0, pw, pm]
        for grp in part['grps']:
            m = float(r['grp'] == grp)
            x += [m * A, m * A * A] + ([m] if grp != part['grps'][0] else [])
        x += [pw * A, r['hpm'] - repl[r['grp']], math.log1p(toi82 / 100)]
        ex = exit_at(ef, 'goalies' if r['grp'] == 'G' else 'skaters', ff)
        if ex:
            # the exit hurdle (data/nhl_exit_fit.json): the chance he plays in the next three seasons x the form refit on those who did
            hz = [1.0, pw, A, A * A, math.log1p(toi82 / 100), min(1.0, (r.get('gp') or 0) / gS) if gS else 0.0]
            if ef['goalies' if r['grp'] == 'G' else 'skaters'].get('hist'):
                hh = [math.log1p(back / 200), float(back == 0)]
                hz += hh; x += hh + [pm / toi82 * back / 2]
            r['p3'] = round(_lg(ex['stay'], hz) * sum(a * b for a, b in zip(ex['cc'], x)), 1)
            if ex['il'] is not None:
                r['il'] = round(100 * _lg(ex['il'], hz))
            continue
        r['p3'] = round(sum(a * b for a, b in zip(c, x)), 1)


def club_games(S, rows):
    """{club: regular-season games so far}: MoneyPuck's team game log, never under the most one of its players has. Clubs are
    up to six games apart in January, and the league's most (the file's 'games') had stood in for all of them"""
    n, log, L = {}, {}, D.season_len(S)
    for r in rows:
        n[r['tm']] = max(n.get(r['tm'], 0), r['gp'] or 0)
    try:
        for gid, by in D.moneypuck_teams().items():
            if gid // 10000 == (S - 1) * 100 + 2:
                for t in by:
                    log[t] = log.get(t, 0) + 1
    except (OSError, ValueError, KeyError) as e:
        print('club games: the team log did not load, the most games one of its players has stands in:', repr(e), file=sys.stderr)
    return {t: min(L, max(k, log.get(t, 0))) for t, k in n.items()}


def build(seasons=None):
    fitd = json.load(open(FIT))
    bio = bios()
    cur = D.current_season()
    seasons = seasons or list(range(FIRST, cur + 1))
    os.makedirs(OUTD, exist_ok=True)
    try:
        idx = json.load(open(IDX))
    except (OSError, ValueError):
        idx = {'seasons': []}
    have = {s['season']: s for s in idx.get('seasons', [])}
    for S in seasons:
        rows, repl = season_table(S, fitd, bio)
        if not rows:
            continue
        asof = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
        L = D.season_len(S)                                      # 84 from 2026-27, 82 before
        gmax = min(L, max(r['gp'] for r in rows))               # traded players can pass a full season (83-85 at 82)
        tg = club_games(S, rows) if S == cur else {}             # only the season in progress is partial
        proj3(S, rows, repl, tg or {'': L}, L)
        calibrate(S, rows)
        # predictive badges (scripts/nhl_badges.py; tested against next season's WAR in scripts/nhl_badge_backtest.py)
        nhl_badges.assign(S, rows, gmax)
        if S == cur:
            try:   # today's club from RotoWire's transaction news (Nov 5 2026)
                import rotowire_moves
                rotowire_moves.retag('nhl', rows, club='tm', label='war')
            except ImportError:
                pass
        try:   # headshots: ESPN ids by NHL id (scripts/faces.py); the board writes without them
            import faces
            faces.nhl_attach(rows, fresh=S == cur)   # the old seasons reuse the map
        except Exception as e:
            print('faces skipped:', e)
        json.dump({'season': S, 'label': f'{S - 1}-{S % 100:02d}', 'asof': asof, 'n': len(rows), 'games': gmax, **({'tg': tg} if tg else {}),
                   'repl': {k: round(v, 3) for k, v in repl.items()}, 'replWar': fitd['desc']['repl'], 'players': rows},
                  open(os.path.join(OUTD, f'{S}.json'), 'w'), separators=(',', ':'))
        have[S] = {'season': S, 'label': f'{S - 1}-{S % 100:02d}', 'n': len(rows), 'games': gmax, 'asof': asof}
        print(S, len(rows), 'top', rows[0]['n'], rows[0]['war'], flush=True)
    idx = {'current': max(have), 'seasons': sorted(have.values(), key=lambda s: -s['season']), 'w': fitd['w'],
           'goalsPerWin': fitd['goalsPerWin'], 'r2': fitd['r2'], 'r2Points': fitd['r2Points'], 'r2OnIceXg': fitd['r2OnIceXg'],
           'teamSeasons': fitd['teamSeasons'], 'r2Same': fitd['desc']['r2Same'], 'repl': fitd['desc']['repl']}
    json.dump(idx, open(IDX, 'w'), indent=1)


def recalibrate():
    """rewrite every season file's pWAR from its raw pw0 and data/nhl_pwar_cal.json, no download (after a refit of the
    calibration)"""
    for fn in sorted(os.listdir(OUTD)):
        if not fn.endswith('.json'):
            continue
        S, path = int(fn[:-5]), os.path.join(OUTD, fn)
        d = json.load(open(path))
        for r in d['players']:
            if 'pw0' in r:
                r['pwar'] = r['pw0']
        calibrate(S, d['players'])
        json.dump(d, open(path, 'w'), separators=(',', ':'))
        print(S, 'pWAR calibrated', flush=True)


def respell():
    """the league's spelling back into the season files already written (repair_name: MoneyPuck strips accents), without a
    rebuild: a finished season's file is never written again, so one built while the names did not load keeps them"""
    for fn in sorted(os.listdir(OUTD)):
        if not fn.endswith('.json'):
            continue
        S, path = int(fn[:-5]), os.path.join(OUTD, fn)
        d, full = json.load(open(path)), D.player_names(S)
        n = 0
        for r in d['players']:
            new = D.repair_name(r['n'], full.get(str(r['id'])))
            n += new != r['n']
            r['n'] = new
        if n:
            json.dump(d, open(path, 'w'), separators=(',', ':'))
        print(S, len(full), 'league names,', n, 'respelled', flush=True)


def final_rebuild(cur=None, idx=None):
    """[the season just finished] when its file was last written while it was still the current season (asof before
    Aug 1 of its end year, nhl_data.current_season's rollover), else []: --current rebuilds it once after the rollover,
    so its last weeks are in it; the rebuild's own asof stops it from running again"""
    cur = cur or D.current_season()
    if idx is None:
        try:
            idx = json.load(open(IDX))
        except (OSError, ValueError):
            return []
    S = cur - 1
    row = next((s for s in idx.get('seasons', []) if s.get('season') == S), None)
    if row is None or (row.get('asof') or '')[:10] >= f'{S}-08-01':
        return []
    print(f'nhl war: final rebuild of {S} (last written {row.get("asof")})', flush=True)
    return [S]


if __name__ == '__main__':
    if '--fit' in sys.argv:
        fit()
    elif '--nested' in sys.argv:
        nested()
    elif '--calibrate' in sys.argv:
        recalibrate()
    elif '--names' in sys.argv:
        respell()
    elif '--current' in sys.argv:
        build([D.current_season()] + final_rebuild())
    else:
        build()
