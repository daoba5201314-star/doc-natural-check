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
| 文本硬痕迹 | 零宽字符（U+200B/U+200C/U+200D/U+FEFF）、聊天残留（`oaicite`、`utm_source=chatgpt`） | [脚本支持] |
| 特殊空白 | U+00A0 不换行空格单独计数，不作为零宽字符或异常证据 | [脚本支持] |
| 文本风格 | 少量固定套语频次、段落长度均匀、破折号偏多（低置信度提示，不代表 AI 生成） | [脚本支持] |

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

### Python 函数接口（Phase 5）

除命令行外，也可以直接在 Python 程序中调用同一套审计逻辑：

```python
from scripts.check_doc import audit_file

report = audit_file("作业.docx", mode="academic")
if "error" in report:
    print(report["error"])
else:
    print(report["score"]["overall"])
    for finding in report["findings"]:
        print(finding["message"], finding.get("location"))
```

`audit_file(path, mode="report", ignore=(), rules_path=None)` 接收本地文件路径并返回结构化字典。它只读取文件，不修改源文件；缺失文件、不支持的格式、超大文件和读取错误会返回包含 `error` 的结果。非法模式或自定义规则文件配置错误会抛出 `ValueError`。该接口与 CLI 共用同一个审计入口。

### 云端 HTTP API 与远程 MCP（预览）

项目已提供可部署的 HTTP API 和 Streamable HTTP MCP 适配层。MCP 工具名为 `audit_document`，可将文档内容交给同一套只读审计核心处理。

当前状态：
- 代码已合并，CI 包含 API、MCP 协议和真实本地 HTTP 往返测试。
- Render 新加坡免费部署 Blueprint 已准备，但服务尚未公开部署。
- 当前 MCP 使用 Bearer Token 和 Base64 文件内容桥接；平台必须支持远程 MCP、自定义 Header，并能读取上传附件的二进制内容。
- 共享令牌仅适合受控测试，不是面向公众的个人账户授权方案。
- 尚未提供可直接使用的公网 MCP 地址，也没有承诺所有 AI 平台都支持一键安装。
- 已增加受邀测试网页入口（`/`），但仍需私下提供共享测试令牌；不是公开注册服务。

部署和平台能力说明：
- [HTTP API 与 MCP 部署说明](docs/HTTP_API.md)
- [AI Agent 平台兼容说明](docs/PLATFORM_COMPATIBILITY.md)

普通用户不需要安装 Python 或 Node.js；但在维护者完成云端部署、公开服务地址并提供安全授权前，不能直接使用远程服务。

### 评分、报告与批量审计

```bash
# 对单个文档生成 JSON 与独立 HTML 报告
python3 scripts/check_doc.py --html --json 作业.docx

# 扫描目录（含子目录），生成 audit-reports/audit-report.json
python3 scripts/check_doc.py --recursive --json ./待检查文件夹

# 将本次审计与历史 JSON 报告比较，输出 audit-comparison.json
python3 scripts/check_doc.py --json --compare audit-reports/audit-report.json 作业.docx
```

报告默认写入 `audit-reports/`，可用 `--out-dir` 指定目录。四维评分包括文档完整性、来源可追溯性、结构质量和写作质量；分数是固定规则扣分后的质量参考，不是 AI 生成概率，也不代表作者身份判断。HTML 报告会展示各维度分数、问题位置和建议。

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

**测试范围说明：** 当前测试包含手写 ZIP/OOXML 夹具和项目生成的示例文件，用于验证解析逻辑与规则行为；它们不等同于 Microsoft Word、Excel、PowerPoint 或 LibreOffice 实际保存文件的兼容性验证。本仓库目前没有声称已完成真实 Office 软件样本的系统测试。

## 扩充规则 / Contributing

套话词典、残留标记、零宽字符都在 `rules/default_rules.json`，欢迎 PR 扩充。提 PR 前跑 `pytest tests/ -q`。

## License

MIT

## 项目原则

本项目是文档质量与异常痕迹审计工具，不是 AI 检测准确率保证工具。不承诺识别 AI 作者，不承诺绕过 AI 检测。confidence 是规则参考等级，不是 AI 生成概率。

不允许为让文件看起来像人工制作或改变审计结果而修改作者、创建时间、编辑时间、修订记录、备注等元数据。发现元数据异常只报告并提示核实来源；只有确认字段内容本身错误时，才建议按真实情况修正。


## 信号处理策略
- 生成finding：隐藏文字、修订、公式错误（medium）；标题跳级、批注残留、空段落过多、隐藏表/页、形状越界（low）
- 只统计不报警：U+00A0 不换行空格数量、图片数、图形框、数据验证、条件格式、备注数、外部链接数、隐藏行数
