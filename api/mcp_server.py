"""Remote MCP adapter for doc-natural-check.

The MCP endpoint accepts base64 document bytes, never URLs or filesystem paths.
The shared audit core remains the single source of audit behavior.
"""
import base64
import binascii
import hmac
import os
import tempfile
import uuid
import zipfile
from pathlib import Path
from typing import Dict

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from scripts.check_doc import audit_file

MAX_DOCUMENT_BYTES = 20 * 1024 * 1024
VALID_MODES = {"academic", "report", "casual"}

allowed_hosts = [
    item.strip()
    for item in os.environ.get(
        "MCP_ALLOWED_HOSTS",
        "localhost,localhost:*,127.0.0.1,127.0.0.1:*,[::1],[::1]:*,doc-natural-check-api.onrender.com,doc-natural-check-api.onrender.com:*",
    ).split(",")
    if item.strip()
]
transport_security = TransportSecuritySettings(
    allowed_hosts=allowed_hosts,
    allowed_origins=[],
)

mcp = MCPServer("doc-natural-check")
mcp_asgi = mcp.streamable_http_app(
    streamable_http_path="/mcp",
    max_request_body_size=30 * 1024 * 1024,
    transport_security=transport_security,
)


class BearerTokenMiddleware:
    """Require the service bearer token on every MCP HTTP exchange."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        expected = os.environ.get("DOC_NATURAL_CHECK_API_TOKEN", "")
        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization", b"").decode("latin-1")
        scheme, separator, supplied = authorization.partition(" ")
        valid = (
            bool(expected)
            and separator == " "
            and scheme.lower() == "bearer"
            and bool(supplied)
            and hmac.compare_digest(supplied, expected)
        )
        if not valid:
            body = b'{"error":"MCP access token missing or invalid"}'
            await send({
                "type": "http.response.start",
                "status": 503 if not expected else 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                    (b"cache-control", b"no-store"),
                ],
            })
            await send({"type": "http.response.body", "body": body})
            return

        await self.app(scope, receive, send)


protected_mcp_app = BearerTokenMiddleware(mcp_asgi)


@mcp.tool()
def audit_document(
    filename: str,
    content_base64: str,
    mode: str = "report",
    output_language: str = "zh",
) -> Dict[str, object]:
    """Audit one uploaded document.

    Supply the document's bytes as standard Base64. Do not supply a URL or a
    local filesystem path. Supported formats: DOCX, XLSX, PPTX, TXT, and MD.
    """
    if mode not in VALID_MODES:
        return {"error": "mode must be academic, report, or casual"}
    if output_language not in {"zh", "en"}:
        return {"error": "output_language must be zh or en"}
    if not isinstance(filename, str) or not filename.strip():
        return {"error": "filename is required"}
    if not isinstance(content_base64, str):
        return {"error": "content_base64 must be a Base64 string"}

    # A 20 MiB document expands to at most 4/3 of its size in Base64.
    max_encoded_length = ((MAX_DOCUMENT_BYTES + 2) // 3) * 4
    if len(content_base64) > max_encoded_length:
        return {"error": "document exceeds the 20 MiB limit"}

    try:
        content = base64.b64decode(content_base64, validate=True)
    except (binascii.Error, ValueError):
        return {"error": "content_base64 is not valid standard Base64"}
    if not content:
        return {"error": "document is empty"}
    if len(content) > MAX_DOCUMENT_BYTES:
        return {"error": "document exceeds the 20 MiB limit"}

    # Reuse the HTTP adapter's filename and OOXML validation policy.
    from api.app import _safe_filename, _validate_ooxml

    safe_name = _safe_filename(filename)
    extension = Path(safe_name).suffix.lower()
    allowed = {".docx", ".xlsx", ".pptx", ".txt", ".md"}
    if extension not in allowed:
        return {"error": "unsupported file format"}

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix="dnc-mcp-", suffix=extension, delete=False
        ) as temp:
            temp_path = Path(temp.name)
            temp.write(content)

        try:
            _validate_ooxml(temp_path, extension, output_language)
        except Exception as exc:
            from fastapi import HTTPException

            if isinstance(exc, HTTPException):
                return {"error": str(exc.detail)}
            raise

        report = audit_file(temp_path, mode, (), None, output_language)
        if report.get("error"):
            detail = (report.get("localized", {}).get("error")
                      if output_language == "en" else report["error"])
            return {"error": detail or report["error"]}
        report["file"] = safe_name
        limitations = (
            [
                "The score is a fixed-rule quality reference, not an AI-generation probability.",
                "Audit findings are signals only; they cannot independently prove authorship or the writing process.",
            ] if output_language == "en" else [
                "评分是固定规则质量参考，不是 AI 生成概率。",
                "审计只提供异常线索，不能单独证明文档作者或创作过程。",
            ]
        )
        return {
            "audit_id": str(uuid.uuid4()),
            "filename": safe_name,
            "mode": mode,
            "output_language": output_language,
            "report": report,
            "limitations": limitations,
        }
    except (OSError, zipfile.BadZipFile) as exc:
        return {"error": "document could not be processed: " + type(exc).__name__}
    finally:
        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
