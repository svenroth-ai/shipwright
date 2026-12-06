"""agent-docs C2: the fixed byte ceiling for always-loaded docs - report by default, blocking per project.

The subprocess test checks the real process contract; the in-process ``main()`` tests make the CLI's own lines
register on diff coverage (a subprocess child runs outside the parent's coverage instrumentation).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from lib import agent_doc_ceiling as ceiling  # noqa: E402
from tools.check_agent_doc_ceiling import DEFAULT_CONVENTIONS, main  # noqa: E402

_CLI = _SCRIPTS / "tools" / "check_agent_doc_ceiling.py"
_AGENT_DOCS = ".shipwright/agent_docs"


def _doc(root: Path, rel: str, size: int) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)


def _override(root: Path, blocking) -> None:
    cfg = root / ".shipwright" / "config" / "shipwright_iterate_config.json"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(json.dumps({"agent_doc_ceiling": {"blocking": blocking}}), encoding="utf-8")


def _conventions(tmp_path: Path, **section) -> Path:
    body = {"max_bytes": 100, "blocking": False, "docs": ["a.md"]} | section
    path = tmp_path / "conventions.json"
    path.write_text(json.dumps({"sections": {"agent_doc_ceiling": body}}), encoding="utf-8")
    return path


@pytest.fixture
def claude_md_stat_denied(monkeypatch):
    """``stat`` of any ``CLAUDE.md`` fails with a permission error (a doc that exists and cannot be measured)."""
    real = Path.stat

    def boom(self, *a, **k):
        if self.name == "CLAUDE.md":
            raise PermissionError("denied")
        return real(self, *a, **k)

    monkeypatch.setattr(Path, "stat", boom)


@pytest.mark.covers("FR-01.11/AC111")
def test_shipped_section_is_80000_bytes_report_only_over_the_five_docs():
    cfg = ceiling.load_ceiling(DEFAULT_CONVENTIONS)
    assert cfg["max_bytes"] == 80_000
    assert cfg["blocking"] is False, "conventions.json ships to every project: the default must be report only"
    assert cfg["docs"] == [
        f"{_AGENT_DOCS}/conventions.md", f"{_AGENT_DOCS}/architecture.md", f"{_AGENT_DOCS}/decision_log_index.md",
        "{shared_root}/constitution.md", "CLAUDE.md",
    ]


@pytest.mark.covers("FR-01.11/AC111")
def test_report_lists_bytes_per_doc_and_the_read_k_of_n_shortfall(tmp_path, capsys):
    _doc(tmp_path, f"{_AGENT_DOCS}/conventions.md", 90_000)
    _doc(tmp_path, "CLAUDE.md", 1_000)
    assert main(["--project-root", str(tmp_path)]) == 0  # report only: an oversized doc does not fail
    report = json.loads(capsys.readouterr().out)
    rows = {r["path"]: r for r in report["files"]}
    assert rows[f"{_AGENT_DOCS}/conventions.md"]["bytes"] == 90_000
    assert rows[f"{_AGENT_DOCS}/conventions.md"]["exceeds"] is True
    assert "read about 80000 of 90000 bytes" in rows[f"{_AGENT_DOCS}/conventions.md"]["note"]
    assert rows["CLAUDE.md"]["exceeds"] is False and "note" not in rows["CLAUDE.md"]
    assert rows[f"{_AGENT_DOCS}/architecture.md"] == {"path": f"{_AGENT_DOCS}/architecture.md", "exists": False}
    assert report["any_exceeds"] is True and report["blocking"] is False and report["blocking_source"] == "default"


@pytest.mark.covers("FR-01.11/AC111")
def test_exactly_at_the_ceiling_fits(tmp_path):
    _doc(tmp_path, "CLAUDE.md", 80_000)
    assert ceiling.measure(tmp_path, ["CLAUDE.md"], 80_000)["any_exceeds"] is False
    _doc(tmp_path, "CLAUDE.md", 80_001)
    assert ceiling.measure(tmp_path, ["CLAUDE.md"], 80_000)["any_exceeds"] is True


@pytest.mark.covers("FR-01.11/AC111")
def test_synthetic_oversize_doc_fails_the_blocking_mode(tmp_path):
    _doc(tmp_path, "CLAUDE.md", 80_001)
    proc = subprocess.run([sys.executable, str(_CLI), "--project-root", str(tmp_path), "--blocking"], capture_output=True, text=True, check=False)
    assert proc.returncode == 1
    assert json.loads(proc.stdout)["blocking_source"] == "flag"


@pytest.mark.covers("FR-01.11/AC111")
def test_project_override_turns_blocking_on_and_a_fitting_project_passes(tmp_path):
    _override(tmp_path, True)
    _doc(tmp_path, "CLAUDE.md", 10)
    assert main(["--project-root", str(tmp_path)]) == 0
    _doc(tmp_path, "CLAUDE.md", 80_001)
    assert main(["--project-root", str(tmp_path)]) == 1
    assert main(["--project-root", str(tmp_path), "--report-only"]) == 0  # an explicit flag wins over the project override


@pytest.mark.covers("FR-01.11/AC111")
def test_project_without_override_stays_report_only_even_when_oversize(tmp_path):
    _doc(tmp_path, "CLAUDE.md", 500_000)
    assert main(["--project-root", str(tmp_path)]) == 0
    _override(tmp_path, False)
    assert main(["--project-root", str(tmp_path)]) == 0


@pytest.mark.covers("FR-01.11/AC111")
@pytest.mark.parametrize("bad", ["yes", 1, None])
def test_non_boolean_override_is_an_error_not_a_default(tmp_path, bad, capsys):
    _override(tmp_path, bad)
    assert main(["--project-root", str(tmp_path)]) == 2
    assert "blocking must be true or false" in capsys.readouterr().err


@pytest.mark.covers("FR-01.11/AC111")
def test_unreadable_project_config_is_an_error(tmp_path, capsys):
    cfg = tmp_path / ".shipwright" / "config" / "shipwright_iterate_config.json"
    cfg.parent.mkdir(parents=True)
    cfg.write_text("{not json", encoding="utf-8")
    assert main(["--project-root", str(tmp_path)]) == 2
    assert "unreadable" in capsys.readouterr().err


@pytest.mark.covers("FR-01.11/AC111")
def test_iterate_config_without_the_block_keeps_the_default(tmp_path):
    cfg = tmp_path / ".shipwright" / "config" / "shipwright_iterate_config.json"
    cfg.parent.mkdir(parents=True)
    cfg.write_text(json.dumps({"ac_decision": {"mode": "auto"}}), encoding="utf-8")
    assert ceiling.resolve_blocking(tmp_path, False) == (False, "default")


@pytest.mark.covers("FR-01.11/AC111")
@pytest.mark.parametrize("section", [{"max_bytes": 0}, {"max_bytes": True}, {"blocking": "no"}, {"docs": []}, {"docs": [""]}])
def test_malformed_shipped_section_is_rejected(tmp_path, section):
    with pytest.raises(ceiling.CeilingConfigError):
        ceiling.load_ceiling(_conventions(tmp_path, **section))


@pytest.mark.covers("FR-01.11/AC111")
def test_missing_shipped_section_is_rejected(tmp_path):
    path = tmp_path / "conventions.json"
    path.write_text(json.dumps({"sections": {}}), encoding="utf-8")
    with pytest.raises(ceiling.CeilingConfigError):
        ceiling.load_ceiling(path)
    assert main(["--project-root", str(tmp_path), "--conventions", str(path)]) == 2


@pytest.mark.covers("FR-01.11/AC111")
def test_unmeasurable_doc_is_reported_as_unknown_not_fine(tmp_path, claude_md_stat_denied):
    _doc(tmp_path, "CLAUDE.md", 10)
    report = ceiling.measure(tmp_path, ["CLAUDE.md"], 80_000)
    row = report["files"][0]
    assert row["exceeds"] is None and "denied" in row["error"]
    assert report["any_exceeds"] is False and report["any_unmeasurable"] is True


@pytest.mark.covers("FR-01.11/AC111")
def test_unmeasurable_doc_fails_blocking_and_only_shows_in_report_only(tmp_path, claude_md_stat_denied, capsys):
    _doc(tmp_path, "CLAUDE.md", 10)
    assert main(["--project-root", str(tmp_path), "--blocking"]) == 1
    assert "denied" in capsys.readouterr().out
    assert main(["--project-root", str(tmp_path), "--report-only"]) == 0
    assert "denied" in capsys.readouterr().out


@pytest.mark.covers("FR-01.11/AC111")
def test_cli_run_from_another_directory_measures_the_given_project(tmp_path):
    project, elsewhere = tmp_path / "proj", tmp_path / "elsewhere"
    elsewhere.mkdir()
    _doc(project, "CLAUDE.md", 80_001)
    _override(project, True)
    proc = subprocess.run([sys.executable, str(_CLI), "--project-root", str(project)], cwd=elsewhere, capture_output=True, text=True, check=False)
    assert proc.returncode == 1, proc.stderr
    report = json.loads(proc.stdout)
    assert report["blocking_source"].endswith("shipwright_iterate_config.json")
    assert {r["path"]: r.get("bytes") for r in report["files"]}["CLAUDE.md"] == 80_001


@pytest.mark.covers("FR-01.11/AC111")
def test_missing_shipped_config_file_is_exit_2(tmp_path, capsys):
    assert main(["--project-root", str(tmp_path), "--conventions", str(tmp_path / "nope.json")]) == 2
    assert "agent_doc_ceiling" in capsys.readouterr().err


@pytest.mark.covers("FR-01.11/AC111")
def test_every_shipped_doc_is_one_the_iterate_loader_names_and_step_1a_calls_the_tool():
    """The shipped list must not drift from what iterate reads (architecture review, second reviewer): each doc is named
    by the loader reference or the skill's governing-rules line, and the loader reference calls this tool."""
    iterate = Path(__file__).resolve().parents[2] / "plugins" / "shipwright-iterate" / "skills" / "iterate"
    loader = (iterate / "references" / "context-loading.md").read_text(encoding="utf-8")
    named = loader + (iterate / "SKILL.md").read_text(encoding="utf-8")
    for rel in ceiling.load_ceiling(DEFAULT_CONVENTIONS)["docs"]:
        # the skill names an installation doc by its repo path
        assert rel.replace(ceiling.SHARED_PREFIX, "shared/") in named, f"{rel} is in the shipped ceiling list but iterate's loader does not name it"
    assert "check_agent_doc_ceiling.py" in loader
    # the check runs BEFORE the first covered read (architecture + code review, second reviewer)
    assert loader.index("check_agent_doc_ceiling.py") < loader.index("2. `CLAUDE.md`")


@pytest.mark.covers("FR-01.11/AC111")
@pytest.mark.parametrize("section", [None, [], "x", 3])
def test_non_object_shipped_section_is_a_config_error_not_a_traceback(tmp_path, section, capsys):
    path = tmp_path / "conventions.json"
    path.write_text(json.dumps({"sections": {"agent_doc_ceiling": section}}), encoding="utf-8")
    assert main(["--project-root", str(tmp_path), "--conventions", str(path)]) == 2
    assert "agent_doc_ceiling" in capsys.readouterr().err


@pytest.mark.covers("FR-01.11/AC111")
@pytest.mark.parametrize("block", [True, "blocking", [], 1])
def test_non_object_project_block_is_an_error_not_report_only(tmp_path, block, capsys):
    cfg = tmp_path / ".shipwright" / "config" / "shipwright_iterate_config.json"
    cfg.parent.mkdir(parents=True)
    cfg.write_text(json.dumps({"agent_doc_ceiling": block}), encoding="utf-8")
    _doc(tmp_path, "CLAUDE.md", 80_001)
    assert main(["--project-root", str(tmp_path)]) == 2
    assert "must be an object" in capsys.readouterr().err


@pytest.mark.covers("FR-01.11/AC111")
def test_doc_path_that_is_a_directory_is_unmeasurable_and_fails_blocking(tmp_path):
    (tmp_path / "CLAUDE.md").mkdir()
    report = ceiling.measure(tmp_path, ["CLAUDE.md"], 80_000)
    assert report["files"][0]["exceeds"] is None and report["any_unmeasurable"] is True
    assert main(["--project-root", str(tmp_path), "--blocking"]) == 1


@pytest.mark.covers("FR-01.11/AC111")
def test_two_copies_of_the_iterate_config_fail_closed_with_the_layout_text(tmp_path, capsys):
    """A layout fault (the file at the root AND in the config folder) is an error with its own text, never a traceback."""
    (tmp_path / ".shipwright" / "config").mkdir(parents=True)
    for rel in ("shipwright_iterate_config.json", ".shipwright/config/shipwright_iterate_config.json"):
        (tmp_path / rel).write_text("{}", encoding="utf-8")
    assert main(["--project-root", str(tmp_path)]) == 2
    assert capsys.readouterr().err.strip().startswith("{")


@pytest.mark.covers("FR-01.11/AC111")
def test_constitution_is_measured_in_the_installation_for_a_project_without_a_shared_folder(tmp_path):
    _doc(tmp_path, "CLAUDE.md", 10)
    proc = subprocess.run([sys.executable, str(_CLI), "--project-root", str(tmp_path)], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    assert not (tmp_path / "shared").exists()
    row = {r["path"]: r for r in json.loads(proc.stdout)["files"]}["{shared_root}/constitution.md"]
    assert row["exists"] is True and row["bytes"] == (_SCRIPTS.parent / "constitution.md").stat().st_size > 0


@pytest.mark.covers("FR-01.11/AC111")
def test_oversize_installation_doc_names_a_readable_path(tmp_path):
    _doc(tmp_path, "install/constitution.md", 101)
    report = ceiling.measure(tmp_path / "proj", ["{shared_root}/constitution.md"], 100, shared_root=tmp_path / "install")
    assert report["any_exceeds"] is True
    assert (tmp_path / "install" / "constitution.md").as_posix() in report["files"][0]["note"]


@pytest.mark.covers("FR-01.11/AC111")
@pytest.mark.parametrize("flags", [[], ["--blocking"], ["--report-only"]])
def test_non_existent_project_root_is_exit_2(tmp_path, flags, capsys):
    assert main(["--project-root", str(tmp_path / "nope"), *flags]) == 2
    assert "not a directory" in capsys.readouterr().err


@pytest.mark.covers("FR-01.11/AC111")
@pytest.mark.parametrize("top", [[], "x", 3, None, True])
def test_iterate_config_whose_top_level_is_not_an_object_is_exit_2(tmp_path, top, capsys):
    cfg = tmp_path / ".shipwright" / "config" / "shipwright_iterate_config.json"
    cfg.parent.mkdir(parents=True)
    cfg.write_text(json.dumps(top), encoding="utf-8")
    assert main(["--project-root", str(tmp_path)]) == 2
    assert "must hold a JSON object" in capsys.readouterr().err
