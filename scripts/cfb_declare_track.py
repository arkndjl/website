#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Who declares for the NFL draft and who goes back to school, kept as one ledger, and the DECT verdicts scored
against what they actually did.

    python3 scripts/cfb_declare_track.py            # read the files and headlines, write data/cfb_declare_track.json
    python3 scripts/cfb_declare_track.py --no-news  # the same without the headlines (no network)
    python3 scripts/cfb_declare_track.py --test     # self-check

Read, nothing typed except Noah's own word:
  pool      the draft-eligible rows of static/data/cfb-all.json (`draft27`: three or more years of eligibility used)
  declared  a headline whose clause names him with "declares for the NFL draft" or "will enter the draft" (Google News, two
            searches a run, and RotoWire's college feed), dated inside the decision window (Nov 20 to the NFL's Jan 15 deadline)
  returning a headline that says he forgoes the draft or comes back for next season, and the re-sign locks of
            scripts/college_returns.py (data/college_returns.json) dated inside the window
  portal    an entry in the portal tracker's ledger (scripts/data/cfb_portal_ledger.json, scripts/cfb_portal_track.py) this cycle,
            dated the day he entered, at any time since August: a player in the portal is not going to the draft (Noah, Dec 15).
            CFBD lists some declared seniors in the portal a day or two after they declare, so an entry up to 3 days after a
            declaration does not undo it (the same rule as drafted() in cfb_portal_track.py)
  manual    data/cfb_declare_manual.json, {name, team, st: "declared" | "returning", d, url}: a report the feeds miss
            (Noah's word; an X post cannot be read by the pipeline)
The ledger (scripts/data/cfb_declare_ledger.json) is added to, never rebuilt. A row is one player; the newest report
(declared, returning or portal, whichever source it came from) sets his status and every report stays in `h`. The board's own numbers at the first report (FV, Ret%, the DECT verdict)
are kept, so the score is point in time.

Score (`score`): a DECT verdict of Declare, College or Transfer against his reported choice (Even is counted apart), and
the log loss of Ret% against what happened. Descriptive until the deadline passes: early reports are a selected sample
(the ones that are reported first are mostly the ones leaving), so the scheduled retest (data/retests.json
`dect_actual_choices`) reads the whole class after Jan 15 and the NFL's early entry list.
Status on the boards: static/data/cfb-declare.json (`by`: "name|school" -> D declared, R returning, P in the portal (shown
Transfer); the CFB draft board joins it in the browser, scripts/fetch_cfb.mjs locks R and P out of the draft odds and the
mocks), data/cfb_declare_track.json (the mock reads it, scripts/news.py posts D and R; the portal tracker posts entries)."""
import argparse
import datetime as dt
import json
import math
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import names  # noqa: E402
import college_returns as CR  # noqa: E402

ROOT = CR.ROOT
OUT = os.path.join(ROOT, 'data', 'cfb_declare_track.json')
STATIC = os.path.join(ROOT, 'static', 'data', 'cfb-declare.json')
LEDGER = os.path.join(ROOT, 'scripts', 'data', 'cfb_declare_ledger.json')
MANUAL = os.path.join(ROOT, 'data', 'cfb_declare_manual.json')
PORTAL_LEDGER = os.path.join(ROOT, 'scripts', 'data', 'cfb_portal_ledger.json')
PORTAL_GRACE = 3        # days: a portal entry this soon after a declaration is CFBD listing a declared senior

QUERIES = ['("declares for" OR "will declare for" OR "is declaring for" OR "declared for" OR "entering" OR "will enter" OR "enters") "NFL draft" college football',
           '("forgo" OR "forgoes" OR "bypass" OR "bypasses" OR "pass on" OR "passes on" OR "return to school" OR "returning to school" OR "staying in school" OR "will return") "NFL draft" college football',
           # the broad search is cut at 100 headlines and missed On3's own report of Trey'Dez Green (Dec 11): exact phrase and outlet searches
           '"declares for 2027 NFL Draft"', '"declares for" "NFL Draft" site:on3.com', '"declares for" "NFL Draft" site:247sports.com']

DECL = re.compile(r"\b(declares?|declared|declaring|will declare|to declare|plans? to declare|set to declare|"
                  r"enters?|entered|entering|will enter|to enter|plans? to enter|set to enter|is entering|has entered)\b[\w ,'’.-]{0,30}?\b(20\d\d )?(nfl )?draft\b|"
                  r"\b(opts? out|skips?|skipping|sits? out)\b[\w ,'’.-]{0,40}\b(prepare|preparing|focus|focusing)\b[\w ,'’.-]{0,20}\b(nfl )?draft\b|"
                  r"\bforgo(es|ing)?\b[\w ,'’.-]{0,20}\beligibility\b", re.I)
BACK = re.compile(r"\b(forgo(es|ing)?|bypass(es|ing)?|skip(s|ping)?|pass(es|ing)? on|turn(s|ing|ed)? down|withdraw(s|ing|n)?( his name)? from|"
                  r"pull(s|ing|ed)? (out of|(his )?name (out of|from)))\b(?:(?!\s?(bowl|game|eligibility|prepar|enter|declar))[\w ,'’.-]){0,30}\b(nfl )?draft\b|\breturn(s|ing)? to school\b|"
                  r"\bstay(s|ing)? in school\b|\bwill return to\b|\bnot (declar|enter)\w*[\w ,'’.-]{0,20}draft\b|\bwon'?t (declare|enter)\b", re.I)
SPEC = re.compile(r"\?|\bcould\b|\bmight\b|\bmay\b|\bwould\b|\bif\b|\bwhether\b|\bexpected\b|\bconsider|\bweigh|\bundecided\b|\bwill he\b|\bshould\b|"
                  r"\brumou?r|\bchances?\b|\breasons?\b|\bpredict|\bmock\b|\bwatch\b|\btracker\b|\bodds\b|\bwho\b|\btop \d+\b|\bpotential|\bpossib|\bdecid(e|es|ing)\b.*\bsoon\b|"
                  r"\bstill\b.*\b(deciding|undecided)\b|\bnot sure\b|\bunsure\b|\bflirt|"
                  # a school working on him or a writer asking about him is no report (Dec 19: "Ohio State preparing major offer to
                  # convince Jeremiah Smith to forgo NFL draft", "Why hasn't Jeremiah Smith officially declared for the NFL Draft yet")
                  r"\bwhy\b|\bhow\b|\bhas ?n[o']t\b|\bhave ?n[o']t\b|\byet\b|\bconvinc|\bpersuad|\bpitch|\boffer\b|\bprepar(es|ing|ed) (a |an |major |big |\w+ )*(offer|deal|pitch)|"
                  r"\b(try|tries|trying|push(es|ing)?|work(s|ing)?|hop(e|es|ing)|want(s|ing)?) (to|for|on)\b|\bwants?\b|\bargument\b|\bcase for\b|\brecruit(s|ing)? (him|back)", re.I)
CLAUSE = re.compile(r"\s+(?:as|after|while|and|but|amid|plus|so)\s+|[;:|]\s*|\s+[-–—]\s+|\.\s+", re.I)
DYEAR = re.compile(r"\b(20\d\d) (?:nfl )?draft\b", re.I)
DEADLINE = lambda dy: dt.date(dy, 1, 16)       # the NFL's early entry deadline falls in mid January
WINDOW = lambda dy: dt.date(dy - 1, 11, 20)


def j(*p, default=None):
    f = os.path.join(ROOT, *p)
    if not os.path.exists(f): return default
    with open(f) as fh: return json.load(fh)


def draft_year(d): return d.year + 1 if d.month >= 7 else d.year


def pkey(name, team): return names.key(name) + '|' + names.team_key(team or '')


def reading(title, name, dy):
    """'D' (declared), 'R' (returning) or None for a headline about `name`: the clause that holds his surname carries the
    report, speculation and questions are not reports, and a year other than the draft's rules the headline out"""
    yrs = {int(y) for y in DYEAR.findall(title)}
    if yrs and dy not in yrs: return None      # a "2026 NFL draft" story is last year's
    last = names.key(name).split()[-1]
    cs = CLAUSE.split(title)
    for i, c in enumerate(cs):
        has = last in names.key(c).split() or (i and re.match(r"(will|plans?|set|is|has|to|declares?|enters?|forgo|bypass)\b", c.strip(), re.I) and last in names.key(cs[i - 1]).split())
        if not has or SPEC.search(c): continue
        if BACK.search(c): return 'R'
        if DECL.search(c) and not re.search(r"\bwon'?t\b|\bnot\b|\bwithdraw", c, re.I): return 'D'
    return None


def pool(brd_rows):
    """the draft-eligible players: board rows with the draft flag"""
    return [r for r in brd_rows if r.get('draft')]


def board():
    d = j('static', 'data', 'cfb-all.json')
    c = {n: i for i, n in enumerate(d['cols'])}
    rows = []
    for x in d['rows']:
        if not x[c['name']] or not x[c['team']]: continue
        rows.append({'name': x[c['name']], 'team': x[c['team']], 'pos': x[c['pos']], 'cls': x[c['cls']], 'fv': x[c['fv']], 'draft': bool(x[c['draft27']]),
                     'retP': x[c['retP']], 'dect': x[c['dect']], 'dectL': x[c['dectL']], 'dectD': x[c['dectD']], 'logo': x[c['logo']],
                     'photo': CR.cfb_photo(x[c['photo']], x[c['espnl']]), '_teams': [x[c['team']]]})
    return rows


def reports(rows, ix, items, dy, lo):
    """headline items -> [{key row, st, d, src, url}] for pool players"""
    out = []
    for it in items:
        if it['date'][:10] < lo: continue
        for r in ix.find(it['title']):
            st = reading(it['title'], r['name'], dy)
            if st: out.append({'r': r, 'st': st, 'd': it['date'][:10], 'src': it.get('pub') or None, 'url': it.get('url'), 't': it['title'][:140]})
    return out


def status(h):
    """the newest report rules, except that a portal entry within PORTAL_GRACE days of a declaration before it leaves him declared"""
    last = h[-1]
    if last[1] == 'P':
        dd = [x for x in h if x[1] == 'D' and x[0] <= last[0]]
        if dd and (dt.date.fromisoformat(last[0]) - dt.date.fromisoformat(dd[-1][0])).days <= PORTAL_GRACE:
            return next(x for x in reversed(h) if x[1] == 'D')
    return last


def merge(led, reps, locks, manual, rows, dy, lo, today, portal=()):
    P = led['players']
    bix = {pkey(r['name'], r['team']): r for r in rows}
    allr = list(reps)
    live = set()
    for x in portal:                                          # an entry in the portal this cycle: not going to the draft
        if x.get('hold'): continue                            # a lone headline the tracker holds for a second report
        r = bix.get(pkey(x.get('bn') or x['name'], x.get('bt') or x['from']))
        if r and r['draft'] and x.get('d'):
            live.add(pkey(r['name'], r['team']))
            allr.append({'r': r, 'st': 'P', 'd': x['d'], 'src': 'portal', 'url': x.get('url')})
    if portal:      # a portal report the tracker no longer has (a misread headline it dropped or holds) comes off his history
        for k, p in list(P.items()):
            if k in live or not any(h[2] == 'portal' for h in p['h']): continue
            p['h'] = [h for h in p['h'] if h[2] != 'portal']
            if not p['h']: del P[k]; continue
            last = status(p['h'])
            p.update(st=last[1], d=last[0], src=last[2], url=last[3], t=last[4] if len(last) > 4 else None)
    for x in locks:                                           # a re-sign report in the window: back for next season
        r = bix.get(pkey(x['name'], x['team']))
        if r and r['draft'] and (x.get('date') or '') >= lo:
            allr.append({'r': r, 'st': 'R', 'd': x['date'], 'src': 're-signed', 'url': None, 'n': max(x.get('srcs') or 1, x.get('n') or 1)})
    for m in manual:
        r = bix.get(pkey(m['name'], m['team'])) or next((r for r in rows if names.same_team(r['team'], m['team']) and names.same(r['name'], m['name'])), None)
        if r is None:
            r = {'name': m['name'], 'team': m['team'], 'pos': m.get('pos'), 'cls': None, 'fv': None, 'retP': None, 'dect': None, 'dectL': None, 'dectD': None, 'logo': None, 'photo': None}
        allr.append({'r': r, 'st': 'D' if m['st'].startswith('d') else 'R', 'd': m['d'], 'src': 'Noah', 'url': m.get('url')})
    for e in sorted(allr, key=lambda e: e['d']):
        r = e['r']; k = pkey(r['name'], r['team'])
        p = P.get(k)
        if p is None:
            p = P[k] = {'name': r['name'], 'team': r['team'], 'pos': r.get('pos'), 'cls': r.get('cls'), 'fv0': r.get('fv'), 'retP0': r.get('retP'),
                        'dect0': r.get('dect'), 'dectL0': r.get('dectL'), 'dectD0': r.get('dectD'), 'h': []}
        if e.get('n'): p['rsN'] = max(p.get('rsN') or 0, e['n'])                       # outlets behind the re-sign lock (college_returns.json `srcs`)
        if [e['d'], e['st']] not in [h[:2] for h in p['h']]:
            p['h'].append([e['d'], e['st'], e.get('src'), e.get('url'), e.get('t')])
        p['h'].sort(key=lambda h: (h[0], h[1] == 'P'))       # same day: the portal entry after a declaration (the grace rule reads it)
        last = status(p['h'])
        p.update(st=last[1], d=last[0], src=last[2], url=last[3], t=last[4] if len(last) > 4 else None)
        if p.get('retP0') is None and r.get('retP') is not None:        # the board gave him a number after the report: keep the first one it gave
            p.update(retP0=r['retP'], dect0=r.get('dect'), dectL0=r.get('dectL'), dectD0=r.get('dectD'))
    return led


def ll(p, y):
    p = min(.999, max(.001, p))
    return -math.log(p if y else 1 - p)


def score(players):
    """DECT verdicts (point in time at the first report) against reported choices"""
    V = {'D': 'Declare', 'E': 'Even', 'C': 'College', 'T': 'Transfer'}
    cells = {}
    for p in players:
        v = p.get('dectL0')
        if not v: continue
        c = cells.setdefault(V.get(v, v), {'declared': 0, 'returning': 0})
        c['declared' if p['st'] == 'D' else 'returning'] += 1       # the portal is staying in college (a Transfer verdict counts as College too)
    left = cells.get('College', {'declared': 0, 'returning': 0}); tr = cells.get('Transfer', {'declared': 0, 'returning': 0}); de = cells.get('Declare', {'declared': 0, 'returning': 0})
    stay = {'declared': left['declared'] + tr['declared'], 'returning': left['returning'] + tr['returning']}
    n = de['declared'] + de['returning'] + stay['declared'] + stay['returning']
    hit = de['declared'] + stay['returning']
    pr = [(p['retP0'], p['st'] != 'D') for p in players if p.get('retP0') is not None]
    base = sum(y for _, y in pr) / len(pr) if pr else None
    return {'n': len(players), 'withVerdict': sum(1 for p in players if p.get('dectL0')), 'cells': cells,
            'hit': {'n': n, 'right': hit, 'rate': round(hit / n, 3) if n else None},
            'retLoss': {'n': len(pr), 'model': round(sum(ll(q, y) for q, y in pr) / len(pr), 4) if pr else None,
                        'flat': round(sum(ll(base, y) for _, y in pr) / len(pr), 4) if pr else None}}


TOP_FV, TOP_RET = 60, .05


def held(p):
    """True when his status rests on one return report and the board had him going (FV 60+ or Ret% under 5% at the first report)"""
    if p['st'] != 'R' or not ((p.get('fv0') or 0) >= TOP_FV or (p.get('retP0') is not None and p['retP0'] < TOP_RET)): return False
    h = p['h']; i = max([j for j, x in enumerate(h) if x[1] != 'R'], default=-1)
    run = h[i + 1:]
    if any(x[2] == 'Noah' for x in run): return False
    heads = [x for x in run if x[2] != 're-signed']
    k = max(len({x[2] for x in heads}), len({x[0] for x in heads}))      # two outlets, or the same one on two days
    rs = {x[0] for x in run if x[2] == 're-signed'}
    if rs: k += max(p.get('rsN') or 1, len(rs))     # the re-sign lock's own reports, or the days it was reported on
    return k < 2


def build(led, rows, today, dy):
    bix = {pkey(r['name'], r['team']): r for r in rows}
    players = []
    for k, p in led['players'].items():
        r = bix.get(k) or {}
        players.append({**{q: p.get(q) for q in ('name', 'team', 'pos', 'cls', 'st', 'd', 'src', 'url', 't', 'fv0', 'retP0', 'dect0', 'dectL0', 'dectD0')},
                        'fv': r.get('fv') if r.get('fv') is not None else p.get('fv0'), 'logo': r.get('logo'), 'photo': r.get('photo'), 'n': len(p['h']), 'held': held(p) or None})
    players.sort(key=lambda x: (-(x['fv'] if x['fv'] is not None else -1), x['name']))
    # a lone report never pulls a top prospect off the mock (Noah, Dec 21, after two misread headlines took Jeremiah Smith
    # off it): a return for a player the board had going (FV 60+ at the first report, or Ret% under 5%) counts once a second
    # report backs it (another outlet, or the same one another day), or Noah says so; until then he reads as undecided and stays in the declare pool
    by = {f"{p['name']}|{p['team']}": ['U', None] if p['held'] else [p['st'], p['d']] for p in players}
    choice = [r for r in rows if r['draft'] and r.get('retP') is not None and 0 < r['retP'] < 1 and (r.get('fv') or 0) >= 40]
    n = lambda s: sum(1 for p in players if p['st'] == s and not p['held'])
    undecided = sum(1 for r in choice if by.get(f"{r['name']}|{r['team']}", ['U'])[0] == 'U')
    return {'asof': today, 'draft': dy, 'deadline': DEADLINE(dy).isoformat(), 'counts': {'declared': n('D'), 'returning': n('R'), 'portal': n('P'), 'undecided': undecided},
            'players': players, 'by': by, 'score': score([p for p in players if not p['held']])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--no-news', action='store_true'); ap.add_argument('--test', action='store_true'); ap.add_argument('--days', type=int, default=10)
    a = ap.parse_args()
    if a.test: return _test()
    now = dt.datetime.now(dt.UTC); today = now.strftime('%Y-%m-%d'); dy = draft_year(now); lo = WINDOW(dy).isoformat()
    rows = board(); prows = pool(rows)
    ix = CR.Index(prows)
    led = j('scripts', 'data', 'cfb_declare_ledger.json', default=None)
    if not led or led.get('draft') != dy: led = {'draft': dy, 'players': {}}
    items = []
    if not a.no_news:
        for q in QUERIES:
            try: items += CR.gnews(q + f' when:{a.days}d')
            except Exception as e: print(f'declaration headlines: {e}', file=sys.stderr)
            time.sleep(0.6)
        items += CR.roto_items('cfb')
    reps = reports(prows, ix, items, dy, lo)
    ret = (j('data', 'college_returns.json', default={}).get('sports') or {}).get('cfb') or {}
    locks = ret.get('locks') or [] if ret.get('target') == dy else []
    manual = (j('data', 'cfb_declare_manual.json', default={}) or {}).get('entries') or []
    pl = j('scripts', 'data', 'cfb_portal_ledger.json', default={}) or {}
    portal = list((pl.get('players') or {}).values()) if pl.get('cycle') == dy else []
    merge(led, reps, locks, [m for m in manual if m.get('draft', dy) == dy], rows, dy, lo, today, portal)
    res = build(led, rows, today, dy)
    with open(LEDGER, 'w') as f: json.dump(led, f, indent=0, ensure_ascii=False, sort_keys=True); f.write('\n')
    with open(OUT, 'w') as f: json.dump(res, f, indent=1, ensure_ascii=False); f.write('\n')
    with open(STATIC, 'w') as f: json.dump({'draft': dy, 'asof': today, 'by': res['by']}, f, ensure_ascii=False, separators=(',', ':')); f.write('\n')
    c = res['counts']
    print(f"draft {dy}: {c['declared']} declared, {c['returning']} returning, {c['portal']} in the portal, {c['undecided']} undecided; {len(items)} headlines")


def _test():
    R = lambda t, n, y=2027: reading(t, n, y)
    assert R('Ohio State WR Jeremiah Smith declares for 2027 NFL draft', 'Jeremiah Smith') == 'D'
    assert R('Jeremiah Smith will enter the NFL draft, sources say', 'Jeremiah Smith') == 'D'
    assert R('Jeremiah Smith to forgo NFL draft, return to Ohio State', 'Jeremiah Smith') == 'R'
    assert R('Jeremiah Smith withdraws from NFL draft', 'Jeremiah Smith') == 'R'
    assert R('Will Jeremiah Smith declare for the NFL draft?', 'Jeremiah Smith') is None
    assert R('Jeremiah Smith could enter the NFL draft', 'Jeremiah Smith') is None
    assert R('Jeremiah Smith declares for 2026 NFL draft', 'Jeremiah Smith') is None
    assert R('Bo Jackson declares for the 2025 NFL draft', 'Bo Jackson') is None
    assert R('Quarterback Cam Ward says he will not declare for the NFL draft', 'Cam Ward') == 'R'
    assert R('Texas drafts Arch Manning mock: Giants select him', 'Arch Manning') is None
    assert R('Ohio State star enters transfer portal as Jeremiah Smith declares for NFL draft', 'Jeremiah Smith') == 'D'
    # a return headline with a negation is no return (Wisevoter, Dec 9: Smith was read as re-signed and left the mock)
    assert CR.reading("Ohio State's Jeremiah Smith Has Not Decided on Returning to College in 2027", 2027) == (None, False)
    assert CR.reading("Jeremiah Smith hasn't decided on returning to Ohio State in 2027", 2027) == (None, False)
    assert CR.reading('Jeremiah Smith will return for 2027 season', 2027)[0] == 'return'
    assert CR.reading('Iowa quarterback Hank Brown will return to familiar(ish) territory for the CFP', 2027) == (None, False)
    assert CR.reading('Josiah Thompson working towards return in 2027', 2027) == (None, False)
    assert CR.reading('The argument for Avery Johnson to stay at Kansas State | Daily Delivery', 2027) == (None, False)
    # forgoing eligibility or skipping a bowl for the draft is a declaration, never a return
    assert R('Alabama star WR Ryan Coleman-Williams to forgo eligibility, enter 2027 NFL draft', 'Ryan Coleman-Williams') == 'D'
    assert R('Ryan Coleman-Williams Skips Alabama Bowl to Prepare for NFL Draft', 'Ryan Coleman-Williams') == 'D'
    assert R('QB Dante Moore Passes On NFL Draft Again, Will Return To Oregon For Fifth Season', 'Dante Moore') == 'R'
    # Dec 19: a school's pitch and a writer's question are no reports
    assert R('Ohio State preparing major offer to convince Jeremiah Smith to forgo NFL draft', 'Jeremiah Smith') is None
    assert R("Why hasn't Jeremiah Smith officially declared for the NFL Draft yet", 'Jeremiah Smith') is None
    assert CR.reading('Ohio State preparing major offer to convince Jeremiah Smith to forgo NFL draft', 2027) == (None, False)
    assert R('Ole Miss LB Suntarine Perkins Skips NFL Draft, Re-Signs With Rebels for 2027', 'Suntarine Perkins') == 'R'
    # a lone return for a top prospect is held until a second outlet backs it (Noah, Dec 21)
    top = {'st': 'R', 'fv0': 78, 'retP0': .002, 'h': [['2026-12-19', 'R', 'AOL.com', None, None]]}
    assert held(top) and not held({**top, 'h': top['h'] + [['2026-12-20', 'R', 'ESPN', None, None]]})
    assert not held({**top, 'h': [['2026-12-19', 'R', 'Noah', None, None]]}) and not held({**top, 'fv0': 45, 'retP0': .3})
    assert held({**top, 'h': [['2026-12-19', 'R', 're-signed', None, None]], 'rsN': 1}) and not held({**top, 'h': [['2026-12-19', 'R', 're-signed', None, None]], 'rsN': 2})
    assert not held({**top, 'h': [[d, 'R', 're-signed', None, None] for d in ('2026-12-19', '2026-12-28')], 'rsN': 1})      # a lock reported on two days
    assert held({**top, 'h': [['2026-12-10', 'R', 'ESPN', None, None], ['2026-12-12', 'D', 'x', None, None], ['2026-12-19', 'R', 'AOL.com', None, None]]})
    rows = [{'name': 'Al Stay', 'team': 'Missouri', 'pos': 'LB', 'cls': 'Jr', 'fv': 50, 'draft': True, 'retP': .6, 'dect': 1.2, 'dectL': 'C', 'dectD': 2, 'logo': 'a', 'photo': None, '_teams': ['Missouri']},
            {'name': 'Bo Go', 'team': 'Michigan', 'pos': 'WR', 'cls': 'Jr', 'fv': 60, 'draft': True, 'retP': .1, 'dect': -3, 'dectL': 'D', 'dectD': 9, 'logo': 'b', 'photo': None, '_teams': ['Michigan']},
            {'name': 'Cy Evan', 'team': 'Utah', 'pos': 'S', 'cls': 'Jr', 'fv': 45, 'draft': True, 'retP': .4, 'dect': .1, 'dectL': 'E', 'dectD': 3, 'logo': 'c', 'photo': None, '_teams': ['Utah']},
            {'name': 'Di Surprise', 'team': 'Rice', 'pos': 'CB', 'cls': 'Jr', 'fv': 42, 'draft': True, 'retP': .7, 'dect': 2, 'dectL': 'C', 'dectD': 1, 'logo': 'd', 'photo': None, '_teams': ['Rice']},
            {'name': 'Ed Senior', 'team': 'Troy', 'pos': 'QB', 'cls': 'Sr', 'fv': 30, 'draft': False, 'retP': 0, 'dect': None, 'dectL': None, 'dectD': None, 'logo': 'e', 'photo': None, '_teams': ['Troy']}]
    ix = CR.Index(rows)
    items = [{'title': 'Michigan WR Bo Go declares for the NFL draft', 'date': '2026-12-05T10:00Z', 'pub': 'ESPN', 'url': 'u1'},
             {'title': 'Missouri LB Al Stay will return to school, forgoes NFL draft', 'date': '2026-12-06T10:00Z', 'pub': 'On3', 'url': 'u2'},
             {'title': 'Rice CB Di Surprise declares for NFL draft', 'date': '2026-12-02T10:00Z', 'pub': 'x', 'url': 'u3'},
             {'title': 'Old news: Bo Go declares for the NFL draft', 'date': '2026-10-01T10:00Z', 'pub': 'x', 'url': 'u4'}]
    reps = reports(rows, ix, items, 2027, '2026-11-20')
    assert sorted((r['r']['name'], r['st']) for r in reps) == [('Al Stay', 'R'), ('Bo Go', 'D'), ('Di Surprise', 'D')], reps
    led = {'draft': 2027, 'players': {}}
    merge(led, reps, [{'name': 'Di Surprise', 'team': 'Rice', 'date': '2026-12-06'}], [{'name': 'Cy Evan', 'team': 'Utah', 'st': 'declared', 'd': '2026-12-07'}], rows, 2027, '2026-11-20', '2026-12-07')
    P = led['players']
    assert P[pkey('Di Surprise', 'Rice')]['st'] == 'R' and len(P[pkey('Di Surprise', 'Rice')]['h']) == 2      # the newest report wins, both kept
    # a portal entry the tracker drops or holds comes off his history (Arch Manning, Dec 23: one rumour headline)
    pt = {'draft': 2027, 'players': {}}
    px = {'name': 'Bo Go', 'from': 'Michigan', 'bn': 'Bo Go', 'bt': 'Michigan', 'd': '2026-12-08', 'url': None}
    merge(pt, [], [], [], rows, 2027, '2026-11-20', '2026-12-08', [px])
    assert pt['players'][pkey('Bo Go', 'Michigan')]['st'] == 'P'
    merge(pt, [], [], [], rows, 2027, '2026-11-20', '2026-12-09', [{**px, 'hold': 1}])
    assert pkey('Bo Go', 'Michigan') not in pt['players']
    merge(pt, [{'r': rows[1], 'st': 'D', 'd': '2026-12-05', 'src': 'x', 'url': None}], [], [], rows, 2027, '2026-11-20', '2026-12-08', [px])
    merge(pt, [], [], [], rows, 2027, '2026-11-20', '2026-12-09', [{'name': 'Al Stay', 'from': 'Missouri', 'd': '2026-12-08'}])
    assert pt['players'][pkey('Bo Go', 'Michigan')]['st'] == 'D' and len(pt['players'][pkey('Bo Go', 'Michigan')]['h']) == 1
    assert P[pkey('Cy Evan', 'Utah')]['src'] == 'Noah'
    res = build(led, rows, '2026-12-07', 2027)
    assert res['counts'] == {'declared': 2, 'returning': 2, 'portal': 0, 'undecided': 0}, res['counts']
    s = res['score']
    assert s['cells']['Declare'] == {'declared': 1, 'returning': 0} and s['cells']['College'] == {'declared': 0, 'returning': 2} and s['cells']['Even']['declared'] == 1
    assert s['hit'] == {'n': 3, 'right': 3, 'rate': 1.0}, s['hit']
    assert res['by']['Bo Go|Michigan'][0] == 'D' and res['by']['Al Stay|Missouri'][0] == 'R'
    # the portal (Noah, Dec 15): Avery Johnson reported back Dec 9, in the portal Dec 13, so the newest report says portal;
    # a declared senior CFBD lists in the portal two days later stays declared; a later declaration beats the portal entry
    rows += [{'name': 'Avery Johnson', 'team': 'Kansas State', 'pos': 'QB', 'cls': 'Jr', 'fv': 46, 'draft': True, 'retP': .8, 'dect': 1, 'dectL': 'C', 'dectD': 1, 'logo': 'f', 'photo': None, '_teams': ['Kansas State']},
             {'name': 'Gil Senior', 'team': 'Iowa', 'pos': 'DL', 'cls': 'Sr', 'fv': 44, 'draft': True, 'retP': .3, 'dect': -1, 'dectL': 'D', 'dectD': 2, 'logo': 'g', 'photo': None, '_teams': ['Iowa']},
             {'name': 'Hal Late', 'team': 'Duke', 'pos': 'TE', 'cls': 'Jr', 'fv': 43, 'draft': True, 'retP': .6, 'dect': 1, 'dectL': 'C', 'dectD': 1, 'logo': 'h', 'photo': None, '_teams': ['Duke']},
             {'name': 'Xavier Atkins', 'team': 'Auburn', 'pos': 'EDGE', 'cls': 'Jr', 'fv': 45, 'draft': True, 'retP': .5, 'dect': 1, 'dectL': 'T', 'dectD': 1, 'logo': 'x', 'photo': None, '_teams': ['Auburn']},
             {'name': 'Ivo Young', 'team': 'Army', 'pos': 'S', 'cls': 'So', 'fv': 30, 'draft': False, 'retP': None, 'dect': None, 'dectL': None, 'dectD': None, 'logo': 'i', 'photo': None, '_teams': ['Army']}]
    port = [{'name': 'Avery Johnson', 'from': 'Kansas State', 'bn': 'Avery Johnson', 'bt': 'Kansas State', 'd': '2026-12-13', 'st': 'open'},
            {'name': 'Gil Senior', 'from': 'Iowa', 'd': '2026-12-12', 'st': 'open'},
            {'name': 'Hal Late', 'from': 'Duke', 'd': '2026-11-25', 'st': 'open'},
            {'name': 'Xavier Atkins', 'from': 'Auburn', 'd': '2026-10-20', 'st': 'open'},
            {'name': 'Ivo Young', 'from': 'Army', 'd': '2026-12-01', 'st': 'open'}]
    merge(led, [{'r': rows[6], 'st': 'D', 'd': '2026-12-10', 'src': 'x', 'url': None}, {'r': rows[7], 'st': 'D', 'd': '2026-12-11', 'src': 'x', 'url': None}],
          [{'name': 'Avery Johnson', 'team': 'Kansas State', 'date': '2026-12-09'}], [], rows, 2027, '2026-11-20', '2026-12-14', port)
    assert P[pkey('Avery Johnson', 'Kansas State')]['st'] == 'P' and [h[1] for h in P[pkey('Avery Johnson', 'Kansas State')]['h']] == ['R', 'P']
    assert P[pkey('Gil Senior', 'Iowa')]['st'] == 'D' and P[pkey('Hal Late', 'Duke')]['st'] == 'D'
    assert P[pkey('Xavier Atkins', 'Auburn')]['st'] == 'P' and P[pkey('Xavier Atkins', 'Auburn')]['d'] == '2026-10-20'
    assert pkey('Ivo Young', 'Army') not in P            # not draft eligible: no row
    res = build(led, rows, '2026-12-14', 2027)
    assert res['by']['Avery Johnson|Kansas State'][0] == 'P' and res['counts']['portal'] == 2, res['counts']
    assert draft_year(dt.date(2026, 12, 7)) == 2027 and draft_year(dt.date(2027, 3, 1)) == 2027 and draft_year(dt.date(2027, 7, 1)) == 2028
    print('cfb_declare_track: ok')


if __name__ == '__main__':
    main()
