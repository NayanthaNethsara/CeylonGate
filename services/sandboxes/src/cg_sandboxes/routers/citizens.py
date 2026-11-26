from cg_common.errors import CGError
from cg_common.web import InternalOnly
from fastapi import APIRouter
from pydantic import BaseModel

from cg_sandboxes.db import Session
from cg_sandboxes.models import Citizen

router = APIRouter(prefix="/citizens", tags=["citizens"], dependencies=[InternalOnly])


class CitizenOut(BaseModel):
    nic_no: str
    name: str
    phone: str
    preferred_language: str


@router.get("/{nic_no}", response_model=CitizenOut)
async def read_citizen(nic_no: str, session: Session) -> CitizenOut:
    citizen = await session.get(Citizen, nic_no.upper())
    if citizen is None:
        raise CGError("NOT_FOUND", "No citizen record for this NIC")
    return CitizenOut.model_validate(citizen, from_attributes=True)
