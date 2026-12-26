#!/usr/bin/env python3
"""YQ PPT Pro - machine-readable outline contract, approval receipt and change impact.

Usage:
  python scripts/outline_contract.py validate outline/outline.json --require-notes
  python scripts/outline_contract.py validate outline/outline.json \
      --approval outline/approval.json --require-approved
  python scripts/outline_contract.py hash outline/full-outline.md
  python scripts/outline_contract.py diff old.json new.json
  python scripts/outline_contract.py diff old.json new.json --fail-on-impact

The Markdown full-outline stays the single human-review source of truth. outline.json
is its machine-readable companion; approval.json is the external confirmation receipt.
Exit codes: 0 = success / no error; 1 = validation errors or (with --fail-on-impact) impact.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

SCHEMA_VERSION = 1
PAGE_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{1,31}$")
TRACE_ID_RE = re.compile(r"^T[0-9]{2,3}$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
LEVELS = {"L0", "L1", "L2", "L3"}
EFFECTS = {f"E{i:02d}" for i in range(1, 13)}
KINDS = {
    "cover", "toc", "agenda", "chapter", "divider", "transition",
    "content", "data", "ending", "backup", "other",
}
APPROVAL_STATUSES = {"confirmed", "authorized_direct"}


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: str | Path) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _issue(level: str, code: str, message: str, path: str = "") -> dict[str, str]:
    out = {"level": level, "code": code, "message": message}
    if path:
        out["path"] = path
    return out


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _check_str(data: dict, key: str, path: str, errors: list[dict[str, str]]) -> None:
    if not _nonempty(data.get(key)):
        errors.append(_issue("error", "MISSING_FIELD", f"`{key}` must be a non-empty string", path))


def validate_contract(
    data: Any,
    *,
    outline_md: str | Path | None = None,
    require_notes: bool = False,
    require_accessibility: bool = False,
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Validate outline.json. Returns (errors, warnings)."""
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    def err(code: str, message: str, path: str = "") -> None:
        errors.append(_issue("error", code, message, path))

    def warn(code: str, message: str, path: str = "") -> None:
        warnings.append(_issue("warning", code, message, path))

    if not isinstance(data, dict):
        err("BAD_ROOT", "outline.json root must be a JSON object")
        return errors, warnings

    if data.get("schema_version") != SCHEMA_VERSION:
        err("BAD_SCHEMA_VERSION", f"schema_version must be {SCHEMA_VERSION}", "schema_version")
    for key in ("project", "version", "outline_path"):
        _check_str(data, key, key, errors)

    digest = data.get("outline_sha256")
    if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
        err("BAD_OUTLINE_HASH", "outline_sha256 must be 64 lowercase hex characters", "outline_sha256")
    elif outline_md is not None:
        try:
            actual = sha256_file(outline_md)
        except OSError as exc:
            err("OUTLINE_UNREADABLE", f"cannot read outline markdown: {exc}", "outline_sha256")
        else:
            if actual != digest:
                err(
                    "OUTLINE_HASH_MISMATCH",
                    f"full-outline.md changed after the contract was frozen (contract {digest[:12]}…, actual {actual[:12]}…); sync both files and re-confirm",
                    "outline_sha256",
                )
    else:
        warn("OUTLINE_HASH_UNVERIFIED", "no outline markdown supplied; hash was not verified")

    tokens = data.get("design_tokens")
    if not isinstance(tokens, dict):
        err("MISSING_DESIGN_TOKENS", "design_tokens must be an object", "design_tokens")
    else:
        fonts = tokens.get("fonts")
        if not isinstance(fonts, dict) or not _nonempty(fonts.get("cjk")) or not _nonempty(fonts.get("latin")):
            err("BAD_FONTS", "design_tokens.fonts requires non-empty cjk and latin", "design_tokens.fonts")
        if not isinstance(tokens.get("colors"), dict) or not tokens.get("colors"):
            err("BAD_COLORS", "design_tokens.colors must be a non-empty object", "design_tokens.colors")
        sizes = tokens.get("font_sizes")
        if not isinstance(sizes, dict) or not sizes:
            err("BAD_FONT_SIZES", "design_tokens.font_sizes must be a non-empty object", "design_tokens.font_sizes")
        elif any(not isinstance(v, (int, float)) or isinstance(v, bool) or v <= 0 for v in sizes.values()):
            err("BAD_FONT_SIZES", "font_sizes values must be positive numbers", "design_tokens.font_sizes")

    slides = data.get("slides")
    if not isinstance(slides, list) or not slides:
        err("MISSING_SLIDES", "slides must be a non-empty array", "slides")
        return errors, warnings

    slide_by_id: dict[str, dict] = {}
    order: list[str] = []
    for i, slide in enumerate(slides):
        base = f"slides[{i}]"
        if not isinstance(slide, dict):
            err("BAD_SLIDE", "each slide must be an object", base)
            continue
        sid = slide.get("id")
        if not isinstance(sid, str) or not PAGE_ID_RE.fullmatch(sid):
            err("BAD_PAGE_ID", "id must be a stable identifier: letter + letters/digits/_/- (2–32 chars)", f"{base}.id")
        elif sid in slide_by_id:
            err("DUPLICATE_PAGE_ID", f"duplicate slide id `{sid}`", f"{base}.id")
        else:
            slide_by_id[sid] = slide
            order.append(sid)

        for key in ("section", "title", "claim", "page_task"):
            _check_str(slide, key, f"{base}.{key}", errors)

        kind = slide.get("kind")
        if kind not in KINDS:
            err("BAD_KIND", f"kind must be one of {sorted(KINDS)}", f"{base}.kind")

        hidden = slide.get("hidden", False)
        if not isinstance(hidden, bool):
            err("BAD_HIDDEN", "hidden must be boolean when present", f"{base}.hidden")

        expr = slide.get("expression")
        if not isinstance(expr, dict):
            err("BAD_EXPRESSION", "expression must be an object", f"{base}.expression")
        else:
            for key in ("form", "diagram", "why_this"):
                _check_str(expr, key, f"{base}.expression.{key}", errors)

        visual = slide.get("visual")
        if not isinstance(visual, dict):
            err("BAD_VISUAL", "visual must be an object", f"{base}.visual")
        else:
            if visual.get("level") not in LEVELS:
                err("BAD_LEVEL", "visual.level must be L0, L1, L2 or L3", f"{base}.visual.level")
            _check_str(visual, "hero", f"{base}.visual.hero", errors)
            effects = visual.get("effects")
            if not isinstance(effects, list) or any(e not in EFFECTS for e in effects):
                err("BAD_EFFECTS", "visual.effects must be an array of E01–E12", f"{base}.visual.effects")
            elif len(set(effects)) != len(effects):
                err("DUPLICATE_EFFECTS", "visual.effects must not repeat a code", f"{base}.visual.effects")
            forbidden = visual.get("forbidden")
            if forbidden is not None and (
                not isinstance(forbidden, list) or any(e not in EFFECTS for e in forbidden)
            ):
                err("BAD_FORBIDDEN", "visual.forbidden must be an array of E01–E12", f"{base}.visual.forbidden")

        for key in ("trace_ids", "refs"):
            value = slide.get(key)
            if not isinstance(value, list) or any(not isinstance(x, str) for x in value):
                errors.append(_issue("error", "BAD_LINK_LIST", f"{key} must be an array of strings", f"{base}.{key}"))
            elif len(set(value)) != len(value):
                errors.append(_issue("error", "DUPLICATE_LINK", f"{key} must not repeat an id", f"{base}.{key}"))

        notes = slide.get("notes")
        if not isinstance(notes, str):
            err("MISSING_NOTES", "notes must be a string (use an empty string only for a hidden page before notes are written)", f"{base}.notes")
        elif not notes.strip() and not hidden and require_notes:
            err("MISSING_NOTES", "visible page needs speaker notes when --require-notes is used", f"{base}.notes")
        elif not notes.strip() and not hidden:
            warn("EMPTY_NOTES", "visible page has no speaker notes yet", f"{base}.notes")

        # Optional build-verification contracts. These small, explicit lists let
        # verify_outline_build.py check that the rendered deck actually carries the
        # key numbers and diagram node labels the outline promised.
        for key in ("required_numbers", "required_labels"):
            if key not in slide:
                continue
            value = slide.get(key)
            if (
                not isinstance(value, list)
                or any(not isinstance(x, str) or not x.strip() for x in value)
            ):
                err("BAD_REQUIRED_LIST", f"{key} must be an array of non-empty strings", f"{base}.{key}")
            elif len(set(value)) != len(value):
                err("DUPLICATE_REQUIRED_ITEM", f"{key} must not repeat an item", f"{base}.{key}")

        # Optional accessibility contract. It is plain metadata: shape names come from
        # the build; the verifier compares the actual PPTX order and alt text against it.
        accessibility = slide.get("accessibility")
        if accessibility is None:
            if require_accessibility and not hidden:
                err(
                    "ACCESSIBILITY_MISSING",
                    "visible slide needs accessibility.reading_order when --require-accessibility is used",
                    f"{base}.accessibility",
                )
        elif not isinstance(accessibility, dict):
            err("BAD_ACCESSIBILITY", "accessibility must be an object", f"{base}.accessibility")
        else:
            reading_order = accessibility.get("reading_order")
            if reading_order is not None:
                if (
                    not isinstance(reading_order, list)
                    or any(not isinstance(x, str) or not x.strip() for x in reading_order)
                ):
                    err(
                        "BAD_READING_ORDER",
                        "accessibility.reading_order must be an array of non-empty shape names",
                        f"{base}.accessibility.reading_order",
                    )
                elif len(set(reading_order)) != len(reading_order):
                    err(
                        "DUPLICATE_READING_ORDER",
                        "accessibility.reading_order must not repeat a shape name",
                        f"{base}.accessibility.reading_order",
                    )
            if require_accessibility and not hidden and (
                not isinstance(reading_order, list) or not reading_order
            ):
                err(
                    "READING_ORDER_REQUIRED",
                    "visible slide needs a non-empty accessibility.reading_order when --require-accessibility is used",
                    f"{base}.accessibility.reading_order",
                )

            alt_text = accessibility.get("alt_text")
            if alt_text is not None:
                if not isinstance(alt_text, dict):
                    err("BAD_ALT_TEXT", "accessibility.alt_text must be an object", f"{base}.accessibility.alt_text")
                else:
                    for shape_name, description in alt_text.items():
                        if not isinstance(shape_name, str) or not shape_name.strip():
                            err(
                                "BAD_ALT_TEXT",
                                "accessibility.alt_text keys must be non-empty shape names",
                                f"{base}.accessibility.alt_text",
                            )
                        if not isinstance(description, str) or not description.strip():
                            err(
                                "BAD_ALT_TEXT",
                                f"alt text for {shape_name!r} must be a non-empty string",
                                f"{base}.accessibility.alt_text",
                            )
                    if isinstance(reading_order, list):
                        outside = [name for name in alt_text if name not in reading_order]
                        if outside:
                            err(
                                "ALT_TEXT_NOT_IN_READING_ORDER",
                                f"alt_text shape names should also appear in reading_order: {outside}",
                                f"{base}.accessibility.alt_text",
                            )

            decorative = accessibility.get("decorative")
            if decorative is not None:
                if (
                    not isinstance(decorative, list)
                    or any(not isinstance(x, str) or not x.strip() for x in decorative)
                ):
                    err(
                        "BAD_DECORATIVE",
                        "accessibility.decorative must be an array of non-empty shape names",
                        f"{base}.accessibility.decorative",
                    )
                elif isinstance(reading_order, list) and set(decorative) & set(reading_order):
                    err(
                        "DECORATIVE_IN_READING_ORDER",
                        "decorative shapes must not also be listed in reading_order",
                        f"{base}.accessibility.decorative",
                    )

    # Ref integrity.
    for sid, slide in slide_by_id.items():
        refs = slide.get("refs")
        if isinstance(refs, list):
            for ref in refs:
                if not isinstance(ref, str):
                    continue
                if ref == sid:
                    err("SELF_REF", f"{sid} references itself", f"slides[{sid}].refs")
                elif ref not in slide_by_id:
                    err("UNKNOWN_REF", f"{sid} references unknown page `{ref}`", f"slides[{sid}].refs")

    # Trace integrity (both directions).
    trace = data.get("trace")
    trace_by_id: dict[str, dict] = {}
    if not isinstance(trace, list):
        err("MISSING_TRACE", "trace must be an array (may be empty)", "trace")
    else:
        for i, item in enumerate(trace):
            base = f"trace[{i}]"
            if not isinstance(item, dict):
                err("BAD_TRACE_ITEM", "trace item must be an object", base)
                continue
            tid = item.get("id")
            if not isinstance(tid, str) or not TRACE_ID_RE.fullmatch(tid):
                err("BAD_TRACE_ID", "trace id must look like T01", f"{base}.id")
                continue
            if tid in trace_by_id:
                err("DUPLICATE_TRACE_ID", f"duplicate trace id `{tid}`", f"{base}.id")
                continue
            trace_by_id[tid] = item
            for key in ("claim", "source"):
                _check_str(item, key, f"{base}.{key}", errors)
            sids = item.get("slide_ids")
            if not isinstance(sids, list) or any(not isinstance(x, str) for x in sids):
                err("BAD_TRACE_SLIDES", "trace.slide_ids must be an array of page ids", f"{base}.slide_ids")
                continue
            for sid in sids:
                if sid not in slide_by_id:
                    err("UNKNOWN_TRACE_SLIDE", f"trace {tid} references unknown page `{sid}`", f"{base}.slide_ids")
                elif tid not in (slide_by_id[sid].get("trace_ids") or []):
                    err("TRACE_LINK_MISMATCH", f"slide {sid} must also list {tid} in trace_ids", f"{base}.slide_ids")

    for sid, slide in slide_by_id.items():
        for tid in slide.get("trace_ids") or []:
            if not isinstance(tid, str):
                continue
            if tid not in trace_by_id:
                err("UNKNOWN_TRACE", f"{sid} lists unknown trace id `{tid}`", f"slides[{sid}].trace_ids")

    visible = [s for s in slide_by_id.values() if not s.get("hidden", False)]
    if visible:
        l3 = sum(1 for s in visible if isinstance(s.get("visual"), dict) and s["visual"].get("level") == "L3")
        if l3 / len(visible) > 0.35:
            warn("L3_BUDGET", f"L3 pages are {l3}/{len(visible)} ({l3 / len(visible):.0%}); keep them at or below 25–35% of the deck", "slides")

    return errors, warnings


def validate_approval(
    approval: Any,
    *,
    outline_md: str | Path,
    contract: dict,
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    def err(code: str, message: str, path: str = "") -> None:
        errors.append(_issue("error", code, message, path))

    if not isinstance(approval, dict):
        err("BAD_APPROVAL_ROOT", "approval receipt must be a JSON object")
        return errors, warnings

    if approval.get("schema_version") != SCHEMA_VERSION:
        err("BAD_APPROVAL_VERSION", "approval schema_version must be 1", "schema_version")
    for key in ("outline_path", "outline_version", "confirmed_by", "confirmed_at", "evidence"):
        if not _nonempty(approval.get(key)):
            err("MISSING_APPROVAL_FIELD", f"`{key}` must be a non-empty string", key)
    if approval.get("status") not in APPROVAL_STATUSES:
        err("BAD_APPROVAL_STATUS", "status must be confirmed or authorized_direct", "status")
    elif approval.get("status") == "authorized_direct" and not _nonempty(approval.get("authorized_scope")):
        err("MISSING_AUTHORIZED_SCOPE", "authorized_direct needs authorized_scope recording exactly what the user authorized", "authorized_scope")

    if approval.get("outline_version") != contract.get("version"):
        err("APPROVAL_VERSION_MISMATCH", f"receipt version {approval.get('outline_version')!r} != contract version {contract.get('version')!r}", "outline_version")

    digest = approval.get("outline_sha256")
    actual = None
    try:
        actual = sha256_file(outline_md)
    except OSError as exc:
        err("OUTLINE_UNREADABLE", f"cannot read outline markdown: {exc}", "outline_md")
    if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
        err("BAD_APPROVAL_HASH", "outline_sha256 must be 64 lowercase hex characters", "outline_sha256")
    elif actual is not None and actual != digest:
        err("APPROVAL_OUTLINE_CHANGED", "outline changed after approval: the receipt hash no longer matches; show the changed outline and get confirmation again", "outline_sha256")
    if actual is not None and isinstance(contract.get("outline_sha256"), str) and actual != contract["outline_sha256"]:
        err(
            "CONTRACT_OUTLINE_HASH_MISMATCH",
            "outline.json's outline_sha256 does not match the current full-outline.md; "
            "sync the contract and the markdown, then reconfirm",
            "outline_sha256",
        )

    return errors, warnings


def _diff_fields(old: Any, new: Any, path: str = "") -> list[str]:
    out: list[str] = []
    if type(old) is not type(new):
        return [path or "<root>"]
    if isinstance(old, dict):
        for key in sorted(set(old) | set(new)):
            sub = f"{path}.{key}" if path else key
            if key not in old or key not in new:
                out.append(sub)
            else:
                out.extend(_diff_fields(old[key], new[key], sub))
    elif isinstance(old, list):
        if old != new:
            # A list change is reported as one field. This avoids dozens of index paths
            # for a changed refs/effects list while preserving which field changed.
            out.append(path or "<root>")
    elif old != new:
        out.append(path or "<root>")
    return out


def compute_impact(old: dict, new: dict) -> dict:
    """Return slide-level diff plus pages that must be revisited after a change.

    The impact list is intentionally a review checklist, not a claim that every listed
    page's content must be rewritten. Reasons tell the agent why each page is listed.
    """
    old_slides = {s["id"]: s for s in old.get("slides", []) if isinstance(s, dict) and "id" in s}
    new_slides = {s["id"]: s for s in new.get("slides", []) if isinstance(s, dict) and "id" in s}
    old_order = [s.get("id") for s in old.get("slides", []) if isinstance(s, dict)]
    new_order = [s.get("id") for s in new.get("slides", []) if isinstance(s, dict)]

    added = [i for i in new_order if i not in old_slides]
    removed = [i for i in old_order if i not in new_slides]
    common_old = [i for i in old_order if i in new_slides]
    common_new = [i for i in new_order if i in old_slides]
    order_changed = common_old != common_new
    changed: list[dict] = []
    for sid in common_new:
        fields = _diff_fields(old_slides[sid], new_slides[sid])
        if fields:
            changed.append({"id": sid, "fields": fields})

    direct = set(added) | set(removed) | {c["id"] for c in changed}
    reasons: dict[str, list[str]] = defaultdict(list)

    for sid in added:
        reasons[sid].append("added")
    for sid in removed:
        reasons[sid].append("removed")
    for c in changed:
        reasons[c["id"]].append("changed: " + ", ".join(c["fields"]))

    structural_fields = {"title", "kind", "section", "hidden", "expression.form", "expression.diagram"}
    structural = bool(added or removed or order_changed) or any(
        structural_fields.intersection(c["fields"]) or any(f.startswith("expression") for f in c["fields"])
        for c in changed
    )

    if order_changed:
        for sid in common_old:
            if old_order.index(sid) != new_order.index(sid):
                reasons[sid].append("page order changed")

    # Incoming references and shifted reference positions.
    old_pos = {sid: i + 1 for i, sid in enumerate(old_order)}
    new_pos = {sid: i + 1 for i, sid in enumerate(new_order)}
    for mapping in (old_slides, new_slides):
        for sid, slide in mapping.items():
            for ref in slide.get("refs", []) or []:
                if ref in direct and ref != sid:
                    reasons[sid].append(f"references {ref}, which was added/removed/changed")
    for sid, slide in new_slides.items():
        for ref in slide.get("refs", []) or []:
            if ref in old_pos and ref in new_pos and old_pos[ref] != new_pos[ref]:
                reasons[sid].append(f"page number of {ref} shifted {old_pos[ref]} -> {new_pos[ref]}")

    # Trace links: if a claim/source changes, every page that uses it is in scope.
    def _trace_map(d: dict) -> dict[str, dict]:
        return {t["id"]: t for t in d.get("trace", []) if isinstance(t, dict) and "id" in t}

    old_trace, new_trace = _trace_map(old), _trace_map(new)
    trace_changed: list[dict] = []
    for tid in sorted(set(old_trace) | set(new_trace)):
        if tid not in old_trace:
            trace_changed.append({"id": tid, "change": "added"})
        elif tid not in new_trace:
            trace_changed.append({"id": tid, "change": "removed"})
        else:
            fields = _diff_fields(old_trace[tid], new_trace[tid])
            if fields:
                trace_changed.append({"id": tid, "fields": fields})
    for item in trace_changed:
        for mapping in (old_slides, new_slides):
            for sid, slide in mapping.items():
                if item["id"] in (slide.get("trace_ids") or []):
                    reasons[sid].append(f"linked trace {item['id']} changed")

    # TOC/agenda pages always depend on page titles, page count and page order.
    if direct:
        for sid, slide in new_slides.items():
            if slide.get("kind") in ("toc", "agenda"):
                reasons[sid].append("TOC/agenda must match the new page list/titles/order")

    # Structural edits can change chapter dividers, transitions, headers, page numbers
    # and summary lines throughout the same section. Include same-section candidates.
    if structural and direct:
        for sid, new_slide in new_slides.items():
            if sid in direct:
                continue
            old_slide = old_slides.get(sid, {})
            for seed in direct:
                sections = {
                    old_slides.get(seed, {}).get("section"),
                    new_slides.get(seed, {}).get("section"),
                }
                sections.discard(None)
                if sections and (
                    new_slide.get("section") in sections or old_slide.get("section") in sections
                ):
                    reasons[sid].append(f"same section as changed page {seed}")
                    break

    # Order is new deck order first, followed by removed pages (in old order).
    ordered = [sid for sid in new_order if sid in reasons]
    ordered += [sid for sid in old_order if sid in reasons and sid not in new_slides]
    affected = [{"id": sid, "reasons": list(dict.fromkeys(reasons[sid]))} for sid in ordered]

    report = {
        "old_version": old.get("version"),
        "new_version": new.get("version"),
        "added": added,
        "removed": removed,
        "order_changed": order_changed,
        "changed": changed,
        "trace_changed": trace_changed,
        "affected": affected,
        "impacted_any": bool(affected),
    }
    if old.get("version") == new.get("version") and (added or removed or changed or trace_changed or order_changed):
        report["warning"] = "content changed but version stayed the same; bump the outline version"
    return report


def _resolve_outline_md(contract_path: str | Path, data: dict) -> Path | None:
    rel = data.get("outline_path") if isinstance(data, dict) else None
    p = Path(contract_path).resolve()
    candidates: list[Path] = []
    if isinstance(rel, str) and rel:
        candidates.extend([Path.cwd() / rel, p.parent / rel, p.parent.parent / rel])
    candidates.append(p.parent / "full-outline.md")
    seen = set()
    for cand in candidates:
        if str(cand) in seen:
            continue
        seen.add(str(cand))
        if cand.is_file():
            return cand
    return None


def _print_issues(errors: Iterable[dict], warnings: Iterable[dict]) -> None:
    for item in errors:
        print(f"ERROR {item.get('code')}: {item.get('message')}" + (f" [{item['path']}]" if item.get("path") else ""))
    for item in warnings:
        print(f"WARN  {item.get('code')}: {item.get('message')}" + (f" [{item['path']}]" if item.get("path") else ""))


def _print_diff(report: dict) -> None:
    print(f"version: {report.get('old_version')} -> {report.get('new_version')}")
    if report.get("warning"):
        print("WARN " + report["warning"])
    if report.get("added"):
        print("added:   " + ", ".join(report["added"]))
    if report.get("removed"):
        print("removed: " + ", ".join(report["removed"]))
    if report.get("order_changed"):
        print("order:   changed (page numbers may shift; update TOC / in-text references)")
    for c in report.get("changed", []):
        print(f"changed: {c['id']} ({', '.join(c['fields'])})")
    for t in report.get("trace_changed", []):
        print(f"trace:   {t['id']} {t.get('change') or '(changed: ' + ', '.join(t.get('fields', [])) + ')'}")
    if report.get("affected"):
        print(f"\nMUST REVISIT ({len(report['affected'])} page(s)):")
        for item in report["affected"]:
            print(f"- {item['id']}: " + "; ".join(item["reasons"]))
        print("Update the referenced pages, re-validate the new contract, then get the changed outline confirmed again.")
    else:
        print("No slide-level impact detected.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="YQ PPT Pro outline contract tools")
    sub = parser.add_subparsers(dest="command", required=True)

    pv = sub.add_parser("validate", help="validate outline.json (+ optional approval receipt)")
    pv.add_argument("contract")
    pv.add_argument("--outline-md", help="path to full-outline.md (otherwise auto-resolve from outline_path)")
    pv.add_argument("--approval", help="path to approval.json; validated when supplied")
    pv.add_argument("--require-approved", action="store_true", help="fail unless a valid approval receipt is supplied")
    pv.add_argument("--require-notes", action="store_true", help="fail when a visible page has empty notes")
    pv.add_argument(
        "--require-accessibility",
        action="store_true",
        help="require accessibility.reading_order on every visible page",
    )
    pv.add_argument("--json", action="store_true")

    pr = sub.add_parser("hash", help="print SHA-256 of a file")
    pr.add_argument("file")

    pd = sub.add_parser("diff", help="diff two contracts and list pages that must be revisited")
    pd.add_argument("old")
    pd.add_argument("new")
    pd.add_argument("--fail-on-impact", action="store_true", help="exit 1 when any page is affected")
    pd.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)

    if args.command == "hash":
        try:
            print(sha256_file(args.file))
        except OSError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        return 0

    if args.command == "validate":
        try:
            data = load_json(args.contract)
        except (OSError, ValueError) as exc:
            print(f"ERROR: cannot read {args.contract}: {exc}", file=sys.stderr)
            return 2
        outline_md: Path | None = Path(args.outline_md) if args.outline_md else _resolve_outline_md(args.contract, data)
        if args.outline_md and not outline_md.is_file():
            errors = [_issue("error", "OUTLINE_UNREADABLE", f"outline markdown not found: {outline_md}", "outline_md")]
            warnings: list[dict] = []
        else:
            errors, warnings = validate_contract(
                data,
                outline_md=outline_md,
                require_notes=args.require_notes,
                require_accessibility=args.require_accessibility,
            )

        if args.approval or args.require_approved:
            if not args.approval:
                errors.append(_issue("error", "APPROVAL_REQUIRED", "--require-approved needs an --approval receipt"))
            elif outline_md is None:
                errors.append(_issue("error", "OUTLINE_UNREADABLE", "approval cannot be checked without outline markdown", "approval"))
            else:
                try:
                    approval = load_json(args.approval)
                except (OSError, ValueError) as exc:
                    errors.append(_issue("error", "APPROVAL_UNREADABLE", f"cannot read approval: {exc}", "approval"))
                else:
                    ae, aw = validate_approval(approval, outline_md=outline_md, contract=data)
                    errors.extend(ae)
                    warnings.extend(aw)

        if args.json:
            print(json.dumps({"ok": not errors, "errors": errors, "warnings": warnings, "contract": args.contract, "outline_md": str(outline_md) if outline_md else None}, ensure_ascii=False, indent=2))
        else:
            _print_issues(errors, warnings)
            print(("OK" if not errors else "FAILED") + f": {len(errors)} error(s), {len(warnings)} warning(s)")
        return 0 if not errors else 1

    if args.command == "diff":
        try:
            old = load_json(args.old)
            new = load_json(args.new)
        except (OSError, ValueError) as exc:
            print(f"ERROR: cannot read contract: {exc}", file=sys.stderr)
            return 2
        report = compute_impact(old, new)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            _print_diff(report)
        if args.fail_on_impact and report.get("impacted_any"):
            return 1
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
