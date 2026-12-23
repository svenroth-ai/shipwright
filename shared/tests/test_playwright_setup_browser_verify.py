"""The browser helper the setup writes must pass a project's type check, also where an older copy already exists."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))

import playwright_setup  # noqa: E402

TEMPLATE = REPO / "templates" / "browser-verify.ts.template"
#: The template as first shipped (git blob at 23d00d75b, LF).
OLD_SHA = "2bae4c59c29d911183d05c4d258d8b3497c3cc32245508d1f57fd614c6dac942"
#: When the template changes: move this value into ``_SUPERSEDED_VERIFY_SHA256``, then pin the new one here.
CURRENT_SHA = "2e84461225c022a18b56d2af11e2d0ffe607e23afd3a4953f6a8424fc152db44"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def _old_template() -> bytes:
    """The first shipped template, rebuilt from the current one by undoing its three edited lines."""
    text = TEMPLATE.read_bytes().replace(b"\r\n", b"\n")
    text = text.replace(b"import { chromium, type ConsoleMessage } from '@playwright/test';", b"import { chromium } from 'playwright';")
    text = text.replace(b"(msg: ConsoleMessage) =>", b"(msg) =>").replace(b"(err: Error) =>", b"(err) =>")
    return text


def _run(tmp_path: Path, monkeypatch, content: bytes | None, *, node_types: bool = True):
    deps = {"@playwright/test": "1", "tsx": "4", **({"@types/node": "22"} if node_types else {})}
    (tmp_path / "package.json").write_text(json.dumps({"devDependencies": deps}), encoding="utf-8")
    helper = tmp_path / "e2e" / "browser-verify.ts"
    if content is not None:
        helper.parent.mkdir(exist_ok=True)
        helper.write_bytes(content)

    class _Done:
        returncode, stdout, stderr = 0, "", ""

    monkeypatch.setattr(playwright_setup.subprocess, "run", lambda cmd, **kw: _Done())
    monkeypatch.setattr(playwright_setup, "resolve_executable", lambda n: n)
    result = playwright_setup.setup(tmp_path)
    assert result["success"] is True
    return helper.read_bytes(), [a for a in result["actions"] if "browser-verify.ts" in a or "@types/node" in a]


@pytest.mark.covers("FR-01.11/AC168")
def test_the_helper_imports_the_package_the_setup_installs():
    text = TEMPLATE.read_text(encoding="utf-8")
    assert "from '@playwright/test'" in text and "from 'playwright'" not in text
    assert "(msg: ConsoleMessage)" in text and "(err: Error)" in text


@pytest.mark.covers("FR-01.11/AC168")
def test_a_template_change_cannot_merge_without_listing_the_old_one():
    assert _sha(TEMPLATE.read_bytes()) == CURRENT_SHA
    assert OLD_SHA in playwright_setup._SUPERSEDED_VERIFY_SHA256
    assert CURRENT_SHA not in playwright_setup._SUPERSEDED_VERIFY_SHA256
    assert _sha(_old_template()) == OLD_SHA


@pytest.mark.covers("FR-01.11/AC168")
def test_an_absent_helper_is_created(tmp_path, monkeypatch):
    content, actions = _run(tmp_path, monkeypatch, None)
    assert _sha(content) == CURRENT_SHA and actions == ["Created e2e/browser-verify.ts from template"]


@pytest.mark.covers("FR-01.11/AC168")
@pytest.mark.parametrize("newline", [b"\n", b"\r\n"])
def test_an_untouched_old_copy_is_replaced_and_reported(tmp_path, monkeypatch, newline):
    content, actions = _run(tmp_path, monkeypatch, _old_template().replace(b"\n", newline))
    assert _sha(content) == CURRENT_SHA
    assert len(actions) == 1 and "Updated e2e/browser-verify.ts" in actions[0] and "commit" in actions[0]


@pytest.mark.covers("FR-01.11/AC168")
@pytest.mark.parametrize("content", [b"// mine\nimport { chromium } from 'playwright';\n", b"\xff\xfe not utf-8"])
def test_any_other_content_is_left_alone_and_said_so(tmp_path, monkeypatch, content):
    after, actions = _run(tmp_path, monkeypatch, content)
    assert after == content
    assert len(actions) == 1 and "left unchanged" in actions[0] and "@playwright/test" in actions[0]


@pytest.mark.covers("FR-01.11/AC168")
def test_a_current_copy_is_not_reported_and_missing_node_types_are(tmp_path, monkeypatch):
    content, actions = _run(tmp_path, monkeypatch, TEMPLATE.read_bytes(), node_types=False)
    assert content == TEMPLATE.read_bytes()
    assert len(actions) == 1 and "@types/node" in actions[0]


@pytest.mark.covers("FR-01.11/AC168")
def test_a_customised_helper_with_the_right_import_gets_no_import_hint(tmp_path, monkeypatch):
    content = b"// mine\nimport { chromium } from '@playwright/test';\n"
    after, actions = _run(tmp_path, monkeypatch, content)
    assert after == content and "left unchanged" in actions[0] and "should import" not in actions[0]


@pytest.mark.covers("FR-01.11/AC168")
def test_a_helper_that_cannot_be_read_does_not_stop_the_setup(tmp_path, monkeypatch):
    (tmp_path / "e2e" / "browser-verify.ts").mkdir(parents=True)
    (tmp_path / "package.json").write_text(
        json.dumps({"dependencies": {"@types/node": "22"}, "devDependencies": {"@playwright/test": "1", "tsx": "4"}}),
        encoding="utf-8")

    class _Done:
        returncode, stdout, stderr = 0, "", ""

    monkeypatch.setattr(playwright_setup.subprocess, "run", lambda cmd, **kw: _Done())
    monkeypatch.setattr(playwright_setup, "resolve_executable", lambda n: n)
    result = playwright_setup.setup(tmp_path)
    assert result["success"] is True
    assert any(a.startswith("WARN: could not check or update") for a in result["actions"])
    assert not any("@types/node" in a for a in result["actions"])


@pytest.mark.covers("FR-01.11/AC168")
@pytest.mark.parametrize("failing", ["install", "chromium"])
def test_a_failed_install_never_hides_a_replaced_helper(tmp_path, monkeypatch, failing):
    """npm failing leaves the old helper; a later chromium failure still reports the replacement."""
    deps = {} if failing == "install" else {"@playwright/test": "1", "tsx": "4"}
    (tmp_path / "package.json").write_text(json.dumps({"devDependencies": deps}), encoding="utf-8")
    helper = tmp_path / "e2e" / "browser-verify.ts"
    helper.parent.mkdir()
    helper.write_bytes(_old_template())

    class _Failed:
        returncode, stdout, stderr = 1, "", "boom"

    monkeypatch.setattr(playwright_setup.subprocess, "run", lambda cmd, **kw: _Failed())
    monkeypatch.setattr(playwright_setup, "resolve_executable", lambda n: n)
    result = playwright_setup.setup(tmp_path)
    assert result["success"] is False
    if failing == "install":
        assert helper.read_bytes() == _old_template()
    else:
        assert any("Updated e2e/browser-verify.ts" in a for a in result["actions"])

