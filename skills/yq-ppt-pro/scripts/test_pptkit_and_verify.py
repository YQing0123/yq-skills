#!/usr/bin/env python3
"""Focused tests for pptkit basics, native charts and outline-vs-PPTX verification.

Run:
    python skills/yq-ppt-pro/scripts/test_pptkit_and_verify.py -v
"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import outline_contract as oc  # noqa: E402
import pptkit  # noqa: E402
import render_deck  # noqa: E402
import verify_outline_build as vb  # noqa: E402

TOKENS = {
    "fonts": {"cjk": "PingFang SC", "latin": "Arial"},
    "colors": {
        "bg": "#FFFFFF", "surface": "#F7F8FA", "card": "#FFFFFF", "text": "#1F2937",
        "muted": "#667085", "line": "#D0D5DD", "accent": "#1F6FEB", "label": "#344054",
    },
    "font_sizes": {"body": 14, "title": 28, "small": 10.5, "kpi": 40},
}


def _contract() -> dict:
    data = json.loads((ROOT / "templates" / "outline.json").read_text(encoding="utf-8"))
    # Keep only two pages so the fixture deck can be tiny. Remove links to dropped pages.
    data["slides"] = [data["slides"][0], data["slides"][3]]
    data["slides"][0].update({"id": "P01", "title": "年度工作复盘", "claim": "用三组事实讲清今年的变化"})
    p04 = data["slides"][1]
    p04.update({
        "id": "P04",
        "title": "三条增长线索共同成立",
        "required_numbers": ["47%", "128 个"],
        "required_labels": ["线索获取", "方案验证", "交付落地"],
        "refs": [],
    })
    data["slides"][0]["accessibility"] = {
        "reading_order": ["P01.TITLE", "P01.SUBTITLE"],
        "alt_text": {},
    }
    p04["accessibility"] = {
        "reading_order": ["P04.TITLE", "P04.KPI", "P04.NODES"],
        "alt_text": {},
    }
    return data


class PptKitAndVerifyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.prs = pptkit.new_presentation()
        self.kit = pptkit.DeckKit(self.prs, copy.deepcopy(TOKENS))
        self.contract = _contract()

        s1 = self.kit.new_slide(page_id="P01")
        self.kit.add_text(s1, 0.7, 0.5, 11.5, 0.8, "年度工作复盘", size="title", bold=True, name="P01.TITLE")
        self.kit.add_text(s1, 0.7, 1.6, 11.0, 0.6, "用三组事实讲清今年的变化", name="P01.SUBTITLE")
        self.kit.set_notes(s1, "开场口播")

        s4 = self.kit.new_slide(page_id="P04")
        self.kit.add_text(s4, 0.7, 0.5, 11.5, 0.8, "三条增长线索共同成立", size="title", bold=True, name="P04.TITLE")
        self.kit.add_text(s4, 0.7, 1.7, 11.0, 1.4, "线索获取 47% · 128 个样本", name="P04.KPI")
        self.kit.add_text(s4, 1.0, 3.2, 9.0, 0.6, "线索获取 → 方案验证 → 交付落地", name="P04.NODES")
        self.kit.set_notes(s4, "先给结论，再解释三条线索。")
        self.prs.save(self.dir / "deck.pptx")

    def tearDown(self):
        self.tmp.cleanup()

    def test_template_ids_are_stable_and_kinds_valid(self):
        schema_version = self.contract["schema_version"]
        self.assertEqual(schema_version, 1)
        self.assertEqual([s["id"] for s in self.contract["slides"]], ["P01", "P04"])
        self.assertTrue(oc.PAGE_ID_RE.fullmatch("P07A"))
        self.assertFalse(oc.PAGE_ID_RE.fullmatch("07"))

    def test_matching_deck_passes_reconciliation(self):
        report = vb.verify(self.dir / "deck.pptx", self.contract)
        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(report["actual_slides"], 2)
        self.assertTrue(all(s["title_present"] for s in report["slides"]))
        p04 = report["slides"][1]
        self.assertEqual([x["value"] for x in p04["required_numbers"] if x["found"]], ["47%", "128 个"])
        self.assertTrue(all(x["found"] for x in p04["required_labels"]))
        self.assertEqual(p04["shape_map"][0]["outline_block"], "P04")
        self.assertTrue(any(s["name"] == "P04.TITLE" for s in p04["shape_map"]))

    def test_broken_slide_id_and_missing_required_content_are_errors(self):
        self.prs.slides[1]._element.cSld.set("name", "P99")
        self.prs.save(self.dir / "bad.pptx")
        report = vb.verify(self.dir / "bad.pptx", self.contract)
        codes = [e["code"] for e in report["errors"]]
        self.assertIn("PAGE_ID_MISMATCH", codes)

        # Remove the visible KPI content by rebuilding a deck that misses 47%.
        contract2 = copy.deepcopy(self.contract)
        prs2 = pptkit.new_presentation()
        kit2 = pptkit.DeckKit(prs2, copy.deepcopy(TOKENS))
        for spec in contract2["slides"]:
            slide = kit2.new_slide(page_id=spec["id"])
            kit2.add_text(slide, 0.7, 0.5, 11.5, 0.8, spec["title"], size="title", name=f"{spec['id']}.TITLE")
            kit2.set_notes(slide, "notes")
        s4 = prs2.slides[1]
        kit2.add_text(s4, 0.7, 1.7, 11.0, 0.9, "线索获取 · 128 个样本 · 方案验证 · 交付落地", name="P04.NODES")
        prs2.save(self.dir / "missing.pptx")
        report2 = vb.verify(self.dir / "missing.pptx", contract2)
        self.assertIn("REQUIRED_NUMBER_MISSING", [e["code"] for e in report2["errors"]])
        self.assertFalse(report2["ok"])

    def test_number_boundaries_do_not_accept_substrings(self):
        self.assertTrue(vb._text_present("47%", "收入 47%"))
        self.assertTrue(vb._text_present("47%", "收入47 %"))
        self.assertFalse(vb._text_present("47%", "收入 147%"))
        self.assertTrue(vb._text_present("128 个", "共128个样本"))

    def test_native_chart_and_slide_helpers(self):
        slide = self.kit.new_slide(page_id="P07A")
        self.assertEqual(slide._element.cSld.get("name"), "P07A")
        chart = self.kit.add_chart(
            slide, 0.8, 1.5, 7.0, 4.5, ["Q1", "Q2"],
            [{"name": "收入", "values": [10, 20]}, {"name": "成本", "values": [6, 9]}],
            name="P07A.CHART",
        )
        self.assertEqual(chart.plots[0].series[0].name, "收入")
        self.assertEqual(list(chart.plots[0].series[1].values), [6, 9])
        shape = next(s for s in slide.shapes if s.name == "P07A.CHART")
        self.assertEqual(shape.chart.chart_type, chart.chart_type)

    def test_render_slide_selector_parsing(self):
        self.assertEqual(render_deck.parse_slide_spec(None, 4), [1, 2, 3, 4])
        self.assertEqual(render_deck.parse_slide_spec("1,3-4", 4), [1, 3, 4])
        with self.assertRaises(ValueError):
            render_deck.parse_slide_spec("0", 4)
        with self.assertRaises(ValueError):
            render_deck.parse_slide_spec("2-5", 4)

    def test_accessibility_reading_order_and_alt_text_contract(self):
        s4 = self.prs.slides[1]
        chart = self.kit.add_chart(
            s4, 0.8, 2.8, 5.0, 2.0, ["Q1", "Q2"],
            [{"name": "收入", "values": [10, 20]}],
            name="P04.CHART", alt_text="收入从 Q1 的 10 增长到 Q2 的 20",
        )
        self.prs.save(self.dir / "with-chart.pptx")
        contract = copy.deepcopy(self.contract)
        contract["slides"][1]["accessibility"] = {
            "reading_order": ["P04.TITLE", "P04.KPI", "P04.NODES", "P04.CHART"],
            "alt_text": {"P04.CHART": "收入从 Q1 的 10 增长到 Q2 的 20"},
        }
        report = vb.verify(self.dir / "with-chart.pptx", contract, require_accessibility=True)
        self.assertTrue(report["ok"], report["errors"])
        self.assertTrue(report["slides"][1]["accessibility"]["reading_order_ok"])
        shape = next(s for s in s4.shapes if s.name == "P04.CHART")
        self.assertIn("Q1", vb._alt_text(shape))

        wrong_order = copy.deepcopy(contract)
        wrong_order["slides"][1]["accessibility"]["reading_order"] = [
            "P04.TITLE", "P04.KPI", "P04.CHART", "P04.NODES"
        ]
        report = vb.verify(self.dir / "with-chart.pptx", wrong_order, require_accessibility=True)
        self.assertIn("READING_ORDER_DIFF", [e["code"] for e in report["errors"]])

        no_alt = copy.deepcopy(contract)
        no_alt["slides"][1]["accessibility"]["alt_text"] = {}
        report = vb.verify(self.dir / "with-chart.pptx", no_alt, require_accessibility=True)
        self.assertIn("ALT_TEXT_MISSING", [e["code"] for e in report["errors"]])

    def test_verify_cli_validates_contract_through_main(self):
        contract_path = self.dir / "contract.json"
        contract_path.write_text(json.dumps(self.contract, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(vb.main([str(self.dir / "deck.pptx"), str(contract_path), "--json", "--require-accessibility"]), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
