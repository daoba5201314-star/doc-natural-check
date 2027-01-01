# doc-natural-check 新手快速上手

这份指南面向第一次使用 doc-natural-check 的用户。你不需要先理解项目代码；按自己使用的方式选择一条路径即可。

## 先了解它能做什么

doc-natural-check 会对文档做**只读审计**：检查文件属性、部分排版结构、文本硬痕迹和写作风格提示，并给出可核实的线索。

- 支持：`.docx`、`.xlsx`、`.pptx`、`.txt`、`.md`。
- 不会修改你的原始文件。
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
- “请解释每条发现的证据、位置和建议，不要直接修改原文件。”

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
