#!/usr/bin/env python3
"""YQ PPT Pro — mechanical pre-delivery audit.

Usage:
    python pptx_audit.py deck.pptx
    python pptx_audit.py deck.pptx --json > audit.json
    python pptx_audit.py deck.pptx --expect-notes --strict

What it checks (mechanical; does NOT replace looking at rendered slides):
  * zip integrity and readability by python-pptx
  * slide count, hidden slides, notes presence/length
  * font families, explicit font-size distribution, colors
  * shapes outside slide bounds
  * leftover placeholder text ("单击此处", "Click to add", "XXXX", "PPT模版")
  * exact duplicate long paragraphs within a slide
  * very small explicit font sizes (< 8 pt)

Exit codes: 0 = no blocking errors; 1 = blocking errors found (only with --strict;
without --strict errors are printed but exit 0, for easy exploratory use).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import zipfile
from collections import Counter, defaultdict

try:
    from pptx import Presentation
    from pptx.util import Emu
except Exception as exc:  # pragma: no cover
    print("python-pptx is required: " + str(exc), file=sys.stderr)
    raise SystemExit(2)


PLACEHOLDERS = (
    "单击此处添加",
    "单击此处",
    "Click to add",
    "Click to edit",
    "XXXX",
    "PPT模版",
    "PPT 模版",
)
EMU_IN = 914400.0


def safe_text(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def iter_shapes(shapes):
    """Yield top-level shapes and shapes inside groups."""
    for sh in shapes:
        yield sh
        if getattr(sh, "shape_type", None) is not None and hasattr(sh, "shapes"):
            try:
                yield from iter_shapes(sh.shapes)
            except Exception:
                pass


def iter_para_text(sh):
    """Yield (kind, text, font_runs[, container]) for text and table cells."""
    if getattr(sh, "has_text_frame", False) and sh.has_text_frame:
        tf = sh.text_frame
        for p in tf.paragraphs:
            yield "text", p
    if getattr(sh, "has_table", False) and sh.has_table:
        for row in sh.table.rows:
            for cell in row.cells:
                tf = cell.text_frame
                for p in tf.paragraphs:
                    yield "table", p


def guess_title(slide):
    """Return the most title-like text: title placeholder if any, else biggest explicit font."""
    try:
        if slide.shapes.title and slide.shapes.title.has_text_frame:
            t = slide.shapes.title.text_frame.text.strip()
            if t:
                return t.replace("\n", " ")[:80]
    except Exception:
        pass
    best = (0.0, "")
    for sh in slide.shapes:
        if not getattr(sh, "has_text_frame", False) or not sh.has_text_frame:
            continue
        for p in sh.text_frame.paragraphs:
            for r in p.runs:
                sz = 0.0
                try:
                    sz = r.font.size.pt if r.font.size else 0.0
                except Exception:
                    pass
                if sz > best[0] and r.text.strip():
                    best = (sz, r.text.strip())
    return best[1].replace("\n", " ")[:80]


def audit(path: str) -> dict:
    result: dict = {
        "file": os.path.abspath(path),
        "exists": os.path.exists(path),
        "size_bytes": os.path.getsize(path) if os.path.exists(path) else None,
        "errors": [],
        "warnings": [],
    }
    if not os.path.exists(path):
        result["errors"].append("file does not exist")
        result["ok"] = False
        return result

    with open(path, "rb") as f:
        result["sha256"] = hashlib.sha256(f.read()).hexdigest()

    try:
        with zipfile.ZipFile(path) as zf:
            bad = zf.testzip()
            if bad:
                result["errors"].append(f"zip test failed at {bad}")
            names = zf.namelist()
            result["zip_parts"] = len(names)
            result["has_ppt_presentation"] = "ppt/presentation.xml" in names
            if "ppt/presentation.xml" not in names:
                result["errors"].append("not a pptx (ppt/presentation.xml missing)")
    except Exception as exc:
        result["errors"].append(f"zip open failed: {exc}")
        result["ok"] = False
        return result

    try:
        prs = Presentation(path)
    except Exception as exc:
        result["errors"].append(f"python-pptx open failed: {exc}")
        result["ok"] = False
        return result

    sw, shh = prs.slide_width / EMU_IN, prs.slide_height / EMU_IN
    result["slide_size_in"] = [round(sw, 3), round(shh, 3)]
    if abs(sw / shh - 16 / 9) > 0.01:
        result["warnings"].append(f"slide is not 16:9: {sw:.3f} x {shh:.3f} in")

    slides = list(prs.slides)
    result["slide_count"] = len(slides)
    hidden = []
    notes = []
    problems = defaultdict(list)
    fsizes = Counter()
    ffonts = Counter()
    fcolors = Counter()
    total_shapes = 0
    out_of_bounds = []

    for idx, slide in enumerate(slides, 1):
        if slide._element.get("show") == "0":
            hidden.append(idx)
        title = guess_title(slide)
        is_hidden = slide._element.get("show") == "0"

        # notes: avoid creating a notes slide in a read-only audit
        note = ""
        try:
            if getattr(slide, "has_notes_slide", False):
                note = slide.notes_slide.notes_text_frame.text.strip()
        except Exception as exc:
            problems["notes_read_error"].append(f"slide {idx}: {exc}")
        notes.append({"slide": idx, "hidden": is_hidden, "title": title,
                      "chars": len(note), "text": note[:300]})
        if not note:
            result["warnings"].append(f"slide {idx} has empty notes")

        seen_para: dict[str, int] = {}
        for sh in iter_shapes(slide.shapes):
            total_shapes += 1
            try:
                l, t = sh.left / EMU_IN, sh.top / EMU_IN
                w, h = sh.width / EMU_IN, sh.height / EMU_IN
                # tolerate deliberate bleed: flag only shapes mostly outside
                tol = 0.06
                if l < -tol or t < -tol or l + w > sw + tol or t + h > shh + tol:
                    # pure background round-off is okay
                    if not (abs(l) < 0.02 and abs(t) < 0.02 and abs(w - sw) < 0.05 and abs(h - shh) < 0.05):
                        out_of_bounds.append({
                            "slide": idx, "name": getattr(sh, "name", ""),
                            "rect": [round(l, 2), round(t, 2), round(w, 2), round(h, 2)]
                        })
            except Exception:
                pass
            for kind, para in iter_para_text(sh):
                ptext = para.text
                norm = safe_text(ptext)
                if kind != "table" and norm and len(norm) >= 18:
                    # exact duplicate within one slide → typical copy/paste leftover
                    # (table cells commonly repeat dates/values; ignore them)
                    if norm in seen_para:
                        result["warnings"].append(
                            f"slide {idx}: duplicate paragraph ({len(norm)} chars): {ptext[:60]!r}")
                    seen_para[norm] = 1
                for term in PLACEHOLDERS:
                    if term in ptext:
                        result["warnings"].append(f"slide {idx}: placeholder-like text {term!r}")
                for r in para.runs:
                    try:
                        sz = r.font.size.pt if r.font.size is not None else None
                        if sz is not None:
                            fsizes[round(float(sz), 1)] += 1
                            if sz < 8:
                                result["warnings"].append(
                                    f"slide {idx}: very small explicit font {sz}pt: {r.text[:40]!r}")
                        if r.font.name:
                            ffonts[r.font.name] += 1
                    except Exception:
                        pass
                    try:
                        if r.font.color and r.font.color.rgb:
                            fcolors[str(r.font.color.rgb)] += 1
                    except Exception:
                        pass

    result["hidden_slides"] = hidden
    result["visible_slide_count"] = len(slides) - len(hidden)
    result["notes"] = notes
    result["notes_count"] = sum(1 for n in notes if n["chars"] > 0)
    result["shape_count_top_and_groups"] = total_shapes
    result["out_of_bounds_shapes"] = out_of_bounds
    if out_of_bounds:
        result["warnings"].append(f"{len(out_of_bounds)} shapes outside slide bounds")
    result["font_families"] = dict(ffonts.most_common())
    result["font_sizes"] = {str(k): v for k, v in sorted(fsizes.items())}
    result["font_size_distinct"] = len(fsizes)
    result["font_colors"] = dict(fcolors.most_common(20))
    result["duplicate_warning_count"] = sum(1 for w in result["warnings"] if "duplicate" in w)

    if result["font_size_distinct"] > 40:
        result["warnings"].append(
            f"{result['font_size_distinct']} distinct explicit font sizes; consider token convergence")

    result["ok"] = len(result["errors"]) == 0
    return result


def print_human(r: dict) -> None:
    print("=" * 72)
    print("YQ PPT Pro — PPTX audit")
    print("=" * 72)
    print(f"file      : {r['file']}")
    print(f"size      : {r['size_bytes']} bytes")
    print(f"sha256    : {r.get('sha256', '-')}")
    print(f"slides    : {r.get('slide_count')}  (hidden: {len(r.get('hidden_slides', []))}, visible: {r.get('visible_slide_count')})")
    print(f"slide size: {r.get('slide_size_in')} in")
    print(f"notes     : {r.get('notes_count')} / {r.get('slide_count')} non-empty")
    print(f"fonts     : {r.get('font_families')}")
    print(f"font sizes: {r.get('font_size_distinct')} distinct")
    print("  " + ", ".join(f"{k}={v}" for k, v in (r.get("font_sizes") or {}).items()))
    print(f"colors    : {r.get('font_colors')}")
    print(f"out-of-bounds shapes: {len(r.get('out_of_bounds_shapes', []))}")
    for o in r.get("out_of_bounds_shapes", [])[:20]:
        print("   ", o)
    if r.get("hidden_slides"):
        print("hidden    : " + ", ".join(str(x) for x in r["hidden_slides"]))
    print("-" * 72)
    for i, n in enumerate(r.get("notes", []), 1):
        flag = "hidden" if n["hidden"] else "visible"
        print(f"{i:02d} [{flag}] [{n['chars']:3d} chars] {n['title'][:40]}")
    print("-" * 72)
    if r.get("errors"):
        print("ERRORS:")
        for e in r["errors"]:
            print("  ✗", e)
    if r.get("warnings"):
        print("WARNINGS:")
        for w in r["warnings"]:
            print("  ⚠", w)
    if not r.get("errors") and not r.get("warnings"):
        print("No mechanical issue found. Still inspect the rendered slides visually.")
    print("=" * 72)
    print("OK" if r.get("ok") else "FAILED")


def main() -> int:
    ap = argparse.ArgumentParser(description="YQ PPT Pro mechanical PPTX audit")
    ap.add_argument("pptx", help="path to .pptx file")
    ap.add_argument("--json", action="store_true", help="print JSON instead of human-readable text")
    ap.add_argument("--strict", action="store_true",
                    help="return non-zero if errors exist (warnings never block)")
    ap.add_argument("--expect-notes", action="store_true",
                    help="turn empty notes into an error (requires --strict to exit non-zero)")
    ap.add_argument("--expect-slides", type=int, default=None,
                    help="expected total slide count")
    args = ap.parse_args()

    r = audit(args.pptx)
    if args.expect_notes and r.get("notes_count") != r.get("slide_count"):
        r.setdefault("errors", []).append("some slides lack notes (--expect-notes)")
    if args.expect_slides is not None and r.get("slide_count") != args.expect_slides:
        r.setdefault("errors", []).append(
            f"slide count {r.get('slide_count')} != expected {args.expect_slides}")

    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print_human(r)

    if args.strict and r.get("errors"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
