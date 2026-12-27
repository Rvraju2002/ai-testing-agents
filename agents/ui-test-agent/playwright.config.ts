import { defineConfig, devices } from "@playwright/test";

const APP_URL = process.env.APP_URL ?? "http://127.0.0.1:8000";
const REPORT_DIR = process.env.PW_REPORT_DIR ?? "../../reports/ui";

export default defineConfig({
  testDir: "./tests",
  outputDir: `${REPORT_DIR}/test-results`,
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  // One retry: a test that fails and then passes is reported as FLAKY by the summarizer.
  retries: 1,
  workers: process.env.CI ? 2 : undefined,
  timeout: 15_000,
  expect: { timeout: 5_000 },
  reporter: [
    ["list"],
    ["json", { outputFile: `${REPORT_DIR}/results.json` }],
    ["html", { outputFolder: `${REPORT_DIR}/html`, open: "never" }],
  ],
  use: {
    baseURL: APP_URL,
    screenshot: "only-on-failure",
    trace: "on-first-retry",
    video: (process.env.PW_VIDEO as "on" | "off" | "retain-on-failure") ?? "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  // Standalone use: start the demo app if it is not already running (the orchestrator starts it itself).
  webServer: {
    command:
      "uv run --project ../.. uvicorn --app-dir ../../apps/demo-app/backend app.main:app --port 8000",
    url: `${APP_URL}/api/health`,
    reuseExistingServer: true,
    timeout: 60_000,
  },
});
