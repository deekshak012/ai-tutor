# M03 — Tracing & observability

Part 1 · Issue [#3](https://github.com/deekshak012/ai-tutor/issues/3) · **Status: not built yet** · ~4 min read · Read first: [M02](02-model-gateway.md) · Next: [M04 — Eval runner](04-eval-runner.md)

**In one line:** every model call is recorded in Langfuse with its prompt version, tier and model, token counts, cost and time taken, so afterwards you can see what the system did and why.

## Why it exists

Most of ai-tutor's work happens in the background: the Course Planner, Researcher, Lesson Builder and Reviewer. Only the Tutor runs live. When a lesson comes out wrong or a course costs too much, the rows in Postgres show *what* was produced, but not *how*: which prompt ran, which model, how many tokens, how long it took. Traces fill that gap.

It's like a flow's execution log in ServiceNow, but for LLM calls, with tokens, cost and prompt version on every step.

Two later pieces depend on it. Evals ([M04](04-eval-runner.md)) attach their scores to traces, and cost optimisation needs the per-call cost and tier that traces record.

## The vocabulary

- **Trace:** one unit of work (for example "plan this course"), recorded as a tree of timed steps.
- **Span:** one timed step inside a trace.
- **Generation:** a span for one model call. It carries the model, tokens, cost, time taken and prompt version.
- **Session:** a group of traces that belong together, such as everything from one course-creation flow.

## How it works

```mermaid
flowchart LR
    C["Caller<br/>(e.g. Course Planner)"] -->|"prompt + prompt version<br/>+ which trace it belongs to"| G[Gateway]
    G -->|model call| P[Model provider]
    G -.->|"in the background:<br/>model, tokens, cost, time"| L[(Langfuse)]
```

1. The caller fills in its prompt template. It passes the gateway the finished prompt, a label naming the template and version (for example `course_planner.draft_outline@7`), and optionally the trace this call belongs to.
2. The gateway opens a new trace, or joins the existing one, so an agent's five model calls end up in one trace instead of five.
3. It starts a generation that records the start time, model, tier, input and prompt version.
4. It makes the model call. Retries show up in the trace too.
5. It closes the generation with the end time, output, tokens and cost, or with the error.
6. The data goes to Langfuse in the background. If Langfuse is down, the model call still succeeds, because tracing must never break the product.

**The key decision:** tracing lives in the gateway, not in each agent. Every model call already goes through the gateway, so every call gets traced automatically, including agents added later. Callers pass labels but never write trace data themselves.

## Where data lives

- Traces live in **Langfuse**, not Postgres. No ai-tutor tables are added.
- Postgres holds product state that agents share (courses, lessons). Langfuse holds operational history, for humans and evals. No agent ever reads a trace to decide what to do next.

## Example

A learner creates the course *Intro Statistics for a data analyst*. The Course Planner makes one `strong`-tier call to draft the outline. The trace shows (illustrative numbers):

- Trace `course_planner.plan`: 18.8 s and $0.09 in total.
- One generation: prompt `draft_outline` version 7, 2,840 tokens in and 3,115 out.
- One retry event: the first attempt was rate-limited.

So the outline cost about 9 cents and took about 19 s, some of it spent waiting on a retry, and it came from prompt version 7. If quality drops after version 8 ships, the prompt version on each trace is how you'd spot it.

## Still undecided

- Whether prompt templates live in Langfuse (editable without a deploy) or in git (reviewed in PRs).
- Whether the gateway's price table or Langfuse's is the source of truth for cost.
- How much learner data (chat messages, homework) traces may contain, and whether Langfuse runs self-hosted or in the cloud.

## Check yourself

1. Why does putting tracing in the gateway guarantee every call is traced, when tracing in each agent doesn't?
2. What's the difference between a trace and a generation? Which one carries tokens and cost?
3. Langfuse goes down for an hour while a learner is chatting with the Tutor. What does the learner notice?

## Go deeper (optional)

[Observability and tracing](../concepts/observability-and-tracing.md) · [Spans](../concepts/spans.md) · [Prompt versioning](../concepts/prompt-versioning.md) · [Token and cost accounting](../concepts/token-and-cost-accounting.md)
