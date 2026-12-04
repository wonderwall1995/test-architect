"""api-blackbox(Python) 공용 도우미. 설정은 환경변수로만 받고 표본 값을 기본값으로 두지 않는다.

환경변수
- TA_API_BASE_URL (필수): 대상 API 기준 주소. 예) 독 안에서 띄운 서버 주소
- TA_API_TOKEN (선택): Authorization: Bearer 토큰. 값은 문서·로그에 남기지 않는다
- TA_API_HEADERS (선택): 추가 헤더 JSON 객체
- TA_API_TIMEOUT (선택): 초 단위 요청 제한 시간, 기본 10
- TA_GRAPHQL_PATH (GraphQL 사용 시 필수): 기준 주소 기준 GraphQL 경로
"""
from __future__ import annotations

import itertools
import json
import os
import re
import time
import uuid
from typing import Any, Callable

import httpx


class ConfigError(Exception):
    pass


def require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ConfigError(f"환경변수 {name}가 필요합니다(기본값 없음). tests-temp/.ta/rules/api.md의 실행 명령을 확인하세요")
    return value


def make_client() -> httpx.Client:
    headers: dict[str, str] = {}
    extra = os.environ.get("TA_API_HEADERS", "").strip()
    if extra:
        try:
            parsed = json.loads(extra)
        except json.JSONDecodeError as exc:
            raise ConfigError(f"TA_API_HEADERS는 JSON 객체여야 합니다: {exc}") from exc
        if not isinstance(parsed, dict):
            raise ConfigError("TA_API_HEADERS는 JSON 객체여야 합니다")
        headers.update({str(k): str(v) for k, v in parsed.items()})
    token = os.environ.get("TA_API_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    timeout = float(os.environ.get("TA_API_TIMEOUT", "10"))
    return httpx.Client(base_url=require_env("TA_API_BASE_URL"), headers=headers, timeout=timeout)


def graphql_path() -> str:
    path = require_env("TA_GRAPHQL_PATH")
    if not (path.startswith("/") or "://" in path) or re.match(r"^[A-Za-z]:", path):
        raise ConfigError(
            f"TA_GRAPHQL_PATH가 URL 경로가 아닙니다: {path!r}. Windows Git Bash는 /로 시작하는 값을 파일 경로로 "
            "바꿀 수 있습니다. MSYS_NO_PATHCONV=1을 함께 지정하세요"
        )
    return path


class GraphQLResponseError(AssertionError):
    pass


class GraphQL:
    """GraphQL 요청 도우미. data()는 오류 없는 응답만, errors()는 오류가 있는 응답만 받아들인다."""

    def __init__(self, client: httpx.Client, path: str) -> None:
        self.client = client
        self.path = path

    def execute(self, query: str, variables: dict[str, Any] | None = None,
                operation_name: str | None = None) -> httpx.Response:
        body: dict[str, Any] = {"query": query}
        if variables is not None:
            body["variables"] = variables
        if operation_name:
            body["operationName"] = operation_name
        return self.client.post(self.path, json=body)

    def data(self, query: str, variables: dict[str, Any] | None = None, **kw: Any) -> dict[str, Any]:
        resp = self.execute(query, variables, **kw)
        payload = _json(resp)
        if resp.status_code != 200 or payload.get("errors"):
            raise GraphQLResponseError(f"GraphQL 오류 응답 {resp.status_code}: {payload.get('errors')}")
        data = payload.get("data")
        if not isinstance(data, dict):
            raise GraphQLResponseError(f"GraphQL data가 객체가 아닙니다: {data!r}")
        return data

    def errors(self, query: str, variables: dict[str, Any] | None = None, **kw: Any) -> list[dict[str, Any]]:
        resp = self.execute(query, variables, **kw)
        errors = _json(resp).get("errors")
        if not errors:
            raise GraphQLResponseError(f"오류를 기대했지만 성공 응답 {resp.status_code}")
        return errors


def _json(resp: httpx.Response) -> dict[str, Any]:
    try:
        payload = resp.json()
    except ValueError as exc:
        raise GraphQLResponseError(f"JSON이 아닌 응답 {resp.status_code}: {resp.text[:200]}") from exc
    if not isinstance(payload, dict):
        raise GraphQLResponseError(f"응답 최상위가 객체가 아닙니다: {payload!r}")
    return payload


RUN_ID = time.strftime("%Y%m%d%H%M%S", time.gmtime()) + "-" + uuid.uuid4().hex[:6]
_counter = itertools.count(1)
NAME_PREFIX = "ta"


def unique(label: str = "item") -> str:
    """이번 실행에서만 쓰는 고유 이름. 정리 시 이 접두어로 내가 만든 것만 지운다."""
    return f"{NAME_PREFIX}-{RUN_ID}-{label}-{next(_counter)}"


def is_mine(name: str) -> bool:
    return isinstance(name, str) and name.startswith(f"{NAME_PREFIX}-{RUN_ID}-")


class Cleanup:
    """만든 자원의 되돌리기 작업을 등록하고 테스트 끝에 역순으로 실행한다. 실패는 숨기지 않는다."""

    def __init__(self) -> None:
        self._actions: list[tuple[str, Callable[[], Any]]] = []

    def add(self, label: str, action: Callable[[], Any]) -> None:
        self._actions.append((label, action))

    def run(self) -> None:
        failures = []
        while self._actions:
            label, action = self._actions.pop()
            try:
                action()
            except Exception as exc:  # noqa: BLE001 - 모든 정리 실패를 모아 보고한다
                failures.append(f"{label}: {exc}")
        if failures:
            raise AssertionError("정리 실패(데이터가 남았을 수 있음): " + "; ".join(failures))
