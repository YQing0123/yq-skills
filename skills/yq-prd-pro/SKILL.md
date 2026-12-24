---
name: yq-prd-pro
description: Build or review product requirements as decision-ready, evidence-linked document content with a reusable hierarchy, role journeys, interface mapping, acceptance criteria, and explicit open decisions.
metadata:
  short-description: Reusable PRD review content and document directory structures
  version: "1.0.5"
---

# YQ Prd Pro

YQ Prd Pro is a personal bundle of reusable product-review modules. Keep this skill as the stable entrypoint; add a focused module under `modules/` when a repeatable review method is established.

For a requirements or iteration review, read [the PRD review module](modules/prd-review/SKILL.md). It defines how to analyze evidence and produce renderer-neutral content plus a navigable directory manifest. It does not prescribe screen layout, CSS, HTML, component choice, or visual placement. A shared document component owns rendering.

For collecting a logged-in website's menus, page states, and safe form-step examples as sanitized static HTML saved locally, read [the web state archive module](modules/web-state-archive/SKILL.md). It attaches to an agent-controllable browser session and uses the separately installed `browser-state-html-archive` skill as its capture engine. This module ends after the local archive is verified; importing or processing the HTML is handled by another skill.

When adding modules, keep triggers narrow, preserve existing module names, update this index, and leave project-specific identifiers, credentials, and business records out of the global bundle. Load only the module needed for the current task.

## 版本与更新

- 本技能随 npm 包 `yq-skills` 分发；当前版本见上方 `metadata.version`。
- 用户询问“有没有新版本 / 检查更新 / 升级技能”时，运行：
  `npx -y yq-skills@latest check --json`。
- 若返回的 `updateAvailable` 为 `true`，运行：
  `npx -y yq-skills@latest update yq-prd-pro --target codex`
  （DSH 上把 `--target` 换成 `dsh`；若两个环境都装了，就分别运行，或省略 `--target` 自动更新已检测到的位置）。
- 首次从手工安装 / 旧插件迁移时加 `--force`；CLI 会先备份旧目录。网络失败时如实说明，不要把手上的内置版本当成“已经是最新”。
- 源仓库：https://github.com/YQing0123/yq-skills 。长期修改请改仓库后发布新版本，不要只改安装目录。
