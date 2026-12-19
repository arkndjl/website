#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NBA.com Inside the Game tables (Dec 19 2026), kept as a dated forward log.

stats.nba.com serves these only as season totals from 2025-26 on (DateFrom / DateTo are ignored), so the one way to
test them point in time is to keep what they say on each date: a first half is the snapshot at the midpoint and a
second half is the season's end minus it. Nothing here feeds a model or a page yet (scripts/research/nba_itg_dec19/).

    python3 scripts/nba_itg.py            pull this season, write a snapshot when a week has passed since the last
                                          (by hand: no workflow runs it)
    python3 scripts/nba_itg.py --force    pull and write today regardless
    python3 scripts/nba_itg.py --test     self-check on a made-up table

Snapshots: scripts/data/snaps/nba_itg/<season>/<yyyy-mm-dd>.json.gz, one a week at most:
  team_offense / team_defense   ballscreensteam totals (possessions, points, screens, screener and handler actions,
                                each coverage count), one row a team
  def_bh / def_sc               ballscreensplayer defense pairs summed by the ball handler's defender and by the
                                screener's defender (screens, possessions, points, coverage counts)
  off_bh / off_sc               offense pairs summed by ball handler and by screener (screens, possessions, points,
                                roll / pop / slip / ghost)
  gravity, leverage, shotq      the leaderboards as served (NBA.com's own minimums)
  zone_offense / zone_defense   zonedefenseteamleaders, possessions in and out of zone and points a possession
A run that cannot reach stats.nba.com prints so and leaves the log as it is. GitHub's runners are refused (Dec 19: the
read times out), so the script is run by hand from a home connection, or the same tables are fetched from an
nba.com/inside-the-game page in a desktop browser: 2026-27/2026-12-19.json.gz came that way, a slim copy with only the
columns the registered tests read (its `src` says so), and every table keeps these names for the columns it has.
"""
import datetime as dt
import glob
import gzip
import json
import os
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAP = os.path.join(ROOT, 'scripts', 'data', 'snaps', 'nba_itg')
BASE = 'https://stats.nba.com/stats/'
HDR = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
                     'Chrome/131.0 Safari/537.36',
       'Referer': 'https://www.nba.com/', 'Origin': 'https://www.nba.com', 'Accept': 'application/json'}
DAYS = 7

TEAM = ['GP', 'TEAM_POSS', 'POSS', 'PTS', 'BALL_SCREENS', 'SCREENS_REJECTED', 'BH_RESCREEN', 'BH_SNAKE', 'SC_ROLL',
        'SC_POP', 'SC_SLIP', 'SC_GHOST', 'BH_DEF_OVER', 'BH_DEF_UNDER', 'BH_DEF_SWITCH', 'BH_DEF_BLITZ',
        'SC_DEF_UP_TO_TOUCH', 'SC_DEF_DROP', 'SC_DEF_SHOW', 'SC_DEF_CONTAIN', 'SC_DEF_SWITCH', 'SC_DEF_BLITZ']
PAIR = ['BALL_SCREENS', 'POSS', 'PTS', 'SCREENS_REJECTED', 'SC_ROLL', 'SC_POP', 'SC_SLIP', 'SC_GHOST', 'BH_DEF_OVER',
        'BH_DEF_UNDER', 'BH_DEF_SWITCH', 'BH_DEF_BLITZ', 'SC_DEF_UP_TO_TOUCH', 'SC_DEF_DROP', 'SC_DEF_SHOW',
        'SC_DEF_CONTAIN', 'SC_DEF_SWITCH', 'SC_DEF_BLITZ']
GRAV = ['PLAYERID', 'FIRSTNAME', 'LASTNAME', 'TEAMABBREVIATION', 'GAMESPLAYED', 'MINUTES', 'FRAMES',
        'AVGGRAVITYSCORE', 'AVGONBALLPERIMETERGRAVITYSCORE', 'AVGOFFBALLPERIMETERGRAVITYSCORE',
        'AVGONBALLINTERIORGRAVITYSCORE', 'AVGOFFBALLINTERIORGRAVITYSCORE']
LEV = ['PLAYERID', 'FIRSTNAME', 'LASTNAME', 'TEAMABBREVIATION', 'GAMESPLAYED', 'MINUTES', 'OFFENSE', 'DEFENSE',
       'FULL', 'SHOOTING', 'TURNOVERS', 'REBOUNDS', 'CREATION', 'ONBALLDEF']
SQ = ['PLAYERID', 'PLAYERNAME', 'TEAMABBREVIATION', 'FGA', 'FG3A', 'AVGSHOTQUALITY', 'AVGSHOTQUALITY2PT',
      'AVGSHOTQUALITY3PT', 'FGPCT', 'FGPCTABOVEEXPECTED', 'FG3PCT', 'FG3PCTABOVEEXPECTED', 'AVGDEFENDERBALLDISTANCE',
      'AVGDEFENDERPRESSURESCORE']
ZONE = ['GP', 'POSS', 'POSS_ZONE', 'POSS_ZONE_PTS', 'PCT_POSS_ZONE', 'PTS_PER_POSS_ZONE', 'PTS_PER_POSS_NO_ZONE']


def season(today=None):
    sys.path.insert(0, os.path.join(ROOT, 'scripts'))
    try:
        import season as S
        y = int(S.season('nba', today))
    except Exception:
        t = today or dt.date.today()
        y = t.year + (t.month >= 8)
    return f'{y - 1}-{str(y)[2:]}'


def get(res, **q):
    p = {'LeagueID': '00', 'SeasonType': 'Regular Season', **q}
    req = urllib.request.Request(BASE + res + '?' + urllib.parse.urlencode(p), headers=HDR)
    with urllib.request.urlopen(req, timeout=45) as r:
        d = json.loads(r.read())
    for v in d.values():
        if isinstance(v, list):
            return v
    rs = (d.get('resultSets') or [d.get('resultSet')])[0]
    return [dict(zip(rs['headers'], row)) for row in rs['rowSet']]


def rnd(v):
    return round(v, 4) if isinstance(v, float) else v


def table(rows, key, cols):
    return {'cols': [key] + cols, 'rows': [[r.get(key)] + [rnd(r.get(c)) for c in cols] for r in rows]}


def agg(rows, idk, namek):
    out = {}
    for r in rows:
        pid = r.get(idk)
        if not pid:
            continue
        o = out.setdefault(pid, {'id': pid, 'n': r.get(namek), 'tm': r.get('TEAM_ABBREVIATION')})
        for c in PAIR:
            o[c] = o.get(c, 0) + (r.get(c) or 0)
    return {'cols': ['id', 'n', 'tm'] + PAIR, 'rows': [[o[k] if k in o else 0 for k in ['id', 'n', 'tm'] + PAIR]
                                                     for o in sorted(out.values(), key=lambda o: o['id'])]}


def pull(s):
    snap = {'season': s, 'asof': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')}
    for side in ('offense', 'defense'):
        snap['team_' + side] = table(get('ballscreensteam', Season=s, PerMode='Totals', TypeGrouping=side,
                                         minBallScreens='25'), 'TEAM_ABBREVIATION', TEAM)
        time.sleep(1.5)
    d = get('ballscreensplayer', Season=s, PerMode='Totals', TypeGrouping='defense', minBallScreens='Y')
    snap['def_bh'] = agg(d, 'BALL_HANDLER_DEFENDER_PLAYER_ID', 'BALL_HANDLER_DEFENDER_PLAYER_NAME')
    snap['def_sc'] = agg(d, 'SCREENER_DEFENDER_PLAYER_ID', 'SCREENER_DEFENDER_PLAYER_NAME')
    time.sleep(1.5)
    o = get('ballscreensplayer', Season=s, PerMode='Totals', TypeGrouping='offense', minBallScreens='Y')
    snap['off_bh'] = agg(o, 'BALL_HANDLER_PLAYER_ID', 'BALL_HANDLER_PLAYER_NAME')
    snap['off_sc'] = agg(o, 'SCREENER_PLAYER_ID', 'SCREENER_PLAYER_NAME')
    for name, res, cols in (('gravity', 'gravityleaders', GRAV), ('leverage', 'leverageleaders', LEV),
                            ('shotq', 'shotqualityleaders', SQ)):
        time.sleep(1.5)
        rows = get(res, Season=s)
        snap[name] = {'cols': cols, 'rows': [[rnd(r.get(c)) for c in cols] for r in rows]}
    for side in ('offense', 'defense'):
        time.sleep(1.5)
        snap['zone_' + side] = table(get('zonedefenseteamleaders', Season=s, type=side), 'TEAM_ABBREVIATION', ZONE)
    return snap


def check(snap):
    """A pull that came back thin is not written: 30 teams a side and some players in every table."""
    bad = [k for k in ('team_offense', 'team_defense', 'zone_offense', 'zone_defense') if len(snap[k]['rows']) != 30]
    bad += [k for k in ('def_bh', 'def_sc', 'off_bh', 'off_sc', 'gravity', 'leverage', 'shotq') if not snap[k]['rows']]
    return bad


def last(s):
    fs = sorted(glob.glob(os.path.join(SNAP, s, '*.json.gz')))
    return os.path.basename(fs[-1])[:10] if fs else None


def main(force=False):
    s = season()
    today = dt.date.today().isoformat()
    prev = last(s)
    if not force and prev and (dt.date.fromisoformat(today) - dt.date.fromisoformat(prev)).days < DAYS:
        print(f'nba_itg: last snapshot {prev}, next after {DAYS} days')
        return 0
    try:
        snap = pull(s)
    except Exception as e:  # cloud hosts are often refused; the log keeps what it has
        print(f'nba_itg: stats.nba.com not reached ({type(e).__name__}: {e}); log unchanged')
        return 0
    bad = check(snap)
    if bad:
        print('nba_itg: thin pull, not written:', ', '.join(bad))
        return 0
    os.makedirs(os.path.join(SNAP, s), exist_ok=True)
    p = os.path.join(SNAP, s, today + '.json.gz')
    with gzip.open(p, 'wt') as f:
        json.dump(snap, f, separators=(',', ':'))
    print('nba_itg: wrote', os.path.relpath(p, ROOT), {k: len(v['rows']) for k, v in snap.items() if isinstance(v, dict)})
    return 0


def _test():
    rows = [{'BALL_HANDLER_DEFENDER_PLAYER_ID': 1, 'BALL_HANDLER_DEFENDER_PLAYER_NAME': 'A', 'TEAM_ABBREVIATION': 'NYK',
             'BALL_SCREENS': 10, 'POSS': 6, 'PTS': 7},
            {'BALL_HANDLER_DEFENDER_PLAYER_ID': 1, 'BALL_HANDLER_DEFENDER_PLAYER_NAME': 'A', 'TEAM_ABBREVIATION': 'NYK',
             'BALL_SCREENS': 5, 'POSS': 4, 'PTS': 3},
            {'BALL_HANDLER_DEFENDER_PLAYER_ID': None, 'BALL_SCREENS': 99}]
    a = agg(rows, 'BALL_HANDLER_DEFENDER_PLAYER_ID', 'BALL_HANDLER_DEFENDER_PLAYER_NAME')
    r = dict(zip(a['cols'], a['rows'][0]))
    assert len(a['rows']) == 1 and r['BALL_SCREENS'] == 15 and r['POSS'] == 10 and r['PTS'] == 10, r
    thin = {k: {'rows': []} for k in ('team_offense', 'team_defense', 'zone_offense', 'zone_defense', 'def_bh',
                                       'def_sc', 'off_bh', 'off_sc', 'gravity', 'leverage', 'shotq')}
    assert len(check(thin)) == 11
    assert season(dt.date(2026, 12, 19)) in ('2026-27',)
    print('nba_itg: ok')


if __name__ == '__main__':
    if '--test' in sys.argv:
        _test()
    else:
        sys.exit(main('--force' in sys.argv))
