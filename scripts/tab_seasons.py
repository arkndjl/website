# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Tab order by season state (Dec 7 2026): the Python reading of data/tab_seasons.json, the same rule as
layouts/partials/tabseason.html (keep the two equal). The strips on the sport pages, Standings and ARKRANKING put
the groups and tabs of the season's state first: bracket and bowls in the postseason, portal and recruits in the
offseason, the draft before the draft. Dates come from data/seasons/<sport>.json, so the order moves by itself.

    python3 scripts/tab_seasons.py                 # today's order on every page
    python3 scripts/tab_seasons.py --on 2027-02-01
    python3 scripts/tab_seasons.py --test          # every name in the rules is a real group or tab (build gate)
"""
import datetime as dt
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import season  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(ROOT, 'data', 'tab_seasons.json')
TAG = re.compile(r'\{\{<\s*wintabs\s+([^>]*?)/?>\}\}')


def cfg():
    return json.load(open(CFG))


def _attr(a, k):
    m = re.search(r'(?:^|\s)%s="([^"]*)"' % k, a)
    return m.group(1) if m else ''


def in_force(rule, sport, day):
    for w in rule['when']:
        kind, arg = w.split(':', 1)
        if kind == 'phase':
            if season.phase(sport, day) == arg:
                return True
            continue
        k, _, s = arg.partition('@')
        for e in (season.load().get(s or sport) or {}).get('events', []):
            if e['k'] != k:
                continue
            a = dt.date.fromisoformat(e['d']) - dt.timedelta(days=rule.get('pre', 0))
            b = dt.date.fromisoformat(e.get('to') or e['d']) + dt.timedelta(days=rule.get('post', 0))
            if a <= day <= b:
                return True
    return False


def state(sport, day):
    groups, lead = [], {}
    for r in cfg()['sports'].get(sport, {}).get('rules', []):
        if not in_force(r, sport, day):
            continue
        groups += [g for g in r.get('groups', []) if g not in groups]
        for name, l in r.get('lead', {}).items():
            cur = lead.setdefault(name, [])
            cur += [t for t in l if t not in cur]
    return {'groups': groups, 'lead': lead}


def front(lst, names):
    names = names or []
    return [x for n in names for x in lst if x == n] + [x for x in lst if x not in names]


def strips(path):
    """[(season, tab, groups, tabs)] for every wintabs on a page: groups = [(label, [tabs])] for a grouped strip"""
    out, main = [], ''
    for m in TAG.finditer(open(path).read()):
        a = m.group(1)
        s, tab, g, t = _attr(a, 'season'), _attr(a, 'tab'), _attr(a, 'groups'), _attr(a, 'tabs')
        if g:
            main = s
            out.append((s, '', [(x.split(':')[0].strip(), [y.strip() for y in x.split(':')[1].split(',')]) for x in g.split('|')], None))
        elif _attr(a, 'sub') == 'true':
            out.append((s or (main if main != 'hub' else ''), tab, None, [y.strip() for y in t.split(',')]))
    return out


def order(path, day):
    """the page's strips as drawn on a day: [(tab or '', [(label, tabs)] or tabs)]"""
    c, out = cfg(), []
    for s, tab, groups, tabs in strips(path):
        if not s:
            continue
        if s == 'hub':
            h = c['hub']
            heat = lambda t: h['heat'][season.phase(h['tabs'][t], day)] if t in h['tabs'] else 2
            gs = [(lab, sorted(ts, key=lambda t: -heat(t))) for lab, ts in groups]
            gs.sort(key=lambda g: -9 if g[0] in h['pin'] else -max(heat(t) for t in g[1]))
            out.append(('', gs))
            continue
        st = state(s, day)
        if groups:
            by = {lab: front(ts, st['lead'].get(lab)) for lab, ts in groups}
            out.append(('', [(lab, by[lab]) for lab in front([g[0] for g in groups], st['groups'])]))
        else:
            out.append((tab, front(tabs, st['lead'].get(tab))))
    return out


def pages():
    return sorted(p for p in glob.glob(os.path.join(ROOT, 'content', '*.md')) if 'season="' in open(p).read())


def show(day):
    for p in pages():
        print('##', os.path.basename(p)[:-3])
        for tab, o in order(p, day):
            if tab:
                print('   %s: %s' % (tab, ', '.join(o)))
            else:
                print('  ' + ' | '.join('%s: %s' % (lab, ', '.join(ts)) for lab, ts in o))


def test():
    c, errs = cfg(), []
    seen = {}   # sport -> {name: set of tabs under it, '': set of group labels}
    for p in pages():
        for s, tab, groups, tabs in strips(p):
            if not s or s == 'hub':
                for lab, ts in (groups or []) if s == 'hub' else []:
                    seen.setdefault('hub', {}).setdefault('', set()).update([lab] + ts)
                continue
            d = seen.setdefault(s, {})
            if groups:
                for lab, ts in groups:
                    d.setdefault('', set()).add(lab)
                    d.setdefault(lab, set()).update(ts)
            else:
                d.setdefault(tab, set()).update(tabs)
    cal = season.load()
    kinds = ('pre', 'reg', 'reg_end', 'post', 'champ', 'draft', 'portal', 'sign', 'deadline', 'major', 'other')
    for s, v in c['sports'].items():
        if s not in seen:
            errs.append('%s: no page carries season="%s"' % (s, s))
            continue
        for i, r in enumerate(v['rules']):
            for w in r['when']:
                kind, arg = w.split(':', 1)
                k, _, s2 = arg.partition('@')
                if kind == 'phase' and arg not in season.PHASES:
                    errs.append('%s rule %d: phase %s' % (s, i, arg))
                if kind == 'event' and (k not in kinds or (s2 or s) not in cal and s2):
                    errs.append('%s rule %d: event %s' % (s, i, arg))
                if kind == 'event' and (s2 or s) in cal and not any(e['k'] == k for e in cal[s2 or s]['events']):
                    errs.append('%s rule %d: no %s event on the %s calendar' % (s, i, k, s2 or s))
                if kind == 'phase' and s not in cal:
                    errs.append('%s rule %d: no calendar for a phase rule' % (s, i))
            for g in r.get('groups', []):
                if g not in seen[s].get('', ()):
                    errs.append('%s rule %d: group "%s" is on no page' % (s, i, g))
            for name, l in r.get('lead', {}).items():
                if name not in seen[s]:
                    errs.append('%s rule %d: no group or subtab row "%s"' % (s, i, name))
                    continue
                for t in l:
                    if t not in seen[s][name]:
                        errs.append('%s rule %d: "%s" is not under "%s"' % (s, i, t, name))
    for t, s in c['hub']['tabs'].items():
        if s not in cal:
            errs.append('hub: %s has no calendar' % s)
        if t not in seen.get('hub', {}).get('', ()):
            errs.append('hub: tab "%s" is on no hub page' % t)
    # the rule itself, on fixed dates
    D = dt.date.fromisoformat
    cfb = os.path.join(ROOT, 'content', 'arkboard-college-football.md')
    if os.path.exists(cfb) and 'cfb' in cal:
        o = dict(order(cfb, D('2026-12-20')))
        if [g[0] for g in o[''][:3]] != ['games', 'teams', 'market'] or o['ARK Ranking'][0] != 'bracket' or o[''][0][1][0] != 'bowls':
            errs.append('cfb Dec 20 2026: bowl season order is %s' % [g[0] for g in o['']][:3])
        o = dict(order(cfb, D('2026-10-10')))
        if o[''][0][0] != 'players' or o['ARK Ranking'][0] != 'ARK Ranking':
            errs.append('cfb Oct 10 2026: the regular season keeps the page order')
        o = dict(order(cfb, D('2027-04-20')))
        if o[''][0][0] != 'draft':
            errs.append('cfb Apr 20 2027: the draft leads before the NFL draft')
    if front(['a', 'b', 'c'], ['c', 'x', 'a']) != ['c', 'a', 'b']:
        errs.append('front()')
    for e in errs:
        print('FAIL', e)
    print('tab_seasons: %s' % ('FAILED' if errs else 'ok'))
    return 1 if errs else 0


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--test' in a:
        sys.exit(test())
    show(dt.date.fromisoformat(a[a.index('--on') + 1]) if '--on' in a else season.today())
