import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: {
    timeout: 15_000,
  },
  fullyParallel: false,
  workers: 1,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:3000",
    channel: "chrome",
    headless: true,
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command:
        "C:\\RESQ-AI\\backend\\.venv\\Scripts\\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000",
      cwd: "C:\\RESQ-AI\\backend",
      url: "http://127.0.0.1:8000/api/health",
      reuseExistingServer: false,
      timeout: 30_000,
      env: {
        RESQ_DATABASE_URL: "sqlite:///./playwright_e2e.db",
        RESQ_ALLOWED_ORIGINS: "http://127.0.0.1:3000,http://localhost:3000",
        RESQ_LOGIN_RATE_LIMIT_PER_MIN: "60",
        RESQ_API_RATE_LIMIT_PER_MIN: "600",
      },
    },
    {
      command: "npx next start -p 3000 -H 127.0.0.1",
      cwd: "C:\\RESQ-AI\\frontend",
      url: "http://127.0.0.1:3000",
      reuseExistingServer: false,
      timeout: 45_000,
    },
  ],
});
