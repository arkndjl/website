# Our NBA XPM against xpmhoops.com's XPM (Dec 18 2026)

Noah asked whether our XPM or the one xpmhoops.com publishes is more accurate. Their method page names lineups, a luck
adjustment, the box score and aging, tuned to forecast games, with no numbers. They publish a season value for every
player from 2005-06 on (`/downloads/xpm_past_seasons.csv`), the current season (`xpm_players.csv`) and their game
forecasts this season (`xpm_forecasts.csv`). The files are read into `scripts/.cache/xpmhoops/` and never committed.

Registered before any number was read:

- Join: their row to our season file (`static/data/nba-xpm/<year>.json`) by `scripts/names.py` key and season, the team
  only to break a tie. Unmatched rows on either side take that metric's mean under 500 minutes, as every NBA XPM test does.
- Predictive (decides it): this season's value, next season's minutes, next season's team net rating (R2 over the nine
  pairs of `nba_pxpm_research.py`, 2014-15 to 2025-26 without the two bubble seasons), 2,000 bootstrap draws by pair.
  Ours: XPM (`txpm`) and pXPM (`sxpm`), theirs: `xpm`. Their side halves against ours on next season's team offense and
  defense. Player r (250+ minutes next season, weighted) against next season's BPM and DPM halves, so neither is scored
  on itself.
- Descriptive: same-season team net R2. Ours is team-adjusted (1 by construction), so this only says whether theirs is.
- Games: their pre-game margins against ours and the close on the 2026-27 games both have. 2026-27 is a lockbox, so this
  is a read only and decides nothing.
- Caveat stated with the result: their past-season numbers come from a model tuned on those seasons, as ours are, so
  neither side's history is strictly out of sample on its weights.
