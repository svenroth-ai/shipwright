"""Safe failure detail for a nonzero ``claude -p`` exit (Opus review leg)."""

import json
import re

_SAFE_ERROR_FIELDS = ("subtype", "stop_reason", "terminal_reason")
_TOKEN = re.compile(r"[A-Za-z0-9_.:-]{1,64}")  # enum-shaped values only, never prose


def _safe_value(key: str, value) -> str | None:
    if key == "is_error":
        return str(value) if isinstance(value, bool) else None
    return value if isinstance(value, str) and _TOKEN.fullmatch(value) else None


def exit_detail(proc) -> str:
    """Safe failure detail for a nonzero exit: enum-shaped values of the allowlisted
    fields in the JSON result on stdout (never ``result`` text, transcripts or
    free text smuggled into an allowed field), else the last stderr line."""
    try:
        payload = json.loads(proc.stdout or "")
    except ValueError:
        payload = None
    if isinstance(payload, dict):
        fields = [f"{k}={v}" for k in (*_SAFE_ERROR_FIELDS, "is_error")
                  if (v := _safe_value(k, payload.get(k))) is not None]
        if fields:
            return ", ".join(fields)
    return next((ln for ln in reversed((proc.stderr or "").splitlines()) if ln.strip()), "")[:500]
