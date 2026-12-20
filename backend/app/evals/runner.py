"""The eval runner: run a workflow over a dataset, score each output, and decide pass/fail.

For each dataset item it validates the input against the workflow's input contract,
runs the workflow, validates the output against the output contract, and scores it.
Then it averages each score across items and fails the run if any average is below
its scorer's minimum.

With a Langfuse client, each item becomes one trace (holding the item's input, output
and scores, plus any model calls the workflow made, nested inside it), and all the
traces of one run share a Langfuse session.
"""

import contextlib
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from langfuse import Langfuse, propagate_attributes

from app.evals.suite import DatasetItem, EvalSuite, load_dataset


@dataclass
class ItemResult:
    item_id: str
    scores: dict[str, float]
    output: dict[str, Any] | None = None
    error: str | None = None  # set when the workflow or a scorer failed on this item


@dataclass
class EvalReport:
    suite: str
    dataset: str
    dataset_version: str
    run_id: str
    items: list[ItemResult]
    averages: dict[str, float]
    minimums: dict[str, float]
    failures: list[str] = field(default_factory=list)  # one line per score below its minimum

    @property
    def passed(self) -> bool:
        return not self.failures


def run_suite(suite: EvalSuite, langfuse: Langfuse | None = None) -> EvalReport:
    """Run every dataset item through the suite's workflow, score it, and gate the run."""
    dataset = load_dataset(suite)
    run_id = f"eval-{suite.name}-{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:6]}"

    # One Langfuse session per run, so a run's traces can be viewed together.
    with propagate_attributes(session_id=run_id) if langfuse else contextlib.nullcontext():
        items = [_run_item(suite, item, langfuse, dataset.version) for item in dataset.items]

    averages = {
        scorer.name: sum(result.scores[scorer.name] for result in items) / len(items)
        for scorer in suite.scorers
    }
    minimums = {scorer.name: scorer.minimum for scorer in suite.scorers}
    failures = [
        f"{name}: average {averages[name]:.3f} is below the minimum {minimum:.3f}"
        for name, minimum in minimums.items()
        if averages[name] < minimum
    ]
    return EvalReport(
        suite=suite.name,
        dataset=dataset.name,
        dataset_version=dataset.version,
        run_id=run_id,
        items=items,
        averages=averages,
        minimums=minimums,
        failures=failures,
    )


def _run_item(
    suite: EvalSuite, item: DatasetItem, langfuse: Langfuse | None, dataset_version: str
) -> ItemResult:
    if langfuse is None:
        return _score_item(suite, item)

    with langfuse.start_as_current_observation(
        as_type="span",
        name=f"eval.{suite.name}",
        input=item.input,
        metadata={"item_id": item.id, "dataset_version": dataset_version},
    ) as span:
        result = _score_item(suite, item)  # model calls made here nest under this span
        span.update(output=result.output, metadata={"expected": item.expected})
        if result.error:
            span.update(level="ERROR", status_message=result.error)
        for name, value in result.scores.items():
            span.score_trace(name=name, value=value)
    return result


def _score_item(suite: EvalSuite, item: DatasetItem) -> ItemResult:
    """Run the workflow on one item and score it. Any failure scores 0 on every scorer."""
    try:
        request = suite.input_model.model_validate(item.input)
        output = suite.output_model.model_validate(suite.target(request))
        scores = {}
        for scorer in suite.scorers:
            value = float(scorer.score(request, output, item.expected))
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"scorer {scorer.name!r} returned {value}, outside 0..1")
            scores[scorer.name] = value
    except Exception as error:  # a broken item is a score of 0, not a crashed run
        return ItemResult(
            item_id=item.id,
            scores={scorer.name: 0.0 for scorer in suite.scorers},
            error=f"{type(error).__name__}: {error}",
        )
    return ItemResult(item_id=item.id, scores=scores, output=output.model_dump(mode="json"))


def format_report(report: EvalReport) -> str:
    """A plain-text summary for the terminal and the CI log."""
    lines = [
        f"Eval {report.suite}: dataset {report.dataset} v{report.dataset_version}, "
        f"{len(report.items)} items (run {report.run_id})",
        "",
    ]
    for result in report.items:
        scores = "  ".join(f"{name}={value:.2f}" for name, value in result.scores.items())
        error = f"  ERROR {result.error}" if result.error else ""
        lines.append(f"  {result.item_id:<24} {scores}{error}")
    lines.append("")
    for name, average in report.averages.items():
        minimum = report.minimums[name]
        verdict = "ok" if average >= minimum else "BELOW MINIMUM"
        lines.append(f"  {name}: average {average:.3f}, minimum {minimum:.3f}  {verdict}")
    lines.append("")
    lines.append("PASS" if report.passed else "FAIL: " + "; ".join(report.failures))
    return "\n".join(lines)
