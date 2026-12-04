"""runtime/scripts/scan.py와 ta.py scan 회귀 시험. SPEC §11 합성 표본(tests/samples.py)을 임시 폴더에 만든다."""
from __future__ import annotations

import builtins
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from samples import SAMPLES  # noqa: E402
from test_ta import make_sample, ta  # noqa: E402

scanner = ta.scanner


def write_files(root: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        f = root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    return root


class SampleScanTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def scan_sample(self, name: str) -> dict:
        return scanner.scan(write_files(self.tmp / name, SAMPLES[name]["files"]))

    def assert_axes(self, axes: dict, expect: dict, label: str) -> None:
        for axis_name, parts in expect.items():
            value = axes[axis_name]["value"]
            for part in parts:
                self.assertIn(part, value, f"{label} / {axis_name}: {value!r}")

    def test_every_sample_matches_expected_axes(self) -> None:
        for name, sample in SAMPLES.items():
            with self.subTest(sample=name):
                result = self.scan_sample(name)
                self.assertEqual(result["monorepo"], sample.get("monorepo", False))
                if "expect" in sample:
                    self.assertEqual(len(result["packages"]), 1)
                    self.assert_axes(result["packages"][0]["axes"], sample["expect"], name)
                for path, expect in sample.get("packages", {}).items():
                    pkg = next(p for p in result["packages"] if p["path"] == path)
                    self.assert_axes(pkg["axes"], expect, f"{name}:{path}")

    def test_every_axis_present_with_value(self) -> None:
        axes = ("저장소 형태", "소유 표면", "API 형식", "언어·런타임", "데이터 저장소", "인증", "UI",
                "외부 의존", "기존 테스트", "독 안 실행 가능성")
        for name in SAMPLES:
            with self.subTest(sample=name):
                for pkg in self.scan_sample(name)["packages"]:
                    self.assertEqual(tuple(pkg["axes"]), axes)
                    for a in axes:
                        self.assertTrue(pkg["axes"][a]["value"], a)

    def test_execution_axis_never_claims_success(self) -> None:
        for name in SAMPLES:
            for pkg in self.scan_sample(name)["packages"]:
                self.assertTrue(pkg["axes"]["독 안 실행 가능성"]["value"].startswith("불명"))

    def test_secret_files_listed_but_never_opened(self) -> None:
        real_open = builtins.open
        opened: list[str] = []

        def spy(file, *args, **kwargs):
            opened.append(Path(str(file)).name)
            return real_open(file, *args, **kwargs)

        root = write_files(self.tmp / "blocked", SAMPLES["blocked"]["files"])
        with mock.patch.object(builtins, "open", spy), mock.patch("io.open", spy):
            result = scanner.scan(root)
        self.assertEqual(sorted(result["secret_files_present"]), sorted(SAMPLES["blocked"]["secrets"]))
        self.assertFalse({".env", ".npmrc"} & set(opened), opened)
        self.assertNotIn("SENTINEL_DO_NOT_READ", json.dumps(result))

    def test_secret_name_patterns(self) -> None:
        for name in (".env", ".env.local", ".env.example", "prod.env", ".npmrc", "id_rsa", "server.key",
                     "google-services.json", "key.properties"):
            self.assertTrue(scanner.is_secret(name), name)
        for name in ("package.json", "env.ts", "pyproject.toml", "main.dart"):
            self.assertFalse(scanner.is_secret(name), name)

    def test_secret_named_code_is_separate(self) -> None:
        """리허설: session-secret.ts 같은 코드 파일은 값 파일과 구분한다(값 파일은 계속 열지 않음)."""
        for name in ("session-secret.ts", "test_secret_store.py", "credentials.js"):
            self.assertTrue(scanner.is_secret_named_code(name), name)
            self.assertFalse(scanner.is_secret(name), name)
        for name in ("client_secret.json", "secrets.yaml", "credentials", ".env.example", "server.key"):
            self.assertFalse(scanner.is_secret_named_code(name), name)
            self.assertTrue(scanner.is_secret(name), name)
        root = write_files(self.tmp / "sc", {"package.json": "{}", ".env": "SENTINEL_DO_NOT_READ=1\n",
                                             "src/session-secret.ts": "export const s = process.env.S;\n"})
        result = scanner.scan(root)
        self.assertEqual(result["secret_files_present"], [".env"])
        self.assertEqual(result["secret_named_code"], ["src/session-secret.ts"])

    def test_dev_only_server_and_monorepo_root(self) -> None:
        """리허설: express가 devDependencies에만 있는 SPA는 서버 API로 보지 않고, 워크스페이스 루트는 루트로 표시한다."""
        root = write_files(self.tmp / "mono", {
            "package.json": json.dumps({"name": "root", "devDependencies": {"@playwright/test": "^1"}}),
            "pnpm-workspace.yaml": "packages:\n  - apps/*\n",
            "apps/web/package.json": json.dumps({"dependencies": {"react": "^18"},
                                                 "devDependencies": {"express": "^4"}}),
            "apps/api/package.json": json.dumps({"dependencies": {"express": "^4"}}),
        })
        pkgs = {p["path"]: p["axes"] for p in scanner.scan(root)["packages"]}
        self.assertTrue(pkgs["apps/web"]["소유 표면"]["value"].startswith("클라이언트 전용"))
        self.assertTrue(any("devDependencies에만 있음" in e for e in pkgs["apps/web"]["API 형식"]["evidence"]))
        self.assertIn("서버 API 소유", pkgs["apps/api"]["소유 표면"]["value"])
        self.assertTrue(pkgs["."]["소유 표면"]["value"].startswith("모노레포 루트"))

    def test_flutter_semantics_count(self) -> None:
        result = self.scan_sample("flutter-app")
        mobile = result["packages"][0]["mobile"]
        for key, value in SAMPLES["flutter-app"]["mobile"].items():
            self.assertEqual(mobile[key], value)

    def test_ci_detected(self) -> None:
        self.assertEqual(self.scan_sample("rich-tests")["ci"], [".github/workflows/ci.yml"])

    def test_skips_dependency_and_work_dirs(self) -> None:
        root = write_files(self.tmp / "skip", {
            "package.json": pkg_json(),
            "node_modules/express/package.json": "{}",
            "node_modules/x/a.test.js": "",
            "tests-temp/api/b.test.js": "",
        })
        result = scanner.scan(root)
        self.assertFalse(result["monorepo"])
        self.assertIn("없음", result["packages"][0]["axes"]["기존 테스트"]["value"])

    def test_broken_manifest_reported(self) -> None:
        root = write_files(self.tmp / "broken", {"package.json": "{not json"})
        self.assertIn("errors", scanner.scan(root)["packages"][0])

    def test_empty_repo(self) -> None:
        root = write_files(self.tmp / "empty", {"README.md": "hi\n"})
        axes = scanner.scan(root)["packages"][0]["axes"]
        self.assertIn("불명", axes["언어·런타임"]["value"])
        self.assertEqual(axes["소유 표면"]["value"], "없음")

    def test_language_guess_without_manifest(self) -> None:
        root = write_files(self.tmp / "loose", {"a.py": "", "b.py": "", "c.ps1": ""})
        value = scanner.scan(root)["packages"][0]["axes"]["언어·런타임"]["value"]
        self.assertIn("추정(매니페스트 없음)", value)
        self.assertIn("Python 파일 2개", value)


def pkg_json() -> str:
    return json.dumps({"name": "x", "dependencies": {}})


class TaScanCommandTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.docks = self.tmp / "docks"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_scan_writes_report_inside_tests_temp_only(self) -> None:
        sample = make_sample(self.tmp / "src", SAMPLES["rest-db-ts"]["files"])
        ta.intake(str(sample), "rest", ta.DEFAULT_BRANCH, self.docks)
        out = ta.scan("rest", self.docks)
        report = self.docks / "rest/tests-temp/.ta/intake-scan.json"
        self.assertTrue(report.is_file())
        self.assertEqual(json.loads(report.read_text(encoding="utf-8"))["dock"], "rest")
        self.assertIn("서버 API 소유", out["packages"][0]["axes"]["소유 표면"]["value"])
        self.assertTrue(ta.check("rest", self.docks)["ok"])
        # 스캐너는 tests-temp를 스캔 대상에서 뺀다(템플릿 문서가 판정에 섞이지 않음)
        self.assertNotIn("tests-temp/.ta/INTAKE.md", json.dumps(out))

    def test_scan_requires_intake(self) -> None:
        with self.assertRaises(ta.TaError):
            ta.scan("missing", self.docks)
        with self.assertRaises(ta.TaError):
            ta.scan("../bad", self.docks)


if __name__ == "__main__":
    unittest.main()
