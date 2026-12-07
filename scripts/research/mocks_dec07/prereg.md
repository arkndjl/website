# Mock draft, projected trade and UDFA audit, Dec 7 2026: preregistration

Written before any test below was run. Every test listed here is reported, pass or fail.

## What the audit found untested

- NFL UDFA signings (`mockDraftOnce` in scripts/cfb_teams.mjs): the team is the biggest need left at his room less a
  crowd charge. The comment says it was never backtested, because the contracts file stopped in 2022. The nflverse
  contracts file now runs through 2026 and holds every undrafted rookie's first deal with the team and the guarantee.
- NFL projected trades: the count by round, the jump, the pieces and the in-division rate are calibrated to real
  trade-ups. Who moves up (beyond the gap and the division) and which picks get moved up to were never tested.
- Hockey mock: no Trade% on picks (the NBA mock has one since Nov 26), no need term. NBA and hockey: positional need
  was never tested (the NFL need term is live).
- Already tested and not redone: NBA trade partner and the NBA pick value chart (Nov 26, failed), NBA UDFA team
  (Nov 26, failed), NFL need variants, tendencies, QB demand, repeat positions (Oct 14 to Nov 9), the Nov 23 driver
  search (prereg in scripts/research/mocks_nov23), NBA and NHL repeat positions (Nov 9, none).

## Common rules

- Out of sample: leave one draft out. Score = held-out log likelihood a row (conditional logit over the choice set, or
  a binary logit), paired t on the row gains against the base, clustered by draft where rows share a draft.
- Pass = t >= 2 on the held-out gain, more than half of the held-out drafts better, and Holm at .05 inside the family.
- A passing term ships only where the live mock has the input before the draft. A failed or deferred test with a
  later look goes in data/retests.json.

## U: NFL UDFA team (udfa.py)

Universe: undrafted rookies with a three-year first deal in their draft year, 2017-25 (nflverse contracts from
OverTheCap), K / P / LS out. Choice set: the 32 teams. Base: uniform (1 / 32).

1. `need` the live rule's need at his room after the draft's picks filled it, rebuilt as draft_replay7.py rebuilds
   it (roster of the season before, draft capital on a rookie deal, pay against the top of the position).
2. `dr` players the team drafted at his position group this draft (the live crowd charge).
3. `npk` ln of the picks the team made in this draft.
4. `hab` the team's share of all UDFA deals in the three drafts before (ln, shrunk by 30 deals at the league rate).
5. `local` his college within 150 miles of the team (FBS schools, data/cfb_venues.json; others 0).
6. `habpos` the team's UDFA deals at his position group in the three drafts before, against the league rate.
7. `gtd` (second universe) the guarantee: among UDFAs, ln(1 + guarantee) on the same terms, to see whether need and
   crowd matter more for the priority signings the mock lists (top 32 left). Reported, not a ship gate.

The live rule itself (argmax of need - .25 crowd) is scored as top-1 and top-3 hits against 1 / 32 and 3 / 32 on the
players who would have made the list: the 32 undrafted with the largest guarantee each year.

Ship: the passing terms as the UDFA team utility with their fitted weights (one joint fit), need kept only if it
passes. Family U = 6 tests.

## T: NFL trade-ups (trades.py)

Real draft-day trade-ups 2010-26 (nflverse trades, as scripts/nfl_trade_history.py reads them).

Who moves up (conditional logit; a row = one real trade-up to pick b; choice set = the teams holding a pick within
the mock's TRADE_WINDOW after b before draft day; base = ln gap and same division):
1. `npk` ln picks the team holds in this draft before draft day.
2. `extra` picks it holds in this round and the next two beyond one a round.
3. `habup` its draft-day trade-ups in the three drafts before.
4. `coachnew` a head coach in his first season with the team (games.csv).

Which pick is moved up to (binary logit over every pick; base = round dummies and ln pick within the round):
5. `qb` a QB was taken with the pick (rounds 1-2).
6. `prem` a QB, OT, EDGE, WR or CB was taken (rounds 1-2).
7. `day` the first four picks of round 2 or of round 4 (the picks teams sleep on).
8. `endr1` picks 27-32 (the fifth-year option).

Family T = 8 tests. Ship: a passing term enters the mock's trade `net` and is sized, as TRADE_SHAPE was, until the
mock's share over simulated orders (scripts/mock_trade_calib.mjs) matches history.

## H: Trade% on hockey picks (nhl_trades.py), the NBA port

Universe: NHL draft picks in rounds 1-2, 2008-26, traded on a draft day or not (Wikipedia draft pages, the dated
trade notes). Model as the NBA's (ln pick, ln pick squared, round 2, ln picks the holder has). Base: the flat rate.
Pass as above (one test). Ship: Trade% tags on the hockey predictive mock, top k a round as in cbb_mock.py.

## N: positional need in NBA and NHL picks (need.py), the NFL port

NBA first rounds 2010-26 and NHL first rounds 2010-26. A row = a pick; outcome = the position group taken (NBA G / F
/ C from the selections table, NHL F / D / G). Base: the league rate of each position at that pick range (leave one
draft out). Term: the team's minutes share at the position from players under 30 the season before (NBA: static
XPM seasons; NHL: site WAR seasons), z by season. Pass as above (2 tests, Holm over 2). Ship: only into a mock that
already has prospect positions and a pick rule to add it to; else it stays a finding.

## U round 2 (added Dec 7 after round 1 and before any of these ran)

Round 1: `dr` and `local` passed, `need` did not (coef .08, t -0.6), and the live rule's top-1 hit rate on the 32
largest guarantees a year was 2.8% against 3.1% by chance. Round 2 asks what else places a UDFA, each term beside
`dr` + `local`, same gate, Holm over these 6:

1. `depth` bodies at his room on the team's roster the season before (ACT, RES, INA, DEV), z by room and year.
2. `dr13` / 3. `dr47` the crowd split by capital: drafted at his group in rounds 1-3, and in rounds 4-7 (each beside
   `local` alone, against `dr` + `local`: does the split beat one count).
4. `lndist` ln(miles + 25) to his college, beside `local` (does distance matter past the 150-mile line).
5. `pipe` ln(1 + players from his college the team drafted or signed undrafted in the three drafts before).
6. `need0` the need before the draft's picks filled it (is it the fill that hides the need).

## W: the NFL need weight, on all six replay drafts (needw.py; added Dec 7 before it ran)

The contracts file used to stop in mid-2022, so the replay (scripts/draft_replay7.py) rebuilt needs for 2020-22 only.
It runs through 2026 now. Rerun on 2020-25, the live every-room need at .45 gave the team its real position less
often than a QB-only need (team7 .654 against .673) and a weight of .2 beat .45 in 5 of 6 drafts. The replay is an
argmax, so the weight is tested here as a likelihood.

Rows: real picks 2020-25, K / P / LS out, where the player taken is among the 60 best left on the DraftTek final
board (by the BOARD_PICK curve). Choice set: those 60. Utility: a x (-ln xPick) + w x need(team, room), the need
rebuilt as live and filled by the team's earlier real picks. Leave one draft out.
1. `need` against a alone (does need predict the pick at all).
2. the weight: NEED_W = w / a from each fold, against the live .45, with the held-out log-lik at .45 x a fixed.
3. by round: rounds 1-3 and rounds 4-7 fit apart.
Ship: if `need` passes (t >= 2 by draft, more than half the drafts), NEED_W moves to the fitted w / a when the held-out
log-lik beats the live weight's at t >= 2; if `need` fails, the weight is Noah's call (he asked for needs in the mock),
and the replay result goes in retests.
