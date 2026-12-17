# Free agent money at a position and the NFL mock's first three rounds (Dec 17 2026)

Written before any number below was run.

Question (from a draft analyst, passed on by Noah): the predictive mock has Tennessee take Leonard Moore (CB) at #2 a
year after the Titans signed Alontae Taylor (3 years, $58M) and Cor'Dale Flott (3 years, $45M). The need term already
counts that money (a starter's quality is his pay over the top of the position's market, fetchNflNeeds), and it rates
CB as no need for Tennessee; the pick is the board. Is there something past the need score, the way a first-round
pick at a position lowers the next first-round pick there by more than his draft capital implies (REPEAT_LN)?

Data: the Dec 7 harness (scripts/research/mocks_dec07/common.py, needw.py): real picks of 2020-25, each a choice
among the 60 best left on DraftTek's final board, base utility = a x (-ln xPick + .45 x need) with the need rebuilt
point in time from nflverse rosters and contracts and filled by each pick (the live mock's rule).

Terms, each for (draft Y, team, room), from nflverse historical_contracts: a deal signed with a new team (the player's
previous deal was with another club; rookie deals, re-signings and split-team rows are out), APY in 2026 cap dollars.
- fa1: the year before the draft (the offseason a December mock can see), sum of min(1, APY / top pay at the room)
  over those deals, per starting spot (Tennessee CB 2027: (.77 + .60) / 3 = .46)
- fa1big: 1 when that year brought at least one such deal at half the top pay or more
- fa2: fa1 for two years before the draft

Expected sign negative. Scored leave one draft out, held-out log likelihood a pick against the base.
Primary: rounds 1-3 (the rounds the repeat term covers). Gate: held-out gain above zero with the draft-clustered
t at 2 or more after Holm over the three terms, and at least 4 of 6 drafts better. Round 1 alone and all seven
rounds are reported, not gated. If nothing passes, nothing ships and the term goes in data/retests.json.

Also reported, descriptive: since 2012, first-round picks at a room that got new-team FA money of fa1 >= .3 the
offseason before, against the draft's position mix (the repeat_rate form of scripts/mock_roster_backtest.py).

Cross-sport: the NBA and NHL mocks carry no positional need term (round-one need failed there Dec 7, retest
nba_nhl_need_pick), so there is no need term for an FA term to sit on; the CFB page's mock is this NFL mock.
