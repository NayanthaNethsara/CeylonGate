from datetime import UTC, datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ParkBlock(Base):
    __tablename__ = "park_blocks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    park_name: Mapped[str] = mapped_column(String(100))
    block_code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="OPEN")
    reason: Mapped[str | None] = mapped_column(Text, default=None)
    reopens_at: Mapped[str | None] = mapped_column(String(64), default=None)
    updated_by: Mapped[str] = mapped_column(String(120))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )


class WildlifePermit(Base):
    __tablename__ = "wildlife_permits"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    permit_number: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    block_code: Mapped[str] = mapped_column(String(40), index=True)
    visit_date: Mapped[str] = mapped_column(String(20))
    visitor_name: Mapped[str] = mapped_column(String(120))
    visitor_id_hash: Mapped[str] = mapped_column(String(32), index=True)
    visitor_count: Mapped[int] = mapped_column(Integer)
    subject_id: Mapped[str] = mapped_column(String(120))
    actor_agent_id: Mapped[str | None] = mapped_column(String(120), default=None)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )


class TrainSchedule(Base):
    __tablename__ = "train_schedules"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    train_code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    train_name: Mapped[str] = mapped_column(String(100))
    origin: Mapped[str] = mapped_column(String(80), index=True)
    destination: Mapped[str] = mapped_column(String(80), index=True)
    departure_time: Mapped[str] = mapped_column(String(16))
    arrival_time: Mapped[str] = mapped_column(String(16))
    available_seats: Mapped[int] = mapped_column(Integer)
    fare_lkr: Mapped[int] = mapped_column(Integer)


class TrainBooking(Base):
    __tablename__ = "train_bookings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    pnr: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    train_code: Mapped[str] = mapped_column(String(32), index=True)
    travel_date: Mapped[str] = mapped_column(String(20))
    passenger_name: Mapped[str] = mapped_column(String(120))
    passenger_id_hash: Mapped[str] = mapped_column(String(32), index=True)
    seat_count: Mapped[int] = mapped_column(Integer)
    total_fare_lkr: Mapped[int] = mapped_column(Integer)
    subject_id: Mapped[str] = mapped_column(String(120))
    actor_agent_id: Mapped[str | None] = mapped_column(String(120), default=None)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )


class ImmigrationRecord(Base):
    __tablename__ = "immigration_records"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    passport_number: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    nationality: Mapped[str] = mapped_column(String(64))
    holder_name: Mapped[str] = mapped_column(String(120))
    eta_status: Mapped[str] = mapped_column(String(32))
    valid_until: Mapped[str] = mapped_column(String(20))
    notes: Mapped[str | None] = mapped_column(Text, default=None)


class AuditLog(Base):
    __tablename__ = "pdpa_audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        index=True,
    )
    subject: Mapped[str] = mapped_column(String(120), index=True)
    actor_agent_id: Mapped[str | None] = mapped_column(String(120), default=None, index=True)
    actor_type: Mapped[str] = mapped_column(String(32))
    client_id: Mapped[str | None] = mapped_column(String(120), default=None)
    action: Mapped[str] = mapped_column(String(80), index=True)
    resource: Mapped[str] = mapped_column(String(160))
    scope_used: Mapped[str] = mapped_column(String(80))
    fee_lkr: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="ALLOWED")
    detail: Mapped[str | None] = mapped_column(Text, default=None)
