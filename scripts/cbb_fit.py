#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Fit the College Basketball ARKBOARD FV model (data/cbb_fit.json) on past preseason boards.

    python3 scripts/cbb_link.py   # once: link college careers to NBA careers and recruiting grades
    python3 scripts/cbb_fit.py    # driver test, fit, FV scale, backtests

A preseason board for season s holds everyone who played D-I that season, graded with what was known before it
tipped off: past college seasons (Barttorvik) for returners, recruiting grades (On3 industry, 247 composite,
Barttorvik's recruit score) for everyone, height, and age for returners (newcomers have no date of birth in our live
sources, so the newcomer model doesn't use it either).

Outcome: the realized FV of the career on peak ARKPM (50/50 BPM and DPM, best three NBA seasons; see xpm_scale: each FV
starts where as many careers reached as reached the matching cbb_link.py TIERS role; 20 = non-NBA). Training boards are
2009-2016, whose players all finished college by 2020 and have six or more NBA seasons to show their role.
Model, two parts (a hurdle): P(NBA) = P(realized FV >= 30), logistic; FV if NBA, linear. E[FV] = 20 + P x (FV if
NBA - 20). Newcomers and returners are separate fits on their own drivers; their E[FV] sit on one scale.

Drivers: each candidate is kept only if it improves out-of-sample fit (5 folds that hold out whole players, so a
player's later boards never grade his earlier ones): backward elimination on OOS error of E[FV]. Weights are ridge
fits, penalty picked by the same CV. Forward test: the fit on 2009-2016 boards grades the 2017-2026 boards, scored
against NBA draft slot (no NBA careers yet to score).

Honest out-of-fold grades and a driver ledger (Oct 25 2026, audit #20/#26/#16; research in scripts/cbb_fv_core.py):
the out-of-fold E[FV] that set the shrink, the calibration, the past boards and the board stage come from a nested fit
(outer folds hold out whole college classes, the driver selection redone inside each), and each kept driver is
re-scored drop-one per row (tune: these boards, class folds; held: the 2017-19 boards on a common-horizon outcome,
best 3 of the first six NBA seasons) into data/model_ledger.json. Tested and not shipped, all on one nested class-fold
protocol: fitting on 2009-19 boards with the common-horizon outcome (P(NBA) AUC .910 -> .918, but the top 300 of the
held-out 2017-19 boards correlates worse in 3 of 3: .415 -> .370-.380), selecting drivers on class folds (2009-16
top-300 corr .419 -> .445, 5/8, but 0/3 on the held-out boards) and newcomer age (picked in 10/10 folds, t 2.9, no gain
at the top: 4/8 and 0/3).

FV scale (scarcity): realized FV counts per 2009-2016 preseason board (how many players on a board went on to
each FV) set how many players on today's board get each FV, in steps of 1, after a shrink (exp_rank, tune_shrink):
a forecast misses, so a board rank maps to the outcome rank it predicts, set so each grade is the mean outcome of the
players graded there (the headline is the mean, as on the football board; it was the 75th
percentile, r .92). The ranking is E[FV].
"""
import json, math, os, sys, hashlib
from collections import defaultdict
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cbb_data as D
import cbb_xpm as XP
import cbb_xpm_hist as XH
from cbb_link import TIERS

TRAIN = range(2009, 2017)
TEST = range(2017, 2027)
HELD = range(2017, 2020)    # held-out boards for the driver ledger, scored on the common-horizon outcome (horizon_fv)
HORIZON = 6                 # common horizon: best 3 of the first six NBA seasons after college (fewer, at least 3, if not yet played)
MIN_H = 3
NBA_LAST = 2026
FOLDS = 5
MIN_FOLDS = 4   # a kept driver must lower OOS error in at least 4 of the 5 folds
FLOOR = 20
OUT = os.environ.get('CBB_FIT_OUT') or os.path.join(D.ROOT, 'data', 'cbb_fit.json')
PAST_N = 300     # past-season boards keep their top 300

POWER = {'ACC', 'B10', 'B12', 'SEC', 'BE', 'P12'}
P12_LAST = 2024   # the old Pac-12's last season; Barttorvik files the rebuilt one (Gonzaga, San Diego St, ...) as P12 from 2026-27
ROLES = {'Pure PG': 'G', 'Scoring PG': 'G', 'Combo G': 'G', 'Wing G': 'W', 'Wing F': 'W', 'Stretch 4': 'B', 'PF/C': 'B', 'C': 'B'}
POS3 = {'Pure PG': 'G', 'Scoring PG': 'G', 'Combo G': 'G', 'Wing G': 'G', 'Wing F': 'F', 'Stretch 4': 'F', 'PF/C': 'C', 'C': 'C'}
CLS = {'Fr': 1, 'So': 2, 'Jr': 3, 'Sr': 4}


def shrink(x, n, prior, k):
    if x is None or n is None: return prior
    return (x * n + prior * k) / (n + k)


def rec_feats(c, s_year):
    """recruiting grades known before season s (the HS class precedes the first D-I season). Barttorvik's recruit
    score is read only from earlier seasons: the live board has no Barttorvik line for a newcomer."""
    g = c.get('rec') or {}
    bt = next((r['rec'] for r in c['seasons'] if r['rec'] and r['year'] < s_year), None)
    on3, r247 = g.get('on3'), g.get('r247')
    btrk = round((100 - bt) / 0.2) + 1 if bt else None
    rk = g.get('on3rk') or g.get('rk247') or btrk
    # log rank, averaged over the sources that rank him (cbb/backtest: the log of the rank beats every rating; ratings
    # squeeze the top 50 together)
    lr = [-math.log(min(x, 500)) for x in (g.get('on3rk'), g.get('rk247'), btrk) if x]
    return {'on3': on3, 'r247': r247 * 100 if r247 else None, 'btrec': bt, 'rank': rk,
            'rg_lrk': sum(lr) / len(lr) if lr else -math.log(600), 'unranked2': 0.0 if lr else 1.0}


def season_line(r):
    mpt = (r['mp'] or 0) * (r['gp'] or 0)
    return {
        'mpt': mpt, 'min_per': r['min_per'] or 0,
        'bpm': shrink(r['bpm'], mpt, -4.0, 300), 'obpm': shrink(r['obpm'], mpt, -3.0, 300), 'dbpm': shrink(r['dbpm'], mpt, -1.0, 300),
        'usg': shrink(r['usg'], mpt, 16, 300), 'ast': shrink(r['ast'], mpt, 10, 300), 'to': shrink(r['to'], mpt, 20, 300),
        'stl': shrink(r['stl'], mpt, 1.4, 400), 'blk': shrink(r['blk'], mpt, 1.5, 400), 'orb': shrink(r['orb'], mpt, 5, 300),
        'drb': shrink(r['drb'], mpt, 13, 300), 'ft': shrink(r['ft'], r['fta'], 0.69, 40), 'tp': shrink(r['tp'], r['tpa'], 0.32, 60),
        'tpa100': shrink(r['tpa100'], mpt, 4, 300), 'ftr': shrink(r['ftr'], mpt, 30, 300),
        'rim': shrink(r['rim'], r['rima'], 0.58, 30), 'dunk': (r['dunkm'] or 0) / max(1, mpt) * 100,
        'ortg': shrink(r['ortg'], mpt, 95, 300), 'porpag': shrink(r['porpag'], mpt, 0, 300), 'dporpag': shrink(r['dporpag'], mpt, 0, 300),
        'power': 1.0 if r['conf'] in POWER and (r['conf'] != 'P12' or r['year'] <= P12_LAST) else 0.0,
        'prpg': shrink(r['porpag'], mpt, 0, 300) * (r['min_per'] or 0) / 100,
        'dprpg': shrink(r['dporpag'], mpt, 0, 300) * (r['min_per'] or 0) / 100,
        'dunk40': math.log1p((r['dunka'] or 0) / max(40, mpt) * 40) if r['year'] >= 2010 else None,
    }


# Nov 3 2026 production-tab metrics (scripts/cbb_fv_sweep3.py): Stat+ passed the FV gate (three fold rules, held 2017-19,
# forward 2020-23) and is an FV candidate; WAA, transfer up/down and the coming team's context (returning teammates' WAR,
# teammates' recruiting) passed for projected college BPM only (xBPM RMSE returners 2.558 -> 2.462, newcomers 3.439 ->
# 3.229, forward 2020-26) and feed the xBPM ridge, not FV (each failed the FV gate)
SPLUS = {'G': (0.10, 3.85), 'F': (0.50, 4.05), 'C': (0.52, 4.31)}   # BPM mean / sd by position, 10%+ minute seasons 2008-16
POS3 = {'Pure PG': 'G', 'Scoring PG': 'G', 'Combo G': 'G', 'Wing G': 'G', 'Wing F': 'F', 'Stretch 4': 'F', 'PF/C': 'C', 'C': 'C'}
WPP = 0.01243          # wins a point of margin (scripts/cbb_tabs.py, 2025-26 team-seasons)
CTX = {}


def set_context(careers):
    """the team context features() reads: per (team, season) the players listed (history: who played; the live board:
    the roster) with their minutes, each player-season's WAR and recruiting -ln rank (On3 / 247). Call it with every
    career the features will be built for; without it the team terms are missing (the mean)."""
    R, W, RL = defaultdict(dict), {}, {}
    for c in careers:
        pid = c.get('pid') or c.get('name')
        g = c.get('rec') or {}
        lr = [-math.log(min(x, 500)) for x in (g.get('on3rk'), g.get('rk247')) if x]
        rl = sum(lr) / len(lr) if lr else -math.log(600)
        for s in c['seasons']:
            m = (s.get('mp') or 0) * (s.get('gp') or 0)
            R[(s['team'], s['year'])][pid] = m
            if s.get('bpm') is not None: W[(pid, s['year'])] = (s['bpm'] + 2) * m / 40 * 0.68 * WPP
            RL[(pid, s['year'])] = rl
    CTX.clear(); CTX.update(R=R, W=W, RL=RL)


def team_terms(c, s, f):
    now = CTX['R'].get((s['team'], s['year'])) if CTX else None
    if not now:
        f['mates_war'] = f['tal_team'] = None
        return
    pid = c.get('pid') or c.get('name')
    last = CTX['R'].get((s['team'], s['year'] - 1), {})
    f['mates_war'] = sum(CTX['W'].get((q, s['year'] - 1), 0.0) for q in now if q != pid and q in last)
    rl = sorted((CTX['RL'].get((q, s['year']), -math.log(600)) for q in now if q != pid), reverse=True)[:8]
    f['tal_team'] = sum(rl) / len(rl) if rl else None


def features(c, i):
    """the preseason feature dict for career c's i-th season (its board season)."""
    s = c['seasons'][i]
    prev = c['seasons'][:i]
    f = {'ht': s['hti'] or 77.0, 'yr': CLS.get(s['yr'], 1)}
    f.update(rec_feats(c, s['year']))
    rk = f['rank']
    f['lrank'] = -math.log(min(rk, 500)) if rk else -math.log(600)
    f['rated'] = 1.0 if rk else 0.0
    f['grade'] = (f['on3'] if f['on3'] else f['r247'] if f['r247'] else 75.0)
    f['top'] = max(0.0, f['lrank'] + math.log(25))   # hinge: inside the top 25
    f['top5'] = max(0.0, f['lrank'] + math.log(5))
    f['newcomer'] = not prev
    team_terms(c, s, f)
    if not prev:
        # age entering his first season (Nov 1), from his date of birth; a freshman's median is 18.9. Unknown on the live
        # board until Barttorvik lists him (games start), so it sits at the mean (z 0) until then
        a = D.age_on(D.dob_est(c.get('dob'), c['seasons']), s['year'] - 1, 11, 1)
        f['age_new'] = a
        f['young_new'] = max(0.0, 19.0 - a) if a else None
        f['old_new'] = max(0.0, a - 19.5) if a else None
        f['age_x_rk'] = (a - 18.9) * (f['rg_lrk'] + math.log(100)) if a else None
    if prev:
        a = D.age_on(D.dob_est(c['dob'], c['seasons']), s['year'] - 1, 11, 1)
        # unknown birth date: 18.6 plus his years in college, counted from the class Barttorvik lists (a D-II, juco or
        # pro transfer has fewer D-I seasons than years; counting seasons alone made a senior from Daemen a 19.6 breakout)
        f['age'] = a if a else 18.6 + max(len(prev), CLS.get(prev[-1].get('yr'), 0))
        f['age_known'] = 1.0 if a else 0.0
        L = season_line(prev[-1])
        for k, v in L.items(): f[k] = v
        # weighted career BPM, 5/4/3 by season with minutes
        w = [5, 4, 3]
        num = den = 0
        for j, r in enumerate(reversed(prev[-3:])):
            m = (r['mp'] or 0) * (r['gp'] or 0)
            if r['bpm'] is not None: num += w[j] * m * r['bpm']; den += w[j] * m
        f['bpm3'] = shrink(num / den if den else None, den / 5, -4.0, 300)
        # pARKPM through last season (scripts/cbb_xpm.py; Nov 26 2026, scripts/research/cbb_xpm_nov26/fv.py): added to the
        # shipped drivers OOS +.57 / +.62 (t 3.4 / 3.7, 5/5 folds both splits); in place of bpm3 +.28 / +.36 (t 2.5 / 3.1).
        # Selection keeps it over last-season BPM: nested pseudo-R2 .105 -> .107, FV range RPS .0802 -> .0789
        f['pxpm'] = XP.pxpm_lines(prev)
        # Dec 7 2026 research flag (scripts/research/cbb_pxpm_age_dec07): pARKPM over the age curve, off unless CBB_PXPM_AGE=1
        if os.environ.get('CBB_PXPM_AGE') == '1' and f['pxpm'] is not None: f['pxpm_age'] = f['pxpm'] - 1.5 * (f['age'] - 20.5)
        # pARKPM board form (team context + recruit rating): an xARKPM input only (xbpm_fit), the FV drivers keep the box form
        try: _p2 = XP.pxpm2_parts(prev)
        except (OSError, ValueError, KeyError): _p2 = None
        f['pxpm2'] = _p2[0] if _p2 else f['pxpm']
        f['trend'] = f['bpm'] - season_line(prev[-2])['bpm'] if len(prev) >= 2 else 0.0
        f['nprev'] = len(prev)
        f['young'] = max(0.0, 20.5 - f['age'])
        f['bpm_x_young'] = f['bpm'] * f['young']
        f['ht_g'] = f['ht'] - {'G': 75, 'W': 78, 'B': 81}.get(ROLES.get(prev[-1]['role'], 'W'), 78)
        f['guard'] = 1.0 if ROLES.get(prev[-1]['role']) == 'G' else 0.0
        f['big'] = 1.0 if ROLES.get(prev[-1]['role']) == 'B' else 0.0
        f['transfer'] = 1.0 if prev[-1]['team'] != s['team'] else 0.0
        p = prev[-1]
        mu, sd = SPLUS.get(POS3.get(p['role'], 'F'), SPLUS['F'])
        f['splus'] = 100 + 25 * ((p['bpm'] or 0) - mu) / sd
        f['waa'] = (p['bpm'] or 0) * (p['mp'] or 0) * (p['gp'] or 0) / 40 * 0.68 * WPP
        pc, nc = p['conf'] in POWER, s.get('conf') in POWER
        f['tr_up'] = 1.0 if f['transfer'] and nc and not pc else 0.0
        f['tr_down'] = 1.0 if f['transfer'] and pc and not nc else 0.0
        # Barttorvik BPM by role (500+ minute seasons, 2008-26): guards +0.2 (O +0.8, D -0.7), wings +0.5, bigs +1.7
        # (O 0, D +1.6): a big's rebounds and blocks lift his BPM, so production is also tested against his role
        g = ROLES.get(prev[-1]['role'], 'W')
        f['bpm_rel'] = f['bpm'] - {'G': 0.2, 'W': 0.5, 'B': 1.7}[g]
        f['obpm_rel'] = f['obpm'] - {'G': 0.8, 'W': 0.45, 'B': 0.0}[g]
        f['dbpm_rel'] = f['dbpm'] - {'G': -0.7, 'W': 0.0, 'B': 1.6}[g]
        f['bpm_x_age'] = f['bpm_rel'] * (f['age'] - 20.5)
        f['age2'] = (f['age'] - 20.5) ** 2
        # dunk attempts per 40 against his family's norm (2010 on: an athletic proxy for players who never test)
        f['dunk_rel'] = f['dunk40'] - {'G': 0.075, 'W': 0.265, 'B': 0.55}[g] if f['dunk40'] is not None else None
    return f


NEW_CANDS = ['lrank', 'rg_lrk', 'unranked2', 'top', 'top5', 'rated', 'grade', 'on3', 'r247', 'ht', 'yr']
# newcomer age (age_new, young_new, old_new; Oct 25 2026, #16) is picked in every nested fold and lifts P(NBA) AUC, but
# the top 300 of the 2009-16 boards (corr 4/8) and the held-out 2017-19 boards (0/3) don't improve: not a candidate
# dunk rate is out: it scrapes past 4 of 5 folds here (+0.1%) but the full-column backtest (cbb/backtest) finds it
# hurting in every form (t -3 to -5); two harnesses that disagree are not evidence for it
RET_CANDS = ['lrank', 'rg_lrk', 'unranked2', 'prpg', 'dprpg', 'age2', 'top', 'top5', 'grade', 'on3', 'r247', 'btrec', 'bpm', 'bpm3', 'obpm', 'dbpm', 'bpm_rel', 'obpm_rel', 'dbpm_rel', 'bpm_x_age', 'trend', 'min_per', 'usg', 'ast', 'to', 'stl', 'blk',
             'orb', 'drb', 'ft', 'tp', 'tpa100', 'ftr', 'rim', 'ortg', 'porpag', 'dporpag', 'power', 'age', 'young',
             'bpm_x_young', 'ht', 'ht_g', 'guard', 'big', 'yr', 'nprev', 'transfer', 'splus', 'pxpm'] + (['pxpm_age'] if os.environ.get('CBB_PXPM_AGE') == '1' else [])
# the xBPM ridge's inputs: the FV candidates (less Stat+, which failed the xBPM forward test, and pARKPM: walk-forward next-season
# team R2 .7348 -> .7353, player r flat, Nov 26 2026) plus the terms that passed it
# pxpm2 (Nov 26 2026, scripts/research/xpm_swap_nov26/xxpm.py): with the target moved to rARKPM, walk-forward 2012-25 next-season
# team R2 .7718 -> .7768 over the whole roster (t 7.8, 14/14); the box form alone was a tie (t 1.7)
XB_RET = [k for k in RET_CANDS if k not in ('splus', 'pxpm')] + ['waa', 'mates_war', 'tal_team', 'tr_up', 'tr_down', 'pxpm2']
XB_NEW = NEW_CANDS + ['mates_war', 'tal_team']


def fold_of(pid): return int(hashlib.md5(str(pid).encode()).hexdigest(), 16) % FOLDS


def folds_of(rows):
    """each row's CV fold: r['fold'] when a caller sets one (e.g. whole college classes, scripts/cbb_fv_core.py), else
    a hash of the player (his boards stay together)"""
    return np.array([r['fold'] if 'fold' in r else fold_of(r['pid']) for r in rows])


def matrix(rows, cols):
    X = np.array([[(r['f'].get(k) if r['f'].get(k) is not None else np.nan) for k in cols] for r in rows], float)
    return X


class Std:
    def __init__(self, X, clip=4):
        self.clip = clip
        ok = ~np.isnan(X)
        cnt = np.maximum(ok.sum(0), 1)
        self.m = np.where(ok, X, 0).sum(0) / cnt
        self.s = np.sqrt(np.where(ok, (X - self.m) ** 2, 0).sum(0) / cnt)
        # a sparse hinge (top-25 recruit, mostly 0) is scaled by its spread where it's on, with 0 kept at 0: scaled by
        # the whole sample's SD, the No. 1 and No. 20 recruits would both sit past the 4-SD cap
        for j in range(X.shape[1]):
            col = X[ok[:, j], j]
            nz = col[col != 0]
            if len(col) and len(nz) < 0.2 * len(col) and len(nz) > 10:
                self.m[j] = 0.0; self.s[j] = float(np.sqrt((nz ** 2).mean()))
        self.s[~(self.s > 0)] = 1
    def __call__(self, X):
        Z = (X - self.m) / self.s
        # a missing grade sits at the mean; z capped at 4 SD so a sparse hinge (top-5 recruit: SD .04) can't extrapolate
        return np.clip(np.nan_to_num(Z), -self.clip, self.clip) if self.clip else np.nan_to_num(Z)


def logit_fit(Z, y, lam):
    n, k = Z.shape
    A = np.hstack([np.ones((n, 1)), Z]); w = np.zeros(k + 1)
    w[0] = math.log(max(y.mean(), 1e-4) / max(1 - y.mean(), 1e-4))
    P = np.eye(k + 1) * lam; P[0, 0] = 1e-3
    for _ in range(60):
        p = 1 / (1 + np.exp(-(A @ w)))
        g = A.T @ (p - y) + P @ w
        H = (A * np.maximum(p * (1 - p), 1e-9)[:, None]).T @ A + P
        step = np.linalg.solve(H, g)
        step *= min(1.0, 2.0 / max(1e-12, np.abs(step).max()))   # damped: no step moves a weight by more than 2
        w -= step
        if np.abs(step).max() < 1e-7: break
    return w


def ridge_fit(Z, y, lam):
    n, k = Z.shape
    A = np.hstack([np.ones((n, 1)), Z])
    P = np.eye(k + 1) * lam; P[0, 0] = 0
    return np.linalg.solve(A.T @ A + P, A.T @ y)


LADDER = [30, 40, 50, 60]   # rungs: P(FV >= t | FV >= the rung below), a continuation-ratio ladder
TOP_MEAN = 67.0             # mean realized FV of the 60+ careers (2008-19 college exits; set in main)


def expected(P):
    """E[FV] from the cumulative rung probabilities: 20 + 10 x P(30+) + 10 x P(40+) + 10 x P(50+) + (TOP_MEAN - 50) x P(60+)."""
    return FLOOR + 10 * P[:, 0] + 10 * P[:, 1] + 10 * P[:, 2] + (TOP_MEAN - 50) * P[:, 3]


def ladder_parts(W, top, z, steps=32):
    """each driver's share of E[FV] over the average player (every z at 0), adding up exactly to E[FV](z) - E[FV](0):
    integrated gradients on the straight path 0 -> z (midpoint rule, exact gradient of the ladder), the tiny remainder
    spread by size. Drop-one shares (E minus E with that driver at its mean) don't add up: at the top of the board they
    summed to about twice the move (FV inputs audit, Nov 2 2026). W: the rung weight vectors [bias, w...]."""
    z = np.asarray(z, float)
    Wm = np.array([np.asarray(w, float) for w in W])               # rungs x (1 + drivers)
    t = (np.arange(steps) + 0.5) / steps
    Z = t[:, None] * z[None, :]
    A = np.clip(Wm[:, 0][None, :] + Z @ Wm[:, 1:].T, -30, 30)       # steps x rungs
    c = 1 / (1 + np.exp(-A)); P = np.cumprod(c, axis=1)
    coef = np.array([10.0, 10.0, 10.0, top - 50.0])
    # dE/dz = sum_k coef_k dP_k/dz, dP_k/dz = P_k sum_{j<=k} (1 - c_j) w_j
    S = np.cumsum((1 - c)[:, :, None] * Wm[None, :, 1:], axis=1)    # steps x rungs x drivers
    g = ((coef[None, :] * P)[:, :, None] * S).sum(1).mean(0)
    parts = g * z

    def ev(zz):
        cs = 1 / (1 + np.exp(-np.clip(Wm[:, 0] + Wm[:, 1:] @ zz, -30, 30))); ps = np.cumprod(cs)
        return FLOOR + coef @ ps
    rem = ev(z) - ev(np.zeros_like(z)) - parts.sum()
    a = np.abs(parts)
    if a.sum() > 0: parts = parts + rem * a / a.sum()
    return parts


def predict(model, X):
    """P(NBA) = P(FV >= 30), the cumulative rung probabilities, and E[FV]."""
    Z = model['std'](X[:, model['idx']])
    A = np.hstack([np.ones((len(Z), 1)), Z])
    C = np.column_stack([1 / (1 + np.exp(-np.clip(A @ w, -30, 30))) for w in model['w']])
    P = np.cumprod(C, axis=1)
    return P[:, 0], P, expected(P)


def fit(rows, X, idx, lam, clip=4):
    y = np.array([r['y'] for r in rows], float)
    std = Std(X[:, idx], clip); Z = std(X[:, idx])
    ws = []
    lams = lam if isinstance(lam, (list, tuple)) else [lam] * len(LADDER)
    for j, t in enumerate(LADDER):
        on = y >= (LADDER[j - 1] if j else -1)
        ws.append(logit_fit(Z[on], (y[on] >= t).astype(float), lams[j] * max(1.0, on.sum() / 1000)))   # small upper rungs keep a full penalty
    return {'std': std, 'idx': idx, 'w': ws}


def rung_dev(P, y):
    out = []
    for j, t in enumerate(LADDER):
        on = y >= (LADDER[j - 1] if j else -1)
        prev = P[on, j - 1] if j else np.ones(on.sum())
        c = np.clip(P[on, j] / np.maximum(prev, 1e-9), 1e-6, 1 - 1e-6)
        o = (y[on] >= t).astype(float); m = np.clip(o.mean(), 1e-6, 1 - 1e-6)
        out.append(-(o * np.log(c) + (1 - o) * np.log(1 - c)).sum() / -(o * np.log(m) + (1 - o) * np.log(1 - m)).sum())
    return out


def deviance(P, y):
    """mean over the rungs of OOS deviance / null deviance, each rung on the players who reached the rung below: who
    becomes a starter or an All-Star weighs as much as who reaches the NBA (an error on E[FV] alone is ruled by the
    many who never do)."""
    return float(np.mean(rung_dev(P, y)))


def cv_error(rows, X, idx, lam=1.0, clip=4):
    y = np.array([r['y'] for r in rows], float)
    folds = folds_of(rows)
    P = np.zeros((len(rows), len(LADDER))); errs = []
    for k in np.unique(folds):
        tr, te = folds != k, folds == k
        m = fit([r for r, t in zip(rows, tr) if t], X[tr], idx, lam, clip)
        P[te] = predict(m, X[te])[1]
        errs.append(deviance(P[te], y[te]))
    return deviance(P, y), np.array(errs), expected(P)


_POOL = {}


def _drop_job(args):
    j, idx, lam = args
    rows, X = _POOL['rows'], _POOL['X']
    e, fe, _ = cv_error(rows, X, [i for i in idx if i != j], lam)
    return j, e, fe


def drop_one(rows, X, idx, lam):
    """OOS deviance with each driver left out, in parallel: [(rise over the full set, j, per-fold deviance)]."""
    import multiprocessing as mp
    base, _, _ = cv_error(rows, X, idx, lam)
    _POOL['rows'], _POOL['X'] = rows, X
    with mp.get_context('fork').Pool(min(4, os.cpu_count() or 1)) as pool:
        res = pool.map(_drop_job, [(j, idx, lam) for j in idx])
    return [(e - base, j, fe) for j, e, fe in res]


def select(rows, cands, label):
    X = matrix(rows, cands)
    idx = list(range(len(cands)))
    # penalty per rung (a rung's deviance depends on its own weights only): the CV best of the grid; a rung the
    # drivers can't call goes to a near-flat fit at the top of the grid
    y = np.array([r['y'] for r in rows], float)
    folds = folds_of(rows)
    nf = len(np.unique(folds)); min_folds = min(MIN_FOLDS, nf - 1)
    grid = (1, 3, 10, 30, 100, 300, 1000)
    devs = []
    for g in grid:
        P = np.zeros((len(rows), len(LADDER)))
        for k in np.unique(folds):
            tr, te = folds != k, folds == k
            P[te] = predict(fit([r for r, t in zip(rows, tr) if t], X[tr], idx, g), X[te])[1]
        devs.append(rung_dev(P, y))
    lam = [grid[int(np.argmin([d[j] for d in devs]))] for j in range(len(LADDER))]
    print(f'{label}: penalty per rung {lam}; OOS deviance/null per rung {[round(min(d[j] for d in devs), 3) for j in range(len(LADDER))]}')
    err, ferr, _ = cv_error(rows, X, idx, lam)
    log = []
    # bulk pass: drop every driver whose removal doesn't raise OOS deviance, re-test, until none
    while len(idx) > 1:
        trial = drop_one(rows, X, idx, lam)
        bad = sorted((d, j) for d, j, fe in trial if d <= 0)
        if not bad: break
        # two near-copies (log rank and the top-25 hinge, BPM and role BPM) each look useless while the other is in:
        # drop at most one of any correlated pair per pass, so the other is re-tested alone
        C = np.corrcoef(np.nan_to_num(X[:, idx] - np.nanmean(X[:, idx], 0)), rowvar=False)
        pos = {j: k for k, j in enumerate(idx)}
        pick = []
        for d, j in bad:
            if all(abs(C[pos[j], pos[q]]) < 0.6 for _, q in pick): pick.append((d, j))
        bad = pick
        for d, j in bad: log.append({'drop': cands[j], 'oos_change': round(-d * 100, 4)})
        idx = [i for i in idx if i not in {j for _, j in bad}]
        err, ferr, _ = cv_error(rows, X, idx, lam)
    # evidence for each kept driver: OOS deviance when it alone is removed, and in how many folds that hurts. A driver
    # that helps in fewer than MIN_FOLDS of the folds is noise the ridge happened to like: drop the weakest, re-test
    while True:
        kept = [{'driver': cands[j], 'j': j, 'oos_gain': round(d * 100, 3), 'folds_helped': int((fe > ferr).sum())} for d, j, fe in drop_one(rows, X, idx, lam)]
        weak = [k for k in kept if k['folds_helped'] < min_folds or k['oos_gain'] <= 0]
        if not weak or len(idx) <= 1: break
        w = min(weak, key=lambda k: (k['folds_helped'], k['oos_gain']))
        log.append({'drop': w['driver'], 'oos_change': -w['oos_gain'], 'folds_helped': w['folds_helped']})
        idx = [i for i in idx if i != w['j']]
        err, ferr, _ = cv_error(rows, X, idx, lam)
    for k in kept: k.pop('j')
    kept.sort(key=lambda k: -k['oos_gain'])
    r2 = 1 - err
    print(f'{label}: {len(rows)} board rows, OOS pseudo-R2 (mean over rungs) {r2:.4f}, lam {lam}; kept {[k["driver"] for k in kept]}')
    for k in kept: print(f'   {k["driver"]:12s} OOS +{k["oos_gain"]:.3f}%  folds {k["folds_helped"]}/{nf}')
    return {'cands': cands, 'kept': [cands[i] for i in idx], 'idx': idx, 'lam': lam, 'r2': r2, 'evidence': kept, 'dropped': log}


def auc(score, y):
    o = np.argsort(score); r = np.empty(len(score)); r[o] = np.arange(1, len(score) + 1)
    pos = y.astype(bool); n1 = pos.sum(); n0 = len(y) - n1
    return float((r[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else None


def spearman(a, b):
    ra = np.argsort(np.argsort(a)); rb = np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def model_json(sel, m):
    return {'kept': sel['kept'], 'mean': [round(float(x), 6) for x in m['std'].m], 'sd': [round(float(x), 6) for x in m['std'].s],
            'ladder': LADDER, 'topMean': TOP_MEAN, 'w': [[round(float(x), 6) for x in w] for w in m['w']],
            'r2': round(sel['r2'], 4), 'lam': sel['lam'], 'evidence': sel['evidence'], 'dropped': sel['dropped']}


def xbpm_fit(rows, cands):
    """xARKPM, projected college ARKPM (rARKPM) this season: ridge on the same inputs, rows weighted by minutes (capped at 600).
    The target was BPM (xBPM) until Nov 26 2026; rows without an rARKPM (no game logs) fall back on BPM."""
    rr = [r for r in rows if r['bpm_now'] is not None and r['mpt_now'] >= 100]
    X = matrix(rr, cands); std = Std(X); Z = std(X)
    y = np.array([r['xpm_now'] if r.get('xpm_now') is not None else r['bpm_now'] for r in rr]); w = np.array([min(600, r['mpt_now']) for r in rr]) / 600
    A = np.hstack([np.ones((len(Z), 1)), Z]); P = np.eye(A.shape[1]) * 50; P[0, 0] = 0
    b = np.linalg.solve((A * w[:, None]).T @ A + P, (A * w[:, None]).T @ y)
    pred = A @ b
    r = float(np.corrcoef(pred, y)[0, 1])
    return {'cols': cands, 'mean': [round(float(x), 6) for x in std.m], 'sd': [round(float(x), 6) for x in std.s],
            'w': [round(float(x), 6) for x in b], 'r': round(r, 3)}


def xb_block(rows):
    xb = {grp: xbpm_fit([r for r in rows if r['year'] in range(2010, 2027) and r['f']['newcomer'] == (grp == 'newcomer')], cands)
          for grp, cands in (('newcomer', XB_NEW), ('returner', XB_RET))}
    print('xARKPM r:', {g: v['r'] for g, v in xb.items()})
    return xb


def scarcity(rows, years):
    """how many players on an average preseason board went on to each realized FV (or better)."""
    out = {}
    for fv, _, _ in TIERS:
        if fv == FLOOR: continue
        out[fv] = round(float(np.mean([sum(1 for r in rows if r['year'] == y and r['y'] >= fv) for y in years])), 2)
    return out


VALIDITY = 1.0   # set in main: how far a board rank is from the outcome rank it predicts (see validity)


def rank_normal(v):
    """normal scores of a vector's ranks (ties share their mean rank)."""
    v = np.asarray(v, float); o = np.argsort(v, kind='stable'); r = np.empty(len(v)); r[o] = np.arange(1, len(v) + 1)
    for x in np.unique(v):
        m = v == x
        if m.sum() > 1: r[m] = r[m].mean()
    nd = __import__('statistics').NormalDist()
    return np.array([nd.inv_cdf(min(max(q, 1e-9), 1 - 1e-9)) for q in r / (len(v) + 1)])


def validity(rows):
    """latent validity of the out-of-fold score: the polyserial correlation of its normal score (within each board)
    with the outcome tier (the ordinal 20 / 30 / ... / 80 ladder, a latent normal cut at the tiers' shares). Plain
    correlation would be pulled down by the 95% of players tied at 20."""
    from statistics import NormalDist
    nd = NormalDist()
    x, t = [], []
    tiers = sorted(fv for fv, _, _ in TIERS)
    for yr in TRAIN:
        ix = [r for r in rows if r['year'] == yr]
        x += list(rank_normal([r['e'] for r in ix])); t += [sum(1 for c in tiers if r['y'] >= c) - 1 for r in ix]
    x, t = np.array(x), np.array(t, float)
    r = np.corrcoef(x, t)[0, 1]
    cum = np.cumsum([np.mean(t == k) for k in range(len(tiers))])[:-1]   # thresholds between adjacent tiers
    dens = sum(nd.pdf(nd.inv_cdf(min(max(c, 1e-9), 1 - 1e-9))) for c in cum)   # unit steps between tier indices
    return round(float(min(0.99, r * t.std() / dens)), 3)


def tune_shrink(rows, cuts):
    """the shrink r for exp_rank, picked on the out-of-fold training boards: with r = 1 the board hands out exactly
    as many grades as careers that reach them, but a forecast misses, so its top grades overshoot what those players
    became. r is set so that inside each 5-point band from 30 up, the graded FV matches the mean of what the players
    graded there went on to (weighted by sqrt players). Oct 21 2026: r .81 (the 75th percentile target gave .92)."""
    global VALIDITY
    log = []
    for r in np.round(np.arange(0.60, 1.001, 0.01), 2):
        VALIDITY = float(r)
        err = wsum = 0.0
        bands = defaultdict(lambda: ([], []))
        for yr in TRAIN:
            ix = [x for x in rows if x['year'] == yr]
            g, _, gx = grade(np.array([x['e'] for x in ix]), cuts)
            for x, a in zip(ix, gx):
                if a >= 30: bands[tier_of(a)][0].append(a); bands[tier_of(a)][1].append(x['y'])
        for t, (ga, ya) in bands.items():
            if len(ga) < 8: continue
            w = math.sqrt(len(ga)); err += w * (np.mean(ya) - np.mean(ga)) ** 2; wsum += w
        log.append((float(r), round(math.sqrt(err / wsum), 2)))
    best = min(log, key=lambda t: t[1])[0]
    VALIDITY = best
    return best, log


def exp_rank(scores):
    """the scarcity rank a board rank predicts, as football does it: the score as a normal score z within the board,
    expected talent r x z (r = the board's out-of-sample validity), and the rank of that talent on the board.
    A rank-1 score on a 5,000-player board (z 3.5) with r .85 is expected talent 3.0: about the 7th best outcome."""
    from statistics import NormalDist
    nd = NormalDist(); n = len(scores)
    z = rank_normal(scores)
    return np.array([max(0.5, n * (1 - nd.cdf(VALIDITY * x))) for x in z])


def grade(scores, cuts):
    """FV from rank on the board, in steps of 1: the top cuts[t] players are t or better (scarcity), and inside a band
    the FV runs from t to the next cut by log rank. 80 is the top of the scale. Below the 30 cut the FV runs 29 to 20
    by log rank down the rest of the board. Returns (FV, plus, FV with decimals); plus is always False (kept for older readers)."""
    order = np.argsort(-scores, kind='stable')   # ties keep board order (the board sorts the same way)
    fvx = np.full(len(scores), float(FLOOR))
    tiers = sorted(cuts.items(), key=lambda t: -t[0])
    n30 = cuts.get(30, 0)
    er = exp_rank(scores)
    for k, i in enumerate(order, 1):
        rank = max(float(er[i]), 0.5) if VALIDITY < 1 else k
        prev_n, prev_t = 0.0, 85
        for t, n in tiers:
            if rank <= max(n, 0.5) + 1e-9:
                lo, hi = max(prev_n, 0.5), max(n, 0.5)
                top = 80.0 if t == 80 else prev_t
                x = t + (top - t) * (math.log(hi) - math.log(max(rank, lo))) / max(1e-9, math.log(hi) - math.log(lo)) if hi > lo else t
                fvx[i] = min(80.0, x, prev_t - 0.01) if t < 80 else 80.0
                break
            prev_n, prev_t = n, t
        else:
            # below the 30 cut: 29.99 down to 20 by log rank over the rest of the board
            lo, hi = max(n30, 1.0), float(len(order))
            fvx[i] = FLOOR + 9.99 * (math.log(hi) - math.log(rank)) / max(1e-9, math.log(hi) - math.log(lo))
    fv = np.floor(fvx + 1e-9)
    return fv, np.zeros(len(scores), bool), fvx


def pav(x, y, w):
    """pool adjacent violators: the non-decreasing fit of y on sorted x (weights w), as (x, y) knots"""
    vals, wts, xs = [], [], []
    for xi, yi, wi in zip(x, y, w):
        vals.append(yi); wts.append(wi); xs.append([xi, wi])
        while len(vals) > 1 and vals[-2] > vals[-1]:
            ww = wts[-2] + wts[-1]; v = (vals[-2] * wts[-2] + vals[-1] * wts[-1]) / ww
            xs[-2:] = [[(xs[-2][0] * xs[-2][1] + xs[-1][0] * xs[-1][1]) / ww, ww]]; vals[-2:] = [v]; wts[-2:] = [ww]
    return np.array([a for a, _ in xs]), np.array(vals)


def emap_fit(rows, e, cuts):
    """the absolute grade (FV grades talent, not where a player ranks on his season's board): one
    fixed, non-decreasing map from E[FV] to the 20-80 grade. The rank ladder (grade) still sets the scale: on each
    2009-16 board it gives every E a grade, and the map is the mean of those grades at each E pooled over the eight
    boards (quantile bins, finer at the top, then PAV). So the scale's level and spread are the ladder's (and the
    outcome odds, fv_dist, still read it), but a player's grade no longer depends on who else is on the board or how
    many players it lists: the same E is the same FV in any season."""
    e = np.asarray(e, float); yr = np.array([r['year'] for r in rows]); g = np.zeros(len(e))
    for Y in sorted(set(yr)):
        m = yr == Y; g[m] = grade(e[m], cuts)[2]
    qs = np.unique(np.quantile(e, np.r_[np.linspace(0, .9, 10), 1 - np.geomspace(.1, 2e-4, 60)]))
    b = np.clip(np.searchsorted(qs, e, side='right') - 1, 0, len(qs) - 1)
    kx, ky, kw = [], [], []
    for j in np.unique(b):
        m = b == j; kx.append(float(e[m].mean())); ky.append(float(g[m].mean())); kw.append(float(m.sum()))
    o = np.argsort(kx)
    kx, ky = pav(np.array(kx)[o], np.array(ky)[o], np.array(kw)[o])
    # past the last knot: the slope of the top quarter of the knots carries on (to 80)
    n = max(2, len(kx) // 4); top = np.polyfit(kx[-n:], ky[-n:], 1)[0]
    return {'e': [round(float(v), 4) for v in kx], 'g': [round(float(v), 3) for v in ky], 'topSlope': round(float(max(top, 0.0)), 4)}


def grade_abs(scores, M):
    """FV from E[FV] through the fixed map (emap_fit): (FV, plus, FV with decimals), as grade() returns"""
    x, g = np.array(M['e']), np.array(M['g'])
    sc = np.asarray(scores, float)
    fvx = np.interp(sc, x, g) + M.get('topSlope', 0) * np.maximum(0, sc - x[-1])
    fvx = np.clip(fvx, FLOOR, 80.0)
    return np.floor(fvx + 1e-9), np.zeros(len(sc), bool), fvx


def live_grade(scores, fit):
    """the board's grade for its E[FV] scores (after the board stage when it was kept): the absolute map in
    data/cbb_fit.json emap, or the rank ladder for a fit written before it"""
    M = fit.get('emap')
    if M:
        stage = (fit.get('boards') or {}).get('keep')
        C = live_cal() if stage else None      # the map refit on the live arithmetic (scripts/cbb_live_cal.py, Dec 2 2026)
        return grade_abs(scores, C['pre'] if C else M['stage' if stage else 'model'])
    global VALIDITY
    VALIDITY = fit.get('validity', 1.0)
    return grade(np.asarray(scores, float), {int(k): v for k, v in fit['cuts'].items()})


_CAL = {}


def live_cal():
    """the live board's two maps fit on its own arithmetic (data/cbb_live_cal.json, scripts/cbb_live_cal.py): 'pre' in
    place of emap.stage, 'end' in place of data/cbb_end_map.json. None when the file is missing or not kept."""
    if 'v' not in _CAL:
        try:
            C = json.load(open(os.path.join(D.ROOT, 'data', 'cbb_live_cal.json')))
            _CAL['v'] = C if C.get('keep') else None
        except (OSError, ValueError):
            _CAL['v'] = None
    return _CAL['v']


SCALE_CLASSES = range(2008, 2017)   # careers whose college ended 2008-2016: ten-plus NBA seasons to show a peak


def xpm_scale(careers):
    """the 20-80 scale on NBA impact: FV t starts at the peak ARKPM that as many careers reached as reached role tier t
    (cbb_link TIERS: as many 80s as 3x All-NBA careers, as many 45s as two-year starters). The scarcity of each grade
    stays the role ladder's, the order inside it is ARKPM. Between cut points the FV runs linear in ARKPM; 20 = non-NBA."""
    cs = [c for c in careers if c['last'] in SCALE_CLASSES]
    nba = sorted((c['nba']['peakXpm'] for c in cs if c['nba']['games'] >= 1 and c['nba']['peakXpm'] is not None), reverse=True)
    thr = {}
    for fv, _, _ in TIERS:
        if fv == FLOOR: continue
        n = sum(1 for c in cs if c['nba']['fv'] >= fv)
        thr[fv] = nba[min(n, len(nba)) - 1]
    return thr


def peak_h(c, H):
    """best 3 of the career's first H NBA seasons after college (each season's ARKPM shrunk to -2 by 500 MP, padded at
    -2.5), None for no NBA games"""
    if c['nba']['games'] < 1: return None
    v = sorted((x for y, x in c['nba'].get('xs', []) if c['last'] < y <= c['last'] + H), reverse=True) + [-2.5] * 3
    return round(sum(v[:3]) / 3, 2)


def scale_h(careers, H):
    """xpm_scale on the H-season peak: as many 2008-16 careers at FV t or better as reached role tier t, so an FV on
    the short horizon is as rare as on the whole career"""
    cs = [c for c in careers if c['last'] in SCALE_CLASSES]
    nba = sorted((peak_h(c, H) for c in cs if c['nba']['games'] >= 1), reverse=True)
    return {fv: nba[min(sum(1 for c in cs if c['nba']['fv'] >= fv), len(nba)) - 1] for fv, _, _ in TIERS if fv != FLOOR}


def horizon_fv(careers):
    """each career's training outcome (#20, Oct 25 2026): the FV of its peak over a common horizon, the first HORIZON
    NBA seasons after college (fewer for a career that hasn't had them, at least MIN_H), on that horizon's own scale.
    The whole-career peak gave a 2009 class 17 seasons to find its best three and a 2020 class six. None = too recent."""
    sc = {h: scale_h(careers, h) for h in range(MIN_H, HORIZON + 1)}
    for c in careers:
        h = min(HORIZON, NBA_LAST - c['last'])
        if h < MIN_H: c['nba']['fvh'] = None; continue
        x = peak_h(c, h); ts = sorted(sc[h])
        c['nba']['fvh'] = float(FLOOR) if x is None else round(float(np.interp(x, [sc[h][t] for t in ts], ts)), 2)
    return sc


def xpm_fv(c, thr):
    if c['nba']['games'] < 1 or c['nba']['peakXpm'] is None: return float(FLOOR)
    ts = sorted(thr)
    return round(float(np.interp(c['nba']['peakXpm'], [thr[t] for t in ts], ts)), 2)


def tier_of(y):
    return max([t for t, _, _ in TIERS if y >= t] or [FLOOR])


def fv_table(careers, cuts, thr):
    """the measured FV scale: each FV band's peak ARKPM range, the NBA roles inside it, peak BPM / DPM, counts, draft slot."""
    classes = SCALE_CLASSES
    old = {80: 7.2, 70: 5.6, 60: 2.9, 55: 1.8, 50: 1.2, 45: 0.9}
    ts = sorted(thr)
    out = []
    for fv, label, _ in TIERS:
        cs = [c for c in careers if c['last'] in classes and tier_of(c['nba']['fvx']) == fv]
        med = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
        vals = lambda k: [c['nba'][k] for c in cs if c['nba'].get(k) is not None]
        picks = [c['nba']['pick'] for c in cs if c['nba']['pick']]
        roles = defaultdict(int)
        for c in cs: roles[c['nba']['role']] += 1
        hi = next((thr[t] for t in ts if t > fv), None)
        out.append({'fv': fv, 'role': max(roles, key=roles.get) if roles else label, 'roleShare': round(max(roles.values()) / len(cs), 2) if cs else None,
                    'xpmLo': thr.get(fv), 'xpmHi': hi, 'n': len(cs), 'perClass': round(len(cs) / len(classes), 2), 'perBoard': cuts.get(fv),
                    'peakXpm': med(vals('peakXpm')), 'peakBpm': med(vals('peak')), 'peakDpm': med(vals('peakDpm')), 'oldDpm': old.get(fv),
                    'medPick': med(picks), 'drafted': round(len(picks) / len(cs), 3) if cs else None})
    return out


# ---------------------------------------------------------------- the board stage: draft-board consensus
BOARDS = os.environ.get('CBB_BOARDS', '/mnt/project-files/cbb/boards')
CONS_FILL = -math.log(150)   # -ln rank of a player on neither final board


def june_ranks():
    """-ln June consensus rank by (draft year, name): the mean over ESPN's and NBADraft.net's final boards, a board
    that leaves him off counting him at 1.5 x its depth (as the international model reads them)."""
    import csv
    rk = defaultdict(dict)
    for src, f in (('espn', 'espn.csv'), ('ndn', 'nbadraftnet.csv')):
        with open(os.path.join(BOARDS, f), newline='', encoding='utf-8') as fh:
            for r in csv.DictReader(fh):
                if r['rank']: rk[(int(r['draft_year']), D.norm(r['name']))][src] = int(r['rank'])
    depth = defaultdict(dict)
    for (y, k), v in rk.items():
        for s, x in v.items(): depth[y][s] = max(depth[y].get(s, 0), x)
    return {(y, k): float(np.mean([-math.log(v.get(s, 1.5 * depth[y].get(s, 100))) for s in ('espn', 'ndn')])) for (y, k), v in rk.items()}


def june_schools():
    """the schools the June boards list for each (draft year, name), to tell same-name players apart"""
    import csv
    out = defaultdict(set)
    for f in ('espn.csv', 'nbadraftnet.csv'):
        with open(os.path.join(BOARDS, f), newline='', encoding='utf-8') as fh:
            for r in csv.DictReader(fh):
                if r['rank'] and r.get('school'): out[(int(r['draft_year']), D.norm(r['name']))].add(r['school'])
    return out


def nc_espn():
    """No Ceilings boards {draft year: {date: {name key: rank}}} and ESPN final boards {draft year: {name key: rank}}"""
    import csv
    nc = defaultdict(lambda: defaultdict(dict)); es = defaultdict(dict)
    with open(os.path.join(BOARDS, 'noceilings.csv'), newline='', encoding='utf-8') as fh:
        for r in csv.DictReader(fh): nc[int(r['draft_year'])][r['board_date']][D.norm(r['name'])] = int(r['rank'])
    with open(os.path.join(BOARDS, 'espn.csv'), newline='', encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            if r['rank']: es[int(r['draft_year'])][D.norm(r['name'])] = int(r['rank'])
    return nc, es


def preseason_att():
    """the June rank a preseason board rank predicts: -ln(ESPN final rank) on -ln(No Ceilings' first board rank),
    2022-26 classes (off the final board = 1.5 x its depth): intercept, slope, residual spread."""
    nc, es = nc_espn()
    X, Y = [], []
    for y in sorted(nc):
        if not es.get(y): continue
        b = nc[y][min(nc[y])]; dep = max(es[y].values())
        for k, r in b.items(): X.append(-math.log(r)); Y.append(-math.log(es[y].get(k, 1.5 * dep)))
    X, Y = np.array(X), np.array(Y)
    b, a = np.polyfit(X, Y, 1)
    return {'a': round(float(a), 4), 'b': round(float(b), 4), 'sd': round(float(np.std(Y - a - b * X, ddof=2)), 4), 'n': len(X),
            'r': round(float(np.corrcoef(X, Y)[0, 1]), 3)}


def top_realized(rows, e, n=10):
    """mean realized FV of each board's top n by e, averaged over the boards"""
    yr = np.array([r['year'] for r in rows]); y = np.array([r['y'] for r in rows], float); out = []
    for Y in sorted(set(yr)):
        m = yr == Y; out.append(y[m][np.argsort(-e[m], kind='stable')][:n].mean())
    return float(np.mean(out))


def board_stage(train, ranks):
    """a second ladder on two inputs, the model's out-of-fold E[FV] and where the June boards had him (-ln consensus
    rank, CONS_FILL if on neither), fit on the 2009-16 boards; kept only if it lowers out-of-sample deviance in 4 of 5
    folds. For the live board the June rank is unknown: a player on the preseason boards gets the June rank his
    preseason rank predicts (preseason_att), one on none gets the chance of making a June board and the rank he would
    get there, each from his E[FV] (fit on the same rows), all averaged over their spread. Unclipped (FV audit, Oct 26 2026):
    E is standardized over ~37k rows that sit mostly at the 20 floor (mean 20.6, SD 1.8), so the usual 4 SD cap made every
    E above ~27.8 one input and left the top of the board to the boards alone (each board's top 10 realized 43.0 against
    47.8 for E by itself; unclipped 52.1). Kept only if it doesn't order the top 10 worse than E alone."""
    rr = []
    # a name two players share that season goes to the one at the school the boards list (Derrick Williams of
    # Richmond once took Arizona's No. 2 rank; FV audit, Oct 26 2026)
    import names as N
    sch, seen = june_schools(), defaultdict(int)
    for r in train: seen[(r['year'], D.norm(r['name']))] += 1
    for r in train:
        k = (r['year'] + 0, D.norm(r['name']))
        v = ranks.get(k)
        if v is not None and seen[k] > 1 and not any(N.same_team(r['team'], x) for x in sch.get(k, ())): v = None
        rr.append({'pid': r['pid'], 'y': r['y'], 'year': r['year'], 'raw': r['e'], 'f': {'e': r['e'], 'lr': v if v is not None else CONS_FILL, 'on': v is not None}})
    y = np.array([r['y'] for r in rr], float)
    folds = folds_of(rr)
    res = {}
    for name, cols in (('model', ['e']), ('model + boards', ['e', 'lr'])):
        X = matrix(rr, cols); idx = list(range(len(cols)))
        devs = []
        for g in (1, 3, 10, 30, 100, 300):
            P = np.zeros((len(rr), len(LADDER)))
            for k in np.unique(folds):
                tr, te = folds != k, folds == k
                P[te] = predict(fit([r for r, t in zip(rr, tr) if t], X[tr], idx, g, None), X[te])[1]
            devs.append(rung_dev(P, y))
        lam = [(1, 3, 10, 30, 100, 300)[int(np.argmin([d[j] for d in devs]))] for j in range(len(LADDER))]
        err, ferr, e = cv_error(rr, X, idx, lam, None)
        res[name] = {'r2': round(1 - err, 4), 'folds': ferr, 'lam': lam, 'auc_nba': round(auc(e, y >= 30), 3), 'auc_starter': round(auc(e, y >= 45), 3),
                     'top10': round(top_realized(rr, e), 2), '_oof': e}
    helped = int((res['model + boards']['folds'] < res['model']['folds']).sum())
    # and the top of the board: pseudo-R2 and AUC barely see it, so the stage must not order each board's top 10 worse
    # than the model's E alone
    top0 = round(top_realized(rr, np.array([r['raw'] for r in rr])), 2)
    keep = helped >= MIN_FOLDS and res['model + boards']['r2'] > res['model']['r2'] and res['model + boards']['top10'] >= top0
    X = matrix(rr, ['e', 'lr'])
    m = fit(rr, X, [0, 1], res['model + boards']['lam'], None)
    # the chance of a June board and the rank there, from E[FV]
    e = np.array([r['raw'] for r in rr]); on = np.array([r['f']['on'] for r in rr], float); lr = np.array([r['f']['lr'] for r in rr])
    em, es = float(e.mean()), float(e.std())
    A = np.column_stack([np.ones(len(e)), (e - em) / es]); w = np.array([math.log(on.mean() / (1 - on.mean())), 0.0])
    for _ in range(100):
        p = 1 / (1 + np.exp(-np.clip(A @ w, -30, 30)))
        step = np.linalg.solve((A * np.maximum(p * (1 - p), 1e-9)[:, None]).T @ A + 1e-6 * np.eye(2), A.T @ (p - on))
        w -= step * min(1.0, 1.0 / max(1e-12, np.abs(step).max()))
    w = np.array([w[0] - w[1] * em / es, w[1] / es])      # back on the E[FV] scale
    d = np.polyfit(e[on == 1], lr[on == 1], 1)
    sd = float(np.std(lr[on == 1] - np.polyval(d, e[on == 1]), ddof=2))
    out = {'keep': bool(keep), 'foldsHelped': helped, 'model': {k: v for k, v in res['model'].items() if k not in ('folds', '_oof')},
           'withBoards': {k: v for k, v in res['model + boards'].items() if k not in ('folds', '_oof')}, 'rows': len(rr), 'onBoards': int(on.sum()),
           'mean': [round(float(x), 6) for x in m['std'].m], 'sd': [round(float(x), 6) for x in m['std'].s],
           'w': [[round(float(x), 6) for x in ww] for ww in m['w']], 'topMean': TOP_MEAN, 'fill': CONS_FILL,
           'onLogit': [round(float(x), 6) for x in w], 'onRank': [round(float(x), 6) for x in d], 'onSd': round(sd, 4), 'att': preseason_att(),
           'clip': None, 'top10Model': top0, '_oof': [float(v) for v in res['model + boards']['_oof']], '_rr': rr}
    print(f"board stage: OOS pseudo-R2 {res['model']['r2']} -> {res['model + boards']['r2']}, better in {helped}/{FOLDS} folds; "
          f"AUC NBA {res['model']['auc_nba']} -> {res['model + boards']['auc_nba']}; top 10 realized {top0} (E) -> "
          f"{res['model + boards']['top10']}; z max {float(np.nanmax(np.abs((X - m['std'].m) / m['std'].s))):.2f}; kept {keep}")
    return out


PRE_SIMS = 5   # simulated preseason boards per training season (preseason_sim)


def preseason_sim(rr, C, sims=PRE_SIMS, seed=7):
    """what the live board knows, on the 2009-16 boards: the board stage refit out of fold (June ranks, C's penalties)
    and applied through board_e to simulated preseason draft boards, the way the live board applies it to today's.
    A player on a June board draws a first-board rank from the 2022-26 players whose ESPN final rank was nearest his
    June rank (No Ceilings' first board, or off it); players the June boards left off fill the first board's other
    places, picked by the chance his E gives of a board. Returns sims x rows E[FV]."""
    rng = np.random.default_rng(seed)
    nc, es = nc_espn()
    pairs, off, sizes = [], [], []
    for y in sorted(nc):
        if not es.get(y): continue
        b = nc[y][min(nc[y])]; sizes.append(len(b))
        pairs += [(rk, b.get(k, 0)) for k, rk in es[y].items()]
        off.append([rk for k, rk in b.items() if k not in es[y]])
    pairs = np.array(pairs, float); off_per = np.mean([len(o) for o in off]); off_rk = sum(off, []); size = int(np.mean(sizes))
    lj = np.log(pairs[:, 0])
    folds = folds_of(rr); X = matrix(rr, ['e', 'lr']); Cs = {}
    for k in np.unique(folds):
        tr = folds != k
        m = fit([r for r, t in zip(rr, tr) if t], X[tr], [0, 1], C['withBoards']['lam'], None)
        Cs[k] = dict(C, mean=list(m['std'].m), sd=list(m['std'].s), w=[list(w) for w in m['w']])
    yr = np.array([r['year'] for r in rr]); E = np.zeros((sims, len(rr)))
    for s in range(sims):
        for Y in sorted(set(yr)):
            ix = np.where(yr == Y)[0]; pre = {}
            for i in ix:
                if not rr[i]['f']['on']: continue
                near = pairs[np.argsort(np.abs(lj + rr[i]['f']['lr']), kind='stable')[:15]]
                b = near[rng.integers(len(near)), 1]
                if b: pre[i] = -math.log(b)
            offs = [i for i in ix if not rr[i]['f']['on']]
            pe = 1 / (1 + np.exp(-(C['onLogit'][0] + C['onLogit'][1] * np.array([rr[i]['raw'] for i in offs]))))
            for i in rng.choice(offs, size=min(int(rng.poisson(off_per)), len(offs)), replace=False, p=pe / pe.sum()):
                pre[i] = -math.log(off_rk[rng.integers(len(off_rk))])
            on = sorted(pre, key=lambda i: -pre[i])          # rerank the simulated first board 1..size
            pre = {i: -math.log(j) for j, i in enumerate(on[:size], 1)}
            for i in ix: E[s, i] = board_e(rr[i]['raw'], pre.get(i), Cs[folds[i]], C['att'])[0]
    return E


def emap_cal(rows, E, tail=4e-3):
    """the live board's map, E[FV] -> grade (FV audit, Oct 30 2026): the grade whose headline (fv_dist.at_mean, the mean
    of its outcome odds) is the mean outcome of the 2009-16 players at that E, on the live information (E: sims x rows
    from preseason_sim). The rank-ladder map (emap_fit) carries the shrink r tuned on the model-only score over to a
    sharper one: on simulated preseason boards it left each board's top 25 2.2 FV under what they became (t 2.9, under
    on 7/8 boards; top 3 5.2 under). Leave-one-board-out, this map has top-25 bias -0.3 and MSE 219.5 -> 213.0 (t -1.3),
    and on the June boards 166.6 -> 148.4 (t -8.4, 8/8). Quantile bins of E (the finest the top tail share of rows),
    the grade per bin, then PAV; past the last knot the top quarter's slope."""
    from fv_dist import at_mean, cbb_z
    G = np.arange(FLOOR, 80.001, 0.25)
    grp = [(r['yr'], bool(r['f']['newcomer']), POS3.get(r['brole'], 'F')) for r in rows]
    curves = {k: np.array([at_mean('cbb', float(g), cbb_z(k[0], k[1], k[2], float(g))) for g in G]) for k in set(grp)}
    gi = {k: j for j, k in enumerate(curves)}; CV = np.array(list(curves.values()))
    S = len(E); e = np.asarray(E, float).ravel(); y = np.tile([r['y'] for r in rows], S); g_ix = np.tile([gi[k] for k in grp], S)
    qs = np.unique(np.quantile(e, np.r_[np.linspace(0, .9, 10), 1 - np.geomspace(.1, tail, 60)]))
    b = np.clip(np.searchsorted(qs, e, side='right') - 1, 0, len(qs) - 1)
    kx, ky, kw = [], [], []
    for j in np.unique(b):
        m = b == j
        curve = (np.bincount(g_ix[m], minlength=len(CV)) @ CV) / m.sum()      # the bin's mean headline at each grade
        kx.append(float(e[m].mean())); ky.append(float(np.interp(y[m].mean(), curve, G)) if y[m].mean() > curve[0] else float(FLOOR)); kw.append(float(m.sum()))
    o = np.argsort(kx)
    kx, ky = pav(np.array(kx)[o], np.array(ky)[o], np.array(kw)[o])
    n = max(2, len(kx) // 4); top = np.polyfit(kx[-n:], ky[-n:], 1)[0]
    return {'e': [round(float(v), 4) for v in kx], 'g': [round(float(v), 3) for v in ky], 'topSlope': round(float(max(top, 0.0)), 4),
            'kind': 'calibration (live info: simulated preseason boards)', 'sims': S}


_GH = np.polynomial.hermite_e.hermegauss(9)


def board_e(e, lr_pre, C, att=None, live=False):
    """E[FV] and P(NBA) after the board stage, for a player whose model E[FV] is e and whose preseason consensus is
    -ln rank lr_pre (None when no board lists him). Returns (e, p) unchanged when the stage wasn't kept. att: the
    preseason -> June rank map to use (default today's, _att). live: the live board, where a player on none of today's
    boards also gets the off-board fit (scripts/data/cbb_board_absent.json, scripts/cbb_board_absent.py) and keeps the lower of
    the two (Nov 18 2026: the E-only term overcredited E 33+ players off the boards by +4 to +5)."""
    if not C or not C.get('keep'): return e, None
    mu, sd, W = np.array(C['mean']), np.array(C['sd']), [np.array(w) for w in C['w']]

    def at(lr):
        z = (np.array([e, max(lr, C['fill'])]) - mu) / sd
        if C.get('clip', 4): z = np.clip(z, -4, 4)
        ps = np.cumprod([1 / (1 + math.exp(-max(-30, min(30, w[0] + w[1:] @ z)))) for w in W])
        return np.array([ps[0], FLOOR + 10 * (ps[0] + ps[1] + ps[2]) + (C['topMean'] - 50) * ps[3]])

    def spread(m, s):
        return sum(wt * at(m + s * x) for x, wt in zip(*_GH)) / _GH[1].sum()
    if lr_pre is not None:
        a = att or _att(C); v = spread(a['a'] + a['b'] * lr_pre, a['sd'])
    else:
        def off(A):
            p_on = 1 / (1 + math.exp(-max(-30, min(30, A['onLogit'][0] + A['onLogit'][1] * e))))
            return (1 - p_on) * at(C['fill']) + p_on * spread(A['onRank'][0] * e + A['onRank'][1], A['onSd'])
        v = off(C)
        A = board_absent() if live else None
        if A:
            v2 = off(A)
            if v2[1] < v[1]: v = v2
    return float(v[1]), float(v[0])


_ABS = {}


def board_absent():
    """the kept off-board fit (scripts/data/cbb_board_absent.json), None when missing or not kept"""
    if 'v' not in _ABS:
        try:
            A = json.load(open(os.path.join(D.ROOT, 'scripts', 'data', 'cbb_board_absent.json')))
            _ABS['v'] = A if A.get('keep') else None
        except (OSError, ValueError):
            _ABS['v'] = None
    return _ABS['v']


_ATT = {}


def _att(C):
    """the preseason -> June rank map for today's boards: C['att'] until late February, then the map by days to the
    draft (scripts/cbb_boards.py live_att)."""
    if 'v' not in _ATT:
        import cbb_boards
        _ATT['v'] = cbb_boards.live_att(C)
    return _ATT['v']


def live_consensus(names_teams):
    """-ln consensus rank on the current boards (scripts/data/cbb_boards, cbb_mock.consensus) for each (name, team),
    None when no board lists him."""
    import cbb_boards as CB
    LB = CB.live_boards()          # with each board's recency weight
    if not LB: return [None] * len(names_teams)
    import cbb_mock as M
    ppl = M.consensus([b['rows'] for b in LB], [b['w'] for b in LB])
    idx = M.build_index([{'name': p['name'], 'school': p['school'], 'cons': p['cons']} for p in ppl.values()])
    import names as N
    # the matcher's last step takes the name alone when the boards list one player by it; the D-I board can hold two
    # (Duke's and Kent State's Cameron Williams), so a cross-school hit counts only for a name the D-I board has once
    many = defaultdict(int)
    for n, _ in names_teams:
        many[N.key(n)] += 1
    out = []
    for n, t in names_teams:
        m = M.match(n, t, idx)
        if m and many[N.key(n)] > 1 and not N.same_team(m.get('school') or '', t or ''):
            m = None
        out.append(-math.log(m['cons']) if m else None)
    return out


def row_dev(P, y):
    """each row's share of deviance(P, y) (rows x rungs; the rows sum to it): the per-row out-of-sample loss the
    paired tests read"""
    out = np.zeros((len(y), len(LADDER)))
    for j, t in enumerate(LADDER):
        on = y >= (LADDER[j - 1] if j else -1)
        prev = P[on, j - 1] if j else np.ones(on.sum())
        c = np.clip(P[on, j] / np.maximum(prev, 1e-9), 1e-6, 1 - 1e-6)
        o = (y[on] >= t).astype(float); m = np.clip(o.mean(), 1e-6, 1 - 1e-6)
        null = -(o * np.log(m) + (1 - o) * np.log(1 - m)).sum()
        out[on, j] = -(o * np.log(c) + (1 - o) * np.log(1 - c)) / (null * len(LADDER))
    return out


def nested(rows, cands, label):
    """out-of-fold E[FV] with the driver selection redone inside each outer fold (#26, Oct 25 2026): the outer folds hold
    out whole college classes (r['cls']), so the folds that pick the drivers never score them and the shrink,
    calibration and past-board grades read honest forecasts. (The shrink stays .81 on these: the old reuse of the
    selection folds didn't inflate it.)"""
    folds = np.array([r['cls'] for r in rows])
    P = np.zeros((len(rows), len(LADDER))); kept = []
    for k in np.unique(folds):
        a = [r for r, f in zip(rows, folds) if f != k]; b = np.where(folds == k)[0]
        sel = select(a, cands, f'{label} (outer fold {k})')
        m = fit(a, matrix(a, sel['kept']), list(range(len(sel['kept']))), sel['lam'])
        P[b] = predict(m, matrix([rows[i] for i in b], sel['kept']))[1]
        kept.append(sel['kept'])
    return P, kept


def ledger(rows, sel, grp, held_rows):
    """drop-one re-scoring of each kept driver through the shared harness (scripts/harness.py), per-row out-of-sample
    rung deviance with and without it, paired, clustered by college class. tune: the training boards, out of fold
    with whole classes held out; held: the 2017-19 boards, fit on the training boards (players on them left out),
    scored on the common-horizon outcome. BH over the board's drivers sets the verdict (keep q <= .10; drop when held
    out is no worse without it; else watch); harness_rescore.py reads these rows into data/model_ledger.json."""
    import harness as H
    y = np.array([r['y'] for r in rows], float); cls = np.array([r['cls'] for r in rows])
    seen = {r['pid'] for r in rows}
    hr = [r for r in held_rows if r['pid'] not in seen]
    yh = np.array([r['yh'] for r in hr], float); clh = np.array([r['last'] for r in hr])
    X = matrix(rows, sel['kept']); Xh = matrix(hr, sel['kept']); idx = list(range(len(sel['kept'])))
    def loss(ix):
        P = np.zeros((len(rows), len(LADDER)))
        for k in np.unique(cls):
            tr, te = cls != k, cls == k
            P[te] = predict(fit([r for r, t in zip(rows, tr) if t], X[tr], ix, sel['lam']), X[te])[1]
        Ph = predict(fit(rows, X, ix, sel['lam']), Xh)[1]
        return row_dev(P, y).sum(1) * 100, row_dev(Ph, yh).sum(1) * 100
    lf, hf = loss(idx); out = []
    for j, name in enumerate(sel['kept']):
        lw, hw = loss([i for i in idx if i != j])
        out.append(H.record(f'cbb_board:{grp}:{name}', H.paired(lf, lw, cls), H.paired(hf, hw, clh),
                            tune_loss=(float(lf.sum()), float(lw.sum())), held_loss=(float(hf.sum()), float(hw.sum()))))
    H.judge(out)
    for r in out:
        print(f"   {r['term']:34s} tune t {r['tune']['t']:6.2f} held t {r['held']['t']:6.2f} z {r['z']:5.2f} q {r['q']:.3f} {r['verdict']}")
    return out


def main():
    careers = json.load(open(os.path.join(D.CACHE, 'careers.json')))
    thr = xpm_scale(careers)
    print('peak ARKPM where each FV starts:', thr)
    for c in careers: c['nba']['fvx'] = xpm_fv(c, thr)
    hsc = horizon_fv(careers)
    print(f'peak ARKPM where each FV starts, first {HORIZON} NBA seasons:', hsc[HORIZON])
    set_context(careers)
    by_pid = {c['pid']: c for c in careers}
    rows = []
    for c in careers:
        for i, s in enumerate(c['seasons']):
            if s['year'] < 2009: continue
            rows.append({'pid': c['pid'], 'cls': (c['last'] - 2009) % FOLDS, 'name': c['name'], 'team': s['team'], 'brole': s['role'], 'conf': s['conf'], 'yr': s['yr'], 'ht': s['ht'],
                         'year': s['year'], 'last': c['last'], 'y': c['nba']['fvx'], 'yh': c['nba']['fvh'], 'yfull': c['nba']['fvx'], 'role': c['nba']['role'], 'peak': c['nba']['peak'], 'xpm': c['nba']['peakXpm'],
                         'pick': c['nba']['pick'], 'draft': c['nba']['draft'], 'f': features(c, i),
                         'bpm_now': s['bpm'], 'xpm_now': XH.get(c['pid'], s['year'], 'xpm', s['bpm']), 'mpt_now': (s['mp'] or 0) * (s['gp'] or 0)})
    # the fit rows read pARKPM point in time (the walking refit in scripts/cbb_xpm_hist.py), as the held-out test did: the
    # frozen coefficients have seen each row's next season, which would overweight the term
    for r in rows:
        if r['f'].get('pxpm2') is not None and not r['f']['newcomer']:
            c = by_pid[r['pid']]; pv = [s['year'] for s in c['seasons'] if s['year'] < r['year']]
            v = XH.get(r['pid'], pv[-1], 'px2') if pv else None
            if v is not None: r['f']['pxpm2'] = v
    if '--xbpm' in sys.argv:   # refit the xARKPM block alone, everything else in the fit file as it is
        fj = json.load(open(OUT))   # not `fit`: that name is the function main() calls below
        fj['xbpm'] = xb_block(rows)
        json.dump(fj, open(OUT, 'w'), indent=1)
        return
    train = [r for r in rows if r['year'] in TRAIN and r['last'] <= 2020]
    held = [r for r in rows if r['year'] in HELD and r['yh'] is not None]
    global TOP_MEAN
    tops = [c['nba']['fvx'] for c in careers if c['last'] in SCALE_CLASSES and c['nba']['fvx'] >= 60]
    TOP_MEAN = round(float(np.mean(tops)), 2)
    print(f'mean FV of the 60+ careers: {TOP_MEAN} ({len(tops)} careers)')
    models, nest, books = {}, {}, {}
    for grp, cands in (('newcomer', NEW_CANDS), ('returner', RET_CANDS)):
        tr = [r for r in train if r['f']['newcomer'] == (grp == 'newcomer')]
        sel = select(tr, cands, grp)
        X = matrix(tr, sel['kept'])
        m = fit(tr, X, list(range(len(sel['kept']))), sel['lam'])
        books[grp] = ledger(tr, sel, grp, [r for r in held if r['f']['newcomer'] == (grp == 'newcomer')])
        # out-of-fold predictions for the training boards (what the past-season grades, the shrink and the calibration
        # read), the selection redone inside each fold
        P, ks = nested(tr, cands, grp)
        for r, e in zip(tr, expected(P)): r['oof'] = float(e)
        y = np.array([r['y'] for r in tr], float)
        nest[grp] = {'r2': round(1 - deviance(P, y), 4), 'kept': ks}
        print(f'{grp}: nested OOS pseudo-R2 {nest[grp]["r2"]} (selection inside each fold) vs {sel["r2"]:.4f} (selection on all)')
        models[grp] = (sel, m)

    def score(rs):
        out = np.zeros(len(rs)); p = np.zeros(len(rs))
        for grp, (sel, m) in models.items():
            ix = [i for i, r in enumerate(rs) if r['f']['newcomer'] == (grp == 'newcomer')]
            if not ix: continue
            pp, _, e = predict(m, matrix([rs[i] for i in ix], sel['kept']))
            out[ix] = e; p[ix] = pp
        return out, p

    e_all, p_all = score(rows)
    for r, e, p in zip(rows, e_all, p_all):
        r['e'] = r.get('oof', float(e)); r['p'] = float(p)
    cuts = scarcity(train, TRAIN)
    print('players per preseason board at each FV or better:', cuts)
    global VALIDITY
    lat = validity(train)
    print('latent validity (polyserial, out of fold):', lat)
    VALIDITY, shrink_log = tune_shrink(train, cuts)
    print('board shrink r (graded FV = the mean outcome):', VALIDITY, shrink_log)

    # backtests
    y = np.array([r['y'] for r in train], float); e = np.array([r['e'] for r in train])
    bt = {'train': {'boards': f'{TRAIN[0]}-{TRAIN[-1]}', 'rows': len(train), 'corr': round(float(np.corrcoef(e, y)[0, 1]), 3),
                    'spearman_nba': round(spearman(e[y >= 30], y[y >= 30]), 3), 'auc_nba': round(auc(e, y >= 30), 3)}}
    tops = []
    for yr in TRAIN:
        b = sorted([r for r in train if r['year'] == yr], key=lambda r: -r['e'])[:10]
        tops.append(np.mean([r['y'] for r in b]))
    bt['train']['top10_realized_fv'] = round(float(np.mean(tops)), 1)
    print('training boards, out of fold:', bt['train'])
    fwd = []
    for yr in TEST:
        ix = [r for r in rows if r['year'] == yr]
        sc = np.array([r['e'] for r in ix]); picked = np.array([r['draft'] == yr for r in ix])
        top = sorted(ix, key=lambda r: -r['e'])[:60]
        ranks = {id(r): k for k, r in enumerate(sorted(ix, key=lambda r: -r['e']), 1)}
        pk = [(ranks[id(r)], r['pick']) for r in ix if r['draft'] == yr]
        rho = spearman(np.array([a for a, b in pk], float), np.array([b for a, b in pk], float)) if len(pk) > 5 else None
        t10 = [r for r in top[:10]]
        fwd.append({'year': yr, 'auc_picked': round(auc(sc, picked), 3), 'top60_picked': sum(1 for r in top if r['draft'] == yr),
                    'top10_first_round': sum(1 for r in t10 if r['pick'] and r['pick'] <= 30 and r['draft'] and r['draft'] <= yr + 3),
                    'picked': int(picked.sum()), 'rho_rank_pick': round(rho, 3) if rho else None})
        print('  ', fwd[-1])
    bt['forward'] = fwd
    # the same test for the plain recruiting rank / last season BPM, as the yardsticks
    def yard(key):
        res = []
        for yr in TEST:
            ix = [r for r in rows if r['year'] == yr]
            sc = np.array([(r['f'].get(key) if r['f'].get(key) is not None else -99) for r in ix], float)
            res.append(auc(sc, np.array([r['draft'] == yr for r in ix])))
        return round(float(np.mean(res)), 3)
    bt['yardsticks'] = {'model': round(float(np.mean([f['auc_picked'] for f in fwd])), 3), 'recruit_rank': yard('lrank'), 'last_bpm': yard('bpm')}
    print('mean AUC picked that June:', bt['yardsticks'])

    # projected college BPM
    xb = xb_block(rows)

    # the absolute grade (emap_fit): one map for the model's E (past boards, calibration) and one for E after the board
    # stage (the live board reads the stage), each fit on its own out-of-fold scores
    # the stage map is fit on the live board's information, simulated preseason boards (preseason_sim, emap_cal; Oct 30
    # 2026): the ladder map fit on the June-informed score left the live board's top 25 about 2 FV low
    cons = board_stage(train, june_ranks())
    cons.pop('_oof'); rr = cons.pop('_rr')
    emap = {'model': emap_fit(train, [r['e'] for r in train], cuts), 'stage': emap_cal(train, preseason_sim(rr, cons))}
    print('absolute grade, E[FV] -> FV:', {k: list(zip(v['e'][-6:], v['g'][-6:])) for k, v in emap.items()})
    # past-season grades: every preseason board 2010-2026 as the model graded it (out of fold for 2009-2016 boards,
    # forward for later ones), top PAST_N per board, with what became of each player
    past = []
    for yr in range(2010, 2027):
        ix = [r for r in rows if r['year'] == yr]
        sc = np.array([r['e'] for r in ix])
        fv, plus, fvx = grade_abs(sc, emap['model'])
        order = np.argsort(-sc)[:PAST_N]
        for k, i in enumerate(order, 1):
            r = ix[i]
            past.append([yr, k, r['name'], r['team'], r['conf'], r['yr'], r['ht'], int(fv[i]), bool(plus[i]), round(float(fvx[i]), 2),
                         round(r['p'], 4), int(r['yfull']) if r['last'] <= 2020 or r['yfull'] > 20 else None,
                         (('peak ARKPM %+.1f, ' % (round(r['xpm'], 1) + 0.0) if r['yfull'] > 20 and r['xpm'] is not None else '') + r['role']) if r['last'] <= 2020 or r['yfull'] > 20 else None,
                         r['draft'], r['pick'], 1 if r['f']['newcomer'] else 0, POS3.get(r['brole'], 'F'), r['brole']])
    # calibration: on the training boards (out of fold), what the players graded at each FV went on to do
    cal = defaultdict(list)
    for yr in TRAIN:
        ix = [r for r in train if r['year'] == yr]
        g, _, _ = grade_abs(np.array([r['e'] for r in ix]), emap['model'])
        for r, t in zip(ix, g): cal[tier_of(t)].append(r['y'])
    calib = {t: {'n': len(v), 'meanFv': round(float(np.mean(v)), 1), 'nba': round(float(np.mean([x >= 30 for x in v])), 3),
                 'starter': round(float(np.mean([x >= 45 for x in v])), 3), 'star': round(float(np.mean([x >= 60 for x in v])), 3)}
             for t, v in sorted(cal.items(), reverse=True)}
    print(f'graded FV -> outcome ({TRAIN[0]}-{TRAIN[-1] % 100} boards, out of fold):', calib)
    fit_out = {'asof': __import__('datetime').date.today().isoformat(), 'train': f'{TRAIN[0]}-{TRAIN[-1]}', 'floor': FLOOR,
               'models': {g: model_json(sel, m) for g, (sel, m) in models.items()}, 'xbpm': xb, 'cuts': cuts,
               'fvTable': fv_table(careers, cuts, thr), 'xpmCuts': thr, 'validity': VALIDITY, 'calib': calib, 'backtest': bt,
               'boards': cons, 'emap': emap, 'horizon': {'seasons': HORIZON, 'min': MIN_H, 'xpmCuts': hsc[HORIZON], 'note': 'the held-out ledger outcome (horizon_fv)'}}
    for g in fit_out['models']:
        fit_out['models'][g]['ledger'] = books[g]; fit_out['models'][g]['nested'] = nest[g]
    json.dump(fit_out, open(OUT, 'w'), indent=1)
    # every 2009-20 board row's out-of-fold (training) or forward E[FV], for the research gates (scripts/cbb_fv_core.py)
    json.dump([[r['pid'], r['year'], r['last'], int(r['f']['newcomer']), round(r['e'], 4), r['yh'], r['yfull']] for r in rows if r['year'] <= 2020],
              open(os.path.join(D.CACHE, 'fit_oof.json'), 'w'), separators=(',', ':'))
    json.dump({'cols': ['season', 'rk', 'name', 'team', 'conf', 'cls', 'ht', 'fv', 'plus', 'fvx', 'nbaP', 'outcome', 'role', 'draft', 'pick', 'new', 'pos', 'role0'],
               'rows': past}, open(os.path.join(D.ROOT, 'static', 'data', 'cbb-past.json'), 'w'), separators=(',', ':'))
    # the headline at the mean outcome (fvg the grade) and the calibration by headline FV (cbb_fit.json calibMean)
    import fv_dist
    fv_dist.past_at_mean(quiet=True)
    print(f'wrote {OUT} and static/data/cbb-past.json ({len(past)} rows, at the mean outcome)')


if __name__ == '__main__':
    main()
