"""Optional Chromium smoke test with a fake preview backend, not real Podman/Codex.
Requires playwright and a local chromium executable. Run from repository root.
"""
import sys, tempfile, threading, shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from office import Office,Server
import staging
from playwright.sync_api import sync_playwright

class Backend:
    def start(self,*args):pass
    def stop(self,*args):pass
    def request(self,name,port,method,path,ctype,body):
        if path=='/api' and method=='POST':return 200,'application/json',b'{"message":"Dinamico OK"}'
        return 200,'text/html',b'''<!doctype html><h1>App di prova</h1><button id="go">Esegui</button><p id="result"></p><script>document.getElementById('go').onclick=async()=>{let r=await fetch('api',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});document.getElementById('result').textContent=(await r.json()).message}</script>'''

with tempfile.TemporaryDirectory() as tmp:
    o=Office(Path(tmp)/'live','live');pid=o.project('Progetto browser','Prova')
    with o.db() as c:c.execute("UPDATE projects SET status='review' WHERE id=?",(pid,))
    s=Server(o);s.preview.backend=Backend();g=staging.Gateway(s.preview);s.gateway=g
    threads=[threading.Thread(target=x.serve_forever,daemon=True) for x in (s,g)]
    for t in threads:t.start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,chromium_sandbox=True)
            ctx=browser.new_context(http_credentials={'username':'office','password':s.password},viewport={'width':1360,'height':1000})
            page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
            page.goto('http://127.0.0.1:8765')
            page.locator('#agentEdit').select_option('sam')
            assert page.locator('#agentModel').input_value() == 'gpt-6.2-sol'
            assert page.locator('#agentEffort').input_value() == 'low'
            page.locator('#agentModel').fill('gpt-6.2-astra')
            page.locator('#agentEffort').select_option('high')
            with page.expect_response(lambda response: response.url.endswith('/api/action')) as saved:
                page.get_by_role('button',name='Salva profilo').click()
            assert saved.value.ok
            page.reload()
            page.locator('#agentEdit').select_option('sam')
            assert page.locator('#agentModel').input_value() == 'gpt-6.2-astra'
            assert page.locator('#agentEffort').input_value() == 'high'
            for name, section in [('Incarichi','tasks'),('Chat','chat'),('Backup','maintenance'),
                                  ('Attività','activity'),('Progetti','projects')]:
                page.get_by_role('navigation').get_by_role('link',name=name,exact=True).click()
                page.locator('#'+section).wait_for(state='visible')
                assert page.locator('main > section:visible').count() == 1
            page.go_back()
            page.locator('#activity').wait_for(state='visible')
            page.go_forward()
            page.locator('#projects').wait_for(state='visible')
            page.reload()
            page.locator('#projects').wait_for(state='visible')
            page.locator('#office').wait_for(state='hidden')
            page.get_by_role('button',name='Versioni',exact=True).click()
            page.locator('#versions').wait_for(state='visible')
            page.locator('#closeVersions').click()
            page.get_by_role('button',name='Avvia anteprima web').click();page.locator('#image').fill('registry.example.test/test@sha256:'+'b'*64);page.locator('#argv').fill('["python3","app.py"]');page.locator('#profileRun').click()
            frame=page.frame_locator('#stageFrame');frame.get_by_role('heading',name='App di prova').wait_for();frame.get_by_role('button',name='Esegui').click();frame.get_by_text('Dinamico OK').wait_for();assert not errors,errors
            page.get_by_role('button',name='Ferma anteprima').click();page.locator('#stagingPanel').wait_for(state='hidden');assert s.preview.state() is None
            browser.close();print('Chromium smoke: login, profile form, isolated iframe, POST fetch, preview stop OK (fake backend).')
    finally:
        for x in (s,g):x.shutdown();x.server_close()
        for t in threads:t.join()
        s.preview.stop()
