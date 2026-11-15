"""Live MCP checks: full channel URL through MCP, empty-query error shape, server instructions.

Keeps a stdio session open and sends requests by id, following the client pattern in
tests/test_mcp.py. Raw responses are written under verification/assets/.
"""

import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).resolve().parent / "assets"
PYTHON = os.environ.get("YTLAB_PYTHON", "/usr/bin/python3")


def start_server():
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        [str(ROOT / "src"), str(ROOT / ".deps"), env.get("PYTHONPATH", "")]
    ).strip(os.pathsep)
    process = subprocess.Popen(
        [PYTHON, "-m", "ytlab.mcp_server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        env=env,
    )
    inbox: queue.Queue = queue.Queue()

    def reader():
        for line in process.stdout:
            inbox.put(line)

    threading.Thread(target=reader, daemon=True).start()
    return process, inbox


def send(process, inbox, message, timeout=90):
    process.stdin.write(json.dumps(message) + "\n")
    process.stdin.flush()
    if "id" not in message:
        return None
    deadline = time.time() + timeout
    while time.time() < deadline:
        line = inbox.get(timeout=max(0.1, deadline - time.time()))
        parsed = json.loads(line)
        if parsed.get("id") == message["id"]:
            return parsed
    raise TimeoutError(f"no response for id {message['id']}")


def main():
    process, inbox = start_server()
    out = {}
    try:
        init = send(
            process,
            inbox,
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "audit-verify", "version": "0"},
                },
            },
        )
        instructions = (init.get("result") or {}).get("instructions") or ""
        out["instructions"] = instructions
        send(process, inbox, {"jsonrpc": "2.0", "method": "notifications/initialized"})

        # 9. full channel URL through MCP
        resp = send(
            process,
            inbox,
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "get_channel",
                    "arguments": {
                        "id": "https://www.youtube.com/channel/UC-CSyyi47VX1lD9zyeABW3w"
                    },
                },
            },
        )
        out["get_channel_url_isError"] = resp.get("error") or (resp.get("result") or {}).get("isError")
        text = ((resp.get("result") or {}).get("content") or [{}])[0].get("text", "")
        out["get_channel_url_head"] = text[:400]
        (ASSETS / "mcp-get-channel-url.json").write_text(text)

        # 10. empty query must be a protocol error
        resp = send(
            process,
            inbox,
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "search_channels", "arguments": {"query": ""}},
            },
        )
        result = resp.get("result") or {}
        out["search_channels_empty"] = {
            "protocol_error": bool(resp.get("error")),
            "isError": result.get("isError"),
            "content": [c.get("text", "")[:200] for c in (result.get("content") or [])],
        }
        (ASSETS / "mcp-search-channels-empty.json").write_text(
            json.dumps(resp, indent=2)
        )
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()

    (ASSETS / "mcp-checks.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2)[:2000])


if __name__ == "__main__":
    main()
