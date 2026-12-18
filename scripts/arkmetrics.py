# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Process > Applying ARKMETRICS: which metric leads in which context, a sport at a time.

    python3 scripts/arkmetrics.py            # research/arkmetrics.json -> data/arkmetrics.json
    python3 scripts/arkmetrics.py --test     # the registry's own shape (build gate); a dead link or number is a warning

The registry (research/arkmetrics.json) holds one row a sport and context: the metric a board, a card, or a post leads
with there, its glossary term, what sits beside it, the test it was picked on and where that test's number lives
(src = file:dotted.key). Nothing on the page is typed: the number is read here from the fit or research file, the metric
links to its Process glossary window, and each board link is checked against the page's own tabs. `boards` lists every
tab with its context (D descriptive, P predictive), its default sort and its lead column.

A pick changes only through a held-out test (docs/rules/models-tests.md): edit the row, point src at the new number, rerun.
layouts/shortcodes/procapply.html draws data/arkmetrics.json; scripts/library_build.py puts the tabs on the Process page.
"""
import datetime
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REG = ROOT / 'research/arkmetrics.json'
OUT = ROOT / 'data/arkmetrics.json'
PAGES = {'1nt': ('content/1nt.md', '/1nt/'), 'laursen_111': ('content/laursen_111.md', '/laursen_111/')}
NEED = {'season_total', 'season_rate', 'next_season', 'team_strength'}        # every sport states these four
ALL_TAB = 'all sports'


def slug(s):
    """a tab's URL hash (the same rule as wintabs.html)"""
    return re.sub(r'^-|-$', '', re.sub(r'[^a-z0-9]+', '-', str(s or '').lower()))


def gid(term):
    """the #g- anchor of a glossary term (layouts/partials/glossid.html)"""
    return 'g-' + slug(term)


def dig(o, key):
    """a dotted key, where a key of the file may itself hold dots or spaces ("metrics.rARKPM (team-adjusted).predict")"""
    if key == '':
        return o
    if isinstance(o, dict):
        parts = key.split('.')
        for i in range(len(parts), 0, -1):
            k = '.'.join(parts[:i])
            if k in o:
                try:
                    return dig(o[k], '.'.join(parts[i:]))
                except (KeyError, IndexError, ValueError):
                    pass
        raise KeyError(key)
    if isinstance(o, list):
        k, _, rest = key.partition('.')
        return dig(o[int(k)], rest)
    raise KeyError(key)


_files = {}


def read(src):
    f, key = src.split(':', 1)
    if f not in _files:
        _files[f] = json.loads((ROOT / f).read_text())
    v = dig(_files[f], key)
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f'{src} is not a number')
    return v


def fmt(v, u):
    a = abs(v)
    if u == 't':
        return f'{v:.2f}'
    if a < 1:
        d = 4 if u in ('log loss', 'MSE') else 3
        return f'{v:.{d}f}'.replace('0.', '.', 1)
    return f'{v:.1f}' if a >= 20 else f'{v:.2f}' if a >= 2 else f'{v:.3f}'


def page_tabs(page):
    """(url, {hash}) of a page: every tab and subtab name on it, plus the old names wintabs still opens"""
    f, url = PAGES.get(page, (f'content/arkboard-{page}.md', f'/arkboard/{page}/'))
    t = (ROOT / f).read_text()
    names = set(re.findall(r'\btab="([^"]+)"', t))
    for m in re.findall(r'\btabs="([^"]+)"', t):
        names.update(x.split('=')[-1] for x in re.split(r'[,|]', m))
    for m in re.findall(r'\bgroups="([^"]+)"', t):
        for g in m.split('|'):
            names.update(g.split(':', 1)[-1].split(','))
    al = re.search(r'ALIAS = \{(.*?)\};', (ROOT / 'layouts/shortcodes/wintabs.html').read_text(), re.S)
    return url, {slug(n) for n in names if n.strip()} | set(re.findall(r"'([a-z0-9-]+)'\s*:", al.group(1)) if al else [])


def link(w, bad, cache={}):
    """'nba#vorx/xpm leaders' -> {t, href}; a tab the page does not have is reported and left without a link"""
    page, _, tab = w.partition('#')
    if page not in cache:
        try:
            cache[page] = page_tabs(page)
        except OSError:
            cache[page] = (None, set())
    url, tabs = cache[page]
    if url and slug(tab) in tabs:
        return {'t': tab.replace('-', ' '), 'href': url + '#' + slug(tab)}
    bad.append(w)
    return {'t': tab.replace('-', ' ')}


def terms():
    lib = json.loads((ROOT / 'data/library.json').read_text())
    return {e['term'] for sec in lib['sections'] for e in sec['entries']}


def build():
    reg = json.loads(REG.read_text())
    T, errs, warns, bad = terms(), [], [], []
    C = {c['id']: c for c in reg['contexts']}
    order = [c['id'] for c in reg['contexts']]
    sports = []
    for s in reg['sports']:
        rows = {'D': [], 'P': []}
        seen = set()
        for r in sorted(s['rows'], key=lambda r: order.index(r['c']) if r['c'] in C else 99):
            if r['c'] not in C:
                errs.append(f"{s['sport']}: context {r['c']} is not in the list"); continue
            if r['c'] in seen:
                errs.append(f"{s['sport']}: two rows for {r['c']}")
            seen.add(r['c'])
            c = C[r['c']]
            o = {'c': r['c'], 't': c['t'], 'n': c['n'], 'pick': r['pick']}
            if r.get('g'):
                if r['g'] in T:
                    o['g'] = gid(r['g'])
                else:
                    warns.append(f"{s['sport']} {r['c']}: glossary term {r['g']!r} is not in data/library.json")
            if r.get('also'):
                o['also'] = r['also']
            if r.get('test'):
                o['test'] = r['test']
            if r.get('src'):
                try:
                    o['v'] = fmt(read(r['src']), r.get('u') or ''); o['u'] = r.get('u') or ''
                    if not o['u']:
                        errs.append(f"{s['sport']} {r['c']}: a number needs its measure (u)")
                except (OSError, KeyError, IndexError, ValueError) as e:
                    warns.append(f"{s['sport']} {r['c']}: {r['src']} did not read ({e!r}); the row is drawn without its number")
            if r.get('where'):
                o['where'] = [link(w, bad) for w in r['where']]
            rows[c['k']].append(o)
        miss = NEED - seen
        if miss:
            errs.append(f"{s['sport']}: no row for {sorted(miss)}")
        boards = []
        for b in s.get('boards') or []:
            # "leaders > pARKPM" opens the subtab; "depth chart / backup watch" its first tab; "on/off" is one tab's own name
            segs = [re.sub(r'\(.*?\)', '', x).strip() for x in b['tab'].split('>')]
            cands = [segs[-1]] + [x.strip() for x in segs[-1].split(' / ')] + [x.strip() for x in segs[-1].split('/')] + segs[:-1]
            href = next((l['href'] for l in (link(f"{b['page']}#{t}", []) for t in cands if t) if l.get('href')), None)
            if b.get('k') not in ('D', 'P', 'D P'):
                errs.append(f"{s['sport']} board {b['tab']!r}: context must be D, P or D P")
            boards.append({'t': b['tab'], 'href': href, 'k': b.get('k') or '', 'sort': b.get('sort') or '', 'lead': b.get('lead') or ''})
        sports.append({'sport': s['sport'], 'tab': s['tab'], 'D': rows['D'], 'P': rows['P'], 'boards': boards})
    # the all-sports table: a context two or more sports state, the short pick in each cell
    short = {(s['sport'], r['c']): (r.get('p') or r['pick'], gid(r['g']) if r.get('g') in T else None) for s in reg['sports'] for r in s['rows']}
    matrix = {'D': [], 'P': []}
    for c in reg['contexts']:
        cells = [short.get((s['sport'], c['id'])) for s in reg['sports']]
        if sum(1 for x in cells if x) >= 2:
            matrix[c['k']].append({'t': c['t'], 'n': c['n'], 'cells': [{'p': x[0], **({'g': x[1]} if x[1] else {})} if x else None for x in cells]})
    out = {'asof': datetime.date.today().isoformat(), 'all': ALL_TAB, 'sports': sports, 'matrix': matrix,
           'cols': [{'sport': s['sport'], 'tab': s['tab']} for s in reg['sports']]}
    return out, errs, warns + [f'{w}: the page has no such tab' for w in sorted(set(bad))]


def test(quiet=False):
    """the build gate -> (errors, warnings). Errors are the registry's own: a context that is not in the list, two rows for
    one, a sport without the four core contexts, a number without its measure, a board without a context. A glossary term
    or a tab that is gone and a source number that no longer reads are warnings: the row is drawn without its link or number."""
    out, errs, warns = build()
    assert dig({'a.b': {'c d': [1, {'e': 2}]}}, 'a.b.c d.1.e') == 2
    assert fmt(0.6768, 'R²') == '.677' and fmt(0.662926, 'log loss') == '.6629' and fmt(10.4304, 'MAE') == '10.43' and fmt(-55.231, 'log likelihood') == '-55.2'
    assert slug('VORX/ARKPM leaders') == 'vorx-arkpm-leaders' and gid('pARKPM (predictive ARKPM)') == 'g-parkpm-predictive-arkpm'
    if not quiet:
        print('\n'.join(errs + ['warning: ' + w for w in warns]) if errs or warns else 'arkmetrics: tests pass')
    return errs, warns


def main():
    out, errs, warns = build()
    for w in warns:
        print('warning:', w)
    if errs:
        print('\n'.join(errs)); sys.exit(1)
    try:
        cur = json.loads(OUT.read_text())
        if {k: v for k, v in cur.items() if k != 'asof'} == {k: v for k, v in out.items() if k != 'asof'}:
            print('arkmetrics: unchanged'); return
    except (OSError, ValueError):
        pass
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
    print('arkmetrics:', sum(len(s['D']) + len(s['P']) for s in out['sports']), 'rows,', sum(len(s['boards']) for s in out['sports']), 'boards')


if __name__ == '__main__':
    if '--test' in sys.argv:
        sys.exit(1 if test()[0] else 0)
    main()
