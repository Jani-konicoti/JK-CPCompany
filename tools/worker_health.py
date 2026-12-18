"""Verify that the scheduler holds the exclusive lock for its mode."""
import fcntl
import os
from pathlib import Path

path = Path(os.environ["OFFICE_DATA_ROOT"]) / os.environ["OFFICE_MODE"] / "worker.lock"
try:
    with path.open() as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    raise SystemExit(0)
except FileNotFoundError:
    pass
raise SystemExit(1)
