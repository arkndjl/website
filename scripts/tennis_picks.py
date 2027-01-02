#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Tennis picks on the Predictions page. The same pick rule as every other sport (scripts/games_picks.py, pick-rules):
the model's side when it sits X+ off the market, X set on the tuning season by closing line value, on only where the
picks beat the close held out.

    python3 scripts/tennis_picks.py --fit    # needs the tennis history (scripts/tennis_data.py): data/tennis_picks_fit.json
    python3 scripts/tennis_picks.py          # live: data/tennis.json's model chances at Novig's current moneylines ->
                                             # data/games_picks_tennis.json (same shape as games_picks_<sport>.json)

The backtest. The weekly feed (scripts/tennis_data.py, 2025+) carries each tour-level main-draw match's no-vig OPEN and
CLOSE. A pick is the model's side at the open when model minus open is X+ points of chance and the side is no longer
than -300/+300; it is judged by the close (CLV-implied return: the close's chance x the decimal price at the open plus
COST, Novig's half spread, minus 1) and by results. Tune 2025, held out 2026. The model adds nothing to the close (its
logistic weight beside the close is ~0, data/tennis_fit.json), but it does say where the open is going: the open-to-close
move runs k logits per logit of model-minus-open (tuning k), which is the edge the rule bets.

Live, the price is Novig's ask when the picks run (every odds snapshot), which sits somewhere between the open and the
close, so the backtest's close value is an upper bound: the calibrated chance moves only LEAK x k of the way from Novig's
no-vig chance toward the model's. Stakes are Dengler Units, 1x Kelly on that calibrated chance at the ask, capped at CAP
until live picks grade (a new market, like the NBA holds in scripts/units.py). Picks are graded from tennis.json's results
and judged at Novig's last pregame price in the archive (scripts/data/odds_novig/tennis-*.jsonl, scripts/novig.py).
"""
import datetime
import glob
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from tennis_data import is_qual  # noqa: E402

FIT = os.path.join(ROOT, 'data', 'tennis_picks_fit.json')
OUT = os.path.join(ROOT, 'data', 'games_picks_tennis.json')
TEN = os.path.join(ROOT, 'data', 'tennis.json')
ARCH = os.path.join(HERE, 'data', 'odds_novig')
TOUR_LV = ('G', 'M', 'A', 'F', 'O')
COST = 0.0075            # half of Novig's median tennis moneyline spread (1.5%, Oct 27 2026)
MLCAP = 0.25             # the side's chance at the price: -300 to +300, as every sport's moneyline picks
GAPMAX = 0.35            # a gap past this is a bad line (a withdrawal, a wrong player), not a pick
XS = (0.04, 0.06, 0.08, 0.10, 0.12, 0.15, 0.18)
LEAK = 0.5               # the share of the open-to-close edge still there at the live price
# Paper only: live picks flagged Oct 27-Nov 5 lost to the close (-1.7%, t -4.2, n 76; only .09 of the
# open-to-close move was left at Novig's price vs the .5 assumed). Picks keep being logged and graded (paper book) but
# leave the picks board, night cap and Novig paper exchange until the picks flagged since PAPER_FROM beat the close.
PAPER_FROM = '2026-11-05T15:00:00Z'
PAPER_BACK = (30, 1.65)  # back live at n graded since PAPER_FROM, clvRet > 0 at t this or more
CAP = 2.0                # DU a pick, held until live picks grade
# Polymarket (global) as a venue (Noah, Nov 19 2026; scripts/polymarket_global.py). Its own rule, as tested on the
# venue's price history (scripts/research/sweep_nov19/tennis-cs2/t1_pm.py, T1b): tour-level main draws, flagged 6 to 24
# hours before the start at the market's mid e, the model's side when model - e >= PMG_X and .25 <= e <= .75. Tune Oct
# 2025-Apr 2026 (164 picks, CLV +4.15 points after the fee and half spread, t 3.49), held May-Nov 10 2026 (404 picks,
# CLV +2.18, t 4.48, realised +8.3%, t 1.28). The price is the ask plus the fee; the calibrated chance moves PMG_K of
# the way from e toward the model (the held slope of the move to the price an hour before the start). A pick here is
# on the board whatever the Novig rule's paper switch says (bk 'pmg'), and is judged at the venue's price an hour before
# the start.
PMG_X, PMG_K, PMG_E, PMG_H, PMG_SPREAD = 0.04, 0.559, (0.25, 0.75), (6, 24), 0.04
TUNE, HELD = 2025, 2026
OOF_TUNE = os.environ.get('TENNIS_OOF_TUNE', '1') == '1'
CM_LAG = int(os.environ.get('TENNIS_CM_LAG', 7))  # tennis_model.CM_LAG   # market memory sees closes from events started 7+ days earlier, as live
                                                  # (the weekly feed; this week's ESPN rows carry no prices). Nov 4 2026


def sig(z):
    return 1 / (1 + math.exp(-z))


def lg(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def dec(o):
    o = float(o)
    return 1 + (o / 100 if o > 0 else 100 / -o)


def american(p):
    p = min(max(float(p), .01), .99)
    return round(-100 * p / (1 - p)) if p >= .5 else round(100 * (1 - p) / p)


def tstat(xs):
    n = len(xs)
    if n < 2:
        return None
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return round(m / (sd / math.sqrt(n)), 2) if sd else None


# ---------------------------------------------------------------- backtest

def bets(D, x):
    """D rows (model, open, close, won by the first side) -> [(clv return, result return, gap)] for gaps X+"""
    out = []
    for pm, po, pc, y in D:
        e = pm - po
        if abs(e) < x or abs(e) > GAPMAX:
            continue
        so, sc, won = (po, pc, y) if e > 0 else (1 - po, 1 - pc, 1 - y)
        if not MLCAP <= so <= 1 - MLCAP:
            continue
        ask = so + COST
        out.append((sc / ask - 1, won / ask - 1, abs(e)))
    return out


def block(b):
    c = [x[0] for x in b]
    r = [x[1] for x in b]
    return {'n': len(b), 'clvRet': round(sum(c) / len(c), 4) if c else None, 'clvT': tstat(c),
            'roi': round(sum(r) / len(r), 4) if r else None, 'roiT': tstat(r),
            'w': sum(1 for x in r if x > 0), 'l': sum(1 for x in r if x <= 0)}


def growth(D, x, k):
    """log growth at the close of the picks X+ at the live stakes (1x Kelly on the open's no-vig chance moved LEAK x k
    toward the model, at the open's ask, capped at CAP)"""
    g = 0.0
    for pm, po, pc, y in D:
        e = pm - po
        if abs(e) < x or abs(e) > GAPMAX:
            continue
        so, sc, sm = (po, pc, pm) if e > 0 else (1 - po, 1 - pc, 1 - pm)
        if not MLCAP <= so <= 1 - MLCAP:
            continue
        ask = so + COST
        b = 1 / ask - 1
        cal = sig(lg(so) + LEAK * k * (lg(sm) - lg(so)))
        ev = cal * (b + 1) - 1
        if ev <= 0:
            continue
        f = min(CAP / 100, ev / b)
        g += sc * math.log(1 + f * b) + (1 - sc) * math.log(1 - f)
    return g


def fit():
    import tennis_model as M
    import tennis_data as T
    rows, _, _ = T.load()
    rows = M.until_rows(rows)                              # --until YYYYMMDD: the fit's data cut
    P = dict(M.DEFAULT, **json.load(open(M.FIT))['params'])
    # walk-forward model chances (each season's blend weights from the M.WIN seasons before it), so 2025 and 2026 are
    # both out of sample for the model; then the matches with an open and a close
    _, rec = M.run(rows, P, score=lambda r: M.scored(r, TUNE - M.WIN, 2100), cm_lag=CM_LAG)
    pw = M.wf_probs(rec, P)
    # the tuning season's chances out of fold within it (Nov 4 2026): its walk-forward weights come from 2022-24, which
    # hold no closes, so the market-memory term would be 0 there while the live model carries it, and k (the open-to-
    # close move per logit of model minus open) would be measured on a different model. Each quarter of TUNE takes
    # weights fit on the WIN seasons before it plus TUNE's other quarters, so CM is in, as live
    if OOF_TUNE:
        base = M.window(rec, TUNE * 10000)
        q = lambda x: (x[0][0] // 100 % 100 - 1) // 3
        idx = [j for j, x in enumerate(rec) if x[0][0] // 10000 == TUNE]
        for f in range(4):
            W = dict(P, **M.fit_blend(base + [rec[j] for j in idx if q(rec[j]) != f], M.ALL))
            for j in idx:
                if q(rec[j]) == f:
                    pw[j] = M.blend_p(W, rec[j])
    D = {}
    i = 0
    for x, pm in zip(rec, pw):
        r = x[0]
        if not (r[0] // 10000 >= TUNE and r[14] and r[15] and 0 < r[14] < 1 and 0 < r[15] < 1):
            continue
        po, pc = r[15], r[14]                             # the winner's side
        if i % 2:                                         # half the rows from the loser's side, so 'won' is not always 1
            pm, po, pc, y = 1 - pm, 1 - po, 1 - pc, 0
        else:
            y = 1
        i += 1
        D.setdefault(r[0] // 10000, []).append((pm, po, pc, y))
    tune, held = D.get(TUNE, []), [d for y, v in D.items() if y >= HELD for d in v]
    # k: logits of open-to-close move per logit of model minus open, tuning season
    X = [lg(d[0]) - lg(d[1]) for d in tune]
    Y = [lg(d[2]) - lg(d[1]) for d in tune]
    kt = sum(a * b for a, b in zip(X, Y)) / sum(a * a for a in X)
    Xh = [lg(d[0]) - lg(d[1]) for d in held]
    kh = sum(a * (lg(d[2]) - lg(d[1])) for a, d in zip(Xh, held)) / sum(a * a for a in Xh)
    # k for the live stakes (Nov 4 2026): pooled over every season whose model carries the market memory as live does
    # (TUNE out of fold, the held seasons walk forward), so it is the live model's move, not the 2025 model's alone
    # (2025 .341, 2026 .163). Held-out scores (clvRet, roi, on) don't use k; X's growth ranking on TUNE does
    k = (sum(a * b for a, b in zip(X, Y)) + sum(a * (lg(d[2]) - lg(d[1])) for a, d in zip(Xh, held))) / \
        (sum(a * a for a in X) + sum(a * a for a in Xh))
    grid = [{'x': x, **block(bets(tune, x)), 'growth': round(growth(tune, x, k) * 100, 2)} for x in XS]
    # X (Oct 27 2026): the cut with the most Kelly growth at the close on the tuning season, at the live stakes (1x Kelly
    # on the LEAK-calibrated chance at the ask), not the best average pick: on 2026 held out X 4 grew 80.6% at the close
    # (realized 124%) against X 15's 38.8% (10.6%), and still led (8.8% vs 5.2%) if the live edge is half the backtest's;
    # the Kelly stake itself drops the picks with no calibrated edge at the ask
    ok = [g for g in grid if g['n'] >= 40 and g['clvRet'] > 0 and (g['clvT'] or 0) >= 1]
    x = max(ok, key=lambda g: (g['growth'], -g['x']))['x'] if ok else None
    h = block(bets(held, x)) if x else None
    on = bool(h and h['n'] >= 30 and h['clvRet'] > 0 and (h['clvT'] or 0) >= 1.65)
    out = {'fit_at': datetime.date.today().isoformat(), 'tune': [TUNE], 'held': sorted(y for y in D if y >= HELD),
           'nTune': len(tune), 'nHeld': len(held), 'cost': COST, 'mlCap': MLCAP, 'gapMax': GAPMAX,
           'k': round(k, 3), 'kTune': round(kt, 3), 'kHeld': round(kh, 3), 'leak': LEAK, 'cap': CAP, 'x': x, 'on': on, 'tuneAtX': next((g for g in grid if g['x'] == x), None),
           'heldAtX': h, 'grid': grid, 'heldGrid': [{'x': g, **block(bets(held, g))} for g in XS],
           'note': 'tour-level main draws, bet at the feed\'s no-vig open plus Novig\'s half spread, judged by its no-vig close; '
                   'the live price comes later than the open, so the close value is an upper bound'}
    json.dump(out, open(FIT, 'w'), indent=1)
    print(json.dumps({k_: v for k_, v in out.items() if k_ not in ('grid', 'heldGrid')}, indent=1))


# ---------------------------------------------------------------- live

def short(n):
    return n.split(' ')[-1] if n else n


def closes():
    """{novig event id: last archived (t, start, no-vig chance of the side after '@')} before each start"""
    out = {}
    for fn in sorted(glob.glob(os.path.join(ARCH, 'tennis-*.jsonl'))):
        for line in open(fn):
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get('p') is None or r['t'] >= r['k']:
                continue
            out[r['nid']] = r
    return out


def espn_results(log, now):
    """ESPN's finished singles for open picks tennis.json's results miss (it keeps 48, and only matches the model
    priced before the start), by the pick's tour and UTC day: {id: result in tennis.json's shape}"""
    import urllib.request
    import tennis_data as TD
    import names
    out, days, who = {}, {}, {}
    for e in log:
        who[str(e['id'])] = e.get('awayN')
        if e.get('res') is None and e.get('tour') in ('atp', 'wta') and e['kick'] <= (now - datetime.timedelta(hours=3)).strftime('%Y-%m-%dT%H:%M:%SZ'):
            days.setdefault((e['tour'], e['kick'][:10].replace('-', '')), set()).add(str(e['id']))
    for (lg_, day), ids in days.items():
        try:
            req = urllib.request.Request(f'{TD.ESPN}{lg_}/scoreboard?dates={day}', headers={'User-Agent': 'Mozilla/5.0 (arkndjl.net arkboard)'})
            sb = json.load(urllib.request.urlopen(req, timeout=30))
        except Exception as ex:  # noqa: BLE001
            print(f'tennis {lg_} {day}: ESPN results failed ({ex})')
            continue
        for c in TD.espn_comps(sb, lg_):
            if c['id'] in ids and c['done']:
                a, b = c['players']
                if not names.same(who.get(c['id']) or '', a[1]):
                    if not names.same(who.get(c['id']) or '', b[1]):
                        continue
                    a, b = b, a                      # 'away' is the pick's first player, whatever ESPN's order now
                out[c['id']] = {'id': c['id'], 'detail': c.get('detail', ''), 'a': {'won': a[4]}, 'b': {'won': b[4]},
                                'sc': ' '.join(f'{x}-{y}' for x, y in zip(a[5], b[5]))}
    return out


def stake(pc, o):
    """DU: 1x Kelly on the calibrated chance pc at American price o, quarter units, 0.25 to CAP"""
    b = dec(o) - 1
    ev = pc * (b + 1) - 1
    if ev <= 0:
        return 0.0, ev
    import picks_oos                           # x the book's live realization (Nov 13 2026)
    return min(CAP, picks_oos.scaled(max(0.25, round(ev / b * 100 * 4) / 4), 'tennis')), ev


def global_pick(g, pmg, now):
    """the Polymarket (global) rule on one tennis.json match -> the pick's price fields, or None"""
    import names
    if not (g.get('lv') in TOUR_LV and not is_qual(g.get('rd', ''))):
        return None
    a, b = g['a']['n'], g['b']['n']
    row = fl = None
    for r in pmg:
        if r['lg'] != g['tour'].upper():
            continue
        if names.same(a, r['a']) and names.same(b, r['b']):
            row, fl = r, False
        elif names.same(a, r['b']) and names.same(b, r['a']):
            row, fl = r, True
        if row:
            break
    if not row or row['ask'] - row['bid'] > PMG_SPREAD:
        return None
    start = datetime.datetime.strptime(row['start'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc)
    tip = datetime.datetime.strptime(g['tip'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc)
    hrs = (start - now).total_seconds() / 3600
    if abs((start - tip).total_seconds()) > 12 * 3600 or not PMG_H[0] <= hrs <= PMG_H[1]:
        return None
    import polymarket_global as PG
    # first player's (a's) chance: the model, and the venue's mid, bid and ask
    pm = float(g['p'])
    bid, ask = (1 - row['ask'], 1 - row['bid']) if fl else (row['bid'], row['ask'])
    mid = (bid + ask) / 2
    side = 'away' if pm > mid else 'home'                  # away = the first player (a)
    q, e, buy = (pm, mid, ask) if side == 'away' else (1 - pm, 1 - mid, 1 - bid)
    if q - e < PMG_X or not PMG_E[0] <= e <= PMG_E[1]:
        return None
    tok = row['tok'][(1 if fl else 0) if side == 'away' else (0 if fl else 1)]
    return {'side': side, 'price': american(PG.cost(buy)), 'edge': round((q - e) * 100, 1), 'm': round(q, 4), 'mkt': round(e, 4),
            'p': round(sig(lg(e) + PMG_K * (lg(q) - lg(e))), 4), 'bk': 'pmg', 'tok': tok, 'pmgStart': row['start']}


def live():
    import novig
    import polymarket
    F = json.load(open(FIT))
    X, k = F['x'], F['k'] * LEAK
    on = F['on'] and X
    T = json.load(open(TEN))
    try:
        nvg = polymarket.h2h_book('tennis')       # Polymarket US after its fee, Novig where it has no match (Nov 15 2026)
    except Exception as ex:  # noqa: BLE001
        print('tennis prices failed:', ex)
        nvg = []
    now = datetime.datetime.now(datetime.timezone.utc)
    stamp = now.strftime('%Y-%m-%dT%H:%M:%SZ')
    try:
        old = json.load(open(OUT))
    except (OSError, ValueError):
        old = {}
    log = {str(e['id']): e for e in old.get('log', [])}
    pv0 = [e['clvRet'] for e in log.values() if e.get('clvRet') is not None and not e.get('pass') and e.get('flagged', '') >= PAPER_FROM and e.get('bk') != 'pmg']
    paper0 = not (len(pv0) >= PAPER_BACK[0] and sum(pv0) > 0 and (tstat(pv0) or 0) >= PAPER_BACK[1])
    games, board = {}, []
    try:
        import polymarket_global
        pmg = polymarket_global.h2h()
    except Exception as ex:  # noqa: BLE001
        print('polymarket global failed:', ex)
        pmg = []
    n_pmg = 0
    for g in T.get('matches', []):
        if g.get('state') != 'pre' or g['tip'] <= stamp:
            continue
        a, b = g['a'], g['b']
        # Polymarket (global): its own rule (PMG_*), first in line; a match it does not flag falls through to the rest
        held = log.get(str(g['id']))
        if held is not None and held.get('bk') == 'pmg':   # already flagged at Polymarket (global): it stands as flagged
            held['kick'] = g['tip']
            games[str(g['id'])] = {'mk': 'ml', 'side': held['side'], 'line': None, 'price': held['price'], 'edge': held['edge'], 'ev': held['ev'],
                                   'units': held['units'], 'home': held['home'], 'away': held['away'], 'state': 'pick', 'bk': 'pmg'}
            continue
        gp = global_pick(g, pmg, now) if pmg and held is None else None
        if gp:
            n_pmg += 1
            u, ev = stake(gp['p'], gp['price'])
            if u > 0:
                log[str(g['id'])] = {'id': g['id'], 'nid': None, 'fl': False, 'sport': 'tennis', 'tour': g['tour'], 'ev_': g['ev'],
                                     'kick': g['tip'], 'home': short(b['n']), 'away': short(a['n']), 'homeN': b['n'], 'awayN': a['n'],
                                     'mk': 'ml', 'line': None, 'x': round(PMG_X * 100), **gp, 'ev': round(ev, 4), 'pDU': gp['p'], 'evDU': round(ev, 4),
                                     'units': u, 'flagged': stamp}
                games[str(g['id'])] = {'mk': 'ml', 'side': gp['side'], 'line': None, 'price': gp['price'], 'edge': gp['edge'], 'ev': round(ev, 4),
                                       'units': u, 'home': short(b['n']), 'away': short(a['n']), 'state': 'pick', 'bk': 'pmg'}
                continue
        nv = novig.h2h_price(nvg, a['n'], b['n'], lg=g['tour'].upper()) if nvg else None
        if not nv:
            continue
        ng, fl = novig.h2h_find(nvg, a['n'], b['n'], lg=g['tour'].upper())
        pm, pn = float(g['p']), nv['p']                   # first player's chance: model, Novig no-vig
        e = pm - pn
        side = 'away' if e > 0 else 'home'                 # away = the first player (a), home = the second (b)
        sm, sn = (pm, pn) if e > 0 else (1 - pm, 1 - pn)
        o = nv['o'][0] if e > 0 else nv['o'][1]
        pc = sig(lg(sn) + k * (lg(sm) - lg(sn)))
        u, ev = stake(pc, o)
        row = {'id': g['id'], 'nid': ng['nid'] if ng else None, 'fl': fl, 'sport': 'tennis', 'tour': g['tour'], 'ev_': g['ev'],
               'kick': g['tip'], 'home': short(b['n']), 'away': short(a['n']), 'homeN': b['n'], 'awayN': a['n'],
               'mk': 'ml', 'side': side, 'line': None, 'price': o, 'edge': round(abs(e) * 100, 1), 'x': round(X * 100) if X else None,
               'm': round(sm, 4), 'mkt': round(sn, 4), 'p': round(pc, 4), 'ev': round(ev, 4), 'pDU': round(pc, 4), 'evDU': round(ev, 4)}
        tour_lv = g.get('lv') in TOUR_LV and not is_qual(g.get('rd', ''))
        long_ = not MLCAP <= sn + COST <= 1 - MLCAP
        why = None
        if not on:
            why = 'tennis rule off'
        elif not tour_lv:
            why = 'not a tour-level main draw (untested)'
        elif abs(e) > GAPMAX:
            why = f'gap past {round(GAPMAX * 100)} (bad line)'
        elif long_:
            why = 'price past -300/+300'
        elif abs(e) < X:
            why = f'edge under {round(X * 100)}'
        elif u <= 0:
            why = 'no value at the ask'
        state = 'pick' if why is None else ('off' if not on else 'under')
        games[str(g['id'])] = {'mk': 'ml', 'side': side, 'line': None, 'price': o, 'edge': row['edge'], 'ev': row['ev'],
                               'units': u if state == 'pick' else 0.0, 'home': row['home'], 'away': row['away'], 'state': state}
        prev = log.get(str(g['id']))
        if prev is not None and prev.get('res') is None:
            prev['kick'] = g['tip']                        # ESPN moves order-of-play times as the draw fills
            # pass only when the model moved: the model's chance for the pick's side no longer
            # clears X over the market chance it was flagged at; a market move alone never passes it
            if X and prev.get('mkt') is not None:
                if (pm if prev['side'] == 'away' else 1 - pm) - prev['mkt'] < X:
                    prev['pass'] = True
                else:
                    prev.pop('pass', None)
        if state == 'pick':
            if prev is None:
                log[str(g['id'])] = {**row, 'units': u, 'flagged': stamp, **({'paper': True} if paper0 else {})}
            else:
                prev['now'] = {'mk': 'ml', 'side': side, 'line': None, 'price': o, 'units': u} if side == prev['side'] else None
        else:
            if prev is not None and prev.get('res') is None:
                prev['now'] = None
            elif tour_lv and on and abs(e) >= X / 2:
                board.append({**row, 'why': why})
    # grade from tennis.json's results, judge at Novig's last pregame price
    res = {str(r['id']): r for r in T.get('results', [])}
    res.update({k: v for k, v in espn_results([e for e in log.values() if str(e['id']) not in res], now).items() if k not in res})
    cl = closes()
    for e in log.values():
        if e.get('res') is not None:
            continue
        r = res.get(str(e['id']))
        if r:
            det = (r.get('detail') or '').lower()
            aw, hw = r['a'].get('won'), r['b'].get('won')
            if 'ret' in det or 'w/o' in det or 'walkover' in det or 'def' in det or aw == hw:
                e['res'], e['profit'] = 'void', 0.0
            else:
                won = aw if e['side'] == 'away' else hw
                e['res'] = 'w' if won else 'l'
                e['profit'] = round(dec(e['price']) - 1, 4) if won else -1.0
            e['score'] = r.get('sc')
        if e.get('bk') == 'pmg':
            # judged at the venue's price an hour before the start (one request a pick, once)
            if e.get('close') is None and e['kick'] <= stamp and not e.get('noClose'):
                import polymarket_global as PG
                try:
                    pcl = PG.close(e['tok'], e.get('pmgStart') or e['kick'])
                except Exception as ex:  # noqa: BLE001  (asked again next run)
                    print(f'::error::tennis close not read: {ex}')
                    continue
                if pcl is None:
                    e['noClose'] = True
                else:
                    e['close'] = round(pcl, 4)
                    e['clvRet'] = round(pcl * dec(e['price']) - 1, 4)
                    e['clv'] = round((pcl - e['mkt']) * 100, 1)
                    e['beat'] = 1 if pcl > e['mkt'] + .005 else (-1 if pcl < e['mkt'] - .005 else 0)
            continue
        c = cl.get(e.get('nid'))
        if c and e.get('close') is None and e['kick'] <= stamp:
            pb = 1 - c['p'] if e.get('fl') else c['p']      # the archive's p is Novig's second side; fl: a is that side
            pcl = 1 - pb if e['side'] == 'away' else pb
            e['close'] = round(pcl, 4)
            e['clvRet'] = round(pcl * dec(e['price']) - 1, 4)
            e['clv'] = round((pcl - e['mkt']) * 100, 1)
            e['beat'] = 1 if pcl > e['mkt'] + .005 else (-1 if pcl < e['mkt'] - .005 else 0)
    L = sorted(log.values(), key=lambda e: e['kick'])
    done = [e for e in L if e.get('res') in ('w', 'l') and not e.get('pass')]
    rec = {'n': len(done)}
    if done:
        pr = [e['profit'] for e in done]
        risked = sum(e['units'] for e in done)
        su = sum(e['units'] * e['profit'] for e in done)
        # per ET night, as games_picks.py and the paper book compound: a night's bets all stand on its opening bankroll
        import night_cap
        bank, nights = 1.0, {}
        for e in done:
            nights.setdefault(night_cap.night(e['kick']), []).append(e)
        for n in sorted(nights):
            bank *= 1 + sum(e['units'] / 100 * e['profit'] for e in nights[n])
        rec = {'n': len(done), 'w': sum(1 for x in pr if x > 0), 'l': sum(1 for x in pr if x < 0), 'units': round(sum(pr), 1),
               'roi': round(sum(pr) / len(pr), 3), 't': tstat(pr),
               'sized': {'units': round(su, 1), 'risked': round(risked, 1), 'roi': round(su / risked, 3) if risked else None, 'bank': round(bank, 4)}}
    cv = [e['clvRet'] for e in L if e.get('clvRet') is not None and not e.get('pass')]
    rec.update({'clvN': len(cv), 'clvRet': round(sum(cv) / len(cv), 4) if cv else None, 'clvT': tstat(cv)})
    cut = (now - datetime.timedelta(hours=4)).strftime('%Y-%m-%dT%H:%M:%SZ')
    picks = [e for e in L if e.get('res') is None and e['kick'] > cut]
    pv = [e['clvRet'] for e in L if e.get('clvRet') is not None and not e.get('pass') and e.get('flagged', '') >= PAPER_FROM and e.get('bk') != 'pmg']
    paper = not (len(pv) >= PAPER_BACK[0] and sum(pv) > 0 and (tstat(pv) or 0) >= PAPER_BACK[1])
    rec['paperSince'] = {'n': len(pv), 'clvRet': round(sum(pv) / len(pv), 4) if pv else None, 'clvT': tstat(pv)}
    paper_picks = []
    if paper:
        # the paper switch is the Novig rule's: Polymarket (global) picks stay on the board
        paper_picks, picks = [e for e in picks if e.get('bk') != 'pmg'], [e for e in picks if e.get('bk') == 'pmg']
        for e in paper_picks:
            e['paper'] = True                              # open picks already flagged drop off the night cap too
        for gm in games.values():
            if gm['state'] == 'pick' and gm.get('bk') != 'pmg':
                gm['state'], gm['units'] = 'paper', 0.0
    recent = [e for e in L if e.get('res') is not None][-12:]
    out = {'sport': 'tennis', 'name': 'Tennis', 'asof': stamp, 'rule': {'on': bool(on), 'x': F['x'], 'k': F['k'], 'leak': LEAK, 'cap': CAP,
           'held': F.get('heldAtX')}, 'paper': paper, 'picks': picks, 'paperPicks': paper_picks, 'withdrawn': [], 'board': sorted(board, key=lambda r: -r['edge'])[:12],
           'games': games, 'record': rec, 'recent': recent, 'log': L[-400:]}
    with open(OUT, 'w') as f:
        json.dump(out, f, separators=(',', ':'), allow_nan=False)
    import night_cap      # the nightly exposure cap over every sport's picks (40% a night)
    night_cap.apply(['tennis'])
    print(f"tennis picks: {len(picks)} open, {len(paper_picks)} paper, {n_pmg} flagged at Polymarket (global) of {len(pmg)} listed, {len(games)} priced, rule {'on X ' + str(X) if on else 'off'}, record {rec}")


if __name__ == '__main__':
    fit() if '--fit' in sys.argv else live()
