"""The read-only verify at the end of ``release.py close-phase`` (second pass B4).

Seven questions, each answered from git and the filesystem (nothing is written, nothing is fetched): the tag exists locally and
names the release commit; the tag on ``origin`` names it too (or is not pushed yet, which is what a guided release and the waiting
pass of a driven one wait for, F1b, D113(7)); the CHANGELOG matches the tag (the F7 verifiers); the ``phase_completed`` event is committed; no decision drop is left;
the PR state fits the mode (merged when the run merges it, opened otherwise, none on the trunk); the GitHub Release page is
present, or skipped with a reason. A check that is broken is ``ok: false`` with the reason; ``verify`` never repairs.

After a squash or rebase merge the release record may name the PR's merge commit (``published_commit`` with its proof, D110): the tag
checks then accept the tag on that commit, and the PR check accepts that commit on the base, while the proof still holds
(``scripts/hooks/release_merge_proof``, the rule the release guard uses too). A record without those fields is judged as before.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.append(str(Path(__file__).resolve().parents[1] / "hooks"))  # appended: never shadow a module of the caller
import release_descent  # noqa: E402  (stdlib-only: NO_PROMPT, shared with the release guard hook)
import release_merge_proof  # noqa: E402  (stdlib-only, shared with the release guard hook)

from . import release_commit, release_paths  # noqa: E402
from .release_runner import Recorder, uv_script  # noqa: E402

AUTONOMOUS = ("autonomous", "unattended")
DROP_DIR = ".shipwright/agent_docs/decision-drops"
INBOX_DIRS = ("bullets", "routing")  # the doc inbox: a release may leave notes waiting there


def _check(name: str, ok: bool, detail: str) -> dict[str, Any]:
    return {"name": name, "ok": ok, "detail": detail}


def waits_for_merge(state: dict[str, Any]) -> bool:
    """A release on a feature branch waits for the PR merge: the tag is pushed after it (F1b). A hand-invoked one, and since unit U6
    (D113(7), operator decision 2026-11-28) a driven one too: it never merges its PR, a person does, and the master holds the phase
    until then. ``release.py push-tag`` and the closing verify ask this one question."""
    return not state.get("on_trunk", False) and state.get("mode") in ("standalone", "pipeline")


def tag_may_be_pending(state: dict[str, Any], release_status: str | None = None) -> bool:
    """At the closing verify the tag may still be off origin: the release waits (``waits_for_merge``) and a person, not this run, merges
    the PR. A driven run's close-phase allows that only in its explicit waiting pass (``--release-status waiting``): its second pass,
    after the merge, must find the tag on origin."""
    if state.get("mode") == "pipeline":
        return waits_for_merge(state) and (release_status or "").lower() == "waiting"
    return waits_for_merge(state) and state.get("autonomy") not in AUTONOMOUS


def verify(rec: Recorder, plugin_root: Path, *, version: str, state: dict[str, Any], release_status: str | None,
           release_note: str | None) -> list[dict[str, Any]]:
    root, tag = rec.cwd, f"v{version}"
    record = release_commit.read_state(root) or {}
    commit = record.get("commit") if record.get("version") == version else None
    published = proven_published(rec, record) if commit else None
    named = {c for c in (commit, published) if c}  # the commits the tag may name
    merged = f"; merge commit {published}" if published else ""
    checks: list[dict[str, Any]] = []
    local = rec.run("verify-local-tag", ["git", "rev-parse", "--verify", "-q", f"refs/tags/{tag}^{{commit}}"]).stdout.strip()
    checks.append(_check("tag_local", local in named, f"{tag} -> {local or 'missing'}; release commit {commit or 'unknown'}{merged}"))
    url = rec.run("verify-remote-url", ["git", "remote", "get-url", "--push", "origin"]).stdout.strip() or "origin"  # where a push goes
    remote = rec.run("verify-remote-tag", ["git", "ls-remote", "--tags", "--end-of-options", url, f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}"])
    shas = {line.split()[1]: line.split()[0] for line in remote.stdout.splitlines() if len(line.split()) == 2}
    pushed = shas.get(f"refs/tags/{tag}^{{}}") or shas.get(f"refs/tags/{tag}")
    driven_wait = state.get("mode") == "pipeline" and (release_status or "").lower() == "waiting"
    if pushed:  # a driven run's waiting pass with its tag already out does not wait (U6)
        checks.append({**_check("tag_remote", pushed in named and not driven_wait,
                                f"origin {tag} -> {pushed}" + ("; already pushed: the release does not wait" if driven_wait else "")), "on_origin": True})
    else:
        waiting = tag_may_be_pending(state, release_status)
        checks.append({**_check("tag_remote", waiting and remote.exit == 0, "not pushed: waits for the PR merge" if waiting else f"{tag} is not on origin"
                                + (f" ({remote.stderr.strip()})" if remote.exit else "")), "on_origin": False if remote.exit == 0 else None})  # None: origin not asked
    shared = release_paths.shared_root(plugin_root)
    tagged = rec.run("verify-tag", uv_script(plugin_root / "scripts/checks/verify_release_tag.py", "--shared-root", str(shared),
                                             "--project-root", str(root), "--version", version))
    try:
        found = json.loads(tagged.stdout)
    except ValueError:
        found = {"ok": False, "checks": {}}
    checks.append(_check("changelog_matches_tag", tagged.exit == 0 and bool(found.get("ok")), json.dumps(found.get("checks", {}))[:300] or tagged.stderr.strip()))
    event = rec.run("verify-event", ["git", "grep", "-l", "-F", "-e", '"type":"phase_completed"', "--and", "-e", '"phase":"changelog"', "--and",
                                     "-e", f'"detail":"v{version} ', "HEAD", "--", *("shipwright_events.jsonl", ".shipwright/events")])  # one event line, in the log or in a run's drop
    checks.append(_check("event_committed", event.exit == 0, f"phase_completed v{version} in HEAD" if event.exit == 0 else "no committed phase_completed event"))
    drops = sorted(str(p.relative_to(root / DROP_DIR).as_posix()) for p in (root / DROP_DIR).rglob("*")
                   if p.is_file() and not p.name.lower().startswith(("readme", "index", ".git")) and not p.name.endswith(".tmp")
                   and p.relative_to(root / DROP_DIR).parts[0] not in INBOX_DIRS) if (root / DROP_DIR).is_dir() else []
    checks.append(_check("no_decision_drops", not drops, "none left" if not drops else f"left: {', '.join(drops[:5])}"))
    status = (release_status or "").lower()
    if pushed and local and pushed != local:  # U7: origin's tag is what was published; a local tag that differs is no answer
        checks.append(_check("pr_state", False, f"{tag} on origin names {pushed[:10]}, the local tag {local[:10]}: they differ"))
    else:
        checks.append(_pr_check(rec, state, commit, published, pushed or local, waiting=status == "waiting", plugin_root=plugin_root))
    if status in ("ok", "exists"):
        checks.append(_check("release_page", True, f"{status}: {release_note or 'url reported'}"))
    elif status == "waiting" and not tag_may_be_pending(state, status):  # only a release a person still has to merge waits
        checks.append(_check("release_page", False, "waiting: this release does not wait for a merge"))
    elif status in ("skipped", "failed", "waiting"):
        checks.append(_check("release_page", bool(release_note), f"{status}: {release_note or 'no reason given'}"))
    else:
        checks.append(_check("release_page", False, "no release page status was reported (--release-status)"))
    return checks


def proven_published(rec: Recorder, record: dict[str, Any]) -> str | None:
    """The record's merge commit when it claims one and the proof holds (``release_merge_proof``); no git call when it claims none."""
    def git(*args: str) -> tuple[int, str]:
        done = rec.run("verify-proof", ["git", *args])
        return done.exit, done.stdout

    return release_merge_proof.proven(git, record) if release_merge_proof.claimed(record) else None


def _pr_check(rec: Recorder, state: dict[str, Any], commit: str | None, published: str | None = None, tagged: str = "",
              *, waiting: bool = False, plugin_root: Path | None = None) -> dict[str, Any]:
    if state.get("on_trunk"):
        return _check("pr_state", not state.get("pr_url"), "released on the trunk: no PR")
    if not state.get("pr_url"):
        return _check("pr_state", False, "released from a feature branch but no PR was opened")
    pipeline = state.get("mode") == "pipeline"
    if pipeline and waiting:  # U6: a driven run's waiting pass is checked, not believed: the PR is open, the release not on the base yet
        pr = _pr_state(rec, plugin_root, state["pr_url"])
        if pr != "OPEN":  # a squash merge leaves the release commit off the base: only the host can say the PR is still open
            return _check("pr_state", False, {"MERGED": "the PR is merged already: run push-tag, it proves the merge and pushes the tag",
                                              "CLOSED": "the PR was closed without a merge: the release does not wait"}.get(
                                                  pr, f"unknown: cannot tell whether the PR is open ({pr or 'no answer'})"))
        reached, base, detail = on_base(rec, state, commit)
        return _check("pr_state", reached is False, f"PR open, the release is not on {base} yet: {state['pr_url']}" if reached is False
                      else (f"the release commit is on {base} already: it does not wait" if reached else f"unknown: {detail}"))
    if not pipeline and (state.get("mode") != "standalone" or state.get("autonomy") not in AUTONOMOUS):  # a guided run: a person merges
        return _check("pr_state", True, f"PR opened, left for the merge: {state['pr_url']}")
    if published and tagged == published:  # a squash or rebase merge: the tag names the proven merge commit, so that must be on the base
        (reached, base, detail), what = on_base(rec, state, published), f"the release's merge commit {published[:10]}"
    else:
        (reached, base, detail), what = on_base(rec, state, commit), "the release commit"
    if reached is None:
        return _check("pr_state", False, f"unknown: cannot tell whether {what} reached {base} ({detail})")
    told = "the PR is merged before the release closes" if pipeline else "this run merges its PR"
    return _check("pr_state", reached, f"{what} is on {base} (origin)" if reached else f"{told}, but {what} is not on {base}")


def _pr_state(rec: Recorder, plugin_root: Path | None, url: str) -> str:
    """The PR's state on the host (``OPEN``, ``MERGED``, ``CLOSED``), through the test seam; ``""`` when it cannot be read."""
    number = url.rstrip("/").rsplit("/", 1)[-1]  # the PR this release opened in this repository: its number names it to gh
    try:
        argv = release_paths.gh(plugin_root, "pr", "view", number if number.isdigit() else url, "--json", "state") if plugin_root else None
    except release_paths.GhUnavailable as exc:  # U7: named in the check's detail, never a traceback
        return f"gh unavailable: {exc}"
    done = rec.run("verify-pr-state", argv) if argv else None
    try:
        found = json.loads(done.stdout) if done and done.exit == 0 else {}
    except ValueError:
        found = {}
    return str(found.get("state") or "").upper() if isinstance(found, dict) else ""


def fetch_base(rec: Recorder, state: dict[str, Any], prefix: str = "verify") -> tuple[str, Any]:
    """``(base, fetch result)``: the PR's base branch, fetched from the push URL into FETCH_HEAD (no ref, no tree moves). ``prefix``
    names the recorded calls (``verify-base``, ``verify-remote-url``, ``verify-fetch``), so each caller's trace stays its own.
    U7: fetched as ``refs/heads/<base>`` (a same-named tag cannot answer), never waiting on a login, with a timeout."""
    base = state.get("base_branch") or state.get("trunk") or rec.run(f"{prefix}-base", ["git", "symbolic-ref", "--short", "-q", "refs/remotes/origin/HEAD"]).stdout.strip().removeprefix("origin/") or "main"
    url = rec.run(f"{prefix}-remote-url", ["git", "remote", "get-url", "--push", "origin"]).stdout.strip() or "origin"  # where a push goes, like the tag check
    return base, rec.run(f"{prefix}-fetch", ["git", "-c", "credential.interactive=never", "fetch", "--quiet", "--end-of-options", url,
                                            f"refs/heads/{base}"], env=release_descent.NO_PROMPT, timeout=120)


def on_base(rec: Recorder, state: dict[str, Any], commit: str | None) -> tuple[bool | None, str, str]:
    """``(reached, base, detail)``: is the release commit on the PR's base branch on origin? ``None`` = cannot tell (no commit, no
    fetch, or git could not answer: unknown is not "not merged"). Only FETCH_HEAD moves, never a ref or the tree."""
    base, fetched = fetch_base(rec, state)
    ancestry = rec.run("verify-merged", ["git", "merge-base", "--is-ancestor", commit or "", "FETCH_HEAD"]) if commit and fetched.exit == 0 else None
    if ancestry is None or ancestry.exit not in (0, 1):
        return None, base, (fetched.stderr or (ancestry.stderr if ancestry else "")).strip()[:120] or ("git could not tell" if commit else "no release commit recorded")
    return ancestry.exit == 0, base, ""
