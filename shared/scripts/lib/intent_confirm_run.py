"""Confirm the open elements of ``intent.md`` from ANY open session and deliver the result (intent pyramid, U2d).

Before this, an element was added as ``assumption`` in one iterate and confirmed in a second one: the recorder
(``intent_confirmation_hook``) writes into the tree the session's run pointer names, so the dialog had to run inside an iterate's own
worktree, and the confirmed mark had to ride a PR of its own. ``prepare`` gives the CALLING session its own worktree and run pointer
(the recorder then writes into that worktree, nothing else about it changes); ``deliver`` runs the existing ``confirm`` step, commits only
``intent.md`` and the records, pushes, opens the PR and hands it to ``deliver_pr.py``. The recorder, its chain and the F11 rule are untouched.

Never writes a record and never sets ``confirmed`` by itself: the status flips only through ``intent_draft.confirm_doc``, which asks the
F11 rule per element. Pure helpers take explicit roots so tests need no live git remote.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from lib.atomic_write import durable_atomic_write
from lib.git_base import is_worktree, main_repo_root
from lib.intent_active_root import _pointer
from lib.intent_draft import confirm_doc
from lib.intent_parser import INTENT_RELPATH, parse_intent
from lib.intent_confirmation import CONFIRM_DIR_REL
from lib.iterate_entry import sanitize_run_id_for_filename
from lib.run_pointer_by_run import retire_by_run_pointer

SLUG_PREFIX = "intent-confirm-"
_OWN_SLUG = re.compile(r"intent-confirm-\d{8}-\d{6}-[0-9a-f]{6}")      # exactly the shape prepare generates: an ordinary iterate that merely starts with the prefix is not ours
_SCRIPTS = Path(__file__).resolve().parent.parent


def _git(root: Path, *argv: str, data: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *argv], capture_output=True, text=True, encoding="utf-8", errors="replace", input=data, timeout=180, check=False)


def default_branch(root: Path) -> str:
    """The default branch from origin/HEAD, else ``main``."""
    return _git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").stdout.strip().removeprefix("origin/") or "main"


def open_ids(intent_text: str) -> list[str]:
    doc = parse_intent(intent_text)
    return [e["id"] for key in ("intent", "non_goals", "capabilities", "scenarios") for e in doc[key] if e["status"] == "assumption"]


def teardown(main_root: Path, root: Path, branch: str, session_id: str) -> list[str]:
    """Remove an unused worktree and its branch, and this session's pointer when it names this worktree. Returns the problems
    (empty = clean); on a failed removal the pointer stays, so the leftover is still findable. Callers never tear down a branch that carries commits."""
    problems = []
    gone = _git(main_root, "worktree", "remove", "--force", str(root))
    if gone.returncode != 0 and root.is_dir():      # Windows: git may drop its record but fail on a file a scanner still holds
        shutil.rmtree(root, ignore_errors=True)
        _git(main_root, "worktree", "prune")
        if not root.exists():
            gone = subprocess.CompletedProcess([], 0, "", "")
    if gone.returncode != 0:
        problems.append(f"worktree not removed: {gone.stderr.strip()[-200:]}")
    elif (cut := _git(main_root, "branch", "-D", branch)).returncode != 0:
        problems.append(f"branch not deleted: {cut.stderr.strip()[-200:]}")
    ptr = _pointer(main_root, session_id)
    if not problems and ptr and Path(str(ptr.get("worktree_path") or "")).resolve() == root.resolve():
        (main_root / ".shipwright" / "iterate_active" / f"{sanitize_run_id_for_filename(session_id)}.json").unlink(missing_ok=True)
        retire_by_run_pointer(main_root, str(ptr.get("run_id") or ""))
    return problems


def is_own(slug: str) -> bool:
    return _OWN_SLUG.fullmatch(slug) is not None


def live_run(main_root: Path, session_id: str) -> dict | None:
    """The session's pointer when its worktree still exists, else ``None``. F11 retires the pointer only at delivery, so a surviving
    pointer is an unfinished run even after its iterate entry (F5c) was written: such a run is never overwritten."""
    ptr = _pointer(main_root, session_id)
    if not ptr or not isinstance(ptr.get("worktree_path"), str) or not Path(ptr["worktree_path"]).is_dir():
        return None
    return ptr


def _pr_merged(root: Path, branch: str) -> bool:
    done = subprocess.run(["gh", "pr", "view", branch, "--json", "state", "-q", ".state"], cwd=root, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=60, check=False)
    return done.returncode == 0 and done.stdout.strip() == "MERGED"


def own_commits(root: Path, base: str, run_id: str) -> list[str]:
    """Commits of this run's own confirmation (the ``Run-ID`` trailer ``commit_push_pr`` writes), never inferred from "ahead of origin"."""
    return _git(root, "log", "--format=%H", f"--grep=^Run-ID: {run_id}$", f"origin/{base}..HEAD").stdout.split()


def foreign_commits(root: Path, base: str) -> list[str]:
    """Subjects of commits on the branch that are neither this command's nor the triage-outbox sweep every new iterate branch starts with."""
    rows = _git(root, "log", "--format=%s", f"origin/{base}..HEAD").stdout.splitlines()
    return [r for r in rows if not r.startswith(("chore(intent): confirm", "chore(triage): sweep"))]


def dirty_answers(root: Path) -> list[str]:
    """Uncommitted changes to intent.md or the records (answers a resume would not commit and a teardown would destroy)."""
    out = _git(root, "status", "--porcelain", "-uall", "-z", "--", INTENT_RELPATH, CONFIRM_DIR_REL).stdout.split("\0")
    return [e[3:] for e in out if len(e) > 3]


def verify_commit(root: Path, run_id: str, head: str) -> str | None:
    """The F11 intent check over the commit (append-only records, a confirmed element removed or reworded, drift): the problems, or ``None``.
    The confirm step alone only reads the elements still in the file."""
    from tools.verifiers.intent_confirmation_check import check_intent_confirmation
    res = check_intent_confirmation(root, run_id, head)
    return None if res.ok is not False else res.detail


def prepare(project_root: Path, session_id: str, clock=time.gmtime) -> dict:
    """Give this session its own worktree and pointer, or resume the one an earlier ``prepare`` of this session made.

    ``{"status": "ready", project_root, run_id, branch, open}``; ``"nothing_open"`` (worktree removed again);
    ``"refused"`` when the session is inside another unfinished run (its pointer would be overwritten: finish that run first).
    """
    main_root = main_repo_root(project_root)
    ptr = live_run(main_root, session_id)
    if ptr and not is_own(str(ptr.get("slug") or "")):
        return {"status": "refused", "reason": f"this session is inside the unfinished run {ptr.get('run_id')}: finish it, or run this command in another session"}
    if ptr and _pr_merged(Path(ptr["worktree_path"]), str(ptr.get("branch") or "")):      # an earlier delivery merged but its cleanup failed
        if (left := teardown(main_root, Path(ptr["worktree_path"]), str(ptr["branch"]), session_id)):
            return {"status": "refused", "reason": f"the earlier confirmation is merged but its worktree could not be removed: {left[0]}"}
        ptr = None
    if ptr:
        root = Path(ptr["worktree_path"])
        return {"status": "ready", "project_root": str(root), "run_id": ptr["run_id"], "branch": ptr["branch"], "open": open_ids((root / INTENT_RELPATH).read_text(encoding="utf-8", errors="replace"))}
    now = clock()
    slug = f"{SLUG_PREFIX}{time.strftime('%Y%m%d-%H%M%S', now)}-{hashlib.sha256(session_id.encode()).hexdigest()[:6]}"
    run_id = f"iterate-{time.strftime('%Y-%m-%d', now)}-{slug}"
    done = subprocess.run([sys.executable, str(_SCRIPTS / "tools" / "setup_iterate_worktree.py"), "--project-root", str(main_root), "--slug", slug,
                           "--run-id", run_id, "--session-id", session_id], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, check=False)
    if done.returncode != 0:
        return {"status": "refused", "reason": f"worktree setup failed (exit {done.returncode}): {done.stderr.strip()[-400:]}"}
    info = json.loads(done.stdout)
    root, branch = Path(info["project_root"]), info["branch"]
    target = root / INTENT_RELPATH
    if not target.is_file():
        teardown(main_root, root, branch, session_id)
        return {"status": "refused", "reason": f"{INTENT_RELPATH} does not exist on the default branch: no intent declared"}
    ids = open_ids(target.read_text(encoding="utf-8", errors="replace"))
    if not ids:
        teardown(main_root, root, branch, session_id)
        return {"status": "nothing_open"}
    return {"status": "ready", "project_root": str(root), "run_id": run_id, "branch": branch, "open": ids}


def stray_paths(root: Path) -> list[str]:
    """Changed paths outside ``intent.md``, the record folder and the run's own timing mark (a file git does not ignore)."""
    out = _git(root, "status", "--porcelain", "-uall", "-z").stdout.split("\0")
    paths, skip = [], False
    for e in out:
        if skip:                    # the original path of a rename or copy has no status prefix
            skip = False
            continue
        if len(e) > 3:
            paths.append(e[3:])
            skip = e[0] in "RC" or e[1] in "RC"
    return [p for p in paths if p != INTENT_RELPATH and not p.startswith(CONFIRM_DIR_REL + "/")
            and not (p.startswith(".shipwright/agent_docs/iterates/") and p.endswith(".phase_timings.jsonl"))]      # the scope mark setup stamps: run scaffolding, never committed here


def confirm(root: Path) -> dict:
    """Run the existing confirm step in ``root``. ``{"status": "confirmed"|"nothing_confirmed"|"unresolved", report}``; writes ``intent.md`` only on success."""
    from tools.intent_write import _read, _record_files
    target = root / INTENT_RELPATH
    text = _read(target)
    if text is None:
        return {"status": "refused", "reason": f"{INTENT_RELPATH} does not exist"}
    new_text, report = confirm_doc(text, _record_files(root))
    if report["unresolved"]:
        return {"status": "unresolved", "report": report}
    if not report["confirmed"] and not report["dropped"]:
        return {"status": "nothing_confirmed", "report": report}
    durable_atomic_write(target, new_text)
    return {"status": "confirmed", "report": report}


def commit_push_pr(root: Path, run_id: str, branch: str, report: dict, resume: bool = False) -> dict:
    """Commit the two allowed paths, push the ``iterate/*`` branch, open the PR. Returns ``{status, pr, head, repo}`` or ``{status: "refused"}``."""
    ids = ", ".join(report["confirmed"]) or "none"
    dropped = ", ".join(report["dropped"])
    subject = f"chore(intent): confirm {ids}" + (f", drop {dropped}" if dropped else "")
    body = ("Confirmed by the operator in a recorded dialog (confirmation hook records under .shipwright/intent-confirmations.d/).\n"
            f"Confirmed: {ids}\n" + (f"Dropped (unticked non-goals): {dropped}\n" if dropped else "") + f"Left as assumption: {', '.join(report['left_assumption']) or 'none'}\n")
    if resume:                      # the commit already exists (an earlier deliver failed after it): never recommit, never tear down
        subject = _git(root, "log", "-1", "--format=%s").stdout.strip()
    else:
        if (added := _git(root, "add", "--", INTENT_RELPATH, CONFIRM_DIR_REL)).returncode != 0:
            return {"status": "refused", "reason": f"git add failed: {added.stderr.strip()}"}
        message = f"{subject}\n\n{body}\nRun-ID: {run_id}\nCo-Authored-By: Claude <noreply@anthropic.com>\n"
        if (made := _git(root, "commit", "-F", "-", data=message)).returncode != 0:
            return {"status": "refused", "reason": f"git commit failed: {(made.stdout + made.stderr).strip()[-600:]}"}
    head = _git(root, "rev-parse", "HEAD").stdout.strip()
    if (why := verify_commit(root, run_id, head)) is not None:
        return {"status": "refused", "reason": f"the intent check refuses the commit, nothing was pushed (the commit stays on {branch}): {why}", "head": head}
    if (pushed := _git(root, "push", "-u", "origin", branch)).returncode != 0:
        return {"status": "refused", "reason": f"push failed: {pushed.stderr.strip()[-400:]}", "head": head}
    found = subprocess.run(["gh", "pr", "view", branch, "--json", "url", "-q", ".url"], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, check=False)
    pr = found if found.returncode == 0 and found.stdout.strip() else subprocess.run(["gh", "pr", "create", "--base", default_branch(root), "--head", branch, "--title", subject, "--body-file", "-"], cwd=root, input=body,
                        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, check=False)
    if pr.returncode != 0:
        return {"status": "refused", "reason": f"gh pr create failed: {pr.stderr.strip()[-400:]}", "head": head}
    repo = subprocess.run(["gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"], cwd=root, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=60, check=False).stdout.strip()
    return {"status": "pr_open", "pr": pr.stdout.strip().splitlines()[-1], "head": head, "repo": repo}


def deliver(project_root: Path, run_id: str, session_id: str) -> dict:
    """confirm, commit, push, PR, then ``deliver_pr.py`` (auto-merge armed, watched until MERGED)."""
    root = project_root.resolve()
    branch = _git(root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if not is_worktree(root) or not branch.startswith("iterate/") or not is_own(branch.removeprefix("iterate/")):
        return {"status": "refused", "reason": f"{root} is not an intent-confirm worktree (branch {branch!r})"}
    main_root = main_repo_root(root)
    ptr = _pointer(main_root, session_id)
    if not ptr or Path(str(ptr.get("worktree_path") or "")).resolve() != root:
        return {"status": "refused", "reason": f"this session's run pointer does not name {root} ({(ptr or {}).get('run_id') or 'no pointer'}): deliver from the session that prepared it"}
    base = default_branch(root)
    if (foreign := foreign_commits(root, base)):
        return {"status": "refused", "reason": "the branch carries commits that are not this command's; nothing was pushed", "commits": foreign[:5]}
    resume = bool(own_commits(root, base, run_id))      # an earlier deliver committed and then failed: carry on from that commit
    if resume and (dirty := dirty_answers(root)):
        return {"status": "refused", "reason": "an earlier commit exists and intent.md or the records changed again since; commit or discard those by hand first, nothing was removed", "paths": dirty[:10]}
    if (stray := stray_paths(root)):
        return {"status": "refused", "reason": "files other than intent.md and the records changed; nothing was committed", "paths": stray[:10]}
    # on a resume the commit already exists, so the PR body lists no confirmed ids
    done = {"status": "resumed", "report": {"confirmed": [], "dropped": [], "left_assumption": []}} if resume else confirm(root)
    if done["status"] == "nothing_confirmed":
        done["cleanup"] = teardown(main_root, root, branch, session_id)
    if done["status"] in ("nothing_confirmed", "refused", "unresolved"):
        return done
    sent = commit_push_pr(root, run_id, branch, done["report"], resume)
    if sent["status"] != "pr_open":
        return sent
    cmd = [sys.executable, str(_SCRIPTS / "tools" / "deliver_pr.py"), "--pr", sent["pr"], "--repo", sent["repo"], "--project-root", str(root),
           "--run-id", run_id, "--head-branch", branch, "--base-branch", base, "--verified-commit", sent["head"]]
    delivered = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600, check=False)
    ok = delivered.returncode == 0
    cleanup = teardown(main_root, root, branch, session_id) if ok else []      # merged and green: the worktree holds nothing else, so it goes
    return {"cleanup": cleanup, "status": "delivered" if ok else "not_delivered", "exit_code": delivered.returncode, "pr": sent["pr"],
            "report": done["report"], "detail": (delivered.stdout + delivered.stderr).strip()[-800:]}


__all__ = ["confirm", "deliver", "live_run", "open_ids", "prepare", "stray_paths", "teardown"]
