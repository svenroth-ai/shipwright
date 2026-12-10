"""F11 ratchet on the SET of declared-class tests (``file::test name`` ids), never on a count.

The tag gate decides, per diff, which tests are honoured as a declared class. This check keeps that set from
drifting: the repo records it in ``.shipwright/config/shipwright_classed_tests_baseline.json`` and the set may change
only with a written reason per test (``_classed_baseline.judge``: pure addition, pure removal, rename as a recorded
move, swap refused). It is the S1c half of the declared-class feature: a repo that adopts the S1b markers needs it,
because the markers alone let a test leave its requirement behind quietly.

What is honoured is computed by the gate's own pass (:func:`._tag_binding_class_set.class_set`, per diff: the merge-base
manifest, the changed paths and the body digests), so the set this check compares is the set the gate honours.
Trust level (operator decision 9 December 2026): a record is as trustworthy as the 3f-bis attestation of the review it
rides on; no signature scheme. Hard STOP at every complexity; every infrastructure gap is a failure, never a SKIP.
A repo that declares no class and keeps no baseline passes silently.
"""

from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parents[2]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.test_class_marks import VocabularyError, load_vocabulary  # noqa: E402

from ._classed_baseline import BASELINE_PATH, judge, parse_baseline  # noqa: E402
from ._keystone_base_manifest import ReadError, require_manifest_shape  # noqa: E402
from ._layer_coverage_ac import spec_text_at  # noqa: E402
from ._layer_coverage_regen import _merge_base, regenerate_base_head  # noqa: E402
from ._tag_binding_catalog import CatalogError  # noqa: E402
from ._tag_binding_class_set import (  # noqa: E402
    ClassSet, class_set, declaring_ids, digest_reader, load_catalogs, marked_files, memo_reader)
from ._tag_binding_core import manifest_tagged_ids  # noqa: E402
from .common import CheckResult, Severity  # noqa: E402
from .git_helpers import _run_git, git_context  # noqa: E402
from .tag_binding_gate import TagGateResult, _changed_paths  # noqa: E402

CHECK_NAME = "classed test set (declared classes change only with a recorded reason)"
__all__ = ["CHECK_NAME", "check_classed_set_ratchet"]


def _fail(detail: str) -> CheckResult:
    return CheckResult(CHECK_NAME, False, detail)


def _refused_note(result) -> str:
    """Declarations the gate refuses are not in the set (the tag gate reports them as ``bad-infra-class``); say so here."""
    return f"; {len(result.bad)} declaration(s) refused by the tag gate, not counted" if result.bad else ""


def _honoured_at_base(read, base: dict, vocab: dict[str, str],
                      marked: set[str] | None) -> tuple[dict[str, str], list[str]]:
    """What the code honoured at the merge-base itself (whole-tree decision, the base manifest standing for both sides):
    the check that the base baseline was honest, with the base catalog's own warning (a class dropped at base is
    otherwise invisible). A tree with no marker costs one ``git grep`` and nothing more."""
    def base_read(path: str, _side: str) -> str | None:
        return read(path, "base")

    if not declaring_ids(base_read, base, marked):
        return ClassSet({}, [], []).classed, []
    cats = load_catalogs(base_read, vocab, strict_head=False)
    return class_set(base_read, base, cats, vocab, marked=marked).classed, [w for w in [cats.catalog_warning] if w]


def check_classed_set_ratchet(project_root: Path, run_id: str, commit_hash: str = "") -> CheckResult:
    project_root = Path(project_root)
    ctx = git_context(project_root)
    if ctx != "work_tree":
        return _fail("cannot enforce: the diff cannot be obtained (not a git work tree, or git did not answer) - "
                     "run the iterate inside its own `git worktree add` checkout and re-run F11")
    if not commit_hash:
        return _fail("cannot enforce: no --commit supplied - re-run verify_iterate_finalization.py "
                     "with --commit \"$(git rev-parse HEAD)\"")
    try:
        regen = regenerate_base_head(project_root, commit_hash, with_evidence=False, base_prune_only=True)
        if regen is None:
            return _fail("cannot enforce: the traceability collector could not regenerate the base/head manifests - "
                         "fetch the default branch (`git fetch origin`) and check plugins/shipwright-compliance")
        base, head, _renames = regen
        require_manifest_shape(base, "regenerated at base")
        require_manifest_shape(head, "regenerated at head")
        base_sha = _merge_base(project_root, commit_hash)
        changed = _changed_paths(project_root, base_sha, commit_hash) if base_sha else None
        if changed is None:
            return _fail("cannot enforce: the diff against the merge-base could not be listed")
        sides = {"base": base_sha, "head": commit_hash}

        read = memo_reader(lambda path, side: spec_text_at(project_root, sides[side], path))

        def git(*args: str):
            return _run_git(project_root, *args)

        vocab = load_vocabulary()
        result = class_set(read, head, load_catalogs(read, vocab), vocab, base=base, changed=changed,
                           digests=digest_reader(read), marked=marked_files(git, commit_hash))
        before, p_before = parse_baseline(read(BASELINE_PATH, "base"))
        after, p_after = parse_baseline(read(BASELINE_PATH, "head"))
        if before is None or after is None:
            return _fail("cannot enforce: " + "; ".join(p_before + p_after))
        honoured_base, base_warnings = _honoured_at_base(read, base, vocab, marked_files(git, base_sha))
    except (ReadError, VocabularyError, CatalogError) as exc:
        return _fail(f"cannot enforce: {exc}")
    except Exception as exc:  # noqa: BLE001 - an enforcing gate that crashes must read RED
        return _fail(f"cannot enforce: {type(exc).__name__}: {exc}")
    if not (result.classed or before.classed or after.classed or honoured_base):
        return TagGateResult(CHECK_NAME, True, "no declared-class test and no recorded set" + _refused_note(result),
                             data={"classed": [], "problems": [], "refused": [[t, w] for t, w in result.bad]})
    digests = digest_reader(read)
    head_ids = set(head.get("untagged_tests") or []) | manifest_tagged_ids(head)
    base_ids = set(base.get("untagged_tests") or []) | manifest_tagged_ids(base)
    problems, warnings = judge(result.classed, before, after, lambda old, new: bool(
        set(digests(old, "base") or ()) & set(digests(new, "head") or ())),
        lambda test: test in head_ids, lambda test: test in base_ids, honoured_base)
    data = {"classed": sorted(result.classed), "problems": list(problems), "refused": [[t, w] for t, w in result.bad]}
    summary = (f"{len(result.classed)} classed test(s) at head, {len(before.classed)} recorded at the merge-base"
               + _refused_note(result) + "".join(f"; at the merge-base: {w}" for w in base_warnings))
    if problems:  # every one, never cut: the operator judges each line
        return TagGateResult(CHECK_NAME, False, f"{summary}; " + "; ".join(problems) + f" -> record every change in {BASELINE_PATH} "
                             "(docs/hooks-and-pipeline.md, check_classed_set_ratchet)", data=data)
    if warnings:
        return TagGateResult(CHECK_NAME, False, f"{summary}; " + "; ".join(warnings), severity=Severity.WARNING.value,
                             strict_exempt=True, data=data)
    return TagGateResult(CHECK_NAME, True, summary, data=data)
