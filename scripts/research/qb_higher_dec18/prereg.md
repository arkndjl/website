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
