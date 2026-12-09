# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NFL: what the page priced before each kickoff (the last commit of data/nfl_games.json before it, read through the
GitHub API with gh) beside the same games' inputs as the fit builds them (the file's `past` rows), input by input.

    python3 scripts/research/game_drift_dec09/served.py [--since 2026-09-01] [--from-week 10]
"""
import bisect
import json
import os
import subprocess
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
REPO = 'arkndjl/website'
CACHE = os.path.join(ROOT, 'scripts', '.cache', 'drift_served')


def arg(k, d):
    return sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d


def main():
    since, wk0 = arg('--since', '2026-09-01'), int(arg('--from-week', '10'))
    os.makedirs(CACHE, exist_ok=True)
    cm = subprocess.run(['gh', 'api', '--paginate', f'repos/{REPO}/commits?path=data/nfl_games.json&since={since}T00:00:00Z&per_page=100',
                         '--jq', '.[]|.sha+" "+.commit.author.date'], capture_output=True, text=True, check=True).stdout.split('\n')
    C = sorted((x.split()[1], x.split()[0]) for x in cm if x.strip())
    ts = [c[0] for c in C]
    d = json.load(open(os.path.join(ROOT, 'data', 'nfl_games.json')))
    b = d['coef']
    past = {g['id']: g for g in d['past'] if g['week'] >= wk0 and 'final' in g}
    served = {}
    for gid, g in past.items():
        i = bisect.bisect_left(ts, g['kick']) - 1
        if i < 0:
            continue
        fn = os.path.join(CACHE, C[i][1] + '.json')
        if not os.path.exists(fn):
            raw = subprocess.run(['gh', 'api', f'repos/{REPO}/contents/data/nfl_games.json?ref={C[i][1]}', '-H',
                                  'Accept: application/vnd.github.raw'], capture_output=True, text=True).stdout
            open(fn, 'w').write(raw)
        try:
            s = {x['id']: x for x in json.load(open(fn)).get('games', [])}
        except ValueError:
            continue
        if gid in s:
            served[gid] = s[gid]
    ids = sorted(served)
    out = {'games': len(ids), 'fromWeek': wk0, 'inputs': {}}
    for f in b:
        if not b[f] or f == 'home':
            continue
        A = np.array([served[i]['parts'].get(f, 0.0) / b[f] for i in ids]); H = np.array([past[i]['parts'].get(f, 0.0) / b[f] for i in ids])
        out['inputs'][f] = {'served': [round(float(A.mean()), 3), round(float(A.std()), 3)], 'built': [round(float(H.mean()), 3), round(float(H.std()), 3)],
                            'r': round(float(np.corrcoef(A, H)[0, 1]), 3) if A.std() and H.std() else None}
    y = np.array([past[i]['final']['home'] - past[i]['final']['away'] for i in ids])
    out['mae'] = {'served': round(float(np.abs(y - [served[i]['margin'] for i in ids]).mean()), 3),
                  'built': round(float(np.abs(y - [past[i]['margin'] for i in ids]).mean()), 3),
                  'line': round(float(np.abs(y - [past[i]['line'] for i in ids]).mean()), 3)}
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
