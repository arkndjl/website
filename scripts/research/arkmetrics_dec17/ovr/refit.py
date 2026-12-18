# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""OVR's inputs after the Dec 17 2026 metric changes (prereg.md first). For each group (nba, nhlF, nhlD, nhlG, soccer):
  kept   the inputs scripts/ovr.py serves today (research_par), refit on today's rows (outcomes through 2025-26)
  chain  the inputs the OVR rounds pick when rerun in order on today's rows
  gate   chain against kept on the ovr_nov28 engine; the kept inputs stay with refit weights unless the chain passes
  out    each kept input left out of the kept form
python3 scripts/research/arkmetrics_dec17/ovr/refit.py [--ship] -> refit.json (--ship writes the weights to research/ovr_research.json)"""
import copy, json, math, os, shutil, statistics as st, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
OVR = os.path.join(ROOT, 'scripts', 'research', 'ovr_nov28'); sys.path.insert(0, OVR); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import suite, run, round2, round3, round4
from engine import Engine, passes
from scipy.stats import t as tdist
RES = os.path.join(ROOT, 'research', 'ovr_research.json')
KEYS = ['nba', 'nhlF', 'nhlD', 'nhlG', 'soccer']


def block(A, key):
    """(the block research_par reads, its inputs)"""
    for r in ('round4', 'round3', 'round2'):
        x = (A.get(r) or {}).get(key) or {}
        if x.get('ship') and x.get('beta'): return x, list(x['feats'])
    return A[key], list(A[key].get('ship') or [])


def chain(A0):
    """the rounds rerun in order on a copy of the research file -> {key: inputs}"""
    tmp = os.path.join(tempfile.mkdtemp(), 'ovr_research.json'); json.dump(A0, open(tmp, 'w'))
    for m in (run, round2, round3, round4): m.OUT = tmp
    A = json.load(open(tmp))
    for sp in KEYS:
        o, _ = run.go(sp); A[sp] = o
    json.dump(A, open(tmp, 'w'))
    for mod, nm, sps in ((round2, 'round2', KEYS), (round3, 'round3', KEYS), (round4, 'round4', ['nhlF', 'nhlD'])):
        A = json.load(open(tmp)); A[nm] = {}
        json.dump(A, open(tmp, 'w'))
        for sp in sps:
            A = json.load(open(tmp)); A[nm][sp] = mod.go(sp); json.dump(A, open(tmp, 'w'))
    A = json.load(open(tmp))
    return {k: block(A, k)[1] for k in KEYS}


def form(sport):
    """the engine and every input builder of rounds 1-4 on today's rows"""
    rows, kw, key = round2.load(sport)
    G = round2.games(sport)
    prev = {(r['s'], r['id']): r['P'] for r in rows}
    for r in rows:
        pp = prev.get((r['s'] - 1, r['id'])); r['_tr'] = (r['P'] - pp) if pp is not None else 0.0; r['_hp'] = 1.0 if pp is not None else 0.0
        gp = G.get((r['s'], r['id'])) or r.get('games'); r['_pg'] = r['n'] / gp if gp else None
    round3.prep(rows, G, key)
    M = round4.mp() if sport in ('nhlF', 'nhlD') else {}
    for r in rows:
        c = M.get((r['s'], str(r['id']))) or {}
        for k in ('dz', 'pp', 'pk', 'sys'): r['_' + k] = c.get(k)
    E = Engine(rows, kw['cap'], kw['repl']); R = E.rows
    B, consts = suite.builders(R, 27.0)
    pgs = sorted(r['_pg'] for r in R if r['_pg']); mpg = pgs[len(pgs) // 2] if pgs else 1.0
    ag = lambda r: (r['age'] or 27.0) - 27.0
    vmed = st.median([r['_vo'] for r in R if r['_vo'] is not None] or [0.0])
    tqm = st.median([r['_tq'] for r in R if r['_tq'] is not None] or [0.0])
    P = consts['pos']
    B.update({'trend': lambda r: [r['_tr'], r['_hp']], 'role': lambda r: [math.log((r['_pg'] or mpg) / mpg)], 'ageP': lambda r: [ag(r) * r['P']],
              'peak': lambda r: [r['_pk'] if r['_pk'] is not None else 0.0, 1.0 if r['_pk'] is not None else 0.0],
              'vol': lambda r: [r['_vo'] if r['_vo'] is not None else vmed],
              'tmq': lambda r: [r['_tq'] if r['_tq'] is not None else tqm], 'conv': lambda r: [r['P'] * abs(r['P'])],
              'avail': lambda r: [r['_av'] if r['_av'] is not None else 1.0, 1.0 if r['_av'] is not None else 0.0],
              'posAge': lambda r: [ag(r) * (1.0 if r.get('pos') == p else 0.0) for p in P[1:]]})
    if any(r.get('Pd') is not None for r in R): B['split'] = lambda r: [r['Pd'] if r.get('Pd') is not None else 0.0]
    if any(r.get('P0') is not None for r in R): B['hpm'] = lambda r: [r['P0'] if r.get('P0') is not None else 0.0]
    med = {k: st.median([r['_' + k] for r in R if r['_' + k] is not None] or [0.0]) for k in ('dz', 'pp', 'pk', 'sys')}
    def one(k): return lambda r: [(r['_' + k] - med[k]) if r['_' + k] is not None else 0.0, 1.0 if r['_' + k] is None else 0.0]
    B.update({k: one(k) for k in med})
    consts = dict(consts, mpg=round(mpg, 3), vmed=round(vmed, 4), tqm=round(tqm, 4))
    if M: consts['ctx'] = {k: round(v, 4) for k, v in med.items()}
    return E, B, consts


def cmp(a, b):
    c = Engine.compare(a, b); c['pass'] = passes(c); return c


def main():
    A = json.load(open(RES)); picks = chain(copy.deepcopy(A)); out = {}
    for key in KEYS:
        x, kept = block(A, key)
        E, B, consts = form(key); R = E.rows
        sc = lambda fs, nm: E.score(lambda tr: suite.feats(B, fs), nm)
        kv = sc(kept, 'kept'); cv = sc(picks[key], 'chain'); bare = sc([], 'bare')
        o = {'n': len(R), 'seasons': [E.seasons[0], E.seasons[-1]], 'kept': kept, 'chain': picks[key],
             'keptScore': {'mse': kv['MSE'], 'r': kv['R'], 'team': kv['TEAM']}, 'chainScore': {'mse': cv['MSE'], 'r': cv['R'], 'team': cv['TEAM']},
             'bareScore': {'mse': bare['MSE'], 'r': bare['R'], 'team': bare['TEAM']},
             'keptVsBare': cmp(kv, bare), 'chainVsKept': cmp(cv, kv),
             'out': {f: cmp(kv, sc([y for y in kept if y != f], 'without ' + f)) for f in kept}}
        c = o['chainVsKept']; best = max(-c['t'], c['tR'], c['tTeam'] if c['tTeam'] is not None else 0.0)
        o['p'] = round(float(tdist.sf(best, len(E.seasons) - 1)), 4)      # one-sided, on the target that carried it
        o['_fit'] = (E, B, consts, x); out[key] = o
    # Holm over the five group decisions (prereg.md): the chain ships only where it passes the gate and its p survives
    order = sorted(KEYS, key=lambda k: out[k]['p']); alive = True
    for i, key in enumerate(order):
        o = out[key]; o['pHolm'] = round(min(1.0, o['p'] * (len(KEYS) - i)), 4)
        alive = alive and o['pHolm'] < .05
        o['decision'] = 'chain' if (o['chainVsKept']['pass'] and alive) else 'kept, weights refit'
    for key in KEYS:
        o = out[key]; E, B, consts, x = o.pop('_fit'); R = E.rows
        use = o['chain'] if o['decision'] == 'chain' else o['kept']; o['ship'] = use
        f = suite.feats(B, use)
        o['beta'] = [round(b, 5) for b in suite.wls([[1.0] + f(r) for r in R], [r['Y'] for r in R], [E.w(r) for r in R])]
        o['consts'] = consts
        print(key, o['decision'], 'kept', o['kept'], 'chain', o['chain'], json.dumps({k: o['chainVsKept'][k] for k in ('t', 'tR', 'tTeam', 'pass')}), 'p', o['p'], 'Holm', o['pHolm'], flush=True)
        for fn, c in o['out'].items(): print('   without', fn, c['t'], c['tR'], c['tTeam'], c['pass'])
        if '--ship' in sys.argv:
            if o['decision'] != 'chain':
                x['beta'] = o['beta']; x['consts'] = dict(x.get('consts') or {}, **consts); x['refit'] = 'scripts/research/arkmetrics_dec17/ovr/refit.py'
            else:
                raise SystemExit(key + ': the chain passed against the kept form; rerun the rounds for this group and ship its pick by hand')
    json.dump(out, open(os.path.join(HERE, 'refit.json'), 'w'), indent=1)
    if '--ship' in sys.argv: json.dump(A, open(RES, 'w'), indent=1)


if __name__ == '__main__': main()
