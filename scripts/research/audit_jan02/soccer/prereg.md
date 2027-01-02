# Soccer, January 2 2027: written before any score was read

## 1. The injury term on three seasons of value (`inj_value.py`)

The term prices a missing player at last season's GAR a 90 (0.05 when he has none), so a player who missed last season,
or played 300 minutes of it, is priced on noise or on nobody. The arm prices him at GAR a 90 over the last three
seasons, weights 5 / 4 / 3 on minutes, with K minutes of the same 0.05 added.

- Rows, ratings and the other weights as shipped (`soccer_games.add_inj` and `params()`), through 2025-26 only.
- K in 450, 900, 1800 and the term's weight in .35 (shipped), .5, .7: the pick is the lowest log loss on tune (2013-22).
- Read once on the held seasons 2022-23 to 2025-26 against the shipped term, at its shipped weight, t clustered by day.
- Ships at t <= -2.45 (data/gate_bar_research.json) with a tune gain. The shipped weight was fit on the shipped value, so
  the shipped value is also shown at .5 and .7 on tune.

## 2. Ties on points (`ties.py`): a rule, no gate

Every final table ESPN holds from 2011-12 to 2025-26: the pairs level on points where head to head and goal difference
(wins and goal difference in MLS) put a different club first, and which one the official table had.
