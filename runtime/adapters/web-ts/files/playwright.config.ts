// test-architect Playwright config. tests-temp/ (tests/ after promotion) is this package.
//   e2e/api/**/*.api.spec.ts -> "api" project (APIRequestContext only, no browser)
//   e2e/**/*.spec.ts (outside e2e/api/) -> "e2e" project (page specs, Desktop Chrome)
// Helpers in e2e/api/ and e2e/common/ hold no assertions; specs import only those (gate checks it).
// No sample values (ports, URLs, accounts) are defaulted here; see e2e/common/ta.ts.
// TA_WEB_BASE_URL is read here only to set baseURL; a missing value fails the test in e2e/common/fixtures.ts.
import { defineConfig, devices } from "@playwright/test";

const web = (process.env.TA_WEB_BASE_URL ?? "").trim();

export default defineConfig({
  testDir: "./e2e",
  projects: [
    { name: "api", testMatch: "api/**/*.api.spec.ts" },
    {
      name: "e2e",
      testMatch: "**/*.spec.ts",
      testIgnore: "api/**",
      use: {
        ...devices["Desktop Chrome"],
        // Trailing slash so page.goto(rel("/items")) stays under a base URL that has a path prefix.
        baseURL: web ? (web.endsWith("/") ? web : `${web}/`) : undefined,
        trace: "retain-on-failure",
        screenshot: "only-on-failure",
      },
    },
  ],
  forbidOnly: true,
  fullyParallel: false,
  retries: 0,
  reporter: [["list"]],
  outputDir: "./test-results",
});
