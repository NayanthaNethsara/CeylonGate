from pathlib import Path
from typing import Any, Literal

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


def _rule_brief(flagged: list[dict[str, Any]], evidence: list[str]) -> CaseBrief:
    rules = {flag["rule_id"] for traveller in flagged for flag in traveller["flags"]}
    if rules & {"R4_WATCHLIST", "R3_PRIOR_OVERSTAY"}:
        recommendation, reason = "reject", "A high-severity rule applies."
    elif "R6_STAY_LENGTH" in rules:
        recommendation, reason = "request_info", "Confirm the traveller will extend before day 30."
    else:
        recommendation, reason = "approve", "Only precautionary rules apply and records are clean."
    return CaseBrief(
        summary=(
            f"{len(flagged)} traveller(s) flagged by policy: {', '.join(sorted(rules))}. "
            "This brief was prepared from the rules because the model was unavailable."
        ),
        flags=[
            FlagExplanation(
                rule_id=flag["rule_id"], finding=flag["evidence"], why_it_matters=flag["severity"]
            )
            for traveller in flagged
            for flag in traveller["flags"]
        ],
        evidence_checked=evidence,
        recommendation=recommendation,
        reasoning=f"{reason} Rules: {', '.join(sorted(rules))}.",
        suggested_question=(
            "Will the traveller apply for an ETA extension before day 30?"
            if recommendation == "request_info"
            else None
        ),
        confidence="low",
    )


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
    return brief or _rule_brief(flagged, evidence)


async def group_brief(request: dict[str, Any], slot_load: dict[str, Any]) -> GroupPermitBrief:
    prompt = f"Group request: {request}\nSlot load on that day: {slot_load}"
    brief = await generate_structured(
        "SOVEREIGN", (PROMPTS / "group_permit_brief.md").read_text(), prompt, GroupPermitBrief
    )
    if brief is not None:
        return brief
    slots = slot_load.get("slots") or []
    if slots and all(slot.get("block_status") == "closed" for slot in slots):
        return GroupPermitBrief(
            summary=(
                f"{request.get('jeeps')} jeeps requested for {request.get('block')} on "
                f"{request.get('date')}. That block is closed on this date."
            ),
            recommendation="reject",
            suggested_start_time=str(request.get("preferred_start", "06:00"))[:5],
            reasoning="The requested park block is closed on this date.",
            confidence="high",
        )
    large = int(request.get("jeeps", 0)) > 8
    start = "06:30" if large else str(request.get("preferred_start", "06:00"))[:5]
    return GroupPermitBrief(
        summary=(
            f"{request.get('jeeps')} jeeps requested for {request.get('block')} on "
            f"{request.get('date')}. Prepared from rules because the model was unavailable."
        ),
        recommendation="counter_offer" if large else "approve",
        suggested_start_time=start,
        reasoning="Groups above 8 jeeps start 30 minutes later to spread gate traffic.",
        confidence="low",
    )
