"""P5 관통용 실행 가능 표본: 표준 라이브러리 서버 + OpenAPI + GraphQL SDL (SPEC §11 'REST·GraphQL 서버').

서버 코드는 sample_api.py를 그대로 쓴다. 표본 저장소에는 실행 방법을 README로만 남긴다.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent

OPENAPI = """\
openapi: 3.0.3
info: {title: items, version: "1"}
paths:
  /items:
    get:
      tags: [items]
      summary: List items
      responses: {"200": {description: ok}}
    post:
      tags: [items]
      summary: Create item
      responses: {"201": {description: created}, "400": {description: invalid}}
  /items/{id}:
    get:
      tags: [items]
      summary: Get item
      responses: {"200": {description: ok}, "404": {description: missing}}
    delete:
      tags: [items]
      summary: Delete item
      responses: {"204": {description: deleted}, "404": {description: missing}}
"""

SDL = """\
type Item { id: ID! name: String! }
type Query {
  items: [Item!]!
  item(id: ID!): Item
}
type Mutation {
  createItem(name: String!): Item!
  deleteItem(id: ID!): Boolean!
}
"""


def files() -> dict[str, str]:
    return {
        "server.py": (HERE / "sample_api.py").read_text(encoding="utf-8"),
        "api/openapi.yaml": OPENAPI,
        "api/schema.graphql": SDL,
        "README.md": "# items\n\nRun: `python server.py --port 0` (prints the port).\n",
        ".gitignore": "__pycache__/\n",
    }


# P5에서 에이전트가 인벤토리 대상 하나씩(REST·GraphQL)을 골라 쓰는 테스트를 흉내 낸다.
P5_TESTS = {
    "items/test_items_crd.py": '''"""INVENTORY: POST /items, GET /items/{id}, DELETE /items/{id} (C-R-D)."""
import pytest


@pytest.mark.write
def test_create_read_delete(api, unique_name, cleanup):
    name = unique_name("item")
    created = api.post("/items", json={"name": name})
    assert created.status_code == 201, created.text
    item_id = created.json()["id"]
    cleanup.add(f"delete {item_id}", lambda: api.delete(f"/items/{item_id}"))
    assert api.get(f"/items/{item_id}").json()["name"] == name
    assert api.delete(f"/items/{item_id}").status_code == 204
    assert api.get(f"/items/{item_id}").status_code == 404
''',
    "graphql/test_create_item.py": '''"""INVENTORY: mutation createItem, query item, mutation deleteItem."""
import pytest


@pytest.mark.write
def test_create_item_roundtrip(gql, unique_name, cleanup):
    name = unique_name("gql")
    item = gql.data("mutation($name: String!) { createItem(name: $name) { id name } }", {"name": name})["createItem"]
    cleanup.add("noop", lambda: None)
    assert gql.data("query($id: ID!) { item(id: $id) { id name } }", {"id": item["id"]})["item"]["name"] == name
    assert gql.data("mutation($id: ID!) { deleteItem(id: $id) }", {"id": item["id"]})["deleteItem"] is True
''',
}

# v1(TypeScript) P5 관통용. 키: tests-temp/e2e/api/ 아래 경로.
P5_TESTS_TS = {
    "items/items-crd.api.spec.ts": '''// INVENTORY: POST /items, GET /items/{id}, DELETE /items/{id} (C-R-D)
import { test, expect, rel } from "../../common/fixtures";

test("create, read, delete", { tag: "@write" }, async ({ api, uniqueName, cleanup }) => {
  const name = uniqueName("item");
  const created = await api.post(rel("/items"), { data: { name } });
  expect(created.status(), await created.text()).toBe(201);
  const id = (await created.json()).id;
  cleanup.add(`delete ${id}`, () => api.delete(rel(`/items/${id}`)));
  expect((await (await api.get(rel(`/items/${id}`))).json()).name).toBe(name);
  expect((await api.delete(rel(`/items/${id}`))).status()).toBe(204);
  expect((await api.get(rel(`/items/${id}`))).status()).toBe(404);
});
''',
    "graphql/create-item.api.spec.ts": '''// INVENTORY: mutation createItem, query item, mutation deleteItem
import { test, expect } from "../../common/fixtures";

test("create item roundtrip", { tag: "@write" }, async ({ gql, uniqueName, cleanup }) => {
  const name = uniqueName("gql");
  const item = (await gql.data("mutation($name: String!) { createItem(name: $name) { id name } }", { name })).createItem;
  cleanup.add("noop", () => undefined);
  expect((await gql.data("query($id: ID!) { item(id: $id) { id name } }", { id: item.id })).item.name).toBe(name);
  expect((await gql.data("mutation($id: ID!) { deleteItem(id: $id) }", { id: item.id })).deleteItem).toBe(true);
});
''',
}
