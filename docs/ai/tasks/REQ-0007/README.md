# REQ-0007: 합성 표본 P5 관통

- 상태: 완료
- 목표: 실행 가능한 합성 표본에서 export한 런타임으로 intake→scan→inventory→adapt→생성 테스트 실행까지 끝까지 통과시키고, 단계 간 빈틈을 찾아 고친다

## 완료 조건

- [x] 실행 가능 표본(`tests/fixtures/p5_sample.py`: 서버 + OpenAPI + SDL)과 관통 시험 `tests/test_p5.py`
- [x] export한 런타임 CLI로 전 단계 통과, 독 안 기동, 생성 테스트 2 passed, 독 작업 브랜치에 tests-temp만 커밋, 원본 불변
- [x] 발견한 빈틈 수정: scan의 SDL/연산 문서 구분·"서버 API 소유 후보", vendor 줄바꿈 변환(.gitattributes)·해시 대조 시험
- [x] verify 통과

## 결정

- 2026-12-03: 다음 작업으로 P5 관통 선택(사용자 위임, 추천안). → [decisions.md](../../decisions.md) "P5 관통(REQ-0007)"

## 현재 상태·다음 시작점

완료. 다음 후보: 라우트 스캔(코드에만 있는 REST) / api-blackbox TypeScript / 재export 갱신 / 승격 명령.

## 세션 이력

[sessions/](sessions/)에서 시각·도구별 기록을 확인한다.
- [2026-12-03 Claude](sessions/2026-12-03_055915_UTC_claude_ac8ad364.md): REQ-0006 커밋, P5 관통·빈틈 수정
