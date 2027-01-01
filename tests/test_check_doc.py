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
        "xl/workbook.xml": '<workbook><sheets><sheet name="a" state="hidden"/></sheets></workbook>',
        "xl/worksheets/sheet1.xml": '<worksheet><sheetData><row><c r="A1"><f>1/0</f><v>#DIV/0!</v></c></row></sheetData></worksheet>'})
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

def _tmp_txt(content):
    import tempfile
    f = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
    f.write(content); f.close()
    return f.name

def test_english_cliches_detected():
    import os
    name = _tmp_txt("In today's fast-paced world, it is important to note that we must "
                    "delve into the ever-evolving landscape. Furthermore, this pivotal "
                    "and crucial shift plays a crucial role. Moreover, teams leverage "
                    "robust tools to foster a comprehensive, seamless tapestry. "
                    "In conclusion, it underscores a vibrant future.")
    try:
        data = json.loads(run("--json", name))
        assert data["language"] == "en"
        assert any(f["rule"] == "cliche_en" for f in data["findings"])
    finally:
        os.unlink(name)

def test_normal_english_no_cliche_finding():
    import os
    name = _tmp_txt("I went to the library this morning and borrowed three books. "
                    "The bus was late so I walked home. Tomorrow starts early.")
    try:
        data = json.loads(run("--json", name))
        assert data["language"] == "en"
        assert not any(f["rule"] == "cliche_en" for f in data["findings"])
    finally:
        os.unlink(name)

def test_mixed_language_checks_both():
    import os
    zh = "值得注意的是，综上所述，值得注意的是，综上所述，值得注意的是，综上所述。"
    en = (" Furthermore, moreover, we delve into this pivotal, crucial, robust, "
          "comprehensive landscape and leverage it. In conclusion, furthermore.")
    name = _tmp_txt(zh + en + " 这是一段中文内容用来平衡比例。" * 3)
    try:
        data = json.loads(run("--json", name))
        assert data["language"] == "mixed", data["语言检测"]
        rules = {f["rule"] for f in data["findings"]}
        assert "cliche" in rules and "cliche_en" in rules, rules
    finally:
        os.unlink(name)

def test_chinese_language_detected():
    data = json.loads(run("--json", str(ROOT/"examples/ai-ish.txt")))
    assert data["language"] == "zh"


def test_english_cli_output_is_localized(tmp_path):
    source = tmp_path / "residue.txt"
    source.write_text("oaicite residue marker", encoding="utf-8")
    out = run("--output-language", "en", str(source))
    assert "Audit completed" in out
    assert "chat or tool residue" in out
    assert "Recommendation:" in out
    assert "含聊天残留" not in out
