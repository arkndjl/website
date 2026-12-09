#!/usr/bin/env python3
"""Shared scoring for the ARK Rankings against public ratings, NBA / CFB / NHL / NFL (prereg.md; the CBB study is
scripts/research/cbb_vs_public_dec09/massey.py and this follows it).

Every system is a list of dated snapshots, {team: value} or {team: rank}. A game reads the latest snapshot a system
had out before it. A rank becomes a rating on one shared curve (the normal quantile of its place among the teams
ranked that day; ties share the mean place), the game's margin is a x (home - away) + b x home field, a and b fit for
each system on every season but the one scored. Ours goes through the same curve from its own ranks.
"""
import json, math, os
from collections import defaultdict
from statistics import NormalDist
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
OUT = os.path.join(ROOT, 'data', 'rank_vs_public_research.json')
CA = os.path.join(ROOT, 'scripts', '.cache', 'vs_public'); os.makedirs(CA, exist_ok=True)
ND = NormalDist()


def to_ranks(vals, higher=True):
    """{team: value} -> {team: rank}, ties at the mean of the places they cover"""
    it = sorted(vals.items(), key=lambda kv: -kv[1] if higher else kv[1]); out = {}; i = 0
    while i < len(it):
        j = i
        while j + 1 < len(it) and it[j + 1][1] == it[i][1]:
            j += 1
        for k in range(i, j + 1):
            out[it[k][0]] = (i + j) / 2 + 1
        i = j + 1
    return out


def fill_poll(top, teams):
    """a poll ranks some teams (1..k, receiving votes after them); every other team shares the mean place of the rest"""
    out = dict(top); rest = [t for t in teams if t not in out]; k = len(out)
    for t in rest:
        out[t] = k + (len(rest) + 1) / 2
    return out


class System:
    """snaps: {season: [(key, {team: rank})]}, key compared with the game's `clock` field ('day' or 'ts'); a
    snapshot counts for games whose field is >= its key"""
    def __init__(self, label, clock='day', pub=True):
        self.label, self.clock, self.pub = label, clock, pub; self.snaps = defaultdict(list); self.vals = defaultdict(list)

    def add(self, S, key, ranks=None, vals=None, higher=True):
        if vals is not None:
            if len(vals) < 2:
                return
            ranks = to_ranks(vals, higher); self.vals[S].append((key, vals if higher else {t: -v for t, v in vals.items()}))
        if ranks and len(ranks) >= 2:
            self.snaps[S].append((key, ranks))

    def read(self, G, value=False):
        src = self.vals if value else self.snaps
        z = np.full(len(G), np.nan); cur = {}
        for S in src:
            src[S].sort(key=lambda x: x[0])
        for i, g in enumerate(G):
            L = src.get(g['S'])
            if not L:
                continue
            k = g[self.clock]; lo, hi = 0, len(L)
            while lo < hi:
                mid = (lo + hi) // 2
                if L[mid][0] <= k:
                    lo = mid + 1
                else:
                    hi = mid
            if not lo:
                continue
            d = L[lo - 1][1]; a, b = d.get(g['h']), d.get(g['a'])
            if a is None or b is None:
                continue
            if value:
                ck = (g['S'], lo - 1)
                if ck not in cur:
                    v = np.array(list(d.values()), float); cur[ck] = float(v.std()) or 1.0
                z[i] = (a - b) / cur[ck]
            else:
                n = len(d); z[i] = ND.inv_cdf(1 - (a - .5) / n) - ND.inv_cdf(1 - (b - .5) / n)
        return z


def ct(d, day):
    """t of a mean paired difference, clustered by day"""
    by = defaultdict(float); n = defaultdict(int)
    for x, k in zip(d, day):
        by[k] += x; n[k] += 1
    s = np.array(list(by.values())); G = len(s); N = len(d)
    if G < 3 or N == 0:
        return 0.0
    m = s.sum() / N; nn = np.array([n[k] for k in by], float)
    se = math.sqrt(G / (G - 1) * ((s - m * nn) ** 2).sum()) / N
    return float(m / se) if se > 0 else 0.0


def logit_fit(X, y, iters=40):
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(X @ b)))
        st = np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X + 1e-8 * np.eye(X.shape[1]), X.T @ (y - p)); b += st
        if np.abs(st).max() < 1e-9:
            break
    return b


def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def arrays(G):
    S = np.array([g['S'] for g in G]); y = np.array([g['y'] for g in G], float); day = np.array([g['day'] for g in G])
    home = np.array([g.get('home', 1.0) for g in G], float)
    line = np.array([g['line'] if g.get('line') is not None else np.nan for g in G], float)
    return S, y, day, home, line


def loso(z, home, y, S, ok, prob=False):
    """each season scored on a and b fit on the others. prob: logistic on the win (NHL), else least squares on margin"""
    m = np.full(len(y), np.nan); X = np.column_stack([np.nan_to_num(z), home]); coef = {}
    use = ok & ~np.isnan(z); w = (y > 0).astype(float)
    for s in sorted(set(S[use])):
        tr = use & (S != s)
        if tr.sum() < 100:
            continue
        b = logit_fit(X[tr], w[tr]) if prob else np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]
        te = use & (S == s); m[te] = X[te] @ b; coef[int(s)] = [round(float(x), 3) for x in b]
    return m, coef


def table(G, sysm, use, first, last, prob=False, edge=2.0, ref='ark', early=None, need_line=True, extra=None):
    """sysm: {name: per-game margin (or logit when prob)}; scored on the games every system in `use` has"""
    S, y, day, home, line = arrays(G); N = len(G)
    have = (S >= first) & (S <= last) & (y != 0 if prob else np.ones(N, bool))
    if need_line:
        have &= ~np.isnan(line)
    for k in use:
        have &= ~np.isnan(sysm[k])
    w = np.where(y > 0, 1.0, np.where(y < 0, 0.0, 0.5))
    ae, ll, q = {}, {}, {}
    for k in use:
        if prob:
            p = 1 / (1 + np.exp(-sysm[k]))
        else:
            e = sysm[k] - y; p = np.full(N, np.nan)
            for s in range(first, last + 1):
                tr = have & (S != s)
                if tr.sum() > 50:
                    sd = float(np.std(e[tr])); te = S == s; p[te] = [phi(t) for t in np.nan_to_num(sysm[k][te]) / sd]
            ae[k] = np.abs(sysm[k] - y)
        p = np.clip(p, 1e-6, 1 - 1e-6); q[k] = p; ll[k] = -(w * np.log(p) + (1 - w) * np.log(1 - p))

    def block(m):
        o = {'n': int(m.sum())}
        if not o['n']:
            return o
        for k in use:
            pick = (q[k][m] > .5) if prob else (sysm[k][m] > 0); dec = y[m] != 0
            o[k] = {'ll': round(float(ll[k][m].mean()), 5), 'win': round(float((pick[dec] == (y[m][dec] > 0)).mean()), 4)}
            if prob:
                o[k]['brier'] = round(float(((q[k][m] - w[m]) ** 2).mean()), 5)
            else:
                o[k]['mae'] = round(float(ae[k][m].mean()), 4)
            if k != ref and ref in use:
                if not prob:
                    o[k]['tMaeVsArk'] = round(ct((ae[k] - ae[ref])[m], day[m]), 2)
                o[k]['tLlVsArk'] = round(ct((ll[k] - ll[ref])[m], day[m]), 2)
            if not prob and k != 'close' and need_line:
                gap = sysm[k] - line; res = y - line; a = m & (np.abs(gap) >= edge) & (res != 0)
                if a.sum():
                    hit = np.sign(gap[a]) == np.sign(res[a])
                    o[k]['ats'] = {'n': int(a.sum()), 'pct': round(float(hit.mean()), 4), 'z': round(float((hit.mean() - .5) / math.sqrt(.25 / a.sum())), 2)}
        return o
    out = {'systems': use, 'all': block(have),
           'bySeason': {int(s): block(have & (S == s)) for s in range(first, last + 1) if (have & (S == s)).sum() >= 60}}
    if early is not None:
        out['early'] = block(have & early); out['late'] = block(have & ~early)
    for k, m in (extra or {}).items():
        out[k] = block(have & m)
    return out


def baselines(G, pts=None):
    """the public standings read the same way: record (win share; pts: a game -> (home points, away points) for
    hockey's points share), point differential a game, and SRS (differential + schedule, solved each day). Snapshots
    hold the games of the days before"""
    rec, dif, srs = System('Standings'), System('Point differential'), System('SRS')
    byS = defaultdict(list)
    for g in G:
        byS[g['S']].append(g)
    for S, gs in byS.items():
        gs = sorted(gs, key=lambda g: g['day']); teams = sorted({t for g in gs for t in (g['h'], g['a'])}); ix = {t: i for i, t in enumerate(teams)}
        W = np.zeros(len(teams)); GP = np.zeros(len(teams)); PD = np.zeros(len(teams)); played = []
        cur = None
        for g in gs + [None]:
            d = g['day'] if g else '9999'
            if d != cur and cur is not None and GP.sum() > 0:
                k = d if g else None
                if k:
                    on = GP > 0
                    rec.add(S, k, vals={t: float(W[i] / GP[i]) if GP[i] else 0.5 for t, i in ix.items()})
                    dif.add(S, k, vals={t: float(PD[i] / GP[i]) if GP[i] else 0.0 for t, i in ix.items()})
                    A = np.zeros((len(teams), len(teams))); b = np.zeros(len(teams))
                    for (h, a, m) in played:
                        A[h, h] += 1; A[a, a] += 1; A[h, a] -= 1; A[a, h] -= 1; b[h] += m; b[a] -= m
                    r = np.linalg.solve(A + 1.0 * np.eye(len(teams)), b)       # a light ridge: one game toward average
                    srs.add(S, k, vals={t: float(r[i]) for t, i in ix.items()})
            cur = d
            if g is None:
                break
            h, a = ix[g['h']], ix[g['a']]; m = g['y']
            if pts:
                ph, pa = pts(g); W[h] += ph; W[a] += pa
            else:
                W[h] += 1.0 if m > 0 else .5 if m == 0 else 0; W[a] += 1.0 if m < 0 else .5 if m == 0 else 0
            GP[h] += 1; GP[a] += 1; PD[h] += m; PD[a] -= m; played.append((h, a, m))
    return {'standings': rec, 'pointDiff': dif, 'srs': srs}


def run(sport, G, systems, first, last, prob=False, forecasts=None, tables=None, early=None, edge=2.0, note=None, fc_ref='model'):
    """systems: {key: System}; 'ark' is ours. tables: {name: (keys, first season)}. forecasts: {key: per-game margin
    (or win chance when prob) as each source published it}"""
    S, y, day, home, line = arrays(G); N = len(G)
    ok = (S <= last) & (y != 0 if prob else np.ones(N, bool))
    res = {'games': N, 'first': first, 'last': last, 'curve': 'normal quantile of rank / teams ranked', 'edge': edge, 'kind': 'win chance' if prob else 'margin',
           'labels': {k: s.label for k, s in systems.items()}, 'coef': {}, 'tables': {}, 'byValue': {}}
    if note:
        res['note'] = note
    sysm = {}; valm = {}
    for k, s in systems.items():
        m, coef = loso(s.read(G), home, y, S, ok, prob); sysm[k] = m; res['coef'][k] = coef.get(last)
        if s.vals:
            valm[k], _ = loso(s.read(G, True), home, y, S, ok, prob)
    if not prob:
        sysm['close'] = line
    elif not np.isnan(line).all():
        sysm['close'] = np.log(np.clip(line, 1e-6, 1 - 1e-6) / (1 - np.clip(line, 1e-6, 1 - 1e-6)))
    for k, v in (forecasts or {}).items():
        if not prob:
            sysm.setdefault(k, np.array(v, float))
    for nm, (keys, f0) in (tables or {}).items():
        keys = [k for k in keys if k in sysm]
        res['tables'][nm] = table(G, sysm, keys, f0, last, prob, edge, early=early)
        vk = [k for k in keys if k in valm]
        if 'ark' in vk and len(vk) > 1:
            res['byValue'][nm] = table(G, valm, vk, f0, last, prob, edge, early=early)
    if forecasts:
        fm = {}
        for k, v in forecasts.items():
            v = np.array(v, float)
            fm[k] = np.log(np.clip(v, 1e-6, 1 - 1e-6) / (1 - np.clip(v, 1e-6, 1 - 1e-6))) if prob else v
        fm['close'] = sysm.get('close', line)
        if 'ark' in sysm:
            fm['arkRank'] = sysm['ark']
        res['forecast'] = table(G, fm, list(fm), first, last, prob, edge, ref=fc_ref, early=early)
    R = json.load(open(OUT)) if os.path.exists(OUT) else {}
    R[sport] = json.loads(json.dumps(res), parse_constant=lambda c: None)
    json.dump(R, open(OUT, 'w'), indent=1, allow_nan=False)
    show(sport, res)
    return res


def show(sport, res):
    key = 'brier' if res['kind'] != 'margin' else 'mae'
    for nm, tb in list(res['tables'].items()) + ([('forecast', res['forecast'])] if 'forecast' in res else []) + [('value:' + k, v) for k, v in res['byValue'].items()]:
        b = tb['all']; print(sport, nm, b['n'])
        for k in sorted(tb['systems'], key=lambda k: b[k]['ll'] if key == 'brier' else b[k][key]):
            print('   %-12s %s %.4f ll %.4f win %.3f' % (k, key, b[k][key], b[k]['ll'], b[k]['win']), 't', b[k].get('tMaeVsArk'), b[k].get('tLlVsArk'), 'ats', (b[k].get('ats') or {}).get('pct'))


def stack(G, zb, za, held, min_tr=400):
    """A public rating beside ours in the ranking's margin: a x our curve gap + c x its curve gap + b x home, weights
    from the seasons before, against our gap alone on the same lined games. `held` = the first held season."""
    S, y, day, home, line = arrays(G); ok = ~np.isnan(zb) & ~np.isnan(za) & ~np.isnan(line)
    pb, ps = np.full(len(G), np.nan), np.full(len(G), np.nan)
    for s in sorted(set(S[ok])):
        tr = ok & (S < s); te = ok & (S == s)
        if tr.sum() < min_tr:
            continue
        Xb = np.column_stack([zb, home]); Xs = np.column_stack([zb, za, home])
        pb[te] = Xb[te] @ np.linalg.lstsq(Xb[tr], y[tr], rcond=None)[0]; ps[te] = Xs[te] @ np.linalg.lstsq(Xs[tr], y[tr], rcond=None)[0]
    def blk(m):
        m = m & ~np.isnan(ps); d = np.abs(ps - y) - np.abs(pb - y)
        return {'n': int(m.sum()), 'rank': round(float(np.abs(pb - y)[m].mean()), 4), 'with': round(float(np.abs(ps - y)[m].mean()), 4), 't': round(ct(d[m], day[m]), 2)} if m.sum() else None
    return {'tune': blk(S < held), 'held': blk(S >= held), 'heldFrom': held}
