#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NFL rate metric on the WAR board (stdlib, called by scripts/nfl_war.py's build). Fit: scripts/nfl_rate_research.py.

Rows get
    xp    rXP/60: points of margin over an average regular at his sub-position per 60 scrimmage snaps, this season
          ((WAA - special teams WAR) x 35.5 / snaps x 60)
    pxp   pXP/60: the rate that carries forward (data/nfl_rate_fit.json form: seasons S to date, S-1, S-2 at snap weights
          1 / .7 / .5, shrunk to a prior by K snaps per group; form marcelM's prior is the sub-position mean moved by
          the market's read of him, scripts/nfl_market.py: draft slot on a rookie deal, cap share of his contract after)
    q     1 when qualified: 40% of his team's snaps on his side so far (the ARKV regular line)
    xv60  ARKV/60: the same rate from ARKV alone ((ARKV - the average regular's value at his snaps) x 35.5 / snaps x 60), the
          descriptive rate (ARKMETRICS audit, Dec 17 2026: weeks 1-9 rate x weeks 10+ snaps -> weeks 10+ team margin,
          qualified players, R2 .379 for rXP/60 against .508, t -5.39, 8 of 8 seasons)

Form marcelC (Dec 17 2026): rXP/60 is .6 of an AV rate and .4 of an ARKV rate, and the two carry forward at different
speeds, so each part runs through the marcelM form with its own K, means and market slopes (model.comp) and pXP/60 is
(1 - a) x pAV + a x pARKV with a = the board's ARKV weight (model.comp.a). A season with no ARKV (before 2018) counts its AV
part twice, as the board does. History rows carry both parts ([snaps, points, group, AV points, ARKV points]).
"""
import gzip
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIT = os.path.join(ROOT, 'data', 'nfl_rate_fit.json')
HIST = os.path.join(HERE, 'data', 'nfl_rate_hist.json.gz')
PTS_PER_WIN = 35.5
PER = 60
QUAL = 0.4
MARCEL = (1.0, 0.7, 0.5)
GROUPS = ('QB', 'RB', 'WR', 'TE', 'OL', 'DL', 'LB', 'DB')


def row_of(p):
    """the rate inputs of one board row (None for specialists and rows without a sub-position)"""
    if p.get('_sub') is None or p.get('_g') not in GROUPS or p.get('waa') is None or p['sn'] <= 0:
        return None
    waa = p['_war'] - (p.get('stw') or 0.0) - p['_avg']
    tg = max(1, p.get('_tg') or 17)
    r = {'id': p['id'], 'sub': p['_sub'], 'grp': p['_g'], 'sn': p['sn'], 'pts': waa * PTS_PER_WIN,
         'shr': p['sh'] * 17 / tg, 'age': p.get('ax') or p.get('age')}
    if p.get('_wav') is not None:      # the two parts of the rate: AV WAR and ARKV, each over the average regular
        r['pa'] = (p['_wav'] - p['_avg']) * PTS_PER_WIN
        r['px'] = ((p['_wav'] if p.get('_xv') is None else p['_xv']) - p['_avg']) * PTS_PER_WIN
        r['hx'] = 0 if p.get('_xv') is None else 1
    return r


def rate(r):
    return r['pts'] / r['sn'] * PER if r['sn'] else 0.0


def comp_pred(C, H, MK, pid, y, r):
    """marcelC: (pXP/60, the market's shift of the prior) for row r of season y; C = model.comp, H = the history file"""
    g, a = r['grp'], C['a']
    sig = MK.signal(pid, y) if MK else None
    tot = shift = 0.0
    for key, w, hi in (('av', 1 - a, 3), ('xv', a, 4)):
        c = C[key]
        prior = c['m'].get(r['sub'], 0.0)
        k = f'{g}:{sig[0]}' if sig else None
        if k in c['mq'].get('b', {}):
            d = c['mq']['b'][k] * (sig[1] - c['mq']['xb'][k])
            prior += d; shift += w * d
        P, S = r['pa' if key == 'av' else 'px'] * PER, r['sn']
        for i, wt in enumerate(MARCEL[1:], 1):
            h = H.get(str(y - i), {}).get(pid)
            if h and h[2] == g:
                P += wt * (h[hi] if len(h) > hi else h[1]) * PER; S += wt * h[0]
        tot += w * (P + c['K'][g] * prior) / (S + c['K'][g])
    return tot, shift


def attach(out, y):
    try:
        fit = json.load(open(FIT))
        with gzip.open(HIST, 'rt') as f:
            H = json.load(f)
    except (OSError, ValueError) as e:
        return print(f'nfl war: rate skipped ({e!r})')
    M = fit['model']
    use = fit.get('kept')
    mq = M.get('mq') or {}
    MK = None
    if fit['form'] in ('marcelM', 'marcelC'):
        import nfl_market as MK
        if not MK.load(fresh=True):      # without the files the prior is the sub-position mean (plain Marcel)
            MK = None
    n = 0
    for p in out:
        r = row_of(p)
        if not r:
            continue
        p['xp'] = round(rate(r), 2)
        if r.get('hx'):
            p['xv60'] = round(r['px'] / r['sn'] * PER, 2)
        if r['shr'] >= QUAL:
            p['q'] = 1
        if not use:
            continue
        g = r['grp']
        if fit['form'] == 'marcelC' and 'pa' in r:
            v, sh = comp_pred(M['comp'], H, MK, p['id'], y, r)
            p['pxp'] = round(v, 2)
            if sh:
                p['_mq'] = round(sh, 3)
            n += 1
            continue
        prior = M['m'].get(r['sub'], 0.0)
        if fit['form'] in ('marcelP', 'marcelA'):
            prior += M['b'].get(g, 0.0) * (r['shr'] - M['xb'].get(g, 0.0))
        if MK:
            s = MK.signal(p['id'], y)
            k = f'{g}:{s[0]}' if s else None
            if k in mq.get('b', {}):
                prior += mq['b'][k] * (s[1] - mq['xb'][k])
                p['_mq'] = round(mq['b'][k] * (s[1] - mq['xb'][k]), 3)
        P, S = r['pts'] * PER, r['sn']
        if fit['form'] != 'shrink1':
            for i, w in enumerate(M['marcel'][1:], 1):
                h = H.get(str(y - i), {}).get(p['id'])
                if h and h[2] == g:
                    P += w * h[1] * PER; S += w * h[0]
        k = M['K'][g]
        v = (P + k * prior) / (S + k)
        if fit['form'] == 'marcelA' and r['age'] is not None:
            c = M['age'].get(g, (0.0, 0.0))
            v += c[0] * max(0.0, r['age'] - 27) + c[1] * max(0.0, 27 - r['age'])
        p['pxp'] = round(v, 2)
        n += 1
    print(f'nfl war: rate for {n} players')
