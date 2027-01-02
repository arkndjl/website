#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Our season sims next to the market's futures (data/futures_board_<sport>.json), NFL, NBA, CFB and CBB. Display and
model input only: no positions, no stakes. The win-total backtest (data/futures_fit.json) found no proven edge, so the
page labels these as not beating the line yet.

    python3 scripts/futures_board.py nba    # after scripts/nba_games.py (data/nba_games.json)
    python3 scripts/futures_board.py nfl    # after scripts/nfl_games.py
    python3 scripts/futures_board.py cfb    # after scripts/cfb_model.mjs (data/cfb_model.json)
    python3 scripts/futures_board.py cbb    # after scripts/cbb_games.py (data/cbb_games.json)
    python3 scripts/futures_board.py --test

Markets (MK): NFL Super Bowl, conference, division, playoffs; NBA title, conference, playoffs; CFB national title,
the 12-team playoff, conference title; CBB national title, tournament bid, Final Four, conference regular season
(conf) and conference tournament (conft). The market side is DraftKings through ESPN alone since Dec 26 2026
(SERVED in scripts/futures_markets.py; the consensus with Polymarket US, Kalshi and Novig missed the ship bar). Each market
is summed to its slots, and every venue is still read and logged.

A row: the team (college: id = its ESPN id, cn = its conference), then for each market f our sim's chance (f), the market's chance with the vig out (f + 'Dk', the
name kept from the first board; null where no served venue lists the team, never 0) and the venues
behind it (f + 'Src': DK, K, N, PM joined by +). Top level: books (venues a market), read (when each market's
prices were read, UTC), slots (what each market sums to), priced (teams with a market number), raw (markets left
unsummed: a qualifier market that lists too little of its field, so its tight exchange mids stand as they are).

Every board is logged once a day to scripts/data/snaps/futures/<sport>-<yyyy-mm>.jsonl: one row a market,
{t, s, f, a: {team: our chance}, m: {team: consensus}, v: {venue: {team: its own quote}}}, so the weight on our sim
against the market can be fit a sport and market once the seasons end (retests fwd_futures_blend_<sport>).
"""
import json
import os
import sys
import time
import urllib.request


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'arkndjl.net futures'}), timeout=60) as r:
                return json.load(r)
        except Exception:
            if i == 3:
                raise
            time.sleep(2 * (i + 1))


def implied(american):
    a = float(american)
    return 100 / (a + 100) if a > 0 else -a / (-a + 100)


def _nfl(d):
    rows = [{'k': t['t'], 't': t['t'], 'rec': t['rec'], 'xW': t['wins'], 'g': {'conf': t['dv'].split()[0], 'div': t['dv'], 'playoff': t['dv'].split()[0]},
             'a': {f: t.get(f) for f in ('sb', 'playoff', 'conf', 'div')}} for t in d['power']]
    return rows, int(d['season']), d['asof']


def _nba(d):
    rows = [{'k': t['t'], 't': t['t'], 'rec': t['rec'], 'xW': t['wins'], 'g': {'conf': t['cname'], 'playoff': t['cname']},
             'a': {f: t.get(f) for f in ('title', 'playoff', 'conf')}} for t in d['power']]
    return rows, int(d['season']), d['asof']


def _cfb(d):
    import season
    rows = [{'k': str(t['tid']), 't': t['team'], 'id': str(t['tid']), 'cn': t['conf'], 'rec': t['rec'], 'xW': t.get('projW'),
             'names': [t['team'], t.get('abbr') or t['team']], 'g': {'conf': t['conf']},
             'a': {'title': t.get('natl'), 'cfp': t.get('cfp'), 'conf': None if 'Independent' in t['conf'] else t.get('title')}} for t in d['sim']]
    return rows, int(season.value('cfb', 'season')), d['asof']


def conf_share(t):
    """a CBB team's regular season title chance as the venues settle it, 1/N of a title N teams share (titleN; Kalshi's rule).
    `title` counts a share as a whole title and summed to 39 over 32 conferences on Dec 21 2026, each against a market made to
    sum to one. A board from before titleN reads `title`"""
    return t['titleN'] if t.get('titleN') is not None else t.get('title')


def _cbb(d):
    rows = []
    for t in d['power']:
        nc = t.get('nc') or {}
        rows.append({'k': str(t['id']), 't': t['t'], 'id': str(t['id']), 'cn': t['conf'], 'rec': t['rec'], 'xW': t.get('xW'),
                     'names': [t['t']], 'g': {'conf': t['conf'], 'conft': t['conf']},
                     'a': {'title': nc.get('champ'), 'bid': nc.get('bid'), 'f4': nc.get('f4'), 'conf': conf_share(t), 'conft': nc.get('auto')}})
    import season
    return rows, int(season.value('cbb', 'season')), d['asof']


# sport -> (the sim's file, its reader, markets in board order, slots a group where not 1)
MK = {'nfl': ('nfl_games.json', _nfl, ['sb', 'playoff', 'conf', 'div'], {'playoff': 7}),
      'nba': ('nba_games.json', _nba, ['title', 'playoff', 'conf'], {'playoff': 8}),
      'cfb': ('cfb_model.json', _cfb, ['title', 'cfp', 'conf'], {'cfp': 12}),
      'cbb': ('cbb_games.json', _cbb, ['title', 'bid', 'f4', 'conf', 'conft'], {'bid': 76, 'f4': 4})}     # 2027: a 76-team field
SNAP = os.path.join(ROOT, 'scripts', 'data', 'snaps', 'futures')


def board(sport, rows, quotes, fields, slot_n):
    """(board rows, market {f: {k: p}}, venues {f: {k: 'K+PM'}}, markets left unsummed) from the sim rows and every
    venue's quotes"""
    import futures_markets as fm
    grp = {r['k']: r['g'] for r in rows}
    group = lambda f, k: grp[k].get(f, '')                # noqa: E731
    slots = lambda f, g: slot_n.get(f, 1)                 # noqa: E731
    ark = {f: {r['k']: r['a'].get(f) for r in rows if r['a'].get(f) is not None} for f in fields}
    mk, src, unsummed = fm.consensus(quotes, ark, group, slots, fields)
    out = []
    for r in rows:
        o = {x: r[x] for x in ('t', 'id', 'cn', 'rec', 'xW') if x in r}
        for f in fields:
            o[f] = r['a'].get(f)
            m = mk.get(f, {}).get(r['k'])
            o[f + 'Dk'] = round(m, 4) if m is not None else None
            if m is not None:
                o[f + 'Src'] = src[f][r['k']]
        out.append(o)
    return out, mk, src, sorted(unsummed)


def log(sport, stamp, rows, mk, quotes, fields):
    """one row a market, once a UTC day (the day's first run): our chances, the consensus and each venue's own quote"""
    fn = os.path.join(SNAP, f'{sport}-{stamp[:7]}.jsonl')
    if os.path.exists(fn) and any(l.startswith('{"t":"' + stamp[:10]) for l in open(fn)):
        return 0
    new = []
    for f in fields:
        m = {k: round(p, 4) for k, p in mk.get(f, {}).items()}
        a = {r['k']: round(r['a'][f], 4) for r in rows if r['a'].get(f) is not None and (r['a'][f] >= 0.0005 or r['k'] in m)}
        v = {c: {k: round(p, 4) for k, (p, w) in q[f].items()} for c, q in sorted(quotes.items()) if q.get(f)}
        if a:
            new.append({'t': stamp, 's': sport, 'f': f, 'a': a, 'm': m, 'v': v})
    os.makedirs(SNAP, exist_ok=True)
    with open(fn, 'a') as fh:
        for r in new:
            fh.write(json.dumps(r, separators=(',', ':')) + '\n')
    return len(new)


def main(sport, show=False):
    sys.path.insert(0, os.path.join(ROOT, 'scripts'))
    import futures_markets as fm
    fn, reader, fields, slot_n = MK[sport]
    d = json.load(open(os.path.join(ROOT, 'data', fn)))
    rows, season, model_asof = reader(d)
    if sport in ('nfl', 'nba'):
        teams = fm.Teams(sport, fm.pro_teams(sport, d['power']))
    else:
        teams = fm.Teams(sport, [{'k': r['k'], 'names': r['names'], 'espn': r['id']} for r in rows])
    grp = {r['k']: r['g'] for r in rows}
    ark = {f: {r['k']: r['a'].get(f) for r in rows if r['a'].get(f) is not None} for f in fields}
    quotes = fm.collect(sport, teams, season, lambda f, k: grp[k].get(f, ''), lambda f, g: slot_n.get(f, 1), ark)
    stamp = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    # the market number reads fm.SERVED alone; every venue's quote is still logged for the blend fits
    out_rows, mk, src, unsummed = board(sport, rows, {c: q for c, q in quotes.items() if c in fm.SERVED}, fields, slot_n)
    books = {f: ' / '.join(sorted({fm.CODE[c] for s in v.values() for c in s.split('+')})) for f, v in src.items() if v}
    # groups the sim prices (FBS independents have no conference title)
    n_groups = {f: len({r['g'].get(f, '') for r in rows if r['a'].get(f) is not None}) for f in fields}
    out = {'sport': sport, 'season': season, 'asof': stamp, 'modelAsof': model_asof,
           'book': ' / '.join(sorted({b for v in books.values() for b in v.split(' / ')})) or 'no market', 'books': books,
           'read': {f: stamp for f in books}, 'slots': {f: slot_n.get(f, 1) * n_groups[f] for f in fields},
           'priced': {f: len(mk.get(f, {})) for f in fields}, 'raw': unsummed, 'markets': fields, 'rows': out_rows}
    old = None
    try:
        old = json.load(open(os.path.join(ROOT, 'data', f'futures_board_{sport}.json')))
    except (OSError, ValueError):
        pass
    if old and sum(out['priced'].values()) == 0 and sum((old.get('priced') or {'x': 1}).values()) > 0:
        return print(sport, 'no venue answered; the board is kept as it was')
    with open(os.path.join(ROOT, 'data', f'futures_board_{sport}.json'), 'w') as fh:
        json.dump(out, fh, indent=1)
    logged = log(sport, stamp, rows, mk, quotes, fields)
    print(sport, len(out_rows), 'teams', out['priced'], books, f'logged {logged}')
    if teams.miss:
        print('  venue names with no board team:', sorted(teams.miss)[:60])
    if show:
        for f in fields:
            print(f, {c: len(q.get(f, {})) for c, q in quotes.items()}, 'sum', round(sum(mk.get(f, {}).values()), 3))
            top = sorted(out_rows, key=lambda r: -(r.get(f + 'Dk') or 0))[:6]
            print('  ', [(r['t'], r[f], r.get(f + 'Dk'), r.get(f + 'Src')) for r in top])


def test():
    import futures_markets as fm
    fm.test()
    rows = [{'k': k, 't': k, 'rec': '', 'xW': 0, 'g': {'conf': c, 'playoff': c}, 'a': {'title': a, 'playoff': p, 'conf': None}}
            for k, c, a, p in (('A', 'E', 0.5, 0.9), ('B', 'E', 0.3, 0.6), ('C', 'W', 0.2, 0.5), ('D', 'W', 0.0, 0.0))]
    q = {'K': {'title': {'A': (0.45, 1), 'B': (0.35, 1), 'C': (0.25, 1)}, 'playoff': {'A': (0.9, 1), 'B': (0.2, 1)}}}
    out, mk, src, _ = board('nba', rows, q, ['title', 'playoff', 'conf'], {'playoff': 1})
    by = {r['t']: r for r in out}
    assert abs(sum(mk['title'].values()) - 1) < 1e-6 and by['D']['titleDk'] is None and by['D']['title'] == 0.0     # null, not 0
    assert by['A']['titleSrc'] == 'K' and 'titleSrc' not in by['D']
    assert abs(by['A']['playoffDk'] + by['B']['playoffDk'] - 1) < 1e-3 and by['C']['playoffDk'] is None             # W: no quotes
    assert by['A']['confDk'] is None and by['A']['conf'] is None
    assert conf_share({'title': .5, 'titleN': .3}) == .3 and conf_share({'title': .5}) == .5 and conf_share({'title': .5, 'titleN': 0.0}) == 0.0
    print('futures_board: ok')


if __name__ == '__main__':
    test() if sys.argv[1:] == ['--test'] else main(sys.argv[1], show='--show' in sys.argv)
