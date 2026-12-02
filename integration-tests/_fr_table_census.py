"""Shared census helper for the FR-table shape tests (split for bloat hygiene).

``_census`` runs the compliance requirement parser on a spec in its own process
and returns ``[{id, source, layers}]`` per requirement. Used by
``test_fr_table_shape_convergence.py`` and ``test_fr_table_live_catalog_records.py``.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LIVE_SPEC = REPO_ROOT / ".shipwright" / "planning" / "01-adopted" / "spec.md"

#: Run the compliance parser in its OWN process. `shared/scripts` and the
#: compliance plugin BOTH ship a top-level `lib` package, so importing the
#: collectors after `shared/scripts/lib` is on the path resolves the wrong one
#: (ADR-045). The corpus harness isolates by subprocess for the same reason.
_CENSUS = """
import json, sys, pathlib
root = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(root / "plugins" / "shipwright-compliance" / "scripts"))
from lib.collectors._requirement_parse import parse_requirements
reqs = parse_requirements(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"),
                          spec_path="spec.md")
print(json.dumps([
    {"id": r.id, "source": r.required_layers_source,
     "layers": list(r.required_layers)} for r in reqs
]))
"""


def _census(spec_path: Path) -> list[dict]:
    import json
    out = subprocess.run(
        [sys.executable, "-c", _CENSUS, str(REPO_ROOT), str(spec_path)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)
