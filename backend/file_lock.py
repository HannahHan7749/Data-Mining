"""Standard-library file locking for Windows and macOS/Linux."""
import os
import threading
from contextlib import contextmanager

if os.name == "nt":
    import msvcrt
else:
    import fcntl

_write_lock = threading.Lock()


@contextmanager
def exclusive_lock(path):
    # Also serialize threads within the local HTTP server.
    with _write_lock, path.open("a+b") as lock:
        if os.name == "nt":
            # Windows locks a byte range; keep a persistent byte in the file.
            if os.fstat(lock.fileno()).st_size == 0:
                lock.write(b"\0")
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock, fcntl.LOCK_UN)
