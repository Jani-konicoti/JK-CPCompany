"""Exercise the running Compose stack and real Docker/AOP transports."""
import base64
import contextlib
import http.client
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from office import Bridge, Office, Server, git
import staging


def demo_request(path, data=None, csrf=None):
    with contextlib.closing(http.client.HTTPConnection("controller", 8765, timeout=5)) as conn:
        headers = {"Host": "127.0.0.1:8765"}
        if data is not None:
            headers.update({"Origin": "http://127.0.0.1:8765", "X-Office-CSRF": csrf,
                            "Content-Type": "application/json"})
        conn.request("POST" if data is not None else "GET", path,
                     json.dumps(data).encode() if data is not None else None, headers)
        response = conn.getresponse()
        if response.status != 200:
            raise AssertionError((response.status, response.read()))
        return json.load(response)


@contextlib.contextmanager
def running(server):
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    try:
        yield
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


APP = """
from http.server import BaseHTTPRequestHandler, HTTPServer
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type', 'text/html')
        self.end_headers()
        self.wfile.write(b'<h1>Staging RC5</h1>')
    def do_POST(self):
        data = self.rfile.read(int(self.headers['Content-Length']))
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(data)
HTTPServer(('127.0.0.1', 8000), Handler).serve_forever()
"""

ISOLATION = """
import errno, os, socket
from pathlib import Path
assert os.getuid() == 65534
assert not Path('/var/run/docker.sock').exists()
assert not Path('/data').exists()
assert not Path('untracked').exists()
assert not Path('.git').exists()
assert Path('app.py').exists()
assert set(socket.if_nameindex()) == {(1, 'lo')}
try:
    Path('cannot-write').write_text('x')
except OSError as error:
    assert error.errno in (errno.EROFS, errno.EACCES)
else:
    raise AssertionError('snapshot is writable')
print('isolation verified')
"""


class ComposeIntegration(unittest.TestCase):
    def test_demo_controller_and_separate_worker(self):
        state = demo_request("/api/state")
        self.assertEqual(state["mode"], "demo")
        self.assertTrue(state["office_url"])
        project = demo_request("/api/action", {
            "action": "project", "name": "Integrazione Docker " + uuid.uuid4().hex[:8],
            "goal": "Verifica controller e worker separati",
        }, state["csrf"])["id"]
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            state = demo_request("/api/state")
            if any(p["id"] == project and p["status"] == "review" for p in state["projects"]):
                break
            time.sleep(0.5)
        else:
            self.fail("Il worker Compose non ha completato la demo")
        self.assertEqual(len([t for t in state["tasks"] if t["project_id"] == project and t["status"] == "done"]), 5)
        demo_request("/api/action", {"action": "approve", "id": project}, state["csrf"])
        self.assertTrue(demo_request("/api/action", {"action": "backup"}, state["csrf"])["id"])

    def test_live_check_and_staging_use_real_engine(self):
        image = os.environ["OFFICE_TEST_IMAGE"]
        with tempfile.TemporaryDirectory() as tmp:
            office = Office(tmp, "live")
            project = office.project("Live isolato", "Fixture senza richieste a Codex")
            repo = office.repo(project)
            (repo / "app.py").write_text(APP)
            (repo / "verify.py").write_text(ISOLATION)
            (repo / "untracked").write_text("excluded")
            git(repo, "add", "app.py", "verify.py")
            git(repo, "commit", "-m", "Docker fixture")
            with office.db() as db:
                db.execute("UPDATE projects SET status='review' WHERE id=?", (project,))
            dashboard = Server(office, 0)
            gateway = staging.Gateway(dashboard.preview, 0, dashboard.server_port)
            dashboard.gateway = gateway
            self.addCleanup(dashboard.preview.stop)
            base = f"http://127.0.0.1:{dashboard.server_port}"
            auth = base64.b64encode(("office:" + dashboard.password).encode()).decode()

            def post(action, **fields):
                body = json.dumps({"action": action, "id": project, **fields}).encode()
                req = urllib.request.Request(base + "/api/action", body, {
                    "Authorization": "Basic " + auth, "Origin": base, "Content-Type": "application/json",
                    "X-Office-CSRF": dashboard.token,
                })
                with urllib.request.urlopen(req, timeout=45) as response:
                    return json.load(response)

            with running(dashboard), running(gateway):
                with self.assertRaises(urllib.error.HTTPError) as rejected:
                    post("approve")
                self.assertEqual(rejected.exception.code, 400)
                self.assertFalse(post("check", image=image, argv=["python3", "-c", "raise SystemExit(4)"])["passed"])
                result = post("check", image=image, argv=["python3", "verify.py"])
                self.assertTrue(result["passed"], result)
                self.assertIn("isolation verified", result["log"])
                post("approve")
                result = post("preview_start", image=image, argv=["python3", "app.py"], port=8000)
                try:
                    deadline = time.monotonic() + 12
                    while True:
                        try:
                            with urllib.request.urlopen(result["url"], timeout=4) as response:
                                self.assertIn(b"Staging RC5", response.read())
                            break
                        except urllib.error.HTTPError as error:
                            if error.code != 502 or time.monotonic() >= deadline:
                                raise
                            time.sleep(0.2)
                    payload = json.dumps({"text": "a" * 100000}).encode()
                    request = urllib.request.Request(result["url"], payload, {
                        "Origin": f"http://127.0.0.1:{gateway.server_port}", "Content-Type": "application/json",
                    })
                    with urllib.request.urlopen(request, timeout=12) as response:
                        self.assertEqual(response.read(), payload)
                finally:
                    post("preview_stop")
                with self.assertRaises(urllib.error.HTTPError) as stopped:
                    urllib.request.urlopen(result["url"], timeout=5)
                self.assertEqual(stopped.exception.code, 403)

    def test_roving_accepts_live_metadata(self):
        receiver = os.environ["OFFICE_ROVING_HOST"]
        bridge = Bridge(os.environ["OFFICE_ROVING_ENDPOINT"], receiver)
        url = bridge.url()
        self.assertRegex(url, r"/office/(?!TEST-0000)[A-Z0-9-]+/$")
        path = urllib.parse.urlsplit(url).path
        with urllib.request.urlopen(f"http://{receiver}:8080{path}", timeout=5) as response:
            self.assertEqual(response.status, 200)
        with urllib.request.urlopen(f"http://{receiver}:8080{path}api", timeout=5) as response:
            self.assertIn("codex-cli", json.load(response)["scenes"][0]["sources"])
        task = {"agent": "alex", "project_id": 1}
        session = uuid.uuid4().hex
        self.assertTrue(bridge.emit(task, session, "session.start", {
            "source": "startup", "redaction": "metadata", "capabilities": ["session.start", "session.end"],
        }))
        self.assertTrue(bridge.emit(task, session, "session.end", {"reason": "exit"}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
