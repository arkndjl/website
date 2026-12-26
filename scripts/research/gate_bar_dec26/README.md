# The ship bar (Dec 26 2026)

Noah asked why the bar is t = 2 and whether a less arbitrary one could be worked out. `prereg.md` was written first.

Run, in order (numpy only, a few seconds):

    python3 scripts/research/gate_bar_dec26/collect.py   # signed clauses from the PR bodies and retests -> record.json
    python3 scripts/research/gate_bar_dec26/fit.py       # central matching on every t in the results files -> "central"
    python3 scripts/research/gate_bar_dec26/pairs.py     # the tests read twice -> "pairs" and "bar"

Everything lands in `data/gate_bar_research.json`; `bar.t` is the bar the rules read. process-refresh.yml reruns
`pairs.py --stale` (once every 28 days) so it moves as the record grows.

## What came out

- 872 arms in 85 results files carry a tune t and a held t for the same idea. A read under 1 has the other read go
  the same way 57% of the time, which is chance. Reads of 1.5 to 2 repeat 64% of the time and reads of 2 to 2.5
  repeat 64% too, so t = 2 cuts through a band that behaves the same on either side of it. Reads of 2.5 to 3 repeat
  86% of the time, and past 6 it is 93%.
- A read that repeats at rate P is chance at most (q - P) / (q - c) of the time, c the chance rate and q the rate of
  reads that are surely real. That drops under one half where the repeat curve (isotonic) crosses (c + q) / 2: at
  |t| = 2.45, 90% by resampling results files 2.28 to 2.76, and 2.45 again with every file weighted once
  (1.78 to 3.43). The bar sits past 2 in 99.7% of the resamples.
- The second read, central matching on all 10,237 t's in the results files (Efron's empirical null), puts chance t's
  at an sd of 1.70 and the same break even at 2.85 for a test that went the right way (2.07 to 3.68). Taking the
  textbook null at its word gives 1.05, which the repeat rates above rule out.
- The placebo study of Nov 19 is not contradicted by this: a permuted column's t is well behaved (sd .89). What the
  record adds is that most ideas tried here do little, so at t = 2 the lucky ones outnumber the real ones.
- Tried and left out: a Gaussian two-group fit on the pairs (it puts too little repeat at 1 to 3 and too much past 4),
  the same with two noise scales, and the t's written in pull request bodies, whose small values mostly go unwritten.

## What it changes

- The bar is |t| >= `bar.t` on the held read (2.45 today), and it replaces Holm and Bonferroni inside a family: it is
  fit on every idea the site has tried, so it already counts how many are tried. Other parts of a gate (team guards,
  tune sign, most seasons, top 50 not worse) stay as written.
- A registered retest is run as registered and ships only if it also clears the bar.
- Inside the new bar with every other gate passed: `arkpm_within_season_layer` (t -2.60, missed only Holm), already
  on the board on Noah's call. Nothing between 2 and 2.45 clears, and nothing that missed Holm at 2.2 to 2.4 does.
- Twelve changes shipped at a headline t between 2 and 2.45 (ARKLOG rows 354, 893, 928, 1199, 1213, 1324, 1378,
  1426, 1622, 1703, 1748, 1825); retest `gate_bar_band_2026` reads each on 2026-27.
