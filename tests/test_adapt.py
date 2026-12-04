"""ta.py adapt 회귀 시험(v1: web-ts, gate). 실제 Playwright 실행은 TA_ADAPTER_TS_MODULES가 있을 때만 한다.

v2(Python api-blackbox) 어댑터 시험은 tests/v2/에 있다(기본 회귀 시험에서 돌지 않음).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ta import make_sample, ta  # noqa: E402
from fixtures.api_tests_for_sample_ts import FILES as SAMPLE_TESTS_TS  # noqa: E402
from fixtures.e2e_tests_for_sample_ts import FILES as SAMPLE_E2E_TS  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"
WEB_FILES = ta.ADAPTERS / "web-ts" / "files"


class AdaptTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.docks = self.tmp / "docks"
        ta.intake(str(make_sample(self.tmp / "src")), "s", ta.DEFAULT_BRANCH, self.docks)
        self.dock = self.docks / "s"
        self.work = self.dock / "tests-temp"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_available_lists_only_v1(self) -> None:
        self.assertEqual(ta.available_adapters(), ["gate", "web-ts"])
        self.assertTrue((ta.ADAPTERS / "v2" / "api-python" / "files").is_dir())  # 유지만(미지원)

    def test_web_ts_makes_tests_temp_the_package(self) -> None:
        out = ta.adapt("s", "web-ts", self.docks)
        self.assertEqual(out["path"], "tests-temp")
        for rel in ("package.json", "package-lock.json", "playwright.config.ts", "tsconfig.json",
                    "e2e/common/fixtures.ts", "e2e/common/ta.ts", "e2e/api/examples/rest-crd.example.ts",
                    "e2e/examples/create-item.example.ts", "README.md", ".ta/manifest.json"):
            self.assertTrue((self.work / rel).is_file(), rel)
        for rule in ("api.md", "e2e.md"):
            self.assertTrue((self.work / ".ta/rules" / rule).is_file(), rule)
        manifest = json.loads((self.work / ".ta/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["adapters"][0]["adapter"], "web-ts")
        self.assertTrue(ta.check("s", self.docks)["ok"])

    def test_refuses_existing_files_and_keeps_them(self) -> None:
        (self.work / "package.json").write_text('{"name": "mine"}\n', encoding="utf-8")
        with self.assertRaisesRegex(ta.TaError, "package.json"):
            ta.adapt("s", "web-ts", self.docks)
        self.assertEqual((self.work / "package.json").read_text(encoding="utf-8"), '{"name": "mine"}\n')
        self.assertFalse((self.work / "e2e").exists())

    def test_existing_rules_are_kept(self) -> None:
        (self.work / ".ta/rules/api.md").write_text("mine\n", encoding="utf-8")
        out = ta.adapt("s", "web-ts", self.docks)
        self.assertIn("건너뜀", " ".join(out["rules"]))
        self.assertEqual((self.work / ".ta/rules/api.md").read_text(encoding="utf-8"), "mine\n")

    def test_gate_installs_under_gate(self) -> None:
        out = ta.adapt("s", "gate", self.docks)
        self.assertEqual(out["path"], "tests-temp/gate")
        self.assertTrue((self.work / "gate/check_structure.py").is_file())

    def test_rejects_unsupported_and_missing_dock(self) -> None:
        for args in (("s", "api-blackbox"), ("s", "v2/api-python"), ("s", "inventory"), ("nope", "web-ts"),
                     ("../x", "web-ts")):
            with self.subTest(args=args), self.assertRaises(ta.TaError):
                ta.adapt(*args, self.docks)

    def test_does_not_copy_node_modules(self) -> None:
        stray = WEB_FILES / "node_modules"
        stray.mkdir()
        try:
            ta.adapt("s", "web-ts", self.docks)
        finally:
            shutil.rmtree(stray)
        self.assertFalse((self.work / "node_modules").exists())

    def test_template_has_no_sample_defaults(self) -> None:
        text = "\n".join(p.read_text(encoding="utf-8") for p in WEB_FILES.rglob("*")
                         if p.is_file() and p.name != "package-lock.json")
        for banned in ("localhost", "127.0.0.1", ":8000", ":3000", "Bearer ey", "password"):
            self.assertNotIn(banned, text)

    def test_dependencies_pinned_and_locked(self) -> None:
        pkg = json.loads((WEB_FILES / "package.json").read_text(encoding="utf-8"))
        lock = json.loads((WEB_FILES / "package-lock.json").read_text(encoding="utf-8"))
        self.assertEqual(pkg["name"], "ta-playwright-tests")
        version = pkg["devDependencies"]["@playwright/test"]
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        self.assertEqual(lock["packages"]["node_modules/@playwright/test"]["version"], version)
        for name, meta in lock["packages"].items():
            if name:
                self.assertTrue(meta.get("integrity"), name)

    def test_examples_are_not_collected(self) -> None:
        for p in WEB_FILES.rglob("examples/*"):
            self.assertFalse(p.name.endswith(".spec.ts"), p.name)


@unittest.skipUnless(os.environ.get("TA_ADAPTER_TS_MODULES"),
                     "TA_ADAPTER_TS_MODULES 미지정: TS 생성 테스트 실제 실행 미검증(@playwright/test 설치된 node_modules 경로 필요)")
class AdapterRunWebTsTest(unittest.TestCase):
    """합성 서버에 대해 web-ts 패키지 + 생성 테스트(API·페이지 Spec)를 실제로 실행한다.

    독마다 npm ci를 하지 않도록 미리 설치한 node_modules를 NODE_PATH로 준다. E2E는 설치된 Playwright Chromium을 쓴다.
    """

    def setUp(self) -> None:
        self.modules = Path(os.environ["TA_ADAPTER_TS_MODULES"]).resolve()
        self.cli = self.modules / "@playwright" / "test" / "cli.js"
        if not self.cli.is_file():
            self.fail(f"@playwright/test 없음: {self.cli}")
        self.node = shutil.which("node")
        if not self.node:
            self.fail("node 실행 파일 없음")
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.docks = self.tmp / "docks"
        ta.intake(str(make_sample(self.tmp / "src")), "s", ta.DEFAULT_BRANCH, self.docks)
        self.dock = self.docks / "s"
        ta.adapt("s", "web-ts", self.docks)
        self.pkg = self.dock / "tests-temp"
        for base, files in (("e2e/api", SAMPLE_TESTS_TS), ("e2e", SAMPLE_E2E_TS)):
            for rel, text in files.items():
                f = self.pkg / base / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(text, encoding="utf-8")
        self.servers: list[subprocess.Popen] = []

    def tearDown(self) -> None:
        for s in self.servers:
            s.kill()
            s.wait()
            s.stdout.close()
        self._tmp.cleanup()

    def start_server(self, *args: str) -> str:
        proc = subprocess.Popen([sys.executable, str(FIXTURES / "sample_api.py"), *args],
                                stdout=subprocess.PIPE, text=True)
        self.servers.append(proc)
        return f"http://127.0.0.1:{proc.stdout.readline().strip()}"

    def playwright(self, env_extra: dict[str, str], project: str = "") -> subprocess.CompletedProcess:
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("TA_API", "TA_WEB")) and k != "TA_GRAPHQL_PATH"}
        env.update(env_extra)
        env["NODE_PATH"] = str(self.modules)
        env["CI"] = "1"
        proj = [f"--project={project}"] if project else []
        result = subprocess.run([self.node, str(self.cli), "test", *proj, "--reporter=line"],
                                cwd=self.pkg, env=env, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=180)
        shutil.rmtree(self.pkg / "test-results", ignore_errors=True)
        return result

    @staticmethod
    def env_for(url: str) -> dict[str, str]:
        return {"TA_API_BASE_URL": url, "TA_WEB_BASE_URL": url, "TA_GRAPHQL_PATH": "/graphql"}

    def test_api_project_passes(self) -> None:
        result = self.playwright(self.env_for(self.start_server()), "api")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("5 passed", result.stdout)

    def test_page_specs_pass_in_browser(self) -> None:
        result = self.playwright(self.env_for(self.start_server()), "e2e")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("3 passed", result.stdout)

    def test_all_projects_together_and_check(self) -> None:
        result = self.playwright(self.env_for(self.start_server()))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("8 passed", result.stdout)
        self.assertTrue(ta.check("s", self.docks)["ok"], ta.check("s", self.docks))

    def test_delete_bug_is_caught_by_api_and_page(self) -> None:
        result = self.playwright(self.env_for(self.start_server("--bug", "delete-noop")))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("3 failed", result.stdout, result.stdout)
        self.assertIn("deletes a seeded item", result.stdout)

    def test_converted_graphql_path_is_config_error(self) -> None:
        url = self.start_server()
        result = self.playwright({"TA_API_BASE_URL": url, "TA_GRAPHQL_PATH": "C:/Program Files/Git/graphql"}, "api")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MSYS_NO_PATHCONV", result.stdout)

    def test_missing_config_errors_not_skips(self) -> None:
        result = self.playwright({}, "api")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("TA_API_BASE_URL", result.stdout)
        self.assertNotIn("skipped", result.stdout)
        result = self.playwright({"TA_API_BASE_URL": self.start_server()}, "e2e")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("TA_WEB_BASE_URL", result.stdout)
        self.assertNotIn("skipped", result.stdout)


if __name__ == "__main__":
    unittest.main()
