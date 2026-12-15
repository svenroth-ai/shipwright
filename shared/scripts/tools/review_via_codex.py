# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.18"]
# ///
"""CLI entry point for the Codex-CLI internal-review transport.

The AC1 dispatch target: a driving harness that cannot spawn an independent
Agent-tool subagent (Codex CLI itself — a Claude Code session redirected via
Codextender keeps the Agent tool and spawns normally) runs this instead of `Task(...)` for one review
role. Wraps `lib.codex_review_transport.run_codex_review` — reads the
reviewer agent's `.md` file plus its review subject (`--spec-file` always;
Git diff from pinned commits for an iterate cascade, `--diff-file` for an
unpinned review, `--plan-file` for plan_review), builds the
transport prompt (frontmatter stripped, subject + addendum + injection
boundary appended), runs `codex exec`, and prints the result as one JSON
line on stdout. Every failure mode, including an unreadable input file,
prints `{"status": "error", ...}` rather than a traceback.

The Codex reviewer model is resolved by `run_codex_review` itself (see
`lib.codex_review_model_resolution`): `--codex-model` (this run only) beats
this role's `SHIPWRIGHT_CODEX_REVIEW_MODEL` / `SHIPWRIGHT_CODEX_PLAN_REVIEW_MODEL`
session env var, which beats `shipwright_model_config.json`'s `codex_review`
(spec/code/doubt) or `codex_plan_review` (plan_review) key at
`--worktree-root`'s MAIN repo root, which beats
`codex_review_transport.CODEX_REVIEW_MODEL`. Every result returned by
`run_codex_review` itself — `completed` or `error` — carries the effective
model under `"model"`; a usage error caught by THIS module (an unreadable
input file) is reported by `_emit_error` below instead, which carries no
`"model"` key since no attempt was made.

On `status: "completed"`, `canonical_path` is the already schema-validated
payload file and `transport_note` is ready for `--transport-note` verbatim
(names effort/sandbox too, for `spec`/`code`/`doubt`). For `--role
spec|code|doubt`, pass `canonical_path` to `record_review_pass.py record
--from <role>-reviewer --payload-file <canonical_path> --transport codex
--transport-note "<transport_note>"` (no `--model-tier` — the row carries no
legal Claude tier). For `--role plan_review`, there is no `--from` adapter
(`plan_internal` is a metadata-only row) — read `canonical_path` directly and
write its `findings`/`summary` into `plan.md`'s own `## Internal Plan
Review` section instead. `--role architecture_internal` is the same shape
(metadata-only `architecture_internal` row, own canonical basename
`architecture_internal_reply.json`) but takes `--brief-file` (the architecture
brief) + `--spec-file` (the sanitized spec copy) — never a plan or diff. `--claims-file` (role `spec` only) hands the reviewer the run's `ac-claims.json`; its `ac_verdicts` ride onto the `spec` row. On `status: "error"`, `reason` names the concrete
failure — either fall back to an ordinary Agent-tool spawn (then record
`--transport agent --transport-note "<reason>"`) or, when no fallback
exists, record `--status not_run --reason-code unavailable --disposition
"<reason>"`. See
`codex_review_transport.py`'s own docstring for the full design and its
Internal Plan Review findings, and `shared/prompts/codex_review_dispatch.md`
for the complete runnable procedure.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.campaign_paths import relativize_spec_path  # noqa: E402
from lib.codex_review_transport import (  # noqa: E402
    ROLE_SCHEMAS,
    CodexReviewTransportError,
    build_prompt,
    run_codex_review,
)
from lib.review_record_schema import is_safe_run_id  # noqa: E402
from lib.review_rounds import commit_descends  # noqa: E402
from lib.review_subject import campaign_review_spec_bytes, require_campaign_review_spec  # noqa: E402


#: Sections the sanitized spec copy has stripped (prepare_architecture_internal_spec.py).
_PRIOR_REVIEW_HEADINGS = ("## Internal Plan Review", "## Self-Review")

#: The spec schema requires the nullable ``ac_verdicts`` key (OpenAI strict mode), so a pass with no claims file says so.
_NO_CLAIMS = "No AC claims file was passed: ignore the AC claims sections of the instructions and set `ac_verdicts` to null."


def _emit_error(reason: str) -> int:
    print(json.dumps({"status": "error", "transport": "codex", "reason": reason}))
    return 1


def _pinned_diff(root: str, base_tip: str, reviewed: str) -> str:
    """Use the common base of the pinned target tip and reviewed commit."""
    if not all(commit_descends(root, sha, sha) for sha in (base_tip, reviewed)):
        raise ValueError("--base-tip and --reviewed-commit must be full Git commit SHAs")

    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", root, *args], check=True, capture_output=True,
                              encoding="utf-8", errors="replace", timeout=30).stdout

    bases = git("merge-base", "--all", base_tip, reviewed).splitlines()
    if len(bases) != 1:
        raise ValueError("the pinned target and review commits must have a unique merge base")
    return git("diff", "--no-ext-diff", "--no-textconv", "--no-color", "--no-renames", "--binary", bases[0], reviewed, "--")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--role", required=True, choices=sorted(ROLE_SCHEMAS))
    parser.add_argument("--worktree-root", required=True, help="passed to `codex exec --cd`")
    parser.add_argument("--agent-md", required=True,
                        help="path to the reviewer agent's .md file (frontmatter stripped here)")
    parser.add_argument("--out-dir", required=True,
                        help="the run's own evidence directory, e.g. "
                             ".shipwright/planning/iterate/<run_id>/; ignored for pinned reviews")
    run = parser.add_mutually_exclusive_group()
    run.add_argument("--run-id", help="publish a pinned standalone reply to this run's recovery directory")
    run.add_argument("--campaign-run-id", help="publish a pinned campaign reply and verify its bound spec")
    # The review subject: every agent .md this transport can drive (spec/code/
    # doubt-reviewer, opus-plan-reviewer, architecture-internal-reviewer —
    # the last takes brief + spec) documents receiving two file paths —
    # without these the child has no idea what it is reviewing (code-reviewer
    # REJECT, 2026-09-17).
    parser.add_argument("--spec-file", required=True,
                        help="the spec/section-plan file path (all five roles take this)")
    parser.add_argument("--reviewed-commit", help="full SHA of the reviewed cascade commit")
    parser.add_argument("--base-tip", help="full SHA of the target branch tip pinned for this review round")
    parser.add_argument("--diff-file", help="review subject for an unpinned cascade only")
    parser.add_argument("--plan-file", default=None,
                        help="required for --role plan_review: the plan being reviewed")
    parser.add_argument("--brief-file", default=None,
                        help="required for --role architecture_internal: the architecture brief")
    parser.add_argument("--claims-file", default=None,
                        help="--role spec only: the run's ac-claims.json (tools/ac_claims.py build); the reviewer then "
                             "answers per AC in `ac_verdicts`. Omit when no claims exist (the reply then carries null)")
    parser.add_argument("--timeout", type=float, default=None)
    parser.add_argument("--max-retries", type=int, default=None)
    # Distinctly named — never reuses `--review-model`/`--plan-review-model`
    # (the Claude-tier-literal flags `resolve_model_tier.py` exposes), since
    # a Codex model slug is a different axis entirely (see
    # `lib.model_tier_config.CODEX_KEYS`). Full precedence (this flag >
    # session env var > project config > hardcoded default) is resolved by
    # `run_codex_review` itself -- see `lib.codex_review_model_resolution`.
    parser.add_argument("--codex-model", default=None,
                        help="per-run override for the Codex reviewer model "
                             "(a Codex model slug, e.g. gpt-6.2-sol); for a "
                             "session-scoped override with no flag to thread, "
                             "set SHIPWRIGHT_CODEX_REVIEW_MODEL (spec/code/doubt) "
                             "or SHIPWRIGHT_CODEX_PLAN_REVIEW_MODEL (plan_review, architecture_internal)")
    args = parser.parse_args(argv)

    pinned = args.reviewed_commit is not None or args.base_tip is not None
    if pinned and (args.role not in {"spec", "code", "doubt"} or not args.reviewed_commit or not args.base_tip):
        return _emit_error("a pinned cascade requires --reviewed-commit and --base-tip")
    if pinned and args.diff_file is not None:
        return _emit_error("a pinned cascade generates its own diff; omit --diff-file")
    run_id = args.campaign_run_id or args.run_id
    if pinned != bool(run_id) or (run_id and not is_safe_run_id(run_id)):
        return _emit_error("pinned native reviews require a safe --run-id or --campaign-run-id; unpinned reviews take neither")
    if args.claims_file and args.role != "spec":
        return _emit_error("--claims-file is only valid for --role spec")
    if args.role == "architecture_internal":
        if not args.brief_file:
            return _emit_error("--brief-file is required for --role architecture_internal")
        context_paths = {"Architecture brief": args.brief_file, "Spec file": args.spec_file}
    elif args.role == "plan_review":
        if not args.plan_file:
            return _emit_error("--plan-file is required for --role plan_review")
        context_paths = {"Plan file": args.plan_file, "Spec file": args.spec_file}
    else:
        if not pinned and not args.diff_file:
            return _emit_error(f"--diff-file is required for unpinned --role {args.role}")
        context_paths = {} if args.campaign_run_id else {"Spec file": args.spec_file}
        if args.diff_file:
            context_paths["Diff file"] = args.diff_file
        if args.claims_file:
            context_paths["AC claims file"] = args.claims_file

    try:
        agent_markdown = Path(args.agent_md).read_text(encoding="utf-8")
        context_sections = {
            f"{label} ({path})": Path(path).read_text(encoding="utf-8")
            for label, path in context_paths.items()
        }
    except OSError as exc:
        return _emit_error(f"could not read an input file: {exc}")
    if pinned:
        try:
            context_sections["Diff from pinned Git commits"] = _pinned_diff(
                args.worktree_root, args.base_tip, args.reviewed_commit)
            if args.campaign_run_id:
                spec = require_campaign_review_spec(args.worktree_root, args.reviewed_commit, args.campaign_run_id)
                if spec != relativize_spec_path(args.spec_file):
                    return _emit_error("--spec-file does not match the committed campaign review specification")
                context_sections[f"Spec file ({spec}, pinned Git blob)"] = campaign_review_spec_bytes(
                    args.worktree_root, args.reviewed_commit, spec).decode("utf-8")
        except ValueError as exc:
            return _emit_error(str(exc))
        except (OSError, subprocess.SubprocessError):
            return _emit_error("could not generate a diff from the pinned Git commits")
    if args.role == "spec" and not args.claims_file:
        context_sections["AC claims file"] = _NO_CLAIMS
    # An empty subject (e.g. `git diff HEAD` on an all-new-file change, per
    # this repo's own recorded gotcha) is not an OSError, so it would
    # otherwise reach codex as a review of nothing — schema-valid, exit 0,
    # promoted as a real PASS over no subject (doubt-reviewer, HIGH, 2026-09-17).
    for label, content in context_sections.items():
        if not content.strip():
            return _emit_error(f"{label} is empty — nothing to review")

    if args.role == "architecture_internal":
        # Fresh-context pass: refuse the REAL iterate spec, which already carries
        # the prior-review sections the sanitized copy has stripped (doubt-reviewer).
        spec_text = context_sections[f"Spec file ({args.spec_file})"]
        leaked = [h for h in _PRIOR_REVIEW_HEADINGS if h in spec_text]
        if leaked:
            return _emit_error(
                f"--spec-file carries prior-review section(s) {leaked}; pass the sanitized copy "
                "from prepare_architecture_internal_spec.py, never the real spec"
            )

    prompt = build_prompt(agent_markdown, context_sections)
    kwargs: dict[str, float | int | str] = {}
    if args.reviewed_commit:
        kwargs["reviewed_commit"] = args.reviewed_commit
    if run_id:
        kwargs["run_id"] = run_id
    # Clamped the same way as `codex_settings()` — an unclamped `--timeout 0`
    # fires TimeoutExpired instantly, and `--max-retries -1` makes `range()`
    # empty, returning the misleading "no attempt made" placeholder instead
    # of a usage error (code-reviewer, low finding, 2026-09-17).
    if args.timeout is not None and args.timeout > 0:
        kwargs["timeout"] = args.timeout
    if args.max_retries is not None:
        kwargs["max_retries"] = max(0, args.max_retries)

    # `run_codex_review` resolves the full precedence chain itself (session
    # env var, project config, hardcoded default) whenever `model` is `None`
    # -- pass `args.codex_model` straight through, `None` and all, rather
    # than pre-resolving it here (`lib.codex_review_model_resolution`).
    try:
        result = run_codex_review(
            args.role, Path(args.worktree_root), prompt, Path(args.out_dir),
            model=args.codex_model, **kwargs)
    except CodexReviewTransportError as exc:
        # `str(exc)` never carries input bytes (see codex_review_transport.py's
        # own error-message contract) -- it already names which axis (flag /
        # env var / config / default) produced a hostile value.
        return _emit_error(str(exc))
    print(json.dumps(result))
    return 0 if result.get("status") == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())
