"""F11 claim check (advisory): a campaign FINDINGS file this branch changed still has findings without a disposition.

Campaign dfp-generator, unit G3. The reader is ``lib/findings_disposition.analyse`` (the same one
``checks/check_findings_closed.py`` prints). This is a WARNING that ``--strict`` does not promote: the blocking caller
is the generator's final report (G9). It applies only when the iterate's branch changes a
``.shipwright/planning/campaigns/*-FINDINGS.md`` file, so a branch that never touches one pays nothing.
"""

from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.findings_disposition import analyse  # noqa: E402

from .common import CheckResult, Severity  # noqa: E402
from .git_helpers import _iterate_changed_paths, _run_git, git_context  # noqa: E402

__all__ = ["CHECK_NAME", "check_findings_closed"]

CHECK_NAME = "findings closed (advisory)"
_FOLDER = ".shipwright/planning/campaigns/"


def _skip(detail: str) -> CheckResult:
    return CheckResult(CHECK_NAME, None, detail, severity=Severity.SKIPPED.value)


def check_findings_closed(project_root: Path, run_id: str, commit_hash: str = "") -> CheckResult:
    if not commit_hash:
        return _skip("skipped (no --commit supplied)")
    if git_context(project_root) != "work_tree":
        return _skip("skipped: not a readable git work tree")
    changed = _iterate_changed_paths(project_root, commit_hash)
    if changed is None:
        return _skip("skipped: git could not list the changed paths (cannot tell whether a FINDINGS file changed)")
    files = sorted(p for p in (q.replace("\\", "/") for q in (changed or []))
                   if p.startswith(_FOLDER) and "/" not in p[len(_FOLDER):] and p.endswith("-FINDINGS.md"))
    if not files:
        return _skip("skipped: this change touches no campaign FINDINGS file")
    notes: list[str] = []
    for rel in files:
        rc, text, _ = _run_git(project_root, "show", f"{commit_hash}:{rel}")
        if rc != 0:
            rc2, listed, _ = _run_git(project_root, "ls-tree", "--name-only", commit_hash, "--", rel)
            if rc2 == 0 and not listed.strip():
                continue                                # deleted by the branch: nothing left to close
            notes.append(f"{rel}: could not be read from the commit (cannot verify)")
            continue
        rep = analyse(text)
        if rep.open:
            notes.append(f"{rel}: {len(rep.open)} of {len(rep.findings)} findings open ({', '.join(rep.open[:8])}"
                         f"{', ...' if len(rep.open) > 8 else ''})")
        if rep.orphans or rep.duplicates or rep.errors or rep.repeated_ids:
            notes.append(f"{rel}: Disposition lines naming no finding {rep.orphans}, findings with two lines {rep.duplicates}, ids heading two findings {rep.repeated_ids}"
                         f"{', ' + '; '.join(rep.errors) if rep.errors else ''}")
    if notes:
        return CheckResult(CHECK_NAME, False, "; ".join(notes) + " - advisory; the generator's final report blocks on them",
                           severity=Severity.WARNING.value, strict_exempt=True)
    return CheckResult(CHECK_NAME, True, "every finding of the changed FINDINGS file has a disposition")
