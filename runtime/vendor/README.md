# vendor

런타임이 설치 없이 쓰는 제3자 코드. 수정하지 않고 원본 그대로 둔다.

## yaml (PyYAML 6.0.4, MIT)

- 용도: OpenAPI YAML 읽기(`scripts/inventory.py`). `yaml.safe_load`만 쓴다(임의 객체 생성 금지).
- 출처: PyPI `pyyaml-6.0.4-cp312-cp312-win_amd64.whl` sha256 `131d11bd9b60d705a6388366d77ed67850995a4d2be85fe149785a257c17e531` 에서 순수 Python 파일만 추출(2026-12-03). C 확장(`_yaml*.pyd`)과 이를 쓰는 `cyaml.py`는 제외했다. `__init__.py`는 cyaml이 없으면 순수 Python으로 동작한다.
- 라이선스: `yaml/LICENSE`.
- 취약점 대조: 하네스 의존성 스캔(pip-audit)은 vendor 코드를 자동 감사하지 않는다. 갱신 시와 주기적으로 PyYAML 6.0.4의 공개 취약점을 확인한다.
- 갱신: 새 wheel에서 같은 방법으로 추출하고 이 파일의 버전·해시와 아래 파일 해시를 바꾼 뒤 회귀 시험을 돌린다.

### 파일 sha256

```text
8d3928f9dc4490fd635707cb88eb26bd764102a7282954307d3e5167a577e8a4 yaml/LICENSE
c3033ab8f4197fd044ed55d20afc3f45773c18afbf66d85e1997386a5c911a86 yaml/__init__.py
fcaa37d16afa783594794a5ab94193dcb720f503c19ce3d59539c8311189f453 yaml/composer.py
aaad544d91634d2c1b8b7d89642184829994ff429a5ea539b0911fa03d95d4c5 yaml/constructor.py
3cb72d66563064ba7b5e679477046ebf89d8399d940670c8532f3e94a7cb17ea yaml/dumper.py
8e086d694ede170837d5b1b407b45979aff6f40762f422a65eafd08e04290a44 yaml/emitter.py
021f73fada072546c4f63f8cf18a7181244ce4280b09cc15cc980b2d1176171a yaml/error.py
e74fd392c810884e2ea7e94aa3f57e9c1cbeb402319083d0c58e6a0e1282787c yaml/events.py
5156becc8aa6905482218abf3e04869b835226db4763645fff3438fdbd5f1cdd yaml/loader.py
80f28d8fca4a09d87677882bde021820d9cf39a3b11a12405226211919cf13ce yaml/nodes.py
8a55a9e6fbe0a07146cef3990c8b45a068c3e83e369e1959ad9ca30306b4a09a yaml/parser.py
d1d9b38ab3a20c6e17a38d519ee412ecaf6b918df18c78956ac7c330d4ea08dc yaml/reader.py
22e58ff9c016f6c1ca1274b4802a926bcf78935060e1c813c5a0f021c6d143e6 yaml/representer.py
f4bf9561f9b89961f1503d558385fbae30d12bfed565de9bf76c33abb63620a6 yaml/resolver.py
60433788b652690c17710460da5d91e0c753d3318fd85f5e1e42862a71f25906 yaml/scanner.py
0a1b85826854d35863e31808f0668abfabdf33606e8f06bd8bb7761401e3edc0 yaml/serializer.py
953408cd2570f0c83dc2fe39f7e4e388e41eeb05738aa69196a5f6ffcf6ba79e yaml/tokens.py
```
