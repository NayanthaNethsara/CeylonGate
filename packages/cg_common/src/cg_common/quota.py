import math
from dataclasses import dataclass
from datetime import datetime, timedelta


def citizen_quota(capacity: int, ratio: float) -> int:
    return math.ceil(capacity * ratio)


@dataclass(frozen=True)
class Allocation:
    capacity: int
    citizen_quota: int
    booked_partner: int
    booked_citizen: int

    def partner_available(self, departure: datetime, now: datetime, release_hours: int) -> int:
        if now >= departure - timedelta(hours=release_hours):
            return self.total_available
        reserved_left = max(0, self.citizen_quota - self.booked_citizen)
        return max(0, self.capacity - reserved_left - self.booked_partner - self.booked_citizen)

    @property
    def total_available(self) -> int:
        return max(0, self.capacity - self.booked_partner - self.booked_citizen)

    def available_for(
        self, channel: str, departure: datetime, now: datetime, release_hours: int
    ) -> int:
        if channel == "citizen":
            return self.total_available
        return self.partner_available(departure, now, release_hours)


def split_added_capacity(added: int, ratio: float) -> tuple[int, int]:
    reserved = citizen_quota(added, ratio)
    return reserved, added - reserved
