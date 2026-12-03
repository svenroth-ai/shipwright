"""Stub `gh` and constants shared by the campaign_merge tests (G1)."""

from __future__ import annotations

import json

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "shared" / "scripts"))
import merge_readiness as mr  # noqa: E402

HEAD = "a" * 40
BLOCKED = "review blocked or did not complete"
T_RUN, T_COMMENT, T_STATUS = "2026-12-03T10:02:00Z", "2026-12-03T10:05:00Z", "2026-12-03T10:06:00Z"
BOT = {"login": "github-actions"}
REVIEW = {"author": BOT, "state": "CHANGES_REQUESTED", "submittedAt": "2026-12-03T10:05:01Z",
          "commit": {"oid": HEAD}}
COMMENT = {"body": "## Shipwright PR Review\nBlocking: X", "createdAt": T_COMMENT, "author": BOT}


def chk(name, bucket):
    return {"name": name, "state": "X", "bucket": bucket}


GREEN = [chk("test", "pass"), chk("PR Review", "pass")]
REVIEW_RED = [chk("test", "pass"), chk("PR Review", "fail")]


def fake_gh(*, required=GREEN, desc="", state="OPEN", head=HEAD, mergeable="MERGEABLE",
            behind=0, comments=(COMMENT,), reviews=(REVIEW,), rollup=(), raw=None, contexts=("test", "PR Review"), other_rules=(),
            target_url="https://github.com/o/r/actions/runs/99"):
    """`raw` maps a gh verb to a replacement reply (str) or exception."""
    raw = raw or {}

    def reply(key, value):
        if key in raw:
            if isinstance(raw[key], Exception):
                raise raw[key]
            return raw[key]
        return json.dumps(value)

    def gh(args):
        if args[:2] == ["pr", "view"]:
            return reply("view", {"state": state, "headRefOid": head, "baseRefName": "main",
                                  "mergeable": mergeable, "statusCheckRollup": list(rollup),
                                  "comments": list(comments), "reviews": list(reviews)})
        if args[:2] == ["pr", "checks"]:
            assert "--required" in args
            return reply("checks", required)
        if args[1].endswith("/status"):
            return reply("status", {"statuses": [{"context": "PR Review", "description": desc,
                                                  "updated_at": T_STATUS, "target_url": target_url}]})
        if "/compare/" in args[1]:
            return reply("compare", {"behind_by": behind})
        if "/actions/runs/" in args[1]:
            return reply("run", {"head_sha": "d" * 40, "run_started_at": T_RUN})
        if "/rules/branches/" in args[1]:
            rules = [{"type": "required_status_checks", "parameters": {
                "required_status_checks": [{"context": c} for c in contexts]}}]
            rules += [{"type": t} for t in other_rules]
            return reply("rules", [rules])   # one page, as `--paginate --slurp` returns it
        if args[1].endswith("/protection"):
            if "protection" in raw:
                return reply("protection", None)
            raise RuntimeError("gh: Branch not protected (HTTP 404)")
        raise AssertionError(args)
    return gh


def verdict(gh, ok=True):
    return mr.decide(7, HEAD, gh, attribution_ok=ok, attribution_detail="d")
