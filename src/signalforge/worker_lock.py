"""Single-instance lock for the scheduler worker.

Two workers against one SQLite file would double-run every job and fight for
the write lock. ``acquire_worker_lock`` takes an exclusive, non-blocking
lock on ``<data_dir>/worker.lock`` for the life of the process; a second
worker fails fast with the holder's pid. The lock is released by the OS when
the process exits, however it exits.
"""

from __future__ import annotations

import errno
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import IO

from signalforge.config.paths import data_dir

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

LOCK_FILENAME = "worker.lock"
_LOCK_OFFSET = 4096  # Beyond the PID record, which contenders need to read.


class WorkerAlreadyRunning(RuntimeError):
    pass


def _acquire(handle: IO[str]) -> None:
    if sys.platform == "win32":
        handle.seek(_LOCK_OFFSET)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            if exc.errno != errno.EACCES:
                raise
            raise BlockingIOError(errno.EAGAIN, "Worker lock is held") from exc
    else:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _release(handle: IO[str]) -> None:
    if sys.platform == "win32":
        handle.seek(_LOCK_OFFSET)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


@dataclass(slots=True)
class WorkerLock:
    path: Path
    handle: IO[str]

    def release(self) -> None:
        try:
            _release(self.handle)
        finally:
            self.handle.close()


def lock_path() -> Path:
    return data_dir() / LOCK_FILENAME


def worker_lock_holder(path: Path | None = None) -> str | None:
    """Who holds the worker lock right now, or ``None`` if nobody does.

    Read-only on purpose: unlike :func:`acquire_worker_lock` it never truncates
    the file and never writes this process's pid, so a probe cannot corrupt the
    holder record it is trying to read. Used by one-off jobs that must not
    contend with the worker for the SQLite write lock — a bulk merge holds it
    far longer than the 5 s busy timeout any worker job will wait.
    """
    p = path or lock_path()
    if not p.exists():
        return None
    try:
        handle = p.open("r+", encoding="utf-8")
    except OSError:  # pragma: no cover - unusual
        return None
    try:
        _acquire(handle)
    except BlockingIOError:
        handle.seek(0)
        return handle.read().strip() or "unknown pid"
    else:
        _release(handle)
        return None
    finally:
        handle.close()


def acquire_worker_lock(path: Path | None = None) -> WorkerLock:
    """Take the exclusive worker lock or raise ``WorkerAlreadyRunning``."""
    p = path or lock_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    handle = p.open("a+", encoding="utf-8")
    try:
        _acquire(handle)
    except BlockingIOError:
        try:
            handle.seek(0)
            holder = handle.read().strip() or "unknown pid"
        finally:
            handle.close()
        raise WorkerAlreadyRunning(
            f"another scheduler worker already holds {p} (holder: {holder})"
        ) from None
    except OSError:
        handle.close()
        raise
    try:
        handle.seek(0)
        handle.truncate()
        handle.write(f"{os.getpid()}\n")
        handle.flush()
    except OSError:
        handle.close()
        raise
    return WorkerLock(path=p, handle=handle)
