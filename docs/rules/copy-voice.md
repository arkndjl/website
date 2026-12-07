# Copy and voice rules

## Minimal text

- No intro, lede, kicker, subtitle, tagline or descriptive blurb on any page, tab, card or window. Titles, labels,
  column headers, data and numbers only. When unsure, cut.
- Table notes go in hover (`about` in `wintable-close.html`, `<th title>`), never a visible paragraph.
- Method prose lives only in Process. Model and backtest tabs show tables, formulas and numbers.
- Scouting-report tone where a line of text is needed.

## Noah's voice (everything published)

- ARKLOG rows, PR descriptions that become log rows, Process text, articles, GFX text and X posts are all in
  Noah's voice: plain full sentences, numbers as they came out, failures included.
- No LLM phrasing or formatting: no dashes as punctuation, bold lead-ins, "not just X but Y", rhetorical questions,
  fragment lists, one-line kickers or summary closers. No advertising or marketing.
- No AI copy anywhere (Noah, Dec 2): every project, site UI text, labels, buttons and status lines included. Beyond
  dashes and "it's not X, it's Y", remove these tells: clipped fragment sentences that try to be cute ("One size. The
  snapback adjusts."), odd subject and object swaps where the thing does the verb, forced active voice, and terse
  verbs that are correct but nobody says ("1 in 10 couples marry" for "get married"). The test is whether a living
  person would actually say it that way out loud.
- Articles and Process read academically. Start from Noah's own answers and keep them nearly verbatim; add only
  connectives. Keep his long compound sentences and Oxford commas ("A, B, and C").
- Academic casual (Noah, Nov 29-30): a precise word where it replaces a phrase, never as padding, so a rewrite gets
  shorter, not longer; mix short sentences with long compound ones (not every sentence a run-on); plain connectives.
- Never add facts, examples or references he did not give (a Works Cited of real studies is fine when he asks).
- Process style details: "t = 2.1", "from .643 to .732" (no arrows), "compared to" not "vs" in sentences, × for
  multiplication, R², "points", lowercase "failed". No dates, PR numbers or changelog framing in prose.
- References: `/posts/introducing-xpm/` and `/posts/introducing-cbb-xpm/`. Ask Noah for writing samples when
  unsure.
- Code comments carry no name, date or PR provenance; history belongs in git. First-party code files keep the
  one-line copyright header.

## Drafts for Noah's posts

- Noah writes his own tweets. When he asks for board tweet drafts, use his format: a title line
  "<Scope> Top <N> <board> through Week <W> (<M/D/YY>) by my <model name> model", a blank line, hyphen bullets with no
  space ("-Player up 7 to #9", "-Player slid 7 to #28"), then "Full: arkndjl.net/<short path>". No prose, hashtags or reach notes.
- DM drafts are all lowercase.

## ARKLOG

- Copy cleanups (taglines, blurbs, intros, rewrites into Noah's words) are never logged, and no row mentions AI,
  LLMs, Claude or agents (stats models are fine). PR titles for such cleanups say what changed without those words.
  `NOAI` / `AI_LINE` in `scripts/arklog.py`.
- A model or metric test PR ends with `ARKLOG: shipped|part shipped|failed · <metric> a to b · t = x`.
- Never hand-write a row; corrections go in `research/arklog_fix.json`.

## PROCESS monthly articles

- One a month: "PROCESS #N: ... / <month> updates", PROCESS in capitals; front matter `series = "process"`,
  `month = "YYYY-MM"`, tags always include `process` and `arklog`.
- Covers every section that month (models and metrics, features, bug fixes, 1NT, ST. CLAIRE, videos and articles,
  social data, site data) with site screenshots and charts. Leaves out copy cleanups.
- A site update only (Noah, Nov 30): the site, ARKBOARD, eephus.io, playslugger.com, ST. CLAIRE, 1NT and LAURSEN_111;
  no life, school or music-taste section.
- Keep outlining the month's PROCESS article as the work happens (Noah, Nov 28): after anything is done, added or tested,
  add it to the running outline with its numbers and PR, in Noah's voice. Style: academic blended with personal, a casual
  essay; run-on sentences and Oxford commas allowed; nothing invented; no LLM phrasing or formatting, marketing, taglines or blurbs.
- The same batch refreshes the résumé on `/about/` (eephus.io and arkndjl.net panes, jobs, numbers from
  `data/arklog.json`) and these rule files.

## articleGFX (every article)

- Every article gets the articleGFX button: a 16:9 card (`buildArticle` in `assets/js/gfx.js`).
- The card is a preview, not a summary: each section's heading over a comma list of its key words and taglines
  (Noah, Nov 28 03:03Z: key words, not lines from the article), plus the article's own figures.
- No tweet or post text (Noah, Nov 28 03:29Z: he writes his own posts).
- Front matter `[gfx]`: `keys = [one comma list a section, in order]`.
  `scripts/article_gfx.py` (build gate) fails a key word that is not in its section.
