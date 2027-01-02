#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Soccer player values for the SOCCER ARKBOARD: GAR, goals above replacement, and PAR, league points above
replacement, fit to team goal difference (data/soccer_war.json, static/data/soccer-war/<season>.json, the fit in
data/soccer_war_fit.json).

    python3 scripts/soccer_players.py --fit       # every big-five season since 2014-15: parse, fit, write all seasons
    python3 scripts/soccer_players.py             # this season only (the live refresh), at the fitted weights
    python3 scripts/soccer_players.py --backup    # backup watch only, from the cached rows
    python3 scripts/soccer_players.py --proj      # GAR projections (pj, p3) in every season file

Data: Understat's match pages (scripts/soccer_data.py usm): who played, when they came on and off, every shot with its
minute and expected goals (xG), and each player's xA (expected assists), xGChain and xGBuildup. From them, for each
player-season in a league: minutes; the team's xG for and against while he was on the pitch (on), and the same with
him off (off); his own non-penalty xG and his xA; xGBuildup (xG of possessions he was part of before the last pass
and the shot); for goalkeepers, goals saved against xG faced (non-penalty shots on target and off: Understat's xG is
before the shot, so this is mostly finishing luck against him). Every rate is per 90 minutes, relative to the
league-season average, and shrunk toward the average for his position by minutes (the shrink minutes tuned).
Two more rates, xG plus-minus (rapm_window): a weighted ridge over three seasons of on-pitch spells (the same 22 on the
field), each spell's non-penalty xG a 90 on the attacking side's players (orp, offence) and the defending side's (drp,
defence), with league-season and home terms; offence shrunk toward his own xG + xA a 90 over the window, defence
toward 0. The coefficient of season S uses seasons S-2..S only. The live run keeps the two finished seasons' spells in
scripts/data/soccer_rapm_segs.json.gz (written by --fit).

The weights: each team-season's goal difference a match is predicted from LAST season's shrunk rates of its players,
weighted by THIS season's minutes, centred within the league-season; a ridge fit, leave-one-season-out. A rate keeps
its weight only if dropping it raises the held-out error. Two team-level priors sit in the same fit (Oct 25 2026 audit,
scripts/soccer_gar_tests.py lg): a player whose last season was in another big-five league carries that league's
strength gap (rates are league-relative), and a player new to the big five carries a prior from his Transfermarkt value
before the season (log value, or none on record). Neither enters a player's value; they keep the rate weights from
soaking up who moved in.
A player's value a match = his rates at those weights plus his league's strength x LG_SCALE (rates are relative to the
league-season, so a Ligue 1 regular and a Premier League regular are put on one scale: LG_SCALE is measured on players
who changed league, this season's value on last season's and the gap); replacement, by position = the
minutes-weighted value of the regulars (900+ minutes for the club) on the bottom three sides by goal difference of
every finished league-season, less the sides that collapsed (second-half points a match under .6 and below their first
half's: Nov 27 2026, scripts/soccer_repl_research_nov27.py; repl_line: what a relegation-level side fields; the season
in progress is not in it, so the line holds still through a season); GAR = (value - replacement) x matches of minutes; PAR = GAR x league points
per goal of difference (a team-season regression). The line before it (replFringe: players with 90-899 minutes, every
season) sat at about the league median; the fits trained on it still read GAR on it through gar_fringe() until they
are refit (backup watch, the game model's injury term; the projections were refit on the Nov 27 line, xMV on the
Nov 9 bottom-three line: rerun soccer_mv.py --snaps and --fit with the Transfermarkt dump to move it onto Nov 27's).
ARKSV / ARKSVAR (scripts/soccer_sv.py, data/soccer_sv_fit.json): the season-only value, GAR's weights on this season's inputs
alone (an xG plus-minus over this season's spells, rapm_window span 0) plus finishing and keeper saves shrunk to the league average (split-half k).
Projections (pj = GAR next season, p3 = GAR over the next three, 0 for a season out of the big five): OLS on the season
so far at full-season pace, the two seasons before pooled per 90 (GAR, and ARKSVAR beside it: Nov 27 2026), minutes, age
and position, per share of the season played (scripts/soccer_proj_research.py -> data/soccer_proj_fit.json).
"""
import datetime as dt
import gzip
import json
import math
import os
import sys
from collections import defaultdict, Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import soccer_data as D

ROOT = os.path.dirname(HERE)
ROWS = os.path.join(HERE, 'data', 'soccer_player_rows.json.gz')
RATINGS = os.path.join(HERE, 'data', 'soccer_team_ratings.json.gz')
MV_LINK = os.path.join(HERE, 'data', 'soccer_mv_link.json.gz')
TM_VALS = os.path.join(HERE, '.cache', 'soccer_prospects', 'dump', 'player_valuations.csv.gz')
PRIORS = ['lgm', 'new', 'new_lmv', 'new_nomv']
FIT = os.path.join(ROOT, 'data', 'soccer_war_fit.json')
OUT = os.path.join(ROOT, 'data', 'soccer_war.json')
SDIR = os.path.join(ROOT, 'static', 'data', 'soccer-war')
FIRST = 2015
FEATS = ['onf', 'ona', 'rel', 'npxg', 'xas', 'bup', 'gk', 'orp', 'drp']
RAPM = ('orp', 'drp')            # plus-minus coefficients (rapm()): already shrunk, so rates() leaves them as they are
SEGF = os.path.join(HERE, 'data', 'soccer_rapm_segs.json.gz')
RAPM_LAM, RAPM_K = 1000.0, 450
NAMES = {'orp': 'xG plus-minus, offence (regression over on-pitch spells, 3 seasons)', 'drp': 'xG plus-minus, defence (fewer against = higher)',
         'onf': 'team xG for with him on', 'ona': 'team xG against with him on (negative = fewer)',
         'rel': 'on minus off: team xG difference', 'npxg': 'own non-penalty xG', 'xas': 'expected assists (xA)',
         'bup': 'xGBuildup', 'gk': 'goalkeeper: goals saved vs xG faced'}
POS = {'GK': 'GK', 'DR': 'D', 'DL': 'D', 'DC': 'D', 'DMR': 'M', 'DML': 'M', 'DMC': 'M', 'MR': 'M', 'ML': 'M', 'MC': 'M',
       'AMR': 'F', 'AML': 'F', 'AMC': 'M', 'FW': 'F', 'FWR': 'F', 'FWL': 'F'}
# functional role (Nov 27 2026, scripts/soccer_repl_research_nov27.py): the modal Understat starting position
ROLE_US = {'GK': 'GK', 'DC': 'CB', 'DL': 'FB', 'DR': 'FB', 'DML': 'FB', 'DMR': 'FB', 'DMC': 'DM', 'MC': 'CM', 'ML': 'W',
           'MR': 'W', 'AMC': 'AM', 'AML': 'W', 'AMR': 'W', 'FW': 'ST', 'FWL': 'W', 'FWR': 'W'}
ROLES = ('GK', 'FB', 'CB', 'DM', 'CM', 'AM', 'W', 'ST')
COLL = os.path.join(HERE, 'data', 'soccer_collapsed.json')


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


# ---------------------------------------------------------------- parse
SOT_SIT = ('OpenPlay', 'FromCorner', 'SetPiece', 'DirectFreekick')
_SOT = []


def sot_curve():
    """the on-target curve of the ARKSV fit (data/soccer_sv_fit.json 'sot': intercept, slope on logit xG, a constant a
    situation after open play), or None before it is fit"""
    if not _SOT:
        try:
            _SOT.append((json.load(open(os.path.join(ROOT, 'data', 'soccer_sv_fit.json'))).get('sot') or {}).get('b'))
        except (OSError, ValueError):
            _SOT.append(None)
    return _SOT[0]


def sot_p(xg, sit, b):
    """the chance that a non-penalty shot on target (Understat result Goal or SavedShot) is a goal"""
    x = min(max(xg, .005), .98)
    z = b[0] + b[1] * math.log(x / (1 - x)) + (b[1 + SOT_SIT.index(sit)] if sit in SOT_SIT[1:] else 0.0)
    return 1 / (1 + math.exp(-z))


def parse_match(m, lg, S, mid):
    """per player: minutes and on-pitch xG/goals for and against, own stats"""
    ro = m['ro']
    sot = sot_curve()
    side_shots = {s: [(int(f(x[0])), f(x[1]), x[3], x[4]) for x in m['sh'].get(s, [])] for s in 'ha'}
    out = []
    for s in 'ha':
        o = 'a' if s == 'h' else 'h'
        rs = {}
        for r in ro[s]:                                      # Understat lists a whole side twice in a few matches
            if all(str(q.get('player_id')) != str(r.get('player_id')) for q in rs.values()):
                rs[r['id']] = r
        start = {}
        for r in rs.values():
            if int(f(r.get('positionOrder'))) < 17 and str(r.get('roster_out')) in ('0', 'None', ''):
                start[r['id']] = 0
        for _ in range(6):                                   # subs: on when the player they replaced came off
            for r in rs.values():
                ro_ = str(r.get('roster_out') or '0')
                if r['id'] not in start and ro_ in start and ro_ in rs:
                    start[r['id']] = start[ro_] + int(f(rs[ro_]['time']))
        tf = sum(x[1] for x in side_shots[s] if x[3] != 'Penalty')
        ta = sum(x[1] for x in side_shots[o] if x[3] != 'Penalty')
        for r in rs.values():
            mins = int(f(r['time']))
            if mins <= 0 or r['id'] not in start:
                continue
            a = start[r['id']]; b = min(90, a + mins)

            def on(mn):
                return a <= mn < b or (b >= 90 and mn >= 90)
            xf = sum(x[1] for x in side_shots[s] if x[3] != 'Penalty' and on(x[0]))
            xa_ = sum(x[1] for x in side_shots[o] if x[3] != 'Penalty' and on(x[0]))
            gf = sum(1 for x in side_shots[s] if x[2] == 'Goal' and on(x[0]))
            ga = sum(1 for x in side_shots[o] if x[2] == 'Goal' and on(x[0]))
            gk = sum(x[1] - (x[2] == 'Goal') for x in side_shots[o] if x[3] != 'Penalty' and on(x[0])) if r['position'] == 'GK' else 0.0
            # keepers, shots on target only (Dec 17 2026): the on-target chance less the goal, missed and blocked shots out
            gkt = (sum(sot_p(x[1], x[3], sot) - (x[2] == 'Goal') for x in side_shots[o]
                       if x[3] != 'Penalty' and x[2] in ('Goal', 'SavedShot') and on(x[0])) if r['position'] == 'GK' else 0.0) if sot else None
            out.append({'p': r['player_id'], 'n': r['player'], 'team': r.get('team_id'), 'side': s, 'pos': r['position'],
                        'min': b - a if b > a else mins, 'xf': xf, 'xa': xa_, 'tf': tf, 'ta': ta, 'gf': gf, 'ga': ga,
                        'g': int(f(r['goals'])), 'as': int(f(r['assists'])), 'x': f(r['xG']), 'xA': f(r['xA']),
                        'bu': f(r['xGBuildup']), 'ch': f(r['xGChain']), 'kp': int(f(r['key_passes'])), 'gks': gk,
                        'sh': int(f(r['shots']))})
            if gkt is not None:
                out[-1]['gkt'] = gkt
    return out


def penalties(m):
    """xG of each player's penalties (Understat counts them in xG; npxG drops them)"""
    p = Counter()
    for s in 'ha':
        for x in m['sh'].get(s, []):
            if x[4] == 'Penalty':
                p[x[2]] += f(x[1])
    return p


OPP_K = 5000        # player-minutes of shrink on what an opponent allows (about five matches)
OPP_KEYS = {'xf': 'xfA', 'xa': 'xaA', 'bu': 'buA', 'np': 'npA', 'xA': 'xAA'}
OPP_CLASS = ('bu', 'np', 'xA')          # own-production rates: the opponent's allowance is by position class
ADJ = ('xf', 'xa', 'bu')                # the inputs rates() and on_off() read opponent- and home-adjusted (Nov 20 2026)


def opp_adjust(parsed, K=OPP_K):
    """adds the opponent- and home-adjusted match values (OPP_KEYS) to one league-season's parsed player-match rows.

        adjusted = value - minutes x (the league's home / away gap in that rate) - minutes x D[opponent]
        D[opponent] = what that club allowed per player-minute in its OTHER matches (home gap out), minus the league's
                      rate, shrunk toward 0 by n / (n + K)

    Nov 20 2026 (scripts/research/oppwx_nov20/soccer_test.py, odd / even matches of a player-season, held 2022-26,
    900+ minutes): on-pitch xG for r .652 -> .700, against .451 -> .537, xGBuildup .638 -> .652, own npxG .789 -> .795,
    xA .640 -> .643, each P >= .99 on paired bootstraps; the first third of a season predicts the rest no worse."""
    for key, out in OPP_KEYS.items():
        cls = (lambda r: POS.get(r['pos'], 'S')) if key in OPP_CLASS else (lambda r: 0)
        hm = defaultdict(lambda: [0.0, 0.0])
        for r in parsed:
            c = cls(r)
            hm[(c, r['side'])][0] += r[key]; hm[(c, r['side'])][1] += r['min']
            hm[(c, None)][0] += r[key]; hm[(c, None)][1] += r['min']
        base = []
        for r in parsed:
            c = cls(r); a = hm[(c, r['side'])]; m = hm[(c, None)]
            base.append(r[key] - r['min'] * (a[0] / a[1] - m[0] / m[1]) if a[1] > 0 and m[1] > 0 else r[key])
        tot = defaultdict(lambda: [0.0, 0.0]); gm = defaultdict(lambda: [0.0, 0.0]); lg = defaultdict(lambda: [0.0, 0.0])
        for r, v in zip(parsed, base):
            c = cls(r)
            for d_, k_ in ((tot, (c, r['opp'])), (gm, (c, r['opp'], r['mid'])), (lg, c)):
                d_[k_][0] += v; d_[k_][1] += r['min']
        for r, v in zip(parsed, base):
            c = cls(r)
            V, E = tot[(c, r['opp'])]; v1, e1 = gm[(c, r['opp'], r['mid'])]
            n = E - e1
            mu = lg[c][0] / lg[c][1] if lg[c][1] else 0.0
            r[out] = v - r['min'] * ((V - v1) - mu * n) / (n + K)


def side_team(mt, r):
    """(his club, the opponent) for a parsed row: the roster's own team id when it is one of the two clubs, else the side.
    A few matches list home and away the other way round in the league file (PSG v Rennes, Nov 2026), which put each
    side's players on the other club (two rows a player, a bad weekly base)"""
    h, a = mt['hid'], mt['aid']
    tm = str(r.get('team') or '')
    if tm == str(a):
        return a, h
    if tm == str(h):
        return h, a
    return (h, a) if r['side'] == 'h' else (a, h)


def unswap(matches):
    """one league-season's parsed matches (a list of row lists): a match whose players mostly play for the other club in
    every other match had its two clubs filed the wrong way round (PSG v Rennes, 2026-27: Hakimi, Marquinhos, Doue and the
    rest on Rennes for 90 minutes, Rennes' side on PSG). The club and the opponent are switched for that match; the
    on-pitch numbers stay as they are, since the two sides' rosters and shots agree with each other"""
    cnt = defaultdict(Counter)
    for rows in matches:
        for r in rows:
            cnt[r['p']][r['_tid']] += 1
    fixed = 0
    for rows in matches:
        clubs = {r['_tid'] for r in rows}
        if len(clubs) != 2:
            continue
        own = other = 0
        for r in rows:
            c = cnt[r['p']].copy(); c[r['_tid']] -= 1
            c = +c
            if not c:
                continue
            top = c.most_common(1)[0][0]
            if top == r['_tid']:
                own += 1
            elif top == r['opp']:
                other += 1
        if other >= 6 and other > 3 * own:
            for r in rows:
                r['_tid'], r['opp'] = r['opp'], r['_tid']
            fixed += 1
    return fixed


def build_rows(S0, S1, before=None):
    """player-season rows: (league, season, team title) -> player totals (before: only matches kicked off before this
    'YYYY-MM-DD', for an in-season snapshot)"""
    agg = {}
    teams = {}
    for S in range(S0, S1 + 1):
        for lg in D.BIG5:
            d = D.us_league(lg, S)
            if not d:
                continue
            for tid, t in d['teams'].items():
                teams[tid] = t['title']
            nm = 0
            parsed = []
            for mt in d['matches']:
                if not mt['res'] or (before and (mt.get('t') or '') >= before):
                    continue
                m = D.us_match(mt['id'])
                if not m:
                    continue
                nm += 1
                pens = penalties(m)
                rows_m = []
                for r in parse_match(m, lg, S, mt['id']):
                    r['mid'] = mt['id']
                    r['np'] = r['x'] - pens.get(r['p'], 0.0); r['_pen'] = pens.get(r['p'], 0.0)
                    r['_tid'], r['opp'] = side_team(mt, r)
                    rows_m.append(r)
                parsed.append(rows_m)
            unswap(parsed)
            parsed = [r for rows_m in parsed for r in rows_m]
            opp_adjust(parsed)
            for r in parsed:
                    tid = r['_tid']
                    k = (lg, S, tid, r['p'])
                    a = agg.setdefault(k, {'n': r['n'], 'pos': Counter(), 'mp': 0, 'min': 0, 'xf': 0, 'xa': 0, 'tf': 0, 'ta': 0,
                                           'gf': 0, 'ga': 0, 'g': 0, 'as': 0, 'x': 0, 'pen': 0, 'xA': 0, 'bu': 0, 'ch': 0, 'kp': 0,
                                           'gks': 0, 'start': 0, 'sh': 0, 'xfA': 0, 'xaA': 0, 'buA': 0, 'npA': 0, 'xAA': 0})
                    a['mp'] += 1; a['min'] += r['min']
                    for kk in ('xf', 'xa', 'tf', 'ta', 'gf', 'ga', 'g', 'as', 'x', 'xA', 'bu', 'ch', 'kp', 'gks', 'sh',
                               'xfA', 'xaA', 'buA', 'npA', 'xAA'):
                        a[kk] += r[kk]
                    a['pen'] += r['_pen']
                    if 'gkt' in r:
                        a['gkt'] = a.get('gkt', 0.0) + r['gkt']
                    if r['pos'] != 'Sub':
                        a['pos'][r['pos']] += 1; a['start'] += 1
                    else:
                        a['pos']['Sub'] += 0
            if not before:
                print(lg, S, nm, 'matches', flush=True)
    rows = []
    for (lg, S, tid, p), a in agg.items():
        pc = [x for x, _ in a['pos'].most_common() if x != 'Sub']
        a['pos'] = POS.get(pc[0], 'M') if pc else 'M'
        a['role'] = ROLE_US.get(pc[0]) if pc else None
        rows.append(dict(a, lg=lg, S=S, tid=tid, team=teams.get(tid, tid), p=p))
    return rows


def team_seasons(S0, S1):
    """(league, season, Understat team id) -> matches, goal difference, points, xG for and against"""
    out = {}
    for S in range(S0, S1 + 1):
        for lg in D.BIG5:
            d = D.us_league(lg, S)
            if not d:
                continue
            for tid, t in d['teams'].items():
                h = t['history']
                if not h:
                    continue
                gf = sum(int(x['scored']) for x in h); ga = sum(int(x['missed']) for x in h)
                pts = sum(3 if int(x['scored']) > int(x['missed']) else 1 if x['scored'] == x['missed'] else 0 for x in h)
                out[(lg, S, tid)] = {'mp': len(h), 'gd': gf - ga, 'pts': pts, 'xgd': sum(x['xG'] - x['xGA'] for x in h),
                                     'title': t['title']}
    return out


# ---------------------------------------------------------------- xG plus-minus
def segments(S, before=None):
    """season S's on-pitch spells, big five: [league, [home player ids], [away ids], minutes, home npxG, away npxG]
    (a spell = minutes with the same 22, or fewer after a red card; own goals and penalties out of the xG). before:
    only matches kicked off before this 'YYYY-MM-DD' (an in-season snapshot)"""
    out = []
    for lg in D.BIG5:
        d = D.us_league(lg, S)
        for mt in (d or {}).get('matches', []):
            if not mt['res'] or (before and (mt.get('t') or '') >= before):
                continue
            m = D.us_match(mt['id'])
            if not m:
                continue
            iv = {}
            for s_ in 'ha':
                rs = {}
                for r in m['ro'][s_]:
                    if all(str(q.get('player_id')) != str(r.get('player_id')) for q in rs.values()):
                        rs[r['id']] = r
                start = {}
                for r in rs.values():
                    if int(f(r.get('positionOrder'))) < 17 and str(r.get('roster_out')) in ('0', 'None', ''):
                        start[r['id']] = 0
                for _ in range(6):
                    for r in rs.values():
                        ro_ = str(r.get('roster_out') or '0')
                        if r['id'] not in start and ro_ in start and ro_ in rs:
                            start[r['id']] = start[ro_] + int(f(rs[ro_]['time']))
                iv[s_] = []
                for r in rs.values():
                    mins = int(f(r['time']))
                    if mins <= 0 or r['id'] not in start:
                        continue
                    a = start[r['id']]
                    b = min(90, a + mins)
                    if b > a:
                        iv[s_].append((str(r['player_id']), a, b))
            cuts = sorted({0, 90} | {x for s_ in 'ha' for _, a, b in iv[s_] for x in (a, b)})
            sh = {s_: [(int(f(x[0])), f(x[1])) for x in m['sh'].get(s_, []) if x[4] != 'Penalty' and x[3] != 'OwnGoal'] for s_ in 'ha'}
            for a, b in zip(cuts, cuts[1:]):
                last = b >= 90
                on = {s_: [p for p, x, y in iv[s_] if x <= a and y >= b] for s_ in 'ha'}
                if len(on['h']) < 7 or len(on['a']) < 7:
                    continue
                xg = {s_: sum(v for mn, v in sh[s_] if a <= mn < b or (last and mn >= 90)) for s_ in 'ha'}
                out.append([lg, on['h'], on['a'], b - a, round(xg['h'], 4), round(xg['a'], 4)])
    return out


def _pcg(mv, b, diag, iters=3000, tol=1e-8):
    """conjugate gradient with a diagonal preconditioner on a symmetric positive operator mv (numpy only)"""
    x = np.zeros_like(b)
    r = b - mv(x)
    z = r / diag
    p = z.copy()
    rz = r @ z
    nb = np.sqrt(b @ b) or 1.0
    for _ in range(iters):
        q = mv(p)
        al = rz / (p @ q)
        x += al * p
        r -= al * q
        if np.sqrt(r @ r) < tol * nb:
            break
        z = r / diag
        rz2 = r @ z
        p = z + (rz2 / rz) * p
        rz = rz2
    return x


def rapm_window(segs, rows, S, lam=RAPM_LAM, span=2):
    """player id -> (offence, defence) xG plus-minus a 90 over seasons S-span..S (span 0: season S alone, for ARKSV): weighted ridge of each spell's npxG a
    90 on the attacking side's players (offence), the defending side's (defence), a league-season level and the home
    side; shrunk toward a box prior (his non-penalty xG + xA a 90 over the window, less its average, with 450
    minutes of regression) for offence and 0 for defence. Defence is returned with fewer against = higher"""
    W = [(lg, s_, x) for s_, v in segs.items() if S - span <= s_ <= S for lg, *x in v]
    box = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        if S - span <= r['S'] <= S:
            e = box[str(r['p'])]
            e[0] += r['x'] - r['pen'] + r['xA']; e[1] += r['min']
    tot = sum(e[1] for e in box.values()) or 1
    mu = sum(e[0] for e in box.values()) / tot * 90
    pid, ls = {}, {}
    for lg, s_, x in W:
        for p in x[0] + x[1]:
            pid.setdefault(p, len(pid))
        ls.setdefault((lg, s_), len(ls))
    n = len(pid)
    k = 2 * n + len(ls) + 1
    ri, ci, y, w = [], [], [], []
    i = 0
    for lg, s_, (H, A, mins, xh, xa) in W:
        for att, dfn, xg, home in ((H, A, xh, 1), (A, H, xa, 0)):
            cols = [pid[p] for p in att] + [n + pid[p] for p in dfn] + [2 * n + ls[(lg, s_)]] + ([k - 1] if home else [])
            ri += [i] * len(cols); ci += cols
            y.append(xg / mins * 90); w.append(mins / 90)
            i += 1
    if not i:
        return {}
    ri, ci, y, w = np.array(ri), np.array(ci), np.array(y), np.array(w)
    prior = np.zeros(k)
    for p, j in pid.items():
        e = box.get(p)
        if e and e[1] > 0:
            prior[j] = (e[0] / e[1] * 90 - mu) * e[1] / (e[1] + RAPM_K)
    pen = np.r_[np.full(2 * n, lam), np.full(k - 2 * n, 1e-6)]
    Xv = lambda v: np.bincount(ri, weights=v[ci], minlength=i)
    XTu = lambda u: np.bincount(ci, weights=u[ri], minlength=k)
    mv = lambda v: XTu(w * Xv(v)) + pen * v
    diag = np.bincount(ci, weights=w[ri], minlength=k) + pen
    beta = prior + _pcg(mv, XTu(w * (y - Xv(prior))), diag)
    return {p: (float(beta[j]), float(-beta[n + j])) for p, j in pid.items()}


def load_segs():
    try:
        return {int(k): v for k, v in D.load(SEGF).items()}
    except (OSError, ValueError):
        return {}


def rapm(rows, seasons, segs):
    """orp / drp on every row of the given seasons (0 for a player with no spell in the window)"""
    co = {S: rapm_window(segs, rows, S) for S in seasons}
    for r in rows:
        if r['S'] in co:
            r['orp'], r['drp'] = co[r['S']].get(str(r['p']), (0.0, 0.0))
    return rows


# ---------------------------------------------------------------- rates
def _in(r, key):
    """a row's summed input: the opponent- and home-adjusted sum when the key is in ADJ and the row has it"""
    return r[OPP_KEYS[key]] if key in ADJ and OPP_KEYS[key] in r else r[key]


def rates(rows, shrink):
    """per-90 rates relative to the league-season average (minutes-weighted), shrunk toward the position mean by
    `shrink` minutes"""
    by = defaultdict(list)
    for r in rows:
        by[(r['lg'], r['S'])].append(r)
    for rs in by.values():
        tot = sum(r['min'] for r in rs) or 1
        for r in rs:
            m90 = max(r['min'], 1) / 90
            r['_onf'] = _in(r, 'xf') / m90
            r['_ona'] = -_in(r, 'xa') / m90
            r['_npxg'] = (_in(r, 'np') if 'np' in ADJ and 'npA' in r else r['x'] - r['pen']) / m90
            r['_xas'] = _in(r, 'xA') / m90
            r['_bup'] = _in(r, 'bu') / m90
            r['_gk'] = r['gks'] / m90 if r['pos'] == 'GK' else 0.0
            r['_rel'] = 0.0                               # on minus off: set in prep()
        for k in [x for x in FEATS if x not in RAPM]:
            mu = sum(r['_' + k] * r['min'] for r in rs) / tot
            for r in rs:
                r['_' + k] -= mu
        for pos in ('GK', 'D', 'M', 'F'):
            ps = [r for r in rs if r['pos'] == pos]
            pm = sum(r['min'] for r in ps) or 1
            for k in [x for x in FEATS if x not in RAPM]:
                mu = sum(r['_' + k] * r['min'] for r in ps) / pm
                for r in ps:
                    w = r['min'] / (r['min'] + shrink)
                    r[k] = w * r['_' + k] + (1 - w) * mu
    return rows


def on_off(rows, ts):
    """on minus off, team non-penalty xG difference a 90 (team match xG from the player rows' own on-pitch sums)"""
    team = defaultdict(lambda: [0.0, 0.0, 0.0])          # minutes x 1/11, xG for, against (from on-pitch, / 11)
    for r in rows:
        t = team[(r['lg'], r['S'], r['tid'])]
        t[0] += r['min']; t[1] += _in(r, 'xf'); t[2] += _in(r, 'xa')
    for r in rows:
        t = team[(r['lg'], r['S'], r['tid'])]
        tm = t[0] / 11                                    # team minutes
        tf, ta = t[1] / 11, t[2] / 11                     # team xG for/against (each on-pitch shot counted by 11)
        offm = tm - r['min']
        if r['min'] < 90 or offm < 90:
            r['_relraw'] = 0.0
            continue
        on_d = (_in(r, 'xf') - _in(r, 'xa')) / (r['min'] / 90)
        off_d = ((tf - _in(r, 'xf')) - (ta - _in(r, 'xa'))) / (offm / 90)
        r['_relraw'] = on_d - off_d


def prep(rows, shrink):
    on_off(rows, None)
    for r in rows:
        r['_relpre'] = r['_relraw']
    rates(rows, shrink)
    # rates() zeroes _rel; put on-off back, centre and shrink it like the others
    by = defaultdict(list)
    for r in rows:
        by[(r['lg'], r['S'])].append(r)
    for rs in by.values():
        tot = sum(r['min'] for r in rs) or 1
        mu = sum(r['_relpre'] * r['min'] for r in rs) / tot
        for pos in ('GK', 'D', 'M', 'F'):
            ps = [r for r in rs if r['pos'] == pos]
            pm = sum(r['min'] for r in ps) or 1
            pmu = sum((r['_relpre'] - mu) * r['min'] for r in ps) / pm
            for r in ps:
                w = r['min'] / (r['min'] + 2 * shrink)       # on-off is noisier: twice the shrink
                r['rel'] = w * (r['_relpre'] - mu) + (1 - w) * pmu
    return rows


# ---------------------------------------------------------------- fit
def league_strength():
    """(league, season) -> mean end-of-season club rating, goals a match vs that season's average big-five club (the
    game model's club ratings, scripts/data/soccer_team_ratings.json.gz)"""
    m = defaultdict(list)
    for S, cl in D.load(RATINGS)['seasons'].items():
        for v in cl.values():
            m[(v[0], int(S))].append(v[1])
    return {k: sum(v) / len(v) for k, v in m.items()}


def lg_of(LS, lg, S):
    """a league's strength in season S, else the latest season before it (the ratings file ends at the last summer)"""
    for s in range(S, S - 4, -1):
        if (lg, s) in LS:
            return LS[(lg, s)]
    return 0.0


def tm_values():
    """Understat id -> (birth date, [(date, Transfermarkt value EUR m)]): the dump's valuation history (fit only)"""
    import csv
    link = D.load(MV_LINK)
    tm2us = defaultdict(list)
    for u, t in link['p'].items():
        tm2us[str(t)].append(u)
    vals = defaultdict(list)
    with gzip.open(TM_VALS, 'rt') as fh:
        for r in csv.DictReader(fh):
            if r['player_id'] in tm2us:
                vals[r['player_id']].append((r['date'], float(r['market_value_in_eur']) / 1e6))
    return {u: (link['dob'].get(t), sorted(vals.get(t, []))) for t, us in tm2us.items() for u in us}


def value_before(v, day):
    x = None
    for d_, m in v:
        if d_ >= day:
            break
        x = m
    return x


def design(rows, ts, feats, prior=True, priors=(), LS=None, TMV=None):
    """team-season X (sum over players of minutes share x rates) and y (goal difference a match). prior: last
    season's rates (a player's previous big-five season, any club) at this season's minutes. priors: extra columns
    after the rates, 'lgm' a returning player's league gap (his last league's strength minus this one's, that
    season), 'new' / 'new_lmv' / 'new_nomv' a newcomer's prior (1, log Transfermarkt value on Aug 15 vs 5m, no value)"""
    last = {}
    for r in sorted(rows, key=lambda r: r['S']):
        last.setdefault(r['p'], {})[r['S']] = r
    nx = len(priors)
    X, y, has = defaultdict(lambda: np.zeros(len(feats) + nx)), {}, set()
    for r in rows:
        k = (r['lg'], r['S'], r['tid'])
        if k not in ts:
            continue
        share = r['min'] / (90 * ts[k]['mp'])
        e, pr = np.zeros(nx), None
        if prior:
            for S0 in (r['S'] - 1, r['S'] - 2):
                q = last.get(r['p'], {}).get(S0)
                if q and q['min'] >= 300:
                    pr = q; break
            v = np.array([pr[f_] for f_ in feats]) if pr else None
            if pr and 'lgm' in priors and pr['lg'] != r['lg']:
                e[priors.index('lgm')] = LS.get((pr['lg'], pr['S']), 0) - LS.get((r['lg'], pr['S']), 0)
            if not pr and nx:
                mv = value_before(TMV.get(r['p'], (None, []))[1], f"{r['S'] - 1}-08-15")
                z = {'new': 1.0, 'new_lmv': math.log(mv / 5.0) if mv else 0.0, 'new_nomv': 0.0 if mv else 1.0}
                e = np.array([z.get(x, 0.0) for x in priors])
                v = np.zeros(len(feats))
        else:
            v = np.array([r[f_] for f_ in feats])
        if v is None:
            continue                                     # new player: carries 0 (league-average) here
        if pr:
            has.add(k)
        X[k] += share * (np.concatenate([v, e]) if nx else v)
    for k in X:
        y[k] = ts[k]['gd'] / ts[k]['mp']
    ks = sorted(k for k in X if k in has) if prior else sorted(X)
    Xm = np.array([X[k] for k in ks]); ym = np.array([y[k] for k in ks])
    # centre within league-season
    grp = defaultdict(list)
    for i, k in enumerate(ks):
        grp[(k[0], k[1])].append(i)
    for idx in grp.values():
        Xm[idx] -= Xm[idx].mean(0); ym[idx] -= ym[idx].mean()
    # share of minutes covered by returning players (new players' share sits at league average)
    return ks, Xm, ym


def ridge(X, y, lam):
    k = X.shape[1]
    return np.linalg.solve(X.T @ X + lam * np.eye(k), X.T @ y)


def loso(ks, X, y, lam):
    seasons = sorted({k[1] for k in ks})
    pred = np.zeros(len(y))
    for S in seasons:
        tr = np.array([k[1] != S for k in ks]); te = ~tr
        if te.sum() == 0 or tr.sum() < 20:
            continue
        b = ridge(X[tr], y[tr], lam)
        pred[te] = X[te] @ b
    return float(np.mean((y - pred) ** 2)), pred


def fit():
    S1 = D.current_season()
    if os.path.exists(ROWS) and '--reparse' not in sys.argv:
        rows = D.load(ROWS)
    else:
        rows = build_rows(FIRST, S1)
        D.save(ROWS, rows)
    segs = {S: segments(S) for S in range(FIRST, S1 + 1)}
    rapm(rows, range(FIRST, S1 + 1), segs)
    sv_rapm(rows, segs, range(FIRST, S1 + 1))
    D.save(ROWS, rows)
    D.save(SEGF, {str(S): segs[S] for S in (S1 - 2, S1 - 1) if S in segs})     # the live window's finished seasons
    ts = team_seasons(FIRST, S1)
    done = [r for r in rows if r['S'] < S1]
    tsd = {k: v for k, v in ts.items() if k[1] < S1}
    LS, TMV = league_strength(), tm_values()
    pri = dict(priors=PRIORS, LS=LS, TMV=TMV)
    npr = list(range(len(FEATS), len(FEATS) + len(PRIORS)))     # the prior columns, always in the fit
    best = None
    for shrink in (100, 200, 300, 500, 800):
        prep(done, shrink)
        ks, X, y = design(done, tsd, FEATS, **pri)
        for lam in (0.1, 1.0, 5.0):
            e, _ = loso(ks, X, y, lam)
            print('shrink', shrink, 'lam', lam, round(e, 5), flush=True)
            if best is None or e < best[0]:
                best = (e, shrink, lam)
    e0, shrink, lam = best
    prep(done, shrink)
    ks, X, y = design(done, tsd, FEATS, **pri)
    var = float(np.mean(y ** 2))
    feats = list(FEATS)
    evidence = {}
    # backward elimination: drop a rate while dropping it doesn't raise held-out error
    while True:
        idx = [FEATS.index(f_) for f_ in feats] + npr
        e_full, _ = loso(ks, X[:, idx], y, lam)
        drops = []
        for f_ in feats:
            j = [FEATS.index(g) for g in feats if g != f_] + npr
            e_d, _ = loso(ks, X[:, j], y, lam)
            drops.append((e_d - e_full, f_))
            evidence[f_] = {'dMse': round(e_d - e_full, 5)}
        drops.sort()
        if drops[0][0] < 1e-5 and len(feats) > 1:
            print('drop', drops[0][1], round(drops[0][0], 5), flush=True)
            feats.remove(drops[0][1])
        else:
            break
    idx = [FEATS.index(f_) for f_ in feats] + npr
    e_fin, pred = loso(ks, X[:, idx], y, lam)
    b = ridge(X[:, idx], y, lam)
    w = {f_: round(float(v), 4) for f_, v in zip(feats, b)}
    pw = {f_: round(float(v), 4) for f_, v in zip(PRIORS, b[len(feats):])}
    e_np, _ = loso(ks, X[:, idx[:len(feats)]], y, lam)            # the same rates without the priors
    lgs = movers(done, LS, {'feats': feats, 'w': w})
    # points per goal of difference a match (team-seasons)
    gdm = np.array([tsd[k]['gd'] / tsd[k]['mp'] for k in tsd]); ppm = np.array([tsd[k]['pts'] / tsd[k]['mp'] for k in tsd])
    ppg = float(np.polyfit(gdm, ppm, 1)[0])
    # the same weights on the same season's rates (how much of the table the values describe)
    ks2, X2, y2 = design(done, tsd, feats, prior=False)
    r2_same = 1 - float(np.mean((y2 - X2 @ np.array([w[f_] for f_ in feats])) ** 2)) / float(np.mean(y2 ** 2))
    # xG-difference-only baseline: last season's team xGD a match carried forward
    out = {'asof': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'shrink': shrink, 'lambda': lam,
           'feats': feats, 'w': w, 'names': NAMES, 'evidence': evidence, 'ptsPerGoal': round(ppg, 3),
           'priors': pw, 'lgScale': lgs, 'r2HeldNoPriors': round(1 - e_np / var, 3),
           'r2Held': round(1 - e_fin / var, 3), 'r2Same': round(r2_same, 3), 'teamSeasons': len(ks),
           'seasons': [FIRST, S1 - 1]}
    json.dump(out, open(FIT, 'w'), indent=1, allow_nan=False)
    print(json.dumps(out, indent=1))
    import soccer_sv as ARKSV                                # ARKSV keeps GAR's weights: refit it on the new ones
    ARKSV.fit()
    write(rows, out, ts, all_seasons=True)


def value(r, F):
    return sum(F['w'][f_] * r.get(f_, 0.0) for f_ in F['feats'])


def movers(rows, LS, F):
    """LG_SCALE: players who changed big-five league between seasons (900+ minutes in each): this season's value a 90
    on last season's and the strength gap (last league minus this one, last season). The gap's slope is how much of a
    league's strength a player's league-relative value hides"""
    by = {(r['p'], r['S']): r for r in rows if r['min'] >= 900}
    a = []
    for (p, S), r in by.items():
        q = by.get((p, S - 1))
        if q and q['lg'] != r['lg']:
            a.append((value(r, F), value(q, F), LS.get((q['lg'], S - 1), 0) - LS.get((r['lg'], S - 1), 0)))
    a = np.array(a)
    X = np.column_stack([np.ones(len(a)), a[:, 1], a[:, 2]])
    b = np.linalg.lstsq(X, a[:, 0], rcond=None)[0]
    e = a[:, 0] - X @ b
    se = np.sqrt(np.diag(np.linalg.inv(X.T @ X) * (e @ e) / (len(a) - 3)))
    return {'k': round(float(b[2]), 4), 't': round(float(b[2] / se[2]), 1), 'n': len(a), 'carry': round(float(b[1]), 3)}


def lg_adj(r, F, LS):
    """goals a 90 his league's strength adds to a league-relative value"""
    k = (F.get('lgScale') or {}).get('k', 0.0)
    return k * lg_of(LS, r['lg'], r['S'])


def gar_of(r, F, LS):
    """(value a 90 on the one big-five scale, GAR)"""
    v = value(r, F) + lg_adj(r, F, LS)
    return v, (v - repl_of(r, F)) * r['min'] / 90


REPL_MIN, REPL_BOTTOM = 900, 3


def repl_of(r, F):
    """a row's replacement line, by position. Lines by functional role (repl_line key 'role') were tested Nov 27 2026
    and failed the free-signings target held out (scripts/soccer_repl_research_nov27.py G4): not used"""
    return F['repl'][r['pos']]


def collapse_of(lg, S):
    """the Understat team ids of league-season (lg, S) that gave up: second-half points a match under .6 and below
    their first half's (Understat's results, matches in kick-off order). None when the league file is not at hand"""
    d = D.us_league(lg, S)
    if not d:
        return None
    pts = defaultdict(list)
    for m in sorted((m for m in d['matches'] if m.get('res')), key=lambda m: m.get('t') or ''):
        hg, ag = int(m['hg']), int(m['ag'])
        pts[str(m['hid'])].append(3 if hg > ag else 1 if hg == ag else 0)
        pts[str(m['aid'])].append(3 if ag > hg else 1 if hg == ag else 0)
    out = []
    for tid, v in pts.items():
        n = len(v) // 2
        a, b = sum(v[:n]) / max(n, 1), sum(v[n:]) / max(len(v) - n, 1)
        if b < 0.6 and b < a:
            out.append(tid)
    return sorted(out)


def collapsed(cur):
    """{(league, season, team id)} of every finished league-season's collapsed sides: frozen in COLL
    (scripts/data/soccer_collapsed.json), a finished season not in it read from Understat and added"""
    try:
        C = json.load(open(COLL))
    except (OSError, ValueError):
        C = {'note': 'sides that gave up (second-half points a match < .6 and below the first half), finished seasons; '
                     'dropped from the GAR replacement line (scripts/soccer_players.py collapse_of)', 'seasons': {}}
    new = False
    for S in range(FIRST, cur):
        for lg in D.BIG5:
            k = f'{lg}|{S}'
            if k not in C['seasons']:
                v = collapse_of(lg, S)
                if v is not None:
                    C['seasons'][k] = v; new = True
    if new:
        C['seasons'] = dict(sorted(C['seasons'].items()))
        json.dump(C, open(COLL, 'w'), indent=0, allow_nan=False)
    return {(k.split('|')[0], int(k.split('|')[1]), t) for k, v in C['seasons'].items() for t in v}


def repl_line(rows, F, LS, cur, key='pos'):
    """replacement value a match by position (key 'role': by functional role): the minutes-weighted value of the
    regulars (REPL_MIN+ minutes for the club that season) on the REPL_BOTTOM sides with the worst goal difference a
    match in each finished big-five league-season (S < cur), every such season pooled, less the sides that collapsed
    (collapsed(): gave up in the second half; their regulars sit .02 a 90 under the other bottom sides' and the line
    with them in sat under free signings and promoted sides' regulars, scripts/soccer_repl_research_nov27.py). A side's goal difference comes from the rows themselves
    (on-pitch goals for less against summed over its players / 11, over its minutes / 990). None before any season
    is finished. rows: after prep()"""
    team = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        if r['S'] < cur:
            t = team[(r['lg'], r['S'], r['tid'])]; t[0] += r['gf'] - r['ga']; t[1] += r['min']
    by = defaultdict(list)
    for (lg, S, tid), (gd, mn) in team.items():
        if mn > 0:
            by[(lg, S)].append((gd / 11 / (mn / 990), tid))
    bottom = {(lg, S, tid) for (lg, S), v in by.items() for _, tid in sorted(v)[:REPL_BOTTOM]}
    if not bottom:
        return None
    bottom -= collapsed(cur)
    out = {}
    for pos in (ROLES if key == 'role' else ('GK', 'D', 'M', 'F')):
        g = [r for r in rows if r.get(key) == pos and r['min'] >= REPL_MIN and (r['lg'], r['S'], r['tid']) in bottom]
        if not g:
            continue
        out[pos] = round(sum((value(r, F) + lg_adj(r, F, LS)) * r['min'] for r in g) / max(1, sum(r['min'] for r in g)), 4)
    return out


def gar_fringe(o, F=None):
    """a season-file row's (GAR, GAR a 90) on the fringe line (F['replFringe']), for the fits trained on it"""
    F = F or _fit()
    d = repl_of(o, F) - F['replFringe'][o['pos']] if F.get('replFringe') else 0.0
    return o['gar'] + d * o['min'] / 90, (o.get('gar90') or 0.0) + d


_FIT = []


def _fit():
    if not _FIT:
        _FIT.append(json.load(open(FIT)))
    return _FIT[0]


def staleness(S):
    """big-five leagues whose Understat match files trail the results: 9+ finished league matches (about a round)
    on ESPN's scoreboard after the league's newest Understat match. [] when every league is in step. The GAR view
    moves that league onto the FotMob stand-in (scripts/soccer_fm_gar.py overlay, Nov 26 2026); the stats view shows
    that league's FotMob stats instead (static/data/soccer-more/b<S>.json, scripts/soccer_more.py; Noah Nov 23 2026)"""
    today = dt.date.today().isoformat()
    out = []
    for lg in D.BIG5:
        try:
            d = D.us_league(lg, S) or {}
            us = max((str(m['t'])[:10] for m in d.get('matches', []) if m.get('res') and m.get('t')), default=None)
            # no Understat match at all this season (a lost cache during an outage): every finished match is missing
            cut = (dt.date.fromisoformat(us) + dt.timedelta(days=1)).isoformat() if us else f'{S - 1}-07-20'
            n = sum(1 for y in sorted({int(cut[:4]), int(today[:4])}) for r in (D.espn_year(lg, y) or [])
                    if r.get('hs') is not None and cut < r['day'] <= today)
            if n >= 9:
                out.append({'lg': lg, 'last': us, 'missing': n})
        except Exception as e:                           # a freshness check never stops the build
            print(f'staleness {lg}: {e!r}', file=sys.stderr)
    return out


def finish(S, out, cur):
    """a season file's rows once their values are set: GAR order and rank, market value, projections, p/90"""
    out.sort(key=lambda o: -o['gar'])
    for i, o in enumerate(out, 1):
        o['rk'] = i
    import soccer_mv as MV                               # estimated market value next to GAR (scripts/soccer_mv.py)
    MV.attach(S, out)
    proj_attach(S, out, league_share(S, out) if S == cur else None)   # pj / p3: data/soccer_proj_fit.json
    rate_attach(S, out)                                  # pg90 reads ARKSVAR and age (proj_attach)


def write(rows, F, ts, all_seasons=False):
    prep(rows, F['shrink'])
    by = defaultdict(list)
    for r in rows:
        by[r['S']].append(r)
    LS = league_strength()
    cur = D.current_season()
    # the fringe line (players under 900 minutes, every season): GAR's line before, still the input of the fits
    # trained on it (gar_fringe)
    F['replFringe'] = {}
    for pos in ('GK', 'D', 'M', 'F'):
        fr = [r for r in rows if r['pos'] == pos and 90 <= r['min'] < 900]
        F['replFringe'][pos] = round(sum((value(r, F) + lg_adj(r, F, LS)) * r['min'] for r in fr) / max(1, sum(r['min'] for r in fr)), 4)
    # replacement, by position: the regulars of each finished league-season's bottom three sides, less the ones that
    # collapsed
    F['repl'] = repl_line(rows, F, LS, cur) or dict(F['replFringe'])
    _FIT[:] = [F]
    os.makedirs(SDIR, exist_ok=True)
    for S, rs in sorted(by.items()):
        if not all_seasons and S != cur:
            continue
        out = []
        for r in rs:
            if r['min'] < 90:
                continue
            v, gar = gar_of(r, F, LS)
            repl = repl_of(r, F)
            o = {'p': r['p'], 'n': r['n'], 'team': r['team'], 'lg': r['lg'], 'pos': r['pos'], 'role': r.get('role'), 'mp': r['mp'], 'min': r['min'],
                 'g': r['g'], 'a': r['as'], 'npxg': round(r['x'] - r['pen'], 2), 'xa': round(r['xA'], 2),
                 'xg': round(r['x'], 2), 'sh': r.get('sh', 0), 'kp': r['kp'], 'ch': round(r['ch'], 2), 'bu': round(r['bu'], 2),
                 'st': r['start'], 'onxgd': round((r['xf'] - r['xa']) / max(r['min'], 1) * 90, 2),
                 'v90': round(v, 3), 'gar': round(gar, 2), 'par': round(gar * F['ptsPerGoal'], 2),
                 'gar90': round((v - repl), 3), 'lgx': round(lg_adj(r, F, LS) * r['min'] / 90, 2)}
            for f_ in F['feats']:
                o['c_' + f_] = round(F['w'][f_] * r[f_] * r['min'] / 90, 2)
            out.append(o)
        for o in out:
            c = {f_: o.pop('c_' + f_, 0) for f_ in FEATS}
            o['off'] = round(sum(c[f_] for f_ in ('onf', 'npxg', 'xas', 'bup', 'orp')), 2)
            o['def'] = round(sum(c[f_] for f_ in ('ona', 'gk', 'drp')), 2)
            o['oth'] = round(c['rel'] + o.pop('lgx'), 2)          # on-off and league strength
        games = max([r['mp'] for r in rs] or [1])
        # predictive badges (scripts/soccer_badges.py; backtest scripts/soccer_badge_backtest.py): pool and badge at
        # 900 minutes, this season scaled to the matches played like the board's "qualified"
        import soccer_badges as B
        bd = B.badges([r for r in rows if r['S'] == S], S, 900 if S != cur else max(270, round(900 * min(1, games / 38))))
        for o in out:
            if o['p'] in bd:
                o['bdg'] = bd[o['p']]
        import soccer_sv as ARKSV                           # ARKSV / ARKSVAR: the season-only value (scripts/soccer_sv.py)
        ARKSV.attach(S, rows, out, LS)
        # a league Understat trails moves onto FotMob (scripts/soccer_fm_gar.py: minutes to date, GAR and ARKSV at the
        # frozen rate blended with FotMob's estimate); nothing moves once Understat is back in step
        stale = staleness(S) if S == cur else []
        fmg = {}
        if stale:
            try:
                import soccer_fm_gar as FG
                fmg = FG.overlay(S, out, stale, F, ARKSV._fit(), LS)
            except Exception as e:                       # the stand-in never stops the build
                print(f'fotmob stand-in skipped: {e!r}', file=sys.stderr)
            games = max([games] + [o['mp'] for o in out])
        finish(S, out, cur)
        import soccer_mv as MV
        J = {'season': S, 'label': f'{S - 1}-{S % 100:02d}', 'games': games,
             'asof': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'players': out,
             'mv': MV.meta(S), 'stale': stale}
        if fmg:
            J['fmg'] = fmg                               # leagues on the FotMob stand-in: {lg: {us, fm matches, rows}}
        txt = json.dumps(J, separators=(',', ':'), allow_nan=False)
        open(os.path.join(SDIR, f'{S}.json'), 'w').write(txt)
        if S == cur:
            top = {'asof': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'season': S, 'current': S,
                   'seasons': [{'season': x, 'label': f'{x - 1}-{x % 100:02d}'} for x in sorted(by, reverse=True)],
                   'repl': F['repl'], 'feats': F['feats'], 'w': F['w'],
                   'ptsPerGoal': F['ptsPerGoal'], 'players': out[:300]}
            json.dump(top, open(OUT, 'w'), separators=(',', ':'), allow_nan=False)
            # a league on the FotMob stand-in: the backup watch reads its minutes and blended value too
            backup(rows, F, S, over={(o['p'], o['lg'], o['team']): o for o in out if o.get('fm')} if fmg else None)
    json.dump(F, open(FIT, 'w'), indent=1, allow_nan=False)


# ---------------------------------------------------------------- projection (scripts/soccer_proj_research.py)
PROJ_FIT = os.path.join(ROOT, 'data', 'soccer_proj_fit.json')
PROJ_K, PROJ_A0 = 900, 26
PROJ_COLS = ['one', 'g0', 'p1', 'lm0', 'a', 'a2', 'am', 'd', 'm', 'fw', 'ad', 'am_', 'af', 'ps1', 'v', 'vm']


def age_on(S, dob):
    """age on Sep 1 of the season's first year"""
    return (dt.date(S - 1, 9, 1) - dt.date.fromisoformat(dob[:10])).days / 365.25


def proj_dobs():
    """Understat id -> Transfermarkt birth date (the soccer_mv link; this season's new links from scripts/soccer_mv.py)"""
    try:
        L = D.load(MV_LINK)
    except OSError:
        return {}
    out = {u: L['dob'].get(str(t)) for u, t in L['p'].items() if L['dob'].get(str(t))}
    try:
        C = D.load(os.path.join(HERE, 'data', 'soccer_mv_cur.json.gz'))
        out.update({u: d for u, d in (C.get('dob') or {}).items() if d and u not in out})
    except (OSError, ValueError):
        pass
    return out


def proj_x(mn, g, pos, age, prior, f, sv=0.0, lv=0.0):
    """projection inputs: minutes and GAR so far in the season, position, age, prior = [min, GAR] of S-1 then S-2,
    f = share of the league's season played, sv = ARKSVAR of S-1 and S-2 summed (ps1: the season-only value of the two
    seasons before, pooled and shrunk like the GAR prior; scripts/research/ctx_nov27/soccer T2a)"""
    m0, g0 = mn / f, g / f
    P = (prior[1] + prior[3]) / (prior[0] + prior[2] + PROJ_K) * 90
    a = age - PROJ_A0
    d, m, fw = pos == 'D', pos == 'M', pos == 'F'
    return [1.0, g0, P * m0 / 90, math.log1p(m0), a, a * a / 10, a * m0 / 900, d, m, fw, a * d, a * m, a * fw,
            sv / (prior[0] + prior[2] + PROJ_K) * m0, lv, lv * m0 / 900]


def ln_values(out):
    """{player: ln market value less the mean of the season's players who have one}; no value on file = left out (0)"""
    lv = {o['p']: math.log(o['mv']) for o in out if o.get('min') and o.get('mv')}
    mv0 = sum(lv.values()) / len(lv) if lv else 0.0
    return {p: v - mv0 for p, v in lv.items()}


def attach_age(S, out, dob=None):
    """age (years, two decimals): today for the current season, Jun 30 of the season's last year for past ones"""
    dob = proj_dobs() if dob is None else dob
    at = min(dt.date.today(), dt.date(S, 6, 30))
    for o in out:
        b = dob.get(o['p'])
        o.pop('age', None)
        if b:
            o['age'] = round((at - dt.date.fromisoformat(b[:10])).days / 365.25, 2)


def inject_ages():
    """--ages: write age into every season file from the birth dates on file"""
    dob = proj_dobs()
    for fn in sorted(os.listdir(SDIR)):
        path = os.path.join(SDIR, fn)
        d = json.load(open(path))
        attach_age(int(fn[:4]), d['players'], dob)
        open(path, 'w').write(json.dumps(d, separators=(',', ':'), allow_nan=False))
        print(fn, sum(1 for o in d['players'] if o.get('age') is not None), 'aged of', len(d['players']), flush=True)


def proj_attach(S, out, cur_f=None):
    """pj (GAR next season) and p3 (GAR over the next three) on a season file's players, from the season so far, the
    two season files before it, age and minutes. cur_f: {league: share of the season played} (None = a full season).
    A fit without garLine 'bottom3' was trained on the fringe line: it is fed GAR on that line and its pj / p3 are
    GAR over that line (rerun scripts/soccer_proj_research.py --snaps, then the fit, to move them)"""
    try:
        P = json.load(open(PROJ_FIT))
    except OSError:
        return
    gv = (lambda o: o['gar']) if P.get('garLine') == 'bottom3' else (lambda o: gar_fringe(o)[0])   # the fit's own line
    for o in out:
        for k in ('pj', 'p3', 'pjl', 'pjh', 'p3l', 'p3h'):
            o.pop(k, None)
    attach_age(S, out)
    if not os.path.exists(os.path.join(SDIR, f'{S - 2}.json')):    # fit on seasons with two before them on file
        return
    dob = proj_dobs()
    prev = []
    for k in (1, 2):
        m = defaultdict(lambda: [0, 0.0, 0.0])
        try:
            for o in json.load(open(os.path.join(SDIR, f'{S - k}.json')))['players']:
                m[o['p']][0] += o['min']; m[o['p']][1] += gv(o); m[o['p']][2] += o.get('svar') or 0.0
        except OSError:
            pass
        prev.append(m)
    tot = defaultdict(lambda: [0, 0.0])
    for o in out:
        tot[o['p']][0] += o['min']; tot[o['p']][1] += gv(o)
    longest = {}
    for o in out:
        if o['min'] > longest.get(o['p'], (0, None))[0]:
            longest[o['p']] = (o['min'], o)

    def coef(grid, f):
        f = min(max(f, grid[0]['f']), 1.0)
        for a, b in zip(grid, grid[1:]):
            if f <= b['f']:
                w = (f - a['f']) / (b['f'] - a['f'])
                return [u + (v - u) * w for u, v in zip(a['live'], b['live'])]
        return grid[-1]['live']
    lv = ln_values(out)
    for o in out:
        if o['p'] not in dob:
            continue
        mn, g = tot[o['p']]
        lo = longest[o['p']][1]
        f = max((cur_f or {}).get(lo['lg'], 1.0), 0.05)
        p1, p2 = prev[0].get(o['p'], [0, 0.0, 0.0]), prev[1].get(o['p'], [0, 0.0, 0.0])
        pr = p1[:2] + p2[:2]
        x = proj_x(mn, g, lo['pos'], age_on(S, dob[o['p']]), pr, f, p1[2] + p2[2], lv.get(o['p'], 0.0))
        for key, tgt in (('pj', '1y'), ('p3', '3y')):
            c = coef(P[tgt]['grid'], f)
            o[key] = round(sum(u * v for u, v in zip(c, x)), 1)
            proj_range(o, key, tgt, f)


PCTL_FIT = os.path.join(ROOT, 'data', 'soccer_proj_pctl.json')
_PCTL = []


def proj_range(o, key, tgt, f):
    """P20 / P80 around pj or p3 (o[key + 'l'], o[key + 'h']): the held-out residual quantiles in 5 bins of the
    projection at the nearest season share f (data/soccer_proj_pctl.json, scripts/research/port_nov23/soccer/pctl.py;
    leave-one-season-out coverage 1Y .200 / .800, 3Y .201 / .800, every share, position and season within its gate)"""
    if not _PCTL:
        try:
            _PCTL.append(json.load(open(PCTL_FIT)))
        except (OSError, ValueError):
            _PCTL.append(None)
    T = _PCTL[0]
    o.pop(key + 'l', None); o.pop(key + 'h', None)
    if not T or tgt not in T or o.get(key) is None:
        return
    g = min(T[tgt]['grid'], key=lambda x: abs(x['f'] - f))
    v = o[key]
    b = sum(1 for e in g['edges'] if v > e)
    o[key + 'l'] = round(v + g['q'][b][0], 1)
    o[key + 'h'] = round(v + g['q'][b][1], 1)


def league_share(S, out):
    """{league: share of the season played}: matches played / scheduled in Understat's league file (cached by the
    rows build), or clubs' matches so far (a club's most-used player's) over matches per club if that is more"""
    res = {}
    for lg in D.BIG5:
        d = D.us_league(lg, S)
        if d and d['matches']:
            res[lg] = sum(m['res'] for m in d['matches']) / len(d['matches'])
    tm = defaultdict(int)
    for o in out:
        tm[(o['lg'], o['team'])] = max(tm[(o['lg'], o['team'])], o['mp'])
    by = defaultdict(list)
    for (lg, _), n in tm.items():
        by[lg].append(n)
    for lg, v in by.items():                         # the larger: a stale league file trails the players' own matches
        res[lg] = max(res.get(lg, 0.0), min(1.0, sum(v) / len(v) / (34 if lg == 'ger.1' or (lg == 'fra.1' and S >= 2024) else 38)))
    return res


# ---------------------------------------------------------------- backup watch
BW_START = {'GK': 1, 'D': 4, 'M': 4, 'F': 2}      # a 4-4-2 / 4-3-3 shape: the most-used players at each spot start
BW_K, BW_MIN, BW_GAP = 900, 270, 0.05
BACKUP = os.path.join(ROOT, 'data', 'backup_soccer.json')


def backup(rows, F, S, over=None):
    """data/backup_soccer.json, the shape scripts/backup_watch.py writes: no depth charts for soccer, so the order is
    minutes this season within team and position (GK, D, M, F): the most-used are the starters, the next as many the
    2nd string, the next the 3rd. The grade is value a 90 above his position's fringe line (replFringe: the line the
    xGap fit was trained on) over this season and last (half weight), shrunk to it with BW_K minutes. A backup is listed when he beats the lowest-graded
    starter at his position by BW_GAP goals a 90 and has BW_MIN minutes. over: {(player, league, club): season-file row} for the leagues
    on the FotMob stand-in (soccer_fm_gar.overlay): this season's minutes, club and value a 90 come from it, and its
    players Understat never saw join their squads."""
    if over:
        have = {(r['p'], r['lg'], r['team']) for r in rows if r['S'] == S}       # a row a club: a player can have two
        hit = lambda r: over.get((r['p'], r['lg'], r['team'])) if r['S'] == S else None
        rows = [dict(r, min=hit(r)['min'], start=hit(r)['st'], vfm=hit(r)['v90']) if hit(r) else r for r in rows]
        rows += [{'p': o['p'], 'n': o['n'], 'team': o['team'], 'lg': o['lg'], 'pos': o['pos'], 'S': S, 'min': o['min'],
                  'start': o['st'], 'vfm': o['v90']} for k, o in over.items() if k not in have]
    past = defaultdict(lambda: [0.0, 0.0])                # player -> [weighted value-above-repl x minutes, weighted minutes]
    LS = league_strength()
    for r in rows:
        w = {S: 1.0, S - 1: 0.5}.get(r['S'])
        if w:
            v = r['vfm'] if 'vfm' in r else gar_of(r, F, LS)[0]
            past[r['p']][0] += w * (v - (F.get('replFringe') or F['repl'])[r['pos']]) * r['min']
            past[r['p']][1] += w * r['min']
    grade = {p: a / (m + BW_K) for p, (a, m) in past.items()}
    squads = defaultdict(list)
    for r in rows:
        if r['S'] == S:
            squads[(r['team'], r['pos'])].append(r)
    try:                                                  # ages for the xGap rank (scripts/backup_age.py)
        dob = proj_dobs()
    except Exception as e:
        print('backup watch ages:', e); dob = {}
    today = dt.date.today()
    age = lambda u: round((today - dt.date.fromisoformat(dob[u][:10])).days / 365.25, 1) if dob.get(u) else None
    try:                                                  # p/90 for the xGap fit's second gap (backup_age_fit.soccer_fit)
        pg = {o['p']: o.get('pg90') for o in json.load(open(os.path.join(SDIR, f'{S}.json')))['players']}
    except (OSError, ValueError, KeyError):
        pg = {}
    out = []
    for (team, pos), rs in squads.items():
        rs.sort(key=lambda r: -r['min'])
        n = BW_START[pos]
        st = rs[:n]
        if len(st) < n:
            continue
        low = min(st, key=lambda r: grade[r['p']])
        for i, r in enumerate(rs[n:3 * n]):
            g = grade[r['p']]
            if r['min'] >= BW_MIN and g - grade[low['p']] >= BW_GAP:
                out.append({'name': r['n'], 'team': team, 'lg': r['lg'], 'pos': pos, 'str': 2 if i < n else 3,
                            'g': round(g, 2), 'use': r['min'], 'age': age(r['p']),
                            'starter': {'name': low['n'], 'g': round(grade[low['p']], 2), 'use': low['min'], 'age': age(low['p'])},
                            'gap': round(g - grade[low['p']], 2),
                            'pgap': round(pg[r['p']] - pg[low['p']], 3) if pg.get(r['p']) is not None and pg.get(low['p']) is not None else None})
    out.sort(key=lambda o: -o['gap'])
    import backup_age
    backup_age.apply('soccer', out)                       # ranked by xGap: the gap two seasons on, with the age gap
    try:
        import photos
        photos.attach('soccer', out)     # Transfermarkt portrait and crest from the player board
    except Exception as e:
        print('backup watch photos:', e)
    json.dump({'season': S, 'label': f'{S - 1}-{S % 100:02d}', 'asof': dt.date.today().isoformat(), 'k': BW_K,
               'min': BW_MIN, 'gap': BW_GAP, 'w': [1.0, 0.5], 'rows': out}, open(BACKUP, 'w'), indent=0, allow_nan=False)
    depth(squads, grade, S)


DEPTH = os.path.join(ROOT, 'static', 'data', 'depth', 'soccer.json')


def depth(squads, grade, S):
    """static/data/depth/soccer.json for the depth chart tab (layouts/shortcodes/depthchart.html): every squad in the
    backup watch's order (league minutes this season within GK, D, M, F), twice as deep as the starting shape. A
    player is [name, grade, minutes, None, starts, percentile among his position's players with BW_MIN minutes]"""
    pool = defaultdict(list)
    for (team, pos), rs in squads.items():
        pool[pos] += [round(grade[r['p']], 2) for r in rs if r['min'] >= BW_MIN]
    srt = {k: sorted(v) for k, v in pool.items()}

    def pct(pos, g, m):
        L = srt.get(pos) or []
        if m < BW_MIN or len(L) < 2:
            return None
        import bisect
        lo, hi = bisect.bisect_left(L, g), bisect.bisect_right(L, g)
        return round(100 * ((lo + hi - 1) / 2) / (len(L) - 1))
    teams = defaultdict(dict)
    for (team, pos), rs in squads.items():
        teams[team][pos] = rs
    # tid is Understat's team id; crests are saved under ESPN ids (data/soccer_logos.json, scripts/soccer_logos.py)
    try:
        esp = json.load(open(os.path.join(ROOT, 'data', 'soccer_logos.json')))['espn']
    except (OSError, ValueError, KeyError):
        esp = {}
    out = []
    for team in sorted(teams):
        T = teams[team]
        any_ = next(iter(T.values()))[0]
        ss = []
        for pos in ('GK', 'D', 'M', 'F'):
            rs = [r for r in T.get(pos, []) if r['min'] > 0][:2 * BW_START[pos]]
            if rs:
                ss.append([pos, [[r['n'], round(grade[r['p']], 2), r['min'], None, f"{r.get('start') or 0} st", pct(pos, round(grade[r['p']], 2), r['min'])] for r in rs]])
        out.append({'t': team, 'n': team, 'logo': f"/img/soccer/{esp[team]}.png" if esp.get(team) else None, 'grp': D.NAME.get(any_['lg'], any_['lg']),
                    'units': [{'u': '', 's': ss}]})
    os.makedirs(os.path.dirname(DEPTH), exist_ok=True)
    json.dump({'sport': 'soccer', 'season': S, 'label': f'{S - 1}-{S % 100:02d}', 'asof': dt.date.today().isoformat(),
               'grade': 'GAR/90', 'use': 'min', 'fmt': 2, 'min': BW_MIN, 'k': BW_K, 'teams': out},
              open(DEPTH, 'w'), separators=(',', ':'), allow_nan=False)


def current():
    F = json.load(open(FIT))
    S = D.current_season()
    old = [r for r in D.load(ROWS) if r['S'] < S]          # finished seasons are frozen in ROWS (re-run --fit each summer)
    rows = old + build_rows(S, S)
    segs = load_segs()
    segs[S] = segments(S)
    rapm(rows, [S], segs)
    sv_rapm(rows, segs, [S])
    write(rows, F, None)


def roles_backfill():
    """--roles: each frozen row's functional role (ROLE_US of its modal Understat starting position) from the cached
    match line-ups, and the collapsed sides of every finished season (COLL)"""
    rows = D.load(ROWS)
    cnt = defaultdict(Counter)
    for S in sorted({r['S'] for r in rows}):
        for lg in D.BIG5:
            d = D.us_league(lg, S)
            for mt in (d or {}).get('matches', []):
                if not mt['res']:
                    continue
                m = D.us_match(mt['id'])
                if not m:
                    continue
                for s_ in 'ha':
                    tid = str(mt['hid'] if s_ == 'h' else mt['aid'])
                    for r in m['ro'][s_]:
                        if int(f(r.get('positionOrder'))) < 17 and r.get('position') not in (None, 'Sub'):
                            cnt[(lg, S, tid, str(r['player_id']))][r['position']] += 1
    n = 0
    for r in rows:
        c = cnt.get((r['lg'], r['S'], str(r['tid']), str(r['p'])))
        r['role'] = ROLE_US.get(c.most_common(1)[0][0]) if c else None
        n += r['role'] is not None
    D.save(ROWS, rows)
    print('roles on', n, 'of', len(rows), 'rows; collapsed sides', len(collapsed(D.current_season())), flush=True)


def sv_rapm(rows, segs, seasons):
    """the season-only xG plus-minus (sorp / sdrp) that ARKSV reads (scripts/soccer_sv.py)"""
    import soccer_sv as ARKSV
    F = ARKSV._fit()
    if F:
        ARKSV.season_rapm(rows, segs, seasons, F['rapmLam'])


def inject_badges():
    """--badges: recompute the badges in every written season file (static/data/soccer-war/<season>.json) from its
    own lines, leaving the rest of the file (market values, faces) as it is"""
    import soccer_badges as B
    cur = D.current_season()
    for fn in sorted(os.listdir(SDIR)):
        S = int(fn[:4])
        path = os.path.join(SDIR, fn)
        d = json.load(open(path))
        rows = [{'p': o['p'], 'S': S, 'n': o['n'], 'pos': o['pos'], 'lg': o['lg'], 'team': o['team'], 'min': o['min'],
                 'g': o['g'], 'x': o['xg'], 'pen': 0, 'xA': o['xa'], 'kp': o['kp'], 'bu': o['bu'], 'ch': o['ch'],
                 'sh': o['sh'], 'gks': 0} for o in d['players']]
        games = d.get('games') or 38
        bd = B.badges(rows, S, 900 if S != cur else max(270, round(900 * min(1, games / 38))))
        for o in d['players']:
            o.pop('bdg', None)
            if o['p'] in bd:
                o['bdg'] = bd[o['p']]
        open(path, 'w').write(json.dumps(d, separators=(',', ':'), allow_nan=False))
        print(S, sum(1 for o in d['players'] if o.get('bdg')), 'players with badges', flush=True)


# predictive value a 90 (pg90, the board's p/90): Marcel over this season and the two before (weights RATE_W, minutes / 90
# as exposure) of ARKSV (season-only value, soccer_sv.py, GAR scale) rather than GAR (GAR's xG plus-minus already spans
# S-2..S, so pooling GAR counted old seasons twice), shrunk toward the position's ARKSV mean of regulars by RATE_K 90s, less
# RATE_AGE a year over 29. Metric audit Nov 24 2026 (scripts/research/metric_audit_nov24/soccer/audit.py, P4): season n
# value x n+1 minutes -> n+1 team GD a match, every grid value chosen leave-one-pair-out (11 pairs 2015-26, same pick in
# every fold), pooled R2 .634 -> .650 (t 5.7, 11/11 pairs), player r vs next season's ARKSV a 90 .690 -> .718.
# Before: GAR, K F5 M5 D10 GK640, no age term (scripts/rate_metrics_research.py)
RATE_W, RATE_K = (1, .5, .25), {'F': 2.5, 'M': 2.5, 'D': 5, 'GK': 320}
RATE_MU = {'F': .0944, 'M': .063, 'D': .0462, 'GK': .0379}     # ARKSV a 90 of regulars (900+ min), 2014-15 .. 2025-26
RATE_AGE, RATE_AGE0 = .008, 29
_RATE_PRIOR = {}


PG_CAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'soccer_pg90_cal.json')


def _season_rate(S):
    """{player: [ARKSVAR, 90s, GAR offense, GAR defense]} from a written season file (both clubs pooled)"""
    if S not in _RATE_PRIOR:
        acc = {}
        try:
            for o in json.load(open(os.path.join(SDIR, f'{S}.json')))['players']:
                if o.get('min') and o.get('svar') is not None:
                    a = acc.setdefault(o['p'], [0.0, 0.0, 0.0, 0.0]); a[0] += o['svar']; a[1] += o['min'] / 90
                    a[2] += o.get('off') or 0.0; a[3] += o.get('def') or 0.0
        except OSError:
            pass
        _RATE_PRIOR[S] = acc
    return _RATE_PRIOR[S]


def rate_attach(S, out):
    """pg90 on a season's players: this season (as written in out, ARKSV attached) plus the S-1 and S-2 files.
    Round 2 (Nov 28 2026, scripts/research/pwar_nov28/soccer.py -> data/soccer_pg90_cal.json): the Marcel SV rate (kept as
    pg0) is put on next season's ARKSV a 90 with the Marcel GAR offense and defense a 90 (1 / .5 / .25, 5 90s at 0) as their
    own terms and age hinges at 29 by position: next-season ARKSV a 90 error t -9.56 against pg0 alone, time split -6.81,
    10 of 10 seasons (positional aging alone t -7.19, the components alone -7.68; minutes share failed the split, -1.28).
    Dec 23 2026 (scripts/research/flagship_dec23/): ln of his market value less the season's mean as a term (mv, the season
    file's Transfermarkt value: Jul 1 after a finished season, today's in this one; none on file = the mean): error t -11.23,
    split -9.64, 9 of 9 seasons, next season's club goal difference R2 .6325 to .6598. So it runs after soccer_mv.attach"""
    try:
        cal = json.load(open(PG_CAL))
    except (OSError, ValueError):
        cal = None
    cur = {}
    for o in out:
        if o.get('min') and o.get('svar') is not None:
            a = cur.setdefault(o['p'], [0.0, 0.0, 0.0, 0.0]); a[0] += o['svar']; a[1] += o['min'] / 90
            a[2] += o.get('off') or 0.0; a[3] += o.get('def') or 0.0
    prev = [_season_rate(S - 1), _season_rate(S - 2)]
    lv = ln_values(out)
    for o in out:
        pos = o.get('pos') or 'M'
        K = RATE_K.get(pos, 2.5)
        num, den = K * RATE_MU.get(pos, .063), K
        on = od = n90 = 0.0
        for w, src in zip(RATE_W, [cur] + prev):
            h = src.get(o['p'])
            if h:
                num += w * h[0]; den += w * h[1]; on += w * h[2]; od += w * h[3]; n90 += w * h[1]
        age = o.get('age')
        pg0 = num / den - (RATE_AGE * max(age - RATE_AGE0, 0) if age is not None else 0.0)
        if not cal:
            o['pg90'] = round(pg0, 3); continue
        a0 = cal.get('age0', 29)
        v = {'pg': pg0, 'off': on / (n90 + cal['mk']), 'def': od / (n90 + cal['mk'])}
        for ps in ('F', 'M', 'D', 'GK'):
            v['o' + ps] = max(0, age - a0) * (pos == ps) if age else 0.0
            v['u' + ps] = max(0, a0 - age) * (pos == ps) if age else 0.0
        v['mv'] = lv.get(o['p'], 0.0)
        o['pg0'] = round(pg0, 3)
        o['pg90'] = round(cal['c'][0] + sum(c * v[k] for c, k in zip(cal['c'][1:], cal['cols'])), 3)


def inject_rate():
    """--rate: recompute pg90 in every written season file"""
    for fn in sorted(os.listdir(SDIR)):
        S = int(fn[:4])
        path = os.path.join(SDIR, fn)
        d = json.load(open(path))
        rate_attach(S, d['players'])
        open(path, 'w').write(json.dumps(d, separators=(',', ':'), allow_nan=False))
        print(S, len(d['players']), flush=True)


def inject_proj():
    """--proj: recompute pj / p3 in every written season file, oldest first (each reads the two before it)"""
    cur = D.current_season()
    for fn in sorted(os.listdir(SDIR)):
        S = int(fn[:4])
        path = os.path.join(SDIR, fn)
        d = json.load(open(path))
        proj_attach(S, d['players'], league_share(S, d['players']) if S == cur else None)
        open(path, 'w').write(json.dumps(d, separators=(',', ':'), allow_nan=False))
        print(S, sum(1 for o in d['players'] if o.get('pj') is not None), 'projected of', len(d['players']), flush=True)


if __name__ == '__main__':
    if '--badges' in sys.argv:
        inject_badges()
    elif '--ages' in sys.argv:
        inject_ages()
    elif '--rate' in sys.argv:
        inject_rate()
    elif '--proj' in sys.argv:
        inject_proj()
    elif '--roles' in sys.argv:
        roles_backfill()
    elif '--fit' in sys.argv:
        fit()
    elif '--backup' in sys.argv:                      # from the cached rows, no pull
        F = json.load(open(FIT)); rows = D.load(ROWS); prep(rows, F['shrink'])
        backup(rows, F, D.current_season())
    else:
        current()
