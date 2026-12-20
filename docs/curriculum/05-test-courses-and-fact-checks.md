# M05 — Test courses & fact checks

Part 1 · Issue [#5](https://github.com/deekshak012/ai-tutor/issues/5) · **Status: not built yet** · ~4 min read · Read first: [M04](04-eval-runner.md) · Next: [M06 — Frontend shell](06-frontend-shell.md)

**In one line:** three hand-written test courses, each with inputs, the topics a good plan should cover, and true/false fact checks, that the eval runner scores components against.

## Why it exists

The eval runner ([M04](04-eval-runner.md)) can run components and score them, but it needs something to score *against*. These three courses are that answer key. Almost every AI feature's eval uses them: the Course Planner (topic coverage), the Lesson Builder (accuracy) and grounding (whether cited claims are actually true).

## What's in each course

1. **Inputs:** what a learner would type when creating the course: goal, level, target outcome, time per week, and topics to include or skip.
2. **Expected topics:** what a competent human tutor would put in the plan.
3. **Fact checks:** five or more short claims, each marked true or false. A lesson must not contradict the true ones. The false ones are common misconceptions a lesson must not state.

## The three courses

| Course | Kind of material | What it stresses |
|---|---|---|
| Intro Statistics for a data analyst | math + text | Factual accuracy and well-known misconceptions |
| Reading financial statements | text + tables | Structured tables and how they connect |
| Fundamentals of music theory | notation + visuals | Meaning carried by symbols, not prose |

A tutor meant to handle any course can't be judged on one subject. Three is the smallest set that covers clearly different kinds of material and is still small enough for one person to write carefully.

## How it's used

```mermaid
flowchart LR
    TC[3 test courses] -->|inputs| P[Course Planner]
    TC -->|topics| L[Lesson Builder]
    TC -->|topics| G[Grounding]
    P --> C1{"Covers expected topics?<br/>Leaves out skipped ones?"}
    L --> C2{"Does any slide state<br/>a false claim?"}
    G --> C3{"Are cited claims<br/>actually true?"}
    TC -.->|"answer key:<br/>expected topics"| C1
    TC -.->|"answer key:<br/>fact checks"| C2
    TC -.->|"answer key:<br/>fact checks"| C3
    C1 --> R["Eval runner:<br/>pass or fail"]
    C2 --> R
    C3 --> R
```

- **Planner eval:** send the inputs, get a plan back, and measure what fraction of the expected topics it covers. If any skipped topic appears, the run fails automatically.
- **Lesson eval:** build the lessons and check every slide against the fact checks for its topic.
- **Grounding eval:** a claim can cite a real source and still be wrong. The fact checks catch that.

Topic matching can't be plain string matching. A plan might say "Testing claims with data" where the expected topic is "Hypothesis testing and p-values". How to match is still undecided: hand-written aliases, similarity, or an AI judge.

## Key choices

- **Hand-written, not AI-generated.** Otherwise you'd be grading one model against another model's answers, and mistakes they share would pass unnoticed.
- **Include false claims.** If every check is true, a vague lesson passes. False claims catch specific mistakes, such as "a p-value is the probability the null hypothesis is true".
- **Small single-claim checks**, not a full reference lesson. They're easy to verify, and easy to explain when one fails.

## Where data lives

- Not in the product database, because learners never see this data. They'll be JSON dataset files in git, the format the eval runner reads ([M04](04-eval-runner.md)); Langfuse gets each run's traces and scores, not the datasets.
- During the planner eval, the plan is saved through the normal path, most likely into a throwaway eval database (still undecided, see M04).

## Example

The statistics course, with illustrative results:

- **Planner:** the plan covers 11 of the 12 expected topics, missing "Standard error vs standard deviation". Coverage is 0.92, which passes a 0.85 threshold.
- **Lesson:** a speaker note says "p = 0.03, so there's only a 3% chance the null is true." That's one of the false fact checks, so the slide fails.
- **Grounding:** a claim says "with n ≥ 30 your data becomes normal" and cites a real web page. The citation matches its source, but the claim is a known Central Limit Theorem misconception, so it fails.

## Check yourself

1. What could the eval runner measure without these courses?
2. Why is a false fact check ("a p-value is the probability the null is true") more useful than a true one for catching a weak lesson?
3. A planner hits 100% coverage by listing 40 topics for every course. What does the coverage score miss?

## Go deeper (optional)

[Gold datasets](../concepts/gold-datasets.md) · [Fact-check design](../concepts/fact-check-design.md) · [Subject profiles](../concepts/subject-profiles.md) · [Eval datasets](../concepts/eval-datasets.md)
