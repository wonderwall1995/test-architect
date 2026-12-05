"""test-architect 런타임 명령 (Python 표준 라이브러리만 사용).

intake: 대상 저장소를 docks/<이름>/에 클론하고 작업 브랜치와 tests-temp/ 골격을 만든다(P0).
check:  독의 구조와 "tests-temp/ 바깥은 고치지 않는다" 규칙을 검사한다(P7 관문의 일부).
adapt:  어댑터 템플릿을 독의 tests-temp/에 복사한다(덮어쓰지 않음).
inventory: P3 추출. tests-temp/.ta/inventory-scan.json과 INVENTORY.draft.md를 쓴다(INVENTORY.md는 건드리지 않음).
scan:   P1 정적 점검. 분류 축 판정 초안을 tests-temp/.ta/intake-scan.json에 쓴다(실행하지 않음).
promote: 사용자가 결정한 뒤 tests-temp/를 정식 테스트 폴더로 옮긴다(git mv 스테이징까지, 커밋 안 함).
status: 독 목록과 검사 결과를 요약한다.

원본 저장소에는 아무것도 쓰지 않는다. push·PR·커밋은 하지 않는다.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

RUNTIME = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUNTIME / "scripts"))
import scan as scanner  # noqa: E402
import inventory as inventory_mod  # noqa: E402
import ops as ops_mod  # noqa: E402
import pages as pages_mod  # noqa: E402

DEFAULT_DOCKS = RUNTIME / "docks"
STATE_DIR = ".ta"  # 에이전트 상태 폴더(tests-temp/ 안). 사람용 문서는 tests-temp/ 최상위
TEMPLATE_DIR = RUNTIME / "templates" / "tests-temp"
LLMS_TEMPLATE = TEMPLATE_DIR / STATE_DIR
ADAPTERS = RUNTIME / "adapters"
# v1 어댑터 → tests-temp/ 아래 설치 위치("" = tests-temp 자체). v2/ 아래는 README만 있는 미지원 영역
ADAPTER_TARGETS = {"web-ts": "", "gate": "gate"}
ADAPTER_NEXT = {"web-ts": "playbooks/4-build.md", "gate": "playbooks/4-build.md"}  # 적용 뒤 이어갈 절차
COPY_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "node_modules")

WORK_DIR = "tests-temp"
DEFAULT_BRANCH = "test-architect/work"
DISABLED_PUSH_URL = "no-push://disabled-by-test-architect"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
REQUIRED_LLMS = (
    "INTAKE.md",
    "SPEC.md",
    "INVENTORY.md",
    "COVERAGE.md",
    "BUGS.md",
    "PLANB.md",
    "LEARNINGS.md",
    "decisions",
    "manifest.json",
    "rules",
)
MANIFEST_KEYS = ("schema_version", "dock", "source", "base_commit", "work_branch", "external_references")


class TaError(Exception):
    pass


def git(cwd: Path | None, *args: str) -> str:
    cmd = ["git", *args] if cwd is None else ["git", "-C", str(cwd), *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise TaError(f"git {' '.join(args[:2])} 실패: {proc.stderr.strip() or proc.stdout.strip()}")
    return proc.stdout


# 독에서는 대상 저장소의 Git 훅을 실행하지 않는다. 설치 스크립트(husky 등)가 바꾸면 check가 잡는다.
HOOKS_GUARD = ".git/ta-hooks-disabled"
CODE_RUNNING_CONFIG = ("core.fsmonitor",)


def git_config(dest: Path, key: str) -> str | None:
    proc = subprocess.run(["git", "-C", str(dest), "config", "--local", "--get", key],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    return proc.stdout.strip() if proc.returncode == 0 else None


def git_guard_errors(dest: Path) -> tuple[list[str], list[str]]:
    """독의 Git 설정·훅 변경. (오류, 경고). 설치 스크립트가 독의 .git을 바꾸는 경우를 잡는다."""
    errors: list[str] = []
    warnings: list[str] = []
    hooks_path = git_config(dest, "core.hooksPath")
    if hooks_path not in (None, HOOKS_GUARD):
        errors.append(f"Git 설정 변경: core.hooksPath={hooks_path} (설치 스크립트가 바꿨을 수 있음). "
                      f"되돌리기: git -C <독> config core.hooksPath {HOOKS_GUARD}")
    for key in CODE_RUNNING_CONFIG:
        value = git_config(dest, key)
        if value:
            errors.append(f"Git 설정 변경: {key}={value}. 확인 후 git -C <독> config --unset {key}")
    hooks_dir = dest / ".git" / "hooks"
    if hooks_dir.is_dir():
        added = sorted(h.name for h in hooks_dir.iterdir() if h.is_file() and not h.name.endswith(".sample"))
        if added:
            errors.append(f"Git 훅 파일이 생김(.git/hooks): {', '.join(added[:10])}. 설치 스크립트 출처를 확인하고 지운다")
    if "origin" in git(dest, "remote").split():
        push = git_config(dest, "remote.origin.pushurl")
        if push != DISABLED_PUSH_URL:
            warnings.append("origin push 주소가 막혀 있지 않습니다(사용자가 되돌린 경우만 정상). "
                            "test-architect는 push하지 않습니다")
    return errors, warnings


def redact_source(source: str) -> str:
    """URL에 들어 있는 사용자 정보(토큰·비밀번호)를 기록에서 뺀다."""
    parts = urlsplit(source)
    if parts.scheme and "@" in parts.netloc:
        host = parts.netloc.rsplit("@", 1)[1]
        return urlunsplit((parts.scheme, host, parts.path, parts.query, parts.fragment))
    return source


def validate_name(name: str) -> None:
    if not NAME_RE.match(name):
        raise TaError("독 이름은 소문자·숫자·.-_ 로 64자 이내, 영숫자로 시작해야 합니다")


def intake(source: str, name: str, branch: str, docks: Path) -> dict:
    validate_name(name)
    if not LLMS_TEMPLATE.is_dir():
        raise TaError(f"양식 폴더가 없습니다: {LLMS_TEMPLATE}")
    dest = docks / name
    if dest.exists():
        raise TaError(f"이미 있는 독입니다(덮어쓰지 않음): {dest}")
    docks.mkdir(parents=True, exist_ok=True)

    git(None, "clone", "--", source, str(dest))
    try:
        base = git(dest, "rev-parse", "HEAD").strip()
    except TaError as exc:
        raise TaError(f"커밋이 없는 저장소는 입고할 수 없습니다: {exc}") from exc
    if (dest / WORK_DIR).exists():
        raise TaError(f"대상에 이미 {WORK_DIR}/가 있습니다. 사람에게 처리 방법을 확인하세요: {dest}")

    git(dest, "switch", "-c", branch)
    git(dest, "config", "core.hooksPath", HOOKS_GUARD)
    remotes = git(dest, "remote").split()
    push_disabled = False
    if "origin" in remotes:
        git(dest, "remote", "set-url", "--push", "origin", DISABLED_PUSH_URL)
        push_disabled = True

    previous = ops_mod.previous_artifacts(dest, WORK_DIR, STATE_DIR)
    shutil.copytree(TEMPLATE_DIR, dest / WORK_DIR, ignore=COPY_IGNORE)
    llms = dest / WORK_DIR / STATE_DIR
    # Windows core.autocrlf 환경에서 커밋마다 나는 LF/CRLF 경고를 막는다. 커밋되지 않는 독 로컬 설정에
    # tests-temp만 대상으로 쓴다(승격 합치기 때 기존 tests/의 줄바꿈 규칙을 바꾸지 않게, 바이너리는 자동 판별).
    info = dest / ".git" / "info"
    info.mkdir(parents=True, exist_ok=True)
    with (info / "attributes").open("a", encoding="utf-8") as fh:
        fh.write(f"{WORK_DIR}/** text=auto eol=lf\n")
    manifest = {
        "schema_version": 1,
        "dock": name,
        "source": redact_source(source),
        "base_commit": base,
        "work_branch": branch,
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "external_references": [],
        "promoted": False,
        "runtime_origin": runtime_origin(),
    }
    (llms / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "dock": str(dest),
        "base_commit": base,
        "work_branch": branch,
        "push_disabled": push_disabled,
        "hooks_disabled": HOOKS_GUARD,
        "previous_artifacts": previous,
        "next": ("이전 test-architect 산출물이 있음: 사용자에게 이어가기·새로 만들기·중단을 묻는다(1-intake.md P0 3)"
                 if previous else "playbooks/1-intake.md (P1 판정)"),
    }


def _under(path: str, prefixes: list[str]) -> bool:
    return any(path == p or path.startswith(p + "/") for p in prefixes)


def changed_outside(dest: Path, base: str, allowed: list[str] | None = None) -> list[str]:
    allowed = allowed or [WORK_DIR]
    # core.quotepath=off: 한글 등 비ASCII 경로를 escape 없이 받아 tests-temp/ 안인지 바르게 판정한다
    tracked = git(dest, "-c", "core.quotepath=off", "diff", "--name-only", base, "--").splitlines()
    untracked = git(dest, "-c", "core.quotepath=off", "ls-files", "--others", "--exclude-standard").splitlines()
    paths = sorted({p.strip() for p in tracked + untracked if p.strip()})
    return [p for p in paths if not _under(p, allowed)]


def locate_work(dest: Path) -> tuple[str, list[str]]:
    """상태 문서가 있는 작업 폴더와 변경 허용 경로. 승격 전에는 tests-temp, 승격 후에는 manifest의 승격 기록."""
    if not dest.is_dir() or (dest / WORK_DIR / STATE_DIR / "manifest.json").is_file():
        return WORK_DIR, [WORK_DIR]
    for d in sorted(p for p in dest.iterdir() if p.is_dir() and p.name != ".git"):
        mpath = d / STATE_DIR / "manifest.json"
        if not mpath.is_file():
            continue
        try:
            data = json.loads(mpath.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if isinstance(data, dict) and data.get("promoted") and data.get("dock") == dest.name:
            paths = data.get("promoted_paths")
            return d.name, [str(p) for p in paths] if isinstance(paths, list) and paths else [d.name]
    return WORK_DIR, [WORK_DIR]


def check(name: str, docks: Path) -> dict:
    validate_name(name)
    dest = docks / name
    errors: list[str] = []
    if not (dest / ".git").exists():
        return {"dock": name, "ok": False, "errors": [f"독이 없거나 Git 저장소가 아닙니다: {dest}"]}

    work, allowed = locate_work(dest)
    llms = dest / work / STATE_DIR
    for item in REQUIRED_LLMS:
        if not (llms / item).exists():
            errors.append(f"필수 항목 없음: {work}/{llms.name}/{item}")

    manifest = None
    mpath = llms / "manifest.json"
    if mpath.is_file():
        try:
            manifest = json.loads(mpath.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"manifest.json 해석 실패: {exc}")
        if isinstance(manifest, dict):
            missing = [k for k in MANIFEST_KEYS if k not in manifest]
            if missing:
                errors.append(f"manifest.json 필수 키 없음: {', '.join(missing)}")
        elif manifest is not None:
            errors.append("manifest.json 최상위는 객체여야 합니다")
            manifest = None

    if isinstance(manifest, dict) and isinstance(manifest.get("base_commit"), str):
        try:
            outside = changed_outside(dest, manifest["base_commit"], allowed)
        except TaError as exc:
            errors.append(f"기준 커밋 비교 실패: {exc}")
        else:
            label = WORK_DIR if allowed == [WORK_DIR] else "승격 경로(" + ", ".join(allowed) + ")"
            for path in outside:
                errors.append(f"{label} 바깥 변경(제품 코드 수정 금지): {path}")
    try:
        guard_errors, warnings = git_guard_errors(dest)
    except TaError as exc:
        guard_errors, warnings = [f"Git 설정 검사 실패: {exc}"], []
    errors += guard_errors
    out = {"dock": name, "ok": not errors, "errors": errors}
    if warnings:
        out["warnings"] = warnings
    return out


SIMPLE_DIR = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def promote(name: str, docks: Path, mode: str | None = None, new_name: str | None = None,
            dry_run: bool = False) -> dict:
    """tests-temp/를 정식 테스트 폴더로 옮긴다(SPEC §2.1). git mv로 스테이징까지만 하고 커밋은 하지 않는다."""
    validate_name(name)
    dest = docks / name
    mpath = dest / WORK_DIR / STATE_DIR / "manifest.json"
    if not (dest / ".git").exists():
        raise TaError(f"독이 없거나 Git 저장소가 아닙니다: {dest}")
    if not mpath.is_file():
        work, _ = locate_work(dest)
        raise TaError(f"승격할 {WORK_DIR}/가 없습니다" + (f"(이미 {work}/로 승격됨)" if work != WORK_DIR else ""))
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    branch = git(dest, "branch", "--show-current").strip()
    if branch != manifest.get("work_branch"):
        raise TaError(f"작업 브랜치({manifest.get('work_branch')})에서만 승격합니다. 현재: {branch or '(분리된 HEAD)'}")
    if git(dest, "status", "--porcelain").strip():
        raise TaError("작업 트리가 깨끗하지 않습니다. tests-temp/ 산출물을 먼저 커밋하세요")
    result = check(name, docks)
    if not result["ok"]:
        raise TaError("check를 통과하지 않아 승격하지 않습니다: " + "; ".join(result["errors"][:5]))
    tracked = [p for p in git(dest, "ls-files", "--", WORK_DIR).splitlines() if p.strip()]
    if not tracked:
        raise TaError(f"{WORK_DIR}/에 커밋된 파일이 없습니다")

    tests_exists = (dest / "tests").exists()
    if mode in (None, "auto"):
        if tests_exists:
            raise TaError("기존 tests/가 있습니다. --merge(하위 폴더를 tests/ 안으로 합치기) 또는 "
                          "--name <최종 이름>(다른 이름으로 바꾸기) 중 하나를 사용자에게 골라 받으세요")
        mode, target = "rename", "tests"
    elif mode == "rename":
        target = new_name or "tests"
        if not SIMPLE_DIR.match(target) or target in {WORK_DIR, ".git"}:
            raise TaError(f"최종 이름은 하위 경로 없는 폴더 이름이어야 합니다: {target!r}")
        if (dest / target).exists():
            raise TaError(f"이미 있는 이름입니다(덮어쓰지 않음): {target}/")
    elif mode == "merge":
        target = "tests"
        if not (dest / "tests").is_dir():
            raise TaError("합칠 tests/ 폴더가 없습니다. 이름 변경 승격을 쓰세요")
    else:
        raise TaError(f"알 수 없는 승격 방식: {mode}")

    if mode == "merge":
        children = sorted({p.split("/", 2)[1] for p in tracked if p.count("/") >= 1})
        collisions = [c for c in children if (dest / "tests" / c).exists()]
        if collisions:
            raise TaError("tests/에 같은 이름이 있어 합치지 않습니다(아무것도 바꾸지 않음): " + ", ".join(collisions))
        moves = [(f"{WORK_DIR}/{c}", f"tests/{c}") for c in children]
        promoted_paths = [dst for _, dst in moves]
    else:
        moves = [(WORK_DIR, target)]
        promoted_paths = [target]

    refs = manifest.get("external_references") or []
    plan = {
        "dock": name,
        "mode": mode,
        "moves": [{"from": s, "to": d} for s, d in moves],
        "promoted_paths": promoted_paths,
        "user_actions": [f"바깥 참조 확인·수정(하네스는 제품 파일을 고치지 않음): {r}" for r in refs],
        "dry_run": dry_run,
    }
    if dry_run:
        return plan
    for src, dst in moves:
        git(dest, "mv", src, dst)
    work = promoted_paths[0].split("/")[0]
    new_mpath = dest / work / STATE_DIR / "manifest.json"
    manifest.update({
        "promoted": True,
        "promoted_to": target,
        "promoted_mode": mode,
        "promoted_paths": promoted_paths,
        "promoted_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    })
    new_mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    git(dest, "add", "--", new_mpath.relative_to(dest).as_posix())
    leftover = sorted(p.relative_to(dest).as_posix() for p in (dest / WORK_DIR).rglob("*")) \
        if (dest / WORK_DIR).exists() else []
    plan.update({
        "leftover_ignored": leftover[:20],
        "next": "변경은 스테이징만 됐습니다. 검토 후 작업 브랜치에 커밋하세요. 되돌리려면 git reset --hard HEAD. push·PR은 사용자가 결정합니다.",
    })
    return plan


def scan(name: str, docks: Path) -> dict:
    validate_name(name)
    dest = docks / name
    llms = dest / WORK_DIR / STATE_DIR
    if not (dest / ".git").exists() or not llms.is_dir():
        raise TaError(f"입고된 독이 아닙니다(P0 먼저): {dest}")
    result = scanner.scan(dest)
    result["dock"] = name
    result["scanned_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out = llms / "intake-scan.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    result["written"] = f"{WORK_DIR}/{STATE_DIR}/intake-scan.json"
    return result


def inventory(name: str, docks: Path) -> dict:
    validate_name(name)
    dest = docks / name
    llms = dest / WORK_DIR / STATE_DIR
    if not (dest / ".git").exists() or not llms.is_dir():
        raise TaError(f"입고된 독이 아닙니다(P0 먼저): {dest}")
    when = datetime.now(timezone.utc).isoformat(timespec="seconds")
    result = inventory_mod.extract(dest)
    result["dock"] = name
    result["extracted_utc"] = when
    (llms / "inventory-scan.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (llms / "INVENTORY.draft.md").write_text(inventory_mod.draft_markdown(result, name, when), encoding="utf-8")
    errors = [s for s in result["sources"] if s["kind"] == "error"]
    return {
        "dock": name,
        "items": len(result["items"]),
        "sources": result["sources"],
        "blocked": result["blocked"],
        "errors": len(errors),
        "written": [f"{WORK_DIR}/{STATE_DIR}/inventory-scan.json", f"{WORK_DIR}/{STATE_DIR}/INVENTORY.draft.md"],
    }


def available_adapters() -> list[str]:
    """v1 어댑터 중 files/가 있는 것만 지원으로 본다(v2/·README만 있는 것은 미지원)."""
    return [a for a in sorted(ADAPTER_TARGETS) if (ADAPTERS / a / "files").is_dir()]


def _files(root: Path) -> list[Path]:
    ignore = {"node_modules", "__pycache__"}
    return sorted(p.relative_to(root) for p in root.rglob("*")
                  if p.is_file() and not ignore.intersection(p.relative_to(root).parts) and p.suffix != ".pyc")


def adapt(name: str, adapter: str, docks: Path) -> dict:
    validate_name(name)
    if adapter not in available_adapters():
        raise TaError(f"미지원 어댑터: {adapter}. 지원: {', '.join(available_adapters()) or '없음'}"
                      " (v2 영역은 어댑터 없이 SPEC 원칙으로 다룬다)")
    dest = docks / name
    llms = dest / WORK_DIR / STATE_DIR
    mpath = llms / "manifest.json"
    if not (dest / ".git").exists() or not mpath.is_file():
        raise TaError(f"입고된 독이 아닙니다(입고 먼저): {dest}")
    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise TaError(f"manifest.json 해석 실패: {exc}") from exc
    if not isinstance(manifest, dict):
        raise TaError("manifest.json 최상위는 객체여야 합니다")

    src = ADAPTERS / adapter
    sub = ADAPTER_TARGETS[adapter]
    target = dest / WORK_DIR / sub if sub else dest / WORK_DIR
    files = _files(src / "files")
    taken = [f.as_posix() for f in files if (target / f).exists()]
    if taken:
        base = target.relative_to(dest).as_posix()
        raise TaError("이미 있습니다(덮어쓰지 않음): " + ", ".join(f"{base}/{t}" for t in taken[:10]))
    for f in files:
        (target / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / "files" / f, target / f)

    notes = []
    for rule in sorted((src / "rules").glob("*.md")) if (src / "rules").is_dir() else []:
        rules_dest = llms / "rules" / rule.name
        rel = rules_dest.relative_to(dest).as_posix()
        if rules_dest.exists():
            notes.append(f"규칙 파일이 이미 있어 건너뜀: {rel}")
        else:
            rules_dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(rule, rules_dest)
            notes.append(f"규칙 초안 생성: {rel}")
    record = {
        "adapter": adapter,
        "path": target.relative_to(dest).as_posix(),
        "added_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    adapters = manifest.get("adapters")
    manifest["adapters"] = (adapters if isinstance(adapters, list) else []) + [record]
    mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"dock": name, **record, "files": len(files), "rules": notes, "next": ADAPTER_NEXT[adapter]}


LAYER_RULES_HEADING = "## 계층 판정 규칙"
LAYER_RULES_MARKER = "> test-architect 공통 규칙(양식 원문)"  # 양식에서 온 절에만 있는 줄
EOL_ATTRIBUTE = f"{WORK_DIR}/** text=auto eol=lf"


def runtime_origin() -> str:
    """지금 런타임의 출처. 내보낸 런타임이면 EXPORT.json의 원본 커밋, 개발 저장소 안이면 "dev"."""
    try:
        data = json.loads((RUNTIME / "EXPORT.json").read_text(encoding="utf-8"))
        return f"export:{str(data.get('source_commit') or 'unknown')[:12]}"
    except (OSError, json.JSONDecodeError, AttributeError):
        return "dev"


def _template_section(text: str, heading: str) -> str:
    start = text.index(heading)
    nxt = text.find("\n## ", start + len(heading))
    return text[start:] if nxt < 0 else text[start:nxt + 1]


def doctor(name: str, docks: Path, apply: bool = False) -> dict:
    """다른(이전) 런타임에서 입고한 독이 지금 런타임과 맞는지 점검한다. apply면 고칠 수 있는 항목만 고친다.
    고치는 곳은 독의 Git 로컬 설정과 tests-temp/ 안뿐이다. 커밋은 하지 않는다."""
    validate_name(name)
    dest = docks / name
    if not (dest / ".git").exists():
        raise TaError(f"독이 없거나 Git 저장소가 아닙니다: {dest}")
    work, _ = locate_work(dest)
    llms = dest / work / STATE_DIR
    mpath = llms / "manifest.json"
    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TaError(f"manifest.json을 읽을 수 없습니다: {exc}") from exc
    if not isinstance(manifest, dict):
        raise TaError("manifest.json 최상위는 객체여야 합니다")
    items: list[dict] = []

    def item(key: str, ok: bool, detail: str, fix=None) -> None:
        entry = {"item": key, "ok": ok, "detail": detail, "fixable": bool(fix) and not ok}
        if apply and fix and not ok:
            entry["fixed"] = fix()
        items.append(entry)

    current = runtime_origin()
    recorded = manifest.get("runtime_origin")
    item("runtime_origin", recorded == current,
         f"입고 런타임 {recorded or '기록 없음(이전 런타임)'} / 지금 런타임 {current}",
         lambda: (manifest.__setitem__("runtime_origin", current), True)[1])

    hooks = git_config(dest, "core.hooksPath")

    def fix_hooks() -> bool:
        git(dest, "config", "core.hooksPath", HOOKS_GUARD)
        return True
    if hooks is None:
        item("hooks_guard", False, f"독의 Git 훅이 꺼져 있지 않음(core.hooksPath 미설정). 고치면 {HOOKS_GUARD}", fix_hooks)
    else:
        item("hooks_guard", hooks == HOOKS_GUARD,
             "훅 차단됨" if hooks == HOOKS_GUARD else f"core.hooksPath={hooks}: 설치 스크립트가 바꿨을 수 있음. 출처를 확인하고 "
             f"git -C <독> config core.hooksPath {HOOKS_GUARD} (자동으로 고치지 않음)")

    attrs = dest / ".git" / "info" / "attributes"
    has_eol = attrs.is_file() and EOL_ATTRIBUTE in attrs.read_text(encoding="utf-8").splitlines()

    def fix_eol() -> bool:
        attrs.parent.mkdir(parents=True, exist_ok=True)
        with attrs.open("a", encoding="utf-8") as fh:
            fh.write(EOL_ATTRIBUTE + "\n")
        return True
    item("eol_attributes", has_eol, "tests-temp 줄바꿈 LF 고정" if has_eol else "독 로컬 .git/info/attributes에 LF 고정 없음",
         fix_eol)

    spec = llms / "SPEC.md"
    spec_text = spec.read_text(encoding="utf-8") if spec.is_file() else ""

    def fix_spec() -> bool:
        section = _template_section((LLMS_TEMPLATE / "SPEC.md").read_text(encoding="utf-8"), LAYER_RULES_HEADING)
        anchor = "## 계층과 환경"
        text = spec.read_text(encoding="utf-8")
        new = text.replace(anchor, section + "\n" + anchor, 1) if anchor in text else text.rstrip("\n") + "\n\n" + section
        spec.write_text(new, encoding="utf-8")
        return True
    if LAYER_RULES_MARKER in spec_text:
        item("spec_layer_rules", True, "SPEC.md에 양식의 계층 판정 규칙 절 있음")
    elif LAYER_RULES_HEADING in spec_text:
        # 이전 런타임에서 에이전트가 지어 쓴 규칙. 덮어쓰지 않고 사람이·에이전트가 양식과 대조해 정리한다.
        item("spec_layer_rules", False,
             "SPEC.md의 계층 판정 규칙이 양식 원문이 아님(이전 런타임에서 지어 쓴 것으로 보임). 자동으로 고치지 않음: "
             "templates/tests-temp/.ta/SPEC.md의 절로 바꾸고, 다르게 적용할 내용은 결정 로그에 D-번호로 옮긴 뒤 사용자 확인")
    else:
        item("spec_layer_rules", False, "SPEC.md에 계층 판정 규칙 절 없음(이전 양식). 고치면 양식의 절을 '계층과 환경' 앞에 넣음",
             fix_spec if spec.is_file() else None)

    adapters = manifest.get("adapters") if isinstance(manifest.get("adapters"), list) else []
    missing = [a.get("path") for a in adapters if isinstance(a, dict) and not (dest / str(a.get("path", ""))).exists()]
    item("adapters", not missing, f"기록된 어댑터 {len(adapters)}개, 경로 없음: {', '.join(map(str, missing)) or '없음'}")

    if apply and any(i.get("fixed") for i in items):
        mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    result = check(name, docks)
    item("check", result["ok"], "ta.py check 통과" if result["ok"] else "; ".join(result["errors"][:5]))
    return {
        "dock": name,
        "ok": all(i["ok"] or i.get("fixed") for i in items),
        "applied": apply,
        "items": items,
        "next": "고친 항목이 있으면 독에서 tests-temp/만 커밋한다. 독 문서의 '다음 항목'부터 이어간다"
        if apply else "고칠 수 있는 항목은 --apply로 고친다(독의 Git 로컬 설정과 tests-temp/ 안만 바꿈)",
    }


def dock_state(name: str, docks: Path) -> tuple[Path, Path]:
    validate_name(name)
    dest = docks / name
    work, _ = locate_work(dest)
    state = dest / work / STATE_DIR
    if not (dest / ".git").exists() or not (state / "manifest.json").is_file():
        raise TaError(f"입고된 독이 아닙니다(입고 먼저): {dest}")
    return dest, state


def pages(name: str, docks: Path) -> dict:
    """구간 3 페이지 분석(추정): .ta/pages.json과 PAGES.draft.md를 쓴다(COVERAGE는 건드리지 않음)."""
    dest, state = dock_state(name, docks)
    inventory = [r for r in ops_mod.table(ops_mod.read(state / "INVENTORY.md"), "ID") if r and r[0]]
    result = pages_mod.analyze(dest, inventory)
    when = datetime.now(timezone.utc).isoformat(timespec="seconds")
    result["generated_utc"] = when
    (state / "pages.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (state / "PAGES.draft.md").write_text(pages_mod.draft_markdown(result, name, when), encoding="utf-8")
    apis = [a for pg in result["pages"] for a in pg["apis"]]
    return {
        "dock": name, "pages": len(result["pages"]), "unresolved_routes": len(result["unresolved_routes"]),
        "api_uses": len(apis), "matched": sum(1 for a in apis if a["ids"]),
        "inventory_rows": len(inventory),
        "written": [f"{WORK_DIR}/{STATE_DIR}/pages.json", f"{WORK_DIR}/{STATE_DIR}/PAGES.draft.md"],
        "next": "근거 파일을 열어 확인한 뒤 COVERAGE \"Spec 엮기 계획\"에 옮기고 검토 지점 3에서 판단받는다",
    }


def status(docks: Path) -> list[dict]:
    rows = []
    if not docks.is_dir():
        return rows
    for dest in sorted(p for p in docks.iterdir() if p.is_dir() and NAME_RE.match(p.name)):
        row = {"dock": dest.name}
        try:
            row["branch"] = git(dest, "branch", "--show-current").strip()
        except TaError as exc:
            row["branch"] = None
            row["error"] = str(exc)
        result = check(dest.name, docks)
        row["ok"] = result["ok"]
        row["errors"] = len(result["errors"])
        rows.append(row)
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ta.py", description="test-architect 런타임 명령")
    parser.add_argument("--docks", type=Path, default=DEFAULT_DOCKS, help="독 폴더(기본: runtime/docks)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_in = sub.add_parser("intake", help="P0 입고: 클론·작업 브랜치·tests-temp 골격")
    p_in.add_argument("source", help="대상 저장소 URL 또는 로컬 경로")
    p_in.add_argument("--name", required=True, help="독 이름")
    p_in.add_argument("--branch", default=DEFAULT_BRANCH, help=f"작업 브랜치(기본: {DEFAULT_BRANCH})")
    p_ck = sub.add_parser("check", help="독 구조와 tests-temp 바깥 변경 검사")
    p_ck.add_argument("name")
    p_ad = sub.add_parser("adapt", help="어댑터 템플릿을 독의 tests-temp/에 복사")
    p_ad.add_argument("name")
    p_ad.add_argument("adapter", nargs="?", help="예: web-ts, gate (생략하면 --list)")
    p_ad.add_argument("--list", action="store_true", help="지원 어댑터 목록")
    p_pr = sub.add_parser("promote", help="tests-temp/를 정식 테스트 폴더로 승격(사용자 결정 후)")
    p_pr.add_argument("name")
    g = p_pr.add_mutually_exclusive_group()
    g.add_argument("--merge", action="store_true", help="기존 tests/ 안으로 하위 폴더를 합친다(충돌 시 중단)")
    g.add_argument("--name", dest="new_name", help="tests-temp/를 이 이름으로 바꾼다")
    p_pr.add_argument("--dry-run", action="store_true", help="바꾸지 않고 계획만 출력")
    p_inv = sub.add_parser("inventory", help="P3 추출: OpenAPI·GraphQL·코드 라우트에서 인벤토리 초안")
    p_inv.add_argument("name")
    p_sc = sub.add_parser("scan", help="P1 정적 점검: 분류 축 판정 초안(intake-scan.json)")
    p_sc.add_argument("name")
    sub.add_parser("status", help="독 목록 요약")
    p_dr = sub.add_parser("doctor", help="다른 런타임에서 옮겨 온 독 점검(--apply: 고칠 수 있는 항목만 고침)")
    p_dr.add_argument("name")
    p_dr.add_argument("--apply", action="store_true", help="독의 Git 로컬 설정과 tests-temp/ 안만 고친다(커밋 안 함)")
    p_de = sub.add_parser("decide", help="결정 기록 추가(.ta/decisions/D-NNN-*.md) 또는 상태 변경(--update)")
    p_de.add_argument("name")
    p_de.add_argument("--title", default="")
    p_de.add_argument("--decision", default="")
    p_de.add_argument("--reason", default="")
    p_de.add_argument("--alt", default="", help="검토한 대안")
    p_de.add_argument("--by", default="에이전트 제안", help="예: 사람, 에이전트 제안 → 사람 확정")
    p_de.add_argument("--segment", default="", help="구간 번호(1~4) 또는 검증")
    p_de.add_argument("--status", default="제안", choices=list(ops_mod.DECISION_STATUSES))
    p_de.add_argument("--supersedes", default="", help="대체하는 결정 번호")
    p_de.add_argument("--update", default="", help="상태만 바꿀 결정 번호(예: D-003)")
    p_le = sub.add_parser("learn", help="학습 기록 한 줄 추가(.ta/LEARNINGS.md)")
    p_le.add_argument("name")
    p_le.add_argument("text")
    p_le.add_argument("--segment", default="")
    p_se = sub.add_parser("set", help="검토 지점 1 결정 기록: execution_grade=A|B|C data_env=local|shared ...")
    p_se.add_argument("name")
    p_se.add_argument("pairs", nargs="+")
    p_pg = sub.add_parser("pages", help="구간 3 페이지 분석(추정): 라우트 → 페이지 → 사용 API → 인벤토리 ID")
    p_pg.add_argument("name")
    p_br = sub.add_parser("brief", help="새 세션용 요약(.ta/BRIEF.md)")
    p_br.add_argument("name")
    p_rp = sub.add_parser("report", help="사람용 보고서(tests-temp/report.html·report-planb.html)와 README 테스트 목록")
    p_rp.add_argument("name")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    try:
        if args.cmd == "intake":
            out, code = intake(args.source, args.name, args.branch, args.docks), 0
        elif args.cmd == "adapt":
            if args.list or not args.adapter:
                out, code = {"available": available_adapters()}, 0
            else:
                out, code = adapt(args.name, args.adapter, args.docks), 0
        elif args.cmd == "promote":
            mode = "merge" if args.merge else ("rename" if args.new_name else None)
            out, code = promote(args.name, args.docks, mode, args.new_name, args.dry_run), 0
        elif args.cmd == "inventory":
            out, code = inventory(args.name, args.docks), 0
        elif args.cmd == "scan":
            out, code = scan(args.name, args.docks), 0
        elif args.cmd == "check":
            out = check(args.name, args.docks)
            code = 0 if out["ok"] else 1
        elif args.cmd == "decide":
            _, state = dock_state(args.name, args.docks)
            out, code = ops_mod.decide(state, args.title, args.decision, args.reason, args.alt, args.by,
                                       args.segment, args.status, args.supersedes, args.update), 0
        elif args.cmd == "learn":
            _, state = dock_state(args.name, args.docks)
            out, code = ops_mod.learn(state, args.text, args.segment), 0
        elif args.cmd == "set":
            _, state = dock_state(args.name, args.docks)
            out, code = ops_mod.set_fields(state, args.pairs), 0
        elif args.cmd == "pages":
            out, code = pages(args.name, args.docks), 0
        elif args.cmd == "brief":
            dest, state = dock_state(args.name, args.docks)
            out, code = ops_mod.brief(dest, state, check(args.name, args.docks)), 0
        elif args.cmd == "report":
            dest, state = dock_state(args.name, args.docks)
            out, code = ops_mod.report(dest, state, check(args.name, args.docks), ops_mod.run_gate(state.parent)), 0
        elif args.cmd == "doctor":
            out = doctor(args.name, args.docks, args.apply)
            code = 0 if out["ok"] else 1
        else:
            out, code = status(args.docks), 0
    except (TaError, ops_mod.OpsError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
