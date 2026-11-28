# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""OVR round 4, context (Nov 28 2026, Noah: "Can we incorporate more context into OVR?"). NHL skaters, from MoneyPuck's season
summaries (scripts/.cache/nhl/mp/skaters_<year>.csv, the file nhl_badges.py reads), each against the live OVR form (rounds 1-3
as shipped) through the same gate, one season out:
  dz      deployment: defensive-zone share of his offensive and defensive zone starts, minus the group median
  pp      usage: share of his ice time on the power play
  pk      usage: share of his ice time on the penalty kill
  sys     team and system: his team's expected-goal share with him off the ice (5 on 5)
  ctx     all four together
Quality of competition is not in any source the site reads; teammates' rate (tmq) is already in for forwards.
python3 scripts/research/ovr_nov28/round4.py [nhlF nhlD] -> research/ovr_research.json 'round4'"""
import csv, json, math, os, sys, itertools, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
import suite, round2, round3
from engine import Engine, passes

OUT = os.path.join(ROOT, 'research', 'ovr_research.json')
MPD = os.path.join(ROOT, 'scripts', '.cache', 'nhl', 'mp')


def f(r, k):
    try: return float(r.get(k) or 0)
    except ValueError: return 0.0


def mp():
    out = {}
    for fn in os.listdir(MPD):
        if not fn.startswith('skaters_'): continue
        S = int(fn[8:12]) + 1; by = {}
        for r in csv.DictReader(open(os.path.join(MPD, fn))): by.setdefault(r['playerId'], {})[r['situation']] = r
        for pid, s in by.items():
            a = s.get('all'); e = s.get('5on5')
            if not a or f(a, 'icetime') <= 0: continue
            oz, dz = f(a, 'I_F_oZoneShiftStarts'), f(a, 'I_F_dZoneShiftStarts'); it = f(a, 'icetime')
            out[(S, pid)] = {'dz': dz / (oz + dz) if oz + dz >= 50 else None, 'pp': f(s.get('5on4') or {}, 'icetime') / it,
                             'pk': f(s.get('4on5') or {}, 'icetime') / it, 'sys': f(e, 'offIce_xGoalsPercentage') if e and f(e, 'offIce_xGoalsPercentage') > 0 else None}
    return out


def go(sport):
    rows, kw, key = round2.load(sport)
    A = json.load(open(OUT))
    live = list(A[key]['ship']) + list((A.get('round2', {}).get(key) or {}).get('ship') or []) + list((A.get('round3', {}).get(key) or {}).get('ship') or [])
    G = round2.games(sport)
    prev = {(r['s'], r['id']): r['P'] for r in rows}
    for r in rows:      # last season's trend (round 2, when it shipped)
        pp = prev.get((r['s'] - 1, r['id'])); r['_tr'] = (r['P'] - pp) if pp is not None else 0.0; r['_hp'] = 1.0 if pp is not None else 0.0
    for r in rows:
        gp = G.get((r['s'], r['id'])) or r.get('games'); r['_pg'] = r['n'] / gp if gp else None
    round3.prep(rows, G, key)
    M = mp()
    for r in rows:
        c = M.get((r['s'], str(r['id']))) or {}
        for k in ('dz', 'pp', 'pk', 'sys'): r['_' + k] = c.get(k)
    E = Engine(rows, kw['cap'], kw['repl']); R = E.rows
    B, consts = suite.builders(R, 27.0)
    pgs = sorted(r['_pg'] for r in R if r['_pg']); mpg = pgs[len(pgs) // 2] if pgs else 1.0
    ag = lambda r: (r['age'] or 27.0) - 27.0
    tqm = st.median([r['_tq'] for r in R if r['_tq'] is not None] or [0.0])
    P = consts['pos']
    B.update({'trend': lambda r: [r['_tr'], r['_hp']], 'role': lambda r: [math.log((r['_pg'] or mpg) / mpg)], 'ageP': lambda r: [ag(r) * r['P']],
              'tmq': lambda r: [r['_tq'] if r['_tq'] is not None else tqm], 'conv': lambda r: [r['P'] * abs(r['P'])]})
    if any(r['_av'] is not None for r in R): B['avail'] = lambda r: [r['_av'] if r['_av'] is not None else 1.0, 1.0 if r['_av'] is not None else 0.0]
    if len(P) > 1: B['posAge'] = lambda r: [ag(r) * (1.0 if r.get('pos') == p else 0.0) for p in P[1:]]
    med = {k: st.median([r['_' + k] for r in R if r['_' + k] is not None] or [0.0]) for k in ('dz', 'pp', 'pk', 'sys')}
    cov = {k: round(sum(r['_' + k] is not None for r in R) / len(R), 3) for k in med}
    def one(k): return lambda r: [(r['_' + k] - med[k]) if r['_' + k] is not None else 0.0, 1.0 if r['_' + k] is None else 0.0]
    new = {k: one(k) for k in ('dz', 'pp', 'pk', 'sys')}
    new['ctx'] = lambda r: sum((new[k](r) for k in ('dz', 'pp', 'pk', 'sys')), [])
    B.update(new)
    base = E.score(lambda tr: suite.feats(B, live), 'live')
    out = {'live': live, 'n': len(R), 'seasons': len(E.seasons), 'coverage': cov, 'tests': {}}
    for nm in new:
        v = E.score(lambda tr, nm=nm: suite.feats(B, live + [nm]), nm)
        c = Engine.compare(v, base); c['pass'] = passes(c); out['tests'][nm] = c
    ok = [k for k, c in out['tests'].items() if c['pass'] and k != 'ctx']
    best = None
    for m in range(1, len(ok) + 1):
        for sub in itertools.combinations(ok, m):
            v = E.score(lambda tr, sub=sub: suite.feats(B, live + list(sub)), 'combo'); c = Engine.compare(v, base)
            if passes(c) and (best is None or v['MSE'] < best[0]['MSE'] - 1e-9): best = (v, list(sub), c)
    if best: out['combo'] = dict(best[2], feats=best[1])
    out['ship'] = best[1] if best else []
    allf = live + out['ship']
    out['beta'] = [round(b, 5) for b in suite.wls([[1.0] + suite.feats(B, allf)(r) for r in R], [r['Y'] for r in R], [E.w(r) for r in R])]
    out['feats'] = allf; out['consts'] = dict(consts, mpg=round(mpg, 3), tqm=round(tqm, 4), ctx={k: round(v, 4) for k, v in med.items()})
    return out


if __name__ == '__main__':
    A = json.load(open(OUT)); A.setdefault('round4', {})
    for sp in sys.argv[1:] or ['nhlF', 'nhlD']:
        A['round4'][sp] = go(sp)
        print(sp, A['round4'][sp]['coverage'], json.dumps({k: (v['t'], v['tR'], v['tTeam'], v['wins'], v['pass']) for k, v in A['round4'][sp]['tests'].items()}), A['round4'][sp]['ship'], flush=True)
        json.dump(A, open(OUT, 'w'), indent=1)
