# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""OVR round 3 (Nov 28 2026, Noah: "anything we can do to improve our overall model further?"). Ideas not tried in rounds 1
and 2, each scored against the live OVR form (round 1 + round 2 inputs that shipped) through the same gate, one season out:
  avail    share of his team's games he played in the seasons before this one (durability), 1 and a flag with no history
  peak     his best earlier season's rate (600+ minutes, TOI or soccer minutes) minus P, 0 and a flag with none
  vol      spread of his earlier seasons' rates (sd, 2+ seasons), the league median with fewer
  tmq      his teammates' minutes-weighted P this season (good teams flatter or hide a rate)
  conv     P x |P|: the top end carrying forward more (or less) than a straight line
  posAge   age x position: each position ages on its own curve
python3 scripts/research/ovr_nov28/round3.py [nba nhlF nhlD nhlG soccer] -> research/ovr_research.json 'round3'"""
import json, math, os, sys, itertools, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
import suite, round2
from engine import Engine, passes

OUT = os.path.join(ROOT, 'research', 'ovr_research.json')
MINN = {'nba': 600, 'nhlF': 400, 'nhlD': 400, 'nhlG': 1000, 'soccer': 900}


def prep(rows, G, key):
    """history features from the seasons before this one, and teammates' P this season"""
    hist = {}
    for r in sorted(rows, key=lambda r: r['s']): hist.setdefault(r['id'], []).append(r)
    tgm = {}
    for r in rows:
        g = G.get((r['s'], r['id'])) or r.get('games')
        if g: tgm[r['s']] = max(tgm.get(r['s'], 0), g)
    T = {}
    for r in rows:
        if r.get('tm') and r['P'] is not None:
            a = T.setdefault((r['s'], r['tm']), [0.0, 0.0]); a[0] += r['P'] * r['n']; a[1] += r['n']
    for r in rows:
        past = [q for q in hist[r['id']] if q['s'] < r['s']]
        gs = [(G.get((q['s'], q['id'])) or q.get('games'), tgm.get(q['s'])) for q in past]
        gs = [(a, b) for a, b in gs if a and b]
        r['_av'] = sum(a for a, _ in gs) / sum(b for _, b in gs) if gs else None
        good = [q['D'] for q in past if q.get('D') is not None and q['n'] >= MINN[key]]
        r['_pk'] = (max(good) - r['P']) if good else None
        r['_vo'] = st.pstdev(good) if len(good) >= 2 else None
        a = T.get((r['s'], r.get('tm')))
        r['_tq'] = (a[0] - r['P'] * r['n']) / (a[1] - r['n']) if a and a[1] - r['n'] > 0 else None


def go(sport):
    rows, kw, key = round2.load(sport)
    R0 = json.load(open(OUT)); live = list(R0[key]['ship']) + list((R0.get('round2', {}).get(key) or {}).get('ship') or [])
    G = round2.games(sport)
    prev = {(r['s'], r['id']): r['P'] for r in rows}
    for r in rows:      # last season's trend (round 2, when it shipped)
        pp = prev.get((r['s'] - 1, r['id'])); r['_tr'] = (r['P'] - pp) if pp is not None else 0.0; r['_hp'] = 1.0 if pp is not None else 0.0
    for r in rows:
        gp = G.get((r['s'], r['id'])) or r.get('games')
        r['_pg'] = r['n'] / gp if gp else None
    prep(rows, G, key)
    E = Engine(rows, kw['cap'], kw['repl'])
    R = E.rows
    B, consts = suite.builders(R, 27.0)
    pgs = sorted(r['_pg'] for r in R if r['_pg']); mpg = pgs[len(pgs) // 2] if pgs else 1.0
    ag = lambda r: (r['age'] or 27.0) - 27.0
    B.update({'trend': lambda r: [r['_tr'], r['_hp']], 'role': lambda r: [math.log((r['_pg'] or mpg) / mpg)], 'ageP': lambda r: [ag(r) * r['P']]})
    vmed = st.median([r['_vo'] for r in R if r['_vo'] is not None] or [0.0])
    tqm = st.median([r['_tq'] for r in R if r['_tq'] is not None] or [0.0])
    P = consts['pos']
    new = {'peak': lambda r: [r['_pk'] if r['_pk'] is not None else 0.0, 1.0 if r['_pk'] is not None else 0.0],
           'vol': lambda r: [r['_vo'] if r['_vo'] is not None else vmed],
           'tmq': lambda r: [r['_tq'] if r['_tq'] is not None else tqm],
           'conv': lambda r: [r['P'] * abs(r['P'])]}
    if any(r['_av'] is not None for r in R):
        new['avail'] = lambda r: [r['_av'] if r['_av'] is not None else 1.0, 1.0 if r['_av'] is not None else 0.0]
    if len(P) > 1:
        new['posAge'] = lambda r: [ag(r) * (1.0 if r.get('pos') == p else 0.0) for p in P[1:]]
    B.update(new)
    base = E.score(lambda tr: suite.feats(B, live), 'live')
    out = {'live': live, 'n': len(R), 'seasons': len(E.seasons), 'tests': {}}
    for nm in new:
        v = E.score(lambda tr, nm=nm: suite.feats(B, live + [nm]), nm)
        c = Engine.compare(v, base); c['pass'] = passes(c); out['tests'][nm] = c
    ok = [k for k, c in out['tests'].items() if c['pass']]
    best = None
    for m in range(1, len(ok) + 1):
        for sub in itertools.combinations(ok, m):
            v = E.score(lambda tr, sub=sub: suite.feats(B, live + list(sub)), 'combo'); c = Engine.compare(v, base)
            if passes(c) and (best is None or v['MSE'] < best[0]['MSE'] - 1e-9): best = (v, list(sub), c)
    if best: out['combo'] = dict(best[2], feats=best[1])
    out['ship'] = best[1] if best else []
    allf = live + out['ship']
    out['beta'] = [round(b, 5) for b in suite.wls([[1.0] + suite.feats(B, allf)(r) for r in R], [r['Y'] for r in R], [E.w(r) for r in R])]
    out['feats'] = allf; out['consts'] = dict(consts, mpg=round(mpg, 3), vmed=round(vmed, 4), tqm=round(tqm, 4), minn=MINN[key])
    return out


if __name__ == '__main__':
    A = json.load(open(OUT)); A.setdefault('round3', {})
    for sp in sys.argv[1:] or ['nba', 'nhlF', 'nhlD', 'nhlG', 'soccer']:
        A['round3'][sp] = go(sp)
        print(sp, json.dumps({k: (v['t'], v['tR'], v['tTeam'], v['wins'], v['pass']) for k, v in A['round3'][sp]['tests'].items()}), A['round3'][sp]['ship'], flush=True)
    json.dump(A, open(OUT, 'w'), indent=1)
