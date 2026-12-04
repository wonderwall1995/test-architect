"""runtime/scripts/inventory.py와 ta.py inventory 회귀 시험."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scan import write_files  # noqa: E402
from test_ta import make_sample, ta  # noqa: E402

inv = ta.inventory_mod

OPENAPI_YAML = """\
openapi: 3.0.3
info: {title: sample, version: "1"}
security:
  - bearer: []
x-common: &listResponse
  "200":
    description: >
      folded
      text
paths:
  /items:
    get:
      tags: [items]
      summary: List items
      operationId: listItems
      security: []
      responses: *listResponse
    post:
      tags: [items]
      summary: Create item
      responses: {"201": {description: created}}
  /items/{id}:
    get:
      tags: [items]
      summary: |
        Get one item
      responses: *listResponse
    delete:
      tags: [items]
      deprecated: true
      responses: {"204": {description: gone}}
  /payments/refund:
    post:
      summary: Refund
      responses: {"200": {description: ok}}
  /health:
    $ref: "#/components/pathItems/health"
"""

SWAGGER_JSON = json.dumps({
    "swagger": "2.0",
    "info": {"title": "legacy", "version": "1"},
    "paths": {"/legacy/report": {"get": {"summary": "Report", "operationId": "getReport"}}},
})

SDL_MAIN = '''
"""
Root schema. type Fake { should: not count }
"""
schema { query: RootQuery mutation: RootMutation }

# comment with type Query { nope: Int }
type RootQuery {
  "single item"
  item(id: ID!, filter: ItemFilter = {name: "x"}): Item
  items(first: Int = 10): [Item!]! @deprecated(reason: "use search")
}

type RootMutation {
  createItem(input: CreateItemInput!): Item!
  sendInvite(email: String!): Boolean
}

directive @auth(type: String) on FIELD_DEFINITION
interface Node { id: ID! }
type Item implements Node & Named @key(fields: "id") { id: ID! name: String }
input CreateItemInput { name: String! type: String }
enum Role { ADMIN USER }
union SearchResult = Item | Other
scalar DateTime @specifiedBy(url: "x")
'''

SDL_EXT = '''
extend type RootQuery {
  search(term: String!): [SearchResult!]!
  item(id: ID!): Item
}
'''

INTROSPECTION = json.dumps({"data": {"__schema": {
    "queryType": {"name": "Query"}, "mutationType": None, "subscriptionType": {"name": "Subscription"},
    "types": [
        {"name": "Query", "fields": [{"name": "me", "args": [], "isDeprecated": False,
                                      "type": {"kind": "NON_NULL", "ofType": {"kind": "OBJECT", "name": "User"}}}]},
        {"name": "Subscription", "fields": [{"name": "onItem", "args": [], "type": {"kind": "OBJECT", "name": "Item"}}]},
        {"name": "User", "fields": [{"name": "id", "args": []}]},
    ],
}}})

CLIENT_DOCS = '''
query GetItems($first: Int) {
  list: items(first: $first) { id ...ItemParts }
  viewer { id }
  ... on Query { hidden }
}
mutation Login($pw: String!) @client { login(password: $pw) { token } }
fragment ItemParts on Item { name }
{ ping }
'''


class ExtractTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def extract(self, files: dict[str, str]) -> dict:
        return inv.extract(write_files(self.root, files))

    def by_target(self, result: dict) -> dict:
        return {i["target"]: i for i in result["items"]}

    def test_openapi_yaml_with_anchors_and_block_scalars(self) -> None:
        r = self.extract({"api/openapi.yaml": OPENAPI_YAML})
        items = self.by_target(r)
        self.assertEqual(set(items), {"GET /items", "POST /items", "GET /items/{id}", "DELETE /items/{id}",
                                      "POST /payments/refund"})
        self.assertEqual(items["GET /items"]["rw"], "읽기")
        self.assertEqual(items["GET /items"]["risk"], "낮음")  # security: [] 로 인증 해제
        self.assertEqual(items["GET /items/{id}"]["risk"], "중간")  # 전역 인증
        self.assertIn("인증 필요", items["GET /items/{id}"]["notes"])
        self.assertEqual(items["POST /items"]["risk"], "높음")
        self.assertIn("deprecated", items["DELETE /items/{id}"]["notes"])
        self.assertEqual(items["POST /payments/refund"]["area"], "payments")
        self.assertEqual(items["GET /items/{id}"]["feature"], "Get one item")
        self.assertEqual(r["sources"][0]["kind"], "openapi 3.0.3")

    def test_swagger2_json(self) -> None:
        r = self.extract({"swagger.json": SWAGGER_JSON})
        item = self.by_target(r)["GET /legacy/report"]
        self.assertIn("operationId=getReport", item["notes"])

    def test_sdl_roots_extensions_and_noise(self) -> None:
        r = self.extract({"schema/main.graphql": SDL_MAIN, "schema/ext.graphql": SDL_EXT})
        items = self.by_target(r)
        self.assertEqual(set(items), {"query item", "query items", "query search",
                                      "mutation createItem", "mutation sendInvite"})
        self.assertIn("deprecated", items["query items"]["notes"])
        self.assertEqual(items["mutation createItem"]["rw"], "쓰기")
        self.assertEqual(items["mutation sendInvite"]["risk"], "높음")
        self.assertEqual(items["query search"]["risk"], "낮음")
        self.assertFalse([s for s in r["sources"] if s["kind"] == "error"], r["sources"])

    def test_introspection(self) -> None:
        r = self.extract({"schema.json": INTROSPECTION})
        items = self.by_target(r)
        self.assertEqual(set(items), {"query me", "subscription onItem"})
        self.assertIn("반환 User!", items["query me"]["notes"])
        self.assertEqual(items["subscription onItem"]["rw"], "구독")

    def test_client_operations(self) -> None:
        r = self.extract({"src/ops.graphql": CLIENT_DOCS})
        items = self.by_target(r)
        self.assertEqual(set(items), {"query GetItems", "mutation Login", "query (anonymous)"})
        self.assertIn("최상위 필드: items, viewer", items["query GetItems"]["notes"])
        self.assertEqual(items["mutation Login"]["risk"], "높음")
        self.assertIn("ping", items["query (anonymous)"]["notes"][0])

    def test_remote_schema_blocked_without_url(self) -> None:
        r = self.extract({"codegen.yml": "schema: https://api.example.invalid/graphql?token=abc\n"})
        self.assertEqual(len(r["blocked"]), 1)
        self.assertNotIn("example.invalid", json.dumps(r))
        self.assertNotIn("token=abc", json.dumps(r))

    def test_broken_file_isolated(self) -> None:
        r = self.extract({
            "bad/openapi.yaml": "openapi: 3.0.0\npaths:\n  /x: [unclosed\n",
            "bad/broken.graphql": "type Query { a( }",
            "good/openapi.yaml": OPENAPI_YAML,
        })
        errors = [s for s in r["sources"] if s["kind"] == "error"]
        self.assertEqual(sorted(e["path"] for e in errors), ["bad/broken.graphql", "bad/openapi.yaml"])
        self.assertEqual(len(r["items"]), 5)

    def test_ignores_unrelated_and_secret_files(self) -> None:
        r = self.extract({
            "package-lock.json": json.dumps({"name": "x", "lockfileVersion": 3}),
            "config.yaml": "name: not-openapi\n",
            "node_modules/pkg/openapi.yaml": OPENAPI_YAML,
            "tests-temp/.ta/openapi.yaml": OPENAPI_YAML,
            ".env.openapi.yaml": OPENAPI_YAML,
        })
        self.assertEqual(r["items"], [])
        self.assertEqual(r["sources"], [])

    def test_ids_are_sequential_and_deterministic(self) -> None:
        files = {"openapi.yaml": OPENAPI_YAML, "schema.graphql": SDL_MAIN}
        first = self.extract(files)
        second = inv.extract(self.root)
        self.assertEqual([i["id"] for i in first["items"]], [f"INV-{n:03d}" for n in range(1, len(first["items"]) + 1)])
        self.assertEqual([(i["id"], i["target"]) for i in first["items"]],
                         [(i["id"], i["target"]) for i in second["items"]])

    def test_draft_markdown_table(self) -> None:
        r = self.extract({"openapi.yaml": OPENAPI_YAML})
        md = inv.draft_markdown(r, "d", "2026-01-01T00:00:00+00:00")
        self.assertIn("python scripts/ta.py inventory d", md)
        self.assertEqual(md.count("| INV-"), 5)
        empty = inv.draft_markdown({"sources": [], "blocked": [], "items": []}, "d", "t")
        self.assertIn("추출된 대상 없음", empty)

    def test_vendored_files_match_recorded_hashes(self) -> None:
        import hashlib
        import re
        readme = (inv._VENDOR / "README.md").read_text(encoding="utf-8")
        recorded = dict((p, h) for h, p in re.findall(r"^([0-9a-f]{64}) (yaml/\S+)$", readme, re.M))
        actual = {f"yaml/{p.name}": hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in (inv._VENDOR / "yaml").iterdir() if p.is_file()}
        self.assertEqual(recorded, actual)

    def test_vendored_yaml_is_used_and_safe(self) -> None:
        self.assertTrue(Path(inv.yaml.__file__).resolve().is_relative_to(inv._VENDOR.resolve()))
        with self.assertRaises(inv.yaml.YAMLError):
            inv._yaml_load("!!python/object/apply:os.system ['echo x']")


class TaInventoryCommandTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.docks = self.tmp / "docks"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_writes_draft_and_keeps_inventory_md(self) -> None:
        sample = make_sample(self.tmp / "src", {"openapi.yaml": OPENAPI_YAML})
        ta.intake(str(sample), "s", ta.DEFAULT_BRANCH, self.docks)
        llms = self.docks / "s/tests-temp/.ta"
        (llms / "INVENTORY.md").write_text("human edits\n", encoding="utf-8")
        out = ta.inventory("s", self.docks)
        self.assertEqual(out["items"], 5)
        self.assertEqual((llms / "INVENTORY.md").read_text(encoding="utf-8"), "human edits\n")
        self.assertIn("INV-005", (llms / "INVENTORY.draft.md").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((llms / "inventory-scan.json").read_text(encoding="utf-8"))["dock"], "s")
        self.assertTrue(ta.check("s", self.docks)["ok"])

    def test_requires_intake(self) -> None:
        with self.assertRaises(ta.TaError):
            ta.inventory("missing", self.docks)


if __name__ == "__main__":
    unittest.main()
