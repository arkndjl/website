#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""pARKPM's aging curve reworked (prereg.md here) -> data/arkpm_aging_research.json"""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nba_pxpm_research as R

S, PL, TP = R.S, R.PLPAIRS, R.TEAMPAIRS


def age(n, pid): return S[n]['p'][pid].get('age')


def base0(n):
    """live pARKPM with its own aging term taken off: pid -> (o, d, a = age next season)"""
    cv = R.CV[n]; out = {}
    for pid, p in S[n]['p'].items():
        if p.get('soxpm') is None: continue
        a = p.get('age')
        if p.get('sxn') is not None:     # files rebuilt on the new curve carry pARKPM before aging (split 3:1 like the term)
            ag = p['soxpm'] + p['sdxpm'] - p['sxn']
        else: ag = cv(a + 1) if cv and a else 0.0
        out[pid] = (p['soxpm'] - .75 * ag, p['sdxpm'] - .25 * ag, (a + 1) if a else None)
    return out


B = {n: base0(n) for n in range(2010, 2026)}


def live(n): return {pid: p['sxpm'] for pid, p in S[n]['p'].items() if p.get('sxpm') is not None}


# ---- design matrices on age next season
def quad(a, lo=20, hi=36): x = min(max(a, lo), hi) - 27; return [1.0, x, x * x]
def hinge(a, kn=(24, 27, 30, 33)): a = min(max(a, 19), 40); return [1.0, a - 27] + [max(0.0, a - k) for k in kn]
def cubic(a): x = (min(max(a, 19), 40) - 27) / 5; return [1.0, x, x * x, x ** 3]


def wls(X, y, w, lam=0.0):
    X, y, w = np.array(X), np.array(y), np.array(w); P = np.eye(X.shape[1]) * lam; P[0, 0] = 0
    return np.linalg.solve(X.T @ (X * w[:, None]) + P, X.T @ (w * y))


def delta_rows(upto, wmode):
    """delta method on ARKPM: (age next, change, weight) for pairs (s-1, s) with s <= upto"""
    out = []
    for s in range(2011, upto + 1):
        if s - 1 not in S or s not in S: continue
        for pid, p in S[s]['p'].items():
            q = S[s - 1]['p'].get(pid)
            if not q or not q.get('age') or q['mp'] <= 0 or p['mp'] <= 0 or p.get('xpm') is None or q.get('xpm') is None: continue
            w = 2 / (1 / q['mp'] + 1 / p['mp']) if wmode == 'hm' else q['mp']
            out.append((q['age'] + 1, p['xpm'] - q['xpm'], w))
    return out


def resid_rows(upto, side='t'):
    """the miss of pARKPM without aging: (age next, next ARKPM - base, next minutes), seasons m with m + 1 <= upto"""
    out = []
    for m in range(2010, upto):
        if m + 1 not in S: continue
        for pid, q in S[m + 1]['p'].items():
            b = B.get(m, {}).get(pid)
            if not b or b[2] is None or q['mp'] < 250 or q.get('xpm') is None: continue
            y = {'t': q['xpm'] - b[0] - b[1], 'o': q['oxpm'] - b[0], 'd': q['dxpm'] - b[1]}[side]
            out.append((b[2], y, q['mp']))
    return out


def curve(rows, f, lam=0.0):
    if len(rows) < 300: return None
    b = wls([f(a) for a, _, _ in rows], [y for _, y, _ in rows], [w for _, _, w in rows], lam)
    return lambda a: float(np.dot(b, f(a)))


def make(form):
    """form -> season n -> pid -> pARKPM total, every curve fit on data through season n only"""
    def vals(n):
        if form == 'live': return live(n)
        if form.startswith('delta'):
            f = quad if form in ('delta', 'delta-mp') else (lambda a: quad(a, 20, 40))
            c = curve(delta_rows(n, 'mp' if form == 'delta-mp' else 'hm'), f)
            return {pid: o + d + (c(a) if c and a else 0) for pid, (o, d, a) in B[n].items()}
        kind, f = form.split(':')
        fn = {'quad': lambda a: quad(a, 19, 40), 'quad36': quad, 'hinge': hinge, 'cubic': cubic}[f]
        lam = float(os.environ.get('LAM', 1.0))
        if kind == 'lin':                # one slope past 30 on the live curve's miss
            c = curve([(a, y - (R.CV[n](a) if R.CV[n] else 0), w) for a, y, w in resid_rows(n)], lambda a: [1.0, max(0.0, min(a, 40) - 30)], lam)
            return {pid: o + d + (R.CV[n](a) if R.CV[n] and a else 0) + (c(a) - c(27) if c and a else 0) for pid, (o, d, a) in B[n].items()}
        if kind == 'res':
            c = curve(resid_rows(n), fn, lam)
            return {pid: o + d + (c(a) if c and a else 0) for pid, (o, d, a) in B[n].items()}
        if kind == 'side':
            co, cd = curve(resid_rows(n, 'o'), fn, 1.0), curve(resid_rows(n, 'd'), fn, 1.0)
            return {pid: o + d + ((co(a) + cd(a)) if co and a else 0) for pid, (o, d, a) in B[n].items()}
        if kind == 'top':                # the live curve plus a residual fix on top
            c = curve([(a, y - (R.CV[n](a) if R.CV[n] else 0), w) for a, y, w in resid_rows(n)], fn, lam)
            return {pid: o + d + (R.CV[n](a) if R.CV[n] and a else 0) + (c(a) if c and a else 0) for pid, (o, d, a) in B[n].items()}
    return vals


FORMS = os.environ.get('FORMS', '').split(',') if os.environ.get('FORMS') else ['live', 'delta', 'delta-40', 'delta-mp', 'res:quad', 'res:hinge', 'res:cubic', 'side:hinge', 'top:hinge']


def main():
    rng = np.random.default_rng(0); pk = [rng.choice(TP, len(TP)) for _ in range(2000)]
    boot = lambda q: np.array([R.r2(sum((q[n] for n in p), [])) for p in pk])
    P, T, out = {}, {}, {}
    for f in FORMS:
        V = {n: make(f)(n) for n in PL}
        P[f] = {n: R.pl_rows(V[n], n) for n in PL}; T[f] = {n: R.team_rows(V[n], n) for n in TP}
    BASE = os.environ.get('BASE', 'delta'); bl = boot(T[BASE])
    for f in FORMS:
        a = {n: R.rmse(P[f][n]) for n in PL}; b = {n: R.rmse(P[BASE][n]) for n in PL}
        d = np.array([a[n] - b[n] for n in PL]); t = float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))) if f != BASE else 0.0
        nb = boot(T[f])
        out[f] = {'player': round(R.rmse(sum(P[f].values(), [])), 4), 't': round(t, 2), 'better': int((d < 0).sum()),
                  'team': round(R.r2(sum(T[f].values(), [])), 4), 'teamP': round(float((nb > bl).mean()), 3),
                  'teamPairs': int(sum(R.r2(T[f][n]) > R.r2(T[BASE][n]) for n in TP))}
        # miss by age band (next ARKPM minus the projection), the bias the rework is after
        mb = {}
        for n in PL:
            V = make(f)(n)
            for pid, q in S[n + 1]['p'].items():
                if q['mp'] < 250 or pid not in V or not age(n, pid): continue
                a = age(n, pid); k = '34+' if a >= 34 else '31-33' if a >= 31 else '27-30' if a >= 27 else '23-26' if a >= 23 else '<23'
                mb.setdefault(k, []).append((q['xpm'] - V[pid], q['mp']))
        out[f]['ageMiss'] = {k: round(float(np.average([x for x, _ in v], weights=[w for _, w in v])), 3) for k, v in sorted(mb.items())}
        print(f, out[f], flush=True)
    # the shipped curve's shape fit on everything through 2025-26 for the record
    json.dump(out, open(os.path.join(ROOT, 'data', os.environ.get('OUT', 'arkpm_aging_research.json')), 'w'), indent=1)


if __name__ == '__main__':
    main()
