"""Learnings of the dfp-grade conversion built into the generator: growth and host in the savings table, the closing checklist, the disposition hint, the pin roots."""

from __future__ import annotations

import copy
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

from lib import conversion_closing as closing  # noqa: E402
from lib import conversion_closure as cc  # noqa: E402
from lib import conversion_final as cf  # noqa: E402
from lib import conversion_pins as pins  # noqa: E402
from lib.findings_disposition import analyse, malformed_hint  # noqa: E402

M = {"tests": 100, "test_seconds": 277.0, "pins_replaced": 4, "orphans_removed": 0, "prompt_lines": 300, "gates": 9}
SAV = {"version": 1, "tz": {**M, "host": "windows-native"}, "after_wave": {**M, "tests": 112, "test_seconds": 120.0, "prompt_lines": 290, "host": "wsl"}, "removed": []}


@pytest.mark.covers("FR-01.27/AC151")
def test_growth_is_said_as_growth_and_seconds_from_two_hosts_are_not_a_saving():
    text = "\n".join(cf._savings(SAV))
    assert "grew by 12" in text and "**Growth, not a saving:**" in text and "tests grew by 12" in text
    assert "fell by 10" in text                                                      # instruction lines went down: said as a fall
    assert "not comparable (measured on windows-native and on wsl)" in text and "-157" not in text
    assert "Seconds measured on different hosts" in text


@pytest.mark.covers("FR-01.27/AC151")
def test_the_same_host_compares_run_time_an_unknown_host_is_said_and_a_before_column_is_optional():
    same = copy.deepcopy(SAV)
    same["tz"]["host"] = same["after_wave"]["host"] = "wsl"
    text = "\n".join(cf._savings(same))
    assert "fell by 157" in text and "Seconds measured on different hosts" not in text
    old = copy.deepcopy(SAV)
    del old["tz"]["host"], old["after_wave"]["host"]
    assert "unknown host" in "\n".join(cf._savings(old))
    withb = {**SAV, "before": {**M, "tests": 90, "host": "windows-native"}}
    out = "\n".join(cf._savings(withb))
    assert "Before the conversion" in out and "Change since before" in out and "from before the conversion to after the fix wave" in out
    assert cc.savings_problems({**withb, "removed": []}) == []
    assert cc.savings_problems({**SAV, "tz": {**SAV["tz"], "host": ""}}) == ["tz.host must be a non-empty text (where the test run time was measured)"]


@pytest.mark.covers("FR-01.27/AC151")
def test_the_host_command_prints_one_known_word():
    r = subprocess.run([sys.executable, str(ROOT / "shared" / "scripts" / "tools" / "conversion_wave.py"), "host"], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout.strip() == cc.current_host() and cc.current_host() in {"windows-native", "wsl", "macos", "linux-native"}


@pytest.mark.covers("FR-01.27/AC154")
def test_the_closing_checklist_lists_every_step_says_whether_the_golden_lock_exists_and_is_not_an_open_point():
    for state, word in ((True, "was found"), (False, "was NOT found"), (None, "could not be checked")):
        lines = closing.section("shipwright-x", state)
        text = "\n".join(lines)
        assert word in text and "golden_lock.py --plugin shipwright-x" in text and "operator-gated" in text
        assert len([ln for ln in lines if ln.startswith("- ")]) == len(closing.ITEMS) == 9
    closure = {"open_findings": [], "findings_problems": [], "weight_without_decision": [], "weight_default_later": [], "findings_default_later": []}
    kw = dict(plugin="shipwright-x", units=[], prs={}, results={}, findings_text="", titles={}, closure=closure, resolved={"findings": {}, "weight": {}}, rows=[],
              savings={**SAV}, orphans=[])
    doc, problems = cf.render(**kw, closing=closing.section("shipwright-x", False))
    assert "## Still to do after this report" in doc and not any("golden" in p for p in problems)
    assert "## Still to do" not in cf.render(**kw)[0]


@pytest.mark.covers("FR-01.11/AC155")
def test_a_semicolon_inside_a_note_cuts_the_value_and_the_message_names_the_fragments():
    text = "- **F-01: x**\nDisposition: F-01: unit dfp/Wf-F-01 (fix a; then check b)\n"
    rep = analyse(text)
    vals = rep.malformed["F-01"]
    assert vals == ["unit dfp/Wf-F-01 (fix a", "then check b)"]
    hint = malformed_hint(vals)
    assert "'unit dfp/Wf-F-01 (fix a'" in hint and "must not appear inside a parenthetical" in hint
    closure = cc.closure(text, {"findings": {"F-01": "take along"}, "weight": {}}, {"entries": []})
    assert any("has a malformed answer" in p and "must not appear inside a parenthetical" in p for p in closure["findings_problems"])
    assert malformed_hint(["unknown value"]) == ""


@pytest.mark.covers("FR-01.27/AC152")
def test_the_pin_search_adds_the_shared_tests_root_when_it_exists_and_does_not_duplicate_it(tmp_path):
    class View:
        def __init__(self, dirs):
            self.dirs = set(dirs)

        def is_dir(self, rel):
            return rel in self.dirs

    d = {"test_roots": ["plugins/x/tests"]}
    assert pins.pin_roots(d, View({"shared/tests"})) == ["plugins/x/tests", "shared/tests"]
    assert pins.pin_roots(d, View(set())) == ["plugins/x/tests"]
    assert pins.pin_roots({"test_roots": ["plugins/x/tests", "shared/tests"]}, View({"shared/tests"})) == ["plugins/x/tests", "shared/tests"]
    assert pins.pin_roots({"test_roots": ["shared"]}, View({"shared/tests"})) == ["shared"]          # already inside a listed root
    assert "shared/tests" in pins.PIN_EXTRA_ROOTS


@pytest.mark.covers("FR-01.27/AC152")
def test_seed_finds_a_shared_test_that_names_the_prose(tmp_path):
    (tmp_path / "plugins" / "x" / "tests").mkdir(parents=True)
    (tmp_path / "plugins" / "x" / "skills").mkdir(parents=True)
    (tmp_path / "shared" / "tests").mkdir(parents=True)
    (tmp_path / "plugins" / "x" / "skills" / "SKILL.md").write_text("prose", encoding="utf-8")
    (tmp_path / "shared" / "tests" / "test_names_it.py").write_text("P = 'plugins/x/skills/SKILL.md'\n", encoding="utf-8")
    from lib.conversion_repo_view import open_view
    d = {"plugin": "shipwright-x", "plugin_root": "plugins/x", "prose_inputs": ["plugins/x/skills"], "prose_exclude": [], "test_roots": ["plugins/x/tests"]}
    assert pins.seed(d, open_view(tmp_path)) == ["shared/tests/test_names_it.py"]


@pytest.mark.covers("FR-01.27/AC154")
def test_the_conversion_rules_document_names_the_same_closing_steps_and_the_retire_amendment():
    doc = (ROOT / "docs" / "plugin-conversion-rules.md").read_text(encoding="utf-8")
    for key in ("golden_lock.py --plugin", "pinned_prose", "promise-lock coverage", "after_wave", "plugin cache sync", "canary", "Rt-F-nn", "RUNNER_RULES"):
        assert key in doc, key
    assert "`retire`" in (ROOT / "shared" / "prompts" / "plugin-conversion-rules.md").read_text(encoding="utf-8")
