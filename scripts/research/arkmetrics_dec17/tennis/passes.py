#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""ARKMETRICS audit, tennis (Dec 17 2026): walk-forward passes of the live model with a Dec 31 snapshot of every metric,
the Nov 24 audit's passes (scripts/research/metric_audit_nov24/tennis/passes.py) plus the serve and return sides of
points added, the surface numbers and the OVR rows. No score is read here.

    python3 passes.py full    # every row -> snapshots + scored matches (describe in-sample, predict)
    python3 passes.py half    # half A rows only -> snapshots; half B matches scored (describe held out)
Lockbox: rows after 20261110 are never read (the export used, /mnt/project-files/tennis/matches.csv.gz, ends Oct 26 2026).
Output: scripts/.cache/tennis/arkm_dec17/<mode>.pkl (untracked)."""
import datetime as dt, os, pickle, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, os.path.join(SCRIPTS, 'research', 'metric_audit_nov24', 'tennis'))
import json  # noqa: E402
import tennis_model as M  # noqa: E402
from tennis_data import is_qual  # noqa: E402
import passes as B  # noqa: E402  (the Nov 24 pass: load_rows, half_of, scorable, snapshot)

OUT = os.path.join(SCRIPTS, '.cache', 'tennis', 'arkm_dec17')
H = M.PA_H               # the side numbers decay like pARKPA
KS = M.PA_K / 2          # a side's shrink: half of pARKPA's 300 points (a match is about half serve points)


def side_snapshot(m, side, sq, year, snap):
    day = (dt.date(year, 12, 31) - M.DAY0).days
    for p, o in snap.items():
        tour = o['tour']
        x = m._pt(p, day)
        o['ks'], o['kr'] = x[0], x[2]                           # Kalman serve / return ratings (SPW+ / RPW+ before centring)
        d = side.get(p)
        if d:
            f = 0.5 ** ((day - d[4]) / H)
            o['psa'] = 100 * d[0] * f / (d[1] * f + KS); o['pra'] = 100 * d[2] * f / (d[3] * f + KS)
        else:
            o['psa'] = o['pra'] = 0.0
        q = [z for z in sq.get(p, []) if z[0] >= day - 364]
        sa = sum(z[1] for z in q); sn = sum(z[2] for z in q); ra = sum(z[3] for z in q); rn = sum(z[4] for z in q)
        o['rsa'] = 100 * sa / (sn + KS); o['rra'] = 100 * ra / (rn + KS)
        o['sums'] = (sa, sn, ra, rn)
        o['surf'] = {s: (sum(z[1] + z[3] for z in q if z[5] == s), sum(z[2] + z[4] for z in q if z[5] == s),
                         sum(1 for z in q if z[5] == s)) for s in M.SURFS}
        ref = 'REF' + tour
        for s in M.SURFS:
            o['ark' + s] = M.logit(min(max(m.predict(p, ref, tour, s, day, 3, match=False)[0], 1e-4), 1 - 1e-4))
        o['age'] = (day - m.born[p]) / 365.25 if p in m.born else None
        o['nm'] = m.nm.get(p, 0)
        o['peak'] = m.peak[p][0] if p in m.peak else None


def run(mode):
    rows, players = B.load_rows()
    P = dict(M.DEFAULT, **json.load(open(M.FIT))['params'])
    m = M.Model(P); m.set_bios(players)
    M.mark_two_week(rows)
    e538 = {}
    snaps, matches = {}, []
    cur, ss = None, {}
    side, sq = {}, {}          # pid -> [serve ARKPA, serve pts, return ARKPA, return pts, day] decayed; pid -> 52-week queue
    t0 = time.time()
    for i, r in enumerate(rows):
        y = r[0] // 10000
        if cur is not None and y != cur:
            if cur >= 2010:
                snaps[cur] = B.snapshot(m, e538, ss, cur, P)
                side_snapshot(m, side, sq, cur, snaps[cur])
                print(mode, cur, len(snaps[cur]), round(time.time() - t0), 's', flush=True)
            ss = {}
        cur = y
        h = B.half_of(r)
        ws, ls = r[10], r[11]
        st_ok = bool(ws and ls and ws[0] and ls[0])
        if y >= 2010 and B.scorable(r) and (mode == 'full' or h == 1):
            matches.append((y, r[1], r[6], r[7], r[8], r[3], r[5],
                            (ws[0], ws[2] + ws[3], ls[0], ls[2] + ls[3]) if st_ok else None))
        if mode == 'half' and h == 1: continue
        day = M.dnum(r[0], r[4], r[2], r[6])
        if y >= 2010:
            gw, gl, ret = M.games(r[9])
            if r[2] in M.TOUR_LV and not is_qual(r[4]):
                mx = ss.setdefault(('mix', r[1]), {s: 0 for s in M.SURFS}); mx[r[3]] += 1
            for pid, won, a, b in ((r[7], 1, ws, ls), (r[8], 0, ls, ws)):
                s = ss.setdefault(pid, {'m': 0, 'w': 0, 'gw': 0, 'gl': 0, 'st': [0, 0, 0, 0], 'svl': 0.0})
                s['m'] += 1; s['w'] += won
                s['gw'] += gw if won else gl; s['gl'] += gl if won else gw
                if a and b and a[0] and b[0]:
                    s['st'][0] += a[0]; s['st'][1] += a[2] + a[3]; s['st'][2] += b[0]; s['st'][3] += b[0] - b[2] - b[3]
        # the two sides of points added, as Model.value_update counts them (pre-match ratings, no retirements)
        if st_ok and not M.games(r[9])[2]:
            mu = m.mu_of(r[1], r[3])
            pw, pl = m.pt.get(r[7], [0.0, 0, 0.0]), m.pt.get(r[8], [0.0, 0, 0.0])
            for pid, mine, theirs, op in ((r[7], ws, ls, pl), (r[8], ls, ws, pw)):
                sa = (mine[2] + mine[3]) - mine[0] * M.sig(mu - op[2])
                ra = (theirs[0] - theirs[2] - theirs[3]) - theirs[0] * (1 - M.sig(mu + op[0]))
                d = side.get(pid)
                if d is None: d = side[pid] = [0.0, 0.0, 0.0, 0.0, day]
                elif day > d[4]:
                    f = 0.5 ** ((day - d[4]) / H)
                    d[0] *= f; d[1] *= f; d[2] *= f; d[3] *= f; d[4] = day
                d[0] += sa; d[1] += mine[0]; d[2] += ra; d[3] += theirs[0]
                sq.setdefault(pid, []).append((day, sa, mine[0], ra, theirs[0], r[3]))
        m.update(r)
        a, b = e538.setdefault(r[7], [1500.0, 0]), e538.setdefault(r[8], [1500.0, 0])
        pe = 1 / (1 + 10 ** ((b[0] - a[0]) / 400))
        ka, kb = 250 / (a[1] + 5) ** 0.4, 250 / (b[1] + 5) ** 0.4
        a[0] += ka * (1 - pe); b[0] -= kb * (1 - pe); a[1] += 1; b[1] += 1
        if (i & 0x3FFFF) == 0:
            for k, q in sq.items():
                if q and q[0][0] < day - 800: sq[k] = [z for z in q if z[0] >= day - 400]
    if cur is not None and 2010 <= cur <= 2026:
        snaps[cur] = B.snapshot(m, e538, ss, cur, P)
        side_snapshot(m, side, sq, cur, snaps[cur])
    os.makedirs(OUT, exist_ok=True)
    pickle.dump({'snaps': snaps, 'matches': matches}, open(os.path.join(OUT, mode + '.pkl'), 'wb'))
    print('done', mode, round(time.time() - t0), 's')


if __name__ == '__main__':
    run(sys.argv[1])
