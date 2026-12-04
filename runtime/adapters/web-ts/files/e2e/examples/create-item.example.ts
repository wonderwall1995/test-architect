/**
 * Browser E2E example: one user flow, verified on screen (SPEC layer rules: UI user flow).
 *
 * Not collected (the name does not end in .spec.ts). In P5, copy it for one screen in the inventory to
 * e2e/<page>.spec.ts (import ./common/fixtures there) and replace "<...>" with values confirmed from the product
 * (data-test attributes, roles, labels, routes). Do not fill them in by guessing.
 *
 * - Seed preconditions through the API (`api` fixture), not by clicking through other screens.
 * - Assert what only the screen shows (text, value, URL, validation message). Rules that the API can
 *   check (status codes, permissions, calculations) belong to the api project.
 * - Use auto-waiting assertions (expect(locator).toBeVisible() etc.). Never use fixed waits.
 */
import { test, expect, rel } from "../common/fixtures";

const SCREEN = "<screen path, e.g. the INVENTORY screen row>";
const COLLECTION = "<API collection path used for seeding and cleanup>";

test("creates an item from the form and shows it in the list", { tag: "@write" }, async ({ page, api, uniqueName, cleanup }) => {
  const name = uniqueName("e2e");
  cleanup.add(`delete items named ${name}`, async () => {
    const items = (await (await api.get(rel(COLLECTION))).json()) as Array<{ id: string; name: string }>;
    for (const item of items.filter((i) => i.name === name)) await api.delete(rel(`${COLLECTION}/${item.id}`));
  });

  await page.goto(rel(SCREEN));
  await page.getByLabel("<name field label>").fill(name);
  await page.getByRole("button", { name: "<submit button name>" }).click();

  await expect(page.getByTestId("<list test id>")).toContainText(name);
});

test("removes a seeded item from the list", { tag: "@write" }, async ({ page, api, uniqueName, cleanup }) => {
  const name = uniqueName("e2e");
  const created = await api.post(rel(COLLECTION), { data: { name } });
  expect(created.status(), await created.text()).toBe(201);
  const id = (await created.json()).id;
  cleanup.add(`delete ${id}`, () => api.delete(rel(`${COLLECTION}/${id}`)));

  await page.goto(rel(SCREEN));
  await page.getByRole("button", { name: `<delete button name> ${name}` }).click();

  await expect(page.getByTestId("<list test id>")).not.toContainText(name);
});
