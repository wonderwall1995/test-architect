"""SPEC §11 합성 표본. 각 표본은 분류 축(SPEC §4)의 대표 조합 하나를 맡는다.

파일 내용은 판정에 필요한 최소한이며 실제 서비스·계정·비밀값을 담지 않는다.
expect는 축 이름 → 판정 문자열에 들어 있어야 할 조각(모두 포함돼야 함).
"""
from __future__ import annotations

import json


def pkg(deps: dict | None = None, dev: dict | None = None, **extra) -> str:
    data = {"name": "sample", "version": "0.0.0", "dependencies": deps or {}, "devDependencies": dev or {}}
    data.update(extra)
    return json.dumps(data, indent=2) + "\n"


SAMPLES: dict[str, dict] = {
    "rest-db-ts": {
        "files": {
            "package.json": pkg({"express": "^4", "@prisma/client": "^5", "jsonwebtoken": "^9", "stripe": "^14"},
                                {"typescript": "^5", "prisma": "^5"}),
            "tsconfig.json": "{}\n",
            "src/server.ts": "import express from 'express';\nexport const app = express();\n",
            "prisma/schema.prisma": "datasource db { provider = \"postgresql\" url = env(\"DATABASE_URL\") }\n",
            "docker-compose.yml": "services:\n  db:\n    image: postgres:16\n",
            "openapi.yaml": "openapi: 3.0.0\ninfo: {title: sample, version: '1'}\npaths: {}\n",
        },
        "expect": {
            "저장소 형태": ["단일"],
            "소유 표면": ["서버 API 소유"],
            "API 형식": ["REST(OpenAPI 있음)"],
            "언어·런타임": ["TypeScript(Node)"],
            "데이터 저장소": ["일회용 가능 후보", "postgres"],
            "인증": ["토큰·세션"],
            "UI": ["없음"],
            "외부 의존": ["Stripe"],
            "기존 테스트": ["없음"],
            "독 안 실행 가능성": ["불명"],
        },
    },
    "graphql-py": {
        "files": {
            "pyproject.toml": (
                "[project]\nname = \"sample\"\nversion = \"0\"\n"
                "dependencies = [\"strawberry-graphql>=0.200\", \"starlette\", \"sqlalchemy>=2\", \"aiosqlite\"]\n"
                "[project.optional-dependencies]\ndev = [\"pytest\"]\n"
            ),
            "app/schema.py": "import strawberry\n",
        },
        "expect": {
            "API 형식": ["GraphQL(코드 우선)", "REST(OpenAPI 없음)"],
            "언어·런타임": ["Python"],
            "데이터 저장소": ["일회용 가능 후보", "aiosqlite"],
            "소유 표면": ["서버 API 소유"],
            "인증": ["없음 또는 불명"],
            "기존 테스트": ["없음", "pytest"],
        },
    },
    "spa-client": {
        "files": {
            "package.json": pkg({"react": "^18", "react-dom": "^18", "axios": "^1", "@auth0/auth0-react": "^2"},
                                {"vite": "^5", "typescript": "^5"}),
            "src/App.tsx": "export function App() { return null; }\n",
        },
        "expect": {
            "소유 표면": ["클라이언트 전용(외부 API 소비)"],
            "UI": ["SPA"],
            "API 형식": ["없음"],
            "인증": ["외부 IdP"],
            "데이터 저장소": ["없음"],
        },
    },
    "rich-tests": {
        "files": dict(
            {
                "package.json": pkg({"fastify": "^4"}, {"vitest": "^1", "@playwright/test": "^1"}),
                ".github/workflows/ci.yml": "on: push\njobs: {}\n",
            },
            **{f"src/mod{i}.test.js": "import { test } from 'vitest';\n" for i in range(12)},
        ),
        "expect": {
            "기존 테스트": ["풍부", "테스트 파일 12개", "vitest", "@playwright/test"],
            "언어·런타임": ["JavaScript(Node)"],
            "API 형식": ["REST(OpenAPI 없음)"],
        },
        "ci": True,
    },
    "blocked": {
        "files": {
            "requirements.txt": "--index-url https://packages.example.invalid/simple\nflask\npsycopg2-binary\n"
                                "git+https://git.example.invalid/org/private-lib.git#egg=private-lib\n",
            "app.py": "from flask import Flask\napp = Flask(__name__)\n",
            ".env": "SENTINEL_DO_NOT_READ=1\n",
            ".npmrc": "SENTINEL_DO_NOT_READ=1\n",
        },
        "expect": {
            "API 형식": ["REST(OpenAPI 없음)"],
            "데이터 저장소": ["PostgreSQL", "공유 외부 DB 여부 확인"],
            "독 안 실행 가능성": ["불명", "사설 패키지 저장소", "Git 의존"],
        },
        "secrets": [".env", ".npmrc"],
    },
    "flutter-app": {
        "files": {
            "pubspec.yaml": (
                "name: sample\nenvironment:\n  sdk: '>=3.0.0 <4.0.0'\n"
                "dependencies:\n  flutter:\n    sdk: flutter\n  dio: ^5.0.0\n  firebase_auth: ^4.0.0\n"
                "dev_dependencies:\n  flutter_test:\n    sdk: flutter\n"
            ),
            "lib/main.dart": "void main() {}\n",
            "lib/login.dart": "Widget build() => Semantics(label: 'login', child: x);\n",
            "test/widget_test.dart": "void main() {}\n",
        },
        "expect": {
            "언어·런타임": ["Dart(Flutter)"],
            "UI": ["모바일 앱(Flutter)"],
            "소유 표면": ["클라이언트 전용(외부 API 소비)"],
            "인증": ["외부 IdP"],
            "기존 테스트": ["일부", "flutter_test"],
        },
        "mobile": {"semantics_files": 1, "dart_files": 2},
    },
    "existing-tests-dir": {
        "files": {
            "pyproject.toml": "[project]\nname = \"s\"\nversion = \"0\"\ndependencies = [\"fastapi\"]\n",
            "main.py": "from fastapi import FastAPI\napp = FastAPI()\n",
            "tests/conftest.py": "\n",
            "tests/test_main.py": "def test_ok():\n    assert True\n",
        },
        "expect": {
            "기존 테스트": ["일부", "pytest", "tests/ 있음"],
            "API 형식": ["REST(OpenAPI 없음)"],
        },
    },
    "monorepo": {
        "files": {
            "package.json": pkg(dev={"turbo": "^2"}, workspaces=["apps/*"]),
            "apps/api/package.json": pkg({"@apollo/server": "^4", "graphql": "^16", "pg": "^8"}),
            "apps/api/schema.graphql": "type Query { ok: Boolean }\n",
            "apps/web/package.json": pkg({"next": "^14", "react": "^18", "@apollo/client": "^3"}),
        },
        "monorepo": True,
        "packages": {
            "apps/api": {"API 형식": ["GraphQL(SDL 파일)"], "소유 표면": ["서버 API 소유"],
                         "데이터 저장소": ["PostgreSQL"]},
            "apps/web": {"UI": ["SSR"], "API 형식": ["GraphQL(클라이언트"], "소유 표면": ["UI(SSR)", "@apollo/client"]},
        },
    },
    "schema-first": {
        "files": {
            "requirements.txt": "uvicorn\n",
            "server.py": "# custom ASGI app\n",
            "schema/schema.graphql": '"""doc"""\n# type Fake\ntype Query { ok: Boolean }\n',
            "client/ops.graphql": "query Ok { ok }\n",
        },
        "expect": {
            "API 형식": ["GraphQL(SDL 파일, 서버 미확인)"],
            "소유 표면": ["서버 API 소유 후보"],
        },
    },
    "client-docs": {
        "files": {
            "package.json": pkg({"vue": "^3", "graphql-request": "^6"}),
            "src/queries.graphql": "# comment type X\nquery Me { me { id } }\n",
        },
        "expect": {
            "API 형식": ["GraphQL(클라이언트 문서·원격 스키마)"],
            "소유 표면": ["클라이언트 전용(외부 API 소비)"],
        },
    },
    "grpc": {
        "files": {
            "go.mod": "module example.invalid/sample\n\ngo 1.22\n",
            "api/service.proto": "syntax = \"proto3\";\n",
        },
        "expect": {
            "API 형식": ["gRPC(미지원)"],
            "언어·런타임": ["Go"],
        },
    },
}
