"""Gateway behaviour with a fake provider: tier selection, usage records, cost."""

import logging

import pytest

from app.gateway import (
    TIER_POLICIES,
    CallRecord,
    Gateway,
    ModelUnavailableError,
    Tier,
    TierPolicy,
)
from app.gateway.pricing import PRICES, cost_usd
from app.gateway.types import Message, ProviderReply
from app.logging_config import configure_logging

QUESTION: list[Message] = [{"role": "user", "content": "What is a p-value?"}]


class FakeProvider:
    """Stands in for AnthropicProvider: remembers what it was asked, returns a fixed reply."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.policies: list[TierPolicy] = []

    def send(self, policy, *, messages, system, max_tokens) -> ProviderReply:
        self.policies.append(policy)
        if self.error:
            raise self.error
        return ProviderReply(
            text="An answer.",
            stop_reason="end_turn",
            input_tokens=1_850,
            output_tokens=210,
            request_id="req_123",
        )


@pytest.mark.parametrize("tier", list(Tier))
def test_each_call_uses_the_policy_of_the_requested_tier(tier: Tier) -> None:
    provider = FakeProvider()
    completion = Gateway(provider, recorders=[]).complete(
        caller="test", tier=tier, messages=QUESTION
    )

    assert provider.policies == [TIER_POLICIES[tier]]
    assert completion.tier == tier
    assert completion.model == TIER_POLICIES[tier].model


def test_a_successful_call_records_tokens_and_cost() -> None:
    records: list[CallRecord] = []
    completion = Gateway(FakeProvider(), recorders=[records.append]).complete(
        caller="tutor", tier=Tier.FAST, messages=QUESTION
    )

    assert completion.text == "An answer."
    assert len(records) == 1
    record = records[0]
    assert (record.caller, record.tier, record.outcome) == ("tutor", Tier.FAST, "ok")
    assert (record.input_tokens, record.output_tokens) == (1_850, 210)
    assert record.cost_usd == pytest.approx(cost_usd("claude-haiku-5-5", 1_850, 210))
    assert record.cost_usd == completion.cost_usd > 0
    assert record.request_id == "req_123"


def test_a_failed_call_is_recorded_and_the_gateway_error_reaches_the_caller() -> None:
    records: list[CallRecord] = []
    gateway = Gateway(
        FakeProvider(error=ModelUnavailableError("overloaded", status_code=529)),
        recorders=[records.append],
    )

    with pytest.raises(ModelUnavailableError):
        gateway.complete(caller="tutor", tier=Tier.FAST, messages=QUESTION)

    assert len(records) == 1
    assert records[0].outcome == "ModelUnavailableError"
    assert records[0].cost_usd == 0.0


def test_an_unexpected_error_is_still_recorded_and_reraised() -> None:
    records: list[CallRecord] = []
    gateway = Gateway(FakeProvider(error=RuntimeError("bug")), recorders=[records.append])

    with pytest.raises(RuntimeError):
        gateway.complete(caller="tutor", tier=Tier.FAST, messages=QUESTION)

    assert [r.outcome for r in records] == ["RuntimeError"]


def test_the_default_recorder_writes_one_info_line_per_call(caplog) -> None:
    with caplog.at_level(logging.INFO, logger="app.gateway"):
        Gateway(FakeProvider()).complete(caller="tutor", tier=Tier.FAST, messages=QUESTION)

    lines = [r for r in caplog.records if r.name == "app.gateway"]
    assert len(lines) == 1
    assert lines[0].levelno == logging.INFO
    assert "caller=tutor tier=fast model=claude-haiku-5-5 outcome=ok" in lines[0].getMessage()


def test_the_app_shows_gateway_info_logs() -> None:
    configure_logging()
    app_logger = logging.getLogger("app")
    assert logging.getLogger("app.gateway").isEnabledFor(logging.INFO)
    assert app_logger.handlers


def test_a_broken_recorder_does_not_break_the_call() -> None:
    def broken_recorder(record: CallRecord) -> None:
        raise RuntimeError("tracing is down")

    records: list[CallRecord] = []
    gateway = Gateway(FakeProvider(), recorders=[broken_recorder, records.append])
    completion = gateway.complete(caller="tutor", tier=Tier.FAST, messages=QUESTION)

    assert completion.text == "An answer."
    assert len(records) == 1


def test_every_tier_model_has_a_price() -> None:
    for policy in TIER_POLICIES.values():
        assert policy.model in PRICES


def test_cost_uses_per_million_token_prices() -> None:
    # Opus 5.5: $4 per million input tokens, $20 per million output tokens.
    assert cost_usd("claude-opus-5-5", 1_000_000, 0) == pytest.approx(4.00)
    assert cost_usd("claude-opus-5-5", 0, 1_000_000) == pytest.approx(20.00)


def test_long_prompts_switch_to_the_higher_price_where_a_model_has_one() -> None:
    # Haiku 5.5 charges more once a prompt is over 100K tokens.
    assert cost_usd("claude-haiku-5-5", 100_000, 0) == pytest.approx(0.01)
    assert cost_usd("claude-haiku-5-5", 100_001, 0) == pytest.approx(100_001 * 0.50 / 1e6)
