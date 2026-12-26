# YQ PPT Pro — v1.7.0

> v1.7.0 新增：把「大纲确认 → 生成 → 成品对账」做成可执行的闭环。`outline/full-outline.md` 是唯一叙事主文件，`outline/outline.json` 是可校验的机器合同，`outline/approval.json` 是**文件外的用户确认回执**（记录当前 md 的 sha256 与用户原话，md 再改即失效）。新增稳定页 ID、`outline_contract.py diff` 影响集（改了框架会列出要联动的目录/章扉/标题/页码/承接/notes/引用页）和失败后的重试/止损协议；「未回复/跳过/沉默」不再被写成默认选择，视觉方向永远先提本案 3–4 套提案。新增 `pptkit.py` 构建 helper、`verify_outline_build.py` 生成后对账、`detect_ppt_env.py` 环境/字体检测、`render_deck.py` 跨平台渲染；模板补齐环境与模板体检记录，可用性支持阅读顺序、alt text 与装饰形状标记。`pptx_audit.py` 本版未改，其继承字号/渐变/半透明底对比度盲区已在文档中明确，需与合同校验、渲染大图一起判读。

> v1.6.1 新增：把本轮实战发现的三类通用问题写进硬规则——①**收证留后台、上屏说业务**：来源、口径、统计方法不得写成脚注；确需点名素材时只在行文中写正式名称（`references/09` §4.1）。②**结构闭环 + 留白**：目录须为章节—页码索引；目录↔篇章/转场页↔逐页标题↔承接必须逐项对账、前后呼应；内容页底部 >1.0in 的大留白须用放大、重排或有效内容填实（§5.2、§6.6）。③**联动校验与去重**：改一处必须联动全链路（目录、章扉、标题、页码、眉题、notes、跨页引用）；同一事实、数字、结论只保留一个主讲述页，其余最多一句回扣。`pptx_audit.py` 增加 `source_note_suspects` / `bottom_whitespace_slides` 预警。

**证据驱动的通用 PPT 生产流**：材料收证 → 逐页大纲（含表达形式选型、可复刻图示规格、版式/字体字号/色值/阴影/生图）→ 用户确认 → 可编辑原生 PPTX → 渲染检查 → 讲解稿。

> v1.6.0 新增：视觉方向从「开工时填固定风格清单」改为**收证后的本案视觉提案**。开工只问场景、颜色/品牌资产与开放式偏好；读材料和大纲后结合受众、内容结构、素材配色、设备与限制六个信号，生成 **3–4 套真正不同的候选**，每套给本案昵称、主方向×辅助方向×专属母题×强度、四问推荐理由（内容契合/场景匹配/素材可行/差异化价值）、代表页与风险。A 标本案推荐；用户可选、混搭主辅、改色、给参考图、自设效果阈值/禁用项，或从 E01–E12 效果菜单中自选（半透明/蒙层、毛玻璃、阴影、圆角、渐变、发光边、柔化边、倒影、3D、层叠、纹理、蒙版裁切）。默认是工作流而非固定成片，每案必须有专属母题和效果节奏，不把同一套浅蓝渐变玻璃卡复制到每案。Brief、大纲、页面卡模板和 00/01/03/07/09 参考已同步；`references/10` 保留参数规范与参考风格包（可选，非强制）。

> v1.5.0 新增：首次加入视觉表达方向、效果强度 L0–L3 与 `references/10` 材质/光影词表；从 v1.6.0 起因视觉方向按上述“收证后提案”执行，旧固定清单只作可选词表与参数参考。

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

> 用 YQ PPT Pro 帮我把这份材料做成一份可编辑的 PPT。先问我 PPT 类型与场景、颜色/品牌资产、有没有偏好的视觉效果，以及是否需要关键词总结模式。读材料后结合我的内容和汇报场合，给我 3–4 套不同的视觉方向与推荐理由，让我选、混搭或自己设定效果，再进入大纲。

如果不用 CLI，也可把仓库中的 `skills/yq-ppt-pro/` 整个目录手动复制到客户端的 skills 目录（DSH：`~/.dsh/skills/yq-ppt-pro/`，Codex：`~/.codex/skills/yq-ppt-pro/`，Claude Code：`~/.claude/skills/yq-ppt-pro/`）。手动安装不会自动记录版本状态，建议后续仍改用 CLI 接管。

## 使用前提

- Agent 能读写文件，并可使用终端执行 Python。
- Python 3.9+；生成/编辑 PPTX 需要 `python-pptx`，处理图片常用 `Pillow`。
- 先运行 `python scripts/detect_ppt_env.py --json` 检查环境；渲染检查需要 LibreOffice（无头转 PDF）+ PyMuPDF（`fitz`）或 Poppler（`pdftoppm`/`pdftocairo`）之一；缺项时 `--strict` 会报出。
- 模板项目先做模板体检：读出母版/版式/主题字体/色板/占位符/保留页，确认字体本机可用并记录替代理由；结果写进 `build/qa/template-report.md`。
- 只有用 DOCX 大纲输出时，才需要 Pandoc（非必需）。
- 生图是可选能力；使用前会先确认工具/模型是否配置，未配置会给原生图形替代方案。

## 内容说明

- `SKILL.md`：主流程、开工四问（PPT 类型/场景 / 颜色品牌资产 / 开放式视觉偏好 / 关键词模式）、收证后本案视觉方向提案闸门、七阶段流程与硬规则。
- `references/00`–`11`：从收证、逐页大纲、页面表达形式与可复刻图示规范、视觉规范、原生构建、校验交付到关键词规则的详细方法；08 另含可选的浅蓝风格提示词与整页视觉逻辑配方（参考包，不是默认模板）；09 是读者视角审稿、去 AI 味、视觉可读性与去同质化预检；10 是本案视觉提案逻辑、E01–E12 效果菜单、参数/预算与检查规范；11 是机器合同、审批回执、稳定页 ID、变更影响集、失败协议与生成后对账。
- `templates/`：可直接改写的模板，含 `outline.json` / `outline.schema.json` / `outline-approval.json` 合同样例。
- `scripts/outline_contract.py`：解析并校验大纲合同、md/JSON 哈希、审批回执、notes/availability，以及 `diff old.json new.json` 生成影响集。
- `scripts/pptkit.py`：原生构建 helper（token 化文本/卡片/胶囊/线段/表格/图表/图片、阴影/发光、alt text/reading order 名称）；`scripts/verify_outline_build.py` 对账成品与合同。
- `scripts/detect_ppt_env.py`：检测平台、Python 包、可用中/西文字体、LibreOffice、PDF 光栅器；`scripts/render_deck.py`：跨平台 LibreOffice→PDF→PNG 与联系表渲染。
- `scripts/pptx_audit.py`：结构检查脚本：页数、备注、字体字号底线与层级、文本密度、纯色对比度、手写/自动页码、越界与重复文本等；其继承字号/复杂背景对比度等盲区见 `references/05`。`scripts/test_pptx_audit.py`、`test_outline_contract.py`、`test_pptkit_and_verify.py` 为回归测试。
- `agents/openai.yaml`：客户端展示/默认提示配置。


版本：1.7.0 ｜ 作者：YQ
