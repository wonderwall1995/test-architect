# REQ-0005: api-blackbox 어댑터(Python)

- 상태: 완료
- 목표: pytest·httpx 기반 REST·GraphQL API 블랙박스 하네스 템플릿과 독 적용 명령을 만들고, 합성 서버에 대해 생성 테스트가 실제로 통과·실패 검출하는지 확인한다

## 완료 조건

- [x] `runtime/adapters/api-blackbox/python/`: files(pytest.ini·conftest·ta_support·해시 고정 requirements·.gitignore·examples), rules-api.md, README
- [x] `ta.py adapt <독> <어댑터> --lang <언어>`(+`--list`): 덮어쓰기 금지, 규칙 초안(기존 보존), manifest `adapters` 기록
- [x] 합성 서버 `tests/fixtures/sample_api.py`로 생성 테스트 통과·결함 검출·설정 누락 오류·Git Bash 경로 변환 오류 실제 실행 확인
- [x] P5 playbook·런타임 AGENTS·adapters README 반영, verify 통과

## 결정

- 2026-12-03: Python 먼저, TS는 다음 작업(사용자 선택). 세부는 [decisions.md](../../decisions.md) "api-blackbox 어댑터(REQ-0005)".

## 현재 상태·다음 시작점

완료. 다음 후보: api-blackbox TypeScript(vitest·fetch) / 재export 갱신 / 표본 저장소별 P5 / inventory 어댑터(OpenAPI·SDL). 전체 미커밋.

## 세션 이력

[sessions/](sessions/)에서 시각·도구별 기록을 확인한다.
- [2026-12-03 Claude](sessions/2026-12-03_053744_UTC_claude_8a6e8e44.md): 어댑터·adapt 명령·실제 실행 검증
