import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = os.environ.get("YTLAB_TEST_PYTHON") or shutil.which("python3") or sys.executable


def _env():
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        [str(ROOT / "src"), env.get("PYTHONPATH", "")]
    ).strip(os.pathsep)
    return env


def _session(messages, timeout=25):
    """Send MCP messages while keeping stdin open, then return responses by id."""
    process = subprocess.Popen(
        [PYTHON, "-m", "ytlab.mcp_server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        env=_env(),
    )
    inbox: queue.Queue = queue.Queue()

    def reader():
        for line in process.stdout:
            inbox.put(line)

    threading.Thread(target=reader, daemon=True).start()
    responses = {}
    try:
        for message in messages:
            process.stdin.write(json.dumps(message) + "\n")
            process.stdin.flush()
            if "id" not in message:
                continue
            deadline = time.time() + timeout
            while time.time() < deadline:
                line = inbox.get(timeout=max(0.1, deadline - time.time()))
                parsed = json.loads(line)
                if parsed.get("id") == message["id"]:
                    responses[message["id"]] = parsed
                    break
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
    return process, responses


def _initialize():
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "pytest", "version": "0"},
        },
    }


def test_mcp_lists_tubelab_tools_and_extras():
    process, responses = _session(
        [
            _initialize(),
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        ]
    )
    assert "2" in responses or 2 in responses, process.stderr.read()
    response = responses.get(2)
    names = {tool["name"] for tool in response["result"]["tools"]}
    assert {
        "search_channels",
        "search_related_channels",
        "search_outliers",
        "search_related_outliers",
        "search_trending_formats",
        "get_channel",
        "get_channel_videos",
        "get_channel_shorts",
        "get_video",
        "get_video_transcript",
        "get_video_comments",
        "get_credits_balance",
    } <= names
    assert {
        "estimate_audience",
        "classify_channel",
        "start_scan",
        "get_scan",
        "scan_results",
        "list_scans",
        "cancel_scan",
    } <= names


def test_mcp_credits_tool_needs_no_network():
    process, responses = _session(
        [
            _initialize(),
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "get_credits_balance", "arguments": {}},
            },
        ]
    )
    response = responses.get(3)
    assert response is not None, process.stderr.read()
    payload = json.loads(response["result"]["content"][0]["text"])
    assert payload["balance"] is None
    assert "no credits" in payload["note"]


def test_mcp_errors_are_protocol_errors():
    process, responses = _session(
        [
            _initialize(),
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "search_channels", "arguments": {"query": ""}},
            },
        ]
    )
    response = responses.get(4)
    assert response is not None, process.stderr.read()
    assert response["result"]["isError"] is True
