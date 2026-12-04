"""Regenerate ``expected.json`` from the ORIGINAL external harness (read-only import) and check the moved modules against it.

    uv run shared/tests/fixtures/fullrun/regenerate_expected.py <folder with the original runscenario.py, fullrun_report.py,
                                                                   gh_model_shim.py and agg.py>

Not run by any test (the original lives outside the repository): it documents where the fixture came from and lets a
maintainer who still has the original re-check or refresh it. It writes ``expected.json`` and exits 1 when the moved
modules differ from the original on any part.
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
TESTS, TESTKIT = HERE.parents[1], HERE.parents[2] / "testkit"
sys.path[:0] = [str(TESTS), str(TESTKIT)]
import _fullrun_equality as eq  # noqa: E402


def original_api(orig: Path) -> SimpleNamespace:
    sys.path.insert(0, str(orig))
    import fullrun_report as fr
    import runscenario as rs
    sys.path.remove(str(orig))

    def summarize(arg):
        done = subprocess.run([sys.executable, "-B", str(orig / "agg.py")], cwd=str(Path(arg).parent), capture_output=True,
                              text=True, encoding="utf-8", check=True)
        return done.stdout.splitlines()

    return SimpleNamespace(
        policy_for=rs.policy_for, inject=rs.inject, write_env_sh=rs.write_env_sh, write_shims=rs.write_shims,
        shim_path=orig / "gh_model_shim.py", PROMPT=rs.PROMPT, PROMPT_SUB=rs.PROMPT_SUB, settings=rs._settings,
        classify=fr.classify, parse_transcript=fr.parse_transcript, model_commands=fr.model_commands,
        synth_steps=fr.synth_steps, write_diff=fr.write_diff, evidence=fr.evidence,
        evidence_improvisations=fr.evidence_improvisations, timeline=fr.timeline, order_flags=fr.order_flags, summarize=summarize)


def moved_api() -> SimpleNamespace:
    import fullrun_agg as a
    import fullrun_capture as c
    import fullrun_classify as k
    import fullrun_diff as d
    import fullrun_env as e
    import fullrun_evidence as v
    import fullrun_prompts as p
    return SimpleNamespace(
        policy_for=c.policy_for, inject=c.inject, write_env_sh=e.write_env_sh, write_shims=e.write_shims, shim_path=e.SHIM,
        PROMPT=p.PROMPT, PROMPT_SUB=p.PROMPT_SUB, settings=e.settings, classify=k.classify,
        parse_transcript=k.parse_transcript, model_commands=k.model_commands, synth_steps=k.synth_steps,
        write_diff=d.write_diff, evidence=v.evidence, evidence_improvisations=v.evidence_improvisations,
        timeline=v.timeline, order_flags=v.order_flags, summarize=a.summarize)


def run(api) -> dict:
    out = {}
    for name in ("build", "collect", "report"):
        with tempfile.TemporaryDirectory() as tmp:
            out[name] = eq.norm(getattr(eq, f"compute_{name}")(api, Path(tmp)))
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    orig = Path(argv[0])
    expected, moved = run(original_api(orig)), run(moved_api())
    differing = [k for k in expected if expected[k] != moved[k]]
    expected["_provenance"] = {
        "generated_on": platform.system(),
        "note": "expected values produced by running inputs.json through the original external harness (read-only import); sha256 of the original files:",
        "sha256": {n: hashlib.sha256((orig / n).read_bytes()).hexdigest()
                   for n in ("runscenario.py", "fullrun_report.py", "gh_model_shim.py", "agg.py")}}
    (HERE / "expected.json").write_text(json.dumps(expected, indent=1, ensure_ascii=False, sort_keys=True) + "\n",
                                        encoding="utf-8", newline="\n")
    print("moved modules differ from the original in:", differing or "nothing")
    return 1 if differing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
