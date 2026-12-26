#!/usr/bin/env python3
"""Focused regression tests for pptx_audit's visual checks.

Run with a Python that has python-pptx:
    python skills/yq-ppt-pro/scripts/test_pptx_audit.py -v
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pptx_audit as audit_mod  # noqa: E402


def _white_bg(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = RGBColor(255, 255, 255)
    bg.line.fill.background()
    return slide


def _text(slide, left, top, width, height, text, size, color=(0, 0, 0), bold=False):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor(*color)
    run.font.bold = bold
    return box


def _clean_deck(path):
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    slide = _white_bg(prs)
    _text(slide, 0.7, 0.6, 11.5, 0.8, "测试页：标题层级清楚", 32, bold=True)
    _text(slide, 0.7, 1.8, 8.0, 0.6, "这是一句 14pt 的正文，对比度足够。", 14)
    _text(slide, 0.7, 7.08, 4.0, 0.25, "内部演示备查页", 11, color=(70, 70, 70))
    slide.notes_slide.notes_text_frame.text = "这是一页用于测试审计脚本的干净样例。"
    prs.save(path)


def _bad_deck(path):
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    slide = _white_bg(prs)
    _text(slide, 0.7, 0.5, 11.5, 0.8, "测试页：页面有多个可机检问题", 30, bold=True)
    _text(slide, 0.7, 1.6, 5.0, 0.4, "这一段只有 9.5pt，投影时会看不清。", 9.5)
    _text(slide, 0.7, 2.2, 5.0, 0.4, "这一段灰字在白色底上对比度过低。", 12, color=(221, 221, 221))
    _text(slide, 0.6, 3.0, 12.0, 3.6, "非空格字符测试。" * 180, 12)
    _text(slide, 12.0, 7.1, 0.8, 0.25, "2/5", 11)
    slide.notes_slide.notes_text_frame.text = "这是一页包含异常项的测试样例。"

    flat = _white_bg(prs)
    for i in range(8):
        _text(flat, 0.7, 0.7 + i * 0.65, 11.0, 0.4, f"第 {i + 1} 个同样字号的文本块", 12)
    flat.notes_slide.notes_text_frame.text = "这是一页没有字号层级的测试样例。"
    prs.save(path)


class AuditVisualChecksTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.clean = Path(self.tmp.name) / "clean.pptx"
        self.bad = Path(self.tmp.name) / "bad.pptx"
        _clean_deck(self.clean)
        _bad_deck(self.bad)

    def tearDown(self):
        self.tmp.cleanup()

    def test_clean_deck_is_warning_free(self):
        report = audit_mod.audit(str(self.clean))
        self.assertTrue(report["ok"])
        self.assertEqual(report["warnings"], [])
        self.assertEqual(report["small_font_runs"], [])
        self.assertEqual(report["font_size_distinct"], 3)

    def test_bad_deck_flags_floor_density_pages_and_contrast(self):
        report = audit_mod.audit(str(self.bad))
        sizes = {item["size_pt"] for item in report["small_font_runs"]}
        self.assertIn(9.5, sizes)
        self.assertGreater(report["min_font_pt"], 0)
        self.assertTrue(any(item["slide"] == 1 for item in report["dense_slides"]))
        self.assertTrue(any(item["slide"] == 1 for item in report["manual_page_numbers"]))
        self.assertTrue(any("2/5" in item["labels"] for item in report["manual_page_numbers"]))
        low = [item for item in report["low_contrast_runs"] if item["slide"] == 1]
        self.assertTrue(any(item["text"].startswith("这一段灰字") for item in low))
        self.assertTrue(any(item.startswith("slide 2:") for item in report["font_hierarchy_warnings"]))
        self.assertIn("font_hierarchy_warnings", report)
        self.assertIn("contrast_review_runs", report)

    def test_source_note_and_bottom_whitespace_flags(self):
        path = Path(self.tmp.name) / "provenance_gap.pptx"
        prs = Presentation()
        prs.slide_width = Inches(13.333)
        prs.slide_height = Inches(7.5)
        slide = _white_bg(prs)
        _text(slide, 0.7, 0.5, 11.5, 0.8, "测试页：来源脚注与底部大留白", 30, bold=True)
        _text(slide, 0.7, 1.5, 11.0, 0.8,
              "这是一段业务正文，用来验证底部留白预警需要足够的内容量才触发。" * 6, 12)
        _text(slide, 0.7, 2.7, 6.0, 0.3, "来源：内部测试材料", 11)
        slide.notes_slide.notes_text_frame.text = "测试用。"
        prs.save(path)
        report = audit_mod.audit(str(path))
        self.assertTrue(any("来源" in item["text"] for item in report["source_note_suspects"]))
        self.assertIn(1, [item["slide"] for item in report["bottom_whitespace_slides"]])

    def test_auto_slide_number_field_is_recognised(self):
        class Part:
            _element = type("E", (), {"xml": '<p:sld><a:fld type="slidenum"/></p:sld>'})()

        class Slide(Part):
            slide_layout = None

        self.assertTrue(audit_mod._has_auto_slide_number(Slide()))
        self.assertFalse(audit_mod._has_auto_slide_number(
            type("S", (), {"_element": type("E", (), {"xml": "<p:sld/>"})(),
                           "slide_layout": None})()))

    def test_cli_min_font_and_strict_warnings(self):
        cmd = [sys.executable, str(HERE / "pptx_audit.py"), str(self.bad), "--json"]
        default = subprocess.run(cmd, capture_output=True, text=True, check=False)
        self.assertEqual(default.returncode, 0)
        payload = json.loads(default.stdout)
        self.assertEqual(payload["font_size_floor_pt"], 11.0)

        strict = subprocess.run(cmd + ["--strict-warnings"], capture_output=True, text=True, check=False)
        self.assertEqual(strict.returncode, 1)

        raised = subprocess.run(cmd + ["--min-font", "20"], capture_output=True, text=True, check=False)
        self.assertEqual(raised.returncode, 0)
        self.assertEqual(json.loads(raised.stdout)["font_size_floor_pt"], 20.0)


if __name__ == "__main__":
    unittest.main()
