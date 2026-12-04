# REQ-0019: 알파 운영 도구

- 상태: 완료
- 목표: 검토 지점과 새 세션을 받쳐 줄 결정적 도구를 만든다: 플랜 B 목록·엮기 칸(빠진 구조), report(종합·플랜 B 보고서, 테스트 안내 자동 채움), brief, decide·learn, set(실행 등급·데이터 취급), intake 이전 산출물 감지

## 완료 조건

- [x] 빠뜨린 구조: `.ta/PLANB.md`(목록·적용 기록·목록 추가 후보), COVERAGE "Spec 엮기 계획" 표, README 테스트 목록 표식
- [x] `ta.py report`: `report.html`(검토 필요·입고 결정·인벤토리·커버리지·엮기 계획·기능별 테스트·결함·결정·학습·구간 커밋·check·관문), `report-planb.html`, README 기능별 테스트 목록 자동 채움
- [x] `ta.py brief`: `.ta/BRIEF.md`(다음 구간은 독 커밋으로 판단, 다음 항목, 멈춰서 물을 것, 학습 기록, check)
- [x] `ta.py decide`(추가·상태 변경, ASCII 파일 이름)·`learn`·`set`(실행 등급·데이터 취급 검증)
- [x] intake `previous_artifacts`(대상에 이미 있는 .ta 산출물)
- [x] playbook·AGENTS가 새 명령을 쓰게 갱신, 시험 `tests/test_ops.py`(7개)

## 결정

[decisions.md](../../decisions.md) 2026-12-05 "알파 운영 도구(REQ-0019)".

## 현재 상태·다음 시작점

완료. 함께 고친 결함: check가 비ASCII 경로(한글 파일)를 tests-temp 밖으로 오인하던 문제(`core.quotepath=off`). 다음은 REQ-0020 페이지 분석.

## 세션 이력

- [2026-12-05 claude](sessions/2026-12-04_233541_UTC_claude_ebd37c0c.md) — 설계·구현
