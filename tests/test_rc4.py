import io,json,sqlite3,tempfile,unittest,zipfile,threading,urllib.request,urllib.error,base64
from pathlib import Path
from unittest.mock import patch
from office import Office,Server,git,SCHEMA

class RC4Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.o=Office(self.root/'demo');self.p=self.o.project('Progetto','Obiettivo')
    def test_profile_persists_and_schema(self):
        a=self.o.management.profile(None,'Ada','Designer');self.o.management.profile(a,'Ada II','UX');o=Office(self.o.data)
        self.assertIn(a,o.management.schema(SCHEMA)['properties']['tasks']['items']['properties']['agent']['enum']);self.assertIn('Ada II',o.management.profiles_text());self.assertNotIn(a,SCHEMA['properties']['tasks']['items']['properties']['agent']['enum'])
    def test_profile_limit(self):
        for i in range(5):self.o.management.profile(None,'Extra '+str(i),'Developer')
        with self.assertRaises(ValueError):self.o.management.profile(None,'Nono','Developer')
    def test_agent_model_settings_migrate_and_are_captured_at_claim(self):
        with self.o.db() as c:
            c.execute('ALTER TABLE agents DROP COLUMN model')
            c.execute('ALTER TABLE agents DROP COLUMN reasoning_effort')
        office=Office(self.o.data)
        default=next(a for a in office.state()['agents'] if a['id']=='sam')
        self.assertEqual((default['model'],default['reasoning_effort']),('gpt-6.2-sol','low'))
        office.management.profile('sam','Sam','Tester','gpt-6.2-astra','high')
        office.management.profile('sam','Sam II','Tester')
        office.management.chat(self.p,'sam','Stato?')
        task=Office(self.o.data).claim('sam')
        office.management.profile('sam','Sam II','Tester','gpt-6.2-sol','medium')
        self.assertEqual((task['agent_model'],task['agent_effort']),('gpt-6.2-astra','high'))
        with self.assertRaises(ValueError):
            office.management.profile('sam','Sam II','Tester','--help','low')
    def test_concurrency_cap(self):
        a=self.o.management.profile(None,'Ada','Designer')
        for x in ('max','sam',a):self.o.management.chat(self.p,x,'Stato?')
        for x in ('alex','max','sam'):self.assertIsNotNone(self.o.claim(x))
        self.assertIsNone(self.o.claim(a))
    def test_chat_after_approval_does_not_change_git(self):
        with self.o.db() as c:c.execute("UPDATE projects SET status='approved' WHERE id=?",(self.p,))
        sha=git(self.o.repo(self.p),'rev-parse','HEAD');a=self.o.management.profile(None,'Ada','Designer');id=self.o.management.chat(self.p,a,'Come procede?');t=self.o.claim(a);self.assertEqual(id,t['id']);self.o.execute(t)
        self.assertEqual(git(self.o.repo(self.p),'rev-parse','HEAD'),sha);s=self.o.state();self.assertEqual(s['projects'][0]['status'],'approved');self.assertIn('Risposta dimostrativa',s['tasks'][0]['result'])
        self.o.management.chat(self.p,a,'E ora?');t=self.o.claim(a);self.assertIn('Come procede?',self.o.prompt(t))
    def test_chat_does_not_merge_even_if_runner_writes(self):
        self.o.management.chat(self.p,'max','Domanda');t=self.o.claim('max');sha=git(self.o.repo(self.p),'rev-parse','HEAD')
        def runner(t,r,w,e): (w/'unexpected').write_text('x');return 'done',{'summary':'ok','verdict':'done','tasks':[]}
        self.o.runner=runner;self.o.execute(t);self.assertEqual(sha,git(self.o.repo(self.p),'rev-parse','HEAD'));self.assertFalse((self.o.repo(self.p)/'unexpected').exists())
    def test_chat_validations(self):
        for p,a,m in [(999,'max','x'),(self.p,'unknown','x'),(self.p,'max',' '),(self.p,'max','a'*4001)]:
            with self.assertRaises(ValueError):self.o.management.chat(p,a,m)
    def test_supervisor(self):
        self.o.pause('alex',True);self.assertTrue(any('pausa' in x['message'] for x in self.o.state()['issues']));self.o.pause('alex',False);t=self.o.claim('alex');self.o.finish(t,'blocked',{'summary':'errore'},'');self.assertTrue(any('blocked' in x['message'] for x in self.o.state()['issues']))
    def test_backup_integrity(self):
        (self.o.repo(self.p)/'secret').write_text('untracked');(self.o.data/'dashboard-password').write_text('password');b=self.o.management.backup();z=zipfile.ZipFile(io.BytesIO(self.o.management.download(b['id'])));self.assertIsNone(z.testzip());self.assertEqual(set(z.namelist()),{'office.sqlite3','manifest.json','1.bundle'});self.assertEqual(json.loads(z.read('manifest.json'))['projects'][0]['sha'],git(self.o.repo(self.p),'rev-parse','HEAD'));db=self.root/'copy.sqlite';db.write_bytes(z.read('office.sqlite3'));c=sqlite3.connect(db);self.addCleanup(c.close);self.assertEqual(c.execute('pragma integrity_check').fetchone()[0],'ok');self.assertEqual(c.execute('select count(*) from projects').fetchone()[0],1);bundle=self.root/'1.bundle';bundle.write_bytes(z.read('1.bundle'));git(self.root,'clone','-b','ai-office-integration',str(bundle),str(self.root/'restored'));self.assertFalse((self.root/'restored'/'secret').exists())
    def test_backup_busy_and_download_validation(self):
        self.o.claim('alex');self.assertRaises(ValueError,self.o.management.backup);self.assertRaises(ValueError,self.o.management.download,'../office.sqlite3')
    def test_backup_automatic_and_retention(self):
        self.o.management.maybe_backup();self.assertFalse(self.o.state()['backups']);self.o.management.auto(True);self.o.management.maybe_backup();self.o.management.maybe_backup();self.assertEqual(len(self.o.state()['backups']),1)
        for i in range(7):self.o.management.backup()
        self.assertEqual(len(list(self.o.management.folder.glob('*.zip'))),7)
    def test_restore_preserves_history_and_revokes_approval(self):
        repo=self.o.repo(self.p);original=git(repo,'rev-parse','HEAD');(repo/'feature').write_text('feature');git(repo,'add','feature');git(repo,'commit','-m','Feature');old=git(repo,'rev-parse','HEAD')
        with self.o.db() as c:c.execute("UPDATE tasks SET status='done'");c.execute("UPDATE projects SET status='approved',approved_sha=?",(old,));c.execute('INSERT INTO checks VALUES (?,?,?,?,?,?,?)',(self.p,old,'image','[]',1,'ok',0))
        self.assertEqual(self.o.management.versions(self.p)[0]['sha'],old);new=self.o.management.restore_version(self.p,original);self.assertNotEqual(new,old);self.assertEqual(git(repo,'rev-parse','HEAD^'),old);self.assertFalse((repo/'feature').exists());s=self.o.state();self.assertEqual(s['projects'][0]['status'],'working');self.assertEqual(s['projects'][0]['approved_sha'],'');self.assertEqual(s['checks'],[]);self.assertEqual(s['tasks'][0]['kind'],'qa')
    def test_restore_requires_review_and_valid_sha(self):
        with self.assertRaises(ValueError):self.o.management.restore_version(self.p,'HEAD')
        with self.assertRaises(ValueError):self.o.management.restore_version(self.p,git(self.o.repo(self.p),'rev-parse','HEAD'))
    def test_dashboard_management_api(self):
        server=Server(self.o,0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();self.addCleanup(thread.join,2);self.addCleanup(server.server_close);self.addCleanup(server.shutdown);base=f'http://127.0.0.1:{server.server_port}'
        def post(data,csrf=server.token):return urllib.request.urlopen(urllib.request.Request(base+'/api/action',data=json.dumps(data).encode(),headers={'Origin':base,'Content-Type':'application/json','X-Office-CSRF':csrf}))
        with self.assertRaises(urllib.error.HTTPError) as err:post({'action':'backup'},'bad')
        self.assertEqual(err.exception.code,403)
        with post({'action':'agent_profile','name':'Ada','role':'UX'}) as r:a=json.load(r)['id']
        with post({'action':'chat','id':self.p,'agent':a,'message':'Hello'}) as r:self.assertIn('id',json.load(r))
        with post({'action':'backup'}) as r:b=json.load(r)['id']
        with urllib.request.urlopen(base+'/api/backup/'+b) as r:self.assertTrue(zipfile.is_zipfile(io.BytesIO(r.read())))
        with urllib.request.urlopen(base+'/api/project/1/versions') as r:self.assertTrue(json.load(r))
        with urllib.request.urlopen(base+'/api/state') as r:self.assertIn('issues',json.load(r))
    def test_backup_restore_to_new_directory(self):
        from tools.restore_backup import restore
        t=self.o.claim('alex');self.o.finish(t,'blocked',{'summary':'errore'},'');b=self.o.management.backup();dest=self.root/'recovery';self.assertEqual(restore(self.o.management.folder/b['id'],dest),'demo');o=Office(dest);self.assertEqual(git(o.repo(self.p),'rev-parse','HEAD'),git(self.o.repo(self.p),'rev-parse','HEAD'));task=o.state()['tasks'][0];self.assertEqual(task['status'],'blocked');self.assertEqual(task['resume_draft'],0);self.assertEqual(task['run_id'],'');self.assertEqual(o.state()['backups'],[])
        with self.assertRaises(ValueError):restore(self.o.management.folder/b['id'],dest)
    def test_restore_rejects_extra_files(self):
        from tools.restore_backup import restore
        b=self.o.management.backup();f=self.o.management.folder/b['id']
        with zipfile.ZipFile(f,'a') as z:z.writestr('../evil','bad')
        with self.assertRaises(ValueError):restore(f,self.root/'recovery')
        self.assertFalse((self.root/'recovery').exists())
if __name__=='__main__':unittest.main()
