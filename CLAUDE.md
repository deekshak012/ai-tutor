# ai-tutor

A generic, course-based AI tutor: slides, chat, voice, exercises, and homework feedback, adapting to how the learner performs. Full product spec: [docs/product-spec.md](docs/product-spec.md). Release plan: [docs/release-plan.md](docs/release-plan.md). Architecture: [docs/architecture/overview.md](docs/architecture/overview.md).

> **Project mode: Claude builds, Deeksha reads.** Claude builds every component, all issues are `owner:agent`, and Deeksha does not write code. Each component ships with a short explainer in `docs/curriculum/` that links straight to the real code, so Deeksha can read it once the component is built and see where each piece lives. Start at the syllabus: [docs/curriculum/README.md](docs/curriculum/README.md).

## Architecture principles

- Use agents only where the next step can't be known in advance. Everything else is a fixed workflow or plain code.
- Agents (Course Planner, Researcher, Tutor) and workflows (Lesson Builder, Reviewer, Assessor) share state through the database, not by passing conversations to each other — [ADR 0001](docs/decisions/0001-agents-share-state-through-database.md).
- Expensive work (research, lesson building, review) happens ahead of the learner; only the Tutor runs live.
- Model tiers match the job. All model calls go through one internal gateway module.
- The knowledge store doubles as a cache.
- Every workflow has a defined input and output so it can be evaluated on its own.

## Tech stack

- Backend: Python, FastAPI
- Database: Postgres + pgvector
- Frontend: React + TypeScript (Vite)
- Model calls: direct API calls through the internal gateway module — no agent frameworks at first ([ADR 0003](docs/decisions/0003-no-agent-frameworks-at-first.md))
- Tracing, prompt versioning, evals: Langfuse
- Testing/lint: pytest, ruff for the backend; Vitest, Biome for the frontend (Node version pinned in `frontend/.nvmrc`)
- Containers: Docker

## Repo layout

```
backend/
  app/                     FastAPI app (main.py, config.py, db.py; each component adds its module here)
  migrations/              Alembic migrations
  tests/                   pytest
docker-compose.yml         api + Postgres/pgvector for local dev
frontend/                  React + TypeScript (Vite): src/ (api/, components/, pages/), tests beside the code
docs/
  product-spec.md, release-plan.md
  architecture/overview.md
  data/guide.md            every table and field
  features/                (legacy) per-feature docs — superseded by curriculum/
  releases/                (legacy) per-version overviews — superseded by curriculum parts
  curriculum/              the syllabus: README.md + one explainer per component, linking to its code
  concepts/                standalone concept explainers, linked from curriculum modules
  decisions/                ADRs
  backlog/                 backlog draft (module list)
  templates/                doc + concept + decision + release templates; curriculum-module template
learning-log.md            personal notes, mine to edit, not touched by Claude after creation
.claude/
  skills/                   backlog-writer (writes module issues), explain
  agents/                   reviewer, doc-writer (writes the explainers)
  settings.json             hooks
.github/
  ISSUE_TEMPLATE/feature.md
  pull_request_template.md
  workflows/ci.yml
```

## Coding conventions

- Python: ruff for lint and format, enforced by a post-edit hook (see Hooks below). Type hints throughout.
- All model calls go through the one internal gateway module — never call provider SDKs directly from agent or workflow code.
- Every agent/workflow has a documented input and output contract.
- Follow existing patterns in the repo; don't introduce a new library or abstraction for something one file already does.
- Keep code readable for someone learning from it: clear names and small modules, since Deeksha reads the code through the explainer's links.

## Build-and-explain rules

This project exists for Deeksha to **understand how a course-based AI tutor works**, by reading explainers for components Claude has built.

- Claude builds every component (`owner:agent`). Deeksha doesn't write code and there is no `owner:deeksha`.
- **The GitHub issue is the source of truth.** Build only what an open issue asks for, and nothing beyond it. Never write code under an issue whose deliverable says no code. If the work needs to go beyond or differ from the issue, stop and get the issue updated first (with Deeksha's approval); don't let the PR drift from it.
- **Explanation in the same PR, always.** Every PR that adds or changes code also adds or updates the explainer covering that code, linking to the real files and functions (for example [backend/app/main.py](backend/app/main.py)). Never leave the explanation for a follow-up PR, and don't link to code that doesn't exist yet.
- An explainer for a component that isn't built yet is marked **Status: not built yet** in its header. When the component is built, the explainer is updated to match what was actually built (not what was planned) and the status changes to **built**.
- Every module is a **quick read**: about 5 minutes (~500–800 words), plain language, no code blocks. Point to code with links rather than pasting it. It covers what the component is, why it exists, how it works (one small Mermaid diagram), where it lives in the code, where data lives, and a short example. Long, exhaustive explainers were tried and found too verbose.
- Depth goes in the linked concept docs (`docs/concepts/`), not in the module.
- Modules are numbered in **build order** (M01, M02, …), which is also the reading order: each module depends only on modules before it.

## Workflow

1. Plan in chat.
2. `backlog-writer` skill turns a component into a GitHub issue (one per module, `owner:agent`; deliverable = code + explainer).
3. Pick an open issue whose deliverable includes code. Claude implements exactly what it says on a branch named `feature/<ID>-<short-name>` (e.g. `feature/PLAT-02-model-gateway`), with tests.
4. `doc-writer` writes or updates the explainer at `docs/curriculum/NN-slug.md` in the same PR, linking to the code.
5. `reviewer` checks the code against the issue and the explainer against the code. Hooks and CI run lint, tests, docs-check, and evals.
6. Deeksha merges, reads the explainer, answers the check-yourself questions, and closes the issue.

Every PR that touches code ships its explanation in the same PR — no exceptions.

## Hooks

- `PostToolUse` on `Edit`/`Write`, filtered to `*.py` files via the hook's `if` field: runs `ruff format` then `ruff check` on the touched file. Configured in `.claude/settings.json`. Non-blocking (`onFailure: continue`) — it won't stop an edit, and no test suites run on every edit.
- The frontend equivalent: `PostToolUse` on `Edit`/`Write`, filtered to `*.ts`, `*.tsx`, `*.css`, `*.json` and `*.html` files under `frontend/`: runs `biome check --write` (format, lint fixes, import order) on the touched file. Also non-blocking; it needs `jq` and an installed `frontend/node_modules`.

## Worktrees

Not set up yet. Introduce once there are independent issues to run in parallel, with a setup script handling per-worktree env vars, ports, and databases.
