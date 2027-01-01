"""Authenticated HTTP API for doc-natural-check.

The audit core remains dependency-free. Web dependencies are isolated in
requirements-api.txt and are installed only by the hosted service.
"""
import hmac
import os
import tempfile
import uuid
import zipfile
from pathlib import Path, PurePosixPath
from typing import Optional

from fastapi import FastAPI, File, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool

from api.mcp_lifecycle import lifespan as mcp_lifespan
from api.mcp_server import protected_mcp_app

from scripts.check_doc import audit_file

API_VERSION = "1"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_MULTIPART_OVERHEAD = 1024 * 1024
ALLOWED_EXTENSIONS = {".docx", ".xlsx", ".pptx", ".txt", ".md"}
OOXML_REQUIRED_MEMBERS = {
    ".docx": "word/document.xml",
    ".xlsx": "xl/workbook.xml",
    ".pptx": "ppt/presentation.xml",
}
MAX_ZIP_ENTRIES = 2000
MAX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024
MAX_COMPRESSION_RATIO = 100

app = FastAPI(
    title="doc-natural-check API",
    version=API_VERSION,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=mcp_lifespan,
)


def _safe_filename(filename: Optional[str]) -> str:
    # Never use the client-supplied filename as a filesystem path.
    name = (filename or "upload").replace(chr(92), "/").rsplit("/", 1)[-1]
    name = "".join(ch for ch in name if ch.isprintable() and ch not in (chr(13), chr(10), chr(9)))
    return (name or "upload")[:255]


def _require_token(authorization: Optional[str]) -> None:
    expected = os.environ.get("DOC_NATURAL_CHECK_API_TOKEN", "")
    if not expected:
        raise HTTPException(status_code=503, detail="审计服务尚未配置访问令牌")
    scheme, _, supplied = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="访问令牌无效或缺失")


API_ERROR_TRANSLATIONS = {
    "不支持的文件格式": "Unsupported file format",
    "文件超过 20 MiB 上传限制": "File exceeds the 20 MiB upload limit",
    "上传文件为空": "The uploaded file is empty",
    "Office 文件包含过多压缩条目": "The Office file contains too many compressed entries",
    "文件不是有效的对应 Office 文档": "The file is not a valid Office document of the selected type",
    "Office 文件包含不安全的内部路径": "The Office file contains an unsafe internal path",
    "暂不支持加密的 Office 文件": "Encrypted Office files are not currently supported",
    "Office 文件解压后体积过大": "The uncompressed Office file is too large",
    "Office 文件压缩比异常，已拒绝处理": "The Office file has an abnormal compression ratio and was rejected",
    "Office 文件压缩结构损坏": "The Office file's compressed structure is damaged",
}


def _api_message(message: str, output_language: str) -> str:
    if output_language == "en":
        return API_ERROR_TRANSLATIONS.get(message, message)
    return message


def _validate_ooxml(path: Path, extension: str, output_language: str = 'zh') -> None:
    required = OOXML_REQUIRED_MEMBERS.get(extension)
    if not required:
        return
    try:
        with zipfile.ZipFile(str(path)) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_ZIP_ENTRIES:
                raise HTTPException(status_code=422, detail=_api_message("Office 文件包含过多压缩条目", output_language))
            if required not in archive.namelist():
                raise HTTPException(status_code=422, detail=_api_message("文件不是有效的对应 Office 文档", output_language))
            total_size = 0
            total_compressed = 0
            for entry in entries:
                member = PurePosixPath(entry.filename)
                if member.is_absolute() or ".." in member.parts:
                    raise HTTPException(status_code=422, detail=_api_message("Office 文件包含不安全的内部路径", output_language))
                if entry.flag_bits & 0x1:
                    raise HTTPException(status_code=422, detail=_api_message("暂不支持加密的 Office 文件", output_language))
                total_size += entry.file_size
                total_compressed += entry.compress_size
                if total_size > MAX_UNCOMPRESSED_BYTES:
                    raise HTTPException(status_code=413, detail=_api_message("Office 文件解压后体积过大", output_language))
            if total_size and total_size / max(total_compressed, 1) > MAX_COMPRESSION_RATIO:
                raise HTTPException(status_code=413, detail=_api_message("Office 文件压缩比异常，已拒绝处理", output_language))
    except zipfile.BadZipFile:
        raise HTTPException(status_code=422, detail=_api_message("Office 文件压缩结构损坏", output_language))


@app.middleware("http")
async def request_size_guard(request: Request, call_next):
    # Reject oversized requests before multipart parsing when Content-Length is present.
    if request.url.path == "/mcp" or request.url.path.startswith("/mcp/"):
        return await call_next(request)
    length = request.headers.get("content-length")
    if length:
        try:
            if int(length) > MAX_UPLOAD_BYTES + MAX_MULTIPART_OVERHEAD:
                return JSONResponse(status_code=413, content={"detail": "上传请求超过 21 MiB 限制"})
        except ValueError:
            return JSONResponse(status_code=400, content={"detail": "Content-Length 无效"})
    return await call_next(request)


@app.get("/", include_in_schema=False)
async def web_upload_page():
    return FileResponse(Path(__file__).resolve().parent / "web" / "index.html")


@app.get("/healthz")
async def healthz():
    return {"status": "ok", "api_version": API_VERSION}


@app.get("/v1/capabilities")
async def capabilities():
    return {
        "api_version": API_VERSION,
        "supported_extensions": sorted(ALLOWED_EXTENSIONS),
        "max_upload_bytes": MAX_UPLOAD_BYTES,
        "modes": ["academic", "report", "casual"],
        "output_languages": ["zh", "en"],
        "authentication": "bearer",
        "source_documents_modified": False,
    }


@app.post("/v1/audits")
async def create_audit(
    file: UploadFile = File(...),
    mode: str = Query("report", pattern="^(academic|report|casual)$"),
    output_language: str = Query("zh", pattern="^(zh|en)$"),
    authorization: Optional[str] = Header(default=None),
):
    _require_token(authorization)
    filename = _safe_filename(file.filename)
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail=_api_message("不支持的文件格式", output_language))

    audit_id = str(uuid.uuid4())
    temp_path = None
    total = 0
    try:
        with tempfile.NamedTemporaryFile(prefix="dnc-", suffix=extension, delete=False) as temp:
            temp_path = Path(temp.name)
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail=_api_message("文件超过 20 MiB 上传限制", output_language))
                temp.write(chunk)
        if total == 0:
            raise HTTPException(status_code=422, detail=_api_message("上传文件为空", output_language))

        _validate_ooxml(temp_path, extension, output_language)
        report = await run_in_threadpool(audit_file, temp_path, mode, (), None, output_language)
        # The core report contains its local path; replace it before returning anything.
        if isinstance(report, dict):
            report["file"] = filename
        if report.get("error"):
            detail = (report.get("localized", {}).get("error")
                      if output_language == "en" else report["error"])
            raise HTTPException(status_code=422, detail=detail or report["error"])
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
            "audit_id": audit_id,
            "filename": filename,
            "mode": mode,
            "output_language": output_language,
            "report": report,
            "limitations": limitations,
        }
    finally:
        await file.close()
        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                # Do not expose local paths or document content in the response.
                pass


# Mount last so this catch-all does not shadow the HTTP API routes above.
app.mount('/', protected_mcp_app)
