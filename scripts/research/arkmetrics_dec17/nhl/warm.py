"""warm the NHL caches, seasons 2008 to 2026 only (the 2026-27 lockbox is never pulled here): MoneyPuck season
summaries, the schedule's games, and each mover's ice time by team from api-web's club-stats (one call a team-season,
games x ice time a game), kept in scripts/.cache/nhl/arkm_split.json. The stats API's game logs, which nhl_players
.team_split reads, take about 460 calls a season, so the research harness reads the club-stats split instead.
Two threads, cached files are skipped."""
import json, os, sys, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
import nhl_players as P, nhl_data as D

SPLIT = os.path.join(D.CACHE, 'arkm_split.json')
CODE = {'T.B': 'TBL', 'L.A': 'LAK', 'N.J': 'NJD', 'S.J': 'SJS'}
ALT = {'ARI': ['PHX', 'UTA'], 'WPG': ['ATL'], 'ATL': ['WPG'], 'UTA': ['ARI'], 'PHX': ['ARI']}


def split(S):
    """[{pid: {team: seconds}} skaters, same for goalies]"""
    sk, gk = defaultdict(dict), defaultdict(dict)
    for t in sorted({r['team'] for r in P.mp_file('teams', S)}):
        code = CODE.get(t, t)
        j = None
        for c in [code] + ALT.get(code, []):          # MoneyPuck keeps one code a franchise (ARI for Phoenix)
            j = D.get(f'{D.WEB}/club-stats/{c}/{S - 1}{S}/2', tries=2)
            if j:
                break
        if not j:
            raise RuntimeError(f'club-stats {code} {S}')
        for r in j.get('skaters') or []:
            sk[str(r['playerId'])][D.team(code)] = r['gamesPlayed'] * r['avgTimeOnIcePerGame']
        for r in j.get('goalies') or []:
            gk[str(r['playerId'])][D.team(code)] = r['timeOnIce']
        time.sleep(.3)
    return [sk, gk]


def one(S):
    for k in ('skaters', 'goalies', 'teams'):
        P.mp_file(k, S)
    D.games(S)
    print('ok', S, flush=True)
    return S, split(S) if S >= 2009 else None


if __name__ == '__main__':
    have = json.load(open(SPLIT)) if os.path.exists(SPLIT) else {}
    with ThreadPoolExecutor(2) as ex:
        for S, sp in ex.map(one, [S for S in range(2008, 2027)]):
            if sp and str(S) not in have:
                have[str(S)] = sp
                json.dump(have, open(SPLIT, 'w'))
            print('split', S, flush=True)
