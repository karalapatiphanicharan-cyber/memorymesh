import { defineConfig, devices } from "@playwright/test";

/**
 * E2E tests expect an isolated backend and a built frontend:
 *   E2E_API_URL=http://127.0.0.1:8001
 *   E2E_BASE_URL=http://127.0.0.1:4173
 * See docs/testing-guide.md for the exact setup commands.
 */
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  timeout: 90_000,
  expect: { timeout: 20_000 },
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://127.0.0.1:4173",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
});
