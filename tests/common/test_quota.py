from datetime import datetime, timedelta

from cg_common.quota import Allocation, citizen_quota, split_added_capacity

NOW = datetime(2026, 11, 26, 9, 0)
FAR = NOW + timedelta(days=9)


def test_partner_cannot_take_citizen_seats() -> None:
    allocation = Allocation(capacity=120, citizen_quota=36, booked_partner=84, booked_citizen=0)
    assert allocation.partner_available(FAR, NOW, 48) == 0
    assert allocation.available_for("citizen", FAR, NOW, 48) == 36


def test_citizen_overflow_reduces_partner_share() -> None:
    allocation = Allocation(capacity=100, citizen_quota=30, booked_partner=10, booked_citizen=40)
    assert allocation.partner_available(FAR, NOW, 48) == 50


def test_unused_quota_released_inside_window() -> None:
    allocation = Allocation(capacity=120, citizen_quota=36, booked_partner=84, booked_citizen=10)
    departure = NOW + timedelta(hours=24)
    assert allocation.partner_available(departure, NOW, 48) == 26


def test_capacity_increase_split_by_ratio() -> None:
    assert split_added_capacity(60, 0.3) == (18, 42)
    assert citizen_quota(20, 0.3) == 6
