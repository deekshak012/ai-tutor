import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

// MemoryRouter stands in for the browser's address bar, so a test can open any URL.
function openAt(url: string) {
  render(
    <MemoryRouter initialEntries={[url]}>
      <App />
    </MemoryRouter>,
  );
}

it("the home page asks the backend's health endpoint and shows it's up", async () => {
  const fetchMock = vi.fn().mockResolvedValue(Response.json({ status: "ok" }));
  vi.stubGlobal("fetch", fetchMock);

  openAt("/");

  expect(screen.getByRole("heading", { name: "ai-tutor" })).toBeTruthy();
  expect(await screen.findByText("Backend: ok")).toBeTruthy();
  expect(fetchMock).toHaveBeenCalledWith("/api/health", expect.anything());
});

it("the home page says so when the backend is down (the dev proxy answers 502)", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("", { status: 502 })));

  openAt("/");

  expect(
    await screen.findByText("Backend unreachable: GET /health failed with status 502"),
  ).toBeTruthy();
});

it("the home page says so when nothing answers at all", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

  openAt("/");

  expect(await screen.findByText("Backend unreachable: Failed to fetch")).toBeTruthy();
});

it("an unknown URL shows the not-found page inside the app's layout", () => {
  vi.stubGlobal("fetch", vi.fn());

  openAt("/no-such-page");

  expect(screen.getByRole("heading", { name: "Page not found" })).toBeTruthy();
  expect(screen.getByRole("link", { name: "ai-tutor" })).toBeTruthy(); // the header
});
