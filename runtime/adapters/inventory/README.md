# inventory

v1 지원(2026-12-03): `python scripts/ta.py inventory <독>` (구현은 `scripts/inventory.py`, 템플릿 파일 없음).

| 근거 | 처리 |
|---|---|
| OpenAPI 3.x·Swagger 2 (YAML·JSON) | 경로 × 메서드. 태그→영역, summary→기능, 전역·연산 security→인증 표시, deprecated |
| GraphQL SDL (.graphql·.gql·.graphqls) | 여러 파일을 합쳐 schema {} 루트 매핑과 extend type 반영, 루트 필드별 행 |
| 인트로스펙션 JSON (`__schema`) | 루트 타입 필드별 행 |
| 클라이언트 .graphql 문서 | 연산별 행(최상위 필드 기록, 프래그먼트 안 필드는 세지 않음) |
| Express 코드 라우트(JS/TS) | 라우터·`.route()` 체인·`use` 마운트·import/export·`require().default`를 그래프로 엮어 앱 기준 전체 경로. 앱에 닿지 않으면 마운트 미확인 |
| FastAPI 코드 라우트 | ast로 `FastAPI`/`APIRouter(prefix=)`·데코레이터·`api_route`·`include_router(prefix=)`·import 해석 |
| codegen·graphqlrc 원격 스키마 | 차단으로 기록(주소는 옮기지 않음) |

- 위험도 초안: 쓰기 또는 권한·금전·외부 발신 관련 이름은 높음, 인증이 필요한 읽기는 중간, 나머지는 낮음.
- 파일 하나의 해석 오류는 그 파일만 오류로 기록하고 계속한다.
- 코드 라우트: 테스트 파일(`__tests__`·`*.test.*`·`tests/` 등)은 제외, OpenAPI에 같은 라우트가 있으면 새 행 대신 "코드 라우트 확인" 비고, 인증 미들웨어·`Depends` 이름으로 "인증 필요(추정)". 조건부 마운트·런타임 등록은 구분하지 못한다.
- 이후: 다른 프레임워크(Nest·Flask·Django·Next API 라우트 등), 화면 정의 스캔.
