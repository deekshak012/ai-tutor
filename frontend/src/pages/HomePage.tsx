import { BackendStatus } from "../components/BackendStatus";

export function HomePage() {
  return (
    <section>
      <h1>ai-tutor</h1>
      <p>A course-based AI tutor.</p>
      <BackendStatus />
    </section>
  );
}
