# QBs go higher than the mock has them (Dec 18 2026)

Bengal's point from Dec 17: quarterbacks go higher in real drafts than the NFL mock (cfb_teams.mjs) puts them. The mock
already carries the QB premium at the top (QB_TOP x exp(-(pick - 1) / 4) for a QB-needy team, PR #626, the `need x top`
term of scripts/nfl_qb_premium.py), so the question is whether QBs still go higher than that.

Base: the live form, `need x top` on the board slot, the need weight .45 and the set-QB block .8.
Terms, each added alone to the base and fit leaving one draft out on the same real picks (round 1, each pick a
conditional logit choice among the declared players still on the board):

- H1 `qb`: a flat QB shift for every team (QBs as a group outrun their board rank).
- H2 `qb x top`: QB x exp(-(pick - 1) / 4) for every team, need or not (the need rule misses teams that still pay up).
- H3 `need x qb`: QB x need with no decay (a QB-needy team reaches for one anywhere in round 1).

Boards: PFF fall (2021-25), winter (2020-25), final (2020-26) and DraftTek finals (2020-25), the four sets of the
Oct 31 test. Measure: held-out log likelihood a round-1 pick against the base, paired by pick.

Gate (fixed before the run): a term ships when the pick-pooled t over the four board sets is 2 or more after Holm over
the three terms (2.39 for the best), it is better on at least three of the four sets, and no set is worse past t -1.
A pass goes into the mock the way the base term does (predictive in full, blend at half, conviction none).
Otherwise nothing ships and the terms go to data/retests.json for the 2027 boards.

## Part 2: trades into the top five (Noah, Dec 18, after part 1 ran)

Noah: teams trade up into the top 3-5 for a QB, and a team up there that is not taking a QB trades down. The Dec 7
audit tested a QB taken at any round 1-2 pick (t .51, retest `nfl_trade_who_where`); this narrows it to the top five.
Data and base as that audit (scripts/research/mocks_dec07/trades.py: nflverse trades 2010-26, draft-day deals, the
holder before draft day), leave one draft out, gains in held-out log likelihood clustered by draft.

Which picks are moved up to (logit over every pick; base = round dummies, ln pick within the round and a top-five
dummy, so a term cannot pass on the top five's own trade rate):
- T1 `qb5`: a QB was taken at a top-five pick.
- T2 `noneed5`: the pre-draft-day holder of a top-five pick had no QB need (the need rule of nfl_qb_premium.py).
- T3 `swap5`: both, a holder with no QB need and a QB taken there.

Who moves up (conditional logit over the teams in the trade window, base ln gap and division), trade-ups to picks 1-10:
- T4 `qbneed`: the team's QB need, times a QB taken at the pick.

Gate as Dec 7: draft-clustered t >= 2 after Holm over the four, and more than half the drafts better. A pass enters the
mock's trade step (`net` in cfb_teams.mjs) and is sized there against history; otherwise retest `nfl_mock_qb_trades`.

## Part 3: the whole offseason (added after part 2, before running it)

Part 2 read only draft-day deals, and six of the seven QBs taken at a top-five pick after a trade up since 2010 were
traded for in March or April before the draft (Wentz, Goff, Darnold, Lance, Bryce Young, Griffin). Part 3 reruns T1 and
T2 with every trade of a draft's pick from January 1 to the draft, the holder being the team that held the pick on
January 1. Same base, gate and Holm (over these two).
