from pathlib import Path
from typing import Any, Literal

from cg_common.errors import CGError
from cg_common.structured import generate_structured
from pydantic import BaseModel

PROMPTS = Path(__file__).parent / "prompts"


class FlagExplanation(BaseModel):
    rule_id: str
    finding: str
    why_it_matters: str


class CaseBrief(BaseModel):
    summary: str
    flags: list[FlagExplanation]
    evidence_checked: list[str]
    recommendation: Literal["approve", "reject", "request_info"]
    reasoning: str
    suggested_question: str | None = None
    confidence: Literal["low", "medium", "high"]


class GroupPermitBrief(BaseModel):
    summary: str
    recommendation: Literal["approve", "counter_offer", "reject"]
    suggested_start_time: str
    reasoning: str
    confidence: Literal["low", "medium", "high"]


async def eta_brief(flagged: list[dict[str, Any]], case_facts: dict[str, Any]) -> CaseBrief:
    evidence = ["Passport record", "Visit history", "Watchlist", "Accommodation from partner"]
    sanitized_flagged = [
        {"label": traveller.get("label", "Traveller"), "flags": traveller.get("flags", [])}
        for traveller in flagged
    ]
    prompt = (
        "Prepare the brief for this ETA case.\n"
        f"Application: {case_facts}\n"
        f"Flagged travellers and their rule flags: {sanitized_flagged}\n"
        f"Records compared: {evidence}"
    )
    brief = await generate_structured(
        "SOVEREIGN", (PROMPTS / "case_brief.md").read_text(), prompt, CaseBrief
    )
    if brief is None:
        raise CGError("SERVICE_UNAVAILABLE", "AI case brief model is unavailable.")
    return brief


async def group_brief(request: dict[str, Any], slot_load: dict[str, Any]) -> GroupPermitBrief:
    prompt = f"Group request: {request}\nSlot load on that day: {slot_load}"
    brief = await generate_structured(
        "SOVEREIGN", (PROMPTS / "group_permit_brief.md").read_text(), prompt, GroupPermitBrief
    )
    if brief is None:
        raise CGError("SERVICE_UNAVAILABLE", "AI case brief model is unavailable.")
    return brief
