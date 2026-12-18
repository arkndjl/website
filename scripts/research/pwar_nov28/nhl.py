#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NHL pWAR round 2 (Nov 28 2026, Noah: "improve pWAR further / pWAR pace and improve OVR by doing so").

    python3 scripts/research/pwar_nov28/nhl.py      # research/pwar_round2.json 'nhl' (and data/nhl_pwar_cal.json when one ships)

Same rows, target and gate as scripts/research/nhl_pwar_nov28/test.py: every player-season S 2010-25 with 100+ minutes in S
and S+1, target WAR a 60 in S+1 weighted by S+1 minutes, leave one season out. The base is the shipped form (F, D: raw pWAR a
60, Marcel WAR a 60 at 1,600 minutes, age, age^2; G: raw pWAR a 60). Each candidate adds to the base, one at a time:

    role     TOI a game this season, against the group mean (the minutes a coach gives him)
    posage   forwards: centre flag and centre x age (aging by position inside F)
    agepw    age x raw pWAR (the rate fades or grows with age)
    kNNN     the Marcel WAR at NNN minutes of shrink instead of 1,600 (regression amount)
    wts      Marcel weights 1 / .5 / .25 instead of 1 / .7 / .5
    od       Marcel offense and defense goals a 60 (go, gd) as their own terms (regression by component)
    evst     the raw pWAR split into even strength and special teams parts (MoneyPuck 5-on-5 relative on-ice xG, and
             5-on-4 / 4-on-5 on-ice xG; each Marcel at the ARKHPM's shrink), each with its own coefficient
    comps    every ARKHPM component as its own term (evf, eva, a1, a2, g, ixg, pp, pk, pen, shrink share)
    G only   gk: goalie Marcel at 4,000 / 8,000 / 16,000 minutes; load: share of the team's minutes in net; gage: age

Gate (as test.py): paired t <= -2 on squared error x minutes against the base, the time split (fit 2010-16, test 2017-25)
t <= -2, most seasons won, calibration slope .8-1.2. Passing terms are then stacked greedily, each step through the same gate.

Pace: pWAR a full season = pWAR a 60 x minutes a game x games. Candidates for the minutes: this season's TOI a game ('now'),
Marcel TOI a game (S, S-1, S-2 at 1 / .7 / .5, shrunk to the group mean with k games), or pWAR x 82 / team games (the WAR/84
board form, missed games count against him); WAR/82 itself for scale. Target next season's WAR at an 82-game pace
(WAR x 82 / team games), weighted by next season's games, each form calibrated a + b x pace leaving one season out."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
SD = os.path.join(ROOT, 'static', 'data', 'nhl-war')
KP, MW, A0 = 1600.0, (1.0, 0.7, 0.5), 27
OUT = os.path.join(ROOT, 'research', 'pwar_round2.json')


def load():
    F, G = {}, {}
    for S in range(2009, 2030):
        fn = os.path.join(SD, f'{S}.json')
        if os.path.exists(fn):
            d = json.load(open(fn)); F[S] = {p['id']: p for p in d['players']}; G[S] = d.get('games', 82)
    return F, G


def mp_parts(seasons):
    """MoneyPuck components by season and player (HPM_IN adjusted xG), the inputs pWAR's ARKHPM reads"""
    import nhl_data as D
    import nhl_players as NP
    D.player_names = lambda S, max_age_h=24: {}
    out = {}
    for S in seasons:
        try:
            out[S] = {r['id']: r for r in NP.skaters(S)}
        except Exception as e:
            print('mp', S, e, file=sys.stderr); out[S] = {}
    return out, NP


def marcel(F, S, p, key, K, W, mu, per60=True):
    num, den = W[0] * key(p), W[0] * p['toi']
    for j, w in ((1, W[1]), (2, W[2])):
        q = F.get(S - j, {}).get(p['id'])
        if q:
            num += w * key(q); den += w * q['toi']
    return (num + K * mu) / (den + K) * 60


def wfit(x, y, w):
    s = np.sqrt(w)
    return np.linalg.lstsq(x * s[:, None], y * s, rcond=None)[0]


def tstat(d):
    sd = d.std(ddof=1)
    return round(float(d.mean() / (sd / np.sqrt(len(d)))), 2) if sd > 0 else 0.0


def evaluate(S, X, y, w, cut=2016):
    pr = np.zeros_like(y)
    for s in np.unique(S):
        tr, te = S != s, S == s
        pr[te] = X[te] @ wfit(X[tr], y[tr], w[tr])
    tr, te = S <= cut, S > cut
    ps = X[te] @ wfit(X[tr], y[tr], w[tr])
    b = wfit(np.c_[np.ones_like(y), pr], y, w)
    return pr, ps, float(b[1])


def gate(S, y, w, base, cand, cut=2016):
    pb, sb, _ = base; pc, sc, slope = cand
    e = lambda p, m=slice(None): w[m] / 60 * (p - y[m]) ** 2
    d = e(pc) - e(pb); te = S > cut
    ds = e(sc, te) - e(sb, te)
    won = int(sum(e(pc)[S == s].sum() < e(pb)[S == s].sum() for s in np.unique(S)))
    r = {'t': tstat(d), 'split_t': tstat(ds), 'won': won, 'seasons': int(len(np.unique(S))), 'slope': round(slope, 3),
         'wmse': round(float(e(pc).sum() / (w / 60).sum()), 6), 'base_wmse': round(float(e(pb).sum() / (w / 60).sum()), 6)}
    r['pass'] = bool(r['t'] <= -2 and r['split_t'] <= -2 and won * 2 > r['seasons'] and .8 <= slope <= 1.2)
    return r


def main():
    F, GM = load()
    last = max(S for S in F if S + 1 in F) - 1
    mu = {}
    for g in 'FDG':
        a = [(p['war'], p['toi']) for S, P in F.items() if S <= last for p in P.values() if p['grp'] == g]
        mu[g] = sum(x for x, _ in a) / sum(t for _, t in a)
    muo = {g: sum(p['go'] for S, P in F.items() if S <= last for p in P.values() if p['grp'] == g and p.get('go') is not None) /
           sum(p['toi'] for S, P in F.items() if S <= last for p in P.values() if p['grp'] == g and p.get('go') is not None) for g in 'FD'}
    mud = {g: sum(p['gd'] for S, P in F.items() if S <= last for p in P.values() if p['grp'] == g and p.get('gd') is not None) /
           sum(p['toi'] for S, P in F.items() if S <= last for p in P.values() if p['grp'] == g and p.get('gd') is not None) for g in 'FD'}
    MP, NP = mp_parts(range(2007, last + 1))
    fitd = json.load(open(os.path.join(ROOT, 'data', 'nhl_war_fit.json')))
    KH, WH = fitd['K'], fitd['wts']
    COMP = ['evf', 'eva', 'a1', 'a2', 'g', 'ixg', 'pp', 'pk', 'pen']

    def mp_marcel(pid, S):
        hist = [(w, MP.get(S - j, {}).get(pid)) for j, w in enumerate(WH)]
        m, sh = NP.marcel(hist, KH, COMP)
        return m, sh

    res = {}
    for g in 'FDG':
        rows = []
        tpg = {}
        for S in F:
            v = [p['toi'] / p['gp'] for p in F[S].values() if p['grp'] == g and p.get('gp') and p['toi'] >= 100]
            tpg[S] = float(np.mean(v)) if v else 0.0
        for S in range(2010, last + 1):
            for i, p in F[S].items():
                q = F[S + 1].get(i)
                if p['grp'] != g or p['toi'] < 100 or not q or q['toi'] < 100:
                    continue
                pw = p.get('pw0', p['pwar']) / p['toi'] * 60
                A = (p['age'] if p.get('age') is not None else A0) - A0
                f = {'S': S, 'y': q['war'] / q['toi'] * 60, 'w': q['toi'], 'pw': pw, 'A': A, 'A2': A * A,
                     'pm': marcel(F, S, p, lambda r: r['war'], KP, MW, mu[g]),
                     'role': (p['toi'] / p['gp'] - tpg[S]) if p.get('gp') else 0.0,
                     'C': 1.0 if p.get('pos') == 'C' else 0.0}
                f['CA'] = f['C'] * A; f['Apw'] = A * pw
                for k in (800, 3200, 6400) if g != 'G' else (4000, 8000, 16000):
                    f[f'pm{k}'] = marcel(F, S, p, lambda r: r['war'], float(k), MW, mu[g])
                f['pmw'] = marcel(F, S, p, lambda r: r['war'], KP, (1.0, .5, .25), mu[g])
                if g != 'G':
                    f['go'] = marcel(F, S, p, lambda r: r.get('go') or 0.0, KP, MW, muo[g])
                    f['gd'] = marcel(F, S, p, lambda r: r.get('gd') or 0.0, KP, MW, mud[g])
                    m, sh = mp_marcel(i, S)
                    if not any(m.values()):
                        continue
                    for c in COMP: f['c_' + c] = m[c]
                    f['sh'] = sh
                    f['ev'] = m['evf'] + m['eva']; f['st'] = m['pp'] + m['pk']
                else:
                    tg = GM.get(S, 82)
                    f['load'] = p['toi'] / (tg * 60)
                rows.append(f)
        S = np.array([r['S'] for r in rows]); y = np.array([r['y'] for r in rows]); w = np.array([r['w'] for r in rows], float)
        col = lambda k: np.array([r[k] for r in rows], float)
        one = np.ones_like(y)
        base_cols = ['pw', 'pm', 'A', 'A2'] if g != 'G' else ['pw']
        mk = lambda cols: np.c_[one, np.column_stack([col(c) for c in cols])]
        base = evaluate(S, mk(base_cols), y, w)
        cands = {}
        if g != 'G':
            cands = {'role': base_cols + ['role'], 'agepw': base_cols + ['Apw'],
                     'k800': ['pw', 'pm800', 'A', 'A2'], 'k3200': ['pw', 'pm3200', 'A', 'A2'], 'k6400': ['pw', 'pm6400', 'A', 'A2'],
                     'wts': ['pw', 'pmw', 'A', 'A2'], 'od': base_cols + ['go', 'gd'],
                     'evst': ['ev', 'st', 'pm', 'A', 'A2'], 'evst_pw': base_cols + ['ev', 'st'],
                     'comps': ['c_' + c for c in COMP] + ['sh', 'pm', 'A', 'A2']}
            if g == 'F':
                cands['posage'] = base_cols + ['C', 'CA']
        else:
            cands = {'gk4000': ['pw', 'pm4000'], 'gk8000': ['pw', 'pm8000'], 'gk16000': ['pw', 'pm16000'], 'load': ['pw', 'load'],
                     'gage': ['pw', 'A', 'A2'], 'gboth': ['pw', 'pm']}
        out = {}
        for k, cols in cands.items():
            out[k] = gate(S, y, w, base, evaluate(S, mk(cols), y, w)); out[k]['cols'] = cols
            print(g, k, out[k], flush=True)
        # greedy stack: start from the best passing candidate, add terms that pass against the stack so far
        passing = sorted((k for k in out if out[k]['pass']), key=lambda k: out[k]['t'])
        stack, cur, steps = list(base_cols), base, []
        for k in passing:
            new = list(dict.fromkeys([c for c in out[k]['cols'] if not (c.startswith('pm') and c != 'pm' and 'pm' in stack)]))
            # a shrink variant replaces pm rather than adding to it
            cols = [c for c in stack if not (c == 'pm' and any(x.startswith('pm') and x != 'pm' for x in out[k]['cols']))]
            cols = cols + [c for c in out[k]['cols'] if c not in cols]
            if k.startswith('evst') and 'ev' not in cols: pass
            cand = evaluate(S, mk(cols), y, w)
            gr = gate(S, y, w, cur, cand); gr['add'] = k; gr['cols'] = cols; steps.append(gr)
            print(g, 'stack', k, gr, flush=True)
            if gr['pass']:
                stack, cur = cols, cand
        fin = gate(S, y, w, base, cur) if stack != base_cols else None
        res[g] = {'n': int(len(y)), 'base': base_cols, 'cands': out, 'steps': steps, 'stack': stack, 'final': fin,
                  'coef': [round(float(c), 6) for c in wfit(mk(stack), y, w)]}
    # ---- pace
    pace = {}
    for g in 'FDG':
        rows = []
        for S in range(2010, last + 1):
            tgS = GM.get(S, 82); tgN = GM.get(S + 1, 82)
            for i, p in F[S].items():
                q = F[S + 1].get(i)
                if p['grp'] != g or p['toi'] < 100 or not p.get('gp') or not q or not q.get('gp'):
                    continue
                r60 = p['pwar'] / p['toi'] * 60 if p['toi'] else 0
                hist = [(1.0, p)] + [(w_, F.get(S - j, {}).get(i)) for j, w_ in ((1, .7), (2, .5))]
                rows.append({'S': S, 'r60': r60, 'tpg': p['toi'] / p['gp'], 'hist': hist, 'y': q['war'] * 82 / tgN, 'w': q['gp'],
                             'w82': p['war'] * 82 / tgS, 'tg': p['pwar'] * 82 / tgS})
        S = np.array([r['S'] for r in rows]); y = np.array([r['y'] for r in rows]); w = np.array([r['w'] for r in rows], float)
        mt = float(np.average([r['tpg'] for r in rows], weights=[r['hist'][0][1]['gp'] for r in rows]))
        def mtoi(r, k):
            num = den = 0.0
            for wt, h in r['hist']:
                if h and h.get('gp'):
                    num += wt * h['toi']; den += wt * h['gp']
            return (num + k * mt) / (den + k)
        V = {'now': np.array([r['r60'] * r['tpg'] * 82 / 60 for r in rows]), 'war82': np.array([r['w82'] for r in rows]),
             'teamgames': np.array([r['tg'] for r in rows])}   # pWAR x 82 / team games (the WAR/84 board form: missed games count)
        for k in (0, 10, 20, 40, 80):
            V[f'mtoi{k}'] = np.array([r['r60'] * mtoi(r, k) * 82 / 60 for r in rows])
        res_p = {}
        for k, v in V.items():   # calibrated a + b v (LOSO), squared error weighted by next season's games
            X = np.c_[np.ones_like(v), v]
            pr = np.zeros_like(y)
            for s in np.unique(S):
                pr[S != s] = pr[S != s]; pr[S == s] = X[S == s] @ wfit(X[S != s], y[S != s], w[S != s])
            res_p[k] = {'wmse': float(np.average((pr - y) ** 2, weights=w)), 'r': round(float(np.corrcoef(v, y)[0, 1]), 4), 'e': w * (pr - y) ** 2}
        for k in res_p:
            res_p[k]['t_vs_now'] = tstat(res_p[k]['e'] - res_p['now']['e'])
        for k in res_p:
            del res_p[k]['e']; res_p[k]['wmse'] = round(res_p[k]['wmse'], 4)
        pace[g] = res_p
        print(g, 'pace', res_p, flush=True)
    A = json.load(open(OUT)) if os.path.exists(OUT) else {}
    A['nhl'] = {'updated': __import__('datetime').date.today().isoformat(), 'groups': res, 'pace': pace}
    json.dump(A, open(OUT, 'w'), indent=1)




SHIP = {'F': {'cols': ['c_evf', 'c_eva', 'c_a1', 'c_a2', 'c_g', 'c_ixg', 'c_pp', 'c_pk', 'c_pen', 'sh', 'pm', 'A', 'A2']},
        'D': {'cols': ['pw', 'pm', 'A', 'A2'], 'K': 3200.0}}


def ship():
    """refit the passing forms on every row and write data/nhl_pwar_cal.json (G keeps its form)"""
    F, _ = load()
    last = max(S for S in F if S + 1 in F) - 1
    import nhl_players as NP
    import nhl_data as D
    D.player_names = lambda S, max_age_h=24: {}
    cf = json.load(open(os.path.join(ROOT, 'data', 'nhl_pwar_cal.json')))
    mu = cf['mu']
    for g, sp in SHIP.items():
        K = sp.get('K', KP); X, y, w = [], [], []
        for S in range(2010, last + 1):
            mc = NP.mc_index(S) if any(c.startswith('c_') for c in sp['cols']) else {}
            for i, p in F[S].items():
                q = F[S + 1].get(i)
                if p['grp'] != g or p['toi'] < 100 or not q or q['toi'] < 100:
                    continue
                if mc and i not in mc:
                    continue
                A = (p['age'] if p.get('age') is not None else A0) - A0
                v = {'pw': p.get('pw0', p['pwar']) / p['toi'] * 60, 'pm': marcel(F, S, p, lambda r: r['war'], K, MW, mu[g]), 'A': A, 'A2': A * A}
                if mc:
                    m, sh = mc[i]; v.update({'c_' + c: m[c] for c in NP.COMPS}); v['sh'] = sh
                X.append([1.0] + [v[c] for c in sp['cols']]); y.append(q['war'] / q['toi'] * 60); w.append(q['toi'])
        c = wfit(np.array(X), np.array(y), np.array(w, float))
        cf['groups'][g] = {'form': 'cols', 'cols': sp['cols'], 'c': [round(float(x), 6) for x in c], **({'K': sp['K']} if 'K' in sp else {})}
        print(g, len(y), cf['groups'][g])
    cf['updated'] = __import__('datetime').date.today().isoformat()
    cf['note'] = 'scripts/research/nhl_pwar_nov28/test.py, round 2 scripts/research/pwar_nov28/nhl.py; pWAR a 60 = c . X(form or cols), x TOI / 60'
    json.dump(cf, open(os.path.join(ROOT, 'data', 'nhl_pwar_cal.json'), 'w'), indent=1)


if __name__ == '__main__':
    ship() if '--ship' in sys.argv else main()
