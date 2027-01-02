# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NBA ARKPM leaderboard for the NBA ARKBOARD (static/data/nba-xpm/<season>.json, data/nba_xpm.json).

ARKPM is the board's NBA impact metric: 50/50 databallr DPM + Basketball-Reference BPM, offense and defense blended
the same way (O-ARKPM = .5 ODPM + .5 OBPM, D-ARKPM = .5 DDPM + .5 DBPM; BPM alone where a player has no DPM row). The
College Basketball ARKBOARD grades prospects on peak ARKPM, and the ARKPM test (project files cbb/xpm/README.md: 480
team-seasons 2011-26, forward + leave-one-season-out) found nothing that tracks team margin or wins better.
VORA is wins over replacement on ARKPM: .030 x (ARKPM + 1.4) x MP / 48. Both constants are fit to NBA wins (project files
cbb/vorx/README.md, 480 team-seasons 2011-26): replacement is what freely available players produce (-1.4, not
bbref's -2.0) and a point of ARKPM over a season's minutes is worth 2.46 wins per 82 games (not 2.7); each beat the old
value on held-out seasons.

  python3 scripts/nba_xpm.py 2010 2026     # seasons from..to (end year: 2026 = 2025-26)
  python3 scripts/nba_xpm.py --current     # the season in progress, for the daily refresh
  python3 scripts/nba_xpm.py --shrink      # recompute pARKPM (sxpm, PXPM_*), its spread (sxsd) and the Nov 4 shrink (sx0) in every published file
  python3 scripts/nba_xpm.py --team [season ...] # add the team-adjusted rARKPM (txpm) to published files
  python3 scripts/nba_xpm.py --badges      # recompute the predictive badges (bdg, scripts/nba_badges.py) in every published file

Inputs: bbref's advanced and totals tables, fetched into scripts/.cache/nba/adv_<season>.html and tot_<season>.html (refetched for the current
season); DPM from scripts/.cache/cbb/dpm/<season>.json (node scripts/cbb_dpm.mjs <season>). A season with no
DPM file keeps the DPM already in its published file, or goes out BPM-only. Stdlib only."""
import datetime as dt, html, json, math, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import names as NM

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
CACHE = os.path.join(ROOT, 'scripts', '.cache', 'nba')
DPM = os.path.join(ROOT, 'scripts', '.cache', 'cbb', 'dpm')
OUT = os.path.join(ROOT, 'static', 'data', 'nba-xpm')
INDEX = os.path.join(ROOT, 'data', 'nba_xpm.json')
VORX_K, VORX_REP = 0.030, -1.4                   # win% per point of team net; replacement-level ARKPM
# shrunk ARKPM (the board's ARKPM column): raw ARKPM pulled toward a role mean by minutes, w = MP / (MP + SHRINK_K), the
# role mean = MU0 + MU1 x ln(1 + MP82 / 100) per side (MP82: minutes on an 82-game pace). Fit Oct 31 2026 on next-season
# ARKPM 2011-26 (players with 250+ MP next season, weighted by those minutes), the same values picked in all 15
# leave-one-season-out folds: held-out RMSE 1.26 vs 1.59 raw (under 100 MP 1.7 vs 7.3). An odd/even-game split of
# box ARKPM 2014-26 agrees (k 200-300, mean near -1). Display only: game models and the CBB board read raw xpm.
# Nov 4 2026 (scripts/nba_xpm_wave2_research.py): the mean moves toward the player's Marcel prior (prior_xpm) by
# r = H / (H + SHRINK_H0), H = MP the season before + .5 x MP two before; k 600. Every fold picks (1000, 600): held-out
# RMSE 1.235 vs 1.259 (t -4.6, 12/15 seasons), better at every minutes band and on the top 25.
SHRINK_K = 600                                  # the Nov 4 shrink (shrink()): awards and breakout read it as sx0 / sdx0
SHRINK_H0 = 1000
SHRINK_MU = {'o': (-0.75, 0.375), 'd': (-0.25, 0.125)}
# pARKPM (Nov 24 2026, scripts/nba_pxpm_research.py -> data/nba_pxpm_research.json): next season's ARKPM, per side
#   (PXPM_K x role mean + sum_j w_j MP_j x XPM_j) / (PXPM_K + sum_j w_j MP_j) + aging curve to next season's age,
#   j = this season and the two before, w = 1 / .35 / .1; role mean = a + b ln(1 + MP82 / 100) (-2 + 1 x ln, split 3:1 O/D).
#   Picked by next-season player RMSE, leave one season out (2011-26): 1.187 vs 1.238 for the Nov 4 shrink (t -7.3,
#   14/15); team net n+1 R2 .654 held out vs .619 (rARKPM .640, BPM .644).
PXPM_K, PXPM_W, PXPM_AGE = 200, (1.0, 0.35, 0.1), 1.0
PXPM_MU = {'o': (-1.5, 0.75), 'd': (-0.5, 0.25)}
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36'


def current_season(today=None):
    """the NBA season on a day from the season calendar (data/seasons/nba.json "season"; 2026-27 is 2027 from
    October); days the calendar does not cover keep the October rule"""
    t = today or dt.date.today()
    import season as SEAS
    s = SEAS.covered('nba', 'season', t)
    return int(s) if s is not None else (t.year + 1 if t.month >= 10 else t.year)


def fetch(season, fresh, table='advanced'):
    """bbref's season table: advanced (ARKPM's BPM) or totals (the badges' shooting lines)"""
    os.makedirs(CACHE, exist_ok=True)
    fn = os.path.join(CACHE, f"{ {'advanced': 'adv', 'totals': 'tot', '': 'lg'}[table]}_{season}.html")
    if not fresh and os.path.exists(fn) and os.path.getsize(fn) > 50000:
        return open(fn, encoding='utf-8').read()
    url = f"https://www.basketball-reference.com/leagues/NBA_{season}{'_' + table if table else ''}.html"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            h = urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
            open(fn, 'w', encoding='utf-8').write(h)
            time.sleep(4)                                   # bbref allows about 20 requests a minute
            return h
        except urllib.error.HTTPError as e:
            if e.code == 404: return ''                     # no page before the season's first game
            print(season, 'bbref', e, flush=True); time.sleep(20 * (attempt + 1))
        except Exception as e:
            print(season, 'bbref', e, flush=True); time.sleep(20 * (attempt + 1))
    return ''


def cell(s):
    return html.unescape(re.sub(r'<[^>]+>', '', s)).strip()


def num(s):
    try: return float(s)
    except (TypeError, ValueError): return None


def parse(h):
    """one row per player-season: the TOT/2TM row for traded players, with the teams in order"""
    tb = re.search(r'<table[^>]*id="advanced"[^>]*>(.*?)</table>', h, re.S)
    if not tb: return []
    out, by = [], {}
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', tb.group(1), re.S):
        c = dict((k, v) for k, v in re.findall(r'data-stat="([^"]+)"[^>]*>(.*?)</t[dh]>', tr, re.S))
        name = c.get('name_display', c.get('player'))
        pid = re.search(r'/players/\w/(\w+)\.html', name or '')
        if not pid: continue
        pid = pid.group(1)
        tm = cell(c.get('team_name_abbr', c.get('team_id', '')))
        r = {'id': pid, 'n': cell(name).rstrip('*'), 'tm': tm, 'pos': cell(c.get('pos', '')).split('-')[0],
             'age': num(cell(c.get('age', ''))), 'g': num(cell(c.get('games', c.get('g', '')))),
             'mp': num(cell(c.get('mp', ''))), 'obpm': num(cell(c.get('obpm', ''))),
             'dbpm': num(cell(c.get('dbpm', ''))), 'bpm': num(cell(c.get('bpm', '')))}
        if pid in by:                                       # a stint after the TOT row: collect its team and minutes
            if re.match(r'^(TOT|\dTM)$', by[pid]['tm']) or by[pid].get('tms'):
                by[pid].setdefault('tms', []).append(tm); by[pid].setdefault('st', []).append((tm, r['mp'] or 0))
            continue
        by[pid] = r; out.append(r)
    for r in out:
        if r.get('tms'): r['tm'] = '/'.join(r.pop('tms'))
        else: r['st'] = [(r['tm'], r['mp'] or 0)]
    return [r for r in out if r['mp']]                      # BPM is blank in the first games of a season: build() falls back to a prior


def norm(n):
    """a player's name key, shared by every sport (scripts/names.py): accents, punctuation, suffixes, aliases"""
    return NM.key(n)


# databallr and Basketball-Reference spell a few franchises differently
TEAM = {'BRK': 'BKN', 'PHO': 'PHX', 'CHO': 'CHA', 'NOH': 'NOP', 'NOK': 'NOP', 'NJN': 'BKN', 'GS': 'GSW', 'NY': 'NYK', 'SA': 'SAS',
        'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS'}


def tm_set(tm): return frozenset(TEAM.get(t, t) for t in str(tm or '').split('/'))


def load_dpm(season, prev):
    """a lookup (name, bbref team string) -> (dpm, odpm, ddpm) or None, and the source label"""
    fn = os.path.join(DPM, f'{season}.json')
    # databallr's page shows last season before opening night: only rows for this season count
    rows = [r for r in json.load(open(fn)) if r.get('season', season) == season] if os.path.exists(fn) else []
    if rows:
        # the shared matcher: the exact name (on his team when two players share it), else a spelling that fits on
        # one of his teams (Ron / Ronald Holland, KJ Martin / Kenyon Martin Jr.)
        m = NM.Matcher(rows, name='name', team='team', pos=None, sport='basketball',
                       team_eq=lambda want, have: TEAM.get(have, have) in want)
        def get(name, tm, pid=None):
            r, _ = m.find(name, tm_set(tm))
            return (r['dpm'], r['odpm'], r['ddpm']) if r else None
        return get, 'databallr'
    if prev:                                                             # keep what the published file had
        d = {p['id']: (p['dpm'], p['odpm'], p['ddpm']) for p in prev['players'] if p.get('dpm') is not None}
        return (lambda name, tm, pid=None: d.get(pid)), prev.get('dpmSrc')
    return (lambda name, tm, pid=None: None), None


def team_ratings(season, fresh=False):
    """team abbr -> (ORtg, DRtg) from bbref's season page (advanced team table)"""
    h = fetch(season, fresh, '')
    i = h.find('id="advanced-team"')
    if i < 0: return {}
    out = {}
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', h[i:].split('</table>')[0], re.S):
        c = dict(re.findall(r'data-stat="([^"]+)"[^>]*>(.*?)</t[dh]>', tr, re.S))
        t = re.search(r'/teams/(\w+)/', c.get('team', ''))
        o, d = num(cell(c.get('off_rtg', ''))), num(cell(c.get('def_rtg', '')))
        if t and o is not None and d is not None: out[t.group(1)] = (o, d)
    return out


NODPM_K = 250                                    # minutes of the low-minute mean a BPM-only row carries (nodpm())


def nodpm(players):
    """A row DPM has no line for (most are a few minutes) used to take BPM alone, and a 20-minute BPM can read +/-20.
    Under 500 minutes it is now shrunk toward the mean blend of the under-500-minute players with both lines by NODPM_K
    minutes, on each side (a regular with no DPM line keeps his BPM). scripts/nba_side_research.py --nodpm (Nov 29 2026): next-season team net R2 .640 -> .663 over the nine
    pairs, offense .627 -> .657, defense .407 -> .414, next-season player r .786 -> .829; any K from 100 up reads the same."""
    both = [p for p in players if not p.get('pr') and p.get('dpm') is not None and p.get('bpm') is not None and p['mp'] < 500]
    if len(both) < 20: return
    fo = sum(.5 * p['odpm'] + .5 * p['obpm'] for p in both) / len(both); fd = sum(.5 * p['ddpm'] + .5 * p['dbpm'] for p in both) / len(both)
    for p in players:
        if p.get('pr') or p.get('dpm') is not None or p.get('bpm') is None or p['mp'] >= 500: continue
        o = (p['mp'] * p['obpm'] + NODPM_K * fo) / (p['mp'] + NODPM_K); d = (p['mp'] * p['dbpm'] + NODPM_K * fd) / (p['mp'] + NODPM_K)
        p['oxpm'], p['dxpm'], p['xpm'] = r1(o), r1(d), r1(o + d)
        p['vorx'] = round(VORX_K * (p['xpm'] - VORX_REP) * p['mp'] / 48, 2)


ROLE_B, ROLE_K = 0.4, 250                        # D-ARKPM's minutes-a-game term (role_d())


def role_d(players):
    """id -> the defensive role term: ROLE_B x z(minutes a game, by minutes over the season) x mp / (mp + ROLE_K). The box
    blend and an even team adjustment hand the regulars too little of the team's defense: with the term in before the
    team adjustment, next-season team defense R2 .411 -> .448 over the nine pairs (7 of 9) and team net .668 -> .676
    (scripts/research/dxpm_nov30/round4.py, Nov 30 2026). Picked on the other eight pairs b came out .7 to 1.0 (.458); .4 ships,
    half of it, which keeps most of the gain and leaves the defensive leaders a list of defenders. His own defensive
    on-off did nothing (round3.py) and the same term on offense did nothing, so offense has none. pARKPM reads the blend
    without it."""
    q = [p for p in players if not p.get('pr') and p.get('dxpm') is not None and p.get('mp')]
    w = sum(p['mp'] for p in q)
    if len(q) < 50 or not w: return {}
    x = {p['id']: p['mp'] / max(p.get('g') or 1, 1) for p in q}
    mu = sum(x[p['id']] * p['mp'] for p in q) / w; sd = (sum((x[p['id']] - mu) ** 2 * p['mp'] for p in q) / w) ** .5
    return {p['id']: ROLE_B * (x[p['id']] - mu) / sd * p['mp'] / (p['mp'] + ROLE_K) for p in q} if sd else {}


_CR = {}


def credit(season, pid):
    """[offense, defense] of ARKPM's lineup layer for a player's season (data/nba_credit.json, written by
    scripts/nba_credit.py from that season's lineup stints; Noah's call, Dec 23 2026: next-season team net R2 .6765 to
    .6881, 9 of 9 pairs). None with no file or no row."""
    if 'J' not in _CR:
        fn = os.path.join(ROOT, 'data', 'nba_credit.json')
        _CR['J'] = json.load(open(fn))['seasons'] if os.path.exists(fn) else {}
    return (_CR['J'].get(str(season)) or {}).get(pid)


def nolayer(p):
    """(O-ARKPM, D-ARKPM, ARKPM) before the lineup layer: what a model reads when the layered number failed its gate"""
    return tuple(p['t0']) if p.get('t0') else (p.get('toxpm'), p.get('tdxpm'), p.get('txpm'))


def nolayer_vorx(p):
    """VORA on ARKPM before the lineup layer"""
    x = nolayer(p)[2]
    return p.get('vorx') if x is None or p.get('xpm') is None else round(VORX_K * (x - VORX_REP) * p['mp'] / 48, 2)


def layer(p, season):
    """ARKPM's sides with the lineup layer in (`tw`), the number before it kept in `t0`, then VORA. Safe to run again."""
    o, d, x = nolayer(p); w = credit(season, p['id']) if x is not None else None
    if w: p['t0'], p['tw'] = [o, d, x], w; p['toxpm'], p['tdxpm'], p['txpm'] = r1(o + w[0]), r1(d + w[1]), r1(x + w[0] + w[1])
    elif p.get('t0'): p['toxpm'], p['tdxpm'], p['txpm'] = p.pop('t0'); p.pop('tw', None)
    vorx(p)


def team_adj(players, stints, rat, season=None):
    """rARKPM's team adjustment (as BPM's): every player on a team moves by the same amount per side so the team's
    minutes-weighted O-ARKPM x 5 equals its ORtg over the league's and D-ARKPM x 5 the league's DRtg less its own; a
    mover takes his stints' adjustments weighted by minutes. Adds txpm / toxpm / tdxpm (the board's rARKPM). Research:
    scripts/nba_rxpm_research.py (same-season team net R2 .963 -> 1.000 by construction; next-season .640 -> .648)"""
    if not rat: return
    lo = sum(o for o, d in rat.values()) / len(rat); ld = sum(d for o, d in rat.values()) / len(rat)
    mp, so, sd = {}, {}, {}; ro = role_d(players); dx = lambda p: p['dxpm'] + ro.get(p['id'], 0.0)
    for p in players:
        for t, m in stints.get(p['id'], [(p['tm'], p['mp'])]):
            mp[t] = mp.get(t, 0) + m; so[t] = so.get(t, 0) + m * p['oxpm']; sd[t] = sd.get(t, 0) + m * dx(p)
    adj = {t: ((rat[t][0] - lo) / 5 - so[t] / mp[t], (ld - rat[t][1]) / 5 - sd[t] / mp[t]) for t in mp if t in rat and mp[t]}
    for p in players:
        st = [(adj[t], m) for t, m in stints.get(p['id'], [(p['tm'], p['mp'])]) if t in adj and m]
        w = sum(m for _, m in st)
        if not w or p.get('oxpm') is None: continue
        ao, ad = (sum(a[i] * m for a, m in st) / w for i in (0, 1))
        p.pop('t0', None); p.pop('tw', None)
        p['toxpm'], p['tdxpm'] = r1(p['oxpm'] + ao), r1(dx(p) + ad); p['txpm'] = r1(p['oxpm'] + ao + dx(p) + ad)
    for p in players: layer(p, season)


def vorx(p):
    """VORA on the team-adjusted rARKPM (txpm; the box blend where there is none), vorx0 on the box blend (what the award,
    xAAV and G League call-up fits were trained on). Nov 24 2026 (scripts/nba_vorx_research.py): same-season team W% R2
    .927 -> .938, next-season W% .682 -> .679 (per season t -.25, 5/12: a tie); slope .0296 a point (K .030 holds),
    fringe players' adjustment -.05 (replacement -1.4 holds)"""
    x = p.get('txpm') if p.get('txpm') is not None else p.get('xpm')
    if p.get('xpm') is None: return
    p['vorx'] = round(VORX_K * (x - VORX_REP) * p['mp'] / 48, 2)
    p['vorx0'] = round(VORX_K * (p['xpm'] - VORX_REP) * p['mp'] / 48, 2)


def reteam(seasons=None):
    """add the team-adjusted rARKPM to published season files (refetches bbref's advanced + season pages if not cached)"""
    for f in sorted(os.listdir(OUT)):
        if not f.endswith('.json'): continue
        fn = os.path.join(OUT, f); d = json.load(open(fn))
        if seasons and d['season'] not in seasons: continue
        rows = parse(fetch(d['season'], False))
        st = {r['id']: r['st'] for r in rows}
        nodpm(d['players'])
        team_adj(d['players'], st, team_ratings(d['season'], False), d['season'])
        json.dump(d, open(fn, 'w'), separators=(',', ':'))
        print(f, sum(1 for p in d['players'] if p.get('txpm') is not None), 'of', len(d['players']), flush=True)


def r1(x): return None if x is None else round(x, 1)


def prior_xpm(season, n0=600.0, rook=-2.0, w2=0.5):
    """each player's (xpm, oxpm, dxpm) before his season has a BPM or DPM: the two seasons before (the board's files), minutes-weighted,
    the older at w2, shrunk toward a newcomer's level with n0 minutes (the game model's prior, scripts/nba_games.values).
    A player back from a lost season (Haliburton 2026-27) takes his last two healthy seasons, aged, less the return
    discount (nba_games.ret_value; scripts/nba_returners_research.py)"""
    import nba_games as N
    old = {}
    for k in (1, 2, 3, 4):
        fn = os.path.join(OUT, f'{season - k}.json')
        if not os.path.exists(fn): continue
        for p in json.load(open(fn))['players']:
            if p.get('xpm') is None or p.get('pr'): continue
            old.setdefault(p['id'], [None] * 4)[k - 1] = (p['xpm'], p['mp'], None, p.get('age'), p['oxpm'], p['dxpm'])
    cv, disc = N.aging_curve(season), N.returner_disc(season, n0, rook)
    def get(pid):
        h = old.get(pid) or [None] * 4
        ret = N.returner(h)
        if ret:                                             # o and d: shrunk on the same rows, the aging and discount split evenly
            v, x = N.ret_value(h, n0, rook, cv, disc), N.shrunk(ret[0], n0, rook)[0]
            return (v,) + tuple(N.shrunk([(r and (r[i], r[1]), w) for r, w in ret[0]], n0, rook / 2)[0] + (v - x) / 2 for i in (4, 5))
        v = [(w * r[1], r[0], r[4], r[5]) for r, w in ((h[0], 1.0), (h[1], w2)) if r]
        den = n0 + sum(a[0] for a in v)
        return tuple((rook * (1 if i == 1 else .5) * n0 + sum(a[0] * a[i] for a in v)) / den for i in (1, 2, 3))
    return get


def shrink_prior(season):
    """pid -> (r, prior o, prior d): the Marcel prior (prior_xpm) and its weight r = H / (H + SHRINK_H0) in the shrink's
    mean, H = his minutes in the season before + .5 x the one before that (0 for a newcomer: the role mean alone)"""
    prior, H = prior_xpm(season), {}
    for k, wt in ((1, 1.0), (2, 0.5)):
        fn = os.path.join(OUT, f'{season - k}.json')
        if not os.path.exists(fn): continue
        for p in json.load(open(fn))['players']:
            if p.get('xpm') is None or p.get('pr'): continue
            H[p['id']] = H.get(p['id'], 0) + wt * p['mp']
    def get(pid):
        h = H.get(pid, 0)
        if not h: return None
        q = prior(pid)
        return h / (h + SHRINK_H0), q[1], q[2]
    return get


def role_sxpm(p, games, k=300):
    """the Oct 31 shrink (role mean, k 300): what the rookie 3Y / aARKPM and xAAV fits were trained on"""
    if p.get('pr') or p.get('xpm') is None or p.get('oxpm') is None: return p.get('xpm')
    m = p['mp']; lm = math.log(1 + m * 82 / max(games, 1) / 100)
    so, sd = ((a + b * lm) + (p[s] - (a + b * lm)) * m / (m + k) for s, (a, b) in (('oxpm', SHRINK_MU['o']), ('dxpm', SHRINK_MU['d'])))
    return r1(so + sd)


def shrink(p, games, pri=None):
    """adds sxpm / soxpm / sdxpm (shrunk) to a player row; a row on the prior keeps the prior. pri: shrink_prior(season)"""
    if p.get('pr') or p.get('xpm') is None or p.get('oxpm') is None:
        p['sxpm'], p['soxpm'], p['sdxpm'] = p.get('xpm'), p.get('oxpm'), p.get('dxpm'); return p
    m = p['mp']; w = m / (m + SHRINK_K); lm = math.log(1 + m * 82 / max(games, 1) / 100)
    q = pri(p['id']) if pri else None
    mu = [a + b * lm for a, b in (SHRINK_MU['o'], SHRINK_MU['d'])]
    if q: mu = [u + q[0] * (v - u) for u, v in zip(mu, q[1:])]
    so, sd = (u + (p[k] - u) * w for k, u in zip(('oxpm', 'dxpm'), mu))
    p['soxpm'], p['sdxpm'] = r1(so), r1(sd); p['sxpm'] = r1(so + sd)
    return p


_AGEF = []


def pxpm_age(season):
    """pARKPM's aging curve for a season's rows: age next season -> points, from data/nba_pxpm_aging.json (fit by hand by
    scripts/nba_pxpm_aging.py on pARKPM's own miss, seasons that ended by this one; the season in progress takes the
    curve through the last finished season). None with no file or no curve that early."""
    if not _AGEF:
        fn = os.path.join(ROOT, 'data', 'nba_pxpm_aging.json')
        _AGEF.append(json.load(open(fn))['c'] if os.path.exists(fn) else None)
    C = _AGEF[0]
    if not C: return None
    k = min(season, current_season() - 1, max(int(x) for x in C))
    c = C.get(str(k))
    if c is None: return None
    return lambda ag: c[0] + c[1] * (min(max(ag, 20), 36) - 27) + c[2] * (min(max(ag, 20), 36) - 27) ** 2


def pxpm_hist(season):
    """pid -> [(mp, oxpm, dxpm) the season before, two before] from the published files, and the aging curve to next
    season (pxpm_age: fit on pARKPM's own miss through this season; the season in progress uses finished seasons only).
    Before Dec 18 2026 the curve was the delta method (nba_games.aging_curve), which ran .15 to .30 high past 30."""
    H = {}
    for j in (1, 2):
        fn = os.path.join(OUT, f'{season - j}.json')
        if not os.path.exists(fn): continue
        for p in json.load(open(fn))['players']:
            if p.get('pr') or p.get('oxpm') is None: continue
            H.setdefault(p['id'], [None, None])[j - 1] = (p['mp'], p['oxpm'], dboard(p))
    return H, pxpm_age(season)


def dboard(p):
    """the defensive number pARKPM reads: D-ARKPM as the board shows it (role term and team adjustment in), the box blend
    where a row has none. On the box blend pD-ARKPM explained .423 of next season's team defense and on this .468 (8 of 9
    pairs, P(better) .999), pARKPM on team net .657 -> .674, and the player error against next season's ARKPM fell from
    1.31 to 1.29; offense on its team-adjusted number lost (.652 -> .646) and stays on the blend
    (scripts/research/dxpm_nov30/round6.py, Nov 30 2026)."""
    d = nolayer(p)[1]                                        # before ARKPM's lineup layer (Dec 23 2026)
    return d if d is not None else p['dxpm']


_SD = []


def pxpm_sd(w):
    """the standard deviation of next season's ARKPM around pARKPM for a player with w weighted minutes behind it
    (data/nba_pxpm_interval.json, fit by scripts/nba_pxpm_interval.py: held out, a spread by sample beat one spread for
    everyone on log loss, t -3.84, 14 of 15 pairs, and its 80% range covered .80 / .80 / .82 by band of w); None with no file"""
    if not _SD:
        fn = os.path.join(ROOT, 'data', 'nba_pxpm_interval.json')
        _SD.append(json.load(open(fn)) if os.path.exists(fn) else None)
    f = _SD[0]
    return round(math.sqrt(f['c0'] + f['c1'] * f['K'] / (f['K'] + w)), 2) if f else None


_WI = {}


def within(season, pid):
    """[offense, defense] of pARKPM's lineup layer for a player's season (data/nba_within.json, written by
    scripts/nba_within.py: the stint ridge's deviation from pARKPM with his team's mean out, x2; Noah's call, Dec 21 2026:
    next-season team net R2 .6765 to .6932, P(better) 1.00, while the player error against next season's box ARKPM rose
    1.19 to 1.34). None with no file or no row."""
    if 'J' not in _WI:
        fn = os.path.join(ROOT, 'data', 'nba_within.json')
        _WI['J'] = json.load(open(fn))['seasons'] if os.path.exists(fn) else {}
    return (_WI['J'].get(str(season)) or {}).get(pid)


def pxpm(p, games, hist, season=None):
    """sets sxpm / soxpm / sdxpm (pARKPM, next season's ARKPM) and sx0 / sdx0 (the Nov 4 shrink, what the award and
    breakout fits were trained on) on a player row. hist: (pxpm_hist(season), shrink_prior(season))"""
    (H, cv), pri = hist
    if p.get('pr') or p.get('xpm') is None or p.get('oxpm') is None:
        p['sxpm'], p['soxpm'], p['sdxpm'] = p.get('xpm'), p.get('oxpm'), p.get('dxpm'); p['sx0'], p['sdx0'] = p.get('xpm'), p.get('dxpm')
        p.pop('sxsd', None); p.pop('sxn', None); p.pop('sw', None)
        return p
    q = shrink(dict(p), games, pri); p['sx0'], p['sdx0'] = q['sxpm'], q['sdxpm']
    m = p['mp']; lm = math.log(1 + m * 82 / max(games, 1) / 100)
    rows = [(PXPM_W[0], (m, p['oxpm'], dboard(p)))] + [(w, r) for w, r in zip(PXPM_W[1:], H.get(p['id'], [None, None])) if r]
    out = []
    for i, side in ((1, 'o'), (2, 'd')):
        a, b = PXPM_MU[side]
        num, den = PXPM_K * (a + b * lm), PXPM_K
        for w, r in rows: num += w * r[0] * r[i]; den += w * r[0]
        out.append(num / den)
    ag = PXPM_AGE * cv(p['age'] + 1) if cv and p.get('age') else 0.0
    w = within(season, p['id']) if season else None     # the lineup layer (scripts/nba_within.py), team mean out
    if w: out[0] += w[0]; out[1] += w[1]; p['sw'] = w
    else: p.pop('sw', None)
    p['sxn'] = round(out[0] + out[1], 2)                    # before aging: what scripts/nba_pxpm_aging.py fits the curve on
    so, sd = out[0] + ag * .75, out[1] + ag * .25           # the research added aging to the total; split as the role mean
    p['soxpm'], p['sdxpm'] = r1(so), r1(sd); p['sxpm'] = r1(so + sd)
    sx = pxpm_sd(sum(w * r[0] for w, r in rows))             # the spread of next season's ARKPM around it, by sample
    if sx is not None: p['sxsd'] = sx
    return p


def reshrink():
    """recompute the shrunk columns in every published season file (no refetch)"""
    for f in sorted(os.listdir(OUT)):
        if not f.endswith('.json'): continue
        fn = os.path.join(OUT, f); d = json.load(open(fn)); hist = (pxpm_hist(d['season']), shrink_prior(d['season']))
        for p in d['players']: pxpm(p, d['games'], hist, d['season'])
        json.dump(d, open(fn, 'w'), separators=(',', ':'))
        print(f, len(d['players']))


def build(season, fresh=False):
    h = fetch(season, fresh)
    rows = parse(h) if h else []
    if not rows:
        print(season, 'no bbref rows'); return None
    fn = os.path.join(OUT, f'{season}.json')
    prev = json.load(open(fn)) if os.path.exists(fn) else None
    dpm, src = load_dpm(season, prev)
    players, hit, hitmp, allmp, npr = [], 0, 0, 0, 0
    prior = prior_xpm(season)
    for r in rows:
        d = dpm(r['n'], r['tm'], r['id'])                  # the fallback keys on the bbref id, and its label can read 'databallr' too
        x = lambda a, b: 0.5 * a + 0.5 * b if a is not None and b is not None else b
        p = {'id': r['id'], 'n': r['n'], 'tm': r['tm'], 'pos': r['pos'], 'age': None if r['age'] is None else int(r['age']),
             'g': int(r['g'] or 0), 'mp': int(r['mp']),
             'bpm': r['bpm'], 'obpm': r['obpm'], 'dbpm': r['dbpm'],
             'dpm': d and d[0], 'odpm': d and d[1], 'ddpm': d and d[2]}
        p['xpm'] = r1(x(p['dpm'], p['bpm'])); p['oxpm'] = r1(x(p['odpm'], p['obpm'])); p['dxpm'] = r1(x(p['ddpm'], p['dbpm']))
        if p['xpm'] is None:                                # nothing observed yet: the prior, marked
            p['xpm'], p['oxpm'], p['dxpm'] = (r1(v) for v in prior(r['id'])); p['pr'] = 1; npr += 1
        p['vorx'] = round(VORX_K * (p['xpm'] - VORX_REP) * p['mp'] / 48, 2)
        allmp += p['mp']
        if d: hit += 1; hitmp += p['mp']
        players.append(p)
    nodpm(players)
    players.sort(key=lambda p: -p['vorx'])
    try:                                                # headshots (ESPN ids, scripts/faces.py); the board builds without them
        import faces
        faces.nba_attach(players, fresh=fresh, season=season)
    except Exception as e:
        print(season, 'faces skipped', e)
    gmax = min(82, max(p['g'] for p in players))    # a traded player's TOT can pass 82
    hist = (pxpm_hist(season), shrink_prior(season))
    team_adj(players, {r['id']: r['st'] for r in rows}, team_ratings(season, fresh), season)      # before pARKPM: pD-ARKPM reads the board's D-ARKPM
    for p in players: pxpm(p, gmax, hist, season)
    badges(players, h, fetch(season, fresh, 'totals'), gmax)
    if fresh and season == current_season():
        try:   # the season in progress only: today's club from RotoWire's transaction news (Nov 5 2026); a finished season keeps its clubs
            import rotowire_moves
            rotowire_moves.retag('nba', players, club='tm', label='xpm')
        except ImportError:
            pass
        for p in players:      # traded and no RotoWire item on him: the last club he played for (the stints are in order)
            if '/' in str(p['tm']): p['tm'] = p['tm'].split('/')[-1]
    out = {'season': season, 'label': f'{season - 1}-{str(season)[2:]}', 'asof': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'),
           'n': len(players), 'games': gmax, 'dpmSrc': src, 'dpmShare': round(hitmp / allmp, 3) if allmp else 0,
           'players': players}
    if npr: out['prior'] = npr
    if prev and {k: v for k, v in prev.items() if k != 'asof'} == {k: v for k, v in out.items() if k != 'asof'}:
        print(season, 'unchanged'); return prev
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(fn, 'w'), separators=(',', ':'))
    print(f"{season}: {len(players)} players, DPM on {hit} ({out['dpmShare']:.0%} of minutes), {npr} on the prior, {gmax} games")
    return out


def badges(players, adv, tot, games):
    """bdg on each row: the predictive badges (scripts/nba_badges.py; only those that beat this season's ARKPM on next
    season's, held out), positional percentiles among 500+ MP players, pro-rated to the games so far"""
    try:
        import nba_badges
        b = nba_badges.board_badges(nba_badges.season_stats(adv, tot), frac=max(games, 1) / 82)
    except Exception as e:
        print('badges skipped', e); return
    for p in players:
        p.pop('bdg', None)
        if p['id'] in b and not p.get('pr'): p['bdg'] = b[p['id']]


def rebadge():
    """recompute the badges in every published season file from the cached bbref tables (no refetch)"""
    for f in sorted(os.listdir(OUT)):
        if not f.endswith('.json'): continue
        s = int(f[:4]); fa, ft = (os.path.join(CACHE, f'{t}_{s}.html') for t in ('adv', 'tot'))
        if not (os.path.exists(fa) and os.path.exists(ft)): print(f, 'no cached tables'); continue
        fn = os.path.join(OUT, f); d = json.load(open(fn))
        badges(d['players'], open(fa, encoding='utf-8').read(), open(ft, encoding='utf-8').read(), d['games'])
        json.dump(d, open(fn, 'w'), separators=(',', ':'))
        print(f, sum(1 for p in d['players'] if p.get('bdg')), 'with badges')


def write_index(pulled=False):
    """data/nba_xpm.json: the seasons on file. `updated` is the last clean pull of the season in progress (--current);
    a season's own asof moves only when its numbers do, so the nba-xpm workflow's gate and the data-health feed
    read `updated` to tell an idle day from a pull that never ran."""
    seasons = []
    for f in sorted(os.listdir(OUT)):
        if not f.endswith('.json'): continue
        d = json.load(open(os.path.join(OUT, f)))
        seasons.append({'season': d['season'], 'label': d['label'], 'n': d['n'], 'games': d['games'], 'asof': d['asof'],
                        'dpmShare': d['dpmShare']})
    seasons.sort(key=lambda s: -s['season'])
    old = json.load(open(INDEX)) if os.path.exists(INDEX) else None
    idx = {'seasons': seasons, 'current': seasons[0]['season'] if seasons else None}
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ') if pulled else (old or {}).get('updated')
    if stamp: idx['updated'] = stamp
    if old != idx: json.dump(idx, open(INDEX, 'w'), indent=1)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == '--shrink':
        reshrink()
    elif a and a[0] == '--team':
        reteam([int(x) for x in a[1:]] or None)
    elif a and a[0] == '--badges':
        rebadge()
    elif a and a[0] == '--current':
        s = current_season()
        # before opening night (no file for the season yet): last season's final. Once the season has a file, a bbref miss
        # leaves both files alone: on Dec 27 2026 a miss rebuilt 2025-26 with today's clubs on 124 rows
        ok = build(s, fresh=True) or (not os.path.exists(os.path.join(OUT, f'{s}.json')) and build(s - 1, fresh=True))
        write_index(pulled=bool(ok)); sys.exit(0)
    else:
        lo, hi = int(a[0]), int(a[1] if len(a) > 1 else a[0])
        for s in range(lo, hi + 1): build(s, fresh=False)
    write_index()
