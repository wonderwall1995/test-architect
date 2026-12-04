# REQ-0001: 테스트 코드 생성기 설계 시작

- 상태: 완료
- 목표: 설계 원칙을 범용 테스트 코드 생성기의 SPEC 초안으로 정리하고 시범 대상·App 범위·초기 어댑터를 정한다

## 완료 조건

- [x] 설계 원칙을 SPEC 초안으로 작성 → [docs/spec/SPEC.md](../../../spec/SPEC.md) (v0, 사용자 검토 대기)
- [x] App 범위 결정: Web 우선, App은 확장 지점
- [x] 초기 어댑터 결정: Node=Vitest+일회용 DB, Python=pytest+ASGI/WSGI, 모바일=Flutter부터(E2E 도구는 비교 대기)
- [x] 운영 모델 결정: 클론을 들여와 작업하는 독립 하네스(대상 설치 방식 폐기)
- [x] 저장소 폴더 구조 확정과 decisions.md 기록 (SPEC §12, runtime/ 분리)

## 결정

- 2026-12-03: 목적은 테스트 코드 생성. diff 기반 QA 체크리스트 스크립트는 범위 밖. → [decisions.md](../../decisions.md)
- 2026-12-03: 생성기는 독립 실행 서비스가 아니라 에이전트가 읽는 방법론·템플릿 저장소이며, 산출물은 대상 프로젝트에 만든다. → [decisions.md](../../decisions.md)

## 현재 상태·다음 시작점

SPEC v1(`docs/spec/SPEC.md`) 완료. 다음 시작점: SPEC §14 — ① 이력 보강 규칙 3개 확정 ② 테스트 가능성용 프로덕션 소폭 리팩터링을 클론에서 허용할지 ③ 모바일 E2E 도구 비교. 이후 `runtime/` 구현 착수(구조는 SPEC §12).

2026-12-03: 남은 SPEC §14·runtime 착수는 [REQ-0002](../REQ-0002/README.md)로 이어져 완료 처리.

## 세션 이력

[sessions/](sessions/)에서 시각·도구별 기록을 확인한다.
- [2026-12-02 Claude](sessions/2026-12-02_160032_UTC_claude_96b1a1ee.md): 프로젝트 생성, 설계 원칙 정리, 범위 결정