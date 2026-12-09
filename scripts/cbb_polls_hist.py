#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Every weekly AP and coaches poll since 2013-14, with points and the teams receiving votes (ESPN core API).

    python3 scripts/cbb_polls_hist.py            # seasons not yet on file, and the current season again
    python3 scripts/cbb_polls_hist.py --all      # every season

-> scripts/data/public_ratings/cbb_polls.json.gz: {season: {poll: [{d: the poll's ET date, w: week, pts: {ESPN team id:
points}, tot: every point in the poll}]}}, polls in date order. poll = ap | coaches. A team's share is
13 x points / tot: its points per ballot over 25 (a ballot holds 325 points), 1 for a unanimous No. 1, 0 unranked.
A poll counts for games on the days after its date, never the day it came out.
"""
import gzip, json, os, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'data', 'public_ratings', 'cbb_polls.json.gz')
BASE = 'https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/seasons/%d/types/2/weeks/%d/rankings/%d?lang=en&region=us'
POLLS = {'ap': 1, 'coaches': 2}
FIRST = 2014


def get(u):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
            time.sleep(2 + 2 * i)
        except Exception:
            time.sleep(2 + 2 * i)
    return None


def et_day(iso):
    t = datetime.strptime(iso[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=timezone.utc) - timedelta(hours=5)
    return t.strftime('%Y-%m-%d')


def tid(ref):
    return ref.split('/teams/')[1].split('?')[0].split('/')[0]


def season(s):
    out = {}
    for name, pid in POLLS.items():
        rows, miss = [], 0
        for w in range(1, 24):
            d = get(BASE % (s, w, pid))
            if not d or not d.get('ranks'):
                miss += 1
                if miss >= 3:
                    break
                continue
            miss = 0
            pts = {}
            for r in d['ranks'] + (d.get('others') or []):
                p = float(r.get('points') or 0)
                if p > 0:
                    pts[tid(r['team']['$ref'])] = p
            when = d.get('date') or d.get('lastUpdated')
            if not when:                    # polls before 2018-19 carry no date: the poll week's first day (its Monday)
                wk = get((BASE % (s, w, pid)).split('/rankings/')[0] + '?lang=en&region=us') or {}
                when = wk.get('startDate')
            if pts and when:
                rows.append({'d': et_day(when), 'w': w, 'pts': pts, 'tot': sum(pts.values())})
        rows.sort(key=lambda r: r['d'])
        out[name] = rows
    return out


def load():
    return json.load(gzip.open(OUT)) if os.path.exists(OUT) else {}


def share_at(polls, s, poll='ap'):
    """-> f(team, ET day) = the team's share in the latest poll dated before the day (0 unranked or no poll yet),
    and f0(team) = its preseason share"""
    rows = (polls.get(str(s)) or {}).get(poll) or []
    days = [r['d'] for r in rows]

    def f(t, day):
        import bisect
        i = bisect.bisect_left(days, day) - 1
        if i < 0:
            return 0.0
        r = rows[i]
        return 13.0 * r['pts'].get(str(t), 0.0) / r['tot']

    def f0(t):
        if not rows:
            return 0.0
        return 13.0 * rows[0]['pts'].get(str(t), 0.0) / rows[0]['tot']
    return f, f0


def main():
    sys.path.insert(0, HERE)
    import season as SEASON
    try:
        cur = int(SEASON.season('cbb'))
    except Exception:
        n = datetime.now(timezone.utc); cur = n.year + (1 if n.month >= 7 else 0)
    P = load()
    for s in range(FIRST, cur + 1):
        if str(s) in P and s != cur and '--all' not in sys.argv:
            continue
        r = season(s)
        if s == cur and not r.get('ap') and P.get(str(s), {}).get('ap'):
            print(s, 'no polls read; kept the file', flush=True)
            continue
        P[str(s)] = r
        print(s, {k: len(v) for k, v in r.items()}, flush=True)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with gzip.open(OUT, 'wt') as f:
        json.dump(P, f, separators=(',', ':'))


if __name__ == '__main__':
    main()
