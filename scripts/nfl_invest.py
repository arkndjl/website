# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""What each NFL team spent at a position in its last offseason, for the mock drafts (INVEST_LN in cfb_teams.mjs).

    python3 scripts/nfl_invest.py [draft year] [--stale DAYS]    -> data/nfl_invest.json   (pandas + pyarrow; nfl.yml)
    python3 scripts/nfl_invest.py --test

A team and position: the pay of every free agent signed from another club the offseason before the draft over the position's top
pay, plus the draft value (1 - .13 ln pick, .15 at least) of every pick of rounds 1-3 spent there in the draft before, per starting
spot, 1.5 at most. The same number as `inv` in scripts/research/need_invest_dec21/test.py, which failed as a term past the need
score (t -.17); it is in the mocks as Noah's call (Dec 21 2026), at its fitted size.

`deals` = every player whose newest deal came after his first one (name|team: yearly pay in dollars, year signed, 1 = a new club).
The needs read it (fetchNflNeeds): a man on a second deal is no longer worth his draft slot, and what a former club still pays
him is no part of what this one does (Dec 26 2026; the draft-slot half held out t 2.96, scripts/research/ext_needs_dec26).
"""
import collections, csv, datetime, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import names
from nfl_comp_picks import NICK, NV, ROOT, TEAMS, fetch
OUT = os.path.join(ROOT, 'data', 'nfl_invest.json')
DP = 'https://github.com/nflverse/nflverse-data/releases/download/draft_picks/draft_picks.csv'
ROOM = {'QB': 'QB', 'RB': 'RB', 'FB': 'RB', 'WR': 'WR', 'TE': 'TE', 'LT': 'OT', 'RT': 'OT', 'LG': 'G', 'RG': 'G', 'C': 'C', 'ED': 'EDGE', 'IDL': 'DL', 'LB': 'LB', 'CB': 'CB', 'S': 'S'}
DRAFT = {'QB': 'QB', 'RB': 'RB', 'FB': 'RB', 'WR': 'WR', 'TE': 'TE', 'T': 'OT', 'OT': 'OT', 'G': 'G', 'OG': 'G', 'OL': 'G', 'C': 'C', 'DE': 'EDGE', 'OLB': 'EDGE', 'EDGE': 'EDGE',
         'DT': 'DL', 'NT': 'DL', 'DL': 'DL', 'LB': 'LB', 'ILB': 'LB', 'CB': 'CB', 'DB': 'CB', 'S': 'S', 'SAF': 'S', 'FS': 'S'}
# NFL_STARTERS, NFL_TOP_PAY (2026 dollars) in cfb_teams.mjs
STARTERS = {'QB': 1, 'RB': 1, 'WR': 3, 'TE': 1, 'OT': 2, 'G': 2, 'C': 1, 'EDGE': 2, 'DL': 2, 'LB': 2, 'CB': 3, 'S': 2}
TOP_PAY = {'QB': 55e6, 'RB': 14e6, 'WR': 33e6, 'TE': 18e6, 'OT': 25e6, 'G': 20e6, 'C': 18e6, 'EDGE': 32e6, 'DL': 30e6, 'LB': 20e6, 'CB': 25e6, 'S': 20e6}
CAP, MAX = 301.2e6, 1.5
PFR = {'GNB': 'GB', 'KAN': 'KC', 'LVR': 'LV', 'NOR': 'NO', 'NWE': 'NE', 'SFO': 'SF', 'TAM': 'TB', 'LA': 'LAR', 'WAS': 'WSH', 'OAK': 'LV', 'SDG': 'LAC', 'SD': 'LAC', 'STL': 'LAR'}


def signings(rows, y):
    """[(team, room, player, share of the top pay)]: deals signed in year y with a club other than the one before"""
    by = collections.defaultdict(list)
    for r in rows: by[r['id']].append(r)
    out = []
    for L in by.values():
        L.sort(key=lambda r: (r['y'], -r['pct'])); prev = [r for r in L if r['y'] < y]; seen = set()
        if not prev: continue
        last = max(prev, key=lambda r: r['y'])['team']
        for r in L:
            if r['y'] != y or r['team'] in seen: continue
            seen.add(r['team'])
            if r['team'] in NICK and last != r['team'] and ROOM.get(r['pos']): out.append((NICK[r['team']], ROOM[r['pos']], r['name'], min(1.0, r['pct'] * CAP / TOP_PAY[ROOM[r['pos']]])))
    return out


def build(S, picks):
    T = collections.defaultdict(lambda: collections.defaultdict(float)); why = collections.defaultdict(lambda: collections.defaultdict(list))
    for t, g, nm, s in S:
        T[t][g] += s / STARTERS[g]
        if s >= .2: why[t][g].append((s, nm))
    for t, g, nm, pk in picks:
        s = max(.15, 1 - .13 * math.log(pk)); T[t][g] += s / STARTERS[g]; why[t][g].append((s, f'{nm} (#{pk})'))
    return {t: {g: dict(v=round(min(MAX, v), 3), who=[n for _, n in sorted(why[t][g], reverse=True)[:3]]) for g, v in sorted(T[t].items(), key=lambda x: -x[1]) if v >= .01} for t in sorted(T)}


def deals(rows, y):
    """{name key|team: [pay, year, 1 when it was a new club]}: only men inside four years of their first deal, or on a deal of the last
    two offseasons with a new club. A man traded on his deal is listed as "MIN/LV", the club that has him first"""
    by = collections.defaultdict(list); out = {}; club = lambda t: NICK.get(t) or (PFR.get(t.split('/')[0], t.split('/')[0]) if '/' in t else None)
    for r in rows:
        if r['y'] <= y: by[r['id']].append(dict(r, team=club(r['team'])))
    for L in by.values():
        first, last = min(x['y'] for x in L), max(x['y'] for x in L)
        if last <= first or last < y - 3: continue
        before = max((x for x in L if x['y'] < last), key=lambda x: x['y'])['team']
        for r in sorted((x for x in L if x['y'] == last and x['team']), key=lambda x: x['apy']):
            new = int(r['team'] != before and last >= y - 1)
            if first >= y - 3 or new: out[f"{names.key(r['name']).replace(' ', '')}|{r['team']}"] = [round(r['apy'] * 1e6), last, new]
    return dict(sorted(out.items()))


def load(y, fresh=True):
    import pandas as pd
    d = pd.read_parquet(fetch(NV, 'contracts.parquet', fresh), columns=['player', 'position', 'team', 'year_signed', 'apy_cap_pct', 'apy', 'gsis_id', 'otc_id'])
    d = d[d.year_signed.notna() & (d.year_signed > 0)]
    rows = [dict(id=r.gsis_id if isinstance(r.gsis_id, str) else f'o{r.otc_id}', name=r.player, pos=r.position, team=str(r.team), y=int(r.year_signed), pct=r.apy_cap_pct if r.apy_cap_pct == r.apy_cap_pct else 0.0, apy=r.apy if r.apy == r.apy else 0.0) for r in d.itertuples()]
    P = [(PFR.get(r['team'], r['team']), DRAFT[r['position']], r['pfr_player_name'], int(r['pick'])) for r in csv.DictReader(open(fetch(DP, 'draft_picks.csv', fresh), encoding='utf-8'))
         if int(r['season']) == y and int(r['round']) <= 3 and r['position'] in DRAFT]
    return signings(rows, y), P, deals(rows, y)


def check(T):
    n = sum(len(v) for v in T.values()); m = sorted(x['v'] for v in T.values() for x in v.values())
    if set(T) - set(TEAMS) or len(T) < 30 or n < 120 or not .02 <= m[len(m) // 2] <= .6: raise SystemExit(f'implausible table ({len(T)} teams, {n} rooms): kept the file on disk')


def main():
    y = next((int(a) for a in sys.argv[1:] if len(a) == 4 and a.isdigit()), None)
    if not y: import season; y = int(season.value('cfb', 'draft'))
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    if '--stale' in sys.argv and old.get('draft') == y:
        age = (datetime.date.today() - datetime.date.fromisoformat(old['asof'])).days
        if age < int(sys.argv[sys.argv.index('--stale') + 1]): print(f'{age} days old: kept'); return
    S, P, D = load(y - 1, '--cached' not in sys.argv); T = build(S, P); check(T)
    json.dump(dict(asof=datetime.date.today().isoformat(), draft=y, teams=T, deals=D), open(OUT, 'w'), indent=None, separators=(',', ':'))
    print(f'{y}: {len(T)} teams, {sum(len(v) for v in T.values())} rooms')


def _test():
    c = lambda i, t, yy, p, pos='CB': dict(id=i, name=i, pos=pos, team=t, y=yy, pct=p, apy=1.5)
    S = signings([c('new', 'Saints', 2022, .01), c('new', 'Titans', 2026, .05), c('stay', 'Titans', 2022, .01), c('stay', 'Titans', 2026, .05), c('rookie', 'Titans', 2026, .05)], 2026)
    assert [(t, g, n) for t, g, n, _ in S] == [('TEN', 'CB', 'new')], S               # a re-signing and a rookie deal are no signing
    T = build(S, [('TEN', 'CB', 'pick', 1)]); assert abs(T['TEN']['CB']['v'] - (.05 * CAP / 25e6 + 1) / 3) < .001, T
    D = deals([c('old', 'Saints', 2024, .01), c('old', 'TEN/LV', 2026, .05), c('one', 'Titans', 2026, .05)], 2026)
    assert list(D) == ['old|TEN'] and D['old|TEN']== [1500000, 2026, 1], D      # a first deal is no second one
    if os.path.exists(OUT): check(json.load(open(OUT))['teams'])
    print('nfl_invest: ok')


if __name__ == '__main__': _test() if '--test' in sys.argv else main()
