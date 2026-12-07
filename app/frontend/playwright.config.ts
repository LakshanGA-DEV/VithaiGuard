import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  testMatch: /playwright_acceptance\.spec\.ts/,
  timeout: 60_000,
  retries: 0,
  workers: 1,
  projects: [
    {
      name: "chromium",
      use: {
        browserName: "chromium",
      },
    },
  ],
  use: {
    baseURL: process.env.VG_BASE_URL || "http://127.0.0.1:8765",
    headless: true,
    viewport: { width: 1280, height: 800 },
  },
});
