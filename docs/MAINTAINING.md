# YQ Skills 维护者手册

面向以后的你：改完 `yq-prd-pro` / `yq-ppt-pro` 后，怎样安全地发布新版本，并让使用者可以在一条命令内检测到更新。

**一句话心智模型：GitHub 存源码与历史；npm 是分发与“最新版本”的事实源；skill 文件里写版本号；`check` 比较 npm 最新版本与本机已装版本。**

- 源码仓库：<https://github.com/YQing0123/yq-skills>
- npm 包：<https://www.npmjs.com/package/yq-skills>
- 本地仓库：`/Users/yqing/Documents/Project/个人开发内容/yq-skills`
- 本手册默认在仓库根目录执行命令。

---

## 1. 一次性准备（已经做了哪些）

### 1.1 GitHub

| 项目 | 状态（2026-12-24） |
| --- | --- |
| 公开仓库 `YQing0123/yq-skills` | ✅ 已创建 |
| 分支 `main`、首次提交与远端推送 | ✅ 已推送（`git log -1` 查看当前提交） |
| npm 包 `yq-skills` | ✅ 已发布 `1.0.0`（账号 `yqing0123`，`latest` = 1.0.0） |
| Actions 发布工作流 | ⏸ 暂未启用（当前 GitHub 凭据无 `workflow` 权限）；模板在 `docs/actions-publish.yml`，目前用本机 `npm publish` |

如要重建：GitHub 上 New repository → 名称 `yq-skills` → Public → 不勾选任何初始化文件（README/.gitignore/License 都不要，本仓库已有）。然后本地：

```bash
cd /Users/yqing/Documents/Project/个人开发内容/yq-skills
git init -b main
git add -A
git commit -m "chore: initial yq-skills repository"
git remote add origin https://github.com/YQing0123/yq-skills.git
git push -u origin main
```

> 本机 SSH 到 GitHub 不可用，用 HTTPS 走系统凭据即可（`git credential fill` 已有账号 `YQing0123` 的令牌）。不要把令牌写进 remote URL 或提交到仓库。

### 1.2 npm（首次发布已完成；换机器时重做登录）

- 2026-12-24 已用 npm 账号 `yqing0123` 发布 `yq-skills@1.0.0`（public）；`latest` = 1.0.0，`yqSkills` = `{ yq-prd-pro: 1.0.5, yq-ppt-pro: 1.3.1 }`。
- **本机 npm 默认源是 `https://registry.npmmirror.com` 镜像，不是官方源。** 登录、发布、核验都要显式加 `--registry=https://registry.npmjs.org`；镜像不能用于发布。`npx -y yq-skills@latest` 走默认源已实测能拿到 1.0.0。
- 换机器或登录过期时：
  ```bash
  npm login --auth-type=web --registry=https://registry.npmjs.org
  npm whoami --registry=https://registry.npmjs.org   # 应输出 yqing0123
  ```
  按提示在浏览器完成登录/2FA。
- 发布（`prepublishOnly` 会自动跑 `npm test`，通常还会要求在浏览器确认一次）：
  ```bash
  cd /Users/yqing/Documents/Project/个人开发内容/yq-skills
  npm publish --access public --registry=https://registry.npmjs.org
  ```
- 新包首次发布时，官方 registry 可能先短暂出现 `0.0.0-stage` 占位，约一分钟后才更新为正式版本；用下面命令确认 `dist-tags.latest` 已指向新版本：
  ```bash
  npm view yq-skills dist-tags version yqSkills --json --registry=https://registry.npmjs.org
  ```
- 若 `yq-skills` 以后被别人占用（现在已由本账号持有）：只能改用带 scope 的名字，并同步改 `package.json`、文档与命令中的包名。

### 1.3 GitHub Actions 自动发布（可选；当前未启用）

> 当前用于 `git push` 的 GitHub 凭据没有 `workflow` 权限，GitHub 拒绝推送 `.github/workflows/` 文件；因此仓库里只有模板 `docs/actions-publish.yml`，Actions 尚未运行。这不影响手动 `npm publish` 和用户更新检测。要启用：把模板复制为 `.github/workflows/publish.yml`（用有 `workflow` 权限的凭据推，或在 GitHub 网页 New file 粘贴），配好下面的 `NPM_TOKEN`，以后推 `v*` tag 就会自动发布。启用后同一个版本不要再手动 `npm publish`，否则会因版本已存在而报错。

1. 打开 npm 头像 → Access Tokens → Generate New Token：
   - 使用 **Fine-grained / Granular Access Token**，只授权 `yq-skills` 这个包 **Read and write**（首次发布前包还不存在时，允许“新包”权限/选 unscoped packages 适当范围）；
   - 若账号开了 two-factor authentication，勾选 **Bypass two-factor authentication (2FA)** 供 CI 使用；
   - 不要把 token 贴进对话或提交到文件。
2. GitHub 仓库 → Settings → Secrets and variables → Actions → New repository secret：
   - Name：`NPM_TOKEN`
   - Value：刚才的 npm token。
3. 工作流放在 `.github/workflows/publish.yml` 后，只会在推送 `v*` 标签时运行：
   - 校验：`node` 版本、`npm ci`、`npm test`、tag 去掉 `v` 必须等于 `package.json` 的 `version`，否则失败；
   - 发布：`npm publish --access public --provenance`（公开仓库 + `id-token: write` 才支持 provenance）。
4. 推完 tag 后，去仓库的 Actions 页看 `Publish to npm` 是否绿色；再 `npm view yq-skills version --registry=https://registry.npmjs.org` 确认上线。

如果仓库暂时是 private，请去掉 `--provenance` 或先把仓库设为 public；本仓库当前是 public。

---

## 2. 日常更新：从改内容到用户能检测到

假设要改 PPT 技能里的一个参考文档。

### 第 1 步：只改内容

- PRD 技能在 `skills/yq-prd-pro/`，入口 `SKILL.md`，模块在 `modules/`。
- PPT 技能在 `skills/yq-ppt-pro/`，入口 `SKILL.md`，文档在 `references/`，模板在 `templates/`，脚本在 `scripts/`。

改内容的约束：

- **不要**改 `yq-skills` CLI 的读取约定：每个 `SKILL.md` 顶部必须有
  ```yaml
  metadata:
    version: "1.3.1"
  ```
  版本号由脚本改，不手改也行。
- 不要在 skill 里写死另一个 skill 的旧版本号；引用更新命令统一写 `npx -y yq-skills@latest check --json` 与 `npx -y yq-skills@latest update`（有测试校验这两个字符串存在）。
- 两份 `SKILL.md` 的第一个二级标题必须是 `## 调用前自检：先确认自己是最新版（最高优先级）`；块内必须保留 `check --json`、对当前技能名的 `update`、`updateAvailable`/`locations` 判断、更新后重新加载、失败后继续、不要传 `--target`、不要传 `--force`、一次请求只自检一轮（`test/registry.test.mjs` 会校验）。不要把它移进文末的「版本与更新」手动入口。
- **隐私**：不要把真实公司/项目敏感数据、内部地址、真实人名、未公开数字写进 skill 的案例或模板；用 `地市A`、`指标 A`、`KPI-1` 这类占位。内部原版案例只放 `private/`（`.gitignore` 忽略、npm `files` 不含），绝不进 Git 历史。

### 第 2 步：升版本（必须）

规则：**技能内容变了，就升技能版本；只要准备发 npm，就必须升包版本。** `check` 判断是否要更新看的是 `metadata.version`，若只改内容不升 skill 版本，用户执行 `update` 会得到 `up-to-date`，不会拿到新内容。

```bash
# 改一个技能（patch / minor / major 或精确 x.y.z）
npm run bump -- yq-ppt-pro patch --note "补充某类图表的反例"

# 仅改文档/CLI/打包内容，两个 skill 不变
npm run bump -- package patch --note "维护手册与打包脚本"

# 两个技能都要动：分别执行，每次都会推进包版本；取最后一次的包版本作为发布版本即可
npm run bump -- yq-prd-pro patch --note "..."
npm run bump -- yq-ppt-pro minor --note "..."
```

`bump` 自动完成：

1. 改对应 `skills/<name>/SKILL.md` 的 `metadata.version`（要求当前 SKILL.md 与 `registry.json` 一致，否则报错，不写）；
2. 改对应技能 `README.md` 标题/版本行（存在时）；
3. 改 `package.json` 的 `version`（每次 patch +1）与 `yqSkills[name]`；
4. 改 `registry.json` 的 `version` 与对应技能版本；
5. 在 `CHANGELOG.md` 顶部插入本次条目（带 `--note` 说明）；
6. 执行 `validateBundled` 一致性校验。

它**不会**自动 `git commit/tag/push/publish`——这些由你检查后执行。

如果你不喜欢脚本插入的 CHANGELOG 排版，可手动整理顶部条目（保持 `## [包版本] - 日期` 格式即可），不影响检测逻辑。

### 第 3 步：本地验证

```bash
npm test                                   # 所有单元测试（应全部 pass）
npm pack --dry-run                         # 查看将发布哪些文件：不能出现 private/、test/、__pycache__/、.pyc
node bin/yq-skills.js list                 # 包内两个技能与版本
node bin/yq-skills.js check --offline      # 当前本机安装与包内版本对比
```

**本地端到端演练**（强烈建议，特别是新增版本/改 CLI 后）：

```bash
# 用本地目录当“远端”，安装到临时 target
node bin/yq-skills.js update --from . --target /tmp/yq-skills-target --force --json

# 模拟再装旧版/改一次版本后检查：
node bin/yq-skills.js check --offline --target /tmp/yq-skills-target --json
# 若要用真实 npm 的更新检测，需要先 npm publish；本地演练只能证明安装与版本比较逻辑。
```

> `update --from .` 不联网、不校验 npm 完整性；最终线上行为由 `check`（读 npm `latest` 元数据）+ `update`（下 tarball、校验 `dist.integrity`）完成。

### 第 4 步：提交、打标签、推送，然后发布

```bash
git diff --stat
git status
git add -A
git commit -m "release: yq-ppt-pro 1.3.2"
git tag v1.0.1
git push origin main --follow-tags

# 当前实际发布方式：本机手动发布
npm publish --access public --registry=https://registry.npmjs.org
```

- tag 格式固定 `v<package.json.version>`（例如包 `1.0.1` → `v1.0.1`）。
- `--follow-tags` 会推送附注标签；普通轻量标签可用 `git push origin v1.0.1`。
- 发布前确认 `npm whoami --registry=https://registry.npmjs.org` 是 `yqing0123`。发布命令不要省 `--registry`（默认源是镜像）。
- **当前 Actions 未启用**，推 tag 后要执行上面的 `npm publish`。以后若启用了 Actions，就改为等 Actions 自动发布，不要重复手动发布。
- 提交前若忘记 bump，tag 校验/`npm test` 会失败，不会发出错版本。

### 第 5 步：确认线上，再告诉使用者

```bash
npm view yq-skills version dist.integrity --registry=https://registry.npmjs.org
npm view yq-skills yqSkills --registry=https://registry.npmjs.org
curl -s https://registry.npmjs.org/yq-skills/latest | node -e "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{const m=JSON.parse(s);console.log(m.version,m.yqSkills,m.dist.tarball)})"
```

应看到 `version` 为新包版本、`yqSkills` 里两个技能为新版本、`dist.integrity` 存在。npm 页面与 `npx` 可能有短暂缓存，等 1–2 分钟。

然后使用者侧：

```bash
npx -y yq-skills@latest check --json   # updateAvailable: true
npx -y yq-skills@latest update         # 拉取、校验、备份并替换
```

**发布本身不会“推送通知”给用户，也没有后台常驻进程。** 从带「调用前自检」的版本起，用户下次调用任一 yq 技能时，Agent 会先 `check` → 发现新版自动 `update` → 重新读取技能后继续处理请求。这是 SKILL 指令级的自动，前提是 Agent 遵守技能规则，不是强制钩子。

**每个用户需要一次手动引导**：发布前已装版本没有自检段，不会自举；仍需手动执行一次下面的命令。每次发版仍建议在发布渠道提示一次：

```text
YQ Skills 更新了：npx -y yq-skills@latest update
```

这条命令自身就会先取最新包，不需要用户改版本号。执行过一次并装到带自检的新版后，后续发版用户无需每次手动升级。

---

## 3. 版本号怎么选

- **skill 版本** 是内容契约：新增一大块能力/模块 → minor；小修措辞、案例、错别字、单一参考补充 → patch；破坏性调整入口/流程 → major。
- **包版本** 是 npm 发布记录，`bump` 固定 +patch；即使只改了一个 skill 的错别字，包也会向前走一位。不要手工 `npm version` 绕过 `bump`（否则 `yqSkills`/`registry.json` 会不同步，`npm test` 会报错）。
- 已发布版本**不可覆盖**。如果发现刚发的版本有错：改代码，再 bump 一次发下一个 patch；npm 对刚发布的包有 unpublish 窗口限制，不要依赖 unpublish。想让有问题的版本尽快停止被推荐，用：
  ```bash
  npm deprecate yq-skills@1.0.1 "该版本存在 X 问题，请升级到 1.0.2"
  ```
  然后发修复版。`@latest` 指向最新发布版本，用户执行 `npx -y yq-skills@latest` 会拿到修复版。

## 4. 发布前检查清单

- [ ] `skills/` 改动没带入真实敏感数据（看 `git diff`；必要时搜公司名/人名/金额等）。
- [ ] `npm run bump -- ...` 已执行，`package.json`、`registry.json`、`SKILL.md`、`CHANGELOG.md` 同步。
- [ ] 两份 `SKILL.md` 的第一个二级标题仍是「调用前自检」，自检块包含更新、重载与失败降级规则。
- [ ] `npm test` 全绿。
- [ ] `npm pack --dry-run` 文件列表中没有 `private/`、`test/`、`__pycache__/`/`.pyc`、`.env` 等。
- [ ] 本地 `update --from . --target /tmp/... --force` 演练通过。
- [ ] 提交、打 `v<package version>` 标签并推送。
- [ ] 本机 `npm publish --access public --registry=https://registry.npmjs.org` 成功（当前默认）；若以后启用 Actions，则等 Actions 绿色。
- [ ] 线上 `latest` 的 `yqSkills` 带新 skill 版本、`dist.integrity` 非空。
- [ ] 在旧版本机器上跑 `npx -y yq-skills@latest check` 能看到 `updateAvailable: true`，再 `update` 后 `check` 显示已最新。
- [ ] 发一条更新提示（带 `npx -y yq-skills@latest update`）。

## 5. 常见维护问题

**`npm test` 报 registry/ SKILL.md 版本不一致**：说明手工改了版本号却漏改一处。运行 `npm run bump -- <skill> patch` 之前必须先让 `registry.json` 与 SKILL.md 一致；最简单的修复是手动把两处改成相同版本后重跑。若是 `registry.version != package.json version`，同步两个 `version`。

**`npm publish` 报 403 / 需要 2FA / 404**：先确认命令带了 `--registry=https://registry.npmjs.org`（本机默认源是 npmmirror 镜像，不能发布）；再确认 `npm whoami --registry=https://registry.npmjs.org` 是 `yqing0123`、该账号对 `yq-skills` 有写权限、按提示在浏览器确认或输入 OTP。CI 需要在 token 上允许绕过 2FA。

**`npm publish` 报 403 名字被占**：`npm view yq-skills` 查看是否已被别人发布；只能换名字（scope 或新名字），代码里 `PACKAGE_NAME`、文档命令、工作流里的包名都要同步；这属于一次性迁移，之前的 `yq-skills` 不再使用。

**Actions 报 `Tag vX does not match package.json Y`**：忘了 bump 或 tag 打错。删除该 tag 重新打：
```bash
git tag -d vX
git push origin :refs/tags/vX
git tag vY
git push origin vY
```
已成功发布过的版本不要重打/重发。

**要改 CLI 行为**：`src/*.js` 都有对应 `test/*.test.mjs`。改完至少 `npm test`；涉及 CLI 输出的再手动跑一遍 `--help`、`list`、`check --offline --json`、`update --from .`。skill 安装与更新测试使用临时目录，不会碰你的真实 `~/.dsh`、`~/.codex`。

**回滚某次用户侧更新**：CLI 每次覆盖都把旧目录放在 `<target根>/.yq-skills-backups/`，用户可手工 `mv` 回去（见 USER-GUIDE 第 7 节）。npm 端不要企图回滚已发布版本，发新 patch 并 deprecate 问题版本。

## 6. 工作流文件在哪

- `docs/actions-publish.yml`：**尚未启用**的 Actions 工作流模板（tag 触发 → `npm ci` → `npm test` → 校验 tag ↔ `package.json` → `npm publish --access public --provenance`）。启用时复制为 `.github/workflows/publish.yml`，并配置 1.3 的 `NPM_TOKEN`。
- 当前 GitHub 凭据无 `workflow` 权限，无法通过 git 推送 `.github/workflows/`。可在 GitHub 网页新建 `.github/workflows/publish.yml` 并粘贴模板，或在具备 `workflow` 权限的凭据下推送。
- 启用 Actions 后，确认 GitHub 仓库 Settings → Actions → General 允许 Actions；默认是允许的。
- 如果使用免费私有仓库/受限账号无法用 `--provenance`，把该 flag 去掉、并把 `permissions` 的 `id-token` 去掉即可，功能不受影响。

## 7. 本仓库文件职责

| 路径 | 作用 |
| --- | --- |
| `skills/` | 真正给 AI 读的 skill 内容；两个子目录各自保留原结构 |
| `bin/yq-skills.js`、`src/` | CLI：`list` / `check` / `update` |
| `registry.json` | 随包技能版本清单；`check --offline` 与校验用 |
| `package.json` 的 `yqSkills` | 发布到 npm 后作为 `latest` 元数据里的技能版本表，在线 `check` 的唯一事实源 |
| `scripts/bump.mjs` | 版本同步与 CHANGELOG 条目 |
| `test/` | `node:test` 单元测试（不发布到 npm） |
| `docs/` | 用户/维护者/开发史文档 |
| `private/` | 本地内部资料备份（不提交、不发布） |
