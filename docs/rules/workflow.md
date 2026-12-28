# Workflow rules

## Shipping

- After a task, commit, push, open the PR and merge it so the site goes live; no confirmation round-trip needed.
- Pull before starting, rebase on main before merging.
- After merging, run `python3 scripts/check_live.py` from the repo root (waits for arkndjl.net `/build.json` to
  serve main or a descendant, 20 minute limit). Don't say "live" before it passes. If it hasn't deployed in about
  20 minutes, look into it and retrigger the build (dispatch the deploy workflow; never an empty commit).
- Cloudflare builds with Hugo 0.147.7: test layout or data changes with that version. A red `build gate` on main
  freezes the site.
- Never write bare `NaN` to `data/*.json` (write null). Guard nullable fields with `with`/`if`, never `cond`;
  a number that can be 0 is guarded with `if ne .x nil`, since `with` hides a zero (Dec 15 2026).
- A board file written by a weekly workflow is dispatched once after a merge that adds a row key, or its new column shows dashes until the next run.
- Bot workflows commit through `scripts/data_push.py`, which adds only paths that exist or are tracked (Dec 10 2026).

## Data sources

- Never read a source around its paywall, bot check, Cloudflare challenge or robots.txt; where an API is barred, read the
  source's public pages instead (FotMob, Dec 7 2026). Licensed numbers (KenPom, Massey files, 538 archives) are never committed.
- A source that falls back to a cached pull says so somewhere a person reads.
- A fallback or retag that writes today's data (current clubs, a fresh pull) never touches a finished season's file; it
  falls back to last season only when the current season has no file yet (Dec 27 2026).
- One headline never moves a top player: a return, declaration or portal entry for a top prospect counts once a second
  outlet or another day backs it, or a listed source or Noah's word does; rumour, pitch and landing-spot headlines are no
  report (Noah, Dec 21 and Dec 23 2026).

## Posting schedule (mornings ET)

| Day | Boards |
| --- | --- |
| Mon | Soccer, CS2, Tennis (CS2/tennis delta cut Mon 10 AM, after Sunday finals); CFB from Dec 7 through the bowls |
| Tue | NFL |
| Wed | CFB (in season), NFL Draft |
| Thu | CBB, NBA Draft |
| Fri | NBA |
| Sat | NHL, hockey prospects |

CFB posts Monday from Dec 7 2026 through the bowls and goes back to Wednesday from the 2027 opener. In the CS2 and
tennis pro offseasons Monday is soccer only. Weekly deltas baseline = the 10 AM ET posting-day snapshot. The calendar
`post` key in `data/seasons/<sport>.json` is the source of truth.
The day's posting schedule is sent to Noah each morning (Dec 10 2026).

## Effort

- Match model, thinking effort and orchestration to the task: light for small edits, data refreshes and status
  checks; heavy for modelling, backtests and analysis. Multi-agent workflows only for broad audits or research
  sweeps, never by default. Fable 5.2 is fine, especially for pixel art, and is the model for article writing (Noah, Dec 1).
- One thread per task. A stalled thread is ported to a new thread with a brief.

## Rules upkeep

- When a standing rule changes, update CLAUDE.md or `docs/rules/` and project memory in the same thread.
- A weekly sync compares project memory with these files and opens a PR with new public rules; the monthly
  PROCESS batch refreshes them too. Public repo: leave private details in memory only.
