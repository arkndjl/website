#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The current AP Top 25 and Coaches Poll for college basketball from ESPN (free site API) -> data/cbb_polls.json, shown
beside the ARK Ranking (layouts/shortcodes/cbbpower.html) and in its Top 25 graphic. Runs daily in the cbb-board
workflow, so each Monday's release is up the next run. Display only: the game model doesn't read polls (poll terms
failed the backtest, scripts/poll_research.py).

    python3 scripts/cbb_polls_live.py"""
import datetime as dt
import json
import os
import re
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'data', 'cbb_polls.json')
URL = 'https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/rankings'


def local(url):
    m = re.search(r'/ncaa/500/(\d+)\.png', url or '')      # the school logo as the site serves it: a hotlinked one can't be saved in a GFX
    return f'/img/cfb/logos/{m[1]}.png' if m and os.path.exists(os.path.join(os.path.dirname(HERE), 'static', 'img', 'cfb', 'logos', f'{m[1]}.png')) else url or None


def team(x):
    t = x.get('team') or {}
    return {'tid': str(t.get('id', '')), 'team': t.get('location') or t.get('nickname') or '', 'logo': local(t.get('logo')),
            'rec': x.get('recordSummary') or None, 'pts': x.get('points'), 'fpv': x.get('firstPlaceVotes') or None}


CORE = 'https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/rankings'


def get(u):
    with urllib.request.urlopen(u.replace('http://', 'https://'), timeout=30) as r:
        return json.load(r)


def named(r):
    """a core-API poll in the site feed's shape: its rows name a team by link only, so the school, logo and record come
    from the live ranking (data/cbb_games.json, every D-I team)"""
    pw = {str(x['id']): x for x in json.load(open(os.path.join(os.path.dirname(OUT), 'cbb_games.json')))['power']}
    def row(x):
        i = re.search(r'/teams/(\d+)', (x.get('team') or {}).get('$ref') or '')
        p = pw.get(i[1] if i else '') or {}
        return {**x, 'recordSummary': p.get('rec'), 'team': {'id': i[1] if i else '', 'location': p.get('t'), 'logo': p.get('logo')}}
    return {**r, 'ranks': [row(x) for x in r.get('ranks') or []], 'others': [row(x) for x in r.get('others') or []]}


def main():
    d = get(URL)
    out = {'asof': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'polls': {}}
    rankings = list(d.get('rankings') or [])
    if not any(r.get('type') == 'ap' and r.get('ranks') for r in rankings):
        # the site feed drops a poll that has no release this week (the AP over the holidays): the core API keeps the
        # latest one, shown with its own date
        try:
            rankings += [named(r) for r in (get(i['$ref']) for i in get(CORE).get('items') or []) if r.get('type') == 'ap']
        except (OSError, ValueError, KeyError) as e:
            print('cbb polls: no AP poll from the core API:', e)
    for r in rankings:
        key = 'ap' if r.get('type') == 'ap' else 'coaches' if r.get('type') == 'usa' or 'Coaches' in (r.get('name') or '') else None
        if not key or key in out['polls'] or not r.get('ranks'):
            continue
        occ = r.get('occurrence') or {}
        out['polls'][key] = {'name': r.get('name'), 'date': (r.get('date') or '')[:10], 'week': occ.get('displayValue') or occ.get('value'),
                             'season': (r.get('season') or {}).get('year'),
                             'ranks': [{'rk': x['current'], 'prev': x.get('previous') or None, **team(x)} for x in r['ranks']],
                             'others': [team(x) for x in r.get('others') or [] if x.get('points')]}
    if not out['polls']:
        raise SystemExit('no polls in the ESPN feed; keeping the last file')
    with open(OUT, 'w') as f:
        json.dump(out, f, separators=(',', ':'))
    print('cbb polls:', ', '.join(f"{k} {v['week']} ({v['date']}) #1 {v['ranks'][0]['team']}" for k, v in out['polls'].items()))


if __name__ == '__main__':
    main()
