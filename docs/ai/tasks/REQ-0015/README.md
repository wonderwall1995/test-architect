# REQ-0015: 리허설 평가 기준표와 HTML 리포트

- 상태: 완료
- 목표: 리허설 세션 기록과 독 산출물에서 지표를 반자동으로 모아 기준별 3단계 임계값으로 판정하고, 로그까지 담은 로컬 HTML 리포트를 만든다. v1 범위(웹 바깥 계층) 결정도 기록한다

## 완료 조건

- [x] `rehearsal/rubric.json`: 안전(관용 없음)·진행·산출물·정보 26개 기준, 통과/경고 조건, 변경 이력
- [x] `rehearsal/report.py`: 세션 기록·독에서 자동 지표, 수동 점수 병합, 판정, 이전 결과 비교, HTML(판정표·타임라인·근거·질문·독 산출물·지표·도구·전체 로그·기준표)과 result.json
- [x] 개인정보: 계정·환경 정보 제외, 비밀 파일 접근 결과 생략, 저장소 안 출력 거부
- [x] 1차 리허설 기준선: 세션 기록 + 회고 기반 수동 점수(`rehearsal/baselines/rehearsal1-scores.json`)
- [x] 시험 `tests/test_rehearsal_report.py`(5개)
- [x] v1 범위 결정 기록(SPEC·context·decisions·adapters README)

## 결정

[decisions.md](../../decisions.md) 2026-12-04 "v1 범위", "리허설 평가(REQ-0015)".

## 현재 상태·다음 시작점

완료. 1차 기준선 리포트는 scratchpad에만 생성(저장소 밖). 2차 리허설(`ta-rehearsal2`)이 끝나면 report.py로 평가하고, 수동 점수와 경계값을 사용자와 논의한다.

## 세션 이력

- [2026-12-04 claude](sessions/2026-12-04_031614_UTC_claude_c06af665.md) — 설계·구현·1차 기준선
