import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

export default async function globalSetup() {
  const setupDirectory = path.dirname(fileURLToPath(import.meta.url));
  const backendDirectory = path.resolve(setupDirectory, "..", "..", "backend");
  const pythonExecutable = path.join(
    backendDirectory,
    ".venv",
    "Scripts",
    "python.exe"
  );
  const result = spawnSync(
    pythonExecutable,
    [path.join(backendDirectory, "tests", "playwright_setup.py")],
    {
      cwd: backendDirectory,
      env: process.env,
      encoding: "utf8",
    }
  );

  if (result.error) {
    throw new Error(`Could not prepare the isolated E2E database: ${result.error.message}`);
  }
  if (result.status !== 0) {
    throw new Error(
      `Could not prepare the isolated E2E database.\n${result.stderr || result.stdout}`
    );
  }
  console.log("Verified and initialized the isolated E2E SQLite database.");
}
