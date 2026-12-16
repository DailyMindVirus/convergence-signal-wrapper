import unittest

from csw.items import validate
from ops.theater_score import score_theater_state
from ops.workflow import draft

# 16 Dec 2026: rung_up needs links whose relationship is established, not a URL alone.
# Test fixture only; not evidence about any real event.
ESTABLISHED = {k: {"status": "established", "basis": "test fixture"} for k in
               ("temporal_ordering", "documented_mechanism", "causal_direction", "material_effect")}
ESTABLISHED["alternative_explanations"] = {"status": "assessed: no credible alternative", "basis": "test fixture"}



def event(ident, theater, url="https://www.reuters.com/world/example", refs=None, candidate_id=None):
    item = {
        "id": ident,
        "known_date": "2026-12-15",
        "event_date": "2026-12-15",
        "title": ident,
        "country": "International",
        "sector": "government",
        "actor": "unattributed",
        "tags": [],
        "status": "claimed",
        "kind": "incident",
        "source": url,
        "source_class": "S3",
        "theater": theater,
        "cross_references": refs or [],
    }
    if candidate_id:
        item["candidate_id"] = candidate_id
    return item


class CrossReferenceTests(unittest.TestCase):
    def test_schema_accepts_cross_references(self):
        item = event("a", "a", refs=[
            {"id": "b", "link_type": "enables", "note": "links the next theater"},
            {"id": "c", "link_type": "depends-on"},
            {"id": "d", "link_type": "same-actor"},
            {"id": "e", "link_type": "same-target"},
        ])
        self.assertIs(validate(item), item)

    def test_schema_rejects_unknown_link_type(self):
        item = event("a", "a", refs=[{"id": "b", "link_type": "causes"}])
        with self.assertRaises(ValueError):
            validate(item)

    def test_draft_starts_with_empty_cross_references(self):
        drafted = draft({"id": "abc", "title": "t", "url": "https://www.cisa.gov/x", "source_class": "S1"})
        self.assertEqual(drafted["cross_references"], [])

    def test_bare_three_theater_chain_is_detection_only(self):
        # Red-team fix 1 (16 Dec 2026): a bare chain no longer forces the rung.
        a = event("a", "a", refs=[{"id": "b", "link_type": "enables", "source": "https://www.reuters.com/world/example"}])
        b = event("b", "b", refs=[{"id": "c", "link_type": "enables", "note": "third theater", "source": "https://www.reuters.com/world/example"}])
        c = event("c", "c")
        result = score_theater_state([a, b, c], index=63, offsets=["stopgap signed"])
        self.assertFalse(result["rung_up"])
        self.assertEqual(result["rungs_up"], 0)
        self.assertFalse(result["offsets_ignored"])
        self.assertTrue(result["chain_signal"])
        self.assertEqual(result["spreading_chains"][0]["theaters"], ["a", "b", "c"])
        self.assertEqual(result["spreading_chains"][0]["role"], "detection only")
        self.assertEqual(len(result["review_flags"]), 1)

    def test_three_event_chain_ending_in_documented_action_forces_rung(self):
        a = event("a", "a", refs=[{"id": "b", "link_type": "enables", "source": "https://www.reuters.com/world/example", "relationship_evidence": ESTABLISHED}])
        b = event("b", "b", refs=[{"id": "c", "link_type": "enables", "note": "third theater", "source": "https://www.reuters.com/world/example", "relationship_evidence": ESTABLISHED}])
        c = event("c", "c")
        c["action_type"] = "military-deployment"
        result = score_theater_state([a, b, c], index=63, offsets=["stopgap signed"])
        self.assertTrue(result["rung_up"])
        self.assertEqual(result["rungs_up"], 1)
        # 16 Dec 2026: offsets are never overridden; rung_up is a shadow flag needing adjudication.
        self.assertFalse(result["offsets_ignored"])
        self.assertTrue(result["adjudication_required"])
        self.assertEqual(result["spreading_chains"][0]["role"], "rung support")
        self.assertEqual(result["rung_basis"][0]["id"], "c")
        self.assertEqual(result["rung_basis"][0]["routes"], ["chain"])

    def test_two_event_chain_does_not_force_rung(self):
        a = event("a", "a", refs=[{"id": "b", "link_type": "enables", "source": "https://www.reuters.com/world/example"}])
        b = event("b", "b")
        result = score_theater_state([a, b], index=63, offsets=["oil at a low"])
        self.assertFalse(result["rung_up"])
        self.assertEqual(result["rungs_up"], 0)
        self.assertEqual(result["index"], 63)

    def test_unclassified_source_is_blocked_by_evidence_gate(self):
        a = event("a", "a", refs=[{"id": "b", "link_type": "enables", "source": "https://www.reuters.com/world/example"}])
        b = event("b", "b", url="https://example.invalid/no-class", refs=[{"id": "c", "link_type": "enables", "source": "https://www.reuters.com/world/example"}])
        b["source_class"] = "unknown"
        c = event("c", "c")
        result = score_theater_state([a, b, c], index=63)
        self.assertFalse(result["rung_up"])
        self.assertEqual(len(result["blocked_chains"]), 1)
        self.assertEqual(result["blocked_chains"][0]["blocked_by"], "evidence gate")
        self.assertIn("b", result["blocked_chains"][0]["unclassified_ids"])

    def test_no_cross_references_leaves_scoring_unchanged(self):
        events = [event("a", "a"), event("b", "b"), event("c", "c")]
        result = score_theater_state(events, index=63, offsets=["stopgap signed"])
        self.assertFalse(result["rung_up"])
        self.assertEqual(result["rungs_up"], 0)
        self.assertEqual(result["index"], 63)
        self.assertEqual(result["index_before"], 63)
        self.assertFalse(result["cross_references_used"])
        self.assertEqual(result["spreading_chains"], [])


if __name__ == "__main__":
    unittest.main()
