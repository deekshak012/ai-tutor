"""The gateway's own request and response types. Callers never see provider objects."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, TypedDict

from app.gateway.tiers import Tier


class Message(TypedDict):
    role: Literal["user", "assistant"]
    content: str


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
# recorder once per call. Tracing (Langfuse) plugs in here as another recorder.
CallRecorder = Callable[[CallRecord], None]
