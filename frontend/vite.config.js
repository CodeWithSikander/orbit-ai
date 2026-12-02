import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

function requireProductionApiUrl(value) {
  if (!value) {
    throw new Error(
      "VITE_API_BASE_URL must be set to the deployed HTTPS API URL for production builds."
    );
  }

  let url;
  try {
    url = new URL(value);
  } catch {
    throw new Error("VITE_API_BASE_URL must be a valid HTTPS URL.");
  }

  const hostname = url.hostname.toLowerCase();
  if (
    url.protocol !== "https:" ||
    ["localhost", "127.0.0.1", "::1", "[::1]"].includes(hostname) ||
    hostname.endsWith(".localhost") ||
    url.username ||
    url.password
  ) {
    throw new Error(
      "VITE_API_BASE_URL must use HTTPS and must not point to localhost or include credentials."
    );
  }
}

export default defineConfig(({ mode }) => {
  if (mode === "production") {
    const { VITE_API_BASE_URL: apiBaseUrl } = loadEnv(
      mode,
      process.cwd(),
      "VITE_"
    );
    requireProductionApiUrl(apiBaseUrl);
  }

  return {
    plugins: [react(), tailwindcss()],
    server: {
      port: 5173,
      host: "127.0.0.1",
    },
  };
});
