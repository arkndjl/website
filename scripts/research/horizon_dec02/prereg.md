# Horizon: does a game months away deserve tonight's price?

Written Dec 2 2026, after the tune-season curves (`horizon.py --curves`) and before any held-out season was read.

## Question

The team files (`static/data/teams/<sport>.json`) price every game left on the schedule with today's rating gap at one
game's error. A team in April is not the team it is in December (injuries, trades, form, the rating's own error), so a
far game should be priced closer to even than tonight's.

## Data

`scripts/data/games_wf/<sport>.json.gz`: each model's walk-forward margin and the result, every game since 2015 (NBA,
NFL), 2016 (CBB) or 2017 (NHL, CFB). The season in play (2026-27) is the lockbox and is left out.

## Method

1. At a checkpoint day T inside a season, the model's rating is read back from its own margins over the window before T
   (ridge on `m = r_home - r_away + c (1 - neutral)`; window 21 days NBA and NHL, 28 CBB, 35 NFL and CFB). Checkpoints
   every 14 days (7 for football).
2. Every later game of that season is priced from T with that gap: today's price, what the team files do now.
3. The read-back is a noisy copy of the rating, so its slope on results inside a week is not 1. That level is fit on the
   tune seasons (days 1 to 7) and applied to both prices, so the test is about days ahead and nothing else.
4. Horizon price: the gap keeps `b(h) = floor + (1 - floor) 2^(-h / tau)` of itself h days out, and one game's error
   grows as `sd(h)^2 = sd0^2 (1 + k (1 - b^2))`. `tau`, `floor` and `k` are fit on the tune seasons only (grid in `fit()`).

Amendment (Dec 2, after the first held-out read): NBA's same-day miss grew from 12.3 points in the tune seasons to 15.0
held out, so today's price was overconfident at every distance and any shrink passed (t -5.4 on a .0004 gain). The
held-out seasons now take their own level and same-day miss from their games inside a week, for both prices. That only
makes the gate harder for the horizon price. `tau`, `floor` and `k` still come from the tune seasons.

## Split

Tune: NBA 2015-21, NHL 2017-21, CBB 2016-21, NFL 2015-20, CFB 2017-21. Held out: every later finished season.

## Gate

Held-out games 15 or more days ahead. Win-chance log loss of the horizon price against today's price, t from clusters
of one season and checkpoint (a game priced from ten checkpoints is not ten games). Ships for a sport at t <= -2.
Margin MSE is reported beside it and decides nothing. A sport that fails keeps today's price and goes in
`data/retests.json`.

## What ships

`horizon()` in `scripts/team_detail.py` reads `data/horizon_research.json` and applies `b(h)` to the margin and the
matching shrink to the win chance of every game left, by days from the file's date. The game pages (tonight's games)
and the season sims are not touched: the sims already draw a rating error of their own.

## Result (Dec 2)

Held out, games 15+ days ahead, log loss today's price to the horizon price: CBB .5812 to .5803 (t -5.97), CFB .6276 to
.6224 (t -2.84), NFL .6508 to .6502 (t -1.82), NBA .6377 to .6376 (t -1.06), NHL .6629 to .6660 (t 8.57). CBB and CFB
ship; NFL, NBA and NHL stay flat and are in data/retests.json.
