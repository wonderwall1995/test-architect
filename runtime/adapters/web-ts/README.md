# web-ts (v1)

웹 제품용 Playwright(TypeScript) 테스트 패키지 템플릿. API 테스트와 페이지 Spec을 한 패키지에 둔다.

- 적용: `python scripts/ta.py adapt <독> web-ts` → 파일을 `tests-temp/` 바로 아래에 깐다(이미 있는 파일이 하나라도 있으면 중단, 덮어쓰지 않음). 규칙 초안 `rules/*.md` → `tests-temp/.ta/rules/`(있으면 건너뜀).
- 구성(`tests-temp/` = 패키지, 승격 후 `tests/`):
  - `package.json`·`package-lock.json`(@playwright/test 버전 고정, Node 20+), `playwright.config.ts`, `tsconfig.json`
  - `e2e/api/`: API 호출·시드·정리 도우미(단언 없음) + API 테스트 `*.api.spec.ts` → 프로젝트 `api`(브라우저 없음)
  - `e2e/common/`: 설정·fixture(`ta.ts`, `fixtures.ts`)와 공통 UI 조작(단언 없음)
  - `e2e/*.spec.ts`: 페이지 Spec → 프로젝트 `e2e`(Desktop Chrome). `e2e/api`의 도우미와 `e2e/common`만 import
  - `*/examples/*.example.ts`: 수집되지 않는 예시
- 설정은 환경변수만: `TA_API_BASE_URL`, `TA_WEB_BASE_URL`, `TA_GRAPHQL_PATH` 등(표본 기본값 없음, 누락은 skip이 아니라 오류).
- 실행: `npm ci` → `npx playwright install chromium`(E2E일 때) → `npx playwright test [--project=api|e2e]`.
- 하네스 자체의 보안 검사는 JS/TS 의존성 감사를 다루지 않는다(미실행). 대상 독에서 `npm audit` 등은 사용자 환경에서 따로 확인한다.
