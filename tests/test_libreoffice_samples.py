"""真实 Office 样本测试：LibreOffice headless 实际保存的 docx/xlsx/pptx。

正常内容、无 AI 套话，验证 check_doc.py 不崩溃、不误报硬痕迹。
本机没有 soffice 时整组跳过（不伪造通过）。
注意：这是 LibreOffice 生成样本，不等同于 Microsoft Office 样本。
"""
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

pytestmark = pytest.mark.skipif(
    not (shutil.which("soffice") or shutil.which("libreoffice")),
    reason="本机无 LibreOffice，跳过真实样本测试",
)


@pytest.fixture(scope="module")
def samples(tmp_path_factory):
    spec = importlib.util.spec_from_file_location(
        "make_libreoffice_samples", ROOT / "examples" / "make_libreoffice_samples.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out_dir = tmp_path_factory.mktemp("libreoffice-samples")
    return {p.suffix: p for p in mod.make_samples(out_dir)}


def audit(path):
    out = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_doc.py"), "--json", str(path)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


def assert_clean_normal_sample(data):
    # 确实是 LibreOffice 实际保存的文件，不是手写 OOXML
    assert "LibreOffice" in data["文档属性"]["Application"]
    assert "error" not in data
    assert data["硬痕迹数"] == 0
    assert data["分类统计"]["verified_anomaly"] == 0
    assert all(f["severity"] not in ("high", "medium") for f in data["findings"])


def test_libreoffice_docx_no_false_positive(samples):
    data = audit(samples[".docx"])
    assert data["段落数"] >= 3
    assert_clean_normal_sample(data)


def test_libreoffice_xlsx_no_false_positive(samples):
    data = audit(samples[".xlsx"])
    assert_clean_normal_sample(data)


def test_libreoffice_pptx_no_false_positive(samples):
    data = audit(samples[".pptx"])
    assert data["结构信号"]["slides"] == 2
    assert_clean_normal_sample(data)
