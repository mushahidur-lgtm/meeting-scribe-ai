import { defineConfig, devices } from "@playwright/test";

// Runs against the stack started by scripts\start.ps1 (http://localhost:3000 + API http://localhost:8000).
// Start it first; CI does so with fake engines and an isolated storage folder.
export default defineConfig({
  testDir: "./e2e-local",
  globalSetup: "./e2e/global-setup.ts",
  fullyParallel: false,
  workers: 1,
  timeout: 60_000,
  reporter: [["list"], ["html", { open: "never", outputFolder: "playwright-report-local" }]],
  outputDir: "test-results-local",
  use: { baseURL: process.env.LOCAL_WEB ?? "http://localhost:3000", trace: "retain-on-failure", screenshot: "only-on-failure" },
  projects: [{ name: "local-desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 800 } } }],
});
