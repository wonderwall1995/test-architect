# v2 / api-python (유지만, 미지원)

> v1(알파)에서 생성 테스트 언어는 TypeScript 하나다. 이 어댑터는 `ta.py adapt`로 깔 수 없고, 파일과 시험(`tests/v2/`, 개발 저장소)만 유지한다.

pytest + httpx로 REST·GraphQL API를 바깥에서 검증하는 하네스 템플릿. v1 지원.

- 적용(예전 방식, 지금은 미지원): `files/`를 `tests-temp/api/`에, `rules-api.md`를 `tests-temp/.ta/rules/api.md`에 둔다
  - `files/` → 독의 `tests-temp/api/`(이미 있으면 중단, 덮어쓰지 않음)
  - `rules-api.md` → `tests-temp/.ta/rules/api.md`(이미 있으면 건너뜀)
  - manifest.json `adapters`에 기록
- 구성: `pytest.ini`(rootdir 고정), `conftest.py`(api·gql·unique_name·cleanup fixture), `ta_support.py`, `requirements.txt`(독 전용 가상환경), `examples/`(수집되지 않는 예시)
- 표본 값(주소·포트·헤더·계정)을 기본값으로 두지 않는다. 설정은 환경변수로만 받는다.
