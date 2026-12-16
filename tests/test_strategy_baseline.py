import json
import unittest
from pathlib import Path

from ops.evidence_gate import gate

NODES = Path(__file__).resolve().parents[1] / "ops" / "reference" / "strategy-baseline" / "strategy-baseline-nodes.json"


class StrategyBaselineTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(NODES.read_text())

    def test_three_documents_stored(self):
        ids = [d["id"] for d in self.data["documents"]]
        self.assertEqual(ids, ["strategy-nss-2025-11", "strategy-nds-2026-01-23", "strategy-nms-2018-description"])

    def test_no_named_indicators_recorded(self):
        for doc in self.data["documents"]:
            self.assertEqual(doc["named_escalation_indicators"], [])
            self.assertEqual(doc["named_warning_conditions"], [])
            self.assertIn("names no indicators", doc["indicators_statement"])

    def test_nearby_conditions_labeled_not_indicators(self):
        for doc in self.data["documents"]:
            for cond in doc["nearby_conditions_not_named_indicators"]:
                self.assertIn("not a named indicator", cond["label"])

    def test_every_node_passes_evidence_gate(self):
        for doc in self.data["documents"]:
            self.assertTrue(gate(doc)["allowed"], doc["id"])

    def test_reference_only(self):
        self.assertFalse(self.data["feeds_live_composite"])
        self.assertFalse(self.data["feeds_frozen_test"])
        self.assertIn("not a weight", self.data["theater_priority_annotation"]["kind"])


if __name__ == "__main__":
    unittest.main()
