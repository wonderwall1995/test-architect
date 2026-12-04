"""합성 서버용 TS(Playwright) 생성 테스트 내용. 키: tests-temp/e2e/api/ 아래 경로(API 테스트는 *.api.spec.ts)."""
REST = '''import { test, expect, rel } from "../../common/fixtures";

const RESOURCE = "/items";

test("create, read, delete", { tag: "@write" }, async ({ api, uniqueName, cleanup }) => {
  const name = uniqueName("rest");
  const created = await api.post(rel(RESOURCE), { data: { name } });
  expect(created.status(), await created.text()).toBe(201);
  const id = (await created.json()).id;
  cleanup.add(`delete ${id}`, () => api.delete(rel(`${RESOURCE}/${id}`)));
  const fetched = await api.get(rel(`${RESOURCE}/${id}`));
  expect(fetched.status()).toBe(200);
  expect((await fetched.json()).name).toBe(name);
  expect((await api.delete(rel(`${RESOURCE}/${id}`))).status()).toBe(204);
  expect((await api.get(rel(`${RESOURCE}/${id}`))).status()).toBe(404);
});

test("rejects missing name", async ({ api }) => {
  expect((await api.post(rel(RESOURCE), { data: {} })).status()).toBe(400);
});
'''

GRAPHQL = '''import { test, expect } from "../../common/fixtures";

const CREATE = "mutation($name: String!) { createItem(name: $name) { id name } }";
const GET = "query($id: ID!) { item(id: $id) { id name } }";
const DELETE = "mutation($id: ID!) { deleteItem(id: $id) }";

test("create, read, delete", { tag: "@write" }, async ({ gql, uniqueName, cleanup }) => {
  const name = uniqueName("gql");
  const item = (await gql.data(CREATE, { name })).createItem;
  cleanup.add("noop", () => undefined);
  expect((await gql.data(GET, { id: item.id })).item.name).toBe(name);
  expect((await gql.data(DELETE, { id: item.id })).deleteItem).toBe(true);
  expect((await gql.data(GET, { id: item.id })).item).toBeNull();
});

test("list contains created", async ({ gql, uniqueName }) => {
  const name = uniqueName("list");
  await gql.data(CREATE, { name });
  const names = (await gql.data("query { items { id name } }")).items.map((i: any) => i.name);
  expect(names).toContain(name);
});

test("unknown field is rejected", async ({ gql }) => {
  expect((await gql.errors("query { __ta_unknown_field__ }"))[0].message).toBeTruthy();
});
'''

FILES = {"items/items.api.spec.ts": REST, "graphql/items-graphql.api.spec.ts": GRAPHQL}
