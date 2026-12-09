from datetime import UTC, date, datetime, time

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, Integer, String, Text, Time
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SCHEMA = "sbx"


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    __table_args__ = {"schema": SCHEMA}


class Traveller(Base):
    __tablename__ = "imm_travellers"
    passport_no: Mapped[str] = mapped_column(String(32), primary_key=True)
    nationality: Mapped[str] = mapped_column(String(3))
    full_name: Mapped[str] = mapped_column(String(160))
    dob: Mapped[date] = mapped_column(Date)
    passport_expiry: Mapped[date] = mapped_column(Date)


class VisitHistory(Base):
    __tablename__ = "imm_visit_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    passport_no: Mapped[str] = mapped_column(String(32), index=True)
    name_on_record: Mapped[str] = mapped_column(String(160))
    entry_date: Mapped[date] = mapped_column(Date)
    exit_date: Mapped[date] = mapped_column(Date)
    compliant: Mapped[bool] = mapped_column(Boolean, default=True)


class WatchlistEntry(Base):
    __tablename__ = "imm_watchlist"
    passport_no: Mapped[str] = mapped_column(String(32), primary_key=True)
    reason: Mapped[str] = mapped_column(Text)


class Eta(Base):
    __tablename__ = "imm_etas"
    eta_no: Mapped[str] = mapped_column(String(32), primary_key=True)
    passport_no: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(16))
    valid_from: Mapped[date] = mapped_column(Date)
    valid_until: Mapped[date] = mapped_column(Date)
    case_id: Mapped[str] = mapped_column(String(40))


class Train(Base):
    __tablename__ = "rail_trains"
    train_no: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    origin: Mapped[str] = mapped_column(String(60), index=True)
    destination: Mapped[str] = mapped_column(String(60), index=True)
    stops: Mapped[list[str]] = mapped_column(JSON, default=list)
    depart_time: Mapped[time] = mapped_column(Time)
    arrive_time: Mapped[time] = mapped_column(Time)
    classes: Mapped[list[str]] = mapped_column(JSON)
    fares_lkr: Mapped[dict[str, int]] = mapped_column(JSON, default=dict)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Run(Base):
    __tablename__ = "rail_runs"
    run_id: Mapped[str] = mapped_column(String(48), primary_key=True)
    train_no: Mapped[str] = mapped_column(String(16), index=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    travel_class: Mapped[str] = mapped_column("class", String(16))
    capacity: Mapped[int] = mapped_column(Integer)
    citizen_quota: Mapped[int] = mapped_column(Integer)
    booked_partner: Mapped[int] = mapped_column(Integer, default=0)
    booked_citizen: Mapped[int] = mapped_column(Integer, default=0)
    carriages: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(12), default="running")
    delay_minutes: Mapped[int] = mapped_column(Integer, default=0)
    platform: Mapped[str | None] = mapped_column(String(16), default=None)
    cancel_reason: Mapped[str | None] = mapped_column(Text, default=None)


class RailBooking(Base):
    __tablename__ = "rail_bookings"
    pnr: Mapped[str] = mapped_column(String(24), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(48), index=True)
    seats: Mapped[int] = mapped_column(Integer)
    coach: Mapped[str] = mapped_column(String(8), default="B1")
    seat_numbers: Mapped[list[str]] = mapped_column(JSON, default=list)
    fare_lkr: Mapped[int] = mapped_column(Integer, default=0)
    traveller_ids: Mapped[list[str]] = mapped_column(JSON)
    channel: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="booked")
    idempotency_key: Mapped[str | None] = mapped_column(
        String(120), unique=True, index=True, default=None
    )
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Park(Base):
    __tablename__ = "wl_parks"
    park_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    district: Mapped[str] = mapped_column(String(40), default="Hambantota")
    entry_fee_citizen_lkr: Mapped[int] = mapped_column(Integer, default=1500)
    entry_fee_foreign_lkr: Mapped[int] = mapped_column(Integer, default=12000)
    jeep_fee_lkr: Mapped[int] = mapped_column(Integer, default=14000)
    highlights: Mapped[list[str]] = mapped_column(JSON, default=list)


class Block(Base):
    __tablename__ = "wl_blocks"
    block_id: Mapped[str] = mapped_column(String(24), primary_key=True)
    park_id: Mapped[str] = mapped_column(String(16), index=True)
    name: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(8), default="open")
    closed_from: Mapped[date | None] = mapped_column(Date, default=None)
    closed_to: Mapped[date | None] = mapped_column(Date, default=None)
    reason: Mapped[str | None] = mapped_column(Text, default=None)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Slot(Base):
    __tablename__ = "wl_slots"
    slot_id: Mapped[str] = mapped_column(String(48), primary_key=True)
    block_id: Mapped[str] = mapped_column(String(24), index=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    session: Mapped[str] = mapped_column(String(12))
    capacity: Mapped[int] = mapped_column(Integer)
    citizen_quota: Mapped[int] = mapped_column(Integer)
    booked_partner: Mapped[int] = mapped_column(Integer, default=0)
    booked_citizen: Mapped[int] = mapped_column(Integer, default=0)


class Permit(Base):
    __tablename__ = "wl_permits"
    permit_no: Mapped[str] = mapped_column(String(24), primary_key=True)
    slot_id: Mapped[str] = mapped_column(String(48), index=True)
    pax: Mapped[int] = mapped_column(Integer)
    fee_lkr: Mapped[int] = mapped_column(Integer, default=0)
    rescheduled_from: Mapped[str | None] = mapped_column(String(48), default=None)
    traveller_ids: Mapped[list[str]] = mapped_column(JSON)
    channel: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="issued")
    idempotency_key: Mapped[str | None] = mapped_column(
        String(120), unique=True, index=True, default=None
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GroupRequest(Base):
    __tablename__ = "wl_group_requests"
    request_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    block_id: Mapped[str] = mapped_column(String(24))
    date: Mapped[date] = mapped_column(Date)
    jeeps: Mapped[int] = mapped_column(Integer)
    start_time: Mapped[time] = mapped_column(Time)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    decided_start_time: Mapped[time | None] = mapped_column(Time, default=None)
    permit_nos: Mapped[list[str]] = mapped_column(JSON, default=list)


class Refund(Base):
    __tablename__ = "wl_refunds"
    refund_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    permit_no: Mapped[str] = mapped_column(String(24), index=True)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    approved_by: Mapped[str | None] = mapped_column(String(40), default=None)


class Citizen(Base):
    __tablename__ = "cit_citizens"
    nic_no: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20))
    preferred_language: Mapped[str] = mapped_column(String(4))
    companions: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list)


class CitizenAlert(Base):
    __tablename__ = "cit_alerts"
    alert_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    nic_no: Mapped[str] = mapped_column(String(16), index=True)
    department: Mapped[str] = mapped_column(String(24))
    severity: Mapped[str] = mapped_column(String(16), default="info")
    title: Mapped[str] = mapped_column(String(120))
    message: Mapped[str] = mapped_column(Text)
    ref: Mapped[str | None] = mapped_column(String(48), default=None)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class QuotaSetting(Base):
    __tablename__ = "quota_settings"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[float] = mapped_column(Float)
