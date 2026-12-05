# 인수인계

- 갱신 시각·작성 도구: 2026-12-05, Claude
- 목표: 범용 테스트 코드 생성 하네스(test-architect) 설계·구현
- 작업 폴더·브랜치·기준 커밋: `projects/test-architect`, master(원격 `origin/main` = `wonderwall1995/test-architect`). 2026-12-05 이력을 두 번 통합: 외부 출처 제거 때, 그리고 게시 전 로컬 경로·하네스 연결 파일 제거 때. 문서·기록에 적힌 이전 커밋 번호는 더 이상 저장소에 없다(당시 기록으로만 읽는다)
- 진행 상태: REQ-0020 완료(페이지 분석 `ta.py pages`). [작업](tasks/REQ-0020/README.md), [세션](tasks/REQ-0020/sessions/2026-12-04_234849_UTC_claude_5dabe351.md). 이전: [REQ-0019](tasks/REQ-0019/README.md)(운영 도구), [REQ-0018](tasks/REQ-0018/README.md)(공개 저장소)
- 결정 사항: [decisions.md](decisions.md) 2026-12-05 — 방향성 점검 1~3차, 단계 전환, 알파 구조 확정·재편, 이전 레이아웃 호환 폐기, 외부 출처 제거·이력 통합, 공개 저장소(REQ-0018)
- 완료한 변경: REQ-0020 — `runtime/scripts/pages.py`, `ta.py pages`, 3-targets·AGENTS·README·context·decisions, `tests/test_pages.py`. REQ-0019 — 운영 도구(brief·report·decide·learn·set 등)
- 미커밋 파일·사용자 기존 변경: 없음. 하네스 연결 파일 8개는 의도적으로 추적하지 않는다(.gitignore). 사용자 기존 변경 없음
- 검증 명령·결과: `python scripts/harness.py verify projects/test-architect`(2026-12-05 00:15:28 UTC, `TA_ADAPTER_TS_MODULES` 지정) — 회귀 passed(skip 0), 보안 스캔 failed: JS/TS not_run 2건 + **python-sast error**(하네스 `scripts/security.py`가 Bandit 표준 출력을 JSON으로 읽는데 Bandit이 진행 표시줄 `Working...`을 앞에 출력해 해석 실패. 같은 스냅샷을 직접 돌리면 Bandit 오류 0·발견 0. 하네스 쪽 결함, 미수정). 페이지 분석은 공개 앱(읽기 전용)에서 페이지 10개, API 57건 중 52건 대응 확인
- 미검증 항목·제약: 새 playbook·검토 지점을 실제 에이전트가 따르는지(3차 리허설 필요), husky가 있는 저장소, 독 안 `npm ci` + `npx playwright install`, JS 의존성 보안 감사, macOS·Linux, v2 Python 실제 실행
- 시도했지만 안 된 것: `tests-temp/.gitattributes`(승격 합치기 때 기존 tests/의 규칙을 바꿈 → `.git/info/attributes`로 변경). 역슬래시가 든 코드를 heredoc 파이썬 문자열로 고치면 이스케이프가 풀린다 → Edit·Write 도구로 고칠 것
- 실사용 리허설: 1차 `ta-rehearsal`(삭제), 2차 `<리허설 폴더 2>`(5d99b99, P0~P7 완료, 옛 레이아웃). 알파 구조로는 리허설하지 않음. 다음 리허설은 새 export로 새로 한다. 2차는 비교 대상으로만 쓴다(호환 없음, `rehearsal/report.py`로 비교)
- 남은 작업: 아래 "대기 작업" 참고
- 다음 시작점: [REQ-0021](tasks/REQ-0021/README.md)(검증 도구와 리허설 가능 여부, 티켓 생성·착수 전). 권장 순서: 리허설 준비 점검 → 검증 도구 → 사용자 판단 → 리허설. 하네스 Bandit 결함은 사용자가 따로 해결. 현황 보고서: [reports/2026-12-05-status.md](reports/2026-12-05-status.md)

## 대기 작업 (2026-12-05 방향성 점검 합의 기준, 알파 단계)

방향 요약: test-architect는 구축기만 맡는다(운영기·Grafana는 별도). 대상은 테스트 없는 제품이다. API 테스트와 공통 UI 조작을 먼저 만들고 FE 페이지별 Spec이 이를 엮는다. 근거는 decisions "방향성 점검 1~3차 합의", 원문은 [REQ-0016 agreements](tasks/REQ-0016/agreements.md)(RA 번호는 이 문서 기준).

1. ~~**REQ-0017 알파 전환: 목적에 맞춘 구조 재편**~~ 완료(2026-12-05). 그 0번이 단계·검토 지점 구조 분석과 역할 정의(선행, 사용자 조건): P0~P7 → 검토 지점 4곳(입고/설계/대상·배정/구현·관문 + 플랜 B 판정) → 검증 → (운영 별도). 단계별 사람·에이전트·스크립트의 역할, 입력·출력 계약
2. **하네스 구조**(RA21): 압축 브리핑·학습 기록·결정 기록(req식) → 항목 단위 계약(kits)으로 P6 하위 에이전트 → 구간별 새 세션
3. **입고 재정의**: 실행 등급 A·B·C(RA1), 데이터 취급 확인(RA6), 기존 테스트 clean-room·미실행(RA12·RA19), 이전 산출물 감지, 플랜 B 목록(RA22)
4. **테스트 구조 재편**: `e2e/api`(도우미 + API 테스트)·`e2e/common`·`e2e/*.spec.ts`, Spec은 단언 없는 도우미만 import(관문 검사, RA18). TS 하나(RA16)
5. **페이지 분석·커버리지 신호**: FE 페이지별 코드 묶음, 페이지가 쓰는 API·공통 조작·코드 커버리지·실행 안 된 핸들러(RA17), 인벤토리 ↔ 코드 커버리지 대조(RA8)
6. **사람용 문서**: `tests-temp/` 바로 아래 README(테스트 안내, RA4)·한국어 종합 보고서 HTML·플랜 B 보고서 HTML, 에이전트 상태는 숨김 폴더(RA15·RA23·RA27)
7. **검증 단계**: 등급별 결함 주입·독립성·관문·커버리지 대조, '검증하지 못한 것' 먼저(RA2·RA20·RA24)
8. **문서 정리**: SPEC 근거 서술 정리(RA11)·§1 범위(운영기 별도), P1 축소(RA12), 결함은 실패 + 재현까지(RA13), P7 깨뜨리기 축소(RA14→검증 단계로)
9. 하네스 JS/TS 보안 어댑터(private-harness 쪽, 이전 4번)
10. 개인 QA·SDET Skills(보류, 기획안 `SKILLS-PLAN.md`)

취소: Python 브라우저 E2E(RA16). 완료: 이전 1·2·3·5번(REQ-0012~0014, 2차 리허설).
