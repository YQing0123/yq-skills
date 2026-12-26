#!/usr/bin/env python3
"""YQ PPT Pro — mechanical pre-delivery audit.

Usage:
    python pptx_audit.py deck.pptx
    python pptx_audit.py deck.pptx --min-font 11 --strict-warnings --expect-notes --expect-slides N
    python pptx_audit.py deck.pptx --json > audit.json
    python pptx_audit.py deck.pptx --expect-notes --strict

What it checks (mechanical; does NOT replace looking at rendered slides):
  * zip integrity and readability by python-pptx
  * slide count, hidden slides, notes presence/length
  * font families, explicit font-size distribution, colors
  * visible-text font-size floor (default 11pt) and per-slide hierarchy
  * text-density warnings (text-box coverage and non-space character count)
  * low-contrast text against a readable solid background (WCAG estimate)
  * hand-typed page-number-like labels versus automatic slide-number fields
  * shapes outside slide bounds
  * leftover placeholder text ("单击此处", "Click to add", "XXXX", "PPT模版")
  * exact duplicate long paragraphs within a slide
  * source/provenance-note suspects in visible copy ("来源：", "口径：", "统计口径：")
  * bottom whitespace: tallest text-box bottom leaves > threshold inches before footer

Exit codes: 0 = audit completed without blocking per the selected flags; 1 = found.
--strict blocks on errors; --strict-warnings blocks on errors or warnings. Without
either flag findings are printed but exit 0 for easy exploratory use.

Notes:
  * Font sizes and contrast are checked only where the PPTX stores them explicitly.
    Text inherited from layouts/masters is not reliably measurable by python-pptx.
  * Contrast is evaluated only for a pure-colour text run against its own solid fill,
    the nearest solid filled shape behind it, or a solid slide background. Images,
    gradients and translucent fills are skipped rather than guessed.
  * Density numbers are review prompts, not verdicts; always inspect rendered pages.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import zipfile
from collections import Counter, defaultdict

try:
    from pptx import Presentation
    from pptx.enum.dml import MSO_FILL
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
DEFAULT_MIN_FONT_PT = 11.0
DEFAULT_DENSE_CHARS = 1100
DEFAULT_DENSE_COVERAGE = 0.80
PAGE_LIKE_RE = re.compile(r"^\s*\d{1,3}\s*[/／]\s*\d{1,3}\s*$")
SLIDE_NUMBER_FIELD_RE = re.compile(r"""type=["']slidenum["']""", re.IGNORECASE)
SOURCE_NOTE_RE = re.compile(
    r"(?:^|[\s（(【])(?:数据来源|资料来源|来源|统计口径|数据口径|口径)\s*[:：]"
)
DEFAULT_BOTTOM_GAP_IN = 1.1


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


def _rgb_tuple(rgb):
    try:
        vals = tuple(int(v) for v in rgb)
        return vals if len(vals) == 3 else None
    except Exception:
        return None


def _solid_fill_rgb(shape):
    """Return an RGB tuple for a solid object fill, else None."""
    try:
        fill = shape.fill
        if fill.type == MSO_FILL.SOLID:
            return _rgb_tuple(fill.fore_color.rgb)
    except Exception:
        pass
    return None


def _slide_background_rgb(slide):
    """Best-effort solid slide background only; pictures/gradients are skipped."""
    try:
        fill = slide.background.fill
        if fill.type == MSO_FILL.SOLID:
            return _rgb_tuple(fill.fore_color.rgb)
    except Exception:
        pass
    return None


def _font_rgb(run):
    try:
        return _rgb_tuple(run.font.color.rgb)
    except Exception:
        return None


def _contrast_ratio(fg, bg):
    """WCAG 2.x contrast estimate for two pure RGB colours."""
    def luminance(rgb):
        channels = []
        for c in rgb:
            v = c / 255.0
            channels.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

    l1, l2 = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def _background_for_text(slide, top_shapes, shape_index, shape):
    """Find a defensible solid background for a top-level text shape.

    Order: the shape's own solid fill → nearest solid-filled shape behind its centre
    → a solid slide background. Anything image/gradient/translucent returns None.
    """
    own = _solid_fill_rgb(shape)
    if own is not None:
        return own
    try:
        cx = shape.left + shape.width // 2
        cy = shape.top + shape.height // 2
    except Exception:
        return _slide_background_rgb(slide)
    bg = None
    for cand in top_shapes[:shape_index]:
        rgb = _solid_fill_rgb(cand)
        if rgb is None:
            continue
        try:
            if (cand.left <= cx <= cand.left + cand.width
                    and cand.top <= cy <= cand.top + cand.height):
                bg = rgb
        except Exception:
            continue
    return bg if bg is not None else _slide_background_rgb(slide)


def _has_auto_slide_number(slide):
    """Detect a real PowerPoint slide-number field on this slide.

    Layouts/masters legitimately contain dormant slide-number placeholders even
    when the page does not display a number; those must not suppress the warning.
    """
    try:
        return bool(SLIDE_NUMBER_FIELD_RE.search(slide._element.xml))
    except Exception:
        return False


def _font_size_bands(sizes):
    """Collapse near-identical sizes (≤0.75pt apart) into readable hierarchy bands."""
    vals = sorted(set(sizes))
    if not vals:
        return []
    bands = [[vals[0]]]
    for v in vals[1:]:
        if v - bands[-1][-1] <= 0.75:
            bands[-1].append(v)
        else:
            bands.append([v])
    return bands


def _text_box_coverage(boxes, slide_w_emu, slide_h_emu, cols=133, rows=75):
    """Approximate union coverage of text-bearing boxes on a coarse grid."""
    if not boxes or not slide_w_emu or not slide_h_emu:
        return 0.0
    row_masks = [0] * rows
    for l, t, r, b in boxes:
        try:
            x1 = max(0, min(cols, int(math.floor(l / slide_w_emu * cols))))
            x2 = max(0, min(cols, int(math.ceil(r / slide_w_emu * cols))))
            y1 = max(0, min(rows, int(math.floor(t / slide_h_emu * rows))))
            y2 = max(0, min(rows, int(math.ceil(b / slide_h_emu * rows))))
        except Exception:
            continue
        if x2 <= x1 or y2 <= y1:
            continue
        mask = ((1 << (x2 - x1)) - 1) << x1
        for y in range(y1, y2):
            row_masks[y] |= mask
    covered = sum(bin(mask).count("1") for mask in row_masks)
    return covered / float(cols * rows)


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


def audit(path: str, *, min_font_pt: float = DEFAULT_MIN_FONT_PT,
          dense_chars: int = DEFAULT_DENSE_CHARS,
          dense_coverage: float = DEFAULT_DENSE_COVERAGE,
          bottom_gap_in: float = DEFAULT_BOTTOM_GAP_IN) -> dict:
    result: dict = {
        "file": os.path.abspath(path),
        "exists": os.path.exists(path),
        "size_bytes": os.path.getsize(path) if os.path.exists(path) else None,
        "errors": [],
        "warnings": [],
        "font_size_floor_pt": float(min_font_pt),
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
    small_font_runs = []
    font_hierarchy = []
    dense_slides = []
    low_contrast_runs = []
    contrast_review_runs = []
    manual_page_numbers = []
    auto_page_number_slides = []
    contrast_checked_runs = 0
    source_note_suspects = []
    bottom_whitespace = []
    bottom_gaps = []

    for idx, slide in enumerate(slides, 1):
        is_hidden = slide._element.get("show") == "0"
        if is_hidden:
            hidden.append(idx)
        title = guess_title(slide)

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

        slide_sizes = Counter()
        slide_nonempty_runs = 0
        slide_text_chars = 0
        slide_text_boxes = []
        slide_low_contrast = []
        slide_contrast_review = []
        page_like_labels = []
        has_auto_number = _has_auto_slide_number(slide)
        if has_auto_number:
            auto_page_number_slides.append(idx)
        top_shapes = list(slide.shapes)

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

            has_text = getattr(sh, "has_text_frame", False) and sh.has_text_frame
            has_table = getattr(sh, "has_table", False) and sh.has_table
            if has_text and sh.text_frame.text.strip():
                try:
                    slide_text_boxes.append((sh.left, sh.top,
                                             sh.left + sh.width, sh.top + sh.height))
                except Exception:
                    pass
            elif has_table:
                try:
                    slide_text_boxes.append((sh.left, sh.top,
                                             sh.left + sh.width, sh.top + sh.height))
                except Exception:
                    pass

            for kind, para in iter_para_text(sh):
                ptext = para.text
                norm = safe_text(ptext)
                if norm:
                    slide_text_chars += len(norm)
                page_line = ptext.strip()
                if norm and SOURCE_NOTE_RE.search(ptext):
                    source_note_suspects.append({
                        "slide": idx,
                        "shape": getattr(sh, "name", ""),
                        "text": ptext.strip()[:160],
                    })
                try:
                    cx = sh.left + sh.width // 2
                    cy = sh.top + sh.height // 2
                    page_area = ((cx > 0.65 * prs.slide_width and cy > 0.80 * prs.slide_height)
                                 or (cx > 0.65 * prs.slide_width and cy < 0.20 * prs.slide_height))
                except Exception:
                    page_area = False
                if (page_area and PAGE_LIKE_RE.fullmatch(page_line)
                        and page_line not in page_like_labels):
                    page_like_labels.append(page_line)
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
                            szr = round(float(sz), 1)
                            fsizes[szr] += 1
                            if r.text.strip():
                                if szr + 1e-6 < float(min_font_pt):
                                    small_font_runs.append({
                                        "slide": idx,
                                        "shape": getattr(sh, "name", ""),
                                        "size_pt": szr,
                                        "text": r.text.strip()[:80],
                                    })
                        if r.text.strip():
                            if kind != "table" and sz is not None:
                                slide_sizes[szr] += 1
                                slide_nonempty_runs += 1
                        if r.font.name:
                            ffonts[r.font.name] += 1
                    except Exception:
                        pass
                    try:
                        if r.font.color and r.font.color.rgb:
                            fcolors[str(r.font.color.rgb)] += 1
                    except Exception:
                        pass

        # Text density is a review prompt, not a hard verdict.
        coverage = _text_box_coverage(slide_text_boxes, prs.slide_width, prs.slide_height)
        bands = _font_size_bands(slide_sizes.keys())
        font_hierarchy.append({
            "slide": idx,
            "hidden": is_hidden,
            "size_bands": len(bands),
            "distinct_explicit_sizes": len(slide_sizes),
            "text_runs": slide_nonempty_runs,
            "bands_pt": [[round(x, 1) for x in band] for band in bands],
        })
        if not is_hidden and slide_nonempty_runs >= 6 and len(bands) < 2:
            result["warnings"].append(
                f"slide {idx}: only {len(bands)} font-size band(s) across "
                f"{slide_nonempty_runs} text runs; hierarchy may be flat")
        if not is_hidden and (coverage > dense_coverage or slide_text_chars > dense_chars):
            item = {
                "slide": idx,
                "text_chars": slide_text_chars,
                "coverage_pct": round(coverage * 100, 1),
                "reasons": [],
            }
            if slide_text_chars > dense_chars:
                item["reasons"].append(f"non-space chars {slide_text_chars} > {dense_chars}")
            if coverage > dense_coverage:
                item["reasons"].append(f"text-box coverage {coverage * 100:.1f}% > {dense_coverage * 100:.0f}%")
            dense_slides.append(item)
            result["warnings"].append(
                f"slide {idx}: text-dense ({'; '.join(item['reasons'])}); review for a text wall")

        if page_like_labels and not has_auto_number:
            manual_page_numbers.append({"slide": idx, "labels": page_like_labels})
            result["warnings"].append(
                f"slide {idx}: fixed page-number-like text {page_like_labels!r} "
                "without a slide-number field; use automatic numbering or remove all")

        # Low-contrast estimate: only where a solid background is actually knowable.
        for shape_index, sh in enumerate(top_shapes):
            if not (getattr(sh, "has_text_frame", False) and sh.has_text_frame):
                continue
            try:
                if not sh.text_frame.text.strip():
                    continue
            except Exception:
                continue
            bg = _background_for_text(slide, top_shapes, shape_index, sh)
            if bg is None:
                continue
            for para in sh.text_frame.paragraphs:
                for r in para.runs:
                    if not r.text.strip():
                        continue
                    try:
                        sz = r.font.size.pt if r.font.size is not None else None
                    except Exception:
                        sz = None
                    fg = _font_rgb(r)
                    if fg is None or sz is None:
                        continue
                    contrast_checked_runs += 1
                    large = sz >= 18 or (sz >= 14 and bool(r.font.bold))
                    required = 3.0 if large else 4.5
                    ratio = _contrast_ratio(fg, bg)
                    if ratio + 1e-6 < required:
                        item = {
                            "slide": idx,
                            "shape": getattr(sh, "name", ""),
                            "text": r.text.strip()[:50],
                            "size_pt": round(float(sz), 1),
                            "color": "#%02X%02X%02X" % fg,
                            "background": "#%02X%02X%02X" % bg,
                            "ratio": round(ratio, 2),
                            "required": required,
                        }
                        slide_contrast_review.append(item)
                        # AA is the review bar; ratios below 3:1 are a hard legibility
                        # risk even for large type. Keep the two cohorts separate so
                        # a brand-colour 4.1:1 chip does not drown a serious finding.
                        if ratio < 3.0:
                            slide_low_contrast.append(item)
        if slide_contrast_review:
            contrast_review_runs.extend(slide_contrast_review)
        if slide_low_contrast:
            low_contrast_runs.extend(slide_low_contrast)
            result["warnings"].append(
                f"slide {idx}: {len(slide_low_contrast)} high-risk low-contrast text run(s) "
                "(<3:1 against a solid background); verify in rendered slide")

        # Bottom whitespace review prompt. Only content-heavy visible slides are
        # candidates: covers / chapter dividers / sparse pages are allowed to breathe.
        if (not is_hidden and bottom_gap_in and slide_text_chars >= 140
                and slide_text_boxes):
            body_boxes = [
                box for box in slide_text_boxes
                if (box[3] / EMU_IN) <= shh - 0.32
            ]
            if body_boxes:
                body_bottom = max(box[3] for box in body_boxes) / EMU_IN
                gap = (shh - 0.40) - body_bottom
                bottom_gaps.append({
                    "slide": idx,
                    "last_body_bottom_in": round(body_bottom, 2),
                    "gap_in": round(gap, 2),
                })
                if gap > bottom_gap_in:
                    bottom_whitespace.append({
                        "slide": idx,
                        "last_body_bottom_in": round(body_bottom, 2),
                        "gap_in": round(gap, 2),
                        "threshold_in": bottom_gap_in,
                    })
                    result["warnings"].append(
                        f"slide {idx}: bottom whitespace {gap:.2f}in below last text block "
                        f"(> {bottom_gap_in:g}in); rebalance layout with real content")
                    # Show one warning only; details live in bottom_whitespace_slides.

    # Roll up small-font detail to one warning per slide (full list stays in JSON).
    small_by_slide = defaultdict(list)
    for item in small_font_runs:
        small_by_slide[item["slide"]].append(item)
    for sl in sorted(small_by_slide):
        items = small_by_slide[sl]
        result["warnings"].append(
            f"slide {sl}: {len(items)} explicit font runs below {min_font_pt:g}pt "
            f"(smallest {min(i['size_pt'] for i in items)}pt)")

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
    result["min_font_pt"] = min(fsizes) if fsizes else None
    result["small_font_runs"] = small_font_runs
    result["font_hierarchy"] = font_hierarchy
    result["font_hierarchy_warnings"] = [
        w for w in result["warnings"] if "font-size band" in w
    ]
    result["dense_slides"] = dense_slides
    result["low_contrast_runs"] = low_contrast_runs
    result["contrast_review_runs"] = contrast_review_runs
    result["contrast_checked_runs"] = contrast_checked_runs
    result["manual_page_numbers"] = manual_page_numbers
    result["auto_page_number_slides"] = auto_page_number_slides
    result["source_note_suspects"] = source_note_suspects
    if source_note_suspects:
        result["warnings"].append(
            f"{len(source_note_suspects)} source/provenance footnote suspect(s) in visible copy; "
            "keep evidence in research/notes, not on slide")
    result["bottom_whitespace_slides"] = bottom_whitespace
    result["bottom_gaps"] = bottom_gaps
    result["bottom_gap_threshold_in"] = bottom_gap_in
    result["font_colors"] = dict(fcolors.most_common(20))
    result["duplicate_warning_count"] = sum(1 for w in result["warnings"] if "duplicate" in w)
    result["dense_chars_threshold"] = dense_chars
    result["dense_coverage_threshold"] = round(dense_coverage * 100, 1)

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
    print(f"font floor: {r.get('font_size_floor_pt', DEFAULT_MIN_FONT_PT):g}pt  "
          f"(smallest explicit size: {r.get('min_font_pt')}pt; "
          f"below floor: {len(r.get('small_font_runs', []))} run(s))")
    for item in r.get("small_font_runs", [])[:15]:
        print(f"    slide {item['slide']}: {item['size_pt']}pt / {item['text'][:50]!r}")
    print(f"hierarchy : {len(r.get('font_hierarchy_warnings', []))} flat-hierarchy warning(s)")
    print(f"density   : {len(r.get('dense_slides', []))} dense-slide warning(s)")
    for item in r.get("dense_slides", [])[:15]:
        print(f"    slide {item['slide']}: {item['text_chars']} chars, "
              f"text-box coverage {item['coverage_pct']}% ({'; '.join(item['reasons'])})")
    review = r.get("contrast_review_runs", [])
    hard = r.get("low_contrast_runs", [])
    print(f"contrast  : {r.get('contrast_checked_runs', 0)} checkable runs, "
          f"{len(review)} below WCAG AA suggestion(s), "
          f"{len(hard)} high-risk warning(s) below 3:1")
    for item in review[:10]:
        print(f"    review slide {item['slide']}: ratio {item['ratio']:.2f} / "
              f"needs {item['required']} ({item['color']} on {item['background']}): "
              f"{item['text'][:40]!r}")
    for item in r.get("low_contrast_runs", [])[:15]:
        print(f"    WARN slide {item['slide']}: ratio {item['ratio']:.2f} < 3.0 "
              f"({item['color']} on {item['background']}): {item['text'][:40]!r}")
    print(f"page nums : {len(r.get('manual_page_numbers', []))} slide(s) with fixed "
          f"page-like text; {len(r.get('auto_page_number_slides', []))} slide(s) with an auto field")
    for item in r.get("manual_page_numbers", [])[:15]:
        print(f"    slide {item['slide']}: {item['labels']}")
    print(f"source notes: {len(r.get('source_note_suspects', []))} suspect(s) — "
          "visible source/口径 footnotes should be removed")
    for item in r.get("source_note_suspects", [])[:15]:
        print(f"    slide {item['slide']}: {item['text'][:80]!r}")
    print(f"bottom gap: {len(r.get('bottom_whitespace_slides', []))} slide(s) over "
          f"{r.get('bottom_gap_threshold_in', 0):g}in")
    for item in r.get("bottom_whitespace_slides", [])[:15]:
        print(f"    slide {item['slide']}: gap {item['gap_in']}in after body bottom "
              f"{item['last_body_bottom_in']}in")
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
    ap.add_argument("--strict-warnings", action="store_true",
                    help="return non-zero if errors OR warnings exist")
    ap.add_argument("--min-font", type=float, default=DEFAULT_MIN_FONT_PT,
                    help=f"visible text explicit font-size floor in pt (default {DEFAULT_MIN_FONT_PT:g})")
    ap.add_argument("--dense-chars", type=int, default=DEFAULT_DENSE_CHARS,
                    help="non-space character count that triggers a text-density warning "
                         f"(default {DEFAULT_DENSE_CHARS})")
    ap.add_argument("--dense-coverage", type=float, default=DEFAULT_DENSE_COVERAGE,
                    help="text-box coverage ratio (0-1) that triggers a text-density warning "
                         f"(default {DEFAULT_DENSE_COVERAGE})")
    ap.add_argument("--bottom-gap", type=float, default=DEFAULT_BOTTOM_GAP_IN,
                    help="flag content slides whose last text block leaves more than this many "
                         f"inches before the footer area (default {DEFAULT_BOTTOM_GAP_IN}; 0 disables)")
    ap.add_argument("--expect-notes", action="store_true",
                    help="turn empty notes into an error (requires --strict to exit non-zero)")
    ap.add_argument("--expect-slides", type=int, default=None,
                    help="expected total slide count")
    args = ap.parse_args()
    if args.min_font < 0:
        ap.error("--min-font must be non-negative")
    if not 0 <= args.dense_coverage <= 1:
        ap.error("--dense-coverage must be between 0 and 1")
    if args.bottom_gap < 0:
        ap.error("--bottom-gap must be non-negative")

    r = audit(args.pptx, min_font_pt=args.min_font,
              dense_chars=args.dense_chars, dense_coverage=args.dense_coverage,
              bottom_gap_in=args.bottom_gap)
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
    if args.strict_warnings and (r.get("errors") or r.get("warnings")):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
