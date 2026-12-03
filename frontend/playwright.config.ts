import { defineConfig, devices } from "@playwright/test";
import path from "node:path";

const root = path.resolve(__dirname, "..");
const backend = path.join(root, "backend");
const py = process.platform === "win32" ? path.join(backend, ".venv", "Scripts", "python.exe") : path.join(backend, ".venv", "bin", "python");
const PYTHON = process.env.E2E_PYTHON ?? (process.env.CI ? "python" : py);
const store = path.join(root, "backend", "storage-e2e");

const env = {
  STORAGE_DIR: store, DATABASE_URL: `sqlite:///${store.split(path.sep).join("/")}/e2e.db`,
  TRANSCRIPTION_ENGINE: "fake", FAKE_ENGINE_DELAY: "0.8", SUMMARY_PROVIDER: "fake",
  EMAIL_BACKEND: "smtp", SMTP_HOST: "127.0.0.1", SMTP_PORT: "8125", SMTP_STARTTLS: "false", SENDER_EMAIL: "scribe@example.test",
  ADMIN_PASSWORD: "", CORS_ORIGINS: "http://127.0.0.1:3100", RATE_LIMIT_PER_MINUTE: "1000",
};

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"], ["html", { open: "never" }]],
  globalSetup: "./e2e/global-setup.ts",
  use: { baseURL: "http://127.0.0.1:3100", trace: "retain-on-failure", screenshot: "only-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 800 } } },
  ],
  webServer: [
    { command: `"${PYTHON}" tests/mock_smtp.py 8125 8126`, cwd: backend, port: 8126, reuseExistingServer: false, env },
    { command: `"${PYTHON}" -m uvicorn app.main:app --port 8100`, cwd: backend, url: "http://127.0.0.1:8100/api/health", reuseExistingServer: false, env },
    { command: `"${PYTHON}" -m app.worker`, cwd: backend, wait: { stdout: /worker started/ }, reuseExistingServer: false, env: { ...env, PYTHONUNBUFFERED: "1" } },
    { command: "npm run build && npx next start -p 3100", url: "http://127.0.0.1:3100/login", timeout: 240_000, reuseExistingServer: false, env: { BACKEND_URL: "http://127.0.0.1:8100", NEXT_PUBLIC_API_ORIGIN: "http://127.0.0.1:8100" } },
  ],
});
