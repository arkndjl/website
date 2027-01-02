#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""2027 NBA mock drafts for the College Basketball ARKBOARD: predictive, blended and conviction, as for college football.

    python3 scripts/cbb_mock.py [--offline]     # full run: backtests, fits, writes data/cbb_mock.json + scripts/data/cbb_mock_fit.json
    python3 scripts/cbb_mock.py --daily         # the daily job (cbb-board.yml): re-drafts from today's board with the
                                                # committed fit, boards and careers (scripts/data/cbb_mock_fit.json, scripts/data/cbb_boards/)

Inputs
  order      Tankathon's full 2027 draft order (current standings, owed picks applied): .cache/cbb/tankathon_full_draft.html
  boards     the 2027 big boards in /mnt/project-files/cbb/boards (or $CBB_BOARDS): Tankathon, CBS, Bleacher Report,
             ESPN (Woo), FanSided, SI, No Ceilings v1. Consensus = .5 x median board rank + .5 x mean, a player missing
             from a board sits at 1.5 x that board's depth.
  our board  static/data/cbb-all.json (fetch_cbb.py) for FV, xARKPM, recruiting and last season, plus the internationals
             (static/data/cbb-intl.json, cbb_intl.py: FV and age, no college BPM); past boards in
             static/data/cbb-past.json (cbb_fit.py); careers in .cache/cbb/careers.json (cbb_link.py).

Mocks
  predictive  where they will go: score = w ln(consensus rank) + (1 - w) ln(our board rank), w backtested on
              the first No Ceilings board of each draft year (Nov-Dec, 2022-2026, our forward boards) against the
              June slot, picked by leave-one-draft-out on mean |ln slot error| (undrafted = 75).
  conviction  what teams should do: expected peak ARKPM (NBA, best three seasons of .5 BPM + .5 DPM) given the
              consensus slot and what the market underprices beyond it (cbb/backtest: steals, A/TO, BPM; pedigree
              overpaid), ridge-free OLS on drafted college players 2009-2023, outcome centred within each draft,
              each term kept only if it lowers leave-one-draft-out RMSE. Careers still running (2017-23 drafts) carry
              the career peak their seasons so far and age predict (scripts/cbb_conv_backtest.py); t-stats clustered by draft.
  blended     each player at the geometric mean of his predictive and conviction slots.
Reach / value: predictive and conviction grade each other, both grade the blended mock; reach when the grader's slot
is 2.5x+ and 16+ later (undrafted = 75), value the mirror. Site table only.
"""
import csv, json, math, os, re, sys, time
from collections import Counter, defaultdict
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cbb_data as D
import names as N
import cbb_boards as CB

BOARDS_DIR = os.environ.get('CBB_BOARDS', '/mnt/project-files/cbb/boards')
LIVE = ['tankathon_2027', 'cbs_2027', 'espn_woo_2027', 'fansided_2027', 'si_2027']
DRAFT = 2027
UND = 75          # slot of an undrafted player, for errors and grades
GRADE_RATIO, GRADE_SPOTS = 2.5, 16
NB = 7            # boards in today's consensus (live_pool)
OUT = os.path.join(D.ROOT, 'data', 'cbb_mock.json')
FIT = os.path.join(D.ROOT, 'scripts', 'data', 'cbb_mock_fit.json')         # what the daily run needs that only a full run can build
LIVE_DIR = os.path.join(D.ROOT, 'scripts', 'data', 'cbb_boards')            # the current boards, committed (the daily job has no /mnt)
SEASON_KEYS = ('year', 'team', 'bpm', 'min_per', 'gp', 'stl', 'ast_tov', 'dbpm')
TK = 'https://www.tankathon.com/full_draft'
LOGO = '/img/nba/{}.png'   # ESPN's logos, served from the site so the GFX can draw them (all 30 teams)


def read_csv(name, base=None):
    p = os.path.join(base or BOARDS_DIR, name if name.endswith('.csv') else name + '.csv')
    with open(p, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def key(n): return D.norm(n)


# ---------------------------------------------------------------- draft order
def draft_order(offline):
    p = os.path.join(D.CACHE, 'tankathon_full_draft.html')
    if not offline or not os.path.exists(p):
        import subprocess
        os.makedirs(D.CACHE, exist_ok=True)
        subprocess.run(['curl', '-sL', '-m', '60', '-A', 'Mozilla/5.0', TK, '-o', p + '.tmp'], check=False)
        if os.path.exists(p + '.tmp') and os.path.getsize(p + '.tmp') > 20000: os.replace(p + '.tmp', p)
    if not os.path.exists(p):   # Tankathon down: the order the last run used
        prev = json.load(open(FIT))
        return prev['order'], prev['orderAsof']
    s = open(p, encoding='utf-8').read()
    picks = []
    for r in re.findall(r'<td class="pick-number">.*?</tr>', s, re.S):
        n = int(re.search(r'pick-num">(\d+)', r).group(1))
        ab, short, full = re.search(r'team-link.*?nba/([a-z]+)\.svg.*?class="mobile">([^<]+)<.*?class="desktop">([^<]+)<', r, re.S).groups()
        via = re.search(r'class="trade">.*?<span class="desktop">([^<]+)<', r, re.S)
        picks.append({'pick': n, 'round': 1 if n <= 30 else 2, 'abbr': ab.upper(), 'team': ab.upper() if len(short) > 4 else short,
                      'teamName': full, 'teamLogo': LOGO.format(ab), 'via': via.group(1) if via else None})
    picks.sort(key=lambda x: x['pick'])
    asof = time.strftime('%Y-%m-%d', time.gmtime(os.path.getmtime(p)))
    return picks, asof


# ---------------------------------------------------------------- consensus
def wmedian(x, w):
    o = np.argsort(x, kind='stable'); x, w = np.asarray(x, float)[o], np.asarray(w, float)[o]
    return float(x[np.searchsorted(np.cumsum(w) / w.sum(), 0.5)])


def consensus(boards, weights=None):
    """boards: list of lists of (name, school, pos, rank); weights: one per board (the recency weight,
    cbb_boards.live_boards), None = equal. Returns {key: dict(name, school, pos, cons score, ranks)}."""
    ppl = {}
    for b, rows in enumerate(boards):
        for name, school, pos, rk in rows:
            k = key(name)
            # the same player under another spelling (Cam / Cameron, Neo / Neoklis, N. Carolina / North Carolina):
            # names that fit (scripts/names.py) at the same school, and only when one player already in fits
            if k not in ppl:
                alt = [q for q, v in ppl.items() if N.strength(name, v['name']) >= 1 and N.same_team(school, v['school'])]
                if len(alt) == 1: k = alt[0]
            p = ppl.setdefault(k, {'name': name, 'school': school, 'pos': pos, 'ranks': {}})
            p['ranks'].setdefault(b, rk)
            if not p['pos'] and pos: p['pos'] = pos
    depth = [max(r[3] for r in rows) for rows in boards]
    for p in ppl.values():
        rr = [p['ranks'].get(b, 1.5 * depth[b]) for b in range(len(boards))]
        if weights is None: p['score'] = 0.5 * float(np.median(rr)) + 0.5 * float(np.mean(rr))
        else: p['score'] = 0.5 * wmedian(rr, weights) + 0.5 * float(np.average(rr, weights=weights))
        p['nboards'] = len(p['ranks'])
    order = sorted(ppl, key=lambda k: (ppl[k]['score'], -ppl[k]['nboards']))
    for i, k in enumerate(order, 1): ppl[k]['cons'] = i
    return ppl


# ---------------------------------------------------------------- matching to our boards
def G(r):
    """a board row's grade: the scale the conviction fit and the entrant rule work on (fvg since the headline FV
    became the mean outcome, Oct 21 2026; fvx before)"""
    return r['fvg'] if r.get('fvg') is not None else r['fvx']


def match(name, school, index):
    """index: build_index(rows), rows carry 'school'. The shared matcher (scripts/names.py): exact name at the school,
    a name that fits at the school (Cam / Cameron), then the exact name alone when only one player has it. Two players
    sharing a name need the school to pick one."""
    return index.find(name, school)[0]


def build_index(rows):
    return N.Matcher(rows, name='name', team='school', pos=None, sport='basketball')


def past_boards():
    d = json.load(open(os.path.join(D.ROOT, 'static', 'data', 'cbb-past.json')))
    c = d['cols']
    by = defaultdict(list)
    for r in d['rows']:
        x = dict(zip(c, r)); x['school'] = x['team']
        by[x['season']].append(x)
    return by


def espn_slots():
    """(draft year, norm name) -> slot, every drafted player ESPN lists (college and international)."""
    out = {}
    for r in read_csv('espn_picks'):
        if r['slot_pick']: out[(int(r['draft_year']), key(r['name']))] = int(r['slot_pick'])
    return out


# ---------------------------------------------------------------- predictive: backtest the model weight
def pred_order(pool, w):
    """pool: list of dicts with cons (rank) and mrank (our board rank among pool college players, or None)."""
    s = [(w * math.log(p['cons']) + (1 - w) * math.log(p['mrank'] or p['cons']), p['cons']) for p in pool]
    order = sorted(range(len(pool)), key=lambda i: s[i])
    slot = [0] * len(pool)
    for j, i in enumerate(order, 1): slot[i] = j
    return slot


def slot_err(pool, slot):
    e = [abs(math.log(min(s, UND)) - math.log(p['actual'])) for p, s in zip(pool, slot)]
    return float(np.mean(e))


def backtest_pred(past, slots):
    nc = defaultdict(lambda: defaultdict(list))
    for r in read_csv('noceilings'): nc[int(r['draft_year'])][r['board_date']].append(r)
    years, pools = [], {}
    for y in range(2022, 2027):
        first = min(nc[y])
        rows = [(r['name'], r['school'], r['pos'], int(r['rank'])) for r in nc[y][first]]
        pools[y] = make_pool([rows], past.get(y, []), slots, y)
        years.append((y, first, len(rows)))
    grid = [round(x, 2) for x in np.arange(0, 1.0001, 0.05)]
    err = {y: {w: slot_err(pools[y], pred_order(pools[y], w)) for w in grid} for y in pools}
    lodo, chosen = [], {}
    for y in pools:
        wbest = min(grid, key=lambda w: (sum(err[z][w] for z in pools if z != y), -w))
        chosen[y] = wbest
        lodo.append((err[y][wbest], err[y][1.0], err[y][0.0]))
    full = min(grid, key=lambda w: (sum(err[z][w] for z in pools), -w))
    lo = np.array(lodo)
    res = {'boards': [{'year': y, 'date': d, 'depth': n, 'pool': len(pools[y]), 'w': chosen[y],
                       'err': round(err[y][chosen[y]], 3), 'errCons': round(err[y][1.0], 3), 'errModel': round(err[y][0.0], 3)}
                      for y, d, n in years],
           'w': full, 'lodoErr': round(float(lo[:, 0].mean()), 3), 'consErr': round(float(lo[:, 1].mean()), 3),
           'modelErr': round(float(lo[:, 2].mean()), 3),
           'yearsBetter': int(sum(a < b - 1e-9 for a, b, _ in lodo)), 'years': len(lodo),
           'yearsConsBest': int(sum(err[y][1.0] <= min(err[y][w] for w in grid) + 1e-9 for y in pools)),
           'curve': {str(w): round(float(np.mean([err[y][w] for y in pools])), 4) for w in grid}}
    # sanity: final pre-draft ESPN boards (the market's last word): the model should add little there
    es = defaultdict(list)
    for r in read_csv('espn'): es[int(r['draft_year'])].append(r)
    ee = {}
    for y in range(2017, 2027):
        rows = [(r['name'], r['school'], r['pos'], int(r['rank'])) for r in es.get(y, []) if r['rank']]
        if not rows: continue
        pl = make_pool([rows], past.get(y, []), slots, y)
        ee[y] = {w: slot_err(pl, pred_order(pl, w)) for w in grid}
    if ee:
        wf = min(grid, key=lambda w: sum(ee[y][w] for y in ee))
        res['espnFinal'] = {'w': wf, 'err': round(float(np.mean([ee[y][wf] for y in ee])), 3),
                            'errCons': round(float(np.mean([ee[y][1.0] for y in ee])), 3), 'years': f'{min(ee)}-{max(ee)}'}
    return res


# ---------------------------------------------------------------- pick ranges: how far a slot moves by June
NOISE_SIMS = 2000
NOISE_GRID = [round(x, 2) for x in np.arange(0.1, 1.31, 0.05)]
NOISE_BANDS = [(150, 400), (60, 150), (0, 60)]     # days to the draft: Nov-Jan, Feb-Apr, May-June
EVENTS = (5, 14, 30)                                # top 5, the lottery, round 1


def sim_slots(score, sd, rng, sims=NOISE_SIMS, dec=None):
    """each player's slot in `sims` drafts: the predictive score (ln slot units) plus a N(0, sd) shock, re-ranked;
    dec: each player's chance to declare, drawn per draft (one who stays goes to the back)"""
    z = np.asarray(score)[None, :] + sd * rng.standard_normal((sims, len(score)))
    if dec is not None: z = z + np.where(rng.random(z.shape) > np.asarray(dec)[None, :], 1e9, 0.0)
    return np.argsort(np.argsort(z, axis=1), axis=1) + 1


def noise_backtest(past, slots, w):
    """the shock's sd by days to the draft: every dated No Ceilings board 2022-26 (2017-21 boards have no June
    slots matched), the predictive score at the backtested w, P(top 5 / 14 / 30) from the sims against the real slot
    (ESPN, undrafted = UND), log loss summed over the three events, sd chosen leave one draft out in each band. Against
    the same events from an independent log-normal around each player's mock slot (sd fit the same way): the sims
    keep exactly five players in the top five."""
    import cbb_boards as CB
    from math import erf, sqrt
    rng = np.random.default_rng(5)
    nc = defaultdict(lambda: defaultdict(list))
    for r in read_csv('noceilings'): nc[int(r['draft_year'])][r['board_date']].append(r)
    clip = lambda q: np.clip(q, 1e-3, 1 - 1e-3)
    LL = lambda q, y: -(y * np.log(clip(q)) + (1 - y) * np.log(1 - clip(q)))
    cells = defaultdict(lambda: defaultdict(list))     # (band, year) -> sd -> per-row losses; 'ln', sd -> the log-normal
    cover = defaultdict(lambda: defaultdict(list))
    for y in range(2022, 2027):
        for date, rows in nc[y].items():
            if date >= CB.DRAFT[y]: continue
            days = CB.days_to_draft(date, y)
            band = next(i for i, (lo, hi) in enumerate(NOISE_BANDS) if lo <= days < hi) if days < 400 else 0
            pool = make_pool([[(r['name'], r['school'], r['pos'], int(r['rank'])) for r in rows]], past.get(y, []), slots, y)
            sc = np.array([w * math.log(p['cons']) + (1 - w) * math.log(p['mrank'] or p['cons']) for p in pool])
            act = np.array([p['actual'] for p in pool]); ms = np.argsort(np.argsort(sc)) + 1
            for sd in NOISE_GRID:
                S = sim_slots(sc, sd, rng, 600)
                cells[(band, y)][sd].append(np.concatenate([LL((S <= k).mean(0), (act <= k).astype(float)) for k in EVENTS]))
                lo, hi = np.quantile(S, [0.1, 0.9], axis=0)
                cover[(band, y)][sd] += [bool(lo[i] <= act[i] <= hi[i]) for i in range(len(pool)) if act[i] < UND]
                ph = lambda k: np.array([0.5 * (1 + erf((math.log(k + 0.5) - math.log(m)) / (sd * sqrt(2)))) for m in ms])
                cells[(band, y)][('ln', sd)].append(np.concatenate([LL(ph(k), (act <= k).astype(float)) for k in EVENTS]))
    years = sorted({y for _, y in cells})
    out = []
    for b, (lo, hi) in enumerate(NOISE_BANDS):
        ys = [y for y in years if (b, y) in cells]
        if not ys: continue
        tot = lambda y, k: float(np.concatenate(cells[(b, y)][k]).sum())
        held, held_ln, ch = [], [], {}
        for y in ys:
            sd = min(NOISE_GRID, key=lambda s: sum(tot(z, s) for z in ys if z != y)); ch[y] = sd
            sl = min(NOISE_GRID, key=lambda s: sum(tot(z, ('ln', s)) for z in ys if z != y))
            held.append(np.concatenate(cells[(b, y)][sd])); held_ln.append(np.concatenate(cells[(b, y)][('ln', sl)]))
        d = np.concatenate(held) - np.concatenate(held_ln)
        sd = min(NOISE_GRID, key=lambda s: sum(tot(z, s) for z in ys))
        out.append({'days': [lo, hi], 'sd': sd, 'heldOutSd': ch, 'boards': sum(len(cells[(b, y)][sd]) for y in ys),
                    'logLoss': round(float(np.concatenate(held).mean()), 4), 'logLossLognormal': round(float(np.concatenate(held_ln).mean()), 4),
                    't': round(float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))), 2),
                    'draftsWon': f"{sum(h.mean() < g.mean() for h, g in zip(held, held_ln))}/{len(ys)}",
                    'range80': round(float(np.mean(sum((cover[(b, y)][sd] for y in ys), []))), 3)})
    return {'bands': out, 'events': list(EVENTS), 'sims': NOISE_SIMS}


ORDERS = os.path.join(D.ROOT, 'data', 'nba_draft_order.json')    # sampled draft orders from the NBA season sims
TK_CODE = {'UTA': 'UTAH', 'WAS': 'WSH'}                              # Tankathon's codes where ESPN's differ


def mock_sims(pool, score, picks, sd, sims=NOISE_SIMS, dec=None):
    """the predictive mock simulated: each player's slot from his score plus the June shock (sd by days to the draft,
    noise_backtest), and each slot's team from a draft order the NBA season sims drew (scripts/nba_lottery.py: standings,
    play-in, the 2019 lottery odds), the pick going to whoever holds that team's pick on Tankathon today (protections
    and swaps as they stand now). Per player: P(top 5), the 80% slot range (None past pick 60) and the likeliest team;
    per pick: who holds it most often. dec: each player's declare odds (declare_odds), drawn in each draft."""
    rng = np.random.default_rng(2027)
    S = sim_slots(score, sd, rng, sims, dec)
    n = len(picks)
    owner = {}
    for pk in picks:
        orig = TK_CODE.get(pk['via'] or pk['abbr'], pk['via'] or pk['abbr'])
        owner[(pk['round'], orig)] = pk['team']
    try:
        O = json.load(open(ORDERS)); teams = O['teams']; orders = O['orders']
    except (OSError, ValueError, KeyError):
        orders = None
    # slot -> holder in each sim: from the sampled orders, or Tankathon's order every time when there are none
    if orders:
        rnd = lambda k: 1 if k <= 30 else 2
        hold = [[owner.get((rnd(k + 1), teams[o[k]]), TK_CODE.get(teams[o[k]], teams[o[k]])) for k in range(min(n, len(o)))] for o in orders]
    else:
        hold = [[pk['team'] for pk in picks]]
    H = [hold[s % len(hold)] for s in range(sims)]
    out = []
    for i in range(len(pool)):
        sl = S[:, i]
        lo, hi = np.quantile(sl, [0.1, 0.9])
        tc = defaultdict(int)
        for s in range(sims):
            if sl[s] <= n: tc[H[s][sl[s] - 1]] += 1
        tm = max(tc.items(), key=lambda x: x[1]) if tc else (None, 0)
        out.append({'top5': round(float((sl <= 5).mean()), 3), 'lo': int(lo), 'hi': int(hi) if hi <= n else None,
                    'tm': tm[0], 'tp': round(tm[1] / sims, 3), 'dr': round(float((sl <= n).mean()), 3)})
    own = []
    for k in range(n):
        c = defaultdict(int)
        for h in hold: c[h[k]] += 1
        own.append(sorted(([t, round(v / len(hold), 3)] for t, v in c.items()), key=lambda x: -x[1])[:3])
    return out, own, bool(orders)


def noise_sd(noise, days):
    for b in (noise or {}).get('bands', []):
        if b['days'][0] <= days < b['days'][1]: return b['sd']
    bs = (noise or {}).get('bands') or [{'sd': 0.6}]
    return bs[0]['sd'] if days >= 150 else bs[-1]['sd']


def one_name(boards, idx):
    """the boards with one spelling a player: two names that match the same row of ours (Hugo Yimga / Hugo
    Yimga-Moukouri) are one prospect, under the name more boards use. Two entries drafted him twice in a mock."""
    n = Counter((name, school) for b in boards for name, school, _, _ in b)
    by = defaultdict(list)
    for name, school in n:
        m = match(name, school, idx)
        if m is not None: by[id(m)].append((name, school))
    to = {}
    for v in by.values():
        if len({key(a) for a, _ in v}) < 2: continue
        top = max(v, key=lambda x: (sum(n[y] for y in v if key(y[0]) == key(x[0])), n[x]))
        for x in v: to[x] = top
    return [[(*to.get((a, s), (a, s)), *rest) for a, s, *rest in b] for b in boards]


def age_draft(o, today=None):
    """a board row's age on draft night: the boards carry his age today (birth date, else the estimate for his class),
    the conviction fit his age on June 25 of the draft year. None when neither is known."""
    import datetime as dt
    a = o.get('age') if o.get('age') is not None else o.get('ageEst')
    if a is None: return None
    d = (dt.date(DRAFT, 6, 25) - (today or dt.date.today())).days
    return round(a + d / 365.25, 2)


def too_young(o, today=None):
    """a player whose birth date leaves him under 19 at the end of the draft's calendar year can't enter it (the NBA's
    age rule, internationals included); never on an estimated age"""
    import datetime as dt
    if o.get('age') is None: return False
    return o['age'] + (dt.date(DRAFT, 12, 31) - (today or dt.date.today())).days / 365.25 < 18.99


def make_pool(boards, ours, slots, year, extra=40, weights=None):
    """consensus over boards, our board matched in, plus our top `extra` players no board has."""
    ppl = consensus(boards, weights)
    idx = build_index(ours)
    pool = []
    seen = set()
    for k, p in ppl.items():
        m = match(p['name'], p['school'], idx)
        if m is not None: seen.add(id(m))
        pool.append({'name': p['name'], 'school': p['school'], 'pos': p['pos'], 'consScore': p['score'], 'ranks': p['ranks'],
                     'nboards': p['nboards'], 'ours': m})
    depth = [max(r[3] for r in b) for b in boards]
    wt = weights if weights is not None else [1.0] * len(depth)
    fill = 0.5 * wmedian([1.5 * d for d in depth], wt) + 0.5 * float(np.average([1.5 * d for d in depth], weights=wt))
    for r in sorted(ours, key=lambda r: -G(r))[:extra]:
        if id(r) in seen: continue
        pool.append({'name': r['name'], 'school': r['school'], 'pos': r.get('pos'), 'consScore': fill + 1, 'ranks': {}, 'nboards': 0, 'ours': r})
    pool.sort(key=lambda p: (p['consScore'], -p['nboards'], -(G(p['ours']) if p['ours'] else 0)))
    for i, p in enumerate(pool, 1): p['cons'] = i
    col = sorted([p for p in pool if p['ours']], key=lambda p: -G(p['ours']))
    for i, p in enumerate(col, 1): p['mrank'] = i
    for p in pool:
        p.setdefault('mrank', None)
        p['actual'] = slots.get((year, key(p['name'])), UND) if slots is not None else None
    return pool


# ---------------------------------------------------------------- conviction: value beyond the slot
FEATS = ['lnpick', 'bpm', 'bpm3', 'stl', 'ato', 'dbpm', 'lrank', 'age', 'fv']
LABEL = {'lnpick': 'ln(slot)', 'bpm': 'BPM, draft season', 'bpm3': '3-season BPM', 'stl': 'steal %', 'ato': 'A/TO',
         'dbpm': 'D-BPM', 'lrank': 'recruiting rank (-ln)', 'age': 'age at the draft', 'fv': 'our preseason FV'}


def bpm3_of(seasons):
    num = den = 0.0
    for w, r in zip((3, 2, 1), reversed(seasons[-3:])):
        if r.get('bpm') is None: continue
        m = (r.get('min_per') or 0) * (r.get('gp') or 0)
        num += w * m * r['bpm']; den += w * m
    return num / den if den else None


def lrank_of(rec):
    rk = [x for x in ((rec or {}).get('on3rk'), (rec or {}).get('rk247')) if x]
    return -math.log(min(np.mean(rk), 300)) if rk else -math.log(300)


def conv_rows(past, drafts=(2009, 2023)):
    cs = json.load(open(os.path.join(D.CACHE, 'careers.json')))
    out = []
    for c in cs:
        o = c['nba'] or {}
        if not o.get('draft') or not o.get('pick') or not (drafts[0] <= o['draft'] <= drafts[1]): continue
        ss = [s for s in c['seasons'] if s['year'] <= o['draft']]
        if not ss or ss[-1]['year'] < o['draft'] - 1: continue
        L = ss[-1]
        age = D.age_on(c['dob'], o['draft'], 6, 25)
        fvr = match(c['name'], L['team'], past_idx(past, o['draft']))
        out.append({'year': o['draft'], 'name': c['name'], 'y': o['peakXpm'] if o.get('peakXpm') is not None else -2.5,
                    'f': {'lnpick': math.log(o['pick']), 'bpm': L['bpm'], 'bpm3': bpm3_of(ss), 'stl': min(L['stl'] or 0, 6),
                          'ato': min(L['ast_tov'] or 0, 5), 'dbpm': L['dbpm'], 'lrank': lrank_of(c.get('rec')), 'age': age,
                          'fv': G(fvr) if fvr else past_floor(past, o['draft'])}})
    return out


_PI = {}
def past_idx(past, y):
    if y not in _PI: _PI[y] = build_index(past.get(y, []))
    return _PI[y]


def past_floor(past, y):
    v = [G(r) for r in past.get(y, [])]
    return min(v) if v else 20.0


def design(rows, feats, mu=None, sd=None):
    X = np.array([[r['f'].get(k) if r['f'].get(k) is not None else np.nan for k in feats] for r in rows], float)
    if mu is None:
        mu = np.nanmean(X, 0); sd = np.nanstd(X, 0); sd[sd == 0] = 1
    Z = np.nan_to_num((X - mu) / sd)
    Z = np.clip(Z, -4, 4)
    return np.column_stack([np.ones(len(rows)), Z]), mu, sd


def centred(rows):
    by = defaultdict(list)
    for r in rows: by[r['year']].append(r['y'])
    m = {y: np.mean(v) for y, v in by.items()}
    return np.array([r['y'] - m[r['year']] for r in rows])


def ols(X, y):
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ b
    s2 = e @ e / max(1, len(y) - X.shape[1])
    se = np.sqrt(np.diag(s2 * np.linalg.pinv(X.T @ X)))
    return b, se


def lodo_rmse(rows, feats):
    y = centred(rows)
    yrs = sorted({r['year'] for r in rows})
    err = np.zeros(len(rows)); per = {}
    for t in yrs:
        tr = [i for i, r in enumerate(rows) if r['year'] != t]; te = [i for i, r in enumerate(rows) if r['year'] == t]
        X, mu, sd = design([rows[i] for i in tr], feats)
        b, _ = ols(X, y[tr])
        Xt, _, _ = design([rows[i] for i in te], feats, mu, sd)
        err[te] = y[te] - Xt @ b
        per[t] = float(np.sqrt(np.mean(err[te] ** 2)))
    return float(np.sqrt(np.mean(err ** 2))), per, err


def lodo_slot(rows, err):
    """the redraft slot error from lodo_rmse's errors: mean over drafts of |ln predicted rank - ln realized rank|."""
    y = centred(rows); p = y - err
    out = []
    for t in sorted({r['year'] for r in rows}):
        i = [j for j, r in enumerate(rows) if r['year'] == t]
        rk = lambda v: np.argsort(np.argsort(-v, kind='stable'), kind='stable') + 1
        out.append(float(np.mean(np.abs(np.log(rk(p[i])) - np.log(rk(y[i]))))))
    return float(np.mean(out))


def fit_conv(past):
    # the 2017-23 drafts are careers still running: their peak to date stands in for the career peak it predicts from
    # the seasons seen and the age (fit on the 2009-16 drafts; scripts/cbb_conv_backtest.py, audit #18, Oct 25 2026)
    import cbb_conv_backtest as CB
    rows = CB.rows_with_targets()
    tg = CB.impute(rows, ['age'])
    for r in rows: r['y'] = tg(r)
    base = ['lnpick']
    rm0, per0, e0 = lodo_rmse(rows, base)
    singles = []
    for k in FEATS[1:]:
        rm, per, e = lodo_rmse(rows, base + [k])
        d = e0 ** 2 - e ** 2   # per-row gain in squared error
        t = float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d))))
        singles.append({'driver': LABEL[k], 'key': k, 'rmse': round(rm, 4), 'gain': round(rm0 - rm, 4), 't': round(t, 2),
                        'years': int(sum(per[y] < per0[y] for y in per0)), 'of': len(per0)})
    # forward selection on LODO RMSE, a term stays if it wins 9+ of the 15 drafts and doesn't worsen the redraft slot
    # error (the order the mock acts on; stl and draft-season BPM lowered RMSE but raised it, Oct 25 2026)
    kept = list(base); cur, curper, cure = rm0, per0, e0
    while True:
        best = None
        for k in FEATS[1:]:
            if k in kept: continue
            rm, per, e = lodo_rmse(rows, kept + [k])
            wins = sum(per[y] < curper[y] for y in per)
            if rm < cur - 1e-4 and wins >= 9 and lodo_slot(rows, e) <= lodo_slot(rows, cure) and (best is None or rm < best[1]): best = (k, rm, per, e)
        if not best: break
        kept.append(best[0]); cur, curper, cure = best[1], best[2], best[3]
    X, mu, sd = design(rows, kept)
    b, se = CB.clustered(X, centred(rows), np.array([r['year'] for r in rows]))   # players in a draft share its depth and era
    d = e0 ** 2 - cure ** 2
    return {'n': len(rows), 'drafts': '2009-2023', 'target': 'career peak ARKPM; 2017-23 imputed from seasons seen + age', 'se': 'clustered by draft', 'kept': kept, 'mu': mu.tolist(), 'sd': sd.tolist(), 'b': b.tolist(),
            'coef': [{'driver': LABEL[k], 'key': k, 'perSd': round(float(b[i + 1]), 3), 't': round(float(b[i + 1] / se[i + 1]), 2)} for i, k in enumerate(kept)],
            'rmseSlot': round(rm0, 4), 'rmse': round(cur, 4), 'gainPct': round(100 * (rm0 - cur) / rm0, 2),
            'slotErr': round(lodo_slot(rows, cure), 4), 'slotErrSlot': round(lodo_slot(rows, e0), 4),
            't': round(float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))), 2),
            'years': int(sum(curper[y] < per0[y] for y in per0)), 'of': len(per0), 'singles': singles}


# ---------------------------------------------------------------- live
def save_live_boards():
    """copy the current boards into the repo (scripts/data/cbb_boards/) so the daily job drafts from the same ones. A
    board the weekly pull (scripts/cbb_boards.py --pull) has refreshed since stays: only a newer research copy replaces it."""
    os.makedirs(LIVE_DIR, exist_ok=True)
    cols = ['source', 'draft_year', 'board_date', 'rank', 'name', 'school', 'pos']
    for f in LIVE + ['noceilings']:
        rows = [r for r in read_csv(f) if r['draft_year'] == str(DRAFT)]
        dst = os.path.join(LIVE_DIR, (f if f != 'noceilings' else f'noceilings_{DRAFT}') + '.csv')
        if os.path.exists(dst) and rows:
            have = read_csv(dst, LIVE_DIR)
            if have and have[0]['board_date'] >= max(r['board_date'] for r in rows): continue
        with open(dst, 'w', newline='', encoding='utf-8') as o:
            w = csv.DictWriter(o, cols, extrasaction='ignore'); w.writeheader(); w.writerows(rows)


def live_pool():
    import cbb_boards as CB
    LB = CB.live_boards()   # every board in scripts/data/cbb_boards, with its recency weight
    boards, wts = [b['rows'] for b in LB], [b['w'] for b in LB]
    a = json.load(open(os.path.join(D.ROOT, 'static', 'data', 'cbb-all.json')))
    ours = [dict(zip(a['cols'], r)) for r in a['rows']]
    # the internationals on the same FV scale (scripts/cbb_intl.py): they carry our FV and age, no college BPM
    ip = os.path.join(D.ROOT, 'static', 'data', 'cbb-intl.json')
    if os.path.exists(ip):
        b = json.load(open(ip))
        ours += [dict(zip(b['cols'], r)) for r in b['rows']]
    for r in ours: r['school'] = r['team']
    # board entrants from our side: FV 40+ (one-and-done or upperclass) the boards have not listed (40 on the mean
    # scale, Oct 21 2026, is the old 75th-percentile 50: about the top 15 on the board)
    top = [r for r in ours if G(r) >= 40]
    idx = build_index(ours)
    boards = one_name(boards, idx)
    pool = make_pool(boards, top, None, DRAFT, extra=len(top), weights=wts)
    # players a board lists who are on our board below FV 40: match against everyone
    for p in pool:
        if p['ours'] is None: p['ours'] = match(p['name'], p['school'], idx)
    young = [p for p in pool if p['ours'] and too_young(p['ours'])]
    if young: print('too young for this draft:', ', '.join(p['name'] for p in young))
    pool = [p for p in pool if not (p['ours'] and too_young(p['ours']))]
    for i, p in enumerate(pool, 1): p['cons'] = i
    col = sorted([p for p in pool if p['ours']], key=lambda p: -G(p['ours']))
    for i, p in enumerate(col, 1): p['mrank'] = i
    return pool, len(boards), [p for p in young if p['ours'].get('cls') in ('Fr', 'So', 'Jr', 'Sr')]


def live_careers():
    """the college careers still running (last season 2026 or later), trimmed to what live_feats reads."""
    cs = json.load(open(os.path.join(D.CACHE, 'careers.json')))
    return [{'name': c['name'], 'seasons': [{k: s.get(k) for k in SEASON_KEYS} for s in c['seasons']]} for c in cs if c['last'] >= DRAFT - 1]


def career_index(cs):
    return build_index([{'name': c['name'], 'school': c['seasons'][-1]['team'], 'c': c} for c in cs])


def live_feats(p, cidx):
    o = p['ours'] or {}
    f = {'lnpick': math.log(p['cons'])}
    if o:
        f['fv'] = G(o)
        f['lrank'] = lrank_of(o.get('rec'))
        f['age'] = age_draft(o)
        cm = match(o['name'], o['team'], cidx)
        ss = [s for s in cm['c']['seasons'] if s['year'] <= DRAFT - 1] if cm else []
        f['bpm'] = o.get('xbpm')                 # the draft season is this one: our projected BPM
        if ss:
            L = ss[-1]
            proj = {'bpm': o.get('xbpm'), 'min_per': L.get('min_per') or 60, 'gp': 30}
            f['bpm3'] = bpm3_of(ss + [proj]) if o.get('xbpm') is not None else bpm3_of(ss)
            f['stl'] = min(L['stl'] or 0, 6) if (L.get('min_per') or 0) >= 15 else None
            f['ato'] = min(L['ast_tov'] or 0, 5) if (L.get('min_per') or 0) >= 15 else None
            f['dbpm'] = L.get('dbpm')
            p['line'] = L
            p['nseasons'] = len(ss)
        else:
            f['bpm3'] = o.get('xbpm')
    return f


def why_conv(p, conv):
    """one line from the terms that move him most off his consensus slot, scouting style."""
    f, L, o = p['f'], p.get('line'), p['ours'] or {}
    out = []
    for k, v in sorted(p['contrib'].items(), key=lambda t: -abs(t[1])):
        if abs(v) < 0.12 or k == 'lnpick': continue
        x = f.get(k)
        if x is None: continue
        if k in ('bpm', 'bpm3'):
            span = 'projected ' if not L else ('3-yr ' if k == 'bpm3' and (p.get('nseasons') or 1) >= 2 else '')
            out.append(f'underrated production: {x:+.1f} {span}BPM' if v > 0 else f'light production: {x:+.1f} {span}BPM')
        elif k == 'age':
            if not o.get('age'): continue                       # class-estimated age: not worth a line
            out.append(f'young: {x:.1f} on draft night' if v > 0 else f'old: {x:.1f} on draft night')
        elif k == 'stl': out.append(f'underrated hands: {x:.1f} stl%' if v > 0 else f'{x:.1f} stl%, few events on defense')
        elif k == 'ato': out.append(f'underrated feel: {x:.1f} A/TO' if v > 0 else f'{x:.1f} A/TO, loose with the ball')
        elif k == 'dbpm': out.append(f'{x:+.1f} D-BPM' if v > 0 else f'{x:+.1f} D-BPM, a defensive question')
        elif k == 'lrank':
            rk = round(math.exp(-x))
            out.append((f'No. {rk} recruit' if rk < 300 else 'unranked out of high school') + (', pedigree already priced in' if v < 0 else ''))
        elif k == 'fv' and o: out.append(f'FV {o["fv"]}{"+" if o["plus"] else ""} on our board')
        if len(out) == 2: break
    return '; '.join(out) if out else 'priced about right at his slot'


def why_pred(p, slot, w):
    c, o, nb = p['cons'], p['ours'], p['nboards']
    fv = f'our FV {o["fv"]}{"+" if o["plus"] else ""}' if o else 'no D-I line'
    if not nb: return f'on no board yet; {fv}'
    head = f'consensus No. {c}, on {nb} of {NB} boards' if nb < NB else f'consensus No. {c}'
    if w < 1 and o and slot < c - 2: return f'{head}; goes earlier on {fv}'
    if w < 1 and o and slot > c + 2: return f'{head}; slides on {fv}'
    return f'{head}; {fv}'


DECLARE = os.path.join(D.ROOT, 'data', 'cbb_declare_fit.json')
RETURNS = os.path.join(D.ROOT, 'data', 'college_returns.json')    # scripts/college_returns.py
# a reported return for next season dated in the decision window (Mar 15 to the NCAA withdrawal date) stays in school:
# scripts/return_news.py, 2024-26: 0 of 69 reported returners left (the model had 21%; log loss .34 -> .02, t -4.6,
# 3 of 3); CFB 0 of 18. Both sports lock at .026, the larger of the two measured rates, since the live headline reader
# can misread. A reported declaration failed in both (CBB t -.4: testing the waters)
RET_LOCK, RET_FROM = 0.026, '03-15'


def declare_odds(pool):
    """P(he leaves school for this draft), scripts/cbb_declare.py: stage A (recruiting rank, BPM shrunk by minutes,
    class, era) for everyone, the midseason board on top for the board-listed (held out 2022-26: ranked log loss
    .92 -> .50, 5/5 drafts). Seniors and internationals are in the draft: 1. Sets p['declare']."""
    try: fit = json.load(open(DECLARE))
    except (OSError, ValueError): fit = None
    import cbb_declare as CD
    locked = set()
    try:
        c = json.load(open(RETURNS))['sports']['cbb']
        if c.get('target') == DRAFT + 1:
            locked = {N.key(x['name']) + '|' + N.team_key(x['team']) for x in c.get('locks') or [] if (x.get('date') or '') >= f'{DRAFT}-{RET_FROM}'}
    except (OSError, ValueError, KeyError): pass
    for p in pool:
        o = p['ours'] or {}
        if not fit or not o or o.get('cls') not in CD.CLS: p['declare'] = 1.0; continue
        if N.key(p['name']) + '|' + N.team_key(o.get('team') or p['school'] or '') in locked: p['declare'] = RET_LOCK; continue
        A, B = fit['fit'], fit['board']
        rec = o.get('rec') or {}
        rk = [x for x in (rec.get('on3rk'), rec.get('rk247')) if x]
        L = p.get('line') or {}
        f = CD.feats(o.get('xbpm'), L.get('min_per') or 60, min(rk) if rk else None, None, None)
        x = {'const': 1, 'So': o['cls'] == 'So', 'Jr': o['cls'] == 'Jr', 'nil': 1, 'covid': 0, 'e24': 1}
        z = sum(b * (x[c] if c in x else (f[c] - A['mu'][c]) / A['sd'][c]) for c, b in zip(A['cols'], A['b']))
        if p['nboards'] and B['ship']:
            z = B['b'][0] + B['b'][1] * z + B['b'][2] * -math.log(min(p['cons'], B['depth'])) + B['b'][3] + (B['b'][4] if len(B['b']) > 4 else 0)     # ranked, and the board stage's 2024+ step
        p['declare'] = 1 / (1 + math.exp(-z))


TRADES = os.path.join(D.ROOT, 'data', 'nba_trade_fit.json')    # scripts/nba_draft_trades.py


def trade_odds(picks):
    """Trade%: P(each pick changes hands on draft night), scripts/nba_draft_trades.py (ln pick, its square, round 2,
    ln picks the holder has; held out 2008-26 by draft). The projected trades: the likeliest picks in each round, as
    many as the round's expected count. Who gets the pick failed held out, so no partner is named."""
    try: fit = json.load(open(TRADES))
    except (OSError, ValueError): return {}
    import nba_draft_trades as NT
    held = defaultdict(int)
    for pk in picks: held[pk['team']] += 1
    out = {pk['pick']: {'p': NT.trade_p(fit, pk['pick'], pk['round'], held[pk['team']])} for pk in picks}
    for rd in (1, 2):
        R = sorted((pk['pick'] for pk in picks if pk['round'] == rd), key=lambda k: -out[k]['p'])
        k = round(sum(out[x]['p'] for x in R))
        for x in R[:k]: out[x]['proj'] = True
    return {k: {'p': round(v['p'], 3), 'proj': v.get('proj', False)} for k, v in out.items()}


UDFA_N = 30
UDFA_TEAM = os.path.join(D.ROOT, 'scripts', 'research', 'cbb_udfa_nov26', 'team_test_hw5.json')


def assign(pool, scores, picks):
    order = sorted(range(len(pool)), key=lambda i: scores[i])
    slot = {}
    for j, i in enumerate(order, 1): slot[i] = j
    return order, slot


def main():
    daily = '--daily' in sys.argv
    offline = '--offline' in sys.argv
    picks, order_asof = draft_order(offline and not daily)
    if daily or '--noise' in sys.argv:
        fit = json.load(open(FIT))
        bt, conv, careers = fit['pred'], fit['conv'], fit['careers']
        if '--noise' in sys.argv:    # refit the pick-range noise alone (needs the board history in BOARDS)
            fit['noise'] = noise_backtest(past_boards(), espn_slots(), bt['w'])
            for b in fit['noise']['bands']: print('noise', b)
            json.dump(fit, open(FIT, 'w'), separators=(',', ':'))
        noise = fit.get('noise')
    else:
        past = past_boards()
        slots = espn_slots()
        bt = backtest_pred(past, slots)
        print(f"predictive: w(consensus) = {bt['w']}  LODO |ln slot err| {bt['lodoErr']} vs consensus only {bt['consErr']}, model only {bt['modelErr']}; better in {bt['yearsBetter']}/{bt['years']} drafts")
        for b in bt['boards']: print('   ', b)
        print('    ESPN final boards:', bt.get('espnFinal'))
        conv = fit_conv(past)
        print(f"conviction: n {conv['n']}, kept {conv['kept']}, LODO RMSE {conv['rmse']} vs slot only {conv['rmseSlot']} ({conv['gainPct']}%, t {conv['t']}, {conv['years']}/{conv['of']} drafts)")
        for c in conv['coef']: print('   ', c)
        for s in conv['singles']: print('    single', s)
        noise = noise_backtest(past, slots, bt['w'])
        for b in noise['bands']: print('noise', b)
        save_live_boards()
        careers = live_careers()
        json.dump({'asof': time.strftime('%Y-%m-%d'), 'pred': bt, 'conv': conv, 'order': picks, 'orderAsof': order_asof, 'careers': careers, 'noise': noise},
                  open(FIT, 'w'), separators=(',', ':'))

    global NB
    pool, nb, young = live_pool()
    NB = nb
    w = bt['w']
    cidx = career_index(careers)
    mu, sd, b = np.array(conv['mu']), np.array(conv['sd']), np.array(conv['b'])
    for p in pool:
        p['f'] = live_feats(p, cidx)
        x = np.array([p['f'].get(k) if p['f'].get(k) is not None else np.nan for k in conv['kept']], float)
        z = np.clip(np.nan_to_num((x - mu) / sd), -4, 4)
        p['xxpm'] = float(b[0] + b[1:] @ z)
        p['contrib'] = {k: float(b[i + 1] * z[i]) for i, k in enumerate(conv['kept'])}
    # the mock drafts the likely entrants: a player more likely to stay in school than leave sits out, except that the
    # group as a whole still sends its expected number (the sum of its odds), the best-ranked of them, so the class
    # isn't drafted as if every 40% sophomore went back (his odds stay on the pool for the probabilistic mocks)
    declare_odds(pool)
    unsure = sorted([p for p in pool if p['declare'] < 0.5], key=lambda p: p['cons'])
    back = set(map(id, unsure[round(sum(p['declare'] for p in unsure)):]))
    staying = [p for p in unsure if id(p) in back]
    pool = [p for p in pool if id(p) not in back]
    print(f'declare: {len(staying)} of {len(pool) + len(staying)} pool players more likely back in school:',
          ', '.join(f"{p['name']} ({p['declare']:.0%})" for p in sorted(staying, key=lambda p: p['cons'])[:12]))
    n = len(picks)
    trades = trade_odds(picks)
    ps = pred_order(pool, w)
    sc_pred = [s for s in ps]
    sc_conv = [-p['xxpm'] for p in pool]
    _, s_pred = assign(pool, sc_pred, picks)
    _, s_conv = assign(pool, sc_conv, picks)
    sc_blend = [math.sqrt(s_pred[i] * s_conv[i]) + 1e-6 * s_pred[i] for i in range(len(pool))]
    _, s_blend = assign(pool, sc_blend, picks)
    S = {'pred': s_pred, 'conv': s_conv, 'blend': s_blend}
    # the probabilistic mock: the predictive score with the June shock for today's distance to the draft
    import cbb_boards as CB
    days = CB.days_to_draft(time.strftime('%Y-%m-%d'))
    sd = noise_sd(noise, days)
    # the sims draft from every pool player, each declaring at his own odds (the modal mock's sit-outs included)
    every = pool + staying
    score = [w * math.log(p['cons']) + (1 - w) * math.log(p['mrank'] or p['cons']) for p in every]
    sims, own, sampled = mock_sims(every, score, picks, sd, dec=[p['declare'] for p in every])
    eff = {m: {i: (s if s <= n else None) for i, s in S[m].items()} for m in S}
    graders = {'pred': ['conv'], 'conv': ['pred'], 'blend': ['pred', 'conv']}

    def row(i, mode, pk):
        p, o = pool[i], pool[i]['ours'] or {}
        mine = S[mode][i]
        grades = []
        for g in graders[mode]:
            other = eff[g][i] or UND
            if other >= GRADE_RATIO * mine and other - mine >= GRADE_SPOTS: grades.append({'g': 'reach', 'by': g, 'o': eff[g][i]})
            elif mine >= GRADE_RATIO * other and mine - other >= GRADE_SPOTS: grades.append({'g': 'value', 'by': g, 'o': other})
        why = why_conv(p, conv) if mode == 'conv' else why_pred(p, mine, w) if mode == 'pred' else (
            why_conv(p, conv) if abs(S['conv'][i] - S['pred'][i]) >= 4 else why_pred(p, S['pred'][i], w))
        pos = o.get('pos') or pos_of(p['pos'])
        return dict(pk, name=o.get('name') or p['name'], pos=pos, role=o.get('role'), school=o.get('team') or p['school'],
                    logo=o.get('logo'), conf=o.get('conf'), fv=o.get('fv'), plus=o.get('plus'), fvx=o.get('fvx'),
                    cls=o.get('cls') or ('Intl' if not o else None), age=age_draft(o),
                    ageEst=bool(o and not o.get('age')), ht=o.get('ht'), cons=p['cons'] if p['nboards'] else None, boards=p['nboards'],
                    xxpm=round(p['xxpm'], 2), declare=round(p['declare'], 3), slots={m: eff[m][i] for m in S if m != mode}, grades=grades, why=why,
                    sim=sims[i], own=own[pk['pick'] - 1], trade=trades.get(pk['pick']))

    mocks = {}
    for mode in S:
        order = sorted(range(len(pool)), key=lambda i: S[mode][i])[:n]
        mocks[mode] = [row(i, mode, pk) for i, pk in zip(order, picks)]
    # UDFA signings: the best left after pick n in the predictive order (xPick = his slot there). No team: which team
    # gives an undrafted rookie his first NBA games did not beat a uniform draw held out (picks made, round-2 picks,
    # the team's undrafted debuts in the drafts before; scripts/research/cbb_udfa_nov26, UDFA_TEAM)
    udfa = []
    for i in sorted(range(len(pool)), key=lambda i: S['pred'][i]):
        if S['pred'][i] <= n: continue
        if len(udfa) >= UDFA_N: break
        p, o = pool[i], pool[i]['ours'] or {}
        udfa.append({'rank': len(udfa) + 1, 'name': o.get('name') or p['name'], 'pos': o.get('pos') or pos_of(p['pos']), 'role': o.get('role'),
                     'school': o.get('team') or p['school'], 'logo': o.get('logo'), 'fv': o.get('fv'), 'plus': o.get('plus'), 'nbaP': o.get('nbaP'),
                     'cls': o.get('cls') or ('Intl' if not o else None), 'age': age_draft(o),
                     'ageEst': bool(o and not o.get('age')), 'cons': p['cons'] if p['nboards'] else None, 'boards': p['nboards'], 'xPick': S['pred'][i],
                     'declare': round(p['declare'], 3), 'dr': sims[i]['dr']})
    try:                # headshots from the CBB board (scripts/photos.py); internationals have none
        import photos
        for m in list(mocks.values()) + [udfa]: photos.attach('cbb', m, team='school')
    except Exception as e:
        print('mock photos skipped', e)
    out = {'asof': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'orderAsof': order_asof, 'boards': nb, 'sources': CB.source_list(), 'pool': len(pool),
           'staying': [{'name': (p['ours'] or {}).get('name') or p['name'], 'school': (p['ours'] or {}).get('team') or p['school'],
                        'cls': (p['ours'] or {}).get('cls'), 'cons': p['cons'] if p['nboards'] else None, 'declare': round(p['declare'], 3), **({'young': 1} if p['declare'] == 0 else {})}
                       for p in sorted(staying + [dict(p, declare=0.0) for p in young], key=lambda p: p['cons'])],
           'method': {'pred': bt, 'conv': {k: v for k, v in conv.items() if k not in ('mu', 'sd', 'b')}},
           'gradeRatio': GRADE_RATIO, 'gradeSpots': GRADE_SPOTS, 'mocks': mocks, 'udfa': udfa,
           'udfaTeam': json.load(open(UDFA_TEAM))['models'] if os.path.exists(UDFA_TEAM) else None,
           'trades': {k: v for k, v in (json.load(open(TRADES)) if os.path.exists(TRADES) else {}).items() if k in ('drafts', 'rate', 'held', 'perRound', 'partner', 'curve')},
           'sims': {'n': NOISE_SIMS, 'sd': sd, 'days': days, 'orders': sampled, 'noise': noise}}
    json.dump(out, open(OUT, 'w'), indent=1)
    for mode in ('pred', 'blend', 'conv'):
        print(mode, '|', ', '.join(f"{r['pick']} {r['team']} {r['name']}" for r in mocks[mode][:10]))


def pos_of(s):
    s = (s or '').upper()
    if not s: return None
    t = re.split(r'[/\- ]', s)[0]
    return {'PG': 'G', 'SG': 'G', 'G': 'G', 'GUARD': 'G', 'SF': 'F', 'PF': 'F', 'F': 'F', 'FORWARD': 'F', 'C': 'C', 'CENTER': 'C', 'WING': 'F', 'BIG': 'C'}.get(t, t[:1])


def _test():
    import datetime as dt
    day = dt.date(2027, 1, 2)
    assert age_draft({'age': 19.22}, day) == 19.7 and age_draft({'ageEst': 20.0}, day) == 20.48 and age_draft({}, day) is None
    assert too_young({'age': 17.6}, day) and not too_young({'age': 18.05}, day) and not too_young({'ageEst': 17.0}, day)
    idx = build_index([{'name': 'Hugo Yimga-Moukouri', 'school': 'Nanterre 92'}, {'name': 'Tyran Stokes', 'school': 'Kansas'}])
    b = one_name([[('Hugo Yimga-Moukouri', 'Nanterre 92', 'SF', 1), ('Tyran Stokes', 'Kansas', 'SF', 2)], [('Hugo Yimga-Moukouri', 'Nanterre 92', 'F', 3)],
                  [('Hugo Yimga', 'Nanterre 92', 'SF', 1)]], idx)
    assert len(consensus(b)) == 2, 'two spellings of one prospect'
    m = json.load(open(OUT))
    bad = [(k, x) for k, v in {**m['mocks'], 'udfa': m['udfa'] + m['mocks']['pred']}.items() for x, n in Counter((r['name'], r['school']) for r in v).items() if n > 1]
    if bad: sys.exit(f'drafted twice in data/cbb_mock.json: {bad[:5]}')
    print('cbb mock: ages, age rule and one entry a prospect')


if __name__ == '__main__':
    _test() if '--test' in sys.argv else main()
