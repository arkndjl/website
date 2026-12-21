"""ESPN's NFL draft prospect file for drafts 2020-26: overall rank (pre-draft) and the pick, cached in
scripts/.cache/draft_sources/espn_<D>.json. Only pre-draft attributes are kept (overall, rank, grade)."""
import json, os, sys, urllib.request, concurrent.futures as cf
C = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '.cache', 'draft_sources')
NFL = 'https://sports.core.api.espn.com/v2/sports/football/leagues/nfl/seasons'
def get(u):
    for _ in range(3):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u.replace('http:', 'https:'), headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
        except Exception: pass
for D in map(int, sys.argv[1:] or range(2020, 2027)):
    f = os.path.join(C, f'espn_{D}.json')
    if os.path.exists(f): continue
    picks = {}
    for rd in (get(f'{NFL}/{D}/draft/rounds?limit=20') or {}).get('items', []):
        for k in rd.get('picks', []):
            if k.get('athlete'): picks[k['athlete']['$ref'].split('/athletes/')[1].split('?')[0]] = k['overall']
    refs, p = [], 1
    while True:
        d = get(f'{NFL}/{D}/draft/athletes?limit=100&page={p}')
        if not d: break
        refs += [x['$ref'] for x in d['items']]
        if p >= d.get('pageCount', 1): break
        p += 1
    def one(r):
        a = get(r)
        if not a: return None
        at = {x['name']: x.get('value') for x in a.get('attributes', []) if x.get('name') in ('overall', 'rank', 'grade')}
        return dict(id=a['id'], n=a.get('displayName'), pos=(a.get('position') or {}).get('abbreviation'), at=at, pick=picks.get(str(a['id'])))
    with cf.ThreadPoolExecutor(8) as ex: rows = [r for r in ex.map(one, refs) if r]
    json.dump(rows, open(f, 'w')); print(D, len(refs), len(rows), sum(1 for r in rows if r['pick']), sum(1 for r in rows if r['at'].get('overall')))
