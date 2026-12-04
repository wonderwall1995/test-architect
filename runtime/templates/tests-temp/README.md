# 테스트 안내

> 이 파일은 사람용 테스트 안내다. 구간 4(구현·관문)가 끝날 때 에이전트가 채우고, 승격하면 `tests/README.md`가 된다.
> 에이전트 상태 문서는 `.ta/`에 있다(사람이 읽지 않아도 된다).

## 구성

- `e2e/api/`: API 호출·시드·정리 도우미(단언 없음)와 API 테스트(`*.api.spec.ts`)
- `e2e/common/`: 공통 UI 조작(로그인 등, 단언 없음)과 설정·fixture
- `e2e/*.spec.ts`: 페이지별 Spec. `e2e/api`의 도우미와 `e2e/common`만 import한다
- `gate/`: 구조 관문(인벤토리 ↔ 테스트 연결, 위치, import 규칙)

## 실행

(구간 4에서 채움: 설치, 환경변수, 전체·부분 실행, 관문 실행)

## 테스트 추가 방법

(구간 4에서 채움)

## 기능별 테스트 목록

<!-- ta:tests:start -->
(`python scripts/ta.py report <독>`이 COVERAGE와 테스트 파일에서 채움)
<!-- ta:tests:end -->

## 검증 상태

(검증 단계에서 채움: 검증한 것, 검증하지 못한 것)
