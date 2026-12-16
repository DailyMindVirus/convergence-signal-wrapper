"""Tests for the four red-team fixes, 16 Dec 2026."""
import json
import pathlib
import tempfile
import unittest

from ops.evidence_gate import classify_url, claim_verification, gate
from ops.theater_score import score_theater_state, DOCUMENTED_ACTION_TYPES
from ops.__main__ import duplicate_matches, load_reference_records
from ops.semantic_dedupe import semantic_matches
from ops import calibration_track

# 16 Dec 2026: rung_up needs links whose relationship is established, not a URL alone.
# Test fixture only; not evidence about any real event.
ESTABLISHED = {k: {"status": "established", "basis": "test fixture"} for k in
               ("temporal_ordering", "documented_mechanism", "causal_direction", "material_effect")}
ESTABLISHED["alternative_explanations"] = {"status": "assessed: no credible alternative", "basis": "test fixture"}


ROOT = pathlib.Path(__file__).resolve().parents[1]
LINK = "https://www.reuters.com/world/example"


def ev(ident, theater, refs=None, **extra):
    item = {"id": ident, "title": ident, "theater": theater, "source": LINK, "source_class": "S3",
            "cross_references": refs or []}
    item.update(extra)
    return item


def enables(target):
    return {"id": target, "link_type": "enables", "source": LINK, "relationship_evidence": ESTABLISHED}


class TreeLineRuleTests(unittest.TestCase):
    def test_bare_chain_is_detection_only(self):
        result = score_theater_state([ev("a", "a", [enables("b")]), ev("b", "b", [enables("c")]), ev("c", "c")],
                                     index=63, offsets=["stopgap"])
        self.assertFalse(result["rung_up"])
        self.assertTrue(result["chain_signal"])
        self.assertEqual(result["rung_basis"], [])
        self.assertEqual(result["index"], 63)
        self.assertIsNone(result["numeric_rung_size"])
        self.assertEqual(result["offsets"], ["stopgap"])
        self.assertFalse(result["offsets_ignored"])
        self.assertTrue(any("detection signal only" in f for f in result["review_flags"]))

    def test_chain_ending_in_documented_action_sets_rung(self):
        for kind in DOCUMENTED_ACTION_TYPES:
            c = ev("c", "c", tags=[kind])
            result = score_theater_state([ev("a", "a", [enables("b")]), ev("b", "b", [enables("c")]), c],
                                         index=63, offsets=["stopgap"])
            self.assertTrue(result["rung_up"], kind)
            self.assertFalse(result["offsets_ignored"])
            self.assertTrue(result["adjudication_required"])
            self.assertEqual(result["index"], 63)
            self.assertEqual(result["spreading_chains"][0]["role"], "rung support")

    def test_action_in_first_position_of_chain_is_not_third_theater(self):
        a = ev("a", "a", [enables("b")], action_type="military-deployment")
        result = score_theater_state([a, ev("b", "b", [enables("c")]), ev("c", "c")], index=63)
        self.assertFalse(result["rung_up"])
        self.assertTrue(result["chain_signal"])

    def test_direct_links_from_two_prior_theaters(self):
        a = ev("a", "a", [enables("x")], event_date="2026-12-01")
        b = ev("b", "b", [enables("x")], event_date="2026-12-02")
        x = ev("x", "c", action_type="infrastructure-takeover", event_date="2026-12-05")
        result = score_theater_state([a, b, x], index=63)
        self.assertTrue(result["rung_up"])
        self.assertFalse(result["chain_signal"])
        self.assertEqual(result["rung_basis"][0]["routes"], ["direct-links"])
        self.assertEqual(sorted(result["rung_basis"][0]["prior_theaters"]), ["a", "b"])

    def test_later_linked_event_is_not_prior(self):
        a = ev("a", "a", [enables("x")], event_date="2026-12-01")
        b = ev("b", "b", [enables("x")], event_date="2026-12-09")
        x = ev("x", "c", action_type="sanctions-escalation", event_date="2026-12-05")
        self.assertFalse(score_theater_state([a, b, x], index=63)["rung_up"])

    def test_action_needs_classifiable_source(self):
        a = ev("a", "a", [enables("x")])
        b = ev("b", "b", [enables("x")])
        x = ev("x", "c", action_type="military-deployment", source="https://example.invalid/x", source_class="S1")
        self.assertFalse(score_theater_state([a, b, x], index=63)["rung_up"])

    def test_denied_action_does_not_count(self):
        c = ev("c", "c", action_type="military-deployment", status="denied")
        result = score_theater_state([ev("a", "a", [enables("b")]), ev("b", "b", [enables("c")]), c], index=63)
        self.assertFalse(result["rung_up"])

    def test_calibration_track_does_not_gate(self):
        result = score_theater_state([ev("a", "a", [enables("x")]), ev("b", "b", [enables("x")]),
                                      ev("x", "c", action_type="military-deployment")], index=63)
        self.assertFalse(result["calibration_track"]["gates_rung"])
        self.assertTrue(result["rung_up"])


class EvidenceGateSeparationTests(unittest.TestCase):
    def test_own_label_does_not_make_url_classifiable(self):
        record = {"source": "https://unmapped.example/report", "source_class": "S1"}
        self.assertIsNone(classify_url(record["source"], record))
        result = gate(record)
        self.assertFalse(result["allowed"])
        self.assertFalse(result["label_used_for_eligibility"])
        self.assertIn("own source_class label", result["reason"])

    def test_domain_registry_and_subdomain_still_classify(self):
        self.assertEqual(classify_url("https://www.cisa.gov/x"), "S1")
        self.assertEqual(classify_url("https://feeds.reuters.com/x"), "S3")
        self.assertEqual(classify_url("https://media.defense.gov/x.pdf"), "S1")

    def test_gate_reports_claim_truth_not_checked(self):
        result = gate({"source": "https://www.cisa.gov/x", "source_class": "S1", "status": "verified"})
        self.assertTrue(result["allowed"])
        self.assertFalse(result["claim_verification"]["checked"])
        self.assertIn("does not verify claim truth", result["gate_scope"])

    def test_explicit_claim_check_is_reported_but_not_needed_for_eligibility(self):
        record = {"source": "https://www.cisa.gov/x", "claim_check": {"result": "supported", "basis": "read advisory", "checked_by": "analyst"}}
        self.assertTrue(claim_verification(record)["checked"])
        self.assertEqual(gate(record)["claim_verification"]["result"], "supported")
        incomplete = {"claim_check": {"result": "supported"}}
        self.assertFalse(claim_verification(incomplete)["checked"])

    def test_label_mismatch_is_reported(self):
        result = gate({"source": "https://www.reuters.com/x", "source_class": "S1"})
        self.assertEqual(result["classified_sources"][0]["source_class"], "S3")
        self.assertEqual(result["label_mismatch_urls"], ["https://www.reuters.com/x"])


class SemanticDuplicateTests(unittest.TestCase):
    def setUp(self):
        self.refs = load_reference_records()

    def test_gpt_uk_fsb_centre16_flags_live06_and_live07(self):
        sample = json.loads((ROOT / "examples" / "external-candidates-sample.json").read_text())
        uk = [i for i in sample["items"] if i["id"] == "gpt-draft-uk-fsb-centre16"][0]
        matches = {m["id"]: m for m in duplicate_matches(uk, self.refs)}
        for ident in ("LIVE06", "LIVE07"):
            self.assertIn(ident, matches)
            self.assertEqual(matches[ident]["match"], "possible duplicate")
            self.assertIn("semantic", matches[ident]["matched_on"])
            self.assertIn("actor", matches[ident]["semantic_matched_on"])
        self.assertEqual(set(matches["LIVE07"]["semantic_matched_on"]), {"actor", "place", "date", "type"})

    def test_semantic_is_never_hard(self):
        a = {"id": "x1", "title": "FSB Centre 16 attack on UK energy", "actor": "FSB Centre 16", "country": "UK",
             "sector": "energy", "event_date": "2026-06-30", "tags": ["intrusion"]}
        b = dict(a, id="x2", title="Different headline", source="https://example.org/other")
        out = semantic_matches(b, [("ref", a)])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["match"], "possible duplicate")

    def test_existing_rules_preserved(self):
        live07 = [i for l, i in self.refs if i.get("id") == "LIVE07"][0]
        same_url = {"id": "new", "title": "Another title", "url": live07["source"]}
        m = [x for x in duplicate_matches(same_url, self.refs) if x["id"] == "LIVE07"][0]
        self.assertEqual(m["matched_on"][0], "url")
        self.assertEqual(m["match"], "possible duplicate")
        same_title = {"id": "new2", "title": live07["title"]}
        m = [x for x in duplicate_matches(same_title, self.refs) if x["id"] == "LIVE07"][0]
        self.assertEqual(m["match"], "duplicate")

    def test_same_actor_other_country_not_suggested_on_actor_alone(self):
        a = {"id": "p1", "title": "FSB Centre 16 intrusion", "actor": "FSB Centre 16", "country": "Poland",
             "sector": "energy", "event_date": "2026-06-30", "tags": ["intrusion"]}
        b = {"id": "u1", "title": "FSB Centre 16 intrusion", "actor": "FSB Centre 16", "country": "UK",
             "sector": "water", "event_date": "2026-03-01"}
        self.assertEqual(semantic_matches(b, [("ref", a)]), [])

    def test_unattributed_needs_target_place_type_and_close_event_date(self):
        a = {"id": "q1", "title": "County systems offline after intrusion", "actor": "unattributed", "country": "US",
             "sector": "government", "event_date": "2026-12-01", "tags": ["intrusion"]}
        near = dict(a, id="q2", title="City network breach", event_date="2026-12-03")
        far = dict(a, id="q3", title="City network breach", event_date="2026-12-10")
        self.assertEqual(len(semantic_matches(near, [("ref", a)])), 1)
        self.assertEqual(semantic_matches(far, [("ref", a)]), [])


class CalibrationTrackTests(unittest.TestCase):
    def test_real_track_is_marked_not_built(self):
        state = calibration_track.status()
        self.assertEqual(state["status"], "dataset not built")
        self.assertFalse(state["gates_rung"])
        self.assertFalse(state["changes_scores"])
        run = calibration_track.run_shadow(write=False)
        self.assertEqual(run["results"], [])
        self.assertIsNone(run["written"])

    def test_synthetic_fixture_is_blinded_and_kept_apart(self):
        # Synthetic fixture for the mechanism only. Not historical cases.
        with tempfile.TemporaryDirectory() as tmp:
            d = pathlib.Path(tmp)
            (d / "manifest.json").write_text(json.dumps({"status": "ready"}))
            case = {"case_id": "syn-1", "as_of": "2026-01-10", "events": [
                ev("a", "a", [enables("b")], event_date="2026-01-01", outcome="escalated"),
                ev("b", "b", [enables("c")], event_date="2026-01-02"),
                ev("c", "c", event_date="2026-01-03"),
                ev("late", "d", event_date="2026-02-01"),
            ]}
            (d / "cases.jsonl").write_text(json.dumps(case) + "\n")
            (d / "outcomes.jsonl").write_text(json.dumps({"case_id": "syn-1", "escalated": True}) + "\n")
            seen = []

            def spy(events, index=63):
                seen.extend(events)
                return score_theater_state(events, index=index)

            run = calibration_track.run_shadow(d, scorer=spy)
            self.assertTrue(all("outcome" not in e for e in seen))
            self.assertEqual(run["results"][0]["events_dropped_as_leakage"], 1)
            self.assertTrue(run["results"][0]["chain_signal"])
            self.assertFalse(run["results"][0]["rung_up"])
            self.assertEqual(run["summary"]["rung_up"]["miss"], 1)
            self.assertEqual(run["summary"]["chain_signal"]["hit"], 1)
            self.assertTrue(pathlib.Path(run["written"]).parent.name == "results")


if __name__ == "__main__":
    unittest.main()
