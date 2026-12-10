"""The language a person wrote in, read from the script they typed."""

import re
from typing import Literal

SINHALA = re.compile(r"[඀-෿]")
TAMIL = re.compile(r"[஀-௿]")


def detect_language(text: str) -> Literal["si", "ta", "en"]:
    """Sinhala or Tamil script, else "en". Romanised Sinhala or Tamil reads as "en"."""
    if SINHALA.search(text):
        return "si"
    if TAMIL.search(text):
        return "ta"
    return "en"
