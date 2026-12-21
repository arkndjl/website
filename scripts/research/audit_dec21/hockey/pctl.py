#!/usr/bin/env python3
"""NHL projections tab prior (P3) and backup grade (B1) of prereg.md. python3 pctl.py -> pctl.json. Seasons through 2025-26."""
import json, math, os, random, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, os.path.join(ROOT, 'scripts', 'research', 'arkmetrics_dec17', 'nhl'))
import score as SC
import player_pctl as C
import nhl_games as N
from score import H as HH
SPEC, LAST, HALF = C.SPEC['nhl'], 2026, 2018


def frames(D):
    out = {}; hist = N.load_hist()
    for S in range(2012, LAST + 1):
        gs = [dict(g, teams=(g['h'], g['a'])) for g in hist if g['S'] == S and not g['po'] and N._lineups(S).get(str(g['id']))]
        P = D.F[S]; mpg = {i: p['toi'] / p['gp'] for i, p in P.items() if p.get('gp')}
        def lines(g):
            for t, ids in N._lineups(S)[str(g['id'])].items():
                for x in ids:
                    if x[:-1] in mpg: yield (x[:-1], t, P[x[:-1]]['n'], x[-1], mpg[x[:-1]], {})
            for sd, t in (('h', g['h']), ('a', g['a'])):
                for r in (g.get('gl') or {}).get(sd) or []:
                    if r[3]: yield (str(r[0]), t, r[1], 'G', r[3] / 60, {})
        cp, end, tl = C._walk(gs, lines, len({t for g in gs for t in g['teams']}) / 2, SPEC['cps']); out[S] = {'cp': cp, 'end': end, 'tlen': tl}
    return out


def loso(D):
    """{target season: {pid: pWAR a minute from the season before, coefficients without the target season}}"""
    out = defaultdict(dict)
    for g in 'FD':
        cols = SC.CAL['groups'][g]['cols']; S_, y, w, col, mk = SC.mats(D.rows(g)); X = mk(cols)
        for S in range(2010, LAST):
            c = HH.wfit(X[S_ != S], y[S_ != S], w[S_ != S])
            for i, p in D.F[S].items():
                if p['grp'] == g and p['toi']:
                    r = D.feat(g, S, i, p)
                    if r: out[S + 1][i] = float(c[0] + sum(a * r[k] for a, k in zip(c[1:], cols))) / 60
    return out


def arm(Hs, seasons, ex, pools, PW):
    """the tab's value fit with an optional prior: (S, frac bin, group, y, quantiles by loc) then loc and width by the rule of _fit_target"""
    rows = C._rate_rows('nhl', Hs, seasons, 'war', None, 'value'); base = C.Rate.prior
    # the prior reads the player through the rows: carry his pWAR as a fourth entry of the history
    def tagged(S, pid, hist): return hist + [(PW.get(S, {}).get(pid), 0)] if PW else hist
    if PW:
        ids = [(S, pid) for S in seasons for pid, h in Hs.get(S, {}).items() if 'war' in h['x'] and (h.get('xe_war', h['e']) or 0) >= 50]
        assert len(ids) == len(rows); rows = [(S, g, tagged(S, pid, h), x, e) for (S, pid), (_, g, h, x, e) in zip(ids, rows)]
        def prior(self, hist, grp):
            q = hist[3][0] if len(hist) > 3 else None
            return (q, True) if q is not None else base(self, hist[:3], grp)
        C.Rate.prior = prior
    try:
        rng, recs = random.Random(7), []
        for S in seasons:
            R = C.fit_rate('value', [(g, h, x, e) for s, g, h, x, e in rows if s != S], C.KS['value'])
            for r in ex:
                if r['S'] != S: continue
                h = Hs.get(S, {}).get(r['pid'])
                if not h or 'war' not in h['x']: continue
                m0, vet = R.prior(tagged(S, r['pid'], C.hist_of(Hs, S, r['pid'], 'war')), r['p']['grp']); m1, V1, phi = R.post(m0, r['p']['grp'], vet, 0., 0.)
                E = r['Eh'] * np.array(C.draws_u(C.pool_of(pools[S], r['b']), C.ND, rng)) + r['p']['e']
                recs.append((S, r['rem'] / r['tl'], h['x']['war'], m1, V1, phi, E, r['p']['grp']))
    finally:
        C.Rate.prior = base
    a = lambda k: np.array([r[k] for r in recs]); S_, fb, y, G, E = a(0), np.digitize(a(1), C.FBINS), a(2), a(7), np.vstack([r[6] for r in recs])
    gen = C._np_draws('value', a(3), a(4), a(5), np.ones(len(recs)), E, np.random.default_rng(11)); s0 = float(np.median(np.sqrt(a(4))))
    locs = [m * s0 for m in (-.6, -.45, -.3, -.15, 0, .15, .3, .45, .6)]; q = {}; hit = {}; yr = np.round(y, 1)
    for i, l in enumerate(locs):
        s = gen(l); md = np.median(s, 1); qq = np.quantile(s, C.QS, axis=1)
        for j, lam in enumerate(C.LAMS): q[i, j] = md + lam * (qq - md); hit[i, j] = C._pit_rows(s, md, yr, .05, lam)
    Q = np.zeros((3, len(y))); Hh = np.zeros_like(Q); T = np.array(C.QS)
    for b in range(3):
        tab = {k: np.array([[*v[:, (S_ == s) & (fb == b)].sum(1), ((S_ == s) & (fb == b)).sum()] for s in seasons]) for k, v in hit.items()}
        for si, s in enumerate(seasons):
            def ls(k): t = np.delete(tab[k], si, 0).sum(0); return ((t[:3] / t[3] - T) ** 2).sum()
            k = min(tab, key=ls); m = (S_ == s) & (fb == b); Q[:, m] = q[k][:, m]; Hh[:, m] = hit[k][:, m]
    pin = np.mean([np.maximum(t * (y - Q[i]), (t - 1) * (y - Q[i])) for i, t in enumerate(C.QS)], 0)
    return S_, fb, G, pin, Hh, np.abs(Q[1] - y)


def ts(d): d = np.array(d); return round(float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))), 2)


def main():
    D = SC.Data(); PW = loso(D); F = frames(D); Hs = C.hist_tables('nhl', F)
    for S in [s for s in Hs if s > LAST]: del Hs[S]
    for S in Hs:        # the base arm is the Marcel prior as registered: hist_tables carries the shipped pWAR prior since the ship
        for h in Hs[S].values(): h.pop('pw_war', None)
    seasons = [s for s in range(2013, LAST + 1) if s not in C.SKIP['nhl']]; ex = []
    for S in seasons:
        for c, snap in F[S]['cp'].items():
            for pid, p in snap.items():
                tl = F[S]['tlen'].get(p['tm'], 0); rem = tl - p['tg']; end = F[S]['end'].get(pid)
                if rem <= 0 or p['g'] <= 0: continue
                Eh, gs, epg = C.exposure(SPEC, p['tg'], p['g'], p['e'], rem, *C.last_season(Hs, S, pid))
                if Eh > 0: ex.append({'S': S, 'pid': pid, 'p': p, 'rem': rem, 'tl': tl, 'Eh': Eh, 'u': ((end['e'] - p['e']) if end else 0.) / Eh, 'b': C.ubin(SPEC, rem / tl, p['miss'], p['grp'], epg)})
    pools = {}
    for S in seasons:
        d = defaultdict(list)
        for r in ex:
            if r['S'] != S: d[r['b']].append(r['u'])
        pools[S] = {k: sorted(v) for k, v in d.items()}
    print(len(ex), 'rows', flush=True); A, B = arm(Hs, seasons, ex, pools, None), arm(Hs, seasons, ex, pools, PW)
    S_, fb, G = A[:3]; by = lambda v, m: np.array([v[(S_ == s) & m].mean() for s in seasons]); al = np.ones(len(S_), bool); out = {'n': len(S_), 'seasons': seasons}
    for k, m in {'all': al, 'F': G == 'F', 'D': G == 'D', 'G': G == 'G', 'late': fb == 0, 'mid': fb == 1, 'early': fb == 2}.items():
        a, b = by(A[3], m), by(B[3], m)
        out[k] = {'pinball': [round(a.mean(), 5), round(b.mean(), 5)], 't': ts(b - a) if (a != b).any() else 0, 'won': int((b < a).sum()), 'medMae': [round(float(x[5][m].mean()), 4) for x in (A, B)], 'hits': [[round(float(v), 3) for v in x[4][:, m].mean(1)] for x in (A, B)]}
    a, b = by(A[3], al), by(B[3], al); h = np.array(seasons) <= HALF; out['halves'] = [round(float((b - a)[h].mean()), 5), round(float((b - a)[~h].mean()), 5)]
    out['hitsBySeason'] = {s: [round(float(v), 3) for v in B[4][:, S_ == s].mean(1)] for s in seasons}
    print(json.dumps(out), flush=True)
    # B1
    BY = D.F; REP = {n: json.load(open(os.path.join(SC.SD, f'{n}.json')))['repl'] for n in BY}
    def hpm(i, n, g):
        num = den = 0.
        for w, y in zip((1., .5, .25), (n, n - 1, n - 2)):
            p = BY.get(y, {}).get(i)
            if p and p.get('hpm') is not None and p['toi']: num += w * p['toi'] * p['hpm']; den += w * p['toi']
        k = 1500. if g == 'G' else 600.; return (num + k * REP[n].get(g, 0.)) / (den + k)
    def pw(i, n, g): v = PW[n + 1].get(i); return v * 60 if v is not None else BY[n][i]['pwar'] / BY[n][i]['toi'] * 60
    R = []
    for n in range(2011, LAST):
        rooms = defaultdict(list)
        for p in BY[n].values():
            if p.get('hpm') is not None and p['toi'] and p.get('gar') is not None: rooms[p['tm'].split('/')[-1], p['pos']].append(p)
        for (t, pos), L in rooms.items():
            k = {'C': 1, 'L': 1, 'R': 1, 'D': 2, 'G': 1}.get(pos)
            if not k or len(L) <= k: continue
            L.sort(key=lambda p: -p['toi'])
            for b in L[k:3 * k]:
                if b['toi'] < 100: continue
                for s in L[:k]:
                    qb, qs = BY[n + 1].get(b['id']), BY[n + 1].get(s['id']); ot = fg = np.nan
                    if qb and qs and qb['gp'] >= 20 and qs['gp'] >= 20: ot = float(qb['toi'] / qb['gp'] > qs['toi'] / qs['gp'])
                    if qb and qs and qb['toi'] >= 200 and qs['toi'] >= 200: fg = (qb['gar'] / qb['toi'] - qs['gar'] / qs['toi']) * 60
                    R.append((n, pos == 'G', hpm(b['id'], n, b['grp']) - hpm(s['id'], n, s['grp']), pw(b['id'], n, b['grp']) - pw(s['id'], n, s['grp']), ot, fg))
    R = np.array(R, float); out['B1'] = {}
    for nm, m in (('all', R[:, 0] > 0), ('skaters', R[:, 1] == 0), ('goalies', R[:, 1] == 1)):
        ll, ms = [], []
        for n in range(2015, LAST):
            r1, r2 = [], []
            for c in (2, 3):
                ok = m & ~np.isnan(R[:, 4]); tr, te = ok & (R[:, 0] < n), ok & (R[:, 0] == n); sd = R[tr, c].std(); X = np.c_[np.ones(len(R)), R[:, c] / sd]
                p = np.clip(N.sig(X[te] @ N.logit_fit(X[tr], R[tr, 4])), 1e-6, 1 - 1e-6); r1.append(-np.mean(R[te, 4] * np.log(p) + (1 - R[te, 4]) * np.log(1 - p)))
                ok = m & ~np.isnan(R[:, 5]); tr, te = ok & (R[:, 0] < n), ok & (R[:, 0] == n); b = np.linalg.lstsq(X[tr], R[tr, 5], rcond=None)[0]; r2.append(np.mean((X[te] @ b - R[te, 5]) ** 2))
            ll.append(r1); ms.append(r2)
        out['B1'][nm] = {k: {'before': round(v[:, 0].mean(), 5), 'after': round(v[:, 1].mean(), 5), 't': ts(v[:, 1] - v[:, 0]), 'won': int((v[:, 1] < v[:, 0]).sum()), 'of': len(v)} for k, v in (('logloss', np.array(ll)), ('garMSE', np.array(ms)))}
    print(json.dumps(out['B1'])); json.dump(out, open(os.path.join(HERE, 'pctl.json'), 'w'), indent=1, default=float)


if __name__ == '__main__':
    main()
