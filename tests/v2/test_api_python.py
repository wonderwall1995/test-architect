"""v2(유지만) Python api-blackbox 어댑터 시험. 기본 회귀 시험(`discover -s tests`)에서는 돌지 않는다.

실행: python -m unittest discover -s tests/v2  (실제 pytest 실행은 TA_ADAPTER_PYTHON이 있을 때만)
v1의 `ta.py adapt`는 v2 어댑터를 지원하지 않으므로 여기서는 파일을 직접 깐다(옛 adapt와 같은 결과).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TESTS))
from test_ta import make_sample, ta  # noqa: E402
from fixtures.api_tests_for_sample import FILES as SAMPLE_TESTS  # noqa: E402

FIXTURES = TESTS / "fixtures"
ADAPTER = ta.ADAPTERS / "v2" / "api-python"
ADAPTER_FILES = ADAPTER / "files"


def install(dock: Path) -> Path:
    api = dock / "tests-temp/api"
    shutil.copytree(ADAPTER_FILES, api, ignore=ta.COPY_IGNORE)
    rules = dock / "tests-temp/.ta/rules/api.md"
    if not rules.exists():
        shutil.copyfile(ADAPTER / "rules-api.md", rules)
    return api


class ApiPythonStaticTest(unittest.TestCase):
    def test_not_offered_by_v1_adapt(self) -> None:
        self.assertNotIn("api-python", " ".join(ta.available_adapters()))

    def test_template_has_no_sample_defaults(self) -> None:
        text = "\n".join(p.read_text(encoding="utf-8") for p in ADAPTER_FILES.rglob("*") if p.is_file())
        for bad in ("localhost", "127.0.0.1", "http://", "https://", "password", "Bearer ey"):
            self.assertNotIn(bad, text, bad)

    def test_requirements_ascii_pinned_with_hashes(self) -> None:
        raw = (ADAPTER_FILES / "requirements.txt").read_bytes()
        raw.decode("ascii")
        reqs = [ln for ln in raw.decode().splitlines() if ln and not ln.startswith(("#", " "))]
        self.assertTrue(reqs)
        for line in reqs:
            self.assertRegex(line, r"^[A-Za-z0-9._-]+==\S+", line)
        self.assertIn("--hash=sha256:", raw.decode())

    def test_examples_are_not_collected(self) -> None:
        for p in (ADAPTER_FILES / "examples").iterdir():
            self.assertFalse(p.name.startswith("test_"), p.name)


@unittest.skipUnless(os.environ.get("TA_ADAPTER_PYTHON"),
                     "TA_ADAPTER_PYTHON 미지정: 생성 테스트 실제 실행 미검증(pytest·httpx 설치 인터프리터 필요)")
class ApiPythonRunTest(unittest.TestCase):
    def setUp(self) -> None:
        self.python = os.environ["TA_ADAPTER_PYTHON"]
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.docks = self.tmp / "docks"
        ta.intake(str(make_sample(self.tmp / "src")), "s", ta.DEFAULT_BRANCH, self.docks)
        self.dock = self.docks / "s"
        api = install(self.dock)
        for rel, text in SAMPLE_TESTS.items():
            f = api / rel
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

    def pytest(self, env_extra: dict[str, str]) -> subprocess.CompletedProcess:
        env = {k: v for k, v in os.environ.items() if not k.startswith("TA_API") and k != "TA_GRAPHQL_PATH"}
        env.update(env_extra)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run([self.python, "-m", "pytest", "tests-temp/api", "-q", "-p", "no:cacheprovider"],
                              cwd=self.dock, env=env, capture_output=True, text=True, timeout=120)

    def test_generated_tests_pass_against_server(self) -> None:
        result = self.pytest({"TA_API_BASE_URL": self.start_server(), "TA_GRAPHQL_PATH": "/graphql"})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("5 passed", result.stdout)

    def test_generated_tests_catch_delete_bug(self) -> None:
        result = self.pytest({"TA_API_BASE_URL": self.start_server("--bug", "delete-noop"), "TA_GRAPHQL_PATH": "/graphql"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("2 failed", result.stdout, result.stdout)

    def test_missing_config_errors_not_skips(self) -> None:
        result = self.pytest({})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("TA_API_BASE_URL", result.stdout)
        self.assertNotIn("skipped", result.stdout)


if __name__ == "__main__":
    unittest.main()
