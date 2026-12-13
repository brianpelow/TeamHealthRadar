"""Collector tests against a fake GitHub API. Every number must come from the responses."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest

from teamhealth.collectors.github import CollectorError, GitHubCollector
from teamhealth.core.scorer import compute_team_score

NOW = datetime(2026, 12, 13, tzinfo=UTC)
REPO = "acme/svc"


def _pr(number: int, created: str, merged: str | None, updated: str, author: str = "dev1") -> dict:
    return {
        "number": number,
        "created_at": created,
        "merged_at": merged,
        "updated_at": updated,
        "user": {"login": author},
    }


ROUTES: dict[str, object] = {
    f"/repos/{REPO}": {"default_branch": "main"},
    f"/repos/{REPO}/pulls?state=closed": [
        # Merged 10h after opening; first commit 2h before opening; reviewed 3h after opening.
        _pr(1, "2026-12-10T00:00:00Z", "2026-12-10T10:00:00Z", "2026-12-10T10:00:00Z"),
        # Merged 20h after opening; reviewed only by its author, so unreviewed.
        _pr(2, "2026-12-08T00:00:00Z", "2026-12-08T20:00:00Z", "2026-12-08T20:00:00Z"),
        # Closed without merge: ignored.
        _pr(3, "2026-12-07T00:00:00Z", None, "2026-12-07T05:00:00Z"),
        # Updated before the window: pagination stops here.
        _pr(4, "2026-10-01T00:00:00Z", "2026-10-02T00:00:00Z", "2026-10-02T00:00:00Z"),
    ],
    f"/repos/{REPO}/pulls/1/commits": [
        {"commit": {"author": {"date": "2026-12-09T22:00:00Z"}}},
        {"commit": {"author": {"date": "2026-12-10T01:00:00Z"}}},
    ],
    f"/repos/{REPO}/pulls/2/commits": [{"commit": {"author": {"date": "2026-12-08T00:00:00Z"}}}],
    f"/repos/{REPO}/pulls/1/reviews": [
        {"user": {"login": "dev2"}, "state": "APPROVED", "submitted_at": "2026-12-10T03:00:00Z"},
        {"user": {"login": "dev3"}, "state": "COMMENTED", "submitted_at": "2026-12-10T05:00:00Z"},
    ],
    f"/repos/{REPO}/pulls/2/reviews": [
        {"user": {"login": "dev1"}, "state": "COMMENTED", "submitted_at": "2026-12-08T01:00:00Z"},
    ],
    f"/repos/{REPO}/commits": [
        {"author": {"login": "dev1"}, "commit": {"author": {"email": "a@x"}}},
        {"author": {"login": "dev1"}, "commit": {"author": {"email": "a@x"}}},
        {"author": {"login": "dev2"}, "commit": {"author": {"email": "b@x"}}},
        {"author": None, "commit": {"author": {"email": "c@x"}}},
        {"author": {"login": "dev2"}, "commit": {"author": {"email": "b@x"}}},
        {"author": {"login": "dev1"}, "commit": {"author": {"email": "a@x"}}},
    ],
    f"/repos/{REPO}/pulls?state=open": [
        _pr(9, "2026-12-12T00:00:00Z", None, "2026-12-12T00:00:00Z")
    ]
    * 3,
}


def _handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    state = request.url.params.get("state")
    if int(request.url.params.get("page", "1")) > 1:
        return httpx.Response(200, json=[])
    key = f"{path}?state={state}" if state else path
    if key not in ROUTES:
        return httpx.Response(404, json={"message": "Not Found"})
    return httpx.Response(200, json=ROUTES[key])


def _collector(handler=_handler) -> GitHubCollector:
    return GitHubCollector(token="t", transport=httpx.MockTransport(handler), now=NOW)


def test_dora_values_come_from_github() -> None:
    dora = _collector().collect_dora([REPO], lookback_days=10)
    assert dora.source == "github"
    assert dora.deployment_frequency == 0.2  # 2 merges / 10 days
    assert dora.lead_time_hours == 16.0  # (12h + 20h) / 2, first commit to merge
    assert dora.change_failure_rate is None
    assert dora.mttr_hours is None
    assert dora.failure_rate_band == "unmeasured"


def test_space_values_come_from_github() -> None:
    space = _collector().collect_space([REPO], lookback_days=10)
    assert space.satisfaction_score is None
    assert space.pr_throughput == 2
    assert space.review_turnaround_hours == 3.0  # only PR 1 had an independent review
    assert space.unreviewed_prs == 1
    assert space.cycle_time_hours == 15.0  # (10h + 20h) / 2
    assert space.commit_frequency == 0.2  # 6 commits / 3 authors / 10 days
    assert space.wip_count == 3


def test_score_excludes_unmeasured_components() -> None:
    c = _collector()
    score = compute_team_score("t", c.collect_dora([REPO], 10), c.collect_space([REPO], 10), 10)
    assert "dora.change_failure_rate" in score.unmeasured
    assert "dora.mttr_hours" in score.unmeasured
    assert "space.satisfaction_score" in score.unmeasured
    assert "dora.lead_time_hours" in score.measured
    assert score.source == "github"
    assert score.score is not None


def test_api_error_raises_instead_of_returning_sample() -> None:
    def failing(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    with pytest.raises(CollectorError):
        _collector(failing).collect_dora([REPO], 10)


def test_no_token_returns_labeled_sample() -> None:
    dora = GitHubCollector(token="").collect_dora([REPO])
    space = GitHubCollector(token="").collect_space([REPO])
    assert dora.source == space.source == "sample"
    assert compute_team_score("t", dora, space).source == "sample"


def test_nothing_measured_gives_no_score() -> None:
    from teamhealth.models.metrics import DoraMetrics, SpaceMetrics

    score = compute_team_score("t", DoraMetrics(), SpaceMetrics())
    assert score.score is None
    assert score.band == "unmeasured"
