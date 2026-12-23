// Vite builds and serves the app; Vitest (the test runner) reads the same file.
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// The backend from docker-compose. In the browser, the app calls /api/...; Vite's server
// forwards those requests here and strips the /api prefix, so /api/health reaches /health.
// Same origin for the browser, so the backend needs no CORS setup.
const BACKEND_URL = "http://localhost:8000";

const proxy = {
  "/api": {
    target: BACKEND_URL,
    changeOrigin: true,
    rewrite: (path: string) => path.replace(/^\/api/, ""),
  },
};

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy },
  preview: { port: 4173, proxy },
  test: { environment: "jsdom" },
});
