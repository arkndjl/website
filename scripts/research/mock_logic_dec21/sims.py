# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Family S (prereg.md): the simulated drafts with and without the reach term.   python3 sims.py -> sims.json"""
import collections, json, math, os, sys
import numpy as np
from multiprocessing import Pool
from pick import State, pool_final, YEARS, R7, HERE
W = {0: (0.0, (.433, .671)), 1: (1.45, (.80, 1.03))}      # reach weight; noise scale of round 1 and rounds 2-3 (reach.json: 1 / a, round 1 at the pooled weight)
SIMS = 200


def job(a):
    Y, form, sp, k = a
    w, be = W[form]; be = (.4, .525) if form == 0 else be
    s = State(Y, pool_final(Y)[:300], .94); O = [x for x in R7.order[Y] if x[1] <= 3]; n = len(s.P); rng = np.random.default_rng(Y); lx0 = s.lx
    C = np.zeros((n, 3)); T = collections.defaultdict(lambda: np.zeros(n))
    for _ in range(SIMS):
        s.reset(); s.lx = lx0 + sp * rng.standard_normal(n); gone = np.zeros(n, bool)
        for pk, rd, t in O:
            u = s.util(t, rd, pk) - w * np.maximum(0, s.lx - math.log(pk)) + k * be[rd > 1] * rng.gumbel(size=n)
            u[gone] = -1e9; i = int(np.argmax(u)); gone[i] = True; s.take(t, rd, pk, s.nk[i]); C[i, 0 if rd == 1 else 1] += 1; T[t][i] += 1
    C[:, 2] = SIMS - C[:, 0] - C[:, 1]; R = {pk: (rd, t) for pk, rd, t in O}; nt = collections.Counter(t for _, _, t in O)
    a1, a2, cov = [], [], []
    for i, p in enumerate(s.P[:200]):
        rd, t = R.get(p['pick'], (9, None)); c = 0 if rd == 1 else 1 if rd <= 3 else 2
        a1.append(-math.log((C[i, c] + .5) / (SIMS + 1.5)))
        if t: a2.append(-math.log((T[t][i] + 2 * nt[t] / len(O)) / (SIMS + 2)))
    return a, float(np.mean(a1)), float(np.mean(a2))


def main():
    from pick import json as _
    G = [(sp, k) for sp in (.35, .5) for k in (.5, .75, 1)]
    with Pool(4) as p: R = {x[0]: x[1:] for x in p.imap_unordered(job, [(Y, f, sp, k) for Y in YEARS for f in (0, 1) for sp, k in G], chunksize=2)}
    tot = lambda Y, f, g: sum(R[(Y, f, *g)]); out = {'_readme': 'prereg.md family S', 'grid': {}, 'perDraft': {}}
    for f in (0, 1):
        for g in G: m = [float(np.mean([R[(Y, f, *g)][j] for Y in YEARS])) for j in (0, 1)]; out['grid'][f'{f} sp{g[0]} k{g[1]}'] = [round(x, 4) for x in m + [sum(m)]]; print(f, g, np.round(m + [sum(m)], 4))
    D = {f: [] for f in (0, 1)}; live = [tot(Y, 0, (.5, .5)) for Y in YEARS]
    for Y in YEARS:
        for f in (0, 1):
            g = min(G, key=lambda g: sum(tot(u, f, g) for u in YEARS if u != Y)); D[f].append(tot(Y, f, g)); out['perDraft'][f'{Y} {f}'] = [g, round(D[f][-1], 4)]
    for lab, a, b in (('reach vs live', live, D[1]), ('reach vs old form refit', D[0], D[1]), ('old form refit vs live', live, D[0])):
        d = np.array(a) - np.array(b); out[lab] = dict(before=round(float(np.mean(a)), 4), after=round(float(np.mean(b)), 4), t=round(float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))), 2), won=int((d > 0).sum()), of=len(d)); print(lab, out[lab])
    json.dump(out, open(os.path.join(HERE, 'sims.json'), 'w'), indent=1); live()


def live():
    """the settings the live simulations run on (data/cfb_mock_noise.json `live`): the best of the grid with the reach term, rounds 4-7 at reach.json's scale"""
    f = os.path.join(HERE, '../../../data/cfb_mock_noise.json'); d = json.load(open(f)); o = json.load(open(os.path.join(HERE, 'sims.json')))
    g = min((k for k in o['grid'] if k[0] == '1'), key=lambda k: o['grid'][k][2]).split(); r = json.load(open(os.path.join(HERE, 'reach.json')))
    d['live'] = dict(reach=W[1][0], beta=[*W[1][1], round(r['final_r4_7']['beta'], 2)], sp=float(g[1][2:]), k=float(g[2][1:]), test=o['reach vs live'], drafts='2020-2025')
    json.dump(d, open(f, 'w'), indent=1); print(d['live'])


if __name__ == '__main__': live() if 'live' in sys.argv else main()
