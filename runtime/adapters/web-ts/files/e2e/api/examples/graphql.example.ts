/**
 * GraphQL check example: read (no errors + meaningful data), write (create -> read back -> delete), error path.
 *
 * Not collected. In P5, replace the operation and field names with the schema's real ones and copy it to
 * e2e/api/<area>/<operation>.api.spec.ts.
 */
import { test, expect } from "../../common/fixtures";

const LIST = "query { <list field> { id name } }";
const CREATE = "mutation($name: String!) { <create field>(name: $name) { id name } }";
const GET = "query($id: ID!) { <single field>(id: $id) { id name } }";
const DELETE = "mutation($id: ID!) { <delete field>(id: $id) }";

test("list", async ({ gql }) => {
  const data = await gql.data(LIST);
  expect(Array.isArray(data["<list field>"])).toBe(true);
});

test("create, read, delete", { tag: "@write" }, async ({ gql, uniqueName, cleanup }) => {
  const name = uniqueName("gql");
  const item = (await gql.data(CREATE, { name }))["<create field>"];
  cleanup.add(`delete ${item.id}`, () => gql.execute(DELETE, { id: item.id }));
  expect((await gql.data(GET, { id: item.id }))["<single field>"].name).toBe(name);
  await gql.data(DELETE, { id: item.id });
  expect((await gql.data(GET, { id: item.id }))["<single field>"]).toBeNull();
});

test("unknown field is rejected", async ({ gql }) => {
  const errors = await gql.errors("query { __ta_unknown_field__ }");
  expect(errors[0].message).toBeTruthy();
});
