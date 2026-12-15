#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Data sanity (Dec 7 2026): a green run can still write nonsense. From Dec 2 to Dec 7 the NHL stats API refused every
game query, nhl.yml stayed green and every team showed 0-0-0 for five days, because data health watched only
freshness and red runs. This reads what a run is about to commit against what is live and holds back a file that
has broken, and checks the live files against a few rules that must hold in season.

    python3 scripts/sanity.py staged [--dry]        # bot runs (check_build.py calls it): staged files against HEAD
    python3 scripts/sanity.py diff OLD NEW [paths]  # two revisions, every changed .json (or the paths given)
    python3 scripts/sanity.py scan [--json]         # the live files against data/sanity.json "expect" (data health)
    python3 scripts/sanity.py backtest SINCE        # replay every bot commit since a date: what would have been held
    python3 scripts/sanity.py --test

A file's tables are its lists of objects (and objects of objects) with 8 or more rows, found to depth 4, compared
field by field with the same table in the live copy. A file is flagged when
  rows     a table of 50+ rows loses three quarters of them, or one of 5+ rows goes empty
  flat     a number that varied (3+ values, no value on 90% of rows) is now one value on every row
           (all records 0-0-0, every playoff chance 0, every FV 20); a W-L-T string counts as its games, its wins
           after the point (13 games, 8 wins = 13.008), so a league whose teams have all played the same number
           of games (the NFL once the byes are done) is not flat while the records differ
  pile     on 50+ rows, half of them now sit on one value that held at most a fifth of them before, where no value
           held half of them (FV 20 floods; a constant such as a pool size that moves is not one)
  nulls    a number present on 90%+ of 20+ rows is now missing or NaN on more than half
Not flagged: a file whose own season or year changed, or a sport whose preseason or regular season began in the last
10 days by its calendar (records go back to 0 at an opener), and anything data/sanity.json `skip` lists: a file glob skips the file,
"file:table" the table's row count only, "file:table.field" one field (globs throughout).

When a bot run's staged file is flagged it is put back to the live copy, the rest of the run is committed, and a
note goes to scripts/data/sanity/<file>.json (committed with the run; removed by the first clean run of that file).
scripts/data_health.py `sanity` opens "implausible data: <sport>" (labels data-alert, needs-fix) from those notes and
the scan, and dispatches the sport's workflow once, with its cached-source fallback when it has one. Stdlib only."""
import fnmatch
import glob
import json
import math
import os
import re
import subprocess
import sys
import datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOTES = os.path.join('scripts', 'data', 'sanity')
CONF = os.path.join(ROOT, 'data', 'sanity.json')
ROOTS = ('data/', 'static/data/')
MAXB = 30 * 2 ** 20
REC = re.compile(r'^(\d{1,3})-(\d{1,3})(?:-(\d{1,3}))?$')
MIN_ROWS = 8


def git(*a, check=False):
    p = subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True)
    if check and p.returncode:
        raise RuntimeError(f"git {' '.join(a)}: {p.stderr.strip()}")
    return p


def conf():
    try:
        with open(CONF, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def watched(path):
    return path.endswith('.json') and path.startswith(ROOTS) and not path.startswith(NOTES)


# ---------------------------------------------------------------- tables
def num(v):
    """a comparable number, None for missing / NaN; a W-L(-T) record string counts as its games, wins after the point"""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return None if (isinstance(v, float) and not math.isfinite(v)) else float(v)
    if isinstance(v, str):
        m = REC.match(v)
        if m:
            return sum(int(x) for x in m.groups() if x) + int(m.group(1)) / 1000
    return None


def tables(doc, path='', depth=0, out=None):
    """{table path: list of row dicts}; an object of 8+ scalar record strings counts as one table of {'v': ...}"""
    out = {} if out is None else out
    if depth > 4:
        return out
    if isinstance(doc, list):
        rows = [r for r in doc if isinstance(r, dict)]
        if len(doc) >= MIN_ROWS and len(rows) >= .8 * len(doc):
            out[path or '.'] = rows
            return out
        if len(doc) >= 5 and len(rows) == len(doc):
            out[path or '.'] = rows   # a short table still counts for "rows went empty"
        elif not doc and path:
            out[path] = []
        return out
    if isinstance(doc, dict):
        vals = list(doc.values())
        if len(vals) >= MIN_ROWS and all(isinstance(v, dict) for v in vals):
            out[path or '.'] = vals
            return out
        if len(vals) >= MIN_ROWS and all(isinstance(v, str) and REC.match(v) for v in vals):
            out[path or '.'] = [{'v': v} for v in vals]
            return out
        for k, v in doc.items():
            if isinstance(v, (dict, list)):
                tables(v, f'{path}.{k}' if path else str(k), depth + 1, out)
    return out


def profile(rows):
    """{field: (n present, n number, n distinct, mode, mode share among numbers, null share among present)}"""
    if not rows:
        return {}
    keys = {}
    for r in rows:
        for k in r:
            keys[k] = keys.get(k, 0) + 1
    out = {}
    for k, c in keys.items():
        vals, nulls = [], 0
        for r in rows:
            if k not in r:
                continue
            x = num(r[k])
            if x is None:
                if r[k] is None or (isinstance(r[k], float) and not math.isfinite(r[k])):
                    nulls += 1
                continue
            vals.append(round(x, 6))
        if not vals and not nulls:
            continue
        cnt = {}
        for x in vals:
            cnt[x] = cnt.get(x, 0) + 1
        mode, mc = max(cnt.items(), key=lambda t: t[1]) if cnt else (None, 0)
        out[k] = {'n': c, 'num': len(vals), 'distinct': len(cnt), 'mode': mode,
                  'share': mc / len(vals) if vals else 0, 'null': nulls / c, 'cnt': cnt}
    return out


def skipped(path, table, field, skip):
    for g in skip:
        if ':' in g:
            fg, tf = g.split(':', 1)
            if fnmatch.fnmatch(path, fg) and fnmatch.fnmatch(f'{table}.{field}' if field else table, tf):
                return True
        elif fnmatch.fnmatch(path, g):
            return True
    return False


def compare(path, old, new, skip=()):
    """flags (list of str) for one file: old and new are parsed JSON"""
    if isinstance(old, dict) and isinstance(new, dict):
        for k in ('season', 'year'):
            if k in old and k in new and old[k] != new[k]:
                return []
    to, tn = tables(old), tables(new)
    flags = []
    for t, orow in to.items():
        if t not in tn:
            continue
        nrow = tn[t]
        a, b = len(orow), len(nrow)
        if ((a >= 50 and b < .25 * a) or (a >= 5 and b == 0)) and not skipped(path, t, '', skip):
            flags.append(f'rows: {t} fell from {a} to {b}')
            continue
        if a < MIN_ROWS or b < MIN_ROWS or b > 1.5 * a:   # a table that grew by half is mostly new rows: no field read
            continue
        po, pn = profile(orow), profile(nrow)
        for f, o in po.items():
            n = pn.get(f)
            if not n or skipped(path, t, f, skip):
                continue
            if o['n'] < .8 * a or n['n'] < .8 * b:
                continue
            if o['num'] >= MIN_ROWS and o['distinct'] >= 3 and o['share'] < .9 and n['num'] >= MIN_ROWS and n['distinct'] == 1 and n['null'] < .5:
                flags.append(f'flat: {t}.{f} is {fmt(n["mode"])} on all {n["num"]} rows (was {o["distinct"]} values)')
            elif o['num'] >= 50 and n['num'] >= 50 and o['distinct'] >= 3 and o['share'] < .5 and n['share'] >= .5 and o['cnt'].get(n['mode'], 0) / o['num'] <= .2:
                was = o['cnt'].get(n['mode'], 0) / o['num']
                flags.append(f'pile: {t}.{f} = {fmt(n["mode"])} on {n["share"]:.0%} of {n["num"]} rows (was {was:.0%})')
            elif a >= 20 and o['null'] < .1 and o['num'] >= .9 * o['n'] and n['null'] > .5:
                flags.append(f'nulls: {t}.{f} missing on {n["null"]:.0%} of {n["n"]} rows (was {o["null"]:.0%})')
    return flags


def fmt(x):
    return int(x) if isinstance(x, float) and x.is_integer() else x


# ---------------------------------------------------------------- sports and seasons
def sport_of(path):
    """the data/freshness.json sport that owns a file (its feeds), else a guess from the name"""
    stem = os.path.splitext(path.split('/', 1)[1] if path.startswith('data/') else path)[0]
    try:
        with open(os.path.join(ROOT, 'data', 'freshness.json'), encoding='utf-8') as f:
            fr = json.load(f)['sports']
    except (OSError, ValueError, KeyError):
        fr = {}
    for sp, d in fr.items():
        if stem in d.get('feeds', {}).values():
            return sp
    base = os.path.basename(stem)
    for sp in ('cfb', 'cbb', 'nfl', 'nba', 'nhl', 'soccer', 'tennis', 'cs2', 'esea', 'hockey'):
        if re.search(rf'(^|[_\-/]){sp}([_\-.]|$)', base) or base.startswith(sp):
            return sp
    return None


def cal_sport(sp):
    return {'hockey': 'nhl', 'soccerp': 'soccer', 'soccerint': 'soccer', 'tennisp': 'tennis'}.get(sp, sp)


def recent_phase_change(sp, days=10, on=None):
    sp = cal_sport(sp)
    if not sp:
        return False
    try:
        sys.path.insert(0, os.path.join(ROOT, 'scripts'))
        import season as S
        today = on or S.today()
        if isinstance(today, str):
            today = dt.date.fromisoformat(today)
        for d, old, new in S.changes(sp, 'phase'):   # an opener: records and odds start again from 0
            d = dt.date.fromisoformat(d) if isinstance(d, str) else d
            if new in ('preseason', 'regular') and old in ('offseason', 'preseason') and 0 <= (today - d).days <= days:
                return True
    except Exception:
        return False
    return False


def check_file(path, old_text, new_text, skip=(), on=None):
    try:
        old, new = json.loads(old_text), json.loads(new_text)
    except ValueError:
        return []
    flags = compare(path, old, new, skip)
    if flags and recent_phase_change(sport_of(path), on=on):
        flags = [f for f in flags if f.startswith('rows')]
    return flags


# ---------------------------------------------------------------- staged (bot runs)
def note_path(path):
    return os.path.join(NOTES, path.replace('/', '__'))


def staged(dry=False):
    """hold back staged files that broke; returns {path: flags}"""
    if os.environ.get('SANITY_OFF') == '1':
        return {}
    skip = conf().get('skip', [])
    names = git('diff', '--cached', '--name-only', '--diff-filter=AM').stdout.split()
    held, clean = {}, []
    for p in names:
        if not watched(p) or skipped(p, '', '', [g for g in skip if ':' not in g]):
            continue
        old = git('show', f'HEAD:{p}').stdout
        if not old:
            continue
        try:
            if os.path.getsize(os.path.join(ROOT, p)) > MAXB:
                continue
            new = git('show', f':{p}').stdout
        except OSError:
            continue
        flags = check_file(p, old, new, skip)
        if flags:
            held[p] = flags
        else:
            clean.append(p)
    for p, flags in held.items():
        print(f'ImplausibleDataError: {p} held back, the live copy stays: ' + '; '.join(flags))
        if os.environ.get('GITHUB_ACTIONS') == 'true':
            print(f'::error file={p}::implausible data held back: ' + '; '.join(flags))
        if dry:
            continue
        git('restore', '--staged', '--worktree', '--source=HEAD', '--', p, check=True)
        n = note_path(p)
        os.makedirs(os.path.join(ROOT, NOTES), exist_ok=True)
        run = os.environ.get('GITHUB_RUN_ID')
        url = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ.get('GITHUB_REPOSITORY', 'arkndjl/website')}/actions/runs/{run}" if run else None
        with open(os.path.join(ROOT, n), 'w', encoding='utf-8') as f:
            json.dump({'file': p, 'sport': sport_of(p), 'flags': flags, 'at': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'),
                       'workflow': os.environ.get('GITHUB_WORKFLOW'), 'run': url}, f, indent=1)
            f.write('\n')
        git('add', '--', n, check=True)
    if not dry:
        for p in clean:   # a clean run of a held file clears its note
            n = note_path(p)
            if os.path.exists(os.path.join(ROOT, n)):
                git('rm', '-q', '-f', '--', n)
    summ = os.environ.get('GITHUB_STEP_SUMMARY')
    if held and summ:
        with open(summ, 'a', encoding='utf-8') as f:
            f.write('### Implausible data held back\n\n' + ''.join(f'- `{p}`: {"; ".join(fl)}\n' for p, fl in held.items()))
    return held


# ---------------------------------------------------------------- live rules (data health)
def get(doc, dotted):
    for k in dotted.split('.') if dotted not in ('', '.') else []:
        if isinstance(doc, dict):
            doc = doc.get(k)
        else:
            return None
    return doc


def scan(on=None):
    """every data/sanity.json expect rule that fails today: [(sport, file, message)], plus the held-back notes"""
    out = []
    sys.path.insert(0, os.path.join(ROOT, 'scripts'))
    import season as S
    for r in conf().get('expect', []):
        sp, path = r['sport'], r['file']
        try:
            ph = S.phase(cal_sport(sp), on)
        except Exception:
            ph = None
        if r.get('phase') and ph not in r['phase']:
            continue
        if r.get('after'):   # days past the phase's start before the rule holds (records start at 0)
            if recent_phase_change(sp, r['after'], on):
                continue
        try:
            with open(os.path.join(ROOT, path), encoding='utf-8') as f:
                doc = json.load(f)
        except (OSError, ValueError) as e:
            out.append((sp, path, f'unreadable: {e}'))
            continue
        rows = get(doc, r['table'])
        if isinstance(rows, dict):
            rows = list(rows.values())
        if not isinstance(rows, list) or len(rows) < r.get('min', 1):
            out.append((sp, path, f"{r['table']} has {len(rows) if isinstance(rows, list) else 0} rows (expect {r.get('min', 1)}+)"))
            continue
        for fld in r.get('vary', []):
            vals = [num(x.get(fld) if isinstance(x, dict) else x) for x in rows]
            vals = [v for v in vals if v is not None]
            if len(vals) >= MIN_ROWS and len(set(vals)) == 1:
                out.append((sp, path, f"{r['table']}.{fld} is {fmt(vals[0])} on all {len(vals)} rows"))
            elif len(vals) < .5 * len(rows):
                out.append((sp, path, f"{r['table']}.{fld} missing on {1 - len(vals) / len(rows):.0%} of rows"))
    for n in sorted(glob.glob(os.path.join(ROOT, NOTES, '*.json'))):
        try:
            with open(n, encoding='utf-8') as f:
                d = json.load(f)
            out.append((d.get('sport') or sport_of(d['file']) or 'site', d['file'], f"held back since {d.get('at')}: " + '; '.join(d['flags'])
                        + (f" ({d['run']})" if d.get('run') else '')))
        except (OSError, ValueError, KeyError):
            continue
    return out


# ---------------------------------------------------------------- history
def diff(a, b, paths=None, skip=None, on=None):
    skip = conf().get('skip', []) if skip is None else skip
    names = paths or git('diff', '--name-only', '--diff-filter=M', a, b).stdout.split()
    out = {}
    for p in names:
        if not watched(p) or skipped(p, '', '', [g for g in skip if ':' not in g]):
            continue
        old, new = git('show', f'{a}:{p}').stdout, git('show', f'{b}:{p}').stdout
        if not old or not new or len(new) > MAXB:
            continue
        fl = check_file(p, old, new, skip, on)
        if fl:
            out[p] = fl
    return out


def backtest(since):
    """every commit since a date, against its parent: how many files the checks would have held"""
    revs = git('rev-list', '--reverse', '--first-parent', f'--since={since}', 'HEAD').stdout.split()
    n, hits = 0, []
    for c in revs:
        par = git('rev-parse', '-q', '--verify', f'{c}^').stdout.strip()
        if not par:
            continue
        day = git('show', '-s', '--format=%cs', c).stdout.strip()
        files = [p for p in git('diff', '--name-only', '--diff-filter=M', par, c).stdout.split() if watched(p)]
        if not files:
            continue
        n += len(files)
        for p, fl in diff(par, c, files, on=dt.date.fromisoformat(day)).items():
            subj = git('show', '-s', '--format=%h %cs %s', c).stdout.strip()
            hits.append((subj, p, fl))
    for subj, p, fl in hits:
        print(subj, '|', p, '|', '; '.join(fl))
    print(f'{len(revs)} commits, {n} file changes, {len(hits)} held')
    return hits


# ---------------------------------------------------------------- self-check
def _test():
    teams = lambda g, w=None: {'power': [{'t': f'T{i}', 'gp': g if g is not None else 20 + i % 5, 'rec': f'{(w if w is not None else i % 9)}-{g or 3}-1',
                                          'playoff': (0 if g == 0 else i / 40)} for i in range(32)], 'season': 2027}
    ok, bad = teams(None), teams(0, 0)
    f = compare('data/nhl_games.json', ok, bad)
    assert any(x.startswith('flat: power.gp') for x in f) and any('power.rec' in x for x in f), f
    assert compare('data/nhl_games.json', ok, teams(None)) == []
    nxt = teams(0, 0)
    nxt['season'] = 2028
    assert compare('data/nhl_games.json', ok, nxt) == []   # a new season starts at 0-0-0
    fv = lambda floor: {'players': [{'n': i, 'fv': 20 if (floor and i % 10 < 7) else 20 + i % 40} for i in range(200)]}
    f = compare('data/cfb.json', fv(False), fv(True))
    assert any(x.startswith('pile: players.fv = 20') for x in f), f
    f = compare('data/x.json', {'rows': [{'a': i} for i in range(80)]}, {'rows': [{'a': i} for i in range(10)]})
    assert f and f[0].startswith('rows'), f
    f = compare('data/x.json', {'rows': [{'a': i} for i in range(40)]}, {'rows': [{'a': None if i > 5 else i} for i in range(40)]})
    assert f and f[0].startswith('nulls'), f
    f = compare('data/x.json', {'rec': {f'T{i}': f'{i % 7}-{i % 5}' for i in range(30)}}, {'rec': {f'T{i}': '0-0' for i in range(30)}})
    assert f and 'flat: rec.v' in f[0], f
    assert compare('data/x.json', {'rows': [{'a': i} for i in range(80)]}, {'rows': [{'a': i} for i in range(10)]}, ['data/x.json:rows']) == []
    const = lambda v: {'rows': [{'of': v, 'a': i} for i in range(80)]}
    assert compare('data/x.json', const(902), const(903)) == []   # a pool size that moves is not a pile
    grow = {'rows': [{'a': i} for i in range(30)] + [{'a': None} for i in range(60)]}
    assert compare('data/x.json', {'rows': [{'a': i} for i in range(30)]}, grow) == []
    nfl = {'rec': {f'T{i}': f'{i % 12}-{13 - i % 12}' for i in range(32)}}   # every team 13 games (NFL, byes done)
    assert compare('data/x.json', {'rec': {f'T{i}': f'{i % 11}-{12 - i % 11 + i % 2}' for i in range(32)}}, nfl) == []
    assert num('12-15-2') == 29.012 and num(True) is None and num(float('nan')) is None and num('2026-27') is None
    assert sport_of('data/nhl_games.json') == 'nhl' and sport_of('data/cfb.json') == 'cfb'
    print('sanity: tests ok')


if __name__ == '__main__':
    a = sys.argv[1:]
    cmd = a[0] if a else ''
    if cmd == '--test':
        _test()
    elif cmd == 'staged':
        held = staged('--dry' in a)
        print(f'sanity: {len(held)} file(s) held back' if held else 'sanity: ok')
    elif cmd == 'diff':
        res = diff(a[1], a[2], a[3:] or None)
        for p, fl in res.items():
            print(p, '|', '; '.join(fl))
        sys.exit(1 if res else 0)
    elif cmd == 'scan':
        res = scan()
        if '--json' in a:
            print(json.dumps([{'sport': s, 'file': p, 'msg': m} for s, p, m in res], indent=1))
        else:
            for s, p, m in res:
                print(f'{s}: {p}: {m}')
            print(f'sanity scan: {len(res)} problem(s)')
    elif cmd == 'backtest':
        backtest(a[1] if len(a) > 1 else '7 days ago')
    else:
        print(__doc__)
