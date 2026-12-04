---
name: ta
description: test-architect 런타임을 시작하거나 이어간다. 대상 저장소 입고, 독 상태 확인, 구간(입고·설계·대상·배정·구현·관문)과 검증 진행에 쓴다.
---

# test-architect 시작·이어가기

1. 이 런타임 폴더(`runtime/`)의 `AGENTS.md`를 읽고 금지 사항을 확인한다.
2. `python scripts/ta.py status`로 독 목록을 본다.
3. 인자로 대상 저장소 URL·경로가 오면 `playbooks/1-intake.md`를 따른다. 독 이름이 오면 `python scripts/ta.py doctor <독>`으로 런타임과 맞는지 확인한 뒤(AGENTS.md "시작" 3번) 그 독의 `tests-temp/.ta/COVERAGE.md`와 상태 문서를 읽고 해당 구간 playbook으로 이어간다(구간·검토 지점은 AGENTS.md "구조"). 인자가 없으면 새 대상 입고인지 기존 독 이어가기인지 묻는다.
