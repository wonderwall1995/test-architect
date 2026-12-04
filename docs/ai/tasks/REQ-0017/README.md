# REQ-0017: 알파 전환: 목적에 맞춘 구조 재편

- 상태: 완료
- 목표: 방향성 점검(REQ-0016) 합의에 맞춰 단계·검토 지점 구조를 정의하고, 런타임·독 산출물·테스트 패키지·문서·개발 저장소의 폴더·파일 구조를 목적에 맞게 재편한다. 새 기능 구현이 아니라 목적을 위한 구조 수정이다.
- 배경: REQ-0016을 프로토타입 → 알파 전환 기점으로 정의(2026-12-05 사용자). 합의 원문은 [REQ-0016 agreements](../REQ-0016/agreements.md). RA 번호는 그 문서 기준.

## 범위 (할 일)

0. **선행: 단계·검토 지점 구조 분석과 역할 정의**(RA25 조건). P0~P7을 검토 지점 4곳(입고/설계/대상·배정/구현·관문 + 플랜 B 판정)과 검증 단계로 다시 묶는다. 단계마다 사람·에이전트·스크립트의 역할과 입력·출력 계약(RA21 ①)을 정의한다. 산출: 설계 문서 1개 → 사용자 확인 후 아래 재편의 기준으로 삼음
1. **독 산출물 레이아웃**(RA15·RA23·RA27): `tests-temp/` 바로 아래는 사람용(README·report.html·report-planb.html 자리)만 두고, 에이전트 상태는 숨김 폴더(`.ta/`)로 옮긴다. 영향: `templates/`, `ta.py`(intake·check·promote·adapt·doctor), `gate`의 llms 경로, `rehearsal/report.py`. (옛 레이아웃 호환은 사용자 결정으로 두지 않음)
2. **테스트 패키지 레이아웃**(RA18): TS Playwright 패키지를 `e2e/api`(도우미 + API 테스트)·`e2e/common`·`e2e/*.spec.ts`로 바꾼다. 어댑터는 api-blackbox·browser-e2e·shared를 목적 기준으로 다시 묶을지 검토한다. 관문에 "Spec은 단언 없는 도우미만 import" 규칙을 넣는다
3. **언어 정리**(RA16): v1 생성 테스트는 TS 하나. Python api-blackbox는 유지 표시(확장 안 함), Python E2E 계획 삭제. 회귀 시험의 Python 실제 실행 skip 처리 방침을 정한다
4. **v2 영역 정리**: README만 있는 어댑터(integration·disposable-db·mobile-*)를 v1 목록과 구분되게 배치한다(폴더 이동 또는 표시)
5. **런타임 지침 재편**: AGENTS 시작 절차, playbooks를 검토 지점·검증 단계 기준으로. P1 축소(기존 테스트 미실행·clean-room, RA12·RA19), 결함은 실패 + 재현까지(RA13), P7 깨뜨리기는 검증 단계로(RA14·RA20). 데이터 취급 확인·실행 등급·플랜 B는 지침의 자리만 만든다(내용 구현은 후속)
6. **개발 문서 재작성**: SPEC 머리말·근거 서술 정리(RA11), §1 목적·비목적(운영기 별도), 단계 표, v1 범위. context 갱신
7. **개발 저장소 구조**: 루트의 `rehearsal/`·`SKILLS-PLAN.md`·`docs/spec/` 배치 점검, 개발용과 런타임용 경계 재확인

## 범위 밖 (후속 REQ)

- 하네스 구조 기능(RA21: 압축 브리핑·학습 기록·결정 기록 스크립트, kits 하위 에이전트, 구간별 새 세션)
- 실행 등급 판정·플랜 B 목록·데이터 취급 확인의 실제 동작(RA1·RA6·RA22)
- 페이지 분석·코드 커버리지 측정(RA17·RA8), 검증 단계 명령(결함 주입·독립성, RA2·RA20·RA24)
- 사람용 HTML 보고서 생성기(RA23), 테스트 안내 생성(RA4)
- 개인 QA·SDET Skills(SKILLS-PLAN.md)

## 완료 조건

- [x] 0번 설계 문서를 사용자가 확인(2026-12-05, 모두 권장안)
- [x] 1~7 재편 후 회귀 시험 통과(재편으로 바뀐 경로·이름을 시험도 따라감) — verify 회귀 passed, skip 0
- [x] export한 런타임에서 intake → scan → inventory → adapt(web-ts) → 실제 실행 → check → 독 커밋(`tests/test_p5.py`). gate는 개발 런타임 시험(`tests/test_gate.py`)으로 확인
- [x] ~~옛 레이아웃 독을 doctor로 옮길 수 있음~~ 조건 폐기(2026-12-05 사용자: 새 리허설만 하고 이전 리허설은 비교용, 호환 불필요). 넣었던 호환 코드는 걷어 냄
- [x] 런타임·개발 문서의 옛 구조 설명 정리(런타임 grep 0건, SPEC은 알파 안내와 경로 갱신. SPEC의 P 단계 표는 내부 절차로 남김)

## 결정

[decisions.md](../../decisions.md) 2026-12-05 "알파 구조 확정", 설계 [alpha-structure.md](../../../spec/alpha-structure.md) §7.

## 현재 상태·다음 시작점

완료(2026-12-05). 커밋: 5e44973(설계 확정), 960007a(A 상태 폴더), 086db30(B 패키지·어댑터), C 문서·playbook은 마지막 커밋. 다음은 후속 기능 REQ(handoff 대기 작업).

## 세션 이력

- [2026-12-05 claude](sessions/2026-12-04_214048_UTC_claude_5f1cfb76.md) — 티켓 생성, 범위 0 설계 확정, 재편 A·B·C
