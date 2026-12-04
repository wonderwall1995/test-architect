"""알파 운영 도구: 결정·학습 기록, 상태 필드, 새 세션용 브리프, 사람용 보고서. Python 표준 라이브러리만 쓴다.

ta.py가 독 경로를 확인한 뒤 이 함수들을 부른다. 모두 독의 tests-temp/ 안에만 쓴다.
"""
from __future__ import annotations

import html
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

DECISION_STATUSES = ("제안", "확정", "폐기")
SET_FIELDS = {
    "execution_grade": ("A", "B", "C"),
    "data_env": ("local", "shared"),
    "data_store_responses": ("no", "yes"),
    "data_masking": ("yes", "no"),
}
SEGMENTS = {1: ("입고", "playbooks/1-intake.md"), 2: ("설계", "playbooks/2-design.md"),
            3: ("대상·배정", "playbooks/3-targets.md"), 4: ("구현·관문", "playbooks/4-build.md")}
TESTS_START, TESTS_END = "<!-- ta:tests:start -->", "<!-- ta:tests:end -->"


class OpsError(Exception):
    pass


# ---------- 공통 ----------

def now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def table(text: str, header: str) -> list[list[str]]:
    """header로 시작하는 마크다운 표의 데이터 행."""
    rows, inside = [], False
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            if inside:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if not inside:
            inside = bool(cells) and cells[0] == header
            continue
        if all(set(c) <= set("-: ") for c in cells):
            continue
        if any(cells):
            rows.append(cells)
    return rows


def field(text: str, label: str) -> str:
    m = re.search(rf"^- {re.escape(label)}:\s*(.*)$", text, re.M)
    return m.group(1).strip() if m else ""


def load_manifest(state: Path) -> dict:
    try:
        data = json.loads(read(state / "manifest.json") or "{}")
    except json.JSONDecodeError as exc:
        raise OpsError(f"manifest.json 해석 실패: {exc}") from exc
    if not isinstance(data, dict):
        raise OpsError("manifest.json 최상위는 객체여야 합니다")
    return data


def save_manifest(state: Path, data: dict) -> None:
    (state / "manifest.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def git_subjects(dest: Path, limit: int = 100) -> list[tuple[str, str]]:
    try:
        out = subprocess.run(["git", "-C", str(dest), "log", f"-{limit}", "--date=iso-strict", "--pretty=%ad\t%s"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return []
    return [tuple(line.split("\t", 1)) for line in out.splitlines() if "\t" in line]


def segment_state(dest: Path) -> dict:
    """독 커밋 메시지로 끝낸 구간을 찾는다(test-architect: 구간N / 검증 / 승격)."""
    done, verified, promoted = 0, False, False
    for _, subject in git_subjects(dest):
        if not subject.startswith("test-architect:"):
            continue
        for n in re.findall(r"구간\s*([1-4])", subject):
            done = max(done, int(n))
        verified = verified or "검증" in subject
        promoted = promoted or "승격" in subject
    if promoted:
        nxt = "승격됨(구축 끝)"
    elif verified or done >= 4:
        nxt = "검증: playbooks/verify.md" if not verified else "승격 결정(playbooks/verify.md 승격 절)"
    else:
        name, path = SEGMENTS[done + 1]
        nxt = f"구간{done + 1} {name}: {path}"
    return {"done": done, "verified": verified, "promoted": promoted, "next": nxt}


# ---------- 결정·학습·필드 ----------

def decisions(state: Path) -> list[dict]:
    out = []
    for p in sorted((state / "decisions").glob("D-*.md")):
        text = read(p)
        out.append({"id": p.name.split("-", 2)[0] + "-" + p.name.split("-", 2)[1], "file": p.name,
                    "title": (re.search(r"^# (?:D-\d+\s*)?(.*)$", text, re.M) or [None, p.stem])[1],
                    "status": field(text, "상태"), "segment": field(text, "구간"), "date": field(text, "날짜")})
    return out


def decide(state: Path, title: str = "", decision: str = "", reason: str = "", alternatives: str = "",
           by: str = "에이전트 제안", segment: str = "", status: str = "제안", supersedes: str = "",
           update: str = "") -> dict:
    folder = state / "decisions"
    folder.mkdir(parents=True, exist_ok=True)
    if status not in DECISION_STATUSES:
        raise OpsError(f"상태는 {'/'.join(DECISION_STATUSES)} 중 하나: {status}")
    if update:
        hits = sorted(folder.glob(f"{update}-*.md"))
        if not hits:
            raise OpsError(f"결정 기록이 없습니다: {update}")
        text = read(hits[0])
        text, n = re.subn(r"^- 상태:.*$", f"- 상태: {status}", text, count=1, flags=re.M)
        if not n:
            raise OpsError(f"상태 줄이 없습니다: {hits[0].name}")
        text = text.rstrip("\n") + f"\n- 변경: {now()} 상태 → {status}" + (f" ({by})" if by else "") + "\n"
        hits[0].write_text(text, encoding="utf-8")
        return {"id": update, "status": status, "file": hits[0].name}
    if not title or not decision:
        raise OpsError("새 결정에는 --title과 --decision이 필요합니다")
    nums = [int(m.group(1)) for p in folder.glob("D-*.md") if (m := re.match(r"D-(\d+)", p.name))]
    did = f"D-{(max(nums) + 1) if nums else 1:03d}"
    slug = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").lower()[:40] or "decision"  # 파일 이름은 ASCII(제목은 본문에)
    body = [f"# {did} {title}", "", f"- 상태: {status}", f"- 구간: {segment}", f"- 날짜: {now()}", f"- 누가: {by}",
            f"- 결정: {decision}", f"- 이유: {reason}", f"- 대안: {alternatives}"]
    if supersedes:
        body.append(f"- 대체: {supersedes}")
    path = folder / f"{did}-{slug}.md"
    path.write_text("\n".join(body) + "\n", encoding="utf-8")
    return {"id": did, "status": status, "file": path.name}


def learn(state: Path, text: str, segment: str = "") -> dict:
    if not text.strip():
        raise OpsError("기록할 내용이 비어 있습니다")
    path = state / "LEARNINGS.md"
    body = read(path) or "# 학습 기록\n\n"
    line = f"- {now()[:10]} · 구간{segment or '?'} · {text.strip()}"
    body = re.sub(r"\n-\s*\n?$", "\n", body.rstrip("\n") + "\n")  # 양식의 빈 "-" 줄 정리
    path.write_text(body.rstrip("\n") + "\n" + line + "\n", encoding="utf-8")
    return {"added": line}


def set_fields(state: Path, pairs: list[str]) -> dict:
    manifest = load_manifest(state)
    changed = {}
    for pair in pairs:
        if "=" not in pair:
            raise OpsError(f"key=value 형식이어야 합니다: {pair}")
        key, value = (x.strip() for x in pair.split("=", 1))
        if key not in SET_FIELDS:
            raise OpsError(f"설정할 수 없는 키: {key}. 가능: {', '.join(SET_FIELDS)}")
        if value not in SET_FIELDS[key]:
            raise OpsError(f"{key} 값은 {'/'.join(SET_FIELDS[key])} 중 하나: {value}")
        changed[key] = value
    manifest.setdefault("intake_review", {}).update(changed)
    manifest["intake_review"]["updated"] = now()
    save_manifest(state, manifest)
    return {"intake_review": manifest["intake_review"]}


# ---------- 상태 모으기 ----------

def collect(dest: Path, state: Path) -> dict:
    manifest = load_manifest(state)
    cov_text = read(state / "COVERAGE.md")
    inv = [r for r in table(read(state / "INVENTORY.md"), "ID") if r and r[0]]
    cov = [r + [""] * (5 - len(r)) for r in table(cov_text, "인벤토리 ID") if r and r[0]]
    weave = [r + [""] * (6 - len(r)) for r in table(cov_text, "페이지") if r and r[0]]
    status = {}
    for r in cov:
        status[r[3]] = status.get(r[3], 0) + 1
    done_ids = {r[0] for r in cov if r[3] == "완료"}
    risky_open = [r for r in inv if len(r) > 5 and r[5] == "높음" and r[0] not in done_ids]
    spec_open = [r[0] for r in table(read(state / "SPEC.md"), "번호")
                 if len(r) > 3 and r[0].startswith("D-") and r[1] and "제안" in r[3]]  # 양식의 빈 예시 행은 제외
    decs = decisions(state)
    planb = [r + [""] * (6 - len(r)) for r in table(read(state / "PLANB.md"), "날짜") if r and r[0]]
    bugs = sorted(set(re.findall(r"BUG-\d+", read(state / "BUGS.md"))))
    learnings = [l[2:].strip() for l in read(state / "LEARNINGS.md").splitlines() if l.startswith("- ") and len(l) > 3]
    return {
        "dock": dest.name, "manifest": manifest, "segment": segment_state(dest), "next_item": field(cov_text, "다음 항목"),
        "inventory": inv, "coverage": cov, "coverage_status": status, "weave": weave, "risky_open": risky_open,
        "open_proposals": [d for d in decs if d["status"] == "제안"] + [{"id": i, "title": "(SPEC 결정 로그)", "status": "제안"} for i in spec_open],
        "decisions": decs, "planb": planb, "bugs": bugs, "learnings": learnings,
        "commits": [(w, s) for w, s in git_subjects(dest, 30) if s.startswith("test-architect:")],
    }


def test_files(work: Path) -> dict[str, list[str]]:
    """테스트 파일 안의 인벤토리 ID → 파일 목록(관문과 같은 규칙: 이름·태그·주석)."""
    ids: dict[str, list[str]] = {}
    e2e = work / "e2e"
    for p in sorted(e2e.rglob("*.spec.ts")) if e2e.is_dir() else []:
        if "examples" in p.parts or "node_modules" in p.parts:
            continue
        rel = p.relative_to(work).as_posix()
        for iid in sorted(set(re.findall(r"INV-\d{3,}", read(p)))):
            ids.setdefault(iid, []).append(rel)
    return ids


# ---------- 브리프 ----------

def brief(dest: Path, state: Path, check_result: dict | None = None) -> dict:
    c = collect(dest, state)
    m, seg, review = c["manifest"], c["segment"], c["manifest"].get("intake_review", {})
    lines = [f"# 브리프: {c['dock']} ({now()})", "",
             "> 새 세션은 이 문서부터 읽는다. 원본은 `.ta/` 문서이며 이 파일은 `ta.py brief`가 다시 만든다.", "",
             f"- 다음: **{seg['next']}** (끝낸 구간 {seg['done']}{', 검증 끝' if seg['verified'] else ''})",
             f"- 다음 항목(COVERAGE): {c['next_item'] or '(없음)'}",
             f"- 실행 등급: {review.get('execution_grade', '(미기록)')} · 데이터: 환경 {review.get('data_env', '?')}, "
             f"응답 저장 {review.get('data_store_responses', '?')}, 가림 {review.get('data_masking', '?')}",
             f"- 어댑터: {', '.join(a.get('adapter', '?') for a in m.get('adapters', []) if isinstance(a, dict)) or '(없음)'}",
             f"- 인벤토리 {len(c['inventory'])}행 · COVERAGE " + (", ".join(f"{k or '(빈칸)'} {v}" for k, v in sorted(c['coverage_status'].items())) or "(없음)"),
             ""]
    lines += ["## 멈춰서 물어야 할 것", ""]
    stop = [f"- 열린 제안 {p['id']}: {p['title']}" for p in c["open_proposals"]]
    stop += [f"- 위험도 높음 미완료 {r[0]}: {r[2] if len(r) > 2 else ''}" for r in c["risky_open"][:10]]
    stop += [f"- 플랜 B 제안: {r[1]} → {r[2]}" for r in c["planb"] if r[5] == "제안"]
    lines += stop or ["- 없음"]
    lines += ["", "## 최근 학습 기록", ""] + ([f"- {l}" for l in c["learnings"][-8:]] or ["- 없음"])
    lines += ["", "## 결함", "", f"- {', '.join(c['bugs']) or '없음'}"]
    if check_result is not None:
        lines += ["", "## check", "", "- 통과" if check_result.get("ok") else "- 실패: " + "; ".join(check_result.get("errors", [])[:5])]
    text = "\n".join(lines) + "\n"
    (state / "BRIEF.md").write_text(text, encoding="utf-8")
    return {"written": f"{state.parent.name}/{state.name}/BRIEF.md", "next": seg["next"], "stop": len(stop), "text": text}


# ---------- 보고서 ----------

CSS = """body{font-family:system-ui,'Segoe UI','Malgun Gothic',sans-serif;margin:0;background:#f6f8fa;color:#1f2328;line-height:1.55}
main{max-width:1100px;margin:0 auto;padding:24px}h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:26px 0 8px;border-bottom:1px solid #d0d7de;padding-bottom:4px}
.meta{color:#59636e;font-size:13px}.cards{display:flex;gap:10px;flex-wrap:wrap;margin:12px 0}.card{background:#fff;border:1px solid #d0d7de;border-radius:6px;padding:8px 14px;min-width:120px}
.card b{display:block;font-size:20px}.warn{background:#fff8c5}.bad{background:#ffebe9}table{border-collapse:collapse;width:100%;background:#fff;font-size:13px}
th,td{border:1px solid #d0d7de;padding:5px 8px;text-align:left;vertical-align:top}th{background:#eef1f4}pre{white-space:pre-wrap;background:#fff;border:1px solid #d0d7de;padding:8px;font-size:12px}
small{color:#59636e}"""


def _e(x) -> str:
    return html.escape("" if x is None else str(x))


def _table(headers: list[str], rows: list[list], empty: str = "없음") -> str:
    if not rows:
        return f"<p>{_e(empty)}</p>"
    return ("<table><tr>" + "".join(f"<th>{_e(h)}</th>" for h in headers) + "</tr>"
            + "".join("<tr>" + "".join(f"<td>{_e(c)}</td>" for c in r) + "</tr>" for r in rows) + "</table>")


def _page(title: str, body: str) -> str:
    return f"<!DOCTYPE html><html lang='ko'><head><meta charset='utf-8'><title>{_e(title)}</title><style>{CSS}</style></head><body><main>{body}</main></body></html>\n"


def update_readme(work: Path, c: dict, by_id: dict[str, list[str]]) -> bool:
    readme = work / "README.md"
    text = read(readme)
    if TESTS_START not in text or TESTS_END not in text:
        return False
    inv = {r[0]: r for r in c["inventory"]}
    lines = ["| 인벤토리 ID | 기능 | 대상 | 계층 | 상태 | 테스트 파일 |", "|---|---|---|---|---|---|"]
    for r in c["coverage"]:
        i = inv.get(r[0], [])
        files = ", ".join(f"`{f}`" for f in by_id.get(r[0], [])) or (f"`{r[2]}`" if r[2] else "")
        lines.append(f"| {r[0]} | {i[2] if len(i) > 2 else ''} | {i[3] if len(i) > 3 else ''} | {r[1]} | {r[3]} | {files} |")
    block = "\n".join(lines) if c["coverage"] else "(COVERAGE에 항목이 없음)"
    new = text[:text.index(TESTS_START) + len(TESTS_START)] + "\n" + block + "\n" + text[text.index(TESTS_END):]
    readme.write_text(new, encoding="utf-8")
    return True


def report(dest: Path, state: Path, check_result: dict | None = None, gate: dict | None = None) -> dict:
    c = collect(dest, state)
    work = state.parent
    by_id = test_files(work)
    seg, review = c["segment"], c["manifest"].get("intake_review", {})
    stop_n = len(c["open_proposals"]) + len(c["risky_open"]) + sum(1 for r in c["planb"] if r[5] == "제안")
    cards = [("다음", seg["next"], ""), ("검토 필요", stop_n, "warn" if stop_n else ""),
             ("인벤토리", len(c["inventory"]), ""), ("완료", c["coverage_status"].get("완료", 0), ""),
             ("차단·보류", c["coverage_status"].get("차단", 0) + c["coverage_status"].get("보류", 0), ""),
             ("결함", len(c["bugs"]), "bad" if c["bugs"] else ""),
             ("check", "통과" if (check_result or {}).get("ok") else "실패/미실행", "" if (check_result or {}).get("ok") else "bad")]
    if gate is not None:
        cards.append(("관문", "통과" if gate.get("ok") else "실패", "" if gate.get("ok") else "bad"))
    body = [f"<h1>테스트 체계 보고서: {_e(c['dock'])}</h1><div class='meta'>생성 {_e(now())} · `ta.py report`가 `.ta/` 문서에서 만든다(손으로 고치지 않는다)</div>",
            "<div class='cards'>" + "".join(f"<div class='card {cls}'><b>{_e(v)}</b>{_e(k)}</div>" for k, v, cls in cards) + "</div>"]
    body.append("<h2>검토 필요(사람이 결정)</h2>")
    body.append(_table(["종류", "항목", "내용"],
                       [["열린 제안", p["id"], p["title"]] for p in c["open_proposals"]]
                       + [["위험도 높음 미완료", r[0], " · ".join(r[1:4])] for r in c["risky_open"]]
                       + [["플랜 B 제안", r[1], r[2]] for r in c["planb"] if r[5] == "제안"]))
    body.append("<h2>입고 결정</h2>")
    body.append(_table(["항목", "값"], [["실행 등급", review.get("execution_grade", "(미기록)")],
                                         ["데이터 환경", review.get("data_env", "(미기록)")],
                                         ["응답 저장", review.get("data_store_responses", "(미기록)")],
                                         ["민감 필드 가림", review.get("data_masking", "(미기록)")],
                                         ["기준 커밋", c["manifest"].get("base_commit", "")],
                                         ["어댑터", ", ".join(a.get("adapter", "?") for a in c["manifest"].get("adapters", []) if isinstance(a, dict))]]))
    risk = {}
    for r in c["inventory"]:
        key = (r[4] if len(r) > 4 else "", r[5] if len(r) > 5 else "")
        risk[key] = risk.get(key, 0) + 1
    body.append("<h2>인벤토리</h2>" + _table(["읽기/쓰기", "위험도", "행 수"], [[k[0], k[1], v] for k, v in sorted(risk.items())]))
    body.append("<h2>커버리지</h2>" + _table(["상태", "항목 수"], [[k or "(빈칸)", v] for k, v in sorted(c["coverage_status"].items())]))
    body.append("<h2>Spec 엮기 계획</h2>" + _table(["페이지", "페이지 파일", "사용 API", "공통 조작", "Spec 파일", "상태"], [r[:6] for r in c["weave"]]))
    inv = {r[0]: r for r in c["inventory"]}
    body.append("<h2>기능별 테스트 목록</h2>" + _table(
        ["인벤토리 ID", "기능", "계층", "상태", "테스트 파일(ID 표시 기준)"],
        [[r[0], inv.get(r[0], ["", "", ""])[2] if len(inv.get(r[0], [])) > 2 else "", r[1], r[3], ", ".join(by_id.get(r[0], []))] for r in c["coverage"]]))
    body.append("<h2>결함</h2><p>" + _e(", ".join(c["bugs"]) or "없음") + " <small>(내용은 .ta/BUGS.md)</small></p>")
    body.append("<h2>결정 기록</h2>" + _table(["번호", "제목", "상태", "구간", "날짜"], [[d["id"], d["title"], d["status"], d["segment"], d["date"]] for d in c["decisions"]]))
    body.append("<h2>학습 기록</h2>" + _table(["내용"], [[l] for l in c["learnings"]]))
    body.append("<h2>구간 커밋</h2>" + _table(["시각", "커밋"], [list(x) for x in reversed(c["commits"])]))
    if check_result is not None:
        body.append("<h2>check</h2><pre>" + _e(json.dumps(check_result, ensure_ascii=False, indent=2)) + "</pre>")
    if gate is not None:
        body.append("<h2>구조 관문</h2><pre>" + _e(json.dumps(gate, ensure_ascii=False, indent=2)) + "</pre>")
    (work / "report.html").write_text(_page(f"테스트 체계 보고서: {c['dock']}", "".join(body)), encoding="utf-8")

    planb_text = read(state / "PLANB.md")
    catalog = [r[:3] for r in table(planb_text, "막힌 것")]
    lost = [r for r in c["planb"] if r[5] in ("확정", "제안")]
    pb = [f"<h1>플랜 B 보고서: {_e(c['dock'])}</h1><div class='meta'>생성 {_e(now())} · 원본 .ta/PLANB.md</div>",
          "<h2>검증하지 못하는 것(적용한 플랜 B 때문에)</h2>" + _table(["막힌 것", "적용한 플랜 B", "잃은 것", "결정", "상태"], [[r[1], r[2], r[3], r[4], r[5]] for r in lost]),
          "<h2>실행 등급</h2><p>" + _e(review.get("execution_grade", "(미기록)")) + "</p>",
          "<h2>목록</h2>" + _table(["막힌 것", "플랜 B", "잃는 것"], catalog)]
    (work / "report-planb.html").write_text(_page(f"플랜 B 보고서: {c['dock']}", "".join(pb)), encoding="utf-8")
    readme = update_readme(work, c, by_id)
    return {"written": [f"{work.name}/report.html", f"{work.name}/report-planb.html"] + ([f"{work.name}/README.md(기능별 테스트 목록)"] if readme else []),
            "review_needed": stop_n, "next": seg["next"]}


def run_gate(work: Path) -> dict | None:
    script = work / "gate" / "check_structure.py"
    if not script.is_file():
        return None
    proc = subprocess.run([sys.executable, str(script), "--json"], cwd=work.parent, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=300)
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"ok": False, "error": (proc.stdout + proc.stderr)[-2000:]}


def previous_artifacts(dest: Path, work_dir: str, state_dir: str) -> list[str]:
    """대상 저장소에 이미 있는 test-architect 산출물(.ta/manifest.json이 있는 폴더, 알파 이전 llms 포함). 2단계 깊이까지."""
    found = []
    for pattern in (f"*/{state_dir}/manifest.json", f"*/*/{state_dir}/manifest.json", "*/llms/manifest.json", "*/*/llms/manifest.json"):
        for p in dest.glob(pattern):
            rel = p.parent.parent.relative_to(dest).as_posix()
            if ".git" not in p.parts and not rel.startswith(work_dir) and rel not in found:
                found.append(rel)
    return sorted(found)
