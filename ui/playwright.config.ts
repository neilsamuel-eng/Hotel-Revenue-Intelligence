import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  timeout: 35000,
  workers: 1,
  outputDir: "../data/local/ui-test-results",
  use: {
    baseURL: process.env.HOTEL_TEST_BROWSER_URL ?? "http://127.0.0.1:8527",
    ignoreHTTPSErrors: true,
  },
  webServer: process.env.HOTEL_TEST_BROWSER_URL
    ? undefined
    : {
        command: "python -m http.server 8527 --bind 127.0.0.1 --directory out",
        url: "http://127.0.0.1:8527",
        reuseExistingServer: false,
        timeout: 20000,
      },
});
