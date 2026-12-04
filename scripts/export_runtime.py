"""runtime/을 개발 저장소 밖의 별도 폴더로 내보낸다(개발용 명령, Python 표준 라이브러리만 사용).

개발 저장소 안에 runtime/이 있으면 런타임 세션에 개발용 AGENTS.md·CLAUDE.md·훅이 섞일 수 있다.
그래서 실사용은 이 명령으로 만든 독립 폴더(자체 Git)에서 한다.

- 대상 폴더는 없거나 비어 있어야 한다(덮어쓰지 않음).
- 개발 저장소 안이나, 상위 폴더에 에이전트 지침(AGENTS.md·CLAUDE.md 등)이 있는 위치는 거부한다.
- docks/ 내용(대상 클론)과 캐시는 복사하지 않는다.
- EXPORT.json에 원본 커밋과 파일 해시를 기록한다.
- 기본으로 git init만 하고 커밋·원격 설정은 하지 않는다.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "runtime"
MANIFEST = "EXPORT.json"
GUIDE_FILES = ("AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "CLAUDE.local.md")
SKIP_DIRS = {"__pycache__", ".git", ".pytest_cache", ".mypy_cache"}
SKIP_SUFFIXES = (".pyc", ".pyo")


class ExportError(Exception):
    pass


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def guide_ancestors(dest: Path) -> list[str]:
    """dest의 상위 폴더 중 에이전트 지침 파일을 가진 곳. 사용자 홈의 전역 설정은 어디서나 로딩되므로 제외한다."""
    home = Path.home().resolve()
    found = []
    for parent in dest.parents:
        if parent == home:
            continue
        for name in GUIDE_FILES:
            if (parent / name).is_file():
                found.append(str(parent / name))
    return found


def check_destination(dest: Path, allow_nested: bool) -> None:
    if _is_within(dest, ROOT) or _is_within(ROOT, dest):
        raise ExportError(f"개발 저장소와 겹치는 위치에는 내보내지 않습니다: {dest}")
    if dest.exists():
        if not dest.is_dir():
            raise ExportError(f"대상이 폴더가 아닙니다: {dest}")
        if any(dest.iterdir()):
            raise ExportError(f"대상 폴더가 비어 있지 않습니다(덮어쓰지 않음): {dest}")
    if not allow_nested:
        found = guide_ancestors(dest)
        if found:
            raise ExportError(
                "상위 폴더의 에이전트 지침이 런타임 세션에 섞일 수 있습니다: "
                + ", ".join(found)
                + " (의도한 위치면 --allow-nested)"
            )


def runtime_files(src: Path) -> list[Path]:
    """복사할 파일의 src 기준 상대 경로. docks/는 .gitignore만 남긴다."""
    files = []
    for dirpath, dirnames, filenames in os.walk(src):
        rel_dir = Path(dirpath).relative_to(src)
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            rel = rel_dir / name
            if name.endswith(SKIP_SUFFIXES):
                continue
            if rel.parts[0] == "docks" and rel != Path("docks/.gitignore"):
                continue
            if (Path(dirpath) / name).is_symlink():
                raise ExportError(f"심볼릭 링크는 내보내지 않습니다: {rel.as_posix()}")
            files.append(rel)
    return files


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_state() -> dict:
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace")

    head = git("rev-parse", "HEAD")
    dirty = git("status", "--porcelain", "--", "runtime")
    return {
        "commit": head.stdout.strip() if head.returncode == 0 else None,
        "runtime_dirty": bool(dirty.stdout.strip()) if dirty.returncode == 0 else None,
    }


def sandbox_account() -> bool:
    return os.environ.get("USERNAME", "").lower().startswith("codexsandbox")


def export(dest: Path, init_git: bool = True, allow_nested: bool = False, src: Path = RUNTIME) -> dict:
    if not (src / "AGENTS.md").is_file():
        raise ExportError(f"runtime 폴더가 올바르지 않습니다: {src}")
    dest = dest.expanduser().resolve()
    check_destination(dest, allow_nested)
    if init_git and sandbox_account():
        raise ExportError("샌드박스 계정에서는 .git을 만들지 않습니다. 일반 사용자로 실행하거나 --no-git을 쓰세요")

    files = runtime_files(src)
    dest.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{dest.name}.export-", dir=dest.parent))
    try:
        hashes = {}
        for rel in files:
            target = staging / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src / rel, target)
            hashes[rel.as_posix()] = sha256(target)
        state = source_state()
        manifest = {
            "schema_version": 1,
            "source": "test-architect runtime",
            "source_commit": state["commit"],
            "source_runtime_dirty": state["runtime_dirty"],
            "exported_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "files": hashes,
        }
        (staging / MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        if dest.exists():
            dest.rmdir()  # 비어 있음을 위에서 확인했다
        staging.rename(dest)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise

    git_initialized = False
    if init_git:
        proc = subprocess.run(["git", "init", "-q", str(dest)], capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            raise ExportError(f"복사는 끝났지만 git init 실패: {proc.stderr.strip()} ({dest})")
        git_initialized = True
    return {
        "dest": str(dest),
        "files": len(files),
        "source_commit": manifest["source_commit"],
        "source_runtime_dirty": manifest["source_runtime_dirty"],
        "git_initialized": git_initialized,
        "next": "대상 폴더에서 에이전트를 시작하고 AGENTS.md를 따른다. 커밋은 사용자가 결정한다.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="export_runtime.py", description="runtime/을 독립 폴더로 내보낸다")
    parser.add_argument("dest", type=Path, help="내보낼 폴더(없거나 비어 있어야 함)")
    parser.add_argument("--no-git", action="store_true", help="git init을 하지 않는다")
    parser.add_argument("--allow-nested", action="store_true",
                        help="상위 폴더에 에이전트 지침이 있어도 진행한다(개발 저장소 안은 여전히 거부)")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        out = export(args.dest, init_git=not args.no_git, allow_nested=args.allow_nested)
    except ExportError as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
