import base64
from pathlib import Path

from api import mcp_server


def test_mcp_audit_document_rejects_invalid_input():
    assert mcp_server.audit_document("a.txt", "%%%", "report")["error"]
    assert mcp_server.audit_document("a.txt", "", "report")["error"]
    assert mcp_server.audit_document("a.pdf", "aGVsbG8=", "report")["error"]
    assert mcp_server.audit_document("a.txt", "aGVsbG8=", "unknown")["error"]
    assert mcp_server.audit_document("a.txt", "aGVsbG8=", "report", "fr")["error"]


def test_mcp_audit_document_uses_shared_core_and_cleans_temp(monkeypatch):
    observed = {}

    def fake_audit(path, mode, ignore, rules_path, output_language="zh"):
        observed["path"] = Path(path)
        observed["mode"] = mode
        assert Path(path).read_bytes() == b"hello document"
        return {"file": str(path), "findings": [], "score": {"overall": 91}}

    monkeypatch.setattr(mcp_server, "audit_file", fake_audit)
    result = mcp_server.audit_document(
        "folder/student.txt",
        base64.b64encode(b"hello document").decode("ascii"),
        "academic",
        "en",
    )

    assert result["filename"] == "student.txt"
    assert result["mode"] == "academic"
    assert result["report"]["file"] == "student.txt"
    assert result["report"]["score"]["overall"] == 91
    assert observed["mode"] == "academic"
    assert not observed["path"].exists()


def test_mcp_audit_document_rejects_oversized_base64():
    too_large = "A" * (((mcp_server.MAX_DOCUMENT_BYTES + 2) // 3) * 4 + 4)
    result = mcp_server.audit_document("large.txt", too_large)
    assert "20 MiB" in result["error"]


def test_mcp_endpoint_fails_closed_without_service_token(monkeypatch):
    from fastapi.testclient import TestClient
    from api.app import app

    monkeypatch.delenv("DOC_NATURAL_CHECK_API_TOKEN", raising=False)
    response = TestClient(app).get("/mcp")
    assert response.status_code == 503
    assert "token" in response.json()["error"].lower()


def test_mcp_tool_is_discoverable_and_callable_through_protocol(monkeypatch):
    import asyncio
    import json
    from mcp import Client

    def fake_audit(path, mode, ignore, rules_path, output_language='zh'):
        return {"file": str(path), "findings": [], "score": {"overall": 88}}

    monkeypatch.setattr(mcp_server, "audit_file", fake_audit)

    async def exercise():
        async with Client(mcp_server.mcp) as client:
            listed = await client.list_tools()
            assert "audit_document" in [tool.name for tool in listed.tools]
            result = await client.call_tool(
                "audit_document",
                {
                    "filename": "report.txt",
                    "content_base64": base64.b64encode(b"sample").decode("ascii"),
                    "mode": "report",
                    "output_language": "en",
                },
            )
            assert result.is_error is False
            payload = json.loads(result.content[0].text)
            assert payload["filename"] == "report.txt"
            assert payload["report"]["score"]["overall"] == 88

    asyncio.run(exercise())
