# 어댑터

테스트 하네스 코드 템플릿. `python scripts/ta.py adapt <독> <어댑터>`로 독의 `tests-temp/`에 깐다(덮어쓰지 않음). 목록은 `ta.py adapt <독> --list`.

## v1 (지원)

| 어댑터 | 내용 | 설치 위치 |
|---|---|---|
| [web-ts](web-ts/README.md) | Playwright(TypeScript) 패키지: `e2e/api`(도우미 + API 테스트), `e2e/common`(설정·fixture·공통 UI 조작), `e2e/*.spec.ts`(페이지 Spec), 규칙 초안 `rules/api.md`·`e2e.md` | `tests-temp/` 자체 |
| [gate](gate/README.md) | 구조 관문: 인벤토리 ↔ COVERAGE ↔ 테스트 연결, 위치, 테스트끼리 import 금지 | `tests-temp/gate/` |
| [inventory](inventory/README.md) | 추출 문서(`ta.py inventory`가 사용, adapt 대상 아님) | — |

## v2 (미지원, `v2/`)

README만 있거나 유지만 하는 영역이다. adapt로 깔 수 없다. 이 영역은 어댑터 없이 SPEC 원칙과 계층 판정 규칙으로 다루고, 설계 구간에서 "직접 해야 함"을 알린다.

- `v2/integration`: 서버 내부 통합
- `v2/disposable-db`: 일회용 DB
- `v2/mobile-e2e`, `v2/mobile-whitebox`: 모바일
- `v2/api-python`: Python(pytest·httpx) API 블랙박스. 유지만 하고 시험은 `tests/v2/`에 있다(개발 저장소)

## 어댑터가 지킬 것

- 생성 파일은 모두 대상의 `tests-temp/` 안에 두고, 자기 위치 기준의 상대 경로만 쓴다.
- 대상의 제품 코드·설정·CI를 고치지 않는다. 바깥 참조가 필요하면 manifest의 `external_references`에 기록한다.
- 표본 값(포트·헤더·계정)을 기본값으로 넣지 않는다. 설정은 환경변수로만 받고, 누락은 skip이 아니라 오류로 처리한다.
- 도우미(`e2e/api`, `e2e/common`)에는 단언을 넣지 않는다. Spec은 도우미만 import한다.
