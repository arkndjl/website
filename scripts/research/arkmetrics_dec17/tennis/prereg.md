# ARKMETRICS audit, tennis, Dec 17 2026: pre-registration (written and committed before any score was read)

Lockbox: no row with a tourney date after 20261110 is read (the export used, /mnt/project-files/tennis/matches.csv.gz, ends
Oct 26 2026). Seasons are calendar years. The harness is the Nov 24 audit's (scripts/research/metric_audit_nov24/tennis):
`passes.py full` (every row, a Dec 31 snapshot of every metric, the live fit parameters walked forward) and `passes.py half`
(the model run on half A of every match by a fixed hash, half B scored). Pool: 10+ matches in season n (5+ in the half pass)
and a 52-week rPA. Scored matches: tour-level main draws, no qualifying, no retirements, both players in the pool. Seasons n
2011-2025 (next-season pairs to 2026 through Oct 26). Every slope is fit leaving the scored season out.

Not redone here (failed before, or settled): surface offsets and a surface share as rating inputs, surface-specific serve and
return in the match model, per-match rPA in the blend, tiebreak and break-point luck, the layoff returner, the title letdown,
blend weights by tour, the activity shrink, a tree stack, SV with level weights (D1 of Nov 24), rPA's shrink (D2), ARK's PA
term (P1), WAR's level weights (P2), and the prospect FV model (audited Dec 7).

## Family S: the serve side and the return side (Holm over 2)

The serve + return tab has opponent-adjusted ratings (SPW+ / RPW+ / xHold / xBreak, the Kalman filter) and raw 52-week rates
(SPW / RPW). No file holds a held-out number that says which serve number and which return number belongs in which context.
PA is the sum of a serve part (serve points won over what an average player wins against the same returner) and a return part,
so both sides can be read off the same count.

Target for both tests: serve points won in a scored match with statistics. P(the server wins a point) = sig(c[tour, surface]
+ bs x the server's serve number - br x the returner's return number); c, bs and br fit on the other seasons. Loss = binomial
log loss a serve point. Test = the loss difference candidate minus base a match, t clustered by tournament, one-sided p.

- S1 (predictive). Base: the Kalman serve and return ratings at Dec 31 of n (what SPW+ / RPW+ read). Candidate: the two
  sides of pPA at Dec 31 of n, each a 100 points of its side, every match weighted .5 ^ (days ago / 365), shrunk by 150
  points a side (half of pPA's 300; not tuned). Scored on season n + 1.
  Ships as: SPW+ / RPW+ / xHold / xBreak read the PA sides in place of the Kalman ratings.
- S2 (descriptive). Base: raw SPW and RPW over the season (the tab's raw columns). Candidate: the season's serve-side and
  return-side points added a 100 points of the side, shrunk by 150 points a side (within the season only). Metrics from the
  half A pass, scored on half B of the same season.
  Ships as: two descriptive columns on the serve + return tab (working labels S-PA and R-PA).

Pass (each): Holm p < .05 in the family, better in 9+ of 15 seasons, and t < 0 on each tour alone. Reported beside them, with
no ship rule: the season sides on the predictive target, the Kalman ratings and the decayed sides on the descriptive one.

## Family X: surface (Holm over 2)

- X1 (predictive; scores columns that are already on the ARK Ranking). Base: ARK (all surfaces, as served) at Dec 31 of n.
  Candidate: the surface's own ARK (the Hard / Clay / Grass column: the ratings' chance against the average top-50 player on
  that surface) for a match on that surface. Target: season n + 1 scored matches, P(winner) = sig(b x gap), log loss, t by
  tournament. Pass: Holm p < .05, 9+ of 15 seasons. A pass puts the number on file for a `surface` context and changes
  nothing shown; a fail is reported and the columns stay (they are the match model's own surface chances).
- X2 (descriptive; a new split). Base: the season's rPA on every surface (shrunk by 300 points). Candidate: the season's
  points added on the match's surface, shrunk toward the player's own all-surface season rate by 300 points:
  100 x (PA_s + 3 x rPA) / (points_s + 300). Half A metrics, half B matches of the same season on that surface. Pass: Holm
  p < .05, 9+ of 15 seasons. Ships as: PA by surface columns on the serve + return tab. pPA (the settled describe pick) is
  scored on the same matches for the report.

## Family O: OVR inputs (the registered retest `ovr_tennis_cs2_ideas`, tennis half; Holm over 8)

The retest waited on a season-by-season player file; the Dec 31 snapshots are that file. Run through the OVR suite as it
stands (scripts/research/ovr_nov28/suite.py, engine.py), a tour at a time. Rows: P = ARK as log-odds at Dec 31 of n (the
rate OVR reads), D = the season's rPA (shrunk), n = matches in season n, car = career matches before it, age at Dec 31.
Y = next season's SV a match (season WAR a match, each match in full), Yn = next season's matches (10+ to be scored, weight
capped at 60), replacement 0, so next-season value is next season's SV. age0 26. Variants: holistic (P + D), holisticN
(P + D x n / (n + median n)), shrink (P x sample / (sample + K)), age (age - 26 and its square). The suite's 80% band is
reported (the retest's "talent band").

Pass: the OVR gate as the suite codes it (better on next-season rate error or next-season value r at |t| >= 2 over held-out
seasons, worse on neither past 1; no team target in tennis) and the deciding t inside Holm at .05 over the eight
variant-tour tests (t distribution, seasons - 1 degrees of freedom). A pass ships in scripts/ovr.py for that tour, on the
suite's pooled beta. A second reading with Y = next season's rPA is reported and decides nothing.

## Not tested here, and why

- A descriptive single-match number: the site shows none, and the feed that carries a match's serve statistics arrives
  weekly. The season mean of match PA against the raw box numbers is already on file (Nov 24). Left as a lead.
- Doubles: no doubles row is read anywhere in the pipeline.
- The serve + return tab's lead (pPA against the season-only rPA): an open call for the owner, reported and not decided.
