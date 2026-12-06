"""The binding analysis: one class per test, each rule on a synthetic plugin (campaign dfp-binding, G11)."""

from __future__ import annotations

import pytest

from shared.tests.conversion_binding_helpers import COVER_AC1, build, by_test, classes, analyse, pytest_file

pytestmark = pytest.mark.covers("FR-01.11/AC109")


def _run(tmp_path, tests, **kw):
    build(tmp_path, tests, **{k: v for k, v in kw.items() if k in ("extra", "spec", "intent")})
    return analyse(tmp_path, **{k: v for k, v in kw.items() if k not in ("extra", "spec", "intent")})


def test_every_test_has_exactly_one_class_and_the_counts_sum(tmp_path):
    data = _run(tmp_path, {"test_a.py": pytest_file(COVER_AC1 + "def test_a():\n    import core\n\ndef test_b():\n    import lonely\n\nclass TestK:\n    def test_c(self):\n        pass\n")})
    assert all(t["class"] in ("orphan", "bound", "gate_or_hook", "uncertain", "module_anchored", "candidate") for t in data["tests"])
    assert sum(data["counts"]["classes"].values()) == data["counts"]["tests"] == len(data["tests"]) == 3
    assert [t["id"].rsplit("/", 1)[1] for t in data["tests"]] == sorted(t["id"].rsplit("/", 1)[1] for t in data["tests"])


def test_markers_bind_at_ac_fr_other_fr_and_scenario_level(tmp_path):
    body = (COVER_AC1 + "def test_ac():\n    pass\n\n@pytest.mark.covers(\"FR-09.01\")\ndef test_fr():\n    pass\n\n"
            "@pytest.mark.covers(\"FR-77.01/AC01\")\ndef test_other():\n    pass\n\n@pytest.mark.scenario(\"SCN-01\")\ndef test_scn():\n    pass\n\n"
            "def test_none():\n    pass\n")
    c = classes(_run(tmp_path, {"test_m.py": pytest_file(body)}))
    assert [c[f"test_m.py::{n}"] for n in ("test_ac", "test_fr", "test_other", "test_scn")] == ["bound"] * 4
    assert c["test_m.py::test_none"] == "candidate"


def test_a_marker_on_a_class_and_on_the_module_is_inherited(tmp_path):
    cls = pytest_file("pytestmark = pytest.mark.covers(\"FR-09.01/AC02\")\n\ndef test_m():\n    pass\n")
    klass = pytest_file(COVER_AC1 + "class TestK:\n    def test_k(self):\n        pass\n\nclass TestPlain:\n    def test_p(self):\n        pass\n")
    c = classes(_run(tmp_path, {"test_mod.py": cls, "test_cls.py": klass}))
    assert c["test_mod.py::test_m"] == c["test_cls.py::TestK::test_k"] == "bound" and c["test_cls.py::TestPlain::test_p"] == "candidate"


def test_a_parametrised_function_is_one_unit_and_a_marked_case_binds_it(tmp_path):
    plain = "@pytest.mark.parametrize(\"x\", [1, 2, 3])\ndef test_plain(x):\n    pass\n\n"
    marked = ("@pytest.mark.parametrize(\"x\", [1, pytest.param(2, marks=pytest.mark.covers(\"FR-09.01/AC01\"))])\ndef test_marked(x):\n    pass\n")
    data = _run(tmp_path, {"test_p.py": pytest_file(plain + marked)})
    c = classes(data)
    assert c["test_p.py::test_plain"] == "candidate" and c["test_p.py::test_marked"] == "bound" and data["counts"]["parametrised"] == 2 and data["counts"]["tests"] == 2


@pytest.mark.parametrize("deco,skip", [
    ('@pytest.mark.skip(reason="x")\n', "static"), ("@pytest.mark.skipif(True, reason=\"x\")\n", "static"), ("@pytest.mark.skipif(1 == 1, reason=\"x\")\n", "static"),
    ("@pytest.mark.skipif(False, reason=\"x\")\n", None), ("@pytest.mark.skipif(sys.platform == \"win32\", reason=\"x\")\n", "conditional"),
    ("@pytest.mark.parametrize(\"x\", [pytest.param(1, marks=pytest.mark.skip)])\n", "static")])
def test_skips_are_static_or_conditional(tmp_path, deco, skip):
    data = _run(tmp_path, {"test_s.py": pytest_file(COVER_AC1 + deco + "def test_s(x=1):\n    pass\n", "import sys\nimport pytest\n")})
    row = by_test(data)["test_s.py::test_s"]
    assert row["class"] == "bound" and row["skip"] == skip
    assert data["counts"]["covered_but_skipped"] == (skip == "static") and data["counts"]["bound_conditional"] == (skip == "conditional")


@pytest.mark.parametrize("body,skip", [
    (COVER_AC1 + "@pytest.mark.skip\nclass TestK:\n    def test_k(self):\n        pass\n", "static"),
    ("pytestmark = pytest.mark.skip\n" + COVER_AC1 + "def test_k():\n    pass\n", "static"),
    ("pytestmark = [pytest.mark.skipif(sys.platform == \"x\", reason=\"r\")]\n" + COVER_AC1 + "def test_k():\n    pass\n", "conditional")])
def test_a_class_or_module_skip_is_inherited_by_the_test(tmp_path, body, skip):
    data = _run(tmp_path, {"test_k.py": pytest_file(body, "import sys\nimport pytest\n")})
    rows = [r for r in data["tests"] if r["id"].endswith("test_k")]
    assert len(rows) == 1 and rows[0]["skip"] == skip


def test_a_cover_on_a_skipped_parameter_case_does_not_cover_while_an_unmarked_case_runs(tmp_path):
    body = ("@pytest.mark.parametrize(\"x\", [pytest.param(1, marks=[pytest.mark.covers(\"FR-09.01/AC01\"), pytest.mark.skip]), 2])\n"
            "def test_p(x):\n    pass\n")
    data = _run(tmp_path, {"test_p.py": pytest_file(body)})
    row = by_test(data)["test_p.py::test_p"]
    assert row["class"] == "bound" and row["covers"] == [] and row["dead_covers"] == ["FR-09.01/AC01"]
    assert "FR-09.01/AC01" in data["chain"]["acs"] and data["chain"]["acs"]["FR-09.01/AC01"]["tests"] == []


@pytest.mark.parametrize("deco", ['@pytest.mark.covers(NAME)\n', '@pytest.mark.covers()\n', '@pytest.mark.scenario(NAME)\n', '@pytest.mark.covers_none("tooling")\n'])
def test_any_marker_binds_a_test_whatever_its_arguments(tmp_path, deco):
    data = _run(tmp_path, {"test_m.py": pytest_file(deco + "def test_m():\n    pass\n", "import pytest\nNAME = 'x'\n")})
    assert classes(data)["test_m.py::test_m"] == "bound"


def test_parameter_cases_the_scan_cannot_read_are_doubt(tmp_path):
    body = "CASES = [1, 2]\n\n@pytest.mark.parametrize(\"x\", CASES)\ndef test_c(x):\n    pass\n"
    assert classes(_run(tmp_path, {"test_c.py": pytest_file(body)}))["test_c.py::test_c"] == "uncertain"


@pytest.mark.parametrize("call", ['subprocess.run(["bash", "plugins/acme/scripts/tools/acme.py"])', 'subprocess.run(["node", "x.js", "acme.py"])',
                                  'run(["python", "acme.py"])'])
def test_a_plugin_script_named_by_any_literal_argument_or_a_bare_imported_call_is_dynamic_reach(tmp_path, call):
    header = "import subprocess\nfrom subprocess import run\nimport pytest\n"
    assert classes(_run(tmp_path, {"test_d.py": pytest_file(f"def test_d():\n    {call}\n", header)}))["test_d.py::test_d"] == "uncertain"


@pytest.mark.parametrize("header,call", [
    ("import subprocess as sp\n", 'sp.run(["python", "acme.py"])'),
    ("import subprocess\n", 'subprocess.run(["uv", "run", "python", "plugins/acme/scripts/tools/acme.py"])'),
    ("import subprocess\nimport sys\n", 'subprocess.run([sys.executable, "-W", "error", "acme.py"])'),
    ("import importlib.util as iu\n", 'iu.spec_from_file_location("m", "plugins/acme/scripts/tools/acme.py")')])
def test_aliased_modules_and_interpreter_options_do_not_hide_dynamic_reach(tmp_path, header, call):
    assert classes(_run(tmp_path, {"test_a.py": pytest_file(f"def test_a():\n    {call}\n", header + "import pytest\n")}))["test_a.py::test_a"] == "uncertain"


def test_a_string_skipif_condition_is_conditional_and_a_bom_file_still_parses(tmp_path):
    body = COVER_AC1 + "@pytest.mark.skipif(\"sys.platform == 'win32'\", reason=\"x\")\ndef test_s():\n    pass\n"
    data = _run(tmp_path, {"test_s.py": pytest_file(body), "test_bom.py": "﻿" + pytest_file("def test_b():\n    pass\n")})
    assert by_test(data)["test_s.py::test_s"]["skip"] == "conditional" and by_test(data)["test_bom.py::test_b"]["class"] != "uncertain"


def test_a_subprocess_inside_a_helper_class_and_a_non_literal_argument_of_an_unknown_program_are_dynamic_reach(tmp_path):
    cls = ("import subprocess\nimport sys\nimport pytest\n\nclass _Cli:\n    def go(self):\n        subprocess.run([sys.executable, \"plugins/acme/scripts/tools/acme.py\"])\n\n"
           "def test_h():\n    _Cli().go()\n")
    hook = "import subprocess\nimport pytest\n\ndef test_k(tmp_path):\n    subprocess.run([\"bash\", \"hooks/check.sh\"])\n"
    data = _run(tmp_path, {"test_c.py": cls, "test_k.py": hook, "test_none.py": pytest_file("def test_n():\n    pass\n")},
                extra={"plugins/acme/hooks/check.sh": "echo ok\n"})
    c = classes(data)
    assert c["test_c.py::test_h"] == c["test_k.py::test_k"] == "uncertain" and c["test_none.py::test_n"] != "uncertain"


def test_a_dotted_module_run_with_dash_m_an_init_that_starts_the_cli_and_a_nested_argument_list_are_dynamic_reach(tmp_path):
    mod = "import subprocess\nimport sys\nimport pytest\n\ndef test_m():\n    subprocess.run([sys.executable, \"-m\", \"lib.core\"])\n"
    init = ("import subprocess\nimport sys\nimport pytest\n\nclass Runner:\n    def __init__(self):\n        subprocess.run([sys.executable, \"plugins/acme/scripts/tools/acme.py\"])\n\n"
            "def test_i():\n    Runner()\n")
    nested = "import subprocess\nimport pytest\nARGS = [[\"x\"]]\n\ndef test_n():\n    subprocess.run([ARGS, \"y\"])\n"
    c = classes(_run(tmp_path, {"test_m.py": mod, "test_i.py": init, "test_n.py": nested}))
    assert c["test_m.py::test_m"] == c["test_i.py::test_i"] == c["test_n.py::test_n"] == "uncertain"


@pytest.mark.parametrize("skip", ["pytest.skip(\"off\", allow_module_level=True)\n", None])
def test_an_unconditional_pytest_skip_statement_is_a_static_skip(tmp_path, skip):
    body = "import pytest\n" + (skip or "") + COVER_AC1 + "def test_x():\n" + ("    pass\n" if skip else "    pytest.skip('no')\n")
    assert by_test(_run(tmp_path, {"test_x.py": body}))["test_x.py::test_x"]["skip"] == "static"


def test_when_a_bound_file_cannot_be_read_a_would_be_candidate_is_uncertain_not_a_candidate(tmp_path):
    data = _run(tmp_path, {"test_a.py": pytest_file("def test_a():\n    pass\n"), "test_broken.py": "def test_b(:\n"})
    assert classes(data)["test_a.py::test_a"] == "uncertain"


def test_importorskip_makes_a_test_conditional(tmp_path):
    body = COVER_AC1 + "def test_i():\n    pytest.importorskip(\"yaml\")\n"
    assert by_test(_run(tmp_path, {"test_i.py": pytest_file(body)}))["test_i.py::test_i"]["skip"] == "conditional"


def test_a_test_that_imports_or_names_a_gate_or_hook_script_is_a_guard(tmp_path):
    imp = pytest_file("def test_g():\n    import promised\n")
    named = pytest_file("def test_n():\n    assert \"scripts/promised.py\" in \"x\"\n")
    other = pytest_file("def test_o():\n    import core\n")
    c = classes(_run(tmp_path, {"test_imp.py": imp, "test_named.py": named, "test_other.py": other}))
    assert c["test_imp.py::test_g"] == c["test_named.py::test_n"] == "gate_or_hook" and c["test_other.py::test_o"] != "gate_or_hook"


@pytest.mark.parametrize("call,uncertain", [
    ('subprocess.run(["git", "status"])', False), ('subprocess.run(["git", "-C", str(tmp_path), "log"])', False),
    ('subprocess.run([sys.executable, "plugins/acme/scripts/tools/acme.py"])', True), ('subprocess.run(["python", "acme.py"])', True),
    ('subprocess.run([sys.executable, "-m", "pytest"])', False), ('subprocess.run([sys.executable, "-m", "acme"])', True),
    ('subprocess.run(cmd)', True), ('subprocess.run([sys.executable, script])', True), ('os.system("git status")', False),
    ('runpy.run_path("plugins/acme/scripts/tools/acme.py")', True), ('importlib.import_module(name)', True),
    ('importlib.import_module("json")', False)])
def test_dynamic_reach_is_a_plugin_script_or_an_unreadable_program_not_an_external_tool(tmp_path, call, uncertain):
    body = f"def test_d(tmp_path):\n    cmd, script, name = [], 'x', 'y'\n    {call}\n"
    header = "import importlib\nimport os\nimport runpy\nimport subprocess\nimport sys\nimport pytest\n"
    assert (classes(_run(tmp_path, {"test_d.py": pytest_file(body, header)}))["test_d.py::test_d"] == "uncertain") == uncertain


def test_dynamic_reach_inside_a_helper_the_test_calls_counts(tmp_path):
    helper = "import subprocess\nimport sys\n\n\ndef run_cli():\n    subprocess.run([sys.executable, 'plugins/acme/scripts/tools/acme.py'])\n"
    body = pytest_file("from helper_mod import run_cli\n\ndef test_uses_helper():\n    run_cli()\n\ndef test_plain():\n    pass\n")
    rows = by_test(_run(tmp_path, {"test_h.py": body, "helper_mod.py": helper}))
    assert rows["test_h.py::test_uses_helper"]["reason"] == "dynamic reach"
    assert rows["test_h.py::test_plain"]["reason"] != "dynamic reach"   # (the helper's literal names a plugin file: the file as a whole reads plugin data)


def test_module_anchoring_follows_imports_transitively_from_a_bound_test(tmp_path):
    bound = pytest_file(COVER_AC1 + "def test_bound():\n    import helper\n")             # helper imports core
    c = classes(_run(tmp_path, {"test_b.py": bound, "test_core.py": pytest_file("def test_reach_core():\n    import core\n"),
                                "test_lonely.py": pytest_file("def test_reach_lonely():\n    import lonely\n"), "test_nothing.py": pytest_file("def test_nothing():\n    pass\n")}))
    assert c["test_core.py::test_reach_core"] == "module_anchored"
    assert c["test_lonely.py::test_reach_lonely"] == c["test_nothing.py::test_nothing"] == "candidate"   # reach is per file: a file that imports an anchored module anchors all its tests


def test_a_statically_skipped_bound_test_anchors_nothing(tmp_path):
    bound = pytest_file(COVER_AC1 + "@pytest.mark.skip\ndef test_bound():\n    import core\n")
    reach = pytest_file("def test_reach_core():\n    import core\n")
    assert classes(_run(tmp_path, {"test_b.py": bound, "test_r.py": reach}))["test_r.py::test_reach_core"] == "candidate"


def test_a_dynamic_bound_test_reaches_every_module_and_the_report_counts_what_only_that_shields(tmp_path):
    bound = pytest_file(COVER_AC1 + "def test_bound():\n    runpy.run_path('plugins/acme/scripts/tools/acme.py')\n", "import runpy\nimport pytest\n")
    data = _run(tmp_path, {"test_b.py": bound, "test_l.py": pytest_file("def test_lonely():\n    import lonely\n"), "test_n.py": pytest_file("def test_nothing():\n    pass\n")})
    c = classes(data)
    assert c["test_l.py::test_lonely"] == "module_anchored" and c["test_n.py::test_nothing"] == "candidate"
    assert by_test(data)["test_l.py::test_lonely"]["reason"] == "only by dynamic reach" and data["counts"]["shielded_by_dynamic_reach"] == 1


def test_a_test_whose_module_is_gone_is_an_orphan_but_an_optional_import_is_not(tmp_path):
    gone = pytest_file("from lib.vanished import thing\n\ndef test_gone():\n    pass\n")
    optional = pytest_file("def test_opt():\n    try:\n        from lib.vanished import thing\n    except ImportError:\n        pass\n")
    external = pytest_file("import yaml\n\ndef test_ext():\n    pass\n")
    c = classes(_run(tmp_path, {"test_g.py": gone, "test_o.py": optional, "test_e.py": external}))
    assert c["test_g.py::test_gone"] == "orphan" and c["test_o.py::test_opt"] != "orphan" and c["test_e.py::test_ext"] == "candidate"


def test_a_marked_test_is_never_an_automatic_orphan_but_the_operators_list_names_tests(tmp_path):
    gone = pytest_file("from lib.vanished import thing\n\n" + COVER_AC1 + "def test_gone():\n    pass\n")
    listed = pytest_file("def test_listed():\n    pass\n")
    data = _run(tmp_path, {"test_g.py": gone, "test_l.py": listed}, orphans=["plugins/acme/tests/test_l.py::test_listed"])
    assert classes(data) == {"test_g.py::test_gone": "bound", "test_l.py::test_listed": "orphan"}


def test_an_unparsable_source_is_uncertain(tmp_path):
    data = _run(tmp_path, {"test_bad.py": "def test_x(:\n"})
    assert [t["class"] for t in data["tests"]] == ["uncertain"] and data["tests"][0]["reason"] == "unparsable"


def test_a_path_insertion_that_cannot_be_read_shields_tests_with_unplaced_imports(tmp_path):
    conf = "import os\nimport sys\n\nsys.path.insert(0, os.environ['ACME_LIB'])\n"
    body = pytest_file("import acme_vendor\n\ndef test_v():\n    pass\n")
    clean = pytest_file("import yaml\n\ndef test_w():\n    pass\n")
    c = classes(_run(tmp_path, {"test_v.py": body, "conftest.py": conf}))
    assert c["test_v.py::test_v"] == "uncertain"
    assert classes(_run(tmp_path / "x", {"test_w.py": clean}))["test_w.py::test_w"] == "candidate"


def test_past_the_time_bound_the_rest_is_uncertain_never_eligible(tmp_path):
    data = _run(tmp_path, {"test_t.py": pytest_file("def test_t():\n    pass\n")}, time_bound=-1.0)
    assert data["timed_out"] and [t["class"] for t in data["tests"]] == ["uncertain"] and data["tests"][0]["reason"] == "time bound"


def test_the_output_is_deterministic(tmp_path):
    tests = {"test_b.py": pytest_file(COVER_AC1 + "def test_b():\n    import core\n"), "test_a.py": pytest_file("def test_a():\n    import core\n")}
    first = _run(tmp_path, tests)
    assert first == analyse(tmp_path)
