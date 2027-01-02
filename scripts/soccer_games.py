#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Soccer game projections for the SOCCER ARKBOARD (data/soccer_games.json), and the model behind them
(data/soccer_games_fit.json).

    python3 scripts/soccer_games.py           # upcoming matches, power rankings, league and European cup odds (numpy)
    python3 scripts/soccer_games.py --hist    # join ESPN, football-data.co.uk and Understat into scripts/soccer_games_hist.json.gz
    python3 scripts/soccer_games.py --fmxg [lg]  # add FotMob xG (D.FMX_LG, or one league) to the frozen history in place
    python3 scripts/soccer_games.py --xg-source  # record which xG the fit saw and which is served (xgSource in the fit)
    python3 scripts/soccer_games.py --fit     # tune, walk-forward backtest against the closing 1X2 price, refit

Data: ESPN (every match since 2005 in 37 competitions: the big five leagues, their second tiers, the twelve other
European leagues with clubs in the UEFA cups, the UEFA cups and their qualifying rounds, MLS and the domestic
cups), FotMob (the Swiss league after ESPN dropped it in Sep 2025, Poland and Czechia since 2010-11; club ids tied
to ESPN's through the UEFA cups, scripts/data/soccer_fm_map.json), football-data.co.uk (shots and the closing 1X2
and over/under prices in 16 of those leagues; closing 1X2 in 7 more, which rate clubs only inside their own league),
Understat (expected goals for every big-five match since 2014-15), FotMob (team expected goals in twelve more leagues
since 2020-21: D.FMX_LG).

The page shows the big five plus D.SHOWN (13 more top flights at or near the Danish Superliga's level): tables and
season odds (SPLIT for the leagues that split into groups), matches, and every club in the power rankings.

The ratings: every club has an attack and a defence (log goals a match), relative to its league, and every league a
strength, shared by its clubs in every cross-league match (the European cups, the domestic cups between tiers) and
carried with a club when it moves up or down. Expected goals for the home side:
    log lambda_h = m + env + home + (s[L_h] + a_h) - (s[L_a] + d_a)
where env is the league's goal environment (the two leagues' mean in a cross-league match), home the competition's
home edge (none at a neutral venue), s the league strength (cancels in a league match). After each match every
term moves by its learning rate times the Poisson score (goals - expected), so every opponent counts at its own
strength; clubs are pulled part of the way back to their league's mean each summer and learn faster in a season's
first matches and after a move. The same ratings on Understat's expected goals (big five) blend into attack and
defence at a tuned weight; FotMob's xG stands in for Understat's in D.FMX_LG (Oct 2026 edge sweep: those leagues'
held-out 2024-26 log loss -.0012 a match, t -3.0; scripts/soccer_fmxg_research.py). Before kickoff, each side's expected goals move by a tuned share of half the gap in log
top-18 squad market value (Transfermarkt), the one non-market input that passed the Oct 2026 source sweep. Big five
and UEFA matches also move by the value of players out injured or suspended (Transfermarkt spells begun in the
last 3 weeks, scripts/soccer_tm_injuries.py). Win, draw and loss: Dixon-Coles (a Poisson score matrix with the low scores corrected
by rho). Each input and setting stays only if it lowers walk-forward log loss on 2013-22 and 2023-27 doesn't
disagree (see fit()).

Projected goals and over/under: the 1X2 prices behind the market ratings fix the gap between the sides, not how many
goals they share, so the projected total comes from market totals ratings (Ratings.total): a league term and a lean
for every club, learned from the closing over/under 2.5 price of earlier league matches in football-data's 16
leagues, on top of .77 of the model's own log total. The split between the sides stays the game model's. Where no
over/under close has been seen the total is the model's, at the league's scoring level (level()).
"""
import datetime as dt
import json
import math
import os
import re
import sys
import time
import unicodedata
from collections import defaultdict, Counter
from zoneinfo import ZoneInfo

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import soccer_data as D

ROOT = os.path.dirname(HERE)
HIST = os.path.join(HERE, 'soccer_games_hist.json.gz')     # outside data/: Hugo would load it on every build
NAMES = os.path.join(HERE, 'data', 'soccer_teams.json.gz')
FIT = os.path.join(ROOT, 'data', 'soccer_games_fit.json')
OUT = os.path.join(ROOT, 'data', 'soccer_games.json')
WF = os.path.join(HERE, 'data', 'games_wf', 'soccer.json.gz')
FIRST_YEAR = 2005
SCORE_FROM, TUNE, HOLD_FROM = 2013, (2013, 2022), 2023
SCORED = set(D.BIG5) | {'uefa.champions', 'uefa.europa', 'uefa.europa.conf'}
M0 = math.log(1.35)
SUBS = {'x': ('hx', 'ax'), 'm': ('mh', 'ma'), 's': ('hsg', 'asg'), 'n': ('nh', 'na')}
# tuned on 2013-22 (fit() rewrites data/soccer_games_fit.json; these are its starting point and the live fallback)
P0 = {'k': 0.02592, 'kl': 0.00346, 'ke': 2e-05, 'kh': 0.0012, 'car': 1.0, 'boost': 1.5, 'nb': 9, 'rho': -0.04,
      'prom': 0.0, 'cup': 0.36, 'kx': 0.1106, 'carx': 1.0, 'wx': 0.108, 'km': 0.128, 'carm': 1.0, 'wm': 1.0,
      'ks': 0.03, 'cars': 1.0, 'ws': 0.0, 'rest': 0.0, 'sp': 1.0, 'mv': 0.0317,
      'kn': 0.128, 'carn': 1.0, 'wn': 1.0, 'av': 0.35, 'r45': -0.02, 'trel': 0.77, 'tkt': 0.03, 'tkb': 0.06}
# trel, tkt, tkb: the market totals ratings (Ratings.total). Set on 2020-21 and 2021-22, pre-registered, one pass on
# 2022-23 to 2025-26 (scripts/research/soccer_nov13): over 2.5 log loss .68265 -> .67531 against the model's total at
# the league's level (21,763 matches in 16 leagues, t -8.9 by match day, 4 of 4 seasons; big five -.0020, t -2.5;
# the other eleven -.0099, t -8.7; the close .67168). The club leans add -.0004 (t -2.6) over the league term alone
# r45 (Nov 1 2026, scripts/rest_research.py): a club 4-5 days off its last match in any competition (mostly after a
# Champions League Tuesday or Wednesday) is .02 log goals worse each way (both sides' lambdas). Pre-registered band;
# in the model on top of everything else, log loss 2013-22 -.00019 a match (t -2.2 by day), 2023-27 -.00027 (t -1.7),
# big five 2023-27 -.00035 (t -2.1). -.04 / -.06 gain less held out. The close misses it too (result minus close,
# tune t -2.3, held t -3.0). <= 3 days off (Thursday Europa League, holiday rounds) is no worse than a week off in
# the model, and the close overprices it (clubs on <= 3 days beat it, held t +3.3); r3 either sign fails
MVF = os.path.join(HERE, 'data', 'soccer_squad_mv.json.gz')
TMAPI = 'https://tmapi-alpha.transfermarkt.technology'
ET = ZoneInfo('America/New_York')
FMX_BUDGET = 300          # seconds of new FotMob match pages a run may fetch, all leagues together
US_BEHIND = 9             # finished big-five matches past Understat's newest before FotMob's xG stands in
# the FotMob stand-in stays on under the ship bar (Dec 26 2026): it replaces an input the weights were fit on with xG on
# every match (an outage fix, Noah's Dec 15 call), and with it off the big five would be served with no xG at all
FM_STANDIN = True
US_STANDIN = {}           # league -> {last Understat day, matches behind, FotMob rows joined} (this run)


def lday(r):
    """a match's US Eastern date (the slate's days and the rest gaps). 'day' is ESPN's UTC date, where an MLS evening
    kickoff (7:30 or 10:30 pm ET) falls on the next day (47% of MLS matches): the r45 band read off UTC dates was wrong
    for 5.9% of MLS club-matches. European kickoffs fall on the same date either way."""
    d = r.get('ld')
    if d is None:
        t = r.get('t') or ''
        hm = t[11:16] if len(t) >= 16 else t[:5]
        d = r['day']
        if len(hm) == 5 and hm[2] == ':' and hm < '06:00':
            d = dt.datetime.fromisoformat(f"{r['day']}T{hm}+00:00").astimezone(ET).date().isoformat()
        r['ld'] = d
    return d


# ---------------------------------------------------------------- names and joins
def nkey(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z0-9 ]', ' ', s)
    drop = {'fc', 'cf', 'afc', 'sc', 'ac', 'as', 'ss', 'us', 'sv', 'vfl', 'vfb', 'tsg', 'fsv', 'rcd', 'ud', 'cd', 'sd',
            'rc', 'real', 'club', 'de', 'calcio', 'the', 'and', 'united', 'city', 'town', 'hotspur', 'olympique', 'stade',
            '1', '1899', '04', '05', '09', '1846', '1860', '1907', '1910', '1913', '1919', 'bc', 'ogc', 'hsc', 'sco', 'losc'}
    return ' '.join(w for w in s.split() if w not in drop)


def name_sim(x, y):
    a, b = set(nkey(x).split()), set(nkey(y).split())
    if not a or not b:
        return 0.0
    if nkey(x) == nkey(y):
        return 1.0
    j = len(a & b) / len(a | b)
    pre = any(u[:4] == v[:4] for u in a for v in b if len(u) >= 4 and len(v) >= 4)
    return max(j, 0.5 if pre else 0.0)


def join_side(espn, other, day_key, score_key, name_keys, tol=2):
    """map another source's team names to ESPN ids by voting over matches that agree on day (+-tol) and score, then
    join each row to its ESPN match; returns {espn match id: other row}"""
    by_day = defaultdict(list)
    for e in espn:
        by_day[e['day']].append(e)
    votes = defaultdict(Counter)
    for o in other:
        d0 = dt.date.fromisoformat(o[day_key])
        sc = score_key(o)
        for k in range(-tol, tol + 1):
            for e in by_day.get((d0 + dt.timedelta(days=k)).isoformat(), []):
                if (e.get('hs'), e.get('as')) == sc and sc[0] is not None:
                    w = 1.0 + name_sim(o[name_keys[0]], e['hn']) + name_sim(o[name_keys[1]], e['an'])
                    votes[o[name_keys[0]]][e['h']] += w
                    votes[o[name_keys[1]]][e['a']] += w
    nm = {n: c.most_common(1)[0][0] for n, c in votes.items() if c}
    idx = defaultdict(list)
    for e in espn:
        idx[(e['h'], e['a'])].append(e)
    out = {}
    for o in other:
        h, a = nm.get(o[name_keys[0]]), nm.get(o[name_keys[1]])
        if not h or not a:
            continue
        d0 = dt.date.fromisoformat(o[day_key])
        best = None
        for e in idx.get((h, a), []):
            dd = abs((dt.date.fromisoformat(e['day']) - d0).days)
            if dd <= 3 and (best is None or dd < best[0]):
                best = (dd, e)
        if best:
            out[best[1]['id']] = o
    return out, nm


# ---------------------------------------------------------------- history
PRIORITY = {lg: i for i, lg in enumerate(D.LEAGUES)}


FMMAP = os.path.join(HERE, 'data', 'soccer_fm_map.json')


def fm_map(S0, S1):
    """FotMob club id -> ESPN id, from the matches both list (the UEFA cups and their qualifiers, and the Swiss league
    while ESPN carried it): votes from matches on the same day (+-1) with the same score, weighted up by name
    likeness; a club maps when its best ESPN id has at least twice the votes of the next. Frozen in
    scripts/data/soccer_fm_map.json; live runs add this season's votes."""
    try:
        known = json.load(open(FMMAP))
    except (OSError, ValueError):
        known = {}
    votes = defaultdict(Counter)
    for S in range(S0, min(S1, D.current_season()) + 1):
        es, fs = [], []
        for lg in list(D.FM_EURO) + ['sui.1']:
            if lg == 'sui.1' and S >= D.FM_FROM['sui.1']:
                continue
            for y in (S - 1, S):
                es += [r for r in D.espn_year(lg, y) if r.get('hs') is not None and D.season_of(r['day'], lg) == S]
            fs += [r for r in D.fm_season(lg, S) if r.get('hs') is not None]
        by = defaultdict(list)
        for e in es:
            by[(e['day'], e['hs'], e['as'])].append(e)
        for f in fs:
            d0 = dt.date.fromisoformat(f['day'])
            for k in (-1, 0, 1):
                for e in by.get(((d0 + dt.timedelta(days=k)).isoformat(), f['hs'], f['as']), []):
                    sh, sa = name_sim(f['hn'], e['hn']), name_sim(f['an'], e['an'])
                    if sh + sa == 0:
                        continue
                    votes[f['h']][e['h']] += 1 + sh + sa
                    votes[f['a']][e['a']] += 1 + sh + sa
    out = dict(known)
    for f, c in votes.items():
        top = c.most_common(2)
        if top[0][1] >= 2 and (len(top) == 1 or top[0][1] >= 2 * top[1][1]):
            out[f] = top[0][0]
    return out


def fm_rows(y0, y1, mp):
    """FotMob's league seasons that ESPN lacks (D.FM_LG from D.FM_FROM), club ids swapped to ESPN's where known"""
    rows = []
    for lg in D.FM_LG:
        for S in range(max(y0, D.FM_FROM[lg]), min(y1 + 2, D.current_season() + 1)):
            for r in D.fm_season(lg, S):
                r = dict(r, h=mp.get(r['h'], r['h']), a=mp.get(r['a'], r['a']))
                r['hab'], r['aab'] = abbr(r['hn']), abbr(r['an'])
                rows.append(r)
    return rows


def abbr(n):
    w = [x for x in re.sub(r'[^A-Za-z ]', ' ', unicodedata.normalize('NFKD', n or '').encode('ascii', 'ignore').decode()).split()
         if x.lower() not in ('fc', 'fk', 'sk', 'ks', 'bk', 'if', 'ac', 'sc', 'cf', 'club', 'de', 'and')]
    if not w:
        return (n or '?')[:3].upper()
    return (w[0][:3] if len(w) == 1 or len(w[0]) >= 5 else w[0][:1] + w[1][:2]).upper()


def all_espn(y0, y1, fresh=False):
    rows = []
    for y in range(y0, y1 + 1):
        for lg in D.LEAGUES:
            if lg not in D.NO_ESPN:
                rows += D.espn_year(lg, y, fresh=fresh and y >= y1 - 1)
    # Switzerland: ESPN to 2024-25, FotMob after
    rows = [r for r in rows if not (r['lg'] in D.FM_FROM and D.season_of(r['day'], r['lg']) >= D.FM_FROM[r['lg']])]
    mp = fm_map(max(2012, y0), y1 + 1)
    rows += fm_rows(y0, y1, mp)
    seen, out = {}, []
    for r in sorted(rows, key=lambda r: PRIORITY[r['lg']]):
        k = (r['day'], r['h'], r['a'])
        if k in seen:
            continue
        seen[k] = 1
        out.append(r)
    out.sort(key=lambda r: (r['t'] or r['day'], r['id']))
    return out


def attach(rows, fresh=False):
    """football-data prices and shots, Understat xG, on each ESPN row (by league season)"""
    by = defaultdict(list)
    for r in rows:
        if r.get('hs') is not None:
            by[(r['lg'], D.season_of(r['day'], r['lg']))].append(r)
    n_fd = n_us = n_fx = n_fb = 0
    # one FotMob match-page budget for the whole run: 240 s for each of the 13 league seasons was up to 52 minutes,
    # past the workflow's 30 (the rest come on the next run, as before)
    fx_end = time.time() + FMX_BUDGET
    for (lg, S), es in sorted(by.items()):
        if lg in D.FD_DIV or lg in D.FD_NEW:
            fd = [o for o in D.fd_season(lg, S, fresh=fresh) if o['hs'] is not None]
            j, _ = join_side(es, fd, 'day', lambda o: (o['hs'], o['as']), ('h', 'a'))
            em = {e['id']: e for e in es}
            for mid, o in j.items():
                e = em[mid]
                if lg in D.FD_NEW:
                    # the one-file-a-country closes only score the model (as 'nc'): as market ratings they made the
                    # held-out European matches worse (Oct 2026: +.0035 log loss a match, 2023-26)
                    if o.get('pc') or o.get('bc') or o.get('ac'):
                        e['nc'] = o.get('pc') or o.get('bc') or o.get('ac')
                    continue
                for k in ('pc', 'bc', 'ac', 'po', 'bfo', 'ao', 'bo', 'b365', 'ouc', 'oubc', 'ouac', 'ouo', 'oua', 'oubb', 'hst',
                          'ast', 'hsh', 'ash', 'hr', 'ar', 'hxg', 'axg'):
                    if o.get(k) is not None:
                        e[k] = o[k]
            n_fd += len(j)
        if lg in D.US_LG and S >= 2015:
            us = D.us_league(lg, S, fresh=fresh) or {}
            ms = [dict(m, day=m['t'][:10], hg=int(m['hg']), ag=int(m['ag'])) for m in us.get('matches', []) if m['res']]
            j, _ = join_side(es, ms, 'day', lambda o: (o['hg'], o['ag']), ('h', 'a'))
            em = {e['id']: e for e in es}
            for mid, o in j.items():
                em[mid]['hx'], em[mid]['ax'] = round(float(o['hx']), 3), round(float(o['ax']), 3)
                em[mid]['us'] = o['id']
            n_us += len(j)
            # Understat trailing the results (US_BEHIND+ finished matches after its newest, soccer_players.staleness's
            # rule): the matches it lacks take FotMob's xG, line-ups and shots (Dec 15 2026, Noah's call;
            # scripts/research/soccer_fmb5_dec15). Understat's own rows win again as soon as it serves them.
            last = max((m['day'] for m in ms), default=None)
            behind = [e for e in es if e.get('hx') is None and (last is None or e['day'] > last)]
            if FM_STANDIN and len(behind) >= US_BEHIND and S >= 2021:
                k = fm_xg_join(behind, lg, S, fresh=fresh, budget=max(0.0, fx_end - time.time()))
                US_STANDIN[lg] = {'last': last, 'behind': len(behind), 'fm': k}
                n_fb += k
        if lg in D.FMX_LG and lg not in D.US_LG:
            n_fx += fm_xg_join(es, lg, S, fresh=fresh, budget=max(0.0, fx_end - time.time()))
    print('joined', n_fd, 'football-data rows,', n_us, 'Understat rows,', n_fx, 'FotMob xG rows,', n_fb,
          'FotMob big-five rows (Understat behind)', flush=True)
    return rows


def fm_xg_join(es, lg, S, fresh=False, budget=240):
    """FotMob team xG onto ESPN rows (hx/ax, where Understat has none), joined on day and score"""
    fx = D.fm_xg(lg, S, fresh=fresh, budget=budget)
    if not fx:
        return 0
    j, _ = join_side(es, fx, 'day', lambda o: (o['hs'], o['as']), ('hn', 'an'))
    em = {e['id']: e for e in es}
    for mid, o in j.items():
        if em[mid].get('hx') is None:
            em[mid]['hx'], em[mid]['ax'] = round(o['hx'], 3), round(o['ax'], 3)
            if lg in D.US_LG:
                em[mid]['fmm'] = o['id']             # the FotMob match: line-ups for the injury term (soccer_tm_injuries)
    return len(j)


def patch_fmxg(only=None):
    """add FotMob xG to the frozen history in place (the clubs' names come from NAMES for the join); only: one league"""
    rows = D.load(HIST)
    names = D.load(NAMES)
    by = defaultdict(list)
    for r in rows:
        if r['lg'] in D.FMX_LG and r.get('hs') is not None and only in (None, r['lg']):
            r['hn'], r['an'] = (names.get(r['h']) or ['?'])[0], (names.get(r['a']) or ['?'])[0]
            by[(r['lg'], D.season_of(r['day'], r['lg']))].append(r)
    n = 0
    for (lg, S), es in sorted(by.items()):
        k = fm_xg_join(es, lg, S)
        print(lg, S, k, 'of', len(es), flush=True)
        n += k
    for es in by.values():
        for r in es:
            r.pop('hn', None); r.pop('an', None)
    D.save(HIST, rows)
    print('patched', n)


KEEP = {'id', 'lg', 't', 'day', 'h', 'a', 'hs', 'as', 'st', 'neu', 'leg', 'ser', 'hp', 'ap', 'hw', 'pc', 'bc', 'ac', 'po',
        'ao', 'bo', 'ouc', 'oubc', 'ouac', 'ouo', 'oua', 'hst', 'ast', 'hx', 'ax', 'us', 'fmm', 'hr', 'ar', 'nc', 'hxg', 'axg'}


def make_hist():
    last = dt.date.today().year
    json.dump(fm_map(2012, D.current_season()), open(FMMAP, 'w'), sort_keys=True)
    rows = [r for r in all_espn(FIRST_YEAR, last) if r.get('hs') is not None]
    # finished seasons only: the current one is rebuilt live
    cur = D.current_season()
    rows = [r for r in rows if D.season_of(r['day'], r['lg']) < cur or r['lg'] in D.CAL and int(r['day'][:4]) < last]
    attach(rows)
    names = {}
    for r in sorted(rows, key=lambda r: r.get('src') == 'fm', reverse=True):     # ESPN's names win
        names[r['h']] = [r['hn'], r['hab']]; names[r['a']] = [r['an'], r['aab']]
    rows = [{k: v for k, v in r.items() if k in KEEP} for r in rows]
    for r in rows:
        r['t'] = (r.get('t') or '')[11:16]
        if r['lg'] not in D.EURO:
            r.pop('ser', None)
    D.save(HIST, rows)
    D.save(NAMES, names)
    print('wrote', HIST, len(rows))


def drop_alias_dups(rows):
    """Rows that repeat a match under another id for one club (same league, day and score, one side the same club, the
    other side a second id): 15 in the frozen history (swe.1 2016 lists one club as 18211 and 5043 for 12 rounds; 3 in
    2011). Port round Nov 24 2026 (scripts/research/metric_audit_nov24/port/tennis_cs2_cbb/dups2.py). The row whose
    odd-side id plays more of that league-year's games stays."""
    n = Counter()
    for r in rows:
        n[(r['lg'], r['day'][:4], r['h'])] += 1; n[(r['lg'], r['day'][:4], r['a'])] += 1
    seen, drop = {}, set()
    for r in rows:
        if r.get('hs') is None:
            continue
        for side, k in (('h', 'a'), ('a', 'h')):
            key = (r['lg'], r['day'], r['hs'], r['as'], side, r[side])
            o = seen.get(key)
            if o is not None and o[k] != r[k]:
                c = lambda x: n[(x['lg'], x['day'][:4], x[k])]
                drop.add(id(o) if c(o) < c(r) else id(r))
            else:
                seen[key] = r
    return [r for r in rows if id(r) not in drop]


def load_rows(live=True, fresh=False):
    """frozen history plus this season so far (and its fixtures) from ESPN"""
    rows = drop_alias_dups(D.load(HIST))
    if not live:
        return rows
    have = {r['id'] for r in rows}
    y = dt.date.today().year
    t0 = time.time()
    new = [r for r in all_espn(y - 1, y + 1, fresh=fresh) if r['id'] not in have]
    print(f'espn + fotmob fixtures: {len(new)} new rows, {time.time() - t0:.0f}s', flush=True)
    keys = {(r['day'], r['h'], r['a']) for r in rows}
    new = [r for r in new if (r['day'], r['h'], r['a']) not in keys]
    attach([r for r in new if r.get('hs') is not None], fresh=fresh)
    return rows + new


# ---------------------------------------------------------------- probabilities
FAC = [math.factorial(i) for i in range(12)]
GMAX = 11


def pois(l):
    e = math.exp(-l)
    return [e * l ** i / FAC[i] for i in range(GMAX)]


def score_matrix(lh, la, rho):
    ph, pa = pois(lh), pois(la)
    M = np.outer(ph, pa)
    # Dixon-Coles low-score correction
    M[0, 0] *= max(1e-6, 1 - lh * la * rho)
    M[0, 1] *= max(1e-6, 1 + lh * rho)
    M[1, 0] *= max(1e-6, 1 + la * rho)
    M[1, 1] *= max(1e-6, 1 - rho)
    return M / M.sum()


def wdl(lh, la, rho):
    """home win, draw, away win (closed form for the Dixon-Coles adjustment: fast in the backtest loop)"""
    ph, pa = pois(lh), pois(la)
    c00, c01, c10, c11 = 1 - lh * la * rho, 1 + lh * rho, 1 + la * rho, 1 - rho
    pd = sum(ph[i] * pa[i] for i in range(GMAX))
    cpa = 0.0
    pw = 0.0
    for i in range(GMAX):
        pw += ph[i] * cpa
        cpa += pa[i]
    # P(home > away) = sum_i ph[i] * P(away < i): cpa before adding pa[i] is P(away < i)
    pl = 1 - pd - pw
    # corrections: (0,0),(1,1) are draws; (1,0) home win; (0,1) away win
    pd += ph[0] * pa[0] * (c00 - 1) + ph[1] * pa[1] * (c11 - 1)
    pw += ph[1] * pa[0] * (c10 - 1)
    pl += ph[0] * pa[1] * (c01 - 1)
    t = pw + pd + pl
    return pw / t, pd / t, pl / t


def novig(o):
    """no-vig chances from decimal prices, Shin's method (the margin falls more on longshots). Oct 28 2026, 2024-27
    top-flight and second-tier closes: Betfair Exchange (Shin) ties Pinnacle in log loss (t 0.4) and beats the
    average close shared out in proportion (-.0012 a match, t 3.1)"""
    if not o:
        return None
    iv = [1 / x for x in o]
    s = sum(iv)
    if not 1.0 <= s <= 1.15:
        return None
    if s - 1 < 1e-6:
        return [x / s for x in iv]
    lo, hi = 0.0, 0.5
    for _ in range(40):
        z = (lo + hi) / 2
        if sum((math.sqrt(z * z + 4 * (1 - z) * q * q / s) - z) / (2 * (1 - z)) for q in iv) > 1:
            lo = z
        else:
            hi = z
    p = [(math.sqrt(z * z + 4 * (1 - z) * q * q / s) - z) / (2 * (1 - z)) for q in iv]
    t = sum(p)
    return [x / t for x in p]


def close_probs(r):
    """Pinnacle's close (to early 2025-26), Betfair Exchange's (2024-25 on), then the average close"""
    for k in ('pc', 'bc', 'ac', 'po', 'bo', 'ao'):
        p = novig(r.get(k))
        if p:
            return p
    return None


def open_probs(r):
    """earliest price football-data keeps: from 2019-20 the PS/Avg columns are opening-ish (a few days out)"""
    if r.get('pc') or r.get('bc'):
        return novig(r.get('po')) or novig(r.get('ao'))
    return None


_GRID = None


def add_market(rows, rho=-0.04):
    """goals a match implied by the closing 1X2 price (no-vig), for the market side rating: the Poisson pair whose
    Dixon-Coles win and loss chances sit nearest the price (a 0.05-goal grid)"""
    global _GRID
    if _GRID is None:
        ls = np.arange(0.15, 4.01, 0.05)
        gh, ga = np.meshgrid(ls, ls, indexing='ij')
        W = np.zeros(gh.shape); L = np.zeros(gh.shape)
        for i in range(len(ls)):
            for j in range(len(ls)):
                W[i, j], _, L[i, j] = wdl(ls[i], ls[j], rho)
        _GRID = (gh.ravel(), ga.ravel(), W.ravel(), L.ravel())
    gh, ga, W, L = _GRID
    for r in rows:
        if r.get('hst') is not None and r.get('ast') is not None:
            r['hsg'], r['asg'] = 0.3 * r['hst'], 0.3 * r['ast']        # shots on target in goals (~30% go in)
    # 'nc' (football-data's one-file-a-country closes) -> 'nh'/'na': a market rating used only inside its league
    for src, (oh, oa) in ((close_probs, ('mh', 'ma')), (lambda r: novig(r.get('nc')), ('nh', 'na'))):
        todo = [(r, p) for r in rows if r.get(oh) is None for p in [src(r)] if p]
        for i in range(0, len(todo), 2000):
            ch = todo[i:i + 2000]
            pw = np.array([p[0] for _, p in ch])[:, None]; pl = np.array([p[2] for _, p in ch])[:, None]
            k = np.argmin((W[None, :] - pw) ** 2 + (L[None, :] - pl) ** 2, axis=1)
            for (r, _), kk in zip(ch, k):
                r[oh], r[oa] = round(float(gh[kk]), 3), round(float(ga[kk]), 3)
    return rows


def tm_top18(tm, max_age_days=3):
    """a club's top-18 squad market value now (Transfermarkt's JSON API, cached a few days)"""
    p = os.path.join(D.CACHE, 'tm_club', f'{tm}.json')
    try:
        if os.path.exists(p) and (dt.datetime.now().timestamp() - os.path.getmtime(p)) < max_age_days * 86400:
            return json.load(open(p)).get('top18')
    except (OSError, ValueError):
        pass
    d = D.get(f'{TMAPI}/club/{tm}', tries=2, headers={'Accept': 'application/json'})
    v = ((((d or {}).get('data') or {}).get('squadDetails') or {}).get('top18PlayersMarketValue') or {}).get('value')
    if v:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        json.dump({'top18': v, 'at': dt.date.today().isoformat()}, open(p, 'w'))
    return v


# clubs the frozen map has no Transfermarkt id for (new to the big five or the UEFA cups): ESPN id -> Transfermarkt id.
# A club in neither reads a squad value edge of 0; input_cover lists them and soccer_data.check() goes red on a big-five club
E2T_ADD = {'2697': '1164', '21615': '2432'}       # Le Mans, Torreense


def espn2tm(T=None):
    m = (T or D.load(MVF))['espn2tm']
    return {**E2T_ADD, **m}


def add_mv(rows, live=False):
    """squad market value edge on each row (mvz: half the home-minus-away log top-18 squad value, Transfermarkt): the
    frozen checkpoints (scripts/data/soccer_squad_mv.json.gz: Jul 25, Sep 2, Feb 3 of every season since 2012, from
    the Transfermarkt dump's valuations and each player's last club event before the date) for history; past the last
    checkpoint, live=True reads the value now from Transfermarkt's API for clubs with a match still to play"""
    try:
        T = D.load(MVF)
    except OSError:
        return rows
    cps, sq, e2t = T['cp'], T['sq'], espn2tm(T)
    last = cps[-1]
    now = {}
    if live:
        horizon = (dt.date.fromisoformat(last) + dt.timedelta(days=21)).isoformat()
        need = {t for r in rows if r.get('hs') is None and r['day'] >= horizon and r['lg'] in SCORED for t in (r['h'], r['a'])}
        for t in sorted(need):
            if t in e2t:
                v = tm_top18(e2t[t])
                if v:
                    now[t] = math.log(max(v, 1e5))

    def at(t, day):
        tm = e2t.get(t)
        if tm is None:
            return None
        i = len(cps) - 1
        while i >= 0 and cps[i] > day:
            i -= 1
        return sq[cps[i]].get(tm) if i >= 0 else None
    for r in rows:
        if r['day'] >= last and r['h'] in now and r['a'] in now:
            # both sides live (Transfermarkt's own top-18 sits ~0.26 log above the rebuilt one; the gap cancels)
            a, b = now[r['h']], now[r['a']]
        else:
            a, b = at(r['h'], r['day']), at(r['a'], r['day'])
        r['mvz'] = round((a - b) / 2, 4) if a is not None and b is not None else 0.0
    return rows


def add_inj(rows, live=False, until=None):
    """avz on each big-five / UEFA row: half the away-minus-home goals of value out injured or suspended
    (Transfermarkt spells that began in the last 3 weeks, scripts/soccer_tm_injuries.py)"""
    import soccer_tm_injuries as TI
    e2t = None
    if live:
        try:
            e2t = espn2tm()
        except OSError:
            e2t = {}
    return TI.add_avz(rows, live=live, until=until, e2t=e2t)


_LEVEL = None


def level(lg, S):
    """big-five scoring level for season S: goals scored over goals projected in every earlier season of the
    walk-forward record (scripts/data/games_wf/soccer.json.gz). The market side ratings read a goal level off 1X2
    prices that runs low (real matches are drawn more often than the score model draws them at the true level), so
    projected scores, totals and both-teams-score use the means times this; the 1X2 chances do not. 1 for every
    other competition (UEFA projections sit at the right level) and for a league's first recorded season"""
    global _LEVEL
    if _LEVEL is None:
        _LEVEL = {}
        try:
            tot = defaultdict(lambda: [0.0, 0.0])
            for o in D.load(WF):
                if o['lg'] in D.BIG5:
                    t = tot[(o['lg'], o['S'])]
                    t[0] += o['l'][0] + o['l'][1]; t[1] += o['hs'] + o['as']
            for lg0 in D.BIG5:
                ss = sorted(s for l, s in tot if l == lg0)
                pr = ac = 0.0
                for s in ss:
                    pr += tot[(lg0, s)][0]; ac += tot[(lg0, s)][1]
                    _LEVEL[(lg0, s + 1)] = ac / pr if pr > 0 else 1.0
        except (OSError, KeyError, ValueError):
            pass
    if lg not in D.BIG5:
        return 1.0
    have = [s for l, s in _LEVEL if l == lg and s <= S]
    return _LEVEL[(lg, max(have))] if have else 1.0


def draw_share(lh, la, f, rho):
    """for the sims' goal draws at the scoring level f: the share of undrawn Poisson scores to turn into draws so the
    draw chance equals the game model's (Dixon-Coles at the unscaled means)"""
    d0 = wdl(lh, la, rho)[1]
    d1 = wdl(lh * f, la * f, 0.0)[1]
    return max(0.0, (d0 - d1) / (1 - d1))


def level_goals(rng, mh, ma, q):
    """goals drawn at means mh, ma (sims x fixtures, already at the scoring level); a share q (a fixture) of the
    undrawn scores becomes a draw at the higher or the lower side's goals, a coin flip"""
    gh, ga = rng.poisson(mh), rng.poisson(ma)
    cv = (gh != ga) & (rng.random(gh.shape) < q)
    v = np.where(rng.random(gh.shape) < 0.5, np.maximum(gh, ga), np.minimum(gh, ga))
    return np.where(cv, v, gh), np.where(cv, v, ga)


def ou_close(r):
    """the closing chance of over 2.5 goals without the vig (Pinnacle, Betfair Exchange, then the average close)"""
    for k in ('ouc', 'oubc', 'ouac'):
        o = r.get(k)
        if o and o[0] > 1 and o[1] > 1:
            a, b = 1 / o[0], 1 / o[1]
            if 1.0 <= a + b <= 1.15:
                return a / (a + b)
    return None


_MU = None


def mu_of(p):
    """the total goals whose Poisson chance of three or more is p"""
    global _MU
    if _MU is None:
        g = np.arange(0.8, 6.0, 0.005)
        _MU = (g, 1 - np.exp(-g) * (1 + g + g * g / 2))
    return float(np.interp(p, _MU[1], _MU[0]))


# ---------------------------------------------------------------- the rating engine
def ex(x):
    return math.exp(min(2.5, max(-4.0, x)))


class Ratings:
    def __init__(self, P):
        self.P = P
        self.a = defaultdict(float); self.d = defaultdict(float)           # goals: attack, defence (log, vs league)
        # side ratings on other match measures, relative to the league: 'x' Understat xG, 'm' the market (goals
        # implied by each earlier match's closing 1X2 price)
        self.sub = {k: {'a': defaultdict(float), 'd': defaultdict(float), 'has': set(), 'env': defaultdict(float),
                        'hfa': defaultdict(lambda: 0.25)} for k in SUBS}
        self.s = defaultdict(float)                                         # league strength
        self.env = defaultdict(float)                                       # league goal environment
        self.hfa = defaultdict(lambda: 0.25)
        self.lg = {}                                                        # club -> league now
        self.n = defaultdict(int)                                           # matches since season start / move
        self.season = {}                                                    # club -> season its n counts in
        self.members = defaultdict(set)                                     # (league, season) -> clubs
        self.home_lg = {}                                                   # (club, season) -> domestic league
        self.rolled = set()
        self.last = {}
        self.totals = False                                                 # run(totals=True): keep the totals ratings
        self.tt = defaultdict(float)                                        # club -> lean on total goals (log)
        self.tb = {}                                                        # league -> its term in the projected total

    # -- league membership: the domestic league a club plays most of a season's league matches in
    def set_membership(self, rows):
        c = defaultdict(Counter)
        for r in rows:
            if r['lg'] in D.EURO or r['lg'] in D.CUPS:
                continue
            S = D.season_of(r['day'], r['lg'])
            c[(r['h'], S)][r['lg']] += 1
            c[(r['a'], S)][r['lg']] += 1
        self.home_lg = {k: v.most_common(1)[0][0] for k, v in c.items()}
        for (t, S), lg in self.home_lg.items():
            self.members[(lg, S)].add(t)

    def league_of(self, t, day):
        """the club's league this season (else last season's, else the season after's; else 'x' = unlisted)"""
        for lg_cal in (False, True):
            S = D.season_of(day, 'usa.1' if lg_cal else '')
            for s2 in (S, S - 1, S + 1):
                v = self.home_lg.get((t, s2))
                if v and (v in D.CAL) == lg_cal:
                    return v
        return 'x'

    def abs_att(self, t):
        L = self.lg.get(t, 'x')
        return self.s[L] + self.a[t] + self.env[L] / 2

    def abs_def(self, t):
        L = self.lg.get(t, 'x')
        return self.s[L] + self.d[t] - self.env[L] / 2

    def move(self, t, L):
        """club t now plays in league L: carry its absolute strength across"""
        old = self.lg.get(t)
        if old == L:
            return
        if old is None:
            # first sighting: a new club starts at its league's mean, a little below if it came up from lower down
            self.a[t] = self.d[t] = -self.P['prom'] if L in D.BIG5 else 0.0
        else:
            A, Dd = self.abs_att(t), self.abs_def(t)
            self.a[t] = A - self.s[L] - self.env[L] / 2
            self.d[t] = Dd - self.s[L] + self.env[L] / 2
            # side ratings are relative to the league: a club that moves starts them again from its goal ratings
            for e in self.sub.values():
                e['has'].discard(t)
        self.lg[t] = L
        self.n[t] = 0

    def rollover(self, L, S):
        """summer before season S in league L: pull clubs part way back to the mean, recentre the league"""
        if (L, S) in self.rolled:
            return
        self.rolled.add((L, S))
        mem = [t for t in self.members.get((L, S - 1), ()) if self.lg.get(t) == L]
        if len(mem) >= 6:
            ma = sum(self.a[t] for t in mem) / len(mem)
            md = sum(self.d[t] for t in mem) / len(mem)
            for t in [t for t, l in self.lg.items() if l == L]:
                self.a[t] -= ma; self.d[t] -= md
            self.s[L] += (ma + md) / 2
            self.env[L] += ma - md
            for e in self.sub.values():
                mx = [t for t in mem if t in e['has']]
                if len(mx) >= 6:
                    ma = sum(e['a'][t] for t in mx) / len(mx); md = sum(e['d'][t] for t in mx) / len(mx)
                    for t in mx:
                        e['a'][t] -= ma; e['d'][t] -= md
                    e['env'][L] += ma - md
        car = self.P['car']
        for t, l in self.lg.items():
            if l == L:
                self.a[t] *= car; self.d[t] *= car
                for k, e in self.sub.items():
                    c = self.P['car' + k]
                    e['a'][t] *= c; e['d'][t] *= c
                self.n[t] = 0

    def prep(self, r):
        """before a match: make sure both clubs sit in their league for this season (rollovers, promotions)"""
        for t in (r['h'], r['a']):
            L = self.league_of(t, r['day'])
            S = D.season_of(r['day'], L)
            if self.season.get(t) != S:
                self.rollover(L, S)
                self.season[t] = S
                self.n[t] = 0
            self.move(t, L)

    def eff(self, t, own=False):
        """attack and defence used to predict: goals ratings blended with xG ratings where the club has them. own: a
        match inside the club's league, where the 'n' market rating counts too (between leagues it made the held-out
        European matches worse)"""
        A, Dd, wt = 0.0, 0.0, 0.0
        for k, e in self.sub.items():
            if k == 'n' and not own:
                continue
            w = self.P['w' + k]
            if w > 0 and t in e['has']:
                A += w * e['a'][t]; Dd += w * e['d'][t]; wt += w
        if wt == 0:
            return self.a[t], self.d[t]
        g = max(0.0, 1 - wt)
        return (g * self.a[t] + A) / (g + wt), (g * self.d[t] + Dd) / (g + wt)

    def comp_home(self, r):
        if r.get('neu'):
            return 0.0
        return self.hfa['E' if r['lg'] in D.EURO else ('C' if r['lg'] in D.CUPS else r['lg'])]

    def lambdas(self, r):
        h, a = r['h'], r['a']
        Lh, La = self.lg.get(h, 'x'), self.lg.get(a, 'x')
        ah, dh = self.eff(h, Lh == La)
        aa, da = self.eff(a, Lh == La)
        if Lh == La:
            env, sh, sa = self.env[Lh], 0.0, 0.0
        else:
            env, sh, sa = (self.env[Lh] + self.env[La]) / 2, self.s[Lh], self.s[La]
        hm = self.comp_home(r)
        rs = 0.0
        if self.P.get('rest'):
            rs = self.P['rest'] * (self.rest(h, lday(r)) - self.rest(a, lday(r)))
        for k, lo, hi in (('r45', 4, 5), ('r3', 0, 3)):          # rest-day bands, home minus away (rest_research.py)
            if self.P.get(k):
                rs += self.P[k] * (float(lo <= self.gap(h, lday(r)) <= hi) - float(lo <= self.gap(a, lday(r)) <= hi))
        mv = self.P.get('mv', 0.0) * r.get('mvz', 0.0)     # squad market value edge (before kickoff, non-market)
        mv += self.P.get('av', 0.0) * r.get('avz', 0.0)    # injuries and suspensions (soccer_tm_injuries.add_avz)
        x = M0 + env + hm + sh + ah - sa - da + rs + mv
        y = M0 + env + sa + aa - sh - dh - rs - mv
        sp = self.P.get('sp', 1.0)                  # spread: the ratings' gap stretched (the blend shrinks it)
        m, g = (x + y) / 2, (x - y) / 2 * sp
        return ex(m + g), ex(m - g)

    def gap(self, t, day):
        """days since the club's last match in any competition (99 before its first)"""
        l = self.last.get(t)
        return (dt.date.fromisoformat(day) - dt.date.fromisoformat(l)).days if l else 99

    def rest(self, t, day):
        """days since the club's last match, capped at 7 (a full week off) and floored at 2"""
        l = self.last.get(t)
        if not l:
            return 7.0
        return float(min(7, max(2, (dt.date.fromisoformat(day) - dt.date.fromisoformat(l)).days)))

    def total(self, r, lh, la):
        """projected total goals for a league match from the market totals ratings (None: the league has had no
        over/under close, or the match is a cup or European one); lh, la the game model's means"""
        lg = r['lg']
        if lg not in self.tb or self.lg.get(r['h']) != lg or self.lg.get(r['a']) != lg:
            return None
        own = self.P['trel'] * math.log((lh + la) * level(lg, D.season_of(r['day'], lg)))
        return math.exp(own + self.tb[lg] + self.tt[r['h']] + self.tt[r['a']])

    def update_total(self, r):
        """before the match's own ratings move: the league term and both clubs' leans step toward the total its closing
        over/under price implied"""
        lg = r['lg']
        if lg in D.EURO or lg in D.CUPS or self.lg.get(r['h']) != lg or self.lg.get(r['a']) != lg:
            return
        pc = ou_close(r)
        if pc is None:
            return
        m = math.log(mu_of(min(0.95, max(0.05, pc))))
        lh, la = self.lambdas(r)
        if lg not in self.tb:
            self.tb[lg] = m - self.P['trel'] * math.log((lh + la) * level(lg, D.season_of(r['day'], lg)))
            return
        e = m - math.log(self.total(r, lh, la))
        self.tt[r['h']] += self.P['tkt'] * e
        self.tt[r['a']] += self.P['tkt'] * e
        self.tb[lg] += self.P['tkb'] * e

    def update(self, r):
        P = self.P
        if self.totals:
            self.update_total(r)
        h, a = r['h'], r['a']
        Lh, La = self.lg.get(h, 'x'), self.lg.get(a, 'x')
        cross = Lh != La
        if cross:
            env, sh, sa = (self.env[Lh] + self.env[La]) / 2, self.s[Lh], self.s[La]
        else:
            env, sh, sa = self.env[Lh], 0.0, 0.0
        hm = self.comp_home(r)
        span = 4 / 3 if r['st'] in ('AET', 'PEN') else 1.0
        lh = span * ex(M0 + env + hm + sh + self.a[h] - sa - self.d[a])
        la = span * ex(M0 + env + sa + self.a[a] - sh - self.d[h])
        gh, ga = min(r['hs'], 6), min(r['as'], 6)
        rh, ra = gh - lh, ga - la
        w = P['cup'] if r['lg'] in D.CUPS else 1.0
        kh_ = P['k'] * w * (1 + P['boost'] * max(0.0, 1 - self.n[h] / P['nb']))
        ka_ = P['k'] * w * (1 + P['boost'] * max(0.0, 1 - self.n[a] / P['nb']))
        self.a[h] += kh_ * rh; self.d[h] -= kh_ * ra
        self.a[a] += ka_ * ra; self.d[a] -= ka_ * rh
        if cross:
            self.s[Lh] += P['kl'] * w * (rh - ra)
            self.s[La] += P['kl'] * w * (ra - rh)
        else:
            self.env[Lh] += P['ke'] * (rh + ra)
        if hm:
            key = 'E' if r['lg'] in D.EURO else ('C' if r['lg'] in D.CUPS else r['lg'])
            self.hfa[key] += P['kh'] * (rh - ra)
        # side ratings (league matches only: Understat xG in the big five, market goals wherever there's a price)
        if not cross:
            bh = 1 + P['boost'] * max(0.0, 1 - self.n[h] / P['nb'])
            ba = 1 + P['boost'] * max(0.0, 1 - self.n[a] / P['nb'])
            for k, (oh, oa) in SUBS.items():
                if r.get(oh) is None:
                    continue
                e = self.sub[k]
                for t in (h, a):
                    if t not in e['has']:
                        e['has'].add(t)
                        e['a'][t], e['d'][t] = self.a[t], self.d[t]
                lhx = ex(M0 + e['env'][Lh] + e['hfa'][Lh] + e['a'][h] - e['d'][a])
                lax = ex(M0 + e['env'][Lh] + e['a'][a] - e['d'][h])
                xh, xa = r[oh] - lhx, r[oa] - lax
                kx = P['k' + k]
                e['a'][h] += kx * bh * xh; e['d'][h] -= kx * bh * xa
                e['a'][a] += kx * ba * xa; e['d'][a] -= kx * ba * xh
                e['env'][Lh] += P['ke'] * (xh + xa)
                e['hfa'][Lh] += P['kh'] * (xh - xa)
        self.n[h] += 1; self.n[a] += 1
        self.last[h] = self.last[a] = lday(r)


def add_r90(rows):
    """r90 on every scored-competition match that went to extra time: its result after 90 minutes (1 home ahead, 0
    level, -1 away ahead), where the rows give it. A single match goes on only when level; a second leg only when the
    tie is level, so its 90 minutes mirror the first leg (the same clubs' leg 1 earlier that season). Not the score:
    extra-time goals are in hs / as"""
    first = {}
    for r in rows:
        if r['lg'] not in SCORED or r.get('hs') is None:
            continue
        k = (r['lg'], D.season_of(r['day'], r['lg']), frozenset((r['h'], r['a'])))
        if r.get('leg') == 1:
            first[k] = r
        elif r['st'] in ('AET', 'PEN') and 'r90' not in r:
            if not r.get('leg'):
                r['r90'] = 0
            elif r['leg'] == 2 and k in first and first[k]['day'] < r['day']:
                x = first[k]
                m1 = x['hs'] - x['as'] if x['h'] == r['h'] else x['as'] - x['hs']
                r['r90'] = (m1 < 0) - (m1 > 0)
    return rows


def res90(r):
    """the result after 90 minutes: 1 home win, 0 draw, -1 away win (None: extra time and not recoverable)"""
    if r['st'] == 'FT':
        return (r['hs'] > r['as']) - (r['hs'] < r['as'])
    return r.get('r90')


def run(rows, P, score=None, keep=None, et=False, totals=False, scored=None):
    """walk forward through rows (finished matches in time order); score(r, lh, la) called before each update of a
    row with lg in SCORED from SCORE_FROM; keep: optional callback after the update. et: also score the matches that
    went to extra time and have a 90-minute result (add_r90); the callback must then read res90(r), never hs / as"""
    R = Ratings(P)
    R.totals = totals
    R.set_membership(rows)
    if et:
        add_r90(rows)
    for r in rows:
        if r.get('hs') is None:
            continue
        R.prep(r)
        if score is not None and r['lg'] in (scored or SCORED) and (r['st'] == 'FT' or et and r.get('r90') is not None):
            S = D.season_of(r['day'], r['lg'])
            if S >= SCORE_FROM:
                lh, la = R.lambdas(r)
                score(r, S, lh, la, R)
        R.update(r)
        if keep:
            keep(r, R)
    return R


def evaluate(rows, P, lo=TUNE[0], hi=TUNE[1], comps=None):
    ll = defaultdict(float); n = defaultdict(int)
    rho = P['rho']

    def score(r, S, lh, la, R):
        if not (lo <= S <= hi):
            return
        if comps and r['lg'] not in comps:
            return
        pw, pd, pl = wdl(lh, la, rho)
        y = (pl, pd, pw)[res90(r) + 1]
        g = 'euro' if r['lg'] in D.EURO else 'dom'
        ll[g] += -math.log(max(y, 1e-9)); n[g] += 1
    # knockout matches that went to extra time count on their 90-minute result: left out, the scored UEFA matches
    # lose the ones level at 90 and the draw chance reads too high against them
    run(rows, P, score, et=True)
    tot = sum(ll.values()) / max(1, sum(n.values()))
    return tot, {g: round(ll[g] / n[g], 5) for g in n}, dict(n)


# ---------------------------------------------------------------- fit
_WARNED = []


def params():
    try:
        return dict(P0, **json.load(open(FIT))['params'])
    except (OSError, KeyError, ValueError) as e:
        if not _WARNED:
            _WARNED.append(e)
            print(f'soccer games: no fit params ({e!r}), on P0', file=sys.stderr)
        return dict(P0)


def tune(rows, P, keys, rounds=2):
    best = evaluate(rows, P)[0]
    for _ in range(rounds):
        moved = False
        for k in keys:
            for f in ((-0.04, 0.04) if k in ('rho', 'prom', 'rest') else (-0.5, 0.5) if k == 'boost' else (0.7, 1.4)):
                while True:
                    Q = dict(P)
                    Q[k] = P[k] + f if k in ('rho', 'prom', 'rest', 'boost') else P[k] * f
                    if k.startswith('car') or k.startswith('w'):
                        Q[k] = min(Q[k], 1.0)
                    v = evaluate(rows, Q)[0]
                    if v < best - 1e-5:
                        best, P, moved = v, Q, True
                        print(' ', k, round(Q[k], 5), round(v, 5), flush=True)
                    else:
                        break
        if not moved:
            break
    return P, best


def walk(rows, P):
    """every scored match's pre-match chances, the closing price and the result (2013 on)"""
    out = []
    rho = P['rho']

    def score(r, S, lh, la, R):
        pw, pd, pl = wdl(lh, la, rho)
        M = score_matrix(lh, la, rho)
        tot = np.add.outer(np.arange(GMAX), np.arange(GMAX))
        o = {'id': r['id'], 'S': S, 'day': r['day'], 'lg': r['lg'], 'h': r['h'], 'a': r['a'], 'hs': r['hs'], 'as': r['as'],
             'p': [round(pw, 4), round(pd, 4), round(pl, 4)], 'l': [round(lh, 3), round(la, 3)],
             'o25': round(float(M[tot > 2.5].sum()), 4)}
        c = close_probs(r)
        if c:
            o['c'] = [round(x, 4) for x in c]
        op = open_probs(r)
        if op:
            o['o'] = [round(x, 4) for x in op]
        for k in ('pc', 'bc', 'po', 'ac', 'ao', 'ouc', 'oubc', 'ouac', 'ouo', 'oua'):
            if r.get(k):
                o[k] = r[k]
        out.append(o)
    run(rows, P, score)
    return out


def ll_of(p, y):
    return -math.log(max(1e-9, p[y]))


def res(o):
    return 0 if o['hs'] > o['as'] else 1 if o['hs'] == o['as'] else 2


def cl_t(diff, keys):
    """t on the mean of diff, clustered by key (match day)"""
    g = defaultdict(float)
    for d, k in zip(diff, keys):
        g[k] += d
    v = list(g.values())
    n = len(diff)
    if n < 2 or len(v) < 2:
        return None
    m = sum(diff) / n
    # cluster-robust se of the mean: sqrt(sum_g (sum_i (d_i - m))^2) / n
    gs = defaultdict(float)
    for d, k in zip(diff, keys):
        gs[k] += d - m
    se = math.sqrt(sum(x * x for x in gs.values())) / n
    return round(m / se, 2) if se > 0 else None


def season_sd(rows, P):
    """rating error for the season sims: at each checkpoint in a big-five season (0, 25, 50, 75% of its matches
    played) every club's ratings are frozen; against the rest of its fixtures, its mean goal-margin miss (actual minus
    the frozen ratings' margin) has variance = rating error^2 + game noise / games left. Returns the error sd in goals
    a match by checkpoint (2013 on)"""
    by = defaultdict(list)
    for r in rows:
        if r['lg'] in D.BIG5 and r.get('hs') is not None and D.season_of(r['day'], r['lg']) >= SCORE_FROM:
            by[(r['lg'], D.season_of(r['day'], r['lg']))].append(r['day'])
    cps = {}
    for k, days in by.items():
        days.sort()
        for cp in (0.0, 0.25, 0.5, 0.75):
            cps.setdefault(days[int(cp * (len(days) - 1))], []).append((k, cp))
    snap = {}
    acc = defaultdict(lambda: defaultdict(list))

    def score(r, S, lh, la, R):
        if r['lg'] not in D.BIG5:
            return
        for (k, cp) in cps.get(r['day'], []):
            if k == (r['lg'], S) and (k, cp) not in snap:
                snap[(k, cp)] = (dict(R.a), dict(R.d), {t: R.eff(t) for t in R.lg if R.lg[t] == r['lg']},
                                 R.env[r['lg']], R.hfa[r['lg']])
        for cp in (0.0, 0.25, 0.5, 0.75):
            sn = snap.get(((r['lg'], S), cp))
            if not sn:
                continue
            e = sn[2]
            if r['h'] not in e or r['a'] not in e:
                continue
            fl = ex(M0 + sn[3] + sn[4] + e[r['h']][0] - e[r['a']][1])
            fa = ex(M0 + sn[3] + e[r['a']][0] - e[r['h']][1])
            miss = (r['hs'] - r['as']) - (fl - fa)
            acc[cp][((r['lg'], S), r['h'])].append(miss)
            acc[cp][((r['lg'], S), r['a'])].append(-miss)
    run(rows, P, score)
    out = {}
    for cp, d in acc.items():
        num = den = 0
        for m in d.values():
            if len(m) >= 6:
                mu = sum(m) / len(m)
                num += mu * mu - 1.75 / len(m)      # a match's goal margin has sd ~1.32 around its expectation
                den += 1
        out[str(cp)] = round(math.sqrt(max(0.0, num / max(1, den))), 3)
    return out


def ratings_history(rows, P):
    """every club's rating at the end of each season it played (its last match): goals a match against that
    season's average big-five club at a neutral ground, with attack and defence (scripts/data/soccer_team_ratings.json.gz,
    for the soccer prospects board and anything else that needs club strength by season)"""
    last = {}

    def keep(r, R):
        for t in (r['h'], r['a']):
            L = R.lg.get(t, 'x')
            if r['lg'] in D.EURO or r['lg'] in D.CUPS:
                S = D.season_of(r['day'], L)
            else:
                S = D.season_of(r['day'], r['lg'])
            a, d = R.eff(t)
            last[(t, S)] = (L, R.s[L] + a + R.env[L] / 2, R.s[L] + d - R.env[L] / 2)
    run(rows, P, keep=keep)
    out = defaultdict(dict)
    for S in sorted({k[1] for k in last}):
        big = [v for (t, s), v in last.items() if s == S and v[0] in D.BIG5]
        if not big:
            continue
        AB = sum(v[1] for v in big) / len(big); DB = sum(v[2] for v in big) / len(big)
        mu = math.exp(M0 + AB - DB)
        for (t, s), (L, A, Dd) in last.items():
            if s == S:
                lf, la = math.exp(M0 + A - DB), math.exp(M0 + AB - Dd)
                out[str(S)][t] = [L, round(lf - la, 3), round(lf - mu, 3), round(mu - la, 3)]
    D.save(os.path.join(HERE, 'data', 'soccer_team_ratings.json.gz'),
           {'note': 'season (end year) -> ESPN club id -> [league, rating, off, def]: goals a match vs that season\'s '
                    'average big-five club, neutral ground, at the club\'s last match of the season',
            'seasons': out})


OU_TUNE, OU_HOLD = (2021, 2022), 2023


def totals_test(rows, P):
    """over 2.5 log loss, walk-forward, every league match with an over/under close behind its league: the market
    totals ratings against the model's total at the league's scoring level, and the close itself"""
    tot = np.add.outer(np.arange(GMAX), np.arange(GMAX))
    recs = []

    def over(lh, la):
        return min(1 - 1e-6, max(1e-6, float(score_matrix(lh, la, P['rho'])[tot > 2.5].sum())))

    def score(r, S, lh, la, R):
        pc = ou_close(r)
        mu = R.total(r, lh, la)
        if pc is None or mu is None or r['st'] != 'FT':
            return
        f = level(r['lg'], S)
        y = r['hs'] + r['as'] > 2
        ll = [-math.log(p if y else 1 - p) for p in (over(lh * f, la * f), over(lh * mu / (lh + la), la * mu / (lh + la)), pc)]
        recs.append((S, r['day'], r['lg'] in D.BIG5, ll))
    lgs = {r['lg'] for r in rows if r['lg'] not in D.EURO and r['lg'] not in D.CUPS and (r.get('ouc') or r.get('oubc') or r.get('ouac'))}
    run(rows, P, score, totals=True, scored=lgs)
    out = {}
    for nm, keep in (('tune', lambda S, b: OU_TUNE[0] <= S <= OU_TUNE[1]), ('hold', lambda S, b: S >= OU_HOLD),
                     ('holdBig5', lambda S, b: S >= OU_HOLD and b), ('holdOther', lambda S, b: S >= OU_HOLD and not b)):
        v = [x for x in recs if keep(x[0], x[2])]
        if v:
            n = len(v)
            out[nm] = {'n': n, 'level': round(sum(x[3][0] for x in v) / n, 5), 'ratings': round(sum(x[3][1] for x in v) / n, 5),
                       'close': round(sum(x[3][2] for x in v) / n, 5), 't': cl_t([x[3][1] - x[3][0] for x in v], [x[1] for x in v])}
    return out


def xg_source(rows=None):
    """which xG the fit saw and which is served (CLAUDE.md: an input with a stand-in is fit and served the same way,
    and the fit records which it saw). rows: the fit's rows, to count the big-five matches by source; the stand-in's
    held-out test is scripts/research/soccer_fmb5_dec15 (data/soccer_fmb5_research.json)"""
    out = {'fit': 'Understat in the big five, FotMob in D.FMX_LG',
           'served': f'the same; FotMob for the big-five matches Understat has not posted once it trails by {US_BEHIND}+ '
                     'finished matches (attach)',
           'weights': 'kept from the Understat fit: kx, wx refit with FotMob in the slot did not beat them held out'}
    if rows is not None:
        b5 = [r for r in rows if r['lg'] in D.US_LG and r.get('hx') is not None]
        out['bigFive'] = {'understat': sum(1 for r in b5 if r.get('us')), 'fotmob': sum(1 for r in b5 if r.get('fmm'))}
    try:
        R = json.load(open(os.path.join(ROOT, 'data', 'soccer_fmb5_research.json')))
        out['standinTest'] = {k: R['pooled'][k] for k in ('F vs N', 'F vs U', 'Fr vs F')}
        out['standinTest']['overlap'] = {k: R['overlap']['all'][k] for k in ('n', 'r', 'meanU', 'meanF', 'seasonFor', 'seasonAgainst')}
    except (OSError, KeyError, ValueError):
        pass
    return out


def fit():
    rows = add_inj(add_mv(add_market(drop_alias_dups(D.load(HIST)))))
    P = params()
    print('tune', flush=True)
    P, best = tune(rows, P, ['wm', 'km', 'wx', 'kx', 'k', 'kl', 'kh', 'rho', 'boost', 'nb', 'cup', 'mv', 'av'])
    tests = []

    def test(name, Q, kept, note=''):
        a, ga, na = evaluate(rows, Q)
        b, gb, nb = evaluate(rows, Q, lo=HOLD_FROM, hi=2100)
        tests.append({'name': name, 'tune': round(a, 5), 'hold': round(b, 5), 'tuneBy': ga, 'holdBy': gb, 'kept': kept, 'note': note})
        print(name, round(a, 5), round(b, 5), flush=True)
    test('goals ratings only', dict(P, wx=0.0, wm=0.0, mv=0.0), False, 'every club: attack and defence on goals')
    test('+ Understat xG ratings', dict(P, wm=0.0, mv=0.0), False, 'big five: xG a match, blended into attack and defence')
    test('+ market ratings', dict(P, mv=0.0), False, "earlier matches' closing 1X2 prices as goals; never the match's own")
    test('+ squad market value', dict(P, av=0.0), False, "Transfermarkt top-18 squad value, home minus away (log): "
         "Oct 24 2026 source sweep, held out t 3.9, 4 of 4 seasons; the top 18's mean age beside it (value-weighted or "
         "plain) adds nothing, Oct 30 2026")
    test('+ injuries and suspensions (final model)', P, True, "Transfermarkt spells begun in the last 3 weeks, each "
         "missing player's prior-season GAR a 90 x usual league minutes (Oct 28 2026: tune t -2.1, held out big five t -1.7; "
         "every spell of any age, sat out last match and red cards from line-ups alone all failed)")
    for nm, Q, note in (('+ rest days', dict(P, rest=0.01), 'days since the last match, 2 to 7, home minus away'),
                        ('+ rest days (other sign)', dict(P, rest=-0.01), ''),
                        ('no 4-5 day rest band', dict(P, r45=0.0), 'r45: 4-5 days off its last match, home minus away (kept: rest_research.py)'),
                        ('+ <= 3 day rest band', dict(P, r3=-0.02), 'r3: 3 or fewer days off, home minus away'),
                        ('+ shots on target', dict(P, ws=0.05), "football-data's shots on target as goals (30% conversion)"),
                        ('no early-season boost', dict(P, boost=0.0), 'learning rate x (1 + boost) in a season\'s first matches'),
                        ('summer regression 0.85', dict(P, car=0.85, carx=0.85, carm=0.85), 'pull 15% back to the league mean each summer'),
                        ('spread x1.05', dict(P, sp=1.05), "the gap between the sides' expected goals stretched 5% (held out better, tuning worse)")):
        test(nm, Q, False, note)
    wf = walk(rows, P)
    D.save(WF, wf)
    # vs the close, big five league matches with a price
    vs = {}
    for per, lo, hi in (('tune', TUNE[0], TUNE[1]), ('hold', HOLD_FROM, 2100)):
        xs = [o for o in wf if lo <= o['S'] <= hi and o['lg'] in D.BIG5 and o.get('c')]
        dm = [ll_of(o['p'], res(o)) for o in xs]
        dc = [ll_of(o['c'], res(o)) for o in xs]
        vs[per] = {'n': len(xs), 'model': round(sum(dm) / len(xs), 5), 'close': round(sum(dc) / len(xs), 5),
                   't': cl_t([a - b for a, b in zip(dm, dc)], [o['day'] for o in xs]),
                   'byLeague': {lg: {'n': len(ys), 'model': round(sum(ll_of(o['p'], res(o)) for o in ys) / len(ys), 4),
                                     'close': round(sum(ll_of(o['c'], res(o)) for o in ys) / len(ys), 4)}
                                for lg in D.BIG5 for ys in [[o for o in xs if o['lg'] == lg]] if ys}}
    euro = {}
    for lg in ('uefa.champions', 'uefa.europa', 'uefa.europa.conf'):
        for per, lo, hi in (('tune', TUNE[0], TUNE[1]), ('hold', HOLD_FROM, 2100)):
            xs = [o for o in wf if lo <= o['S'] <= hi and o['lg'] == lg]
            if xs:
                euro.setdefault(lg, {})[per] = {'n': len(xs), 'model': round(sum(ll_of(o['p'], res(o)) for o in xs) / len(xs), 4),
                                                'base': round(sum(ll_of([0.45, 0.26, 0.29], res(o)) for o in xs) / len(xs), 4)}
    # calibration, held-out seasons
    cal = []
    xs = [o for o in wf if o['S'] >= HOLD_FROM]
    for lo in [i / 10 for i in range(10)]:
        ys = [o for o in xs if lo <= o['p'][0] < lo + 0.1]
        if len(ys) >= 30:
            cal.append({'bin': lo, 'n': len(ys), 'p': round(sum(o['p'][0] for o in ys) / len(ys), 3),
                        'won': round(sum(res(o) == 0 for o in ys) / len(ys), 3),
                        'pD': round(sum(o['p'][1] for o in ys) / len(ys), 3), 'drew': round(sum(res(o) == 1 for o in ys) / len(ys), 3)})
    sd = season_sd(rows, P)
    ratings_history(rows, P)
    out = {'asof': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'params': P, 'tune': list(TUNE),
           'holdFrom': HOLD_FROM, 'tests': tests, 'vsClose': vs, 'euro': euro, 'calibration': cal, 'seasonSd': sd,
           'totals': totals_test(rows, P),
           'n': {'matches': len(rows), 'scored': len(wf)}, 'xgSource': xg_source(rows)}
    json.dump(out, open(FIT, 'w'), indent=1, allow_nan=False)
    print(json.dumps({k: out[k] for k in ('vsClose', 'euro', 'seasonSd')}, indent=1))


# ---------------------------------------------------------------- live: ratings, matches, tables, sims
SIMS = 10000
# relegation: (automatic places, play-off places above them)
REL = {'eng.1': (3, 0), 'esp.1': (3, 0), 'ita.1': (3, 0), 'ger.1': (2, 1), 'fra.1': (2, 1),
       'ned.1': (2, 1), 'por.1': (2, 1), 'bel.1': (2, 0), 'tur.1': (3, 0), 'cze.1': (1, 2), 'gre.1': (2, 0),
       'pol.1': (3, 0), 'den.1': (2, 0), 'sui.1': (1, 1), 'nor.1': (2, 1), 'aut.1': (1, 0), 'sco.1': (1, 1),
       'swe.1': (2, 1), 'usa.1': (0, 0)}
# leagues that split after a regular phase (2026-27 rules): matches a club plays before the split, then each group
# (size, matches a club plays in it), top group first; points carried, or halved at the split (Austria). Czechia's
# 7-10 group is a knockout for a European place, so the table there is frozen at the split.
SPLIT = {'den.1': (22, [(6, 10), (6, 10)]), 'aut.1': (22, [(6, 10), (6, 10)], 'halve'),
         'sco.1': (33, [(6, 5), (6, 5)]), 'sui.1': (33, [(6, 5), (6, 5)]),
         'gre.1': (26, [(4, 6), (4, 6), (6, 5)]), 'cze.1': (30, [(6, 5), (4, 0), (6, 5)])}
# MLS: its own tab with conference tables, playoff and MLS Cup odds (mls_playoffs). It meets the
# European leagues only at the Club World Cup, so its strength against them is unknown: its clubs stay out of the
# one-scale ARK Ranking and are rated against the average MLS club. No MLS picks: the model trails the close by .011
# log loss a match held out (2023-26) and its side of the close lost at every edge cut (scripts/soccer_mls_research.py).
MLS = 'usa.1'
NOLINK = {MLS}
GP = {MLS: 34}                                      # matches a club plays where it isn't a double round robin
# the 2027 sprint season (Feb to May, before MLS moves to July-May): 14 matches a club inside its conference, then the
# top 8 a conference in a single-elimination bracket, the side higher in the Shield table at home
# (https://www.mlssoccer.com/2027mlssprintseason/faq)
SPRINT = {(MLS, 2027): 14}
LEAGUES_SHOWN = D.BIG5 + D.SHOWN + [MLS]
UEFA = ['uefa.champions', 'uefa.europa', 'uefa.europa.conf']
GPM = 1.4                                           # goals a side a match: margin error -> log-rate shift


def american(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return round(-100 * p / (1 - p)) if p >= 0.5 else round(100 * (1 - p) / p)


def rate_sd(share):
    try:
        import rank_odds
        v = rank_odds.sd_of('soccer', share)
        if v:
            return v
    except Exception:
        pass
    return math.sqrt(0.09 + 0.054 * share)


class Live:
    """the ratings at today's date, and what the sims and tables need from them"""
    def __init__(self, P, rows):
        self.P = P
        self.rows = rows
        self.R = run(rows, P, totals=True)
        self.names = D.load(NAMES) if os.path.exists(NAMES) else {}
        for r in rows:
            for c in ('h', 'a'):
                # FotMob's spelling only for clubs ESPN never named
                if r.get(c + 'n') and not (r.get('src') == 'fm' and r[c] in self.names):
                    self.names[r[c]] = [r[c + 'n'], r.get(c + 'ab') or abbr(r[c + 'n'])]

    def lam(self, r):
        self.R.prep(r)
        return self.R.lambdas(r)

    def absr(self, t):
        R = self.R
        L = R.lg.get(t, 'x')
        a, d = R.eff(t)
        return R.s[L] + a + R.env[L] / 2, R.s[L] + d - R.env[L] / 2

    def base(self, S):
        """the average big-five club this season: its attack and defence"""
        ts = [t for lg in D.BIG5 for t in self.R.members.get((lg, S), ())]
        ab = [self.absr(t) for t in ts]
        return sum(x[0] for x in ab) / len(ab), sum(x[1] for x in ab) / len(ab)


def table(rows):
    """league table so far: club -> [played, won, drawn, lost, gf, ga, pts]"""
    T = defaultdict(lambda: [0, 0, 0, 0, 0, 0, 0])
    for r in rows:
        if r.get('hs') is None:
            continue
        h, a = T[r['h']], T[r['a']]
        for x, gf, ga in ((h, r['hs'], r['as']), (a, r['as'], r['hs'])):
            x[0] += 1; x[4] += gf; x[5] += ga
            if gf > ga:
                x[1] += 1; x[6] += 3
            elif gf == ga:
                x[2] += 1; x[6] += 1
            else:
                x[3] += 1
    return T


SIMBT = os.path.join(ROOT, 'data', 'soccer_sim_backtest.json')


def league_knobs():
    """(shrink, sd before matchday 1, sd at the end) for the league sims: the pooled best of
    scripts/soccer_sim_backtest.py (walk-forward Brier of title, top four and relegation from matchdays 0/9/19/28,
    2017-26), else None (no shrink, rate_sd)"""
    try:
        a, s0, s1 = json.load(open(SIMBT))['pooledBest']
        return float(a), float(s0), float(s1)
    except (OSError, KeyError, ValueError, TypeError):
        return None


def sim_matches(L, fx, teams, rng, n, share, knobs=None, with_draws=False, draws=None):
    """goals for every fixture in every sim (n x fixtures), each club's strength drawn once a sim. knobs: league
    sims only, attack and defence pulled toward the league mean by shrink x share left, and the tuned rating sd"""
    ix = {t: i for i, t in enumerate(teams)}
    sd = rate_sd(share)
    if knobs:
        sd = math.sqrt(max(0.0, knobs[2] ** 2 + (knobs[1] ** 2 - knobs[2] ** 2) * share))
    dl = draws if draws is not None else rng.normal(0.0, sd, (n, len(teams)))
    if not fx:
        z = np.zeros((n, 0), int)
        return (z, z, dl) if with_draws else (z, z)
    lh = np.array([L.lam(r)[0] for r in fx]); la = np.array([L.lam(r)[1] for r in fx])
    hi = np.array([ix[r['h']] for r in fx]); ai = np.array([ix[r['a']] for r in fx])
    if knobs:
        a = knobs[0]
        E = np.array([L.R.eff(t) for t in teams])
        dA, dD = E[:, 0] - E[:, 0].mean(), E[:, 1] - E[:, 1].mean()
        f = a * share
        lh = lh * np.exp(-f * (dA[hi] - dD[ai])); la = la * np.exp(-f * (dA[ai] - dD[hi]))
    sh = (dl[:, hi] - dl[:, ai]) / (2 * GPM)
    # big-five fixtures: goals at the league's scoring level, draws as often as the game model has them (level)
    f = np.array([level(r['lg'], D.season_of(r['day'], r['lg'])) for r in fx])
    q = np.array([draw_share(x, y, k, L.P['rho']) if r['lg'] in D.BIG5 else 0.0 for r, x, y, k in zip(fx, lh, la, f)])
    gh, ga = level_goals(rng, (f * lh)[None, :] * np.exp(sh), (f * la)[None, :] * np.exp(-sh), q[None, :])
    return (gh, ga, dl) if with_draws else (gh, ga)


def rank_sim(teams, T0, fx, gh, ga, rng):
    """final positions (n x clubs, 0 = top) and points: points, goal difference, goals scored, then a coin flip"""
    n = gh.shape[0]
    ix = {t: i for i, t in enumerate(teams)}
    pts = np.tile(np.array([T0[t][6] for t in teams], float), (n, 1))
    gd = np.tile(np.array([T0[t][4] - T0[t][5] for t in teams], float), (n, 1))
    gf = np.tile(np.array([T0[t][4] for t in teams], float), (n, 1))
    for j, r in enumerate(fx):
        h, a = ix[r['h']], ix[r['a']]
        x, y = gh[:, j], ga[:, j]
        pts[:, h] += np.where(x > y, 3, np.where(x == y, 1, 0)); pts[:, a] += np.where(y > x, 3, np.where(x == y, 1, 0))
        gd[:, h] += x - y; gd[:, a] += y - x; gf[:, h] += x; gf[:, a] += y
    key = pts * 1e6 + (gd + 500) * 1e3 + gf + rng.random(pts.shape)
    order = np.argsort(-key, axis=1)
    pos = np.empty_like(order)
    rows_ = np.arange(n)[:, None]
    pos[rows_, order] = np.arange(len(teams))[None, :]
    return pos, pts, gd


def season_rows(L, lg, S, groups=None):
    """league matches of season S; with groups (club -> conference), the regular season only: no all-star game, no
    play-offs"""
    return [r for r in L.rows if r['lg'] == lg and D.season_of(r['day'], lg) == S
            and (r.get('hs') is not None or r['st'] not in ('abandoned', 'canceled', 'cancelled'))
            and (groups is None or r['h'] in groups and r['a'] in groups
                 and r.get('slug') in (None, 'regular-season', 'sprint-season'))]


def split_phase(rs, G):
    """(regular-phase rows, post-split rows): a match is post-split once either club has played G before it"""
    k = Counter()
    reg, post = [], []
    for r in sorted(rs, key=lambda r: (r['day'], r.get('t') or '', str(r['id']))):
        (reg if k[r['h']] < G and k[r['a']] < G else post).append(r)
        k[r['h']] += 1; k[r['a']] += 1
    return reg, post


def league_odds(L, lg, S, rng, n=SIMS):
    groups = D.espn_groups(lg) if lg == MLS else None
    rs = season_rows(L, lg, S, groups)
    teams = sorted({r['h'] for r in rs} | {r['a'] for r in rs})
    nt = len(teams)
    if not teams:                       # a season listed without a league match this reader knows: the caller falls back
        return None
    gpc = SPRINT.get((lg, S)) or GP.get(lg, 2 * (nt - 1))
    sp = SPLIT.get(lg)
    reg, post = split_phase(rs, sp[0]) if sp else (rs, [])
    played = [r for r in rs if r.get('hs') is not None]
    fx = [r for r in reg if r.get('hs') is None] + unlisted(reg, teams, sp[0] if sp else gpc, lg)
    T0 = table(played)
    total = nt * (sp[0] if sp else gpc) // 2 + (sum(m * k // 2 for m, k in sp[1]) if sp else 0)
    if sp:
        # post-split matches still to come: the ones listed, or (before the split's fixtures are out) every pairing
        # the format calls for, drawn inside each simulated group
        pfx = [r for r in post if r.get('hs') is None]
        left = len(fx) + (len(pfx) if post else sum(m * k // 2 for m, k in sp[1]))
    else:
        left = len(fx)
    share = left / max(1, total)
    knobs = league_knobs()
    gh, ga, dl = sim_matches(L, fx, teams, rng, n, share, knobs, with_draws=True)
    ix = {t: i for i, t in enumerate(teams)}
    pts, gd, gf = accumulate(teams, table([r for r in reg if r.get('hs') is not None]), fx, gh, ga)
    tie = None if sp else first_tie(lg, teams, pts, [r for r in reg if r.get('hs') is not None], fx, gh, ga)
    if not sp:
        pos = ranks(pts, gd, gf, rng, tie)
    else:
        pos = ranks(pts, gd, gf, rng)                       # standing at the split
        seat = np.argsort(pos, axis=1)
        if len(sp) > 2 and sp[2] == 'halve':
            pts = pts / 2
        group = np.zeros((n, nt), int)
        off = 0
        for g, (m, k) in enumerate(sp[1]):
            group[np.arange(n)[:, None], seat[:, off:off + m]] = g
            off += m
        if post:
            # the split is set: play the listed post-split matches
            pp = [r for r in post if r.get('hs') is not None]
            for r in pp:
                h, a = ix[r['h']], ix[r['a']]
                x, y = r['hs'], r['as']
                pts[:, h] += 3 if x > y else (1 if x == y else 0); pts[:, a] += 3 if y > x else (1 if x == y else 0)
                gd[:, h] += x - y; gd[:, a] += y - x; gf[:, h] += x; gf[:, a] += y
            if pfx:
                ph, pa = sim_matches(L, pfx, teams, rng, n, share, knobs, draws=dl)
                p2, g2, f2 = accumulate(teams, defaultdict(lambda: [0] * 7), pfx, ph, pa)
                pts += p2; gd += g2; gf += f2
        else:
            post_pairs(L, lg, teams, sp[1], seat, dl, pts, gd, gf, rng, share, knobs)
        key = -group * 1e9 + pts * 1e6 + (gd + 500) * 1e3 + gf + rng.random(pts.shape)
        order = np.argsort(-key, axis=1)
        pos = np.empty_like(order)
        pos[np.arange(n)[:, None], order] = np.arange(nt)[None, :]
    auto, po = REL[lg]
    out = {}
    for i, t in enumerate(teams):
        p = pos[:, i]
        x = T0[t]
        out[t] = {'rec': f'{x[1]}-{x[2]}-{x[3]}', 'pts': x[6], 'gp': x[0], 'gd': x[4] - x[5], 'gf': x[4],
                  'xpts': round(float(pts[:, i].mean()), 1), 'xgd': round(float(gd[:, i].mean()), 1),
                  'title': round(float((p == 0).mean()), 4), 'top4': round(float((p < 4).mean()), 4),
                  'rel': round(float((p >= nt - auto).mean()), 4),
                  'relpo': round(float(((p >= nt - auto - po) & (p < nt - auto)).mean()), 4) if po else None,
                  'pos': round(float(p.mean()) + 1, 1)}
        if sp:
            out[t]['top6'] = round(float((p < sp[1][0][0]).mean()), 4)
    if groups:
        por = [r for r in L.rows if r['lg'] == lg and D.season_of(r['day'], lg) == S and 'playoff' in (r.get('slug') or '')
              or r['lg'] == lg and D.season_of(r['day'], lg) == S and r.get('slug') == 'mls-cup']
        mls_playoffs(L, lg, teams, groups, pts, gd, gf, dl, rng, share, knobs, por, out, sprint=(lg, S) in SPRINT, tie=tie)
    return out, left, total, teams


def mls_playoffs(L, lg, teams, groups, pts, gd, gf, dl, rng, share, knobs, po, out, sprint=False, tie=None):
    """MLS play-offs (2024+ format) on each simulated final table: the top 9 in each conference; 8 v 9 wild card at
    8; round one best of three (1 v wild card, 2 v 7, 3 v 6, 4 v 5; the better seed hosts games 1 and 3); then one
    match a round, the better seed at home (1/WC v 4/5, 2/7 v 3/6, conference final); MLS Cup at the club with more
    points. Wild card and round one level after 90 go straight to penalties; later rounds play 30 minutes of extra
    time first. Penalties are a coin flip. Play-off matches already played are kept (po). Adds conf, cpos (mean
    conference place), po (top 9), r1 (top 7: straight to round one), cf (conference title), cup (MLS Cup).
    sprint (2027): the top 8, no wild card, one match a round (1 v 8, 4 v 5, 2 v 7, 3 v 6), so r1 is po."""
    n, nt = pts.shape
    ar = np.arange(n)
    ix = {t: i for i, t in enumerate(teams)}
    day = dt.date.today().isoformat()
    LH = np.zeros((nt, nt)); LA = np.zeros((nt, nt))
    for i, t in enumerate(teams):
        for j, u in enumerate(teams):
            if i != j:
                LH[i, j], LA[i, j] = L.lam({'h': t, 'a': u, 'lg': lg, 'day': day, 'neu': 0})
    if knobs:
        E = np.array([L.R.eff(t) for t in teams])
        dA, dD = E[:, 0] - E[:, 0].mean(), E[:, 1] - E[:, 1].mean()
        f = knobs[0] * share
        LH = LH * np.exp(-f * (dA[:, None] - dD[None, :])); LA = LA * np.exp(-f * (dA[None, :] - dD[:, None]))
    # finished play-off matches: pair -> winners in date order
    done = defaultdict(list)
    for r in sorted(po, key=lambda r: r['day']):
        if r.get('hs') is None or r['h'] not in ix or r['a'] not in ix:
            continue
        w = r['h'] if r['hs'] > r['as'] else r['a'] if r['as'] > r['hs'] else (r['h'] if r.get('hw') else r['a'])
        done[frozenset((ix[r['h']], ix[r['a']]))].append(ix[w])

    def game(x, y, et, k=0):
        """winner of x (home) v y, or the k-th listed result between them"""
        s_ = (dl[ar, x] - dl[ar, y]) / (2 * GPM)
        lh, la = LH[x, y] * np.exp(s_), LA[x, y] * np.exp(-s_)
        g1, g2 = rng.poisson(lh).astype(float), rng.poisson(la).astype(float)
        if et:
            lv = g1 == g2
            g1 = g1 + np.where(lv, rng.poisson(lh / 3), 0); g2 = g2 + np.where(lv, rng.poisson(la / 3), 0)
        w = np.where(g1 > g2, x, np.where(g2 > g1, y, np.where(rng.random(n) < 0.5, x, y)))
        for pair, ws in done.items():
            if len(ws) > k:
                a, b = tuple(pair)
                m = ((x == a) & (y == b)) | ((x == b) & (y == a))
                w = np.where(m, ws[k], w)
        return w

    def bo3(x, y):
        w1, w2 = game(x, y, False, 0), game(y, x, False, 1)
        w3 = game(x, y, False, 2)
        return np.where(w1 == w2, w1, w3)
    seats = 8 if sprint else 9
    key = order_key(pts, gd, gf, rng, tie)
    seed = np.zeros((n, nt), int)
    champ = {}
    res = {k: np.zeros((n, nt)) for k in ('po', 'r1', 'cf', 'sf', 'cfin')}
    sdk = {}                                                       # conference: (n x 9) seed k's club
    for c in sorted({groups[t] for t in teams}):
        cols = np.array([ix[t] for t in teams if groups[t] == c])
        order = cols[np.argsort(-key[:, cols], axis=1)]          # n x conference size: seed k's club
        seed[ar[:, None], order] = np.arange(len(cols))[None, :]
        S_ = [order[:, k] for k in range(min(seats, len(cols)))]

        def single(x, y):
            hx = seed[ar, x] < seed[ar, y]
            return game(np.where(hx, x, y), np.where(hx, y, x), True)
        r1 = single if sprint else bo3
        wc = S_[7] if sprint else game(S_[7], S_[8], False)
        a, b, c_, d_ = r1(S_[0], wc), r1(S_[3], S_[4]), r1(S_[1], S_[6]), r1(S_[2], S_[5])
        for x in (a, b, c_, d_):
            res['sf'][ar, x] = 1
        f1, f2 = single(a, b), single(c_, d_)
        res['cfin'][ar, f1] = 1; res['cfin'][ar, f2] = 1
        champ[c] = single(f1, f2)
        sdk[c] = np.stack(S_, 1)
        for k in range(len(S_)):
            res['po'][ar, S_[k]] = 1
            if k < 7 or sprint:
                res['r1'][ar, S_[k]] = 1
        res['cf'][ar, champ[c]] = 1
    cs = list(champ.values())
    cup = np.zeros((n, nt))
    if len(cs) == 2:
        x, y = cs
        hx = key[ar, x] >= key[ar, y]
        cup[ar, game(np.where(hx, x, y), np.where(hx, y, x), True)] = 1
    for i, t in enumerate(teams):
        out[t].update(conf=groups[t], cpos=round(float(seed[:, i].mean()) + 1, 1),
                      po=round(float(res['po'][:, i].mean()), 4), r1=round(float(res['r1'][:, i].mean()), 4),
                      cf=round(float(res['cf'][:, i].mean()), 4), cup=round(float(cup[:, i].mean()), 4))
    import bracket as BK_

    def _pw(a, b, kk, seed):                          # the bracket's percent: this game or series through the sim's own game()
        xa, xb = ix[a], ix[b]
        X, Y = np.full(n, xa), np.full(n, xb)
        if kk == 'po' and seed.get(a) == 8 and not sprint:
            w = game(X, Y, False)
        elif kk == 'po' and not sprint:
            w = bo3(X, Y)
        elif seed.get(a, 99) <= seed.get(b, 99):
            w = game(X, Y, True)
        else:
            w = game(Y, X, True)
        return float((w == xa).mean())
    BK_.PW = _pw
    try:
        mls_bracket(L, teams, sdk, res, cup, n, po, sprint)
    except Exception as e:            # the bracket keeps its last file rather than stop the build
        print('mls bracket failed:', repr(e), flush=True)
    BK_.PW = None


def mls_bracket(L, teams, sdk, res, cup, n, po=None, sprint=False):
    """data/brackets/soccer.json: MLS seed odds 1-9 a conference and the projected bracket (scripts/bracket.py). po: the
    play-off rows; a match already played carries done and each side's goals (sc), a round-one series each side's wins
    (g) and done once one side has two"""
    import bracket as BK
    res_by = defaultdict(list)                       # pair -> [(winner, {club: goals})] in date order
    for r in sorted(po or [], key=lambda r: r['day']):
        if r.get('hs') is None or r.get('as') is None:
            continue
        w = r['h'] if r['hs'] > r['as'] else r['a'] if r['as'] > r['hs'] else (r['h'] if r.get('hw') else r['a'])
        res_by[frozenset((r['h'], r['a']))].append((w, {r['h']: r['hs'], r['a']: r['as']}))

    def mark(g, series=False):
        a, b = g.get('a'), g.get('b')
        rs = res_by.get(frozenset((a['t'], b['t']))) if a and b else None
        if not rs:
            return g
        if series:
            wins = {a['t']: sum(w == a['t'] for w, _ in rs), b['t']: sum(w == b['t'] for w, _ in rs)}
            a['g'], b['g'] = wins[a['t']], wins[b['t']]
            won = next((t for t, v in wins.items() if v >= 2), None)
            if won:
                g['w'], g['done'] = won, 1
        else:
            w, sc = rs[0]
            g['w'], g['done'] = w, 1
            a['sc'], b['sc'] = int(sc[a['t']]), int(sc[b['t']])
        return g
    seats = 8 if sprint else 9
    tal = BK.Tally({c: seats for c in sdk}, ['po'])
    tal.n = n
    for c, M in sdk.items():
        for k in range(M.shape[1]):
            ids, cnt = np.unique(M[:, k], return_counts=True)
            for i, m in zip(ids, cnt):
                tal.seed[c].setdefault(teams[i], [0] * seats)[k] += int(m)
    proj, _, sd = tal.project()
    odds = {t: {'po': round(float(res['po'][:, i].mean()), 3), 'sf': round(float(res['sf'][:, i].mean()), 3),
                'cfin': round(float(res['cfin'][:, i].mean()), 3), 'cf': round(float(res['cf'][:, i].mean()), 3),
                'cup': round(float(cup[:, i].mean()), 3)} for i, t in enumerate(teams)}
    odds = {t: o for t, o in odds.items() if o['po'] >= 0.005}
    # r1 reach = in round one: seeds 1-7 and the wild-card winner; the wild card goes to the side more likely in round one
    secs, champ = [], {}
    for c in sdk:
        S_ = [r['t'] for r in proj[c]]
        seed = {t: i + 1 for i, t in enumerate(S_)}
        wc = None if sprint else mark(BK.game(S_[7], S_[8], seed, odds, 'po', 'sf'))
        r1 = [mark(BK.game(a, b, seed, odds, 'po', 'sf'), not sprint)
              for a, b in ((S_[0], wc['w'] if wc else S_[7]), (S_[3], S_[4]), (S_[1], S_[6]), (S_[2], S_[5]))]
        sf = [mark(BK.game(r1[0]['w'], r1[1]['w'], seed, odds, 'sf', 'cfin')), mark(BK.game(r1[2]['w'], r1[3]['w'], seed, odds, 'sf', 'cfin'))]
        cfg = mark(BK.game(sf[0]['w'], sf[1]['w'], seed, odds, 'cfin', 'cf'))
        champ[c] = cfg['w']
        secs.append({'name': c, 'rounds': ([{'name': 'Wild card', 'games': [wc]}] if wc else []) + [{'name': 'Round one', 'games': r1},
                                          {'name': 'Conf semis', 'games': sf}, {'name': 'Conf final', 'games': [cfg]}]})
    cs = list(champ.values())
    if len(cs) == 2:
        fg = mark(BK.game(cs[0], cs[1], {}, odds, 'cf', 'cup'))
        secs.append({'name': 'MLS Cup', 'rounds': [{'name': 'MLS Cup', 'games': [fg]}], 'champ': {'t': fg['w'], 'p': odds[fg['w']]['cup']}})
    nm = {t: {'n': (L.names.get(t) or [t, t])[0], 'a': (L.names.get(t) or [t, t])[1], 'logo': f'/img/soccer/{t}.png'} for t in teams}
    BK.save('soccer', BK.payload(dt.date.today().isoformat(), n, tal, proj, odds, sd, secs,
                                 [['po', 'Playoff'], ['sf', 'Conf semis'], ['cfin', 'Conf final'], ['cf', 'Final'], ['cup', 'Cup']], nm,
                                 league='MLS'))


def unlisted(reg, teams, G, lg):
    """regular-phase matches the source hasn't listed yet (FotMob carries the Swiss league's first 22 rounds before
    the third round robin is drawn): each pair meets G / (clubs - 1) times; the missing meetings go to the club with
    fewer home matches against the other so far"""
    nt = len(teams)
    per = G // max(1, nt - 1)
    met = Counter(); home = Counter()
    for r in reg:
        met[frozenset((r['h'], r['a']))] += 1; home[(r['h'], r['a'])] += 1
    if len(reg) >= nt * G // 2:
        return []
    last = max((r['day'] for r in reg), default=dt.date.today().isoformat())
    out = []
    for i, t in enumerate(teams):
        for u in teams[i + 1:]:
            for k in range(per - met[frozenset((t, u))]):
                h, a = (t, u) if home[(t, u)] <= home[(u, t)] else (u, t)
                home[(h, a)] += 1
                out.append({'id': f'gen-{h}-{a}-{k}', 'lg': lg, 'day': last, 'h': h, 'a': a, 'st': 'SCHED', 'neu': 0})
    return out


def accumulate(teams, T0, fx, gh, ga):
    """points, goal difference and goals scored (n sims x clubs): the table so far plus the simulated fixtures"""
    n = gh.shape[0]
    ix = {t: i for i, t in enumerate(teams)}
    pts = np.tile(np.array([T0[t][6] for t in teams], float), (n, 1))
    gd = np.tile(np.array([T0[t][4] - T0[t][5] for t in teams], float), (n, 1))
    gf = np.tile(np.array([T0[t][4] for t in teams], float), (n, 1))
    for j, r in enumerate(fx):
        h, a = ix[r['h']], ix[r['a']]
        x, y = gh[:, j], ga[:, j]
        pts[:, h] += np.where(x > y, 3, np.where(x == y, 1, 0)); pts[:, a] += np.where(y > x, 3, np.where(x == y, 1, 0))
        gd[:, h] += x - y; gd[:, a] += y - x; gf[:, h] += x; gf[:, a] += y
    return pts, gd, gf


# ties on points: the league's own first tiebreak, ahead of goal difference. Read off every ESPN final table 2011-12 to
# 2025-26 where the two rules part (scripts/research/audit_jan02/soccer/ties.py): head to head 12 of 12 in La Liga, 10 of
# 10 in Serie A, 11 of 11 in Portugal and 6 of 6 in Turkey since 2014-15; wins 25 of 26 in MLS; goal difference elsewhere
H2H = {'esp.1', 'ita.1', 'por.1', 'tur.1'}


def first_tie(lg, teams, pts, played, fx, gh, ga):
    """(n sims x clubs) the tiebreak that comes before goal difference: head-to-head points and then goal difference
    among the clubs level on points (H2H), or wins (MLS); None where goal difference is first"""
    if lg not in H2H and lg != MLS:
        return None
    n, nt = pts.shape
    ix = {t: i for i, t in enumerate(teams)}
    ms = [(ix[r['h']], ix[r['a']], r['hs'], r['as']) for r in played] + \
         [(ix[r['h']], ix[r['a']], gh[:, j], ga[:, j]) for j, r in enumerate(fx)]
    hp, hg = np.zeros((n, nt)), np.zeros((n, nt))
    for h, a, x, y in ms:
        if lg == MLS:
            hp[:, h] += np.greater(x, y); hp[:, a] += np.greater(y, x)
            continue
        lv = pts[:, h] == pts[:, a]
        d = np.subtract(x, y)
        hp[:, h] += lv * np.where(d > 0, 3, np.where(d == 0, 1, 0)); hp[:, a] += lv * np.where(d < 0, 3, np.where(d == 0, 1, 0))
        hg[:, h] += lv * d; hg[:, a] -= lv * d
    return hp * 500 + hg + 250


def order_key(pts, gd, gf, rng, tie=None):
    """one number a club sorts by: points, the league's first tiebreak, goal difference, goals scored, a coin flip"""
    return pts * 1e12 + (0 if tie is None else tie * 1e6) + (gd + 500) * 1e3 + gf + rng.random(pts.shape)


def ranks(pts, gd, gf, rng, tie=None):
    """positions (0 = top)"""
    key = order_key(pts, gd, gf, rng, tie)
    order = np.argsort(-key, axis=1)
    pos = np.empty_like(order)
    pos[np.arange(pts.shape[0])[:, None], order] = np.arange(pts.shape[1])[None, :]
    return pos


def post_pairs(L, lg, teams, groups, seat, dl, pts, gd, gf, rng, share, knobs):
    """the post-split rounds before their fixtures are out: inside each simulated group every pair meets home and
    away (a club's group matches = 2 x (size - 1)) or once with a coin-flip host (= size - 1)"""
    n, nt = seat.shape
    day = dt.date.today().isoformat()
    LH = np.zeros((nt, nt)); LA = np.zeros((nt, nt))
    for i, t in enumerate(teams):
        for j, u in enumerate(teams):
            if i != j:
                LH[i, j], LA[i, j] = L.lam({'h': t, 'a': u, 'lg': lg, 'day': day, 'neu': 0})
    if knobs:
        E = np.array([L.R.eff(t) for t in teams])
        dA, dD = E[:, 0] - E[:, 0].mean(), E[:, 1] - E[:, 1].mean()
        f = knobs[0] * share
        LH = LH * np.exp(-f * (dA[:, None] - dD[None, :])); LA = LA * np.exp(-f * (dA[None, :] - dD[:, None]))
    ar = np.arange(n)
    off = 0
    for m, k in groups:
        legs = 2 if k == 2 * (m - 1) else 1 if k == m - 1 else 0
        for i in range(m):
            for j in range(i + 1, m):
                for leg in range(legs):
                    x, y = seat[:, off + i], seat[:, off + j]
                    if legs == 1:
                        sw = rng.random(n) < 0.5
                        x, y = np.where(sw, y, x), np.where(sw, x, y)
                    elif leg:
                        x, y = y, x
                    s = (dl[ar, x] - dl[ar, y]) / (2 * GPM)
                    g1, g2 = rng.poisson(LH[x, y] * np.exp(s)), rng.poisson(LA[x, y] * np.exp(-s))
                    pts[ar, x] += np.where(g1 > g2, 3, np.where(g1 == g2, 1, 0))
                    pts[ar, y] += np.where(g2 > g1, 3, np.where(g1 == g2, 1, 0))
                    gd[ar, x] += g1 - g2; gd[ar, y] += g2 - g1; gf[ar, x] += g1; gf[ar, y] += g2
        off += m


# --- UEFA: league phase, then the knockout bracket
KO_ROUNDS = ('po', 'r16', 'qf', 'sf', 'fin')
KO_SIZE = {'po': 8, 'r16': 8, 'qf': 4, 'sf': 2, 'fin': 1}
KO_REACH = {'r16': 'r16', 'qf': 'qf', 'sf': 'sf', 'fin': 'fin'}     # entrants of a round -> the reach odds key


def tie(L, hi, lo, rng, n, dl, ix, venue_rows, leg1=None):
    """two-legged ties, n sims: lo hosts leg 1, hi (better league-phase rank) leg 2; extra time at hi, then
    penalties as a coin flip; no away goals. hi, lo: arrays of club indices (n). leg1: (lo goals, hi goals) when the
    first leg has been played (only leg 2 is drawn). Returns the winner index array"""
    lam = venue_rows
    lh1, la1 = lam(lo, hi)              # leg 1: lo at home
    lh2, la2 = lam(hi, lo)              # leg 2: hi at home
    s1 = (dl[np.arange(n), lo] - dl[np.arange(n), hi]) / (2 * GPM)
    if leg1 is None:
        g_lo = rng.poisson(lh1 * np.exp(s1)) + rng.poisson(la2 * np.exp(s1))
        g_hi = rng.poisson(la1 * np.exp(-s1)) + rng.poisson(lh2 * np.exp(-s1))
    else:
        g_lo = leg1[0] + rng.poisson(la2 * np.exp(s1))
        g_hi = leg1[1] + rng.poisson(lh2 * np.exp(-s1))
    lvl = g_lo == g_hi
    e_hi = rng.poisson(lh2 * np.exp(-s1) / 3); e_lo = rng.poisson(la2 * np.exp(s1) / 3)
    pen = rng.random(n) < 0.5
    hi_wins = (g_hi > g_lo) | (lvl & ((e_hi > e_lo) | ((e_hi == e_lo) & pen)))
    return np.where(hi_wins, hi, lo)


def final(L, x, y, rng, n, dl, lamn):
    lh, la = lamn(x, y)
    s = (dl[np.arange(n), x] - dl[np.arange(n), y]) / (2 * GPM)
    gx, gy = rng.poisson(lh * np.exp(s)), rng.poisson(la * np.exp(-s))
    ex_, ey = rng.poisson(lh * np.exp(s) / 3), rng.poisson(la * np.exp(-s) / 3)
    pen = rng.random(n) < 0.5
    return np.where((gx > gy) | ((gx == gy) & ((ex_ > ey) | ((ex_ == ey) & pen))), x, y)


def ko_start(S):
    """the league phase ends in late January; a cup match from February 1 on is a knockout match"""
    return f'{S}-02-01'


def ko_round(r):
    """ESPN's series title or season slug -> po / r16 / qf / sf / fin; a knockout match with neither and no leg is
    the final"""
    s = f"{r.get('ser') or ''} {r.get('slug') or ''}".lower().replace('-', ' ')
    if 'playoff' in s or 'play off' in s:
        return 'po'
    if '16' in s:
        return 'r16'
    if 'quarter' in s:
        return 'qf'
    if 'semi' in s:
        return 'sf'
    if 'final' in s or not r.get('leg'):
        return 'fin'
    return None


def lp_order(played, teams):
    """final league-phase table, UEFA's order: points, goal difference, goals, away goals, wins, away wins, then the
    opponents' points, goal difference and goals"""
    T = {t: dict(p=0, gd=0, gf=0, agf=0, w=0, aw=0, opp=[]) for t in teams}
    for r in played:
        for t, o, gf, ga, away in ((r['h'], r['a'], r['hs'], r['as'], 0), (r['a'], r['h'], r['as'], r['hs'], 1)):
            x = T[t]
            x['p'] += 3 if gf > ga else 1 if gf == ga else 0
            x['gd'] += gf - ga; x['gf'] += gf; x['opp'].append(o)
            if gf > ga:
                x['w'] += 1; x['aw'] += away
            if away:
                x['agf'] += gf
    def key(t):
        x = T[t]
        return (x['p'], x['gd'], x['gf'], x['agf'], x['w'], x['aw'], sum(T[o]['p'] for o in x['opp']),
                sum(T[o]['gd'] for o in x['opp']), sum(T[o]['gf'] for o in x['opp']))
    return sorted(teams, key=lambda t: (tuple(-v for v in key(t)), t))


def ko_ties(rows, ok):
    """the knockout ties ESPN lists, by round: {round: [tie]}; tie = {lo (leg-1 host, or the final's home side), hi,
    leg1: (lo, hi goals) once leg 1 is played, agg: (lo, hi) on the legs played, pen: (lo, hi) after a shoot-out,
    w: the winner once decided}. Ties with a side outside ok (a placeholder) are left out"""
    by = defaultdict(list)
    for r in rows:
        k = ko_round(r)
        if k:
            by[(k, frozenset((r['h'], r['a'])))].append(r)
    out = defaultdict(list)
    for (k, pair), legs in sorted(by.items(), key=lambda kv: (KO_ROUNDS.index(kv[0][0]), min(r['day'] for r in kv[1]))):
        if len(pair) != 2 or not pair <= ok:
            continue
        legs.sort(key=lambda r: (r.get('leg') or 0, r['day']))
        f = legs[0]
        t = {'lo': f['h'], 'hi': f['a'], 'leg1': None, 'agg': None, 'pen': None, 'w': None}
        if k == 'fin':
            if f.get('hs') is not None:
                t['agg'] = (f['hs'], f['as'])
                if f.get('hp') is not None and f['hp'] != f['ap']:
                    t['pen'] = (f['hp'], f['ap'])
                hw = f['hs'] > f['as'] or f['hs'] == f['as'] and (t['pen'][0] > t['pen'][1] if t['pen'] else bool(f.get('hw')))
                t['w'] = f['h'] if hw else f['a']
            out[k].append(t)
            continue
        if f.get('hs') is None:
            out[k].append(t)
            continue
        t['leg1'] = t['agg'] = (f['hs'], f['as'])
        s = legs[1] if len(legs) > 1 else None
        if s is not None and s.get('hs') is not None and s['h'] == t['hi']:
            lo_g, hi_g = f['hs'] + s['as'], f['as'] + s['hs']
            t['agg'] = (lo_g, hi_g)
            if s.get('hp') is not None and s['hp'] != s['ap']:
                t['pen'] = (s['ap'], s['hp'])
            if lo_g != hi_g:
                t['w'] = t['lo'] if lo_g > hi_g else t['hi']
            elif t['pen']:
                t['w'] = t['lo'] if t['pen'][0] > t['pen'][1] else t['hi']
            else:
                t['w'] = t['hi'] if s.get('hw') else t['lo']
        out[k].append(t)
    return dict(out)


def ko_plan(order, real=None):
    """the knockout tree from the league-phase order (club ids, 1st first) and the ties ESPN lists (ko_ties). A round
    uses the real pairings once all its ties are listed and every side in them won a decided tie of the round
    before (or has a bye); otherwise UEFA's seeding: play-off 9-16 v 17-24 (9 v 24, 10 v 23 shown; drawn within each
    seeding pair in the sims), 1/2 v the 15-18 winners, 3/4 v 13-14/19-20, 5/6 v 11-12/21-22, 7/8 v 9-10/23-24, then
    1/2 v 7/8 and 3/4 v 5/6 in each half. Nodes: {r, src: [a, b] (('t', club) or ('n', node)), key (best seed index
    the tie can hold), grp (a pair of nodes whose b sides are drawn), tie (the real tie or None), kids}"""
    real = real or {}
    seed = {t: i for i, t in enumerate(order)}
    nodes, rounds = [], {}

    def add(r, a, b, key, grp=None, tie_=None, kids=()):
        nodes.append({'r': r, 'src': [a, b], 'key': key, 'grp': grp, 'tie': tie_, 'kids': list(kids)})
        return len(nodes) - 1

    def from_real(r, prev, byes):
        """real ties of round r, or None when they can't stand in for the drawn pairing yet"""
        ts = real.get(r) or []
        if len(ts) != KO_SIZE[r]:
            return None
        came = {t: (None, seed.get(t, 99)) for t in byes}
        for i in prev:
            if nodes[i]['tie'] is None or nodes[i]['tie']['w'] is None:
                return None
            came[nodes[i]['tie']['w']] = (i, nodes[i]['key'])
        if any(t not in came for x in ts for t in (x['lo'], x['hi'])):
            return None
        out = []
        for x in ts:
            a, b = sorted((x['lo'], x['hi']), key=lambda t: came[t][1])
            out.append(add(r, ('t', a), ('t', b), came[a][1], tie_=x, kids=[k for k in (came[a][0], came[b][0]) if k is not None]))
        return out

    po = None
    if len(real.get('po') or []) == KO_SIZE['po']:
        po = []
        for x in real['po']:
            a, b = sorted((x['lo'], x['hi']), key=lambda t: seed.get(t, 99))
            po.append(add('po', ('t', a), ('t', b), seed.get(a, 99), tie_=x))
    if po is None:
        po = []
        for k in range(4):
            a, b = 8 + 2 * k, 23 - 2 * k
            po.append(add('po', ('t', order[a]), ('t', order[b]), a, grp=('po', k)))
            po.append(add('po', ('t', order[a + 1]), ('t', order[b - 1]), a + 1, grp=('po', k)))
    rounds['po'] = po
    r16 = from_real('r16', po, order[:8])
    if r16 is None:
        ps = sorted(po, key=lambda i: nodes[i]['key'])
        r16 = []
        for k in range(4):
            g = ps[2 * (3 - k): 2 * (3 - k) + 2]
            for j in range(2):
                r16.append(add('r16', ('t', order[2 * k + j]), ('n', g[j]), 2 * k + j, grp=('r16', k), kids=[g[j]]))
    rounds['r16'] = r16
    qf = from_real('qf', r16, [])
    if qf is None:
        qf = []
        rs = sorted(r16, key=lambda i: nodes[i]['key'])
        for h in (0, 1):
            hv = rs[h::2]
            for x, y in ((hv[0], hv[3]), (hv[1], hv[2])):
                qf.append(add('qf', ('n', x), ('n', y), min(nodes[x]['key'], nodes[y]['key']), kids=[x, y]))
    rounds['qf'] = qf
    sf = from_real('sf', qf, [])
    if sf is None:
        qs = sorted(qf, key=lambda i: nodes[i]['key'])
        sf = [add('sf', ('n', qs[h]), ('n', qs[h + 2]), nodes[qs[h]]['key'], kids=[qs[h], qs[h + 2]]) for h in (0, 1)]
    rounds['sf'] = sf
    fin = from_real('fin', sf, [])
    if fin is None:
        fin = [add('fin', ('n', sf[0]), ('n', sf[1]), 0, kids=list(sf))]
    rounds['fin'] = fin
    return nodes, rounds


def ko_sim(L, plan, ix, pos, rng, n, dl, lam, lamn, reach):
    """every knockout tie in n sims on a fixed league-phase order: decided ties keep their winner, a tie with leg 1
    played draws leg 2 only, the rest are drawn whole. Adds round entrants and the winner to reach"""
    nodes, rounds = plan
    ar = np.arange(n)
    W = {}

    def side(s):
        return np.full(n, ix[s[1]]) if s[0] == 't' else W[s[1]]
    for r in KO_ROUNDS:
        A = {i: side(nodes[i]['src'][0]) for i in rounds[r]}
        B = {i: side(nodes[i]['src'][1]) for i in rounds[r]}
        grp = defaultdict(list)
        for i in rounds[r]:
            if nodes[i]['grp'] is not None:
                grp[nodes[i]['grp']].append(i)
        for g in grp.values():
            if len(g) == 2:
                sw = rng.random(n) < 0.5
                B[g[0]], B[g[1]] = np.where(sw, B[g[1]], B[g[0]]), np.where(sw, B[g[0]], B[g[1]])
        for i in rounds[r]:
            if r in KO_REACH:
                np.add.at(reach[KO_REACH[r]], A[i], 1); np.add.at(reach[KO_REACH[r]], B[i], 1)
            t = nodes[i]['tie']
            if t is not None and t['w'] is not None:
                W[i] = np.full(n, ix[t['w']])
            elif r == 'fin':
                W[i] = final(L, A[i], B[i], rng, n, dl, lamn)
            elif t is not None:
                W[i] = tie(L, np.full(n, ix[t['hi']]), np.full(n, ix[t['lo']]), rng, n, dl, ix, lam, leg1=t['leg1'])
            else:
                better = pos[ar, A[i]] < pos[ar, B[i]]
                W[i] = tie(L, np.where(better, A[i], B[i]), np.where(better, B[i], A[i]), rng, n, dl, ix, lam)
    np.add.at(reach['win'], W[rounds['fin'][0]], 1)


def uefa_odds(L, lg, S, rng, n=SIMS):
    rs = [r for r in L.rows if r['lg'] == lg and D.season_of(r['day'], lg) == S]
    lp = [r for r in rs if r['day'] < ko_start(S) and not r.get('leg') and not r.get('ser')
          and ((r.get('slug') or '').startswith('league') or r.get('slug') is None)]
    if not lp:
        return None
    teams = sorted({r['h'] for r in lp} | {r['a'] for r in lp})
    if len(teams) < 24:
        return None
    ix = {t: i for i, t in enumerate(teams)}
    played = [r for r in lp if r.get('hs') is not None]
    fx = [r for r in lp if r.get('hs') is None]
    T0 = table(played)
    share = len(fx) / max(1, len(lp))
    gh, ga = sim_matches(L, fx, teams, rng, n, share)
    pos, pts, gd = rank_sim(teams, T0, fx, gh, ga, rng)
    nt = len(teams)
    done = not fx                               # league phase over: the real table, then the real ties as they come
    if done:
        order = lp_order(played, teams)
        pos = np.tile(np.array([order.index(t) for t in teams]), (n, 1))
    # the same strength draws in the knockouts (a fresh draw: the sims are independent of sim_matches' draws but
    # each club keeps one strength through its run)
    dl = rng.normal(0.0, rate_sd(share), (n, nt))
    # pairwise expected goals, club i at home to club j (UEFA home edge), and at a neutral final
    LH = np.zeros((nt, nt)); LA = np.zeros((nt, nt)); NH = np.zeros((nt, nt)); NA = np.zeros((nt, nt))
    for i, t in enumerate(teams):
        for j, u in enumerate(teams):
            if i != j:
                LH[i, j], LA[i, j] = L.lam({'h': t, 'a': u, 'lg': lg, 'day': dt.date.today().isoformat(), 'neu': 0})
                NH[i, j], NA[i, j] = L.lam({'h': t, 'a': u, 'lg': lg, 'day': dt.date.today().isoformat(), 'neu': 1})
    lam = lambda h, a: (LH[h, a], LA[h, a])
    lamn = lambda h, a: (NH[h, a], NA[h, a])
    seat = np.argsort(pos, axis=1)              # seat[s, k] = club finishing k-th (0-based)
    reach = {k: np.zeros(nt) for k in ('ko', 'top8', 'r16', 'qf', 'sf', 'fin', 'win')}
    ar = np.arange(n)
    plan = None
    if done:
        real = ko_ties([r for r in rs if r['day'] >= ko_start(S)], set(order[:24]))
        plan = ko_plan(order, real)
        ko_sim(L, plan, ix, pos, rng, n, dl, lam, lamn, reach)
    else:
        # knockout play-off: seeds 9-16 (one of each pair) against 17-24, pairs fixed by UEFA's bracket
        po_winner = {}
        for k, (p_hi, p_lo) in enumerate((((8, 9), (22, 23)), ((10, 11), (20, 21)), ((12, 13), (18, 19)), ((14, 15), (16, 17)))):
            h1, h2 = seat[:, p_hi[0]], seat[:, p_hi[1]]
            l1, l2 = seat[:, p_lo[0]], seat[:, p_lo[1]]
            sw = rng.random(n) < 0.5
            a1, a2 = np.where(sw, l1, l2), np.where(sw, l2, l1)
            po_winner[k] = (tie(L, h1, a1, rng, n, dl, ix, lam), tie(L, h2, a2, rng, n, dl, ix, lam))
        # round of 16: seeds 1/2 v play-off winners from 15-18, 3/4 v 13-14/19-20, 5/6 v 11-12/21-22, 7/8 v 9-10/23-24
        halves = [[], []]
        for k, (s1, s2) in enumerate(((0, 1), (2, 3), (4, 5), (6, 7))):
            w1, w2 = po_winner[3 - k]
            sw = rng.random(n) < 0.5
            o1, o2 = np.where(sw, w1, w2), np.where(sw, w2, w1)
            halves[0].append(tie(L, seat[:, s1], o1, rng, n, dl, ix, lam))
            halves[1].append(tie(L, seat[:, s2], o2, rng, n, dl, ix, lam))
        rank_of = pos                                   # better rank hosts the second leg
        def ko(x, y):
            hi_ = np.where(rank_of[ar, x] < rank_of[ar, y], x, y); lo_ = np.where(rank_of[ar, x] < rank_of[ar, y], y, x)
            return tie(L, hi_, lo_, rng, n, dl, ix, lam)
        sf = []
        for hv in halves:
            q1, q2 = ko(hv[0], hv[3]), ko(hv[1], hv[2])     # 1/2 v 7/8, 3/4 v 5/6
            for q in (hv[0], hv[1], hv[2], hv[3]):
                np.add.at(reach['qf'], q, 1)
            np.add.at(reach['sf'], q1, 1); np.add.at(reach['sf'], q2, 1)
            sf.append(ko(q1, q2))
        for f in sf:
            np.add.at(reach['fin'], f, 1)
        np.add.at(reach['win'], final(L, sf[0], sf[1], rng, n, dl, lamn), 1)
        for w1, w2 in po_winner.values():
            np.add.at(reach['r16'], w1, 1); np.add.at(reach['r16'], w2, 1)
    for k in range(24):
        np.add.at(reach['ko'], seat[:, k], 1)
    for k in range(8):
        np.add.at(reach['top8'], seat[:, k], 1)
    if not done:
        reach['r16'] += reach['top8']
    import bracket as BK_

    def _pw(a, b, kk, seed):                          # the bracket's percent: this tie (or the final) through the sim's own draws
        xa, xb = ix[a], ix[b]
        if kk == 'fin':
            return float((final(L, np.full(n, xa), np.full(n, xb), rng, n, dl, lamn) == xa).mean())
        hi, lo = (xa, xb) if seed.get(a, 99) <= seed.get(b, 99) else (xb, xa)
        w = tie(L, np.full(n, hi), np.full(n, lo), rng, n, dl, ix, lam)
        return float((w == xa).mean())
    BK_.PW = _pw
    try:
        uefa_bracket(L, lg, teams, seat, reach, n, plan)
    except Exception as e:            # the bracket keeps its last file rather than stop the build
        print(f'{lg} bracket failed:', repr(e), flush=True)
    BK_.PW = None
    out = {}
    for i, t in enumerate(teams):
        x = T0[t]
        out[t] = {'rec': f'{x[1]}-{x[2]}-{x[3]}', 'pts': x[6], 'gp': x[0], 'gd': x[4] - x[5],
                  'xpts': round(float(pts[:, i].mean()), 1), 'pos': round(float(pos[:, i].mean()) + 1, 1),
                  **{k: round(float(v[i] / n), 4) for k, v in reach.items()}}
    cut = {}
    if nt >= 24:
        for k, place in (('top8', 7), ('top24', 23)):      # points of the last club inside each line, across the sims
            v = pts[ar, seat[:, place]]
            cut[k] = {'med': int(np.median(v)), 'lo': int(np.quantile(v, 0.1)), 'hi': int(np.quantile(v, 0.9))}
    return {'teams': out, 'left': len(fx), 'games': len(lp), 'cut': cut}


def uefa_bracket(L, lg, teams, seat, reach, n, plan=None):
    """data/brackets/<ucl|uel|uecl>.json: league-phase place odds 1-24 and the knockout bracket (scripts/bracket.py),
    from ko_plan: the projected order while the league phase runs, the real table and the listed ties after. Drawn
    pairs are shown as 9 v 24, 10 v 23 and 1 v the 15-18 tie's first winner, 2 v its second. A decided tie has dec 1,
    w its winner and agg the aggregate (a, b; pen the shoot-out); agg alone = leg 1 played"""
    import bracket as BK
    tal = BK.Tally({'League phase': 24}, ['ko'])
    tal.n = n
    S = tal.seed['League phase']
    for k in range(24):
        ids, cnt = np.unique(seat[:, k], return_counts=True)
        for i, m in zip(ids, cnt):
            S.setdefault(teams[i], [0] * 24)[k] += int(m)
    proj, _, sd = tal.project()
    P = [r['t'] for r in proj['League phase']]
    seed = {t: i + 1 for i, t in enumerate(P)}
    odds = {t: {k: round(float(reach[k][i] / n), 3) for k in ('ko', 'top8', 'r16', 'qf', 'sf', 'fin', 'win')} for i, t in enumerate(teams)}
    odds = {t: o for t, o in odds.items() if o['ko'] >= 0.005 or t in seed}
    nodes, rounds = plan or ko_plan(P)
    nxt = {'po': ('ko', 'r16'), 'r16': ('r16', 'qf'), 'qf': ('qf', 'sf'), 'sf': ('sf', 'fin'), 'fin': ('fin', 'win')}
    G = {}
    for r in KO_ROUNDS:
        for i in rounds[r]:
            nd = nodes[i]
            a, b = (s[1] if s[0] == 't' else G[s[1]]['w'] for s in nd['src'])
            g = BK.game(a, b, seed, odds, *nxt[r])
            t = nd['tie']
            if t is not None:
                flip = t['lo'] != a                    # agg is (lo, hi): turn it to (a, b)
                if t['agg'] is not None:
                    g['agg'] = list(t['agg'][::-1] if flip else t['agg'])
                if t['pen'] is not None:
                    g['pen'] = list(t['pen'][::-1] if flip else t['pen'])
                if t['w'] is not None:
                    g['w'], g['dec'] = t['w'], 1
            G[i] = g
    # listed in tree order (each next-round tie's two feeders together): 1, 7, 3, 5 then 2, 8, 4, 6
    order = {'fin': rounds['fin']}
    for r, up in (('sf', 'fin'), ('qf', 'sf'), ('r16', 'qf'), ('po', 'r16')):
        order[r] = [k for i in order[up] for k in nodes[i]['kids'] if nodes[k]['r'] == r]
        order[r] += [i for i in rounds[r] if i not in order[r]]
    names = {'po': 'Play-off', 'r16': 'Round of 16', 'qf': 'Quarterfinals', 'sf': 'Semifinals', 'fin': 'Final'}
    fg = G[rounds['fin'][0]]
    secs = [{'name': 'Knockouts', 'rounds': [{'name': names[r], 'games': [G[i] for i in order[r]]} for r in KO_ROUNDS],
             'champ': {'t': fg['w'], 'p': odds.get(fg['w'], {}).get('win', 0.0)}}]
    nm = {t: {'n': (L.names.get(t) or [t, t])[0], 'a': (L.names.get(t) or [t, t])[1], 'logo': f'/img/soccer/{t}.png'} for t in teams}
    BK.save(D.SHORT.get(lg, lg).lower(), BK.payload(dt.date.today().isoformat(), n, tal, proj, odds, sd, secs,
            [['ko', 'Top 24'], ['top8', 'Top 8'], ['r16', 'R16'], ['qf', 'QF'], ['sf', 'SF'], ['fin', 'Final'], ['win', 'Win']], nm,
            league=lg))


def tm_crest(tid):
    """ESPN has no crest for some smaller-league clubs (Czech, Polish): look the club up by ESPN's name in the
    Transfermarkt name map (data/soccer_logos.json 'tm', scripts/soccer_logos.py) and use Transfermarkt's crest"""
    try:
        import soccer_logos as SL
        tm = json.load(open(os.path.join(ROOT, 'data', 'soccer_logos.json'))).get('tm') or {}
    except Exception:
        return None
    if str(tid) in SL.ESPN_TM:     # pinned by hand (no ESPN crest, name not in the prospect clubs' map)
        return D.get(f'https://tmssl.akamaized.net/images/wappen/head/{SL.ESPN_TM[str(tid)]}.png', raw=True)
    t = (D.get(f'https://site.api.espn.com/apis/site/v2/sports/soccer/all/teams/{tid}') or {}).get('team') or {}
    want = {SL.norm(n) for n in (t.get('displayName'), t.get('shortDisplayName'), t.get('location')) if n}
    want.discard('')
    hit = [i for name, i in tm.items() if SL.norm(name) in want]
    if not hit:     # "Banik Ostrava" inside "FC Banik Ostrava a.s.": every word of ESPN's name, one club only
        hit = [i for name, i in tm.items() if any(w and set(w.split()) <= set(SL.norm(name).split()) for w in want)]
    if len(set(hit)) != 1:
        return None
    return D.get(f'https://tmssl.akamaized.net/images/wappen/head/{hit[0]}.png', raw=True)


def logo(tid):
    p = os.path.join(ROOT, 'static', 'img', 'soccer', f'{tid}.png')
    if os.path.exists(p):
        return
    if tid.startswith('f'):
        b = D.get(f'https://images.fotmob.com/image_resources/logo/teamlogo/{tid[1:]}.png', raw=True)
    else:
        b = D.get(f'https://a.espncdn.com/i/teamlogos/soccer/500/{tid}.png', raw=True) or tm_crest(tid)
    if not b:
        return
    try:
        from PIL import Image
        import io
        im = Image.open(io.BytesIO(b)).convert('RGBA')
        im.thumbnail((64, 64))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        im.save(p, optimize=True)
    except Exception:
        pass


COVER_DAYS = 30


def input_cover(rows, P, today=None):
    """what the live run fed the model, for soccer_data.check(): per xG league, league matches played in the last
    COVER_DAYS days and how many carry team xG (Understat in the big five, FotMob in D.FMX_LG; every such match in the
    fit's seasons had it), the last day with xG; and the injury term (avz) on the scored matches still to play, how many
    are nonzero. Understat went down on Nov 1 2026: big-five xG stopped and, once the last line-ups were 30 days old
    (soccer_tm_injuries.STALE), every avz read 0, and no step said so."""
    t = (today or dt.date.today()).isoformat()
    lo = (dt.date.fromisoformat(t) - dt.timedelta(days=COVER_DAYS)).isoformat()
    xg = {}
    for r in rows:
        lg = r['lg']
        if lg not in D.US_LG and lg not in D.FMX_LG:
            continue
        if lg in D.FMX_LG and lg not in D.US_LG and D.season_of(r['day'], lg) < D.FMX_FROM.get(lg, 2020 if lg in D.CAL else 2021):
            continue
        if r.get('hs') is None or not lo <= r['day'] <= t:
            continue
        c = xg.setdefault(lg, [0, 0, None])
        c[0] += 1
        if r.get('hx') is not None:
            c[1] += 1
            c[2] = max(c[2] or '', r['day'])
    up = [r for r in rows if r.get('hs') is None and r['day'] >= t and 'avz' in r]
    up0 = [r for r in rows if r.get('hs') is None and r['day'] >= t and r['lg'] in D.BIG5]
    try:
        m = espn2tm()
        nomap = sorted({f'{t} {n}' for r in up0 for t, n in ((r['h'], r.get('hn')), (r['a'], r.get('an'))) if t not in m})
    except OSError:
        nomap = []
    return {'days': COVER_DAYS, 'xg': xg, 'noMap': nomap, 'avz': [sum(1 for r in up if r['avz']), len(up)] if P.get('av') else None,
            'standin': dict(US_STANDIN) or None}


def build(days_ahead=4):
    P = params()
    rows = load_rows(live=True)
    for r in rows:
        if len(r.get('t') or '') > 5:
            r['t'] = r['t'][11:16]
    rows.sort(key=lambda r: (r['day'], r.get('t') or '', r['id']))
    # an international break leaves the next four days empty: the window then runs through the next matchday's first three days
    t0 = dt.datetime.now(ET).date()
    nxt = min((lday(r) for r in rows if r.get('hs') is None and lday(r) >= t0.isoformat() and r['lg'] in LEAGUES_SHOWN), default=None)
    if nxt:
        days_ahead = min(12, max(days_ahead, (dt.date.fromisoformat(nxt) - t0).days + 3))
    add_market(rows, P['rho'])
    add_mv(rows, live=True)
    if P.get('av'):
        try:
            add_inj(rows, live=True, until=(dt.date.today() + dt.timedelta(days=days_ahead + 1)).isoformat())
        except Exception as e:  # noqa: BLE001  (injuries are an extra: the page builds without them)
            print('injuries skipped:', e, flush=True)
    cover = input_cover(rows, P)
    L = Live(P, rows)
    R = L.R
    today = dt.datetime.now(ET).date()            # slate days are US Eastern (ESPN's ?dates= too)
    S = D.current_season(today)
    rng = np.random.default_rng(int(today.strftime('%Y%m%d')))
    leagues, left, size, seas = {}, {}, {}, {}
    for lg in LEAGUES_SHOWN:
        S_lg = D.season_of(today.isoformat(), lg)
        if lg in D.CAL and not any(r['lg'] == lg and D.season_of(r['day'], lg) == S_lg for r in rows):
            S_lg -= 1                       # spring-to-autumn leagues show last season's final table in the winter
        if not any(r['lg'] == lg and D.season_of(r['day'], lg) == S_lg for r in rows):
            continue
        lo = league_odds(L, lg, S_lg, rng)
        if lo is None and lg in D.CAL:      # the new season is listed under a name season_rows does not know
            print(f'{lg}: no league match read for {S_lg}, last season kept', flush=True)
            S_lg -= 1
            lo = league_odds(L, lg, S_lg, rng)
        if lo is None:
            continue
        o, nl, ng, teams = lo
        leagues[lg] = o; left[lg] = nl; size[lg] = ng; seas[lg] = S_lg
    uefa = {lg: uefa_odds(L, lg, S, rng) for lg in UEFA}
    # power table: every club in a league on the page and every UEFA league-phase club
    AB, DB = L.base(S)
    mu = math.exp(M0 + AB - DB)
    pw = []
    clubs = {t: lg for lg in leagues if lg not in NOLINK for t in leagues[lg]}
    for lg in NOLINK & set(leagues):
        # rating against the league's average club (goals a match, neutral ground)
        E = {t: R.eff(t, own=True) for t in leagues[lg]}
        ma, md = sum(e[0] for e in E.values()) / len(E), sum(e[1] for e in E.values()) / len(E)
        for t, (a, d) in E.items():
            lf, la_ = math.exp(M0 + R.env[lg] / 2 + a - md), math.exp(M0 + R.env[lg] / 2 + ma - d)
            leagues[lg][t]['rating'] = round(lf - la_, 3)
        for i, t in enumerate(sorted(E, key=lambda t: -leagues[lg][t]['rating']), 1):
            leagues[lg][t]['rrk'] = i
    for lg, u in uefa.items():
        for t in (u or {}).get('teams', {}):
            clubs.setdefault(t, R.lg.get(t, 'x'))
    for t, lg in clubs.items():
        A, Dd = L.absr(t)
        lf, la_ = math.exp(M0 + A - DB), math.exp(M0 + AB - Dd)
        w_, d_, l_ = wdl(lf, la_, P['rho'])
        row = {'id': t, 'n': (L.names.get(t) or ['?', '?'])[0], 'ab': (L.names.get(t) or ['?', '?'])[1], 'lg': lg,
               'rating': round(lf - la_, 3), 'off': round(lf - mu, 3), 'def': round(mu - la_, 3),
               'pW': round(w_, 3), 'pD': round(d_, 3), 'xpm': round(3 * w_ + d_, 2)}
        if lg in leagues:
            row.update({k: leagues[lg][t][k] for k in ('rec', 'pts', 'gp', 'gd', 'xpts', 'title', 'top4', 'rel')})
            if lg not in D.BIG5:
                row['top4'] = None
        for c, u in uefa.items():
            if u and t in u['teams']:
                row[D.SHORT[c].lower()] = u['teams'][t]['win']
        pw.append(row)
    pw.sort(key=lambda r: -r['rating'])
    for i, r in enumerate(pw, 1):
        r['rk'] = i
    try:
        import rank_odds
        rank_odds.add(pw, 'soccer', lambda r: (left.get(r['lg'], 0) / max(1, size.get(r['lg'], 380))) if r['lg'] in left else 0.6)
    except Exception as e:
        print('rank odds:', e)
    prk = {r['id']: r['rk'] for r in pw}
    # team breakdowns for the power rankings' dropdowns (scripts/team_detail.py, display only): the rating split into
    # its league's strength and the club's own attack and defence against its league's average club, and each league
    # club's season with every match left at the game model's home, draw and away chances
    try:
        import team_detail
        TD = {}
        for r in pw:
            t = r['id']; Lt = R.lg.get(t, 'x')
            A, Dd = L.absr(t)
            lf, la_ = math.exp(M0 + A - DB), math.exp(M0 + AB - Dd)
            lf0, la0 = math.exp(M0 + R.s[Lt] + R.env[Lt] / 2 - DB), math.exp(M0 + AB - R.s[Lt] + R.env[Lt] / 2)
            TD[t] = {'parts': [['league', round(lf0 - la0, 3)], ['att', round(lf - lf0, 3)], ['dfn', round(la0 - la_, 3)]]}
        sch = []
        for lg, S_lg in seas.items():
            for g in season_rows(L, lg, S_lg):
                row = {'d': g['day'], 'h': g['h'], 'a': g['a']}
                if g.get('hs') is not None:
                    row.update(hs=g['hs'], **{'as': g['as']})
                else:
                    lh, la = L.lam(g)
                    w_, d_, _ = wdl(lh, la, P['rho'])
                    row.update(p=w_, dr=d_, m=lh - la)
                sch.append(row)
        for t, sr in team_detail.schedules(sch, list(TD)).items():
            TD[t]['sch'] = sr
        try:      # team badges (scripts/team_badges.py): shots on target from football-data, each league on its own
            import team_badges_build as TB
            TB.write('soccer', {t: b for t, b in TB.soccer(rows).items() if t in TD})
        except Exception as e:
            print('team badges failed:', repr(e))
        team_detail.save('soccer', TD, names={k: v[0] for g in sch for k in (g['h'], g['a']) if k not in TD for v in [L.names.get(k) or [k]]})
    except Exception as e:            # the dropdowns keep the last file rather than stop the build
        print('team breakdowns failed:', repr(e))
    # matches: the next days_ahead days in every league on the page and the UEFA cups, with DraftKings' line from ESPN
    games = []
    dk = {}
    for k in range(days_ahead):
        day = (today + dt.timedelta(days=k)).isoformat()
        for lg in [x for x in LEAGUES_SHOWN if x not in D.FM_LG] + UEFA:
            for e in D.espn_day(lg, day):
                dk[e['id']] = e
    # Novig's three-way prices first; DraftKings where Novig has none
    # Polymarket US's 1X2 after its fee first (Nov 15 2026), Novig's for a match Polymarket doesn't list
    NV, BK = {}, {}
    span = (today.isoformat(), (today + dt.timedelta(days=days_ahead - 1)).isoformat())
    want = [(r['id'], r['lg'], L.names.get(r['h'], ['?'])[0], L.names.get(r['a'], ['?'])[0], r['day'])
            for r in rows if span[0] <= lday(r) <= span[1] and r.get('hs') is None]
    try:
        import polymarket
        NV = polymarket.soccer_prices(want)
        BK = {k: 'Polymarket' for k in NV}
    except Exception as e:
        print('polymarket:', e)
    try:
        import novig
        for k, v in novig.soccer_prices([w for w in want if w[0] not in NV]).items():
            NV[k], BK[k] = v, 'Novig'
    except Exception as e:
        print('novig:', e)
    hi = (today + dt.timedelta(days=days_ahead - 1)).isoformat()
    last0 = dict(R.last)      # unplayed matches in the window count for later ones' rest bands
    for r in rows:
        pend = r.get('hs') is None and today.isoformat() <= lday(r) <= hi
        if r['lg'] not in leagues and r['lg'] not in UEFA or not (today.isoformat() <= lday(r) <= hi):
            if pend:
                R.last[r['h']] = R.last[r['a']] = lday(r)
            continue
        e = dk.get(r['id'], {})
        if r['id'] in NV:
            e = {**e, 'dk': {**(e.get('dk') or {}), **NV[r['id']]}, 'book': BK[r['id']]}
        if r.get('hs') is not None and lday(r) < today.isoformat():
            continue
        lh, la = L.lam(r)
        if pend:
            R.last[r['h']] = R.last[r['a']] = lday(r)
        pw_, pd_, pl_ = wdl(lh, la, P['rho'])
        mt = R.total(r, lh, la)                  # projected score and totals: the market totals ratings, else
        lv = mt / (lh + la) if mt else level(r['lg'], D.season_of(r['day'], r['lg']))    # the league's scoring level
        lh, la = lh * lv, la * lv
        M = score_matrix(lh, la, P['rho'])
        tot = np.add.outer(np.arange(GMAX), np.arange(GMAX))
        i0, j0 = np.unravel_index(np.argmax(M), M.shape)
        g = {'id': r['id'], 'lg': r['lg'], 'day': lday(r), 'tip': f"{r['day']}T{r.get('t') or '12:00'}:00Z",
             'h': r['h'], 'a': r['a'], 'hn': L.names.get(r['h'], ['?'])[0], 'an': L.names.get(r['a'], ['?'])[0],
             'hab': L.names.get(r['h'], ['?', '?'])[1], 'aab': L.names.get(r['a'], ['?', '?'])[1],
             'p': [round(pw_, 4), round(pd_, 4), round(pl_, 4)], 'fair': [american(pw_), american(pd_), american(pl_)],
             'l': [round(lh, 2), round(la, 2)], 'o25': round(float(M[tot > 2.5].sum()), 3),
             'btts': round(float(M[1:, 1:].sum()), 3), 'top': f'{i0}-{j0}', 'pTop': round(float(M[i0, j0]), 3),
             'hr': prk.get(r['h']), 'ar': prk.get(r['a']), 'neu': r.get('neu', 0)}
        if e.get('dk') and all(e['dk'].get(k) for k in ('h', 'd', 'a')):
            g['dk'] = e['dk']
            g['book'] = e.get('book') or 'DraftKings'
        if e.get('venue'):
            g['venue'] = e['venue']
        if e.get('st') and e['st'] not in ('SCHED',) and e.get('hs') is not None:
            g['final'] = [e['hs'], e['as']]
            if e['st'] in ('AET', 'PEN'):
                g['et'] = 1                 # the score holds extra-time goals: not a 90-minute result (model_monitor)
        elif r.get('src') == 'fm' and r.get('hs') is not None:
            g['final'] = [r['hs'], r['as']]
        for c in ('h', 'a'):
            lgx = r['lg'] if r['lg'] in leagues else clubs.get(r[c])
            if lgx in leagues and r[c] in leagues[lgx]:
                g[c + 'rec'] = leagues[lgx][r[c]]['rec']
        games.append(g)
    R.last = last0
    games.sort(key=lambda g: (g['tip'], g['id']))
    for t in list(clubs) + [t for lg in NOLINK & set(leagues) for t in leagues[lg]]:
        logo(t)
    hfa = {lg: round(math.exp(R.hfa[lg]) - 1, 3) for lg in D.BIG5}
    hfa['UEFA'] = round(math.exp(R.hfa['E']) - 1, 3)
    strength = {lg: round(R.s[lg], 3) for lg in D.LEAGUES if lg in R.s and lg not in D.EURO and lg not in D.CUPS}
    out = {'asof': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'season': S, 'sims': SIMS,
           'games': games, 'power': pw, 'leagues': {lg: {'name': D.NAME[lg], 'left': left[lg], 'games': size[lg],
                                                         'season': seas[lg], 'seats': (8 if (lg, seas[lg]) in SPRINT else 9) if lg == MLS else None,
                                                         'rel': REL[lg], 'split': SPLIT[lg][1][0][0] if lg in SPLIT else None,
                                                         'teams': [dict(id=t, n=L.names.get(t, ['?'])[0], ab=L.names.get(t, ['?', '?'])[1], **v) for t, v in sorted(leagues[lg].items(), key=lambda kv: kv[1]['pos'])]}
                                                    for lg in leagues},
           'uefa': {lg: (dict(name=D.NAME[lg], left=u['left'], games=u['games'], cut=u.get('cut') or {},
                              teams=[dict(id=t, n=L.names.get(t, ['?'])[0], ab=L.names.get(t, ['?', '?'])[1], lg=clubs.get(t, 'x'), **v)
                                     for t, v in sorted(u['teams'].items(), key=lambda kv: kv[1]['pos'])]) if u else None)
                    for lg, u in uefa.items()},
           'home': hfa, 'leagueStrength': strength, 'baseGoals': round(mu, 3), 'inputs': cover}
    try:                                       # ARK Ranking movement over the week (scripts/rank_moves.py)
        import rank_moves
        try:
            _old = json.load(open(OUT))
        except (OSError, ValueError):
            _old = None
        rank_moves.apply(out, pw, _old, lambda r: r['id'], lambda r: r['rating'], sport='soccer')
    except Exception as e:      # noqa: BLE001
        print('rank moves failed:', repr(e))
    txt = json.dumps(out, separators=(',', ':'), allow_nan=False)
    open(OUT, 'w').write(txt)
    print('wrote', OUT, len(games), 'matches', len(pw), 'clubs', len(txt) // 1024, 'KB')


def _ko_test():
    """python3 scripts/soccer_games.py --ko-test: synthetic league phase and knockout fixtures through uefa_odds,
    nothing written (the bracket file is caught)"""
    import bracket as BK
    teams = [f't{i:02d}' for i in range(36)]
    lp = []
    for j in range(1, 5):                          # 8 matches a club, 144 in all
        for i in range(36):
            h, a = teams[i], teams[(i + j) % 36]
            lp.append({'id': f'l{j}{i}', 'lg': 'uefa.champions', 'day': f'2026-{9 + j:02d}-{1 + i % 28:02d}', 'h': h, 'a': a,
                       'slug': 'league-phase', 'hs': (36 - int(h[1:])) // 9, 'as': (36 - int(a[1:])) // 9})

    class FL:
        names = {}
        P = {'rho': -0.04}

        def __init__(self, rows):
            self.rows = rows

        def lam(self, r):
            u = (int(r['a'][1:]) - int(r['h'][1:])) / 60
            return 1.3 * math.exp(u + (0 if r.get('neu') else .12)), 1.3 * math.exp(-u)
    got = {}
    save0 = BK.save
    BK.save = lambda k, p: got.__setitem__(k, p)

    def ko(rnd, lo, hi, l1=None, l2=None, pen=None, day='2027-02-17'):
        a = {'id': f'{rnd}{lo}', 'lg': 'uefa.champions', 'day': day, 'h': lo, 'a': hi, 'leg': 1, 'ser': rnd, 'slug': None}
        b = {'id': f'{rnd}{hi}', 'lg': 'uefa.champions', 'day': day[:8] + '25', 'h': hi, 'a': lo, 'leg': 2, 'ser': rnd, 'slug': None}
        if l1:
            a['hs'], a['as'] = l1
        if l2:
            b['hs'], b['as'] = l2
            if pen:
                b['st'], b['hp'], b['ap'] = 'PEN', pen[0], pen[1]
        return [a, b]
    try:
        rng = np.random.default_rng(1)
        O = lp_order(lp, teams)
        assert len(O) == 36 and O[0] == 't00'
        # 1. league phase over, nothing drawn yet: the real table, UEFA's seeding
        u = uefa_odds(FL(lp), 'uefa.champions', 2027, rng, n=2000)
        T = u['teams']
        assert u['left'] == 0 and all(T[t]['top8'] == 1 for t in O[:8]) and all(T[t]['ko'] == 0 for t in O[24:])
        assert abs(sum(v['win'] for v in T.values()) - 1) < 1e-6 and all(T[t]['r16'] == 1 for t in O[:8])
        g = got['ucl']['sections'][0]['rounds'][0]['games']
        assert len(g) == 8 and not any(x.get('dec') for x in g)
        # 2. the play-off as drawn (9 v 23, 10 v 24, ...): four ties decided (one on penalties), two with leg 1 played
        pp = [(O[22], O[8]), (O[23], O[9]), (O[20], O[10]), (O[21], O[11]), (O[18], O[12]), (O[19], O[13]), (O[16], O[14]), (O[17], O[15])]
        P_ = 'Knockout Round Playoffs'
        po = ko(P_, *pp[0], (3, 0), (1, 0))                  # 23rd through 3-1
        po += ko(P_, *pp[1], (1, 1), (1, 1), pen=(2, 4))      # level 2-2, 24th through on penalties
        po += ko(P_, *pp[2], (0, 2), (0, 0))                  # 11th through
        po += ko(P_, *pp[3], (0, 1), (2, 2))                  # 12th through 3-2
        po += ko(P_, *pp[4], (0, 6))                          # leg 1 only: 13th 6-0 up
        po += ko(P_, *pp[5], (6, 0))                          # leg 1 only: 20th 6-0 up
        for p in pp[6:]:
            po += ko(P_, *p)
        tt = ko_ties(po, set(O[:24]))['po']
        assert [x['w'] for x in tt[:4]] == [O[22], O[23], O[10], O[11]] and tt[1]['pen'] == (4, 2) and tt[1]['agg'] == (2, 2)
        u = uefa_odds(FL(lp + po), 'uefa.champions', 2027, rng, n=2000)
        T = u['teams']
        assert T[O[22]]['r16'] == 1 and T[O[8]]['r16'] == 0 and T[O[23]]['r16'] == 1 and T[O[9]]['r16'] == 0
        assert T[O[12]]['r16'] > .97 and T[O[19]]['r16'] > .97
        g = got['ucl']['sections'][0]['rounds'][0]['games']
        dec = [x for x in g if x.get('dec')]
        assert len(dec) == 4 and all(x['w'] in (x['a']['t'], x['b']['t']) for x in dec)
        x = next(x for x in dec if x['a']['t'] == O[9])
        assert x['agg'] == [2, 2] and x['pen'] == [2, 4] and x['w'] == O[23]
        # 3. play-off over, the round of 16 listed: 1st knocked out, the rest open; quarterfinals not drawn (UEFA's tree)
        po = []
        for lo, hi in pp:
            po += ko(P_, lo, hi, (0, 1), (1, 0))             # every seeded side through
        W = [hi for _, hi in pp]
        rest = [(W[7], O[1]), (W[4], O[2]), (W[5], O[3]), (W[2], O[4]), (W[3], O[5]), (W[0], O[6]), (W[1], O[7])]
        r16 = ko('Round of 16', W[6], O[0], (2, 0), (0, 1), day='2027-03-10')     # 15th knocks out 1st
        for lo, hi in rest:
            r16 += ko('Round of 16', lo, hi, day='2027-03-10')
        u = uefa_odds(FL(lp + po + r16), 'uefa.champions', 2027, rng, n=2000)
        T = u['teams']
        assert T[O[0]]['qf'] == 0 and T[O[0]]['win'] == 0 and T[O[14]]['qf'] == 1
        assert all(0 < T[hi]['qf'] < 1 for _, hi in rest) and abs(sum(v['win'] for v in T.values()) - 1) < 1e-6
        R = got['ucl']['sections'][0]['rounds']
        assert [len(r['games']) for r in R] == [8, 8, 4, 2, 1] and sum(1 for x in R[1]['games'] if x.get('dec')) == 1
        # 4. everything played: the final decides the cup
        r16 = ko('Round of 16', W[6], O[0], (2, 0), (0, 1), day='2027-03-10')
        for lo, hi in rest:
            r16 += ko('Round of 16', lo, hi, (0, 1), (1, 0), day='2027-03-10')
        qf = ko('Quarterfinals', O[14], O[6], (0, 0), (0, 0), pen=(5, 4), day='2027-04-07')   # 15th out on penalties
        qf += ko('Quarterfinals', O[4], O[2], (0, 1), (1, 0), day='2027-04-07')
        qf += ko('Quarterfinals', O[7], O[1], (0, 1), (1, 0), day='2027-04-07')
        qf += ko('Quarterfinals', O[5], O[3], (0, 1), (1, 0), day='2027-04-07')
        sf = ko('Semifinals', O[6], O[2], (0, 1), (1, 0), day='2027-04-28') + ko('Semifinals', O[3], O[1], (2, 0), (0, 1), day='2027-04-28')
        fin = [{'id': 'f', 'lg': 'uefa.champions', 'day': '2027-06-05', 'h': O[2], 'a': O[3], 'slug': None, 'hs': 1, 'as': 2, 'neu': 1}]
        u = uefa_odds(FL(lp + po + r16 + qf + sf + fin), 'uefa.champions', 2027, rng, n=500)
        T = u['teams']
        assert T[O[3]]['win'] == 1 and T[O[2]]['fin'] == 1 and T[O[1]]['sf'] == 1 and T[O[1]]['fin'] == 0
        assert T[O[6]]['sf'] == 1 and T[O[14]]['sf'] == 0
        R = got['ucl']['sections'][0]['rounds']
        assert all(x.get('dec') for r in R for x in r['games']) and got['ucl']['sections'][0]['champ']['t'] == O[3]
        assert R[4]['games'][0]['agg'] in ([1, 2], [2, 1])
        # 5. league phase still running: the projected path as before
        part = [dict(r, hs=None, **{'as': None}) if r['id'].startswith('l4') else r for r in lp]
        u = uefa_odds(FL(part), 'uefa.champions', 2027, rng, n=500)
        assert u['left'] == 36 and abs(sum(v['win'] for v in u['teams'].values()) - 1) < 1e-6
    finally:
        BK.save = save0
    print('uefa knockouts ok')


if __name__ == '__main__':
    if '--ko-test' in sys.argv:
        _ko_test()
    elif '--hist' in sys.argv:
        make_hist()
    elif '--fmxg' in sys.argv:
        patch_fmxg(sys.argv[sys.argv.index('--fmxg') + 1] if len(sys.argv) > sys.argv.index('--fmxg') + 1 else None)
    elif '--fit' in sys.argv:
        fit()
    elif '--xg-source' in sys.argv:        # the xG source record alone, into the stored fit (the fit's own rows)
        F = json.load(open(FIT))
        F['xgSource'] = xg_source(drop_alias_dups(D.load(HIST)))
        json.dump(F, open(FIT, 'w'), indent=1, allow_nan=False)
        print(json.dumps(F['xgSource'], indent=1))
    elif '--totals' in sys.argv:           # the totals ratings' backtest alone, into the stored fit
        F = json.load(open(FIT))
        F['totals'] = totals_test(add_inj(add_mv(add_market(drop_alias_dups(D.load(HIST))))), params())
        json.dump(F, open(FIT, 'w'), indent=1, allow_nan=False)
        print(json.dumps(F['totals'], indent=1))
    elif '--eval' in sys.argv:
        rows = add_mv(add_market(drop_alias_dups(D.load(HIST))))
        print(evaluate(rows, params()), evaluate(rows, params(), lo=HOLD_FROM, hi=2100))
    else:
        # Nov 2 2026: four CI runs in a row hit the 30-minute limit with no output; print the stack every 8 minutes
        # so a stuck fetch names itself in the log
        import faulthandler
        faulthandler.dump_traceback_later(480, repeat=True)
        build()
