#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md M2 and W2: the cap share of a player's deal and the on-ice xG share inside a team, as terms on NHL pWAR.
Caches: scripts/research/arkmetrics_dec17/nhl/warm.py, scripts/xaav.py --signings.
python3 scripts/research/flagship_dec23/nhl.py -> nhl.json"""
import datetime as dt, json, math, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'scripts', 'research', 'arkmetrics_dec17', 'nhl'), os.path.join(ROOT, 'scripts', 'research', 'team_adj_nov24'), os.path.join(ROOT, 'scripts')]
import core                                                                                 # noqa: E402
import score as SC                                                                          # noqa: E402
from score import P, D, H, FIT, LAST, SHIP                                                  # noqa: E402
import names as NM                                                                          # noqa: E402
import xaav as XA                                                                           # noqa: E402

SEAS = list(range(P.FIRST, LAST + 1)); PAIRS = list(range(P.FIRST, LAST)); LO = 5
REPL, GPW, PV = FIT['desc']['repl'], FIT['goalsPerWin'], FIT['desc']['penValue']


def day(s):
    d = (s.get('date') or '').replace('.', '').replace('Sept', 'Sep')
    for f in ('%b %d, %Y', '%B %d, %Y', '%Y-%m-%d'):
        try: return dt.datetime.strptime(d, f)
        except ValueError: pass
    return dt.datetime(int(s['season'][:4]), 7, 1)


def deals():
    """name key -> [(position group, age today, [(first season, last season, cap share, entry-level)])], season = end year"""
    by = defaultdict(list)
    for s in json.load(open(os.path.join(XA.CACHE, 'nhl_signings.json'))): by[s['slug']].append(s)
    out = defaultdict(list)
    for v in by.values():
        v.sort(key=day)
        rows = []
        for s in v:
            y, ah = int(s['season'][:4]) + 1, XA.money(s['capHit'])
            if not ah: continue
            st = max(y, rows[-1][1] + 1) if 'Ext' in s['contractType'] and rows else y + ('Ext' in s['contractType'])
            rows.append((st, st + int(s['length'] or 1) - 1, ah / XA.NHL_CAP.get(y - 1, 104.0), s['contractType'] == 'ELC'))
        n = v[-1]['player'].split(', ', 1); n = f'{n[1]} {n[0]}' if len(n) == 2 else v[-1]['player']
        out[NM.key(n)].append((XA.nhl_grp(v[-1]['position']), v[-1]['age'], rows))
    return out


def load():
    Dt = SC.Data(); DL = deals(); hit = tot = 0
    V, WI = {}, {}
    for S in range(2009, LAST + 1):
        raw = {}
        for i, p in Dt.F[S].items():
            c = [x for x in DL.get(NM.key(p['n']), []) if x[0] == p['grp'] and (p.get('age') is None or abs(p['age'] + LAST - S - x[1]) <= 2)]
            d = [r for r in c[0][2] if r[0] <= S <= r[1]] if len(c) == 1 else []
            raw[i] = (math.log(max(d[-1][2], .005)), d[-1][3]) if d else None
            if S >= 2012 and p['toi'] >= 100: tot += 1; hit += d != []
        for g in 'FDG':
            v = [raw[i][0] for i, p in Dt.F[S].items() if p['grp'] == g and raw[i] and not raw[i][1]]; m = float(np.mean(v)) if v else 0.
            for i, p in Dt.F[S].items():
                if p['grp'] == g:
                    r = raw[i]; V[S, i] = (r[0] - m if r and not r[1] else 0., float(bool(r and r[1])), float(r is None))
        on = {}
        for r in P.mp_file('skaters', S):
            if r['situation'] == '5on5':
                a, b = P.f(r, 'onIce_xGoalsPercentage'), P.f(r, 'offIce_xGoalsPercentage'); t = P.f(r, 'icetime')
                if b > 0 and t > 0: on[r['playerId']] = (a - b, t, r['team'])
        tm = defaultdict(lambda: [0., 0.])
        for x, t, k in on.values(): tm[k][0] += x * t; tm[k][1] += t
        for i, (x, t, k) in on.items(): WI[S, i] = (x - tm[k][0] / tm[k][1]) * t / (t + 500 * 60)
    print('deal on file', round(hit / tot, 3), flush=True)
    feat = Dt.feat

    def f2(g, S, i, p):
        r = feat(g, S, i, p)
        if r: r['cap'], r['elc'], r['nod'] = V[S, i]; r['wi'] = WI.get((S, i), 0.)
        return r
    Dt.feat = f2
    return Dt


def harness(Dt):
    SK = {S: P.skaters(S) for S in SEAS}; GK = {S: P.goalies(S) for S in SEAS}; base = {}
    for S in SEAS:
        sk = [dict(r) for r in SK[S]]; gk = [dict(r) for r in GK[S]]
        parts = P.describe_split(S, sk, gk, PV[str(S)], SC.SPLIT[str(S)])
        base[S] = {'parts': [(x['id'], x['tm'], x['toi'] / 3600) for x in parts], 'team': {t: (gd * n, n) for t, (gd, _, n) in P.team_results(S).items()},
                   'grp': {r['id']: r['pos'] for r in sk + gk}}
    ROWS = {g: Dt.rows(g) for g in 'FDG'}; FE = {(g, S): [(i, r) for i, p in Dt.F[S].items() if p['grp'] == g and p['toi'] and (r := Dt.feat(g, S, i, p))] for g in 'FDG' for S in SEAS}

    def cal(forms, b=None):
        V = {S: {} for S in SEAS}
        for g, cols in forms.items():
            S_, y, w, _, mk = SC.mats(ROWS[g]); X = mk(cols)
            for S in SEAS:
                c = H.wfit(X[S_ != S], y[S_ != S], w[S_ != S])
                for i, r in FE[g, S]: V[S][i] = (float(c[0] + sum(a * r[k] for a, k in zip(c[1:], cols))) + (b or {}).get(g, 0.) * r['wi']) * GPW + REPL[g]
        return V

    def per(V):
        out = {}
        for n in PAIRS:
            expo = defaultdict(float)
            for pid, _, x in base[n]['parts']: expo[pid] += x
            gf, af = core.fillv(V[n], expo, base[n]['grp'], LO); b = base[n + 1]
            fill = {pid: gf.get(b['grp'].get(pid), af) for pid, _, _ in b['parts'] if pid not in V[n]}
            out[n] = [(x, y) for _, x, y, _ in core.centred({'parts': b['parts'], 'val': V[n + 1], 'team': b['team'], 'grp': b['grp']}, n + 1, V[n], fill)]
        return out
    return ROWS, cal, per


r2 = lambda rows: core.r2(*zip(*rows)); pool = lambda Q, ns=PAIRS: r2(sum((Q[n] for n in ns), []))


def cmp(Q, B):
    rng = np.random.default_rng(0); bk = [rng.choice(PAIRS, len(PAIRS)) for _ in range(1000)]
    d = np.array([r2(Q[n]) - r2(B[n]) for n in PAIRS])
    return {'before': round(pool(B), 4), 'after': round(pool(Q), 4), 't': round(float(d.mean() / (d.std(ddof=1) / len(d) ** .5)), 2) if d.std() else 0., 'won': int((d > 0).sum()),
            'of': len(d), 'p': round(float(np.mean([pool(Q, k) > pool(B, k) for k in bk])), 3)}


def main():
    Dt = load(); ROWS, cal, per = harness(Dt); live = dict(SHIP, G=SC.BASE['G']); B = per(cal(live)); res = {'M2': {}, 'W2': {}}
    MK_ = ['cap', 'elc', 'nod']
    for g in 'FDG':
        S_, y, w, _, mk = SC.mats(ROWS[g]); b = H.evaluate(S_, mk(live[g]), y, w)
        for name, add in (('market', MK_), ('within as a term', ['wi'])):
            if g == 'G' and name != 'market': continue
            cols = live[g] + add; e = H.evaluate(S_, mk(cols), y, w); r = H.gate(S_, y, w, b, e)
            r['r'] = [round(SC.H_wcorr(b[0], y, w), 4), round(SC.H_wcorr(e[0], y, w), 4)]; r['coef'] = [round(float(x), 5) for x in H.wfit(mk(cols), y, w)][-len(add):]
            r['team'] = cmp(per(cal(dict(live, **{g: cols}))), B); res['M2' if name == 'market' else 'W2'][g + ' ' + name] = r; print(g, name, r, flush=True)
    res['M2']['all'] = cmp(per(cal({g: live[g] + MK_ for g in 'FDG'})), B); print(res['M2']['all'], flush=True)
    GS = [(a, c) for a in (0, .1, .2, .4) for c in (0, .1, .2, .4)]; Q = {k: per(cal(live, {'F': k[0], 'D': k[1]})) for k in GS}
    pick = {n: max(GS, key=lambda k: pool(Q[k], [m for m in PAIRS if m != n])) for n in PAIRS}
    res['W2']['fixed'] = dict(cmp({n: Q[pick[n]][n] for n in PAIRS}, B), grid={str(k): round(pool(Q[k]), 4) for k in GS}, picks=sorted(set(map(str, pick.values()))))
    print(res['W2']['fixed'])
    for i, g in enumerate('FD'):
        S_, y, w, col, mk = SC.mats(ROWS[g]); b = H.evaluate(S_, mk(live[g]), y, w)[0]; add = np.array([pick.get(s, (0, 0))[i] for s in S_]) * col('wi')
        res['W2'][g + ' playerT'] = H.tstat(w / 60 * ((b + add - y) ** 2 - (b - y) ** 2)); print(g, res['W2'][g + ' playerT'])
    json.dump(res, open(os.path.join(HERE, 'nhl.json'), 'w'), indent=1)


if __name__ == '__main__': main()
