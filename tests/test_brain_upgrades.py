import json
import unittest
from pathlib import Path

from csw.coordinator import evaluate, source_class_independence, SOURCE_CLASS_INDEPENDENCE
from csw.skeptic import dissent_type, score
from csw.params import load_params

ROOT = Path(__file__).resolve().parent.parent


class BrainUpgrades(unittest.TestCase):
    def test_denial_without_type_gets_sep_weight(self):
        entry = {"claim": "CENTCOM denies the claim", "state": "active", "item_ids": ["A"]}
        self.assertEqual(dissent_type(entry), "SEP")
        params = load_params()
        result = score(params, {"A": 1.0}, [dict(entry, evidence=[{"status": "verified"}])], [])
        self.assertGreater(result["D"], 0.0)
        self.assertEqual(result["d_item"]["A"], 1.0)

    def test_recorded_centcom_denials_carry_sep(self):
        rows = [json.loads(line) for line in (ROOT / "data" / "dissent-log.jsonl").read_text().splitlines() if line.strip()]
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertEqual(row["type"], "SEP")
            self.assertEqual(row["dissent_type"], "SEP")
            self.assertEqual(row["weight"], 1.0)

    def test_ledger_url_ties_corroborate_independent_domains(self):
        params = load_params()
        links = [{"item_id": "A", "source_urls": ["https://one.example/a", "https://two.example/b"]}]
        result = score(params, {"A": 2.0, "B": 2.0}, [], links)
        self.assertEqual(result["corroborated_items"], ["A"])
        self.assertAlmostEqual(result["ledger_corroboration"], 0.5)
        same = [{"item_id": "A", "source_urls": ["https://one.example/a", "https://one.example/b"]}]
        result = score(params, {"A": 1.0}, [], same)
        self.assertEqual(result["ledger_corroboration"], 0.0)

    def test_source_class_changes_independence_and_same_desk_counts_once(self):
        s1 = [
            {"id": "1", "phases": ["P6"], "source": "https://official.example/a", "source_class": "S1"},
            {"id": "2", "phases": ["P6"], "source": "https://agency.example/b", "source_class": "S1"},
        ]
        s5 = [
            {"id": "1", "phases": ["P6"], "source": "https://social.example/a", "source_class": "S5"},
            {"id": "2", "phases": ["P6"], "source": "https://forum.example/b", "source_class": "S5"},
        ]
        one_desk = [
            {"id": "1", "phases": ["P6"], "source": "https://desk.example/a", "source_class": "S3"},
            {"id": "2", "phases": ["P6"], "source": "https://desk.example/b", "source_class": "S3"},
            {"id": "3", "phases": ["P6"], "source": "https://www.desk.example/c", "source_class": "S3"},
        ]
        m1, desks1, _ = source_class_independence(s1, "P6")
        m5, desks5, _ = source_class_independence(s5, "P6")
        md, deskd, _ = source_class_independence(one_desk, "P6")
        self.assertGreater(m1, m5)
        self.assertEqual(deskd, 1)
        self.assertLess(md, m1)
        self.assertGreater(SOURCE_CLASS_INDEPENDENCE["S1"], SOURCE_CLASS_INDEPENDENCE["S5"])

    def test_dissent_can_pull_phase_6(self):
        item = {
            "id": "STOP1", "known_date": "2030-03-01", "event_date": "2030-03-01",
            "title": "Official stop", "country": "US", "sector": "government", "actor": "agency",
            "tags": ["authority-stop"], "status": "verified", "kind": "incident",
            "source": "https://official.example/stop", "source_class": "S1",
        }
        dissent = [{
            "dissent_id": "D1", "as_of": "2030-03-01", "type": "SEP", "weight": 1.0,
            "item_ids": ["STOP1"], "claim": "Agency denies the stop.",
            "evidence": [{"status": "verified"}], "state": "active",
        }]
        base = evaluate([item], "2030-03-01")
        pulled = evaluate([item], "2030-03-01", dissent=dissent)
        self.assertGreater(base["phase_scores"]["P6"], 0)
        self.assertLess(pulled["phase_scores"]["P6"], base["phase_scores"]["P6"])
        self.assertLessEqual(pulled["arc_adj"], base["arc_adj"])

    def test_registry_entity_field_is_accepted(self):
        items = json.loads((ROOT / "examples" / "synthetic-items.json").read_text())["items"]
        registry = [{"entity": "Example", "item_ids": []}]
        rep = evaluate(items, "2030-03-31", registry=registry)
        self.assertIn("arc_adj", rep)


if __name__ == "__main__":
    unittest.main()
