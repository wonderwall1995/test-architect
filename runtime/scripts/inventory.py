"""P3 인벤토리 추출: OpenAPI(YAML·JSON, Swagger 2 포함), GraphQL SDL, 인트로스펙션 JSON, 클라이언트 .graphql 문서에서
테스트 대상을 전수 추출한다(SPEC §10 inventory v1).

- 표준 라이브러리 + vendor/yaml(PyYAML 순수 Python, safe_load만).
- 파일 하나의 해석 실패는 그 파일의 오류로 기록하고 나머지는 계속 추출한다.
- 원격 스키마 참조는 주소를 옮기지 않고 "독 안에서 얻을 수 없음"으로 기록한다.
- 위험도는 규칙 기반 초안이다. 사람이 INVENTORY.md에서 보정한다.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path, PurePosixPath

_VENDOR = Path(__file__).resolve().parents[1] / "vendor"
if str(_VENDOR) not in sys.path:
    sys.path.insert(0, str(_VENDOR))
import yaml  # noqa: E402  (vendor/yaml)

import routes as routes_mod  # noqa: E402
import scan as scanner  # noqa: E402

MAX_SPEC = 5_000_000
HTTP_METHODS = ("get", "put", "post", "delete", "patch", "head", "options", "trace")
READ_METHODS = {"get", "head", "options"}
# 이름 기반 위험 신호. 쓰기는 항상 높음, 읽기는 아래 이름일 때만 높음(민감정보·권한·금전·덤프 성격).
HIGH_RISK = re.compile(
    r"pay|billing|charge|refund|invoice|checkout|wallet|transfer|admin|role|permission|grant|"
    r"auth|login|logout|token|password|secret|credential|send|email|sms|notif|push|webhook",
    re.I,
)
# 읽기에서 인증 상태 확인용 이름(checkAuth, me, session)은 높음으로 올리지 않는다.
READ_HIGH_RISK = re.compile(
    r"pay|billing|charge|refund|invoice|wallet|transfer|admin|role|permission|grant|"
    r"password|secret|credential|token|snapshot|dump|export|backup|debug|internal|"
    r"users?(?=$|/)|phone|ssn|personal|private|audit",
    re.I,
)
REMOTE_CONFIG = re.compile(r"(^|/)(codegen\.(ya?ml|json|ts|js)|\.graphqlrc(\.\w+)?|graphql\.config\.\w+|apollo\.config\.\w+)$")


def risk_of(rw: str, *texts: str, secured: bool = False, path: str = "") -> str:
    """규칙 기반 초안. path를 주면(코드 라우트) 읽기는 경로 이름의 민감 신호로만 높음을 매긴다."""
    joined = " ".join(t for t in texts if t)
    if rw != "읽기":
        return "높음"
    if path:
        return "높음" if READ_HIGH_RISK.search(path) else ("중간" if secured else "낮음")
    if HIGH_RISK.search(joined):
        return "높음"
    return "중간" if secured else "낮음"


def _yaml_load(text: str):
    return yaml.safe_load(text)


def load_structured(path: Path) -> object:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    if path.suffix.lower() == ".json":
        return json.loads(text)
    return _yaml_load(text)


# ---------- OpenAPI ----------

def openapi_items(data: dict, source: str) -> list[dict]:
    items = []
    paths = data.get("paths") or {}
    global_security = bool(data.get("security"))
    if not isinstance(paths, dict):
        raise ValueError("paths가 객체가 아닙니다")
    for route, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        notes_path = []
        if "$ref" in path_item:
            notes_path.append("path $ref 미해석")
        for method in HTTP_METHODS:
            op = path_item.get(method)
            if not isinstance(op, dict):
                continue
            rw = "읽기" if method in READ_METHODS else "쓰기"
            tags = op.get("tags") or []
            segment = next((s for s in str(route).split("/") if s and not s.startswith("{")), "(root)")
            area = str(tags[0]) if tags else segment
            feature = str(op.get("summary") or op.get("operationId") or "").strip()
            secured = bool(op["security"]) if "security" in op else global_security
            notes = list(notes_path)
            if op.get("operationId"):
                notes.append(f"operationId={op['operationId']}")
            if secured:
                notes.append("인증 필요")
            if op.get("deprecated"):
                notes.append("deprecated")
            items.append({
                "area": area,
                "feature": feature,
                "target": f"{method.upper()} {route}",
                "rw": rw,
                "risk": risk_of(rw, str(route), feature, str(op.get("operationId") or ""), secured=secured),
                "notes": notes,
                "source": source,
                "kind": "rest",
            })
    return items


# ---------- GraphQL ----------

_TOKEN = re.compile(
    r'(?P<block>"""(?:\\"""|[^"]|"(?!""))*""")|(?P<str>"(?:\\.|[^"\\\n])*")|(?P<comment>#[^\n]*)'
    r"|(?P<spread>\.\.\.)|(?P<name>[_A-Za-z][_0-9A-Za-z]*)|(?P<num>-?\d[\d.eE+-]*)|(?P<punct>[!$&()\[\]{}:=@|,])|(?P<ws>\s+)"
    r"|(?P<other>.)"
)
DEF_KEYWORDS = {"type", "interface", "input", "enum", "union", "scalar", "directive", "schema", "extend"}
OP_KEYWORDS = {"query", "mutation", "subscription", "fragment"}


def gql_tokens(text: str) -> list[str]:
    out = []
    for m in _TOKEN.finditer(text):
        kind = m.lastgroup
        if kind in {"ws", "comment"} or (kind == "punct" and m.group() == ","):
            continue
        if kind in {"block", "str"}:
            out.append('"')  # 설명·문자열은 내용 없이 자리만
            continue
        if kind == "other":
            raise ValueError(f"알 수 없는 문자 {m.group()!r}")
        out.append(m.group())
    return out


class _Cursor:
    def __init__(self, toks: list[str]) -> None:
        self.t = toks
        self.i = 0

    def peek(self, k: int = 0) -> str | None:
        j = self.i + k
        return self.t[j] if j < len(self.t) else None

    def take(self) -> str:
        if self.i >= len(self.t):
            raise ValueError("문서가 중간에 끝났습니다")
        tok = self.t[self.i]
        self.i += 1
        return tok

    def expect(self, tok: str) -> None:
        got = self.take()
        if got != tok:
            raise ValueError(f"{tok!r}가 필요하지만 {got!r}")

    def skip_balanced(self, open_: str, close: str) -> None:
        self.expect(open_)
        depth = 1
        while depth:
            tok = self.take()
            depth += (tok == open_) - (tok == close)

    def skip_directives(self) -> None:
        while self.peek() == "@":
            self.take()
            self.take()
            if self.peek() == "(":
                self.skip_balanced("(", ")")

    def skip_type(self) -> str:
        if self.peek() == "[":
            self.take()
            inner = self.skip_type()
            self.expect("]")
            name = f"[{inner}]"
        else:
            name = self.take()
        if self.peek() == "!":
            self.take()
            name += "!"
        return name


def parse_sdl(text: str) -> dict:
    """루트 타입 이름과 타입별 필드(이름·인자 유무·deprecated)를 돌려준다."""
    cur = _Cursor(gql_tokens(text))
    roots = {"query": "Query", "mutation": "Mutation", "subscription": "Subscription"}
    fields: dict[str, list[dict]] = {}
    explicit_schema = False
    while cur.peek() is not None:
        tok = cur.take()
        if tok == '"':
            continue
        if tok == "extend":
            continue
        if tok == "schema":
            explicit_schema = True
            cur.skip_directives()
            cur.expect("{")
            while cur.peek() != "}":
                op = cur.take()
                cur.expect(":")
                roots[op] = cur.take()
            cur.take()
            continue
        if tok in {"type", "interface"}:
            name = cur.take()
            while cur.peek() not in {"{", None} and cur.peek() not in DEF_KEYWORDS:
                if cur.peek() == "@":
                    cur.skip_directives()
                else:
                    cur.take()  # implements A & B
            if cur.peek() != "{":
                continue
            cur.take()
            bucket = fields.setdefault(name, [])
            while cur.peek() != "}":
                if cur.peek() == '"':
                    cur.take()
                    continue
                fname = cur.take()
                has_args = False
                if cur.peek() == "(":
                    has_args = True
                    cur.skip_balanced("(", ")")
                cur.expect(":")
                ftype = cur.skip_type()
                deprecated = cur.peek() == "@" and cur.peek(1) == "deprecated"
                cur.skip_directives()
                bucket.append({"name": fname, "args": has_args, "type": ftype, "deprecated": deprecated})
            cur.take()
            continue
        if tok in {"input", "enum"}:
            cur.take()
            cur.skip_directives()
            if cur.peek() == "{":
                cur.skip_balanced("{", "}")
            continue
        if tok == "directive":
            cur.expect("@")
            cur.take()
            if cur.peek() == "(":
                cur.skip_balanced("(", ")")
            continue
        if tok in {"union", "scalar"}:
            continue  # 루트 연산과 무관
        if tok in OP_KEYWORDS or tok == "{":
            raise ValueError("SDL이 아니라 연산 문서입니다")
    return {"roots": roots, "fields": fields, "explicit_schema": explicit_schema}


def parse_operations(text: str) -> list[dict]:
    """클라이언트 문서의 연산(종류·이름·최상위 필드)."""
    cur = _Cursor(gql_tokens(text))
    ops = []
    while cur.peek() is not None:
        tok = cur.take()
        if tok == "fragment":
            cur.take()
            cur.expect("on")
            cur.take()
            cur.skip_directives()
            cur.skip_balanced("{", "}")
            continue
        if tok in {"query", "mutation", "subscription"} or tok == "{":
            kind = tok if tok != "{" else "query"
            name = None
            if tok != "{":
                if cur.peek() not in {"(", "{", "@"}:
                    name = cur.take()
                if cur.peek() == "(":
                    cur.skip_balanced("(", ")")
                cur.skip_directives()
                cur.expect("{")
            top = []
            depth = 1
            while depth:
                t = cur.take()
                if t == "{":
                    depth += 1
                elif t == "}":
                    depth -= 1
                elif t == "(":
                    cur.i -= 1
                    cur.skip_balanced("(", ")")
                elif t == "...":  # 프래그먼트 전개·인라인 프래그먼트(안의 필드는 최상위로 세지 않음)
                    if cur.peek() == "on":
                        cur.take()
                        cur.take()
                    elif cur.peek() not in {"{", "@"}:
                        cur.take()
                elif t == "@":
                    cur.take()
                elif depth == 1 and re.match(r"[_A-Za-z]", t):
                    if cur.peek() == ":":  # 별칭: 실제 필드
                        cur.take()
                        t = cur.take()
                    top.append(t)
            ops.append({"kind": kind, "name": name, "fields": sorted(set(top))})
            continue
        if tok in DEF_KEYWORDS:
            raise ValueError("연산 문서가 아니라 SDL입니다")
        raise ValueError(f"예상하지 못한 토큰 {tok!r}")
    return ops


def graphql_items_from_schema(roots: dict, fields: dict, source: str, kind: str) -> list[dict]:
    items = []
    for op, rw in (("query", "읽기"), ("mutation", "쓰기"), ("subscription", "구독")):
        type_name = roots.get(op)
        for f in fields.get(type_name, []) if type_name else []:
            notes = [f"반환 {f['type']}"] + (["deprecated"] if f.get("deprecated") else [])
            items.append({
                "area": op,
                "feature": "",
                "target": f"{op} {f['name']}",
                "rw": rw,
                "risk": risk_of("쓰기" if rw == "쓰기" else "읽기", f["name"]),
                "notes": notes,
                "source": source,
                "kind": kind,
            })
    return items


def introspection_items(data: dict, source: str) -> list[dict]:
    schema = data.get("__schema") or (data.get("data") or {}).get("__schema")
    if not isinstance(schema, dict):
        raise ValueError("__schema가 없습니다")
    roots = {op: (schema.get(f"{op}Type") or {}).get("name") for op in ("query", "mutation", "subscription")}
    fields = {}
    for t in schema.get("types") or []:
        if isinstance(t, dict) and t.get("name") in roots.values() and isinstance(t.get("fields"), list):
            fields[t["name"]] = [
                {"name": f.get("name"), "args": bool(f.get("args")), "type": _intro_type(f.get("type")),
                 "deprecated": bool(f.get("isDeprecated"))}
                for f in t["fields"] if isinstance(f, dict)
            ]
    return graphql_items_from_schema(roots, fields, source, "graphql-introspection")


def _intro_type(t) -> str:
    if not isinstance(t, dict):
        return "?"
    if t.get("kind") == "NON_NULL":
        return _intro_type(t.get("ofType")) + "!"
    if t.get("kind") == "LIST":
        return f"[{_intro_type(t.get('ofType'))}]"
    return str(t.get("name"))


# ---------- 수집 ----------

def _looks_like(path: Path, needles: tuple[str, ...]) -> bool:
    try:
        with path.open("rb") as fh:
            head = fh.read(8192).decode("utf-8", errors="replace")
    except OSError:
        return False
    return any(n in head for n in needles)


def extract(root: Path) -> dict:
    files, truncated = scanner.walk(root)
    sources: list[dict] = []
    items: list[dict] = []
    blocked: list[str] = []
    sdl_parts: list[tuple[str, dict]] = []
    for rel in files:
        name = PurePosixPath(rel).name
        if scanner.is_secret(name):
            continue
        path = root / rel
        suffix = PurePosixPath(rel).suffix.lower()
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if REMOTE_CONFIG.search(rel):
            text = scanner.read_text(root, rel) or ""
            if re.search(r"https?://", text):
                blocked.append(f"{rel}: 원격 스키마 참조(독 안에서 얻을 수 없음, 주소는 옮기지 않음)")
            continue
        if size > MAX_SPEC or path.is_symlink():
            continue
        try:
            if suffix in {".yaml", ".yml", ".json"} and _looks_like(path, ("openapi", "swagger")):
                data = load_structured(path)
                if isinstance(data, dict) and ("openapi" in data or "swagger" in data) and "paths" in data:
                    found = openapi_items(data, rel)
                    version = str(data.get("openapi") or data.get("swagger"))
                    sources.append({"path": rel, "kind": f"openapi {version}", "items": len(found)})
                    items += found
            elif suffix == ".json" and _looks_like(path, ("__schema",)):
                data = load_structured(path)
                if isinstance(data, dict):
                    found = introspection_items(data, rel)
                    sources.append({"path": rel, "kind": "graphql-introspection", "items": len(found)})
                    items += found
            elif suffix in {".graphql", ".gql", ".graphqls"}:
                text = path.read_text(encoding="utf-8-sig", errors="replace")
                toks = [t for t in gql_tokens(text) if t != '"']
                first = toks[0] if toks else None
                if first is None:
                    continue
                if first in DEF_KEYWORDS:
                    sdl_parts.append((rel, parse_sdl(text)))  # 루트 정의가 다른 파일에 있을 수 있어 모아서 판정
                else:
                    ops = parse_operations(text)
                    found = []
                    for op in ops:
                        if op["kind"] == "fragment":
                            continue
                        rw = {"query": "읽기", "mutation": "쓰기", "subscription": "구독"}[op["kind"]]
                        found.append({
                            "area": "클라이언트 연산",
                            "feature": op["name"] or "(이름 없음)",
                            "target": f"{op['kind']} {op['name'] or '(anonymous)'}",
                            "rw": rw,
                            "risk": risk_of("쓰기" if rw == "쓰기" else "읽기", op["name"] or "", *op["fields"]),
                            "notes": [f"최상위 필드: {', '.join(op['fields'])}"],
                            "source": rel,
                            "kind": "graphql-client",
                        })
                    sources.append({"path": rel, "kind": "graphql-client", "items": len(found)})
                    items += found
        except (ValueError, yaml.YAMLError, UnicodeDecodeError, RecursionError) as exc:
            sources.append({"path": rel, "kind": "error", "items": 0, "error": f"{type(exc).__name__}: {str(exc)[:200]}"})
    items += _sdl_items(sdl_parts, sources)
    items += _route_items(root, [f for f in files if not scanner.is_secret(PurePosixPath(f).name)], items, sources)
    items.sort(key=lambda x: (x["kind"], x["source"], x["area"], x["target"]))
    for n, item in enumerate(items, 1):
        item["id"] = f"INV-{n:03d}"
    return {
        "schema_version": 1,
        "kind": "inventory-extract",
        "note": "규칙 기반 초안이다. 위험도·영역·기능을 보정해 INVENTORY.md에 옮기고 보정한 행은 비고에 표시한다.",
        "truncated": truncated,
        "sources": sources,
        "blocked": blocked,
        "items": items,
    }


def _route_items(root: Path, files: list[str], existing: list[dict], sources: list[dict]) -> list[dict]:
    """코드 라우트(Express·FastAPI). OpenAPI에 이미 있는 라우트는 새 행 대신 기존 행 비고에 확인 표시만 한다."""
    result = routes_mod.extract(root, files)
    sources += result["errors"]
    by_key = {routes_mod.normalize(*i["target"].split(" ", 1)): i for i in existing if i["kind"] == "rest"}
    mounted_paths = [r["path"] for r in result["routes"] if r["mounted"]]
    common = _common_prefix(mounted_paths)
    items: list[dict] = []
    per_file: dict[tuple[str, str], int] = {}
    seen: set[str] = set()
    for res in result["routes"]:
        route, path = res["route"], res["path"]
        key = routes_mod.normalize(route.method, path)
        where = f"{route.file}:{route.line}"
        if key in by_key:
            by_key[key]["notes"].append(f"코드 라우트 확인 {where}")
            continue
        if key in seen:
            continue
        seen.add(key)
        rel_path = path[len(common):] if common and path.startswith(common) else path
        area = next((s for s in rel_path.split("/") if s and not s.startswith((":", "{"))), "(root)")
        if route.handler:
            rw = "불명"
        else:
            rw = "읽기" if route.method in {"GET", "HEAD", "OPTIONS"} else "쓰기"
        notes = [f"코드 추정({res['framework']})", f"근거 {where}"]
        if route.handler:
            notes.append("라우터가 아닌 핸들러 마운트(메서드·하위 경로 불명, 근거 위치에서 확인)")
        if res.get("auth", route.auth):
            notes.append("인증 필요(추정)")
            if res.get("auth_by"):
                notes.append(f"인증 근거 이름: {res['auth_by']}(가드인지 확인)")
        else:
            notes.append("인증 미발견(코드 이름 기준, 실제 응답으로 확인)")
        for cond in res.get("conditions", ()):
            notes.append(f"조건부 마운트: {cond}")
        if not res["mounted"]:
            notes.append("마운트 경로 미확인(접두어 없이 표시)")
        if route.dynamic:
            notes.append("동적 경로")
        items.append({
            "area": area,
            "feature": "",
            "target": f"{route.method} {path}",
            "rw": rw,
            "risk": risk_of(rw, secured=bool(res.get("auth", route.auth)), path=path),
            "notes": notes,
            "source": route.file,
            "kind": "rest-route",
        })
        k = (route.file, res["framework"])
        per_file[k] = per_file.get(k, 0) + 1
    for (file, framework), count in sorted(per_file.items()):
        sources.append({"path": file, "kind": f"route-{framework}", "items": count})
    for note in result["notes"]:
        sources.append({"path": "-", "kind": "note", "items": 0, "note": note})
    return items


def _common_prefix(paths: list[str]) -> str:
    """모든 마운트 경로가 공유하는 앞부분(예: /api). 영역 이름에서 뺀다."""
    if len(paths) < 2:
        return ""
    split = [p.strip("/").split("/") for p in paths]
    common = []
    for segs in zip(*split):
        if len(set(segs)) == 1 and not segs[0].startswith((":", "{")):
            common.append(segs[0])
        else:
            break
    return "/" + "/".join(common) if common else ""


def _sdl_items(parts: list[tuple[str, dict]], sources: list[dict]) -> list[dict]:
    """여러 SDL 파일을 하나의 스키마로 합친다. schema {} 정의는 어느 파일에 있어도 적용하고,
    같은 루트 필드가 여러 파일(extend type)에 있으면 처음 것만 남긴다."""
    roots = {"query": "Query", "mutation": "Mutation", "subscription": "Subscription"}
    for _, sdl in parts:
        if sdl["explicit_schema"]:
            roots.update(sdl["roots"])
    items: list[dict] = []
    seen: set[str] = set()
    for rel, sdl in parts:
        found = [i for i in graphql_items_from_schema(roots, sdl["fields"], rel, "graphql-sdl")
                 if i["target"] not in seen]
        seen.update(i["target"] for i in found)
        sources.append({"path": rel, "kind": "graphql-sdl", "items": len(found), "types": len(sdl["fields"])})
        items += found
    return items


def draft_markdown(result: dict, dock: str, when: str) -> str:
    def cell(text: str) -> str:
        return str(text).replace("|", "\\|").replace("\n", " ")

    lines = [
        "# 테스트 대상 인벤토리 초안 (자동 추출)",
        "",
        "> `ta.py inventory`가 다시 쓰는 파일이다. 직접 고치지 말고 보정 내용은 INVENTORY.md에 옮긴다.",
        "",
        f"- 추출 근거·명령: `python scripts/ta.py inventory {dock}`",
        f"- 추출 일시: {when}",
        "- 근거 파일: " + (", ".join(f"`{s['path']}`({s['kind']}, {s['items']})" for s in result["sources"]) or "없음"),
    ]
    if result["blocked"]:
        lines.append("- 차단: " + "; ".join(result["blocked"]))
    lines.append("- 범위: OpenAPI·GraphQL SDL·인트로스펙션·클라이언트 .graphql, 코드 라우트(Express·FastAPI 정적 추정)를 "
                 "추출한다. 코드 추정 행의 조건부 마운트는 감싸는 if 조건만 표시하며 런타임 등록·설정 파일 기반 분기는 "
                 "구분하지 못하므로 근거 위치를 확인한다. 위험도·인증은 이름 기반 추정이다. 인증 없이 열린 읽기 경로가 "
                 "민감정보(사용자·비밀번호 해시·연락처·토큰)를 내주는지는 이름으로 알 수 없으니 응답을 확인해 보정한다. "
                 "다른 프레임워크의 라우트와 화면은 추출하지 않으니 INVENTORY.md에 보완하고 비고에 '수동'으로 표시한다.")
    lines += ["", "| ID | 영역 | 기능 | 대상(연산·라우트·화면) | 읽기/쓰기 | 위험도 | 비고 |", "|---|---|---|---|---|---|---|"]
    for i in result["items"]:
        notes = "; ".join(i["notes"] + [f"근거 {i['source']}"])
        lines.append(f"| {i['id']} | {cell(i['area'])} | {cell(i['feature'])} | `{cell(i['target'])}` | {i['rw']} | {i['risk']} | {cell(notes)} |")
    if not result["items"]:
        lines.append("| - | - | - | 추출된 대상 없음(라우트·화면 스캔은 v1 미지원, 수동 작성) | - | - | - |")
    return "\n".join(lines) + "\n"
