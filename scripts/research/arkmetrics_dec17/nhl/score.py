#!/usr/bin/env python3
"""NHL ARKMETRICS audit (Dec 17 2026), the player-level half of prereg.md: R1 (rescore) and the seven candidates.

    python3 scripts/research/arkmetrics_dec17/nhl/warm.py     # caches, once
    python3 scripts/research/arkmetrics_dec17/nhl/score.py    # -> player.json (read by pack.py)

Rows, target and gate are scripts/research/pwar_nov28/nhl.py's: every player-season S 2010-25 with 100+ minutes in S and
S+1, target WAR a 60 in S+1 weighted by S+1 minutes, leave one season out, time split fit 2010-16 and test 2017-25.
The 2026-27 file (2027.json) is never opened."""
import importlib.util
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nhl_data as D
import nhl_players as P

spec = importlib.util.spec_from_file_location('pwar_r2', os.path.join(ROOT, 'scripts', 'research', 'pwar_nov28', 'nhl.py'))
H = importlib.util.module_from_spec(spec); spec.loader.exec_module(H)

LAST = 2026                                    # 2025-26, the last finished season; 2027 = lockbox
SD = os.path.join(ROOT, 'static', 'data', 'nhl-war')
D.player_names = lambda S, max_age_h=24: {}    # names are not needed here (no API call)
SPLIT = json.load(open(os.path.join(D.CACHE, 'arkm_split.json')))
P.team_split = lambda S: SPLIT[str(S)]
FIT = json.load(open(P.FIT)); CAL = json.load(open(P.PCAL))
KH, WH = FIT['K'], FIT['wts']
MW, A0 = (1.0, 0.7, 0.5), 27
COMP = ['evf', 'eva', 'a1', 'a2', 'g', 'ixg', 'pp', 'pk', 'pen']
f = P.f


def phi(t):
    return 0.5 * (1 + math.erf(t / math.sqrt(2)))


def load():
    F = {}
    for S in range(2009, LAST + 1):
        F[S] = {p['id']: p for p in json.load(open(os.path.join(SD, f'{S}.json')))['players']}
    return F


def centre(d, key, grp=None):
    """centre d[id][key] on the ice-time weighted mean (within grp when given)"""
    by = defaultdict(list)
    for r in d.values():
        by[r.get(grp) if grp else 0].append(r)
    for rs in by.values():
        tt = sum(r['toi'] for r in rs)
        m = sum(r[key] * r['toi'] for r in rs) / tt if tt else 0.0
        for r in rs:
            r[key] -= m


def skater_extras(S):
    """per skater: the descriptive rate split into his own credit and his team's leftover share (goals a 60), for S3.
    Game score and the shot attempt rates (S1, S2) come from nhl_players.skaters (gs, cf, ca), the path the board runs"""
    sk, gk = P.skaters(S), P.goalies(S)
    pv = FIT['desc']['penValue'].get(str(S)) or FIT['desc']['penValue']['2009']     # 2007-08 is before the fit's first season
    H_ = sum(r['toi'] for r in sk) / 3600
    lf = sum(r['fin'] * r['toi'] for r in sk) / 3600 / H_
    own = {r['id']: r['evf'] + r['pp'] / 5 + r['pen'] * pv + r['fin'] - lf + r['eva'] + r['pk'] / 4 for r in sk}
    P.describe_split(S, sk, gk, pv, SPLIT[str(S)]) if str(S) in SPLIT else P.describe(S, sk, gk, pv)
    return {r['id']: {'toi': r['toi'], 'pos': r['pos'], 'own': own[r['id']], 'tm': r['dr'] - own[r['id']], 'gs': r['gs']} for r in sk}


def goalie_extras(S):
    """per goalie: GSAx a 60 (all, by danger, 5-on-5, penalty kill; each over his whole ice time, centred on the league)
    and the GSAx a 60 of the other goalies on his team that season (1,500 minutes of shrink)"""
    by = defaultdict(dict)
    for r in P.mp_file('goalies', S):
        by[r['playerId']][r['situation']] = r
    out = {}
    for pid, s in by.items():
        al = s.get('all')
        if not al or f(al, 'icetime') < 60:
            continue
        h = f(al, 'icetime') / 3600
        o = {'toi': f(al, 'icetime'), 'g': (f(al, 'xGoals') - f(al, 'goals')) / h, 'tm': D.team(al['team'])}
        for k, c in (('lo', 'lowDanger'), ('md', 'mediumDanger'), ('hi', 'highDanger')):
            o[k] = (f(al, c + 'xGoals') - f(al, c + 'Goals')) / h
        for k, sit in (('g5', '5on5'), ('gpk', '4on5')):
            q = s.get(sit)
            o[k] = (f(q, 'xGoals') - f(q, 'goals')) / h if q else 0.0
        out[pid] = o
    for k in ('g', 'lo', 'md', 'hi', 'g5', 'gpk'):
        centre(out, k)
    sp = SPLIT.get(str(S), [{}, {}])[1]
    parts = {pid: (sp.get(pid) or {o['tm']: o['toi']}) for pid, o in out.items()}
    tm = defaultdict(list)
    for pid, pc in parts.items():
        for t, s in pc.items():
            tm[t].append((pid, s))
    K = 1500 * 60
    for pid, o in out.items():
        num = den = 0.0
        tot = sum(parts[pid].values()) or 1.0
        for t, s in parts[pid].items():
            n2 = sum(out[j]['g'] * sj for j, sj in tm[t] if j != pid); d2 = sum(sj for j, sj in tm[t] if j != pid)
            num += s / tot * n2 / (d2 + K); den += s / tot
        o['oth'] = num / den if den else 0.0
    return out


def mrc(X, S, pid, key, wts, K):
    """Marcel of a per-60 rate over S, S-1, ... at wts, K seconds of shrink toward 0"""
    num = den = 0.0
    for j, w in enumerate(wts):
        q = X.get(S - j, {}).get(pid)
        if q:
            num += w * q['toi'] * q[key]; den += w * q['toi']
    return num / (den + K)


XC = P.COMPS + P.XCOMPS
BASE = {'F': ['c_' + c for c in COMP] + ['sh', 'pm', 'A', 'A2'], 'D': ['pw', 'pm', 'A', 'A2'], 'G': ['pw']}
# the forms that passed (prereg.md): forwards + shot share; defencemen + game score (shot share on top of it missed the time split)
SHIP = {'F': BASE['F'] + ['c_cf', 'c_ca'], 'D': BASE['D'] + ['c_gs']}


class Data:
    def __init__(self):
        self.F = load()
        self.SX = {S: skater_extras(S) for S in range(2008, LAST + 1)}
        self.GX = {S: goalie_extras(S) for S in range(2008, LAST + 1)}
        self.MP = {S: {r['id']: r for r in P.skaters(S)} for S in range(2008, LAST + 1)}

    def feat(self, g, S, i, p):
        """one player-season's terms (None when MoneyPuck has no row for him)"""
        F, mu = self.F, CAL['mu']
        Kg = CAL['groups'][g].get('K', CAL['K'])
        A = (p['age'] if p.get('age') is not None else A0) - A0
        r = {'S': S, 'id': i, 'pw': p.get('pw0', p['pwar']) / p['toi'] * 60, 'A': A, 'A2': A * A,
             'pm': H.marcel(F, S, p, lambda x: x['war'], Kg, MW, mu[g]), 'pm1600': H.marcel(F, S, p, lambda x: x['war'], 1600.0, MW, mu[g]),
             'war60': p['war'] / p['toi'] * 60}
        if g != 'G':
            m, sh = P.marcel([(w, self.MP.get(S - j, {}).get(i)) for j, w in enumerate(WH)], KH, XC)
            if not any(m[c] for c in COMP) or i not in self.SX[S]:
                return None
            for c in XC:
                r['c_' + c] = m[c]
            r['sh'] = sh
            r['own'] = mrc(self.SX, S, i, 'own', MW, Kg * 60); r['tm'] = mrc(self.SX, S, i, 'tm', MW, Kg * 60)
            r['gs60'] = self.SX[S][i]['gs']; r['pts60'] = (p.get('pts') or 0) / p['toi'] * 60
        else:
            if i not in self.GX[S]:
                return None
            r['long'] = mrc(self.GX, S, i, 'g', [.75 ** j for j in range(S - 2007)], 8000 * 60)
            for k in ('lo', 'md', 'hi', 'g5', 'gpk'):
                r[k] = mrc(self.GX, S, i, k, MW, 4000 * 60)
            r['oth'] = self.GX[S][i]['oth']
        return r

    def rows(self, g, last=LAST - 1):
        out = []
        for S in range(2010, last + 1):
            for i, p in self.F[S].items():
                q = self.F[S + 1].get(i)
                if p['grp'] != g or p['toi'] < 100 or not q or q['toi'] < 100:
                    continue
                r = self.feat(g, S, i, p)
                if r:
                    r['y'] = q['war'] / q['toi'] * 60; r['w'] = q['toi']; out.append(r)
        return out


def mats(rows):
    S_ = np.array([r['S'] for r in rows]); y = np.array([r['y'] for r in rows]); w = np.array([r['w'] for r in rows], float)
    col = lambda k: np.array([r[k] for r in rows], float)
    mk = lambda cols: np.c_[np.ones_like(y), np.column_stack([col(c) for c in cols])]
    return S_, y, w, col, mk


def main():
    Dt = Data()
    last = LAST - 1
    print('loaded', flush=True)
    res, R1 = {}, {}
    pool = defaultdict(list)
    for g in 'FDG':
        rows = Dt.rows(g)
        S_, y, w, col, mk = mats(rows)
        base_cols = BASE[g]
        base = H.evaluate(S_, mk(base_cols), y, w)
        # ---- R1: every metric against next season's WAR a 60
        mets = {'pWAR (board, LOSO coefficients)': base[0], 'pWAR raw (pw0)': col('pw'), 'Marcel WAR': col('pm1600'), 'WAR a 60': col('war60')}
        if g != 'G':
            mets.update({'MoneyPuck game score a 60': col('gs60'), 'points a 60': col('pts60')})
            mets['pWAR (new form, LOSO coefficients)'] = H.evaluate(S_, mk(SHIP[g]), y, w)[0]
        big = w >= 500
        R1[g] = {'n': int(len(y)), 'n500': int(big.sum())}
        for k, v in mets.items():
            cal = H.evaluate(S_, np.c_[np.ones_like(y), v], y, w)[0] if not k.startswith('pWAR (') else v
            R1[g][k] = {'r': round(H_wcorr(v, y, w), 4), 'r500': round(H_wcorr(v[big], y[big], w[big]), 4),
                        'wmse': round(float(np.average((cal - y) ** 2, weights=w)), 6)}
            pool[k].append((g, cal, y, w, S_))
            print(g, k, R1[g][k], flush=True)
        # ---- candidates
        if g != 'G':
            pmless = [c for c in base_cols if c != 'pm']
            cands = {'S1 game score': base_cols + ['c_gs'], 'S2 shot share': base_cols + ['c_cf', 'c_ca'],
                     'S3 own credit and team share': pmless + ['own', 'tm']}
        else:
            cands = {'G1 long window': ['pw', 'long'], 'G2 danger': ['pw', 'lo', 'md', 'hi'], 'G3 team in net': ['pw', 'oth'],
                     'G4 strength state': ['pw', 'g5', 'gpk']}
        out, evs = {}, {}
        for k, cols in cands.items():
            ev = evs[k] = H.evaluate(S_, mk(cols), y, w)
            out[k] = H.gate(S_, y, w, base, ev); out[k]['cols'] = cols
            out[k]['r'] = [round(H_wcorr(base[0], y, w), 4), round(H_wcorr(ev[0], y, w), 4)]
            out[k]['coef'] = [round(float(c), 5) for c in H.wfit(mk(cols), y, w)]
            print(g, k, out[k], flush=True)
        # stack (the harness rule): from the best passing candidate, each further passing one through the gate against the stack
        passing = sorted((k for k in out if out[k]['pass']), key=lambda k: out[k]['t'])
        stack, cur, steps = list(base_cols), base, []
        for k in passing:
            cols = stack + [c for c in out[k]['cols'] if c not in stack]
            cand = H.evaluate(S_, mk(cols), y, w)
            gr = H.gate(S_, y, w, cur, cand); gr['add'] = k; gr['cols'] = cols; steps.append(gr)
            print(g, 'stack', k, gr, flush=True)
            if gr['pass']:
                stack, cur = cols, cand
        fin = None
        if stack != base_cols:
            fin = H.gate(S_, y, w, base, cur); fin['r'] = [round(H_wcorr(base[0], y, w), 4), round(H_wcorr(cur[0], y, w), 4)]
            print(g, 'final', fin, flush=True)
        res[g] = {'n': int(len(y)), 'base': base_cols, 'cands': out, 'steps': steps, 'stack': stack, 'final': fin}
    # skaters pooled (F and D): the board's pWAR and each metric on its own group calibration
    R1['skaters'] = {}
    for k, parts in pool.items():
        ps = [x for x in parts if x[0] != 'G']
        if len(ps) < 2:
            continue
        v = np.concatenate([x[1] for x in ps]); y = np.concatenate([x[2] for x in ps]); w = np.concatenate([x[3] for x in ps])
        R1['skaters'][k] = {'r': round(H_wcorr(v, y, w), 4), 'r500': round(H_wcorr(v[w >= 500], y[w >= 500], w[w >= 500]), 4),
                            'wmse': round(float(np.average((v - y) ** 2, weights=w)), 6), 'n': int(len(y))}
        print('skaters', k, R1['skaters'][k], flush=True)
    # ---- Holm across the seven: a skater candidate enters at the LOSO t of the groups it is claimed for (the weaker of
    # two), or at its better group's t when it passed the gate in neither
    fam = []
    for k in ('S1 game score', 'S2 shot share', 'S3 own credit and team share'):
        ok = [g for g in 'FD' if res[g]['cands'][k]['pass']]
        t = max(res[g]['cands'][k]['t'] for g in ok) if ok else min(res[g]['cands'][k]['t'] for g in 'FD')
        fam.append((k, t, ok))
    for k in res['G']['cands']:
        fam.append((k, res['G']['cands'][k]['t'], ['G'] if res['G']['cands'][k]['pass'] else []))
    fam.sort(key=lambda r: r[1])
    holm, stop = {}, False
    for j, (k, t, gate_ok) in enumerate(fam):
        p = phi(t); ph = min(1.0, p * (len(fam) - j))
        stop = stop or not ph < .05
        holm[k] = {'t': t, 'p': round(p, 5), 'pHolm': round(ph, 5), 'gateGroups': gate_ok, 'pass': bool(gate_ok) and not stop}
        print('holm', k, holm[k], flush=True)
    json.dump({'asof': '2026-12-17', 'seasons': [2010, last], 'target': 'WAR a 60 in S+1 (100+ minutes both seasons, S+1 minutes weighted)',
               'R1': R1, 'groups': res, 'holm': holm}, open(os.path.join(HERE, 'player.json'), 'w'), indent=1)
    print('wrote player.json')


def ship():
    """refit the passing forms on every row and write them into data/nhl_pwar_cal.json (G keeps its form)"""
    Dt = Data()
    cf = json.load(open(P.PCAL))
    for g, cols in SHIP.items():
        S_, y, w, col, mk = mats(Dt.rows(g))
        c = H.wfit(mk(cols), y, w)
        old = cf['groups'][g]
        cf['groups'][g] = {'form': 'cols', 'cols': cols, 'c': [round(float(x), 6) for x in c], **({'K': old['K']} if 'K' in old else {})}
        print(g, len(y), cf['groups'][g])
    cf['updated'] = '2026-12-17'
    cf['note'] = ('scripts/research/nhl_pwar_nov28/test.py, round 2 scripts/research/pwar_nov28/nhl.py, shot share and game score '
                  'scripts/research/arkmetrics_dec17/nhl/score.py; pWAR a 60 = c . X(form or cols), x TOI / 60')
    json.dump(cf, open(P.PCAL, 'w'), indent=1)


def H_wcorr(x, y, w):
    x, y, w = map(np.asarray, (x, y, w)); mx, my = np.average(x, weights=w), np.average(y, weights=w)
    return float(np.average((x - mx) * (y - my), weights=w) / np.sqrt(np.average((x - mx) ** 2, weights=w) * np.average((y - my) ** 2, weights=w)))


if __name__ == '__main__':
    ship() if '--ship' in sys.argv else main()
