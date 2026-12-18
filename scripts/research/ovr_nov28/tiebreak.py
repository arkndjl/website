# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""OVR tiebreakers (Nov 28 2026, Noah: "better tiebreakers for players at the same overall (current ARKPM, maybe?)"). Within a
season, players one OVR point or less apart (P gap under (a - s) / 6, the scale's anchors drawn in P units that season) are a
tie on the board. For each tied pair, which order names the player with more value next season ((Y - repl) x Yn)?
  ovr      the unrounded grade (P, the predictive rate)
  now      this season's descriptive rate (NBA ARKPM, NHL WAR a 60, soccer ARKSV a 90)
  sample   this season's minutes / TOI
Share of tied pairs each orders right, by season; paired t of now and sample against ovr. Top 4 x teams + 50 players a season,
qualified only (round3's minimums). python3 scripts/research/ovr_nov28/tiebreak.py -> research/ovr_research.json 'tiebreak'"""
import json, os, sys, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
import round2
from engine import paired_t
from round3 import MINN

OUT = os.path.join(ROOT, 'research', 'ovr_research.json')
TEAMS = {'nba': 30, 'nhlF': 32, 'nhlD': 32, 'soccer': 96}
SHARE = {'nba': 1.0, 'nhlF': 12 / 20, 'nhlD': 6 / 20, 'soccer': 1.0}     # NHL: forwards and defence share the 4 x teams list


def go(sport):
    rows, kw, key = round2.load(sport); rep = kw['repl']
    by = {}
    for r in rows:
        if r.get('Y') is None or not r.get('Yn') or r.get('P') is None or r.get('D') is None or r['n'] < MINN[key]: continue
        by.setdefault(r['s'], []).append(r)
    acc = {'ovr': [], 'now': [], 'sample': []}; npair = 0
    for s in sorted(by):
        R = sorted(by[s], key=lambda r: -r['P'])
        T = TEAMS[key]; k = max(2, round(4 * T * SHARE[key])); ka = max(1, round(.8 * T * SHARE[key]))
        if len(R) < k + 10: continue
        band = (R[ka - 1]['P'] - R[k - 1]['P']) / 6
        R = R[:k + 50]; hit = {m: 0 for m in acc}; n = 0
        for i in range(len(R)):
            for j in range(i + 1, len(R)):
                a, b = R[i], R[j]
                if a['P'] - b['P'] > band: break
                va, vb = (a['Y'] - rep(a)) * a['Yn'], (b['Y'] - rep(b)) * b['Yn']
                if va == vb: continue
                n += 1; up = va > vb
                hit['ovr'] += (a['P'] >= b['P']) == up
                hit['now'] += (a['D'] >= b['D']) == up
                hit['sample'] += (a['n'] >= b['n']) == up
        if n >= 20:
            for m in acc: acc[m].append(hit[m] / n)
            npair += n
    return {'pairs': npair, 'seasons': len(acc['ovr']), **{m: round(st.mean(v), 3) for m, v in acc.items()},
            't_now': paired_t(acc['now'], acc['ovr']), 't_sample': paired_t(acc['sample'], acc['ovr'])}




def nfl():
    """NFL from the position-credit caches (2016-24 -> next season's points): P = pXP/60 shrunk as in posscale.py, D = the raw
    rate, sample = snaps; ties within one OVR point on the pooled list (128 = 4 x 32 at 80, 26 at 86)"""
    C = os.path.join(ROOT, 'scripts', '.cache', 'nfl')
    D = {y: {r['id']: r for r in json.load(open(os.path.join(C, f'poscredit_{y}.json')))['rows']} for y in range(2016, 2026)}
    K = json.load(open(os.path.join(ROOT, 'data', 'nfl_rate_fit.json')))['model']['K']
    acc = {'ovr': [], 'now': [], 'sample': []}; npair = 0
    for y in range(2016, 2025):
        m = {}
        for r in D[y].values():
            m.setdefault(r['grp'], [0, 0]); m[r['grp']][0] += r['pts']; m[r['grp']][1] += r['sn']
        m = {g: v[0] / v[1] * 60 for g, v in m.items()}
        R = []
        for pid, r in D[y].items():
            q = D[y + 1].get(pid)
            if r['grp'] not in K or r['sn'] < 300 or not q: continue
            R.append({'P': (r['pts'] / r['sn'] * 60 * r['sn'] + m[r['grp']] * K[r['grp']]) / (r['sn'] + K[r['grp']]), 'D': r['pts'] / r['sn'] * 60, 'n': r['sn'], 'v': q['pts']})
        R.sort(key=lambda r: -r['P']); band = (R[25]['P'] - R[127]['P']) / 6; R = R[:178]; hit = {k: 0 for k in acc}; n = 0
        for i in range(len(R)):
            for j in range(i + 1, len(R)):
                a, b = R[i], R[j]
                if a['P'] - b['P'] > band: break
                if a['v'] == b['v']: continue
                n += 1; up = a['v'] > b['v']
                hit['ovr'] += (a['P'] >= b['P']) == up; hit['now'] += (a['D'] >= b['D']) == up; hit['sample'] += (a['n'] >= b['n']) == up
        for k in acc: acc[k].append(hit[k] / n)
        npair += n
    return {'pairs': npair, 'seasons': len(acc['ovr']), **{k: round(st.mean(v), 3) for k, v in acc.items()},
            't_now': paired_t(acc['now'], acc['ovr']), 't_sample': paired_t(acc['sample'], acc['ovr'])}


if __name__ == '__main__':
    A = json.load(open(OUT)); A.setdefault('tiebreak', {})
    for sp in sys.argv[1:] or ['nba', 'nhlF', 'nhlD', 'soccer', 'nfl']:
        A['tiebreak'][sp] = nfl() if sp == 'nfl' else go(sp); print(sp, A['tiebreak'][sp], flush=True)
    json.dump(A, open(OUT, 'w'), indent=1)

