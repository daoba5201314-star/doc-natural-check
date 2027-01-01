# doc-natural-check

**零依赖 + 只读审计 + 文件属性/排版/文本三层体检。** 交付 Word/Excel/PPT 前，排查脚本生成痕迹与 AI 味，中英文双语支持（自动检测文档语言）。

*Zero-dependency, read-only audit of Office documents: metadata, formatting, and text layers. Supports both Chinese and English documents — language is auto-detected by character ratio; Chinese text is checked against the Chinese cliché list, English text against a weighted English AI-cliché list (`rules/en_cliches.json`: delve, tapestry, furthermore, it's important to note, …), and mixed documents against both. Audit only: no metadata whitewashing, no promise to pass AI detection.*

底线：只做审计，不洗元数据伪装手写，不承诺过检测。禁 AI 代写的作业不拿它伪装。

## 一句话部署 / One-sentence install

如果你的 AI agent 支持从 GitHub 安装 Skill，并且有权限访问本地文件或执行命令，通常不需要手动逐条配置。把下面这句话发给它，要求它先检查当前平台的 Skill 安装方式，再按平台规则安装：

```
把 https://github.com/daoba5201314-star/doc-natural-check 这个 skill 部署到本地，以后生成或交付 Word/Excel/PPT 文档前，自动用它检查一遍。
```

*For agents that support GitHub-based Skill installation and can access local files or run commands, this prompt can guide the setup. Ask the agent to check its own platform's installation rules first; support and automation vary by platform:*

```
Install the skill at https://github.com/daoba5201314-star/doc-natural-check locally, and automatically run it to check every Word/Excel/PPT document before generating or delivering it.
```

## 查什么 / What it checks

| 层 | 检查项 | 方式 |
|---|---|---|
| 文件属性 | 作者是 `python-docx`、创建时间 2013 年、编辑时间 0、备注含生成器说明 | [脚本支持] docx/xlsx/pptx |
| 排版结构 | 半角/全角空格混用、xlsx 数值无公式硬编码、pptx 版式与内容不匹配 | [脚本支持] |
| 排版细节 | 空回车撑间距、标题层级混乱、字体断层、手敲编号、表格列宽不合理 | [Agent 规则] SKILL.md |
| 文本硬痕迹 | 零宽字符（U+200B/U+200C/U+200D/U+FEFF）、聊天残留（`oaicite`、`utm_source=chatgpt`） | [脚本支持] |
| 特殊空白 | U+00A0 不换行空格单独计数，不作为零宽字符或异常证据 | [脚本支持] |
| 文本风格 | 少量固定套语频次、段落长度均匀、破折号偏多（低置信度提示，不代表 AI 生成） | [脚本支持] |
| 英文风格 | English AI clichés 加权计分（delve/tapestry/furthermore/pivotal…，`rules/en_cliches.json`），按语言自动启用 | [脚本支持] |

## 新手指南 / Beginner guide

第一次使用？先看 [中文新手快速上手指南](docs/QUICK_START_CN.md)，里面有 AI Agent 安装、电脑本地运行和结果解读说明。

## 快速开始 / Quick start

```bash
git clone https://github.com/daoba5201314-star/doc-natural-check.git
cp -r doc-natural-check ~/.claude/skills/   # 或你的 agent skills 目录

python3 scripts/check_doc.py 作业.docx
python3 scripts/check_doc.py --json --mode academic 论文.docx
python3 scripts/check_doc.py --ignore cliche,uniform 报告.docx
```

`--mode`：`academic` 学术文（套话容忍高）/ `report` 报告（默认）/ `casual` 日常文。
`--ignore`：逗号分隔规则名，过滤不想看的提示。

终端输出示例：

```
== examples/ai-ish.docx (mode=report) ==
段落 4 · 字数 238 · 硬痕迹 7 · 风格提示 2
[high] 含 U+200B 零宽空格 ×1
    修复: 删除不可见字符后重新粘贴为纯文本
[medium] 作者是生成库名: python-docx
    修复: 核实文档来源与作者信息是否属实，不要为伪装人工制作而改元数据
[low] 套话高频: {'值得注意的是': 3, '综上所述': 3}
    修复: 删套话，换成具体动作+对象+条件+结果
```

完整样例见 `examples/report.md` 与 `examples/report.json`，示例文档由 `examples/make_example.py` 手写 OOXML 构造。

**测试范围说明：** 测试包含手写 ZIP/OOXML 夹具、项目生成的示例文件，以及 LibreOffice headless 实际保存的 docx/xlsx/pptx 正常样本（`examples/make_libreoffice_samples.py` 生成，`tests/test_libreoffice_samples.py` 验证不误报硬痕迹、不崩溃；本机无 LibreOffice 时该组测试跳过）。这只覆盖 LibreOffice 生成样本，不等同于 Microsoft Word、Excel、PowerPoint 实际保存文件的系统兼容性验证。

## 扩充规则 / Contributing

中文套话词典、残留标记、零宽字符在 `rules/default_rules.json`；英文套话在 `rules/en_cliches.json`（带权重与分类）。欢迎 PR 扩充。提 PR 前跑 `pytest tests/ -q`。

## License

MIT

## 项目原则

本项目是文档质量与异常痕迹审计工具，不是 AI 检测准确率保证工具。不承诺识别 AI 作者，不承诺绕过 AI 检测。confidence 是规则参考等级，不是 AI 生成概率。

不允许为让文件看起来像人工制作或改变审计结果而修改作者、创建时间、编辑时间、修订记录、备注等元数据。发现元数据异常只报告并提示核实来源；只有确认字段内容本身错误时，才建议按真实情况修正。


## 信号处理策略
- 生成finding：隐藏文字、修订、公式错误（medium）；标题跳级、批注残留、空段落过多、隐藏表/页、形状越界（low）
- 只统计不报警：U+00A0 不换行空格数量、图片数、图形框、数据验证、条件格式、备注数、外部链接数、隐藏行数
