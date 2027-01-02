#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Transactions log for every sport's ARKBOARD page: trades (with the draft picks in each deal), waiver claims,
releases, signings, practice squad, call-ups and send-downs, college exits, soccer transfers.

Sources:
  nfl nba nhl cfb cbb  RotoWire's news feed moves (scripts/rotowire_moves.py -> scripts/data/rotowire_moves/), each
                       item read again with today's patterns. A trade's clubs and picks come from the item text
                       ("The Jaguars acquired Davis from the Eagles in exchange for a 2027 first-round pick and a 2029
                       second-round pick"): picks after "in exchange for" go to the club giving the player up, picks
                       named with him ("acquired Harrison and a 2027 sixth-round pick") go with him.
  soccer               Transfermarkt transfers (transfermarkt-datasets dump, transfers + clubs), the site's leagues.
  data/trade_picks.json  hand entries that win over the parse: {sport: [{d, player, frm, to, picks: [{y, r, frm,
                       to, cond}]}]}; a deal the feed missed can be added the same way.

data/transactions/<sport>.json {asof, rows, deals}:
  rows   one a player move, newest first: d, n (player), pos, k (trade / claim / release / sign / practice / up /
         down / exit / transfer), fr, to, pk (the deal's picks, "PHI '27 R1, '29 R2"), fee (soccer, EUR)
  deals  one a trade: d, players [[name, fr, to]], picks [[y, r, fr, to, cond]]
Draft picks for the NFL mock: picks(sport, draft_year) and scripts/cfb_teams.mjs ledgerNflTrades (same file).

  python3 scripts/transactions.py            # every sport
  python3 scripts/transactions.py nfl
"""
import gzip
import io
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rotowire_moves as RM  # noqa: E402

ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'data', 'transactions')
HAND = os.path.join(ROOT, 'data', 'trade_picks.json')
SPORTS = ['nfl', 'nba', 'nhl', 'cfb', 'cbb', 'soccer']
LABEL = {'trade': 'trade', 'claim': 'claim', 'waived': 'release', 'sign': 'sign', 'practice': 'practice',
         'up': 'up', 'down': 'down', 'exit': 'exit'}
ORD = {'first': 1, 'second': 2, 'third': 3, 'fourth': 4, 'fifth': 5, 'sixth': 6, 'seventh': 7,
       '1st': 1, '2nd': 2, '3rd': 3, '4th': 4, '5th': 5, '6th': 6, '7th': 7}
_O = r'(?:first|second|third|fourth|fifth|sixth|seventh|1st|2nd|3rd|4th|5th|6th|7th)'
PICK = re.compile(r'((?:20\d\d(?:,? (?:and |or )?)?)+)?\s*(?:conditional )?\b((?:' + _O + r'-?,? (?:and |or )?)*' + _O +
                  r')[- ]round(?: draft)? (?:picks?|selections?)', re.I)
VOID = re.compile(r'fall(s|en)? through|fell through|voided|rescinded|nullified|fail(s|ed)? (his )?physical|'
                  r'won\'t be completed|called off', re.I)
TM = 'https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/'
TM_LEAGUES = {'GB1': 'EPL', 'ES1': 'Liga', 'L1': 'Bund', 'IT1': 'SerA', 'FR1': 'Lig1', 'MLS1': 'MLS', 'NL1': 'Ered',
              'PO1': 'Prim', 'BE1': 'Belg', 'TR1': 'Süper', 'SC1': 'Scot'}
SEASON_START = '2026-06-01'
PORTAL = re.compile(r'transfer portal|enter(?:s|ing)? (?:the )?portal|return to college', re.I)
PRO_OF = {'cfb': 'nfl', 'cbb': 'nba'}


NUM = {'a': 1, 'an': 1, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'a pair of': 2, 'pair of': 2}


def parse_picks(body, frm, to, player=''):
    """[[y, r, from club, to club, conditional]] named in a trade item; frm/to: the player's old and new club.
    Picks named after "in exchange for" go the other way from the player, picks named with him go with him; when the
    item's text is about another player in the deal ("sending Leonard to Toronto for Ingram, Dick, two first-round
    picks"), this player is named after the cut and the sides flip. A pick swap moves no pick and is left out."""
    b = body or ''
    cut = re.search(r'in exchange for|in return for|\bfor (?=a |an |two |three |20\d\d |[A-Z])', b)
    last = (player or '').split()[-1] if player else ''
    flip = bool(cut and last and last in b[cut.end():] and last not in b[:cut.start()])
    out = []
    pat = re.compile(r'(?:\b(a pair of|pair of|two|three|four|five|one|an?) )?((?:20\d\d(?:,? (?:and |or )?)?)+)?\s*'
                     r'(?:(?:un)?protected |conditional |future |lottery-protected |top-\d+ protected )*\b((?:' + _O +
                     r'-?,? (?:and |or )?)*' + _O + r')[- ]round(?:er)?s?(?: draft)?( (?:picks?|selections?|pick swaps?|swaps?))?',
                     re.I)
    for m in pat.finditer(b):
        if m.group(4) is None and not re.search(r'rounders?', m.group(0), re.I):
            continue
        if re.match(r'\s*swaps?', b[m.end():]) or (m.group(4) and 'swap' in m.group(4).lower()):
            continue
        n = NUM.get((m.group(1) or 'a').lower(), 1)
        ys = re.findall(r'20\d\d', m.group(2) or '') or [None] * n
        rs = [ORD[x.lower()] for x in re.findall(_O, m.group(3), re.I)]
        after = bool(cut and m.start() > cut.start())
        a, z = (to, frm) if after != flip else (frm, to)
        cond = bool(re.search(r'conditional', b[max(0, m.start() - 30):m.end()], re.I) or
                    re.search(r'condition', b[m.end():m.end() + 80], re.I))
        for y in ys:
            for r in rs:
                out.append([int(y) if y else None, r, a, z, cond])
    return out


def _hand():
    try:
        return json.load(open(HAND))
    except (OSError, ValueError):
        return {}


def _kind(m):
    k = m['kind']
    if k != 'move':
        return k
    b = (m.get('body') or '') + ' ' + m['head']
    if re.search(r'waiver', b, re.I):
        return 'claim'
    if re.search(r'trad|acquir|deal|exchange|shipped|swap', b, re.I):
        return 'trade'
    if re.search(r'practice squad', b, re.I) and not re.search(r'signed .* off', b, re.I):
        return 'practice'
    return 'sign'


def _positions(sport, sp):
    """a position for a row whose RotoWire item carries none (most hockey items, some college football ones): the
    player's own other items (same RotoWire id), then the one board player of his name (NHL WAR files and the
    prospect board; the college board with his school). (by id, by name key -> {(team or None): pos})"""
    import glob
    import names as NM
    S = RM._data(sp)
    byid = {}
    for m in list(S['teams'].items()) + [(m['pid'], m) for m in S['moves'].values()]:
        if m[1].get('pos'):
            byid[m[0]] = m[1]['pos']
    try:
        for v in json.load(open(os.path.join(ROOT, 'scripts', 'data', 'rotowire_news.json')))['items'].values():
            if v.get('sport') == sp and v.get('pos') and v.get('pid'):
                byid.setdefault(v['pid'], v['pos'])
    except (OSError, ValueError, KeyError):
        pass
    byname = {}
    def add(n, t, pos):
        if n and pos:
            byname.setdefault(NM.key(n), {})[t] = pos
    try:
        if sport == 'nhl':
            for f in sorted(glob.glob(os.path.join(ROOT, 'static', 'data', 'nhl-war', '20*.json'))):
                for r in json.load(open(f)).get('players') or []:
                    add(r.get('n'), None, r.get('pos'))
            hk = json.load(open(os.path.join(ROOT, 'data', 'hockey.json')))
            # the draft class, then every drafted prospect short of the NHL (ELC signings, AHL moves)
            for r in (hk.get('board') or []) + (hk.get('pipe') or []):
                if NM.key(r.get('name') or '') not in byname:
                    add(r.get('name'), None, r.get('pos'))
        elif sport in ('cfb', 'cbb'):
            d = json.load(open(os.path.join(ROOT, 'static', 'data', f'{sport}-all.json')))
            i_n, i_t, i_p = (d['cols'].index(x) for x in ('name', 'team', 'pos'))
            for r in d['rows']:
                add(r[i_n], NM.team_key(r[i_t] or ''), r[i_p])
    except (OSError, ValueError, KeyError):
        pass

    def pos(m, team=None):
        if m.get('pos'):
            return m['pos']
        if byid.get(m['pid']):
            return byid[m['pid']]
        c = byname.get(NM.key(m['player'])) or {}
        if team and NM.team_key(team) in c:
            return c[NM.team_key(team)]
        return next(iter(c.values())) if len(set(c.values())) == 1 and len(c) == 1 else ''
    return pos


def _sides(rows):
    """a trade row whose item never named the club he left takes it from that day's other rows, when the club that got him
    dealt with one club only ("Dunn was traded to the Nuggets ... in a multi-player swap")"""
    for r in rows:
        if r['k'] == 'trade' and r.get('to') and not r.get('fr'):
            o = {next(iter({x['fr'], x['to']} - {r['to']})) for x in rows
                 if x['k'] == 'trade' and x['d'] == r['d'] and x.get('fr') and x.get('to') and r['to'] in (x['fr'], x['to']) and x['fr'] != x['to']}
            if len(o) == 1:
                r['fr'] = o.pop()
    return rows


def pro(sport):
    sp = RM.SITE[sport]
    pos_of = _positions(sport, sp)
    college = sport in ('cfb', 'cbb')
    teams = RM.teams(sp)
    rows, seen, r0, club = [], {}, {}, {}
    for m in RM.moves(sp):
        k = _kind(m)
        if not college and k == 'exit' and PORTAL.search(m['head']):
            continue          # a pro feed's player entering the college portal: the college file's row (below)
        t = teams.get(m['pid']) or {}
        if k == 'trade' and t.get('d', '') >= m['d'] and VOID.search(t.get('head') or ''):
            continue          # the deal fell through (Ebiketie, PHI -> CIN Nov 10)
        if k == 'trade' and not college and not m.get('to'):
            continue          # "Trade being finalized" to an unnamed club: the deal's own item follows
        if college:
            tm = RM.school(sp, m)      # his last school when RotoWire shows none ("No Current School", "Free Agent")
            fr, to = (tm if k == 'exit' else None), (None if k == 'exit' else tm)
        else:
            ab = None if m['abbr'] in RM.FA else m['abbr']
            to, fr = m.get('to'), m.get('frm')
            named = None
            if not (to or fr or ab):       # FA on RotoWire: the club the item text names
                R = RM._clubs_re(sp)
                x = R.search(m.get('body') or '') if R else None
                named = RM.club_of(sp, x.group(1)) if x else None
            if k == 'waived' and not fr and re.search(r'\b(?:sign|join)', m['head'], re.I):
                # "Set to join Portland after release": RotoWire already shows the next club, the text names the one he left
                x, y = RM.dest(sp, m['head'], m.get('body'), m['player'])
                fr = y if x == ab else None
            if k in ('waived', 'exit'):
                fr, to = fr or ab or named, None
            elif k in ('practice', 'up', 'down'):
                to = to or ab or named
            elif k in ('sign', 'claim', 'trade'):
                cur = t.get('abbr') if t.get('abbr') not in RM.FA else None
                # RotoWire re-renders an item with the player's club as of the fetch: a few days on, a club that
                # differs from the parsed one means the text was about another player in the deal ("the trade
                # sending Leonard to Toronto for Ingram")
                if k == 'trade' and cur and to and cur != to and (datetime.fromisoformat(t.get('d') or m['d']) -
                                                                datetime.fromisoformat(m['d'])).days > 3 and cur == ab:
                    fr, to = (to if fr in (None, cur) else fr), cur
                to = to or ab
                if fr == to:
                    fr = None
        if k == 'exit' and not college and not fr:     # retired or gone abroad as a free agent: the club he was last with
            fr = club.get(m['pid'])
        if not college and (to or fr) and k != 'exit':
            club[m['pid']] = to or fr if k not in ('waived',) else fr
        r = {'d': m['d'], 'n': m['player'], 'pos': pos_of(m, fr or to), 'k': LABEL.get(k, k), 'fr': fr, 'to': to,
             'h': m['head']}
        if m.get('ts'):
            r['at'] = m['ts'] * 1000     # RotoWire's own time for the item (ms); absent = only the day is known
        if k == 'trade':
            r['picks'] = parse_picks(m.get('body'), fr, to, m['player'])
        # one row a move: RotoWire often writes a trade twice ("Being traded to Jaguars", then "Sent to Jacksonville")
        key = (m['pid'], r['k'], r['to'])
        prev = seen.get(key)
        if prev is not None and abs((datetime.fromisoformat(m['d']) - datetime.fromisoformat(r0.get(id(prev), prev['d']))).days) <= 3:
            if r.get('picks') or not prev.get('picks'):
                # the newer item's text; the club he left stays when the newer item no longer has it ("Set to be waived"
                # by PIT, then "Goes unclaimed on waivers" as a free agent), and so does the first day outside trades (a
                # second item about one release is not a second release a day later)
                keep = {f: prev[f] for f in (('fr',) if k == 'trade' else ('fr', 'd')) if prev.get(f) and not (f == 'fr' and r.get('fr'))}
                r0.setdefault(id(prev), prev['d'])
                at0 = prev.get('at')
                prev.update(r)
                prev.update(keep)
                if 'd' in keep:      # the kept day's own time, never the later item's
                    prev.pop('at', None)
                    if at0: prev['at'] = at0
            continue
        seen[key] = r
        rows.append(r)
    if college:               # a player on the pro feed who enters the portal (Trey Kaufman-Renn, NBA feed, Aug 2026)
        for m in RM.moves(RM.SITE[PRO_OF[sport]]):
            if m['kind'] == 'exit' and PORTAL.search(m['head']):
                rows.append({'d': m['d'], 'n': m['player'], 'pos': m['pos'], 'k': 'exit', 'fr': None, 'to': None, 'h': m['head'],
                             **({'at': m['ts'] * 1000} if m.get('ts') else {})})
    for h in _hand().get(sport, []):      # hand entries win
        hit = next((r for r in rows if r['k'] == 'trade' and r['n'] == h['player'] and abs(
            (datetime.fromisoformat(r['d']) - datetime.fromisoformat(h['d'])).days) <= 3), None)
        if not hit:
            hit = {'d': h['d'], 'n': h['player'], 'pos': h.get('pos', ''), 'k': 'trade', 'h': ''}
            rows.append(hit)
        hit.update({'fr': h['frm'], 'to': h['to'],
                    'picks': [[p['y'], p['r'], p['frm'], p['to'], bool(p.get('cond'))] for p in h.get('picks', [])]})
    # deals: trades on one day between one pair of clubs, picks pooled without repeats
    _sides(rows)
    deals = {}
    for r in rows:
        if r['k'] != 'trade' or not r.get('to'):
            continue
        key = (r['d'], frozenset(x for x in (r['fr'], r['to']) if x))
        D = deals.setdefault(key, {'d': r['d'], 'players': [], 'picks': []})
        D['players'].append([r['n'], r['fr'], r['to']])
        # each player's item usually tells the whole deal: the fullest one's picks (no pooling, so a pick read
        # from two items is counted once)
        if len(r.get('picks') or []) > len(D['picks']):
            D['picks'] = list(r['picks'])
    for D in deals.values():
        txt = pick_text(D['picks'])
        for n, fr, to in D['players']:
            for r in rows:
                if r['k'] == 'trade' and r['n'] == n and r['d'] == D['d']:
                    r['pk'] = txt
    for r in rows:
        r.pop('picks', None)
    rows.sort(key=lambda r: r['d'], reverse=True)
    return rows, sorted(deals.values(), key=lambda D: D['d'], reverse=True)


def pick_text(picks):
    """"PHI '27 R1, '29 R2 · JAX '28 R7" (each club and the picks it receives)"""
    by = {}
    for y, r, a, z, c in picks:
        by.setdefault(z or '?', []).append(f"{chr(39) + str(y)[2:] if y else ''} R{r}{'*' if c else ''}".strip())
    return ' · '.join(f"{t} {', '.join(v)}" for t, v in by.items())


def picks(sport, draft_year):
    """[{round, from, to, cond, deal}] picks for one draft traded this season (the mock's real-trades list)"""
    p = os.path.join(OUT, f'{sport}.json')
    try:
        D = json.load(open(p))['deals']
    except (OSError, ValueError, KeyError):
        return []
    out = []
    for d in D:
        for y, r, a, z, c in d['picks']:
            if y == draft_year and a and z:
                out.append({'round': r, 'from': a, 'to': z, 'cond': c, 'deal': d['players'][0][0], 'd': d['d']})
    return out


def _tm(f):
    req = urllib.request.Request(TM + f, headers={'User-Agent': 'arkndjl.net arkboard'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def soccer():
    import csv
    clubs = {}
    for c in csv.DictReader(io.TextIOWrapper(gzip.GzipFile(fileobj=io.BytesIO(_tm('clubs.csv.gz'))), 'utf-8')):
        if c['domestic_competition_id'] in TM_LEAGUES:
            clubs[c['club_id']] = TM_LEAGUES[c['domestic_competition_id']]
    rows = []
    for t in csv.DictReader(io.TextIOWrapper(gzip.GzipFile(fileobj=io.BytesIO(_tm('transfers.csv.gz'))), 'utf-8')):
        d = t['transfer_date'][:10]
        if d < SEASON_START or d > datetime.now(timezone.utc).date().isoformat():
            continue
        if t['from_club_id'] not in clubs and t['to_club_id'] not in clubs:
            continue
        fee = float(t['transfer_fee']) if t['transfer_fee'] not in ('', 'nan') else None
        rows.append({'d': d, 'n': t['player_name'], 'pos': '', 'k': 'loan' if re.search(r'loan', t.get('transfer_fee') or '', re.I) else 'transfer',
                     'fr': t['from_club_name'], 'to': t['to_club_name'], 'lg': clubs.get(t['to_club_id']) or clubs.get(t['from_club_id']),
                     'fee': fee, 'mv': float(t['market_value_in_eur']) if t['market_value_in_eur'] not in ('', 'nan') else None})
    rows.sort(key=lambda r: (r['d'], r['fee'] or 0), reverse=True)
    return rows, []


def nil_deals(sport, recruits=False):
    """Confirmed NIL deals (data/nil_deals.json, the ledger the NIL models read) from the last year, as rows: k 'nil',
    amt the season's amount. recruits: the rows with a recruiting class (the recruit transactions tab) or the rest."""
    try:
        L = json.load(open(os.path.join(ROOT, 'data', 'nil_deals.json')))['deals']
    except (OSError, ValueError, KeyError):
        return []
    since = (datetime.now(timezone.utc) - timedelta(days=365)).strftime('%Y-%m-%d')
    return [{'d': d['date'], 'n': d['player'], 'pos': d.get('pos') or '', 'k': 'nil', 'fr': None, 'to': d['team'], 'amt': d['amount'],
             'h': f"${d['amount'] / 1e6:.1f}M for {d['season']} ({d.get('source') or 'reported'})", **({'cls': d['cls']} if d.get('cls') else {})}
            for d in L if d.get('sport') == sport and d.get('amount') and d['date'] >= since and bool(d.get('cls')) == recruits]


def _declared():
    """the CFB declare ledger's declarations, read from his own reports (never from the portal): {name key: [days]}"""
    import names
    try: P = json.load(open(os.path.join(ROOT, 'scripts', 'data', 'cfb_declare_ledger.json')))['players']
    except (OSError, ValueError, KeyError): return {}
    out = {}
    for p in P.values():
        for h in p.get('h') or []:
            if h[1] == 'D' and h[2] != 'portal': out.setdefault(names.key(p['name']), []).append(h[0])
    return out


def declared_exit(r, dec):
    """a portal exit within 3 days of his declaration for the draft (Charlie Becker, Dec 23: RotoWire wrote "plans to enter the
    transfer portal" the day ESPN and his school had him declaring) is not a move: the declaration stands, the same rule as
    drafted() in cfb_portal_track.py"""
    import names
    if r.get('k') != 'exit' or not re.search(r'portal|transfer', r.get('h') or '', re.I): return False
    return any(abs((datetime.fromisoformat(r['d']) - datetime.fromisoformat(d)).days) <= 3 for d in dec.get(names.key(r['n']), []))


def build(sport):
    p = os.path.join(OUT, f'{sport}.json')
    if sport == 'soccer' and '--force' not in sys.argv:
        try:     # Transfermarkt's dump updates weekly at most: once a day
            a = datetime.fromisoformat(json.load(open(p))['asof'].replace('Z', '+00:00'))
            if (datetime.now(timezone.utc) - a).total_seconds() < 86400:
                return
        except (OSError, ValueError, KeyError):
            pass
    rows, deals = soccer() if sport == 'soccer' else pro(sport)
    if sport in ('cfb', 'cbb'):
        rows = sorted(rows + nil_deals(sport), key=lambda r: r['d'], reverse=True)
    if sport == 'cfb':
        rows = [r for r in rows if not declared_exit(r, _declared())]
    os.makedirs(OUT, exist_ok=True)
    with open(p + '.tmp', 'w') as f:
        json.dump({'asof': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'rows': rows, 'deals': deals}, f,
                  separators=(',', ':'), ensure_ascii=False)
    os.replace(p + '.tmp', p)
    from collections import Counter
    print(f'transactions {sport}: {len(rows)} rows, {len(deals)} trades, {dict(Counter(r["k"] for r in rows))}')


def _test():
    T = lambda n, fr, to: {'k': 'trade', 'd': 'x', 'n': n, 'fr': fr, 'to': to}
    a = _sides([T('Gordon', 'DEN', 'LAC'), T('Hachimura', 'LAC', 'DEN'), T('Dunn', None, 'DEN')])
    assert a[2]['fr'] == 'LAC', a
    a = _sides([T('a', 'DEN', 'LAC'), T('b', 'BOS', 'LAC'), T('c', None, 'LAC')])      # two partners that day: left open
    assert a[2]['fr'] is None, a
    print('transactions --test ok')


if __name__ == '__main__':
    if '--test' in sys.argv:
        _test(); sys.exit(0)
    for s in ([a for a in sys.argv[1:] if not a.startswith('--')] or SPORTS):
        try:
            build(s)
        except Exception as e:  # noqa: BLE001
            print(f'transactions {s}: skipped ({e!r})')   # a source down keeps the last file
