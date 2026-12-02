# Architecture brief: R1e-2 (every module answers LayoutError by its role)

**Problem.** After R3 a project can hold two copies of a moving config, or a stub whose migrated file is missing. `shipwright_paths.path()` then raises `LayoutError`. About 60 modules call it. Some catch only `OSError` or `ValueError`, so the exception becomes a traceback (a gate's exit 1 aliases "blocked"); some sit under `except Exception` and swallow it silently (a hook that never says why); one skipped a whole handoff because one config was in two places.

**Decision under review.** No new mechanism: each module gets the answer its role needs.
- Gates fail closed with the fix text and their infra exit.
- Hooks and readers fail open, take the documented safe value and say why through one new method, `LayoutError.say(who)`.
- Foreign-root probes count the state as "a Shipwright project is there".
- Event appends are refused, never guessed (a guessed `legacy` could split a drops repo's log); `record_event` and `resolve_events_write_path` are the only append entry points and both call `require_writable_layout`.
- A baseline never widens what it excuses.

**Alternatives.**
1. One decorator or context manager around every `path()` call: rejected, because the right answer differs per role and a generic wrapper would hide that choice.
2. Let `path()` return one of the two copies: rejected (4.7: "will not guess which one is current").
3. Make `read_all_configs` lenient for everyone: rejected, because `state.detect_current_phase` uses it and an empty run config would read as "not started".

**Question for the reviewer.** Is "fail open and say so" right for each hook, or does any of them gate something that should stop?
