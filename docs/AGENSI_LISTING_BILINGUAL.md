# Agensi listing copy — 中文 / English

用于 Agensi Skill 页面更新。中文与英文内容并列，方便不同语言用户阅读。

---

# 中文

## 名称
Doc Natural Check — AI 痕迹与文档质量审计

## 一句话介绍
交付 Word、Excel、PowerPoint、TXT 或 Markdown 文档前，进行只读质量审计，检查文件属性、结构格式、异常字符、聊天残留和中英文写作风格提示。

## 详细介绍
Doc Natural Check 是一个面向文档交付前检查的只读审计 Skill，帮助学生、办公人员和研究人员发现值得核实的文档问题，并提供位置、证据和建议。

**支持格式：** DOCX、XLSX、PPTX、TXT、MD。

**中英文支持：**
- 自动判断文档语言：中文、英文或中英混合。
- 中文文档使用中文文本规则；英文文档使用英文文本规则；混合文档同时检查两种语言。
- 报告语言与文档语言相互独立。用户用英文要求检查中文论文时，按中文规则检查，但可以用英文解释结果。
- 支持中文和英文报告输出。

**检查内容：**
- 文件属性：作者、创建/修改时间、修订次数、编辑时间和生成器备注。
- 结构格式：隐藏文字、未接受修订、批注、标题层级、隐藏工作表/幻灯片及部分结构信号。
- 文本痕迹：零宽字符、聊天/工具残留、中文常见套话和英文加权风格短语。
- 审计结果：等级、规则、位置、证据和建议，方便人工复核。

## 适用对象
- 学生：提交论文、课程报告或作业前检查文档。
- 办公室职员：发送报告、表格或演示文稿前检查元数据和格式。
- 研究人员：检查文档属性、修订和结构线索。
- 中英文用户：用中文或英文提出请求，并按需要选择报告语言。

## 使用示例

**中文论文**
> 请用学术模式检查这篇论文。请指出每条发现的证据、位置和建议，不要修改原文件。请用中文报告。

**英文用户检查中文论文**
> Please audit this Chinese thesis in academic mode. Apply Chinese document rules, but explain the findings in English. Preserve the original Chinese evidence and do not modify the source file.

**英文报告**
> Please audit this Word report in report mode. Explain each finding with its severity, location, evidence, and recommendation. Do not modify the original file.

**中英混合文档**
> Please audit this mixed Chinese-English document. Apply both language rule sets and summarize the results in English.

## 重要说明
- 这是文档质量与异常痕迹审计工具，不是可靠的 AI 作者鉴定器。
- 风格提示可能误报；单个词语、短语或排版特征不能证明 AI 生成。
- 分数和 confidence 是规则参考，不是 AI 生成概率。
- 不保证通过学校、雇主或平台的 AI 检测。
- 默认只读，不修改原始文档。
- 使用第三方 Agent 或在线平台前，请查看其文件隐私和数据处理政策。
- Agent 必须实际运行审计工具才能声称检查完成；仅读取 Skill 说明不等于完成审计。

## 权限与运行要求
平台需要允许 Agent 访问用户明确提供的文件、执行 Python 命令或等效审计工具，并读取审计输出。若平台不支持文件访问或命令执行，Agent 必须明确说明限制，不能编造结果。若平台要求写入权限，应确认仅用于单独报告或临时输出，不得覆盖原始文件。

---

# English

## Name
Doc Natural Check — AI Trace & Document Quality Audit

## Short description
Run a read-only quality audit before delivering Word, Excel, PowerPoint, TXT, or Markdown files. Review metadata, document structure, hidden characters, chat residue, and Chinese/English writing-style signals.

## Full description
Doc Natural Check is a read-only pre-delivery document audit skill for students, office professionals, and researchers. It helps identify document issues that deserve verification and reports relevant locations, evidence, and recommendations.

**Supported formats:** DOCX, XLSX, PPTX, TXT, and MD.

**Chinese and English support:**
- Automatically detects Chinese, English, and mixed-language document content.
- Applies Chinese text rules to Chinese documents, English rules to English documents, and both rule sets to mixed-language documents.
- Keeps document language separate from report language. An English-speaking user can audit a Chinese thesis with Chinese document rules and receive explanations in English.
- Supports Chinese and English report presentation.

**What it checks:**
- Metadata: creator, creation/modification timestamps, revision count, editing time, and generator-related notes.
- Structure and formatting signals: hidden text, unaccepted tracked changes, comments, heading hierarchy, hidden worksheets/slides, and selected structural signals.
- Text signals: zero-width characters, chat/tool residue, common Chinese formulaic phrases, and weighted English style phrases.
- Findings include severity, rule, location, evidence, and recommendations for human verification.

## Who is it for?
- Students preparing theses, assignments, and course reports.
- Office professionals reviewing reports, spreadsheets, and presentations before delivery.
- Researchers checking document metadata, revisions, and structural signals.
- Chinese- and English-speaking users who want to request an audit in their preferred language.

## Example prompts

**Audit an English report**
> Please audit this Word report in report mode. Explain each finding with its severity, location, evidence, and recommendation. Do not modify the original file.

**Audit a Chinese thesis in English**
> Please audit my Chinese thesis in academic mode. Use Chinese-language document rules, but provide the report in English. Keep the original Chinese evidence excerpts and explain them in English.

**Audit a mixed-language document**
> Please audit this document as a mixed Chinese-English file. Apply both language rule sets and summarize the results in English.

**Check an Excel workbook**
> Please audit this Excel workbook. Review hidden sheets, formula errors, structure signals, and metadata. Do not change the workbook.

## Important limitations
- This is a document-quality and trace audit, not a reliable AI-authorship detector.
- Style signals can produce false positives. A word, phrase, or formatting pattern alone does not prove AI authorship.
- Scores and confidence levels are rule-based references, not AI-generation probabilities.
- It does not guarantee that a document will pass any school's, employer's, or platform's AI detector.
- The audit is read-only by default and must not overwrite the original document.
- Before using a third-party agent or online platform, review its file privacy and data-handling policy.
- An agent must actually run the audit tool before claiming that an audit is complete. Reading the skill instructions alone is not an audit.

## Permissions and runtime requirements
The platform must provide access to the file explicitly supplied by the user, permission to run the Python command or an equivalent audit tool, and access to the audit output. If file access or command execution is unavailable, the agent must disclose that limitation and must not invent results. If write permission is required, confirm that it is used only for a separate report or temporary output and never to overwrite the original file.
