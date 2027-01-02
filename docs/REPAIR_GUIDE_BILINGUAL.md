# 文档修复指南 / Document Repair Guide

## 中文

Doc Natural Check v1.3 提供“先审计、再确认、后修复、最后复检”的工作流程。审计不会修改原文件；修复工具只会创建独立副本。

### 可以自动修复的项目

当前确定性修复引擎支持：

- 删除文本中的 U+200B 零宽空格和嵌入式 U+FEFF 字符。
- 用户明确选择统一空格时，将全角空格转换为半角空格；Word 段首全角空格会尽可能转换为段落首行缩进。
- TXT/MD 文件可清理每行末尾多余的空格和制表符。

不会自动修改 U+200C/U+200D，因为它们可能用于某些文字系统或 emoji；不会自动改写正常破折号、套话、作者、创建时间、编辑时间、引用、公式或修订历史。

### 命令行用法

先审计：

```bash
python3 scripts/check_doc.py --json document.docx
```

确认修复方案后，再创建副本：

```bash
python3 scripts/repair_doc.py document.docx --json --remove-zero-width
python3 scripts/repair_doc.py document.docx --normalize-spaces
python3 scripts/repair_doc.py notes.txt --remove-zero-width --trim-trailing-whitespace
```

也可以指定输出路径：

```bash
python3 scripts/repair_doc.py document.docx --remove-zero-width --output output/document_repaired.docx
```

如果输出文件已经存在，工具会拒绝覆盖。原文件始终保留。

### AI 辅助编辑

对于错别字、语句不通顺、段落组织、标题层级和格式规范等需要上下文判断的问题：

1. Agent 先列出具体问题、位置和修改建议。
2. 用户选择要修改的项目并明确确认。
3. Agent 使用当前环境中真实可用的文档编辑能力创建独立副本。
4. 保留原意、事实、数字、引用、公式、表格关系和必要格式。
5. 对副本重新审计，并提供修改摘要和文件。

如果当前 Agent 没有可靠的文档编辑能力，应提供修改清单或人工操作步骤，不得声称已经生成文件。

### 永远不自动修改

- 作者、创建/修改时间、修订历史、来源等元数据；
- 为降低 AI 风格提示而替换正常词语或改写文章；
- 未经核实的事实、数字、引用、公式和数据；
- 用户未确认的结构性或语义性修改。

---

## English

Doc Natural Check v1.3 follows an **audit → approval → repair → re-audit** workflow. Auditing never changes the source file. The repair engine creates a separate copy.

### Deterministic repairs currently supported

- Remove U+200B zero-width spaces and embedded U+FEFF characters from text.
- When explicitly selected, normalize ideographic full-width spaces to regular spaces. Leading ideographic spaces in Word paragraphs are converted to first-line indentation where possible.
- For TXT/MD only, trim trailing spaces and tabs at line ends.

U+200C and U+200D are not removed automatically because they can be meaningful in some writing systems and emoji. The tool does not automatically rewrite normal em dashes, style phrases, authorship, timestamps, citations, formulas, or revision history.

### CLI examples

Audit first:

```bash
python3 scripts/check_doc.py --json document.docx
```

After approving a repair plan, create a separate copy:

```bash
python3 scripts/repair_doc.py document.docx --json --remove-zero-width
python3 scripts/repair_doc.py document.docx --normalize-spaces
python3 scripts/repair_doc.py notes.txt --remove-zero-width --trim-trailing-whitespace
```

Choose an explicit output path if needed:

```bash
python3 scripts/repair_doc.py document.docx --remove-zero-width --output output/document_repaired.docx
```

The tool refuses to overwrite an existing output. The source file is preserved.

### AI-assisted editing

For spelling, awkward wording, paragraph organization, heading hierarchy, or formatting rules that require context:

1. The agent lists each issue, location, and proposed change.
2. The user selects the changes and explicitly approves them.
3. The agent uses a real document-editing capability available in its environment to create a separate copy.
4. Preserve meaning, facts, numbers, citations, formulas, table relationships, and necessary formatting.
5. Re-audit the copy and provide a change summary and the resulting file.

If the agent lacks reliable document-editing capability, it must provide a correction checklist or manual steps instead of claiming that a file was generated.

### Never auto-edit

- Authorship, creation/modification timestamps, revision history, or provenance metadata;
- Natural wording merely to reduce AI-style signals;
- Unverified facts, numbers, citations, formulas, or data;
- Structural or semantic changes that the user has not approved.
