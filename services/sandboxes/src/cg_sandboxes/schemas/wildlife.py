from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, Field

from cg_sandboxes.common import Channel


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
    idempotency_key: str | None = Field(default=None, max_length=120)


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


class PermitListItem(BaseModel):
    permit_no: str
    slot_id: str
    pax: int
    fee_lkr: int
    channel: str
    status: str
    group_request: bool = False
    created_at: datetime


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
    # The park block of the refunded permit, so each park's warden sees their own refunds.
    block_id: str | None = None
