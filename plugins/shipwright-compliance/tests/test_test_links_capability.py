"""The manifest carries each FR's capability and scenarios (contract fixture 4.1, U6a1).

Both keys are additive and OMITTED when empty, so a repo whose spec has neither the
``Capability`` column nor a ``## Scenario paths`` table emits the same bytes as before.
"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema

from scripts.lib.collectors.test_links import build_manifest
import pytest


_SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "scripts" / "lib" / "traceability_schema.json")
                     .read_text(encoding="utf-8"))

_WITH = """| ID | Requirement | Capability | Priority | Layers |
|---|---|---|---|---|
| FR-03.01 | Sign in | CAP-01 | Must | unit |
| FR-03.02 | Report | CAP-02, CAP-03 | Must | unit |
| FR-03.03 | Export | | Must | unit |
| FR-03.04 | Import | cap1 | Must | unit |

## Scenario paths

| SCN | FRs it passes |
|---|---|
| SCN-02 | FR-03.01, FR-03.02 |
| SCN-01 | FR-03.01 |
| bad | FR-03.02 |
"""

_WITHOUT = "| ID | Requirement | Priority | Layers |\n|---|---|---|---|\n| FR-03.01 | Sign in | Must | unit |\n"


def _manifest(tmp_path: Path, spec: str) -> dict:
    p = tmp_path / ".shipwright" / "planning" / "01-a" / "spec.md"
    p.parent.mkdir(parents=True)
    p.write_text(spec, encoding="utf-8")
    return build_manifest(tmp_path)["requirements"]


@pytest.mark.covers("FR-01.10/AC18")
def test_capability_and_sorted_scenarios_are_carried(tmp_path):
    reqs = _manifest(tmp_path, _WITH)
    assert reqs["03::FR-03.01"]["capability"] == "CAP-01"
    assert reqs["03::FR-03.01"]["scenarios"] == ["SCN-01", "SCN-02"]


@pytest.mark.covers("FR-01.10/AC18")
def test_only_a_single_cap_id_is_carried(tmp_path):
    reqs = _manifest(tmp_path, _WITH)
    for fr in ("03::FR-03.02", "03::FR-03.03", "03::FR-03.04"):    # several ids, blank, malformed
        assert "capability" not in reqs[fr]


@pytest.mark.covers("FR-01.10/AC18")
def test_a_malformed_scenario_id_is_left_out(tmp_path):
    reqs = _manifest(tmp_path, _WITH)
    assert reqs["03::FR-03.02"]["scenarios"] == ["SCN-02"]          # "bad" never reaches the node
    assert "scenarios" not in reqs["03::FR-03.03"]


@pytest.mark.covers("FR-01.10/AC18")
def test_a_spec_without_either_emits_neither_key(tmp_path):
    node = _manifest(tmp_path, _WITHOUT)["03::FR-03.01"]
    assert "capability" not in node and "scenarios" not in node


@pytest.mark.covers("FR-01.10/AC18")
def test_the_schema_accepts_the_new_keys_and_refuses_a_bad_one(tmp_path):
    manifest = build_manifest(tmp_path)  # empty repo
    reqs = _manifest(tmp_path, _WITH)
    manifest = {**manifest, "requirements": reqs}
    jsonschema.Draft202012Validator(_SCHEMA).validate(json.loads(json.dumps(manifest)))
    bad = json.loads(json.dumps(manifest))
    bad["requirements"]["03::FR-03.01"]["capability"] = "cap-1"
    assert list(jsonschema.Draft202012Validator(_SCHEMA).iter_errors(bad))
