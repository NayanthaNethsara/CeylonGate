from cg_common.web import InternalOnly
from fastapi import APIRouter

from cg_sandboxes.db import Session
from cg_sandboxes.seed import reset_and_seed

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[InternalOnly])


@router.post("/reset")
async def reset(session: Session) -> dict[str, str]:
    await reset_and_seed(session)
    return {"status": "seeded"}
