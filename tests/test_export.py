"""scripts/export_runtime.py 회귀 시험. 임시 폴더에 합성 runtime을 만들어 쓴다."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("export_runtime", ROOT / "scripts" / "export_runtime.py")
ex = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ex)


class ExportTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name).resolve()
        self.src = self.tmp / "src-runtime"
        files = {
            "AGENTS.md": "# runtime\n",
            "scripts/ta.py": "print('ta')\n",
            "scripts/__pycache__/ta.cpython-312.pyc": "bin",
            "docks/.gitignore": "*\n!.gitignore\n",
            "docks/sample/src/app.py": "secret clone\n",
        }
        for rel, text in files.items():
            f = self.src / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")
        self.out = self.tmp / "out" / "ta-runtime"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def export(self, dest: Path | None = None, **kw) -> dict:
        kw.setdefault("init_git", False)
        kw.setdefault("allow_nested", False)
        return ex.export(dest or self.out, src=self.src, **kw)

    def test_copies_runtime_without_docks_content_and_cache(self) -> None:
        out = self.export()
        self.assertEqual(out["files"], 3)
        self.assertTrue((self.out / "AGENTS.md").is_file())
        self.assertTrue((self.out / "scripts/ta.py").is_file())
        self.assertTrue((self.out / "docks/.gitignore").is_file())
        self.assertFalse((self.out / "docks/sample").exists())
        self.assertFalse((self.out / "scripts/__pycache__").exists())
        self.assertFalse((self.out / ".git").exists())

    def test_manifest_records_hashes(self) -> None:
        self.export()
        manifest = json.loads((self.out / ex.MANIFEST).read_text(encoding="utf-8"))
        self.assertEqual(set(manifest["files"]), {"AGENTS.md", "scripts/ta.py", "docks/.gitignore"})
        self.assertEqual(manifest["files"]["AGENTS.md"], ex.sha256(self.out / "AGENTS.md"))
        self.assertIn("source_commit", manifest)

    def test_refuses_non_empty_destination_and_keeps_it(self) -> None:
        self.out.mkdir(parents=True)
        (self.out / "mine.txt").write_text("keep\n", encoding="utf-8")
        with self.assertRaises(ex.ExportError):
            self.export()
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["mine.txt"])

    def test_accepts_existing_empty_destination(self) -> None:
        self.out.mkdir(parents=True)
        self.export()
        self.assertTrue((self.out / "AGENTS.md").is_file())

    def test_refuses_inside_dev_repo(self) -> None:
        for dest in (ex.ROOT / "exported", ex.ROOT / "runtime" / "x", ex.ROOT.parent):
            with self.subTest(dest=dest), self.assertRaises(ex.ExportError):
                ex.check_destination(dest.resolve(), allow_nested=True)

    def test_refuses_under_agent_guides_unless_allowed(self) -> None:
        (self.tmp / "out").mkdir()
        (self.tmp / "out" / "CLAUDE.md").write_text("parent rules\n", encoding="utf-8")
        with self.assertRaises(ex.ExportError):
            self.export()
        self.assertFalse(self.out.exists())
        self.export(allow_nested=True)
        self.assertTrue((self.out / "AGENTS.md").is_file())

    def test_no_staging_left_after_failure(self) -> None:
        with mock.patch.object(ex.shutil, "copyfile", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.export()
        self.assertEqual(list((self.tmp / "out").iterdir()), [])

    def test_git_init_without_commit(self) -> None:
        out = self.export(init_git=True)
        self.assertTrue(out["git_initialized"])
        self.assertTrue((self.out / ".git").is_dir())

    def test_sandbox_account_refuses_git(self) -> None:
        with mock.patch.dict(ex.os.environ, {"USERNAME": "CodexSandboxOffline"}):
            with self.assertRaises(ex.ExportError):
                self.export(init_git=True)
            self.export(init_git=False)

    def test_cli_error_exit_code(self) -> None:
        self.out.mkdir(parents=True)
        (self.out / "x").write_text("x", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ex.main([str(self.out), "--no-git"]), 2)

    def test_real_runtime_file_list(self) -> None:
        rels = {p.as_posix() for p in ex.runtime_files(ex.RUNTIME)}
        self.assertIn("AGENTS.md", rels)
        self.assertIn(".claude/skills/ta/SKILL.md", rels)
        self.assertIn(".agents/skills/ta/SKILL.md", rels)
        self.assertIn("docks/.gitignore", rels)
        self.assertFalse(any(r.startswith("docks/") and r != "docks/.gitignore" for r in rels))
        self.assertFalse(any("__pycache__" in r for r in rels))


if __name__ == "__main__":
    unittest.main()
