import logging
from datetime import date, timedelta
from pathlib import Path

from cg_common.events import publish_event
from cg_common.ids import new_id
from cg_common.quota import split_added_capacity
from cg_common.structured import generate_structured
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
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


def _today() -> date:
    return date.today()


async def _explain(evidence: dict[str, object]) -> str:
    """The AI explanation for the supervisor, or "" when the model is unavailable."""
    explained = await generate_structured("OFFICER", PROMPT, str(evidence), SuggestionText)
    return explained.text if explained else ""


async def fill_missing_explanations(session: AsyncSession) -> list[str]:
    """Explain open suggestions that were created while the model was down."""
    missing = await session.scalars(
        select(Suggestion).where(Suggestion.status == "open", Suggestion.ai_text == "")
    )
    filled = []
    for suggestion in missing:
        text = await _explain(suggestion.evidence)
        if not text:
            break
        suggestion.ai_text = text
        filled.append(suggestion.id)
    await session.commit()
    return filled


async def scan(session: AsyncSession, today: date | None = None) -> list[str]:
    """Suggest a carriage for each busy run. The load figures decide; the model only explains,
    so a suggestion is made without an explanation when the model is down."""
    start = today or _today()
    await fill_missing_explanations(session)
    if await spare_carriages(session) == 0:
        return []
    created: list[str] = []
    reserved, open_seats = split_added_capacity(CARRIAGE_SEATS, await _ratio(session))
    end = start + timedelta(days=HORIZON_DAYS - 1)
    runs = await gateway(
        "GET",
        "/internal/railways/runs",
        params={"date_from": start.isoformat(), "date_to": end.isoformat()},
    )
    for run in runs:
        if run.get("status") == "cancelled" or run["load_factor"] < LOAD_THRESHOLD:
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
        # Another scan (the background job, a manual scan or another replica) may have added
        # this run meanwhile; the unique target makes the second insert a no-op.
        suggestion_id = await session.scalar(
            insert(Suggestion)
            .values(
                id=new_id("sug"),
                type="add_carriage",
                target=run["run_id"],
                evidence=evidence,
                ai_text=await _explain(evidence),
            )
            .on_conflict_do_nothing(index_elements=[Suggestion.target])
            .returning(Suggestion.id)
        )
        await session.commit()
        if suggestion_id is None:
            continue
        created.append(suggestion_id)
        await publish_event(
            "suggestion.created", {"suggestion_id": suggestion_id, "run_id": run["run_id"]}
        )
    return created
