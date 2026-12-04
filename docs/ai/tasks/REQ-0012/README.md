# REQ-0012: 브라우저 E2E 어댑터(TypeScript)

- 상태: 완료
- 목표: ta.py adapt로 Playwright 패키지에 e2e/ 프로젝트를 깔고, 합성 웹 화면에서 통과·결함 검출·설정 누락 오류를 실제 실행으로 확인한다

## 완료 조건

- [x] `ta.py adapt <독> browser-e2e --lang typescript`가 `tests-temp/playwright/`에 `e2e/`를 깐다. 패키지가 없으면 공통 파일부터, 있으면(API 어댑터 먼저) 기존 파일을 건드리지 않고 `e2e/`만 더한다. `e2e/`가 이미 있으면 중단
- [x] 공통 파일은 `adapters/shared/playwright-ts/` 한 곳(API·E2E 어댑터가 중복 보관하지 않음)
- [x] 설정은 환경변수만(`TA_WEB_BASE_URL`), 누락은 skip이 아닌 오류. 표본 기본값 없음, 예시는 수집되지 않음, 규칙 초안 `rules/e2e.md`
- [x] 합성 웹 화면 대상 실제 실행: 통과, 삭제 결함 검출, 설정 누락 오류, API+E2E 함께 실행(브라우저는 설치된 Playwright Chromium, `TA_ADAPTER_TS_MODULES` 지정 시)
- [x] SPEC·adapters README·런타임 AGENTS·P2 안내·decisions 갱신, verify·handoff-check

## 결정

[decisions.md](../../decisions.md) 2026-12-04 "브라우저 E2E TS(REQ-0012)": 공통 파일은 `adapters/shared/playwright-ts/` 한 곳, adapt는 공통 패키지 확인 후 자기 폴더만 더함, `TA_WEB_BASE_URL`, chromium 기본.

## 현재 상태·다음 시작점

구현·문서 완료, **미커밋**(REQ-0011 변경도 함께 미커밋, 사용자가 커밋을 미룸). verify: 회귀 passed_with_skips 6(Python 실제 실행 5, E2E에 해당 없는 GraphQL 경로 1), 보안 스캔 failed(JS/TS not_run 2건, REQ-0010부터. 새 발견 없음).

다음: handoff "대기 작업" 2번(재export 명령).

## 세션 이력

[sessions/](sessions/)에서 시각·도구별 기록을 확인한다.

- [2026-12-04 claude](sessions/2026-12-04_022013_UTC_claude_17784c97.md) — 설계·구현·실제 브라우저 실행 시험
