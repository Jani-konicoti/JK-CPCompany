import base64, json, os, tempfile, threading, unittest, urllib.request, urllib.error
from pathlib import Path
from unittest.mock import patch
from office import Office, Bridge, Server, git
import quality

IMAGE='registry.example.test/test@sha256:'+'a'*64
class RC2Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
 def reviewed(self):
  o=Office(self.root/'live','live');p=o.project('Test','Test gate')
  with o.db() as c:c.execute("UPDATE projects SET status='review' WHERE id=?",(p,))
  return o,p
 def test_no_live_approval_without_check(self):
  o,p=self.reviewed()
  with self.assertRaisesRegex(ValueError,'collaudo indipendente'):o.approve(p)
 def test_failed_check_blocks(self):
  o,p=self.reviewed()
  with patch('quality.verify',return_value={'passed':False,'exit_code':1,'log':'failed'}):o.check(p,IMAGE,['python','-m','unittest'])
  self.assertEqual(o.state()['checks'][0]['passed'],0)
  with self.assertRaises(ValueError):o.approve(p)
 def test_passed_check_approves_exact_commit(self):
  o,p=self.reviewed()
  with patch('quality.verify',return_value={'passed':True,'exit_code':0,'log':'ok'}):o.check(p,IMAGE,['python','-m','unittest'])
  o.approve(p);self.assertEqual(o.state()['projects'][0]['status'],'approved')
 def test_changed_commit_requires_recheck(self):
  o,p=self.reviewed()
  with patch('quality.verify',return_value={'passed':True,'exit_code':0,'log':'ok'}):o.check(p,IMAGE,['python','-m','unittest'])
  git(o.repo(p),'commit','--allow-empty','-m','Changed')
  with self.assertRaises(ValueError):o.approve(p)
 def test_profile_requires_digest_and_array(self):
  for i,a in [('python:latest',['python']), (IMAGE,'python'),(IMAGE,[]),(IMAGE,['']), (IMAGE,['a\x00b'])]:
   with self.assertRaises(ValueError):quality.validate_profile(i,a)
 def test_container_flags(self):
  args=quality.command(IMAGE,['python','-m','unittest'],'test',self.root/'snapshot')
  for flag in ['--pull=never','--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges','--pids-limit=128','--memory=768m','--user=65534:65534']:self.assertIn(flag,args)
  self.assertNotIn('--privileged',args);self.assertEqual(args[-3:],[IMAGE,'-m','unittest'])
 def test_snapshot_only_tracked(self):
  o,p=self.reviewed();r=o.repo(p);(r/'untracked-secret').write_text('not in snapshot');dest=self.root/'source';quality.extract_snapshot(r,git(r,'rev-parse','HEAD'),dest);self.assertTrue((dest/'README.md').exists());self.assertFalse((dest/'untracked-secret').exists());self.assertFalse((dest/'.git').exists())
 def test_snapshot_rejects_symlink(self):
  o,p=self.reviewed();r=o.repo(p);(r/'link').symlink_to('/etc/passwd');git(r,'add','link');git(r,'commit','-m','link')
  with self.assertRaises(ValueError):quality.extract_snapshot(r,git(r,'rev-parse','HEAD'),self.root/'source')
 def test_live_http_auth(self):
  o,p=self.reviewed();server=Server(o,0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();self.addCleanup(thread.join,2);self.addCleanup(server.server_close);self.addCleanup(server.shutdown);base=f'http://127.0.0.1:{server.server_port}'
  for path in ['/api/state','/','/api/project/1/zip']:
   with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(base+path)
   self.assertEqual(e.exception.code,401)
  auth='Basic '+base64.b64encode(('office:'+server.password).encode()).decode();headers={'Authorization':auth}
  with urllib.request.urlopen(urllib.request.Request(base+'/api/state',headers=headers)) as r:token=json.load(r)['csrf']
  data=json.dumps({'action':'approve','id':p}).encode()
  with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(urllib.request.Request(base+'/api/action',data=data,headers={**headers,'Content-Type':'application/json','Origin':base,'X-Office-CSRF':token}))
  self.assertEqual(e.exception.code,400)
  self.assertEqual((o.data/'dashboard-password').stat().st_mode&0o777,0o600)
 def test_bridge_invalid_config(self):
  f=self.root/'endpoint';b=Bridge(f)
  for x in [None,[],{'url':None},{'url':'http://localhost:8080/aop/v0/events'}]:
   f.write_text(json.dumps(x));self.assertFalse(b.emit({},'x','session.start',{}))
 def test_oversize_event_does_not_hide_following(self):
  o=Office(self.root/'demo');p=self.root/'log';p.write_bytes(b'x'*(1024*1024+100)+b'\n'+json.dumps({'type':'item.started','item':{'type':'command_execution','id':'cmd'}}).encode()+b'\n');events=[];offset=o.stream_events(p,0,set(),lambda typ,payload:events.append(typ));self.assertEqual(offset,p.stat().st_size);self.assertEqual(events,['tool.start'])
 def test_blocked_task_keeps_draft(self):
  o=Office(self.root/'demo');o.project('Test','Test');t=o.claim('alex');o.finish(t,'blocked',{'summary':'timeout'},'');self.assertEqual(o.state()['tasks'][0]['resume_draft'],1)
