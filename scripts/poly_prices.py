#!/usr/bin/env python3
# Copyright (c) 2025-2027 Noah Dengler. All rights reserved. See LICENSE.
"""The one reader of Polymarket's price history (data-api.polymarket.com/v2/prices-history). Polymarket retired the
clob.polymarket.com/prices-history address around New Year 2027: it answers 410 with an error body, which a reader of
.get('history') took for a market that never traded. Readers: polymarket_global.py (a tennis pick's closing price),
poly_signal.py, poly_hist.py.

    python3 scripts/poly_prices.py --test

at(tok, t, back)            the price at t: the newest point known by t, None when there is none in the `back` seconds before
series(tok, lo, hi, bucket) [(unix, price)] from lo to hi, walked in 14-day pages (the address takes 15 at most)

Both raise RuntimeError when the address answers with an error, so a dead address never reads as an empty market. A
point is the FIRST price of its window, stamped at the window's start (checked against the minute series; the same
numbers the old address gave on 282 days of one market). resolution_seconds 0 is a single quote: the newest one on a live
market, but on a finished market it can be the settled 0 or 1 under a date before the event, so a single quote at the edge is
dropped. Only 3-hour and 12-hour points are kept for good: a finer grid on an older market comes back empty with no error."""
import json
import subprocess
import sys

API = 'https://data-api.polymarket.com/v2/prices-history'
UA = 'Mozilla/5.0 (compatible; arkboard/1.0)'
PAGE = 14 * 86400


def fetch(url):
    r = subprocess.run(['curl', '-sS', '--compressed', '-m', '40', '--retry', '3', '-A', UA, url], capture_output=True, text=True, timeout=180)
    try:
        d = json.loads(r.stdout)
    except ValueError:
        d = None
    return rows(d, url)


def rows(d, url=''):
    """[(unix, window seconds, price)] of an answer, oldest first; an answer with no data list is an error"""
    if not isinstance(d, dict) or not isinstance(d.get('data'), list):
        raise RuntimeError(f'polymarket prices: {str(d)[:160]} {url[:90]}')
    pts = [(int(x['timestamp']), int(x.get('resolution_seconds') or 0), float(x['price'])) for x in d['data']]
    return sorted(x for x in pts if x[1] or .005 < x[2] < .995)


def last(pts, t, back):
    """the newest point whose window had closed by t, no older than `back` seconds"""
    pts = [x for x in pts if x[0] + x[1] <= t and x[0] >= t - back]
    return pts[-1][2] if pts else None


def at(tok, t, back=86400, get=fetch):
    return last(get(f'{API}?token_id={tok}&asOf={int(t)}'), t, back)


def series(tok, lo, hi, bucket=10800, get=fetch):
    out = {}
    while lo < hi:
        end = min(lo + PAGE, hi)
        for s, _, p in get(f'{API}?token_id={tok}&start={int(lo)}&end={int(end)}&bucketSeconds={bucket}'):
            out[s] = p
        lo = end
    return sorted(out.items())


def test():
    d = {'data': [{'timestamp': 1000, 'price': .4, 'resolution_seconds': 600}, {'timestamp': 1600, 'price': .45, 'resolution_seconds': 600},
                  {'timestamp': 2000, 'price': 1.0, 'resolution_seconds': 0}, {'timestamp': 2300, 'price': .5, 'resolution_seconds': 0}]}
    pts = rows(d)
    assert len(pts) == 3, pts                                        # the settled price is no quote
    assert last(pts, 2100, 86400) == .4 and last(pts, 2200, 86400) == .45 and last(pts, 2300, 60) == .5 and last(pts, 9000, 600) is None
    for bad in ({'error': 'CLOB price history has been retired'}, None, {'history': []}):
        try:
            rows(bad)
        except RuntimeError:
            continue
        raise AssertionError(f'{bad} read as an empty market')
    seen = []
    series('1', 0, 20 * 86400, get=lambda u: seen.append(u) or [])
    assert len(seen) == 2, seen
    print('poly_prices: self-test ok')


if __name__ == '__main__':
    if '--test' in sys.argv:
        test()
