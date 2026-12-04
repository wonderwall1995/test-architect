"""runtime/scripts/routes.py(코드 라우트 추출)와 inventory 결합 회귀 시험."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scan import write_files  # noqa: E402
from test_ta import ta  # noqa: E402

inv = ta.inventory_mod
routes = inv.routes_mod

EXPRESS = {
    "package.json": '{"dependencies": {"express": "^4"}}',
    "src/app.ts": """
import express from "express";
import users from "./routes/users";
import { adminRouter as admin } from "./routes/admin";
const items = require("./routes/items");
const app = express();
const api = express.Router();
// api.get("/commented-out", h);
/* app.post("/also-commented", h); */
api.use("/users", requireAuth, users);
api.use("/admin", admin);
api.use("/items", items);
api.use("/legacy", require("./routes/legacy").default);
api.get("/", (req, res) => res.send("ok"));
app.use("/api/v1", api);
const url = axios.get("/not-a-route");
""",
    "src/routes/users.ts": """
import { Router } from "express";
const router = Router();
router.get("/", ensureAuthenticated, list);
router.get(
  "/:id",
  validate,
  async (req, res) => res.json({})
);
router.route("/:id/profile").get(show).put(isAuthenticated, update).delete(remove);
router.post(`/${prefix}/dynamic`, h);
export default router;
""",
    "src/routes/admin.ts": """
import express from "express";
export const adminRouter = express.Router();
adminRouter.post("/refund", payRefund);
""",
    "src/routes/items.js": """
const express = require("express");
const r = express.Router();
r.delete("/:itemId", h);
module.exports = r;
""",
    "src/routes/legacy.ts": """
import express from "express";
const router = express.Router();
router.patch("/old", h);
export default router;
""",
    "src/routes/orphan.ts": """
import express from "express";
const router = express.Router();
router.get("/nowhere", h);
export default router;
""",
    "src/__tests__/users.test.ts": """
import express from "express";
import users from "../routes/users";
const app = express();
app.use("/users", users);
""",
}

FASTAPI = {
    "pyproject.toml": '[project]\nname="s"\nversion="0"\ndependencies=["fastapi"]\n',
    "app/main.py": """
from fastapi import FastAPI, Depends
from app.routers import items
from .routers.users import router as users_router
from . import health

app = FastAPI()
app.include_router(items.router, prefix="/api")
app.include_router(users_router, prefix="/api", dependencies=[Depends(get_current_user)])
app.include_router(health.router)

@app.get("/")
def root():
    return {}
""",
    "app/__init__.py": "",
    "app/routers/__init__.py": "",
    "app/routers/items.py": """
from fastapi import APIRouter, Depends
router = APIRouter(prefix="/items", tags=["items"])

@router.get("/")
async def list_items():
    return []

@router.get("/{item_id}")
async def get_item(item_id: int, user=Depends(get_current_user)):
    return {}

@router.api_route("/{item_id}", methods=["PUT", "PATCH"])
async def update(item_id: int):
    return {}
""",
    "app/routers/users.py": """
from fastapi import APIRouter
router = APIRouter()

@router.post("/users/login")
def login():
    return {}
""",
    "app/health.py": """
from fastapi import APIRouter
router = APIRouter()

@router.get("/healthz")
def healthz():
    return {}
""",
    "tests/test_main.py": "from fastapi import FastAPI\napp = FastAPI()\n@app.get('/test-only')\ndef t():\n    return 1\n",
}


class RouteExtractTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def items(self, files: dict[str, str]) -> dict[str, dict]:
        result = inv.extract(write_files(self.root, files))
        return {i["target"]: i for i in result["items"] if i["kind"] == "rest-route"}

    def test_express_graph(self) -> None:
        items = self.items(EXPRESS)
        expected = {
            "GET /api/v1", "GET /api/v1/users", "GET /api/v1/users/:id",
            "GET /api/v1/users/:id/profile", "PUT /api/v1/users/:id/profile", "DELETE /api/v1/users/:id/profile",
            "POST /api/v1/users/${prefix}/dynamic", "POST /api/v1/admin/refund", "DELETE /api/v1/items/:itemId",
            "PATCH /api/v1/legacy/old", "GET /nowhere",
        }
        self.assertEqual(set(items), expected)
        self.assertIn("인증 필요(추정)", items["GET /api/v1/users"]["notes"])
        self.assertIn("인증 필요(추정)", items["PUT /api/v1/users/:id/profile"]["notes"])
        self.assertIn("동적 경로", items["POST /api/v1/users/${prefix}/dynamic"]["notes"])
        self.assertIn("마운트 경로 미확인(접두어 없이 표시)", items["GET /nowhere"]["notes"])
        self.assertEqual(items["POST /api/v1/admin/refund"]["risk"], "높음")
        self.assertEqual(items["GET /api/v1/users/:id"]["area"], "users")  # 공통 접두어 /api/v1 제외
        self.assertTrue(any(n.startswith("근거 src/routes/users.ts:") for n in items["GET /api/v1/users/:id"]["notes"]))

    def test_fastapi_graph(self) -> None:
        items = self.items(FASTAPI)
        self.assertEqual(set(items), {
            "GET /", "GET /api/items", "GET /api/items/{item_id}", "PUT /api/items/{item_id}",
            "PATCH /api/items/{item_id}", "POST /api/users/login", "GET /healthz",
        })
        self.assertIn("인증 필요(추정)", items["GET /api/items/{item_id}"]["notes"])
        self.assertNotIn("인증 필요(추정)", items["GET /api/items"]["notes"])
        self.assertEqual(items["POST /api/users/login"]["risk"], "높음")
        self.assertTrue(all("마운트 경로 미확인(접두어 없이 표시)" not in i["notes"] for i in items.values()))

    def test_openapi_duplicates_become_notes(self) -> None:
        files = dict(FASTAPI)
        files["openapi.yaml"] = ("openapi: 3.0.0\ninfo: {title: t, version: '1'}\npaths:\n"
                                 "  /api/items/{id}:\n    get: {summary: Get}\n")
        result = inv.extract(write_files(self.root, files))
        targets = [i["target"] for i in result["items"]]
        self.assertIn("GET /api/items/{id}", targets)
        self.assertNotIn("GET /api/items/{item_id}", targets)
        rest = next(i for i in result["items"] if i["target"] == "GET /api/items/{id}")
        self.assertTrue(any(n.startswith("코드 라우트 확인 app/routers/items.py:") for n in rest["notes"]))

    def test_syntax_error_isolated(self) -> None:
        files = dict(FASTAPI)
        files["app/broken.py"] = "from fastapi import APIRouter\ndef (:\n"
        result = inv.extract(write_files(self.root, files))
        self.assertIn("app/broken.py", [s["path"] for s in result["sources"] if s["kind"] == "error"])
        self.assertEqual(len([i for i in result["items"] if i["kind"] == "rest-route"]), 7)

    def test_express_conditions_handlers_guards(self) -> None:
        """리허설(rwa) 형태: 환경 조건부 마운트, 핸들러 마운트, 라우터 가드, body 토큰 검증, 위험도."""
        files = {
            "package.json": '{"dependencies": {"express": "^4"}}',
            "src/app.ts": """
import express from "express";
import testData from "./test-data";
import runs from "./runs";
import snapshot from "./snapshot";
const app = express();
const api = express.Router();
app.use(passport.session());
if (process.env.NODE_ENV === "test" || process.env.NODE_ENV === "development") {
  api.use("/testData", testData);
}
if (hasModel("DemoRun")) api.use("/demoRuns", runs);
api.use("/graphql", createHandler({ schema }));
api.use("/demoSnapshot", snapshotHandler);
api.get("/checkAuth", (req, res) => res.send(req.user ? 200 : 401));
api.use("/snap", snapshot);
app.use("/api", api);
""",
            "src/test-data.ts": """
import { Router } from "express";
const r = Router();
r.post("/seed", seed);
export default r;
""",
            "src/runs.ts": """
import { Router } from "express";
const r = Router();
r.post("/:id/end", body("token").isString(), end);
export default r;
""",
            "src/snapshot.ts": """
import { Router } from "express";
const r = Router();
r.get("/public", pub);
r.use(ensureAuthenticated);
r.get("/users", listUsers);
export default r;
""",
        }
        items = self.items(files)
        cond = [n for n in items["POST /api/testData/seed"]["notes"] if n.startswith("조건부 마운트: ")]
        self.assertEqual(cond, ['조건부 마운트: process.env.NODE_ENV === "test" || process.env.NODE_ENV === "development"'])
        self.assertIn('조건부 마운트: hasModel("DemoRun")', items["POST /api/demoRuns/:id/end"]["notes"])
        self.assertFalse(any(n.startswith("조건부 마운트") for n in items["GET /api/checkAuth"]["notes"]))
        # body("token") 같은 문자열 안의 이름은 인증 근거가 아니다
        self.assertNotIn("인증 필요(추정)", items["POST /api/demoRuns/:id/end"]["notes"])
        # passport.session()은 앱 전체 인증으로 보지 않는다
        self.assertNotIn("인증 필요(추정)", items["GET /api/checkAuth"]["notes"])
        for target in ("ANY /api/graphql", "ANY /api/demoSnapshot"):
            self.assertEqual(items[target]["rw"], "불명")
            self.assertTrue(any(n.startswith("라우터가 아닌 핸들러 마운트") for n in items[target]["notes"]))
        # router.use(가드) 뒤의 라우트만 인증
        self.assertNotIn("인증 필요(추정)", items["GET /api/snap/public"]["notes"])
        self.assertIn("인증 필요(추정)", items["GET /api/snap/users"]["notes"])
        self.assertIn("인증 근거 이름: ensureAuthenticated(가드인지 확인)", items["GET /api/snap/users"]["notes"])
        # 위험도: 인증 상태 확인 읽기는 낮음, 사용자 목록 읽기는 높음
        self.assertEqual(items["GET /api/checkAuth"]["risk"], "낮음")
        self.assertEqual(items["GET /api/snap/users"]["risk"], "높음")

    def test_fastapi_conditional_include_and_router_dependencies(self) -> None:
        files = {
            "app/main.py": """
from fastapi import FastAPI, APIRouter, Depends
app = FastAPI()
debug = APIRouter(prefix="/debug")
secure = APIRouter(prefix="/secure", dependencies=[Depends(get_current_user)])
@debug.get("/state")
def state():
    return {}
@secure.get("/me")
def me():
    return {}
if settings.debug:
    app.include_router(debug)
app.include_router(secure)
""",
        }
        items = self.items(files)
        self.assertIn("조건부 마운트: settings.debug", items["GET /debug/state"]["notes"])
        self.assertIn("인증 필요(추정)", items["GET /secure/me"]["notes"])
        self.assertNotIn("인증 필요(추정)", items["GET /debug/state"]["notes"])

    def test_normalize_and_join(self) -> None:
        self.assertEqual(routes.normalize("get", "/a/:id/"), routes.normalize("GET", "/a/{x}"))
        self.assertEqual(routes.join("/api/", "/", "users/"), "/api/users")
        self.assertEqual(routes.join("", "/"), "/")

    def test_comment_stripping_keeps_strings_and_lines(self) -> None:
        src = 'a("//x"); // c\n/* b\n */ r.get("/y")'
        out = routes.strip_js_comments(src)
        self.assertIn('"//x"', out)
        self.assertEqual(out.count("\n"), src.count("\n"))
        self.assertNotIn("c", out.split("\n")[0].split(";")[1])


if __name__ == "__main__":
    unittest.main()
