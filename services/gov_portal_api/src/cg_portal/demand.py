import logging
from datetime import date, timedelta
from pathlib import Path

from cg_common.events import publish_event
from cg_common.ids import new_id
from cg_common.quota import split_added_capacity
from cg_common.structured import generate_structured
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.clients import gateway
from cg_portal.models import PolicyValue, Suggestion

logger = logging.getLogger(__name__)
PROMPT = (Path(__file__).parent / "prompts" / "capacity.md").read_text()
LOAD_THRESHOLD = 0.85
CARRIAGE_SEATS = 60
DEPOT_SPARE_CARRIAGES = 2
HORIZON_DAYS = 14


class SuggestionText(BaseModel):
    text: str


async def spare_carriages(session: AsyncSession) -> int:
    used = await session.scalar(
        select(func.count()).select_from(Suggestion).where(Suggestion.status == "approved")
    )
    return max(0, DEPOT_SPARE_CARRIAGES - (used or 0))


async def _ratio(session: AsyncSession) -> float:
    row = await session.get(PolicyValue, "citizen_quota.railways")
    return float(row.value["v"]) if row else 0.3


async def scan(session: AsyncSession, today: date | None = None) -> list[str]:
    start = today or date.today()
    if await spare_carriages(session) == 0:
        return []
    created: list[str] = []
    reserved, open_seats = split_added_capacity(CARRIAGE_SEATS, await _ratio(session))
    for offset in range(HORIZON_DAYS):
        day = start + timedelta(days=offset)
        runs = await gateway("GET", "/internal/railways/runs", params={"date": day.isoformat()})
        for run in runs:
            if run["load_factor"] < LOAD_THRESHOLD:
                continue
            existing = await session.scalar(
                select(Suggestion).where(Suggestion.target == run["run_id"])
            )
            if existing is not None:
                continue
            evidence = {
                "run_id": run["run_id"],
                "train": f"{run['train_no']} {run['name']}",
                "date": run["date"],
                "depart_time": run["depart_time"],
                "class": run["travel_class"],
                "load_factor": run["load_factor"],
                "capacity": run["capacity"],
                "citizen_seats_free": run["available_citizen"] - run["available_partner"],
                "carriage_seats": CARRIAGE_SEATS,
                "seats_for_citizens": reserved,
                "seats_for_partners": open_seats,
            }
            explained = await generate_structured("OFFICER", PROMPT, str(evidence), SuggestionText)
            text = (
                explained.text
                if explained
                else (
                    f"The {run['depart_time'][:5]} on {run['date']} is "
                    f"{int(run['load_factor'] * 100)}% full in {run['travel_class']} class. "
                    f"One spare carriage adds {CARRIAGE_SEATS} seats: {reserved} kept for citizens "
                    f"and {open_seats} open to partners."
                )
            )
            suggestion = Suggestion(
                id=new_id("sug"),
                type="add_carriage",
                target=run["run_id"],
                evidence=evidence,
                ai_text=text,
            )
            session.add(suggestion)
            await session.commit()
            created.append(suggestion.id)
            await publish_event(
                "suggestion.created", {"suggestion_id": suggestion.id, "run_id": run["run_id"]}
            )
    return created
