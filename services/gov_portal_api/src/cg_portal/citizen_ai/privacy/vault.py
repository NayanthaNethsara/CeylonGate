from dataclasses import dataclass, field
from typing import Any

from cg_common.sealing import seal, unseal

from cg_portal.citizen_ai.privacy.patterns import (
    INTERNAL_ID_PATTERN,
    NIC_PATTERN,
    PASSPORT_PATTERN,
    PHONE_PATTERN,
)


@dataclass
class PiiVault:
    """Per-session tokenization and redaction vault for citizen PII."""

    self_nic: str
    tokens: dict[str, str] = field(default_factory=dict)
    reverse: dict[str, str] = field(default_factory=dict)
    companions: dict[str, dict[str, str]] = field(default_factory=dict)
    counters: dict[str, int] = field(default_factory=lambda: {"NIC": 0, "PHONE": 0, "PASSPORT": 0})

    def _next_token(self, kind: str, raw_value: str) -> str:
        normalized = raw_value.strip().upper() if kind == "NIC" else raw_value.strip()
        if kind == "NIC" and normalized == self.self_nic.strip().upper():
            return "SELF"
        if normalized in self.reverse:
            return self.reverse[normalized]
        count = self.counters.get(kind, 0) + 1
        self.counters[kind] = count
        token = f"<PII:{kind}_{count}>"
        self.tokens[token] = normalized
        self.reverse[normalized] = token
        return token

    def tokenize_text(self, text: str) -> str:
        """Replace NICs, phone numbers, and passports in text with reversible vault tokens."""
        if not text:
            return text
        scrubbed = NIC_PATTERN.sub(lambda m: self._next_token("NIC", m.group(0)), text)
        scrubbed = PHONE_PATTERN.sub(lambda m: self._next_token("PHONE", m.group(0)), scrubbed)
        scrubbed = PASSPORT_PATTERN.sub(
            lambda m: self._next_token("PASSPORT", m.group(0)), scrubbed
        )
        return scrubbed

    def register_companions(self, raw_companions: list[dict[str, str]]) -> list[dict[str, str]]:
        """Bind saved companions to stable aliases without exposing raw NICs to the LLM."""
        self.companions.clear()
        safe_view: list[dict[str, str]] = []
        for idx, item in enumerate(raw_companions, start=1):
            alias = f"COMPANION_{idx}"
            nic_no = str(item.get("nic_no", "")).strip().upper()
            name = str(item.get("name", "")).strip()
            relation = str(item.get("relation", "")).strip()
            self.companions[alias] = {"name": name, "relation": relation, "nic_no": nic_no}
            safe_view.append({"alias": alias, "name": name, "relation": relation})
        return safe_view

    def resolve_nic(self, token_or_name: str) -> str | None:
        """Resolve SELF, <PII:NIC_n>, COMPANION_n, or companion name/relation to a real NIC."""
        raw = token_or_name.strip()
        if not raw:
            return None
        upper = raw.upper()
        if upper == "SELF":
            return self.self_nic.strip().upper()
        if raw in self.tokens:
            return self.tokens[raw]
        if upper in self.companions:
            return self.companions[upper].get("nic_no") or None
        needle = raw.lower()
        for comp in self.companions.values():
            if needle in comp.get("name", "").lower() or needle == comp.get("relation", "").lower():
                return comp.get("nic_no") or None
        if NIC_PATTERN.fullmatch(upper):
            return upper
        return None

    def resolve_travellers(self, people: int, companion_refs: list[str] | None) -> list[str]:
        """Build a deduplicated traveller NIC list for sandbox booking APIs."""
        self_upper = self.self_nic.strip().upper()
        travellers: list[str] = [self_upper]
        if companion_refs:
            for ref in companion_refs:
                resolved = self.resolve_nic(ref)
                if resolved and resolved not in travellers:
                    travellers.append(resolved)
        guest_index = 1
        while len(travellers) < people:
            travellers.append(f"{self_upper}-G{guest_index}")
            guest_index += 1
        return travellers[:people]

    def redact_text(self, text: str) -> str:
        """Scrub any raw PII, vault tokens, or internal IDs before returning text to the user."""
        if not text:
            return text
        cleaned = text
        self_upper = self.self_nic.strip().upper()
        if self_upper:
            cleaned = cleaned.replace(self_upper, "[REDACTED]")
            cleaned = cleaned.replace(self_upper.lower(), "[REDACTED]")
        for real_value in self.tokens.values():
            if real_value:
                cleaned = cleaned.replace(real_value, "[REDACTED]")
        for comp in self.companions.values():
            comp_nic = comp.get("nic_no", "")
            if comp_nic:
                cleaned = cleaned.replace(comp_nic, "[REDACTED]")
                cleaned = cleaned.replace(comp_nic.lower(), "[REDACTED]")
        cleaned = NIC_PATTERN.sub("[REDACTED]", cleaned)
        cleaned = PHONE_PATTERN.sub("[REDACTED]", cleaned)
        cleaned = PASSPORT_PATTERN.sub("[REDACTED]", cleaned)
        cleaned = INTERNAL_ID_PATTERN.sub("[REF]", cleaned)
        return cleaned

    def seal_to_str(self) -> str:
        """Encrypt vault state for at-rest storage in the portal database."""
        payload: dict[str, Any] = {
            "tokens": self.tokens,
            "reverse": self.reverse,
            "companions": self.companions,
            "counters": self.counters,
        }
        return seal(payload)

    @classmethod
    def from_sealed(cls, self_nic: str, sealed: str) -> "PiiVault":
        """Restore a sealed vault from the portal database."""
        if not sealed:
            return cls(self_nic=self_nic)
        data = unseal(sealed)
        return cls(
            self_nic=self_nic,
            tokens=dict(data.get("tokens", {})),
            reverse=dict(data.get("reverse", {})),
            companions=dict(data.get("companions", {})),
            counters=dict(data.get("counters", {"NIC": 0, "PHONE": 0, "PASSPORT": 0})),
        )
