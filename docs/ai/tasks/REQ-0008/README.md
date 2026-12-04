# REQ-0008: 라우트 스캔(Express·FastAPI)

- 상태: 완료
- 목표: 코드에만 있는 REST 라우트를 Express·FastAPI에서 정적으로 추출해 inventory에 합치고, cypress-realworld-app 라우터와 대조해 정확도를 확인한다

## 완료 조건

- [x] `runtime/scripts/routes.py`: Express(주석·문자열 인식, 라우터·.route() 체인·use 마운트·import/export·require 그래프), FastAPI(ast, prefix·include_router·api_route·Depends)
- [x] inventory 결합: 코드 추정 비고·근거 위치·인증 추정·마운트 미확인·동적 경로, OpenAPI 중복은 비고 병합, 테스트 파일 제외, 파일별 오류 격리
- [x] 합성 회귀 시험 `tests/test_routes.py`, verify 통과
- [x] 실제 대조: cypress-realworld-app 라우트 정의 51개(고유 50) = 추출 50, 독 흐름 inventory 53건·check 통과

## 결정

- 2026-12-03: 범위 Express+FastAPI, RWA 실제 대조(사용자 선택). 작업마다 검증 통과 시 자동 로컬 커밋(이 대화 한정, 사용자 승인). → [decisions.md](../../decisions.md) "라우트 스캔(REQ-0008)"

## 현재 상태·다음 시작점

완료. 다음 후보: api-blackbox TypeScript / 승격 명령 / 재export 갱신 / 라우트 스캔 프레임워크 확장(Nest·Flask·Django·Next).

## 세션 이력

[sessions/](sessions/)에서 시각·도구별 기록을 확인한다.
- [2026-12-03 Claude](sessions/2026-12-03_060654_UTC_claude_583a75a4.md): 라우트 스캔·RWA 대조
