from __future__ import annotations

import json
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from scripts.configure_phm_component import render_bundle


def test_generated_tool_applies_optional_top_k_at_execution(tmp_path, client):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required to execute the generated OpenCode tool")
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append(payload)
            result = client.post(self.path, json=payload)
            self.send_response(result.status_code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(result.content)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.timeout = 10
    worker = threading.Thread(target=server.handle_request, daemon=True)
    bundle = tmp_path / "bundle"
    render_bundle(bundle, rag_port=server.server_port)
    plugin = bundle / "opencode/node_modules/@opencode-ai/plugin"
    plugin.mkdir(parents=True)
    (plugin / "package.json").write_text('{"type":"module","exports":"./index.js"}')
    (plugin / "index.js").write_text(
        "const schema=new Proxy(()=>schema,{get:()=>schema});"
        "export const tool=Object.assign(x=>x,{schema});"
    )
    module = bundle / "opencode/tools/execute.mjs"
    module.write_text((bundle / "opencode/tools/rag_search.ts").read_text())
    source = f"import tool from {json.dumps(module.as_uri())};console.log(await tool.execute({{query:'fixture'}},{{abort:new AbortController().signal}}));"
    worker.start()
    try:
        result = subprocess.run(
            [node, "--input-type=module", "-e", source],
            capture_output=True,
            text=True,
            timeout=15,
            check=True,
        )
        assert json.loads(result.stdout)["transport_available"] is True
        assert requests == [{"query": "fixture", "top_k": 4}]
    finally:
        worker.join(timeout=11)
        server.server_close()
    assert not worker.is_alive()
