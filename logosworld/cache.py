"""Tiny SQLite cache: JSON values with expiry + raw file bytes.

Tables:
  kv(key TEXT PK, value TEXT, expires_at REAL)
  files(key TEXT PK, content BLOB, content_type TEXT, expires_at REAL)

Thread safety: FastAPI runs sync endpoints in a thread pool and several
of them read-modify-write the same keys (the brand index, the id map).
One sqlite3 connection is NOT safe to share across threads without a
lock — concurrent access corrupts reads/writes (InterfaceError,
"cannot start a transaction within a transaction", lost updates that
can shrink the index to a handful of rows). Every method here takes
the same RLock, and read-modify-write goes through update_json() so
the read and the write are atomic.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

DAY = 86400


class Cache:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(str(self.path), check_same_thread=False)
        with self._lock:
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS kv"
                "(key TEXT PRIMARY KEY, value TEXT, expires_at REAL)")
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS files"
                "(key TEXT PRIMARY KEY, content BLOB, content_type TEXT,"
                " expires_at REAL)")
            self._db.commit()

    def get(self, key: str):
        with self._lock:
            row = self._db.execute(
                "SELECT value, expires_at FROM kv WHERE key=?", (key,)).fetchone()
            if not row or row[1] < time.time():
                return None
            return json.loads(row[0])

    def set(self, key: str, value, ttl: int | None) -> None:
        # ttl=None means permanent (admin hash/secret/lists must not
        # silently expire and revert to env/default state).
        expires = time.time() + ttl if ttl is not None else float("inf")
        with self._lock:
            self._db.execute(
                "INSERT OR REPLACE INTO kv VALUES (?,?,?)",
                (key, json.dumps(value), expires))
            self._db.commit()

    def update_json(self, key: str, default, fn, ttl: int):
        """Atomically read a JSON value, apply fn to it, write it back.

        fn receives the current value (or a copy of default) and returns
        the new value to store. The whole read-modify-write holds the
        cache lock, so concurrent index/id-map updates cannot lose each
        other's entries."""
        with self._lock:
            current = self.get(key)
            if current is None:
                current = json.loads(json.dumps(default))
            new = fn(current)
            expires = time.time() + ttl if ttl is not None else float("inf")
            self._db.execute(
                "INSERT OR REPLACE INTO kv VALUES (?,?,?)",
                (key, json.dumps(new), expires))
            self._db.commit()
            return new

    def get_file(self, key: str):
        with self._lock:
            row = self._db.execute(
                "SELECT content, content_type, expires_at FROM files WHERE key=?",
                (key,)).fetchone()
            if not row or row[2] < time.time():
                return None
            return row[0], row[1]

    def set_file(self, key: str, content: bytes, content_type: str, ttl: int) -> None:
        with self._lock:
            self._db.execute(
                "INSERT OR REPLACE INTO files VALUES (?,?,?,?)",
                (key, content, content_type, time.time() + ttl))
            self._db.commit()

    def counts(self) -> dict:
        with self._lock:
            now = time.time()
            brands = self._db.execute(
                "SELECT COUNT(*) FROM kv WHERE key LIKE 'brand:%' AND expires_at>?",
                (now,)).fetchone()[0]
            files = self._db.execute(
                "SELECT COUNT(*) FROM files WHERE expires_at>?", (now,)).fetchone()[0]
            return {"brands": brands, "files": files}

    def delete(self, key: str) -> None:
        with self._lock:
            self._db.execute("DELETE FROM kv WHERE key=?", (key,))
            self._db.commit()

    def file_stats(self) -> dict:
        with self._lock:
            now = time.time()
            count, total = self._db.execute(
                "SELECT COUNT(*), COALESCE(SUM(LENGTH(content)), 0) FROM files"
                " WHERE expires_at>?", (now,)).fetchone()
            return {"count": count, "bytes": total}

    def delete_prefix(self, prefix: str) -> int:
        """Delete kv entries (and file entries for the 'file:' prefix)."""
        with self._lock:
            cur = self._db.execute(
                "DELETE FROM kv WHERE key LIKE ?", (prefix + "%",))
            n = cur.rowcount
            if prefix.startswith("file:"):
                cur = self._db.execute(
                    "DELETE FROM files WHERE key LIKE ?", (prefix + "%",))
                n += cur.rowcount
            self._db.commit()
            return n

    def close(self) -> None:
        with self._lock:
            self._db.close()
