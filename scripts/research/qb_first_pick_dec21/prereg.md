# The quarterback and a team's first of several first-round picks: preregistration (Dec 21 2026, Noah's question)

Written before the test was run. The idea: a team that will draft a quarterback and holds more than one first-round pick takes
him with the first of them, so the mock should not leave him for the second.

Which picks a team held: its real round 1 picks, less one it bought on draft day after its earlier pick (it did not hold that pick
yet when the earlier one was made), plus one it sold on draft day. A team that moved up into a pick before draft day held it.

## Count
Every first-round quarterback, 2000-26, by a team with two or more first-round picks: which of its picks he was, whether the pick
was held when its first was made, against the share a team would show if each of its picks were a quarterback at the rate of
single-pick teams with the same need at that slot.

## History (primary)
Every round 1 pick 2000-26 by a team that has not taken a quarterback yet in that round, logit of quarterback or not. Base:
need (the rule in scripts/nfl_qb_premium.py), ln pick, need x exp(-(pick - 1) / 4), quarterbacks gone so far. Terms, all for a team
with a quarterback need:

1. `contrast` +1 with another first-round pick still to come, -1 once one was spent on another position (the idea)
2. `first` the +1 side alone
3. `later` the -1 side alone (as a 0 / 1 flag; the idea wants it negative)

Leave one draft out, log likelihood gain a pick, t clustered by draft, Holm over the three.

## Boards
The same terms on a quarterback in the conditional logit of real round 1 picks, 2020-26, on the four board sets of
nfl_qb_premium.py, past need x top.

## Gate
Ships at the held-out size when `contrast` (or the side that passes) reads t >= 2 on the history with the sign the idea needs, and
the board sets pooled do not read under t -1. A fail goes to data/retests.json.
