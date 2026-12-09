---
name: grade
description: >
  Grade any git repository against the Control Grade rubric (A–F), read-only
  and deterministic without GitHub enrichment. Projects a cold repo's git history + tests + configs into
  the same GradeInputs the compliance dashboard uses and reuses the shared
  scoring engine unchanged. Underivable dimensions render honest n/a and become
  the "what adopting Shipwright would light up" story.
  TRIGGER when: the user wants to grade a repository, score a repo's control
  posture, run /shipwright-grade, get a Control Grade for a local path or a GitHub address, or
  evaluate how traceable/tested/controlled a codebase is.
  DO NOT TRIGGER for: writing code (/shipwright-build), fixing a bug
  (/shipwright-iterate), a full compliance audit of THIS project
  (/shipwright-compliance), or deployment (/shipwright-deploy).
---

# Shipwright Grade

**Read-only Control Grade for any git repository.** Point it at a local path or a web address of a repository;
it derives what it honestly can from the repo's git history, test inventory and
config files, maps those signals onto the shared `GradeInputs`, and reuses the
same `compute_grade` engine that powers the compliance dashboard and the
certification gate. Dimensions it cannot derive render **n/a** (excluded from the
score, never faked) and are surfaced as *controls Shipwright would light up*.

> **Honest ceiling.** A cold-repo grade is a *heuristic estimate from the
> outside* — it inspects history and structure, it does not verify behaviour.
> Every heuristic grade is labelled as such.

## ⚠️ Cross-repo contract — the Command Center renders this report

**This report has an external consumer.** The Command Center WebUI
([shipwright-webui](https://github.com/svenroth-ai/shipwright-webui)) renders the
`ReportModel` graph **field-for-field** on its *"Grade your repo"* screen —
deliberately, so that screen and the downloadable HTML report cannot tell different
stories. It consumes `grade.py --format json`, which is
`json.dumps(dataclasses.asdict(model))` with the control characters stripped from every
string in it (the shape is unchanged), so **every field on `ReportModel` /
`DimensionView` / `DimensionProvenance` is on the wire**.

**A change to this shape requires a corresponding WebUI change.** A field renamed or
dropped here does *not* fail loudly over there — it renders a half-empty card, or worse,
a plausible-but-wrong one.

**Load-bearing fields** (`plugins/shipwright-grade/scripts/lib/report_model.py`):

| Field | Why the consumer cannot lose it |
|---|---|
| `dimensions[].status` (`ok`\|`gap`\|`n/a`) | Drives the **visual**. An `n/a` is drawn as *absent evidence* (a dashed track), **never** as a zero-score bar. No code path may synthesize a score for an underivable dimension. |
| `dimensions[].provenance` + `.detail` | The per-row *"how this was measured"* disclosure — the grade showing its work. |
| `network_enabled` / `network_note` / `network_enrichments` | **Exactly what left the machine.** This is the receipt for the product's *"read-only, no account"* promise and is shown verbatim. If it disappears, the WebUI loses its trust surface. |
| `honest_ceiling_note` | Rendered *above* the dimensions: it reframes a low grade as a finding about the **record**, not a verdict on the code. |
| `measurable_count`, `na_count`, `controls_shipwright_would_light[]` | The *"what adopting Shipwright would light up"* story. |
| `schema_version` | Lets the consumer detect a shape it does not understand and say so, instead of rendering nonsense. |

**Versioning (`report_model.SCHEMA_VERSION`, `major.minor`).**

- **MAJOR** — breaking: a field **removed, renamed or retyped**. The WebUI must **refuse
  to render** an unrecognised major ("report shape not recognised") rather than
  half-render it. Ship a matching WebUI change.
- **MINOR** — additive: a new field. The WebUI keeps rendering and ignores what it does
  not know, so an addition must **not** force a WebUI release — otherwise people would
  stop bumping at all.

**You are not asked to remember any of this.** `tests/test_report_model_contract.py`
diffs the emitted payload against the contract fixture **as published on `origin/main`**,
derives the bump that diff obliges, and fails until it has been performed. The published
fixture (`tests/contracts/grade-report-<version>.json`) is **frozen**: a breaking change
cannot be hidden by rewriting the pin, because the baseline is the one thing a pull
request cannot rewrite. To land a shape change: bump `SCHEMA_VERSION`, add a **new**
versioned fixture, and open the WebUI PR.

**The version is not a substitute for validation.** It is producer-controlled metadata; a
malformed payload can still claim `1.0`. The consumer validates the shape *and* checks
the version, and fails closed on an unknown major.

**This contract binds this side only.** It says what this repository publishes and how
a change to it is announced (the version semantics above) — it makes no promise about
how the receiving side behaves once it meets a version it does not recognise. Whatever
the WebUI does when it meets an unrecognised major is the receiving side's own requirement,
not a guarantee this repository makes on its behalf.

**Target resolution is part of the contract too.** `grade.py` accepts a local path **or a
remote** (cloned into a throwaway tempdir, purged after; `--no-clone` opts out).
The WebUI surfaces the clone step and its network cost explicitly — *"do not pretend a URL
is free"* — so keep that behaviour stable, or tell the WebUI. Pinned by
`tests/test_clone.py` and `tests/test_resolve_target.py`.

## How the mode is resolved

`grade.py` picks the mode from the target itself (there is no mode flag); the report
is labelled accordingly.

- **Authoritative:** a target with a healthy, current `.shipwright/` (an event log, either
  `shipwright_events.jsonl` at the root or the per-run files in `.shipwright/events/drops` and
  `.shipwright/events/archive`, **and** a traceability matrix,
  `.shipwright/compliance/traceability-matrix.md` or one of its two older names) is graded from
  its **own** records. A log kept only as `.shipwright/events.jsonl` passes the check for a
  healthy `.shipwright/`, but the reader that grades does not read it: the grade is then read
  without any event, and only when the project declares requirements (its `spec.md` tables);
  with none it is an estimate from the outside.
- **Heuristic:** every other repo, and any corrupt / partial / **stale** /
  degenerate `.shipwright/`.

What each mode computes:
[references/how-it-grades.md](references/how-it-grades.md).

## Usage

One call does the whole run (resolve or clone the target, read it, grade it,
render the report); no step of it is done by hand:

```bash
# Thin CLI wrapper over the core library; --project brings the plugin's own packages:
uv run --project "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/tools/grade.py" <path-or-url> [--format <format>] [--allow-network] [--allow-network-private] [--no-clone]
```

The script is called by its plugin path, so the command runs in the folder the session is in, the project to grade, and not in the plugin folder. Always give the target: `.` is that project, a relative path is read from that folder, and an absolute path or an address also works. A GitHub repository is fetched only from an address written in full, `https://github.com/owner/repo` or an ssh form; the short form `owner/repo` is not accepted. An input shaped `name/name` for which no such folder exists stops with an error that says the path does not exist where the command runs and that a web address must be written in full, and nothing is fetched. When the command stops with that error, report it and ask the user for the full address; never build an address from the name yourself, because an address you build is not the user's own first consent.

Exit codes: `0` report printed; `2` wrong arguments, or the target cannot be used
(missing path, not a git repository, address refused, clone failed or too large);
`3` scoring engine unavailable. The reason is on stderr; any other code is a crash.

`<format>` is `terminal`, `markdown`, `json` or `html`:

- `--format terminal` (default) prints a compact A–F card with the top reasons.
- `--format markdown` emits the same view-model as Markdown.
- `--format json` emits the typed report view-model for tooling, carrying a
  `schema_version` (`major.minor`) so a consumer can detect a shape it does not
  understand. The stability of that shape is *enforced*, not merely asserted — see
  **Cross-repo contract** above.
- `--format html` emits a single **self-contained** report (inline CSS, zero
  external requests, restrictive meta CSP, theme-aware) to stdout — the
  lead-magnet artifact. Redirect it: `… --format html > report.html`. Every
  repo-derived string is HTML-escaped and control/bidi-stripped (it renders
  untrusted input), so the report is inert by construction.
- `--allow-network` is the **first consent**: it opts into GitHub enrichment for a
  **github.com** remote. It is already on by default for a web address
  target (**a github.com address typed as the target counts as that consent**), so
  the flag is only needed for a **local path**.
  Enrichment **auto-disables on a private / unverifiable remote** unless you also
  give the second consent, `--allow-network-private` (alone enough for such a
  typed address). The report lists what the run sent off the machine: the fetch of
  an address and every GitHub request, also one that brought nothing back.

## Targets and what leaves the machine

- **Local path or URL.** `open_target()` (over the `resolve_target` seam) grades what
  the commit of a local git directory holds (a throwaway copy: uncommitted and
  untracked files do not count), or **clones a remote** (a full address: `https://…`,
  `ssh://git@host/owner/repo` or `git@host:owner/repo`; never a bare `owner/repo`) into a throwaway tempdir that is purged even on
  a crash — every commit but only one commit's files, single-branch, no-submodule, time- and size-capped, list-arg
  (injection-safe). `--no-clone` forbids cloning.
- **Local path → local-only by default; a github.com URL → network-on by default.**
  A **local path** never leaves the machine without an explicit `--allow-network`
  (privacy-first — even a local repo with a public GitHub remote stays local-only).
  A **github.com web address** target is fetched from github.com anyway —
  its identity is already sent there to clone it — so GitHub enrichment (CI-JUnit
  pass-ratio, Scorecard check-runs, code-scanning SARIF, reviewed-PR provenance)
  defaults **on** for it. A **github.com address typed as the target is the first
  consent**: for a private one, `--allow-network-private` alone is then enough. A
  **GitHub Enterprise / other host** is never enriched, with
  or without a flag: only a github.com remote is asked about, so another server's
  owner and name never reach github.com and a same-named repository there cannot
  enter the grade. A **private /
  unverifiable** remote still auto-disables enrichment unless you pass
  `--allow-network-private`, and when `gh` is unavailable/unauthed the grade falls
  back to the honest local projection — never a false `F`. Without enrichment the
  network-only dimensions render `n/a`. Learning whether a remote is public takes
  **one question to github.com** when enrichment is requested for a github.com remote: it names owner and
  repository and asks only for the visibility, and it is sent without
  `--allow-network-private` even when the repository then turns out to be private.

## Safety

These hold on every run. Hardening and caps in full:
[references/safety.md](references/safety.md).

- **Read-only.** The graded repository is not changed.
- **No shell.** `git` and `gh` are called with argument lists (`shell=False`), never
  with a command string.
- **Repo-derived strings are untrusted input.** Every format strips ANSI and control
  characters from them, `--format json` included; the HTML report also escapes them.
- **One hardened git runner.** Every `git` call goes through it, the `git log` of the
  compliance reader (used for a grade from the project's own records) included, and
  that one is capped in how much output it reads.
- **Clones are scheme-allowlisted:** `https://` and `git@host:owner/repo` (also as
  `ssh://git@…`), each written in full; anything else, a bare `owner/repo` included, is refused. A clone fetches no
  submodules, has the `ext` and `file` git transports disabled, and goes into a
  throwaway tempdir.

## Interactive vs standalone

- **Standalone** (`grade.py`, the `npx`/`uvx` seed): **never blocks**. It reads no
  stdin, asks nothing, and adds no randomness of its own. Without GitHub enrichment a
  folder and a fresh clone of the same commit yield the same grade; what stays with the
  machine (installed packages, a shallow copy) is named in the report. **An enriched grade rests on what
  GitHub answered at that moment** (CI runs, pull requests, alerts, `gh` login and
  rate limits), so another run can differ; its report says so.
- **Interactive** (`/shipwright-grade` inside Claude Code): asks **no optional
  questions**. The script has no input that takes an answer, so a question would
  change nothing in the report. Run it with the target the user gave, and ask
  only when that target is unclear or the request needs a consent named under
  *Usage*. A base grade made without GitHub enrichment is reproducible from the
  commit, apart from what its report names.

## References

- [references/how-it-grades.md](references/how-it-grades.md): when a result needs
  explaining (authoritative vs heuristic, which dimensions are scored with and
  without the network, determinism and sampling).
- [references/safety.md](references/safety.md): the detail behind *Safety*, for
  what a run can execute, read or send (git and `gh` hardening, clone limits,
  caps).
