import pytest
from cg_hotel.security import limiter


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    """Every test starts with full buckets, so suites never throttle each other."""
    limiter.reset()
    yield
    limiter.reset()
