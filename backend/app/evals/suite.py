"""What an eval is made of: a dataset, a target workflow with a defined input and output,
and scorers with a minimum each.

Every workflow that wants an eval describes itself as an EvalSuite. The runner
(app/evals/runner.py) knows nothing about any particular workflow.
"""

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError


class DatasetItem(BaseModel):
    id: str
    input: dict[str, Any]  # must match the suite's input model
    expected: Any  # whatever the scorers compare the output against


class Dataset(BaseModel):
    """A versioned list of test items, stored as a JSON file in git.

    Scores are only comparable within one version: changing or adding items means a
    new version.
    """

    name: str
    version: str
    description: str = ""
    items: list[DatasetItem]


@dataclass(frozen=True)
class Scorer:
    """Scores one output from 0.0 (wrong) to 1.0 (right).

    `score` receives the item's input, the workflow's output and the item's expected
    value. The run fails if the average score across all items is below `minimum`.
    """

    name: str
    score: Callable[[Any, Any, Any], float]
    minimum: float


@dataclass(frozen=True)
class EvalSuite:
    """Everything the runner needs to evaluate one workflow."""

    name: str
    dataset_path: Path
    input_model: type[BaseModel]  # the workflow's input contract
    output_model: type[BaseModel]  # the workflow's output contract
    target: Callable[[Any], Any]  # the workflow: takes an input_model, returns an output_model
    scorers: Sequence[Scorer]

    def __post_init__(self) -> None:
        # A suite with no scorers, or two scorers sharing a name, would pass without checking.
        names = [scorer.name for scorer in self.scorers]
        if not names:
            raise ValueError(f"eval suite {self.name!r} needs at least one scorer")
        if len(names) != len(set(names)):
            raise ValueError(f"eval suite {self.name!r} has scorers with the same name")


class DatasetError(Exception):
    """The dataset can't be used with this suite (bad file, or inputs that break the contract)."""


def load_dataset(suite: EvalSuite) -> Dataset:
    """Read the suite's dataset and check every item's input against the input contract.

    A bad dataset stops the run before anything is executed, rather than showing up as
    low scores.
    """
    try:
        dataset = Dataset.model_validate(json.loads(suite.dataset_path.read_text()))
    except (OSError, ValueError) as error:  # missing file, bad JSON, wrong shape
        raise DatasetError(f"{suite.dataset_path}: {error}") from error
    if not dataset.items:
        raise DatasetError(f"{suite.dataset_path}: the dataset has no items")
    ids = [item.id for item in dataset.items]
    if len(ids) != len(set(ids)):
        raise DatasetError(f"{suite.dataset_path}: item ids must be unique")
    for item in dataset.items:
        try:
            suite.input_model.model_validate(item.input)
        except ValidationError as error:
            raise DatasetError(
                f"{suite.dataset_path}: item {item.id!r} doesn't match "
                f"{suite.input_model.__name__}: {error}"
            ) from error
    return dataset
