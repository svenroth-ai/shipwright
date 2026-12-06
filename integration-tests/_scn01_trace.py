"""SCN-01 harness, second half: what a run leaves behind, normalised so two runs of the same behaviour compare equal.

``trace(run)`` is the golden trace (``golden/scn01_iterate.trace.json``); ``python integration-tests/_scn01_trace.py --regen``
rewrites it from a fresh run (an operator step, never CI). Paths, time stamps, SHAs and the run id become placeholders through
``golden_trace.normalize_text``; the text a model writes (PR title and body) is masked as in the changelog traces.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared" / "testkit"))

import golden_trace as gt  # noqa: E402
from _scn01_iterate import BRANCH, REQUEST, RUN_ID, Run, run_scenario  # noqa: E402

GOLDEN = Path(__file__).resolve().parent / "golden" / "scn01_iterate.trace.json"


def _records(run: Run, norm) -> dict[str, Any]:
    """The decisions the tools wrote, as the verifier alone would not pin them: the frozen criterion, the review statuses, the event."""
    iterate = run.wt / ".shipwright" / "planning" / "iterate" / RUN_ID
    frozen = json.loads((iterate / "ac-record.jsonl").read_text(encoding="utf-8").splitlines()[0])
    reviews = json.loads((iterate / "reviews.json").read_text(encoding="utf-8"))["reviews"]
    events = [json.loads(line) for line in (run.wt / "shipwright_events.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    done = [e for e in events if e.get("type") == "work_completed" and e.get("adr_id") == RUN_ID]
    keep = ("intent", "spec_impact", "affected_frs", "affected_acs", "source", "commit")
    return {"ac_record": {"kind": frozen.get("kind"), "items": [{"kind": i.get("kind"), "owner_fr": i.get("owner_fr")} for i in frozen.get("items", [])]},
            "reviews": {name: row.get("status") for name, row in sorted(reviews.items())},
            "work_completed": [gt._norm_value(norm, {k: e.get(k) for k in keep}) for e in done]}


def trace(run: Run) -> dict[str, Any]:
    """What the scenario left behind, normalised: step results, the branch's commits, the verifier's rows, the host's records."""
    scratch = run.scratch
    paths = {"repo": scratch.repo, "origin": scratch.origin, "root": scratch.root}
    known = sorted({sha for r in (scratch.repo, scratch.origin) for sha in gt._git(r, "rev-list", "--all").split()})

    def norm(text: str) -> str:
        text = gt.normalize_text(text, paths=paths, literals={RUN_ID: "run-id"})
        return re.sub(r"\b[0-9a-f]{7,39}\b", lambda m: "<sha>" if any(k.startswith(m.group(0)) for k in known) else m.group(0), text)

    base = run.git("merge-base", "origin/main", BRANCH, cwd=scratch.repo)
    commits = []
    for sha in run.git("rev-list", "--reverse", f"{base}..{BRANCH}", cwd=scratch.repo).split():
        commits.append({"subject": norm(run.git("log", "-1", "--format=%s", sha, cwd=scratch.repo)),
                        "changes": sorted(f"{s} {gt.stable_path(norm(p))}" for s, p in gt._name_status(scratch.repo, sha))})
    merged = run.git("log", "-1", "--format=%s", "main", cwd=scratch.origin)  # the squash commit on the host
    prs = [{k: gt.MASK if k in ("title", "body") else norm(str(p.get(k))) for k in ("number", "head", "base", "title", "body", "state")}
           for p in scratch.gh_state().get("prs", [])]
    argv = [{"argv": [norm(a) for a in gt._mask_inline_notes(e["argv"])], "exit": e["exit"]} for e in scratch.gh_argv_log()]
    return {
        "records": _records(run, norm),
        "schema": gt.SCHEMA_VERSION,
        "scenario": "SCN-01",
        "request": REQUEST,
        "canned": ["request", "stage-2 scout size (small)", "plan stub text", "spec and code review replies", "pr create and merge commands (deliver_pr.py is not run)", "host checks green before the merge"],  # not decisions of the tools
        "steps": [{"step": s.step, "exit_code": s.exit_code, "fields": gt._norm_value(norm, s.output)} for s in run.steps],
        "branch_commits": commits,
        "f11_verifier": [[status, norm(name)] for status, name in run.verifier],
        "host": {"squash_commit": norm(merged), "prs": prs, "gh_argv": argv},
    }


def main(argv: list[str]) -> None:
    """``--regen``: rewrite the golden trace from a fresh run and print what changed (an operator step, never CI).

    A changed trace means a tool behaves differently: say why in the change record (changelog drop) before committing it."""
    import difflib
    import tempfile
    if argv != ["--regen"]:
        raise SystemExit("usage: _scn01_trace.py --regen")
    with tempfile.TemporaryDirectory(prefix="scn01-") as tmp:
        text = gt.dumps(trace(run_scenario(Path(tmp) / "s")))
    old = GOLDEN.read_text(encoding="utf-8") if GOLDEN.is_file() else ""
    sys.stdout.writelines(difflib.unified_diff(old.splitlines(True), text.splitlines(True), "old golden", "new golden"))
    GOLDEN.parent.mkdir(parents=True, exist_ok=True)
    GOLDEN.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {GOLDEN}")


if __name__ == "__main__":
    main(sys.argv[1:])
