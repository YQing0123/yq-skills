# YQ PPT Pro — v1.4.1

**证据驱动的通用 PPT 生产流**：材料收证 → 逐页大纲（含表达形式选型、可复刻图示规格、版式/字体字号/色值/阴影/生图）→ 用户确认 → 可编辑原生 PPTX → 渲染检查 → 讲解稿。

> v1.3.0 新增：从实战高完成度稿中抽象出「浅蓝结构叙事 `STYLE-ICE-STRUCT`」风格提示词与 **视觉逻辑配方库 `references/08`**——8 个核心整页配方（四柱一网总览、三轨里程碑、分层架构+结果缺口、四字动词+流程带、双模式分流+交付链路、平台能力地图、一张网拓扑、数据成果驾驶舱）+ 5 个延伸配方 + 选择规则 + 检查表。配方可选、非白名单；旨在复用视觉语法（层级、留白、语义色、主结构与辅卡节奏），不复制具体内容。

> v1.4.0 新增：`references/09-reader-review-and-visual-preflight.md`——改稿前先站到读者角度查叙事线、重复赘述、去 AI 味、内部代号、标题/页码联动与图示重排；以及字号≥11pt、字号层级、文字密度、纯色对比、手写页码的视觉体检。`scripts/pptx_audit.py` 升级：逐页字号底线与层级、文本覆盖密度、WCAG 对比度建议/高风险警告、手写页码识别，支持 `--min-font`、`--strict-warnings`、`--dense-chars`、`--dense-coverage`。

> v1.2.0 新增：页面框架不再限制在少数固定模式。`references/02` 升级为「内容结构 → 表达形式 → 具体图形/图表 → 可复刻绘制规格」的选择规范：覆盖并列、总分、金字塔、流程、泳道、状态图、时序图、循环、折线/曲线/面积/饼/桑基/象限等图表，以及图文、数据成果等；选定形态后必须用详尽的文字写清架构、排布、字体字号、状态、色值、圆角、阴影、连线等可画属性。

> v1.1.4 新增：大纲统一为一份 `outline/full-outline.md`（完整大纲）作为**唯一主文件 / 单一事实源**。可以按需导出分页 md，但默认不生成；每次改稿只维护完整大纲，不再逐个改分页文件。

适用任何主题：年度总结/述职、方案评审、产品路演、项目复盘、培训、研究报告、数据分析、商务提案、答辩等。

## 安装

本技能随 npm 包 [`yq-skills`](https://www.npmjs.com/package/yq-skills) 分发（源仓库：[YQing0123/yq-skills](https://github.com/YQing0123/yq-skills)）。推荐用 CLI 安装，安装后会记录文件哈希，之后可以检测更新、并在不覆盖本地手改的前提下升级：

```bash
# 先看看 npm 上的最新版本与已安装版本
npx -y yq-skills@latest check

# 安装到 DSH（默认技能目录 ~/.dsh/skills）
npx -y yq-skills@latest update yq-ppt-pro --target dsh

# 安装到 Codex
npx -y yq-skills@latest update yq-ppt-pro --target codex

# 安装到 Claude Code
npx -y yq-skills@latest update yq-ppt-pro --target claude
```

首次从手工安装 / 旧插件市场迁移过来时，加 `--force`（CLI 会先备份旧目录到同级的 `.yq-skills-backups/`）：

```bash
npx -y yq-skills@latest update yq-ppt-pro --target dsh --force
```

安装后重新打开客户端或刷新技能列表。之后可直接说：

> 用 YQ PPT Pro 帮我把这份材料做成一份可编辑的 PPT。先问我 PPT 类型、颜色风格、是否需要关键词总结模式。

如果不用 CLI，也可把仓库中的 `skills/yq-ppt-pro/` 整个目录手动复制到客户端的 skills 目录（DSH：`~/.dsh/skills/yq-ppt-pro/`，Codex：`~/.codex/skills/yq-ppt-pro/`，Claude Code：`~/.claude/skills/yq-ppt-pro/`）。手动安装不会自动记录版本状态，建议后续仍改用 CLI 接管。

## 使用前提

- Agent 能读写文件，并可使用终端执行 Python。
- Python 3.9+；生成/编辑 PPTX 需要 `python-pptx`，处理图片常用 `Pillow`。
- 渲染检查推荐 LibreOffice（无头转 PDF）；也可以使用客户端已有的文档渲染能力。
- 只有用 DOCX 大纲输出时，才需要 Pandoc（非必需）。
- 生图是可选能力；使用前会先确认工具/模型是否配置，未配置会给原生图形替代方案。

## 内容说明

- `SKILL.md`：主流程、开工必问（PPT 类型 / 颜色风格 / 关键词总结模式）、七阶段闸门与硬规则。
- `references/00`–`09`：从收证、逐页大纲、页面表达形式与可复刻图示规范、视觉规范、原生构建、校验交付到关键词规则的详细方法；08 另含可复用的浅蓝风格提示词与整页视觉逻辑配方；09 是读者视角审稿、去 AI 味与视觉可读性预检。
- `templates/`：可直接改写的模板。
- `scripts/pptx_audit.py`：结构检查脚本：页数、备注、字体字号底线与层级、文本密度、纯色对比度、手写/自动页码、越界与重复文本等；`scripts/test_pptx_audit.py` 是新增视觉检查的回归测试。
- `agents/openai.yaml`：客户端展示/默认提示配置。


版本：1.4.1 ｜ 作者：YQ
