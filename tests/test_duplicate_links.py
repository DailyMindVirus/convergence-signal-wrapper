"""Duplicate-handling rule (16 Dec 2026): duplicates and near-duplicates are scored and
cross-linked, never merged or dropped; the originating action drives the arc; a response or
confirmation is scored on its own and linked; context items never score."""
import copy, json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from csw.coordinator import evaluate
from csw.items import dedupe, link_duplicates, response_relation, point_in_time
from csw.params import load_params
from ops.semantic_dedupe import semantic_matches

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = load_params()


def uk_items():
    with open(os.path.join(ROOT, "examples", "uk-fsb-centre16-items-2026-12-16.json"), encoding="utf-8") as f:
        return json.load(f)["items"]


def item(ident, **kw):
    base = dict(id=ident, known_date="2026-12-10", event_date="2026-12-10", title="Synthetic " + ident,
                country="Country A", sector="energy", actor="unattributed", tags=["intrusion"],
                status="verified", kind="incident", source="https://news-a.example/" + ident, source_class="S2")
    base.update(kw)
    return base


def contributors(rep, phase):
    return [c["id"] for c in rep["workers"][phase]["contributions"]] if "workers" in rep else None


class UKFSBCentre16(unittest.TestCase):
    def setUp(self):
        self.rep = evaluate(uk_items(), "2026-12-16")

    def test_scores_unchanged_from_attached_score(self):
        r = self.rep
        self.assertEqual(r["arc_adj"], 8.6)
        self.assertEqual(r["band"], "BASELINE")
        self.assertEqual(r["verdict"], "UNRESOLVED")
        self.assertEqual(r["phase_scores"]["P2"], 11.0)
        self.assertEqual(r["phase_scores"]["P5"], 37.4)
        self.assertEqual((r["items_in"], r["items_after_dedup"], r["merges"]), (3, 3, []))

    def test_attack_drives_arc_and_sanctions_link_as_response(self):
        r = self.rep
        self.assertEqual(r["arc_drivers"], ["UK-RU-ENERGY-2026-06"])
        self.assertEqual(r["item_roles"]["UK-RU-ENERGY-2026-06"], "originating-action")
        self.assertEqual(r["item_roles"]["UK-RU-SANCTIONS-2026-12"], "response")
        self.assertEqual([(l["from"], l["to"], l["link_type"]) for l in r["duplicate_links"]],
                         [("UK-RU-SANCTIONS-2026-12", "UK-RU-ENERGY-2026-06", "response-to")])

    def test_poland_context_does_not_score(self):
        r = self.rep
        self.assertEqual(r["item_roles"]["POLAND-ENERGY-2025-12"], "context")
        ctx = [c for c in r["context_items"] if c["id"] == "POLAND-ENERGY-2025-12"][0]
        self.assertFalse(ctx["scored"])
        self.assertIn("different geography", ctx["related"][0]["why_context"])
        self.assertNotIn("POLAND-ENERGY-2025-12", r["arc_drivers"])
        self.assertFalse(any("POLAND-ENERGY-2025-12" in (l["from"], l["to"]) for l in r["duplicate_links"]))
        without = evaluate([i for i in uk_items() if i["id"] != "POLAND-ENERGY-2025-12"], "2026-12-16")
        self.assertEqual(without["phase_scores"], r["phase_scores"])
        self.assertEqual(without["arc_adj"], r["arc_adj"])

    def test_both_scored_items_count_in_their_phases(self):
        known = point_in_time(uk_items(), "2026-12-16", P)
        phases = {i["id"]: i["phases"] for i in known}
        self.assertIn("P2", phases["UK-RU-ENERGY-2026-06"])
        self.assertIn("P5", phases["UK-RU-SANCTIONS-2026-12"])
        self.assertEqual(phases["POLAND-ENERGY-2025-12"], [])

    def test_semantic_screen_labels_attack_and_sanctions_keep_separate(self):
        items = uk_items()
        refs = [("current", items[1])]
        m = semantic_matches(items[0], refs)
        self.assertTrue(m, "screen still suggests the pair")
        self.assertTrue(m[0]["keep_separate"])
        self.assertEqual(m[0]["originating_action"], "UK-RU-ENERGY-2026-06")
        self.assertEqual(m[0]["response_item"], "UK-RU-SANCTIONS-2026-12")
        self.assertEqual(m[0]["match"], "possible duplicate")


class DuplicateRule(unittest.TestCase):
    def test_dedupe_never_merges_or_drops(self):
        a, b = item("a", event_key="k"), item("b", event_key="k", status="claimed")
        clean, log = dedupe([a, b])
        self.assertEqual([i["id"] for i in clean], ["a", "b"])
        self.assertEqual(log, [])

    def test_identical_duplicates_both_score_and_link(self):
        a = item("a", event_key="k", known_date="2026-12-09")
        b = item("b", event_key="k", source="https://news-b.example/b")
        rep = evaluate([a, b], "2026-12-16")
        self.assertEqual(rep["items_after_dedup"], 2)
        self.assertEqual(rep["item_roles"], {"a": "originating-action", "b": "duplicate-report"})
        self.assertEqual(rep["duplicate_links"][0]["link_type"], "duplicate")
        solo = evaluate([a], "2026-12-16")
        self.assertGreater(rep["phase_scores"]["P2"], solo["phase_scores"]["P2"], "both reports score")

    def test_near_duplicate_without_event_key(self):
        a = item("a", actor="Example Actor", event_date="2026-12-08")
        b = item("b", actor="Example Actor", event_date="2026-12-10", known_date="2026-12-11")
        rep = evaluate([a, b], "2026-12-16")
        self.assertEqual([(l["from"], l["to"], l["link_type"]) for l in rep["duplicate_links"]],
                         [("b", "a", "near-duplicate")])
        self.assertEqual(rep["items_after_dedup"], 2)

    def test_near_duplicate_needs_same_country(self):
        a = item("a", actor="Example Actor")
        b = item("b", actor="Example Actor", country="Country B")
        self.assertEqual(link_duplicates([a, b])["links"], [])

    def test_response_never_becomes_originating_action(self):
        act = item("act", actor="Example Actor", event_date="2026-06-01", title="Example Actor intrusion")
        resp = item("resp", actor="Country A", tags=["institutional-emergency"], event_date="2026-12-10",
                    title="Country A sanctions Example Actor", event_key="r")
        echo = item("resp2", actor="Country A", tags=["institutional-emergency"], event_date="2026-12-10",
                    known_date="2026-12-11", title="Country A sanctions Example Actor (second outlet)", event_key="r")
        out = link_duplicates([resp, echo, act])
        self.assertEqual(out["arc_drivers"], ["act"])
        self.assertEqual(out["roles"]["resp"], "response")
        self.assertEqual(out["roles"]["resp2"], "response")
        self.assertNotEqual(out["roles"].get("resp"), "originating-action")

    def test_response_before_action_is_not_linked(self):
        act = item("act", actor="Example Actor", event_date="2026-12-10")
        early = item("early", actor="Country A", event_date="2026-12-01", title="Country A sanctions Example Actor")
        self.assertEqual(link_duplicates([act, early])["links"], [])

    def test_explicit_confirmation(self):
        act = item("act", actor="Example Actor")
        conf = item("conf", actor="Agency B", title="Agency note", responds_to="act", role="confirmation")
        out = link_duplicates([act, conf])
        self.assertEqual(out["roles"], {"act": "originating-action", "conf": "confirmation"})
        self.assertEqual(out["links"][0]["link_type"], "confirms")

    def test_confirmation_wording_inferred(self):
        act = item("act", actor="Example Actor", event_date="2026-11-01")
        conf = item("conf", actor="Country A", event_date="2026-12-01",
                    title="Country A attributes the November attack to Example Actor")
        self.assertEqual(response_relation(act, conf)[0], "confirmation")

    def test_links_do_not_change_scores(self):
        act = item("act", actor="Example Actor", event_date="2026-06-01", tags=["intrusion", "ics-ot-sabotage"])
        resp = item("resp", actor="Country A", tags=["institutional-emergency"], event_date="2026-12-10",
                    title="Country A sanctions Example Actor")
        unlinked = dict(resp, title="Country A emergency notice")  # same fields, no link inferred
        r1, r2 = evaluate([act, resp], "2026-12-16"), evaluate([act, unlinked], "2026-12-16")
        self.assertTrue(r1["duplicate_links"])
        self.assertFalse(r2["duplicate_links"])
        self.assertEqual(r1["phase_scores"], r2["phase_scores"])
        self.assertEqual(r1["arc_adj"], r2["arc_adj"])

    def test_context_same_geography_still_not_promoted(self):
        act = item("act", actor="Example Actor")
        ctx = item("ctx", actor="Example Actor", kind="context", tags=["intrusion"])
        rep = evaluate([act, ctx], "2026-12-16")
        self.assertEqual(rep["item_roles"]["ctx"], "context")
        self.assertFalse(rep["context_items"][0]["scored"])
        self.assertEqual(rep["phase_scores"], evaluate([act], "2026-12-16")["phase_scores"])

    def test_input_items_not_mutated(self):
        items = uk_items()
        before = copy.deepcopy(items)
        evaluate(items, "2026-12-16")
        self.assertEqual(items, before)


if __name__ == "__main__":
    unittest.main()
