/**
 * Application configuration
 * Supports both build-time (Vite) and runtime (Cloud Run) environment variables
 */

// Runtime config (injected at container startup for Cloud Run)
declare global {
  interface Window {
    __APP_CONFIG__?: {
      VITE_API_BASE_URL?: string;
      VITE_APP_ENV?: string;
    };
  }
}

// Get config from runtime (window) or build-time (import.meta.env)
function getConfig() {
  // Priority 1: Runtime config (for Cloud Run with env vars)
  if (typeof window !== "undefined" && window.__APP_CONFIG__) {
    const runtimeConfig = window.__APP_CONFIG__;
    // Only use runtime config if it has actual values (not empty object)
    if (runtimeConfig.VITE_API_BASE_URL || runtimeConfig.VITE_APP_ENV) {
      console.log("Using runtime config from window.__APP_CONFIG__:", runtimeConfig);
      return runtimeConfig;
    }
  }

  // Priority 2: Build-time config (for local dev with .env files)
  const buildTimeConfig = {
    VITE_API_BASE_URL: import.meta.env.VITE_API_BASE_URL,
    VITE_APP_ENV: import.meta.env.VITE_APP_ENV || import.meta.env.MODE || "development",
  };
  console.log("Using build-time config from import.meta.env:", buildTimeConfig);
  return buildTimeConfig;
}

const config = getConfig();

export const API_BASE_URL = (
  config.VITE_API_BASE_URL || "http://localhost:8000"
).replace(/\/$/, "");

export const APP_ENV = (config.VITE_APP_ENV || "development").toLowerCase();

export const IS_PRODUCTION = APP_ENV === "production";
export const IS_DEVELOPMENT = APP_ENV === "development";

// Full API URL with /api/v1 path
export const FULL_API_URL = `${API_BASE_URL}/api/v1`;

console.log("App Config:", {
  API_BASE_URL,
  APP_ENV,
  IS_PRODUCTION,
  IS_DEVELOPMENT,
});

