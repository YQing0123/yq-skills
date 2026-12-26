#!/usr/bin/env python3
"""YQ PPT Pro - build-time reconciliation between outline.json and the generated PPTX.

Checks each slide's stable cSld/@name against the outline page id, its title, the
optional required_numbers / required_labels, and shape-name prefixes. Also emits a
lightweight shape -> outline page map so later edits know which slide/blocks are
affected.

Usage:
  python scripts/verify_outline_build.py deck.pptx outline/outline.json --json
  python scripts/verify_outline_build.py deck.pptx outline/outline.json --out build/outline-build-report.json

Exit codes: 0 = no errors (warnings allowed), 1 = errors, 2 = unreadable/invalid input.
Requires: python-pptx.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any, Iterable

try:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
except ImportError as exc:  # pragma: no cover - environment-dependent
    print(
        "python-pptx is not installed in this Python. Run: python -m pip install "
        f"python-pptx (error: {exc})",
        file=sys.stderr,
    )
    raise SystemExit(2)

from outline_contract import validate_contract


def _norm(value: str) -> str:
    text = unicodedata.normalize("NFKC", str(value))
    return re.sub(r"\s+", "", text)


def _alt_text(shape: Any) -> str:
    try:
        nodes = shape._element.xpath(".//p:cNvPr")
        if nodes:
            return nodes[0].get("descr", "") or ""
    except Exception:
        pass
    return ""


def _flatten(shapes: Iterable[Any]) -> Iterable[Any]:
    for shape in shapes:
        if getattr(shape, "shape_type", None) == MSO_SHAPE_TYPE.GROUP:
            yield from _flatten(shape.shapes)
        else:
            yield shape


def _shape_text(shape: Any) -> str:
    parts: list[str] = []
    if getattr(shape, "has_text_frame", False):
        parts.append(shape.text or "")
    if getattr(shape, "has_table", False):
        for row in shape.table.rows:
            parts.extend(cell.text or "" for cell in row.cells)
    if getattr(shape, "has_chart", False):
        chart = shape.chart
        try:
            for plot in chart.plots:
                for series in plot.series:
                    parts.append(str(series.name or ""))
                    parts.extend("" if v is None else str(v) for v in series.values)
                cats = plot.categories
                if cats is not None:
                    parts.extend(str(c) for c in cats)
        except Exception:
            pass
    return "\n".join(p for p in parts if p)


def _shape_kind(shape: Any) -> str:
    try:
        return shape.shape_type.name  # type: ignore[union-attr]
    except Exception:
        return "UNKNOWN"


def _text_present(needle: str, haystack: str) -> bool:
    """Whitespace-insensitive presence check with numeric-boundary protection."""
    n = _norm(needle)
    h = _norm(haystack)
    if not n:
        return False
    if _looks_numeric(n):
        candidates = [h]
        if "," in needle:
            candidates.append(h.replace(",", ""))
        for text in candidates:
            if re.search(r"(?<![0-9.,])" + re.escape(n) + r"(?![0-9])", text):
                return True
        return False
    return n in h


def _looks_numeric(value: str) -> bool:
    return bool(re.fullmatch(r"[-+]?[0-9][0-9,.]*%?", value))


def verify(pptx_path: Path, contract: dict[str, Any], *, require_accessibility: bool = False) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    slides_report: list[dict[str, Any]] = []

    def err(code: str, message: str, where: str = "") -> None:
        errors.append({"code": code, "message": message, "where": where})

    def warn(code: str, message: str, where: str = "") -> None:
        warnings.append({"code": code, "message": message, "where": where})

    try:
        prs = Presentation(str(pptx_path))
    except Exception as exc:
        raise RuntimeError(f"cannot open PPTX: {exc}") from exc

    expected = list(contract.get("slides", []))
    actual = list(prs.slides)
    if len(actual) != len(expected):
        err("SLIDE_COUNT_MISMATCH", f"PPTX has {len(actual)} slides, outline has {len(expected)}")
    for i, slide in enumerate(actual):
        page_id = (slide._element.cSld.get("name", "") or "").strip()
        shapes = list(_flatten(slide.shapes))
        text_parts: list[str] = []
        shape_map: list[dict[str, Any]] = []
        shape_by_name: dict[str, Any] = {}
        for order, shape in enumerate(shapes, 1):
            text = _shape_text(shape)
            if text:
                text_parts.append(text)
            name = getattr(shape, "name", "") or ""
            if name and name not in shape_by_name:
                shape_by_name[name] = shape
            shape_map.append(
                {
                    "order": order,
                    "name": name,
                    "kind": _shape_kind(shape),
                    "outline_block": page_id or None,
                    "text_chars": len(text),
                    "alt_text_chars": len(_alt_text(shape)),
                }
            )
            if page_id and name and not name.startswith(page_id + "."):
                # Background pictures/decoration may be intentionally unnamed. Keep this as a warning.
                warn(
                    "UNPREFIXED_SHAPE",
                    f"shape {name!r} does not start with {page_id + '.'}; edit ownership may be ambiguous",
                    f"slide {i + 1}",
                )
        notes_text = ""
        try:
            if slide.has_notes_slide:
                notes_text = slide.notes_slide.notes_text_frame.text or ""
        except Exception:
            pass
        haystack = "\n".join(text_parts)
        exp = expected[i] if i < len(expected) else {}
        exp_id = exp.get("id")
        title = exp.get("title", "")

        report: dict[str, Any] = {
            "slide": i + 1,
            "page_id": page_id or None,
            "expected_id": exp_id,
            "title": title,
            "title_present": None,
            "required_numbers": [],
            "required_labels": [],
            "notes_chars": len(notes_text),
            "shape_map": shape_map,
            "shape_count": len(shapes),
        }
        if not page_id:
            err("PAGE_ID_MISSING", "slide cSld/@name is empty; set it with DeckKit.mark_slide / new_slide", f"slide {i + 1}")
        elif exp_id and page_id != exp_id:
            err("PAGE_ID_MISMATCH", f"slide id {page_id!r} != expected {exp_id!r} at outline order {i + 1}", f"slide {i + 1}")

        if title:
            present = _text_present(title, haystack)
            report["title_present"] = present
            if not present:
                err(
                    "TITLE_MISSING",
                    f"outline title {title!r} not found in visible slide text (split across boxes is OK)",
                    f"slide {i + 1} / {exp_id}",
                )

        for field in ("required_numbers", "required_labels"):
            for item in exp.get(field, []) or []:
                found = _text_present(item, haystack)
                report[field].append({"value": item, "found": found})
                if not found:
                    code = "REQUIRED_NUMBER_MISSING" if field == "required_numbers" else "REQUIRED_LABEL_MISSING"
                    err(code, f"outline requires {item!r} but it is not present on this slide", f"slide {i + 1} / {exp_id}")

        if notes_text.strip() == "" and not exp.get("hidden"):
            warn("NOTES_EMPTY", "visible slide has no speaker notes", f"slide {i + 1} / {exp_id}")

        # Accessibility metadata is optional unless --require-accessibility was used.
        # The reading order is compared with the flattened shape order (PowerPoint's
        # selection pane order); alt text is checked on the actual shapes.
        acc = exp.get("accessibility") if isinstance(exp.get("accessibility"), dict) else None
        acc_report: dict[str, Any] = {
            "reading_order": [],
            "reading_order_ok": None,
            "missing_order_shapes": [],
            "alt_text": [],
        }
        if acc is None:
            if require_accessibility and not exp.get("hidden"):
                err("ACCESSIBILITY_MISSING", "visible slide needs accessibility.reading_order", f"slide {i + 1} / {exp_id}")
        else:
            order = acc.get("reading_order") if isinstance(acc.get("reading_order"), list) else []
            order = [x for x in order if isinstance(x, str)]
            acc_report["reading_order"] = order
            acc_report["missing_order_shapes"] = [x for x in order if x not in shape_by_name]
            for missing in acc_report["missing_order_shapes"]:
                err("READING_ORDER_SHAPE_MISSING", f"reading_order names shape {missing!r} that is not in the PPTX", f"slide {i + 1} / {exp_id}")
            if not acc_report["missing_order_shapes"]:
                wanted = set(order)
                actual_order = [name for name in shape_by_name if name in wanted]
                acc_report["reading_order_ok"] = actual_order == order
                if actual_order != order:
                    err(
                        "READING_ORDER_DIFF",
                        f"PPTX shape order differs from accessibility.reading_order: expected {order}, got {actual_order}",
                        f"slide {i + 1} / {exp_id}",
                    )

            alt_expected = acc.get("alt_text") if isinstance(acc.get("alt_text"), dict) else {}
            for name, expected_alt in alt_expected.items():
                if not isinstance(name, str) or not isinstance(expected_alt, str):
                    continue
                shape = shape_by_name.get(name)
                entry = {
                    "shape": name,
                    "exists": shape is not None,
                    "present": False,
                    "matches": None,
                }
                if shape is None:
                    err("ALT_TEXT_SHAPE_MISSING", f"alt_text names shape {name!r} that is not in the PPTX", f"slide {i + 1} / {exp_id}")
                else:
                    actual_alt = _alt_text(shape)
                    entry["present"] = bool(actual_alt.strip())
                    entry["matches"] = _norm(actual_alt) == _norm(expected_alt)
                    if not actual_alt.strip():
                        err("ALT_TEXT_MISSING", f"shape {name!r} has no alt text (cNvPr/@descr)", f"slide {i + 1} / {exp_id}")
                    elif actual_alt.strip() != expected_alt.strip():
                        warn("ALT_TEXT_MISMATCH", f"shape {name!r} alt text differs from the outline contract", f"slide {i + 1} / {exp_id}")
                acc_report["alt_text"].append(entry)

            decorative = acc.get("decorative") if isinstance(acc.get("decorative"), list) else []
            decorative_set = {x for x in decorative if isinstance(x, str)}
            visual_kinds = {"PICTURE", "CHART", "MEDIA", "LINKED_PICTURE", "OLE_OBJECT"}
            visual_shapes = [m["name"] for m in shape_map if m["kind"] in visual_kinds]
            for visual_name in visual_shapes:
                if visual_name in decorative_set or visual_name in alt_expected:
                    continue
                message = f"visual shape {visual_name!r} ({next(m['kind'] for m in shape_map if m['name'] == visual_name)}) has no alt_text contract"
                if require_accessibility:
                    err("ALT_TEXT_MISSING", message, f"slide {i + 1} / {exp_id}")
                else:
                    warn("ALT_TEXT_MISSING", message, f"slide {i + 1} / {exp_id}")
            acc_report["visual_shapes"] = visual_shapes
            acc_report["decorative"] = sorted(decorative_set)
        report["accessibility"] = acc_report
        slides_report.append(report)

    actual_ids = [s.get("page_id") for s in slides_report]
    expected_ids = [s.get("id") for s in expected]
    if len(actual) == len(expected) and set(actual_ids) == set(expected_ids) and actual_ids != expected_ids:
        warn("ORDER_DIFF", "slide order differs from outline.json order (ids are stable; update order or deck)")
    duplicate_ids = sorted({x for x in actual_ids if x and actual_ids.count(x) > 1})
    if duplicate_ids:
        err("DUPLICATE_PAGE_ID", f"slide cSld/@name repeats: {duplicate_ids}")

    return {
        "ok": not errors,
        "file": str(pptx_path),
        "outline_project": contract.get("project"),
        "outline_version": contract.get("version"),
        "expected_slides": len(expected),
        "actual_slides": len(actual),
        "errors": errors,
        "warnings": warnings,
        "slides": slides_report,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("pptx")
    parser.add_argument("contract")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    parser.add_argument("--out", help="write the full JSON report to this file")
    parser.add_argument(
        "--require-accessibility",
        action="store_true",
        help="require reading_order and alt text contracts for visible shapes",
    )
    args = parser.parse_args(argv)

    pptx_path = Path(args.pptx)
    contract_path = Path(args.contract)
    if not pptx_path.is_file():
        print(f"PPTX not found: {pptx_path}", file=sys.stderr)
        return 2
    try:
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"Cannot read outline contract: {exc}", file=sys.stderr)
        return 2
    contract_errors, contract_warnings = validate_contract(contract)
    if contract_errors:
        result = {
            "ok": False,
            "file": str(pptx_path),
            "errors": [{"code": "INVALID_CONTRACT", **e} for e in contract_errors],
            "warnings": contract_warnings,
            "slides": [],
        }
        text = json.dumps(result, ensure_ascii=False, indent=2)
        print(text if args.json else "INVALID CONTRACT\n" + text)
        return 2
    try:
        result = verify(pptx_path, contract, require_accessibility=args.require_accessibility)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(
            f"OK={result['ok']} slides={result['actual_slides']}/{result['expected_slides']} "
            f"errors={len(result['errors'])} warnings={len(result['warnings'])}"
        )
        for e in result["errors"]:
            print(f"  ERROR {e['code']} [{e.get('where', '')}] {e['message']}")
        for w in result["warnings"]:
            print(f"  WARN  {w['code']} [{w.get('where', '')}] {w['message']}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
