#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Listed weight for every college player in the NBA position fit: ESPN's college roster for his last college season,
the athlete's weight (ESPN's core API serves the last college listing, the same on every season). Matched by name
through the shared matcher, team by the shared team matcher. -> scripts/data/cbb_nbapos_wt.json {pid: [wt, ht, espn id]}
    python3 scripts/research/nbapos_wt_jan01/pull.py"""
import json, os, sys, gzip, urllib.request
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); S = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, S)
import names as NM, cbb_nbapos as N, cbb_data as D
OUT = os.path.join(S, 'data', 'cbb_nbapos_wt.json')
CORE = 'https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball'


def get(u):
    for _ in range(3):
        try: return json.load(urllib.request.urlopen(u.replace('http://', 'https://'), timeout=30))
        except Exception: pass
    return None


def players():
    """the fit's players (cbb_nbapos.fit's filter): pid, name, last college team and season"""
    from collections import defaultdict
    est = defaultdict(list)
    for r in json.load(gzip.open(N.EST, 'rt')): est[r['bref']].append(r)
    out = []
    for c in json.load(open(os.path.join(D.CACHE, 'careers.json'))):
        b = c['nba'].get('bref')
        if not b or b not in est: continue
        s = c['seasons'][-1]
        out.append((c['pid'], c['name'], s['team'], s['year']))
    return out


def main():
    have = json.load(open(OUT)) if os.path.exists(OUT) else {}
    P = [p for p in players() if p[0] not in have]
    tl = get('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/teams?limit=1000')
    teams = [t['team'] for t in tl['sports'][0]['leagues'][0]['teams']]
    def tid(name):
        for t in teams:
            for f in ('location', 'shortDisplayName', 'displayName', 'nickname', 'abbreviation'):
                if t.get(f) and NM.same_team(name, t[f]): return t['id']
        return None
    need = {}
    for pid, nm, tm, yr in P: need.setdefault((tid(tm), yr), []).append((pid, nm))
    print(len(P), 'players,', len(need), 'team seasons;', sum(len(v) for (t, _), v in need.items() if t is None), 'with no ESPN team')
    def roster(k):
        t, yr = k
        if t is None: return k, []
        L = get(f'{CORE}/seasons/{yr}/teams/{t}/athletes?limit=100') or {}
        with ThreadPoolExecutor(8) as ex: A = list(ex.map(lambda i: get(i['$ref']), L.get('items', [])))
        return k, [a for a in A if a]
    with ThreadPoolExecutor(6) as ex:
        for k, A in ex.map(roster, need):
            for pid, nm in need[k]:
                m = [a for a in A if NM.same(nm, a.get('fullName') or a.get('displayName') or '')]
                if len(m) == 1 and m[0].get('weight'): have[pid] = [m[0]['weight'], m[0].get('height'), m[0]['id']]
    json.dump(have, open(OUT, 'w'))
    print(len(have), 'with a weight')


if __name__ == '__main__': main()
