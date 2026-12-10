"""What the concierge knows about the trip the guest wants, and how a message changes it."""

import re
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, Field

TravelClass = Literal["first", "second", "observation"]
DayPart = Literal["morning", "afternoon"]
Interest = Literal["wildlife", "rail", "culture", "beach"]
Pace = Literal["relaxed", "balanced", "packed"]
Intent = Literal["plan", "confirm", "change", "question", "reset", "other"]

ALL_INTERESTS: tuple[Interest, ...] = ("wildlife", "rail", "culture", "beach")
MIN_DAYS, MAX_DAYS = 3, 14

NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "fourteen": 14,
}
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

INTEREST_WORDS: dict[Interest, str] = {
    "wildlife": r"wildlife|safari|leopard|elephant|yala|national park|animals?",
    "rail": r"trains?|rail|scenic|ella|hill country|tea",
    "culture": r"culture|temple|heritage|kandy|history|tooth",
    "beach": r"beach|sea|coast|ocean|beruwala|swim",
}


class TripBriefUpdate(BaseModel):
    """Fields a single message states. None keeps what the concierge already knows."""

    intent: Intent | None = None
    arrival_date: date | None = None
    days: int | None = Field(default=None, ge=1, le=30)
    pax: int | None = Field(default=None, ge=1, le=12)
    interests: list[Interest] | None = None
    pace: Pace | None = None
    travel_class: TravelClass | None = None
    train_time: DayPart | None = None
    safari_session: DayPart | None = None
    preferred_block: int | None = Field(default=None, ge=1, le=5)
    include_train: bool | None = None
    include_safari: bool | None = None
    include_eta: bool | None = None
    use_defaults: bool | None = None


@dataclass(frozen=True)
class TripBrief:
    arrival_date: date | None = None
    days: int | None = None
    pax: int | None = None
    interests: tuple[Interest, ...] = ()
    pace: Pace = "balanced"
    travel_class: TravelClass = "first"
    train_time: DayPart = "morning"
    safari_session: DayPart = "morning"
    preferred_block: int | None = None
    include_eta: bool = True
    trains: bool = True

    @property
    def nights(self) -> int:
        return max(1, (self.days or MIN_DAYS) - 1)

    @property
    def departure_date(self) -> date | None:
        if self.arrival_date is None:
            return None
        return self.arrival_date + timedelta(days=self.nights)

    def missing(self) -> list[str]:
        """What the concierge still has to ask, in the order it asks."""
        gaps = []
        if self.arrival_date is None or self.days is None:
            gaps.append("dates")
        if self.pax is None:
            gaps.append("party")
        if not self.interests:
            gaps.append("interests")
        return gaps

    def merged(self, update: TripBriefUpdate) -> "TripBrief":
        changes: dict[str, object] = {}
        for key in (
            "arrival_date",
            "days",
            "pax",
            "pace",
            "travel_class",
            "train_time",
            "safari_session",
            "preferred_block",
            "include_eta",
        ):
            value = getattr(update, key)
            if value is not None:
                changes[key] = value
        if "days" in changes:
            changes["days"] = max(MIN_DAYS, min(MAX_DAYS, int(changes["days"])))  # type: ignore[call-overload]
        interests = list(self.interests)
        if update.interests is not None and update.interests:
            interests = list(dict.fromkeys(update.interests))
        if update.include_train is not None:
            changes["trains"] = update.include_train
        if update.include_train is False and "rail" in interests:
            interests.remove("rail")
        if update.include_train is True and "rail" not in interests:
            interests.append("rail")
        if update.include_safari is False and "wildlife" in interests:
            interests.remove("wildlife")
        if update.include_safari is True and "wildlife" not in interests:
            interests.append("wildlife")
        changes["interests"] = tuple(i for i in ALL_INTERESTS if i in interests)
        return replace(self, **changes)  # type: ignore[arg-type]

    def with_defaults(self, today: date, party_size: int) -> "TripBrief":
        return replace(
            self,
            arrival_date=self.arrival_date or today + timedelta(days=3),
            days=self.days or 7,
            pax=self.pax or party_size,
            interests=self.interests or ALL_INTERESTS,
        )


def _number(text: str) -> int:
    return int(text) if text.isdigit() else NUMBER_WORDS[text]


def _date_in(text: str, today: date) -> date | None:
    if "tomorrow" in text:
        return today + timedelta(days=1)
    if "next week" in text:
        return today + timedelta(days=7)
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
    try:
        found = date(today.year, month, day)
    except ValueError:
        return None
    return found if found >= today else date(today.year + 1, month, day)


CONFIRM = re.compile(
    r"\b(book (?:it|this|them)|hold (?:it|this|them)|looks? (?:good|great|perfect)|"
    r"go ahead|confirm|let'?s do it|sounds (?:good|great)|send (?:the )?consent|yes(?: please)?|"
    r"i(?:'ve| have)? approved|approved it|complete (?:the )?bookings?|done)\b"
)
RESET = re.compile(r"\b(start (?:over|again)|new (?:trip|plan)|from scratch)\b")
DEFAULTS = re.compile(r"\b(surprise me|you (?:choose|decide|pick)|just plan|anything is fine)\b")


def parse_rules(message: str, today: date) -> TripBriefUpdate:
    text = message.lower()
    update = TripBriefUpdate(arrival_date=_date_in(text, today))
    if match := re.search(
        rf"\b{NUMBER} (?:people|persons|guests|travell?ers|adults|of us|pax)\b", text
    ):
        update.pax = _number(match[1])
    elif match := re.search(rf"\bfamily of {NUMBER}\b", text):
        update.pax = _number(match[1])
    elif match := re.search(rf"\bfor {NUMBER}\b(?![- ](?:days?|nights?|weeks?))", text):
        update.pax = _number(match[1])
    elif re.search(r"\b(just me|only me|solo|by myself|alone)\b", text):
        update.pax = 1
    elif re.search(r"\b(couple|the two of us|my (?:wife|husband|partner) and i)\b", text):
        update.pax = 2
    elif re.search(r"\ball (?:of us|three)\b|\bwhole family\b", text):
        update.pax = 3
    if match := re.search(rf"(?<!in ){NUMBER}[- ]days?\b", text):
        update.days = _number(match[1])
    elif match := re.search(rf"\b{NUMBER} nights?\b", text):
        update.days = _number(match[1]) + 1
    elif match := re.search(rf"\b{NUMBER} weeks?\b|\ba week\b", text):
        update.days = 7 * (_number(match[1]) if match.lastindex else 1)
    interests: list[Interest] = []
    if re.search(r"\b(everything|all of it|a bit of all|mix of everything|the lot)\b", text):
        interests = list(ALL_INTERESTS)
    else:
        for interest, words in INTEREST_WORDS.items():
            if re.search(rf"\b(?:{words})\b", text):
                interests.append(interest)
    update.interests = interests or None
    if match := re.search(r"\b(relaxed|slow|easy|balanced|packed|busy|active)\b", text):
        update.pace = {
            "slow": "relaxed",
            "easy": "relaxed",
            "busy": "packed",
            "active": "packed",
        }.get(match[1], match[1])  # type: ignore[assignment]
    if match := re.search(r"\b(first|second|observation)(?: class| saloon| car)\b", text):
        update.travel_class = match[1]  # type: ignore[assignment]
    if match := re.search(r"\b(morning|afternoon) (?:train|departure)\b", text):
        update.train_time = match[1]  # type: ignore[assignment]
    if match := re.search(r"\b(morning|afternoon) (?:safari|game drive|jeep)\b", text):
        update.safari_session = match[1]  # type: ignore[assignment]
    if match := re.search(r"\bblock ([1-5])\b", text):
        update.preferred_block = int(match[1])
    if re.search(r"\bno (?:train|rail)s?\b|\bwithout (?:the )?trains?\b", text):
        update.include_train = False
    if re.search(r"\bno safaris?\b|\bwithout (?:the )?safari\b", text):
        update.include_safari = False
    # "No trains" names trains but is not an interest in them.
    if update.interests and update.include_train is False and "rail" in update.interests:
        update.interests.remove("rail")
    if update.interests and update.include_safari is False and "wildlife" in update.interests:
        update.interests.remove("wildlife")
    update.interests = update.interests or None
    if re.search(r"\b(?:no|already have (?:an?|our|my)?) ?etas?\b", text):
        update.include_eta = False
    if RESET.search(text):
        update.intent = "reset"
    elif CONFIRM.search(text):
        update.intent = "confirm"
    elif "?" in text and not interests:
        update.intent = "question"
    if DEFAULTS.search(text):
        update.use_defaults = True
    return update


def merge_updates(rules: TripBriefUpdate, model: TripBriefUpdate | None) -> TripBriefUpdate:
    """The rules reading, with every field the model read on top of it."""
    if model is None:
        return rules
    merged = rules.model_dump()
    for key, value in model.model_dump().items():
        if value not in (None, []):
            merged[key] = value
    return TripBriefUpdate.model_validate(merged)
