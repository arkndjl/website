#!/usr/bin/env python3
"""ARKMETRICS audit, CS2 (Dec 17 2026), family D of prereg.md: a descriptive rating for pro CS2. -> describe.json
    python3 scripts/research/arkmetrics_dec17/cs2/describe.py     (~10 min; maps before 2026-11-11 only)
Candidates: stats (stat line), ark (stat line + outcome credit), srwa (shipped season ARKRWA), srwa_in (opponents solved
inside the window), srwa_in0 (the same, no tier lift). Targets D1 one map, D2 held-out half, D3 in sample, D4 team-year."""
import json, math, sys
from collections import defaultdict
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'metric_audit_nov24' / 'cs2'))
import common as C   # noqa: E402
from common import P  # noqa: E402

M = C.load(); p = C.SHIP; n = len(M.pids)
IT = int(p.get('it', 6)); K = p['k']
OPP = M.p[M.five[M.g, 1 - M.side]]          # row -> the opposing five's player indices
OWN = M.p[M.five[M.g, M.side]]              # row -> his own five's
MO = C.months('2024-07', C.LAST)
TUNE = [m for m in MO if m < '2025-07']; HELD = [m for m in MO if m >= '2025-07']
CAND = ['srwa', 'stats', 'ark', 'srwa_in', 'srwa_in0']
OUT_W = 0.5   # the ESEA ARK Rating's outcome credit: half the team's round share over .500, shared by the five


def ratings(c, T, excl=None):
    """cs2_players.ratings (shipped settings, IT passes), rows in excl left out"""
    m = M.d < T
    if excl is not None: m = m & ~excl
    w = M.R * np.exp(-(T - M.d) * math.log(2) / p['h']) * m
    theta = np.zeros(n); wsum = np.bincount(M.p, w, n)
    lift = p.get('ssg', 0.0) * C.sa_share_ex(M, T, excl) if p.get('ssg') else np.zeros(n)
    live = np.where(w > 0)[0]; wl, pl, cl = w[live], M.p[live], c[live]; ol, ml = OPP[live], OWN[live]
    for _ in range(IT):
        tl = theta + lift
        adj = cl + p['opp'] * tl[ol].mean(1)
        pri = 0.0
        if p.get('tp'):
            mate = (theta[ml].sum(1) - theta[pl]) / 4
            pri = p['tp'] * np.bincount(pl, wl * mate, n) / np.maximum(wsum, 1e-9)
        theta = (np.bincount(pl, wl * adj, n) + K * pri) / (wsum + K)
    return theta + lift, lift


def wmean(val, mask, lo=100):
    return C.wmean(M, val, mask, lo)


def solve_in(c, win, lift):
    """window values with the opposing five's mean from the window's own values (each shrunk K rounds toward 0 inside
    the opponent term), IT passes; lift (array) added to opponents and to the value"""
    rows = np.where(win)[0]; w, pl, cl, ol = M.R[rows], M.p[rows], c[rows], OPP[rows]
    r = np.bincount(pl, w, n); v = np.zeros(n)
    for _ in range(IT):
        vo = v * r / (r + K) + lift
        v = np.bincount(pl, w * (cl + p['opp'] * vo[ol].mean(1)), n) / np.maximum(r, 1e-9)
    out = v + lift
    low = (r > 0) & (r < 100)
    fill = float(np.average(out[low], weights=r[low])) if low.any() else float(np.average(out[r > 0], weights=r[r > 0]))
    out[r == 0] = fill
    return out


def values(Ta, Tb, excl_half=None, need=CAND):
    """window [Ta, Tb) values of every candidate; excl_half leaves that hash half of the window's maps out of everything"""
    gmo = (M.gd >= Ta) & (M.gd < Tb); rmo = (M.d >= Ta) & (M.d < Tb)
    eg = er = None
    if excl_half is not None:
        eg = gmo & (M.half == excl_half); er = rmo & (M.half[M.g] == excl_half)
    beta, ml, _ = C.weights(M, Tb, eg)
    c5 = P.contributions(M, beta, ml, p['pm']); c0 = P.contributions(M, beta, ml, 0.0)
    th, lift = ratings(c5, Tb, er)
    win = rmo if er is None else rmo & ~er
    out = {}
    v, rr = wmean(c5 + p['opp'] * th[OPP].mean(1), win); out['srwa'] = v + lift
    out['stats'], _ = wmean(c0, win)
    out['ark'], _ = wmean(c0 + OUT_W * 100 * (M.y - 0.5) / 5, win)
    out['srwa_in'] = solve_in(c5, win, lift)
    out['srwa_in0'] = solve_in(c5, win, np.zeros(n))
    out['rating'] = th
    return out, rr


def mapxy_rows(val_row, gi):
    x = val_row[M.five[gi, 0]].sum(1) - val_row[M.five[gi, 1]].sum(1)
    y = M.y[M.five[gi, 0, 0]] - 0.5
    s = np.where(M.flip[gi], -1.0, 1.0)
    return x * s, y * s


d1, d2, d3, pred = defaultdict(dict), defaultdict(dict), defaultdict(dict), defaultdict(dict)
V = {}
import pickle
CK = HERE.parents[2] / '.cache' / 'arkm_cs2_describe.pkl'   # the month loop's pairs (untracked; delete to rerun the loop)
DONE = CK.exists()
if DONE:
    d1, d2, d3, pred = pickle.loads(CK.read_bytes())
for mo in ([] if DONE else MO):
    Ta, Tb = C.T0(mo), C.T1(mo)
    gi = np.where((M.gd >= Ta) & (M.gd < Tb))[0]
    # D1 one map: weights and ratings from maps before the month
    beta, ml, _ = C.weights(M, Ta)
    c5 = P.contributions(M, beta, ml, p['pm']); c0 = P.contributions(M, beta, ml, 0.0)
    th0, _ = ratings(c5, Ta)
    d1['stats'][mo] = mapxy_rows(c0, gi)
    d1['ark'][mo] = mapxy_rows(c0 + OUT_W * 100 * (M.y - 0.5) / 5, gi)
    d1['map ARKRWA'][mo] = mapxy_rows(c5 + p['opp'] * th0[OPP].mean(1), gi)
    d1['map ARKRWA, no plus-minus'][mo] = mapxy_rows(c0 + p['opp'] * th0[OPP].mean(1), gi)
    # D3 in sample, D2 held-out half
    V[mo], _ = values(Ta, Tb)
    for k in CAND + ['rating']: d3[k][mo] = C.mapxy(M, V[mo][k], gi)
    hx = defaultdict(lambda: ([], []))
    for h in (0, 1):
        vh, _ = values(Ta, Tb, excl_half=h)
        gh = gi[M.half[gi] == h]
        for k in CAND + ['rating']:
            x, y = C.mapxy(M, vh[k], gh); hx[k][0].append(x); hx[k][1].append(y)
    for k in CAND + ['rating']: d2[k][mo] = (np.concatenate(hx[k][0]), np.concatenate(hx[k][1]))
    print(mo, len(gi), {k: round(C.r2(*d2[k][mo]), 3) for k in CAND}, {k: round(C.r2(*d1[k][mo]), 3) for k in d1}, flush=True)
for mo, mo1 in ([] if DONE else list(zip(MO[:-1], MO[1:]))):
    gi = np.where((M.gd >= C.T0(mo1)) & (M.gd < C.T1(mo1)))[0]
    for k in CAND + ['rating']: pred[k][mo] = C.mapxy(M, V[mo][k], gi)
if not DONE:
    CK.parent.mkdir(parents=True, exist_ok=True); CK.write_bytes(pickle.dumps((dict(d1), dict(d2), dict(d3), dict(pred))))


def pooled(d, keys):
    return C.r2(np.concatenate([d[m][0] for m in keys]), np.concatenate([d[m][1] for m in keys]))


def bym(d, keys): return np.array([C.r2(*d[m]) for m in keys])


def versus(d, a, b, keys):
    df = bym(d[a], keys) - bym(d[b], keys)
    return {'before': round(pooled(d[b], keys), 4), 'after': round(pooled(d[a], keys), 4), 't': round(C.tby(df), 2),
            'k_n': f'{int((df > 0).sum())}/{len(df)}'}


res = {'lock': C.LOCK, 'months': [MO[0], MO[-1]], 'held': [HELD[0], HELD[-1]], 'tune': [TUNE[0], TUNE[-1]],
       'params': p, 'nMaps': int(sum(len(d3['srwa'][m][0]) for m in MO)),
       'nMapsHeld': int(sum(len(d3['srwa'][m][0]) for m in HELD))}
res['d1_map'] = {k: {'all': round(pooled(d1[k], MO), 4), 'held': round(pooled(d1[k], HELD), 4)} for k in d1}
res['d1_tests'] = {'stats_vs_mapRWA': {'held': versus(d1, 'stats', 'map ARKRWA', HELD), 'tune': versus(d1, 'stats', 'map ARKRWA', TUNE)}}
res['d2_heldhalf'] = {k: {'all': round(pooled(d2[k], MO), 4), 'held': round(pooled(d2[k], HELD), 4),
                          'tune': round(pooled(d2[k], TUNE), 4)} for k in CAND + ['rating']}
res['d3_insample'] = {k: {'all': round(pooled(d3[k], MO), 4), 'held': round(pooled(d3[k], HELD), 4)} for k in CAND + ['rating']}
res['predict_next_month'] = {k: {'all': round(pooled(pred[k], MO[:-1]), 4)} for k in CAND + ['rating']}
res['d2_tests'] = {k + '_vs_srwa': {'held': versus(d2, k, 'srwa', HELD), 'tune': versus(d2, k, 'srwa', TUNE)} for k in CAND[1:]}
res['d3_tests'] = {k + '_vs_srwa': {'held': versus(d3, k, 'srwa', HELD), 'tune': versus(d3, k, 'srwa', TUNE)} for k in CAND[1:]}

# D4 team-year
import datetime as dt
LOCKT = P.ordd(C.LOCK)
rng = np.random.default_rng(0)
ty = {}
for y in (2024, 2025, 2026):
    Ta, Tb = dt.date(y, 1, 1).toordinal(), min(dt.date(y + 1, 1, 1).toordinal(), LOCKT)
    v, _ = values(Ta, Tb)
    win = (M.d >= Ta) & (M.d < Tb)
    rows = np.where(win)[0]
    tid, tix = np.unique(M.team[rows], return_inverse=True); nt = len(tid)
    Rr = M.R[rows] / 5.0; Wr = Rr * M.y[rows]          # each row carries a fifth of the map's rounds
    Rt = np.bincount(tix, Rr, nt); Wt = np.bincount(tix, Wr, nt); maps = np.bincount(tix, np.full(len(tix), 0.2), nt)
    # opponent team of each row
    gsel = np.where((M.gd >= Ta) & (M.gd < Tb))[0]
    tcode = {int(t): j for j, t in enumerate(tid)}
    gA = np.array([tcode[int(M.team[M.five[g, 0, 0]])] for g in gsel]); gB = np.array([tcode[int(M.team[M.five[g, 1, 0]])] for g in gsel])
    gR = M.R[M.five[gsel, 0, 0]]; gWA = gR * M.y[M.five[gsel, 0, 0]]; gWB = gR - gWA
    pair_R, pair_W = defaultdict(float), defaultdict(float)   # (team, opp) -> rounds, rounds won by team
    for a, b, R_, wa, wb in zip(gA, gB, gR, gWA, gWB):
        pair_R[(a, b)] += R_; pair_W[(a, b)] += wa; pair_R[(b, a)] += R_; pair_W[(b, a)] += wb
    adj_num = np.zeros(nt)
    for (a, b), R_ in pair_R.items():
        Ro, Wo = Rt[b] - R_, Wt[b] - pair_W[(b, a)]     # opponent b against everyone else
        allowed = (Ro - Wo) / Ro if Ro > 0 else 0.5
        adj_num[a] += pair_W[(a, b)] - R_ * allowed
    ok = maps >= 30
    rec = {'raw': (Wt / np.maximum(Rt, 1))[ok], 'adj': (adj_num / np.maximum(Rt, 1))[ok], 'n': int(ok.sum())}
    for k in CAND + ['rating']:
        x = np.bincount(tix, M.R[rows] * v[k][M.p[rows]], nt) / np.maximum(np.bincount(tix, M.R[rows], nt), 1)
        rec[k] = x[ok]
    ty[y] = rec
allv = {k: np.concatenate([ty[y][k] for y in ty]) for k in CAND + ['rating', 'raw', 'adj']}
nT = len(allv['raw'])
res['d4_team_year'] = {'n': nT, 'by': {}}
for k in CAND + ['rating']:
    res['d4_team_year']['by'][k] = {'raw': round(float(np.corrcoef(allv[k], allv['raw'])[0, 1]), 4),
                                    'adj': round(float(np.corrcoef(allv[k], allv['adj'])[0, 1]), 4)}
bt = {}
for k in CAND[1:]:
    for tg in ('raw', 'adj'):
        ds = []
        for _ in range(2000):
            ix = rng.integers(0, nT, nT)
            ds.append(np.corrcoef(allv[k][ix], allv[tg][ix])[0, 1] - np.corrcoef(allv['srwa'][ix], allv[tg][ix])[0, 1])
        d0 = np.corrcoef(allv[k], allv[tg])[0, 1] - np.corrcoef(allv['srwa'], allv[tg])[0, 1]
        bt[f'{k}_vs_srwa_{tg}'] = {'d': round(float(d0), 4), 't': round(float(d0 / (np.std(ds) + 1e-12)), 2)}
res['d4_team_year']['tests'] = bt
# how far the in-window form moves a player's number (2025 player-years, 1,000+ rounds)
Ta, Tb = dt.date(2025, 1, 1).toordinal(), dt.date(2026, 1, 1).toordinal()
v, rr = values(Ta, Tb); q = rr >= 1000
res['move_2025'] = {'n': int(q.sum()), 'r_in_vs_srwa': round(float(np.corrcoef(v['srwa_in'][q], v['srwa'][q])[0, 1]), 4),
                    'sd_srwa': round(float(v['srwa'][q].std()), 3), 'sd_in': round(float(v['srwa_in'][q].std()), 3),
                    'mean_abs_diff': round(float(np.abs(v['srwa_in'][q] - v['srwa'][q] - (v['srwa_in'][q] - v['srwa'][q]).mean()).mean()), 3),
                    'r_ark_vs_srwa': round(float(np.corrcoef(v['ark'][q], v['srwa'][q])[0, 1]), 4),
                    'r_stats_vs_srwa': round(float(np.corrcoef(v['stats'][q], v['srwa'][q])[0, 1]), 4)}
(HERE / 'describe.json').write_text(json.dumps(res, indent=1))
print(json.dumps({k: v for k, v in res.items() if k != 'params'}, indent=1))
