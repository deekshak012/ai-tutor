"""Test doubles shared by the gateway and tracing tests."""

import time

from app.gateway import PromptRef, TierPolicy
from app.gateway.types import Message, ProviderReply

QUESTION: list[Message] = [{"role": "user", "content": "What is a p-value?"}]
PROMPT = PromptRef("tutor.reply", "3")


class FakeProvider:
    """Stands in for AnthropicProvider: remembers what it was asked, returns a fixed reply."""

    def __init__(self, error: Exception | None = None, delay_seconds: float = 0.0) -> None:
        self.error = error
        self.delay_seconds = delay_seconds
        self.policies: list[TierPolicy] = []

    def send(self, policy, *, messages, system, max_tokens) -> ProviderReply:
        self.policies.append(policy)
        time.sleep(self.delay_seconds)
        if self.error:
            raise self.error
        return ProviderReply(
            text="An answer.",
            stop_reason="end_turn",
            input_tokens=1_850,
            output_tokens=210,
            request_id="req_123",
        )
