# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NBA ARKPM (proj) and contract surplus for the NBA ARKBOARD (static/data/nba-proj.json, data/nba_proj_fit.json).

ARKPM (proj): each player's ARKPM to date blended with his preseason prior (nba_xpm.prior_xpm: his two seasons before,
aged, shrunk toward a newcomer), weighted by minutes,

    proj = prior + (ARKPM to date - prior) x MP / (k + MP),   80% interval proj +/- 1.28 x tau x sqrt(k / (k + MP))

tau^2 (spread of true talent around the prior) and sigma^2 (noise per minute; k = sigma^2 / tau^2) are fit on every
player-season 2012-26 from season-end ARKPM against the prior: E[(ARKPM - prior)^2] = tau^2 + sigma^2 / MP, separately for
veterans (500+ MP in the two seasons before) and newcomers. Held out one season at a time, the 80% interval for a
season's ARKPM covers 80% (see --fit). Display only: the same posterior failed as a game model input (Oct 23,
scripts/nba_inseason.py), where team ratings and the line already carry it.

Contract surplus: the minimum salary + projected VORA x $ per win, minus salary (his live deal on
the payroll page, data/payrolls/nba.json, y1 = this season; what a former club still owes him is that club's dead money).
  season VORA = VORA to date + rest of season at ARKPM (proj) x his minutes per game x his share of this season's games
  $ per win   = league payroll above the minimum / league projected VORA (the market's going rate this season)
  later years = ARKPM (proj) aged on the game model's aging curve (nba_games.aging_curve), the same minutes at last season's games share,
                $ per win grown CAP_G a year with the cap. A player option is a year he takes only when it pays him more
                than he is worth (team surplus min(0, value - salary)); a team option one the team takes only when he
                is worth more (max(0, value - salary)).

1Y / 3Y (p1, p3): next season's and the next three seasons' minutes-weighted ARKPM given he plays (fit on seasons with
  minutes, weighted by them). The 3Y is then the exit hurdle (Noah, Nov 19 2026): stay x that + (1 - stay) x -2, stay =
  the chance he plays in the next three seasons ('exit' and the grid's 'stay' in the fit file,
  scripts/research/sweep_nov19/methods/hurdle_nba_grid.py; st3 on each row). The 1Y stays ARKPM given he plays. From ARKPM (proj), age and the minutes above,
  plus (form H4) a hinge max(0, proj - 3), the two seasons before reliability-weighted, and proj x ln(minutes over
  three seasons) (data/nba_proj3y_fit.json 'cp', scripts/nba_proj3y_play_research.py; without 'cp' the older
  coefficients 'c', whose target pulls every player toward -2 with 500 / 1,000 minutes). Display only;
  the contract years below still age ARKPM (proj) on the curve (the 3Y form did not beat that on VORA early in a season).

  python3 scripts/nba_proj.py --fit     # refit tau / sigma (data/nba_proj_fit.json) with the held-out coverage check
  python3 scripts/nba_proj.py           # this season's projections and surplus (after scripts/payrolls.py nba)
Stdlib only."""
import datetime as dt, json, math, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nba_xpm as X

ROOT = X.ROOT
FIT = os.path.join(ROOT, 'data', 'nba_proj_fit.json')
OUT = os.path.join(ROOT, 'static', 'data', 'nba-proj.json')
PAY = os.path.join(ROOT, 'data', 'payrolls', 'nba.json')
CLUB = {'BKN': 'BRK', 'CHA': 'CHO', 'GS': 'GSW', 'NO': 'NOP', 'NY': 'NYK', 'PHX': 'PHO', 'SA': 'SAS', 'UTAH': 'UTA', 'WSH': 'WAS'}   # the logo codes -> Basketball-Reference's
Z80 = 1.2816
VET_MP = 500                       # minutes over the two seasons before that make a veteran
G0 = 15                            # games of last season's minutes per game the current pace is blended with
SHARE_K = 10                       # club games at a .8 share his own are blended with (scripts/research/audit_jan02/nba/share.py)
CAP_G = 0.07                       # yearly growth of $ per win in later contract years (the cap's recent growth)
FIT3 = os.path.join(ROOT, 'data', 'nba_proj3y_fit.json')


def proj3(fit3, f):
    """the 1Y / 3Y projection (scripts/nba_proj3y_research.py F4, + H4 terms from nba_proj3y_star_research.py):
    (proj, age, M, ...) -> (next season, next three),
    coefficients at season share f, linear between the grid's points"""
    g = fit3['grid']; f = min(max(f, g[0]['f']), 1.0)
    i = max(j for j in range(len(g)) if g[j]['f'] <= f); i = min(i, len(g) - 2)
    t = (f - g[i]['f']) / (g[i + 1]['f'] - g[i]['f'])
    ck = 'cp' if all('cp' in x for x in g) else 'c'         # ARKPM given he plays (nba_proj3y_play_research.py)
    C = {k: [a + (b - a) * t for a, b in zip(g[i][ck][k], g[i + 1][ck][k])] for k in ('y1', 'y3y')}
    A0, form, hc = fit3['A0'], fit3.get('form', 'F4'), fit3.get('HC', 3.0)
    def go(pj, age, m, d1=0.0, d2=0.0, c3=0.0):
        """d1, d2: (ARKPM + 2) x MP / (MP + 1000) in the two seasons before (0 off the board); c3: minutes this season and
        the two before (form H4, scripts/nba_proj3y_star_research.py)"""
        a, lm = age - A0, math.log1p(max(m, 0))
        x = [1, pj, a, a * a, lm, pj * a, pj * (lm - 7)]
        if form == 'H4':
            x += [max(0.0, pj - hc), d1, d2, pj * (math.log1p(c3) - 8)]
        return tuple(sum(c * v for c, v in zip(C[k], x)) for k in ('y1', 'y3y'))
    # the exit hurdle ('exit', scripts/research/sweep_nov19/methods/hurdle_nba_grid.py): the chance he plays in the next three
    # seasons, coefficients at the same season share
    ex = fit3.get('exit') or {}
    if ex.get('kept') and all('stay' in x for x in g):
        sm = {j: [u + (v - u) * t for u, v in zip(g[i]['stay'][j], g[i + 1]['stay'][j])] for j in ('mu', 'sd', 'b')}
        def stay(pj, age, m, share):
            a = age - A0
            hz = [1.0, pj, a, a * a, math.log1p(max(m, 0)), share]
            return 1 / (1 + math.exp(-sum(bb * (v - u) / d for bb, v, u, d in zip(sm['b'], hz, sm['mu'], sm['sd']))))
        go.stay, go.wash = stay, ex.get('wash', -2.0)
    return go


def load(s):
    fn = os.path.join(X.OUT, f'{s}.json')
    return json.load(open(fn)) if os.path.exists(fn) else None


def past_mp(season):
    m = {}
    for k in (1, 2):
        d = load(season - k)
        for p in (d['players'] if d else []):
            m[p['id']] = m.get(p['id'], 0) + p['mp']
    return m


def lsq(rows):
    """(tau2, sig2) from e^2 = tau2 + sig2 / mp, least squares"""
    n = len(rows); a = sum(1 / m for m, _ in rows); b = sum(1 / m ** 2 for m, _ in rows)
    y = sum(e * e for _, e in rows); yz = sum(e * e / m for m, e in rows)
    det = n * b - a * a
    return (y * b - a * yz) / det, (n * yz - a * y) / det


def fit(lo=2012, hi=2026):
    rows = {'vet': {}, 'new': {}}
    for s in range(lo, hi + 1):
        d = load(s)
        if not d: continue
        prior, old = X.prior_xpm(s), past_mp(s)
        for p in d['players']:
            if p.get('pr') or p['mp'] < 50 or p.get('xpm') is None: continue
            g = 'vet' if old.get(p['id'], 0) >= VET_MP else 'new'
            rows[g].setdefault(s, []).append((p['mp'], p['xpm'] - prior(p['id'])[0]))
    out = {'seasons': [lo, hi], 'z80': Z80}
    for g, by in rows.items():
        allr = [r for v in by.values() for r in v]
        t2, s2 = lsq(allr)
        cov = {}
        for s, te in by.items():                            # leave one season out: refit, cover the held-out season
            a, b = lsq([r for k, v in by.items() if k != s for r in v])
            cov[s] = sum(abs(e) < Z80 * math.sqrt(a + b / m) for m, e in te) / len(te)
        c = sorted(cov.values())
        out[g] = {'n': len(allr), 'tau2': round(t2, 3), 'sig2': round(s2, 1), 'k': round(s2 / t2),
                  'cover80': round(sum(c) / len(c), 3), 'coverMin': round(c[0], 3), 'coverMax': round(c[-1], 3)}
        print(g, out[g])
    json.dump(out, open(FIT, 'w'), indent=1)


def contracts():
    """live contracts by Basketball-Reference id from the payroll file (scripts/payrolls.py, the club pages). Until Jan 2 2027
    this read contracts/players.html, whose one row a player adds what former clubs still owe him to his salary (Lillard $35.9M
    on a $13.4M deal) and leaves a waived player on his old contract"""
    d = json.load(open(PAY))
    if d['season'] != json.load(open(X.INDEX))['current']: print('contracts: the payroll file is for', d['season'], flush=True)
    return live_deals(d['players'])


def live_deals(players):
    out = {}
    for p in players:
        if p.get('dead') or p['h'][0] is None: continue
        yrs = []
        y6 = p.get('y6') or [None, None]
        for h, o in zip(p['h'] + y6[:1], p['o'] + y6[1:]):
            if h is None: break
            yrs.append((round(h * 1e6), {'PO': 'P', 'ETO': 'P', 'TO': 'T'}.get(o or '', '')))
        out[p['id']] = {'tm': CLUB.get(p['tm'], p['tm']), 'yrs': yrs}
    return out


def test():
    d = live_deals([{'id': 'a', 'tm': 'PHX', 'h': [13.4, 14.0, None], 'o': [None, 'PO', None]}, {'id': 'a', 'tm': 'MIL', 'dead': 1, 'h': [22.5, 22.5]},
                    {'id': 'b', 'tm': 'MIL', 'dead': 1, 'h': [3.0]}, {'id': 'c', 'tm': 'LAL', 'h': [None, 5.0], 'o': [None, None]}])
    assert d == {'a': {'tm': 'PHO', 'yrs': [(13400000, ''), (14000000, 'P')]}}, d     # dead money is not his salary
    print('nba_proj --test ok')


def project():
    f = json.load(open(FIT))
    idx = json.load(open(X.INDEX)); season = idx['current']
    cur, last = load(season), load(season - 1)
    prior, old = X.prior_xpm(season), past_mp(season)
    lastp = {p['id']: p for p in (last['players'] if last else [])}
    gp = cur['games'] if cur else 0                         # team games played so far (the most by any player)
    left = max(0, 82 - gp)
    curp = {p['id']: p for p in (cur['players'] if cur else [])}
    con = contracts()
    lastn = {}
    if last:
        for p in last['players']: lastn[p['id']] = p
    ids = set(curp) | {i for i in con if i in lastp}
    aging = __import__('nba_games').aging_curve(season)
    fit3 = json.load(open(FIT3)) if os.path.exists(FIT3) else None
    p3 = proj3(fit3, (gp or 0) / 82) if fit3 else None
    try:            # the G League term (scripts/gleague.py): a season there moves the 1Y / 3Y
        import gleague
        glt = gleague.term(fit3, season)
    except Exception as e:
        print('gleague term skipped:', e, flush=True); glt = {}
    hist = [{p['id']: p for p in (d['players'] if d else []) if p.get('xpm') is not None and not p.get('pr')}
            for d in (last, load(season - 2))]
    rows = []
    for pid in ids:
        c, l = curp.get(pid), lastp.get(pid)
        g = 'vet' if old.get(pid, 0) >= VET_MP else 'new'
        t2, k = f[g]['tau2'], f[g]['k']
        q = prior(pid)
        mp = c['mp'] if c and not c.get('pr') else 0
        x = c.get('txpm', c['xpm']) if mp else None   # shown: ARKPM to date (rARKPM); the projection below stays on the box blend it was fit on
        w = mp / (k + mp)
        pv = [q[i] + ((c[key] - q[i]) * w if mp else 0) for i, key in enumerate(('xpm', 'oxpm', 'dxpm'))]
        sd = math.sqrt(t2 * k / (k + mp))
        # minutes: this season's pace blended with last season's over G0 games; games: his share of last season's
        lmpg = l['mp'] / l['g'] if l and l['g'] else None
        cg = c['g'] if c else 0
        mpg = ((lmpg * G0 + mp) / (G0 + cg)) if lmpg is not None else (mp / cg if cg else None)
        if mpg is None: continue
        share = ((l['g'] if l else 0) + 0.8 * 20) / ((last['games'] if l else 0) + 20)
        share = min(1.0, share)
        # what is left of this season: his share of his club's games so far, over SHARE_K games at .8 (Jan 2 2027; held out
        # 2013-14 to 2025-26 the miss on minutes a club game went 6.05 to 5.36, t -15.6; last season's share adds nothing past it)
        now = min(1.0, (cg + 0.8 * SHARE_K) / (max(gp, cg) + SHARE_K))
        vorx0 = c['vorx'] if mp else 0.0
        vrest = X.VORX_K * (pv[0] - X.VORX_REP) * mpg * now * left / 48
        r = {'id': pid, 'n': (c or l)['n'], 'tm': (c['tm'] if mp and '/' not in c['tm'] else None) or (con.get(pid) or {}).get('tm') or (c or l)['tm'], 'pos': (c or l)['pos'],
             'age': (c['age'] if c else (l['age'] or 0) + 1 if l else None), 'mp': mp, 'xpm': x,
             'prior': round(q[0], 1), 'pxpm': round(pv[0], 1), 'poxpm': round(pv[1], 1), 'pdxpm': round(pv[2], 1),
             'lo': round(pv[0] - Z80 * sd, 1), 'hi': round(pv[0] + Z80 * sd, 1), 'w': round(w, 2),
             'pmp': round(mp + mpg * now * left), 'pvorx': round(vorx0 + vrest, 2),
             'mpg82': mpg * share * 82}
        if p3 and r['age']:
            h1, h2 = hist[0].get(pid), hist[1].get(pid)
            d = [(h['xpm'] + 2) * h['mp'] / (h['mp'] + 1000) if h else 0.0 for h in (h1, h2)]
            c3 = mp + sum(h['mp'] for h in (h1, h2) if h)
            y1, y3 = p3(pv[0], r['age'], mpg * share * 82, d[0], d[1], c3)
            g1, g3 = glt.get(pid, (0.0, 0.0))
            y3 += g3
            if getattr(p3, 'stay', None):
                # 3Y = the chance he plays in the next three seasons x ARKPM given he plays + the rest at replacement
                st = p3.stay(pv[0], r['age'], mpg * share * 82, min(1.0, cg / gp) if gp else 0.0)
                y3 = st * y3 + (1 - st) * p3.wash
                r['st3'] = round(100 * st)
            r['p1'], r['p3'] = round(y1 + g1, 1), round(y3, 1)
        if pid in con: r['sal'] = con[pid]['yrs']
        rows.append(r)
    try:   # today's club from RotoWire's transaction news; released or retired reads FA (Nov 5 2026)
        import rotowire_moves
        rotowire_moves.retag('nba', rows, club='tm', released=True, label='proj')
    except ImportError:
        pass
    for r in rows:                                          # waived since the payroll pull: no contract to value
        if r['tm'] == 'FA': r.pop('sal', None)
    # the market's $ per win this season: payroll above the minimum over the projected wins it buys
    paid = [r for r in rows if r.get('sal')]
    sal1 = sorted(r['sal'][0][0] for r in paid)
    mn = max(set(sal1), key=sal1.count)                     # the most common salary is the league minimum
    dpw = sum(max(0, s - mn) for s in sal1) / sum(r['pvorx'] for r in paid)
    for r in rows:
        mpg82 = r.pop('mpg82')
        if not r.get('sal'): continue
        yrs, tot, by = r.pop('sal'), 0.0, []
        for j, (s, opt) in enumerate(yrs):
            if j == 0: v = r['pvorx']
            else:
                xj = r['pxpm'] + (sum(aging(r['age'] + i) for i in range(1, j + 1)) if aging and r['age'] else 0)
                v = X.VORX_K * (xj - X.VORX_REP) * mpg82 / 48
            val = (mn + v * dpw) * (1 + CAP_G) ** j         # a roster spot costs the minimum, so replacement is worth it
            sp = val - s
            if j and opt == 'P': sp = min(0.0, sp)       # this season's options are already decided
            elif j and opt == 'T': sp = max(0.0, sp)
            by.append([round(s / 1e6, 2), round(val / 1e6, 2), opt if j else '']); tot += sp
        r['sal'] = by[0][0]; r['val'] = by[0][1]; r['sur'] = round(by[0][1] - by[0][0], 2)
        r['yrs'] = by; r['csur'] = round(tot / 1e6, 1)
    try:            # headshots: the ARKPM board's ESPN ids (scripts/faces.py) for this season
        ph = {p['id']: p['ph'] for p in json.load(open(os.path.join(ROOT, 'static', 'data', 'nba-xpm', f'{season}.json')))['players'] if p.get('ph')}
        for r in rows:
            if r['id'] in ph: r['ph'] = ph[r['id']]
    except Exception as e:
        print('faces skipped', e)
    rows.sort(key=lambda r: -r['pxpm'])
    out = {'season': season, 'label': f'{season - 1}-{str(season)[2:]}',
           'asof': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), 'games': gp,
           'dpw': round(dpw / 1e6, 2), 'min': round(mn / 1e6, 2), 'capG': CAP_G,
           'k': {g: f[g]['k'] for g in ('vet', 'new')}, 'players': rows}
    old = json.load(open(OUT)) if os.path.exists(OUT) else None
    if old and {k: v for k, v in old.items() if k != 'asof'} == {k: v for k, v in out.items() if k != 'asof'}:
        print('unchanged'); return
    json.dump(out, open(OUT, 'w'), separators=(',', ':'))
    print(f"{season}: {len(rows)} players, {len(paid)} with contracts, $/win {dpw / 1e6:.2f}M, min {mn / 1e6:.2f}M")


if __name__ == '__main__':
    if '--fit' in sys.argv: fit()
    elif '--test' in sys.argv: test()
    else: project()
