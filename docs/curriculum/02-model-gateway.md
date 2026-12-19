# M02 — The model gateway

Part 1 · Issue [#2](https://github.com/deekshak012/ai-tutor/issues/2) · **Status: not built yet** · ~4 min read · Read first: [M01](01-backend-and-data-store.md) · Next: [M03 — Tracing](03-tracing-and-observability.md)

**In one line:** the gateway is the one module every AI model call goes through. Nothing else in the backend talks to a model provider directly.

## Why it exists

Six components call models: three agents (Course Planner, Researcher, Tutor) and three workflows (Lesson Builder, Reviewer, Assessor). Without a gateway, each one would handle model choice, failures, retries and cost tracking on its own, each a little differently. With a gateway, all of that is written once:

- **Model choice.** Callers ask for a *tier* (`strong`, `mid` or `fast`), not a specific model. One config maps tiers to models, so upgrading a model is a config change.
- **Failures.** Each provider's own error types become a few gateway errors that mean the same thing whichever provider is used.
- **Cost.** Every call records its tokens and cost, tagged with which component made it.
- **Tracing.** Because every call passes through one place, adding Langfuse there traces the whole system ([M03](03-tracing-and-observability.md)).

Think of how ServiceNow owns the LLM connection so individual skills never call the provider themselves. The difference is that here we write that layer ourselves ([ADR 0003](../decisions/0003-no-agent-frameworks-at-first.md): no agent frameworks at first).

## Who gets which tier

| Tier | Used by | Optimised for |
|---|---|---|
| `strong` | Course Planner, Reviewer | Best reasoning. Runs in the background, so it can be slow. |
| `mid` | Researcher, Lesson Builder, Assessor | Good output at volume. |
| `fast` | Tutor | Low latency, because a learner is waiting. |

## How one call flows

```mermaid
flowchart LR
    A[Agent or workflow] -->|"tier + prompt"| B[Pick model for tier]
    B --> C[Send to provider<br/>with a timeout]
    C -->|success| D[Record tokens + cost] --> E[Return answer]
    C -->|temporary error| F[Wait, then retry] --> C
    C -->|permanent error<br/>or out of time| G[Raise a gateway error]
```

1. The caller passes a tier, its finished prompt and its own name (for example `tutor`).
2. The gateway looks up the model for that tier and the tier's rules: how long to wait and how many retries.
3. It sends the request with a timeout.
4. **Temporary error** (rate limit, provider overloaded, network blip, timeout): it waits a bit longer each time and tries again, but only while the call's deadline has time left. The waits include some randomness so many callers don't all retry at the same moment.
5. **Permanent error** (bad request, prompt too long, bad API key, model doesn't exist): it fails at once, because retrying would fail the same way.
6. On success it records tokens and cost and returns the answer in the gateway's own format.

The same failure gets a different right answer per tier. The Tutor gives up within seconds and shows a "try again" message. The Lesson Builder can keep retrying for minutes, because nobody is waiting.

**Embeddings go through the gateway too.** Turning text into vectors for meaning-based search ([M01](01-backend-and-data-store.md)) uses the same timeouts, retries, errors and cost tracking. It doesn't use tiers: there's one fixed embedding model, because every stored vector must come from the same model to be comparable.

## What it does *not* do

- **It doesn't run the agent loop.** It makes one request and returns one response. If the model asks to use a tool, the gateway hands that request back, and the agent decides what to do and calls again. A gateway that ran the loop itself would be the agent framework that ADR 0003 rules out.
- **It doesn't build prompts.** The caller writes the prompt; the gateway just sends it.
- **It doesn't check the content.** Whether a lesson came back valid is the Lesson Builder's job.

## Where data lives

- **API keys:** environment variables, never in the repo.
- **Tier-to-model mapping, timeouts, retry rules, prices:** configuration.
- **Each call's record** (tokens, cost, time taken, outcome): Langfuse traces. Whether it's *also* kept in a Postgres `model_calls` table is still undecided.
- The gateway itself stores no conversation state.

## Example

The Tutor needs to answer *"Why do we fail to reject the null instead of accepting it?"* It calls the gateway on the `fast` tier.

- Attempt 1 is rate-limited, and the provider says "retry in 1 s", so the gateway waits 1 s.
- Attempt 2 fails because the provider is overloaded, so the gateway waits about 0.7 s.
- Attempt 3 succeeds: 1,850 tokens in, 210 out, cost recorded, about 3.4 s in total.

The Tutor just gets an answer. If attempt 3 had failed too, the Tutor would get a gateway error and ask the learner to try again.

## Still undecided

- Which provider and models fill each tier, and which model makes embeddings.
- Whether the gateway automatically switches to another model when one is down.
- Whether word-by-word streaming (needed for voice) is supported from the start.

## Check yourself

1. The model replies "I want to call `search_knowledge_store`." What does the gateway do with that, and what does it refuse to do?
2. Why retry a timeout but not a "prompt too long" error?
3. Why does the Tutor give up after seconds while the Lesson Builder keeps retrying for minutes?

## Go deeper (optional)

[Model tiers](../concepts/model-tiers.md) · [Retries and backoff](../concepts/retries-and-backoff.md) · [Timeouts](../concepts/timeouts.md) · [Token and cost accounting](../concepts/token-and-cost-accounting.md) · [Gateway pattern](../concepts/gateway-pattern.md)
