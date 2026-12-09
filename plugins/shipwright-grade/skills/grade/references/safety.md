# Safety

Read-only. Every `git` call goes through one hardened runner: list-argument
(`shell=False`, never string-concatenated), with the target repo's fsmonitor,
pager and hooks disabled and `safe.directory=*` so grading another user's repo
can't fail on "dubious ownership". That includes the `git log` of the compliance
collector (`change_history.py`) that a grade made from the project's own records reuses:
the grader hands it the runner, with the same cap on the output it reads as for the history
of a grade made from the outside. Run on its own, the collector starts `git` itself. Every `gh` call is likewise
list-argument, and none is made without the first consent: `--allow-network`, or a github.com
address typed as the target. **Untrusted input is first-class:** repo-derived
strings are ANSI/control-stripped before printing, in every format (`--format json`
included; HTML also escapes them), and untrusted **CI JUnit XML
is parsed with a hardened parser** (`defusedxml`, DTDs rejected → XXE /
billion-laughs safe). A `403`/rate-limit/auth-failure/absent-`gh` degrades
deterministically to the next tier or `n/a`, never a crash and never a false
clean. Deterministic caps bound the grader's own traversal and git output (max
commits, files, bytes-per-file, log bytes).

**A local folder is never checked out in place.** Its commit is checked out into a
throwaway repository that borrows the folder's objects, so nothing is written to the
folder. That checkout reads neither the folder's git settings nor the user's or
the system's, so no hook or filter command runs for the files being graded.

**Untrusted-clone hardening.** A URL target is cloned by the same list-argument
runner into a `tempfile.TemporaryDirectory` purged on exit (even on a crash). The
clone is **scheme-allowlisted** (only `https://` or `git@host:owner/repo` (also as `ssh://git@host/owner/repo`), each written in
full; a bare `owner/repo` is no address and is never fetched; `http://`/`git://`/`file://`/`ext::…` are rejected), **treeless +
single-branch + no-tags + no-submodule-recursion**, with the `ext` and `file` git
transports disabled — so a hostile `.gitmodules` or `ext::` remote can neither
execute a command nor read local files. The clone checks out under the user's own
settings, so a filter the user has set up there can still be picked by the
remote's attributes. Time- and size-caps bound a slow or huge
remote; every commit is fetched, so a very long history (or a server that cannot
filter) can exceed them and the run then stops as a failed clone. Nothing more is
fetched after the clone.
