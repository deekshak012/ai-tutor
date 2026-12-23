import { afterEach, expect, it, vi } from "vitest";
import { ApiError, apiGet } from "./client";

afterEach(() => {
  vi.unstubAllGlobals();
});

function stubFetch(response: Response) {
  const fetchMock = vi.fn().mockResolvedValue(response);
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

it("sends the request under /api and returns the JSON body", async () => {
  const fetchMock = stubFetch(Response.json({ status: "ok" }));

  await expect(apiGet("/health")).resolves.toEqual({ status: "ok" });
  expect(fetchMock).toHaveBeenCalledWith("/api/health", expect.anything());
});

it("throws an ApiError carrying the status when the backend answers with an error", async () => {
  stubFetch(new Response("unavailable", { status: 503 }));

  const error = await apiGet("/health").catch((caught: unknown) => caught);

  expect(error).toBeInstanceOf(ApiError);
  expect(error).toMatchObject({ status: 503, message: "GET /health failed with status 503" });
});
