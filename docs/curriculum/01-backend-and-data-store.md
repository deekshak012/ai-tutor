# M01 — Backend & data store

Part 1 · Issue [#1](https://github.com/deekshak012/ai-tutor/issues/1) · **Status: built** · ~5 min read · Next: [M02 — Model gateway](02-model-gateway.md)

**In one line:** a FastAPI web app plus one Postgres database with the pgvector extension, started together by Docker Compose. Every other component sits on this foundation.

## The three pieces

1. **FastAPI app:** a Python web process that turns HTTP requests from the frontend into function calls and sends back JSON.
2. **Postgres + pgvector:** the one database for all shared state: course plans, lessons, the knowledge store with its embeddings, and the learner model.
3. **Migrations and containers:** migrations (written with Alembic) are versioned scripts that grow the database schema one step at a time. Docker Compose starts the app and the database the same way on every machine.

## Why the database matters so much

[ADR 0001](../decisions/0001-agents-share-state-through-database.md) says agents and workflows never pass conversations to each other. The Researcher writes to the database, the Lesson Builder reads from it later, and the Tutor reads what was built ahead of time. So the database is how the components communicate, not just where things are stored.

The knowledge store also needs to "find material similar in meaning to this question", so the database has to store vectors as well. That's what pgvector adds.

## How it works

```mermaid
flowchart LR
    FE[Frontend] -->|HTTP| API["FastAPI app<br/>(api container)"]
    API -->|SQL| DB[("Postgres + pgvector<br/>(db container)")]
```

**Starting up**

1. `docker compose up` starts two containers: `db` and `api`.
2. Compose waits until Postgres actually accepts connections (a health check), then starts `api`.
3. `api` runs any pending migrations first, then starts the web server. If a migration fails, the server never starts.

**Serving a request**

1. FastAPI matches the URL to a route function and validates the inputs.
2. If the route needs data, it opens a database session for just this request, runs its query, and closes the session afterwards.
3. The result goes back to the frontend as JSON.

The `/health` endpoint answers "I'm alive" without touching the database. That way a short database outage doesn't cause every API instance to be restarted.

## Where it lives in the code

- [docker-compose.yml](../../docker-compose.yml): starts the `db` and `api` containers. The `healthcheck` on `db` and `condition: service_healthy` on `api` are the "wait until Postgres is ready" step.
- [backend/Dockerfile](../../backend/Dockerfile): builds the `api` image. Its [last line](../../backend/Dockerfile#L14) runs the migrations and then starts the web server, in that order.
- [backend/app/main.py](../../backend/app/main.py): the FastAPI app and the [`/health` route](../../backend/app/main.py#L10). That's the only route so far.
- [backend/app/config.py](../../backend/app/config.py): settings such as the database URL, read from environment variables or a `.env` file.
- [backend/app/db.py](../../backend/app/db.py): the database connection ([`make_engine`](../../backend/app/db.py#L11)) and [`SessionLocal`](../../backend/app/db.py#L16), which hands out a session per request. No route uses it yet; the first routes that need data will.
- [backend/migrations/versions/0001_enable_pgvector.py](../../backend/migrations/versions/0001_enable_pgvector.py): the first migration. All it does is switch on the `vector` extension.
- [backend/tests/](../../backend/tests/): [test_health.py](../../backend/tests/test_health.py) checks `/health`, and [test_migrations.py](../../backend/tests/test_migrations.py) runs the migrations against a real database.

## Where data lives

- At this layer there are no application tables yet. There's only the `vector` extension and Alembic's `alembic_version` table, which records which migrations have run.
- The database files sit in a Docker volume, so they survive restarts.
- Later modules add the real tables (courses, knowledge store, lessons, learner model). The full list is in the [data guide](../data/guide.md).

## Why one database, not a separate vector database

A knowledge-store row holds the content, its topic tags, where it came from, whether it's verified, and its embedding, all together. So a single query can ask for "nearest in meaning, *and* in this course, *and* verified". With a separate vector database you'd have to keep two stores in sync and do the filtering in code.

The knowledge store also doubles as a cache: the system checks it before researching a topic again.

## Example

A learner in course 42 asks the Tutor a free-form question about p-values.

1. The question is turned into an embedding. (Embeddings aren't built yet; when they are, the call will go through the [model gateway](02-model-gateway.md).)
2. It runs one query: rows for course 42 that aren't unverified, ordered by closeness in meaning, top 5.

The ordinary filters and the vector search happen in one query, in the same database that holds the courses and lessons.

## Check yourself

1. Why is the database more than "just storage" in ai-tutor? What would break if the Researcher handed its findings straight to the Lesson Builder?
2. Why does `/health` deliberately not check the database?
3. Give one query that would be awkward if the vectors lived in a separate vector database.

## Go deeper (optional)

[FastAPI app structure](../concepts/fastapi-app-structure.md) · [Postgres as the single store](../concepts/postgres-as-single-store.md) · [pgvector](../concepts/pgvector.md) · [Database migrations](../concepts/database-migrations.md) · [Containerized local dev](../concepts/containerized-local-dev.md) · [Health checks](../concepts/health-checks.md)
