# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Charts (every sport page: players > charts > career chart, scatter) -> static/data/charts/<sport>.json.
Display only: nothing is fit here and no number is typed. Each file is every player-season the site already holds for
that sport, read from the files the boards read, packed for the two tools in assets/js/charts.js.

    python3 scripts/charts_build.py [nba nhl nfl soccer cfb cbb tennis cs2]    # default: all (cs2 needs numpy)
    python3 scripts/charts_build.py --stale    # only the sports not built today (process-refresh.yml, cs2.yml)
    python3 scripts/charts_build.py --test

File: {sport, asof, cur, seasons [[y, label]], m [{k, l, n, d, u, pred, lo}], pair {metric: its projection},
def {career [a, b], scatter [x, y]}, qual (hover text), flt [[col, label]], dict {col: names}, cols, p [[name, photo]], rows}.
A row is [player index, season, q (1 = qualified), team, pos, (lg), metric...]; team, pos and lg are indexes into dict.
A metric a row lacks is null.
u is the unit group: two metrics in one group share an axis on the career chart. pred marks the predictive ones.
A new metric = a line in that sport's M and a value in its reader."""
import datetime as dt
import glob
import gzip
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import names  # noqa: E402

OUT = os.path.join(ROOT, 'static', 'data', 'charts')
SPORTS = ['nba', 'nhl', 'nfl', 'soccer', 'cfb', 'cbb', 'tennis', 'cs2']


def L(*p):
    f = os.path.join(ROOT, *p)
    with (gzip.open(f, 'rt') if f.endswith('.gz') else open(f)) as fh:
        return json.load(fh)


def m(k, l, n, d=1, u=None, pred=0, lo=0):
    """a metric: key, label as the boards write it, what it stands for, decimals, unit group, predictive, lower is better"""
    o = {'k': k, 'l': l, 'n': n, 'd': d, 'u': u or k}
    if pred: o['pred'] = 1
    if lo: o['lo'] = 1
    return o


def num(v, d=2):
    if v is None or isinstance(v, bool) or isinstance(v, str): return None
    try:
        if v != v: return None
    except TypeError:
        return None
    r = round(float(v), d)
    return int(r) if r == int(r) else r


class Book:
    """rows by (player id, season); a later source fills what an earlier one left empty"""
    def __init__(self):
        self.rows, self.who = {}, {}

    def add(self, pid, y, name=None, ph=None, **v):
        pid = str(pid)
        w = self.who.setdefault(pid, [name, ph])
        if name and not w[0]: w[0] = name
        if ph and not w[1]: w[1] = ph
        r = self.rows.setdefault((pid, int(y)), {})
        for k, x in v.items():
            if x is not None and r.get(k) is None: r[k] = x
        return r


def pack(sport, book, M, seasons, cur, pair, dflt, qual, flt, asof):
    keys = [x['k'] for x in M]
    meta = ['tm', 'pos'] + [f[0] for f in flt if f[0] not in ('tm', 'pos')]
    ids = sorted({pid for pid, _ in book.rows}, key=lambda i: (names.fold(book.who[i][0] or ''), i))
    ix = {pid: j for j, pid in enumerate(ids)}
    dec = {x['k']: x['d'] for x in M}
    rows, enc = [], {k: {} for k in meta}

    def code(k, v):            # team, position and league names are written once (dict) and rows carry their index
        v = v or ''
        return enc[k].setdefault(v, len(enc[k]))
    for (pid, y), r in sorted(book.rows.items(), key=lambda kv: (kv[0][1], ix[kv[0][0]])):
        vals = [num(r.get(k), max(dec[k], 0) + (1 if dec[k] else 0)) for k in keys]
        if all(v is None for v in vals): continue
        rows.append([ix[pid], y, 1 if r.get('q') else 0] + [code(k, r.get(k)) for k in meta] + vals)
    have = {k for j, k in enumerate(keys) if any(r[3 + len(meta) + j] is not None for r in rows)}
    assert have == set(keys), (sport, 'metric with no value', set(keys) - have)
    return {'sport': sport, 'asof': asof, 'cur': cur, 'seasons': [[y, seasons[y]] for y in sorted(seasons)], 'm': M, 'pair': pair,
            'def': dflt, 'qual': qual, 'flt': flt, 'dict': {k: list(enc[k]) for k in meta}, 'cols': ['p', 'y', 'q'] + meta + keys,
            'p': [[book.who[i][0], book.who[i][1]] for i in ids], 'rows': rows}


# ---------- NBA ----------
def nba():
    M = [m('xpm', 'ARKPM', 'ARK Plus-Minus, points a 100 possessions over an average player', 1, 'xpm'), m('sxpm', 'pARKPM', 'projected ARKPM next season', 1, 'xpm', 1),
         m('oxpm', 'O-ARKPM', 'offensive ARKPM', 1, 'xpm'), m('soxpm', 'pO-ARKPM', 'projected offensive ARKPM', 1, 'xpm', 1),
         m('dxpm', 'D-ARKPM', 'defensive ARKPM', 1, 'xpm'), m('sdxpm', 'pD-ARKPM', 'projected defensive ARKPM', 1, 'xpm', 1),
         m('vorx', 'VORA', 'wins over replacement on ARKPM', 1), m('bpm', 'BPM', 'box plus-minus', 1, 'xpm'), m('dpm', 'DPM', 'daily plus-minus', 1, 'xpm'),
         m('age', 'Age', 'age', 1), m('g', 'G', 'games', 0, 'g'), m('mp', 'MP', 'minutes', 0), m('mpg', 'MPG', 'minutes a game', 1)]
    B, S, asof, cur = Book(), {}, '', 0
    for f in sorted(glob.glob(os.path.join(ROOT, 'static', 'data', 'nba-xpm', '[12]*.json'))):
        d = json.load(open(f)); y = d['season']; S[y] = d['label']; cur = max(cur, y); asof = max(asof, d['asof'])
        need = 1000 * d['games'] / 82
        for p in d['players']:
            t = p.get('txpm') is not None
            B.add(p['id'], y, p['n'], p.get('ph'), tm=p['tm'], pos=p['pos'], q=(p.get('mp') or 0) >= need,
                  xpm=p['txpm'] if t else p.get('xpm'), oxpm=p['toxpm'] if t else p.get('oxpm'), dxpm=p['tdxpm'] if t else p.get('dxpm'),
                  sxpm=p.get('sxpm'), soxpm=p.get('soxpm'), sdxpm=p.get('sdxpm'), vorx=p.get('vorx'), bpm=p.get('bpm'), dpm=p.get('dpm'),
                  age=p.get('ax') or p.get('age'), g=p.get('g'), mp=p.get('mp'), mpg=(p['mp'] / p['g'] if p.get('g') else None))
    ax = {pid: r['age'] for (pid, y), r in B.rows.items() if y == cur and r.get('age') is not None}
    for (pid, y), r in B.rows.items():      # his earlier seasons read off his age today, so one career is on one clock
        if y != cur and pid in ax: r['age'] = ax[pid] - (cur - y)
    return pack('nba', B, M, S, cur, {'xpm': 'sxpm', 'oxpm': 'soxpm', 'dxpm': 'sdxpm'}, {'career': ['xpm', 'sxpm'], 'scatter': ['age', 'xpm']},
                'qualified: 1,000 minutes per 82 team games', [['pos', 'pos'], ['tm', 'team']], asof)


# ---------- NHL ----------
def nhl():
    M = [m('war', 'WAR', 'wins above replacement', 2, 'war'), m('pwar', 'pWAR', 'projected WAR, next season', 2, 'war', 1),
         m('w84', 'WAR/84', "WAR at a full-season pace, by his team's games", 2, 'war'), m('gar', 'GAR', 'goals above replacement', 1),
         m('hpm', 'ARKHPM', 'hockey plus-minus, goals a 60', 2, 'hpm'), m('o', 'Off', 'offense part of ARKHPM', 2, 'hpm'), m('d', 'Def', 'defense part of ARKHPM', 2, 'hpm'),
         m('pts', 'Pts', 'points', 0, 'pts'), m('gl', 'G', 'goals', 0, 'pts'), m('gsax', 'GSAx', 'goals saved above expected', 1),
         m('age', 'Age', 'age', 1), m('gp', 'GP', 'games', 0), m('toi', 'TOI', 'minutes on ice', 0)]
    B, S, asof, cur = Book(), {}, '', 0
    for f in sorted(glob.glob(os.path.join(ROOT, 'static', 'data', 'nhl-war', '[12]*.json'))):
        d = json.load(open(f)); y = d['season']; S[y] = d['label']; cur = max(cur, y); asof = max(asof, d['asof'])
        full = {2013: 48, 2020: 70, 2021: 56}.get(y) or (84 if y >= 2027 else 82)
        club = lambda p: (p.get('tm') or '').split('/')[-1]
        tgs = d.get('tg') or {}
        if not tgs:          # a finished season's file has no club games: the most any of its players dressed for, as the board reads it
            for p in d['players']: tgs[club(p)] = max(tgs.get(club(p), 0), p.get('gp') or 0)
        need = 400 * min(d['games'], full) / 82
        for p in d['players']:
            gp, tg = p.get('gp'), tgs.get(club(p)) or d['games']      # his club's games
            B.add(p['id'], y, p['n'], p.get('ph'), tm=p['tm'], pos=p.get('grp') or p['pos'], q=(p.get('toi') or 0) >= (400 * tg / 82 if d.get('tg') else need),
                  war=p.get('war'), pwar=p.get('pwar'), w84=(p['war'] * 84 / tg if gp and gp >= 10 and p.get('war') is not None else None), gar=p.get('gar'),
                  hpm=p.get('hpm'), o=p.get('o') if p.get('grp') != 'G' else None, d=p.get('d') if p.get('grp') != 'G' else None,
                  pts=p.get('pts'), gl=p.get('g'), gsax=p.get('gsax'), age=p.get('ax') or p.get('age'), gp=gp, toi=p.get('toi'))
    return pack('nhl', B, M, S, cur, {'war': 'pwar'}, {'career': ['war', 'pwar'], 'scatter': ['age', 'war']},
                'qualified: 400 minutes per 82 team games', [['pos', 'pos'], ['tm', 'team']], asof)


# ---------- soccer (big five) ----------
def soccer():
    # season value first (ARKSVAR, ARKSV: the descriptive pick), then GAR and the projection (Dec 17 2026)
    M = [m('svar', 'ARKSVAR', 'season value above replacement', 1, 'gar'), m('sv', 'ARKSV', 'season value a 90', 2, 'r90'),
         m('gar', 'GAR', 'goals above replacement', 1, 'gar'), m('gar90', 'GAR/90', 'GAR a 90 minutes', 2, 'r90'),
         m('pg90', 'p/90', "next season's ARKSV a 90", 2, 'r90', 1),
         m('nx90', 'npxG+xA /90', 'non-penalty xG + xA a 90', 2, 'x90'), m('gl', 'G', 'goals', 0, 'gl'), m('xg', 'xG', 'expected goals', 1, 'gl'),
         m('a', 'A', 'assists', 0, 'gl'), m('xa', 'xA', 'expected assists', 1, 'gl'), m('mv', 'TM', 'Transfermarkt value, EUR m', 1, 'mv'),
         m('xmv', 'xMV', 'expected market value, EUR m', 1, 'mv', 1), m('age', 'Age', 'age', 1), m('mp', 'MP', 'matches', 0), m('min', 'Min', 'minutes', 0)]
    B, S, asof, cur = Book(), {}, '', 0
    LG = {'eng.1': 'ENG', 'esp.1': 'ESP', 'ger.1': 'GER', 'ita.1': 'ITA', 'fra.1': 'FRA'}
    for f in sorted(glob.glob(os.path.join(ROOT, 'static', 'data', 'soccer-war', '[12]*.json'))):
        d = json.load(open(f)); y = d['season']; S[y] = d['label']; cur = max(cur, y); asof = max(asof, d['asof'])
        need = 900 * d['games'] / 38
        for p in d['players']:
            mn = p.get('min') or 0
            if mn < 90: continue
            B.add(p['p'], y, p['n'], tm=p['team'], pos=p['pos'], lg=LG.get(p.get('lg'), p.get('lg')), q=mn >= need,
                  gar=p.get('gar'), svar=p.get('svar'), gar90=p.get('gar90') if mn >= 90 else None, pg90=p.get('pg90'), sv=p.get('sv') if mn >= 90 else None,
                  nx90=((p.get('npxg') or 0) + (p.get('xa') or 0)) / mn * 90 if mn >= 90 and p.get('npxg') is not None else None,
                  gl=p.get('g'), xg=p.get('xg'), a=p.get('a'), xa=p.get('xa'), mv=p.get('mv'), xmv=p.get('xmv'), age=p.get('age'), mp=p.get('mp'), min=p.get('min'))
    return pack('soccer', B, M, S, cur, {'sv': 'pg90', 'gar90': 'pg90', 'mv': 'xmv', 'gl': 'xg', 'a': 'xa'}, {'career': ['sv', 'pg90'], 'scatter': ['age', 'sv']},
                'qualified: 900 minutes per 38 team matches', [['pos', 'pos'], ['lg', 'league'], ['tm', 'club']], asof)


# ---------- NFL ----------
def nfl():
    M = [m('war', 'WAR', 'wins above replacement, no special teams', 2, 'war'), m('xv', 'ARKV', 'WAR on the stat-line parts that track winning', 2, 'war'),
         m('av', 'AV', 'approximate value', 1), m('sv', 'ARKSV', 'season value, points over replacement a game', 2),
         m('svp', 'SV Pts', 'season value, points over replacement, total', 0), m('xv60', 'ARKV/60', 'ARKV over an average regular a 60 snaps', 2, 'xp'), m('xp', 'rXP/60', 'points over an average regular a 60 snaps', 2, 'xp'),
         m('pxp', 'pXP/60', 'projected points over an average regular a 60 snaps', 2, 'xp', 1), m('age', 'Age', 'age', 1), m('g', 'G', 'games', 0), m('sn', 'Snaps', 'snaps', 0)]
    B, S = Book(), {}
    src = L('scripts', 'data', 'alltime_src.json.gz')
    for r in src['nflpk']:
        B.add(r['id'], r['y'], r['n'], tm=r['tm'], pos=r['pos'], war=r['v'], av=r['raw'], q=1); S[r['y']] = str(r['y'])
    GP = {'DB': 'DB', 'DL': 'DL'}
    for r in L('scripts', 'data', 'sv_hist.json.gz')['nfl']:
        if not r.get('pfr'): continue
        row = B.add(r['pfr'], r['y'], r['n'], tm=r['t'], pos=GP.get(r['g'], r['g']), sv=r['sv'], svp=r['tot'], g=r['gp'])
        row['q'] = (r['gp'] or 0) >= 8; S[r['y']] = str(r['y'])
    d = L('static', 'data', 'nfl-war.json'); cur = d['season']; S[cur] = str(cur); byname = {}
    if not any(p.get('xv60') is not None for p in d['players']):      # a board file written before ARKV/60: the metric waits for the next board run
        M = [x for x in M if x['k'] != 'xv60']
    for p in d['players']:
        B.add(p['id'], cur, p['n'], p.get('ph'), tm=p.get('t') or p.get('tm'), pos=p['pos'], war=p.get('wav'), xv=p.get('xv'), av=p.get('av'),
              xp=p.get('xp'), xv60=p.get('xv60') if (p.get('sn') or 0) >= 100 else None, pxp=p.get('pxp'), age=p.get('ax') or p.get('age'), g=p.get('g'), sn=p.get('sn'), q=bool(p.get('q')))
        byname[(names.key(p['n']), p.get('t') or p.get('tm'))] = p['id']
    # ages in his earlier seasons, from his age today
    age = {p['id']: p['ax'] for p in d['players'] if p.get('ax')}
    for (pid, y), r in B.rows.items():
        if pid in age and y != cur: r['age'] = age[pid] - (cur - y)
    sv = L('data', 'nfl_season_value.json')
    qbs = [dict(q, pts=q.get('spts'), tot=(q['spts'] * q['gp'] if q.get('spts') is not None and q.get('gp') else None)) for q in L('data', 'nfl_qb.json').get('rows', [])]
    for r in qbs + sv.get('skill', []) + sv.get('defense', []):
        pid = byname.get((names.key(r['n']), r['t']))
        if pid and r.get('pts') is not None: B.add(pid, cur, sv=r['pts'], svp=r.get('tot'))
    return pack('nfl', B, M, S, cur, {k: v for k, v in {'xp': 'pxp', 'xv60': 'pxp'}.items() if any(x['k'] == k for x in M)}, {'career': ['war', 'sv'], 'scatter': ['age', 'war']},
                'qualified: 40% of team snaps this season; 8 games in past seasons with a games count', [['pos', 'pos'], ['tm', 'team']], d.get('last') or '')


# ---------- CFB ----------
def cfb():
    M = [m('fv', 'FV', 'future value, 20-80', 0, 'fv', 1), m('war', 'WAR', 'college wins above replacement', 2, 'war'),
         m('xv', 'ARKV', 'WAR on the stat-line parts that track winning', 2, 'war'), m('sv', 'ARKSV', 'season value, points over replacement a game', 2),
         m('svp', 'SV Pts', 'season value, points over replacement, total', 0), m('age', 'Age', 'age', 1), m('share', 'Snap%', 'share of team snaps, %', 0),
         m('xnil', 'xNIL', 'expected NIL value, $', 0, 'nil', 1), m('ynil', 'yNIL', 'NIL pay from the school budget, $', 0, 'nil')]
    B, S = Book(), {}
    d = L('static', 'data', 'cfb-all.json'); C = {k: j for j, k in enumerate(d['cols'])}
    cur = int(L('data', 'cfb_season_value.json')['season']); S[cur] = str(cur)
    ids = {}
    for r in d['rows']:
        g = lambda k: r[C[k]]
        if g('war') is None and not g('snapShare'): continue        # on a roster, has not played: nothing to chart
        e = (g('espnl') or '').rstrip('/').split('/')[-1]
        pid = e if e.isdigit() else 'n:' + names.key(g('name')) + '|' + names.team_key(g('team'))
        ids[(names.key(g('name')), names.team_key(g('team')))] = pid
        B.add(pid, cur, g('name'), tm=g('team'), pos=g('pos'), fv=g('fv'), war=g('war'), xv=g('xv'), age=g('age'),
              share=(g('snapShare') * 100 if g('snapShare') is not None else None), xnil=g('xnil'), ynil=g('ynil'), q=(g('snapShare') or 0) >= .4)
    sv = L('data', 'cfb_season_value.json')
    for r in sv.get('qbs', []) + sv.get('skill', []):
        if (str(r['id']), cur) in B.rows: B.add(r['id'], cur, sv=r.get('pts'), svp=r.get('tot'))
    hist = defaultdict(dict)       # (name key, season) -> player id, from the season value history (ESPN ids)
    for r in L('scripts', 'data', 'sv_hist.json.gz')['cfb']:
        B.add(r['id'], r['y'], r['n'], tm=r['t'], pos=r['g'], sv=r['sv'], svp=r['tot'], q=(r['gp'] or 0) >= 6); S[r['y']] = str(r['y'])
        hist[(names.key(r['n']), r['y'])][names.team_key(r['t'])] = str(r['id'])
    past = L('static', 'data', 'cfb-past.json'); pc = {k: j for j, k in enumerate(past['cols'])}
    for key, seas in past['players'].items():
        nm, tm = key.rsplit('|', 1); nk = names.key(nm)
        pid = ids.get((nk, names.team_key(tm)))
        for s in seas:
            y, t = s[pc['season']], s[pc['team']]
            p2 = pid or hist.get((nk, y), {}).get(names.team_key(t)) or 'n:' + nk + '|' + names.team_key(tm)
            row = B.add(p2, y, nm, tm=t, pos=s[pc['pos']], fv=s[pc['fv']]); row.setdefault('q', True); S[y] = str(y)
    return pack('cfb', B, M, S, cur, {}, {'career': ['fv', 'sv'], 'scatter': ['age', 'fv']},
                'qualified: 40% of team snaps this season; past seasons 6 games with a play, or a graded season', [['pos', 'pos'], ['tm', 'team']], d.get('asof') or '')


# ---------- CBB ----------
CBB_FROM, CBB_MIN = 2015, 300


def cbb():
    M = [m('xpm', 'ARKPM', 'ARK Plus-Minus, points a 100 possessions over an average player', 1, 'xpm'), m('pxpm', 'pARKPM', 'projected ARKPM', 1, 'xpm', 1),
         m('oxpm', 'O-ARKPM', 'offensive ARKPM', 1, 'xpm'), m('dxpm', 'D-ARKPM', 'defensive ARKPM', 1, 'xpm'), m('bpm', 'BPM', 'box plus-minus', 1, 'xpm'),
         m('vorx', 'VORA', 'wins over replacement on ARKPM', 2), m('fv', 'FV', 'future value, 20-80', 0, 'fv', 1), m('age', 'Age', 'age', 1), m('mp', 'Min', 'minutes', 0)]
    B, S = Book(), {}
    h = L('scripts', 'data', 'cbb_xpm_hist.json.gz'); hc = {k: j for j, k in enumerate(h['cols'])}
    who = {}
    for r in L('scripts', 'data', 'alltime_src.json.gz')['cbbS']:
        who[(str(r['id']), r['y'])] = r
    last = {}                                # name key -> [(pid, team key)] in the last two seasons on file, to tie this season's rows to them
    ymax = max(int(k.split('|')[1]) for k in h['rows'])
    for k, v in h['rows'].items():
        pid, y = k.split('|'); y = int(y); w = who.get((pid, y))
        if not w or y < CBB_FROM: continue
        mp = v[hc['e']] or 0
        if y >= ymax - 1: last.setdefault(names.key(w['n']), []).append((pid, names.team_key(w['tm']), y))
        if mp < CBB_MIN: continue
        B.add(pid, y, w['n'], tm=w['tm'], pos=w.get('pos'), xpm=v[hc['xpm']], oxpm=v[hc['oxpm']], dxpm=v[hc['dxpm']], pxpm=v[hc['px']], bpm=v[hc['bpm']],
              vorx=w.get('v'), mp=mp, q=mp >= 496)
        S[y] = '%d-%02d' % (y - 1, y % 100)
    war = L('static', 'data', 'cbb', 'war.json'); now = war['seasons'][0]; cur = now['s']; S[cur] = now['l']
    px = {(names.key(r['n']), r['tm']): r for r in L('static', 'data', 'cbb', 'pxpm.json')['seasons'][0]['rows']}
    bp = {(names.key(r['n']), r['tm']): r for r in L('static', 'data', 'cbb', 'stats.json')['seasons'][0]['rows']}
    held = {pid for pid, _ in B.rows}
    for r in now['rows']:
        nk = names.key(r['n']); c = last.get(nk) or []
        same = [x for x in c if x[1] == names.team_key(r['tm'])]
        pids = {x[0] for x in (same or c)}
        pid = pids.pop() if len(pids) == 1 else 'n:' + nk + '|' + names.team_key(r['tm'])
        if (r.get('mp') or 0) < 40 and pid not in held: continue
        p = px.get((nk, r['tm'])) or {}; b = bp.get((nk, r['tm'])) or {}
        B.add(pid, cur, r['n'], r.get('ph'), tm=r['tm'], pos=r.get('pos'), xpm=r.get('xpm'), oxpm=r.get('oxpm'), dxpm=r.get('dxpm'), pxpm=p.get('pxpm'),
              bpm=b.get('bpm'), vorx=r.get('war'), fv=r.get('fv'), age=r.get('age'), mp=r.get('mp'), q=(r.get('mp') or 0) >= (now.get('qual') or 0))
    return pack('cbb', B, M, S, cur, {'xpm': 'pxpm'}, {'career': ['xpm', 'pxpm'], 'scatter': ['mp', 'xpm']},
                'qualified: 40% of team minutes this season, 496 minutes in past seasons; past seasons list 300 minutes and up',
                [['pos', 'pos'], ['tm', 'team']], war.get('asof') or '')


# ---------- tennis ----------
def tennis():
    M = [m('sv', 'ARKSV', 'season value, wins over a replacement player', 1), m('pk', 'Peak Elo', 'best Elo of the year', 0, 'elo'),
         m('elo', 'Elo', 'Elo today', 0, 'elo', 1), m('ark', 'ARK', 'chance to beat an average tour player', 3, 'ark', 1),
         m('pa', 'PA', 'points won a 100 points over the average top-100 player against the same opponents', 2, 'pa'),
         m('rpa', 'rPA', 'PA over the last 52 weeks', 2, 'pa'),
         m('hold', 'Hold%', 'service games held', 1, 'pct'), m('brk', 'Break%', 'return games won', 1, 'pct'), m('spw', 'SPW%', 'service points won', 1, 'pct'),
         m('rpw', 'RPW%', 'return points won', 1, 'pct'), m('age', 'Age', 'age', 1), m('rank', 'Rank', 'official ranking', 0, 'rank', 0, 1)]
    B, S = Book(), {}
    src = L('scripts', 'data', 'alltime_src.json.gz'); R = L('scripts', 'data', 'tennis_ratings.json.gz')['players']
    T = L('data', 'tennis.json'); cur = int(T['asof'][:4])

    def birth(pid):
        b = (R.get(pid) or {}).get('dob')
        return dt.date(b // 10000, max(1, b // 100 % 100), max(1, b % 100)) if b else None
    for tour, pre in (('atp', 'a'), ('wta', 'w')):
        for p in T['tours'][tour]['players']:       # this year reads the board first, so its ARKSV is the board's
            B.add(p['id'], cur, p['n'], tm=(p.get('nat') or '').upper(), pos=tour.upper(), elo=p.get('elo'), ark=p.get('ark'), hold=p.get('hold'), brk=p.get('brk'),
                  spw=p.get('spw'), rpw=p.get('rpw'), rank=p.get('rank'), sv=p.get('sv'), age=p.get('age'), pa=p.get('ppa'), rpa=p.get('rpa'), q=True)
            S[cur] = str(cur)
        for r in src[tour]:
            pid = pre + str(r['id']); b = birth(pid)
            B.add(pid, r['y'], r['n'], tm='', pos=tour.upper(), sv=r.get('sv'), pk=r.get('raw'),
                  age=((dt.date(r['y'], 7, 1) - b).days / 365.25 if b else None), q=r.get('raw') is not None)
            S[r['y']] = str(r['y'])
    return pack('tennis', B, M, S, cur, {}, {'career': ['sv', 'pk'], 'scatter': ['age', 'elo']},
                'qualified: on the ARK board this year; past years a year-end Elo', [['pos', 'tour']], T['asof'][:10])


# ---------- CS2 ----------
def cs2():
    import numpy as np
    import cs2_players as cp
    from cs2_data import nation
    M = [m('rwa', 'ARKRWA', 'round win added at the end of the year, against an average Tier-1 player', 2, 'rwa', 1),
         m('srwa', 'ARKRWA (year)', 'the year alone: no decay, no shrink', 2, 'rwa'), m('kpr', 'KPR', 'kills a round', 3, 'kpr'), m('dpr', 'DPR', 'deaths a round', 3, 'kpr', 0, 1),
         m('adr', 'ADR', 'damage a round', 1), m('kast', 'KAST', 'rounds with a kill, assist, survival or trade, %', 1), m('age', 'Age', 'age', 1),
         m('maps', 'Maps', 'maps', 0), m('rounds', 'Rounds', 'rounds', 0)]
    board = L('data', 'cs2_players.json'); fitj = json.loads(cp.FIT.read_text()); p = fitj['params']
    Mx = cp.Maps(); beta = np.array([fitj['beta'][k] for k in cp.STATS])
    c = cp.contributions(Mx, beta, np.array(fitj['mline']), p.get('pm', 0.0)); a = p['a']
    today = dt.date.today(); Tn = today.toordinal() + 1
    th_now, _ = cp.ratings(Mx, c, Tn, p)
    live = {r['id']: r for r in board['board'] + board.get('prospects', [])}
    ix = {int(pid): i for i, pid in enumerate(Mx.pids)}
    # the board's zero: the board writes rwa = a / 2 x (rating - Tier-1 mean), so the mean is read back from its own rows
    offs = [th_now[ix[r['id']]] - r['rwa'] * 2 / a for r in board['board'] if r['id'] in ix]
    mu1 = float(np.median(offs))
    pdir = cp.load_pdir(); bo3 = cp.cs2_bo3.Bo3(); tname = {}
    for r in sorted(bo3.mt.values(), key=lambda r: r[1]):
        tname[r[2]], tname[r[3]] = r[4], r[5]
    nat = {t for t, n in tname.items() if nation(n)}   # a national squad is no club
    B, S = Book(), {}
    y0 = dt.date.fromordinal(int(Mx.gd.min())).year
    # a new year joins the charts once 20 players have its 1,000 rounds (until Jan 2 2027 it joined on January 1, the
    # check under it found nobody qualified, and the file was not written for the rest of the month)
    first = dt.date(today.year, 1, 1).toordinal()
    cur = today.year - (int((np.bincount(Mx.p, Mx.R * (Mx.d >= first), len(Mx.pids)) >= 1000).sum()) < 20)
    for y in range(y0, cur + 1):
        T0, T1 = dt.date(y, 1, 1).toordinal(), min(dt.date(y + 1, 1, 1).toordinal(), Tn)
        th = th_now if y == today.year else cp.ratings(Mx, c, T1, p)[0]
        sm, rr = cp.window_stats(Mx, c, th, T0, T1, p)
        lift = p.get('ssg', 0.0) * cp.sa_share(Mx, T1) if p.get('ssg') else 0.0
        sm = sm + lift
        inw = (Mx.d >= T0) & (Mx.d < T1); w = Mx.R * inw
        agg = {k: np.bincount(Mx.p, w * Mx.X[:, j], len(Mx.pids)) / np.maximum(rr, 1) for j, k in enumerate(cp.STATS)}
        maps = np.bincount(Mx.p, inw, len(Mx.pids)); age = cp.ages(Mx, pdir, T1)
        lastrow = {}
        for i in np.argsort(Mx.d, kind='stable'):
            if inw[i] and (int(Mx.team[i]) not in nat or Mx.p[i] not in lastrow): lastrow[Mx.p[i]] = i
        S[y] = str(y)
        for i in np.where(rr >= 300)[0]:
            pid = int(Mx.pids[i]); lv = live.get(pid) if y == today.year else None
            if y == today.year and not lv and rr[i] < 1000: continue
            d = pdir.get(str(pid)) or [None] * 6
            tm = (lv or {}).get('tm') or tname.get(int(Mx.team[lastrow[i]])) or ''
            B.add(pid, y, Mx.nick.get(pid) or d[1], tm=tm, pos='', q=bool(rr[i] >= 1000),
                  rwa=lv['rwa'] if lv else float(a / 2 * (th[i] - mu1)), srwa=float(a / 2 * (sm[i] - mu1)),
                  kpr=float(agg['k'][i]), dpr=float(agg['d'][i]), adr=float(agg['adr'][i] * 100), kast=float(agg['kast'][i] * 100),
                  age=float(age[i]) if 14 <= age[i] <= 45 else None, maps=int(maps[i]), rounds=int(rr[i]))
    return pack('cs2', B, M, S, cur, {'srwa': 'rwa'}, {'career': ['srwa', 'rwa'], 'scatter': ['age', 'rwa']},
                'qualified: 1,000 rounds in the year; listed from 300', [['tm', 'team']], board['asof'][:10])


BUILD = {'nba': nba, 'nhl': nhl, 'nfl': nfl, 'soccer': soccer, 'cfb': cfb, 'cbb': cbb, 'tennis': tennis, 'cs2': cs2}


def check(d):
    """what the page relies on: every default and pair is a real metric, rows are the declared width, the current
    season has qualified rows, and the default career pair has a player with both lines over two seasons"""
    keys = [x['k'] for x in d['m']]; n = len(d['cols'])
    assert len(set(keys)) == len(keys) and d['cols'][-len(keys):] == keys
    for a, b in list(d['pair'].items()) + [d['def']['career'], d['def']['scatter']]:
        assert a in keys and b in keys, (d['sport'], a, b)
    assert all(len(r) == n for r in d['rows']) and all(0 <= r[0] < len(d['p']) for r in d['rows'])
    assert all(p[0] for p in d['p']), (d['sport'], 'a player with no name')
    curq = [r for r in d['rows'] if r[1] == d['cur'] and r[2]]
    assert len(curq) >= 20, (d['sport'], 'qualified rows this season', len(curq))
    xi, yi = (d['cols'].index(k) for k in d['def']['scatter'])
    assert sum(1 for r in curq if r[xi] is not None and r[yi] is not None) >= 20, (d['sport'], 'default scatter is empty')
    ci = d['cols'].index(d['def']['career'][0]); seen = defaultdict(int)
    for r in d['rows']:
        if r[ci] is not None: seen[r[0]] += 1
    assert max(seen.values()) >= 2, (d['sport'], 'no career to chart')
    assert [s[0] for s in d['seasons']] == sorted({r[1] for r in d['rows']}), (d['sport'], 'seasons')


def test():
    """the build gate (scripts/check_build.py): every file on disk still holds what the page relies on"""
    errs = []
    for f in sorted(glob.glob(os.path.join(OUT, '*.json'))):
        try: check(json.load(open(f)))
        except AssertionError as e: errs.append('%s: %s' % (os.path.basename(f), e))
    return errs


def _test():
    b = Book(); b.add('a', 2025, 'A One', tm='X', pos='G', v=1.0, q=True); b.add('a', 2026, v=2.04, w=None, tm='X', pos='G')
    b.add('a', 2026, v=9, w=3)                     # a later source fills an empty cell and never overwrites
    d = pack('t', b, [m('v', 'V', 'v', 1), m('w', 'W', 'w', 0)], {2025: '2025', 2026: '2026'}, 2026, {'v': 'w'}, {'career': ['v', 'w'], 'scatter': ['v', 'w']}, '', [['pos', 'pos']], '')
    assert d['rows'] == [[0, 2025, 1, 0, 0, 1, None], [0, 2026, 0, 0, 0, 2.04, 3]] and d['dict'] == {'tm': ['X'], 'pos': ['G']}, d['rows']
    assert num(float('nan')) is None and num('x') is None and num(True) is None and num(2.0) == 2
    n = 0
    for f in sorted(glob.glob(os.path.join(OUT, '*.json'))):
        check(json.load(open(f))); n += 1
    print('charts_build ok (%d files checked)' % n)


def main(argv):
    if '--test' in argv: return _test()
    os.makedirs(OUT, exist_ok=True)
    today = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d')
    for sp in [a for a in argv if a in BUILD] or SPORTS:
        f = os.path.join(OUT, sp + '.json')
        if '--stale' in argv:          # the workflows: one build a sport a day (the files are large and mostly history)
            try:
                if json.load(open(f)).get('built') == today: continue
            except (OSError, ValueError):
                pass
        try:
            d = BUILD[sp](); check(d)
        except ImportError as e:       # CS2 reads the rating code, which needs numpy: the file on disk stays
            print('charts: %s skipped (%s)' % (sp, e)); continue
        d['built'] = today
        json.dump(d, open(f, 'w'), separators=(',', ':'), ensure_ascii=False)
        print('charts: %-6s %5d players %6d rows %2d seasons %5.0f KB' % (sp, len(d['p']), len(d['rows']), len(d['seasons']), os.path.getsize(f) / 1024))


if __name__ == '__main__':
    main(sys.argv[1:])
