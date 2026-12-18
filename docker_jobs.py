"""Client for the private Docker job runner. No Docker access is needed here."""
import base64
import http.client
import json
import os
import socket
import tarfile
import tempfile
import uuid


class Connection(http.client.HTTPConnection):
    def __init__(self, timeout):
        super().__init__("localhost", timeout=timeout)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(self.timeout)
        self.sock.connect(os.environ["OFFICE_JOB_SOCKET"])


def call(action, *, timeout=10, source=None, **fields):
    conn = Connection(timeout)
    try:
        with tempfile.TemporaryFile() as body:
            metadata = json.dumps(fields).encode()
            body.write(metadata)
            if source is not None:
                with tarfile.open(fileobj=body, mode="w|") as archive:
                    archive.add(source, arcname=".")
            size = body.tell()
            body.seek(0)
            conn.request("POST", "/" + action, body, {
                "Content-Length": str(size),
                "X-Job-Size": str(len(metadata)),
            })
            response = conn.getresponse()
            result = json.load(response)
            if response.status != 200:
                raise RuntimeError(result["error"])
            return result
    finally:
        conn.close()


def ping():
    return call("health", timeout=3)


def verify(source, image, argv, timeout):
    return call("check", timeout=timeout + 90, source=source,
                name="ai-office-check-" + uuid.uuid4().hex, image=image, argv=argv,
                duration=timeout)


class PreviewBackend:
    def start(self, image, argv, name, source):
        call("start", timeout=90, source=source, name=name, image=image, argv=argv)

    def stop(self, name):
        call("stop", timeout=30, name=name)

    def request(self, name, port, method, path, ctype, body):
        response = call("request", timeout=15, name=name, port=port, method=method,
                        path=path, ctype=ctype, body=base64.b64encode(body).decode())
        return response["status"], response["type"], base64.b64decode(response["body"], validate=True)
