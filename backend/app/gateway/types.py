"""The gateway's own request and response types. Callers never see provider objects."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, TypedDict

from app.gateway.tiers import Tier


class Message(TypedDict):
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class PromptRef:
    """Which prompt template, and which version of it, a call's messages were built from.

    Example: PromptRef("course_planner.draft_outline", "7"), shown as
    "course_planner.draft_outline@7". Every call names one, so every trace shows the
    prompt version that produced it.
    """

    name: str
    version: str

    def __str__(self) -> str:
        return f"{self.name}@{self.version}"


@dataclass(frozen=True)
class ProviderReply:
    """What the provider adapter hands back to the gateway after one successful call."""

    text: str
    stop_reason: str | None  # e.g. "end_turn", "max_tokens", "refusal"
    input_tokens: int
    output_tokens: int
    request_id: str | None


@dataclass(frozen=True)
class Completion:
    """What a caller gets back from the gateway."""

    text: str
    stop_reason: str | None
    tier: Tier
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_ms: int
    request_id: str | None


@dataclass(frozen=True)
class CallRecord:
    """One record per gateway call, successful or not. Recorders receive these."""

    caller: str
    prompt_ref: PromptRef
    tier: Tier
    model: str
    outcome: str  # "ok", or the name of the GatewayError subclass that was raised
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_ms: int
    stop_reason: str | None = None
    request_id: str | None = None
    error: str | None = None


# A recorder is any function that accepts a CallRecord. The gateway calls every
# recorder once per call, after the call. (Tracing needs to see the start of the call
# too, so it has its own hook: see app/gateway/tracing.py.)
CallRecorder = Callable[[CallRecord], None]
