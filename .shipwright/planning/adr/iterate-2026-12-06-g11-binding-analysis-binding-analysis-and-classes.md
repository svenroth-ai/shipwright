# Binding analysis, test classes and the requirement-to-test chain (dfp-binding G11)

## Decision

The conversion generator reads a plugin's tests by AST (never importing or running repo code) and gives every test exactly one class: orphan, bound, gate_or_hook, uncertain, module_anchored, candidate. `conversion_tools.py binding` writes `binding.json` (T0 output no. 5); `--check` and `conversion_report.py gate1` refuse while a scope requirement names no capability or an acceptance criterion has no test that is not statically skipped. `init` stamps a campaign with `binding_version.json`; only stamped campaigns read or require `binding.json`, older ones keep their check code.

## Architecture Review

Internal (architecture-internal-reviewer, opus): approve. Findings integrated: one shared definition of a covered criterion (the chain uses the same `FR/ACnn` normaliser as the coverage tool), fail-closed on unparsable files (class uncertain), conditional skips counted and listed.
External (GLM approve, GPT revise). GPT and GLM proposed extending the existing coverage command instead of a new command and file (option C). Rejected with reason: the campaign brief fixes `binding` and `binding.json` as the contract of this unit, and the coverage command reads one spec file by text while the binding check needs the import graph; two outputs with one marker rule was kept by reusing the normaliser. GLM: expected_counts.json should be regenerable from the pin: it is (one command, documented in the test).

## Internal Plan Review (opus-plan-reviewer) and External-Plan-Review-Findings

| Finding | Disposition |
|---|---|
| Dynamic reach misses non-Python programs and a bare imported `run(...)` | accepted-and-fixed: any literal argument naming a plugin script is dynamic reach whatever the program; `from subprocess import run` is resolved |
| A covers/scenario mark with non-literal arguments leaves a test unbound | accepted-and-fixed: any such mark binds (shield), only literal ids cover |
| `covers_none` unclassified | accepted-and-fixed: binds (shield) |
| Legacy loader reads binding.json of an unstamped campaign (fingerprint change) | accepted-and-fixed: unstamped campaigns never read it; stamp and artifact version validated, exit 2 otherwise |
| Cover on a skipped parameter case still covers | accepted-and-fixed: `dead_covers`, chain counts it as skipped |
| `pythonpath` given as one string | accepted-and-fixed |
| Time bound only checked between files | accepted-and-fixed: the end of the run is checked too; remaining bound is wall clock |
| Unreadable parameter cases | accepted-and-fixed: class uncertain |
| Stamp lives in a gitignored directory (fails open if lost) | rejected-with-reason: the brief fixes where `init` writes its version; an unstamped campaign cannot be told from an old one without such a marker. Judgement call for the operator |
| gate1 trusts the stored blocking list (recompute at gate time) | rejected-with-reason: the fingerprint binds the document to binding.json; recomputing needs the AST pass inputs. Optional follow-up |
| Module-level unconditional `pytest.skip`, `xfail(run=False)`, `unittest.skip` as static | rejected-with-reason: rare, shield direction unaffected for classes; named as known limits |
| Heuristic orphan decided before bound | rejected-with-reason: the brief orders orphan first; the orphan list stays authoritative |
| Wall-clock bound makes classes machine dependent | rejected-with-reason: the brief fixes 120 s; the grade and pilot runs take 7 s and 25 s |
| FR-to-CAP rebuilt over shared libraries, no parity test | accepted: rebuilt because the compliance reader works on a filesystem and imports another plugin; same normalised rule |

## External-Code-Review-Findings

| Finding | Disposition |
|---|---|
| Skipped parameter case still covers (high) | accepted-and-fixed (`dead_covers`) |
| Unstamped campaign with binding.json changes fingerprint (high) | accepted-and-fixed |
| `{}` binding.json passes (high) | accepted-and-fixed (version and shape validated) |
| 120 s checked only before reach (medium) | accepted-and-fixed (end check); per-phase deadline not done |
| `pythonpath` string (medium) | accepted-and-fixed |
| dotted `-m` module under-shields (medium) | rejected-with-reason: module names resolve by first segment against plugin module stems; a package directory name is not a stem. Known limit |
| slug duplicated, stamp version unread (medium) | accepted-and-fixed for the version; slug duplication documented (module lives in another plugin tree) |
| name-bound parametrize argvalues drop marks (low) | accepted-and-fixed (uncertain) |
| fn_dyn keyed by bare name (low) | rejected-with-reason: over-shields only, safe direction |

## Self-Review

1. Spec compliance: pass, every Done-when item has a named test (spec reviewer). 2. Error handling: pass, unparsable and unreadable inputs end as class uncertain or exit 2, never a silent drop. 3. Security: pass, AST only, paths resolve inside the repo view. 4. Test quality: pass, per-class, per-missing-link and invariants tests plus the pinned grade fixture. 5. Performance: pass, indexes built once, grade 7 s, changelog fixture 25 s. 6. Naming and structure: pass, five modules under 300 lines. 7. Affected boundaries: pass, producer `binding` and consumer gate 1 round-trip tested through real files (test_conversion_binding_report.py).

## Confidence Calibration

Probes: the tool run on the real grade pin (38 files, 370 tests, 11 with covers, 1 with scenario, 9 criteria) and on the changelog pilot fixture (1618 files, 17307 tests, 0 candidates, 25 s); round-trip of binding.json through gate 1 including empty, wrong-version and unknown-stamp inputs; legacy campaign extend. Two consecutive probes found nothing after the fixes. Not probed: tests that load modules through a shared helper outside the test roots (documented known limit).

## Code and doubt review findings (round 1, internal)

| Finding | Disposition |
|---|---|
| Time bound or unparsable bound file creates candidates | accepted-and-fixed: such a run turns every would-be candidate into uncertain |
| Subprocess inside a helper class, non-literal argument of an unknown program, non-Python plugin files (hooks) | accepted-and-fixed |
| `uv run python <script>`, option values, `import subprocess as sp`, string skipif, BOM, RecursionError, memo under a cycle | accepted-and-fixed |
| Unconditional module-level or test-top `pytest.skip` | accepted-and-fixed: static skip |
| binding.json of another plugin or scope; unstamped campaign with a gap named in binding.json | accepted-and-fixed: refused (exit 2) or still blocks (exit 1) |
| pythonpath in pytest.ini, setup.cfg, tox.ini or an installed layout is not modelled | rejected-with-reason: shielding by sys.path doubt covers inserts the analysis cannot read; an unmodelled config is a known limit, the panel unit (G12) adds its own eligibility checks |
| Tests that guard skill prose (pins.json) land in candidate | rejected-with-reason: the prose pins are a separate T0 output and G12's eligibility reads them; the class only says no bound test reaches the test's modules |
| `decisions` does not re-check blocking; import_module alias edge; decorator aliases and inherited pytestmark | rejected-with-reason: optional hardening, noted as known limits |
