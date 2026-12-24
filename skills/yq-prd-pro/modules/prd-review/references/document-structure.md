# Renderer-neutral review document structure

The PRD review module produces a content package for a shared documentation component. The package records semantic content and directory metadata; it does not choose columns, widths, colors, typography, controls, or responsive layout.

## Directory model

Represent navigation as nested `group` and `document` nodes. Give each node a stable ID, human-readable title, order, and optional summary. A document node references one content file and may include tags, related document IDs, and source reference IDs. Derive breadcrumbs from its ancestors. Use grouping that matches the reviewers' information need; do not encode visual placement into names or IDs.

## Document record

Each independently reviewable document should have:

- a stable `documentId`, title, summary, and content path;
- its place in the directory tree and explicit related documents;
- source references with title, URL or project-relative path, access date/version, and which claim they support;
- semantic Markdown or structured blocks for prose, headings, lists, tables, callouts, code, links, and diagram source;
- stable section anchors where other records link to a particular requirement or decision.

A renderer can derive the right-side contents outline from heading levels and anchors. The skill may provide stable anchors and meaningful heading levels but must not implement or dictate the right-hand panel.

## Suggested review hierarchy

Use only the branches needed for the task. A common arrangement is:

- Business overview and role boundaries
- Current model, target model, and reuse/extend/add analysis
- Page and interaction requirements
- External capability and interface mapping
- End-to-end workflow and stage-specific sequences
- Data ownership, access, history, and audit requirements
- Acceptance and test paths
- Open decisions and evidence register

Cross-link a decision to the requirement, workflow stage, and interface evidence it affects. Keep source facts, proposed platform contracts, assumptions, and unresolved external constraints visibly distinct. Leave unassigned owners and unknown status unresolved rather than fabricating consensus.

## Example package contract

```json
{
  "schemaVersion": "1.0",
  "bundle": {"id": "example-review", "title": "Example review", "language": "zh-CN"},
  "defaultDocumentId": "overview",
  "sources": [{"id": "source-1", "title": "Approved source", "url": "https://example.org", "accessedAt": "YYYY-MM-DD"}],
  "directory": [{"id": "business", "kind": "group", "title": "Business", "order": 1, "children": [{"id": "overview", "kind": "document", "title": "Overview", "documentId": "overview", "order": 1}]}],
  "documents": [{"id": "overview", "path": "docs/overview.md", "summary": "Review basis and outcome", "sourceIds": ["source-1"], "relatedDocumentIds": []}]
}
```
