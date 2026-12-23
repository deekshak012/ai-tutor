import { useEffect, useState } from "react";
import { getHealth } from "../api/health";

type Status =
  | { state: "checking" }
  | { state: "up"; status: string }
  | { state: "unreachable"; reason: string };

/** Asks the backend's health endpoint whether it's up, and shows the answer. */
export function BackendStatus() {
  const [status, setStatus] = useState<Status>({ state: "checking" });

  useEffect(() => {
    const controller = new AbortController();
    getHealth(controller.signal)
      .then((health) => setStatus({ state: "up", status: health.status }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return; // the page went away before the answer came
        const reason = error instanceof Error ? error.message : String(error);
        setStatus({ state: "unreachable", reason });
      });
    return () => controller.abort(); // runs when the component leaves the page
  }, []);

  if (status.state === "checking") return <p role="status">Checking the backend…</p>;
  if (status.state === "unreachable") {
    return <p role="status">Backend unreachable: {status.reason}</p>;
  }
  return <p role="status">Backend: {status.status}</p>;
}
