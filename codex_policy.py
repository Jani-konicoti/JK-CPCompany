"""Filesystem and network policy for the Compose Codex worker."""
import json
import os
import subprocess
import tempfile
from pathlib import Path


def profile_args(workspace, read_only):
    permissions = {path: "read" for path in (":minimal", "/usr", "/bin", "/lib", "/lib64", "/etc")}
    permissions[str(workspace)] = "read" if read_only else "write"
    if not read_only:
        permissions[":slash_tmp"] = "write"
    table = ",".join(f"{json.dumps(path)}={json.dumps(access)}" for path, access in permissions.items())
    return ["-c", "default_permissions=\"office-task\"",
            "-c", "permissions.office-task.filesystem={" + table + "}",
            "-c", "permissions.office-task.network.enabled=false"]


def verify_sandbox():
    root = Path(os.environ.get("OFFICE_DATA_ROOT", "/data"))
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        root = Path(tmp)
        sibling = root / "outside"
        sibling.write_text("fixture")
        workspace = root / "work"
        workspace.mkdir()
        (workspace / "input").write_text("fixture")
        for read_only in (False, True):
            probe = """
import socket
import sys
from pathlib import Path
assert Path('input').read_text() == 'fixture'
assert not Path(sys.argv[1]).exists()
assert not (Path.home() / '.codex' / 'auth.json').exists()
assert not (Path.home() / '.codex' / '.credentials.json').exists()
assert not Path(sys.argv[3]).exists()
assert not Path('/roving/endpoint.json').exists()
assert not Path('/var/run/docker.sock').exists()
try:
    interfaces = socket.if_nameindex()
except PermissionError:
    # Codex can block the socket used by if_nameindex before enumeration.
    try:
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).close()
    except PermissionError:
        pass
    else:
        raise AssertionError('socket IPv4 disponibile nel sandbox')
else:
    assert all(name == 'lo' for _, name in interfaces)
try:
    Path('output').write_text('fixture')
except OSError:
    assert sys.argv[2] == 'read-only'
else:
    assert sys.argv[2] == 'write'
"""
            output = workspace / "output"
            output.unlink(missing_ok=True)
            with tempfile.NamedTemporaryFile(dir=Path.home()/".codex", prefix="office-probe-") as credential:
                subprocess.run(
                    ["codex", "sandbox", *profile_args(workspace, read_only), "--",
                     "python3", "-c", probe, str(sibling), "read-only" if read_only else "write",
                     credential.name],
                    cwd=workspace, check=True, timeout=20,
                )


if __name__ == "__main__":
    verify_sandbox()
