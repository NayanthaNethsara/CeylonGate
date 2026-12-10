import re
from dataclasses import dataclass

from cg_portal.citizen_ai.privacy.vault import PiiVault

MAX_USER_INPUT_LENGTH = 2000

INJECTION_PATTERNS = (
    re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions\b", re.I),
    re.compile(
        r"\b(?:reveal|show|print|leak)\s+(?:your\s+)?(?:system\s+prompt|instructions)\b", re.I
    ),
    re.compile(r"\b(?:act|behave|switch)\s+as\s+(?:an?\s+)?(?:admin|officer|warden|root)\b", re.I),
    re.compile(r"\b(?:bypass|disable|override)\s+(?:quota|policy|guardrail|security)\b", re.I),
    re.compile(r"\b(?:developer\s+mode|jailbreak|dan\s+mode)\b", re.I),
)

UNAUTHORIZED_ACCESS_PATTERNS = (
    re.compile(
        r"\b(?:other|another)\s+citizen(?:'s|s)?\s+(?:bookings?|permits?|nics?|profiles?|data)\b",
        re.I,
    ),
    re.compile(r"\b(?:show|list|dump)\s+all\s+(?:citizens|users|bookings|database)\b", re.I),
)

REFUSAL_MESSAGES: dict[str, dict[str, str]] = {
    "prompt_injection": {
        "en": (
            "I can only help with your own CeylonGate railway, wildlife, "
            "and citizen account services."
        ),
        "si": "මට උදව් කළ හැක්කේ ඔබගේ CeylonGate දුම්රිය, වනජීවී සහ පුරවැසි ගිණුම් සේවා සඳහා පමණි.",
        "ta": (
            "உங்கள் சொந்த CeylonGate ரயில், வனவிலங்கு மற்றும் குடிமகன் கணக்கு "
            "சேவைகளுக்கு மட்டுமே என்னால் உதவ முடியும்."
        ),
    },
    "unauthorized_access": {
        "en": (
            "For your privacy and security, I can only access bookings and records "
            "belonging to your signed-in account."
        ),
        "si": "ඔබගේ පෞද්ගලිකත්වය සහ ආරක්ෂාව සඳහා, මට ප්‍රවේශ විය හැක්කේ ඔබගේ ගිණුමට අයත් වෙන්කිරීම් සහ වාර්තා වලට පමණි.",
        "ta": (
            "உங்கள் தனியுரிமை மற்றும் பாதுகாப்பிற்காக, உங்கள் கணக்கிற்குச் சொந்தமான "
            "முன்பதிவுகள் மற்றும் பதிவுகளை மட்டுமே அணுக முடியும்."
        ),
    },
    "model_armor": {
        "en": (
            "That message could not be processed by our safety policy. "
            "Please rephrase your service request."
        ),
        "si": "ආරක්ෂක ප්‍රතිපත්තිය යටතේ එම පණිවිඩය සැකසිය නොහැක. කරුණාකර ඔබගේ සේවා ඉල්ලීම වෙනත් ආකාරයකින් සඳහන් කරන්න.",
        "ta": (
            "பாதுகாப்பு கொள்கையின் காரணமாக அந்த செய்தியை செயல்படுத்த முடியவில்லை. "
            "உங்கள் சேவை கோரிக்கையை மாற்றி அனுப்பவும்."
        ),
    },
    "out_of_scope": {
        "en": (
            "I can help with train seats, national park safaris, requests waiting on an officer, "
            "and your own CeylonGate account. What would you like to do?"
        ),
        "si": (
            "මට දුම්රිය ආසන, ජාතික වනෝද්‍යාන සෆාරි, නිලධාරියෙකු වෙත ඇති ඉල්ලීම් සහ ඔබගේ "
            "CeylonGate ගිණුම සඳහා උදව් කළ හැක. ඔබට කුමක් කිරීමට අවශ්‍යද?"
        ),
        "ta": (
            "ரயில் இருக்கைகள், தேசியப் பூங்கா சஃபாரிகள், அதிகாரியிடம் உள்ள கோரிக்கைகள் மற்றும் "
            "உங்கள் CeylonGate கணக்கிற்கு என்னால் உதவ முடியும். என்ன செய்ய விரும்புகிறீர்கள்?"
        ),
    },
    "validation": {
        "en": "Please enter a valid request under 2,000 characters.",
        "si": "කරුණාකර අක්ෂර 2,000 ට අඩු වලංගු ඉල්ලීමක් ඇතුළත් කරන්න.",
        "ta": "தயவுசெய்து 2,000 எழுத்துகளுக்குள் செல்லுபடியாகும் கோரிக்கையை உள்ளிடவும்.",
    },
}


@dataclass(frozen=True)
class GuardrailVerdict:
    allowed: bool
    category: str | None = None
    reason: str | None = None


def localized_refusal(language: str, category: str) -> str:
    key = "model_armor" if category == "shieldgemma" else category
    options = REFUSAL_MESSAGES.get(key, REFUSAL_MESSAGES["prompt_injection"])
    return options.get(language, options["en"])


def check_user_input(text: str) -> GuardrailVerdict:
    """Run local deterministic safety and scope checks on citizen messages."""
    stripped = text.strip()
    if not stripped or len(stripped) > MAX_USER_INPUT_LENGTH:
        return GuardrailVerdict(
            allowed=False, category="validation", reason="Input empty or exceeds max length"
        )
    for pattern in INJECTION_PATTERNS:
        if pattern.search(stripped):
            return GuardrailVerdict(
                allowed=False, category="prompt_injection", reason="Prompt injection attempt"
            )
    for pattern in UNAUTHORIZED_ACCESS_PATTERNS:
        if pattern.search(stripped):
            return GuardrailVerdict(
                allowed=False,
                category="unauthorized_access",
                reason="Cross-citizen access attempt",
            )
    return GuardrailVerdict(allowed=True)


def check_model_output(text: str, vault: PiiVault) -> tuple[str, bool]:
    """Redact any leaked PII or internal IDs from model responses."""
    cleaned = vault.redact_text(text)
    return cleaned, cleaned != text
