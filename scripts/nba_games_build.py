# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The NBA game model's daily build (python3 scripts/nba_games.py; stdlib): the next two slates' projections, power
rankings and a simulated rest of the season. Writes data/nba_games.json.

Tonight's lineups come from ESPN's rosters and the NBA's latest official injury report (pdftotext), with ESPN's
injury list for anyone the report doesn't cover (day-to-day read as questionable). Lines are the median of ESPN's
books at build time; a game's projection is logged each run until tip, so the season's record against the line is
graded on the last projection made before the game.

Season odds: 10,000 simulated rests of the season, seeded by the NBA's tiebreakers (Table), then the play-in and the
playoffs. The NBA Cup final is on the schedule but out of the standings.
"""
import datetime as dt
import json
import math
import os
import random
import re
import subprocess
import sys
import urllib.request
from collections import defaultdict
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nba_espn as E
import nba_games as N
import cover as CV

ET = ZoneInfo('America/New_York')
EAST = {'ATL', 'BOS', 'BKN', 'CHA', 'CHI', 'CLE', 'DET', 'IND', 'MIA', 'MIL', 'NY', 'ORL', 'PHI', 'TOR', 'WSH'}
WEST = set(E.TEAMS) - EAST
DIV = {'BOS': 'Atl', 'BKN': 'Atl', 'NY': 'Atl', 'PHI': 'Atl', 'TOR': 'Atl', 'CHI': 'Cen', 'CLE': 'Cen', 'DET': 'Cen',
       'IND': 'Cen', 'MIL': 'Cen', 'ATL': 'SE', 'CHA': 'SE', 'MIA': 'SE', 'ORL': 'SE', 'WSH': 'SE',
       'DEN': 'NW', 'MIN': 'NW', 'OKC': 'NW', 'POR': 'NW', 'UTAH': 'NW', 'GS': 'Pac', 'LAC': 'Pac', 'LAL': 'Pac',
       'PHX': 'Pac', 'SAC': 'Pac', 'DAL': 'SW', 'HOU': 'SW', 'MEM': 'SW', 'NO': 'SW', 'SA': 'SW'}
SIMS = 10000
DRAFT_EVERY = 10                                     # every 10th simulated draft order is kept (1,000) for the CBB mock
DRAFT_OUT = os.path.join(N.ROOT, 'data', 'nba_draft_order.json')
# uncertainty in a team's true rating over the rest of the season, points, drawn once a simulated season: variance
# a + b x share of the season left, measured walk-forward on the ratings the sims use at checkpoints through each season
# (data/nba_season_sd.json, scripts/nba_kalman_research.py --sims --write; Oct 2026: sd 3.7 at the opener and 2.9 at the
# end, where the old 3.7 x sqrt(share left), floor 1.5, fell to 1.6 though late-season ratings still missed by ~3:
# trades, injuries and resting keep moving teams). Per-team Kalman variances add nothing to it held out.
try:
    _SSD = json.load(open(os.path.join(N.ROOT, 'data', 'nba_season_sd.json')))
    RATING_A, RATING_B = _SSD['a'], _SSD['b']
except (OSError, ValueError, KeyError):
    RATING_A, RATING_B = 8.5, 5.5
ESPN_STATUS = {'Out': 'Out', 'Doubtful': 'Doubtful', 'Questionable': 'Questionable', 'Day-To-Day': 'Questionable',
               'Probable': 'Probable', 'Suspension': 'Out', 'Available': 'Available'}
REPORT = 'https://ak-static.cms.nba.com/referee/injury/Injury-Report_{d}_{t}.pdf'

DIVS = {d: frozenset(t for t in DIV if DIV[t] == d) for d in set(DIV.values())}
EAST, WEST = frozenset(EAST), frozenset(WEST)


def cup_final(cur):
    """the NBA Cup final's id: a regular-season game on ESPN's schedule that doesn't count in the standings (the
    last neutral game of the Cup's Las Vegas week in December, alone on its day; from 2023-24)"""
    days = defaultdict(list)
    for g in cur:
        if g['n'] and g['t'] == 2 and g['S'] >= 2024:
            d = N.tipdt(g).astimezone(ET).date()
            if d.month == 12 and 7 <= d.day <= 21:
                days[d].append(g)
    last = max(days, default=None)
    return days[last][0]['id'] if last and len(days[last]) == 1 else None


def current_season(today=None):
    t = today or dt.date.today()
    return t.year + 1 if t.month >= 8 else t.year


# ---------------------------------------------------------------- tonight's lineups
def official_report(now):
    """the latest official report (ET, last 14 hours) with games dated today: {(away, home): {name key: status}} for
    today's games only, its time, or ({}, None)"""
    try:
        import nba_inj_hist as I
    except Exception:          # noqa: BLE001
        return {}, None
    for back in range(0, 14 * 4):
        t = now - dt.timedelta(minutes=15 * back)
        h12 = t.hour % 12 or 12
        ap = 'AM' if t.hour < 12 else 'PM'
        mm = t.minute // 15 * 15
        names = [f'{h12:02d}_{mm:02d}{ap}'] + ([f'{h12:02d}{ap}'] if mm == 0 else [])
        for nm in names:
            try:
                req = urllib.request.Request(REPORT.format(d=t.date().isoformat(), t=nm), headers={'User-Agent': E.UA})
                pdf = urllib.request.urlopen(req, timeout=20).read()
                txt = subprocess.run(['pdftotext', '-layout', '-', '-'], input=pdf, capture_output=True, timeout=60).stdout.decode('utf-8', 'replace')
                rep = {(E.team(I.ABBR.get(a, a)), E.team(I.ABBR.get(h, h))): {N.norm(k): v for k, v in d.items()}
                       for (a, h), d in I.parse(txt, now.date()).items()}
                if rep:
                    return rep, t.isoformat(timespec='seconds')     # with its ET offset (Hugo needs seconds)
            except Exception:  # noqa: BLE001
                continue
    return {}, None


def espn_injuries():
    """{espn athlete id: status} from ESPN's league injury list"""
    j = E.get(f'{E.SITE}/injuries') or {}
    out = {}
    for t in j.get('injuries', []):
        for i in t.get('injuries', []):
            a = i.get('athlete') or {}
            m = None
            for l in a.get('links', []):
                m = m or re.search(r'/id/(\d+)', l.get('href', ''))
            st = ESPN_STATUS.get(i.get('status'))
            if m and st:
                out[m.group(1)] = st
    return out


from nfl_games import IG    # noqa: E402  in-game news phrases ("won't return", "exits"), shared with the NFL reader
RW_NBA = {'Out (season)': 'Out', 'Out': 'Out', 'Doubtful': 'Doubtful', 'Questionable': 'Questionable', 'Probable': 'Probable',
          'Active': 'Available'}


def rotowire_injuries(ros):
    """{espn athlete id: (status, epoch s)} from RotoWire's injury news (scripts/rotowire.py; polled every half hour,
    once more here), the newest item per player with a status, the last 3 days."""
    import time
    try:
        import rotowire as RW
        RW.refresh('basketball')
        out, mt = {}, {}
        for it in RW.items('basketball', since=time.time() - 3 * 86400):
            st = RW_NBA.get(RW.item_status(it))
            t = E.team(it['abbr'])
            if not st or t not in ros:
                continue
            if t not in mt:
                mt[t] = RW.matcher([{'id': k, 'name': v} for k, v in ros[t].items()], team=None, pos=None)
            hit, _ = mt[t].find(it['player'])
            if hit:
                out[hit['id']] = (st, it['ts'], it['head'])
        return out
    except Exception as e:  # noqa: BLE001
        print('nba games: RotoWire news unavailable:', e)
        return {}


def rotowire_long(ros):
    """{espn athlete id: est. return yyyy-mm-dd or None (season)} for players out for the season or for weeks by their
    RotoWire injury card (scripts/rotowire_history.py)"""
    try:
        import rotowire as RW
        out, mt = {}, {}
        for v in RW.long_term('basketball'):
            t = E.team(v['abbr'])
            if t not in ros:
                continue
            if t not in mt:
                mt[t] = RW.matcher([{'id': k, 'name': x} for k, x in ros[t].items()], team=None, pos=None)
            hit, _ = mt[t].find(v['player'])
            if hit:
                out[hit['id']] = None if v['season'] else (v['ret'] or (v['window'] or [None, None])[1])
        return out
    except Exception as e:  # noqa: BLE001
        print('nba games: RotoWire long-term injuries unavailable:', e)
        return {}


def rosters():
    """{team: {espn id: name}} from ESPN's team rosters"""
    out = {}
    for t in sorted(E.TEAMS):
        j = E.get(f'{E.SITE}/teams/{t.lower()}/roster')
        if j and j.get('athletes'):
            out[t] = {a['id']: a.get('displayName', '') for a in j['athletes']}
    return out


# ---------------------------------------------------------------- build
def build():
    F = json.load(open(N.FIT))
    feats, b, tb, sd, tsd = F['feats'], F['coef'], F['tcoef'], F['sd'], F['tsd']
    P = F['P']
    now = dt.datetime.now(dt.timezone.utc)
    S = current_season()
    hist, names = N.load_hist()
    have = {g['S'] for g in hist}
    games = list(hist)
    cur = []
    for s in range(max(have) + 1, S + 1):
        for r in N.season_games(s, live=(s == S)):
            names.update(r.pop('nm', {}))
            if s < S and not r['fin']:
                continue
            (cur if s == S else games).append(r)
    if not cur:
        return print('nba games: no schedule yet for', S)
    games += [g for g in cur if g['fin']]
    upcoming = [g for g in cur if not g['fin']]
    # live: rosters and today's statuses
    ros = rosters()
    for t, ps in ros.items():
        names.update(ps)
    if F['params'].get('rk') and S - 1 not in N.draft():
        N.write_draft(S - 1, S - 1)                 # the summer's draft, once (rookie priors)
        N._DR.clear()
    # past games walk with the reports the fit walked them with (the season in progress read off the NBA's PDFs)
    # day-before reports (scripts/nba_play.py reads them): this season's finished games and today's slate
    etd = now.astimezone(ET).date()
    prev = N.load_prev([g for g in cur if g['fin'] or N.tipdt(g).astimezone(ET).date() == etd]) if N.PLAY_MODEL else None
    m = N.Model(names, P, inj=N.load_inj(cur), prev=prev, **F['params'])
    for g in games:
        m.feats(g); m.update(g)
    if m.season != S:
        m.new_season(S)
    for t, ps in ros.items():                       # tonight's rosters replace the ones the walk inferred
        for p in list(m.members[t]):
            if p not in ps:
                m.members[t].discard(p); m.team.pop(p, None)
        for p in ps:
            m.set_team(p, t)
    rep, rep_at = official_report(now.astimezone(ET))
    espn = espn_injuries()
    # RotoWire's news, dated: counts for a team's next game when it's newer than the team's last tip-off (older news
    # was about that game) and, on game day, newer than the NBA's report (a late scratch or upgrade after it)
    rwn = rotowire_injuries(ros)
    rlong = rotowire_long(ros)        # out for weeks or the season: Out for a game before his estimated return
    last_tip = defaultdict(float)
    for g in cur:
        if g['fin']:
            for t in (g['h'], g['a']):
                last_tip[t] = max(last_tip[t], N.tipdt(g).timestamp())
    rep_ts = dt.datetime.fromisoformat(rep_at).timestamp() if rep_at else 0.0
    nowiso = now.strftime('%Y-%m-%dT%H:%M:%SZ')
    days = sorted({N.tipdt(g).astimezone(ET).date() for g in upcoming})
    slate = set(days[:2])
    try:
        old = json.load(open(N.OUT))
    except (OSError, ValueError):
        old = {}
    log = old.get('log', {}) if old.get('season') == S else {}
    rows, proj = [], {}
    today = now.astimezone(ET).date()
    show = [g for g in cur if N.tipdt(g).astimezone(ET).date() in slate or (g['fin'] and N.tipdt(g).astimezone(ET).date() == today)]
    show_ids = {g['id'] for g in show}
    for g in upcoming:
        d = N.tipdt(g).astimezone(ET).date()
        st, src = {}, {}
        if d in slate:
            r_ = rep.get((g['a'], g['h'])) if d == today else None
            for t in (g['h'], g['a']):
                for p in m.roster(t):
                    k = N.norm(names.get(p, ''))
                    s_ = (r_ or {}).get(k) or espn.get(p)
                    w = rwn.get(p)
                    if w and w[1] > last_tip[t] and (not (r_ or {}).get(k) or w[1] > rep_ts):
                        st[k] = w[0]; src[p] = 'RotoWire'
                    elif s_:
                        st[k] = s_; src[p] = 'NBA' if (r_ or {}).get(k) else 'ESPN'
                    elif p in rlong and (rlong[p] is None or rlong[p] > d.isoformat()):
                        st[k] = 'Out'; src[p] = 'RotoWire'
            m.inj[g['id']] = st
        x, tx = m.feats(g)
        if g['id'] in show_ids:
            Vc = m._ctx
            inj = {}
            for side, t in (('home', g['h']), ('away', g['a'])):
                lst = []
                for p in m.roster(t):
                    k = N.norm(names.get(p, ''))
                    s_ = st.get(k)
                    if not s_ or s_ == 'Available':
                        continue
                    w_, n_ = m.role[p]
                    R = w_ / n_ if n_ else 0
                    pr = m.play_chance(p, t, s_, True, R)
                    pts = b.get('lin', 0.0) * (1 - pr) * R * (m.v(p) - N.REPL) / 48
                    if R >= 5:
                        lst.append({'name': names.get(p, ''), 'status': s_, 'p': round(pr, 2), 'min': round(R, 1),
                                    'xpm': round(m.v(p), 1), 'pts': round(pts, 1), 'src': src.get(p)})
                lst.sort(key=lambda z: -z['pts'])
                inj[side] = lst
            proj[g['id']] = (x, tx, inj, Vc)
        m.update(g)
    # rows for the page
    rec = defaultdict(lambda: [0, 0])
    cupf = cup_final(cur)
    for g in cur:
        if g['fin'] and g['t'] == 2 and g['id'] != cupf:
            w = g['hs'] > g['as']
            rec[g['h']][0 if w else 1] += 1; rec[g['a']][1 if w else 0] += 1
    # Polymarket US's main lines after its fee first (Novig only where Polymarket has no game); ESPN's DraftKings for the rest
    try:
        import polymarket
        NV = polymarket.book('nba')
    except Exception as e:
        print('polymarket:', e); NV = {}
    for g in show:
        if not g['fin'] and str(g['id']) in NV:
            g.update({k: v for k, v in NV[str(g['id'])].items() if k in ('L', 'T', 'mlH', 'mlA') and v is not None})
        if g['id'] not in proj:
            lg = log.get(g['id'])
            if not lg:
                continue
            r = dict(lg['row']); r['final'] = {'home': g['hs'], 'away': g['as']}
            rows.append(r)
            continue
        x, tx, inj, (Vh, Va, pace) = proj[g['id']]
        mar = sum(b[f] * x[f] for f in feats)
        tx['absm'] = abs(mar)
        tot = sum(tb.get(f, 0.0) * tx[f] for f in N.TFEATS)
        tip = N.tipdt(g).astimezone(ET)
        r = {'id': g['id'], 'tip': g['tip'], 'day': tip.date().isoformat(), 'time': tip.strftime('%-I:%M'),
             'home': g['h'], 'away': g['a'], 'neutral': bool(g['n']), 'po': g['t'] == 3,
             'margin': round(mar, 1), 'pHome': round(N.phi(mar / sd), 3), 'total': round(tot, 1),
             'hs': round((tot + mar) / 2, 1), 'as': round((tot - mar) / 2, 1),
             'parts': {f: round(b[f] * x[f], 1) for f in feats if f != 'home' or True},
             'elo': {'home': round(m.elo[g['h']]), 'away': round(m.elo[g['a']])},
             'rest': {'home': None, 'away': None},
             'line': g.get('L'), 'tline': g.get('T'), 'ml': {'home': g.get('mlH'), 'away': g.get('mlA')}, 'inj': inj}
        if 'b2b' in x:
            r['b2b'] = {'home': x['b2b'] > 0 or (x['b2b'] == 0 and False), 'away': x['b2b'] < 0}
        if r['line'] is not None:
            e = mar - r['line']
            r['edge'] = round(e, 1)
            # the chance as the line leaves it (scripts/cover.py), not the model as the truth
            cv = CV.chance('nba', 'spread', e)
            r['cover'] = round(cv if cv is not None else N.phi(abs(e) / sd), 3)
        if r['tline']:
            ov = CV.chance('nba', 'total', tot - r['tline'])
            r['over'] = round(ov if ov is not None else N.phi((tot - r['tline']) / tsd), 3)
        rows.append(r)
        if g['tip'] > nowiso:
            log[g['id']] = {'m': r['margin'], 'L': r['line'], 'tip': g['tip'], 'row': {k: v for k, v in r.items() if k != 'inj'}}
    rows.sort(key=lambda r: (r['tip'], r['id']))
    # the season against the line: the last projection logged before each game
    G = {g['id']: g for g in cur if g['fin']}
    w = l = p = 0
    for gid, lg in log.items():
        g = G.get(gid)
        if not g or lg.get('L') is None or lg['m'] == lg['L']:
            continue
        res = g['hs'] - g['as'] - lg['L']
        if res == 0:
            p += 1
        elif (res > 0) == (lg['m'] > lg['L']):
            w += 1
        else:
            l += 1
    res = {'season': S, 'label': f'{S - 1}-{str(S)[2:]}', 'asof': nowiso, 'days': [d.isoformat() for d in sorted(slate)],
           'games': rows, 'rec': {t: f'{v[0]}-{v[1]}' for t, v in rec.items()}, 'ats': {'w': w, 'l': l, 'p': p},
           'sd': sd, 'tsd': tsd, 'coef': b, 'test': F['test'], 'calib': F.get('calib'), 'P': P, 'report': rep_at,
           'log': log}
    # the ranking's injuries: each team's players on today's official report (its game today) or ESPN's list
    today_rep = {}
    for (a_, h_), d_ in (rep or {}).items():
        for t in (a_, h_):
            today_rep.setdefault(t, {}).update(d_)
    # RotoWire's news and long-term cards count here as in the slate's games (newer than the team's last tip, and on
    # game day newer than the league's report), so a star hurt last night drops his team before ESPN's list catches up
    tstat = {}
    today_iso = today.isoformat()
    for t in E.TEAMS:
        st_ = {}
        for p in m.roster(t):
            k = N.norm(names.get(p, ''))
            r_ = today_rep.get(t, {}).get(k)
            s_ = r_ or espn.get(p)
            w = rwn.get(p)
            # news from during the last game is left out here: in-game Outs played the next game 45% of the time
            # (scripts/research/ingame_nov17, 2024-26), not the ~0% an Out status gives
            ingame = w and IG.search(w[2]) and last_tip[t] <= w[1] <= last_tip[t] + 6 * 3600
            if w and not ingame and w[1] > last_tip[t] and (not r_ or w[1] > rep_ts):
                s_ = w[0]
            elif not s_ and p in rlong and (rlong[p] is None or rlong[p] > today_iso):
                s_ = 'Out'
            if s_:
                st_[p] = s_
        tstat[t] = st_
    res.update(season_views(m, F, cur, rec, proj, S, slate, tstat))
    try:                                       # ARK Ranking movement over the week (scripts/rank_moves.py)
        import rank_moves
        rank_moves.apply(res, res['power'], old, lambda r: r['t'], lambda r: r['rating'], sport='nba')
    except Exception as e:      # noqa: BLE001
        print('rank moves: failed', repr(e))
    if {k: v for k, v in old.items() if k != 'asof'} == json.loads(json.dumps({k: v for k, v in res.items() if k != 'asof'})):
        return print('nba games: no change')
    with open(N.OUT, 'w') as f:
        json.dump(res, f, separators=(',', ':'))
    print(f'nba games: {S}, {len(rows)} games on {", ".join(res["days"])}; report {rep_at}; model ATS {res["ats"]["w"]}-{res["ats"]["l"]}-{res["ats"]["p"]}')


# ---------------------------------------------------------------- standings
class Table:
    """A season's standings under the NBA's tiebreakers, from every game's margin (T.M, home minus away; set per
    simulated season). Two teams: head-to-head, division leader, division record (same division), conference
    record, record against the conference's playoff teams, against the other conference's, point differential.
    Three or more: division leader, head-to-head among the tied, division record (all one division), conference
    record, against the conference's playoff teams, point differential; any teams a step separates are ranked
    by it and each group still tied starts over (two-team rules for two). Division leaders are found first, by
    the same rules. Playoff teams: the top 10 by record in each conference (play-in included), ties at 10th in.
    Whatever is still tied after point differential: a coin flip."""
    def __init__(self, reg, rng):
        self.rng = rng
        self.M = [float(g['hs'] - g['as']) if g['fin'] else 0.0 for g in reg]
        self.tg = defaultdict(list)                  # team -> (game, opponent, +1 home / -1 away)
        self.pg = defaultdict(list)                  # (team, opponent) -> (game, sign)
        for i, g in enumerate(reg):
            self.tg[g['h']].append((i, g['a'], 1)); self.tg[g['a']].append((i, g['h'], -1))
            self.pg[g['h'], g['a']].append((i, 1)); self.pg[g['a'], g['h']].append((i, -1))

    def pct(self, t, opp):
        w = n = 0
        M = self.M
        for i, o, sg in self.tg[t]:
            if o in opp:
                n += 1
                w += M[i] * sg > 0
        return w / n if n else 0.5

    def ranked(self, group, lead, elig):
        if len(group) < 2:
            return list(group)
        M, pg = self.M, self.pg
        conf = EAST if group[0] in EAST else WEST
        one_div = len({DIV[t] for t in group}) == 1

        def h2h(t):
            w = n = 0
            for o in group:
                if o != t:
                    for i, sg in pg.get((t, o), ()):
                        n += 1
                        w += M[i] * sg > 0
            return w / n if n else 0.5
        crit = {'h2h': h2h,
                'lead': (lambda t: t in lead) if lead is not None else None,
                'div': (lambda t: self.pct(t, DIVS[DIV[t]])) if one_div else None,
                'conf': lambda t: self.pct(t, conf),
                'own': lambda t: self.pct(t, elig & conf),
                'other': lambda t: self.pct(t, elig - conf),
                'pd': lambda t: sum(M[i] * sg for i, _, sg in self.tg[t])}
        steps = ('h2h', 'lead', 'div', 'conf', 'own', 'other', 'pd') if len(group) == 2 else ('lead', 'h2h', 'div', 'conf', 'own', 'pd')
        for k in steps:
            c = crit[k]
            if c is None:
                continue
            v = {t: c(t) for t in group}
            vals = sorted(set(v.values()), reverse=True)
            if len(vals) > 1:
                out = []
                for x in vals:
                    out += self.ranked([t for t in group if v[t] == x], lead, elig)
                return out
        g = list(group)
        self.rng.shuffle(g)
        return g

    def order(self, teams, w, lead, elig):
        out = []
        for x in sorted({w[t] for t in teams}, reverse=True):
            grp = [t for t in teams if w[t] == x]
            out += self.ranked(grp, lead, elig) if len(grp) > 1 else grp
        return out

    def standings(self, w):
        """(East 1-15, West 1-15)"""
        elig = set()
        for conf in (EAST, WEST):
            cut = sorted((w[t] for t in conf), reverse=True)[9]
            elig |= {t for t in conf if w[t] >= cut}
        lead = {self.order(ts, w, None, elig)[0] for ts in DIVS.values()}
        return self.order(EAST, w, lead, elig), self.order(WEST, w, lead, elig)


def nba_bracket(BK, tal, sims):
    """data/brackets/nba.json: seed odds 1-10 and the projected bracket: the play-in (7 v 8, 9 v 10, the 7-8 loser v the
    9-10 winner), then 1-8 2-7 3-6 4-5, fixed bracket, best of seven"""
    proj, odds, sd = tal.project()
    secs, champ = [], {}
    for cn in ('East', 'West'):
        s10 = [r['t'] for r in proj[cn]]
        seed = {t: i + 1 for i, t in enumerate(s10)}
        g78 = BK.game(s10[6], s10[7], seed, odds, 'top10', 'playoff')
        g910 = BK.game(s10[8], s10[9], seed, odds, 'top10', 'playoff')
        l78 = s10[7] if g78['w'] == s10[6] else s10[6]
        g8 = BK.game(l78, g910['w'], seed, odds, 'top10', 'playoff')
        sds = s10[:6] + [g78['w'], g8['w']]
        ps = {t: i + 1 for i, t in enumerate(sds)}
        r1 = [BK.game(sds[i], sds[7 - i], ps, odds, 'playoff', 'r2') for i in range(4)]
        w = [g['w'] for g in r1]
        r2 = [BK.game(*sorted((w[0], w[3]), key=ps.get), ps, odds, 'r2', 'cf'), BK.game(*sorted((w[1], w[2]), key=ps.get), ps, odds, 'r2', 'cf')]
        cf = BK.game(*sorted([g['w'] for g in r2], key=ps.get), ps, odds, 'cf', 'conf')
        champ[cn] = cf['w']
        secs.append({'name': cn, 'rounds': [{'name': 'Play-in', 'games': [g78, g910, g8]}, {'name': 'First round', 'games': r1},
                                           {'name': 'Semifinals', 'games': r2}, {'name': 'Conf finals', 'games': [cf]}]})
    fg = BK.game(champ['East'], champ['West'], {}, odds, 'conf', 'title')
    secs.append({'name': 'Finals', 'rounds': [{'name': 'Finals', 'games': [fg]}], 'champ': {'t': fg['w'], 'p': odds.get(fg['w'], {}).get('title', 0.0)}})
    pay = BK.payload(dt.date.today().isoformat(), sims, tal, proj, odds, sd, secs,
                     [['top10', 'Top 10'], ['playoff', 'Playoff'], ['r2', 'Round 2'], ['cf', 'Conf finals'], ['conf', 'Finals'], ['title', 'Title']],
                     {t: {'n': t, 'a': t, 'logo': f'/img/nba/{t.lower()}.png'} for t in odds})
    BK.save('nba', pay)


# ---------------------------------------------------------------- power rankings and season odds
def season_views(m, F, cur, rec, proj, S, slate, tstat=None):
    """tstat: {team: {player: status}} today's injury report, ESPN's list and RotoWire's news; the ranking's rating
    counts it (the game model's lineup term at those statuses), the season sims' games past the slate at the no-report
    lineup (a player out for weeks is already at his missed-games streak's chance to play: forcing RotoWire's long-term
    outs to zero moved a team 0.4 points at most, Nov 17 2026, so it isn't done)"""
    b, sd = F['coef'], F['sd']
    tstat = tstat or {}
    teams = sorted(E.TEAMS)
    Lg = m.lg[0] / m.lg[1]
    pace = m.lgp[0] / m.lgp[1]
    net = lambda t: m.rate(m.off, t) - m.rate(m.dfn, t)
    mk = sum(m.mkt[t] for t in teams) / len(teams)

    def comp(t, injured=True):
        V = m.lineup(t)                              # every player at his chance to play, no report: norep
        c = {'elo': (m.elo[t] - 1505) / 28, 'eff': net(t) * (pace + m.rate(m.pace, t)) / 100, 'mkt': m.mkt[t] - mk,
             'lin': V - m.rate(m.base, t, 1.0), 'roster': V}
        if injured and tstat.get(t):                 # today's statuses, scaled like the game model's report part (rs)
            Vs = m.lineup(t, tstat[t], True)
            c['lin'] += (Vs - V) * (1 + m.rs)
            c['roster'] = Vs
        return sum(b.get(f, 0.0) * v for f, v in c.items())
    R0 = {t: comp(t, False) for t in teams}          # full strength: the season sims past the slate
    avg = sum(R0.values()) / len(R0)
    inj = {t: R0[t] - comp(t) for t in teams}
    R = {t: R0[t] - avg - inj[t] for t in teams}
    RL = {t: R0[t] - avg for t in teams}
    hfa = b.get('home', 0.0)
    # playoff series carry the game model's playoff Elo term (series log loss 2016-26 .609 -> .579, 10 of 11 seasons;
    # scripts/nba_sim_research.py)
    EP = {t: b.get('eloPo', 0.0) * (m.elo[t] - 1505) / 28 for t in teams}
    wins0 = {t: rec[t][0] if t in rec else 0 for t in teams}
    cupf = cup_final(cur)
    reg = [g for g in cur if g['t'] == 2 and g['id'] != cupf]
    rng = random.Random(7)
    T = Table(reg, rng)
    mus = []
    for i, g in enumerate(reg):
        if g['fin']:
            continue
        if g['id'] in proj:                          # the slate: its full projection (injuries, rest)
            x = proj[g['id']][0]
            mu = sum(b[f] * x[f] for f in F['feats'])
        else:
            mu = RL[g['h']] - RL[g['a']] + (0 if g['n'] else hfa)
        mus.append((i, g['h'], g['a'], mu))
    left = mus
    rsd = math.sqrt(RATING_A + RATING_B * min(1.0, len(left) / 1230))
    keys = ('playoff', 'playin', 'top6', 'conf', 'title')
    cnt = {t: dict.fromkeys(keys, 0) for t in teams}
    wsum = dict.fromkeys(teams, 0.0)
    import bracket as BK                             # seed odds and the projected bracket (scripts/bracket.py)
    # seeds 1-10 by the standings (7-10 into the play-in), then the playoff seeds 7 and 8 out of the play-in
    tal = BK.Tally({'East': 10, 'West': 10}, ['top10', 'playoff', 'r2', 'cf', 'conf', 'title'])

    def series(hi, lo, shock, need=4):
        """best of seven, the higher seed at home in games 1, 2, 5, 7"""
        wh = wl = 0
        for i in range(7):
            home = hi if i in (0, 1, 4, 6) else lo
            away = lo if home == hi else hi
            mu = RL[home] - RL[away] + shock[home] - shock[away] + hfa + EP[home] - EP[away]
            if rng.gauss(mu, sd) > 0:
                if home == hi: wh += 1
                else: wl += 1
            else:
                if away == hi: wh += 1
                else: wl += 1
            if wh == need or wl == need:
                break
        return hi if wh == need else lo

    def one(h, a, shock):
        return h if rng.gauss(RL[h] - RL[a] + shock[h] - shock[a] + hfa, sd) > 0 else a
    M0 = T.M
    # the draft order in each simulated season (scripts/nba_lottery.py): the lottery on the non-playoff teams, its own
    # random stream so the season odds don't move; every DRAFT_EVERY-th order is kept for the CBB mock's pick ranges
    import nba_lottery as LOT
    lrng = random.Random(2027)
    dcnt = {t: [0] * 60 for t in teams}
    orders = []
    for _s in range(SIMS):
        shock = {t: rng.gauss(0, rsd) for t in teams}
        w = dict(wins0)
        M = list(M0)                                 # every game's margin, home minus away: played, then simulated
        for i, h, a, mu in mus:
            d = rng.gauss(mu + shock[h] - shock[a], sd)
            M[i] = d
            w[h if d > 0 else a] += 1
        for t in teams:
            wsum[t] += w[t]
        T.M = M
        seeded = T.standings(w)
        tbk = {t: w[t] + rng.random() * 1e-3 for t in teams}       # Finals home court: record, then a coin flip
        champs, po = [], set()
        tal.season()
        for conf in (EAST, WEST):
            order = seeded[conf is WEST]
            cn = 'West' if conf is WEST else 'East'
            tal.seeds(cn, order[:10])
            for t in order[:10]:
                tal.reached(t, 'top10')
            for t in order[:6]:
                cnt[t]['top6'] += 1
            for t in order[6:10]:
                cnt[t]['playin'] += 1
            # play-in: 7 v 8, winner the 7 seed; 9 v 10, winner plays the 7-8 loser for the 8 seed
            s7, s8, s9, s10 = order[6:10]
            w78 = one(s7, s8, shock); l78 = s8 if w78 == s7 else s7
            w910 = one(s9, s10, shock)
            eighth = one(l78, w910, shock)
            seeds = order[:6] + [w78, eighth]
            for t in seeds:
                cnt[t]['playoff'] += 1
                po.add(t)
                tal.reached(t, 'playoff')
            r1 = [series(seeds[i], seeds[7 - i], shock) for i in range(4)]
            r2 = [series(*sorted((r1[0], r1[3]), key=seeds.index), shock), series(*sorted((r1[1], r1[2]), key=seeds.index), shock)]
            for t in r1:
                tal.reached(t, 'r2')
            for t in r2:
                tal.reached(t, 'cf')
            cf = series(*sorted(r2, key=seeds.index), shock)
            cnt[cf]['conf'] += 1
            tal.reached(cf, 'conf')
            champs.append(cf)
        hi, lo = sorted(champs, key=lambda t: -tbk[t])
        _ch = series(hi, lo, shock)
        cnt[_ch]['title'] += 1
        tal.reached(_ch, 'title')
        do = LOT.order(w, po, lrng, S)
        for t, (a1, a2) in do.items(): dcnt[t][a1 - 1] += 1; dcnt[t][a2 - 1] += 1
        if _s % DRAFT_EVERY == 0:
            orders.append([t for t, _ in sorted(do.items(), key=lambda x: x[1][0])] + [t for t, _ in sorted(do.items(), key=lambda x: x[1][1])])
    def _pw(x, y, k, _s):                                # the bracket's percent: the sim's own game or series, played out 3,000 times
        n, wn = 3000, 0
        for _ in range(n):
            sh = {x: rng.gauss(0, rsd), y: rng.gauss(0, rsd)}
            wn += (one(x, y, sh) if k == 'top10' else series(x, y, sh)) == x
        return wn / n
    BK.PW = _pw
    try:
        nba_bracket(BK, tal, SIMS)
    except Exception as e:                           # the bracket keeps its last file rather than stop the build
        print('nba bracket failed:', repr(e), flush=True)
    BK.PW = None
    power = []
    for t in teams:
        power.append({'t': t, 'cname': 'East' if t in EAST else 'West', 'rating': round(R[t], 1), 'elo': round(m.elo[t]),
                      'off': round(m.rate(m.off, t), 1), 'dfn': round(m.rate(m.dfn, t), 1),
                      'pace': round(pace + m.rate(m.pace, t), 1), 'mkt': round(m.mkt[t] - mk, 1),
                      'lineup': round(m.lineup(t), 1), 'full': round(RL[t], 1),
                      'inj': round(inj[t], 1) if abs(inj[t]) >= 0.1 else None,
                      'rec': f'{rec[t][0]}-{rec[t][1]}' if t in rec else '0-0', 'wins': round(wsum[t] / SIMS, 1),
                      **{k: round(cnt[t][k] / SIMS, 3) for k in keys},
                      # its own first-round pick: P(#1), P(top 4), expected slot (before trades)
                      'pick1': round(dcnt[t][0] / SIMS, 3), 'pick4': round(sum(dcnt[t][:4]) / SIMS, 3),
                      'xPick': round(sum((i + 1) * c for i, c in enumerate(dcnt[t][:30])) / SIMS, 1)})
    power.sort(key=lambda r: -r['rating'])
    for i, r in enumerate(power):
        r['rk'] = i + 1
    import rank_odds                  # 80% rank range and P(#1 / top 4) from the measured rating sd
    rank_odds.add(power, 'nba', len(left) / 1230)
    # team breakdowns for the power rankings' dropdowns (scripts/team_detail.py, display only): the rating split into
    # its inputs, and the schedule with each game left at the season sims' margin
    try:
        import team_detail
        comps = {}
        for t in teams:
            V = m.lineup(t)
            comps[t] = {'elo': b.get('elo', 0.0) * (m.elo[t] - 1505) / 28, 'eff': b.get('eff', 0.0) * net(t) * (pace + m.rate(m.pace, t)) / 100,
                        'mkt': b.get('mkt', 0.0) * (m.mkt[t] - mk), 'lin': b.get('lin', 0.0) * (V - m.rate(m.base, t, 1.0)), 'roster': b.get('roster', 0.0) * V,
                        'inj': -inj[t]}
        parts = team_detail.center(comps, R)
        mu_of = {i: mu for i, _, _, mu in mus}
        phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
        etd = lambda tip: (dt.datetime.strptime(tip[:16], '%Y-%m-%dT%H:%M') - dt.timedelta(hours=5)).strftime('%Y-%m-%d')
        sch = []
        for i, g in enumerate(reg):
            row = {'d': etd(g['tip']), 'h': g['h'], 'a': g['a'], 'n': bool(g['n'])}
            if g['fin']:
                row.update(hs=g['hs'], **{'as': g['as']})
            elif i in mu_of:
                row.update(m=mu_of[i], p=phi(mu_of[i] / sd))
            sch.append(row)
        S_ = team_detail.schedules(sch, teams)
        team_detail.save('nba', {t: {'parts': parts[t], 'sch': S_[t]} for t in teams})
    except Exception as e:            # the dropdowns keep the last file rather than stop the build
        print('team breakdowns failed:', repr(e), flush=True)
    with open(DRAFT_OUT, 'w') as f:
        json.dump({'asof': dt.date.today().isoformat(), 'season': S, 'sims': SIMS, 'kept': len(orders), 'teams': teams,
                   'orders': [[teams.index(t) for t in o] for o in orders],
                   '_readme': 'sampled 2-round draft orders (own picks, before trades) from the season sims: each row is 60 team indexes in pick order (scripts/nba_lottery.py)'},
                  f, separators=(',', ':'))
    return {'power': power, 'sims': SIMS, 'ratingSd': round(rsd, 2), 'left': len(left)}
