"""합성 서버 화면(GET /)용 TS(Playwright) E2E 생성 테스트 내용. 키: tests-temp/e2e/ 아래 경로(페이지 Spec)."""
ITEMS = '''import { test, expect, rel } from "./common/fixtures";

type Item = { id: string; name: string };

test("adds an item from the form and lists it", { tag: "@write" }, async ({ page, api, uniqueName, cleanup }) => {
  const name = uniqueName("e2e");
  cleanup.add(`delete ${name}`, async () => {
    const items = (await (await api.get(rel("/items"))).json()) as Item[];
    for (const item of items.filter((i) => i.name === name)) await api.delete(rel(`/items/${item.id}`));
  });
  await page.goto(rel("/"));
  await page.getByLabel("Name").fill(name);
  await page.getByRole("button", { name: "Add" }).click();
  await expect(page.getByTestId("items")).toContainText(name);
});

test("rejects an empty name on screen", async ({ page }) => {
  await page.goto(rel("/"));
  await page.getByRole("button", { name: "Add" }).click();
  await expect(page.getByRole("alert")).toHaveText("Name is required");
});

test("deletes a seeded item from the list", { tag: "@write" }, async ({ page, api, uniqueName, cleanup }) => {
  const name = uniqueName("e2e");
  const created = await api.post(rel("/items"), { data: { name } });
  expect(created.status()).toBe(201);
  const id = ((await created.json()) as Item).id;
  cleanup.add(`delete ${id}`, async () => {
    const resp = await api.delete(rel(`/items/${id}`));
    expect([204, 404]).toContain(resp.status());
  });
  await page.goto(rel("/"));
  await expect(page.getByTestId("items")).toContainText(name);
  await page.getByRole("button", { name: `Delete ${name}` }).click();
  await expect(page.getByTestId("items")).not.toContainText(name);
});
'''

FILES = {"items.spec.ts": ITEMS}
