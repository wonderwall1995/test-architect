"""어댑터 실제 실행 검증용 합성 API 서버(표준 라이브러리). REST /items 와 최소 GraphQL /graphql,
브라우저 E2E용 화면 GET / (목록·추가 폼·삭제 버튼, 같은 서버의 /items를 fetch).

--bug delete-noop 이면 삭제가 아무것도 지우지 않는다(테스트가 결함을 잡는지 확인용).
실행: python sample_api.py --port 0  → 첫 줄에 실제 포트를 출력한다.
"""
from __future__ import annotations

import argparse
import itertools
import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ITEMS: dict[str, dict] = {}
LOCK = threading.Lock()
IDS = itertools.count(1)
BUG = None


def create(name: str) -> dict:
    with LOCK:
        item = {"id": str(next(IDS)), "name": name}
        ITEMS[item["id"]] = item
        return item


def delete(item_id: str) -> bool:
    with LOCK:
        if BUG == "delete-noop":
            return item_id in ITEMS
        return ITEMS.pop(item_id, None) is not None


def graphql(body: dict) -> dict:
    query = body.get("query", "")
    variables = body.get("variables") or {}
    q = " ".join(query.split())
    if re.search(r"^query \{ items \{ id name \} \}$", q):
        return {"data": {"items": list(ITEMS.values())}}
    if "createItem(name: $name)" in q:
        return {"data": {"createItem": create(variables["name"])}}
    if "item(id: $id)" in q:
        return {"data": {"item": ITEMS.get(variables["id"])}}
    if "deleteItem(id: $id)" in q:
        return {"data": {"deleteItem": delete(variables["id"])}}
    return {"errors": [{"message": f"Cannot query: {q[:60]}"}]}


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Items</title></head>
<body>
<h1>Items</h1>
<form id="add">
  <label for="name">Name</label> <input id="name" name="name">
  <button type="submit">Add</button>
</form>
<p role="alert" id="error"></p>
<ul data-testid="items"></ul>
<script>
const list = document.querySelector("[data-testid=items]");
async function load() {
  const items = await (await fetch("items")).json();
  list.replaceChildren(...items.map((item) => {
    const li = document.createElement("li");
    li.textContent = item.name + " ";
    const del = document.createElement("button");
    del.textContent = "Delete";
    del.setAttribute("aria-label", "Delete " + item.name);
    del.onclick = async () => { await fetch("items/" + item.id, { method: "DELETE" }); await load(); };
    li.append(del);
    return li;
  }));
}
document.getElementById("add").onsubmit = async (e) => {
  e.preventDefault();
  const input = document.getElementById("name");
  const resp = await fetch("items", { method: "POST", headers: { "Content-Type": "application/json" },
                                      body: JSON.stringify({ name: input.value }) });
  document.getElementById("error").textContent = resp.ok ? "" : "Name is required";
  input.value = "";
  await load();
};
load();
</script>
</body></html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass

    def send(self, code: int, payload=None) -> None:
        data = b"" if payload is None else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length) or b"{}")

    def do_GET(self) -> None:
        if self.path == "/":
            data = PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if self.path == "/items":
            return self.send(200, list(ITEMS.values()))
        m = re.fullmatch(r"/items/(\w+)", self.path)
        if m and m.group(1) in ITEMS:
            return self.send(200, ITEMS[m.group(1)])
        self.send(404, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path == "/items":
            body = self.body()
            if not isinstance(body.get("name"), str) or not body["name"]:
                return self.send(400, {"error": "name required"})
            return self.send(201, create(body["name"]))
        if self.path == "/graphql":
            return self.send(200, graphql(self.body()))
        self.send(404, {"error": "not found"})

    def do_DELETE(self) -> None:
        m = re.fullmatch(r"/items/(\w+)", self.path)
        if m and delete(m.group(1)):
            return self.send(204)
        self.send(404, {"error": "not found"})


def main() -> None:
    global BUG
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--bug")
    args = parser.parse_args()
    BUG = args.bug
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(server.server_address[1], flush=True)
    server.serve_forever()


if __name__ == "__main__":
    sys.exit(main())
