from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from gov_mcp_gateway.db import get_db_session
from gov_mcp_gateway.repositories import list_park_blocks, search_train_schedules

router = APIRouter(prefix="/api", tags=["public-data"])


@router.get("/parks/yala")
async def read_yala_parks(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[dict[str, Any]]:
    blocks = await list_park_blocks(session)
    return [
        {
            "park_name": block.park_name,
            "block_code": block.block_code,
            "status": block.status,
            "reason": block.reason,
            "reopens_at": block.reopens_at,
            "updated_by": block.updated_by,
            "updated_at": block.updated_at.isoformat(),
        }
        for block in blocks
    ]


@router.get("/trains")
async def read_train_schedules(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[dict[str, Any]]:
    schedules = await search_train_schedules(session)
    return [
        {
            "train_code": item.train_code,
            "train_name": item.train_name,
            "origin": item.origin,
            "destination": item.destination,
            "departure_time": item.departure_time,
            "arrival_time": item.arrival_time,
            "available_seats": item.available_seats,
            "fare_lkr": item.fare_lkr,
        }
        for item in schedules
    ]
