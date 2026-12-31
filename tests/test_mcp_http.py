"""End-to-end Streamable HTTP MCP test using a real local Uvicorn process."""
import asyncio
import base64
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

ROOT = Path(__file__).resolve().parent.parent
TOKEN = "phase7-integration-test-token"


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_until_ready(process, url, timeout=20):
    deadline = time.time() + timeout
    last_error = None
    while time.time() < deadline:
        if process.poll() is not None:
            raise AssertionError("Uvicorn exited before startup")
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except (OSError, urllib.error.URLError) as exc:
            last_error = exc
        time.sleep(0.2)
    raise AssertionError("Uvicorn did not become ready: {!r}".format(last_error))


def test_remote_mcp_streamable_http_round_trip():
    port = _free_port()
    base_url = "http://127.0.0.1:{}".format(port)
    env = os.environ.copy()
    env["DOC_NATURAL_CHECK_API_TOKEN"] = TOKEN
    env["MCP_ALLOWED_HOSTS"] = "127.0.0.1,127.0.0.1:*"
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "api.app:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "error",
        ],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    try:
        _wait_until_ready(process, base_url + "/healthz")

        async def exercise():
            async with httpx2.AsyncClient(
                headers={"Authorization": "Bearer " + TOKEN}
            ) as http_client:
                transport = streamable_http_client(
                    base_url + "/mcp",
                    http_client=http_client,
                )
                async with Client(transport) as client:
                    tools = await client.list_tools()
                    assert "audit_document" in [tool.name for tool in tools.tools]
                    result = await client.call_tool(
                        "audit_document",
                        {
                            "filename": "sample.txt",
                            "content_base64": base64.b64encode(
                                "A small sample document for an integration test.".encode("utf-8")
                            ).decode("ascii"),
                            "mode": "report",
                        },
                    )
                    assert result.is_error is False
                    payload = json.loads(result.content[0].text)
                    assert payload["filename"] == "sample.txt"
                    assert "findings" in payload["report"]

        asyncio.run(exercise())
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
