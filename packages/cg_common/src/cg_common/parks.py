"""National parks and the field office that runs each one.

A warden acts only for the park their office runs. The portal and the gateway both read this
map, so a park is added in one place.
"""

import re

from cg_common.errors import CGError

PARK_OFFICES: dict[str, str] = {
    "yala": "off_yala",
    "udawalawe": "off_udawalawe",
    "wilpattu": "off_wilpattu",
    "horton": "off_horton",
}

BLOCK_PATTERN = re.compile(r"^([a-z]+)-b(\d+)$")


def park_of(block_id: str) -> str:
    """The park a block belongs to, for example "yala" for "yala-b2"."""
    match = BLOCK_PATTERN.fullmatch(block_id)
    if match is None or match.group(1) not in PARK_OFFICES:
        raise CGError("VALIDATION_ERROR", f"Unknown park block: {block_id}")
    return match.group(1)


def in_park(block_id: str | None, park: str) -> bool:
    """Whether a block belongs to a park; False for a missing or unknown block."""
    match = BLOCK_PATTERN.fullmatch(block_id or "")
    return match is not None and match.group(1) == park


def park_office(block_id: str) -> str:
    """The office that runs the park this block belongs to."""
    return PARK_OFFICES[park_of(block_id)]


def park_for_office(office_id: str) -> str | None:
    """The park an office runs, or None for an office that runs no park (such as head office)."""
    return next((park for park, office in PARK_OFFICES.items() if office == office_id), None)


def block_label(block_id: str) -> str:
    """A short name for a block, for example "Yala Block 2"."""
    park = park_of(block_id)
    return f"{park.title()} Block {block_id.rsplit('-b', 1)[1]}"
