"""U6d: one row per package and version, a CycloneDX file, and a short summary.

Covers FR-01.10/AC22: a package used twice at the same version (runtime and dev,
or in several workspaces) appears once; the inventory is written as a
machine-readable CycloneDX file beside a markdown summary of at most 10 lines
below its header, with every unresolved license as an action item.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.lib.collectors import NOT_INSTALLED, UNKNOWN_LICENSE, DependencyInfo
from scripts.lib.collectors._dep_merge import merge_dependencies
from scripts.lib.collectors.sbom import collect_dependencies
from scripts.lib.data_collector import ComplianceData
from scripts.lib.sbom_cyclonedx import build_bom, render_bom
from scripts.lib.sbom_generator import generate, generate_file
from scripts.lib.sbom_render import BODY_MAX_LINES, summary_body

pytestmark = pytest.mark.covers("FR-01.10/AC22")


def _dep(name, version="1.0.0", dep_type="runtime", license_="MIT", eco="pypi", declared=False):
    return DependencyInfo(name, version, dep_type, license_, eco, declared)


def _data(deps, **kw) -> ComplianceData:
    d = ComplianceData(project_root=Path("."))
    d.dependencies = list(deps)
    d.timestamp = kw.get("timestamp", "2026-12-05T10:00:00Z")
    d.dependencies_deduped = kw.get("deduped", 0)
    return d


# --------------------------------------------------------------------------- #
# merge: one row per ecosystem + canonical name + version
# --------------------------------------------------------------------------- #
class TestMerge:
    def test_runtime_and_dev_at_the_same_version_is_one_runtime_row(self):
        rows, merged = merge_dependencies([_dep("pytest", dep_type="dev"), _dep("pytest", dep_type="runtime")])
        assert [(r.name, r.version, r.dep_type) for r in rows] == [("pytest", "1.0.0", "runtime")]
        assert merged == 1

    def test_dev_only_stays_dev(self):
        rows, _ = merge_dependencies([_dep("pytest", dep_type="dev"), _dep("pytest", dep_type="dev")])
        assert [r.dep_type for r in rows] == ["dev"]

    def test_names_are_compared_canonically(self):
        rows, merged = merge_dependencies([_dep("PyYAML"), _dep("pyyaml"), _dep("google_genai"), _dep("google-genai")])
        assert len(rows) == 2 and merged == 2

    def test_npm_names_are_not_normalised_like_python_names(self):
        rows, _ = merge_dependencies([_dep("lodash.merge", eco="npm"), _dep("lodash-merge", eco="npm")])
        assert len(rows) == 2

    def test_different_versions_stay_two_rows(self):
        rows, merged = merge_dependencies([_dep("pytest", "9.0.3"), _dep("pytest", "9.1.1")])
        assert len(rows) == 2 and merged == 0

    def test_same_name_in_two_ecosystems_stays_two_rows(self):
        rows, _ = merge_dependencies([_dep("x", eco="npm"), _dep("x", eco="pypi")])
        assert len(rows) == 2

    def test_a_known_license_survives_a_record_without_one(self):
        rows, _ = merge_dependencies([_dep("a", license_=NOT_INSTALLED, dep_type="runtime"),
                                      _dep("a", license_="MIT", dep_type="dev")])
        assert rows[0].license == "MIT" and rows[0].dep_type == "runtime"

    def test_unknown_outranks_not_installed(self):
        rows, _ = merge_dependencies([_dep("a", license_=NOT_INSTALLED), _dep("a", license_=UNKNOWN_LICENSE)])
        assert rows[0].license == UNKNOWN_LICENSE

    def test_two_different_resolved_licenses_keep_the_alphabetically_first(self):
        rows, _ = merge_dependencies([_dep("a", license_="MIT"), _dep("a", license_="Apache-2.0")])
        assert rows[0].license == "Apache-2.0"

    def test_result_is_independent_of_input_order(self):
        a = [_dep("a", dep_type="dev", license_="MIT"), _dep("a", license_=UNKNOWN_LICENSE), _dep("b")]
        assert merge_dependencies(a)[0] == merge_dependencies(list(reversed(a)))[0]


def _pyproject(d: Path, runtime=(), dev=()) -> None:
    d.mkdir(parents=True, exist_ok=True)
    lines = ['[project]', 'name = "x"', "dependencies = ["] + [f'  "{r}",' for r in runtime] + ["]"]
    if dev:
        lines += ["[project.optional-dependencies]", "dev = ["] + [f'  "{v}",' for v in dev] + ["]"]
    (d / "pyproject.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")


class TestCollector:
    def test_a_package_declared_runtime_and_dev_is_listed_once(self, tmp_path: Path):
        _pyproject(tmp_path, runtime=["requests>=2.31.0"], dev=["requests>=2.31.0"])
        rows = [d for d in collect_dependencies(tmp_path) if d.name == "requests"]
        assert len(rows) == 1 and rows[0].dep_type == "runtime" and rows[0].ecosystem == "pypi"

    def test_two_workspaces_at_the_same_version_are_listed_once(self, tmp_path: Path):
        _pyproject(tmp_path, runtime=["requests>=2.31.0"])
        _pyproject(tmp_path / "plugins" / "p", dev=["requests>=2.31.0"])
        rows = [d for d in collect_dependencies(tmp_path) if d.name == "requests"]
        assert len(rows) == 1 and rows[0].dep_type == "runtime"

    def test_npm_package_in_two_workspaces_is_listed_once(self, tmp_path: Path):
        for sub in ("", "client"):
            d = tmp_path / sub
            d.mkdir(parents=True, exist_ok=True)
            (d / "package.json").write_text(json.dumps({"devDependencies": {"typescript": "^5.6.0"}}), encoding="utf-8")
        rows = [d for d in collect_dependencies(tmp_path) if d.name == "typescript"]
        assert len(rows) == 1 and rows[0].ecosystem == "npm"

    def test_an_npm_package_runtime_in_one_workspace_and_dev_in_another_is_one_runtime_row(self, tmp_path: Path):
        for sub, section in (("", "devDependencies"), ("client", "dependencies")):
            d = tmp_path / sub
            d.mkdir(parents=True, exist_ok=True)
            (d / "package.json").write_text(json.dumps({section: {"typescript": "^5.6.0"}}), encoding="utf-8")
        rows = [d for d in collect_dependencies(tmp_path) if d.name == "typescript"]
        assert len(rows) == 1 and rows[0].dep_type == "runtime"

    def test_one_installed_reading_makes_a_merged_version_an_installed_one(self):
        rows, _ = merge_dependencies([_dep("a", declared=True), _dep("a", declared=False)])
        assert rows[0].declared is False

    def test_same_range_but_different_installed_versions_stay_two_rows(self, tmp_path: Path):
        for sub, installed in (("", "1.2.0"), ("client", "1.5.0")):
            d = tmp_path / sub
            d.mkdir(parents=True, exist_ok=True)
            (d / "package.json").write_text(json.dumps({"dependencies": {"left-pad": "^1.0.0"}}), encoding="utf-8")
            (d / "package-lock.json").write_text(json.dumps(
                {"packages": {"node_modules/left-pad": {"version": installed, "license": "MIT"}}}), encoding="utf-8")
        rows = sorted(d.version for d in collect_dependencies(tmp_path) if d.name == "left-pad")
        assert rows == ["1.2.0", "1.5.0"]

    def test_a_pyproject_floor_without_a_lock_entry_is_flagged_declared(self, tmp_path: Path):
        _pyproject(tmp_path, runtime=["requests>=2.31.0"])
        row = next(d for d in collect_dependencies(tmp_path) if d.name == "requests")
        assert row.declared is True

    def test_two_npm_ranges_that_install_the_same_version_are_one_row(self, tmp_path: Path):
        for sub, rng in (("", "^5.6.0"), ("client", "^5.7.0")):
            d = tmp_path / sub
            (d / "node_modules" / "typescript").mkdir(parents=True, exist_ok=True)
            (d / "node_modules" / "typescript" / "package.json").write_text(
                json.dumps({"version": "5.7.2", "license": "Apache-2.0"}), encoding="utf-8")
            (d / "package.json").write_text(json.dumps({"devDependencies": {"typescript": rng}}), encoding="utf-8")
        rows = [d for d in collect_dependencies(tmp_path) if d.name == "typescript"]
        assert [(r.version, r.license) for r in rows] == [("5.7.2", "Apache-2.0")]

    def test_the_declared_range_is_kept_when_nothing_is_installed(self, tmp_path: Path):
        (tmp_path / "package.json").write_text(json.dumps({"dependencies": {"left-pad": "^1.3.0"}}), encoding="utf-8")
        assert [d.version for d in collect_dependencies(tmp_path)] == ["^1.3.0"]

    def test_no_package_appears_twice_at_the_same_version(self, tmp_path: Path):
        _pyproject(tmp_path, runtime=["a>=1.0", "b>=1.0"], dev=["a>=1.0", "c>=1.0"])
        _pyproject(tmp_path / "w", runtime=["c>=1.0"], dev=["b>=1.0"])
        keys = [(d.ecosystem, d.name.lower(), d.version) for d in collect_dependencies(tmp_path)]
        assert len(keys) == len(set(keys)) == 3


# --------------------------------------------------------------------------- #
# CycloneDX
# --------------------------------------------------------------------------- #
class TestCycloneDx:
    def _bom(self, deps=None):
        deps = deps if deps is not None else [
            _dep("requests", "2.33.0", license_="Apache-2.0"),
            _dep("pytest", "9.0.3", "dev", "MIT"),
            _dep("defusedxml", "0.7.1", license_="PSFL"),
            _dep("ghost", "1.0", license_=NOT_INSTALLED),
            _dep("nolic", "2.0", license_=UNKNOWN_LICENSE),
            _dep("@playwright/test", "^1.59.1", "dev", "Apache-2.0", "npm", declared=True),
        ]
        return build_bom(_data(deps))

    def test_required_structure(self):
        bom = self._bom()
        assert bom["bomFormat"] == "CycloneDX" and bom["specVersion"] == "1.5" and bom["version"] == 1
        assert bom["serialNumber"].startswith("urn:uuid:")
        assert bom["metadata"]["timestamp"] == "2026-12-05T10:00:00Z"
        for c in bom["components"]:
            assert c["type"] == "library" and c["name"] and c["version"] and c["purl"] == c["bom-ref"]

    def test_scope_follows_dependency_type(self):
        scopes = {c["name"]: c["scope"] for c in self._bom()["components"]}
        assert scopes["requests"] == "required" and scopes["pytest"] == "optional"

    def test_spdx_id_only_for_a_known_identifier_else_the_name(self):
        lic = {c["name"]: c.get("licenses") for c in self._bom()["components"]}
        assert lic["requests"] == [{"license": {"id": "Apache-2.0"}}]
        assert lic["defusedxml"] == [{"license": {"name": "PSFL"}}]

    def test_unresolved_licenses_carry_a_status_property_and_no_license(self):
        comps = {c["name"]: c for c in self._bom()["components"]}
        assert "licenses" not in comps["ghost"] and "licenses" not in comps["nolic"]
        status = {n: {p["name"]: p["value"] for p in comps[n]["properties"]}["shipwright:license-status"]
                  for n in ("ghost", "nolic")}
        assert status == {"ghost": "not-resolved", "nolic": "declared-none"}

    def test_purl_is_escaped_for_scoped_npm_and_ranges(self):
        c = next(c for c in self._bom()["components"] if c["name"] == "@playwright/test")
        assert c["purl"] == "pkg:npm/%40playwright/test@%5E1.59.1"
        assert {"name": "shipwright:version-kind", "value": "declared-range"} in c["properties"]

    def test_a_pypi_floor_is_marked_as_declared_not_installed(self):
        bom = self._bom([_dep("requests", "2.31.0", declared=True), _dep("pytest", "9.0.3")])
        comps = {c["name"]: c for c in bom["components"]}
        assert {"name": "shipwright:version-kind", "value": "declared-range"} in comps["requests"]["properties"]
        assert "properties" not in comps["pytest"]

    def test_the_serial_number_changes_when_a_license_changes(self):
        assert self._bom([_dep("a", license_="MIT")])["serialNumber"] != self._bom([_dep("a", license_="ISC")])["serialNumber"]

    def test_output_is_deterministic_and_independent_of_input_order(self):
        deps = [_dep("a"), _dep("b", dep_type="dev"), _dep("c", eco="npm")]
        assert render_bom(_data(deps)) == render_bom(_data(list(reversed(deps))))
        assert self._bom(deps)["serialNumber"] == self._bom(list(reversed(deps)))["serialNumber"]

    def test_serial_number_changes_with_the_components(self):
        assert self._bom([_dep("a")])["serialNumber"] != self._bom([_dep("b")])["serialNumber"]

    def test_no_timestamp_when_the_document_has_none(self):
        assert "timestamp" not in build_bom(_data([_dep("a")], timestamp=""))["metadata"]

    def test_render_is_valid_json_ending_in_a_newline(self):
        text = render_bom(_data([_dep("a")]))
        assert text.endswith("\n") and json.loads(text)["components"][0]["name"] == "a"

    def test_no_component_repeats_a_bom_ref(self):
        refs = [c["bom-ref"] for c in self._bom()["components"]]
        assert len(refs) == len(set(refs))


# --------------------------------------------------------------------------- #
# markdown summary
# --------------------------------------------------------------------------- #
class TestSummary:
    def _many_unresolved(self):
        return [_dep(f"p{i:02d}", license_=UNKNOWN_LICENSE if i % 2 else NOT_INSTALLED) for i in range(30)]

    def test_body_is_at_most_ten_lines_even_with_many_unresolved(self):
        assert BODY_MAX_LINES == 10
        assert len(summary_body(self._many_unresolved())) <= BODY_MAX_LINES
        assert len(summary_body([_dep("a")])) <= BODY_MAX_LINES
        assert len(summary_body([])) <= BODY_MAX_LINES

    def test_document_opens_with_a_short_summary(self):
        head = generate(_data(self._many_unresolved())).split("<details>")[0]
        assert len(head.splitlines()) <= 16   # title, provenance, then the 10-line summary

    def test_action_items_name_the_first_packages_and_count_the_rest(self):
        out = "\n".join(summary_body(self._many_unresolved()))
        assert "p01" in out and "+27 more" in out

    def test_clean_inventory_says_so_and_never_claims_more_when_unresolved(self):
        clean = "\n".join(summary_body([_dep("a")]))
        assert "every license is resolved" in clean
        dirty = "\n".join(summary_body([_dep("a"), _dep("b", license_=NOT_INSTALLED)]))
        assert "every license is resolved" not in dirty and "verify" in dirty

    def test_copyleft_is_an_action_item(self):
        out = "\n".join(summary_body([_dep("g", license_="GPL-3.0")]))
        assert "g 1.0.0" in out and "GPL-3.0" in out

    def test_unresolved_count_matches_the_one_shared_count(self):
        from scripts.lib.sbom_render import unresolved_count
        deps = self._many_unresolved()
        assert f"{unresolved_count(deps)} unresolved" in "\n".join(summary_body(deps))

    def test_merged_duplicates_are_disclosed(self):
        assert "3 duplicate" in "\n".join(summary_body([_dep("a")], deduped=3))

    def test_ascii_only(self):
        generate(_data(self._many_unresolved(), deduped=2)).encode("ascii")

    def test_the_full_table_is_folded_and_lists_every_package_once(self):
        deps = [_dep("a"), _dep("b", dep_type="dev", license_=NOT_INSTALLED)]
        out = generate(_data(deps))
        fold = out.split("<details><summary>All 2 packages</summary>")[1]
        assert "| a | 1.0.0 | runtime | MIT |" in fold and "| b | 1.0.0 | dev | - |" in fold and out.rstrip().endswith("</details>")

    def test_names_the_machine_readable_file(self):
        assert "sbom.cdx.json" in generate(_data([_dep("a")]))


# --------------------------------------------------------------------------- #
# writing both outputs
# --------------------------------------------------------------------------- #
class TestGenerateFile:
    def test_writes_summary_and_cyclonedx_from_the_same_list(self, tmp_path: Path):
        data = _data([_dep("a"), _dep("b", dep_type="dev")])
        data.project_root = tmp_path
        md = generate_file(tmp_path, data)
        js = md.with_name("sbom.cdx.json")
        assert md.name == "sbom.md" and js.is_file()
        assert [c["name"] for c in json.loads(js.read_text(encoding="utf-8"))["components"]] == ["a", "b"]
        assert "2 packages" in md.read_text(encoding="utf-8")

    def test_a_failed_json_write_is_a_warning_and_the_summary_is_current(self, tmp_path: Path, monkeypatch, capsys):
        import scripts.lib.sbom_generator as sg

        def boom(path, text):  # noqa: ARG001
            if str(path).endswith(".json"):
                raise PermissionError("locked")
            Path(path).write_text(text, encoding="utf-8")

        monkeypatch.setattr(sg, "_atomic_write", boom)
        data = _data([_dep("a")])
        data.project_root = tmp_path
        old = tmp_path / ".shipwright" / "compliance" / "sbom.cdx.json"
        old.parent.mkdir(parents=True, exist_ok=True)
        old.write_text("{}", encoding="utf-8")
        md = generate_file(tmp_path, data)
        assert md.is_file() and "sbom.cdx.json was not written" in capsys.readouterr().err
        assert not old.exists(), "a stale inventory must not stay beside a fresh summary"
