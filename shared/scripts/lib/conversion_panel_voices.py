"""Asking the voices (campaign dfp-binding, unit G12): the two outside ones through the configured provider layer, the inside one from reply files.

``ask_external`` handles one candidate for one outside voice (``gpt`` or ``glm``): it checks the authorization was found, reserves the call in the ledger
(committed before it is sent), sends the fixed prompt through ``transport`` and turns the reply into a verdict or a cause (``off_schema``, ``refused``,
``late``, ``error``). A voice is asked once. The default transport calls the library legs (``external_review_default_legs``), every leg required, with
the model identity checked: the GPT voice answers as ``openai/*`` through OpenRouter or as the Codex route, the GLM voice as ``z-ai/glm*``; a
Claude leg (the Codex-driver roster) is refused. Tests pass a fake transport and never make a real provider call.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

from lib.conversion_panel_dossier import SYSTEM_PROMPT, parse_verdict, prompt
from lib.conversion_panel_record import add_answer

__all__ = ["MODEL_OK", "ask_external", "default_transport", "ingest_internal"]

MODEL_OK = {"gpt": re.compile(r"^(?:openai/.+|gpt-[\w.-]+|codex)$"), "glm": re.compile(r"^z-ai/glm[\w.-]*$")}
_TIMEOUT = 240


def default_transport(config: dict, routes: dict[str, list[str]]):
    """A transport ``(voice, system, user) -> {"status", "feedback", "route", "model", "reason"}`` over the library legs (never the command line)."""
    from lib import external_review_default_legs as legs
    from lib.external_review_routing import resolve_reviewer_model

    def send(voice: str, system: str, user: str) -> dict:
        if voice == "glm":
            reply = legs.review_openrouter(user, "", system, "{CONTENT}", config, "glm", _TIMEOUT)
            return {**reply, "route": "openrouter", "model": _model(config, "glm", "openrouter", resolve_reviewer_model)}
        last: dict = {"status": "error", "reason": "no route of the authorization is usable"}
        for route in routes["gpt"]:   # one reservation pays for one dispatch of this code (a leg may retry inside itself): a route that is not available sends nothing, the first one that sends is the only one
            if route == "codex":
                ok, why = legs.is_codex_available()
                if not ok:
                    last = {"status": "skipped", "reason": why, "route": route, "model": ""}
                    continue
                reply = legs.review_codex(user, system, config)
            else:
                reply = legs.review_openrouter(user, "", system, "{CONTENT}", config, "openai", _TIMEOUT)
            return {**reply, "route": route, "model": _model(config, "openai", route, resolve_reviewer_model)}
        return last
    return send


def _model(config: dict, reviewer: str, route: str, resolver) -> str:
    try:
        return resolver(config, reviewer, route) or ("codex" if route == "codex" else "")
    except ValueError:
        return "codex" if route == "codex" else ""


def ask_external(rec: dict, ledger, *, voice: str, test: str, dossier: dict, transport, now, deadline: float | None = None) -> dict:
    """One outside voice, one candidate: reserve (committed), send, record. Returns the recorded entry. The raw reply is returned under ``raw`` for the caller to keep."""
    at = now()
    cand_hash = rec["candidates"][test]["dossier"]
    state = ledger.reserve(voice, test, cand_hash, at, rec["candidates"][test].get("screen") or [])
    if state != "ok":   # over budget, or already asked in an earlier attempt (a crash after the dispatch): never sent again
        return {**add_answer(rec, voice=voice, test=test, dossier=cand_hash, at=at, cause="over_budget" if state == "over_budget" else "missing"), "raw": ""}
    started = time.monotonic()
    try:
        reply = transport(voice, SYSTEM_PROMPT, prompt(dossier))
    except Exception as exc:   # a provider failure of any kind: the voice is missing, the campaign goes on
        reply = {"status": "error", "reason": f"{type(exc).__name__}"}
    route, model, raw = str(reply.get("route") or ""), str(reply.get("model") or ""), reply.get("feedback") or ""
    if reply.get("status") != "success":
        return {**add_answer(rec, voice=voice, test=test, dossier=cand_hash, at=at, route=route, model=model, cause="refused" if reply.get("status") == "skipped" else "error"), "raw": raw}
    if not MODEL_OK[voice].match(model):
        return {**add_answer(rec, voice=voice, test=test, dossier=cand_hash, at=at, route=route, model=model, cause="refused"), "raw": raw}
    if deadline is not None and time.monotonic() - started > deadline:
        return {**add_answer(rec, voice=voice, test=test, dossier=cand_hash, at=at, route=route, model=model, cause="late"), "raw": raw}
    verdict, _why = parse_verdict(raw)
    entry = add_answer(rec, voice=voice, test=test, dossier=cand_hash, at=at, route=route, model=model, verdict=verdict, cause=None if verdict else "off_schema")
    return {**entry, "raw": raw}


def ingest_internal(rec: dict, replies: Path, now) -> list[dict]:
    """The inside voice: one reply file ``<T-nn>.<dossier digest>.json`` per candidate in ``replies`` (the text the ``panel-voice`` agent returned). A missing file is ``missing``."""
    out = []
    for tid, cand in sorted(rec["candidates"].items()):
        if not cand.get("eligible") or any(a["voice"] == "internal" and a["test"] == tid for a in rec["answers"]):
            continue
        path = replies / f"{cand['id']}.{cand['dossier'][:16]}.json"   # the name carries the dossier: a reply made for another dossier is never found
        text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None
        verdict, _why = parse_verdict(text) if text is not None else (None, "")
        cause = None if verdict else ("off_schema" if text is not None else "missing")
        out.append({**add_answer(rec, voice="internal", test=tid, dossier=cand["dossier"], at=now(), route="agent", model="panel-voice", verdict=verdict, cause=cause),
                    "raw": text or ""})
    return out


def raw_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def keep_raw(raw_dir: Path, entry: dict, cand_id: str) -> None:
    """The hash of the raw reply stays beside the campaign (gitignored), never in the committed record."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    line = {"voice": entry["voice"], "test": entry["test"], "id": cand_id, "raw_sha256": raw_hash(entry.get("raw", ""))}
    with (raw_dir / "raw_hashes.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(line) + "\n")
