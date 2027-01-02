import hashlib
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pytest

from scripts.repair_doc import repair_file


ZW = "\u200b"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def make_package(path, members):
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in members.items():
            archive.writestr(name, content)


def test_txt_repair_creates_copy_and_preserves_source(tmp_path):
    source = tmp_path / "sample.txt"
    source.write_text("甲" + ZW + "乙  \n第二行\t\n", encoding="utf-8")
    before = sha(source)

    result = repair_file(
        source,
        fixes={"remove_zero_width", "trim_trailing_whitespace"},
    )

    output = Path(result["output"])
    assert output.exists()
    assert source.read_text(encoding="utf-8") == "甲" + ZW + "乙  \n第二行\t\n"
    assert sha(source) == before
    assert output.read_text(encoding="utf-8") == "甲乙\n第二行\n"
    assert result["source_unchanged"] is True
    assert result["change_count"] == 4


def test_docx_repair_removes_zero_width_and_converts_leading_indent(tmp_path):
    source = tmp_path / "sample.docx"
    xml = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:body><w:p><w:r><w:t>　　甲' + ZW + '乙　丙</w:t></w:r></w:p>'
        '</w:body></w:document>'
    )
    make_package(source, {
        "word/document.xml": xml,
        "docProps/core.xml": "<core><creator>python-docx</creator></core>",
    })
    before = sha(source)

    result = repair_file(source, fixes={"remove_zero_width", "normalize_spaces"})

    assert sha(source) == before
    with zipfile.ZipFile(result["output"]) as archive:
        root = ElementTree.fromstring(archive.read("word/document.xml"))
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        paragraph = root.find(".//w:p", ns)
        text = "".join(node.text or "" for node in paragraph.findall(".//w:t", ns))
        indent = paragraph.find("w:pPr/w:ind", ns)
        assert text == "甲乙 丙"
        assert indent is not None
        assert indent.attrib["{http://schemas.openxmlformats.org/wordprocessingml/2006/main}firstLineChars"] == "200"
        # Metadata is not a repair target.
        assert b"python-docx" in archive.read("docProps/core.xml")
    assert result["source_unchanged"] is True


def test_xlsx_repair_only_changes_shared_string_text(tmp_path):
    source = tmp_path / "sample.xlsx"
    make_package(source, {
        "xl/workbook.xml": "<workbook/>",
        "xl/sharedStrings.xml": (
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<si><t>甲' + ZW + '乙　丙</t></si></sst>'
        ),
        "docProps/core.xml": "<core><creator>python-docx</creator></core>",
    })
    result = repair_file(source, fixes={"remove_zero_width", "normalize_spaces"})
    with zipfile.ZipFile(result["output"]) as archive:
        assert "甲乙 丙" in archive.read("xl/sharedStrings.xml").decode("utf-8")
        assert b"python-docx" in archive.read("docProps/core.xml")


def test_pptx_repair_changes_slide_text_only(tmp_path):
    source = tmp_path / "sample.pptx"
    make_package(source, {
        "ppt/presentation.xml": "<p:presentation/>",
        "ppt/slides/slide1.xml": (
            '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            '<a:t>甲' + ZW + '乙</a:t></p:sld>'
        ),
    })
    result = repair_file(source, fixes={"remove_zero_width"})
    with zipfile.ZipFile(result["output"]) as archive:
        assert ZW not in archive.read("ppt/slides/slide1.xml").decode("utf-8")
        assert "甲乙" in archive.read("ppt/slides/slide1.xml").decode("utf-8")


def test_existing_output_is_never_overwritten(tmp_path):
    source = tmp_path / "sample.md"
    source.write_text("a" + ZW + "b", encoding="utf-8")
    output = tmp_path / "fixed.md"
    output.write_text("keep me", encoding="utf-8")
    with pytest.raises(FileExistsError):
        repair_file(source, output, {"remove_zero_width"})
    assert output.read_text(encoding="utf-8") == "keep me"


def test_source_cannot_be_output(tmp_path):
    source = tmp_path / "sample.txt"
    source.write_text("abc", encoding="utf-8")
    with pytest.raises(ValueError):
        repair_file(source, source, {"remove_zero_width"})


def test_repairs_must_be_explicit(tmp_path):
    source = tmp_path / "sample.txt"
    source.write_text("abc", encoding="utf-8")
    with pytest.raises(ValueError):
        repair_file(source)


def test_metadata_and_authorship_are_not_repair_options(tmp_path):
    source = tmp_path / "sample.docx"
    make_package(source, {
        "word/document.xml": (
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body><w:p><w:r><w:t>正文</w:t></w:r></w:p></w:body></w:document>'
        ),
        "docProps/core.xml": "<core><creator>python-docx</creator></core>",
    })
    with pytest.raises(ValueError):
        repair_file(source, fixes={"rewrite_metadata"})


def test_repair_preserves_unused_namespace_declaration(tmp_path):
    import zipfile
    src = tmp_path / "ns.docx"
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
        'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
        'mc:Ignorable="w14"><w:body><w:p><w:pPr><w:jc w:val="both"/></w:pPr>'
        '<w:r><w:t>\u3000\u3000\u6b63\u6587\u200b</w:t></w:r></w:p></w:body></w:document>'
    )
    with zipfile.ZipFile(src, "w") as z:
        z.writestr("word/document.xml", document)
        z.writestr("[Content_Types].xml", "<Types/>")
    out = tmp_path / "ns_repaired.docx"
    result = repair_file(src, out, {"remove_zero_width", "normalize_spaces"})
    with zipfile.ZipFile(out) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    assert 'xmlns:w14=' in xml
    assert xml.index("<w:ind") < xml.index("<w:jc")
    assert result["changes"].get("U+200B") == 1


def test_repair_rejects_mismatched_output_extension(tmp_path):
    src = tmp_path / "a.txt"
    src.write_text("x\u200b", encoding="utf-8")
    try:
        repair_file(src, tmp_path / "a.docx", {"remove_zero_width"})
        raise AssertionError("should reject")
    except ValueError:
        pass
