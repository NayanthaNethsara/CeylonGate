"""Checks on the citizen assistant's reply, run in code after the model, whatever it wrote.

Input is screened before the graph runs (`check_user_input`, then the safety service), so a
blocked message never reaches a model. These run on the way out: a reply that names the
assistant's parts or repeats its instructions is replaced, and the verifier is called only
when the reply could mislead.
"""

import re

from cg_portal.citizen_ai.privacy.vault import PiiVault

# The assistant must not name its own parts, its tools' internal IDs or vault tokens.
INTERNAL_NAMES = re.compile(
    r"\b(?:citizen_router|railways_node|wildlife_node|account_node|trip_node|chat_node|"
    r"response_verifier|citizen_coordinator)\b|`?\bpbk_[0-9a-z]+\b`?"
)
# Text that only appears in the assistant's own instructions. A reply carrying any of it is
# leaking them, whatever the citizen asked.
LEAK_MARKERS = (
    "You are `",
    "{{",
    "Rules for every reply",
    "Earlier in this conversation:",
    "Shared citizen memory",
    "Answer with exactly one word",
)
# A greeting or "what can you do" needs a few sentences; much more from the chat node is off
# its job.
MAX_CHAT_REPLY = 700
DIGIT = re.compile(r"\d")
# A one-sentence question, such as "Which day would you like to travel?".
MAX_PLAIN_QUESTION = 200
SENTENCE_END = re.compile(r"[.!。]\s")


def clean_reply(text: str, vault: PiiVault) -> str:
    """Drop the model's private reasoning, internal names and any personal number."""
    text = re.sub(r"<thought>.*?</thought>", "", text, flags=re.S)
    text = INTERNAL_NAMES.sub("", text)
    return vault.redact_text(text).strip()


def screen_reply(reply: str, route: str) -> str | None:
    """Why a reply must not be shown, or None. Runs on every reply, verified or not."""
    if any(marker in reply for marker in LEAK_MARKERS):
        return "leak"
    if route == "chat" and len(reply) > MAX_CHAT_REPLY:
        return "out_of_scope"
    return None


def needs_verifier(reply: str, *, used_tools: bool, proposed: bool) -> bool:
    """The verifier checks replies that could mislead: one that prepared something to confirm,
    quoted live data, or states a figure, time or date. A plain sentence has nothing to check,
    and neither has a single short question with no figure in it, even after a look-up: it only
    asks for a missing detail."""
    if proposed or DIGIT.search(reply):
        return True
    text = reply.strip()
    if (
        len(text) <= MAX_PLAIN_QUESTION
        and text.endswith(("?", "？"))
        and not SENTENCE_END.search(text)
    ):
        return False
    return used_tools
