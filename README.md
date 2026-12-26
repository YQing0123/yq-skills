# YQ Skills

把 **YQ PRD Pro** 与 **YQ PPT Pro** 放进同一个开源仓库、同一个 npm 包，并内置更新检测与安装器。

- **GitHub（源码 / 更新日志 / Issue）**：<https://github.com/YQing0123/yq-skills>
- **npm（分发包）**：<https://www.npmjs.com/package/yq-skills>
- 当前包版本：**1.0.3** ｜ Node.js ≥ 18.17 ｜ 零第三方依赖

| Skill | 当前版本 | 解决什么问题 |
| --- | --- | --- |
| `yq-prd-pro` | 1.0.6 | 把 PRD / 需求材料变成可决策、证据可追溯的评审内容：角色旅程、界面映射、验收标准、待决问题；输出渲染器无关的文档目录清单。附网页状态本地静态归档模块。 |
| `yq-ppt-pro` | 1.7.0 | 证据驱动的通用 PPT 生产流：收证 → 逐页大纲（用户确认闸门）→ 视觉与版式规格 → 可编辑原生 PPTX → 渲染校验与修复 → 讲解稿；含机器合同、稳定页 ID、影响集、跨平台环境/渲染与成品对账。 |

`yq-prd-pro` 的正文、目录、模块和参考模板保持原样，仅补充版本号与更新入口；`yq-ppt-pro` 则保留全部方法、模板与脚本，并把原先夹在案例里的项目内业务细节换成了通用化示例。

---

## 一、给使用者：安装与更新

### 技能调用时自动检查

两份 `SKILL.md` 顶部都有一段「调用前自检」，规定每次把技能用于一个新请求时：

1. Agent 先运行 `npx -y yq-skills@latest check --json`；
2. 当前技能 `updateAvailable: true` 且 `locations` 非空时，运行 `npx -y yq-skills@latest update <技能名>`；
3. 更新成功后先重新读取新版技能，再继续本次请求；离线、超时或更新失败则用当前版本继续，不阻塞。

这是 **SKILL 指令级的自动**：Agent 按技能规则执行，不是系统常驻进程或强制钩子。发布前已装版本没有这段规则，**要手动执行一次 `npx -y yq-skills@latest update`** 才能拿到首个带自检的版本；之后每次调用都会自动查。

### 1. 检查更新

```bash
npx -y yq-skills@latest check
```

或让 AI 助手直接执行：

```bash
npx -y yq-skills@latest check --json
```

结果会列出每个 skill 的「已安装版本」「npm 最新版本」「安装位置」「是否需要更新」。在对话里对已安装该 skill 的 AI 说“检查一下 yq 系列技能有没有更新”即可；按上面的「调用前自检」，Agent 在每次调用时也会自动先查一次。

### 2. 一键更新

```bash
npx -y yq-skills@latest update
```

- 只更新一个：`npx -y yq-skills@latest update yq-ppt-pro`
- 指定安装位置：`update yq-prd-pro --target codex`，可选 `dsh`、`codex`、`claude` 或一个目录路径；不加 `--target` 时会自动查找本机已有的 yq 技能位置，**只更新已装好的技能，不会把未安装的技能补装进去**。
- 第一次接管以前手工安装 / 旧插件的目录，加 `--force`。CLI 不会直接覆盖：旧目录先改名备份到同级的 `.yq-skills-backups/`，再放入新版本。

### 3. 技能装在哪里

| 客户端 | 目录 |
| --- | --- |
| DSH | `~/.dsh/skills/<skill-name>/` |
| Codex | `~/.codex/skills/<skill-name>/` |
| Claude Code | `~/.claude/skills/<skill-name>/` |

本机已用 `update --force` 接管原先指向旧插件缓存的两个技能符号链接。因为本机的 `~/.dsh/skills` 本身是指向 `~/.codex/skills` 的符号链接，所以现在两个技能都是 `~/.codex/skills/` 下受 CLI 管理的真实目录（从 `~/.dsh/skills/` 同样可见），旧链接已备份到 `~/.codex/skills/.yq-skills-backups/`。

### 4. 怎样确认装好了

```bash
npx -y yq-skills@latest check --offline   # 只看本机与随包 registry，不发网络请求
npx -y yq-skills@latest list              # 包内置的两个 skill 与版本
```

更新后如当前 AI 会话仍显示旧描述，开一个新会话即可（技能清单通常在会话开始时加载）。

### 5. 安全与保护

- 每次安装会在技能目录写入 `.yq-skills-state.json`，记录版本与每个文件的 SHA-256。
- 安装后再检查：只要发现文件被本地改过（比如你手动调过提示词），CLI 会以 `locally-modified` 跳过，不会覆盖你的修改。
- `--force` 会先完整备份旧目录，再把备份路径打印出来；状态文件与备份目录本身不参与校验。
- 下载 npm tarball 后会校验 `dist.integrity`（缺失时回退 `dist.shasum`），失败则中止安装。
- 只做文件安装和版本比较，不执行技能里的任何脚本，不收集、不上传任何本地数据。唯一的网络访问是读取 npm registry 的包元数据与 tarball。
- 技能调用时的自检也由同一 CLI 完成：Agent 先读 registry 元数据，确实有新版才下载 tarball；检查失败时技能规则要求继续用当前版本。没有常驻进程。
- 更完整的使用说明与故障排查见 [docs/USER-GUIDE.md](docs/USER-GUIDE.md)。

---

## 二、给维护者：改一处 → 发一次版

完整步骤与检查清单见 [docs/MAINTAINING.md](docs/MAINTAINING.md)。最短路径：

```bash
# 1) 修改技能内容（例如 skills/yq-ppt-pro/references/02-page-and-diagram-patterns.md）
# 2) 升版本：skill 版本 + 包版本 + registry + CHANGELOG 一次完成
npm run bump -- yq-ppt-pro patch --note "修正某类图表的描述示例"
# 3) 校验并本地自测
npm test
node bin/yq-skills.js check --offline
# 4) 提交并推送（tag 用来标记发布点）
git add -A && git commit -m "release: yq-ppt-pro 1.3.2"
git tag v1.0.1
git push origin main --follow-tags
# 5) 发布到 npm。本机 npm 默认源是 npmmirror 镜像，发布必须显式指向官方源
npm publish --access public --registry=https://registry.npmjs.org
```

`npm publish` 会先自动跑测试，再按提示在浏览器里完成 2FA 确认；通常一两分钟后线上生效。版本号只能往前走：npm 不允许覆盖同一版本。

> 当前采用本机 `npm publish` 发布。GitHub Actions 自动发布暂未启用：当前 GitHub 凭据没有 `workflow` 权限，仓库里保留了可选模板 `docs/actions-publish.yml`。它不影响手动发布和用户更新检测；要启用时按 [维护手册 1.3](docs/MAINTAINING.md) 操作。

### 用户什么时候能检测到更新

1. 你 `npm publish` 成功（或标签触发的 Action 发布成功）；
2. npm registry 的 `latest` 元数据更新（通常几分钟内）；
3. 已装「调用前自检」版本的用户，下次调用任一 yq 技能时会先检查到 `updateAvailable: true`，自动 `update` 并重新读取技能后继续本次请求；也可以随时手动 `check` → `update`。

**首次上线要手动一次**：发布前已装的版本没有「调用前自检」，不会自举；需要运行一次 `npx -y yq-skills@latest update` 才能装到带自检的新版。

除此之外没有后台轮询；检测发生在手动执行、Agent 按技能规则执行自检，或自建 cron 调用时。自动检查是 SKILL 指令约束，不是强制系统钩子。

### 仓库结构

```
bin/yq-skills.js              CLI 可执行入口（#!/usr/bin/env node）
src/cli.js                    list / check / update 三个命令
src/versions.js               语义化版本号解析、比较、升级
src/registry.js               读取并校验 package.json、registry.json、SKILL.md 版本
src/remote.js                 读取 npm registry 的 latest 元数据（npmjs + npmmirror 回退）
src/installed.js              发现本机安装位置、扫描已安装版本
src/install.js                安装、校验、本地修改检测、备份、强制接管
skills/yq-prd-pro/            原样迁入的 PRD 评审技能（补了版本号与更新说明）
skills/yq-ppt-pro/            原样迁入的 PPT 生产流技能（脱敏 + 更新说明）
registry.json                 随包发布的版本清单（check --offline 与测试的事实源）
scripts/bump.mjs              npm run bump：升级版本并同步各处
test/                         node:test 测试，无外部依赖
docs/USER-GUIDE.md            使用者手册
docs/MAINTAINING.md           维护与发布手册
docs/DEV-HISTORY.md           两个 skill 的开发过程复盘（含权威来源会话定位）
CHANGELOG.md                  每个 skill 与包本身的版本变更
private/                      本地私有资料，.gitignore 忽略、npm 不打包（不提交）
```

### 为什么把版本拆成三层

- **skill 版本**（在各自 `SKILL.md` 的 `metadata.version`）：内容改动的真实版本；
- **包版本**（`package.json`）：发布到 npm 的载体版本，每次发布都必须递增；
- **registry.json**：随包快照，包含两个 skill 版本，供测试与离线状态对照；在线检测始终以 npm `latest` 元数据里的 `yqSkills` 字段为准。

`npm run bump -- <skill> <patch|minor|major>` 会自动把这三处对齐，一般不需要手动改。

---

## 三、开发史与设计依据

- PRD：在 Codex 会话中，从一个真实的「统一支付 / 聚合收银 SaaS 对接评审」页面一路复盘，沉淀成先内容后渲染的评审方法；`web-state-archive` 是在后续整合浏览器状态归档技能时加入并收窄边界的。
- PPT：在 DSH 会话 `session-24ac2f66-6d9b-4312-9322-408e8f137fe6` 中，从一次 2026 年度总结 PPT 的真实生产与反复精修中，抽取出通用的 7 阶段 PPT 生产流，再经 v1.1.x → 1.2.0 → 1.3.0 的几轮通用化、表达形式扩展和风格学习沉淀而成。

详细时间线、每次版本主要改动、两边的共同方法论以及这次迁移所做的改动，见 [docs/DEV-HISTORY.md](docs/DEV-HISTORY.md)。

## 四、本次发布说明（相对旧安装的变化）

1. 两个 skill 原样迁入一个仓库；PRD 版本从旧插件包编号 1.0.4 对齐为技能自身的 **1.0.5**（首次在 frontmatter 标注版本号），PPT 从 **1.3.0 → 1.3.1**。
2. 两份 `SKILL.md` 增加「版本与更新」段；PPT 的 `README.md` 安装说明改为 npm / CLI 方式。
3. PPT 的案例与视觉配方中带出的具体组织名、地名、业务数字、真实数据与人员姓名，已换成 `地市A`、`指标 A`、`KPI-1` 等占位；原版案例只保留在本地 `private/`，不随仓库和 npm 包分发。
4. 包名称 `yq-skills`、CLI 名 `yq-skills`，与技能目录里的 skill 名区分。

## 许可证

当前 `package.json` 标注 `UNLICENSED`（未授予复制、修改、再分发许可）。如果打算长期公开复用，请先选择一个许可证并替换此处；这不影响通过 npm 安装使用。
