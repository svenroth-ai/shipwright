"""Which shell commands are an outward release action (P4b; second pass B2).

Pure text in, facts out: no git, no files, no environment, so every form is testable without a repository. The hook
(``release_guard.py``) turns the facts into a decision. The outward actions are ``git push`` (of a tag or of a trunk),
``gh pr merge`` and ``gh release create``.

The command is lexed the way ``release_runstate`` callers type it on Windows: ``shlex`` in **non-POSIX** mode, so a
backslash path (``git -C C:\\repo push``) is not eaten as an escape, and quoted text stays one token (``-m "git push"`` and
``echo 'gh pr merge'`` are data, never a command). Segments split on ``&& || ; | &`` and newlines; here-document bodies are
blanked first. Known misses (the hook is a net against a forgetful model, not an adversarial boundary): a command wrapped
in ``bash -c '...'`` / ``eval``, a variable or command substitution as the program or refspec, ``push.followTags`` in git
config, ``gh release edit``, and an unbalanced quote (the whole line is then not read).
"""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field

_HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)([A-Za-z_]\w*)\1[^\n]*\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.DOTALL)
_HERESTRING = re.compile(r"@([\"'])[ \t]*\r?\n.*?\r?\n[ \t]*\1@", re.DOTALL)  # PowerShell @"..."@ / @'...'@
_PROTECT = {c: chr(0xE000 + i) for i, c in enumerate(";|&()<>\n")}  # separators inside quotes are data
_RESTORE = {v: k for k, v in _PROTECT.items()}
_ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=")
_SEPARATORS = {"&&", "||", ";", ";;", "|", "|&", "&", "(", ")"}
_SKIPPED = {"env", "command", "exec", "time", "nohup", "sudo", "nice", "if", "then", "else", "elif", "do", "while", "until",
            "!", "{", "}"}
_GLOB = re.compile(r"[*?\[]")  # a refspec pattern character
_PUSH_VALUE_OPTIONS = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
_GIT_VALUE_OPTIONS = {"-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--super-prefix", "--config-env"}
_GH_VALUE_OPTIONS = {"-R", "--repo", "--hostname", "-b", "--body", "-F", "--body-file", "-t", "--subject", "--match-head-commit",
                     "--author-email"}
_CD = {"cd", "pushd", "set-location", "sl"}
_POP = {"popd", "pop-location"}


@dataclass
class Action:
    """One outward action found in a command line."""

    kind: str  # "push" | "merge" | "release"
    c_paths: list[str] = field(default_factory=list)  # every ``git -C <path>``, in order
    all_refs: bool = False  # --all / --mirror: every branch goes, the trunk included
    tags: bool = False  # --tags / --follow-tags / --mirror / refs/tags/... / `tag <name>`
    named_tags: bool = False  # a tag the command itself names as what goes (--tags, refs/tags/..., `tag <name>`); never --follow-tags
    refs: list[str] = field(default_factory=list)  # destination names (a plain name, a glob, or ``HEAD``; ``@`` is ``HEAD``); empty = the current branch
    every_tag: bool = False  # every local tag goes (--tags, --mirror, a refs/tags/* glob): a stray tag besides the release's is judged (U7)
    whole_tags: bool = False  # some tag goes as it is (refs/tags/vX, `tag vX`, --tags): the local tag's commit is what goes
    tag_sources: list[str] = field(default_factory=list)  # `<src>:refs/tags/vX`: the remote tag is made from <src>, judged by its commit (U7)
    branch_sources: list[tuple[str, str]] = field(default_factory=list)  # `<src>:<branch>` with another source: (src, branch) (U7)
    branch_globs: list[tuple[str, str]] = field(default_factory=list)  # `refs/heads/*[:refs/heads/*]`: (src pattern, dst pattern) (U7)
    remote: str = ""  # the remote the push names (positional[0], or --repo's value); empty = git's push remote, resolved by the hook
    target: str = ""  # gh pr merge: the PR number, URL or branch it names; empty = the current branch's PR
    foreign: bool = False  # gh -R / --repo: another repository, not this checkout
    cwd_unknown: bool = False  # a popd / Pop-Location / ``cd $var`` earlier in the line: the directory cannot be known


def _unquote(token: str) -> str:
    return token[1:-1] if len(token) >= 2 and token[0] == token[-1] and token[0] in "\"'" else token


def _protect_quoted(text: str) -> str:
    """Hide the separator characters that sit inside a quoted span, also one that starts mid-token (``--message="a; b"``)."""
    out, quote, i = [], "", 0
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\" and quote == '"' and i + 1 < len(text):
                out.append(ch + text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = ""
            out.append(_PROTECT.get(ch, ch) if quote else ch)
        else:
            quote = ch if ch in "\"'" else ""
            out.append(ch)
        i += 1
    return "".join(out)


def segments(command: str) -> list[list[str]]:
    """The command split into simple commands, each a list of unquoted tokens. A lexing error yields no segments (fail open)."""
    text = _HERESTRING.sub(" ", _HEREDOC.sub(" ", command.replace("\r", "").replace("\\\n", " ")))
    text = _protect_quoted(text).replace("\n", " ; ")
    try:
        lexer = shlex.shlex(text, posix=False, punctuation_chars=True)
        lexer.whitespace_split, lexer.commenters = True, ""
        tokens = list(lexer)
    except ValueError:
        return []
    out: list[list[str]] = [[]]
    for token in tokens:
        if token in _SEPARATORS:
            out.append([])
        else:
            out[-1].append(token)
    result = []
    for seg in out:
        for i, token in enumerate(seg):  # a redirection ends the arguments: ``> out.txt`` and ``2>&1`` are not refspecs
            if re.fullmatch(r"[<>&|]*[<>][<>&|]*", token):
                seg = seg[: i - 1] if i and seg[i - 1].isdigit() else seg[:i]
                break
        if seg:
            result.append([_unquote(t).translate(str.maketrans(_RESTORE)) for t in seg])
    return result


def _program(seg: list[str]) -> tuple[str, list[str]]:
    i = 0
    while i < len(seg) and (_ASSIGNMENT.match(seg[i]) or seg[i] in _SKIPPED):
        i += 1
    if i >= len(seg):
        return "", []
    name = re.split(r"[\\/]", seg[i])[-1].lower()
    return re.sub(r"\.(exe|cmd|bat)$", "", name), seg[i + 1:]


def _push(args: list[str], c_paths: list[str]) -> Action:
    act = Action("push", c_paths=c_paths)
    positional: list[str] = []
    repo_given, repo, i = False, "", 0
    while i < len(args):
        arg = args[i]
        if arg in ("--tags", "--follow-tags"):
            act.tags = True
            act.named_tags = act.named_tags or arg == "--tags"  # --follow-tags adds tags to what goes by default; --tags is what goes
            if arg == "--tags":
                act.every_tag = act.whole_tags = True
        elif arg in ("--all", "--mirror"):
            act.all_refs, act.tags = True, act.tags or arg == "--mirror"
            act.every_tag = act.every_tag or arg == "--mirror"
        elif arg in _PUSH_VALUE_OPTIONS:
            if arg == "--repo":
                repo_given, repo = True, args[i + 1] if i + 1 < len(args) else ""
            i += 1
        elif arg.startswith("--repo="):
            repo_given, repo = True, arg.split("=", 1)[1]
        elif not arg.startswith("-") or arg == "-":
            positional.append(arg)
        i += 1
    act.remote = repo if repo_given else (positional[0] if positional else "")  # --repo names the remote (external code review, U7)
    specs, rebuilt = iter(positional if repo_given else positional[1:]), False  # positional[0] is the remote unless --repo named it
    for spec in specs:
        if spec == "tag":  # `tag <name>` is refs/tags/<name>, anywhere among the refspecs (git push origin tag v1 main)
            next(specs, None)
            act.tags = act.named_tags = act.whole_tags = True
            continue
        src, sep, dst = spec.lstrip("+").rpartition(":")
        if dst.startswith("refs/tags/"):
            act.tags = act.named_tags = True
            if _GLOB.search(dst):  # `refs/tags/*` (or `?`, `[...]`) sends every tag it matches, judged like --tags (U7)
                act.every_tag = act.whole_tags = True
            elif sep and src not in (dst, dst.removeprefix("refs/tags/")):
                # tag-only (F-S3-1) only when every tag goes out as it is: `HEAD:refs/tags/v1` makes the remote tag from another
                # commit, so such a push stays judged by HEAD on a trunk (code review, stop 3), and by that commit always (U7)
                rebuilt = True
                act.tag_sources.append(src)
            else:
                act.whole_tags = True
        elif dst:
            name = dst.removeprefix("refs/heads/")
            act.refs.append("HEAD" if name == "@" else name)  # `@` is HEAD (U7); a glob (refs/heads/*) is matched by the hook
            if "*" in name:  # each local branch the glob sends to a trunk is judged by the hook (external code review, U7)
                act.branch_globs.append(((src or dst).removeprefix("refs/heads/"), name))
            if sep and src and not _GLOB.search(src) and src.removeprefix("refs/heads/") not in (name, "HEAD", "@"):
                act.branch_sources.append((src, act.refs[-1]))  # `HEAD~3:main`: that commit goes to the branch, not HEAD (U7)
        else:  # `:` / `+:` pushes every matching branch, the trunk included: never tag-only (doubt review, stop 3)
            rebuilt = True
    act.named_tags = act.named_tags and not rebuilt
    return act


def _git(args: list[str]) -> Action | None:
    c_paths: list[str] = []
    i = 0
    while i < len(args) and args[i].startswith("-"):
        if args[i] == "-C" and i + 1 < len(args):
            c_paths.append(args[i + 1])
            i += 1
        elif args[i] in _GIT_VALUE_OPTIONS:
            i += 1
        i += 1
    return _push(args[i + 1:], c_paths) if i < len(args) and args[i] == "push" else None


def _gh(args: list[str]) -> Action | None:
    positional, foreign, i = [], False, 0
    while i < len(args):
        if args[i] in _GH_VALUE_OPTIONS:
            foreign = foreign or args[i] in ("-R", "--repo")
            i += 1
        elif args[i].startswith("--repo="):
            foreign = True
        elif not args[i].startswith("-"):
            positional.append(args[i])
        i += 1
    if positional[:2] == ["pr", "merge"]:
        return Action("merge", target=positional[2] if len(positional) > 2 else "", foreign=foreign)
    return Action("release", foreign=foreign) if positional[:2] == ["release", "create"] else None


def find_actions(command: str) -> list[Action]:
    """Every outward release action the command line contains (empty for an ordinary command). A ``cd``/``pushd``/``Set-Location``
    in an earlier segment aims the later ones: it is carried as a leading ``c_paths`` entry. ``popd``/``Pop-Location`` and a
    ``$``-built target make the directory unknown (``cwd_unknown``)."""
    found, moved, unknown = [], [], False
    for seg in segments(command):
        program, args = _program(seg)
        if program in _POP:
            unknown = True
            continue
        if program in _CD:
            target = next((a for a in args if not a.startswith("-")), "")
            if "$" in target or "`" in target:
                unknown = True
            elif target:
                moved.append(target)
            continue
        action = _git(args) if program == "git" else _gh(args) if program == "gh" else None
        if action:
            action.c_paths, action.cwd_unknown = [*moved, *action.c_paths], unknown
            found.append(action)
    return found
