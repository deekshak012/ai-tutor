"""Smoke eval (PLAT-02): each tier returns a well-formed completion for a fixed prompt.

Calls the real model API (and costs a fraction of a cent), so it only runs when asked for:

    pytest -m smoke

Credentials come from ANTHROPIC_API_KEY or an `ant auth login` profile.
"""

import pytest

from app.gateway import Gateway, PromptRef, Tier
from app.gateway.provider import AnthropicProvider

pytestmark = pytest.mark.smoke

FIXED_PROMPT = "Reply with exactly one word, in lowercase: pong"


@pytest.mark.parametrize("tier", list(Tier))
def test_tier_returns_a_well_formed_completion(tier: Tier) -> None:
    gateway = Gateway(AnthropicProvider(), recorders=[])

    completion = gateway.complete(
        caller="smoke-eval",
        prompt_ref=PromptRef("smoke.pong", "1"),
        tier=tier,
        messages=[{"role": "user", "content": FIXED_PROMPT}],
        max_tokens=2_048,
    )

    assert completion.stop_reason == "end_turn"
    assert "pong" in completion.text.lower()
    assert completion.input_tokens > 0
    assert completion.output_tokens > 0
    assert completion.cost_usd > 0
