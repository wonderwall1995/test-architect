"""scripts/export_public.py 회귀 시험: 하네스 연결 파일 제외와 금지어 점검."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("export_public", ROOT / "scripts" / "export_public.py")
ep = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ep)


class ExportPublicTest(unittest.TestCase):
    def test_harness_link_files_are_excluded(self) -> None:
        paths = [".harness/bridge.py", ".claude/settings.json", ".codex/hooks.json", ".agents/skills/req/SKILL.md",
                 "AGENTS.md", "CLAUDE.md", "README.md", "runtime/AGENTS.md", "runtime/CLAUDE.md",
                 "runtime/.claude/skills/ta/SKILL.md", "docs/ai/handoff.md"]
        self.assertEqual(ep.selected(paths), ["README.md", "runtime/AGENTS.md", "runtime/CLAUDE.md",
                                              "runtime/.claude/skills/ta/SKILL.md", "docs/ai/handoff.md"])

    def test_banned_local_paths_are_reported(self) -> None:
        drive = "C:"  # 이 파일 자체가 점검에 걸리지 않게 조립한다
        found = ep.problems({"a.md": f"ok\nsee {drive}/Users/someone/x\n".encode(),
                             "b.md": f"{drive}/git-private/y\n".encode(), "c.md": b"fine\n"})
        self.assertEqual(len(found), 2)
        self.assertTrue(found[0].startswith("a.md:2:"))

    def test_current_head_has_no_banned_strings(self) -> None:
        keep = ep.selected(ep.tracked_files())
        self.assertIn("README.md", keep)
        self.assertEqual(ep.problems({p: ep.head_bytes(p) for p in keep}), [])


if __name__ == "__main__":
    unittest.main()
