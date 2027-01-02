#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""One id a tennis player (scripts/tennis_data.py, tennis_ta.py, tennis_wta.py). The archive itself holds some players
twice (Jakub Mensik a210150 / a210084, the same name and birthday: no rank on the board, since a name that finds two
players gives neither), and the sources after it spell names their own way (Irene Burillo / Irene Burillo Escorihuela,
"Dedura D." / Diego Dedura Palomero), which opened a second, empty player at the starting rating.

    python3 scripts/tennis_ids.py --test
"""
import difflib
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import names  # noqa: E402

EAST = {'CHN', 'TPE', 'HKG', 'KOR', 'PRK', 'MAC', 'TWN'}


def dob_of(b):
    """a bio's birthday as yyyymmdd, None when it is missing or not a date"""
    try:
        d = int(b.get('dob') or 0)
    except (TypeError, ValueError):
        return None
    return d if 19000101 <= d <= 21000000 and 1 <= d // 100 % 100 <= 12 and 1 <= d % 100 <= 31 else None


def words(n):
    return names.key(n or '').split()


def near(a, b, lim):
    return difflib.SequenceMatcher(None, a, b).ratio() >= lim


def variant(a, b):
    """two full names that share a birthday: the same player spelled differently? First names have to agree (twins
    share the birthday and the surname), and so does every other word of the shorter name"""
    a, b = words(a), words(b)
    if len(a) < 2 or len(b) < 2: return False
    if sorted(a) == sorted(b): return True
    if not (a[0] == b[0] or near(a[0], b[0], .8)): return False
    a, b = sorted((a[1:], b[1:]), key=len)            # every word of the shorter name in the longer one (Jia Jing Lu and
    return all(any(x == y or (min(len(x), len(y)) >= 5 and near(x, y, .8)) for y in b) for x in a)   # Jia Xiang Lu: twins)


def same(a, b):
    """two bios of one tour: the same player?"""
    da, db = dob_of(a), dob_of(b)
    if da and da == db: return variant(a.get('n'), b.get('n'))
    if not a.get('ioc') or a.get('ioc') != b.get('ioc'): return False
    wa, wb = words(a.get('n')), words(b.get('n'))
    if len(wa) < 2 or len(wb) < 2: return False
    if not da or not db:                               # a birthday missing: the full name, or all of one inside the other
        return wa == wb or (a['ioc'] not in EAST and wa[0] == wb[0] and wa[-1] == wb[-1] and (Counter(wa) <= Counter(wb) or Counter(wb) <= Counter(wa)))
    if wa != wb or a['ioc'] in EAST: return False
    x, y = str(da), str(db)
    return x[:4] == y[:4] or sum(p != q for p, q in zip(x, y)) == 1      # another day that year, or one digit off


def buckets(bios):
    """ids that could be one player: same tour and birthday, or same tour, country, first and last word"""
    out = {}
    for pid, b in bios.items():
        w = words(b.get('n'))
        if len(w) < 2: continue
        d = dob_of(b)
        if d: out.setdefault((pid[0], d), []).append(pid)
        if b.get('ioc'): out.setdefault((pid[0], b['ioc'], w[0], w[-1]), []).append(pid)
    return [v for v in out.values() if len(v) > 1]


def merge_archive(rows, bios, gap=30000):
    """the archive's own doubles: {id dropped: id kept}, the kept one has more matches. Beside the same birthday, a pair
    with a birthday missing needs seasons that meet (gap, yyyymmdd) and no week in which both played in two places.
    Rows and bios are changed in place"""
    n, first, last = {}, {}, {}
    cand = {p for v in buckets(bios) for p in v}
    wk = {}
    for r in rows:
        for p in (r[7], r[8]):
            if p in cand:
                n[p] = n.get(p, 0) + 1
                first.setdefault(p, r[0]); last[p] = max(last.get(p, 0), r[0]); first[p] = min(first[p], r[0])
                wk.setdefault(p, {}).setdefault(r[0], set()).add(r[6])
    alias = {}

    def root(p):
        while p in alias: p = alias[p]
        return p
    for v in buckets(bios):
        for i, a in enumerate(v):
            for b in v[i + 1:]:
                a_, b_ = root(a), root(b)
                if a_ == b_ or not same(bios[a], bios[b]): continue
                if len(v) > 2 and words(bios[a]['n']) != words(bios[b]['n']) and not (dob_of(bios[a]) and dob_of(bios[a]) == dob_of(bios[b])):
                    continue                           # a third player of that first and last name: too common to call
                if dob_of(bios[a]) != dob_of(bios[b]) or not dob_of(bios[a]):
                    if a not in n or b not in n: continue
                    if first[a] - last[b] > gap or first[b] - last[a] > gap: continue
                    if any(d in wk[b] and wk[a][d] != wk[b][d] for d in wk[a]): continue
                elif words(bios[a]['n']) != words(bios[b]['n']) and \
                        any(d in wk.get(b, {}) and wk[a][d] != wk[b][d] for d in wk.get(a, {})): continue
                keep, drop = (a_, b_) if (n.get(a_, 0), a_) >= (n.get(b_, 0), b_) else (b_, a_)
                alias[drop] = keep
    alias = {p: root(p) for p in alias}
    for p, k in alias.items(): fold(bios, p, k)
    if alias:
        for r in rows:
            r[7] = alias.get(r[7], r[7]); r[8] = alias.get(r[8], r[8])
        rows[:] = [r for r in rows if r[7] != r[8]]
    return alias


def fold(bios, drop, keep):
    """drop's bio into keep's (only what keep lacks)"""
    b = bios.pop(drop, None) or {}
    k = bios.setdefault(keep, {})
    if not dob_of(k) and dob_of(b): k['dob'] = b['dob']
    for f in ('ioc', 'hand', 'ht', 'wd'):
        if not k.get(f) and b.get(f): k[f] = b[f]


def settle(rows, own, bios, key, known=None):
    """a committed store (rows by key, the bios only it knows) onto the ids in bios: a store id whose player is already
    there under another id is renamed, two store ids of one player become one, rows are keyed again (the same match
    under two ids falls together). known: {id dropped from the archive: id kept}. Returns (rows, own)"""
    alias = dict(known or {})
    pool = {p: b for p, b in bios.items() if p not in own}
    idx = {}

    def put(p, b):
        w = words(b.get('n'))
        if len(w) < 2: return
        if dob_of(b): idx.setdefault((p[0], dob_of(b)), []).append(p)
        if b.get('ioc'): idx.setdefault((p[0], b['ioc'], w[0], w[-1]), []).append(p)
    for p, b in pool.items(): put(p, b)
    left = {}
    # birthdays first: a store id with one is the better anchor for the same name without
    for p in sorted(own, key=lambda p: (dob_of(own[p]) is None, p)):
        b = own[p]
        if p in pool: continue
        w = words(b.get('n'))
        c = idx.get((p[0], dob_of(b)), []) if dob_of(b) else []
        hit = {q for q in c if same(b, pool[q])}
        if not hit and len(w) >= 2 and b.get('ioc'):
            hit = {q for q in idx.get((p[0], b['ioc'], w[0], w[-1]), []) if same(b, pool[q])}
        if len(hit) == 1:
            alias[p] = hit.pop()
        else:
            left[p] = b; pool[p] = b; put(p, b)
    for p in own:
        if p in alias: bios.pop(p, None)
    out = {}
    for r in rows.values():
        r[7] = alias.get(r[7], r[7]); r[8] = alias.get(r[8], r[8])
        if r[7] == r[8]: continue
        k = key(r)
        if k not in out or (r[10] and not out[k][10]): out[k] = r
    return out, left


def feed_find(name, ioc, age, day, pool):
    """the weekly feed's "Dedura D." (name already turned round: "D. Dedura") in pool ([(id, name words, ioc, birthday)]
    of one tour), for a name the shared matcher leaves. Every surname word on one side has to be in the other, the
    initials have to agree, and then one of: the age within .6 of a year; the same country; two initials that both
    agree; the only player of that surname. None unless exactly one player is left"""
    lead = []                                          # the initials in front ("C. Y.", "M.S."), then the surname
    rest = name.split()
    while rest and rest[0].endswith('.'): lead.append(rest.pop(0))
    ini = [names.key(x)[0] for x in re.split(r'[ .-]+', ' '.join(lead)) if names.key(x)]
    sur = {x for x in words(' '.join(rest)) if len(x) > 1}
    if not ini or not sur: return None
    fit = []
    for pid, bw, bioc, dob in pool:
        rest = set(bw[1:])
        if not (sur <= rest or (rest and rest <= sur)) or bw[0][0] != ini[0]: continue
        fit.append((pid, bw, bioc, dob))
    if not fit: return None
    when = day // 10000 + (day // 100 % 100 - 1) / 12 + (day % 100) / 365

    def years(dob): return when - (dob // 10000 + (dob // 100 % 100 - 1) / 12 + (dob % 100) / 365)
    if age:
        fit = [f for f in fit if not f[3] or abs(years(f[3]) - age) <= .6]
        c = [f for f in fit if f[3]]
        if len(c) == 1: return c[0][0]
        fit = c or fit
    c = [f for f in fit if ioc and f[2] == ioc]
    if len(c) == 1: return c[0][0]
    if c: fit = c
    if len(ini) >= 2:
        c = [f for f in fit if len(f[1]) > 2 and [x[0] for x in f[1]][:len(ini)] == ini]
        if len(c) == 1: return c[0][0]
    s = max(sur, key=len)
    if len(s) >= 6 and len(fit) == 1 and sum(1 for _, bw, _, _ in pool if s in bw[1:]) == 1: return fit[0][0]
    return None


def _test():
    B = lambda n, d=None, c='': {'n': n, 'dob': d, 'ioc': c}  # noqa: E731
    yes = [(B('Jakub Mensik', 20050901, 'CZE'), B('Jakub Mensik', 20050901, 'CZE')),
           (B('Irene Burillo', 19970510, 'ESP'), B('Irene Burillo Escorihuela', 19970510, 'ESP')),
           (B('Nadiia Kichenok', 19920720, 'UKR'), B('Nadiya Kichenok', 19920720, 'UKR')),
           (B('Julia Stusek', 20080630, 'GER'), B('Julia Stusek', 20080623, 'GER')),
           (B('Teah Chavez', 20051207, 'CAN'), B('Teah Chavez', 20051217, 'CAN')),
           (B('Jack Kennedy', 20080604, 'USA'), B('Jack Kennedy', None, 'USA')),
           (B('Indianna Spink', 2002107, 'GBR'), B('Indianna Spink', 20021007, 'GBR')),
           (B('Leyla Britez Risso', 20041104, 'PAR'), B('Leyla Fiorella Britez Risso', None, 'PAR'))]
    no = [(B('Aran Teixido Garcia', 20010117, 'ESP'), B('Ares Teixido Garcia', 20010117, 'ESP')),      # twins
          (B('Lyudmyla Kichenok', 19920720, 'UKR'), B('Nadiia Kichenok', 19920720, 'UKR')),
          (B('Karolina Pliskova', 19920321, 'CZE'), B('Kristyna Pliskova', 19920321, 'CZE')),
          (B('Jia Jing Lu', 19891118, 'CHN'), B('Jia Xiang Lu', 19891118, 'CHN')),
          (B('Maria Martinez Martinez', 19960401, 'ESP'), B('Maria Dolores Lopez Martinez', None, 'ESP')),
          (B('Yuka Matsumoto', 20020910, 'JPN'), B('Yuka Matsumoto', 19840330, 'JPN')),
          (B('Valentina Vargas', 20070420, 'ECU'), B('Valentina Vargas', 19970517, 'COL')),
          (B('Xin Li', None, 'CHN'), B('Xin Yu Li', 20010101, 'CHN'))]
    for a, b in yes: assert same(a, b) and same(b, a), (a, b)
    for a, b in no: assert not same(a, b) and not same(b, a), (a, b)
    P = [(p, words(n), c, d) for p, n, c, d in (
        ('a1', 'Diego Dedura Palomero', 'GER', 20080312), ('a2', 'Alex Martinez', 'ESP', 20010319), ('a3', 'Ayla Aksu', 'USA', 19960715),
        ('a4', 'Carol Young Suh Lee', 'POC', 20011221), ('a5', 'Sophie Williams', 'USA', 20040218), ('a6', 'Aliona Bolsova', 'ESP', 19971106),
        ('a7', 'Erin Lee', 'SGP', 20080416), ('a8', 'Sonja Zhiyenbayeva', 'GER', 20060702))]
    for q, want in ((('D. Dedura', 'GER', 18.2, 20260608), 'a1'), (('A. Martinez', 'VEN', 35.8, 20250610), None), (('A. Aksu', 'TUR', 30.0, 20260720), 'a3'),
                    (('C. Y. Lee', 'USA', None, 20261102), 'a4'), (('S. Williams', 'USA', 44.8, 20260629), None),
                    (('A. Bolsova Zadoinov', 'ESP', 27.5, 20250519), 'a6'), (('A. Lee', '', None, 20250616), None),
                    (('S. Zhiyenbayeva', 'KAZ', None, 20260922), 'a8')):
        assert feed_find(*q, P) == want, (q, feed_find(*q, P))
    bios = {'w1': B('Irene Burillo Escorihuela', 19970510, 'ESP'), 'w9': B('Ipek Oz', 19990530, 'TUR')}
    own = {'wtax': B('Irene Burillo', 19970510, 'ESP'), 'wtay': B('Anna Dvorackova', None, 'CZE'), 'wtaz': B('Anna Dvorackova', 20081022, 'CZE')}
    bios.update(own)
    r = lambda w, l: [20260713, 'wta', 'S', 'C', 'R16', 3, 't', w, l, '6-1 6-1', None, None]  # noqa: E731
    rows = {i: r(*x) for i, x in enumerate((('wtax', 'w9'), ('w1', 'w9'), ('wtay', 'w9'), ('wtaz', 'w9')))}
    out, left = settle(rows, own, bios, lambda r: (r[0], r[4], *sorted((r[7], r[8]))))
    assert len(out) == 2 and set(left) == {'wtaz'} and 'wtax' not in bios, (out, left)
    rows = [[20260101, 'atp', 'D', 'H', 'RR', 3, 'x', 'a210084', 'a9', '6-1 6-1'], [20260201, 'atp', 'A', 'H', 'F', 3, 'y', 'a210150', 'a9', '6-1 6-1'],
            [20260301, 'atp', 'A', 'H', 'F', 3, 'z', 'a210150', 'a9', '6-1 6-1']]
    b = {'a210084': B('Jakub Mensik', 20050901, 'CZE'), 'a210150': B('Jakub Mensik', 20050901, 'CZE'), 'a9': B('X Y', 19990101, 'FRA')}
    assert merge_archive(rows, b) == {'a210084': 'a210150'} and rows[0][7] == 'a210150' and 'a210084' not in b
    print('tennis_ids: ok')


if __name__ == '__main__':
    _test()
