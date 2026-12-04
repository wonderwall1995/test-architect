# REQ-0004: 합성 표본과 P1 입고 정적 점검

- 상태: 완료
- 목표: 독을 정적으로 스캔해 분류 축 판정 초안과 근거를 만들고, SPEC §11 합성 표본으로 판정 정확도를 회귀 시험한다

## 완료 조건

- [x] `runtime/scripts/scan.py` + `ta.py scan <독>`: 축 10개 초안·근거를 `tests-temp/llms/intake-scan.json`에 기록, 모노레포 패키지별 판정, CI·Flutter Semantics 점검
- [x] 비밀 후보 파일 미열람(존재만 기록), 실행 축은 항상 불명
- [x] SPEC §11 표본 9종 `tests/samples.py`와 `tests/test_scan.py`, verify 통과
- [x] P1 playbook·런타임 AGENTS.md에 scan 반영
- [x] export한 런타임에서 실제 저장소 입고·scan·check 확인

## 결정

- 2026-12-03: [decisions.md](../../decisions.md) "P1 정적 점검(REQ-0004)".

## 현재 상태·다음 시작점

완료. 범위 밖으로 남긴 것: P1 실행 시도 자동화, 표본의 P5 관통 구현·승격 경로 검증(어댑터·승격 명령 필요). 다음 후보: ③ 첫 어댑터(api-blackbox) ④ 재export 갱신. 전체 미커밋.

## 세션 이력

[sessions/](sessions/)에서 시각·도구별 기록을 확인한다.
- [2026-12-03 Claude](sessions/2026-12-03_052944_UTC_claude_ebcf48f8.md): scan·표본 9종·회귀 시험·실제 스캔
