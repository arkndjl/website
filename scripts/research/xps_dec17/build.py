#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""XPS research, step 1: per player-season parts and the on-field ridge (PM) from nflverse play-by-play + participation.

    python3 scripts/research/xps_dec17/build.py [--lam]     # --lam: pick the ridge weight by fivefold CV first

Reads the parquet files in scripts/.cache/nfl/xps/ (nflverse-data releases: pbp, pbp_participation, rosters,
pfr_advstats week files). Writes scripts/.cache/nfl/xps/ps.parquet (one row a player-season, every part's numerator
and denominator, PM and its snaps) and odd/even half rows for the split-half reliability (half.parquet).
"""
import json
import os
import sys
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import lsqr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
C = os.path.join(ROOT, 'scripts', '.cache', 'nfl', 'xps')
YEARS = list(range(2016, 2026))
EDGE_RUSH = 1.5    # sacks + QB hits a 100 defensive snaps that makes a roster OLB an EDGE (nfl_war.py's line)

PB = ['game_id', 'play_id', 'season_type', 'week', 'posteam', 'defteam', 'play_type', 'epa', 'qb_epa', 'wp', 'qb_dropback',
      'qb_kneel', 'qb_spike', 'qb_scramble', 'two_point_attempt', 'pass', 'rush', 'pass_attempt', 'rush_attempt', 'sack',
      'interception', 'complete_pass', 'cp', 'cpoe', 'passer_id', 'rusher_id', 'receiver_player_id', 'yards_gained',
      'receiving_yards', 'yards_after_catch', 'xyac_mean_yardage', 'first_down', 'success', 'penalty', 'penalty_player_id',
      'penalty_yards', 'sack_player_id', 'half_sack_1_player_id', 'half_sack_2_player_id', 'qb_hit_1_player_id',
      'qb_hit_2_player_id', 'tackle_for_loss_1_player_id', 'tackle_for_loss_2_player_id', 'solo_tackle_1_player_id',
      'solo_tackle_2_player_id', 'assist_tackle_1_player_id', 'assist_tackle_2_player_id', 'tackle_with_assist_1_player_id',
      'tackle_with_assist_2_player_id', 'pass_defense_1_player_id', 'pass_defense_2_player_id', 'interception_player_id',
      'forced_fumble_player_1_player_id', 'fumbled_1_player_id', 'fumble_lost', 'aborted_play']
PT = ['nflverse_game_id', 'play_id', 'offense_players', 'defense_players', 'was_pressure']


def group_of(pos, rush):
    """position group from the roster label; rush = sacks + QB hits a 100 defensive snaps (OLB split)"""
    if pos in ('QB',):
        return 'QB'
    if pos in ('RB', 'FB', 'HB'):
        return 'RB'
    if pos == 'WR':
        return 'WR'
    if pos == 'TE':
        return 'TE'
    if pos in ('T', 'G', 'C', 'OT', 'OG', 'OL', 'LT', 'RT', 'LG', 'RG'):
        return 'OL'
    if pos in ('DE', 'EDGE'):
        return 'EDGE'
    if pos in ('DT', 'NT', 'DL'):
        return 'IDL'
    if pos == 'OLB':
        return 'EDGE' if rush >= EDGE_RUSH else 'LB'
    if pos in ('ILB', 'MLB', 'LB'):
        return 'LB'
    if pos == 'CB':
        return 'CB'
    if pos in ('FS', 'SS', 'S', 'SAF', 'DB'):
        return 'S'
    return None


def season(y):
    pb = pd.read_parquet(os.path.join(C, f'play_by_play_{y}.parquet'), columns=PB)
    pb = pb[pb.season_type == 'REG']
    pt = pd.read_parquet(os.path.join(C, f'pbp_participation_{y}.parquet'), columns=PT)
    m = pb.merge(pt, left_on=['game_id', 'play_id'], right_on=['nflverse_game_id', 'play_id'], how='left')
    m['odd'] = m.week % 2
    # scrimmage plays the on-field credit reads
    scr = m[m.play_type.isin(['pass', 'run']) & m.epa.notna() & (m.qb_kneel != 1) & (m.qb_spike != 1)
            & (m.two_point_attempt != 1) & (m.aborted_play != 1) & m.wp.between(.02, .98)
            & m.offense_players.notna() & m.defense_players.notna()].copy()
    scr['db'] = (scr['pass'] == 1).astype(int)
    off = scr.offense_players.str.split(';')
    dfn = scr.defense_players.str.split(';')
    S = defaultdict(lambda: defaultdict(float))     # (pid, half) -> part sums; half 'all', 0, 1
    pos = defaultdict(Counter)
    team = defaultdict(Counter)

    def add(pid, half, k, v=1.0):
        if isinstance(pid, str) and pid:
            S[(pid, 'all')][k] += v
            S[(pid, half)][k] += v

    pres = scr.was_pressure.map({True: 1.0, False: 0.0, 'TRUE': 1.0, 'FALSE': 0.0})
    for ps, ds, db, h, tm, dt, pr, sk, ep, su in zip(off, dfn, scr.db, scr.odd, scr.posteam, scr.defteam,
                                                    pres, scr.sack, scr.epa, scr.success):
        for i, p in enumerate(ps):
            add(p, h, 'osn'); add(p, h, 'odb' if db else 'orun')
            if db and pr == pr:
                add(p, h, 'oprn'); add(p, h, 'opr', pr)
            if db:
                add(p, h, 'osk', sk)
            else:
                add(p, h, 'orunepa', ep)
            team[p][tm] += 1
        for i, p in enumerate(ds):
            add(p, h, 'dsn'); add(p, h, 'ddb' if db else 'drun')
            if not db:
                add(p, h, 'drunfail', 1 - su)
            team[p][dt] += 1
    # play credit (scrimmage plays)
    for r in scr.itertuples(index=False):
        h = r.odd
        if r.qb_dropback == 1 and isinstance(r.passer_id, str):
            q = r.passer_id
            add(q, h, 'qdb'); add(q, h, 'qepa', r.qb_epa if r.qb_epa == r.qb_epa else r.epa)
            add(q, h, 'qsk', r.sack); add(q, h, 'qint', r.interception)
            if r.cpoe == r.cpoe:
                add(q, h, 'qcpn'); add(q, h, 'qcpoe', r.cpoe)
            if r.qb_scramble == 1:
                add(q, h, 'qscr'); add(q, h, 'qscrepa', r.epa)
        if r.play_type == 'run' and r.qb_scramble != 1 and isinstance(r.rusher_id, str):
            q = r.rusher_id
            add(q, h, 'car'); add(q, h, 'carepa', r.epa); add(q, h, 'carsu', r.success)
            if r.fumble_lost == 1 and r.fumbled_1_player_id == q:
                add(q, h, 'fum')
        if r.pass_attempt == 1 and r.sack != 1 and isinstance(r.receiver_player_id, str):
            q = r.receiver_player_id
            add(q, h, 'tgt'); add(q, h, 'tgtepa', r.epa)
            if r.complete_pass == 1:
                add(q, h, 'ryd', r.receiving_yards if r.receiving_yards == r.receiving_yards else 0.0)
                if r.first_down == 1:
                    add(q, h, 'rfd')
                if r.xyac_mean_yardage == r.xyac_mean_yardage and r.yards_after_catch == r.yards_after_catch:
                    add(q, h, 'yacn'); add(q, h, 'yacoe', r.yards_after_catch - r.xyac_mean_yardage)
            if r.cp == r.cp:
                add(q, h, 'cpn'); add(q, h, 'cpoe', r.complete_pass - r.cp)
        # defense credit
        if r.pass_attempt == 1 or r.qb_dropback == 1:
            for k, w in ((r.sack_player_id, 1.0), (r.half_sack_1_player_id, .5), (r.half_sack_2_player_id, .5)):
                add(k, h, 'dsack', w)
            for k in (r.qb_hit_1_player_id, r.qb_hit_2_player_id):
                add(k, h, 'dhit')
            for k in (r.pass_defense_1_player_id, r.pass_defense_2_player_id):
                add(k, h, 'dpd')
            add(r.interception_player_id, h, 'dint')
        for k in (r.tackle_for_loss_1_player_id, r.tackle_for_loss_2_player_id):
            add(k, h, 'dtfl')
        tk = [r.solo_tackle_1_player_id, r.solo_tackle_2_player_id, r.assist_tackle_1_player_id, r.assist_tackle_2_player_id,
              r.tackle_with_assist_1_player_id, r.tackle_with_assist_2_player_id]
        tk = [k for k in tk if isinstance(k, str)]
        if r.success == 0 and tk:
            for k in tk:
                add(k, h, 'dstop' if r.play_type == 'run' else 'dstopp', 1.0 / len(tk))
        add(r.forced_fumble_player_1_player_id, h, 'dff')
    # penalties on every REG snap (pre-snap flags too)
    for p, h, yd in zip(m.penalty_player_id, m.odd, m.penalty_yards):
        if isinstance(p, str):
            add(p, h, 'pen'); add(p, h, 'penyd', yd if yd == yd else 0.0)
    # PFR advanced (2018 on): pressures, missed tackles, coverage, drops, broken tackles, yards after contact
    if y >= 2018:
        ros = pd.read_parquet(os.path.join(C, f'roster_{y}.parquet'), columns=['gsis_id', 'pfr_id'])
        g_of = dict(zip(ros.pfr_id, ros.gsis_id))
        d = pd.read_parquet(os.path.join(C, f'advstats_week_def_{y}.parquet'))
        d = d[d.game_type == 'REG']
        for r in d.itertuples(index=False):
            q = g_of.get(r.pfr_player_id)
            h = r.week % 2
            for k in ('def_pressures', 'def_missed_tackles', 'def_tackles_combined', 'def_targets', 'def_completions_allowed',
                      'def_yards_allowed', 'def_receiving_td_allowed', 'def_times_blitzed'):
                v = getattr(r, k)
                if v == v and v is not None:
                    add(q, h, k, float(v))
        for kind, cols in (('rec', ('receiving_drop', 'receiving_broken_tackles')),
                           ('rush', ('rushing_yards_after_contact', 'rushing_broken_tackles', 'carries'))):
            d = pd.read_parquet(os.path.join(C, f'advstats_week_{kind}_{y}.parquet'))
            d = d[d.game_type == 'REG']
            for r in d.itertuples(index=False):
                q = g_of.get(r.pfr_player_id)
                h = r.week % 2
                for k in cols:
                    v = getattr(r, k)
                    if v == v and v is not None:
                        add(q, h, ('pfr_' + k), float(v))
    ros = pd.read_parquet(os.path.join(C, f'roster_{y}.parquet'), columns=['gsis_id', 'position', 'depth_chart_position'])
    for g, a, b in zip(ros.gsis_id, ros.depth_chart_position, ros.position):
        if isinstance(g, str):
            pos[g][a if isinstance(a, str) and a else b] += 1
    rows = []
    for (pid, half), v in S.items():
        if not pos[pid] or pid not in team:
            continue
        rows.append({'pid': pid, 'season': y, 'half': half, **v})
    df = pd.DataFrame(rows).fillna(0.0)
    # position group: the label he carried most, OLB split on rush
    lab = {p: c.most_common(1)[0][0] for p, c in pos.items()}
    allrow = df[df.half == 'all'].set_index('pid')
    rush = ((allrow.get('dsack', 0) + allrow.get('dhit', 0)) / allrow.dsn.clip(lower=1) * 100).to_dict()
    df['pos'] = df.pid.map(lab)
    df['grp'] = [group_of(lab.get(p), rush.get(p, 0.0)) for p in df.pid]
    df['team'] = df.pid.map(lambda p: team[p].most_common(1)[0][0])
    return df, scr


def design(scr):
    """sparse rows: +1 for each offense player in his O column, +1 for each defense player in his D column"""
    ids = {}
    rr, cc = [], []
    for i, (ps, ds) in enumerate(zip(scr.offense_players.str.split(';'), scr.defense_players.str.split(';'))):
        for p in ps:
            if p:
                rr.append(i); cc.append(ids.setdefault(('O', p), len(ids)))
        for p in ds:
            if p:
                rr.append(i); cc.append(ids.setdefault(('D', p), len(ids)))
    X = csr_matrix((np.ones(len(rr)), (rr, cc)), shape=(len(scr), len(ids)))
    return X, ids


def ridge(X, y, lam):
    mu = y.mean()
    sol = lsqr(X, y - mu, damp=np.sqrt(lam), atol=1e-9, btol=1e-9, iter_lim=4000)[0]
    return sol, mu


def pm(scr, lam):
    X, ids = design(scr)
    y = scr.epa.clip(-6, 6).to_numpy()
    sol, _ = ridge(X, y, lam)
    out = {}
    for (side, p), j in ids.items():
        out.setdefault(p, {})['pmo' if side == 'O' else 'pmd'] = sol[j] if side == 'O' else -sol[j]
    return out


def cv_lam(scrs, grid=(250, 500, 1000, 2000, 4000, 8000)):
    """fivefold CV on play EPA by game, pooled over the tune seasons"""
    res = {g: 0.0 for g in grid}
    for scr in scrs:
        X, ids = design(scr)
        y = scr.epa.clip(-6, 6).to_numpy()
        games = scr.game_id.to_numpy()
        ug = np.unique(games)
        rng = np.random.default_rng(7)
        fold = dict(zip(ug, rng.integers(0, 5, len(ug))))
        f = np.array([fold[g] for g in games])
        for k in range(5):
            tr, te = f != k, f == k
            for g in grid:
                sol, mu = ridge(X[tr], y[tr], g)
                res[g] += float(((X[te] @ sol + mu - y[te]) ** 2).sum())
    n = sum(len(s) for s in scrs)
    return {g: v / n for g, v in res.items()}


def main():
    lam = None
    if '--lam' in sys.argv:
        scrs = [season(y)[1] for y in (2017, 2018, 2019)]
        cv = cv_lam(scrs)
        print('cv', cv)
        lam = min(cv, key=cv.get)
        json.dump({'cv': cv, 'lam': lam}, open(os.path.join(HERE, 'lam.json'), 'w'), indent=1)
    lam = lam or json.load(open(os.path.join(HERE, 'lam.json')))['lam']
    allr = []
    for y in YEARS:
        df, scr = season(y)
        P = pm(scr, lam)
        # half PMs for the split-half reliability of PM itself
        for h in (0, 1):
            Ph = pm(scr[scr.odd == h], lam)
            msk = df.half == h
            df.loc[msk, 'pmo'] = df.loc[msk, 'pid'].map(lambda p: Ph.get(p, {}).get('pmo', 0.0))
            df.loc[msk, 'pmd'] = df.loc[msk, 'pid'].map(lambda p: Ph.get(p, {}).get('pmd', 0.0))
        msk = df.half == 'all'
        df.loc[msk, 'pmo'] = df.loc[msk, 'pid'].map(lambda p: P.get(p, {}).get('pmo', 0.0))
        df.loc[msk, 'pmd'] = df.loc[msk, 'pid'].map(lambda p: P.get(p, {}).get('pmd', 0.0))
        # team side EPA a play (for the team gate)
        t = scr.groupby('posteam').epa.mean().rename('oepa')
        d = scr.groupby('defteam').epa.mean().rename('depa')
        df['t_oepa'] = df.team.map(t); df['t_depa'] = df.team.map(d)
        print(y, len(scr), 'plays', (df.half == 'all').sum(), 'players', 'pm sd', round(df.loc[msk, 'pmo'].std() * 60, 2),
              round(df.loc[msk, 'pmd'].std() * 60, 2), flush=True)
        allr.append(df)
    out = pd.concat(allr, ignore_index=True)
    out['half'] = out.half.astype(str)
    out.to_parquet(os.path.join(C, 'ps.parquet'))
    print('wrote', len(out))


if __name__ == '__main__':
    main()
