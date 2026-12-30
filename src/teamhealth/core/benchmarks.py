"""Performance bands used by this tool.

The text matches the thresholds in models/metrics.py. They are adapted from the
four bands in DORA's 2023 report. DORA has since moved to five metrics and away
from fixed bands, and advises comparing a team with its own history.
"""

from __future__ import annotations

from pydantic import BaseModel


class BandDefinition(BaseModel):
    """Definition of a DORA performance band."""

    name: str
    deployment_frequency: str
    lead_time: str
    change_failure_rate: str
    mttr: str
    description: str


DORA_BANDS: list[BandDefinition] = [
    BandDefinition(
        name="elite",
        deployment_frequency="At least once per day",
        lead_time="1 hour or less",
        change_failure_rate="0-5%",
        mttr="1 hour or less",
        description="Top performers. Continuous delivery with high automation and confidence.",
    ),
    BandDefinition(
        name="high",
        deployment_frequency="At least once per week",
        lead_time="1 day or less",
        change_failure_rate="5-10%",
        mttr="1 day or less",
        description="Strong performers with mature delivery practices.",
    ),
    BandDefinition(
        name="medium",
        deployment_frequency="At least once per month",
        lead_time="1 week or less",
        change_failure_rate="10-15%",
        mttr="1 week or less",
        description="Developing teams with room to improve automation and deployment practices.",
    ),
    BandDefinition(
        name="low",
        deployment_frequency="Less than once per month",
        lead_time="More than 1 week",
        change_failure_rate="Above 15%",
        mttr="More than 1 week",
        description="Early-stage delivery maturity. Significant investment needed.",
    ),
]


def get_band(name: str) -> BandDefinition | None:
    return next((b for b in DORA_BANDS if b.name == name), None)


def get_all_bands() -> list[BandDefinition]:
    return DORA_BANDS
