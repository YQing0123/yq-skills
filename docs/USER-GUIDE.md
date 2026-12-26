# YQ Skills 使用者手册

这份手册面向「用 YQ 系列技能做需求评审、做 PPT」的人，只回答三件事：怎么装、怎么更新、出问题怎么办。想改技能内容或发新版，看 [MAINTAINING.md](MAINTAINING.md)。

## 0. 一分钟版

```bash
# 看看本机装没装、要不要更新
npx -y yq-skills@latest check

# 更新（会带动两个 skill；也可只更新一个）
npx -y yq-skills@latest update
npx -y yq-skills@latest update yq-ppt-pro

# 第一次用
npx -y yq-skills@latest update yq-prd-pro --target codex
npx -y yq-skills@latest update yq-ppt-pro --target dsh
```

然后在 AI 会话里说：“用 yq-prd-pro 帮我评审这份需求”或“用 yq-ppt-pro 把这份材料做成PPT”。

> 装好带「调用前自检」的版本之后，每次让 AI 用这两个技能时，AI 会先检查 npm 并自动更新，再处理你的请求。这个机制不会追溯旧版：首次从旧版升级仍要手动 `npx -y yq-skills@latest update` 一次（见第 5 节）。

## 1. 前置条件

- Node.js **18.17 或更新**（需要内置 `fetch`、`AbortSignal.timeout`）；`node --version` 检查。
- 系统自带 `tar`（macOS / Linux 默认都有；Windows 10+ 自带 bsdtar 也可用）。
- 能访问 npm registry 或 npmmirror。首次执行 `npx` 会下载安装包。

不需要 Git、Docker、大模型 API Key；技能本身也不依赖数据库或后端。

## 2. 三个安装位置

| 客户端 | 它从哪里读技能 | CLI 的 `--target` 写法 |
| --- | --- | --- |
| DSH | `~/.dsh/skills/` | `dsh` |
| Codex | `~/.codex/skills/` | `codex` |
| Claude Code | `~/.claude/skills/` | `claude` |
| 任意技能根目录 | 例如 `~/my-skills/` | `~/my-skills`（或绝对路径） |

`--target` 指的是“放 skill 的根目录”，CLI 会在其下创建 `yq-prd-pro/`、`yq-ppt-pro/`。首次安装必须指定目标；`update` 不带 `--target` 时，会自动查找 dsh / codex / claude 三处，**只更新每个位置里已经装好的技能，不会把未安装的技能补装进去**（一个都没装就报错，不会猜位置去写）。

DSH 里安装后，当前正在开的会话可能仍显示旧描述或旧文件：**开一个新会话**，或重启客户端让它重新扫描技能目录。技能文件本身已更新，不需要卸载重装。

## 3. 安装

```bash
# 常规：两个都装到 DSH
npx -y yq-skills@latest update --target dsh

# 只用其中一两个
npx -y yq-skills@latest update yq-ppt-pro --target dsh
npx -y yq-skills@latest update yq-prd-pro --target codex

# 装到自定义目录（例如未来的共享 agent 目录）
npx -y yq-skills@latest update --target ~/agent-skills
```

命令成功时会逐项显示安装位置、版本、以及是否为覆盖旧版。`--json` 可给脚本使用，例如：

```bash
npx -y yq-skills@latest update --target dsh --json
```

退出码：`0` 成功；`1` 有失败项；`2` 参数有误。

## 4. 接管已经手工安装的旧版本

本机的 PRD、PPT 之前在 DSH/Codex 里手工装过。第一次切到 npm 管理时要加 `--force`：

```bash
npx -y yq-skills@latest update yq-prd-pro --target codex --force
npx -y yq-skills@latest update yq-ppt-pro --target dsh --force
```

`--force` 的语义是“允许替换一个不受 CLI 管理或已被手改的目录”。替换前会把旧目录整体改名备份到目标根目录下一层（如 `~/.dsh/skills/.yq-skills-backups/yq-ppt-pro-1.3.0-<时间>/`），并在结果里打印备份路径；若替换失败会把备份改回去。只接管一次即可，之后正常 `update` 不再需要 `--force`。

> 不加 `--force` 时，若目标目录已经存在但没有 `.yq-skills-state.json`，会被判为 `unmanaged` 并跳过；若它带有托管状态但文件哈希与记录不一致（你改过），会被判为 `locally-modified` 并跳过。两种情况都不会覆盖内容。

## 5. 检查更新

### Agent 每次调用时的自动检查

从带「调用前自检」的版本起，两份 `SKILL.md` 顶部要求 Agent 在每次拿到一个新请求时：

1. 先运行 `npx -y yq-skills@latest check --json`；
2. 当前技能 `updateAvailable: true` 且 `locations` 非空时，运行 `npx -y yq-skills@latest update <技能名>`；
3. 更新成功后重新加载新技能（或读新版 `SKILL.md`），再按新版流程继续本次请求；若已是最新，或离线/超时/更新失败，则继续用当前版本，不阻塞，也不谎称已升级。

这是 **SKILL 指令级** 的自动：由读技能的 Agent 执行，不是系统强制钩子。它只对装有这段规则的版本有效；旧版本不会自举，**首次升级要手动运行一次 `npx -y yq-skills@latest update`**。技能里的自检不带 `--target`（只更新已装位置）也不带 `--force`（保护本地手改）。

下面的命令用于手动检查、排查或强制升级。

```bash
npx -y yq-skills@latest check
```

会输出每个技能在每个位置的：已装版本、最新版本、`✓` 已最新 / `↑` 可更新 / `○` 未安装。示例：

```
yq-skills 最新包版本 1.0.0（来源：https://registry.npmjs.org）
  ✓ yq-prd-pro  已装 v1.0.5 / 最新 v1.0.5  ~/.dsh/skills/yq-prd-pro
  ↑ yq-ppt-pro  已装 v1.3.0 / 最新 v1.3.1  ~/.dsh/skills/yq-ppt-pro

有可安装/更新的技能。运行：npx -y yq-skills@latest update
```

`check` 永远退出 0（只要网络与参数正常），手动运行它不会改文件，是否更新看输出或 JSON 里的 `updateAvailable`；技能调用时的自动检查按上面的规则决定是否执行 `update`。

**只看某处：**

```bash
npx -y yq-skills@latest check --target dsh
npx -y yq-skills@latest check --target ~/.dsh/skills
```

**机器可读：**

```bash
npx -y yq-skills@latest check --json
```

关键字段：

| 字段 | 含义 |
| --- | --- |
| `latestPackageVersion` | npm 最新包版本 |
| `latestSource` | 本次读取的源（npmjs 或 npmmirror 或 bundled） |
| `offline` | 是否离线对照 |
| `skills[].name` | 技能名 |
| `skills[].latestVersion` | 最新技能版本 |
| `skills[].installedVersion` | 多个位置中已安装的最高版本（没有则 `null`） |
| `skills[].updateAvailable` | 没装，或任一已安装位置低于最新，都为 `true` |
| `skills[].locations[]` | 每个位置：`displayPath` / `path` / `version` / `updateAvailable` |
| `updateAvailable` | 任意技能需要安装/更新 |
| `updateCommand` | 建议执行的更新命令 |

**离线对照：**

```bash
npx -y yq-skills@latest check --offline
```

不联网，拿本包 `registry.json`（随该 npm 版本发布）当“最新版本”。它只适合验证本机安装是否与当前 CLI 包一致，不能发现 npm 上更新的版本（因为你手上的 CLI 也是旧的）。检测线上更新请用不带 `--offline` 的 `check`。

**使用镜像 / 自定义 registry：**

默认会先试 `https://registry.npmjs.org`，失败后试 `https://registry.npmmirror.com`；包元数据里需要带 `yqSkills` 版本表。若你的网络只能走某个镜像：

```bash
npx -y yq-skills@latest check --registry https://registry.npmmirror.com
```

`--registry` 也可以传完整的 `.../yq-skills/latest` 地址。只传了它时不会回退到另一个源；打错协议（如忘了 `https://`）会报错，不会静默成功。

### 为什么 `npx` 要带 `@latest` 和 `-y`

- `@latest` 让 npx 每次向 registry 问该包的最新版本，这样才能“检测更新”；
- `-y` 跳过首次下载的交互确认，方便放进 AI 工具执行的一行命令。

如果 npx 本地缓存了旧元数据（很少见），可清缓存或在本机直接 `npm view yq-skills version` 检查线上版本。

## 6. 更新

```bash
# 更新所有已发现安装里的所有 YQ 技能
npx -y yq-skills@latest update

# 只更新某个技能（所有已发现位置里若装了它）
npx -y yq-skills@latest update yq-prd-pro

# 更新并按需补装：指定目标后，目标里没有的也会装
npx -y yq-skills@latest update --target dsh
```

更新流程：读 npm `latest` 元数据 → 校验 `dist.integrity`（或 `dist.shasum`）→ 下载 tarball → 解压校验目录结构 → 把新技能复制到临时目录并生成哈希清单 → 原子改名替换（旧目录先备份）。失败时不会留下半截安装目录，临时文件会清掉。

可能出现的结果（JSON 里 `results[].status`）：

- `installed`：已安装/已升级。`replaced: true` 且 `backupPath` 非空表示覆盖了旧版。
- `skipped` + `reason: "up-to-date"`：本机已不低于新版，无事发生。
- `skipped` + `reason: "unmanaged"`：旧目录不是 CLI 安装的（没状态文件）。需要 `--force` 接管。
- `skipped` + `reason: "locally-modified"`：状态文件在但文件被改过；`changed` 列出改过的相对路径。确认要丢掉手改可用 `--force`（会先备份）。
- `failed`：出错，`error` 是原因；整体退出码 1，其余项仍继续尝试。

## 7. 手工回滚

每次覆盖都保留旧版备份，位置在目标根目录的 `.yq-skills-backups/` 下。例如：

```
~/.dsh/skills/.yq-skills-backups/yq-ppt-pro-1.3.0-2026-12-24T02-10-11-123Z/
```

想回滚：

```bash
cd ~/.dsh/skills
mv yq-ppt-pro .yq-skills-backups/failed-1.3.1
mv .yq-skills-backups/yq-ppt-pro-1.3.0-<时间> yq-ppt-pro
```

回滚后该目录的状态文件描述的是旧版本；下次 `check` 会提示可更新，`update` 会再次装上最新版。备份不会自动清理，确认无用后可手动删除。

## 8. 隐私、安全与边界

- CLI 只比较版本、下载并展开 npm 包、读写目标技能目录；**不会执行**技能里的任何命令或脚本，也不会上传本机文件。
- 唯一网络请求是 GET npm `latest` 元数据与 tarball。`npmjs` 失败才回退 `npmmirror`。
- 安装包内置的技能是纯提示词、参考文档、模板与 audit 脚本。`pptx_audit.py` 等脚本只有 AI 在制作 PPT 时才会用到，CLI 不运行它们。
- 若你在安装目录里手改了提示词，CLI 会保护你的修改（跳过）而不是悄悄覆盖；这既是保护，也意味着**想让 npm 新版生效时，需要先决定如何处理本地改动**（`--force` 会备份后覆盖，或手动合并）。
- 版本检测是“拉取式”的：没有常驻进程、没有后台轮询。技能入口已把检查写为调用前第一步，因此 Agent 每次调用两个 yq 技能时会先查一次；此外只有你/AI 手动执行 `check`/`update` 或自建 cron 时才会查。想让团队定时知道，可自行加 cron 执行 `npx -y yq-skills@latest check --json` 并解析 `updateAvailable`。自动检查是 SKILL 指令级的，不保证不受规则约束的客户端会执行。
- 当前 `package.json` 没有声明开源许可证（`UNLICENSED`）。公开仓库可见不等于授权再分发；如要长期公开复用，请维护者选定许可证。

## 9. 常见问题

**Q：`check` 显示没装 / 在我另一个 AI 里却能用？**  
三处标准位置与自定义目录都可能；用 `check --target <你安装的地方>` 检查。手工放在别的目录的，CLI 默认看不见。

**Q：`check` 显示要更新，但 `update` 没动作？**  
看完整输出/`--json`：常见是 `unmanaged` 或 `locally-modified` 被跳过；或你更新的是另一个目标。若某技能装了多份，`check` 会标出每个位置。

**Q：`update yq-ppt-pro --target dsh` 后 DSH 里还是旧内容？**  
技能自检更新成功时会重新加载新版 `SKILL.md` 再继续；如果你手动 `update`，当前会话已载入旧版，需要开新会话，或让 AI 重新读取该技能的 `SKILL.md`。CLI 不会改写已经进入模型上下文的文字。

**Q：npm 没登录可以 `npx` 安装吗？**  
可以。使用者安装公开包只需要网络，不需要 npm 账号。只有发布包的人才需要登录。

**Q：`npm error 404` / `ETARGET`？**  
发布者还没成功发布该版本、包名没发布、或 registry 镜像尚未同步。稍等几分钟，或 `--registry https://registry.npmjs.org` 直连官方进行验证。

**Q：`npx` 报“找不到 tar”/解压失败？**  
确保系统有 `tar`。Windows 10 以上自带；老系统请安装 bsdtar/tar 并加入 PATH。也可尝试关闭安全软件对 `%TEMP%` 的拦截。

**Q：如何卸载？**  
删除对应 `skills/yq-prd-pro` 或 `skills/yq-ppt-pro` 目录即可（CLI 不提供 uninstall，避免误删非托管内容）；不需要动 npm 缓存。手工删前请确认没有本地改动。

**Q：更新会不会改动我的文件？**  
只会动这两个技能目录及同级的 `.yq-skills-backups/`；不会碰你当前工作目录里的任何项目文件。用 `--from <本地目录>` 时可离线安装，行为相同。

## 10. 三行命令的“更新指令”速查

```text
检查更新：npx -y yq-skills@latest check
更新全部：npx -y yq-skills@latest update
更新单个：npx -y yq-skills@latest update yq-ppt-pro
```

把这三行放在你的常用提示词或备忘里即可。技能入口顶部的「调用前自检」会在每次调用时由 Agent 自动执行；文末「版本与更新」段保留给用户另行询问时手动使用。
