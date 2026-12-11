"""Missing move-proof dependencies fail closed in both installed environments."""

import os
import subprocess
from pathlib import Path

import pytest

from shared.tests.test_tag_binding_criterion_moves import _MOVE as _MOVES, _SPEC, _spec, _TEST, _test
from shared.tests.test_tag_binding_gate_integration import RUN, _repo
from tools.verifiers import tag_binding_gate as gate


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("via_delivery", [False, True], ids=["uv-verifier", "uv-delivery-child"])
def test_missing_parser_is_a_finding_through_both_uv_entry_points(tmp_path, via_delivery):
    root, sha = _repo(tmp_path, {_SPEC: _spec(before=True), _TEST: _test(*_MOVES)},
                      {_SPEC: _spec(rows=_MOVES), _TEST: _test(*_MOVES.values())})
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    entry = scripts / "tools" / "verify_iterate_finalization.py"
    args = ["--project-root", str(root), "--run-id", RUN, "--commit", sha]
    if via_delivery:
        # Use the delivery entry's exact environment and real reverify child;
        # do not enter the unrelated GitHub delivery loop.
        delivery = scripts / "tools" / "deliver_pr.py"
        metadata = delivery.read_text(encoding="utf-8").split("# ///\n", 1)[0] + "# ///\n"
        entry = tmp_path / "delivery_probe.py"
        entry.write_text(metadata + (
            "import runpy, sys\nfrom pathlib import Path\n"
            f"runpy.run_path({str(delivery)!r}, run_name='delivery_probe')\n"
            "from lib.pr_delivery_host import reverify\n"
            "raise SystemExit(0 if reverify(Path(sys.argv[1]), sys.argv[2], sys.argv[3]) else 1)\n"
        ), encoding="utf-8")
        args = [str(root), RUN, sha]
    (tmp_path / "sitecustomize.py").write_text(
        "import builtins\n"
        "real_import = builtins.__import__\n"
        "def no_parser(name, *args, **kwargs):\n"
        "    if name == 'markdown_it' or name.startswith('markdown_it.'):\n"
        "        raise ImportError('simulated missing Markdown library')\n"
        "    return real_import(name, *args, **kwargs)\n"
        "builtins.__import__ = no_parser\n", encoding="utf-8",
    )
    # Project sync can cache the wheels without the registry metadata needed by an inline script.
    # Let uv resolve the two script pins from PyPI without using caller-supplied package sources.
    source_overrides = {"UV_INDEX", "UV_DEFAULT_INDEX", "UV_INDEX_URL", "UV_EXTRA_INDEX_URL",
                        "UV_FIND_LINKS", "UV_NO_INDEX", "UV_OFFLINE"}
    env = {key: value for key, value in os.environ.items() if key.upper() not in source_overrides}
    result = subprocess.run(
        ["uv", "run", "--no-project", "--no-config", "--default-index", "https://pypi.org/simple",
         "--script", str(entry), *args],
        cwd=root, env={**env, "PYTHONPATH": str(tmp_path), "PYTHONIOENCODING": "utf-8"},
        capture_output=True, text=True, encoding="utf-8", timeout=90, check=False,
    )
    report = result.stdout + result.stderr
    assert result.returncode == 1 and gate.CHECK_NAME in report, report
    assert "Markdown move proof requires markdown-it-py==4.0.0 and mdurl==0.1.2" in report, report
    assert "Traceback" not in report, report
