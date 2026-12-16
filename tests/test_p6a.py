import json
import unittest
from pathlib import Path

from csw.coordinator import evaluate
from csw.params import load_params
from csw.precursor import MAX_POINTS, PRECURSORS, score_p6a

ROOT = Path(__file__).resolve().parents[1]


def _item(i, tags, kind="incident"):
    return {
        "id": "P6A%d" % i,
        "known_date": "2026-12-15",
        "event_date": "2026-12-15",
        "title": "precursor item %d" % i,
        "country": "n/a",
        "sector": "finance",
        "actor": "unattributed",
        "tags": tags,
        "status": "verified",
        "kind": kind,
        "source": "https://example.invalid/p6a/%d" % i,
        "source_class": "S1",
        "event_key": "p6a-%d" % i,
    }


class P6aChecklist(unittest.TestCase):
    def test_eight_precursors_thirteen_points_flow_is_one(self):
        self.assertEqual(len(PRECURSORS), 8)
        self.assertEqual(MAX_POINTS, 13)
        flow = [points for key, tag, points in PRECURSORS if key == "abnormal_money_or_market_flows"]
        self.assertEqual(flow, [1])

    def test_flow_alone_cannot_reach_line(self):
        scored = score_p6a([_item(1, ["precursor-abnormal-flows"])])
        self.assertEqual(scored["points"], 1)
        self.assertFalse(scored["detected"])

    def test_six_points_and_two_precursors_detects(self):
        scored = score_p6a([
            _item(1, ["precursor-partial-local-stops"]),
            _item(2, ["precursor-emergency-support"]),
            _item(3, ["precursor-abnormal-flows"]),
        ])
        # 3 + 2 + 1 = 6, three distinct precursors
        self.assertEqual(scored["points"], 6)
        self.assertEqual(scored["distinct_precursors"], 3)
        self.assertTrue(scored["detected"])

    def test_six_points_from_one_precursor_does_not_detect(self):
        # No single precursor is worth 6, so repeat the 3-point stops precursor.
        scored = score_p6a([
            _item(1, ["precursor-partial-local-stops"]),
            _item(2, ["precursor-partial-local-stops"]),
        ])
        self.assertEqual(scored["points"], 3)
        self.assertEqual(scored["distinct_precursors"], 1)
        self.assertFalse(scored["detected"])

    def test_repeated_flow_episode_counts_once(self):
        scored = score_p6a([
            _item(1, ["precursor-abnormal-flows"]),
            _item(2, ["precursor-abnormal-flows"]),
        ])
        self.assertEqual(scored["points"], 1)

    def test_access_outage_does_not_earn_flow_point(self):
        scored = score_p6a([_item(1, ["precursor-abnormal-flows", "access-outage"])])
        self.assertEqual(scored["points"], 0)

    def test_p6a_does_not_change_arc_or_ceiling(self):
        params = load_params()
        base_items = json.loads((ROOT / "examples" / "synthetic-items.json").read_text())
        if isinstance(base_items, dict):
            base_items = base_items["items"]
        plain = evaluate(base_items, "2030-03-31", params=params)
        tagged = []
        for it in base_items:
            it = dict(it)
            it["tags"] = list(it.get("tags") or []) + ["precursor-partial-local-stops"]
            tagged.append(it)
        # Add a second precursor so the checklist can be detected without touching phases.
        extra = _item(99, ["precursor-emergency-support", "precursor-denial-to-restriction", "precursor-same-day-sectors"])
        extra["known_date"] = "2030-03-31"
        extra["event_date"] = "2030-03-31"
        scored = evaluate(tagged + [extra], "2030-03-31", params=params)
        self.assertEqual(scored["arc_adj"], plain["arc_adj"])
        self.assertEqual(scored["phase_scores"], plain["phase_scores"])
        self.assertEqual(scored["band"], plain["band"])
        self.assertEqual(scored["arc_ceiling_without_p6"], 70.0)
        self.assertFalse(scored["p6a"]["folded_into_arc"])
        self.assertTrue(scored["p6a"]["detected"])
        self.assertTrue(scored["phase_counts"]["P6a_is_not_a_phase_count"])
        self.assertEqual(scored["phase_counts"]["P6"], plain["phase_counts"]["P6"])


if __name__ == "__main__":
    unittest.main()
