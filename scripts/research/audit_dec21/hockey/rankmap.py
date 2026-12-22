#!/usr/bin/env python3
"""Hockey draft board: test H1 of prereg.md. python3 rankmap.py -> rankmap.json. Outcomes through 2025-26 only."""
import copy, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import hockey_prospects as HP
import fv_scale as FS
FITD = json.load(open(HP.FIT)); LAST = 2026
CL = list(range(HP.FIRST, HP.LAST_FIT + 1)); KEPT = FITD['kept']; B0 = FITD['rank2slot']['b']


def ts(v):
    v = np.array(v, float); return round(float(v.mean() / (v.std(ddof=1) / math.sqrt(len(v)))), 2)


def main():
    W = {S: v for S, v in HP.war_tables().items() if S <= LAST}
    rows = HP.read_rows(W); HP.nhl_so_far(rows, W)
    sc = {'cuts': FITD['cuts'], 'goalie': FITD['goalie'], 'skater': FITD['skater']}
    tr = [r for r in rows if r['year'] in CL]; y = np.array([HP.fv_of(r, sc) for r in tr]); cls = np.array([r['year'] for r in tr])
    F = [HP.feats(r) for r in tr]
    lst = lambda r: ((r.get('css') or {}).get('cat') or 0)
    mid = np.array([bool((r.get('css') or {}).get('mid')) for r in tr])
    ns = FITD['nhleSlot']; rng = np.random.default_rng(7)

    def fitmodel(m):
        """draft model and class strength on the rows m"""
        G = [dict(F[i]) for i in m]; c = cls[m]
        ba = HP.ols(np.array([[f[k] for k in HP.ABS] for f in G]), y[m]); S = HP.class_strength(G, c, ba); mean = float(np.mean(list(S.values())))
        HP.set_cs(G, c, S, mean)
        return HP.ols(np.array([[f[k] for k in KEPT] for f in G]), y[m]), ba, mean

    # half-season lines: points thinned without replacement
    half = {}
    for i, r in enumerate(tr):
        d = r.get('d0')
        if d and d.get('ppg') is not None and not r['G']:
            gp = d['gp']; pt = int(round(d['ppg'] * gp)); h = max(1, gp // 2)
            slots = max(gp * 4, pt)
            half[i] = (h, rng.hypergeometric(pt, slots - pt, min(4 * h, slots), 20) if pt else np.zeros(20))

    def order(te, trn):
        """the class's January board: lists merged on each list's expected log slot from the other classes"""
        key = {}
        for c in (1, 2, 3, 4):
            a = [i for i in trn if mid[i] and lst(tr[i]) == c]; co = np.polyfit([math.log(tr[i]['css']['mid']) for i in a], [math.log(tr[i]['pick']) for i in a], 1)
            for i in te:
                if mid[i] and lst(tr[i]) == c: key[i] = np.polyval(co, math.log(tr[i]['css']['mid']))
        return sorted(key, key=key.get)

    def board(o, md, mp):
        """grades of the ordered players under md with ln slot = mp(rank, mean log rank), averaged over the draws"""
        b, ba, mean = md; lr = np.log(np.arange(1, len(o) + 1)); m = lr.mean(); ls = mp(lr, m); P = []
        for k in range(20):
            G = []
            for i, l in zip(o, ls):
                r = dict(tr[i])
                if not r['G']:
                    d = r.get('d0'); f0 = HP.nhle_of(d['lg']) if d else 0; pri = ns[0] * l + ns[1]
                    nh = (82 * f0 * half[i][1][k] + HP.NHLE_K * pri) / (half[i][0] + HP.NHLE_K) if i in half else pri
                    r['d0'] = dict(d or {'gsh': .4, 'grp': HP.group_of(r.get('league'))}, nhle=nh)
                f = HP.feats(r, sl=float(l)); f['css'] = 0.0; G.append(f)
            S = HP.class_strength(G, [0] * len(G), ba).get(0, mean)
            for f in G: f['cs'] = (S - mean) * HP.cs_weight(f['ls'])
            P.append(np.clip(HP.pred(b, [[f[c] for c in KEPT] for f in G]), 20, 80))
        return np.mean(P, 0)

    live = lambda lr, m: m + B0 * (lr - m)
    grid = [(c, b) for c in np.arange(-1.0, 1.01, .1) for b in np.arange(.5, 1.41, .1)]
    mk = lambda c, b: (lambda lr, m: np.maximum(m + c + b * (lr - m), 0.0))
    idx = {c: np.where(cls == c)[0] for c in CL}; res = {}; B = {}
    for c in CL:
        trn = np.where(cls != c)[0]; md = fitmodel(trn); o = order(idx[c], trn); B[c] = (o, md)
        g = board(o, md, live); res[c] = (g, y[o])
    out = {'n': {c: len(B[c][0]) for c in CL}, 'bands': {}}
    def bands(res, dst, cut=(10, 25, 64)):
        for n in cut:
            a = []; q = []
            for c in res:
                g, yy = res[c]; t = np.argsort(-g)[:n]; a.append((g[t].mean(), yy[t].mean())); q.append(np.mean([FS.fv_of('hockey', v) for v in g[t]]))
            a = np.array(a); dst[f'top {n}'] = {'given': round(a[:, 0].mean(), 1), 'shown': round(float(np.mean(q)), 1), 'became': round(a[:, 1].mean(), 1), 'gap': round(float((a[:, 1] - a[:, 0]).mean()), 2), 't': ts(a[:, 1] - a[:, 0])}
    bands(res, out['bands']); print(json.dumps(out), flush=True)
    # refit of the map, class held out: each other class's error on its own held-out model, summed over the grid
    E = {}
    for c in CL:
        o, md = B[c]
        for k in grid:
            g = board(o, md, mk(*k)); t = np.argsort(-g)[:64]; E[c, k] = g
    top = {c: np.arange(min(64, len(B[c][0]))) for c in CL}            # the first 64 names on the board, the same under every map
    se = lambda c, k: float(((E[c, k][top[c]] - y[B[c][0]][top[c]]) ** 2).mean())
    pick = {c: min(grid, key=lambda k: sum(se(d, k) for d in CL if d != c)) for c in CL}
    base = {c: float(((res[c][0][top[c]] - y[B[c][0]][top[c]]) ** 2).mean()) for c in CL}
    d = [se(c, pick[c]) - base[c] for c in CL]
    kf = min(grid, key=lambda k: sum(se(d_, k) for d_ in CL if d_ <= 2015)); fw = [se(c, kf) - base[c] for c in CL if c >= 2016]
    allk = min(grid, key=lambda k: sum(se(d_, k) for d_ in CL))
    out['map'] = {'live': [0, B0], 'all': [round(v, 2) for v in allk], 'mse': [round(np.mean(list(base.values())), 2), round(np.mean(list(base.values())) + float(np.mean(d)), 2)],
                  't': ts(d), 'won': int(sum(v < 0 for v in d)), 'forward': [round(v, 2) for v in kf], 'forwardGain': [round(v, 2) for v in fw], 'forwardMean': round(float(np.mean(fw)), 2)}
    r2 = {c: (E[c, pick[c]], res[c][1]) for c in CL}; out['bandsRefit'] = {}; bands(r2, out['bandsRefit'])
    print(json.dumps(out['map']), json.dumps(out['bandsRefit']), flush=True)
    # pipeline stages, class-out grades (descriptive)
    p0 = np.zeros(len(tr))
    for c in CL:
        md = fitmodel(np.where(cls != c)[0]); G = [dict(F[i]) for i in idx[c]]; HP.set_cs(G, [c] * len(G), HP.class_strength(G, [c] * len(G), md[1]), md[2])
        p0[idx[c]] = np.clip(HP.pred(md[0], [[f[k] for k in KEPT] for f in G]), 20, 80)
    out['stages'] = {'draft': {}}; bands({c: (p0[idx[c]], y[idx[c]]) for c in CL}, out['stages']['draft'], (10, 25, 100))
    for k in (1, 2, 3, 4):
        st = FITD['stages'][str(k)]; sub = [i for i, r in enumerate(tr) if HP.onboard(r, k)]; Fk = [HP.stage_feats(tr[i], k, float(p0[i])) for i in sub]; ck = cls[sub]
        cols = [c for c in st['kept'] if c != 'comp']; g = np.clip(HP.loco(Fk, y[sub], ck, cols), 20, 80)
        if 'comp' in st['kept']:
            pool = HP.comp_pool(Fk, y[sub] - g, [HP.comp_grp(tr[i]) for i in sub], ck)
            for f, i, c in zip(Fk, sub, ck): f['comp'] = HP.comp_of(pool, f, HP.comp_grp(tr[i]), own=c)
            g = np.clip(HP.loco(Fk, y[sub], ck, st['kept']), 20, 80)
        out['stages'][str(k)] = {}; ys = y[sub]; bands({c: (g[ck == c], ys[ck == c]) for c in CL}, out['stages'][str(k)], (10, 25, 100))
    print(json.dumps(out['stages']), flush=True)
    json.dump(out, open(os.path.join(HERE, 'rankmap.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
