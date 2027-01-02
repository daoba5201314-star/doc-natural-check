#!/usr/bin/env python3
"""Create a repaired copy of a supported document without overwriting its source.

Only explicit, deterministic repairs are supported. This module never rewrites
metadata, authorship, timestamps, revision history, formulas, or prose style.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree

SUPPORTED_TEXT = {".txt", ".md"}
SUPPORTED_OOXML = {".docx", ".xlsx", ".pptx"}
ZERO_WIDTH = ("\u200b", "\ufeff")
MAX_ENTRIES = 2000
MAX_UNCOMPRESSED = 100 * 1024 * 1024


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _default_output(source):
    return source.with_name(source.stem + "_repaired" + source.suffix)


def _clean_text(value, fixes):
    changed = value
    counts = {}
    if "remove_zero_width" in fixes:
        for char in ZERO_WIDTH:
            count = changed.count(char)
            if count:
                changed = changed.replace(char, "")
                counts["U+%04X" % ord(char)] = count
    if "normalize_spaces" in fixes:
        # This option is explicit. It standardizes ideographic spaces but
        # deliberately does not rewrite ordinary ASCII spacing or line breaks.
        count = changed.count("\u3000")
        if count:
            changed = changed.replace("\u3000", " ")
            counts["U+3000"] = count
    return changed, counts


def _repair_text_file(source, destination, fixes):
    if source.stat().st_size > MAX_UNCOMPRESSED:
        raise ValueError("text file exceeds the safety limit")
    raw = source.read_bytes()
    # Preserve a UTF-8 BOM if present; only remove embedded BOM characters.
    bom = raw.startswith(b"\xef\xbb\xbf")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("text file is not valid UTF-8; convert its encoding first") from exc
    updated, counts = _clean_text(text, fixes)
    if "trim_trailing_whitespace" in fixes:
        lines = updated.splitlines(keepends=True)
        trimmed = 0
        output = []
        for line in lines:
            ending = ""
            body = line
            if body.endswith("\r\n"):
                body, ending = body[:-2], "\r\n"
            elif body.endswith("\n") or body.endswith("\r"):
                body, ending = body[:-1], body[-1:]
            new_body = body.rstrip(" \t")
            trimmed += len(body) - len(new_body)
            output.append(new_body + ending)
        updated = "".join(output)
        if trimmed:
            counts["trailing_whitespace"] = trimmed
    encoded = updated.encode("utf-8")
    if bom:
        encoded = b"\xef\xbb\xbf" + encoded
    destination.write_bytes(encoded)
    return counts


def _register_namespaces(xml_bytes):
    try:
        for _, pair in ElementTree.iterparse(
            __import__("io").BytesIO(xml_bytes), events=("start-ns",)
        ):
            prefix, uri = pair
            try:
                ElementTree.register_namespace(prefix or "", uri)
            except ValueError:
                pass
    except ElementTree.ParseError:
        raise ValueError("invalid XML part in Office package")


def _repair_xml_part(name, data, fixes):
    # Restrict edits to visible text-bearing OOXML parts. Metadata, formulas,
    # relationship targets, comments, and document properties are untouched.
    if not name.endswith(".xml"):
        return data, {}
    if name.startswith("word/") and name.endswith(".xml"):
        allowed = name in {
            "word/document.xml", "word/footnotes.xml", "word/endnotes.xml",
            "word/header1.xml", "word/header2.xml", "word/header3.xml",
            "word/footer1.xml", "word/footer2.xml", "word/footer3.xml",
        } or re.fullmatch(r"word/(header|footer)\d+\.xml", name)
        if not allowed:
            return data, {}
    elif name.startswith("xl/"):
        allowed = name == "xl/sharedStrings.xml" or bool(
            re.fullmatch(r"xl/worksheets/sheet\d+\.xml", name)
        )
        if not allowed:
            return data, {}
    elif name.startswith("ppt/"):
        allowed = bool(re.fullmatch(
            r"ppt/(slides/slide\d+|notesSlides/notesSlide\d+)\.xml", name
        ))
        if not allowed:
            return data, {}
    else:
        return data, {}

    _register_namespaces(data)
    try:
        root = ElementTree.fromstring(data)
    except ElementTree.ParseError as exc:
        raise ValueError("invalid XML part: " + name) from exc

    counts = {}
    # Word paragraphs: preserve leading ideographic indentation as a real
    # paragraph property when normalize_spaces is explicitly selected.
    if name.startswith("word/") and "normalize_spaces" in fixes:
        w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        p_tag, ppr_tag = "{" + w_ns + "}p", "{" + w_ns + "}pPr"
        ind_tag = "{" + w_ns + "}ind"
        t_tag = "{" + w_ns + "}t"
        for paragraph in root.iter(p_tag):
            text_nodes = list(paragraph.iter(t_tag))
            leading = 0
            ppr = paragraph.find(ppr_tag)
            existing_ind = ppr.find(ind_tag) if ppr is not None else None
            has_existing_indent = bool(existing_ind is not None and any(
                key.endswith("firstLine") or key.endswith("firstLineChars")
                or key.endswith("left") for key in existing_ind.attrib
            ))
            if has_existing_indent:
                continue
            for node in text_nodes:
                value = node.text or ""
                if not value:
                    continue
                if value and all(ch == "\u3000" for ch in value):
                    leading += len(value)
                    node.text = ""
                    continue
                if value:
                    prefix = len(value) - len(value.lstrip("\u3000"))
                    if prefix:
                        leading += prefix
                        node.text = value[prefix:]
                    break
                else:
                    continue
            if leading:
                ppr = paragraph.find(ppr_tag)
                if ppr is None:
                    ppr = ElementTree.Element(ppr_tag)
                    paragraph.insert(0, ppr)
                ind = ppr.find(ind_tag)
                if ind is None:
                    ind = ElementTree.Element(ind_tag)
                    # CT_PPr sequence: ind comes before spacing/jc/rPr etc.
                    later = {"spacing","jc","rPr","sectPr","pPrChange","contextualSpacing","mirrorIndents","suppressOverlap","adjustRightInd","snapToGrid","textAlignment","textboxTightWrap","outlineLvl","divId","cnfStyle"}
                    pos = len(ppr)
                    for i, child in enumerate(ppr):
                        if child.tag.rsplit("}",1)[-1] in later:
                            pos = i; break
                    ppr.insert(pos, ind)
                ind.set("{" + w_ns + "}firstLineChars", str(min(leading, 4) * 100))
                counts["leading_ideographic_indent"] = (
                    counts.get("leading_ideographic_indent", 0) + leading
                )

    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] != "t":
            continue
        value = node.text or ""
        new_value, local_counts = _clean_text(value, fixes)
        if new_value != value:
            node.text = new_value
        for key, amount in local_counts.items():
            counts[key] = counts.get(key, 0) + amount

    if counts:
        out = ElementTree.tostring(root, encoding="utf-8", xml_declaration=True)
        # ElementTree drops namespace declarations not used by elements or
        # attributes (e.g. xmlns:w14 referenced only by mc:Ignorable).
        # Re-inject any original root declarations missing from the output.
        import re as _re
        orig_root = _re.search(rb"<[^!?][^>]*>", data)
        out_root = _re.search(rb"<[^!?][^>]*>", out)
        if orig_root and out_root:
            missing = []
            for decl in _re.findall(rb'xmlns(?::[A-Za-z0-9_.-]+)?="[^"]*"', orig_root.group(0)):
                name = decl.split(b"=",1)[0]
                if name + b"=" not in out_root.group(0):
                    missing.append(decl)
            if missing:
                insert_at = out_root.end() - (2 if out_root.group(0).endswith(b"/>") else 1)
                out = out[:insert_at] + b" " + b" ".join(missing) + out[insert_at:]
        return out, counts
    return data, {}


def _repair_ooxml(source, destination, fixes):
    counts = {}
    with zipfile.ZipFile(source, "r") as original:
        infos = original.infolist()
        if len(infos) > MAX_ENTRIES:
            raise ValueError("Office package contains too many entries")
        total = sum(item.file_size for item in infos)
        if total > MAX_UNCOMPRESSED:
            raise ValueError("Office package expands beyond the safety limit")
        for item in infos:
            member = PurePosixPath(item.filename)
            if member.is_absolute() or ".." in member.parts:
                raise ValueError("Office package contains an unsafe path")
        required = {
            ".docx": "word/document.xml",
            ".xlsx": "xl/workbook.xml",
            ".pptx": "ppt/presentation.xml",
        }[source.suffix.lower()]
        if required not in original.namelist():
            raise ValueError("file is not a valid " + source.suffix.lower() + " package")
        with zipfile.ZipFile(destination, "w") as repaired:
            for item in infos:
                data = original.read(item.filename)
                updated, local_counts = _repair_xml_part(item.filename, data, fixes)
                for key, amount in local_counts.items():
                    counts[key] = counts.get(key, 0) + amount
                repaired.writestr(item, updated)
    return counts


def repair_file(source, output=None, fixes=None):
    """Create a repaired copy. The source is never changed.

    fixes may contain: remove_zero_width, normalize_spaces,
    trim_trailing_whitespace. All fixes must be explicitly requested.
    """
    source = Path(source)
    fixes = set(fixes or ())
    allowed = {"remove_zero_width", "normalize_spaces", "trim_trailing_whitespace"}
    unknown = fixes - allowed
    if unknown:
        raise ValueError("unsupported repair(s): " + ", ".join(sorted(unknown)))
    if not fixes:
        raise ValueError("select at least one repair explicitly")
    if not source.is_file():
        raise FileNotFoundError(str(source))
    suffix = source.suffix.lower()
    if suffix not in SUPPORTED_TEXT | SUPPORTED_OOXML:
        raise ValueError("unsupported file format: " + suffix)
    if "trim_trailing_whitespace" in fixes and suffix not in SUPPORTED_TEXT:
        raise ValueError("trim_trailing_whitespace is currently supported for TXT and MD only")

    destination = Path(output) if output else _default_output(source)
    if destination.resolve() == source.resolve():
        raise ValueError("output must be different from the source file")
    if destination.suffix.lower() != suffix:
        raise ValueError("output extension must match the source format")
    if os.path.lexists(destination):
        raise FileExistsError("output already exists; choose another path")
    destination.parent.mkdir(parents=True, exist_ok=True)

    source_hash = _sha256(source)
    counts = {}
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix="dnc-repair-", suffix=suffix, dir=str(destination.parent), delete=False
        ) as temp:
            temp_path = Path(temp.name)
        if suffix in SUPPORTED_TEXT:
            counts = _repair_text_file(source, temp_path, fixes)
        else:
            counts = _repair_ooxml(source, temp_path, fixes)
        # Ensure a successful write and a readable output before publishing it.
        if suffix in SUPPORTED_OOXML:
            with zipfile.ZipFile(temp_path, "r") as check:
                bad_member = check.testzip()
                if bad_member:
                    raise ValueError("repaired Office package failed ZIP integrity check")
        try:
            os.link(str(temp_path), str(destination))
        except FileExistsError:
            raise FileExistsError("output already exists; choose another path")
        temp_path.unlink(missing_ok=True)
        temp_path = None
        if _sha256(source) != source_hash:
            destination.unlink(missing_ok=True)
            raise RuntimeError("source file changed during repair; output was discarded")
        return {
            "source": str(source),
            "output": str(destination),
            "source_sha256": source_hash,
            "output_sha256": _sha256(destination),
            "source_unchanged": True,
            "repairs_requested": sorted(fixes),
            "changes": counts,
            "change_count": sum(counts.values()),
            "status": "repaired" if counts else "no_changes_needed",
        }
    finally:
        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Create a separate repaired copy; the source file is never overwritten."
    )
    parser.add_argument("file")
    parser.add_argument("--output")
    parser.add_argument("--remove-zero-width", action="store_true")
    parser.add_argument("--normalize-spaces", action="store_true")
    parser.add_argument("--trim-trailing-whitespace", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--output-language", choices=["zh","en"], default="zh")
    args = parser.parse_args(argv)
    fixes = set()
    if args.remove_zero_width:
        fixes.add("remove_zero_width")
    if args.normalize_spaces:
        fixes.add("normalize_spaces")
    if args.trim_trailing_whitespace:
        fixes.add("trim_trailing_whitespace")
    try:
        result = repair_file(args.file, args.output, fixes)
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile, zlib.error, NotImplementedError) as exc:
        result = {"error": str(exc)}
        if args.json:
            print(json.dumps(result, ensure_ascii=False))
        else:
            print(("Repair failed: " if args.output_language=="en" else "修复失败：") + str(exc), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        if args.output_language == "en":
            print("Created a separate repaired copy: " + result["output"])
            print("Source unchanged: " + str(result["source_unchanged"]))
            print("Changes made: " + str(result["change_count"]))
            print("Change details: " + json.dumps(result["changes"], ensure_ascii=False))
        else:
            print("已生成独立副本：" + result["output"])
            print("原文件未修改：" + str(result["source_unchanged"]))
            print("实际修改数量：" + str(result["change_count"]))
            print("修改明细：" + json.dumps(result["changes"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
