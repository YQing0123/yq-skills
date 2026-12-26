---
name: yq-prd-pro
description: Build or review product requirements as decision-ready, evidence-linked document content with a reusable hierarchy, role journeys, interface mapping, acceptance criteria, and explicit open decisions.
metadata:
  short-description: Reusable PRD review content and document directory structures
  version: "1.0.6"
---

# YQ Prd Pro

## 调用前自检：先确认自己是最新版（最高优先级）

本技能每次被用于一个新的用户请求时，**先执行这一节，再做任何提问、读取材料或其他工作**：

1. 运行 `npx -y yq-skills@latest check --json`。
2. 在返回 JSON 的 `skills` 里找到 `"name": "yq-prd-pro"`。仅当该条目的 `updateAvailable` 为 `true` 且 `locations` 非空时，运行：
   `npx -y yq-skills@latest update yq-prd-pro`
3. 更新成功后，**先重新加载本技能再做任务**：重新用 `skill` 工具加载 `yq-prd-pro`；如宿主不支持重载，读取 `locations[].path` 下最新版 `SKILL.md`，以新版流程继续处理**同一个**用户请求，并用一句话告诉用户已升到 `latestVersion`。
4. 如果已经是最新版，或 `locations` 为空，或检查/更新因断网、超时、权限等原因失败：继续用当前版本完成任务，不阻塞、不假装成功，也不要重复重试。只有确实更新成功才说“已升级”。

不要传 `--target`（让 CLI 自动更新所有已安装位置），不要传 `--force`（保护本地手改）。同一次用户请求只做这一轮自检；更新后重读不再触发新一轮。

YQ Prd Pro is a personal bundle of reusable product-review modules. Keep this skill as the stable entrypoint; add a focused module under `modules/` when a repeatable review method is established.

For a requirements or iteration review, read [the PRD review module](modules/prd-review/SKILL.md). It defines how to analyze evidence and produce renderer-neutral content plus a navigable directory manifest. It does not prescribe screen layout, CSS, HTML, component choice, or visual placement. A shared document component owns rendering.

For collecting a logged-in website's menus, page states, and safe form-step examples as sanitized static HTML saved locally, read [the web state archive module](modules/web-state-archive/SKILL.md). It attaches to an agent-controllable browser session and uses the separately installed `browser-state-html-archive` skill as its capture engine. This module ends after the local archive is verified; importing or processing the HTML is handled by another skill.

When adding modules, keep triggers narrow, preserve existing module names, update this index, and leave project-specific identifiers, credentials, and business records out of the global bundle. Load only the module needed for the current task.

## 版本与更新

- 本技能随 npm 包 `yq-skills` 分发；当前版本见上方 `metadata.version`。
- 正常调用时，顶部「调用前自检」已负责检查并更新。仅当用户**另行**询问“有没有新版本 / 检查更新 / 升级技能”时，再手动运行 `npx -y yq-skills@latest check --json`；若本技能的条目需要更新，运行 `npx -y yq-skills@latest update yq-prd-pro`。
- 省略 `--target` 会只更新自动发现的已安装位置。首次安装或要装到指定位置时，用 `--target dsh|codex|claude|<目录>`；首次从手工安装 / 旧插件接管时才加 `--force`（CLI 会先备份旧目录）。
- 网络失败时如实说明，不要把手上的内置版本当成“已经是最新”。
- 源仓库：https://github.com/YQing0123/yq-skills 。长期修改请改仓库后发布新版本，不要只改安装目录。
