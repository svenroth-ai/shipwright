# Mini-plan: grade only asks github.com about github.com remotes (finding F-02)

## Problem
`shipwright-grade` read owner/name from any remote address containing "github" (a company
GitHub server, a mirror folder, a `github-...` group on another host) and, with the network
flag, asked `gh` about them without a host name, so github.com answered. A same-named public
repository there could then enter the grade.

## Plan
1. One anchored host pattern: URL form `scheme://[user@]github.com[:port]/owner/repo` or scp
   form `[user@]github.com:owner/repo`. Anything else yields no owner/repo, so no `gh` call.
2. Pin `GH_HOST=github.com` in the single `gh` runner, so a company server set in the user's
   environment is not asked about a github.com repository.
3. Extend acceptance criterion FR-01.18/AC08; update help text, skill text and guide.
4. Tests: no `gh` call for non-github.com address shapes; environment pin.
5. Golden scenario S4 follows the fixed behaviour.

## Alternative considered
Pass the remote's own host to every `gh` call, which would keep enrichment for company servers.

## Consequence
Company GitHub server users get no GitHub data in the grade, even with the network flag.
