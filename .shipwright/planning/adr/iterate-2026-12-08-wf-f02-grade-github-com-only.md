# The grade asks github.com only about github.com remotes

Run `iterate-2026-12-08-wf-f02-grade`, finding F-02 of the `dfp-grade` campaign.

## Self-Review
All seven items pass (`self-review-payload.json` of the run).

## Architecture Review
Both external reviewers approved. They differ on the option:

- One recommends passing the remote's own host to every `gh` call (keeps company servers).
- The other recommends enriching github.com remotes only.

Kept: github.com only. The host would come from the address of an untrusted repository, every
call site would need it, and a company server needs its own credentials. The orchestrator
reported that the operator accepted the loss of company-server data on 2026-12-08.

## External-Plan-Review-Findings
| Finding | Outcome |
|---|---|
| Case, `.git`, trailing slash, userinfo must still parse | covered by tests |
| `GH_REPO` could redirect a call | rejected: every `gh` call names its repository |
| P21 item, disposition, wave check | done, wave check exits 0 |
| Record the company-server gap as a new finding | rejected: a wave unit changes only its own line |

## External-Code-Review-Findings
| Finding | Outcome |
|---|---|
| P21 item and disposition missing (high) | rejected: both exist, outside the diff sent |
| No delta for the changed golden trace (high) | rejected: grade has no `golden.lock.json` |
| `github.com:8080/o/r` reads 8080 as owner (low) | accepted as is: still github.com |

## Known limits
- Not enriched although they reach github.com: SSH alias hosts, `ssh.github.com`,
  `www.github.com`, `git+ssh://` and `ssh+git://`. The grade shows `n/a`, never a false result.
- A user's own SSH configuration that points `github.com` at another server is not visible.
- `promise_list.json` binds no check for the non-github.com half of the AC08 sentence; its
  note names scenario S4 and `test_network_policy`.
