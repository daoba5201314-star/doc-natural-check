# doc-natural-check 新手快速上手

这份指南面向第一次使用 doc-natural-check 的用户。你不需要先理解项目代码；按自己使用的方式选择一条路径即可。

## 先了解它能做什么

doc-natural-check 先对文档做**只读审计**，再根据你的确认修复部分明确问题，最后重新审计。修复始终生成独立副本，不覆盖原文件。

- 支持：`.docx`、`.xlsx`、`.pptx`、`.txt`、`.md`。
- 审计阶段不会修改原始文件；修复阶段只生成独立副本。
- 不会证明文档一定由 AI 或人类创作。
- 风格提示可能有误报，不能只为了降低提示数量而机械改写。
- 不会帮你伪造作者、创建时间或修订记录，也不保证通过任何 AI 检测。

## 方式一：让支持 Skill 的 AI Agent 帮你安装

把下面这段话发给你的 AI Agent：

```text
请检查你当前平台支持的 Skill 安装方式和权限。如果支持从 GitHub 安装 Skill，请安装
https://github.com/daoba5201314-star/doc-natural-check
并阅读其中的 SKILL.md。安装完成后告诉我如何上传文档并运行审计。
如果当前平台不支持 Skill 安装、文件访问或命令执行，请明确说明限制，不要假装已经安装。
```

安装能力因平台而异。能读提示词不等于能执行本地 Python 脚本；如果 Agent 无法访问文件或运行工具，它不能仅凭这段话完成真实审计。

安装后，上传要检查的文档，并说明场景，例如：

- “请按学术文稿模式审计这个文件。”
- “请按普通报告模式检查这个 Word 文档。”
- “请先审计并列出修复计划；我确认后再修改，保留原文件并另存副本。”

Agent 应先运行审计工具，再解释报告。若它没有实际运行脚本或工具，应明确告诉你，而不是编造审计结果。

## 方式二：在自己的电脑上运行

适合愿意使用终端/命令提示符的用户。

### 1. 准备项目

先安装 Python 3。然后打开终端，执行：

```bash
git clone https://github.com/daoba5201314-star/doc-natural-check.git
cd doc-natural-check
```

核心审计脚本使用 Python 标准库，不需要为核心功能安装第三方 Python 包。

### 2. 检查一个文件

把文件路径替换成你自己的文件路径：

```bash
python scripts/check_doc.py 作业.docx
```

Windows 上如果 `python` 命令不可用，可以试试：

```powershell
py scripts/check_doc.py 作业.docx
```

### 3. 选择审计场景

```bash
python scripts/check_doc.py --json --mode academic --output-language zh 论文.docx
python scripts/check_doc.py --json --mode report 报告.docx
python scripts/check_doc.py --json --mode casual 随笔.docx
```

- `academic`：学术文稿，对常见套语的容忍度较高。
- `report`：普通报告，默认模式。
- `casual`：日常文稿。

报告展示语言可以独立选择。默认中文；如果你需要英文报告，使用 `--output-language en`：

```bash
python scripts/check_doc.py --json --mode academic --output-language en 论文.docx
```

文档语言和报告语言相互独立：例如用英文要求检查中文论文时，程序仍按中文规则检查，但报告可以输出英文。JSON 会保留原有字段，并新增 `localized` 对象；需要英文结果时读取 `localized.findings`、`localized.summary` 和 `localized.error`。

如果某类低置信度风格提示不适合当前文档，可以按需忽略：

```bash
python scripts/check_doc.py --ignore cliche,uniform 报告.docx
```

## 怎么看审计结果

先看每条发现的**等级、规则、证据、位置和建议**，不要只盯着总分。

- **high**：优先核实。通常是明确的字符或残留标记等硬线索。
- **medium**：需要结合文件来源和上下文确认。
- **low**：风格或排版参考提示，可能是正常写作习惯，不等于异常。

看到问题后：

1. 先打开原文件，核对报告指出的位置。
2. 对零宽字符、聊天残留等确实不需要的内容，可以清理正文中的对应内容。
3. 对作者、创建时间、编辑时间等元数据，只核实真实来源；不要为了让文件看起来像人工制作而改写。
4. 对套话、段落长度等风格提示，只有在确实影响表达时才修改。
5. 修改后重新运行审计，确认实际问题是否解决。

## 审计后修复文档

先审计，再决定是否修复。Agent 必须先列出修改项目、位置和可能影响，等你确认后才能动手。

当前脚本支持以下明确修复：

\`\`\`bash
python scripts/repair_doc.py 作业.docx --json --remove-zero-width
python scripts/repair_doc.py 作业.docx --normalize-spaces
python scripts/repair_doc.py 笔记.txt --remove-zero-width --trim-trailing-whitespace
\`\`\`

- \`--remove-zero-width\`：删除 U+200B 和嵌入式 U+FEFF。
- \`--normalize-spaces\`：按确认统一全角空格；Word 段首全角空格会尽可能转换为首行缩进。
- \`--trim-trailing-whitespace\`：清理 TXT/MD 每行末尾的空格和制表符。
- 默认生成 \`文件名_repaired.扩展名\`；也可用 \`--output\` 指定路径。
- 如果输出文件已存在，程序拒绝覆盖。原文件保持不变。

语句润色、段落重组、标题规范等需要 AI 判断的修改，Agent 必须具备真实文件编辑能力，并在你确认具体修改计划后才能执行。修改后要重新审计，并交付修改摘要和独立副本。

作者、创建时间、修订历史、引用、公式和真实来源信息不会被自动改写；不会为了降低 AI 风格提示而机械改写文章。

详细说明见 [中英文修复指南](REPAIR_GUIDE_BILINGUAL.md)。

## 真实性信息异常怎么办

如果审计发现作者、创建时间、修改时间、修订历史、模板来源或引用异常，Skill 不会直接认定文档有问题，更不会擅自修改这些信息。它会解释检测证据和可能原因，并带你核实。

你可以先准备原始文件、可信版本记录、云盘历史或原始文献。确认某个字段确实填写错误且有依据后，再按提示更正；无法核实时，保留现状，并在需要时说明真实情况。

**注意：** 不会为了减少检测提示而伪造作者、时间、修订历史或来源。空作者、时间差异或缺少修订记录本身不代表造假。

## 文件隐私提醒

本地运行时，文件由你自己的电脑处理。使用任何第三方 AI 平台或在线服务前，请先确认其文件处理和隐私规则。不要上传不适合交给第三方处理的个人信息、成绩、证件或未公开资料。

仓库中的网页上传入口属于受控测试设计，需要服务端地址和访问令牌；它不是当前面向公众开放的免登录服务。不要向陌生人索要或分享测试令牌。

## 遇到问题怎么办

向 AI Agent 或项目维护者提供：

- 操作系统（Windows/macOS/Linux）；
- 你执行的命令（注意删除个人路径和敏感信息）；
- 完整错误提示；
- 文件格式和大致大小。

不要发送原始敏感文档、访问令牌、密码或验证码。

项目主页与问题反馈：https://github.com/daoba5201314-star/doc-natural-check
