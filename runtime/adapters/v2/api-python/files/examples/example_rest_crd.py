"""REST 쓰기 판정 예시: 생성 → 같은 API로 다시 읽기 → 삭제 → 삭제 확인(SPEC §8).

수집되지 않는 예시다(파일명이 test_로 시작하지 않음). P5에서 인벤토리 대상 하나에 맞춰
tests-temp/api/<영역>/test_<대상>.py로 복사해 경로·필드·상태 코드를 실제 계약에 맞춘다.
아래 "<...>" 자리는 대상 API에서 확인한 값으로 바꾼다. 추측으로 채우지 않는다.
"""
import pytest

RESOURCE = "<컬렉션 경로, 예: INVENTORY의 대상>"


@pytest.mark.write
def test_create_read_delete(api, unique_name, cleanup):
    name = unique_name("rest")
    created = api.post(RESOURCE, json={"name": name})
    assert created.status_code == 201, created.text
    item = created.json()
    item_id = item["id"]
    cleanup.add(f"delete {item_id}", lambda: api.delete(f"{RESOURCE}/{item_id}"))

    fetched = api.get(f"{RESOURCE}/{item_id}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == name

    deleted = api.delete(f"{RESOURCE}/{item_id}")
    assert deleted.status_code in (200, 204)
    assert api.get(f"{RESOURCE}/{item_id}").status_code == 404


def test_list_returns_meaningful_data(api):
    resp = api.get(RESOURCE)
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list)  # 계약에 맞는 형태 단언으로 바꾼다. 비어 있음만 확인하는 단언은 쓰지 않는다
