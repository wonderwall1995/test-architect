"""api-blackbox(Python) 공용 fixture. 설정 누락은 skip이 아니라 오류로 드러낸다."""
from __future__ import annotations

from collections.abc import Iterator

import httpx
import pytest

import ta_support as ts


@pytest.fixture(scope="session")
def api() -> Iterator[httpx.Client]:
    try:
        client = ts.make_client()
    except (ts.ConfigError, ValueError) as exc:
        pytest.fail(str(exc), pytrace=False)
    with client:
        yield client


@pytest.fixture(scope="session")
def gql(api: httpx.Client) -> ts.GraphQL:
    try:
        path = ts.graphql_path()
    except ts.ConfigError as exc:
        pytest.fail(str(exc), pytrace=False)
    return ts.GraphQL(api, path)


@pytest.fixture
def unique_name():
    return ts.unique


@pytest.fixture
def cleanup() -> Iterator[ts.Cleanup]:
    registry = ts.Cleanup()
    yield registry
    registry.run()
