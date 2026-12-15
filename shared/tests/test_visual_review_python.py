"""Check inline markup decisions from real Git objects at both delivery gates."""

import pytest

from shared.tests import test_visual_review_check as fixtures
from shared.tests.test_visual_review_check import RUN, commit, git
from tools.visual_review_host import verify_candidate
from tools.verifiers import _surface_git
from tools.verifiers.visual_review_check import check_visual_review

repo = fixtures.repo


@pytest.mark.covers("FR-01.11/AC161")
@pytest.mark.parametrize("source", [
    '"""Read the catalog with ``git show <base>:<spec>``."""\n',
    'def plan():\n    """Use <input> and <output>; not <div>markup</div>."""\n    pass\n',
    'class Plan:\n    """Example: <main>not a page</main>."""\n',
    '# Example: <main>not a page</main>\nmode = "safe"  # use <input>\n',
    'COMMAND = "git show <base>:<spec>"\nUSAGE = "tool <input> <source>"\n',
    'REVISION = "<base>:<spec>"\n',
    'USAGE = f"{tool} <input> <source>"\n',
], ids=["module-docstring", "function-docstring", "class-docstring", "comment", "usage", "revision", "f-string"])
@pytest.mark.parametrize("change", ["python", "remove", "localization"])
def test_python_prose_does_not_require_evidence(repo, source, change):
    git(repo, "switch", "main")
    (repo / "index.html").unlink()
    script = repo / "command.py"
    if change != "python":
        script.write_text(source, encoding="utf-8")
    base = commit(repo, "console-only project")
    git(repo, "switch", "-c", "iterate/console")
    if change == "python":
        script.write_text(source, encoding="utf-8")
    elif change == "remove":
        script.unlink()
    else:
        locale = repo / "locales" / "en.json"
        locale.parent.mkdir()
        locale.write_text('{"help":"New text"}', encoding="utf-8")
    head = commit(repo, change)

    assert check_visual_review(repo, RUN, head).is_skipped
    assert verify_candidate(repo, base, head) == {
        "ok": True, "required": False, "detail": "No visual review needed",
    }


@pytest.mark.covers("FR-01.11/AC159")
@pytest.mark.parametrize("renderer", [
    'return f"""<main>{heading}</main>"""',
    'return b\'<input value="search">\'',
    'return "<base>"',
    'return "Hello <img src=logo.png>"',
    'return "Hello<br>world"',
    'return "First line <br> Second line"',
    'return "<input> <p>Search"',
    'return "<input> <p>"',
    'return "Hello<br>:<b>Name"',
    'return "<br>:<b>"',
    'return "<p>Hello <img>:<b>x"',
])
def test_python_renderer_requires_evidence_even_with_prose(repo, renderer):
    base = git(repo, "rev-parse", "main")
    (repo / "server.py").write_text(
        '# git show <base>:<spec>\n'
        'def render(heading):\n'
        '    """Build the response for the request."""\n'
        f'    {renderer}\n', encoding="utf-8",
    )
    head = commit(repo, "return browser markup from Python")

    assert check_visual_review(repo, RUN, head).is_failure
    assert verify_candidate(repo, base, head)["required"] is True


@pytest.mark.covers("FR-01.11/AC159")
@pytest.mark.parametrize("oversized", [False, True])
def test_unclassifiable_python_markup_still_requires_review(repo, monkeypatch, oversized):
    base = git(repo, "rev-parse", "main")
    if oversized:
        monkeypatch.setattr(_surface_git, "_MAX_BYTES", 10)
    (repo / "server.py").write_text('html = "<main>Review me</main>"\nfuture syntax!\n', encoding="utf-8")
    head = commit(repo, "source beyond the parser or size limit")

    assert check_visual_review(repo, RUN, head).is_failure
    assert verify_candidate(repo, base, head)["required"] is True
