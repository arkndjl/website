# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Accolades beyond the all-conference teams for the CFB FV candidate stage (Jan 1 2027; scripts/research/fv_honors_jan01/).
Read from Wikipedia's conference season articles ("<year> <conference> football season") and the national season
article ("<year> NCAA Division I FBS football season"), each section classed by its heading:
  potw   conference player of the week mentions (the weekly table; a player named in three weeks counts 3)
  pre    preseason honors: preseason all-conference (media, coaches), preseason All-America lists and award watch lists
  awd    conference individual season awards and the conference article's national award winners and finalists
  aam    the conference article's All-Americans section (every selector it lists)
  heis   Heisman voting points (national article), natl = national award winners (national article's award lists)
Names are kept with the conference they were listed under; scripts/cfb_fv_refit.mjs joins them on the shared name key
inside that conference-season (names.mjs key), so two players with one name in one conference are both dropped.
  python3 scripts/cfb_fv_honors.py [first] [last] -> scripts/.cache/fvrefit/honors.json
"""
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import names  # noqa: E402
from cfb_fv_extras import SEASON_ART, clean, resolver, teams, wiki  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'scripts', '.cache', 'fvrefit', 'honors.json')
NOTNAME = re.compile(r'football|award|trophy|conference|season|universit|stadium|bowl|team|player of|coach|list of|college|'
                     r'association|news|sports|espn|camp|foundation|media|poll|academic|america|club|league|state\b|'
                     r'network|journal|press|today|times|athletic\b|\d', re.I)
POS = r'(?:QB|RB|HB|FB|WR|TE|OL|OT|OG|G|T|C|IOL|DL|DE|DT|NT|EDGE|LB|OLB|ILB|MLB|CB|S|FS|SS|DB|NB|PK|K|P|LS|ATH|AP|KR|PR|RS|JACK|STAR|BUCK)'
PLAIN = re.compile(r"(?<![\w\[|])([A-Z][A-Za-z.'\-]+(?: (?:[A-Z][A-Za-z.'\-]+|de|De|Van|van|II|III|IV|Jr\.?|Sr\.?)){1,3})\s*,?\s+" + POS + r'\b')


def kind(path):
    h = ' / '.join(path).lower()
    if 'of the week' in h:
        return 'potw'
    if 'preseason' in h or 'watch list' in h:
        if re.search(r'recruit|poll|head coach|media days$', h) and not re.search(r'all|award|watch', h.split(' / ')[-1]):
            return None
        return 'pre'
    if re.search(r'all-academic|academic|attendance|draft|head coach|coaching|bowl|record|matchup|ranking|week|standing', h):
        return None
    if re.search(r'all-america', h):
        return 'aam'
    if re.search(r'individual|national award|award winner|finalist|semifinal|awards and honors$|postseason awards|season awards', h):
        return 'awd'
    return None


def people(text):
    """player names in a block of wikitext: linked names, then unlinked names written before a position"""
    out = []
    for m in re.finditer(r'\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]', text):
        tgt, lab = m[1].strip(), (m[2] or m[1]).strip()
        if NOTNAME.search(tgt) or NOTNAME.search(lab):
            continue
        lab = re.sub(r'\s*\(.*?\)', '', clean(lab)).strip()
        if 2 <= len(lab.split()) <= 4:
            out.append(lab)
    plain = re.sub(r'\[\[[^\]]*\]\]', ' ', text)
    for m in PLAIN.finditer(plain):
        n = m[1].strip()
        if not NOTNAME.search(n):
            out.append(n)
    return out


def sections(t):
    path, buf, out = [], [], []
    for ln in t.split('\n'):
        m = re.match(r'^(=+)\s*(.*?)\s*\1\s*$', ln)
        if m:
            out.append((list(path), '\n'.join(buf)))
            buf = []
            lv = len(m[1]) - 2
            path = path[:max(0, lv)] + [re.sub(r'\W+', ' ', m[2]).strip().lower().replace('all ', 'all-')]
        else:
            buf.append(ln)
    out.append((list(path), '\n'.join(buf)))
    return out


def conf_page(S, cf):
    art = SEASON_ART.get(cf)
    t = wiki(f'{S} {art} football season') if art else ''
    C = collections.defaultdict(lambda: collections.Counter())
    for path, body in sections(t or ''):
        k = kind(path)
        if not k:
            continue
        for n in people(body):
            C[names.key(n)][k] += 1
            C[names.key(n)]['_n'] = n
    return C


def national(S, res):
    t = wiki(f'{S} NCAA Division I FBS football season') or ''
    heis, natl = [], collections.Counter()
    sec = dict((' / '.join(p), b) for p, b in sections(t))
    hv = next((b for p, b in sec.items() if 'heisman' in p), '')
    for row in hv.split('|-'):
        c = [clean(x).strip(" '") for x in re.split(r'\|\||\n\|', row) if x.strip()]
        if len(c) >= 7 and re.sub(r'\D', '', c[-1]):
            n, sch = re.sub(r'\s*\(.*?\)', '', c[0]).strip(), res(c[1])
            if sch:
                heis.append({'name': n, 'team': sch, 'pts': int(re.sub(r'\D', '', c[-1]))})
    for p, b in sec.items():
        if 'awards and honors' in p and 'heisman' not in p and 'coach' not in p and 'all-america' not in p:
            for ln in b.split('\n'):
                m = re.match(r"\*\s*\[\[[^\]]*\]\][^:]*:\s*(.+)$", ln)
                if not m:
                    continue
                parts = [clean(x).strip() for x in re.sub(r'<ref.*', '', m[1]).split(',')]
                if len(parts) >= 2:
                    sch = res(parts[-1])
                    if sch:
                        natl[(re.sub(r'\s*\(.*?\)', '', parts[0]).strip(), sch)] += 1
    return heis, [{'name': n, 'team': s, 'n': k} for (n, s), k in natl.items()]


if __name__ == '__main__':
    lo, hi = (int(x) for x in (sys.argv[1:3] if len(sys.argv) > 2 else (2017, 2022)))
    out = json.load(open(OUT)) if os.path.exists(OUT) else {}
    for S in range(lo, hi + 1):
        _, CF = teams(S)
        ment = []
        for cf in sorted({c for c in CF.values() if c}):
            C = conf_page(S, cf)
            for k, c in C.items():
                ment.append({'key': k, 'name': c['_n'], 'conf': cf, **{x: c[x] for x in ('potw', 'pre', 'awd', 'aam') if c[x]}})
        heis, natl = national(S, resolver(list(CF)))
        out[str(S)] = {'teamConf': CF, 'ment': ment, 'heis': heis, 'natl': natl}
        cnt = collections.Counter()
        for m in ment:
            for x in ('potw', 'pre', 'awd', 'aam'):
                cnt[x] += m.get(x, 0) > 0
        print(S, 'names', len(ment), dict(cnt), collections.Counter(m['conf'] for m in ment if m.get('potw')).most_common(),
              'heisman', len(heis), 'natl', len(natl), flush=True)
    json.dump(out, open(OUT, 'w'))
