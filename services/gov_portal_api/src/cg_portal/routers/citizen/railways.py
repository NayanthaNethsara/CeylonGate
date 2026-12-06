from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from cg_portal.access import CurrentCitizen
from cg_portal.routers.citizen.common import build_citizen_travellers, call_citizen_tool

router = APIRouter()


@router.get("/trains/search")
async def search_trains(
    nic: CurrentCitizen,
    origin: str | None = None,
    destination: str | None = None,
    day: Annotated[date | None, Query(alias="date")] = None,
    pax: Annotated[int, Query(ge=1, le=6)] = 1,
    travel_class: Annotated[
        Literal["first", "second", "observation"] | None, Query(alias="class")
    ] = None,
) -> list[dict[str, Any]]:
    args: dict[str, Any] = {"pax": pax}
    if origin and origin.strip():
        args["origin"] = origin.strip()
    if destination and destination.strip():
        args["destination"] = destination.strip()
    if day is not None:
        args["date"] = day.isoformat()
    if travel_class is not None:
        args["class"] = travel_class
    result = await call_citizen_tool(nic, "railways.search_trains", args)
    return list(result.get("runs", [])) if isinstance(result, dict) else []


@router.get("/trains/{train_no}")
async def train_schedule(train_no: str, nic: CurrentCitizen) -> dict[str, Any]:
    return await call_citizen_tool(
        nic, "railways.get_train_schedule", {"train_no": train_no.strip()}
    )


class TrainBookIn(BaseModel):
    run_id: str = Field(min_length=1, max_length=80)
    people: int = Field(default=1, ge=1, le=6)
    companion_nics: list[str] = Field(default_factory=list)


@router.post("/trains/book")
async def book_train_seats(body: TrainBookIn, nic: CurrentCitizen) -> dict[str, Any]:
    travellers = build_citizen_travellers(nic, body.people, body.companion_nics)
    return await call_citizen_tool(
        nic,
        "railways.book_seats",
        {"run_id": body.run_id.strip(), "travellers": travellers},
    )
