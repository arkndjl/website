"""The CHL season half of scripts/hockey_fv_drivers.py --pull (HockeyTech top scorers, seasons ending 2007-2020), without
the 2,500 NHL landing pages: all that scripts/hockey_provisional.py --fit reads besides the frozen rows."""
import json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..', '..')))
import hockey_fv_drivers as V
os.makedirs(V.CHLD, exist_ok=True)
jobs = []
for c, k in V.HTKEY.items():
    for s in (V._get(V.HT % (k, c) + '&view=seasons') or {}).get('SiteKit', {}).get('Seasons') or []:
        m = re.match(r'(\d{4}) ?- ?(\d{2,4}) \|? ?Regular Season$', s['season_name'].strip())
        if m and 2006 <= int(m.group(1)) <= 2019:
            jobs.append((c, k, s['season_id'], int(m.group(1)) + 1))
def season(j):
    c, k, sid, yr = j
    fn = os.path.join(V.CHLD, f'{c}_{yr}.json')
    if not os.path.exists(fn):
        d = V._get(V.HT % (k, c) + f'&view=statviewtype&type=topscorers&season_id={sid}&first=0&limit=3000&stat=all&order_direction=')
        if d:
            json.dump(d['SiteKit'].get('Statviewtype'), open(fn, 'w'))
with ThreadPoolExecutor(4) as ex:
    list(ex.map(season, jobs))
print(len(jobs), 'jobs;', sorted(os.listdir(V.CHLD)))
