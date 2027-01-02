#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""RotoWire roster moves.

Source: each sport's whole news feed, paged back in time through RotoWire's "more updates" call (the same call
scripts/rotowire_history.py pages for injuries, 25 items a call). Two things are kept:
  moves  every item whose headline is a transaction: trade, waiver claim, waived/released/cut, signing (active roster,
         practice squad, two-way, contract), call-up/recall, send-down/assignment, college exits (dismissed, leaves
         the team, transfer portal). Key "<sport>:<pid>:<day>:<headline>".
  teams  RotoWire's club for every player the feed has named this season. The feed renders each item with the
         player's club as of the fetch (a player traded Oct 29 shows his new club on his September items), so this is
         RotoWire's roster as of the newest fetch that saw him: pid -> {player, pos, abbr, team, seen, d}.
         'FA' / 'Free Agent' = not on a club.
Soccer has no league-wide feed call on RotoWire (player and team pages only); Transfermarkt squads cover it.

scripts/data/rotowire_moves/<sport>.json: {oldest, newest, moves, teams}. Read through moves(sport),
teams(sport) and club(sport, name, pos) (shared name matcher). scripts/roster_audit.py compares every board's roster
with it; the depth chart builds call fix_depth() so a moved player leaves his old club's chart between ESPN updates.

  python3 scripts/rotowire_moves.py                  # every sport: new news, then any unfinished backfill
  python3 scripts/rotowire_moves.py football --calls 900
  python3 scripts/rotowire_moves.py --recent 3       # also re-read the last 3 days
  python3 scripts/rotowire_moves.py --recent 30 --times 2000   # and read each move's own time (40 a run otherwise)
"""
import json
import os
import re
import sys
import time
import urllib.parse
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rotowire as RW  # noqa: E402

DIR = os.path.join(RW.ROOT, 'scripts', 'data', 'rotowire_moves')
SPORTS = ['football', 'basketball', 'hockey', 'cfootball', 'cbasketball']
START = {'cfootball': '2026-08-10', 'football': '2026-07-20', 'basketball': '2026-07-01', 'cbasketball': '2026-10-01',
         'hockey': '2026-07-01'}
CALLS = 1200
FA = {'FA', 'Free Agent', ''}
NOSCHOOL = FA | {'No Current School'}   # college: RotoWire's team for a player who has left
FRESH = 30             # days: a newest item older than this that isn't a move says nothing about today's club

_LAND = (r'spain|greece|china|turkey|israel|italy|france|germany|japan|australia|serbia|lithuania|russia|switzerland|'
         r'sweden|finland|europe|the khl|khl|the shl|shl')
# gone abroad: the headline has to say he is going or has signed there. A country alone is an NFL international game
# ("Will travel to Germany", "Expected to play in Australia") or a prospect's line in his home league ("Two-point effort
# in Finland", "Trending up in KHL")
ABROAD = re.compile(
    r'overseas|\babroad\b|euroleague|'
    r'\b(?:signs?|signed|signing|joins?|joining|deal|contract) (?:with )?(?:fc )?(?:real madrid|barcelona|olympiacos|panathinaikos|fenerbahce|'
    r'anadolu efes|maccabi|hapoel|partizan|crvena zvezda|baskonia|virtus bologna|olimpia milano|zalgiris|bayern|monaco|asvel|dubai)\b|'
    r'\b(?:head(?:s|ed|ing)?|sent|bound|off|mov(?:es|ing)|going|goes|returns?|returning|jumps?|bolts?) (?:back )?(?:to|for) (?:%s)\b|'
    r'\b(?:signs?|signed|signing|inks?|finds? work|lands? (?:a )?(?:job|deal|contract|spot|gig)|continu\w+ (?:his )?career|deal|'
    r'contract|pact) in (?:%s)\b|'
    r'\b(?:khl|shl|swiss|swedish|finnish|german|russian|czech|european|italian|spanish|turkish|chinese|israeli|greek|japanese|'
    r'australian) (?:club|team|side|deal|contract|pact|league)\b' % (_LAND, _LAND), re.I)
# "Departs" is a departure only when it is not a player leaving a game or a practice ("Departs Sunday's contest", "Departs
# with hamstring issue", "Departs to locker room"); "Departs Commanders with injury settlement" is one
INGAME = re.compile(r'game|contest|locker room|practice|\bearly\b|\blate\b|week \d|(?:sun|mon|tues|wednes|thurs|fri|satur)day|'
                    r'preseason|opener|\bhalf\b|quarter|period|overtime|\bafter\b|night football|'
                    r'with (?!.*settlement).*(?:injur|issue|illness|soreness|strain|sprain|cramp|concussion|tightness|spasm)', re.I)
EXIT1 = re.compile(r'announces retirement|^retire|hangs? up|hanging up|ends? (his )?career|brings end to career|'
                   r'calls it a career|bound for free agency|parts? ways|parting ways', re.I)
# the college exits, each read with its own guard: "Previous charges dismissed", "No longer on IR", "No longer on injury
# report" and "No longer on Patriots' sideline" are not departures
EXIT2 = re.compile(r'dismissed|'
                   r'leaves? (the )?(team|program)|left the (team|program)|'
                   r'no longer with (?!(?:the )?(?:first|second|starting|starters|ones|twos)\b)|'
                   r'no longer on .*\b(?:roster|team|squad)\b|no longer (?:a )?part of|transfer portal|'
                   r'enter(?:s|ing)? (?:the )?portal|to transfer|transferring|steps away|stepping away|retires?\b|retiring', re.I)
CHARGES = re.compile(r'\b(?:charges?|case|lawsuit|suit|complaint|citation|appeal)\b', re.I)

KINDS = [  # (kind, headline pattern), first match wins; 'move' (a club named as where he is headed) is read in kind().
    # The exits (ABROAD, EXIT1, "departs", EXIT2) and every kind's own guard are in kind()
    ('trade', r'\btraded?\b|\bdealt\b|\bacquired?\b|part of (a |the )?trade|in trade|via trade|sent to [A-Z][a-z]+ in|'
              r'\bshipped\b|\bswapped\b|\bflipped\b|in exchange'),
    ('claim', r'\bclaimed\b|\bclaims?\b off waivers|waiver claim|\bscooped\b'),
    ('waived', r'\bwaived\b|placed on waivers|\bon waivers\b|clears waivers|cleared waivers|\bcut\b|\breleased?\b|'
               r'\bterminated\b|contract terminated|buyout|bought out|\bunconditional\b|\blet go\b|loses (his )?spot|'
               r'done with \S+ (practice squad|ps)\b|dropped from (pto|tryout)|replaced by .* on (\S+ )?(practice squad|ps)\b'),
    ('practice', r'practice[- ]sq\w+|\bps\b'),
    ('up', r'\bpromoted\b|\brecalled?\b|called up\b|\bcall-up\b|elevated|signs to active|signing onto|to active roster|'
           r'joins? (the )?(nba|nhl|active)|back to (nba|nhl)|recall'),
    ('down', r'sent (down|to (the )?(ahl|echl|minors|g league))|\bassigned\b|\breassigned\b|\bdemoted\b|'
             r'to (the )?(ahl|echl|g league|minors)\b|\bloaned\b|optioned'),
    ('sign', r'\bsigns?\b|\bsigned\b|\bsigning\b|\binks?\b|agrees? to|lands? (a )?(deal|contract)|re-signs?|joins\b|'
             r'two-way (deal|contract|pact)|\bpact\b|camp deal|10-day|exhibit 10|\bextension|\bpto\b'),
]
KRE = [(k, re.compile(p, re.I)) for k, p in KINDS]
NOT = re.compile(r'injur|practice[sd]? (fully|in|on|limited)|full practice|limited practice|game-time call|'
                 r'designation|status|absent|questionable|doubtful|inactive|out for|will play|won\'t play|returns? to '
                 r'practice|week \d+|signal|call\b', re.I)
# a kind's own guard: a headline its pattern matches that is not that move
GUARD = {
    # "Dealt loss in growing rivalry" (a goalie), "Dealt with cramps in Week 1"
    'trade': re.compile(r'\bdealt (?:with|a|an|another|his|loss|first|second|third|tough|narrow|overtime|shootout|\d)\b', re.I),
    # talk before a release ("Expected to be waived", "Deemed 100 percent ahead of likely release", "Requests release"; "Set
    # to be waived" and "Will be released" stay: RotoWire often writes nothing after them), and the
    # other cuts ("Takes pay cut", "Makes the cut with Giants", "Shut down with cut lip", "Packers cut other kicker")
    'waived': re.compile(r'\b(?:expected|likely) to be (?:waived|released|cut|placed|bought out)|ahead of (?:likely |expected |possible )?release|in danger of|'
                         r'requests? (?:his )?release|securing release|\bpay cut\b|makes? the cut|^survives|'
                         r'\bcut (?:lip|hand|finger|eye|chin|foot|on|other|another|fellow)\b', re.I),
    # a role, not a call-up: "Elevated role on tap sans Cooper", "Shines with elevated snaps", "Promoted to starting lineup",
    # "Steps up when called upon"
    'up': re.compile(r'called upon|\bmay\b|could|might|\b(?:elevated|increased|expanded|bigger|larger) (?:role|snaps?|snap count|'
                     r'opportunit\w+|yardage|usage|workload|numbers)', re.I),
    # "Shines in return to AHL", "Strong start to AHL campaign", "Likely to make jump to AHL"
    'down': re.compile(r'shines|start to|likely|campaign', re.I),
    # the noun ("Showing signs of progress", "Worrying signs continue"), a lineup or a drill ("Joins starting unit Monday",
    # "Joins Lamar on IR", "Rejoins team drills"), a milestone ("Joins the 1,000-yard club") and contract talk that is
    # not a contract ("Eligible for extension", "Extension appears unlikely", "Zero targets in first game since extension")
    'sign': re.compile(r'\bsigns (?:of\b|continue|point)|\b(?:worrying|some|good|positive|encouraging|early|shows?|showing|more) signs\b|'
                       r'coaching|parade|rejoins? (?:the )?(?:team|squad|club)\b|joins? (?:\S+ )?practice\b(?! sq)|joins in\b|'
                       r'(?:elite|exclusive|select|rare|\d[\d,]*-\w+) (?:club|company|group|list)|'
                       r'\btalks\b|eligible|unlikely|\bnot\b|\bno\b|won\'t|could|\bmay\b|might|nearing|\bclose\b|next offseason|'
                       r'\blikely\b|\bsince\b|delayed|imminent|signing of\b|hurdle|paused|on hold|standstill|\brush\b', re.I),
}
# the soft words ("joins", "elevated", "promoted") are read with a second guard; a headline with a hard word ("Recalled,
# starting Thursday", "Signs with Giants, in lineup Sunday") is the move whatever else it says
HARD = {'up': re.compile(r'recall|called up\b|call-up|active roster|from (?:the )?(?:minors|ahl|echl|g league|practice)|'
                         r'\b(?:nba|nhl) (?:club|roster)|big club|majors', re.I),
        'sign': re.compile(r'\b(?:re-)?(?:signs?|signed|signing|inks?|inked|agrees?|pens?|lands?|gets|earns|secures?)\b', re.I)}
SOFT = {'up': re.compile(r'\brole\b|\bsnaps?\b|opportunit|yardage|numbers|usage|workload|\bstarting\b|\bstarter\b|lineup|'
                         r'minutes|touches|targets', re.I),
        'sign': re.compile(r'\bstarting\b|\bstarters?\b|lineup|\bunit\b|\bdrills\b|warmups|\bon IR\b', re.I)}
# up from the practice squad: a call-up, not a practice squad signing
UPFROM = re.compile(r'\b(?:up|elevated|promoted|promotion|signed|brought up|activated|bumped up) (?:off|from) (?:the )?'
                    r'(?:\S+ )?(?:practice[- ]sq\w+|ps)\b|practice[- ]squad call-?up', re.I)


MAYBE = re.compile(r'\bbut\b|likely to remain|pushes back|consider|mulling|weighs|contemplat|could|\bmay\b|might|'
                   r'rumou?r|denies|not (yet )?retir|un-?retir|comes? out of retirement|return', re.I)


# pro clubs: a headline that only names where he is going ("Sent to Jacksonville", "Bound for Jacksonville",
# "Returning to Minnesota") is a trade when the place is a club's city or nickname (case kept: RotoWire headlines are
# sentence case, so "Returning to practice" never reads as a place)
PLACE = re.compile(r'\b(?i:sent|bound|headed|heading|returning|returns|moving|going|off|shipped|flipped|dealt|'
                   r'traded|trade|lands?|landing|on (?:his|the) way)(?i: (?:to|for|in|with) (?:the )?)([A-Z][a-z]+(?: [A-Z][a-z]+)?)')
# a signing's club in the headline, read by dest() only (kind() reads PLACE): "Plans to sign with Philadelphia" over a
# body that names the club he left first ("a buyout with the Grizzlies ... contract with the 76ers"; Jul 25 2026)
SIGNED = re.compile(r'\b(?i:sign(?:s|ing|ed)?|(?:inks?|inking|signs?|agrees? to|lands?) (?:an? )?(?:[\w-]+ ){0,2}'
                    r'(?:deal|pact|contract))(?i: with (?:the )?)([A-Z][a-z]+(?: [A-Z][a-z]+)?)')
PRO = ('football', 'basketball', 'hockey')


# trade talk that isn't a trade: "Trade out of Baltimore unlikely", "Drawing interest on trade market", "Trade to
# Cincinnati falls through", "Trade target for Vikings", "Eyeing trade out of New York"
RUMOR = re.compile(r'unlikely|interest|potential|fall(s|en)? through|fell through|\bvoided\b|rescinded|target|candidate|'
                   r'request|buzz|market|rumou?r|eyeing|eyes\b|drawing|staying|stays|remains?\b|available|availability|'
                   r'\bnot\b|\bno\b|talks|shopp|won\'t|wouldn\'t|block|could|\bmay\b|might|possib|expected|deadline|'
                   r'consider|wants?\b|asks?\b|seek|demand|chatter|specul|linked|inquir|calls|\?|discuss|explor|open to|'
                   r'listening|hold(s|ing)? out|hopes?\b|likely|nearing|close to|in play|on the block|speaking|denies|'
                   r'declin|assur|reportedly (?:want|seek)|amid|ahead of|before|after|standoff|reshape|desire|persists', re.I)


def _exit(h):
    """a departure the headline reports: retired, gone abroad, left the club or the program"""
    return bool(EXIT1.search(h) or ABROAD.search(h) or (re.search(r'\bdeparts\b', h, re.I) and not INGAME.search(h)))


def kind(head, sp=None):
    """the move a headline reports, or None. sp (a pro sport) also reads a club named as a destination."""
    h = head or ''
    if MAYBE.search(h) and _exit(h):
        return None           # "Retired, but likely to remain on roster", "Mulling retirement"
    if re.search(r'\b10-day\b.*\bexpir', h, re.I):
        return 'waived'       # "Second 10-day contract expires": he is off the club until a new deal is reported
    if re.search(r'\b(shipped|sent|sends?) (back )?down\b', h, re.I):
        return 'down'
    if re.search(r'trade|\bdeal', h, re.I) and RUMOR.search(h):
        return None
    if sp in PRO and not re.search(r'injur|practice|lineup|action|\bIR\b', h, re.I):
        m = PLACE.search(h)
        if m and club_of(sp, m.group(1)):
            return 'move'     # trade or signing: the item text says which (scripts/transactions.py)
    if re.search(r'\bloaned\b', h, re.I):
        return 'down'         # "Loaned to Swiss team": still the club's
    if _exit(h):
        return 'exit'
    if sp not in PRO and re.search(r'\b(?i:transferr?(?:ing|s|ed)?) to [A-Z]', h):
        return 'sign'         # college: "Transferring to San Jose State" is an arrival
    for k, r in KRE:
        if r.search(h):
            g = GUARD.get(k)
            if g and g.search(h) or (k in SOFT and SOFT[k].search(h) and not HARD[k].search(h)):
                continue      # not this move; a later kind may still fit
            if k == 'claim' and re.search(r'\bnot claimed\b', h, re.I):
                return 'waived'   # "Not claimed off waivers": he cleared
            if k == 'practice' and UPFROM.search(h):
                return 'up'
            if k in ('up', 'sign', 'practice') and NOT.search(h) and not re.search(r'recall|sign|promot|squad|elevat', h, re.I):
                return None
            return k
    m = EXIT2.search(h)
    if m and not (m.group(0).lower() == 'dismissed' and CHARGES.search(h)):
        return 'exit'
    return None


_CLUBS = {}


def clubs(sp):
    """{city / nickname / full name: RotoWire abbr} from the clubs the feed has named this season (pro sports; a city
    two clubs share, New York or Los Angeles, is left out)"""
    if sp not in _CLUBS:
        full = {}
        for t in (load(sp).get('teams') or {}).values():
            if t.get('abbr') and t['abbr'] not in FA and t.get('team') and t['team'] not in FA:
                full[t['team']] = t['abbr']
        out, seen = {}, {}
        for nm, ab in full.items():
            w = nm.split()
            keys = {nm, w[-1], ' '.join(w[-2:]) if len(w) > 2 else w[-1], ' '.join(w[:-1])}
            if nm in ('Boston Red Sox', 'Chicago White Sox'):
                keys.add(' '.join(w[-2:]))
            for k in keys:
                if k:
                    seen.setdefault(k, set()).add(ab)
        for k, v in seen.items():
            if len(v) == 1:
                out[k] = next(iter(v))
        _CLUBS[sp] = out
    return _CLUBS[sp]


def club_of(sp, name):
    """a club's RotoWire abbr from its city / nickname ("Jacksonville", "Jaguars", "New England"); a two-word capture
    that isn't a club falls back to its first word ("Minnesota Tuesday")"""
    if sp not in PRO:
        return None
    c = clubs(sp)
    n = (name or '').strip()
    return c.get(n) or (c.get(n.split()[0]) if ' ' in n else None)


_NAMES = {}


def _clubs_re(sp):
    if sp not in _NAMES:
        ks = sorted(clubs(sp), key=len, reverse=True)
        _NAMES[sp] = re.compile(r'\b(' + '|'.join(re.escape(k) for k in ks) + r')\b') if ks else None
    return _NAMES[sp]


def dest(sp, head, body, player=''):
    """(to, frm): RotoWire abbrs of the club a trade / claim / signing sends him to and the one he leaves, read from
    the headline then the item text ("traded to the Jaguars", "Bound for Jacksonville", "The Vikings acquired Cousins
    from the Raiders", "claimed off waivers by Miami"); None where the text doesn't say"""
    if sp not in PRO:
        return None, None
    R = _clubs_re(sp)
    if not R:
        return None, None
    to = frm = None
    m = PLACE.search(head or '')
    if m:
        to = club_of(sp, m.group(1))
    m = None if to else SIGNED.search(head or '')
    if m:
        to = club_of(sp, m.group(1))
    b = body or ''
    last = (player or '').split()[-1:]
    if last and club_of(sp, last[0]):        # "Boston signed a training camp contract with the Bulls": Brandon Boston, no club
        b = re.sub(r'\b%s\b(?! [A-Z])' % re.escape(last[0]), '', b)
    if not to:
        m = re.search(r'\b(?:to|by|with|for|joins?|joining) (?:the )?' + R.pattern, b)
        to = club_of(sp, m.group(1)) if m else None
        m2 = re.search(R.pattern + r' (?:have |has |are |were |officially |reportedly )*(?:acquir|claim|sign|land|add|'
                       r'trad(?:ed|ing) for|pick(?:ed)? up|bring)', b)
        if m2 and (not m or m2.start() < m.start()) and not re.search(r'\bto (?:the )?' + R.pattern, b[:m2.start()]):
            to = club_of(sp, m2.group(1))
    m = re.search(r'\bfrom (?:the )?' + R.pattern, b)
    if m:
        frm = club_of(sp, m.group(1))
    if not frm:
        for x in R.finditer(b):
            c = club_of(sp, x.group(1))
            if c and c != to:
                frm = c
                break
    return to, (frm if frm != to else None)


def load(sp):
    try:
        return json.load(open(os.path.join(DIR, f'{sp}.json')))
    except (OSError, ValueError):
        return {'oldest': None, 'newest': None, 'moves': {}, 'teams': {}}


_SCH = {}


def school(sp, m):
    """college: the school a move's player was last at when RotoWire's item shows none ("No Current School", "Free
    Agent": the feed renders every item with his team as of the fetch, so a portal entry loses its school). In order:
    the school kept by _add from an earlier fetch, his team on an earlier item in the injury news store (same RotoWire
    id), the one board school the headline or the item's first clause names ("No longer on Ball State's roster"; the
    rest of the text names reporters and papers, "Cade Hampton of The Star Press"), his newest move in the site's
    portal file, the one board player of his name. None when nothing says."""
    if m.get('team') and m['team'] not in NOSCHOOL:
        return m['team']
    if sp not in _SCH:
        site = {v: k for k, v in SITE.items()}[sp]
        byp, tn, byn, port = {}, {}, {}, {}
        def j(*p):
            try:
                return json.load(open(os.path.join(RW.ROOT, *p)))
            except (OSError, ValueError):
                return {}
        for v in (j('scripts', 'data', 'rotowire_news.json').get('items') or {}).values():
            if v.get('sport') == sp and v.get('team') and v['team'] not in NOSCHOOL and v.get('pid'):
                if v.get('ts', 0) >= byp.get(v['pid'], (0, ''))[0]:
                    byp[v['pid']] = (v.get('ts', 0), v['team'])
        import names as NM
        d = j('static', 'data', f'{site}-all.json')
        try:
            i_n, i_t = d['cols'].index('name'), d['cols'].index('team')
            for r in d['rows']:
                if r[i_t]:
                    tn[r[i_t]] = r[i_t]
                    byn.setdefault(NM.key(r[i_n]), set()).add(r[i_t])
        except (KeyError, ValueError):
            pass
        if site == 'cfb':
            for r in sorted(j('data', 'cfb_portal.json').get('moves') or [], key=lambda r: r.get('date') or ''):
                if r.get('name') and (r.get('to') or r.get('from')):
                    port[NM.key(r['name'])] = r.get('to') or r['from']
        else:
            for x in sorted(j('static', 'data', 'cbb', 'portal.json').get('seasons') or [], key=lambda x: str(x.get('s'))):
                for r in x.get('rows') or []:
                    if r.get('n') and r.get('tm'):
                        port[NM.key(r['n'])] = r['tm']
        ks = sorted(tn, key=len, reverse=True)
        _SCH[sp] = (byp, re.compile(r"(?<![\w'-])(" + '|'.join(re.escape(k) for k in ks) + r")(?![\w-])") if ks else None, byn, port, NM, ks)
    byp, R, byn, port, NM = _SCH[sp][:5]
    t = (_data(sp).get('schools') or {}).get(m['pid']) or (byp.get(m['pid']) or (0, None))[1]
    if t:      # the board's spelling (RotoWire's "Louisiana State" is the boards' "LSU")
        return next((x for x in _SCH[sp][5] if NM.same_team(x, t)), t)
    if R:      # his own name never names his school ("Bryant plans to enter the portal": La'Don Bryant of Northern Illinois)
        txt = (m.get('head') or '') + ' . ' + (m.get('body') or '').split(',')[0]
        for w in sorted({m.get('player') or ''} | set((m.get('player') or '').split()), key=len, reverse=True):
            if len(w) > 1: txt = re.sub(r"(?<![\w'-])" + re.escape(w) + r"(?![\w-])", ' ', txt)
        hit = set(R.findall(txt))
        if len(hit) == 1:
            return next(iter(hit))
    k = NM.key(m['player'])
    if port.get(k):
        return port[k]
    c = byn.get(k) or set()
    return next(iter(c)) if len(c) == 1 else None


def save(sp, S):
    os.makedirs(DIR, exist_ok=True)
    p = os.path.join(DIR, f'{sp}.json')
    with open(p + '.tmp', 'w') as f:
        json.dump(S, f, indent=0, separators=(',', ':'), sort_keys=True)   # a line an entry: small diffs
    os.replace(p + '.tmp', p)


def _feed(sp, last, n=25):
    u = f'https://www.rotowire.com/{sp}/ajax/get-more-updates.php?' + urllib.parse.urlencode(
        {'type': 'sport', 'itemID': 1, 'lastUpdateTime': last, 'numUpdates': n})
    return json.loads(RW._get(u))


def _day(s):
    try:
        return datetime.strptime(s.strip(), '%B %d, %Y').date().isoformat()
    except (ValueError, AttributeError):
        return None


TIMES = [40]     # extra calls a run may spend on moves' own times (--times N)
PT = None


def _ts(t):
    """the feed's "2026-12-01 14:54:35.510" (US Pacific, checked against the headline pages' datePublished) -> epoch seconds"""
    global PT
    if PT is None:
        from zoneinfo import ZoneInfo
        PT = ZoneInfo('America/Los_Angeles')
    return round(datetime.strptime(t[:19], '%Y-%m-%d %H:%M:%S').replace(tzinfo=PT).timestamp())


def _stamp(sp, S, items, last, new_last):
    """a move's own time (`ts`). An item shows its day only, but a call for n items answers with the time of the nth
    (`newLastUpdateTime`), so a move at place i of a page costs one call for i + 1 items from the same start; the last
    item of the page is free. Inside the run's budget; a move it misses is read when a later run pages past it."""
    for i, it in enumerate(items):
        d = _day(it['day'])
        m = S['moves'].get(f"{it.get('pid')}:{d}:{it['head']}") if d else None
        if m is None or m.get('ts'):
            continue
        t = new_last if i == len(items) - 1 else None
        if t is None and TIMES[0] > 0:
            TIMES[0] -= 1
            try:
                t = _feed(sp, last, i + 1).get('newLastUpdateTime')
            except Exception as e:  # noqa: BLE001
                print(f'rotowire moves {sp}: time of {it["player"]}: {e}')
            time.sleep(0.25)
        if t:
            try:
                m['ts'] = _ts(t)
            except ValueError:
                pass


def _add(S, items, fetched):
    n = 0
    for it in items:
        d = _day(it['day'])
        if not d or not it.get('pid'):
            continue
        k = kind(it['head'], sp)
        to = frm = None
        if k in ('trade', 'claim', 'sign', 'move'):
            to, frm = dest(sp, it['head'], it.get('body'), it.get('player'))
        t = S['teams'].get(it['pid'])
        # the feed is newest first: the first item a run sees for a player is his newest; a later run's same-day
        # item is newer than an earlier run's
        if t is None or d > t['d'] or (d == t['d'] and fetched > t['seen']):
            S['teams'][it['pid']] = {'player': it['player'], 'pos': it['pos'], 'abbr': it['abbr'], 'team': it['team'],
                                     'seen': fetched, 'd': d, 'head': it['head'], 'kind': k,
                                     **({'to': to} if to else {})}
        if sp in ('cfootball', 'cbasketball') and it.get('team') and it['team'] not in NOSCHOOL:
            S.setdefault('schools', {})[it['pid']] = it['team']   # his last school: the feed shows none once he leaves
        if not k:
            continue
        key = f"{it['pid']}:{d}:{it['head']}"
        if key in S['moves']:
            continue
        S['moves'][key] = {'pid': it['pid'], 'player': it['player'], 'pos': it['pos'], 'abbr': it['abbr'],
                           'team': it['team'], 'head': it['head'], 'body': it['body'][:400], 'd': d, 'kind': k,
                           **({'to': to} if to else {}), **({'frm': frm} if frm else {})}
        n += 1
    return n


def walk(sp, calls=CALLS, recent=0):
    """Page from now back to the newest stored fetch (new news), then on from the oldest page back to the season's
    start (an unfinished backfill). Saves after every 20 calls so a cut-off run keeps its pages."""
    S = load(sp)
    now = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S.000')
    legs = []
    if recent:     # re-read the last few days (items stored before a pattern change)
        from datetime import timedelta
        legs.append(('re', now, (datetime.now(timezone.utc) - timedelta(days=recent)).strftime('%Y-%m-%d %H:%M:%S.000')))
    if S['newest']:
        legs.append(('new', now, S['newest']))
    if (S['oldest'] or now) > START[sp]:
        legs.append(('back', S['oldest'] or now, START[sp]))
    used = added = 0
    for kd, last, stop in legs:
        done = False
        while last and last > stop and used < calls:
            try:
                d = _feed(sp, last)
            except Exception as e:  # noqa: BLE001
                print(f'rotowire moves {sp}: {e}')
                time.sleep(5)
                try:
                    d = _feed(sp, last)
                except Exception:  # noqa: BLE001
                    break
            used += 1
            items = RW.parse(sp, d.get('updatesHTML') or '')
            added += _add(S, items, now)
            _stamp(sp, S, items, last, d.get('newLastUpdateTime'))
            last = d.get('newLastUpdateTime')
            if kd == 'back':
                S['oldest'] = START[sp] if d.get('noMoreUpdates') or not last or last <= START[sp] else last
            if d.get('noMoreUpdates') or not items:
                done = True
                break
            if used % 20 == 0:
                save(sp, S)
            time.sleep(0.25)
        if kd == 'new' and (done or not last or last <= stop):
            S['newest'] = now
    if not S['newest'] and used:
        S['newest'] = now
    if sp in ('cfootball', 'cbasketball'):
        S['exits'] = exits(sp, S)     # read by scripts/fetch_cfb.mjs and scripts/cbb_games_live.py
    save(sp, S)
    print(f'rotowire moves {sp}: {used} calls, {added} new moves, {len(S["moves"])} moves, '
          f'{len(S["teams"])} players, back to {S["oldest"]}')
    return S


# ---- readers -------------------------------------------------------------------------------------------------------

_D = {}


def _data(sp):
    if sp not in _D:
        _D[sp] = load(sp)
    return _D[sp]


def moves(sp):
    """this season's moves, oldest first (re-read with today's patterns)"""
    out = []
    for m in _data(sp)['moves'].values():
        k = kind(m['head'], sp)
        if k:
            m = dict(m, kind=k)
            if k in ('trade', 'claim', 'sign', 'move') and 'to' not in m:
                to, frm = dest(sp, m['head'], m.get('body'), m.get('player'))
                m.update({x: v for x, v in (('to', to), ('frm', frm)) if v})
            out.append(m)
    return sorted(out, key=lambda m: m['d'])


def teams(sp):
    return _data(sp)['teams']


def exits(sp, S=None):
    """college: players whose newest move is leaving the program (dismissed, portal, medical retirement, left the
    team) and whose newest news since isn't a return: [{pid, player, team, pos, d, head}]"""
    S = S or _data(sp)
    last = {}
    for m in sorted(S['moves'].values(), key=lambda m: m['d']):
        k = kind(m['head'])
        if k:
            last[m['pid']] = dict(m, kind=k)
    out = []
    for pid, m in last.items():
        t = S['teams'].get(pid) or {}
        if m['kind'] != 'exit' or (t.get('d', '') > m['d'] and re.search(r'return|rejoin|back with', t.get('head', ''), re.I)):
            continue
        out.append({x: m[x] for x in ('pid', 'player', 'team', 'pos', 'd', 'head')})
    return sorted(out, key=lambda m: m['d'])


def last_move(sp):
    """pid -> newest move"""
    out = {}
    for m in moves(sp):
        out[m['pid']] = m
    return out


SITE = {'nfl': 'football', 'nba': 'basketball', 'nhl': 'hockey', 'cfb': 'cfootball', 'cbb': 'cbasketball'}
# RotoWire abbreviation -> the spellings the site's sources use (ESPN, nflverse, basketball-reference)
ALIAS = {'nfl': {'LAR': {'LA', 'LAR'}, 'WAS': {'WAS', 'WSH'}, 'JAX': {'JAX', 'JAC'}, 'LV': {'LV', 'LVR', 'OAK'}},
         'nba': {'BKN': {'BKN', 'BRK'}, 'CHA': {'CHA', 'CHO'}, 'PHO': {'PHO', 'PHX'}, 'GS': {'GS', 'GSW'},
                 'NY': {'NY', 'NYK'}, 'SA': {'SA', 'SAS'}, 'NO': {'NO', 'NOP'}, 'UTA': {'UTA', 'UTAH'},
                 'WAS': {'WAS', 'WSH'}},
         'nhl': {'LA': {'LA', 'LAK'}, 'NJ': {'NJ', 'NJD'}, 'SJ': {'SJ', 'SJS'}, 'TB': {'TB', 'TBL'},
                 'UTA': {'UTA', 'UTAH'}, 'WAS': {'WAS', 'WSH'}}}


class Ref:
    """RotoWire's newest word on each player of one sport (site key nfl/nba/nhl/cfb/cbb), joined by the shared name
    matcher: name + club first, then the exact name on another club with a fitting position (two players with one
    name are left alone)."""

    def __init__(self, sport):
        import names as NM
        self.sport, self.NM = sport, NM
        self.college = sport in ('cfb', 'cbb')
        canon = {v: k for k, vs in ALIAS.get(sport, {}).items() for v in vs}
        self.canon = lambda t: canon.get(t, t)
        eq = NM.same_team if self.college else (lambda a, b: bool(a) and bool(b) and self.canon(a) == self.canon(b))
        self.eq = eq
        self.rows = [dict(v, pid=k) for k, v in teams(SITE[sport]).items()]
        from datetime import date, timedelta
        self.fresh = (date.today() - timedelta(days=FRESH)).isoformat()
        self.week = (date.today() - timedelta(days=7)).isoformat()
        self._moves = moves(SITE[sport])
        self.last = {}
        for m in self._moves:
            self.last[m['pid']] = m
        self.M = NM.Matcher(self.rows, name='player', team='team' if self.college else 'abbr', pos='pos',
                            sport='basketball' if sport in ('nba', 'cbb') else 'football', team_eq=eq)

    def check(self, name, club, pos=None):
        """None (same club, or RotoWire can't say) or {flag, rotowire, d, head, kind, pid}:
          moved     RotoWire's newest item has him on another club
          released  ... as a free agent (waived, released, cut, retired, gone overseas)
          practice  NFL: on a practice squad (off the 53; RotoWire lists him FA)
          minors    NHL: his newest item sent him to the AHL/ECHL (still the club's, off its NHL roster)
          exit      college: his newest move is leaving the program (dismissed, portal, retirement)"""
        hit, how = self.M.find(name, team=club, pos=None if self.sport == 'nhl' else pos)
        if not hit:
            return None
        rw = hit['team'] if self.college else hit['abbr']
        mv = self.last.get(hit['pid'])
        k = kind(hit.get('head') or '', SITE[self.sport])
        # a trade or claim written before RotoWire moved him: the item still shows the old club, the text names the new
        to = None
        # only for a week: past that RotoWire's own club for him is current, and the destination text is history
        if not self.college and k in ('trade', 'claim', 'move') and hit['d'] >= self.week:
            to = hit.get('to') or dest(SITE[self.sport], hit.get('head'), '')[0]
            if not to and mv and mv['d'] >= hit['d'] and mv['kind'] in ('trade', 'claim', 'move'):
                to = mv.get('to')
        if to and self.canon(to) != self.canon(rw):
            rw = to
            how = (how or '').replace('+team', '')
            if self.canon(to) == self.canon(club):
                return None       # already on the club the trade sent him to
        out = lambda f: {'flag': f, 'rotowire': rw if rw and rw not in FA else 'FA', 'd': hit['d'],
                         'head': hit.get('head'), 'kind': k, 'pid': hit['pid'],
                         'move': {x: mv[x] for x in ('d', 'kind', 'head')} if mv else None}
        if how and how.endswith('+team'):
            if self.college and k == 'exit':
                return out('exit')
            if self.sport == 'nhl' and k == 'down':
                return out('minors')
            if not self.college and k == 'exit':
                return out('released')   # retired, gone overseas, left the club (RotoWire may keep the old club)
            return None
        if self.college:
            return None       # college players don't change schools in season: another school = another player
        # another club: the same name could be another player. Football needs the same position group (or a
        # logged move this season); NHL rows join without positions, so two players of one name never join
        moved_logged = hit['pid'] in self.last
        if self.sport == 'nfl' and not moved_logged:
            g = lambda x: self.NM._POSGRP.get(str(x or '').upper().split('/')[0])
            if not pos or not g(pos) or g(pos) != g(hit.get('pos')):
                return None
        # an old item that isn't a move (a summer-league line in July) doesn't outweigh today's chart
        if (not k or k == 'move') and hit['d'] < self.fresh:
            return None
        if k == 'exit':
            return out('released')   # retired or gone abroad; RotoWire may still show a club
        if rw in FA:
            if k in ('sign', 'claim', 'trade', 'up', 'move'):
                return None   # written before the signing took effect: the item still shows FA
            if k == 'practice' or (not k and mv and mv['kind'] == 'practice'):
                return out('practice')   # on a practice squad (RotoWire lists FA); club kept
            if self.sport == 'nfl' and not moved_logged:
                return None
            return out('released')
        return out('moved') if rw else None

def retag(sport, rows, club='tm', name='n', pos='pos', released=False, hist=None, label=''):
    """Put each row on RotoWire's club when RotoWire has him moved (trade, claim, signing since the source's
    roster); released=True also sets 'FA' for a player RotoWire has waived, released or retired (forward-looking
    boards: contract value, projections). hist names a 'A/B' clubs-so-far field that gets the new club appended.
    Writes the source's own spelling of the club. Never raises: a missing log leaves the rows as they are."""
    if not isinstance(rows, list):
        return 0              # an id -> value map (NBA xAAV): no clubs to retag
    try:
        R = Ref(sport)
        have = {r.get(club) for r in rows}
        n = 0
        for r in rows:
            if not r.get(name) or not r.get(club):
                continue
            c = R.check(r[name], r[club], r.get(pos))
            if not c:
                continue
            if c['flag'] == 'moved':
                to = next((x for x in sorted(ALIAS.get(sport, {}).get(c['rotowire'], {c['rotowire']})) if x in have),
                          c['rotowire'])
            elif c['flag'] == 'released' and released:
                to = 'FA'
            else:
                continue
            if hist and r.get(hist) is not None:
                r[hist] = '/'.join([x for x in str(r[hist]).split('/') if x and x != to] + [to])
            r[club] = to
            n += 1
        if n:
            print(f'rotowire moves: {n} {sport} {label} rows retagged to RotoWire clubs')
        return n
    except Exception as e:  # noqa: BLE001
        print(f'rotowire moves: retag {sport} {label} skipped ({e!r})')
        return 0


def drop_moved(sport, name, club, pos=None, R={}):
    """True when a depth chart should drop this player from this club: RotoWire's newest item moved, released or
    (NHL) sent him to the minors, and that item is a transaction from the last FRESH days (ESPN's chart is daily;
    this only covers the gap)."""
    try:
        if sport not in R:
            R[sport] = Ref(sport)
        c = R[sport].check(name, club, pos)
        return bool(c and c['flag'] in ('moved', 'released', 'minors') and c['kind'] and c['d'] >= R[sport].fresh)
    except Exception:  # noqa: BLE001
        return False


def _test():
    """headlines from the Dec 1 2026 files: the ones that were read as moves and are not, and real moves beside them"""
    kcp = ('Caldwell-Pope (finger) agreed to a buyout with the Grizzlies on Saturday and plans to sign a one-year, $3.9 '
           'million contract with the 76ers, Shams Charania of ESPN reports.')
    assert dest('basketball', 'Plans to sign with Philadelphia', kcp) == ('PHI', 'MEM'), dest('basketball', 'Plans to sign with Philadelphia', kcp)
    assert dest('basketball', 'Inks deal with Brooklyn', '')[0] == 'BKN'
    assert dest('basketball', 'Lands camp deal with Chicago', 'Boston signed a training camp contract with the Bulls on Friday.', 'Brandon Boston') == ('CHI', None)
    assert dest('basketball', 'Traded', 'Smith was traded to the Bulls from the Boston Celtics.', 'X Smith') == ('CHI', 'BOS')
    F, B, H, C = 'football', 'basketball', 'hockey', 'cfootball'
    cases = [
        # not a departure: a player leaving a game, an international game, an injury list, a court case
        (B, 'Departs to locker room', None), (B, 'Departs with hamstring issue', None), (F, "Departs Sunday's contest", None),
        (F, 'Departs late during Thursday Night Football', None), (F, 'Departs practice early Saturday', None),
        (F, 'Will travel to Germany', None), (F, 'Two catches in Spain', None), (F, 'Expected to play in Australia', None),
        (F, "Won't travel with team to Australia", None), (H, 'Two-point effort in Finland', None), (H, 'Trending up in KHL', None),
        (F, 'No longer on IR', None), (F, 'No longer on injury report', None), (F, "No longer on Patriots' sideline", None),
        ('cbasketball', 'Previous charges dismissed', None), (C, 'Departs game with injury', None),
        # departures
        (F, 'Departs Cleveland', 'exit'), (F, 'Departs Commanders with injury settlement', 'exit'), (C, 'Departs program', 'exit'),
        (F, 'No longer with Buffalo', 'exit'), (C, "No longer on Ball State's roster", 'exit'), (C, 'Dismissed from program', 'exit'),
        (B, 'Finds work in Spain', 'exit'), (B, 'Heading to Greece', 'exit'), (H, 'Headed to KHL', 'exit'), (H, 'Signs in KHL', 'exit'),
        (H, 'Agrees to KHL contract', 'exit'), (H, 'Signs with Swedish club', 'exit'), (B, 'Signs in Europe', 'exit'),
        (B, 'Lands overseas deal in China', 'exit'), (F, 'Announces retirement', 'exit'), (F, 'Hanging up cleats', 'exit'),
        (C, 'Plans to enter portal', 'exit'), (C, 'Medically retires from football', 'exit'), (H, 'Loaned to Swiss team', 'down'),
        ('cbasketball', 'Transferring to San Jose State', 'sign'),
        # not a signing: the noun, a lineup, a drill, a milestone, contract talk
        (B, 'Worrying signs continue', None), (F, 'Showing signs of progress', None), (B, 'Signs of rust in season opener', None),
        (B, 'Joins starting unit Monday', None), (F, 'Joins Lamar on IR', None), (B, 'Joins starting lineup', None),
        (F, 'Rejoins team drills', None), (H, 'Joins exclusive club Monday', None), (C, 'Joins the 1,000-yard club', None),
        (B, 'Eligible for extension', None), (B, 'Extension appears unlikely', None), (F, 'Zero targets in first game since extension', None),
        (F, 'Contract extension talks on hold', None), (F, 'Not expected to sign before start of season', None),
        (F, 'Faces competition with signing of Waller', None), (B, 'Joins coaching staff in Dallas', None),
        # signings
        (F, 'Signs with active roster ahead of Week 3', 'sign'), (H, 'Signs offer sheet with New Jersey', 'sign'), (B, 'Agrees to five-year extension', 'sign'),
        (H, 'Signs largest contract in NHL history', 'sign'), (F, 'Joins forces with Chargers', 'sign'), (B, 'To sign with Thunder', 'sign'),
        (F, 'Lands extension after strong start to 2026', 'sign'), (F, 'Signs before elevation', 'sign'), (H, 'Signs PTO', 'sign'),
        (F, 'Signs one-year deal, starting Sunday', 'sign'),
        # not a call-up: a role
        (F, 'Elevated role on tap sans Cooper', None), (F, 'Shines with elevated snaps', None), (B, 'Promoted to starting lineup', None),
        (F, 'Only one catch despite elevated snap count', None), (C, 'Steps up when called upon', None), (C, 'May be promoted to starter', None),
        # call-ups
        (F, 'Elevated for Week 12', 'up'), (F, 'Elevated to active roster', 'up'), (B, 'Recalled from G League', 'up'), (H, 'Called up Wednesday', 'up'),
        (H, 'Recalled, starting Thursday', 'up'), (F, 'Promoted to 53-man roster again', 'up'), (F, 'Elevated from practice squad', 'up'),
        (F, 'Signed off practice squad', 'up'),
        # before a release, and the other cuts
        (B, 'Expected to be waived', None), (F, 'Deemed 100 percent ahead of likely release', None), (F, 'Requests release from Bolts', None),
        (F, 'In danger of being cut', None), (F, 'Takes pay cut from Houston', None), (F, 'Makes the cut with Giants', None),
        (B, 'Shut down with cut lip', None), (F, 'Packers cut other kicker', None),
        # releases: RotoWire often writes no second item after "Set to be waived" / "Will be released", so those stay (one
        # row a release: scripts/transactions.py folds a second item inside three days)
        (B, 'Set to be waived', 'waived'), (F, 'Will be released by Giants', 'waived'), (F, 'Goes unclaimed on waivers', 'waived'),
        (F, 'Gets cut by Bills', 'waived'), (F, "Doesn't survive roster cut", 'waived'), (F, 'Cut by Philly, likely bound for PS', 'waived'),
        (F, 'Not claimed off waivers', 'waived'), (F, "Let go from Baltimore's practice squad", 'waived'), (H, 'Dropped from PTO', 'waived'),
        (F, 'Waived from IR by Browns', 'waived'),
        # a knee, a contract run out, a buyout still to come, a club abroad
        (B, 'Suffers knee hyperextension', None), (B, '10-day contract expires', 'waived'), (B, 'Second 10-day contract expires', 'waived'),
        (B, 'Signs second 10-day contract', 'sign'), (B, 'Inks 10-day deal', 'sign'), (B, 'Inks extension with New York', 'sign'),
        (B, 'Expected to be bought out by Wizards', None), (B, 'Bought out by Wizards', 'waived'), (B, 'Signing with Real Madrid', 'exit'),
        (B, 'Signs with FC Barcelona', 'exit'),
        # the rest
        (F, "Signs with Miami's practice sqaud", 'practice'), (F, 'Reverts to practice squad after starting', 'practice'),
        (H, 'Dealt loss in growing rivalry', None), (C, 'Dealt with cramps in Week 1', None), (H, 'Dealt Thursday', 'trade'),
        (H, 'Shines in return to AHL', None), (H, 'Sent to AHL on conditioning loan', 'down'), (F, 'Claimed off waivers', 'claim'),
    ]
    bad = [(sp, h, kind(h, sp), want) for sp, h, want in cases if kind(h, sp) != want]
    assert not bad, bad
    assert school('cfootball', {'pid': '0', 'player': 'x', 'team': 'Tulsa'}) == 'Tulsa'
    _SCH['cfootball'] = ({}, re.compile(r"(?<![\w'-])(Northern Illinois|Bryant|Brown)(?![\w-])"), {}, {}, __import__('names'), ['Northern Illinois', 'Bryant', 'Brown'])
    _data('cfootball').setdefault('schools', {})
    assert school('cfootball', {'pid': '-1', 'player': "La'Don Bryant", 'team': 'No Current School', 'head': 'Plans to enter portal', 'body': "Bryant plans to enter the NCAA's transfer portal, 247Sports reports."}) is None
    assert school('cfootball', {'pid': '-1', 'player': 'Landan Brown', 'team': 'No Current School', 'head': "No longer on Northern Illinois' roster", 'body': 'Brown is planning to enter the transfer portal.'}) == 'Northern Illinois'
    _SCH.pop('cfootball')
    print(f'rotowire moves ok: {len(cases)} headlines')


if __name__ == '__main__':
    if '--test' in sys.argv:
        _test()
        sys.exit(0)
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    calls = int(sys.argv[sys.argv.index('--calls') + 1]) if '--calls' in sys.argv else CALLS
    if '--calls' in sys.argv:
        args = [a for a in args if a != str(calls)]
    recent = int(sys.argv[sys.argv.index('--recent') + 1]) if '--recent' in sys.argv else 0
    if '--times' in sys.argv:
        TIMES[0] = int(sys.argv[sys.argv.index('--times') + 1])
        args = [a for a in args if a != str(TIMES[0])]
    args = [a for a in args if a != str(recent)]
    for sp in (args or SPORTS):
        walk(sp, calls, recent)
