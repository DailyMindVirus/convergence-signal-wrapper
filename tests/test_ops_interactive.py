import unittest, tempfile, pathlib, json, subprocess, sys, datetime
from ops.interactive import complete
from ops.__main__ import dbopen, decide, queue_rows
from ops.workflow import promote
from ops.__main__ import approve
from csw.coordinator import evaluate

class InteractiveTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
  self.path=pathlib.Path(self.tmp.name)/'db'; self.c=dbopen(self.path); self.addCleanup(self.c.close)
  self.day=datetime.date.today().isoformat()
  self.x=dict(id='form-test',title='Unique form test',url='https://www.reuters.com/synthetic/form',published=self.day,source_class='S3')
  self.c.execute('INSERT INTO candidates VALUES(?,?,?)',(self.x['id'],json.dumps(self.x),self.day)); self.c.commit(); decide(self.c,'form-test','approve','test')
 def answers(self): return ['incident','P2','intrusion','tech','','S3','US',self.day,self.day,'form-event','analyst','fixture','yes']
 def form(self,answers): return complete(queue_rows(self.c)[0],lambda _:next(answers),lambda _:None)
 def test_manual_record(self):
  x=self.form(iter(self.answers())); self.assertEqual(x['status'],'unverified'); self.assertEqual(x['actor'],'unknown'); self.assertEqual(x['tags'],['intrusion']); promote(self.c,[x],approve,queue_rows); evaluate([x],self.day)
 def test_missing_analyst(self):
  a=self.answers(); a[-3]=''; self.assertRaises(ValueError,self.form,iter(a))
 def test_cancel(self):
  a=self.answers(); a[-1]='no'; self.assertRaises(ValueError,self.form,iter(a)); self.assertEqual(self.c.execute('SELECT count(*) FROM reviews').fetchone()[0],0)
 def test_invalid_phase(self):
  a=self.answers(); a[1]='P3'; self.assertRaises(ValueError,self.form,iter(a))
 def test_dry_run(self):
  p=self.path.with_suffix('.json'); p.write_text(json.dumps([self.form(iter(self.answers()))])); r=subprocess.run([sys.executable,'-m','ops','--db',str(self.path),'promote',str(p),'--dry-run'],capture_output=True,text=True); self.assertEqual(r.returncode,0,r.stderr); self.assertEqual(self.c.execute('SELECT count(*) FROM reviews').fetchone()[0],0)
 def test_interactive_cli(self):
  r=subprocess.run([sys.executable,'-m','ops','--db',str(self.path),'promote','--interactive','--id','form-test'],input='\n'.join(self.answers())+'\n',capture_output=True,text=True); self.assertEqual(r.returncode,0,r.stderr); self.assertEqual(self.c.execute('SELECT count(*) FROM reviews').fetchone()[0],1)
