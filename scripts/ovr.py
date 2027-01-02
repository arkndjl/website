#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""OVR: a 0-99 overall grade for pro players (NBA, NFL, NHL, soccer, ATP / WTA, CS2), the pro counterpart of FV.

OVR is predictive: it reads each sport's most predictive player rate, recalibrated on next season's descriptive rate, with
the extra inputs that passed held out (scripts/research/ovr_nov28/run.py -> research/ovr_research.json; leave one season
out, scored on next-season rate error, next-season value r and team results, a pass needs |t| >= 2 on one and no loss
past t = 1 on the others):
    NBA     pARKPM (sxpm)                                              nothing else passed
    NHL     pWAR a 60 (PR #1395), F / D + its slope on career TOI     G: + age, age^2
    soccer  p/90 + ARKSV x min / (min + median) + age, age^2 + position
    NFL     pXP/60 (already within sub-position, three seasons)       not tested here (history files hold 2023-25 only)
    tennis  ARK (log-odds of the win chance against the average top-50 player), per tour
    CS2     ARKRWA rating
The rate z then maps onto one scale shared by every league (players, LINE): the 4th-best player on an average team (rank
4 x teams) is 80, rank 0.8 x teams is 86, soft cap above 90, floor 20; teams keep two slopes, replacement 60, the median team 75, the best 97.
Starters: NBA the top 150 in minutes a season, NHL the top 12 F / 6 D / 1 G a team in TOI, soccer 1,800+ minutes,
NFL regulars (40% of his side's snaps), tennis #25 on ARK, CS2 the median tier-1 player. NHL goalies on their own range
(the pooled scale put every starter at 86-89; held out the goalie order ranks next season's WAR a 60 at Spearman .17). NHL and soccer rates are put on
full seasons first (WAR a 60 x a starter's TOI), so one scale holds every position. Band: the 80% band on true talent
(tau^2 = t0 + t1 / (sample + c0), fit held out with coverage checked). NBA O / D: the grade with the other side at the
median starter's (own-side next-season error t -21 O, -31 D against the total split).

    python3 scripts/ovr.py --fit    # anchors from the season files + the research params -> data/ovr_fit.json
    python3 scripts/ovr.py --fit-tennis   # the ATP / WTA inputs (research/ovr_tennis_research.json) and anchors only
    python3 scripts/ovr.py [sports] # rows -> data/ovr/<sport>.json (Hugo) and data/ovr.json (summary for the GFX)
    python3 scripts/ovr.py --test
Stdlib only."""
import glob, json, math, os, statistics as st, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FIT = os.path.join(ROOT, 'data', 'ovr_fit.json')
RES = os.path.join(ROOT, 'research', 'ovr_research.json')
OUTD = os.path.join(ROOT, 'data', 'ovr')
SUM = os.path.join(ROOT, 'data', 'ovr.json')
SPORTS = ('nba', 'nhl', 'nfl', 'soccer', 'atp', 'wta', 'cs2')
LO, MID, HI, CAP, FLOOR = 60.0, 75.0, 97.0, 99, 20
PER_TEAM = 4        # shared scale (Noah, Nov 28 2026): OVR 80 is the 4th-best player on an average team in every league, so the same rank reads
                    # about the same OVR across sports; the league's rank 4 x teams (NBA 120, NHL 128, big five 384, CS2 120, tennis 128 = a Slam draw)
NFL_W = 1.0        # NFL: weight on the within-position z (Noah, Jan 1 2027: fully positional; Nov 28 to Jan 1 a half blend)
NFL_WPOS = {}      # per-position weights (the line .7 under the half blend, Nov 28); none once OVR is fully positional
TEAMS = {'nba': 30, 'nhl': 32, 'soccer': 96, 'nfl': 32, 'cs2': 30, 'tennis': 32}   # tennis 4 x 32 = 128, a Slam draw
PMID, PSLOPE, KNEE = 80.0, 22.0, 90.0   # players: 80 at the shared rank, soft cap above 90 (Noah, Nov 28 2026: spread the middle;
                                        # spread.py value r .802 to .792, t -8.8, team R2 t 2.88). PSLOPE (22 to the season's best)
                                        # only where a league has no 'a' anchor (NHL goalies)
ASTAR, ASTEP = 0.8, 6.0   # the second point: rank 0.8 x teams (NBA 24, the all-stars) is 86 (shared.py)
Z80 = 1.2816


LINE = True   # players: one straight line through the median starter 80 and the season's best 97 (Nov 28 round 2, topend.py:
              # a line beat the two slopes on next-season value, NBA r .69 -> .79, t 34.5; NHL t 10.9). Teams keep two slopes.


def grade(z, K, line=None):
    """z -> OVR (float). line: one slope through starter s = 80 and top t = 97 (replacement lands where the line puts it);
    else two slopes, replacement r 60, starter s 75, top t 97"""
    if z is None: return None
    r, s, t = K['r'], K['s'], K['t']
    if LINE if line is None else line:
        g = PMID + (ASTEP * (z - s) / (K['a'] - s) if K.get('a') is not None else PSLOPE * (z - s) / (t - s))
        if g > KNEE: g = KNEE + (CAP - KNEE) * (1 - math.exp(-(g - KNEE) / (CAP - KNEE)))
    else:
        g = LO + (MID - LO) * (z - r) / (s - r) if z <= s else MID + (HI - MID) * (z - s) / (t - s)
    return max(FLOOR, min(CAP, g))


def gi(z, K, line=None):
    g = grade(z, K, line)
    return None if g is None else int(math.floor(g + 0.5))


def tiebreak(sp, rows):
    """order within one OVR (Noah, Nov 28 2026): this season's minutes / TOI first where it passed held out against the unrounded
    grade among tied pairs (scripts/research/ovr_nov28/tiebreak.py: share of tied pairs ordered right on next-season value, NBA
    .556 to .586 t 3.61, NHL F .520 to .576 t 6.88, NHL D t 4.17, soccer t 6.75); the current descriptive rate lost everywhere (NBA
    ARKPM t -6.70). NHL TOI is read against his group's median so goalies and skaters compare. NFL snaps failed (t 1.88): the
    unrounded grade. Then the unrounded grade (z, NFL ou)"""
    if sp in ('nba', 'soccer', 'nhl'):
        med = {}
        if sp == 'nhl':
            for g in {r.get('pg') for r in rows}:
                v = sorted(r['smp'] or 0 for r in rows if r.get('pg') == g); med[g] = v[len(v) // 2] or 1
        return lambda r: (-((r.get('smp') or 0) / med.get(r.get('pg'), 1)), -(r.get('z') or 0))
    if sp == 'nfl': return lambda r: (-(r.get('ou') or 0),)
    return lambda r: (-(r.get('z') or 0),)


def jload(fn, d=None):
    try: return json.load(open(fn))
    except (OSError, ValueError): return d


def r2(x, n=2): return None if x is None else round(x, n)


# ---------------------------------------------------------------- features (the same builders as the research suite)
def feats(ship, c, r):
    x = [r['P']]
    dv = r['D'] if r.get('D') is not None else r['P']
    a = (r.get('age') or c.get('age0', 27.0)) - c.get('age0', 27.0)
    for nm in ship:
        if nm == 'holistic': x.append(dv)
        elif nm == 'holisticN': x.append(dv * r['n'] / (r['n'] + c['medn']))
        elif nm == 'shrink': x.append(r['P'] * (r['n'] + r['car']) / (r['n'] + r['car'] + c['K']))
        elif nm == 'age': x += [a, a * a]
        elif nm == 'pos': x += [1.0 if r.get('pos') == p else 0.0 for p in c['pos'][1:]]
        elif nm == 'role': x.append(math.log((r['n'] / r['gp'] if r.get('gp') else c['mpg']) / c['mpg']))   # minutes a game (round 2)
        elif nm == 'ageP': x.append(a * r['P'])
        elif nm == 'tmq': x.append(r['tq'] if r.get('tq') is not None else c['tqm'])      # teammates' P this season (round 3)
        elif nm == 'conv': x.append(r['P'] * abs(r['P']))                                 # top end off the straight line (round 3)
        elif nm == 'avail': x += [r['av'], 1.0] if r.get('av') is not None else [1.0, 0.0]  # share of team games, earlier seasons (round 3)
        elif nm == 'posAge': x += [a * (1.0 if r.get('pos') == p else 0.0) for p in c['pos'][1:]]
        elif nm == 'trend': x += [r.get('tr') or 0.0, r.get('hp') or 0.0]                  # this season's rate less last season's (round 2)
        elif nm in CTX: x += [r[nm] - c['ctx'][nm], 0.0] if r.get(nm) is not None else [0.0, 1.0]   # context (round 4)
    return x


def teammates(rows, grp=None):
    """tq = his teammates' minutes-weighted P this season (same group in the NHL), as scripts/research/ovr_nov28/round3.py;
    players out all season keep last season's (his rows are copied from that season)"""
    T = {}
    for r in rows:
        if r.get('out') or not r.get('tm') or r.get('P') is None: continue
        a = T.setdefault((r.get(grp) if grp else None, r['tm']), [0.0, 0.0]); a[0] += r['P'] * r['n']; a[1] += r['n']
    for r in rows:
        a = None if r.get('out') else T.get((r.get(grp) if grp else None, r.get('tm')))
        r['tq'] = (a[0] - r['P'] * r['n']) / (a[1] - r['n']) if a and a[1] - r['n'] > 0 else None
    return rows


def zof(par, r):
    if r.get('P') is None: return None
    return sum(b * v for b, v in zip(par['beta'], [1.0] + feats(par['ship'], par['consts'], r)))


def tau(par, r):
    b = par.get('bands')
    if not b: return None
    return math.sqrt(max(b['t0'] + b['t1'] / (r['n'] + r['car'] + b['c0']), 0.0))


# ---------------------------------------------------------------- NBA
def nkey(n):
    try:
        sys.path.insert(0, os.path.join(ROOT, 'scripts')); import names
        return names.key(n)
    except Exception:
        return str(n).lower()


def injured(sp):
    """names on today's injury list (static/data/injuries.json), by the shared name key: a player out all season shows on the
    OVR board (Noah, Nov 28 2026) only while a league list still carries him, so retired and unsigned players stay off"""
    return {nkey(k) for k in ((jload(os.path.join(ROOT, 'static', 'data', 'injuries.json'), {}) or {}).get(sp) or {})}


def out_club(sp, name):
    """the club on today's injury list for a player out all season (his row is last season's, with last season's club)"""
    v = ((jload(os.path.join(ROOT, 'static', 'data', 'injuries.json'), {}) or {}).get(sp) or {})
    clubs = {os.path.basename(x[2]).split('.')[0].upper() for k, xs in v.items() if nkey(k) == nkey(name) for x in xs if len(x) > 2 and x[2]}
    return clubs.pop() if len(clubs) == 1 else None


def nba_files():
    return {int(os.path.basename(f)[:4]): f for f in glob.glob(os.path.join(ROOT, 'static', 'data', 'nba-xpm', '20*.json'))}


def nba_pos(p):
    p = (p or '').split('-')[0].split('/')[0]
    return 'C' if p == 'C' else 'G' if p in ('PG', 'SG', 'G') else 'F'


def nba_nolayer(p):
    """pARKPM, its offense and its defense before the lineup layer (`sw`, scripts/nba_within.py): OVR reads these. On the
    layered pARKPM OVR's own gate fell (next-season value r .811 to .791, t -6.96; team R2 .614 to .592, t -2.38;
    scripts/research/arkpm_within_dec21/ovr_refit.json), so OVR stays on the number its weights were fit on."""
    w = p.get('sw') or (0, 0)
    if p.get('sxpm') is None: return None, p.get('soxpm'), p.get('sdxpm')
    return round(p['sxpm'] - w[0] - w[1], 2), (None if p.get('soxpm') is None else round(p['soxpm'] - w[0], 2)), \
        (None if p.get('sdxpm') is None else round(p['sdxpm'] - w[1], 2))


def nba_rows(season, F):
    """research-shaped rows for one season file: P sxpm, D ARKPM before its lineup layer (t0), n mp, car = minutes before this season"""
    car, cg, cp = {}, {}, {}
    for s in sorted(F):
        if s >= season: break
        ps = [p for p in jload(F[s], {}).get('players', []) if p.get('xpm') is not None and not p.get('pr')]
        tg = max((p.get('g') or 0 for p in ps), default=0)
        for p in ps:
            car[p['id']] = car.get(p['id'], 0) + p['mp']
            if p.get('g') and tg: cg[p['id']] = cg.get(p['id'], 0) + p['g']; cp[p['id']] = cp.get(p['id'], 0) + tg
    out = []
    for p in jload(F[season], {}).get('players', []):
        if p.get('xpm') is None or p.get('pr') or p.get('sxpm') is None: continue
        P, Po, Pd = nba_nolayer(p)
        out.append({'p': p, 'id': p['id'], 'P': P, 'D': p['t0'][2] if p.get('t0') else p.get('txpm', p.get('xpm')), 'n': p['mp'], 'car': car.get(p['id'], 0),
                    'age': p.get('age'), 'pos': nba_pos(p.get('pos')), 'Po': Po, 'Pd': Pd, 'gp': p.get('g'),
                    'tm': p.get('tm'), 'av': cg[p['id']] / cp[p['id']] if cp.get(p['id']) else None})
    return teammates(out)


def nba_fit(par):
    F = nba_files(); S, T, D, A = [], [], [], []
    for s in sorted(F):
        if s < 2016 or s >= max(F): continue
        rows = nba_rows(s, F)
        for r in rows: r['z'] = zof(par, r)
        top = sorted(rows, key=lambda r: -r['n'])[:150]
        zz = sorted((r['z'] for r in rows), reverse=True); S.append(zz[PER_TEAM * TEAMS['nba'] - 1]); A.append(zz[round(ASTAR * TEAMS['nba']) - 1]); D.append(st.median(r['Pd'] for r in top if r.get('Pd') is not None))
        T.append(max(r['z'] for r in rows if r['n'] >= 1000))
    rep = (jload(os.path.join(ROOT, 'data', 'repl_levels.json'), {}).get('nba') or {}).get('level', -1.4)
    return {'r': round(rep, 3), 's': round(st.mean(S), 3), 'a': round(st.mean(A), 3), 't': round(st.mean(T), 3), 'dMed': round(st.mean(D), 3),
            'from': [2016, max(F) - 1], 'unit': 'pARKPM'}


def nba_build(par, K):
    F = nba_files(); cur = max(F); rows = nba_rows(cur, F); out = []
    have = {r['id'] for r in rows}
    if cur - 1 in F:   # out all season (injured, unsigned): last season's pARKPM is his projection for this one
        inj = injured('nba')
        rows += [dict(r, out=1, age=(r['age'] + 1) if r.get('age') is not None else None) for r in nba_rows(cur - 1, F)
                 if r['id'] not in have and r['n'] >= 500 and nkey(r['p']['n']) in inj]
    rk = set((jload(os.path.join(ROOT, 'static', 'data', 'rookies', 'nba-ids.json'), {}) or {}).get(str(cur), []))
    oMed = K['s'] - K['dMed']
    pj = jload(os.path.join(ROOT, 'static', 'data', 'nba-proj.json'), {}) or {}
    pj = {x['id']: x for x in pj.get('players', [])} if pj.get('season') == cur else {}
    for r in rows:
        p = r['p']; z = zof(par, r); t = tau(par, r)
        o = zof(par, dict(r, P=r['Po'] + K['dMed'])) if r.get('Po') is not None else None
        d = zof(par, dict(r, P=r['Pd'] + oMed)) if r.get('Pd') is not None else None
        out.append({'n': p['n'], 'id': p['id'], 'tm': (r.get('out') and out_club('nba', p['n'])) or p.get('tm'), 'pos': p.get('pos'), 'pg': r['pos'], 'age': r.get('age'),
                    'out': r.get('out'), 'rook': 1 if p['id'] in rk else None, 'ovr': gi(z, K), 'o': gi(o, K), 'd': gi(d, K),
                    'lo': gi(z - Z80 * t, K) if t else None, 'hi': gi(z + Z80 * t, K) if t else None,
                    'm': r2(p['sxpm'], 1), 'x': None if r.get('out') else r2(p.get('txpm', p.get('xpm')), 1), 'smp': 0 if r.get('out') else p['mp'],
                    'g': 0 if r.get('out') else p.get('g'), 'ph': p.get('ph'), 'z': r2(z, 3),
                    'xc': {'mpg': r2(p['mp'] / p['g'], 1) if p.get('g') else None, 'po': r2(p.get('soxpm'), 1), 'pd': r2(p.get('sdxpm'), 1),
                           'pr': r2((pj.get(p['id']) or {}).get('pxpm'), 1), 'p1': r2((pj.get(p['id']) or {}).get('p1'), 1),
                           'p3': r2((pj.get(p['id']) or {}).get('p3'), 1)}})
    return out, {'season': cur, 'label': f'{cur - 1}-{str(cur)[2:]}', 'metric': 'pARKPM', 'desc': 'ARKPM', 'sample': 'MP', 'xcols': [
        ['mpg', 'MPG', 'minutes a game this season (the role input)', '%.1f'], ['po', 'pO-ARKPM', 'projected offensive ARKPM next season', '%+.1f'],
        ['pd', 'pD-ARKPM', 'projected defensive ARKPM next season', '%+.1f'], ['pr', 'Proj', 'ARKPM to date blended with his preseason prior', '%+.1f'],
        ['p1', '1Y', 'projected ARKPM next season when he plays', '%+.1f'], ['p3', '3Y', 'projected ARKPM over the next three seasons x the chance he plays', '%+.1f']]}


# ---------------------------------------------------------------- NHL
def nhl_files():
    return {int(os.path.basename(f)[:4]): f for f in glob.glob(os.path.join(ROOT, 'static', 'data', 'nhl-war', '20*.json'))}


CTX = ('dz', 'pp', 'pk', 'sys')
CTXF = os.path.join(ROOT, 'scripts', 'data', 'nhl_ctx.json.gz')
_CTX = {}


def nhl_ctx(season=None):
    """NHL skater context by season (round 4, scripts/research/ovr_nov28/round4.py), from MoneyPuck's season summaries: dz =
    defensive-zone share of his offensive and defensive zone starts (50+), pp / pk = power play and penalty kill share of his
    ice time, sys = his team's 5-on-5 expected-goal share with him off the ice. Past seasons from the pack
    (scripts/data/nhl_ctx.json.gz); the current season is read fresh when MoneyPuck answers (nhl_players.mp_file, 6 h cache)
    and written back. {str(season): {str(id): [dz, pp, pk, sys]}}"""
    import gzip
    if not _CTX:
        try: _CTX.update(json.load(gzip.open(CTXF)))
        except (OSError, ValueError): pass
    if season is not None and str(season) not in _CTX.get('_fresh', []):
        try:
            sys.path.insert(0, os.path.join(ROOT, 'scripts')); import nhl_players as NP
            rows = NP.mp_file('skaters', season)
        except Exception:
            rows = []
        if rows:
            _CTX[str(season)] = ctx_rows(rows); _CTX.setdefault('_fresh', []).append(str(season))
            out = {k: v for k, v in _CTX.items() if k != '_fresh'}
            os.makedirs(os.path.dirname(CTXF), exist_ok=True)
            with gzip.open(CTXF, 'wt') as f: json.dump(out, f, separators=(',', ':'))
    return _CTX.get(str(season), {}) if season is not None else _CTX


def ctx_rows(rows):
    def f(r, k):
        try: return float(r.get(k) or 0)
        except ValueError: return 0.0
    by = {}
    for r in rows: by.setdefault(r['playerId'], {})[r['situation']] = r
    out = {}
    for pid, s in by.items():
        a, e = s.get('all'), s.get('5on5')
        if not a or f(a, 'icetime') <= 0: continue
        oz, dz, it = f(a, 'I_F_oZoneShiftStarts'), f(a, 'I_F_dZoneShiftStarts'), f(a, 'icetime')
        sy = f(e, 'offIce_xGoalsPercentage') if e else 0.0
        out[pid] = [round(dz / (oz + dz), 4) if oz + dz >= 50 else None, round(f(s.get('5on4') or {}, 'icetime') / it, 4),
                    round(f(s.get('4on5') or {}, 'icetime') / it, 4), round(sy, 4) if sy > 0 else None]
    return out


def nhl_rows(season, F):
    car = {}
    for s in sorted(F):
        if s >= season: break
        for p in jload(F[s], {}).get('players', []):
            if p.get('toi'): car[p['id']] = car.get(p['id'], 0) + p['toi']
    prv = {(p['id'], p.get('grp')): p['pwar'] / p['toi'] * 60 for p in jload(F.get(season - 1), {}).get('players', []) if p.get('toi') and p.get('pwar') is not None} if F.get(season - 1) else {}
    out = []
    for p in jload(F[season], {}).get('players', []):
        if not p.get('toi') or p.get('pwar') is None or p.get('grp') not in ('F', 'D', 'G'): continue
        g = p['grp']
        out.append({'p': p, 'id': p['id'], 'grp': g, 'P': p['pwar'] / p['toi'] * 60, 'D': p['war'] / p['toi'] * 60 if p.get('war') is not None else None,
                    'n': p['toi'], 'car': car.get(p['id'], 0), 'age': p.get('age'), 'pos': p.get('pos') if g == 'F' else g, 'gp': p.get('gp') or p.get('g'), 'tm': p.get('tm')})
        q = prv.get((p['id'], g)); out[-1]['tr'], out[-1]['hp'] = ((out[-1]['P'] - q), 1.0) if q is not None else (0.0, 0.0)
    cx = nhl_ctx(season if season >= max(F) else None)
    cx = cx if season >= max(F) else cx.get(str(season), {})
    for r in out: r.update(zip(CTX, cx.get(str(r['id'])) or [None] * 4))
    return teammates(out, 'grp')


NHL_SLOTS = {'F': 12, 'D': 6, 'G': 1}


def nhl_fit(pars):
    F = nhl_files(); full = {'F': [], 'D': [], 'G': []}; per = []
    for s in sorted(F):
        if s >= max(F): continue
        d = jload(F[s], {})
        if d.get('games', 82) < 82: continue
        rows = nhl_rows(s, F); per.append((s, rows))
        for g in full:
            by = {}
            for r in rows:
                if r['grp'] == g: by.setdefault(r['p'].get('tm'), []).append(r)
            st_ = [x for v in by.values() for x in sorted(v, key=lambda r: -r['n'])[:NHL_SLOTS[g]]]
            if st_: full[g].append(st.median(r['n'] for r in st_))
    T = {g: round(st.mean(v), 0) for g, v in full.items()}
    S, TT, GS, GT, A = [], [], [], [], []
    for s, rows in per[-11:]:
        ws, top = [], []
        for g in full:
            by = {}
            for r in rows:
                if r['grp'] == g: by.setdefault(r['p'].get('tm'), []).append(r)
            for v in by.values():
                for r in sorted(v, key=lambda r: -r['n'])[:NHL_SLOTS[g]]:
                    ws.append(zof(pars[g], r) * T[g] / 60)
            top += [zof(pars[g], r) * T[g] / 60 for r in rows if r['grp'] == g and r['n'] >= T[g] / 2]
        sk = sorted((zof(pars[r['grp']], r) * T[r['grp']] / 60 for r in rows if r['grp'] in 'FD'), reverse=True)
        S.append(sk[PER_TEAM * TEAMS['nhl'] - 1]); A.append(sk[round(ASTAR * TEAMS['nhl']) - 1]); TT.append(max(top))
        # goalies on their own range (replacement 0, the median starter, the season's best): pooled, every starter sat at 86-89
        gs = []
        by = {}
        for r in rows:
            if r['grp'] == 'G': by.setdefault(r['p'].get('tm'), []).append(r)
        for v in by.values():
            gs += [zof(pars['G'], r) * T['G'] / 60 for r in sorted(v, key=lambda r: -r['n'])[:1]]
        GS.append(st.median(gs)); GT.append(max(zof(pars['G'], r) * T['G'] / 60 for r in rows if r['grp'] == 'G' and r['n'] >= T['G'] / 2))
    return {'r': 0.0, 's': round(st.mean(S), 3), 'a': round(st.mean(A), 3), 't': round(st.mean(TT), 3), 'toi': T, 'from': [per[-11][0], per[-1][0]], 'unit': 'WAR a full season',
            'G': {'r': 0.0, 's': round(st.mean(GS), 3), 't': round(st.mean(GT), 3)}}


def nhl_build(pars, K):
    F = nhl_files(); cur = max(F); rows = nhl_rows(cur, F); out = []
    have = {r['id'] for r in rows}
    if cur - 1 in F:   # out all season: last season's projected rate
        inj = injured('nhl')
        rows += [dict(r, out=1) for r in nhl_rows(cur - 1, F) if r['id'] not in have and r['p'].get('toi', 0) >= 500 and nkey(r['p']['n']) in inj]
    rk = set(str(x) for x in (jload(os.path.join(ROOT, 'static', 'data', 'rookies', 'nhl-ids.json'), {}) or {}).get(str(cur), []))
    # first-year forwards (Noah, Nov 28 2026: "ship it now, it passed"): draft-year FV on top of the OVR inputs, fit on first-year
    # skaters only (scripts/research/ovr_nov28/firstyear.py: next-season value r .448 to .455, t 2.45), centred so the first-year
    # average is unchanged: b x (FV - median FV) + flag x (has an FV - the share that do). Defence failed (t -.15); retest
    # ovr_firstyear_fv_nhl
    FY = ((jload(os.path.join(ROOT, 'research', 'ovr_research.json'), {}) or {}).get('firstyear') or {}).get('nhlF', {}).get('fv')
    dfv = {}
    for se in ((jload(os.path.join(ROOT, 'static', 'data', 'rookies', 'nhl.json'), {}) or {}).get('seasons') or []):
        if se.get('s') == cur: dfv = {str(x.get('id')): x.get('pfv') for x in se['rows'] if x.get('id') is not None}
    def fyadj(r):
        if not FY or r['grp'] != 'F' or r.get('car', 0) >= FY['car'] or str(r['p']['id']) not in dfv: return 0.0
        v = dfv[str(r['p']['id'])]
        return (FY['b'] * (v - FY['fvm']) if v is not None else 0.0) + FY['flag'] * ((1.0 if v is not None else 0.0) - FY['share'])
    for r in rows:
        p = r['p']; g = r['grp']; f = K['toi'][g] / 60; KK = K['G'] if g == 'G' and K.get('G') else K
        z = zof(pars[g], r); t = tau(pars[g], r)
        if z is not None: z += fyadj(r)
        out.append({'n': p['n'], 'id': p['id'], 'tm': p.get('tm'), 'pos': p.get('pos'), 'pg': g,
                    'age': (p['age'] + 1 if r.get('out') else p['age']) if p.get('age') is not None else None,
                    'out': r.get('out'), 'rook': 1 if str(p['id']) in rk else None, 'ovr': gi(z * f, KK), 'lo': gi((z - Z80 * t) * f, KK) if t else None, 'hi': gi((z + Z80 * t) * f, KK) if t else None,
                    'm': r2(z * f, 2), 'x': None if r.get('out') else r2(p.get('war'), 2), 'smp': 0 if r.get('out') else p['toi'],
                    'g': 0 if r.get('out') else p.get('gp'), 'ph': p.get('ph'), 'z': r2(z * f, 3), 'zr': r2(z, 5),
                    'xc': {'r60': r2(z, 3), 'tpg': r2(p['toi'] / p['gp'], 1) if p.get('gp') else None, 'pw': r2(p.get('pwar'), 1),
                           'hpm': r2(p.get('hpm'), 2), 'p3': r2(p.get('p3'), 1), 'il': p.get('il'),
                           'tr': r2(r['tr'], 3) if r.get('hp') and g == 'F' else None,
                           'sys': r2(r['sys'] * 100, 1) if r.get('sys') is not None and g != 'G' else None}})
    return out, {'season': cur, 'label': f'{cur - 1}-{str(cur)[2:]}', 'metric': 'pWAR/82', 'desc': 'WAR', 'sample': 'TOI', 'xcols': [
        ['r60', 'pWAR/60', 'projected WAR a 60 minutes, shrunk by career TOI (the rate OVR reads)', '%.3f'], ['tpg', 'TOI/GP', 'minutes a game this season (the role input, forwards)', '%.1f'],
        ['pw', 'pWAR', 'projected WAR over his minutes this season', '%.1f'],
        ['tr', 'TREND', "this season's pWAR a 60 less last season's (the trend input, forwards)", '%+.3f'],
        ['sys', 'OFF xG%', "his team's 5-on-5 expected-goal share with him off the ice (team and system input, skaters)", '%.1f'], ['hpm', 'ARKHPM', 'projected goals a 60 over an average player', '%+.2f'],
        ['p3', '3Y', 'projected WAR over the next three seasons', '%.1f'], ['il', 'IN 3Y', 'chance he plays in the NHL three seasons from now, %', '%.0f']]}


# ---------------------------------------------------------------- soccer
def soccer_rows(players):
    out = []
    for p in players:
        if p.get('pg90') is None or not p.get('min'): continue
        out.append({'p': p, 'id': p.get('p'), 'P': p['pg90'], 'D': p.get('sv') if p.get('sv') is not None else p.get('gar90'),
                    'n': p['min'], 'car': 0, 'age': p.get('age'), 'pos': p.get('pos'), 'tm': p.get('team')})
    return teammates(out)


SOC_FULL = 34 * 90 / 90          # a full big-five season in 90s (34 matches)


def soccer_fit(par):
    S, T, A = [], [], []
    for s in range(2015, 2023):
        d = jload(os.path.join(ROOT, 'static', 'data', 'soccer-war', f'{s}.json'))
        if not d: continue
        rows = soccer_rows(d['players'])
        for r in rows: r['z'] = zof(par, r) * SOC_FULL
        zz = sorted((r['z'] for r in rows), reverse=True); S.append(zz[PER_TEAM * TEAMS['soccer'] - 1]); A.append(zz[round(ASTAR * TEAMS['soccer']) - 1]); T.append(max(r['z'] for r in rows if r['n'] >= 1500))
    return {'r': 0.0, 's': round(st.mean(S), 3), 'a': round(st.mean(A), 3), 't': round(st.mean(T), 3), 'from': [2015, 2022], 'unit': 'GAR a full season'}


def soccer_build(par, K):
    # every player of the season file, the pool the fit and the teammates' input read (data/soccer_war.json holds the top
    # 300 by GAR, which left Musiala and Kvaratskhelia with no OVR until Jan 2 2027)
    cur = (jload(os.path.join(ROOT, 'data', 'soccer_war.json'), {}) or {}).get('season')
    d = jload(os.path.join(ROOT, 'static', 'data', 'soccer-war', f'{cur}.json'), {}) or {}; rows = soccer_rows(d.get('players', [])); out = []
    rk = set(str(x) for x in (jload(os.path.join(ROOT, 'static', 'data', 'rookies', 'soccer-ids.json'), {}) or {}).get(str(cur), []))
    for r in rows:
        p = r['p']; z = zof(par, r); t = tau(par, r)
        out.append({'n': p['n'], 'id': p.get('p'), 'tm': p.get('team'), 'lg': p.get('lg'), 'pos': p.get('pos'), 'pg': p.get('pos'),
                    'age': r2(p['age'] + (1 if r.get('out') else 0), 1) if p.get('age') is not None else None, 'out': r.get('out'),
                    'rook': 1 if str(p.get('p')) in rk else None, 'ovr': gi(z * SOC_FULL, K),
                    'lo': gi((z - Z80 * t) * SOC_FULL, K) if t else None, 'hi': gi((z + Z80 * t) * SOC_FULL, K) if t else None,
                    'm': r2(p['pg90'], 3), 'x': None if r.get('out') else r2(r['D'], 3), 'smp': 0 if r.get('out') else p['min'],
                    'g': 0 if r.get('out') else p.get('mp'), 'z': r2(z * SOC_FULL, 3),
                    'xc': {'pj': r2(p.get('pj'), 1), 'p3': r2(p.get('p3'), 1), 'xmv': r2(p.get('xmv'), 1)}})
    return out, {'season': cur, 'label': f'{cur - 1}-{str(cur)[2:]}' if cur else '', 'metric': 'p/90', 'desc': 'ARKSV', 'sample': 'Min', 'xcols': [
        ['pj', '1Y', 'projected GAR next season if he plays in the big five', '%.1f'], ['p3', '3Y', 'projected GAR over the next three seasons', '%.1f'],
        ['xmv', 'xMV', 'estimated market value, EUR millions', '%.1f']]}


# ---------------------------------------------------------------- NFL
def nfl_build(K=None):
    d = jload(os.path.join(ROOT, 'static', 'data', 'nfl-war.json'), {}); P = d.get('players', [])
    q = [p for p in P if p.get('pxp') is not None and p.get('q')]
    bk = [p for p in P if p.get('pxp') is not None and not p.get('q') and p.get('sn', 0) >= 50]
    if K is None:
        top = sorted((p['pxp'] for p in q), reverse=True)[:3]
        K = {'r': round(sum(p['pxp'] * p['sn'] for p in bk) / sum(p['sn'] for p in bk), 3), 's': round(sorted((p['pxp'] for p in q), reverse=True)[PER_TEAM * TEAMS['nfl'] - 1], 3), 'a': round(sorted((p['pxp'] for p in q), reverse=True)[round(ASTAR * TEAMS['nfl']) - 1], 3),
             't': round(st.mean(top), 3), 'from': [d.get('season'), d.get('season')], 'unit': 'pXP/60'}
    # fully positional (Noah, Jan 1 2027): the z within his position (qualified players), read back in pXP/60 units and put on the
    # shared scale by rank, so the best at every position can reach the top. His call on the held-out cost: within position alone
    # read next-season value r .395 to .324 against one scale (scripts/research/nfl_poscredit_nov28/posscale.py), where the half
    # blend of Nov 28 to Jan 1 read .387 (blend.py; retest nfl_ovr_posscale). Positions with under six qualified (K, P, LS) stay
    # pooled. Team OVR reads the raw rate (z, K)
    m0, s0 = st.mean(p['pxp'] for p in q), st.pstdev([p['pxp'] for p in q]) or 1.0
    PS = {}
    for pos in {p.get('pos') for p in q}:
        v = [p['pxp'] for p in q if p.get('pos') == pos]
        if len(v) >= 6: PS[pos] = (st.mean(v), st.pstdev(v) or 1.0)
    def xb(p):
        zp = (p['pxp'] - m0) / s0
        if p.get('pos') in PS:
            w = NFL_WPOS.get(p.get('pos'), NFL_W); zp = (1 - w) * zp + w * (p['pxp'] - PS[p['pos']][0]) / PS[p['pos']][1]
        return m0 + s0 * zp
    vb = sorted((xb(p) for p in q), reverse=True)
    KB = {'r': None, 's': vb[PER_TEAM * TEAMS['nfl'] - 1], 'a': vb[round(ASTAR * TEAMS['nfl']) - 1], 't': st.mean(vb[:3])}
    out = []
    for p in P:
        if p.get('pxp') is None: continue
        out.append({'n': p['n'], 'id': p.get('id'), 'tm': p.get('tm') or p.get('t'), 'pos': p.get('pos'), 'pg': p.get('pos'), 'age': p.get('age'),
                    'ovr': gi(xb(p), KB), 'ou': r2(grade(xb(p), KB), 3),
                    'm': r2(p['pxp'], 2), 'x': r2(p.get('xp'), 2), 'smp': p.get('sn'), 'g': p.get('g'),
                    'q': 1 if p.get('q') else 0, 'z': r2(p['pxp'], 3), 'rook': 1 if p.get('rook') else None,
                    'xc': {'p1': r2(p.get('p1'), 2), 'p3': r2(p.get('p3'), 2)}})
    return out, {'season': d.get('season'), 'label': str(d.get('season')), 'metric': 'pXP/60', 'desc': 'XP/60', 'sample': 'Snaps', 'xcols': [
        ['p1', '1Y', 'projected WAR next season', '%.2f'], ['p3', '3Y', 'projected WAR over the next three seasons', '%.2f']]}, K


# ---------------------------------------------------------------- tennis
def logit(p): p = min(max(p, 1e-4), 1 - 1e-4); return math.log(p / (1 - p))


TEN_RES = os.path.join(ROOT, 'research', 'ovr_tennis_research.json')


def tennis_par(tour):
    """the tour's OVR inputs that passed the OVR gate (scripts/research/arkmetrics_dec17/tennis/score.py, the registered
    retest ovr_tennis_cs2_ideas run Dec 17 2026 on Dec 31 rows 2011-25): ATP reads ARK with this season's rARKPA and age
    (next season's ARKSV a match, held-out squared error .01479 to .01346, t -4.95, 14/15 seasons; value r .747 to .758,
    t 4.78; the same two inputs on the 200 best by ARK). WTA stays on ARK alone (the two readings kept different inputs)"""
    o = (jload(TEN_RES, {}) or {}).get(tour) or {}
    return {'beta': o['beta'], 'ship': o['ship'], 'consts': o['consts']} if o.get('ship') and o.get('beta') else None


def tennis_build(tour, K=None, par=None):
    d = (jload(os.path.join(ROOT, 'data', 'tennis.json'), {}).get('tours') or {}).get(tour, {})
    P = [p for p in d.get('players', []) if p.get('ark') is not None]
    if par:
        # D is the board's rARKPA (over the top-100 mean: the fit's rows were not centred, which moves every z by one
        # constant and no rank); a row with no statistics in the 52 weeks takes the rARKPA its ARK predicts on the board
        have = [(logit(p['ark']), p['rpa']) for p in P if p.get('rpa') is not None]
        if len(have) > 2:
            mx, my = st.mean(x for x, _ in have), st.mean(y for _, y in have)
            sl = sum((x - mx) * (y - my) for x, y in have) / (sum((x - mx) ** 2 for x, _ in have) or 1)
        else: mx = my = sl = 0.0
        zf = lambda p: zof(par, {'P': logit(p['ark']), 'D': p['rpa'] if p.get('rpa') is not None else my + sl * (logit(p['ark']) - mx),
                                 'age': p.get('age'), 'n': (p.get('w') or 0) + (p.get('l') or 0),
                                 'car': max((p.get('nm') or 0) - (p.get('w') or 0) - (p.get('l') or 0), 0)})
    else: zf = lambda p: logit(p['ark'])
    zs = sorted((zf(p) for p in P), reverse=True)
    if K is None:
        K = {'r': round(zs[min(99, len(zs) - 1)], 4), 's': round(zs[min(PER_TEAM * TEAMS['tennis'], len(zs)) - 1], 4), 'a': round(zs[round(ASTAR * TEAMS['tennis']) - 1], 4), 't': round(st.mean(zs[:3]), 4),
             'unit': "next season's ARKSV a match" if par else 'ARK log-odds'}
    out = []
    for p in P:
        z = zf(p)
        out.append({'n': p['n'], 'id': p.get('id'), 'nat': p.get('nat'), 'age': p.get('age'), 'ovr': gi(z, K),
                    'm': r2(p['ark'] * 100, 1), 'x': p.get('rank'), 'smp': p.get('nm'), 'elo': p.get('elo'), 'z': r2(z, 4),
                    'xc': dict({k: r2(p[k] * 100, 1) if p.get(k) is not None else None for k in ('pj12', 'pH', 'pC', 'pG')},
                               **({'rpa': r2(p.get('rpa'), 1)} if par else {}))})
    return out, {'label': tour.upper(), 'metric': 'ARK', 'desc': 'Rank', 'sample': 'Matches', 'xcols': (
        [['rpa', 'rARKPA', 'points won a 100 points over the average top-100 player against the same opponents, last 52 weeks; with ARK and age, an OVR input', '%+.1f']] if par else []) + [
        ['pj12', '1Y', 'projected ARK in 12 months if still active', '%.1f'], ['pH', 'Hard', 'win chance against the average top-50 player on hard courts, %', '%.0f'],
        ['pC', 'Clay', 'the same on clay, %', '%.0f'], ['pG', 'Grass', 'the same on grass, %', '%.0f']],
        'inputs': (['ARK'] + [{'holistic': 'rARKPA', 'holisticN': 'rARKPA', 'shrink': 'matches', 'age': 'age'}.get(v, v) for v in par['ship']]) if par else ['ARK']}, K


# ---------------------------------------------------------------- CS2
def cs2_build(K=None):
    d = jload(os.path.join(ROOT, 'data', 'cs2_players.json'), {}); P = [p for p in d.get('board', []) if p.get('rwa') is not None]
    if K is None:
        t1 = [p['rwa'] for p in P if p.get('tier') == 1]
        top = sorted((p['rwa'] for p in P), reverse=True)[:3]
        K = {'r': d.get('repl', -2.91), 's': round(sorted((p['rwa'] for p in P), reverse=True)[PER_TEAM * TEAMS['cs2'] - 1], 3), 'a': round(sorted((p['rwa'] for p in P), reverse=True)[round(ASTAR * TEAMS['cs2']) - 1], 3), 't': round(st.mean(top), 3), 'unit': 'ARKRWA'}
    out = []
    for p in P:
        out.append({'n': p['n'], 'id': p.get('id'), 'tm': p.get('tm'), 'tk': p.get('tk'), 'logo': p.get('logo'), 'nat': p.get('nat'),
                    'tier': p.get('tier'), 'age': r2(p.get('age'), 1), 'ovr': gi(p['rwa'], K), 'm': r2(p['rwa'], 2),
                    'x': r2(p.get('d90'), 2), 'smp': p.get('maps'), 'z': r2(p['rwa'], 3),
                    'xc': {'p6': r2(p.get('p6'), 2), 'rar': r2(p.get('rar'), 0), 'xtv': p.get('xtv')}})
    # the 6M column only while the projection passes its own gate (data/cs2_proj_fit.json `keep`); no row carries p6 otherwise
    six = [['p6', '6M', 'projected ARKRWA in six months if still active', '%+.2f']] if any(p.get('p6') is not None for p in P) else []
    return out, {'label': '', 'metric': 'ARKRWA', 'desc': 'Δ90', 'sample': 'Maps', 'xcols': six + [
        ['rar', 'RAR', 'rounds above replacement over the last year', '%.0f']]}, K



# ---------------------------------------------------------------- team OVR
# A team's value is its players' z weighted by the minutes they play (scripts/research/ovr_nov28/team.py: held out, next
# season's team rating from the minutes they went on to play R2 .699 NBA / .522 NHL, against .579 / .451 on last season's
# minutes, .585 / .364 on depth slots fit by rank and .584 / .383 on the top players equally). In season the minutes so far.
#   NBA  sum(z x MP) / sum(MP) x 5 (team rating, points a 100 over average)    NHL  sum(WAR a 60 x TOI / 60) x 82 / games
#   NFL  sum(pXP/60 x snaps / 60) / games                                     CS2  mean ARKRWA of the five with the most maps
def team_value(sp, rows):
    T = {}
    for r in rows:
        t = (r.get('tk') if sp == 'cs2' else str(r.get('tm') or '').split('/')[-1]) or ''
        if t and t != 'None': T.setdefault(t, []).append(r)
    out = {}
    for t, pl in T.items():
        if sp == 'nba':
            w = sum(r['smp'] for r in pl)
            if w: out[t] = sum(r['z'] * r['smp'] for r in pl) / w * 5
        elif sp == 'nhl':
            g = max(r.get('g') or 0 for r in pl)
            if g: out[t] = sum(r['zr'] * r['smp'] / 60 for r in pl) * 82 / g
        elif sp == 'nfl':
            g = max(r.get('g') or 0 for r in pl)
            if g: out[t] = sum(r['z'] * r['smp'] / 60 for r in pl) / g
        elif sp == 'cs2':
            five = sorted(pl, key=lambda r: -(r.get('smp') or 0))[:5]
            if len(five) == 5: out[t] = sum(r['z'] for r in five) / 5
    if sp == 'cs2':
        # the player board holds the top 400 only, so five of a team's players are on it for about 40 of the ranked teams; the
        # rest take data/cs2.json's team ARKRWA (the same ARKRWA, every rated player of the current roster, 3+ needed, summed: / 5 is
        # the mean), which reads r .99 against the board five where both exist (Dec 9 audit)
        for t in (jload(os.path.join(ROOT, 'data', 'cs2.json'), {}) or {}).get('teams') or []:
            if t.get('k') and t.get('rwa') is not None and t['k'] not in out:
                out[t['k']] = t['rwa'] / 5; T.setdefault(t['k'], []); CS2T[t['k']] = t
    return out, T


CS2T = {}   # cs2.json team rows taken for team OVR (name, logo, tier when the board holds none of the five)


def team_fit(P, K):
    """anchors for team OVR: replacement roster 60, the median team 75, the mean of each season's best team 97"""
    TK = {}
    F = nba_files(); med, top = [], []
    for s_ in sorted(F):
        if s_ < 2016 or s_ >= max(F): continue
        rows = [{'tm': r['p'].get('tm'), 'z': zof(P['nba'], r), 'smp': r['n']} for r in nba_rows(s_, F)]
        v, _ = team_value('nba', rows); med.append(st.median(v.values())); top.append(max(v.values()))
    TK['nba'] = {'r': K['nba']['r'] * 5, 's': round(st.mean(med), 3), 't': round(st.mean(top), 3), 'unit': 'team rating'}
    F = nhl_files(); med, top = [], []
    for s_ in sorted(F):
        if s_ < 2014 or s_ >= max(F) or jload(F[s_], {}).get('games', 82) < 82: continue
        rows = [{'tm': r['p'].get('tm'), 'zr': zof(P['nhl'][r['grp']], r), 'smp': r['n'], 'g': r['p'].get('gp')} for r in nhl_rows(s_, F)]
        v, _ = team_value('nhl', rows); med.append(st.median(v.values())); top.append(max(v.values()))
    TK['nhl'] = {'r': 0.0, 's': round(st.mean(med), 3), 't': round(st.mean(top), 3), 'unit': 'team pWAR, 82 games'}
    rows, _, _ = nfl_build(K['nfl']); v, T = team_value('nfl', rows)
    rep = st.mean(K['nfl']['r'] * sum(r['smp'] for r in T[t]) / 60 / max(r.get('g') or 1 for r in T[t]) for t in v)
    TK['nfl'] = {'r': round(rep, 3), 's': round(st.median(v.values()), 3), 't': round(max(v.values()), 3), 'unit': 'pXP a game over average regulars'}
    rows, _, _ = cs2_build(K['cs2']); v, T = team_value('cs2', rows)
    t1 = [x for t, x in v.items() if any(r.get('tier') == 1 for r in T[t])]
    TK['cs2'] = {'r': K['cs2']['r'], 's': round(st.median(t1), 3), 't': round(max(v.values()), 3), 'unit': 'mean ARKRWA of the five'}
    return TK


def team_rows(sp, rows, K):
    v, T = team_value(sp, rows); out = []
    for t, x in v.items():
        pl = sorted(T[t], key=lambda r: -(r.get('ovr') or 0)); c = CS2T.get(t) if sp == 'cs2' else None
        out.append({'tm': t, 'n': (c or {}).get('n') or (pl[0].get('tm') if sp == 'cs2' and pl else t), 'ovr': gi(x, K, False), 'v': r2(x, 3),
                    'np': sum(1 for q in c.get('ros') or []) if c and not pl else len(pl),
                    'logo': bool(c.get('logo')) if c else pl[0].get('logo'),
                    'tier': (c.get('tier') if c else min((r.get('tier') or 9) for r in pl)) if sp == 'cs2' else None,
                    'top': [[r['n'], r['ovr'], r.get('pos')] for r in pl[:3]]})
    out.sort(key=lambda r: -r['v'])
    for i, r in enumerate(out): r['rk'] = i + 1
    return out

# ---------------------------------------------------------------- fit / run
def research_par(R, key):
    x = R.get(key) or {}
    if not x.get('beta'): return None
    r4 = (R.get('round4') or {}).get(key) or {}
    if r4.get('ship') and r4.get('beta'):        # round 4 context that passed against the round 3 form (round4.py)
        return {'beta': r4['beta'], 'ship': r4['feats'], 'consts': r4['consts'],
                'bands': {k: x['bands'][k] for k in ('t0', 't1', 'c0')} if x.get('bands') else None}
    r3 = (R.get('round3') or {}).get(key) or {}
    if r3.get('ship') and r3.get('beta'):        # round 3 ideas that passed against the round 2 form (round3.py)
        return {'beta': r3['beta'], 'ship': r3['feats'], 'consts': r3['consts'],
                'bands': {k: x['bands'][k] for k in ('t0', 't1', 'c0')} if x.get('bands') else None}
    r2_ = (R.get('round2') or {}).get(key) or {}
    if r2_.get('ship') and r2_.get('beta'):      # round 2 ideas that passed against the live form (scripts/research/ovr_nov28/round2.py)
        return {'beta': r2_['beta'], 'ship': r2_['feats'], 'consts': r2_['consts'],
                'bands': {k: x['bands'][k] for k in ('t0', 't1', 'c0')} if x.get('bands') else None}
    return {'beta': x['beta'], 'ship': x.get('ship', []), 'consts': x.get('consts', {}),
            'bands': {k: x['bands'][k] for k in ('t0', 't1', 'c0')} if x.get('bands') else None}


def fit():
    R = jload(RES, {})
    par = {'nba': research_par(R, 'nba'), 'soccer': research_par(R, 'soccer'),
           'nhl': {g: research_par(R, 'nhl' + g) for g in 'FDG'}}
    K = {'nba': nba_fit(par['nba']), 'nhl': nhl_fit(par['nhl']), 'soccer': soccer_fit(par['soccer'])}
    _, _, K['nfl'] = nfl_build()
    for t in ('atp', 'wta'): par[t] = tennis_par(t); _, _, K[t] = tennis_build(t, None, par[t])
    _, _, K['cs2'] = cs2_build()
    K['team'] = team_fit(par, K)
    import datetime as dt
    out = {'asof': dt.date.today().isoformat(), 'scale': {'repl': LO, 'starter': PMID, 'teamStarter': MID, 'top': HI, 'cap': CAP, 'floor': FLOOR},
           'par': par, 'anchors': K}
    json.dump(out, open(FIT, 'w'), indent=1)
    print(json.dumps(K, indent=1))
    return out


def fit_tennis():
    """--fit-tennis: the two tours' inputs and anchors again, every other sport's left as fit (a tennis input that
    ships or comes down changes the unit the tennis anchors are in)"""
    Fd = jload(FIT)
    if not Fd: return fit()
    for t in ('atp', 'wta'):
        par = tennis_par(t)
        if par == Fd['par'].get(t) and Fd['anchors'].get(t): Fd['par'][t] = par; continue      # same inputs: the anchors stand
        Fd['par'][t] = par; _, _, Fd['anchors'][t] = tennis_build(t, None, par)
    json.dump(Fd, open(FIT, 'w'), indent=1)
    print(json.dumps({t: Fd['anchors'][t] for t in ('atp', 'wta')}, indent=1))
    return Fd


def posrank(rows):
    by = {}
    for r in sorted(rows, key=lambda r: (-(r['ovr'] or 0), -(r.get('z') or 0))): by.setdefault(r.get('pg') or r.get('pos'), []).append(r)
    for v in by.values():
        for i, r in enumerate(v): r['prk'] = i + 1


def build(sports):
    Fd = jload(FIT)
    if not Fd: Fd = fit()
    P, K = Fd['par'], Fd['anchors']; os.makedirs(OUTD, exist_ok=True)
    summ = jload(SUM, {}) or {}
    import datetime as dt
    for sp in sports:
        if sp == 'nba': rows, meta = nba_build(P['nba'], K['nba'])
        elif sp == 'nhl': rows, meta = nhl_build(P['nhl'], K['nhl'])
        elif sp == 'soccer': rows, meta = soccer_build(P['soccer'], K['soccer'])
        elif sp == 'nfl': rows, meta, _ = nfl_build(K['nfl'])
        elif sp in ('atp', 'wta'): rows, meta, _ = tennis_build(sp, K[sp], P.get(sp))
        elif sp == 'cs2': rows, meta, _ = cs2_build(K['cs2'])
        else: continue
        rows = [r for r in rows if r.get('ovr') is not None]
        rows.sort(key=lambda r: (-r['ovr'],) + tiebreak(sp, rows)(r))
        for i, r in enumerate(rows): r['rk'] = i + 1; r['sk'] = len(rows) - i      # sk: the board's OVR sort key (ties broken)
        posrank(rows)
        if sp in K.get('team', {}):
            meta['teams'] = team_rows(sp, rows, K['team'][sp]); meta['teamAnchors'] = K['team'][sp]
            summ.setdefault('teams', {})[sp] = meta['teams'][:10]
        meta['replOVR'] = gi(K[sp]['r'], K[sp]) if K[sp].get('r') is not None else None
        meta.update(sport=sp, asof=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), n=len(rows), anchors=K[sp])
        json.dump(dict(meta, rows=rows), open(os.path.join(OUTD, f'{sp}.json'), 'w'), separators=(',', ':'))
        # the card lookup (gfx.js pcOvr / team card): name, team, OVR; teams' OVR and rank
        SD = os.path.join(ROOT, 'static', 'data', 'ovr'); os.makedirs(SD, exist_ok=True)
        json.dump({'label': meta.get('label'), 'p': [[r['n'], str(r.get('tk') if sp == 'cs2' else r.get('tm') or ''), r['ovr']] for r in rows],
                   't': {t['tm']: [t['ovr'], t['rk'], len(meta.get('teams') or [])] for t in meta.get('teams') or []}},
                  open(os.path.join(SD, f'{sp}.json'), 'w'), separators=(',', ':'), ensure_ascii=False)
        summ[sp] = dict(meta, top=[{k: r.get(k) for k in ('n', 'tm', 'pos', 'ovr', 'lo', 'hi', 'age')} for r in rows[:30]])
        print(sp, len(rows), [(r['n'], r['ovr']) for r in rows[:5]])
    json.dump(summ, open(SUM, 'w'), indent=1)


def _test():
    K = {'r': -1.0, 's': 1.0, 't': 9.0}
    assert gi(-1.0, K, False) == 60 and gi(1.0, K, False) == 75 and gi(9.0, K, False) == 97
    assert gi(100, K) == CAP and gi(-100, K) == FLOOR
    assert gi(0.0, K, False) == 68 and gi(5.0, K, False) == 86
    assert gi(1.0, K) == 80 and gi(9.0, K) == 97 and gi(-1.0, K) == 75 and gi(5.0, K) == 91
    par = {'beta': [0.0, 1.0, 0.5, 0.1, 0.0], 'ship': ['holisticN', 'age'], 'consts': {'medn': 100.0, 'age0': 27.0}}
    r = {'P': 2.0, 'D': 4.0, 'n': 100.0, 'car': 0, 'age': 28}
    assert abs(zof(par, r) - (2.0 + 0.5 * 2.0 + 0.1 * 1.0)) < 1e-9
    print('ovr: tests pass')


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--test' in a: _test()
    elif '--fit-tennis' in a: fit_tennis(); build(['atp', 'wta'])
    elif '--fit' in a: fit(); build(SPORTS)
    else: build([s for s in a if s in SPORTS] or SPORTS)
