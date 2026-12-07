#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Picks for every sport: the games page and each sport's picks tab show these same rows.

    python3 scripts/games_picks.py --rules         # data/games_picks_rules.json: X per sport and market (after --fit)

The rule: the model's side wherever it sits X+ points off the line, X per sport and market set on the tuning seasons by
closing line value (scripts/clv.py), a market on only where its held-out picks beat the close. One pick a game: the
spread, the moneyline on that side, or the total, whichever expects the most at the calibrated chance (the close
assumed to move k points per point of edge, k from that market's held-out picks); stakes in Dengler Units (DU,
scripts/units.py; 1 DU = 1% of bankroll), refit at the end of --rules. See fit_rules(). The expected-return calibration
below (--fit) now only supplies the caps and slopes.

Earlier design, kept for --fit: every bet on the board (each side of the spread,
the moneyline, the over and the under) priced by a calibrated chance, ranked by expected return, sized by Kelly.

    python3 scripts/games_picks.py --fit           # data/games_picks_fit.json (numpy), from the walk-forward files
    python3 scripts/games_picks.py nfl             # live picks for one sport (stdlib): data/games_picks_nfl.json
                                                   # (cfb, nfl, cbb, nba; run after that sport's game build)

The walk-forward files, one per sport (scripts/games_wf/; re-run after a sport's model changes, then --fit):
    node scripts/games_wf/cfb_wf.mjs --hist scripts/data/games_wf/cfb.json.gz [espn_odds.json]
                                         # the ESPN history (cfb_espn_md.mjs), 2017 on, walked forward
    python3 scripts/games_wf/nfl_wf.py   # the live model's walk (nflverse), 2015 on
    python3 scripts/nba_games.py --fit && python3 scripts/games_wf/nba_wf.py
    python3 scripts/games_wf/cbb_wf.py   # the committed tuning (2016-20) walked forward, 2016 on
    python3 scripts/odds_opens.py --apply   # after any of them: the backfilled opens (SBR, ESPN) into Lo/To

Calibration. Each sport's game model already has a walk-forward history: every past game predicted by weights fit only
on the seasons before it (scripts/data/games_wf/<sport>.json.gz; how each was made is in that sport's notes below).
For each market the chance a bet wins is a logistic on the model's disagreement with the line, with the market's own
no-vig price as the offset:

    logit P(home covers)  = logit q(spread prices) + b * (model margin - line)
    logit P(home wins)    = logit q(moneylines)    + b * (model margin - line)
    logit P(over)         = logit q(total prices)  + b * (model total - total)

b = 0 is the market itself; b is fit, in each test season, on the seasons before it, so b says how much of the model's
disagreement with the closing line has held up. No intercept: a home or favorite lean in the past is not a bet. Expected
return = P x payout - (1 - P) at the price on the board.

Thresholds. A market is bet when its expected return clears a cut. The cut is chosen on the tuning seasons only (the
cut with the best return there, 40+ bets and t >= 1); a market whose best cut doesn't reach that is off. The seasons
after the tuning ones never touched the cut or the fit and are the held-out record shown on the page. One side bet per
game (the spread or the moneyline, whichever expects more) and one total.

Units: the Kelly stake at the calibrated chance over the average Kelly stake of that market's backtest bets, clipped
0.25-3 and rounded to quarters, so the average pick is 1 unit. Live picks are logged at the line and price when first
flagged and graded from ESPN's final score.

Judged by the close first (Oct 21 2026, scripts/clv.py): each graded pick gets the points the line moved its way and the
return it was worth at the closing line (clvRet); the record leads with those, ROI second. Every build also appends
the board's lines and the model's numbers to the timed odds archive (scripts/data/odds/<sport>-<yyyy-mm>.jsonl): the
close is a game's last archived line before the start, and the archive's snapshots by hours to the start are the bet
timing table.
"""
import datetime
import gzip
import json
import math
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WF = os.path.join(HERE, 'data', 'games_wf')
FIT = os.path.join(ROOT, 'data', 'games_picks_fit.json')
OUT = os.path.join(ROOT, 'data', 'games_picks_{}.json')
SPORTS = ('cfb', 'nfl', 'cbb', 'nba')
NAMES = {'cfb': 'college football', 'nfl': 'NFL', 'cbb': 'college basketball', 'nba': 'NBA'}
# first held-out season: the same split each sport's game model reports (CFB: the ESPN history, tune 2017-20)
HELD = {'cfb': 2021, 'nfl': 2021, 'cbb': 2021, 'nba': 2022}
MARKETS = ('spread', 'ml', 'total')
CUTS = [round(0.01 * i, 2) for i in range(0, 16)]
MIN_N, MIN_T = 40, 1.0
ML_CAP = 300                      # moneylines past +-300 are left out (the calibration is thin in the tails)
KELLY_MIN, KELLY_CAP = 0.25, 5.0   # old fit-file units only (nothing displays them); the live cap is units.BOOK_CAP
ESPN = {'cfb': 'football/college-football', 'nfl': 'football/nfl', 'cbb': 'basketball/mens-college-basketball', 'nba': 'basketball/nba'}
UA = 'Mozilla/5.0 (arkndjl.net arkboard)'
ODDS = os.path.join(HERE, 'data', 'odds')
SNAP = ('L', 'T', 'mlH', 'mlA', 'oH', 'oA', 'm', 'tm')
sys.path.insert(0, HERE)
import clv as C
import odds_snap as OS
import rule_monitor as RM


def price(x, default=None):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return default
    return v if abs(v) >= 100 else default


def dec(o):
    return 1 + o / 100 if o > 0 else 1 + 100 / -o


def lg(p):
    return math.log(p / (1 - p))


def sig(z):
    return 1 / (1 + math.exp(-z))


def novig(a, b):
    pa, pb = 1 / dec(a), 1 / dec(b)
    return pa / (pa + pb)


CAP = {}                          # per sport: (spread, total) disagreement past which a game is skipped (set by fit)
# Past the cap (Oct 30 2026, Noah: "Should we add predictions with an edge of 10 (or X number) or higher to the picks
# board?"; scripts/big_edge_research.py -> data/big_edge.json): the 3 sd cap dates from before the history's bad opens
# were cleaned (clv.bad_open) and dropped most 10+ point edges (CBB spread cap 8.8, NBA 7.1/8.8, NFL 8.6/7.2) as
# bad lines. Cleaned, the picks past it beat the close in every market, tuning and held out alike (pooled ex-NBA at
# Novig -103: 3-4 sd +10.3% tuning n 215, +9.9% held n 242; 4-5 sd +14.2% n 22, +11.8% n 38; held CBB spread +9.2% n 90,
# CBB total +10.9% n 153, CFB spread +5.4% n 32), and the bad opens it would have let in moved toward the model. What
# they were worth stops rising at ~3 sd (held, pooled: 2.5-3 sd +9.7%, 3-3.5 +9.7%, 3.5-4 +10.5%), so a gap past the
# cap is priced and staked as if it sat at the cap (sized()) on the live board (rule_options); the cuts, segments and DU
# are still fit inside the cap, so --rules is unchanged by it. Past 5 sd (CAP_OUT x the cap) the history's picks don't
# beat the close on the tuning seasons (+4.0% t 0.6, n 13; CBB spread -6.9% t -2.6): still skipped as a bad line.
CAP_OUT = 5 / 3


def sized(edge, cap):
    """the gap a pick is priced and staked on: its own, or the cap past it"""
    return edge if cap is None or edge is None else min(edge, cap)


def markets(g, cap=(None, None)):
    """the bets on one game: {market: (x, offset, (home/over price, away/under price))}; g has m, L, tm, T and prices.
    A game is skipped when the model and the line disagree by more than three standard deviations of that sport's
    disagreement (in the history these are mostly bad lines: a sign flipped, a stale number), or when the spread and
    the moneyline name different favorites."""
    out = {}
    m, L = g.get('m'), g.get('L')
    mh, ma = price(g.get('mlH')), price(g.get('mlA'))
    if L is not None and mh is not None and ma is not None and abs(L) >= 3 and (mh < ma) != (L > 0):
        return out
    if m is not None and L is not None and (cap[0] is None or abs(m - L) <= cap[0]):
        a, b = price(g.get('oH'), -110), price(g.get('oA'), -110)
        out['spread'] = (m - L, lg(novig(a, b)), (a, b))
        if mh is not None and ma is not None and max(abs(mh), abs(ma)) <= ML_CAP:
            out['ml'] = (m - L, lg(novig(mh, ma)), (mh, ma))
    if g.get('tm') is not None and g.get('T') is not None and (cap[1] is None or abs(g['tm'] - g['T']) <= cap[1]):
        a, b = price(g.get('oO'), -110), price(g.get('oU'), -110)
        out['total'] = (g['tm'] - g['T'], lg(novig(a, b)), (a, b))
    return out


def outcome(g, mk):
    """1 home/over wins, 0 loses, None push"""
    if mk == 'spread':
        d = g['res'] - g['L']
    elif mk == 'ml':
        d = g['res']
    else:
        d = g['tot'] - g['T']
    return None if d == 0 else (1 if d > 0 else 0)


def bets_for(g, coef, cap=(None, None)):
    """every bet on a game with its calibrated chance and expected return: list of dicts"""
    out = []
    for mk, (x, off, (pa, pb)) in markets(g, cap).items():
        b = coef.get(mk)
        if b is None:
            continue
        ph = sig(off + b * x)
        for side, p, o in (('home' if mk != 'total' else 'over', ph, pa), ('away' if mk != 'total' else 'under', 1 - ph, pb)):
            pay = dec(o) - 1
            ev = p * pay - (1 - p)
            out.append({'mk': mk, 'side': side, 'p': p, 'price': o, 'ev': ev, 'kelly': max(ev, 0) / pay})
    return out


def choose(bets, cuts):
    """the bets that clear their market's cut: the best side bet (spread or moneyline) and the best total"""
    pick = []
    for fam in (('spread', 'ml'), ('total',)):
        c = [b for b in bets if b['mk'] in fam and cuts.get(b['mk']) is not None and b['ev'] > cuts[b['mk']]]
        if c:
            pick.append(max(c, key=lambda b: b['ev']))
    return pick


def summ(bs):
    n = len(bs)
    pr = [b['profit'] for b in bs]
    u = sum(pr)
    mu = u / n if n else 0.0
    sd = math.sqrt(sum((x - mu) ** 2 for x in pr) / (n - 1)) if n > 1 else 0.0
    risked = sum(b.get('units', 1.0) for b in bs)
    su = sum(b.get('units', 1.0) * b['profit'] for b in bs)
    return {'n': n, 'w': sum(1 for x in pr if x > 0), 'l': sum(1 for x in pr if x < 0), 'units': round(u, 1),
            'roi': round(mu, 3) if n else None, 't': round(mu / (sd / math.sqrt(n)), 2) if n > 1 and sd else None,
            'ev': round(sum(b['ev'] for b in bs) / n, 3) if n else None,
            'sized': {'units': round(su, 1), 'risked': round(risked, 1), 'roi': round(su / risked, 3) if risked else None}}


def load_wf(sport):
    fn = os.path.join(WF, sport + '.json.gz')
    rows = [r for r in json.load(gzip.open(fn)) if r.get('L') is not None] if os.path.exists(fn) else []
    return recenter_wf(sport, rows)


# ---------------------------------------------------------------- totals recentred on the market's level (Oct 21 2026)
# A model total that sits under (or over) the whole slate is a bet on the league's scoring level, not on any game: on
# the 2026-27 NBA opener the model ran 3.1 under the market on average (11 of 13 games under) and CFB's week 9 model
# ran 2.0 over (38 of 53 over). Each slate's totals are recentred on the market: the model minus the mean gap between
# the model and the line over that slate (its lines at bet time) and the last RC_N games of the season (their closes).
# Held out it is as good or better at the close (NBA 7+: +14.8% on 78 vs +13.0% on 92; CFB 7+: +3.3% on 29 vs +2.2% on
# 39) and the sides even out (NBA test 53 overs / 25 unders vs 71 / 21; CFB 17 / 12 vs 36 / 3), with no slate-wide
# correlated bet. Display totals stay the model's own; picks use the recentred ones. CFB and NBA (the totals markets).
# CBB added Nov 1 2026: its first picks of 2026-27 were 7 of 9 unders, the model 11.5 under every opening-day line. The
# walk-forward opener ran under in every season (-9.6 on 2025-26's, 100 of 100 games) while openers went over the line
# (+4.9); held-out opening-day unders at 2+ were 96-144 and lost to the close. Recentred, CBB totals X 2 held out
# (2024-26): clvRet +4.41% -> +4.93% (t 34.2 -> 37.4), ROI +5.2% -> +6.4%, every season better; book growth 58.8 -> 72.4.
RC_SPORTS, RC_N = ('cfb', 'nba', 'cbb'), 100


def recenter_wf(sport, rows):
    """the history with each game's model total recentred (in date order, within a season)"""
    if sport not in RC_SPORTS:
        return rows
    hist, day = {}, {}
    for r in rows:
        if r.get('tm') is not None and r.get('T') is not None:
            day.setdefault((r['S'], DU.et_day(r.get('date'))), []).append(r)   # ET slate, not UTC date
    for (S, d), rs in sorted(day.items()):
        past = hist.setdefault(S, [])[-RC_N:]
        # the slate at its opens only (Nov 4 2026 audit: a game with no open came in at its close, which the bets at
        # the open could not have known); its own total is still recentred on the slate's offset
        vals = past + [r['tm'] - r['To'] for r in rs if r.get('To') is not None]
        off = sum(vals) / len(vals) if vals else 0.0
        hist[S] += [r['tm'] - r['T'] for r in rs]
        for r in rs:
            r['tmRaw'], r['tm'] = r['tm'], r['tm'] - off
    return rows


def recenter_live(sport, games, arch, now):
    """the board's model totals recentred: each slate (an ET day; the football board's week) at its current lines,
    plus the season's last RC_N games at their closes (the walk-forward history this season, then the games the odds
    archive saw close: model and line at their last snapshot before the start)"""
    if sport not in RC_SPORTS:
        return {}
    import season as SEAS
    season = now.year + (1 if sport in ('nba', 'cbb') and now.month >= 10 else 0)
    if sport in ('nba', 'cbb'):       # the sport's calendar season (data/seasons/<sport>.json, from Oct 1)
        season = SEAS.covered(sport, 'season', now) or season
    fn = os.path.join(WF, sport + '.json.gz')
    wf = [r for r in json.load(gzip.open(fn)) if r.get('S') == season and r.get('tm') is not None and r.get('T') is not None] if os.path.exists(fn) else []
    seen = {str(r['id']) for r in wf}
    past = [(str(r.get('date')), r['tm'] - r['T']) for r in wf]
    last = {}
    lf = DU.LIVE_FROM.get(sport, '')      # model totals archived before the live record restarted are not the model's level
    for r in arch:
        if r['t'] < r['k'] and r['t'] >= lf and r.get('tm') is not None and r.get('T') is not None and r['id'] not in seen:
            last[r['id']] = r
    past += [(r['k'], r['tm'] - r['T']) for r in last.values() if now - datetime.timedelta(days=150) < iso(r['k']) <= now]
    past = [v for _, v in sorted(past)][-RC_N:]
    day = {}
    for g in games:
        if g.get('tm') is not None and g.get('T') is not None and g.get('kick') and iso(g['kick']) > now:
            day.setdefault('week' if sport in ('cfb', 'nfl') else et_date(g['kick']), []).append(g)
    offs = {}
    for d, gs in day.items():
        vals = past + [g['tm'] - g['T'] for g in gs]
        off = sum(vals) / len(vals)
        for g in gs:
            g['tmRaw'], g['tm'] = g['tm'], g['tm'] - off
            offs[str(d)] = round(off, 2)
    return offs


def fit_b(rows, mk, cap=(None, None)):
    """MLE of the one slope (no intercept) by Newton, tiny ridge"""
    D = []
    for r in rows:
        x = markets(r, cap).get(mk)
        y = outcome(r, mk) if x else None
        if x and y is not None:
            D.append((x[0], x[1], y))
    if len(D) < 200:
        return None, len(D)
    b = 0.0
    for _ in range(30):
        g = h = 0.0
        for x, off, y in D:
            p = sig(off + b * x)
            g += (y - p) * x
            h += p * (1 - p) * x * x
        g -= 1e-3 * b
        h += 1e-3
        b += g / h
    return b, len(D)


def fit():
    res = {'asof': datetime.date.today().isoformat(), 'minN': MIN_N, 'minT': MIN_T, 'cuts': CUTS, 'mlCap': ML_CAP,
           'kelly': [KELLY_MIN, KELLY_CAP], 'sports': {}}
    for sport in SPORTS:
        rows = load_wf(sport)
        if not rows:
            continue
        seasons = sorted({r['S'] for r in rows})
        held = HELD[sport]
        sd = lambda v: math.sqrt(sum(x * x for x in v) / len(v) - (sum(v) / len(v)) ** 2)
        tv = [r['tm'] - r['T'] for r in rows if r.get('tm') is not None and r.get('T') is not None]
        cap = (round(3 * sd([r['m'] - r['L'] for r in rows]), 1), round(3 * sd(tv), 1) if tv else None)
        # walk-forward: every season's bets priced by b fit on the seasons before it
        allb = {mk: [] for mk in MARKETS}
        bs_by = {}
        for S in seasons:
            tr = [r for r in rows if r['S'] < S]
            coef = {}
            for mk in MARKETS:
                coef[mk] = fit_b(tr, mk, cap)[0]
            bs_by[S] = coef
            for r in rows:
                if r['S'] != S:
                    continue
                for b in bets_for(r, coef, cap):
                    y = outcome(r, b['mk'])
                    if y is None:
                        continue
                    won = (y == 1) == (b['side'] in ('home', 'over'))
                    allb[b['mk']].append({**b, 'S': S, 'id': r['id'], 'profit': dec(b['price']) - 1 if won else -1.0})
        # cuts on the tuning seasons
        mkt = {}
        cuts = {}
        for mk in MARKETS:
            tune = [b for b in allb[mk] if b['S'] < held]
            best = None
            grid = []
            for c in CUTS:
                s = summ([b for b in tune if b['ev'] > c])
                grid.append({'cut': c, 'n': s['n'], 'roi': s['roi'], 't': s['t']})
                if s['n'] >= MIN_N and s['roi'] is not None and s['roi'] > 0 and (s['t'] or 0) >= MIN_T and (best is None or s['roi'] > best[1]):
                    best = (c, s['roi'])
            cuts[mk] = best[0] if best else None
            mkt[mk] = {'cut': cuts[mk], 'grid': grid, 'n': len(allb[mk]) // 2}
        # the shipped rule on every season: the chosen bets per game (one side bet, one total). A market whose own
        # tuning record under that rule misses the gate (the side bet went to the other market) is turned off and
        # the rest re-chosen.
        by_game = {}
        for mk in MARKETS:
            for b in allb[mk]:
                by_game.setdefault((b['S'], b['id']), []).append(b)
        for _ in range(3):
            chosen = [b for bs in by_game.values() for b in choose(bs, cuts)]
            bad = []
            for mk in MARKETS:
                if cuts[mk] is None:
                    continue
                s_ = summ([b for b in chosen if b['mk'] == mk and b['S'] < held])
                if s_['n'] < MIN_N or (s_['roi'] or 0) <= 0 or (s_['t'] or 0) < MIN_T:
                    bad.append(mk)
            if not bad:
                break
            for mk in bad:
                cuts[mk] = None
                mkt[mk]['cut'] = None
                mkt[mk]['dropped'] = True
        # Kelly units, each season's scale from the other seasons
        for b in chosen:
            other = [x['kelly'] for x in chosen if x['mk'] == b['mk'] and x['S'] != b['S']]
            sc = sum(other) / len(other) if other else None
            b['units'] = min(KELLY_CAP, max(KELLY_MIN, b['kelly'] / sc)) if sc else 1.0
        for mk in MARKETS:
            cb = [b for b in chosen if b['mk'] == mk]
            mkt[mk].update({'tune': summ([b for b in cb if b['S'] < held]), 'held': summ([b for b in cb if b['S'] >= held]),
                            'bySeason': [{'season': S, **{k: v for k, v in summ([b for b in cb if b['S'] == S]).items() if k in ('n', 'w', 'l', 'roi')}} for S in seasons],
                            'scale': round(sum(b['kelly'] for b in cb) / len(cb), 4) if cb else None})
            # how far the expected return ran ahead of the result, held out (every bet with positive expected return)
            pos = [b for b in allb[mk] if b['S'] >= held and b['ev'] > 0]
            mkt[mk]['heldAll'] = summ(pos)
        # the live slope: fit on every season
        live = {mk: fit_b(rows, mk, cap) for mk in MARKETS}
        res['sports'][sport] = {'name': NAMES[sport], 'cap': list(cap), 'seasons': [seasons[0], seasons[-1]], 'held': held, 'games': len(rows),
                                'b': {mk: round(v[0], 4) if v[0] is not None else None for mk, v in live.items()},
                                'bN': {mk: v[1] for mk, v in live.items()},
                                'bBySeason': {str(S): {mk: round(v, 4) if v is not None else None for mk, v in c.items()} for S, c in bs_by.items()},
                                'markets': mkt,
                                'all': {'tune': summ([b for b in chosen if b['S'] < held]), 'held': summ([b for b in chosen if b['S'] >= held])}}
        on = [mk for mk in MARKETS if cuts[mk] is not None]
        print(sport, 'b', res['sports'][sport]['b'], 'on', {mk: cuts[mk] for mk in on})
        for mk in MARKETS:
            m = mkt[mk]
            print(f"  {mk:6s} cut {m['cut']}  tune {m['tune']['n']} {m['tune']['roi']} t {m['tune']['t']}  held {m['held']['n']} {m['held']['roi']} t {m['held']['t']}"
                  f"  (held, every +EV bet: {m['heldAll']['n']} roi {m['heldAll']['roi']} vs ev {m['heldAll']['ev']})")
    with open(FIT, 'w') as f:
        json.dump(res, f, indent=1)


# ---------------------------------------------------------------- the pick rules
# A pick is the model's side whenever it sits at least X points off the line when the board publishes. X is set per
# sport and market on the tuning seasons, by the return the picks were worth at the closing line (scripts/clv.py), and
# a market is turned on only if its picks beat the close on the validation season(s) after them, and measured on the
# test seasons after those, which pick nothing (Oct 21 2026: one window both switching a market on and measuring it
# flattered it). Opening lines the history got wrong (clv.bad_open) are left out everywhere. The history's opening line
# stands in for the line at publish time. No opening moneylines exist, so the moneyline isn't a pick market.
# Splits since Oct 28 2026 (scripts/odds_opens.py backfilled opens: SBR for CBB 2016-21, CFB 2017-22, NFL 2015-21; ESPN
# for CBB totals 2024-26 and NFL 2023-26), fixed before any rule was refit on them: X on the model's own tuning seasons,
# switched on on the SBR seasons after them, measured on the seasons with the history's own (ESPN) opens, which are
# the opens we bet now. Before: CFB 2023-24 / 2025 / 2026, CBB 2024 / 2025 / 2026 (spreads only), NFL on results.
RULES = os.path.join(ROOT, 'data', 'games_picks_rules.json')
RULE_TUNE = {'cfb': tuple(range(2017, 2021)), 'cbb': (2025,), 'nba': (2025,), 'nfl': tuple(range(2015, 2020))}
RULE_VAL = {'cfb': (2021, 2022), 'cbb': (2026,), 'nba': (2026,), 'nfl': (2020, 2021)}   # switch on here; () = on the tuning season
# Basketball re-judged on recent seasons plus live (Noah, Nov 11 2026). The stored closes change source at 2025 (CBB and
# NBA closes end in .5 about half the time through 2024, every time since) and the CBB model's slope on the older,
# softer closes ran .33-.66 against .17-.27 since, so older seasons flattered every basketball rule. Set before the
# refit: X on 2025, switched on on 2026, and the live record is the test: a market is off once 30+ live picks at its X
# lose to the close. The stakes calibrate on 2026 (the history's only season after tuning) pooled with the live picks;
# segments are switched on on 2026 after the BH cut and the live rule monitor governs them from there
LIVE_TEST = {'cbb', 'nba'}
LIVE_VETO_N = 30
TUNE_KEEP_T = 2.0               # the t a market needs where its X was also picked (no separate validation season)
RULE_GRID = {'spread': [x / 2 for x in range(2, 17)], 'total': [x / 2 for x in range(2, 21)]}
RULE_MIN_N, KEEP_T = 40, 1.65
# X since Oct 27 2026 (Noah: "recheck/recalibrate what should qualify as a pick and how many units to use in order to
# make our picks as profitable as possible"): under Kelly stakes the growth-optimal cut is where a pick stops having an
# edge at the price, not the cut with the best average pick (the Oct 21 rule threw away every pick under its best
# average, most of them worth money at Novig's ~-103). X is the smallest gap whose calibrated return at BT_PRICE is
# positive: the close-implied edge over a fair coin of the model's side at the open, a straight line in the gap fit on
# the tuning seasons (gap >= 1, slate-clustered), scaled by units.TIMING (and units.LEAK). Walk-forward on every season
# with opens (scripts/pick_recal.py), at -103, with 1x Kelly on the same calibration: log growth 178 vs 93 (Oct 21
# rules) at the backtest's own edges, 51 vs 19 if live edges are half of it, 0 vs -11 at 0.3 of it.
import units as DU  # noqa: E402
BT_PRICE = DU.BASE
X_FLOOR = 1.0
# markets whose segments stay off whatever the fit says: {(sport, mk): why}. NBA spreads were held here (#340: their
# validation and test seasons carry tip-time injury news) and put back by Noah (Oct 21 2026: "Leave it live, it's beating
# the close"); the live rule monitor governs them.
SEG_HOLD = {}


def calib(sport, mk, side, line, edge, k, ml=False, fair=None):
    """(win, push, loss) for the model's side at `line`, priced as if the close moves k x edge toward it; ml: the
    moneyline on that side, from the same expected close. fair: the market's fair line when the rung is not a coin
    (lean()); the close then starts from it and edge is the model's gap from it (fair_gap()), the bet still at `line`"""
    sgn = 1 if side in ('home', 'over') else -1
    close = (line if fair is None else fair) + sgn * k * edge
    return C.chances(sport, 'ml' if ml else mk, side, line, close)


def lean(sport, g, mk, side, line):
    """(fair line, (the market's win chance for `side` at `line`, the win chance there had the quote been even)) from
    the rung's two-sided quote: the main rung is the one nearest 50/50, not at it, and one quoted +104 / -118 has its
    fair line past it. The quote's mid is the market's chance at the rung; the fair line is `line` moved by the
    points that take clv.chances from an even quote's chance to that mid, so an even quote leaves everything as it
    was. (None, None) with one price or none (the rung is then taken as even, as before)"""
    a, b = (g.get('oH'), g.get('oA')) if mk == 'spread' else (g.get('oO'), g.get('oU'))
    a, b = price(a), price(b)
    if a is None or b is None or line is None:
        return None, None
    f, f0 = C.fair_line(sport, mk, line, (1 / dec(a) + 1 - 1 / dec(b)) / 2), C.fair_line(sport, mk, line, 0.5)
    if f is None or f0 is None:
        return None, None
    fair = line + f - f0
    return fair, lean_at(sport, mk, side, line, fair)


def lean_at(sport, mk, side, line, fair):
    """units.priced's mkt for a pick at `line` whose market fair line is `fair`"""
    return C.chances(sport, mk, side, line, fair)[0], C.chances(sport, mk, side, line, line)[0]


def fair_gap(side, line, edge, fair, cap=None):
    """the model's gap from the market's fair line (edge is its gap from `line`), sized at the cap"""
    sgn = 1 if side in ('home', 'over') else -1
    return sized(edge if fair is None else edge + sgn * (line - fair), cap)


def du_view(sport, mk, c, o, gap=None, cal=None, mkt=None):
    """(win chance, expected return) the Dengler Units stake is sized on, rounded"""
    import units as DU
    if mk == 'ml' or cal:
        if not cal:
            return None, None
        w, _, l = cal[0]
        return round(w, 4), round(w * (dec(o) - 1) - l, 4)
    w, e = DU.view(sport, mk, c, o, gap, mkt)
    return round(w, 4), round(e, 4)


# the season's opening weeks (Oct 21 2026): NBA totals picks from each season's first 150 games were worth +4.8% at
# the close held out against +12.5% after (and -0.5% to +19.6% by season: one season carries it), with the model's
# totals at their flattest; stakes there were scaled by their share of the later edge (x0.4). Lifted the same day: with
# last season's market totals carried in (scripts/nba_market_prior.py) the opening weeks are no longer flat, and the
# first 150 games' totals picks at X 5.5 beat the close by as much as the rest on the test seasons (2025-26: +20.8% a
# pick, n 71, against +17.6%, n 168; 2026, the weak one, -0.5% -> +4.6%). Kept as a hook for any sport that needs it
EARLY = {}


def early_scale(sport, kick, u):
    """a stake in the season's opening weeks, scaled down (quarter units, at least 0.25 when there is one)"""
    f = EARLY.get(sport)
    if not f or not u or not f[0](iso(kick) - datetime.timedelta(hours=4)):
        return u
    return max(0.25, round(u * f[1] * 4) / 4)


# live realization (Nov 13 2026, Noah: "optimized for the ideal unit amounts for each bet"): every stake is Kelly on the
# staked edge times the share of that edge the sport's live picks have realized at the close, a normal update around .5
# (sd .25) clipped to [0, 1] (scripts/picks_oos.py mult). Walk-forward by game day it beat the posted stakes at the
# close in every book (all books -21.7% -> -6.4% log growth, NBA +0.81% -> +1.05%). Replaces the NBA's fixed .85


def stake_du(sport, mk, c, o, n=None, gap=None, cal=None, mkt=None):
    """Dengler Units (scripts/units.py): the stake in % of bankroll at this gap (model minus line), n picks on the slate;
    cal: a moneyline's calibrated (chances, u) from ml_cal"""
    import units as DU
    if mk == 'ml' or cal:
        u = DU.stake_cal(sport, cal[0], cal[1], o, n, mk='spread' if mk == 'ml' else mk) if cal else 0.0
    else:
        u = DU.stake(sport, mk, c, o, n, gap=gap, mkt=mkt)      # mkt: the market's own chances at the rung (lean())
    import picks_oos
    return picks_oos.scaled(u, sport)


def ml_cal(sport, side, line, gap, k):
    """the moneyline's calibrated chances and shrink: priced at the close the spread's calibrated edge implies"""
    import units as DU
    return DU.ml_cal(sport, side, line, gap, k, lambda mk, close: C.chances(sport, mk, side, line, close))


def rung_cal(sport, mk, side, line, gap, k, rung):
    """(calibrated chances at a ladder rung, shrink u): the pick's calibrated edge at its main rung `line` becomes the
    close move t that gives it (as units.ml_cal does for the moneyline), and the rung is priced at that close. Polymarket
    charges .095 c(1 - c) a contract on every rung, so another rung of the same pick can grow the bankroll more than the
    main one (Nov 15 2026 pre-registered test, /mnt/project-files/polymarket-edges-nov15: close-judged growth t 10.9 over
    36,193 held games, flat ROI +0.6 pts a game)"""
    import units as DU
    p = DU.params(sport, mk)
    B0 = dec(DU.BASE) - 1
    sgn = 1 if side in ('home', 'over') else -1
    r = lambda t: (lambda c: c[0] * B0 - c[2])(C.chances(sport, mk, side, line, line + sgn * t))
    ev0 = r(k * gap)
    if ev0 <= 0:
        return None
    e0, u = DU.edge(p, ev0, gap)
    if e0 <= 0 or u <= 0:
        return None
    lo, hi = 0.0, k * gap
    for _ in range(40):
        t = (lo + hi) / 2
        lo, hi = (t, hi) if r(t) < e0 else (lo, t)
    return C.chances(sport, mk, side, rung, line + sgn * (lo + hi) / 2), u


RUNG_PTS = 6.0                    # ladder rungs considered: within this many points of the main line


def growth(o):
    """expected log growth of an option at its stake, on its calibrated chances (picks the spread or its moneyline:
    Nov 2 2026 audit, the raw model ev grows with the payout and chose underdog moneylines, which then got the smallest
    stake)"""
    c = o['_cal'][0] if o.get('_cal') else o.get('_cw')
    f = (o.get('units') or 0) / 100
    if not c or f <= 0 or f >= 1:
        return 0.0
    w, pu, l = c
    return w * math.log(1 + f * (dec(o['price']) - 1)) + l * math.log(1 - f)


def rule_bets(sport, rows, mk, x, at_open, cap=None, outer=1.0):
    """the model's side on every game it sits x+ off the line (the open, or the close when at_open is False); a gap
    past outer x cap is a bad line, not a bet; edge is the gap the pick is sized on (sized(): the cap past it), gap its
    own. The rules (X, k, segments, DU) are fit inside the cap (outer 1): the picks past it sit above every X and are
    sized as if at the cap, so the live board takes them (CAP_OUT) without a refit of the cuts"""
    out = []
    for g in rows:
        if mk == 'spread':
            line, m, close, res = (g.get('Lo') if at_open else g['L']), g['m'], g['L'], g['res']
        else:
            line, m, close, res = (g.get('To') if at_open else g.get('T')), g.get('tm'), g.get('T'), g.get('tot')
        if line is None or m is None or close is None or res is None or abs(m - line) < x:
            continue
        if cap is not None and abs(m - line) > cap * outer:
            continue
        if at_open and C.bad_open(sport, mk, line, close):
            continue                # a swapped or impossible opening line (clv.bad_open): never a bet anyone had
        side = ('home' if m > line else 'away') if mk == 'spread' else ('over' if m > line else 'under')
        if at_open:
            price = BT_PRICE          # the history's opens, priced as we bet them now (Novig, units.BASE)
        else:
            price = price_of(g, mk, side)
        e = C.judge({}, sport, mk, side, line, price, close) if at_open else {}
        d = (res - line) if side in ('home', 'over') else (line - res)
        e.update({'S': g['S'], 'profit': 0.0 if d == 0 else (dec(price) - 1 if d > 0 else -1.0), 'g': g, 'side': side, 'line': line, 'edge': sized(abs(m - line), cap), 'gap': abs(m - line)})
        out.append(e)
    return out


def price_of(g, mk, side):
    k = {('spread', 'home'): 'oH', ('spread', 'away'): 'oA', ('total', 'over'): 'oO', ('total', 'under'): 'oU'}[(mk, side)]
    return price(g.get(k), -110)


def best_of(g, k, o):
    """(price, venue) of a side: the board's price and the book its market came from (dk_prices: 'poly', 'novig', 'dk')"""
    grp = {'oH': 'L', 'oA': 'L', 'oO': 'T', 'oU': 'T', 'mlH': 'mlH', 'mlA': 'mlH'}.get(k)
    return o, (g.get('bks') or {}).get(grp) or g.get('book')


def rule_stats(es):
    def mt(xs):
        n = len(xs)
        if n < 2:
            return None, None
        m = sum(xs) / n
        s = math.sqrt(sum((v - m) ** 2 for v in xs) / (n - 1))
        return round(m, 4), (round(m / (s / math.sqrt(n)), 2) if s else None)
    cr = [e['clvRet'] for e in es if e.get('clvRet') is not None]
    c, ct = mt(cr)
    r, rt = mt([e['profit'] for e in es])
    pts = [e['clv'] for e in es if e.get('clv') is not None]
    beat = [e['beat'] for e in es if e.get('beat') is not None]
    return {'n': len(es), 'clvRet': c, 'clvT': ct, 'clv': round(sum(pts) / len(pts), 2) if pts else None,
            'beat': round(sum(1 for b in beat if b > 0) / len(beat), 3) if beat else None,
            'w': sum(1 for e in es if e['profit'] > 0), 'l': sum(1 for e in es if e['profit'] < 0), 'roi': r, 'roiT': rt}


def clv_icc(sport, es):
    """the within-slate correlation of close value on a rule's picks (one-way ANOVA, units._icc): what the live
    monitor deflates a game day by (rule_monitor.rho_for). None with under 5 slates of 2+ picks"""
    d = {}
    for e in es:
        if e.get('clvRet') is not None:
            d.setdefault(DU.slate_of(sport, e['g']), []).append(e['clvRet'])
    return round(DU._icc(d), 3) if sum(1 for v in d.values() if len(v) >= 2) >= 5 else None


def x_cut(sport, mk, es):
    """the growth cut from tuning picks at the open (rule_bets at X_FLOOR): d = the close-implied chance edge over a fair
    coin of each pick (leak x timing applied), OLS on the gap clustered by slate; x = the smallest gap where the return
    at BT_PRICE is > 0 (None when the line never gets there by the top of the grid)"""
    pts = []
    m = DU.LEAK.get(sport, 1.0) * DU.TIMING
    for e in es:
        g = e['g']
        c = C.chances(sport, mk, e['side'], e['line'], g['L'] if mk == 'spread' else g['T'])
        if c is None or DU.bad_open(sport, mk, g):
            continue
        pts.append((e['edge'], (c[0] - c[2]) * m, c[1], DU.slate_of(sport, g)))
    if len(pts) < RULE_MIN_N:
        return None
    f = DU._affine([p[0] for p in pts], [p[1] for p in pts], [p[3] for p in pts])
    if not f:
        return None
    pu = sum(p[2] for p in pts) / len(pts)
    B = dec(BT_PRICE) - 1
    # w = (1 - push + d) / 2 clears the price where d > (1 - push) (1 - B) / (1 + B)
    need = (1 - pu) * (1 - B) / (1 + B)
    x = None
    if f['b'] > 0:
        x = f['evbar'] + (need - f['a']) / f['b']
        x = max(X_FLOOR, x)
        x = math.ceil(x * 2) / 2 if x <= RULE_GRID[mk][-1] else None
    elif f['a'] > need:
        x = X_FLOOR
    return {'x': x, 'a': round(f['a'], 4), 'b': round(f['b'], 4), 'gbar': round(f['evbar'], 2), 'need': round(need, 4), 'n': len(pts),
            'timing': DU.TIMING, 'leak': DU.LEAK.get(sport)}


def live_rec(sport, mk, x):
    """the graded live picks (units.live_pairs: every flagged pick, judged at BASE) a rule at X would have made"""
    v = [c for g, c, _ in DU.live_pairs(sport, mk) if g >= x]
    n = len(v)
    if n < 2:
        return {'n': n, 'clvRet': v[0] if v else None, 'clvT': None}
    mu = sum(v) / n
    sd = math.sqrt(sum((a - mu) ** 2 for a in v) / (n - 1))
    return {'n': n, 'clvRet': round(mu, 4), 'clvT': round(mu / (sd / math.sqrt(n)), 2) if sd else None,
            'days': len({d for g, _, d in DU.live_pairs(sport, mk) if g >= x})}


def fit_rules():
    """data/games_picks_rules.json: X and the record for every sport and market"""
    F = json.load(open(FIT))['sports']
    res = {'asof': datetime.date.today().isoformat(), 'minN': RULE_MIN_N, 'keepT': KEEP_T, 'sports': {}}
    for sport in SPORTS:
        rows = [r for r in load_wf(sport) if r.get('res') is not None]
        at_open = any(r.get('Lo') is not None for r in rows)
        tune = set(RULE_TUNE[sport])
        out = {'name': NAMES[sport], 'basis': 'close' if at_open else 'results', 'tune': sorted(tune), 'markets': {}}
        caps = F.get(sport, {}).get('cap') or [None, None]
        for mk in ('spread', 'total'):
            cap = caps[0] if mk == 'spread' else caps[1]
            RB = lambda rr, x: rule_bets(sport, rr, mk, x, at_open, cap)
            rs = [r for r in rows if (r.get('Lo') if mk == 'spread' else r.get('To')) is not None] if at_open else rows
            val = set(RULE_VAL[sport])
            held = sorted({r['S'] for r in rs if r['S'] > max(tune | val)})
            if sport in LIVE_TEST and not held:
                held = sorted(val & {r['S'] for r in rs})
            if not rs or not held:
                out['markets'][mk] = {'on': False, 'why': 'no opening lines for this market in the history'}
                continue
            grid, best = [], None
            xcal = x_cut(sport, mk, RB([r for r in rs if r['S'] in tune], X_FLOOR)) if at_open else None
            for x in RULE_GRID[mk]:
                es = RB([r for r in rs if r['S'] in tune], x)
                st = rule_stats(es)
                score = st['clvRet'] if at_open else st['roi']
                tt = st['clvT'] if at_open else st['roiT']
                grid.append({'x': x, **{k: st[k] for k in ('n', 'clvRet', 'clvT', 'roi', 'roiT')}})
                if at_open:
                    # the growth cut: the smallest X with a calibrated edge at the price, 40+ tuning picks past it
                    if best is None and xcal and xcal['x'] is not None and x >= xcal['x'] and st['n'] >= RULE_MIN_N:
                        best = (x, score)
                elif st['n'] >= RULE_MIN_N and score is not None and score > 0 and (tt or 0) >= 1 and (best is None or score > best[1]):
                    best = (x, score)
            m = {'grid': grid, 'held': held, 'val': sorted(val), 'xcal': xcal}
            if best is None:
                m.update({'on': False, 'x': None, 'why': 'no edge cut beat the ' + ('close' if at_open else 'vig') + ' on the tuning seasons'})
                out['markets'][mk] = m
                continue
            x = best[0]
            tb = RB([r for r in rs if r['S'] in tune], x)
            tu = rule_stats(tb)
            vb = RB([r for r in rs if r['S'] in val], x) if val else tb
            vo = rule_stats(vb)
            hb = RB([r for r in rs if r['S'] in held], x)
            ho = {**rule_stats(hb), 'clvIcc': clv_icc(sport, hb)}
            # switched on on the validation season(s) (or the tuning one, at a stricter t), then a test-season veto: a
            # market that loses to the close where nothing was chosen is off
            needT = KEEP_T if val else TUNE_KEEP_T
            if at_open:
                on = vo['n'] >= 30 and (vo['clvRet'] or 0) > 0 and (vo['clvT'] or 0) >= needT
                why = None if on else (f"too few picks on the validation season ({vo['n']} of 30)" if vo['n'] < 30 and (vo['clvRet'] or 0) > 0
                                       else 'did not beat the close on the ' + ('validation' if val else 'tuning') + ' season')
                if on and (ho['n'] < 20 or (ho['clvRet'] or 0) <= 0):
                    on, why = False, 'did not beat the close on the test seasons'
                if sport in LIVE_TEST:
                    lv = live_rec(sport, mk, x)
                    m['liveRec'] = lv
                    if on and lv['n'] >= LIVE_VETO_N and (lv['clvRet'] or 0) <= 0:
                        on, why = False, f"lost to the close live ({lv['n']} picks at {x}+, {lv['clvRet']:+.1%})"
            else:
                on = vo['n'] >= 30 and (vo['roi'] or 0) > 0 and ho['n'] >= 30 and (ho['roi'] or 0) > 0
                why = None if on else 'lost on the validation or test seasons'
            # calibration: the close moved k points toward the pick per point of edge on the validation picks; a pick's
            # chance is priced as if the close lands there (scripts/clv.py), which is what it was worth at the close
            k = None
            if at_open:
                k = round(sum(e['clv'] for e in vb if e.get('clv') is not None) / sum(e['edge'] for e in vb), 3) if vb else None
            # the stake: Dengler Units (scripts/units.py), refit from these rules at the end of --rules
            frac = None
            m.update({'on': on, 'x': x, 'tuneRec': tu, 'valRec': vo if val else None, 'heldRec': ho, 'why': why, 'k': k, 'frac': frac, 'cap': cap,
                      'bySeason': [{'season': S, **rule_stats([e for e in hb if e['S'] == S])} for S in held]})
            out['markets'][mk] = m
        out['markets']['ml'] = {'on': False, 'why': 'no opening moneylines in the history, so moneyline picks can\'t be judged by the close'}
        if sport == 'nba':
            out['leak'] = 'the walk-forward model saw tip-time injury news the open did not have, so the held-out numbers are an upper bound'
        if not at_open:
            out['note'] = 'no opening lines in the history: X set on results at the close; judged by the close live'
        res['sports'][sport] = out
        for mk in ('spread', 'total'):
            m = out['markets'][mk]
            print(sport, mk, 'on' if m.get('on') else 'off', 'x', m.get('x'), 'tune', m.get('tuneRec'), 'held', m.get('heldRec'), m.get('why') or '')
    fit_segments(res)
    with open(RULES, 'w') as f:
        json.dump(res, f, indent=1)
    # Dengler Units refit on these rules (any game model or pick change reruns --fit then --rules, so the units follow)
    import units as DU
    du = DU.fit()
    for sport, S in res['sports'].items():
        for mk, m in S['markets'].items():
            u = (du['sports'].get(sport) or {}).get(mk)
            if u:
                m['frac'] = u['live']['lam']
                m['du'] = {'lam': u['live']['lam'], 'cap': u['live']['cap'], 'edge': u['median']['edge'], 'units': u['median']['units'],
                           'n': u['n'], 'gClose': u['compare'][1]['gClose'], 'dd25': u['compare'][1]['dd25'], 'dd50': u['compare'][1]['dd50']}
        for z in S.get('segments') or []:
            z['frac'] = (S['markets'].get(z['mk']) or {}).get('frac')
    res['du'] = {'book': du.get('book'), 'asof': du['asof']}
    with open(RULES, 'w') as f:
        json.dump(res, f, indent=1)


# ---------------------------------------------------------------- segments
# Each market split by conference and tier, conference game, home or road, favorite or dog, line band, total band and
# early or late season. A segment's edge is shrunk toward its parent market's (empirical Bayes: the spread between the
# segments of one family, net of sampling noise, sets how far each moves), X is set on the tuning seasons on the shrunk
# value, a segment is switched on only if its validation-season picks beat the close after a Benjamini-Hochberg cut
# over every segment tested (q SEG_Q), and it is measured (and vetoed if it loses to the close) on the test seasons.
# A kept segment adds picks only where its X sits below the market's own. No validation season (CFB): no segments.
SEG_Q, SEG_MIN_TUNE, SEG_MIN_HELD = 0.10, 25, 20
INJ_MIN = 0.5                     # points of injuries, either way, before a pick counts as with or against them
P4 = {'cfb': {'SEC', 'Big Ten', 'Big 12', 'ACC'}, 'cbb': {'ACC', 'B10', 'B12', 'SEC', 'BE'}}
_CONF = {}


def conf_map(sport):
    if sport not in _CONF:
        m = {}
        try:
            if sport == 'cfb':
                m = {t['team']: t['conf'] for t in json.load(open(os.path.join(ROOT, 'data', 'cfb_teams.json')))['teams']}
            elif sport == 'cbb':
                m = {t['t']: t['conf'] for t in json.load(open(os.path.join(ROOT, 'data', 'cbb_games.json')))['power']}
        except (OSError, ValueError, KeyError):
            pass
        _CONF[sport] = m
    return _CONF[sport]


# Conference labels as they stood (Nov 27 2026 context audit). The segment fit used to label every past game with today's
# conference map, a form the live board never sees for a team that has moved since (CBB: 481 of 5,284 games with an
# open in 2024-25 read conference / non-conference against the game's own flag; CFB 2017-23 had Texas in the SEC and
# the Pac-12 gone). A game in the history takes its own season's conferences and its own conference-game flag; a game
# not in it (the season in progress) takes today's map. Independents and unmapped teams never make a conference game.
# Pre-registered test (scripts/research/ctx_nov27/cross): rules tuned under each labelling, served on as-it-stood labels.
# CBB 2025-26: +4.6 units of close value on 277 changed picks (slate t 3.3), on. CFB 2021-26: -1.1 on 173 (t -0.65;
# spreads +1.3, totals -2.5), not shown better, so CFB stays on today's map until a retest.
CONF_THEN = {'cbb'}               # sports whose fit rows take their own season's conferences
CFB_CONF = {'American Athletic': 'The American', 'Mid-American': 'MAC', 'Mountain West': 'MWC', 'Conference USA': 'C-USA',
            'FBS Independents': 'IND (FBS)'}
P4_THEN = {'cfb': {'Pac-12': 2023}, 'cbb': {'P12': 2024}}     # a power conference through that season
NO_CONF = {'other', 'FCS', 'IND (FBS)', 'Ind', None}
_THEN = {}


def conf_hist(sport):
    """game id -> (home conference, away conference, conference game) as the game's own season had them"""
    if sport in _THEN:
        return _THEN[sport]
    out = {}
    try:
        if sport == 'cfb':
            d = json.load(gzip.open(os.path.join(HERE, 'data', 'cfb_hist_md.json.gz')))
            for gs in d['games'].values():
                for g in gs:
                    c = [CFB_CONF.get(g.get(k + 'Conference'), g.get(k + 'Conference')) if g.get(k + 'Classification') == 'fbs' else 'FCS'
                         for k in ('home', 'away')]
                    out[str(g['id'])] = (c[0] or 'other', c[1] or 'other', bool(g.get('conferenceGame')))
        elif sport == 'cbb':
            now = {str(t['id']): t['conf'] for t in json.load(open(os.path.join(ROOT, 'data', 'cbb_games.json')))['power']}
            by = {}
            for g in json.load(gzip.open(os.path.join(HERE, 'data', 'cbb_games_hist.json.gz'))):
                by.setdefault(g['season'], []).append(g)
            for S, gs in by.items():
                par = {}

                def f(x):
                    par.setdefault(x, x)
                    while par[x] != x:
                        par[x] = par[par[x]]
                        x = par[x]
                    return x
                for g in gs:
                    if g.get('conf'):
                        par[f(g['home'])] = f(g['away'])
                mem = {}
                for t in list(par):
                    mem.setdefault(f(t), []).append(t)
                # each of the season's groups (4+ teams, as cbb_games.conferences) takes the name most of its members
                # carry today; a name goes to one group a season, the one that holds the most of it (the 2023-24
                # Pac-12 is P12, not a second B10)
                pairs = []
                for r, ts in mem.items():
                    if len(ts) < 4:
                        continue
                    cnt = {}
                    for t in ts:
                        if now.get(t):
                            cnt[now[t]] = cnt.get(now[t], 0) + 1
                    pairs += [(-n, c, r) for c, n in cnt.items()]
                name, used = {}, set()
                for n, c, r in sorted(pairs):
                    if r not in name and c not in used:
                        name[r] = c
                        used.add(c)
                name = {r: name.get(r, 'other') for r in mem}
                for g in gs:
                    ch = name[f(g['home'])] if g['home'] in par else 'other'
                    ca = name[f(g['away'])] if g['away'] in par else 'other'
                    out[str(g['id'])] = (ch, ca, bool(g.get('conf')))
    except (OSError, ValueError, KeyError) as e:
        print('conf_hist', sport, 'not read:', e)
    _THEN[sport] = out
    return out


def conf_then(sport, g, cm):
    """(home conference, away conference, conference game) for a row: its own season's when the history has the game"""
    then = sport in CONF_THEN
    h = conf_hist(sport).get(str(g.get('id'))) if then and g.get('S') is not None else None
    if h:
        return h
    ch, ca = cm.get(g.get('home'), 'FCS' if sport == 'cfb' else 'other'), cm.get(g.get('away'), 'FCS' if sport == 'cfb' else 'other')
    return ch, ca, (ch == ca and (ch not in NO_CONF or not then))


def seg_of(sport, g, mk, side, line):
    """{family: value} for a pick: the families every sport has, plus conference ones in college"""
    out = {}
    d = str(g.get('date') or g.get('kick') or '')
    mo, dy = (int(d[5:7]), int(d[8:10])) if len(d) >= 10 else (0, 0)
    early = {'cfb': mo in (8, 9), 'nfl': mo == 9, 'cbb': mo == 11 or (mo == 12 and dy < 15), 'nba': mo in (10, 11)}[sport]
    out['season'] = 'early' if early else 'late'
    if mk == 'spread':
        out['venue'] = 'neutral' if g.get('neutral') else side
        L = g.get('L') if line is None else line
        fav = (L > 0) == (side == 'home') if L else False
        out['role'] = 'favorite' if fav else 'dog'
        a = abs(L or 0)
        bands = (3, 7, 14) if sport in ('cfb', 'nfl') else (4, 9, 15)
        out['line'] = f'<{bands[0]}' if a < bands[0] else f'{bands[0]}-{bands[1]}' if a < bands[1] else f'{bands[1]}-{bands[2]}' if a < bands[2] else f'{bands[2]}+'
        # the injury part of the margin (row 'ij': the model's availability points, home minus away): the close prices
        # injuries at about half the weight results do (data/close_target.json; scripts/injury_edge_research.py)
        if g.get('ij') is not None:
            ij = g['ij'] if side == 'home' else -g['ij']
            out['inj'] = 'none' if abs(ij) < INJ_MIN else 'with' if ij > 0 else 'against'
        # CFB bowls: the opt-out and coaching-change part of the margin (row 'opt', home minus away; scripts/cfb_optout.py),
        # which the close prices at about 60% of its weight on results
        if g.get('opt') is not None:
            op = g['opt'] if side == 'home' else -g['opt']
            out['bowl'] = 'none' if abs(op) < 1 else 'with' if op > 0 else 'against'
    else:
        out['side'] = side
        T = g.get('T') if line is None else line
        cut = {'cfb': (48, 58), 'nfl': (41, 47), 'cbb': (137, 150), 'nba': (215, 232)}[sport]
        out['total'] = 'low' if T < cut[0] else 'high' if T >= cut[1] else 'mid'
    cm = conf_map(sport)
    if cm:
        ch, ca, cg = conf_then(sport, g, cm)
        p4 = lambda c: c in P4[sport] or (sport in CONF_THEN and (g.get('S') or 9999) <= P4_THEN[sport].get(c, 0))
        hi = p4(ch) + p4(ca)
        out['tier'] = ('power' if hi == 2 else 'mixed' if hi == 1 else ('G5' if sport == 'cfb' else 'mid-major'))
        out['game'] = 'conference' if cg else 'non-conference'
        if cg:
            out['conf'] = ch
    return out


def bh(ps, q):
    """Benjamini-Hochberg: the indexes kept at false-discovery rate q"""
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    k = 0
    for r, i in enumerate(order, 1):
        if ps[i] <= q * r / len(ps):
            k = r
    return set(order[:k])


def fit_segments(res):
    """add res['sports'][sport]['segments']: the kept segment rules, and res['segmentTests']: every one tested"""
    F = json.load(open(FIT))['sports']
    cands = []
    for sport in ('cfb', 'cbb', 'nba'):
        rows = [r for r in load_wf(sport) if r.get('res') is not None]
        tune, val = set(RULE_TUNE[sport]), set(RULE_VAL[sport])
        if not val:
            continue
        caps = F.get(sport, {}).get('cap') or [None, None]
        for mk in ('spread', 'total'):
            rs = [r for r in rows if (r.get('Lo') if mk == 'spread' else r.get('To')) is not None]
            if not rs:
                continue
            cap = caps[0] if mk == 'spread' else caps[1]
            held = sorted({r['S'] for r in rs if r['S'] > max(tune | val)})
            if sport in LIVE_TEST and not held:
                held = sorted(val & {r['S'] for r in rs})
            par = res['sports'][sport]['markets'][mk]
            # every pick at the smallest X, tagged with its segments; larger X filter these
            allp = rule_bets(sport, rs, mk, RULE_GRID[mk][0], True, cap)
            for e in allp:
                e['seg'] = seg_of(sport, e['g'], mk, e['side'], e['line'])
            tp = [e for e in allp if e['S'] in tune]
            vp = [e for e in allp if e['S'] in val]
            hp = [e for e in allp if e['S'] in held]
            fams = sorted({f for e in allp for f in e['seg']})
            for fam in fams:
                vals = sorted({e['seg'][fam] for e in allp if fam in e['seg']})
                # shrunk tuning mean per value and X
                best = {}
                for x in RULE_GRID[mk]:
                    px = [e['clvRet'] for e in tp if e['gap'] >= x]
                    if len(px) < SEG_MIN_TUNE:
                        continue
                    mu = sum(px) / len(px)
                    st = {}
                    for v in vals:
                        xs = [e['clvRet'] for e in tp if e['gap'] >= x and e['seg'].get(fam) == v]
                        if len(xs) >= 5:
                            m_ = sum(xs) / len(xs)
                            s2 = sum((a - m_) ** 2 for a in xs) / max(1, len(xs) - 1)
                            st[v] = (m_, s2, len(xs))
                    if len(st) < 2:
                        continue
                    ms = [a[0] for a in st.values()]
                    mm = sum(ms) / len(ms)
                    tau2 = max(0.0, sum((a - mm) ** 2 for a in ms) / (len(ms) - 1) - sum(a[1] / a[2] for a in st.values()) / len(st))
                    for v, (m_, s2, n) in st.items():
                        B = tau2 / (tau2 + s2 / n) if tau2 + s2 / n > 0 else 0.0
                        sh = mu + B * (m_ - mu)
                        if n >= SEG_MIN_TUNE and sh > 0 and (v not in best or sh > best[v][1]):
                            best[v] = (x, sh, m_, n)
                for v, (x, sh, m_, n) in best.items():
                    if par.get('on') and x >= par['x']:
                        continue            # adds nothing over the market's own rule
                    vb = [e for e in vp if e['gap'] >= x and e['seg'].get(fam) == v]
                    vs = rule_stats(vb)
                    hb = [e for e in hp if e['gap'] >= x and e['seg'].get(fam) == v]
                    # the market's own within-slate correlation at this X: a segment's 30-200 test picks are too few
                    # for one of its own (they read 0 to the .5 ceiling)
                    st = {**rule_stats(hb), 'clvIcc': clv_icc(sport, [e for e in hp if e['gap'] >= x])}
                    t = vs['clvT'] or 0.0
                    pv = 1 - 0.5 * (1 + math.erf(t / math.sqrt(2))) if len(vb) >= SEG_MIN_HELD else 1.0
                    cands.append({'sport': sport, 'mk': mk, 'fam': fam, 'val': v, 'x': x, 'tuneShrunk': round(sh, 4), 'tuneRaw': round(m_, 4),
                                  'tuneN': n, 'valRec': vs, 'held': st, 'p': round(pv, 5), 'vb': vb, 'hb': hb, 'seasons': held})
    keep = bh([c['p'] for c in cands], SEG_Q)
    # a segment must also beat the close on the validation picks it adds (those under its market's own X)
    for i in list(keep):
        c = cands[i]
        par = res['sports'][c['sport']]['markets'][c['mk']]
        inc = [e['clvRet'] for e in c['vb'] if not (par.get('on') and e['gap'] >= par['x'])]
        c['addN'] = len(inc)
        c['addClv'] = round(sum(inc) / len(inc), 4) if inc else None
        if not inc or c['addClv'] <= 0:
            keep.discard(i)
    res['segQ'] = SEG_Q
    tests = []
    for i, c in enumerate(cands):
        hb, vb = c.pop('hb'), c.pop('vb')
        # the test-season veto: switched on on validation, off if its test picks lose to the close (or are too few)
        on = i in keep and c['held']['n'] >= 10 and (c['held']['clvRet'] or 0) > 0
        if on and (c['sport'], c['mk']) in SEG_HOLD:
            on, c['why'] = False, SEG_HOLD[(c['sport'], c['mk'])]
        pw = (res['sports'][c['sport']]['markets'][c['mk']].get('why') or '')
        if on and c['sport'] in LIVE_TEST and pw.startswith('lost to the close live'):
            on, c['why'] = False, 'its market ' + pw     # the live record that switched the market off covers its segments
        c['on'] = on
        if i in keep and not on and not c.get('why'):
            c['why'] = 'lost to the close on the test seasons'
        if on:
            c['k'] = round(sum(e['clv'] for e in vb if e.get('clv') is not None) / sum(e['edge'] for e in vb), 3)
            par = res['sports'][c['sport']]['markets'][c['mk']]
            c['frac'] = par.get('frac') or 0.25
            res['sports'][c['sport']].setdefault('segments', []).append({k: c.get(k) for k in ('mk', 'fam', 'val', 'x', 'k', 'frac', 'valRec', 'held', 'tuneShrunk', 'tuneN', 'addN', 'addClv')})
            c['_hb'] = hb
        tests.append(c)
    # what the kept segments add: held-out picks no market rule already makes, per week
    add = {}
    for c in tests:
        if not c['on']:
            continue
        par = res['sports'][c['sport']]['markets'][c['mk']]
        for e in c.pop('_hb'):
            if par.get('on') and e['gap'] >= par['x']:
                continue
            add.setdefault(c['sport'], {})[(e['g']['id'], c['mk'])] = e
    for sport, d in add.items():
        es = list(d.values())
        wk = lambda e: datetime.date.fromisoformat(DU.et_day(e['g']['date'])).isocalendar()[:2]
        # weeks with games in the held-out seasons (any game of the sport, not only picks)
        allw = {wk({'g': r}) for r in load_wf(sport) if r['S'] in {e['S'] for e in es}}
        res['sports'][sport]['segAdds'] = {**rule_stats(es), 'seasons': sorted({e['S'] for e in es}), 'weeks': len(allw),
                                           'perWeek': round(len(es) / len(allw), 1) if allw else None}
    res['segmentTests'] = [{k: v for k, v in c.items()} for c in tests]
    print('segments tested', len(tests), 'kept', sum(c['on'] for c in tests))
    for c in tests:
        if c['on'] or c['p'] < 0.05:
            print(' ', 'KEEP' if c['on'] else 'drop', c['sport'], c['mk'], c['fam'], c['val'], 'x', c['x'], 'tune', c['tuneShrunk'], c['tuneN'],
                  'val', c['valRec']['n'], c['valRec']['clvRet'], c['valRec']['clvT'],
                  'held', c['held']['n'], c['held']['clvRet'], c['held']['clvT'], c['held']['w'], c['held']['l'], c['held']['roi'], 'p', c['p'])
    for sport in res['sports']:
        if 'segAdds' in res['sports'][sport]:
            print(sport, 'adds', res['sports'][sport]['segAdds'])


# ---------------------------------------------------------------- live

# the injury term's name in each game build's parts (CBB lists it only when it is worth 0.5+ points, INJ_MIN)
INJ_PART = {'cbb': 'availability'}


# a game build older than this flags no new picks (Nov 11 2026 audit, TSF-5: a crashed CBB build froze the model ~25 h
# while every picks run looked fresh). Open picks keep their stakes; the gate lifts on the next good build
MODEL_STALE_H = 12


def model_age(sport, now):
    """(the game build's asof, its age in hours); a date-only asof counts from the end of that day"""
    try:
        a = json.load(open(os.path.join(ROOT, 'data', f'{sport}_games.json'))).get('asof')
    except (OSError, ValueError):
        return None, None
    if not a:
        return None, None
    t = iso(a) if 'T' in a else iso(a + 'T00:00:00Z') + datetime.timedelta(days=1)
    return a, round((now - t).total_seconds() / 3600, 1)


def board(sport):
    """this slate from the sport's own build: list of {id, espn, kick, home, away, m, L, tm, T, mlH, mlA, oH, oA}"""
    out = []
    if sport == 'cfb':
        d = json.load(open(os.path.join(ROOT, 'data', 'cfb_games.json')))
        for g in d.get('games', []):
            p = g.get('proj') or {}
            if g.get('market') is None or p.get('margin') is None:
                continue
            ml, so = g.get('ml') or {}, g.get('spreadOdds') or {}
            out.append({'id': str(g['id']), 'espn': str(g['id']), 'kick': g['date'], 'home': g['home']['name'], 'away': g['away']['name'],
                        # tPre: a week-1 total (cfb_model.mjs predict), shown on the board but never bet
                        'm': p['margin'], 'L': -float(g['market']), 'tm': None if p.get('tPre') else p.get('total'), 'T': g.get('total'),
                        'mlH': ml.get('home'), 'mlA': ml.get('away'), 'oH': so.get('home'), 'oA': so.get('away'),
                        'neutral': int(bool(g.get('neutral'))),
                        **({'opt': p['parts'].get('opt', 0) + p['parts'].get('hc', 0)} if 'opt' in (p.get('parts') or {}) else {})})
        return out
    d = json.load(open(os.path.join(ROOT, 'data', f'{sport}_games.json')))
    for g in d.get('games', []):
        if g.get('line') is None or g.get('final'):
            continue
        ml = g.get('ml') or {}
        h, a = g['home'], g['away']
        out.append({'id': str(g['id']), 'espn': str(g.get('espn') or g['id']), 'kick': g.get('kick') or g.get('tip'),
                    'home': h['n'] if isinstance(h, dict) else h, 'away': a['n'] if isinstance(a, dict) else a,
                    'm': g['margin'], 'L': float(g['line']), 'tm': g.get('total'), 'T': g.get('tline'),
                    'mlH': ml.get('home'), 'mlA': ml.get('away'), 'neutral': int(bool(g.get('neutral'))),
                    'ij': (g.get('parts') or {}).get(INJ_PART.get(sport), 0.0) if sport in INJ_PART else None})
    return out


def dk_prices(sport, games, now):
    """DraftKings' current lines and prices from ESPN's scoreboard (scripts/odds_snap.py), read at this build: the
    game's build can be hours old by tip, and before this only CFB spreads carried a price, the rest -110 (Oct 21)"""
    cur = {}
    lo, hi = OS.DAYS[sport]
    for dd in range(lo, hi + 1):
        day = (now + datetime.timedelta(days=dd)).strftime('%Y%m%d')
        try:
            j = OS.get(f'https://site.api.espn.com/apis/site/v2/sports/{ESPN[sport]}/scoreboard?dates={day}{OS.QUERY[sport]}')
        except Exception as e:
            print(f'{sport} {day}: DK prices failed ({e})')
            continue
        for ev in j.get('events', []):
            o = OS.dk((ev.get('competitions') or [{}])[0])
            if o:
                cur[str(ev['id'])] = o[0]
    # Polymarket US's main lines after its taker fee first (Nov 15 2026, Noah: "use Polymarket instead of Novig across
    # the site"); Novig where Polymarket has no game; DraftKings where neither has one
    import polymarket
    try:
        nv = polymarket.book(sport, now)
    except Exception as e:
        print(f'{sport}: Polymarket failed ({e})')
        nv = {}
    n, by = 0, {}
    for g in games:
        c, src = polymarket.merge(nv.get(str(g['espn'])), cur.get(str(g['espn'])))
        if not c:
            continue
        n += 1
        g['book'] = src.get('L') or src.get('T') or src.get('mlH')
        g['bks'] = src                          # each market's venue: a spread on Polymarket, a total on DraftKings
        g['lad'] = c.get('lad') or {}           # Polymarket's other rungs of each market it priced (rung picks)
        by[g['book']] = by.get(g['book'], 0) + 1
        for k in ('L', 'oH', 'oA', 'T', 'oO', 'oU', 'mlH', 'mlA'):
            if c.get(k) is not None:
                g[k] = c[k]
    print(f'{sport}: lines and prices on {n} games {by}')


VOID_STATUS = {'STATUS_POSTPONED', 'STATUS_CANCELED', 'STATUS_CANCELLED', 'STATUS_FORFEIT', 'STATUS_ABANDONED'}
VOID_DAYS = 3                     # no final this long after the start: the game was not played as scheduled (void)


def espn_final(sport, eid):
    """(home score, away score) once final; 'void' when ESPN marks the game postponed or cancelled (a pick whose
    game moved to a new date follows the board's kick instead and never gets here); None while it isn't settled"""
    try:
        req = urllib.request.Request(f'https://site.api.espn.com/apis/site/v2/sports/{ESPN[sport]}/summary?event={eid}', headers={'User-Agent': UA})
        j = json.load(urllib.request.urlopen(req, timeout=20))
        c = j['header']['competitions'][0]
        if (c['status']['type'].get('name') or '').upper() in VOID_STATUS:
            return 'void'
        if not c['status']['type'].get('completed'):
            return None
        sc = {x['homeAway']: float(x['score']) for x in c['competitors']}
        return sc['home'], sc['away']
    except Exception:
        return None


def iso(t):
    return datetime.datetime.fromisoformat(t.replace('Z', '+00:00'))


def et_date(kick):
    """the US Eastern date of a start (EDT or EST, not a fixed UTC offset)"""
    from zoneinfo import ZoneInfo
    return iso(kick).astimezone(ZoneInfo('America/New_York')).date()


def archive_rows(sport):
    """every snapshot in the odds archive for a sport, oldest first"""
    rows = []
    if os.path.isdir(ODDS):
        for fn in sorted(os.listdir(ODDS)):
            if fn.startswith(sport + '-') and fn.endswith('.jsonl'):
                with open(os.path.join(ODDS, fn)) as f:
                    rows += [json.loads(x) for x in f if x.strip()]
    return rows


def archive(sport, games, now, rows):
    """The timed odds archive (scripts/data/odds/<sport>-<yyyy-mm>.jsonl): each game not yet started, at every build that
    sees its line or price or the model's number change, with the time it was seen and the model's margin and total
    as they stood then (so a bet-timing test never uses news the line didn't have). Returns the new rows."""
    last = {}
    for r in rows:
        last[r['id']] = r
    new = []
    stamp = now.strftime('%Y-%m-%dT%H:%M:%SZ')
    for g in games:
        if not g.get('kick') or iso(g['kick']) <= now or g.get('L') is None:
            continue
        snap = {k: (round(float(g[k]), 2) if k in ('m', 'tm') else g[k]) if g.get(k) is not None else None for k in SNAP}
        kick = iso(g['kick']).strftime('%Y-%m-%dT%H:%M:%SZ')
        prev = last.get(str(g['id']))
        if prev and all(prev.get(k) == snap[k] for k in SNAP) and prev.get('k') == kick:
            continue
        new.append({'t': stamp, 'id': str(g['id']), 'k': kick, **snap})
    if new:
        os.makedirs(ODDS, exist_ok=True)
        with open(os.path.join(ODDS, f'{sport}-{now:%Y-%m}.jsonl'), 'a') as f:
            for r in new:
                f.write(json.dumps(r, separators=(',', ':')) + '\n')
    return new


def rule_options(sport, g, R, segs=()):
    """(picks, misses) for one game under the rules: a pick is the model's side of a market it sits x+ off, x from
    the market's rule or a kept segment the pick falls in (the lowest that applies), bet on the spread or the moneyline
    (the side) or the total, priced on the calibrated chance; misses carry why"""
    opts, near = [], []
    for mk in ('spread', 'total'):
        r = R.get(mk) or {}
        m, line = (g.get('m'), g.get('L')) if mk == 'spread' else (g.get('tm'), g.get('T'))
        if m is None or line is None:
            continue
        edge = abs(m - line)
        side = ('home' if m > line else 'away') if mk == 'spread' else ('over' if m > line else 'under')
        sg = seg_of(sport, g, mk, side, line)
        rules = [{'x': r['x'], 'k': r['k'], 'frac': r.get('frac'), 'seg': None}] if r.get('on') and r.get('k') else []
        rules += [{'x': z['x'], 'k': z['k'], 'frac': z.get('frac'), 'seg': f"{z['fam']}: {z['val']}"} for z in segs
                  if z['mk'] == mk and sg.get(z['fam']) == z['val']]
        pk = {('spread', 'home'): 'oH', ('spread', 'away'): 'oA', ('total', 'over'): 'oO', ('total', 'under'): 'oU'}[(mk, side)]
        po, pbk = best_of(g, pk, price_of(g, mk, side))
        base = {'mk': mk, 'side': side, 'line': line, 'edge': round(edge, 1), 'price': po,
                **({'bk': pbk} if pbk else {})}
        if not rules:
            near.append({**base, 'x': None, 'why': f'{mk} market off'})
            continue
        rule = min(rules, key=lambda z: z['x'])
        base['x'] = rule['x']
        cap = r.get('cap') if r.get('cap') is not None else R.get('_cap', {}).get(mk)
        if cap is not None and edge > cap * CAP_OUT:
            near.append({**base, 'why': 'gap too big: a bad line'})
            continue
        if edge < rule['x']:
            near.append({**base, 'why': f"edge under {rule['x']:g}" + (f" ({rule['seg']})" if rule['seg'] else '')})
            continue
        if rule['seg']:
            base['seg'] = rule['seg']
        inst = [(mk, line, base['price'], False, pbk)]
        if mk == 'spread':
            o, obk = best_of(g, 'mlH' if side == 'home' else 'mlA', price(g.get('mlH') if side == 'home' else g.get('mlA')))
            if o is not None and abs(o) <= ML_CAP:
                inst.append(('ml', None, o, True, obk))
        # Polymarket's other rungs of the same market (dk_prices: g['lad'], all-in after the fee)
        for x, a, b in (g.get('lad') or {}).get('L' if mk == 'spread' else 'T') or []:
            o = a if side in ('home', 'over') else b
            if o is not None and x != line and abs(x - line) <= RUNG_PTS and abs(o) <= ML_CAP:
                inst.append((mk, x, o, 'rung', 'poly'))
        # the spread or total is priced off the market's fair line, not the rung (lean()): the chance and the stake
        # then follow the rung's own price lean. The cut X still reads the gap from the rung
        fair, mkt = lean(sport, g, mk, side, line)
        gf = fair_gap(side, line, edge, fair, cap)
        for imk, iline, o, ml, ibk in inst:
            rg = ml == 'rung'
            if rg:
                cal = rung_cal(sport, mk, side, line, sized(edge, cap), rule['k'], iline)
                if not cal:
                    continue
                c, ml = cal[0], False
            else:
                c = calib(sport, mk, side, line, sized(edge, cap), rule['k'], ml) if ml or fair is None else calib(sport, mk, side, line, gf, rule['k'], fair=fair)
            if c is None:
                continue
            w, _, l = c
            ev = w * (dec(o) - 1) - l
            if ev <= 0:
                if imk == mk and fair is not None:
                    near.append({**base, 'why': f'no edge at {o:+.0f}'})
                continue
            if not rg:
                cal = ml_cal(sport, side, line, sized(edge, cap), rule['k']) if ml else None
            gap, mk_ = (sized(edge, cap), None) if ml or rg else (gf, mkt)
            u = stake_du(sport, imk, c, o, gap=gap, cal=cal, mkt=mk_)
            if u <= 0:
                # no calibrated edge at this price (Oct 27 2026): a DraftKings fallback at -110 needs more than Novig
                if imk == mk:
                    near.append({**base, 'why': f'no edge at {o:+.0f}'})
                continue
            opts.append({**{k: v for k, v in base.items() if k not in ('bk', 'nv')},
                         **({'bk': ibk} if ibk else {}),
                         'mk': imk, 'line': iline, 'price': o, 'p': round(w, 3), 'ev': round(ev, 3),
                         'units': u, '_c': c, '_cal': cal, '_gap': gap, '_mkt': mk_,
                         **({'fair': round(fair, 2)} if fair is not None and not ml and not rg else {}),
                         **({'lineM': line} if rg else {}),
                         **({'sz': round(cap, 1)} if cap is not None and edge > cap else {})})
    return opts, near


def flag_line(e):
    """the line a pick was flagged at, as the market's own number (home margin or total): a moneyline's is the spread
    line beside it (lineL; older picks rebuilt from the model and the gap they were flagged with)"""
    if e['mk'] != 'ml':
        return e['lineM'] if e.get('lineM') is not None else e.get('line')
    if e.get('lineL') is not None:
        return e['lineL']
    if e.get('m') is None or e.get('edge') is None:
        return None
    return e['m'] - e['edge'] if e['side'] == 'home' else e['m'] + e['edge']


def model_moved(e, g, mm=None):
    """True when the model (g's, or mm) no longer clears the pick's cut x at its flagged line, False when it does,
    None when there is no model or line to judge by"""
    if mm is None:
        if not g:
            return None
        mm = g.get('tm') if e['mk'] == 'total' else g.get('m')
    line, x = flag_line(e), e.get('x')
    if mm is None or line is None or x is None:
        return None
    gap = (mm - line) * (1 if e['side'] in ('home', 'over') else -1)
    return gap < x - 1e-9


def live(sport):
    F = json.load(open(FIT))['sports'].get(sport)
    fn = OUT.format(sport)
    try:
        old = json.load(open(fn))
    except (OSError, ValueError):
        old = {}
    log = old.get('log', [])
    if not F:
        return print(f'{sport} picks: no fit')
    coef = F['b']
    cap = tuple(F.get('cap') or (None, None))
    try:
        RJ = json.load(open(RULES))
        RS = RJ['sports'][sport]
    except (OSError, ValueError, KeyError):
        RJ, RS = {}, {}
    R, SEGS = dict(RS.get('markets') or {}), RS.get('segments') or []
    R['_cap'] = {'spread': cap[0], 'total': cap[1]}
    szd = lambda e: e['sz'] if e.get('sz') is not None else e['edge']      # the gap a pick is sized on (sized())
    now = datetime.datetime.now(datetime.timezone.utc)
    stamp = now.strftime('%Y-%m-%dT%H:%M:%SZ')
    # the live rule monitor (scripts/rule_monitor.py): a rule or segment losing to the close since its clock started
    # stops here, and its open picks are withdrawn below, until a refit changes or re-tests it
    # the tests count every pick the rules flagged (rule_monitor.judged): passes, and the withdrawn ones kept in wlog
    wlog = old.get('withdrawnLog', [])
    mon, stopped = RM.pick_state(sport, {**RS, '_asof': RJ.get('asof')}, log + wlog, old.get('monitor'), stamp)
    for i in stopped:
        if ' | ' not in i and R.get(i):
            R[i] = {**R[i], 'on': False, 'why': 'stopped by the live monitor: ' + (
                'live picks worth too little of the backtest edge (drift test)' if (mon['stopped'].get(i) or {}).get('test') == 'drift'
                else 'losing to the close')}
    SEGS = [z for z in SEGS if f"{z['mk']} | {z['fam']}: {z['val']}" not in stopped]
    if stopped:
        print(f'{sport}: stopped by the live monitor:', ', '.join(sorted(stopped)))
    # the paper switch (rule_monitor.paper_state, Nov 11 2026): a paper sport keeps flagging, logging and grading its
    # picks (the tests and the stake calibration read them) but they leave the picks board, the paper book's bankroll,
    # the night cap and the alerts until the picks judged since it went paper beat the close
    pst = RM.paper_state(sport, log + wlog)
    paper = pst['paper']
    if paper:
        print(f"{sport}: PAPER since {pst['since']} ({pst['why']})")
    games = board(sport)
    m_asof, m_age = model_age(sport, now)
    stale = m_age is not None and m_age > MODEL_STALE_H
    if stale:
        print(f'{sport}: model build {m_asof} is {m_age} h old (> {MODEL_STALE_H}): no new picks')
    dk_prices(sport, games, now)
    arch = archive_rows(sport)
    arch += archive(sport, games, now, arch)
    offs = recenter_live(sport, games, arch, now)
    if offs:
        print(f'{sport}: totals recentred by', offs)
    # the close: each game's last archived snapshot before its kick
    closes = {}
    for r in arch:
        if r['t'] < r['k']:
            closes[r['id']] = r
    # a pick not yet started whose rule has since been switched off (a refit; Oct 21 2026, when bad opening lines were
    # cleaned out) is withdrawn: the rules the record is judged by never made it. The game can be flagged again below.
    segl = {(z['mk'], f"{z['fam']}: {z['val']}"): z['x'] for z in SEGS}

    def ruled(e):
        rmk = 'spread' if e['mk'] == 'ml' else e['mk']
        r = R.get(rmk) or {}
        if r.get('on') and e['edge'] >= r['x']:
            return True
        x = segl.get((rmk, e.get('seg')))
        return x is not None and e['edge'] >= x
    Gb = {g['id']: g for g in games}
    # an ungraded pick's start follows the board's (Nov 4 2026 audit: a pick flagged while its game had ESPN's no-time
    # placeholder, 00:00 ET of game day, kept it after the time was set, so it froze as started half a day early:
    # restake, pass, the night cap's locked stakes and the alerts all read the placeholder; Minnesota at UCLA, 05:00Z
    # vs a 17:00Z kick). The odds archive's close already uses each snapshot's own start.
    for e in log + wlog:
        g = Gb.get(e['id'])
        if g and e.get('res') is None and g.get('kick') and iso(g['kick']) != iso(e['kick']):
            e['kick'] = g['kick']
    for e in log:
        g = Gb.get(e['id'])
        if (e.get('res') is None and iso(e['kick']) > now and e['mk'] == 'total' and g and g.get('tmRaw') is not None
                and 'tmRaw' not in e and e.get('line') is not None):
            e['edge'] = round((g['tm'] - e['line']) * (1 if e['side'] == 'over' else -1), 1)
            e['tmRaw'], e['tm'] = round(g['tmRaw'], 1), round(g['tm'], 1)
            # the gap it is sized on follows the new edge (Nov 1 2026: CBB opener picks flagged at 10-14 kept the cap's
            # 10.4 after recentring to 2-3 and were staked as if still at the cap)
            tc = R['_cap'].get('total')
            if tc is not None and e['edge'] > tc:
                e['sz'] = round(tc, 1)
            else:
                e.pop('sz', None)
    gone = [e for e in log if e.get('res') is None and iso(e['kick']) > now and not ruled(e)]
    # withdrawn picks stay listed (out of the record) until their game is over, so a bet already placed on one is not
    # left without a trace on the board
    wd = [e for e in old.get('withdrawn', []) if iso(e['kick']) > now - datetime.timedelta(hours=4)]
    wd += [{**{k: e[k] for k in ('id', 'sport', 'kick', 'home', 'away', 'mk', 'side', 'line', 'price', 'units', 'edge', 'x') if k in e}, 'withdrawn': stamp} for e in gone]
    if gone:
        # out of the log (the record, the bankroll, the paper book and the night cap read it as the bets), kept whole in
        # withdrawnLog and graded there like any pick: it was flagged at a line someone could take, so the close value
        # tests and the stake calibration count it (rule_monitor.judged, units.live_pairs)
        wlog = wlog + [{**e, 'withdrawn': stamp} for e in gone]
        log = [e for e in log if e not in gone]
        print(f'{sport}: withdrew {len(gone)} open picks whose rule is off:', ', '.join(f"{e['away']}@{e['home']} {e['mk']} {e['side']}" for e in gone))
    # one pick a game per family, the side (spread or its moneyline) and the total (a game whose total
    # was flagged first never got its spread, Denver at Phoenix); both size on the slate's pick count
    fam = lambda mk: 'total' if mk == 'total' else 'side'
    seen = {(e['id'], fam(e['mk'])) for e in log}
    G = {g['id']: g for g in games}
    cur = {}
    top = []
    gtab = {}
    # every upcoming game's options first: picks on one slate (an ET day; the football board is one week) size together
    ahead = {g['id']: rule_options(sport, g, R, SEGS) for g in games if g['kick'] and iso(g['kick']) > now}
    slate = lambda g: 'week' if sport in ('cfb', 'nfl') else et_date(g['kick']).isoformat()
    n_slate = {}
    for g in games:
        n = len({fam(o['mk']) for o in ahead.get(g['id'], ([], []))[0]})
        if n:
            n_slate[slate(g)] = n_slate.get(slate(g), 0) + n
    for g in games:
        if g['id'] not in ahead:
            continue
        opts, near = ahead[g['id']]
        # every option that clears now, so an open pick's Now cell reads its own market even when another is best
        for o in opts:
            o['units'] = early_scale(sport, g['kick'], stake_du(sport, o['mk'], o['_c'], o['price'], n_slate[slate(g)], o['_gap'], o.get('_cal'), o.get('_mkt')))
            if o['mk'] != 'ml' and not o.get('_cal'):
                o['_cw'] = DU.priced(DU.params(sport, o['mk']), o['_c'], o['price'], o['_gap'], mkt=o.get('_mkt'))[0]
                o['_cw'] = (o['_cw'], o['_c'][1], 1 - o['_c'][1] - o['_cw'])
            if 'lineM' not in o:
                cur.setdefault(g['id'], {})[(o['mk'], o['side'])] = {k: o[k] for k in ('mk', 'side', 'line', 'price', 'ev', 'units')}
        best = {}
        for o in opts:
            if fam(o['mk']) not in best or (growth(o), o['ev']) > (growth(best[fam(o['mk'])]), best[fam(o['mk'])]['ev']):
                best[fam(o['mk'])] = o
        for pick in sorted(best.values(), key=lambda o: o['ev']):
            c_, cal_ = pick.pop('_c'), pick.pop('_cal', None)
            pick.pop('_cw', None)
            pick['pDU'], pick['evDU'] = du_view(sport, pick['mk'], c_, pick['price'], pick.pop('_gap'), cal_, pick.pop('_mkt', None))
            gtab[str(g['id'])] = {**{k: pick[k] for k in ('mk', 'side', 'line', 'price', 'ev', 'edge', 'units', 'bk') if k in pick}, 'home': g['home'], 'away': g['away'], 'state': 'stale' if stale else 'pick'}
            if (g['id'], fam(pick['mk'])) not in seen and not stale:
                seen.add((g['id'], fam(pick['mk'])))
                log.append({'id': g['id'], 'espn': g['espn'], 'sport': sport, 'kick': g['kick'], 'home': g['home'], 'away': g['away'],
                            **{k: pick[k] for k in ('mk', 'side', 'line', 'price', 'p', 'ev', 'units', 'edge', 'x', 'pDU', 'evDU', 'sz', 'fair', 'bk', 'nv', 'lineM') if k in pick}, **({'seg': pick['seg']} if pick.get('seg') else {}),
                            'm': round(g['m'], 1), 'tm': round(g['tm'], 1) if g.get('tm') is not None else None,
                            **({'tmRaw': round(g['tmRaw'], 1)} if g.get('tmRaw') is not None else {}),
                            **({'lineL': g['L']} if pick['mk'] == 'ml' else {}), 'flagged': stamp, **({'paper': True} if paper else {})})
        if not best and near:
            n = max(near, key=lambda o: o['edge'])
            gtab[str(g['id'])] = {**{k: n[k] for k in ('mk', 'side', 'line', 'price', 'edge')}, 'ev': None, 'units': 0.0,
                                  'home': g['home'], 'away': g['away'], 'state': 'off' if n['x'] is None else 'under'}
            # the board: the games that miss, by how close they come to their market's cut
            top.append({'id': g['id'], 'sport': sport, 'kick': g['kick'], 'home': g['home'], 'away': g['away'],
                        **{k: n[k] for k in ('mk', 'side', 'line', 'price', 'edge', 'x')}, 'why': n['why'],
                        'm': round(g['m'], 1), 'tm': round(g['tm'], 1) if g.get('tm') is not None else None})
    # every open pick is staked by the current Dengler Units fit until it starts, at its flagged line, price and edge
    # (a refit or a new DU fit restakes the board; a pick's stake is fixed once its game starts)
    for e in log:
        g = G.get(e['id'])
        if e.get('res') is not None or iso(e['kick']) <= now or not g or e['mk'] == 'ml' or e.get('line') is None:
            continue
        r = R.get(e['mk']) or {}
        ks = [(r['x'], r['k'], None)] if r.get('on') and r.get('k') and e['edge'] >= r['x'] else []
        ks += [(z['x'], z['k'], f"{z['fam']}: {z['val']}") for z in SEGS if z['mk'] == e['mk'] and f"{z['fam']}: {z['val']}" == e.get('seg') and e['edge'] >= z['x']]
        if not ks:
            continue
        x_, k_, seg_ = min(ks, key=lambda q: q[0])      # the rule it stands on now, shown as its cut
        e['x'] = x_
        if seg_:
            e['seg'] = seg_
        else:
            e.pop('seg', None)
        # at the fair line it was flagged with (lean(); a pick from before it was kept has none: the rung as a coin)
        fair = e.get('fair')
        gf = szd(e) if fair is None else fair_gap(e['side'], e['line'], e['edge'], fair, R['_cap'].get(e['mk']))
        cal = None
        if e.get('lineM') is not None:          # a ladder rung: calibrated off its main line (rung_cal)
            cal = rung_cal(sport, e['mk'], e['side'], e['lineM'], szd(e), k_, e['line'])
            c, gf, mkt = (cal[0] if cal else None), szd(e), None
        else:
            c = calib(sport, e['mk'], e['side'], e['line'], gf, k_, fair=fair)
            mkt = None if fair is None else lean_at(sport, e['mk'], e['side'], e['line'], fair)
        if c is not None:
            e['units'] = early_scale(sport, e['kick'], stake_du(sport, e['mk'], c, e['price'], n_slate.get(slate(g)) or 1, gf, cal=cal, mkt=mkt))
            e.pop('unitsRaw', None)     # a fresh stake: the night cap (scripts/night_cap.py) rescales it after the write
            e.pop('unitsCap', None)
            e['pDU'], e['evDU'] = du_view(sport, e['mk'], c, e['price'], gf, cal=cal, mkt=mkt)
            e['p'], e['ev'] = round(c[0], 3), round(c[0] * (dec(e['price']) - 1) - c[2], 3)
            # the worst line the pick still clears its cut at, from the model as it stands now (half points, rounded
            # against the bet): past it, the line has moved through the edge
            mm = g.get('tm') if e['mk'] == 'total' else g.get('m')
            if mm is not None:
                lo, hi = math.floor((mm - x_) * 2) / 2, math.ceil((mm + x_) * 2) / 2
                e['betTo'] = (lo if e['side'] in ('over', 'home') else hi) + ((e['line'] - e['lineM']) if e.get('lineM') is not None else 0)
    # the line at kickoff (the last one this build saw before the game) for closing line value; then the final
    for e in log + wlog:
        g = G.get(e['id'])
        if g and e.get('res') is None and iso(g['kick']) > now:
            e['close'] = g['T'] if e['mk'] == 'total' else g['L']
        if e.get('res') is not None or iso(e['kick']) > now - datetime.timedelta(hours=3):
            continue
        fin = espn_final(sport, e['espn'])
        if fin is None and iso(e['kick']) < now - datetime.timedelta(days=VOID_DAYS):
            fin = 'void'
        if fin == 'void':
            # postponed, cancelled or never played: settled as no bet (as the books void it; the paper book and tennis
            # treat res 'void' the same way), out of the record, the close value and the night's locked stake
            e['res'], e['profit'], e['void'] = 'void', 0.0, True
            continue
        if not fin:
            continue
        hs, as_ = fin
        e['score'] = [as_, hs]
        if e['mk'] == 'total':
            d = hs + as_ - e['line']
            win = None if d == 0 else (d > 0) == (e['side'] == 'over')
        elif e['mk'] == 'spread':
            d = hs - as_ - e['line']
            win = None if d == 0 else (d > 0) == (e['side'] == 'home')
        else:
            d = hs - as_
            win = None if d == 0 else (d > 0) == (e['side'] == 'home')
        e['res'] = 'p' if win is None else ('w' if win else 'l')
        e['profit'] = 0.0 if win is None else round(dec(e['price']) - 1 if win else -1.0, 3)
    # closing line value: the pick's line and price against the close (the last line archived before the start, else
    # the last this build saw), as points and as the return the bet was worth if the close is the true price
    for e in log + wlog:
        if e.get('res') in (None, 'void'):
            continue
        c = closes.get(str(e['id']))
        if c:
            e['close'] = c['T'] if e['mk'] == 'total' else c['L']
            if e['mk'] == 'ml':
                e['closeML'] = [c.get('mlH'), c.get('mlA')]
        if e.get('close') is None:
            continue
        cml = tuple(e['closeML']) if e.get('closeML') and None not in e['closeML'] else None
        C.judge(e, sport, e['mk'], e['side'], e['line'], e['price'], e['close'], cml)
    # a pick marked pass before its start (the model moved off it: no longer clears its cut at its flagged line) was never
    # a bet: graded and shown, but out of the record and the bankroll; a market move alone keeps it in
    done = [e for e in log if e.get('res') in ('w', 'l', 'p') and not e.get('pass')]
    rec = summ([{'profit': e['profit'], 'units': e['units'], 'ev': e['ev']} for e in done]) if done else {'n': 0}
    if done:
        # DU compounds: each pick is a % of the bankroll when it was flagged, so the record's bankroll multiplies through
        # the graded picks in kick order (1 DU = 1% of the bankroll then; every win is reinvested)
        # per ET night, as the nightly cap sizes: a night's bets all stand on its opening bankroll
        import night_cap
        bank, nights = 1.0, {}
        for e in done:
            nights.setdefault(night_cap.night(e['kick']), []).append(e)
        for n in sorted(nights):
            bank *= 1 + sum(e['units'] / 100 * e['profit'] for e in nights[n])
        rec['sized']['bank'] = round(bank, 4)
    rec.update(C.summary(done))
    rec['byMarket'] = {mk: {**C.summary([e for e in done if e['mk'] == mk]), 'n': sum(1 for e in done if e['mk'] == mk)} for mk in MARKETS}
    picks = []
    for e in log:
        if e.get('res') is None and iso(e['kick']) > now - datetime.timedelta(hours=4):
            p = dict(e)
            p['now'] = cur.get(e['id'], {}).get((e['mk'], e['side']))
            # pass only when the model moved: the model as it stands no longer clears the pick's cut
            # at its FLAGGED line. A market move alone never passes a pick (it stays in the record, the bankroll and the
            # paper book at its flagged line and stake); before, passing on the current line dropped the picks the close
            # moved toward. The last call before the start stands once the game is on; off the board, it stays as was.
            if iso(e['kick']) > now:
                mv = model_moved(e, G.get(e['id']))
                if mv:
                    e['pass'] = p['pass'] = True
                elif mv is not None:
                    e.pop('pass', None)
                    p.pop('pass', None)
            picks.append(p)
    picks.sort(key=lambda p: -(p.get('evDU') if p.get('evDU') is not None else p['ev']))
    paper_picks = []
    if paper:
        paper_picks, picks = picks, []
        for p in paper_picks:
            p['paper'] = True
        for e in log:
            if e.get('res') is None and iso(e['kick']) > now:
                e['paper'] = True                         # open picks already flagged leave the night cap and alerts too
        for gm in gtab.values():
            if gm.get('state') == 'pick':
                gm['state'] = 'paper'
    live_ids = {(e['id'], fam(e['mk'])) for e in log}
    wd = [w for w in wd if (w['id'], fam(w['mk'])) not in live_ids]
    top.sort(key=lambda b: (b['x'] is None, -(b['edge'] / b['x']) if b['x'] else -b['edge']))
    # bet timing: the model's side at each archived line, by hours before the start, judged by the close
    mins = {'cfb': 3, 'nfl': 2, 'cbb': 3, 'nba': 2}
    timing = C.timing(sport, arch, mins[sport])
    out = {'sport': sport, 'name': NAMES[sport], 'asof': stamp, 'recenter': offs, 'monitor': mon, 'paper': paper, 'paperState': pst,
           'model': {'asof': m_asof, 'ageH': m_age, 'stale': stale},
           'picks': picks, 'paperPicks': paper_picks, 'withdrawn': wd, 'board': top[:25], 'games': gtab, 'record': rec,
           'timing': {'minEdge': mins[sport], 'snapshots': len(arch), 'buckets': timing},
           'recent': sorted(done, key=lambda e: e['kick'], reverse=True)[:40], 'log': log, 'withdrawnLog': wlog}
    import checked
    same = bool(old) and checked.body(old) == json.loads(json.dumps(checked.body(out)))
    out = checked.stamp(old, out, now, same=same)
    if same:
        if out is not None:
            with open(fn, 'w') as f:
                json.dump(out, f, indent=1)
        return print(f'{sport} picks: no change' + ('' if out is None else ', checked'))
    with open(fn, 'w') as f:
        json.dump(out, f, indent=1)
    print(f'{sport} picks: {len(picks)} open, {len(done)} graded')
    # the nightly exposure cap over every sport's picks (40% a night; scripts/night_cap.py)
    import night_cap
    night_cap.apply([sport])


def book_stats(log):
    """the record's numbers on a log: n, mean clvRet, flat ROI and the bankroll compounded per ET night"""
    import night_cap
    done = [e for e in log if e.get('res') in ('w', 'l', 'p') and not e.get('pass')]
    cv = [e['clvRet'] for e in done if e.get('clvRet') is not None]
    bank, nights = 1.0, {}
    for e in done:
        nights.setdefault(night_cap.night(e['kick']), []).append(e)
    for n in sorted(nights):
        bank *= 1 + sum((e.get('units') or 0) / 100 * e['profit'] for e in nights[n])
    return {'n': len(done), 'clvN': len(cv), 'clvRet': round(sum(cv) / len(cv), 4) if cv else None,
            'roi': round(sum(e['profit'] for e in done) / len(done), 4) if done else None, 'bank': round(bank, 4)}


def repass(sport, write=False):
    """re-judge the pass flag of every started pick under the model-moved rule (Nov 4 2026): the model at the last
    archived snapshot before the start (the build that last set the flag) against the pick's flagged line. A recentred
    total keeps the offset it was flagged with (the archive keeps the raw model). Picks with no snapshot keep their flag.
    Returns (before, after, changes)."""
    fn = OUT.format(sport)
    d = json.load(open(fn))
    log = d.get('log', [])
    before = book_stats(log)
    last = {}
    for r in archive_rows(sport):
        if r['t'] < r['k']:
            last[r['id']] = r
    now = datetime.datetime.now(datetime.timezone.utc)
    ch = {'unpassed': 0, 'passed': 0, 'noSnap': 0}
    for e in log:
        if e.get('void') or e.get('res') == 'void' or iso(e['kick']) > now:
            continue
        r = last.get(str(e['id']))
        mm = None
        if r:
            if e['mk'] == 'total':
                mm = r.get('tm')
                if mm is not None and e.get('tmRaw') is not None and e.get('tm') is not None:
                    mm -= e['tmRaw'] - e['tm']
            else:
                mm = r.get('m')
        mv = model_moved(e, None, mm) if mm is not None else None
        if mv is None:
            ch['noSnap'] += 1
            continue
        if mv and not e.get('pass'):
            ch['passed'] += 1
            e['pass'] = True
        elif not mv and e.get('pass'):
            ch['unpassed'] += 1
            e.pop('pass', None)
    after = book_stats(log)
    if write:
        with open(fn, 'w') as f:
            json.dump(d, f, indent=1, allow_nan=False)
    return before, after, ch


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == '--repass':
        # python3 scripts/games_picks.py --repass [--write] [sports]: then the next build rewrites each file's record
        for sp in [x for x in a[1:] if x in SPORTS] or SPORTS:
            print(sp, *repass(sp, '--write' in a))
    elif a and a[0] == '--fit':
        fit()
    elif a and a[0] == '--rules':
        fit_rules()
    elif a and a[0] in SPORTS:
        live(a[0])
    else:
        print(__doc__)
