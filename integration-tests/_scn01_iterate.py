"""SCN-01 harness: "you ask for a change in one sentence" goes through the real iterate machinery on a scratch project.

Not a test file (leading underscore): ``test_scn01_iterate_golden_trace.py`` runs it; ``_scn01_trace.py`` normalises what it leaves behind.

The model of the changelog pilot (``shared/testkit/golden_trace.py``) applied to the iterate: a scratch project
(``release_scratch.build_scratch``: git, a bare ``origin``, the stubbed ``gh``), a canned request and a canned diff, and the
REAL deterministic tools of ``/shipwright-iterate`` in the order of the skill. What a model writes (the plan stub, the
review replies, the ADR text) is canned here, the same way the changelog golden traces mask it; what code decides
(complexity, AC freeze, the worktree, the review record, finalization, the F11 verifier) runs for real; the delivery tool
(``deliver_pr.py``) does not: ``gh pr create`` and the pinned ``gh pr merge`` are issued by the harness against the stub. No network (the ``gh`` stub talks to the local bare repository; ``UV_OFFLINE`` and a dead proxy make any other
attempt fail), no real GitHub. The run id, the canned dates and the commit identity are fixed; clock- and random-derived
values (commit times, SHAs, time stamps, event ids, paths) are normalised by ``golden_trace.normalize_text``, not absent.
Limits: the tools run with the test interpreter, not ``uv run`` (``uv`` could reach the network; F5b's compliance regeneration
does call ``uv run`` and may be skipped offline, so its result is left out of the trace); gates that skip at "small" (cross-layer,
binding) stay SKIP in the trace; the scratch project
uses the legacy root-file layout (``shipwright_events.jsonl`` at the root), as ``release_scratch`` builds it.

Steps (``STEPS``): size (classify_complexity.py), worktree (setup_iterate_worktree.py), ac (ac_decision.py in mode auto, then
write_plan_stub.py), red (the canned test is committed first and really fails), green (implementation and spec change; the test
passes), review (record_review_pass.py), finalize (F5 results and finalize_bundle.py), commit (F6, explicit paths), verify
(verify_iterate_finalization.py --strict), pr (push, ``gh pr create`` on the host stub), merge (the stub has no checks to wait
for, so "all checks green" is canned; ``gh pr merge --squash`` pinned to the verified head, ``pr view`` reports MERGED).
The request is sized "trivial" by the stage-1 keyword estimate; the run declares "small" as the stage-2 repo scout would.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
TESTKIT = REPO_ROOT / "shared" / "testkit"
TOOLS = REPO_ROOT / "shared" / "scripts" / "tools"
CLASSIFY = REPO_ROOT / "plugins" / "shipwright-iterate" / "scripts" / "lib" / "classify_complexity.py"

if str(TESTKIT) not in sys.path:
    sys.path.insert(0, str(TESTKIT))
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import golden_trace as gt  # noqa: E402
from _scn01_canned import IMPL_SOURCE, SELF_REVIEW_PAYLOAD, TEST_SOURCE  # noqa: E402
import release_scratch as rs  # noqa: E402

REQUEST = "Add a dark mode toggle"
SLUG = "dark-mode"
RUN_ID = "iterate-2026-12-06-dark-mode"
BRANCH = f"iterate/{SLUG}"
OWNER_FR = "FR-01.01"
STEPS = ("size", "worktree", "ac", "red", "green", "review", "finalize", "commit", "verify", "pr", "merge")
NEW_AC = ("Given a user who prefers a dark screen, when they switch the theme, then the app shows the dark theme and "
          "switching again brings back the light one.")
_ANSI = re.compile(r"\x1b?\[[0-9;]*m")  # the verifier colours its status words (the escape byte may be gone on a pipe)
_REPORT_LINE = re.compile(r"^\s*(OK|SKIP|WARN|FAIL)\s+(.*?)\s{2,}")

@dataclass
class Run:
    """One run of the scenario: the scratch project, its worktree and the recorded steps."""

    scratch: rs.Scratch
    env: dict[str, str]
    wt: Path = field(default_factory=Path)
    ac_id: str = ""
    head: str = ""
    steps: list[gt.StepResult] = field(default_factory=list)
    verifier: list[list[str]] = field(default_factory=list)

    # -- plumbing --------------------------------------------------------------------------------------------------
    def _proc(self, argv: list[str], cwd: Path) -> subprocess.CompletedProcess:
        return subprocess.run(argv, cwd=str(cwd), env=self.env, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=300)

    def tool(self, script: Path, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
        return self._proc([sys.executable, str(script), *args], cwd or self.wt or self.scratch.repo)

    def git(self, *args: str, cwd: Path | None = None) -> str:
        done = self._proc(["git", *args], cwd or self.wt or self.scratch.repo)
        if done.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} failed: {done.stderr.strip()}")
        return done.stdout.strip()

    def write(self, rel: str, text: str) -> None:
        path = self.wt / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def record(self, step: str, code: int, **output: Any) -> gt.StepResult:
        result = gt.StepResult(step, code, output)
        self.steps.append(result)
        return result

    def ok(self, step: str, done: subprocess.CompletedProcess, **output: Any) -> gt.StepResult:
        if done.returncode != 0:
            raise AssertionError(f"SCN-01 step {step} failed ({done.returncode}):\n{done.stdout[-1500:]}\n{done.stderr[-1500:]}")
        return self.record(step, done.returncode, **output)

    def gh(self, *args: str) -> subprocess.CompletedProcess:
        """``gh`` through the argv-prefix seam: the stub that talks to the local bare repository, never a real ``gh``."""
        prefix = json.loads(self.env["SHIPWRIGHT_TEST_GH_ARGV_PREFIX"])
        return self._proc([*prefix, *args], self.scratch.repo)

    def pytest_canned(self) -> subprocess.CompletedProcess:
        """The canned test, run for real in the worktree (no cache, no plugins that read the user's home)."""
        return self._proc([sys.executable, "-m", "pytest", "tests/test_theme.py", "-q", "-p", "no:cacheprovider",
                           "-W", "ignore::pytest.PytestUnknownMarkWarning"], self.wt)

    # -- steps -----------------------------------------------------------------------------------------------------
    def size(self) -> None:
        done = self.tool(CLASSIFY, "--message", REQUEST, cwd=self.scratch.repo)
        info = json.loads(done.stdout) if done.returncode == 0 else {}
        self.ok("size", done, estimate=info.get("estimate"), prior_source=info.get("signals", {}).get("prior_source"))

    def worktree(self) -> None:
        done = self.tool(TOOLS / "setup_iterate_worktree.py", "--project-root", str(self.scratch.repo), "--slug", SLUG,
                         "--run-id", RUN_ID, cwd=self.scratch.repo)
        info = json.loads(done.stdout)
        self.wt = Path(info["project_root"])
        self.ok("worktree", done, status=info["action"], reason=info["branch"])

    def ac(self) -> None:
        run_dir = self.wt / ".shipwright" / "runs" / RUN_ID
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "ac.json").write_text(json.dumps({"items": [{
            "kind": "add", "owner_fr": OWNER_FR, "new_text": NEW_AC, "files": ["src/theme.py"]}]}), encoding="utf-8")
        decided = run_dir / "decided.json"
        done = self.tool(TOOLS / "ac_decision.py", "--project-root", str(self.wt), "--from-json", str(run_dir / "ac.json"),
                         "--base-ref", "origin/main", "--run-id", RUN_ID, "--ac-mode", "auto", "--no-suggest",
                         "--out", str(decided))
        info = json.loads(decided.read_text(encoding="utf-8")) if decided.is_file() else {}
        self.ok("ac", done, status=info.get("status"))
        stub = self.tool(TOOLS / "write_plan_stub.py", "--project-root", str(self.wt), "--run-id", RUN_ID,
                         "--goal", REQUEST, "--reason", "the user asked for it in one sentence",
                         "--ref", "canned request", "--ac-decision", str(decided))
        self.ok("ac", stub, status="plan stub written")
        spec = (self.wt / ".shipwright" / "planning" / "01-core" / "spec.md").read_text(encoding="utf-8")
        existing = len(re.findall(r"^- \(", spec, re.M))
        self.ac_id = f"AC{existing + 1:02d}"  # criteria are numbered by position
        self.git("add", f".shipwright/planning/iterate/{RUN_ID}")  # frozen BEFORE the first code commit
        self.git("commit", "-q", "-m", "docs: freeze the acceptance criterion of the dark mode toggle")

    def red(self) -> None:
        self.write("src/__init__.py", "")
        self.write("tests/__init__.py", "")
        self.write("tests/test_theme.py", TEST_SOURCE.format(fr=OWNER_FR, ac=self.ac_id))
        self.git("add", "src/__init__.py", "tests/__init__.py", "tests/test_theme.py")
        self.git("commit", "-q", "-m", "test: the theme toggle switches between light and dark (red)")
        failed = self.pytest_canned()
        if failed.returncode not in (1, 2) or "src.theme" not in failed.stdout + failed.stderr:  # 1/2 = failed or did not collect, not "no pytest"
            raise AssertionError(f"SCN-01: the test written first must fail because the code is missing:\n{failed.stdout[-600:]}{failed.stderr[-600:]}")
        self.record("red", failed.returncode, status="failed first", reason="test written before the code")

    def green(self) -> None:
        self.write("src/theme.py", IMPL_SOURCE)
        spec_path = self.wt / ".shipwright" / "planning" / "01-core" / "spec.md"
        spec = spec_path.read_text(encoding="utf-8")
        spec = spec.rstrip("\n") + f"\n- (E) {NEW_AC}\n"  # appended: the existing criteria keep their numbers
        spec_path.write_text(spec, encoding="utf-8", newline="\n")
        self.git("add", "src/theme.py", ".shipwright/planning/01-core/spec.md")
        self.git("commit", "-q", "-m", "feat: add a dark mode toggle")
        passed = self.pytest_canned()
        if passed.returncode != 0:
            raise AssertionError(f"SCN-01: the canned test must pass with the implementation:\n{passed.stdout[-800:]}{passed.stderr[-800:]}")
        self.record("green", 0, status="passed", reason="implementation after the failing test")

    def review(self) -> None:
        run_dir = self.wt / ".shipwright" / "planning" / "iterate" / RUN_ID
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "self-review-payload.json").write_text(json.dumps(SELF_REVIEW_PAYLOAD), encoding="utf-8")
        script = TOOLS / "record_review_pass.py"
        self.ok("review", self.tool(script, "init", "--project-root", str(self.wt), "--run-id", RUN_ID), status="init")
        self.ok("review", self.tool(script, "record", "--project-root", str(self.wt), "--run-id", RUN_ID,
                                    "--review-type", "self", "--status", "completed", "--from", "self-review",
                                    "--payload-file", str(run_dir / "self-review-payload.json")), status="self recorded")
        claims = self.tool(TOOLS / "ac_claims.py", "build", "--project-root", str(self.wt), "--run-id", RUN_ID, "--base-ref", "origin/main")
        rows = json.loads((self.wt / json.loads(claims.stdout)["path"]).read_text(encoding="utf-8"))["claims"]
        if len(rows) != 1:  # one frozen criterion, one claim: an empty list would give a spec reply with no verdicts
            raise AssertionError(f"SCN-01: expected one AC claim, got {rows}")
        (run_dir / "spec_review_reply.json").write_text(json.dumps({
            "stage": "spec-compliance", "verdict": "PASS", "spec_citations": [], "summary": "the diff matches the frozen criterion",
            "ac_verdicts": [{"ac": c["ac"], "verdict": "matches"} for c in rows]}), encoding="utf-8")
        self.ok("review", self.tool(script, "record", "--project-root", str(self.wt), "--run-id", RUN_ID,
                                    "--review-type", "spec", "--status", "completed", "--from", "spec-reviewer",
                                    "--payload-file", str(run_dir / "spec_review_reply.json")), status="spec recorded")
        (run_dir / "code_review_reply.json").write_text(json.dumps({"section": RUN_ID, "review": [
            {"severity": "low", "category": "readability", "file": "src/theme.py", "line": 2,
             "finding": "the two literals could be constants", "suggestion": "name them if a third theme appears"}],
            "disposition": "no high finding; the literals stay until a third theme exists"}), encoding="utf-8")
        self.ok("review", self.tool(script, "record", "--project-root", str(self.wt), "--run-id", RUN_ID,
                                    "--review-type", "code", "--status", "completed", "--from", "code-reviewer",
                                    "--payload-file", str(run_dir / "code_review_reply.json")), status="code recorded")
        self.ok("review", self.tool(script, "close-missing", "--project-root", str(self.wt), "--run-id", RUN_ID,
                                    "--status", "not_applicable", "--reason-code", "complexity-below-threshold"),
                status="rest closed")

    def finalize(self) -> None:
        results = self.wt / "shipwright_test_results.json"
        data = json.loads(results.read_text(encoding="utf-8"))
        data["iterate_latest"] = {
            "run_id": RUN_ID, "date": "2026-12-06",
            "unit": {"status": "passed", "passed": 1, "skipped": 0, "total": 1},
            "integration": {"status": "not_run"}, "e2e": {"status": "skipped", "passed": 0, "skipped": 0, "total": 0},
            "smoke": {"status": "passed"}, "degraded": [],
            "test_completeness": {
                "status": "complete",
                "behaviors": [{"behavior": "the toggle flips light and dark both ways", "disposition": "tested",
                               "evidence": "tests/test_theme.py PASSED"}],
                "counts": {"testable": 1, "tested": 1, "untestable": 0, "untested_testable": 0},
                "enumeration_basis": {"acs": 1, "covered_acs": 1}}}
        results.write_text(json.dumps(data, indent=2), encoding="utf-8", newline="\n")
        payload = {
            "run_id": RUN_ID, "artifact_sync": {"skip": True},
            "decision": {"section": "Iterate - feature: dark mode toggle", "title": "Dark mode toggle",
                         "context": "The user asked for a dark mode toggle in one sentence.",
                         "decision": "A pure toggle function flips the theme.",
                         "consequences": "The theme can be switched; nothing is stored yet.", "architecture_impact": "none",
                         "supersedes": "none", "kind": "decision"},
            "changelog": [{"category": "Added", "bullet": "A dark mode toggle switches the theme between light and dark."}],
            "iterate_entry": {"type": "feature", "complexity": "small", "branch": BRANCH, "spec": "", "tests_passed": True,
                              "adr": RUN_ID, "risk_flags": [], "test_completeness": data["iterate_latest"]["test_completeness"]},
            "finalize": {"reason": "iterate: dark mode toggle", "event_extras": {
                "intent": "feature", "description": "dark mode toggle", "summary": "The theme can be switched.",
                "spec_impact": "modify", "affected_frs": [OWNER_FR],
                "affected_acs": [{"ac": f"{OWNER_FR}.{self.ac_id}", "disposition": "implemented",
                                  "why": "toggle() flips the theme"}]}}}
        payload_file = self.wt / ".shipwright" / "runs" / RUN_ID / "finalize_payload.json"
        payload_file.write_text(json.dumps(payload), encoding="utf-8")
        done = self.tool(TOOLS / "finalize_bundle.py", "--payload-file", str(payload_file), "--project-root", str(self.wt))
        info = json.loads(done.stdout) if done.stdout.strip().startswith("{") else {}
        steps = info.get("steps", {}).get("F5b", {}).get("finalize_steps", {})
        # the compliance regeneration, throughput report and triage snapshot shell out to ``uv run`` on a plugin project, which
        # fails offline on a runner without that project's venv (failure is swallowed): their status is not part of the trace
        self.ok("finalize", done, status="ok" if info.get("success") else "failed",
                **{f"f5b_{k}": steps.get(k) for k in ("event", "dashboard", "handoff")})

    def commit(self) -> None:
        """F6: explicit paths, never the derived snapshots (build dashboard, session handoff) and never ``-A``."""
        paths = ["shipwright_events.jsonl", "shipwright_run_config.json", ".shipwright/agent_docs/decision-drops",
                 ".shipwright/agent_docs/iterates", ".shipwright/planning/iterate", "CHANGELOG-unreleased.d"]
        self.git("add", *paths)
        self.git("commit", "-q", "-m", f"feat: dark mode toggle\n\nRun-ID: {RUN_ID}")
        self.head = self.git("rev-parse", "HEAD")
        self.record("commit", 0, status="committed", reason="explicit paths")

    def verify(self) -> None:
        done = self.tool(TOOLS / "verify_iterate_finalization.py", "--run-id", RUN_ID, "--project-root", str(self.wt),
                         "--commit", self.head, "--strict")
        rows = [list(m.groups()) for line in _ANSI.sub("", done.stdout).splitlines() if (m := _REPORT_LINE.match(line))]
        self.verifier = [[status, name.strip()] for status, name in rows]
        failed = [r for r in self.verifier if r[0] == "FAIL"]
        self.record("verify", done.returncode, status="green" if done.returncode == 0 else "red",
                    reason=f"{len(failed)} failed")
        if done.returncode != 0:
            raise AssertionError(f"SCN-01: the F11 verifier is red:\n{_ANSI.sub('', done.stdout)[-3500:]}")

    def pr(self) -> None:
        self.git("push", "-q", "origin", BRANCH)
        done = self.gh("pr", "create", "--base", "main", "--head", BRANCH, "--title",
                                 "feat: dark mode toggle", "--body", "The theme can be switched. Evidence: .shipwright/planning/iterate/")
        self.ok("pr", done, status="opened")

    def merge(self) -> None:
        state = self.scratch.gh_state()
        number = next(p["number"] for p in state["prs"] if p["head"] == BRANCH)
        done = self.gh("pr", "merge", str(number), "--squash", "--match-head-commit", self.head)
        self.ok("merge", done, status="merged")
        view = self.gh("pr", "view", str(number), "--json", "state")
        if json.loads(view.stdout).get("state") != "MERGED":
            raise AssertionError(f"SCN-01: the pull request is not merged: {view.stdout}")
        self.record("merge", 0, status="MERGED")


def _seed_canon(scratch: rs.Scratch) -> None:
    """The project already carries the canon ``.gitattributes`` / ``.gitignore`` blocks, as any project that has run an iterate
    before does: otherwise ``setup_iterate_worktree`` commits them as the first commit of the branch, and that code-looking
    commit would precede the AC record (an order the F11 verifier warns about)."""
    code = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]);"
            "from lib.gitattributes_selfheal import self_heal_gitattributes as a; from lib.gitignore_selfheal import self_heal_gitignore as b;"
            "root = Path(sys.argv[2]); print(a(root).status, b(root).status)")
    done = scratch.run([sys.executable, "-c", code, str(REPO_ROOT / "shared" / "scripts"), str(scratch.repo)])
    if done.returncode != 0 or "error" in done.stdout:
        raise AssertionError(f"SCN-01: seeding the canon files failed: {done.stdout[-300:]}{done.stderr[-600:]}")
    scratch.git("push", "-q", "origin", "main")


def run_scenario(root: Path) -> Run:
    """Build the scratch project under ``root`` and run every step of SCN-01 once."""
    scratch = rs.build_scratch(root, tagged=True)
    _seed_canon(scratch)
    env = dict(scratch.env)
    env.update(SHIPWRIGHT_ITERATE_NO_FETCH="1", SHIPWRIGHT_SESSION_ID="scn01",  # no fetch: the stub remote has no fetch URL
               UV_OFFLINE="1", HTTP_PROXY="http://127.0.0.1:9", HTTPS_PROXY="http://127.0.0.1:9", NO_PROXY="")
    run = Run(scratch, env)
    for step in STEPS:
        getattr(run, step)()
    return run
