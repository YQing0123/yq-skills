#!/usr/bin/env python3
"""YQ PPT Pro - small native-PPTX helper library distributed with the skill.

It deliberately wraps python-pptx rather than replacing it. Page functions should call
DeckKit methods and named tokens instead of scattering hard-coded colours/fonts/sizes.

Quick use:
    from pptkit import DeckKit, new_presentation
    prs = new_presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    kit = DeckKit(prs, {"fonts": {"cjk": "PingFang SC", "latin": "Arial"},
                         "colors": {"text": "#1F2937", "accent": "#1F6FEB"},
                         "font_sizes": {"body": 14, "title": 28}})
    kit.add_text(slide, 0.7, 0.5, 11.5, 0.7, "这里是结论式标题",
                 size="title", color="text", bold=True, name="TITLE")
    kit.set_notes(slide, "口播稿")

Requires: python-pptx (and Pillow only if you call add_picture; python-pptx itself uses it).
"""
from __future__ import annotations

import math
import re
import uuid
from pathlib import Path
from typing import Any, Mapping, Sequence

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt
from lxml import etree

_MISSING = object()
_HEX_RE = re.compile(r"^#?[0-9a-fA-F]{6}$")
_ALIGN = {
    "left": PP_ALIGN.LEFT,
    "center": PP_ALIGN.CENTER,
    "centre": PP_ALIGN.CENTER,
    "right": PP_ALIGN.RIGHT,
    "justify": PP_ALIGN.JUSTIFY,
}
_ANCHOR = {
    "top": MSO_ANCHOR.TOP,
    "middle": MSO_ANCHOR.MIDDLE,
    "center": MSO_ANCHOR.MIDDLE,
    "bottom": MSO_ANCHOR.BOTTOM,
}
_DASH = None  # populated lazily to keep import tolerant of python-pptx minor versions.


def _dash(name: str | None):
    global _DASH
    if name is None:
        return None
    if _DASH is None:
        from pptx.enum.dml import MSO_LINE_DASH_STYLE
        _DASH = MSO_LINE_DASH_STYLE
    table = {
        "dash": _DASH.DASH,
        "dot": _DASH.ROUND_DOT,
        "square_dot": _DASH.SQUARE_DOT,
        "dash_dot": _DASH.DASH_DOT,
        "long_dash": _DASH.LONG_DASH,
        "solid": _DASH.SOLID,
    }
    key = name.lower()
    if key not in table:
        raise ValueError(f"unknown dash style {name!r}; use one of {sorted(table)}")
    return table[key]


def new_presentation(width_in: float = 13.333, height_in: float = 7.5) -> Presentation:
    """Return a blank Presentation sized for standard 16:9 or a supplied size."""
    prs = Presentation()
    prs.slide_width = Inches(width_in)
    prs.slide_height = Inches(height_in)
    return prs


def rgb(color: str) -> RGBColor:
    """Convert '#RRGGBB' or 'RRGGBB' to RGBColor."""
    if not isinstance(color, str) or not _HEX_RE.fullmatch(color.strip()):
        raise ValueError(f"color must be #RRGGBB, got {color!r}")
    return RGBColor.from_string(color.strip().lstrip("#").upper())


def _normal_hex(color: str) -> str:
    return color.strip().lstrip("#").upper()


def _set_fill_alpha(shape, opacity: float) -> None:
    """Set alpha on an already-solid srgb fill. opacity is 0..1."""
    if not 0 <= opacity <= 1:
        raise ValueError("opacity must be between 0 and 1")
    spPr = shape.fill._xPr
    solid = spPr.find(qn("a:solidFill"))
    if solid is None:
        return
    srgb = solid.find(qn("a:srgbClr"))
    if srgb is None:
        return
    for old in srgb.findall(qn("a:alpha")):
        srgb.remove(old)
    alpha = etree.SubElement(srgb, qn("a:alpha"))
    alpha.set("val", str(int(round(opacity * 100000))))


def _effect_list(shape):
    """Get or create <a:effectLst> in spPr, disabling inherited effects first."""
    try:
        shape.shadow.inherit = False
    except Exception:
        pass
    spPr = shape._element.spPr
    eff = spPr.find(qn("a:effectLst"))
    if eff is None:
        etree.SubElement(spPr, qn("a:effectLst"))
        eff = spPr.find(qn("a:effectLst"))
    return eff


_EFFECT_ORDER = {
    "blur": 0, "fillOverlay": 1, "glow": 2, "innerShdw": 3, "outerShdw": 4,
    "prstShdw": 5, "reflection": 6, "softEdge": 7,
}


def _insert_effect(eff, el) -> None:
    """Insert an effectLst child in schema order (glow must precede outerShdw)."""
    mine = _EFFECT_ORDER.get(etree.QName(el).localname, 99)
    for child in eff:
        if _EFFECT_ORDER.get(etree.QName(child).localname, 99) > mine:
            child.addprevious(el)
            return
    eff.append(el)


def _append_arrow(ln, tag: str) -> None:
    for old in ln.findall(qn(tag)):
        ln.remove(old)
    arrow = etree.SubElement(ln, qn(tag))
    arrow.set("type", "triangle")
    arrow.set("w", "med")
    arrow.set("len", "med")


def estimate_text_height_in(
    text: str,
    width_in: float,
    size_pt: float,
    *,
    line_spacing: float = 1.0,
    margins_in: tuple[float, float, float, float] = (0, 0, 0, 0),
) -> float:
    """Rough height estimate (CJK=1em, Latin≈0.55em). Use only for fit guardrails.

    Exact typography depends on the font and the renderer; always inspect rendered slides.
    """
    left, top, right, bottom = margins_in
    usable_pt = max(1.0, (width_in - left - right) * 72.0)
    total_lines = 0
    for para in (text or "").split("\n"):
        width_em = 0.0
        for ch in para:
            if ch.isspace():
                width_em += 0.30
            elif ord(ch) >= 0x2E80 or ch in "，。；：！？、（）【】《》—…·":
                width_em += 1.0
            else:
                width_em += 0.55
        total_lines += max(1, math.ceil(width_em * size_pt / usable_pt))
    return total_lines * size_pt * 1.2 * line_spacing / 72.0 + top + bottom


class DeckKit:
    """Convenience wrapper for native editable PPTX construction with named tokens."""

    def __init__(self, prs: Presentation, tokens: dict[str, Any] | None = None):
        self.prs = prs
        self.tokens = tokens or {}
        fonts = self.tokens.get("fonts") or {}
        self.font_cjk = fonts.get("cjk") or self.tokens.get("font_cjk")
        self.font_latin = fonts.get("latin") or self.tokens.get("font_latin") or self.font_cjk
        if not self.font_cjk or not self.font_latin:
            raise ValueError(
                "DeckKit needs design_tokens.fonts.cjk and .latin. Run "
                "`python scripts/detect_ppt_env.py --json` and choose fonts available on this machine."
            )

    # ---------- tokens ----------
    def new_slide(self, *, layout: int = 6, page_id: str | None = None):
        """Add a slide and optionally mark its stable outline page id.

        The id is stored on the slide's cSld name (not the visible page number) and is
        checked by verify_outline_build.py. Reordering pages keeps the id stable.
        """
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[layout])
        if page_id:
            self.mark_slide(slide, page_id)
        return slide

    def mark_slide(self, slide, page_id: str) -> None:
        """Store the stable outline page id on the slide (cSld/@name)."""
        if not isinstance(page_id, str) or not page_id.strip():
            raise ValueError("page_id must be a non-empty string")
        slide._element.cSld.set("name", page_id.strip())

    def bring_to_front(self, slide, shape) -> None:
        """Move a shape to the front of the z-order."""
        sp_tree = slide.shapes._spTree
        el = shape._element
        sp_tree.remove(el)
        sp_tree.append(el)

    def send_to_back(self, slide, shape) -> None:
        """Move a shape behind all other shapes on the slide."""
        sp_tree = slide.shapes._spTree
        el = shape._element
        sp_tree.remove(el)
        # first two children are nvGrpSpPr and grpSpPr; shapes start after them
        sp_tree.insert(2, el)

    def token(self, path: str, default: Any = _MISSING) -> Any:
        cur: Any = self.tokens
        for part in path.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                if default is not _MISSING:
                    return default
                raise KeyError(f"token not found: {path}")
        return cur

    def color(self, value: str) -> str:
        """Accept '#RRGGBB' or a key under design_tokens.colors (e.g. 'text')."""
        if isinstance(value, str) and _HEX_RE.fullmatch(value.strip()):
            return "#" + _normal_hex(value)
        c = self.token(f"colors.{value}")
        if not isinstance(c, str) or not _HEX_RE.fullmatch(c):
            raise ValueError(f"colors.{value} is not a #RRGGBB token")
        return "#" + _normal_hex(c)

    def size(self, value: int | float | str) -> float:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
        s = self.token(f"font_sizes.{value}")
        if not isinstance(s, (int, float)) or isinstance(s, bool) or s <= 0:
            raise ValueError(f"font_sizes.{value} is not a positive number")
        return float(s)

    # ---------- text ----------
    def _apply_run(self, run, *, size=None, color=None, bold=None, italic=None,
                   font_cjk=None, font_latin=None) -> None:
        if size is not None:
            run.font.size = Pt(self.size(size))
        if bold is not None:
            run.font.bold = bold
        if italic is not None:
            run.font.italic = italic
        if color is not None:
            run.font.color.rgb = rgb(self.color(color))
        cjk = font_cjk or self.font_cjk
        latin = font_latin or self.font_latin or cjk
        run.font.name = latin
        rPr = run._r.get_or_add_rPr()
        for tag, face in (("a:ea", cjk), ("a:cs", latin)):
            el = rPr.find(qn(tag))
            if el is None:
                el = etree.SubElement(rPr, qn(tag))
            el.set("typeface", face)

    def _margins(self, margins: float | Sequence[float]) -> tuple[float, float, float, float]:
        if isinstance(margins, (int, float)):
            return (margins, margins, margins, margins)
        vals = tuple(float(x) for x in margins)
        if len(vals) == 2:
            vals = (vals[0], vals[1], vals[0], vals[1])
        if len(vals) != 4:
            raise ValueError("margins must be one value, two values (lr, tb) or four (l,t,r,b)")
        return vals

    def fit_size(self, text: str, width_in: float, height_in: float, size: int | float,
                 *, min_size: float = 11.0, line_spacing: float = 1.0,
                 margins: float | Sequence[float] = 0.0) -> float:
        """Reduce size only until the rough estimate fits, never below min_size."""
        m = self._margins(margins)
        start = self.size(size)
        cur = float(start)
        while cur >= min_size - 1e-9:
            if estimate_text_height_in(text, width_in, cur, line_spacing=line_spacing, margins_in=m) <= height_in + 1e-9:
                return cur
            cur -= 0.5
        raise ValueError(
            f"text does not fit even at {min_size}pt in {width_in:.2f}x{height_in:.2f}in; "
            "cut text, enlarge the box, split the page — do not shrink below 11pt"
        )

    def add_text(self, slide, x: float, y: float, w: float, h: float, text: str, *,
                 size: int | float | str = 14, color: str = "text", bold: bool = False,
                 align: str = "left", anchor: str = "top", line_spacing: float = 1.0,
                 margins: float | Sequence[float] = 0.0, italic: bool = False,
                 font_cjk: str | None = None, font_latin: str | None = None,
                 name: str | None = None, fit: bool = False, min_size: float = 11.0):
        """Add a text box. Use fit=True to shrink only to min_size (default 11pt)."""
        m = self._margins(margins)
        actual_size = self.size(size)
        if fit:
            actual_size = self.fit_size(text, w, h, actual_size, min_size=min_size,
                                        line_spacing=line_spacing, margins=m)
        tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        if name:
            tb.name = name
        tf = tb.text_frame
        tf.clear()
        tf.word_wrap = True
        tf.auto_size = MSO_AUTO_SIZE.NONE
        tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = (Inches(v) for v in m)
        tf.vertical_anchor = _ANCHOR.get(anchor, MSO_ANCHOR.TOP)
        paras = text.split("\n")
        for i, line in enumerate(paras):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = _ALIGN.get(align, PP_ALIGN.LEFT)
            p.line_spacing = line_spacing
            p.space_before = Pt(0)
            p.space_after = Pt(0)
            if line:
                r = p.add_run()
                r.text = line
                self._apply_run(r, size=actual_size, color=color, bold=bold, italic=italic,
                                font_cjk=font_cjk, font_latin=font_latin)
        return tb

    def add_rich_text(self, slide, x: float, y: float, w: float, h: float,
                      paragraphs: Sequence[dict[str, Any] | str], *,
                      size: int | float | str = 14, color: str = "text", bold: bool = False,
                      align: str = "left", anchor: str = "top", line_spacing: float = 1.0,
                      margins: float | Sequence[float] = 0.0,
                      name: str | None = None):
        """Add mixed-style text. A paragraph is {'runs': [{'text':..., 'bold':...}]}.

        Any paragraph/run style that is omitted falls back to the function defaults.
        """
        m = self._margins(margins)
        tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        if name:
            tb.name = name
        tf = tb.text_frame
        tf.clear()
        tf.word_wrap = True
        tf.auto_size = MSO_AUTO_SIZE.NONE
        tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = (Inches(v) for v in m)
        tf.vertical_anchor = _ANCHOR.get(anchor, MSO_ANCHOR.TOP)
        for i, spec in enumerate(paragraphs):
            if isinstance(spec, str):
                spec = {"runs": [{"text": spec}]}
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = _ALIGN.get(spec.get("align", align), PP_ALIGN.LEFT)
            p.line_spacing = spec.get("line_spacing", line_spacing)
            p.space_before = Pt(spec.get("space_before", 0))
            p.space_after = Pt(spec.get("space_after", 0))
            for rd in spec.get("runs", []):
                if isinstance(rd, str):
                    rd = {"text": rd}
                r = p.add_run()
                r.text = rd.get("text", "")
                self._apply_run(
                    r,
                    size=rd.get("size", size),
                    color=rd.get("color", color),
                    bold=rd.get("bold", bold),
                    italic=rd.get("italic", False),
                    font_cjk=rd.get("font_cjk"),
                    font_latin=rd.get("font_latin"),
                )
        return tb

    def set_notes(self, slide, text: str) -> None:
        slide.notes_slide.notes_text_frame.text = text

    def set_alt_text(self, shape, text: str):
        """Set the accessibility description (cNvPr/@descr) for a picture, chart or shape.

        Write the conclusion and the key data, not a generic "image" label. Use the
        same shape name for the contract slide.accessibility.alt_text entry; record
        purely decorative shapes in accessibility.decorative instead.
        """
        if not isinstance(text, str) or not text.strip():
            raise ValueError("alt text must be a non-empty string")
        nodes = shape._element.xpath(".//p:cNvPr")
        if not nodes:
            raise ValueError("shape has no cNvPr accessibility node")
        nodes[0].set("descr", text.strip())
        return shape

    # ---------- shapes & effects ----------
    def set_outer_shadow(self, shape, *, blur_pt: float = 8, distance_pt: float = 3,
                         angle_deg: float = 45, color: str = "#000000",
                         opacity: float = 0.15) -> None:
        """Add an Outer Shadow effect. Values are in points for blur/distance."""
        eff = _effect_list(shape)
        for old in eff.findall(qn("a:outerShdw")):
            eff.remove(old)
        shdw = etree.Element(qn("a:outerShdw"))
        shdw.set("blurRad", str(int(Pt(blur_pt))))
        shdw.set("dist", str(int(Pt(distance_pt))))
        shdw.set("dir", str(int(round(angle_deg * 60000))))
        shdw.set("algn", "ctr")
        shdw.set("rotWithShape", "0")
        srgb = etree.SubElement(shdw, qn("a:srgbClr"))
        srgb.set("val", _normal_hex(self.color(color)))
        alpha = etree.SubElement(srgb, qn("a:alpha"))
        alpha.set("val", str(int(round(max(0.0, min(1.0, opacity)) * 100000))))
        _insert_effect(eff, shdw)

    def set_glow(self, shape, *, radius_pt: float = 6, color: str = "#FFFFFF",
                 opacity: float = 0.25) -> None:
        eff = _effect_list(shape)
        for old in eff.findall(qn("a:glow")):
            eff.remove(old)
        glow = etree.Element(qn("a:glow"))
        glow.set("rad", str(int(Pt(radius_pt))))
        srgb = etree.SubElement(glow, qn("a:srgbClr"))
        srgb.set("val", _normal_hex(self.color(color)))
        alpha = etree.SubElement(srgb, qn("a:alpha"))
        alpha.set("val", str(int(round(max(0.0, min(1.0, opacity)) * 100000))))
        _insert_effect(eff, glow)

    def set_soft_edges(self, shape, *, radius_pt: float = 4) -> None:
        eff = _effect_list(shape)
        for old in eff.findall(qn("a:softEdge")):
            eff.remove(old)
        edge = etree.Element(qn("a:softEdge"))
        edge.set("rad", str(int(Pt(radius_pt))))
        _insert_effect(eff, edge)

    def add_box(self, slide, x: float, y: float, w: float, h: float, *,
                fill: str | None = None, line: str | None = None, line_width_pt: float = 1.0,
                radius_in: float = 0.0, opacity: float | None = None,
                shadow: dict[str, Any] | None = None, glow: dict[str, Any] | None = None,
                name: str | None = None, shape_type=None):
        """Add a native rounded/square box; fill/line names resolve through tokens."""
        if shape_type is None:
            shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius_in > 0 else MSO_SHAPE.RECTANGLE
        shape = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
        if name:
            shape.name = name
        if fill is None:
            shape.fill.background()
        else:
            shape.fill.solid()
            shape.fill.fore_color.rgb = rgb(self.color(fill))
            if opacity is not None:
                _set_fill_alpha(shape, opacity)
        if line is None:
            shape.line.fill.background()
        else:
            shape.line.color.rgb = rgb(self.color(line))
            shape.line.width = Pt(line_width_pt)
        if radius_in and shape_type == MSO_SHAPE.ROUNDED_RECTANGLE:
            # roundRect adjustment 0..0.5 relative to the shorter side
            shape.adjustments[0] = max(0.0, min(0.5, radius_in / min(w, h)))
        if shadow:
            self.set_outer_shadow(shape, **shadow)
        if glow:
            self.set_glow(shape, **glow)
        return shape

    def add_card(self, slide, x: float, y: float, w: float, h: float, *,
                 text: str | None = None, fill: str = "card", line: str = "line",
                 line_width_pt: float = 1.0, radius_in: float = 0.10,
                 opacity: float | None = None, shadow: dict[str, Any] | None = None,
                 glow: dict[str, Any] | None = None,
                 text_size: int | float | str = "body", text_color: str = "text",
                 bold: bool = False, align: str = "left", anchor: str = "middle",
                 margins: float | Sequence[float] = 0.12, name: str | None = None,
                 fit: bool = False):
        """Local helper for a tokenised card. It does not decide visual hierarchy for you."""
        box = self.add_box(slide, x, y, w, h, fill=fill, line=line, line_width_pt=line_width_pt,
                           radius_in=radius_in, opacity=opacity, shadow=shadow, glow=glow, name=name)
        if text is not None:
            self.add_text(slide, x, y, w, h, text, size=text_size, color=text_color, bold=bold,
                          align=align, anchor=anchor, margins=margins, fit=fit)
        return box

    def add_pill(self, slide, x: float, y: float, w: float, h: float, text: str, *,
                 fill: str = "accent", text_color: str = "#FFFFFF",
                 size: int | float | str = 12, bold: bool = False,
                 name: str | None = None):
        """Pill-shaped label with vertically centred text."""
        box = self.add_box(slide, x, y, w, h, fill=fill, line=None, radius_in=h / 2, name=name)
        self.add_text(slide, x, y, w, h, text, size=size, color=text_color, bold=bold,
                      align="center", anchor="middle", margins=0.04)
        return box

    def add_overlay(self, slide, x: float, y: float, w: float, h: float, *,
                    color: str = "#000000", opacity: float = 0.35, name: str | None = None):
        return self.add_box(slide, x, y, w, h, fill=color, line=None, opacity=opacity, name=name)

    def add_line(self, slide, x1: float, y1: float, x2: float, y2: float, *,
                 color: str = "text", width_pt: float = 1.0, dash: str | None = None,
                 arrow_end: bool = False, arrow_start: bool = False,
                 name: str | None = None):
        c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
        if name:
            c.name = name
        c.line.color.rgb = rgb(self.color(color))
        c.line.width = Pt(width_pt)
        if dash:
            c.line.dash_style = _dash(dash)
        ln = c.line._get_or_add_ln()
        if arrow_start:
            _append_arrow(ln, "a:headEnd")
        if arrow_end:
            _append_arrow(ln, "a:tailEnd")
        return c

    # ---------- tables, pictures, page number ----------
    def add_table(self, slide, x: float, y: float, w: float, h: float,
                  rows: Sequence[Sequence[str]], *, header: bool = True,
                  header_fill: str = "accent", header_color: str = "#FFFFFF",
                  fill_a: str = "card", fill_b: str = "surface",
                  text_color: str = "text", size: int | float | str = 12,
                  col_widths: Sequence[float] | None = None,
                  name: str | None = None):
        """Add an editable native table. rows is list of rows of cell strings."""
        nrows, ncols = len(rows), max(len(r) for r in rows)
        shape = slide.shapes.add_table(nrows, ncols, Inches(x), Inches(y), Inches(w), Inches(h))
        if name:
            shape.name = name
        table = shape.table
        if col_widths:
            if len(col_widths) != ncols:
                raise ValueError("col_widths length must equal number of columns")
            for i, cw in enumerate(col_widths):
                table.columns[i].width = Inches(cw)
        for r, row in enumerate(rows):
            for c in range(ncols):
                cell = table.cell(r, c)
                cell.margin_left = cell.margin_right = Inches(0.06)
                cell.margin_top = cell.margin_bottom = Inches(0.03)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.fill.solid()
                if header and r == 0:
                    cell.fill.fore_color.rgb = rgb(self.color(header_fill))
                    fg, bold = header_color, True
                else:
                    cell.fill.fore_color.rgb = rgb(self.color(fill_a if r % 2 else fill_b))
                    fg, bold = text_color, False
                tf = cell.text_frame
                tf.clear()
                tf.word_wrap = True
                text = str(row[c]) if c < len(row) else ""
                for i, line in enumerate(text.split("\n")):
                    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                    p.alignment = PP_ALIGN.LEFT
                    if line:
                        run = p.add_run()
                        run.text = line
                        self._apply_run(run, size=size, color=fg, bold=bold)
        return shape

    def add_picture_cover(self, slide, image: str | Path, x: float, y: float,
                          w: float, h: float, *, focus_x: float = 0.5,
                          focus_y: float = 0.5, name: str | None = None,
                          alt_text: str | None = None):
        """Place an image so it covers the box without distortion, cropping the overflow.

        focus_x/focus_y (0..1) choose the visible focal area: 0.5 is centre.
        """
        if not 0 <= focus_x <= 1 or not 0 <= focus_y <= 1:
            raise ValueError("focus_x and focus_y must be between 0 and 1")
        pic = slide.shapes.add_picture(str(image), Inches(x), Inches(y), Inches(w), Inches(h))
        if name:
            pic.name = name
        if alt_text:
            self.set_alt_text(pic, alt_text)
        iw, ih = pic.image.size
        if not iw or not ih:
            return pic
        img_ratio = iw / ih
        box_ratio = w / h
        if img_ratio > box_ratio:  # crop left/right
            visible = box_ratio / img_ratio
            extra = (1 - visible) / 2
            pic.crop_left = pic.crop_right = extra
            if focus_x != 0.5:
                shift = (focus_x - 0.5) * 2 * extra
                pic.crop_left = max(0.0, extra + shift)
                pic.crop_right = max(0.0, extra - shift)
        elif img_ratio < box_ratio:  # crop top/bottom
            visible = img_ratio / box_ratio
            extra = (1 - visible) / 2
            pic.crop_top = pic.crop_bottom = extra
            if focus_y != 0.5:
                shift = (focus_y - 0.5) * 2 * extra
                pic.crop_top = max(0.0, extra + shift)
                pic.crop_bottom = max(0.0, extra - shift)
        return pic

    def add_slide_number(self, slide, x: float, y: float, w: float, h: float, *,
                         color: str = "muted", size: int | float | str = 11,
                         align: str = "right", name: str = "PAGE_NUMBER_FIELD"):
        """Add a real PowerPoint slide-number FIELD, not a typed number."""
        tb = self.add_text(slide, x, y, w, h, "", size=size, color=color, align=align, name=name)
        p = tb.text_frame.paragraphs[0]
        run = p.add_run()
        run.text = "1"
        self._apply_run(run, size=size, color=color)
        el = run._r
        el.tag = qn("a:fld")
        el.set("id", "{" + str(uuid.uuid4()).upper() + "}")
        el.set("type", "slidenum")
        return tb

    # ---------- native charts & legend ----------
    def add_chart(self, slide, x: float, y: float, w: float, h: float,
                  categories: Sequence[str],
                  series: Sequence[Mapping[str, Any]] | Mapping[str, Sequence[float | int]] | Sequence[tuple[str, Sequence[float | int]]],
                  *, chart_type: str = "column", legend: bool = True,
                  legend_position: str = "bottom", data_labels: bool = False,
                  data_label_format: str | None = None, font_size: int | float | str = 11,
                  name: str | None = None, gap_width: int | None = None,
                  vary_by_categories: bool | None = None,
                  axis_number_format: str | None = None,
                  alt_text: str | None = None):
        """Add an editable native chart, not a picture.

        categories: category labels.
        series: list of {"name": "...", "values": [...], "color": "accent",
        "colors": [...], "smooth": False} dicts; a {name: values} mapping or
        (name, values) tuples are also accepted. Colors resolve through design tokens.
        Returns the python-pptx Chart object (shape name is set via chart name).
        """
        chart_types = {
            "column": XL_CHART_TYPE.COLUMN_CLUSTERED,
            "column_stacked": XL_CHART_TYPE.COLUMN_STACKED,
            "bar": XL_CHART_TYPE.BAR_CLUSTERED,
            "bar_stacked": XL_CHART_TYPE.BAR_STACKED,
            "line": XL_CHART_TYPE.LINE_MARKERS,
            "pie": XL_CHART_TYPE.PIE,
            "doughnut": XL_CHART_TYPE.DOUGHNUT,
            "area": XL_CHART_TYPE.AREA,
        }
        if chart_type not in chart_types:
            raise ValueError(f"unknown chart_type {chart_type!r}; use one of {sorted(chart_types)}")
        cats = [str(c) for c in categories]
        if not cats:
            raise ValueError("categories must be non-empty")
        specs: list[dict[str, Any]] = []
        if isinstance(series, Mapping):
            specs = [{"name": str(k), "values": list(v)} for k, v in series.items()]
        else:
            for item in series:
                if isinstance(item, Mapping):
                    specs.append(dict(item))
                elif isinstance(item, (tuple, list)) and len(item) == 2:
                    specs.append({"name": str(item[0]), "values": list(item[1])})
                else:
                    raise ValueError("series item must be a dict, (name, values) tuple or mapping")
        if not specs:
            raise ValueError("series must be non-empty")
        for spec in specs:
            vals = spec.get("values")
            if not isinstance(vals, (list, tuple)) or len(vals) != len(cats):
                raise ValueError(f"series {spec.get('name')!r} values length must equal categories length")

        chart_data = CategoryChartData()
        chart_data.categories = cats
        for spec in specs:
            chart_data.add_series(str(spec.get("name", "")), tuple(spec["values"]))
        graphic = slide.shapes.add_chart(
            chart_types[chart_type], Inches(x), Inches(y), Inches(w), Inches(h), chart_data
        )
        if name:
            graphic.name = name
        if alt_text:
            self.set_alt_text(graphic, alt_text)
        chart = graphic.chart
        chart.has_title = False
        chart.has_legend = bool(legend)
        if legend:
            positions = {"bottom": XL_LEGEND_POSITION.BOTTOM, "top": XL_LEGEND_POSITION.TOP,
                         "left": XL_LEGEND_POSITION.LEFT, "right": XL_LEGEND_POSITION.RIGHT}
            chart.legend.position = positions.get(str(legend_position).lower(), XL_LEGEND_POSITION.BOTTOM)
            chart.legend.include_in_layout = False
        try:
            chart.font.size = Pt(self.size(font_size))
            chart.font.name = self.font_latin
            chart.font.color.rgb = rgb(self.color("text"))
        except Exception:
            pass

        plot = chart.plots[0]
        if gap_width is not None:
            try:
                plot.gap_width = int(gap_width)
            except Exception:
                pass
        if vary_by_categories is not None:
            try:
                plot.vary_by_categories = vary_by_categories
            except Exception:
                pass
        if data_labels:
            plot.has_data_labels = True
            dl = plot.data_labels
            try:
                dl.font.size = Pt(self.size(font_size))
                dl.font.name = self.font_latin
            except Exception:
                pass
            if data_label_format:
                dl.number_format = data_label_format
                dl.number_format_is_linked = False
            if chart_type in ("pie", "doughnut"):
                try:
                    dl.show_percentage = True
                except Exception:
                    pass
            else:
                try:
                    dl.show_value = True
                    dl.position = XL_LABEL_POSITION.OUTSIDE_END
                except Exception:
                    pass

        for s_obj, spec in zip(chart.series, specs):
            color = spec.get("color")
            try:
                s_obj.smooth = bool(spec.get("smooth", False))
            except Exception:
                pass
            if color:
                try:
                    s_obj.format.fill.solid()
                    s_obj.format.fill.fore_color.rgb = rgb(self.color(color))
                except Exception:
                    pass
                try:
                    s_obj.format.line.color.rgb = rgb(self.color(spec.get("line_color", color)))
                    if spec.get("line_width_pt") is not None:
                        s_obj.format.line.width = Pt(float(spec["line_width_pt"]))
                except Exception:
                    pass
            # Pie/doughnut points are individually coloured.
            point_colors = spec.get("colors")
            if chart_type in ("pie", "doughnut") and point_colors:
                for idx, pc in enumerate(point_colors[:len(cats)]):
                    try:
                        p = s_obj.points[idx]
                        p.format.fill.solid()
                        p.format.fill.fore_color.rgb = rgb(self.color(str(pc)))
                    except Exception:
                        pass
        try:
            if axis_number_format:
                chart.value_axis.tick_labels.number_format = axis_number_format
                chart.value_axis.tick_labels.number_format_is_linked = False
        except Exception:
            pass
        return chart


__all__ = ["DeckKit", "new_presentation", "estimate_text_height_in", "rgb"]
