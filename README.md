# TeamHealthRadar

> Engineering team health scoring from DORA metrics and SPACE signals measured in GitHub.

![CI](https://github.com/brianpelow/TeamHealthRadar/actions/workflows/ci.yml/badge.svg)
![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)
![Python](https://img.shields.io/badge/python-3.12+-green.svg)

## Overview

`TeamHealthRadar` is a FastAPI service that scores engineering team health
from DORA delivery metrics and SPACE signals measured in GitHub. Every number
it reports is computed from GitHub API responses. Anything GitHub cannot
measure is reported as not measured, excluded from the score, and listed in
the response, so the score never rests on a default value.

## API endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /health` | Service health check |
| `GET /teams` | List configured teams |
| `GET /teams/{team}/score` | Health score, with `source`, `measured` and `unmeasured` |
| `GET /teams/{team}/metrics` | DORA and SPACE breakdown, with notes on each source |
| `GET /teams/{team}/narrative` | Weekly narrative written around the measured numbers |
| `GET /benchmarks` | DORA elite/high/medium/low band definitions |

If GitHub cannot be reached or a repo is not found, the API returns 502 with
the reason. It does not substitute sample data.

## What is measured

| Metric | How it is measured | Status |
|--------|--------------------|--------|
| Deployment frequency | PRs merged to the default branch per day | Proxy: no deployment source |
| Lead time for changes | First commit on a PR to its merge | Proxy for commit to deploy |
| Change failure rate | Needs a deployment or incident source | Not measured |
| Mean time to restore | Needs an incident source | Not measured |
| PR throughput | PRs merged in the window | Measured |
| Review turnaround | PR opened to first review by someone other than the author | Measured |
| Unreviewed PRs | Merged PRs with no review from anyone but the author | Measured |
| Commit frequency | Commits on the default branch per active author per day | Measured |
| Cycle time | PR opened to merged | Measured |
| Work in progress | Open PRs at collection time | Measured |
| Satisfaction | Needs a developer survey | Not measured |

Scores average only the measured components. With no measured components the
score is null and the band is `unmeasured`.

## Sample data

Without a `GITHUB_TOKEN`, the API serves fixed sample values so it can be
explored. Every sample response carries `"source": "sample"` and a note
saying the values are illustrative. The nightly workflow publishes
`docs/mock-scores.json` from the same sample data, labeled the same way.

## Quick start

```bash
pip install git+https://github.com/brianpelow/TeamHealthRadar

export GITHUB_TOKEN=your_token
team-health-radar
# API available at http://localhost:8000
```

Teams and their repos are configured in `src/teamhealth/api/main.py`. The
included teams point at placeholder repos; replace them with your own.

## A note on DORA

DORA now defines five delivery metrics. This tool reports deployment frequency (by a merge proxy) and change lead time, has fields for change fail rate and failed deployment recovery time (named `mttr` in the API), and does not yet report deployment rework rate. The elite, high, medium and low bands are adapted from DORA's 2023 report. DORA's current advice is to compare a team with its own history, not with other teams.

## Configuration

| Variable | Description | Required |
|----------|-------------|----------|
| `GITHUB_TOKEN` | GitHub API token. Without it, the API serves labeled sample data. | No |
| `OPENROUTER_API_KEY` | For model-written narratives. Without it, a template is used. | No |
| `RADAR_INDUSTRY` | Industry context for narratives (default `fintech`) | No |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Apache 2.0. See [LICENSE](LICENSE).