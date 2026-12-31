# doc-natural-check

**老师一眼看出你的作业是 AI 写的？** 这个 skill 在交付 Word/Excel/PPT 前，逐项排查脚本生成痕迹与 AI 味，中文场景特化。

*Can your teacher spot AI-written homework at a glance? This agent skill audits Office documents for script-generation fingerprints and AI tells before delivery, tuned for Chinese documents.*

## 查什么 / What it checks

| 层 | 检查项 |
|---|---|
| 文件属性 | 作者是 `python-docx`、创建时间 2013 年、编辑时间 0 分钟、程序名与系统不符、文件大小不像手做 |
| 格式 | 半角/全角空格混用、空回车撑间距、小标题全套标题样式、字体断层、手敲编号、表格列宽均分 |
| 文字 | 套话扎堆、段落等长、信息密度低、聊天残留（`oaicite` 等）、零宽字符、参考文献编造 |
| Excel/PPT | 硬编码数值、格式一刀切、版式全同、备注为空或过分工整 |

## 快速开始 / Quick start

```bash
git clone https://github.com/daoba5201314-star/doc-natural-check.git
cp -r doc-natural-check ~/.claude/skills/   # 或你的 agent skills 目录
```

检查脚本（零依赖，只报告不改文件）：

```bash
python3 scripts/check_doc.py 作业.docx
python3 scripts/check_doc.py --json 作业.docx
```

输出示例：

```
== 作业.docx ==
段落数: 24
总字数: 2611
半角空格: 37
全角空格: 12
空格混用: True
套话: {'综上所述': 3, '进一步': 4}
段落长度变异系数: 0.28
段落过均匀: True
警告: ['半角/全角空格混用', '段落长度过均匀，像模板生成', '作者是生成库名: python-docx']
```

## 底线 / Principles

只做质量与格式的自然化检查；不洗元数据冒充手写，不承诺检测不出。禁 AI 代写的作业不拿它伪装——能讲清自己写的东西，才算交付完成。

*Quality and formatting audit only. No metadata scrubbing to fake handwriting, no "undetectable" promises.*

## License

MIT
