"""Team health narrative generation.

The score is computed deterministically. A model, when configured, writes
prose around those numbers only. It is told which metrics were not measured
and must not estimate them.
"""

from __future__ import annotations

import os

from teamhealth.models.metrics import TeamScore


def _fmt(value: float | int | None, spec: str = ".1f", unit: str = "") -> str:
    if value is None:
        return "not measured"
    return f"{value:{spec}}{unit}"


def _facts(score: TeamScore) -> str:
    d, s = score.dora, score.space
    lines = [
        f"Team: {score.team}",
        f"Data source: {score.source}",
        f"Overall health score: {_fmt(score.score, 'd', '/100')} ({score.band} band)",
        f"DORA score: {_fmt(score.dora_score, 'd', '/100')}",
        f"SPACE score: {_fmt(score.space_score, 'd', '/100')}",
        f"Deployment frequency (merge proxy): {_fmt(d.deployment_frequency, '.2f', '/day')}",
        f"Lead time, first commit to merge: {_fmt(d.lead_time_hours, '.1f', ' hours')}",
        f"Change failure rate: {_fmt(d.change_failure_rate, '.1f', '%')}",
        f"MTTR: {_fmt(d.mttr_hours, '.1f', ' hours')}",
        f"Satisfaction: {_fmt(s.satisfaction_score, '.0f', '/100')}",
        f"PRs merged: {_fmt(s.pr_throughput, 'd')}",
        f"Review turnaround: {_fmt(s.review_turnaround_hours, '.1f', ' hours')}",
        f"Merged without independent review: {_fmt(s.unreviewed_prs, 'd')}",
        f"Cycle time, PR opened to merged: {_fmt(s.cycle_time_hours, '.1f', ' hours')}",
        f"Open PRs: {_fmt(s.wip_count, 'd')}",
    ]
    return "\n".join(lines)


def generate_narrative(score: TeamScore, industry: str = "fintech") -> str:
    """Generate a weekly team health narrative. Falls back to a template without a key."""
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        return _fallback_narrative(score, industry)

    try:
        from openai import OpenAI

        client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)

        prompt = f"""You are an engineering director writing a weekly team health summary for a {industry} engineering team.

{_facts(score)}

Not measured: {", ".join(score.unmeasured) or "none"}

Write a 3-paragraph summary that states the overall status, names the one or two areas that most need attention using only the numbers above, and recommends next steps. Do not estimate or invent any metric marked "not measured"; say it is not measured if it matters. If the data source is "sample", say the figures are sample data."""

        message = client.chat.completions.create(
            model="openrouter/free",
            max_tokens=500,
            messages=[{"role": "user", "content": prompt}],
        )
        return message.choices[0].message.content

    except Exception:
        return _fallback_narrative(score, industry)


def _fallback_narrative(score: TeamScore, industry: str) -> str:
    lines = [f"## {score.team} - Weekly Health Summary", ""]
    if score.source == "sample":
        lines += [
            "*Sample data. No GitHub token is configured, so these figures are illustrative.*",
            "",
        ]
    lines += [
        f"**Overall**: {_fmt(score.score, 'd', '/100')} ({score.band} band), "
        f"DORA {_fmt(score.dora_score, 'd', '/100')}, SPACE {_fmt(score.space_score, 'd', '/100')}.",
        "",
        _facts(score),
    ]
    if score.unmeasured:
        lines += ["", f"**Not measured**: {', '.join(score.unmeasured)}."]
    return "\n".join(lines) + "\n"
