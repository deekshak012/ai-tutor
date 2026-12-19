"""Model prices, used to turn each call's token counts into an estimated cost.

Prices change, so treat the computed cost as an estimate to check against the invoice.
"""

from dataclasses import dataclass

PRICES_AS_OF = "2026-11-03"  # Anthropic first-party API list prices


@dataclass(frozen=True)
class ModelPrice:
    input_per_mtok: float  # US dollars per million input tokens
    output_per_mtok: float  # US dollars per million output tokens
    # Some models charge more once a prompt is larger than a threshold.
    long_prompt_threshold: int | None = None
    long_input_per_mtok: float | None = None
    long_output_per_mtok: float | None = None


PRICES: dict[str, ModelPrice] = {
    "claude-opus-5-5": ModelPrice(input_per_mtok=4.00, output_per_mtok=20.00),
    "claude-sonnet-5-5": ModelPrice(input_per_mtok=2.00, output_per_mtok=10.00),
    "claude-haiku-5-5": ModelPrice(
        input_per_mtok=0.10,
        output_per_mtok=0.50,
        long_prompt_threshold=100_000,
        long_input_per_mtok=0.50,
        long_output_per_mtok=2.50,
    ),
}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Estimated cost of one call in US dollars."""
    price = PRICES[model]
    input_rate, output_rate = price.input_per_mtok, price.output_per_mtok
    if price.long_prompt_threshold is not None and input_tokens > price.long_prompt_threshold:
        input_rate = price.long_input_per_mtok or input_rate
        output_rate = price.long_output_per_mtok or output_rate
    return (input_tokens * input_rate + output_tokens * output_rate) / 1_000_000
