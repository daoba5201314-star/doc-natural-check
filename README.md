# doc-natural-check

**中文：** 零依赖的文档审计与修复工具。支持 Word、Excel、PowerPoint、TXT 和 Markdown；先检查问题，再经用户确认修复，生成独立副本并重新审计。

**English:** A zero-dependency document audit and repair tool. Audit Word, Excel, PowerPoint, TXT, and Markdown files, review evidence, approve safe corrections, create a separate repaired copy, and run the audit again.

Supports Chinese, English, and mixed-language documents. The auditor detects the document language and applies the corresponding text rules. The language used to explain results should follow the user's conversation language, not the document language.

> **Boundary / 使用边界:** This is not an AI-authorship detector and does not estimate the probability that AI wrote a document. It does not guarantee passing any AI detector. Repairs require user approval and always create a separate copy. The tool never falsifies metadata or revision history. Style signals are low-confidence clues that require context.

## 功能 / Features

| Area | 中文 | English |
|---|---|---|
| 文件属性 / Metadata | 作者、时间、修订、编辑时间、生成器备注 | Creator, timestamps, revisions, editing time, generator notes |
| 结构 / Structure | 隐藏内容、标题层级、批注、表格/工作表/幻灯片信号 | Hidden content, heading levels, comments, table/sheet/slide signals |
| 文本 / Text | 零宽字符、聊天残留、中文套话 | Zero-width characters, chat residue, Chinese clichés |
| 英文风格 / English style | — | Weighted English phrase rules in `rules/en_cliches.json` |
| 语言 / Language | 中文、英文、中英混合自动判断 | Automatic zh/en/mixed language detection |
| 修复 / Repair | 用户确认后修复明确支持的字符和空格问题，另存副本并复检 | User-approved deterministic text/spacing repairs, separate output copy, and re-audit |

## Supported formats / 支持格式

`.docx`, `.xlsx`, `.pptx`, `.txt`, `.md`.

Core auditing uses the Python standard library and has no additional Python package dependencies.

## Quick start / 快速开始

```bash
git clone https://github.com/daoba5201314-star/doc-natural-check.git
cd doc-natural-check
python3 scripts/check_doc.py path/to/document.docx
python3 scripts/check_doc.py --json --mode academic --output-language en path/to/thesis.docx
```

Windows users can try `py` instead of `python3`:

```powershell
py scripts/check_doc.py path/to/document.docx
```

Modes:
- `academic`: academic writing; more tolerant of common formulaic phrases.
- `report`: general reports (default).
- `casual`: informal writing.

Optional rule filtering:

```bash
python3 scripts/check_doc.py --ignore cliche,uniform path/to/document.docx
```

## Repair workflow / 文档修复

The workflow is **audit → show a repair plan → get user approval → create a separate copy → re-audit**. The source file is never overwritten.

The deterministic repair engine supports removing U+200B/embedded U+FEFF, optional full-width space normalization, and trailing-whitespace cleanup for TXT/MD. Context-dependent content edits require a real editing-capable agent, an explicit user-approved plan, and a separate output copy. Authorship, timestamps, revision history, citations, formulas, and AI-style signals are not automatically rewritten.

```bash
python3 scripts/repair_doc.py document.docx --json --remove-zero-width
python3 scripts/repair_doc.py document.docx --normalize-spaces
python3 scripts/repair_doc.py notes.txt --remove-zero-width --trim-trailing-whitespace
```

See [Bilingual Repair Guide](docs/REPAIR_GUIDE_BILINGUAL.md) for supported repairs, limitations, and AI-assisted editing rules.

## Authenticity review / 真实性信息核查

When metadata, timestamps, revision history, provenance, or citations look unusual, the skill explains the evidence and its limitations, suggests ways to verify the information, and guides legitimate corrections only when supported by evidence and approved by the user. It never fabricates authorship, timestamps, revision history, or sources. An anomaly alone is not proof of misconduct or AI authorship. See the bilingual repair guide.

## Use with an AI agent / 在 AI Agent 中使用

If your agent supports GitHub-based skill installation, local file access, and command execution, ask it to inspect its own installation rules and capabilities first:

```text
Install https://github.com/daoba5201314-star/doc-natural-check as a skill.
Read SKILL.md, check your platform's file-access and command-execution permissions,
and tell me exactly how to upload a supported document and run a read-only audit.
Do not claim installation or auditing succeeded unless you actually performed it.
```

For Chinese-speaking users:

```text
请先检查你当前平台支持的 Skill 安装方式、文件访问和命令执行权限。
如果支持，请安装 https://github.com/daoba5201314-star/doc-natural-check 并阅读 SKILL.md。
告诉我如何上传支持的文档并运行只读审计；没有实际执行时，不要声称已经安装或检查。
```

Platform support varies. Reading a skill prompt does not automatically grant access to local files or permission to execute Python. If those capabilities are unavailable, the agent must explain the limitation rather than fabricate an audit.

## Language behavior / 语言行为

The document language and the conversation language are independent:

- English request + Chinese document: apply Chinese document rules; explain findings in English.
- Chinese request + English document: apply English document rules; explain findings in Chinese.
- Mixed document: apply both Chinese and English text rules.
- Preserve original evidence excerpts. Translate explanations, not the underlying evidence.

The current script detects document language automatically. Select the report presentation language independently with `--output-language zh|en`. The JSON response keeps the legacy fields for compatibility and adds a `localized` object containing a translated summary, errors, finding messages, and recommendations. Original evidence is preserved, and English findings include the original message for traceability. HTTP and MCP adapters expose the same `output_language` option. The document-language detector still selects Chinese/English/mixed audit rules independently of the requested report language.

## Interpreting results / 如何理解结果

- **high**: prioritize verification; often a concrete character or residue signal.
- **medium**: verify against the file's origin and context.
- **low**: a style or formatting hint; it may be normal and is not proof of AI authorship.
- `confidence` is a rule-based reference level, not an AI probability.

Always inspect the evidence and location. Do not mechanically rewrite natural text just to reduce a score.

## Privacy / 隐私

When running locally, the file is processed on your own computer. When using a third-party AI platform or online service, review its file-handling and privacy policy first. Do not upload sensitive documents unless you are comfortable with that service's handling of them.

The repository's web-upload entry is a controlled test design, not a public, anonymous, unlimited service. It requires server configuration and an access token. Never share access tokens, passwords, or verification codes.

## Tests / 测试

Run the test suite before submitting changes:

```bash
pytest tests/ -q
```

Tests include hand-built OOXML fixtures and generated samples. Their coverage should not be described as complete compatibility testing for every Microsoft Office version.

## Documentation / 文档

- [中文新手指南 / Chinese quick start](docs/QUICK_START_CN.md)
- [English quick start](docs/QUICK_START_EN.md)
- [Office compatibility test plan](docs/OFFICE_COMPATIBILITY_TEST_PLAN.md)
- [Bilingual repair guide](docs/REPAIR_GUIDE_BILINGUAL.md)

## Contributing / 参与贡献

Chinese rules are maintained in `rules/default_rules.json`; English phrase rules are in `rules/en_cliches.json`. Please add tests for behavior changes and run `pytest tests/ -q` before opening a pull request.

## License

MIT
