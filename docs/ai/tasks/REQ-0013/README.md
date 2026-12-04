# REQ-0013: 재리허설 준비: 새 export와 독 옮기기

- 상태: 완료
- 목표: 기존 독을 새로 export한 런타임으로 옮겨 P4부터 이어갈 수 있게, 옮긴 독을 점검·보정하는 ta.py doctor와 절차 문서를 만든다

## 완료 조건

- [x] `ta.py doctor <독> [--apply]`: 입고 런타임 기록·훅 차단·LF 고정·SPEC 계층 판정 규칙·어댑터 경로·check 점검, 고칠 수 있는 것만 고침(독 Git 로컬 설정과 tests-temp/ 안, 커밋 없음)
- [x] 자동으로 고치지 않는 것: 바뀐 core.hooksPath, 에이전트가 지어 쓴 SPEC 규칙(덮어쓰지 않음)
- [x] intake가 manifest에 `runtime_origin` 기록
- [x] 시험: 실제 export → 독 옮기기 → 내보낸 런타임에서 doctor --apply → check
- [x] 실제 리허설 독 rwa에 읽기 전용 점검(변경 없음)
- [x] 절차 문서 `docs/spec/redeploy.md`, 런타임 AGENTS·ta 스킬 시작 절차, P2 언어 추천 기준

## 결정

[decisions.md](../../decisions.md) 2026-12-04 "런타임 갱신(REQ-0013)": 제자리 재export 대신 새 폴더 export + 독 옮기기 + doctor(사용자 선택).

## 현재 상태·다음 시작점

완료. rwa 독 점검 결과(읽기 전용, 2026-12-04): 입고 런타임 기록 없음·훅 차단 없음·LF 고정 없음(셋 다 --apply로 고칠 수 있음), SPEC 계층 판정 규칙은 리허설 에이전트가 지어 쓴 것이라 자동으로 고치지 않음(사람 정리 필요), check 통과.

다음: P7 관문 양식(kit) (사용자 선택, 대기 작업 5번).

## 세션 이력

- [2026-12-04 claude](sessions/2026-12-04_023109_UTC_claude_c0314e89.md) — 설계·구현·rwa 점검
