import unittest

from ops.normalize import load_queries, normalize_items
from ops.theater_score import score_theater_state


class NormalizeTests(unittest.TestCase):
    def test_six_shadow_queries_are_present(self):
        data = load_queries()
        ids = [q["id"] for q in data["queries"]]
        self.assertEqual(ids, [
            "dprk_russia_ukraine",
            "europe_ukraine_military",
            "china_chips",
            "iran_middle_east",
            "irgc_cyber_europe",
            "us_infra_probe",
            "wh_north_america_security",
            "wh_central_america_caribbean_security",
            "wh_south_america_security",
        ])
        outlets = {o["id"] for o in data["specialist_outlets"]}
        self.assertTrue({"defense-news", "breaking-defense", "long-war-journal"} <= outlets)
        self.assertFalse(data["feeds_live_composite"])

    def test_normalization_tags_theater_and_keeps_sourced_links(self):
        items = [
            {
                "id": "nk-1",
                "title": "North Korea troops supporting Russia in Ukraine",
                "source": "https://www.aljazeera.com/news/example",
                "source_class": "S3",
            },
            {
                "id": "nk-2",
                "title": "North Korea sets nuclear programme goals",
                "source": "https://www.aljazeera.com/news/example-2",
                "source_class": "S3",
            },
        ]
        out = normalize_items(items)
        self.assertEqual(out[0]["theater"], "b")
        links = out[0]["cross_references"]
        self.assertTrue(any(ref["id"] == "nk-2" and ref["link_type"] == "same-actor" for ref in links))
        for ref in links:
            self.assertTrue(ref.get("source"))

    def test_link_without_classifiable_source_is_dropped_before_scoring(self):
        a = {
            "id": "a",
            "title": "a",
            "theater": "a",
            "source": "https://www.reuters.com/world/example",
            "source_class": "S3",
            "cross_references": [{"id": "b", "link_type": "enables", "source": "https://example.invalid/link"}],
        }
        b = {
            "id": "b",
            "title": "b",
            "theater": "b",
            "source": "https://www.reuters.com/world/example",
            "source_class": "S3",
            "cross_references": [{"id": "c", "link_type": "enables", "source": "https://example.invalid/link"}],
        }
        c = {
            "id": "c",
            "title": "c",
            "theater": "c",
            "source": "https://www.reuters.com/world/example",
            "source_class": "S3",
        }
        result = score_theater_state([a, b, c], index=63)
        self.assertFalse(result["rung_up"])
        self.assertEqual(result["spreading_chains"], [])


if __name__ == "__main__":
    unittest.main()
