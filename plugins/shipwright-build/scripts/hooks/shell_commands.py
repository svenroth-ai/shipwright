"""Split shell text into the commands it would run (used by git_bypass_guard.py).

Quotes are removed the way the shell removes them, so ``git reset "--hard"``
carries the flag ``--hard`` while ``git commit -m "reset --hard"`` carries one
message argument. A quoted string may span lines. Heredoc bodies and
here-strings are data attached to their command (``stdin``). Command and process
substitutions run commands, so their content is split too, also inside double
quotes and inside a heredoc whose delimiter is not quoted.

Not a shell: variables and aliases are not expanded, and a ``case`` pattern
inside ``$(...)`` can end the substitution early. No syntax newer than Python
3.6: the hook may run it with an old system interpreter.
"""
import functools


class Unparsable(ValueError):
    """An unterminated quote or substitution: the caller cannot decide."""


class Command:
    def __init__(self):
        self.words = []
        self.stdin = []  # heredoc bodies and here-string words fed to it


def split(text):
    """All commands in ``text``, nested substitutions included."""
    out = []
    _scan(text.replace("\r\n", "\n"), 0, None, out)
    return out


@functools.lru_cache(maxsize=8)
def _closing_parens(s):
    """Index of every ``(`` to its ``)``: one pass, so a long run stays linear."""
    pairs, open_at = {}, []
    for j, c in enumerate(s):
        if c == "(":
            open_at.append(j)
        elif c == ")" and open_at:
            pairs[open_at.pop()] = j
    return pairs


def _skip_arithmetic(s, i):
    """Index after the ``))`` closing the ``((`` at ``i``, or None."""
    j = _closing_parens(s).get(i)
    return j + 1 if j is not None and s[j - 1] == ")" else None


def _dollar_or_backtick(s, i, out):
    """``(new_index, text)`` for an expansion starting at ``i``, or None."""
    if s.startswith("$((", i):
        end = _skip_arithmetic(s, i + 1)
        if end is not None:
            return end, "$(())"
    if s.startswith("$(", i):
        return _scan(s, i + 2, ")", out), "$()"
    if s[i] == "`":
        return _scan(s, i + 1, "`", out), "$()"
    return None


def _single(s, i, escapes):
    """Content of the single-quoted string whose text starts at ``i``."""
    j, buf = i, []
    while j < len(s):
        if escapes and s[j] == "\\" and j + 1 < len(s):
            buf.append(s[j + 1])
            j += 2
        elif s[j] == "'":
            return j + 1, "".join(buf)
        else:
            buf.append(s[j])
            j += 1
    raise Unparsable("unterminated single quote")


def _double(s, i, out):
    j, buf = i, []
    while j < len(s):
        c = s[j]
        if c == '"':
            return j + 1, "".join(buf)
        if c == "\\" and j + 1 < len(s) and s[j + 1] in '$`"\\\n':
            buf.append("" if s[j + 1] == "\n" else s[j + 1])
            j += 2
            continue
        expansion = _dollar_or_backtick(s, j, out) if c in "$`" else None
        if expansion:
            j, text = expansion
            buf.append(text)
        else:
            buf.append(c)
            j += 1
    raise Unparsable("unterminated double quote")


def _delimiter(s, i):
    """``(new_index, delimiter, quoted)`` for the word after ``<<``."""
    while i < len(s) and s[i] in " \t":
        i += 1
    buf, quoted = [], False
    while i < len(s) and s[i] not in " \t\n;&|<>()":
        if s[i] in "'\"":
            end = s.find(s[i], i + 1)
            if end < 0:
                raise Unparsable("unterminated heredoc delimiter")
            buf.append(s[i + 1:end])
            quoted, i = True, end + 1
        elif s[i] == "\\" and i + 1 < len(s):
            buf.append(s[i + 1])
            quoted, i = True, i + 2
        else:
            buf.append(s[i])
            i += 1
    return i, "".join(buf), quoted


def _heredocs(s, i, pending, closer, out):
    """Consume the bodies of the heredocs opened on the line just ended."""
    for delim, quoted, strip_tabs, command in pending:
        body = []
        while i < len(s):
            end = s.find("\n", i)
            end = len(s) if end < 0 else end
            line = s[i:end].lstrip("\t") if strip_tabs else s[i:end]
            if line == delim:
                i = end + 1
                break
            if closer == ")" and line.startswith(delim) and line[len(delim):].lstrip().startswith(")"):
                i = s.index(delim, i) + len(delim)  # `EOF)` closes both
                break
            body.append(line)
            i = end + 1
        text = "\n".join(body)
        command.stdin.append(text)
        if not quoted:  # an unquoted delimiter: substitutions in the body run
            j = 0
            while j < len(text):
                if text[j] == "\\":
                    j += 2
                    continue
                expansion = _dollar_or_backtick(text, j, out) if text[j] in "$`" else None
                j = expansion[0] if expansion else j + 1
    pending.clear()
    return i


def _scan(s, i, closer, out, data=False):
    """Split from ``i`` until ``closer`` (``)`` or a backtick) or the end.

    ``data`` marks the inside of an array assignment: its words run nothing,
    only the substitutions in them do.
    """
    command, word, pending, depth = Command(), None, [], 0
    target = None  # what the next word is: None, "redirect" or "stdin"

    def add(text):  # a word is kept as parts: appending stays linear
        nonlocal word
        if word is None:
            word = []
        word.append(text)

    def end_word():
        nonlocal word, target
        if word is None:
            return
        if target == "stdin":
            command.stdin.append("".join(word))
        elif target is None:
            command.words.append("".join(word))
        word, target = None, None

    def end_command():
        nonlocal command, target
        end_word()
        if command.words and not data:
            out.append(command)
        command, target = Command(), None

    while i < len(s):
        c = s[i]
        if c == "`" and closer == "`":
            end_command()
            return i + 1
        if c == "\\":
            nxt = s[i + 1:i + 2]
            if nxt != "\n":
                add(nxt)
            i += 2
        elif c == "'":
            i, text = _single(s, i + 1, False)
            add(text)
        elif s.startswith("$'", i):
            i, text = _single(s, i + 2, True)
            add(text)
        elif c == '"':
            i, text = _double(s, i + 1, out)
            add(text)
        elif c in "$`":
            expansion = _dollar_or_backtick(s, i, out)
            i, text = expansion if expansion else (i + 1, c)
            add(text)
        elif c == "#" and word is None:
            end = s.find("\n", i)
            i = len(s) if end < 0 else end
        elif c in " \t\r":
            end_word()
            i += 1
        elif c == "\n":
            end_command()
            i = _heredocs(s, i + 1, pending, closer, out)
        elif s.startswith("((", i) and word is None and _skip_arithmetic(s, i):
            i = _skip_arithmetic(s, i)
        elif c in "<>" and s[i + 1:i + 2] == "(":  # process substitution
            i = _scan(s, i + 2, ")", out)
            add("$()")
        elif s.startswith("<<<", i):
            end_word()
            target, i = "stdin", i + 3
        elif s.startswith("<<", i):
            end_word()
            strip_tabs = s[i + 2:i + 3] == "-"
            i, delim, quoted = _delimiter(s, i + (3 if strip_tabs else 2))
            pending.append((delim, quoted, strip_tabs, command))
        elif c in "<>" or s.startswith("&>", i):
            if word is not None and "".join(word).isdigit():
                word = None  # the file descriptor of a redirect
            end_word()
            i += 1
            while i < len(s) and s[i] in "<>&|":
                i += 1
            target = "redirect"
        elif c in ";&|":
            end_command()
            i += 1
        elif c == "(" and word is not None and "".join(word).endswith("="):
            i = _scan(s, i + 1, ")", out, data=True)  # array=(...)
        elif c == "(":
            depth += 1
            end_command()
            i += 1
        elif c == ")":
            end_command()
            i += 1
            if depth:
                depth -= 1
            elif closer == ")":
                return i
        else:
            add(c)
            i += 1
    if closer is not None:
        raise Unparsable("unterminated substitution")
    end_command()
    return i
