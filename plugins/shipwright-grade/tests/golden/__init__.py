"""Golden traces of shipwright-grade (conversion campaign dfp-grade, unit T1).

The harness is ``shared/testkit/golden_trace.py``; this package adds the scratch worlds,
the replay driver, the scenarios S1 to S5, the oracles and the coverage checks.
"""

from __future__ import annotations

import sys
from pathlib import Path

GOLDEN_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = GOLDEN_DIR.parents[1]
REPO_ROOT = GOLDEN_DIR.parents[3]

_TESTKIT = str(REPO_ROOT / "shared" / "testkit")
if _TESTKIT not in sys.path:
    sys.path.insert(0, _TESTKIT)
