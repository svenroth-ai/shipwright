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

Probes (re-measured after round 3): the tool run on the real grade pin (38 files, 370 tests, 11 with covers, 1 with scenario, 9 criteria; bound 48, module_anchored 300, uncertain 22 of which 12 dynamic reach, 8 reads plugin data, 2 parameter cases not readable; 0 candidates; 5 s) and on the changelog pilot fixture read from the live tree (17338 tests: bound 5852, gate_or_hook 639, uncertain 10847, 0 candidates; 21 s; the same fixture read from the pinned git view takes about 120 s on Windows because every file is one `git` process); round-trip of binding.json through gate 1 including empty, wrong-version and unknown-stamp inputs; legacy campaign extend. Two consecutive probes found nothing after the fixes. Not probed: tests that load modules through a shared helper outside the test roots (documented known limit).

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

## Round 3 (doubt review REJECT and code review mediums, fixed on the same branch)

Round 3 supersedes three round 1 rejections: tests that read plugin data or prose (item 4), decorator aliases and inherited marks (item 7), and the `decisions` check (item 1).

| Finding | Disposition |
|---|---|
| 1. Gate 1 trusts `blocking` of binding.json; `decisions` does not check | accepted-and-fixed: `conversion_binding_chain.gaps` is the one rule (used when the chain is built and again by gate 1 on the stored chain); `conversion_gate1_binding.check` refuses (exit 2, "produce it again") when the criteria in the chain are not the keys of the current `ac_texts` or the requirements are not the scope; the chain is built from the same `ac_texts` keys, so the two cannot drift; `cmd_decisions` stops with exit 1 while a gap stands. Tests: test_conversion_binding_report.py (recompute, tampered list, other criteria, decisions closed) |
| 2. An orphan beats the doubt shield | accepted-and-fixed: orphan only for an unmarked test whose missing module is certain (regular packages all the way) and with no unreadable or helper-made `sys.path` change, no dynamic reach and no unreadable marker; otherwise `uncertain` ("a missing module is not certain"). A marked test is bound. The operator's list still wins. Tests: test_conversion_binding_doubt.py (helper path, unreadable insertion, namespace directory, relative import, marked) |
| 3. A name that resolves nowhere is read as an outside library | accepted-and-fixed: a non-stdlib name found nowhere that is also a module, package or directory name under the plugin root is doubt (`an import cannot be placed`). Third-party names are not enumerated (no environment-dependent list); the plugin's own names are the rule |
| 4. Tests that read plugin data or prose | accepted-and-fixed: a test file with a string constant whose last path part is the name of a non-Python file under the plugin root (hooks.json, SKILL.md, plugin.json, schemas, agent .md) is `uncertain` ("reads plugin data"). Wide on purpose: it may shield more than needed, never fewer |
| 5. sys.path order | accepted-and-fixed: `insert` prepends (last inserted wins), a file's own insert comes before its folder, the test file and nearer conftests before outer ones, then `pythonpath`, then appends. Test: the lib name collision in test_conversion_binding_doubt.py |
| 6. Dynamic reach doors | accepted-and-fixed: getoutput, getstatusoutput, os.exec*, os.spawn*, pty.spawn; aliases through `import x as y`, `from x import y` and `y = x.z`; `@pytest.fixture(name=...)`; python helper modules outside the test roots that tests import (shared/testkit), followed from tests and from each other, never from plugin code |
| 7. Markers the scan cannot read | accepted-and-fixed: alias of `pytest.mark`, a name bound to a mark, `pytestmark = [NAME]`, `marks=NAME`, a base class from another file make the unit `uncertain`; an unreadable skip is `skip: "unreadable"` and covers nothing (the criterion keeps blocking); bases in the same file are followed; `from pytest import skip` resolves to the static skip |
| 8. Stamp locality | accepted-and-fixed in the small form: the stamp stays in the gitignored campaign directory; gate 1 and `decisions` exit 2 when T0 holds a binding.json but the stamp is missing (another checkout), and the gate-hold reference says to run gate 1 and extend in the campaign worktree. A tracked second record was not added: it would turn the stamp into a committed file that old checkouts of the loop do not have |
| Cleanups | the odd `conf = CONFTEST_WITH_ENV = ...` assignment and its always-true assert are gone; one `_campaign_slug` helper names the T0 folder and the stamp |

Contract for G12: `extend` must read the stamp and refuse removals for a legacy loop (a campaign without `binding_version.json` keeps its old check code and proposes no removal). Also known and kept: pytest.ini, setup.cfg and tox.ini `pythonpath` are not modelled; xfail(run=False) and unittest.skip are not read as static skips; gate 1 does not run the analysis again (it recomputes the gaps from the stored chain only).

## Round 4

| Finding | Disposition |
|---|---|
| 1. `reads_data` looked at the test file only | accepted-and-fixed: the union over the test file, its conftests, the helpers it reaches and the helpers outside the test roots (`conversion_binding_reads`). A literal also counts when it is a glob that matches a plugin data file name or a data directory under the plugin root (`skills`, `hooks`, `agents` as a direct child; deeper ones such as `references` only inside a path). Sentences (whitespace) are no paths. Generic names (`pyproject.toml`, `README.md`, ...) count only with a directory in front: a conftest writes them into scratch repositories, and without this rule one conftest shielded 308 of 330 grade tests. Effect on the grade pin: uncertain 22 to 14, module_anchored 300 to 308 |
| 2. A pin of a plugin script's text | accepted-and-fixed: a literal naming a plugin `.py` file counts as "reads plugin data" unless the test reaches that module by import |
| 3. Gate 1 trusted the stored chain | accepted-and-fixed: `check` rebuilds each criterion's tests from `binding["tests"]` (covering marker, not statically skipped or unreadable, not orphan) and reads the intent state again from the present intent.md; a mismatch is exit 2 ("produce it again"). Tests: test_conversion_binding_report.py (hand-edited tests and intent, deleted covering test, newly skipped covering test) |
| 4. Module-level mark names | accepted-and-fixed: `NAME = <one mark expression>`, assigned once at module level, is read as that mark (`@COVERS`, `DRIVERS = pytest.mark.parametrize(...)`). Reassigned names, lists and computed values stay unreadable; a decorator imported from another module makes a marked test unreadable. Tests: test_conversion_binding_round4.py (the shapes of test_iterate_worktree_gate.py) |
| 5. More dynamic doors | accepted-and-fixed: exec/eval/compile of a non-literal source, os.posix_spawn, os.posix_spawnp, `functools.partial(subprocess.run, ...)` |
| 6. Gap message | accepted-and-fixed: unreadable skips are named apart from skipped-for-good ones (`unreadable` list in the chain row) |

Limits recorded (no code): gate 1 uses the capability stored per requirement (it recomputes the intent state, not the requirement to capability link); the time bound is checked between files only, so one very large file can overrun it.
