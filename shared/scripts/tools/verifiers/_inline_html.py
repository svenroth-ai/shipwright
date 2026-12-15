"""Identify inline HTML without importing or executing a candidate's source."""

import ast
import re

# Closing tags also catch fragments and custom elements. Void elements have
# no closing tag, so bare ones can be ambiguous with command placeholders.
INLINE_HTML = re.compile(
    r"</[a-z][a-z0-9-]*\s*>|<!doctype\s+html\b|"
    r"<(?:area|base|br|col|embed|hr|img|input|link|meta|param|source|track|wbr)(?:\s|/?>)", re.I,
)

_ARGUMENT = re.compile(r"<[a-z][a-z0-9_-]*>(?::<[a-z][a-z0-9_-]*>)?", re.I)  # also a Git revspec
_REVSPEC = re.compile(r"\s*<(?!(?:br|hr)>)[a-z][a-z0-9_-]*>:<[a-z][a-z0-9_-]*>\s*", re.I)
_PLACEHOLDER = "\ufffc"  # stands in for an f-string expression
_COMMAND_WORD = re.compile(r"[\w./\ufffc-]+")


def _command_synopsis(text: str) -> bool:
    words = text.split()
    first = next((i for i, word in enumerate(words) if word.startswith("<")), len(words))
    args = words[first:]
    if first == 0:  # Placeholders without a leading command word may be real HTML.
        return False
    return (bool(args) and all(_COMMAND_WORD.fullmatch(word) for word in words[:first])
            and all(_ARGUMENT.fullmatch(arg) for arg in args))


def _markup_literal(text: str) -> bool:
    if _REVSPEC.fullmatch(text):
        return False
    synopsis = _command_synopsis(text)
    for match in INLINE_HTML.finditer(text):
        tag = match.group()
        if tag.startswith(("</", "<!")) or tag.endswith("/>") or not tag.endswith(">"):
            return True
        # Line and section breaks render even between words separated by spaces.
        if not synopsis or tag[1:-1].lower() in {"br", "hr"}:
            return True
    return False


def has_inline_html(path: str, text: str) -> bool:
    if not INLINE_HTML.search(text):
        return False
    if not path.lower().endswith(".py"):
        return True
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        # An older host Python may not understand the candidate's syntax.
        # Do not waive visual review for source we could not classify.
        return True
    nodes = [tree]
    while nodes:
        node = nodes.pop()
        # A docstring is a standalone literal expression. Neither it nor
        # comments (already absent from the AST) emit application markup.
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue
        if isinstance(node, ast.JoinedStr):
            literal = "".join(part.value if isinstance(part, ast.Constant) else _PLACEHOLDER for part in node.values)
            if _markup_literal(literal):
                return True
            nodes.extend(part for part in node.values if not isinstance(part, ast.Constant))
            continue
        if isinstance(node, ast.Constant):
            literal = node.value.decode("ascii", errors="replace") if isinstance(node.value, bytes) else node.value
            if isinstance(literal, str) and _markup_literal(literal):
                return True
        nodes.extend(ast.iter_child_nodes(node))
    return False
