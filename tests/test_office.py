import concurrent.futures, json, os, tempfile, threading, time, unittest, urllib.request, urllib.error, zipfile, io
from pathlib import Path
from unittest.mock import patch
from office import Office, Bridge, Server, git, AGENTS, SafePreview

class OfficeTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.o=Office(Path(self.tmp.name)/'data')
 def task(self,a):
  t=self.o.claim(a);self.assertIsNotNone(t);self.o.execute(t);return t
 def project(self):return self.o.project('Demo','Crea applicazione')
 def plan(self):p=self.project();self.task('alex');return p
 def finish(self):
  p=self.plan()
  with concurrent.futures.ThreadPoolExecutor(3) as pool:
   tasks=[self.o.claim(a) for a in AGENTS];self.assertTrue(all(tasks));self.assertEqual(len({t['run_id'] for t in tasks}),3);self.assertIsNone(self.o.claim('sam'));list(pool.map(self.o.execute,tasks))
  self.task('sam');return p
 def test_full_workflow_and_approval(self):
  p=self.finish();s=self.o.state();self.assertEqual(s['projects'][0]['status'],'review');self.assertEqual(len(s['tasks']),5);self.assertTrue(all(t['status']=='done' for t in s['tasks']));self.o.approve(p);self.assertEqual(self.o.state()['projects'][0]['status'],'approved')
  z=zipfile.ZipFile(io.BytesIO(self.o.artifact(p,'zip')));self.assertTrue(all('demo-'+a+'.txt' in z.namelist() for a in AGENTS));self.assertNotIn('.git',z.namelist());self.assertIn('docs/REVIEW.md',z.namelist())
 def test_no_work_before_plan(self):
  self.project();self.assertIsNone(self.o.claim('max'));self.assertIsNone(self.o.claim('sam'))
 def test_agent_pause(self):
  self.project();self.o.pause('alex',True);self.assertIsNone(self.o.claim('alex'));self.o.pause('alex',False);self.task('alex')
 def test_quota_shared_and_resume(self):
  self.plan();t=self.o.claim('max');self.o.finish(t,'quota',{'summary':'Limit'},'');self.assertIsNone(self.o.claim('alex'));self.assertEqual(self.o.state()['quota'],-1);self.o.quota(0);self.assertIsNotNone(self.o.claim('alex'));self.assertIsNotNone(self.o.claim('max'))
 def test_scheduled_resume(self):
  self.project();self.o.quota(time.time()+100);self.assertIsNone(self.o.claim('alex'))
  with patch('office.now',return_value=time.time()+101):self.assertIsNotNone(self.o.claim('alex'))
 def test_recover_preserves_workspace(self):
  self.project();t=self.o.claim('alex');run,work=self.o.workspace(t);(work/'draft.txt').write_text('draft');self.o.recover();self.assertEqual(self.o.state()['tasks'][0]['status'],'blocked');self.assertTrue((work/'draft.txt').exists());self.o.retry(t['id']);new=self.o.claim('alex');self.assertNotEqual(t['run_id'],new['run_id']);_,newwork=self.o.workspace(new);self.assertEqual((newwork/'draft.txt').read_text(),'draft')
 def test_conflict_blocks_and_clean(self):
  p=self.plan();ta=self.o.claim('alex');tb=self.o.claim('max');ra,wa=self.o.workspace(ta);rb,wb=self.o.workspace(tb);(wa/'README.md').write_text('A\n');(wb/'README.md').write_text('B\n');self.o.integrate(ta,wa)
  with self.assertRaises(RuntimeError):self.o.integrate(tb,wb)
  self.assertEqual((self.o.repo(p)/'README.md').read_text(),'A\n');self.assertEqual(git(self.o.repo(p),'status','--porcelain'),'');self.assertEqual((wb/'README.md').read_text(),'B\n')
 def test_blocked_parallel_build_retries_once_on_updated_base(self):
  self.plan()
  task=self.o.claim('sam')
  _,work=self.o.workspace(task)
  (work/'test_draft.txt').write_text('draft')
  self.o.finish(task,'blocked',{'summary':'Checkout incompleto'},'')
  self.task('alex')
  self.o.retry_after_integration()
  self.assertIsNone(self.o.claim('sam'))
  self.task('max')
  self.o.retry_after_integration()
  second=self.o.claim('sam')
  self.assertEqual(second['attempt'],2)
  _,updated=self.o.workspace(second)
  self.assertEqual((updated/'test_draft.txt').read_text(),'draft')
  self.assertTrue((updated/'demo-max.txt').exists())
  self.o.finish(second,'blocked',{'summary':'Difetto ancora presente'},'')
  self.o.retry_after_integration()
  self.assertIsNone(self.o.claim('sam'))
 def test_review_fail_creates_repair(self):
  p=self.plan()
  for a in AGENTS:self.task(a)
  t=self.o.claim('sam');self.o.finish(t,'done',{'summary':'Test fallito','verdict':'fail','tasks':[]},'sha');s=self.o.state();self.assertEqual(s['projects'][0]['round'],1);self.assertEqual(s['tasks'][0]['kind'],'qa');self.assertEqual(s['tasks'][1]['kind'],'repair');self.assertIsNone(self.o.claim('sam'));self.assertIsNotNone(self.o.claim('max'))
 def test_invalid_plan_does_not_schedule(self):
  self.project();self.o.runner=lambda *a:('done',{'summary':'wrong','verdict':'done','tasks':[{'title':'x','instruction':'x','agent':'bad'}]});self.task('alex');self.assertEqual(self.o.state()['tasks'][0]['status'],'blocked');self.assertEqual(len(self.o.state()['tasks']),1)
 def test_publish_requires_approval(self):
  p=self.project()
  with self.assertRaises(ValueError):self.o.publish(p)
  with self.assertRaises(ValueError):self.o.approve(p)
 def test_bridge_rejects_nonlocal(self):
  f=Path(self.tmp.name)/'endpoint';f.write_text(json.dumps({'url':'https://example.com/events','token':'secret'}));b=Bridge(f);self.assertIsNone(b.config());self.assertFalse(b.emit({},'x','session.start',{}))
 def test_live_avatar_survives_task_and_has_one_identity(self):
  bridge=Bridge()
  live=Office(Path(self.tmp.name)/'live','live',bridge=bridge,
              runner=lambda *args:('done',{'summary':'Piano','verdict':'done','tasks':[
                  {'title':'Build','instruction':'Implementa','agent':'max'}]}))
  live.project('Demo','Prova presenza')
  with patch.object(bridge,'emit',return_value=True) as emit:
   live.staff_presence((),'session.heartbeat')
   self.assertEqual(len(emit.call_args_list),3)
   live.execute(live.claim('alex'),keep_avatar=True)
   alex_events=[call.args[2] for call in emit.call_args_list if call.args[1]=='office-staff-alex']
   self.assertEqual(alex_events,['session.heartbeat','session.start','turn.start','turn.end'])
   live.staff_presence((),'session.end')
   self.assertEqual(emit.call_args.args[2],'session.end')
 def test_bridge_envelope_no_prompt(self):
  f=Path(self.tmp.name)/'endpoint';f.write_text(json.dumps({'url':'http://127.0.0.1:8080/office/ABCDEFGH/aop/v0/events','token':'secret','keycard':'ABCDEFGH'}));b=Bridge(f)
  class Response:
   status=202
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def read(self,*args):return b'{"accepted":1}'
  with patch('office.urllib.request.build_opener') as op:
   op.return_value.open.return_value=Response();self.assertTrue(b.emit({'agent':'alex','project_id':1,'prompt':'PRIVATE'},'sid','turn.start',{'title':'Pianificazione'}));req=op.return_value.open.call_args.args[0];body=json.loads(req.data);self.assertEqual(body['session']['actor'],'Alex Architect');self.assertEqual(body['aop'],'0.2');self.assertNotIn('PRIVATE',req.data.decode());self.assertEqual(req.get_header('X-roving-office-token'),'secret')
 def test_http_and_csrf(self):
  srv=Server(self.o,0);thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start();self.addCleanup(srv.server_close);self.addCleanup(srv.shutdown);base=f'http://127.0.0.1:{srv.server_port}'
  with urllib.request.urlopen(base+'/api/state') as r:token=json.load(r)['csrf']
  data=json.dumps({'action':'project','name':'API','goal':'Demo'}).encode()
  def req(headers):return urllib.request.Request(base+'/api/action',data=data,headers={'Content-Type':'application/json',**headers})
  with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(req({'Origin':base}));
  self.assertEqual(e.exception.code,403)
  with urllib.request.urlopen(req({'Origin':base,'X-Office-CSRF':token})) as r:self.assertEqual(json.load(r)['id'],1)
  with urllib.request.urlopen(base+'/') as r:self.assertIn(b'La tua software house',r.read());self.assertIn("default-src 'none'",r.headers['Content-Security-Policy'])
 def test_no_duplicate_claim(self):
  self.project()
  with concurrent.futures.ThreadPoolExecutor(5) as pool:claims=list(pool.map(lambda _:self.o.claim('alex'),range(5)))
  self.assertEqual(sum(t is not None for t in claims),1)
 def test_git_url_validation(self):
  for u in ['file:///tmp/x','https://user:token@github.com/u/r','https://evil.com/u/r','ext::sh -c evil']:
   with self.assertRaises(ValueError):self.o.project('Bad','Bad',u)
 def test_event_translation_redacts_commands(self):
  p=Path(self.tmp.name)/'events.jsonl';p.write_text('\n'.join(json.dumps(x) for x in [{'type':'item.started','item':{'type':'command_execution','id':'item_1','command':'secret command'}},{'type':'item.completed','item':{'type':'command_execution','id':'item_1','exit_code':1,'command':'secret command'}}])+'\n');events=[];offset=self.o.stream_events(p,0,set(),lambda typ,payload:events.append((typ,payload)));self.assertEqual(offset,p.stat().st_size);self.assertEqual([x[0] for x in events],['tool.start','tool.end']);self.assertEqual(events[-1][1]['status'],'error');self.assertNotIn('secret',str(events))
 def test_preview_removes_active_content(self):
  html='<head><meta http-equiv="refresh" content="0;url=https://evil.com"></head><h1 onclick="bad()">Hello</h1><script>bad()</script><a href="https://evil.com">link</a><img src="https://evil.com">';out=SafePreview.render(html);self.assertIn('<h1>Hello</h1>',out);self.assertNotIn('evil.com',out);self.assertNotIn('bad()',out)
 def test_mode_separation(self):
  with self.assertRaises(ValueError):Office(self.o.data,'live')
 def test_worker_end_to_end(self):
  p=self.project();thread=threading.Thread(target=self.o.worker);thread.start()
  try:
   deadline=time.time()+15
   while time.time()<deadline and self.o.state()['projects'][0]['status']!='review':time.sleep(.1)
   self.assertEqual(self.o.state()['projects'][0]['status'],'review')
  finally:self.o.stop.set();thread.join(10)
  self.assertFalse(thread.is_alive())
 def test_fake_codex_subprocess(self):
  # Exercise the actual subprocess runner with a local deterministic CLI stand-in.
  root=Path(self.tmp.name);bin=root/'bin';bin.mkdir();fake=bin/'codex';fake.write_text("#!/usr/bin/env python3\nimport sys,json,pathlib\na=sys.argv;sys.stdin.read()\npathlib.Path(a[a.index('--output-last-message')+1]).write_text(json.dumps({'summary':'fake cli','verdict':'done','tasks':[{'title':'test','instruction':'build','agent':'max'}]}))\nprint(json.dumps({'type':'turn.completed'}),flush=True)\n");fake.chmod(0o700)
  live=Office(root/'live','live');p=live.project('Mock','Test')
  live.management.profile('alex','Alex','Planner','gpt-6.2-astra','high');t=live.claim('alex')
  original=fake.read_text()
  fake.write_text(original.replace('a=sys.argv;sys.stdin.read()', 'a=sys.argv;sys.stdin.read()\nassert a[a.index("--model")+1]=="gpt-6.2-astra"\nassert \'model_reasoning_effort="high"\' in a'))
  with patch.dict(os.environ,{'PATH':str(bin)+os.pathsep+os.environ['PATH']}):live.execute(t)
  self.assertEqual(live.state()['projects'][0]['status'],'working');self.assertEqual(len(live.state()['tasks']),3)
 def test_fake_codex_quota_subprocess(self):
  root=Path(self.tmp.name);bin=root/'bin';bin.mkdir();fake=bin/'codex';fake.write_text("#!/usr/bin/env python3\nimport sys,json\nsys.stdin.read();print(json.dumps({'type':'error','message':'usage limit reached'}));sys.exit(1)\n");fake.chmod(0o700)
  live=Office(root/'live','live');live.project('Mock','Test');t=live.claim('alex')
  with patch.dict(os.environ,{'PATH':str(bin)+os.pathsep+os.environ['PATH']}):live.execute(t)
  self.assertEqual(live.state()['quota'],-1);self.assertEqual(live.state()['tasks'][0]['status'],'quota')
if __name__=='__main__':unittest.main()
