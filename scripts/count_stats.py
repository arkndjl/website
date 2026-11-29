#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Every count the site keeps itself, sampled into one file for Process > ARKLOG > traffic: data/count_stats.json.

    python3 scripts/count_stats.py          # read the Worker's counts and add a sample where a count moved
    python3 scripts/count_stats.py --test

Sources (worker/site.js; the Worker holds the live counts, this file only samples them, site-stats.yml every 6 hours):
  articles   /api/posts  {slug: {v, f}}   one view a visitor an article a day
  songs      /api/plays  {slug: n}        ST. CLAIRE music plays, one a visitor a song per 10 minutes
  videos     /api/views  video:<id>       a play started in a site video player, one a visitor a video a day
  catalogue  /api/views  catalogue, catalogue:<piece id>   page views and pieces opened to their store
  youtube    data/*_socials.json yt       YouTube's own view counts of the channels' videos (the social pulls)

items.<kind>.<key> = {"t": title, "n": count, "h": [[ms, n], ...]} (change-only); total.<kind> = [[ms, sum], ...];
days.<kind> = [[YYYY-MM-DD, n], ...], the rise in the sum a UTC day, each rise between two samples spread over the time
between them (the first and last days are part days). The catalogue page count is total.catalogue_page.
"""
import datetime as dt
import json
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'data/count_stats.json'
BASE = 'https://arkndjl.net'
SOCIALS = {'laursen_socials.json': 'LAURSEN_111', 'arkndjl_socials.json': 'ARKNDJL', 'ytst_socials.json': 'YTST'}


def get(path):
    req = urllib.request.Request(BASE + path, headers={'User-Agent': 'arkndjl-site-stats', 'Accept': 'application/json'})
    try:
        return json.load(urllib.request.urlopen(req, timeout=20))
    except Exception as e:   # one source down is not a failed run: that kind keeps its last sample
        print(f'count_stats: {path} unreadable ({e})')
        return None


def post_titles():
    out = {}
    for f in (ROOT / 'content/posts').glob('*.md'):
        s = f.read_text(errors='ignore')
        slug = f.stem.lower()
        m = re.search(r'^slug\s*[=:]\s*["\']?([^"\'\n]+)', s, re.M)
        if m:
            slug = m.group(1).strip().lower()
        t = re.search(r'^title\s*[=:]\s*["\'](.+?)["\']\s*$', s, re.M)
        out[slug] = t.group(1) if t else f.stem
    return out


def song_titles():
    s = (ROOT / 'content/arkndjl-music.md').read_text(errors='ignore')
    out = {}
    for src, t in re.findall(r'src\s*=\s*"/audio/([^"]+)\.mp3"\s*\ntitle\s*=\s*"([^"]+)"', s):
        out[src] = t
    return out


def socials():
    """{video id: (title, [[ms, views], ...], meta)} from the social pulls; Shorts are kept (YouTube counts them too)."""
    out = {}
    for f, ch in SOCIALS.items():
        p = ROOT / 'data' / f
        if not p.exists():
            continue
        yt = (json.loads(p.read_text()).get('yt') or {})
        for vid, r in yt.items():
            if isinstance(r, dict) and r.get('v'):
                out[vid] = (r.get('title') or vid, r['v'], {'c': ch, 'p': r.get('pub'), 's': 1 if r.get('short') else 0})
    return out


def piece_names():
    p = ROOT / 'data/arkcatalog.json'
    if not p.exists():
        return {}
    d = json.loads(p.read_text())
    return {str(i.get('id')): i.get('name') or str(i.get('id')) for i in (d.get('items') or []) if isinstance(i, dict)}


def add(items, key, n, now, title):
    r = items.setdefault(key, {'n': 0, 'h': []})
    if title:
        r['t'] = title
    r.setdefault('t', key)
    if not r['h'] or r['h'][-1][1] != n:
        r['h'].append([now, n])
    r['n'] = n


def push_total(d, kind, now, n):
    h = d.setdefault('total', {}).setdefault(kind, [])
    if not h or h[-1][1] != n:
        h.append([now, n])


def day(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.UTC).strftime('%Y-%m-%d')


def daily(h):
    """[[ms, sum], ...] -> [[day, rise], ...]: each rise between two samples is spread over the time between them, so a gap in
    the samples (a pull that missed a day) shares its views across the days it covers instead of landing on one."""
    if len(h) < 2:
        return []
    tot = {}
    for (t0, n0), (t1, n1) in zip(h, h[1:]):
        rise = max(0, n1 - n0)
        if not rise or t1 <= t0:
            continue
        t = t0
        while t < t1:
            k = day(t)
            end = min(t1, int(dt.datetime.fromisoformat(k).replace(tzinfo=dt.UTC).timestamp() * 1000) + 86400000)
            tot[k] = tot.get(k, 0) + rise * (end - t) / (t1 - t0)
            t = end
    d0, d1 = dt.date.fromisoformat(day(h[0][0])), dt.date.fromisoformat(day(h[-1][0]))
    out, x = [], d0
    while x <= d1:
        out.append([x.isoformat(), round(tot.get(x.isoformat(), 0))])
        x += dt.timedelta(days=1)
    return out


def yt_daily(vids):
    """YouTube views a day over every video: each video's rise between its last samples of consecutive days."""
    tot = {}
    for _, h, _m in vids.values():
        for k, n in daily(sorted([int(a), int(b)] for a, b in h)):
            tot[k] = tot.get(k, 0) + n
    return [[k, n] for k, n in sorted(tot.items())]


def merge(d, now, posts=None, plays=None, views=None, vids=None, names=None):
    names = names or {}
    it = d.setdefault('items', {})
    if posts is not None:
        a = it.setdefault('articles', {})
        for slug, c in posts.items():
            add(a, slug, int((c or {}).get('v') or 0), now, names.get('articles', {}).get(slug.lower()))
        push_total(d, 'articles', now, sum(r['n'] for r in a.values()))
    if plays is not None:
        s = it.setdefault('songs', {})
        for slug, n in plays.items():
            add(s, slug, int(n or 0), now, names.get('songs', {}).get(slug))
        push_total(d, 'songs', now, sum(r['n'] for r in s.values()))
    if views is not None:
        v, c = it.setdefault('videos', {}), it.setdefault('catalogue', {})
        page = 0
        for key, x in views.items():
            n = int((x or {}).get('v') or 0) if isinstance(x, dict) else int(x or 0)
            pg, _, item = key.partition(':')
            if pg == 'video' and item:
                add(v, item, n, now, (names.get('videos', {}).get(item) or (None,))[0])
            elif pg == 'catalogue' and item:
                add(c, item, n, now, names.get('catalogue', {}).get(item))
            elif pg == 'catalogue':
                page = n
        push_total(d, 'videos', now, sum(r['n'] for r in v.values()))
        push_total(d, 'catalogue', now, sum(r['n'] for r in c.values()))
        push_total(d, 'catalogue_page', now, page)
    days = {k: daily(h) for k, h in d.get('total', {}).items()}
    if vids:
        days['youtube'] = yt_daily(vids)
        d['youtube'] = {vid: {'t': t, 'n': int(h[-1][1]), **m} for vid, (t, h, m) in vids.items()}
    d['days'] = days
    return d


def test():
    ms = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=dt.UTC).timestamp() * 1000)
    d = merge({}, ms('2026-11-29T06:00'), posts={'a': {'v': 3}}, plays={'x': 2}, views={'catalogue': {'v': 9}, 'catalogue:p1': {'v': 1}, 'video:abc': {'v': 4}},
              names={'articles': {'a': 'A'}, 'videos': {'abc': ('Vid', [], {})}})
    d = merge(d, ms('2026-11-29T12:00'), posts={'a': {'v': 3}}, plays={'x': 2}, views={})
    assert d['items']['articles']['a']['h'] == [[ms('2026-11-29T06:00'), 3]] and d['items']['articles']['a']['t'] == 'A', d
    assert d['items']['videos']['abc']['t'] == 'Vid' and d['total']['catalogue_page'][0][1] == 9
    d = merge(d, ms('2026-11-30T12:00'), posts={'a': {'v': 8}, 'b': {'v': 1}}, plays={'x': 5}, views={'video:abc': {'v': 4}})
    d = merge(d, ms('2026-12-02T01:00'), posts={'a': {'v': 10}, 'b': {'v': 1}})
    assert d['days']['articles'] == [['2026-11-29', 4], ['2026-11-30', 3], ['2026-12-01', 1], ['2026-12-02', 0]], d['days']['articles']
    assert d['days']['songs'] == [['2026-11-29', 2], ['2026-11-30', 1]], d['days']['songs']
    y = yt_daily({'v1': ('t', [[ms('2026-11-01T00:00'), 10], [ms('2026-11-03T00:00'), 20]], {})})
    assert y == [['2026-11-01', 5], ['2026-11-02', 5], ['2026-11-03', 0]], y
    assert post_titles() and song_titles(), 'no posts or songs found'
    print('count_stats: ok')


def seed():
    """The first run starts the article history from data/post_stats.json (sampled since Nov 28 2026)."""
    p = ROOT / 'data/post_stats.json'
    d = {}
    if not p.exists():
        return d
    ps = json.loads(p.read_text()).get('posts') or {}
    a = d.setdefault('items', {}).setdefault('articles', {})
    for slug, r in ps.items():
        a[slug] = {'t': r.get('t') or slug, 'n': int(r.get('v') or 0), 'h': []}
        for ms, v, _ in r.get('h') or []:
            if not a[slug]['h'] or a[slug]['h'][-1][1] != v:
                a[slug]['h'].append([ms, v])
    cur = {k: 0 for k in a}
    for ms, slug, v in sorted((ms, slug, v) for slug, r in a.items() for ms, v in r['h']):
        cur[slug] = v
        push_total(d, 'articles', ms, sum(cur.values()))
    return d


def main():
    if '--test' in sys.argv:
        return test()
    d = json.loads(OUT.read_text()) if OUT.exists() else seed()
    now = int(dt.datetime.now(dt.UTC).timestamp() * 1000)
    vids = socials()
    names = {'articles': post_titles(), 'songs': song_titles(), 'videos': vids, 'catalogue': piece_names()}
    merge(d, now, posts=get('/api/posts'), plays=get('/api/plays'), views=get('/api/views'), vids=vids, names=names)
    d['asof'] = dt.datetime.now(dt.UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
    OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':'), sort_keys=True, allow_nan=False) + '\n')
    print('count_stats: ' + ', '.join(f'{k} {h[-1][1]:,}' for k, h in sorted(d.get('total', {}).items()) if h))


if __name__ == '__main__':
    main()
