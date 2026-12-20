"""The eval runner's self-test (QA-01): it runs a trivial fixture workflow over a dataset,
scores it, fails on a drop below a minimum, and records items and scores in Langfuse.
"""

import json
import uuid
from dataclasses import replace
from pathlib import Path

import pytest
from langfuse import Langfuse
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app.evals import __main__ as cli
from app.evals import placeholder
from app.evals.runner import format_report, run_suite
from app.evals.suite import DatasetError, Scorer, load_dataset
from app.gateway import Gateway, Tier
from app.gateway.tracing import LangfuseTracer
from tests.fakes import PROMPT, QUESTION, FakeProvider

GOOD = placeholder.SUITE


def _off_by_one(request: placeholder.WordCountInput) -> placeholder.WordCountOutput:
    return placeholder.WordCountOutput(words=len(request.text.split()) + 1)


def _write_dataset(tmp_path: Path, items: list[dict]) -> Path:
    path = tmp_path / "dataset.json"
    path.write_text(json.dumps({"name": "test", "version": "1", "items": items}))
    return path


# --- Running and gating ---


def test_the_placeholder_suite_passes() -> None:
    report = run_suite(GOOD)

    assert report.passed
    assert report.averages == {"exact_word_count": 1.0}
    assert [r.item_id for r in report.items] == ["one-word", "sentence", "extra-spaces", "empty"]
    assert report.items[1].output == {"words": 4}


def test_a_regression_below_the_minimum_fails_the_run() -> None:
    report = run_suite(replace(GOOD, target=_off_by_one))

    assert not report.passed
    assert report.averages == {"exact_word_count": 0.0}
    assert report.failures == ["exact_word_count: average 0.000 is below the minimum 1.000"]
    assert format_report(report).endswith(
        "FAIL: exact_word_count: average 0.000 is below the minimum 1.000"
    )


def test_a_run_above_a_lower_minimum_passes_even_if_some_items_miss() -> None:
    def wrong_only_when_empty(request):
        return placeholder.WordCountOutput(words=len(request.text.split()) or 99)

    lenient = replace(
        GOOD,
        target=wrong_only_when_empty,
        scorers=[Scorer("exact_word_count", placeholder.exact_word_count, minimum=0.75)],
    )
    report = run_suite(lenient)

    assert report.averages == {"exact_word_count": 0.75}
    assert report.passed


def test_a_crashing_workflow_scores_zero_on_that_item_and_the_run_continues() -> None:
    def crashes_on_empty(request):
        if not request.text:
            raise RuntimeError("no text")
        return placeholder.count_words(request)

    report = run_suite(replace(GOOD, target=crashes_on_empty))

    by_id = {r.item_id: r for r in report.items}
    assert by_id["empty"].scores == {"exact_word_count": 0.0}
    assert by_id["empty"].error == "RuntimeError: no text"
    assert by_id["sentence"].scores == {"exact_word_count": 1.0}
    assert not report.passed


def test_output_that_breaks_the_output_contract_is_an_item_error() -> None:
    report = run_suite(replace(GOOD, target=lambda request: {"word_count": 3}))

    assert all(r.error and r.error.startswith("ValidationError") for r in report.items)
    assert not report.passed


def test_a_scorer_outside_zero_to_one_is_an_item_error() -> None:
    broken = replace(GOOD, scorers=[Scorer("broken", lambda i, o, e: 2.0, minimum=0.5)])
    report = run_suite(broken)

    assert "outside 0..1" in report.items[0].error


# --- The dataset and the input contract ---


def test_the_placeholder_dataset_matches_its_input_contract() -> None:
    dataset = load_dataset(GOOD)
    assert (dataset.name, dataset.version, len(dataset.items)) == ("placeholder", "1", 4)


def test_a_dataset_item_that_breaks_the_input_contract_stops_the_run(tmp_path) -> None:
    path = _write_dataset(tmp_path, [{"id": "bad", "input": {"txt": "hi"}, "expected": {}}])

    with pytest.raises(DatasetError, match="item 'bad' doesn't match WordCountInput"):
        run_suite(replace(GOOD, dataset_path=path))


@pytest.mark.parametrize(
    "items, message",
    [
        ([], "has no items"),
        (
            [
                {"id": "a", "input": {"text": "x"}, "expected": {"words": 1}},
                {"id": "a", "input": {"text": "y"}, "expected": {"words": 1}},
            ],
            "unique",
        ),
    ],
    ids=["empty", "duplicate-ids"],
)
def test_unusable_datasets_are_rejected(tmp_path, items, message) -> None:
    path = _write_dataset(tmp_path, items)
    with pytest.raises(DatasetError, match=message):
        load_dataset(replace(GOOD, dataset_path=path))


# --- The command line: the exit code is what CI sees ---


@pytest.fixture
def no_langfuse(monkeypatch) -> None:
    """Keep CLI tests from sending runs to a real Langfuse, even if keys are in backend/.env."""
    monkeypatch.setattr(cli, "langfuse_client_from_settings", lambda settings: None)


def test_cli_exits_0_when_the_suite_passes(no_langfuse, capsys) -> None:
    assert cli.main(["placeholder"]) == 0
    assert capsys.readouterr().out.rstrip().endswith("PASS")


def test_cli_exits_1_on_a_regression(no_langfuse, monkeypatch) -> None:
    regressed = replace(GOOD, name="regressed", target=_off_by_one)
    monkeypatch.setitem(cli.SUITES, "regressed", regressed)
    assert cli.main(["regressed"]) == 1


def test_cli_exits_2_when_the_dataset_is_unusable(no_langfuse, monkeypatch, tmp_path) -> None:
    missing = replace(GOOD, name="missing", dataset_path=tmp_path / "missing.json")
    monkeypatch.setitem(cli.SUITES, "missing", missing)
    assert cli.main(["missing"]) == 2


def test_cli_exits_2_not_1_when_the_runner_itself_crashes(no_langfuse, monkeypatch) -> None:
    def crash(*args, **kwargs):
        raise RuntimeError("bug in the runner")

    monkeypatch.setattr(cli, "run_suite", crash)
    assert cli.main(["placeholder"]) == 2


# --- Suites must check something ---


@pytest.mark.parametrize(
    "scorers, message",
    [
        ([], "at least one scorer"),
        (
            [
                Scorer("same", lambda i, o, e: 0.0, minimum=0.9),
                Scorer("same", lambda i, o, e: 1.0, minimum=0.1),
            ],
            "same name",
        ),
    ],
    ids=["no-scorers", "duplicate-names"],
)
def test_a_suite_that_would_pass_without_checking_is_rejected(scorers, message) -> None:
    with pytest.raises(ValueError, match=message):
        replace(GOOD, scorers=scorers)


# --- Langfuse: one trace per item, with its scores, in one session per run ---


@pytest.fixture
def langfuse(monkeypatch):
    """A real Langfuse client whose spans land in memory and whose scores are captured."""
    exporter = InMemorySpanExporter()
    client = Langfuse(
        public_key=f"pk-lf-test-{uuid.uuid4()}",
        secret_key="sk-lf-test",
        base_url="http://localhost:1",
        tracer_provider=TracerProvider(),
        span_exporter=exporter,
    )
    scores: list[dict] = []
    monkeypatch.setattr(client, "create_score", lambda **score: scores.append(score))
    yield client, exporter, scores
    client.shutdown()


def test_each_item_becomes_a_trace_with_its_scores_in_one_session(langfuse) -> None:
    client, exporter, scores = langfuse

    report = run_suite(GOOD, client)
    client.flush()

    spans = exporter.get_finished_spans()
    assert [span.name for span in spans] == ["eval.placeholder"] * 4
    assert {span.attributes["session.id"] for span in spans} == {report.run_id}
    trace_ids = {format(span.context.trace_id, "032x") for span in spans}
    assert len(trace_ids) == 4
    assert {(s["name"], s["value"]) for s in scores} == {("exact_word_count", 1.0)}
    assert {s["trace_id"] for s in scores} == trace_ids


def test_model_calls_made_by_the_workflow_nest_inside_the_item_trace(langfuse) -> None:
    client, exporter, _ = langfuse
    gateway = Gateway(FakeProvider(), recorders=[], tracer=LangfuseTracer(client))

    def calls_a_model(request):
        gateway.complete(caller="test", prompt_ref=PROMPT, tier=Tier.FAST, messages=QUESTION)
        return placeholder.count_words(request)

    run_suite(replace(GOOD, target=calls_a_model), client)
    client.flush()

    spans = exporter.get_finished_spans()
    items = {span.context.span_id: span for span in spans if span.name == "eval.placeholder"}
    generations = [span for span in spans if span.name == PROMPT.name]
    assert len(generations) == 4
    assert all(g.parent and g.parent.span_id in items for g in generations)
