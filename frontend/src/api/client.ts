// The one place the app talks to the backend: every request goes through here, so the
// base URL and error handling live in one file instead of in each page.

// Relative, so requests go to the server that served the page. In development, Vite
// forwards /api/... to the backend (see vite.config.ts).
export const API_BASE_URL = "/api";

/** The backend answered, but with an error status (4xx or 5xx). */
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, path: string) {
    super(`GET ${path} failed with status ${status}`);
    this.name = "ApiError";
    this.status = status;
  }
}

/**
 * GET a backend path, such as "/health", and return its JSON body.
 *
 * The body is trusted to have type T, not checked. An error status throws an ApiError;
 * that includes a stopped backend in development, where Vite's proxy answers 502 itself.
 * If nothing answers at all, fetch rejects with the browser's own error.
 */
export async function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!response.ok) {
    throw new ApiError(response.status, path);
  }
  return (await response.json()) as T;
}
