# Minutes an appearance in soccer GAR, shipped through every model that reads GAR (Dec 22 2026)

Retest `soccer_gar_role_chain`. The rate passed GAR's own season-out rule on Dec 21 (MSE .1561 to .1525, t -2.32 by
season, 10 of 11). This file was written before any reader was refit.

The term: `mpa`, a player's minutes an appearance, z within his league and season (minutes weighted), times min / (min + 900).
It is not shrunk a second time. It enters GAR only. ARKSV, the season-only number, keeps the xG weights of GAR and
leaves `mpa` out, as it leaves the keeper term out, because minutes say what a manager thinks and not what the season was worth.

Two arms, the same code and data, each refit from the start: A = GAR as it stands, B = GAR with `mpa`. Seasons to 2025-26
only. The season in progress is never read by a test.

GAR ships with `mpa` only when all of these hold:

1. The fit (`soccer_players.py --fit`) keeps `mpa` by its own rule, and next-season club goal difference R2 of GAR a 90
   (`soccer_public_research.py`) is higher in B, in most of the 11 pairs.
2. p/90 (`pwar_nov28/soccer.py`) passes its own gate in B, and its error on arm A's next-season ARKSV a 90 is not worse
   than A's at t 1 or more.
3. 1Y and 3Y (`soccer_proj_research.py`) are still `kept` in B, held-out R2 at full season no more than .005 lower.
4. OVR's value r and team R2 (`ovr_nov28`) no more than .005 lower.
5. The FotMob stand-in (`soccer_fotmob_nov26/test.py`) has a mean held-out r for GAR no more than .01 lower.
6. The injury term in the game model has a held-out log loss not worse than A's at t 1 or more.
7. xMV's held-out R2 (`soccer_mv.py`) no more than .002 lower.
8. The breakout odds and the Ballon d'Or family are refit on the new GAR and still pass the gate each shipped on.

If one reader fails, GAR stays as it is and the retest records which one.
