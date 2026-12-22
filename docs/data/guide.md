# Data Guide

The canonical list of every table and field in the system. The `doc-writer` subagent adds a section whenever a built component introduces or changes a table, in the same PR as its migration. Entries marked **proposed** are planned shapes for components that aren't built yet, or whose design question is still open.

Schema changes are made only through Alembic migrations, never by hand (see [database migrations](../concepts/database-migrations.md)).

## Format for each entry

```
## table_name

Purpose: one line.

| Column | Type | Description |
|---|---|---|
| id | uuid | ... |

Relationships: ...

Added by: [module](../curriculum/<NN-slug>.md)
```

## Where data lives (v0.0 modules)

| Store | Holds | Explained in |
|---|---|---|
| Postgres (+ pgvector) | Product state: courses, plans, lessons, knowledge store, learner model — the shared state agents read and write ([ADR 0001](../decisions/0001-agents-share-state-through-database.md)) | [M01](../curriculum/01-backend-and-data-store.md) |
| Langfuse | Operational history: traces, spans/generations, and eval runs with their scores. Built so far: one trace per gateway call, holding one generation with prompt name and version, tier, model, tokens, cost and latency, but no prompt text or replies ([M03](../curriculum/03-tracing-and-observability.md)); and for each eval run, one trace per dataset item with its input, output, expected value and scores, all in one session per run, with any model calls the item made nested inside ([M04](../curriculum/04-eval-runner.md)). Eval datasets are not copied here. Prompt versions live here *if* Langfuse prompt management is chosen; the alternative is prompts in git with the version recorded on each trace (open: [M03](../curriculum/03-tracing-and-observability.md) open question 1). No Postgres tables for any of these. | [M03](../curriculum/03-tracing-and-observability.md), [M04](../curriculum/04-eval-runner.md) |
| Git (repo files) | Eval datasets: versioned JSON files in `backend/app/evals/datasets/` (name, version, description, items of id / input / expected). Built so far: the placeholder dataset for the runner's self-test ([M04](../curriculum/04-eval-runner.md)), and `test_courses.json`, the three test courses, each with a course request as input and an answer key (subject profiles, expected topics, true/false fact checks) as expected ([M05](../curriculum/05-test-courses-and-fact-checks.md)). | [M04](../curriculum/04-eval-runner.md), [M05](../curriculum/05-test-courses-and-fact-checks.md) |

## Extension: `vector` (pgvector)

Enabled by the first migration (`CREATE EXTENSION IF NOT EXISTS vector`; its downgrade drops it). Requires a Postgres image that ships the extension files, such as `pgvector/pgvector:pg16`. Adds the `vector(n)` column type, the `<->` (L2) / `<=>` (cosine) / `<#>` (negative inner product) distance operators, and HNSW / IVFFlat indexes. No table uses it at the v0.0 layer; the knowledge store adds the first embedding column.

Added by: [M01](../curriculum/01-backend-and-data-store.md). Concept: [pgvector](../concepts/pgvector.md).

## alembic_version

Purpose: Alembic's record of which migration the database is at, so `alembic upgrade head` applies only the missing migrations. Managed by Alembic; never edit it by hand except to repair a broken migration state.

| Column | Type | Description |
|---|---|---|
| version_num | varchar(32), PK | Current head revision; exactly one row |

Relationships: none.

No application tables exist at this layer; later modules add them as new migrations.

Added by: [M01](../curriculum/01-backend-and-data-store.md)

## model_calls (proposed)

Purpose: one row per logical gateway call, an app-queryable usage and cost ledger alongside the full trace in Langfuse. **Proposed** — only exists if M02's open question "where is per-call usage stored?" is answered with "Postgres table + Langfuse".

| Column | Type | Description |
|---|---|---|
| id | uuid | Primary key |
| created_at | timestamptz | Call start |
| caller | text | e.g. `tutor`, `lesson_builder` |
| tier | text | `strong` / `mid` / `fast` |
| model | text | Concrete model the tier resolved to |
| prompt_ref | text | Prompt name@version (every gateway call has one since [M03](../curriculum/03-tracing-and-observability.md)) |
| input_tokens / output_tokens / cached_input_tokens | int | From the provider response |
| cost_usd | numeric | Estimate from the gateway's price table |
| latency_ms | int | Total, including retries |
| attempts | int | 1 = no retries |
| outcome | text | `ok` or the typed exception class name |
| trace_id | text, null | Link to the Langfuse trace |

Added by: [M02](../curriculum/02-model-gateway.md)
