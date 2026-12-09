from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, Field

TravelClass = Literal["first", "second", "observation"]
Channel = Literal["partner", "citizen", "counter"]


class RunOut(BaseModel):
    run_id: str
    train_no: str
    name: str
    origin: str
    destination: str
    stops: list[str]
    date: date
    depart_time: time
    arrive_time: time
    travel_class: str
    fare_lkr: int
    capacity: int
    carriages: int
    citizen_quota: int
    booked_partner: int
    booked_citizen: int
    available_partner: int
    available_citizen: int
    load_factor: float
    status: str
    delay_minutes: int
    platform: str | None
    cancel_reason: str | None


class BookingIn(BaseModel):
    run_id: str
    travellers: list[str] = Field(min_length=1, max_length=12)
    channel: Channel = "partner"
    idempotency_key: str | None = Field(default=None, max_length=120)


class RebookIn(BaseModel):
    new_run_id: str


class BookingOut(BaseModel):
    pnr: str
    run_id: str
    seats: int
    coach: str
    seat_numbers: list[str]
    fare_lkr: int
    channel: str
    status: str


class BookingDetailOut(BaseModel):
    pnr: str
    run_id: str
    train_no: str
    train_name: str
    origin: str
    destination: str
    date: date
    depart_time: time
    arrive_time: time
    travel_class: str
    seats: int
    coach: str
    seat_numbers: list[str]
    fare_lkr: int
    channel: str
    status: str
    run_status: str
    delay_minutes: int
    platform: str | None
    cancel_reason: str | None
    checked_in_at: datetime | None
    created_at: datetime


class CarriageIn(BaseModel):
    seats: int = Field(gt=0, le=200)


class TrainStatusIn(BaseModel):
    status: Literal["running", "delayed", "cancelled"]
    date_from: date
    date_to: date
    delay_minutes: int = Field(default=0, ge=0, le=720)
    reason: str | None = None


class TrainStatusOut(BaseModel):
    train_no: str
    status: str
    date_from: date
    date_to: date
    delay_minutes: int
    runs: int


class AffectedBookings(BaseModel):
    total: int
    partner: int
    citizen: int
    pnrs: list[str]


class TrainCatalogOut(BaseModel):
    train_no: str
    name: str
    origin: str
    destination: str
    stops: list[str]
    depart_time: time
    arrive_time: time
    classes: list[str]
    fares_lkr: dict[str, int]
    active: bool


class TrainDetailOut(BaseModel):
    train: TrainCatalogOut
    upcoming_runs: list[RunOut]


class TrainCreateIn(BaseModel):
    train_no: str = Field(pattern=r"^\d{4}$")
    name: str = Field(min_length=2, max_length=80)
    origin: str = Field(min_length=2, max_length=60)
    destination: str = Field(min_length=2, max_length=60)
    stops: list[str] | None = None
    depart_time: time
    arrive_time: time
    classes: list[TravelClass] = Field(min_length=1)
    fares_lkr: dict[TravelClass, int] | None = None


class TrainUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    origin: str | None = Field(default=None, min_length=2, max_length=60)
    destination: str | None = Field(default=None, min_length=2, max_length=60)
    stops: list[str] | None = None
    depart_time: time | None = None
    arrive_time: time | None = None
    fares_lkr: dict[TravelClass, int] | None = None
    active: bool | None = None


class RunGenerateIn(BaseModel):
    train_no: str | None = None
    date_from: date
    date_to: date


class RunGenerateOut(BaseModel):
    created: int
    date_from: date
    date_to: date


class RunUpdateIn(BaseModel):
    status: Literal["running", "delayed", "cancelled"] | None = None
    delay_minutes: int | None = Field(default=None, ge=0, le=720)
    platform: str | None = Field(default=None, max_length=16)
    cancel_reason: str | None = None
    capacity: int | None = Field(default=None, gt=0, le=1000)


class RailBookingListItem(BaseModel):
    pnr: str
    run_id: str
    train_no: str
    train_name: str
    origin: str
    destination: str
    date: date
    travel_class: str
    seats: int
    coach: str
    seat_numbers: list[str]
    fare_lkr: int
    channel: str
    status: str
    checked_in_at: datetime | None
    created_at: datetime


class OperationsSummaryOut(BaseModel):
    active_trains: int
    total_trains: int
    runs_today: int
    delayed_runs: int
    cancelled_runs: int
    bookings_total: int
    bookings_checked_in: int
    bookings_by_channel: dict[str, int]
    fare_revenue_lkr: int
