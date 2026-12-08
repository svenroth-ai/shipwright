"""Commit Change Log generator.

Produces .shipwright/compliance/change-history.md from git conventional commits.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING

from scripts.lib._provenance import provenance_lines

# shared/scripts holds history_marker (outside the `lib/` namespace, ADR-045).
_SHARED_SCRIPTS = Path(__file__).resolve().parents[4] / "shared" / "scripts"
if str(_SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SHARED_SCRIPTS))

from history_marker import CHANGE_HISTORY_UNAVAILABLE  # noqa: E402

if TYPE_CHECKING:
    from scripts.lib.data_collector import ComplianceData


def generate(data: ComplianceData) -> str:
    """The change history as a short pointer (intent pyramid U6d).

    The file stays at its path because readers list it by name (the Command Center WebUI, the phase
    validators, the staleness audit). What it used to list commit by commit lives in two places now:
    the dashboard block "Change activity" (changes per capability, AI share) and, for released changes,
    ``CHANGELOG.md``; every commit is ``git log``.
    The AI attribution rows stay, with the same wording, for the readers that check for them.
    """
    commits = data.commits
    unreadable = not commits and bool(data.work_events)
    lines = [
        "# Commit Change Log",
        "",
        *provenance_lines(data),
        "Total commits: unavailable" if unreadable else f"Total commits: {len(commits)}",
        "",
        "Changes per capability and the AI share are the dashboard block `Change activity` in "
        + "[dashboard.md](./dashboard.md); released changes are in [CHANGELOG.md](../../CHANGELOG.md), every commit in `git log`.",
        "",
    ]
    if not commits:
        # Recorded work with no readable commits is a git history that could not be read (the collector
        # returns [] on its timeout), never "no commits": a release must not commit that as a fact.
        lines.append(CHANGE_HISTORY_UNAVAILABLE if unreadable
                     else "_No commits found in git history._")
        return "\n".join(lines) + "\n"
    ai_commits = sum(1 for c in commits if c.is_ai_assisted)
    lines.extend([
        "## AI Attribution",
        "",
        "| Metric | Value |",
        "|--------|-------|",
        f"| Total commits | {len(commits)} |",
        f"| AI-assisted commits | {ai_commits} |",
        f"| Human-authored commits | {len(commits) - ai_commits} |",
        "",
    ])
    return "\n".join(lines) + "\n"


COMPLIANCE_DIR = ".shipwright/compliance"
LEGACY_COMPLIANCE_DIRNAME = "compliance"


def generate_file(project_root: Path, data: ComplianceData | None = None) -> Path:
    """Generate Change History Report and write to .shipwright/compliance/change-history.md."""
    if data is None:
        from scripts.lib.data_collector import collect_all
        data = collect_all(project_root)

    output_dir = project_root / COMPLIANCE_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "change-history.md"
    output_path.write_text(generate(data), encoding="utf-8")
    return output_path
