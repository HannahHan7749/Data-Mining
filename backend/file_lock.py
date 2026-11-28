"""Standard-library file locking for Windows and macOS/Linux."""
import os
import errno
import threading
import time
from contextlib import contextmanager

if os.name == "nt":
    import msvcrt
else:
    import fcntl

_locks_guard = threading.Lock()
_path_locks = {}


@contextmanager
def exclusive_lock(path):
    # Threads sharing a file serialize; unrelated files can progress independently.
    key = os.path.normcase(str(path.resolve()))
    with _locks_guard:
        thread_lock = _path_locks.setdefault(key, threading.Lock())
    with thread_lock, path.open("a+b") as lock:
        if os.name == "nt":
            # Windows locks a byte range; keep a persistent byte in the file.
            if os.fstat(lock.fileno()).st_size == 0:
                lock.write(b"\0")
                lock.flush()
            lock.seek(0)
            # LK_LOCK gives up after about ten seconds. A model request in
            # another process can legitimately take longer; wait like flock.
            while True:
                try:
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError as exc:
                    if exc.errno not in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                        raise
                    time.sleep(.05)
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
