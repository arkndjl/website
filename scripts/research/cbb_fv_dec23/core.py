#!/usr/bin/env python3
"""Arms of prereg.md: python3 core.py -> core.json. Needs /tmp/cbb_audit_rows.pkl.gz (fv_audit_dec07/cbb_players/rows.py)."""
import gzip, json, math, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..')); sys.path.insert(0, os.path.join(HERE, '..', 'fv_audit_dec07', 'cbb_players'))
import cbb_fit as F, cbb_draftday as DD, cbb_data as D
import rows as RW
FIT = RW.FIT; F.TOP_MEAN = FIT['models']['returner']['topMean']; T = F.LADDER; NF = 5
sig = lambda x: 1 / (1 + np.exp(-np.clip(x, -30, 30)))


def wlogit(Z, y, w, lam, prior=None):
    """weighted logistic, ridge toward `prior` (slopes; 0 without one)"""
    A = np.hstack([np.ones((len(Z), 1)), Z]); k = A.shape[1]; pr = np.zeros(k)
    if prior is not None: pr[1:] = prior
    P = np.eye(k) * lam; P[0, 0] = 1e-3; b = pr.copy(); m = np.average(y, weights=w); b[0] = math.log(max(m, 1e-4) / max(1 - m, 1e-4)); pr[0] = 0
    for _ in range(60):
        p = sig(A @ b); g = A.T @ (w * (p - y)) + P @ (b - pr); H = (A * (w * np.maximum(p * (1 - p), 1e-9))[:, None]).T @ A + P
        s = np.linalg.solve(H, g); s *= min(1, 2 / max(1e-12, np.abs(s).max())); b -= s
        if np.abs(s).max() < 1e-7: break
    return b


def cond(Q):
    """cumulative odds (n x 4) -> (weight, target) a rung"""
    out = []
    for j in range(4):
        pv = Q[:, j - 1] if j else np.ones(len(Q)); out.append((pv, np.where(pv > 1e-9, Q[:, j] / np.maximum(pv, 1e-9), 0)))
    return out


def ladder(X, Q, lam, clip=4, pool=None):
    std = F.Std(X, clip); Z = std(X); C = cond(Q); lam = lam if isinstance(lam, (list, tuple)) else [lam] * 4; ws = []
    pr = None
    if pool is not None:      # shared slopes: every rung stacked with its own intercept
        ZZ = np.vstack([Z] * 4); I = np.zeros((len(ZZ), 4)); n = len(Z)
        for j in range(4): I[j * n:(j + 1) * n, j] = 1
        w = np.concatenate([c[0] for c in C]); y = np.concatenate([c[1] for c in C]); on = w > 1e-6
        pr = wlogit(np.hstack([I[:, 1:] * 10, ZZ])[on], y[on], w[on], 3.0)[4:]
    for j, (w, y) in enumerate(C):
        on = w > 1e-6
        l = lam[j] * max(1.0, w.sum() / 1000)
        ws.append(wlogit(Z[on], y[on], w[on], l if pool is None else pool * max(1.0, w.sum() / 1000), pr))
    return {'std': std, 'idx': list(range(X.shape[1])), 'w': ws}


hardQ = lambda y: np.column_stack([(np.asarray(y) >= t).astype(float) for t in T])


def slot_odds(pl):
    """pl: training players {'y','pick','games','agd'} -> function(players) -> n x 4 odds"""
    dr = [p for p in pl if p['pick']]; X = lambda ps: np.array([[-math.log(p['pick']), p['agd']] for p in ps], float)
    m = ladder(X(dr), hardQ([p['y'] for p in dr]), 1.0, None)
    ud = [p for p in pl if not p['pick'] and p['games']]; u = hardQ([p['y'] for p in ud]).mean(0)
    def f(ps):
        Q = np.zeros((len(ps), 4)); i = [k for k, p in enumerate(ps) if p['pick']]
        if i: Q[i] = F.predict(m, X([ps[k] for k in i]))[1]
        for k, p in enumerate(ps):
            if not p['pick'] and p['games']: Q[k] = u
        return Q
    return f


def load():
    P = pickle.load(gzip.open('/tmp/cbb_audit_rows.pkl.gz', 'rb'))['pre']
    cs = {c['pid']: c for c in json.load(open(os.path.join(D.CACHE, 'careers.json')))}
    for r in P:
        c = cs[r['pid']]; n = c['nba']; a = D.age_on(D.dob_est(c.get('dob'), c['seasons']), c['last'], 6, 25)
        r['games'] = n['games']; r['pick'] = n['pick']; r['agd'] = a if a else 22.0
        r['hard'] = r['year'] in F.TRAIN and r['last'] <= 2020; r['soft'] = r['year'] >= 2017 and 2017 <= r['last'] <= 2025
    ranks, sch = F.june_ranks(), F.june_schools(); import names as N; from collections import Counter
    seen = Counter((r['year'], D.norm(r['name'])) for r in P)
    for r in P:
        k = (r['year'], D.norm(r['name'])); v = ranks.get(k)
        if v is not None and seen[k] > 1 and not any(N.same_team(r['team'], x) for x in sch.get(k, ())): v = None
        r['lr'] = v if v is not None else F.CONS_FILL
    return P


def players(P):
    s = {}
    for r in P: s[r['pid']] = r
    return list(s.values())


def grade(P, arm, extra=None, train=lambda r: True, folds=range(NF), pool=None):
    """class-held-out score for every row under an arm ('base','S1','S2','P1','S1P1')"""
    surr = arm.startswith('S'); E = np.zeros(len(P)); PL = players(P); cls = np.array([r['cls'] for r in P])
    for k in folds:
        so = slot_odds([p for p in PL if p['cls'] != k and p['last'] <= 2020 and p['last'] >= 2009 and train(p)]) if surr else None
        for grp in (True, False):
            mod = FIT['models']['newcomer' if grp else 'returner']; cols = mod['kept'] + (extra or {}).get(grp, [])
            tr = [r for r in P if r['new'] == grp and r['cls'] != k and train(r) and (r['hard'] or (surr and r['soft']))]
            ix = [i for i, r in enumerate(P) if r['new'] == grp and r['cls'] == k]
            Q = hardQ([r['y'] for r in tr])
            if surr:
                S = so(tr); sf = np.array([not r['hard'] for r in tr]); Q[sf] = S[sf]
                if arm.startswith('S2'): Q[~sf] = .5 * Q[~sf] + .5 * S[~sf]
            m = ladder(F.matrix(tr, cols), Q, mod['lam'], pool=pool if arm.endswith('P1') else None)
            E[ix] = F.predict(m, F.matrix([P[i] for i in ix], cols))[2]
    return E


def evaluate(P, scores):
    """{arm: E} -> mapped headlines and losses on both readings"""
    cls = np.array([r['cls'] for r in P]); yr = np.array([r['year'] for r in P]); tr = np.array([r['hard'] for r in P]); y = np.array([r['y'] for r in P], float)
    yo = np.array([r['y'] if r['year'] <= 2016 else (r['yh'] if r['yh'] is not None else np.nan) for r in P], float)
    use = (yr >= 2009) & (yr <= 2020) & ~np.isnan(yo); lr = np.array([r['lr'] for r in P]); lam = FIT['boards']['withBoards']['lam']
    H = {}
    for a, E in scores.items():
        s2 = np.zeros(len(P)); h1 = np.zeros(len(P)); h2 = np.zeros(len(P)); X = np.column_stack([E, lr])
        for k in range(NF):
            t = use & (cls != k); te = cls == k
            s2[:] = np.where(te, F.predict(ladder(X[t], hardQ(yo[t]), lam, None), X)[2], s2)
        for k in range(NF):
            t = use & (cls != k); te = cls == k
            h1[te] = DD.apply_map(DD.calmap(E[t], yo[t]), E[te]); h2[te] = DD.apply_map(DD.calmap(s2[t], yo[t]), s2[te])
        H[a] = {'pre': h1, 'june': h2, 'sj': s2, 'E': E}
    return H, yo, yr


tstat = lambda d: float(np.mean(d) / (np.std(d, ddof=1) / math.sqrt(len(d))))


def compare(H, yo, yr, a, b='base', years=range(2010, 2021), tops=(300, 100, 25)):
    out = {}
    for rd, sc in (('pre', 'E'), ('june', 'sj')):
        for n in tops:
            d = []; lv = []
            for Y in years:
                ix = np.where((yr == Y) & ~np.isnan(yo))[0]
                u = np.union1d(ix[np.argsort(-H[b][sc][ix], kind='stable')[:n]], ix[np.argsort(-H[a][sc][ix], kind='stable')[:n]])
                l0, l1 = (H[b][rd][u] - yo[u]) ** 2, (H[a][rd][u] - yo[u]) ** 2; d.append(float((l1 - l0).mean())); lv.append((l0.mean(), l1.mean()))
            d = np.array(d); o = {'mse': [round(float(x), 2) for x in np.mean(lv, 0)], 't': round(tstat(d), 2), 'wins': int((d < 0).sum()), 'n': len(d), 'by': [round(x, 2) for x in d]}
            f = d[[Y >= 2017 for Y in years]]
            if 1 < len(f) < len(d): o['fwd'] = [round(float(f.mean()), 2), round(tstat(f), 2)]
            top = {}
            for q in (a, b):
                top[q] = round(float(np.mean([yo[i[np.argsort(-H[q][sc][i], kind='stable')[:n]]].mean() for Y in years for i in [np.where((yr == Y) & ~np.isnan(yo))[0]]])), 2)
            o['realized'] = [top[b], top[a]]
            out[f'{rd} top{n}'] = o
    return out


def show(R):
    for k, o in R.items(): print(f"  {k:12s} mse {o['mse']} t {o['t']:+.2f} {o['wins']}/{o['n']} fwd {o.get('fwd')} realized {o['realized']}")


if __name__ == '__main__':
    P = load(); print(len(P), 'rows; hard', sum(r['hard'] for r in P), 'soft', sum(r['soft'] and not r['hard'] for r in P), flush=True)
    from multiprocessing import Pool
    jobs = [('base', None), ('S1', None), ('S2', None)] + [(a, g) for a in ('P1', 'S1P1') for g in (3, 30, 300)]
    os.environ['OMP_NUM_THREADS'] = '1'
    global run
    def run(j): return grade(P, j[0], pool=j[1])
    with Pool(4) as p: res = dict(zip(jobs, p.map(run, jobs, chunksize=1)))
    pickle.dump(res, open('/tmp/core_scores.pkl', 'wb'))
    scores = {a if g is None else f'{a}@{g}': e for (a, g), e in res.items()}
    H, yo, yr = evaluate(P, scores); OUT = {}
    for a in scores:
        if a == 'base': continue
        print(a); OUT[a] = compare(H, yo, yr, a); show(OUT[a])
    json.dump(OUT, open(os.path.join(HERE, 'core.json'), 'w'), indent=1)
