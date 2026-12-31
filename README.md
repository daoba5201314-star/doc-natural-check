# doc-natural-check

**零依赖 + 只读审计 + 文件属性/排版/文本三层体检。** 交付 Word/Excel/PPT 前，排查脚本生成痕迹与 AI 味，中文场景特化。

*Zero-dependency, read-only audit of Office documents: metadata, formatting, and text layers. Tuned for Chinese documents.*

底线：只做审计，不洗元数据伪装手写，不承诺过检测。禁 AI 代写的作业不拿它伪装。

## 查什么 / What it checks

| 层 | 检查项 | 方式 |
|---|---|---|
| 文件属性 | 作者是 `python-docx`、创建时间 2013 年、编辑时间 0、备注含生成器说明 | [脚本支持] docx/xlsx/pptx |
| 排版结构 | 半角/全角空格混用、xlsx 数值无公式硬编码、pptx 版式全同 | [脚本支持] |
| 排版细节 | 空回车撑间距、标题样式全套、字体断层、手敲编号、表格列宽均分 | [Agent 规则] SKILL.md |
| 文本硬痕迹 | 零宽字符、聊天残留（`oaicite`、`utm_source=chatgpt`） | [脚本支持] |
| 文本风格 | 套话高频、段落等长、破折号过量（与硬痕迹分开计分，降误报） | [脚本支持] |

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
[high] 作者是生成库名: python-docx
    修复: 核实文档来源与作者信息是否属实，不要为伪装人工制作而改元数据
[low] 套话高频: {'值得注意的是': 3, '综上所述': 3}
    修复: 删套话，换成具体动作+对象+条件+结果
```

完整样例见 `examples/report.md` 与 `examples/report.json`，示例文档由 `examples/make_example.py` 构造。

## 扩充规则 / Contributing

套话词典、残留标记、零宽字符都在 `rules/default_rules.json`，欢迎 PR 扩充。提 PR 前跑 `pytest tests/ -q`。

## License

MIT

## 项目原则

本项目是文档质量与异常痕迹审计工具，不是 AI 检测准确率保证工具。不承诺识别 AI 作者，不承诺绕过 AI 检测。confidence 是规则参考等级，不是 AI 生成概率。

不允许为让文件看起来像人工制作而修改作者、创建时间、编辑时间、修订记录等元数据。发现元数据异常只报告并提示核实来源；只有确认元数据本身错误时，才建议按真实情况修正。


## 信号处理策略
- 生成finding：隐藏文字、修订、公式错误（medium）；标题跳级、批注残留、空段落过多、隐藏表/页、形状越界（low）
- 只统计不报警：图片数、图形框、数据验证、条件格式、备注数、外部链接数、隐藏行数
