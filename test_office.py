import tempfile, unittest
from pathlib import Path
import office
class Test(unittest.TestCase):
 def test_dependencies(self):
  with tempfile.TemporaryDirectory() as d:
   office.DB=Path(d)/'db';office.init()
   with office.db() as c:
    a=c.execute("insert into tasks(agent,prompt) values ('alex','plan')").lastrowid
    b=c.execute("insert into tasks(agent,prompt,depends) values ('max','build',?)",(a,)).lastrowid
   self.assertFalse(office.run('max',d,True));self.assertTrue(office.run('alex',d,True))
   self.assertFalse(office.run('max',d,True))
   with office.db() as c:c.execute("update tasks set status='done' where id=?",(a,))
   self.assertTrue(office.run('max',d,True))
   with office.db() as c:c.execute("update agents set paused=1 where id='sam'");c.execute("insert into tasks(agent,prompt) values ('sam','test')")
   self.assertFalse(office.run('sam',d,True))
if __name__=='__main__':unittest.main()
