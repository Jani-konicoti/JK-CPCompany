"""Run profile jobs with fixed Docker options and a private Unix socket."""
import base64
import http.server
import json
import os
import re
import selectors
import signal
import socketserver
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import quality
import staging

SCOPE = os.environ.get("OFFICE_JOB_SCOPE", "ai-software-house")
HELPER = os.environ.get("OFFICE_JOB_HELPER", "ai-software-house-job-runner")
LABEL = "it.ai-software-house.jobs=" + SCOPE
MAX_SNAPSHOT = quality.MAX_ARCHIVE + 1024 * 1024
LIMITS = [
    "--network=none", "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
    "--pids-limit=128", "--memory=768m", "--memory-swap=768m", "--cpus=1",
    "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=128m", "--log-driver=none",
    "--no-healthcheck", "--pull=never", "--env=HOME=/tmp", "--env=PYTHONDONTWRITEBYTECODE=1",
]
# This process runs in the helper. It can write only this job's fresh volume.
UNPACK = """
import os, sys, tarfile
os.umask(0o022)
with tarfile.open(fileobj=sys.stdin.buffer, mode='r|') as archive:
    for member in archive:
        if not (member.isdir() or member.isfile()):
            raise ValueError('Tipo di file non supportato')
        archive.extract(member, '/src', filter='data')
"""


def docker(*args, timeout=15, check=True, **kwargs):
    result = subprocess.run(["docker", *args], capture_output=True, timeout=timeout, **kwargs)
    if check and result.returncode:
        raise RuntimeError(result.stderr[-2000:].decode(errors="replace").strip() or "Operazione Docker fallita")
    return result


def bounded(args, seconds, limit, data=b""):
    with tempfile.TemporaryFile() as stdin, selectors.DefaultSelector() as selector:
        stdin.write(data)
        stdin.seek(0)
        with subprocess.Popen(["docker", *args], stdin=stdin,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as proc:
            selector.register(proc.stdout, selectors.EVENT_READ)
            deadline = time.monotonic() + seconds
            content = bytearray()
            try:
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not selector.select(remaining):
                        raise RuntimeError("Operazione interrotta per timeout")
                    chunk = os.read(proc.stdout.fileno(), min(65536, limit + 1 - len(content)))
                    if not chunk:
                        return proc.wait(timeout=max(0, deadline - time.monotonic())), bytes(content)
                    content.extend(chunk)
                    if len(content) > limit:
                        raise RuntimeError("Output eccessivo")
            finally:
                if proc.poll() is None:
                    proc.kill()


class Jobs:
    def __init__(self):
        self.expires = {}
        self.lock = threading.RLock()
        self.slots = threading.BoundedSemaphore(2)

    def start(self, name, image, argv, archive, duration):
        quality.validate_profile(image, argv)
        if archive is None:
            raise ValueError("Snapshot mancante")
        # Declared image volumes could create additional writable mounts.
        config = docker("image", "inspect", "--format", "{{json .Config.Volumes}}", image).stdout
        if json.loads(config):
            raise ValueError("Usa un’immagine senza VOLUME dichiarati")
        docker("volume", "create", "--label", LABEL, name)
        try:
            helper = name + "-copy"
            mount = "type=volume,source=" + name + ",target=/src"
            try:
                docker("run", "--rm", "-i", "--name", helper, "--label", LABEL, *LIMITS,
                       "--mount", mount + ",volume-nocopy", "--entrypoint", "python",
                       HELPER, "-I", "-c", UNPACK, stdin=archive, timeout=45)
            finally:
                docker("rm", "-f", helper, check=False)
            docker("create", "--name", name, "--label", LABEL, *LIMITS, "--user=65534:65534",
                   "--workdir=/src", "--mount", mount + ",readonly,volume-nocopy",
                   "--entrypoint=" + argv[0], image, *argv[1:])
            if duration == staging.TTL:
                docker("start", name)
            with self.lock:
                self.expires[name] = time.monotonic() + duration
        except Exception:
            self.remove(name)
            raise

    def remove(self, name):
        with self.lock:
            docker("rm", "-f", name, check=False)
            docker("volume", "rm", name, check=False)
            self.expires.pop(name, None)

    def clean_orphans(self):
        containers = docker("ps", "-aq", "--filter", "label=" + LABEL).stdout.split()
        for entry in containers:
            docker("rm", "-f", entry.decode())
        volumes = docker("volume", "ls", "-q", "--filter", "label=" + LABEL).stdout.split()
        for entry in volumes:
            docker("volume", "rm", entry.decode())

    def expire(self):
        with self.lock:
            for name, until in list(self.expires.items()):
                if time.monotonic() >= until:
                    self.remove(name)

    def dispatch(self, action, fields, archive):
        if action == "/health":
            docker("version", "--format", "{{.Server.Version}}", timeout=2)
            return {"ok": True}
        name = fields["name"]
        kind = "check" if action == "/check" else "preview"
        if not re.fullmatch("ai-office-" + kind + "-[0-9a-f]{32}", name):
            raise ValueError("Identificativo job non valido")
        if action in ("/check", "/start"):
            duration = fields["duration"] if action == "/check" else staging.TTL
            if type(duration) is not int or not (1 <= duration <= 300 or action == "/start"):
                raise ValueError("Durata di collaudo non valida")
            if not self.slots.acquire(blocking=False):
                raise ValueError("Runner occupato")
            try:
                with self.lock:
                    if name in self.expires:
                        raise ValueError("Job già presente")
                    if action == "/start" and any(n.startswith("ai-office-preview-") for n in self.expires):
                        raise ValueError("Anteprima già presente")
                    self.start(name, fields["image"], fields["argv"], archive, duration)
                if action == "/start":
                    return {"ok": True}
                try:
                    code, output = bounded(["start", "-a", name], duration, quality.MAX_LOG * 4)
                    return {"passed": code == 0, "exit_code": code,
                            "log": output[-quality.MAX_LOG:].decode(errors="replace")}
                finally:
                    self.remove(name)
            finally:
                self.slots.release()
        if action in ("/stop", "/request"):
            with self.lock:
                if name not in self.expires:
                    if action == "/stop":
                        return {"ok": True}
                    raise ValueError("Anteprima non attiva")
                if action == "/stop":
                    self.remove(name)
                    return {"ok": True}
                if time.monotonic() >= self.expires[name]:
                    raise ValueError("Anteprima scaduta")
            port = staging.port_valid(fields["port"])
            method, path, ctype = (fields[k] for k in ("method", "path", "ctype"))
            if method not in ("GET", "HEAD", "POST") or not path.startswith("/") or path.startswith("//"):
                raise ValueError("Richiesta di anteprima non valida")
            body = fields["body"]
            if len(base64.b64decode(body, validate=True)) > staging.MAX_BODY:
                raise ValueError("Richiesta troppo grande")
            payload = json.dumps({"port": port, "method": method, "path": path, "body": body,
                                  "headers": {"Content-Type": ctype} if ctype else {}}).encode()
            code, output = bounded(["exec", "-i", name, "python3", "-I", "-c", staging.CLIENT],
                                   10, staging.MAX_RESPONSE * 2, payload)
            if code:
                raise ValueError("Applicazione non pronta o risposta non supportata")
            return json.loads(output)
        raise ValueError("Operazione sconosciuta")


class Handler(http.server.BaseHTTPRequestHandler):
    def address_string(self):
        return "controller"

    def log_message(self, *_):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def do_POST(self):
        try:
            # Metadata stays off the HTTP headers so preview forms can send up to 256 KiB.
            length = int(self.headers["Content-Length"])
            meta_size = int(self.headers["X-Job-Size"])
            if not (0 < meta_size <= 512 * 1024 and meta_size <= length <= MAX_SNAPSHOT + meta_size):
                raise ValueError("Dimensione della richiesta non valida")
            fields = json.loads(self.rfile.read(meta_size))
            remaining = length - meta_size
            with tempfile.TemporaryFile() as archive:
                if remaining and self.path not in ("/start", "/check"):
                    raise ValueError("Snapshot imprevisto")
                while remaining:
                    chunk = self.rfile.read(min(remaining, 65536))
                    if not chunk:
                        raise ValueError("Snapshot incompleto")
                    archive.write(chunk)
                    remaining -= len(chunk)
                archive.seek(0)
                result = self.server.jobs.dispatch(self.path, fields, archive if length > meta_size else None)
            status = 200
        except (ValueError, KeyError, TypeError, RuntimeError, OSError, subprocess.SubprocessError) as error:
            status, result = 400, {"error": str(error)[:2000]}
        body = json.dumps(result).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


def main():
    jobs = Jobs()
    jobs.clean_orphans()
    path = Path(os.environ["OFFICE_JOB_SOCKET"])
    path.unlink(missing_ok=True)
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    with Server(str(path), Handler) as server:
        os.chmod(path, 0o666)  # The containing volume directory controls access.
        server.jobs = jobs
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            while not stop.wait(1):
                jobs.expire()
        finally:
            server.shutdown()
            jobs.clean_orphans()
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
