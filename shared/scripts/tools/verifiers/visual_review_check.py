"""Require current visual evidence for the delivered application tree, at any iterate size."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

from lib.iterate_visual_evidence import validate_evidence
from lib.review_record_schema import is_safe_run_id
from lib.review_diff_threshold import is_counted_path

from ._cascade_trigger_inputs import _branch_base_commit, _greenfield_base, measure_diff
from ._inline_html import INLINE_HTML, has_inline_html
from ._surface_detect import detect_surfaces, is_test_or_prose, is_test_path
from ._surface_git import source_blobs, surface_texts
from ._surface_native import native_packages
from .common import CheckResult, Severity
from .git_helpers import _run_git, git_context

CHECK_NAME = "Visual browser review of the delivered UI"


def receipt_path(run_id: str) -> str:
    if not is_safe_run_id(run_id):
        raise ValueError("unsafe visual review run id")
    return f".shipwright/planning/iterate/{run_id}/visual-review.json"


def _tree_entries(root: Path, revision: str) -> list[tuple[bytes, str]]:
    if not revision or revision.startswith("-"):
        raise ValueError("no git revision for visual evidence")
    proc = subprocess.run(["git", "-C", str(root), "ls-tree", "-r", "-z", revision],
                          capture_output=True, timeout=30, check=False)
    if proc.returncode:
        raise ValueError("git could not read the application tree")
    return [(item, item.split(b"\t", 1)[1].decode("utf-8", errors="surrogateescape"))
            for item in proc.stdout.split(b"\0") if item]


def application_revision(root: Path, revision: str) -> str:
    """The same application contents before commit, after F6, and after integration.

    Docs, test inputs and Shipwright delivery records do not invalidate a review.
    Versioned designs, including their route map and assets, count as inputs.
    """
    entries = [raw for raw, path in _tree_entries(root, revision)
               if path.startswith(".shipwright/designs/") or _published_content(path) or not is_test_or_prose(path)]
    return hashlib.sha256(b"\0".join(entries)).hexdigest()


def _published_content(path: str) -> bool:
    parts = path.lower().split("/")
    return (parts[-1].endswith((".md", ".mdx"))
            and bool({"content", "pages", "public"}.intersection(parts[:-1]))
            and not is_test_path(path) and _web_source(path) and is_counted_path(path))


def _web_source(path: str) -> bool:
    # Shipped static examples and design-kit assets are not a running product UI.
    return not path.startswith(("docs/", "examples/", "integration-tests/")) and not (
        path.startswith("plugins/") and "/skills/" in path and "/kit/" in path)


_PLAN = re.compile(r"\.shipwright/planning/iterate/([^/]+)/visual-scope\.json\Z")
_SERVER_SOURCE = (".py", ".rb", ".php", ".js", ".ts", ".go", ".rs", ".cs", ".java", ".kt")
# These Shipwright generators write documents or CLI output, not live responses.
# Exact paths only: a real server renderer may also live under scripts/lib.
_OFFLINE_REPORTS = frozenset({
    "plugins/shipwright-compliance/scripts/lib/sbom_render.py",
    "plugins/shipwright-grade/scripts/lib/_html_styles.py",
    "plugins/shipwright-grade/scripts/lib/html_report.py",
    "shared/scripts/lib/fr_split_spec.py",
    "shared/scripts/lib/intent_page.py",
})
_JS_SOURCE = (".ts", ".js", ".mjs", ".cjs")
_TRANSLATION_DIRS = {"locales", "locale", "i18n", "l10n", "translations"}
_TRANSLATION_DATA = (".json", ".yaml", ".yml", ".po", ".properties", ".toml", ".ftl")
_WEB_MARKUP = (".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".astro", ".hbs", ".ejs", ".erb", ".jinja", ".jinja2")


def _browser_path(path: str) -> bool:
    lower = path.lower()
    if not lower.endswith(_JS_SOURCE):
        return True
    # The existing Browser Verify detector has already matched this path. A client API
    # adapter is browser code; only an outer, explicitly server-side root excludes it.
    for part in lower.split("/")[:-1]:
        if part in {"client", "frontend", "web"}:
            return True
        if part in {"backend", "server"}:
            return False
    return True


def _without_offline_reports(root: Path, paths: list[str]) -> list[str]:
    if _OFFLINE_REPORTS.isdisjoint(paths):
        return paths
    # Git sets the host's origin from the base checkout, not from the PR tree.
    rc, origin, _ = _run_git(root, "config", "--local", "--get-all", "remote.origin.url", timeout=15)
    if rc or origin.strip().lower().removesuffix(".git") not in {
        "https://github.com/svenroth-ai/shipwright",
        "git@github.com:svenroth-ai/shipwright",
        "ssh://git@github.com/svenroth-ai/shipwright",
    }:
        return paths
    return [path for path in paths if path not in _OFFLINE_REPORTS]


def _has_inline_ui(root: Path, revision: str) -> bool:
    # Search Git blobs directly on translation-only diffs; the app's renderer may
    # not itself have changed and reading the entire source tree is unnecessary.
    pattern = INLINE_HTML.pattern.replace(r"\s", "[[:space:]]").replace("(?:", "(")
    rc, out, _ = _run_git(root, "grep", "-ilzIE", "-e", pattern, revision, "--",
                          *(f"*{suffix}" for suffix in _SERVER_SOURCE), timeout=30)
    if rc not in (0, 1):
        raise ValueError("git could not determine whether localization affects an inline web surface")
    paths = [name.removeprefix(f"{revision}:") for name in out.split("\0") if name]
    sources = [p for p in _without_offline_reports(root, paths) if _web_source(p) and not is_test_or_prose(p)]
    if any(not p.lower().endswith(".py") for p in sources):
        return True
    blobs = source_blobs(root, revision, sources)
    if blobs is None:
        raise ValueError("git could not read inline web surface candidates")
    return any(text is None or has_inline_html(path, text) for path, text in blobs.items())


def _changed_inline_ui(root: Path, base: str, candidate: str, paths: list[str]) -> bool:
    oversized = set()
    for revision in (candidate, base):
        blobs = source_blobs(root, revision, paths)
        if blobs is None:
            raise ValueError("git could not read changed server-rendered source")
        for path, text in blobs.items():
            if text is None:
                oversized.add(path)
            elif has_inline_html(path, text):
                return True
    if not oversized:
        return False
    # Keep the existing changed-lines fallback for blobs beyond the size cap.
    changed = surface_texts(root, base, candidate, sorted(oversized))
    if changed is None:
        raise ValueError("git could not read changed server-rendered source")
    return any(INLINE_HTML.search(changed.get(path, "")) for path in oversized)


def changed_paths(root: Path, base: str, candidate: str) -> list[str]:
    rc, out, _ = _run_git(root, "diff", "--name-only", "--no-renames", "-z", base, candidate, timeout=30)
    if rc:
        raise ValueError("git could not list changed paths for visual coverage")
    return [p for p in out.split("\0") if p]


def visual_scope(root: Path, base: str, candidate: str, paths: list[str]) -> tuple[bool, bool]:
    """(Changed browser surface, declared or detected review needed)."""
    sources = [p for p in paths if _web_source(p) and not is_test_or_prose(p)]
    ui = [p for p in detect_surfaces(sources).get("ui", []) if _browser_path(p)]
    if ui and native_packages(root, candidate, base, ui)[0] is None:
        return True, True
    server = _without_offline_reports(root, [p for p in sources if p.lower().endswith(_SERVER_SOURCE)])
    if server and _changed_inline_ui(root, base, candidate, server):
        return True, True
    if any(_published_content(p) for p in paths) or any(
            p.lower().endswith(_TRANSLATION_DATA) and _TRANSLATION_DIRS.intersection(p.lower().split("/")[:-1])
            for p in sources):
        markup = [p for _, p in _tree_entries(root, candidate)
                  if p.lower().endswith(_WEB_MARKUP) and _web_source(p) and not is_test_or_prose(p)]
        if (markup and native_packages(root, candidate, base, markup)[0] is None) or _has_inline_ui(root, candidate):
            # Translation data can affect UI without changing browser source. Let the
            # reviewer resolve whether the changed strings are displayed.
            return False, True
    return False, any(_PLAN.fullmatch(path) for path in paths)


def scope(root: Path, commit: str, run_id: str, *, tree: str | None = None) -> tuple[bool, bool]:
    """Apply the same scope rules as the host to the iterate's comparison range."""
    if tree is not None:
        # An unpublished branch can still point at trunk: the proposed changes are in
        # its working tree, not in a commit whose size needs the cascade's trunk rules.
        base = _branch_base_commit(root, commit) or _greenfield_base(root, commit)
        if not base:
            raise ValueError("cannot resolve the visual comparison base for this worktree")
        return visual_scope(root, base, tree, changed_paths(root, base, tree))
    measured = measure_diff(root, commit, run_id)
    if measured.error:
        raise ValueError(measured.error)
    base = measured.base
    if base == commit:
        rc, base, _ = _run_git(root, "rev-parse", f"{commit}^", timeout=15)
        if rc:
            raise ValueError("cannot resolve the visual comparison base")
        base = base.strip()
    return visual_scope(root, base, commit, changed_paths(root, base, commit))


class VisualReceiptError(ValueError):
    """The committed evidence is absent, malformed or inconsistent."""


def _read_visual_json(root: Path, commit: str, path: str) -> tuple[bool, object]:
    rc, entry, _ = _run_git(root, "--literal-pathspecs", "ls-tree", commit, "--", path, timeout=15)
    if rc:
        raise ValueError(f"cannot locate visual evidence file {Path(path).name} in Git")
    if not entry:
        return False, None
    if entry.split(maxsplit=1)[0] not in {"100644", "100755"}:
        raise VisualReceiptError(f"{Path(path).name} must be a regular file")
    rc, raw, _ = _run_git(root, "show", f"{commit}:{path}", timeout=15)
    if rc:
        raise ValueError(f"cannot read visual evidence file {Path(path).name} from Git")
    try:
        return True, json.loads(raw)
    except json.JSONDecodeError as exc:
        raise VisualReceiptError(f"invalid JSON in {Path(path).name}") from exc


def read_visual_receipt(root: Path, commit: str, run_id: str) -> dict | None:
    """Read only Git objects and enforce an independently declared design inventory."""
    path = receipt_path(run_id)
    present, receipt = _read_visual_json(root, commit, path)
    if not present:
        return None
    plan_path = path.replace("/visual-review.json", "/visual-scope.json")
    declared, expected = _read_visual_json(root, commit, plan_path)
    if not declared:
        raise VisualReceiptError("visual evidence needs a committed declaration of the capture and design scope")
    if not isinstance(receipt, dict) or not isinstance(receipt.get("capture"), dict):
        raise VisualReceiptError("declared visual scope has no matching capture")
    screens = receipt["capture"].get("screens")
    if not isinstance(screens, list) or not all(isinstance(s, dict) and isinstance(s.get("id"), str) for s in screens):
        raise VisualReceiptError("declared visual scope has no matching capture")
    observed = {s["id"]: s.get("design_ref") for s in screens}
    if expected != {"screens": observed}:
        raise VisualReceiptError("the visual capture does not cover the declared screens and designs")
    return receipt


def check_visual_review(project_root: Path, run_id: str, commit_hash: str = "") -> CheckResult:
    """Read the exact commit, not a working copy or another run's latest results."""
    root = Path(project_root)
    if git_context(root) == "not_git":
        return CheckResult(CHECK_NAME, None, "no git delivery context", severity=Severity.SKIPPED.value)
    path = receipt_path(run_id)
    commit = commit_hash or "HEAD"
    try:
        frontend, required = scope(root, commit, run_id)
        receipt = read_visual_receipt(root, commit, run_id)
        if receipt is None:
            if required:
                return CheckResult(CHECK_NAME, False, f"missing committed {path}; run visual review before delivery")
            return CheckResult(CHECK_NAME, True, "no web review needed for this diff", severity=Severity.SKIPPED.value)
        problem = validate_evidence(receipt, run_id, application_revision(root, commit), frontend=frontend)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        return CheckResult(CHECK_NAME, False, f"cannot verify visual review: {exc}")
    if problem:
        return CheckResult(CHECK_NAME, False, problem)
    return CheckResult(CHECK_NAME, True, f"current visual evidence: {receipt['review']['verdict']}")
