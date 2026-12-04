"""공개 저장소 점검(개발용). 이 저장소는 GitHub에 직접 push한다. push 전에 `--check-only`로 커밋된 파일의 금지어(로컬 경로)를 본다.
사본 만들기(대상 폴더에 복사)는 예비 기능으로 남긴다. 커밋된 파일 중 private-harness 연결 파일을 빼고 빈 폴더로 복사한다.

python scripts/export_public.py <대상 폴더> [--check-only]

- 원본은 HEAD에 커밋된 파일이다(작업 트리의 미커밋 변경은 들어가지 않는다).
- 빼는 것: 하네스 연결 파일(.harness/, .claude/, .codex/, .agents/, 루트 AGENTS.md·CLAUDE.md).
- 금지어(로컬 사용자 경로 등)가 남아 있으면 쓰지 않고 멈춘다.
- 대상은 비어 있거나 없는 폴더여야 하며, 개발 저장소 안이면 거부한다. Git 초기화·커밋·push는 하지 않는다.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
EXCLUDE_PREFIXES = (".harness/", ".claude/", ".codex/", ".agents/")
EXCLUDE_FILES = {"AGENTS.md", "CLAUDE.md"}  # 루트의 개발용 진입점(runtime/ 안의 같은 이름은 포함)
BANNED = [re.compile(p, re.I) for p in (r"C:[/\\]Users[/\\]", r"C:[/\\]git-private", r"AppData[/\\]Local")]


def tracked_files() -> list[str]:
    out = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z"], capture_output=True, check=True).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


def selected(paths: list[str]) -> list[str]:
    return [p for p in paths if not p.startswith(EXCLUDE_PREFIXES) and p not in EXCLUDE_FILES]


def head_bytes(path: str) -> bytes:
    return subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{path}"], capture_output=True, check=True).stdout


def problems(files: dict[str, bytes]) -> list[str]:
    found = []
    for path, data in files.items():
        text = data.decode("utf-8", errors="ignore")
        for pat in BANNED:
            for m in pat.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                found.append(f"{path}:{line}: {pat.pattern}")
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="공개 저장소용 사본 만들기")
    ap.add_argument("dest", type=Path)
    ap.add_argument("--check-only", action="store_true", help="쓰지 않고 목록과 금지어 점검만")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    all_paths = tracked_files()
    keep = selected(all_paths)
    files = {p: head_bytes(p) for p in keep}
    issues = problems(files)
    report = {"files": len(keep), "excluded": sorted(set(all_paths) - set(keep)), "banned": issues}
    if issues:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1
    if args.check_only:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    dest = args.dest.resolve()
    try:
        dest.relative_to(REPO)
        print(json.dumps({"error": f"대상이 개발 저장소 안입니다: {dest}"}, ensure_ascii=False))
        return 2
    except ValueError:
        pass
    if dest.exists() and any(dest.iterdir()):
        print(json.dumps({"error": f"대상 폴더가 비어 있지 않습니다: {dest}"}, ensure_ascii=False))
        return 2
    for path, data in files.items():
        target = dest / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    report["dest"] = str(dest)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
