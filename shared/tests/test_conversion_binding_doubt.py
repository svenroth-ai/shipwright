"""The binding analysis shields on doubt: what an orphan, an import, a data file, sys.path order, dynamic reach and an unreadable marker do
(campaign dfp-binding, G11, review round 3)."""

from __future__ import annotations

import pytest

from lib.conversion_binding_modules import Index
from lib.conversion_repo_view import open_view
from shared.tests.conversion_binding_helpers import COVER_AC1, T, analyse, build, by_test, pytest_file

pytestmark = pytest.mark.covers("FR-01.11/AC109")
NO_CONFTEST = {f"{T}/conftest.py": None}


def _run(tmp_path, tests, extra=None, **kw):
    build(tmp_path, tests, extra=extra)
    return analyse(tmp_path, **kw)


def _only(data) -> dict:
    assert len(data["tests"]) == 1, data["tests"]
    return data["tests"][0]


# --- an orphan never beats the doubt shield
GONE = "from lib.vanished import thing\n\ndef test_gone():\n    pass\n"


def test_a_missing_module_is_an_orphan_only_when_it_is_certain(tmp_path):
    assert _only(_run(tmp_path, {"test_g.py": pytest_file(GONE)}))["class"] == "orphan"


def test_a_helper_that_changes_sys_path_makes_a_missing_module_uncertain(tmp_path):
    helper = "import sys\n\nsys.path.insert(0, 'vendored')\n"
    row = _only(_run(tmp_path, {"test_g.py": pytest_file("import pathhelper\n" + GONE), "pathhelper.py": helper}))
    assert row["class"] == "uncertain" and row["reason"] == "a missing module is not certain"


def test_an_unreadable_sys_path_insertion_makes_a_missing_module_uncertain(tmp_path):
    conf = "import os\nimport sys\n\nsys.path.insert(0, os.environ['ACME_LIB'])\n"
    row = by_test(_run(tmp_path, {"test_g.py": pytest_file(GONE), "conftest.py": conf}))["test_g.py::test_gone"]
    assert row["class"] == "uncertain"


def test_a_namespace_directory_makes_a_missing_module_uncertain(tmp_path):
    body = pytest_file("from ns.vanished import thing\n\ndef test_ns():\n    pass\n")
    row = _only(_run(tmp_path, {"test_ns.py": body}, extra={"plugins/acme/scripts/ns/mod.py": "x = 1\n"}))   # ns has no __init__.py
    assert row["class"] == "uncertain"
    assert _only(_run(tmp_path / "pkg", {"test_ns.py": body}, extra={"plugins/acme/scripts/ns/mod.py": "x = 1\n", "plugins/acme/scripts/ns/__init__.py": ""}))["class"] == "orphan"


def test_a_relative_import_into_a_namespace_directory_is_uncertain_and_into_a_package_an_orphan(tmp_path):
    body = pytest_file("from .gone import thing\n\ndef test_rel():\n    pass\n")
    assert by_test(_run(tmp_path, {"sub/test_rel.py": body}))["sub/test_rel.py::test_rel"]["class"] == "uncertain"
    assert by_test(_run(tmp_path / "pkg", {"sub/test_rel.py": body, "sub/__init__.py": ""}))["sub/test_rel.py::test_rel"]["class"] == "orphan"


def test_a_marked_test_in_a_gone_module_is_bound_never_an_automatic_orphan(tmp_path):
    assert _only(_run(tmp_path, {"test_g.py": pytest_file("from lib.vanished import thing\n\n" + COVER_AC1 + "def test_gone():\n    pass\n")}))["class"] == "bound"


# --- a name that resolves nowhere is not read as an outside library when the plugin has such a name
def test_an_import_that_resolves_nowhere_but_is_a_name_of_the_plugin_is_uncertain(tmp_path):
    body = pytest_file("import core\n\ndef test_c():\n    pass\n")   # no conftest puts scripts/lib on sys.path: nothing places ``core``
    row = _only(_run(tmp_path, {"test_c.py": body}, extra=NO_CONFTEST))
    assert row["class"] == "uncertain" and row["reason"] == "an import cannot be placed"
    assert _only(_run(tmp_path / "x", {"test_y.py": pytest_file("import yaml\n\ndef test_y():\n    pass\n")}, extra=NO_CONFTEST))["class"] == "candidate"


# --- tests that read the plugin's data and prose files
@pytest.mark.parametrize("literal", ['"hooks.json"', '"SKILL.md"', '"plugins/acme/hooks/hooks.json"'])
def test_a_test_that_names_a_plugin_data_file_reads_plugin_data(tmp_path, literal):
    body = pytest_file(f"from pathlib import Path\n\ndef test_data():\n    assert Path({literal}).name\n")
    row = _only(_run(tmp_path, {"test_d.py": body}))
    assert row["class"] == "uncertain" and row["reason"] == "reads plugin data"


# --- sys.path order: the last insert(0) wins, nearer files before outer ones, appends last
def test_the_files_own_insert_beats_the_conftest_and_the_nearer_one_beats_the_outer_one(tmp_path):
    own = ("import sys\nfrom pathlib import Path\n\nsys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'alt'))\n"
           "from lib import dup\n\ndef test_dup():\n    assert dup\n")
    extra = {"plugins/acme/alt/lib/__init__.py": "", "plugins/acme/alt/lib/dup.py": "x = 'alt'\n", "plugins/acme/scripts/lib/dup.py": "x = 'scripts'\n"}
    build(tmp_path, {"test_dup.py": own}, extra=extra)
    idx = Index(open_view(tmp_path), "plugins/acme", [T])
    roots, _ = idx.roots_for(f"{T}/test_dup.py")
    assert roots[0] == "plugins/acme/alt" and roots.index(T) < roots.index("plugins/acme/scripts")   # the file's insert, then its folder, then the conftest's
    assert roots.index("plugins/acme/scripts") < roots.index("plugins/acme/scripts/lib")   # the conftest inserted scripts/lib first and scripts last: scripts wins
    reached = idx.reach(f"{T}/test_dup.py")["plugin"]
    assert "plugins/acme/alt/lib/dup.py" in reached and "plugins/acme/scripts/lib/dup.py" not in reached   # the lib name collision goes to the nearer insert


def test_an_append_has_the_lowest_priority(tmp_path):
    body = ("import sys\nfrom pathlib import Path\n\nHERE = Path(__file__).resolve().parents[1]\nsys.path.append(str(HERE / 'late'))\n"
            "sys.path.insert(0, str(HERE / 'alt'))\n\ndef test_a():\n    pass\n")
    build(tmp_path, {"test_a.py": pytest_file(body)})
    roots, unresolved = Index(open_view(tmp_path), "plugins/acme", [T]).roots_for(f"{T}/test_a.py")
    assert roots[0] == "plugins/acme/alt" and roots[-1] == "plugins/acme/late" and not unresolved


# --- dynamic reach through the rarer doors
PROMISED = '"plugins/acme/scripts/tools/acme.py"'
CALLS = [
    ("import subprocess\n", f"subprocess.getoutput('python {PROMISED[1:-1]}')"),
    ("import subprocess\n", f"subprocess.getstatusoutput('python {PROMISED[1:-1]}')"),
    ("import os\nimport sys\n", f"os.execv(sys.executable, [sys.executable, {PROMISED}])"),
    ("import os\nimport sys\n", f"os.execl(sys.executable, 'python', {PROMISED})"),
    ("import os\nimport sys\n", f"os.spawnl(os.P_WAIT, sys.executable, 'python', {PROMISED})"),
    ("import os\nimport sys\n", f"os.spawnve(os.P_WAIT, sys.executable, ['python', {PROMISED}], {{}})"),
    ("import pty\nimport sys\n", f"pty.spawn([sys.executable, {PROMISED}])"),
    ("from subprocess import run as go\nimport sys\n", f"go([sys.executable, {PROMISED}])"),
    ("import subprocess\nimport sys\nrunner = subprocess.run\n", f"runner([sys.executable, {PROMISED}])"),
]


@pytest.mark.parametrize("header,call", CALLS)
def test_the_widened_dynamic_calls_and_their_aliases_shield_the_test(tmp_path, header, call):
    row = _only(_run(tmp_path, {"test_dyn.py": pytest_file(f"def test_dyn():\n    {call}\n", header + "import pytest\n")}))
    assert row["class"] == "uncertain" and row["reason"] == "dynamic reach"


def test_an_external_tool_through_the_same_doors_is_not_dynamic_reach(tmp_path):
    body = pytest_file("import subprocess\n\ndef test_git():\n    subprocess.getoutput('git status')\n")
    assert _only(_run(tmp_path, {"test_git.py": body}))["class"] == "candidate"


def test_a_fixture_with_a_name_carries_its_dynamic_reach_under_that_name(tmp_path):
    body = pytest_file("import subprocess\n\n@pytest.fixture(name='env')\ndef _env_fixture():\n"
                       f"    subprocess.run(['python', {PROMISED}])\n\ndef test_uses(env):\n    pass\n")
    assert by_test(_run(tmp_path, {"test_f.py": body}))["test_f.py::test_uses"]["reason"] == "dynamic reach"


def test_a_helper_module_outside_the_test_roots_that_a_test_imports_is_scanned(tmp_path):
    probe = f"import subprocess\n\n\ndef drive():\n    subprocess.run(['python', {PROMISED}])\n"
    body = pytest_file("import sys\nfrom pathlib import Path\n\nsys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'shared' / 'testkit'))\n"
                       "import probe\n\ndef test_p():\n    probe.drive()\n")
    row = _only(_run(tmp_path, {"test_p.py": body}, extra={"shared/testkit/probe.py": probe}))
    assert row["class"] == "uncertain" and row["reason"] == "dynamic reach"


# --- markers the scan cannot read are doubt
UNREADABLE = [
    "m = pytest.mark\n\n@m.skip\ndef test_u():\n    pass\n",
    "from pytest import mark as m\n\n@m.skip\ndef test_u():\n    pass\n",
    "skip_me = pytest.mark.skip\nskip_me = pytest.mark.slow\n\n@skip_me\ndef test_u():\n    pass\n",
    "ALL = [pytest.mark.slow]\npytestmark = ALL\n\ndef test_u():\n    pass\n",
    "from elsewhere import SOMETHING\n\npytestmark = [SOMETHING]\n\ndef test_u():\n    pass\n",
    "from elsewhere import Base\n\nclass TestU(Base):\n    def test_u(self):\n        pass\n",
    "@pytest.mark.parametrize('x', [pytest.param(1, marks=NAMED)])\ndef test_u(x):\n    pass\n",
]


@pytest.mark.parametrize("body", UNREADABLE)
def test_an_unreadable_marker_makes_the_test_uncertain(tmp_path, body):
    row = _only(_run(tmp_path, {"test_u.py": pytest_file(body)}))
    assert row["class"] == "uncertain" and row["reason"] == "marker not readable"


def test_a_base_class_defined_in_the_file_is_followed_and_its_marks_are_inherited(tmp_path):
    body = "@pytest.mark.skip\nclass Base:\n    pass\n\nclass TestK(Base):\n    def test_k(self):\n        pass\n"
    row = _only(_run(tmp_path, {"test_k.py": pytest_file(COVER_AC1 + body)}))
    assert row["class"] == "bound" and row["skip"] == "static"


def test_an_unreadable_skip_does_not_count_as_covering(tmp_path):
    body = "skip_me = pytest.mark.skip\nskip_me = pytest.mark.skip\n\n" + COVER_AC1 + "@skip_me\ndef test_a():\n    pass\n"
    data = _run(tmp_path, {"test_a.py": pytest_file(body)})
    row = _only(data)
    assert row["class"] == "bound" and row["skip"] == "unreadable"
    ac = data["chain"]["acs"]["FR-09.01/AC01"]
    assert ac["tests"] == [] and ac["unreadable"] == [row["id"]] and any("FR-09.01/AC01 has no test" in b for b in data["blocking"])


def test_a_skip_imported_from_pytest_is_the_static_skip_it_is(tmp_path):
    body = "from pytest import skip\n\n" + COVER_AC1 + "def test_a():\n    skip('later')\n"
    assert _only(_run(tmp_path, {"test_a.py": pytest_file(body)}))["skip"] == "static"
