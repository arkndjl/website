# CS2 pass, Dec 21 2026: what is tested and what counts as a pass

Written before any held-out number below was read. Rows are Valve-listed series with repeated listings dropped
(`cs2_model.repeats_dropped`), rated point in time by the shipped replay settings (`data/cs2_fit.json` params and
`data/cs2_players_fit.json` params). Nothing after Nov 10 2026 is read: CS2's lockbox starts Nov 11 2026 (`CAP` in rows.py).

Tune: Aug 7 2024 to Jun 30 2025. Held: Jul 1 2025 to Nov 10 2026. Both are the model's own windows. The held window has
been read by many earlier tests, so a pass here also names a later retest on months after the cap.
Loss: log loss a series, paired against the base on the same rows. t is by month (17 held months), mean of the monthly means.
Weights are fit by tier (two VRS top-50 teams, and the rest) on tune only.

## Audit check (not a test of a new term): the ARKRWA term of the series chance

The live chance reads the five's ARKRWA only when the held t of a refit is under -2 both on every series and on the top 50
(`Live` in scripts/cs2_players.py). The Dec 1 refit read a top-50 t of -1.96 and the term has been off since, although the
top-50 log loss was lower with it. The term passed its registered gate four times in November. The rule re-runs a ship gate on
every refit, so noise takes a shipped term down. The replacement rule: a shipped term stays on until a refit shows it worse (all
series t >= 0, or the top 50 worse at t >= 1, the line the retune loop uses for "not worse"). Reported here on the capped window: log
loss with and without the term, t by month, for all series and the top 50.
If the capped window reads all-series t > -2 or a top-50 loss that is higher with the term, the term stays off and that is the finding.

## Family A: the series chance (base = the four-term model: player Elo, VRS points, team map logit, ARKRWA). Holm over 3

- A1 head to head (due retest `arkrank_h2h_series`). Net series wins between the two teams over the trailing 365 days, capped
  at 3, as a fifth column. The three-term model passed it on Nov 30.
- A2 weights by what is known. The team map logit and the ARKRWA gap read 0 when a side has no bo3.gg match or fewer than
  three rated players, and one set of weights serves every row, so the player Elo weight is a compromise between rows that
  have the other two columns and rows that do not. Form: separate weights for the four patterns (both, map only, ARKRWA
  only, neither), inside each tier; a pattern with under 150 tune rows in a tier uses the tier-pooled pattern fit.
- A3 a second rating of a different kind. Every rating in the model is sequential or box-based. A ridge regression on map round
  share, solved for every player at once with time decay, reads who beat whom through shared lineups. Rows are maps,
  y = the winner's round share minus .5, x = +1 / -1 for the ten players, prior mean = the player's ARKRWA, solved at each month start
  and at mid month from maps before that day. Half-life 90 / 180 / 365 days and ridge 5 / 20 / 80 (maps) are picked on tune
  by the series log loss of the five-column model. Column: the two fives' mean difference, less nothing.

Pass: held log loss lower with t by month <= -2, Holm over the three at .05, tune same sign, top-50 log loss no worse than
+.0005 a series. Terms that pass are then fit together; a term that adds nothing beside the others (joint t > -1) stays out.

## Test B: matches played since Valve's last snapshot (served form). One test

Valve lists series a month at a time. Between snapshots the live replay knows the new matches only through bo3.gg, takes tiers B to D
at half weight (`kx` .5), and leaves S and A tier matches out of the player Elo altogether, though they count in full once Valve
lists them. The backtest never sees this: it rates every row on the full history. rows_served.py replays history as it is served: at each first
Monday snapshot the state is the full one, and until the next one only bo3.gg matches update it.
- served now: S / A tier 0, B to D .5.
- B1: S / A tier 1, B to D .5 (the missing matches are in at the weight Valve will give them).
- B2: every tier at 1.
Score: Valve-listed series after each snapshot date and before the next, three rating columns of the player Elo gap recomputed, base weights as
served. Pick B1 or B2 on tune, score once on held. Pass: t by month <= -2, top 50 no worse than +.0005.
Leaving S and A matches out is a defect whatever the size of the gain, so B1 ships as a fix unless held log loss is worse at t >= 1.

## Test C: the ESEA rating as a new pro's start level (due retest `arkrank_inputs`). One test

A player's first Valve series starts him at `mu_new`. Where an ESEA record from before that day exists and the lineup check
(`esea_rate.bridges`) ties the account to him, he starts at his ESEA rating plus his region's offset, both as of the month
before. Run only if at least 300 held series hold such a player inside his first 30 series; otherwise reported as too thin.
Pass: t by month <= -2 on every held series, top 50 no worse.

## Fixes with no gate

The guard on fit settings (`cs2_fit_params_guard`), the lockbox cap on fit windows (`cs2_lockbox_cutoffs`), and any plain defect found
on the way: each gets a before and after and a case in `--test`.

## Addendum, written after family A and test B were read and before any score of what follows

### Test D: which copy of a repeated Valve series is kept. One test, a defect fix

Found while checking test B. Valve lists one series once for every roster that inherited it, so a five that changed organisation has
its old matches under both names. `repeats_dropped` (Nov 24) keeps the first row of a day and two fives, which is most often the
alphabetically first name. 4,622 of 25,722 such groups are kept under a name that does not join bo3.gg while another copy does. Those
series then lose their maps (no round-share update, team map logit 0), and the same bo3.gg match comes back as a "lower-tier" extra that updates
the players a second time at half weight. 199 more rows since Aug 2024 repeat a series of the same day with four of the five shared
(97.5% the same winner, 3.5% with both joined).

Fix: (1) of the copies of a series the one that joins a bo3.gg match is kept, and two copies that join two different matches are two series;
(2) same day and four or more shared players on both sides is a repeat too, unless both rows join different matches; (3) a row no name joins is
joined by its fives: a bo3.gg match a day either side with four or more of each five and the same winner; (4) a bo3.gg match joined that
way is not a lower-tier extra any more.
Score: the four-term model on the series both versions hold, each with its own tune weights, same loss, windows and cap. Because it
is a defect it ships unless held log loss is worse at t >= 1 or the top 50 is worse by more than +.0005; the t is reported either way.
The rows then become the base: A3 (which passed) is scored again on them and has to keep t <= -2 with tune the same sign, or it does not
ship. A2 failed and is not run again here. The ARKRWA term check is run again on them too. Head to head is run again only to decide the ARK order
(it was fit on the three-term model): it stays in the order only if it is not worse on the four-term model (t < +1 on all series and on
the top 50).

Read after the first score of test D (all held series .58810 to .58624, t -1.74 by month; top 50 .64860 to .64948, t .82, over the +.0005 line, so the
first form does not ship as registered). The rows that lost their join between the versions were read by hand: 181 of them are copies
of the same series in which Valve lists one side with no players. Neither version drops them, the old one gave them the loss of a series whose
result had already updated the ratings (.38 tune, .41 held), and so the comparison itself was contaminated. The fix is completed with rule (5): a row with
one side's players missing is a repeat when another row of that day has four or more of the listed five with the same result, unless both join different
matches. The comparison is then read on the series both versions hold after the repeats are out. This is the only change, the line stays where it was.

Read after rule (5): .59260 to .59155 on the 15,755 held series both hold (t -.36), top 50 .64860 to .64934 (t .62). Still over the top-50 line, so
the fix alone does not ship. What is left untested is the footing: K, Kmin, n0, kmap, kx, span, Kr and mu_new were picked on the old rows, where a
sixth of the series updated once without their maps and again at half weight as extras (and the live picks read months of the held window). A
fix of the rows is served with settings fit on the fixed rows.
Test D2, the last look at this fix: a coordinate search from the live settings over the steps of `STEPS` in scripts/cs2_ark_loop.py, on tune log
loss of the four-term model alone (z does not depend on these settings), at most three passes, the best single step taken each time. The picked settings are then scored once
against the old rows at the live settings. Ships when held log loss is lower on all series and the top 50 is no worse than +.0005; a t is reported. If it fails, the old
rows stay, and the fix goes to data/retests.json with its numbers.
