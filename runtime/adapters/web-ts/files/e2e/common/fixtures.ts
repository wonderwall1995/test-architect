/**
 * test-architect fixtures. Import `test` and `expect` from here instead of "@playwright/test".
 * Missing config fails the test (it is never turned into a skip).
 * - api, gql: API requests (TA_API_BASE_URL). E2E tests also use `api` to seed and clean up data.
 * - page: the browser page for the e2e project; it requires TA_WEB_BASE_URL.
 */
import { test as base, expect, type APIRequestContext } from "@playwright/test";
import * as ta from "./ta";

type TestFixtures = {
  gql: ta.GraphQL;
  uniqueName: (label?: string) => string;
  cleanup: ta.Cleanup;
};
type WorkerFixtures = { api: APIRequestContext };

export const test = base.extend<TestFixtures, WorkerFixtures>({
  api: [
    async ({}, use) => {
      const ctx = await ta.newApiContext();
      await use(ctx);
      await ctx.dispose();
    },
    { scope: "worker" },
  ],
  gql: async ({ api }, use) => {
    await use(new ta.GraphQL(api, ta.graphqlPath()));
  },
  uniqueName: async ({}, use) => {
    await use(ta.unique);
  },
  cleanup: async ({}, use) => {
    const registry = new ta.Cleanup();
    await use(registry);
    await registry.run();
  },
  page: async ({ page }, use) => {
    ta.requireEnv("TA_WEB_BASE_URL");
    await use(page);
  },
});

export { expect };
export const rel = ta.rel;
