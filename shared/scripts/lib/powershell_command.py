"""Rewrite PowerShell command text so the POSIX-style hook readers can read it.

The shell hooks tokenise commands the POSIX way. PowerShell differs where it
matters to them: the backtick is the escape and line-continuation character, a
backslash is literal, ``{ }`` delimits script blocks, here-strings and
``<# #>`` comments exist, command names are case-insensitive, and typographic
quotes and dashes work like the ASCII ones. ``to_posix`` maps those onto POSIX
spellings. It carries no policy and applies to PowerShell payloads only.

Not a parser: variables are not expanded, ``--%`` is not understood and text
piped into ``iex`` is not followed. It never raises on unterminated input. No
syntax newer than Python 3.6: the hook may run it with an old system
interpreter.
"""
import re

# the executable name, not a directory called Git inside a path
_GIT = re.compile(r"\bgit(\.exe)?(?=[\"']?(?:[\s;|&)]|$))", re.IGNORECASE)
# only where a command starts: `iex` inside a path or argument stays
_EVAL = re.compile(r"(^|[\n;|&({]\s*)(?:invoke-expression|iex)(?![\w\\/.-])", re.IGNORECASE)
_EVAL_COMMAND = re.compile(r"\beval\s+-c[a-z]*\s+", re.IGNORECASE)
_WORD_BREAK = " \t\n;|&({"
_TYPOGRAPHY = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'",
    "“": '"', "”": '"', "„": '"',
    "–": "-", "—": "-", "―": "-",
})


def _here_string(s, i):
    """``(new_index, argument)`` for a here-string opening at ``i``, or None."""
    quote = s[i + 1:i + 2]
    if quote not in ("'", '"') or s[i + 2:i + 3] != "\n":
        return None
    end = s.find("\n" + quote + "@", i + 2)
    if end < 0:
        return None
    body = s[i + 3:end]
    if quote == "'":  # literal: one argument, nothing inside it runs
        return end + 3, "'" + body.replace("'", " ") + "'"
    # expandable: $( ) inside it runs, so it stays visible to the readers
    body = body.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`")
    return end + 3, '"' + body + '"'


def to_posix(text):
    s = text.replace("\r\n", "\n").translate(_TYPOGRAPHY)
    out, i, quote, braces = [], 0, "", 0
    while i < len(s):
        c, nxt = s[i], s[i + 1:i + 2]
        step = 1
        if quote == "'":
            out.append(c)
            quote = "" if c == "'" else quote
        elif c == "`" and nxt:
            step = 2
            if nxt == "\n":
                out.append("\n" if quote else " ")
            elif quote and nxt not in '"`$\\':
                out.append(nxt)
            else:
                out.append("\\" + nxt)
        elif c == "\\":
            out.append("\\\\")
        elif quote:
            if c == '"' and nxt == '"':
                out.append('\\"')
                step = 2
            else:
                out.append(c)
                quote = "" if c == '"' else quote
        elif c == "@" and _here_string(s, i):
            end, argument = _here_string(s, i)
            out.append(argument)
            step = end - i
        elif c == "*" and nxt == ">" and (i == 0 or s[i - 1] in _WORD_BREAK):
            pass  # `*>` redirects every stream; the `*` is not an argument
        elif c == "<" and nxt == "#":
            end = s.find("#>", i + 2)
            step = (len(s) if end < 0 else end + 2) - i
            out.append(" ")
        elif c == "#" and (i == 0 or s[i - 1] in _WORD_BREAK):
            end = s.find("\n", i)
            step = (len(s) if end < 0 else end) - i
        elif c == "{":
            if i and (s[i - 1] in "$@" or braces):
                braces += 1
                out.append(c)
            else:
                out.append(" ; ")
        elif c == "}":
            if braces:
                braces -= 1
                out.append(c)
            else:
                out.append(" ; ")
        else:
            out.append(c)
            quote = c if c in "'\"" else ""
        i += step
    result = _GIT.sub(lambda m: m.group(0).lower(), "".join(out))
    return _EVAL_COMMAND.sub("eval ", _EVAL.sub(r"\1eval", result))
