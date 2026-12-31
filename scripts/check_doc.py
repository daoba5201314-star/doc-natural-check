#!/usr/bin/env python3
"""中文文档自然度检查：零依赖、只读审计。

支持 .docx / .xlsx / .pptx（OOXML 元数据与基础结构检查）与 .txt/.md。
用法:
    python3 check_doc.py 文件.docx
    python3 check_doc.py --json --mode academic 文件.docx
    python3 check_doc.py --ignore cliche,uniform 文件.docx
只报告，不修改原文件。底线：不洗元数据伪装手写，不承诺过检测。
"""
import argparse
import json
import re
import statistics
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

RULES_PATH = Path(__file__).resolve().parent.parent / "rules" / "default_rules.json"
DEFAULT_RULES = {
    "cliches": ["值得注意的是", "综上所述", "快速发展", "广泛关注", "具有重要意义",
                "在当今", "众所周知", "不难发现", "由此可见", "总而言之"],
    "residue": ["oaicite", "turn0search", "utm_source=chatgpt"],
    "zero_width": {"​": "U+200B 零宽空格", "‌": "U+200C 零宽非连接符", "‍": "U+200D 零宽连接符", "﻿": "U+FEFF BOM"},
    "generator_authors": ["python-docx", "un-named"],
    "special_whitespace": {"\u00a0": "U+00A0 不换行空格"},
}
MODES = {  # 套话阈值 / 段落均匀阈值：学术文容忍度高，日常文低
    "academic": {"cliche_min": 4, "uniform_cv": 0.25},
    "report": {"cliche_min": 3, "uniform_cv": 0.30},
    "casual": {"cliche_min": 2, "uniform_cv": 0.35},
}


def load_rules(path=None):
    target = path or RULES_PATH
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except FileNotFoundError:
        if path:
            raise ValueError(f"规则文件不存在: {path}")
        return DEFAULT_RULES
    except json.JSONDecodeError as exc:
        raise ValueError(f"规则文件 JSON 格式错误: {exc}")
    if not isinstance(data, dict):
        raise ValueError("规则文件必须是 JSON 对象")
    merged = {**DEFAULT_RULES, **data}  # 自定义字段覆盖默认，缺失字段用默认
    return merged


def read_ooxml(path):
    """返回 (正文文本, 元数据, 结构信号)。docx/xlsx/pptx 共用。"""
    meta, signals, texts = {}, {}, []
    try:
        zf = zipfile.ZipFile(path)
    except Exception as exc:
        return "", {}, {"parse_error": str(exc)}
    with zf as z:
        names = z.namelist()
        for part in ("docProps/core.xml", "docProps/app.xml"):
            if part in names:
                xml = z.read(part).decode("utf-8", "ignore")
                for tag in ("creator", "lastModifiedBy", "created", "modified",
                            "revision", "description", "Application",
                            "TotalTime", "Words", "Pages", "Company"):
                    m = re.search(rf"<[^:>]*:?{tag}[^>]*>([^<]*)<", xml)
                    if m:
                        meta[tag] = m.group(1)
        suffix = path.suffix.lower()
        if suffix == ".docx" and "word/document.xml" in names:
            root = ElementTree.fromstring(z.read("word/document.xml"))
            ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
            body = root.find(f"{{{ns}}}body")
            for child in (body if body is not None else root):
                if child.tag == f"{{{ns}}}p":
                    texts.append("".join(t.text or "" for t in child.iter(f"{{{ns}}}t")))
            doc_xml = z.read("word/document.xml").decode("utf-8", "ignore")
            signals["hidden_text_runs"] = doc_xml.count("<w:vanish")
            fonts = re.findall(r'w:ascii="([^"]+)"', doc_xml)
            from collections import Counter
            signals["fonts"] = dict(Counter(fonts).most_common(6))
            styles = re.findall(r'w:val="(Heading\d|标题\d)"', doc_xml)
            signals["heading_styles"] = styles
            signals["empty_paragraphs"] = doc_xml.count("<w:p/>") + doc_xml.count("<w:p></w:p>")
            signals["tables"] = doc_xml.count("<w:tbl>")
            signals["comments_part"] = "word/comments.xml" in names
            cells = []
            for ti, tbl in enumerate(root.iter(f"{{{ns}}}tbl"), 1):
                for ri, tr in enumerate(tbl.iter(f"{{{ns}}}tr"), 1):
                    for ci, tc in enumerate(tr.iter(f"{{{ns}}}tc"), 1):
                        txt = "".join(t.text or "" for t in tc.iter(f"{{{ns}}}t"))
                        if txt:
                            cells.append({"table": ti, "row": ri,
                                          "column": ci, "text": txt})
            signals["table_cells"] = cells
            levels = [int(re.search(r"\d", h).group()) for h in styles]
            signals["heading_skips"] = sum(
                1 for a, b in zip(levels, levels[1:]) if b - a > 1)
            signals["line_spacing_rules"] = len(re.findall(r"<w:spacing ", doc_xml))
            signals["first_line_indents"] = doc_xml.count("w:firstLine")
            signals["revisions"] = doc_xml.count("<w:ins ") + doc_xml.count("<w:del ")
            for part in names:
                if re.match(r"word/(header|footer)\d*\.xml", part) or part == "word/comments.xml":
                    xml = z.read(part).decode("utf-8", "ignore")
                    texts.extend(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml))
                    signals[part.split("/")[-1]] = True
        elif suffix == ".xlsx":
            # Resolve worksheet names through workbook relationships; never infer
            # sheetN.xml from sheet order.
            import posixpath
            ns_main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
            ns_rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
            ns_pkg = "http://schemas.openxmlformats.org/package/2006/relationships"
            sheets = [n for n in names if re.match(r"xl/worksheets/sheet\d+\.xml$", n)]
            signals["sheets"] = len(sheets)
            formula_count = value_count = 0
            error_cells = []
            sheet_names = {}
            workbook_part = "xl/workbook.xml"
            rels_part = "xl/_rels/workbook.xml.rels"
            if workbook_part in names:
                wb_root = ElementTree.fromstring(z.read(workbook_part))
                signals["hidden_sheets"] = sum(
                    1 for el in wb_root.iter(f"{{{ns_main}}}sheet")
                    if el.attrib.get("state") in ("hidden", "veryHidden"))
                if rels_part in names:
                    rel_root = ElementTree.fromstring(z.read(rels_part))
                    rel_map = {
                        rel.attrib.get("Id"): rel.attrib.get("Target")
                        for rel in rel_root.iter(f"{{{ns_pkg}}}Relationship")
                        if rel.attrib.get("Id") and rel.attrib.get("Target")
                    }
                    for sheet in wb_root.iter(f"{{{ns_main}}}sheet"):
                        rid = sheet.attrib.get(f"{{{ns_rel}}}id")
                        target = rel_map.get(rid)
                        if not target:
                            continue
                        if target.startswith("/"):
                            part = target.lstrip("/")
                        else:
                            part = posixpath.normpath(posixpath.join("xl", target))
                        if part in names:
                            sheet_names[part] = sheet.attrib.get("name")
            signals["sheet_names"] = [
                {"part": part, "name": sheet_names.get(part)}
                for part in sheets
            ]
            for part in sheets:
                root = ElementTree.fromstring(z.read(part))
                for cell in root.iter(f"{{{ns_main}}}c"):
                    cell_ref = cell.attrib.get("r")
                    cell_type = cell.attrib.get("t")
                    formula = cell.find(f"{{{ns_main}}}f")
                    value_el = cell.find(f"{{{ns_main}}}v")
                    if formula is not None:
                        formula_count += 1
                    if value_el is not None and value_el.text is not None:
                        value_count += 1
                    if cell_type == "e" and value_el is not None and value_el.text:
                        item = {
                            "part": part,
                            "sheet": sheet_names.get(part),
                            "cell": cell_ref,
                            "value": value_el.text,
                        }
                        if formula is not None:
                            item["formula"] = formula.text or ""
                        error_cells.append(item)
                # Preserve existing non-location structural signals.
                xml = z.read(part).decode("utf-8", "ignore")
                texts.extend(re.findall(r'<t[^>]*>([^<]*)</t>', xml))
                signals["hidden_rows"] = signals.get("hidden_rows", 0) + len(
                    re.findall(r"<row\b[^>]*\bhidden=['\"]1['\"]", xml))
                signals["data_validations"] = signals.get("data_validations", 0) + xml.count("<dataValidation ")
                signals["conditional_formats"] = signals.get("conditional_formats", 0) + xml.count("<conditionalFormatting")
                cols = {}
                for cell in root.iter(f"{{{ns_main}}}c"):
                    formula = cell.find(f"{{{ns_main}}}f")
                    cell_ref = cell.attrib.get("r", "")
                    col = re.match(r"([A-Z]+)", cell_ref)
                    if formula is not None and col:
                        cols[col.group(1)] = cols.get(col.group(1), 0) + 1
                if cols:
                    signals.setdefault("formula_columns", {}).update(cols)
            signals["formula_cells"] = formula_count
            signals["value_cells"] = value_count
            signals["formula_error_cells"] = error_cells
            signals["formula_errors"] = len(error_cells)
            if "xl/sharedStrings.xml" in names:
                root = ElementTree.fromstring(z.read("xl/sharedStrings.xml"))
                texts.extend(t.text or "" for t in root.iter()
                             if t.tag.endswith("}t"))
        elif suffix == ".pptx":
            slides = sorted(n for n in names
                            if re.match(r"ppt/slides/slide\d+\.xml", n))
            signals["slides"] = len(slides)
            layouts = []
            for s in slides:
                xml = z.read(s).decode("utf-8", "ignore")
                layouts.append(xml.count("<p:sp>"))
                texts.extend(re.findall(r"<a:t>([^<]*)</a:t>", xml))
            signals["shapes_per_slide"] = layouts
            notes = [n for n in names if re.match(r"ppt/notesSlides/notesSlide\d+\.xml", n)]
            signals["notes_slides"] = len(notes)
            for n in notes:
                xml = z.read(n).decode("utf-8", "ignore")
                texts.extend(re.findall(r"<a:t>([^<]*)</a:t>", xml))
            hidden = 0
            hidden_list = []
            for i, sl in enumerate(slides, 1):
                if 'show="0"' in z.read(sl).decode("utf-8", "ignore")[:2000]:
                    hidden += 1
                    hidden_list.append({"slide": i, "part": sl})
            signals["hidden_slide_list"] = hidden_list
            signals["hidden_slides"] = hidden
            pics = charts = 0
            for sl in slides:
                xml = z.read(sl).decode("utf-8", "ignore")
                pics += xml.count("<p:pic>")
                charts += xml.count("graphicFrame")
            signals["pictures"] = pics
            signals["graphic_frames"] = charts  # graphicFrame数量，不区分图表/表格
            if "ppt/presentation.xml" in names:
                pres = z.read("ppt/presentation.xml").decode("utf-8", "ignore")
                m = re.search(r'<p:sldSz cx="(\d+)" cy="(\d+)"', pres)
                if m:
                    signals["slide_size_emu"] = [int(m.group(1)), int(m.group(2))]
            off = 0
            size = signals.get("slide_size_emu")
            if size:
                for sl in slides:
                    xml = z.read(sl).decode("utf-8", "ignore")
                    for m in re.finditer(
                            r'<a:off x="(-?\d+)" y="(-?\d+)"/>\s*<a:ext cx="(\d+)" cy="(\d+)"', xml):
                        x, y, cx, cy = (int(m.group(i)) for i in range(1, 5))
                        if x < 0 or y < 0 or x + cx > size[0] or y + cy > size[1]:
                            off += 1
            signals["shapes_off_slide"] = off
            signals["external_links"] = sum(
                z.read(n).decode("utf-8", "ignore").count('TargetMode="External"')
                for n in names if n.endswith(".rels"))
    return "\n".join(texts), meta, signals


CATEGORY = {
    "zero_width": ("verified_anomaly", "high"),
    "residue": ("verified_anomaly", "high"),
    "parse_error": ("verified_anomaly", "high"),
    "generator_author": ("tool_trace", "medium"),
    "template_date": ("tool_trace", "low"),
    "generator_note": ("tool_trace", "medium"),
    "zero_edit_time": ("tool_trace", "low"),
    "space_mix": ("quality_warning", "high"),
    "hardcoded_values": ("quality_warning", "low"),
    "uniform_layout": ("quality_warning", "low"),
    "cliche": ("quality_warning", "low"),
    "uniform": ("quality_warning", "low"),
    "emdash": ("quality_warning", "low"),
}
def finding(level, kind, rule, detail, fix, location=None):
    layer = {"hard": "meta/text", "style": "style"}.get(kind, kind)
    category, confidence = CATEGORY.get(rule, ("quality_warning", "low"))
    return {"code": rule, "severity": level, "confidence": confidence,
            "category": category, "layer": layer,
            "message": detail, "location": location, "evidence": None,
            "fix": fix,
            "level": level, "kind": kind, "rule": rule, "detail": detail}


def check(path, mode="report", ignore=(), rules_path=None):
    rules = load_rules(rules_path)
    cfg = MODES[mode]
    if path.suffix.lower() in (".docx", ".xlsx", ".pptx"):
        text, meta, signals = read_ooxml(path)
    else:
        text, meta, signals = path.read_text(encoding="utf-8", errors="ignore"), {}, {}
    paras = [p for p in text.split("\n") if p.strip()]
    _parse_err = signals.get("parse_error")
    lengths = [len(p) for p in paras]
    findings = []

    disabled = set(rules.get("disabled_rules", []))
    def add(*a):
        if a[2] not in ignore and a[2] not in disabled:
            findings.append(finding(*a))

    # ---- 特殊空白统计：单独呈现，不直接判为异常 ----
    special_whitespace = rules.get("special_whitespace", {})
    special_whitespace_counts = {
        name: text.count(ch) for ch, name in special_whitespace.items()
        if text.count(ch)
    }
    if special_whitespace_counts:
        signals = dict(signals)
        signals["special_whitespace"] = special_whitespace_counts

    # ---- 硬痕迹 ----
    for ch, name in rules["zero_width"].items():
        evidences = []
        for i, t in enumerate(paras):
            start = 0
            while True:
                idx = t.find(ch, start)
                if idx < 0:
                    break
                evidences.append({
                    "location": {"paragraph": i + 1},
                    "unicode": name.split()[0],
                    "context": t[max(0, idx - 20):idx + 21]})
                start = idx + 1
        for cell in signals.get("table_cells", []):
            t = cell["text"]
            start = 0
            while True:
                idx = t.find(ch, start)
                if idx < 0:
                    break
                evidences.append({
                    "location": {"table": cell["table"], "row": cell["row"],
                                 "column": cell["column"]},
                    "unicode": name.split()[0],
                    "context": t[max(0, idx - 20):idx + 21]})
                start = idx + 1
        if evidences and "zero_width" not in ignore and "zero_width" not in disabled:
            hits = []
            for e in evidences:
                loc = dict(e["location"])
                for h in hits:
                    if all(h.get(k) == v for k, v in loc.items()):
                        h["count"] += 1
                        break
                else:
                    hits.append({**loc, "count": 1})
            findings.append(finding(
                "high", "hard", "zero_width",
                f"含 {name} ×{len(evidences)}",
                "删除不可见字符后重新粘贴为纯文本",
                {"file_type": path.suffix.lower().lstrip("."),
                 "locations": hits,
                 "match_count": len(evidences),
                 "located_count": len(evidences),
                 "location_complete": True}))
            findings[-1]["evidence"] = {
                "unicode": name.split()[0],
                "context": evidences[0]["context"],
                "items": evidences}
    for r in rules["residue"]:
        if r in text:
            add("high", "hard", "residue", f"含聊天残留: {r}",
                "删除残留标记，链接去掉 utm 参数")
    creator = meta.get("creator", "").lower()
    if creator in rules["generator_authors"]:
        add("medium", "hard", "generator_author",
            f"作者是生成库名: {meta['creator']}",
            "核实文档来源与作者信息是否属实，不要为伪装人工制作而改元数据")
    if meta.get("created", "").startswith("2013"):
        add("low", "hard", "template_date",
            f"创建时间是模板日期: {meta['created']}",
            "核实模板来源，不要为伪装人工制作而改创建时间")
    if "generated by" in meta.get("description", "").lower():
        add("medium", "hard", "generator_note",
            f"备注含生成器说明: {meta['description']}",
            "核实备注内容的来源与用途；只有确认信息错误时，才按真实情况修正")
    if meta.get("TotalTime") == "0" and len(text) > 500:
        add("medium", "hard", "zero_edit_time", "总编辑时间为0但正文较长",
            "核实导出链路，不要人为制造编辑时间")
    half, full = text.count(" "), text.count("　")
    if half and full:
        add("medium", "hard", "space_mix",
            f"半角空格 {half} 个与全角空格 {full} 个混用",
            "统一空格，段首缩进用段落设置不用空格")
    # ---- 结构信号 ----
    if signals.get("value_cells", 0) > 100 and signals.get("formula_cells", 0) == 0:
        add("info", "style", "hardcoded_values",
            f"xlsx 有 {signals['value_cells']} 个数值单元格但无公式（普通数据表也可能如此，仅作质量提示）",
            "合计/平均等派生值改用公式")
    shapes = signals.get("shapes_per_slide") or []
    if len(shapes) >= 8 and len(set(shapes)) == 1:
        add("info", "style", "uniform_layout",
            f"pptx 共 {len(shapes)} 页，每页形状数完全相同",
            "版式做变化，重点页单独设计")
    # ---- 风格偏好（单独计分，不与硬痕迹混）----
    cliches = {c: text.count(c) for c in rules["cliches"]
               if text.count(c) >= cfg["cliche_min"]}
    if cliches:
        add("low", "style", "cliche", f"套话高频: {cliches}",
            "低置信度写作提示：结合上下文判断是否重复或空泛，不要为降低提示而机械替换")
    if len(lengths) >= 4:
        mean = statistics.mean(lengths)
        cv = statistics.pstdev(lengths) / mean if mean else 0
        if cv < cfg["uniform_cv"]:
            add("low", "style", "uniform",
                f"段落长度变异系数 {cv:.3f}，过均匀",
                "段落长短拉开，合并或拆分部分段落")
    sig = signals
    if sig.get("hidden_text_runs"):
        add("medium", "hard", "hidden_text",
            f"隐藏文字 {sig['hidden_text_runs']} 处", "确认是否为误设，交付前清理隐藏内容")
    if sig.get("heading_skips"):
        add("low", "style", "heading_skip",
            f"标题跳级 {sig['heading_skips']} 处", "标题层级逐级使用")
    if sig.get("revisions"):
        add("medium", "hard", "revisions",
            f"未接受的修订 {sig['revisions']} 处", "交付前接受或拒绝全部修订")
    if sig.get("comments_part"):
        add("low", "style", "comments_left", "文档含批注", "交付前确认批注是否需保留")
    if sig.get("empty_paragraphs", 0) >= 5:
        add("low", "style", "empty_paragraphs",
            f"空段落 {sig['empty_paragraphs']} 个", "用段落间距代替空段落排版")
    if sig.get("formula_errors"):
        if "formula_errors" not in ignore and "formula_errors" not in disabled:
            items = []
            for cell in sig.get("formula_error_cells", []):
                loc = {"file_type": "xlsx", "part": cell.get("part"),
                       "sheet": cell.get("sheet"), "cell": cell.get("cell")}
                items.append({"location": loc, "value": cell.get("value"),
                              "formula": cell.get("formula")})
            located = sum(1 for item in items if item["location"].get("sheet")
                          and item["location"].get("cell"))
            findings.append(finding(
                "medium", "hard", "formula_errors",
                f"公式错误值 {sig['formula_errors']} 处", "检查公式引用与除零",
                {"file_type": "xlsx", "locations": [item["location"] for item in items],
                 "match_count": len(items), "located_count": located,
                 "location_complete": located == len(items)}))
            findings[-1]["evidence"] = {"items": items}
    if sig.get("hidden_sheets"):
        add("low", "style", "hidden_sheets",
            f"隐藏工作表 {sig['hidden_sheets']} 个", "确认隐藏表是否应随文件交付")
    if sig.get("hidden_slides"):
        if "hidden_slides" not in ignore and "hidden_slides" not in disabled:
            findings.append(finding(
                "low", "style", "hidden_slides",
                f"隐藏幻灯片 {sig['hidden_slides']} 页",
                "确认隐藏页是否应随文件交付",
                {"file_type": "pptx",
                 "locations": sig.get("hidden_slide_list", [])}))
    if sig.get("shapes_off_slide"):
        add("low", "style", "shapes_off_slide",
            f"形状超出页面 {sig['shapes_off_slide']} 个", "检查元素位置是否越界")
    fonts = signals.get("fonts") or {}
    if len(fonts) >= 4:
        add("info", "style", "font_mix",
            f"西文字体种类偏多: {fonts}",
            "统一西文字体，数字字母不要突然变字体")
    if text.count("——") >= 5:
        add("low", "style", "emdash", f"破折号 {text.count('——')} 处",
            "破折号改逗号/句号/括号")

    if _parse_err:
        add("high", "hard", "parse_error", f"文件解析异常: {_parse_err}",
            "检查文件是否损坏或非标准 OOXML")
    hard = sum(1 for f in findings if f["kind"] == "hard")
    style = sum(1 for f in findings if f["kind"] == "style")
    result = {"file": str(path), "mode": mode, "段落数": len(paras),
              "总字数": len(text.replace("\n", "")), "文档属性": meta,
              "结构信号": signals, "硬痕迹数": hard, "风格提示数": style,
              "分类统计": {c: sum(1 for f in findings if f["category"] == c)
                           for c in ("verified_anomaly", "tool_trace",
                                     "quality_warning")},
              "findings": findings}
    result["score"] = quality_score(result)
    return result



SUPPORTED_EXTENSIONS = {".docx", ".xlsx", ".pptx", ".txt", ".md"}
MAX_FILE_SIZE = 200 * 1024 * 1024


def audit_file(path, mode="report", ignore=(), rules_path=None):
    """Audit one local document and return the same structured report used by the CLI.

    This function never writes to or modifies the source document. It returns an
    error report for missing, unsupported, oversized, or unreadable files.
    Invalid modes and invalid custom rule files raise ValueError.
    """
    path = Path(path)
    raw = str(path)
    if mode not in MODES:
        raise ValueError("mode 必须是 academic、report 或 casual")
    if not path.exists():
        return {"file": raw, "error": "文件不存在", "findings": []}
    if not path.is_file():
        return {"file": raw, "error": "目标不是文件", "findings": []}
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        return {"file": raw, "error": f"不支持的扩展名: {path.suffix}", "findings": []}
    try:
        if path.stat().st_size > MAX_FILE_SIZE:
            return {"file": raw, "error": "文件超过200MB，跳过以防资源耗尽", "findings": []}
        return check(path, mode, tuple(ignore), rules_path)
    except (OSError, zipfile.BadZipFile, ElementTree.ParseError) as exc:
        return {"file": raw, "error": f"读取失败: {exc}", "findings": []}

def quality_score(report):
    """Four-dimension rule-based quality score; not an AI-authorship probability."""
    findings = report.get("findings", [])
    groups = {
        "document_integrity": {"parse_error": 30, "revisions": 12, "hidden_text": 10, "comments_left": 4},
        "traceability": {"generator_author": 10, "generator_note": 8, "template_date": 5, "zero_edit_time": 5, "residue": 12},
        "structure": {"formula_errors": 12, "hidden_sheets": 5, "hidden_slides": 5, "shapes_off_slide": 4, "empty_paragraphs": 3, "hardcoded_values": 2, "uniform_layout": 2, "heading_skip": 2},
        "writing_quality": {"zero_width": 10, "space_mix": 5, "cliche": 3, "uniform": 3, "emdash": 2, "font_mix": 2},
    }
    dimensions = {}
    for name, penalties in groups.items():
        deductions = []
        for item in findings:
            code = item.get("code") or item.get("rule")
            if code in penalties:
                count = (item.get("location") or {}).get("match_count", 1)
                points = min(penalties[code] * max(1, min(count, 3)), 25)
                deductions.append({"rule": code, "points": points,
                                   "reason": item.get("message") or item.get("detail")})
        dimensions[name] = {"score": max(0, 100 - sum(x["points"] for x in deductions)),
                            "deductions": deductions}
    overall = round(sum(x["score"] for x in dimensions.values()) / len(dimensions))
    return {"overall": overall, "dimensions": dimensions,
            "method": "固定规则扣分，非 AI 生成概率；仅供质量复核参考"}


def render_html(reports, title="文档质量审计报告"):
    import html
    rows = []
    for report in reports:
        name = html.escape(str(report.get("file", "")))
        if report.get("error"):
            rows.append("<section><h2>" + name + "</h2><p class='bad'>" +
                        html.escape(str(report["error"])) + "</p></section>")
            continue
        score = report.get("score") or quality_score(report)
        dims = "".join("<li>" + html.escape(k) + "：" + str(v["score"]) +
                       "/100</li>" for k, v in score["dimensions"].items())
        findings = "".join("<tr><td>" + html.escape(str(x.get("severity", x.get("level", "")))) +
            "</td><td>" + html.escape(str(x.get("message", x.get("detail", "")))) +
            "</td><td>" + html.escape(str(x.get("location") or "未定位")) +
            "</td><td>" + html.escape(str(x.get("fix", ""))) + "</td></tr>"
            for x in report.get("findings", []))
        rows.append("<section><h2>" + name + "</h2><p class='score'>综合评分：" +
            str(score["overall"]) + "/100</p><ul>" + dims + "</ul><table><thead><tr>" +
            "<th>级别</th><th>问题与证据位置</th><th>位置</th><th>建议</th></tr></thead><tbody>" +
            findings + "</tbody></table></section>")
    return """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>""" + html.escape(title) + """</title><style>
body{font:15px/1.65 system-ui,sans-serif;max-width:1100px;margin:32px auto;padding:0 18px;color:#222}
section{border:1px solid #ddd;border-radius:10px;padding:18px;margin:18px 0}
.score{font-size:1.3em;font-weight:bold}table{border-collapse:collapse;width:100%;font-size:14px}
td,th{border:1px solid #ddd;padding:8px;text-align:left;vertical-align:top}th{background:#f4f4f4}
.bad{color:#a22}li{margin:4px 0}</style><h1>""" + html.escape(title) + "</h1>" + "".join(rows) + "</html>"


def compare_reports(current, previous):
    """Compare current audit results with an earlier JSON report."""
    def normalize(payload):
        if isinstance(payload, dict) and "findings" in payload:
            return [payload]
        if isinstance(payload, dict):
            return [v for v in payload.values() if isinstance(v, dict) and "findings" in v]
        return []
    old = normalize(previous)
    new = normalize(current)
    def index(items):
        return {str(x.get("file")): x for x in items}
    oi, ni = index(old), index(new)
    result = {}
    for name in sorted(set(oi) | set(ni)):
        before, after = oi.get(name), ni.get(name)
        old_rules = {x.get("code") or x.get("rule") for x in (before or {}).get("findings", [])}
        new_rules = {x.get("code") or x.get("rule") for x in (after or {}).get("findings", [])}
        result[name] = {"status": "new" if before is None else ("removed" if after is None else "compared"),
                        "added_rules": sorted(str(x) for x in new_rules - old_rules),
                        "resolved_rules": sorted(str(x) for x in old_rules - new_rules),
                        "score_before": (before or {}).get("score", {}).get("overall"),
                        "score_after": (after or {}).get("score", {}).get("overall")}
    return result

def main():
    ap = argparse.ArgumentParser(description="中文文档自然度检查（只读审计）")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--mode", choices=list(MODES), default="report")
    ap.add_argument("--rules", type=Path, default=None)
    ap.add_argument("--strict", action="store_true", help="存在 high 级别问题时返回非 0")
    ap.add_argument("--ignore", default="", help="逗号分隔的规则名，如 cliche,uniform")
    ap.add_argument("--recursive", action="store_true", help="目录递归扫描支持的文档")
    ap.add_argument("--html", action="store_true", help="生成独立 HTML 报告")
    ap.add_argument("--out-dir", type=Path, default=Path("audit-reports"), help="报告输出目录")
    ap.add_argument("--compare", type=Path, default=None, help="与此前导出的 JSON 报告比较")
    args = ap.parse_args()
    ignore = tuple(s.strip() for s in args.ignore.split(",") if s.strip())
    supported = SUPPORTED_EXTENSIONS
    paths = []
    for raw in args.paths:
        candidate = Path(raw)
        if candidate.is_dir():
            if args.recursive:
                paths.extend(p for p in candidate.rglob("*") if p.is_file() and p.suffix.lower() in supported)
            else:
                paths.extend(p for p in candidate.iterdir() if p.is_file() and p.suffix.lower() in supported)
        else:
            paths.append(candidate)
    reports = []
    for path in paths:
        try:
            reports.append(audit_file(path, args.mode, ignore, args.rules))
        except ValueError as exc:
            print(f"配置错误: {exc}", file=sys.stderr)
            return 2
    payload = reports[0] if len(reports) == 1 else {r["file"]: r for r in reports}
    if args.json or args.html or args.compare:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        json_path = args.out_dir / "audit-report.json"
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        if args.html:
            (args.out_dir / "audit-report.html").write_text(render_html(reports), encoding="utf-8")
        if args.compare:
            previous = json.loads(args.compare.read_text(encoding="utf-8"))
            comparison = compare_reports(payload, previous)
            (args.out_dir / "audit-comparison.json").write_text(
                json.dumps(comparison, ensure_ascii=False, indent=2), encoding="utf-8")
            if not args.json:
                print(json.dumps(comparison, ensure_ascii=False, indent=2))
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        if args.strict and any(f.get("level") == "high" for r in reports for f in r.get("findings", [])):
            return 1
        return 0
    for report in reports:
        print(f"== {report['file']} (mode={args.mode}) ==")
        if "error" in report:
            print(f"错误: {report['error']}")
            continue
        print(f"综合评分 {report['score']['overall']}/100 · 段落 {report['段落数']} · "
              f"字数 {report['总字数']} · 硬痕迹 {report['硬痕迹数']} · 风格提示 {report['风格提示数']}")
        for f in report["findings"]:
            print(f"[{f['level']}] {f['detail']}")
            if f.get("location"):
                print(f"    位置: {f['location']}")
            print(f"    修复: {f['fix']}")
        if not report["findings"]:
            print("未发现明显痕迹。")
    if args.strict and any(f.get("level") == "high" for r in reports for f in r.get("findings", [])):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
