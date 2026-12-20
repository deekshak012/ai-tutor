"""The placeholder eval: a trivial fixture workflow that lets the runner test itself.

It counts words, so it needs no model calls and costs nothing, which means it can run
in CI on every PR. Real workflows add their own suites (starting with the test courses
in M05) the same way.
"""

from pathlib import Path

from pydantic import BaseModel

from app.evals.suite import EvalSuite, Scorer


class WordCountInput(BaseModel):
    text: str


class WordCountOutput(BaseModel):
    words: int


def count_words(request: WordCountInput) -> WordCountOutput:
    """The fixture workflow under test."""
    return WordCountOutput(words=len(request.text.split()))


def exact_word_count(request: WordCountInput, output: WordCountOutput, expected: dict) -> float:
    return 1.0 if output.words == expected["words"] else 0.0


SUITE = EvalSuite(
    name="placeholder",
    dataset_path=Path(__file__).parent / "datasets" / "placeholder.json",
    input_model=WordCountInput,
    output_model=WordCountOutput,
    target=count_words,
    scorers=[Scorer("exact_word_count", exact_word_count, minimum=1.0)],
)
