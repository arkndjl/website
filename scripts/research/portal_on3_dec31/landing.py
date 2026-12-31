#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""On3's portal data as landing terms (prereg.md first). Needs scripts/.cache/transfer/rows.json
(scripts/cfb_transfer_fit.py) and scripts/.cache/on3_portal/cfb-2025.jsonl, cfb-2026.jsonl
(scripts/cfb_on3_portal.mjs 2025 2026). Writes results.json beside this file.
    python3 scripts/research/portal_on3_dec31/landing.py
"""
import datetime as dt
import json
import math
import os
import sys
from collections import Counter, defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cfb_landing_fit as LF   # noqa: E402
import cfb_transfer_fit as T   # noqa: E402
import names as NM             # noqa: E402

ON3 = os.path.join(ROOT, 'scripts', '.cache', 'on3_portal')
SLUGS = json.load(open(os.path.join(ROOT, 'data', 'school_slugs.json')))['cfb']
BAR = json.load(open(os.path.join(ROOT, 'data', 'gate_bar_research.json')))['bar']['t']
CYCLE = {2024: 2025, 2025: 2026}   # landing model season -> On3 cycle
CAND = ['hsOffer', 'hsVisit', 'hsVisitAny', 'pick']


def head_coaches():
    """the landing fit's head coaches 2023-26 without cfb_coach_va's 2005-25 game pull: the same Wikipedia infoboxes
    (its wiki_hc and cache) for 2023-25 FBS seasons, and this season's start file"""
    import cfb_coach_va as V
    out = {}
    titles = {}
    for s in (2023, 2024, 2025):
        for t in V.fbs_teams(s):
            m = V.team_meta(s, t)
            full = V.WIKI_NAME.get(t) or m.get('full')
            if full: titles[(s, t)] = f'{s} {full} football team'
    hc = V.wiki_hc(sorted(set(titles.values())))
    for k, v in titles.items():
        if hc.get(v): out[k] = [V.norm(n) for n in hc[v]]
    hs = json.load(open(os.path.join(ROOT, 'scripts', 'data', 'cfb_hc_start.json')))
    for t, v in hs['coaches'].items(): out[(int(hs['season']), t)] = [V.norm(n) for n in v]
    print('head coaches', len(out))
    return out


def finances(names):
    """donor money z by school as the shipped fit stored it (USA Today's finance pages answer 403 from here)"""
    sch = json.load(open(os.path.join(ROOT, 'data', 'cfb_transfer_fit.json')))['landing']['schools']
    return {j: v[2] for j, v in sch.items() if v[2] is not None}


def on3_rows(rows):
    """{(season, from tid): [On3 rows]} with each school slug turned into an ESPN team id"""
    tid = {}
    for r in rows: tid.setdefault((r['season'], T.norm(r['team'])), r['tid'])
    names = {}
    for (s, n), t in tid.items(): names.setdefault(n, t)
    sid = lambda slug: names.get(T.norm(SLUGS.get(slug, ''))) if slug else None
    out, miss = defaultdict(list), Counter()
    for s, cyc in CYCLE.items():
        f = os.path.join(ON3, f'cfb-{cyc}.jsonl')
        for line in open(f):
            o = json.loads(line)
            fr = sid(o['from'])
            if fr is None: miss['from'] += 1; continue
            o['_from'], o['_to'] = fr, sid(o['to'])
            o['_hs'] = {sid(x[0]): x for x in o['hs'] if sid(x[0])}
            o['_vis'] = Counter(sid(v[0]) for v in o['hsVisits'] if v[1] == 'Official' and sid(v[0]))
            o['_visAny'] = Counter(sid(v[0]) for v in o['hsVisits'] if sid(v[0]))
            o['_picks'] = [(p[0], sid(p[1]), p[2]) for p in o['picks'] if p[0]]
            out[(s, fr)].append(o)
    print('On3 rows by school', sum(map(len, out.values())), 'unplaced', dict(miss))
    return out


def join(m, O):
    """his On3 row: same school he left, the shared name matcher"""
    best, bs = None, 1
    for o in O.get((m['season'], m['tid']), []):
        k = NM.strength(m['name'], o['name'])
        if k > bs: best, bs = o, k
    return best


def pick_share(o, j):
    """share of experts whose latest pick, dated at least a day before his commitment, names school j"""
    if not o or not o.get('sdate') or not o['_picks']: return 0.0
    cut = (dt.date.fromisoformat(o['sdate']) - dt.timedelta(days=1)).isoformat()
    last = {}
    for d, sch, ex in sorted(o['_picks']):
        if d <= cut and d >= (o.get('entered') or '0000'): last[ex] = sch
    if not last: return 0.0
    return sum(v == j for v in last.values()) / len(last)


def clogit(Xs, lam=LF.LAM, iters=100):
    """LF.clogit with step halving: a term near separation (an expert pick names the school he took 94% of the time)
    sends plain Newton past the optimum, and it stopped at a wrong sign"""
    k = Xs[0].shape[1]; b = np.zeros(k)

    def obj(b):
        v = -0.5 * lam * b @ b
        for X in Xs:
            u = X @ b; mx = u.max(); v += u[0] - mx - math.log(np.exp(u - mx).sum())
        return v
    f = obj(b)
    for _ in range(iters):
        g = -lam * b; H = -lam * np.eye(k)
        for X in Xs:
            u = X @ b; u -= u.max(); p = np.exp(u); p /= p.sum()
            xb = p @ X
            g += X[0] - xb
            H -= (X * p[:, None]).T @ X - np.outer(xb, xb)
        step = np.linalg.solve(H, g); t = 1.0
        while t > 1e-4:
            nb = b - t * step; nf = obj(nb)
            if nf >= f - 1e-12: break
            t /= 2
        b, f = nb, nf
        if np.abs(t * step).max() < 1e-7: break
    return b, np.sqrt(np.diag(np.linalg.inv(-H)))


def cand_cols(m, j, o):
    if not o: return [0.0, 0.0, 0.0, 0.0]
    return [float(j in o['_hs']), float(o['_vis'].get(j, 0) > 0), float(o['_visAny'].get(j, 0) > 0), pick_share(o, j)]


def main():
    LF.head_coaches = head_coaches; LF.finances = finances
    rows = json.load(open(LF.ROWS)); loc = json.load(open(LF.LOC))
    S = LF.schools(rows)
    C = LF.contexts(rows, S)
    O = on3_rows(rows)
    movers = [r for r in rows if r['y'] == 'transfer' and r['home'] and r['to'] and not r['abroad']]
    shipped = json.load(open(os.path.join(ROOT, 'data', 'cfb_transfer_fit.json')))['landing']['names']
    allnames = LF.NAMES + LF.EXTRA + CAND
    base = [allnames.index(n) for n in shipped]
    fi = allnames.index('follow')
    D, cover = {}, Counter()
    for s in CYCLE:
        Xs = []
        for m in (x for x in movers if x['season'] == s):
            cand = [j for j in S[s] if j != m['tid'] and j in loc]
            if m['to'] not in cand: continue
            cand.remove(m['to']); cand.insert(0, m['to'])
            tf = S[s].get(m['tid'], {}).get('tal', 0.0)
            o = join(m, O)
            cover['movers'] += 1; cover['joined'] += o is not None
            if o:
                cover['to agrees'] += o['_to'] == m['to']
                cover['offer list'] += bool(o['_hs'])
                cover['offered by his school'] += m['to'] in o['_hs']
                cover['pick before the day'] += pick_share(o, m['to']) > 0 or any(pick_share(o, j) > 0 for j in o['_hs'])
            Xs.append(np.array([LF.feats(m, j, S[s][j], loc, tf, C[s]) + cand_cols(m, j, o) for j in cand], float))
        D[s] = Xs
        print(s, 'movers', len(Xs))
    lg = lambda Xs: [X for X in Xs if X[0, fi] == 0]
    h_of = lambda Xs: float(np.mean([X[0, fi] > 0 for X in Xs if X[:, fi].max() > 0]))
    folds = [('2024->2025', D[2024], D[2025]), ('2025->2024', D[2025], D[2024])]
    res = {'bar': BAR, 'cover': dict(cover), 'terms': {}}
    for n in CAND:
        cols = base + [allnames.index(n)]
        out = []
        for f, A, B in folds:
            hh = h_of(A)
            b0, _ = clogit([X[:, base] for X in lg(A)]); b1, se1 = clogit([X[:, cols] for X in lg(A)])
            d = LF.mixture_ll(B, b1, cols, fi, hh) - LF.mixture_ll(B, b0, base, fi, hh)
            e0, e1 = LF.evaluate([X[:, base] for X in B], b0), LF.evaluate([X[:, cols] for X in B], b1)
            out.append({'fold': f, 'll': round(float(d.mean()), 4), 't': round(float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))), 2),
                        'coef': round(float(b1[-1]), 3), 'se': round(float(se1[-1]), 3),
                        'medianRank': [e0['medianRank'], e1['medianRank']], 'top10': [e0['top10'], e1['top10']], 'n': len(B)})
        st = sum(x['t'] for x in out) / math.sqrt(2)
        res['terms'][n] = {'folds': out, 'stouffer': round(st, 2), 'pass': all(x['ll'] > 0 for x in out) and st >= BAR}
        print(n, res['terms'][n])
    # what ships together: each passing term on top of the others that passed (a term that adds nothing past the
    # rest stays out)
    passed = [n for n in CAND if res['terms'][n]['pass']]
    res['joint'] = {}
    for n in passed:
        rest = base + [allnames.index(x) for x in passed if x != n]
        cols = rest + [allnames.index(n)]
        out = []
        for f, A, B in folds:
            hh = h_of(A)
            b0, _ = clogit([X[:, rest] for X in lg(A)]); b1, _ = clogit([X[:, cols] for X in lg(A)])
            d = LF.mixture_ll(B, b1, cols, fi, hh) - LF.mixture_ll(B, b0, rest, fi, hh)
            out.append({'fold': f, 'll': round(float(d.mean()), 4), 't': round(float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))), 2)})
        st = sum(x['t'] for x in out) / math.sqrt(2)
        res['joint'][n] = {'folds': out, 'stouffer': round(st, 2), 'pass': all(x['ll'] > 0 for x in out) and st >= BAR}
        print('joint', n, res['joint'][n])
    ship = [n for n in passed if res['joint'][n]['pass']]
    cols = base + [allnames.index(n) for n in ship]
    allX = lg(D[2024] + D[2025])
    b, se = clogit([X[:, cols] for X in allX])
    out = []
    for f, A, B in folds:
        b1, _ = clogit([X[:, cols] for X in lg(A)]); b0, _ = clogit([X[:, base] for X in lg(A)])
        out.append({'fold': f, 'before': LF.evaluate([X[:, base] for X in B], b0), 'after': LF.evaluate([X[:, cols] for X in B], b1)})
    res['ship'] = {'terms': ship, 'names': shipped + ship, 'coef': [round(float(x), 4) for x in b], 'se': [round(float(x), 4) for x in se], 'held': out}
    print('ship', ship, res['ship']['held'])
    # how far ahead of the commitment the first pick came, for movers whose experts had picked by the day before
    lead = []
    for s in CYCLE:
        for os_ in O.values():
            for o in os_:
                if CYCLE[s] and o.get('sdate') and o['_picks'] and o['_to']:
                    ds = [p[0] for p in o['_picks'] if p[0] >= (o.get('entered') or '0000') and p[0] < o['sdate']]
                    if ds: lead.append((dt.date.fromisoformat(o['sdate']) - dt.date.fromisoformat(min(ds))).days)
        break
    if lead: res['pickLeadDays'] = {'n': len(lead), 'median': float(np.median(lead)), 'p75': float(np.percentile(lead, 75))}
    json.dump(res, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
