# 更新日志

本文件同时记录 **npm 包 `yq-skills`** 的发布（`## [x.y.z]`）与**两个 skill 自身**的版本演进。`npm run bump` 会在最上方插入新条目；skill 版本以各自 `SKILL.md` 的 `metadata.version` 为准。

## [1.0.0] - 2026-12-24

- 首次发布 npm 包 `yq-skills`，内置 `yq-prd-pro` 1.0.5 与 `yq-ppt-pro` 1.3.1。
- 提供零依赖 CLI：`list` / `check` / `update`，在线读取 npm `latest` 元数据、离线对照内置 `registry.json`，校验 tarball 完整性后再安装。
- 安装守护：状态文件记录每个文件的 SHA-256，检测手改并保护，覆盖前自动备份到 `.yq-skills-backups/`。
- 配套 GitHub 仓库、使用者手册、维护手册、开发史复盘、`npm run bump` 版本同步脚本与 GitHub Actions 发布工作流模板（`docs/actions-publish.yml`，当前未启用，手动 `npm publish` 发布）。

## skill：yq-prd-pro

### [1.0.5] - 2026-12-24

- 随 `yq-skills` 1.0.0 首次通过 npm 统一分发；以原 `yq-prd-pro-pack` 1.0.4 内的 `yq-prd-pro` 为内容基线，对齐独立技能版本号为 1.0.5（首次在 `SKILL.md` 写入 `metadata.version`）。
- 新增「版本与更新」入口；其余正文、模块与参考模板原样迁移。

### 1.0.4 及更早（历史，来自 yq-prd-pro-pack）

- 已在 `/Users/yqing/.codex/plugins/cache/yq-prd-pro-pack/yq-prd-pro/1.0.4/skills/` 安装的版本：包含 `yq-prd-pro` 主流程与 `modules/prd-review/`、`modules/web-state-archive/` 两个模块，以及 `agents/openai.yaml`。此前的逐版记录未随旧插件保留，请在 Codex 的历史会话中查阅；本仓库从 1.0.5 起建立连续的更新日志。

## skill：yq-ppt-pro

### [1.3.1] - 2026-12-24

- 随 `yq-skills` 1.0.0 首次通过 npm 统一分发。
- 新增「版本与更新」入口；`README.md` 安装说明改为 npm / CLI 方式。
- 隐私与通用化：`references/06-casebook.md` 中带出的具体组织名、地名、业务体量、真实指标值、人员姓名，以及 `references/08-visual-logic-recipes.md` 中的具体业务数值，替换为 `地市A`、`指标 A`、`KPI-1` 等占位；完整原版案例仅留在本地 `private/`，不随仓库和 npm 包分发。

### [1.3.0] - 2026-12-23

- 新增可选风格包「浅蓝结构叙事」（`references/08-visual-logic-recipes.md`）：V01–V08 八个构图配方与 V09–V13 延伸，强调「配方是可选起点，不是白名单、不强制复用」。

### [1.2.0] - 2026-12-23

- 重写 `references/02-page-and-diagram-patterns.md`：从「内容结构 → 表达形式 → 具体图形/图表 → 可复刻的绘制规格」选型，覆盖流程/循环/层级/对比/趋势/构成/数据成果等结构；每页必须写明内容结构、主表达形式、具体图形、选型理由，再写分区、栅格、形状、连线、字号、色值、圆角、阴影、连线锚点与虚实方向、状态图例；附反例与最低标准。

### [1.1.4] - 2026-12-23

- 大纲收敛为唯一主文件 `outline/full-outline.md`（页面总表、全部逐页规格卡、视觉规范摘要、生图清单、待确认项、核验记录）；分页 `PXX-*.md` 改为可选、默认不生成，只能作为由主文件派生的只读视图；改大纲只维护主文件。

### [1.1.3] - 2026-12-23

- 修订关键词逻辑：用户原词保留可建议，Agent 生成的关键词直接进入大纲；仍要求每章节转场一句话、每页结论式标题；关键词不得对证据/页面无依据地编造。打包为 `yq-ppt-pro-v1.1.3.skill`（17 文件，87.7KB）。

### [1.1.2] - 2026-12-23

- 新增关键词总结模式必问三选：不需要 / 用户提供 / Agent 生成；新增 `references/07-keyword-generation.md` 与 `templates/keyword-decision.md`。

### [1.1.1] - 2026-12-23

- 清除个人专属关键词（如年度总结专属的「立柱·通脉·续行」等），要求案例与模板不得绑定个人词；开工前先问 PPT 类型与颜色风格（默认专业浅蓝），再按需追问。

### [1.1.0] - 2026-12-23

- 从一次年度总结 PPT 的实践抽象为通用生产流：Brief → 收证 → 大纲（逐页写全页面任务、上屏文案、图示结构、布局、色板、字体字号、组件、口播备注、生图描述；用户确认闸门）→ 视觉系统 → 原生生成 → 渲染校验 → 讲解稿与交付；题型决定叙事骨架；生图先确认能力；浅蓝成默认样例。

### [1.0.0] - 2026-12-23

- 初始版：从 DSH 会话 `session-24ac2f66-6d9b-4312-9322-408e8f137fe6` 的真实 PPT 生产与精修中抽取，含七阶段 `SKILL.md`、参考文档、模板、`scripts/pptx_audit.py` 与 `agents/openai.yaml`。
