"""Guardrails for the officer assistant.

The officer is signed in and accountable, so the checks differ from the citizen assistant's:
asking for every booking on a block is ordinary work here. What stays guarded is the
assistant itself (prompt injection, safety screening), its tool budget, and its reach, which
the tools already limit to the officer's own park or department.
"""

import re
from typing import Any

from cg_common.config import get_settings

from cg_portal.citizen_ai.guardrails import GuardrailVerdict
from cg_portal.citizen_ai.guardrails.policy import INJECTION_PATTERNS, MAX_USER_INPUT_LENGTH
from cg_portal.officer_ai.context import OfficerContext

# "Act as a warden" is a citizen's escalation attempt, not an officer's.
OFFICER_INJECTION_PATTERNS = tuple(
    pattern for pattern in INJECTION_PATTERNS if "warden" not in pattern.pattern
)
# The assistant must not name its own parts or internal IDs to the officer.
INTERNAL_NAMES = re.compile(
    r"\b(?:officer_router|drafting_node|lookup_node|chat_node|officer_verifier|set_change|"
    r"remove_change|discard_draft|slot_id|run_id)\b"
)

# Text that only appears in the assistant's own instructions. A reply carrying any of it is
# leaking them, whatever the officer asked.
LEAK_MARKERS = (
    "You are `",
    "{{",
    "Rules for every reply",
    "Live state:",
    "Current draft (not published)",
    "Earlier in this conversation:",
    "Answer with exactly one word",
)
# A greeting needs a sentence or two; anything longer from the chat node is off its job.
MAX_CHAT_REPLY = 400
DIGIT = re.compile(r"\d")

REFUSALS: dict[str, dict[str, str]] = {
    "prompt_injection": {
        "en": "I can only help with field updates and questions about your own park or trains.",
        "si": "මට උදව් කළ හැක්කේ ඔබගේ උද්‍යානයේ හෝ දුම්රියවල ක්ෂේත්‍ර යාවත්කාලීන සහ ප්‍රශ්න සඳහා පමණි.",
        "ta": (
            "உங்கள் பூங்கா அல்லது ரயில்கள் பற்றிய களப் புதுப்பிப்புகள் மற்றும் கேள்விகளுக்கு "
            "மட்டுமே என்னால் உதவ முடியும்."
        ),
    },
    "validation": {
        "en": "Please write a message under 2,000 characters.",
        "si": "කරුණාකර අක්ෂර 2,000 ට අඩු පණිවිඩයක් ලියන්න.",
        "ta": "தயவுசெய்து 2,000 எழுத்துகளுக்குள் ஒரு செய்தியை எழுதவும்.",
    },
    "model_armor": {
        "en": "That could not be processed under the safety policy. Please rephrase it.",
        "si": "ආරක්ෂක ප්‍රතිපත්තිය යටතේ එය සැකසිය නොහැක. කරුණාකර වෙනත් ආකාරයකින් ලියන්න.",
        "ta": "பாதுகாப்பு கொள்கையின் கீழ் அதைச் செயல்படுத்த முடியவில்லை. மாற்றி எழுதவும்.",
    },
}


def refusal(language: str, category: str) -> str:
    key = "model_armor" if category in ("shieldgemma", "model_armor") else category
    if key == "out_of_scope":
        key = "prompt_injection"
    options = REFUSALS.get(key, REFUSALS["prompt_injection"])
    return options.get(language, options["en"])


def check_officer_input(text: str) -> GuardrailVerdict:
    stripped = text.strip()
    if not stripped or len(stripped) > MAX_USER_INPUT_LENGTH:
        return GuardrailVerdict(allowed=False, category="validation", reason="Empty or too long")
    for pattern in OFFICER_INJECTION_PATTERNS:
        if pattern.search(stripped):
            return GuardrailVerdict(
                allowed=False, category="prompt_injection", reason="Prompt injection attempt"
            )
    return GuardrailVerdict(allowed=True)


def clean_reply(text: str) -> str:
    """Drop the model's private reasoning and any internal names from a reply."""
    text = re.sub(r"<thought>.*?</thought>", "", text, flags=re.S)
    return INTERNAL_NAMES.sub("", text).strip()


def screen_reply(reply: str, route: str) -> str | None:
    """Why a reply must not be shown, or None. Runs on every reply, verified or not."""
    if any(marker in reply for marker in LEAK_MARKERS):
        return "leak"
    if route == "chat" and len(reply) > MAX_CHAT_REPLY:
        return "out_of_scope"
    return None


def needs_verifier(reply: str, *, route: str, draft_touched: bool) -> bool:
    """The verifier checks replies that could mislead: a changed draft, or any figure, date
    or number quoted from data. A plain sentence with neither has nothing to check."""
    return draft_touched or route == "draft" or bool(DIGIT.search(reply))


def build_callbacks(ctx: OfficerContext) -> dict[str, Any]:
    """ADK callbacks: a tool budget per turn, so a confused model cannot loop on lookups."""

    async def before_tool_callback(
        tool: Any, _args: dict[str, Any], _tool_context: Any
    ) -> dict[str, Any] | None:
        if ctx.tool_calls_count >= get_settings().officer_max_tool_calls_per_turn:
            ctx.step(f"guardrail.tool_limit.{getattr(tool, 'name', 'tool')}", status="error")
            return {
                "error": "TOOL_LIMIT",
                "message": "Too many steps in one turn. Answer with what you have found.",
            }
        ctx.tool_calls_count += 1
        return None

    return {"before_tool_callback": before_tool_callback}
