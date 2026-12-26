#!/usr/bin/env python3
"""Focused tests for the machine-readable outline contract, approval receipt and change impact.

Run:
    python skills/yq-ppt-pro/scripts/test_outline_contract.py -v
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

TEMPLATE = ROOT / "templates" / "outline.json"


class OutlineContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.md = self.dir / "full-outline.md"
        self.md.write_text("v1 outline\n", encoding="utf-8")
        self.contract = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        self.contract["outline_sha256"] = oc.sha256_file(self.md)

    def tearDown(self):
        self.tmp.cleanup()

    def test_template_validates_with_matching_markdown(self):
        errors, warnings = oc.validate_contract(self.contract, outline_md=self.md, require_notes=True)
        self.assertEqual(errors, [])
        self.assertNotIn("OUTLINE_HASH_UNVERIFIED", [w["code"] for w in warnings])

    def test_outline_hash_mismatch_detected(self):
        self.md.write_text("v1 outline changed\n", encoding="utf-8")
        errors, _ = oc.validate_contract(self.contract, outline_md=self.md)
        self.assertIn("OUTLINE_HASH_MISMATCH", [e["code"] for e in errors])

    def test_stable_ids_and_required_lists(self):
        self.contract["slides"][1]["id"] = "P01"  # duplicate of cover, must fail even if non-sequential ids are legal
        errors, _ = oc.validate_contract(self.contract)
        self.assertIn("DUPLICATE_PAGE_ID", [e["code"] for e in errors])

        self.contract = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        self.contract["slides"][3]["required_numbers"] = ["47%", ""]
        errors, _ = oc.validate_contract(self.contract)
        self.assertIn("BAD_REQUIRED_LIST", [e["code"] for e in errors])

    def test_approval_receipt_is_external_and_tamper_sensitive(self):
        approval = {
            "schema_version": 1,
            "outline_path": "outline/full-outline.md",
            "outline_version": self.contract["version"],
            "outline_sha256": self.contract["outline_sha256"],
            "status": "confirmed",
            "confirmed_by": "用户",
            "confirmed_at": "2026-12-26T12:00:00+08:00",
            "evidence": "用户原话：确认，按这个大纲生成",
        }
        errors, _ = oc.validate_approval(approval, outline_md=self.md, contract=self.contract)
        self.assertEqual(errors, [])

        self.md.write_text("v1 outline changed after approval\n", encoding="utf-8")
        errors, _ = oc.validate_approval(approval, outline_md=self.md, contract=self.contract)
        codes = [e["code"] for e in errors]
        self.assertIn("APPROVAL_OUTLINE_CHANGED", codes)
        self.assertIn("CONTRACT_OUTLINE_HASH_MISMATCH", codes)

    def test_direct_authorization_needs_recorded_scope(self):
        approval = {
            "schema_version": 1,
            "outline_path": "outline/full-outline.md",
            "outline_version": self.contract["version"],
            "outline_sha256": self.contract["outline_sha256"],
            "status": "authorized_direct",
            "confirmed_by": "用户",
            "confirmed_at": "2026-12-26T12:00:00+08:00",
            "evidence": "用户原话",
        }
        errors, _ = oc.validate_approval(approval, outline_md=self.md, contract=self.contract)
        self.assertIn("MISSING_AUTHORIZED_SCOPE", [e["code"] for e in errors])
        approval["authorized_scope"] = "用户明确授权不走逐页确认，按当前大纲直接生成"
        errors, _ = oc.validate_approval(approval, outline_md=self.md, contract=self.contract)
        self.assertEqual(errors, [])

    def test_change_impact_propagates_to_refs_section_and_agenda(self):
        old = copy.deepcopy(self.contract)
        new = copy.deepcopy(self.contract)
        new["version"] = "v1.1"
        new["slides"][2]["title"] = "第一章（修订）"
        report = oc.compute_impact(old, new)
        self.assertTrue(report["impacted_any"])
        self.assertEqual(report["added"], [])
        self.assertIn({"id": "P03", "fields": ["title"]}, report["changed"])
        affected = {a["id"]: a["reasons"] for a in report["affected"]}
        self.assertIn("P03", affected)
        self.assertIn("P04", affected)
        self.assertIn("P02", affected)
        self.assertNotIn("P01", affected)
        self.assertTrue(any("same section" in r for r in affected["P04"]))
        self.assertTrue(any("agenda" in r for r in affected["P02"]))
        self.assertNotIn("warning", report)

    def test_stable_ids_survive_insertions(self):
        old = copy.deepcopy(self.contract)
        new = copy.deepcopy(self.contract)
        inserted = copy.deepcopy(new["slides"][3])
        inserted["id"] = "P04A"
        inserted["refs"] = []
        inserted["trace_ids"] = []
        inserted.pop("required_numbers", None)
        inserted.pop("required_labels", None)
        new["slides"].insert(3, inserted)
        new["version"] = "v2"
        report = oc.compute_impact(old, new)
        self.assertEqual(report["added"], ["P04A"])
        self.assertEqual(report["removed"], [])
        self.assertFalse(report["order_changed"])
        # Existing IDs must not have been renumbered.
        self.assertEqual([s["id"] for s in new["slides"]], ["P01", "P02", "P03", "P04A", "P04"])
        affected = {a["id"] for a in report["affected"]}
        self.assertIn("P04A", affected)
        self.assertIn("P04", affected)

    def test_same_version_change_warns(self):
        new = copy.deepcopy(self.contract)
        new["slides"][0]["claim"] = "改了一句主张但不升版本"
        report = oc.compute_impact(self.contract, new)
        self.assertIn("warning", report)
        self.assertIn("version", report["warning"])

    def test_accessibility_contract_checks_reading_order_and_alt_names(self):
        errors, _ = oc.validate_contract(self.contract, require_accessibility=True)
        self.assertEqual(errors, [])

        broken = copy.deepcopy(self.contract)
        broken["slides"][0].pop("accessibility")
        errors, _ = oc.validate_contract(broken, require_accessibility=True)
        self.assertIn("ACCESSIBILITY_MISSING", [e["code"] for e in errors])

        broken = copy.deepcopy(self.contract)
        broken["slides"][0]["accessibility"]["alt_text"] = {"P01.CHART": "图表说明"}
        errors, _ = oc.validate_contract(broken)
        self.assertIn("ALT_TEXT_NOT_IN_READING_ORDER", [e["code"] for e in errors])

        broken = copy.deepcopy(self.contract)
        broken["slides"][0]["accessibility"]["reading_order"] = ["P01.TITLE", "P01.TITLE"]
        errors, _ = oc.validate_contract(broken)
        self.assertIn("DUPLICATE_READING_ORDER", [e["code"] for e in errors])


if __name__ == "__main__":
    unittest.main(verbosity=2)
