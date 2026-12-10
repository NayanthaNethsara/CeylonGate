import asyncio
import logging
from collections import deque
from datetime import datetime
from typing import Any

from cg_hotel import fleet, gateway_client, planner

logger = logging.getLogger(__name__)

RETRY_SECONDS = 5
RECENT_EVENTS = 50


class WatchState:
    def __init__(self) -> None:
        self.connected = False
        self.last_event_id: str | None = None
        self.recent: deque[dict[str, Any]] = deque(maxlen=RECENT_EVENTS)


state = WatchState()


def _mark_connected() -> None:
    state.connected = True


def remember(event_id: str | None, event: dict[str, Any], updated: list[str]) -> None:
    """Keep government changes for the live feed; Cinnamon's own metering events are skipped."""
    if str(event.get("type", "")).startswith("meter."):
        return
    data = event.get("data") or {}
    state.recent.appendleft(
        {
            "id": event_id,
            "received_at": datetime.now().isoformat(timespec="seconds"),
            "type": str(event.get("type", "unknown")),
            "service": data.get("service"),
            "action": data.get("action"),
            "target": None if data.get("target") is None else str(data.get("target")),
            "reason": data.get("reason"),
            "rides_updated": updated,
        }
    )


async def watch_government_events() -> None:
    """Follow the gateway's partner event stream and re-plan rides on every state change."""
    while True:
        try:
            async for event_id, event in gateway_client.stream_events(
                state.last_event_id, on_open=_mark_connected
            ):
                state.connected = True
                state.last_event_id = event_id or state.last_event_id
                updated = await fleet.apply_event(event)
                remember(event_id, event, updated)
                if updated:
                    planner.note_ride_changes(updated, "CeylonGate live update")
                    logger.info("re-planned %s after %s", ", ".join(updated), event.get("type"))
        except asyncio.CancelledError:
            raise
        except Exception as error:
            logger.warning("government event stream dropped: %s", error)
        state.connected = False
        await asyncio.sleep(RETRY_SECONDS)
