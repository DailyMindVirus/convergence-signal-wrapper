import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from strengthening import base_rate, load_example, source_independence, weight_sensitivity

ASOF = "2030-03-31"


class Strengthening(unittest.TestCase):
    def test_source_independence_no_single_outlet_drives_a_phase(self):
        items, dissent, links, registry = load_example()
        result = source_independence(items, ASOF, dissent=dissent, links=links, registry=registry)
        self.assertTrue(result["no_single_outlet_reproduces_a_phase"])
        self.assertEqual(result["alone_reproduces"], [])

    def test_weight_sensitivity_sweep_covers_each_weight(self):
        items, dissent, links, registry = load_example()
        result = weight_sensitivity(items, ASOF, dissent=dissent, links=links, registry=registry)
        seen = {(row["weight"], row["shift"]) for row in result["rows"]}
        expected = {(phase, shift) for phase in ("P1", "P2", "P3", "P4", "P5", "P6") for shift in (-0.05, 0.05)}
        self.assertEqual(seen, expected)
        self.assertEqual(len(result["rows"]), 12)

    def test_base_rate_quiet_periods_stay_quiet(self):
        items, _, _, _ = load_example()
        context = [item for item in items if item.get("kind") != "incident"]
        result = base_rate([
            {"case": "empty", "as_of": "2026-11-01", "items": []},
            {"case": "context-only-example", "as_of": ASOF, "items": context},
        ])
        self.assertEqual(result["pattern_hits"], 0)
        self.assertTrue(all(row["incidents_known"] == 0 for row in result["rows"]))
        self.assertTrue(all(row["band"] == "BASELINE" for row in result["rows"]))


if __name__ == "__main__":
    unittest.main()
