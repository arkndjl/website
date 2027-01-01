# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""College OVR (CFB): the 0-99 grade of the college production we expect from a player next season (Noah, Jan 1 2027). FV
stays the 20-80 grade of NFL value; OVR is the college counterpart of the pro OVR (scripts/ovr.py), read on its shared scale.

Rate = next season's college WAR rate at a full share, CWAR_V + SAV_W x z (points a game over a replacement starter), from
the fit in data/cfb_ovr_fit.json (scripts/research/college_ovr_jan01/cfb.py --ship, prereg.md there):
  graded   z* = sum(w e z) / (sum(w e) + K) over PFN seasons n, n-1, n-2 (w 1 / .7 / .5, e = games / team games), then
           b0 + b1 z* + b2 (years in college - 2.5) + b3 x HS index x K / (sum(w e) + K), by position group
  no grade (backups, redshirts, newcomers): the position group's first-season line on HS index and years
Held out on 2019-24 pairs: next-season rate squared error 1.238 to 1.002 (t -8.02, 6 of 6), team SRS t -6.18; players with
no graded season 1.192 to 1.019 (t -5.16, 6 of 6).
Scale: fully positional like NFL OVR (Noah, Jan 1 2027: the rate's z within his position; a half blend until then), 80 at rank 4 x FBS teams, 86 at
rank .8 x teams, soft cap above 90, among players with a graded season at .4+ of games; everyone else is graded on the
same line. FBS only (PFN FCS lines start in 2026); K and P get none. FV is never an input.
    python3 scripts/cfb_ovr.py [--cache] [--test]     -> static/data/ovr/cfb.json (board column, player cards)"""
import gzip
import json
import os
import sys
import urllib.request
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import names  # noqa: E402
from ovr import grade, gi, PER_TEAM, ASTAR  # noqa: E402

FIT = os.path.join(ROOT, 'data', 'cfb_ovr_fit.json')
BOARD = os.path.join(ROOT, 'static', 'data', 'cfb-all.json')
PACK = os.path.join(ROOT, 'scripts', 'data', 'arkstars_hist_cfb.json.gz')
OUT = os.path.join(ROOT, 'static', 'data', 'ovr', 'cfb.json')
CACHE = os.path.join(ROOT, 'scripts', '.cache', 'av')
PFN = {'QB': 'quarterback', 'RB': 'running-back', 'WR': 'wide-receiver', 'TE': 'tight-end', 'OL': 'offensive-line', 'EDGE': 'edge',
       'DL': 'defensive-tackle', 'LB': 'linebacker', 'CB': 'cornerback', 'S': 'safety'}
STARTERS = {'QB': 1, 'RB': 1, 'WR': 3, 'TE': 1, 'OL': 5, 'EDGE': 2, 'DL': 2, 'LB': 2, 'CB': 3, 'S': 2}
PACK_POS = {'QB': {'QB'}, 'RB': {'RB', 'APB', 'ATH'}, 'WR': {'WR', 'ATH'}, 'TE': {'TE'}, 'OL': {'OT', 'IOL', 'OG', 'OC', 'OL'},
            'EDGE': {'EDGE', 'DE', 'OLB', 'WDE', 'SDE'}, 'DL': {'DL', 'DT', 'DE', 'SDE'}, 'LB': {'LB', 'ILB', 'OLB'},
            'CB': {'CB', 'DB', 'ATH'}, 'S': {'S', 'DB', 'ATH'}}
W_POS, W_OL = 1.0, 1.0      # fully positional like NFL OVR (Noah, Jan 1 2027; ovr.py NFL_W)
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36'


def pfn(g, cache=False):
    """PFN impact rows for one position, every season PFN shows (the same page fetch_cfb.mjs and export.mjs read)"""
    f = os.path.join(CACHE, f'pfn_{g}.json')
    if cache and os.path.exists(f): return json.load(open(f))
    import re
    req = urllib.request.Request(f'https://www.profootballnetwork.com/cfb-hq/impact-rankings/{PFN[g]}', headers={'user-agent': UA})
    html = urllib.request.urlopen(req, timeout=60).read().decode('utf-8')
    chunks = [json.loads(m) for m in re.findall(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)', html)]
    s = next(c for c in chunks if '"packed":' in c)
    i = s.index('"packed":') + 9
    pk = json.JSONDecoder().raw_decode(s, i)[0]
    rows = [dict(zip(pk['cols'], r)) for r in pk['rows']]
    os.makedirs(CACHE, exist_ok=True); json.dump(rows, open(f, 'w'))
    return rows


def seasons(rows_by_pos):
    """R[y][pid] = {z, e, team, name, pos}: z on the starter pool (top STARTERS x FBS teams by score), e = games / team games
    (team games = the most games any of the team's graded players played, which matches ESPN's count on every 2019-25 team)"""
    fbs = [(g, r) for g, rows in rows_by_pos.items() for r in rows if r.get('division') == 'FBS' and r.get('score') is not None]
    tg, teams = defaultdict(int), defaultdict(set)
    for g, r in fbs:
        tg[(r['season'], r['team'])] = max(tg[(r['season'], r['team'])], int(r.get('gp') or 0)); teams[r['season']].add(r['team'])
    R = defaultdict(dict)
    for y in teams:
        for g in STARTERS:
            L = [r for gg, r in fbs if gg == g and r['season'] == y]
            if not L: continue
            pool = sorted((r['score'] for r in L), reverse=True)[:STARTERS[g] * len(teams[y])]
            m = sum(pool) / len(pool); s = (sum((x - m) ** 2 for x in pool) / len(pool)) ** .5 or 1.0
            for r in L:
                pid = f"{r['id']}|{g}"; e = min(1.0, int(r.get('gp') or 0) / max(1, tg[(y, r['team'])]))
                if pid in R[y] and R[y][pid]['e'] >= e: continue
                R[y][pid] = dict(z=(r['score'] - m) / s, e=e, team=r['team'], name=r.get('name') or r.get('player'), pos=g)
    return R, {y: len(t) for y, t in teams.items()}


def hs_index():
    P = json.load(gzip.open(PACK)); C = P['cols']
    iN, iP, iT, iL, iI = (C.index(k) for k in ('name', 'pos', 'tid', 'later', 'ind'))
    prog = {}
    for cl, m in P['prog'].items():
        for tid, v in m.items(): prog[str(tid)] = v[2]
    H = defaultdict(list)
    for cl, rows in P['classes'].items():
        for x in rows:
            if x[iI] is None: continue
            tids = {str(x[iT])} | {str(t[0] if isinstance(t, list) and t else t) for t in (x[iL] or []) if not isinstance(t, dict)}
            H[names.key(x[iN])].append(dict(cl=int(cl), ind=float(x[iI]), schools={prog[t] for t in tids if t in prog}, pos=str(x[iP] or '').split('-')[0]))
    return H


def join_hs(H, name, teams, pos, first):
    """(class, index) or None: name key + a school he played for, else a unique name in the six classes before his first season"""
    c = [h for h in H.get(names.key(name), []) if h['cl'] <= first]
    m = [h for h in c if any(names.same_team(s, t) for s in h['schools'] for t in teams)]
    if len(m) != 1 and not m:
        m = [h for h in c if first - 6 < h['cl'] <= first and (h['pos'] in PACK_POS[pos] or not h['pos'])]
    return (m[0]['cl'], m[0]['ind']) if len(m) == 1 else None


def predict(F, g, S, Z, yrs, ind):
    """next season's z from the shipped fit"""
    K = F['K']
    if S > 0:
        b = F['coef'].get(F['grp'][g], F['coef']['_']); zs = Z / (S + K)
        return b[0] + b[1] * zs + b[2] * (0.0 if yrs is None else min(5, yrs) - 2.5) + b[3] * (0.0 if ind is None else ind * K / (S + K))
    b = F['low'][F['grp'][g]]
    return b[0] + b[1] * (0.0 if ind is None else ind) + b[2] * (0.0 if yrs is None else min(5, yrs) - 2.5) + b[3] * (1.0 if ind is None else 0.0)


def build(cache=False):
    F = json.load(open(FIT))
    rows_by_pos = {g: pfn(g, cache) for g in PFN}
    R, nT = seasons(rows_by_pos)
    n = max(R); T = nT[n]
    H = hs_index()
    bd = json.load(open(BOARD)); cols = bd['cols']
    board = [dict(zip(cols, r)) for r in bd['rows']]
    # PFN id of each board player: this season's FBS row by name and school, else an earlier row by name and position
    cur = defaultdict(list)
    for pid, r in R[n].items(): cur[names.key(r['name'])].append((pid, r))
    past = defaultdict(set)
    for y in (n - 1, n - 2):
        for pid, r in R.get(y, {}).items(): past[(names.key(r['name']), r['pos'])].add(pid)
    out = []
    for b in board:
        g = {'DT': 'DL'}.get(b.get('pos'), b.get('pos'))
        if b.get('div') != 'FBS' or g not in STARTERS: continue
        k = names.key(b['name'])
        hit = [pid for pid, r in cur.get(k, []) if r['pos'] == g and names.same_team(r['team'], b['team'])]
        if not hit: hit = [pid for pid, r in cur.get(k, []) if names.same_team(r['team'], b['team'])]
        if not hit and len(past.get((k, g), ())) == 1: hit = list(past[(k, g)])
        pid = hit[0] if len(hit) == 1 else None
        S = Z = 0.0; seen = []
        if pid:
            for j, w in enumerate(F['W']):
                r = R.get(n - j, {}).get(pid)
                if r: S += w * r['e']; Z += w * r['e'] * r['z']; seen.append((n - j, r['team']))
        first = min([y for y, _ in seen] or [n])
        h = join_hs(H, b['name'], {t for _, t in seen} | {b['team']}, g, first)
        yrs = (n - h[0] + 1) if h else None
        ind = (h[1] - F['indMean'][g]) if h else None
        zh = predict(F, g, S, Z, yrs, ind)
        cr = R[n].get(pid) if pid else None
        out.append(dict(n=b['name'], tm=b['team'], pos=g, v=F['CWAR_V'][g] + F['SAV_W'][g] * zh, q=bool(cr and cr['e'] >= .4), low=S <= 0))
    # the shared scale: the z within position, anchors on the players graded this season at .4+ of games
    q = [o for o in out if o['q']]
    m0 = sum(o['v'] for o in q) / len(q); s0 = (sum((o['v'] - m0) ** 2 for o in q) / len(q)) ** .5 or 1.0
    PS = {}
    for g in STARTERS:
        v = [o['v'] for o in q if o['pos'] == g]
        if len(v) >= 20: m = sum(v) / len(v); PS[g] = (m, (sum((x - m) ** 2 for x in v) / len(v)) ** .5 or 1.0)
    def xb(o):
        zp = (o['v'] - m0) / s0
        if o['pos'] in PS:
            w = W_OL if o['pos'] == 'OL' else W_POS; zp = (1 - w) * zp + w * (o['v'] - PS[o['pos']][0]) / PS[o['pos']][1]
        return m0 + s0 * zp
    vb = sorted((xb(o) for o in q), reverse=True)
    K = {'r': None, 's': vb[PER_TEAM * T - 1], 'a': vb[round(ASTAR * T) - 1], 't': sum(vb[:3]) / 3}
    for o in out: o['ovr'] = gi(xb(o), K); o['ou'] = grade(xb(o), K)
    out.sort(key=lambda o: (-o['ovr'], -o['ou']))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump({'label': f'{n + 1} (next season)', 'season': n, 'teams': T, 'unit': 'college WAR rate, points a game over replacement at a full share',
               'K': {k: None if v is None else round(v, 3) for k, v in K.items()},
               'p': [[o['n'], o['tm'], o['ovr'], round(o['v'], 2), 1 if o['low'] else 0] for o in out]},
              open(OUT, 'w'), separators=(',', ':'), ensure_ascii=False)
    print('cfb ovr', len(out), 'graded this season', len(q), 'teams', T, 'no PFN season', sum(o['low'] for o in out))
    print([(o['n'], o['pos'], o['ovr']) for o in out[:15]])
    return out


def _test():
    F = json.load(open(FIT))
    assert F['K'] > 0 and set(F['coef']) >= {'QB', 'skill', 'front', 'back', '_'} and set(F['low']) == {'QB', 'skill', 'front', 'back'}
    hi = predict(F, 'QB', 1.7, 1.7 * 1.5, 3, 0.0); lo = predict(F, 'QB', 1.7, -1.7, 3, 0.0)
    assert hi > lo and predict(F, 'WR', 0, 0, 1, 5.0) > predict(F, 'WR', 0, 0, 1, -5.0)
    d = json.load(open(OUT)) if os.path.exists(OUT) else None
    if d:
        assert len(d['p']) > 5000 and all(20 <= p[2] <= 99 for p in d['p'])
        k = sorted(p[2] for p in d['p'])[::-1]
        assert k[PER_TEAM * d['teams'] - 1] <= 82, 'the shared rank should sit near 80'
    print('cfb_ovr: tests pass')


if __name__ == '__main__':
    if '--test' in sys.argv: _test()
    else: build('--cache' in sys.argv)
