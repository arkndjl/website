#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The portal cycle now open, kept as one ledger: who has entered, who has committed and where, who came back, who
re-signed, and each school's transfer class.

    python3 scripts/cfb_portal_track.py            # read the files below, write data/cfb_portal_track.json
    python3 scripts/cfb_portal_track.py --no-news  # the same without the commitment headlines (no network)
    python3 scripts/cfb_portal_track.py --test     # self-check

Read, nothing typed:
  entries      data/college_returns.json (`out` reports that name the portal: Google News and RotoWire headlines),
               data/transactions/cfb.json (RotoWire exits, players off the board too) and CFBD's list for the cycle
               (scripts/data/cfb_portal_next.json, written by scripts/fetch_cfb.mjs), and On3's transfer wire
               (scripts/data/cfb_on3_wire.json, scripts/cfb_on3_portal.mjs: every player On3 reports as expected to enter,
               entered, committed or withdrawn). On3, CFBD, RotoWire and Noah are lists, so one of them is enough (hold())
  commitments  On3's or CFBD's destination, else a headline that names a player already in the ledger and a school after
               "commits to" / "transfers to" (Google News, two searches a run)
  back         a return report dated after his entry (college_returns locks), or On3 listing him as withdrawn
  staying      college_returns locks (the re-signed tab)
  grades       static/data/cfb-all.json at his old school, then at his new one; the ledger keeps the grade he entered at.
               An entrant no board row carries (he left the roster before ESPN or PFN listed him) gets a provisional grade
               (`prov`, Prov below): the ESPN backup hurdle (data/cfb_backup_fit.json) on his position, high school 247
               composite and rank (scripts/data/arkstars_hist_cfb.json.gz) and the level he left, shrunk toward 20 by the
               slope in data/cfb_portal_prov.json (held out on 2016-19 signees who entered the portal: MSE 24.42 -> 23.27,
               t 2.74; scripts/research/provisional_dec06/). Specialists and unknown positions stay at the 20 floor.
  leans        data/cfb_watch.json `entered` (the landing model run on the ledger's open rows by fetch_cfb.mjs)

The ledger (scripts/data/cfb_portal_ledger.json) is added to, never rebuilt: a player stays in it when his report ages
out of a feed. A class is a plain sum: expected college WAR a season by FV (AV at FV x cwarPerAv, the measure the
portal tab has always used) over the graded players in, the same over those out, and over those re-signed.
A new false commitment headline gets a case in _test() and a guard in commit_of()."""
import argparse
import datetime as dt
import json
import os
import re
import sys
import gzip
import math
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import names  # noqa: E402
import college_returns as CR  # noqa: E402

ROOT = CR.ROOT
OUT = os.path.join(ROOT, 'data', 'cfb_portal_track.json')
LEDGER = os.path.join(ROOT, 'scripts', 'data', 'cfb_portal_ledger.json')
AV_BY_FV = [[20, 0], [30, 0.4], [40, 1.7], [50, 3.7], [60, 5.0], [65, 6.3], [70, 7.2], [75, 8.1], [80, 10.1]]   # scripts/cfb_teams.mjs avOf

PORTAL = re.compile(r'portal|\bto transfer\b|\btransferring\b', re.I)
DRAFT = re.compile(r'\b(nfl|nba) draft\b', re.I)
COMMIT = re.compile(r"\b(?:commits? to|committed to|has committed to|transfers? to|transferring to|transferred to|signs? with|signed with|"
                    r"pledges? to|lands? (?:at|with)|heading to|headed to|picks|chooses|announces? (?:his )?(?:commitment|transfer) to)\s+(?:the\s+)?(.+)", re.I)
MAYBE = re.compile(r"\?|\bcould\b|\bmight\b|\bmay\b|\bwould\b|\bif\b|\bvisit|\bpredict|\bfavou?rite|\bexpected\b|\blikely\b|\btarget|\binterest|"
                   r"\boffer|\bcrystal ball|\bflip|\brumou?r|\bbest fits?\b|\blanding spots?\b|\bshould\b|\bde-?commit|\bformer\b.*\bcommit\b|"
                   r"\bbeliev|\bthinks?\b|\bspeculat|\blinked\b|\bprojects?\b|\bprojected\b|\bsources? say|\binsiders?\b|\breporters?\b", re.I)
QUERIES = ['("transfer" OR "portal") ("commits to" OR "committed to" OR "transfers to" OR "transferring to") football',
           '("transfer portal") ("lands" OR "signs with" OR "picks" OR "pledges to") football']


def j(*p, default=None):
    f = os.path.join(ROOT, *p)
    if not os.path.exists(f): return default
    with open(f) as fh: return json.load(fh)


def av(fv):
    if fv is None: return 0.0
    for (f0, a0), (f1, a1) in zip(AV_BY_FV, AV_BY_FV[1:]):
        if fv <= f1: return a0 + (a1 - a0) * max(0, fv - f0) / (f1 - f0)
    return AV_BY_FV[-1][1]


FIRM = ('CFBD', 'RotoWire', 'Noah', 'On3')     # lists, never a lone headline


def cycle(d): return d.year + 1 if d.month >= 7 else d.year


def pkey(name, team): return names.key(name) + '|' + names.team_key(team or '')


class Teams:
    """board schools by key: name as the board writes it, logo, conference, division"""
    def __init__(self, rows):
        self.by = {}
        for r in rows:
            k = names.team_key(r['team'])
            if not k: continue
            t = self.by.setdefault(k, {'team': r['team'], 'logo': None, 'conf': None, 'div': None})
            for f in ('logo', 'conf', 'div'):          # a board row can lack one (37 rows carry no conference)
                if t[f] is None and r.get(f) is not None: t[f] = r[f]

    def get(self, s): return self.by.get(names.team_key(s or ''))

    def lead(self, text):
        """the school a text opens with (the longest run of its first words that is a board school)"""
        w = re.findall(r"[A-Za-z0-9.&'’()-]+", text)[:5]
        for n in range(min(4, len(w)), 0, -1):
            t = self.by.get(names.team_key(' '.join(w[:n]).replace('’', "'").rstrip(".,'")))
            if t: return t
        return None


GROUP = {'QB': 'QB', 'RB': 'RB', 'FB': 'RB', 'WR': 'WR', 'TE': 'TE', 'OL': 'OL', 'OT': 'OL', 'T': 'OL', 'G': 'OL', 'OG': 'OL', 'C': 'OL',
         'IOL': 'OL', 'DE': 'EDGE', 'EDGE': 'EDGE', 'DT': 'DL', 'NT': 'DL', 'DL': 'DL', 'LB': 'LB', 'OLB': 'LB', 'ILB': 'LB', 'MLB': 'LB',
         'CB': 'CB', 'DB': 'CB', 'S': 'S', 'FS': 'S', 'SS': 'S'}


class Prov:
    """the provisional grade of an entrant the board never graded: the backup hurdle's value without size (the
    portal list has none), 20 + slope x (value - 20). m: data/cfb_backup_fit.json; slope: data/cfb_portal_prov.json;
    pack: the HS ARK stars pack (classes of [name, pos, .., c247, ..], prog = school names by class and team id)"""
    def __init__(self, m, slope, pack, cy):
        self.m, self.s, self.by = m, slope, {}
        if not (m and slope and pack): return
        C = {n: i for i, n in enumerate(pack['cols'])}
        tname = {}
        for y, P in (pack.get('prog') or {}).items():
            for tid, v in P.items(): tname.setdefault(tid, v[2])
        for y, L in pack['classes'].items():
            if not cy - 8 <= int(y) <= cy - 1: continue
            for r in L:
                schools = [tname.get(r[C['tid']])] + [tname.get(str(t[0])) for t in r[C['later']] or []]
                self.by.setdefault(names.key(r[C['name']]), []).append({'c': r[C['c247']], 'rk': r[C['rank']], 'teams': [t for t in schools if t]})

    def rec(self, name, frm):
        """his high school recruiting row: one that names the school he left (signed there or moved there), else the only one"""
        h = self.by.get(names.key(name)) or []
        at = [r for r in h if any(names.same_team(t, frm) for t in r['teams'])]
        return at[0] if at else h[0] if len(h) == 1 else None

    def grade(self, name, pos, frm, team):
        if not (self.m and self.s): return None
        g = GROUP.get((pos or '').upper())
        if not g or g not in self.m['norms']: return 20
        r = self.rec(name, frm); comp = r['c'] if r and r['c'] else None; rk = r['rk'] if comp and r['rk'] else None
        level = 'FCS' if (team or {}).get('div') == 'FCS' else 'P4' if (team or {}).get('conf') in self.m['P4'] or names.same_team(frm, 'Notre Dame') else 'G5'
        x = [float('pos_' + g == n) for n in self.m['names'][:10]] + [0.0, 0.0, 0.0, (comp - .85) * 10 if comp else 0.0, float(comp is not None),
             6 - math.log(rk) if rk else 0.0, float(level == 'FCS'), float(level == 'G5')]
        dot = lambda q: q['b0'] + sum(a * b for a, b in zip(q['coef'], x))
        p = 1 / (1 + math.exp(-dot(self.m['on'])))
        v = p * max(20.0, dot(self.m['fv'])) + (1 - p) * 20
        return max(20, round(20 + self.s * (v - 20)))


def commit_of(title, name, teams, frm=None):
    """the school a headline says he committed to, or None: the clause that holds his surname carries the verb, the
    school follows it, and it is not the school he left"""
    last = names.key(name).split()[-1]
    for c in re.split(r"[;:|]\s*|\s+[-–—]\s+|\s+(?:as|after|while|but|amid)\s+", title):
        if MAYBE.search(c): continue
        m = COMMIT.search(c)
        if not m or last not in names.tokens(c[:m.start()]): continue      # his name comes before the verb
        t = teams.lead(m.group(1))
        if t and not names.same_team(t['team'], frm or ''): return t
    return None


def board():
    d = j('static', 'data', 'cfb-all.json')
    c = {n: i for i, n in enumerate(d['cols'])}
    rows = []
    for x in d['rows']:
        if not x[c['name']] or not x[c['team']]: continue
        rows.append({'name': x[c['name']], 'team': x[c['team']], 'pos': x[c['pos']], 'cls': x[c['cls']], 'fv': x[c['fv']], 'xnil': x[c['xnil']],
                     'tp': x[c['transferP']], 'conf': x[c['conf']], 'logo': x[c['logo']], 'div': x[c['div']],
                     'photo': CR.cfb_photo(x[c['photo']], x[c['espnl']]), 'snap': x[c['snapShare']] if 'snapShare' in c else None, '_teams': [x[c['team']]]})
    return rows


ON3_DONE = ('Committed', 'Signed', 'Enrolled')
# On3's names for board schools that the shared matcher does not fold (USF is San Francisco in basketball, so it stays here)
ON3_TEAM = {'USF': 'South Florida', 'Appalachian State': 'App State', 'Louisiana-Monroe': 'UL Monroe', 'Middle Tennessee State': 'Middle Tennessee',
            'Grambling State': 'Grambling', 'Nicholls State': 'Nicholls', 'McNeese State': 'McNeese', 'Central Connecticut State': 'Central Connecticut',
            'Virginia Military Institute': 'VMI', 'The University of Texas Rio Grande Valley': 'UT Rio Grande Valley'}


def entries(cy, feed, tx, cfbd, manual=(), wire=None):
    """every portal entry the files hold for the cycle: [{name, team, pos, d, src, url, to, stars}] (one a report)"""
    out, lo = [], f'{cy - 1}-08-01'      # a date before August is an earlier cycle's move (On3 kept Chad Warner's from June 2025)
    if wire and wire.get('cycle') == cy:   # On3's transfer wire (scripts/cfb_on3_portal.mjs): expected, entered, committed, withdrawn
        for n, pos, frm, st, d, to, slug in wire.get('rows') or []:
            if not (n and frm and d and st) or d < lo: continue
            out.append({'name': n, 'team': ON3_TEAM.get(frm, frm), 'pos': pos, 'd': d, 'src': 'On3', 'url': f'https://www.on3.com/rivals/{slug}/' if slug else None,
                        'on3': st, 'to': ON3_TEAM.get(to, to) if st in ON3_DONE else None})
    for x in feed:
        if x.get('kind') == 'out' and PORTAL.search(x['title']) and not DRAFT.search(x['title']):
            out.append({'name': x['name'], 'team': x['team'], 'pos': x.get('pos'), 'd': x['date'][:10], 'src': x.get('src'), 'url': x.get('url')})
    for r in tx:
        if r.get('k') == 'exit' and r.get('fr') and PORTAL.search(r.get('h') or '') and (r.get('d') or '') >= lo:
            out.append({'name': r['n'], 'team': r['fr'], 'pos': r.get('pos'), 'd': r['d'], 'src': 'RotoWire', 'url': None})
    if cfbd and cfbd.get('cycle') == cy:
        for n, pos, frm, to, d, stars, _ in cfbd.get('rows') or []:
            if d and d < lo: continue
            out.append({'name': n, 'team': frm, 'pos': pos, 'd': d, 'src': 'CFBD', 'url': None, 'to': to, 'stars': stars, 'cfbd': 1})
    for m in manual:     # Noah's word (data/cfb_portal_manual.json), until CFBD lists him
        if m.get('cycle') == cy:
            out.append({'name': m['name'], 'team': m['team'], 'pos': m.get('pos'), 'd': m['d'], 'src': 'Noah', 'url': m.get('url')})
    return out


def merge(led, ents, brd, teams, today):
    """fold the entries into the ledger. A row is one player and the school he left; the first report dates it"""
    P = led['players']
    bix = {pkey(r['name'], r['team']): r for r in brd}
    for k in [k for k, p in P.items() if (p.get('d') or '9') < f"{led['cycle'] - 1}-08-01"]: del P[k]     # an earlier cycle's date: read again below
    for e in sorted(ents, key=lambda e: e['d'] or '9'):
        t = teams.get(e['team'])
        if not t: continue                      # a school off the board (lower divisions)
        k = pkey(e['name'], t['team'])
        if k not in P:      # the same player under a spelling the key misses (Scotty Fox / Scotty Fox Jr.)
            k = next((q for q, p in P.items() if names.same_team(p['from'], t['team']) and names.same(p['name'], e['name'])), k)
        p = P.get(k)
        if p is None:
            r = bix.get(k) or next((r for r in brd if names.same_team(r['team'], t['team']) and names.same(r['name'], e['name'])), None)
            p = P[k] = {'name': r['name'] if r else e['name'], 'from': t['team'], 'pos': (r or e).get('pos'), 'd': e['d'] or today, 'src': e.get('src'), 'url': e.get('url'), 'st': 'open'}
            if r: p.update(bn=r['name'], bt=r['team'], cls=r['cls'], fv0=r['fv'], tp0=r['tp'], xnil0=r['xnil'])
        if e.get('d') and e['d'] < p['d']: p['d'] = e['d']
        if e.get('url') and not p.get('url'): p.update(url=e['url'], src=e.get('src'))
        if e.get('stars') and not p.get('stars'): p['stars'] = e['stars']
        if e.get('cfbd') or e.get('on3'):
            to = teams.get(e.get('to')) if e.get('to') else None
            if e.get('to') and p.get('st') != 'done':
                p.update(st='done', to=to['team'] if to else e['to'], cd=e['d'] if e.get('on3') else p.get('cd') or today, csrc='On3' if e.get('on3') else 'CFBD')
            elif e.get('on3') == 'Withdrawn' and p.get('st') != 'done' and e['d'] >= p['d']:
                p.update(st='back', bd=e['d'], wd=e['d'])     # On3 has him back at his school
            elif e.get('on3') in ('Expected', 'Entered') and p.get('wd'):
                p.pop('wd'); p['st'] = 'open'      # the wire lists him in the portal again
    return led


def twins(led, brd=()):
    """a row whose school is a word of the player's own name: RotoWire's text named his school by his surname ("Bryant
    plans to enter the portal", La'Don Bryant of Northern Illinois, read as Bryant). Dropped when the same player has a
    row at another school, moved to his board school when the board holds one player of his name and position. The
    ledger is never rebuilt, so the misread rows are mended here"""
    P = led['players']; n = 0
    for k, p in list(P.items()):
        if p.get('bn') or p['st'] != 'open': continue
        if names.team_key(p['from']) not in {names.team_key(w) for w in p['name'].split()}: continue
        if any(q is not p and names.same(q['name'], p['name']) and not names.same_team(q['from'], p['from']) for q in P.values()):
            del P[k]; n += 1; continue
        rs = [r for r in brd if names.same(r['name'], p['name']) and (r.get('pos') == p.get('pos') or not p.get('pos'))]
        if len(rs) == 1 and not names.same_team(rs[0]['team'], p['from']):
            r = rs[0]; del P[k]; n += 1
            P[pkey(r['name'], r['team'])] = dict(p, name=r['name'], **{'from': r['team']}, bn=r['name'], bt=r['team'], cls=r['cls'], fv0=r['fv'], tp0=r['tp'], xnil0=r['xnil'])
    return n


def misread(led, ents, teams, feed):
    """a row dated by a headline that today's rules no longer read as an entry (Urban Meyer urges Bryce Underwood to enter
    the portal, Dec 3) takes the date of the earliest report still read, and is dropped when none is left. The headline
    feed keeps the whole cycle, so a row it no longer backs was a misread; RotoWire, CFBD and Noah's rows are left alone"""
    if not feed: return 0
    P = led['players']; n = 0
    for k, p in list(P.items()):
        if p.get('src') in FIRM or p['st'] != 'open': continue
        sup = sorted((e for e in ents if e.get('d') and teams.get(e['team']) and names.same_team(teams.get(e['team'])['team'], p['from'])
                      and names.same(e['name'], p['name'])), key=lambda e: e['d'])
        if not sup: del P[k]; n += 1
        elif sup[0]['d'] > p['d']: p.update(d=sup[0]['d'], src=sup[0].get('src'), url=sup[0].get('url')); n += 1
    return n


HOLD_FV, HOLD_QB_SNAP = 45, .5


def hold(led, ents, brd, teams):
    """one headline never puts a top player in the portal (Noah, Dec 23, after "Indiana Just Got LINKED to LAND Arch Manning
    in the Transfer Portal!" put Manning there): a player FV 45+ at his entry, or a quarterback who took half his team's snaps,
    whose only reports are headlines counts once a second one backs him (another outlet, or the same one another day), or
    CFBD, RotoWire or Noah lists him. Until then his row carries `hold` and is left off the tracker, the news and the declare
    file. Returns the number held"""
    P = led['players']; n = 0
    bix = {pkey(r['name'], r['team']): r for r in brd}
    for k, p in P.items():
        if p['st'] != 'open' or p.get('src') in FIRM:
            p.pop('hold', None); continue
        r = bix.get(pkey(p.get('bn') or p['name'], p.get('bt') or p['from'])) or {}
        fv = r.get('fv') if r.get('fv') is not None else p.get('fv0')
        top = (fv or 0) >= HOLD_FV or ((r.get('pos') or p.get('pos')) == 'QB' and (r.get('snap') or 0) >= HOLD_QB_SNAP)
        sup = [e for e in ents if teams.get(e['team']) and names.same_team(teams.get(e['team'])['team'], p['from']) and names.same(e['name'], p['name'])]
        firm = any(e.get('src') in FIRM for e in sup)
        k2 = max(len({e.get('src') for e in sup}), len({e.get('d') for e in sup}))
        if top and not firm and k2 < 2: p['hold'] = 1; n += 1
        else: p.pop('hold', None)
    return n


def commits(led, items, teams):
    """headlines -> commitments for open ledger rows"""
    rows = [{'name': p['name'], '_teams': [p['from']], 'fv': p.get('fv0'), '_k': k} for k, p in led['players'].items() if p['st'] == 'open']
    ix = CR.Index(rows); n = 0
    for it in sorted(items, key=lambda it: it['date']):
        if CR.PRO['cfb'].search(it['title']): continue
        for r in ix.find(it['title']):
            p = led['players'][r['_k']]
            if p['st'] != 'open' or it['date'][:10] < p['d']: continue
            t = commit_of(it['title'], p['name'], teams, p['from'])
            if t: p.update(st='done', to=t['team'], cd=it['date'][:10], csrc=it.get('pub') or None, curl=it.get('url')); n += 1
    return n


def drafted(p, dec):
    """a declaration on file and no commitment: he is on the draft side. CFBD lists some declared seniors in the portal
    a day or two after they declare, so a portal report up to 3 days after the declaration does not undo it"""
    if p['st'] == 'done': return False
    for q in dec.values():
        if q.get('st') == 'D' and names.same(q.get('name') or '', p['name']) and names.same_team(q.get('team') or '', p['from']):
            return (dt.date.fromisoformat(p['d']) - dt.date.fromisoformat(q['d'])).days <= 3
    return False


def build(led, brd, teams, locks, watch, past, k, today, prov=None, dec=None):
    bix = {pkey(r['name'], r['team']): r for r in brd}
    lean = {pkey(x['name'], x['team']): x.get('dest') or [] for x in (watch.get('entered') or []) + (watch.get('players') or [])}
    lk = {pkey(x['name'], x['team']): x for x in locks}
    players = []
    for key, p in led['players'].items():
        if drafted(p, dec or {}) or p.get('hold'): continue
        l = lk.get(key)
        if l and p['st'] != 'done' and l.get('date', '') > p['d']: p.update(st='back', bd=l['date'])       # a return report after his entry
        elif p['st'] == 'back' and not l and not p.get('wd'): p['st'] = 'open'
        r = bix.get(pkey(p.get('bn') or p['name'], p.get('bt') or p['from'])) or (bix.get(pkey(p['name'], p['to'])) if p.get('to') else None) or {}
        f, t = teams.get(p['from']) or {}, (teams.get(p['to']) if p.get('to') else None) or {}
        fv = r.get('fv') if r.get('fv') is not None else p.get('fv0')
        pv = None if fv is not None or not prov else prov.grade(p['name'], r.get('pos') or p.get('pos'), p['from'], f)
        players.append({'name': p['name'], 'pos': r.get('pos') or p.get('pos'), 'cls': r.get('cls') or p.get('cls'), 'fv': fv, 'photo': r.get('photo'),
                        'from': p['from'], 'fromLogo': f.get('logo'), 'conf': f.get('conf'), 'st': p['st'], 'to': p.get('to'), 'toLogo': t.get('logo'),
                        'd': p['d'], 'cd': p.get('cd'), 'bd': p.get('bd') if p['st'] == 'back' else None, 'xnil': r.get('xnil') if r.get('xnil') is not None else p.get('xnil0'), 'stars': p.get('stars'),
                        'lean': (lean.get(pkey(p.get('bn') or p['name'], p.get('bt') or p['from'])) or [])[:3] if p['st'] == 'open' else [],
                        'src': p.get('src'), 'url': p.get('url'), **({'fv': pv, 'prov': 1} if pv is not None else {})})
    players.sort(key=lambda x: (-(x['fv'] if x['fv'] is not None else -1), -(x['xnil'] or 0), x['name']))
    moves = [{'fv': x['fv'], 'name': x['name'], 'from': x['from'], 'to': x['to'] if x['st'] == 'done' else None, 'open': x['st'] == 'open'} for x in players if x['st'] != 'back']
    stay = [{'fv': x.get('fv'), 'team': x['team']} for x in locks]
    cur = classes(moves, stay, teams, k)
    old = classes([{'fv': m.get('fv'), 'name': m['name'], 'from': m.get('from'), 'to': m.get('to'), 'open': not m.get('to')} for m in past.get('moves') or []], [], teams, k)
    n = lambda s: sum(1 for x in players if x['st'] == s)
    return {'asof': today, 'cycle': led['cycle'], 'counts': {'entered': len(players), 'open': n('open'), 'committed': n('done'), 'back': n('back'), 'staying': len(locks)},
            'players': players, 'teams': cur, 'past': {'season': past.get('season'), 'teams': old}}


def classes(moves, stay, teams, k):
    """one row a board FBS school with anything to count: the class in, the players out, the players re-signed"""
    T = {}
    def row(name):
        t = teams.get(name)
        if not t or t.get('div') != 'FBS': return None
        return T.setdefault(t['team'], {'team': t['team'], 'logo': t['logo'], 'conf': t['conf'], 'n': 0, 'in': 0.0, 'fv': [], 'top': None, 'topFv': None,
                                        'nOut': 0, 'out': 0.0, 'open': 0, 'nStay': 0, 'stay': 0.0})
    for m in moves:
        a, b = row(m['from']), row(m['to']) if m.get('to') else None
        if a: a['nOut'] += 1; a['out'] += av(m['fv']) * k; a['open'] += 1 if m.get('open') else 0
        if b:
            b['n'] += 1; b['in'] += av(m['fv']) * k
            if m['fv'] is not None:
                b['fv'].append(m['fv'])
                if b['topFv'] is None or m['fv'] > b['topFv']: b['top'], b['topFv'] = m['name'], m['fv']
    for s in stay:
        a = row(s['team'])
        if a: a['nStay'] += 1; a['stay'] += av(s['fv']) * k
    out = []
    for t in T.values():
        f = t.pop('fv')
        t.update(avg=round(sum(f) / len(f), 1) if f else None, net=round(t['in'] - t['out'], 2) + 0.0)
        for q in ('in', 'out', 'stay'): t[q] = round(t[q], 2)
        out.append(t)
    return sorted(out, key=lambda t: (-t['in'], -t['n'], -(t['nOut'] + t['nStay']), t['team']))     # before the first commitments: the busiest schools


def fill_past(past, brd, teams, prov):
    """last cycle's moves (data/cfb_portal.json) that came without an FV: the board row at his new school, else at the
    one he left (the board file only looks at the destination), else the provisional grade. Returns how many were filled"""
    by = {}
    for r in brd: by.setdefault(names.team_key(r['team']), []).append(r)
    n = 0
    for m in past.get('moves') or []:
        if m.get('fv') is not None: continue
        r = None
        for t in (m.get('to'), m.get('from')):
            if not t: continue
            L = by.get(names.team_key(t)) or []
            r = next((x for x in L if names.key(x['name']) == names.key(m['name'])), None) or next((x for x in L if names.same(x['name'], m['name'])), None)
            if r: break
        if r and r.get('fv') is not None:
            m.update(fv=r['fv'], cls=m.get('cls') or r.get('cls'), photo=m.get('photo') or r.get('photo')); n += 1; continue
        pv = prov.grade(m['name'], m.get('pos'), m.get('from'), teams.get(m.get('from')) or {}) if prov else None
        if pv is not None: m.update(fv=pv, prov=1); n += 1
    return n


def prov_of(cy):
    f = os.path.join(ROOT, 'scripts', 'data', 'arkstars_hist_cfb.json.gz')
    pack = json.load(gzip.open(f, 'rt')) if os.path.exists(f) else None
    return Prov(j('data', 'cfb_backup_fit.json'), (j('data', 'cfb_portal_prov.json') or {}).get('slope'), pack, cy)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--no-news', action='store_true'); ap.add_argument('--test', action='store_true'); ap.add_argument('--days', type=int, default=10)
    a = ap.parse_args()
    if a.test: return _test()
    now = dt.datetime.now(dt.UTC); today = now.strftime('%Y-%m-%d'); cy = cycle(now)
    brd = board(); teams = Teams(brd)
    ret = (j('data', 'college_returns.json', default={}).get('sports') or {}).get('cfb') or {}
    if ret.get('target') != cy: ret = {}
    led = j('scripts', 'data', 'cfb_portal_ledger.json', default=None)
    if not led or led.get('cycle') != cy: led = {'cycle': cy, 'players': {}}
    ents = entries(cy, ret.get('feed') or [], (j('data', 'transactions', 'cfb.json', default={}) or {}).get('rows') or [], j('scripts', 'data', 'cfb_portal_next.json', default=None),
                   (j('data', 'cfb_portal_manual.json', default={}) or {}).get('entries') or [], j('scripts', 'data', 'cfb_on3_wire.json', default=None))
    merge(led, ents, brd, teams, today)
    misread(led, ents, teams, ret.get('feed'))
    twins(led, brd)
    print(f'{hold(led, ents, brd, teams)} lone headline entries held for a second report')
    if not a.no_news:
        items = []
        for q in QUERIES:
            try: items += CR.gnews(q + f' when:{a.days}d')
            except Exception as e: print(f'commitment headlines: {e}', file=sys.stderr)
            time.sleep(0.6)
        items += CR.roto_items('cfb')
        print(f'{commits(led, items, teams)} commitments read from {len(items)} headlines')
    past = j('data', 'cfb_portal.json', default={}) or {}
    prov = prov_of(cy)
    if fill_past(past, brd, teams, prov):
        past['moves'].sort(key=lambda m: (-(m['fv'] or 0), -(m.get('rating') or 0)))
        with open(os.path.join(ROOT, 'data', 'cfb_portal.json'), 'w') as f: json.dump(past, f, indent=1, ensure_ascii=False); f.write('\n')
    if past.get('season') == cy: past = {}          # the board's own file has caught up with the cycle
    res = build(led, brd, teams, ret.get('locks') or [], j('data', 'cfb_watch.json', default={}) or {}, past,
                j('data', 'cfb_war_backtest.json')['constants']['cwarPerAv'], today, prov,
                (j('scripts', 'data', 'cfb_declare_ledger.json', default={}) or {}).get('players') or {})
    with open(LEDGER, 'w') as f: json.dump(led, f, indent=0, ensure_ascii=False, sort_keys=True); f.write('\n')
    with open(OUT, 'w') as f: json.dump(res, f, indent=1, ensure_ascii=False); f.write('\n')
    c = res['counts']
    print(f"portal {cy}: {c['entered']} entered ({c['open']} open, {c['committed']} committed, {c['back']} back), {c['staying']} re-signed, {len(res['teams'])} schools")


def _test():
    brd = [{'name': 'Scotty Fox Jr.', 'team': 'West Virginia', 'pos': 'QB', 'cls': 'So', 'fv': 44, 'xnil': 9e5, 'tp': .2, 'conf': 'Big 12', 'logo': 'w', 'div': 'FBS', 'photo': None, '_teams': ['West Virginia']},
           {'name': 'Jamar Browder', 'team': 'Michigan', 'pos': 'WR', 'cls': 'Fr', 'fv': 40, 'xnil': 3e5, 'tp': .1, 'conf': 'Big Ten', 'logo': 'm', 'div': 'FBS', 'photo': None, '_teams': ['Michigan']},
           {'name': 'Al Stay', 'team': 'Missouri', 'pos': 'LB', 'cls': 'Jr', 'fv': 50, 'xnil': 1e6, 'tp': .1, 'conf': 'SEC', 'logo': 'z', 'div': 'FBS', 'photo': None, '_teams': ['Missouri']},
           {'name': 'Bo Back', 'team': 'Michigan State', 'pos': 'S', 'cls': 'Jr', 'fv': 45, 'xnil': 1e5, 'tp': .1, 'conf': 'Big Ten', 'logo': 's', 'div': 'FBS', 'photo': None, '_teams': ['Michigan State']}]
    T = Teams(brd)
    assert T.lead('Michigan State on Sunday')['team'] == 'Michigan State' and T.lead('Michigan, his coach said')['team'] == 'Michigan'
    C = lambda t, n, f=None: (commit_of(t, n, T, f) or {}).get('team')
    assert C('West Virginia QB transfer Scotty Fox Jr. commits to Missouri', 'Scotty Fox Jr.', 'West Virginia') == 'Missouri'
    assert C('Scotty Fox transfers to Michigan State after two seasons', 'Scotty Fox Jr.') == 'Michigan State'
    assert C('Scotty Fox could commit to Missouri: what it means', 'Scotty Fox Jr.') is None
    assert C('Missouri lands transfer commitment as Scotty Fox enters portal', 'Scotty Fox Jr.') is None           # the verb is another clause's
    assert C('Scotty Fox commits to West Virginia return', 'Scotty Fox Jr.', 'West Virginia') is None                # his own school
    assert C('Five-star commits to Michigan after Scotty Fox visit', 'Scotty Fox Jr.') is None
    assert C('Scotty Fox predicted to land at Missouri', 'Scotty Fox Jr.') is None
    assert C('National College Football Reporter Believes Sam Leavitt Transfers to Tennessee', 'Sam Leavitt', 'LSU') is None   # Dec 31: a writer's guess
    assert C('Insider thinks Sam Leavitt transfers to Tennessee', 'Sam Leavitt', 'LSU') is None
    feed = [{'name': 'Scotty Fox Jr.', 'team': 'West Virginia', 'pos': 'QB', 'kind': 'out', 'date': '2026-12-03T10:00Z', 'title': 'WVU quarterback Scotty Fox Jr. enters transfer portal', 'src': 'x', 'url': 'u'},
            {'name': 'Al Stay', 'team': 'Missouri', 'pos': 'LB', 'kind': 'out', 'date': '2026-12-03T10:00Z', 'title': 'Al Stay declares for the NFL draft', 'src': 'x', 'url': 'u'},
            {'name': 'Bo Back', 'team': 'Michigan State', 'pos': 'S', 'kind': 'out', 'date': '2026-12-01T10:00Z', 'title': 'Bo Back enters transfer portal', 'src': 'x', 'url': 'u'}]
    tx = [{'d': '2026-12-04', 'n': 'Scotty Fox', 'pos': 'QB', 'k': 'exit', 'fr': 'West Virginia', 'to': None, 'h': 'Plans to enter portal'},
          {'d': '2026-12-04', 'n': 'Jamar Browder', 'pos': 'WR', 'k': 'exit', 'fr': 'Michigan', 'to': None, 'h': 'Entering transfer portal'},
          {'d': '2026-12-04', 'n': 'Cut Guy', 'pos': 'WR', 'k': 'exit', 'fr': 'Michigan', 'to': None, 'h': 'Dismissed from program'},
          {'d': '2026-03-04', 'n': 'Old Guy', 'pos': 'WR', 'k': 'exit', 'fr': 'Michigan', 'to': None, 'h': 'Entering transfer portal'}]
    led = {'cycle': 2027, 'players': {}}
    merge(led, entries(2027, feed, tx, {'cycle': 2027, 'rows': [['Jamar Browder', 'WR', 'Michigan', 'Missouri', '2027-01-03', 3, .88]]}), brd, T, '2026-12-06')
    P = led['players']
    P['x'] = {'name': 'Jamar Browder', 'from': 'Browder', 'st': 'open'}; P['y'] = {'name': 'Solo Brown', 'from': 'Brown', 'st': 'open'}
    P['z'] = {'name': 'Al Stay', 'from': 'Stay', 'pos': 'LB', 'st': 'open', 'd': '2026-12-04'}
    wr = {'cycle': 2027, 'rows': [['Jamar Browder', 'WR', 'Michigan', 'Expected', '2025-06-22', None, 's']]}
    old = {'cycle': 2027, 'players': {pkey('Jamar Browder', 'Michigan'): {'name': 'Jamar Browder', 'from': 'Michigan', 'st': 'open', 'd': '2025-06-22', 'src': 'On3'}}}
    merge(old, entries(2027, [], tx, None, wire=wr), brd, T, '2026-12-06')
    assert old['players'][pkey('Jamar Browder', 'Michigan')]['d'] == '2026-12-04'      # On3's date from an earlier year is not his entry
    assert twins(led, brd) == 2 and 'x' not in P and 'y' in P and 'z' not in P and P[pkey('Al Stay', 'Missouri')]['fv0'] == 50
    del P['y'], P[pkey('Al Stay', 'Missouri')]
    assert len(P) == 3, P.keys()                                    # Fox once (two spellings), Browder, Back; no draft, no dismissal, no old cycle
    fox = P[pkey('Scotty Fox Jr.', 'West Virginia')]
    assert fox['d'] == '2026-12-03' and fox['fv0'] == 44 and fox['st'] == 'open'
    assert CR.reading('Urban Meyer Urges Bryce Underwood to Enter Transfer Portal and Leave Michigan', 2027)[0] is None
    assert CR.reading('Michigan QB Bryce Underwood plans to enter NCAA transfer portal', 2027)[0] == 'out'
    P['bu'] = {'name': 'Bo Back', 'from': 'Michigan State', 'st': 'open', 'd': '2026-11-20', 'src': 'Yahoo Sports', 'url': 'v'}
    P['gone'] = {'name': 'No One', 'from': 'Michigan', 'st': 'open', 'd': '2026-11-20', 'src': 'Yahoo Sports', 'url': 'v'}
    assert misread(led, entries(2027, feed, tx, None), T, feed) == 2 and P['bu']['d'] == '2026-12-01' and 'gone' not in P
    assert fox['d'] == '2026-12-03' and misread(led, [], T, []) == 0
    del P['bu']
    assert CR.reading('Indiana Just Got LINKED to LAND Arch Manning in the Transfer Portal!', 2027)[0] is None
    assert CR.reading('6 Potential Landing Spots for Alabama Quarterback Austin Mack in the Transfer Portal', 2027)[0] is None
    assert CR.reading('Austin Mack hits the portal', 2027)[0] == 'out'
    H = {'cycle': 2027, 'players': {'a': {'name': 'Al Stay', 'from': 'Missouri', 'bn': 'Al Stay', 'bt': 'Missouri', 'pos': 'LB', 'fv0': 50, 'st': 'open', 'd': '2026-12-20', 'src': 'x'},
                                    'q': {'name': 'Q B', 'from': 'Michigan', 'pos': 'QB', 'fv0': 30, 'st': 'open', 'd': '2026-12-20', 'src': 'x'},
                                    'l': {'name': 'Jamar Browder', 'from': 'Michigan', 'bn': 'Jamar Browder', 'bt': 'Michigan', 'pos': 'WR', 'fv0': 40, 'st': 'open', 'd': '2026-12-20', 'src': 'x'}}}
    hb = brd + [{'name': 'Q B', 'team': 'Michigan', 'pos': 'QB', 'cls': 'Jr', 'fv': 30, 'xnil': 0, 'tp': .1, 'snap': .8, 'conf': 'Big Ten', 'logo': 'm', 'div': 'FBS', 'photo': None, '_teams': ['Michigan']}]
    one = lambda n, t, src='x', d='2026-12-20': {'name': n, 'team': t, 'd': d, 'src': src}
    assert hold(H, [one('Al Stay', 'Missouri'), one('Q B', 'Michigan'), one('Jamar Browder', 'Michigan')], hb, T) == 2      # FV 50 and a starting QB on one headline; FV 40 counts
    assert hold(H, [one('Al Stay', 'Missouri'), one('Al Stay', 'Missouri', 'y'), one('Q B', 'Michigan'), one('Q B', 'Michigan', 'x', '2026-12-21')], hb, T) == 0
    assert hold(H, [one('Al Stay', 'Missouri'), one('Al Stay', 'Missouri', 'CFBD')], hb, T) == 1 and 'hold' not in H['players']['a']
    assert P[pkey('Jamar Browder', 'Michigan')]['to'] == 'Missouri' and P[pkey('Jamar Browder', 'Michigan')]['st'] == 'done'
    assert commits(led, [{'title': 'Scotty Fox Jr. commits to Michigan State', 'date': '2026-12-20T10:00Z', 'pub': 'On3', 'url': 'c'},
                         {'title': 'Scotty Fox Jr. commits to Missouri', 'date': '2026-11-20T10:00Z', 'pub': 'On3', 'url': 'c'}], T) == 1     # before his entry: not read
    assert fox['to'] == 'Michigan State'
    locks = [{'name': 'Al Stay', 'team': 'Missouri', 'fv': 50, 'date': '2026-12-02'}, {'name': 'Bo Back', 'team': 'Michigan State', 'fv': 45, 'date': '2026-12-05'}]
    res = build(led, brd, T, locks, {}, {'season': 2026, 'moves': [{'name': 'P', 'fv': 60, 'from': 'Michigan', 'to': 'Missouri'}]}, .1, '2026-12-06')
    assert res['counts'] == {'entered': 3, 'open': 0, 'committed': 2, 'back': 1, 'staying': 2}, res['counts']
    by = {t['team']: t for t in res['teams']}
    assert by['Missouri']['n'] == 1 and by['Missouri']['top'] == 'Jamar Browder' and by['Missouri']['nStay'] == 1
    assert by['Michigan State']['n'] == 1 and by['Michigan State']['nOut'] == 0 and by['Michigan State']['nStay'] == 1      # Back came back: not out
    assert abs(by['Michigan State']['in'] - round(av(44) * .1, 2)) < 1e-9 and by['West Virginia']['net'] == -by['West Virginia']['out']
    assert res['past']['teams'][0]['team'] == 'Missouri' and res['players'][0]['name'] == 'Bo Back'
    assert abs(av(55) - 4.35) < 1e-9 and av(None) == 0 and av(90) == 10.1 and cycle(dt.date(2026, 12, 6)) == 2027 and cycle(dt.date(2027, 6, 1)) == 2027
    W = {'cycle': 2027, 'rows': [['Al Stay', 'LB', 'Missouri', 'Expected', '2026-12-22', None, 'al-stay-1'],
                                 ['Jamar Browder', 'WR', 'Michigan', 'Committed', '2027-01-04', 'Michigan State', 'jb-2'],
                                 ['Bo Back', 'S', 'Michigan State', 'Withdrawn', '2026-12-09', None, 'bb-3'],
                                 ['Far Away', 'WR', 'Rowan', 'Entered', '2026-12-30', None, None], ['Not Merged', 'WR', 'Missouri', 'Entered', '2026-12-30', None, None]]}
    assert entries(2027, [], [], None, (), {'cycle': 2027, 'rows': [['A B', 'WR', 'USF', 'Committed', '2027-01-04', 'Appalachian State', None]]})[0]['to'] == 'App State'
    L3 = {'cycle': 2027, 'players': {}}
    e3 = entries(2027, [], [], None, (), W)
    assert len(e3) == 5 and not entries(2027, [], [], None, (), dict(W, cycle=2026))
    merge(L3, [{'name': 'Bo Back', 'team': 'Michigan State', 'd': '2026-12-01', 'src': 'x'}, {'name': 'Jamar Browder', 'team': 'Michigan', 'd': '2026-12-04', 'src': 'x'}] + e3[:4], brd, T, '2027-01-05')
    Q = L3['players']; st = Q[pkey('Al Stay', 'Missouri')]
    assert len(Q) == 3 and st['src'] == 'On3' and st['url'] == 'https://www.on3.com/rivals/al-stay-1/' and st['fv0'] == 50    # Rowan is off the board
    jb, bb = Q[pkey('Jamar Browder', 'Michigan')], Q[pkey('Bo Back', 'Michigan State')]
    assert jb['st'] == 'done' and jb['to'] == 'Michigan State' and jb['cd'] == '2027-01-04' and jb['csrc'] == 'On3' and jb['d'] == '2026-12-04'
    assert bb['st'] == 'back' and bb['bd'] == '2026-12-09'
    assert hold(L3, e3, brd, T) == 0 and misread(L3, [], T, [{'x': 1}]) == 0 and 'Al Stay' in [x['name'] for x in L3['players'].values()]   # a list: no second report needed, never a misread
    r3 = build(L3, brd, T, [], {}, {}, .1, '2027-01-05')
    assert r3['counts']['back'] == 1 and r3['counts']['committed'] == 1, r3['counts']     # withdrawn stays back with no re-sign lock
    merge(L3, [{'name': 'Bo Back', 'team': 'Michigan State', 'd': '2027-01-06', 'src': 'On3', 'on3': 'Entered'}], brd, T, '2027-01-06')
    assert bb['st'] == 'open' and 'wd' not in bb
    m = j('data', 'cfb_backup_fit.json')
    pack = {'cols': ['name', 'c247', 'rank', 'tid', 'later'], 'prog': {'2024': {'1': ['P4', 0, 'Michigan'], '2': ['P4', 0, 'Missouri']}},
            'classes': {'2024': [['Top Kid', .98, 30, '1', []], ['Moved Kid', .90, None, '2', [['1', 2026]]], ['Moved Kid', .86, None, '2', []]]}}
    pr = Prov(m, .3863, pack, 2027)
    mich = {'div': 'FBS', 'conf': 'Big Ten'}
    top, low, kid = pr.grade('Top Kid', 'RB', 'Michigan', mich), pr.grade('Nobody', 'RB', 'Michigan', mich), pr.grade('Moved Kid', 'CB', 'Michigan', mich)
    assert top > kid >= low >= 20 and pr.grade('Top Kid', 'LS', 'Michigan', mich) == 20 and pr.rec('Moved Kid', 'Michigan')['c'] == .90, (top, kid, low)
    assert Prov(m, None, pack, 2027).grade('Top Kid', 'RB', 'Michigan', mich) is None
    led2 = {'cycle': 2027, 'players': {pkey('Top Kid', 'Michigan'): {'name': 'Top Kid', 'from': 'Michigan', 'pos': 'RB', 'd': '2026-12-04', 'st': 'open'}}}
    r2 = build(led2, brd, T, [], {}, {}, .1, '2026-12-06', pr)['players'][0]
    assert r2['fv'] == top and r2['prov'] == 1
    past = {'moves': [{'name': 'Jamar Browder', 'pos': 'WR', 'fv': None, 'from': 'Michigan', 'to': None},
                      {'name': 'Al Stay', 'pos': 'LB', 'fv': None, 'from': 'Ohio', 'to': 'Missouri'},
                      {'name': 'Top Kid', 'pos': 'RB', 'fv': None, 'from': 'Michigan', 'to': 'Nowhere'}, {'name': 'X', 'fv': 30, 'from': 'Michigan'}]}
    assert fill_past(past, brd, T, pr) == 3 and [m['fv'] for m in past['moves']] == [40, 50, top, 30] and past['moves'][2]['prov'] == 1
    print('cfb_portal_track: ok')


if __name__ == '__main__':
    main()
