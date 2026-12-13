"""GitHub collector for DORA and SPACE signals.

Every number this collector returns is computed from GitHub API responses.
Metrics GitHub cannot support (satisfaction, change failure rate, MTTR) are
returned as None with a note saying what source would be needed. Sample data
is used only when no token is configured, and is labeled as sample data.
API failures raise CollectorError; they never fall back to sample data.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from teamhealth.models.metrics import DoraMetrics, SpaceMetrics

NOTE_NO_DEPLOY = "change_failure_rate not measured: needs a deployment or incident source."
NOTE_NO_INCIDENT = "mttr_hours not measured: needs an incident source."
NOTE_DEPLOY_PROXY = (
    "deployment_frequency is merges to the default branch per day, a proxy "
    "used because no deployment source is connected."
)
NOTE_NO_SURVEY = "satisfaction_score not measured: needs a developer survey."
NOTE_SAMPLE = (
    "Sample data: no GitHub token is configured. These values are illustrative, not measured."
)


class CollectorError(RuntimeError):
    """Raised when GitHub data cannot be collected."""


def _ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _hours(start: datetime, end: datetime) -> float:
    return (end - start).total_seconds() / 3600


def _avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


@dataclass
class _Raw:
    """Raw measurements across all repos for one collection window."""

    merged_prs: int = 0
    lead_times: list[float] = field(default_factory=list)
    cycle_times: list[float] = field(default_factory=list)
    review_turnarounds: list[float] = field(default_factory=list)
    unreviewed: int = 0
    commits: int = 0
    authors: set[str] = field(default_factory=set)
    open_prs: int = 0
    notes: list[str] = field(default_factory=list)


class GitHubCollector:
    """Collects DORA and SPACE signals from the GitHub REST API."""

    BASE_URL = "https://api.github.com"

    def __init__(
        self,
        token: str,
        timeout: int = 30,
        transport: httpx.BaseTransport | None = None,
        max_pages: int = 10,
        now: datetime | None = None,
    ) -> None:
        self.token = token
        self.timeout = timeout
        self.transport = transport
        self.max_pages = max_pages
        self.now = now
        self._cache: dict[tuple[tuple[str, ...], int], _Raw] = {}

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/vnd.github+json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def collect_dora(self, repos: list[str], lookback_days: int = 30) -> DoraMetrics:
        """Collect DORA metrics. Unsupported metrics are None."""
        if not self.token or not repos:
            return _mock_dora()
        raw = self._collect(repos, lookback_days)
        return DoraMetrics(
            deployment_frequency=round(raw.merged_prs / max(lookback_days, 1), 3),
            lead_time_hours=_avg(raw.lead_times),
            change_failure_rate=None,
            mttr_hours=None,
            source="github",
            notes=[NOTE_DEPLOY_PROXY, NOTE_NO_DEPLOY, NOTE_NO_INCIDENT, *raw.notes],
        )

    def collect_space(self, repos: list[str], lookback_days: int = 30) -> SpaceMetrics:
        """Collect SPACE signals. Satisfaction is None because GitHub cannot measure it."""
        if not self.token or not repos:
            return _mock_space()
        raw = self._collect(repos, lookback_days)
        per_author_day = (
            round(raw.commits / len(raw.authors) / max(lookback_days, 1), 2)
            if raw.authors
            else None
        )
        return SpaceMetrics(
            satisfaction_score=None,
            pr_throughput=raw.merged_prs,
            review_turnaround_hours=_avg(raw.review_turnarounds),
            unreviewed_prs=raw.unreviewed,
            commit_frequency=per_author_day,
            wip_count=raw.open_prs,
            cycle_time_hours=_avg(raw.cycle_times),
            source="github",
            notes=[NOTE_NO_SURVEY, *raw.notes],
        )

    def _collect(self, repos: list[str], lookback_days: int) -> _Raw:
        key = (tuple(repos), lookback_days)
        if key in self._cache:
            return self._cache[key]

        now = self.now or datetime.now(UTC)
        since = now - timedelta(days=lookback_days)
        raw = _Raw()
        try:
            with httpx.Client(
                base_url=self.BASE_URL,
                timeout=self.timeout,
                headers=self._headers(),
                transport=self.transport,
            ) as client:
                for repo in repos:
                    self._collect_repo(client, repo, since, raw)
        except httpx.HTTPError as exc:
            raise CollectorError(f"GitHub request failed: {exc}") from exc

        self._cache[key] = raw
        return raw

    def _collect_repo(self, client: httpx.Client, repo: str, since: datetime, raw: _Raw) -> None:
        default_branch = self._get(client, f"/repos/{repo}")["default_branch"]

        def older_than_window(pr: dict[str, Any]) -> bool:
            return _ts(pr["updated_at"]) < since

        closed = self._paginate(
            client,
            f"/repos/{repo}/pulls",
            {"state": "closed", "sort": "updated", "direction": "desc", "base": default_branch},
            stop=older_than_window,
            label=f"{repo} closed PRs",
            raw=raw,
        )
        for pr in closed:
            if not pr.get("merged_at") or _ts(pr["merged_at"]) < since:
                continue
            created = _ts(pr["created_at"])
            merged = _ts(pr["merged_at"])
            raw.merged_prs += 1
            raw.cycle_times.append(_hours(created, merged))

            pr_path = f"/repos/{repo}/pulls/{pr['number']}"
            commits = self._get(client, f"{pr_path}/commits", {"per_page": 100})
            authored = [_ts(c["commit"]["author"]["date"]) for c in commits if c.get("commit")]
            if authored:
                raw.lead_times.append(_hours(min(authored), merged))

            author = (pr.get("user") or {}).get("login")
            reviews = self._get(client, f"{pr_path}/reviews", {"per_page": 100})
            review_times = [
                _ts(r["submitted_at"])
                for r in reviews
                if r.get("submitted_at")
                and r.get("state") != "PENDING"
                and (r.get("user") or {}).get("login") != author
            ]
            if review_times:
                raw.review_turnarounds.append(_hours(created, min(review_times)))
            else:
                raw.unreviewed += 1

        for c in self._paginate(
            client,
            f"/repos/{repo}/commits",
            {"since": since.isoformat(), "sha": default_branch},
            label=f"{repo} commits",
            raw=raw,
        ):
            raw.commits += 1
            login = (c.get("author") or {}).get("login")
            email = ((c.get("commit") or {}).get("author") or {}).get("email")
            if login or email:
                raw.authors.add(login or email)

        raw.open_prs += sum(
            1
            for _ in self._paginate(
                client, f"/repos/{repo}/pulls", {"state": "open"}, label=f"{repo} open PRs", raw=raw
            )
        )

    def _get(self, client: httpx.Client, path: str, params: dict[str, Any] | None = None) -> Any:
        response = client.get(path, params=params)
        if response.status_code != 200:
            raise CollectorError(f"GitHub returned {response.status_code} for {path}")
        return response.json()

    def _paginate(
        self,
        client: httpx.Client,
        path: str,
        params: dict[str, Any],
        label: str,
        raw: _Raw,
        stop: Callable[[dict[str, Any]], bool] | None = None,
    ) -> Iterator[dict[str, Any]]:
        for page in range(1, self.max_pages + 1):
            items = self._get(client, path, {**params, "per_page": 100, "page": page})
            for item in items:
                if stop and stop(item):
                    return
                yield item
            if len(items) < 100:
                return
        raw.notes.append(
            f"{label}: stopped after {self.max_pages} pages; values may be undercounted."
        )


def _mock_dora() -> DoraMetrics:
    return DoraMetrics(
        deployment_frequency=0.8,
        lead_time_hours=18.5,
        change_failure_rate=4.2,
        mttr_hours=2.1,
        source="sample",
        notes=[NOTE_SAMPLE],
    )


def _mock_space() -> SpaceMetrics:
    return SpaceMetrics(
        satisfaction_score=74.0,
        pr_throughput=42,
        review_turnaround_hours=6.3,
        unreviewed_prs=2,
        commit_frequency=3.2,
        wip_count=8,
        cycle_time_hours=22.4,
        source="sample",
        notes=[NOTE_SAMPLE],
    )
