import re
from dataclasses import dataclass, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from cg_hotel.ai import generate_structured

PROMPT = (Path(__file__).parent / "prompts" / "ride_request.md").read_text()

RideKind = Literal["station", "safari", "transfer", "meet"]
AskedKind = Literal["station", "safari"]
Session = Literal["morning", "afternoon"]

PARKS = ("yala", "udawalawe", "wilpattu", "minneriya")
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
NUMBER = r"(\d+|" + "|".join(NUMBER_WORDS) + r")"
MONTHS = {
    name: index
    for index, names in enumerate(
        [
            ("jan", "january"),
            ("feb", "february"),
            ("mar", "march"),
            ("apr", "april"),
            ("may",),
            ("jun", "june"),
            ("jul", "july"),
            ("aug", "august"),
            ("sep", "sept", "september"),
            ("oct", "october"),
            ("nov", "november"),
            ("dec", "december"),
        ],
        start=1,
    )
    for name in names
}
MONTH = r"(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")"


class RideRequestUpdate(BaseModel):
    kind: AskedKind | None = None
    train_no: str | None = Field(default=None, pattern=r"^\d{4}$")
    park: str | None = None
    block: int | None = Field(default=None, ge=1, le=5)
    session: Session | None = None
    ride_date: date | None = None
    pickup: str | None = Field(default=None, max_length=80)
    riders: int | None = Field(default=None, ge=1, le=6)


@dataclass(frozen=True)
class RideRequest:
    ride_date: date
    kind: RideKind = "station"
    train_no: str = "1005"
    park: str = "yala"
    block: int | None = None
    session: Session = "morning"
    pickup: str | None = None
    riders: int = 1
    # A transfer leaves at pickup_time and goes to destination. A meet waits at the
    # destination station of train_no and leaves when the train arrives.
    destination: str | None = None
    pickup_time: str | None = None

    def merged(self, update: RideRequestUpdate) -> "RideRequest":
        changes = {key: value for key, value in update.model_dump().items() if value is not None}
        if changes.get("park") not in (None, *PARKS):
            changes.pop("park")
        return replace(self, **changes)


def _number(text: str) -> int:
    return int(text) if text.isdigit() else NUMBER_WORDS[text]


def _date_in(text: str, today: date) -> date | None:
    if "tomorrow" in text:
        return today + timedelta(days=1)
    if "today" in text or "tonight" in text:
        return today
    if match := re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", text):
        return date(int(match[1]), int(match[2]), int(match[3]))
    if match := re.search(rf"\bin {NUMBER} days?\b", text):
        return today + timedelta(days=_number(match[1]))
    day_month = re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)? (?:of )?{MONTH}\b", text)
    month_day = re.search(rf"\b{MONTH} (\d{{1,2}})(?:st|nd|rd|th)?\b", text)
    if day_month:
        day, month = int(day_month[1]), MONTHS[day_month[2]]
    elif month_day:
        day, month = int(month_day[2]), MONTHS[month_day[1]]
    else:
        return None
    found = date(today.year, month, day)
    return found if found >= today else date(today.year + 1, month, day)


def _pickup(message: str) -> str | None:
    match = re.search(
        r"\b(?:from|pick (?:me |us )?up (?:at|from)|pickup (?:at|from))\s+"
        r"([A-Za-z][A-Za-z .'-]{2,60}?)(?=\s+(?:to|for|on|at|tomorrow|today)\b|[,.]|$)",
        message,
        re.IGNORECASE,
    )
    return match[1].strip() if match else None


def parse_rules(message: str, today: date) -> RideRequestUpdate:
    text = message.lower()
    update = RideRequestUpdate(ride_date=_date_in(text, today), pickup=_pickup(message))
    park = next((park for park in PARKS if park in text), None)
    if park or re.search(r"\b(?:safari|national park|jeep)\b", text):
        update.kind = "safari"
        update.park = park
    elif re.search(r"\b(?:train|station|railway)\b", text):
        update.kind = "station"
    if match := re.search(r"\btrain\s*(?:no\.?\s*|number\s*)?(\d{4})\b", text):
        update.train_no = match[1]
    elif match := re.search(r"(?<![\d-])(\d{4})(?![\d-])", text):
        update.train_no = match[1]
    if match := re.search(r"\bblock ([1-5])\b", text):
        update.block = int(match[1])
    if match := re.search(r"\b(morning|afternoon)\b", text):
        update.session = match[1]
    if match := re.search(rf"\b{NUMBER} (?:people|persons|riders|passengers|of us|pax)\b", text):
        update.riders = min(_number(match[1]), 6)
    return update


async def understand(message: str, today: date) -> RideRequest:
    base = RideRequest(ride_date=today + timedelta(days=1))
    prompt = f"Today is {today.isoformat()}.\nGuest message: {message}"
    update = await generate_structured(PROMPT, prompt, RideRequestUpdate)
    return base.merged(update or parse_rules(message, today))
