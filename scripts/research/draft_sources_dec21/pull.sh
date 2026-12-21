#!/bin/sh
# raw pulls for drafttek.py, cached in scripts/.cache/draft_sources (never committed)
C="$(dirname "$0")/../../.cache/draft_sources"; mkdir -p "$C"; cd "$C" || exit 1
g() { [ -s "$1" ] || curl -sSLf -m 60 -A 'Mozilla/5.0' -o "$1" "$2"; }
for y in 2020 2021 2022 2023 2024 2025 2026; do
  for p in 1 2 3 4 5 6; do g "dt_${y}_${p}.html" "https://www.drafttek.com/${y}-NFL-Draft-Big-Board/Top-NFL-Draft-Prospects-${y}-Page-${p}.asp"; done
  for v in $(seq 1 16); do g "pff_${y}_${v}.json" "https://www.pff.com/api/college/big_board?season=${y}&version=${v}"; done
done
g draft_picks.csv https://github.com/nflverse/nflverse-data/releases/download/draft_picks/draft_picks.csv
