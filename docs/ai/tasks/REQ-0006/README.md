# REQ-0006: inventory 어댑터(OpenAPI·GraphQL)

- 상태: 완료
- 목표: OpenAPI(YAML·JSON)·GraphQL SDL·인트로스펙션·클라이언트 문서에서 테스트 대상을 전수 추출해 INVENTORY 초안을 만든다

## 완료 조건

- [x] `runtime/scripts/inventory.py` + `ta.py inventory <독>`: INVENTORY.draft.md·inventory-scan.json 생성, INVENTORY.md 보존
- [x] OpenAPI 3·Swagger 2(YAML·JSON), SDL(여러 파일 병합·schema 매핑·extend), 인트로스펙션, 클라이언트 연산, 원격 스키마 차단(주소 미기록), 파일별 오류 격리
- [x] PyYAML 순수 Python vendoring(`runtime/vendor/`, 출처·해시·라이선스)
- [x] 회귀 시험 `tests/test_inventory.py`, verify 통과
- [x] 실제 파일 대조: 공개 OpenAPI 예제, 오픈소스 저장소 SDL(독 흐름), 참고 자료 클라이언트 문서 108개 해석

## 결정

- 2026-12-03: YAML은 PyYAML vendoring(사용자 선택; 제한 파서의 명시적 실패를 사용자가 원치 않음). 이전 커밋 결정: 초기 커밋 `ff60ee8`(사용자 승인). → [decisions.md](../../decisions.md) "inventory 어댑터(REQ-0006)"

## 현재 상태·다음 시작점

완료(미커밋). 다음 후보: 라우트 스캔(Express·FastAPI 등) / api-blackbox TypeScript / 재export 갱신 / 표본별 P5(scan→inventory→adapt 관통).

## 세션 이력

[sessions/](sessions/)에서 시각·도구별 기록을 확인한다.
- [2026-12-03 Claude](sessions/2026-12-03_055008_UTC_claude_6193fa2b.md): 초기 커밋, inventory·vendor·실제 파일 대조
