"""GraphQL 판정 예시: 읽기(오류 없음 + 의미 있는 데이터), 쓰기(생성 → 재조회 → 삭제), 오류 경로.

수집되지 않는 예시다. P5에서 스키마의 실제 연산 이름·필드로 바꿔 tests-temp/api/<영역>/test_<연산>.py로 복사한다.
"""
import pytest

LIST = "query { <목록 필드> { id name } }"
CREATE = "mutation($name: String!) { <생성 필드>(name: $name) { id name } }"
GET = "query($id: ID!) { <단건 필드>(id: $id) { id name } }"
DELETE = "mutation($id: ID!) { <삭제 필드>(id: $id) }"


def test_list(gql):
    data = gql.data(LIST)
    assert isinstance(data["<목록 필드>"], list)


@pytest.mark.write
def test_create_read_delete(gql, unique_name, cleanup):
    name = unique_name("gql")
    item = gql.data(CREATE, {"name": name})["<생성 필드>"]
    cleanup.add(f"delete {item['id']}", lambda: gql.execute(DELETE, {"id": item["id"]}))
    assert gql.data(GET, {"id": item["id"]})["<단건 필드>"]["name"] == name
    gql.data(DELETE, {"id": item["id"]})
    assert gql.data(GET, {"id": item["id"]})["<단건 필드>"] is None


def test_unknown_field_is_rejected(gql):
    errors = gql.errors("query { __ta_unknown_field__ }")
    assert errors[0].get("message")
