# 구간 4 구현·관문 (P5·P6·P7)

목표: API 테스트 → 공통 조작 → 페이지 Spec을 만들고, 구조 관문을 통과시킨다.
입력: 구간 3 출력. 출력: `tests-temp/e2e/`, `tests-temp/gate/`, `.ta/BUGS.md`, `.ta/LEARNINGS.md`, `tests-temp/README.md`(테스트 안내).

> 구간을 시작할 때 `python scripts/ta.py brief <독>`을 실행하고 `.ta/BRIEF.md`부터 읽는다(새 세션이면 필수).

## P5 관통

1. `python scripts/ta.py adapt <독> web-ts`로 패키지를 깐다. `tests-temp/`가 곧 Playwright 패키지가 된다. 그다음 어댑터 README와 `.ta/rules/api.md`·`e2e.md`를 읽는다.
2. 독 안에서 `npm ci`를 실행한다. E2E가 필요하면 `npx playwright install chromium`도 실행한다.
3. 가장 얇은 대상 하나로 끝까지 증명한다. API 도우미와 API 테스트(`e2e/api/<영역>/<대상>.api.spec.ts`) 하나, 페이지 Spec(`e2e/<페이지>.spec.ts`) 하나를 만든다.
   - 테스트에는 인벤토리 ID를 표시한다(rules 공통 8번).
   - 실제로 실행해 통과시킨다.
   - 기대값을 일부러 틀리게 바꿔 실패하는지도 한 번 확인한다.
4. 바깥 참조(패키지 스크립트·CI 등)가 필요하면 고치지 않는다. manifest `external_references`에 "승격 시 필요"로 기록한다.

## P6 항목 루프

반복:
1. COVERAGE "다음 항목"을 읽고 상태를 진행으로 바꾼다.
2. 해당 계층 rules를 읽고 쓴다. 이름·태그·주석에 인벤토리 ID를 적는다.
   - 도우미(`e2e/api`, `e2e/common`)에는 단언을 넣지 않는다.
   - Spec은 도우미만 import한다.
3. 변경한 테스트만 빠르게 실행한다.
4. 실패하면 테스트를 고친다. 제품 결함이면 **실패 사실과 재현 테스트**까지만 남긴다.
   - 테스트에 `test.fail` 표시와 BUG 번호를 붙이고, BUGS.md에 기록한다. 원인 조사는 하지 않는다.
   - 보안·개인정보 노출은 즉시 사용자에게 알린다.
   - 단언을 약하게 만들지 않는다.
5. 실행 중 겪은 함정(포트, 대기, 인증 방식 등)은 `python scripts/ta.py learn <독> "<무엇이 막혔고 어떻게 풀었나>" --segment 4`로 남긴다.
6. 항목을 완료로 표시하고 "다음 항목"을 갱신한다. 구간 중간에도 `ta.py check`를 돌리고 커밋한다(`tests-temp/`만).
7. 커버리지를 보고 엮기 계획을 바꿔야 할 것 같으면, 구현을 멈추지 말고 "엮기 변경 제안"으로 모아 둔다.

## P7 구조 관문

1. `python scripts/ta.py adapt <독> gate`로 관문을 깐다.
   - `tests-temp/gate/gate.json`의 `layers`를 채운다. 예: `"api": {"paths": ["e2e/api/**/*.api.spec.ts"]}`, `"e2e": {"paths": ["e2e/*.spec.ts"]}`.
   - 독 루트에서 `python tests-temp/gate/check_structure.py`를 실행한다.
2. 관문이 검사하는 것:
   - 인벤토리 ↔ COVERAGE ↔ 테스트 파일 연결
   - 테스트 위치
   - 테스트끼리 import하지 않는지
3. 위반은 고친다. 테스트에 ID만 끼워 넣어 통과시키지 않는다.
4. 관문을 일부러 깨뜨려 보는 확인은 이 구간에서 하지 않는다(검증 단계).
5. 계층별 전체 실행 명령을 정리한다.
6. `tests-temp/README.md`(테스트 안내)의 구성·실행·추가 방법을 채운다. "기능별 테스트 목록"은 `ta.py report`가 COVERAGE와 테스트 파일(ID 표시)에서 채운다.
7. CI 예시가 필요하면 `tests-temp/` 안에 예시 파일로만 둔다.

## 검토 지점 4

0. `python scripts/ta.py report <독>`으로 `report.html`과 `report-planb.html`을 만든다(관문 결과 포함).
1. 사용자에게 다음을 보여 준다.
   - 결과(통과·실패·차단)
   - 엮기 변경 제안
   - 플랜 B 판정 대상: 실행 등급 때문에 검증하지 못하는 부분. 낮아진 등급을 받아들일지, 환경을 보강할지 정한다.
2. 플랜 B 판정은 `.ta/PLANB.md` 적용 기록의 상태를 확정·폐기로 바꾸고, 결정을 `python scripts/ta.py decide <독> ... --segment 4`로 남긴다.
3. 구조 관문과 `ta.py check`를 통과시킨 뒤 커밋한다. 커밋 메시지는 `test-architect: 구간4 구현·관문`.

종료 조건: 구조 관문 통과, 플랜 B 판정 기록. 다음은 `playbooks/verify.md`. 승격은 검증 다음이다.
