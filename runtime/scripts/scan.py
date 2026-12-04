"""P1 입고 정적 점검: 독의 파일 구성과 매니페스트를 읽어 분류 축(SPEC §4) 판정 초안과 근거를 만든다.

- 실행(설치·빌드·기동)은 하지 않는다. "독 안 실행 가능성"은 항상 "불명"으로 두고 P1 실행 시도로 채운다.
- 비밀값이 들어 있을 수 있는 파일(.env·.npmrc 등)은 열지 않고 존재 여부만 기록한다.
- 결과는 추정이다. 에이전트가 근거 파일을 직접 확인한 뒤 INTAKE.md를 채운다.
Python 표준 라이브러리만 사용한다.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
from pathlib import Path, PurePosixPath

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 이하
    tomllib = None

SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "env", "__pycache__", "build", "dist", ".dart_tool",
    ".next", ".nuxt", "coverage", "tests-temp", ".idea", ".vscode", ".gradle", "Pods", "target",
}
MAX_FILES = 20000
MAX_READ = 1_000_000
SECRET_PATTERNS = (
    ".env", ".env.*", "*.env", ".npmrc", ".yarnrc", ".yarnrc.yml", ".pypirc", "pip.conf", "*.pem", "*.key",
    "*.p12", "*.pfx", "id_rsa*", "id_ed25519*", "credentials*", "*secret*", "service-account*.json",
    "google-services.json", "GoogleService-Info.plist", "*.keystore", "*.jks", "key.properties",
)
MANIFESTS = ("package.json", "pyproject.toml", "requirements.txt", "setup.py", "Pipfile", "pubspec.yaml",
             "go.mod", "pom.xml", "build.gradle", "build.gradle.kts", "Cargo.toml", "Gemfile", "composer.json")
WORKSPACE_FILES = ("pnpm-workspace.yaml", "lerna.json", "nx.json", "turbo.json", "melos.yaml")

REST_SERVER = {"express", "fastify", "koa", "@nestjs/core", "hono", "@hapi/hapi", "restify",
               "fastapi", "flask", "django", "djangorestframework", "starlette", "falcon", "sanic", "aiohttp",
               "shelf", "dart_frog"}
GRAPHQL_SERVER = {"@apollo/server", "apollo-server", "apollo-server-express", "graphql-yoga", "mercurius",
                  "@nestjs/graphql", "type-graphql", "graphql-http", "express-graphql",
                  "strawberry-graphql", "graphene", "ariadne", "graphene-django"}
GRAPHQL_CLIENT = {"@apollo/client", "urql", "graphql-request", "relay-runtime", "gql", "graphql_flutter"}
SPA = {"react", "react-dom", "vue", "svelte", "@angular/core", "solid-js", "preact"}
SSR = {"next", "nuxt", "@remix-run/react", "@sveltejs/kit", "astro", "@builder.io/qwik-city"}
HTTP_CLIENT = {"axios", "ky", "openapi-fetch", "@tanstack/react-query", "swr", "requests", "httpx", "dio", "http"}
DATA = {
    "prisma": "Prisma", "@prisma/client": "Prisma", "typeorm": "TypeORM", "sequelize": "Sequelize",
    "knex": "Knex", "drizzle-orm": "Drizzle", "mongoose": "MongoDB", "mongodb": "MongoDB", "pg": "PostgreSQL",
    "mysql2": "MySQL", "mysql": "MySQL", "redis": "Redis", "ioredis": "Redis",
    "sqlalchemy": "SQLAlchemy", "psycopg": "PostgreSQL", "psycopg2": "PostgreSQL", "psycopg2-binary": "PostgreSQL",
    "asyncpg": "PostgreSQL", "pymongo": "MongoDB", "motor": "MongoDB", "tortoise-orm": "Tortoise", "peewee": "Peewee",
    "django": "Django ORM", "sqflite": "SQLite(모바일)", "drift": "SQLite(모바일)", "hive": "Hive(모바일)",
}
EMBEDDED_DATA = {"sqlite3", "better-sqlite3", "sql.js", "sqflite", "drift", "hive", "aiosqlite"}
AUTH_TOKEN = {"jsonwebtoken", "jose", "passport", "express-session", "cookie-session", "bcrypt", "bcryptjs",
              "pyjwt", "python-jose", "itsdangerous", "flask-login", "django-allauth", "fastapi-users",
              "djangorestframework-simplejwt"}
AUTH_IDP = {"next-auth", "@auth/core", "@okta/okta-auth-js", "auth0", "@auth0/auth0-react", "@auth0/nextjs-auth0",
            "firebase-admin", "firebase", "@clerk/clerk-sdk-node", "@clerk/nextjs", "@supabase/supabase-js",
            "authlib", "msal", "@azure/msal-browser", "firebase_auth", "google_sign_in", "amazon-cognito-identity-js",
            "keycloak-js"}
EXTERNAL = {
    "stripe": "결제(Stripe)", "@stripe/stripe-js": "결제(Stripe)", "braintree": "결제(Braintree)",
    "twilio": "메시지(Twilio)", "@sendgrid/mail": "메일(SendGrid)", "nodemailer": "메일(SMTP)",
    "sendgrid": "메일(SendGrid)", "aws-sdk": "AWS", "boto3": "AWS", "@google-cloud/storage": "스토리지(GCS)",
    "google-cloud-storage": "스토리지(GCS)", "@slack/web-api": "메시지(Slack)", "slack_sdk": "메시지(Slack)",
    "openai": "외부 API(OpenAI)", "@anthropic-ai/sdk": "외부 API(Anthropic)", "anthropic": "외부 API(Anthropic)",
    "firebase_messaging": "푸시(FCM)", "firebase-admin": "Firebase", "firebase": "Firebase",
}
TEST_RUNNERS = {"jest", "vitest", "mocha", "ava", "@playwright/test", "playwright", "cypress", "supertest",
                "pytest", "pytest-asyncio", "hypothesis", "flutter_test", "integration_test", "test", "mockito"}
TEST_FILE_GLOBS = ("*.test.*", "*.spec.*", "test_*.py", "*_test.py", "*_test.dart", "*.cy.*")
CI_GLOBS = (".github/workflows/*", ".gitlab-ci.yml", ".circleci/*", "azure-pipelines.yml", "Jenkinsfile",
            "bitbucket-pipelines.yml")
OTHER_LANG = {"go.mod": "Go", "pom.xml": "Java(Maven)", "build.gradle": "JVM(Gradle)", "build.gradle.kts": "JVM(Gradle)",
              "Cargo.toml": "Rust", "Gemfile": "Ruby", "composer.json": "PHP"}
EXT_LANG = {"Python": (".py",), "TypeScript": (".ts", ".tsx"), "JavaScript": (".js", ".jsx", ".mjs", ".cjs"),
            "Dart": (".dart",), "Go": (".go",), "Java/Kotlin": (".java", ".kt"), "PowerShell": (".ps1",)}
COMPOSE_DB = re.compile(r"image:\s*['\"]?(postgres|mysql|mariadb|mongo|redis)", re.I)
REQ_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
RICH_TESTS = 10


# 이름에 secret·credentials가 들어간 소스 코드(값 파일이 아님). 코드로 읽을 수 있되 리터럴 값을 옮기지 않는다.
CODE_EXT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".py", ".dart", ".go", ".java", ".kt", ".rb", ".php", ".cs")
CODE_NAME_PATTERNS = ("*secret*", "credentials*")


def is_secret_named_code(name: str) -> bool:
    """값 파일 패턴에는 걸리지 않고 secret·credentials 이름 패턴에만 걸리는 소스 코드 파일."""
    lower = name.lower()
    if not lower.endswith(CODE_EXT):
        return False
    value_patterns = [p for p in SECRET_PATTERNS if p not in CODE_NAME_PATTERNS]
    return (any(fnmatch.fnmatch(lower, p) for p in CODE_NAME_PATTERNS)
            and not any(fnmatch.fnmatch(lower, p.lower()) for p in value_patterns))


def is_secret(name: str) -> bool:
    lower = name.lower()
    if lower in {".env.example", ".env.sample", ".env.template"}:
        return True  # 예시 파일도 열지 않는다(존재만 기록)
    if is_secret_named_code(name):
        return False  # secret_named_code로 따로 기록한다
    return any(fnmatch.fnmatch(lower, p.lower()) for p in SECRET_PATTERNS)


def walk(root: Path) -> tuple[list[str], bool]:
    files: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        rel_dir = Path(dirpath).relative_to(root)
        for name in sorted(filenames):
            files.append((rel_dir / name).as_posix() if str(rel_dir) != "." else name)
            if len(files) >= MAX_FILES:
                return files, True
    return files, False


def read_text(root: Path, rel: str) -> str | None:
    if is_secret(PurePosixPath(rel).name):
        return None  # 비밀 후보는 열지 않는다
    path = root / rel
    try:
        if path.is_symlink() or path.stat().st_size > MAX_READ:
            return None
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def deps_of(root: Path, pkg: str, files: set[str]) -> tuple[set[str], list[str], dict]:
    """패키지 폴더의 의존 이름(소문자)과 근거 파일, 부가 정보."""
    def p(name: str) -> str:
        return name if pkg == "." else f"{pkg}/{name}"

    deps: set[str] = set()
    evidence: list[str] = []
    info: dict = {}
    if p("package.json") in files:
        text = read_text(root, p("package.json"))
        try:
            data = json.loads(text or "{}")
        except json.JSONDecodeError:
            data = {}
            info["errors"] = [f"{p('package.json')} 해석 실패"]
        runtime_deps: set[str] = set()
        for key in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
            if isinstance(data.get(key), dict):
                deps |= {k.lower() for k in data[key]}
                if key != "devDependencies":
                    runtime_deps |= {k.lower() for k in data[key]}
                for k, v in data[key].items():
                    if isinstance(v, str) and (v.startswith(("git+", "git:", "github:")) or "ssh://" in v):
                        info.setdefault("git_deps", []).append(k)
        dev_only = sorted(deps - runtime_deps)
        if dev_only:
            info["dev_only"] = dev_only
        if data.get("workspaces"):
            info["workspaces"] = True
        evidence.append(p("package.json"))
    if p("pyproject.toml") in files and tomllib:
        text = read_text(root, p("pyproject.toml")) or ""
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError:
            data = {}
            info.setdefault("errors", []).append(f"{p('pyproject.toml')} 해석 실패")
        proj = data.get("project", {})
        names = list(proj.get("dependencies", []))
        for group in proj.get("optional-dependencies", {}).values():
            names += list(group)
        for group in data.get("dependency-groups", {}).values():
            names += [g for g in group if isinstance(g, str)]
        poetry = data.get("tool", {}).get("poetry", {})
        names += list(poetry.get("dependencies", {}).keys())
        for group in poetry.get("group", {}).values():
            names += list(group.get("dependencies", {}).keys())
        for n in names:
            m = REQ_NAME.match(str(n))
            if m and m.group(1).lower() != "python":
                deps.add(m.group(1).lower())
        evidence.append(p("pyproject.toml"))
    for req in sorted(f for f in files if PurePosixPath(f).parent.as_posix() == (pkg if pkg != "." else ".")
                      and fnmatch.fnmatch(PurePosixPath(f).name, "requirements*.txt")):
        for line in (read_text(root, req) or "").splitlines():
            line = line.strip()
            if line.startswith(("-i", "--index-url", "--extra-index-url")):
                info["private_index"] = True
            elif line.startswith(("git+", "-e git+")):
                info.setdefault("git_deps", []).append(line.split("#egg=")[-1][:60])
            elif line and not line.startswith(("#", "-")):
                m = REQ_NAME.match(line)
                if m:
                    deps.add(m.group(1).lower())
        evidence.append(req)
    if p("pubspec.yaml") in files:
        text = read_text(root, p("pubspec.yaml")) or ""
        section = None
        for line in text.splitlines():
            if re.match(r"^\S", line):
                section = line.split(":")[0].strip()
                continue
            m = re.match(r"^  ([A-Za-z0-9_]+):", line)
            if m and section in {"dependencies", "dev_dependencies"}:
                deps.add(m.group(1).lower())
            if section in {"dependencies", "dev_dependencies"} and re.match(r"^\s+(git|hosted):", line):
                info["private_index"] = True
        if re.search(r"^\s+sdk:\s*flutter", text, re.M):
            info["flutter"] = True
        evidence.append(p("pubspec.yaml"))
    return deps, evidence, info


_GQL_NOISE = re.compile(r'"""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"|#[^\n]*')
_GQL_DEF = {"type", "interface", "input", "enum", "union", "scalar", "directive", "schema", "extend"}


def graphql_kind(root: Path, rel: str) -> str:
    """GraphQL 파일이 타입 정의(SDL)인지 연산 문서인지. 첫 단어로 판단한다."""
    text = _GQL_NOISE.sub(" ", read_text(root, rel) or "")
    m = re.search(r"[_A-Za-z{][_0-9A-Za-z]*", text)
    return "sdl" if m and m.group() in _GQL_DEF else "operations"


def axis(value: str, evidence: list[str] | None = None) -> dict:
    return {"value": value, "evidence": evidence or []}


def under(pkg: str, rel: str) -> bool:
    return pkg == "." or rel == pkg or rel.startswith(pkg + "/")


def classify(root: Path, pkg: str, pkg_files: list[str], all_files: set[str]) -> dict:
    deps, dep_evidence, info = deps_of(root, pkg, all_files)
    names = {PurePosixPath(f).name for f in pkg_files}
    found = lambda group: sorted(deps & group)  # noqa: E731

    # 언어·런타임
    langs = []
    if "package.json" in names:
        ts = "typescript" in deps or any(f.endswith((".ts", ".tsx")) for f in pkg_files) or "tsconfig.json" in names
        langs.append("TypeScript(Node)" if ts else "JavaScript(Node)")
    if names & {"pyproject.toml", "setup.py", "Pipfile"} or any(fnmatch.fnmatch(n, "requirements*.txt") for n in names):
        langs.append("Python")
    if "pubspec.yaml" in names:
        langs.append("Dart(Flutter)" if info.get("flutter") else "Dart")
    langs += [lang for m, lang in OTHER_LANG.items() if m in names]
    if langs:
        language = axis(" + ".join(langs), dep_evidence)
    else:
        counts = {lang: sum(f.endswith(exts) for f in pkg_files) for lang, exts in EXT_LANG.items()}
        guess = sorted(((n, lang) for lang, n in counts.items() if n), reverse=True)
        language = axis(
            "추정(매니페스트 없음): " + ", ".join(f"{lang} 파일 {n}개" for n, lang in guess[:3]) if guess
            else "불명(매니페스트·소스 파일 없음)"
        )

    # API 형식
    openapi = [f for f in pkg_files if re.search(r"(^|/)(openapi|swagger)[^/]*\.(ya?ml|json)$", f, re.I)]
    gql_files = [f for f in pkg_files if f.endswith((".graphql", ".gql", ".graphqls"))]
    sdl = [f for f in gql_files if graphql_kind(root, f) == "sdl"]
    gql_docs = [f for f in gql_files if f not in sdl]
    proto = [f for f in pkg_files if f.endswith(".proto")]
    # 서버 프레임워크가 devDependencies에만 있으면(테스트·개발 서버용) 서버 API 판정 근거로 쓰지 않는다.
    dev_only = set(info.get("dev_only", []))
    dev_servers = sorted((deps & (REST_SERVER | GRAPHQL_SERVER)) & dev_only)
    rest = sorted((deps & REST_SERVER) - dev_only)
    gql_srv = sorted((deps & GRAPHQL_SERVER) - dev_only)
    gql_cli = found(GRAPHQL_CLIENT)
    formats, api_ev = [], []
    if rest:
        formats.append("REST(OpenAPI 있음)" if openapi else "REST(OpenAPI 없음)")
        api_ev += [f"의존: {', '.join(rest)}"] + openapi[:5]
    elif openapi:
        formats.append("REST(OpenAPI 파일만, 서버 미확인)")
        api_ev += openapi[:5]
    if gql_srv:
        formats.append("GraphQL(SDL 파일)" if sdl else "GraphQL(코드 우선)")
        api_ev += [f"의존: {', '.join(gql_srv)}"] + sdl[:5]
    elif sdl:
        formats.append("GraphQL(SDL 파일, 서버 미확인)")
        api_ev += sdl[:5]
    elif gql_cli or gql_docs:
        formats.append("GraphQL(클라이언트 문서·원격 스키마)")
        api_ev += [f"의존: {', '.join(gql_cli)}"] * bool(gql_cli) + gql_docs[:5]
    if proto or "@grpc/grpc-js" in deps or "grpcio" in deps:
        formats.append("기타: gRPC(미지원)")
        api_ev += proto[:5]
    if dev_servers:
        api_ev.append(f"devDependencies에만 있음(서버 판정 제외, 용도 확인): {', '.join(dev_servers)}")
    api = axis(" + ".join(formats) if formats else "없음(API 정의 미발견)", api_ev)

    # UI
    flutter = bool(info.get("flutter"))
    ui_vals, ui_ev = [], []
    if found(SSR):
        ui_vals.append("SSR")
        ui_ev.append(f"의존: {', '.join(found(SSR))}")
    elif found(SPA):
        ui_vals.append("SPA")
        ui_ev.append(f"의존: {', '.join(found(SPA))}")
    if flutter:
        ui_vals.append("모바일 앱(Flutter)")
        ui_ev.append(f"{pkg}/pubspec.yaml: sdk flutter" if pkg != "." else "pubspec.yaml: sdk flutter")
    if "react-native" in deps:
        ui_vals.append("모바일 앱(React Native)")
        ui_ev.append("의존: react-native")
    ui = axis(" + ".join(ui_vals) if ui_vals else "없음", ui_ev)

    # 소유 표면
    server = bool(rest or gql_srv)
    client = bool(ui_vals)
    consumes = sorted(deps & (HTTP_CLIENT | GRAPHQL_CLIENT))
    if found(SSR) and not server:
        surface = axis("UI(SSR). 프레임워크 API 라우트 소유 여부 확인 필요"
                       + (f", 외부 API 소비: {', '.join(consumes)}" if consumes else ""), ui_ev)
    elif server and client:
        surface = axis("둘 다(서버 API + UI)", api_ev[:2] + ui_ev[:1])
    elif server:
        surface = axis("서버 API 소유", api_ev[:3])
    elif client:
        surface = axis("클라이언트 전용(외부 API 소비)" if consumes else "클라이언트 전용",
                       ui_ev + ([f"API 클라이언트: {', '.join(consumes)}"] if consumes else []))
    elif openapi or sdl:
        surface = axis("서버 API 소유 후보(API 정의 파일 있음, 서버 프레임워크 미확인). 기동 시도로 확인",
                       (openapi + sdl)[:5])
    elif pkg == "." and (info.get("workspaces") or names & set(WORKSPACE_FILES)):
        surface = axis("모노레포 루트(워크스페이스·공용 도구 설정). 소유 표면은 하위 패키지별 판정을 본다",
                       dep_evidence + sorted(names & set(WORKSPACE_FILES)))
    elif langs:
        surface = axis("라이브러리 또는 불명(서버·UI 미발견)", dep_evidence
                       + ([f"devDependencies에만 있음: {', '.join(dev_servers)}"] if dev_servers else []))
    else:
        surface = axis("없음")

    # 데이터 저장소
    data_hits = sorted({DATA[d] for d in deps if d in DATA})
    compose = [f for f in pkg_files if re.search(r"(^|/)(docker-)?compose[^/]*\.ya?ml$", f)]
    compose_db = []
    for f in compose:
        compose_db += [m.lower() for m in COMPOSE_DB.findall(read_text(root, f) or "")]
    migrations = sorted({f.split("/migrations/")[0] + "/migrations" for f in pkg_files if "/migrations/" in "/" + f})
    prisma = [f for f in pkg_files if f.endswith("schema.prisma")]
    embedded = found(EMBEDDED_DATA) or [f for f in pkg_files if f.endswith((".sqlite", ".sqlite3", ".db"))]
    data_ev = [f"의존: {', '.join(data_hits)}"] * bool(data_hits) + compose[:3] + prisma[:2] + migrations[:3]
    if not data_hits and not compose_db and not embedded:
        data = axis("없음(저장소 의존 미발견)")
    elif embedded and not compose_db:
        data = axis("일회용 가능 후보(내장 DB: " + ", ".join(map(str, embedded[:3])) + ")", data_ev)
    elif compose_db:
        data = axis(f"일회용 가능 후보(컨테이너 정의: {', '.join(sorted(set(compose_db)))}). 실행으로 확인", data_ev)
    else:
        data = axis(f"사용({', '.join(data_hits)}). 일회용 기동 수단 미발견 → 공유 외부 DB 여부 확인 필요", data_ev)

    # 인증
    idp, token = found(AUTH_IDP), found(AUTH_TOKEN)
    if idp:
        auth = axis("외부 IdP" + (" + 토큰·세션" if token else ""), [f"의존: {', '.join(idp + token)}"])
    elif token:
        auth = axis("토큰·세션·쿠키", [f"의존: {', '.join(token)}"])
    else:
        auth = axis("없음 또는 불명(인증 라이브러리 미발견)")

    # 외부 의존
    ext = sorted({f"{EXTERNAL[d]}: {d}" for d in deps if d in EXTERNAL})
    external = axis(", ".join(ext) if ext else "미발견", [f"의존: {', '.join(d for d in sorted(deps) if d in EXTERNAL)}"] if ext else [])

    # 기존 테스트
    test_files = [f for f in pkg_files if any(fnmatch.fnmatch(PurePosixPath(f).name, g) for g in TEST_FILE_GLOBS)
                  or re.match(r"^(.*/)?(test|integration_test)/.*\.dart$", f)]
    runners = found(TEST_RUNNERS)
    if flutter and "flutter_test" in deps:
        runners = sorted(set(runners) | {"flutter_test"})
    if "pytest.ini" in names or "conftest.py" in names:
        runners = sorted(set(runners) | {"pytest"})
    level = "없음" if not test_files else ("풍부" if len(test_files) >= RICH_TESTS else "일부")
    tests_dir = "tests" if pkg == "." else f"{pkg}/tests"
    has_tests_dir = any(f.startswith(tests_dir + "/") for f in pkg_files)
    existing = axis(
        f"{level}(테스트 파일 {len(test_files)}개" + (f", 러너 {', '.join(runners)}" if runners else "") + ")"
        + (f"; {tests_dir}/ 있음" if has_tests_dir else ""),
        test_files[:5] + ([f"{tests_dir}/ 있음(승격 시 합치기·다른 이름 선택 필요)"] if has_tests_dir else []),
    )

    # 실행 가능성(정적 단서만)
    hints = []
    if info.get("private_index"):
        hints.append("사설 패키지 저장소 설정")
    if info.get("git_deps"):
        hints.append(f"Git 의존: {', '.join(info['git_deps'][:3])}")
    run = axis("불명(P1 실행 시도 필요)" + (f". 정적 단서: {'; '.join(hints)}" if hints else ""), [])

    result = {
        "path": pkg,
        "axes": {
            "저장소 형태": None,  # 상위에서 채운다
            "소유 표면": surface,
            "API 형식": api,
            "언어·런타임": language,
            "데이터 저장소": data,
            "인증": auth,
            "UI": ui,
            "외부 의존": external,
            "기존 테스트": existing,
            "독 안 실행 가능성": run,
        },
    }
    if flutter:
        dart = [f for f in pkg_files if f.endswith(".dart") and "/lib/" in "/" + f]
        semantics = [f for f in dart if "Semantics(" in (read_text(root, f) or "")]
        result["mobile"] = {
            "semantics_files": len(semantics),
            "dart_files": len(dart),
            "note": "Semantics 라벨이 없는 화면은 Maestro로 찾기 어렵다. 에뮬레이터 사용 가능 여부는 실행으로 확인",
        }
    if info.get("errors"):
        result["errors"] = info["errors"]
    return result


def scan(root: Path) -> dict:
    files, truncated = walk(root)
    file_set = set(files)
    secrets = [f for f in files if is_secret(PurePosixPath(f).name)]
    secret_code = [f for f in files if is_secret_named_code(PurePosixPath(f).name)]
    manifest_dirs = sorted({PurePosixPath(f).parent.as_posix() for f in files if PurePosixPath(f).name in MANIFESTS
                            or fnmatch.fnmatch(PurePosixPath(f).name, "requirements*.txt")})
    workspace = [f for f in WORKSPACE_FILES if f in file_set]
    root_info = deps_of(root, ".", file_set)[2] if "." in manifest_dirs else {}
    if root_info.get("workspaces"):
        workspace.append("package.json workspaces")
    sub = [d for d in manifest_dirs if d != "."]
    monorepo = bool(workspace) or len(sub) >= 2
    pkgs = manifest_dirs or ["."]
    if monorepo and "." in pkgs and len(pkgs) > 1:
        pkgs = ["."] + sub  # 루트(도구·워크스페이스)도 함께 판정

    def owned(pkg: str, f: str) -> bool:
        if not under(pkg, f):
            return False
        deeper = [d for d in pkgs if d != pkg and under(pkg, d) and d != "."]
        return not any(under(d, f) for d in deeper)

    packages = []
    for pkg in pkgs:
        res = classify(root, pkg, [f for f in files if owned(pkg, f)], file_set)
        shape = "모노레포" if monorepo else "단일"
        res["axes"]["저장소 형태"] = axis(
            f"{shape}" + (f"(패키지 {len(pkgs)}개)" if monorepo else ""),
            workspace + [f"{d}/" for d in sub[:8]] if monorepo else [m for m in manifest_dirs[:1]],
        )
        packages.append(res)

    ci = [f for f in files if any(fnmatch.fnmatch(f, g) for g in CI_GLOBS)]
    return {
        "schema_version": 1,
        "kind": "static-scan",
        "note": "정적 추정이다. 근거 파일을 확인해 INTAKE.md를 채우고, 실행 축은 실제 시도 결과로 판정한다.",
        "files_scanned": len(files),
        "truncated": truncated,
        "monorepo": monorepo,
        "packages": packages,
        "ci": ci[:10],
        "secret_files_present": secrets,
        "secret_named_code": secret_code,
        "secret_rule": "secret_files_present는 열지 않고 존재만 기록한다(예시 파일 포함). secret_named_code는 이름만 "
                       "걸린 소스 코드라 동작 확인을 위해 읽을 수 있으나 리터럴 비밀값은 옮기지 않는다.",
    }
