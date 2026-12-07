# FV audit Dec 7 2026, soccer / tennis / CS2: pre-registration

Written before any score below was computed (the tennis rows were rebuilt first; no outcome for the 1998 births was read).

## A. Registered retest `tennis_year_end` (data/retests.json, scripts/data/ledger/retests_2027.json, leads-nov14/prereg.md)

Trigger: ATP and WTA year-end rankings final. Met: the official rankings on file are dated Dec 7 2026, after both tour
finals. The family is scored once, here. Five registered tests, forms exactly as first defined:

1. `gluck` (scripts/research/tn_drivers_nov01.py, `design_new`): tiebreaks and deciding sets won above the chance the
   year's game share gives, every level, last 365 days. Added to each tour's kept inputs.
2. `gapmx` (same script): longest gap between matches in the last year / 365. Added to each tour's kept inputs.
3. `recency_h4`: training weight .5 ^ (cohort age / 4) on both hurdle parts
   (/mnt/project-files/fv/sweep-nov07/scripts/recency.py, tennis_ab.py), fixed h = 4, no grid.
4. `wta_age_top_slope`: T1 of sweep-nov04/intl/prereg.md, head' = head + h (b0 + b1 a), h = max(head - 40, 0),
   a = clip(21 - age, 0, 5), nested birth-year-out (sweep-nov04/intl/scripts/tn_recal.py, form "age"), WTA.
5. `atp_tree_forward`: ATP grade = .5 linear hurdle + .5 boosted trees (TREE_SET and tree_cols of tennis_prospects.py),
   scored forward on the cohort the year-end completes.

### Data decisions (fixed now)

- Features: rows.pkl rebuilt today from the Sackmann archive (frozen June 2026) by `tennis_prospects.py --rows`.
  October snapshot (the selection snapshot) for every test. No match played after Nov 10 2026 enters any input (the
  newest fold's rows are seasons up to 2019).
- Outcome: the 2026 season value comes from the official ranks dated Dec 7 2026 in scripts/data/tennis_ratings.json.gz
  (the archive's own 2026 "year-end" is a June week and is replaced). That file holds points for ranks 1-150 only.
  Ranks 151-200 get points from the median ratio pts(rank) / pts(150) of the 2023, 2024 and 2025 year-ends; below 200
  the surplus is 0 by definition. Players the file lists without a Sackmann id are left out. A check of the fill
  (the same truncation applied to 2025, compared with the true 2025 values) is reported, not used.
- Peak = best three seasons at 22-28 by age on July 1, as live. Births Jul-Dec 1998 reach 28 only in 2027, the same
  convention the live fit applies to its last cohort (late 1997 births, who gain their 2026 season here).
- FV scale: the live rarity scale, reference births 1979-97 (19 cohorts), recomputed with the patched 2026 season.
  Births of 1998 are graded on it. The scale is not refit to 20 cohorts.
- Folds: births 1979-98 (20). Forward: fit births <= 1993, grade 1994-98.
- Base model: each tour's kept inputs in data/tennis_prospects_fit.json on finished births through the selection
  harness (`loso`, `forward`), as on Nov 1, Nov 4 and Nov 7 when the leads were found.

### Gates (as registered; the fold count moves from 19 to 20, so "12/19" is read as 13 of 20)

- gluck, gapmx (per tour): birth-year-out fold t >= 2 on MSE gain, 13+ of 20 folds better, forward top-50 realized mean
  not lower. Reported beside it: October top 50, forward MSE.
- recency_h4 (per tour): walk-forward targets 1987-98 (each fit on earlier births only), paired t >= 2 over the 12
  target cohorts on MSE gain against the unweighted fit, top-50 realized mean (each season's top 50 by grade among
  target rows) not lower.
- wta_age_top_slope: fold t >= 2 (20 folds).
- atp_tree_forward: fit on births 1979-97, grade the 1998 births' October rows; squared-error gain of the blend over
  the linear hurdle, averaged by player, t >= 2 over players. Reported, not gating: the same walk-forward for 1994-98.
- Holm at one-sided .05 inside the family. The registry counts 5 tests; gluck, gapmx and recency are scored on two
  tours each, so Holm is run on the 8 tour-level p values (stricter) and the verdict under a count of 5 (each key's
  smaller p) is reported beside it. A test ships on a tour only if it clears its own gate and Holm.
- Ship if pass: gluck / gapmx join `kept` at the next `--fit`; recency weights in `hurdle`; the WTA slope after the mean
  grade. Each needs the full refit with COHORTS (1979, 1998), which this audit does not run on live files. A pass is
  written as ship.patch for the lead; a fail is recorded.

## B. Retests not run (trigger not met or rows not rebuildable inside 30 minutes)

- `soccer_lg_unrated` (due Dec 14): the trigger is the next soccer prospects refit from the Transfermarkt dump. No
  dump or game cache is on this box and the rebuild runs past 45 minutes. Not run; the size of the affected pool is
  measured from the live board file as a diagnostic.
- `cs2_prov_drivers`, `esea_only_fv` (due Dec 16): watch entries read from data/cs2_prov_research.json and
  data/esea_pro_test.json, which esea-research.yml rewrites weekly. Season 55 reaches a full year about Dec 16. The
  watch files are read as they stand; nothing is rerun.

## C. Diagnostics (no gate, no model change)

Calibration tables from the fit files' scorecards and frozen rows: FV given against reached by band, age, position
(soccer), league tier (soccer), tour (tennis), class or birth-year drift, and the stated ladder's rarity against what
the live boards show. For tennis the birth-year-out grades of the harness above are cut by band, age and birth year,
with the 1998 births shown apart as a forward cohort. CS2: held bias and slope from the fit and research files, and the
live FV distribution. Data gaps: what each prospect board reads, and what defaults silently.

## D. New tests

None planned beyond A. If a diagnostic shows a miss of real size, any test of a fix is added below with its own gate
before it is run.

## Addendum 1 (written after part A was scored, before the check below was run)

Part A came out: atp_tree_forward passes its registered gate (t 3.09 by player) against the linear hurdle fit on
finished births. The live ATP grade is no longer that hurdle: since Nov 9 it is fit on finished births plus unfinished
careers with as-of targets (`td_hurdle`), and the code notes that trees on finished births alone add nothing on top of
it. So one check decides whether the pass carries to the live form. It is not a new family member and cannot turn a
registered fail into a pass; it can only hold back a ship.

- Emulation: for each scoring season N in 2012-2019, fit as of the year-end of N-1: finished births = 1979 to N-29,
  unfinished births = later ones with `td_prep` / `td_hurdle` targets from seasons through N-1 only, October rows of
  seasons < N, the live rarity scale. Grade the October season-N rows of the 1998 births (the cohort the year-end
  completes) three ways: (a) finished-only linear hurdle, (b) the unfinished-careers linear hurdle (the live form),
  (c) .5 x (b) + .5 x boosted trees fit on the same finished + unfinished rows with the mean target (`mt`), TREE_SET.
- Statistic: squared-error gain of (c) over (b), averaged by player, t over the 1998-born players. Hold-back rule: the
  ATP blend is recommended for shipping only if t >= 2 here and the MSE on rows graded 40+ by (b) is not worse.
  Reported beside it: (b) against (a), and the same three for births 1994-97 on those seasons (already seen on Nov 9
  in another emulation, so descriptive).

## Addendum 2 (CS2 diagnostic, written before it was run; no model change follows from it here)

The CS2 prospect grade (cs2_players.prospect_fit) is fit on cutoffs 2024-10, 2025-01, 2025-04 and scored on 2025-07
and 2025-10, with a 12-month outcome window. Cutoffs sit three months apart, so a held row's outcome window overlaps a
tune row's by six to nine months for the same player, and the t values on file are over rows, not players. Two reads,
both from the map files on hand (scripts/data/cs2_pstats, outcomes end Oct 1 2026, before the lockbox):

- Non-overlapping check: fit on the 2024-10-01 cutoff only (outcome window ends 2025-10-01), score the 2025-10-01
  cutoff only. Forms as in prospect_fit: rating now; rating + age; rating + age + S/A share. Same weights (rounds,
  cap 3,000). One row a player. Read: the kept form "has support" here if its weighted squared error beats rating now
  with t <= -2 over players; the S/A-share term the same against rating + age. Reported with the held bias and slope.
  A miss is a finding for the lead and a retest entry, not a removal (the model shipped through its own gate).
- Calibration of the live coefficients (data/cs2_players_fit.json) on the two held cutoffs: residual (outcome minus
  projection) by projection band, by age on file or missing (a missing age is set to 22 by the code), and by share of
  rounds at S/A-tier events, in rating units and in FV points (10 / the T1 pool's SD).

## Addendum 3 (CS2, written after addendum 2 ran and before the test below)

Addendum 2 found two things. The stored prospect, reach and aging coefficients reproduce exactly on ratings built with
6 opponent passes and not on the 32 passes the live board has run since Dec 1 (a stale fit; the fix is the standing
`cs2_players.py --fit`, no test needed). And at 32 passes the rating level is not anchored: the active pool's mean
rises through the file, and the prospect line fit on the 2024-10 cutoff runs .48 rating units under the 2025-10
outcomes. The live FV reads the projection against today's tier-1 mean, so a moving level goes straight into FV.

Test C1 (one test): the prospect line on ratings centred on the tier-1 pool.
- Pool proxy at a cutoff T: active players (1,000+ rounds in the last year, a map in the last 120 days) with 20+
  S-tier maps before T. mu(T), sd(T) = their mean and SD of the rating at T; muF(T), sdF(T) = the mean and SD of the
  same players' next-12-month rating (those with 600+ later rounds).
- Reached FV of a prospect = 50 + 10 (y - muF) / sdF. Given FV, live form (A): 50 + 10 (pred - mu) / sd with the
  kept line on raw ratings. Centred form (B): the same three inputs with the rating replaced by (th - mu) / sd and the
  target (y - muF) / sdF, so the grade is 50 + 10 x the prediction.
- Split without overlap: fit on the 2024-10-01 cutoff, score the 2025-10-01 cutoff, at the saved settings (32 passes).
- Gate: squared error on reached FV, B against A, weighted as the fit (rounds, cap 3,000), t <= -2 over players;
  B's bias |t| < 2; error among the top 10% by grade not worse. One look. If it passes, the change (prospect_fit and
  the grade in build() read centred ratings) goes to the ship list for the lead with the refit numbers; if it fails
  it is recorded with a retest entry.
- Also reported, no gate: FV given against reached by band for form A at the stored coefficients (what the site shows
  now) and at coefficients refit on 32 passes.
