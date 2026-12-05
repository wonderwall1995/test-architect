# test-architect

**테스트가 없는 웹 제품**에 AI 에이전트가 사람과 대화하며 **테스트 체계**를 세우는 에이전트 하네스입니다. 테스트 체계는 테스트 설계 문서, 인벤토리, 커버리지 작업목록, 테스트 패키지, 작성 규칙, 구조 관문으로 이뤄집니다.

에이전트(Claude Code·Codex)는 이 하네스의 지침(`runtime/`)을 따라 대상 저장소의 **클론** 위에서 일합니다. 원본 저장소와 제품 코드는 고치지 않습니다. 결과물은 승격(promote)할 수 있는 테스트 코드와 사람이 읽는 안내·보고서입니다.

> 상태: **알파**. 구조와 지침, 핵심 도구(입고·정적 점검·인벤토리 추출·어댑터·구조 관문·승격)는 동작합니다. 보고서 생성기, 페이지 분석, 코드 커버리지 측정, 검증 명령은 아직 없습니다(아래 "구현 상태").

---

## 무엇을 만드나

| 결과물 | 설명 |
|---|---|
| 테스트 코드 | API 테스트와 FE 페이지별 Spec(Playwright, TypeScript). 병렬·독립 실행을 목표로 한다 |
| 테스트 설계·구조 문서 | 판정 기준, 인벤토리(무엇을 덮어야 하나), 커버리지 작업목록, 작성 규칙, 결정 기록 |
| 사람용 안내·보고 | 테스트 안내(README), 검토 지점용 보고 |

**하지 않는 것**
- 제품 코드 수정과 원본 저장소 반영(push·PR)
- 운영기: 무인 실행, 측정값 수집, 대시보드
- diff 기반 QA 체크리스트 생성

---

## 생성 구조

### 1. 독(dock): 클론 위의 작업 공간

```text
<런타임 폴더>/                     ← export한 runtime/. 여기서 에이전트를 켠다
  AGENTS.md  playbooks/  templates/  adapters/  scripts/
  docks/<대상>/                     ← 대상 저장소의 클론(작업 브랜치, push 주소 차단, Git 훅 차단)
    (제품 코드 — 읽기만)
    tests-temp/                     ← 하네스가 만드는 모든 것. 이 폴더 밖은 바꾸지 않는다
```

- 입고(intake)할 때 다음을 한 번에 처리합니다.
  - 대상을 `docks/<이름>/`에 클론하고 작업 브랜치(`test-architect/work`)를 만든다.
  - origin의 push 주소를 막는다.
  - 독의 Git 훅을 끈다(`core.hooksPath`).
  - `tests-temp/`의 줄바꿈을 LF로 고정한다.
- `ta.py check`는 다음을 위반으로 잡습니다.
  - `tests-temp/` 밖의 변경
  - Git 설정·훅의 변조(설치 스크립트가 `core.hooksPath`를 바꾸는 경우 등)
- 결과를 정식으로 채택하려면 승격(`ta.py promote`)합니다. `tests-temp/`를 `tests/`로 옮기거나 기존 폴더에 합치며, `git mv` 스테이징까지만 합니다.

### 2. `tests-temp/`: 사람용 + 패키지 + 에이전트 상태

```text
tests-temp/                         (승격 후 tests/)
  README.md                         사람용 테스트 안내: 구성, 실행, 추가 방법, 기능별 목록, 검증 상태
  package.json  package-lock.json   @playwright/test 버전 고정, Node 20+
  playwright.config.ts              프로젝트 api(브라우저 없음) / e2e(Desktop Chrome)
  e2e/
    api/                            API 호출·시드·정리 도우미(단언 없음) + API 테스트 *.api.spec.ts
    common/                         설정·fixture, 공통 UI 조작(로그인 등, 단언 없음)
    <페이지>.spec.ts                 FE 페이지 하나에 Spec 하나. api 도우미와 common만 import
  gate/                             구조 관문(check_structure.py, gate.json)
  .ta/                              에이전트 상태(대화가 끊겨도 여기서 이어 간다)
    INTAKE.md  SPEC.md  INVENTORY.md  COVERAGE.md  BUGS.md  LEARNINGS.md
    decisions/  rules/  manifest.json
```

- **분할 정복:** 업무 로직은 API 테스트가 덮습니다. 화면 연결(그려짐, 입력 검증, 올바른 API 호출, 결과·빈 상태·오류 표시)은 페이지 단위 Spec이 덮습니다. 페이지 사이에서만 드러나는 흐름은 위험도가 높은 몇 개의 얇은 여정으로 덮습니다.
- **도우미와 테스트 분리:** Spec은 단언이 없는 도우미만 import합니다. 테스트 파일끼리 import하지 않으므로 병렬·독립으로 실행할 수 있습니다(관문이 검사).
- **설정:** 환경변수로만 받습니다(`TA_API_BASE_URL`, `TA_WEB_BASE_URL`, `TA_GRAPHQL_PATH` 등). 표본 값을 기본값으로 두지 않고, 값이 없으면 skip이 아니라 오류로 끝납니다.
- **ID로 연결:** 모든 테스트는 인벤토리 ID(`INV-012` 등)를 이름·태그·주석에 적습니다. 관문은 이 ID로 "인벤토리 ↔ 작업목록 ↔ 테스트 파일" 연결을 검사합니다.

---

## 생성 방식

### 구간과 검토 지점

```text
구축 ─ 구간1 입고 ◆ ─ 구간2 설계 ◆ ─ 구간3 대상·배정 ◆ ─ 구간4 구현·관문 ◆ ─► 검증 ─► [승격] ─► (운영: 범위 밖)
◆ 검토 지점: 사람이 결정한다 · 위험 항목은 어느 구간에서든 즉시 멈춘다
```

| 구간 | 에이전트가 하는 일 | 검토 지점에서 사람이 정하는 것 |
|---|---|---|
| 1 입고 | 클론, 분류 축 판정(언어·API 형식·UI·저장소 형태 등), 설치·기동 시도. 기존 테스트는 clean-room(실행·참고 안 함) | 실행 등급(A 로컬 기동·계측 가능 / B 화면만 / C 불가), 데이터 취급, 이전 산출물 처리 |
| 2 설계 | 인터뷰: 목표·범위, 환경, 외부 의존의 mock 경계, 쓰기 안전, 판정 기준 | 판정 기준, 환경, 범위(남은 "제안" 0) |
| 3 대상·배정 | 인벤토리 전수 추출(OpenAPI → GraphQL SDL → 클라이언트 연산 → 코드 라우트 → 화면)과 위험도, 계층 배정, 페이지 분석과 Spec 엮기 계획 | 위험 항목, 우선순위, Spec 엮기 |
| 4 구현·관문 | 관통(얇은 대상 하나로 하네스 증명) → API 도우미·테스트 → 공통 조작 → 페이지 Spec, 구조 관문 | 결과, 엮기 변경 제안, 플랜 B 판정 |
| 검증 | 결함 주입(합격 기준), 독립성(순서 섞기·병렬·반복), 관문 확인, 커버리지 대조. 보고서 맨 위에 "검증하지 못한 것" | 승격 여부 |

- 단계 번호 P0~P7은 에이전트의 내부 절차입니다. 사람에게는 구간과 검토 지점만 보입니다.
- 독의 커밋 메시지는 `test-architect: 구간N <이름>`입니다. 상태는 대화 기억이 아니라 `.ta/` 문서에 둡니다.

### 역할 경계

- **사람:** 결정만 합니다(검토 지점, 승격, 위험 항목).
- **에이전트:** 판단하고 작성합니다(보정, 배정, 테스트 코드, 질문). 결정은 `.ta/decisions/`에 남깁니다.
- **스크립트:** 결정적인 일만 합니다(추출, 점검, 관문, 승격). 같은 입력이면 같은 결과가 나옵니다.

### 원칙

1. **제품 코드를 고치지 않는다.** 결함은 실패 사실과 재현 테스트(`test.fail` + BUG 번호)까지만 남기고, 원인 조사는 기본으로 하지 않는다.
2. **단언을 약하게 해서 통과율을 올리지 않는다.** 대량 생성 → 단언 완화 → 폐기의 실패를 피한다. 관통 구현으로 하네스를 먼저 증명하고, 항목을 하나씩 만든다.
3. **코드 커버리지는 빈 곳을 찾는 신호일 뿐이다.** 합격은 판정 기준 충족과 결함 주입 검출로 판정한다.
4. **모르는 것을 통과로 바꾸지 않는다.** 미지원, 실행 불가, 판단 불가는 그대로 기록한다.
5. **비밀값을 다루지 않는다.** 비밀 파일은 어떤 방식으로도 열지 않고, 응답 값을 픽스처·보고서에 옮기지 않는다. 기본은 일회용·로컬 데이터만 쓰는 것이다.
6. **확인한 것과 추정한 것을 구분해 기록한다.**

### 어댑터

| | 어댑터 | 내용 |
|---|---|---|
| v1 | `web-ts` | `tests-temp/`를 Playwright(TypeScript) 패키지로 만든다(위 구조) |
| v1 | `gate` | 구조 관문: ID 연결, 테스트 위치, 테스트끼리 import 금지. 빈 설정은 통과가 아니라 오류 |
| v1 | `inventory` | 추출기: OpenAPI, GraphQL SDL·인트로스펙션, 클라이언트 `.graphql`, Express·FastAPI 라우트 추정 |
| v2 | `integration`, `disposable-db`, `mobile-*`, `api-python` | 미지원. 어댑터 없이 원칙과 계층 판정 규칙으로 다룬다 |

---

## 사용 방법

요구 사항: Git, Python 3.10+(하네스 스크립트는 표준 라이브러리만 사용), Node 20+(생성 테스트 실행).

```bash
# 1. 런타임을 빈 폴더로 내보낸다(이 저장소 밖)
python scripts/export_runtime.py ../my-ta-runtime

# 2. 그 폴더에서 에이전트(Claude Code 또는 Codex)를 켜고 대상을 준다
#    Claude Code: /ta <대상 저장소 URL 또는 경로>
#    에이전트가 runtime/AGENTS.md와 playbooks/를 따라 구간별로 진행하고, 검토 지점마다 묻는다

# 직접 쓰는 명령(에이전트가 실행)
python scripts/ta.py intake <URL|경로> --name <독>   # 입고
python scripts/ta.py scan <독>                       # 정적 점검
python scripts/ta.py inventory <독>                  # 인벤토리 초안
python scripts/ta.py pages <독>                      # 페이지 분석 초안(라우트 → 페이지 → 사용 API → 인벤토리 ID)
python scripts/ta.py adapt <독> web-ts               # 테스트 패키지
python scripts/ta.py adapt <독> gate                 # 구조 관문
python scripts/ta.py check <독>                      # 구조·바깥 변경 검사
python scripts/ta.py brief <독>                      # 새 세션용 요약(.ta/BRIEF.md)
python scripts/ta.py report <독>                     # 사람용 보고서(report.html·report-planb.html)
python scripts/ta.py decide|learn|set <독> ...        # 결정·학습·실행 등급 기록
python scripts/ta.py promote <독> --dry-run          # 승격 계획
```

---

## 저장소 구성 (개발)

```text
runtime/        내보내는 런타임(지침·playbook·양식·어댑터·스크립트)
scripts/        export_runtime.py(런타임 내보내기)
tests/          하네스 회귀 시험(합성 표본, 합성 API·화면 서버). tests/v2는 v2 어댑터 시험
rehearsal/      리허설 평가(기준표 rubric.json, 세션 기록·독 산출물로 HTML 리포트를 만드는 report.py)
docs/spec/      SPEC.md, alpha-structure.md(알파 구조·역할·폴더), redeploy.md
docs/ai/        개발 기록(context·decisions·handoff, 요청별 작업 기록 tasks/REQ-*)
SKILLS-PLAN.md  QA·SDET 스킬 묶음 초기 기획(미구현)
```

```bash
python -m unittest discover -s tests            # 회귀 시험
TA_ADAPTER_TS_MODULES=<@playwright/test가 설치된 node_modules> \
  python -m unittest tests.test_adapt tests.test_p5   # TS 실제 실행(Playwright Chromium 필요)
```

## 구현 상태

- **동작함:**
  - 입고(이전 산출물 감지 포함), 정적 점검, 인벤토리 추출, 페이지 분석(React Router·Next.js·Vue Router, 추정), web-ts 패키지, 구조 관문, check, doctor, 승격
  - 검토 지점용 보고서(`report`), 새 세션용 브리프(`brief`), 결정·학습·실행 등급 기록(`decide`·`learn`·`set`), 플랜 B 목록·적용 기록
  - 런타임 export
  - 리허설 평가 리포트
- **사람·에이전트가 판단하고 도구는 기록만 함:** 실행 등급 판정, 데이터 취급 확인, 플랜 B 적용
- **아직 없음:**
  - 코드 커버리지 측정
  - 검증 명령(결함 주입, 독립성)
- **실사용 검증:** 공개 오픈소스 웹 앱으로 리허설을 두 번 했다(알파 이전 구조). 알파 구조로는 아직 리허설하지 않았다.

## 라이선스

라이선스를 두지 않았습니다(모든 권리 보유). `runtime/vendor/yaml`은 PyYAML(MIT)이며, 원본 라이선스는 해당 폴더에 있습니다.
