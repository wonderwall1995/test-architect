# REQ-0010: api-blackbox TypeScript(Playwright)

- 상태: 완료
- 목표: TS API 블랙박스 어댑터를 @playwright/test request로 만들고(E2E와 같은 패키지 구조), 합성 서버에서 통과·결함 검출·설정 누락 오류를 실제 실행으로 확인한다

## 완료 조건

- [x] `ta.py adapt <독> api-blackbox --lang typescript`가 `tests-temp/playwright/`에 패키지를 깔고 규칙 초안 `rules/api.md`·manifest를 기록한다(node_modules 제외, 기존 폴더면 중단)
- [x] 표본 기본값 없음, `@playwright/test` 정확한 버전 고정 + package-lock integrity, 예시는 수집되지 않음 — 정적 회귀 시험
- [x] 합성 서버 대상 통과(5개)·삭제 결함 검출(2 failed)·설정 누락은 skip이 아닌 오류·변환된 GraphQL 경로 오류 — 실제 실행 회귀 시험(`TA_ADAPTER_TS_MODULES`)
- [x] SPEC §9·§10·§11, adapters README, 런타임 AGENTS, context, decisions 갱신
- [ ] 보안 검사 통과 — 하네스 보안 절차가 JS/TS를 지원하지 않아 실패(not_run). 하네스 쪽 작업으로 넘김(아래 요청 문안)

## 결정

[decisions.md](../../decisions.md) 2026-12-04 항목: TS는 @playwright/test로 통일, `tests-temp/playwright/` 패키지 하나, Node 20+, 실제 실행 시험은 NODE_PATH 방식, JS/TS 보안 검사는 하네스 세션에 맡김(사용자 결정 2026-12-03).

## 현재 상태·다음 시작점

구현·문서 완료, **미커밋**(커밋은 사용자 확인 후). verify는 회귀 passed_with_skips 5(Python 실제 실행 시험), 보안 스캔 failed(JS/TS not_run 2건).

하네스(private-harness) 보안 작업 요청 문안:

> test-architect가 `runtime/adapters/api-blackbox/typescript/files/`에 npm 매니페스트(package.json·package-lock.json, @playwright/test 1개)와 TS 소스를 포함한다. `harness.py security`의 dependency-coverage가 `unsupported_manifest_register_adapter`, non-python-sast가 `language_adapter_required`로 not_run이 된다. package-lock 기반 의존성 감사(예: npm audit --package-lock-only 또는 osv-scanner)와 TS 정적 분석 어댑터를 보안 절차에 추가하고, 오프라인·미설치일 때 통과로 바꾸지 않는 규칙을 유지해 달라.

다음 후보: 브라우저 E2E(같은 패키지 `e2e/`), TS 표본 P5 관통, 리허설 결과 반영, 재export.

## 세션 이력

[sessions/](sessions/)에서 시각·도구별 기록을 확인한다.

- [2026-12-03 claude](sessions/2026-12-03_064321_UTC_claude_960a2924.md) — 템플릿·fixture·ta.py 경로 작성 후 사용량 한도로 중단
- [2026-12-04 claude](sessions/2026-12-04_012943_UTC_claude_bbac362b.md) — 규칙 문서·시험·문서 갱신·verify
