import json
import unittest
from pathlib import Path

from ops.normalize import (
    THEATERS,
    THEATER_LABELS,
    WESTERN_HEMISPHERE_SUBREGIONS,
    load_queries,
    normalize_items,
    tag_theater,
    western_hemisphere_subregion,
)
from ops.theater_score import score_theater_state

# 16 Dec 2026: rung_up needs links whose relationship is established, not a URL alone.
# Test fixture only; not evidence about any real event.
ESTABLISHED = {k: {"status": "established", "basis": "test fixture"} for k in
               ("temporal_ordering", "documented_mechanism", "causal_direction", "material_effect")}
ESTABLISHED["alternative_explanations"] = {"status": "assessed: no credible alternative", "basis": "test fixture"}


ROOT = Path(__file__).resolve().parents[1]
# Five queue records the subregion test needs, copied from a local collection run. Falls back to a live queue if present.
QUEUE = ROOT / "tests" / "fixtures" / "queue-western-hemisphere.json"
if not QUEUE.exists():
    QUEUE = ROOT / "runtime" / "queue.json"
NODES = ROOT / "ops" / "reference" / "strategy-baseline" / "strategy-baseline-nodes.json"

USGS_MINTO = {
    "id": "minto",
    "title": "M 5.2 - 8 km NNW of Minto, Alaska",
    "summary": "Time 2026-12-11 05:00:44 UTC Location 65.228°N 149.400°W Depth 5.00 km",
    "feed": "usgs",
    "url": "https://earthquake.usgs.gov/earthquakes/eventpage/aka2026yltogv",
    "source_class": "S1",
}


def ev(ident, theater, refs=None):
    return {
        "id": ident,
        "title": ident,
        "theater": theater,
        "source": "https://www.reuters.com/world/example",
        "source_class": "S3",
        "cross_references": refs or [],
    }


class WesternHemisphereTheaterTests(unittest.TestCase):
    def test_sixth_theater_is_f_western_hemisphere(self):
        self.assertEqual(THEATERS, ("a", "b", "c", "d", "e", "f"))
        self.assertEqual(THEATER_LABELS["f"], "Western Hemisphere")

    def test_three_subregions_defined(self):
        self.assertEqual(
            WESTERN_HEMISPHERE_SUBREGIONS,
            {
                "north-america": "North America",
                "central-america-caribbean": "Central America / Caribbean",
                "south-america": "South America",
            },
        )

    def test_subregion_tagging(self):
        self.assertEqual(western_hemisphere_subregion(USGS_MINTO), "north-america")
        self.assertEqual(western_hemisphere_subregion({"title": "Haiti: Violences et déplacements à Carrefour et Port-au-Prince"}), "central-america-caribbean")
        self.assertEqual(western_hemisphere_subregion({"title": "Dominican Rep.: Alerta de Dengue"}), "central-america-caribbean")
        self.assertEqual(western_hemisphere_subregion({"title": "Jamaica: Caribbean countries strengthen disaster preparedness"}), "central-america-caribbean")
        self.assertEqual(western_hemisphere_subregion({"title": "Wildfire risk communication in the Peruvian Amazon"}), "south-america")
        self.assertEqual(western_hemisphere_subregion({"title": "Santos port", "country": "Brazil"}), "south-america")
        self.assertIsNone(western_hemisphere_subregion({"title": "Clashes in Baidoa", "summary": "Country: Somalia"}))

    def test_usgs_outside_americas_not_tagged_f(self):
        dingxi = {
            "title": "M 5.4 - 73 km ENE of Dingxi, China",
            "summary": "Location 35.844°N 105.368°E Depth 10.00 km",
            "feed": "usgs",
        }
        self.assertIsNone(western_hemisphere_subregion(dingxi))
        self.assertEqual(tag_theater(dingxi), "c")

    def test_existing_theaters_keep_priority_over_f(self):
        self.assertEqual(tag_theater({"title": "China military exercise", "country": "US"}), "c")
        self.assertEqual(tag_theater({"title": "Iran claims drone attack on Kuwaiti airbase"}), "a")
        self.assertEqual(tag_theater({"title": "North Korea troops supporting Russia in Ukraine"}), "b")

    def test_us_infrastructure_probing_stays_cyber_dimension(self):
        item = {"title": "CISA Adds Two Known Exploited Vulnerabilities to Catalog", "class": "US infrastructure probing"}
        self.assertIsNone(tag_theater(item))

    def test_explicit_f_is_kept(self):
        self.assertEqual(tag_theater({"title": "x", "theater": "f"}), "f")

    def test_normalize_sets_subregion_and_humanitarian_flag(self):
        out = normalize_items([USGS_MINTO, {"id": "haiti", "title": "Haiti: displacement in Port-au-Prince", "feed": "reliefweb"}])
        self.assertEqual(out[0]["theater"], "f")
        self.assertEqual(out[0]["theater_subregion"], "north-america")
        self.assertTrue(out[0]["humanitarian_or_disaster"])
        self.assertEqual(out[1]["theater_subregion"], "central-america-caribbean")
        self.assertTrue(out[1]["humanitarian_or_disaster"])

    def test_queue_western_hemisphere_candidates_tagged(self):
        if not QUEUE.exists():
            self.skipTest("queue.json not present")
        queue = json.loads(QUEUE.read_text())
        tagged = {i["id"][:8]: i for i in normalize_items(queue) if i["theater"] == "f"}
        expected = {
            "46098005": "north-america",
            "ead85682": "central-america-caribbean",
            "8e33116f": "central-america-caribbean",
            "4e91a2c5": "central-america-caribbean",
            "0a9eaa0b": "south-america",
        }
        for prefix, sub in expected.items():
            self.assertIn(prefix, tagged, prefix)
            self.assertEqual(tagged[prefix]["theater_subregion"], sub)
        self.assertFalse(any(i["feed"] == "cisa" for i in tagged.values()))

    def test_shadow_queries_mapped_and_added(self):
        data = load_queries()
        self.assertEqual(data["status"], "shadow")
        self.assertFalse(data["feeds_live_composite"])
        self.assertFalse(data["feeds_frozen_test"])
        by_id = {q["id"]: q for q in data["queries"]}
        self.assertEqual(by_id["us_infra_probe"]["theater"], "f")
        self.assertEqual(by_id["us_infra_probe"]["subregion"], "north-america")
        for qid, sub in (
            ("wh_north_america_security", "north-america"),
            ("wh_central_america_caribbean_security", "central-america-caribbean"),
            ("wh_south_america_security", "south-america"),
        ):
            self.assertEqual(by_id[qid]["theater"], "f")
            self.assertEqual(by_id[qid]["subregion"], sub)
        for qid, theater in (("dprk_russia_ukraine", "b"), ("europe_ukraine_military", "b"), ("china_chips", "c"), ("iran_middle_east", "a"), ("irgc_cyber_europe", "b")):
            self.assertEqual(by_id[qid]["theater"], theater)

    def test_adding_f_events_does_not_move_index_or_force_rung(self):
        events = [ev("a", "a"), ev("b", "b"), dict(USGS_MINTO), {"id": "haiti", "title": "Haiti displacement"}]
        result = score_theater_state(events, index=63)
        self.assertEqual(result["index"], 63)
        self.assertFalse(result["rung_up"])
        self.assertEqual(result["rungs_up"], 0)
        self.assertIsNone(result["numeric_rung_size"])

    def test_f_counts_as_a_distinct_theater_only_with_documented_enables(self):
        link = {"link_type": "enables", "source": "https://www.reuters.com/world/example", "relationship_evidence": ESTABLISHED}
        a = ev("a", "a", [dict(link, id="b")])
        b = ev("b", "b", [dict(link, id="f1")])
        f1 = ev("f1", "f")
        # 16 Dec 2026: the bare chain is detection only; f counts as the third theater
        # when its event is a documented action.
        self.assertFalse(score_theater_state([a, b, f1], index=63)["rung_up"])
        self.assertTrue(score_theater_state([a, b, f1], index=63)["chain_signal"])
        f1["action_type"] = "infrastructure-takeover"
        self.assertTrue(score_theater_state([a, b, f1], index=63)["rung_up"])
        same = ev("f2", "f")
        b2 = ev("b", "b", [dict(link, id="f2")])
        # a -> b -> f2 plus association only: three events but the walk needs enables; covered above.
        assoc = ev("a", "a", [{"id": "b", "link_type": "same-actor", "source": "https://www.reuters.com/world/example"}])
        self.assertFalse(score_theater_state([assoc, b2, same], index=63)["rung_up"])

    def test_strategy_baseline_names_no_indicators(self):
        data = json.loads(NODES.read_text())
        for doc in data["documents"]:
            self.assertEqual(doc["named_escalation_indicators"], [])
            self.assertEqual(doc["named_warning_conditions"], [])


if __name__ == "__main__":
    unittest.main()

class NatoSubstringTests(unittest.TestCase):
    def test_nato_does_not_match_inside_coordinators(self):
        item = {"title": "World: Leadership in Humanitarian Action: Handbook for Humanitarian Coordinators (2027 Edition)"}
        self.assertNotEqual(tag_theater(item), "b")

    def test_nato_and_suffixes_still_match_theater_b(self):
        self.assertEqual(tag_theater({"title": "NATO summit"}), "b")
        self.assertEqual(tag_theater({"title": "Russian forces move"}), "b")
        self.assertEqual(tag_theater({"title": "European Commission maintenance explanation"}), "b")
