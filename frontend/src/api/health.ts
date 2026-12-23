import { apiGet } from "./client";

/** What the backend's GET /health returns (backend/app/main.py). */
export type Health = { status: string };

export function getHealth(signal?: AbortSignal): Promise<Health> {
  return apiGet<Health>("/health", signal);
}
