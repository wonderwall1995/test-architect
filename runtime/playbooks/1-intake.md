# 구간 1 입고 (P0·P1)

목표: 원본과 분리된 클론을 만들고, 대상을 판정해 실행 등급을 정한다.
입력: 대상 저장소 URL 또는 로컬 경로, 독 이름. 출력: `tests-temp/.ta/INTAKE.md`, `intake-scan.json`, `manifest.json`.

> 구간을 시작할 때 `python scripts/ta.py brief <독>`을 실행하고 `.ta/BRIEF.md`부터 읽는다(새 세션이면 필수).

## P0 클론

1. 사용자에게 대상 저장소 URL 또는 로컬 경로와 독 이름(소문자·숫자·.-_)을 받는다. 인증이 필요한 URL이면 토큰을 대화나 명령에 넣지 말고 사용자의 Git 자격 증명 설정을 쓰게 한다.
2. 실행: `python scripts/ta.py intake <URL|경로> --name <이름> [--branch <작업 브랜치>]`
   - 클론 위치는 `docks/<이름>/`, 기본 작업 브랜치는 `test-architect/work`다.
   - origin push 주소를 막는다. 사용자가 직접 push하려면 `git -C docks/<이름> remote set-url --push origin <원래 주소>`로 되돌린다.
   - `tests-temp/`에 사람용 `README.md`와 에이전트 상태 `.ta/`(양식, `manifest.json`)를 만든다.
   - 대상 저장소의 Git 훅을 끄고(`core.hooksPath=.git/ta-hooks-disabled`), `tests-temp/` 줄바꿈을 LF로 고정한다(독 로컬 설정이라 커밋되지 않음).
3. 같은 이름의 독이 있거나 대상에 이미 `tests-temp/`가 있으면 멈추고 사용자에게 보고한다. 덮어쓰거나 지우지 않는다.
   - 대상에 test-architect의 이전 산출물(`.ta/manifest.json`이 있는 폴더, 승격된 `tests/` 포함)이 있으면 intake 출력의 `previous_artifacts`에 나온다. 사용자에게 고르게 한다. 고를 것은 ① 이어가기(doctor로 점검) ② 새로 만들기(이전 것은 비교용으로만) ③ 중단이다.

## P1 판정

1. `python scripts/ta.py scan <독>`으로 정적 점검을 한다. 결과(`.ta/intake-scan.json`)는 의존 이름과 파일 구성으로 낸 추정이다. 근거 파일을 직접 읽어 확인하고 고친다.
2. 비밀 파일(scan의 `secret_files_present`: `.env`·`.npmrc`·예시 파일 등)은 어떤 방식으로도 열지 않고, 있다는 사실만 기록한다. 토큰 줄을 걸러 출력하거나 앞 몇 줄만 읽는 것도 여는 것이다. 설정 내용이 꼭 필요하면 사용자에게 묻는다. `secret_named_code`(이름만 걸린 소스 코드)는 동작 확인을 위해 읽어도 되지만 리터럴 값은 옮기지 않는다.
3. 분류 축 10개를 판정하고 근거를 붙인다. 모노레포는 패키지마다 판정한다.
4. **기존 테스트는 clean-room으로 다룬다.** 위치와 개수만 기록하고, 실행하지 않는다. 테스트를 만들 때 참고하지 않고, 범위를 줄이는 근거로도 쓰지 않는다. 사용자가 명시하면 "읽기만 허용"으로 푼다.
5. 설치·빌드·기동을 시도해 **실행 등급**을 정한다.
   - A: 서버와 화면을 로컬에서 띄우고 계측할 수 있다.
   - B: 화면만 띄울 수 있다(서버는 공유 환경이거나 기동 불가).
   - C: 실행할 수 없다.
   - 설치는 스크립트 끄기 옵션(npm·pnpm·yarn의 `--ignore-scripts`)으로 한다. 필요한 생성 단계(`prisma generate`·`patch-package` 등)는 이름을 확인한 뒤 따로 실행한다. `HUSKY=0` 같은 환경변수가 먹힐 거라고 가정하지 않는다.
   - 설치 뒤에는 `ta.py check`로 Git 설정·훅이 바뀌지 않았는지 본다. 추적 파일이 바뀌면(잠금 파일 갱신 등) 되돌리고 기록한다.
   - 사설 의존·비밀값·외부 서버 때문에 실패하면 차단 요인으로 기록한다. 우회하려고 제품 코드나 설정을 고치지 않는다.
6. **데이터 취급 확인 후보**를 정리한다. 어느 환경에 붙는지(일회용·로컬 / 공유), 응답 값을 픽스처나 보고서에 저장하는지, 민감 필드를 가리는지를 적는다. 기본값은 "일회용·로컬 데이터만 쓰고 응답 값은 저장하지 않음"이다.
7. Windows 함정: Git Bash는 `/`로 시작하는 인자(`/graphql`, `docker run --tmpfs /var/...`)를 파일 경로로 바꾼다. 이럴 때는 `MSYS_NO_PATHCONV=1`을 준다. 한글이 든 JSON은 콘솔로 다시 출력하지 말고 UTF-8로 파일을 읽는다.

## 검토 지점 1

0. `python scripts/ta.py report <독>`으로 `tests-temp/report.html`을 만들어 사용자에게 열어 보게 한다.
1. 사용자에게 판정 요약을 보여 주고 다음을 결정받는다.
   - 실행 등급
   - 데이터 취급
   - 이전 산출물 처리(있을 때)
2. 실행 등급과 데이터 취급은 `python scripts/ta.py set <독> execution_grade=A|B|C data_env=local|shared data_store_responses=no|yes data_masking=yes|no`로 manifest에 기록한다. 결정마다 `python scripts/ta.py decide <독> --title ... --decision ... --reason ... --segment 1 --status 확정 --by "사람"`으로 기록을 남긴다.
3. `ta.py check`를 통과시킨 뒤 `tests-temp/`만 커밋한다. 커밋 메시지는 `test-architect: 구간1 입고`.

종료 조건: 모든 분류 축에 판정 또는 "불명"과 그 이유가 있고, 검토 지점 1의 결정이 기록돼 있다. 다음은 `playbooks/2-design.md`.
