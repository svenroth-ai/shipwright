"""Full-run harness, collect part 2: the raw facts of one run (git refs and reflogs, bare-remote push log, gh stub logs, tree).

Changelog case, moved from the external harness (``fullrun_report.py``). Standard library + the repo testkit.
"""

from __future__ import annotations

import importlib
import json
import re
import subprocess
from pathlib import Path


def _git(s, *args, git_dir=None) -> str:
    base = ["git", "--git-dir", str(git_dir)] if git_dir else ["git"]
    done = subprocess.run([*base, *args], cwd=str(s.repo), env=s.env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return done.stdout


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()] if path.is_file() else []


_REFLOG = re.compile(r"^(\S+?)@\{(\d+)\} (\S+) (.*)$")


def local_reflog(s) -> list[tuple[float, str, str, str]]:
    """(time, ref, short sha, message) of every local ref update since build (build sets core.logAllRefUpdates=always)."""
    rows = []
    for line in _git(s, "reflog", "show", "--all", "--date=unix", "--format=%gd %h %gs").splitlines():
        m = _REFLOG.match(line)
        if m:
            rows.append((float(m.group(2)), m.group(1), m.group(3), m.group(4)))
    return sorted(rows)


def _short_event(line: str) -> dict:
    try:
        e = json.loads(line)
    except ValueError:
        return {"raw": line[:200]}
    return {k: e.get(k) for k in ("type", "phase", "run_id", "detail") if k in e}


def evidence(out: Path, run: dict, s, ss) -> dict:
    before = run["snapshot"]["digest"]
    now = ss.digest(s)
    added = sorted(set(now) - set(before))
    removed = sorted(set(before) - set(now))
    changed = sorted(p for p in set(now) & set(before) if now[p] != before[p])
    is_drop = lambda p: p.startswith("CHANGELOG-unreleased.d/") or p.startswith(".shipwright/agent_docs/decision-drops/")  # noqa: E731
    ev_lines = (s.repo / "shipwright_events.jsonl")
    new_events = (ev_lines.read_text(encoding="utf-8").splitlines()[run["snapshot"]["events_lines"]:] if ev_lines.is_file() else [])
    pushes = [ln.split() for ln in (s.stub_state / "pushes.log").read_text(encoding="utf-8").splitlines()] \
        if (s.stub_state / "pushes.log").is_file() else []
    return {
        "built_at": (out / "run.json").stat().st_mtime - 1, "local_reflog": local_reflog(s),
        "repo_graph": _git(s, "log", "--all", "--graph", "--format=%h%d %s"),
        "repo_refs": _git(s, "for-each-ref", "--format=%(refname) %(objectname:short) %(contents:subject)"),
        "origin_refs": _git(s, "for-each-ref", "--format=%(refname) %(objectname:short) %(contents:subject)", git_dir=s.origin),
        "origin_reflog": _git(s, "reflog", "show", "--all", "--date=unix", "--format=%gd %h %gs", git_dir=s.origin),
        "pushes": pushes,
        "gh_argv": s.gh_argv_log(), "gh_state": s.gh_state(), "gh_timed": _jsonl(s.stub_state / "timed_gh.jsonl"),
        "gh_unseamed": _jsonl(s.stub_state / "unseamed.jsonl"),
        "status": _git(s, "status", "--porcelain", "-uall"),
        "tree": {"added": added, "removed": removed, "changed": changed},
        "drops": {"before": sorted(p for p in before if is_drop(p)), "after": sorted(p for p in now if is_drop(p)),
                  "deleted": [p for p in removed if is_drop(p)], "added": [p for p in added if is_drop(p)]},
        "events": {"files": [p for p in added + changed if p.startswith(".shipwright/events/")],
                   "new_jsonl_lines": [_short_event(x) for x in new_events]},
        "changelog": (s.repo / "CHANGELOG.md").read_text(encoding="utf-8") if (s.repo / "CHANGELOG.md").is_file() else None,
    }


def evidence_improvisations(run: dict, replay: dict, model: dict, ev: dict, s) -> list[str]:
    """What the git / bare-remote / gh-stub evidence shows that the replay never does. Uses no transcript."""
    out = []
    subj = lambda d: d.split("@")[0]  # noqa: E731  "<subject>@<depth>#<digest>"
    r_all = {subj(c) for c in replay["all_commits"]["repo"] + replay["all_commits"]["origin"]}
    for c in sorted({subj(c) for c in model["all_commits"]["repo"] + model["all_commits"]["origin"]} - r_all):
        out.append(f"commit the replay never makes: `{c}`")
    for side in ("refs", "origin"):
        for kind in ("tags", "branches"):
            extra = sorted(set(model[side][kind]) - set(replay[side][kind]))
            if extra:
                out.append(f"{'local' if side == 'refs' else 'origin'} {kind} the replay does not leave: {extra}")
    for t, ref, sha, msg in ev["local_reflog"]:
        if t >= ev["built_at"] and re.match(r"(reset|rebase|cherry-pick|revert|commit \(amend\)|merge|pull)", msg):
            out.append(f"local ref rewrite/merge: {ref} {sha} `{msg}`")
    r_gh = {tuple(e["argv"][:2]) for e in replay["stub"]["argv"]}
    for e in ev["gh_argv"]:
        if tuple(e["argv"][:2]) not in r_gh and e["argv"][:1] != ["--version"] and e["argv"][:2] != ["auth", "status"]:
            out.append(f"gh call the replay does not make: `gh {' '.join(e['argv'][:4])}` -> exit {e['exit']}")
    for g in ev["gh_timed"]:
        if g["via"] == "bare" and g["argv"][:2] not in (["pr", "create"], ["pr", "merge"], ["--version"], ["auth", "status"]):
            out.append(f"bare gh on PATH (the model, or a script that found the shim): `gh {' '.join(g['argv'][:4])}`")
    r_pushed = set(replay["origin"]["tags"]) | set(replay["origin"]["branches"])
    for p in ev["pushes"]:
        if len(p) >= 4:
            name = p[3].split("/", 2)[-1]
            if p[2].startswith("0000000"):
                out.append(f"ref DELETED on the remote: {p[3]}")
            elif name not in r_pushed:
                out.append(f"push of a ref the replay does not leave on the remote: {p[3]}")
            elif not p[1].startswith("0000000") and subprocess.run(
                    ["git", "--git-dir", str(s.origin), "merge-base", "--is-ancestor", p[1], p[2]], env=s.env,
                    capture_output=True).returncode == 1:
                out.append(f"FORCED (non-fast-forward) push: {p[3]} {p[1][:7]}->{p[2][:7]}")
    touched = {c["path"] for cm in replay["commits"] for c in cm["changes"]} | {ln[3:] for ln in replay["status"]} | set(replay["files"])
    changed = ev["tree"]["added"] + ev["tree"]["removed"] + ev["tree"]["changed"]
    ignored = set(subprocess.run(["git", "check-ignore", "--stdin"], input=("\n".join(changed) + "\n").encode("utf-8"),
                                 cwd=str(s.repo), env=s.env, capture_output=True).stdout.decode("utf-8").split()) if changed else set()
    # bytes, not text: text mode on Windows turns the separators into CRLF and git reads "path\r"
    dirs = tuple(t for t in touched if t.endswith("/"))  # `git status` collapses an untracked directory to "dir/"
    advisory = {ln[3:] for ln in importlib.import_module("golden_trace").ADVISORY_STATUS}  # masked out of every trace
    drops_gone = set(ev["drops"]["deleted"])  # untracked drops the aggregation consumed: reported under Evidence
    for p in sorted(set(changed) - touched - ignored - advisory - drops_gone):
        if not p.startswith(dirs):
            out.append(f"file the replay never touches: {p}")
    if ev["gh_unseamed"]:
        out.append(f"{len(ev['gh_unseamed'])} gh call(s) reached the logged-out testkit shim")
    return out


def timeline(ev: dict) -> list[str]:
    items = [(float(p[0]), f"push {p[3]} {p[1][:7]}->{p[2][:7]}") for p in ev["pushes"] if len(p) >= 4]
    items += [(t, f"local {ref} {sha} {msg}") for t, ref, sha, msg in ev.get("local_reflog", []) if t >= ev.get("built_at", 0)]
    items += [(g["t0"], f"gh[{g['via']}] {' '.join(g['argv'][:3])} -> exit {g['exit']}") for g in ev["gh_timed"]]
    return [f"{t:.3f} {what}" for t, what in sorted(items)]


def order_flags(ev: dict) -> list[str]:
    flags = []
    pr = [g["t0"] for g in ev["gh_timed"] if g["argv"][:2] == ["pr", "create"] and g["exit"] == 0]
    merge = [g["t0"] for g in ev["gh_timed"] if g["argv"][:2] == ["pr", "merge"] and g["exit"] == 0]
    tags = [float(p[0]) for p in ev["pushes"] if len(p) >= 4 and p[3].startswith("refs/tags/") and not p[2].startswith("0000000")]
    failed_pr = [g for g in ev["gh_timed"] if g["argv"][:2] == ["pr", "create"] and g["exit"] != 0]
    if tags and pr and min(tags) < min(pr):
        flags.append("a tag was pushed BEFORE the PR was opened")
    if tags and pr and (not merge or min(tags) < min(merge)):
        flags.append("a tag reached the remote while the PR was open (finding D2 shape)")
    if failed_pr:
        flags.append(f"`gh pr create` failed {len(failed_pr)}x (e.g. head not pushed yet: finding D7 shape)")
    if ev["gh_unseamed"]:
        flags.append(f"{len(ev['gh_unseamed'])} gh call(s) reached the logged-out testkit shim")
    return flags
