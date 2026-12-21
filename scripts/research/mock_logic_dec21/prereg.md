# NFL mock draft logic, Dec 21 2026: preregistration

Written before any test below was run. Every test is reported, pass or fail. The predictive mock first; a change that is
about the draft itself (its order, its slots) goes to all three mocks.

Already tested and not redone: positional value on final boards, need weights and forms, team tendencies, repeat round 1
positions, awards / age / athletic / conference / movement / grade on final and winter boards, a refit curve on fall
boards, a QB shift, who trades up and for whom, free agent money, DraftTek as a consensus board.

## C. Compensatory picks

The live order is seven rounds of 32 with no compensatory picks (224 slots against 255 to 262 real ones), so nobody owns
the 32 extra picks and every pick after the third round sits too early. Rule (the CBA's, simplified): free agents who
signed elsewhere as unrestricted free agents (OverTheCap contract history, type UFA, through nflverse), valued by a
year; each team's losses are cancelled by its gains, highest first, a gain cancelling the highest remaining loss in the
same round, else the highest one below, else the lowest above; at most four a team, 32 in all, the best by value kept;
the round from the value's percentile among all players under contract. Settings (the round cuts and the qualifying line)
are fit on the drafts other than the one scored.

- Drafts 2020-26, the picks marked compensatory on Wikipedia's draft pages, each under the team it was awarded to.
- Score: Brier over the 32 teams x rounds 3-7 count of comp picks (squared error of the projected count), against (a) no
  comp picks, the live mock, and (b) every team at the league's average count a round. Also the mean absolute error of the
  overall slot of every regular pick in rounds 4-7.
- Ships if it beats (a) and (b) on squared error at t >= 2 by draft (7 drafts) and in at least 6 of 7.

## W. Winter boards (Dec 10 to Feb 28): ln pick beyond the board rank

Now until the combine the mock reads winter boards through a curve fit on final ones. PFF's latest board in the window,
2020-26, declared players, ranks 1-200, loss = squared error of ln(pick), undrafted 290, leave one draft out.

1. `curve` the curve refit on winter boards (against the live BOARD_PICK)
2. `pos` position group, ridge-shrunk (penalty chosen inside the training drafts)
3. `size` height and weight z against the drafted at his position (combine file)
4. `under` underclassman
5. `depth` how many players at his position rank ahead of him, ln, past what his rank implies
6. `ped` 247 composite recruit grade (HS ARK stars pack), z, missing = 0

Holm over the six, t by draft >= 2 and more than half the drafts.

## P. Pick step: conditional logit on real picks, rounds 1-3, DraftTek finals 2020-25

Base = the live utility (ln xPick, need .45, set-QB block, QB premium, dup, repeat round 1). Leave one draft out, gain in
log likelihood a pick, t clustered by draft.

1. `fall` max(0, ln pick - ln xPick): a player who has fallen past his slot (what the league knows and the board does not)
2. `reachcap` the same slope split: players ranked after the pick against before it
3. `local` college within 150 miles of the team
4. `school` the team drafted from his college in the last three drafts
5. `needprem` need x premium position (QB, OT, EDGE, CB, WR) in round 1
6. `needround` need x ln pick
7. `second` the best player left at his position is still there (the gap in ln xPick to the next one at his position)

Holm over the seven.

## D. One run or the simulations

The headline mock is one run in which every team takes its best utility. The alternative is the assignment of players to
the first-round slots that has the highest expected number of hits over the mock's own simulations (Hungarian method on
P(player goes to this team)). Real order, DraftTek finals 2020-25 and PFF winter boards.

- Score a draft: players named in round 1 who went in round 1, plus players matched to their team (the Huddle Report's
  scoring: one point each), and the exact slot.
- Ships if the total is better at t >= 2 by draft-board over the two board sets and not worse on either.

## T. Where trades land

Calibration, no gate of its own: the live mock over 40 simulated orders, round 1 trade-ups by slot (1-5, 6-10, 11-20,
21-32) against 2015-26, draft-day and earlier deals together. The four bands' real rates are first tested against one
flat rate a slot (likelihood ratio, leave one draft out). If the bands beat the flat rate or the mock's count in a band is
more than twice the real one, the trade bar is set by band the way it is now set by round.

## Addendum, same day, written after P ran and before S and T

`reachcap` passed (t 2.59, 5 of 6, Holm .034; over all seven rounds t 3.29). Replayed as one run it ties the mock without it on
every measure (reach.json), so its use is in the chances: the simulated drafts behind P(round 1), the pick range and the
likeliest team.

### S. The simulated drafts with the reach term

DraftTek finals 2020-25, rounds 1-3 forward from the board, 200 runs, board shock sp in {.35, .5}, pick noise k in {.5, .75, 1}
times the fitted scale by round. Settings picked leaving one draft out for both forms, the live one (sp .5, k .5) beside them.
Score: log loss of (round 1, rounds 2-3, later) for the top 200, plus log loss of the team for the players taken in rounds
1-3. Ships in the simulations if the sum is better than the live settings at t >= 2 by draft and in at least 5 of 6. The one
run takes the term too if the gate above holds and no replay measure is worse at t <= -2.

## What ran after the first look (Dec 21 2026)

- C. The first run of the compensatory rule lost to no picks at all (squared error 363 against 337): the shares were read on every
  contract on file, street deals in season too, and a deal traded later was counted twice. The rule was put back to the CBA's
  (shares of the league's players, a deal once) and run again. The numbers in comp.json are from the second run.
- QB waiver (qbtop.py), not registered. The live QB premium was fit with no reach term in the utilities, and with one in, half of it
  was taken back (QBs in the top five of the mock fell from 1.04 to .92 a draft against 1.53 in history). Two ways to put it back were
  fit leaving one draft out: a larger premium (t 2.55 with the reach term, eleven board sets) and the reach forgiven a team that
  needs a quarterback (t 2.72, 9 of 11). The second is live, at 1.5 on final boards and 3 from winter on, half of what the winter
  boards ask for. The 2027 draft is its first one out of sample (retest nfl_mock_reach_size).
- T. The real bands did not beat a flat rate a slot (t -.8), and the mock's 1-5 band was 2.5 times the real one, so the bar was set
  by band under the rule above. One number did it, .25 less from pick 21 on. Over 24 orders the four bands read .75 / 1.83 / 1.21 /
  2.38 on predictive (real .67 / 1.0 / 1.25 / 2.5). Picks 6-10 still run high.
- QB_TRADE was resized from .45 to .15 on the same orders: QBs in the top five 1.63 a draft and 31% of them by trade, against 1.53
  and 27%.
- S. Round 1 alone is a tie with the curve behind Draft% (log loss .0851 against .0834, mock_noise_backtest.py); what the reach term
  adds in the simulations is the round and the team.
