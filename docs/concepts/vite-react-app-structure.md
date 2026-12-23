# Concept: Vite + React app structure

## What it is

A modern web frontend is usually three tools working together:

- **React** builds the page out of *components*: functions that return a piece of the page (a header, a status line, a whole page). Components can hold state and re-draw when it changes.
- **TypeScript** is JavaScript with types, so mistakes such as a misspelled field are caught before the code runs.
- **Vite** is the build tool. During development it runs a local server that sends the source straight to the browser and refreshes the page as files change. For release, it bundles everything into a few plain files that any web server can host.

On top of that, a **router** (here React Router) turns the app into a *single-page app*: the browser loads one HTML page once, and the router swaps pages in and out as the URL changes, without asking the server for a new page.

## Why it matters here

Every learner-facing screen in ai-tutor (course creation, outline editing, slides and chat) is a page in this app. [M06 — Frontend shell](../curriculum/06-frontend-shell.md) sets up the frame those pages slot into.

## How it works

- **Entry point.** `index.html` has one empty element and loads one script (`src/main.tsx`). That script mounts the top-level `App` component into the empty element. Everything visible after that is drawn by React.
- **Routes.** The route table maps URL paths to pages. An *index* route matches the parent's own path (here `/`), and a `*` route catches every URL nothing else matched, which is how a not-found page works.
- **Layout routes.** A route with no path can wrap other routes. Its component draws the shared frame (header, navigation) and puts an `Outlet` where the matched child page goes. Every page gets the same frame without repeating it.
- **Two kinds of router.** `BrowserRouter` follows the real address bar. `MemoryRouter` keeps the URL in memory, which lets a test "open" any URL without a browser.
- **State and effects.** `useState` holds a value that re-draws the component when it changes. `useEffect` runs code after the component appears, such as fetching data. The function it returns runs when the component leaves the page, which is where an unfinished request gets cancelled.
- **Folders by role.** `api/` talks to the backend, `components/` holds reusable pieces, `pages/` holds one component per route. Tests sit beside the code they test.
- **Type-checking is a separate step.** Vite strips the types out without checking them, to stay fast. So the build runs the TypeScript compiler first (`tsc --noEmit`, which checks but writes nothing), then Vite's bundler.
- **Dev, build, preview.** `npm run dev` is the live-reloading server. `npm run build` makes the bundle in `dist/`. `npm run preview` serves that bundle locally, which is the closest local check of what would ship.
- **Tests.** Vitest runs tests using Vite's own settings. `jsdom` gives it a fake browser page in Node, and Testing Library finds things on that page the way a user would: by visible text and role ("the heading named ai-tutor").

## Further reading

- Vite guide: https://vite.dev/guide/
- React, "Thinking in React" and the `useEffect` docs: https://react.dev/learn
- React Router docs (routes, layout routes, `Outlet`): https://reactrouter.com/
- Testing Library guiding principles: https://testing-library.com/docs/guiding-principles
