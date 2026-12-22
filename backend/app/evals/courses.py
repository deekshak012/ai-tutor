"""The three test courses (QA-02): ai-tutor's hand-written answer key.

Each course is one item in datasets/test_courses.json:
- input: what a learner types when creating the course (CourseRequest)
- expected: the course's answer key (AnswerKey): its subject profiles, the topics a
  competent tutor would cover, and true/false fact checks tagged to those topics.

Later evals score components against these courses: the Course Planner against the
topics, the Lesson Builder and grounding against the fact checks. No such component
exists yet, so this suite checks the answer key itself, and a broken course fails CI.
"""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.evals.suite import EvalSuite, Scorer

MIN_FACT_CHECKS = 5

# The product spec's subject profiles. Its sixth, "mixed", is written as a list of several.
SubjectProfile = Literal["text-heavy", "visual", "math", "code", "diagrams"]


class CourseRequest(BaseModel):
    """What a learner types when creating a course: the eval's input contract."""

    goal: str
    why: str
    level: str  # self-reported, in the learner's own words
    target_outcome: str
    hours_per_week: int = Field(gt=0)
    include_topics: list[str] = []
    skip_topics: list[str] = []


class FactCheck(BaseModel):
    """One short claim with a known verdict, tagged to one of the course's topics."""

    claim: str
    is_true: bool  # the false ones are common misconceptions a lesson must not state
    topic: str
    explanation: str  # why the verdict holds, for whoever reviews a failure


class AnswerKey(BaseModel):
    """A course's expected values: what later evals score components against."""

    subject_profiles: list[SubjectProfile] = Field(min_length=1)
    topics: list[str] = Field(min_length=1)
    fact_checks: list[FactCheck] = Field(min_length=MIN_FACT_CHECKS)

    @model_validator(mode="after")
    def _follows_the_fact_check_rules(self) -> "AnswerKey":
        if len({topic.casefold() for topic in self.topics}) != len(self.topics):
            raise ValueError("a topic is listed twice")
        untagged = [check.claim for check in self.fact_checks if check.topic not in self.topics]
        if untagged:
            raise ValueError(f"fact checks tagged to a topic that isn't listed: {untagged}")
        verdicts = {check.is_true for check in self.fact_checks}
        if verdicts != {True, False}:
            raise ValueError("fact checks need at least one true and one false claim")
        return self


def echo_request(request: CourseRequest) -> CourseRequest:
    """Stand-in workflow: nothing exists yet to run the courses through, so hand the
    request back unchanged. The suite's real check is its scorer."""
    return request


def answer_key_is_valid(request: CourseRequest, output: CourseRequest, expected: dict) -> float:
    """1.0 if the course's answer key follows the rules; otherwise raise with the reason,
    which the runner records against the course as a score of 0."""
    key = AnswerKey.model_validate(expected)
    topics = {topic.casefold() for topic in key.topics}
    not_covered = [t for t in request.include_topics if t.casefold() not in topics]
    if not_covered:
        raise ValueError(f"topics the learner asked to include aren't expected: {not_covered}")
    skipped_but_expected = [t for t in request.skip_topics if t.casefold() in topics]
    if skipped_but_expected:
        raise ValueError(f"topics the learner asked to skip are expected: {skipped_but_expected}")
    return 1.0


SUITE = EvalSuite(
    name="test-courses",
    dataset_path=Path(__file__).parent / "datasets" / "test_courses.json",
    input_model=CourseRequest,
    output_model=CourseRequest,
    target=echo_request,
    scorers=[Scorer("answer_key_valid", answer_key_is_valid, minimum=1.0)],
)
