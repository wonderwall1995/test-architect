/**
 * REST write check example: create -> read back through the same API -> delete -> confirm deletion (SPEC §8).
 *
 * Not collected (the name does not end in .spec.ts). In P5, copy it for one inventory target to
 * e2e/api/<area>/<target>.api.spec.ts and match paths, fields and status codes to the real contract.
 * Replace "<...>" with values confirmed from the target API. Do not fill them in by guessing.
 * Write paths through rel("/...") so they stay under a base URL that has a path prefix.
 */
import { test, expect, rel } from "../../common/fixtures";

const RESOURCE = "<collection path, e.g. the INVENTORY target>";

test("create, read, delete", { tag: "@write" }, async ({ api, uniqueName, cleanup }) => {
  const name = uniqueName("rest");
  const created = await api.post(rel(RESOURCE), { data: { name } });
  expect(created.status(), await created.text()).toBe(201);
  const id = (await created.json()).id;
  cleanup.add(`delete ${id}`, () => api.delete(rel(`${RESOURCE}/${id}`)));

  const fetched = await api.get(rel(`${RESOURCE}/${id}`));
  expect(fetched.status()).toBe(200);
  expect((await fetched.json()).name).toBe(name);

  const deleted = await api.delete(rel(`${RESOURCE}/${id}`));
  expect([200, 204]).toContain(deleted.status());
  expect((await api.get(rel(`${RESOURCE}/${id}`))).status()).toBe(404);
});

test("list returns meaningful data", async ({ api }) => {
  const resp = await api.get(rel(RESOURCE));
  expect(resp.status()).toBe(200);
  // Replace with an assertion on the contract's shape. Do not assert only "not empty".
  expect(Array.isArray(await resp.json())).toBe(true);
});
