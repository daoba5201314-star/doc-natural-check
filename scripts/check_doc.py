#!/usr/bin/env python3
"""中英文文档自然度检查：零依赖、只读审计。

自动检测文档语言（中英文字符比例）：中文走 zh 套话规则，
英文走 rules/en_cliches.json，混合文档两者都查。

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
import zlib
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
    # en_cliche_score: 英文套话加权总分阈值（单词权重见 rules/en_cliches.json）
    "academic": {"cliche_min": 4, "uniform_cv": 0.25, "en_cliche_score": 12},
    "report": {"cliche_min": 3, "uniform_cv": 0.30, "en_cliche_score": 9},
    "casual": {"cliche_min": 2, "uniform_cv": 0.35, "en_cliche_score": 6},
}
EN_RULES_PATH = Path(__file__).resolve().parent.parent / "rules" / "en_cliches.json"
DEFAULT_EN_CLICHES = [
    {"term": "delve", "weight": 3, "category": "verb"},
    {"term": "tapestry", "weight": 3, "category": "metaphor"},
    {"term": "it's important to note", "weight": 3, "category": "phrase"},
    {"term": "furthermore", "weight": 2, "category": "transition"},
    {"term": "moreover", "weight": 2, "category": "transition"},
    {"term": "in conclusion", "weight": 2, "category": "transition"},
    {"term": "pivotal", "weight": 2, "category": "adjective"},
    {"term": "crucial", "weight": 2, "category": "adjective"},
    {"term": "robust", "weight": 2, "category": "adjective"},
    {"term": "leverage", "weight": 2, "category": "verb"},
    {"term": "utilize", "weight": 2, "category": "verb"},
    {"term": "comprehensive", "weight": 2, "category": "adjective"},
]


def load_en_cliches(rules):
    """英文套话库：自定义规则里的 en_cliches 优先，其次 rules/en_cliches.json。"""
    if rules.get("en_cliches"):
        return rules["en_cliches"]
    try:
        data = json.loads(EN_RULES_PATH.read_text(encoding="utf-8"))
        return data.get("cliches") or DEFAULT_EN_CLICHES
    except (OSError, json.JSONDecodeError):
        return DEFAULT_EN_CLICHES


def detect_language(text):
    """按中英文字符比例判语言：zh / en / mixed / unknown。"""
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    total = cjk + latin
    if total == 0:
        lang = "unknown"
    else:
        ratio = cjk / total
        if ratio >= 0.8:
            lang = "zh"
        elif ratio <= 0.2:
            lang = "en"
        else:
            lang = "mixed"
    return {"language": lang, "cjk_chars": cjk, "latin_chars": latin}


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
        if len(names) > 2000 or sum(i.file_size for i in z.infolist()) > 100*1024*1024:
            return "", {}, {"parse_error": "Office package expands beyond the safety limit"}
        _req = {".docx":"word/document.xml",".xlsx":"xl/workbook.xml",".pptx":"ppt/presentation.xml"}.get(path.suffix.lower())
        if _req and _req not in names:
            return "", {}, {"parse_error": "file is not a valid " + path.suffix.lower() + " package"}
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
            sheets = [n for n in names if re.match(r"xl/worksheets/sheet\d+\.xml", n)]
            formulas = values = 0
            for s in sheets:
                xml = z.read(s).decode("utf-8", "ignore")
                formulas += xml.count("<f>") + xml.count("<f ")
                values += len(re.findall(r"<v>[^<]+</v>", xml))
            signals["sheets"] = len(sheets)
            if "xl/workbook.xml" in names:
                wb = z.read("xl/workbook.xml").decode("utf-8", "ignore")
                signals["hidden_sheets"] = wb.count('state="hidden"') + wb.count('state="veryHidden"')
                signals["sheet_names"] = re.findall(r'<sheet name="([^"]+)"', wb)
            signals["formula_cells"] = formulas
            signals["value_cells"] = values
            for sh in sheets:
                xml = z.read(sh).decode("utf-8", "ignore")
                texts.extend(re.findall(r'<t[^>]*>([^<]*)</t>', xml))
                signals["hidden_rows"] = signals.get("hidden_rows", 0) + xml.count('hidden="1"')
                errs = re.findall(r'<c r="([A-Z]+\d+)"[^>]*>(?:<f[^>]*>[^<]*</f>)?<v>(#\w+[!?/]*)</v>', xml)
                signals.setdefault("formula_error_cells", []).extend(
                    {"part": sh, "cell": c, "value": v} for c, v in errs)
                signals["formula_errors"] = signals.get("formula_errors", 0) + sum(
                    xml.count(e) for e in ("#DIV/0!", "#VALUE!", "#REF!", "#NAME?"))
                signals["data_validations"] = signals.get("data_validations", 0) + xml.count("<dataValidation ")
                signals["conditional_formats"] = signals.get("conditional_formats", 0) + xml.count("<conditionalFormatting")
                cols = {}
                for ref in re.findall(r'<c r="([A-Z]+)\d+"[^>]*>(?:<f[ >])', xml):
                    cols[ref] = cols.get(ref, 0) + 1
                signals["formula_columns"] = cols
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
    "cliche_en": ("quality_warning", "low"),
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
        try:
            text = path.read_bytes().decode("utf-8-sig")
            meta, signals = {}, {}
        except UnicodeDecodeError:
            text, meta, signals = "", {}, {"parse_error": "text file is not valid UTF-8; convert its encoding first"}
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
                "核实每个位置：无意的零宽字符可删除；U+200C/U+200D 可能有语义，不要自动删除",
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
    lang_info = detect_language(text)
    lang = lang_info["language"]
    if lang in ("zh", "mixed"):
        cliches = {c: text.count(c) for c in rules["cliches"]
                   if text.count(c) >= cfg["cliche_min"]}
        if cliches:
            add("low", "style", "cliche", f"套话高频: {cliches}",
                "低置信度写作提示：结合上下文判断是否重复或空泛，不要为降低提示而机械替换")
    if lang in ("en", "mixed"):
        en_hits, en_score = {}, 0
        for item in load_en_cliches(rules):
            term = item["term"] if isinstance(item, dict) else item
            weight = item.get("weight", 1) if isinstance(item, dict) else 1
            n = len(re.findall(r"\b" + re.escape(term) + r"\b", text, re.I))
            if n:
                en_hits[term] = n
                en_score += n * weight
        if en_score >= cfg["en_cliche_score"]:
            add("low", "style", "cliche_en",
                f"英文套话加权分 {en_score}: {en_hits}",
                "低置信度写作提示：结合上下文判断，不要为降低提示而机械替换")
    if len(lengths) >= 4:
        mean = statistics.mean(lengths)
        cv = statistics.pstdev(lengths) / mean if mean else 0
        if cv < cfg["uniform_cv"]:
            add("low", "style", "uniform",
                f"段落长度变异系数 {cv:.3f}，过均匀",
                "低置信度提示：结合内容判断段落组织是否自然，不要为降低提示而机械拆分")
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
            findings.append(finding(
                "medium", "hard", "formula_errors",
                f"公式错误值 {sig['formula_errors']} 处", "检查公式引用与除零",
                {"file_type": "xlsx",
                 "locations": sig.get("formula_error_cells", [])}))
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
    emdashes = text.count("——") + len(re.findall(r"(?<!—)—(?!—)", text))
    if emdashes >= 5:
        add("low", "style", "emdash", f"破折号/em dash {emdashes} 处",
            "破折号改逗号/句号/括号")

    if _parse_err:
        add("high", "hard", "parse_error", f"文件解析异常: {_parse_err}",
            "检查文件是否损坏或非标准 OOXML")
    hard = sum(1 for f in findings if f["kind"] == "hard")
    style = sum(1 for f in findings if f["kind"] == "style")
    return {"file": str(path), "mode": mode,
            "language": lang_info["language"], "语言检测": lang_info,
            "段落数": len(paras),
            "总字数": len(text.replace("\n", "")), "文档属性": meta,
            "结构信号": signals, "硬痕迹数": hard, "风格提示数": style,
            "分类统计": {c: sum(1 for f in findings if f["category"] == c)
                         for c in ("verified_anomaly", "tool_trace",
                                   "quality_warning")},
            "findings": findings}




OUTPUT_LANGUAGES = {"zh", "en"}

_EN_MESSAGES = {
    "zero_width": "Invisible Unicode characters were found in the document.",
    "residue": "A possible chat or tool residue marker was found.",
    "generator_author": "The document creator field appears to contain a software-library name.",
    "template_date": "The creation timestamp resembles a template date and should be verified.",
    "generator_note": "The document description contains a generator-related note.",
    "zero_edit_time": "The recorded editing time is zero although the document has substantial text.",
    "space_mix": "Half-width and full-width spaces are mixed in the document.",
    "hardcoded_values": "The spreadsheet contains many value cells but no detected formulas; this may be normal for a data-only sheet.",
    "uniform_layout": "The slides have an identical number of shapes, which may indicate a repetitive layout.",
    "cliche": "Frequent formulaic Chinese phrases were detected.",
    "cliche_en": "Weighted English style-phrase signals exceeded the selected threshold.",
    "uniform": "Paragraph lengths are unusually similar.",
    "hidden_text": "Hidden text runs were detected.",
    "heading_skip": "The heading hierarchy appears to skip one or more levels.",
    "revisions": "Unaccepted tracked changes were detected.",
    "comments_left": "The document contains comments.",
    "empty_paragraphs": "The document contains multiple empty paragraphs.",
    "formula_errors": "Spreadsheet formula error values were detected.",
    "hidden_sheets": "The workbook contains hidden worksheets.",
    "hidden_slides": "The presentation contains hidden slides.",
    "shapes_off_slide": "Some presentation shapes extend beyond the slide boundaries.",
    "font_mix": "The document uses a relatively large variety of Latin-script fonts.",
    "emdash": "The document contains frequent em dashes or Chinese em dashes.",
    "parse_error": "The document could not be parsed reliably.",
}
_EN_FIXES = {
    "zero_width": "Verify each reported location. Remove invisible characters only if they are unintended, then audit the file again.",
    "residue": "Verify the context and remove unintended chat or tool residue. Review tracking parameters in links where appropriate.",
    "generator_author": "Verify the document's actual origin and creator information. Do not falsify metadata.",
    "template_date": "Verify the source template and timestamp. Do not change the date to make the file appear human-created.",
    "generator_note": "Verify the note's origin and purpose. Correct it only if it is factually wrong.",
    "zero_edit_time": "Verify the document export workflow. Do not fabricate editing time.",
    "space_mix": "Use consistent spacing where appropriate; use paragraph formatting rather than repeated spaces for indentation.",
    "hardcoded_values": "Where cells represent derived totals or averages, consider using formulas. Data-only tables may be appropriate.",
    "uniform_layout": "Review whether key slides would benefit from a more varied layout.",
    "cliche": "Treat this as a low-confidence style hint. Review context and repetition; do not mechanically replace phrases.",
    "cliche_en": "Treat this as a low-confidence style hint. Review context and repetition; do not mechanically replace words.",
    "uniform": "Review paragraph rhythm for readability. Similar paragraph lengths may be intentional.",
    "hidden_text": "Verify whether the hidden text is intentional before delivery.",
    "heading_skip": "Review heading levels and use a consistent hierarchy.",
    "revisions": "Review tracked changes and accept or reject them as appropriate before delivery.",
    "comments_left": "Review whether comments should remain in the delivered document.",
    "empty_paragraphs": "Use paragraph spacing instead of empty paragraphs when appropriate.",
    "formula_errors": "Inspect the reported cells and verify formula references and division operations.",
    "hidden_sheets": "Verify whether hidden worksheets should be included in the delivered workbook.",
    "hidden_slides": "Verify whether hidden slides should remain in the delivered presentation.",
    "shapes_off_slide": "Review the positions of elements that extend beyond slide boundaries.",
    "font_mix": "Review font consistency where it affects readability.",
    "emdash": "Review punctuation for readability; do not change punctuation mechanically.",
    "parse_error": "Check whether the file is damaged or uses an unsupported/non-standard OOXML structure.",
}
_EN_ERRORS = (
    ("不支持的审计模式", "Unsupported audit mode"),
    ("文件不存在", "File not found"),
    ("不支持的扩展名", "Unsupported file extension"),
    ("文件超过200MB，跳过以防资源耗尽", "File exceeds 200 MB and was skipped to prevent resource exhaustion"),
    ("文件解析失败", "Document parsing failed"),
    ("读取失败", "Document could not be read"),
)


def localize_report(report, output_language="zh"):
    """Add localized presentation fields while preserving the stable legacy schema."""
    if output_language not in OUTPUT_LANGUAGES:
        raise ValueError("output_language must be 'zh' or 'en'")
    result = dict(report)
    result["output_language"] = output_language
    if output_language == "zh":
        result["localized"] = {
            "language": "zh",
            "summary": "审计完成。" if not report.get("error") else "审计未能完成。",
            "error": report.get("error"),
            "findings": [
                {"code": f.get("code", f.get("rule")),
                 "severity": f.get("severity", f.get("level")),
                 "category": f.get("category"), "layer": f.get("layer"),
                 "message": f.get("message", f.get("detail", "")),
                 "fix": f.get("fix", ""),
                 "location": f.get("location"), "evidence": f.get("evidence")}
                for f in report.get("findings", [])
            ],
        }
        return result

    error = report.get("error")
    if error:
        translated_error = error
        for source, target in _EN_ERRORS:
            if error.startswith(source):
                translated_error = target + error[len(source):]
                break
    else:
        translated_error = None
    findings = []
    for item in report.get("findings", []):
        code = item.get("code", item.get("rule", ""))
        original = item.get("message", item.get("detail", ""))
        message = _EN_MESSAGES.get(code, "A document quality signal was detected.")
        if code == "residue":
            marker = original.split(":", 1)[-1].strip()
            if marker:
                message += " Marker: " + marker
        elif code == "zero_width" and item.get("evidence", {}).get("unicode"):
            message += " Unicode: " + item["evidence"]["unicode"] + "."
        findings.append({
            "code": code,
            "severity": item.get("severity", item.get("level")),
            "category": item.get("category"),
            "layer": item.get("layer"),
            "message": message,
            "fix": _EN_FIXES.get(code, "Review the evidence and verify the finding in the original document."),
            "location": item.get("location"),
            "evidence": item.get("evidence"),
            "original_message": original,
        })
    return {
        **result,
        "localized": {
            "language": "en",
            "summary": (
                f"Audit completed: {len(findings)} finding(s) reported."
                if not error else "The audit could not be completed."
            ),
            "error": translated_error,
            "findings": findings,
        },
    }


def audit_file(path, mode="report", ignore=(), rules_path=None, output_language="zh"):
    """Return a structured audit report for one file.

    This is the stable in-process entry point used by the HTTP and MCP
    adapters. It shares the same implementation as the CLI and never writes
    to the source document.
    """
    path = Path(path)
    if output_language not in OUTPUT_LANGUAGES:
        return {"file": str(path), "error": "output_language must be zh or en", "findings": []}
    if mode not in MODES:
        return localize_report({"file": str(path), "error": f"不支持的审计模式: {mode}", "findings": []}, output_language)
    if not path.exists():
        return localize_report({"file": str(path), "error": "文件不存在", "findings": []}, output_language)
    if path.suffix.lower() not in (".docx", ".xlsx", ".pptx", ".txt", ".md"):
        return localize_report({"file": str(path), "error": f"不支持的扩展名: {path.suffix}", "findings": []}, output_language)
    try:
        if path.stat().st_size > 200 * 1024 * 1024:
            return localize_report({"file": str(path), "error": "文件超过200MB，跳过以防资源耗尽", "findings": []}, output_language)
        report = check(path, mode, tuple(ignore), rules_path)
        parse_error = report.get("结构信号", {}).get("parse_error")
        if parse_error:
            return localize_report({
                "file": str(path),
                "error": f"文件解析失败: {parse_error}",
                "findings": [],
            }, output_language)
        return localize_report(report, output_language)
    except (OSError, zipfile.BadZipFile, ElementTree.ParseError, zlib.error, NotImplementedError, RuntimeError) as exc:
        return localize_report({"file": str(path), "error": f"读取失败: {exc}", "findings": []}, output_language)


def main():
    ap = argparse.ArgumentParser(description="中英文文档自然度检查（只读审计）")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--output-language", choices=sorted(OUTPUT_LANGUAGES), default="zh",
                    help="localized presentation language: zh or en (default: zh)")
    ap.add_argument("--mode", choices=list(MODES), default="report")
    ap.add_argument("--rules", type=Path, default=None)
    ap.add_argument("--strict", action="store_true", help="存在 high 级别问题时返回非 0")
    ap.add_argument("--ignore", default="",
                    help="逗号分隔的规则名，如 cliche,uniform")
    args = ap.parse_args()
    ignore = tuple(s.strip() for s in args.ignore.split(",") if s.strip())
    reports = []
    for raw in args.paths:
        path = Path(raw)
        if not path.exists():
            reports.append(localize_report({"file": raw, "error": "文件不存在", "findings": []}, args.output_language))
            continue
        if path.suffix.lower() not in (".docx", ".xlsx", ".pptx", ".txt", ".md"):
            reports.append(localize_report({"file": raw, "error": f"不支持的扩展名: {path.suffix}",
                            "findings": []}, args.output_language))
            continue
        if path.stat().st_size > 200 * 1024 * 1024:
            reports.append(localize_report({"file": raw, "error": "文件超过200MB，跳过以防资源耗尽",
                            "findings": []}, args.output_language))
            continue
        try:
            reports.append(localize_report(check(path, args.mode, ignore, args.rules), args.output_language))
        except ValueError as exc:
            print(f"配置错误: {exc}", file=sys.stderr)
            return 2
        except (OSError, zipfile.BadZipFile, ElementTree.ParseError, zlib.error, NotImplementedError, RuntimeError) as exc:
            reports.append(localize_report({"file": raw, "error": f"读取失败: {exc}",
                            "findings": []}, args.output_language))
    if args.json:
        payload = reports[0] if len(reports) == 1 else {r["file"]: r for r in reports}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        if args.strict and any(f["level"] == "high" for r in reports for f in r["findings"]):
            return 1
        return 0
    for report in reports:
        if args.output_language == "en":
            print(f"== {report['file']} (mode={args.mode}; document language={report.get('language', 'unknown')}) ==")
            localized = report.get("localized", {})
            if "error" in report:
                print("Error: " + (localized.get("error") or report["error"]))
                continue
            print(localized.get("summary", "Audit completed."))
            for item in localized.get("findings", []):
                print(f"[{item.get('severity')}] {item.get('message')}")
                if item.get("location"):
                    print("    Location: " + str(item["location"]))
                print("    Recommendation: " + item.get("fix", ""))
            if not localized.get("findings"):
                print("No notable signals were found.")
        else:
            print(f"== {report['file']} (mode={args.mode}) ==")
            if "error" in report:
                print(f"错误: {report['error']}")
                continue
            print(f"段落 {report['段落数']} · 字数 {report['总字数']} · "
                  f"硬痕迹 {report['硬痕迹数']} · 风格提示 {report['风格提示数']}")
            for f in report["findings"]:
                print(f"[{f['level']}] {f['detail']}")
                if f.get("location"):
                    print(f"    位置: {f['location']}")
                print(f"    修复: {f['fix']}")
            if not report["findings"]:
                print("未发现明显痕迹。")
        if args.strict and any(f["level"] == "high" for f in report["findings"]):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
