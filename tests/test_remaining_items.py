"""Tests for the four remaining items, 16 Dec 2026."""
import copy
import json
import pathlib
import unittest

from ops.enables_links import apply_links, load_links, validate_link
from ops.index_confidence import SCALE, assess
from ops.index_run import run, reference_events, LAST_RECORDED_INDEX
from ops.normalize import load_queries, normalize_items
from ops.theater_score import score_theater_state

# 16 Dec 2026: rung_up needs links whose relationship is established, not a URL alone.
# Test fixture only; not evidence about any real event.
ESTABLISHED = {k: {"status": "established", "basis": "test fixture"} for k in
               ("temporal_ordering", "documented_mechanism", "causal_direction", "material_effect")}
ESTABLISHED["alternative_explanations"] = {"status": "assessed: no credible alternative", "basis": "test fixture"}


ROOT = pathlib.Path(__file__).resolve().parents[1]
LINK = "https://www.reuters.com/world/example"


def ev(ident, theater, **extra):
    item = {"id": ident, "title": ident, "theater": theater, "source": LINK, "source_class": "S3", "cross_references": []}
    item.update(extra)
    return item


class IndexConfidenceTests(unittest.TestCase):
    def test_scale_is_qualitative(self):
        self.assertEqual(SCALE, ("High", "Moderate", "Low", "Insufficient"))

    def test_insufficient_without_gated_evidence(self):
        events = [{"id": "x", "title": "x", "source": "https://unmapped.example/x", "source_class": "S1"}]
        score = score_theater_state(events, index=63)
        self.assertEqual(assess(normalize_items(events), score)["confidence"], "Insufficient")

    def test_low_when_no_claim_checks(self):
        events = [ev(str(i), "a") for i in range(6)]
        score = score_theater_state(events, index=63)
        conf = assess(normalize_items(events), score)
        self.assertEqual(conf["factors"]["analytical_rigour"]["rating"], "Low")
        self.assertEqual(conf["confidence"], "Low")

    def test_high_needs_strong_sources_checks_and_calm(self):
        check = {"result": "supported", "basis": "read source", "checked_by": "analyst"}
        events = [ev(str(i), "a", independent_sources=["https://apnews.com/x" + str(i)], claim_check=check, status="verified") for i in range(6)]
        score = score_theater_state(events, index=63)
        self.assertEqual(assess(normalize_items(events), score)["confidence"], "High")

    def test_confidence_kept_out_of_score(self):
        out = run([ev("a", "a")], use_links=False)
        self.assertNotIn("confidence", out["score"])
        self.assertNotIn("index_confidence", out["score"])
        self.assertIn(out["index_confidence"]["confidence"], SCALE)
        self.assertFalse(out["index_confidence"]["numeric"])
        self.assertEqual(out["score"]["index"], LAST_RECORDED_INDEX)
        self.assertFalse(out["recorded_index_written"])
        self.assertFalse(out["composite_written"])

    def test_rung_finding_gets_its_own_rating(self):
        a = ev("a", "a", cross_references=[{"id": "x", "link_type": "enables", "source": LINK, "relationship_evidence": ESTABLISHED}])
        b = ev("b", "b", cross_references=[{"id": "x", "link_type": "enables", "source": LINK, "relationship_evidence": ESTABLISHED}])
        x = ev("x", "c", action_type="military-deployment", source="https://www.cisa.gov/x")
        events = [a, b, x]
        score = score_theater_state(events, index=63)
        conf = assess(normalize_items(events), score)
        self.assertTrue(score["rung_up"])
        self.assertEqual(conf["rung_finding"][0]["id"], "x")
        self.assertIn(conf["rung_finding"][0]["confidence"], SCALE)
        self.assertEqual(score["index"], 63)


class EnablesLinksTests(unittest.TestCase):
    def setUp(self):
        self.data = load_links()

    def test_every_link_is_documented_cross_theater_enables(self):
        self.assertGreaterEqual(len(self.data["links"]), 1)
        for link in self.data["links"]:
            self.assertEqual(validate_link(link), [], link["id"])
            self.assertNotIn(link["link_type"], ("same-actor", "same-target"))

    def test_validator_refuses_association_and_missing_evidence(self):
        bad = dict(self.data["links"][0], link_type="same-actor")
        self.assertIn("link_type must be enables", validate_link(bad))
        bad = dict(self.data["links"][0], source="https://unmapped.example/x")
        self.assertIn("evidence URL not classifiable", validate_link(bad))
        bad = dict(self.data["links"][0], to_theater="a")
        self.assertIn("must join two different theaters", validate_link(bad))

    def test_apply_does_not_mutate_reference_records(self):
        events = reference_events()
        before = copy.deepcopy(events)
        linked, report = apply_links(events)
        self.assertEqual(events, before)
        self.assertEqual(report["applied"], ["enables-L33-L35"])
        l33 = [e for e in linked if e["id"] == "L33"][0]
        self.assertEqual(l33["cross_references"][-1]["id"], "L35")

    def test_link_survives_normalization_and_does_not_force_rung(self):
        linked, _ = apply_links(reference_events())
        norm = {e["id"]: e for e in normalize_items(linked)}
        self.assertEqual(norm["L33"]["theater"], "a")
        self.assertEqual(norm["L35"]["theater"], "b")
        self.assertTrue(any(r.get("link_id") == "enables-L33-L35" for r in norm["L33"]["cross_references"]))
        score = score_theater_state(linked, index=63)
        self.assertFalse(score["rung_up"])
        self.assertEqual(score["index"], 63)

    def test_reference_files_have_no_enables_links_written(self):
        for name in ("baseline-85.json", "live-90.json"):
            raw = json.loads((ROOT / "ops" / "reference" / name).read_text())
            for item in raw["items"]:
                self.assertFalse(any(r.get("link_type") == "enables" for r in item.get("cross_references") or []))


class ShadowSourceTests(unittest.TestCase):
    def setUp(self):
        self.data = load_queries()
        self.feeds = json.loads((ROOT / "ops" / "feeds.json").read_text())

    def test_two_new_shadow_outlets_per_class(self):
        new = self.data["shadow_outlets_added_2026_12_16"]
        for cls in ("dprk_russia_ukraine", "europe_ukraine_military", "china_chips", "iran_middle_east", "irgc_cyber_europe", "us_infra_probe"):
            self.assertGreaterEqual(len([o for o in new if cls in o["classes"]]), 2, cls)

    def test_new_sources_stay_shadow_and_out_of_live_feeds(self):
        live = json.dumps(self.feeds)
        for o in self.data["shadow_outlets_added_2026_12_16"] + self.data["western_hemisphere_sources"]["sources"]:
            self.assertEqual(o["status"], "shadow")
            self.assertFalse(o["feeds_live_composite"])
            self.assertFalse(o["feeds_frozen_test"])
            self.assertFalse(o["promoted"])
            self.assertNotIn(o["url"], live)
            self.assertTrue(o["feed_check"]["returned_feed_xml"])
            self.assertFalse(o["feed_check"]["articles_opened"])

    def test_queries_widened(self):
        by_id = {q["id"]: q for q in self.data["queries"]}
        for qid, term in (("dprk_russia_ukraine", "KPA"), ("europe_ukraine_military", "coalition of the willing"),
                          ("china_chips", "entity list"), ("iran_middle_east", "Red Sea"),
                          ("irgc_cyber_europe", "Shahid Kaveh"), ("us_infra_probe", "Volt Typhoon")):
            self.assertIn(term, by_id[qid]["query"])
            self.assertIn("query_before_2026_12_16", by_id[qid])
            self.assertEqual(by_id[qid]["status"], "shadow")

    def test_western_hemisphere_security_and_political_sources(self):
        sources = self.data["western_hemisphere_sources"]["sources"]
        for sub in ("central-america-caribbean", "south-america"):
            for kind in ("security", "political"):
                self.assertTrue(any(sub in s["subregions"] and kind in s["wh_coverage"] for s in sources), (sub, kind))
        self.assertFalse(any("usgs" in s["url"] for s in sources))


if __name__ == "__main__":
    unittest.main()
