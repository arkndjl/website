#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NBA OVR on pARKPM with the lineup layer (Dec 21 2026, scripts/nba_within.py): the Nov 30 refit (scripts/research/dxpm_nov30/ovr_refit.py)
run again, the pARKPM before this change in pxpm_before.json.gz here. Output ovr_refit.json here; --ship refits the six
inputs' weights in research/ovr_research.json when OVR passes its gate on the new pARKPM."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'research', 'dxpm_nov30'))
import ovr_refit as O
O.HERE = HERE
if __name__ == '__main__': O.main()
