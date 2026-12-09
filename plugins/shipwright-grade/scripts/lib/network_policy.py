"""network_policy — decide whether GitHub enrichment may run, and record it.

Plan §14 D: a local path is **local-only by default**. The first consent opts
into all ``gh``/API/SARIF enrichment: ``--allow-network``, or a github.com
address typed as the target (FR-01.18/AC08). Even then, a **private** (or
unverifiable) remote **auto-disables** enrichment unless the user *also* gives
the second consent, ``--allow-network-private`` — so a private repo can never
silently leak just because the network switch was on.

One exception (FR-01.18/AC08): learning the visibility takes one question that
names ``owner/repo``. It needs the first consent only, never
``--allow-network-private``.
Only a github.com remote is ever asked about: for any other address no consent
turns enrichment on.

The policy also holds the list of what the run sent off the machine, which the
report stamps (FR-01.18/AC08): every ``gh`` request is named by
:func:`recording_gh` at the moment it is made, answered or not, and the fetch of a
web address by :meth:`NetworkPolicy.record_fetch`.

The note of an enriched run also says that the grade rests on what GitHub
nswered at that moment (FR-01.18/AC02): CI runs, pull requests and alerts move.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from gh_bridge import GhRunner, gh_json, owner_repo_from_remote


@dataclass
class NetworkPolicy:
    """The resolved enrichment decision + the provenance accumulator."""

    enabled: bool
    requested: bool
    owner: str | None
    repo: str | None
    visibility: str  # public | private | internal | unknown | local-only
    note: str
    enrichments: list[str] = field(default_factory=list)

    @property
    def slug(self) -> str:
        return f"{self.owner}/{self.repo}" if self.owner and self.repo else "?"

    def record(self, what: str) -> None:
        """Log something that left the machine, once."""
        if what not in self.enrichments:
            self.enrichments.append(what)

    def record_fetch(self, url: str) -> None:
        """List the clone of ``url`` first, and stop calling the run local-only.

        A query string or fragment is not printed: it can carry a token.
        """
        address = url.split("?", 1)[0].split("#", 1)[0]
        self.enrichments.insert(0, f"repository fetched from {address}")
        if self.note.startswith("local-only (default)"):
            # A fetched target is only left without consent when it is not on github.com.
            self.note = "no GitHub enrichment — the address is not a github.com one"
        else:
            self.note = self.note.replace("— local-only", "— no GitHub enrichment")


def _request_name(args: list[str]) -> str:
    """What a ``gh`` request asks for, in a reader's words.

    An unknown request is named by its command, so it is never left out.
    """
    head, text = args[:2], " ".join(args)
    if head == ["repo", "view"] and args[-1] == "visibility":
        return "visibility question"
    if head == ["repo", "view"] and args[-1] == "defaultBranchRef":
        return "default branch"
    if head == ["run", "list"]:
        return "CI run list"
    if head == ["run", "download"]:
        return "CI run artifacts"
    if "associatedPullRequests" in text:
        return "commit-to-pull-request links"
    if "pullRequests(" in text:
        return "merged-pull-request checks"
    if "/code-scanning/analyses?" in text:
        return "code-scanning analyses"
    if "/code-scanning/analyses/" in text:
        return "code-scanning SARIF"
    return "GitHub request: gh " + " ".join(head)


def recording_gh(gh: GhRunner, policy: NetworkPolicy) -> GhRunner:
    """``gh``, with every request listed on ``policy``.

    A request that brings nothing back is listed too. Only a missing ``gh``
    program is not: then nothing was started.
    """

    def run(args: list[str], *, timeout: int = 30):
        entry = f"{_request_name(args)} ({policy.slug})"
        try:
            result = gh(args, timeout=timeout)
        except BaseException:
            policy.record(f"{entry} (no answer)")
            raise
        if result.error != "not_found":
            policy.record(entry if result.ok else f"{entry} (no answer)")
        return result

    return run


def _local_only(note: str, *, requested: bool) -> NetworkPolicy:
    return NetworkPolicy(
        enabled=False, requested=requested, owner=None, repo=None,
        visibility="local-only", note=note)


def resolve_network_policy(
    *,
    allow_network: bool,
    allow_private: bool,
    remote_url: str,
    gh: GhRunner,
) -> NetworkPolicy:
    """Resolve the enrichment policy for a target (see module docstring)."""
    if not allow_network:
        return _local_only(
            "local-only (default) — pass --allow-network to enrich via GitHub",
            requested=False)

    parsed = owner_repo_from_remote(remote_url)
    if parsed is None:
        return _local_only(
            "network requested but no github.com remote detected — local-only",
            requested=True)
    owner, repo = parsed

    # An authorized metadata probe (the user opted into the network with
    # --allow-network): reads only the repo's visibility, never code/findings.
    # A private result auto-disables the *signal* enrichments below.
    asked = NetworkPolicy(
        enabled=False, requested=True, owner=owner, repo=repo,
        visibility="unknown", note="")
    result, data = gh_json(
        recording_gh(gh, asked),
        ["repo", "view", f"{owner}/{repo}", "--json", "visibility"])
    if result.error == "not_found":
        return _local_only(
            "network requested but the gh CLI is not available — local-only",
            requested=True)

    visibility = "unknown"
    if isinstance(data, dict) and isinstance(data.get("visibility"), str):
        visibility = data["visibility"].strip().lower()

    is_public = visibility == "public"
    if not is_public and not allow_private:
        reason = "private/internal" if visibility in ("private", "internal") else \
            "unverifiable"
        return replace(
            asked, visibility=visibility,
            note=(f"{reason} remote ({owner}/{repo}) — enrichment auto-disabled; "
                  "re-run with --allow-network-private to override"))

    return replace(
        asked, enabled=True, visibility=visibility,
        note=(f"network enrichment enabled for {owner}/{repo} ({visibility}) — "
              "the grade rests on what GitHub answered at this moment; a later run can differ"))
