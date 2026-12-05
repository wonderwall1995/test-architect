"""FE 페이지 분석(정적, 추정). 라우트 → 페이지 컴포넌트 → import 묶음 → 사용 API → 인벤토리 ID.

지원(추정): React Router(JSX <Route>·객체 라우트), Next.js(pages/·app/ 파일 라우팅), Vue Router(객체 라우트).
API 추출: fetch·axios류 문자열 경로(템플릿의 ${...}는 {}로), gql 템플릿과 .graphql 문서의 연산·루트 필드, codegen 훅(useXxxQuery).
결과는 추정이다. 에이전트가 근거 파일을 열어 확인하고 사람이 엮기를 판단한다. Python 표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

import routes as routes_mod

SKIP = {"node_modules", ".git", "dist", "build", ".next", ".nuxt", "coverage", "tests-temp", "tests", "test",
        "__tests__", "e2e", "cypress", "playwright", "storybook-static", ".storybook"}
EXTS = (".tsx", ".ts", ".jsx", ".js", ".vue", ".mjs")
MAX_FILES = 4000
MAX_DEPTH = 6

IMPORT_RE = re.compile(r"""(?:import\s+(?:[\w*{}\s,]+?\s+from\s+)?|import\s*\(\s*|require\s*\(\s*)["']([^"']+)["']""")
NAMED_IMPORT_RE = re.compile(r"""import\s+(?:(\w+)\s*,?\s*)?(?:\{([^}]*)\})?\s*from\s+["']([^"']+)["']""")
JSX_ROUTE_RE = re.compile(r"<(\w*Route)\b((?:[^>{}]|\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\})*?)(/?)>", re.S)  # Route·PrivateRoute 등
CHILD_RE = re.compile(r"<([A-Z]\w*)\b")
ATTR_PATH_RE = re.compile(r"""\bpath\s*=\s*(?:\{\s*)?["'`]([^"'`]*)["'`]""")
ATTR_ELEM_RE = re.compile(r"""\b(?:element|component|Component)\s*=\s*\{\s*<?\s*([A-Z]\w*)""")
OBJ_ROUTE_RE = re.compile(r"""\{\s*[^{}]*?\bpath\s*:\s*["'`]([^"'`]*)["'`][^{}]*?\b(?:element|component|Component)\s*:\s*(?:<\s*([A-Z]\w*)|([A-Z]\w*)|\(\)\s*=>\s*import\(\s*["']([^"']+)["']\s*\))""", re.S)
HTTP_RE = re.compile(r"""\b(?:(?:fetch)|(?:axios|api|http|client|request|ky|instance|\w+Api|\w+Client)\s*\.\s*(get|post|put|patch|delete))\s*\(\s*(["'`])((?:(?!\2).)*?)\2""", re.S | re.I)
FETCH_METHOD_RE = re.compile(r"""method\s*:\s*["'](GET|POST|PUT|PATCH|DELETE)["']""", re.I)
GQL_RE = re.compile(r"""\b(?:gql|graphql)\s*(?:\(\s*)?`([^`]*)`""", re.S)
OP_RE = re.compile(r"\b(query|mutation|subscription)\s+(\w+)?[^{]*\{\s*(\w+)", re.S)
HOOK_RE = re.compile(r"\buse(\w+?)(Query|LazyQuery|Mutation|Subscription)\b")
GQL_IMPORT_RE = re.compile(r"""["']([^"']+\.(?:graphql|gql))["']""")


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def walk(root: Path, exclude: list[Path] | None = None):
    """SKIP 폴더와 제외 폴더에는 들어가지 않고 파일을 돈다(node_modules를 훑지 않게)."""
    exclude_set = {str(e.resolve()) for e in (exclude or [])}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP and not d.startswith(".")
                       and str((Path(dirpath) / d).resolve()) not in exclude_set]
        for name in filenames:
            yield Path(dirpath) / name


def source_files(root: Path, exclude: list[Path] | None = None) -> list[Path]:
    """하위 패키지(exclude)는 그 패키지 차례에 분석한다(같은 파일을 두 번 세지 않게)."""
    out = []
    for p in walk(root, exclude):
        if len(out) >= MAX_FILES:
            break
        if p.suffix in EXTS and ".d.ts" not in p.name and not re.search(r"\.(test|spec|stories)\.", p.name):
            out.append(p)
    return sorted(out)


def aliases(root: Path) -> dict[str, Path]:
    """tsconfig·jsconfig의 paths(예: "@/*": ["src/*"]). 없으면 흔한 관례(@/ → src/)를 추정으로 둔다."""
    found: dict[str, Path] = {}
    for name in ("tsconfig.json", "jsconfig.json"):
        text = _read(root / name)
        if not text:
            continue
        text = re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)
        try:
            opts = json.loads(re.sub(r",\s*([}\]])", r"\1", text)).get("compilerOptions", {})
        except json.JSONDecodeError:
            continue
        base = root / opts.get("baseUrl", ".")
        for key, targets in (opts.get("paths") or {}).items():
            if targets:
                found[key.rstrip("*")] = (base / str(targets[0]).rstrip("*")).resolve()
    if not found and (root / "src").is_dir():
        found["@/"] = (root / "src").resolve()
    return found


def resolve(spec: str, from_file: Path, alias: dict[str, Path]) -> Path | None:
    if spec.startswith("."):
        base = (from_file.parent / spec)
    else:
        hit = next((k for k in sorted(alias, key=len, reverse=True) if spec.startswith(k)), None)
        if hit is None:
            return None
        base = alias[hit] / spec[len(hit):]
    base = Path(str(base))
    candidates = [base] + [Path(str(base) + e) for e in EXTS] + [base / f"index{e}" for e in EXTS]
    return next((c.resolve() for c in candidates if c.is_file()), None)


def bundle(entry: Path, alias: dict[str, Path], root: Path) -> list[Path]:
    """페이지 진입 파일에서 import로 닿는 소스 파일(외부 패키지 제외, 깊이 제한)."""
    seen, frontier = {entry.resolve()}, [entry.resolve()]
    for _ in range(MAX_DEPTH):
        nxt = []
        for f in frontier:
            for spec in IMPORT_RE.findall(_read(f)):
                target = resolve(spec, f, alias)
                if target and target not in seen and target.suffix in EXTS and root.resolve() in target.parents \
                        and "node_modules" not in target.parts:
                    seen.add(target)
                    nxt.append(target)
        frontier = nxt
    return sorted(seen)


# ---------- 라우트 ----------

def _component_file(name: str, text: str, from_file: Path, alias: dict[str, Path]) -> Path | None:
    for default, named, spec in NAMED_IMPORT_RE.findall(text):
        names = {default} | {n.split(" as ")[-1].strip() for n in named.split(",") if n.strip()}
        if name in names:
            return resolve(spec, from_file, alias)
    m = re.search(rf"""const\s+{name}\s*=\s*(?:React\.)?lazy\(\s*\(\)\s*=>\s*import\(\s*["']([^"']+)["']""", text)
    return resolve(m.group(1), from_file, alias) if m else None


def react_vue_routes(files: list[Path], alias: dict[str, Path]) -> list[dict]:
    found = []
    for f in files:
        text = _read(f)
        if "path" not in text or not re.search(r"Route\b|createBrowserRouter|createRouter|useRoutes|routes\s*[:=]", text):
            continue
        for m in JSX_ROUTE_RE.finditer(text):
            tag, attrs, closed = m.group(1), m.group(2), m.group(3)
            pm = ATTR_PATH_RE.search(attrs)
            if not pm:
                continue
            em = ATTR_ELEM_RE.search(attrs)
            comp = em.group(1) if em else None
            if comp is None and not closed:  # v5식: <Route path="x"><Page /></Route>
                end = text.find(f"</{tag}>", m.end())
                child = CHILD_RE.search(text[m.end():end if end > 0 else m.end() + 2000])
                comp = child.group(1) if child else None
            if comp and not comp.endswith(("Route", "Switch", "Routes", "Redirect", "Navigate")):
                found.append({"route": pm.group(1), "component": comp,
                              "file": _component_file(comp, text, f, alias), "defined_in": f, "kind": "react-router"})
        for path, jsx, ident, lazy in OBJ_ROUTE_RE.findall(text):
            comp = jsx or ident
            target = resolve(lazy, f, alias) if lazy else (_component_file(comp, text, f, alias) if comp else None)
            kind = "vue-router" if f.suffix == ".vue" or "createRouter" in text else "react-router"
            found.append({"route": path, "component": comp or Path(lazy).stem, "file": target, "defined_in": f, "kind": kind})
    return found


def next_routes(root: Path) -> list[dict]:
    found = []
    for base in (root / "pages", root / "src" / "pages"):
        for p in sorted(base.rglob("*")) if base.is_dir() else []:
            rel = p.relative_to(base)
            if p.suffix not in EXTS or rel.parts[0] == "api" or p.stem.startswith("_") or re.search(r"\.(test|spec|stories)$", p.stem):
                continue
            parts = list(rel.with_suffix("").parts)
            if parts[-1] == "index":
                parts = parts[:-1]
            found.append({"route": "/" + "/".join(re.sub(r"\[\.{0,3}(\w+)\]", r":\1", x) for x in parts), "component": p.stem,
                          "file": p.resolve(), "defined_in": p, "kind": "next-pages"})
    for base in (root / "app", root / "src" / "app"):
        for p in sorted(base.rglob("page.*")) if base.is_dir() else []:
            if p.suffix not in EXTS:
                continue
            parts = [x for x in p.parent.relative_to(base).parts if not (x.startswith("(") and x.endswith(")"))]
            found.append({"route": "/" + "/".join(re.sub(r"\[\.{0,3}(\w+)\]", r":\1", x) for x in parts), "component": "page",
                          "file": p.resolve(), "defined_in": p, "kind": "next-app"})
    return found


# ---------- API 추출 ----------

def api_uses(files: list[Path]) -> list[dict]:
    uses, seen = [], set()

    def add(kind: str, key: str, raw: str, f: Path) -> None:
        if (kind, key) not in seen:
            seen.add((kind, key))
            uses.append({"kind": kind, "key": key, "raw": raw, "file": f})

    for f in files:
        text = _read(f)
        for m in HTTP_RE.finditer(text):
            method, raw = m.group(1), m.group(3)
            if not method:  # fetch: 옵션의 method, 없으면 GET
                window = text[m.end():m.end() + 300]
                mm = FETCH_METHOD_RE.search(window)
                method = mm.group(1) if mm else "GET"
            path = re.sub(r"\$\{[^}]*\}", "{}", raw)
            path = re.sub(r"^https?://[^/]+", "", path).split("?")[0]
            if path.startswith("/") or path.startswith("{}"):
                path = re.sub(r"^\{\}", "", path) or "/"
                add("rest", routes_mod.normalize(method, path), f"{method.upper()} {raw}", f)
        docs = GQL_RE.findall(text) + [t for t in re.findall(r"`([^`]*)`", text, re.S)
                                        if re.match(r"\s*(query|mutation|subscription)\b[^{]*\{", t)]
        for spec in GQL_IMPORT_RE.findall(text):
            target = (f.parent / spec)
            if target.is_file():
                docs.append(_read(target))
        for doc in docs:
            for op, name, root_field in OP_RE.findall(doc):
                add("graphql", f"{op} {root_field}", f"{op} {name or '(anonymous)'} {{ {root_field} }}", f)
                if name:
                    add("graphql-op", f"{op} {name}", f"{op} {name}", f)
        for name, suffix in HOOK_RE.findall(text):
            op = "mutation" if suffix == "Mutation" else ("subscription" if suffix == "Subscription" else "query")
            add("graphql-op", f"{op} {name}", f"use{name}{suffix}", f)
    return uses


def match(uses: list[dict], inventory: list[list[str]]) -> list[dict]:
    """인벤토리 대상과 대응시킨다. REST는 경로 끝부분 일치(앞쪽 /api 등 접두어 허용), GraphQL은 이름 일치(대소문자 무시)."""
    rest = {}
    named = {}
    for row in inventory:
        if len(row) < 4 or not row[0]:
            continue
        target = row[3].strip("` ")
        if " " not in target:
            continue
        method, rest_part = target.split(" ", 1)
        if method.upper() in ("GET", "POST", "PUT", "PATCH", "DELETE", "ANY"):
            rest.setdefault(routes_mod.normalize(method, rest_part), []).append(row[0])
        else:
            named.setdefault(f"{method.lower()} {rest_part.lower()}", []).append(row[0])
    for u in uses:
        ids: list[str] = []
        if u["kind"] == "rest":
            method, path = u["key"].split(" ", 1)
            for key, rid in rest.items():
                km, kp = key.split(" ", 1)
                if km in (method, "ANY") and (kp == path or path.endswith(kp) and kp != "/" or kp.endswith(path) and path != "/"):
                    ids += rid
        else:
            ids = named.get(u["key"].lower(), [])
        u["ids"] = sorted(set(ids))
    return uses


def deps_of(root: Path) -> set[str]:
    try:
        data = json.loads(_read(root / "package.json") or "{}")
    except json.JSONDecodeError:
        return set()
    return {k for sec in ("dependencies", "devDependencies", "peerDependencies") for k in (data.get(sec) or {})}


def analyze(dest: Path, inventory: list[list[str]]) -> dict:
    """대상 저장소에서 FE 패키지(package.json이 있는 폴더 중 페이지가 발견되는 곳)를 찾아 분석한다."""
    roots = sorted({p.parent for p in walk(dest) if p.name == "package.json"})
    pages, unresolved = [], []
    for root in roots or [dest]:
        alias = aliases(root)
        files = source_files(root, [r for r in roots if r != root and root in r.parents])
        found = react_vue_routes(files, alias) + (next_routes(root) if "next" in deps_of(root) else [])
        for r in found:
            if not r["file"]:
                unresolved.append({"route": r["route"], "component": r["component"],
                                   "defined_in": r["defined_in"].relative_to(dest).as_posix(), "kind": r["kind"]})
                continue
            files_of_page = bundle(r["file"], alias, root)
            uses = match(api_uses(files_of_page), inventory)
            pages.append({
                "route": r["route"] or "/", "kind": r["kind"], "component": r["component"],
                "file": r["file"].relative_to(dest.resolve()).as_posix(),
                "defined_in": r["defined_in"].relative_to(dest).as_posix(),
                "bundle": [p.relative_to(dest.resolve()).as_posix() for p in files_of_page],
                "apis": [{"key": u["key"], "raw": u["raw"], "ids": u["ids"], "file": u["file"].relative_to(dest.resolve()).as_posix()}
                         for u in uses],
            })
    # 같은 파일을 가리키는 중복 라우트 정리(라우트는 모아서 표시)
    merged: dict[str, dict] = {}
    for p in pages:
        if p["file"] in merged:
            if p["route"] not in merged[p["file"]]["route"].split(", "):
                merged[p["file"]]["route"] += f", {p['route']}"
        else:
            merged[p["file"]] = p
    pages = sorted(merged.values(), key=lambda p: p["route"])
    shared: dict[str, int] = {}
    for p in pages:
        for f in p["bundle"]:
            shared[f] = shared.get(f, 0) + 1
    for p in pages:
        p["shared_files"] = [f for f in p["bundle"] if shared[f] > 1]
        for a in p["apis"]:
            a["shared"] = a["file"] in p["shared_files"]  # 여러 페이지가 함께 쓰는 파일을 거친 호출(엮기 판단에서 구분)
    return {"pages": pages, "unresolved_routes": unresolved, "roots": [r.relative_to(dest).as_posix() or "." for r in roots]}


def draft_markdown(result: dict, dock: str, when: str) -> str:
    lines = [f"# 페이지 분석 초안: {dock}", "",
             f"> `ta.py pages`가 {when}에 만든 추정이다. 근거 파일을 열어 확인한 뒤 COVERAGE의 \"Spec 엮기 계획\"에 옮긴다. 다시 실행하면 덮어쓴다.",
             "> 사용 API의 인벤토리 ID가 비어 있으면 인벤토리에 없는 호출(추가 후보)이거나 대응 실패다.", ""]
    lines += ["## 페이지", "", "> \"공통 경유\"는 여러 페이지가 함께 쓰는 파일(인증·레이아웃 등)을 거친 호출이다. 페이지 Spec보다 공통 조작·API 테스트 쪽 후보로 본다.", "",
              "| 페이지(라우트) | 페이지 파일 | 묶음 파일 수(공통) | 페이지 고유 API → 인벤토리 ID | 공통 경유 API | 근거(정의 위치) |", "|---|---|---|---|---|---|"]
    for p in result["pages"]:
        own = "; ".join(f"{a['key']} → {', '.join(a['ids']) or '미대응'}" for a in p["apis"] if not a.get("shared")) or "(없음)"
        via = ", ".join(sorted({i for a in p["apis"] if a.get("shared") for i in (a["ids"] or [a["key"]])})) or "(없음)"
        lines.append(f"| `{p['route']}` | `{p['file']}` | {len(p['bundle'])}({len(p['shared_files'])}) | {own} | {via} | `{p['defined_in']}` ({p['kind']}) |")
    lines += ["", "## 엮기 초안 (COVERAGE \"Spec 엮기 계획\" 표 형식)", "",
              "| 페이지 | 페이지 파일 | 사용 API(인벤토리 ID) | 공통 조작 | Spec 파일 | 상태 |", "|---|---|---|---|---|---|"]
    for p in result["pages"]:
        ids = sorted({i for a in p["apis"] if not a.get("shared") for i in a["ids"]})
        name = re.sub(r"[^A-Za-z0-9]+", "-", p["route"].split(",")[0]).strip("-").lower() or "home"
        lines.append(f"| `{p['route']}` | `{p['file']}` | {', '.join(ids) or '(없음)'} | (판단) | `e2e/{name}.spec.ts` | 제안 |")
    if result["unresolved_routes"]:
        lines += ["", "## 컴포넌트 파일을 찾지 못한 라우트", ""]
        lines += [f"- `{u['route']}` → {u['component']} (`{u['defined_in']}`, {u['kind']})" for u in result["unresolved_routes"]]
    missing = sorted({a["key"] for p in result["pages"] for a in p["apis"] if not a["ids"]})
    if missing:
        lines += ["", "## 인벤토리에 없는 호출(추가 후보 또는 대응 실패)", ""] + [f"- `{k}`" for k in missing]
    return "\n".join(lines) + "\n"
