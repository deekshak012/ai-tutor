# M03 — Tracing & observability

Part 1 · Issue [#3](https://github.com/deekshak012/ai-tutor/issues/3) · **Status: built** · ~5 min read · Read first: [M02](02-model-gateway.md) · Next: [M04 — Eval runner](04-eval-runner.md)

**In one line:** every call through the gateway shows up in Langfuse as one *generation* with its prompt name and version, tier, model, tokens, cost and time taken, so afterwards you can see what the system did.

## Why it exists

Most of ai-tutor's work happens in the background, ahead of the learner. When a lesson comes out wrong or a course costs too much, Postgres shows *what* was produced, but not *how*: which prompt ran, on which model, with how many tokens, taking how long. Traces fill that gap. Evals ([M04](04-eval-runner.md)) and the cost work build on them.

It's like a flow's execution log in ServiceNow, but for model calls, with tokens, cost and prompt version on every step.

Three words: a **trace** is one unit of work, a **span** is one timed step inside it, and a **generation** is a span for one model call. Today each model call is its own trace holding one generation (except inside an eval run, [M04](04-eval-runner.md)).

## How it works

```mermaid
flowchart LR
    C["Caller<br/>(e.g. Tutor)"] -->|"messages, tier,<br/>prompt_ref"| G[Gateway]
    G -->|"1 open generation"| T[Tracer]
    G -->|"2 model call"| P[Anthropic]
    G -->|"3 end it with<br/>the call record"| T
    T -.->|"background batches"| L[(Langfuse)]
```

1. The caller names the prompt template and version its messages came from, as a `PromptRef` such as `tutor.reply@3`. The gateway requires it, so no call can skip it.
2. Just before the model call, the gateway asks the tracer to open a generation named after the prompt. It has no parent (outside an eval run), so Langfuse starts a new trace.
3. The gateway makes the call. The Anthropic SDK's retries happen inside it, so all attempts sit in one generation.
4. Success or failure, the gateway ends the generation with M02's `CallRecord` (which now carries the `PromptRef`), then runs the recorders. Ending it attaches the model, tokens, cost from *our own* price table, and metadata: prompt name and version, tier, caller, outcome, stop reason, request id. Failed calls are marked `ERROR`.
5. Latency is the generation's start-to-end time. That's why tracing is a hook *around* the call, not another recorder: recorders only see the call once it's over.
6. The Langfuse SDK sends finished generations in batches from a background thread. If the tracer throws, or the Langfuse client can't be set up, the gateway logs it and carries on, so tracing can never fail a model call.

**The key decision:** tracing lives in the gateway, not in each agent, so every call is traced, including from agents added later.

**Turning it on:** set `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` (in `backend/.env`, or in your shell for Docker Compose). `LANGFUSE_BASE_URL` unset means Langfuse Cloud's EU region; set it for the US region or a self-hosted Langfuse. Without both keys tracing is off, and the app logs one line saying so. To check that traces really arrive, run `pytest -m smoke tests/test_tracing_smoke.py` from `backend/`.

## Where it lives in the code

- [tracing.py](../../backend/app/gateway/tracing.py): [`CallTracer`](../../backend/app/gateway/tracing.py#L30) and [`CallSpan`](../../backend/app/gateway/tracing.py#L24) say what a tracer must do. [`LangfuseTracer.start`](../../backend/app/gateway/tracing.py#L40) opens the generation, [`LangfuseCallSpan.end`](../../backend/app/gateway/tracing.py#L52) fills it in and ends it, and [`langfuse_tracer_from_settings`](../../backend/app/gateway/tracing.py#L95) turns tracing on only when [`langfuse_client_from_settings`](../../backend/app/gateway/tracing.py#L76) finds both keys.
- [gateway.py](../../backend/app/gateway/gateway.py): [`Gateway.complete`](../../backend/app/gateway/gateway.py#L67) [opens the span](../../backend/app/gateway/gateway.py#L84) just before the call. [`_start_span`](../../backend/app/gateway/gateway.py#L140) and [`_finish`](../../backend/app/gateway/gateway.py#L149) catch tracer failures. [`get_gateway`](../../backend/app/gateway/gateway.py#L167) plugs in Langfuse.
- [types.py](../../backend/app/gateway/types.py): [`PromptRef`](../../backend/app/gateway/types.py#L16), and the [`CallRecord`](../../backend/app/gateway/types.py#L58) that carries it.
- [config.py](../../backend/app/config.py#L13): the Langfuse settings, passed through by [.env.example](../../backend/.env.example) and [docker-compose.yml](../../docker-compose.yml).
- Tests: [test_tracing.py](../../backend/tests/test_tracing.py) runs the real Langfuse SDK with an in-memory exporter, checking exactly what *would* be sent, latency included. [test_tracing_smoke.py](../../backend/tests/test_tracing_smoke.py) makes a faked-model call and waits until a real Langfuse project returns it (skipped without keys).

## What it does *not* do

- **No grouping.** An agent's five calls make five traces. Grouping them into one trace or session comes later. (Only an eval run nests a workflow's calls inside one trace per test item: [M04](04-eval-runner.md).)
- **No per-attempt detail.** Retries happen inside the Anthropic SDK, so one generation covers all attempts, waits included.
- **No prompt text or replies,** and no link to Langfuse's prompt management. The version is just metadata.

## Where data lives

- Traces live in **Langfuse**, not Postgres. No tables are added ([data guide](../data/guide.md)).
- Postgres holds the state agents share; Langfuse holds history for humans and evals. No agent reads a trace.

## Example

The Tutor answers a learner on the `fast` tier with prompt `tutor.reply` version 3. A new `tutor.reply` trace appears in Langfuse, holding one generation (illustrative numbers):

- `claude-haiku-5-5`: 1,850 tokens in, 210 out, about $0.0003, 1.4 s.
- Metadata: prompt version `3`, tier `fast`, caller `tutor`, outcome `ok`.

Had the model been overloaded on both attempts, the generation would show level `ERROR`, outcome `ModelUnavailableError` and zero tokens.

## Still undecided

- Whether prompts live in Langfuse (editable without a deploy) or in git (reviewed in PRs).
- How much learner data traces may hold, and whether Langfuse is self-hosted or cloud. Until then, model calls' prompts and replies aren't sent (eval runs do send their test inputs and outputs, which aren't learner data).
- Whose price table is the source of truth. Today we send our own cost.

## Check yourself

1. Why does the gateway open the generation *before* the model call, instead of writing everything afterwards like a recorder?
2. Langfuse is down for an hour while a learner chats with the Tutor. What does the learner notice, and why?
3. The Tutor's answers got worse this week. Which field on each generation tells you whether a prompt change caused it, and who supplies its value?

## Go deeper (optional)

[Observability and tracing](../concepts/observability-and-tracing.md) · [Spans](../concepts/spans.md) · [Prompt versioning](../concepts/prompt-versioning.md) · [Token and cost accounting](../concepts/token-and-cost-accounting.md)
