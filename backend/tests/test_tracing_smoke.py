"""Trace-presence check (PLAT-03): a gateway call shows up in a real Langfuse project.

Talks to the real Langfuse API, so it only runs when asked for, and only when the
Langfuse keys are set (environment or backend/.env):

    pytest -m smoke

The model call itself is faked, so this checks Langfuse alone; the gateway smoke eval
covers the real model API.
"""

import time

import pytest

from app.config import Settings
from app.gateway import Gateway, PromptRef, Tier
from app.gateway.tracing import LangfuseCallSpan, LangfuseTracer, langfuse_tracer_from_settings
from tests.fakes import QUESTION, FakeProvider

pytestmark = pytest.mark.smoke


class RememberingTracer:
    """Wraps the real tracer and remembers each span, so the test knows the trace id."""

    def __init__(self, tracer: LangfuseTracer) -> None:
        self.tracer = tracer
        self.spans: list[LangfuseCallSpan] = []

    def start(self, prompt_ref: PromptRef) -> LangfuseCallSpan:
        span = self.tracer.start(prompt_ref)
        self.spans.append(span)
        return span


def test_a_gateway_call_is_visible_in_langfuse() -> None:
    tracer = langfuse_tracer_from_settings(Settings())
    if tracer is None:
        pytest.skip("set LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY to check Langfuse")
    remembering = RememberingTracer(tracer)
    gateway = Gateway(FakeProvider(delay_seconds=0.2), recorders=[], tracer=remembering)

    gateway.complete(
        caller="smoke-eval",
        prompt_ref=PromptRef("smoke.trace_check", "1"),
        tier=Tier.FAST,
        messages=QUESTION,
    )
    tracer.client.flush()

    # Langfuse processes what it receives asynchronously: poll until it's readable.
    trace_id = remembering.spans[0].trace_id
    deadline = time.monotonic() + 120
    observations = []
    while not observations and time.monotonic() < deadline:
        time.sleep(5)
        observations = tracer.client.api.observations.get_many(
            trace_id=trace_id, fields="core,basic,model,usage,metadata,metrics"
        ).data

    assert observations, f"trace {trace_id} did not appear in Langfuse within 2 minutes"
    [generation] = observations
    assert generation.type == "GENERATION"
    assert generation.name == "smoke.trace_check"
    assert generation.model == "claude-haiku-5-5"
    assert generation.usage_details["input"] == 1_850
    assert generation.usage_details["output"] == 210
    assert generation.metadata["tier"] == "fast"
    assert generation.metadata["prompt_version"] == "1"
    assert generation.latency is not None and generation.latency > 0
