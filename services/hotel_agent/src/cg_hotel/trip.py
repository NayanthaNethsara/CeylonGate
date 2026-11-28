import re
from dataclasses import dataclass, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from cg_common.structured import generate_structured
from pydantic import BaseModel, Field

PROMPT = (Path(__file__).parent / "prompts" / "trip_request.md").read_text()

TravelClass = Literal["first", "second", "observation"]
DayPart = Literal["morning", "afternoon"]

NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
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
NUMBER = r"(\d+|" + "|".join(NUMBER_WORDS) + r")"
MONTH = r"(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")"


class TripRequestUpdate(BaseModel):
    pax: int | None = Field(default=None, ge=1, le=12)
    arrival_date: date | None = None
    days: int | None = Field(default=None, ge=2, le=30)
    travel_class: TravelClass | None = None
    train_time: DayPart | None = None
    safari_session: DayPart | None = None
    preferred_block: int | None = Field(default=None, ge=1, le=5)
    include_train: bool | None = None
    include_safari: bool | None = None
    include_eta: bool | None = None


@dataclass(frozen=True)
class TripRequest:
    pax: int
    arrival_date: date
    days: int = 5
    travel_class: TravelClass = "first"
    train_time: DayPart = "morning"
    safari_session: DayPart = "morning"
    preferred_block: int | None = None
    include_train: bool = True
    include_safari: bool = True
    include_eta: bool = True

    @property
    def safari_date(self) -> date:
        return self.arrival_date + timedelta(days=1)

    @property
    def departure_date(self) -> date:
        return self.arrival_date + timedelta(days=self.days)

    def merged(self, update: TripRequestUpdate) -> "TripRequest":
        changes = {key: value for key, value in update.model_dump().items() if value is not None}
        return replace(self, **changes)


def _number(text: str) -> int:
    return int(text) if text.isdigit() else NUMBER_WORDS[text]


def _date_in(text: str, today: date) -> date | None:
    if "tomorrow" in text:
        return today + timedelta(days=1)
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


def parse_rules(message: str, today: date) -> TripRequestUpdate:
    text = message.lower()
    update = TripRequestUpdate(arrival_date=_date_in(text, today))
    if match := re.search(
        rf"\b{NUMBER} (?:people|persons|guests|travell?ers|adults|of us|pax)\b", text
    ):
        update.pax = _number(match[1])
    elif match := re.search(rf"\bfamily of {NUMBER}\b", text):
        update.pax = _number(match[1])
    if match := re.search(rf"(?<!in ){NUMBER}[- ]days?\b", text):
        update.days = _number(match[1])
    elif match := re.search(rf"\b{NUMBER} nights?\b", text):
        update.days = _number(match[1])
    if match := re.search(r"\b(first|second|observation)(?: class| saloon| car)?\b", text):
        update.travel_class = match[1]
    if match := re.search(r"\b(morning|afternoon) (?:train|departure)\b", text):
        update.train_time = match[1]
    if match := re.search(r"\b(morning|afternoon) (?:safari|game drive|jeep)\b", text):
        update.safari_session = match[1]
    if match := re.search(r"\bblock ([1-5])\b", text):
        update.preferred_block = int(match[1])
    if re.search(r"\bno (?:train|rail)\b|\bwithout (?:the )?train\b", text):
        update.include_train = False
    if re.search(r"\bno safari\b|\bwithout (?:the )?safari\b", text):
        update.include_safari = False
    if re.search(r"\b(?:no|already have (?:an?|our|my)?) ?etas?\b", text):
        update.include_eta = False
    return update


async def understand(message: str, previous: TripRequest, today: date) -> TripRequest:
    prompt = (
        f"Today is {today.isoformat()}.\n"
        f"Current trip request: {previous}.\n"
        f"Guest message: {message}"
    )
    update = await generate_structured("PARTNER", PROMPT, prompt, TripRequestUpdate)
    return previous.merged(update or parse_rules(message, today))
