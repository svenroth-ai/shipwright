"""Binding analysis, review round 4: plugin data read through helpers and globs, source-text pins, readable module-level marks, wider dynamic doors,
and the unreadable-skip gap message (campaign dfp-binding, G11)."""

from __future__ import annotations

import pytest

from lib.conversion_binding_chain import gaps
from shared.tests.conversion_binding_helpers import COVER_AC1, analyse, build, by_test, pytest_file

pytestmark = pytest.mark.covers("FR-01.27/AC109")
PLAIN = "def test_x():\n    assert 1\n"


def _rows(tmp_path, tests, extra=None):
    build(tmp_path, tests, extra=extra)
    return by_test(analyse(tmp_path))


def _row(tmp_path, tests, extra=None, test="test_x.py::test_x"):
    return _rows(tmp_path, tests, extra)[test]


def _is_data(row) -> bool:
    return row["class"] == "uncertain" and row["reason"] == "reads plugin data"


def test_a_plain_test_is_not_plugin_data(tmp_path):
    assert not _is_data(_row(tmp_path, {"test_x.py": pytest_file(PLAIN)}))


def test_a_conftest_fixture_reading_hooks_json_is_plugin_data(tmp_path):
    conf = "import pytest\n\n@pytest.fixture\ndef hooks():\n    return open('plugins/acme/hooks/hooks.json').read()\n"
    assert _is_data(_row(tmp_path, {"test_x.py": pytest_file("def test_x(hooks):\n    assert hooks\n"), "conftest.py": conf}))


def test_a_helper_outside_the_test_roots_reading_plugin_data_counts(tmp_path):
    helper = "def text():\n    return open('plugins/acme/skills/acme/SKILL.md').read()\n"
    body = pytest_file("from reader import text\n\ndef test_x():\n    assert text()\n")
    assert _is_data(_row(tmp_path, {"test_x.py": body}, extra={"plugins/acme/tests/reader.py": helper}))


def test_a_glob_over_skill_references_is_plugin_data(tmp_path):
    body = pytest_file("def test_x(tmp_path):\n    assert list(tmp_path.glob('skills/x/references/*.md')) == []\n")
    extra = {"plugins/acme/skills/x/references/a.md": "a\n"}
    assert _is_data(_row(tmp_path, {"test_x.py": body}, extra=extra))
    body = pytest_file("def test_x(root):\n    assert sorted(root.glob('*.md')) == []\n")
    assert _is_data(_row(tmp_path / "g", {"test_x.py": body}, extra=extra))   # the glob matches a data file name


@pytest.mark.parametrize("literal", ["skills", "hooks", "agents", "skills/acme", "references/a.md"])
def test_a_directory_name_under_the_plugin_root_is_plugin_data(tmp_path, literal):
    body = pytest_file(f"def test_x():\n    assert '{literal}'\n")
    extra = {"plugins/acme/agents/reviewer.md": "r\n", "plugins/acme/skills/acme/references/a.md": "a\n"}
    assert _is_data(_row(tmp_path, {"test_x.py": body}, extra=extra))


def test_a_sentence_is_not_a_path(tmp_path):
    assert not _is_data(_row(tmp_path, {"test_x.py": pytest_file("def test_x():\n    assert 'skills and hooks'\n")}))


# --- a source-text pin
PIN = "def test_x():\n    assert 'def core' in open('plugins/acme/scripts/lib/core.py').read()\n"


def test_a_literal_naming_a_plugin_py_file_is_a_source_text_pin(tmp_path):
    assert _is_data(_row(tmp_path, {"test_x.py": pytest_file(PIN)}))


def test_the_same_literal_is_no_pin_when_the_test_imports_that_module(tmp_path):
    body = pytest_file("import core\n\n" + PIN)
    assert not _is_data(_row(tmp_path, {"test_x.py": body}))


# --- module-level marks
REAL_SHAPE = ('import pytest\n\nCOVERS = pytest.mark.covers("FR-09.01/AC01")\nDRIVERS = pytest.mark.parametrize("n", [1, 2])\n\n\n'
              '@pytest.mark.parametrize("text", ["a", "b"])\n@COVERS\ndef test_x(text):\n    pass\n\n\n@DRIVERS\n@COVERS\ndef test_y(n):\n    pass\n')


def test_a_module_level_covers_mark_used_as_a_decorator_is_readable(tmp_path):
    rows = _rows(tmp_path, {"test_x.py": REAL_SHAPE})
    for name in ("test_x", "test_y"):
        row = rows[f"test_x.py::{name}"]
        assert row["class"] == "bound" and row["covers"] == ["FR-09.01/AC01"], row
    assert rows["test_x.py::test_y"]["skip"] is None


def test_a_module_level_mark_that_is_reassigned_stays_unreadable(tmp_path):
    body = 'import pytest\n\nM = pytest.mark.skip\nM = pytest.mark.slow\n\n\n@M\ndef test_x():\n    pass\n'
    row = _row(tmp_path, {"test_x.py": body})
    assert row["class"] == "uncertain" and row["reason"] == "marker not readable"


def test_a_list_of_marks_stays_unreadable(tmp_path):
    body = 'import pytest\n\nALL = [pytest.mark.slow]\n\n\n@ALL\ndef test_x():\n    pass\n'
    assert _row(tmp_path, {"test_x.py": body})["reason"] == "marker not readable"


def test_a_bound_skip_mark_is_a_static_skip(tmp_path):
    body = 'import pytest\n\nOFF = pytest.mark.skip(reason="x")\n\n\n@OFF\n' + COVER_AC1 + "def test_x():\n    pass\n"
    assert _row(tmp_path, {"test_x.py": body})["skip"] == "static"


def test_an_imported_decorator_on_a_marked_test_is_unreadable_and_covers_nothing(tmp_path):
    body = 'import pytest\nfrom helperlib import maybe_skip\n\n\n@maybe_skip\n' + COVER_AC1 + "def test_x():\n    pass\n"
    row = _row(tmp_path, {"test_x.py": body}, extra={"plugins/acme/tests/helperlib.py": "def maybe_skip(f):\n    return f\n"})
    assert row["skip"] == "unreadable"
    plain = 'from helperlib import maybe_skip\n\n\n@maybe_skip\ndef test_x():\n    pass\n'
    assert _row(tmp_path / "p", {"test_x.py": plain}, extra={"plugins/acme/tests/helperlib.py": "def maybe_skip(f):\n    return f\n"})["skip"] is None


# --- dynamic doors
@pytest.mark.parametrize("call", [
    "exec(compile(open('plugins/acme/scripts/lib/core.py').read(), 'x', 'exec'))", "eval(src)", "exec(src)",
    "os.posix_spawn('plugins/acme/scripts/tools/acme.py', ['acme'], {})", "os.posix_spawnp('python', ['python', 'plugins/acme/scripts/tools/acme.py'], {})",
    "functools.partial(subprocess.run, [sys.executable, 'plugins/acme/scripts/tools/acme.py'])()",
    "functools.partial(subprocess.run, cmd)()"])
def test_the_new_dynamic_doors_shield_the_test(tmp_path, call):
    body = f"def test_x(tmp_path):\n    src, cmd = 'x', []\n    {call}\n"
    header = "import functools\nimport os\nimport subprocess\nimport sys\nimport pytest\n"
    assert _row(tmp_path, {"test_x.py": pytest_file(body, header)})["reason"] in ("dynamic reach", "reads plugin data")


def test_exec_of_a_literal_and_an_external_partial_are_not_doors(tmp_path):
    body = "def test_x():\n    exec('x = 1')\n    functools.partial(subprocess.run, ['git', 'status'])\n"
    assert _row(tmp_path, {"test_x.py": pytest_file(body, "import functools\nimport subprocess\nimport pytest\n")})["reason"] != "dynamic reach"


# --- the gap message
def test_the_gap_message_names_unreadable_skips_apart_from_static_ones():
    base = {"intent": "none", "frs": {}}
    both = gaps({**base, "acs": {"FR-1.1/AC01": {"tests": [], "skipped": ["a"], "unreadable": ["b", "c"]}}})
    assert both == ["FR-1.1/AC01 has no test that is not statically skipped (1 skipped for good and 2 with a marker the scan cannot read, which may skip them)"]
    only = gaps({**base, "acs": {"FR-1.1/AC01": {"tests": [], "skipped": [], "unreadable": ["b"]}}})
    assert "skipped for good" not in only[0] and "cannot read" in only[0]


def test_a_generic_file_name_alone_is_not_plugin_data_but_with_a_directory_it_is(tmp_path):
    extra = {"plugins/acme/pyproject.toml": "[project]\n"}
    assert not _is_data(_row(tmp_path, {"test_x.py": pytest_file("def test_x():\n    assert 'pyproject.toml'\n")}, extra=extra))
    assert _is_data(_row(tmp_path / "d", {"test_x.py": pytest_file("def test_x():\n    assert 'plugins/acme/pyproject.toml'\n")}, extra=extra))
