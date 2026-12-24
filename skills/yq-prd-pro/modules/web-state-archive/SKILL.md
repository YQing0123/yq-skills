---
name: web-state-archive
description: Capture a logged-in website's menus, pages, dialogs, tabs, and safe wizard states as sanitized static HTML saved locally, with a coverage record; use only for page-state capture and local archiving.
---

# Web state archive module

Use this module only to navigate a logged-in website, capture reachable UI states as sanitized static HTML, and save the HTML plus its capture records in a local folder. Do not import the files into another product or continue into prototype implementation, PRD assembly, or other downstream processing; those tasks belong to other skills.

## Capture method

Use the installed `browser-state-html-archive` skill for browser attachment, menu/state discovery, synthetic field values, static HTML capture, redaction, resume, and regression-tested tooling. Read its `references/workflow.md` before running a capture. The browser archive skill is the implementation dependency. If it is unavailable, use an available browser-control method only when it can preserve the same session and safety boundaries; otherwise report the blocker rather than claiming a capture.

Establish the site URL, requested role or scope, target working directory, and an attached browser session. Reuse the authenticated session in a new tab. Let the user complete login, MFA, CAPTCHA, or recovery when needed; never inspect or export passwords, cookies, browser storage, or tokens.

Discover the actual navigation tree first, then compare automatic discovery with the visible menus. Record each top-level section, page, tab, list page, row-level entry, modal, and safe wizard step. Use a page plan to add SPA-only or hidden navigation that automatic discovery misses. Preserve separate click evidence for same-labeled controls and rows; do not imply that a representative sample covers the remaining rows.

Read-only navigation and explicitly safe form-opening actions may be explored. Fill only necessary fields with clearly synthetic values such as `示例测试数据`, `demo@example.invalid`, or `DEMO-001`. Advance a wizard only when the control is unambiguously a non-final step. Stop before save, submit, confirm, delete, publish, approve, synchronize, pay, export, or any unclear action. If a purported navigation action may write data, stop and record it for review. Never use this module to seed real business records.

## Local archive and verification

Keep the browser engine's raw operation ledger and summary beside the generated HTML. Organize artifacts under the requested scope, usually as `outputs/website-archive-<host>-<date>/<top-level>/<page>__<state>.html`. Preserve meaningful page order and stable state identifiers. Do not merge distinct action paths simply because their screenshots look alike.

Keep the raw operation ledger and summary beside the generated HTML. Before finishing, reconcile the visible menu inventory with the ledger, reconcile the ledger with locally saved HTML files, and inspect skipped/failed states, same-name rows, wizard boundaries, and resource warnings. Check representative snapshots for leaked values, images, file names, resource URLs, and missing styles or media. A script's successful run or automatic-pass flag is not proof of complete coverage. Report the local output folder and captured, skipped, failed, and unverified counts, with blockers recorded in the archive ledger.

Archived HTML has scripts and event handlers removed and is only a static visual record. Stop after the local archive and its capture verification are complete. Importing or uploading the HTML, sharing or publishing it, generating a prototype from it, or creating other documents is outside this module's scope.

## Boundaries

- Keep authentication and browser profile data inside the user's browser session. Do not send production data or credentials to another service.
- The capture engine blocks post-login non-GET requests and stops before final actions, but ambiguous controls and GET endpoints that may change state still require judgment. Do not use automation to bypass permissions.
- Only use an explicitly supplied, safe test fixture for an upload control. No personal or project-default file is selected automatically. Report local file selection separately from server receipt; do not upload or submit it.
- Remove or mask sensitive values before saving snapshots. Redaction is not a guarantee against names, addresses, business IDs, sensitive imagery, or other indirect identifiers; review output locally and keep it private.
- Do not publish, share externally, or transmit the archive unless that action is separately requested.
