# Rematch effect (Noah, Dec 7 2026), preregistered before any rematch row was looked at

Question: in a second meeting of the same two teams in one season, does the team that lost the first meeting
do better than the game model expects ("it's hard to beat a team twice")?

## Rows

- Each sport's walk-forward game file, `scripts/data/games_wf/<sport>.json.gz` (point in time: every margin was
  predicted from a fit on earlier seasons and the ratings before the game). The 2026-27 lockbox (CFB 2026, CBB / NBA /
  NHL 2027, NFL 2026) is left out of everything.
- A rematch is any game whose two teams already met earlier that season with a winner. The revenge team is the loser
  of their latest earlier meeting. CFB: the first meeting must be in the file too (FBS games with a closing line).
- Residual r = revenge team's margin minus the model's margin for it (`m`, home margin, signed). Market residual =
  the same against the closing spread (`L`) where there is one.

## Term

- Primary (A): a constant b points added to the revenge team's expected margin in a rematch.
- Secondary (B): b x (first-meeting margin, capped at 28 for football, 25 basketball) / 14, a bigger revenge after a
  bigger loss. Holm across A and B inside a sport.
- NHL: a logit shift on the revenge team's win chance (`p`), scored on log loss; there is no margin model.

## Test

- Leave one season out: b is fit (least squares, ridge toward 0 with lambda = 10 rematch games) on the other seasons
  and applied to the held season. Score = squared error of the margin on rematch games, paired by game, with and
  without the term. Pass = held-out t <= -2 and better in more than half of the seasons. Also reported: log loss of
  the win chance (sigma from the file), the same residual against the closing line (does the market already price
  it), and splits by site (revenge team at home, away, neutral) and by kind (regular season, postseason).
- Ship into the live CFB game model only on a pass. Cross-sport rule: CBB (conference home-and-away, conference
  tournament third meetings), NFL (division second meetings, playoff rematches), NBA and NHL (regular-season
  rematches; playoff games after a loss in the series reported apart, since a series is the same pair every game).
- A fail goes in data/retests.json with a later look after the lockbox seasons are scored.
