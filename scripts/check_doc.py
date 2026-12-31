#!/usr/bin/env python3
"""中文文档自然度检查：扫半角/全角空格混用、套话词频、段落均匀度、零宽字符、聊天残留。

用法:
    python3 check_doc.py 文件.docx [文件2.txt ...]
    python3 check_doc.py --json 文件.docx
只报告，不修改原文件。零依赖（docx 用标准库 zipfile 解析）。
"""
import argparse
import json
import re
import statistics
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

CLICHES = [
    "值得注意的是", "综上所述", "不仅", "而且", "随着", "快速发展",
    "广泛关注", "进一步", "有效性", "可行性", "具有重要意义",
    "在当今", "众所周知", "不难发现", "由此可见", "总而言之",
    "然而", "此外", "与此同时", "一方面", "另一方面",
]
RESIDUE = ["oaicite", "turn0search", "contentReference", "utm_source=chatgpt",
           "utm_source=claude", "当然可以", "如果你需要", "作为一个AI"]
ZERO_WIDTH = {"​": "U+200B 零宽空格", "‌": "U+200C",
              "‍": "U+200D", "﻿": "U+FEFF BOM", " ": "U+00A0 不换行空格"}


def read_docx(path: Path) -> tuple[str, dict]:
    meta = {}
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if "docProps/core.xml" in names:
            core = z.read("docProps/core.xml").decode("utf-8", "ignore")
            for tag in ("creator", "lastModifiedBy", "created", "modified",
                        "revision", "description"):
                m = re.search(rf"<[^:>]*:?{tag}[^>]*>([^<]*)<", core)
                if m:
                    meta[tag] = m.group(1)
        if "docProps/app.xml" in names:
            app = z.read("docProps/app.xml").decode("utf-8", "ignore")
            for tag in ("Application", "TotalTime", "Words", "Pages"):
                m = re.search(rf"<[^:>]*:?{tag}[^>]*>([^<]*)<", app)
                if m:
                    meta[tag] = m.group(1)
        xml = z.read("word/document.xml")
    root = ElementTree.fromstring(xml)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paras = []
    for p in root.iter(f"{{{ns['w']}}}p"):
        text = "".join(t.text or "" for t in p.iter(f"{{{ns['w']}}}t"))
        paras.append(text)
    return "\n".join(paras), meta


def check(text: str, meta: dict) -> dict:
    paras = [p for p in text.split("\n") if p.strip()]
    lengths = [len(p) for p in paras]
    report = {"段落数": len(paras), "总字数": len(text.replace("\n", ""))}

    half = text.count(" ")
    full = text.count("　")
    report["半角空格"] = half
    report["全角空格"] = full
    report["空格混用"] = half > 0 and full > 0

    report["零宽字符"] = {name: text.count(ch) for ch, name in ZERO_WIDTH.items()
                          if text.count(ch)}
    report["聊天残留"] = [r for r in RESIDUE if r in text]
    report["套话"] = {c: text.count(c) for c in CLICHES if text.count(c) >= 2}

    if len(lengths) >= 4:
        mean = statistics.mean(lengths)
        cv = statistics.pstdev(lengths) / mean if mean else 0
        report["段落平均长度"] = round(mean, 1)
        report["段落长度变异系数"] = round(cv, 3)
        report["段落过均匀"] = cv < 0.35

    report["破折号数"] = text.count("——")
    report["文档属性"] = meta
    warnings = []
    if report["空格混用"]:
        warnings.append("半角/全角空格混用")
    if report["零宽字符"]:
        warnings.append(f"含零宽字符: {report['零宽字符']}")
    if report["聊天残留"]:
        warnings.append(f"含聊天残留: {report['聊天残留']}")
    if report.get("段落过均匀"):
        warnings.append("段落长度过均匀，像模板生成")
    if meta.get("creator", "").lower() in ("python-docx", "un-named"):
        warnings.append(f"作者是生成库名: {meta['creator']}")
    if meta.get("created", "").startswith("2013"):
        warnings.append(f"创建时间是模板日期: {meta['created']}")
    if meta.get("TotalTime") == "0" and report["总字数"] > 500:
        warnings.append("总编辑时间为0但正文较长")
    report["警告"] = warnings
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="中文文档自然度检查")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    for raw in args.paths:
        path = Path(raw)
        if path.suffix.lower() == ".docx":
            text, meta = read_docx(path)
        else:
            text, meta = path.read_text(encoding="utf-8", errors="ignore"), {}
        report = check(text, meta)
        if args.json:
            print(json.dumps({str(path): report}, ensure_ascii=False, indent=2))
        else:
            print(f"== {path} ==")
            for k, v in report.items():
                print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
