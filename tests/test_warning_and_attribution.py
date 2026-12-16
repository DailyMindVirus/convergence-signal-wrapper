import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SCAN = ROOT / "warnings" / "check_public_warnings.py"


def load_scan():
    spec = importlib.util.spec_from_file_location("check_public_warnings", SCAN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class WarningScanFullText(unittest.TestCase):
    def test_full_article_can_flag_when_headline_does_not(self):
        scan = load_scan()
        headline = "Microsoft president says an AI accident could hit critical infrastructure within 60 days"
        article = (
            "Smith predicted that the most likely near-term accident would be a "
            "cyber-based disruption of critical infrastructure, such as the water supply, "
            "food chain, or electrical grid. That could happen in the next 60 days."
        )
        headline_hit, _ = scan.classify({"text": headline})
        self.assertFalse(headline_hit)

        def fake_fetch(url):
            return article, "full"

        decided, basis, status = scan.decide_text({"text": headline, "url": "https://example.com/article"}, fetch=fake_fetch)
        self.assertEqual(basis, "full")
        hit, windows = scan.classify({"text": decided})
        self.assertTrue(hit)
        self.assertTrue(windows)

    def test_falls_back_to_headline_when_page_fails(self):
        scan = load_scan()
        headline = "AI cyberattack could disrupt critical infrastructure within 60 days"

        def fake_fetch(url):
            return None, "error: URLError"

        decided, basis, status = scan.decide_text({"text": headline, "url": "https://example.com/blocked"}, fetch=fake_fetch)
        self.assertEqual(basis, "headline_or_snippet")
        self.assertEqual(decided, headline)
        hit, _ = scan.classify({"text": decided})
        self.assertTrue(hit)


class ActorAttribution(unittest.TestCase):
    def test_previously_unknown_items_were_reviewed(self):
        review = json.loads((DATA / "actor-attribution-review.json").read_text())
        self.assertEqual(review["reviewed"], 75)
        self.assertEqual(len(review["items"]), 75)
        self.assertEqual(review["changed"] + review["still_unknown"], 75)
        self.assertGreater(review["changed"], 0)
        for row in review["items"]:
            self.assertTrue(row["justification"])
            self.assertIn("actor", row)

    def test_registry_still_covers_each_item_once(self):
        registry = json.loads((DATA / "actor-registry.json").read_text())
        compiled = json.loads((DATA / "compiled-items-source-class.json").read_text())
        seen = []
        for row in registry:
            seen.extend(row["item_ids"])
        self.assertEqual(sorted(seen), sorted(r["id"] for r in compiled["items"]))
        self.assertEqual(len(seen), len(set(seen)))
        unknown = [r for r in registry if r["entity"] == "unknown"]
        self.assertEqual(len(unknown), 1)
        self.assertLess(unknown[0]["item_count"], 75)


class WarningScanColocation(unittest.TestCase):
    def test_conditions_must_be_in_same_paragraph_or_within_100_words(self):
        scan = load_scan()
        close = (
            "A cyberattack could disrupt critical infrastructure, including the power grid, "
            "within 60 days."
        )
        hit, windows = scan.classify({"text": close})
        self.assertTrue(hit)
        self.assertTrue(windows)

        filler = " ".join(["background"] * 140)
        far = (
            "Officials discussed a cyber incident.\n\n"
            + filler
            + "\n\nThe power grid and water supply face disruption.\n\n"
            + filler
            + "\n\nThe review is due within 60 days."
        )
        far_hit, _ = scan.classify({"text": far})
        self.assertFalse(far_hit)

        same_paragraph = (
            "A cyberattack was discussed. "
            + " ".join(["note"] * 30)
            + " It could disrupt the power grid within 60 days."
        )
        same_hit, _ = scan.classify({"text": same_paragraph})
        self.assertTrue(same_hit)


if __name__ == "__main__":
    unittest.main()
