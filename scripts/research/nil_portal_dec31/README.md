# CBS Sports' 2027 portal position prices against xNIL and yNIL (Dec 31 2026)

Noah sent CBS Sports' poll of position prices for the 2027 portal (`cbs_prices.json`: Power Four starters, a high, an
average and a low band at eleven positions, retention included). It is a second survey beside ESPN's of August 2026, so
it enters the way that one did in `../nil_nov27/`: an anchor to check against, and position offsets solved on it (team
totals held, the board's offensive line read as two tackles and three interior men) scored on the anchors it was not
solved on. Each anchor's number is the geometric middle of the average band against the median P4 starter by snaps.

Run: `python3 cbs.py` from the Nov 27 scratch layout (`on3_cfb.json` = the Nov 27 On3 pull in the shared folder's
nil-audit-nov27, the CSC tables at `../football/dl/`, budgets at `../football/budgets.json`), board of Dec 31.

## The board against the poll

Shape = each position's log error less the mean, so the level (team budgets) is read apart from the split.

| | level | shape rmse | QB | RB | WR | TE | OL | EDGE | DL | LB | CB | S |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| yNIL | -.55 | .25 | -.03 | +.22 | -.12 | -.03 | -.03 | -.38 | -.38 | +.31 | +.02 | +.42 |
| xNIL | -.78 | .40 | -.20 | +.83 | -.15 | +.02 | -.12 | -.46 | -.61 | +.32 | -.03 | +.39 |

The poll prices the two defensive lines higher and running backs, linebackers and safeties lower than the board does,
and xNIL's running backs sit furthest off (2.3 times the poll's relative price). The level gap is the poll's starters
alone summing to about $23M a program against reported budgets near $27M for the whole roster.

## Offsets solved on the poll (yNIL; On3 bootstrap 4,000 draws, d = change in log rmse)

| | CSC A4 | CSC non-A4 | On3 rmse | On3 d (90% CI) | deals rmse | ESPN shape |
|---|---|---|---|---|---|---|
| now | .619 | .395 | .524 | | .56 | .187 |
| CBS | .667 | .438 | .555 | +.031 (.011 to .050) | .58 | .160 |
| CBS, half | .640 | .414 | .529 | +.005 (-.005 to .015) | .57 | .124 |
| CBS + ESPN | .643 | .429 | .526 | +.002 (-.015 to .019) | .55 | .080 |
| CBS + ESPN, half | .629 | .409 | .518 | -.007 (-.015 to .002) | .55 | .101 |

xNIL against On3 under the full CBS offsets: .728 to .747. Nothing passes: every form moves the Commission's pay
percentiles further off, the full poll moves On3 off past its interval, and the one that reads better on On3 (both
surveys at half) does so inside the noise while losing on CSC. What schools report paying and what the poll says the
portal costs disagree on the trenches and the backs, as the ESPN survey did in November, and the Commission's report
stays the one the split is fit to. The level is not moved either: raising budgets to the poll takes CSC further off.

No basketball counterpart (the poll is football only). Retest `cfb_xnil_portal_prices` scores both position splits on
the portal deals reported this window (Jan 4 to Feb 8 2027) once they are in `data/nil_deals.json`.
