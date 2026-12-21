# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The NFL draft's compensatory picks, projected for the mock drafts before the league awards them in March.

    python3 scripts/nfl_comp_picks.py [draft year] [--stale DAYS]    -> data/nfl_comp_picks.json   (pandas + pyarrow; nfl.yml)
    python3 scripts/nfl_comp_picks.py --test

Free agents who signed elsewhere as unrestricted free agents (OverTheCap's contract history through nflverse, type UFA:
a player who was cut signs as SFA and never counts), each valued by his yearly average. A team's losses are cancelled by
its gains, the highest gain first: it cancels the highest loss left in its own round, else the highest one in a later
round, else the lowest one in an earlier round. What is left is a pick, four a team at most, 32 in all, the best by value.
The round is the value's percentile among the players under contract that season. The league also counts snaps and honours,
which this leaves out. The size of the league the shares are read on (SIZE) was picked on the 2020-26 drafts, held out by draft
(scripts/research/mock_logic_dec21/comp.py). Once the league's own list is on the draft's Wikipedia page, that list is used.
cfb_teams.mjs addCompPicks puts them after the 32 picks of their round.
"""
import collections, datetime, json, math, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, 'scripts', '.cache', 'draft')
OUT = os.path.join(ROOT, 'data', 'nfl_comp_picks.json')
NV = 'https://github.com/nflverse/nflverse-data/releases/download/contracts/historical_contracts.parquet'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36'
NICK = {'49ers': 'SF', 'Bears': 'CHI', 'Bengals': 'CIN', 'Bills': 'BUF', 'Broncos': 'DEN', 'Browns': 'CLE', 'Buccaneers': 'TB', 'Cardinals': 'ARI',
        'Chargers': 'LAC', 'Chiefs': 'KC', 'Colts': 'IND', 'Commanders': 'WSH', 'Cowboys': 'DAL', 'Dolphins': 'MIA', 'Eagles': 'PHI', 'Falcons': 'ATL',
        'Giants': 'NYG', 'Jaguars': 'JAX', 'Jets': 'NYJ', 'Lions': 'DET', 'Packers': 'GB', 'Panthers': 'CAR', 'Patriots': 'NE', 'Raiders': 'LV',
        'Rams': 'LAR', 'Ravens': 'BAL', 'Saints': 'NO', 'Seahawks': 'SEA', 'Steelers': 'PIT', 'Texans': 'HOU', 'Titans': 'TEN', 'Vikings': 'MIN',
        'Redskins': 'WSH', 'Football Team': 'WSH', 'Washington': 'WSH'}
CITY = {'Arizona': 'ARI', 'Atlanta': 'ATL', 'Baltimore': 'BAL', 'Buffalo': 'BUF', 'Carolina': 'CAR', 'Chicago': 'CHI', 'Cincinnati': 'CIN', 'Cleveland': 'CLE',
        'Dallas': 'DAL', 'Denver': 'DEN', 'Detroit': 'DET', 'Green Bay': 'GB', 'Houston': 'HOU', 'Indianapolis': 'IND', 'Jacksonville': 'JAX', 'Kansas City': 'KC',
        'Las Vegas': 'LV', 'LA Chargers': 'LAC', 'Los Angeles Chargers': 'LAC', 'LA Rams': 'LAR', 'Los Angeles Rams': 'LAR', 'Miami': 'MIA', 'Minnesota': 'MIN',
        'New England': 'NE', 'New Orleans': 'NO', 'NY Giants': 'NYG', 'New York Giants': 'NYG', 'NY Jets': 'NYJ', 'New York Jets': 'NYJ', 'Philadelphia': 'PHI',
        'Pittsburgh': 'PIT', 'San Francisco': 'SF', 'Seattle': 'SEA', 'Tampa Bay': 'TB', 'Tennessee': 'TEN', 'Washington': 'WSH'}
TEAMS = sorted(set(NICK.values()))
code = lambda t: next((NICK[n] for n in NICK if str(t or '').endswith(n)), None)


def fetch(url, f, fresh=False):
    os.makedirs(CACHE, exist_ok=True); p = os.path.join(CACHE, f)
    if fresh or not os.path.exists(p): subprocess.run(['curl', '-sSLf', '-m', '120', '-A', UA, '-o', p, url], check=True)
    return p


def history(fresh=False):
    """every contract on file, a player at a time in the order he signed them"""
    import pandas as pd
    d = pd.read_parquet(fetch(NV, 'contracts.parquet', fresh), columns=['player', 'position', 'otc_id', 'contract_history'])
    seen, H = set(), []
    for r in d.itertuples():
        if r.otc_id in seen or r.contract_history is None: continue
        seen.add(r.otc_id)
        L = [dict(t=code(h['team']), type=h['contract_type'], y=int(h['year_signed']), n=int(h['yrs'] or 0), apy=float(h['apy'] or 0))
             for h in r.contract_history if h['year_signed'] == h['year_signed'] and h['year_signed']]
        if L: H.append((r.player, r.position, L))
    return H


def awarded(y, fresh=False):
    """{(team, round): picks} the league awarded for draft y, each under the team it was awarded to (Wikipedia)"""
    s = open(fetch(f'https://en.wikipedia.org/w/index.php?title={y}_NFL_draft&action=raw', f'wiki_{y}.txt', fresh), encoding='utf-8').read()
    out = collections.Counter()
    for line in s.split('\n'):
        if 'NFLDraft-row' not in line or 'compensatory=yes' not in line.replace(' ', ''): continue
        rd = int(re.search(r'\|\s*round\s*=\s*(\d)', line)[1]); team = code(re.search(r'\|\s*team\s*=\s*([^|}]+)', line)[1].strip())
        m = re.search(r"'''No\. \d+:\s*([^→']+?)\s*→", line) or re.search(r'note\s*=.*?\bfrom ([A-Z][A-Za-z. ]+?)(?: via|\{|;|\||\}|$)', line)
        out[(CITY.get(m[1].strip(), team) if m else team, rd)] += 1
    return out


CUTS = ((.05, 3), (.10, 4), (.15, 5), (.25, 6), (.35, 7))   # the CBA's shares of the league by value: round 3 to round 7, nothing past


def free_agents(H, y):
    """unrestricted free agents of draft y's cycle (signed the spring before): [(value, player, from, to)], and every
    value under contract that season, highest first"""
    S = y - 1; mv, base = [], []
    for name, pos, L in H:
        L = [c for c in L if c['type'] != 'Practice' and c['t']]
        live = [c for c in L if c['y'] <= S < c['y'] + max(1, c['n'])]
        if live: base.append(max(live, key=lambda c: c['y'])['apy'])
        for i, c in enumerate(L):
            if c['y'] != S or c['type'] != 'UFA' or not i: continue
            p = L[i - 1]
            if p['y'] == S and p['type'] == 'UFA' and p['apy'] == c['apy']: continue      # the same deal, traded later
            if p['t'] != c['t']: mv.append((c['apy'], name, p['t'], c['t']))
    return sorted(mv, reverse=True), sorted(base, reverse=True)


def grid():
    return [dict(n=n) for n in range(1500, 2301, 100)]       # the size of the league the shares are read on


def project(H, y, g, detail=False):
    mv, base = free_agents(H, y)
    rnd = lambda v: next((r for c, r in CUTS if sum(b > v for b in base) < c * g['n']), None)
    Q = [(v, p, a, b, rnd(v)) for v, p, a, b in mv]; Q = [x for x in Q if x[4]]
    picks = []
    for t in TEAMS:
        lost = [x for x in Q if x[2] == t]
        for w in [x for x in Q if x[3] == t]:                # highest gain first
            if not lost: break
            same = [x for x in lost if x[4] == w[4]]; low = [x for x in lost if x[4] > w[4]]; up = [x for x in lost if x[4] < w[4]]
            lost.remove(same[0] if same else low[0] if low else up[-1])
        picks += [(x[0], t, x[4], x[1], x[3]) for x in lost[:4]]
    picks = sorted(picks, reverse=True)[:32]
    if detail: return picks
    return collections.Counter((t, r) for _, t, r, _, _ in picks)


SIZE = dict(n=1900)
LISTED = 28                                                  # the league awards 32 to 37: fewer on the page is a table half filled in


def build(y):
    try: real = awarded(y, True)
    except Exception as e: print(f'no draft page for {y}: {e}'); real = {}
    if sum(real.values()) >= LISTED:
        return 'awarded', [dict(round=r, team=t) for (t, r), c in sorted(real.items(), key=lambda x: x[0][1]) for _ in range(c)]
    P = project(history(True), y, SIZE, True)
    return 'projected', [dict(round=r, team=t, player=p, to=b, apy=round(v, 2)) for v, t, r, p, b in sorted(P, key=lambda x: (x[2], -x[0]))]


def check(P):
    n = collections.Counter(x['team'] for x in P)
    if not 20 <= len(P) <= 40 or max(n.values()) > (6 if 'player' not in P[0] else 4) or any(x['team'] not in TEAMS or not 3 <= x['round'] <= 7 for x in P):
        raise SystemExit(f'implausible list ({len(P)} picks): kept the file on disk')


def main():
    y = next((int(a) for a in sys.argv[1:] if len(a) == 4 and a.isdigit()), None)
    if not y: sys.path.insert(0, os.path.join(ROOT, 'scripts')); import season; y = int(season.value('cfb', 'draft'))
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    if '--stale' in sys.argv and old.get('draft') == y:
        age = (datetime.date.today() - datetime.date.fromisoformat(old['asof'])).days
        if age < int(sys.argv[sys.argv.index('--stale') + 1]): print(f'{age} days old: kept'); return
    src, P = build(y); check(P)
    json.dump(dict(asof=datetime.date.today().isoformat(), draft=y, source=src, picks=P), open(OUT, 'w'), indent=1)
    print(f'{y}: {len(P)} {src}, by round', dict(sorted(collections.Counter(x['round'] for x in P).items())))


def _test():
    """a small league read off the rule by hand"""
    base = [('x%d' % i, 'WR', [dict(t='SF', type='SFA', y=2025, n=1, apy=100 - i)]) for i in range(100)]
    ufa = lambda n, a, b, v: (n, 'WR', [dict(t=a, type='Drafted', y=2021, n=4, apy=1), dict(t=b, type='UFA', y=2025, n=3, apy=v)])
    H = base + [ufa('lost3', 'GB', 'DAL', 99.5), ufa('lost5', 'GB', 'NYJ', 88.5), ufa('gain4', 'KC', 'GB', 93.5), ufa('low', 'KC', 'NYG', 10)]
    got = {(t, r, p) for _, t, r, p, _ in project(H, 2026, dict(n=100), True)}
    assert got == {('GB', 3, 'lost3'), ('KC', 4, 'gain4')}, got          # the round 4 gain cancels the round 5 loss; 'low' is under the line
    if os.path.exists(OUT): check(json.load(open(OUT))['picks'])
    print('nfl_comp_picks: ok')


if __name__ == '__main__': _test() if '--test' in sys.argv else main()
