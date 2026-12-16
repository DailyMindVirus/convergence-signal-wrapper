import unittest, tempfile, pathlib, json, datetime
from ops.__main__ import dbopen, queue_rows, record_decision, approve, load, ROOT
from ops.workflow import draft, promote

class SoftWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.c = dbopen(pathlib.Path(self.tmp.name) / "db")
        self.addCleanup(self.c.close)
        self.day = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        base = load(ROOT / "ops/reference/baseline-85.json")
        live = load(ROOT / "ops/reference/live-90.json")
        self.ref = (base["items"] if isinstance(base, dict) else base)[0]
        self.live = (live["items"] if isinstance(live, dict) else live)[0]

    def candidate(self, **kw):
        row = dict(id="soft-test", title="Unique soft match fixture", url="https://example.org/soft-test", published=self.day, source_class="S3")
        row.update(kw)
        return row

    def insert(self, x):
        self.c.execute("INSERT INTO candidates VALUES(?,?,?)", (x["id"], json.dumps(x), self.day))
        self.c.commit()

    def record(self, x):
        return dict(draft(x), event_date=self.day, country="Example", sector="government", kind="incident", tags=["intrusion"], event_key="soft-test", reviewer="analyst", review_basis="fixture")

    def stored(self):
        return json.loads(self.c.execute("SELECT payload FROM reviews ORDER BY seq DESC").fetchone()[0])

    def test_url_only_is_possible_duplicate_and_does_not_block_approval_or_promotion(self):
        x = self.candidate(url=self.ref["source"])
        self.insert(x)
        queued = queue_rows(self.c)[0]
        self.assertTrue(queued["possible_duplicate"])
        self.assertFalse(queued["duplicate"])
        self.assertTrue(any(m.get("match") == "possible duplicate" for m in queued["duplicate_matches"]))
        approve(self.c, [self.record(x)])
        self.assertTrue(self.stored()["possible_duplicate"])
        record_decision(self.c, x["id"], "approve", "fixture")
        # 16 Dec 2026: one review per candidate. The directly approved candidate cannot be
        # promoted again; a different candidate with the same URL still promotes.
        with self.assertRaisesRegex(ValueError, "already has a review entry"):
            promote(self.c, [self.record(x)], approve, queue_rows)
        y = self.candidate(id="soft-test-2", title="Second unique soft match fixture", url=self.ref["source"])
        self.insert(y)
        record_decision(self.c, y["id"], "approve", "fixture")
        promote(self.c, [self.record(y)], approve, queue_rows)
        self.assertEqual(self.c.execute("SELECT count(*) FROM reviews").fetchone()[0], 2)
        self.assertTrue(self.stored()["possible_duplicate"])

    def test_source_urls_match_is_possible_duplicate_on_promotion(self):
        x = self.candidate(source_urls=[self.live["source"]])
        self.insert(x)
        record_decision(self.c, x["id"], "approve", "fixture")
        self.assertTrue(queue_rows(self.c)[0]["possible_duplicate"])
        promote(self.c, [self.record(x)], approve, queue_rows)
        self.assertTrue(self.stored()["possible_duplicate"])
        self.assertFalse(self.stored().get("duplicate"))

    def test_title_match_blocks_approval_and_promotion(self):
        x = self.candidate(title=self.ref["title"], url=self.ref["source"])
        self.insert(x)
        record_decision(self.c, x["id"], "approve", "fixture")
        self.assertTrue(queue_rows(self.c)[0]["duplicate"])
        with self.assertRaises(ValueError):
            approve(self.c, [self.record(x)])
        with self.assertRaises(ValueError):
            promote(self.c, [self.record(x)], approve, queue_rows)
        self.assertEqual(self.c.execute("SELECT count(*) FROM reviews").fetchone()[0], 0)

    def test_id_match_blocks_approval_and_promotion(self):
        x = self.candidate(id=self.ref["id"])
        self.insert(x)
        record_decision(self.c, x["id"], "approve", "fixture")
        with self.assertRaises(ValueError):
            approve(self.c, [dict(self.record(x), id=self.ref["id"])])
        with self.assertRaises(ValueError):
            promote(self.c, [self.record(x)], approve, queue_rows)
        self.assertEqual(self.c.execute("SELECT count(*) FROM reviews").fetchone()[0], 0)
