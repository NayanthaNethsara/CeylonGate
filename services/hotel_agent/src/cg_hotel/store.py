"""Durable records for the concierge: trips, fleet rides and room bookings survive a restart,
so the fleet agent can still confirm a ride planned weeks ago. One SQLite file; each record
is a JSON body keyed by kind and id. Without HOTEL_DATA_PATH it keeps nothing on disk."""

import logging
import sqlite3
import time
from pathlib import Path
from threading import Lock

from pydantic import TypeAdapter

from cg_hotel.config import get_settings

logger = logging.getLogger(__name__)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS records (
    kind TEXT NOT NULL,
    id TEXT NOT NULL,
    owner TEXT NOT NULL,
    updated REAL NOT NULL,
    body TEXT NOT NULL,
    PRIMARY KEY (kind, id)
)
"""


class Store:
    def __init__(self, path: str) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute(_SCHEMA)
        self._lock = Lock()

    def put(self, kind: str, record_id: str, owner: str, body: str) -> None:
        with self._lock:
            self._db.execute(
                "INSERT OR REPLACE INTO records (kind, id, owner, updated, body) "
                "VALUES (?, ?, ?, ?, ?)",
                (kind, record_id, owner, time.time(), body),
            )

    def delete(self, kind: str, record_id: str) -> None:
        with self._lock:
            self._db.execute("DELETE FROM records WHERE kind = ? AND id = ?", (kind, record_id))

    def load(self, kind: str, newer_than: float = 0.0) -> list[str]:
        with self._lock:
            rows = self._db.execute(
                "SELECT body FROM records WHERE kind = ? AND updated >= ? ORDER BY updated",
                (kind, newer_than),
            ).fetchall()
        return [row[0] for row in rows]

    def prune(self, kind: str, older_than: float) -> None:
        with self._lock:
            self._db.execute(
                "DELETE FROM records WHERE kind = ? AND updated < ?", (kind, older_than)
            )


_store: Store | None = None
_opened = False


def get_store() -> Store | None:
    global _store, _opened
    if not _opened:
        _opened = True
        path = get_settings().data_path
        _store = Store(path) if path else None
    return _store


def use_store(store: Store | None) -> None:
    """Point the module at another store (tests) or at none."""
    global _store, _opened
    _store, _opened = store, True


def save[T](kind: str, record_id: str, owner: str, value: T, adapter: TypeAdapter[T]) -> None:
    store = get_store()
    if store is None:
        return
    try:
        store.put(kind, record_id, owner, adapter.dump_json(value).decode())
    except Exception:
        logger.exception("could not save %s %s", kind, record_id)


def load_all[T](kind: str, adapter: TypeAdapter[T], max_age_seconds: float) -> list[T]:
    store = get_store()
    if store is None:
        return []
    cutoff = time.time() - max_age_seconds
    store.prune(kind, cutoff)
    loaded: list[T] = []
    for body in store.load(kind, cutoff):
        try:
            loaded.append(adapter.validate_json(body))
        except Exception:
            logger.warning("skipping a %s record that no longer parses", kind)
    return loaded


def forget(kind: str, record_id: str) -> None:
    store = get_store()
    if store is not None:
        store.delete(kind, record_id)
