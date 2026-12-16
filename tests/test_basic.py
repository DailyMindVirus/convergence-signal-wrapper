import json, math, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from csw.params import load_params
from csw.coordinator import evaluate
from csw.phases import saturate, decay
from csw.items import integrity_scan, dedupe, point_in_time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = load_params()


def ex(name):
    with open(os.path.join(ROOT, "examples", name), encoding="utf-8") as f:
        return f.read()


class Basics(unittest.TestCase):
    def test_phase_weights(self):
        w = {p: P["phases"][p]["weight"] for p in P["phases"]}
        self.assertAlmostEqual(sum(w[p] for p in ("P1", "P2", "P3", "P4", "P5")), 0.70)
        self.assertAlmostEqual(sum(w.values()), 1.0)

    def test_single_item_saturation(self):
        self.assertAlmostEqual(round(saturate(P, "P5", 1.0), 1), 39.3)
        self.assertAlmostEqual(round(saturate(P, "P6", 1.0), 1), 63.2)
        self.assertAlmostEqual(round(saturate(P, "P6", 0.5), 1), 39.3)

    def test_decay(self):
        self.assertAlmostEqual(round(decay(P, 32, "P1", "verified"), 3), 0.205)
        self.assertAlmostEqual(decay(P, 7, "P2", "claimed"), 0.5)

    def test_integrity_scan_counts_not_stores(self):
        r = integrity_scan("plain text \u200b with hidden char")
        self.assertEqual(r["invisible_chars"], 1)
        self.assertTrue(r["quarantine"])
        self.assertNotIn("text", r)


class Example(unittest.TestCase):
    def setUp(self):
        self.items = json.loads(ex("synthetic-items.json"))["items"]
        self.reg = json.loads(ex("synthetic-registry.json"))
        self.dis = [json.loads(l) for l in ex("synthetic-dissent.jsonl").splitlines() if l.strip()]
        self.links = json.loads(ex("synthetic-links.json"))

    def run_ex(self, **kw):
        return evaluate(self.items, "2030-03-31", registry=self.reg, **kw)

    def test_dedup_keeps_and_links_same_event_key(self):
        # 16 Dec 2026 rule: same-event reports are no longer merged; both stay scored and linked.
        rep = self.run_ex()
        self.assertEqual(rep["items_in"], rep["items_after_dedup"])
        self.assertEqual(rep["merges"], [])
        self.assertIn({"from": "SYN22", "to": "SYN21", "link_type": "duplicate",
                       "basis": "same event_key syn-event-1"}, rep["duplicate_links"])

    def test_no_hindsight(self):
        known = point_in_time(self.items, "2030-03-01", P)
        self.assertTrue(all(i["known_date"] <= "2030-03-01" for i in known))

    def test_gate_without_p6(self):
        rep = self.run_ex()
        self.assertEqual(rep["phase_scores"]["P6"], 0.0)
        self.assertFalse(rep["gate_met"])
        self.assertNotEqual(rep["band"], "ESCALATION-THRESHOLD")

    def test_dissent_only_lowers(self):
        base = self.run_ex()
        withd = self.run_ex(dissent=self.dis, links=self.links)
        self.assertLessEqual(withd["arc_adj"], base["arc_raw"])
        self.assertAlmostEqual(base["arc_raw"], withd["arc_raw"])
        self.assertGreaterEqual(withd["M"], 0.5)
        self.assertEqual(base["M"], 1.0)

    def test_templates_isolated_and_present(self):
        rep = self.run_ex()
        ids = {t["template"] for t in rep["templates"]}
        self.assertEqual(ids, {"ai-misuse-warning", "pandemic-tabletop"})
        pandemic = next(t for t in rep["templates"] if t["template"] == "pandemic-tabletop")
        self.assertTrue(pandemic["shape_only"] or pandemic["band"] == "low")

    def test_mass_conservation(self):
        rep = self.run_ex()
        for aw in rep["workers"]["actor"]:
            for a in aw["assignments"]:
                self.assertLessEqual(a["weight"], 1.0)


if __name__ == "__main__":
    unittest.main()
