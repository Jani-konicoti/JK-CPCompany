import base64, json, tempfile, threading, time, unittest, urllib.request, urllib.error
from pathlib import Path
from unittest.mock import patch
from office import Office, Server, git
import staging

IMAGE='registry.example.test/test@sha256:'+'b'*64
class Backend:
    def __init__(self):self.started=[];self.stopped=[];self.requests=[];self.result=(200,'text/html',b'<h1>Preview</h1>')
    def start(self,image,argv,name,source):self.started.append((name,source));assert (source/'README.md').exists()
    def stop(self,name):self.stopped.append(name)
    def request(self,*args):self.requests.append(args);return self.result

class RC3Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.o=Office(Path(self.tmp.name)/'live','live');self.p=self.o.project('Preview','Test preview');self.b=Backend();self.preview=staging.Preview(self.o,self.b);self.addCleanup(self.preview.stop)
        with self.o.db() as c:c.execute("UPDATE projects SET status='review' WHERE id=?",(self.p,))
    def start(self):return self.preview.start(self.p,IMAGE,['python3','app.py'],8000)
    def serve(self,server):
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start();self.addCleanup(t.join,2);self.addCleanup(server.server_close);self.addCleanup(server.shutdown);return f'http://127.0.0.1:{server.server_port}'
    def test_command_isolation(self):
        args=staging.command(IMAGE,['python3','--timeout=300'],'test',Path('/tmp/source'))
        for flag in ('--detach','--timeout=1800','--network=none','--read-only','--cap-drop=ALL','--http-proxy=false','--image-volume=ignore','--no-healthcheck','--log-driver=none'):self.assertIn(flag,args)
        self.assertNotIn('--publish',args);self.assertEqual(args[-1],'--timeout=300')
    def test_snapshot_and_stop(self):
        (self.o.repo(self.p)/'secret').write_text('untracked');s=self.start();name,src=self.b.started[0];self.assertEqual(s['sha'],git(self.o.repo(self.p),'rev-parse','HEAD'));self.assertFalse((src/'secret').exists());self.preview.stop();self.assertFalse(src.exists());self.assertEqual(self.b.stopped,[name]);self.assertIsNone(self.preview.state())
    def test_invalid_profiles(self):
        for image,argv,port in [('latest',['x'],8000),(IMAGE,'x',8000),(IMAGE,['x'],True),(IMAGE,['x'],80)]:
            with self.assertRaises(ValueError):self.preview.start(self.p,image,argv,port)
        self.assertFalse(self.b.started)
    def test_requires_review_or_approved(self):
        with self.o.db() as c:c.execute("UPDATE projects SET status='working' WHERE id=?",(self.p,))
        with self.assertRaises(ValueError):self.start()
        self.assertFalse(self.b.started)
    def test_demo_cannot_start(self):
        self.preview.office.mode='demo'
        with self.assertRaises(ValueError):self.start()
    def test_expiry(self):
        self.start();self.preview.session['expires']=time.time()-1
        self.assertIsNone(self.preview.state());self.preview.expire();self.assertTrue(self.b.stopped);self.assertIsNone(self.preview.session)
    def test_single_preview(self):
        first=self.start();second=self.start();self.assertNotEqual(first['url'],second['url']);self.assertEqual(len(self.b.stopped),1)
    def test_start_failure_cleans_snapshot(self):
        with patch.object(self.b,'start',side_effect=RuntimeError('fail')):
            with self.assertRaises(RuntimeError):self.start()
        self.assertIsNone(self.preview.state());self.assertTrue(self.b.stopped)
    def test_gateway_token_and_get(self):
        gateway=staging.Gateway(self.preview,0);base=self.serve(gateway);s=self.start()
        with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(base+'/')
        self.assertEqual(e.exception.code,403)
        req=urllib.request.Request(s['url']+'assets/file.js?q=1',headers={'Authorization':'secret','Cookie':'session=secret'})
        with urllib.request.urlopen(req) as r:
            self.assertEqual(r.read(),b'<h1>Preview</h1>');self.assertIn('frame-ancestors',r.headers['Content-Security-Policy']);self.assertNotIn('Set-Cookie',r.headers)
        self.assertEqual(self.b.requests[-1][2:],('GET','/assets/file.js?q=1','',b''))
    def test_post_origin(self):
        gateway=staging.Gateway(self.preview,0);base=self.serve(gateway);s=self.start()
        for origin,code in [('http://evil.example',403),(base,200)]:
            req=urllib.request.Request(s['url']+'api',data=b'{"a":1}',headers={'Origin':origin,'Content-Type':'application/json'})
            if code==403:
                with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(req)
                self.assertEqual(e.exception.code,403)
            else:
                with urllib.request.urlopen(req) as r:self.assertEqual(r.status,200)
        self.assertEqual(self.b.requests[-1][2:],('POST','/api','application/json',b'{"a":1}'))
    def test_invalid_response(self):
        self.start();token=self.preview.session['token']
        for result in [(302,'text/html',b''),(200,'application/octet-stream',b'a'),(200,'text/html',b'x'*(staging.MAX_RESPONSE+1))]:
            self.b.result=result
            with self.assertRaises(ValueError):self.preview.request(token,'GET','/','',b'')
    def test_dashboard_preview_api(self):
        server=Server(self.o,0);server.preview=self.preview;server.gateway=staging.Gateway(self.preview,0,dashboard_port=server.server_port);self.serve(server.gateway);base=self.serve(server)
        auth='Basic '+base64.b64encode(('office:'+server.password).encode()).decode();headers={'Authorization':auth}
        with urllib.request.urlopen(urllib.request.Request(base+'/api/state',headers=headers)) as r:state=json.load(r)
        data=json.dumps({'action':'preview_start','id':self.p,'image':IMAGE,'argv':['python3','app.py'],'port':8000}).encode()
        request=lambda h:urllib.request.Request(base+'/api/action',data=data,headers=h)
        h={**headers,'Content-Type':'application/json','Origin':base,'X-Office-CSRF':state['csrf']}
        with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(request({**h,'X-Office-CSRF':'bad'}))
        self.assertEqual(e.exception.code,403);self.assertFalse(self.b.started)
        with urllib.request.urlopen(request(h)) as r:s=json.load(r)
        self.assertIn('/p/',s['url'])
        with urllib.request.urlopen(urllib.request.Request(base+'/api/state',headers=headers)) as r:self.assertEqual(json.load(r)['staging']['sha'],s['sha'])
    def test_dashboard_check_and_publish_gate(self):
        server=Server(self.o,0);base=self.serve(server);auth='Basic '+base64.b64encode(('office:'+server.password).encode()).decode();h={'Authorization':auth,'Content-Type':'application/json','Origin':base,'X-Office-CSRF':server.token}
        def post(data):return urllib.request.urlopen(urllib.request.Request(base+'/api/action',data=json.dumps(data).encode(),headers=h))
        with patch('quality.verify',return_value={'passed':True,'exit_code':0,'log':'ok'}):
            with post({'action':'check','id':self.p,'image':IMAGE,'argv':['python3','test.py']}) as r:self.assertTrue(json.load(r)['passed'])
        for confirm in [False,True]:
            with self.assertRaises(urllib.error.HTTPError):post({'action':'publish','id':self.p,'confirm':confirm})
