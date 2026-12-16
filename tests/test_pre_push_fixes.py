"""Tests for the pre-push fixes, 16 Dec 2026."""
import datetime
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

from ops.__main__ import approve, dbopen, decide, queue_rows
from ops.workflow import draft, promote
from ops.enables_links import apply_links, load_links, relationship_status
from ops.theater_score import score_theater_state
from ops.competing_hypotheses import assess_trees, HYPOTHESES
from ops.action_types import apply_action_types, coverage, load_overlay
from ops.index_confidence import assess, link_confidence, SCALE
from ops.index_run import reference_events, run
from ops.normalize import normalize_items
from ops.semantic_dedupe import consequences_available, queue_hints, queue_semantic_suggestions

ROOT = pathlib.Path(__file__).resolve().parents[1]
LINK = "https://www.reuters.com/world/example"
ESTABLISHED = {k: {"status": "established", "basis": "test fixture"} for k in
               ("temporal_ordering", "documented_mechanism", "causal_direction", "material_effect")}
ESTABLISHED["alternative_explanations"] = {"status": "assessed: no credible alternative", "basis": "test fixture"}


def ev(ident, theater, refs=None, **extra):
    item = {"id": ident, "title": ident, "source": LINK, "source_class": "S3", "cross_references": refs or []}
    if theater:
        item["theater"] = theater
    item.update(extra)
    return item


def link(target, established=True):
    ref = {"id": target, "link_type": "enables", "source": LINK}
    if established:
        ref["relationship_evidence"] = ESTABLISHED
    return ref


class OneReviewGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path = pathlib.Path(self.tmp.name) / "db"
        self.c = dbopen(self.path); self.addCleanup(self.c.close)
        self.day = datetime.date.today().isoformat()
        for ident in ("guard-a", "guard-b"):
            row = dict(id=ident, title="Guard fixture " + ident, url="https://www.cisa.gov/" + ident,
                       published=self.day, source_class="S1")
            self.c.execute("INSERT INTO candidates VALUES(?,?,?)", (ident, json.dumps(row), self.day))
            self.c.commit()
            decide(self.c, ident, "approve", "fixture")

    def record(self, ident, event_key):
        cand = next(x for x in queue_rows(self.c) if x["id"] == ident)
        return dict(draft(cand), event_date=self.day, country="US", sector="government", kind="incident",
                    tags=["intrusion"], event_key=event_key, reviewer="analyst", review_basis="fixture")

    def count(self):
        return self.c.execute("SELECT count(*) FROM reviews").fetchone()[0]

    def test_batch_refuses_second_review_same_event_key(self):
        promote(self.c, [self.record("guard-a", "ev-1")], approve, queue_rows)
        with self.assertRaisesRegex(ValueError, "already has a review entry"):
            promote(self.c, [self.record("guard-a", "ev-1")], approve, queue_rows)
        self.assertEqual(self.count(), 1)

    def test_batch_refuses_second_review_other_event_key(self):
        promote(self.c, [self.record("guard-a", "ev-1")], approve, queue_rows)
        with self.assertRaisesRegex(ValueError, "already assigned to another event"):
            promote(self.c, [self.record("guard-a", "ev-2")], approve, queue_rows)
        self.assertEqual(self.count(), 1)

    def test_batch_refuses_same_candidate_twice_in_one_file(self):
        with self.assertRaisesRegex(ValueError, "twice in this batch"):
            promote(self.c, [self.record("guard-a", "ev-1"), self.record("guard-a", "ev-1")], approve, queue_rows)
        self.assertEqual(self.count(), 0)

    def test_direct_approve_refuses_second_review(self):
        approve(self.c, [self.record("guard-a", "ev-1")])
        with self.assertRaisesRegex(ValueError, "already has a review entry"):
            approve(self.c, [self.record("guard-a", "ev-1")])
        with self.assertRaisesRegex(ValueError, "already has a review entry"):
            approve(self.c, [self.record("guard-a", "ev-9")])
        self.assertEqual(self.count(), 1)

    def test_direct_approve_refuses_repeat_in_one_batch(self):
        with self.assertRaisesRegex(ValueError, "twice in this batch"):
            approve(self.c, [self.record("guard-a", "ev-1"), self.record("guard-a", "ev-1")])
        self.assertEqual(self.count(), 0)

    def test_direct_then_batch_blocked_and_other_candidate_allowed(self):
        approve(self.c, [self.record("guard-a", "ev-1")])
        with self.assertRaises(ValueError):
            promote(self.c, [self.record("guard-a", "ev-1")], approve, queue_rows)
        promote(self.c, [self.record("guard-b", "ev-2")], approve, queue_rows)
        self.assertEqual(self.count(), 2)

    def test_interactive_same_event_key_blocked(self):
        answers = "\n".join(["incident", "P2", "intrusion", "government", "", "S1", "US", self.day, self.day,
                             "ev-1", "analyst", "fixture", "yes"]) + "\n"
        cmd = [sys.executable, "-m", "ops", "--db", str(self.path), "promote", "--interactive", "--id", "guard-a"]
        first = subprocess.run(cmd, input=answers, capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(first.returncode, 0, first.stderr)
        second = subprocess.run(cmd, input=answers, capture_output=True, text=True, cwd=ROOT)
        self.assertNotEqual(second.returncode, 0)
        self.assertIn("already has a review entry", second.stderr + second.stdout)
        self.assertEqual(self.count(), 1)


class RelationshipEvidenceTests(unittest.TestCase):
    def test_url_only_link_is_detected_but_not_established(self):
        self.assertEqual(relationship_status(None), "not established")
        c = ev("c", "c", tags=["military-deployment"])
        result = score_theater_state([ev("a", "a", [link("b", False)]), ev("b", "b", [link("c", False)]), c], index=63)
        self.assertTrue(result["escalatory_action_detected"])
        self.assertFalse(result["rung_up"])
        self.assertEqual(result["spreading_chains"][0]["role"], "detection only")
        rels = result["link_relationships"]
        self.assertTrue(all(r["detected"] for r in rels))
        self.assertTrue(all(r["relationship_status"] == "not established" for r in rels))

    def test_established_links_support_rung(self):
        c = ev("c", "c", tags=["military-deployment"])
        result = score_theater_state([ev("a", "a", [link("b")]), ev("b", "b", [link("c")]), c], index=63)
        self.assertTrue(result["rung_up"])
        self.assertEqual(result["spreading_chains"][0]["role"], "rung support")

    def test_bare_status_label_is_not_trusted(self):
        ref = {"id": "c", "link_type": "enables", "source": LINK, "relationship": {"status": "established"}}
        c = ev("c", "c", tags=["military-deployment"])
        result = score_theater_state([ev("a", "a", [link("b")]), ev("b", "b", [ref]), c], index=63)
        self.assertFalse(result["rung_up"])

    def test_documented_link_kept_and_partly_established(self):
        data = load_links()
        self.assertEqual([l["id"] for l in data["links"]], ["enables-L33-L35"])
        rel = data["links"][0]["relationship_evidence"]
        self.assertEqual(relationship_status(rel), "partly established")
        self.assertEqual(rel["material_effect"]["status"], "not established")
        self.assertEqual(rel["alternative_explanations"]["status"], "not assessed")
        _, report = apply_links(reference_events())
        self.assertEqual(report["applied"], ["enables-L33-L35"])
        self.assertEqual(report["relationships"][0]["status"], "partly established")
        self.assertTrue(report["relationships"][0]["detected"])


class CompetingHypothesesTests(unittest.TestCase):
    def test_no_proposal_reports_none(self):
        score = score_theater_state([ev("a", "a")], index=63)
        out = assess_trees(score, [ev("a", "a")])
        self.assertFalse(out["proposed_trees_classification"])
        self.assertIn("no proposed trees classification", out["status"])
        self.assertEqual(set(out["hypotheses"]), set(HYPOTHESES))

    def test_proposal_compares_four_hypotheses_without_changing_index(self):
        events = [ev("a", "a", [link("b")]), ev("b", "b", [link("c")]), ev("c", "c", tags=["military-deployment"])]
        score = score_theater_state(events, index=63)
        out = assess_trees(score, events)
        self.assertTrue(out["proposed_trees_classification"])
        a = out["assessments"][0]
        self.assertIsNone(a["leading_hypothesis"])
        self.assertTrue(a["adjudication_required"])
        self.assertEqual(set(a["per_hypothesis"]), {"H1", "H2", "H3", "H4"})
        # The fixture events share one primary URL, so duplicate reporting is raised.
        self.assertIn("one_original_event", a["evidence_present"])
        self.assertFalse(out["changes_index"])
        self.assertEqual(score["index"], 63)


class GeographyThematicTests(unittest.TestCase):
    def test_thematic_event_in_same_geography_not_a_third_theater(self):
        a = ev("a", "a", [link("n")], title="IRGC drills near Hormuz")
        n = ev("n", "d", [link("b")], title="Iran nuclear site activity")
        b = ev("b", "b", tags=["military-deployment"], title="NATO deployment")
        result = score_theater_state([a, n, b], index=63)
        self.assertFalse(result["chain_signal"])
        self.assertFalse(result["rung_up"])
        self.assertEqual(len(result["collapsed_chains"]), 1)
        self.assertEqual(result["collapsed_chains"][0]["independent_theater_keys"], ["a", "a", "b"])

    def test_thematic_event_without_geography_still_counts_but_is_flagged(self):
        a = ev("a", "a", [link("n")], title="IRGC drills near Hormuz")
        n = ev("n", "d", [link("b")], title="nuclear signaling statement")
        b = ev("b", "b", title="NATO exercise")
        result = score_theater_state([a, n, b], index=63)
        self.assertTrue(result["chain_signal"])
        self.assertTrue(any("thematic" in f for f in result["review_flags"]))

    def test_direct_links_thematic_prior_in_action_geography_not_counted(self):
        a = ev("a", "a", [link("x")], event_date="2026-12-01", title="Gulf tanker seized")
        d = ev("d", "d", [link("x")], event_date="2026-12-02", title="Taiwan nuclear plant alert")
        x = ev("x", "c", action_type="infrastructure-takeover", event_date="2026-12-05", title="Taiwan port takeover")
        result = score_theater_state([a, d, x], index=63)
        self.assertFalse(result["rung_up"])

    def test_overlay_fields_not_written_to_stored_records(self):
        raw = json.loads((ROOT / "ops" / "reference" / "baseline-85.json").read_text())
        items = raw["items"] if isinstance(raw, dict) else raw
        self.assertFalse(any("geographic_theater" in i for i in items))
        self.assertIn("geographic_theater", normalize_items(items[:1])[0])


class OffsetTests(unittest.TestCase):
    def test_offsets_not_overridden(self):
        events = [ev("a", "a", [link("b")]), ev("b", "b", [link("c")]), ev("c", "c", tags=["sanctions-escalation"])]
        result = score_theater_state(events, index=63, offsets=["stopgap"])
        self.assertTrue(result["rung_up"])
        self.assertFalse(result["offsets_ignored"])
        self.assertFalse(result["offsets_overridden"])
        self.assertTrue(result["adjudication_required"])
        self.assertEqual(result["mitigation"], ["stopgap"])
        self.assertTrue(result["escalatory_action_detected"])
        self.assertIn("unresolved", result["net_escalation_judgment"]["status"])
        self.assertFalse(result["net_escalation_judgment"]["automatic"])
        self.assertIsNone(result["numeric_rung_size"])
        self.assertEqual(result["index"], 63)


class ActionTypeTests(unittest.TestCase):
    def test_overlay_only_documented_records(self):
        data = load_overlay()
        self.assertEqual([a["id"] for a in data["annotations"]], ["L35"])
        for a in data["annotations"]:
            self.assertTrue(a["evidence_url"] and a["evidence_quote"] and a["opened"])
        events, report = apply_action_types(reference_events())
        self.assertEqual(report["applied"], ["L35"])
        cov = coverage(events)
        self.assertEqual(cov["with_action_type"], 1)
        self.assertEqual(cov["without_action_type"], cov["records"] - 1)
        self.assertEqual(coverage(reference_events())["with_action_type"], 0)


class ConfidenceTests(unittest.TestCase):
    def test_link_confidence_qualitative(self):
        out = run(reference_events())
        links = out["index_confidence"]["enables_links"]
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0]["confidence"], "Moderate")
        self.assertIn(links[0]["confidence"], SCALE)
        self.assertFalse(links[0]["numeric"])
        self.assertEqual(link_confidence({"relationship_fields": {}})["confidence"], "Insufficient")

    def test_rung_finding_capped_by_offsets(self):
        a = ev("a", "a", [link("x")], event_date="2026-12-01")
        b = ev("b", "b", [link("x")], event_date="2026-12-02")
        x = ev("x", "c", action_type="military-deployment", event_date="2026-12-05",
               independent_sources=["https://www.state.gov/x"])
        score = score_theater_state([a, b, x], index=63, offsets=["mediation"])
        conf = assess(normalize_items([a, b, x]), score)
        self.assertTrue(score["rung_up"])
        self.assertIn(conf["rung_finding"][0]["confidence"], ("Low", "Insufficient"))
        self.assertTrue(conf["rung_finding"][0]["caps"])


class ScoringRunTests(unittest.TestCase):
    def test_reference_run_unchanged_and_separate(self):
        out = run(reference_events())
        s = out["score"]
        self.assertEqual(s["index"], 63)
        self.assertFalse(s["rung_up"])
        self.assertFalse(s["escalatory_action_detected"])
        self.assertEqual(out["index_confidence"]["confidence"], "Low")
        self.assertIsNone(out["index_confidence"]["rung_finding"])
        self.assertFalse(out["competing_hypotheses"]["proposed_trees_classification"])
        self.assertFalse(out["recorded_index_written"])
        self.assertFalse(out["composite_written"])


class DuplicateScreenNotesTests(unittest.TestCase):
    def test_no_consequences_field(self):
        self.assertEqual(consequences_available(reference_events())["with_consequences"], 0)

    def test_queue_hints_are_suggestions(self):
        item = {"id": "q1", "title": "FSB Centre 16 hack hits UK energy firm", "summary": ""}
        h = queue_hints(item)
        self.assertIn("fsb centre 16", h["actor_suggested"])
        self.assertIn("uk", h["place_suggested"])
        self.assertNotIn("place", item)
        rows = [item, {"id": "q2", "title": "UK says FSB Centre 16 behind energy attack", "summary": "", "published": "2026-12-15"}]
        rows[0]["published"] = "2026-12-14"
        out = queue_semantic_suggestions(rows)
        self.assertTrue(all(o["match"].startswith("possible duplicate") for o in out))


class CleanPackageTests(unittest.TestCase):
    def test_no_local_paths_in_confidence_files(self):
        local_root = "/" + "workspace"
        for rel in ("ops/index_confidence.py", "docs/index-confidence.md",
                    "calibration/blinded-historical-shadow/manifest.json"):
            self.assertNotIn(local_root, (ROOT / rel).read_text())

    def test_calibration_dataset_not_built(self):
        manifest = json.loads((ROOT / "calibration" / "blinded-historical-shadow" / "manifest.json").read_text())
        self.assertEqual(manifest["status"], "not built")


if __name__ == "__main__":
    unittest.main()
