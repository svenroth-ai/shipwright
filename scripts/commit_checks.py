#!/usr/bin/env python3
"""Commit checks of the Shipwright repository itself (not shipped to consumer projects).

    uv run scripts/commit_checks.py message <msg-file>   # git commit-msg hook
    uv run scripts/commit_checks.py staged               # git pre-commit hook
    uv run scripts/commit_checks.py landed [--base REF]  # CI on a pull request, and verify_local

`message`: a commit's first line is a Conventional Commit. Exempt: merge commits, `git revert`'s
own subject, autosquash markers and the release title.
`landed`: only the line the squash merge puts on main (the host's COMMIT_OR_PR_TITLE): the PR
title when the PR has several commits, else that commit's first line. Autosquash markers and merge
subjects do not pass there; the dependency bot does. `staged`: no environment file is committed, every new forward migration
has its rollback file in `_rollback/`, and no rollback file sits among the forward migrations.

Exit 0 = ok (or no PR title to read yet, said on stderr), 1 = a violation (named on stderr),
2 = the check could not read what it needs.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath

TYPES = ("feat", "fix", "docs", "style", "refactor", "perf", "test", "build", "ci", "chore", "revert")
CONVENTIONAL = re.compile(rf"^(?:{'|'.join(TYPES)})(?:\([^()]+\))?!?: \S")
#: Subjects git or this repository's release tooling writes itself; they may land on main.
#: A new automated committer that cannot write a Conventional Commit is added here, with a test.
EXEMPT = re.compile(r'^(?:Revert "|Reapply "|Release v\d+\.\d+\.\d+(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?(?: \(#\d+\))?$)')
#: Markers of a commit that is meant to be folded away: fine on a branch, never on main.
AUTOSQUASH = re.compile(r"^(?:fixup|squash|amend)! ")
#: The host's event payload and `gh` spell the bot differently.
EXEMPT_AUTHORS = ("dependabot[bot]", "app/dependabot")
ENV_EXAMPLE_PARTS = {"example", "sample", "template", "dist"}
#: Used when the project's stack profile declares no migrations folder.
DEFAULT_MIGRATIONS_DIR = "supabase/migrations"
_SHARED_SCRIPTS = Path(__file__).resolve().parents[1] / "shared" / "scripts"


class Unreadable(RuntimeError):
    """git could not answer; the check has no verdict."""


def _git(*args: str, stdin: str | None = None) -> str:
    done = subprocess.run(
        ["git", *args], input=stdin, capture_output=True, text=True,
        encoding="utf-8", errors="replace", check=False,
    )
    if done.returncode != 0:
        raise Unreadable(f"git {' '.join(args)} failed: {done.stderr.strip()}")
    return done.stdout


def _first_line(message: str) -> str:
    return next((ln.rstrip() for ln in message.lstrip("\ufeff").splitlines() if ln.strip()), "")


def lands_ok(line: str) -> bool:
    """May this line stand on main?"""
    return bool(CONVENTIONAL.match(line) or EXEMPT.match(line))


def subject_ok(subject: str) -> bool:
    """May this line be committed on a branch?"""
    return lands_ok(subject) or bool(AUTOSQUASH.match(subject))


def _explain(line: str, what: str, repair: str = "") -> str:
    shown = line.replace("##[", "## [")  # a PR title is outside text; no log commands from it
    return "\n".join(filter(None, [
        f"commit check: {what} is not a Conventional Commit:",
        f"  > {shown}",
        f"Expected `type(scope): summary` (scope optional), type one of: {', '.join(TYPES)}.",
        repair,
    ]))


def check_message(msg_file: str) -> list[str]:
    try:
        _git("rev-parse", "-q", "--verify", "MERGE_HEAD")
        return []  # a merge commit keeps git's own subject
    except Unreadable:
        pass
    raw = Path(msg_file).read_text(encoding="utf-8-sig", errors="replace")
    # git sets GIT_EDITOR=: when no editor opens (-m, -F); it then keeps lines starting with '#'.
    # Default cleanup only: a configured `commit.cleanup` or `--cleanup` is not read.
    kept = raw if os.environ.get("GIT_EDITOR") == ":" else _git("stripspace", "--strip-comments", stdin=raw)
    subject = _first_line(kept)
    # An empty message is git's own refusal, not this check's.
    return [] if not subject or subject_ok(subject) else [_explain(subject, "the first line")]


def _on_pull_request_run() -> bool:
    return bool(os.environ.get("GITHUB_ACTIONS")) and os.environ.get("GITHUB_EVENT_NAME") == "pull_request"


def pr_range(base: str) -> str:
    """The commits a pull request adds. In CI the checkout is the host's trial merge, so its two
    parents are exactly base tip and PR head; locally it is everything since leaving *base*."""
    if _on_pull_request_run():
        return "HEAD^1..HEAD^2"  # a HEAD with no second parent makes git fail: exit 2, not a pass
    try:
        return f"{_git('merge-base', base, 'HEAD').strip()}..HEAD"
    except Unreadable as exc:
        raise Unreadable(f"needs {base} to know which commits are yours; run `git fetch origin` ({exc})") from exc


def _open_pr() -> dict | None:
    """The open pull request of the checked-out branch, or None when `gh` cannot name one."""
    gh = shutil.which("gh")
    if not gh:
        return None
    try:
        done = subprocess.run(
            [gh, "pr", "view", "--json", "number,title,state,author"], capture_output=True,
            text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
        )
        found = json.loads(done.stdout) if done.returncode == 0 else {}
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return found if found.get("state") == "OPEN" else None


def _title_repair(number: str) -> str:
    return (
        "This PR has several commits, so its TITLE is the line that lands on main. Fix it:\n"
        f"  gh pr edit {number} --title \"type(scope): summary\"\n"
        f"then `gh pr close {number}` and `gh pr reopen {number}` (a re-run replays the old title). "
        "If auto-merge was armed, check that it still is."
    )


def _commit_repair(number: str) -> str:
    return (
        "This PR has one commit, so that commit's first line lands on main; the PR title is not used.\n"
        "No history rewrite is needed: give the PR a conventional title\n"
        f"  gh pr edit {number} --title \"type(scope): summary\"\n"
        "then add a second commit and push, which makes the title the checked line:\n"
        "  git commit --allow-empty -m \"chore: land under the PR title\" && git push"
    )


def check_landed(base: str) -> list[str]:
    span = pr_range(base)
    count = int(_git("rev-list", "--count", span))  # merge commits count, as on the host
    if count == 0:
        return []
    in_ci = _on_pull_request_run()
    number = os.environ.get("SHIPWRIGHT_PR_NUMBER") or "<number>"
    author = os.environ.get("SHIPWRIGHT_PR_AUTHOR", "")
    if count == 1:
        commit_author, message = _git("log", "-1", "--format=%an%x00%B", span).split("\0", 1)
        line = _first_line(message)
        if (author if in_ci else commit_author) in EXEMPT_AUTHORS or lands_ok(line):
            return []
        return [_explain(line, "the line that would land on main", _commit_repair(number))]
    if in_ci:
        line = os.environ.get("SHIPWRIGHT_PR_TITLE", "")
        if not line:
            raise Unreadable("SHIPWRIGHT_PR_TITLE is empty; the workflow must pass the pull request title")
    else:
        found = _open_pr()
        if found is None:
            print("commit check: no open pull request readable with `gh`; the PR title that will land "
                  "is not checked here (CI checks it).", file=sys.stderr)
            return []
        line, number = found["title"], str(found["number"])
        author = (found.get("author") or {}).get("login", "")
    line = _first_line(line)
    if author in EXEMPT_AUTHORS or lands_ok(line):
        return []
    return [_explain(line, "the PR title that would land on main", _title_repair(number))]


def is_env_file(path: str) -> bool:
    name = PurePosixPath(path).name.lower()
    if not (name == ".env" or name.startswith(".env.") or name.endswith(".env")):
        return False
    return not ENV_EXAMPLE_PARTS & set(name.split("."))


def migrations_dir(root: Path) -> str:
    """The stack profile's `migrations.dir`, else the default."""
    try:
        sys.path.append(str(_SHARED_SCRIPTS))
        from lib import shipwright_paths
        from profile_resolver import resolve_profile

        config = json.loads(shipwright_paths.path("run_config", root).read_text(encoding="utf-8-sig"))
        declared = resolve_profile(config["profile"], root).data.get("migrations", {}).get("dir")
    except Exception as exc:  # noqa: BLE001 - an unreadable profile must not switch the check off
        print(f"commit check: stack profile not read ({type(exc).__name__}); "
              f"migrations are looked for in {DEFAULT_MIGRATIONS_DIR}/", file=sys.stderr)
        declared = None
    # git names paths with forward slashes and no "./", so the declared folder must read the same way
    folder = PurePosixPath(str(declared or "").replace("\\", "/")).as_posix().strip("/")
    return DEFAULT_MIGRATIONS_DIR if folder in ("", ".") else folder


def _paths(*args: str) -> list[str]:
    return [p for p in _git(*args).split("\0") if p]


def check_staged(root: Path) -> list[str]:
    diff = ("diff", "--cached", "--name-only", "-z", "--no-renames")
    present = _paths(*diff, "--diff-filter=d")  # everything but deletions: removing is the fix
    problems = [
        f"{p}: environment files are never committed (constitution). Unstage it with "
        f"`git rm --cached -- \"{p}\"`; ship an `.env.example` instead."
        for p in present if is_env_file(p)
    ]
    sql = [p for p in present if p.lower().endswith(".sql")]
    if not sql:
        return problems
    folder = migrations_dir(root)
    added = set(_paths(*diff, "--diff-filter=A"))
    tracked = set(_paths("ls-files", "-z", "--", f"{folder}/_rollback"))
    for path in sql:
        parsed = PurePosixPath(path)
        if str(parsed.parent) != folder:
            continue
        if parsed.stem.lower() == "down" or parsed.stem.lower().endswith(("_down", ".down")):
            problems.append(
                f"{path}: a rollback file among the forward migrations is applied as one. "
                f"Move it to {folder}/_rollback/."
            )
        elif path in added and f"{folder}/_rollback/{parsed.stem}_down.sql" not in tracked:
            problems.append(
                f"{path}: new migration without its rollback file. "
                f"Add and stage {folder}/_rollback/{parsed.stem}_down.sql."
            )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("message").add_argument("msg_file")
    sub.add_parser("staged")
    sub.add_parser("landed").add_argument("--base", default="origin/main")
    args = parser.parse_args(argv)
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")  # git and CI read UTF-8
    try:
        if args.command == "message":
            problems = check_message(args.msg_file)
        elif args.command == "landed":
            problems = check_landed(args.base)
        else:
            problems = check_staged(Path(_git("rev-parse", "--show-toplevel").strip()))
    except (Unreadable, OSError, ValueError, KeyError) as exc:
        print(f"commit check could not run: {exc}", file=sys.stderr)
        return 2
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
