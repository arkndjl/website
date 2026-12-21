# Positions a team has already paid for, and the need score: preregistration (Dec 21 2026, Noah's question)

Written before the test was run. The case: the predictive mock gives Tennessee a cornerback (Leonard Moore) at 3 after it signed
Alontae Taylor and Cor'Dale Flott in March 2026. Its cornerback need is .27 on a 0-1 scale, among its lowest, so the pick is the board's.

Tested before and not redone: free agent money alone (scripts/research/fa_invest_dec17, rounds 1-3 t -0.52), a second-round pick
the draft before (t -2.4), need x ln pick, need x premium position, need weight (.45 kept), power means of the starters. Live
already: a first-round pick at the position one or two drafts back (REPEAT_LN). Draft capital with free agency, and the need
score's low end, have not been tested.

Real picks of rounds 1-3, DraftTek finals 2020-25, a conditional logit over the 60 best left, on the live utility (need .45, set
QB room, QB premium, repeats, a second player at a position, runs, the reach term 1.45). Terms, each for (draft, team, room), the
sign the idea needs being negative:

1. `inv` new-club free agent pay over the room's top pay, plus the draft value (1 - .13 ln pick, .15 at least) of every pick of
   rounds 1-3 spent at the room the draft before, per starting spot
2. `inv2` the same over the last two years, the older one at half
3. `set` a room the need score calls filled: max(0, .4 - need) / .4
4. `settop` `set` on the first ten picks alone
5. `locked` the share of the room's starting spots held by veterans at half the top pay or more, signed through at least the
   season after the draft

Leave one draft out, t clustered by draft, Holm over the five. Read again on round 1 alone and on PFF's winter boards (what the
mock reads from now to February); not gated.

Descriptive, for the top of the draft, where six drafts are few: 2012-26, picks 1-5, 1-10 and round 1 at a room with `inv` of .3 or
more, against the share of that range's picks at those positions.

Ships at the held-out size when a term reads t >= 2 after Holm, at least 4 of 6 drafts better, with a negative sign. Otherwise it
goes to data/retests.json and nothing on the mock changes.

## Addendum, same day, written after the run above and before the one below

Nothing passed the registered gate (`set` t 1.33 on final boards), but `set` read t 3.87 and 5 of 5 on the winter boards, the ones the
mock is reading now, which was not a gated read. It gets one confirmation on drafts no test here has used: 2013-19 and 2026, rounds
1-3. There is no board on file for most of them, so the choice is among the twelve positions a pick could be spent on: the log of the
position's share of that round's picks in the other drafts, the need score, a first-round pick there one or two drafts back, a pick
already spent there in this draft, and `set` on top. Rooms rebuilt by the same code from that season's roster and contracts. Leave one draft out.

`set` ships in the winter window only if it reads t >= 2 with a negative sign and wins at least 5 of the 8 drafts.
