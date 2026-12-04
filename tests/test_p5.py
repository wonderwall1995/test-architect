"""P5 관통 시험: export한 런타임의 CLI로 intake → scan → inventory → adapt(web-ts) → 생성 테스트 실행 → check → 독 커밋.

생성 테스트 실행에는 @playwright/test가 설치된 node_modules(TA_ADAPTER_TS_MODULES)가 필요하다. 없으면 실행 단계
이전까지만 확인하고 실행 단계는 skip으로 표시한다(통과로 세지 않음).
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fixtures.p5_sample import P5_TESTS_TS, files as sample_files  # noqa: E402
from test_ta import make_sample, run_git  # noqa: E402

ROOT = HERE.parent
SPEC = importlib.util.spec_from_file_location("export_runtime", ROOT / "scripts" / "export_runtime.py")
ex = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ex)


class P5ThroughTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls._tmp.name).resolve()
        cls.runtime = tmp / "rt"
        ex.export(cls.runtime, init_git=False, allow_nested=True)
        cls.source = make_sample(tmp / "items-src", sample_files())
        cls.source_head = run_git(cls.source, "rev-parse", "HEAD").strip()
        cls.dock = cls.runtime / "docks" / "items"

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    @classmethod
    def ta(cls, *args: str, ok: bool = True) -> dict:
        proc = subprocess.run([sys.executable, "scripts/ta.py", *args], cwd=cls.runtime,
                              capture_output=True, text=True, encoding="utf-8")
        if ok and proc.returncode != 0:
            raise AssertionError(f"ta.py {args} 실패: {proc.stdout}{proc.stderr}")
        return json.loads(proc.stdout or proc.stderr)

    def test_through(self) -> None:
        # P0
        self.ta("intake", str(self.source), "--name", "items")
        # P1 정적 점검
        axes = self.ta("scan", "items")["packages"][0]["axes"]
        self.assertIn("REST", axes["API 형식"]["value"])
        self.assertIn("GraphQL(SDL", axes["API 형식"]["value"])
        self.assertIn("서버 API 소유 후보", axes["소유 표면"]["value"])
        self.assertIn("Python", axes["언어·런타임"]["value"])
        # P3 인벤토리
        inv = self.ta("inventory", "items")
        self.assertEqual(inv["errors"], 0)
        draft = (self.dock / "tests-temp/.ta/INVENTORY.draft.md").read_text(encoding="utf-8")
        for target in ("POST /items", "DELETE /items/{id}", "mutation createItem", "query item"):
            self.assertIn(f"`{target}`", draft)
        self.assertEqual(inv["items"], 8)
        # P5 어댑터
        self.ta("adapt", "items", "web-ts")
        for rel, text in P5_TESTS_TS.items():
            f = self.dock / "tests-temp/e2e/api" / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")
        self.assertTrue(self.ta("check", "items")["ok"])

        modules = os.environ.get("TA_ADAPTER_TS_MODULES")
        if not modules:
            self.skipTest("TA_ADAPTER_TS_MODULES 미지정: 생성 테스트 실행·독 커밋 단계 미검증")
        cli = Path(modules).resolve() / "@playwright" / "test" / "cli.js"
        node = shutil.which("node")
        self.assertTrue(cli.is_file() and node, "@playwright/test 또는 node 없음")
        # 독 안에서 대상 기동(P1 실행 시도에 해당)
        server = subprocess.Popen([sys.executable, "server.py", "--port", "0"], cwd=self.dock,
                                  stdout=subprocess.PIPE, text=True)
        try:
            port = server.stdout.readline().strip()
            env = {k: v for k, v in os.environ.items()
                   if not k.startswith(("TA_API", "TA_WEB")) and k != "TA_GRAPHQL_PATH"}
            env.update({"TA_API_BASE_URL": f"http://127.0.0.1:{port}", "TA_GRAPHQL_PATH": "/graphql",
                        "NODE_PATH": str(Path(modules).resolve()), "CI": "1"})
            result = subprocess.run([node, str(cli), "test", "--project=api", "--reporter=line"],
                                    cwd=self.dock / "tests-temp", env=env, capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=180)
            shutil.rmtree(self.dock / "tests-temp/test-results", ignore_errors=True)
        finally:
            server.kill()
            server.wait()
            server.stdout.close()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("2 passed", result.stdout)
        self.assertTrue(self.ta("check", "items")["ok"])
        # 독 작업 브랜치에 tests-temp만 커밋(런타임 AGENTS.md 상태 절)
        run_git(self.dock, "add", "--", "tests-temp")
        run_git(self.dock, "commit", "-q", "-m", "test-architect: P5 thin slice")
        changed = run_git(self.dock, "diff", "--name-only", self.source_head, "HEAD").split()
        self.assertTrue(changed and all(p.startswith("tests-temp/") for p in changed), changed)
        self.assertFalse(any(part in p for p in changed for part in ("node_modules", "test-results")), changed)
        self.assertEqual(run_git(self.dock, "status", "--porcelain"), "")
        self.assertTrue(self.ta("check", "items")["ok"])
        # 원본은 그대로
        self.assertEqual(run_git(self.source, "rev-parse", "HEAD").strip(), self.source_head)
        self.assertNotIn("test-architect/work", run_git(self.source, "branch"))


if __name__ == "__main__":
    unittest.main()
