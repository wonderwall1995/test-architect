"""ta.py doctor 회귀 시험: 이전 런타임에서 입고한 독을 새 런타임으로 옮겨 이어가는 경우(재리허설)."""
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ta import make_sample, run_git, ta  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("export_runtime", ROOT / "scripts" / "export_runtime.py")
ex = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ex)


def make_old_dock(dock: Path) -> None:
    """REQ-0011 이전 런타임으로 입고한 독처럼 만든다."""
    run_git(dock, "config", "--unset", "core.hooksPath")
    (dock / ".git/info/attributes").unlink()
    mpath = dock / "tests-temp/.ta/manifest.json"
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    del manifest["runtime_origin"]
    mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    spec = dock / "tests-temp/.ta/SPEC.md"
    text = spec.read_text(encoding="utf-8")
    start = text.index(ta.LAYER_RULES_HEADING)
    end = text.index("## 계층과 환경")
    spec.write_text(text[:start] + text[end:], encoding="utf-8")


class DoctorTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.docks = self.tmp / "docks"
        ta.intake(str(make_sample(self.tmp / "src")), "s", ta.DEFAULT_BRANCH, self.docks)
        self.dock = self.docks / "s"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def items(self, out: dict) -> dict[str, dict]:
        return {i["item"]: i for i in out["items"]}

    def test_fresh_dock_is_clean(self) -> None:
        out = ta.doctor("s", self.docks)
        self.assertTrue(out["ok"], out)
        self.assertTrue(all(i["ok"] for i in out["items"]))
        manifest = json.loads((self.dock / "tests-temp/.ta/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["runtime_origin"], "dev")

    def test_old_dock_reported_then_fixed(self) -> None:
        make_old_dock(self.dock)
        llms = self.dock / "tests-temp/.ta"
        snapshot = {p: p.read_bytes() for p in (llms / "SPEC.md", llms / "manifest.json")}
        before = ta.doctor("s", self.docks)
        self.assertFalse(before["ok"])
        bad = {k for k, v in self.items(before).items() if not v["ok"]}
        self.assertEqual(bad, {"runtime_origin", "hooks_guard", "eol_attributes", "spec_layer_rules"})
        self.assertTrue(all(self.items(before)[k]["fixable"] for k in bad))
        # 점검만으로는 아무것도 바꾸지 않는다
        self.assertEqual({p: p.read_bytes() for p in snapshot}, snapshot)
        self.assertIsNone(ta.git_config(self.dock, "core.hooksPath"))
        self.assertFalse((self.dock / ".git/info/attributes").exists())

        fixed = ta.doctor("s", self.docks, apply=True)
        self.assertTrue(fixed["ok"], fixed)
        after = ta.doctor("s", self.docks)
        self.assertTrue(all(i["ok"] for i in after["items"]), after)
        spec = (self.dock / "tests-temp/.ta/SPEC.md").read_text(encoding="utf-8")
        self.assertLess(spec.index(ta.LAYER_RULES_HEADING), spec.index("## 계층과 환경"))
        self.assertEqual(spec.count(ta.LAYER_RULES_HEADING), 1)
        self.assertTrue(ta.check("s", self.docks)["ok"])

    def test_agent_written_layer_rules_are_not_overwritten(self) -> None:
        """리허설 rwa: 런타임에 규칙이 없어 에이전트가 '## 계층 판정 규칙 (§7)'을 지어 썼다."""
        make_old_dock(self.dock)
        spec = self.dock / "tests-temp/.ta/SPEC.md"
        text = spec.read_text(encoding="utf-8").replace(
            "## 계층과 환경", "## 계층 판정 규칙 (§7)\n\n1. HTTP로 볼 수 있으면 api.\n\n## 계층과 환경", 1)
        spec.write_text(text, encoding="utf-8")
        out = ta.doctor("s", self.docks, apply=True)
        rules = self.items(out)["spec_layer_rules"]
        self.assertFalse(rules["ok"])
        self.assertFalse(rules["fixable"])
        self.assertIn("결정 로그", rules["detail"])
        self.assertEqual(spec.read_text(encoding="utf-8"), text)
        self.assertFalse(out["ok"])

    def test_changed_hooks_path_is_not_auto_fixed(self) -> None:
        run_git(self.dock, "config", "core.hooksPath", ".husky")
        out = ta.doctor("s", self.docks, apply=True)
        hooks = self.items(out)["hooks_guard"]
        self.assertFalse(hooks["ok"])
        self.assertFalse(hooks["fixable"])
        self.assertEqual(run_git(self.dock, "config", "--get", "core.hooksPath").strip(), ".husky")
        self.assertFalse(out["ok"])

    def test_missing_adapter_path_reported(self) -> None:
        ta.adapt("s", "gate", self.docks)
        shutil.rmtree(self.dock / "tests-temp/gate")
        item = self.items(ta.doctor("s", self.docks, apply=True))["adapters"]
        self.assertFalse(item["ok"])
        self.assertIn("tests-temp/gate", item["detail"])

    def test_dock_moved_into_new_export(self) -> None:
        """재리허설 절차: 새 폴더로 export → 독 옮기기 → 내보낸 런타임의 doctor --apply → check."""
        make_old_dock(self.dock)
        run_git(self.dock, "add", "-A")
        run_git(self.dock, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "old work")
        runtime = self.tmp / "new-runtime"
        ex.export(runtime, init_git=False, allow_nested=True)
        shutil.move(str(self.dock), str(runtime / "docks" / "s"))
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}

        def run(*args: str) -> dict:
            proc = subprocess.run([sys.executable, str(runtime / "scripts" / "ta.py"), *args], cwd=runtime, env=env,
                                  capture_output=True, text=True, encoding="utf-8")
            self.assertIn(proc.returncode, (0, 1), proc.stderr)
            return json.loads(proc.stdout)

        report = run("doctor", "s")
        origin = {i["item"]: i for i in report["items"]}["runtime_origin"]
        self.assertFalse(origin["ok"])
        self.assertIn("export:", origin["detail"])
        self.assertTrue(run("doctor", "s", "--apply")["ok"])
        self.assertTrue(run("check", "s")["ok"])
        manifest = json.loads((runtime / "docks/s/tests-temp/.ta/manifest.json").read_text(encoding="utf-8"))
        self.assertTrue(manifest["runtime_origin"].startswith("export:"))


if __name__ == "__main__":
    unittest.main()
