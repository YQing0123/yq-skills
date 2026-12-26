# 更新日志

## [1.0.3] - 2026-12-27

- yq-ppt-pro 1.6.1 → 1.7.0
- 大纲确认闭环：`full-outline.md` 保持唯一叙事主文件，新增 `outline/outline.json` 机器合同（schema + 模板）与文件外 `outline/approval.json` 用户确认回执（绑定 md sha256 与用户原话；md 再改即失效）。删除 md 内自引用 hash 的冲突写法。
- 稳定页 ID 与变更影响集：`outline_contract.py diff old.json new.json` 报告受影响页及目录/章扉/标题/页码/承接/notes/引用联动；新增「框架改了必须联动」规则和对外批准、未批准拦截的校验入口。
- 新增 `references/11-contract-change-and-verification.md`，补全生成前合同校验、生成后 `verify_outline_build.py` 对账、notes / required_numbers / required_labels / accessibility 检查与失败后重试/止损协议。
- 明确「未回答/跳过/沉默」不算选择也不等于确认；仅用户明确说“你定/按推荐/按默认/直接做”才可 `[默认采用]`。清除 `00`/`10`/`SKILL`/模板中的冲突表述；`STYLE-ICE-STRUCT` 降级为需明确选用的可选风格包，去掉默认皮肤和写死字体的写法。
- 跨平台：新增 `detect_ppt_env.py`（检测系统、Python 依赖、可用中/西文字体、LibreOffice 与光栅器）和 `render_deck.py`（macOS/Windows/Linux 统一 LibreOffice→PDF→PNG 与联系表，支持 `--slides`）。字体由本机可用字体/模板字体决定并写入 `design_tokens.fonts`；新增模板体检记录要求。
- 原生构建与可用性：新增 `pptkit.py` helper 与 `verify_outline_build.py`；大纲合同支持 `accessibility.reading_order` / `alt_text` / `decorative`，生成时可为文本/形状命名、设替代文本与阅读顺序；`--require-accessibility` 强制校验。
- 新增 Python 回归测试 `test_outline_contract.py`、`test_pptkit_and_verify.py`；`pptx_audit.py` 本版未改，其继承字号/渐变/半透明底对比度盲区在 `references/05` 和 `SKILL.md` 中明示，用合同校验 + 渲染大图补位。

## [1.0.2] - 2026-12-26

- 两份 `SKILL.md` 顶部新增「调用前自检」：每次调用先 `check --json`，有新版就 `update` 并重新加载，失败时继续当前版本。旧版没有自举能力，需手动执行一次 `update` 才能获得该机制。
- yq-prd-pro 1.0.5 → 1.0.6
- yq-ppt-pro 1.4.0 → 1.4.1
- 打包：`skills/yq-ppt-pro/scripts/.npmignore` 排除 Python 运行产生的 `__pycache__` / `.pyc`，新增 tarball 文件清单测试。
- 本版同时包含未发布的 1.0.1 内容（见下）。

## [1.0.1] - 2026-12-26

> 1.0.1 是未发布的过渡版本，内容已并入 1.0.2。

- yq-ppt-pro 1.3.1 → 1.4.0：新增 reader-first 改稿、去AI味、来源代号清理与视觉可读性预检；pptx_audit.py 增加字号底线/层级、密度、纯色对比度与手写页码检查及回归测试

本文件同时记录 **npm 包 `yq-skills`** 的发布（`## [x.y.z]`）与**两个 skill 自身**的版本演进。`npm run bump` 会在最上方插入新条目；skill 版本以各自 `SKILL.md` 的 `metadata.version` 为准。

## [1.0.0] - 2026-12-24

- 首次发布 npm 包 `yq-skills`，内置 `yq-prd-pro` 1.0.5 与 `yq-ppt-pro` 1.3.1。
- 提供零依赖 CLI：`list` / `check` / `update`，在线读取 npm `latest` 元数据、离线对照内置 `registry.json`，校验 tarball 完整性后再安装。
- 安装守护：状态文件记录每个文件的 SHA-256，检测手改并保护，覆盖前自动备份到 `.yq-skills-backups/`。
- 配套 GitHub 仓库、使用者手册、维护手册、开发史复盘、`npm run bump` 版本同步脚本与 GitHub Actions 发布工作流模板（`docs/actions-publish.yml`，当前未启用，手动 `npm publish` 发布）。

## skill：yq-prd-pro

### [1.0.6] - 2026-12-26

- `SKILL.md` 顶部新增「调用前自检」：每次调用先检查 npm 更新，有新版自动更新并重新读取技能，再处理本次请求；自检失败则继续当前版本。
- 文末「版本与更新」改为手动入口，默认自动发现已装位置（不再要求 `--target`）；`--force` 仅用于接管旧安装或确认覆盖手改。

### [1.0.5] - 2026-12-24

- 随 `yq-skills` 1.0.0 首次通过 npm 统一分发；以原 `yq-prd-pro-pack` 1.0.4 内的 `yq-prd-pro` 为内容基线，对齐独立技能版本号为 1.0.5（首次在 `SKILL.md` 写入 `metadata.version`）。
- 新增「版本与更新」入口；其余正文、模块与参考模板原样迁移。

### 1.0.4 及更早（历史，来自 yq-prd-pro-pack）

- 已在 `/Users/yqing/.codex/plugins/cache/yq-prd-pro-pack/yq-prd-pro/1.0.4/skills/` 安装的版本：包含 `yq-prd-pro` 主流程与 `modules/prd-review/`、`modules/web-state-archive/` 两个模块，以及 `agents/openai.yaml`。此前的逐版记录未随旧插件保留，请在 Codex 的历史会话中查阅；本仓库从 1.0.5 起建立连续的更新日志。

## skill：yq-ppt-pro

### [1.4.1] - 2026-12-26

- `SKILL.md` 顶部新增「调用前自检」：每次调用先检查 npm 更新，有新版自动更新并重新读取技能，再处理本次请求；自检失败则继续当前版本。
- 文末「版本与更新」改为手动入口，默认自动发现已装位置（不再要求 `--target`）；`--force` 仅用于接管旧安装或确认覆盖手改。

### [1.4.0] - 2026-12-26

- 新增 `references/09-reader-review-and-visual-preflight.md`：只读标题检查叙事链、读者疑问表、重复/假展开清单、去 AI 味与口语化改写、来源代号清理；改页后的目录/章节/标题/页眉/图例/notes/隐藏页七项联动；自动页码优先（否则全篇统一移除）；视觉字号层级、留白密度、对比度与图示重排判据。
- 视觉底线升级：所有可见文字显式字号 ≥ 11pt，正文通常 11–14pt，页眉页脚/脚注 11–12pt，普通内容页以 2–3 档清楚层级为底、复杂页 4–6 档；放大后必须重新排版并全量渲染。
- `scripts/pptx_audit.py`：新增 `--min-font`（默认 11）、`--dense-chars`（默认 1100）、`--dense-coverage`（默认 0.80）、`--strict-warnings`；输出字号底线、层级警告、文本密度、纯色对比度（建议项与高风险项分开）及手写页码检查，支持 `--json`。
- 新增 `scripts/test_pptx_audit.py`，覆盖字号、层级、密度、对比度、手写页码、严格退出码等回归测试。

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
