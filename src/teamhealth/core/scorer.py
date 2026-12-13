"""Team health scoring engine.

Scores average only the components that were measured. An unmeasured metric
is excluded and listed in TeamScore.unmeasured; it never counts as a default.
"""

from __future__ import annotations

from teamhealth.models.metrics import UNMEASURED, DoraMetrics, SpaceMetrics, TeamScore

BAND_SCORES = {"elite": 100, "high": 75, "medium": 50, "low": 25}


def _mean(scores: list[int]) -> int | None:
    return int(sum(scores) / len(scores)) if scores else None


def _dora_components(dora: DoraMetrics) -> dict[str, str]:
    return {
        "deployment_frequency": dora.deployment_band,
        "lead_time_hours": dora.lead_time_band,
        "change_failure_rate": dora.failure_rate_band,
        "mttr_hours": dora.mttr_band,
    }


def _space_components(space: SpaceMetrics) -> dict[str, int | None]:
    def tier(
        value: float | None, cuts: tuple[float, float, float], higher_is_better: bool
    ) -> int | None:
        if value is None:
            return None
        a, b, c = cuts
        if higher_is_better:
            return 100 if value >= a else 75 if value >= b else 50 if value >= c else 25
        return 100 if value <= a else 75 if value <= b else 50 if value <= c else 25

    return {
        "satisfaction_score": (
            None if space.satisfaction_score is None else min(100, int(space.satisfaction_score))
        ),
        "pr_throughput": tier(space.pr_throughput, (50, 20, 10), True),
        "review_turnaround_hours": tier(space.review_turnaround_hours, (4, 24, 72), False),
        "cycle_time_hours": tier(space.cycle_time_hours, (24, 72, 168), False),
    }


def score_dora(dora: DoraMetrics) -> int | None:
    """Convert measured DORA metrics to a 0-100 score. None if none were measured."""
    return _mean([BAND_SCORES[b] for b in _dora_components(dora).values() if b != UNMEASURED])


def score_space(space: SpaceMetrics) -> int | None:
    """Convert measured SPACE signals to a 0-100 score. None if none were measured."""
    return _mean([s for s in _space_components(space).values() if s is not None])


def compute_team_score(
    team: str,
    dora: DoraMetrics,
    space: SpaceMetrics,
    period_days: int = 30,
) -> TeamScore:
    """Compute a composite score from measured components only."""
    dora_score = score_dora(dora)
    space_score = score_space(space)

    if dora_score is not None and space_score is not None:
        overall: int | None = int(dora_score * 0.6 + space_score * 0.4)
    else:
        overall = dora_score if dora_score is not None else space_score

    if overall is None:
        band = UNMEASURED
    elif overall >= 85:
        band = "elite"
    elif overall >= 65:
        band = "high"
    elif overall >= 45:
        band = "medium"
    else:
        band = "low"

    measured: list[str] = []
    unmeasured: list[str] = []
    for name, b in _dora_components(dora).items():
        (unmeasured if b == UNMEASURED else measured).append(f"dora.{name}")
    for name, s in _space_components(space).items():
        (unmeasured if s is None else measured).append(f"space.{name}")

    return TeamScore(
        team=team,
        score=overall,
        dora_score=dora_score,
        space_score=space_score,
        trend="stable",
        band=band,
        period_days=period_days,
        source="sample" if "sample" in (dora.source, space.source) else "github",
        measured=measured,
        unmeasured=unmeasured,
        dora=dora,
        space=space,
    )
