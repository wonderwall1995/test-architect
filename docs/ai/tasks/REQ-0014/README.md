# REQ-0014: P7 구조 관문 양식

- 상태: 완료
- 목표: 인벤토리 ID와 테스트 연결, 테스트 위치 규칙을 검사하는 관문 검사기를 어댑터로 제공한다

## 완료 조건

- [x] `gate/python` 어댑터: `tests-temp/gate/check_structure.py`(표준 라이브러리만)·`gate.json`(계층별 위치 glob, 비면 오류)
- [x] 검사: 인벤토리 ↔ COVERAGE(누락·중복·모르는 ID·상태·이유·계층), 완료 행의 파일 존재·위치·ID 표시, 위치 밖 테스트, ID 없는 테스트, 모르는 ID
- [x] 시험: 정상 통과, 의도적 위반 9종 검출, 빈 설정 오류, 승격 후 실행
- [x] 지침: rules 공통 8번(테스트에 인벤토리 ID 표시), P5·P6·P7, adapters README, 런타임 AGENTS

## 결정

[decisions.md](../../decisions.md) 2026-12-04 "P7 구조 관문(REQ-0014)": 테스트 파일 안의 ID 문자열로 연결 판단, 어댑터로 제공(`kits/`는 계약서 용도).

## 현재 상태·다음 시작점

완료. 실제 독의 P7 사용은 재리허설에서 확인 필요. 다음: handoff 대기 작업(재리허설은 사용자, 그 외 Python E2E·하네스 JS/TS 보안).

## 세션 이력

- [2026-12-04 claude](sessions/2026-12-04_025026_UTC_claude_cc0aef29.md) — 설계·구현
