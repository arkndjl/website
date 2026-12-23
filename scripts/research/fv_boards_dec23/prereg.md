# CFB FV: how the big boards are read (Dec 23 2026)

Written before any arm was scored. About 400 driver tests since October say the stats and the weights are used up, so this
looks at the other half of a top prospect's grade: the consensus rank, which takes half the weight on the board.

What the live board does in December: ranks are read as if they were final, on a map (data/fv_dist.json) fit on DraftTek's
final boards, at a weight set on two PFF boards; and a draft-eligible player none of the ten boards lists keeps the model's
grade untouched (Andrew Zock, Toledo EDGE, 63).

## Rows
`node scripts/cfb_fv_refit.mjs --dist2`: every FBS season 2019-23 at QB to LB with the model grade (`fm`), the final DraftTek
rank (`dt`) and the NFL outcome (AV a season on the common horizon, read as FV; drafts 2020-24, seasons through 2025). The
2026 season is the lockbox and is not read. Winter board: PFF's dated board nearest Dec 23 before each draft, October to February.
Classes are held out by the player's last college season; a player's rows stay together.

## Tests (one family of six, Holm)
Score: squared error of the headline (the mean of the outcome odds) against the outcome FV, paired by row, clustered by player.
- **R, rank by date.** ln final rank = a + b x ln winter rank, fit on the other drafts (all positions; a winter player missing
  from the final board counts at 600), then the usual map. Against the winter rank read as it stands. Rows on the winter board.
- **W, weight.** The board's weight in winter from {.2, .3, .4, .5, .6, .7, .85, 1}, picked on the other classes. Same rows.
- **S, fit as served.** The outcome odds fit on winter ranks instead of final ones. Same rows.
- **U, unlisted.** An eligible player (third year or later) on neither the winter board nor the top 400 of the final one has
  the part of his grade above F pulled in by k; k from {0, .25, .5, .75, 1}, F from {30, 40}, picked on the other classes, the
  odds refit on the changed grades. Rows: unlisted eligible players graded over 30.
- **O, odds by tier.** Slope and intercept on the logit of each tier's odds (30, 40, 50, 60), fit with the class held out inside
  each outer fold; pooled log loss over the four tiers on all rows (the retest `cfb_dist_odds_form`). The headline is not touched.
- **P, positions PFN never graded.** OL, CB and S offsets on a quadratic in ln final rank, every board player to rank 300 at all
  ten positions, drafts 2020-24. This is the one past read there is of those three groups.

## Gate
t >= 2 after Holm, better in at least 4 of 5 classes, and neither the rows graded 45 and up nor the top 32 a class worse. When
two of R, W and S pass, the one with the lower held-out error ships and the others are tried on top of it. A pass is tried in the
other sports that read a public rank (basketball's D-I and international boards, hockey's board).

## Round 2 (written after round 1 failed, before either arm was scored; Holm over eight with round 1)
Rows: `scripts/data/cfb_alltime_rows.json.gz` joined to the comps profile (`scripts/data/cfb_comps_pool.json`), QB to LB, seasons
2014-22, the grade without On3 or a board, class held out by last college season. Base: the outcome FV on the grade (hinges 45 and 60),
with its own level and slope for the box-score years (2014-18), and year on campus.
- **G, tree blend.** Half the base, half boosted trees (depth 3, 300 rounds, rate .05, leaf 40, ridge 1, the soccer and ATP
  settings, nothing tuned) on the grade, production z, pedigree z, stars, years, height, weight, team level, position and era. Never tried in football.
- **T, trajectory.** The base plus this season's grade minus last season's, and whether there was a graded season before
  (first year the grade is 0 change). The grade already blends three seasons of production, so this asks if the move itself says more.
Same gate, 6 of 9 classes; and forward (fit on classes through 2018, scored on 2019-22) not worse.

## Round 3 (written after G passed round 2: t 6.29, 9 of 9 classes, before this was scored)
Round 2's forward split was built wrong: with every training class in the box-score years the PFN years had no level or slope of
their own, so both sides ran far low. It is redone here without the era terms and that is the number that counts.
G is scored again the way the board would serve it, on `cfb_rows.json` (the rows data/fv_dist.json is fit on, last seasons 2019-22):
1. The tree's headline h = .5 x the headline of his grade + .5 x the tree is read back to a grade (the grade whose headline is h),
   so everything after it (the consensus blend, the outcome odds) runs as it does now.
2. Final big board rank blended at .5 on top, the odds refit on the changed grades, all with the class held out (training rows
   take a tree that saw neither their class nor the held-out one).
3. Gate: t >= 2, 3 of 4 classes, 45+ and the top 32 a class not worse, ranked probability score not worse, and the forward
   run (trees on classes through 2020, scored on 2021-22) better too.
4. Leak checks, reported beside it: trees without height and weight, without stars and pedigree, and with the grade alone.

## Round 4, the odds by tier in basketball (written before it was run)
O read t 1.57 in football (2.06 by class) and changes no headline, so the same form is tried on basketball's odds (`cbb_rows()` in
scripts/fv_dist_fit.py, top 300 of each 2010-16 board, the shipped spread terms, a season held out). Gate as O: t >= 2, 5 of 7
seasons, rows graded 45+ not worse. The hockey, soccer and tennis odds have had their own slope and intercept tests already.
