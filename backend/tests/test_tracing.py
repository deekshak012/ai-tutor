"""Tracing: the gateway opens a span per call, and LangfuseTracer turns it into a generation.

The Langfuse tests use the real Langfuse SDK, but swap its network exporter for an
in-memory one, so we can read exactly what would be sent to Langfuse.
"""

import json
import uuid
from collections.abc import Iterator

import pytest
from langfuse import Langfuse
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app.config import Settings
from app.gateway import CallRecord, Gateway, ModelUnavailableError, PromptRef, Tier
from app.gateway.pricing import cost_usd
from app.gateway.tracing import LangfuseTracer, langfuse_tracer_from_settings
from tests.fakes import PROMPT, QUESTION, FakeProvider

# --- The gateway's side: one span per call, opened before it and ended after it ---


class FakeSpan:
    def __init__(self, prompt_ref: PromptRef, error: Exception | None = None) -> None:
        self.prompt_ref = prompt_ref
        self.error = error
        self.ended_with: list[CallRecord] = []

    def end(self, record: CallRecord) -> None:
        if self.error:
            raise self.error
        self.ended_with.append(record)


class FakeTracer:
    def __init__(
        self, start_error: Exception | None = None, end_error: Exception | None = None
    ) -> None:
        self.start_error = start_error
        self.end_error = end_error
        self.spans: list[FakeSpan] = []

    def start(self, prompt_ref: PromptRef) -> FakeSpan:
        if self.start_error:
            raise self.start_error
        span = FakeSpan(prompt_ref, error=self.end_error)
        self.spans.append(span)
        return span


def test_each_call_opens_one_span_and_ends_it_with_the_call_record() -> None:
    tracer = FakeTracer()
    Gateway(FakeProvider(), recorders=[], tracer=tracer).complete(
        caller="tutor", prompt_ref=PROMPT, tier=Tier.FAST, messages=QUESTION
    )

    assert len(tracer.spans) == 1
    span = tracer.spans[0]
    assert span.prompt_ref == PROMPT
    assert [r.outcome for r in span.ended_with] == ["ok"]
    assert span.ended_with[0].prompt_ref == PROMPT


def test_a_failed_call_still_ends_its_span_with_the_error() -> None:
    tracer = FakeTracer()
    gateway = Gateway(
        FakeProvider(error=ModelUnavailableError("overloaded", status_code=529)),
        recorders=[],
        tracer=tracer,
    )

    with pytest.raises(ModelUnavailableError):
        gateway.complete(caller="tutor", prompt_ref=PROMPT, tier=Tier.FAST, messages=QUESTION)

    [record] = tracer.spans[0].ended_with
    assert record.outcome == "ModelUnavailableError"
    assert record.error == "overloaded"


@pytest.mark.parametrize(
    "tracer",
    [
        FakeTracer(start_error=RuntimeError("Langfuse is down")),
        FakeTracer(end_error=RuntimeError("Langfuse is down")),
    ],
    ids=["fails-to-start", "fails-to-end"],
)
def test_a_broken_tracer_does_not_break_the_call(tracer: FakeTracer) -> None:
    records: list[CallRecord] = []
    gateway = Gateway(FakeProvider(), recorders=[records.append], tracer=tracer)

    completion = gateway.complete(
        caller="tutor", prompt_ref=PROMPT, tier=Tier.FAST, messages=QUESTION
    )

    assert completion.text == "An answer."
    assert len(records) == 1


# --- Langfuse's side: what a traced call looks like when it reaches Langfuse ---


@pytest.fixture
def langfuse() -> Iterator[tuple[Langfuse, InMemorySpanExporter]]:
    """A real Langfuse client whose spans land in memory instead of going over the network."""
    exporter = InMemorySpanExporter()
    client = Langfuse(
        public_key=f"pk-lf-test-{uuid.uuid4()}",  # the SDK keeps one client per public key
        secret_key="sk-lf-test",
        base_url="http://localhost:1",
        tracer_provider=TracerProvider(),
        span_exporter=exporter,
    )
    yield client, exporter
    client.shutdown()


def _exported_spans(client: Langfuse, exporter: InMemorySpanExporter) -> list[ReadableSpan]:
    client.flush()
    return list(exporter.get_finished_spans())


def _metadata(span: ReadableSpan) -> dict[str, str]:
    prefix = "langfuse.observation.metadata."
    return {
        key.removeprefix(prefix): json.loads(value)
        for key, value in span.attributes.items()
        if key.startswith(prefix)
    }


def test_a_call_becomes_a_langfuse_generation_with_prompt_version_tier_tokens_cost(
    langfuse,
) -> None:
    client, exporter = langfuse
    gateway = Gateway(FakeProvider(), recorders=[], tracer=LangfuseTracer(client))

    gateway.complete(caller="tutor", prompt_ref=PROMPT, tier=Tier.FAST, messages=QUESTION)

    [span] = _exported_spans(client, exporter)
    attributes = span.attributes
    assert span.name == "tutor.reply"
    assert attributes["langfuse.observation.type"] == "generation"
    assert attributes["langfuse.observation.model.name"] == "claude-haiku-5-5"
    assert json.loads(attributes["langfuse.observation.usage_details"]) == {
        "input": 1_850,
        "output": 210,
    }
    assert json.loads(attributes["langfuse.observation.cost_details"]) == {
        "total": pytest.approx(cost_usd("claude-haiku-5-5", 1_850, 210))
    }
    assert _metadata(span) == {
        "prompt_name": "tutor.reply",
        "prompt_version": "3",
        "tier": "fast",
        "caller": "tutor",
        "outcome": "ok",
        "stop_reason": "end_turn",
        "request_id": "req_123",
    }
    assert "langfuse.observation.level" not in attributes


def test_the_generation_spans_the_model_call_so_langfuse_shows_its_latency(langfuse) -> None:
    client, exporter = langfuse
    gateway = Gateway(FakeProvider(delay_seconds=0.05), recorders=[], tracer=LangfuseTracer(client))

    completion = gateway.complete(
        caller="tutor", prompt_ref=PROMPT, tier=Tier.FAST, messages=QUESTION
    )

    [span] = _exported_spans(client, exporter)
    span_ms = (span.end_time - span.start_time) / 1_000_000
    assert span_ms >= 50
    assert span_ms == pytest.approx(completion.latency_ms, abs=20)


def test_a_failed_call_becomes_an_error_generation(langfuse) -> None:
    client, exporter = langfuse
    gateway = Gateway(
        FakeProvider(error=ModelUnavailableError("overloaded", status_code=529)),
        recorders=[],
        tracer=LangfuseTracer(client),
    )

    with pytest.raises(ModelUnavailableError):
        gateway.complete(caller="tutor", prompt_ref=PROMPT, tier=Tier.FAST, messages=QUESTION)

    [span] = _exported_spans(client, exporter)
    assert span.attributes["langfuse.observation.level"] == "ERROR"
    assert span.attributes["langfuse.observation.status_message"] == "overloaded"
    assert _metadata(span)["outcome"] == "ModelUnavailableError"


def test_each_call_starts_its_own_trace(langfuse) -> None:
    client, exporter = langfuse
    gateway = Gateway(FakeProvider(), recorders=[], tracer=LangfuseTracer(client))

    for _ in range(2):
        gateway.complete(caller="tutor", prompt_ref=PROMPT, tier=Tier.FAST, messages=QUESTION)

    spans = _exported_spans(client, exporter)
    assert len({span.context.trace_id for span in spans}) == 2


# --- Wiring: tracing is on only when the Langfuse keys are set ---


def test_tracing_is_off_without_langfuse_keys() -> None:
    settings = Settings(_env_file=None, langfuse_public_key=None, langfuse_secret_key=None)
    assert langfuse_tracer_from_settings(settings) is None


def test_tracing_is_on_with_langfuse_keys() -> None:
    settings = Settings(
        _env_file=None,
        langfuse_public_key=f"pk-lf-test-{uuid.uuid4()}",
        langfuse_secret_key="sk-lf-test",
        langfuse_base_url="http://localhost:1",
    )
    tracer = langfuse_tracer_from_settings(settings)

    assert isinstance(tracer, LangfuseTracer)
    tracer.client.shutdown()


def test_a_langfuse_setup_failure_turns_tracing_off_instead_of_breaking_calls(
    monkeypatch, caplog
) -> None:
    monkeypatch.setenv("LANGFUSE_TIMEOUT", "")  # the SDK can't parse this, so setup raises
    settings = Settings(
        _env_file=None,
        langfuse_public_key=f"pk-lf-test-{uuid.uuid4()}",
        langfuse_secret_key="sk-lf-test",
    )

    assert langfuse_tracer_from_settings(settings) is None
    assert "could not set up Langfuse" in caplog.text
