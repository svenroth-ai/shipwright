"""F11 claim gate: every test an iterate adds or changes names the requirement it proves.

Before this gate the only tagging rule was reactive (the AC ratchet fires for a newly
minted unbound criterion), so a test added under an UNCHANGED criterion always shipped
untagged. This gate closes that, diff-only and with ratchet semantics: the thousands of
legacy untagged tests are untouched; only what this diff adds or edits must be tagged.

It reuses the production machinery rather than parsing tags itself:
``_layer_coverage_regen.regenerate_base_head`` regenerates the base (merge-base) and
head manifests through the compliance plugin's ``test_links`` collector — the parser
that binds multi-line Playwright declarations, ``describe``-level tags and class-level
pytest marks — and memoises both evidence-free manifests, so the removal gate and this
one share a single regeneration per run. ``_keystone_base_manifest.require_manifest_shape``
validates both sides fail-closed. The verdict is :mod:`._tag_binding_core`.

Hard STOP at every complexity. Every infra gap — not a git work tree, no ``--commit``, no
merge-base, the collector cannot load, a manifest is malformed, the diff cannot be listed,
a file cannot be read — is a FAILURE with a remediation, never a SKIP (in particular never
the lazy-loader SKIP: a collector that does not load STOPs here). A non-git directory is no
exception: it has no diff to judge, and an unobtainable diff STOPs. (The regenerating sibling
gates — removal, integration coverage, CI supply chain — still SKIP there; this one does not.)

Exemptions are per test, read from the F5c entry's ``exemptions`` block
(``lib.exemption_record``). The FRs the run's ``work_completed`` event names
(``affected_frs`` + ``new_frs``) are the expected tag set; a new tag outside it WARNs, and
no such event at all WARNs that the out-of-scope check did not run.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parents[2]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.exemption_record import entry_exemptions_error  # noqa: E402
from lib.iterate_entry import find_entry_by_run_id  # noqa: E402
from lib.misfit_records import parse_records  # noqa: E402
from lib.review_attestation import _commit_is_current, record_rel  # noqa: E402
from lib.test_class_marks import VocabularyError, load_vocabulary  # noqa: E402

from ._keystone_base_manifest import ReadError, require_manifest_shape  # noqa: E402
from ._layer_coverage_ac import spec_text_at  # noqa: E402
from ._layer_coverage_regen import _merge_base, regenerate_base_head  # noqa: E402
from ._tag_binding_core import TagVerdict, evaluate  # noqa: E402
from ._tag_binding_infra_pass import CATALOG_PATH, LEGACY_CATALOG_PATH, CatalogError, parse_catalog, select_catalog_text  # noqa: E402
from .common import CheckResult, Severity, read_events_jsonl  # noqa: E402
from .git_helpers import _run_git, git_context  # noqa: E402



@dataclass
class TagGateResult(CheckResult):
    """A ``CheckResult`` with the structured part: ``data["lost_links"]`` lists EVERY lost link, never cut."""

    data: dict = field(default_factory=dict)


CHECK_NAME = "test tag binding (added/changed tests name their requirement)"
_HOW = (
    "tag each test with the requirement it proves - pytest `@pytest.mark.covers(\"FR-XX.YY/ACnn\")` "
    "(on the function or its class), TS/JS `{ tag: ['@FR-XX.YY'] }` or `// @covers FR-XX.YY` - "
    "or record a per-test exemption in the F5c entry (references/F5c.md, `exemptions`); a tag that no longer fits "
    "a test needs a `tag-misfit` exemption (scope `file::test::FR-xx.yy`) plus the code-reviewer's verdict "
    "(tools/record_misfit_pass.py; the reviewer's answer, never your own)"
)
_INFRA_HOW = (
    f"; a test that proves no requirement, in a file named exactly in {CATALOG_PATH} (as it stood at the merge-base), "
    "may instead declare a shipped class - Python `@pytest.mark.covers_none(\"tooling\")`, TS/JS "
    "`// @covers-none tooling` directly above the test (classes: shared/config/test_classes.json)"
)
_MAX_LISTED = 12
_CONVENTIONS = Path(__file__).resolve().parents[3] / "config" / "conventions.json"

__all__ = ["CHECK_NAME", "check_test_tag_binding"]


def _fail(detail: str) -> CheckResult:
    return CheckResult(CHECK_NAME, False, detail)


def _share() -> float:
    """``lost_link_share_max`` of ``tag_binding`` in ``shared/config/conventions.json`` (no minimum count)."""
    try:
        section = json.loads(_CONVENTIONS.read_text(encoding="utf-8"))["sections"]["tag_binding"]
        value = section["lost_link_share_max"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ReadError(f"{_CONVENTIONS} has no readable tag_binding section ({type(exc).__name__}: {exc})") from exc
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
        raise ReadError(f"tag_binding.lost_link_share_max must be a number from 0 to 1, got {value!r}")
    return float(value)


def _records(project_root: Path, run_id: str, commit_hash: str, read):
    """The verdicts and operator records of the run's review file AT the commit under test."""
    text = read(record_rel(run_id), "head")
    if text is None:
        raise ReadError("the run's review record could not be read at the commit under test")
    try:
        record = json.loads(text) if text.strip() else None
    except ValueError as exc:
        raise ReadError(f"the run's review record is not valid JSON ({exc})") from exc
    return parse_records(record, lambda sha: _commit_is_current(project_root, sha, commit_hash))


def _expected_frs(project_root: Path, run_id: str) -> set[str] | None:
    """The run's Spec-Impact FRs; ``None`` when no ``work_completed`` event names the run."""
    frs: set[str] | None = None
    for event in read_events_jsonl(project_root):
        if event.get("type") == "work_completed" and event.get("adr_id") == run_id:
            frs = frs or set()
            for key in ("affected_frs", "new_frs"):
                value = event.get(key) or []
                frs |= {str(f) for f in value} if isinstance(value, list) else set()
    return frs


def _changed_paths(project_root: Path, base_sha: str, head_sha: str) -> set[str] | None:
    """Paths as the collector writes them: unquoted (a non-ASCII name stays itself) and
    NUL-separated, so no file name can be mistaken for two or lost to quoting."""
    rc, out, _ = _run_git(project_root, "-c", "core.quotePath=false", "diff", "--no-renames",
                          "--name-only", "-z", base_sha, head_sha)
    return {p for p in out.split("\0") if p} if rc == 0 else None


def check_test_tag_binding(project_root: Path, run_id: str, commit_hash: str = "") -> CheckResult:
    project_root = Path(project_root)
    ctx = git_context(project_root)
    if ctx == "not_git":
        return _fail("cannot enforce: not a git work tree, so the diff cannot be obtained - run the "
                     "iterate inside a git work tree (its own `git worktree add` checkout) and re-run F11")
    if ctx != "work_tree":
        return _fail("cannot enforce: git could not answer whether this is a work tree - run "
                     "`git -C <project> rev-parse --is-inside-work-tree` and fix what it reports")
    if not commit_hash:
        return _fail("cannot enforce: no --commit supplied - re-run verify_iterate_finalization.py "
                     "with --commit \"$(git rev-parse HEAD)\"")
    entry = find_entry_by_run_id(project_root, run_id) or {}
    err = entry_exemptions_error(entry)
    if err:
        return _fail(f"{run_id}: the F5c entry's {err} - fix it via append_iterate_entry.py")
    try:
        regen = regenerate_base_head(project_root, commit_hash, with_evidence=False, base_prune_only=True)
        if regen is None:
            return _fail("cannot enforce: the traceability collector could not regenerate the base/head "
                         "manifests (no merge-base with the default branch, the compliance plugin's "
                         "collector did not load, or the tree could not be read) - fetch the default branch "
                         "(`git fetch origin`) and check plugins/shipwright-compliance is present")
        base, head, _renames = regen
        require_manifest_shape(base, "regenerated at base")
        require_manifest_shape(head, "regenerated at head")
        base_sha = _merge_base(project_root, commit_hash)
        changed = _changed_paths(project_root, base_sha, commit_hash) if base_sha else None
        if changed is None:
            return _fail("cannot enforce: the diff against the merge-base could not be listed - "
                         "run `git diff --name-only $(git merge-base origin/HEAD HEAD) HEAD`")
        sides = {"base": base_sha, "head": commit_hash}
        texts: dict[tuple[str, str], str | None] = {}

        def read(path: str, side: str) -> str | None:
            if (path, side) not in texts:
                texts[(path, side)] = spec_text_at(project_root, sides[side], path)
            return texts[(path, side)]

        exemptions = list((entry.get("exemptions") or {}).get("items") or [])
        vocab = load_vocabulary()  # the shipped vocabulary, from the plugin root: a missing one is a hard failure
        head_text, _ = select_catalog_text(read, "head")
        migrating = bool((head_text or "").strip()) and read(LEGACY_CATALOG_PATH, "head") == ""
        base_text, base_legacy = select_catalog_text(read, "base", migrating)
        catalog, catalog_warning = parse_catalog(base_text, vocab, base_legacy, strict=False)
        if catalog is None:
            return _fail(f"cannot enforce: {CATALOG_PATH} could not be read at the merge-base - run "
                         "`git cat-file -p <merge-base>:" + CATALOG_PATH + "` and fix what it reports")
        # The head catalog grants nothing, but a bad one must not reach main: it would stop every later run.
        head_catalog, head_warning = parse_catalog(head_text, vocab)  # CatalogError -> cannot enforce
        head_catalog = head_catalog if head_catalog is not None else parse_catalog("", vocab)[0]
        verdict = evaluate(base, head, changed, read, exemptions, _expected_frs(project_root, run_id), catalog,
                           _records(project_root, run_id, commit_hash, read), _share(), vocab, head_catalog)
        if catalog_warning:
            verdict.warnings.append(catalog_warning)
        if head_warning and head_warning != catalog_warning:
            verdict.warnings.append(head_warning)
        if None not in (base_text, head_text) and (
                set(head_catalog) != set(catalog) or (not base_legacy and head_catalog.allowed != catalog.allowed)):
            added = sorted(set(head_catalog) - set(catalog))
            # first, so the widening is never cut from the listed warnings: in a consumer repo it is the only signal
            ghosts = [f"{CATALOG_PATH} names {e}, which does not exist at head - an entry for a file that is not "
                      "there yet would license a later change to add it"
                      for e in added if read(e, "head") == "" and read(e, "base") == ""]
            verdict.warnings[0:0] = [
                f"{CATALOG_PATH} differs between the merge-base and this change: only the merge-base catalog licenses "
                "tests in this run" + (f" (entries added now grant nothing: {', '.join(added)})" if added else ""),
                *ghosts]
    except (ReadError, VocabularyError, CatalogError) as exc:
        return _fail(f"cannot enforce: {exc}")
    except Exception as exc:  # noqa: BLE001 - an enforcing gate that crashes must read RED
        return _fail(f"cannot enforce: {type(exc).__name__}: {exc}")
    return _result(verdict, bool(catalog))


def _result(v: TagVerdict, has_catalog: bool = False) -> CheckResult:
    total = len(v.touched)
    share = f"{100 * len(v.exempted) / total:.0f}%" if total else "0%"
    summary = (f"{len(v.tagged_new)} newly tagged test(s), {len(v.moved)} moved; "
               f"exempted {len(v.exempted)} of {total} added/edited tests ({share}); "
               f"{len(v.infra)} infrastructure-classed")
    if v.operator_seen:
        summary += "; OPERATOR RECORDS honoured: " + ", ".join(v.operator_seen)
    if v.lost:
        summary += "; lost links:\n" + "\n".join(v.lost) + "\n"  # every one, never cut: the operator judges each line
    data = {"lost_links": list(v.lost)}  # structured part of the result: ``file::test::FR-xx.yy``, all of them
    if v.findings:
        listed = "; ".join(f"{test} [{kind}: {why}]" for kind, test, why in v.findings[:_MAX_LISTED])
        more = f" (+{len(v.findings) - _MAX_LISTED} more)" if len(v.findings) > _MAX_LISTED else ""
        warned = f"; warnings: {'; '.join(v.warnings[:_MAX_LISTED])}" if v.warnings else ""
        return TagGateResult(CHECK_NAME, False, f"{len(v.findings)} test(s) name no requirement: {listed}{more} -> {_HOW}"
                           f"{_INFRA_HOW if has_catalog else ''}. {summary}{warned}", data=data)
    if v.warnings or v.operator_seen:  # an honoured operator record is always shown, as a non-blocking warning
        return TagGateResult(CHECK_NAME, False, f"{summary}; " + "; ".join(v.warnings[:_MAX_LISTED]),
                           severity=Severity.WARNING.value, strict_exempt=True, data=data)
    return TagGateResult(CHECK_NAME, True, summary, data=data)
