import json, sqlite3, os, subprocess, threading, argparse, datetime, time, fcntl, shutil
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DB=Path(os.environ.get('OFFICE_DB',str(ROOT/'office.db')))
AGENTS={'alex':('Alex','CTO'),'max':('Max','Developer'),'sam':('Sam','QA Engineer')}
def db():
 c=sqlite3.connect(DB,timeout=10); c.row_factory=sqlite3.Row; return c
def init():
 with db() as c:
  c.executescript('CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, agent TEXT, prompt TEXT, status TEXT DEFAULT "queued", result TEXT DEFAULT ""); CREATE TABLE IF NOT EXISTS agents(id TEXT PRIMARY KEY, paused INTEGER DEFAULT 0);')
  cols={r[1] for r in c.execute('PRAGMA table_info(tasks)')}
  if 'depends' not in cols: c.execute('ALTER TABLE tasks ADD COLUMN depends INTEGER REFERENCES tasks(id)')
  c.executemany('INSERT OR IGNORE INTO agents(id) VALUES (?)',[(a,) for a in AGENTS])
def state():
 with db() as c:
  return {'agents':[dict(id=r['id'],name=AGENTS[r['id']][0],role=AGENTS[r['id']][1],paused=bool(r['paused'])) for r in c.execute('SELECT * FROM agents')],'tasks':[dict(r) for r in c.execute('SELECT * FROM tasks ORDER BY id DESC')]}
HTML='''<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>AI Software House</title><style>body{background:#101827;color:#e5edf8;font:16px system-ui;margin:0;padding:24px;max-width:1000px;margin:auto}h1{font-size:30px}small{color:#aab8ca}section{display:flex;gap:14px;flex-wrap:wrap}article{background:#1d293b;border:1px solid #35445a;border-radius:16px;padding:18px;flex:1;min-width:190px}button,select,input{font:inherit;padding:10px;border-radius:8px;border:1px solid #52647a;background:#24344b;color:white}button{cursor:pointer}input{flex:1;min-width:220px}form{display:flex;gap:8px;flex-wrap:wrap;margin:25px 0}.desk{font-size:52px;text-align:center;padding:12px;background:#23364b;border-radius:12px}pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:180px;overflow:auto}#tasks article{margin-bottom:10px}a{color:#93c5fd}</style><h1>AI Software House</h1><p><small>v0.3 · un solo account autorizzato · worker sequenziale</small></p><section id="agents"></section><form id="new"><select id="agent"><option value="alex">Alex — CTO</option><option value="max">Max — Developer</option><option value="sam">Sam — QA</option></select><input id="prompt" required placeholder="Descrivi un compito"><button>Aggiungi task</button><button type="button" id="project">Nuovo progetto in 3 fasi</button></form><p><a href="http://127.0.0.1:8080/" target="_blank" rel="noopener noreferrer">Apri Roving Office locale</a> (se installato)</p><h2>Task e risultati</h2><div id="tasks"></div><p><a href="https://therovingoffice.com/docs/user/sources/codex.html">Collegamento ufficiale a Roving Office</a></p><script>const E=(t,s)=>{let e=document.createElement(t);e.textContent=s;return e};async function post(data){let r=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});if(!r.ok)alert(await r.text());await load()}async function load(){let s=await(await fetch('/api')).json();let a=document.querySelector('#agents');a.replaceChildren();for(let x of s.agents){let card=E('article','');card.append(E('div','🧑‍💻'));card.firstChild.className='desk';card.append(E('h3',x.name+' · '+x.role),E('p',x.paused?'In pausa':'Disponibile'));let b=E('button',x.paused?'Riattiva':'Pausa');b.onclick=()=>post({action:'pause',agent:x.id,paused:!x.paused});card.append(b);a.append(card)}let t=document.querySelector('#tasks');t.replaceChildren();for(let x of s.tasks){let c=E('article','');c.append(E('strong','#'+x.id+' · '+x.agent+' · '+x.status),E('p',x.prompt),E('pre',x.result));if(['review','blocked','quota'].includes(x.status)){let b=E('button',x.status==='review'?'Approva fase':x.status==='running'?'Recupera solo dopo arresto worker':'Riprova dopo verifica');b.onclick=()=>post({action:x.status==='review'?'approve':x.status==='running'?'recover':'retry',id:x.id});c.append(b)}if(x.depends)c.append(E('small','Dipende dal task #'+x.depends));t.append(c)}}document.querySelector('#new').onsubmit=async e=>{e.preventDefault();await post({action:'add',agent:document.querySelector('#agent').value,prompt:document.querySelector('#prompt').value});document.querySelector('#prompt').value=''};document.querySelector('#project').onclick=()=>{let p=document.querySelector('#prompt');if(p.value.trim())post({action:'project',prompt:p.value})};load();setInterval(load,3000)</script></html>'''
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  if self.headers.get('Host') not in ('127.0.0.1:8765','localhost:8765'): self.send_error(403); return
  if self.path not in ('/','/api'): self.send_error(404); return
  data=json.dumps(state()).encode() if self.path=='/api' else HTML.encode(); self.send_response(200); self.send_header('Content-Type','application/json' if self.path=='/api' else 'text/html; charset=utf-8'); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.end_headers(); self.wfile.write(data)
 def do_POST(self):
  try:
   if self.headers.get('Host') not in ('127.0.0.1:8765','localhost:8765') or self.path!='/api' or self.headers.get('Content-Type')!='application/json' or self.headers.get('Origin') not in ('http://127.0.0.1:8765','http://localhost:8765'): raise ValueError('Richiesta non autorizzata')
   n=int(self.headers['Content-Length']); assert 0<n<65536
   x=json.loads(self.rfile.read(n)); assert x.get('agent','alex') in AGENTS
   with db() as c:
    if x['action']=='add':
     assert isinstance(x['prompt'],str) and x['prompt'].strip(); c.execute('INSERT INTO tasks(agent,prompt) VALUES (?,?)',(x['agent'],x['prompt']))
    elif x['action']=='project':
     assert isinstance(x['prompt'],str) and x['prompt'].strip()
     prev=None
     for agent, instruction in [('alex','Definisci requisiti e piano in docs/PLAN.md. Non implementare.'),('max','Implementa il piano approvato in docs/PLAN.md ed esegui test.'),('sam','Revisiona implementazione e test. Documenta problemi senza modificare il codice.')]:
      prev=c.execute('INSERT INTO tasks(agent,prompt,depends) VALUES (?,?,?)',(agent,instruction+' Obiettivo: '+x['prompt'],prev)).lastrowid
    elif x['action'] in ('approve','retry','recover'):
     old={'approve':'review','retry':'blocked','recover':'running'}[x['action']]
     new='done' if x['action']=='approve' else 'queued'
     if x['action']=='retry':
      c.execute('UPDATE tasks SET status=? WHERE id=? AND status IN ("blocked","quota")',(new,int(x['id'])))
     elif x['action']=='recover':
      raise ValueError('Usare il comando recover da terminale con worker fermo')
     else: c.execute('UPDATE tasks SET status=? WHERE id=? AND status=?',(new,int(x['id']),old))
    elif x['action']=='pause': c.execute('UPDATE agents SET paused=? WHERE id=?',(int(bool(x['paused'])),x['agent']))
    else: raise ValueError('Azione sconosciuta')
   self.send_response(200); self.end_headers(); self.wfile.write(b'OK')
  except Exception: self.send_error(400,'Richiesta non valida')
def run(agent, folder, demo):
 folder=Path(folder).resolve(); assert folder.is_dir()
 with db() as c:
  c.execute('BEGIN IMMEDIATE'); paused=c.execute('SELECT paused FROM agents WHERE id=?',(agent,)).fetchone()[0]
  if paused: return False
  # One writer at a time: all roles share a single checkout and authorization.
  if c.execute('SELECT 1 FROM tasks WHERE status="running"').fetchone(): return False
  if c.execute('SELECT 1 FROM tasks WHERE status="quota"').fetchone(): return False
  if c.execute('SELECT 1 FROM tasks WHERE agent=? AND status="running"',(agent,)).fetchone(): return False
  task=c.execute('SELECT * FROM tasks WHERE agent=? AND status="queued" AND (depends IS NULL OR EXISTS (SELECT 1 FROM tasks parent WHERE parent.id=tasks.depends AND parent.status="done")) ORDER BY id LIMIT 1',(agent,)).fetchone()
  if not task: return False
  c.execute('UPDATE tasks SET status="running" WHERE id=?',(task['id'],))
 if demo: status,result='review','Simulazione: nessun modello chiamato, nessun file modificato.'
 else:
  try:
   p=subprocess.run(['codex','exec','--sandbox','workspace-write',f'Ruolo: {AGENTS[agent][1]}. Compito: {task["prompt"]}. Non effettuare push, merge o deploy. Riassumi le modifiche e i test.'],cwd=folder, capture_output=True,text=True,timeout=1800)
   status='review' if p.returncode==0 else 'blocked'; result=(p.stdout+'\n'+p.stderr)[-20000:]
   if p.returncode and any(term in result.lower() for term in ('usage limit','rate limit','rate_limit','quota exceeded','usage_limit')): status='quota'
  except Exception as e: status,result='blocked',str(e)
 with db() as c: c.execute('UPDATE tasks SET status=?,result=? WHERE id=?',(status,result,task['id']))
 print(status,flush=True)
 return True
if __name__=='__main__':
 init(); p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='cmd',required=True); sub.add_parser('serve'); sub.add_parser('recover'); w=sub.add_parser('worker'); w.add_argument('folder'); w.add_argument('--demo',action='store_true'); r=sub.add_parser('run');r.add_argument('agent',choices=AGENTS);r.add_argument('folder');r.add_argument('--demo',action='store_true'); r.add_argument('--loop',action='store_true'); a=p.parse_args()
 if a.cmd=='serve': print('http://127.0.0.1:8765',flush=True); ThreadingHTTPServer(('127.0.0.1',8765),Handler).serve_forever()
 elif a.cmd=='recover':
  with open(str(DB)+'.worker.lock','a') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   with db() as c: c.execute('UPDATE tasks SET status="blocked",result="Interruzione: verifica il checkout prima di riprovare." WHERE status="running"')
 elif a.cmd=='worker':
  with open(str(DB)+'.worker.lock','a') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   while True:
    for agent in AGENTS: run(agent,a.folder,a.demo)
    time.sleep(5)
 else:
  with open(str(DB)+'.worker.lock','a') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   while True:
    run(a.agent,a.folder,a.demo)
    if not a.loop: break
    time.sleep(5)
