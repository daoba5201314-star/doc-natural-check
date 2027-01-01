---
name: doc-natural-check
description: >
  中文：只读检查 Word、Excel、PowerPoint、TXT 和 Markdown 文档的文件属性、
  结构格式、异常字符、聊天残留及写作风格提示。支持中文、英文和混合文档。
  English: Read-only audit of Word, Excel, PowerPoint, TXT, and Markdown files
  for metadata, structural issues, hidden characters, chat residue, and writing-style
  signals. Supports Chinese, English, and mixed-language documents.
---

# doc-natural-check｜文档质量与异常痕迹审计

## 0. 语言规则 / Language policy

**必须区分用户交流语言与文档内容语言。两者不能混为一谈。**

- 用用户当前交流时使用的语言解释流程、结果、错误和建议。用户用中文交流就用中文；用户用英文交流就用英文。用户明确指定报告语言时，以指定语言为准。
- 文档语言由审计程序根据文档文本自动判断：中文（zh）、英文（en）、混合（mixed）或未知（unknown）。文档语言决定启用哪套文本规则，不决定回复用户时使用哪种语言。
- 用户用英文要求检查中文论文：按中文文档规则审计，但用英文向用户解释结果；引用中文证据时保留原文，并提供英文说明。
- 用户用中文要求检查英文报告：按英文文档规则审计，但用中文解释结果。
- 混合文档同时应用中文和英文规则；不要因为用户交流语言不同而跳过任何一套规则。
- 如果无法确定用户偏好的交流语言，先沿用用户最近一条消息的语言；必要时只问一个简短问题。

**Keep the user's conversation language separate from the document language.**

- Explain the workflow, findings, errors, and recommendations in the language the user is currently using. If the user writes in Chinese, respond in Chinese; if they write in English, respond in English. Follow an explicitly requested report language.
- The audit program detects the document language from its text: Chinese (zh), English (en), mixed, or unknown. Document language selects text-audit rules; it does not select the language used to communicate with the user.
- If a user writes in English and uploads a Chinese thesis, audit it with Chinese document rules but explain the results in English. Preserve Chinese evidence excerpts and explain them in English.
- If a user writes in Chinese and uploads an English report, use English document rules but explain the results in Chinese.
- Mixed-language documents must be checked with both Chinese and English rules.
- If the user's preferred conversation language is unclear, follow their latest message and ask one brief question only when necessary.

## 1. 目标与边界 / Purpose and limits

本 Skill 用于交付前的文档质量与异常痕迹审计，帮助用户发现可核实的问题。它不是可靠的 AI 作者鉴定器，也不承诺通过学校、雇主或平台的 AI 检测。

This skill audits document quality and traceable anomalies before delivery. It is not a reliable AI-authorship detector and does not guarantee that a document will pass any school's, employer's, or platform's AI detector.

- **本 Skill 只提供审计，不提供文档修订或自动排版功能。** 不修改、覆盖、重命名或另存用户上传的原始文件，也不得声称已经生成“修订副本”。
- 用户询问如何修改时，可以提供逐项修改建议、示例文字或人工操作步骤；不得主动承诺替用户修改文件。
- 只有在当前 Agent 确实具备独立、已验证的文档编辑工具，且用户明确授权后，才可以通过该工具另行处理。必须将编辑与本 Skill 的只读审计区分开，先保留原文件，再输出独立副本，并核实文件确实生成。若没有这样的工具，明确说明只能提供修改清单，不能生成修订副本。
- 不伪造作者、创建时间、编辑时间或修订记录，不提供隐藏 AI 使用或绕过检测的方法。
- confidence 是规则参考等级，不是 AI 生成概率。
- 风格提示可能误报。常见词语、连接词或整齐排版本身不能证明 AI 生成。
- 作业必须遵守课程和学校关于 AI 使用的规定。

- **This skill performs audits only; it does not provide document editing or automatic reformatting.** Never modify, overwrite, rename, or save over a user's uploaded source file, and never claim that a “revised copy” has been generated.
- If the user asks how to fix an issue, provide a finding-by-finding correction checklist, sample wording, or manual steps. Do not proactively promise to edit the file.
- Editing is allowed only through a separate, actually available and verified document-editing tool, after the user explicitly authorizes it. Keep that editing task separate from this read-only audit; preserve the source, save a separate copy, and verify that the output file really exists. If no such tool is available, say that you can provide recommendations but cannot generate a revised copy.
- Never falsify authorship, creation/editing timestamps, or revision history; do not help conceal AI use or evade detection.
- Confidence is a rule-based reference level, not the probability that AI wrote the document.
- Style signals can produce false positives. Common phrases, transitions, or consistent formatting do not prove AI authorship.
- Academic work must follow the applicable course and institutional AI-use policy.

## 2. 检查范围 / Audit coverage

### 文件属性 / Metadata
- 检查作者、上次保存者、创建/修改时间、修订次数、编辑时间、字数和生成器备注是否存在明显矛盾。
- 对可疑元数据只报告并提示核实来源；不得为了让文件看起来像人工制作而改写。

Check creator, last modifier, timestamps, revision count, editing time, word count, and generator-related notes for inconsistencies. Report suspicious metadata for verification; never rewrite it to make a file appear human-made.

### 格式与结构 / Formatting and structure
- 检查可识别的空段落、标题层级、字体线索、隐藏内容、修订、批注、表格/工作表/幻灯片信号。
- Excel 公式与硬编码值需要结合表格用途判断；普通数据表没有公式不一定是问题。
- 不是所有排版细节都能由脚本自动判断；未覆盖项目应明确标记为人工检查建议。

Check detectable empty paragraphs, heading levels, font signals, hidden content, revisions, comments, and spreadsheet/slide structure. Interpret formulas and hard-coded values in context; ordinary data tables do not necessarily need formulas. Clearly label checks that require human review.

### 文本 / Text
- 检查零宽字符、聊天残留、中文常见套话，以及英文常见 AI 风格短语。
- 中文文档使用中文规则；英文文档使用英文加权规则；混合文档两套规则都运行。
- 结合上下文解释命中内容，不把单个词语或短语当作 AI 生成证据。

Check zero-width characters, chat residue, common Chinese clichés, and weighted English style phrases. Apply Chinese rules to Chinese text, English rules to English text, and both to mixed text. Interpret matches in context; never treat an isolated word or phrase as proof of AI authorship.

## 3. 支持格式 / Supported formats

脚本支持：.docx、.xlsx、.pptx、.txt、.md。核心审计使用 Python 标准库，不要求额外 Python 依赖。其他格式不要声称已经审计；请说明当前不支持。

The script supports .docx, .xlsx, .pptx, .txt, and .md. The core auditor uses the Python standard library and requires no additional Python packages. Do not claim to have audited other formats; state that they are not currently supported.

## 4. Agent 标准流程 / Agent workflow

1. 确认用户有权上传/检查该文件；提醒用户不要上传不适合交给当前平台处理的敏感资料。
2. 确认文件格式在支持范围内，并确认审计场景：academic、report 或 casual。用户未指定时默认 report。
3. 实际运行审计脚本或可用的受信工具，例如：
   `python3 scripts/check_doc.py --json --mode report --output-language en <file>`
   场景可替换为 academic 或 casual。不要只读本 Skill 后就声称完成审计。
4. 检查工具是否返回错误；如解析失败、文件不支持或工具不可用，明确说明，不能编造结果。
5. 根据报告中的等级、规则、证据和位置解释每条重要发现。使用用户交流语言撰写说明；保留原始证据文本，必要时附翻译。
6. 区分硬痕迹、结构/质量问题和低置信度风格提示。不要把提示总数或 confidence 转换成 AI 概率或作者结论。
7. 给出可核实、适度的建议。元数据只核实来源；不为改变审计结果而伪造或清除。
8. 本 Skill 不具备文档修订功能。不得修改、覆盖或另存用户文件，也不得主动提出“我可以替你另存修订副本”。如用户需要修改，提供修改建议清单或人工操作步骤。只有在另一个真实可用且经过验证的编辑工具存在、并且用户明确授权时，才可另行编辑；必须保留原文件、另存副本并核实输出文件确实生成。
9. 如果另一个编辑工具确实完成了修改，可以对输出副本重新审计；清楚说明编辑由哪个工具完成，不要把编辑能力归功于本 Skill。

1. Confirm that the user is authorized to submit and review the file. Remind them not to upload sensitive material to a service unless they are comfortable with its data-handling policy.
2. Confirm that the file format is supported. Select an audit mode: academic, report, or casual. Use report by default if the user has not specified one.
3. Actually run the audit script or an available trusted tool, for example:
   `python3 scripts/check_doc.py --json --mode report <file>`
   Replace report with academic or casual when appropriate. Reading this skill alone is not an audit.
4. Check for tool errors. If parsing fails, the format is unsupported, or the tool is unavailable, say so clearly; never invent findings.
5. Explain important findings using their severity, rule, evidence, and location. Write the explanation in the user's conversation language. Preserve original evidence excerpts and translate them when useful.
6. Distinguish hard traces, structural/quality issues, and low-confidence style signals. Never convert finding counts or confidence levels into an AI probability or authorship verdict.
7. Give proportionate, verifiable recommendations. Verify metadata provenance; do not falsify or erase it to change the result.
8. This skill has no document-revision feature. Do not modify, overwrite, or save a copy of the user's file, and do not proactively offer to “create a revised copy.” If the user wants changes, provide a correction checklist or manual steps. Editing may be performed only by a separate, actually available and verified editing tool after explicit user authorization; preserve the source, save a separate copy, and verify that the output was really created.
9. If a separate editing tool actually completes the changes, the output copy may be audited again. State clearly which tool performed the editing; never attribute editing capability to this audit skill.

## 5. 报告解释 / Reporting

**不要暗示未实现的编辑能力：** 报告结尾不得主动询问用户是否要“另存修订副本”“自动统一格式”或“直接替用户修改”。可以提出提供修改建议清单或人工操作步骤。只有当独立编辑工具真实可用、经过验证且用户明确授权时，才可说明该工具能另行编辑；不得将其描述为本 Skill 自带功能。

**Do not imply editing capabilities that are not implemented:** Do not end an audit report by proactively offering to “save a revised copy,” “automatically reformat the document,” or “make the changes for the user.” You may offer a correction checklist or manual instructions. Mention separate editing only when a real, verified editing tool is available and the user has explicitly authorized it; never present it as a feature of this skill.

报告至少应包含：
- 文件名、格式、审计模式；
- 自动检测到的文档语言（zh/en/mixed/unknown）；
- 硬痕迹数与风格提示数（如果工具提供）；
- 每条重要发现的等级、规则、位置、证据和建议；
- 工具错误、未覆盖范围及人工核验事项。

A useful report should include:
- File name, format, and audit mode;
- Detected document language (zh/en/mixed/unknown);
- Counts of hard traces and style signals, when available;
- Severity, rule, location, evidence, and recommendation for each important finding;
- Tool errors, uncovered areas, and items requiring human verification.

**报告语言选项：** CLI 可使用 `--output-language zh|en`；Python API 可使用 `audit_file(..., output_language="en")`；HTTP API 可传 `output_language=en`；MCP 工具可传 `output_language: "en"`。结果保留原有字段以兼容旧调用，并新增 `localized` 对象，其中包含本地化的 summary、error 和 findings。英文说明保留原始证据及 `original_message`，避免丢失可追溯信息。

When an agent consumes the report, use `localized.findings` and `localized.error` for the requested language. The original fields remain available for backward compatibility; do not mistake them for the localized presentation.

## 6. 触发条件 / When to use

- 用户要求检查 Word、Excel、PowerPoint、TXT 或 Markdown 文档；
- 用户准备交付文档，希望检查格式、元数据、异常字符或写作风格；
- 用户提供审计报告，希望理解发现或制定合规修复计划。

Use this skill when a user asks to audit a supported document, prepare a document for delivery, inspect formatting/metadata/hidden characters/writing-style signals, or understand an existing audit report.

不要把本 Skill 用于纯聊天文本润色、伪装 AI 代写作业、伪造编辑历史或保证通过 AI 检测。遇到这些请求，说明边界并提供合规替代帮助。

Do not use this skill for ordinary chat-text polishing, disguising AI-written assignments, falsifying edit history, or guaranteeing an AI-detector result. Explain the boundary and offer compliant alternatives.

## 7. 命令参考 / Command reference

```bash
python3 scripts/check_doc.py <file>
python3 scripts/check_doc.py --json --mode academic <file>
python3 scripts/check_doc.py --json --mode report <file>
python3 scripts/check_doc.py --json --mode casual <file>
python3 scripts/check_doc.py --ignore cliche,uniform <file>
```

- academic：学术文稿；report：普通报告（默认）；casual：日常文稿。
- --json：输出结构化 JSON；--ignore：忽略指定规则。
- 脚本只读原文件。不要在没有实际运行命令的情况下宣称检查完成。

- academic: academic writing; report: general reports (default); casual: informal writing.
- --json: emit structured JSON; --ignore: skip selected rules.
- The script reads the source file without modifying it. Never claim an audit was completed unless the command or trusted tool actually ran.
