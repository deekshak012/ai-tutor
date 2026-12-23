# M05 — Test courses & fact checks

Part 1 · Issue [#5](https://github.com/deekshak012/ai-tutor/issues/5) · **Status: built** · ~5 min read · Read first: [M04](04-eval-runner.md) · Next: [M06 — Frontend shell](06-frontend-shell.md)

**In one line:** three test courses, each pairing what a learner would type with an answer key (subject profiles, expected topics, true/false fact checks), stored as a dataset the eval runner checks on every PR.

## Why it exists

The eval runner ([M04](04-eval-runner.md)) can score a workflow, but it needs something to score *against*. These courses are that answer key: a [gold dataset](../concepts/gold-datasets.md).

One caveat: Claude drafted these keys, and the components they'll grade call Claude too, so errors they share could pass unnoticed. The key only counts as gold once a person has checked it, starting with Deeksha's review of the fact checks in this PR.

A tutor for any course can't be judged on one subject, so the courses span different [subject profiles](../concepts/subject-profiles.md):

| Course | Subject profiles |
|---|---|
| Intro Statistics for a data analyst | math, text-heavy |
| Intro to Art History (replaced the planned "Reading financial statements") | visual, text-heavy |
| Fundamentals of music theory | visual, diagrams |

The spec has no label for sheet music, so music theory is filed as visual plus diagrams (chord charts, the keyboard, the circle of fifths). Code-heavy subjects aren't covered yet, a known gap.

## How it works

```mermaid
flowchart LR
    D["test_courses.json<br/>(3 courses, in git)"] --> R[Eval runner]
    R -->|"course request"| E["echo_request<br/>(stand-in workflow)"]
    E --> S{"answer_key_valid:<br/>does the key<br/>follow the rules?"}
    D -.->|"answer key"| S
    S -->|"every course 1.0"| P["PASS: CI green"]
    S -->|"any course 0"| F["FAIL: CI red,<br/>with the reason"]
```

1. **Each course is one dataset item.** Its input is a course request: goal, why, level, target outcome, hours per week, topics to include and to skip. Its expected value is the answer key: subject profiles, 10–11 topics and 11 fact checks.
2. **Each fact check** is one short claim, marked true or false, tagged to one topic, with an explanation. The false ones are common misconceptions, like "a p-value is the probability that the null hypothesis is true" ([fact-check design](../concepts/fact-check-design.md)).
3. **Nothing exists yet to run the courses through**, so the workflow is a stand-in that hands the request back. The real check is the scorer.
4. **The scorer checks the answer key:** at least five fact checks, at least one true and one false, each tagged to a listed topic; no topic listed twice; subject profiles from the product spec's labels; every topic the learner asked to include is expected, and none they asked to skip is (ignoring case).
5. **A broken rule scores that course 0**, with the reason. The minimum is 1.0, so one broken course fails the run.
6. **CI runs it on every PR**, after the placeholder eval.

## Where it lives in the code

- [courses.py](../../backend/app/evals/courses.py): the suite. [`CourseRequest`](../../backend/app/evals/courses.py#L26) is the input contract. [`FactCheck`](../../backend/app/evals/courses.py#L38) and [`AnswerKey`](../../backend/app/evals/courses.py#L47) describe the answer key, with [its rule check](../../backend/app/evals/courses.py#L55). [`echo_request`](../../backend/app/evals/courses.py#L67) is the stand-in, [`answer_key_is_valid`](../../backend/app/evals/courses.py#L73) the scorer, and [`SUITE`](../../backend/app/evals/courses.py#L87) names it "test-courses", minimum 1.0.
- [test_courses.json](../../backend/app/evals/datasets/test_courses.json): the three courses, version 1, in the runner's format ([eval datasets](../concepts/eval-datasets.md)).
- [suites.py](../../backend/app/evals/suites.py#L8): registers the suite by name.
- [ci.yml](../../.github/workflows/ci.yml#L107): the eval job's new step.
- [test_test_courses.py](../../backend/tests/test_test_courses.py): the courses run and pass, no two share a mix of profiles, and [seven ways of breaking a course](../../backend/tests/test_test_courses.py#L80) each fail the run with the reason.

## What it does *not* do (yet)

- **Score any real component.** Later evals reuse this file: the Course Planner (M09, [#10](https://github.com/deekshak012/ai-tutor/issues/10)) on topic coverage and skip topics, and the Lesson Builder (M16, [#17](https://github.com/deekshak012/ai-tutor/issues/17)) and grounding (M13, [#14](https://github.com/deekshak012/ai-tutor/issues/14)) on claims checked against the fact checks. None of this is built.
- **Match topics loosely.** A plan might say "Testing claims with data" for "Hypothesis testing and p-values". How M09 will match them is undecided.

## Where data lives

- **Git:** the JSON file is the only copy. No Postgres tables ([data guide](../data/guide.md)).
- **Langfuse:** with keys set, one trace per course per run, as for any suite ([M04](04-eval-runner.md)).

## Example

A normal run prints one line per course (intro-statistics, intro-art-history, music-theory), each answer_key_valid=1.00. The average, 1.000, meets the 1.000 minimum: PASS.

Now someone adds "Linear regression" to the statistics course's skip topics, though its answer key expects that topic. The run prints:

`intro-statistics answer_key_valid=0.00 ERROR ValueError: topics the learner asked to skip are expected: ['Linear regression']`

The other two still score 1.00, so the average is 0.667, BELOW MINIMUM. The run ends FAIL, exits 1, and CI goes red with the reason shown.

## Check yourself

1. Claude drafted these answer keys, and the components they will grade also call Claude. Why is that a risk, and what makes the key trustworthy anyway?
2. The scorer rejects a course whose fact checks are all true. What kind of weak lesson would slip past only true claims?
3. Today the workflow just hands the request back. What is this eval actually testing, and what changes once the Course Planner exists?

## Go deeper (optional)

[Gold datasets](../concepts/gold-datasets.md) · [Fact-check design](../concepts/fact-check-design.md) · [Subject profiles](../concepts/subject-profiles.md) · [Eval datasets](../concepts/eval-datasets.md)
