import { defineConfig, mergeConfig } from "vitest/config";
import viteConfig from "./vite.config.ts";

// Vitest runs unit tests only. Browser acceptance specs in e2e/ run under
// Playwright (`npm run test:e2e`); importing them into Vitest fails because
// @playwright/test cannot be loaded outside its own runner.
// mergeConfig keeps the Vite plugins and settings, which a separate
// vitest.config.ts would otherwise replace.
export default mergeConfig(
  viteConfig,
  defineConfig({
    test: {
      include: ["src/**/*.{test,spec}.{ts,tsx}"],
      exclude: ["e2e/**", "node_modules/**", "dist_react/**"],
    },
  }),
);
