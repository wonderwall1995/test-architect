"""ta.py promote(승격) 회귀 시험. SPEC §2.1: 이름 변경 / 합치기(충돌 시 중단) / 다른 이름."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ta import make_sample, run_git, ta  # noqa: E402


class PromoteTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.docks = self.tmp / "docks"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def dock(self, extra: dict[str, str] | None = None, refs: list[str] | None = None) -> Path:
        src = make_sample(self.tmp / "src", extra)
        ta.intake(str(src), "d", ta.DEFAULT_BRANCH, self.docks)
        dock = self.docks / "d"
        (dock / "tests-temp/api").mkdir()
        (dock / "tests-temp/api/test_x.py").write_text("def test_x():\n    assert 1 + 1 == 2\n", encoding="utf-8")
        if refs:
            mpath = dock / "tests-temp/.ta/manifest.json"
            data = json.loads(mpath.read_text(encoding="utf-8"))
            data["external_references"] = refs
            mpath.write_text(json.dumps(data), encoding="utf-8")
        run_git(dock, "add", "--", "tests-temp")
        run_git(dock, "commit", "-q", "-m", "work")
        return dock

    def test_rename_when_no_tests_dir(self) -> None:
        dock = self.dock(refs=["package.json scripts.test"])
        plan = ta.promote("d", self.docks, dry_run=True)
        self.assertEqual(plan["moves"], [{"from": "tests-temp", "to": "tests"}])
        self.assertTrue((dock / "tests-temp").is_dir())  # dry-run은 바꾸지 않음
        out = ta.promote("d", self.docks)
        self.assertFalse((dock / "tests-temp").exists())
        self.assertTrue((dock / "tests/api/test_x.py").is_file())
        manifest = json.loads((dock / "tests/.ta/manifest.json").read_text(encoding="utf-8"))
        self.assertTrue(manifest["promoted"])
        self.assertEqual(manifest["promoted_paths"], ["tests"])
        self.assertIn("package.json scripts.test", out["user_actions"][0])
        self.assertIn("R  tests-temp/api/test_x.py -> tests/api/test_x.py", run_git(dock, "status", "--porcelain"))
        self.assertTrue(ta.check("d", self.docks)["ok"], ta.check("d", self.docks))
        run_git(dock, "commit", "-q", "-m", "promote")
        self.assertTrue(ta.check("d", self.docks)["ok"])
        # 승격 후에도 제품 코드 변경은 잡힌다
        (dock / "src/app.py").write_text("changed\n", encoding="utf-8")
        errors = ta.check("d", self.docks)["errors"]
        self.assertTrue(any("src/app.py" in e for e in errors), errors)
        with self.assertRaises(ta.TaError):
            ta.promote("d", self.docks)  # 이미 승격됨

    def test_existing_tests_requires_choice(self) -> None:
        self.dock({"tests/test_old.py": "def test_old():\n    pass\n"})
        with self.assertRaisesRegex(ta.TaError, "--merge"):
            ta.promote("d", self.docks)

    def test_merge_and_original_tests_still_protected(self) -> None:
        dock = self.dock({"tests/test_old.py": "def test_old():\n    pass\n"})
        out = ta.promote("d", self.docks, mode="merge")
        self.assertEqual(sorted(out["promoted_paths"]), ["tests/.ta", "tests/README.md", "tests/api"])
        self.assertTrue((dock / "tests/test_old.py").is_file())
        self.assertTrue((dock / "tests/api/test_x.py").is_file())
        run_git(dock, "commit", "-q", "-m", "promote")
        self.assertTrue(ta.check("d", self.docks)["ok"], ta.check("d", self.docks))
        (dock / "tests/test_old.py").write_text("def test_old():\n    assert False\n", encoding="utf-8")
        errors = ta.check("d", self.docks)["errors"]
        self.assertTrue(any("tests/test_old.py" in e for e in errors), errors)

    def test_merge_collision_changes_nothing(self) -> None:
        dock = self.dock({"tests/api/test_existing.py": "x = 1\n"})
        before = run_git(dock, "status", "--porcelain")
        with self.assertRaisesRegex(ta.TaError, "api"):
            ta.promote("d", self.docks, mode="merge")
        self.assertEqual(run_git(dock, "status", "--porcelain"), before)
        self.assertTrue((dock / "tests-temp/api/test_x.py").is_file())

    def test_rename_to_other_name(self) -> None:
        dock = self.dock({"tests/test_old.py": "x = 1\n"})
        for bad in ("tests", "a/b", "../x", ".git", "tests-temp"):
            with self.subTest(bad=bad), self.assertRaises(ta.TaError):
                ta.promote("d", self.docks, mode="rename", new_name=bad)
        ta.promote("d", self.docks, mode="rename", new_name="tests-ta")
        self.assertTrue((dock / "tests-ta/api/test_x.py").is_file())
        run_git(dock, "commit", "-q", "-m", "promote")
        self.assertTrue(ta.check("d", self.docks)["ok"])

    def test_preconditions(self) -> None:
        dock = self.dock()
        (dock / "tests-temp/api/new.py").write_text("y = 1\n", encoding="utf-8")
        with self.assertRaisesRegex(ta.TaError, "깨끗"):
            ta.promote("d", self.docks)
        (dock / "tests-temp/api/new.py").unlink()
        run_git(dock, "switch", "-q", "-c", "other")
        with self.assertRaisesRegex(ta.TaError, "작업 브랜치"):
            ta.promote("d", self.docks)
        run_git(dock, "switch", "-q", ta.DEFAULT_BRANCH)
        (dock / "src/app.py").write_text("bad\n", encoding="utf-8")
        run_git(dock, "commit", "-q", "-am", "product edit")
        with self.assertRaisesRegex(ta.TaError, "check"):
            ta.promote("d", self.docks)

    def test_cli(self) -> None:
        import contextlib
        import io
        self.dock({"tests/test_old.py": "x = 1\n"})
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ta.main(["--docks", str(self.docks), "promote", "d"]), 2)
            self.assertEqual(ta.main(["--docks", str(self.docks), "promote", "d", "--merge", "--dry-run"]), 0)
        self.assertIn('"dry_run": true', buf.getvalue())


if __name__ == "__main__":
    unittest.main()
