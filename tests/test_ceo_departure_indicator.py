import json
import pathlib
import tempfile
import unittest

from ops.calibration_indicators import calibration_report, evaluate_ceo_departure_peak


def node(counts, source="https://www.challengergray.com/blog/ceo-exits-fall-in-october-rate-of-new-women-ceos-nears-record/", source_class="S3"):
    return {
        "id": "ceo-departure-peaks",
        "name": "CEO executive departure peaks",
        "class": "calibration",
        "source": source,
        "source_class": source_class,
        "monthly_counts": counts,
    }


class CeoDepartureIndicatorTests(unittest.TestCase):
    def test_spike_above_threshold_is_recorded_and_surfaced_without_altering_scores(self):
        counts = {f"2025-{m:02d}": 100 for m in range(1, 13)}
        counts["2026-01"] = 400
        spike = evaluate_ceo_departure_peak(node(counts), "2026-01")
        self.assertTrue(spike["spike"])
        self.assertTrue(spike["surfaced"])
        self.assertEqual(spike["class"], "calibration")
        self.assertFalse(spike["moves_composite"])
        self.assertFalse(spike["moves_index"])

        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "indicators.json"
            path.write_text(json.dumps({"indicators": [node(counts)]}))
            report = calibration_report(path, month="2026-01")
        self.assertEqual(len(report["surfaced"]), 1)
        self.assertEqual(report["surfaced"][0]["count"], 400)
        self.assertFalse(report["moves_composite"])
        self.assertFalse(report["moves_index"])

    def test_october_2026_is_not_a_spike(self):
        from ops.calibration_indicators import load_indicators
        stored = load_indicators()["indicators"][0]
        result = evaluate_ceo_departure_peak(stored, "2026-10")
        self.assertEqual(result["count"], 109)
        self.assertFalse(result["spike"])
        self.assertFalse(result["surfaced"])

    def test_unclassified_source_is_not_surfaced(self):
        counts = {f"2025-{m:02d}": 100 for m in range(1, 13)}
        counts["2026-01"] = 400
        result = evaluate_ceo_departure_peak(
            node(counts, source="https://example.invalid/ceo", source_class="unknown"),
            "2026-01",
        )
        self.assertEqual(result["evidence_gate"], "insufficient evidence")
        self.assertFalse(result["spike"])
        self.assertFalse(result["surfaced"])


if __name__ == "__main__":
    unittest.main()
