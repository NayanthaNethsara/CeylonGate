import hashlib
import json
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel

GENESIS_HASH = "0" * 64

CHAINED_FIELDS = (
    "seq",
    "id",
    "ts",
    "actor_type",
    "actor_id",
    "on_behalf_of",
    "action",
    "resource",
    "outcome",
    "details",
    "trace_id",
)


def _normalise(value: Any) -> Any:
    if isinstance(value, datetime):
        aware = value if value.tzinfo else value.replace(tzinfo=UTC)
        return aware.astimezone(UTC).isoformat()
    return value


def canonical_json(entry: dict[str, Any]) -> str:
    material = {field: _normalise(entry.get(field)) for field in CHAINED_FIELDS}
    return json.dumps(material, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def row_hash(prev_hash: str, entry: dict[str, Any]) -> str:
    return hashlib.sha256((prev_hash + canonical_json(entry)).encode()).hexdigest()


class ChainReport(BaseModel):
    ok: bool
    entries: int
    last_hash: str
    first_broken_seq: int | None = None


def verify_chain(rows: Iterable[dict[str, Any]]) -> ChainReport:
    previous = GENESIS_HASH
    count = 0
    for row in rows:
        count += 1
        expected = row_hash(previous, row)
        if row.get("prev_hash") != previous or row.get("row_hash") != expected:
            return ChainReport(
                ok=False, entries=count, last_hash=previous, first_broken_seq=row.get("seq")
            )
        previous = expected
    return ChainReport(ok=True, entries=count, last_hash=previous)
