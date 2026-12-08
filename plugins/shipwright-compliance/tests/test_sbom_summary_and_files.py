"""U6d: the short SBOM summary and the generated files (split from ``test_sbom_cyclonedx.py``)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.lib.collectors import NOT_INSTALLED, UNKNOWN_LICENSE
from scripts.lib.sbom_generator import generate, generate_file
from scripts.lib.sbom_render import BODY_MAX_LINES, summary_body

from .test_sbom_cyclonedx import (  # noqa: E402
    _dep,
    _data,
)

pytestmark = pytest.mark.covers("FR-01.10/AC23")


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
