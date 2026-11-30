"""Fill uv's cache for the changelog release scenarios, in the scenarios' own environment.

The golden release scenarios run their steps with ``UV_OFFLINE=1`` in the filtered environment of
``release_scratch.build_env`` (no ``VIRTUAL_ENV``). Their ``warm_uv`` fixture warms the cache from the
PARENT environment, and only for a bare ``--with pyyaml``, so a fresh CI leg that starts with them fails at
the evidence step: the audit's ``--with pyyaml`` env and the shipwright-compliance project env
(``finalize_iterate._update_compliance``) are not in the cache. In one serial job other roots filled it by
accident. The fixture lives in a frozen file (``test_trace_freeze.py`` REQUIRED; its fix needs an
operator-approved delta, trg-15f0cc94), so CI runs this before the changelog root instead
(``ci_test_groups.py`` task ``warm-release-scenarios``).

Each probe is one online ``uv run`` in exactly that environment, with the shape of the step it stands for.
Exit 0 when all pass, 1 (naming the probe) otherwise. ASCII-only output.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_scratch  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
_TOOLS = REPO_ROOT / "shared" / "scripts" / "tools"
PROBES = (
    ["uv", "run", "--with", "pyyaml", str(_TOOLS / "audit_compliance_lifecycle.py"), "--help"],
    ["uv", "run", str(_TOOLS / "publish_release_notes.py"), "--help"],
    ["uv", "run", "--project", str(REPO_ROOT / "plugins" / "shipwright-compliance"), "python", "-c", "pass"],
)


def warm(tmp: Path, run=subprocess.run) -> str | None:
    """Run every probe in the scenario environment (online); the first failure, or None."""
    env = {k: v for k, v in release_scratch.build_env(tmp / "stub").items() if k != "UV_OFFLINE"}
    for cmd in PROBES:
        try:
            done = run(cmd, env=env, cwd=str(tmp), capture_output=True, text=True, timeout=600)  # nosec B603
        except (OSError, subprocess.TimeoutExpired) as exc:
            return f"{' '.join(cmd[:4])}: {exc}"
        if done.returncode != 0:
            return f"{' '.join(cmd[:4])}: exit {done.returncode}: {(done.stderr or '').strip()[-400:]}"
    return None


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="warm-release-") as tmp:
        problem = warm(Path(tmp))
    print(f"warm-release-scenarios: {problem or 'ok'}".encode("ascii", "replace").decode("ascii"), flush=True)
    return 1 if problem else 0


if __name__ == "__main__":
    sys.exit(main())
