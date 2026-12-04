"""runtime/scripts/ta.py 회귀 시험. 임시 폴더에 합성 저장소를 만들어 쓴다(git 필요)."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "runtime"
SPEC = importlib.util.spec_from_file_location("ta", RUNTIME / "scripts" / "ta.py")
ta = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ta)

GIT_ID = ["-c", "user.name=ta-test", "-c", "user.email=ta-test@example.invalid", "-c", "commit.gpgsign=false"]


def run_git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *GIT_ID, "-C", str(cwd), *args], check=True, capture_output=True, text=True
    ).stdout


def make_sample(path: Path, extra: dict[str, str] | None = None) -> Path:
    path.mkdir(parents=True)
    run_git(path, "init", "-q")
    files = {"src/app.py": "def add(a, b):\n    return a + b\n", ".gitignore": "build/\n"}
    files.update(extra or {})
    for rel, text in files.items():
        f = path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    run_git(path, "add", "-A")
    run_git(path, "commit", "-q", "-m", "init")
    return path


class TaTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.docks = self.tmp / "docks"
        self.sample = make_sample(self.tmp / "sample")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def intake(self, name: str = "sample", source: Path | None = None) -> dict:
        return ta.intake(str(source or self.sample), name, ta.DEFAULT_BRANCH, self.docks)

    def test_intake_creates_branch_skeleton_and_manifest(self) -> None:
        out = self.intake()
        dock = self.docks / "sample"
        self.assertEqual(run_git(dock, "branch", "--show-current").strip(), ta.DEFAULT_BRANCH)
        for item in ta.REQUIRED_LLMS:
            self.assertTrue((dock / "tests-temp" / ".ta" / item).exists(), item)
        manifest = json.loads((dock / "tests-temp/.ta/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["base_commit"], run_git(self.sample, "rev-parse", "HEAD").strip())
        self.assertEqual(out["base_commit"], manifest["base_commit"])
        self.assertTrue(ta.check("sample", self.docks)["ok"])

    def test_intake_disables_push_and_leaves_source_untouched(self) -> None:
        before = run_git(self.sample, "status", "--porcelain")
        out = self.intake()
        dock = self.docks / "sample"
        self.assertTrue(out["push_disabled"])
        self.assertEqual(run_git(dock, "remote", "get-url", "--push", "origin").strip(), ta.DISABLED_PUSH_URL)
        self.assertEqual(run_git(self.sample, "status", "--porcelain"), before)
        self.assertNotIn(ta.DEFAULT_BRANCH, run_git(self.sample, "branch"))

    def test_intake_disables_target_hooks(self) -> None:
        out = self.intake()
        dock = self.docks / "sample"
        self.assertEqual(out["hooks_disabled"], ta.HOOKS_GUARD)
        self.assertEqual(run_git(dock, "config", "--local", "--get", "core.hooksPath").strip(), ta.HOOKS_GUARD)
        self.assertIn("tests-temp/** text=auto eol=lf", (dock / ".git/info/attributes").read_text(encoding="utf-8"))
        self.assertFalse((dock / "tests-temp/.gitattributes").exists())
        result = ta.check("sample", self.docks)
        self.assertTrue(result["ok"], result)
        self.assertNotIn("warnings", result)

    def test_check_flags_git_config_and_hooks_changed_by_install(self) -> None:
        """리허설: husky가 core.hooksPath를 바꿨는데 check가 통과했다."""
        self.intake()
        dock = self.docks / "sample"
        run_git(dock, "config", "core.hooksPath", ".husky")
        run_git(dock, "config", "core.fsmonitor", "true")
        (dock / ".git/hooks/pre-commit").write_text("#!/bin/sh\n", encoding="utf-8")
        result = ta.check("sample", self.docks)
        self.assertFalse(result["ok"])
        joined = "\n".join(result["errors"])
        self.assertIn("core.hooksPath=.husky", joined)
        self.assertIn("core.fsmonitor", joined)
        self.assertIn("pre-commit", joined)

    def test_check_accepts_old_dock_without_guard_and_warns_on_restored_push(self) -> None:
        self.intake()
        dock = self.docks / "sample"
        run_git(dock, "config", "--unset", "core.hooksPath")  # 이 기능 전에 입고한 독
        run_git(dock, "remote", "set-url", "--push", "origin", str(self.sample))
        result = ta.check("sample", self.docks)
        self.assertTrue(result["ok"], result)
        self.assertTrue(any("push" in w for w in result["warnings"]))

    def test_check_flags_product_code_changes(self) -> None:
        self.intake()
        dock = self.docks / "sample"
        (dock / "src/app.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
        (dock / "src/new.py").write_text("x = 1\n", encoding="utf-8")
        result = ta.check("sample", self.docks)
        self.assertFalse(result["ok"])
        joined = "\n".join(result["errors"])
        self.assertIn("src/app.py", joined)
        self.assertIn("src/new.py", joined)

    def test_check_flags_committed_product_change(self) -> None:
        self.intake()
        dock = self.docks / "sample"
        (dock / "src/app.py").write_text("changed\n", encoding="utf-8")
        run_git(dock, "commit", "-q", "-am", "edit product")
        self.assertIn("src/app.py", "\n".join(ta.check("sample", self.docks)["errors"]))

    def test_check_allows_tests_temp_and_ignored_files(self) -> None:
        self.intake()
        dock = self.docks / "sample"
        (dock / "tests-temp/unit").mkdir()
        (dock / "tests-temp/unit/test_add.py").write_text("def test_add():\n    assert True\n", encoding="utf-8")
        (dock / "build").mkdir()
        (dock / "build/out.bin").write_text("x", encoding="utf-8")
        self.assertEqual(ta.check("sample", self.docks), {"dock": "sample", "ok": True, "errors": []})

    def test_check_reports_missing_documents_and_bad_manifest(self) -> None:
        self.intake()
        llms = self.docks / "sample/tests-temp/.ta"
        (llms / "BUGS.md").unlink()
        (llms / "manifest.json").write_text("{not json", encoding="utf-8")
        errors = "\n".join(ta.check("sample", self.docks)["errors"])
        self.assertIn("BUGS.md", errors)
        self.assertIn("manifest.json", errors)

    def test_intake_refuses_existing_dock(self) -> None:
        self.intake()
        with self.assertRaises(ta.TaError):
            self.intake()

    def test_intake_refuses_target_with_tests_temp(self) -> None:
        other = make_sample(self.tmp / "other", {"tests-temp/keep.txt": "mine\n"})
        with self.assertRaises(ta.TaError):
            self.intake("other", other)
        self.assertEqual((self.docks / "other/tests-temp/keep.txt").read_text(encoding="utf-8"), "mine\n")

    def test_invalid_names_rejected(self) -> None:
        for name in ("../x", "A", "a/b", "", ".hidden", "a" * 65):
            with self.subTest(name=name), self.assertRaises(ta.TaError):
                ta.validate_name(name)

    def test_redact_source_drops_credentials(self) -> None:
        self.assertEqual(ta.redact_source("https://user:tok@host.example/r.git"), "https://host.example/r.git")
        self.assertEqual(ta.redact_source("git@host.example:o/r.git"), "git@host.example:o/r.git")

    def test_status_lists_docks(self) -> None:
        self.intake()
        rows = ta.status(self.docks)
        self.assertEqual([r["dock"] for r in rows], ["sample"])
        self.assertTrue(rows[0]["ok"])

    def cli(self, *args: str) -> int:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return ta.main(["--docks", str(self.docks), *args])

    def test_cli_check_exit_code(self) -> None:
        self.intake()
        self.assertEqual(self.cli("check", "sample"), 0)
        (self.docks / "sample/src/app.py").write_text("x\n", encoding="utf-8")
        self.assertEqual(self.cli("check", "sample"), 1)
        self.assertEqual(self.cli("check", "missing"), 1)
        self.assertEqual(self.cli("check", "../bad"), 2)


class RuntimeLayoutTest(unittest.TestCase):
    def test_required_runtime_files_exist(self) -> None:
        required = [
            "AGENTS.md",
            "CLAUDE.md",
            ".claude/skills/ta/SKILL.md",
            ".agents/skills/ta/SKILL.md",
            "adapters/README.md",
            "docks/.gitignore",
        ] + [f"playbooks/{p}" for p in (
            "1-intake.md", "2-design.md", "3-targets.md", "4-build.md", "verify.md",
        )]
        for rel in required:
            self.assertTrue((RUNTIME / rel).is_file(), rel)

    def test_templates_cover_required_documents(self) -> None:
        for item in ta.REQUIRED_LLMS:
            if item == "manifest.json":
                continue  # intake가 생성한다
            self.assertTrue((ta.LLMS_TEMPLATE / item).exists(), item)

    def test_runtime_docs_do_not_point_outside_runtime(self) -> None:
        """리허설: playbook이 런타임에 없는 'SPEC §7'을 가리켜 에이전트가 규칙을 지어냈다."""
        for p in list((RUNTIME / "playbooks").glob("*.md")) + [RUNTIME / "AGENTS.md"]:
            self.assertNotRegex(p.read_text(encoding="utf-8"), r"SPEC §\d", p.name)

    def test_spec_template_layer_rules_match_dev_spec(self) -> None:
        dev = (RUNTIME.parent / "docs/spec/SPEC.md").read_text(encoding="utf-8")
        dev_rows = [l for l in dev.split("## 7. 계층 판정 규칙", 1)[1].split("## 8.", 1)[0].splitlines()
                    if l.startswith("|")]
        tpl = (ta.LLMS_TEMPLATE / "SPEC.md").read_text(encoding="utf-8")
        tpl_rows = [l for l in tpl.split("## 계층 판정 규칙", 1)[1].split("\n## ", 1)[0].splitlines()
                    if l.startswith("|")]
        self.assertGreater(len(dev_rows), 5)
        self.assertEqual(tpl_rows, dev_rows)


if __name__ == "__main__":
    unittest.main()
