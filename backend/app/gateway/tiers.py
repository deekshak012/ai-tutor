"""Model tiers: which model does each kind of job, and how patiently it is called.

Callers ask for a tier, never a model ID, so changing the model behind a tier is a
one-line change here.
"""

from dataclasses import dataclass
from enum import StrEnum


class Tier(StrEnum):
    STRONG = "strong"  # Course Planner, Reviewer: best reasoning, runs in the background
    MID = "mid"  # Researcher, Lesson Builder, Assessor: good output at volume
    FAST = "fast"  # Tutor: a learner is waiting


@dataclass(frozen=True)
class TierPolicy:
    """Everything the gateway needs to know to call a model for one tier."""

    model: str
    effort: str  # how much the model thinks before answering: "low", "medium" or "high"
    timeout_seconds: float  # limit for a single attempt
    max_retries: int  # extra attempts after a temporary failure (rate limit, overload, ...)


TIER_POLICIES: dict[Tier, TierPolicy] = {
    Tier.STRONG: TierPolicy(
        model="claude-opus-5-5", effort="high", timeout_seconds=600, max_retries=3
    ),
    Tier.MID: TierPolicy(
        model="claude-sonnet-5-5", effort="medium", timeout_seconds=300, max_retries=3
    ),
    Tier.FAST: TierPolicy(
        model="claude-haiku-5-5", effort="low", timeout_seconds=30, max_retries=1
    ),
}
