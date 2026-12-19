# M04 — The eval runner

Part 1 · Issue [#4](https://github.com/deekshak012/ai-tutor/issues/4) · **Status: not built yet** · ~5 min read · Read first: [M02](02-model-gateway.md), [M03](03-tracing-and-observability.md) · Next: [M05 — Test courses & fact checks](05-test-courses-and-fact-checks.md)

**In one line:** the eval runner measures the quality of AI components by running them over a fixed set of test inputs, scoring the outputs, and failing CI if quality drops.

## Why it exists

Ask the Course Planner to plan the same course twice and you get two different plans, and both might be fine. A unit test (or an ATF test in ServiceNow) expects one exact output, so it can't check this.

Instead, you *measure*: over a set of test inputs, run several times, is quality above a minimum and no worse than before? That's an eval. The runner is the tool that does it.

## How it works

```mermaid
flowchart LR
    D["Dataset<br/>(test inputs +<br/>expected answers)"] --> R[Eval runner]
    R -->|"each input,<br/>several times"| T["Component under test<br/>(e.g. Course Planner)"]
    T --> S[Score each output]
    S --> A[Combine scores]
    A --> G{"Above the minimum<br/>and not worse<br/>than baseline?"}
    G -->|yes| P[CI passes]
    G -->|no| F[CI fails]
    S -.-> L[(Langfuse)]
```

1. **Load the dataset:** a versioned list of test items, each with an input and the expected answer. For example, a course goal plus the topics a good plan should cover ([M05](05-test-courses-and-fact-checks.md)).
2. **Run the component** on each item several times, because one run is just one sample. A component can be tested on its own because each one has a defined input and output ([ADR 0001](../decisions/0001-agents-share-state-through-database.md)).
3. **Score each output.** Use code wherever possible: is the plan valid, what fraction of the expected topics does it cover, does it include a topic the learner asked to skip? Use an AI judge only where code can't decide, such as "does this source actually support this claim?"
4. **Combine the scores** into averages, and also look at the worst single item, because an average can hide one broken course.
5. **Gate:** pass only if scores are above a fixed minimum *and* no more than a small tolerance below the baseline (the last accepted run). Some checks allow no tolerance at all; for example, a single successful prompt injection fails the run.
6. **Record** everything in Langfuse, then exit with pass or fail so CI can block the merge.

The runner itself knows nothing about plans or lessons. Each feature plugs in its own dataset, scorers and thresholds.

## Three things that trip people up

- **Noise.** Scores wobble from run to run. The tolerance stops normal wobble from failing CI, and repeats make the numbers steadier.
- **Averages hide failures.** Always check the worst item too.
- **AI judges need checking.** A judge model is itself unreliable until it has been compared with human labels (a later module covers this). Prefer code scorers.

## Where data lives

- **Git:** dataset files, eval settings and the baseline numbers. This is the proposal; keeping datasets in Langfuse instead is still an option.
- **Langfuse:** each eval run, a trace per item, and the scores. This is where you go to see *why* something scored low.
- **Whatever the component saves during the run** is kept away from the real database, so test data never mixes with real data. How is still undecided: a throwaway database per run, undoing each item's changes, or having components compute first and save in a separate step.
- No new application tables.

## Example

A PR changes the Course Planner's prompt from v4 to v5. CI runs the planner eval on the three test courses, three times each. The baseline average topic coverage is 0.87. All numbers are illustrative.

- **A fine change:** statistics scores 0.94, finance 0.91 and music 0.72, for an average of 0.86. That's above the 0.80 minimum and only 0.01 below baseline, well within the 0.05 tolerance. CI passes.
- **A bad change:** v5 merges several music topics, so music drops to 0.50 and the average to 0.78. That's below the minimum, 0.09 below baseline, and music is under its own 0.60 minimum. CI fails and names the missing music topics. In Langfuse you open a music trace and see that the v5 prompt merged them.

## Still undecided

- Whether datasets live in git or in Langfuse.
- How topics are matched: hand-written aliases, similarity, or an AI judge.
- Which evals run on every PR and which run nightly, since every run costs real model calls.

## Check yourself

1. Why can't a normal unit test check the Course Planner's output?
2. The baseline is 0.86, a PR scores 0.83, and the tolerance is 0.05. Does CI pass? Is "the score went down" a good reason to block it?
3. Why is "zero successful prompt injections" a hard rule instead of an average, like coverage?

## Go deeper (optional)

[Evals vs unit tests](../concepts/evals-vs-unit-tests.md) · [Offline evals](../concepts/offline-evals.md) · [Eval datasets](../concepts/eval-datasets.md) · [Regression thresholds](../concepts/regression-thresholds.md) · [LLM-as-judge](../concepts/llm-as-judge.md) · [I/O contracts](../concepts/io-contracts.md)
