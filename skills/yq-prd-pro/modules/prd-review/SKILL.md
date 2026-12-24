---
name: prd-review
description: Produce or audit a cross-functional PRD review that connects scope, workflows, interfaces, evidence, acceptance, and unresolved decisions.
---

# PRD Review module

Use this module when a PRD or iteration proposal needs product, design, engineering, operations, or external-partner review. Work from the supplied PRD and relevant project materials. Preserve approved scope and established terminology.

## Establish the review basis

1. Record the review goal, audience, target release or iteration, constraints, and source materials.
2. Separate verified behavior, proposed changes, assumptions, and questions for another party. Link claims to their evidence; never turn uncertainty into an approved requirement.
3. Define outcomes, exclusions, roles, prerequisites, dependencies, and rollout boundaries. For an existing product, identify what remains in existing data/pages/services and what needs extension or addition.
4. Map journeys from actor trigger through system actions and exchanges to the observable outcome. Include role handoffs, success, failure, timeout, duplicate, and retry paths. Use swimlane or sequence content when multiple parties share responsibility.
5. Map changes to pages, data, APIs/events, permissions, and external capabilities. Distinguish reuse, extension, and addition. Record evidence links beside material mappings.
6. Make acceptance criteria testable. Cover input validation, state transitions, authorization, idempotency, audit/history, and relevant responsive or accessibility behavior when applicable.
7. Keep a decision register with stable ID, question, options/default, impact, owner when known, evidence/next action, and status. Leave unknown answers and owners explicitly unresolved.

## Produce content and directory metadata

Read [the renderer-neutral document structure](references/document-structure.md) when producing a substantial review package. Validate its manifest against [the bundle schema](references/manifest.schema.json). Generate:

- A `manifest.json` containing document IDs, titles, summaries, tags, relationships, source references, order, and a nested directory tree.
- One Markdown or structured-content file for each independently addressable document. Keep headings semantic; the consuming document component may derive its right-side table of contents from them.
- Local resources only when content needs them; reference diagrams as Mermaid source or portable assets without prescribing how they appear on screen.

The skill defines document content and directory hierarchy only. Do not generate a custom three-column layout, HTML shell, CSS, menu behavior, or screen-specific navigation unless separately requested. The document component may render the hierarchy at left, document content in the center, and a derived section outline at right, but that is a renderer choice.

## Review mode

For a read-only audit, report prioritized observations with location, evidence, impact, and recommendation. Separate recommendations from changes actually made. For an implementation task, change only the authorized scope and verify the resulting content package and any explicitly requested renderer.

Diagrams explain exchanges; they do not replace requirements. Their content should identify actors, numbered actions, messages, results, exception handling, and responsibility boundaries. Split a long workflow into navigable stages while retaining a stable overall-process document and links among related requirements, stages, interfaces, and decisions.

Treat release, publish, production API writes, and external communications as separate actions. Perform them only when the user explicitly includes them. Keep private identifiers and credentials out of reusable package content.
