"""코드에만 있는 REST 라우트의 정적 추출(inventory 보조). 표준 라이브러리만 사용한다.

- Express(JS/TS): 주석·문자열을 고려한 정규식. 라우터 변수·라우트·.route() 체인·use 마운트·import/export를
  그래프로 엮어 앱(express())에서 전체 경로를 계산한다. 앱에 닿지 않는 라우터는 "마운트 미확인"으로 표시한다.
- FastAPI(Python): ast로 FastAPI()/APIRouter(prefix=)·데코레이터·include_router(prefix=)·import를 해석한다.
- 조건부 마운트·동적 경로·런타임 등록은 정적으로 확정할 수 없다. 결과는 추정이며 비고에 근거 위치를 남긴다.
  감싸는 if 조건(Express 블록·한 줄 if·`cond &&`, FastAPI ast If)은 조건 문구로 함께 기록한다.
- 라우터가 아닌 핸들러를 경로에 거는 마운트(`app.use("/graphql", handler)`)는 메서드 불명(ANY) 행으로 남긴다.
- 인증 추정은 문자열 리터럴을 뺀 코드에서 찾고, 찾은 이름을 근거(auth_by)로 남긴다.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

JS_EXT = (".ts", ".tsx", ".js", ".mjs", ".cjs", ".jsx")
HTTP = ("get", "post", "put", "patch", "delete", "head", "options", "all")
AUTH_HINT = re.compile(r"auth|login_required|jwt|passport|token|current_user|require_?user|is_?authenticated|guard",
                       re.I)
# 라우터 전체·마운트에 거는 미들웨어는 가드 이름일 때만 인증으로 본다(passport.session() 같은 초기화 제외).
AUTH_GUARD = re.compile(r"ensure\w*auth|require\w*(auth|user|login)|is_?authenticated|login_required|"
                        r"\w*guard\b|protect\w*|verify\w*(token|jwt|auth)|current_user|authenticate\w*", re.I)
_IDENT = re.compile(r"[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*")
MAX_FILE = 1_000_000
# 테스트 코드는 자체 앱에 라우터를 다시 마운트하므로 제품 라우트로 세지 않는다.
TEST_PATH = re.compile(r"(^|/)(__tests__|__mocks__|tests?|spec|e2e|cypress)/|\.(test|spec|cy)\.[cm]?[jt]sx?$|"
                       r"(^|/)(test_[^/]*|[^/]*_test|conftest)\.py$")


@dataclass
class Route:
    method: str
    path: str
    file: str
    line: int
    auth: bool = False
    dynamic: bool = False
    auth_by: str = ""
    handler: bool = False  # 라우터가 아닌 핸들러 마운트(메서드 불명)
    conditions: tuple[str, ...] = ()


@dataclass
class Router:
    file: str
    var: str
    is_app: bool = False
    prefix: str = ""  # FastAPI APIRouter(prefix=)
    routes: list[Route] = field(default_factory=list)
    # (prefix, target, line, auth_by, conditions)
    mounts: list[tuple[str, tuple[str, str] | None, int, str, tuple[str, ...]]] = field(default_factory=list)
    guards: list[tuple[int, str]] = field(default_factory=list)  # router.use(가드) 위치와 이름


def join(*parts: str) -> str:
    path = "/" + "/".join(p.strip("/") for p in parts if p and p.strip("/"))
    return re.sub(r"/+", "/", path)


# ---------------------------------------------------------------- Express

def strip_js_comments(text: str) -> str:
    """주석을 같은 길이의 공백으로 바꾼다(줄 번호 유지). 문자열·템플릿 리터럴 안은 건드리지 않는다."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in "'\"`":
            j = i + 1
            while j < n and text[j] != c:
                if text[j] == "\\":
                    j += 1
                elif text[j] == "\n" and c != "`":
                    break
                j += 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append(re.sub(r"[^\n]", " ", text[i:j]))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def skip_parens(text: str, start: int) -> int:
    """text[start] == '(' 부터 짝이 맞는 ')' 다음 위치."""
    depth, i, n = 0, start, len(text)
    while i < n:
        c = text[i]
        if c in "'\"`":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            i = j
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n


def _str_pat(group: int) -> str:
    """따옴표 그룹 번호(group)와 내용 그룹(group+1)을 갖는 문자열 리터럴 패턴."""
    return rf"(['\"`])((?:\\.|(?!\{group}).)*?)\{group}"


_STR = _str_pat(1)
_ROUTER_DEF = re.compile(
    r"(?:export\s+)?(?:const|let|var)\s+(\w+)\s*(?::\s*[\w.<>]+\s*)?=\s*(express\s*\.\s*Router|Router|express)\s*\(")
_IMPORT_DEFAULT = re.compile(r"import\s+(\w+)\s*(?:,\s*\{([^}]*)\})?\s+from\s+['\"]([^'\"]+)['\"]")
_IMPORT_NAMED = re.compile(r"import\s+\{([^}]*)\}\s+from\s+['\"]([^'\"]+)['\"]")
_REQUIRE = re.compile(r"(?:const|let|var)\s+(\w+)\s*=\s*require\s*\(\s*['\"]([^'\"]+)['\"]\s*\)(\s*\.\s*default)?")
_REQUIRE_DESTRUCT = re.compile(r"(?:const|let|var)\s+\{([^}]*)\}\s*=\s*require\s*\(\s*['\"]([^'\"]+)['\"]\s*\)")
_EXPORT_DEFAULT = re.compile(r"(?:export\s+default|module\.exports\s*=)\s*(\w+)\s*;?")
_EXPORT_NAMED = re.compile(r"export\s*\{([^}]*)\}")
_EXPORT_CONST = re.compile(r"export\s+(?:const|let|var)\s+(\w+)\s*(?::[^=]+)?=")
_EXPORTS_PROP = re.compile(r"(?:module\.)?exports\.(\w+)\s*=\s*(\w+)")


def _line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def mask_strings(text: str) -> str:
    """문자열·템플릿 리터럴의 내용을 같은 길이의 공백으로(따옴표는 남김). 괄호 짝 계산·인증 추정용."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in "'\"`":
            j = i + 1
            while j < n and text[j] != c:
                if text[j] == "\\":
                    j += 1
                elif text[j] == "\n" and c != "`":
                    break
                j += 1
            out.append(c + re.sub(r"[^\n]", " ", text[i + 1:j]) + (text[j] if j < n else ""))
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def auth_hint(code: str, pattern: re.Pattern = AUTH_HINT) -> str:
    """문자열을 뺀 코드에서 인증으로 보이는 식별자. 없으면 빈 문자열."""
    for m in _IDENT.finditer(mask_strings(code)):
        if pattern.search(m.group()):
            return m.group()
    return ""


def _open_paren(masked: str, close: int) -> int:
    depth = 0
    for i in range(close, -1, -1):
        if masked[i] == ")":
            depth += 1
        elif masked[i] == "(":
            depth -= 1
            if depth == 0:
                return i
    return -1


_IF_BEFORE = re.compile(r"\bif\s*$")


def conditions_at(text: str, masked: str, pos: int, limit: int = 4) -> tuple[str, ...]:
    """pos를 감싸는 if 조건들(바깥 → 안). 블록 if, 한 줄 if, 같은 줄의 `cond &&`.
    위치는 문자열을 가린 masked로 찾고 문구는 원문 text에서 자른다."""
    found: list[str] = []
    line_start = masked.rfind("\n", 0, pos) + 1
    prefix = masked[line_start:pos]
    m = re.search(r"\bif\s*\((.*)\)\s*$", prefix)
    if m:
        found.append(text[line_start + m.start(1):line_start + m.end(1)].strip())
    else:
        m = re.search(r"([^;{}()]+?)\s*&&\s*$", prefix)
        if m:
            found.append(text[line_start + m.start(1):line_start + m.end(1)].strip())
    depth, i = 0, pos - 1
    while i >= 0 and len(found) < limit:
        c = masked[i]
        if c == "}":
            depth += 1
        elif c == "{":
            if depth == 0:
                j = i - 1
                while j >= 0 and masked[j].isspace():
                    j -= 1
                if j >= 0 and masked[j] == ")":
                    k = _open_paren(masked, j)
                    if k > 0 and _IF_BEFORE.search(masked[max(0, k - 12):k]):
                        found.insert(0, text[k + 1:j].strip())
            else:
                depth -= 1
        i -= 1
    return tuple(" ".join(c.split())[:80] for c in found)


def _resolve_js(root: Path, from_file: str, spec: str, files: set[str]) -> str | None:
    if not spec.startswith("."):
        return None
    base = PurePosixPath(from_file).parent / spec
    parts: list[str] = []
    for p in base.parts:
        if p == "..":
            if parts:
                parts.pop()
        elif p != ".":
            parts.append(p)
    stem = "/".join(parts)
    candidates = [stem] + [stem + e for e in JS_EXT] + [f"{stem}/index{e}" for e in JS_EXT]
    if stem.endswith(".js"):  # TS의 "./x.js" import는 x.ts를 가리킬 수 있다
        candidates += [stem[:-3] + e for e in (".ts", ".tsx")]
    return next((c for c in candidates if c in files), None)


def parse_express_file(root: Path, rel: str, files: set[str]) -> dict:
    raw = (root / rel).read_text(encoding="utf-8", errors="replace")
    text = strip_js_comments(raw)
    masked = mask_strings(text)
    routers: dict[str, Router] = {}
    for m in _ROUTER_DEF.finditer(text):
        is_app = re.sub(r"\s", "", m.group(2)) == "express"
        routers[m.group(1)] = Router(rel, m.group(1), is_app=is_app)

    imports: dict[str, tuple[str, str]] = {}  # 이름 → (파일, export 이름)

    def add_named(names: str, target: str | None) -> None:
        for part in names.split(","):
            part = part.strip()
            if not part or target is None:
                continue
            src, _, alias = part.partition(" as ")
            src, alias = src.strip(), (alias.strip() or src.strip())
            src = src.replace("type ", "").strip()
            imports[alias] = (target, src)

    for m in _IMPORT_DEFAULT.finditer(text):
        target = _resolve_js(root, rel, m.group(3), files)
        if target:
            imports[m.group(1)] = (target, "default")
            if m.group(2):
                add_named(m.group(2), target)
    for m in _IMPORT_NAMED.finditer(text):
        add_named(m.group(1), _resolve_js(root, rel, m.group(2), files))
    for m in _REQUIRE.finditer(text):
        target = _resolve_js(root, rel, m.group(2), files)
        if target:
            imports[m.group(1)] = (target, "default")
    for m in _REQUIRE_DESTRUCT.finditer(text):
        target = _resolve_js(root, rel, m.group(2), files)
        for part in m.group(1).split(","):
            src, _, alias = part.partition(":")
            if target and src.strip():
                imports[(alias.strip() or src.strip())] = (target, src.strip())

    exports: dict[str, str] = {}
    for m in _EXPORT_DEFAULT.finditer(text):
        exports["default"] = m.group(1)
    for m in _EXPORT_NAMED.finditer(text):
        for part in m.group(1).split(","):
            src, _, alias = part.strip().partition(" as ")
            if src.strip():
                exports[(alias.strip() or src.strip())] = src.strip()
    for m in _EXPORT_CONST.finditer(text):
        exports[m.group(1)] = m.group(1)
    for m in _EXPORTS_PROP.finditer(text):
        exports[m.group(1)] = m.group(2)

    def target_of(expr: str) -> tuple[str, str] | None:
        expr = expr.strip()
        if expr in routers:
            return (rel, expr)
        if expr in imports:
            return imports[expr]
        m = re.fullmatch(r"require\s*\(\s*['\"]([^'\"]+)['\"]\s*\)(?:\s*\.\s*(\w+))?", expr)
        if m:
            target = _resolve_js(root, rel, m.group(1), files)
            return (target, m.group(2) or "default") if target else None
        m = re.fullmatch(r"(\w+)\s*\.\s*(\w+)", expr)  # import * as mod / mod.router
        if m and m.group(1) in imports:
            return (imports[m.group(1)][0], m.group(2))
        return None

    names = "|".join(map(re.escape, routers))
    if names:
        verb = "|".join(HTTP)
        for m in re.finditer(rf"\b({names})\s*\.\s*({verb})\s*\(\s*{_str_pat(3)}", text, re.S):
            end = skip_parens(text, text.index("(", m.start(2)))
            args = text[m.end():end]
            dynamic = m.group(3) == "`" and "${" in m.group(4)
            by = auth_hint(args)
            routers[m.group(1)].routes.append(Route(m.group(2).upper(), m.group(4), rel, _line(text, m.start()),
                                                    auth=bool(by), dynamic=dynamic, auth_by=by,
                                                    conditions=conditions_at(text, masked, m.start())))
        for m in re.finditer(rf"\b({names})\s*\.\s*route\s*\(\s*{_str_pat(2)}\s*\)", text, re.S):
            pos = m.end()
            while True:
                c = re.compile(rf"\s*\.\s*({verb})\s*\(").match(text, pos)
                if not c:
                    break
                end = skip_parens(text, c.end() - 1)
                by = auth_hint(text[c.end():end])
                routers[m.group(1)].routes.append(Route(c.group(1).upper(), m.group(3), rel, _line(text, c.start(1)),
                                                        auth=bool(by), auth_by=by,
                                                        conditions=conditions_at(text, masked, m.start())))
                pos = end
        for m in re.finditer(rf"\b({names})\s*\.\s*use\s*\(", text):
            start = m.end() - 1
            end = skip_parens(text, start)
            inner = text[start + 1:end - 1]
            args = _split_args(inner)
            prefix = ""
            if args and re.fullmatch(_STR, args[0].strip(), re.S):
                prefix = re.fullmatch(_STR, args[0].strip(), re.S).group(2)
                args = args[1:]
            router, line, conds = routers[m.group(1)], _line(text, m.start()), conditions_at(text, masked, m.start())
            targets = [t for t in (target_of(a) for a in args) if t]
            guard = next((g for g in (auth_hint(a, AUTH_GUARD) for a in args if not target_of(a)) if g), "")
            if targets:
                for target in targets:
                    router.mounts.append((prefix, target, line, guard, conds))
            elif prefix:
                # 라우터로 확인되지 않는 핸들러를 경로에 건다. resolve에서 메서드 불명 행이 된다.
                router.mounts.append((prefix, None, line, guard, conds))
            elif guard:
                router.guards.append((line, guard))
    return {"routers": routers, "exports": exports}


def _split_args(inner: str) -> list[str]:
    args, depth, cur, i = [], 0, [], 0
    while i < len(inner):
        c = inner[i]
        if c in "'\"`":
            j = i + 1
            while j < len(inner) and inner[j] != c:
                j += 2 if inner[j] == "\\" else 1
            cur.append(inner[i:j + 1])
            i = j + 1
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        if c == "," and depth == 0:
            args.append("".join(cur))
            cur = []
        else:
            cur.append(c)
        i += 1
    if "".join(cur).strip():
        args.append("".join(cur))
    return args


# ---------------------------------------------------------------- FastAPI

def _const_str(node: ast.AST | None) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _kw(call: ast.Call, name: str) -> ast.AST | None:
    return next((k.value for k in call.keywords if k.arg == name), None)


def _callee(call: ast.Call) -> str:
    f = call.func
    return f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")


def _resolve_py(root: Path, rel: str, module: str | None, level: int, files: set[str]) -> list[str]:
    """모듈 이름 → 후보 파일(모듈 파일, 패키지 __init__). 상대·절대 import 모두."""
    mod_parts = (module or "").split(".") if module else []
    bases: list[PurePosixPath] = []
    if level:
        base = PurePosixPath(rel).parent
        for _ in range(level - 1):
            base = base.parent
        bases = [base]
    else:
        here = PurePosixPath(rel).parent
        bases = [PurePosixPath(""), PurePosixPath("src")] + [here.parents[i] for i in range(len(here.parents))] + [here]
    out = []
    for b in bases:
        stem = "/".join([p for p in (str(b) if str(b) != "." else "").split("/") if p] + mod_parts)
        for cand in (f"{stem}.py", f"{stem}/__init__.py" if stem else "__init__.py"):
            if cand in files and cand not in out:
                out.append(cand)
    return out


def parse_fastapi_file(root: Path, rel: str, files: set[str]) -> dict:
    tree = ast.parse((root / rel).read_text(encoding="utf-8", errors="replace"), filename=rel)
    routers: dict[str, Router] = {}
    imports: dict[str, tuple[str, str]] = {}   # 이름 → (파일, 속성) 속성 ""이면 모듈 자체
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                name = alias.asname or alias.name
                # from pkg import mod (모듈) 또는 from pkg.mod import obj
                as_module = _resolve_py(root, rel, ".".join(filter(None, [node.module, alias.name])), node.level, files)
                as_attr = _resolve_py(root, rel, node.module, node.level, files)
                if as_module:
                    imports[name] = (as_module[0], "")
                elif as_attr:
                    imports[name] = (as_attr[0], alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                found = _resolve_py(root, rel, alias.name, 0, files)
                if found:
                    imports[alias.asname or alias.name.split(".")[0]] = (found[0], "")
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            kind = _callee(node.value)
            if kind in {"FastAPI", "APIRouter"}:
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name):
                        routers[tgt.id] = Router(rel, tgt.id, is_app=kind == "FastAPI",
                                                 prefix=_const_str(_kw(node.value, "prefix")) or "")
                        deps = _kw(node.value, "dependencies")
                        guard = auth_hint(ast.unparse(deps)) if deps is not None else ""
                        if guard:
                            routers[tgt.id].guards.append((0, guard))

    def target_of(expr: ast.AST) -> tuple[str, str] | None:
        if isinstance(expr, ast.Name):
            if expr.id in routers:
                return (rel, expr.id)
            if expr.id in imports and imports[expr.id][1]:
                return imports[expr.id]
        if isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name) and expr.value.id in imports:
            file, attr = imports[expr.value.id]
            if not attr:
                return (file, expr.attr)
        return None

    parents: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent

    def py_conditions(node: ast.AST) -> tuple[str, ...]:
        conds, cur = [], node
        while cur in parents:
            par = parents[cur]
            if isinstance(par, ast.If) and cur in par.body:
                conds.insert(0, ast.unparse(par.test))
            elif isinstance(par, ast.If) and cur in par.orelse:
                conds.insert(0, f"not ({ast.unparse(par.test)})")
            cur = par
        return tuple(" ".join(c.split())[:80] for c in conds[-4:])

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            params_auth = any(AUTH_HINT.search(ast.unparse(d)) for d in node.args.defaults + node.args.kw_defaults
                              if d is not None and "Depends" in ast.unparse(d))
            for dec in node.decorator_list:
                if not (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)
                        and isinstance(dec.func.value, ast.Name) and dec.func.value.id in routers):
                    continue
                attr = dec.func.attr
                path = _const_str(dec.args[0]) if dec.args else _const_str(_kw(dec, "path"))
                deps_auth = bool(AUTH_HINT.search(ast.unparse(_kw(dec, "dependencies")))) if _kw(dec, "dependencies") else False
                if attr in HTTP and attr != "all":
                    methods = [attr.upper()]
                elif attr == "api_route":
                    m = _kw(dec, "methods")
                    methods = [e.value.upper() for e in getattr(m, "elts", []) if isinstance(e, ast.Constant)] or ["GET"]
                else:
                    continue
                by = ""
                if deps_auth:
                    by = auth_hint(ast.unparse(_kw(dec, "dependencies")))
                elif params_auth:
                    by = next((auth_hint(ast.unparse(d)) for d in node.args.defaults + node.args.kw_defaults
                               if d is not None and "Depends" in ast.unparse(d) and auth_hint(ast.unparse(d))), "")
                for method in methods:
                    routers[dec.func.value.id].routes.append(
                        Route(method, path if path is not None else "?", rel, dec.lineno,
                              auth=params_auth or deps_auth, dynamic=path is None, auth_by=by,
                              conditions=py_conditions(node)))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and node.func.attr == "include_router" and isinstance(node.func.value, ast.Name) \
                and node.func.value.id in routers and node.args:
            target = target_of(node.args[0])
            if target:
                deps = _kw(node, "dependencies")
                guard = auth_hint(ast.unparse(deps)) if deps is not None else ""
                routers[node.func.value.id].mounts.append(
                    (_const_str(_kw(node, "prefix")) or "", target, node.lineno, guard, py_conditions(node)))
    exports = {name: name for name in routers}
    return {"routers": routers, "exports": exports}


# ---------------------------------------------------------------- 결합

def resolve(parsed: dict[str, dict]) -> tuple[list[dict], list[str]]:
    """앱부터 마운트를 따라 전체 경로를 계산한다."""
    index: dict[tuple[str, str], Router] = {}
    for rel, info in parsed.items():
        for var, router in info["routers"].items():
            index[(rel, var)] = router

    def lookup(target: tuple[str, str]) -> Router | None:
        file, name = target
        info = parsed.get(file)
        if not info:
            return None
        var = info["exports"].get(name, name if name in info["routers"] else None)
        return info["routers"].get(var) if var else None

    results: list[dict] = []
    notes: list[str] = []
    reached: set[tuple[str, str]] = set()

    def guard_before(router: Router, line: int) -> str:
        return next((g for gl, g in router.guards if gl < line), "")

    def entry(r: Route, path: str, mounted: bool, auth_by: str, conds: tuple[str, ...]) -> dict:
        by = r.auth_by or auth_by
        return {"route": r, "path": path, "mounted": mounted, "auth_by": by,
                "auth": bool(r.auth or by), "conditions": conds + r.conditions}

    def walk(router: Router, prefix: str, stack: tuple, auth_by: str, conds: tuple[str, ...]) -> None:
        key = (router.file, router.var)
        if key in stack:
            notes.append(f"순환 마운트: {router.file}:{router.var}")
            return
        reached.add(key)
        base = join(prefix, router.prefix)
        for r in router.routes:
            path = join(base, r.path) if r.path != "?" else base + "/?"
            results.append(entry(r, path, True, auth_by or guard_before(router, r.line), conds))
        for mprefix, target, line, guard, mconds in router.mounts:
            inherited = guard or auth_by or guard_before(router, line)
            child = lookup(target) if target else None
            if child:
                walk(child, join(base, mprefix), stack + (key,), inherited, conds + mconds)
            elif mprefix:
                handler = Route("ANY", mprefix, router.file, line, handler=True)
                results.append(entry(handler, join(base, mprefix), True, inherited, conds + mconds))

    for router in index.values():
        if router.is_app:
            walk(router, "", (), "", ())
    for key, router in index.items():
        if key not in reached:
            for r in router.routes:
                results.append(entry(r, join(router.prefix, r.path), False, guard_before(router, r.line), ()))
    return results, notes


def extract(root: Path, files: list[str]) -> dict:
    file_set = set(files)
    express_files, fastapi_files, errors = {}, {}, []
    for rel in files:
        if TEST_PATH.search(rel):
            continue
        path = root / rel
        try:
            if path.stat().st_size > MAX_FILE or path.is_symlink():
                continue
        except OSError:
            continue
        if rel.endswith(JS_EXT) and not rel.endswith(".d.ts"):
            head = path.read_text(encoding="utf-8", errors="replace")
            if re.search(r"\bexpress\b", head) or re.search(r"\.\s*(get|post|put|patch|delete|use|route)\s*\(", head):
                try:
                    express_files[rel] = parse_express_file(root, rel, file_set)
                except (ValueError, RecursionError) as exc:
                    errors.append({"path": rel, "kind": "error", "items": 0, "error": f"{type(exc).__name__}: {exc}"})
        elif rel.endswith(".py"):
            text = path.read_text(encoding="utf-8", errors="replace")
            if "fastapi" in text.lower() or "APIRouter" in text or "include_router" in text:
                try:
                    fastapi_files[rel] = parse_fastapi_file(root, rel, file_set)
                except (SyntaxError, ValueError, RecursionError) as exc:
                    errors.append({"path": rel, "kind": "error", "items": 0, "error": f"{type(exc).__name__}: {exc}"})
    found: list[dict] = []
    notes: list[str] = []
    for framework, parsed in (("express", express_files), ("fastapi", fastapi_files)):
        parsed = {k: v for k, v in parsed.items() if v["routers"]}
        if not parsed:
            continue
        results, n = resolve(parsed)
        notes += n
        for res in results:
            found.append({"framework": framework, **res})
    return {"routes": found, "errors": errors, "notes": notes}


def normalize(method: str, path: str) -> str:
    """OpenAPI {id}와 Express :id를 같은 키로."""
    p = re.sub(r"\{[^}]+\}|:[A-Za-z_]\w*\??", "{}", path).rstrip("/") or "/"
    return f"{method.upper()} {p}"
