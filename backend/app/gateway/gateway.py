"""The gateway: the one entry point every agent and workflow uses to call a model."""

import logging
import time
from collections.abc import Sequence
from functools import lru_cache
from typing import Protocol

from app.config import get_settings
from app.gateway.pricing import cost_usd
from app.gateway.provider import AnthropicProvider
from app.gateway.tiers import TIER_POLICIES, Tier, TierPolicy
from app.gateway.types import CallRecord, CallRecorder, Completion, Message, ProviderReply

logger = logging.getLogger("app.gateway")


class ModelProvider(Protocol):
    """Anything that can send one request to a model. In the app: AnthropicProvider."""

    def send(
        self,
        policy: TierPolicy,
        *,
        messages: list[Message],
        system: str | None,
        max_tokens: int,
    ) -> ProviderReply: ...


def log_call_record(record: CallRecord) -> None:
    """The default recorder: one log line per call."""
    logger.info(
        "model call caller=%s tier=%s model=%s outcome=%s input_tokens=%d "
        "output_tokens=%d cost_usd=%.6f latency_ms=%d",
        record.caller,
        record.tier,
        record.model,
        record.outcome,
        record.input_tokens,
        record.output_tokens,
        record.cost_usd,
        record.latency_ms,
    )


class Gateway:
    def __init__(
        self,
        provider: ModelProvider,
        recorders: Sequence[CallRecorder] = (log_call_record,),
    ) -> None:
        self._provider = provider
        self._recorders = list(recorders)

    def complete(
        self,
        *,
        caller: str,
        tier: Tier,
        messages: list[Message],
        system: str | None = None,
        max_tokens: int = 16_000,
    ) -> Completion:
        """Send one request on the given tier and return one answer.

        `caller` names the component making the call (e.g. "tutor"), for cost tracking.
        Raises a GatewayError (from app.gateway.errors) if the call fails.
        """
        policy = TIER_POLICIES[tier]
        started = time.monotonic()
        try:
            reply = self._provider.send(
                policy, messages=messages, system=system, max_tokens=max_tokens
            )
        except Exception as error:  # normally a GatewayError; recorded either way
            self._record(
                CallRecord(
                    caller=caller,
                    tier=tier,
                    model=policy.model,
                    outcome=type(error).__name__,
                    input_tokens=0,
                    output_tokens=0,
                    cost_usd=0.0,
                    latency_ms=_ms_since(started),
                    error=str(error),
                )
            )
            raise

        completion = Completion(
            text=reply.text,
            stop_reason=reply.stop_reason,
            tier=tier,
            model=policy.model,
            input_tokens=reply.input_tokens,
            output_tokens=reply.output_tokens,
            cost_usd=cost_usd(policy.model, reply.input_tokens, reply.output_tokens),
            latency_ms=_ms_since(started),
            request_id=reply.request_id,
        )
        self._record(
            CallRecord(
                caller=caller,
                tier=tier,
                model=policy.model,
                outcome="ok",
                input_tokens=completion.input_tokens,
                output_tokens=completion.output_tokens,
                cost_usd=completion.cost_usd,
                latency_ms=completion.latency_ms,
                stop_reason=completion.stop_reason,
                request_id=completion.request_id,
            )
        )
        return completion

    def _record(self, record: CallRecord) -> None:
        # A failing recorder (e.g. tracing being down) must never fail the model call.
        for recorder in self._recorders:
            try:
                recorder(record)
            except Exception:
                logger.exception("call recorder %r failed", recorder)


def _ms_since(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


@lru_cache
def get_gateway() -> Gateway:
    """The app's shared gateway, talking to Anthropic with credentials from settings."""
    return Gateway(AnthropicProvider(api_key=get_settings().anthropic_api_key))
