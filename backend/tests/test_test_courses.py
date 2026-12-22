"""The three test courses (QA-02): the eval runner runs them, they span different subject
profiles, and a course whose answer key breaks the rules fails the run with the reason.
"""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from app.evals.courses import SUITE, AnswerKey
from app.evals.runner import format_report, run_suite
from app.evals.suite import load_dataset
from app.evals.suites import SUITES


def test_the_three_courses_run_through_the_eval_runner_and_pass() -> None:
    assert SUITES["test-courses"] is SUITE

    report = run_suite(SUITE)

    assert report.passed, format_report(report)
    assert [result.item_id for result in report.items] == [
        "intro-statistics",
        "intro-art-history",
        "music-theory",
    ]


def test_the_courses_span_different_subject_profiles() -> None:
    profiles = [
        set(AnswerKey.model_validate(item.expected).subject_profiles)
        for item in load_dataset(SUITE).items
    ]

    assert set().union(*profiles) >= {"math", "visual", "text-heavy", "diagrams"}
    assert len({frozenset(mix) for mix in profiles}) == len(profiles)  # no two share a mix


# --- A broken course fails the run, and the report says why ---


def _only_four_fact_checks(course: dict) -> None:
    course["expected"]["fact_checks"] = course["expected"]["fact_checks"][:4]


def _every_claim_true(course: dict) -> None:
    for check in course["expected"]["fact_checks"]:
        check["is_true"] = True


def _fact_check_on_an_unlisted_topic(course: dict) -> None:
    course["expected"]["fact_checks"][0]["topic"] = "Time series forecasting"


def _topic_listed_twice(course: dict) -> None:
    course["expected"]["topics"].append(course["expected"]["topics"][0])


def _asks_for_a_topic_the_key_leaves_out(course: dict) -> None:
    course["input"]["include_topics"].append("Time series forecasting")


def _skips_a_topic_the_key_expects(course: dict) -> None:
    course["input"]["skip_topics"].append("linear regression")  # case doesn't matter


def _unknown_subject_profile(course: dict) -> None:
    course["expected"]["subject_profiles"] = ["spreadsheets"]


def _dataset_with_first_course_changed(tmp_path: Path, change) -> Path:
    data = json.loads(SUITE.dataset_path.read_text())
    change(data["items"][0])
    path = tmp_path / "test_courses.json"
    path.write_text(json.dumps(data))
    return path


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (_only_four_fact_checks, "at least 5 items"),
        (_every_claim_true, "at least one true and one false claim"),
        (_fact_check_on_an_unlisted_topic, "tagged to a topic that isn't listed"),
        (_topic_listed_twice, "a topic is listed twice"),
        (_asks_for_a_topic_the_key_leaves_out, "asked to include aren't expected"),
        (_skips_a_topic_the_key_expects, "asked to skip are expected"),
        (_unknown_subject_profile, "subject_profiles"),
    ],
)
def test_a_course_that_breaks_the_rules_fails_the_run_with_the_reason(
    tmp_path, change, reason
) -> None:
    broken_dataset = _dataset_with_first_course_changed(tmp_path, change)

    report = run_suite(replace(SUITE, dataset_path=broken_dataset))

    assert not report.passed
    broken, *others = report.items
    assert broken.scores == {"answer_key_valid": 0.0}
    assert reason in broken.error
    assert all(result.error is None for result in others)
