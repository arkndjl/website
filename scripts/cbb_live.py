#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The College Basketball ARKBOARD in season: each player's preseason grade blended with what his stats this season
say, by how many minutes he has played. Run daily from November to April by .github/workflows/cbb-board.yml.

    python3 scripts/cbb_live.py            # pull Barttorvik's season-to-date lines and rebuild the board
    python3 scripts/cbb_live.py --offline  # rebuild from the cached pull

Two grades per player, both from the board's own FV model (data/cbb_fit.json, fit by scripts/cbb_fit.py):
  pre   the preseason grade: his career before this season (what scripts/fetch_cbb.py graded)
  now   the grade his career would get with this season's line to date added, as next preseason's board would see it
E[FV] = (1 - w) x pre + w x now, with w = n / (n + k): n his minutes this season, k the minutes at which this season
weighs as much as everything known before it. k is fit by scripts/cbb_live_backtest.py on 2010-2026 game logs, one k
for newcomers and one for returners (data/cbb_live_fit.json). The drivers move the same way: each driver's share is
(1 - w) x its preseason share + w x its share in the "now" grade. P(NBA) blends the same way, and xBPM becomes the
rest-of-season BPM: his preseason projection and his BPM to date, weighted by minutes against the BPM stability point.

Inputs: scripts/cbb_prior.json.gz, the preseason board frozen by fetch_cbb.py (each player's board row and his career as the
model reads it), and Barttorvik's 2026-27 season-to-date lines (getadvstats.php?year=2027), matched by Barttorvik id,
then by name and team for newcomers. Before the first game nobody has minutes, so the board is the preseason board.
"""
import json, math, os, re, sys, time
from collections import Counter, defaultdict
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cbb_role as ROLE
import cbb_data as D
import cbb_fit as F
import cbb_combine as CB
import cbb_badges as CBADGE
import cbb_nbapos as NPOS
from fv_dist import fv_dist, fvd_of, cbb_z, at_mean
import fv_scale as FS   # the headline's stretched top (80 reachable, about one a board every five seasons)
import season as SEAS   # season calendar (data/seasons/cbb.json)

SEASON = 2027
OFFLINE = '--offline' in sys.argv
PRIOR = os.path.join(D.HERE, 'cbb_prior.json.gz')   # outside data/: Hugo would load it on every build
LIVE_FIT = os.path.join(D.ROOT, 'data', 'cbb_live_fit.json')
DOB_FILE = os.path.join(D.ROOT, 'data', 'cbb_dob.json')
BT_DOB = os.path.join(D.HERE, 'data', 'cbb_bt_dob.json')
BT_LINES = os.path.join(D.HERE, 'data', 'cbb_bt_lines.json')   # each player's last row read from Barttorvik's season file (line_of)


def dob_lookup():
    """birth dates for players the frozen preseason careers lack (freshmen, mostly): Barttorvik's 2026-27 file (it
    adds a freshman's date once his games count), then data/cbb_dob.json (scripts/cbb_dob.py: Wikidata, Wikipedia
    search), with a hand-checked date in data/dob_overrides.json ahead of all of them (and ahead of the careers' own
    date, passed as `have`). Returns f(pid, name, team, bt_team=None, have=None) -> 'YYYY-MM-DD' or None."""
    import dob_sources as DS
    pins = {k: v['dob'] for k, v in DS.pinned('cbb').items() if v.get('dob')}
    adv = os.path.join(D.CACHE, 'bt', f'adv{SEASON}.csv')
    by_pid, by_key = {}, {}
    # Barttorvik often refuses Actions runners, and the season file isn't cached there: its birth dates are kept in
    # scripts/data/cbb_bt_dob.json (pid -> [dob, name key, team]) whenever a run reads the file, and read when one can't
    try: snap = json.load(open(BT_DOB))
    except (OSError, ValueError): snap = {}
    if os.path.exists(adv) and os.path.getsize(adv) > 1000:
        for r in D.load_bt(SEASON):
            d = r.get('dob')
            if d and re.match(r'\d{4}-\d\d-\d\d$', d):
                snap[str(r['pid']).split('.')[0]] = [d, r['key'], r['team']]
        json.dump(dict(sorted(snap.items())), open(BT_DOB, 'w'), separators=(',', ':'))
    for pid, (d, k, t) in snap.items():
        by_pid[pid] = d; by_key[(k, t)] = d
    try: store = json.load(open(DOB_FILE))
    except (OSError, ValueError): store = {}
    by_store = {k: v['dob'] for k, v in store.items() if v.get('dob')}
    def f(pid, name, team, bt_team=None, have=None):
        # Barttorvik writes Oct 15 of a birth year when it has no day (3,490 of 4,978 rows in 2025-26): a day-precise
        # date from any source beats it, and a board age built on it shows as an estimate (exact_dob)
        k = D.norm(name)
        if f'{k}|{team}' in pins: return pins[f'{k}|{team}']
        bt = by_pid.get(str(pid).split('.')[0]) if pid is not None else None
        bt = bt or by_key.get((k, bt_team or team))
        cands = [have, bt, by_store.get(f'{k}|{team}')]
        return next((d for d in cands if exact_dob(d)), None) or next((d for d in cands if d), None)
    return f


def exact_dob(d):
    """a day-precise birth date (not Barttorvik's Oct 15 year-only stand-in)"""
    return bool(d) and not d.endswith('-10-15')


def measurer():
    """measured height (barefoot) and weight per board row (scripts/measure.py): NBA combine (scripts/data/cbb_combine/
    anthro.csv), the roster listing (ESPN + Barttorvik), Tankathon, On3's high school listing. f(name, team, row ht,
    row wt, Barttorvik inches) -> (ht, wt, source mix) or (None, None, None)"""
    import csv, gzip
    import measure as M
    import names as NM
    import tankathon_bio as TB
    comb = {}
    try:
        for r in csv.DictReader(open(os.path.join(D.HERE, 'data', 'cbb_combine', 'anthro.csv'))):
            comb[NM.key(r['name'])] = r
    except OSError: pass
    tk = {}
    for v in TB.load('nba').values():
        if not v.get('miss'): tk.setdefault(NM.key(v['name']), []).append(v)
    hs = {}
    try:
        for r in json.load(gzip.open(os.path.join(D.HERE, 'data', 'cbb_recruit_hist.json.gz')))['recruits']:
            hs.setdefault(NM.key(r['name']), []).append(r)
    except (OSError, ValueError): pass
    num = lambda x: float(x) if x not in (None, '', 'NA') else None
    def f(name, team, ht, wt, bt_hti):
        k = NM.key(name)
        c = comb.get(k)
        t = [v for v in tk.get(k, []) if NM.same_team(v.get('school') or '', team or '')]
        t = t[0] if len(t) == 1 else None
        h = hs.get(k, [])
        h = h[0] if len(h) == 1 and h[0]['cls'] >= SEASON - 6 else None
        e_ht = D.inches(str(ht).replace("' ", '-').replace('"', '')) if ht else None
        lst = e_ht or bt_hti
        if c and lst and num(c['HGT']) and abs(num(c['HGT']) + 1.17 - lst) > 3: c = None   # a namesake's combine row
        H, W = M.cbb(espn_ht=e_ht, bt_ht=bt_hti, tk_ht=t.get('ht') if t else None, hs_ht=h.get('ht') if h else None,
                     comb_ht=num(c['HGT']) if c else None, espn_wt=float(wt) if wt else None, tk_wt=t.get('wt') if t else None,
                     hs_wt=h.get('wt') if h else None, comb_wt=num(c['WGT']) if c else None,
                     comb_years=max(0.0, SEASON - 0.6 - int(c['year'])) if c else 0.0)
        if not H: return None, None, None
        mix = {k2: round(v, 2) for k2, v in sorted(H['mix'].items(), key=lambda kv: -kv[1])}
        if W: mix = {'ht': mix, 'wt': {k2: round(v, 2) for k2, v in sorted(W['mix'].items(), key=lambda kv: -kv[1])}}
        return round(H['v'], 2), round(W['v'], 1) if W else None, mix
    return f


def age_now(dob):
    """decimal age today, two places (17.43)"""
    t = time.gmtime()
    a = D.age_on(dob, t.tm_year, t.tm_mon, t.tm_mday) if dob else None
    return round(a, 2) if a else None
NEXT_YR = {'Fr': 'So', 'So': 'Jr', 'Jr': 'Sr', 'Sr': 'Sr'}
# the Barttorvik columns the FV model reads from a season (cbb_fit.py features and season_line), plus a few more it
# could take up (A/TO, the per-game lines); the prior keeps only these
KEEP = ['team', 'conf', 'yr', 'year', 'hti', 'role', 'rec', 'gp', 'mp', 'min_per', 'ortg', 'usg', 'ts', 'orb', 'drb', 'ast', 'to',
        'ftm', 'fta', 'ft', 'tpm', 'tpa', 'tp', 'twopa', 'blk', 'stl', 'ftr', 'porpag', 'ast_tov', 'rimm', 'rima', 'rim', 'dunkm', 'dunka',
        'dporpag', 'bpm', 'obpm', 'dbpm', 'treb_g', 'ast_g', 'pts_g', 'tpa100']


# Barttorvik's game rows (no header), in order
GCOLS = ['date', 'dtext', 'opstyle', 'quality', 'win1', 'opp', 'muid', 'win2', 'min', 'ortg', 'usg', 'efg', 'ts', 'orb', 'drb', 'ast',
         'to', 'dunkm', 'dunka', 'rimm', 'rima', 'midm', 'mida', 'twopm', 'twopa', 'tpm', 'tpa', 'ftm', 'fta', 'bpm_rd', 'obpm', 'dbpm',
         'bpm_net', 'pts', 'orb_n', 'drb_n', 'ast_n', 'tov', 'stl_n', 'blk_n', 'stl', 'blk', 'pf', 'poss', 'gbpm', 'sbpm', 'loc', 'team',
         'name', 'inches', 'cls', 'pid', 'year']
C = {k: i for i, k in enumerate(GCOLS)}
RECON = ['bpm', 'obpm', 'dbpm', 'porpag', 'dporpag', 'ortg']


def summed(rs, team_games):
    """a line to date from game rows: sums, rates weighted by the possessions they're rates of."""
    g = np.array([[r[C[k]] or 0 for k in ('min', 'poss', 'usg', 'ortg', 'to', 'orb', 'drb', 'ast', 'stl', 'blk', 'obpm', 'dbpm', 'gbpm')] for r in rs], float)
    mins, poss = g[:, 0], g[:, 1]
    on = mins / 40 * poss                       # team possessions while he was on the floor
    used = g[:, 2] / 100 * on                   # possessions he used
    wavg = lambda x, w: float((x * w).sum() / w.sum()) if w.sum() > 0 else 0.0
    s = lambda k: float(sum(r[C[k]] or 0 for r in rs))
    gp = sum(1 for r in rs if (r[C['min']] or 0) > 0)
    m = float(mins.sum())
    fga = s('twopa') + s('tpa')
    o = {'gp': gp, 'mp': m / max(1, gp), 'min_per': m / (40 * max(1, team_games)) * 100, 'usg': wavg(g[:, 2], on), 'ortg_g': wavg(g[:, 3], used),
         'to': wavg(g[:, 4], used), 'orb': wavg(g[:, 5], on), 'drb': wavg(g[:, 6], on), 'ast': wavg(g[:, 7], on), 'stl': wavg(g[:, 8], on),
         'blk': wavg(g[:, 9], on), 'ogb': wavg(g[:, 10], mins), 'dgb': wavg(g[:, 11], mins), 'gbpm': wavg(g[:, 12], mins),
         'ftm': s('ftm'), 'fta': s('fta'), 'tpm': s('tpm'), 'tpa': s('tpa'), 'twopm': s('twopm'), 'twopa': s('twopa'),
         'rimm': s('rimm'), 'rima': s('rima'), 'dunkm': s('dunkm'), 'dunka': s('dunka'), 'pts': s('pts'), 'on': float(on.sum())}
    o['ft'] = o['ftm'] / o['fta'] if o['fta'] else 0.0
    o['tp'] = o['tpm'] / o['tpa'] if o['tpa'] else 0.0
    o['ftr'] = o['fta'] / fga * 100 if fga else 0.0
    o['tpa100'] = o['tpa'] / o['on'] * 100 if o['on'] else 0.0
    o['rim'] = o['rimm'] / o['rima'] if o['rima'] else None
    o['pts_g'] = o['pts'] / max(1, gp); o['treb_g'] = (s('orb_n') + s('drb_n')) / max(1, gp); o['ast_g'] = s('ast_n') / max(1, gp)
    o['ts'] = o['pts'] / (2 * (fga + 0.44 * o['fta'])) * 100 if fga + o['fta'] else 0.0
    return o


def rx(o):
    """the regressors for the season-level numbers (BPM's box terms, PORPAG's ORtg x usage x minutes)."""
    u, r, mp = o['usg'], o['ortg_g'], o['min_per']
    return [1, o['ogb'], o['dgb'], u, r, o['to'], o['orb'], o['drb'], o['ast'], o['stl'], o['blk'], o['ftr'], o['tpa100'], o['tp'], o['ft'],
            (r - 88) * u / 100, (r - 88) * u * mp / 1e4, mp, o['ogb'] * mp / 100, o['dgb'] * mp / 100, o['stl'] * mp / 100,
            o['blk'] * mp / 100, o['drb'] * mp / 100]


def line(a, recon, meta):
    """a Barttorvik-shaped season line from a summed line."""
    x = np.array(rx(a))
    s = {k: v for k, v in a.items() if k in KEEP}
    for k in RECON: s[k] = float(x @ np.array(recon[k]['w']))
    for k in ('team', 'conf', 'yr', 'hti', 'role', 'rec', 'year'): s[k] = meta.get(k)
    return s


def next_career(cc, line, gp_full=None):
    """career cc (its last season the board season, still unplayed) with that season's line to date filled in and
    next season's board row after it: what next preseason's board would read if the season ended on this line."""
    *prev, srow = cc['seasons']
    s = dict(srow)
    for k in KEEP:
        if k in line and k not in ('year', 'yr', 'team', 'hti', 'rec'): s[k] = line[k]
    if line.get('role'): s['role'] = line['role']
    if line.get('conf'): s['conf'] = line['conf']
    if gp_full and s.get('gp'): s['gp'] = max(s['gp'], gp_full)
    nxt = {'year': s['year'] + 1, 'team': s['team'], 'conf': s.get('conf'), 'yr': NEXT_YR.get(s['yr'], 'Sr'), 'hti': s['hti'], 'rec': None, 'role': s.get('role')}
    return dict(cc, seasons=prev + [s, nxt])


def score(f, fit):
    """E[FV], P(NBA) and each driver's share for a feature dict, by the board's model (the same arithmetic as
    fetch_cbb.py's)."""
    m = fit['models']['newcomer' if f['newcomer'] else 'returner']
    mu, sd, W = np.array(m['mean']), np.array(m['sd']), [np.array(w) for w in m['w']]
    x = np.array([f.get(k) if f.get(k) is not None else np.nan for k in m['kept']], float)
    z = np.clip(np.nan_to_num((x - mu) / sd), -4, 4)
    top = m.get('topMean', F.TOP_MEAN)

    def ev(z):
        cs = [1 / (1 + math.exp(-max(-30, min(30, w[0] + w[1:] @ z)))) for w in W]
        ps = list(np.cumprod(cs))
        return ps[0], F.FLOOR + 10 * (ps[0] + ps[1] + ps[2]) + (top - 50) * ps[3]
    p, e = ev(z)
    # each driver's share over the average player, adding up to E[FV] - E[FV](average) (cbb_fit.ladder_parts)
    sh = F.ladder_parts(W, top, z)
    parts = [(k, float(sh[j]), x[j]) for j, k in enumerate(m['kept'])]
    return e, p, parts


def score_many(fs, fit, ladder=False):
    """E[FV] and P(NBA) for many feature dicts at once (the backtest); ladder: also the cumulative rung probabilities"""
    e = np.zeros(len(fs)); p = np.zeros(len(fs)); PP = np.zeros((len(fs), len(F.LADDER)))
    for grp in ('newcomer', 'returner'):
        ix = [i for i, f in enumerate(fs) if f['newcomer'] == (grp == 'newcomer')]
        if not ix: continue
        m = fit['models'][grp]
        X = np.array([[fs[i].get(k) if fs[i].get(k) is not None else np.nan for k in m['kept']] for i in ix], float)
        Z = np.clip(np.nan_to_num((X - np.array(m['mean'])) / np.array(m['sd'])), -4, 4)
        A = np.hstack([np.ones((len(Z), 1)), Z])
        P = np.cumprod(np.column_stack([1 / (1 + np.exp(-np.clip(A @ np.array(w), -30, 30))) for w in m['w']]), axis=1)
        e[ix] = F.FLOOR + 10 * (P[:, 0] + P[:, 1] + P[:, 2]) + (m.get('topMean', F.TOP_MEAN) - 50) * P[:, 3]
        p[ix] = P[:, 0]; PP[ix] = P
    return (e, p, PP) if ladder else (e, p)


def xbpm_of(f, fit):
    xb = fit['xbpm']['newcomer' if f['newcomer'] else 'returner']
    xx = np.array([f.get(k) if f.get(k) is not None else np.nan for k in xb['cols']], float)
    zz = np.clip(np.nan_to_num((xx - np.array(xb['mean'])) / np.array(xb['sd'])), -4, 4)
    return float(xb['w'][0] + np.array(xb['w'][1:]) @ zz)


_SHIFT = None
def xpm_now(ln, team):
    """ARKPM (rARKPM) to date for a live line: BPM plus his team's shift to its game totals (scripts/data/cbb_xpm_shift.json,
    written by the last cbb_tabs.py run); BPM when the team has no shift yet. xARKPM blends toward this."""
    global _SHIFT
    if _SHIFT is None:
        try:
            d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'cbb_xpm_shift.json')))
            _SHIFT = d['teams'] if d.get('season') == SEASON else {}
        except (OSError, ValueError, KeyError): _SHIFT = {}
    return ln['bpm'] + sum(_SHIFT.get(team) or (0.0, 0.0))


def weight(n, k):
    return n / (n + k) if n and n > 0 else 0.0


def pxn_of(pre, now, w, team_g, full_games):
    """pARKPM after this season (the board form's projection of next season: Transfer%, landing and the team builder are
    fit on it, scripts/cbb_market_fit.py rate()). pre = what the preseason board had (his pARKPM through last season, a
    newcomer's xARKPM), now = pARKPM on his career with this season's line (cbb_fit.features on next_career: pxpm2), w = the
    in-season weight of the line. The weight reaches 1 with the team's last game, where the number is the fit's own form.
    scripts/research/ctx_nov27/cbb (h1, h2): at season end against the xARKPM those models were served, next-season rARKPM
    RMSE 2.570 -> 2.443 (11/11 pairs, t 29.6), Transfer% held-out log loss .8988 -> .8862 (t 6.4, AUC .704 -> .725),
    landing top 10 15.3% -> 16.5% (t 7.5)"""
    if now is None: return pre
    if pre is None: return now
    w2 = 1 - (1 - w) * (1 - min(1.0, team_g / max(1.0, full_games)))
    return (1 - w2) * pre + w2 * now


# ---------------------------------------------------------------- the preseason board, frozen for the season
def pack(seasons):
    rnd = lambda v: round(v, 5) if isinstance(v, float) else v
    return [[rnd(s.get(k)) for k in KEEP] for s in seasons]


def write_prior(rows, cols, out):
    """fetch_cbb.py's hook: each board row with the career the model graded him on (data/cbb_prior.json)."""
    meta = []
    for r in rows:
        cc = r['cc']
        meta.append({'pid': r['c']['pid'] if r['c'] else None, 'key': r['p']['key'], 'bt': r['t'].get('bt'), 'dob': cc.get('dob'),
                     'rec': cc.get('rec'), 'seasons': pack(cc['seasons'])})
    import gzip
    with gzip.open(PRIOR, 'wt') as fh:
        json.dump({'asof': time.strftime('%Y-%m-%d'), 'season': SEASON, 'keep': KEEP, 'cols': cols, 'rows': out, 'careers': meta}, fh, separators=(',', ':'))


# ---------------------------------------------------------------- this season so far
def merge_ids(by_p, board):
    """one player whose games sit under two ids (Barttorvik's own id for the games in his file, another for the games
    filled from ESPN): his rows go under one id, the board's when it has either, so he is one line and not a board row
    plus an unboarded row (Isaiah Howard, Grambling: 1 + 4 games, Nov 2026). Same name key at the same team, and never
    two rows on one date (those are two players)."""
    by_nt = defaultdict(list)
    for pid, rs in by_p.items():
        g = max(rs, key=lambda g: g[C['date']])
        by_nt[(D.norm(g[C['name']]), g[C['team']])].append(pid)
    n = 0
    for pids in by_nt.values():
        if len(pids) < 2: continue
        dates = [g[C['date']] for p in pids for g in by_p[p]]
        if len(dates) != len(set(dates)): continue
        keep = next((p for p in pids if p in board), max(pids, key=lambda p: len(by_p[p])))
        for p in pids:
            if p != keep: by_p[keep].extend(by_p.pop(p)); n += 1
    if n: print(f'{n} ids merged into the same player\'s other id (same name and team, no shared game date)')
    return n


SNAP_COLS = ['team', 'conf', 'role', 'yr', 'gp'] + RECON


def usable(o, team, a):
    """his file's row can anchor the line: at his team, with every rebuilt number, and no more than a game past the logs"""
    return bool(o and o.get('gp') and o['team'] == team and all(o.get(k) is not None for k in RECON) and o['gp'] <= a['gp'] + 1)


def line_of(rs, a, o, team, dates, recon):
    """his season line to date, from one source every run: the line rebuilt from his games (BPM, PORPAG and ORtg by
    scripts/cbb_live_backtest.py's regression, the rest summed), with each rebuilt number moved onto Barttorvik's own
    by what his file says over the games it covers: his file's number plus the change the games since add to the rebuilt
    line (none when his file covers every game). o is his file's row, or the last one a run read (BT_LINES): runners
    often get a page instead of the file. The rebuilt line alone while he has no row at his team with these numbers
    (early on his file leaves BPM blank), or when his file has more than one game over the logs (before the opener it
    still holds last season's lines).
    Taking his file when it was within a game and the rebuilt line otherwise flipped grades between runs (Ethan Brown,
    Illinois: BPM 12.6 in his file, 16.6 rebuilt, FV 40 / 43 / 45). scripts/research/cbb_live_nov28 (source.py: his
    conference-only file as a part-season file, 2009-10 to 2025-26): grade RMSE against his full-season line .301
    rebuilt, .242 this way (t -2.06, 14/17 seasons)."""
    meta = {'team': team, 'conf': o['conf'] if o else None, 'role': o['role'] if o else None}
    ln = line(a, recon, meta)
    if not usable(o, team, a):
        return ln
    m = int(o['gp'])
    if m < a['gp']:
        sub, k = [], 0      # the games his file covers: the first m he played in (it lags the logs, it skips none)
        for g in rs:
            if k >= m: break
            sub.append(g); k += (g[C['min']] or 0) > 0
        cut = sub[-1][C['date']]
        ls = line(summed(sub, sum(1 for d, _ in dates if d <= cut) or 1), recon, meta)
        for k in RECON: ln[k] += o[k] - ls[k]
    else:
        for k in RECON: ln[k] = o[k]
    return ln


def logs_due(on=None):
    """True from three days after the day the calendar's "games" key reaches SEASON (Barttorvik's file has games on)"""
    import datetime as dt
    start = next((a for a, x in SEAS.entries('cbb', 'games') if x >= SEASON), None)
    if start is None:
        return False
    return SEAS._day(on) >= dt.date.fromisoformat(start) + dt.timedelta(days=3)


def season_to_date(prior):
    """Barttorvik's 2026-27 lines and game logs. Returns {pid: line}, {(name key, team): pid}, {team: games played}.
    Only players with a game this season count: before the opener the 2026-27 file still carries last season's lines."""
    adv = os.path.join(D.CACHE, 'bt', f'adv{SEASON}.csv')
    gz = os.path.join(D.CACHE, 'games', f'{SEASON}.json.gz')
    if not OFFLINE:
        D.fetch(f'https://barttorvik.com/getadvstats.php?year={SEASON}&csv=1', adv, 1)
        # Barttorvik sometimes answers GitHub's runners with an HTML page instead of the file: a good pull replaces the
        # cached file (kept between runs by the workflow's cache); a page never does, and then the games it lacks are
        # filled from ESPN's box scores in his row shape (scripts/cbb_espn_logs.py), so the board still moves
        import cbb_espn_logs as EL
        EL.pull(SEASON, gz, ua=D.UA, tries=2)
    try:
        import gzip
        games = json.load(gzip.open(gz))
    except Exception as e:
        # a missing file before the opener is expected; once games are on, a failed pull (Barttorvik's browser check,
        # an outage) fails the run so it shows in the Actions tab instead of leaving the board quietly stale
        # three days after the calendar's games date (data/seasons/cbb.json "games"), when logs are due
        if logs_due():
            sys.exit(f'no {SEASON - 1}-{SEASON % 100:02d} game logs from Barttorvik or ESPN ({e})')
        print('no game logs for this season yet:', e)
        return {}, {}, {}, None
    by_p, team_dates = defaultdict(list), defaultdict(set)
    for g in games:
        if g[C['year']] != SEASON: continue
        by_p[str(g[C['pid']])].append(g)
        team_dates[g[C['team']]].add((g[C['date']], g[C['muid']]))
    merge_ids(by_p, {str(m['pid']) for m in prior.get('careers', []) if m.get('pid')})
    tg = {t: len(v) for t, v in team_dates.items()}
    last = max((g[C['date']] for g in games), default=None)
    official = {r['pid']: r for r in D.load_bt(SEASON)} if os.path.exists(adv) and os.path.getsize(adv) > 1000 else {}
    try:
        snap = json.load(open(BT_LINES))
        snap = snap['rows'] if snap.get('season') == SEASON else {}
    except (OSError, ValueError, KeyError): snap = {}
    recon = json.load(open(LIVE_FIT))['recon']
    lines, keys = {}, {}
    for pid, rs in by_p.items():
        rs.sort(key=lambda g: g[C['date']])
        team = rs[-1][C['team']]
        a = summed(rs, tg.get(team, 1))
        if a['mp'] * a['gp'] <= 0: continue
        o = official.get(pid)
        if usable(o, team, a):
            snap[pid] = [o[c] for c in SNAP_COLS]
        elif pid in snap and snap[pid][0] == team:
            o = dict(zip(SNAP_COLS, snap[pid]))
        ln = line_of(rs, a, o, team, team_dates.get(team, ()), recon)
        # his class this season: Barttorvik's file, else his game rows (ESPN-filled rows carry none). Never guessed here:
        # a missing class used to read as Fr downstream, which put transfers and seniors on the true freshmen tab
        yr = (o or {}).get('yr') or rs[-1][C['cls']]
        ln['yr'] = yr if yr in NEXT_YR else None
        ln['n'] = a['mp'] * a['gp']
        ln['team_g'] = tg.get(team, 1)
        ln['name'] = rs[-1][C['name']]
        lines[pid] = ln
        keys[(D.norm(rs[-1][C['name']]), team)] = pid
    if official:
        json.dump({'season': SEASON, 'cols': SNAP_COLS, 'rows': dict(sorted(snap.items()))}, open(BT_LINES, 'w'), separators=(',', ':'))
    return lines, keys, tg, last



def repair_links(prior, ci):
    """the frozen preseason board's link errors, fixed where the live board reads them (fetch_cbb.py is locked after
    Nov 1 and its preseason caches are gone, so the board can't be rebuilt):
    - one Barttorvik career on two rows (fetch_cbb's name fallback for unplaced transfers didn't skip claimed careers:
      Grambling's Isaiah Howard graded on Iowa's): the row at the career's own school keeps it; the other is graded as
      a newcomer with no history and no recruiting grade;
    - a recruiting grade whose class is at or after the player's first college season (Kent State's Cameron Williams
      carried Duke's 247 No. 4 of 2026), or one shared by two or more same-name rows (name-only recruit matches: Devin Brown at
      Alabama A&M carried Notre Dame's): dropped, except on the row whose Barttorvik career carries a recruit rating (the highest), else the one
      row whose first season fits the class"""
    K = {k: i for i, k in enumerate(prior['keep'])}
    SVC = ('on3', 'on3rk', 'r247', 'rk247')
    had = {j for j, m in enumerate(prior['careers']) if m.get('rec')}
    by = defaultdict(list)
    for j, m in enumerate(prior['careers']):
        if m.get('pid'):
            by[m['pid']].append(j)
    fixed = 0
    for pid, js in by.items():
        if len(js) < 2:
            continue
        last = lambda j: next((q[K['team']] for q in reversed(prior['careers'][j]['seasons']) if q[K['year']] < SEASON), None)
        own = [j for j in js if prior['careers'][j].get('bt') and prior['careers'][j]['bt'] == last(j)]
        keepj = own[0] if own else js[0]
        for j in js:
            if j == keepj:
                continue
            m = prior['careers'][j]
            m['pid'], m['rec'], m['dob'] = None, None, None
            m['seasons'] = [q for q in m['seasons'] if q[K['year']] >= SEASON]
            fixed += 1
    import names as N
    held = defaultdict(set)
    for j, m in enumerate(prior['careers']):
        r = m.get('rec')
        if not r or not r.get('cls'):
            continue
        played = [q[K['year']] for q in m['seasons'] if q[K['year']] < SEASON]
        if played and r['cls'] >= min(played):
            m['rec'] = None; fixed += 1; continue
        nk = N.key(prior['rows'][j][ci['name']])
        for f in ('on3rk', 'rk247'):           # ranks tie (two 247 No. 372s), so the same name must hold it too
            if r.get(f):
                held[(nk, r['cls'], f, r[f])].add(j)
    def fits(j, r):            # a class C recruit plays first in C + 1 (C + 2 after a prep year)
        played = [q[K['year']] for q in prior['careers'][j]['seasons'] if q[K['year']] < SEASON]
        return r['cls'] >= SEASON - 2 if not played else min(played) - r['cls'] in (1, 2)
    drop = set()
    for k, js in held.items():
        if len(js) < 2:
            continue
        btr = {j: max([q[K['rec']] for q in prior['careers'][j]['seasons'] if q[K['rec']] is not None], default=None)
               for j in js}           # Barttorvik's own recruit rating on the career marks the real recruit
        hold = [j for j in js if btr[j] is not None]
        ok = [max(hold, key=btr.get)] if hold else [j for j in js if fits(j, prior['careers'][j]['rec'])]
        drop |= {j for j in js if not (len(ok) == 1 and j == ok[0])}
    for j in drop:
        prior['careers'][j]['rec'] = None; fixed += 1
    # the row's own recruit column (the scouting card's recruit line) follows the career: a grade dropped there was
    # still shown on the namesake's card (Colgate's Ethan Brown, a junior, read as Illinois' 2026 No. 197)
    if 'rec' in ci:
        for j, (row, m) in enumerate(zip(prior['rows'], prior['careers'])):
            r = row[ci['rec']]
            if j in had and not m.get('rec') and isinstance(r, dict) and any(r.get(k) for k in SVC):
                row[ci['rec']] = {k: v for k, v in r.items() if k == 'bt'} or None; fixed += 1
    print(f'preseason links repaired: {fixed}', flush=True)


def repair_teams(prior, ci, power=None, bt_names=None):
    """the frozen board's teams set against the live ranking (data/cbb_games.json power, every D-I school) and the games
    file's ESPN id -> Barttorvik name, by ESPN id. A school the preseason pull could not place at Barttorvik (UT Martin,
    Mississippi Valley State, West Florida) had no conference and its players never found their season lines; a school
    ESPN's team list leaves out (Lindenwood, Queens, Southern Indiana) had no players at all. Returns the schools with
    no row on the board, {Barttorvik name: (school, logo, conference)}, for unboarded()."""
    import gzip
    import cbb_espn_logs as EL
    import fetch_cbb as B
    if power is None:
        try: power = json.load(open(os.path.join(D.ROOT, 'data', 'cbb_games.json')))['power']
        except (OSError, ValueError, KeyError): power = []
    if bt_names is None:
        bt_names = EL.team_names(*[json.load(gzip.open(f)) for f in (EL.HIST, os.path.join(D.HERE, 'data', f'cbb_games_{SEASON}.json.gz')) if os.path.exists(f)])
    conf = {str(x['id']): x.get('conf') or None for x in power}
    K = {k: i for i, k in enumerate(prior['keep'])}
    seen, fixed = set(), set()
    for row, m in zip(prior['rows'], prior['careers']):
        t = (re.search(r'/(\d+)\.png', row[ci['logo']] or '') or [None, None])[1]
        seen.add(t)
        if not m.get('bt') and bt_names.get(t):
            m['bt'] = bt_names[t]; fixed.add(row[ci['team']])
        if not row[ci['conf']] and conf.get(t):
            row[ci['conf']] = conf[t]; fixed.add(row[ci['team']])
            for q in m['seasons']:
                if q[K['year']] == SEASON:
                    q[K['team']], q[K['conf']] = m.get('bt') or q[K['team']], conf[t]
    extra = {bt_names[t]: (x['t'], B.local_logo(x.get('logo')), x.get('conf') or None)
             for x in power for t in [str(x['id'])] if t not in seen and t in bt_names}
    if fixed or extra:
        print(f"schools placed from the live ranking: {', '.join(sorted(fixed)) or 'none'}; not on the preseason board: {', '.join(sorted(v[0] for v in extra.values())) or 'none'}", flush=True)
    return extra


def check_teams(rows, ci, nowi, power, least=5):
    """every school the ARK Ranking lists has players on the board, a conference and season lines once it has played 5"""
    by = defaultdict(list)
    for r in rows: by[(re.search(r'/(\d+)\.png', r[ci['logo']] or '') or [None, None])[1]].append(r)
    bad = []
    for x in power:
        rs = by.get(str(x['id']), [])
        if not rs: bad.append(f"{x['t']}: no players"); continue
        if any(not r[ci['conf']] for r in rs): bad.append(f"{x['t']}: no conference")
        if (x.get('g') or 0) >= 5 and sum(1 for r in rs if r[nowi]) < least: bad.append(f"{x['t']}: {sum(1 for r in rs if r[nowi])} season lines")
    return bad


def claim_lines(careers, names, lines, keys):
    """each board row's season line (a Barttorvik pid, or None), one line per row: first the rows whose own pid has a
    line at the row's team; then the name at the row's team (exact, then the shared matcher, scripts/names.py: Ant /
    Anthony Brown Jr.); a pid whose line is at another school is left to that school's row (one Barttorvik career sat
    on two rows, e.g. Colorado's and Montana's Josiah Sanders, and the wrong one took the line)"""
    import names as N
    out, used = [None] * len(careers), set()
    for i, m in enumerate(careers):
        ln = lines.get(m['pid'])
        if ln and (not m.get('bt') or ln['team'] == m['bt']) and m['pid'] not in used:
            out[i] = m['pid']; used.add(m['pid'])
    free = [{'pid': p, 'name': ln['name'], 'team': ln['team']} for p, ln in lines.items() if p not in used]
    idx = N.Matcher(free, name='name', team='team', pos=None, sport='basketball')
    for i, m in enumerate(careers):
        if out[i] is not None:
            continue
        pid = keys.get((m['key'], m['bt']))
        if pid is None or pid in used:
            hit = idx.find(names[i], m.get('bt'))[0] if m.get('bt') else None
            pid = hit['pid'] if hit and hit['team'] == m['bt'] else None
        if pid is not None and pid not in used:
            out[i] = pid; used.add(pid)
    # a row whose own pid has a line at another school that no row there claimed: his transfer, the board's team stale
    for i, m in enumerate(careers):
        if out[i] is None and m['pid'] in lines and m['pid'] not in used:
            out[i] = m['pid']; used.add(m['pid'])
    return out

def show_line(L, season_label, seasons):
    return {'season': season_label, 'team': L['team'], 'gp': int(L['gp'] or 0), 'mpg': round(L['mp'] or 0, 1),
            'ppg': round(L['pts_g'] or 0, 1) if L.get('pts_g') is not None else None, 'rpg': round(L['treb_g'] or 0, 1) if L.get('treb_g') is not None else None,
            'apg': round(L['ast_g'] or 0, 1) if L.get('ast_g') is not None else None,
            'bpm': round(L['bpm'] or 0, 1), 'obpm': round(L['obpm'] or 0, 1), 'dbpm': round(L['dbpm'] or 0, 1),
            'gbpm': round(L['gbpm'], 1) if L.get('gbpm') is not None else None,
            'ortg': round(L['ortg'] or 0, 1), 'usg': round(L['usg'] or 0, 1), 'ts': round(L['ts'] or 0, 1) if L.get('ts') is not None else None,
            'tp': round((L['tp'] or 0) * 100, 1), 'tpa': int(L['tpa'] or 0), 'ft': round((L['ft'] or 0) * 100, 1),
            'ast': round(L['ast'] or 0, 1), 'stl': round(L['stl'] or 0, 1), 'blk': round(L['blk'] or 0, 1), 'role': L.get('role'),
            'to': round(L['to'] or 0, 1), 'ftr': round(L['ftr'] or 0, 1), 'orb': round(L['orb'] or 0, 1),
            'drb': round(L['drb'] or 0, 1) if L.get('drb') is not None else None,
            'prpg': round((L['porpag'] or 0) * (L['min_per'] or 0) / 100, 1), 'conf': L.get('conf'), 'seasons': seasons,
            'yr': L.get('yr') if L.get('yr') in NEXT_YR else None}


POWER = {'ACC', 'B10', 'B12', 'SEC', 'BE'}
PROV = ['ht', 'wt', 'bmi', 'wt_known', 'elig', 'age_cls', 'rg_lrk', 'power', 'team8', 'newcomer']
PROV_LABEL = {'ht': 'height', 'wt': 'weight', 'bmi': 'BMI', 'wt_known': 'weight listed', 'elig': 'class', 'age_cls': 'age for class',
              'rg_lrk': 'recruiting rank', 'power': 'power conference', 'team8': "team's top-8 FV", 'newcomer': 'newcomer'}


def inches(h):
    try:
        a, b = re.findall(r'\d+', str(h))[:2]; return int(a) * 12 + int(b)      # 6' 4" (ESPN, the board) or 6-4
    except (ValueError, AttributeError):
        return None


def prov_fit(prior, ci, lam=5.0):
    """the provisional grade's drivers, calibrated on the board itself (the football board's ESPN backups, PR #268, are
    the template): a ridge of board FV less the 20 floor on what's known about a player with no D-I line to grade,
    among the board's low-information players (newcomers no recruiting service ranks, returners under 10% of minutes
    last season). Returns the model, its 5-fold R2 and the per-team inputs."""
    keep = prior['keep']
    team = defaultdict(list)
    G = lambda row: row[ci['fvg']] if 'fvg' in ci and row[ci['fvg']] is not None else row[ci['fvx']]   # the grade
    for row in prior['rows']:
        team[row[ci['team']]].append(G(row))
    team8 = {t: float(np.mean(sorted(v, reverse=True)[:8])) for t, v in team.items()}
    X, y, ages = [], [], defaultdict(list)
    for row, m in zip(prior['rows'], prior['careers']):
        cc = {'pid': m['pid'], 'name': row[ci['name']], 'dob': m['dob'], 'rec': m['rec'], 'seasons': [dict(zip(keep, q)) for q in m['seasons']]}
        f = F.features(cc, len(cc['seasons']) - 1)
        last = cc['seasons'][-2] if len(cc['seasons']) > 1 else None
        if not ((f['newcomer'] and not f.get('rated')) or (last and (last.get('min_per') or 0) < 10)):
            continue
        ht = inches(row[ci['ht']]) or f.get('ht') or 77
        wt = row[ci['wt']]
        if row[ci['age']]: ages[row[ci['elig']]].append(row[ci['age']])
        X.append({'ht': ht, 'wt': wt, 'elig': row[ci['elig']] or 1, 'age': row[ci['age']] or row[ci['ageEst']], 'rg_lrk': f['rg_lrk'],
                  'power': 1.0 if row[ci['conf']] in POWER else 0.0, 'team8': team8[row[ci['team']]], 'newcomer': 1.0 if f['newcomer'] else 0.0})
        y.append(G(row) - F.FLOOR)
    age_cls = {k: float(np.median(v)) for k, v in ages.items()}
    raw = lambda d: [d['ht'], d['wt'] or np.nan, 703 * d['wt'] / d['ht'] ** 2 if d['wt'] else np.nan, 1.0 if d['wt'] else 0.0, d['elig'],
                     (d['age'] or age_cls.get(d['elig'], 20.0)) - age_cls.get(d['elig'], 20.0), d['rg_lrk'], d['power'], d['team8'], d['newcomer']]
    R = np.array([raw(d) for d in X], float); y = np.array(y)
    mu, sd = np.nanmean(R, 0), np.nanstd(R, 0); sd[sd == 0] = 1
    Z = lambda R: np.nan_to_num((R - mu) / sd)
    A = np.column_stack([np.ones(len(y)), Z(R)])
    I = np.eye(A.shape[1]) * lam; I[0, 0] = 0
    fold, pred = np.random.RandomState(0).randint(0, 5, len(y)), np.zeros(len(y))
    for k in range(5):
        tr = fold != k
        pred[~tr] = A[~tr] @ np.linalg.solve(A[tr].T @ A[tr] + I, A[tr].T @ y[tr])
    r2 = 1 - float(((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum())
    w = np.linalg.solve(A.T @ A + I, A.T @ y)
    return {'w': w, 'mu': mu, 'sd': sd, 'raw': raw, 'Z': Z, 'r2': r2, 'n': len(y), 'team8': team8, 'age_cls': age_cls}


def espn_sizes(team_ids):
    """weight, age, class and height (inches) from ESPN's current rosters (a player added after the preseason pull):
    name key -> (wt, age, yr, ht)"""
    import fetch_cbb as B
    out = {}
    for tid in team_ids:
        try:
            d = B.espn_get(f'{B.ESPN}/teams/{tid}/roster', os.path.join(D.CACHE, 'espn', 'live', f'r{tid}-{time.strftime("%Y%m%d")}.json'))
        except Exception:
            continue
        for a in d.get('athletes', []):
            yr = B.CLS.get((a.get('experience') or {}).get('displayValue'))
            out[(tid, D.norm(a.get('displayName') or a.get('fullName') or ''))] = (a.get('weight'), a.get('age'), 'Sr' if yr == 'Gr' else yr, a.get('height'))
    return out


HIST = os.path.join(D.HERE, 'data', 'cbb_unboarded_hist.json.gz')


def unboarded_hist():
    """last season's D-I players the preseason board left off, with their careers (scripts/cbb_unboarded_hist.py):
    f(pid, name, age) -> career or None. By Barttorvik id; else by name through the shared matcher (ESPN-filled lines
    carry ESPN's ids), one player of that name only, his age within 1.5 years of the roster's when both are known."""
    import gzip
    import names as N
    try: H = json.load(gzip.open(HIST))
    except (OSError, ValueError): return lambda pid, name, age=None: None
    if H.get('season') != SEASON: return lambda pid, name, age=None: None
    keep, P = H['keep'], H['players']
    by_key = defaultdict(list)
    for p, c in P.items(): by_key[N.key(c['name'])].append(p)

    def f(pid, name, age=None):
        p = str(pid).split('.')[0]
        if p not in P or not N.same(P[p]['name'], name):
            c = by_key.get(N.key(name), [])
            if len(c) != 1: return None
            p = c[0]
            if age and P[p]['dob'] and abs(age_now(P[p]['dob']) - age) > 1.5: return None
        c = P[p]
        return {'pid': p, 'name': name, 'dob': c['dob'], 'rec': None, 'seasons': [dict(zip(keep, q)) for q in c['seasons']]}
    return f


def unboarded(lines, used, prior, ci, fit, lf, full_games, season_label, emap, extra=None):
    """players in this season's box scores the preseason board doesn't have (a walk-on, a mid-year arrival, a player
    ESPN's roster missed). Each starts at the 20 floor and takes the board-calibrated drivers we have on him (prov_fit:
    height, weight and BMI, class, age for class, Barttorvik's recruiting rank, conference, his team's top-8 FV): his
    provisional grade. As he plays, his line's grade by the board's own model (on the board's FV scale through emap,
    the boarded players' E[FV] -> FV) takes over by minutes, the same blend as everyone else. Placed on the board in FV
    order, but scored against it, never added to its pools, so no boarded player's grade moves. src 'bt'."""
    teams = dict(extra or {})      # the schools with no row on the preseason board (repair_teams)
    for row, m in zip(prior['rows'], prior['careers']):
        if m.get('bt') and m['bt'] not in teams:
            teams[m['bt']] = (row[ci['team']], row[ci['logo']], row[ci['conf']])
    todo = [(pid, ln) for pid, ln in lines.items() if pid not in used and ln.get('n') and (ln.get('gp') or 0) >= 3 and ln['team'] in teams]
    if not todo:
        return []
    pf = prov_fit(prior, ci)
    hist_of = unboarded_hist()
    dob_of = dob_lookup()
    tid = lambda logo: (re.search(r'/(\d+)\.png', logo or '') or [None, None])[1]
    sizes = espn_sizes({tid(teams[ln['team']][1]) for _, ln in todo} - {None})
    out = []
    for pid, ln in todo:
        tname, logo, conf = teams[ln['team']]
        wt, age, eyr, eht = sizes.get((tid(logo), D.norm(ln['name'])), (None, None, None, None))
        # class: Barttorvik's (the line), else ESPN's current roster; Fr only when neither source has him
        yr = ln.get('yr') if ln.get('yr') in NEXT_YR else eyr if eyr in NEXT_YR else 'Fr'
        elig = {'Fr': 1, 'So': 2, 'Jr': 3, 'Sr': 4}.get(yr, 1)
        hti = int(ln.get('hti') or eht or 77)   # ESPN box-score lines carry no height: the roster's, before the 6-5 default
        dob = dob_of(pid, ln['name'], tname, ln['team'])
        if dob: age = age_now(dob)
        age_est = None if exact_dob(dob) or age is None else age
        bt = ln.get('rec')
        d = {'ht': hti, 'wt': wt, 'elig': elig, 'age': age, 'rg_lrk': -math.log(min(round((100 - bt) / 0.2) + 1, 500)) if bt else -math.log(600),
             'power': 1.0 if conf in POWER else 0.0, 'team8': pf['team8'].get(tname, 20.0), 'newcomer': 1.0}
        z = pf['Z'](np.array([pf['raw'](d)], float))[0]
        contrib = pf['w'][1:] * z
        pre = max(float(F.FLOOR), F.FLOOR + float(pf['w'][0] + contrib.sum()))
        # this season's line, graded by the board's model as next preseason's board would see it
        srow = {'year': SEASON, 'team': ln['team'], 'conf': ln.get('conf') or conf, 'yr': yr, 'hti': hti, 'rec': bt, 'role': ln.get('role') or ROLE.predict(ln, hti)}
        cc = {'pid': pid, 'name': ln['name'], 'dob': dob, 'rec': None, 'seasons': [srow]}
        grp = 'newcomer'
        # a returner the October board left off (a senior granted another year): his D-I career, graded by the board's
        # returner model as every boarded returner, in place of the provisional drivers (Nov 19 2026; last season's such
        # players, preseason xBPM RMSE 4.26 as newcomers -> 2.70 on their careers, scripts/cbb_unboarded_hist.py --test)
        hc = hist_of(pid, ln['name'], age)
        if hc:
            last = hc['seasons'][-1]
            if not ln.get('hti') and last.get('hti'): hti = int(last['hti']); d['ht'] = hti; srow['hti'] = hti
            if ln.get('yr') not in NEXT_YR and eyr not in NEXT_YR:
                yr = NEXT_YR.get(last.get('yr'), 'Sr'); elig = {'Fr': 1, 'So': 2, 'Jr': 3, 'Sr': 4}.get(yr, 4); srow['yr'] = yr
            if not ln.get('role'): srow['role'] = last.get('role') or srow['role']
            dob = dob or hc['dob']
            if dob: age = age_now(dob)
            age_est = None if exact_dob(dob) or age is None else age
            cc = {'pid': pid, 'name': ln['name'], 'dob': dob, 'rec': None, 'seasons': hc['seasons'] + [srow]}
            grp = 'returner'
            f_pre = F.features(cc, len(cc['seasons']) - 1)
            pre = max(float(F.FLOOR), float(emap(score(f_pre, fit)[0])))
        proj = lf['now'][grp] == 'projected'
        gp_full = ln['gp'] * full_games / max(1, ln['team_g']) if proj and ln['team_g'] < full_games else None
        cn = next_career(cc, ln, gp_full)
        f_now = F.features(cn, len(cc['seasons']))
        e1, p1, parts1 = score(f_now, fit)
        w = weight(ln['n'], lf['k'][grp])
        fvx = (1 - w) * pre + w * emap(e1)
        # each input's move above the 20 floor: the provisional drivers, then this season's line pulling toward its own grade
        nan = float('nan')
        if hc:
            parts = [('last season', pre - F.FLOOR, nan)]
        else:
            parts = [('typical low-information player', float(pf['w'][0]), nan)]
            parts += [(PROV_LABEL[k], float(c), pf['raw'](d)[j]) for j, (k, c) in enumerate(zip(PROV, contrib)) if abs(c) >= 0.005]
            lift = pre - (F.FLOOR + float(pf['w'][0] + contrib.sum()))   # held at the 20 floor: the bars still add up to the grade
            if lift >= 0.005: parts += [('20 floor', lift, nan)]
        parts += [('this season', w * (emap(e1) - pre), nan)]
        kb = lf['kb'][grp]['k']
        xb0 = xbpm_of(F.features(cc, len(cc['seasons']) - 1), fit)
        xn = xpm_now(ln, tname)
        rate = (xb0 * kb + xn * ln['n']) / (kb + ln['n'])
        n_ros = (ln['mp'] or 0) * max(0.0, full_games - ln['team_g']) * min(1.0, ln['gp'] / max(1, ln['team_g']))
        row = [None] * len(prior['cols'])
        for c, v in (('name', ln['name']), ('team', tname), ('logo', logo), ('conf', conf), ('pos', 'G' if hti <= 76 else 'F' if hti <= 80 else 'C'),
                     ('cls', yr), ('elig', elig), ('ht', f'{hti // 12}\' {hti % 12}"'), ('wt', wt), ('age', None if age_est else age),
                     ('ageEst', round(age_est, 1) if age_est else None), ('new', 0 if hc else 1),
                     ('links', {'bt': f"https://barttorvik.com/playerstat.php?year={SEASON}&p={ln['name'].replace(' ', '%20')}&t={ln['team'].replace(' ', '%20')}"})):
            if c in ci: row[ci[c]] = v
        out.append({'row': row, 'e': e1, 'p': w * p1, 'parts': parts, 'fvx': max(float(F.FLOOR), min(80.0, fvx)), 'prov': pre,
                    'pxn': pxn_of(f_pre['pxpm2'] if hc and f_pre.get('pxpm2') is not None else xb0, f_now.get('pxpm2'), w, ln['team_g'], full_games),
                    'xbpm': (xn * ln['n'] + rate * n_ros) / (ln['n'] + n_ros) if ln['n'] + n_ros > 0 else rate,
                    'w': w, 'f': f_now, 'cc': cc, 'now': show_line(ln, season_label, len(cc['seasons']) if hc else 0), 'src': 'bt', 'seas': next_career(cc, ln)['seasons']})
    print(f"{len(out)} players in this season's box scores are not on the preseason board: graded from the 20 floor "
          f"(drivers fit on {pf['n']} low-information board players, 5-fold R2 {pf['r2']:.3f}), then on their lines")
    return out


def main():
    import fetch_cbb as B
    import gzip
    prior = json.load(gzip.open(PRIOR))
    fit = json.load(open(F.OUT))
    lf = json.load(open(LIVE_FIT))
    F.VALIDITY = fit.get('validity', 1.0)
    keep = prior['keep']
    cols = prior['cols']
    ci = {c: j for j, c in enumerate(cols)}
    repair_links(prior, ci)
    extra = repair_teams(prior, ci)
    lines, keys, tg, last = season_to_date(prior)
    # the team context the xBPM ridge reads (cbb_fit.set_context): this season's rosters are the board's rows
    F.set_context([{'pid': m['pid'], 'name': row[ci['name']], 'rec': m['rec'], 'seasons': [dict(zip(keep, q)) for q in m['seasons']]}
                   for row, m in zip(prior['rows'], prior['careers'])])
    if not lines and not (fit.get('boards') or {}).get('keep'):
        print('no games yet this season: the board stays the preseason board')
        return
    full_games = lf.get('fullGames', 31.0)
    season_label = f'{SEASON - 1}-{str(SEASON)[2:]}'
    recs, used = [], set()
    since = max(0.0, (time.time() - time.mktime(time.strptime(prior['asof'][:10], '%Y-%m-%d'))) / 86400 / 365.25)
    # badges (scripts/cbb_badges.py): from last college season, the line the preseason grade reads; shown, not in FV
    bdg = CBADGE.prior_badges(prior)
    dob_of = dob_lookup()
    pick = claim_lines(prior['careers'], [r[ci['name']] for r in prior['rows']], lines, keys)
    for row, m, bd, pid in zip(prior['rows'], prior['careers'], bdg, pick):
        # a birth date the preseason careers lacked feeds the same age terms a returner's has (the "now" grade's age)
        dob = dob_of(m['pid'], row[ci['name']], row[ci['team']], m.get('bt'), have=m['dob'])
        cc = {'pid': m['pid'], 'name': row[ci['name']], 'dob': dob, 'rec': m['rec'], 'seasons': [dict(zip(keep, s)) for s in m['seasons']]}
        if exact_dob(dob): row[ci['age']], row[ci['ageEst']] = age_now(dob), None
        elif dob: row[ci['age']], row[ci['ageEst']] = None, round(age_now(D.dob_est(dob, cc['seasons'])), 1)
        elif row[ci['ageEst']] is not None: row[ci['ageEst']] = round(row[ci['ageEst']] + since, 1)      # his class's median age on the preseason board's day, moved to today
        i = len(cc['seasons']) - 1
        f_pre = F.features(cc, i)
        e0, p0, parts0 = score(f_pre, fit)
        xb0 = xbpm_of(f_pre, fit)
        ln = lines.get(pid) if pid else None
        px0 = xb0 if f_pre['newcomer'] or f_pre.get('pxpm2') is None else f_pre['pxpm2']
        rec = {'row': list(row), 'e': e0, 'e_pre': e0, 'p': p0, 'parts': parts0, 'xbpm': xb0, 'xb0': xb0, 'w': 0.0, 'f': f_pre, 'cc': cc, 'now': None, 'bdg': bd,
               'seas': cc['seasons'], 'pxn': px0}
        if ln:
            used.add(pid)
            if not ln.get('role'):
                # Barttorvik's role from his season file, else his last one, else from the line's box rates and height (scripts/cbb_role.py):
                # CI rebuilds every line from game logs, and with no role a freshman was scored as a wing
                ln = dict(ln, role=next((x.get('role') for x in reversed(cc['seasons']) if x.get('role')), None) or ROLE.predict(ln, cc['seasons'][-1].get('hti')))
            grp = 'newcomer' if f_pre['newcomer'] else 'returner'
            proj = lf['now'][grp] == 'projected'
            gp_full = ln['gp'] * full_games / max(1, ln['team_g']) if proj and ln['team_g'] < full_games else None
            cn = next_career(cc, ln, gp_full)
            f_now = F.features(cn, i + 1)
            e1, p1, parts1 = score(f_now, fit)
            w = weight(ln['n'], lf['k'][grp])
            mix = defaultdict(lambda: [0.0, None])
            for k, v, x in parts0: mix[k][0] += (1 - w) * v; mix[k][1] = x
            for k, v, x in parts1: mix[k][0] += w * v; mix[k][1] = x       # the driver's value now: this season's
            kb = lf['kb'][grp]['k']
            xn = xpm_now(ln, row[ci['team']])
            rate = (xb0 * kb + xn * ln['n']) / (kb + ln['n'])
            # rest-of-season minutes at least kb: a deep-bench line (0.2 min at BPM 490) otherwise weighs its own
            # few minutes as heavily as the shrunk rate and shows xARKPM +45
            n_ros = max(kb, (ln['mp'] or 0) * max(0.0, full_games - ln['team_g']) * min(1.0, ln['gp'] / max(1, ln['team_g'])))
            rec['seas'] = next_career(cc, ln)['seasons']   # npos reads minutes played, not the full-season projection
            rec.update(e=(1 - w) * e0 + w * e1, p=(1 - w) * p0 + w * p1, parts=[(k, v, x) for k, (v, x) in mix.items()],
                       xbpm=(xn * ln['n'] + rate * n_ros) / (ln['n'] + n_ros) if ln['n'] + n_ros > 0 else rate,
                       pxn=pxn_of(px0, f_now.get('pxpm2'), w, ln['team_g'], full_games),
                       w=w, f=f_now if w >= 0.5 else f_pre, now=show_line(ln, season_label, len(cc['seasons'])))
        recs.append(rec)
    # the board stage: where the draft boards have him (cbb_fit.board_stage), on top of the blended E[FV]
    lrs = F.live_consensus([(r['row'][ci['name']], r['row'][ci['team']]) for r in recs])
    for r, lr in zip(recs, lrs):
        e2, p2 = F.board_e(r['e'], lr, fit.get('boards'), live=True)
        if p2 is None: continue
        r['e_pre'] = F.board_e(r['e_pre'], lr, fit.get('boards'), live=True)[0]
        r['parts'] = list(r['parts']) + [('boards', e2 - r['e'], lr if lr is not None else float('nan'))]
        r['e'], r['p'] = e2, p2
    # the combine stage (scripts/cbb_combine.py): a tester's athletic numbers on top of the boards
    for r, c in zip(recs, CB.combine_terms([(r['row'][ci['name']], r['row'][ci['team']]) for r in recs], [r['row'][ci['pos']] for r in recs])):
        if c: r['e'] += c[0]; r['e_pre'] += c[0]; r['parts'] = list(r['parts']) + [('combine', c[0], c[1])]
    sc = np.array([r['e'] for r in recs])
    # one fixed map from E[FV] to FV (cbb_fit.emap_fit, Oct 26 2026): no longer the rank on this board
    fv, plus, fvx = F.live_grade(sc, fit)
    # fv0: the preseason grade under today's model (the same stages at weight 0), the breakouts tab's FV-up baseline
    fvx0 = F.live_grade(np.array([r['e_pre'] for r in recs]), fit)[2]
    for r, g0 in zip(recs, fvx0):
        row = r['row']
        r['fv0'] = FS.fv_of('cbb', at_mean('cbb', float(g0), cbb_z(row[ci['cls']], row[ci['new']], row[ci['pos']], float(g0))))
    # the season-end map (scripts/cbb_draftday.py end_map, Nov 3 2026): the preseason map left draft week's top 10 a
    # season 5.0 FV under what they became (-0.3 with it; MSE t -1.9, 3/5 folds; top-25 bias smaller 5/8 seasons); each
    # player's grade moves to it by his weight on this season
    # both maps refit on the live arithmetic (scripts/cbb_live_cal.py, Dec 2 2026): the two above left each board's top
    # 25 4.6 FV under what they became on Dec 1 (2010-16 boards, class held out; +0.2 with the refit)
    try: endm = (F.live_cal() or {}).get('end') or json.load(open(os.path.join(D.ROOT, 'data', 'cbb_end_map.json')))
    except (OSError, ValueError): endm = None
    if endm and fit.get('emap'):
        ws = np.array([r['w'] for r in recs])
        fvx = (1 - ws) * fvx + ws * F.grade_abs(sc, endm)[2]; fv = np.floor(fvx + 1e-9)
    for r, a, b, c in zip(recs, fv, plus, fvx): r['fv'], r['plus'], r['fvx'] = int(a), bool(b), round(float(c), 2)
    # the board's E[FV] -> FV, for players graded against it without joining it
    es = np.array([r['e'] for r in recs]); o = np.argsort(es)
    emap = lambda e: float(np.interp(e, es[o], fvx[o]))
    for r in unboarded(lines, used, prior, ci, fit, lf, full_games, season_label, emap, extra):
        r['fv'], r['plus'], r['fvx'] = int(math.floor(r['fvx'] + 1e-9)), False, round(r['fvx'], 2)
        recs.append(r)
    for r in recs:   # the headline at the mean outcome, the grade kept as fvg (fetch_cbb.restate)
        g = r['fvx']; row = r['row']
        m = at_mean('cbb', g, cbb_z(row[ci['cls']], row[ci['new']], row[ci['pos']], g))
        r['fvg'], r['fvx'], r['fv'], r['plus'] = g, round(m, 2), FS.fv_of('cbb', m), False
    recs.sort(key=lambda r: (-r['fvx'], -r['e']))
    posrk = Counter()
    # fvd: the FV outlook (scripts/fv_dist.py); fvg: the grade; bdg: badges; e: E[FV] after the stages (the FV inputs add up to it)
    # xb0: preseason xBPM under today's model (the breakouts tab's baseline, scripts/cbb_tabs.py)
    # npos: projected NBA position (scripts/cbb_nbapos.py, display only): odds at PG..C, expected position, change flag
    # pxn: pARKPM after this season (pxn_of), the market models' input
    add = [c for c in ('fvd', 'fvg', 'bdg', 'e', 'xb0', 'fv0', 'npos', 'mht', 'mwt', 'msrc', 'pxn') if c not in ci]
    meas = measurer()
    out_cols = cols + ['now', 'w', 'src'] + add
    out = []
    for k, r in enumerate(recs, 1):
        row = r['row']
        pos = row[ci['pos']]; posrk[pos] += 1
        L0 = row[ci['last']]
        L1 = r['now'] if r['now'] and r['w'] >= 0.5 else L0
        rep = B.report({'parts': r['parts'], 'cc': r['cc'], 'p': {'ht': row[ci['ht']], 'cls': row[ci['cls']], 'pos': pos}}, r['f'], L1 or r['now'])
        row[ci['ovr']], row[ci['posRank']], row[ci['fv']], row[ci['plus']], row[ci['fvx']] = k, posrk[pos], r['fv'], r['plus'], r['fvx']
        row[ci['nbaP']], row[ci['xbpm']] = round(r['p'], 4), round(r['xbpm'], 1)
        row[ci['parts']] = [[B.LABEL.get(k2, k2), round(float(v), 2), None if x is None or x != x else round(float(x), 3)] for k2, v, x in r['parts']]
        row[ci['report']] = rep
        fvd = fvd_of(fv_dist('cbb', r['fvg'], cbb_z(row[ci['cls']], row[ci['new']], pos, r['fvg'])))
        sz = r['cc']['seasons']
        bt_hti = next((q.get('hti') for q in reversed(sz) if q.get('year', SEASON) < SEASON and q.get('hti')), None)
        mht, mwt, msrc = meas(row[ci['name']], row[ci['team']], row[ci['ht']], row[ci['wt']], bt_hti)
        new = {'mht': mht, 'mwt': mwt, 'msrc': msrc, 'fvd': fvd, 'fvg': r['fvg'], 'bdg': r.get('bdg'), 'e': None if r.get('src') == 'bt' else round(float(r['e']), 2),
               'xb0': round(float(r['xb0']), 1) if r.get('xb0') is not None else None,
               'pxn': round(float(r['pxn']), 2) if r.get('pxn') is not None and r['pxn'] == r['pxn'] else None, 'npos': NPOS.describe(r['seas'], pos, row[ci['name']], row[ci['wt']]),
               'fv0': (r['fv'] if not r['w'] else r['fv0']) if r.get('fv0') is not None else None}
        for c in new:
            if c in ci: row[ci[c]] = new[c]
        out.append(row + [r['now'], round(r['w'], 3), r.get('src')] + [new[c] for c in add])
    played = sum(1 for r in recs if r['now'])
    try:
        for b in check_teams(out, ci, out_cols.index('now'), json.load(open(os.path.join(D.ROOT, 'data', 'cbb_games.json')))['power']): print('::warning::cbb board:', b)
    except (OSError, ValueError, KeyError): pass
    path = os.path.join(D.ROOT, 'static', 'data', 'cbb-all.json')
    body = json.dumps({'cols': out_cols, 'rows': out}, separators=(',', ':'))
    if os.path.exists(path) and open(path).read() == body:
        print('no new games: the board is unchanged'); return
    open(path, 'w').write(body)
    import rookies             # the true freshmen tab reads this board: rebuild it with every board write
    rookies.cbb()
    if not played:
        # the preseason summary's top 30 and tier counts follow the regraded headline (the mean), not a stale grade
        sp = os.path.join(D.ROOT, 'data', 'cbb.json')
        if os.path.exists(sp):
            S = json.load(open(sp))
            S['tiers'] = {str(k): v for k, v in sorted(Counter(r['fv'] for r in recs).items(), reverse=True)}
            S['top'] = [[o[ci['name']], o[ci['team']], o[ci['fv']], o[ci['plus']]] for o in out[:30]]
            json.dump(S, open(sp, 'w'), indent=1)
        print('no games yet: the preseason board, regraded'); return
    # the in-season summary sits in its own file: data/cbb.json stays fetch_cbb.py's (preseason) and isn't rewritten daily
    tiers = Counter(r['fv'] for r in recs)
    json.dump({'asof': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'through': f'{last[:4]}-{last[4:6]}-{last[6:]}' if last else None, 'played': played,
               'population': len(recs), 'tiers': {str(k): v for k, v in sorted(tiers.items(), reverse=True)},
               'top': [[o[ci['name']], o[ci['team']], o[ci['fv']]] for o in out[:30]], 'k': lf['k'], 'kb': {g: v['k'] for g, v in lf['kb'].items()},
               'now': lf['now'], 'byDate': lf['byDate'], 'careers': lf['careers'], 'seasons': lf['seasons']},
              open(os.path.join(D.ROOT, 'data', 'cbb_live.json'), 'w'), indent=1)
    print(f'{played} of {len(recs)} players have played; games through {last}')
    wi = out_cols.index('w')
    for o in out[:20]:
        print(f"{o[ci['ovr']]:3d} {o[ci['name']]:24s} {o[ci['team']]:18s} FV {o[ci['fv']]} w {o[wi]:.2f} NBA {o[ci['nbaP']]:.2f} xARKPM {o[ci['xbpm']]}")


if __name__ == '__main__':
    main()
