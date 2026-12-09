from datetime import date

from fastapi import APIRouter, Query

from cg_sandboxes.db import Session
from cg_sandboxes.schemas.wildlife import (
    AffectedPermits,
    BlockOut,
    BlockStatusIn,
    GroupDecisionIn,
    GroupRequestIn,
    GroupRequestOut,
    ParkOut,
    PermitDetailOut,
    PermitIn,
    PermitListItem,
    PermitOut,
    PermitRescheduleIn,
    RefundDecisionIn,
    RefundIn,
    RefundOut,
    SlotOut,
)
from cg_sandboxes.services.wildlife import (
    cancel_permit_by_no,
    create_refund_record,
    decide_group_request_action,
    decide_refund_record,
    get_affected_permits,
    get_group_request,
    get_park_status,
    get_permit_detail,
    get_refund_record,
    issue_and_commit_permit,
    list_parks_summary,
    list_permits,
    list_refund_records,
    list_slots,
    reschedule_permit_slot,
    submit_group_request,
    update_block_status,
)

router = APIRouter(prefix="/wildlife", tags=["wildlife"])


@router.get("/parks", response_model=list[ParkOut])
async def list_parks(session: Session) -> list[ParkOut]:
    return await list_parks_summary(session)


@router.get("/parks/{park}/status", response_model=list[BlockOut])
async def park_status(park: str, session: Session, date: date | None = None) -> list[BlockOut]:
    return await get_park_status(session, park, date)


@router.post("/blocks/{block_id}/status", response_model=BlockOut)
async def set_block_status(block_id: str, body: BlockStatusIn, session: Session) -> BlockOut:
    return await update_block_status(session, block_id, body)


@router.get("/slots", response_model=list[SlotOut])
async def search_slots(
    session: Session, park: str = "yala", date: date | None = None, block: str | None = None
) -> list[SlotOut]:
    return await list_slots(session, park=park, day=date, block=block)


@router.get("/permits", response_model=list[PermitListItem])
async def read_permits(
    session: Session,
    status: str | None = None,
    limit: int = Query(default=100, ge=1, le=1000),
) -> list[PermitListItem]:
    return await list_permits(session, status=status, limit=limit)


@router.post("/permits", response_model=PermitOut, status_code=201)
async def create_permit(body: PermitIn, session: Session) -> PermitOut:
    return await issue_and_commit_permit(session, body)


@router.get("/permits/affected", response_model=AffectedPermits)
async def affected_permits(
    session: Session, block: str, date_from: date, date_to: date
) -> AffectedPermits:
    return await get_affected_permits(session, block, date_from, date_to)


@router.get("/permits/{permit_no}", response_model=PermitDetailOut)
async def read_permit(permit_no: str, session: Session) -> PermitDetailOut:
    return await get_permit_detail(session, permit_no)


@router.post("/permits/{permit_no}/reschedule", response_model=PermitDetailOut)
async def reschedule_permit(
    permit_no: str, body: PermitRescheduleIn, session: Session
) -> PermitDetailOut:
    return await reschedule_permit_slot(session, permit_no, body)


@router.delete("/permits/{permit_no}", response_model=PermitOut)
async def cancel_permit(permit_no: str, session: Session) -> PermitOut:
    return await cancel_permit_by_no(session, permit_no)


@router.post("/group-requests", response_model=GroupRequestOut, status_code=201)
async def create_group_request(body: GroupRequestIn, session: Session) -> GroupRequestOut:
    return await submit_group_request(session, body)


@router.get("/group-requests/{request_id}", response_model=GroupRequestOut)
async def read_group_request(request_id: str, session: Session) -> GroupRequestOut:
    return await get_group_request(session, request_id)


@router.patch("/group-requests/{request_id}", response_model=GroupRequestOut)
async def decide_group_request(
    request_id: str, body: GroupDecisionIn, session: Session
) -> GroupRequestOut:
    return await decide_group_request_action(session, request_id, body)


@router.get("/refunds", response_model=list[RefundOut])
async def list_refunds(session: Session, status: str | None = None) -> list[RefundOut]:
    return await list_refund_records(session, status=status)


@router.get("/refunds/{refund_id}", response_model=RefundOut)
async def get_refund(refund_id: str, session: Session) -> RefundOut:
    return await get_refund_record(session, refund_id)


@router.post("/refunds", response_model=RefundOut, status_code=201)
async def create_refund(body: RefundIn, session: Session) -> RefundOut:
    return await create_refund_record(session, body)


@router.patch("/refunds/{refund_id}", response_model=RefundOut)
async def decide_refund(refund_id: str, body: RefundDecisionIn, session: Session) -> RefundOut:
    return await decide_refund_record(session, refund_id, body)
