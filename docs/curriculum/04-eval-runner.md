# M04 — The eval runner

Part 1 · Issue [#4](https://github.com/deekshak012/ai-tutor/issues/4) · **Status: built** · ~5 min read · Read first: [M02](02-model-gateway.md), [M03](03-tracing-and-observability.md) · Next: [M05 — Test courses & fact checks](05-test-courses-and-fact-checks.md)

**In one line:** the eval runner runs a workflow over a fixed dataset, scores every output from 0 to 1, records it in Langfuse, and exits non-zero so CI fails when a score drops below its minimum.

## Why it exists

Ask the Course Planner to plan the same course twice and you get two different plans, and both might be fine. A unit test (or an ATF test in ServiceNow) expects one exact output, so it can't check this. Instead, you *measure*: over a set of test inputs, is quality above a minimum? That's an eval, and the runner is the harness every eval plugs into.

No real workflow exists yet, so the runner tests itself on a trivial fixture workflow that counts words. It makes no model calls, so it runs free in CI on every PR.

## How it works

```mermaid
flowchart LR
    D["Dataset<br/>(JSON file in git)"] --> R[Eval runner]
    R -->|"each item's input"| W[Workflow under test]
    W -->|output| S["Scorers<br/>(0 to 1 each)"]
    S --> G{"Every average<br/>at or above<br/>its minimum?"}
    G -->|yes| P["exit 0: CI passes"]
    G -->|no| F["exit 1: CI fails"]
    S -.->|"one trace per item,<br/>with its scores"| L[(Langfuse)]
```

Each workflow describes itself as an **eval suite**: a dataset, the workflow, its input and output contracts (two pydantic models), and scorers, each with a minimum. The runner itself knows nothing about any workflow.

1. **Check the dataset.** It needs items with unique ids, each input fitting the input contract. Otherwise the runner stops before running anything (exit 2), so a broken dataset never looks like low scores.
2. **Run each item:** validate the input, call the workflow, validate the output. These contracts are the "defined input and output" the [architecture](../architecture/overview.md) asks of every workflow.
3. **Score it.** Each scorer compares the output with the item's expected value, from 0 (wrong) to 1 (right). If the workflow crashes, breaks its output contract, or a scorer returns something outside 0 to 1, that item scores 0 on every scorer with the error recorded, and the run carries on.
4. **Gate.** Each scorer's scores are averaged across items. Any average below its minimum fails the run.
5. **Record in Langfuse** (only when the keys are set). Each item becomes one trace, `eval.<suite>`, holding the input, output, expected value, item id and dataset version, with its scores attached. A run's traces share one Langfuse session, named by the run id. Gateway model calls the workflow makes ([M03](03-tracing-and-observability.md)) nest inside the item's trace.
6. **Report and exit:** one line per item, a verdict, then exit 0 (pass), 1 (below a minimum) or 2 (couldn't run).

**Running it:** `python -m app.evals placeholder` from `backend/`, as CI's eval job does. CI sends nothing to Langfuse unless the optional Langfuse repo secrets are added. The smoke test below checks that a run really reaches Langfuse.

## Where it lives in the code

- [suite.py](../../backend/app/evals/suite.py): [`Dataset`](../../backend/app/evals/suite.py#L23), [`DatasetItem`](../../backend/app/evals/suite.py#L17), [`Scorer`](../../backend/app/evals/suite.py#L37), [`EvalSuite`](../../backend/app/evals/suite.py#L50), and [`load_dataset`](../../backend/app/evals/suite.py#L65) (step 1).
- [runner.py](../../backend/app/evals/runner.py): [`run_suite`](../../backend/app/evals/runner.py#L47) runs it all and returns an [`EvalReport`](../../backend/app/evals/runner.py#L32). [`_score_item`](../../backend/app/evals/runner.py#L99) handles one item, [`_run_item`](../../backend/app/evals/runner.py#L78) wraps it in its trace, [`format_report`](../../backend/app/evals/runner.py#L119) prints the summary.
- [`__main__.py`](../../backend/app/evals/__main__.py): the command line; [`main`](../../backend/app/evals/__main__.py#L18) picks the exit code.
- [suites.py](../../backend/app/evals/suites.py): [`SUITES`](../../backend/app/evals/suites.py#L6), where each new workflow eval is registered.
- [placeholder.py](../../backend/app/evals/placeholder.py): the fixture workflow [`count_words`](../../backend/app/evals/placeholder.py#L23), its scorer [`exact_word_count`](../../backend/app/evals/placeholder.py#L28) and [suite](../../backend/app/evals/placeholder.py#L32), plus its dataset [placeholder.json](../../backend/app/evals/datasets/placeholder.json).
- [tracing.py](../../backend/app/gateway/tracing.py): [`langfuse_client_from_settings`](../../backend/app/gateway/tracing.py#L76), the Langfuse client tracing and evals share.
- [ci.yml](../../.github/workflows/ci.yml#L90): the eval job.
- Tests: [test_eval_runner.py](../../backend/tests/test_eval_runner.py) (pass, regression, crashes, contract breaks, bad datasets, exit codes, what Langfuse receives) and [test_eval_runner_smoke.py](../../backend/tests/test_eval_runner_smoke.py) (reads a run back from a real Langfuse; skipped without keys).

## What it does *not* do (yet)

- **Only fixed minimums.** Each item runs once. No baseline with a tolerance, no worst-item check, no separate hard rules (though a minimum of 1.0 means every item must pass).
- **No AI judges, no real suites yet.** Scorers are plain Python functions, and M05 adds the first real datasets. Nothing yet keeps a workflow's database writes off real data.

## Where data lives

- **Git:** datasets are versioned JSON files in [backend/app/evals/datasets/](../../backend/app/evals/datasets/): name, version, description, and items of id, input and expected. Scores are only comparable within one version.
- **Code:** scorers and minimums, in each suite's file.
- **Langfuse:** a trace per item with its scores, one session per run. Datasets aren't copied there.
- **Postgres:** nothing; no tables ([data guide](../data/guide.md)).

## Example

The placeholder run: four items ("hello", "the quick brown fox", "spaced out" padded with extra spaces, and empty text) each score 1.00 on `exact_word_count`. The average, 1.000, meets the 1.000 minimum: PASS, exit 0.

Now a PR changes `count_words` to split on single spaces. The extra-spaces and empty items come out wrong and score 0, so the average drops to 0.500. The report ends "FAIL: exact_word_count: average 0.500 is below the minimum 1.000", the runner exits 1, and CI's eval job goes red. With Langfuse on, that run's session shows which two traces scored 0, and what they output.

## Still undecided

- For real, noisy workflows: how many repeats per item, and whether to add a baseline with a tolerance.
- How to keep a workflow's database writes off real data: a throwaway database, undoing each item, or computing first and saving separately.
- Which evals run on every PR and which nightly, since real suites cost model calls.

## Check yourself

1. Why can't a unit test or ATF test check the Course Planner's plan, and what does the runner check instead?
2. One item crashes the workflow; in another run, a dataset item's input misspells a field. Why does the runner score the first 0 and carry on, but refuse to run the second at all?
3. A workflow under eval makes two model calls through the gateway. Where do they appear in Langfuse, and how would you find every trace from one eval run?

## Go deeper (optional)

[Evals vs unit tests](../concepts/evals-vs-unit-tests.md) · [Offline evals](../concepts/offline-evals.md) · [Eval datasets](../concepts/eval-datasets.md) · [Regression thresholds](../concepts/regression-thresholds.md) · [I/O contracts](../concepts/io-contracts.md)
