#!/usr/bin/env python3
"""College OVR, CFB (prereg.md). Rows: node scripts/research/metric_audit_nov24/cfb/export.mjs (PFN 2019-25, no 2026).
    python3 scripts/research/college_ovr_jan01/cfb.py   -> res_cfb.json"""
import gzip, json, math, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import names  # noqa: E402

J = json.load(open(os.path.join(ROOT, 'scripts', '.cache', 'av', 'metric_audit_cfb.json')))
assert all(r['season'] <= 2025 for r in J['rows']), 'lockbox'
CWAR_V, SAV_W = J['CWAR_V'], J['SAV_W']
STARTERS = {'QB': 1, 'RB': 1, 'WR': 3, 'TE': 1, 'OL': 5, 'EDGE': 2, 'DL': 2, 'LB': 2, 'CB': 3, 'S': 2}
P7 = ['QB', 'RB', 'WR', 'TE', 'EDGE', 'DL', 'LB']
LATE = {'OL', 'CB', 'S'}
GRP = {'QB': 'QB', 'RB': 'skill', 'WR': 'skill', 'TE': 'skill', 'OL': 'front', 'EDGE': 'front', 'DL': 'front', 'LB': 'back', 'CB': 'back', 'S': 'back'}
PAIRS = list(range(2019, 2025)); W = (1.0, .7, .5); KS = (.25, .5, 1, 1.5, 2, 3)
PACK_POS = {'QB': {'QB'}, 'RB': {'RB', 'APB', 'ATH'}, 'WR': {'WR', 'ATH'}, 'TE': {'TE'}, 'OL': {'OT', 'IOL', 'OG', 'OC', 'OL'},
            'EDGE': {'EDGE', 'DE', 'OLB', 'WDE', 'SDE'}, 'DL': {'DL', 'DT', 'DE', 'SDE'}, 'LB': {'LB', 'ILB', 'OLB'},
            'CB': {'CB', 'DB', 'ATH'}, 'S': {'S', 'DB', 'ATH'}}
BAR = json.load(open(os.path.join(ROOT, 'data', 'gate_bar_research.json')))['bar']['t']

# ---- rows: R[y][pid] = {z, e, tid, name, pos} (pid = PFN id | pos; a player graded twice keeps the larger share)
R = defaultdict(dict)
for r in J['rows']:
    if r.get('z') is None: continue
    pid = r['id'] + '|' + r['pos']
    if pid in R[r['season']] and R[r['season']][pid]['e'] >= r['sh']: continue
    R[r['season']][pid] = dict(z=r['z'], e=r['sh'], tid=r['tid'], name=r['name'], pos=r['pos'])

# ---- HS pack: class year and index, joined by name key + school, else a unique name in the last six classes
P = json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'arkstars_hist_cfb.json.gz')))
C = P['cols']; iN, iP, iT, iL, iI = (C.index(k) for k in ('name', 'pos', 'tid', 'later', 'ind'))
HS = defaultdict(list)
for cl, rows in P['classes'].items():
    for x in rows:
        if x[iI] is None: continue
        tids = {str(x[iT])} | {str(t) for t in (x[iL] or []) if not isinstance(t, (list, dict))} | {str(t[0]) for t in (x[iL] or []) if isinstance(t, list) and t}
        HS[names.key(x[iN])].append(dict(cl=int(cl), ind=float(x[iI]), tids=tids, pos=str(x[iP] or '').split('-')[0]))
HSJ = {}


def hs(pid, y):
    """(class, index) or None; cached on the PFN id"""
    if pid in HSJ: return HSJ[pid]
    seen = [R[s][pid] for s in sorted(R) if pid in R[s]]
    c = [h for h in HS.get(names.key(seen[0]['name']), []) if h['cl'] <= min(s for s in R if pid in R[s])]
    tids = {r['tid'] for r in seen}
    m = [h for h in c if h['tids'] & tids]
    if len(m) != 1:
        first = min(s for s in R if pid in R[s])
        m = [h for h in c if first - 6 < h['cl'] <= first and (h['pos'] in PACK_POS[seen[0]['pos']] or not h['pos'])] if not m else m
    HSJ[pid] = (m[0]['cl'], m[0]['ind']) if len(m) == 1 else None
    return HSJ[pid]


def v(g, z): return CWAR_V[g] + SAV_W[g] * z


# centre HS index within position on graded players (all seasons: a fixed recentre, no outcome read)
IND_M = {}
for g in STARTERS:
    xs = [hs(p, y)[1] for y in R for p, r in R[y].items() if r['pos'] == g and hs(p, y)]
    IND_M[g] = float(np.mean(xs)) if xs else 0.0


def feats(pid, n):
    """season-n inputs for pid: S = sum w e, Z = sum w e z, years, centred index (None where unknown)"""
    S = Z = 0.0
    for k, w in enumerate(W):
        r = R.get(n - k, {}).get(pid)
        if r: S += w * r['e']; Z += w * r['e'] * r['z']
    h = hs(pid, n); g = pid.split('|')[1]
    return dict(S=S, Z=Z, yrs=(n - h[0] + 1) if h else None, ind=(h[1] - IND_M[g]) if h else None, zn=R[n][pid]['z'] if pid in R.get(n, {}) else None)


def pairs_of(n):
    """players graded in n+1 at share .4+: (pid, pos, target v, weight, season-n features)"""
    out = []
    for pid, r in R.get(n + 1, {}).items():
        if r['e'] < .4 or (r['pos'] in LATE and n < 2024): continue   # OL / CB / S have no season-n line before 2024
        out.append((pid, r['pos'], v(r['pos'], r['z']), r['e'], feats(pid, n)))
    return out


D = {n: pairs_of(n) for n in PAIRS}


def lowfill(n):
    """B0 fill: mean z of graded players with share under .75 in season n, by position (PFN grades qualified players only,
    so under .25 holds almost nobody; .75 is the bottom tenth)"""
    by = defaultdict(list)
    for r in R[n].values():
        if r['e'] < .75: by[r['pos']].append(r['z'])
    allz = [z for l in by.values() for z in l]
    return {g: float(np.mean(l)) for g, l in by.items()}, float(np.mean(allz))


def wls(X, y, w):
    X, y, w = np.array(X, float), np.array(y, float), np.array(w, float)
    A = X.T @ (X * w[:, None]) + 1e-6 * np.eye(X.shape[1]); return np.linalg.solve(A, X.T @ (y * w))


# ---- models: predict next z for one row; fit(train rows) -> params
def base_pred(n):
    gf, af = lowfill(n)
    return lambda pid, g, f: f['zn'] if f['zn'] is not None else gf.get(g, af)


def zstar(f, K): return f['Z'] / (f['S'] + K) if f['S'] > 0 else 0.0


def design(f, g, K, arm):
    x = [1.0, zstar(f, K)]
    if arm >= 2: x.append(0.0 if f['yrs'] is None else min(5, f['yrs']) - 2.5)
    if arm >= 3: x.append(0.0 if f['ind'] is None else f['ind'] * K / (f['S'] + K))
    return x


def fit_arm(train, arm):
    """pick K on the training pairs (inner leave-one-pair-out), then slopes by position group on all training pairs"""
    def coefs(rows, K):
        by = defaultdict(lambda: ([], [], []))
        for pid, g, tv, w, f in rows:
            if f['S'] <= 0: continue
            X, Y, Wt = by[GRP[g]]; X.append(design(f, g, K, arm)); Y.append((tv - CWAR_V[g]) / SAV_W[g]); Wt.append(w * SAV_W[g] ** 2)
        allX = [x for b in by.values() for x in b[0]]; allY = [y for b in by.values() for y in b[1]]; allW = [w for b in by.values() for w in b[2]]
        pooled = wls(allX, allY, allW)
        return {k: (wls(*b) if len(b[0]) >= 150 else pooled) for k, b in by.items()} | {'_': pooled}
    def err(rows, K, cf):
        se = 0.0
        for pid, g, tv, w, f in rows:
            if f['S'] <= 0: continue
            b = cf.get(GRP[g], cf['_']); se += w * (v(g, float(np.dot(b, design(f, g, K, arm)))) - tv) ** 2
        return se
    ns = sorted(train)
    K = min(KS, key=lambda K: sum(err(train[h], K, coefs([r for m in ns if m != h for r in train[m]], K)) for h in ns))
    return K, coefs([r for m in ns for r in train[m]], K)


def arm_pred(n, arm):
    train = {m: D[m] for m in PAIRS if m != n}
    K, cf = fit_arm(train, arm)
    gf, af = lowfill(n)
    def pr(pid, g, f):
        if f['S'] <= 0: return gf.get(g, af)
        return float(np.dot(cf.get(GRP[g], cf['_']), design(f, g, K, arm)))
    return pr, K, cf


def a4_pred(n):
    """low-visibility fill: first graded season z on (1, ind, yrs) by position group, training pairs"""
    by = defaultdict(lambda: ([], [], []))
    for m in PAIRS:
        if m == n: continue
        for pid, g, tv, w, f in D[m]:
            if f['S'] > 0: continue
            X, Y, Wt = by[GRP[g]]
            X.append([1.0, 0.0 if f['ind'] is None else f['ind'], 0.0 if f['yrs'] is None else min(5, f['yrs']) - 2.5, 1.0 if f['ind'] is None else 0.0])
            Y.append((tv - CWAR_V[g]) / SAV_W[g]); Wt.append(w * SAV_W[g] ** 2)
    cf = {k: wls(*b) for k, b in by.items()}
    return lambda pid, g, f: float(np.dot(cf[GRP[g]], [1.0, 0.0 if f['ind'] is None else f['ind'], 0.0 if f['yrs'] is None else min(5, f['yrs']) - 2.5, 1.0 if f['ind'] is None else 0.0])), cf


def score(predfor, only=None):
    """predfor(n) -> fn; per pair list of (weighted sq err, w); only(f) filters rows"""
    out = {}
    for n in PAIRS:
        fn = predfor(n)
        out[n] = [(w * (v(g, fn(pid, g, f)) - tv) ** 2, w, pid) for pid, g, tv, w, f in D[n] if (only is None or only(f))]
    return out


def paired(a, b):
    d = [y[0] - x[0] for n in a for x, y in zip(a[n], b[n])]
    t = float(np.mean(d) / (np.std(d, ddof=1) / math.sqrt(len(d))))
    better = sum(sum(y[0] for y in b[n]) < sum(x[0] for x in a[n]) for n in a)
    wm = lambda s: sum(x[0] for n in s for x in s[n]) / sum(x[1] for n in s for x in s[n])
    return dict(base=round(wm(a), 4), cand=round(wm(b), 4), t=round(t, 2), pairs=f'{better}/{len(a)}', n=len(d))


# ---- team guard: next-season SRS from predicted rate x next exposure, slope held out by pair
def team_rows(n, fn):
    X, Y = [], []
    by = defaultdict(float)
    for pid, r in R[n + 1].items():
        g = r['pos']
        if g not in P7: continue
        f = feats(pid, n); by[r['tid']] += v(g, fn(pid, g, f)) * r['e']
    srs = J['SRS'][str(n + 1)]
    ts = [t for t in by if t in srs]
    mx, my = np.mean([by[t] for t in ts]), np.mean([srs[t] for t in ts])
    return [(by[t] - mx, srs[t] - my) for t in ts]


def team_err(predfor):
    rows = {n: team_rows(n, predfor(n)) for n in PAIRS}; out = {}
    for h in PAIRS:
        tr = [r for m in PAIRS if m != h for r in rows[m]]
        b = sum(x * y for x, y in tr) / sum(x * x for x, y in tr)
        out[h] = [((y - b * x) ** 2, 1.0, None) for x, y in rows[h]]
    return out


def r2of(e):
    return None


if __name__ == '__main__':
    res = {'bar': BAR, 'rows': {n: len(D[n]) for n in PAIRS}, 'hsJoin': round(sum(1 for n in PAIRS for p in D[n] if p[4]['ind'] is not None) / sum(len(D[n]) for n in PAIRS), 3)}
    print('rows', res['rows'], 'hs join', res['hsJoin'])
    base = score(base_pred); tb = team_err(base_pred)
    cur, cur_t, cur_arm, armK = base, tb, 0, {}
    for arm in (1, 2, 3):
        cache = {n: arm_pred(n, arm) for n in PAIRS}
        pf = lambda n, c=cache: c[n][0]
        s = score(pf); t = team_err(pf)
        p = paired(cur, s); pt = paired(cur_t, t)
        ok = p['t'] <= -BAR and int(p['pairs'].split('/')[0]) >= 4 and pt['t'] < 1
        res[f'A{arm}'] = dict(player=p, team=pt, K={n: cache[n][1] for n in PAIRS}, vsBase=paired(base, s), passed=ok,
                              coef={g: [round(float(x), 3) for x in b] for g, b in cache[PAIRS[-1]][2].items()})
        print(f'A{arm}', p, 'team', pt, 'pass' if ok else 'fail')
        if ok: cur, cur_t, cur_arm = s, t, arm
    res['kept'] = cur_arm
    # A4 on low-visibility players only, against the B0 fill
    low = lambda f: f['S'] <= 0
    a4 = {n: a4_pred(n) for n in PAIRS}
    b0l = score(base_pred, low); a4l = score(lambda n: a4[n][0], low)
    p = paired(b0l, a4l)
    res['A4'] = dict(player=p, passed=p['t'] <= -BAR and int(p['pairs'].split('/')[0]) >= 4,
                     coef={g: [round(float(x), 3) for x in b] for g, b in a4[PAIRS[-1]][1].items()})
    print('A4', p)
    # the served form: the kept arm, A4 for players with no graded season; weighted r (pooled and within position) and
    # the calibration slope of next season's rate on the prediction, all held out by pair
    arm = cur_arm or 3
    fin = {n: (arm_pred(n, arm)[0], a4[n][0]) for n in PAIRS}
    ff = lambda n: (lambda pid, g, f: (fin[n][0] if f['S'] > 0 else fin[n][1])(pid, g, f))
    def rd(pf):
        P_, T_, W_, G_ = [], [], [], []
        for n in PAIRS:
            fn = pf(n)
            for pid, g, tv, w, f in D[n]: P_.append(v(g, fn(pid, g, f))); T_.append(tv); W_.append(w); G_.append(g)
        P_, T_, W_ = np.array(P_), np.array(T_), np.array(W_)
        wc = lambda a, b: float(np.cov(a, b, aweights=W_)[0, 1] / math.sqrt(np.cov(a, a, aweights=W_)[0, 1] * np.cov(b, b, aweights=W_)[0, 1]))
        dP, dT = P_.copy(), T_.copy()
        for g in set(G_):
            ix = np.array([x == g for x in G_]); dP[ix] -= np.average(P_[ix], weights=W_[ix]); dT[ix] -= np.average(T_[ix], weights=W_[ix])
        slope = float(np.cov(dP, dT, aweights=W_)[0, 1] / np.cov(dP, dP, aweights=W_)[0, 1])
        return dict(r=round(wc(P_, T_), 4), rWithinPos=round(wc(dP, dT), 4), calSlope=round(slope, 3))
    fs = score(ff); res['served'] = dict(arm=arm, vsBase=paired(base, fs), team=paired(tb, team_err(ff)), base=rd(base_pred), model=rd(ff))
    print('served', res['served'])
    json.dump(res, open(os.path.join(HERE, 'res_cfb.json'), 'w'), indent=1, default=str)
    if '--ship' in sys.argv:        # the served fit: every pair (K by leave-one-pair-out on all six), read by scripts/cfb_ovr.py
        K, cf = fit_arm(D, arm)
        allf = {}
        by = defaultdict(lambda: ([], [], []))
        for m in PAIRS:
            for pid, g, tv, w, f in D[m]:
                if f['S'] > 0: continue
                X, Y, Wt = by[GRP[g]]
                X.append([1.0, 0.0 if f['ind'] is None else f['ind'], 0.0 if f['yrs'] is None else min(5, f['yrs']) - 2.5, 1.0 if f['ind'] is None else 0.0])
                Y.append((tv - CWAR_V[g]) / SAV_W[g]); Wt.append(w * SAV_W[g] ** 2)
        a4c = {k: [round(float(x), 4) for x in wls(*b)] for k, b in by.items()}
        fit = {'_': 'scripts/research/college_ovr_jan01/cfb.py --ship (prereg.md): next season college WAR rate from seasons n, n-1, n-2, '
                    'years in college and HS index; players with no graded season from index and years', 'asof': '2027-01-01',
               'W': W, 'K': K, 'grp': GRP, 'coef': {g: [round(float(x), 4) for x in b] for g, b in cf.items()}, 'low': a4c,
               'indMean': {g: round(m, 3) for g, m in IND_M.items()}, 'CWAR_V': CWAR_V, 'SAV_W': SAV_W,
               'test': {'served': res['served'], 'A4': res['A4']['player'], 'bar': BAR}}
        json.dump(fit, open(os.path.join(ROOT, 'data', 'cfb_ovr_fit.json'), 'w'), indent=1, default=str)
        print('wrote data/cfb_ovr_fit.json K', K)
