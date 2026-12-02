import { randomBytes, randomUUID } from "node:crypto";
import { mkdtempSync, rmSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const scriptDirectory = path.dirname(fileURLToPath(import.meta.url));
const frontendDirectory = path.resolve(scriptDirectory, "..");
const temporaryDirectory = mkdtempSync(
  path.join(os.tmpdir(), "orbit-ai-playwright-")
);
const databasePath = path.join(temporaryDirectory, "e2e.sqlite");
const databaseUrl = `sqlite:///${databasePath.replace(/\\/g, "/")}`;
const frontendUrl = "http://127.0.0.1:5174";
const environment = {
  ...process.env,
  ORBIT_E2E_RUN_DIRECTORY: temporaryDirectory,
  ORBIT_E2E_DATABASE_URL: databaseUrl,
  ORBIT_E2E_ADMIN_EMAIL: `e2e-${randomUUID()}@example.test`,
  ORBIT_E2E_ADMIN_PASSWORD: randomBytes(32).toString("base64url"),
  DATABASE_URL: databaseUrl,
  SECRET_KEY: randomBytes(32).toString("hex"),
  CORS_ORIGINS: frontendUrl,
  GEMINI_API_KEY: "",
};
const playwrightCli = path.join(
  frontendDirectory,
  "node_modules",
  "@playwright",
  "test",
  "cli.js"
);
const configPath = path.join(frontendDirectory, "playwright.config.js");

let exitCode = 1;
try {
  const result = spawnSync(
    process.execPath,
    [playwrightCli, "test", "--config", configPath],
    {
      cwd: frontendDirectory,
      env: environment,
      stdio: "inherit",
    }
  );
  if (result.error) {
    throw result.error;
  }
  exitCode = result.status ?? 1;
} finally {
  const resolvedDirectory = path.resolve(temporaryDirectory);
  if (
    path.dirname(resolvedDirectory) !== path.resolve(os.tmpdir()) ||
    !path.basename(resolvedDirectory).startsWith("orbit-ai-playwright-")
  ) {
    throw new Error("Refusing to remove a directory outside the isolated E2E target.");
  }
  rmSync(resolvedDirectory, { recursive: true });
}

process.exitCode = exitCode;
