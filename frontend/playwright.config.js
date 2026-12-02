import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "@playwright/test";

const frontendDirectory = path.dirname(fileURLToPath(import.meta.url));
const backendDirectory = path.resolve(frontendDirectory, "..", "backend");
const requiredEnvironment = [
  "ORBIT_E2E_RUN_DIRECTORY",
  "ORBIT_E2E_DATABASE_URL",
  "ORBIT_E2E_ADMIN_EMAIL",
  "ORBIT_E2E_ADMIN_PASSWORD",
];
if (requiredEnvironment.some((name) => !process.env[name])) {
  throw new Error("Run E2E tests with npm run test:e2e to create an isolated test environment.");
}

const backendPort = 8011;
const frontendPort = 5174;
const frontendUrl = `http://127.0.0.1:${frontendPort}`;
const backendUrl = `http://127.0.0.1:${backendPort}`;

const frontendEnvironment = { ...process.env };
delete frontendEnvironment.DATABASE_URL;
delete frontendEnvironment.SECRET_KEY;
delete frontendEnvironment.GEMINI_API_KEY;
delete frontendEnvironment.ORBIT_E2E_ADMIN_EMAIL;
delete frontendEnvironment.ORBIT_E2E_ADMIN_PASSWORD;
delete frontendEnvironment.ORBIT_E2E_RUN_DIRECTORY;
delete frontendEnvironment.ORBIT_E2E_DATABASE_URL;
frontendEnvironment.VITE_API_BASE_URL = backendUrl;

export default defineConfig({
  testDir: "./e2e",
  testMatch: "**/*.spec.js",
  fullyParallel: false,
  workers: 1,
  reporter: [["html", { outputFolder: "playwright-report", open: "never" }]],
  globalSetup: "./e2e/global-setup.js",
  outputDir: "test-results",
  use: {
    baseURL: frontendUrl,
    browserName: "chromium",
    screenshot: "only-on-failure",
    trace: "off",
  },
  projects: [
    {
      name: "chromium",
      use: { browserName: "chromium" },
    },
  ],
  webServer: [
    {
      command: `"${path.join(
        backendDirectory,
        ".venv",
        "Scripts",
        "python.exe"
      )}" -m uvicorn app.main:app --host 127.0.0.1 --port ${backendPort}`,
      cwd: backendDirectory,
      url: `${backendUrl}/health`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        ...process.env,
      },
    },
    {
      command: `npm run dev -- --host 127.0.0.1 --port ${frontendPort} --strictPort`,
      cwd: frontendDirectory,
      url: frontendUrl,
      reuseExistingServer: false,
      timeout: 120_000,
      env: frontendEnvironment,
    },
  ],
});
