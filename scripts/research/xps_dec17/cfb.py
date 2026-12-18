#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""XPS research, CFB arm (prereg.md, CFB). cfbfastR play-by-play 2015-25 (scripts/.cache/cfb/xps/pbp_<y>.parquet, the
release cfb_season_value.py reads), FBS games, regular season and bowls, the duplicate team-game rule of
cfb_season_value.plays().

Only QBs and RBs: a target id is on every pass only from 2025 (incompletions before it often name nobody), so a
receiver's per-target parts cannot be read on the seasons a fit needs, and no public source names linemen or defenders
on the field.

  parts   QB: EPA a dropback, success a dropback, completion a pass, sack and interception rates (down), EPA a designed
          run; RB: EPA a carry, success a carry, explosive runs (12+ yards) a carry, stuffs (0 or fewer yards) a carry (down)
  shrink  z inside group and season, n / (n + K) with K from alternate-game split halves, seasons S and S-1 at 1 / .5
  weights next-season team offensive EPA a play on the sum over his group of next-season touch share x his season-S
          parts (QB dropbacks, RB carries), a count of touches by players with no season-S read (free), weights >= 0
  gate    next-season EPA a play (QB every dropback and run, RB carries; QB 100+ plays, RB 50+ carries next season),
          weighted by plays, each metric calibrated inside the position on earlier pairs; QB against pARKSV/60 (opponent
          adjusted, Marcel 1 / .7 / .5, K 650 as shipped), RB against raw EPA a carry and the same Marcel shrink on it

    python3 scripts/research/xps_dec17/cfb.py   -> results_cfb.json
"""
import json
import math
import os
import sys
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import lsq_linear

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import fit as F1   # noqa: E402

C = os.path.join(ROOT, 'scripts', '.cache', 'cfb', 'xps')
YEARS = list(range(2015, 2026))
HELD = [2022, 2023, 2024, 2025]
DUP_N, DUP_SHARE = 110, 0.2
K_DEF = 300
PARTS = {'QB': [('epa', 'qepa', 'qdb', 1), ('su', 'qsu', 'qdb', 1), ('cmp', 'qcmp', 'qatt', 1), ('sk', 'qsk', 'qdb', -1),
                ('int', 'qint', 'qatt', -1), ('run', 'qrepa', 'qrun', 1)],
         'RB': [('epa', 'repa', 'car', 1), ('su', 'rsu', 'car', 1), ('xpl', 'rxpl', 'car', 1), ('stuff', 'rstf', 'car', -1)]}
COLS = ['season_type', 'game_id', 'week', 'pos_team', 'def_pos_team', 'home', 'away', 'home_team_division', 'away_team_division', 'EPA',
        'rush', 'pass', 'period', 'play_text', 'yards_gained', 'rush_player_id', 'position_rush', 'completion_player_id',
        'incompletion_player_id', 'sack_taken_player_id', 'interception_thrown_player_id', 'completion', 'success']


def nn(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else x


def sid(x):
    x = nn(x)
    return None if x is None else (str(int(x)) if isinstance(x, float) else str(x))


def season(y):
    path = os.path.join(C, f'pbp_{y}.parquet')
    have = set(pq.ParquetFile(path).schema_arrow.names)
    t = pq.read_table(path, columns=[c for c in COLS if c in have]).to_pydict()
    out, key = [], []
    for i in range(len(t['game_id'])):
        g = lambda k: nn(t[k][i]) if k in t else None  # noqa: E731
        if g('season_type') not in ('regular', 'postseason') or g('EPA') is None:
            continue
        if 'fbs' not in (g('home_team_division'), g('away_team_division')):
            continue
        db = g('pass') == 1
        if not db and g('rush') != 1:
            continue
        qb, kind = None, None
        for k in ('completion', 'incompletion', 'sack_taken', 'interception_thrown'):
            if sid(g(f'{k}_player_id')):
                qb, kind = sid(g(f'{k}_player_id')), k
                break
        out.append((g('game_id'), g('week') or 0, g('pos_team'), g('def_pos_team'), int(db), float(g('EPA')), qb, kind,
                    None if db else sid(g('rush_player_id')), g('position_rush'), g('yards_gained') or 0.0,
                    1.0 if (g('success') or 0) else 0.0))
        key.append((g('period'), g('play_text')))
    n, u = Counter((r[0], r[2]) for r in out), defaultdict(set)
    for r, k in zip(out, key):
        u[(r[0], r[2])].add(k)
    dup = {sk for sk, c in n.items() if c > DUP_N or len(u[sk]) < (1 - DUP_SHARE) * c}
    seen, keep = set(), []
    for r, k in zip(out, key):
        if (r[0], r[2]) in dup:
            if (r[0], r[2]) + k in seen:
                continue
            seen.add((r[0], r[2]) + k)
        keep.append(r)
    return keep


def tally(P, y):
    """player-season rows ('all' and alternate-game halves), opponent-adjusted EPA for pARKSV, team offense EPA a play"""
    A = defaultdict(lambda: [0.0, 0])
    for gid, wk, ot, dt, db, epa, *_ in P:
        for k in (('d', dt, db), ('dg', gid, dt, db), ('l', db)):
            A[k][0] += epa; A[k][1] += 1

    def rel(t, gid, k):
        s, n = A[('d', t, k)]; sg, ng = A[('dg', gid, t, k)]
        m = A[('l', k)][0] / A[('l', k)][1] if A[('l', k)][1] else 0.0
        return ((s - sg) - m * (n - ng)) / (n - ng + K_DEF)
    rpos = defaultdict(Counter)
    for r in P:
        if r[8] and r[9]:
            rpos[r[8]][r[9]] += 1
    qbs = {r[6] for r in P if r[6]}
    games = defaultdict(set)
    for r in P:
        games[r[2]].add((r[1], r[0]))
    order = {t: {g: i for i, (_, g) in enumerate(sorted(v))} for t, v in games.items()}
    S = defaultdict(lambda: defaultdict(float))
    team = defaultdict(Counter)
    toff = defaultdict(lambda: [0.0, 0])
    for gid, wk, ot, dt, db, epa, qb, kind, ru, rup, yds, su in P:
        h = order[ot][gid] % 2
        toff[ot][0] += epa; toff[ot][1] += 1
        a = epa - rel(dt, gid, db)

        def add(p, k, v=1.0):
            S[(p, 'all')][k] += v; S[(p, h)][k] += v
        if db and qb:
            add(qb, 'qdb'); add(qb, 'qepa', epa); add(qb, 'qsu', su); add(qb, 'pl'); add(qb, 'aepa', a); add(qb, 'raw', epa)
            team[qb][ot] += 1
            if kind == 'sack_taken':
                add(qb, 'qsk')
            else:
                add(qb, 'qatt'); add(qb, 'qcmp', 1.0 if kind == 'completion' else 0.0); add(qb, 'qint', 1.0 if kind == 'interception_thrown' else 0.0)
        if not db and ru:
            team[ru][ot] += 1
            if ru in qbs:
                add(ru, 'qrun'); add(ru, 'qrepa', epa); add(ru, 'pl'); add(ru, 'aepa', a); add(ru, 'raw', epa)
            else:
                add(ru, 'car'); add(ru, 'repa', epa); add(ru, 'rsu', su); add(ru, 'rxpl', 1.0 if yds >= 12 else 0.0)
                add(ru, 'rstf', 1.0 if yds <= 0 else 0.0); add(ru, 'pl'); add(ru, 'aepa', a); add(ru, 'raw', epa)
    rows = []
    for (p, h), v in S.items():
        g = 'QB' if p in qbs and v.get('qdb', 0) > 0 else ('RB' if rpos[p] and rpos[p].most_common(1)[0][0] in ('RB', 'FB') else None)
        if g is None:
            continue
        rows.append({'pid': p, 'season': y, 'half': str(h), 'grp': g, 'team': team[p].most_common(1)[0][0], **v})
    d = pd.DataFrame(rows).fillna(0.0)
    d['t_oepa'] = d.team.map({t: s / n for t, (s, n) in toff.items()})
    d['sn'] = np.where(d.grp == 'QB', d.qdb, d.car)
    return d


def main():
    D = []
    for y in YEARS:
        D.append(tally(season(y), y))
        print(y, len(D[-1]), flush=True)
    d = pd.concat(D, ignore_index=True)
    d['pm'] = 0.0
    F1.PARTS = PARTS
    F1.GROUPS = ('QB', 'RB')
    F1.YEARS = YEARS
    Z = {k: v for k, v in F1.zparts(d).items() if k[1] != 'pm'}
    K = F1.split_k(d, Z)
    F = F1.pooled(d, Z, K, (1.0, .5))
    A = d[d.half == 'all']
    names = {g: [p[0] for p in PARTS[g]] for g in PARTS}
    cols = [(g, n) for g in PARTS for n in names[g]]

    def team_rows(ty):
        """X (team-season ty): sum of share x part over his group, + no-read share a group; y: team offense EPA a play"""
        prev = set(A[A.season == ty - 1].pid)
        ix = {(p, y): i for i, p, y in zip(A.index, A.pid, A.season)}
        X, Y = [], []
        for t, grp in A[A.season == ty].groupby('team'):
            x = np.zeros(len(cols) + 2)
            for gi, g in enumerate(('QB', 'RB')):
                a = grp[grp.grp == g]
                tot = a.sn.sum()
                if tot <= 0:
                    continue
                for p, sn in zip(a.pid, a.sn):
                    i = ix.get((p, ty - 1))
                    if p in prev and i is not None and A.at[i, 'grp'] == g:
                        for j, (gg, n) in enumerate(cols):
                            if gg == g:
                                x[j] += sn / tot * F[(g, n)].get(i, 0.0)
                    else:
                        x[len(cols) + gi] += sn / tot
            X.append(x); Y.append(grp.t_oepa.iloc[0])
        return np.array(X), np.array(Y)
    TR = {ty: team_rows(ty) for ty in range(2016, 2026)}

    def fitw(targets):
        X = np.vstack([TR[t][0] for t in targets]); y = np.concatenate([TR[t][1] for t in targets])
        xm, ym = X.mean(0), y.mean()
        lam = 2.0
        pen = np.sqrt(lam) * np.eye(X.shape[1]); pen[len(cols):, len(cols):] = 0
        lo = np.r_[np.zeros(len(cols)), [-np.inf, -np.inf]]
        r = lsq_linear(np.vstack([X - xm, pen]), np.r_[y - ym, np.zeros(X.shape[1])], bounds=(lo, np.inf))
        return {g: np.array([r.x[cols.index((g, n))] for n in names[g]]) for g in PARTS}

    def xps(W, idx, g):
        return np.column_stack([F[(g, n)].reindex(idx).fillna(0.0) for n in names[g]]) @ W[g] * 60
    # pairs and comparators
    nxt = A.rename(columns={c: c + '1' for c in A.columns if c != 'pid'}).assign(season=lambda x: x.season1 - 1)
    P = A.reset_index().merge(nxt, on=['pid', 'season']).set_index('index')
    P = P[(P.grp == P.grp1) & (((P.grp == 'QB') & (P.pl1 >= 100)) | ((P.grp == 'RB') & (P.car1 >= 50)))]
    P['y'] = np.where(P.grp == 'QB', P.raw1 / P.pl1, P.repa1 / P.car1.clip(lower=1))
    P['w'] = np.where(P.grp == 'QB', P.pl1, P.car1)
    by = {(p, y): r for p, y, r in zip(A.pid, A.season, A.to_dict('records'))}

    def marcel(p, y, num, den, K_):
        Pn = Sd = 0.0
        for i, w in enumerate((1.0, .7, .5)):
            r = by.get((p, y - i))
            if r and r[den] > 0:
                Pn += w * r[num]; Sd += w * r[den]
        return Pn, Sd
    qm = {}
    for y in YEARS:
        a = A[(A.season < y) & (A.grp == 'QB')]
        qm[y] = a.aepa.sum() / max(1, a.pl.sum())
    P['psv'] = [((lambda s: (s[0] + 650 * qm[y]) / (s[1] + 650))(marcel(p, y, 'aepa', 'pl', 650)) if g == 'QB' else np.nan)
                for p, y, g in zip(P.pid, P.season, P.grp)]
    rm = {y: A[(A.season < y) & (A.grp == 'RB')].repa.sum() / max(1, A[(A.season < y) & (A.grp == 'RB')].car.sum()) for y in YEARS}
    P['rawr'] = np.where(P.grp == 'RB', P.repa / P.car.clip(lower=1), np.nan)
    P['shr'] = [((lambda s: (s[0] + 450 * rm[y]) / (s[1] + 450))(marcel(p, y, 'repa', 'car', 450)) if g == 'RB' else np.nan)
                for p, y, g in zip(P.pid, P.season, P.grp)]
    res = {'K': {f'{g}:{n}': int(k) for (g, n), k in K.items()}}
    E = defaultdict(list); Wt = defaultdict(list)
    for ty in HELD:
        W = fitw(list(range(2016, ty)))
        tr, te = P[P.season1 < ty], P[P.season1 == ty]
        for g, rivals in (('QB', ['psv']), ('RB', ['rawr', 'shr'])):
            a, b = te[te.grp == g], tr[tr.grp == g]
            preds = {'xps': (xps(W, b.index, g), xps(W, a.index, g))}
            for rv in rivals:
                preds[rv] = (b[rv].to_numpy(), a[rv].to_numpy())
            for k, (xb, xa) in preds.items():
                c, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(b)), xb]) * np.sqrt(b.w.to_numpy())[:, None], b.y * np.sqrt(b.w), rcond=None)
                E[(g, k)].append((c[0] + c[1] * xa - a.y.to_numpy()) ** 2)
            Wt[g].append(a.w.to_numpy().astype(float))
    for g, rivals in (('QB', ['psv']), ('RB', ['rawr', 'shr'])):
        w = np.concatenate(Wt[g])
        o = {k: round(float(np.sum(w * np.concatenate(E[(g, k)])) / w.sum()) * 1e3, 4) for k in ['xps'] + rivals}
        for rv in rivals:
            o['t_vs_' + rv] = round(F1.tpaired(np.concatenate(E[(g, 'xps')]), np.concatenate(E[(g, rv)]), w), 2)
        o['n'] = int(len(w))
        res[g] = o
    W = fitw(list(range(2016, 2026)))
    res['weights'] = {g: {n: round(float(c) * 60, 3) for n, c in zip(names[g], W[g])} for g in PARTS}
    json.dump(res, open(os.path.join(HERE, 'results_cfb.json'), 'w'), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
