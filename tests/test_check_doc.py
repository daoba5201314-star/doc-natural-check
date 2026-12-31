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
