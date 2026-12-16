import unittest, tempfile, pathlib, json, datetime
from ops.evidence_gate import gate, require_classifiable_source
from ops.interactive import complete
from ops.__main__ import dbopen, decide, queue_rows, report, approve
from ops.workflow import promote
from csw.coordinator import evaluate

class EvidenceGateTests(unittest.TestCase):
 def test_blocked_record_without_source(self):
  record = dict(id='no-source', source_class='S1', kind='incident', tags=['intrusion'])
  result = gate(record)
  self.assertFalse(result['allowed'])
  self.assertEqual(result['flag'], 'insufficient evidence')
  self.assertRaises(ValueError, require_classifiable_source, record)

 def test_allowed_record_with_source(self):
  record = dict(id='with-source', source='https://www.reuters.com/world/example', source_class='S3')
  result = gate(record)
  self.assertTrue(result['allowed'])
  self.assertEqual(result['classified_sources'][0]['source_class'], 'S3')

 def test_cisa_source_is_classifiable(self):
  record = dict(source='https://www.cisa.gov/news-events/alerts/2026/12/10/critical-vulnerabilities-impacting-aspnet-and-net-framework-require-immediate-patching', source_class='S1')
  self.assertTrue(gate(record)['allowed'])

 def test_interactive_blocks_missing_source(self):
  tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
  path = pathlib.Path(tmp.name) / 'db'
  c = dbopen(path); self.addCleanup(c.close)
  day = datetime.date.today().isoformat()
  x = dict(id='gate-missing', title='Missing source', url='', published=day, source_class='S1')
  c.execute('INSERT INTO candidates VALUES(?,?,?)', (x['id'], json.dumps(x), day)); c.commit()
  decide(c, 'gate-missing', 'approve', 'test')
  answers = iter(['incident', 'P2', 'intrusion', 'government', '', 'S1', 'US', day, day, 'gate-event', 'analyst', 'fixture', 'yes'])
  with self.assertRaises(ValueError) as cm:
   complete(queue_rows(c)[0], lambda _: next(answers), lambda _: None)
  self.assertIn('insufficient evidence', str(cm.exception))
  self.assertEqual(c.execute('SELECT count(*) FROM reviews').fetchone()[0], 0)

 def test_report_excludes_unclassifiable_and_scores_classifiable(self):
  tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
  path = pathlib.Path(tmp.name) / 'db'
  c = dbopen(path); self.addCleanup(c.close)
  day = datetime.date.today().isoformat()
  good = dict(id='good', event_key='good', known_date=day, event_date=day, title='Good source', country='US', sector='government', actor='unknown', tags=['intrusion'], status='unverified', kind='incident', source='https://www.cisa.gov/news-events/alerts/example', source_class='S1', reviewer='analyst', review_basis='fixture')
  bad = dict(id='bad', event_key='bad', known_date=day, event_date=day, title='No source', country='US', sector='government', actor='unknown', tags=['intrusion'], status='unverified', kind='incident', source='', source_class='unknown', reviewer='analyst', review_basis='fixture')
  c.execute('INSERT INTO reviews(event_key,payload,reviewed_at) VALUES(?,?,?)', ('good', json.dumps(good), day + 'T12:00:00+00:00'))
  c.execute('INSERT INTO reviews(event_key,payload,reviewed_at) VALUES(?,?,?)', ('bad', json.dumps(bad), day + 'T12:00:00+00:00'))
  c.commit()
  out = pathlib.Path(tmp.name) / 'report.json'
  report(c, day, 30, out, [])
  result = json.loads(out.read_text())
  self.assertEqual(result['collection']['reviewed_events'], 1)
  self.assertEqual(len(result['insufficient_evidence']), 1)
  self.assertEqual(result['insufficient_evidence'][0]['id'], 'bad')
  self.assertEqual(result['insufficient_evidence'][0]['flag'], 'insufficient evidence')
  scored = evaluate([good], day)
  self.assertEqual(result['engine']['arc_adj'], scored['arc_adj'])
