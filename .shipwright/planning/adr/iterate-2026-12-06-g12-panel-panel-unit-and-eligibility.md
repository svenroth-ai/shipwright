# Panel unit Tq and the shared eligibility check (dfp-binding G12)

## Decision

Every new conversion campaign carries a second unit, Tq, after T0 and before gate 1. For each test no rule places (class candidate) three voices (the internal `panel-voice` agent, GPT, GLM) answer once, in a fixed form `{disposition, reason, needs_promise}`. A test is proposed for removal only when all three say remove and the shared eligibility check (`conversion_eligibility.py`, code only, it never reads a voice) agrees; anything else is "later". The sealed record `panel.json` joins the gate-1 check code; outside voices run only under a `panel_authorization.json` committed on origin/main (fetched first, its commit written into every ledger entry); every call is reserved in an append-only ledger before it is sent. A failed Tq leaves the loop held ("panel not run"). This is decision D1 of the campaign brief and amends P17a and P18.

## Architecture Review

Internal (architecture-internal-reviewer, opus): approve, five findings. Taken: the eligibility check is a veto from code facts only; a split or missing vote is final for the campaign (the record is never prepared again once sealed, a resumed one keeps its answers and the ledger never re-sends a voice); `needs_promise` becomes a finding under "Panel findings" in the findings file (one per kept test that needs a promise); a campaign without the panel stamp is read as before (named legacy tests). Not taken: folding the ledger into the record (the ledger is committed before each call, the record after it).

External, both reviewers REJECT (recorded verbatim, not hidden):

GLM:

> 1. **The question, answered in one sentence.** No — not in this shape; the three-voice panel, sealed record, ledger and authorization file are a standing mechanism whose permanent cost is wildly out of proportion to "a few tests are no longer placed by any rule," and Option C (list them, let the operator decide) gets the same safety with almost nothing to keep alive.
>
> 2. **The smallest thing that would do** — Option C, optionally with the code-side eligibility evaluator shared with the removal unit: emit the list of unplaced tests into the gate document the operator already approves, with a one-line reason each. The operator deletes them by hand in the same document they already review. No panel, no sealed record, no hash into t0_fingerprint, no panel_authorization.json, no attempts ledger.
>
> 3. **What it costs to keep** — As proposed: a per-campaign unit every future campaign must carry; an evaluator whose correctness must be maintained across rule changes; a sealed record whose hash is load-bearing in the gate fingerprint (so every future change to the sealing or hashing must be reasoned about); a committed credential file with an append-only ledger that someone must notice when it stops working. Option C costs: one extra section in a document that already exists.
>
> 4. **What it forecloses** — Hashing the panel record into t0_fingerprint couples campaign identity to this mechanism forever; removing or reshaping the panel later means breaking the fingerprint story. Three model voices consulted per unplaced test also makes every future campaign slower and costlier to run, which discourages campaigns.
>
> **Findings**
>
> - Category: proportionality
> - Severity: high
> - Finding: The mechanism buys removal of a handful of tests — cheap, recoverable, low-stakes — at the cost of five permanent artifacts (panel flow, evaluator, sealed hashed record, committed authorization file, append-only ledger) that every future campaign and rule change must reason about.
> - Suggestion: Take Option C: list unplaced tests with reasons in the operator-approved gate document; the operator deletes by hand. This also satisfies the "never model-opinion-alone" constraint by construction.
>
> - Category: existence
> - Severity: high
> - Finding: Unanimity-or-later means the panel's default output is "keep the test" — so the expensive mechanism will mostly produce the same result as doing nothing, and the "no unanimity = later, never remove" rule guarantees residue the panel can never clear, compounding the dead weight it was built to remove.
> - Suggestion: If automated adjudication is wanted at all, drop it until evidence shows the unplaced-test list is large enough to be worth it; until then the operator handles it in the gate document.
>
> - Category: ownership
> - Severity: medium
> - Finding: The external-call authorization file and attempts ledger only matter if outside reviewers are actually used; if the panel is effectively three internal prompts, the committed permission file and ledger are a standing mechanism with no live function — a credential-shaped obligation nobody will notice breaking.
> - Suggestion: If external calls are not a real requirement of this campaign, delete panel_authorization.json and the ledger entirely; if they are, that need should be stated and sized on its own, not bundled into G12.
>
> - Category: forecloses
> - Severity: medium
> - Finding: Sealing the panel record and hashing it into t0_fingerprint makes the panel part of campaign identity; any future simplification of the panel becomes a fingerprint-breaking change, which is exactly the kind of friction that keeps bad mechanisms alive past their usefulness.
> - Suggestion: Do not bind the record to the gate fingerprint; if a record is kept at all, keep it a plain append-only file outside the identity chain.
>
> SHIPWRIGHT_VERDICT: reject

OpenAI:

> 1. Reject the standing panel and take option C: list unplaced tests and retain them by default.
> 2. Use the existing classification to list unplaced tests in the weight inventory. The operator can use the existing gate document to approve specific removals when there is evidence to justify them.
> 3. The panel commits every new campaign to maintaining reviewer integrations, committed authorization, an attempts ledger, and a sealed record coupled to gate verification. Someone must notice when the external reviewers stop participating, because the campaign still proceeds.
> 4. The sealed record makes future changes to review policy harder by making panel output part of gate verification.
>
> Category: proportionality  
> Severity: medium  
> Finding: The panel adds permanent machinery to every conversion to resolve discretionary cleanup that can be deferred. The brief establishes that some tests are unplaced, but gives no evidence that carrying them until a specific removal is justified is costly enough to warrant that machinery.  
> Suggestion: Surface unplaced tests in the existing inventory and use the existing gate approval for evidence-backed removals.
>
> SHIPWRIGHT_VERDICT: reject

Reconciliation (orchestrator decision, kept): both reviewers saw only the spec, the architecture brief and the mini-plan, not the approved campaign brief. The operator decided there (brief section 3 G12, decision D1) that test-level decisions are not his: a panel of an internal reviewer plus GPT/Codex and GLM proposes, only unanimity removes anything, no unanimity means later. Option C (list the candidates, the operator deletes by hand) puts back on him the judgement he said he cannot make, so it contradicts the approved brief.

Limits stated for the operator: (1) proportionality: unanimity-or-later makes "keep" the default result, which is the intended safe direction; the cost is the standing mechanism. (2) The sealed record in the check code couples a campaign's identity to the panel; a campaign without `panel_version.json` (created before G12) keeps its old check code, renders "did not exist" and is never extended with a test removal (named tests). (3) Order of the seal: the record is written and sealed at Tq's merge, gate 1 renders after it, the check code is created only at render, so a record edited after the merge changes the code and fails `decisions`; `extend` also compares the record with the one Tq merged. (4) The ledger is committed, not pushed: a retry on another clone starts without it; kept as a known limit. (5) The model id is taken from the provider layer's configuration for the route, not from the reply body; the reply's own id is checked where the leg reports one.

## Internal Plan Review (opus-plan-reviewer) and External-Plan-Review-Findings

| Finding | Disposition |
|---|---|
| `--auth-ref` and `--identity` let a run point the permission at its own branch (high, both) | accepted-and-fixed: parameters of `main` only, authorization fetched first and refused when the refresh fails while a remote exists, commit recorded in the ledger |
| Resume refused after a ledger commit moved HEAD (high) | accepted-and-fixed: the record is bound to the last commit touching the plugin and its tests; test goes through the CLI with real commits |
| A crash loses paid answers (medium) | accepted-and-fixed: the record is saved after each answer |
| Internal reply not tied to a dossier (medium) | accepted-and-fixed in the small form: `internal` rebuilds the dossiers of this tree first; an answered candidate is not written again |
| One reservation could fund two GPT calls (high, external code) | accepted-and-fixed: a route that is not available sends nothing, the first that sends is the only one |
| Ledger not pushed; one commit per call runs the hooks N times (medium) | rejected-with-reason: the brief fixes "committed before each call"; known limit, a hook refusal ends Tq as "panel not run" |
| `late` never produced in production (low) | rejected-with-reason: kept as a unit-tested branch; the transport time-out ends as `error`, which resolves the same way |
| `finish` not atomic (low) | rejected-with-reason: the findings file is appended once per finish; a rerun after a crash is a known limit |
| `--no-commit-ledger` a CLI flag (low) | accepted-and-fixed: parameter of `main`, not a flag |

## External-Code-Review-Findings

| Finding | Disposition |
|---|---|
| Fetch failure still reads the grant; ref and identity overridable (high) | accepted-and-fixed (see above) |
| Dossier changed after the votes (high) | accepted-and-fixed: `finish` rebuilds the dossiers, a mismatch is later |
| extend validated the working copy, not the merged record; outcomes not checked against votes (high) | accepted-and-fixed: extend compares with the blob of Tq's merge commit; `verify` recomputes remove, keep and needs_promise from the votes |
| Gate 1 accepted an unsealed record (high) | accepted-and-fixed: unusable (exit 2) |
| Same-directory shield of a golden lock (GLM, medium) | rejected-with-reason: over-shields only (doubt shields); kept |
| Spawn guard cap untested, message misleading (medium, low) | accepted-and-fixed |
| Ledger write not atomic (low) | accepted-and-fixed |
| Internal prompts exported for already answered candidates (medium) | accepted-and-fixed |

## Self-Review

1. Spec compliance: pass, each Done-when item has a named test. 2. Error handling: pass, an unsound or unsealed record exits 2, a missing voice is later. 3. Security: pass, authorization from origin/main only, screen on source and AC text, replies schema-checked and scrubbed. 4. Test quality: pass, fakes only. 5. Performance: pass, evaluator shares the binding index. 6. Naming and structure: pass, new modules under 300 lines. 7. Affected boundaries: pass, panel.json producer and gate-1, extend and hold consumers round-tripped.

## Confidence Calibration

Probes: gate 1 renders from a real sealed record and from none; resume through the CLI after real ledger commits; a branch-added authorization makes zero calls; a pre-commit refusal sends nothing; an edited record is caught by the check code, by `verify` and by `extend`. Not probed: a real provider call (tests use fakes by design) and a push of the ledger.

## Fix round 1 after the orchestrator's review (internal doubt reject, code pass)

- **H1, the Codex route is gone.** The GPT voice used to be allowed on the "codex" route. That route runs a tool-bearing agent (read-only sandbox: no writes, but reads and network). A test could carry text that makes it read a local secret, and the secret would reach OpenAI and, through the reason text, the committed record. `_ROUTES["gpt"]` is now `{"openrouter"}` (the no-tools chat leg), an authorization that names "codex" is refused, the default transport never calls the Codex leg, and the model check no longer accepts "codex". The reason text was already scrubbed and capped at 600 characters.
- **M4, the internal voice has no tools.** `panel-voice` no longer lists `tools: Read`. The Claude Code documentation has no zero-tool setting (an omitted `tools` inherits everything, an empty list is undocumented), so the agent is given an allow list of one harmless in-memory tool (`tools: TodoWrite`, which drops every unlisted tool, MCP ones included; TodoWrite is deliberately not on the deny list, so the effective set is exactly that one documented, harmless tool and the undocumented empty-set case never arises; one manual spawn with a dummy prompt before the first real Tq run shows that it launches) plus a deny list of the file, shell and web tools, and the unit text hands it the prompt text inline. If the allow list were ignored, MCP tools of the operator would still be inherited; the reply is parsed against a fixed schema and its reason scrubbed and capped, so a stray tool call cannot widen what is stored.
- **M1 and L1, the main ref is the full name.** The permission is read from `refs/remotes/origin/main` everywhere (`MAIN_REF`: read, fetch, commit lookup, branch-edit check). A local branch or tag called `origin/main` no longer stands in for it. `check` has no `--base` flag any more.
- **M2, a failed panel leaves no result.** When Tq ended without a merge, gate 1 ignores a `panel.json` on disk and `extend` refuses while one exists, so a later removal unit keyed on a merged Tq never sees an unmerged record.
- **Lows taken:** `removal_problem` now runs before any lock or file write; a screened test keeps the cause "screen" when the permission is off; a reply with a repeated JSON key is off-schema; the screen adds live payment keys and a bare 32-digit hex value under a key, token or secret name; the raw-reply hash folder `.shipwright/panel-raw/` is git-ignored.
- **Accepted limits, not fixed:** (1) The ledger is committed on the unit's branch and not pushed: a retry on a fresh branch does not see it. The sealed record, the reservation check in `check` and the single ask per voice and test reduce the room for vote shopping, but deleting record and ledger together on a fresh branch still lets a voice be asked again. A copy kept outside the branch would need a second source of truth. (2) The spawn cap of `panel-voice` is per agent type: the guard cannot tell the unit a runner works on, so the cap of 500 holds for every runner. (3) The provenance of `panel_authorization.json` on main rests on the pull request that adds it; the acceptance lists of T0 and Tq forbid a campaign unit to touch it and the Tq `check` refuses a branch that does.
- **Second doubt round:** any `panel_authorization.json` added or edited by the branch, of this campaign or another, fails `check`; the screen also finds a password in a URL. Residuals stated, not fixed: the Tq runner (which has tools) reads each prompt file and pastes it into the spawn, so the test text passes through the runner's context, as it does in every unit that reads tests; the authorization carries no plugin key, so `external --t0-dir` of another campaign would use that grant (the runner never passes that flag, and the grant is the operator's for this repository); the content screen is a second line of defence, the payload class the operator authorizes includes test source.

## Amendment 2026-12-07 (iterate-2026-12-07-panel-voices-codex)

Two statements of "Fix round 1" above no longer hold.

- **H1 (the Codex route is gone) is replaced.** The operator's instruction is that GPT goes through the Codex CLI and only GLM through OpenRouter. The Codex route is back for the GPT voice only, with the risk of H1 closed differently: the program is given no tool (cut-down model catalog, tool features, web search and sub-agents off), a local check before the first reservation refuses any version that still offers one or adds context, and any item besides text in the event stream throws the answer away.
- **M4 (`tools: TodoWrite`) was wrong in practice.** `TodoWrite` is off by default on current models, so the spawn was refused ("would be spawned with zero tools") and every row would have ended `later`. The Claude Code documentation now says an empty `tools` list launches the agent without tools; `panel-voice` uses that, with a deny backstop and `omitClaudeMd`.
