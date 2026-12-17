# ARKMETRICS audit, CS2 (Dec 17 2026): tests registered before any number below was computed

Data: bo3.gg per-map player rows (scripts/data/cs2_pstats, `Maps()` of scripts/cs2_players.py), maps dated before
2026-11-11 only (lockbox). The harness is the Nov 24 one (scripts/research/metric_audit_nov24/cs2/common.py), with
the rating solved on the shipped settings of today (32 opponent passes). Tune months Jul 2024 - Jun 2025, held months
Jul 2025 - Oct 2026. Stat weights are refit each month on the maps before the month's end, as on Nov 24.

Already seen before this file was written: the Nov 24 table (describe in sample: season RWA .317, box RWA .300, RWA
rating .235; held-out half: rating .151, season RWA .091), the failed season RWA candidates of that day (plus-minus
1.0 and 0, the bo3.gg rating as a stat, the shrink toward the prior rating, which passed and broke the season-only
rule), and the ESEA result of Nov 30 (ARK Rating one map R2 .91 against map RWA .51, season round share r .959
against .809). Nothing below has been run.

## The gap

Pro CS2 has one family of player numbers, RWA. Its descriptive form (season RWA, `window_stats`) credits each map
with the opposing five's RWA rating, which is a decayed, shrunk number built on every map since 2024, so a season
number reads a multi-season input through its opponents. ESEA has a separate descriptive number, ARK Rating (the stat
line plus a share of the result, no opponents). The pro board (RWA leaders) shows the rating and RAR, a descriptive
count, with no descriptive rate beside it.

## Family D (descriptive, five tests, Holm at .05 one-sided, t by month on held months)

Per player-map values, in round win % added a round:
- `stats` = the stat line on the fitted weights (contributions with plus-minus 0), no opponents, no tier lift.
- `ark` = `stats` + half the team's round share over .500 split equally over the five (the ESEA ARK Rating's outcome
  credit; bo3.gg has no round MVPs, so the split is equal), no opponents, no tier lift.
- `srwa` (incumbent) = contributions at plus-minus .5 + the opposing five's mean rating at the window's end + tier lift.
- `srwa_in` = the same contributions, with the opposing five's mean taken from the window's own values: solved inside
  the window (32 passes), each opponent's window value shrunk by the rating's own k rounds toward 0 inside the opponent
  term only, + the shipped tier lift. Nothing from outside the window enters.
- `srwa_in0` = `srwa_in` without the tier lift.
A window value is the rounds-weighted mean over the window's maps, no shrink.

Targets:
- D1 one map (single-game contexts): squared correlation of (A five's summed map values minus B's) with A's round
  share on that map, by month, weights fit on maps before the month. `stats` against the map RWA (contribution at
  plus-minus .5 + the opposing five's mean rating before the map + lift). `ark` is reported as it comes out and not
  judged here, because its credit is the result itself.
- D2 held-out half (the cross-tier season board): the Nov 24 test. A month's maps are cut in two by a hash of the map
  id, values from one half describe the other half's maps (both ways), R2 by month. This is the deciding test for a
  board that ranks players of every tier in one list, since the two halves hold different opponents.
- D3 in sample, raw: the month's values against the same month's maps (the Nov 24 "describe in sample"). Reported, not
  decisive on its own: a number with no opponent term is paid for a soft schedule here.
- D4 team-year: bo3.gg team id x calendar year (2024, 2025, 2026 to Nov 10), 30+ maps: the rounds-weighted mean of its
  players' year values against the team's year round share (raw), and against the round share over what its opponents
  allowed everyone else that year (schedule adjusted). Correlations, with a bootstrap over teams for the difference.

Tests and pass rules:
1. `stats` against map RWA on D1. Pass = higher R2, t by month >= 2. A pass makes the stat-line form the pick for a
   one-map or one-series pro line; it does not put it on the season board.
2. `ark` against `srwa` on D2. 3. `stats` against `srwa` on D2. Pass = higher held-out-half R2, t >= 2 on held months,
   the same sign on tune months, and not lower on the schedule-adjusted D4 correlation at a bootstrap t <= -2.
   A pass replaces season RWA as the pro season-rate pick.
4. `srwa_in` against `srwa` on D2, and 5. `srwa_in0` against `srwa` on D2, same rule. A pass changes `window_stats`
   callers (RAR, the charts' year RWA, all-time player-seasons). A tie (|t| < 2) on D2 with D3 and D4 not worse at
   t <= -2 also ships `srwa_in` as a rule fix (a season number that reads only its season), with no claimed gain;
   `srwa_in0` ships only on a pass.
Guard for every candidate: reported predict numbers (next month's maps, team R2; player r) are for the context map
only and decide nothing here.

Display, no test: the pro RWA leaders board gets the year's RWA as a sortable column beside RAR, so the descriptive
count has its rate on the same table.

## Family P (predictive): the registered retest `ovr_tennis_cs2_ideas`, CS2 half

Its trigger was a player rating history by month, which the harness now builds (ratings at each month's first day,
Jul 2024 on). Run only if time allows after the board and card check. Rows: active players at month start (1,000+
rounds in the last year, a map in the last 120 days). Base: the RWA rating (what OVR reads). Target: his round win %
added a round on the stat line with the opposing five credited at their start-of-window rating, over the next 182
days, 300+ rounds. One input at a time beside the rating, coefficients fit on tune origins, scored on held origins
(months from Jul 2025 with a full 182 days before Nov 11 2026: Jul 2025 - May 2026), squared error weighted by rounds,
t by origin month:
- `season` the last year's season RWA; `n` rounds in the last year (sample shrink: rating x n / (n + k), k from 250,
  500, 1000 on tune); `age` (age - 24, and its square, missing flagged); `band` the share of last year's rounds at
  S / A events; `mates` the rounds-weighted mean rating of his teammates over the last 90 days.
Pass (the OVR gate): held squared error lower at t <= -2, and next-window value r not lower. Holm across the five.
A pass goes to `xcols` of scripts/ovr.py for CS2 and a refit of data/ovr_fit.json; a fail is written to the retest.
