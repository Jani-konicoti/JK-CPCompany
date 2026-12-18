"""Short-lived private HTTP preview. No host port is published by Podman.
Only an operator-selected image and argv are accepted; the model cannot call this API.
"""
import base64, hmac, json, os, re, secrets, subprocess, tempfile, threading, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import quality

PORT=8766
TTL=1800
MAX_BODY=256*1024
MAX_RESPONSE=2*1024*1024
# This fixed client runs INSIDE the container. No host URL, credentials or shell.
CLIENT='''import sys,json,base64,http.client
x=json.load(sys.stdin)
c=http.client.HTTPConnection('127.0.0.1',x['port'],timeout=5)
c.request(x['method'],x['path'],body=base64.b64decode(x['body']),headers=x['headers'])
r=c.getresponse(); b=r.read(2097153)
if len(b)>2097152: raise ValueError('response too large')
print(json.dumps({'status':r.status,'type':r.getheader('Content-Type','text/plain'),'body':base64.b64encode(b).decode()}))
'''
MIMES={'text/html','text/plain','text/css','text/javascript','application/javascript','application/json','image/png','image/jpeg','image/gif','image/webp','image/x-icon','font/woff','font/woff2'}

def port_valid(port):
    if type(port) is not int or not 1024<=port<=65535:raise ValueError('Porta interna non valida (1024–65535)')
    return port

def command(image,argv,name,source):
    args=quality.command(image,argv,name,source,timeout=TTL)
    return args[:2]+['--detach','--log-driver=none']+args[2:]

def rootless():
    if os.getuid()==0:raise RuntimeError('Preview richiede Podman rootless')
    r=subprocess.run(['podman','info','--format','{{.Host.Security.Rootless}}'],capture_output=True,text=True,timeout=20,check=True)
    if r.stdout.strip()!='true':raise RuntimeError('Podman non rootless')

class PodmanBackend:
    def start(self,image,argv,name,source):
        rootless()
        subprocess.run(command(image,argv,name,source),capture_output=True,timeout=40,check=True)
    def stop(self,name):
        subprocess.run(['podman','rm','-f','--ignore',name],capture_output=True,timeout=20,check=True)
    def request(self,name,port,method,path,ctype,body):
        x={'port':port,'method':method,'path':path,'headers':{'Content-Type':ctype} if ctype else {},'body':base64.b64encode(body).decode()}
        p=subprocess.run(['podman','exec','-i',name,'python3','-I','-c',CLIENT],input=json.dumps(x).encode(),capture_output=True,timeout=12,check=True)
        if len(p.stdout)>MAX_RESPONSE*2:raise ValueError('Risposta troppo grande')
        x=json.loads(p.stdout);return x['status'],x['type'],base64.b64decode(x['body'],validate=True)

class Preview:
    def __init__(self,office,backend=None):
        if backend is None and os.environ.get('OFFICE_JOB_SOCKET'):
            from docker_jobs import PreviewBackend
            backend=PreviewBackend()
        self.office=office;self.backend=backend or PodmanBackend();self.lock=threading.RLock();self.session=None;self.port=PORT
    def start(self,project,image,argv,port):
        quality.validate_profile(image,argv);port_valid(port)
        if self.office.mode!='live':raise ValueError('Preview dinamica disponibile solo in live')
        with self.lock:
            self.stop()
            with self.office.git_lock(),self.office.db() as c:
                row=c.execute('SELECT status FROM projects WHERE id=?',(project,)).fetchone()
                if not row or row['status'] not in ('review','approved'):raise ValueError('Serve un progetto in revisione o approvato')
                # Freeze an immutable commit; export only tracked files.
                import office
                sha=office.git(self.office.repo(project),'rev-parse','HEAD')
                temp=tempfile.TemporaryDirectory(prefix='office-preview-');root=Path(temp.name);source=root/'source'
                try:quality.extract_snapshot(self.office.repo(project),sha,source)
                except Exception:temp.cleanup();raise
            root.chmod(0o711)
            name='ai-office-preview-'+secrets.token_hex(16)
            try:self.backend.start(image,argv,name,source)
            except Exception:
                try:self.backend.stop(name)
                except Exception:pass
                temp.cleanup();raise
            self.session={'project':project,'sha':sha,'port':port,'name':name,'temp':temp,'token':secrets.token_urlsafe(32),'expires':time.time()+TTL}
            return self.state()
    def stop(self):
        with self.lock:
            s=self.session
            if s:
                # If removal fails, keep metadata for retry; conmon also enforces TTL.
                self.backend.stop(s['name']);s['temp'].cleanup();self.session=None
    def state(self):
        with self.lock:
            s=self.session
            if not s or s['expires']<=time.time():return None
            return {'project':s['project'],'sha':s['sha'],'expires':s['expires'],'url':f"http://127.0.0.1:{self.port}/p/{s['token']}/"}
    def expire(self):
        with self.lock:
            if self.session and self.session['expires']<=time.time():self.stop()
    def request(self,token,method,path,ctype,body):
        with self.lock:
            s=self.session
            if not s or s['expires']<=time.time() or not hmac.compare_digest(token,s['token']):raise PermissionError('Preview non disponibile')
            if method not in ('GET','HEAD','POST') or len(body)>MAX_BODY:raise ValueError('Richiesta non supportata')
            if not path.startswith('/') or path.startswith('//') or '\\' in path or len(path)>4096 or any(ord(c)<32 for c in path):raise ValueError('Percorso non valido')
            status,typ,data=self.backend.request(s['name'],s['port'],method,path,ctype,body)
            mime=typ.split(';')[0].strip().lower()
            if type(status) is not int or not 200<=status<=599 or 300<=status<400 or mime not in MIMES or len(data)>MAX_RESPONSE:raise ValueError('Risposta non supportata (redirect, formato o dimensione)')
            return status,mime+('; charset=utf-8' if mime.startswith('text/') or mime in ('application/javascript','application/json') else ''),data

class Gateway(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,preview,port=PORT,dashboard_port=8765,bind='127.0.0.1'):
        self.preview=preview;self.dashboard_port=dashboard_port
        super().__init__((bind,port),Handler);preview.port=self.server_port
    def service_actions(self):
        try:self.preview.expire()
        except Exception:pass

class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup();self.connection.settimeout(15)
    def log_message(self,*args):pass
    def reply(self,status,ctype,data):
        self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Content-Type-Options','nosniff')
        # Preview has a separate origin, no dashboard cookies/credentials are forwarded.
        dp=self.server.dashboard_port
        self.send_header('Content-Security-Policy',f"default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-src 'none'; worker-src 'none'; object-src 'none'; sandbox allow-scripts allow-same-origin allow-forms; frame-ancestors http://127.0.0.1:{dp}")
        self.end_headers()
        if self.command!='HEAD':self.wfile.write(data)
    def serve(self):
        try:
            origin=f'http://127.0.0.1:{self.server.server_port}'
            if self.headers.get('Host')!=origin[7:]:raise PermissionError()
            m=re.fullmatch(r'/p/([A-Za-z0-9_-]{43})(/[^#]*)',self.path)
            if not m:raise PermissionError()
            body=b'';ctype=''
            if self.command=='POST':
                if self.headers.get('Origin')!=origin or self.headers.get('Transfer-Encoding'):raise PermissionError()
                n=int(self.headers.get('Content-Length','0'));ctype=self.headers.get('Content-Type','')
                if not 0<=n<=MAX_BODY or ctype.split(';')[0] not in ('application/json','application/x-www-form-urlencoded','text/plain'):raise ValueError('POST non supportato')
                body=self.rfile.read(n)
            status,typ,data=self.server.preview.request(m[1],self.command,m[2],ctype,body)
            self.reply(status,typ,data)
        except PermissionError:self.reply(403,'text/plain',b'Preview privata non disponibile')
        except Exception:self.reply(502,'text/plain; charset=utf-8',b'Applicazione non pronta o risposta non supportata. Riprova.')
    do_GET=do_HEAD=do_POST=serve
