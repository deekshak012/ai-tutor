# Concept: API client

## What it is

An API client is the one module in a frontend that makes HTTP calls to the backend. Pages never call `fetch` (the browser's built-in request function) themselves. They call small, named functions such as `getHealth()`, and those use a shared helper that knows the backend's address and how to turn a bad response into an error.

## Why it matters here

Every page in ai-tutor will read or write backend data: courses, outlines, lessons, Tutor messages. With one client, the base address, headers and error handling are decided in one file, and a change to any of them is a one-file change. [M06 — Frontend shell](../curriculum/06-frontend-shell.md) builds the client and its first caller, the health check.

## How it works

- **A relative base URL.** The client sends every request to `/api/...` on whichever server served the page, instead of hard-coding `http://localhost:8000`. The same code then works wherever the app is hosted, as long as that server forwards `/api`.
- **Same origin, so no CORS.** Browsers treat a different scheme, host or port as a different *origin*. They block a page's calls to another origin unless that server sends CORS headers to allow it. Because the browser only ever talks to the server that served the page, the backend needs no CORS setup.
- **The proxy.** In development, Vite's server forwards `/api/...` to the backend and strips the prefix, so `/api/health` arrives as `/health`. The backend's routes don't know about `/api` at all.
- **Three outcomes per call.** The backend answers with success (return the JSON), the backend answers with an error status such as 404 or 503 (throw an `ApiError` that carries the status), or the request never gets an answer (the browser rejects with its own error, usually "Failed to fetch"). Through the proxy, a stopped backend is the second case: the proxy itself answers 502 Bad Gateway.
- **Types are a promise, not a check.** TypeScript is told what shape the JSON has, but nothing checks it when the response arrives. If the backend changed a field name, the frontend would only notice when something broke. The usual fixes are runtime validation (a schema library) or generating the frontend types from the backend's OpenAPI description. ai-tutor does neither yet.
- **Cancellation.** An `AbortController` can cancel a request that's still in flight. A component cancels its request when it leaves the page, so a late answer doesn't update a page that's no longer shown. In development, React's StrictMode mounts each component twice on purpose, so one cancelled request in the browser's Network tab is normal.
- **One function per endpoint.** A thin wrapper per backend route (`getHealth`, later `getCourse`, and so on) keeps URLs and response types out of the pages.

## Further reading

- MDN, Using the Fetch API: https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch
- MDN, Cross-Origin Resource Sharing (CORS): https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS
- Vite `server.proxy`: https://vite.dev/config/server-options#server-proxy
- MDN, AbortController: https://developer.mozilla.org/en-US/docs/Web/API/AbortController
