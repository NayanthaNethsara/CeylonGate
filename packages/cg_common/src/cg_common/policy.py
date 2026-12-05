"""Versioned policy snapshots the portal pushes to the services that enforce policy.

The portal is the only writer. Every push carries the policy version and the approved change that
produced it. An enforcer applies a newer snapshot, ignores the one it already holds and refuses an
older one, so a stale or replayed push can never roll policy back.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field

from cg_common.errors import CGError

SNAPSHOT_KEY = "_snapshot"
"""Reserved key under which each enforcer stores the version it last applied."""


class PolicySnapshot(BaseModel):
    version: int = Field(ge=0)
    change_id: str | None = None
    values: dict[str, Any]


def compare(incoming: int, applied: int) -> Literal["newer", "same"]:
    """Whether to apply a snapshot. Raises CONFLICT for one older than what is applied."""
    if incoming < applied:
        raise CGError(
            "CONFLICT", f"Policy version {incoming} is older than the applied version {applied}"
        )
    return "newer" if incoming > applied else "same"
