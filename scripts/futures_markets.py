#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Team futures as one market consensus (Noah, Dec 1 2026: market odds are no longer Polymarket only; Kalshi, Novig and
sportsbook prices all count where they make the market number more accurate). Read by scripts/futures_board.py.
Paper only, display and model input only: nothing here places or sizes a bet. Stdlib only.

    python3 scripts/futures_markets.py nfl      # every venue's quotes by market, then the consensus
    python3 scripts/futures_markets.py --test

Venues, all public and keyless:
  Polymarket US  gateway.polymarket.us event by slug (scripts/polymarket.py), a Yes market a team
  Kalshi         api.elections.kalshi.com/trade-api/v2 markets by series, a Yes market a team
  Novig          api.novig.com/v3/public catalog (scripts/novig.py), a Yes / No market a team
  DraftKings     ESPN's core futures lists, one-sided prices with the vig in

A quote is (p, w). An exchange quote with both sides is its mid, w 1 inside a 6 cent spread, 6 / spread past it and
no price past 30 cents; a one-sided quote at the edge of the book (ask <= 5 cents, bid >= 95) is the mid against 0
or 1; any other one-sided quote is a bound, not a price, and is left out. A team's quotes under half its best
venue's weight are left out too. DraftKings prices are de-vigged alone first (the power method, to the market's
slots) and count at w 1.

consensus(): for each market and group (the league, a conference, a division), the weighted mean of the venues'
log-odds a team, then every team moved by one log-odds shift so the group sums to its slots (1 winner, 7 NFL playoff
teams a conference, 12 CFP teams, 68 tournament bids). A team no venue lists has no market number (None, never 0);
its share of the slots is taken from the ARK sim, so a market that has dropped the clinched and the eliminated still
sums right. A one-winner group is left without a market when the teams no venue lists hold over a fifth of it while
still undecided, or when the raw quotes sum outside half to double the target. A qualifier market (several slots)
that covers too little of its field is kept as the raw means of its tight quotes (w >= .5), unsummed, and named in
`raw`: an exchange mid holds no vig to take out, and the sim's share of the field is too large to lean on. A rule
set, not a fit: no weight here was chosen on results.
"""
import json
import math
import os
import re
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import names  # noqa: E402

UA = 'arkndjl.net arkboard (odds research)'
KALSHI = 'https://api.elections.kalshi.com/trade-api/v2'
ESPN = 'https://sports.core.api.espn.com/v2/sports/{}/leagues/{}/seasons/{}/futures?limit=100'
LG = {'nba': ('basketball', 'nba'), 'nfl': ('football', 'nfl'), 'cfb': ('football', 'college-football'),
      'cbb': ('basketball', 'mens-college-basketball')}
CODE = {'DK': 'DraftKings', 'K': 'Kalshi', 'N': 'Novig', 'PM': 'Polymarket'}
# venues the board's market number reads (Noah, Dec 26 2026): the consensus over Polymarket and Kalshi beat Polymarket
# alone at t -2.06 on 308 ended markets, short of the ship bar (data/gate_bar_research.json, 2.45), so the number is
# DraftKings alone again, as before Dec 1; every venue is still read and logged (retest fwd_futures_consensus)
SERVED = ('DK',)
TIGHT, WIDE, EDGE = 0.06, 0.30, 0.05

DIVS = [f'{c}{d}' for c in ('afc', 'nfc') for d in ('east', 'north', 'south', 'west')]
NBADIV = ('atl', 'cen', 'se', 'nw', 'sw', 'pac')
# Polymarket US event slug (regex, the date inside the slug left open) -> field
PM = {'nfl': [(r'nfl-champ-[\d-]+-w$', 'sb'), (r'nfl-(afc|nfc)champ-[\d-]+-w$', 'conf'),
              (r'nfl-(%s)-[\d-]+-w$' % '|'.join(DIVS), 'div'), (r'nfl-[\d-]+-playoffq$', 'playoff')],
      'nba': [(r'nba-champ-[\d-]+-w$', 'title'), (r'nba-(east|west)conf-[\d-]+-w$', 'conf'),
              (r'nba-(%s)div-[\d-]+-w$' % '|'.join(NBADIV), 'div'), (r'nba-playoffs-[\d-]+-q$', 'playoff')],
      'cfb': [(r'cfb-champ-[\d-]+-w$', 'title'), (r'cfb-cfp-[\d-]+-playoffq$', 'cfp'),
              (r'cfb-[a-z0-9]+champ-[\d-]+-w(inner)?$', 'conf'), (r'cfb-big12-[\d-]+-w$', 'conf')],
      'cbb': [(r'cbb-champ-[\d-]+-w$', 'title'), (r'cbb-semifinals-[\d-]+-q$', 'f4'),
              (r'cbb-[a-z0-9]+reg-[\d-]+-w$', 'conf'), (r'cbb-[a-z0-9]+tourn-[\d-]+-w$', 'conft')]}
# Kalshi series -> field: (ticker regex, series title regex or None, field)
KX = {'nfl': [(r'KXSB$', None, 'sb'), (r'KXNFL(AFC|NFC)CHAMP$', None, 'conf'),
              (r'KXNFL(AFC|NFC)(EAST|NORTH|SOUTH|WEST)$', None, 'div'), (r'KXNFLPLAYOFF$', None, 'playoff')],
      'nba': [(r'KXNBA$', None, 'title'), (r'KXNBA(EAST|WEST)$', None, 'conf'),
              (r'KXNBA(ATLANTIC|CENTRAL|SOUTHEAST|NORTHWEST|SOUTHWEST|PACIFIC)$', None, 'div'),
              (r'KXNBAPLAYOFF$', None, 'playoff')],
      'cfb': [(r'KXNCAAF$', None, 'title'), (r'KXNCAAF(PLAYOFF|CFP)$', r'Playoff Qualifiers$', 'cfp'),
              (r'KXNCAAF[A-Z0-9]+$', r'^[A-Za-z0-9 -]+ Champion$', 'conf')],
      'cbb': [(r'KXMARMAD$', None, 'title'), (r'KXMAKEMARMAD$', None, 'bid'),
              (r'KXNCAAMB[A-Z0-9]+REG$', r'Regular Season Champion$', 'conf'),
              (r'KXNCAAMB[A-Z0-9]+$', r'Conference Tournament$', 'conft')]}
# Kalshi events inside one series that are different markets: event ticker suffix -> field
KX_EVENT = {'cbb': {'KXMARMADROUND': [(r'F4$', 'f4'), (r'R(76|68)$', 'bid')]}}     # the 2027 field is 76 teams
# Novig event description -> field
NV = {'nfl': {'Super Bowl Winner': 'sb', 'AFC Conference Winner': 'conf', 'NFC Conference Winner': 'conf',
              'To Make The Playoffs': 'playoff',
              **{f'{c} {d} Winner': 'div' for c in ('AFC', 'NFC') for d in ('East', 'North', 'South', 'West')}},
      'nba': {'Championship Winner': 'title', 'Eastern Conference Winner': 'conf', 'Western Conference Winner': 'conf',
              'To Make The Playoffs': 'playoff'},
      'cfb': {'Championship Winner': 'title'}, 'cbb': {'Championship Winner': 'title'}}
NV_LG = {'nfl': 'NFL', 'nba': 'NBA', 'cfb': 'NCAAF', 'cbb': 'NCAAB'}
# DraftKings through ESPN: (futures name regex, field)
DK = {'nfl': [(r'Super Bowl Winner', 'sb'), (r'Conference\s*-?\s*Winner', 'conf'), (r'Division', 'div'),
              (r'To Make the Playoffs', 'playoff')],
      'nba': [(r'^NBA - Winner', 'title'), (r'Conference - Winner', 'conf'), (r'Division$', 'div')],
      'cfb': [(r'^NCAA\(F\) - Championship', 'title')],
      'cbb': [(r'^NCAA\(B\) - Winner', 'title'), (r'Winner \(reg\. season\)', 'conf')]}
# spellings of one college the shared matcher keeps apart (a venue's label against the board's): each set is one team
SYN = [{'appalachianstate', 'appstate'}, {'miamioh', 'miamiohio'}, {'southernmississippi', 'southernmiss'},
       {'ulmonroe', 'louisianamonroe'}, {'vatech', 'virginiatech'}, {'miami', 'miamifl', 'miamiflorida'},
       {'usf', 'southflorida'}, {'floridainternational', 'floridaintl', 'fiu'}, {'umass', 'massachusetts'},
       {'ncstate', 'northcarolinastate'}, {'saintjohns', 'stjohns'}, {'saintmarys', 'saintmarysca'},
       {'sandiegostate', 'sandiegost'}, {'losangelesclippers', 'laclippers'}, {'fsu', 'floridastate'},
       {'penn', 'pennsylvania'}, {'fdu', 'fairleighdickinson'}, {'centralconnecticutstate', 'centralconnecticut'},
       {'gramblingstate', 'grambling'}, {'nichollsstate', 'nicholls'}, {'tennesseemartin', 'utmartin'},
       {'uscupstate', 'southcarolinaupstate'}, {'atalbany', 'ualbany', 'albany'}, {'iuindy', 'iuindianapolis', 'iupui'},
       {'southeasternlouisiana', 'selouisiana'}]


def curl(url):
    for k in range(3):
        try:
            r = subprocess.run(['curl', '-sS', '--compressed', '-m', '30', '-A', UA, url], capture_output=True, text=True, timeout=40)
            return json.loads(r.stdout)
        except (ValueError, subprocess.TimeoutExpired):
            time.sleep(1 + k)
    return {}


def espn(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'arkndjl.net futures'}), timeout=60) as r:
                return json.load(r)
        except Exception:            # noqa: BLE001
            time.sleep(2 * (i + 1))
    return {}


def implied(american):
    a = float(american)
    return 100 / (a + 100) if a > 0 else -a / (-a + 100)


def quote(bid, ask):
    """(p, w) from one Yes market's best bid and ask (None = that side is empty), or None when it is no price"""
    bid = bid if bid is not None and bid > 0 else None
    ask = ask if ask is not None and ask < 1 else None
    if bid is not None and ask is not None and ask >= bid:
        sp = ask - bid
        return ((bid + ask) / 2, min(1.0, TIGHT / sp) if sp > 0 else 1.0) if sp <= WIDE else None
    if ask is not None and bid is None and ask <= EDGE:
        return ask / 2, 1.0
    if bid is not None and ask is None and bid >= 1 - EDGE:
        return (bid + 1) / 2, 1.0
    return None


def devig(raw, slots=1.0):
    """{team: implied chance, vig in} -> {team: no-vig chance} by the power method: p ** k with the one k that makes
    them sum to `slots` (k > 1 when the book holds a margin). Against scaling it takes more out of the longshots,
    where a many-way book keeps most of its margin. Under two prices they are scaled"""
    ps = {t: min(p, 0.9999) for t, p in raw.items() if 0 < p}
    tot = sum(ps.values())
    if len(ps) < 2 or tot <= 0:
        return {t: min(1.0, p * slots / tot) for t, p in ps.items()} if tot > 0 else {}
    lo, hi = (1.0, 60.0) if tot > slots else (0.01, 1.0)
    for _ in range(80):
        k = (lo + hi) / 2
        lo, hi = (k, hi) if sum(p ** k for p in ps.values()) > slots else (lo, k)
    k = (lo + hi) / 2
    return {t: p ** k for t, p in ps.items()}


def logit(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def shift(ps, target):
    """every chance moved by one log-odds shift so they sum to `target`"""
    if not ps or target <= 0:
        return {}
    if target >= len(ps):
        return dict.fromkeys(ps, 1.0)
    z = {t: logit(p) for t, p in ps.items()}
    lo, hi = -30.0, 30.0
    for _ in range(80):
        c = (lo + hi) / 2
        lo, hi = (lo, c) if sum(1 / (1 + math.exp(-(v + c))) for v in z.values()) > target else (c, hi)
    c = (lo + hi) / 2
    return {t: 1 / (1 + math.exp(-(v + c))) for t, v in z.items()}


# ---------------------------------------------------------------- team names

class Teams:
    """venue labels -> the board's team key. Pro: the league code. College: the ESPN id"""

    def __init__(self, sport, rows):
        self.sport, self.by, self.code, self.espn = sport, {}, {}, {}
        for r in rows:                       # r: {'k', 'names': [...], 'codes': [...], 'espn': id}
            for n in r.get('names') or []:
                self.by.setdefault(names.team_key(n), r['k'])
            for c in r.get('codes') or []:
                self.code.setdefault(c.upper(), r['k'])
            if r.get('espn'):
                self.espn[str(r['espn'])] = r['k']
        self.miss = set()

    def find(self, label, code=None):
        k = names.team_key(label or '')
        t = self.by.get(k)
        if t is None:
            t = next((self.by[x] for g in SYN if k in g for x in sorted(g) if x in self.by), None)
        if t is None and code and self.sport in ('nfl', 'nba'):
            t = self.code.get(code.upper())
        if t is None and label:
            self.miss.add(label)
        return t


def pro_teams(sport, power):
    """the pro leagues' team list from ESPN, on the board's codes"""
    fix = {'nfl': {'WSH': 'WAS', 'LAR': 'LA'}, 'nba': {}}[sport]
    have = {t['t'] for t in power}
    sp, lg = LG[sport]
    rows = []
    j = espn(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/{lg}/teams?limit=100')
    for t in j['sports'][0]['leagues'][0]['teams']:
        t = t['team']
        k = fix.get(t['abbreviation'], t['abbreviation'])
        if k not in have:
            continue
        nm = [t['displayName'], t.get('shortDisplayName') or t['name'], t['name']]
        loc = t.get('location') or ''
        codes = [k, t['abbreviation']] + {'LA': ['LAR'], 'WAS': ['WSH'], 'GS': ['GSW'], 'NO': ['NOP'], 'NY': ['NYK'], 'SA': ['SAS'],
                                          'UTAH': ['UTA'], 'WSH': ['WAS'], 'LV': ['LVR'], 'JAX': ['JAC'], 'KC': ['KAN'],
                                          'NE': ['NWE'], 'GB': ['GNB'], 'SF': ['SFO'], 'TB': ['TAM'], 'PHX': ['PHO'], 'BKN': ['BRK']}.get(k, [])
        rows.append({'k': k, 'names': nm, 'codes': codes, 'espn': t['id'], 'loc': loc})
    seen = {}
    for r in rows:
        seen.setdefault(names.team_key(r['loc']), []).append(r)
    for v in seen.values():                  # a city with one team answers to the city alone (Kalshi: "Washington")
        if len(v) == 1:
            v[0]['names'].append(v[0]['loc'])
    return rows


# ---------------------------------------------------------------- venues: {field: {team: (p, w)}}

def _put(out, f, t, q):
    if t is not None and q is not None:
        old = out.setdefault(f, {}).get(t)
        if old is None or q[1] > old[1]:
            out[f][t] = (min(max(q[0], 1e-4), 1 - 1e-4), q[1])


def pm_slugs():
    import polymarket
    slugs, off = [], 0
    while off < 9000:
        j = polymarket.get(f'/v1/events?limit=100&offset={off}&active=true&closed=false')
        ev = (j or {}).get('events') or []
        slugs += [e['slug'] for e in ev if e.get('slug')]
        if len(ev) < 100:
            break
        off += 100
    return slugs


def polymarket_quotes(sport, teams, slugs=None):
    import polymarket
    out = {}
    slugs = pm_slugs() if slugs is None else slugs
    for pat, f in PM[sport]:
        for slug in [s for s in slugs if re.match(pat, s)]:
            j = polymarket.get(f'/v1/events/slug/{slug}')
            e = (j or {}).get('event') or j or {}
            tm = {t['id']: t for t in e.get('teams') or []}
            for m in e.get('markets') or []:
                if m.get('closed'):
                    continue
                yes = [x for x in m.get('marketSides') or [] if x.get('long')]
                t = tm.get(yes[0].get('teamId')) if yes else None
                if not t:
                    continue
                k = teams.find(t.get('name'), t.get('abbreviation'))
                _put(out, f, k, quote(polymarket._v(m.get('bestBidQuote')), polymarket._v(m.get('bestAskQuote'))))
    return out


def _kx_num(m, k):
    v = m.get(k + '_dollars')
    try:
        return float(v) if v not in (None, '') else None
    except ValueError:
        return None


def kalshi_series():
    return {s['ticker']: s.get('title') or '' for s in curl(f'{KALSHI}/series?category=Sports&limit=1000').get('series') or []}


def kalshi_quotes(sport, teams, series=None):
    out = {}
    series = kalshi_series() if series is None else series
    done = set()
    todo = [(tk, f) for pat, tpat, f in KX[sport] for tk, title in sorted(series.items())
            if re.match(pat, tk) and (tpat is None or re.search(tpat, title.strip()))]
    todo += [(tk, None) for tk in KX_EVENT.get(sport, {}) if tk in series]
    for tk, f in todo:
        if tk in done:
            continue
        done.add(tk)
        cur = ''
        for _ in range(6):
            for k in range(4):               # a rate-limited call answers without the list: wait and ask again
                j = curl(f'{KALSHI}/markets?series_ticker={tk}&status=open&limit=1000' + (f'&cursor={cur}' if cur else ''))
                if 'markets' in j:
                    break
                time.sleep(1.5 * (k + 1))
            for m in j.get('markets') or []:
                ff = f
                if ff is None:
                    ff = next((x for pat, x in KX_EVENT[sport][tk] if re.search(pat, m.get('event_ticker') or '')), None)
                if ff is None:
                    continue
                k = teams.find(m.get('yes_sub_title'), (m.get('ticker') or '').rsplit('-', 1)[-1])
                _put(out, ff, k, quote(_kx_num(m, 'yes_bid'), _kx_num(m, 'yes_ask')))
            cur = j.get('cursor') or ''
            if not cur:
                break
        time.sleep(0.25)
    return out


def novig_quotes(sport, teams):
    import novig
    out = {}
    for e in novig.pages('events', league=NV_LG[sport]):
        f = NV[sport].get(e.get('description') or '')
        if not f:
            continue
        for m in novig.pages('markets', event=e['eventId']):
            oc = {(o.get('name') or '').lower(): novig.bid(o) for o in m.get('outcomes') or []}
            yes, no = oc.get('yes'), oc.get('no')
            # 'Phoenix Suns CHAMPIONSHIP_WINNER', 'Houston Texans Yes TO_MAKE_THE_PLAYOFFS'
            k = teams.find(re.sub(r'\s+Yes$', '', (m.get('description') or '').rsplit(' ', 1)[0]))
            _put(out, f, k, quote(yes, 1 - no if no is not None else None))
        time.sleep(0.25)
    return out


def dk_quotes(sport, teams, season, group, slots, ark):
    """DraftKings' one-sided prices from ESPN, each market de-vigged alone: a one-winner list to 1 inside each group
    it covers, a Yes list (playoffs) to the slots its teams' groups hold, less the share of the teams it leaves
    out (the clinched and the eliminated), read from the ARK sim as in consensus()"""
    out = {}
    for it in espn(ESPN.format(*LG[sport], season)).get('items', []):
        fut = espn(it['$ref']) if '$ref' in it and 'futures' not in it else it
        f = next((x for pat, x in DK[sport] if re.search(pat, fut.get('name') or '')), None)
        if not f:
            continue
        raw = {}
        for x in fut.get('futures', []):
            if (x.get('provider') or {}).get('name') != 'DraftKings':
                continue
            for b in x.get('books', []):
                ref = (b.get('team') or {}).get('$ref') or ''
                k = teams.espn.get(ref.split('/teams/')[1].split('?')[0]) if '/teams/' in ref else None
                try:
                    if k is not None:
                        raw[k] = implied(b['value'])
                except (ValueError, KeyError, TypeError):
                    continue
        by = {}
        for k, p in raw.items():
            by.setdefault(group(f, k), {})[k] = p
        for g, v in by.items():
            a = {t: p or 0 for t, p in ark.get(f, {}).items() if group(f, t) == g}
            a_all = sum(a.values())
            target = slots(f, g) * (1 - sum(p for t, p in a.items() if t not in v) / a_all) if a_all > 0 else 0
            if len(v) < 2 or target <= 0.02 or sum(v.values()) < 0.9 * target:      # a list too short to hold the slots
                continue
            for k, p in devig(v, min(target, len(v) - 1e-6)).items():
                _put(out, f, k, (p, 1.0))
        time.sleep(0.3)
    return out


def collect(sport, teams, season, group, slots, ark, only=None):
    """{venue code: {field: {team: (p, w)}}}; a venue that fails is left out and named on stdout"""
    out = {}
    for code, fn in (('PM', lambda: polymarket_quotes(sport, teams)), ('K', lambda: kalshi_quotes(sport, teams)),
                     ('N', lambda: novig_quotes(sport, teams)), ('DK', lambda: dk_quotes(sport, teams, season, group, slots, ark))):
        if only and code not in only:
            continue
        try:
            out[code] = fn()
        except Exception as e:           # noqa: BLE001
            print(f'{CODE[code]} futures failed: {e}')
    return out


def consensus(quotes, ark, group, slots, fields):
    """quotes {venue: {field: {team: (p, w)}}}, ark {field: {team: chance}} -> ({field: {team: chance}},
    {field: {team: 'K+PM'}}, fields left unsummed): see the module note"""
    mk, src, unsummed = {}, {}, set()
    for f in fields:
        groups = {}
        for t in ark.get(f, {}):
            groups.setdefault(group(f, t), []).append(t)
        for g, ts in groups.items():
            n = slots(f, g)
            raw, who, wt = {}, {}, {}
            for t in ts:
                qs = [(v, quotes[v][f][t]) for v in sorted(quotes) if t in quotes[v].get(f, {})]
                if not qs:
                    continue
                best = max(w for _, (_, w) in qs)
                qs = [q for q in qs if q[1][1] >= best * 0.5]
                sw = sum(w for _, (_, w) in qs)
                raw[t] = 1 / (1 + math.exp(-sum(w * logit(p) for _, (p, w) in qs) / sw))
                who[t], wt[t] = '+'.join(v for v, _ in qs), best
            if not raw:
                continue
            a_all = sum(ark[f].get(t) or 0 for t in ts)
            a_un = sum(ark[f].get(t) or 0 for t in ts if t not in raw)
            open_un = sum(ark[f].get(t) or 0 for t in ts if t not in raw and 0.02 < (ark[f].get(t) or 0) < 0.98)
            target = n * (1 - a_un / a_all) if a_all > 0 else 0
            if a_all > 0 and open_un <= 0.2 * n and target > 0.02 and 0.5 <= sum(raw.values()) / target <= 2.0:
                out = shift(raw, target)
            elif n > 1:
                out = {t: p for t, p in raw.items() if wt[t] >= 0.5}
                unsummed.add(f)
            else:
                continue
            for t, p in out.items():
                mk.setdefault(f, {})[t] = p
                src.setdefault(f, {})[t] = who[t]
    return mk, src, unsummed


def test():
    assert abs(quote(0.40, 0.44)[0] - 0.42) < 1e-9 and quote(0.40, 0.44)[1] == 1.0 and quote(None, 0.01) == (0.005, 1.0) and quote(0.99, None)[1] == 1.0
    assert 0.29 < quote(0.2, 0.4)[1] < 0.31 and quote(0.1, 0.6) is None and quote(None, 0.4) is None and quote(0.3, None) is None and quote(None, None) is None
    raw = {'a': implied(-150), 'b': implied(250), 'c': implied(600), 'd': implied(2000)}
    v, tot = devig(raw), sum(raw.values())
    assert abs(sum(v.values()) - 1) < 1e-6 and v['a'] > raw['a'] / tot and v['d'] < raw['d'] / tot
    v = devig({'a': 0.95, 'b': 0.9, 'c': 0.6, 'd': 0.3, 'e': 0.1}, 2)
    assert abs(sum(v.values()) - 2) < 1e-6 and v['a'] > v['b'] > v['c'] > v['d'] > v['e'] and v['a'] < 1
    s = shift({'a': 0.9, 'b': 0.6, 'c': 0.5, 'd': 0.3}, 2)
    assert abs(sum(s.values()) - 2) < 1e-6 and s['a'] > s['b'] > s['c'] > s['d'] and max(s.values()) < 1
    # two venues, one team unlisted and settled in the sim (clinched): the listed teams share what is left
    ark = {'div': {'A': 1.0, 'B': 0.0, 'C': 0.0, 'D': 0.0}, 'po': {'A': 0.99, 'B': 0.6, 'C': 0.4, 'D': 0.01, 'E': 0.5, 'F': 0.5}}
    q = {'K': {'po': {'B': (0.62, 1), 'C': (0.40, 1), 'E': (0.5, 1), 'F': (0.5, 1), 'D': (0.005, 1)}},
         'PM': {'po': {'B': (0.60, 1), 'C': (0.38, 1), 'E': (0.52, 1), 'F': (0.48, 1)}}}
    one = lambda f, t: ''                                 # noqa: E731
    mk, src, un = consensus(q, ark, one, lambda f, g: 1 if f == 'div' else 3, ['div', 'po'])
    assert 'div' not in mk and 'A' not in mk['po'] and abs(sum(mk['po'].values()) - 3 * (1 - 0.99 / 3.0)) < 1e-6 and not un
    assert src['po']['B'] == 'K+PM' and src['po']['D'] == 'K' and 0.59 < mk['po']['B'] < 0.64
    # an undecided team nobody lists holds too much of a one-winner group: no market for it
    mk, _, _ = consensus({'K': {'x': {'B': (0.3, 1), 'C': (0.2, 1)}}}, {'x': {'A': 0.5, 'B': 0.3, 'C': 0.2}}, one, lambda f, g: 1, ['x'])
    assert mk == {}
    # a qualifier market that covers too little of its field: the tight quotes as they are, named as unsummed
    mk, _, un = consensus({'K': {'po': {'B': (0.6, 1), 'C': (0.4, 0.3)}}}, ark, one, lambda f, g: 3, ['po'])
    assert mk == {'po': {'B': 0.6}} or abs(mk['po']['B'] - 0.6) < 1e-9 and 'C' not in mk['po'] and un == {'po'}
    # a wide quote is dropped beside a tight one
    mk, src, _ = consensus({'K': {'x': {'A': (0.5, 1), 'B': (0.5, 1)}}, 'PM': {'x': {'A': (0.9, 0.3), 'B': (0.5, 1)}}},
                           {'x': {'A': 0.5, 'B': 0.5}}, one, lambda f, g: 1, ['x'])
    assert src['x']['A'] == 'K' and abs(mk['x']['A'] - 0.5) < 1e-6
    print('futures_markets: ok')


if __name__ == '__main__':
    if sys.argv[1:] == ['--test']:
        test()
    else:
        import futures_board
        futures_board.main(sys.argv[1], show=True)
