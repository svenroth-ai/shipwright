#!/usr/bin/env python3
"""Deliver the recomputed compliance evidence documents. Three ways, one producer.

* ``--stage``   the **release** path. Regenerate, verify, ``git add`` exactly the
  seven, and print the pathspec the release commit must use.
* ``--pr``      the **on-demand** path. Same producer on a branch off a freshly
  fetched default branch, take-the-set so nothing else can ride along, then an
  ordinary pull request under the operator's own ``gh`` login.
* ``--restore`` reset the seven to ``HEAD``. The changelog skill's
  phase-completion call regenerates them a second time — unstamped, at a
  different commit — and without this the release ends with a permanently dirty
  worktree (external review, openai/high).

There is **no robot with write access to the default branch** anywhere in this
file: no key, no secret, no ruleset bypass, no workflow, and nothing that runs in
CI. Both delivery paths go through a pull request a human opens and reviews. That
is the whole point of the path this implements — decision paper:
``.shipwright/planning/iterate/2026-07-30-derived-snapshots-decision.md``.

Recompute-and-verify lives in :mod:`tools.compliance_refresh_produce`; which paths
and why in :mod:`lib.compliance_refresh`; what each document then claims about
itself in :mod:`tools.compliance_provenance`; the git primitives and the whole
on-demand PR protocol in :mod:`tools.compliance_delivery`.

Trusted use only. Every ``git`` / ``gh`` call is an argv list, never a shell
string, and every value that reaches a ref name or a provenance banner is
validated first.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# UNCONDITIONAL — see the note in `tools/compliance_refresh_produce.py` (ADR-045).
_SCRIPTS_DIR = Path(__file__).resolve().parent.parent  # shared/scripts
sys.path.insert(0, str(_SCRIPTS_DIR))

from lib.compliance_audit_spawn import spawn_compliance_audit  # noqa: E402
from lib.compliance_refresh import REFRESH_SET, release_commit_note  # noqa: E402
from lib.events_sentinel import evidence_refusal  # noqa: E402
from source_state import parse_banner_line, safe_commit, safe_run_id  # noqa: E402
from tools.compliance_delivery import deliver_pr, preflight_pr  # noqa: E402
from tools.compliance_git import (  # noqa: E402
    index_entries,
    restore_index,
    restore_to_head,
    staged_difference,
    write_back,
)
from tools.compliance_adopt_stamp import deliver_stamp_adopted  # noqa: E402
from tools.compliance_refresh_produce import approved_documents, git, produce  # noqa: E402
from tools import release_audit_flow as audit_flow  # noqa: E402
from tools import release_audit_candidate as candidate, release_dashboard  # noqa: E402

__all__ = ["deliver_stage", "main", "verify_commit"]


def verify_commit(root: Path, sha: str) -> dict:
    """Assert the COMMIT carries the stamp. The only check that reads the artifact.

    ``git commit -- <pathspec>`` commits the contents of the matching files
    **without recording the changes already staged** — it reads the WORKING TREE.
    Every other check in this change reads the index, so a writer touching
    ``.shipwright/compliance/*.md`` between Step 5.5 and Step 6 — a Stop hook, a
    background ``update_compliance``, a second session — substitutes unstamped
    bytes into the release commit while the tool's JSON and every test still say
    ``stamped: [...]``.

    That is the Stage-1 HIGH-1 defect one step downstream of where it was fixed,
    and it is invisible for exactly the reason HIGH-1 was: the run's own evidence
    is a return value rather than the artifact (Stage-3 doubt D2). So this reads
    the artifact.
    """
    missing: list[str] = []
    for rel in sorted(REFRESH_SET):
        if not rel.endswith(".md"):
            continue  # the two .json members carry no banner by design
        blob = git(root, "show", f"{sha}:{rel}")
        if blob.returncode != 0:
            continue  # absent from this commit — the pathspec is presence-filtered
        state = parse_banner_line(blob.stdout or "")
        if state is None or not state.base:
            missing.append(rel)
    return {
        "status": "verified" if not missing else "unstamped_in_commit",
        "commit": sha, "unstamped": missing,
    }


def deliver_stage(
    root: Path, result: dict, payload: dict[str, bytes], release: str | None,
) -> dict:
    """Write the stamped bytes back, stage exactly the seven, hand back the pathspec.

    Staging alone does NOT bound the release commit: ``git add`` is additive, so
    anything an earlier step or the operator already staged would ride an
    unqualified ``git commit`` (external review, openai/high). The boundary is
    therefore the COMMIT, and the printed pathspec is what makes it exact
    whatever else the index holds.
    """
    write_back(root, payload)
    staged = staged_difference(root, sorted(REFRESH_SET))
    if staged is None:
        result["status"] = "stage_failed"
        result["detail"] = ("git could not stage the evidence paths — do NOT tag; "
                            "the release commit would carry stale documents")
        return result
    result["staged"] = staged
    # The EVIDENCE paths only — this tool owns the seven, not the release's own
    # artifacts (CHANGELOG.md, the folded decision log, the ADR folder), which the
    # changelog skill adds itself. Naming them here would make the tool the owner
    # of a list it cannot maintain.
    #
    # PRESENCE-FILTERED: `git commit -- <pathspec>` aborts outright on a path that
    # matches no file, and a project cutting its first release has never run a CI
    # scan, so `ci-security.json` does not exist — the printed command would fail
    # with `fatal: pathspec ... did not match any files` and commit nothing
    # (Stage-3 doubt D7). Every test fixture commits all seven, so this was
    # invisible.
    result["evidence_pathspec"] = [
        rel for rel in sorted(REFRESH_SET) if (root / rel).is_file()]
    if release:
        result["note"] = release_commit_note(release)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Recompute the compliance evidence documents and deliver them")
    parser.add_argument("--project-root", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--stage", action="store_true",
                      help="regenerate and stage the seven for the release commit")
    mode.add_argument("--pr", action="store_true",
                      help="regenerate on a fresh branch and open a documents-only PR")
    mode.add_argument("--restore", action="store_true",
                      help="reset the seven to HEAD after the release phase-completion regen")
    mode.add_argument("--verify-commit", metavar="SHA", default=None,
                      help="assert the named commit really carries the stamp — "
                           "`git commit -- <paths>` reads the WORKTREE, so the index "
                           "checks everything else does prove nothing about it")
    parser.add_argument("--release-audit", action="store_true",
                        help="on a verified commit, also run the release-authority lifecycle audit (full A-I, "
                             "may converge the backlog). Release-only: never pass it from adopt Step H")
    mode.add_argument("--stamp-adopted", action="store_true",
                      help="stamp the seeded evidence at onboarding with the commit "
                           "the repository was read at (--base). Does NOT recompute "
                           "and never resolves HEAD — only the caller knows that "
                           "commit")
    parser.add_argument("--release-path", action="append", default=[],
                        help="--stage --release: a path the release commit will carry (repeatable); the audit before the "
                             "commit refuses a dirty path outside them")
    parser.add_argument("--expect-open-ids", default=None,
                        help="comma list of the open-finding check ids the release audit is expected to report "
                             "(the pre-commit audit's); a different set is recorded as unverified, never as a stop")
    parser.add_argument("--base", default=None,
                        help="the commit onboarding read, for --stamp-adopted. "
                             "PASSED IN, never observed: at Step H this process's "
                             "HEAD equals it only if nothing has committed since")
    parser.add_argument("--release", default=None,
                        help="the release this ships with, e.g. v0.5.2. PASSED IN — the "
                             "tag does not exist yet at the moment this runs")
    parser.add_argument("--run-id", default="compliance-docs-refresh")
    parser.add_argument("--allow-shrink", action="store_true",
                        help="waive the ratio content floor for a legitimate large removal")
    parser.add_argument("--allow-shrink-only", action="append", default=[], metavar="PATH",
                        help="waive it for this document only (repeatable)")
    args = parser.parse_args(argv)
    shrink = args.allow_shrink or approved_documents(args.allow_shrink_only, parser.error)
    if args.release_audit and not args.verify_commit:
        parser.error("--release-audit requires --verify-commit (it gates the release "
                     "audit on a verified evidence commit)")
    root = Path(args.project_root).resolve()

    refusal = None if args.restore else evidence_refusal(root, "refresh_compliance_docs")
    if refusal:  # S7 sentinel: no release evidence for a layout this plugin does not understand
        print(json.dumps(refusal, indent=2))
        return 1

    if args.verify_commit:
        sha = safe_commit(args.verify_commit)
        if not sha:
            parser.error(f"--verify-commit {args.verify_commit!r} is not a commit")
        report = verify_commit(root, sha)
        if report["status"] == "verified" and args.release_audit:
            lifecycle = Path(__file__).resolve().parent / "audit_compliance_lifecycle.py"
            expected = [i.strip() for i in args.expect_open_ids.split(",") if i.strip()] if args.expect_open_ids is not None else None
            audit_flow.run(root, sha, report, lifecycle=lifecycle, spawn=spawn_compliance_audit,
                              release_hint=args.release, expected_ids=expected)
        print(json.dumps(report, indent=2))
        # A release audit that did not complete never stops the tag (operator decision 2, agent-docs); a bad stamp does.
        return 0 if report["status"] in ("verified", "verified_release_audit_incomplete") else 1

    if args.restore:
        moved, unresolved = restore_to_head(root)
        # At Step 8 of a release this is the difference between "the committed
        # stamped copies won" and "the worktree still holds the second, unstamped
        # regeneration". Reporting both identically is how the operator tags on a
        # tree that disagrees with what shipped (Stage-2 code review, low).
        print(json.dumps({
            "status": "restored" if not unresolved else "restore_incomplete",
            "restored": moved, "unresolved": unresolved,
        }, indent=2))
        return 0 if not unresolved else 1

    # Onboarding's delivery returns HERE, before the `rev-parse HEAD` below: it must never resolve HEAD.
    if args.stamp_adopted:
        report = deliver_stamp_adopted(root, args.base)
        print(json.dumps(report, indent=2))
        # `no_base` is a success (a repository with no commits can be onboarded). `partial` and
        # `no_documents` must exit non-zero, or a wrapper commits a half-stamped or empty set.
        return 0 if report["status"] in ("ok", "no_base") else 1

    # A documents-only branch shipped with no release: refuse rather than claim one.
    if args.pr and args.release:
        parser.error("--release belongs to the release delivery; a documents-only "
                     "PR ships with no release and must not claim one")
    release = safe_run_id(args.release) if args.release else None
    if args.release and release is None:
        parser.error(f"--release {args.release!r} is not a single usable token")

    result: dict = {}
    if args.pr:
        refusal = preflight_pr(root, result)
        if refusal:
            print(json.dumps({"status": "refused", "detail": refusal}, indent=2))
            return 2
    base_sha = safe_commit((git(root, "rev-parse", "HEAD").stdout or "").strip())
    if not base_sha:
        print(json.dumps({"status": "refused", "detail": "HEAD did not resolve"},
                         indent=2))
        return 2

    # Everything that can leave regenerated-AND-STAGED content behind lives inside
    # this boundary. `regenerate_tracked_snapshots` stages what it writes, so an
    # uncaught raise — an ImportError from the compliance plugin, a producer
    # exception — would hand the operator a dirty index and a traceback, and the
    # NEXT run would then refuse preflight over changes they never made (Stage-2
    # code review, medium).
    dashboard_before = None  # C1: set once the release writes the dashboard
    index_before = index_entries(root)  # F8: what the index held, so a refusal can unstage what this run staged
    slot_before = audit_flow.promote(root)[1]  # the documents render the record the commit carries
    try:
        produced, payload = produce(
            root, args.run_id, base_sha, release, allow_shrink=shrink)
        produced.update(result)
        produced["run_id"] = args.run_id
        if produced["status"] != "ok":
            # `produce` has already rewound the seven to the state it FOUND them
            # in, so nothing untrusted is left for the next `git add` to pick up.
            # Deliberately not `restore_to_head`: that resets to HEAD and would
            # discard an operator edit while cleaning up after a refusal that was
            # not theirs (external code review, openai/medium). F8: the index too.
            produced["unstaged"], produced["unstage_failed"] = restore_index(root, index_before)
            audit_flow.unpromote(root, slot_before)
            print(json.dumps(produced, indent=2))
            return 1

        slot = audit_flow.record_bytes(root)
        delivered = (deliver_pr(root, produced, payload, slot) if args.pr
                     else deliver_stage(root, produced, payload, release))
        if not args.pr:
            audit_flow.stage_record(root, delivered)
            if release and delivered.get("status") == "ok":   # A1b: the audit runs BEFORE the commit and the documents name it
                dashboard_before = release_dashboard.snapshot(root, git)
                dashboard = release_dashboard.stage(root, release, git)   # C1: written before the audit and the commit
                delivered = candidate.run(root, delivered, release=release, run_id=args.run_id, base_sha=base_sha, paths=args.release_path,
                                          allow_shrink=shrink, deliver=deliver_stage, spawn=spawn_compliance_audit,
                                          lifecycle=Path(__file__).resolve().parent / "audit_compliance_lifecycle.py")
                delivered = release_dashboard.report(delivered, dashboard)   # after: the audit pass rebuilds the pathspec
        if delivered.get("status") != ("pr_opened" if args.pr else "ok"):
            if not args.pr:   # the seven are staged by deliver_stage: unstage them; the tree still holds the regenerated documents
                delivered["unstaged"], delivered["unstage_failed"] = restore_index(root, index_before)
                release_dashboard.rewind(root, dashboard_before, git, delivered)
            audit_flow.unpromote(root, slot_before)
    except Exception as exc:  # noqa: BLE001 — a crash must still leave a clean tree
        # HEAD-resetting, and deliberately, even though `produce` argues the
        # opposite for its own refusals (Stage-3 doubt D5). The difference is what
        # is known: a refusal happens with `produce`'s found-state snapshot in
        # hand, so it can rewind precisely; a crash happens with that frame gone
        # and the tree in an unknown partial state, where "leave no untrusted
        # regenerated content staged" is the only guarantee still worth making.
        # The cost is stated rather than hidden: an uncommitted operator edit to
        # one of the seven does not survive a crash here.
        moved, unresolved = restore_to_head(root)
        crashed = {"status": "crashed", "error": f"{type(exc).__name__}: {exc}"[:400],
                   "restored": moved, "unresolved": unresolved}
        release_dashboard.rewind(root, dashboard_before, git, crashed)
        audit_flow.unpromote(root, slot_before)
        print(json.dumps(crashed, indent=2))
        return 1
    print(json.dumps(delivered, indent=2))
    return 0 if delivered["status"] in ("ok", "noop", "pr_opened") else 1


if __name__ == "__main__":
    raise SystemExit(main())
