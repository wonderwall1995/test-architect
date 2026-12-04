# REQ-0009: 승격 명령

- 상태: 완료
- 목표: tests-temp/를 정식 테스트 폴더로 채용하는 ta.py promote(이름 변경·합치기·다른 이름)를 SPEC §2.1대로 만들고, 승격 후에도 check가 제품 코드 변경을 잡게 한다

## 완료 조건

- [x] `ta.py promote <독> [--merge | --name <이름>] [--dry-run]`: 전제 검사, git mv 스테이징, manifest 승격 기록, 바깥 참조는 user_actions
- [x] 기존 tests/ 있으면 선택 없이는 중단, 합치기 충돌은 무변경 중단
- [x] check가 승격 경로를 따라가고 기존 tests/·제품 코드 변경을 위반으로 잡음
- [x] `tests/test_promote.py`(7개), verify 통과, P7 playbook·런타임 AGENTS 반영
- [x] 실제 저장소(RWA, 기존 tests/ 있음)에서 중단·합치기 미리보기·다른 이름 승격·check 확인

## 결정

- 2026-12-03: [decisions.md](../../decisions.md) "승격 명령(REQ-0009)". 작업 중 사용자 질문("에이전트 도움을 받으며 실행하는 것인가")에 답함: 런타임은 에이전트가 playbook으로 판단하고 ta.py가 기계 작업을 맡는 구조. 실사용 리허설 방식은 이 작업 뒤 다시 묻기로 함.

## 현재 상태·다음 시작점

완료. 다음: 실사용 리허설 — 사용자가 새 세션으로 진행하기로 함, `<리허설 폴더 1>`에 export 완료. 결과를 받아 보정. 그 외 후보: api-blackbox TypeScript·재export 갱신·라우트 프레임워크 확장.

## 세션 이력

[sessions/](sessions/)에서 시각·도구별 기록을 확인한다.
- [2026-12-03 Claude](sessions/2026-12-03_061708_UTC_claude_c18b99b8.md): 승격 명령·RWA 확인
