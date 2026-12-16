import unittest,tempfile,pathlib,json,datetime
from contextlib import closing
from ops.__main__ import dbopen,queue,decide,approve
from ops.workflow import draft,promote
class WorkflowTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
  self.c=dbopen(pathlib.Path(self.tmp.name)/'db'); self.addCleanup(self.c.close)
  self.day=datetime.datetime.now(datetime.timezone.utc).date().isoformat()
  self.x=dict(id='candidate-test',title='Unique synthetic incident',url='https://example.org/workflow-test',published=self.day,source_class='S3')
  self.c.execute('INSERT INTO candidates VALUES(?,?,?)',(self.x['id'],json.dumps(self.x),self.day)); self.c.commit()
 def record(self):
  return dict(draft(self.x),event_date=self.day,country='Example',sector='government',kind='incident',tags=['intrusion'],event_key='workflow-test',reviewer='analyst',review_basis='fixture')
 def test_draft_does_not_invent(self):
  x=draft(self.x); self.assertIsNone(x['event_date']); self.assertEqual(x['tags'],[]); self.assertEqual(x['status'],'unverified')
 def test_requires_queue_approval(self):
  with self.assertRaises(ValueError): promote(self.c,[self.record()],approve,queue)
 def test_promotion_and_audit(self):
  decide(self.c,self.x['id'],'approve','fixture reason'); promote(self.c,[self.record()],approve,queue)
  x=json.loads(self.c.execute('SELECT payload FROM reviews').fetchone()[0]); self.assertEqual(x['queue_decision_reason'],'fixture reason')
 def test_rejection_blocks_promotion(self):
  decide(self.c,self.x['id'],'approve','first'); decide(self.c,self.x['id'],'reject','second')
  with self.assertRaises(ValueError): promote(self.c,[self.record()],approve,queue)
 def test_batch_rollback(self):
  x=self.record()
  with self.assertRaises(ValueError): approve(self.c,[x,dict(x,event_date='bad')])
  self.assertEqual(self.c.execute('SELECT count(*) FROM reviews').fetchone()[0],0)
 def test_source_mismatch(self):
  decide(self.c,self.x['id'],'approve','fixture')
  with self.assertRaises(ValueError): promote(self.c,[dict(self.record(),source='https://example.org/other')],approve,queue)
