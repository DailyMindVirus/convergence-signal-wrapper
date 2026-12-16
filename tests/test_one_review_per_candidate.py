import unittest, tempfile, pathlib, json, subprocess, sys, datetime
from ops.__main__ import dbopen, decide

class OneReviewPerCandidateTests(unittest.TestCase):
 def setUp(self):
  self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
  self.path = pathlib.Path(self.tmp.name) / 'db'
  self.c = dbopen(self.path); self.addCleanup(self.c.close)
  self.day = datetime.date.today().isoformat()
  for ident, title, url in (
   ('cand-a', 'Candidate A unique', 'https://www.cisa.gov/a'),
   ('cand-b', 'Candidate B unique', 'https://www.cisa.gov/b'),
  ):
   row = dict(id=ident, title=title, url=url, published=self.day, source_class='S1')
   self.c.execute('INSERT INTO candidates VALUES(?,?,?)', (ident, json.dumps(row), self.day))
   self.c.commit()
   decide(self.c, ident, 'approve', 'test')

 def answers(self, event):
  return '\n'.join(['incident', 'P2', 'intrusion', 'government', '', 'S1', 'US', self.day, self.day, event, 'analyst', 'fixture', 'yes']) + '\n'

 def promote(self, ident, event):
  return subprocess.run(
   [sys.executable, '-m', 'ops', '--db', str(self.path), 'promote', '--interactive', '--id', ident],
   input=self.answers(event), capture_output=True, text=True)

 def review_count(self):
  return self.c.execute('SELECT count(*) FROM reviews').fetchone()[0]

 def test_first_promotion_succeeds(self):
  r = self.promote('cand-a', 'event-a')
  self.assertEqual(r.returncode, 0, r.stderr)
  self.assertEqual(self.review_count(), 1)

 def test_second_promotion_same_candidate_blocked(self):
  first = self.promote('cand-a', 'event-a')
  self.assertEqual(first.returncode, 0, first.stderr)
  second = self.promote('cand-a', 'event-a-again')
  self.assertNotEqual(second.returncode, 0)
  self.assertIn('already has a review entry', second.stderr + second.stdout)
  self.assertEqual(self.review_count(), 1)

 def test_different_candidate_still_promoted(self):
  first = self.promote('cand-a', 'event-a')
  self.assertEqual(first.returncode, 0, first.stderr)
  other = self.promote('cand-b', 'event-b')
  self.assertEqual(other.returncode, 0, other.stderr)
  self.assertEqual(self.review_count(), 2)
