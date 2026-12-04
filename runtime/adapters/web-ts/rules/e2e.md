# 브라우저 E2E 작성 규칙 (TypeScript: @playwright/test)

> `ta.py adapt`가 만든 초안이다. P2 결정(SPEC.md D-번호)에 맞춰 고치고, 확정 전 내용은 "제안"으로 둔다. 공통 규칙은 [README.md](README.md).

## 판정 기준

- 화면에서만 관찰할 수 있는 결과를 본다: 이동한 주소, 보이는 텍스트·값, 폼 검증 메시지, 알림 표시. API로 검증할 수 있는 규칙(상태 코드·권한·계산)은 api 프로젝트에 둔다(SPEC "계층 판정 규칙").
- 쓰기 흐름은 화면에서 한 동작의 결과를 화면에서 다시 확인한다(예: 생성 → 목록에 보임). 필요하면 같은 API로 한 번 더 읽어 확인한다.
- "요소가 있다"·"클릭됐다"만 보는 단언은 판정 기준이 아니다. 단언을 약하게 바꿔 통과시키지 않는다.

## 폴더·이름

- 패키지 하나: `tests-temp/` 자체(승격 후 `tests/`). 페이지 Spec은 `e2e/<페이지>.spec.ts`(FE 페이지 하나에 Spec 하나), 공통 UI 조작(로그인·이동 등, 단언 없음)은 `e2e/common/`, API 도우미는 `e2e/api/`. Spec은 이 둘만 import하고 다른 `*.spec.ts`는 import하지 않는다(관문이 검사). 페이지 이름은 INVENTORY.md 화면 행과 같게 한다.
- `test`·`expect`는 `e2e/common/fixtures`에서 가져온다(page·api·uniqueName·cleanup).
- 화면 주소는 `page.goto(rel("/items"))`로 쓴다. 기본 주소에 경로 접두어가 있어도 그 아래로 붙는다.
- `e2e/examples/*.example.ts`는 수집되지 않는 예시다(`.spec.ts`만 수집).

## 선택자

- 제품의 `data-test`·`data-testid` 속성(`getByTestId`)과 접근성 역할·라벨(`getByRole`·`getByLabel`)을 쓴다. CSS 구조·순서 선택자(`nth-child`, 클래스 체인)는 쓰지 않는다.
- testid 속성 이름이 `data-testid`가 아니면 `playwright.config.ts`의 e2e 프로젝트 `use.testIdAttribute`로 맞춘다(제품 코드를 고치지 않음).
- 안정적으로 집을 수 없는 요소는 BUGS.md에 테스트 가능성 리포트를 남긴다. 제품 코드에 testid를 넣지 않는다.

## 시드·정리·쓰기 안전

- 사용자·데이터 같은 전제는 API로 시드한다(`api` fixture). 화면 조작은 검증하려는 흐름에만 쓴다.
- 이름은 `uniqueName()`으로 만들고, 화면에서 만든 데이터도 `cleanup.add`로 API를 통해 지운다(이름으로 찾아 내 것만).
- 고정 대기(`waitForTimeout`)를 쓰지 않는다. 자동 대기 단언(`expect(locator).toBeVisible()`, `toContainText`, `toHaveURL`)을 쓴다.
- 결제·메시지 등 외부 발신 흐름은 실행하지 않는다.

## 설정

- 환경변수만 쓴다: `TA_WEB_BASE_URL`(e2e 필수, 화면 주소), 시드에 쓰는 `TA_API_BASE_URL`과 나머지 API 설정은 `rules/api.md`와 같다.
- 설정이 없으면 테스트는 skip이 아니라 오류가 난다. 로그인 비밀번호 등은 시드 계정으로 만들고 문서·로그에 쓰지 않는다.

## 실행 명령 (독의 `tests-temp/playwright`에서)

```text
npm ci
npx playwright install chromium
TA_WEB_BASE_URL=<화면 주소> TA_API_BASE_URL=<API 주소> npx playwright test --project=e2e
```

- 브라우저는 chromium(Desktop Chrome)만 기본으로 한다. 다른 브라우저가 필요하면 SPEC에 결정으로 남기고 프로젝트를 더한다.
- 빠른 루프: 파일 경로·`-g <이름>`. 실패 시 `test-results/`에 trace·스크린샷이 남는다(`npx playwright show-trace <파일>`). `test-results/`는 커밋하지 않는다.
- list 보고서의 테스트별 시간을 COVERAGE 실행 시간 기록에 옮긴다.

## 함정

- 화면 서버(Vite 등)가 API를 프록시하면, 백엔드가 뜨기 전에는 화면이 오류를 낸다. 실행 전에 두 서버가 모두 응답하는지 확인한다.
- 세션이 서버 메모리에 있으면 실행 중 서버를 재시작하지 않는다.
- 이전 실행이 남긴 데이터가 목록에 섞일 수 있다. 단언은 내 고유 이름으로만 한다.
- 예시의 `<...>` 자리를 추측으로 채우지 않는다. 화면 코드·testid 목록에서 확인한다.
