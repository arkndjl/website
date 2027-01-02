# The NBA lineup layers and players who changed clubs (Jan 2 2027, written before any run)

Both layers (ARKPM's `tw`, scripts/nba_credit.py; pARKPM's `sw`, scripts/nba_within.py) take a team's minutes-weighted mean out of the
ridge's deviations, grouped by the board's `tm`. A finished season writes a traded player's clubs as one string (CHI/SAC), so he is a
group of one and his layer is zero by construction. The season in progress writes today's club, so the same kind of player has a layer
there. The form tested is not the form served.

Arms, each against the shipped grouping (A), at the shipped penalties and sizes, nothing tuned:

- B, by stints (primary): a club's mean is the possession-weighted mean of the deviations over the stints played for it, and a player
  has the possession-weighted mean of his own clubs' means taken out. pARKPM's layer reads the clubs of season n's stints.
- C, last club: a traded player is grouped with the last club he played for (the form the live season has now).

Tests, through 2025-26 only:

1. ARKPM's layer: fit on the odd games, scored on the even games of the same season (2013-14 to 2025-26), within-team error
   (scripts/research/flagship_dec23). t of B less A by season.
2. pARKPM's layer: season n's pARKPM on season n + 1's stints (2013-14 to 2024-25), the same error, t by pair.
3. Guard: next-season team net R2 on both, not worse with P(worse) above .9.

Ship rule: B ships on a layer when its t is at or under -2.45 and the guard holds. Since serving and testing differ today, a tie
(t between -2.45 and 0, guard held) is taken for the form that is the same in both places only if B is no worse on traded
players alone; that is a footing fix and is logged as one, with the number as it came out. A positive t leaves the layers alone.

# Games share in the rest-of-season minutes (same day, written before the run)

Contract value, the full-season and rest-of-season projections read the minutes left as minutes a game x share of games x games left,
and the share is last season's alone: (games + .8 x 20) / (team games + 20). Arm: this season's games enter it,
(w x last games + this season's games + .8 x k) / (w x last team games + team games so far + k), w in {0, .25, .5, 1}, k in {5, 10, 20, 40}.
Rows: every player with a game so far, at his club's 20th, 34th, 50th and 65th game, 2013-14 to 2025-26 (games and minutes from the
lineup stints, regular season). Loss: absolute error on his minutes a club game over the rest of the season. w and k are picked on the
other seasons. Gate: t by season at or under -2.45, better at the 34-game cut on its own. The minutes-a-game blend stays as it is.

# Results (Jan 2 2027)

Layers: ARKPM's tied (t -.18, traded players .04), so it stays. pARKPM's read t -1.99 over all stints and -3.14 on the stints with a traded
player, team net R2 .6921 to .6929. The rule above would have taken it as a footing fix; it stays out all the same, since it is a change to a
shipped number under the site's bar of 2.45, and retest `arkpm_layer_movers` reads it again with 2026-27. Numbers in centre.json.
Games share: passed at every cut (share.json); w = 0 was picked for every held season, so last season's share is out, k 10 in ten of thirteen. Shipped.
