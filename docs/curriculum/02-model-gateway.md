# M02 — The model gateway

Part 1 · Issue [#2](https://github.com/deekshak012/ai-tutor/issues/2) · **Status: built** · ~5 min read · Read first: [M01](01-backend-and-data-store.md) · Next: [M03 — Tracing](03-tracing-and-observability.md)

**In one line:** the gateway is the one module every AI model call goes through. Nothing else in the backend talks to a model provider directly, and a lint rule enforces that.

## Why it exists

Six components call models: three agents (Course Planner, Researcher, Tutor) and three workflows (Lesson Builder, Reviewer, Assessor). Without a gateway, each would handle model choice, failures, retries and cost tracking on its own, each a little differently. With a gateway, that's written once:

- **Model choice.** Callers ask for a *tier* (`strong`, `mid` or `fast`), not a model. Upgrading a model is a one-line change.
- **Failures.** Anthropic's many error types become four gateway errors, each saying whether trying again later could help.
- **Cost.** Every call produces a record with its tokens and estimated cost, tagged with the component that made it.
- **Tracing.** Because every call passes through one place, [M03](03-tracing-and-observability.md) can trace the whole system by plugging in there.

It's like ServiceNow owning the LLM connection so individual skills never call the provider themselves, except here we write that layer ourselves ([ADR 0003](../decisions/0003-no-agent-frameworks-at-first.md)).

## The three tiers

| Tier | Used by | Model | Effort | Time limit per attempt | Retries |
|---|---|---|---|---|---|
| `strong` | Course Planner, Reviewer | Claude Opus 5.5 | high | 10 min | 3 |
| `mid` | Researcher, Lesson Builder, Assessor | Claude Sonnet 5.5 | medium | 5 min | 3 |
| `fast` | Tutor | Claude Haiku 5.5 | low | 30 s | 1 |

*Effort* is how much the model thinks before answering. The Tutor gets one quick retry, because a learner is waiting. Background work can afford patience.

## How one call flows

```mermaid
flowchart LR
    A[Agent or workflow] -->|"caller, tier, messages"| G[Gateway.complete]
    G --> P[Look up the tier's policy]
    P --> S[Provider adapter sends it<br/>with the tier's time limit + retries]
    S -->|success| C[Work out cost, write a call record] --> R[Return a Completion]
    S -->|failure| E[Turn it into a gateway error,<br/>write a call record] --> X[Raise the error]
```

1. The caller passes its own name (e.g. `tutor`), a tier, the messages and optionally a system prompt.
2. The gateway looks up the tier's policy: model, effort, time limit and retry count.
3. The provider adapter sends one request to Anthropic. A **temporary** failure (rate limit, overload, server error, network blip, timeout) is retried by the Anthropic SDK up to the tier's limit. It waits about 0.5 s, then 1 s, then 2 s, with some randomness, or exactly as long as Anthropic's `retry-after` hint says. A **permanent** failure (bad request, prompt too long, bad key, unknown model) fails at once, because retrying would fail the same way.
4. On success the gateway keeps only the text of the reply (skipping the model's thinking blocks), works out the cost from the token counts, and returns a `Completion`.
5. Success or failure, it hands a `CallRecord` to each **recorder**. Today the only recorder writes one log line per call. Tracing will be added as a second recorder.

## Where it lives in the code

- [gateway.py](../../backend/app/gateway/gateway.py): [`Gateway.complete`](../../backend/app/gateway/gateway.py#L57) runs steps 1–5. [`_record`](../../backend/app/gateway/gateway.py#L120) calls the recorders, and [`get_gateway`](../../backend/app/gateway/gateway.py#L134) builds the app's shared instance.
- [tiers.py](../../backend/app/gateway/tiers.py): the [tier table](../../backend/app/gateway/tiers.py#L27) above.
- [provider.py](../../backend/app/gateway/provider.py): the only file that imports Anthropic's SDK. It [applies the tier's limits](../../backend/app/gateway/provider.py#L39) and [maps errors](../../backend/app/gateway/provider.py#L51).
- [errors.py](../../backend/app/gateway/errors.py): the four gateway errors.
- [pricing.py](../../backend/app/gateway/pricing.py): prices per model and [`cost_usd`](../../backend/app/gateway/pricing.py#L34).
- [types.py](../../backend/app/gateway/types.py): the gateway's own `Message`, `Completion` and [`CallRecord`](../../backend/app/gateway/types.py#L42).
- [pyproject.toml](../../backend/pyproject.toml#L45): the lint rule that fails CI if any other file imports `anthropic`.
- Tests: [test_gateway.py](../../backend/tests/test_gateway.py) (tiers, records, cost), [test_gateway_provider.py](../../backend/tests/test_gateway_provider.py) (errors and retries, against fake HTTP responses) and [test_gateway_smoke.py](../../backend/tests/test_gateway_smoke.py) (the smoke eval: each tier answers a fixed prompt, run only when an API key is set).

## What it does *not* do

- **No agent loop, no tools yet.** It sends one request and returns one answer. Tool calls will be added when the first agent needs them, and even then the agent runs the loop, not the gateway.
- **No prompt building and no checking of answers.** The caller writes the prompt and judges the reply. If the model declines, `stop_reason` is `"refusal"`, and the caller decides what to do.
- **No embeddings and no switching to a backup model.** Neither is part of this issue.

## Where data lives

- **API key:** the `ANTHROPIC_API_KEY` environment variable, never in the repo.
- **Tiers, timeouts, retries, prices:** in code, in `tiers.py` and `pricing.py`.
- **Each call's record:** a log line today, and Langfuse traces from [M03](03-tracing-and-observability.md). The gateway keeps no conversation state and writes nothing to the database. A Postgres `model_calls` table is still only proposed ([data guide](../data/guide.md)).

## Example

The Tutor asks the `fast` tier: *"Why do we fail to reject the null instead of accepting it?"*

- Attempt 1 gets a 529 "overloaded". The SDK waits about half a second and tries again.
- Attempt 2 succeeds: 1,850 tokens in and 210 out. On Haiku 5.5 that's 1,850 × $0.10/M + 210 × $0.50/M ≈ $0.0003.
- The log gets one line: `caller=tutor tier=fast model=claude-haiku-5-5 outcome=ok …`, and the Tutor gets a `Completion`.

If attempt 2 had failed too (the `fast` tier allows only one retry), the Tutor would get a `ModelUnavailableError` with `temporary = True`, and could ask the learner to try again.

## Still undecided

- Whether per-call records are also kept in a Postgres `model_calls` table, or only in Langfuse.
- Whether word-by-word streaming (needed for voice) gets added to the gateway.
- Whether the gateway switches to another model when one is down or declines.

## Check yourself

1. A new Researcher feature imports `anthropic` directly. What stops it, and why does that matter?
2. Why is a 429 retried but a "prompt too long" error raised at once?
3. Why does the `fast` tier get one retry and a 30 s limit while `strong` gets three retries and 10 minutes?

## Go deeper (optional)

[Model tiers](../concepts/model-tiers.md) · [Retries and backoff](../concepts/retries-and-backoff.md) · [Timeouts](../concepts/timeouts.md) · [Token and cost accounting](../concepts/token-and-cost-accounting.md) · [Gateway pattern](../concepts/gateway-pattern.md)
