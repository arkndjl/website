# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""What other sites say each NFL team needs, for the mock drafts (PUB_K in cfb_teams.mjs) and a dated log of it.

    python3 scripts/nfl_needs_pub.py [draft year] [--stale DAYS]    -> data/nfl_needs_pub.json, scripts/data/snaps/needs/nfl-<draft>.jsonl
    python3 scripts/nfl_needs_pub.py --test

Sources, each open to readers like this one by its robots.txt (Dec 26 2026; Tankathon, ESPN, PFF, NFL.com and others are not, so they are
never read here): DraftTek's team pages (six bands), WalterFootball's draft goals (April: the position it names for every pick a team holds)
and its final mock, The Big Board (a grade a room) and ProFootballMania (three needs a team).

In the file, per team and room on 0-1: `use` = the mean of DraftTek and the goals list, the number that was tested held out
(scripts/research/ext_needs_dec26, 2020-25: +.105 a pick on WalterFootball's list, t 11.2, 6 of 6 drafts); `by` = each source's own.
The mocks weigh `use` in full from three weeks out and at half before March on Noah's call (Dec 26 2026): last April's list said nothing
about the next draft (t -.70), and no December list is on file to test. The log keeps every change so a winter weight can be tested later (retest nfl_mock_pub_needs_winter). `mock` = the
final mock's team for each player, read on the last three days before the draft (t 5.3, 6 of 6).
"""
import datetime, html, json, os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'data', 'nfl_needs_pub.json'); LOG = os.path.join(ROOT, 'scripts', 'data', 'snaps', 'needs')
FRESH = False      # the live run reads every page again; the tests read the cache
C = os.path.join(ROOT, 'scripts', '.cache', 'ext_needs'); UA = 'arkboard-research/1.0 (+https://arkndjl.net)'
NICK = {'49ers': 'SF', 'Bears': 'CHI', 'Bengals': 'CIN', 'Bills': 'BUF', 'Broncos': 'DEN', 'Browns': 'CLE', 'Buccaneers': 'TB', 'Cardinals': 'ARI', 'Chargers': 'LAC',
        'Chiefs': 'KC', 'Colts': 'IND', 'Commanders': 'WAS', 'Cowboys': 'DAL', 'Dolphins': 'MIA', 'Eagles': 'PHI', 'Falcons': 'ATL', 'Giants': 'NYG', 'Jaguars': 'JAX',
        'Jets': 'NYJ', 'Lions': 'DET', 'Packers': 'GB', 'Panthers': 'CAR', 'Patriots': 'NE', 'Raiders': 'LV', 'Rams': 'LA', 'Ravens': 'BAL', 'Saints': 'NO', 'Seahawks': 'SEA',
        'Steelers': 'PIT', 'Texans': 'HOU', 'Titans': 'TEN', 'Vikings': 'MIN', 'Redskins': 'WAS', 'Football Team': 'WAS', 'Washington': 'WAS'}
POS = {'QB': 'QB', 'RB': 'RB', 'FB': 'RB', 'WR': 'WR', 'TE': 'TE', 'OT': 'OT', 'G': 'G', 'C': 'C', 'OG': 'G', 'DE': 'EDGE', 'OLB': 'EDGE', 'EDGE': 'EDGE', 'DT': 'DL', 'NT': 'DL',
       'DL': 'DL', 'LB': 'LB', 'ILB': 'LB', 'MLB': 'LB', 'CB': 'CB', 'S': 'S', 'FS': 'S', 'SS': 'S'}


def page(name, url):
    os.makedirs(C, exist_ok=True); p = os.path.join(C, name)
    if FRESH or not os.path.exists(p):
        subprocess.run(['curl', '-sLf', '-m', '30', '-A', UA, '-o', p, url], check=True); time.sleep(.4)
    h = open(p, encoding='utf-8', errors='ignore').read()
    return h


def text(h):
    h = re.sub(r'(?is)<(script|style|svg)[^>]*>.*?</\1>', ' ', h); h = re.sub(r'(?i)</?(p|div|li|h\d|br|tr|td|section)\b[^>]*>', '\n', h)
    return [x for x in (re.sub(r'\s+', ' ', l).strip() for l in html.unescape(re.sub(r'<[^>]+>', '', h)).split('\n')) if x]


TEAM = re.compile(r'^[A-Z][A-Za-z. 0-9]*?\b(' + '|'.join(sorted(NICK, key=len, reverse=True)) + r')\b[^:]{0,25}:\s*(.*)$')
PICK = re.compile(r"^(.{3,40}?),\s*([A-Z]{1,4}(?:/[A-Z]{1,4})*)\b(.*)$")


def goals(Y):
    out = {}
    for s in ('', '_1'):
        t = None; on = False
        for l in text(page(f'goals_{Y}{s}.html', f'https://walterfootball.com/draft{Y}goals{s}.php')):
            m = TEAM.match(l)
            if m and len(l) < 60: t, on = NICK[m[1]], False; continue
            if 'Ideal' in l and 'NFL Draft' in l: on = True; continue
            m = re.match(r'^\d{1,3}\.\s*(.*)$', l)
            if on and t and m:
                q = PICK.match(m[1]); g = q and POS.get(q[2].split('/')[0])
                if g: out.setdefault(t, []).append(g)
            elif on: on = False; t = None
    return out


def wf_score(lst):
    """the list in its order: the first position 1, each new one .15 less, .25 at least"""
    d = {}
    for g in lst:
        if g not in d: d[g] = max(.25, 1 - .15 * len(d))
    return d


def norm(n):
    n = re.sub(r'\(.*?\)', '', n or '').lower(); n = re.sub(r"[.'’]", '', n); n = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b', '', n); return re.sub(r'[^a-z]', '', n)


def mock(Y, pages=6):
    """rounds 1-4: two pages for round 1, one a round after"""
    out = {}
    for i in range(pages):
        L = text(page(f'mock_{Y}_{i}.html', f'https://walterfootball.com/draft{Y}{"_%d" % i if i else ""}.php'))
        for j, l in enumerate(L):
            m = TEAM.match(l)
            if not m: continue
            q = PICK.match(m[2]) if m[2] else (PICK.match(L[j + 1]) if j + 1 < len(L) else None)
            if q and q[2].split('/')[0] in POS: out.setdefault(norm(q[1]), NICK[m[1]])
    return out


# DraftTek's six bands, high to none, on 0-1; its positions on the mock's rooms
BAND = [('high starter|starter need high', 1.0), ('medium starter|starter need medium', .8), ('high mid-round|mid round fill high', .6), ('depth fill', .4), ('late-round|late round', .2), ('minimal need', 0.0)]
DT = {'QB': ['QB'], 'RB': ['RB'], 'WR': ['WR'], 'WRS': ['WR'], 'TE': ['TE'], 'OT': ['OT'], 'OG': ['G'], 'OC': ['C'], 'EDGE': ['EDGE'], 'OLB': ['EDGE'], 'NT': ['DL'], 'DL1T': ['DL'], 'DL3T': ['DL'],
      'DL5T': ['DL'], 'ILB': ['LB'], 'SFTY': ['S'], 'S': ['S'], 'CB': ['CB'], 'CBN': ['CB']}
SLUG = {k: k for k in NICK if k not in ('Redskins', 'Football Team', 'Commanders', '49ers')}; SLUG['Niners'] = '49ers'


def grades(Y):
    out, day = {}, {}
    for slug, nick in SLUG.items():
        h = page(f'dt_{Y}_{slug}.html', f'https://www.drafttek.com/{Y}-NFL-Draft-Team-Pages/{slug}-Draft-Page.asp')
        if len(h) < 5000: continue
        L = text(h); v = None; g = {}
        for i, l in enumerate(L):
            m = re.match(r'(?i)^updated (\w+ \d+, \d{4})', l)
            if m and slug not in day: day[slug] = m[1]
            if re.search(r'(?i)picks/comments|mock draft picks|historical', l) and g: break
            b = next((x for k, x in BAND if re.match(rf'(?i)^({k})', l)), None)
            if b is not None: v = b; continue
            if v is not None and l in DT:
                for r in DT[l]: g[r] = max(g.get(r, 0), v)
        if g: out[NICK[nick]] = g
    return out, day


ESPN = {'LA': 'LAR', 'WAS': 'WSH'}
ROOMS = ['QB', 'RB', 'WR', 'TE', 'OT', 'G', 'C', 'EDGE', 'DL', 'LB', 'CB', 'S']
SPLIT = {'IOL': ['G', 'C'], 'DT': ['DL'], 'OL': ['OT', 'G', 'C']}
WORDS = {'quarterback': 'QB', 'running back': 'RB', 'wide receiver': 'WR', 'tight end': 'TE', 'offensive tackle': 'OT', 'interior offensive line': 'IOL', 'edge': 'EDGE', 'defensive tackle': 'DT',
         'linebacker': 'LB', 'cornerback': 'CB', 'safety': 'S'}


def bigboard(Y):
    """{team: {room: 0-1}}: its grade, 85 and up no need (0), 40 and under critical (1)"""
    h = page(f'tbb_{Y}.html', f'https://thebigboard.gg/nfl-team-needs-{Y}'); out = {}
    for m in re.finditer(r'<li class="team-row"([^>]*)>', h):
        t = re.search(r'data-team="([A-Z]+)"', m[1]); g = {}
        for pos, v in re.findall(r'data-g-([A-Z]+)="(\d+)"', m[1]):
            for r in SPLIT.get(pos, [pos]):
                if r in ROOMS: g[r] = round(min(1, max(0, (85 - int(v)) / 45)), 2)
        if t and g: out[{'WAS': 'WSH', 'LA': 'LAR', 'JAC': 'JAX', 'ARZ': 'ARI'}.get(t[1], t[1])] = g
    return out


def mania(Y):
    """{team: {room: 0-1}}: the three needs it names, 1, .8 and .6 in order"""
    h = page(f'pfm_{Y}.html', 'https://profootballmania.com/nfl-draft/team-needs/'); out = {}
    if f'{Y} NFL Draft Team Needs' not in h: return out
    for a in re.split(r'<article class="pfm-draft-team-needs-card"', h)[1:]:
        n = re.search(r'<h3>([^<]+)</h3>', a); t = n and next((c for k, c in NICK.items() if n[1].strip().endswith(k)), None)
        for i, w in enumerate(re.findall(r'pfm-draft-need-rank">\d</span><strong>([^<]+)</strong>', a)):
            pos = WORDS.get(html.unescape(w).strip().lower())
            for r in SPLIT.get(pos, [pos]):
                if t and r in ROOMS: out.setdefault(ESPN.get(t, t), {}).setdefault(r, round(1 - .2 * i, 1))
    return out


def merge(src):
    """{team: {use, by}} from {source: {team: {room: v}}}: a room a source leaves out is a 0 from it"""
    T = {}
    for t in sorted({t for s in src.values() for t in s}):
        have = [src[k][t] for k in ('dt', 'wf') if t in src.get(k, {})]
        T[t] = dict(use={r: round(sum(s.get(r, 0) for s in have) / len(have), 2) for r in ROOMS if any(s.get(r) for s in have)} if have else {},
                    by={k: {r: v for r, v in src[k][t].items() if v} for k in src if t in src[k]})
    return T


def log(T, y, stamp):
    """append each team and source whose needs changed since its last row"""
    p = os.path.join(LOG, f'nfl-{y}.jsonl'); last = {}
    if os.path.exists(p):
        for l in open(p): r = json.loads(l); last[(r['k'], r['tm'])] = r['v']
    new = [dict(t=stamp, k=k, tm=t, v=v) for t, d in T.items() for k, v in d['by'].items() if last.get((k, t)) != v]
    if new:
        os.makedirs(LOG, exist_ok=True)
        with open(p, 'a') as f: f.writelines(json.dumps(r, separators=(',', ':')) + '\n' for r in new)
    return len(new)


def main():
    global FRESH
    y = next((int(a) for a in sys.argv[1:] if len(a) == 4 and a.isdigit()), None); import season
    if not y: y = int(season.value('cfb', 'draft'))
    now = datetime.datetime.now(datetime.timezone.utc); day = next((e['d'] for e in json.load(open(os.path.join(ROOT, 'data', 'seasons', 'nfl.json')))['events'] if e.get('k') == 'draft' and str(e['d']).startswith(str(y))), None)
    left = (datetime.date.fromisoformat(day) - now.date()).days if day else 999
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    if '--stale' in sys.argv and old.get('draft') == y and left > 10:
        age = (now.date() - datetime.date.fromisoformat(old['asof'][:10])).days
        if age < int(sys.argv[sys.argv.index('--stale') + 1]): print(f'{age} days old: kept'); return
    FRESH = True; src, dated = {}, {}
    for k, fn in (('dt', lambda: grades(y)[0]), ('wf', lambda: goals(y) if left <= 60 else {}), ('tbb', lambda: bigboard(y)), ('pfm', lambda: mania(y))):
        try: g = fn()
        except Exception as e: print(k, 'not read:', e); g = {}
        if k == 'wf': g = {t: wf_score(v) for t, v in g.items()}
        if k in ('dt', 'wf'): g = {ESPN.get(t, t): v for t, v in g.items()}
        if len(g) >= 28: src[k] = g; dated[k] = now.date().isoformat()
        elif old.get('draft') == y and (v := {t: d['by'][k] for t, d in old['teams'].items() if k in d['by']}): src[k] = v; dated[k] = old['read'].get(k)      # a page that did not load keeps its last read
        print(k, len(g), 'teams')
    if not src: raise SystemExit('no source read: kept the file on disk')
    T = merge(src); m = {}
    if 0 <= left <= 3:
        try: m = {k: ESPN.get(t, t) for k, t in mock(y).items()}
        except Exception as e: print('final mock not read:', e)
    n = log(T, y, now.strftime('%Y-%m-%dT%H:%M:%SZ'))
    json.dump(dict(asof=now.strftime('%Y-%m-%d'), draft=y, read=dated, teams=T, mock=m if len(m) >= 90 else {}), open(OUT, 'w'), indent=1); print(f'{len(T)} teams, {n} rows logged, final mock {len(m)}')


def _test():
    T = merge({'dt': {'TEN': {'CB': 1.0, 'QB': .2, 'S': 0.0}}, 'wf': {'TEN': {'CB': 1.0}}, 'pfm': {'TEN': {'WR': 1.0}}})
    assert T['TEN']['use'] == {'QB': .1, 'CB': 1.0} and T['TEN']['by']['pfm'] == {'WR': 1.0} and 'S' not in T['TEN']['by']['dt'], T
    assert merge({'pfm': {'TEN': {'WR': 1.0}}})['TEN']['use'] == {}      # nothing untested reaches the mocks
    assert norm("Marvin Harrison Jr.") == 'marvinharrison' and TEAM.match('Los Angeles Rams: x')[1] == 'Rams'
    if os.path.exists(OUT):
        d = json.load(open(OUT)); assert len(d['teams']) == 32 and all(0 <= v <= 1 for t in d['teams'].values() for v in t['use'].values()), 'nfl_needs_pub.json'
    print('nfl_needs_pub: ok')


if __name__ == '__main__': _test() if '--test' in sys.argv else main()
