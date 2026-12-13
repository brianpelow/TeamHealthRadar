"""Pydantic models for team health metrics.

A metric that was not measured is None, never a default number. Each metrics
object records where its values came from (`source`) and why anything is
missing (`notes`).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Source = Literal["github", "sample"]
UNMEASURED = "unmeasured"


class DoraMetrics(BaseModel):
    """DORA four key metrics, measured from GitHub where GitHub can support them."""

    deployment_frequency: float | None = Field(
        None,
        description=(
            "PRs merged to the default branch per day. A proxy for deployment "
            "frequency, because no deployment source is connected."
        ),
    )
    lead_time_hours: float | None = Field(
        None,
        description=(
            "Average hours from a PR's first commit to its merge (proxy for commit to deploy)"
        ),
    )
    change_failure_rate: float | None = Field(
        None,
        description=(
            "Percentage of deployments causing failures. Needs a deployment or incident source."
        ),
    )
    mttr_hours: float | None = Field(
        None,
        description="Mean time to restore in hours. Needs an incident source.",
    )
    source: Source = "github"
    notes: list[str] = Field(default_factory=list)

    @property
    def deployment_band(self) -> str:
        if self.deployment_frequency is None:
            return UNMEASURED
        if self.deployment_frequency >= 1.0:
            return "elite"
        elif self.deployment_frequency >= 1 / 7:
            return "high"
        elif self.deployment_frequency >= 1 / 30:
            return "medium"
        return "low"

    @property
    def lead_time_band(self) -> str:
        if self.lead_time_hours is None:
            return UNMEASURED
        if self.lead_time_hours <= 1:
            return "elite"
        elif self.lead_time_hours <= 24:
            return "high"
        elif self.lead_time_hours <= 168:
            return "medium"
        return "low"

    @property
    def failure_rate_band(self) -> str:
        if self.change_failure_rate is None:
            return UNMEASURED
        if self.change_failure_rate <= 5:
            return "elite"
        elif self.change_failure_rate <= 10:
            return "high"
        elif self.change_failure_rate <= 15:
            return "medium"
        return "low"

    @property
    def mttr_band(self) -> str:
        if self.mttr_hours is None:
            return UNMEASURED
        if self.mttr_hours <= 1:
            return "elite"
        elif self.mttr_hours <= 24:
            return "high"
        elif self.mttr_hours <= 168:
            return "medium"
        return "low"


class SpaceMetrics(BaseModel):
    """SPACE framework signals that GitHub activity can support."""

    satisfaction_score: float | None = Field(
        None,
        description=(
            "0-100 satisfaction from a developer survey. GitHub activity cannot measure this."
        ),
    )
    pr_throughput: int | None = Field(None, description="PRs merged in the period")
    review_turnaround_hours: float | None = Field(
        None,
        description="Average hours from PR opened to first review by someone other than the author",
    )
    unreviewed_prs: int | None = Field(
        None, description="Merged PRs with no review from anyone other than the author"
    )
    commit_frequency: float | None = Field(None, description="Commits per active author per day")
    wip_count: int | None = Field(None, description="Open PRs at collection time")
    cycle_time_hours: float | None = Field(
        None, description="Average hours from PR opened to merged"
    )
    source: Source = "github"
    notes: list[str] = Field(default_factory=list)


class TeamScore(BaseModel):
    """Composite team health score, computed only from measured components."""

    team: str
    score: int | None = Field(
        None, description="Overall health score 0-100, None if nothing was measured"
    )
    dora_score: int | None = Field(None, description="DORA component score 0-100")
    space_score: int | None = Field(None, description="SPACE component score 0-100")
    trend: str = Field("stable", description="improving/stable/declining")
    band: str = Field("medium", description="elite/high/medium/low/unmeasured")
    period_days: int = Field(30)
    source: Source = "github"
    measured: list[str] = Field(default_factory=list)
    unmeasured: list[str] = Field(default_factory=list)
    dora: DoraMetrics = Field(default_factory=DoraMetrics)
    space: SpaceMetrics = Field(default_factory=SpaceMetrics)
    narrative: str | None = None


class TeamConfig(BaseModel):
    """Configuration for a tracked team."""

    name: str
    github_repos: list[str] = Field(default_factory=list)
    jira_project: str = ""
    members: list[str] = Field(default_factory=list)
    industry: str = "fintech"
