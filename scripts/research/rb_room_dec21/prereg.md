# A back for a team that already has its back (Dec 21 2026, Noah: why would the Jets draft Jadan Baugh with Breece Hall and Braelon Allen)

Written before any of it was run.

The mock gives the Jets no running back need (.08, Hall at $15.5M through 2029), and takes Baugh at 19 as the best player left. No
need is the lowest a room can go: nothing marks a player down for a room with no place to play him, except a quarterback behind a set
starter. The same idea over every position failed (`need_invest_dec21`, `set`), but one back starts where three corners do, so
running back is asked alone. Allen is not read at all, since the need score looks at one starter there.

Position of each pick in rounds 1-3, 2013-26 (fourteen drafts), a choice among the twelve positions as in `need_invest_dec21/confirm.py`:
log share of the round's picks in the other drafts, need, first-round pick there one and two drafts back, already taken in this draft. Terms:

1. `rbset` running back in a room the need score calls filled, max(0, .4 - need) / .4
2. `rblead` running back when the lead back's quality is .7 or more (top pay or a high pick on his rookie deal, coming back)
3. `rb2` running back times the second back's quality
4. `oneset` term 1 at the three one-starter positions together (RB, TE, C)

Leave one draft out, t clustered by draft, Holm over the four. Ships when a term reads t >= 2 after Holm, wins at least 9 of 14 drafts
and has a negative sign, at the size fit beside the live utility on the 2020-25 final boards, as long as that size is negative too.
Counted beside it: running backs taken in rounds 1, 1-2 and 1-3 by teams with such a lead back, against the share of picks those teams held.

## Addendum, same evening, written after the run above and before the one below

Nothing passed. The paid-position rule already in the mock on Noah's call (`CALLS.invest`) counts free agents from other clubs and
last year's picks, and leaves out what a team paid to keep its own man, which is what the Jets did with Hall. Read once beside the
live utility (2020-25 final boards, rounds 1-3), not gated and told as such: `own`, a team's own veterans signed again the offseason
before (rookie deals left out), over the room's top pay a starting spot, and `both`, that on top of what the rule counts now.
