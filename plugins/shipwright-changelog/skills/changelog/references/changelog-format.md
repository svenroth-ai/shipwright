# Changelog Format (Keep-a-Changelog)

## Structure

```markdown
# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.2.0] - 2026-03-21

### Added
- feat(auth): implement magic link login
- feat(dashboard): add export to CSV

### Fixed
- fix(api): handle null response from Supabase

### Changed
- refactor(dashboard): extract chart component

### Breaking Changes
- feat!: redesign user onboarding flow

## [1.1.0] - 2026-03-15
...
```

## Section Order

1. Breaking Changes (if any)
   (a drop marked breaking on purpose, `write_changelog_drop.py --breaking`, file `*.breaking.md`; it is listed here only, never also under its category; the text is never read for the word)
2. Added (feat)
3. Fixed (fix)
4. Changed (refactor, perf)
5. Documentation (docs)
6. Maintenance (chore, ci, build)

## Rules

- Newest version at top
- Each entry includes the full commit message (type + scope + description)
- Date format: YYYY-MM-DD
- Version links at bottom of file (optional)
- Empty sections are omitted
- `## [Unreleased]` empties into the release: a hand-written bullet under `### Added`, `### Changed`, `### Deprecated`,
  `### Removed`, `### Fixed` or `### Security` moves into that category of the new version (the preview marks it
  `(hand-written)`); a bullet under no such heading stays and is named in a warning (operator decision Q5)
