#!/usr/bin/env bash
# PreToolUse hook: Block dangerous commands.
#
# Reads JSON payload from stdin, checks a Bash or PowerShell command for
# dangerous patterns. A PowerShell command is rewritten to POSIX spellings first
# (powershell_guard.py, which also judges recursive Remove-Item of a drive, root
# or home folder), so the checks below read both.
# Exit 0 = allow, Exit 2 = block (soft block with message).
#
# Blocked patterns:
#   - git push with a real force flag aimed at main/master (or, with no branch
#     named, at the checked-out branch) — see force_push_guard.py
#   - git reset --hard and --no-verify — see git_bypass_guard.py (a project may
#     switch this one off)
#   - rm -rf / (root deletion)
#   - DROP DATABASE (raw SQL execution)

set -euo pipefail

# Resolve a working Python interpreter. On Windows `python3` is frequently the
# Microsoft Store App-Execution-Alias stub: it prints "Python was not found"
# and exits non-zero without running anything. Probe each candidate by
# actually executing it so the stub is rejected.
_resolve_python() {
    local candidate
    for candidate in python3 python py; do
        if command -v "$candidate" >/dev/null 2>&1 \
           && "$candidate" -c "import sys" >/dev/null 2>&1; then
            printf '%s\n' "$candidate"
            return 0
        fi
    done
    # Last candidate, only reached when none of the above runs: a machine whose
    # only Python is the one uv manages (usual on Windows).
    if command -v uv >/dev/null 2>&1; then
        candidate=$(uv python find --no-project '>=3.9' 2>/dev/null | tr -d '\r') || candidate=""
        if [ -n "$candidate" ] && "$candidate" -c "import sys" >/dev/null 2>&1; then
            printf '%s\n' "$candidate"
            return 0
        fi
    fi
    return 1
}
# No interpreter is NOT a reason to allow: the checks below degrade to the
# coarse grep forms (they never needed Python), so a missing interpreter can
# never silently switch the guards off.
PYTHON=$(_resolve_python) || PYTHON=""

# Read the tool input from stdin
INPUT=$(cat)

# Extract the command from the JSON payload
# Interpreter-free extraction (portable ERE): keeps JSON escapes, which is fine
# for grep; \n and \t become spaces so a multi-line command stays one string.
_extract_with_sed() {
    printf '%s' "$INPUT" \
        | sed -nE 's/.*"command"[[:space:]]*:[[:space:]]*"(([^"\\]|\\.)*)".*/\1/p' \
        | head -1 | sed -E 's/\\[nt]/ /g' | tr -d '\r'
}

COMMAND=""
if [ -n "$PYTHON" ]; then
    COMMAND=$(echo "$INPUT" | "$PYTHON" -c "
import json, sys
try:
    # Bytes in/out: the locale code page (cp1252 on Windows) cannot encode
    # every character, which would otherwise blank the command and allow it.
    data = json.load(sys.stdin.buffer)
    # PreToolUse payload has tool_input.command for Bash
    cmd = data.get('tool_input', {}).get('command', '')
    sys.stdout.buffer.write((cmd + '\n').encode('utf-8', 'replace'))
except Exception:
    print('')
" 2>/dev/null | tr -d '\r' || echo "")
fi
# Empty: no interpreter, or its extractor failed on this payload. Try sed before
# concluding there is no command — only both finding nothing means allow.
if [ -z "$COMMAND" ]; then
    COMMAND=$(_extract_with_sed || echo "")
fi

if [ -z "$COMMAND" ]; then
    exit 0  # No command found, allow
fi

# Exit 2 shows stderr to the assistant; stdout keeps the hook JSON shape.
_block() {
    echo "$1" >&2 || true
    printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","additionalContext":"%s"}}\n' "$1"
    exit 2
}

GUARD_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

# 0. PowerShell. CHECKED is what every check below reads.
CHECKED="$COMMAND"
IS_PS=0
if grep -qE '"tool_name"[[:space:]]*:[[:space:]]*"PowerShell"' <<<"$INPUT"; then
    IS_PS=1
    PS_RC=127
    REWRITTEN=""
    if [ -n "$PYTHON" ] && [ -f "$GUARD_DIR/powershell_guard.py" ]; then
        PS_RC=0
        REWRITTEN=$(printf '%s' "$INPUT" | "$PYTHON" "$GUARD_DIR/powershell_guard.py" 2>/dev/null | tr -d '\r') || PS_RC=$?
    fi
    DELETE_MSG="BLOCKED [never-recursive-delete-root]: recursive delete of a drive, root or home folder is not allowed."
    if [ "$PS_RC" -eq 3 ]; then
        _block "$DELETE_MSG"
    elif [ "$PS_RC" -eq 0 ]; then  # empty: nothing runs (a comment)
        CHECKED="$REWRITTEN"
    else
        # Coarse: join backtick continuations, open up script blocks.
        CHECKED=$(printf '%s\n' "$COMMAND" \
            | awk '{ if (sub(/`[ \t]*$/, " ")) printf "%s", $0; else print }' | tr '`{}' '   ') \
            || CHECKED="$COMMAND"
        ROOT='((~|\$\{?home\}?|\$env:userprofile|\$env:systemdrive|[a-z]:)[\\/]*|[\\/]+)\*?'
        if grep -qiE '(^|[^a-z-])(remove-item|rm|ri|del|erase|rd|rmdir)[[:space:]].*-r' <<<"$CHECKED" \
           && grep -qiE "(^|[[:space:],\"'])${ROOT}([[:space:],;\"')]|\$)" <<<"$CHECKED"; then
            _block "$DELETE_MSG"
        fi
        WHY="PowerShell reader unavailable"
        [ "$PS_RC" -eq 4 ] && WHY="PowerShell command not readable"
        echo "validate_command: $WHY, used the coarse fallback check" >&2 || true
    fi
fi

# Check for dangerous patterns
# 1. force-push to main/master (allowed on feature branches). The precise
#    inspection lives in force_push_guard.py (unit-testable): exit 3 = block,
#    0 = allow. Anything else (no interpreter, missing/crashed guard, exit 4
#    "cannot decide") degrades to a deliberately coarse, over-blocking check — a
#    push, a force flag (-f cluster, --force, +refspec) and the word main/master
#    anywhere in the string — so a broken guard produces a false alarm rather
#    than a silent pass.
GUARD_RC=127
if [ -n "$PYTHON" ] && [ -f "$GUARD_DIR/force_push_guard.py" ]; then
    GUARD_RC=0
    printf '%s' "$CHECKED" | "$PYTHON" "$GUARD_DIR/force_push_guard.py" 2>/dev/null || GUARD_RC=$?
fi
if [ "$GUARD_RC" -ne 0 ] && [ "$GUARD_RC" -ne 3 ]; then
    GUARD_RC=0
    if echo "$CHECKED" | grep -qE 'git\b.*\bpush\b' \
       && echo "$CHECKED" | grep -qE '([[:space:]]-[A-Za-z]*f|--force|[[:space:]:]\+)' \
       && echo "$CHECKED" | grep -qE '[[:space:]:+/](main|master)\b'; then
        GUARD_RC=3
    fi
    echo "validate_command: force-push guard unavailable, used the coarse fallback check" >&2 || true
fi
if [ "$GUARD_RC" -eq 3 ]; then
    _block "BLOCKED: git push --force to main/master is not allowed."
fi

# 1b. git reset --hard and --no-verify: git_bypass_guard.py (exit 3 = block with
#     the rule id, 0 = allow, also when the project switched the guard off).
#     Anything else degrades to a coarse check that over-blocks within ONE
#     simple command and does not see the off switch.

# One simple command per line: ; & | and newlines separate only outside quotes.
# Without an interpreter the command is re-read from the payload, because the
# sed extractor above joins its lines; its JSON escapes are decoded here.
_simple_commands() {
    local raw="$CHECKED" json=0
    if [ -z "$PYTHON" ] && [ "$IS_PS" -eq 0 ]; then
        raw=$(printf '%s' "$INPUT" \
            | sed -nE 's/.*"command"[[:space:]]*:[[:space:]]*"(([^"\\]|\\.)*)".*/\1/p' | head -1)
        json=1
    fi
    printf '%s\n' "$raw" | awk -v json="$json" '
        { text = text (NR > 1 ? "\n" : "") $0 }
        END {
            if (json) {
                gsub(/\\\\/, "\001", text); gsub(/\\n/, "\n", text)
                gsub(/\\[tr]/, " ", text); gsub(/\\"/, "\"", text); gsub(/\001/, "\\", text)
            }
            n = split(text, ch, ""); quote = ""; out = ""
            for (i = 1; i <= n; i++) {
                c = ch[i]
                if (c == "\\" && quote != "\047" && i < n) {
                    i++
                    printf "%s", (ch[i] == "\n" ? " " : c ch[i])
                    continue
                }
                if (quote == "") {
                    if (c == "\"" || c == "\047") quote = c
                    else if (c == ";" || c == "&" || c == "|") c = "\n"
                } else if (c == quote) quote = ""
                else if (c == "\n" || c == ";" || c == "&" || c == "|") c = " "
                printf "%s", c
            }
            printf "\n"
        }'
}
BYPASS_RC=127
BYPASS_MSG=""
if [ -n "$PYTHON" ] && [ -f "$GUARD_DIR/git_bypass_guard.py" ]; then
    BYPASS_RC=0
    BYPASS_MSG=$(printf '%s' "$CHECKED" | "$PYTHON" "$GUARD_DIR/git_bypass_guard.py" 2>/dev/null | tr -d '\r') || BYPASS_RC=$?
fi
if [ "$BYPASS_RC" -ne 0 ] && [ "$BYPASS_RC" -ne 3 ]; then
    BYPASS_RC=0
    # No awk: judge the whole string, which over-blocks and never passes more.
    SIMPLE=$(_simple_commands 2>/dev/null) || SIMPLE="$CHECKED"
    SQ="'"
    Q="[\"$SQ]?"
    VAL="(\"[^\"]*\"|$SQ[^$SQ]*$SQ|[^[:space:]]+)"
    # git, its own options, then the subcommand: "am" in a log filter is not one
    GIT="git(\\.exe)?$Q([[:space:]]+(-[Cc][[:space:]]+$VAL|--(git-dir|work-tree|namespace)[[:space:]]+$VAL|-[^[:space:]]+))*[[:space:]]+$Q"
    ARG="$Q([[:space:]].*)?[[:space:]]$Q"  # ... any later argument
    END="([[:space:]\"$SQ)]|\$)"
    if grep -qE -- "${GIT}reset${ARG}--ha" <<<"$SIMPLE"; then
        BYPASS_RC=3
        BYPASS_MSG="BLOCKED [never-reset-hard]: git reset --hard (coarse check, the precise guard could not run)."
    elif grep -qE -- "${GIT}(commit|merge|pull|push|rebase|am)${ARG}--no-veri|${GIT}(commit|am)${ARG}-[A-Za-z]*n[A-Za-z]*${END}" <<<"$SIMPLE"; then
        BYPASS_RC=3
        BYPASS_MSG="BLOCKED [never-no-verify]: skipping git hooks (coarse check, the precise guard could not run)."
    fi
    echo "validate_command: git bypass guard unavailable, used the coarse fallback check" >&2 || true
fi
if [ "$BYPASS_RC" -eq 3 ]; then
    _block "$BYPASS_MSG"
fi

# 2. rm -rf with root or home
if echo "$CHECKED" | grep -qE 'rm\s+-rf\s+(/|~|\$HOME)'; then
    _block "BLOCKED: rm -rf on root/home directory is not allowed."
fi

# 3. DROP DATABASE
if echo "$CHECKED" | grep -qiE 'DROP\s+DATABASE'; then
    _block "BLOCKED: DROP DATABASE detected. This requires manual execution."
fi

exit 0
