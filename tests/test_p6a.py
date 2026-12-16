import json
import unittest
from pathlib import Path

from csw.coordinator import evaluate
from csw.params import load_params
from csw.precursor import MAX_POINTS, PRECURSORS, score_p6a

ROOT = Path(__file__).resolve().parents[1]


def _item(i, tags, kind="incident", **kw):
    d = {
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
    d.update(kw)
    return d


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


class P6aSafeguards(unittest.TestCase):
    def _run(self, items, asof="2026-12-15"):
        return evaluate(items, asof, params=load_params())["p6a"]

    def test_old_evidence_outside_ten_day_window_does_not_trigger(self):
        scored = self._run([
            _item(1, ["precursor-partial-local-stops"], known_date="2025-01-01", event_date="2025-01-01"),
            _item(2, ["precursor-emergency-support"], known_date="2025-01-01", event_date="2025-01-01"),
            _item(3, ["precursor-abnormal-flows"], known_date="2025-01-01", event_date="2025-01-01"),
        ])
        self.assertEqual(scored["points"], 0)
        self.assertFalse(scored["detected"])

    def test_earlier_waves_may_be_older_than_ten_days(self):
        old = _item(1, ["precursor-earlier-waves"], known_date="2025-01-01", event_date="2025-01-01")
        recent_a = _item(2, ["precursor-partial-local-stops"])
        recent_b = _item(3, ["precursor-emergency-support"])
        scored = self._run([old, recent_a, recent_b])
        # 1 + 3 + 2 = 6, and earlier waves is the allowed older precursor
        self.assertEqual(scored["points"], 6)
        self.assertTrue(scored["detected"])

    def test_denied_evidence_does_not_trigger(self):
        scored = self._run([
            _item(1, ["precursor-partial-local-stops"], status="denied"),
            _item(2, ["precursor-emergency-support"], status="denied"),
            _item(3, ["precursor-abnormal-flows"], status="denied"),
        ])
        self.assertEqual(scored["points"], 0)
        self.assertFalse(scored["detected"])

    def test_unverified_evidence_does_not_trigger_without_a_verified_record(self):
        scored = self._run([
            _item(1, ["precursor-partial-local-stops"], status="unverified", source_class="S5"),
            _item(2, ["precursor-emergency-support"], status="unverified", source_class="S5"),
            _item(3, ["precursor-abnormal-flows"], status="unverified", source_class="S5"),
        ])
        self.assertEqual(scored["points"], 6)
        self.assertEqual(scored["verified_records"], 0)
        self.assertFalse(scored["detected"])

    def test_context_only_records_do_not_score(self):
        scored = self._run([
            _item(1, ["precursor-partial-local-stops"], kind="context"),
            _item(2, ["precursor-emergency-support"], kind="context"),
            _item(3, ["precursor-abnormal-flows"], kind="context"),
        ])
        self.assertEqual(scored["points"], 0)
        self.assertFalse(scored["detected"])

    def test_one_record_with_all_tags_does_not_trigger(self):
        tags = [tag for _, tag, _ in PRECURSORS]
        scored = self._run([_item(1, tags)])
        self.assertEqual(scored["points"], 13)
        self.assertEqual(scored["distinct_records"], 1)
        self.assertFalse(scored["detected"])

    def test_three_verified_recent_precursors_still_trigger(self):
        scored = self._run([
            _item(1, ["precursor-partial-local-stops"]),
            _item(2, ["precursor-emergency-support"]),
            _item(3, ["precursor-abnormal-flows"]),
        ])
        self.assertEqual(scored["points"], 6)
        self.assertTrue(scored["detected"])


class P6aAccumulationWarning(unittest.TestCase):
    def _run(self, items, asof="2026-12-15"):
        return evaluate(items, asof, params=load_params())

    def test_five_items_of_one_precursor_in_window_flags_accumulation(self):
        items = [_item(i, ["precursor-partial-local-stops"]) for i in range(1, 6)]
        scored = self._run(items)["p6a"]
        self.assertTrue(scored["accumulation_warning"])
        self.assertEqual(scored["accumulation_threshold"], 5)
        self.assertEqual(scored["accumulation_types"][0]["precursor"], "partial_or_local_stops_stacking")
        self.assertEqual(scored["accumulation_types"][0]["item_count"], 5)
        self.assertTrue(scored["accumulation_review_only"])
        self.assertFalse(scored["accumulation_triggers_escalation"])

    def test_fewer_than_five_items_of_one_precursor_does_not_flag(self):
        items = [_item(i, ["precursor-partial-local-stops"]) for i in range(1, 5)]
        scored = self._run(items)["p6a"]
        self.assertFalse(scored["accumulation_warning"])
        self.assertEqual(scored["accumulation_types"], [])

    def test_accumulation_flag_does_not_change_arc_or_detection(self):
        params = load_params()
        base_items = json.loads((ROOT / "examples" / "synthetic-items.json").read_text())
        if isinstance(base_items, dict):
            base_items = base_items["items"]
        plain = evaluate(base_items, "2030-03-31", params=params)
        stacked = []
        for i in range(1, 6):
            extra = _item(200 + i, ["precursor-partial-local-stops"])
            extra["known_date"] = "2030-03-31"
            extra["event_date"] = "2030-03-31"
            stacked.append(extra)
        flagged = evaluate(base_items + stacked, "2030-03-31", params=params)
        self.assertTrue(flagged["p6a"]["accumulation_warning"])
        self.assertEqual(flagged["arc_adj"], plain["arc_adj"])
        self.assertEqual(flagged["phase_scores"], plain["phase_scores"])
        self.assertEqual(flagged["band"], plain["band"])
        self.assertEqual(flagged["gate_met"], plain["gate_met"])
        # One precursor type, even stacked, does not meet the two-precursor detection rule.
        self.assertEqual(flagged["p6a"]["points"], 3)
        self.assertFalse(flagged["p6a"]["detected"])
        self.assertEqual(flagged["p6a"]["detected"], plain["p6a"]["detected"])
        self.assertFalse(flagged["p6a"]["folded_into_arc"])

    def test_two_precursors_each_below_five_do_not_flag_accumulation(self):
        items = [
            _item(1, ["precursor-partial-local-stops"]),
            _item(2, ["precursor-partial-local-stops"]),
            _item(3, ["precursor-partial-local-stops"]),
            _item(4, ["precursor-partial-local-stops"]),
            _item(5, ["precursor-emergency-support"]),
            _item(6, ["precursor-emergency-support"]),
            _item(7, ["precursor-emergency-support"]),
            _item(8, ["precursor-emergency-support"]),
        ]
        scored = self._run(items)["p6a"]
        self.assertFalse(scored["accumulation_warning"])
        self.assertEqual(scored["distinct_precursors"], 2)
        # 3 + 2 = 5, below the 6-point line, so detection stays off.
        self.assertFalse(scored["detected"])
