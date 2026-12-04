# API 블랙박스 작성 규칙 (Python: pytest·httpx)

> `ta.py adapt`가 만든 초안이다. P2 결정(SPEC.md D-번호)에 맞춰 고치고, 확정 전 내용은 "제안"으로 둔다. 공통 규칙은 [README.md](README.md).

## 판정 기준

- 읽기: 상태 코드 + 계약에 맞는 형태 + 의미 있는 값. "200이다"만 보는 단언은 쓰지 않는다.
- 쓰기: 생성 → 같은 API로 다시 읽기 → 삭제 → 삭제 확인. `@pytest.mark.write`를 붙이고 `cleanup.add`로 되돌리기를 먼저 등록한다.
- 단일 설정값: 바꾸기 → 확인 → 원래 값 복원(복원도 cleanup에 등록).
- GraphQL: `gql.data()`는 errors가 없는 응답만 통과시킨다. 오류 경로는 `gql.errors()`로 기대한다.

## 폴더·이름

- `tests-temp/api/<영역>/test_<대상>.py`. 영역·대상 이름은 INVENTORY.md와 같게 한다.
- 테스트 함수 이름은 판정 기준을 드러낸다(`test_create_read_delete`, `test_rejects_missing_field`).
- `examples/`는 수집되지 않는 예시다. 복사해서 고치고 원본은 남긴다.

## 시드·정리·쓰기 안전

- 이름은 `unique_name()`(이번 실행 접두어)으로 만든다. 정리할 때는 이 접두어로 내가 만든 것만 지운다.
- 되돌릴 경로(삭제 API 등)가 없으면 공유 환경에서 쓰기 테스트를 만들지 않고 COVERAGE에 차단으로 둔다.
- 결제·메시지 등 외부 발신 연산은 실행하지 않는다.

## 설정

- 환경변수만 쓴다: `TA_API_BASE_URL`(필수), `TA_GRAPHQL_PATH`(GraphQL), `TA_API_TOKEN`, `TA_API_HEADERS`, `TA_API_TIMEOUT`.
- 설정이 없으면 테스트는 skip이 아니라 오류가 난다. 토큰 값은 문서·로그에 쓰지 않는다.

## 실행 명령 (독 루트에서)

```text
uv venv tests-temp/api/.venv
uv pip install --python tests-temp/api/.venv -r tests-temp/api/requirements.txt
TA_API_BASE_URL=<주소> tests-temp/api/.venv/<bin|Scripts>/python -m pytest tests-temp/api
```

- 빠른 루프: 파일·`-k`로 좁힌다. 공유 환경 읽기만: `-m "not write"`.
- `--durations=10`이 실행 시간을 보여 준다. COVERAGE 실행 시간 기록에 옮긴다.

## 함정

- Windows Git Bash는 `TA_GRAPHQL_PATH=/graphql`을 `C:/Program Files/Git/graphql`처럼 바꾼다. `MSYS_NO_PATHCONV=1`을 함께 준다(도우미가 이 경우 설정 오류로 알린다).

- 대상 저장소의 pytest 설정·conftest가 섞이지 않게 항상 `tests-temp/api` 경로를 인자로 준다(이 폴더의 pytest.ini가 rootdir).
- 예시의 `<...>` 자리를 추측으로 채우지 않는다. 스키마·라우트에서 확인한다.
