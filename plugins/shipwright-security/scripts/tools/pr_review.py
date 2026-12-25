#!/usr/bin/env python3
"""Tier-3 PR reviewer — OpenRouter-backed code review for a single PR.

Invoked by `.github/workflows/pr-review-run.yml` (stage 2 of the two-stage
review, FR-01.17) whenever the trusted tier decision requires it. A
`skip-pr-review` waiver works only with a trusted GitHub approval for the exact
PR head and a schema-valid review record whose internal passes are complete;
labels, authorship, and a manual look alone do not waive this gate. The tier filter lives in stage 2's default-branch
code and reads the PR API data plus the review record at the trusted head SHA.
Stage 1 runs from the PR head and is never trusted. See B4.5 in
`Spec/early-access-readiness-plan.md`.

Steps: fetch the PR diff (`gh pr diff`; git above 300 files) → load system+user prompts → POST to
OpenRouter (`/chat/completions`, strict JSON) → parse the decision → post a
rendered comment + (best-effort) review state → exit per decision.

Usage: pr_review.py --pr-number N --repo owner/repo --prompt-dir shared/prompts/pr_reviewer

Local preflight (PREFLIGHT ONLY, never a waiver — see `pr_review_local`):
    pr_review.py --base origin/main --prompt-dir shared/prompts/pr_reviewer
    pr_review.py --diff-file some.diff --prompt-dir shared/prompts/pr_reviewer

Environment:
    OPENROUTER_API_KEY          required — OpenRouter credential (never logged)
    SHIPWRIGHT_PR_REVIEW_MODEL  optional — model id (default below)
    GH_TOKEN / GITHUB_TOKEN     CI mode only — used by the `gh` CLI for diff + comment + review

Exit codes:
    0  decision approve | comment
    1  block — also when nothing/not everything was reviewed (fails closed)
    2  error (no key, OpenRouter down, JSON parse failure, unknown decision)
    3  usage — local preflight only, a malformed --base/--diff-file combination
"""

from __future__ import annotations

import argparse
import io
import os
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = SCRIPT_DIR.parent.parent
sys.path.insert(0, str(PLUGIN_ROOT / "scripts" / "lib"))

# Pure review-logic helpers live in the lib module (no network / no subprocess)
# so this tool stays small and the logic is unit-testable. Re-exposed here so
# `pr_review.<symbol>` keeps working for callers and tests.
from pr_review_lib import (  # noqa: E402
    EXIT_BLOCK, EXIT_ERROR, EXIT_OK, EXIT_USAGE, MAX_DIFF_CHARS, _redact,
    build_messages, build_pr_meta, decision_to_exit, filter_generated_paths,
    load_prompts, nothing_reviewed_summary, parse_review_response,
    render_comment, safe_path, truncate_diff,
)
from pr_review_diff_filter import count_sections  # noqa: E402
# Clearing this reviewer's own superseded verdicts — the policy lives there.
from pr_review_dismiss import (  # noqa: E402
    dismiss_own_stale_verdicts, new_nonce, read_reviewed_head, stamp_review_body,
)
# The two I/O boundaries each own a module — `gh` subprocess and OpenRouter HTTP.
# Re-exported here so existing call sites and their monkeypatch targets
# (`pr_review.fetch_pr_diff`, `pr_review.call_openrouter`, ...) are unchanged.
from pr_review_gh import (  # noqa: E402
    fetch_pr_diff,
    post_pr_comment,
    post_pr_review_state,
)
from pr_review_openrouter import (  # noqa: E402
    DEEPSEEK_MODEL, DEFAULT_MODEL, DEFAULT_TIMEOUT, GLM_MODEL, HAIKU_MODEL,
    LUNA_MODEL, OPENROUTER_URL, call_openrouter,
)
# The one place this tool reaches into shared/scripts/lib — see the module
# docstring for why it isn't wired inside pr_review_openrouter.py instead.
from pr_review_model_policy import (  # noqa: E402
    DeepSeekRoutingPolicyError, GlmRoutingPolicyError, resolve_extra_body,
)
from pr_review_verdict import (  # noqa: E402
    finish_decision, handle_empty_diff, handle_truncated_diff, post_verdict,
)
# Local-preflight (`--base`/`--diff-file`) diff source + no-side-effect verdict
# reporting. See that module's docstring for the "preflight, never a waiver" contract.
from pr_review_local import (  # noqa: E402
    build_local_diff, log_files_sent, post_local_result, read_diff_file, resolve_diff_mode,
)

# The re-export surface: every name a caller or test is entitled to reach
# through `pr_review.<symbol>`. Kept complete on purpose — a name that is
# imported above but missing here reads as private while tests patch it.
__all__ = [
    "EXIT_BLOCK", "EXIT_ERROR", "EXIT_OK", "MAX_DIFF_CHARS", "_redact",
    "build_messages", "build_pr_meta", "count_sections", "decision_to_exit",
    "dismiss_own_stale_verdicts", "fetch_pr_diff", "filter_generated_paths",
    "load_prompts", "new_nonce", "nothing_reviewed_summary",
    "parse_review_response", "post_pr_comment", "post_pr_review_state",
    "read_reviewed_head", "render_comment", "safe_path", "stamp_review_body", "truncate_diff",
    "call_openrouter", "DEEPSEEK_MODEL", "DEFAULT_MODEL", "DEFAULT_TIMEOUT", "GLM_MODEL",
    "HAIKU_MODEL", "LUNA_MODEL", "OPENROUTER_URL", "DeepSeekRoutingPolicyError", "GlmRoutingPolicyError",
    "resolve_extra_body", "post_verdict", "finish_decision", "EXIT_USAGE",
    "build_local_diff", "log_files_sent", "post_local_result", "read_diff_file",
    "resolve_diff_mode", "handle_empty_diff", "handle_truncated_diff"]


def _fix_windows_encoding() -> None:
    if sys.platform == "win32":
        try:
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
            sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def _post_verdict(args, api_key: str, body: str, decision: str, summary: str, nonce: str) -> bool:
    """Binds `post_verdict` to THIS module's poster names — see that
    function's docstring for why they're passed rather than imported there."""
    return post_verdict(args.pr_number, args.repo, api_key, body, decision, summary, nonce,
                        post_comment_fn=post_pr_comment, post_review_state_fn=post_pr_review_state)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Tier-3 OpenRouter PR reviewer")
    parser.add_argument("--pr-number", type=int, default=None, help="PR number to review (CI mode)")
    parser.add_argument("--repo", default=None, help="owner/repo slug (CI mode)")
    parser.add_argument("--base", default=None,
                        help="Local preflight: review the merge-base diff against this ref "
                             "instead of a pushed PR (see pr_review_local)")
    parser.add_argument("--diff-file", type=Path, default=None,
                        help="Local preflight: review a pre-built diff file instead of --base. "
                             "Sent to the model verbatim — never a file that may hold a secret")
    parser.add_argument("--project-root", type=Path, default=Path("."),
                        help="Repo root --base resolves its merge-base diff against")
    parser.add_argument("--prompt-dir", default="shared/prompts/pr_reviewer",
                        help="Directory holding the `system` and `user` prompt files")
    # One default, defined with the transport it belongs to (pr_review_openrouter).
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT,
                        help="OpenRouter timeout (seconds)")
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        # argparse's own error() also exits 2 (bad flag/value) — remap to
        # EXIT_USAGE so F11's exit-2-is-advisory rule can't swallow a CLI
        # wiring bug (code review, 2026-09-12); exit 0 is --help, untouched.
        if e.code == 0:
            raise
        return EXIT_USAGE

    local_mode, mode_error = resolve_diff_mode(args.pr_number, args.repo, args.base, args.diff_file)
    if mode_error:
        # EXIT_USAGE, never EXIT_ERROR: F11 treats EXIT_ERROR as "reviewer
        # infra unavailable, advisory-only" — a misconfigured invocation must
        # never be silently swallowed as that (external review, 2026-09-12).
        print(f"[pr_review] {mode_error}", file=sys.stderr)
        return EXIT_USAGE

    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        print("[pr_review] OPENROUTER_API_KEY is not set — cannot review.", file=sys.stderr)
        return EXIT_ERROR
    model = os.environ.get("SHIPWRIGHT_PR_REVIEW_MODEL", DEFAULT_MODEL)
    # Resolved BEFORE anything else network-bound: for a model outside the deepseek/ or
    # z-ai/ namespaces this never touches shared/config/external_review.json (see
    # pr_review_model_policy). DEFAULT_MODEL is Haiku 5.5 (anthropic/), so on the everyday path
    # this returns {} without touching that config — the config load, and the fail-closed
    # guarantee below, matter on the DeepSeek/GLM operator-override paths, where a
    # missing/malformed routing block must still fail this REQUIRED gate closed, before
    # the diff is even fetched.
    try:
        extra_body = resolve_extra_body(model)
    except Exception as e:  # noqa: BLE001 — broad ON PURPOSE (ADR-045: shared/scripts/lib
        # loads both top-level and as a package, so a narrower except naming
        # DeepSeekRoutingPolicyError/GlmRoutingPolicyError could miss an
        # `is`-distinct instance of one of those classes and escape unredacted);
        # type name keeps a code bug diagnosable without naming a specific vendor
        # that may not be the one actually misconfigured.
        print(_redact(
            f"[pr_review] reviewer misconfigured (ZDR routing policy) — "
            f"not your change: {type(e).__name__}: {e}", api_key), file=sys.stderr)
        return EXIT_ERROR
    # Minted before the first post, because EVERY posting path stamps it. Local
    # mode never posts, so it never needs one (see pr_review_local docstring).
    nonce = "" if local_mode else new_nonce()
    # Model-facing pr_meta placeholders — local mode has no real PR to name.
    meta_repo = f"local:{args.base or args.diff_file}" if local_mode else args.repo
    meta_pr_number = 0 if local_mode else args.pr_number

    try:
        system_prompt, user_prompt = load_prompts(args.prompt_dir)
    except OSError as e:
        print(_redact(f"[pr_review] failed to read prompt dir: {e}", api_key), file=sys.stderr)
        return EXIT_ERROR

    # The head as it stands just before the diff is read. A review's own
    # `commit_id` is stamped when it is SUBMITTED, so it cannot say what was
    # actually reviewed — and the cleanup below needs exactly that. Local mode
    # never dismisses anything, so it has no reviewed head to track.
    reviewed_sha = "" if local_mode else read_reviewed_head(args.pr_number, args.repo)

    try:
        if args.diff_file:
            diff = read_diff_file(args.diff_file)
        elif local_mode:
            diff, diff_error = build_local_diff(args.project_root, args.base)
            if diff_error:
                # EXIT_USAGE: a bad --base/--project-root is local config,
                # not infra — exit-2-is-advisory must not skip it (external
                # review, 2026-09-12).
                print(_redact(f"[pr_review] {diff_error}", api_key), file=sys.stderr)
                return EXIT_USAGE
        else:
            diff = fetch_pr_diff(args.pr_number, args.repo)
    except Exception as e:  # noqa: BLE001 — subprocess / runtime errors are varied
        print(_redact(f"[pr_review] failed to fetch diff: {e}", api_key), file=sys.stderr)
        # Same reasoning: local misconfig -> EXIT_USAGE; CI's `gh` transport
        # failure stays EXIT_ERROR, the genuinely advisory case.
        return EXIT_USAGE if local_mode else EXIT_ERROR

    # Drop producer-generated artifacts (compliance MDs, agent-docs, changelog
    # drops, state logs, prior review records — NOT dependency lockfiles, which
    # left this set in iterate-2026-07-27-pr-review-forged-boundary: on an
    # untrusted PR the lockfile is the supply-chain surface)
    # BEFORE the truncation check: they dominate a shipwright PR
    # diff (~82% of chars on PR #310) but carry no reviewable logic, so keeping
    # them would trip the size cap and fail the review closed on ordinary
    # medium+ iterates. The excluded list is surfaced to the model (pr_meta) +
    # humans (comment) — transparent, never silent. See triage trg-e1c554d9.
    diff, excluded = filter_generated_paths(diff)

    if not count_sections(diff):
        return handle_empty_diff(
            excluded, local_mode,
            post_verdict_fn=lambda body, decision, summary: _post_verdict(
                args, api_key, body, decision, summary, nonce),
            post_local_result_fn=post_local_result)

    reviewed = truncate_diff(diff)
    diff, truncated = reviewed.text, reviewed.incomplete
    missing = {"omitted": reviewed.omitted, "partial": reviewed.partial,
               "unidentified": reviewed.unidentified}
    pr_meta = build_pr_meta(meta_pr_number, meta_repo, truncated, excluded, **missing)
    try:
        messages = build_messages(system_prompt, user_prompt, diff, pr_meta)
    except ValueError as e:
        # A template that lost a placeholder. Mapped like every other boundary
        # in main() — redacted, EXIT_ERROR — rather than escaping as a raw
        # traceback that happens to exit non-zero.
        print(_redact(f"[pr_review] {e}", api_key), file=sys.stderr)
        return EXIT_ERROR

    est_tokens = (len(system_prompt) + len(user_prompt) + len(diff)) // 4
    subject = "LOCAL PREFLIGHT diff" if local_mode else f"PR #{args.pr_number}"
    print(
        f"[pr_review] reviewing {subject} with {model} "
        f"(~{est_tokens} input tokens, truncated={truncated}, "
        f"generated-excluded={len(excluded)})",
        file=sys.stderr,
    )
    if local_mode:
        log_files_sent(diff)

    try:
        raw = call_openrouter(api_key, model, messages, args.timeout, extra_body=extra_body)
    except Exception as e:  # noqa: BLE001 — any transport/shape failure is a non-blocking error
        print(_redact(f"[pr_review] OpenRouter call failed: {e}", api_key), file=sys.stderr)
        return EXIT_ERROR

    try:
        review = parse_review_response(raw)
    except ValueError as e:
        print(
            _redact(f"[pr_review] could not parse review JSON: {e}\n--- raw response ---\n{raw}", api_key),
            file=sys.stderr,
        )
        return EXIT_ERROR

    decision = str(review.get("decision", ""))
    # A truncated diff is a PARTIAL review — never trust it, fail closed
    # instead (see `handle_truncated_diff`'s docstring for the full rationale
    # and the required-gate waiver path).
    effective_decision = "block" if truncated else decision
    body = render_comment(
        review, model=model, truncated=truncated, excluded_generated=excluded, **missing)

    state_posted = True if local_mode else _post_verdict(
        args, api_key, body, effective_decision, str(review.get("summary", "")), nonce)

    if truncated:
        return handle_truncated_diff(reviewed, local_mode, review, body,
                                     post_local_result_fn=post_local_result)

    exit_code = decision_to_exit(decision)
    if local_mode:
        return post_local_result(decision, exit_code, review, body)
    return finish_decision(args.pr_number, args.repo, api_key, decision, exit_code, review,
                           nonce=nonce, reviewed_sha=reviewed_sha, state_posted=state_posted,
                           dismiss_fn=dismiss_own_stale_verdicts)


if __name__ == "__main__":
    _fix_windows_encoding()
    sys.exit(main())
