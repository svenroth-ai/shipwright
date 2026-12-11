"""Use genuine git trees and branches for the finalization decision."""

import json
import subprocess

import pytest

from tools import visual_review_host
from tools.visual_review_host import verify_candidate
from tools.verifiers.visual_review_check import application_revision, check_visual_review, receipt_path, scope
from lib.iterate_visual_evidence import evidence_digest

RUN = "iterate-2026-12-10-visual-review"


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout.strip()


def commit(root, message):
    git(root, "add", ".")
    git(root, "-c", "commit.gpgsign=false", "commit", "-m", message)
    return git(root, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-b", "main")
    git(tmp_path, "config", "user.email", "test@example.test")
    git(tmp_path, "config", "user.name", "Fixture")
    (tmp_path / "index.html").write_text("<main>Initial</main>", encoding="utf-8")
    commit(tmp_path, "base")
    git(tmp_path, "switch", "-c", "iterate/visual")
    return tmp_path


@pytest.mark.covers("FR-01.11/AC159")
def test_visual_gate_refuses_a_missing_uncommitted_or_stale_receipt(repo):
    (repo / "index.html").write_text("<main>Changed</main>", encoding="utf-8")
    code = commit(repo, "visual change")
    assert check_visual_review(repo, RUN, code).is_failure
    path = repo / receipt_path(RUN)
    path.parent.mkdir(parents=True)
    shots = {kind: {"width": width, "built": "a" * 64, "console_errors": 0}
             for kind, width in (("desktop", 1440), ("phone", 390))}
    capture = {"schema_version": 1, "run_id": RUN, "revision": application_revision(repo, code),
               "screens": [{"id": "home", "route": "/", "state": "Home", "design": False, "shots": shots}]}
    review = {"digest": evidence_digest(capture), "verdict": "approve", "scope": "Only home changed",
              "screens": {"home": {kind: {"layout": "Clear", "usability": "Primary action visible"} for kind in shots}}}
    path.write_text(json.dumps({"capture": capture, "review": review}), encoding="utf-8")
    assert check_visual_review(repo, RUN, code).is_failure
    receipt_commit = commit(repo, "capture receipt without scope")
    assert check_visual_review(repo, RUN, receipt_commit).is_failure
    assert verify_candidate(repo, git(repo, "rev-parse", "main"), receipt_commit) == {
        "ok": False, "required": True,
        "detail": "visual evidence needs a committed declaration of the capture and design scope",
    }
    (path.parent / "visual-scope.json").write_text('{"screens":{"home":null}}', encoding="utf-8")
    reviewed = commit(repo, "declare the reviewed screen")
    assert check_visual_review(repo, RUN, reviewed).ok is True
    base = git(repo, "rev-parse", "main")
    assert verify_candidate(repo, base, reviewed)["ok"]
    git(repo, "switch", "-c", "iterate/foreign-receipt")
    foreign = {**capture, "run_id": "iterate-2026-12-10-other-run"}
    path.write_text(json.dumps({"capture": foreign, "review": {**review, "digest": evidence_digest(foreign)}}),
                    encoding="utf-8")
    wrong_head = commit(repo, "receipt from another run")
    assert "another run" in check_visual_review(repo, RUN, wrong_head).detail
    assert "another run" in verify_candidate(repo, base, wrong_head)["detail"]
    git(repo, "switch", "main")
    (repo / "server.py").write_text("max_retries = 2\n", encoding="utf-8")
    current_base = commit(repo, "advance base after review")
    assert not verify_candidate(repo, current_base, reviewed)["ok"]
    git(repo, "switch", "iterate/visual")
    (repo / "README.md").write_text("Application docs", encoding="utf-8")
    assert check_visual_review(repo, RUN, commit(repo, "docs")).ok is True
    (repo / "index.html").write_text("<main>Unreviewed</main>", encoding="utf-8")
    assert check_visual_review(repo, RUN, commit(repo, "later application change")).is_failure


@pytest.mark.covers("FR-01.11/AC159")
def test_declaration_without_receipt_requires_review_even_without_code_changes(repo):
    base = git(repo, "rev-parse", "main")
    declaration = (repo / receipt_path(RUN)).with_name("visual-scope.json")
    declaration.parent.mkdir(parents=True)
    declaration.write_text('{"screens":{"home":null}}', encoding="utf-8")
    head = commit(repo, "declare a screen but omit the visual review")

    result = verify_candidate(repo, base, head)
    assert result == {"ok": False, "required": True,
                      "detail": "One current visual review receipt is required for the declared change"}
    assert check_visual_review(repo, RUN, head).is_failure


@pytest.mark.covers("FR-01.11/AC159")
def test_host_cli_separates_evidence_refusal_from_git_failure(repo, monkeypatch, capsys):
    base = git(repo, "rev-parse", "main")
    path = repo / receipt_path(RUN)
    path.parent.mkdir(parents=True)
    path.write_text('{"capture":{"screens":[]}}', encoding="utf-8")
    head = commit(repo, "record a receipt without its scope")
    args = ["visual-review-host", "--project-root", str(repo), "--base", base, "--head"]

    monkeypatch.setattr("sys.argv", [*args, head])
    assert visual_review_host.main() == 10
    assert "needs a committed declaration" in json.loads(capsys.readouterr().out)["detail"]

    declaration = path.with_name("visual-scope.json")
    declaration.mkdir()
    (declaration / "note.txt").write_text("Not a file declaration", encoding="utf-8")
    monkeypatch.setattr("sys.argv", [*args, commit(repo, "directory instead of scope file")])
    assert visual_review_host.main() == 10
    assert json.loads(capsys.readouterr().out)["detail"] == "visual-scope.json must be a regular file"

    monkeypatch.setattr("sys.argv", [*args, "0" * 40])
    assert visual_review_host.main() == 2
    assert "cannot resolve" in json.loads(capsys.readouterr().out)["detail"]


@pytest.mark.covers("FR-01.11/AC161")
def test_docs_do_not_trigger_visual_review_even_in_a_web_project(repo):
    (repo / "README.md").write_text("No screen change", encoding="utf-8")
    assert check_visual_review(repo, RUN, commit(repo, "documentation only")).is_skipped


@pytest.mark.covers("FR-01.11/AC159")
@pytest.mark.parametrize("markup", ["<main>{text}</main>", "<div>{text}</div>", "<my-widget>{text}</my-widget>", '<input value="{text}">'])
def test_server_rendered_change_requires_evidence_even_without_frontend_files(repo, markup):
    (repo / "index.html").unlink()
    server = repo / "server.py"
    server.write_text('html = """' + markup.format(text="\nBefore\n") + '"""\n', encoding="utf-8")
    base = commit(repo, "render the screen with server code only")
    server.write_text('html = """' + markup.format(text="\nAfter\n") + '"""\n', encoding="utf-8")
    head = commit(repo, "server-rendered change")
    assert not verify_candidate(repo, base, head)["ok"]


@pytest.mark.covers("FR-01.11/AC161")
@pytest.mark.parametrize("path", ["src/main.js", "client/api/request.js", "server/client/api/request.js"])
def test_browser_source_keeps_browser_verification_requirement(repo, path):
    base = git(repo, "rev-parse", "main")
    source = repo / path
    source.parent.mkdir(parents=True)
    source.write_text("export const retries = 3;\n", encoding="utf-8")
    result = verify_candidate(repo, base, commit(repo, "change adapter"))
    assert result["ok"] is path.startswith("server/")


@pytest.mark.covers("FR-01.11/AC159")
def test_scope_checks_uncommitted_ui_when_head_still_equals_local_trunk(repo):
    head = git(repo, "rev-parse", "HEAD")
    assert head == git(repo, "rev-parse", "main")
    (repo / "index.html").write_text("<p>Uncommitted UI</p>", encoding="utf-8")
    git(repo, "add", "index.html")
    assert scope(repo, head, RUN, tree=git(repo, "write-tree")) == (True, True)


@pytest.mark.covers("FR-01.11/AC159")
@pytest.mark.parametrize("inline", [False, True])
def test_translation_only_change_in_web_app_requires_scope_decision(repo, inline):
    if inline:
        git(repo, "switch", "main")
        (repo / "index.html").unlink()
        (repo / "server.py").write_text('html = "<div>{welcome}</div>"\n', encoding="utf-8")
        base = commit(repo, "inline renderer")
        git(repo, "switch", "-c", "iterate/localization")
    else:
        base = git(repo, "rev-parse", "main")
    locale = repo / "locales" / "en.json"
    locale.parent.mkdir()
    locale.write_text('{"welcome":"Changed heading"}', encoding="utf-8")
    head = commit(repo, "change a translation")
    assert check_visual_review(repo, RUN, head).is_failure
    assert not verify_candidate(repo, base, head)["ok"]


@pytest.mark.covers("FR-01.11/AC159")
def test_rendered_markdown_is_a_visual_input(repo):
    base = git(repo, "rev-parse", "main")
    page = repo / "content" / "help.md"
    page.parent.mkdir()
    page.write_text("# Updated help", encoding="utf-8")
    head = commit(repo, "update published help")
    assert application_revision(repo, base) != application_revision(repo, head)
    assert check_visual_review(repo, RUN, head).is_failure
    assert not verify_candidate(repo, base, head)["ok"]


@pytest.mark.covers("FR-01.11/AC160")
def test_versioned_design_change_invalidates_an_existing_capture(repo):
    base = git(repo, "rev-parse", "HEAD")
    before = application_revision(repo, base)
    design = repo / ".shipwright" / "designs" / "board.html"
    design.parent.mkdir(parents=True)
    design.write_text("<p>A revised design</p>", encoding="utf-8")
    after = commit(repo, "revise a tracked design")
    assert application_revision(repo, after) != before
    assert not verify_candidate(repo, base, after)["required"]


@pytest.mark.covers("FR-01.11/AC161")
def test_host_goes_green_for_nonvisual_changes_in_web_repositories(repo):
    base = git(repo, "rev-parse", "main")
    (repo / "server.py").write_text("max_retries = 3\n", encoding="utf-8")
    head = commit(repo, "internal service change")
    assert verify_candidate(repo, base, head) == {
        "ok": True, "required": False, "detail": "No visual review needed",
    }
    (repo / "index.html").write_text("<main>New screen</main>", encoding="utf-8")
    assert not verify_candidate(repo, base, commit(repo, "new head introduces UI"))["ok"]


@pytest.mark.covers("FR-01.11/AC161")
def test_host_does_not_demand_browser_evidence_from_native_only_packages(repo):
    git(repo, "switch", "main")
    (repo / "package.json").write_text('{"dependencies":{"react-native":"1"}}', encoding="utf-8")
    base = commit(repo, "native package")
    git(repo, "switch", "-c", "iterate/native")
    (repo / "App.tsx").write_text("export const App = () => null;\n", encoding="utf-8")
    assert verify_candidate(repo, base, commit(repo, "native application change"))["ok"]
