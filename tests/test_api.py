import io
import os
import zipfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient

from api import app as api_module


client = TestClient(api_module.app)
TOKEN = "test-token"


def test_health_and_capabilities_are_public():
    assert client.get("/healthz").json()["status"] == "ok"
    data = client.get("/v1/capabilities").json()
    assert ".docx" in data["supported_extensions"]
    assert data["max_upload_bytes"] == 20 * 1024 * 1024


def test_audit_requires_configured_bearer_token(monkeypatch):
    monkeypatch.delenv("DOC_NATURAL_CHECK_API_TOKEN", raising=False)
    response = client.post(
        "/v1/audits",
        files={"file": ("sample.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 503

    monkeypatch.setenv("DOC_NATURAL_CHECK_API_TOKEN", TOKEN)
    response = client.post(
        "/v1/audits",
        files={"file": ("sample.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 401


def test_upload_audits_and_deletes_temporary_file(monkeypatch):
    monkeypatch.setenv("DOC_NATURAL_CHECK_API_TOKEN", TOKEN)
    observed = {}

    def fake_audit(path, mode, ignore, rules_path, output_language="zh"):
        observed["output_language"] = output_language
        observed["path"] = str(path)
        observed["exists_during_audit"] = path.exists()
        return {"file": str(path), "findings": [], "score": {"overall": 99}}

    monkeypatch.setattr(api_module, "audit_file", fake_audit)
    response = client.post(
        "/v1/audits?mode=academic&output_language=en",
        headers={"Authorization": "Bearer " + TOKEN},
        files={"file": ("../student.txt", b"document body", "text/plain")},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["filename"] == "student.txt"
    assert data["report"]["file"] == "student.txt"
    assert data["report"]["score"]["overall"] == 99
    assert observed["output_language"] == "en"
    assert observed["exists_during_audit"] is True
    assert not os.path.exists(observed["path"])


def test_rejects_unsupported_extension(monkeypatch):
    monkeypatch.setenv("DOC_NATURAL_CHECK_API_TOKEN", TOKEN)
    response = client.post(
        "/v1/audits?output_language=en",
        headers={"Authorization": "Bearer " + TOKEN},
        files={"file": ("sample.pdf", b"%PDF", "application/pdf")},
    )
    assert response.status_code == 415
    assert response.json()["detail"] == "Unsupported file format"


def test_rejects_invalid_ooxml_container(monkeypatch):
    monkeypatch.setenv("DOC_NATURAL_CHECK_API_TOKEN", TOKEN)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("not-a-docx.txt", "not an Office document")
    response = client.post(
        "/v1/audits?output_language=en",
        headers={"Authorization": "Bearer " + TOKEN},
        files={"file": ("sample.docx", buffer.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert response.status_code == 422
    assert response.json()["detail"] == "The file is not a valid Office document of the selected type"


def test_rejects_invalid_mode(monkeypatch):
    monkeypatch.setenv("DOC_NATURAL_CHECK_API_TOKEN", TOKEN)
    response = client.post(
        "/v1/audits?mode=invalid",
        headers={"Authorization": "Bearer " + TOKEN},
        files={"file": ("sample.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 422


def test_private_web_upload_page_is_served():
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "受邀测试入口" in response.text
    assert "Authorization" in response.text


def test_audit_file_public_python_entry_point_is_read_only(tmp_path):
    from scripts.check_doc import audit_file

    source = tmp_path / "sample.txt"
    original = "这是用于测试的普通文本。\\n第二行内容。"
    source.write_text(original, encoding="utf-8")

    report = audit_file(source, mode="report")

    assert report["file"] == str(source)
    assert "findings" in report
    assert source.read_text(encoding="utf-8") == original


def test_audit_file_returns_structured_errors(tmp_path):
    from scripts.check_doc import audit_file

    missing = audit_file(tmp_path / "missing.txt")
    unsupported_mode = audit_file(tmp_path / "sample.txt", mode="unknown")
    unsupported_extension = tmp_path / "sample.pdf"
    unsupported_extension.write_bytes(b"%PDF")

    assert "error" in missing
    assert "error" in unsupported_mode
    assert "error" in audit_file(unsupported_extension)


def test_audit_file_handles_broken_office_container(tmp_path):
    from scripts.check_doc import audit_file

    broken = tmp_path / "broken.docx"
    broken.write_bytes(b"not a zip archive")

    report = audit_file(broken)

    assert "error" in report
    assert report["findings"] == []



def test_audit_file_returns_english_localized_findings(tmp_path):
    from scripts.check_doc import audit_file

    source = tmp_path / "english-request.txt"
    source.write_text("oaicite residue marker", encoding="utf-8")
    report = audit_file(source, output_language="en")

    assert report["language"] == "en"
    assert report["output_language"] == "en"
    assert report["localized"]["language"] == "en"
    residue = next(item for item in report["localized"]["findings"]
                   if item["code"] == "residue")
    assert "chat or tool residue" in residue["message"]
    assert "Verify the context" in residue["fix"]
    # Legacy Chinese schema remains present for backwards compatibility.
    assert "含聊天残留" in next(item for item in report["findings"]
                              if item["code"] == "residue")["message"]


def test_audit_file_localizes_errors_and_rejects_unknown_language(tmp_path):
    from scripts.check_doc import audit_file

    missing = audit_file(tmp_path / "missing.txt", output_language="en")
    invalid = audit_file(tmp_path / "missing.txt", output_language="fr")

    assert missing["localized"]["error"] == "File not found"
    assert invalid["error"] == "output_language must be zh or en"
