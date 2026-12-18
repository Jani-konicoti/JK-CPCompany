"""Independent, operator-configured test gate. No model-supplied commands.
Requires rootless Podman and a locally preloaded, digest-pinned image.
"""
import json, os, re, subprocess, tempfile, tarfile, uuid, time
from pathlib import Path

MAX_ARCHIVE=64*1024*1024
MAX_LOG=65536

def validate_profile(image, argv):
    if not isinstance(image,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9./:_-]*@sha256:[0-9a-f]{64}',image):
        raise ValueError('Immagine locale obbligatoriamente fissata con digest sha256')
    if not isinstance(argv,list) or not 1<=len(argv)<=32 or any(not isinstance(a,str) or not a or '\x00' in a or len(a)>1000 for a in argv):
        raise ValueError('Comando di test non valido: serve array JSON di argomenti')
    return image,argv

def command(image,argv,name,source,timeout=300):
    validate_profile(image,argv)
    return ['podman','run','--rm','--timeout='+str(timeout),'--no-healthcheck','--name',name,'--pull=never','--http-proxy=false','--image-volume=ignore','--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges','--pids-limit=128','--memory=768m','--memory-swap=768m','--cpus=1','--user=65534:65534','--tmpfs','/tmp:rw,noexec,nosuid,nodev,size=128m','--env','HOME=/tmp','--env','PYTHONDONTWRITEBYTECODE=1','--volume',str(source)+':/src:ro','--workdir','/src','--entrypoint',argv[0],image,*argv[1:]]

def extract_snapshot(repo,sha,dest):
    # No symlinks, submodules, devices or traversal. No host paths in the container.
    if not re.fullmatch(r'[0-9a-f]{40,64}',sha):raise ValueError('Commit non valido')
    archive=dest.parent/'snapshot.tar'
    with archive.open('wb') as f:
        subprocess.run(['git','-c','core.hooksPath=/dev/null','archive','--format=tar',sha],cwd=repo,stdout=f,stderr=subprocess.PIPE,timeout=60,check=True)
    if archive.stat().st_size>MAX_ARCHIVE:raise ValueError('Snapshot troppo grande')
    dest.mkdir(mode=0o755)
    with tarfile.open(archive) as tf:
        total=0
        for m in tf:
            target=(dest/m.name).resolve()
            if not target.is_relative_to(dest.resolve()) or not (m.isfile() or m.isdir()):raise ValueError('Snapshot non supportato: link o percorso speciale')
            total+=m.size
            if total>MAX_ARCHIVE:raise ValueError('Snapshot troppo grande')
            if m.isdir():target.mkdir(parents=True,exist_ok=True,mode=0o755);continue
            target.parent.mkdir(parents=True,exist_ok=True,mode=0o755)
            with tf.extractfile(m) as src,target.open('wb') as out:
                while chunk:=src.read(65536):out.write(chunk)
            target.chmod(0o644 | (0o111 if m.mode&0o111 else 0))
    for p in dest.rglob('*'):
        if p.is_dir():p.chmod(0o755)
    dest.chmod(0o755)

def verify(repo,sha,image,argv,timeout=300):
    validate_profile(image,argv)
    if os.environ.get('OFFICE_JOB_SOCKET'):
        import docker_jobs
        with tempfile.TemporaryDirectory(prefix='office-check-') as tmp:
            source=Path(tmp)/'source'
            extract_snapshot(repo,sha,source)
            return docker_jobs.verify(source,image,argv,timeout)
    if os.getuid()==0:raise RuntimeError('Collaudo consentito solo con Podman rootless')
    info=subprocess.run(['podman','info','--format','{{.Host.Security.Rootless}}'],capture_output=True,text=True,timeout=20,check=True)
    if info.stdout.strip()!='true':raise RuntimeError('Podman non rootless')
    name='ai-office-check-'+uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix='office-check-') as tmp:
        root=Path(tmp);source=root/'source';extract_snapshot(repo,sha,source)
        # Podman resolves the bind on the host. Make only the temporary parent traversable.
        root.chmod(0o711)
        log=root/'test.log'
        try:
            with log.open('wb') as f:
                proc=subprocess.Popen(command(image,argv,name,source),stdout=f,stderr=subprocess.STDOUT)
                deadline=time.monotonic()+timeout
                while proc.poll() is None:
                    if time.monotonic()>deadline or log.stat().st_size>MAX_LOG*4:
                        proc.kill();proc.wait();raise RuntimeError('Collaudo interrotto per tempo o log eccessivo')
                    time.sleep(.2)
            code=proc.returncode
            with log.open('rb') as f:f.seek(max(0,log.stat().st_size-MAX_LOG));text=f.read(MAX_LOG).decode(errors='replace')
            return {'passed':code==0,'exit_code':code,'log':text}
        finally:
            subprocess.run(['podman','rm','-f',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20,check=False)
