#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Backup watch: second- and third-string players graded above the starter they back up, for the
backup watch tab in each sport (layouts/shortcodes/backupwatch.html). College football is scripts/backup_watch_cfb.mjs.

    python3 scripts/backup_watch.py [nfl nba cbb nhl]     -> data/backup_<sport>.json (one file a sport: each sport's
                                                         workflow commits its own), and every team's full chart for
                                                         the depth chart tab, static/data/depth/<sport>.json

NFL     ESPN's depth charts (offense and base defense; no specialists). The starter is the first name at each slot, the
        next two are the 2nd and 3rd string. The grade is production: the board's WAR a snap this season
        (static/data/nfl-war.json), shrunk toward replacement (0) with NFL_K snaps, per 1,000 snaps. A backup needs
        NFL_MIN snaps to be listed: with none, the grade is the shrink target, not a measure of him.
NBA     ESPN's depth charts (PG, SG, SF, PF, C). Starter = first at each slot; a non-starter listed 2nd or 3rd at a slot
        backs up that slot's starter (his highest listing). The grade is the board's pARKPM (sxpm in static/data/nba-xpm/,
        scripts/nba_xpm.py pxpm: this season and the two before at 1 / .35 / .1, 200 minutes of his role's mean, aged a
        year); a starter with no line this season takes last season's pARKPM, and one out two seasons his older seasons
        (NBA_W) shrunk to NBA_REPL with NBA_K minutes. A backup needs NBA_MIN minutes (over the three seasons).
NHL     ESPN's depth charts, even strength only (C, LW, RW, LD, RD, G; the power-play and penalty-kill units are
        skipped). Starter = first at each slot (the first-line player, the starting goalie); 2nd and 3rd names are the
        second and third lines and the backup goalie. The grade is ARKHPM (static/data/nhl-war/, goals a 60 above average):
        this season's minutes, last season's at half weight and the one before at a quarter, shrunk to the position's
        replacement level with NHL_K weighted minutes (goalies NHL_KG). A backup needs NHL_MIN minutes.
CBB     No college depth charts, so the order is minutes: this season's minutes a game once a player has a line
        (static/data/cbb-all.json now), else the projected minutes share of the CBB roster prior (scripts/cbb_roster.py,
        fit walk-forward; saved to scripts/data/cbb_proj_min.json, rebuilt here when the research seasons are in the
        project files). Top five = starters, 6-10 2nd string, 11-15 3rd. The grade is production (BPM,
        not FV): Barttorvik BPM this season and last at half weight (CBB_W, by minutes, any team), shrunk to CBB_REPL
        with CBB_K minutes (the backup_age_fit history's shrink). A backup is compared with the lowest-graded starter in
        his group (G, F, C; a group with no starter falls back to the next one); both need CBB_MIN minutes, and is listed
        and he is listed when he beats that starter by CBB_GAP BPM or more.
Every sport's rows are ranked by xGap (scripts/backup_age.py): the gap projected over the next two seasons from
today's gap and the age gap to the starter, fit on past seasons by scripts/backup_age_fit.py. NFL rows also carry px
(pXP/60, the board's predictive rate) and pgap, its gap to the starter: xGap projects from that gap (held out it
predicts the two-season gap better than this season's WAR a snap, which stays the grade shown: it is the better read
of the rest of this season, scripts/research/ctx_nov27/nfl/).
"""
import bisect
import json
import math
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import names as NM
from nba_xpm import VORX_REP  # replacement ARKPM (VORA), the NBA shrink target

PROJ_MIN = os.path.join(HERE, 'data', 'cbb_proj_min.json')
ESPN = 'https://site.api.espn.com/apis/site/v2/sports'
UA = {'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36'}
NFL_K, NFL_MIN = 300, 50
NBA_K, NBA_REPL, NBA_MIN, NBA_W = 500, VORX_REP, 50, (1.0, 0.5, 0.25)
NHL_K, NHL_KG, NHL_MIN, NHL_W = 600, 1500, 100, (1.0, 0.5, 0.25)
# xGap's second gap (scripts/backup_age_fit.py, Nov 27 2026): Marcel GAR a 60, seasons at 1 / .7 / .5, shrunk to
# replacement (0) with 1,600 minutes. The grade stays ARKHPM (ARKHPM says who plays; Marcel WAR adds what he produced)
NHL_MW, NHL_MK = (1.0, 0.7, 0.5), 1600.0
CBB_K, CBB_REPL, CBB_MIN, CBB_GAP, CBB_W = 240, -6.0, 60, 1.0, (1.0, 0.5)
NFL_SKIP = {'pk', 'p', 'h', 'pr', 'kr', 'ls'}
NFL_SLOT = {'qb': 'QB', 'rb': 'RB', 'fb': 'FB', 'wr1': 'WR', 'wr2': 'WR', 'wr3': 'WR', 'te': 'TE', 'lt': 'LT', 'lg': 'LG',
            'c': 'C', 'rg': 'RG', 'rt': 'RT', 'lde': 'DE', 'rde': 'DE', 'ldt': 'DT', 'rdt': 'DT', 'nt': 'NT', 'wlb': 'WLB',
            'mlb': 'MLB', 'slb': 'SLB', 'lilb': 'ILB', 'rilb': 'ILB', 'lolb': 'OLB', 'rolb': 'OLB', 'lcb': 'CB',
            'rcb': 'CB', 'nb': 'NB', 'ss': 'SS', 'fs': 'FS'}
NFL_TEAM = {'LAR': 'LA', 'WSH': 'WAS'}                         # ESPN -> nflverse
NBA_TEAM = {'GS': 'GSW', 'NO': 'NOP', 'SA': 'SAS', 'NY': 'NYK', 'UTAH': 'UTA', 'WSH': 'WAS', 'PHX': 'PHO', 'BKN': 'BRK', 'CHA': 'CHO'}


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except Exception as e:
            if i == tries - 1:
                print('backup watch:', url, e)
            time.sleep(1.5 * 2 ** i)
    return None


TEAM_NAMES = {}                                                # ESPN abbreviation -> display name, filled by espn_depth


def espn_inj(a):
    """ESPN's injury status on a depth-chart athlete (Q, O, IR, D, SUSP...), None when active. NHL entries are often
    news notes with no status type: those are skipped"""
    for i in a.get('injuries') or []:
        t = i.get('type') or {}
        if t.get('name') and t['name'] != 'INJURY_STATUS_ACTIVE':
            return t.get('abbreviation') or i.get('status')
    return None


def espn_depth(league):
    """[(team abbreviation, chart name, slot, [(name, espn id, injury status)...])] for every team"""
    d = get(f'{ESPN}/{league}/teams')
    teams = [t['team'] for t in d['sports'][0]['leagues'][0]['teams']] if d else []
    out = []
    for t in teams:
        TEAM_NAMES[t['abbreviation']] = t.get('displayName') or t['abbreviation']
        dc = get(f"{ESPN}/{league}/teams/{t['id']}/depthcharts") or {}
        for u in dc.get('depthchart') or []:
            for slot, v in (u.get('positions') or {}).items():
                out.append((t['abbreviation'], u.get('name') or '', slot,
                            [(a.get('displayName'), a.get('id'), espn_inj(a)) for a in v.get('athletes') or []]))
        time.sleep(0.15)
    return hold_starters(league, model_status(league, rotowire_gap(league, out)))


# the game model's statuses over ESPN's chart tags (NFL: data/nfl_injuries.json, the league's report, ESPN, RotoWire and
# Rotoballer merged): ESPN's chart can lag the news (Drake Maye, Nov 17 2026: ESPN D, out by the coach's word)
MODEL_TAG = {'Out': 'O', 'Out (season)': 'O', 'Doubtful': 'D', 'Questionable': 'Q', 'Probable': 'P', 'Injured Reserve': 'IR',
             'Physically Unable to Perform': 'PUP', 'Non Football Injury': 'NFI', 'Suspended': 'SUSP', 'Active': None}


def model_status(league, charts):
    if league != 'football/nfl':
        return charts
    try:
        d = json.load(open(os.path.join(ROOT, 'data', 'nfl_injuries.json')))
        names = d.get('names') or {}
        st = {(t, NM.key(names[g])): v[0] for t, ps in d['teams'].items() for g, v in ps.items() if g in names}
    except (OSError, ValueError, KeyError):
        return charts
    n = 0
    for i, (tm, chart, slot, ath) in enumerate(charts):
        t = NFL_TEAM.get(tm, tm)
        new = []
        for nm, aid, inj in ath:
            m = st.get((t, NM.key(nm or '')))
            # '(last week)' carries keep ESPN's tag, and so does a reserve-list tag (IR, PUP) where the model just says out
            if m is not None and m in MODEL_TAG and MODEL_TAG[m] != inj and not (MODEL_TAG[m] == 'O' and inj in ('IR', 'PUP', 'NFI', 'SUSP')):
                inj = MODEL_TAG[m]; n += 1
            new.append((nm, aid, inj))
        charts[i] = (tm, chart, slot, new)
    print(f'depth nfl: {n} chart tags set from the game model\'s statuses')
    return charts


def rotowire_gap(league, charts):
    """Drop a player RotoWire's transaction news (scripts/rotowire_moves.py) has traded, claimed away, released or
    (NHL) sent to the minors in the last few days while ESPN's chart still lists him (Nov 5 2026)."""
    try:
        import rotowire_moves as RM
    except Exception:
        return charts
    sp, n = league.split('/')[-1], 0
    for i, (tm, chart, slot, ath) in enumerate(charts):
        keep = [a for a in ath if not (a[0] and RM.drop_moved(sp, a[0], tm, NFL_SLOT.get(slot, slot).upper() if sp == 'nfl' else None))]
        n += len(ath) - len(keep)
        charts[i] = (tm, chart, slot, keep)
    if n:
        print(f'depth {sp}: {n} listings dropped (RotoWire moves)')
    return charts


# ---------------------------------------------------------------- injured starters
# ESPN drops an injured starter down his slot (Lamar Jackson, out, listed 3rd behind Tyler Huntley). The chart keeps
# him first with his injury tag, and the healthy player ESPN moved up is tagged a fill-in. data/depth_starters_<sport>.json
# remembers each chart slot's starter, the first name the last time ESPN listed someone first without an out-type status;
# a remembered starter listed lower with any injury status goes back to the top. A healthy starter listed lower was
# demoted by the team and is replaced.
HURT = {'O', 'IR', 'D', 'SUSP', 'PUP', 'NFI', 'OUT'}         # a status ESPN demotes for; Q/P/DTD starters stay first
FILL = set()                                                    # (ESPN abbreviation, slot, name) of each fill-in


def hold_starters(league, charts):
    path = os.path.join(ROOT, 'data', f"depth_starters_{league.split('/')[-1]}.json")
    try:
        M = json.load(open(path))
    except Exception:
        M = {}
    for tm, chart, slot, ath in charts:
        if not ath:
            continue
        k = f'{tm}|{chart}|{slot}'
        st = M.get(k)
        i = next((j for j, a in enumerate(ath) if st and NM.key(a[0]) == NM.key(st)), None)
        # he goes back to the top only when the man ESPN has first is healthier: with the club's starter out himself (Drake
        # Maye, out Jan 2 2027, over DeVito, questionable, who had started the week before) the remembered one is the fill-in
        if i and ath[i][2] and not (ath[0][2] in HURT and ath[i][2] not in HURT):
            if ath[0][2] not in HURT:
                FILL.add((tm, slot, ath[0][0]))
            ath.insert(0, ath.pop(i))
        elif ath[0][2] not in HURT:
            M[k] = ath[0][0]
        # the starter is out (ESPN kept him first, or he was just put back): the first healthy name under him fills in
        if ath[0][2] in HURT:
            nxt = next((a for a in ath[1:] if a[2] not in HURT), None)
            if nxt:
                FILL.add((tm, slot, nxt[0]))
    try:
        json.dump(M, open(path, 'w'), indent=0, sort_keys=True)
    except Exception as e:
        print('depth starters not saved:', e)
    return charts


def r1(x): return None if x is None else round(x, 1)
def r2(x): return None if x is None else round(x, 2)


AGES = {}


def espn_age(league, aid):
    """age from ESPN's athlete page, for a listed player the board has no age for (a rookie with no minutes)"""
    if not league or not aid:
        return None
    if (league, aid) not in AGES:
        d = get(f'https://site.web.api.espn.com/apis/common/v3/sports/{league}/athletes/{aid}') or {}
        AGES[(league, aid)] = (d.get('athlete') or {}).get('age')
    return AGES[(league, aid)]


def depth_rows(charts, grade, team_of, skip=lambda chart, slot: False, slot_name=str.upper, need=0, league=None, pos_of=None):
    """the shared ESPN-chart logic: (backups above their slot's starter, slots compared). grade(name, team) -> dict
    with g (grade) and n (sample) or None; with pos_of, grade(name, team, pos=pos_of(slot)) so a same-name player at
    another position on another team is never joined"""
    starters = set()
    slots = []
    for tm, chart, slot, ath in charts:
        if skip(chart, slot) or not ath:
            continue
        t = team_of(tm)
        slots.append((t, chart, slot, ath))
        starters.add((t, NM.key(ath[0][0])))
    out, n = {}, 0
    for t, chart, slot, ath in slots:
        kw = {'pos': pos_of(slot)} if pos_of else {}
        s = grade(ath[0][0], t, **kw)
        if s is None:
            continue
        n += 1
        for i, (nm, aid, inj) in enumerate(ath[1:3], start=2):
            if (t, NM.key(nm)) in starters or inj in HURT:      # a backup who is out is nobody's next man up
                continue
            b = grade(nm, t, **kw)
            if b is None or b['n'] < need or b['g'] <= s['g']:
                continue
            if (b.get('mpg') or 0) > (s.get('mpg') or 1e9):      # he already plays more than the man listed ahead of him: no backup
                continue
            b = {**b, 'age': b.get('age') or espn_age(league, aid)}
            s = {**s, 'age': s.get('age') or espn_age(league, ath[0][1])}
            row = {'name': nm, 'team': t, 'pos': slot_name(slot), 'str': i, 'g': b['g'], 'use': b['n'], 'pos2': b.get('pos'),
                   'age': b.get('age'), 'starter': {'name': ath[0][0], 'g': s['g'], 'use': s['n'], 'age': s.get('age')},
                   'gap': round(b['g'] - s['g'], 2)}
            if b.get('px') is not None and s.get('px') is not None:      # the predictive rate's gap, where the sport grades carry one
                row['px'], row['starter']['px'], row['pgap'] = b['px'], s['px'], round(b['px'] - s['px'], 2)
            if b.get('m') is not None and s.get('m') is not None:
                row['mgap'] = round(b['m'] - s['m'], 3)       # the gap on the grade's second rate (xGap's d term)
            k = (t, NM.key(nm)); old = out.get(k)
            if old is None or (i, -row['gap']) < (old['str'], -old['gap']):
                out[k] = row
    rows = sorted(out.values(), key=lambda r: (-r['gap'], -r['g']))
    return rows, n


# ---------------------------------------------------------------- depth charts
# Every team's full chart for the depth chart tab in each sport (layouts/shortcodes/depthchart.html), written next to
# the backup watch table from the same pull: static/data/depth/<sport>.json, fetched when the tab opens. A player is
# [name, grade, sample, injury status, tag, percentile]: the percentile ranks his grade among players at his position
# group league-wide with the backup watch's minimum sample (None under it), and colours his tile.
DEPTH_DIR = os.path.join(ROOT, 'static', 'data', 'depth')


def pct_fill(rows, need):
    """rows: [(group, key, grade, sample, player list)]: set each player's percentile within his group (one count a
    player, however many slots he's listed at)"""
    by = {}
    for grp, key, g, n, _ in rows:
        if g is not None and n >= need:
            by.setdefault(grp, {})[key] = g
    srt = {grp: sorted(v.values()) for grp, v in by.items()}
    for grp, key, g, n, pl in rows:
        L = srt.get(grp)
        if g is None or n < need or not L or len(L) < 2:
            continue
        lo, hi = bisect.bisect_left(L, g), bisect.bisect_right(L, g)
        pl[5] = round(100 * ((lo + hi - 1) / 2) / (len(L) - 1))


def espn_depth_teams(charts, grade, team_of, layout, deep, group_of, need, logo, keep=lambda chart: True):
    """the ESPN sports' charts as teams -> units -> slots, in the order of layout [(unit, [(slot, label)...])]; a slot
    shows its first deep(slot) names (the first chart a team lists the slot in wins)"""
    by, pcts = {}, []
    for tm, chart, slot, ath in charts:
        if not ath or not keep(chart):
            continue
        by.setdefault(tm, {}).setdefault(slot, ath)
    out = []
    for tm, S in sorted(by.items(), key=lambda kv: TEAM_NAMES.get(kv[0], kv[0])):
        t = team_of(tm)
        units = []
        for unit, slots in layout:
            ss = []
            for slot, lab in slots:
                ath = S.get(slot)
                if not ath:
                    continue
                pl = []
                for nm, _, inj in ath[:deep(slot)]:
                    gr = grade(nm, t, slot)
                    g, n = (gr['g'], gr['n']) if gr else (None, 0)
                    row = [nm, g, n or None, inj, 'fill-in' if (tm, slot, nm) in FILL else None, None]
                    pl.append(row)
                    pcts.append((group_of(slot), (t, NM.key(nm)), g, n or 0, row))
                ss.append([lab, pl])
            if ss:
                units.append({'u': unit, 's': ss})
        out.append({'t': t, 'n': TEAM_NAMES.get(tm, tm), 'logo': logo(t), 'units': units})
    pct_fill(pcts, need)
    return out


def write_depth(sport, meta, teams):
    try:
        os.makedirs(DEPTH_DIR, exist_ok=True)
        json.dump(clean({**meta, 'sport': sport, 'teams': teams}), open(os.path.join(DEPTH_DIR, f'{sport}.json'), 'w'),
                  separators=(',', ':'), allow_nan=False)
        print(f'depth chart {sport}: {len(teams)} teams')
    except Exception as e:                        # the chart failing keeps its last file and the backup table
        print(f'depth chart {sport}: not updated ({type(e).__name__}: {str(e)[:160]})')


NFL_LAYOUT = [('offense', [('qb', 'QB'), ('rb', 'RB'), ('fb', 'FB'), ('wr1', 'WR'), ('wr2', 'WR'), ('wr3', 'WR'), ('te', 'TE'),
                           ('lt', 'LT'), ('lg', 'LG'), ('c', 'C'), ('rg', 'RG'), ('rt', 'RT')]),
              ('defense', [('lde', 'DE'), ('ldt', 'DT'), ('nt', 'NT'), ('rdt', 'DT'), ('rde', 'DE'), ('lolb', 'OLB'), ('wlb', 'WLB'),
                           ('lilb', 'ILB'), ('mlb', 'MLB'), ('rilb', 'ILB'), ('slb', 'SLB'), ('rolb', 'OLB'), ('lcb', 'CB'),
                           ('rcb', 'CB'), ('nb', 'NB'), ('ss', 'SS'), ('fs', 'FS')]),
              ('special teams', [('pk', 'K'), ('p', 'P'), ('ls', 'LS'), ('h', 'H'), ('kr', 'KR'), ('pr', 'PR')])]
NFL_GROUP = {'qb': 'QB', 'rb': 'RB', 'fb': 'RB', 'wr1': 'WR', 'wr2': 'WR', 'wr3': 'WR', 'te': 'TE', 'lt': 'OL', 'lg': 'OL',
             'c': 'OL', 'rg': 'OL', 'rt': 'OL', 'lde': 'DL', 'ldt': 'DL', 'nt': 'DL', 'rdt': 'DL', 'rde': 'DL', 'lolb': 'LB',
             'wlb': 'LB', 'lilb': 'LB', 'mlb': 'LB', 'rilb': 'LB', 'slb': 'LB', 'rolb': 'LB', 'lcb': 'DB', 'rcb': 'DB',
             'nb': 'DB', 'ss': 'DB', 'fs': 'DB'}


def nfl():
    W = json.load(open(os.path.join(ROOT, 'static', 'data', 'nfl-war.json')))
    M = NM.Matcher(W['players'], name='n', team='t', pos='pos')

    def grade(nm, t, pos=None):
        p, _ = M.find(nm, team=t, pos=pos)     # pos: the slot's group, so CLE's LB Justin Jefferson is not MIN's WR
        if p is None:
            return None
        sn = p.get('sn') or 0
        return {'g': round(1000 * (p.get('war') or 0) / (sn + NFL_K), 2), 'n': sn, 'pos': p.get('pos'), 'age': p.get('age'),
                'px': p.get('pxp')}       # pXP/60: the gap xGap projects from (scripts/backup_age_fit.py --nfl)
    # the base defense and the 3-WR offense (ESPN lists both units for every team; a team can carry a nickel chart too)
    charts = espn_depth('football/nfl')
    rows, n = depth_rows(charts, grade, lambda a: NFL_TEAM.get(a, a), need=NFL_MIN,
                         skip=lambda chart, slot: slot in NFL_SKIP or slot not in NFL_SLOT or 'special' in chart.lower(),
                         slot_name=lambda s: NFL_SLOT[s], league='football/nfl', pos_of=NFL_GROUP.get)
    tm = lambda a: NFL_TEAM.get(a, a)
    write_depth('nfl', {'season': W['season'], 'week': W['week'], 'asof': time.strftime('%Y-%m-%d'), 'through': W['last'], 'grade': 'WAR/1k', 'use': 'snaps',
                        'fmt': 2, 'min': NFL_MIN, 'k': NFL_K},
                espn_depth_teams(charts, lambda nm, t, slot: grade(nm, t, NFL_GROUP.get(slot)), tm, NFL_LAYOUT, lambda slot: 3,
                                 lambda slot: NFL_GROUP.get(slot, 'ST'), NFL_MIN, lambda t: f'/img/nfl/{t.lower()}.png'))
    return {'season': W['season'], 'week': W['week'], 'asof': time.strftime('%Y-%m-%d'), 'through': W['last'], 'slots': n, 'k': NFL_K, 'min': NFL_MIN, 'rows': rows}


def nba():
    D = os.path.join(ROOT, 'static', 'data', 'nba-xpm')
    seasons = sorted(int(f[:4]) for f in os.listdir(D) if f[:4].isdigit())
    S = [json.load(open(os.path.join(D, f'{y}.json'))) for y in seasons[::-1][:len(NBA_W)]]
    cur, acc = S[0], {}
    for j, (d, w) in enumerate(zip(S, NBA_W)):
        for p in d['players']:
            if p.get('xpm') is None or p.get('pr'):     # a row on the prior has no minutes: his last season's pARKPM stands
                continue
            a = acc.setdefault(p['id'], {'n': p['n'], 'tm': p['tm'], 'num': 0.0, 'den': 0.0, 'mp': 0,
                                         'age': p['age'] + j if p.get('age') is not None else None})   # this season's age
            a['num'] += w * p['mp'] * p['xpm']; a['den'] += w * p['mp']; a['mp'] += p['mp']
            if j < 2 and 'px' not in a and p.get('sxpm') is not None:
                a['px'] = p['sxpm']                     # the board's pARKPM: this season's row, else last season's (a projection of this one)
    for p in cur['players']:          # this season's team
        if p['id'] in acc:
            acc[p['id']]['tm'] = p['tm']
            if p['g'] >= 5 and not p.get('pr'): acc[p['id']]['mpg'] = p['mp'] / p['g']      # ESPN's chart order runs against the minutes at some clubs
    P = list(acc.values())
    M = NM.Matcher(P, name='n', team='tm', pos=None, sport='basketball')

    def grade(nm, t):
        p, _ = M.find(nm, team=t)
        if p is None:
            return {'g': NBA_REPL, 'n': 0}          # no NBA minutes yet (a rookie): the shrink target
        # pARKPM (nba_xpm.pxpm; Nov 27 2026, scripts/research/ctx_nov27/nba: next-season ARKPM RMSE 1.301 -> 1.185, t 13.0,
        # 15/15 seasons; backups t 3.9). No line in the last two seasons: the older seasons shrunk to replacement
        g = p['px'] if 'px' in p else (p['num'] + NBA_K * NBA_REPL) / (p['den'] + NBA_K)
        return {'g': round(g, 2), 'n': p['mp'], 'age': p['age'], 'mpg': p.get('mpg')}
    charts = espn_depth('basketball/nba')
    rows, n = depth_rows(charts, grade, lambda a: NBA_TEAM.get(a, a), need=NBA_MIN, league='basketball/nba')
    write_depth('nba', {'season': cur['season'], 'label': cur['label'], 'asof': cur['asof'][:10], 'grade': 'pARKPM', 'use': 'MP',
                        'fmt': 1, 'min': NBA_MIN, 'k': NBA_K, 'repl': NBA_REPL},
                espn_depth_teams(charts, lambda nm, t, slot: grade(nm, t), lambda a: NBA_TEAM.get(a, a),
                                 [('', [(k, k.upper()) for k in ('pg', 'sg', 'sf', 'pf', 'c')])], lambda slot: 4,
                                 lambda slot: 'all', NBA_MIN, lambda t: f'/img/nba/{t.lower()}.png'))
    return {'season': cur['season'], 'label': cur['label'], 'asof': cur['asof'][:10], 'slots': n, 'k': NBA_K,
            'repl': NBA_REPL, 'w': NBA_W, 'min': NBA_MIN, 'rows': rows}


def nhl():
    import nhl_data as N
    D = os.path.join(ROOT, 'static', 'data', 'nhl-war')
    seasons = sorted(int(f[:4]) for f in os.listdir(D) if f[:4].isdigit())
    S = [json.load(open(os.path.join(D, f'{y}.json'))) for y in seasons[::-1][:len(NHL_W)]]
    cur, acc = S[0], {}
    for j, (d, w) in enumerate(zip(S, NHL_W)):
        for p in d['players']:
            if p.get('hpm') is None or not p.get('toi'):
                continue
            a = acc.setdefault(p['id'], {'n': p['n'], 'tm': p['tm'], 'grp': p['grp'], 'pos': p['pos'], 'num': 0.0, 'den': 0.0, 'toi': 0,
                                         'age': p['age'] + j if p.get('age') is not None else None})
            a['num'] += w * p['toi'] * p['hpm']; a['den'] += w * p['toi']; a['toi'] += p['toi']
            if p.get('gar') is not None:          # Marcel GAR (descriptive WAR's goals), xGap's second gap
                a['mn'] = a.get('mn', 0.0) + NHL_MW[j] * p['gar']; a['md'] = a.get('md', 0.0) + NHL_MW[j] * p['toi']
    for p in cur['players']:          # this season's team
        if p['id'] in acc:
            acc[p['id']]['tm'] = p['tm']
    M = NM.Matcher(list(acc.values()), name='n', team='tm', pos=None)
    repl = cur['repl']

    def grade(nm, t, grp):
        r, k = repl.get(grp) or 0.0, NHL_KG if grp == 'G' else NHL_K
        p, _ = M.find(nm, team=t)
        if p is None:
            return {'g': round(r, 3), 'n': 0, 'm': 0.0}       # no NHL minutes yet: the shrink target
        return {'g': round((p['num'] + k * r) / (p['den'] + k), 3), 'n': round(p['toi']), 'pos': p['pos'], 'age': p['age'],
                'm': p.get('mn', 0.0) / (p.get('md', 0.0) + NHL_MK) * 60}
    charts = [c for c in espn_depth('hockey/nhl') if c[1].lower() in ('default', '')]
    rows = []; n = 0
    for grp, slots in (('F', ('c', 'lw', 'rw')), ('D', ('ld', 'rd')), ('G', ('g',))):
        r, m = depth_rows([c for c in charts if c[2] in slots], lambda nm, t, g=grp: grade(nm, t, g), N.team, need=NHL_MIN,
                          league='hockey/nhl')
        rows += r; n += m
    for r in rows:
        r['logo'] = f"/img/nhl/{r['team'].lower()}.png"
    grp_of = lambda slot: 'G' if slot == 'g' else 'D' if slot in ('ld', 'rd') else 'F'
    write_depth('nhl', {'season': cur['season'], 'label': cur['label'], 'asof': cur['asof'][:10], 'grade': 'ARKHPM', 'use': 'TOI',
                        'fmt': 2, 'min': NHL_MIN, 'k': NHL_K},
                espn_depth_teams(charts, lambda nm, t, slot: grade(nm, t, grp_of(slot)), N.team,
                                 [('forwards', [('lw', 'LW'), ('c', 'C'), ('rw', 'RW')]), ('defense', [('ld', 'LD'), ('rd', 'RD')]),
                                  ('goalies', [('g', 'G')])], lambda slot: 2 if slot == 'g' else 3 if slot in ('ld', 'rd') else 4,
                                 grp_of, NHL_MIN, lambda t: f'/img/nhl/{t.lower()}.png'))
    rows.sort(key=lambda r: (-r['gap'], -r['g']))
    return {'season': cur['season'], 'label': cur['label'], 'asof': cur['asof'][:10], 'slots': n, 'k': NHL_K, 'kg': NHL_KG,
            'w': NHL_W, 'min': NHL_MIN, 'repl': repl, 'rows': rows}


def cbb_projected():
    """{name|team: projected minutes share (team's 500)} from the CBB roster prior; saved, and reused without the
    research seasons"""
    try:
        import cbb_roster as R
        import cbb_games as C
        by = R.load_seasons()
        ts = R.team_strength(by)
        _, _, models = R.build(by, ts, last=C.LAST + 1)
        Mo = models[C.LAST + 1]
        T = {}
        for team, k, x, nm, bteam in R.live_players(C.LAST + 1, ts, names=True):
            bw, mw = Mo[k]
            T.setdefault(team, []).append((nm, bteam, max(0.5, float(sum(a * b for a, b in zip(mw, x))))))
        out = {}
        for team, L in T.items():
            tot = sum(m for *_, m in L)
            for nm, bteam, m in L:
                out[f'{nm}|{bteam}'] = round(500 * m / tot, 1)
        json.dump({'season': C.LAST + 1, 'asof': time.strftime('%Y-%m-%d'), 'min': out}, open(PROJ_MIN, 'w'), separators=(',', ':'))
        print(f'backup watch cbb: projected minutes for {len(out)} players')
        return out
    except (OSError, ImportError) as e:
        print('backup watch cbb: projected minutes from the saved file:', str(e)[:120])
        return json.load(open(PROJ_MIN))['min']


CBB_NEXT = {'G': ['G', 'F'], 'F': ['F', 'C', 'G'], 'C': ['C', 'F']}


def cbb_grade(now, last, px=None):
    """shrunk BPM over this season and last (half weight), by minutes: (grade, minutes). px = his preseason pARKPM (board
    form, scripts/cbb_xpm.py): last season's line carries it in place of its BPM. Nov 26 2026,
    scripts/research/xpm_swap_nov26/backup.py: against the rest of the season's game BPM the grade's squared error falls at
    every season share (0, .15, .3, .5: t 45 to 64, 12/12 seasons), nothing refit"""
    num = den = mins = 0.0
    for line, w in zip((now, last), CBB_W):
        if not line or line.get('bpm') is None or not line.get('gp') or not line.get('mpg'):
            continue
        m = line['gp'] * line['mpg']
        num += w * m * (px if line is last and px is not None else line['bpm']); den += w * m; mins += m
    return round((num + CBB_K * CBB_REPL) / (den + CBB_K), 1), round(mins)


def cbb():
    A = json.load(open(os.path.join(ROOT, 'static', 'data', 'cbb-all.json')))
    ci = {k: i for i, k in enumerate(A['cols'])}
    proj = cbb_projected()
    teams, live = {}, 0
    for r in A['rows']:
        if not r[ci['team']]:
            continue
        now = r[ci['now']] if 'now' in ci else None
        if now and (now.get('gp') or 0) >= 1:
            mpg, src = now['mpg'], 'season'; live += 1
        else:
            sh = proj.get(f"{r[ci['name']]}|{r[ci['team']]}")
            if sh is None:
                continue
            mpg, src = 40 * sh / 100, 'proj'
        cur = now if now and now.get('season') != (r[ci['last']] or {}).get('season') else None
        g, n = cbb_grade(cur, r[ci['last']], r[ci['pxpm']] if 'pxpm' in ci and len(r) > ci['pxpm'] else None)
        teams.setdefault(r[ci['team']], []).append({'name': r[ci['name']], 'team': r[ci['team']], 'logo': r[ci['logo']],
            'conf': r[ci['conf']], 'pos': r[ci['pos']], 'cls': r[ci['cls']], 'g': g, 'n': n, 'fv': r[ci['fv']],
            'mpg': round(mpg, 1), 'src': src})
    rows, rooms = [], 0
    for t, L in teams.items():
        if len(L) < 6:
            continue
        L.sort(key=lambda p: -p['mpg'])
        st = L[:5]; rooms += 1
        for i, b in enumerate(L[5:15]):
            sts = [s for s in st if s['n'] >= CBB_MIN]       # a starter with no line yet isn't graded
            grp = next((g for g in CBB_NEXT[b['pos']] if any(s['pos'] == g for s in sts)), None)
            if grp is None or b['n'] < CBB_MIN:
                continue
            low = min((s for s in sts if s['pos'] == grp), key=lambda s: s['g'])
            if b['g'] - low['g'] < CBB_GAP:
                continue
            rows.append({**b, 'str': 2 if i < 5 else 3,
                         'starter': {k: low[k] for k in ('name', 'pos', 'g', 'n', 'mpg', 'cls', 'fv')},
                         'gap': round(b['g'] - low['g'], 1)})
    rows.sort(key=lambda r: (-r['gap'], -r['g'], -r['mpg']))
    dt, pcts = [], []
    grp_of = lambda p: p['pos'] if p['pos'] in ('G', 'F', 'C') else 'F'
    for t, L in sorted(teams.items()):
        L.sort(key=lambda p: -p['mpg'])
        ss = []
        for lab, a, b in (('starters', 0, 5), ('2nd unit', 5, 10), ('3rd unit', 10, 15)):
            pl = []
            for p in L[a:b]:
                row = [p['name'], p['g'], p['mpg'], None, ' '.join(x for x in (p['pos'], p['cls']) if x), None]
                pl.append(row); pcts.append((grp_of(p), (t, NM.key(p['name'])), p['g'], p['n'], row))
            if pl:
                ss.append([lab, pl])
        dt.append({'t': t, 'n': t, 'logo': L[0]['logo'], 'grp': L[0]['conf'], 'units': [{'u': '', 's': ss}]})
    pct_fill(pcts, CBB_MIN)
    write_depth('cbb', {'asof': time.strftime('%Y-%m-%d'), 'grade': 'pARKPM', 'use': 'MPG', 'fmt': 1, 'live': live,
                        'min': CBB_MIN, 'k': CBB_K, 'repl': CBB_REPL}, dt)
    return {'asof': time.strftime('%Y-%m-%d'), 'teams': rooms, 'live': live, 'gap': CBB_GAP, 'k': CBB_K, 'repl': CBB_REPL,
            'w': CBB_W, 'min': CBB_MIN, 'rows': rows}


def clean(o):
    """NaN -> null (a bare NaN in data/*.json breaks the Hugo build)"""
    if isinstance(o, float) and not math.isfinite(o):
        return None
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [clean(v) for v in o]
    return o


def _test():
    """the injured-starter rules on made-up charts, each from a chart that read wrong"""
    import tempfile
    global ROOT
    keep, ROOT = ROOT, tempfile.mkdtemp()
    os.makedirs(os.path.join(ROOT, 'data'))
    try:
        ch = lambda *a: [('NE', 'base', 'qb', [(n, i, s) for i, (n, s) in enumerate(a)])]
        top = lambda c: [a[0] for a in c[0][3]]
        hold_starters('x/nfl', ch(('Drake Maye', None), ('Tommy DeVito', None)))
        FILL.clear()      # the starter listed second with an injury goes back first, the man ESPN has first fills in
        assert top(hold_starters('x/nfl', ch(('Tommy DeVito', None), ('Drake Maye', 'O')))) == ['Drake Maye', 'Tommy DeVito']
        assert FILL == {('NE', 'qb', 'Tommy DeVito')}, FILL
        hold_starters('x/nfl', ch(('Tommy DeVito', None), ('Drake Maye', None)))      # DeVito started, so he is remembered
        FILL.clear()      # the starter is out and the remembered man questionable: the chart stays, the remembered man fills in
        c = hold_starters('x/nfl', ch(('Drake Maye', 'O'), ('Tommy DeVito', 'Q')))
        assert top(c) == ['Drake Maye', 'Tommy DeVito'] and FILL == {('NE', 'qb', 'Tommy DeVito')}, (c, FILL)
        # a backup who is out himself is not listed above a starter
        g = lambda n, t: {'g': {'A': 1.0, 'B': 3.0, 'C': 2.0}[n], 'n': 500, 'age': 25}
        rows, _ = depth_rows([('NE', 'base', 'wr', [('A', 1, None), ('B', 2, 'IR'), ('C', 3, 'Q')])], g, lambda a: a)
        assert [r['name'] for r in rows] == ['C'], rows
    finally:
        ROOT = keep; FILL.clear()
    print('backup_watch: tests pass')


def main():
    if '--test' in sys.argv:
        return _test()
    want = [a for a in sys.argv[1:] if a in ('nfl', 'nba', 'cbb', 'nhl')] or ['nfl', 'nba', 'cbb', 'nhl']
    for s in want:
        try:
            d = {'nfl': nfl, 'nba': nba, 'cbb': cbb, 'nhl': nhl}[s]()
        except Exception as e:                    # one sport failing keeps its last table
            print(f'backup watch {s}: not updated ({type(e).__name__}: {str(e)[:160]})')
            continue
        try:
            import photos
            photos.attach(s, d['rows'])         # each backup's photo and team logo from the sport's board
        except Exception as e:
            print(f'backup watch {s}: photos not attached ({e})')
        import backup_age
        backup_age.apply(s, d['rows'])              # ranked by xGap: the gap projected two seasons on, with the age gap
        json.dump(clean(d), open(os.path.join(ROOT, 'data', f'backup_{s}.json'), 'w'), indent=1)
        print(f"backup watch {s}: {len(d['rows'])} backups above the starter")


if __name__ == '__main__':
    main()
