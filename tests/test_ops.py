"""알파 운영 도구 회귀 시험: decide·learn·set·brief·report와 intake의 이전 산출물 감지."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ta import make_sample, run_git, ta  # noqa: E402

INVENTORY = """# 인벤토리

| ID | 영역 | 기능 | 대상(연산·라우트·화면) | 읽기/쓰기 | 위험도 | 비고 |
|---|---|---|---|---|---|---|
| INV-001 | items | 목록 | `GET /items` | 읽기 | 낮음 | |
| INV-002 | items | 삭제 | `DELETE /items/{id}` | 쓰기 | 높음 | |
| INV-003 | 화면 | 목록 화면 | `/` | 쓰기 | 중간 | |
"""

COVERAGE = """# 커버리지 작업목록

- 다음 항목: INV-002

## 항목

| 인벤토리 ID | 계층 | 테스트 파일 | 상태 | 이유·BUGS |
|---|---|---|---|---|
| INV-001 | api | `e2e/api/items/items.api.spec.ts` | 완료 | |
| INV-002 | api | | 미착수 | |
| INV-003 | e2e | `e2e/items.spec.ts` | 완료 | |

## Spec 엮기 계획 (구간 3)

| 페이지 | 페이지 파일 | 사용 API(인벤토리 ID) | 공통 조작 | Spec 파일 | 상태 |
|---|---|---|---|---|---|
| 목록 | src/pages/Items.tsx | INV-001, INV-002 | login | e2e/items.spec.ts | 확정 |
"""


class OpsTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.docks = self.tmp / "docks"
        self.intake_out = ta.intake(str(make_sample(self.tmp / "src")), "s", ta.DEFAULT_BRANCH, self.docks)
        self.dock = self.docks / "s"
        self.state = self.dock / "tests-temp/.ta"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def cli(self, *args: str) -> dict:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = ta.main(["--docks", str(self.docks), *args])
        self.assertEqual(code, 0, buf.getvalue())
        return json.loads(buf.getvalue())

    def test_new_templates_and_check(self) -> None:
        for rel in ("PLANB.md", "LEARNINGS.md", "decisions/README.md"):
            self.assertTrue((self.state / rel).is_file(), rel)
        self.assertIn("Spec 엮기 계획", (self.state / "COVERAGE.md").read_text(encoding="utf-8"))
        self.assertEqual(self.intake_out["previous_artifacts"], [])
        self.assertTrue(ta.check("s", self.docks)["ok"])

    def test_check_reads_non_ascii_paths(self) -> None:
        """Git이 비ASCII 경로를 escape해 출력해도 tests-temp/ 안팎을 바르게 판정한다."""
        (self.dock / "tests-temp/e2e").mkdir(parents=True)
        (self.dock / "tests-temp/e2e/목록.spec.ts").write_text("x\n", encoding="utf-8")
        self.assertTrue(ta.check("s", self.docks)["ok"], ta.check("s", self.docks))
        (self.dock / "제품.txt").write_text("x\n", encoding="utf-8")
        errors = ta.check("s", self.docks)["errors"]
        self.assertTrue(any("제품.txt" in e for e in errors), errors)

    def test_intake_reports_previous_artifacts(self) -> None:
        src = make_sample(self.tmp / "src2", {"tests/.ta/manifest.json": "{}\n", "tests/a.spec.ts": "x\n"})
        out = ta.intake(str(src), "t", ta.DEFAULT_BRANCH, self.docks)
        self.assertEqual(out["previous_artifacts"], ["tests"])
        self.assertIn("이전 test-architect 산출물", out["next"])

    def test_decide_learn_set(self) -> None:
        d1 = self.cli("decide", "s", "--title", "시드 방식", "--decision", "API로 시드", "--reason", "DB 직접 접근 불가", "--segment", "2")
        self.assertEqual((d1["id"], d1["status"]), ("D-001", "제안"))
        d2 = self.cli("decide", "s", "--title", "실행 등급", "--decision", "B", "--status", "확정", "--by", "사람")
        self.assertEqual(d2["id"], "D-002")
        self.cli("decide", "s", "--update", "D-001", "--status", "확정", "--by", "사람")
        text = next((self.state / "decisions").glob("D-001-*.md")).read_text(encoding="utf-8")
        self.assertIn("- 상태: 확정", text)
        self.assertIn("상태 → 확정", text)
        with self.assertRaises(ta.ops_mod.OpsError):
            ta.ops_mod.decide(self.state, update="D-099", status="확정")
        self.cli("learn", "s", "포트 변수 없으면 API가 다른 포트로 뜸", "--segment", "1")
        learned = (self.state / "LEARNINGS.md").read_text(encoding="utf-8")
        self.assertIn("구간1 · 포트 변수 없으면", learned)
        self.assertNotIn("\n-\n", learned)
        out = self.cli("set", "s", "execution_grade=B", "data_env=local")
        self.assertEqual(out["intake_review"]["execution_grade"], "B")
        for bad in ("execution_grade=D", "unknown=1", "noequals"):
            with self.subTest(bad=bad), self.assertRaises(ta.ops_mod.OpsError):
                ta.ops_mod.set_fields(self.state, [bad])
        self.assertTrue(ta.check("s", self.docks)["ok"])

    def test_brief_follows_segment_commits_and_lists_stops(self) -> None:
        (self.state / "INVENTORY.md").write_text(INVENTORY, encoding="utf-8")
        (self.state / "COVERAGE.md").write_text(COVERAGE, encoding="utf-8")
        self.cli("decide", "s", "--title", "엮기 범위", "--decision", "목록 페이지 먼저")
        out = self.cli("brief", "s")
        self.assertIn("구간1 입고", out["next"])
        run_git(self.dock, "add", "tests-temp")
        run_git(self.dock, "commit", "-q", "-m", "test-architect: 구간1 입고")
        out = self.cli("brief", "s")
        self.assertIn("구간2 설계", out["next"])
        text = (self.state / "BRIEF.md").read_text(encoding="utf-8")
        self.assertIn("열린 제안 D-001", text)
        self.assertIn("위험도 높음 미완료 INV-002", text)
        self.assertIn("다음 항목(COVERAGE): INV-002", text)

    def test_report_writes_html_and_readme_tests(self) -> None:
        (self.state / "INVENTORY.md").write_text(INVENTORY, encoding="utf-8")
        (self.state / "COVERAGE.md").write_text(COVERAGE, encoding="utf-8")
        planb = (self.state / "PLANB.md").read_text(encoding="utf-8").replace(
            "|---|---|---|---|---|---|\n", "|---|---|---|---|---|---|\n| 2026-12-05 | 서버 기동 불가 | 스키마 가짜 응답 | 서버 커버리지 | D-001 | 제안 |\n", 1)
        (self.state / "PLANB.md").write_text(planb, encoding="utf-8")
        work = self.dock / "tests-temp"
        (work / "e2e/api/items").mkdir(parents=True)
        (work / "e2e/api/items/items.api.spec.ts").write_text('test("list", async () => {}); // INV-001\n', encoding="utf-8")
        (work / "e2e/items.spec.ts").write_text('test("page @INV-003", async () => {});\n', encoding="utf-8")
        out = self.cli("report", "s")
        self.assertEqual(out["review_needed"], 2)  # 위험도 높음 미완료 1 + 플랜 B 제안 1
        page = (work / "report.html").read_text(encoding="utf-8")
        for text in ("검토 필요", "INV-002", "Spec 엮기 계획", "src/pages/Items.tsx", "e2e/items.spec.ts"):
            self.assertIn(text, page)
        self.assertIn("서버 커버리지", (work / "report-planb.html").read_text(encoding="utf-8"))
        readme = (work / "README.md").read_text(encoding="utf-8")
        self.assertIn("| INV-001 | 목록 | `GET /items` | api | 완료 | `e2e/api/items/items.api.spec.ts` |", readme)
        self.assertIn("<!-- ta:tests:end -->", readme)
        self.cli("report", "s")  # 다시 만들어도 표가 한 번만 있어야 한다
        self.assertEqual((work / "README.md").read_text(encoding="utf-8").count("| INV-001 |"), 1)
        self.assertTrue(ta.check("s", self.docks)["ok"])


if __name__ == "__main__":
    unittest.main()
