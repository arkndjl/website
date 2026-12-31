#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""On3's transfer portal pulls (scripts/cfb_on3_portal.mjs) for the landing model: the two landing terms they carry and
the live pack the board reads.

    hsOffer  the school offered him out of high school (his On3 high school recruitment)
    pick     the share of On3 experts whose latest pick, made since he entered the portal and before the day he
             committed (live: up to today), names the school

Both passed held out by cycle (scripts/research/portal_on3_dec31/, prereg.md first: hsOffer t 4.61 alone and 3.97
beside the picks, pick t 10.38; official visits added nothing past the offer). On3's end-of-cycle RPM percentages are
read after the fact and are never an input.

    python3 scripts/cfb_on3_portal.py --pack 2027    scripts/.cache/on3_portal/cfb-2027.jsonl -> data/cfb_on3_portal.json
                                                     (each entrant who has not withdrawn: name, school, the high school
                                                     schools that offered him, the dated picks; schools as On3 slugs,
                                                     named through data/school_slugs.json), read by fetch_cfb.mjs
"""
import datetime as dt
import json
import os
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, 'scripts', '.cache', 'on3_portal')
PACK = os.path.join(ROOT, 'data', 'cfb_on3_portal.json')
SLUGS = os.path.join(ROOT, 'data', 'school_slugs.json')
CYCLE = {2024: 2025, 2025: 2026}   # landing model season (on that roster, elsewhere the next) -> On3 cycle
TERMS = ['hsOffer', 'pick']


def slug_names():
    return json.load(open(SLUGS))['cfb']


def lines(cycle):
    f = os.path.join(CACHE, f'cfb-{cycle}.jsonl')
    return [json.loads(x) for x in open(f) if x.strip()] if os.path.exists(f) else []


def have():
    return all(os.path.exists(os.path.join(CACHE, f'cfb-{c}.jsonl')) for c in CYCLE.values())


def by_school(rows):
    """{(season, from tid): [On3 rows]}, every school slug turned into an ESPN team id through its name"""
    import cfb_transfer_fit as T
    names = {}
    for r in rows: names.setdefault(T.norm(r['team']), r['tid'])
    sn = slug_names()
    sid = lambda slug: names.get(T.norm(sn.get(slug, ''))) if slug else None
    out = defaultdict(list)
    for s, cyc in CYCLE.items():
        for o in lines(cyc):
            fr = sid(o['from'])
            if fr is None: continue
            o['_to'] = sid(o['to'])
            o['_hs'] = {sid(x[0]) for x in o['hs'] if sid(x[0])}
            o['_picks'] = [(p[0], sid(p[1]), p[2]) for p in o['picks'] if p[0]]
            out[(s, fr)].append(o)
    return out


def join(m, O):
    """a roster row's On3 row: the school he left, then the shared name matcher (strength 2+)"""
    import names as NM
    best, bs = None, 1
    for o in O.get((m['season'], m['tid']), []):
        k = NM.strength(m['name'], o['name'])
        if k > bs: best, bs = o, k
    return best


def pick_share(o, j, upto=None):
    """share of experts whose latest pick since he entered, dated up to `upto` (default: the day before he committed),
    names school j; 0 with no pick by then"""
    if not o or not o['_picks']: return 0.0
    if upto is None:
        if not o.get('sdate'): return 0.0
        upto = (dt.date.fromisoformat(o['sdate']) - dt.timedelta(days=1)).isoformat()
    last = {}
    for d, sch, ex in sorted(o['_picks'], key=lambda p: p[0]):
        if (o.get('entered') or '0000') <= d <= upto: last[ex] = sch
    return sum(v == j for v in last.values()) / len(last) if last else 0.0


def terms(o, j):
    return [float(bool(o) and j in o['_hs']), pick_share(o, j)]


def pack(cycle):
    rows = lines(cycle)
    if not rows: sys.exit(f'no pull for {cycle}: node scripts/cfb_on3_portal.mjs {cycle} --live')
    out = {'asof': dt.date.today().isoformat(), 'cycle': cycle, 'players': []}
    for o in rows:
        if o.get('withdrawn') or not o.get('entered'): continue
        out['players'].append({'slug': o['slug'], 'n': o['name'], 'f': o['from'], 'to': o['to'], 'st': o.get('status'), 'e': o['entered'],
                               'hs': sorted({x[0] for x in o['hs'] if x[0] and x[0] != o['from']}),
                               'pk': [[p[0], p[1], p[2]] for p in o['picks'] if p[0] and p[0] >= o['entered'] and p[1]]})
    json.dump(out, open(PACK, 'w'), separators=(',', ':'))
    print(f"On3 portal pack: {len(out['players'])} entrants, {sum(bool(p['hs']) for p in out['players'])} with a high school list, "
          f"{sum(bool(p['pk']) for p in out['players'])} with a pick -> {PACK}")


if __name__ == '__main__':
    if '--pack' in sys.argv: pack(int(sys.argv[sys.argv.index('--pack') + 1]))
