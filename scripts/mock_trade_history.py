# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Trade-up shapes by round, 2015-25 (nflverse trades, read by nfl_trade_ups.py), for calibrating the mock's projected trades.

Per round of the pick moved up to: deals a year, the jump (the
trader-up's best pick sent minus the pick), the share of jumps of 10+ and 16+, the pieces sent this year, and the
share sending a later draft's pick (any, and a first). A round's own keys are the draft's three days; `pre` holds the
trade-ups made from January 1 to the draft (March and April, mostly for a quarterback at the top) and `all` both. Writes data/nfl_trade_shapes.json; the mock side is
scripts/mock_trade_calib.mjs.
"""
import csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nfl_trade_ups as T
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = os.path.join(ROOT, 'scripts', '.cache', 'draft')
Y0, Y1 = 2015, 2025
EVERY = T.ups(list(csv.DictReader(open(os.path.join(C, 'trades.csv')))), Y0, Y1)
ups = [u for u in EVERY if u['when'] == 'day']
pre = [u for u in EVERY if u['when'] == 'pre']
def shape(L, yrs):
    g = sorted(u['gap'] for u in L); k = len(L) or 1
    return dict(n=len(L), perYear=round(len(L) / yrs, 2), gapMedian=g[len(g) // 2] if g else None, gapP75=g[int(.75 * len(g))] if g else None,
                gap10=round(sum(x >= 10 for x in g) / k, 3), gap16=round(sum(x >= 16 for x in g) / k, 3),
                futAny=round(sum(bool(u['fut']) for u in L) / k, 3), futR1=round(sum(1 in u['fut'] for u in L) / k, 3),
                futR1perYear=round(sum(1 in u['fut'] for u in L) / yrs, 2), curMean=round(sum(u['cur'] for u in L) / k, 2))
YRS = Y1 - Y0 + 1
out = {f'R{r}': shape([u for u in ups if u['rd'] == r], YRS) for r in range(1, 8)}
# the deals made before the draft's three days (January 1 on): the same shape, the days out of each, and round by round with them in
for r in range(1, 8):
    L = [u for u in pre if u['rd'] == r]
    out[f'R{r}']['pre'] = {**shape(L, YRS), 'daysOut': sorted(u['out'] for u in L), 'vet': sum(u['vet'] for u in L),
                           'deals': [f"{u['s']} {u['up']} {u['a']} to {u['pick']}" for u in sorted(L, key=lambda u: (u['s'], u['pick']))]}
    out[f'R{r}']['all'] = shape([u for u in EVERY if u['rd'] == r], YRS)
out['_readme'] = __doc__.strip().split('\n\n')[0]
if __name__ == '__main__':
    for k, v in out.items(): print(k, v)
    json.dump(out, open(os.path.join(ROOT, 'data', 'nfl_trade_shapes.json'), 'w'), indent=1)
