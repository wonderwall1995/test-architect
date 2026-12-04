# REQ-0003: runtime export 명령

- 상태: 완료
- 목표: runtime/을 개발 저장소 밖 별도 폴더(자체 Git)로 안전하게 내보내는 명령을 만든다

## 완료 조건

- [x] 개발용 `scripts/export_runtime.py`: 빈 대상 폴더에만 복사, 기존 파일 보존
- [x] 개발 저장소와 겹치는 경로 거부, 상위 폴더 에이전트 지침 감지 시 기본 거부(`--allow-nested`)
- [x] docks 내용·캐시 제외, `EXPORT.json`(원본 커밋·미커밋 여부·파일 해시), 기본 git init(커밋 없음)
- [x] 회귀 시험 `tests/test_export.py` 추가, verify 통과
- [x] 실제 runtime을 임시 폴더로 export하고 내보낸 `ta.py` intake·check 동작 확인

## 결정

- 2026-12-03: export 규칙 → [decisions.md](../../decisions.md) "export 명령 규칙(REQ-0003)". 재export(갱신)는 이번 범위 밖.

## 현재 상태·다음 시작점

완료. 다음 작업 후보: ② SPEC §11 합성 표본과 P1 입고 점검 스크립트 ③ 첫 어댑터(api-blackbox) ④ 재export(EXPORT.json 해시로 사용자 수정 보존 갱신). 전체 미커밋, 초기 커밋 없음.

## 세션 이력

[sessions/](sessions/)에서 시각·도구별 기록을 확인한다.
- [2026-12-03 Claude](sessions/2026-12-03_052531_UTC_claude_31b9e33c.md): export 명령·회귀 시험·실제 export 확인
