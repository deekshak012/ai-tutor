import { useEffect, useState } from "react";
import { getHealth } from "../api/health";

type Check =
  | { state: "checking" }
  | { state: "up"; answer: string }
  | { state: "unreachable"; reason: string };

/** Asks the backend's health endpoint whether it's up, and shows the answer. */
export function BackendStatus() {
  const [check, setCheck] = useState<Check>({ state: "checking" });

  useEffect(() => {
    const controller = new AbortController();
    getHealth(controller.signal)
      .then((health) => setCheck({ state: "up", answer: health.status }))
      .catch((error: unknown) => {
        // Cancelled because the component left the page. In development, React's
        // StrictMode does this once on purpose, so one cancelled request is normal.
        if (controller.signal.aborted) return;
        const reason = error instanceof Error ? error.message : String(error);
        setCheck({ state: "unreachable", reason });
      });
    return () => controller.abort(); // runs when the component leaves the page
  }, []);

  if (check.state === "checking") return <p role="status">Checking the backend…</p>;
  if (check.state === "unreachable") {
    return <p role="status">Backend unreachable: {check.reason}</p>;
  }
  return <p role="status">Backend: {check.answer}</p>;
}
