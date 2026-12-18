#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""1NT MVP tracker and player form (data/esea_mvps.json; 1NT > mvps and history tabs).

    python3 scripts/esea_mvps.py          # esea.yml, after fetch_esea.mjs
    python3 scripts/esea_mvps.py --test   # build and check, write nothing

Reads data/esea.json `mapLog` (fetch_esea.mjs): every official 1NT map, newest first, league, cups and qualifiers
(no queue rooms, so no pugs and no scrims). Two kinds of MVP, never added together:
  map MVP     the best ARK Rating on 1NT's side of a map (every official map, Bo1 included)
  series MVP  a Bo3 with 2+ maps played: series_mvp.mjs's pick (round-weighted series ARK Rating among players in at least
              half the series' rounds), carried on the mapLog row as `smvp`
Output: `count` = one row a player (maps, series, map MVPs, series MVPs, last of each), `log` = one row an MVP,
newest first (a series row first, then its maps, last map first), `form` = each player's maps in order [at, season, ARKRWA, ARK, rounds]
for the charts; `seasons` = season start times for the chart bands.
"""
import json
import re
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'esea_mvps.json')


def load(name):
    try:
        with open(os.path.join(ROOT, 'data', name)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def short_ev(ev):
    """'S53 NA Open9-10 West - Regular Season' -> 'regular season', a playoff stage -> 'playoffs', a cup keeps its name."""
    ev = str(ev or '')
    if re.search(r'playoff', ev, re.I) and not re.search(r'qualifier', ev, re.I):
        return 'playoffs'
    if re.search(r'regular season', ev, re.I):
        return 'regular season'
    return 'ESEA ' + ev if ev.startswith('League ') else ev


def build(E):
    L = E.get('mapLog')
    if not L:
        raise SystemExit('esea_mvps: no mapLog in data/esea.json yet')
    country = {}
    for rows in list((E.get('seasons') or {}).values()) + [E.get('players') or []]:
        for r in rows or []:
            if r.get('country'):
                country.setdefault(r['name'], r['country'])
    C, log, form, seasons = {}, [], {}, {}
    row = lambda n: C.setdefault(n, {'name': n, 'country': country.get(n), 'maps': 0, 'series': 0, 'mapMvps': 0,
                                     'seriesMvps': 0, 'lastMap': None, 'lastSeries': None})
    for m in sorted(L, key=lambda m: m.get('at') or 0):
        played = [x for x in m.get('maps') or [] if x.get('rf') is not None]
        if not played:
            continue
        if m.get('s') is not None:
            seasons[m['s']] = min(seasons.get(m['s'], m['at']), m['at'])
        seen = set()
        for i, x in enumerate(played):
            for p in x.get('p') or []:
                n = p[0]
                row(n)['maps'] += 1
                seen.add(n)
                if p[1] is not None or p[2] is not None:
                    form.setdefault(n, []).append([m['at'], m.get('s'), p[1], p[2], p[3]])
            if x.get('mvp'):
                q = row(x['mvp'])
                q['mapMvps'] += 1
                q['lastMap'] = m['at']
                me = next((p for p in x.get('p') or [] if p[0] == x['mvp']), None)
                log.append({'k': 'map', 'at': m['at'], 'i': i + 1, 'id': m.get('id'), 's': m.get('s'), 'ev': short_ev(m.get('ev')),
                            'po': bool(m.get('po')), 'bo': m.get('bo') or 1, 'opp': m.get('opp'), 'map': x.get('map'),
                            'rf': x['rf'], 'ra': x['ra'], 'name': x['mvp'],
                            'rwa': me[1] if me else None, 'rating': me[2] if me else None})
        if len(played) >= 2:
            for n in seen:
                row(n)['series'] += 1
            sm = m.get('smvp')
            if sm and sm.get('name'):
                q = row(sm['name'])
                q['seriesMvps'] += 1
                q['lastSeries'] = m['at']
                w = sum(1 for x in played if x['rf'] > x['ra'])
                log.append({'k': 'series', 'at': m['at'], 'i': 0, 'id': m.get('id'), 's': m.get('s'), 'ev': short_ev(m.get('ev')),
                            'po': bool(m.get('po')), 'bo': m.get('bo') or len(played), 'opp': m.get('opp'),
                            'map': None, 'rf': w, 'ra': len(played) - w, 'name': sm['name'],
                            'rwa': sm.get('rwa'), 'rating': sm.get('rating')})
    log.sort(key=lambda r: (-(r['at'] or 0), r['k'] != 'series', -r['i']))
    count = [q for q in C.values() if q['maps']]
    count.sort(key=lambda q: (-q['mapMvps'], -q['seriesMvps'], -q['maps']))
    form = {n: v for n, v in form.items() if len(v) >= 10}
    return {'asof': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
            'totals': {'maps': sum(len([x for x in m.get('maps') or [] if x.get('rf') is not None]) for m in L),
                       'series': sum(1 for m in L if len([x for x in m.get('maps') or [] if x.get('rf') is not None]) >= 2),
                       'seriesMvp': sum(1 for r in log if r['k'] == 'series'), 'from': min(m['at'] for m in L if m.get('at'))},
            'count': count, 'log': log, 'form': form,
            'seasons': [[s, at] for s, at in sorted(seasons.items())]}


def check(o):
    t = o['totals']
    assert sum(q['mapMvps'] for q in o['count']) == sum(1 for r in o['log'] if r['k'] == 'map'), 'map MVP count'
    assert sum(q['seriesMvps'] for q in o['count']) == t['seriesMvp'], 'series MVP count'
    assert sum(1 for r in o['log'] if r['k'] == 'map') <= t['maps'], 'one map MVP a map'
    assert all(r['k'] != 'series' or r['rf'] + r['ra'] >= 2 for r in o['log']), 'series MVPs need 2+ maps'
    ats = [r['at'] for r in o['log']]
    assert ats == sorted(ats, reverse=True), 'newest first'


def mock(E):
    """--test without a mapLog yet: the current season's matches in the mapLog shape."""
    out = []
    for m in E.get('matches') or []:
        ps = [x for x in m.get('maps') or [] if x.get('rf') is not None]
        if not m.get('result') or not ps:
            continue
        out.append({'id': m['id'], 'at': m['at'], 's': E.get('season'), 'ev': m.get('stage'), 'po': (m.get('best_of') or 1) > 1,
                    'bo': m.get('best_of') or 1, 'opp': (m.get('opp') or {}).get('name'), 'res': m['result'],
                    'smvp': m.get('smvp'),
                    'maps': [{'map': x['map'], 'rf': x['rf'], 'ra': x['ra'], 'mvp': x.get('mvp'),
                              'p': [[p['name'], p.get('rwa'), p.get('rating'), p.get('rounds')] for p in x.get('players') or []]} for x in ps]})
    return sorted(out, key=lambda m: -m['at'])


def main():
    E = load('esea.json')
    if '--mock' in sys.argv and not E.get('mapLog'):
        E['mapLog'] = mock(E)
    o = build(E)
    check(o)
    t = o['totals']
    print(f'mvps: {t["maps"]} maps, {t["series"]} series, {len(o["log"])} MVPs, {len(o["form"])} players charted', file=sys.stderr)
    if '--test' in sys.argv:
        print('esea_mvps --test: ok')
        return
    with open(OUT, 'w') as f:
        json.dump(o, f, separators=(',', ':'), allow_nan=False)


if __name__ == '__main__':
    main()
