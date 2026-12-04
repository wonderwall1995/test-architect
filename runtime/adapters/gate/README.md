# gate (v1)

구간 4(구현·관문)의 구조 관문 검사기. 언어와 상관없이(Python·TS 테스트 모두) 같은 규칙으로 검사하며, Python 표준 라이브러리만 쓴다.

- 적용: `python scripts/ta.py adapt <독> gate` → `tests-temp/gate/`(`check_structure.py`, `gate.json`)
- 실행: `python tests-temp/gate/check_structure.py [--json]` (독 루트에서). 위반이 있으면 종료 코드 1, `gate.json`이 비어 있거나 읽을 수 없으면 2(통과 아님)
- `gate.json`: `layers.<계층>.paths`에 그 계층 테스트 위치를 glob으로 적는다(`tests-temp/` 기준, 예: `"api": {"paths": ["e2e/api/**/*.api.spec.ts"]}, "e2e": {"paths": ["e2e/*.spec.ts"]}`). COVERAGE의 계층 이름과 같아야 한다. `id_pattern`은 인벤토리 ID 형식(기본 `INV-\d{3,}`), `ignore`는 더 뺄 경로
- 검사 내용
  - 인벤토리 ID 중복, 인벤토리 ID가 COVERAGE에 정확히 한 행으로 있는지, COVERAGE의 모르는 ID
  - 상태 값, 차단·보류의 이유, 계층 이름이 `gate.json`에 있는지
  - 완료 행: 테스트 파일이 있고, 그 계층 위치 규칙 안이며, 파일 안에 그 ID가 적혀 있는지
  - 계층 위치 밖의 테스트 파일(`test_*.py`·`*.spec.ts` 등), ID가 없는 테스트 파일, 인벤토리에 없는 ID를 쓰는 테스트
  - TS·JS 테스트가 다른 테스트 파일(`*.spec.ts` 등)을 상대 경로로 import하면 오류(Spec은 단언 없는 도우미만 import)
  - 경고만: 완료로 기록된 ID를 COVERAGE에 없는 다른 파일에서도 다룸
- 빼는 경로: `examples/`, `node_modules/`, `__pycache__/`, `gate/`, `.ta/`
- 승격 뒤에도 상대 경로로 동작한다(검사기 폴더의 상위를 테스트 루트로 본다)
