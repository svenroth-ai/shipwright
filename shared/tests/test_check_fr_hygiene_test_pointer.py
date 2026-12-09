"""`(T)` test-pointer corrections pass the I7 format gate (campaign test-binding-classes, S3).

Red before the change on a fixture: the old gate treated a changed `(T)` line as a
new criterion and demanded Given/When/Then. Real git, same fixtures as
`test_check_fr_hygiene.py`.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_check_fr_hygiene import _RUN, _SPEC, _clean_spec, _seed_main  # noqa: E402
from test_integrate_main import _git, _write  # noqa: E402
from tools.verifiers import fr_hygiene as fh  # noqa: E402
from lib import fr_table_reader  # noqa: E402
from lib import fr_test_pointer as ptr  # noqa: E402
from tools.verifiers._fr_hygiene_touched import _row_findings  # noqa: E402

_OLD = "- (T) the reset mail carries a signed link — `tests/test_old.py::test_mail_link`\n"


def _setup(git_origin_repo, make_worktree, name):
    work, _o = git_origin_repo
    _write(work, "tests/test_old.py", "def test_mail_link():\n    pass\n")
    _seed_main(work, _clean_spec(extra_body=_OLD))
    return make_worktree(work, name)


def _commit(wt, spec, tests=None):
    _write(wt, _SPEC, spec)
    for path, body in (tests or {}).items():
        _write(wt, path, body)
    _git(wt, "add", "-A")
    _git(wt, "commit", "-m", "c")
    return _git(wt, "rev-parse", "HEAD").stdout.strip()


@pytest.mark.covers("FR-01.11")
def test_token_only_change_to_existing_test_passes(git_origin_repo, make_worktree):
    wt = _setup(git_origin_repo, make_worktree, "ptr-ok")
    spec = _clean_spec(extra_body=_OLD.replace("test_old.py", "test_new.py"))
    c = _commit(wt, spec, {"tests/test_new.py": "def test_mail_link():\n    pass\n"})
    res = fh.check_fr_hygiene_on_touched_rows(wt, _RUN, c)
    assert res.ok is True, res.detail


@pytest.mark.covers("FR-01.11")
def test_token_only_change_to_missing_test_fails(git_origin_repo, make_worktree):
    wt = _setup(git_origin_repo, make_worktree, "ptr-missing")
    spec = _clean_spec(extra_body=_OLD.replace("test_old.py", "test_gone.py"))
    c = _commit(wt, spec)
    res = fh.check_fr_hygiene_on_touched_rows(wt, _RUN, c)
    assert res.ok is False
    assert "does not exist" in res.detail


@pytest.mark.covers("FR-01.11")
def test_other_wording_change_needs_given_when_then(git_origin_repo, make_worktree):
    wt = _setup(git_origin_repo, make_worktree, "ptr-words")
    body = _OLD.replace("test_old.py", "test_new.py").replace("signed link", "plain link")
    c = _commit(wt, _clean_spec(extra_body=body), {"tests/test_new.py": "def test_mail_link():\n    pass\n"})
    res = fh.check_fr_hygiene_on_touched_rows(wt, _RUN, c)
    assert res.ok is False
    assert "Given" in res.detail


@pytest.mark.covers("FR-01.11")
def test_unrelated_but_existing_test_passes_the_format_check(git_origin_repo, make_worktree):
    """Only the FORMAT is excepted: an existing but unrelated test is the binding
    gate's question, not this one."""
    wt = _setup(git_origin_repo, make_worktree, "ptr-unrelated")
    spec = _clean_spec(extra_body=_OLD.replace("test_mail_link", "test_other"))
    c = _commit(wt, spec, {"tests/test_old.py": "def test_other():\n    pass\n"})
    res = fh.check_fr_hygiene_on_touched_rows(wt, _RUN, c)
    assert res.ok is True, res.detail


@pytest.mark.covers("FR-01.11")
def test_new_pointer_line_without_base_is_not_a_correction(git_origin_repo, make_worktree):
    wt = _setup(git_origin_repo, make_worktree, "ptr-newline")
    extra = "- (T) another thing — `tests/test_old.py::test_mail_link`\n"
    c = _commit(wt, _clean_spec(extra_body=_OLD + extra))
    res = fh.check_fr_hygiene_on_touched_rows(wt, _RUN, c)
    assert res.ok is False
    assert "Given" in res.detail


@pytest.mark.covers("FR-01.11")
def test_grammar_requires_exactly_one_token_and_the_marker():
    text = "- (T) a `x.py::t1` and `y.py::t2`\n"
    spec = "### FR-01.01 — X\n\n" + text
    (line,) = ptr.pointer_criteria(spec, "FR-01.01")
    assert ptr.split_token(line) is None
    assert ptr.pointer_criteria("### FR-01.01 — X\n\n- (E) `x.py::t1`\n", "FR-01.01") == set()


@pytest.mark.covers("FR-01.11")
def test_ts_title_resolves():
    assert "does a thing" in ptr.test_names_in("a.test.ts", "it('does a thing', () => {})\n")


@pytest.mark.covers("FR-01.11")
def test_net_addition_sharing_wording_with_a_kept_line_is_not_a_correction(git_origin_repo, make_worktree):
    """The base line is still there at head, so nothing was lost to correct: the
    new line is a net addition and stays under the shape rule."""
    wt = _setup(git_origin_repo, make_worktree, "ptr-dup")
    extra = _OLD.replace("test_old.py", "test_new.py")
    c = _commit(wt, _clean_spec(extra_body=_OLD + extra), {"tests/test_new.py": "def test_mail_link():\n    pass\n"})
    res = fh.check_fr_hygiene_on_touched_rows(wt, _RUN, c)
    assert res.ok is False
    assert "Given" in res.detail


@pytest.mark.covers("FR-01.11")
def test_token_in_a_file_the_collector_excludes_does_not_resolve(git_origin_repo, make_worktree):
    wt = _setup(git_origin_repo, make_worktree, "ptr-excluded")
    spec = _clean_spec(extra_body=_OLD.replace("tests/test_old.py", "src/helpers.py"))
    c = _commit(wt, spec, {"src/helpers.py": "def test_mail_link():\n    pass\n"})
    res = fh.check_fr_hygiene_on_touched_rows(wt, _RUN, c)
    assert res.ok is False
    assert "does not exist" in res.detail


@pytest.mark.covers("FR-01.11")
def test_extra_word_beside_the_token_is_a_wording_change(git_origin_repo, make_worktree):
    wt = _setup(git_origin_repo, make_worktree, "ptr-ws")
    body = _OLD.replace("test_old.py", "test_new.py").replace("link — `", "link and — `")
    c = _commit(wt, _clean_spec(extra_body=body), {"tests/test_new.py": "def test_mail_link():\n    pass\n"})
    res = fh.check_fr_hygiene_on_touched_rows(wt, _RUN, c)
    assert res.ok is False
    assert "Given" in res.detail


@pytest.mark.covers("FR-01.11")
def test_traversal_and_absolute_paths_never_resolve():
    # `C:/x` is not even a token (TOKEN_RE rejects a colon in the path), so it is
    # not listed: it never reaches the path check.
    for bad in ("../x/test_a.py", "/etc/test_a.py"):
        text = f"w `{bad}::test_a`"
        assert ptr.classify_correction(text, ["w `tests/test_a.py::test_a`"], {text}, lambda p, n: True) == "unresolved"


@pytest.mark.covers("FR-01.11")
def test_given_when_then_pointer_line_repointed_to_a_traversal_path_fails(git_origin_repo, make_worktree):
    work, _o = git_origin_repo
    old = "- (T) Given a user, when they reset, then a mail is sent — `tests/test_old.py::test_mail_link`\n"
    _write(work, "tests/test_old.py", "def test_mail_link():\n    pass\n")
    _seed_main(work, _clean_spec(extra_body=old))
    wt = make_worktree(work, "ptr-trav")
    c = _commit(wt, _clean_spec(extra_body=old.replace("tests/test_old.py", "../outside/test_old.py")))
    res = fh.check_fr_hygiene_on_touched_rows(wt, _RUN, c)
    assert res.ok is False
    assert "does not exist" in res.detail


@pytest.mark.covers("FR-01.11")
def test_python_resolves_only_module_level_test_functions():
    src = (
        "def test_a():\n    pass\n\nasync def test_b():\n    pass\n\ndef helper():\n    pass\n"
    )
    assert ptr.test_names_in("tests/test_x.py", src) == ["test_a", "test_b"]


@pytest.mark.covers("FR-01.11")
def test_class_method_and_nested_helper_do_not_resolve():
    src = (
        "class TestX:\n    def test_method(self):\n        pass\n\n"
        "def test_outer():\n    def test_inner():\n        pass\n"
    )
    assert ptr.test_names_in("tests/test_x.py", src) == ["test_outer"]


@pytest.mark.covers("FR-01.11")
def test_file_under_a_pruned_directory_does_not_resolve():
    src = "def test_a():\n    pass\n"
    for pruned in ("node_modules", "build", "dist", ".venv", "__pycache__"):
        assert ptr.test_names_in(f"{pruned}/pkg/test_x.py", src) == []
        assert ptr.test_names_in(f"tests/{pruned}/test_x.py", src) == []
    assert ptr.test_names_in("tests/test_x.py", src) == ["test_a"]


_BASE_ROW_SPEC = _clean_spec(extra_body=_OLD)


def _row(spec):
    return next(r for r in fr_table_reader.read_fr_rows(spec) if r.id == "FR-01.01")


@pytest.mark.covers("FR-01.11")
def test_pointer_still_standing_in_another_touched_spec_is_not_lost():
    """Head pointers pool over every touched head text: the base line still stands in
    spec A, so the corrected-looking line in the judged spec B is a net addition."""
    corrected = _clean_spec(extra_body=_OLD.replace("test_old.py", "test_new.py"))
    row = _row(corrected)
    exists = lambda p, n: True  # noqa: E731
    alone = _row_findings(_row(_BASE_ROW_SPEC), row, [_BASE_ROW_SPEC], corrected, exists)
    pooled = _row_findings(
        _row(_BASE_ROW_SPEC), row, [_BASE_ROW_SPEC], corrected, exists,
        head_texts=[corrected, _BASE_ROW_SPEC],
    )
    assert alone == []  # judged file alone: looks like a correction
    assert any("Given" in f for f in pooled)  # base line kept elsewhere: net addition


@pytest.mark.covers("FR-01.11")
def test_unreadable_test_file_is_reported_as_unreadable_not_absent():
    corrected = _clean_spec(extra_body=_OLD.replace("test_old.py", "test_new.py"))

    def exists(path, name):
        return False

    exists.unreadable = {"tests/test_new.py"}
    findings = _row_findings(_row(_BASE_ROW_SPEC), _row(corrected), [_BASE_ROW_SPEC], corrected, exists)
    assert any("could not read tests/test_new.py at HEAD" in f for f in findings)
    assert not any("does not exist" in f for f in findings)


@pytest.mark.covers("FR-01.11")
def test_minted_ac_marker_does_not_block_a_correction():
    old = _clean_spec(extra_body=_OLD.replace("(T) ", "(T) [AC01] "))
    new = _clean_spec(extra_body=_OLD.replace("(T) ", "(T) [AC01] ").replace("test_old.py", "test_new.py"))
    lost = sorted(ptr.pointer_criteria(old, "FR-01.01") - ptr.pointer_criteria(new, "FR-01.01"))
    head = ptr.pointer_criteria(new, "FR-01.01")
    (n,) = head
    assert not n.startswith("[AC")
    assert ptr.classify_correction(n, lost, head, lambda p, q: True) == "ok"


@pytest.mark.covers("FR-01.11")
def test_unparseable_source_resolves_to_no_tests():
    assert ptr.test_names_in("tests/test_x.py", "def test_a():\n    pass\n\x00") == []


@pytest.mark.covers("FR-01.11")
def test_class_qualified_token_is_not_supported_and_fails_closed():
    t = "w `tests/test_a.py::TestX::test_a`"
    assert ptr.classify_correction(t, ["w `tests/test_a.py::test_b`"], {t}, lambda p, n: n == "test_a") == "unresolved"


@pytest.mark.covers("FR-01.11")
def test_well_formed_pointer_line_correcting_to_a_missing_test_still_fails(git_origin_repo, make_worktree):
    """Wording that already has Given/When/Then must not dodge the target check."""
    work, _o = git_origin_repo
    old = "- (T) Given a user, when they reset, then a mail is sent — `tests/test_old.py::test_mail_link`\n"
    _write(work, "tests/test_old.py", "def test_mail_link():\n    pass\n")
    _seed_main(work, _clean_spec(extra_body=old))
    wt = make_worktree(work, "ptr-gwt")
    c = _commit(wt, _clean_spec(extra_body=old.replace("test_old.py", "test_gone.py")))
    res = fh.check_fr_hygiene_on_touched_rows(wt, _RUN, c)
    assert res.ok is False
    assert "test_gone.py::test_mail_link" in res.detail
