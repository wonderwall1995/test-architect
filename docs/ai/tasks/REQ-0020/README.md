# REQ-0020: 페이지 분석

- 상태: 완료
- 목표: FE 라우트 → 페이지 컴포넌트 → import 묶음 → 사용하는 API(REST·GraphQL) → 인벤토리 ID를 정적으로 대응시켜 구간 3의 Spec 엮기 판단 자료(pages.json·PAGES.draft.md·엮기 초안)를 만든다

## 완료 조건

- [x] `runtime/scripts/pages.py` + `ta.py pages <독>` → `.ta/pages.json`, `.ta/PAGES.draft.md`(페이지 표, 엮기 초안, 찾지 못한 라우트, 인벤토리에 없는 호출)
- [x] 라우트: React Router(JSX element/component, v5 자식형, 직접 만든 *Route, 객체 라우트, lazy), Next.js(pages·app, 그룹 폴더), Vue Router
- [x] 묶음: import 그래프(상대 경로, tsconfig/jsconfig paths, 깊이 제한), 공통 파일·"공통 경유" 호출 구분, 모노레포 중복 제거
- [x] API: fetch·axios류·*Client 문자열 경로(템플릿 → {}), gql·일반 문자열 GraphQL·.graphql·codegen 훅 → 인벤토리 대응(REST 경로 끝 일치, GraphQL 이름)
- [x] 시험 `tests/test_pages.py`(4개), 실제 공개 앱 읽기 전용 확인

## 결정

[decisions.md](../../decisions.md) 2026-12-05 "페이지 분석(REQ-0020)".

## 현재 상태·다음 시작점

완료. 한계(추정): API 호출이 서비스·상태 머신 주입으로 페이지 import 묶음 밖에 있으면 "공통 경유"로만 보이거나 빠진다. 동적 경로(`${base}/${x}`)는 대응 실패로 남는다. 다음은 REQ-0021 검증 도구.

## 세션 이력

- [2026-12-05 claude](sessions/2026-12-04_234849_UTC_claude_5dabe351.md) — 설계·구현·실제 앱 확인
