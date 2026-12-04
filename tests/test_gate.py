"""gate/python 어댑터(P7 구조 관문) 회귀 시험: 정상 독은 통과하고, 일부러 깨뜨린 연결·위치는 잡는다."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ta import make_sample, run_git, ta  # noqa: E402

INVENTORY = """# 테스트 대상 인벤토리 (P3)

| ID | 영역 | 기능 | 대상(연산·라우트·화면) | 읽기/쓰기 | 위험도 | 비고 |
|---|---|---|---|---|---|---|
| INV-001 | items | 목록 | `GET /items` | 읽기 | 낮음 | |
| INV-002 | items | 생성 | `POST /items` | 쓰기 | 중간 | |
| INV-003 | items | 삭제 | `DELETE /items/{id}` | 쓰기 | 높음 | |
| INV-004 | 화면 | 목록 화면 | `/` | 쓰기 | 중간 | |
"""

COVERAGE = """# 커버리지 작업목록 (P4~P6)

- 다음 항목: 없음

## 항목

| 인벤토리 ID | 계층 | 테스트 파일 | 상태 | 이유·BUGS |
|---|---|---|---|---|
| INV-001 | api | `e2e/api/items/items.api.spec.ts` | 완료 | |
| INV-002 | api | `e2e/api/items/items.api.spec.ts` | 완료 | |
| INV-003 | api | | 차단 | BUGS-001 삭제가 반영 안 됨 |
| INV-004 | e2e | `e2e/items.spec.ts` | 완료 | |

## 실행 시간 기록

| 일시 | 계층 | 범위 | 테스트 수 | 시간 | 명령 |
|---|---|---|---|---|---|
"""

API_TEST = '''test("list items", async () => {}); // INV-001
test("create item", async () => {}); // INV-002
'''

E2E_TEST = 'test("lists items @INV-004", async () => {});\n'

CONFIG = {
    "id_pattern": r"INV-\d{3,}",
    "layers": {"api": {"paths": ["e2e/api/**/*.api.spec.ts"]}, "e2e": {"paths": ["e2e/*.spec.ts"]}},
    "ignore": [],
}


class GateTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.docks = self.tmp / "docks"
        ta.intake(str(make_sample(self.tmp / "src")), "s", ta.DEFAULT_BRANCH, self.docks)
        self.out = ta.adapt("s", "gate", self.docks)
        self.work = self.docks / "s" / "tests-temp"
        self.write(".ta/INVENTORY.md", INVENTORY)
        self.write(".ta/COVERAGE.md", COVERAGE)
        self.write("e2e/api/items/items.api.spec.ts", API_TEST)
        self.write("e2e/items.spec.ts", E2E_TEST)
        self.write("e2e/examples/create-item.example.ts", "// no id here\n")
        self.write("gate/gate.json", json.dumps(CONFIG))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, rel: str, text: str) -> None:
        p = self.work / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def replace(self, rel: str, old: str, new: str) -> None:
        p = self.work / rel
        text = p.read_text(encoding="utf-8")
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1), encoding="utf-8")

    def gate(self) -> tuple[int, dict]:
        proc = subprocess.run([sys.executable, str(self.work / "gate/check_structure.py"), "--json"],
                              cwd=self.docks / "s", capture_output=True, text=True, encoding="utf-8")
        return proc.returncode, json.loads(proc.stdout)

    def assert_caught(self, fragment: str) -> None:
        code, out = self.gate()
        self.assertEqual(code, 1, out)
        self.assertTrue(any(fragment in e for e in out["errors"]), out["errors"])

    def test_adapt_installs_gate(self) -> None:
        self.assertEqual(self.out["path"], "tests-temp/gate")
        self.assertEqual(self.out["next"], "playbooks/4-build.md")
        self.assertTrue(ta.check("s", self.docks)["ok"])

    def test_consistent_dock_passes(self) -> None:
        code, out = self.gate()
        self.assertEqual(code, 0, out)
        self.assertEqual(out["summary"], {"inventory": 4, "coverage_rows": 4, "done": 3, "test_files": 2})

    def test_empty_template_config_is_error_not_pass(self) -> None:
        self.write("gate/gate.json", (ta.ADAPTERS / "gate/files/gate.json").read_text(encoding="utf-8"))
        code, out = self.gate()
        self.assertEqual(code, 2)
        self.assertIn("layers", out["config_error"])

    def test_inventory_id_missing_from_coverage(self) -> None:
        self.replace(".ta/INVENTORY.md", "| INV-004 |", "| INV-005 | x | x | `x` | 읽기 | 낮음 | |\n| INV-004 |")
        self.assert_caught("COVERAGE에 없는 인벤토리 ID: INV-005")

    def test_duplicate_coverage_row(self) -> None:
        self.replace(".ta/COVERAGE.md", "| INV-004 | e2e", "| INV-001 | api | | 미착수 | |\n| INV-004 | e2e")
        self.assert_caught("COVERAGE INV-001: 여러 행")

    def test_done_test_without_id_mark(self) -> None:
        self.replace("e2e/api/items/items.api.spec.ts", "// INV-002", "")
        self.assert_caught("e2e/api/items/items.api.spec.ts 안에 INV-002 표시가 없음")

    def test_done_row_with_missing_file(self) -> None:
        (self.work / "e2e/items.spec.ts").unlink()
        self.assert_caught("테스트 파일 없음 e2e/items.spec.ts")

    def test_blocked_without_reason(self) -> None:
        self.replace(".ta/COVERAGE.md", "BUGS-001 삭제가 반영 안 됨", "")
        self.assert_caught("차단인데 이유")

    def test_test_outside_layer_location(self) -> None:
        self.write("misc/stray.spec.ts", "// INV-001\n")
        self.assert_caught("위치 규칙 밖의 테스트 파일: misc/stray.spec.ts")

    def test_orphan_test_and_unknown_id(self) -> None:
        self.write("e2e/api/items/more.api.spec.ts", "test(\"y\", async () => {});\n")
        self.assert_caught("인벤토리 ID가 없는 테스트 파일: e2e/api/items/more.api.spec.ts")
        self.write("e2e/api/items/more.api.spec.ts", "// INV-099\n")
        self.assert_caught("인벤토리에 없는 ID INV-099")

    def test_spec_importing_another_test_is_caught(self) -> None:
        self.write("e2e/api/items/items.ts", "export const seed = 1;\n")
        self.write("e2e/items.spec.ts", 'import { seed } from "./api/items/items";\n' + E2E_TEST)
        code, out = self.gate()
        self.assertEqual(code, 0, out)  # 단언 없는 도우미 import는 허용
        self.write("e2e/items.spec.ts", 'import "./api/items/items.api.spec";\n' + E2E_TEST)
        self.assert_caught("e2e/items.spec.ts: 테스트 파일을 import함(e2e/api/items/items.api.spec.ts)")

    def test_unknown_layer_and_status(self) -> None:
        self.replace(".ta/COVERAGE.md", "| INV-002 | api | `e2e/api/items/items.api.spec.ts` | 완료 |",
                     "| INV-002 | unit | `e2e/api/items/items.api.spec.ts` | 끝 |")
        code, out = self.gate()
        self.assertEqual(code, 1)
        joined = "\n".join(out["errors"])
        self.assertIn("상태 값 '끝'", joined)
        self.assertIn("계층 'unit'", joined)

    def test_runs_after_promotion(self) -> None:
        dock = self.docks / "s"
        run_git(dock, "add", "tests-temp")
        run_git(dock, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "tests")
        ta.promote("s", self.docks, None, None, False)
        promoted = self.docks / "s" / "tests"
        proc = subprocess.run([sys.executable, str(promoted / "gate/check_structure.py")], cwd=self.docks / "s",
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("통과", proc.stdout)


if __name__ == "__main__":
    unittest.main()
