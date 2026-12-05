from dataclasses import asdict

from cg_common.quota import citizen_quota
from cg_common.web import InternalOnly
from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_sandboxes.common import QUOTA_KEYS, now_colombo, quota_policy
from cg_sandboxes.db import Session
from cg_sandboxes.models import QuotaSetting
from cg_sandboxes.repositories import QuotaRepository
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
    repo = QuotaRepository(session)
    values = body.model_dump()
    for key, field in QUOTA_KEYS.items():
        row = await repo.get_setting(key)
        if row is None:
            repo.add_setting(QuotaSetting(key=key, value=values[field]))
        else:
            row.value = values[field]
    today = now_colombo().date()
    for run in await repo.list_runs_from(today):
        run.citizen_quota = citizen_quota(run.capacity, body.railways_ratio)
    for slot in await repo.list_slots_from(today):
        slot.citizen_quota = citizen_quota(slot.capacity, body.wildlife_ratio)
    await repo.commit()
    return asdict(await quota_policy(session))
