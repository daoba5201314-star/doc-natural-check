import subprocess, sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
def run(*args):
    out = subprocess.run([sys.executable, str(ROOT/"scripts/check_doc.py"), *args],
                         capture_output=True, text=True, check=True)
    return out.stdout
def test_audit_file_public_api_matches_cli_and_preserves_source():
    import hashlib
    from scripts.check_doc import audit_file

    source = ROOT / "examples/ai-ish.txt"
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    report = audit_file(source, mode="academic")
    after = hashlib.sha256(source.read_bytes()).hexdigest()
    cli_report = json.loads(run("--json", "--mode", "academic", str(source)))

    assert report == cli_report
    assert before == after


def test_audit_file_handles_missing_and_unsupported_paths(tmp_path):
    from scripts.check_doc import audit_file

    missing = audit_file(tmp_path / "missing.txt")
    unsupported_path = tmp_path / "notes.pdf"
    unsupported_path.write_bytes(b"not parsed")
    unsupported = audit_file(unsupported_path)

    assert missing["error"] == "文件不存在"
    assert unsupported["error"].startswith("不支持的扩展名")


def test_audit_file_rejects_invalid_mode():
    import pytest
    from scripts.check_doc import audit_file

    with pytest.raises(ValueError):
        audit_file(ROOT / "examples/ai-ish.txt", mode="unknown")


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

def _zip(suffix, parts):
    import tempfile, zipfile
    f = tempfile.NamedTemporaryFile("wb", suffix=suffix, delete=False)
    name = f.name; f.close()
    with zipfile.ZipFile(name, "w") as z:
        for k, v in parts.items():
            z.writestr(k, v)
    return name

def test_xlsx_formula_error_and_hidden_sheet():
    import os
    name = _zip(".xlsx", {
        "xl/workbook.xml": '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="a" state="hidden" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml" Type="worksheet"/></Relationships>',
        "xl/worksheets/sheet1.xml": '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row><c r="A1" t="e"><f>1/0</f><v>#DIV/0!</v></c></row></sheetData></worksheet>'})
    try:
        data = json.loads(run("--json", name))
        codes = [f["code"] for f in data["findings"]]
        assert "formula_errors" in codes and "hidden_sheets" in codes
    finally:
        os.unlink(name)

def test_pptx_hidden_slide():
    import os
    name = _zip(".pptx", {
        "ppt/presentation.xml": '<p:presentation xmlns:p="x"><p:sldSz cx="9144000" cy="6858000"/></p:presentation>',
        "ppt/slides/slide1.xml": '<p:sld xmlns:p="x" show="0"><p:cSld/></p:sld>'})
    try:
        data = json.loads(run("--json", name))
        assert "hidden_slides" in [f["code"] for f in data["findings"]]
    finally:
        os.unlink(name)


def test_common_connectives_are_not_cliche_findings():
    import tempfile, os
    text = "然而，此外，与此同时，一方面需要观察，另一方面也要记录。不仅如此，而且还要核对。随着时间变化，进一步检查即可。"
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write(text)
        name = f.name
    try:
        data = json.loads(run("--json", name))
        assert all(f["rule"] != "cliche" for f in data["findings"])
    finally:
        os.unlink(name)


def test_nbsp_is_counted_separately_not_zero_width():
    import tempfile, os
    text = "甲\u00a0乙\u00a0丙"
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write(text)
        name = f.name
    try:
        data = json.loads(run("--json", name))
        assert all(f["rule"] != "zero_width" for f in data["findings"])
        assert data["结构信号"]["special_whitespace"]["U+00A0 不换行空格"] == 2
        assert data["分类统计"]["verified_anomaly"] == 0
    finally:
        os.unlink(name)


def test_generator_note_fix_does_not_recommend_clearing_metadata():
    data = json.loads(run("--json", str(ROOT/"examples/ai-ish.docx")))
    finding = next(f for f in data["findings"] if f["rule"] == "generator_note")
    assert "清空" not in finding["fix"]
    assert "核实" in finding["fix"]

ZW = "\u200b"
def _docx(body):
    return _zip(".docx", {"word/document.xml":
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"})

def _zw_finding(name):
    data = json.loads(run("--json", name))
    return next(f for f in data["findings"] if f["code"] == "zero_width")

def test_docx_para2_location():
    import os
    name = _docx(f"<w:p><w:r><w:t>第一段</w:t></w:r></w:p>"
                 f"<w:p><w:r><w:t>第二{ZW}段</w:t></w:r></w:p>")
    try:
        f = _zw_finding(name)
        assert f["location"]["locations"][0]["paragraph"] == 2
        assert f["evidence"]["unicode"] == "U+200B"
    finally: os.unlink(name)

def test_docx_table_cell_location():
    import os
    name = _docx(f"<w:tbl><w:tr><w:tc><w:p><w:r><w:t>甲</w:t></w:r></w:p></w:tc>"
                 f"<w:tc><w:p><w:r><w:t>乙{ZW}丙</w:t></w:r></w:p></w:tc></w:tr></w:tbl>")
    try:
        f = _zw_finding(name)
        locs = f["location"]["locations"]
        assert any(l.get("table") == 1 and l.get("row") == 1
                   and l.get("column") == 2 for l in locs)
    finally: os.unlink(name)

def test_docx_multi_hit_counts():
    import os
    name = _docx(f"<w:p><w:r><w:t>a{ZW}b{ZW}c</w:t></w:r></w:p>"
                 f"<w:p><w:r><w:t>d{ZW}e</w:t></w:r></w:p>")
    try:
        f = _zw_finding(name)
        assert f["location"]["match_count"] == 3
        assert f["location"]["located_count"] == 3
        assert f["location"]["location_complete"] is True
    finally: os.unlink(name)

def test_docx_evidence_real_context():
    import os
    name = _docx(f"<w:p><w:r><w:t>项目{ZW}实施方案</w:t></w:r></w:p>")
    try:
        f = _zw_finding(name)
        assert "实施方案" in f["evidence"]["context"]
    finally: os.unlink(name)

def test_docx_body_and_table_both():
    import os
    name = _docx(f"<w:p><w:r><w:t>正文{ZW}</w:t></w:r></w:p>"
                 f"<w:tbl><w:tr><w:tc><w:p><w:r><w:t>表格{ZW}</w:t></w:r></w:p></w:tc></w:tr></w:tbl>")
    try:
        f = _zw_finding(name)
        locs = f["location"]["locations"]
        assert any("paragraph" in l for l in locs)
        assert any(l.get("table") == 1 for l in locs)
    finally: os.unlink(name)

def test_docx_no_zw_no_finding():
    import os
    name = _docx("<w:p><w:r><w:t>干净段落</w:t></w:r></w:p>")
    try:
        data = json.loads(run("--json", name))
        assert all(f["code"] != "zero_width" for f in data["findings"])
    finally: os.unlink(name)

def test_txt_line_location():
    import tempfile, os
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as fh:
        fh.write(f"第一行\n第二{ZW}行\n"); name = fh.name
    try:
        f = _zw_finding(name)
        assert f["location"]["file_type"] == "txt"
    finally: os.unlink(name)

def test_location_null_when_unknown():
    data = json.loads(run("--json", str(ROOT/"examples/ai-ish.docx")))
    residue = [f for f in data["findings"] if f["code"] == "residue"]
    assert all(f["location"] is None for f in residue)

def test_evidence_per_hit():
    import os
    name = _docx(f"<w:p><w:r><w:t>a{ZW}b{ZW}c</w:t></w:r></w:p>"
                 f"<w:tbl><w:tr><w:tc><w:p><w:r><w:t>x{ZW}y</w:t></w:r></w:p></w:tc></w:tr></w:tbl>")
    try:
        f = _zw_finding(name)
        items = f["evidence"]["items"]
        assert len(items) == 3
        assert f["location"]["match_count"] == 3
        assert all(ZW in e["context"] for e in items)
        assert "×3" in f["message"]
    finally: os.unlink(name)

def test_table_only_evidence():
    import os
    name = _docx(f"<w:tbl><w:tr><w:tc><w:p><w:r><w:t>x{ZW}{ZW}y</w:t></w:r></w:p></w:tc></w:tr></w:tbl>")
    try:
        f = _zw_finding(name)
        assert len(f["evidence"]["items"]) == 2
        assert "×2" in f["message"]
    finally: os.unlink(name)

def test_table_cell_beyond_80_chars():
    import os
    name = _docx(f"<w:tbl><w:tr><w:tc><w:p><w:r><w:t>{'字'*90}{ZW}尾</w:t></w:r></w:p></w:tc></w:tr></w:tbl>")
    try:
        f = _zw_finding(name)
        assert f["location"]["match_count"] == 1
        assert ZW in f["evidence"]["items"][0]["context"]
    finally: os.unlink(name)


def test_xlsx_error_locations_follow_relationships_not_sheet_order():
    import os
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pkg = "http://schemas.openxmlformats.org/package/2006/relationships"
    name = _zip(".xlsx", {
        "xl/workbook.xml": f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets>'
            '<sheet name="Summary" r:id="rId2"/><sheet name="Raw Data" r:id="rId1"/>'
            '</sheets></workbook>',
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{pkg}">'
            '<Relationship Id="rId1" Target="worksheets/sheet2.xml" Type="worksheet"/>'
            '<Relationship Id="rId2" Target="worksheets/sheet1.xml" Type="worksheet"/>'
            '</Relationships>',
        "xl/worksheets/sheet1.xml": f'<worksheet xmlns="{main}"><sheetData><row>'
            '<c r="B12" t="e"><f>1/0</f><v>#DIV/0!</v></c>'
            '</row></sheetData></worksheet>',
        "xl/worksheets/sheet2.xml": f'<worksheet xmlns="{main}"><sheetData><row>'
            '<c r="C7" t="e"><f>A1+1</f><v>#VALUE!</v></c>'
            '<c r="D8" t="str"><v>#DIV/0!</v></c>'
            '</row></sheetData></worksheet>'})
    try:
        data = json.loads(run("--json", name))
        f = next(x for x in data["findings"] if x["code"] == "formula_errors")
        items = f["evidence"]["items"]
        assert len(items) == 2
        assert {(x["location"]["sheet"], x["location"]["cell"], x["value"])
                for x in items} == {
                    ("Summary", "B12", "#DIV/0!"),
                    ("Raw Data", "C7", "#VALUE!")}
        assert items[0]["formula"] == "1/0"
        assert f["location"]["match_count"] == 2
        assert f["location"]["located_count"] == 2
        assert f["location"]["location_complete"] is True
    finally:
        os.unlink(name)


def test_xlsx_error_without_relationship_does_not_guess_sheet_name():
    import os
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    name = _zip(".xlsx", {
        "xl/workbook.xml": f'<workbook xmlns="{main}"><sheets>'
            '<sheet name="DefinitelyNotSheet1"/></sheets></workbook>',
        "xl/worksheets/sheet1.xml": f'<worksheet xmlns="{main}"><sheetData><row>'
            '<c r="A1" t="e"><v>#REF!</v></c>'
            '</row></sheetData></worksheet>'})
    try:
        data = json.loads(run("--json", name))
        f = next(x for x in data["findings"] if x["code"] == "formula_errors")
        assert f["location"]["match_count"] == 1
        assert f["location"]["located_count"] == 0
        assert f["location"]["location_complete"] is False
        assert f["evidence"]["items"][0]["location"]["sheet"] is None
    finally:
        os.unlink(name)


def test_xlsx_no_error_cell_means_no_formula_error_finding():
    import os
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    name = _zip(".xlsx", {
        "xl/worksheets/sheet1.xml": f'<worksheet xmlns="{main}"><sheetData><row>'
            '<c r="A1" t="str"><v>#DIV/0!</v></c>'
            '</row></sheetData></worksheet>'})
    try:
        data = json.loads(run("--json", name))
        assert all(x["code"] != "formula_errors" for x in data["findings"])
    finally:
        os.unlink(name)


def test_quality_score_has_four_dimensions():
    data = json.loads(run("--json", str(ROOT/"examples/ai-ish.txt")))
    assert 0 <= data["score"]["overall"] <= 100
    assert set(data["score"]["dimensions"]) == {
        "document_integrity", "traceability", "structure", "writing_quality"
    }
    assert "method" in data["score"]


def test_html_report_is_created_and_escaped(tmp_path):
    import subprocess, sys
    out = tmp_path / "reports"
    subprocess.run([sys.executable, str(ROOT/"scripts/check_doc.py"),
                    "--html", "--out-dir", str(out),
                    str(ROOT/"examples/ai-ish.txt")], check=True, capture_output=True, text=True)
    report = (out / "audit-report.html").read_text(encoding="utf-8")
    assert "<!doctype html>" in report
    assert "综合评分" in report
    assert "writing_quality" in report


def test_recursive_directory_audit(tmp_path):
    import subprocess, sys
    nested = tmp_path / "nested"
    nested.mkdir()
    (tmp_path / "one.txt").write_text("第一份文档内容。", encoding="utf-8")
    (nested / "two.md").write_text("第二份文档内容。", encoding="utf-8")
    out = tmp_path / "reports"
    subprocess.run([sys.executable, str(ROOT/"scripts/check_doc.py"),
                    "--json", "--recursive", "--out-dir", str(out),
                    str(tmp_path)], check=True, capture_output=True, text=True)
    data = json.loads((out / "audit-report.json").read_text(encoding="utf-8"))
    assert str(tmp_path / "one.txt") in data
    assert str(nested / "two.md") in data


def test_json_report_comparison(tmp_path):
    import subprocess, sys
    previous = tmp_path / "previous.json"
    previous.write_text(json.dumps({
        "file": "sample.txt", "findings": [{"code": "cliche"}],
        "score": {"overall": 80}
    }), encoding="utf-8")
    out = tmp_path / "reports"
    subprocess.run([sys.executable, str(ROOT/"scripts/check_doc.py"),
                    "--json", "--compare", str(previous), "--out-dir", str(out),
                    str(ROOT/"examples/ai-ish.txt")], check=True, capture_output=True, text=True)
    comparison = json.loads((out / "audit-comparison.json").read_text(encoding="utf-8"))
    assert isinstance(comparison, dict)


def test_json_compare_keeps_stdout_valid_json(tmp_path):
    import subprocess, sys
    previous = tmp_path / "previous.json"
    previous.write_text(json.dumps({
        "file": "old.txt", "findings": [], "score": {"overall": 90}
    }), encoding="utf-8")
    out = tmp_path / "reports"
    result = subprocess.run([sys.executable, str(ROOT/"scripts/check_doc.py"),
        "--json", "--compare", str(previous), "--out-dir", str(out),
        str(ROOT/"examples/ai-ish.txt")], check=True, capture_output=True, text=True)
    parsed = json.loads(result.stdout)
    assert "findings" in parsed
    assert (out / "audit-comparison.json").exists()


def test_plain_audit_does_not_create_report_directory(tmp_path):
    import subprocess, sys
    out = tmp_path / "unused-reports"
    subprocess.run([sys.executable, str(ROOT/"scripts/check_doc.py"),
        "--out-dir", str(out), str(ROOT/"examples/ai-ish.txt")],
        check=True, capture_output=True, text=True)
    assert not out.exists()
