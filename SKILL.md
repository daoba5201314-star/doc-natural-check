---
name: doc-natural-check
description: >
  中文：审计 Word、Excel、PowerPoint、TXT 和 Markdown 文档，并在用户确认后修复明确的问题；检查文件属性、
  结构格式、异常字符、聊天残留及写作风格提示。支持中文、英文和混合文档。
  English: Audit Word, Excel, PowerPoint, TXT, and Markdown files, then repair selected issues after user approval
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

- **本 Skill 支持“审计 + 经用户确认后修复”，但审计阶段始终只读。** 任何修复都必须写入独立副本，绝不覆盖或删除用户上传的原始文件。
- 对确定性、低风险问题，可使用 `scripts/repair_doc.py`：删除 U+200B/嵌入式 U+FEFF、按用户选择统一全角空格（Word 段首全角空格会转换为段落首行缩进）、以及清理 TXT/MD 行尾空格。所有修复选项必须由用户明确选择；不允许默认自动修改。
- 对语句表达、段落组织、标题层级等需要判断的问题，可在 Agent 确实具备文档编辑能力时，先展示修改计划并获得用户确认，再进行 AI 辅助编辑。必须保留原意、事实、数字、引用、公式、表格关系和必要格式；不能确认无损时应询问用户或只给建议。
- 元数据、作者、时间、修订历史、来源信息，以及低置信度 AI 风格提示不得自动修改或清除。不得为了降低 AI 检测提示而改写内容。
- 若当前 Agent 没有可用的文件编辑/生成能力，明确说明限制并提供修改清单，不得声称已生成修订副本。
- 不伪造作者、创建时间、编辑时间或修订记录，不提供隐藏 AI 使用或绕过检测的方法。
- confidence 是规则参考等级，不是 AI 生成概率。
- 风格提示可能误报。常见词语、连接词或整齐排版本身不能证明 AI 生成。
- 作业必须遵守课程和学校关于 AI 使用的规定。

- **This skill supports “audit + repair after user approval”; the audit phase itself is always read-only.** Every repair must be written to a separate copy. Never overwrite or delete the user's uploaded original.
- For deterministic, low-risk issues, use `scripts/repair_doc.py`: remove U+200B/embedded U+FEFF, normalize full-width spaces when selected (leading full-width spaces in Word paragraphs are converted to first-line indentation), and trim trailing whitespace in TXT/MD. The user must explicitly select every repair option; never modify by default.
- For judgment-based issues such as wording, paragraph organization, or heading hierarchy, AI-assisted editing may be used only when the Agent actually has document-editing capability. Show a repair plan and obtain user approval first. Preserve meaning, facts, numbers, citations, formulas, table relationships, and necessary formatting; ask or provide recommendations when lossless editing cannot be assured.
- Never automatically alter or erase metadata, authorship, timestamps, revision history, provenance, or low-confidence AI-style signals. Do not rewrite content to lower AI-detector signals.
- If the current Agent lacks working file-editing/output capability, explain the limitation and provide a correction checklist; never claim that a revised copy was created.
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

## 真实性信息核查与用户引导 / Authenticity review and guided resolution

### 中文：必须遵守

本 Skill 的目标是提高文档质量、可读性、规范性，以及真实性信息的准确性；不是伪造人工创作痕迹、掩盖真实来源或规避 AI 检测。

发现作者、创建时间、最后修改时间、修订历史、模板来源、生成器信息或引用来源异常时，**不能只列出问题就结束**。必须主动解释证据和可能原因，区分已确认事实、合理推测与无法验证的信息，并提供可执行的核实和处理方案。

处理流程：
1. 展示异常字段、检测证据及其局限，不把技术线索直接判定为造假或 AI 创作。
2. 说明可能原因，例如模板复制、文件下载、云盘同步、格式转换、程序另存或多人协作。
3. 给出真实的核实路径：查找原始文件、可信版本记录、云盘历史、项目记录、实际作者确认或原始文献。
4. 如果用户确认字段确实填写错误，并有可靠依据，可以指导用户更正真实信息；修改前说明影响并取得确认。
5. 如果无法核实，建议保留现状，并在需要时帮助撰写真实、准确的情况说明。
6. 用户操作后重新检查，并报告核实结果；一次指导用户完成一个关键步骤。

允许：更正有证据支持的错误作者字段；核实后补充真实来源和引用；查找原始版本；规范注明真实模板、素材和协作者；撰写真实情况说明。

禁止：为了降低检测提示而改作者身份、伪造或回填时间、伪造修订历史或人工操作记录、删除真实来源、编造引用或创作经历。不得把空作者、时间差异或缺少修订记录单独视为不当行为。

每项真实性问题的报告必须包含：检测到什么、为什么值得关注、可能原因、如何核实、可采取的真实修正措施、哪些信息不得擅自修改。

### English: mandatory policy

The goal is to improve document quality and the accuracy of provenance information—not to fabricate human authorship, conceal origins, or evade AI detection.

When authorship, timestamps, revision history, template or generator provenance, or citations appear unusual, do not stop at listing the finding. Explain the evidence and its limitations, distinguish verified facts from hypotheses and unknowns, and guide the user through practical verification and legitimate resolution.

Workflow:
1. Show the exact field, evidence, and limitations. Do not treat a technical signal as proof of misconduct or AI authorship.
2. Explain plausible causes such as copying a template, downloading, cloud synchronization, format conversion, programmatic saving, or collaboration.
3. Suggest verification using original files, trusted version history, cloud history, project records, author confirmation, or original sources.
4. If the user confirms a field is genuinely inaccurate and reliable evidence supports the correction, explain the impact and obtain approval before guiding the correction.
5. If it cannot be verified, recommend preserving the current record and, where useful, preparing a truthful explanation.
6. Re-check after the user acts and report the result. Guide one key step at a time.

Allowed: correcting demonstrably inaccurate authorship fields; verifying and completing genuine citations; locating original versions; accurately crediting templates, assets, and collaborators; drafting truthful explanations.

Prohibited: changing authorship to reduce detection signals; fabricating or backdating timestamps; fabricating revision or human-editing history; concealing provenance; inventing citations or creative-process claims. An empty author field, timestamp difference, or missing revision history alone is not evidence of misconduct.

Every authenticity finding must state what was detected, why it matters, plausible causes, how to verify it, legitimate corrective actions, and what must not be changed without evidence.

## 4. Agent 标准流程 / Agent workflow

1. 确认用户有权上传/检查该文件；提醒用户不要上传不适合交给当前平台处理的敏感资料。
2. 确认文件格式在支持范围内，并确认审计场景：academic、report 或 casual。用户未指定时默认 report。
3. 实际运行审计脚本或可用的受信工具，例如：
   `python3 scripts/check_doc.py --json --mode report --output-language zh <file>`
   场景可替换为 academic 或 casual。不要只读本 Skill 后就声称完成审计。
4. 检查工具是否返回错误；如解析失败、文件不支持或工具不可用，明确说明，不能编造结果。
5. 根据报告中的等级、规则、证据和位置解释每条重要发现。使用用户交流语言撰写说明；保留原始证据文本，必要时附翻译。
6. 区分硬痕迹、结构/质量问题和低置信度风格提示。不要把提示总数或 confidence 转换成 AI 概率或作者结论。
7. 给出可核实、适度的建议。元数据只核实来源；不为改变审计结果而伪造或清除。
8. 审计完成后，若用户希望修复，先把发现分成“可确定性修复”“需 AI 判断的编辑”“必须人工核实/不可自动修改”三类，展示逐项计划并询问用户确认。未获确认不得修改。
9. 对用户确认的确定性修复，运行 `python3 scripts/repair_doc.py <file> --json --remove-zero-width` 等明确选项；可组合 `--normalize-spaces` 和仅适用于 TXT/MD 的 `--trim-trailing-whitespace`。可指定 `--output`。脚本必须生成独立副本，遇到同名输出文件会拒绝覆盖。
10. 对需要 AI 判断的内容/结构编辑，只有在当前 Agent 真实具备文件编辑能力时才执行；严格保留事实、数据、引用、公式和表格关系。不得修改元数据来伪造创作过程。
11. 对输出副本重新运行审计，检查文件可打开、原文件 SHA-256 未变，并提供修改摘要、复检结果和独立副本。若不能验证文件真实生成或无法保证内容完整，停止并说明。

1. Confirm that the user is authorized to submit and review the file. Remind them not to upload sensitive material to a service unless they are comfortable with its data-handling policy.
2. Confirm that the file format is supported. Select an audit mode: academic, report, or casual. Use report by default if the user has not specified one.
3. Actually run the audit script or an available trusted tool, for example:
   `python3 scripts/check_doc.py --json --mode report --output-language en <file>`
   Replace report with academic or casual when appropriate. Reading this skill alone is not an audit.
4. Check for tool errors. If parsing fails, the format is unsupported, or the tool is unavailable, say so clearly; never invent findings.
5. Explain important findings using their severity, rule, evidence, and location. Write the explanation in the user's conversation language. Preserve original evidence excerpts and translate them when useful.
6. Distinguish hard traces, structural/quality issues, and low-confidence style signals. Never convert finding counts or confidence levels into an AI probability or authorship verdict.
7. Give proportionate, verifiable recommendations. Verify metadata provenance; do not falsify or erase it to change the result.
8. After the audit, if the user wants repairs, classify findings as “deterministic repairs,” “AI-judgment edits,” and “manual review / never auto-edit.” Show an itemized plan and ask for confirmation. Do not edit before approval.
9. For approved deterministic repairs, run `python3 scripts/repair_doc.py <file> --json --remove-zero-width` with explicit options; `--normalize-spaces` may be added, and `--trim-trailing-whitespace` is for TXT/MD only. An explicit `--output` path may be supplied. The script creates a separate copy and refuses to overwrite an existing output.
10. For AI-judgment content or structure edits, proceed only if the current Agent has real file-editing capability. Preserve facts, data, citations, formulas, and table relationships. Never alter metadata to falsify the creation process.
11. Re-audit the output copy, verify it opens, verify the original SHA-256 is unchanged, and provide a change summary, re-audit results, and the separate output file. Stop and explain if output creation or document integrity cannot be verified.

## 5. 报告解释 / Reporting

**修复能力边界：** 本 Skill 的确定性修复仅限 repair_doc.py 明确支持的项目。不要把套话、作者、时间、引用、公式错误或 AI 风格提示自动改掉。任何 AI 辅助内容编辑都必须先展示修改计划并取得用户确认，保留原始文件并输出独立副本。

**Repair boundary:** Deterministic repairs are limited to the options explicitly supported by repair_doc.py. Never automatically rewrite style phrases, authorship, timestamps, citations, or formula errors. Any AI-assisted content editing requires a proposed plan and user approval, preserves the source, and outputs a separate copy.

报告至少应包含：
- 文件名、格式、审计模式；
- 自动检测到的文档语言（zh/en/mixed/unknown）；
- 硬痕迹数与风格提示数（如果工具提供）；
- 每条重要发现的等级、规则、位置、证据和建议；
- 工具错误、未覆盖范围及人工核验事项。

审计报告结束时，可以主动询问用户是否希望查看修复方案；只提出“先列出方案供确认”，不得未经确认就运行修复。

At the end of an audit report, you may ask whether the user wants a proposed repair plan. Offer to show the plan for approval first; never run repairs before approval.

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
python3 scripts/repair_doc.py <file> --remove-zero-width --output-language zh
```

- academic：学术文稿；report：普通报告（默认）；casual：日常文稿。
- --json：输出结构化 JSON；--ignore：忽略指定规则。
- 脚本只读原文件。不要在没有实际运行命令的情况下宣称检查完成。

- academic: academic writing; report: general reports (default); casual: informal writing.
- --json: emit structured JSON; --ignore: skip selected rules.
- The script reads the source file without modifying it. Never claim an audit was completed unless the command or trusted tool actually ran.
