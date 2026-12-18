# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NBA OVR on the new pARKPM (Nov 30 2026): pARKPM's defensive side now reads the board's D-ARKPM (round6.py), so OVR, which
reads pARKPM, goes through its own gate again. Same engine and gate as scripts/research/ovr_nov28: leave one season out,
next-season rate error, next-season value r and team R2, t over held-out seasons.
  bare   next season's ARKPM ~ pARKPM alone, new pARKPM against the pARKPM before (pxpm_before.json.gz)
  live   the shipped OVR form (role, ageP, tmq, conv, avail, posAge), refit on each pARKPM
  chain  the form the OVR rounds pick when rerun on the new pARKPM, against the OVR before and against the six-input form
  kept   each shipped input left out of the form on the new pARKPM: does it still pass against the form without it
ovr_rounds_rerun.json holds what run.py / round2.py / round3.py picked when rerun on the new pARKPM ([rate t, value r t, team t, pass]).
python3 scripts/research/dxpm_nov30/ovr_refit.py [--ship] -> ovr_refit.json (--ship writes the refit weights to research/ovr_research.json)"""
import gzip, json, math, os, sys, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'research', 'ovr_nov28'))
import suite, round2, round3, nba
from engine import Engine, passes

LIVE = ['role', 'ageP', 'tmq', 'conv', 'avail', 'posAge']


def form(rows):
    G = round2.games('nba')
    for r in rows:
        gp = G.get((r['s'], r['id'])); r['_pg'] = r['n'] / gp if gp else None
    round3.prep(rows, G, 'nba')
    E = Engine(rows, 2000, lambda r: nba.REPL); R = E.rows
    B, consts = suite.builders(R, 27.0)
    pgs = sorted(r['_pg'] for r in R if r['_pg']); mpg = pgs[len(pgs) // 2]
    ag = lambda r: (r['age'] or 27.0) - 27.0
    tqm = st.median([r['_tq'] for r in R if r['_tq'] is not None]); P = consts['pos']
    B.update({'role': lambda r: [math.log((r['_pg'] or mpg) / mpg)], 'ageP': lambda r: [ag(r) * r['P']],
              'tmq': lambda r: [r['_tq'] if r['_tq'] is not None else tqm], 'conv': lambda r: [r['P'] * abs(r['P'])],
              'avail': lambda r: [r['_av'] if r['_av'] is not None else 1.0, 1.0 if r['_av'] is not None else 0.0],
              'posAge': lambda r: [ag(r) * (1.0 if r.get('pos') == p else 0.0) for p in P[1:]]})
    sc = lambda fs, nm: E.score(lambda tr: suite.feats(B, fs), nm)
    return E, B, sc, dict(consts, mpg=round(mpg, 3), tqm=round(tqm, 4))


def cmp(a, b):
    c = Engine.compare(a, b); c['pass'] = passes(c); return c


def main():
    old = json.load(gzip.open(os.path.join(HERE, 'pxpm_before.json.gz'), 'rt'))
    new = nba.rows(); was = nba.rows()
    for r in was:
        o = (old.get(str(r['s'])) or {}).get(r['id'])
        r['P'] = o[0] if o else None; r['Pd'] = o[1] if o else None
    keep = {(r['s'], r['id']) for r in was if r['P'] is not None} & {(r['s'], r['id']) for r in new if r['P'] is not None}
    new = [r for r in new if (r['s'], r['id']) in keep]; was = [r for r in was if (r['s'], r['id']) in keep]
    En, Bn, sn, cn = form(new); Ew, Bw, sw, cw = form(was)
    out = {'n': len(En.rows), 'seasons': len(En.seasons)}
    out['bare'] = cmp(sn([], 'pARKPM'), sw([], 'pARKPM before'))
    ln = sn(LIVE, 'OVR'); out['live'] = cmp(ln, sw(LIVE, 'OVR before'))
    out['kept'] = {f: cmp(ln, sn([x for x in LIVE if x != f], 'without ' + f)) for f in LIVE}
    A = json.load(open(os.path.join(ROOT, 'research', 'ovr_research.json')))
    ch = (A.get('round3', {}).get('nba') or {}).get('feats') or LIVE      # the form the OVR rounds pick on the new pARKPM (run.py, round2.py, round3.py)
    if os.path.exists(os.path.join(HERE, 'ovr_rounds_rerun.json')): ch = json.load(open(os.path.join(HERE, 'ovr_rounds_rerun.json')))['ship']
    cv = sn(ch, 'OVR, rounds rerun'); out['chain'] = dict(cmp(cv, sw(LIVE, 'OVR before')), feats=ch)
    out['chainVsSix'] = cmp(cv, ln)
    Ea, Ba, _, ca = form(nba.rows()); R = Ea.rows       # every row, as round3.py fits it
    out['beta'] = [round(b, 5) for b in suite.wls([[1.0] + suite.feats(Ba, LIVE)(r) for r in R], [r['Y'] for r in R], [Ea.w(r) for r in R])]
    out['consts'] = ca
    rr = os.path.join(HERE, 'ovr_rounds_rerun.json')
    if os.path.exists(rr): out['rounds'] = json.load(open(rr))
    if out['live']['pass'] and not out['chainVsSix']['pass'] and '--ship' in sys.argv:      # the six inputs stay, their weights refit on the new pARKPM
        x = A['round3']['nba']; x['beta'] = out['beta']; x['consts'] = dict(x['consts'], **ca); x['refit'] = 'scripts/research/dxpm_nov30/ovr_refit.py'
        json.dump(A, open(os.path.join(ROOT, 'research', 'ovr_research.json'), 'w'), indent=1)
    json.dump(out, open(os.path.join(HERE, 'ovr_refit.json'), 'w'), indent=1)
    for k in ('bare', 'live', 'chain', 'chainVsSix'): print(k, json.dumps(out[k]))
    for f, c in out['kept'].items(): print(f, c['t'], c['tR'], c['tTeam'], c['pass'])
    print(out['beta'])


if __name__ == '__main__': main()
