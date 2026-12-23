# M06 — Frontend shell

Part 2 · Issue [#6](https://github.com/deekshak012/ai-tutor/issues/6) · **Status: built** · ~5 min read · Read first: [M05](05-test-courses-and-fact-checks.md) · Next: M07 — Course data model + API

**In one line:** a small React + TypeScript web app, built and served by Vite, with a page frame, a route table and one API client. So far it does one thing: ask the backend whether it's up and show the answer.

## Why it exists

Every screen a learner will use is a page in this app: course creation (M08), the outline editor (M10), slides and chat (M18). With the frame in place, those modules just add a page and a route.

It also settles how the browser talks to the backend: one client file and one forwarding rule, not every page hard-coding the backend's address and handling errors its own way.

## Three ideas first

- **Vite** turns the TypeScript and React source into files a browser can run. In development it serves them and refreshes the page on every change. `npm run build` bundles the app, and `vite preview` serves that bundle locally.
- **A route** maps a URL path to a page. The browser loads one HTML page once, and React Router then swaps pages as the URL changes, without asking the server for a new page.
- **A proxy** forwards requests. The page comes from port 5173 and the backend is on 8000. Browsers block calls to a different port (another "origin") unless the backend opts in, which is called CORS. So the app asks its own server for `/api/health`, and Vite forwards it as `/health`. With one origin, the backend needs no CORS setup.

## How it works

```mermaid
flowchart LR
    subgraph Browser
        R["Route table → Home page"] --> S[BackendStatus] --> C["API client<br/>GET /api/health"]
    end
    C --> V["Vite server :5173<br/>(proxy strips /api)"]
    V -->|GET /health| API["FastAPI backend :8000"]
```

1. The browser opens http://localhost:5173. Vite serves `index.html`, which loads `main.tsx`. That wraps the app in a `BrowserRouter`, which follows the address bar.
2. The route table picks the page (`/` is home, anything else is not-found) inside a shared layout: a header, then the page.
3. The home page's `BackendStatus` shows "Checking the backend…" and calls the API client, which requests `/api/health`.
4. Vite's proxy passes that to the backend's `/health` route. It answers `{"status": "ok"}` and the page shows "Backend: ok".
5. Otherwise it shows "Backend unreachable:" and a reason: an `ApiError` naming the status if the backend answered with an error, or the browser's own "Failed to fetch" if nothing answered. Leaving the page early cancels the request.

## Where it lives in the code

- [frontend/index.html](../../frontend/index.html): the one HTML page. It loads [main.tsx](../../frontend/src/main.tsx), which mounts the app in the [`BrowserRouter`](../../frontend/src/main.tsx#L14).
- [frontend/src/App.tsx](../../frontend/src/App.tsx): the route table, [`App`](../../frontend/src/App.tsx#L7). New pages add a route here. The [`*` route](../../frontend/src/App.tsx#L12) catches unknown URLs.
- [Layout.tsx](../../frontend/src/components/Layout.tsx): the frame around every page. The page goes where the [`Outlet`](../../frontend/src/components/Layout.tsx#L13) sits. The two pages are [HomePage.tsx](../../frontend/src/pages/HomePage.tsx) and [NotFoundPage.tsx](../../frontend/src/pages/NotFoundPage.tsx).
- [BackendStatus.tsx](../../frontend/src/components/BackendStatus.tsx): [makes the health call](../../frontend/src/components/BackendStatus.tsx#L13) when it appears, and [cancels it](../../frontend/src/components/BackendStatus.tsx#L22) if it leaves first.
- [frontend/src/api/client.ts](../../frontend/src/api/client.ts): the one place the app talks to the backend. [`apiGet`](../../frontend/src/api/client.ts#L26) adds `/api` and returns the JSON (its shape is trusted, not checked). [`ApiError`](../../frontend/src/api/client.ts#L9) is the error-status case.
- [health.ts](../../frontend/src/api/health.ts): [`getHealth`](../../frontend/src/api/health.ts#L6) wraps the backend's [`/health` route](../../backend/app/main.py#L10).
- [frontend/vite.config.ts](../../frontend/vite.config.ts): the dev (5173) and preview (4173) servers and the [proxy rule](../../frontend/vite.config.ts#L10). Vitest, the test runner, reads it too.
- Tooling: [package.json](../../frontend/package.json) (the npm commands; `build` type-checks first), [biome.json](../../frontend/biome.json) (Biome, the frontend's ruff: lint and format), [.nvmrc](../../frontend/.nvmrc) (Node 26; [.npmrc](../../frontend/.npmrc) makes npm refuse other versions).
- Tests: [client.test.ts](../../frontend/src/api/client.test.ts) checks the `/api` prefix and `ApiError`. [App.test.tsx](../../frontend/src/App.test.tsx) opens URLs in an in-memory address bar to check the home page's three outcomes (up, the proxy's 502, nothing answering) and the not-found page. `fetch` is faked, so no backend is needed.
- [CI's `frontend` job](../../.github/workflows/ci.yml#L110) runs Biome, the build and the tests. A [post-edit hook](../../.claude/settings.json#L25) runs Biome on each `.ts`, `.tsx` or `.css` file Claude edits.

## What it does *not* do

- No features yet: no courses, lessons or chat.
- It isn't in docker-compose, and the proxy exists only in Vite's dev and preview servers. Production hosting, and what forwards `/api` there, isn't decided.

## Where data lives

Nowhere. The frontend stores nothing (no browser storage, no tables). What it shows comes from the backend on each page load, so the [data guide](../data/guide.md) has no frontend entries.

## Example

To run it, start the backend (`docker compose up`, or uvicorn on port 8000). Then in `frontend/`, with Node 26, run `npm install` and `npm run dev`, and open http://localhost:5173.

Checked by hand with `vite preview` on port 4173:

- `/api/health` returned 200 `{"status":"ok"}`: the proxy dropped `/api` and reached `/health`.
- Headless Chrome showed the header "ai-tutor", the heading "ai-tutor", "A course-based AI tutor." and "Backend: ok".
- With the backend stopped, the proxy itself answered 502, so the page would read "Backend unreachable: GET /health failed with status 502".

## Check yourself

1. Why does the app call `/api/health` and not `http://localhost:8000/health`, and what does Vite do with that request?
2. M08 adds a course-creation page. Where is its URL defined, where does its backend call go, and what shouldn't it need to touch?
3. With the backend stopped, why does the page report status 502 rather than "Failed to fetch"?

## Go deeper (optional)

[Vite + React app structure](../concepts/vite-react-app-structure.md) · [API client](../concepts/api-client.md) · [Health checks](../concepts/health-checks.md)
