#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""1NT accolades (data/esea_accolades.json, the 1NT > accolades tab): the trophy case.

    python3 scripts/esea_accolades.py          # esea.yml, after esea_milestones.py
    python3 scripts/esea_accolades.py --test   # build and check, write nothing

Nothing is typed in; every line is read from files the 1NT workflow already writes, official maps only
(league, cups and qualifiers under the 1NT name; no pugs, no scrims).
  team      every ESEA season (data/esea_milestones.json): regular-season finish, playoff run and placing,
            promotion or relegation, prize money (FACEIT's Season Finals table in data/esea.json `format`;
            ESEA pays nothing below the Season Finals); best world and North America rank (ARKRANK world).
  cups      every non-ESEA competition 1NT played under its name (data/esea.json profile.split.cups):
            map W-L from LAURSEN_111's side, which is every 1NT map.
  players   division honors: a 1NT player's rank among every player in the division with 40% of the most
            maps (esea_milestones), shown when it is top 10 or inside the top 10% of the pool; map MVPs
            (best ARK Rating on 1NT's side of a league map, data/esea.json seasons + players); round MVPs and aces
            over every official 1NT map (data/esea.json allTime).
Shelf tiers: gold = a title, top 3 or top 1%; platinum = top 10 or top 3%; lilac = the rest (top 10%).
"""
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'esea_accolades.json')
STATS = ('rwa', 'ark', 'adr', 'kd', 'kpr', 'hs')
LABEL = {'rwa': 'ARKRWA', 'ark': 'ARK Rating', 'adr': 'ADR', 'kd': 'K/D', 'kpr': 'KPR', 'hs': 'HS%'}
TOPS = (1, 3, 5, 10, 25, 50, 100, 250)


def load(name):
    try:
        with open(os.path.join(ROOT, 'data', name)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def tier(r, n):
    if r <= 3 or r * 100 <= n:
        return 'gold'
    if r <= 10 or r * 100 <= 3 * n:
        return 'plat'
    return 'lilac'


def top(r):
    return next((t for t in TOPS if r <= t), None)


def honored(r, n):
    return bool(r) and n and (r <= 10 or r * 10 <= n)


def prize_of(p, table):
    """Season Finals prize for a placing [lo, hi] (FACEIT table rows like '5th–8th'); 0 outside it."""
    if not p or not p.get('finals') or not p['finals'].get('place'):
        return 0
    lo = p['finals']['place'][0]
    for lab, amt in table or []:
        nums = [int(x) for x in re.findall(r'\d+', lab)]
        if nums and nums[0] <= lo <= nums[-1]:
            return amt
    return 0


def cup_name(n):
    return re.sub(r'\s*(?:[-|]\s*\d+)$', '', str(n or '')).strip()


def build():
    M, E = load('esea_milestones.json'), load('esea.json')
    if not M.get('seasons'):
        raise SystemExit('esea_accolades: no data/esea_milestones.json seasons')
    table = (E.get('format') or {}).get('prizes') or []
    seasons, shelf = [], []
    for s in sorted(M['seasons'], key=lambda x: x['season']):
        sn, st, p = s['season'], s.get('standing') or {}, s.get('playoffs')
        div = s.get('div') or ''
        alive = bool(s.get('current') and p and p.get('series') and not p.get('out') and not p.get('champion'))
        prize = prize_of(p, table)
        row = {'s': sn, 'div': div, 'w': s.get('w'), 'l': s.get('l'),
               'rank': st.get('rank'), 'of': st.get('of'), 'tied': bool(st.get('tied')),
               'po': None, 'move': s.get('move'), 'from': s.get('from'), 'prize': prize,
               'live': bool(s.get('current')), 'at': s.get('end')}
        if p and (p.get('series') or p.get('name')):
            row['po'] = {'name': p.get('name'), 'w': p.get('w', 0), 'l': p.get('l', 0), 'place': p.get('place'),
                         'teams': p.get('teams'), 'champ': bool(p.get('champion')), 'alive': alive,
                         'out': p.get('out'),
                         'ser': [[q['res'], q.get('opp'), q.get('mw'), q.get('ml'), bool(q.get('ff'))] for q in p.get('series') or []]}
        seasons.append(row)
        at = s.get('end') or s.get('start')
        # shelf: titles and playoff runs, promotions, regular-season finishes inside the top 10%
        if row['po']:
            q = row['po']
            if q['champ']:
                shelf.append({'ic': 'cup', 't': 'gold', 'v': 'Champions', 'sub': f'S{sn} {q["name"]}', 'at': at, 's': sn})
            elif q['w'] or alive:
                pl = q.get('place')
                rng = (f'{pl[0]}' if pl[0] == pl[1] else f'{pl[0]}–{pl[1]}') if pl else None
                tr = 'plat' if pl and q.get('teams') and pl[0] * 4 <= q['teams'] else 'lilac'
                seed = f' · seed {"T-" if row["tied"] else ""}{row["rank"]}' if row['rank'] else ''
                shelf.append({'ic': 'cup', 't': tr, 'v': f'{q["w"]}–{q["l"]}', 'sub': f'S{sn} · seed {"T-" if row["tied"] else ""}{row["rank"]}' if row['rank'] else f'S{sn} playoffs',
                              'h': f'{q["name"]} playoffs{seed}, series {q["w"]}–{q["l"]}'
                                   + (f', place {rng} of {q["teams"]}' if rng and q.get('teams') else '')
                                   + (', still alive' if alive else (f', out vs {q["out"]}' if q.get('out') else '')),
                              'at': at, 's': sn, 'live': alive})
        if s.get('move') == 'up':
            shelf.append({'ic': 'up', 't': 'teal', 'v': div.split(' ')[0], 'sub': f'S{sn} promoted',
                          'h': f'promoted to {div} from {s.get("from")}', 'at': s.get('start') or at, 's': sn})
        if st.get('rank') and st.get('of') and s.get('rsDone') and honored(st['rank'], st['of']):
            shelf.append({'ic': 'medal', 't': tier(st['rank'], st['of']), 'v': f'{"T-" if st.get("tied") else ""}{st["rank"]}',
                          'sub': f'S{sn} of {st["of"]}', 'h': f'regular season {s.get("w")}–{s.get("l")}, {div}, playoff seed {st["rank"]}',
                          'at': at, 's': sn})
    W = M.get('world') or {}
    if (W.get('best') or {}).get('vrs'):
        b = W['best']
        shelf.append({'ic': 'globe', 't': 'plat', 'v': f'#{b["vrs"]}', 'sub': 'best world rank',
                      'h': f'ARKRANK world, #{b["vrs"]} of {b["of"]}, week of {b["d"]}', 'at': None, 's': None, 'd': b['d']})
    if (W.get('bestNa') or {}).get('na'):
        b = W['bestNa']
        shelf.append({'ic': 'globe', 't': 'lilac', 'v': f'#{b["na"]}', 'sub': 'best NA rank',
                      'h': f'North America, #{b["na"]} of {b["of"]}, week of {b["d"]}', 'at': None, 's': None, 'd': b['d']})
    shelf.sort(key=lambda x: (x['ic'] == 'globe', -(x.get('s') or 0), {'cup': 0, 'medal': 1, 'up': 2}.get(x['ic'], 3)))

    # cups and qualifiers
    split = ((E.get('profile') or {}).get('split') or {})
    cups = [{'name': cup_name(c.get('name')), 'at': c.get('at'), 'w': c.get('w', 0), 'l': c.get('l', 0), 'prize': 0}
            for c in split.get('cups') or [] if str(c.get('team') or '') == '1NT']

    # players
    mm = {}
    for sn, rows in (E.get('seasons') or {}).items():
        for r in rows or []:
            mm.setdefault(r['name'], {})[int(sn)] = r.get('mapMvps') or 0
    cur = M['seasons'][0]['season'] if M['seasons'][0].get('current') else None
    for r in E.get('players') or []:
        if cur:
            mm.setdefault(r['name'], {})[cur] = r.get('mapMvps') or 0
    at = {r['name']: r for r in (E.get('allTime') or {}).get('rows') or []}
    rmvp = {c.get('nick'): (c.get('t') or {}).get('mvp') for c in ((E.get('allTime') or {}).get('cache') or {}).values()}
    P = {}
    for s in M['seasons']:
        for r in s.get('players') or []:
            q = P.setdefault(r['name'], {'name': r['name'], 'country': r.get('country'), 'seasons': [], 'hon': []})
            if r.get('maps'):
                q['seasons'].append(s['season'])
            if not s.get('rsDone'):
                continue
            for k in STATS:
                rk = r.get(k + 'R')
                if honored(rk, s.get('pool')):
                    q['hon'].append({'s': s['season'], 'div': s.get('div'), 'k': LABEL[k], 'r': rk, 'n': s['pool'],
                                     'top': top(rk), 't': tier(rk, s['pool']), 'v': r.get(k)})
    players = []
    for n, q in P.items():
        a = at.get(n) or {}
        q['seasons'] = sorted(set(q['seasons']), reverse=True)
        q['maps'] = a.get('maps')
        q['mapMvps'] = sum((mm.get(n) or {}).values())
        q['mvps'] = rmvp.get(n)
        q['aces'] = a.get('aces')
        q['hon'].sort(key=lambda h: (-h['s'], h['r'] / h['n']))
        if q['maps'] or q['hon']:
            players.append(q)
    players.sort(key=lambda q: (-len(q['hon']), -(q['mapMvps'] or 0), -(q['maps'] or 0)))

    po = [x['po'] for x in seasons if x['po']]
    tot = {'seasons': len(seasons), 'po': len(po), 'serW': sum(x['w'] for x in po), 'serL': sum(x['l'] for x in po),
           'titles': sum(1 for x in po if x['champ']), 'up': sum(1 for x in seasons if x['move'] == 'up'),
           'down': sum(1 for x in seasons if x['move'] == 'down'),
           'prize': sum(x['prize'] for x in seasons) + sum(c['prize'] for c in cups),
           'honors': sum(len(q['hon']) for q in players), 'mapMvps': sum(q['mapMvps'] for q in players),
           'cups': len(cups)}
    return {'asof': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'totals': tot, 'shelf': shelf,
            'seasons': seasons[::-1], 'cups': cups, 'players': players,
            'prizeTable': table}


def check(o):
    assert o['seasons'] and o['shelf'], 'empty case'
    for q in o['players']:
        for h in q['hon']:
            assert h['r'] <= 10 or h['r'] * 10 <= h['n'], h
    for c in o['cups']:
        assert c['name'] and c['w'] >= 0 and c['l'] >= 0, c
    t = o['totals']
    assert t['serW'] == sum(x['po']['w'] for x in o['seasons'] if x['po']), t
    assert prize_of({'finals': {'place': [6, 6]}}, [['1st', 15000], ['5th–8th', 1000]]) == 1000
    assert prize_of({'finals': {'place': [1, 1]}}, [['1st', 15000], ['5th–8th', 1000]]) == 15000
    assert prize_of(None, [['1st', 1]]) == 0
    assert cup_name('Team Liquid Tidal Clash NA - 46') == 'Team Liquid Tidal Clash NA'
    assert cup_name('Liquid NA Lockdown | 35') == 'Liquid NA Lockdown'
    assert cup_name('NSTLGA WEST COAST CUP (500 PRIZE)') == 'NSTLGA WEST COAST CUP (500 PRIZE)'


def main():
    o = build()
    check(o)
    t = o['totals']
    print(f'accolades: {len(o["shelf"])} on the shelf, {t["honors"]} player honors, {t["cups"]} cups, '
          f'series {t["serW"]}-{t["serL"]}, prize ${t["prize"]:,}', file=sys.stderr)
    if '--test' in sys.argv:
        print('esea_accolades --test: ok')
        return
    with open(OUT, 'w') as f:
        json.dump(o, f, separators=(',', ':'), allow_nan=False)


if __name__ == '__main__':
    main()
