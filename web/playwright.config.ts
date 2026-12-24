import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "e2e",
  timeout: 90000,
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:8477",
    viewport: { width: 1366, height: 820 },
  },
  webServer: {
    command: "python -m tests.browser_server",
    cwd: "..",
    url: "http://127.0.0.1:8477/api/overview",
    timeout: 60000,
    reuseExistingServer: false,
  },
});
