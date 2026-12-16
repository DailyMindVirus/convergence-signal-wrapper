import unittest,tempfile,pathlib,json,datetime
from ops.__main__ import dbopen,parse_feed,approve,report
class OpsTests(unittest.TestCase):
 def test_feed(self):
  rows=parse_feed(b'<rss><channel><item><title>Test</title><link>https://example.org/a</link></item></channel></rss>',dict(id='test',region='Global',source_class='S3'))
  self.assertEqual(len(rows),1); self.assertIsNone(rows[0]['published'])
 def test_review_and_report(self):
  with tempfile.TemporaryDirectory() as d:
   c=dbopen(pathlib.Path(d)/'db'); day=datetime.datetime.now(datetime.timezone.utc).date().isoformat(); x=dict(id='a',event_key='a',known_date=day,event_date=day,title='Synthetic test',country='Test',sector='government',actor='unknown',tags=['intrusion'],status='verified',kind='incident',source='https://www.cisa.gov/synthetic/a',source_class='S1',reviewer='test',review_basis='fixture',verification_basis='fixture')
   approve(c,[x]); approve(c,[dict(x,title='Updated synthetic test')]); out=pathlib.Path(d)/'report.json'; report(c,day,30,out,[{'id':'test'}]); r=json.loads(out.read_text()); self.assertEqual(r['engine']['items_in'],1); self.assertEqual(r['assessment_status'],'INSUFFICIENT COLLECTION'); self.assertGreater(r['engine']['arc_adj'],0)
 def test_reject_dtd(self):
  with self.assertRaises(ValueError): parse_feed(b'<!DOCTYPE x><x/>',{})


class OpsHardening(unittest.TestCase):
    def test_general_news_feed_keeps_only_incident_shaped_items(self):
        from ops.__main__ import parse_feed
        xml = b'''<rss><channel>
        <item><title>Election results announced</title><link>https://example.org/election</link><description>Voters went to the polls.</description></item>
        <item><title>Hospital hit by ransomware</title><link>https://example.org/hospital</link><description>Systems taken offline.</description></item>
        </channel></rss>'''
        feed = {"id": "bbc-world", "region": "Global", "source_class": "S3", "incident_filter": True}
        rows = parse_feed(xml, feed)
        titles = [r["title"] for r in rows]
        self.assertEqual(titles, ["Hospital hit by ransomware"])

    def test_sector_filter_requires_a_listed_sector(self):
        from ops.__main__ import parse_feed
        xml = b'''<rss><channel>
        <item><title>Ransomware notice</title><link>https://example.org/ransom</link><description>A ransomware note was found.</description></item>
        <item><title>Hospital ransomware outage</title><link>https://example.org/hosp</link><description>The hospital is offline.</description></item>
        </channel></rss>'''
        feed = {"id": "aljazeera", "region": "Global", "source_class": "S3", "incident_filter": True, "require_sector": True, "sectors": ["health"]}
        rows = parse_feed(xml, feed)
        self.assertEqual([r["title"] for r in rows], ["Hospital ransomware outage"])
        self.assertEqual(rows[0]["matched_sectors"], ["health"])

    def test_queue_marks_duplicates_of_baseline_and_live_list(self):
        from ops.__main__ import dbopen, queue_rows, load_reference_records
        refs = load_reference_records()
        baseline = next(item for label, item in refs if label == "baseline-85.json")
        live = next(item for label, item in refs if label == "live-90.json")
        with tempfile.TemporaryDirectory() as d:
            c = dbopen(pathlib.Path(d) / "db")
            rows = [
                {"id": "cand-base", "title": "Unrelated candidate title", "url": baseline["source"]},
                {"id": "cand-live", "title": live["title"], "url": "https://example.org/new-live-copy"},
                {"id": "cand-new", "title": "Brand new incident not in either list", "url": "https://example.org/brand-new"},
            ]
            for row in rows:
                c.execute("INSERT INTO candidates VALUES(?,?,?)", (row["id"], json.dumps(row), "2026-12-15T00:00:00+00:00"))
            c.commit()
            queued = {r["id"]: r for r in queue_rows(c, refs)}
            self.assertFalse(queued["cand-base"]["duplicate"])
            self.assertTrue(queued["cand-base"]["possible_duplicate"])
            self.assertTrue(queued["cand-base"]["counts_as_new"])
            self.assertTrue(any(m["list"] == "baseline-85.json" and m["match"] == "possible duplicate" for m in queued["cand-base"]["duplicate_matches"]))
            self.assertTrue(queued["cand-live"]["duplicate"])
            self.assertTrue(any(m["list"] == "live-90.json" for m in queued["cand-live"]["duplicate_matches"]))
            self.assertFalse(queued["cand-new"]["duplicate"])
            self.assertTrue(queued["cand-new"]["counts_as_new"])

    def test_approve_rejects_duplicate_of_existing_lists(self):
        from ops.__main__ import dbopen, approve, load_reference_records
        refs = load_reference_records()
        baseline = next(item for label, item in refs if label == "baseline-85.json" and item.get("source"))
        with tempfile.TemporaryDirectory() as d:
            c = dbopen(pathlib.Path(d) / "db")
            day = "2026-12-15"
            rec = dict(id="dup", event_key="dup", known_date=day, event_date=day, title="Duplicate review", country="US", sector="government", actor="unattributed", tags=["intrusion"], status="claimed", kind="incident", source=baseline["source"], source_class="S3", reviewer="test", review_basis="fixture")
            # URL-only match is a possible duplicate and does not block approval.
            approve(c, [rec])
            n = c.execute("SELECT count(*) FROM reviews").fetchone()[0]
            self.assertEqual(n, 1)
            stored = json.loads(c.execute("SELECT payload FROM reviews").fetchone()[0])
            self.assertTrue(stored["possible_duplicate"])

    def test_queue_decision_logs_analyst_reason(self):
        from ops.__main__ import dbopen, record_decision, queue_rows
        with tempfile.TemporaryDirectory() as d:
            c = dbopen(pathlib.Path(d) / "db")
            payload = {"id": "cand-1", "title": "Hospital ransomware", "url": "https://example.org/decide"}
            c.execute("INSERT INTO candidates VALUES(?,?,?)", ("cand-1", json.dumps(payload), "2026-12-15T00:00:00+00:00"))
            c.commit()
            with self.assertRaises(ValueError):
                record_decision(c, "cand-1", "reject", "  ")
            record_decision(c, "cand-1", "reject", "Same event already in the baseline")
            queued = queue_rows(c, [])
            self.assertEqual(queued[0]["decision"], "reject")
            self.assertEqual(queued[0]["decision_reason"], "Same event already in the baseline")
            record_decision(c, "cand-1", "approve", "New incident, checked the source")
            queued = queue_rows(c, [])
            self.assertEqual(queued[0]["decision"], "approve")
            self.assertEqual(queued[0]["decision_reason"], "New incident, checked the source")
            logged = c.execute("SELECT decision, reason FROM decisions ORDER BY seq").fetchall()
            self.assertEqual([(r["decision"], r["reason"]) for r in logged], [
                ("reject", "Same event already in the baseline"),
                ("approve", "New incident, checked the source"),
            ])

    def test_whole_word_keyword_matching(self):
        from ops.__main__ import parse_feed
        xml = b'''<rss><channel>
        <item><title>The shack was painted</title><link>https://example.org/shack</link><description>A quiet street.</description></item>
        <item><title>Hospital hit by ransomware</title><link>https://example.org/hospital</link><description>Systems taken offline.</description></item>
        <item><title>Election results announced</title><link>https://example.org/election</link><description>Voters went to the polls.</description></item>
        </channel></rss>'''
        feed = {"id": "bbc-world", "region": "Global", "source_class": "S3", "incident_filter": True}
        rows = parse_feed(xml, feed)
        self.assertEqual([r["title"] for r in rows], ["Hospital hit by ransomware"])

    def test_url_match_is_possible_duplicate_and_does_not_block_approval(self):
        from ops.__main__ import dbopen, approve, queue_rows, load_reference_records
        refs = load_reference_records()
        baseline = next(item for label, item in refs if label == "baseline-85.json" and item.get("source"))
        with tempfile.TemporaryDirectory() as d:
            c = dbopen(pathlib.Path(d) / "db")
            cand = {"id": "url-only", "title": "Different title for a URL match", "url": baseline["source"]}
            c.execute("INSERT INTO candidates VALUES(?,?,?)", (cand["id"], json.dumps(cand), "2026-12-15T00:00:00+00:00"))
            c.commit()
            queued = queue_rows(c, refs)[0]
            self.assertTrue(queued["possible_duplicate"])
            self.assertFalse(queued["duplicate"])
            self.assertTrue(queued["counts_as_new"])
            day = "2026-12-15"
            rec = dict(id="url-review", event_key="url-review", known_date=day, event_date=day, title="Different title for a URL match", country="US", sector="government", actor="unattributed", tags=["intrusion"], status="claimed", kind="incident", source=baseline["source"], source_class="S3", reviewer="test", review_basis="fixture")
            approve(c, [rec])
            stored = json.loads(c.execute("SELECT payload FROM reviews").fetchone()[0])
            self.assertTrue(stored["possible_duplicate"])
            self.assertEqual(c.execute("SELECT count(*) FROM reviews").fetchone()[0], 1)

    def test_title_match_still_blocks_approval(self):
        from ops.__main__ import dbopen, approve, load_reference_records
        refs = load_reference_records()
        live = next(item for label, item in refs if label == "live-90.json")
        with tempfile.TemporaryDirectory() as d:
            c = dbopen(pathlib.Path(d) / "db")
            day = "2026-12-15"
            rec = dict(id="title-review", event_key="title-review", known_date=day, event_date=day, title=live["title"], country="US", sector="government", actor="unattributed", tags=["intrusion"], status="claimed", kind="incident", source="https://example.org/not-the-live-source", source_class="S3", reviewer="test", review_basis="fixture")
            with self.assertRaises(ValueError):
                approve(c, [rec])
            self.assertEqual(c.execute("SELECT count(*) FROM reviews").fetchone()[0], 0)

    def test_id_or_reason_without_decide_is_rejected(self):
        import subprocess, sys
        proc = subprocess.run([sys.executable, "-m", "ops", "queue", "--id", "cand-1", "--reason", "no decision"], cwd=str(pathlib.Path(__file__).resolve().parents[1]), capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("require --decide", proc.stderr + proc.stdout)
