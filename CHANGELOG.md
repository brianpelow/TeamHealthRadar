# Changelog

## [Unreleased]

## 2026-12-30

### Fixed
- The text for several bands did not match the thresholds that selected them.

### Changed
- Notes that DORA now uses five metrics and has renamed time to restore.

### Added
- First architecture decision record: a band says what its threshold says.
- Security policy.

### Security
- GitHub Actions are pinned to commit hashes, and workflows run with read-only tokens unless a job needs more.
- The dependency lock file is committed, checked in CI and refreshed.

## [0.2.0] - 2026-12-13

### Fixed
- Satisfaction was hard-coded at 72. It is now reported as not measured, because GitHub activity cannot measure it.
- Review turnaround was 0.3 times cycle time. It is now measured from PR opened to first review by someone other than the author.
- Commit frequency was always 0 because commits were never counted. Commits on the default branch are now counted per active author.
- MTTR was fixed at 4.0 hours and change failure rate was always 0. Both are now reported as not measured.
- Work in progress was merged PRs divided by 3. It is now the count of open PRs.
- Any GitHub error silently returned sample data. Errors now raise, and the API returns 502 with the reason.
- Narratives read the wrong environment variable. They now use OPENROUTER_API_KEY.
- The README described Jira and PR-sentiment signals that were never built. It now lists exactly what is measured.
- The nightly workflow committed under a personal email address. It now uses the GitHub Actions bot address.
- The nightly workflow appended a "Last checked" line to this file every day. That step is removed.

### Added
- Each metrics response carries `source` (github or sample) and notes on what is a proxy or unmeasured.
- Scores average only measured components and list `measured` and `unmeasured`.
- Unreviewed PR count.
- Collector tests against a fake GitHub API that check every value against the responses.

## [0.1.0] - 2026-04-12

### Added
- FastAPI backend with team health scoring engine
- DORA metrics collector (GitHub + JIRA)
- SPACE framework signal collector
- AI-synthesized weekly health narrative via Anthropic API
- REST API with /health, /teams, /metrics, /score endpoints
- Benchmark comparison against DORA elite/high/medium/low bands
- Nightly agent workflow