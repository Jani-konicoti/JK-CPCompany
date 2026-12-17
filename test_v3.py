import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import office
class V3(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.old=office.DB; self.addCleanup(setattr,office,'DB',self.old); office.DB=Path(self.tmp.name)/'db'; office.init()
  with office.db() as c: c.executemany('insert into tasks(agent,prompt) values (?,?)',[('alex','plan'),('max','build')])
 def test_quota_stops_shared_queue(self):
  with patch('office.subprocess.run',return_value=SimpleNamespace(returncode=1,stdout='',stderr='usage limit reached')): self.assertTrue(office.run('alex',self.tmp.name,False))
  self.assertFalse(office.run('max',self.tmp.name,True))
  with office.db() as c: self.assertEqual(c.execute('select status from tasks where agent="alex"').fetchone()[0],'quota')
 def test_running_blocks_other_writer(self):
  with office.db() as c:c.execute('update tasks set status="running" where agent="alex"')
  self.assertFalse(office.run('max',self.tmp.name,True))
