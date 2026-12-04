# 런타임 갱신: 독을 새 런타임으로 옮기기

런타임을 고친 뒤 기존 독(예: 리허설 독)을 이어서 쓰는 절차. 내보낸 폴더를 제자리에서 덮어쓰지 않는다(사용자 수정·독이 섞임). 독은 자기 Git 저장소라 폴더째 옮기면 된다.

1. 이전 런타임 세션을 끝낸다(같은 독에 두 세션이 쓰지 않게).
2. 독에 커밋하지 않은 `tests-temp/` 변경이 없는지 본다: `git -C <이전 런타임>/docks/<독> status --short`. 있으면 이전 세션에서 정리하거나 그대로 옮긴다(옮겨도 내용은 유지됨).
3. 새 빈 폴더로 export: `python scripts/export_runtime.py <새 폴더>` (개발 저장소에서).
4. 독을 옮긴다: `<이전 런타임>/docks/<독>` → `<새 폴더>/docks/<독>`. 이전 런타임 폴더는 지우지 않고 남겨 둔다(비교·복구용).
5. 새 폴더에서: `python scripts/ta.py doctor <독>` → 보고를 확인 → `python scripts/ta.py doctor <독> --apply` → `python scripts/ta.py check <독>`.
   - 고치는 곳은 독의 Git 로컬 설정(`core.hooksPath`, `.git/info/attributes`)과 `tests-temp/` 안뿐이다. 커밋하지 않는다.
   - 자동으로 고치지 않는 항목: 설치 스크립트가 바꾼 `core.hooksPath`, 이전 런타임에서 에이전트가 지어 쓴 SPEC 계층 판정 규칙(양식 절로 바꾸고 다르게 쓸 내용은 결정 로그로 옮긴 뒤 사용자 확인).
6. 새 폴더에서 에이전트를 켜고 독 이름으로 이어간다(`/ta <독>`). 런타임이 바뀌어 이전 결정과 맞지 않는 것(예: 지원 어댑터가 달라짐)은 에이전트가 결정 로그에 "제안"으로 올리고 사용자 확인을 받는다.

점검 항목(`doctor`): 입고 런타임 기록(`manifest.json` `runtime_origin`), 독 훅 차단, `tests-temp` LF 고정, SPEC 계층 판정 규칙 절, 기록된 어댑터 경로, `check`.
