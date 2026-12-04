"""합성 서버용 생성 테스트 내용(P5에서 에이전트가 examples를 고쳐 만드는 결과를 흉내 낸다).

키: tests-temp/api/ 아래 경로, 값: 파일 내용.
"""
REST = '''import pytest

RESOURCE = "/items"


@pytest.mark.write
def test_create_read_delete(api, unique_name, cleanup):
    name = unique_name("rest")
    created = api.post(RESOURCE, json={"name": name})
    assert created.status_code == 201, created.text
    item_id = created.json()["id"]
    cleanup.add(f"delete {item_id}", lambda: api.delete(f"{RESOURCE}/{item_id}"))
    fetched = api.get(f"{RESOURCE}/{item_id}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == name
    assert api.delete(f"{RESOURCE}/{item_id}").status_code == 204
    assert api.get(f"{RESOURCE}/{item_id}").status_code == 404


def test_rejects_missing_name(api):
    resp = api.post(RESOURCE, json={})
    assert resp.status_code == 400
'''

GRAPHQL = '''import pytest

CREATE = "mutation($name: String!) { createItem(name: $name) { id name } }"
GET = "query($id: ID!) { item(id: $id) { id name } }"
DELETE = "mutation($id: ID!) { deleteItem(id: $id) }"


@pytest.mark.write
def test_create_read_delete(gql, unique_name, cleanup):
    name = unique_name("gql")
    item = gql.data(CREATE, {"name": name})["createItem"]
    cleanup.add("noop", lambda: None)
    assert gql.data(GET, {"id": item["id"]})["item"]["name"] == name
    assert gql.data(DELETE, {"id": item["id"]})["deleteItem"] is True
    assert gql.data(GET, {"id": item["id"]})["item"] is None


def test_list_contains_created(gql, unique_name):
    name = unique_name("list")
    gql.data(CREATE, {"name": name})
    names = [i["name"] for i in gql.data("query { items { id name } }")["items"]]
    assert name in names


def test_unknown_field_is_rejected(gql):
    assert gql.errors("query { __ta_unknown_field__ }")[0]["message"]
'''

FILES = {"items/test_items.py": REST, "graphql/test_items_graphql.py": GRAPHQL}
