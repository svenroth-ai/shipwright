"""The PowerShell-to-POSIX rewrite the shell hooks read PowerShell commands through."""

import ast
import shlex
from pathlib import Path

import pytest

from shared.scripts.lib import powershell_command
from shared.scripts.lib.powershell_command import to_posix


def _words(command):
    return shlex.split(to_posix(command))


@pytest.mark.covers("FR-01.05/AC14")
@pytest.mark.parametrize("command,words", [
    ("git push `\n  --force origin main", ["git", "push", "--force", "origin", "main"]),
    ("git push `\r\n--force", ["git", "push", "--force"]),
    (r"git -C C:\work\repo commit -m x", ["git", "-C", r"C:\work\repo", "commit", "-m", "x"]),
    (r'git -C "C:\work\a b" commit', ["git", "-C", r"C:\work\a b", "commit"]),
    (r"git -C 'C:\work\a b' commit", ["git", "-C", r"C:\work\a b", "commit"]),
    ('git commit -m "say `"hi`""', ["git", "commit", "-m", 'say "hi"']),
    ('git commit -m "say ""hi"""', ["git", "commit", "-m", 'say "hi"']),
    ('git commit -m "ends with \\"', ["git", "commit", "-m", "ends with \\"]),
    ("git commit -m @'\nit's a reset --hard\n'@", ["git", "commit", "-m", "it s a reset --hard"]),
    ("GIT.EXE reset --hard", ["git.exe", "reset", "--hard"]),
    (r"git -C C:\iex\Git\repo commit", ["git", "-C", r"C:\iex\Git\repo", "commit"]),
    ("Get-Date; iex 'x'", ["Get-Date;", "eval", "x"]),
    # a backtick-escaped backslash must not escape the closing quote
    ('git commit -m "a`\\" ; git status', ["git", "commit", "-m", "a\\", ";", "git", "status"]),
    ("git reset ‘--hard’", ["git", "reset", "--hard"]),
    ("git commit –m “hi there”", ["git", "commit", "-m", "hi there"]),
    ("Invoke-Expression -Command 'git reset --hard'", ["eval", "git reset --hard"]),
    ("<# git reset --hard #> git status", ["git", "status"]),
    ("git status # don't git reset --hard", ["git", "status"]),
])
def test_rewrite_keeps_the_words_powershell_would_run(command, words):
    assert _words(command) == words


@pytest.mark.covers("FR-01.05/AC14")
def test_script_blocks_become_command_boundaries():
    assert _words("if ($true) {git reset --hard}")[-5:] == [";", "git", "reset", "--hard", ";"]


@pytest.mark.covers("FR-01.05/AC14")
def test_variable_braces_are_kept():
    assert to_posix("echo ${HOME} @{a=1}") == "echo ${HOME} @{a=1}"


@pytest.mark.covers("FR-01.05/AC14")
def test_invoke_expression_reads_as_eval():
    assert _words('iex "git reset --hard"') == ["eval", "git reset --hard"]
    assert _words("Invoke-Expression 'x'") == ["eval", "x"]


@pytest.mark.covers("FR-01.05/AC14")
def test_expandable_here_string_keeps_its_substitutions_visible():
    assert "$(git reset --hard)" in to_posix('echo @"\n$(git reset --hard)\n"@')
    assert to_posix('echo @"\nsay "x"\n"@') == 'echo "say \\"x\\""'


@pytest.mark.covers("FR-01.05/AC14")
def test_module_parses_for_an_old_system_interpreter():
    source = Path(powershell_command.__file__).read_text(encoding="utf-8")
    assert ast.parse(source, feature_version=(3, 6))


@pytest.mark.covers("FR-01.05/AC14")
@pytest.mark.parametrize("command", ["echo @'\nopen", "<# open", 'echo "open', "echo `"])
def test_unterminated_input_never_raises(command):
    assert isinstance(to_posix(command), str)
