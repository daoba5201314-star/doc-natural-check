import subprocess, sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
def run(*args):
    out = subprocess.run([sys.executable, str(ROOT/"scripts/check_doc.py"), *args],
                         capture_output=True, text=True, check=True)
    return out.stdout
def test_example_has_hard_traces():
    data = json.loads(run("--json", str(ROOT/"examples/ai-ish.docx")))
    assert data["硬痕迹数"] >= 5
    rules = {f["rule"] for f in data["findings"]}
    assert {"zero_width", "residue", "generator_author"} <= rules
def test_ignore_filters():
    data = json.loads(run("--json", "--ignore", "cliche,uniform",
                          str(ROOT/"examples/ai-ish.docx")))
    assert all(f["rule"] not in ("cliche", "uniform") for f in data["findings"])
def test_modes():
    for mode in ("academic", "report", "casual"):
        data = json.loads(run("--json", "--mode", mode,
                              str(ROOT/"examples/ai-ish.txt")))
        assert data["mode"] == mode

def test_normal_text_no_hard_traces():
    import tempfile, os
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write("今天去图书馆借了三本书。\n\n晚上和室友去操场跑了五圈，风很大。\n\n明天早八，先睡了。")
        name = f.name
    try:
        data = json.loads(run("--json", name))
        assert data["分类统计"]["verified_anomaly"] == 0
    finally:
        os.unlink(name)

def test_missing_file_isolated():
    data = json.loads(run("--json", "不存在.docx", str(ROOT/"examples/ai-ish.txt")))
    assert "error" in data["不存在.docx"]
    assert "findings" in data[str(ROOT/"examples/ai-ish.txt")]

def test_broken_docx_no_crash(tmp_path=None):
    import tempfile, os
    with tempfile.NamedTemporaryFile("wb", suffix=".docx", delete=False) as f:
        f.write(b"not a zip"); name = f.name
    try:
        data = json.loads(run("--json", name))
        assert any(f["code"] == "parse_error" for f in data["findings"])
    finally:
        os.unlink(name)

def test_category_and_confidence():
    data = json.loads(run("--json", str(ROOT/"examples/ai-ish.docx")))
    for f in data["findings"]:
        assert f["category"] in ("verified_anomaly", "tool_trace", "quality_warning")
        assert f["confidence"] in ("low", "medium", "high")

def test_broken_xml_no_crash():
    import tempfile, os, zipfile
    with tempfile.NamedTemporaryFile("wb", suffix=".docx", delete=False) as f:
        name = f.name
    with zipfile.ZipFile(name, "w") as z:
        z.writestr("word/document.xml", "<broken")
    try:
        out = run("--json", name)
        data = json.loads(out)
        assert "findings" in data or "error" in data
    finally:
        os.unlink(name)

def test_disabled_rules():
    import tempfile, os
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump({"disabled_rules": ["zero_width", "residue"]}, f); name = f.name
    try:
        data = json.loads(run("--json", "--rules", name,
                              str(ROOT/"examples/ai-ish.docx")))
        assert all(f["code"] not in ("zero_width", "residue")
                   for f in data["findings"])
    finally:
        os.unlink(name)

def test_terminal_error_no_crash():
    out = run("不存在.docx")
    assert "错误" in out
