import assert from "node:assert/strict";
import test from "node:test";
import viteConfig from "../vite.config.js";

function configureProduction(apiUrl) {
  const previous = process.env.VITE_API_BASE_URL;
  try {
    if (apiUrl === undefined) {
      delete process.env.VITE_API_BASE_URL;
    } else {
      process.env.VITE_API_BASE_URL = apiUrl;
    }
    return viteConfig({ mode: "production" });
  } finally {
    if (previous === undefined) {
      delete process.env.VITE_API_BASE_URL;
    } else {
      process.env.VITE_API_BASE_URL = previous;
    }
  }
}

test("production build requires an explicit API URL", () => {
  assert.throws(
    () => configureProduction(undefined),
    /VITE_API_BASE_URL must be set/
  );
});

test("production build rejects localhost and non-HTTPS API URLs", () => {
  assert.throws(
    () => configureProduction("http://api.example.test"),
    /must use HTTPS/
  );
  assert.throws(
    () => configureProduction("https://localhost:8000"),
    /must use HTTPS/
  );
});

test("production build accepts a credential-free HTTPS API URL", () => {
  assert.doesNotThrow(() =>
    configureProduction("https://api.example.invalid")
  );
});

test("development config retains local defaults without a production URL", () => {
  const config = viteConfig({ mode: "development" });
  assert.equal(config.base, "/");
});

test("production config uses the GitHub Pages project path", () => {
  const config = configureProduction("https://api.example.invalid");
  assert.equal(config.base, "/orbit-ai/");
});
