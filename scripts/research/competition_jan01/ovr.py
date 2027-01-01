#!/usr/bin/env python3
"""Competition terms in CFB college OVR (prereg.md). Reuses college_ovr_jan01/cfb.py (rows, A3, A4).
    python3 scripts/research/competition_jan01/ovr.py  -> res_ovr.json"""
import importlib.util, json, math, os
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sp = importlib.util.spec_from_file_location('c', os.path.join(HERE, '..', 'college_ovr_jan01', 'cfb.py'))
c = importlib.util.module_from_spec(sp); sp.loader.exec_module(c)
J, R, D, PAIRS, GRP, BAR = c.J, c.R, c.D, c.PAIRS, c.GRP, c.BAR
SRS = {int(y): t for y, t in J['SRS'].items()}

# ---- conference labels and schedules
CONF = defaultdict(dict)
for r in J['rows']: CONF[r['season']][r['tid']] = r['raw']['conf']
OPP = defaultdict(lambda: defaultdict(list))   # OPP[y][tid] = opponent ids
for y, G in J['GAMES'].items():
    for g in G: OPP[int(y)][g['h']].append(g['a']); OPP[int(y)][g['a']].append(g['h'])


def sched(tid, y, rate_y):
    """mean rate_y SRS of tid's FBS opponents in season y"""
    xs = [SRS[rate_y][o] for o in OPP[y].get(tid, []) if o in SRS[rate_y]]
    return float(np.mean(xs)) if xs else None


def confm(tid, y, rate_y):
    cf = CONF[y].get(tid)
    if cf is None or cf == 'IND (FBS)': return sched(tid, y, rate_y)
    xs = [SRS[rate_y][t] for t, k in CONF[y].items() if k == cf and t in SRS[rate_y]]
    return float(np.mean(xs)) if xs else None


def last_tid(pid, n):
    for k in range(3):
        r = R.get(n - k, {}).get(pid)
        if r: return r['tid'], n - k
    return None, None


OD = json.load(open(os.path.join(c.ROOT, 'scripts', '.cache', 'cfb', 'opp_difficulty.json')))
FAMOF = {'QB': 'pass', 'RB': 'rush', 'WR': 'rec', 'TE': 'rec', 'EDGE': 'sack', 'DL': 'sack', 'LB': 'ypp', 'CB': 'ypp', 'S': 'ypp'}


def oppd(pid, n):
    """round 2: own game-by-game difficulty in season n's last graded season; next season's schedule on season-n allowances"""
    g = pid.split('|')[1]; fam = FAMOF.get(g)
    if not fam: return None, None, False
    t0, y0 = last_tid(pid, n)
    x0 = None
    if t0:
        d = OD['ovr'].get(f"{y0}|{t0}|{c.names.key(R[y0][pid]['name'])}", {}).get(fam)
        x0 = d[0] if d else None
    t1 = R[n + 1][pid]['tid'] if pid in R.get(n + 1, {}) else None
    tz = OD['teamz'].get(str(n), {})
    xs = [tz[o][fam] for o in OPP[n + 1].get(t1, []) if o in tz] if t1 else []
    return x0, (float(np.mean(xs)) if xs else None), t0 != t1


def ctx(pid, n, kind):
    """(X_n, X_n+1) for a season-n row, None where unknown"""
    if kind == 'O': return oppd(pid, n)
    fn = sched if kind == 'S' else confm
    t0, y0 = last_tid(pid, n)
    x0 = fn(t0, y0, y0) if t0 else None
    t1 = R[n + 1][pid]['tid'] if pid in R.get(n + 1, {}) else None
    x1 = fn(t1, n + 1, n) if t1 else None          # next schedule / conference at last season's ratings
    return x0, x1, t0 != t1


MEAN = {}
for kind in 'SCO':
    xs = [v for n in PAIRS for pid, g, tv, w, f in D[n] for v in ctx(pid, n, kind)[:2] if v is not None]
    MEAN[kind] = float(np.mean(xs))


def design(f, g, K, x0, x1, kind):
    b = c.design(f, g, K, 3)
    m = MEAN[kind]
    return b + [0.0 if x0 is None else x0 - m, 0.0 if x1 is None else x1 - m]


def fit(train, kind):
    """K by inner leave-one-pair-out as cfb.py, coefficients by position group"""
    def coefs(rows, K):
        by = defaultdict(lambda: ([], [], []))
        for pid, g, tv, w, f, x0, x1 in rows:
            if f['S'] <= 0: continue
            X, Y, Wt = by[GRP[g]]; X.append(design(f, g, K, x0, x1, kind)); Y.append((tv - c.CWAR_V[g]) / c.SAV_W[g]); Wt.append(w * c.SAV_W[g] ** 2)
        allr = [list(z) for z in zip(*[(x, y, w) for b in by.values() for x, y, w in zip(*b)])]
        pooled = c.wls(*allr)
        return {k: (c.wls(*b) if len(b[0]) >= 150 else pooled) for k, b in by.items()} | {'_': pooled}
    def err(rows, K, cf):
        return sum(w * (c.v(g, float(np.dot(cf.get(GRP[g], cf['_']), design(f, g, K, x0, x1, kind)))) - tv) ** 2
                   for pid, g, tv, w, f, x0, x1 in rows if f['S'] > 0)
    ns = sorted(train)
    K = min(c.KS, key=lambda K: sum(err(train[h], K, coefs([r for m in ns if m != h for r in train[m]], K)) for h in ns))
    return K, coefs([r for m in ns for r in train[m]], K)


def rows_of(kind):
    return {n: [(pid, g, tv, w, f) + ctx(pid, n, kind)[:2] for pid, g, tv, w, f in D[n]] for n in PAIRS}


A4 = {n: c.a4_pred(n)[0] for n in PAIRS}
A3 = {n: c.arm_pred(n, 3)[0] for n in PAIRS}


def base_fn(n, neutral=True):
    return lambda pid, g, f: (A3[n] if f['S'] > 0 else A4[n])(pid, g, f)


def arm_fns(kind):
    X = rows_of(kind); out = {}
    for n in PAIRS:
        K, cf = fit({m: X[m] for m in PAIRS if m != n}, kind)
        cx = {pid: ctx(pid, n, kind) for pid, *_ in D[n]}
        def raw(pid, g, f, K=K, cf=cf, n=n, cx=cx):
            if f['S'] <= 0: return A4[n](pid, g, f)
            x0, x1 = cx.get(pid, ctx(pid, n, kind))[:2]
            return float(np.dot(cf.get(GRP[g], cf['_']), design(f, g, K, x0, x1, kind)))
        def neu(pid, g, f, K=K, cf=cf, n=n, cx=cx):
            if f['S'] <= 0: return A4[n](pid, g, f)
            x0 = cx.get(pid, ctx(pid, n, kind))[0]
            return float(np.dot(cf.get(GRP[g], cf['_']), design(f, g, K, x0, MEAN[kind], kind)))
        out[n] = (raw, neu, K, {k: [round(float(x), 3) for x in b] for k, b in cf.items()})
    return out


# ---- team test: next SRS ~ a x summed rate + s x season-n SRS, held out by pair
def team_rows(n, fn):
    by = defaultdict(float)
    for pid, r in R[n + 1].items():
        g = r['pos']
        if g not in c.P7: continue
        by[r['tid']] += c.v(g, fn(pid, g, c.feats(pid, n))) * r['e']
    nx, pr = SRS[n + 1], SRS[n]
    ts = [t for t in by if t in nx and t in pr]
    M = np.array([[by[t], pr[t], nx[t]] for t in ts]); M -= M.mean(0)
    return M


def team_err(fns):
    rows = {n: team_rows(n, fns[n]) for n in PAIRS}; out = {}
    for h in PAIRS:
        tr = np.vstack([rows[m] for m in PAIRS if m != h])
        b = np.linalg.lstsq(tr[:, :2], tr[:, 2], rcond=None)[0]
        out[h] = [(float((y - x @ b) ** 2), 1.0, None) for *x, y in [(r[0], r[1], r[2]) for r in rows[h]] for x in [np.array(x)]]
    return out


def player_err(fns, only=None):
    out = {}
    for n in PAIRS:
        fn = fns[n]
        out[n] = [(w * (c.v(g, fn(pid, g, f)) - tv) ** 2, w, pid) for pid, g, tv, w, f in D[n] if only is None or only(n, pid, f)]
    return out


if __name__ == '__main__':
    mover = lambda n, pid, f: f['S'] > 0 and ctx(pid, n, 'S')[2]
    bf = {n: base_fn(n) for n in PAIRS}
    bt, bp, bm = team_err(bf), player_err(bf), player_err(bf, mover)
    res = {'bar': BAR, 'mean': MEAN, 'movers': sum(len(v) for v in bm.values())}
    print('movers', res['movers'])
    for kind in 'SCO':
        F = arm_fns(kind)
        t = c.paired(bt, team_err({n: F[n][1] for n in PAIRS}))
        p = c.paired(bp, player_err({n: F[n][0] for n in PAIRS}))
        mv = c.paired(bm, player_err({n: F[n][0] for n in PAIRS}, mover))
        ok = t['t'] <= -BAR and int(t['pairs'].split('/')[0]) >= 4 and p['t'] < 1
        res[kind] = dict(team=t, player=p, movers=mv, passed=ok, K={n: F[n][2] for n in PAIRS}, coef=F[PAIRS[-1]][3])
        print(kind, 'team', t, '\n  player', p, '\n  movers', mv, '\n  coef', F[PAIRS[-1]][3], 'pass' if ok else 'fail')
    json.dump(res, open(os.path.join(HERE, 'res_ovr.json'), 'w'), indent=1, default=str)
