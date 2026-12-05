"""페이지 분석(ta.py pages) 회귀 시험: 합성 React Router 앱과 Next.js 앱."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ta import make_sample, ta  # noqa: E402

REACT_APP = {
    "web/package.json": '{"name": "web", "dependencies": {"react": "18", "react-router-dom": "6", "axios": "1"}}\n',
    "web/tsconfig.json": '{ // comment\n "compilerOptions": { "baseUrl": ".", "paths": { "@/*": ["src/*"] }, },\n}\n',
    "web/src/main.tsx": '''import { lazy } from "react";
import { createBrowserRouter, Route, Routes } from "react-router-dom";
import ItemsPage from "./pages/ItemsPage";
import { ItemDetail } from "@/pages/ItemDetail";
const Settings = lazy(() => import("./pages/Settings"));
export function App() {
  return (<Routes>
    <Route path="/items" element={<ItemsPage />} />
    <Route path="/settings" element={<Settings />} />
    <Route path="/ghost" element={<Missing />} />
  </Routes>);
}
export const router = createBrowserRouter([{ path: "/items/:id", element: <ItemDetail /> }]);
''',
    "web/src/pages/ItemsPage.tsx": '''import { list, remove } from "../api/items";
import Header from "../components/Header";
export default function ItemsPage() { return <Header />; }
''',
    "web/src/api/items.ts": '''import axios from "axios";
export const list = () => axios.get("/api/items");
export const remove = (id: string) => axios.delete(`/api/items/${id}`);
''',
    "web/src/pages/ItemDetail.tsx": '''import { gql } from "@apollo/client";
import Header from "@/components/Header";
import { useCreateItemMutation } from "../generated";
const GET = gql`query GetItem($id: ID!) { item(id: $id) { id name } }`;
export function ItemDetail() { return <Header />; }
''',
    "web/src/pages/Settings.tsx": '''export default function Settings() {
  const save = () => fetch("/api/settings", { method: "POST", body: "{}" });
  return null;
}
''',
    "web/src/components/Header.tsx": "export default function Header() { return null; }\n",
    "web/src/pages/ItemsPage.test.tsx": 'import "./ItemsPage"; fetch("/api/should-not-count");\n',
}

NEXT_APP = {
    "site/package.json": '{"name": "site", "dependencies": {"next": "14", "react": "18"}}\n',
    "site/pages/index.tsx": 'export default function Home() { fetch("/api/items"); return null; }\n',
    "site/pages/users/[id].tsx": 'export default function User() { return null; }\n',
    "site/pages/_app.tsx": "export default function App() { return null; }\n",
    "site/pages/api/items.ts": "export default function handler() {}\n",
    "site/app/(shop)/cart/page.tsx": "export default function Cart() { return null; }\n",
}

INVENTORY = """# 인벤토리

| ID | 영역 | 기능 | 대상(연산·라우트·화면) | 읽기/쓰기 | 위험도 | 비고 |
|---|---|---|---|---|---|---|
| INV-001 | items | 목록 | `GET /items` | 읽기 | 낮음 | |
| INV-002 | items | 삭제 | `DELETE /items/{id}` | 쓰기 | 높음 | |
| INV-003 | items | 단건 | `query item` | 읽기 | 낮음 | |
| INV-004 | items | 생성 | `mutation createItem` | 쓰기 | 중간 | |
"""


class PagesTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.docks = self.tmp / "docks"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_pages(self, files: dict[str, str]) -> tuple[dict, dict, str]:
        ta.intake(str(make_sample(self.tmp / "src", files)), "s", ta.DEFAULT_BRANCH, self.docks)
        state = self.docks / "s/tests-temp/.ta"
        (state / "INVENTORY.md").write_text(INVENTORY, encoding="utf-8")
        out = ta.pages("s", self.docks)
        result = json.loads((state / "pages.json").read_text(encoding="utf-8"))
        return out, result, (state / "PAGES.draft.md").read_text(encoding="utf-8")

    def test_react_router_pages_apis_and_inventory(self) -> None:
        out, result, draft = self.run_pages(REACT_APP)
        by_route = {p["route"]: p for p in result["pages"]}
        self.assertEqual(sorted(by_route), ["/items", "/items/:id", "/settings"])
        items = by_route["/items"]
        self.assertEqual(items["file"], "web/src/pages/ItemsPage.tsx")
        self.assertIn("web/src/api/items.ts", items["bundle"])
        self.assertEqual({a["key"]: a["ids"] for a in items["apis"]},
                         {"GET /api/items": ["INV-001"], "DELETE /api/items/{}": ["INV-002"]})
        detail = {a["key"]: a["ids"] for a in by_route["/items/:id"]["apis"]}
        self.assertEqual(detail["query item"], ["INV-003"])
        self.assertEqual(detail["mutation CreateItem"], ["INV-004"])  # codegen 훅 이름 → 스키마 필드
        self.assertEqual({a["key"]: a["ids"] for a in by_route["/settings"]["apis"]}, {"POST /api/settings": []})
        self.assertIn("web/src/components/Header.tsx", items["shared_files"])
        self.assertEqual([u["route"] for u in result["unresolved_routes"]], ["/ghost"])
        self.assertNotIn("should-not-count", json.dumps(result))
        self.assertEqual(out["matched"], 4)
        self.assertIn("엮기 초안", draft)
        self.assertIn("`e2e/items.spec.ts`", draft)
        self.assertIn("`POST /api/settings`", draft)  # 인벤토리에 없는 호출
        self.assertTrue(ta.check("s", self.docks)["ok"])

    def test_monorepo_root_does_not_duplicate_pages(self) -> None:
        files = dict(REACT_APP)
        files["package.json"] = '{"name": "mono", "private": true, "workspaces": ["web"]}\n'
        _, result, draft = self.run_pages(files)
        self.assertEqual(sorted(p["route"] for p in result["pages"]), ["/items", "/items/:id", "/settings"])
        detail = next(p for p in result["pages"] if p["route"] == "/items/:id")
        self.assertIn("web/src/components/Header.tsx", detail["shared_files"])
        self.assertIn("공통 경유 API", draft)

    def test_v5_children_routes(self) -> None:
        files = dict(REACT_APP)
        files["web/src/main.tsx"] = files["web/src/main.tsx"].replace(
            '<Route path="/items" element={<ItemsPage />} />',
            '<PrivateRoute isLoggedIn={ok} exact path={"/items"}>\n      <ItemsPage />\n    </PrivateRoute>')
        _, result, _ = self.run_pages(files)
        self.assertIn("/items", [p["route"] for p in result["pages"]])

    def test_next_file_routes(self) -> None:
        _, result, _ = self.run_pages(NEXT_APP)
        routes = sorted(p["route"] for p in result["pages"])
        self.assertEqual(routes, ["/", "/cart", "/users/:id"])
        home = next(p for p in result["pages"] if p["route"] == "/")
        self.assertEqual(home["apis"][0]["ids"], ["INV-001"])


if __name__ == "__main__":
    unittest.main()
