# Model and test rules

## Ship gate

- A model, metric or input change ships only if it passes an out-of-sample test (held-out seasons or classes,
  walk-forward folds, point in time). Ship what passes; record what fails, with its numbers, and don't redo it
  without a new reason.
- The bar (Noah, Dec 26 2026): the held read passes at |t| >= `bar.t` in `data/gate_bar_research.json` (2.45 on Dec 26,
  90% 2.28 to 2.76), not 2. It is the read past which an idea is more likely real than chance on the site's own
  record: of 872 ideas read twice, reads of 2 to 2.5 repeated their sign 64% of the time, the same as 1.5 to 2 and
  near the 57% of chance, and reads of 2.5 to 3 repeated 86% (`scripts/research/gate_bar_dec26/`, `prereg.md` first).
  It replaces Holm and Bonferroni inside a family, since it is fit on every idea tried. Other parts of a gate (team
  guards, tune sign, most seasons, top 50) stay. A registered retest runs as registered and ships only if it also
  clears the bar. process-refresh.yml refits it every 28 days (`pairs.py --stale`); a gate written as "t >= 2" or
  "t <= -2" reads as the bar.
- Pre-register the test (what counts as a pass) before running it. Report results as they came out, including when
  ours does not win.
- A term that has shipped is not asked to pass the ship gate again at every refit, since a gain near the line would switch it
  on and off by chance. It stays until a refit reads it worse: held-out loss no longer lower, or a named subgroup worse at
  t >= 1 (`term_on()` in scripts/cs2_players.py, the CS2 series chance; Noah, Dec 22 2026). A term that comes off is written
  to the fit file and to `data/retests.json`, never dropped without a word.
- Every feature a fit reads must be point in time: what was known on that date, never later data.
- Shared scoring harness: `scripts/harness.py` / `scripts/harness.mjs` (cluster-robust paired tests, BH across
  models). Ledger in `data/model_ledger.json`.

## Scheduled retests

- Every test that fails or is deferred with a reason to look again later (more seasons, a class maturing, a data pull,
  a forward window) goes into `data/retests.json` in the same pull request: what, the last result, the trigger, the
  gate, and a date (`after` = a calendar event in `data/seasons` plus a lag, else `due`). Never leave a retest only in
  a note or in memory (Noah, Nov 28 2026: he will forget them).
- `scripts/retests.py` (retests workflow, twice a week) runs what is due: watched tests are read from the workflow
  that already reruns them, auto tests run there and ship only on a pass, hand tests open a "retest due" GitHub issue
  (label retest) and the monthly retest task runs them. A retest runs once on its trigger with the gate it was
  registered with; only a pass ships, a fail is recorded with its numbers.
- The pull request that runs a hand retest adds `result` {d, v, e, tt, pr} to its entry and ends with its ARKLOG line.
  ARKLOG > retests and the Process overview show what is scheduled and what has run.

## Public metrics

- Each value metric is compared with the public metrics of its kind on the same held-out test (Noah, Nov 29). Where
  ours trails, keep working on it; where it leads, widen the margin; every change still ships only through its gate.
- A changed input goes to every model that reads it the same day (refit, then gate).

## Lockbox

- The 2026-27 seasons are a lockbox: no threshold, term choice, refit selection or "held" check may read their
  outcomes. Each shipped model is scored on it once at season end. Live monitoring may watch it for breakage only.
- A research loader that globs season files names its last season, never "the newest file" (Dec 17 2026: two OVR
  studies had read the unfinished 2026-27 file as the outcome of 2025-26 rows).

## Cross-sport rule

- Any fix, driver or metric tried in one sport is tried in every sport with an analogue.
- Anything that passes held out in one model is tested as an input to the others (FV, game, team, awards, mocks,
  next up), point in time.

## Context metric rule

- Predictive contexts (projections, FV, next up, mocks, game models) lead with and feed on the sport's most
  predictive metric; descriptive contexts (season boards, standouts, awards, ARKSV) use the most descriptive one.
- NFL leaderboard posts (rookies, QBs) rank by ARKSV (Noah, Dec 1 2026).
- Conviction and awards use season-only stats (shrinking toward league average within the season is fine).

## Eras

- Transfer, roster-turnover and NIL terms are fit and tested inside the portal / NIL era (July 2021 on), weighted
  toward recent seasons. Transfer% and the team builder are NIL era only.

## FV

- FV is absolute true talent on the 20-80 scale (50 average regular, 60 plus, 70 star, 80 generational, attainable
  but extremely rare via the stretched top, `scripts/fv_scale.py`).
- Never class- or board-relative: never map a score to FV by its rank within the current board or class.
- No shared cross-sport scale and no share-of-a-team units (the rejected value scale; never redo it).
- Headline FV = the mean outcome, whole numbers, steps of 1. Ranges and distributions only in dropdowns.
- Everyone gets an FV (Noah, Dec 6 2026): every player a board, tracker or class lists has one. A player no model
  grades takes a provisional grade (20 FV, or a provisional model that passed held out, such as the CFB portal
  entrants' shrunk backup grade) with the provisional tag.

## Formats

- The NCAA men's tournament field is 76 teams from 2027 (12 opening-round games, 44 at-large); through 2026 it stays 68
  (Noah, Dec 7 2026; `FIELD` in scripts/cbb_tourney.py by season).

## Fit and served on the same inputs (Dec 9 2026)

- A model is served the inputs it was fit on. An input with a stand-in (ESPN's forecast, a cache that may be missing) or one
  that reads another model's fit file is built the same way in the history and live; the fit records what it saw and stops
  when a source it needs is missing, and the build gate compares each live input with its history. Found on the CBB game
  model, where a refit without the forecast cache was served with real forecasts for 16 days (CLAUDE.md, "CBB game model:
  served on the inputs it was fit on").

## Process numbers

- Every number on Process, glossary cards and research cards is read from the live fit files by scripts and
  refreshed by `process-refresh.yml`. Never type or hand-edit a number.
