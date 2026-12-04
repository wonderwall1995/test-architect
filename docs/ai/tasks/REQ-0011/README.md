# REQ-0011: 리허설 결과 반영

- 상태: 완료
- 목표: ta-rehearsal(rwa, P0~P3) 회고에서 나온 지침 누락·위반 유발 요인과 스크립트 오판을 고쳐, 같은 상황에서 규칙 위반·오판이 되풀이되지 않는다

## 완료 조건

범위(사용자 선택 2026-12-04): 지침·playbook 보강, SPEC 양식 §7, intake·check Git 설정 보호, scan·inventory 정확도. 리허설 독 문서 정정은 제외.

- [x] 지침: 비밀 파일 부분 읽기 금지, `--ignore-scripts` 설치, 추정 표기·요청 형식 추측 금지·범위 밖 조사 제한, 제안이 남으면 진행 금지·위임 지시도 P2에서 멈춤, 해당 없음 판단 확인, 어댑터 지원 여부 안내, AGENTS 경로 표기, Windows 함정
- [x] SPEC 양식에 계층 판정 규칙 표(개발 SPEC §7과 일치 시험), 런타임 문서에 바깥 SPEC 절 번호 없음(시험)
- [x] intake: 독 훅 차단(`core.hooksPath=.git/ta-hooks-disabled`), `tests-temp/` LF 고정(`.git/info/attributes`). check: 훅 경로·fsmonitor·훅 파일 오류, push 복원 경고 — 시험
- [x] scan: devDependency 전용 서버 제외, 모노레포 루트, `secret_named_code` 분리 — 시험
- [x] inventory: 조건부 마운트, 핸들러 마운트(ANY), 인증 근거·문자열 제외·가드 상속, 위험도 경로 규칙 — 시험과 리허설 독 대상 읽기 전용 추출로 확인

## 결정

[decisions.md](../../decisions.md) 2026-12-04 "리허설 반영(REQ-0011)" ①~⑥. 회고 항목별 반영 표: [rehearsal-2026-12-03.md](rehearsal-2026-12-03.md).

## 현재 상태·다음 시작점

구현·문서 완료, **미커밋**(커밋은 사용자 확인 후). verify: 회귀 passed_with_skips 5(Python 실제 실행 시험), 보안 스캔 failed(REQ-0010부터의 JS/TS not_run 2건만, 새 발견 없음).

다음 후보: 수정한 런타임을 다시 export해 재리허설(같은 대상으로 P0~P3, 위반 재발 여부 관찰), 하네스 JS/TS 보안 어댑터, 브라우저 E2E 어댑터.

## 세션 이력

[sessions/](sessions/)에서 시각·도구별 기록을 확인한다.

- [2026-12-04 claude](sessions/2026-12-04_015828_UTC_claude_9a97202d.md) — 회고 수집, 범위 결정, 구현·시험·문서
