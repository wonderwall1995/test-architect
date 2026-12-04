"""P7 구조 관문: 인벤토리 ↔ 커버리지 ↔ 테스트 파일 연결과 테스트 위치 규칙을 검사한다.

python <이 파일> [--json]
- 이 파일이 있는 폴더의 gate.json(계층별 테스트 위치)을 읽는다. 경로는 이 폴더의 상위(tests-temp/ 또는 승격 후 폴더) 기준.
- 상태 문서는 상위 폴더의 .ta/INVENTORY.md·COVERAGE.md를 읽는다.
- 위반이 하나라도 있으면 종료 코드 1. 설정이 비어 있으면 통과가 아니라 오류(2)다.
Python 표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STATUSES = {"미착수", "진행", "완료", "차단", "보류"}
NEEDS_REASON = {"차단", "보류"}
TEST_NAME_PATTERNS = ["test_*.py", "*_test.py", "*.spec.ts", "*.test.ts", "*.spec.js", "*.test.js", "*_test.dart",
                      "*.spec.tsx", "*.test.tsx"]
DEFAULT_IGNORE = ["**/examples/**", "**/node_modules/**", "**/__pycache__/**", "gate/**", ".ta/**"]


class ConfigError(Exception):
    pass


def load_config() -> dict:
    path = HERE / "gate.json"
    try:
        cfg = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"gate.json을 읽을 수 없음: {exc}") from exc
    layers = cfg.get("layers")
    if not isinstance(layers, dict) or not layers:
        raise ConfigError("gate.json layers가 비어 있음: 계층별 테스트 위치(glob)를 SPEC·rules에 맞춰 채운다")
    for name, spec in layers.items():
        if not isinstance(spec, dict) or not spec.get("paths"):
            raise ConfigError(f"gate.json layers.{name}.paths가 비어 있음")
    try:
        cfg["_id_re"] = re.compile(cfg.get("id_pattern") or r"INV-\d{3,}")
    except re.error as exc:
        raise ConfigError(f"id_pattern 정규식 오류: {exc}") from exc
    cfg["_ignore"] = DEFAULT_IGNORE + list(cfg.get("ignore") or [])
    return cfg


def matches(rel: str, patterns: list[str]) -> bool:
    """glob 일치. '**/'는 0개 이상의 폴더."""
    for pat in patterns:
        if fnmatch.fnmatchcase(rel, pat):
            return True
        if "**/" in pat and fnmatch.fnmatchcase(rel, pat.replace("**/", "")):
            return True
    return False


def table_rows(path: Path, first_header: str) -> list[list[str]]:
    """first_header로 시작하는 마크다운 표의 행(헤더·구분선 제외)."""
    rows: list[list[str]] = []
    inside = False
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s.startswith("|"):
            if inside:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if not inside:
            inside = cells and cells[0] == first_header
            continue
        if all(set(c) <= set("-: ") for c in cells):
            continue
        rows.append(cells)
    return rows


def split_files(cell: str) -> list[str]:
    parts = re.split(r",|<br\s*/?>|;", cell)
    return [p.strip().strip("`").strip() for p in parts if p.strip().strip("`").strip() not in ("", "-")]


IMPORT_RE = re.compile(r"""(?:\bfrom\s+|\bimport\s*\(\s*|\brequire\s*\(\s*|^\s*import\s+)["'](\.{1,2}/[^"']+)["']""", re.M)


def imported_tests(rel: str) -> list[str]:
    """TS·JS 테스트 파일이 상대 경로로 import하는 다른 테스트 파일."""
    path = ROOT / rel
    if path.suffix not in (".ts", ".tsx", ".js", ".mjs", ".cjs"):
        return []
    found = []
    for spec in IMPORT_RE.findall(path.read_text(encoding="utf-8", errors="replace")):
        base = (path.parent / spec).resolve()
        for cand in (base, *(base.with_name(base.name + ext) for ext in (".ts", ".tsx", ".js"))):
            if cand.is_file() and any(fnmatch.fnmatchcase(cand.name, pat) for pat in TEST_NAME_PATTERNS):
                try:
                    found.append(cand.relative_to(ROOT.resolve()).as_posix())
                except ValueError:
                    found.append(spec)
                break
    return found


def check() -> dict:
    cfg = load_config()
    id_re: re.Pattern = cfg["_id_re"]
    llms = ROOT / ".ta"
    errors: list[str] = []
    warnings: list[str] = []

    inventory: list[str] = []
    for cells in table_rows(llms / "INVENTORY.md", "ID"):
        if cells and id_re.fullmatch(cells[0]):
            inventory.append(cells[0])
    if not inventory:
        errors.append("INVENTORY.md에서 인벤토리 ID를 찾지 못함")
    dup = sorted({i for i in inventory if inventory.count(i) > 1})
    if dup:
        errors.append(f"인벤토리 ID 중복: {', '.join(dup)}")
    known = set(inventory)

    layers: dict = cfg["layers"]
    coverage: dict[str, dict] = {}
    for cells in table_rows(llms / "COVERAGE.md", "인벤토리 ID"):
        cells += [""] * (5 - len(cells))
        iid, layer, files, status, reason = cells[:5]
        if not iid:
            continue
        where = f"COVERAGE {iid}"
        if iid in coverage:
            errors.append(f"{where}: 여러 행에 있음(정확히 한 행이어야 함)")
            continue
        coverage[iid] = {"layer": layer, "files": split_files(files), "status": status}
        if iid not in known:
            errors.append(f"{where}: 인벤토리에 없는 ID")
        if status not in STATUSES:
            errors.append(f"{where}: 상태 값 '{status}'(허용: {'/'.join(sorted(STATUSES))})")
        if status in NEEDS_REASON and not reason.strip(" -"):
            errors.append(f"{where}: {status}인데 이유·BUGS가 비어 있음")
        if layer not in layers and status not in NEEDS_REASON:
            errors.append(f"{where}: 계층 '{layer}'가 gate.json layers에 없음")
        if status == "완료":
            if not coverage[iid]["files"]:
                errors.append(f"{where}: 완료인데 테스트 파일이 없음")
            for f in coverage[iid]["files"]:
                p = ROOT / f
                if not p.is_file():
                    errors.append(f"{where}: 테스트 파일 없음 {f}")
                    continue
                if layer in layers and not matches(f, layers[layer]["paths"]):
                    errors.append(f"{where}: {f}가 {layer} 계층 위치 규칙 밖")
                if iid not in id_re.findall(p.read_text(encoding="utf-8", errors="replace")):
                    errors.append(f"{where}: {f} 안에 {iid} 표시가 없음(테스트 이름·태그·주석에 ID를 넣는다)")
    for iid in inventory:
        if iid not in coverage:
            errors.append(f"COVERAGE에 없는 인벤토리 ID: {iid}")

    layer_globs = [g for spec in layers.values() for g in spec["paths"]]
    tests: list[str] = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        if matches(rel, cfg["_ignore"]):
            continue
        in_layer = matches(rel, layer_globs)
        looks_test = any(fnmatch.fnmatchcase(p.name, pat) for pat in TEST_NAME_PATTERNS)
        if looks_test and not in_layer:
            errors.append(f"위치 규칙 밖의 테스트 파일: {rel}")
        if in_layer:
            tests.append(rel)
    for rel in tests:
        for target in imported_tests(rel):
            errors.append(f"{rel}: 테스트 파일을 import함({target}). Spec은 단언 없는 도우미(e2e/api·e2e/common)만 import한다")
        ids = set(id_re.findall((ROOT / rel).read_text(encoding="utf-8", errors="replace")))
        if not ids:
            errors.append(f"인벤토리 ID가 없는 테스트 파일: {rel}")
        for iid in sorted(ids - known):
            errors.append(f"{rel}: 인벤토리에 없는 ID {iid}")
        for iid in sorted(ids & known):
            row = coverage.get(iid)
            if row and row["status"] == "완료" and rel not in row["files"]:
                warnings.append(f"{rel}: {iid}를 다루지만 COVERAGE 행의 테스트 파일에 없음")
    done = sum(1 for r in coverage.values() if r["status"] == "완료")
    return {"ok": not errors, "errors": errors, "warnings": warnings,
            "summary": {"inventory": len(inventory), "coverage_rows": len(coverage), "done": done, "test_files": len(tests)}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P7 구조 관문")
    ap.add_argument("--json", action="store_true", help="JSON으로 출력")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        result = check()
    except (ConfigError, OSError) as exc:
        print(json.dumps({"ok": False, "config_error": str(exc)}, ensure_ascii=False) if args.json
              else f"설정 오류: {exc}")
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        s = result["summary"]
        print(f"인벤토리 {s['inventory']} · 커버리지 행 {s['coverage_rows']} · 완료 {s['done']} · 테스트 파일 {s['test_files']}")
        for e in result["errors"]:
            print(f"오류: {e}")
        for w in result["warnings"]:
            print(f"경고: {w}")
        print("통과" if result["ok"] else f"실패: 오류 {len(result['errors'])}건")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
