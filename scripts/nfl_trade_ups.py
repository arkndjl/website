# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Trade-ups for a draft, on draft day and in the months before it (nflverse trades.csv).

The mock's trade backtests read the draft's three days alone until Dec 18 2026, which left out the picks moved up to in
March and April (the Rams to 1 and the Eagles to 2 in 2016, the Jets to 3 in 2018, the 49ers to 3 in 2021, the
Panthers to 1 in 2023). `ups(R, y0, y1)` returns every trade-up for the drafts y0..y1 from January 1 of the draft
year through the draft, each tagged `when` = "day" (one of the draft's three days) or "pre" (before them).

A trade-up is a deal between two teams in which the team that receives the deal's earliest pick of that draft also
sends a pick of that draft. On draft day every such deal counts, as it always has. Before the draft most deals with a
pick on each side are a veteran sold for picks with a late pick thrown back (Diggs, Cooks, Frank Clark), so a deal
with a veteran in it counts only in round 1 and only when the team moving up sends him along with at least as many
picks as it gets (`vet`: DJ Moore and the picks for 1 in 2023, Cordy Glenn and 21 for 12 in 2018); pick-for-pick
deals all count. `out` is the days from the deal to the draft's first day.
"""
import collections, datetime


def draft_days(R, y0, y1):
    """the draft's three days: the three April / May dates with the most deals in picks of that draft"""
    n = collections.Counter((r['season'], r['trade_date']) for r in R
                            if r['pick_season'] == r['season'] and r['pick_number'] and r['trade_date'][5:7] in ('04', '05'))
    return {s: set(sorted([d for (y, d) in n if y == str(s)], key=lambda d: -n[(str(s), d)])[:3]) for s in range(y0, y1 + 1)}


def ups(R, y0, y1, team=lambda t: t):
    days = draft_days(R, y0, y1)
    deals = collections.defaultdict(list)
    for r in R:
        s = int(r['season'])
        if s in days and days[s] and f'{s}-01-01' <= r['trade_date'] <= max(days[s]):
            deals[r['trade_id']].append(r)
    out = []
    for rs in deals.values():
        s = int(rs[0]['season'])
        if len({r['gave'] for r in rs} | {r['received'] for r in rs}) != 2:
            continue
        cur = [(int(r['pick_number']), team(r['received']), team(r['gave'])) for r in rs if r['pick_season'] == str(s) and r['pick_number']]
        if not cur:
            continue
        b, U, D = min(cur)
        sent = sorted(p for p, rec, g in cur if g == U)
        if not sent:
            continue
        when = 'day' if rs[0]['trade_date'] in days[s] else 'pre'
        vet = any(not r['pick_season'] for r in rs)
        if when == 'pre' and vet and (b > 32 or any(not r['pick_season'] and team(r['gave']) == D for r in rs)
                                      or sum(bool(r['pick_season']) and team(r['gave']) == U for r in rs) < sum(bool(r['pick_season']) and team(r['gave']) == D for r in rs)):
            continue
        out.append(dict(s=s, date=rs[0]['trade_date'], when=when, out=max(0, (datetime.date.fromisoformat(min(days[s])) - datetime.date.fromisoformat(rs[0]['trade_date'])).days), pick=b, rd=min(1 + (b - 1) // 32, 7), up=U, down=D, a=sent[0],
                        gap=sent[0] - b, cur=len(sent), vet=vet,
                        fut=[int(r['pick_round']) for r in rs if team(r['gave']) == U and r['pick_season'] and r['pick_season'] != str(s) and r['pick_round']]))
    return out


if __name__ == '__main__':
    import csv, os
    R = list(csv.DictReader(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.cache', 'draft', 'trades.csv'))))
    for u in sorted(ups(R, 2010, 2026), key=lambda u: (u['s'], u['pick'])):
        if u['when'] == 'pre':
            print(u['s'], u['date'], u['up'], 'to', u['pick'], 'from', u['a'], 'future', u['fut'], 'veteran' if u['vet'] else '')
