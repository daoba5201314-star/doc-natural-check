#!/usr/bin/env python3
"""用 LibreOffice headless 真实保存 docx/xlsx/pptx 正常样本。

源文件（html/csv/fodp）只是输入；产出的三个文件由 LibreOffice
实际写入（文档属性 Application 含 LibreOffice），不是手写 OOXML。
内容为正常中文、无 AI 套话，用于验证 check_doc.py 不误报、不崩溃。

用法: python3 examples/make_libreoffice_samples.py [输出目录]
默认输出到 examples/libreoffice/。需要本机装有 soffice。
"""
import shutil
import subprocess
import sys
from pathlib import Path

DOCX_HTML = """<html><head><meta charset="utf-8"></head><body>
<h1>实验室值班记录</h1>
<p>周二下午三点，示波器二号通道的探头接触不良，换了一根备用探头后波形恢复正常。值班同学把故障写进了登记本，并通知了实验员老师。</p>
<p>下周的实验课需要提前准备电阻和电容，数量按每组一份计算，一共十二组。清单已经发到班级群里，周五之前确认。</p>
<p>另外，靠窗那台电脑的系统时间慢了十分钟，已经手动校准。</p>
</body></html>
"""

XLSX_CSV = """日期,项目,数量,单价,备注
2026-12-01,电阻,120,0.5,常用阻值各备一些
2026-12-02,电容,80,1.2,陶瓷电容
2026-12-03,导线,45,3.0,红黑各一半，长度一米左右
2026-12-05,面包板,12,8.5,每组一块
"""

PPTX_FODP = """<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0" xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" office:mimetype="application/vnd.oasis.opendocument.presentation" office:version="1.2">
<office:automatic-styles>
<style:style style:name="dp1" style:family="drawing-page"><style:drawing-page-properties presentation:background-visible="true" presentation:background-objects-visible="true"/></style:style>
<style:style style:name="gr1" style:family="graphic"><style:graphic-properties draw:fill="none" draw:stroke="none"/></style:style>
</office:automatic-styles>
<office:body><office:presentation>
<draw:page draw:name="page1" draw:style-name="dp1">
<draw:frame draw:style-name="gr1" svg:x="2cm" svg:y="2cm" svg:width="20cm" svg:height="3cm"><draw:text-box><text:p>单片机点灯实验汇报</text:p></draw:text-box></draw:frame>
<draw:frame draw:style-name="gr1" svg:x="2cm" svg:y="6cm" svg:width="20cm" svg:height="6cm"><draw:text-box><text:p>用 STC89C52 驱动一个发光二极管，延时函数控制闪烁间隔。第一次下载时串口号选错，改成 COM5 后成功。</text:p></draw:text-box></draw:frame>
</draw:page>
<draw:page draw:name="page2" draw:style-name="dp1">
<draw:frame draw:style-name="gr1" svg:x="2cm" svg:y="2cm" svg:width="20cm" svg:height="3cm"><draw:text-box><text:p>遇到的问题</text:p></draw:text-box></draw:frame>
<draw:frame draw:style-name="gr1" svg:x="2cm" svg:y="6cm" svg:width="20cm" svg:height="6cm"><draw:text-box><text:p>晶振选了 11.0592MHz，延时不准。后来按机器周期重新算了一遍，误差小了很多。</text:p></draw:text-box></draw:frame>
</draw:page>
</office:presentation></office:body></office:document>
"""

SOURCES = [
    ("normal.html", DOCX_HTML, "docx:MS Word 2007 XML", "normal.docx"),
    ("normal.csv", XLSX_CSV, "xlsx:Calc MS Excel 2007 XML", "normal.xlsx"),
    ("normal.fodp", PPTX_FODP, "pptx:Impress MS PowerPoint 2007 XML", "normal.pptx"),
]


def make_samples(out_dir):
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise RuntimeError("未找到 soffice/libreoffice，无法生成真实样本")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    made = []
    for src_name, content, filt, dst_name in SOURCES:
        src = out_dir / src_name
        src.write_text(content, encoding="utf-8")
        subprocess.run(
            [soffice, "--headless", "--norestore", "--convert-to", filt,
             "--outdir", str(out_dir), str(src)],
            check=True, capture_output=True, text=True, timeout=120,
        )
        dst = out_dir / dst_name
        if not dst.exists():
            raise RuntimeError(f"LibreOffice 未生成 {dst}")
        made.append(dst)
    return made


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "libreoffice"
    for p in make_samples(target):
        print(p)
