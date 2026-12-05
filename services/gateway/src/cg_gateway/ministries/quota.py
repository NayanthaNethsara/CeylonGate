"""The citizen reserve each ministry system holds back from partners."""

from cg_gateway.ministries.client import call


async def set_citizen_reserve(
    railways_ratio: float, wildlife_ratio: float, release_hours: int
) -> None:
    await call(
        "ministry",
        "PUT",
        "/admin/quota",
        json={
            "railways_ratio": railways_ratio,
            "wildlife_ratio": wildlife_ratio,
            "release_hours": release_hours,
        },
    )
