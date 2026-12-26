# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The readers of the published lists (prereg.md) live in scripts/nfl_needs_pub.py, which the mocks run on."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
from nfl_needs_pub import goals, grades, mock, norm, wf_score  # noqa: F401
