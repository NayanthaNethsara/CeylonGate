from datetime import date, time
from typing import Literal

from cg_common.errors import CGError
from cg_common.quota import Allocation
from cg_common.web import InternalOnly
from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from cg_sandboxes.common import (
    Channel,
    available,
    departure_at,
    ensure_capacity,
    now_colombo,
    quota_policy,
    reference,
)
from cg_sandboxes.db import Session
from cg_sandboxes.models import Block, GroupRequest, Park, Permit, Refund, Slot

router = APIRouter(prefix="/wildlife", tags=["wildlife"], dependencies=[InternalOnly])

SESSION_START = {"morning": time(6, 0), "afternoon": time(14, 30)}


class BlockOut(BaseModel):
    block_id: str
    park_id: str
    name: str
    status: Literal["open", "closed"]
    closed_from: date | None
    closed_to: date | None
    reason: str | None


class BlockStatusIn(BaseModel):
    status: Literal["open", "closed"]
    closed_from: date | None = None
    closed_to: date | None = None
    reason: str | None = None


class SlotOut(BaseModel):
    slot_id: str
    block_id: str
    block_name: str
    block_status: Literal["open", "closed"]
    date: date
    session: str
    capacity: int
    citizen_quota: int
    booked_partner: int
    booked_citizen: int
    available_partner: int
    available_citizen: int


class PermitIn(BaseModel):
    slot_id: str
    pax: int = Field(gt=0, le=6)
    travellers: list[str] = Field(min_length=1, max_length=6)
    channel: Channel


class ParkOut(BaseModel):
    park_id: str
    name: str
    district: str
    entry_fee_citizen_lkr: int
    entry_fee_foreign_lkr: int
    jeep_fee_lkr: int
    highlights: list[str]
    blocks_open: int
    blocks_total: int


class PermitOut(BaseModel):
    permit_no: str
    slot_id: str
    pax: int
    fee_lkr: int
    channel: str
    status: str


class PermitDetailOut(BaseModel):
    permit_no: str
    slot_id: str
    park_id: str
    park_name: str
    block_id: str
    block_name: str
    block_status: str
    date: date
    session: str
    pax: int
    fee_lkr: int
    rescheduled_from: str | None
    channel: str
    status: str


class PermitRescheduleIn(BaseModel):
    new_slot_id: str


class AffectedPermits(BaseModel):
    total: int
    partner: int
    citizen: int
    permit_nos: list[str]


class GroupRequestIn(BaseModel):
    block_id: str
    date: date
    jeeps: int = Field(gt=0, le=40)
    start_time: time


class GroupDecisionIn(BaseModel):
    status: Literal["approved", "counter_offered", "accepted", "rejected"]
    decided_start_time: time | None = None


class GroupRequestOut(BaseModel):
    request_id: str
    block_id: str
    date: date
    jeeps: int
    start_time: time
    status: str
    decided_start_time: time | None
    permit_nos: list[str]


class RefundIn(BaseModel):
    permit_no: str
    reason: str


class RefundDecisionIn(BaseModel):
    status: Literal["approved", "rejected"]
    approved_by: str


class RefundOut(BaseModel):
    refund_id: str
    permit_no: str
    reason: str
    status: str
    approved_by: str | None


def status_on(block: Block, day: date) -> Literal["open", "closed"]:
    if block.status != "closed":
        return "open"
    starts_ok = block.closed_from is None or block.closed_from <= day
    ends_ok = block.closed_to is None or day <= block.closed_to
    return "closed" if starts_ok and ends_ok else "open"


def _block_out(block: Block, day: date) -> BlockOut:
    return BlockOut(
        block_id=block.block_id,
        park_id=block.park_id,
        name=block.name,
        status=status_on(block, day),
        closed_from=block.closed_from,
        closed_to=block.closed_to,
        reason=block.reason,
    )


def _allocation(slot: Slot) -> Allocation:
    return Allocation(slot.capacity, slot.citizen_quota, slot.booked_partner, slot.booked_citizen)


def _slot_out(slot: Slot, block: Block, release_hours: int) -> SlotOut:
    departure = departure_at(slot.date, SESSION_START[slot.session])
    allocation = _allocation(slot)
    return SlotOut(
        slot_id=slot.slot_id,
        block_id=block.block_id,
        block_name=block.name,
        block_status=status_on(block, slot.date),
        date=slot.date,
        session=slot.session,
        capacity=slot.capacity,
        citizen_quota=slot.citizen_quota,
        booked_partner=slot.booked_partner,
        booked_citizen=slot.booked_citizen,
        available_partner=available(allocation, "partner", departure, release_hours),
        available_citizen=available(allocation, "citizen", departure, release_hours),
    )


def _group_out(request: GroupRequest) -> GroupRequestOut:
    return GroupRequestOut.model_validate(request, from_attributes=True)


async def _block(session: Session, block_id: str) -> Block:
    block = await session.get(Block, block_id)
    if block is None:
        raise CGError("NOT_FOUND", f"Block {block_id} not found")
    return block


async def _issue_permit(session: Session, body: PermitIn) -> Permit:
    slot = await session.scalar(select(Slot).where(Slot.slot_id == body.slot_id).with_for_update())
    if slot is None:
        raise CGError("NOT_FOUND", f"Slot {body.slot_id} not found")
    block = await _block(session, slot.block_id)
    if status_on(block, slot.date) == "closed":
        raise CGError("BLOCK_CLOSED", f"{block.name} is closed on {slot.date.isoformat()}")
    ensure_capacity(
        _allocation(slot),
        body.channel,
        departure_at(slot.date, SESSION_START[slot.session]),
        1,
        (await quota_policy(session)).release_hours,
    )
    if body.channel == "partner":
        slot.booked_partner += 1
    else:
        slot.booked_citizen += 1
    park = await session.get(Park, block.park_id)
    if park is not None:
        ticket_fee = (
            park.entry_fee_citizen_lkr if body.channel == "citizen" else park.entry_fee_foreign_lkr
        )
        fee_lkr = park.jeep_fee_lkr + body.pax * ticket_fee
    else:
        fee_lkr = 0
    number = block.name.split()[-1]
    permit = Permit(
        permit_no=reference(f"YL-B{number}"),
        slot_id=slot.slot_id,
        pax=body.pax,
        fee_lkr=fee_lkr,
        traveller_ids=body.travellers,
        channel=body.channel,
    )
    session.add(permit)
    return permit


@router.get("/parks", response_model=list[ParkOut])
async def list_parks(session: Session) -> list[ParkOut]:
    day = now_colombo().date()
    parks = list(await session.scalars(select(Park).order_by(Park.name)))
    blocks = list(await session.scalars(select(Block)))
    out: list[ParkOut] = []
    for park in parks:
        park_blocks = [b for b in blocks if b.park_id == park.park_id]
        open_count = sum(1 for b in park_blocks if status_on(b, day) == "open")
        out.append(
            ParkOut(
                park_id=park.park_id,
                name=park.name,
                district=park.district,
                entry_fee_citizen_lkr=park.entry_fee_citizen_lkr,
                entry_fee_foreign_lkr=park.entry_fee_foreign_lkr,
                jeep_fee_lkr=park.jeep_fee_lkr,
                highlights=list(park.highlights or []),
                blocks_open=open_count,
                blocks_total=len(park_blocks),
            )
        )
    return out


@router.get("/parks/{park}/status", response_model=list[BlockOut])
async def park_status(park: str, session: Session, date: date | None = None) -> list[BlockOut]:
    day = date or now_colombo().date()
    blocks = await session.scalars(
        select(Block).where(Block.park_id == park).order_by(Block.block_id)
    )
    return [_block_out(block, day) for block in blocks]


@router.post("/blocks/{block_id}/status", response_model=BlockOut)
async def set_block_status(block_id: str, body: BlockStatusIn, session: Session) -> BlockOut:
    block = await _block(session, block_id)
    block.status = body.status
    block.closed_from = body.closed_from if body.status == "closed" else None
    block.closed_to = body.closed_to if body.status == "closed" else None
    block.reason = body.reason if body.status == "closed" else None
    block.updated_at = now_colombo()
    await session.commit()
    return _block_out(block, body.closed_from or now_colombo().date())


@router.get("/slots", response_model=list[SlotOut])
async def search_slots(
    session: Session, park: str = "yala", date: date | None = None, block: str | None = None
) -> list[SlotOut]:
    query = select(Slot, Block).join(Block, Block.block_id == Slot.block_id)
    query = query.where(Block.park_id == park)
    if date:
        query = query.where(Slot.date == date)
    if block:
        query = query.where(Slot.block_id == block)
    rows = await session.execute(query.order_by(Slot.date, Slot.block_id, Slot.session))
    release_hours = (await quota_policy(session)).release_hours
    return [_slot_out(slot, block_row, release_hours) for slot, block_row in rows.all()]


@router.post("/permits", response_model=PermitOut, status_code=201)
async def create_permit(body: PermitIn, session: Session) -> PermitOut:
    permit = await _issue_permit(session, body)
    await session.commit()
    return PermitOut.model_validate(permit, from_attributes=True)


async def _release_permit(session: Session, permit_no: str, status: str) -> Permit:
    permit = await session.get(Permit, permit_no)
    if permit is None:
        raise CGError("NOT_FOUND", f"Permit {permit_no} not found")
    if permit.status == "issued":
        slot = await session.get(Slot, permit.slot_id)
        assert slot is not None
        if permit.channel == "partner":
            slot.booked_partner -= 1
        else:
            slot.booked_citizen -= 1
        permit.status = status
    return permit


@router.get("/permits/affected", response_model=AffectedPermits)
async def affected_permits(
    session: Session, block: str, date_from: date, date_to: date
) -> AffectedPermits:
    rows = await session.scalars(
        select(Permit)
        .join(Slot, Slot.slot_id == Permit.slot_id)
        .where(
            Slot.block_id == block,
            Slot.date >= date_from,
            Slot.date <= date_to,
            Permit.status == "issued",
        )
    )
    permits = list(rows)
    partner = sum(1 for permit in permits if permit.channel == "partner")
    return AffectedPermits(
        total=len(permits),
        partner=partner,
        citizen=len(permits) - partner,
        permit_nos=[permit.permit_no for permit in permits],
    )


@router.get("/permits/{permit_no}", response_model=PermitDetailOut)
async def read_permit(permit_no: str, session: Session) -> PermitDetailOut:
    permit = await session.get(Permit, permit_no)
    if permit is None:
        raise CGError("NOT_FOUND", f"Permit {permit_no} not found")
    slot = await session.get(Slot, permit.slot_id)
    assert slot is not None
    block = await _block(session, slot.block_id)
    park = await session.get(Park, block.park_id)
    return PermitDetailOut(
        permit_no=permit.permit_no,
        slot_id=permit.slot_id,
        park_id=block.park_id,
        park_name=park.name if park else block.park_id,
        block_id=block.block_id,
        block_name=block.name,
        block_status=status_on(block, slot.date),
        date=slot.date,
        session=slot.session,
        pax=permit.pax,
        fee_lkr=permit.fee_lkr,
        rescheduled_from=permit.rescheduled_from,
        channel=permit.channel,
        status=permit.status,
    )


@router.post("/permits/{permit_no}/reschedule", response_model=PermitDetailOut)
async def reschedule_permit(
    permit_no: str, body: PermitRescheduleIn, session: Session
) -> PermitDetailOut:
    permit = await session.get(Permit, permit_no)
    if permit is None:
        raise CGError("NOT_FOUND", f"Permit {permit_no} not found")
    if permit.status != "issued":
        raise CGError(
            "CONFLICT", f"Permit {permit_no} is {permit.status} and cannot be rescheduled"
        )
    if body.new_slot_id == permit.slot_id:
        raise CGError("VALIDATION_ERROR", "new_slot_id must differ from current slot_id")
    old_slot = await session.scalar(
        select(Slot).where(Slot.slot_id == permit.slot_id).with_for_update()
    )
    new_slot = await session.scalar(
        select(Slot).where(Slot.slot_id == body.new_slot_id).with_for_update()
    )
    if new_slot is None:
        raise CGError("NOT_FOUND", f"Slot {body.new_slot_id} not found")
    new_block = await _block(session, new_slot.block_id)
    if status_on(new_block, new_slot.date) == "closed":
        raise CGError("BLOCK_CLOSED", f"{new_block.name} is closed on {new_slot.date.isoformat()}")
    ensure_capacity(
        _allocation(new_slot),
        permit.channel,
        departure_at(new_slot.date, SESSION_START[new_slot.session]),
        1,
        (await quota_policy(session)).release_hours,
    )
    if old_slot is not None:
        if permit.channel == "partner":
            old_slot.booked_partner = max(0, old_slot.booked_partner - 1)
        else:
            old_slot.booked_citizen = max(0, old_slot.booked_citizen - 1)
    if permit.channel == "partner":
        new_slot.booked_partner += 1
    else:
        new_slot.booked_citizen += 1
    permit.rescheduled_from = permit.slot_id
    permit.slot_id = new_slot.slot_id
    await session.commit()
    return await read_permit(permit_no, session)


@router.delete("/permits/{permit_no}", response_model=PermitOut)
async def cancel_permit(permit_no: str, session: Session) -> PermitOut:
    permit = await _release_permit(session, permit_no, "cancelled")
    await session.commit()
    return PermitOut.model_validate(permit, from_attributes=True)


@router.post("/group-requests", response_model=GroupRequestOut, status_code=201)
async def create_group_request(body: GroupRequestIn, session: Session) -> GroupRequestOut:
    await _block(session, body.block_id)
    request = GroupRequest(
        request_id=reference("GRP"),
        block_id=body.block_id,
        date=body.date,
        jeeps=body.jeeps,
        start_time=body.start_time,
        permit_nos=[],
    )
    session.add(request)
    await session.commit()
    return _group_out(request)


@router.get("/group-requests/{request_id}", response_model=GroupRequestOut)
async def read_group_request(request_id: str, session: Session) -> GroupRequestOut:
    request = await session.get(GroupRequest, request_id)
    if request is None:
        raise CGError("NOT_FOUND", f"Group request {request_id} not found")
    return _group_out(request)


@router.patch("/group-requests/{request_id}", response_model=GroupRequestOut)
async def decide_group_request(
    request_id: str, body: GroupDecisionIn, session: Session
) -> GroupRequestOut:
    request = await session.get(GroupRequest, request_id)
    if request is None:
        raise CGError("NOT_FOUND", f"Group request {request_id} not found")
    if body.decided_start_time:
        request.decided_start_time = body.decided_start_time
    request.status = body.status
    if body.status in ("approved", "accepted") and not request.permit_nos:
        session_name = (
            "morning"
            if (request.decided_start_time or request.start_time) < time(12)
            else "afternoon"
        )
        slot_id = f"{request.block_id}-{request.date.isoformat()}-{session_name}"
        permits = [
            await _issue_permit(
                session,
                PermitIn(
                    slot_id=slot_id, pax=6, travellers=[request.request_id], channel="partner"
                ),
            )
            for _ in range(request.jeeps)
        ]
        request.permit_nos = [permit.permit_no for permit in permits]
    await session.commit()
    return _group_out(request)


@router.get("/refunds", response_model=list[RefundOut])
async def list_refunds(session: Session, status: str | None = None) -> list[RefundOut]:
    query = select(Refund)
    if status:
        query = query.where(Refund.status == status)
    return [
        RefundOut.model_validate(row, from_attributes=True) for row in await session.scalars(query)
    ]


@router.post("/refunds", response_model=RefundOut, status_code=201)
async def create_refund(body: RefundIn, session: Session) -> RefundOut:
    if await session.get(Permit, body.permit_no) is None:
        raise CGError("NOT_FOUND", f"Permit {body.permit_no} not found")
    refund = Refund(refund_id=reference("RF"), permit_no=body.permit_no, reason=body.reason)
    session.add(refund)
    await session.commit()
    return RefundOut.model_validate(refund, from_attributes=True)


@router.patch("/refunds/{refund_id}", response_model=RefundOut)
async def decide_refund(refund_id: str, body: RefundDecisionIn, session: Session) -> RefundOut:
    refund = await session.get(Refund, refund_id)
    if refund is None:
        raise CGError("NOT_FOUND", f"Refund {refund_id} not found")
    if refund.status == "pending" and body.status == "approved":
        await _release_permit(session, refund.permit_no, "refunded")
    refund.status = body.status
    refund.approved_by = body.approved_by
    await session.commit()
    return RefundOut.model_validate(refund, from_attributes=True)
