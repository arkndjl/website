# On3's portal data in the landing model (Noah, Dec 31 2026)

Noah asked for more transfer portal sources to project landing spots, FV and xNIL better. On3's transfer portal
(api.on3.com/public/rdb/v2/transfers/best-available and the player profiles; robots.txt open to us) keeps, for past
cycles, the schools that recruited each transfer out of high school and every expert pick with the day it was made.
247, ESPN and TransferPortl stay closed (robots or terms). Written before any test was run.

## Data

`node scripts/cfb_on3_portal.mjs 2025 2026` -> scripts/.cache/on3_portal/cfb-<year>.jsonl. On3's cycle 2025 is the
landing model's 2024 movers (on a 2024 roster, on another school's 2025 roster), cycle 2026 its 2025 movers. A mover
is joined to On3 by the shared name matcher on his name and the school he left; one who is not joined gets zeros.

## Terms, each added alone to the shipped landing terms (`landing.names` in data/cfb_transfer_fit.json)

- `hsOffer`  the school offered him out of high school (On3's high school recruitment list, any school but the one he left)
- `hsVisit`  he took an official visit there in high school (`hsVisitAny`: official or unofficial, tried apart)
- `pick`     the share of On3 experts whose latest pick, dated at least one day before his commitment date, names the
             school (0 when no expert had picked by then). On3's own end-of-cycle RPM percentages are never read.

## Test

The protocol `main()` in scripts/cfb_landing_fit.py uses for every landing term: fit on one cycle, score the other,
both ways, under the head coach follow mixture, per-mover log likelihood of the school he picked against the shipped
terms. Pass = a gain in both folds and the Stouffer t of the two at or past the ship bar (`bar.t` in
data/gate_bar_research.json, 2.45 on Dec 26). Reported beside it: coverage (movers joined, with an offer list, with a
pick before the day), median rank and top-10 rate of the school he picked, and for `pick` how many days before the
commitment the first pick came.

A term that passes goes into the live landing odds (cfb_transfer.mjs, Lean / 2nd / 3rd on the portal and transfer
watch tabs). The live cycle reads the same fields from the same pull (`--live`). A term that fails goes in
data/retests.json to read again on the 2027 cycle. On3's transfer rating is handed to the CFB FV thread, which tests
FV inputs; nothing here touches FV or xNIL directly.

The landing test is `landing.py` (writes results.json); `test.py` is the FV thread's arm on On3's transfer ratings (README.md).
