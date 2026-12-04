# REQ-0002: SPEC 미결 사항 확정과 runtime 골격 구현

- 상태: 완료
- 목표: SPEC §14 미결 사항을 확정하고 runtime/ 골격을 SPEC §12 구조로 만든다

## 완료 조건

- [x] SPEC §14 미결 사항 확정: 모바일 E2E 도구, 이력 보강 규칙 3개, 프로덕션 리팩터링 허용 여부 → SPEC v2, decisions.md
- [x] runtime/ 골격: AGENTS.md·CLAUDE.md, Claude·Codex 스킬 `ta`, playbooks P0~P7, 상태 문서 양식(BUGS 포함), 어댑터 폴더·README, docks Git 제외
- [x] P0 입고·구조 검사 스크립트 `runtime/scripts/ta.py`(intake·check·status, 표준 라이브러리)
- [x] 개발용 회귀 시험 `tests/test_ta.py`와 `docs/ai/checks.json` 등록, verify 통과

## 결정

- 2026-12-03: 모바일 E2E는 Maestro 기본, Flutter integration_test 보조, Appium 이후, Patrol 미채택. → [decisions.md](../../decisions.md)
- 2026-12-03: 이력 보강 규칙 3개 확정(SPEC §3 원칙 8~10). 실행 시간은 기록 의무, 실패 조건 아님.
- 2026-12-03: 원본·제품 코드 수정 전면 금지. 대신 `tests-temp/llms/BUGS.md` 버그 리포트 생성 허용(사용자 추가 지시). `ta.py check`가 `tests-temp/` 바깥 변경을 위반으로 잡는다.
- 2026-12-03: 골격 범위는 문서·양식·P0 스크립트. 어댑터는 README만.
- 2026-12-03: 실사용 배포는 `runtime/` export 명령(별도 폴더·자체 Git). 구현은 다음 작업.

## 현재 상태·다음 시작점

완료. 다음 작업 후보: ① `runtime/` export 명령 ② SPEC §11 합성 표본(REST+DB TS, GraphQL Python 등)과 P1 입고 점검 스크립트 ③ 첫 어댑터(api-blackbox) 구현. 전체 미커밋, 초기 커밋 없음.

## 세션 이력

[sessions/](sessions/)에서 시각·도구별 기록을 확인한다.
- [2026-12-03 Claude](sessions/2026-12-03_050726_UTC_claude_907ec0ab.md): §14 확정, runtime 골격·ta.py·회귀 시험
