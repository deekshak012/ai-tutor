"""Tracing: every gateway call becomes one generation in Langfuse.

The gateway opens a span just before the model call and ends it just after, so the
span's start and end times are the call's real latency. Ending it attaches the call's
record: prompt name and version, tier, model, tokens, cost, and the error if it failed.

The Langfuse SDK sends finished spans in batches from a background thread, so a slow
or unreachable Langfuse never slows down or fails a model call. The prompt text and
the reply are deliberately not sent: how much learner data traces may hold is still
an open question.
"""

import logging
from typing import Protocol

from langfuse import Langfuse, LangfuseGeneration

from app.config import Settings
from app.gateway.types import CallRecord, PromptRef

logger = logging.getLogger("app.gateway")


class CallSpan(Protocol):
    """One traced model call: opened before the call, ended once with its record."""

    def end(self, record: CallRecord) -> None: ...


class CallTracer(Protocol):
    """Anything that can trace gateway calls. In the app: LangfuseTracer."""

    def start(self, prompt_ref: PromptRef) -> CallSpan: ...


class LangfuseTracer:
    def __init__(self, client: Langfuse) -> None:
        self.client = client

    def start(self, prompt_ref: PromptRef) -> "LangfuseCallSpan":
        # A generation with no parent starts a new trace. Naming it after the prompt
        # makes the Langfuse trace list read "tutor.reply", "course_planner.draft_outline", ...
        generation = self.client.start_observation(as_type="generation", name=prompt_ref.name)
        return LangfuseCallSpan(generation)


class LangfuseCallSpan:
    def __init__(self, generation: LangfuseGeneration) -> None:
        self._generation = generation
        self.trace_id = generation.trace_id

    def end(self, record: CallRecord) -> None:
        metadata = {
            "prompt_name": record.prompt_ref.name,
            "prompt_version": record.prompt_ref.version,
            "tier": record.tier.value,
            "caller": record.caller,
            "outcome": record.outcome,
            "stop_reason": record.stop_reason,
            "request_id": record.request_id,
        }
        try:
            self._generation.update(
                model=record.model,
                usage_details={"input": record.input_tokens, "output": record.output_tokens},
                # Our own price table's figure, so Langfuse doesn't need prices of its own.
                cost_details={"total": record.cost_usd},
                metadata={key: value for key, value in metadata.items() if value is not None},
            )
            if record.outcome != "ok":
                self._generation.update(level="ERROR", status_message=record.error)
        finally:
            self._generation.end()  # always end it, or the trace is never sent


def langfuse_client_from_settings(settings: Settings) -> Langfuse | None:
    """A Langfuse client, or None (nothing is sent) when the Langfuse keys aren't set."""
    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        logger.info(
            "LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY not set: nothing is sent to Langfuse"
        )
        return None
    try:
        return Langfuse(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            base_url=settings.langfuse_base_url,  # None means Langfuse Cloud, EU region
        )
    except Exception:
        # e.g. a malformed LANGFUSE_* setting. Tracing must never stop model calls.
        logger.exception("could not set up Langfuse: nothing is sent to Langfuse")
        return None


def langfuse_tracer_from_settings(settings: Settings) -> LangfuseTracer | None:
    """The app's tracer, or None (tracing off) when Langfuse isn't configured."""
    client = langfuse_client_from_settings(settings)
    return LangfuseTracer(client) if client else None
