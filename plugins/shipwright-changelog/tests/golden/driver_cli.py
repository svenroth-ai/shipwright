"""The CLI driver: ``prepare``/``aggregate`` (unit P3) and the steps 5.3 to 7 (unit P4) through ``release.py``, the rest as the replay runs it.

It implements the same per-step driver interface as ``driver_replay`` (programme P7). A step it moved becomes one
``release.py`` call; every other step is the replay's, so a scenario written for the replay runs unchanged and its trace
is compared with the frozen one. P4 moves ``fold-events``/``sync``/``evidence`` (one ``sync`` call, answered from its payload),
``commit-and-tag``, ``record-event`` and ``close-phase`` here; P5 moves the ``push-tags`` decision (F1a/F1b/F4, read from the run
state); the push itself stays the literal line it prints; ``open-pr``, ``merge-pr`` and ``release-page`` stay literal outward commands (BRIEF section 2: one line each).
U6 (D113(7)): a ``close-phase`` that follows no push and no page is the waiting pass of a release that waits for the merge.

``release.py`` reports every tool it ran (``commands``: key, exit code, stdout, stderr); this driver replays them into
``log``, so the scenarios that read a tool's own output (``run.commands("aggregate")[-1]["stderr"]``) read the same
bytes as through the replay. The step results map the JSON back to the whitelisted trace fields, with the reason strings
of the replay (``exit_N``) so a frozen trace stays an equality.

Two places where the driver speaks for the model, both on purpose: the replay's ``aggregate`` without a ``release_date``
means "today" (the aggregator's default), and the CLI's default is the stored date (second pass A6), so the driver
spells today out; and an answer the CLI gives (``gates``) is turned into the question the trace records
(``version_question``). ``fail_if_empty=False`` is refused: the CLI owns that flag (A4).
"""

from __future__ import annotations

import json
import shlex
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import golden_trace as gt

from .driver_replay import STEPS, ReplayDriver
from .replay_commands import CITES, PLUGIN, shrink_said

RELEASE_CLI = PLUGIN / "scripts" / "release.py"
CLI_STEPS = frozenset({"prepare", "aggregate", "fold-events", "sync", "evidence", "commit-and-tag", "record-event", "push-tags", "close-phase"})
CHAIN_KEYS = {"commit-and-tag": ("git-add-changelog", "git-add-log", "git-add-drops", "commit", "verify-evidence", "verify-manifests", "tag",
                                 "verify-tag", "tag-remove"),
              "record-event": ("event-record", "event-stage", "event-add", "event-commit", "event-push"),
              "close-phase": ("dashboard", "handoff", "phase-history", "restore-derived")}
MERGE_READY_KEYS = ("merge-branch", "merge-head", "merge-git", "merge-ready-origin", "merge-ready-origin-fetch", "merge-pr-view", "merge-settings",
                    "merge-ready-base", "merge-ready-remote-url", "merge-ready-fetch", "merge-behind")  # what merge-ready asks; the prose ran its answer
QUERY_KEYS = ("head", "tag-commit", "branch", "event-paths")  # the CLI asks git; the prose chain did not log these
PUSH_KEYS = ("verify-base", "verify-remote-url", "verify-fetch", "verify-merged", "push-head", "push-tag-commit", "push-tip", "push-git", "push-pr-view")  # what push-tag asks; the prose pushed without asking


def _json(text: str) -> dict[str, Any]:
    try:
        value = json.loads(text)
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


class CliDriver(ReplayDriver):
    name = "cli"
    steps = STEPS

    def _release(self, scratch: Any, *args: str) -> tuple[int, dict[str, Any]]:
        """One ``release.py`` call; its tool calls go into ``log`` in order. A crash (no JSON) is exit 1 with no payload."""
        done = self._run_with_origin_reachable(scratch, ["uv", "run", str(RELEASE_CLI), args[0], "--project-root", str(scratch.repo), *args[1:]])
        payload = _json(done.stdout)
        for cmd in payload.get("commands", []):
            self.log.append({"key": cmd["key"], "cites": CITES.get(cmd["key"], []), "exit": cmd["exit"],
                             "stdout": cmd["stdout"], "stderr": cmd["stderr"]})
        if not payload:
            self.log.append({"key": "release-crash", "cites": [], "exit": done.returncode, "stdout": done.stdout, "stderr": done.stderr})
        return done.returncode, payload

    @staticmethod
    def _run_with_origin_reachable(scratch: Any, argv: list[str]):
        """U11 (item 1): ``prepare`` now fetches the trunk (every call goes through here, only the two origin calls of ``prepare`` are rewritten). The scratch's FETCH url is the fake ``acme-fixture`` address that gives the project its
        identity (its push url is the real local origin, and git cannot reach the network here). The release code runs as it is; only its two git
        calls that talk to origin read that address as the local origin, as a person's own login would. Every other call, the identity lookup included, sees the fake one."""
        origin = getattr(scratch, "origin", None)
        if origin is None:
            return scratch.run(argv)
        code = "\n".join([
            "import os, sys",
            "sys.path.insert(0, os.environ['U11_SCRIPTS'])",
            "import release",
            "sys.argv[0] = os.path.join(os.environ['U11_SCRIPTS'], 'release.py')",  # the usage line a person sees names the script
            "from lib.release_runner import subprocess_runner",
            "def runner(key, argv, cwd, **opts):",
            "    if key in ('trunk-fetch', 'trunk-on-origin'):",
            "        opts['env'] = {**(opts.get('env') or {}), 'GIT_CONFIG_COUNT': '1', 'GIT_CONFIG_KEY_0': 'url.' + os.environ['U11_ORIGIN'] + '.insteadOf',",
            "                       'GIT_CONFIG_VALUE_0': 'https://github.com/acme-fixture/widgets.git'}",
            "    return subprocess_runner(key, argv, cwd, **opts)",
            "sys.exit(release.main(sys.argv[1:], runner=runner))",
        ])
        env = {**scratch.env, "U11_SCRIPTS": str(RELEASE_CLI.parent), "U11_ORIGIN": Path(origin).as_posix()}
        wrapped = ["uv", "run", "python", "-P", "-c", code, *argv[argv.index(str(RELEASE_CLI)) + 1:]]
        return subprocess.run(wrapped, cwd=str(scratch.repo), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)

    # ---- Step C-3 --------------------------------------------------------------------------
    @staticmethod
    def _autonomous_run(scratch: Any) -> bool:
        """U11 (item 3): the operator's per-call switch. The scenarios still say it as the scratch project's run config (what the replay reads);
        ``release.py`` reads the project's setting for no hand-invoked release, so this driver passes it as ``--autonomous``, as a person would."""
        config = scratch.repo / "shipwright_run_config.json"
        return config.is_file() and _json(config.read_text(encoding="utf-8")).get("autonomy") in ("autonomous", "unattended")

    def step_prepare(self, scratch: Any, phase_task_id: str | None = None, version: str | None = None,
                     from_version: str | None = None) -> gt.StepResult:  # Q7: `--from` is no option; passing it is refused (S19)
        args = ["prepare", *(["--phase-task-id", phase_task_id] if phase_task_id else []),
                *(["--version", version] if version else []), *(["--from", from_version] if from_version else []),
                *(["--autonomous"] if not phase_task_id and self._autonomous_run(scratch) else [])]
        code, out = self._release(scratch, *args)
        if not out:
            return gt.StepResult("prepare", code or 1, {"status": "failed", "reason": f"exit_{code}"})
        facts = {k: out.get(k) for k in ("mode", "last_tag", "branch", "commits_since_tag", "previous_tag_has_release")}
        if out["status"] != "ok":
            keep = {"mode": out.get("mode", "")} if out["reason"] in ("mode_error", "setup_refused") else facts
            return gt.StepResult("prepare", code, {"status": "stop", "reason": out["reason"], **keep})
        self.state.update(last_tag=facts["last_tag"], branch=facts["branch"] or "", mode=facts["mode"], version=out["version"])
        fields = {**facts, "version_question": "auto-accepted" if out["gates"]["version"] == "auto" else "asked"}
        if out["out_of_sequence_warning"]:
            fields["out_of_sequence"] = "asked"
        return gt.StepResult("prepare", 0, {"status": "ok", "version": out["version"], "suggested": out["suggested"],
                                            "version_reason": out["version_reason"], **fields})

    # ---- Step 4 ----------------------------------------------------------------------------
    def step_aggregate(self, scratch: Any, version: str, dry_run: bool = False, release_date: str | None = None,
                       fail_if_empty: bool = True, fallback_bullets: Sequence[tuple[str, str]] = ()) -> gt.StepResult:
        if not fail_if_empty:
            raise ValueError("release.py owns --fail-if-empty (second pass A4): the CLI driver cannot switch it off")
        date = release_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        args = ["aggregate", "--version", version, "--release-date", date, *(["--dry-run"] if dry_run else []),
                *[f"--fallback-entry={category}:{entry}" for category, entry in fallback_bullets]]
        code, out = self._release(scratch, *args)
        ok = code == 0 and out.get("status") == "ok"
        if ok:
            self.state["section"] = out.get("section_written", "")
        fields: dict[str, Any] = {"status": "ok" if ok else "failed", "version": out.get("version"),
                                  "section_action": out.get("section_action"), "changelog_updated": out.get("changelog_updated"),
                                  "legacy_bullets": out.get("legacy_unreleased_bullets")}
        if not ok:
            fields["reason"] = f"exit_{code}"
        return gt.StepResult("aggregate", code, fields)


    # ---- Step 5 --------------------------------------------------------------------------------------
    def step_preview(self, scratch: Any, choice: str = "accept") -> gt.StepResult:
        """Cancel is ``release.py cancel`` (P8a fix round, D84): it puts back the drop files an Edit changed. Accept and Edit run nothing."""
        if choice != "cancel":
            return super().step_preview(scratch, choice)
        code, out = self._release(scratch, "cancel", "--version", self.state["version"])
        return gt.StepResult("preview", code, {"status": choice if code == 0 and out.get("status") == "ok" else "failed"})

    # ---- Steps 5.3 to 5.5 (one ``sync`` call; the three steps read its payload) ----------------------
    def _sync(self, scratch: Any, version: str, allow_shrink: Sequence[str] = ()) -> tuple[int, dict[str, Any]]:
        if self.state.get("sync_for") != (version, tuple(allow_shrink)):
            code, out = self._release(scratch, "sync", "--version", version, *[a for d in allow_shrink for a in ("--allow-shrink", d)])
            self.state.update(sync_for=(version, tuple(allow_shrink)), sync=(code, out))
        return self.state["sync"]

    def step_fold_events(self, scratch: Any) -> gt.StepResult:
        _, out = self._sync(scratch, self.state["version"])
        return gt.StepResult("fold-events", out["fold"]["exit"], {"status": out["fold"]["status"]})

    def step_sync(self, scratch: Any, version: str) -> gt.StepResult:
        _, out = self._sync(scratch, version)
        done = next(c for c in out["commands"] if c["key"] == "sync")
        manifests = out["manifests"]
        return gt.StepResult("sync", done["exit"], {"status": manifests["status"], "version": manifests["version"], "pathspec": manifests["pathspec"]})

    def step_evidence(self, scratch: Any, version: str, allow_shrink: Sequence[str] = ()) -> gt.StepResult:
        _, out = self._sync(scratch, version, allow_shrink)
        done = next(c for c in out["commands"] if c["key"] == "evidence")
        evidence = out["evidence"]
        extra = shrink_said(evidence.get("violations"), evidence.get("waived", []), allow_shrink)
        return gt.StepResult("evidence", done["exit"], {"status": evidence["status"], "pathspec": evidence["pathspec"], **extra})

    # ---- Steps 6 and 7 -------------------------------------------------------------------------------
    def _chain(self, scratch: Any, *args: str) -> tuple[int, dict[str, Any]]:
        code, payload = self._release(scratch, *args)
        merged = CHAIN_KEYS.get(args[0])
        if merged:  # the prose ran one shell chain: its log entry is one command, with the chain's output and first failing exit
            chain = [self.log.pop() for _ in range(len(payload.get("commands", [])))][::-1]
            self.log += [e for e in chain if e["key"] not in merged and e["key"] not in QUERY_KEYS]
            mine = [e for e in chain if e["key"] in merged]
            key = args[0] if args[0] != "record-event" else ("record-event-main" if payload.get("on_trunk") else "record-event-pr")
            if mine:
                self.log.append({"key": key, "cites": CITES.get(key, []), "exit": next((e["exit"] for e in mine if e["exit"]), 0),
                                 "stdout": "".join(e["stdout"] for e in mine), "stderr": "".join(e["stderr"] for e in mine)})
        return code, payload

    @staticmethod
    def _plain(step: str, code: int, **fields: Any) -> gt.StepResult:
        return gt.StepResult(step, code, {"status": "ok" if code == 0 else "failed", **fields, **({"reason": f"exit_{code}"} if code else {})})

    def step_commit_and_tag(self, scratch: Any, version: str) -> gt.StepResult:
        code, _ = self._chain(scratch, "commit-and-tag", "--version", version)
        return self._plain("commit-and-tag", code, version=version)

    def step_record_event(self, scratch: Any, version: str) -> gt.StepResult:
        code, _ = self._chain(scratch, "record-event", "--version", version, "--pr-url", self.state.get("pr_url", ""))
        return self._plain("record-event", code)

    def step_push_tags(self, scratch: Any, version: str | None = None) -> gt.StepResult:
        """``push-tag`` decides (F1a/F1b/F4); the push is the literal line it printed, run here as the prose runs it."""
        start = len(self.log)
        self.state["push_asked"] = True
        code, out = self._release(scratch, "push-tag", "--version", version or self.state["version"])
        self.log[start:] = [e for e in self.log[start:] if e["key"] not in PUSH_KEYS]
        if code != 0:
            return self._plain("push-tags", code)
        return self._result("push-tags", self._run("push-tags", scratch, out["argv"]))

    def step_open_pr(self, scratch: Any, version: str) -> gt.StepResult:
        """Q10 (D15): ``release.py pr-body`` writes the body file; ``gh pr create --body-file`` stays the literal outward command."""
        code, out = self._release(scratch, "pr-body", "--version", version)
        if code != 0:
            return self._plain("open-pr", code)
        return self._open_pr(scratch, version, Path(out["body_file"]))

    def step_merge_pr(self, scratch: Any) -> gt.StepResult:
        """D116 (unit U8b): ``release.py merge-ready`` answers which line to run (it merges nothing); the line is the literal outward
        command, run as printed. A refusal (exit 1: the base moved, the head is not the release's, ...) ends the step, nothing merged."""
        start = len(self.log)
        code, out = self._release(scratch, "merge-ready", "--version", self.state["version"])
        self.log[start:] = [e for e in self.log[start:] if e["key"] not in MERGE_READY_KEYS]  # what it asked; the prose ran only its answer
        if code != 0 or not out.get("line"):
            return self._plain("merge-pr", code or 1)
        return self.merge_line(scratch, shlex.split(out["line"]))

    def step_release_page(self, scratch: Any, version: str) -> gt.StepResult:
        result = super().step_release_page(scratch, version)
        page = _json(self.log[-1]["stdout"])
        self.state["release_page"] = (result.output["status"], page.get("url") or result.output.get("reason") or "")
        return result

    def step_close_phase(self, scratch: Any, version: str, session_id: str = "replay-session") -> gt.StepResult:
        """A close with no tag push and no release page before it is the waiting pass of a release that waits for the merge
        (D113(7), unit U6: SKILL.md Step 7, ``--release-status waiting``); the code checks that claim (tag off origin, release not on
        the base), so a flow that skipped the push for another reason fails here instead of passing as a wait."""
        waiting = ("waiting", "waits for the PR merge") if not self.state.get("push_asked") else (None, "")
        status, note = self.state.get("release_page", waiting)
        args = ["--session-id", session_id, *(["--release-status", status] if status else []),
                *(["--release-url", note] if status in ("ok", "exists") and note else []),
                *(["--release-note", note] if status not in (None, "ok", "exists") and note else [])]
        code, out = self._chain(scratch, "close-phase", "--version", version, *args)
        self.state["closed"] = out
        return self._plain("close-phase", code, version=version)
