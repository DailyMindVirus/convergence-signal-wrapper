import json
import unittest
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


class BackfillStructures(unittest.TestCase):
    def test_dissent_log_records_actor_claim_and_date(self):
        rows = [json.loads(line) for line in (DATA / "dissent-log.jsonl").read_text().splitlines() if line.strip()]
        self.assertGreaterEqual(len(rows), 1)
        for row in rows:
            for key in ("dissent_id", "actor", "item_ids", "claim", "recorded_date"):
                self.assertIn(key, row)
            self.assertTrue(row["actor"])
            self.assertTrue(row["item_ids"])
            self.assertRegex(row["recorded_date"], r"^\d{4}-\d{2}-\d{2}$")

    def test_link_ledger_ties_each_item_to_source_urls(self):
        rows = json.loads((DATA / "link-ledger.json").read_text())
        compiled = json.loads((DATA / "compiled-items-source-class.json").read_text())
        self.assertEqual(len(rows), compiled["items_total"])
        self.assertEqual({r["item_id"] for r in rows}, {r["id"] for r in compiled["items"]})
        for row in rows:
            self.assertIn("source_urls", row)
            self.assertTrue(row["source_urls"])
            for url in row["source_urls"]:
                self.assertTrue(url == "unknown" or url.startswith("http"))

    def test_actor_registry_maps_entities_to_items(self):
        registry = json.loads((DATA / "actor-registry.json").read_text())
        compiled = json.loads((DATA / "compiled-items-source-class.json").read_text())
        seen = []
        for row in registry:
            self.assertIn("entity", row)
            self.assertIn("item_ids", row)
            seen.extend(row["item_ids"])
        self.assertEqual(sorted(seen), sorted(r["id"] for r in compiled["items"]))
        self.assertEqual(len(seen), len(set(seen)))

    def test_source_class_is_recorded_or_unknown(self):
        compiled = json.loads((DATA / "compiled-items-source-class.json").read_text())
        allowed = {"S1", "S2", "S3", "S4", "S5", "unknown"}
        self.assertEqual(len(compiled["items"]), compiled["items_total"])
        for row in compiled["items"]:
            self.assertIn(row["source_class"], allowed)

    def test_hand_tagged_source_class_is_not_all_unknown(self):
        tagged = json.loads((DATA / "compiled-items-source-class-tagged.json").read_text())
        allowed = {"S1", "S2", "S3", "S4", "S5", "unknown"}
        self.assertEqual(tagged["items_total"], 85)
        self.assertEqual(len(tagged["items"]), 85)
        classes = []
        for row in tagged["items"]:
            self.assertIn(row["source_class"], allowed)
            self.assertTrue(row.get("justification"))
            classes.append(row["source_class"])
        self.assertTrue(any(c != "unknown" for c in classes))
        self.assertEqual(len({row["id"] for row in tagged["items"]}), 85)


if __name__ == "__main__":
    unittest.main()
