from dataclasses import asdict

from cg_common.quota import citizen_quota
from cg_common.web import InternalOnly
from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from cg_sandboxes.common import QUOTA_KEYS, now_colombo, quota_policy
from cg_sandboxes.db import Session
from cg_sandboxes.models import QuotaSetting, Run, Slot
from cg_sandboxes.seed import reset_and_seed

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[InternalOnly])


class QuotaIn(BaseModel):
    railways_ratio: float = Field(default=0.3, ge=0, le=1)
    wildlife_ratio: float = Field(ge=0, le=1)
    release_hours: int = Field(ge=0, le=720)


@router.post("/reset")
async def reset(session: Session) -> dict[str, str]:
    await reset_and_seed(session)
    return {"status": "seeded"}


@router.get("/quota")
async def read_quota(session: Session) -> dict[str, float]:
    return asdict(await quota_policy(session))


@router.put("/quota")
async def apply_quota(body: QuotaIn, session: Session) -> dict[str, float]:
    values = body.model_dump()
    for key, field in QUOTA_KEYS.items():
        row = await session.get(QuotaSetting, key)
        if row is None:
            session.add(QuotaSetting(key=key, value=values[field]))
        else:
            row.value = values[field]
    today = now_colombo().date()
    for run in await session.scalars(select(Run).where(Run.date >= today)):
        run.citizen_quota = citizen_quota(run.capacity, body.railways_ratio)
    for slot in await session.scalars(select(Slot).where(Slot.date >= today)):
        slot.citizen_quota = citizen_quota(slot.capacity, body.wildlife_ratio)
    await session.commit()
    return asdict(await quota_policy(session))
