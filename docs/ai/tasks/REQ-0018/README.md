# REQ-0018: 공개 저장소 게시

- 상태: 인수인계 대기
- 목표: test-architect를 공개 Git 저장소로 게시한다. 생성 구조와 방식 중심의 README를 쓰고, 게시 전에 개인정보·로컬 경로·하네스 연결 파일을 점검한다

## 완료 조건

- [x] 게시 전 점검: 커밋 작성자 이메일, 로컬 경로(requirements 주석·문서), 하네스 연결 파일, 개발 기록 → 사용자 결정
- [x] README(생성 구조·방식 중심, 사용 방법은 짧게)
- [x] `scripts/export_public.py`(연결 파일 제외, 금지어 점검)와 시험
- [x] 공개 사본 생성·점검(<공개 사본 폴더>, 파일 150개, 사본만으로 회귀 시험 OK) → 사용자 최종 확인: **비공개로 먼저** → `wonderwall1995/test-architect` private 생성·push(main, 커밋 1개)
- [ ] 사용자가 GitHub에서 확인한 뒤 공개로 전환(`gh repo edit wonderwall1995/test-architect --visibility public --accept-visibility-change-consequences`)

## 결정

[decisions.md](../../decisions.md) 2026-12-05 "공개 저장소(REQ-0018)": 개발 기록까지 공개, 연결 파일만 제외, 라이선스 없음, 작성자 주소 그대로, 저장소 `wonderwall1995/test-architect`.

## 현재 상태·다음 시작점

작업 생성. 세션 기록과 실제 Git 상태를 확인한다.

## 세션 이력

[sessions/](sessions/)에서 시각·도구별 기록을 확인한다.
